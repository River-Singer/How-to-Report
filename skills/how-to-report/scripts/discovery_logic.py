"""Read-only, author-selected Process / Decision / Argument views of one pinned Run."""
from __future__ import annotations

from collections import defaultdict, deque
import json

from discovery_graph import STATUS_LABELS, key, name
from run_store import no_links, sha
from validate_run import unique_keys


DEPTHS = ("executive", "analytical", "evidence")
PINS = ("run_id", "run_record_sha256", "inputs_sha256")
INQUIRY_STATUS = {"identified": "已识别", "issued": "已发问", "answered": "已答复",
                  "evidence_pending": "待补证据", "resolved": "已解决", "unavailable": "无法取得", "waived": "已豁免"}
FIELDS = {"schema", "model_id", "model_revision", "model_type", "scope_ref", "baseline",
          "audience_tasks", "nodes", "relation_refs", "argument_refs", "material_refs"}


def read_selection(path):
    return json.loads(no_links(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def fields(value, required, where, optional=()):
    if not isinstance(value, dict) or not set(required) <= set(value) <= set(required) | set(optional):
        raise ValueError(f"{where}: expected fields {sorted(required)}; optional {sorted(optional)}")


def text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected nonempty text")
    return value


def ref_name(ref):
    return name(key(ref))


def selection_digest(spec):
    return sha(json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def selection_roots(spec):
    return list(dict.fromkeys([*(node["ref"] for node in spec["nodes"]), *spec["relation_refs"],
                               *spec["argument_refs"], *spec["material_refs"]]))


def walk_inputs(roots, objects, domains):
    """Traverse exactly the registered inputs, shared by projection and frozen report replay."""
    queue, seen = deque(roots), set()
    while queue:
        ref = queue.popleft()
        if ref in seen:
            continue
        seen.add(ref)
        if ref not in objects:
            raise ValueError(f"{ref}: model input absent from the frozen evidence")
        node, domain = objects[ref], domains[ref]
        groups = {}
        if domain != "task":
            record = node.get("record", {}) if domain.startswith("semantic:") else {}
            groups["uses"] = node.get("uses", [])
            for field in ("input_refs", "condition_refs", "counter_refs"):
                groups[field] = record.get(field, [])
            groups["premises"] = record.get("premises", {}).get("refs", [])
            groups["backing_refs"] = record.get("argumentation", {}).get("backing_refs", [])
            groups["response_refs"] = record.get("inquiry", {}).get("response_refs", [])
        yield ref, groups
        for links in groups.values():
            queue.extend(ref_name(link) for link in links)


class LogicModel:
    def __init__(self, snapshot, spec):
        fields(spec, FIELDS, "selection")
        if spec["schema"] != "bd-logic-selection/1" or spec["model_type"] not in ("process", "decision", "argument"):
            raise ValueError("unsupported selection schema or model_type")
        text(spec["model_id"], "model_id")
        if type(spec["model_revision"]) is not int or spec["model_revision"] < 1:
            raise ValueError("model_revision must be a positive integer")
        summary = snapshot.summary()
        baseline = {field: summary[field] for field in PINS}
        if spec["baseline"] != baseline:
            raise ValueError("baseline differs from the selected Run or observed input versions")
        fields(spec["audience_tasks"], DEPTHS, "audience_tasks")
        for value in spec["audience_tasks"].values():
            text(value, "audience_tasks")
        self.spec = spec
        self.snapshot = snapshot
        self.objects = {name(k): entry[0] for k, entry in snapshot.validator.objects.items()}
        self.domains = {name(k): snapshot.validator.kinds[k[0]] for k in snapshot.validator.objects}
        self.nodes = {}
        self.selected_versions = {}
        self.exact(spec["scope_ref"], "scope_ref")
        if self.domains[spec["scope_ref"]] != "semantic:context":
            raise ValueError("scope_ref must select an exact semantic context")
        if not isinstance(spec["nodes"], list) or not spec["nodes"]:
            raise ValueError("select at least one model node")
        for item in spec["nodes"]:
            fields(item, ("ref", "role", "depth"), "node", ("label",))
            ref = self.exact(item["ref"], "nodes")
            if ref in self.nodes:
                raise ValueError(f"duplicate model node: {ref}")
            text(item["role"], "node role")
            if item["depth"] not in DEPTHS:
                raise ValueError("unsupported node depth")
            if "label" in item:
                text(item["label"], "node label")
            self.nodes[ref] = item
        if not any(item["depth"] == "executive" for item in self.nodes.values()):
            raise ValueError("select at least one executive node for the model backbone")
        for field in ("relation_refs", "argument_refs", "material_refs"):
            values = spec[field]
            if not isinstance(values, list):
                raise ValueError(f"{field}: expected an array of exact refs")
            checked = [self.exact(ref, field) for ref in values]
            if len(set(checked)) != len(checked):
                raise ValueError(f"{field}: duplicate exact reference")
        self.scope_gaps = []
        self.edges = self.domain_edges()
        self.roots = selection_roots(spec)
        self.evidence, self.source_rows, self.grounded = self.provenance()
        self.inquiry_gaps = self.unselected_inquiries()

    def exact(self, value, where):
        if not isinstance(value, str) or value not in self.objects:
            raise ValueError(f"{where}: exact object version is absent: {value!r}")
        if self.domains[value] == "task":
            raise ValueError(f"{where}: Task is outside the business model")
        identity = self.objects[value]["id"]
        if self.selected_versions.setdefault(identity, value) != value:
            raise ValueError(f"ambiguous selection of multiple revisions for {identity!r}")
        return value

    def label(self, ref):
        item = self.nodes.get(ref, {})
        if "label" in item:
            return item["label"]
        return self.original_label(ref)

    def original_label(self, ref):
        if self.domains[ref].startswith("semantic:"):
            return self.objects[ref].get("text", "正文见所引版本")
        return {
            "source": "来源材料", "artifact": "登记产物", "task": "登记任务"}[self.domains[ref]]

    def record(self, ref):
        return self.objects[ref].get("record", {}) if self.domains[ref].startswith("semantic:") else {}

    def domain_edges(self):
        edges = []

        def add(a, b, relation, owner):
            if a not in self.nodes or b not in self.nodes:
                raise ValueError(f"{owner}: select both exact endpoint nodes ({a}, {b})")
            record = self.record(owner)
            edge = {"from_ref": a, "to_ref": b, "relation": relation, "record_ref": owner,
                    "kind": self.domains[owner].removeprefix("semantic:"),
                    "evidence_refs": [ref_name(link) for link in record.get("input_refs", [])]}
            if "status" in self.objects[owner]:
                edge["status"] = self.objects[owner]["status"]
            edges.append(edge)

        for ref in self.spec["relation_refs"]:
            record = self.record(ref)
            if self.domains[ref] != "semantic:relation" or "relation" not in record:
                raise ValueError(f"{ref}: expected a declared semantic relation record")
            rel = record["relation"]
            a, b = ref_name(rel["from_ref"]), ref_name(rel["to_ref"])
            add(a, b, rel["type"], ref)
            if rel["type"] == "alternative_to":
                if self.spec["model_type"] != "decision" or a == b:
                    raise ValueError(f"{ref}: alternatives require distinct options in one decision model")
                for endpoint in (a, b):
                    contexts = {ref_name(link) for link in self.objects[endpoint].get("uses", [])
                                if self.domains[ref_name(link)] == "semantic:context"}
                    if contexts and contexts != {self.spec["scope_ref"]}:
                        raise ValueError(f"{endpoint}: option context conflicts with selected decision scope")
                    if not contexts:
                        self.scope_gaps.append({"ref": endpoint, "role": "missing_option_scope",
                                                "label": self.label(endpoint) + "：尚未登记采用的决策范围。"})
        for ref in self.spec["argument_refs"]:
            record = self.record(ref)
            if self.domains[ref] != "semantic:argument" or "premises" not in record:
                raise ValueError(f"{ref}: expected a declared semantic argument record")
            for premise in record["premises"]["refs"]:
                add(ref_name(premise), ref, "premise_" + record["premises"]["mode"], ref)
            add(ref, ref_name(record["conclusion_ref"]), "conclusion", ref)
        return edges

    def provenance(self):
        """Collect declared inputs and their locators. They are never business edges."""
        evidence, bindings, consumers = {}, defaultdict(list), defaultdict(set)
        for ref, groups in walk_inputs([*self.roots, self.spec["scope_ref"]], self.objects, self.domains):
            node, domain = self.objects[ref], self.domains[ref]
            row = {"ref": ref, "kind": domain, "label": self.label(ref)}
            evidence[ref] = row
            if domain == "task":
                continue
            record = self.record(ref)
            row["inputs"] = []
            for field, links in groups.items():
                for link in links:
                    target = ref_name(link)
                    binding = {"owner_ref": ref, "field": field}
                    if "locator" in link:
                        binding["locator"] = link["locator"]
                    bindings[target].append(binding)
                    row["inputs"].append({"field": field, "ref": target,
                                          **({"locator": link["locator"]} if "locator" in link else {})})
                    consumers[target].add(ref)
            if domain.startswith("semantic:"):
                for field in ("text", "text_ref", "status", "verification_scope", "verification_dispositions",
                              "verification_refs"):
                    if field in node:
                        row[field] = node[field]
                if record:
                    row["record"] = record
                for cid in node.get("verification_refs", []):
                    check = self.snapshot.validator.checks[cid]
                    details = {field: check[field] for field in ("target", "status", "scope", "detail_ref")
                               if field in check}
                    row.setdefault("checks", []).append({"check_id": cid, **details})
            else:
                row["locator"] = node["ref"]
                if "content_hash" in node:
                    row["content_hash"] = node["content_hash"]
        sources = [dict(row, bindings=bindings[ref]) for ref, row in evidence.items()
                   if self.domains[ref] == "source"]
        # A path to a registered source identifies provenance, never sufficiency.
        grounded = {s["ref"] for s in sources}
        queue = deque(sorted(grounded))
        while queue:
            for consumer in consumers[queue.popleft()] - grounded:
                grounded.add(consumer)
                queue.append(consumer)
        return evidence, sources, grounded

    def inquiry_label(self, ref):
        label = self.original_label(ref)
        inquiry = self.record(ref).get("inquiry")
        if inquiry:
            if inquiry["question"] != label:
                label += " · " + inquiry["question"]
            label += " · " + INQUIRY_STATUS[inquiry["status"]]
        return label

    def unselected_inquiries(self):
        """Flag a challenge to an exact displayed claim without guessing a current revision."""
        claims = {ref for ref in self.nodes if self.domains[ref] == "semantic:claim"}
        if not claims:
            return []
        gaps = []
        for node in self.snapshot.semantic["nodes"]:
            inquiry = node.get("record", {}).get("inquiry", {})
            ref = ref_name(node)
            if ref not in self.evidence and claims.intersection(ref_name(r) for r in inquiry.get("subject_refs", [])):
                gaps.append({"ref": ref, "role": "unselected_inquiry",
                             "label": "需核对未纳入的调查版本及其适用范围：" + self.inquiry_label(ref)})
        return gaps

    def disclosures(self, depth):
        out, seen = [], set()

        def add(owner, ref, role, value):
            item = (owner, ref, role, value)
            if item not in seen:
                seen.add(item)
                out.append({"owner_ref": owner, "ref": ref, "role": role, "label": value})

        for ref in self.spec["material_refs"]:
            if self.domains[ref] not in ("semantic:unknown", "semantic:obligation"):
                add(ref, ref, "material", self.original_label(ref))
        for ref, row in self.evidence.items():
            node = self.objects[ref]
            record = self.record(ref)
            if self.domains[ref] == "semantic:unknown":
                add(ref, ref, "unknown", self.original_label(ref))
            if self.domains[ref] == "semantic:obligation":
                add(ref, ref, "inquiry", self.inquiry_label(ref))
            if self.domains[ref].startswith("semantic:") and node.get("status") in (
                    "needs_evidence", "disputed", "stale", "invalidated"):
                add(ref, ref, "status", self.original_label(ref) + " · " + STATUS_LABELS[node["status"]])
            for field, role in (("condition_refs", "condition"), ("counter_refs", "counter")):
                for link in record.get(field, []):
                    target = ref_name(link)
                    add(ref, target, role, self.original_label(target))
            for field, obj in (("scope", record), ("qualifier", record.get("argumentation", {})),
                               ("verification_scope", row)):
                if field in obj:
                    add(ref, ref, field, obj[field])
            for disposition in row.get("verification_dispositions", []):
                add(ref, ref, "verification_disposition", disposition["reason"])
            for check in row.get("checks", []):
                if isinstance(check.get("scope"), str) and ref_name(check["target"]) == ref:
                    add(ref, ref, "verification_scope", check["check_id"] + " · " + check["scope"])
            if "premises" in record:
                premises = record["premises"]
                mode = "各项必须共同成立" if premises["mode"] == "all" else "任一项可作前提"
                add(ref, ref, "premises", f"{len(premises['refs'])} 项前提，{mode}。")
                add(ref, ref, "warrant", record["warrant"])
                if depth != "executive":
                    arg = record.get("argumentation", {})
                    for question in arg.get("critical_questions", []):
                        add(ref, ref, "critical_question", question)
                    for link in arg.get("backing_refs", []):
                        target = ref_name(link)
                        add(ref, target, "backing", self.label(target))
        return out

    def view(self, depth):
        shown = {ref for ref, node in self.nodes.items() if DEPTHS.index(node["depth"]) <= DEPTHS.index(depth)}
        nodes = []
        for ref, item in self.nodes.items():
            if ref in shown:
                node = {"ref": ref, "role": item["role"], "label": self.label(ref),
                        "kind": self.domains[ref].removeprefix("semantic:")}
                if self.domains[ref].startswith("semantic:") and "status" in self.objects[ref]:
                    node["status"] = self.objects[ref]["status"]
                nodes.append(node)
        edges = [e for e in self.edges if e["from_ref"] in shown and e["to_ref"] in shown]
        gaps = [*self.scope_gaps, *self.inquiry_gaps]
        def gap(ref, role, label):
            gaps.append({"ref": ref, "role": role, "label": label})
        if not edges:
            gap(self.spec["scope_ref"], "no_visible_edge", "本层没有两端同时展示的已选关系。")
        if self.spec["model_type"] == "argument" and not self.spec["argument_refs"]:
            gap(self.spec["scope_ref"], "missing_argument", "尚未选择带前提、根据和结论的论证记录。")
        for ref, row in self.evidence.items():
            if "text_ref" in row:
                gap(ref, "external_text", "该版本仅登记正文定位，请按原件核对其表述。")
        for ref in self.spec["relation_refs"]:
            inputs = self.record(ref).get("input_refs", [])
            if not inputs:
                gap(ref, "missing_relation_input", self.label(ref) + "：关系未列出所依据的材料。")
            elif not any(ref_name(link) in self.grounded for link in inputs):
                gap(ref, "missing_relation_source", self.label(ref) + "：所列关系依据未追溯到登记来源。")
        for ref in self.roots:
            if ref not in self.grounded and self.domains[ref] not in ("semantic:unknown", "semantic:obligation"):
                gap(ref, "missing_source", self.label(ref) + "：所追溯的输入没有登记来源。")
        return {"task": self.spec["audience_tasks"][depth], "nodes": nodes, "edges": edges,
                "disclosures": self.disclosures(depth), "gaps": gaps,
                "sources": self.source_rows if depth == "evidence" else [],
                "evidence_ledger": list(self.evidence.values()) if depth == "evidence" else [],
                "omitted_refs": [ref for ref in self.nodes if ref not in shown]}


def project_logic(snapshot, spec, depth=None):
    """Validate the whole selection even when only one reading depth was requested."""
    if depth is not None and depth not in DEPTHS:
        raise ValueError("unknown reading depth")
    model = LogicModel(snapshot, spec)
    digest = selection_digest(spec)
    result = {k: spec[k] for k in ("model_id", "model_revision", "model_type", "baseline", "scope_ref")}
    result.update(schema="bd-logic-views/1", scope_label=model.label(spec["scope_ref"]), spec_sha256=digest,
                  semantic_ref=snapshot.run.get("semantic_ref"),
                  views={d: model.view(d) for d in ((depth,) if depth else DEPTHS)})
    snapshot.validator.stable()
    return result
