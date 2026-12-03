"""Compile an author's selected BD reading tasks into ordinary computed layout pages."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path

from presentation_sources import run_identity  # Makes shared scripts available in source checkouts.
from presentation_library import profile_identity, resolve_profile_tokens
from presentation_preflight import preflight_document
from presentation_topology import topology_label_id
from report_ppt import DEFAULT_TEMPLATE, external_target, load_template
from discovery_graph import STATUS_LABELS
from discovery_state import Snapshot, local_input
from run_store import sha
from validate_run import unique_keys


DEPTH = {"executive": "决策摘要", "analytical": "分析说明", "evidence": "依据核对"}
MODEL = {"process": "办理流程", "decision": "方案选择", "argument": "判断依据"}
SYMMETRIC = {"alternative_to", "contrasts_with", "same_scope_as"}
RELATION = {"precedes": "先于", "alternative_to": "备选方案", "depends_on": "依赖",
            "supports": "支持", "qualifies": "限定", "contradicts": "反驳", "contrasts_with": "对照",
            "contains": "包含", "belongs_to": "属于", "originates_from": "源于", "applies_to": "适用于",
            "same_scope_as": "适用范围相同", "premise_all": "共同前提", "premise_any": "可择一的前提",
            "conclusion": "据此提出"}
DISCLOSURE = {"material": "需一并考虑", "unknown": "待核", "condition": "成立条件", "counter": "反面材料",
              "scope": "适用范围", "verification_scope": "核验范围", "qualifier": "适用限定", "warrant": "推导理由",
              "premises": "前提组合", "critical_question": "复核问题", "status": "记录状态", "inquiry": "调查问题",
              "backing": "支撑材料", "verification_disposition": "核验分歧处置", "missing_option_scope": "方案范围待核",
              "no_visible_edge": "关系缺口", "missing_argument": "推导缺口", "missing_relation_input": "关系依据待补",
              "missing_source": "来源待补", "missing_relation_source": "关系来源待核",
              "external_text": "正文待核", "unselected_inquiry": "另有待复核的调查"}
KINDS = {"fact", "synthesis", "inference", "recommendation", "hypothesis", "unknown"}
RUN_SOURCE = {"id": "logic-run", "revision": 1}


def fields(value, required, optional, where):
    if not isinstance(value, dict) or not required <= value.keys() or set(value) - required - optional:
        raise ValueError(f"{where}: required {sorted(required)}, optional {sorted(optional)}")


def nonempty(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} requires nonempty text")
    return value


def exact(ref):
    identifier, revision = ref.rsplit("@", 1)
    return {"id": identifier, "revision": int(revision)}


def target(ref, locator=None):
    result = {"source_ref": RUN_SOURCE, "target_ref": exact(ref)}
    if locator:
        result["locator"] = locator
    return result


def message(node_id, ref, snapshot, role="supporting"):
    obj_ref = exact(ref)
    obj = snapshot.validator.objects[(obj_ref["id"], obj_ref["revision"])][0]
    kind = obj.get("kind")
    claim_kind = kind if kind in KINDS else ("unknown" if kind == "obligation" else "synthesis")
    result = {"node_id": node_id, "role": role, "claim_kind": claim_kind}
    if snapshot.validator.kinds[obj_ref["id"]].startswith("semantic:"):
        result.update(semantic_ref=target(ref), wording="adapted")
    else:
        result["evidence_refs"] = [target(ref)]
    return result


def text_leaf(identifier, value, role="body", **style):
    element = {"type": "text", "role": role, "text": value}
    if style:
        element["style"] = style
    return {"id": identifier, "type": "leaf", "element": element}


def validated_page(page, models, canvas):
    required = {"model_id", "model_revision", "depth", "title", "claim_ref"}
    fields(page, required, {"edge_labels", "layout", "direction", "graph_height", "notes", "selector_sha256"}, "edition page")
    for field in ("model_id", "title", "claim_ref"):
        nonempty(page[field], field)
    if "notes" in page:
        nonempty(page["notes"], "notes")
    if type(page["model_revision"]) is not int or (page["model_id"], page["model_revision"]) not in models:
        raise ValueError("edition must select an exact supplied model revision")
    if "selector_sha256" in page and page["selector_sha256"] != models[page["model_id"], page["model_revision"]]["spec_sha256"]:
        raise ValueError("edition selector_sha256 differs from the supplied model selection")
    if page["depth"] not in DEPTH:
        raise ValueError("unknown reading depth")
    if page.get("layout", "layered") not in {"layered", "tree", "cycle"}:
        raise ValueError("unsupported graph layout")
    if "direction" in page and (page["direction"] not in ("right", "down") or page.get("layout") == "cycle"):
        raise ValueError("direction applies to a ranked layout and must be right/down")
    if "graph_height" in page and (type(page["graph_height"]) not in (float, int)
                                   or not 1 <= page["graph_height"] <= canvas["height"]):
        raise ValueError("graph_height requires a positive height within the canvas")
    labels = page.get("edge_labels", {})
    if not isinstance(labels, dict):
        raise ValueError("edge_labels must map exact relation types to public wording")
    for key, value in labels.items():
        nonempty(key, "edge_labels key")
        nonempty(value, "edge_labels wording")


def section_locator(locator):
    # Only chapter/row references are reader copy. File and network locations remain in source bindings.
    if locator and not any(mark in locator for mark in ("/", "\\", "://", ":\\")):
        return locator
    if locator and "#" in locator:
        fragment = locator.rsplit("#", 1)[1]
        if fragment and not any(mark in fragment for mark in ("/", "\\")):
            return fragment
    return None


def source_rows(view, keys, source_names):
    """Group by exact source and declared use locator. Keep every owner within that group."""
    ledger = {item["ref"]: item["label"] for item in view["evidence_ledger"]}
    all_items = {node["ref"] for node in view["nodes"]} | {edge["record_ref"] for edge in view["edges"]}
    for source in view["sources"]:
        groups = defaultdict(list)
        for use in source["bindings"]:
            groups[use.get("locator")].append(use["owner_ref"])
        if not groups:
            groups[None] = []
        for locator, owners in groups.items():
            anchors = list(dict.fromkeys(owners))
            labels = list(dict.fromkeys(keys.get(owner, ledger.get(owner, "所引材料")) for owner in anchors))
            where = section_locator(locator)
            public_name = source_names.get(source["ref"], source["label"])
            citation = "" if len(view["sources"]) == 1 else f"《{public_name}》"
            if where:
                citation += (" · " if citation else "") + where
            elif locator:
                citation += (" · " if citation else "") + "位置见备查记录"
            coverage = "图中各项及其关系" if set(anchors) == all_items else "、".join(labels)
            text = "　".join(part for part in (citation, coverage) if part) or public_name
            evidence = [target(source["ref"], locator), *(target(owner) for owner in anchors)]
            yield text, evidence


def reading_order(nodes, edges):
    """Number a ranked graph in reading order, with authored order for ties or a loop."""
    successors = defaultdict(list)
    incoming = dict.fromkeys(nodes, 0)
    rank = dict.fromkeys(nodes, 0)
    for edge in edges:
        successors[edge["from_ref"]].append(edge["to_ref"])
        incoming[edge["to_ref"]] += 1
    order = [ref for ref in nodes if not incoming[ref]]
    for ref in order:
        for child in successors[ref]:
            rank[child] = max(rank[child], rank[ref]+1)
            incoming[child] -= 1
            if not incoming[child]:
                order.append(child)
    return ({ref: str(i) for i, ref in enumerate(order if len(order) == len(nodes) else nodes, 1)}, rank)


def disclosure_subjects(owners, ref, nodes, model, multiple_subjects):
    """Keep the affected option visible even when its condition endpoint is below this depth."""
    subjects = []
    for owner in owners:
        if owner in nodes:
            if multiple_subjects or model["model_type"] == "decision":
                subjects.append(nodes[owner]["label"])
            continue
        matched = [e for e in model["views"]["evidence"]["edges"] if e["record_ref"] == owner]
        for edge in matched:
            visible = [nodes[endpoint]["label"] for endpoint in (edge["from_ref"], edge["to_ref"])
                       if endpoint != ref and endpoint in nodes]
            if visible:
                subjects.append("与".join(visible))
    return list(dict.fromkeys(subjects))


def page_content(number, choice, model, snapshot, source_names, canvas):
    page_id = f"logic-{number:02d}"
    graph_id = page_id + "-diagram"
    padding = [42, 24, 42, 22]
    view = model["views"][choice["depth"]]
    nodes = {n["ref"]: n for n in view["nodes"]}
    if choice["claim_ref"] not in nodes:
        raise ValueError(f"{page_id}: claim_ref must be a node visible at this depth")
    title_id = page_id + "-claim"
    title = choice["title"]
    status = nodes[choice["claim_ref"]].get("status")
    if status in {"disputed", "invalidated", "stale", "needs_evidence", "proposed"}:
        title += "（" + STATUS_LABELS[status] + "）"
    messages = [message(title_id, choice["claim_ref"], snapshot, "primary")]
    children = [text_leaf(page_id + "-section", f"{MODEL[model['model_type']]}   /   {DEPTH[choice['depth']]}", "bodyStrong", color="secondary"),
                text_leaf(title_id, title, "title")]
    numbers, rank = reading_order(nodes, view["edges"])
    keys = {ref: node["label"] for ref, node in nodes.items()}
    edges, connectors, grouped = [], [], defaultdict(list)
    endpoints = {edge[key] for edge in view["edges"] for key in ("from_ref", "to_ref")}
    custom = choice.get("edge_labels", {})
    if set(custom) - {e["relation"] for e in view["edges"]}:
        raise ValueError(f"{page_id}: edge_labels contains a relation absent from this view")
    for i, edge in enumerate(view["edges"], 1):
        a, b = edge["from_ref"], edge["to_ref"]
        relation = edge["relation"]
        wording = custom.get(relation, RELATION.get(relation, relation))
        eid = f"e{i}"
        directed = relation not in SYMMETRIC
        edges.append({"id": eid, "from": "n" + numbers[a], "to": "n" + numbers[b], "arrow": directed})
        connectors.append({"connector_id": graph_id + "--edge--" + eid, **edge, "wording": wording, "arrow": directed})
        grouped[(relation, wording, edge.get("status"))].append((a, b, edge["record_ref"]))
        if edge["record_ref"] not in numbers:
            keys[edge["record_ref"]] = f"{nodes[a]['label']}与{nodes[b]['label']}的{wording}关系"
    # With one edge meaning, the model heading keys all arrows. Only mixed meanings need numbered pairs.
    numbered = len(grouped) > 1
    graph_nodes, separate = [], []
    for ref, node in nodes.items():
        caption = f"{numbers[ref]}．{node['label']}" if numbered else node["label"]
        if node.get("status"):
            caption += f"（{STATUS_LABELS.get(node['status'], node['status'])}）"
        if ref in endpoints:
            nid = "n" + numbers[ref]
            entry = {"id": nid, "label": caption, "fill": "accentSurface", "stroke": "border"}
            if model["model_type"] == "argument" and node["role"] == "conclusion":
                entry.update(fill="secondary", stroke="secondary", style={"color": "surface"})
            graph_nodes.append(entry)
            identifier = topology_label_id(graph_id, nid)
        else:
            identifier = page_id + "-item-" + numbers[ref]
            separate.append(text_leaf(identifier, caption))
        messages.append(message(identifier, ref, snapshot))
    if graph_nodes:
        layout = choice.get("layout", "layered")
        graph = {"type": "component", "component": "topology", "layout": layout, "nodes": graph_nodes,
                 "edges": edges, "padding": 4, "node_padding": 18, "node_gap": 18, "layer_gap": 56,
                 "role": "heading"}
        if layout != "cycle":
            graph["direction"] = choice.get("direction", "right")
            if graph["direction"] == "right":
                slots = 1 + max(rank[ref] for ref in endpoints)
                usable = canvas["width"] - padding[0] - padding[2] - 2*graph["padding"] - (slots-1)*graph["layer_gap"]
                if usable > 0:
                    graph["node_width"] = min(480, int(usable / slots))
                if slots <= 3:
                    graph["style"] = {"font_size": 26}
        budget = {"height": choice["graph_height"]} if "graph_height" in choice else {"basis": 120, "grow": 1}
        children.append({"id": graph_id, "type": "leaf", **budget, "element": graph})
    children.extend(separate)
    # Each legend row identifies its actual arrows on the page. A branch or return remains a distinct edge.
    for i, ((relation, wording, status), group) in enumerate(grouped.items(), 1):
        lid = page_id + f"-edge-key-{i}"
        mark = "—" if relation in SYMMETRIC else "→"
        pairs = "　".join(f"{numbers[a]} {mark} {numbers[b]}" for a, b, _ in group)
        status_note = "（" + STATUS_LABELS.get(status, status) + "）" if status else ""
        if numbered:
            children.append(text_leaf(lid, f"{pairs}　{wording}{status_note}", "bodyStrong", color="primary"))
        else:
            lid = page_id + "-section"
            default = {"precedes": "办理顺序", "alternative_to": "备选安排", "conclusion": "推导与结论"}
            meaning = custom.get(relation, default.get(relation, wording))
            children[0]["element"]["text"] = f"{meaning}{status_note}   /   {DEPTH[choice['depth']]}"
        evidence = list(dict.fromkeys(ref for _, _, ref in group))
        messages.append({"node_id": lid, "claim_kind": "synthesis", "evidence_refs": [target(r) for r in evidence]})
        for connector in connectors:
            if connector["relation"] == relation and connector.get("status") == status:
                connector["legend_id"] = lid

    disclosures = defaultdict(list)
    status_rows = {}
    for item in [*view["disclosures"], *view.get("gaps", [])]:
        if item["role"] == "status":
            status_rows[item["ref"]] = item
            continue
        disclosures[(item["ref"], item["label"])].append(item)
    for ref, item in status_rows.items():
        mergeable = any(item_ref == ref and item["label"].startswith(label + " · ") for item_ref, label in disclosures)
        if not mergeable and ref not in nodes:
            disclosures[(ref, item["label"])].append(item)
    detail, citations = [], []
    owner_set = {d.get("owner_ref") for d in view["disclosures"] if d.get("owner_ref") in nodes}
    for i, ((ref, label), items) in enumerate(disclosures.items(), 1):
        identifier = page_id + f"-detail-{i}"
        roles = list(dict.fromkeys(d["role"] for d in items))
        if "condition" in roles and "unknown" in roles:
            roles.remove("unknown")
        owners = list(dict.fromkeys(d.get("owner_ref", ref) for d in items))
        # A scope/objection can belong to a relation as well as to a graph node.
        subjects = disclosure_subjects(owners, ref, nodes, model, len(owner_set) > 1)
        prefix = "、".join(subjects) + " · " if subjects else ""
        status_item = status_rows.get(ref)
        if status_item and status_item not in items and ref not in nodes and status_item["label"].startswith(label + " · "):
            label = status_item["label"]
        detail.append(text_leaf(identifier, prefix + " / ".join(DISCLOSURE.get(r, r) for r in roles) + "　" + label))
        binding = message(identifier, ref, snapshot)
        secondary = [target(owner) for owner in owners if owner != ref]
        if secondary:
            binding.setdefault("evidence_refs", []).extend(secondary)
        messages.append(binding)
    if choice["depth"] == "evidence":
        for i, (text, refs) in enumerate(source_rows(view, keys, source_names), 1):
            identifier = page_id + f"-citation-{i}"
            citations.append(text_leaf(identifier, text))
            messages.append({"node_id": identifier, "claim_kind": "synthesis", "evidence_refs": refs})
    panels = []
    citation_heading = "依据与出处"
    if len(view.get("sources", [])) == 1:
        source = view["sources"][0]
        citation_heading = "出处 · " + source_names.get(source["ref"], source["label"])
        messages.append({"node_id": page_id + "-citations-heading", "claim_kind": "synthesis",
                         "evidence_refs": [target(source["ref"])]})
    for key, heading, leaves in (("conditions", "适用条件与待核事项", detail), ("citations", citation_heading, citations)):
        if leaves:
            panels.append({"id": page_id + "-" + key, "type": "column", "padding": 12, "gap": 5,
                           "surface": {"fill": "diagram_band"},
                           "children": [text_leaf(page_id + "-" + key + "-heading", heading, "heading"), *leaves]})
    if len(panels) == 2:
        children.append({"id": page_id + "-references", "type": "grid", "gap": 16,
                         "columns": [{"fr": 1}, {"fr": 1}], "children": panels})
    else:
        children.extend(panels)
    page = {"id": page_id, "kind": "layout", "layout_version": "0.1", "job": view["task"],
            "notes": choice.get("notes", title), "design_brief": {"version": "0.1", "audience_move": view["task"], "messages": messages},
            "layout": {"id": page_id + "-body", "type": "column", "padding": padding,
                       "gap": 9, "children": children}}
    record = {"page_id": page_id, "model_id": model["model_id"], "model_revision": model["model_revision"],
              "model_type": model["model_type"], "selector_sha256": model["spec_sha256"], "scope_ref": model["scope_ref"],
              "depth": choice["depth"], "omitted_refs": view.get("omitted_refs", []), "connectors": connectors,
              "nodes": [{"ref": ref, "key": number, "role": nodes[ref]["role"]} for ref, number in numbers.items()]}
    return page, record


class LogicInputs:
    """Read and pin the inputs shared by analysis drawings and the author's own slides."""

    def __init__(self, run, selectors, output):
        from discovery_logic import project_logic
        self.output = external_target(output)
        self.run_path = local_input(Path(run) / "run.json").resolve(strict=True)
        if self.output.is_relative_to(self.run_path.parent):
            raise ValueError("author output must be outside the Run")
        if self.output.exists():
            raise ValueError("author output requires a new file")
        self.snapshot = Snapshot(self.run_path.parent)
        self.inputs, self.models, self.roots = {}, {}, set()
        for path in selectors:
            spec = self.capture(path)
            model = project_logic(self.snapshot, spec)
            key = model["model_id"], model["model_revision"]
            if key in self.models:
                raise ValueError(f"duplicate model version: {key}")
            self.models[key] = model
            self.roots.add(model["scope_ref"])
            self.roots.update(n["ref"] for n in spec["nodes"])
            for name in ("relation_refs", "argument_refs", "material_refs"):
                self.roots.update(spec[name])
        if not self.models:
            raise ValueError("expected at least one selected model")

    def capture(self, path):
        path = local_input(path).resolve(strict=True)
        raw = path.read_bytes()
        self.inputs[path] = raw
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)

    def location(self, path):
        base = self.output.parent
        return path.relative_to(base).as_posix() if path.is_relative_to(base) else str(path)

    def bind(self, author, refs, template_root, asset_root=None, tokens=None):
        adopted = [exact(r) for r in sorted(refs)]
        identity, frozen = run_identity(self.run_path, adopted, "frozen")
        sources = author.setdefault("sources", [])
        if not isinstance(sources, list):
            raise ValueError("author sources must be an array")
        sources.append({**RUN_SOURCE, "binding": {"kind": "run", "selection": "frozen",
                        "sha256": identity["sha256"], "run_id": self.snapshot.run["run_id"],
                        "refs": adopted, "ref": self.location(self.run_path)}})
        self.inputs[self.run_path] = self.snapshot.raw
        sources.extend({"id": f"logic-input-{i}", "revision": 1, "binding": {
            "kind": "local", "sha256": sha(raw), "ref": self.location(path)}}
            for i, (path, raw) in enumerate(self.inputs.items(), 1))
        report = preflight_document(author, template_root=template_root, source_root=self.output.parent,
                                    asset_root=asset_root, tokens=tokens)
        for page in report["pages"]:
            if not page["valid"]:
                error = ValueError(f"{page['page_id']}: {page['error']}; revise the content or layout")
                error.diagnostic = page["diagnostic"]
                raise error
        self.snapshot.validator.stable()
        frozen.validator.stable()
        if any(local_input(path).read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("input changed during author composition")
        return author


def compose_logic_author(run, selectors, edition_path, output, *, template_root=DEFAULT_TEMPLATE):
    """Generate diagrams for an explicit request to inspect the business logic."""
    inputs = LogicInputs(run, selectors, output)
    models, snapshot = inputs.models, inputs.snapshot
    refs = set(inputs.roots)
    edition = inputs.capture(edition_path)
    fields(edition, {"schema", "project_id", "audience", "pages"}, {"source_names"}, "edition")
    if edition["schema"] != "htr-logic-edition/1" or not isinstance(edition["pages"], list) or not edition["pages"]:
        raise ValueError("expected htr-logic-edition/1 and nonempty pages")
    source_names = edition.get("source_names", {})
    known_sources = {f"{s['id']}@{s['revision']}" for s in snapshot.run.get("sources", [])}
    if not isinstance(source_names, dict) or set(source_names) - known_sources:
        raise ValueError("source_names must map exact Run source versions to public names")
    for value in source_names.values():
        nonempty(value, "source name")
    brief = {"audience": nonempty(edition["audience"], "audience"), "palette_id": "classic"}
    if Path(template_root).resolve() == DEFAULT_TEMPLATE.resolve():
        brief["design_profile"] = profile_identity()
    _, _, tokens = load_template(template_root, resolve_profile_tokens({"brief": brief}))
    canvas = tokens["canvas"]
    pages, lineage = [], []
    for number, choice in enumerate(edition["pages"], 1):
        validated_page(choice, models, canvas)
        model = models[(choice["model_id"], choice["model_revision"])]
        page, record = page_content(number, choice, model, snapshot, source_names, canvas)
        pages.append(page)
        lineage.append(record)
        for bound in page["design_brief"]["messages"]:
            uses = ([bound["semantic_ref"]] if "semantic_ref" in bound else []) + bound.get("evidence_refs", [])
            for use in uses:
                obj = use["target_ref"]
                refs.add(f"{obj['id']}@{obj['revision']}")

    author = {"schema_version": "0.1", "project_id": nonempty(edition["project_id"], "project_id"), "revision": 1,
              "brief": {**brief, "artifact_purpose": "logic_review", "logic_edition": {"schema": "htr-logic-lineage/1",
                        "baseline": next(iter(models.values()))["baseline"], "pages": lineage}},
              "facts": {}, "pages": pages}
    return inputs.bind(author, refs, template_root)


def compose_report_author(run, selectors, draft, output, *, template_root=DEFAULT_TEMPLATE, asset_root=None, tokens=None):
    """Bind chosen BD inputs to the reporting author's own editable pages."""
    from presentation_sources import rebase_source_bindings
    from presentation_document import artifact_purpose

    inputs = LogicInputs(run, selectors, output)
    draft = local_input(draft).resolve(strict=True)
    author = inputs.capture(draft)
    if not isinstance(author, dict) or not isinstance(author.get("brief"), dict):
        raise ValueError("report-author requires an ordinary HTR author document with a brief and pages")
    if artifact_purpose(author["brief"]) == "logic_review":
        raise ValueError("analysis diagrams require a separately authored audience report")
    rebase_source_bindings(author, draft.parent, inputs.output.parent)
    lineage = []
    refs = set(inputs.roots)
    for i, model in enumerate(inputs.models.values(), 1):
        evidence = model["views"]["evidence"]
        refs.update(entry["ref"] for entry in evidence["evidence_ledger"])
        identity = {key: model[key] for key in ("model_id", "model_revision", "model_type", "spec_sha256")}
        lineage.append({**identity, "selector_ref": {"id": f"logic-input-{i}", "revision": 1}})
    author["brief"].update(artifact_purpose="audience_report", discovery_handoff={
        "baseline": next(iter(inputs.models.values()))["baseline"], "models": lineage, "source_ref": RUN_SOURCE})
    return inputs.bind(author, refs, template_root, asset_root or draft.parent, tokens)
