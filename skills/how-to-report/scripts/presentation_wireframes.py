"""Finite structure prototypes lowered to the existing measured layout language."""
from __future__ import annotations

import copy
import json

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint, read_json
from presentation_grid_planner import _block_tree, _id, _keys
from presentation_layout import COMMON, LIMITS, validate_layout_page

VERSION = "0.1"
SIZES = COMMON - {"id", "type", "metadata", "source_ref", "content_ref", "relation_ref"}
STRUCTURE = SIZES | {"id", "type", "children", "padding", "gap", "align", "justify", "paint_order", "columns", "rows", "row_gap", "column_gap"}
TYPES = {"text", "image", "chart", "component", "shape", "layout", "canvas_svg"}
RELATIONS = {"parallel", "precedes", "contains", "applies_to"}


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise TemplateInputError(f"{where}: nonempty text required")
    return value


def validate_definition(definition):
    _keys(definition, {"wireframe_version", "id", "version", "label", "purpose", "slots", "reading_order", "relationships", "layout"}, "wireframe")
    if definition.get("wireframe_version") != VERSION or definition.get("version") != VERSION:
        raise TemplateInputError("wireframe versions must be 0.1")
    _id(definition.get("id"), "wireframe.id")
    _text(definition.get("label"), "wireframe.label")
    purposes = definition.get("purpose")
    if not isinstance(purposes, list) or not purposes:
        raise TemplateInputError("wireframe.purpose requires text entries")
    for value in purposes:
        _text(value, "purpose")
    slots = definition.get("slots")
    if not isinstance(slots, list) or not 1 <= len(slots) <= LIMITS["children"]:
        raise TemplateInputError("wireframe.slots requires 1..64 slots")
    ids = set()
    for slot in slots:
        _keys(slot, {"id", "role", "required", "content_types"}, "slot")
        sid = _id(slot.get("id"), "slot.id")
        if sid in ids or type(slot.get("required")) is not bool:
            raise TemplateInputError("duplicate slot or invalid required flag")
        ids.add(sid)
        _text(slot.get("role"), "slot.role")
        types = slot.get("content_types")
        if not isinstance(types, list) or not types or any(not isinstance(t, str) or t not in TYPES for t in types) or len(set(types)) != len(types):
            raise TemplateInputError("slot.content_types requires distinct supported kinds")
    # Inspect before recursive copying: reject deep/cyclic SDK trees normally.
    stack = [(definition.get("layout"), 0)]; seen = set(); order = []; count = 0
    while stack:
        node, depth = stack.pop(); count += 1
        if not isinstance(node, dict) or depth > LIMITS["depth"] or count > LIMITS["nodes"]:
            raise TemplateInputError("wireframe exceeds layout node/depth limits")
        nid = _id(node.get("id"), "structure.id")
        if nid in seen:
            raise TemplateInputError("duplicate structure ID")
        seen.add(nid)
        kind = node.get("type")
        if kind == "slot":
            _keys(node, SIZES | {"id", "type"}, "slot position")
            if nid not in ids:
                raise TemplateInputError("undeclared layout slot")
            order.append(nid)
        else:
            _keys(node, STRUCTURE, "structure")
            if not isinstance(kind, str) or kind not in {"row", "column", "grid", "overlay"} or nid in ids:
                raise TemplateInputError("structure requires a distinct row/column/grid/overlay ID")
            children = node.get("children")
            if not isinstance(children, list) or not children:
                raise TemplateInputError("structure requires children")
            stack.extend((child, depth+1) for child in reversed(children))
    if set(order) != ids or definition.get("reading_order") != order:
        raise TemplateInputError("reading_order must equal the complete structural slot order")
    relationships = definition.get("relationships", [])
    if not isinstance(relationships, list) or len(relationships) > LIMITS["nodes"]:
        raise TemplateInputError("invalid structural relationships")
    rid = set()
    for relation in relationships:
        _keys(relation, {"id", "from", "to", "type"}, "relationship")
        identifier = _id(relation.get("id"), "relationship.id")
        if identifier in rid or not isinstance(relation.get("type"), str) or relation["type"] not in RELATIONS:
            raise TemplateInputError("invalid structural relation ID/type")
        rid.add(identifier)
        if any(not isinstance(relation.get(k), str) or relation[k] not in seen for k in ("from", "to")) or relation["from"] == relation["to"]:
            raise TemplateInputError("structural relationship endpoints must exist and differ")
    def sample(node):
        out = copy.deepcopy(node)
        if node["type"] == "slot":
            out.update(type="leaf", element={"type": "text", "text": "Structure"})
        else:
            out["children"] = [sample(c) for c in node["children"]]
        return out
    validate_layout_page({"id": "prototype", "kind": "layout", "layout_version": VERSION, "layout": sample(definition["layout"])})
    return definition


def definitions():
    from presentation_library import SYSTEM
    items = read_json(SYSTEM / "registry.json").get("wireframes", [])
    if not isinstance(items, list):
        raise TemplateInputError("wireframes registry must be an array")
    result = {}
    for item in items:
        validate_definition(item)
        if item["id"] in result:
            raise TemplateInputError("duplicate wireframe registry ID")
        result[item["id"]] = item
    return result


def wireframe_catalog(identifier=None):
    from presentation_library import SYSTEM
    records = []
    for key, value in definitions().items():
        record = {"id": key, "kind": "wireframe", "version": VERSION, "status": "high_level", "executable": True,
                  "label": value["label"], "purpose": " / ".join(value["purpose"]), "relations": [r["type"] for r in value.get("relationships", [])],
                  "asset_layer": "wireframe", "preview_refs": [], "compiler_ref": "scripts/presentation_wireframes.py",
                  "compile_contract": "wireframe-compose -> persistent layout -> production-lock -> computed build",
                  "definition_sha256": fingerprint(value), "hash_method": "sha256-canonical-json",
                  "presentation_role": "structure-prototype", "validation": {"semantic_quality": "not_assessed"}}
        if identifier == key:
            record["contract"] = copy.deepcopy(value)
            example = read_json(SYSTEM / "examples/wireframes.json")
            example["pages"] = [p for p in example["pages"] if p["wireframe"] == key]
            record["example"] = example
            return record
        records.append(record)
    if identifier is not None:
        raise TemplateInputError(f"unknown wireframe {identifier!r}")
    return records


def lower_source(source, page_id, *, check_builtin=True):
    """Reconstruct the saved source; used by both compose and registration."""
    _keys(source, {"mode", "definition", "definition_sha256", "bindings"}, "wireframe_source")
    if source.get("mode") not in ("builtin", "task-local"):
        raise TemplateInputError("invalid wireframe source mode")
    definition = validate_definition(source.get("definition"))
    if source.get("definition_sha256") != fingerprint(definition):
        raise TemplateInputError("wireframe definition hash mismatch")
    if check_builtin and source["mode"] == "builtin" and definitions().get(definition["id"]) != definition:
        raise TemplateInputError("registered wireframe definition changed; explicitly recompose")
    bindings = source.get("bindings")
    slots = {s["id"]: s for s in definition["slots"]}
    if not isinstance(bindings, dict) or set(bindings) - slots.keys():
        raise TemplateInputError("unknown wireframe bindings")
    mapping = {}; all_mapping = {}
    def visit(node, parent=None):
        if node["type"] == "slot":
            sid = node["id"]
            if sid not in bindings:
                if slots[sid]["required"] or parent not in ("column", "overlay"):
                    raise TemplateInputError("missing required slot or optional omission outside column/overlay")
                return None
            block = bindings[sid]
            lowered = _block_tree(block)
            kind = "layout" if "layout" in block else block["element"]["type"]
            if kind not in slots[sid]["content_types"]:
                raise TemplateInputError(f"{sid}: binding kind not allowed")
            for key in SIZES & node.keys():
                if key in lowered and lowered[key] != node[key]:
                    raise TemplateInputError("binding conflicts with structural size constraint")
                lowered[key] = copy.deepcopy(node[key])
            mapping[sid] = lowered["id"]; all_mapping[sid] = lowered["id"]
            return lowered
        result = copy.deepcopy({k: v for k, v in node.items() if k != "children"})
        result["id"] = f"{page_id}--wf--{node['id']}"
        all_mapping[node["id"]] = result["id"]
        result["children"] = [c for child in node["children"] if (c := visit(child, node["type"])) is not None]
        if "paint_order" in node:
            result["paint_order"] = [all_mapping[key] for key in node["paint_order"] if key in all_mapping]
        if not result["children"]:
            raise TemplateInputError("optional omission leaves an empty container; revise the structure explicitly")
        return result
    layout = visit(definition["layout"])
    page = {"id": page_id, "kind": "layout", "layout_version": VERSION, "layout": layout}
    validate_layout_page(page)
    report = {"id": definition["id"], "version": VERSION, "source_mode": source["mode"],
              "definition_sha256": source["definition_sha256"], "hash_method": "sha256-canonical-json",
              "request_sha256": fingerprint(source), "slots": mapping,
              "reading_order": [mapping[s] for s in definition["reading_order"] if s in mapping],
              "omitted_slots": [s for s in definition["reading_order"] if s not in mapping],
              "omitted_relationship_ids": [r["id"] for r in definition.get("relationships", []) if r["from"] not in all_mapping or r["to"] not in all_mapping],
              "relationships": [{**r, "from": all_mapping[r["from"]], "to": all_mapping[r["to"]]} for r in definition.get("relationships", []) if r["from"] in all_mapping and r["to"] in all_mapping],
              "semantic_quality": "not_assessed"}
    return page, report


def validate_source_refs(document, *, snapshot=None):
    """Validate explicit frozen annotations without reopening any adopted source.

    Unregistered custom pages may retain an older prototype as provenance. Its
    bounded source still validates, but it need not equal the current layout or
    current builtin registry. Fact uses already pass the document's whole-page
    reference walk; this checks source/content/relation annotations specifically.
    """
    from presentation_message_contract import _exact
    sources = {s["id"]: s for s in document.get("sources", [])}
    relations = {r["id"] for r in document.get("relations", [])}

    def source_ref(ref):
        if isinstance(ref, str):
            identifier = ref.split("#", 1)[0]
            source = sources.get(identifier)
            if source is None or source.get("binding") is not None:
                raise TemplateInputError("wireframe source_ref needs a known source and exact bound revision")
            return identifier, None
        identifier, revision = _exact(ref, "wireframe source_ref")
        source = sources.get(identifier)
        if source is None or type(source.get("revision")) is not int or source["revision"] != revision:
            raise TemplateInputError("wireframe source_ref author revision mismatch")
        return identifier, revision

    for page in document["pages"]:
        if "wireframe_source" not in page:
            continue
        if page.get("kind") != "layout":
            raise TemplateInputError("wireframe_source requires a layout page")
        lowered, _ = lower_source(page["wireframe_source"], page["id"], check_builtin=False)
        pending = [lowered["layout"]]
        while pending:
            node = pending.pop()
            for field in ("source_ref", "content_ref", "relation_ref"):
                if field in node and field in node.get("element", {}) and node[field] != node["element"][field]:
                    raise TemplateInputError(f"wireframe node and element have conflicting {field}")
            for annotated in (node, node.get("element", {})):
                if "source_ref" in annotated:
                    source_ref(annotated["source_ref"])
                if "relation_ref" in annotated:
                    relation = annotated["relation_ref"]
                    if not isinstance(relation, str) or relation not in relations:
                        raise TemplateInputError("wireframe relation_ref must name an existing author relation")
                if "content_ref" in annotated:
                    use = annotated["content_ref"]
                    _keys(use, {"source_ref", "target_ref"}, "wireframe content_ref")
                    source_key = _exact(use.get("source_ref"), "wireframe content_ref.source_ref")
                    source_ref(use["source_ref"])
                    target_key = _exact(use.get("target_ref"), "wireframe content_ref.target_ref")
                    if (sources[source_key[0]].get("binding") or {}).get("kind") != "run":
                        raise TemplateInputError("wireframe content_ref requires an adopted Run source")
                    if snapshot is not None:
                        domain = snapshot.domains.get((source_key, target_key))
                        if not isinstance(domain, str) or not domain.startswith("semantic:"):
                            raise TemplateInputError("wireframe content_ref is outside the adopted semantic closure")
            pending.extend(node.get("children", []))
            interior = node.get("element", {}).get("interior")
            if isinstance(interior, dict):
                pending.append(interior)


def observe_wireframe_page(page, layout_report):
    """Project only mappings supported by the actual solved persistent tree."""
    lowered, declared = lower_source(page["wireframe_source"], page["id"], check_builtin=False)
    matched = lowered["layout"] == page["layout"]
    registered = page.get("registration") is not None
    result = {k: declared[k] for k in ("id", "version", "source_mode", "definition_sha256", "hash_method", "request_sha256")}
    result.update(source_match=matched, registration_mode="registered" if registered else "custom",
                  semantic_quality="not_assessed", reading_order_scope="declared slot-root traversal, not target-host accessibility order")
    if not matched:
        result["mapping_status"] = "not_applied_to_custom_layout"
        return result
    nodes = {node["node_id"]: node for node in layout_report["nodes"]}
    if any(node_id not in nodes for node_id in declared["slots"].values()):
        raise TemplateInputError("wireframe slot missing from actual layout report")
    result.update({k: copy.deepcopy(declared[k]) for k in ("slots", "reading_order", "relationships", "omitted_slots", "omitted_relationship_ids")})
    scopes = [{"node_id": node["node_id"], "child_order": list(node["child_order"]),
               "paint_order": list(node["paint_order"])} for node in layout_report["nodes"] if "paint_order" in node]
    if scopes:
        result["paint_scopes"] = scopes
    result["mapping_status"] = "observed_layout"
    result["slot_frames"] = {slot: {"node_id": nid, "frame": copy.deepcopy(nodes[nid]["frame"]), "path": nodes[nid]["path"]}
                             for slot, nid in declared["slots"].items()}
    return result


def compose_wireframe_document(request, *, template_root=DEFAULT_TEMPLATE, tokens=None, profile=None, asset_root=None):
    from presentation_document import validate_document
    from presentation_library import profile_identity
    from presentation_preflight import preflight_document
    _keys(request, {"wireframe_request_version", "project_id", "revision", "brief", "sources", "facts", "relations", "pages", "assets"}, "wireframe request")
    if request.get("wireframe_request_version") != VERSION:
        raise TemplateInputError("wireframe_request_version must be 0.1")
    pages = request.get("pages")
    if not isinstance(pages, list) or not pages:
        raise TemplateInputError("wireframe pages required")
    author = {"schema_version": "0.1", "project_id": request.get("project_id"), "revision": request.get("revision", 1),
              **{k: copy.deepcopy(request.get(k, {} if k in {"brief", "facts"} else [])) for k in ("brief", "sources", "facts", "relations")}, "pages": []}
    if "assets" in request:
        author["assets"] = copy.deepcopy(request["assets"])
    if profile:
        author["brief"]["design_profile"] = profile_identity(profile)
    reports = []
    for page in pages:
        _keys(page, {"id", "job", "notes", "intent", "title", "wireframe", "bindings", "design_brief"}, "wireframe page")
        pid = _id(page.get("id"), "page.id")
        selected = page.get("wireframe")
        if isinstance(selected, str):
            definition = definitions().get(selected)
            if definition is None:
                raise TemplateInputError("unknown builtin wireframe")
            mode = "builtin"
        else:
            definition = validate_definition(selected); mode = "task-local"
        source = {"mode": mode, "definition": copy.deepcopy(definition), "definition_sha256": fingerprint(definition), "bindings": copy.deepcopy(page.get("bindings"))}
        lowered, report = lower_source(source, pid)
        lowered.update({k: copy.deepcopy(page[k]) for k in ("job", "notes", "intent", "title", "design_brief") if k in page})
        lowered["wireframe_source"] = source
        author["pages"].append(lowered); reports.append(report)
    validate_document(author)
    check = preflight_document(author, template_root=template_root, tokens=tokens, asset_root=asset_root, source_root=asset_root)
    if not check["valid"]:
        raise TemplateInputError("wireframe measured preflight failed: " + json.dumps(check["pages"], ensure_ascii=False))
    return author, {"wireframe_version": VERSION, "valid": True, "pages": reports, "preflight": check, "semantic_quality": "not_assessed"}
