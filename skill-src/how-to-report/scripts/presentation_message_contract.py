"""Opt-in communication contracts projected from actual text and adopted sources.

No I/O, claim store, semantic approval or layout algorithm lives here.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
from xml.etree import ElementTree as ET

VERSION = "0.1"
KINDS = {"fact", "synthesis", "inference", "recommendation", "hypothesis", "unknown"}
DISCLOSURE_ROLES = {"rule", "observed_fact", "qualifier", "counterevidence", "alternative", "open_question", "confirmed_context"}
RELATIONS = {"supports", "qualifies", "contradicts", "contrasts_with", "precedes", "contains",
             "belongs_to", "originates_from", "depends_on", "applies_to", "same_scope_as"}


def _object(value, required, optional, where):
    if not isinstance(value, dict) or not required <= set(value) or set(value) - required - optional:
        raise ValueError(f"{where}: require {sorted(required)}, optional {sorted(optional)}")


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected nonempty text")


def _enum(value, choices, where):
    if not isinstance(value, str) or value not in choices:
        raise ValueError(f"{where}: unsupported value")


def _list(value, where, *, nonempty=False):
    if not isinstance(value, list) or nonempty and not value:
        raise ValueError(f"{where}: expected {'nonempty ' if nonempty else ''}array")
    return value


def _ids(value, where):
    for item in _list(value, where):
        _text(item, where)
    if len(set(value)) != len(value):
        raise ValueError(f"{where}: duplicate ID")
    return value


def _exact(value, where):
    _object(value, {"id", "revision"}, set(), where)
    _text(value["id"], where)
    if type(value["revision"]) is not int or value["revision"] < 1:
        raise ValueError(f"{where}: expected positive integer revision")
    return value["id"], value["revision"]


def _page_ref(value, where):
    _object(value, {"page_id", "node_id"}, set(), where)
    for part in value.values():
        _text(part, where)
    return value["page_id"], value["node_id"]


def _leaves(page):
    from presentation_topology import topology_label_id
    pending, result = [page.get("layout", {})], {}

    def add(node):
        if node["id"] in result:
            raise ValueError(f"duplicate message target ID on {page['id']}: {node['id']}")
        result[node["id"]] = node

    while pending:
        node = pending.pop()
        element = node.get("element", {})
        if node.get("type") == "leaf":
            if element.get("type") == "text":
                add(node)
            elif (element.get("type") == "component" and element.get("component") == "topology"
                  and element.get("layout") in ("tree", "layered", "cycle")
                  and element.get("variant", "default") == "default"):
                nodes = element.get("nodes")
                if not isinstance(nodes, list):
                    continue
                for entry in nodes:
                    if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or "label" not in entry:
                        # Fact-derived node IDs can still lower normally. Only
                        # literal author identities are persistent message targets.
                        continue
                    # Only project the label input. The graph's own annotations
                    # are not claims about each child. Actual rendered identity
                    # and text are independently checked by observe_message_page.
                    add({"id": topology_label_id(node["id"], entry["id"]), "type": "topology_label",
                         "element": {"type": "text", "text": entry["label"]}})
        pending.extend(node.get("children", []))
    return result


def validate_message_contract(document):
    """Validate only explicitly opted-in objects, without reading source files."""
    brief = document.get("brief", {})
    ma = brief.get("message_architecture")
    pages, messages, covered = {}, {}, set()
    sources = {s["id"]: s for s in document.get("sources", [])}

    def evidence(value, semantic=False):
        where = "message semantic_ref" if semantic else "message evidence_ref"
        _object(value, {"source_ref", "target_ref"} if semantic else {"source_ref"},
                set() if semantic else {"target_ref", "locator"}, where)
        identifier, revision = _exact(value["source_ref"], where)
        source = sources.get(identifier)
        if source is None or type(source.get("revision")) is not int or source["revision"] != revision:
            raise ValueError(f"{where}: exact author source revision mismatch")
        run = (source.get("binding") or {}).get("kind") == "run"
        if semantic and not run or run != ("target_ref" in value):
            raise ValueError(f"{where}: target_ref requires adopted Run binding")
        if "target_ref" in value:
            _exact(value["target_ref"], where)
        if "locator" in value:
            _text(value["locator"], where)

    for index, page in enumerate(document["pages"]):
        if "design_brief" not in page:
            continue
        if page.get("kind") != "layout":
            raise ValueError("design_brief requires a persistent layout page")
        db = page["design_brief"]
        _object(db, {"version", "audience_move", "messages"},
                {"relationship_ids", "previous_dependency", "next_transition", "audience_handoff"}, "design_brief")
        _enum(db["version"], {VERSION}, "design_brief.version")
        _text(db["audience_move"], "design_brief.audience_move")
        leaves = _leaves(page)
        pages[page["id"]] = (index, db, leaves)
        for message in _list(db["messages"], "design_brief.messages", nonempty=True):
            _object(message, {"node_id", "claim_kind"}, {"role", "semantic_ref", "wording", "evidence_refs", "preserve_node_ids"}, "message")
            node_id = message["node_id"]
            _text(node_id, "message.node_id")
            if node_id not in leaves or (page["id"], node_id) in messages:
                raise ValueError("message.node_id: expected unique text leaf or supported topology label on this page")
            _enum(message["claim_kind"], KINDS, "message.claim_kind")
            if "role" in message:
                _enum(message["role"], {"primary", "supporting"}, "message.role")
            if "semantic_ref" in message:
                evidence(message["semantic_ref"], True)
                _enum(message.get("wording"), {"verbatim", "adapted"}, "message.wording")
            elif "wording" in message:
                raise ValueError("message.wording requires semantic_ref")
            for use in _list(message.get("evidence_refs", []), "message.evidence_refs"):
                evidence(use)
            preserve = _ids(message.get("preserve_node_ids", []), "message.preserve_node_ids")
            if any(p not in leaves or p == node_id for p in preserve):
                raise ValueError("message.preserve_node_ids requires another text leaf or supported topology label on this page")
            covered.update([node_id, *preserve])
            messages[page["id"], node_id] = message
            leaf = leaves[node_id]
            for field in ("content_ref", "source_ref", "relation_ref"):
                if field in leaf and field in leaf["element"] and leaf[field] != leaf["element"][field]:
                    raise ValueError(f"message {node_id}: conflicting {field} annotations")
            content = leaf.get("content_ref", leaf["element"].get("content_ref"))
            if ("content_ref" in leaf or "content_ref" in leaf["element"]) and ("semantic_ref" not in message or content != message["semantic_ref"]):
                raise ValueError(f"message {node_id}: content_ref conflicts with semantic_ref")

    def target(value, where):
        pair = _page_ref(value, where)
        if pair not in messages:
            raise ValueError(f"{where}: target is not a bound page message")
        return pair

    selections = []
    if "message_architecture" in brief:
        _object(ma, {"version", "communication_intent", "audience_outcome", "top_level_messages"},
                {"delivery_context", "artifact_afterlife", "content_divergence", "relationship_ids"}, "message_architecture")
        _enum(ma["version"], {VERSION}, "message_architecture.version")
        for value in _list(ma["communication_intent"], "communication_intent", nonempty=True):
            _text(value, "communication_intent")
        for field in ("audience_outcome", "delivery_context", "artifact_afterlife"):
            if field in ma:
                _text(ma[field], field)
        if "audience" in brief:
            _text(brief["audience"], "brief.audience")
        if "content_divergence" in ma:
            _enum(ma["content_divergence"], {"preserve", "balanced", "reframe"}, "content_divergence")
        refs = [target(v, "top_level_messages") for v in _list(ma["top_level_messages"], "top_level_messages")]
        if len(set(refs)) != len(refs):
            raise ValueError("top_level_messages: duplicate target")
        selections.extend(_ids(ma.get("relationship_ids", []), "message_architecture.relationship_ids"))
    for pid, (index, db, leaves) in pages.items():
        if "audience_handoff" in db:
            handoff = db["audience_handoff"]
            _object(handoff, {"claim_node_id", "disclosures", "design_relation"}, set(), "audience_handoff")
            _text(brief.get("audience"), "audience_handoff brief.audience")
            _text(document["pages"][index].get("job"), "audience_handoff page.job")
            _text(handoff["design_relation"], "audience_handoff.design_relation")
            claim = handoff["claim_node_id"]
            _text(claim, "audience_handoff.claim_node_id")
            if not messages.get((pid, claim), {}).get("semantic_ref"):
                raise ValueError("audience_handoff claim requires a same-page message bound to an adopted Run semantic revision")
            seen_roles = set()
            for item in _list(handoff["disclosures"], "audience_handoff.disclosures"):
                _object(item, {"role", "node_id"}, set(), "audience_handoff disclosure")
                _enum(item["role"], DISCLOSURE_ROLES, "audience_handoff disclosure role")
                node = item["node_id"]
                _text(node, "audience_handoff disclosure node_id")
                message = messages.get((pid, node))
                pair = (item["role"], node)
                if pair in seen_roles or not message:
                    raise ValueError("audience_handoff disclosures require distinct (role, node_id) bound messages on this page")
                seen_roles.add(pair)
                if not message.get("semantic_ref") and not message.get("evidence_refs"):
                    raise ValueError("audience_handoff disclosure requires an exact semantic or evidence reference")
                if node != claim and item["role"] in {"confirmed_context", "rule", "observed_fact"} and message["claim_kind"] != "fact":
                    raise ValueError("audience_handoff observed facts, rules and confirmed context require claim_kind=fact")
        refs = [target(v, "previous_dependency") for v in _list(db.get("previous_dependency", []), "previous_dependency")]
        if len(set(refs)) != len(refs) or any(pages[p][0] >= index for p, _ in refs):
            raise ValueError("previous_dependency: expected distinct messages on earlier pages")
        if "next_transition" in db:
            nxt = db["next_transition"]
            _object(nxt, {"purpose"}, {"target"}, "next_transition")
            _text(nxt["purpose"], "next_transition.purpose")
            if "target" in nxt and pages[target(nxt["target"], "next_transition.target")[0]][0] <= index:
                raise ValueError("next_transition.target must be on a later page")
        selections.extend(_ids(db.get("relationship_ids", []), "design_brief.relationship_ids"))
    relations = {r["id"]: r for r in document.get("relations", [])}
    allowed = covered | set(sources) | set(document.get("facts", {}))
    adjacency = {}
    for identifier in set(selections):
        relation = relations.get(identifier)
        if relation is None:
            raise ValueError("relationship_ids: unknown relation or unsupported type")
        _enum(relation.get("type"), RELATIONS, "selected relation.type")
        a, b = relation.get("from"), relation.get("to")
        if not isinstance(a, str) or not isinstance(b, str) or a not in allowed or b not in allowed or a == b:
            raise ValueError("selected relation requires distinct covered text/fact/source endpoints")
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)
    remaining = set(adjacency)
    while remaining:
        pending, component = [next(iter(remaining))], set()
        while pending:
            node = pending.pop()
            if node not in component:
                component.add(node)
                pending.extend(adjacency[node] - component)
        if not component & {n for _, n in messages}:
            raise ValueError("selected relations contain a component without a message")
        remaining -= component
    for pid, (_, db, _) in pages.items():
        local = {n for p, n in messages if p == pid}
        local.update(n for m in db["messages"] for n in m.get("preserve_node_ids", []))
        for identifier in db.get("relationship_ids", []):
            if not local & {relations[identifier]["from"], relations[identifier]["to"]}:
                raise ValueError("page relationship must touch this page's covered text")
    return pages, messages, [relations[i] for i in sorted(set(selections))]


def resolve_message_contract(document, snapshot, facts):
    """Use the compiler's already verified source snapshot; never reopen a Run."""
    from presentation_document import _references, fact_dependencies
    pages, messages, relations = validate_message_contract(document)
    # Source IDs are unique; unused legacy declarations may have arbitrary
    # revision metadata. Validate exact revisions only for adopted message refs.
    bindings = {b["id"]: b for b in snapshot.bindings}
    dependencies = fact_dependencies(document)

    def evidence(use, semantic=False):
        identifier, revision = _exact(use["source_ref"], "source_ref")
        binding = bindings.get(identifier)
        if binding is None or type(binding["revision"]) is not int or binding["revision"] != revision:
            raise ValueError("message source_ref differs from the adopted source snapshot")
        result = {**deepcopy(use), "status": binding["status"]}
        if "target_ref" in use:
            key = _exact(use["target_ref"], "target_ref")
            entries = { _exact(e["target"], "source target"): e for e in binding["closure"]["dependencies"] }
            if key not in entries:
                raise ValueError("message target_ref is outside the adopted source closure")
            domain = snapshot.domains[(_exact(use["source_ref"], "source_ref"), key)]
            if semantic and not domain.startswith("semantic:"):
                raise ValueError("semantic_ref must target a semantic object")
            result.update(deepcopy(entries[key]))
            result.update(domain=domain, run_id=binding["run_id"], selection=binding["selection"],
                          currentness=binding["currentness"], closure_sha256=binding["closure_sha256"])
            result["dependency_states"] = [{"target": e["target"], "kind": e["object"].get("kind"),
                "status": e["object"].get("status"), "record": deepcopy(e["object"].get("record"))}
                for e in binding["closure"]["dependencies"]]
        return result

    resolved = {}
    for pair, message in messages.items():
        node = pages[pair[0]][2][pair[1]]
        result = deepcopy(message)
        if "semantic_ref" in message:
            adopted = evidence(message["semantic_ref"], True)
            obj = adopted["object"]
            if obj["kind"] in KINDS and obj["kind"] != message["claim_kind"]:
                raise ValueError("message claim_kind conflicts with adopted semantic kind")
            if message["wording"] == "verbatim" and "text" not in obj:
                raise ValueError("verbatim requires inline semantic text; text_ref requires adapted wording")
            result.update(semantic=adopted, kind_alignment="matching" if obj["kind"] in KINDS else "not_assessable")
        result["evidence"] = [evidence(use) for use in message.get("evidence_refs", [])]
        used = set()
        pending = list(_references(node["element"].get("runs", node["element"].get("text", ""))))
        while pending:
            identifier = pending.pop()
            if identifier not in used:
                used.add(identifier)
                pending.extend(dependencies[identifier])
        result["fact_chain"] = [{"id": i, "value": facts[i], "definition": deepcopy(document["facts"][i])} for i in sorted(used)]
        result["fact_source_gaps"] = [i for i in sorted(used) if not dependencies[i] and not document["facts"][i].get("source_ref")]
        node_source = node.get("source_ref", node["element"].get("source_ref"))
        if "source_ref" in node or "source_ref" in node["element"]:
            exact = _exact(node_source, "covered node.source_ref")
            uses = [message["semantic_ref"]] if "semantic_ref" in message else []
            uses += message.get("evidence_refs", [])
            permitted = {_exact(u["source_ref"], "source_ref") for u in uses}
            for fact in result["fact_chain"]:
                ref = fact["definition"].get("source_ref")
                if isinstance(ref, dict) and "revision" in ref:
                    permitted.add(_exact(ref, "fact source_ref"))
            if exact not in permitted:
                raise ValueError("covered node.source_ref is not used by its message")
        relation_ref = node.get("relation_ref", node["element"].get("relation_ref"))
        if ("relation_ref" in node or "relation_ref" in node["element"]) and not any(r["id"] == relation_ref and pair[1] in (r["from"], r["to"]) for r in relations):
            raise ValueError("covered node.relation_ref is not an incident selected relation")
        result["review_required"] = True
        result["semantic_quality"] = "not_assessed"
        result["unanchored_message"] = not (result.get("semantic") or result["evidence"] or result["fact_chain"])
        resolved[pair] = result
    for pid, (_, db, _) in pages.items():
        if "audience_handoff" not in db:
            continue
        handoff = db["audience_handoff"]
        claim = resolved[pid, handoff["claim_node_id"]]["semantic"]
        def key(ref):
            return ref["id"], ref["revision"]
        shown = {}
        for item in handoff["disclosures"]:
            msg = resolved[pid, item["node_id"]]
            refs = [msg["semantic"]] if msg.get("semantic") else []
            for ref in refs + msg["evidence"]:
                if ref.get("source_ref") == claim["source_ref"] and "target_ref" in ref:
                    shown.setdefault(key(ref["target_ref"]), set()).add(item["role"])
        records = [claim["object"].get("record", {})]
        uses = {key(r) for r in claim["object"].get("uses", [])}
        required = []
        for dep in claim["dependency_states"]:
            if key(dep["target"]) not in uses:
                continue
            kind, record = dep["kind"], dep.get("record") or {}
            if kind == "argument" and record.get("conclusion_ref") and key(record["conclusion_ref"]) == key(claim["target_ref"]):
                records.append(record)
            inquiry = record.get("inquiry", {})
            if (kind in {"unknown", "obligation"} and dep.get("status") not in {"verified", "invalidated"}
                    and inquiry.get("status") not in {"resolved", "waived"}):
                required.append((dep["target"], {"open_question"}))
            if kind == "hypothesis" and dep.get("status") != "invalidated":
                required.append((dep["target"], {"alternative"}))
        for record in records:
            required.extend((r, {"qualifier", "confirmed_context", "rule", "observed_fact"}) for r in record.get("condition_refs", []))
            required.extend((r, {"counterevidence", "alternative"}) for r in record.get("counter_refs", []))
        for ref, roles in required:
            if not shown.get(key(ref), set()) & roles:
                raise ValueError(f"audience_handoff {pid}: missing source disclosure for {key(ref)} ({sorted(roles)})")
    return {"pages": pages, "messages": resolved, "relations": deepcopy(relations), "observed": {}, "document": document}


def observe_message_page(page, contract, scene, mapping, svg, diagnostics, page_usage=None):
    """Bind the declarations to emitted text objects, refusing observable loss."""
    if page["id"] not in contract["pages"]:
        return None
    from presentation_typography import normalize_text_runs
    from presentation_document import resolve_text, evaluate_facts
    facts = evaluate_facts(contract["document"])
    elements, pending = {}, [(e, False) for e in scene.get("elements", [])]
    while pending:
        item, hidden = pending.pop()
        hidden = hidden or item.get("opacity") == 0 or item.get("metadata", {}).get("decorative") is True
        elements[item["id"]] = (item, hidden)
        pending.extend((c, hidden) for c in item.get("children", []))
    xml = ET.fromstring(svg)
    parents = {child: parent for parent in xml.iter() for child in parent}
    xmls = {}
    for element in xml.iter():
        xmls.setdefault(element.get("id"), []).append(element)
    observations = {}

    def actual(identifier):
        if identifier in observations:
            return observations[identifier]
        matches = [m for m in mapping if m.get("author_id") == identifier and m.get("kind") == "text"]
        item, hidden = elements.get(identifier, ({}, True))
        nodes = xmls.get(identifier, [])
        if hidden or item.get("type") != "text" or len(matches) != 1 or len(nodes) != 1 or nodes[0].tag.rsplit("}", 1)[-1] != "text":
            raise ValueError(f"message {identifier}: missing unique visible rendered text")
        ancestor = nodes[0]
        while ancestor is not None:
            if ancestor.get("opacity") is not None and float(ancestor.get("opacity")) == 0:
                raise ValueError(f"message {identifier}: invisible rendered text")
            ancestor = parents.get(ancestor)
        # Check paint on actual non-whitespace fragments, including rich runs.
        # A parent's fill=none can be overridden by a painted child; opacity=0
        # and display=none on an ancestor cannot. This is not a contrast or
        # occlusion proof, which remains part of visual review.
        def painted_fragment(value, context):
            if not value or not value.strip():
                return
            inherited = {}
            while context is not None:
                if context.get("display") == "none" or float(context.get("opacity", "1")) == 0:
                    raise ValueError(f"message {identifier}: nonpainted rendered text fragment")
                for field in ("fill", "fill-opacity", "visibility"):
                    if field in context.attrib and field not in inherited:
                        inherited[field] = context.get(field)
                context = parents.get(context)
            if (inherited.get("fill", "#000000") in {"none", "transparent"}
                    or float(inherited.get("fill-opacity", "1")) == 0
                    or inherited.get("visibility") in {"hidden", "collapse"}):
                raise ValueError(f"message {identifier}: nonpainted rendered text fragment")
        for fragment in nodes[0].iter():
            painted_fragment(fragment.text, fragment)
            painted_fragment(fragment.tail, parents.get(fragment))
        runs = item.get("runs", [{"text": item.get("text", "")}])
        text, _ = normalize_text_runs([{**r, "text": resolve_text(r["text"], facts)} for r in runs])
        if not text.strip():
            raise ValueError(f"message {identifier}: empty rendered text")
        # Hard paragraphs and wrapped lines are distinguished by the renderer's
        # actual paragraph metadata; soft wraps do not invent source newlines.
        paragraphs = [[]]
        for index, line in enumerate(nodes[0]):
            if index and "data-paragraph-space-before" in line.attrib:
                paragraphs.append([])
            paragraphs[-1].append("".join(line.itertext()))
        emitted = "\n".join("".join(lines) for lines in paragraphs)
        if emitted != text:
            raise ValueError(f"message {identifier}: emitted SVG text differs from the consumed character stream")
        mapped = matches[0]
        if (mapped.get("page_id") != page["id"] or mapped.get("svg_id") != identifier
                or str(mapped.get("source_shape_id")) != nodes[0].get("data-pptx-shape-id")):
            raise ValueError(f"message {identifier}: rendered object identity mismatch")
        # Native topology labels are still addressable SVG text. Verify the
        # precise geometry that will carry their text body in PowerPoint.
        parent = parents.get(nodes[0])
        embedded = parent is not None and parent.get("data-pptx-semantic-object") == "shape"
        if embedded or "native_text_owner" in mapped:
            owners = [m for m in mapping if m.get("kind") == "shape" and m.get("page_id") == page["id"]
                      and m.get("svg_id") == parent.get("id")] if embedded else []
            if (parent is None or len(owners) != 1 or xmls.get(parent.get("id")) != [parent]
                    or str(owners[0]["source_shape_id"]) != parent.get("data-pptx-shape-id")
                    or mapped.get("native_text_owner") != {k: owners[0][k] for k in ("svg_id", "source_shape_id")}):
                raise ValueError(f"message {identifier}: native text owner mismatch")
        observation = {"node_id": identifier, "text": emitted, "text_sha256": hashlib.sha256(emitted.encode("utf-8")).hexdigest(),
                       "object": deepcopy(mapped),
                       "rendered_line_lengths": [[len(line) for line in lines] for lines in paragraphs]}
        observations[identifier] = observation
        return observation

    result = {"contract_version": VERSION, "audience_move": page["design_brief"]["audience_move"],
              "semantic_quality": "not_assessed", "review_required": True, "messages": []}
    for message in page["design_brief"]["messages"]:
        resolved = deepcopy(contract["messages"][page["id"], message["node_id"]])
        rendered = actual(message["node_id"])
        if message.get("wording") == "verbatim" and rendered["text"] != resolved["semantic"]["object"]["text"]:
            raise ValueError(f"message {message['node_id']}: verbatim text differs from adopted semantic text")
        resolved.update(rendered)
        resolved["preserved"] = [actual(i) for i in message.get("preserve_node_ids", [])]
        result["messages"].append(resolved)
    if "audience_handoff" in page["design_brief"]:
        handoff = page["design_brief"]["audience_handoff"]
        observed = {m["node_id"]: m for m in result["messages"]}
        template_fields = {}
        for design in (page_usage or {}).get("template_design_sources", []):
            for target in design.get("field_targets", []):
                if target.get("observed"):
                    template_fields.setdefault(target["object_id"], []).append(
                        {"design": design["id"], "instance": design["node_id"], "field": target["field"]})

        def binding(node_id):
            msg = observed[node_id]
            refs = [msg["semantic"]] if msg.get("semantic") else []
            refs.extend(msg["evidence"])
            if not refs or any(r["status"] != "bytes_verified" for r in refs):
                raise ValueError(f"audience_handoff {node_id}: requires byte-verified source bindings")
            return {"node_id": node_id, "text_sha256": msg["text_sha256"], "object": msg["object"],
                    "template_fields": template_fields.get(node_id, []),
                    "refs": [{k: r[k] for k in ("source_ref", "target_ref", "locator", "run_id", "closure_sha256") if k in r}
                             for r in refs]}
        result["audience_handoff"] = {"audience": contract["document"]["brief"]["audience"],
                "page_job": page["job"], "audience_move": result["audience_move"],
                "design_relation": handoff["design_relation"], "claim": binding(handoff["claim_node_id"]),
                "disclosures": [{"role": d["role"], **binding(d["node_id"])} for d in handoff["disclosures"]],
                "actual_design": {k: deepcopy(v) for k, v in (page_usage or {}).items()
                                  if k in {"kind", "components", "template_designs", "grid", "chart_assets", "native_charts"}},
                "semantic_quality": "not_assessed"}
    contract["observed"][page["id"]] = observations
    diagnostics.update(message_contract=result, review_required=True)
    return [{"node_id": o["node_id"], "text_sha256": o["text_sha256"], "object": o["object"]} for o in observations.values()]


def project_message_architecture(contract, diagnostics):
    """Project actual message text/relations for normal Skill graph presentation."""
    document = contract["document"]
    if not contract["pages"] and "message_architecture" not in document.get("brief", {}):
        return None
    observed = contract["observed"]

    def target(ref):
        return {"page_id": ref["page_id"], **deepcopy(observed[ref["page_id"]][ref["node_id"]])}

    ma = deepcopy(document.get("brief", {}).get("message_architecture", {}))
    ma.update(contract_version=VERSION, semantic_quality="not_assessed", review_required=True,
              audience=document.get("brief", {}).get("audience"), audience_not_recorded="audience" not in document.get("brief", {}))
    ma["top_level_messages"] = [target(r) for r in ma.get("top_level_messages", [])]
    for diag in diagnostics:
        if diag["page_id"] not in contract["pages"]:
            continue
        db = contract["pages"][diag["page_id"]][1]
        out = diag["message_contract"]
        out["previous_dependency"] = [target(r) for r in db.get("previous_dependency", [])]
        if "next_transition" in db:
            out["next_transition"] = deepcopy(db["next_transition"])
            if "target" in db["next_transition"]:
                out["next_transition"]["target"] = target(db["next_transition"]["target"])
        out["relationship_ids"] = db.get("relationship_ids", [])
    nodes = {i: {"id": i, "page_id": p, **deepcopy(v)} for p, values in observed.items() for i, v in values.items()}
    for relation in contract["relations"]:
        for identifier in (relation["from"], relation["to"]):
            if identifier not in nodes:
                fact = document.get("facts", {}).get(identifier)
                source = next((s for s in document.get("sources", []) if s["id"] == identifier), None)
                nodes[identifier] = {"id": identifier, "kind": "fact" if fact is not None else "source", "declaration": deepcopy(fact if fact is not None else source)}
    messages = {node: message for (_, node), message in contract["messages"].items()}
    for identifier, message in messages.items():
        nodes[identifier].update({key: deepcopy(message[key]) for key in ("claim_kind", "role", "semantic_ref") if key in message})
    edges = []

    def same_target(left, right):
        # Run locators annotate an exact revision; they do not create another
        # object identity. The source validator already checked these records.
        return isinstance(left, dict) and (left.get("id"), left.get("revision")) == (right["id"], right["revision"])

    for relation in contract["relations"]:
        a, b = (messages.get(relation[field], {}).get("semantic") for field in ("from", "to"))
        matching = False
        if a and b and a["source_ref"] == b["source_ref"]:
            matching = any(link.get("type") == relation["type"] and same_target(link.get("target"), b["target_ref"])
                           for link in a["object"].get("links", []))
            for dependency in a["dependency_states"]:
                recorded = (dependency.get("record") or {}).get("relation", {})
                if (recorded.get("type") == relation["type"] and same_target(recorded.get("from_ref"), a["target_ref"])
                        and same_target(recorded.get("to_ref"), b["target_ref"])):
                    matching = True
        edges.append({**relation, "basis": "matching_source_relation" if matching else "author_declared_relation",
                      "semantic_quality": "not_assessed"})
    ma["logic_graph"] = {"nodes": list(nodes.values()), "edges": edges,
                         "scope": "actual covered text and selected author relations; source arguments remain intact in adopted semantic records"}
    return ma
