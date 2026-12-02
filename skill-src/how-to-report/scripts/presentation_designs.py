"""One discovery and compose adapter for measured and source-anchor designs.

Source prototypes stay separately addressable. A design is a derived version of
one prototype, not an extra independent source design or a visual verdict.
"""
from __future__ import annotations

import copy
from pathlib import Path

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template


def design_catalog(identifier=None, *, template_root=DEFAULT_TEMPLATE):
    from presentation_source_designs import _require_active
    if identifier is not None:
        _require_active(identifier)
    from presentation_template_designs import template_design_catalog
    records = []
    for item in template_design_catalog(template_root=template_root):
        records.append({**copy.deepcopy(item), "status": "high_level",
            "derivation_method": "measured-layout", "presentation_role": "derived-template-design",
            "compiler_ref": "scripts/presentation_template_designs.py",
            "schema_scope": "inline-on-describe", "preview_refs": [],
            "style_scope": "classic + report-14pt; solid fills only",
            "status_scope": "callable derived layout; per-page visual acceptance is separate",
            "source_relation": "derived version of source_id; original remains separately callable",
            "limitations": copy.deepcopy(item["unsupported"]),
            "recompose": "Rerun design-compose after changing source content, item counts, dates or relationships; normal build recalculates the saved layout."})
    from presentation_source_designs import source_design_catalog
    _, catalog, _ = load_template(template_root)
    for item in source_design_catalog(template_root=template_root):
        family = catalog["families"][item["family"]]
        variant = family["variants"][item["variant"]]
        records.append({**copy.deepcopy(item), "kind": "template-design", "version": "0.1", "status": "high_level",
            "purpose": item["description"], "relations": ["source-anchor", *variant.get("relations", [])],
            "executable": True, "presentation_role": "derived-template-design",
            "compiler_ref": "scripts/presentation_source_designs.py", "schema_scope": "inline-on-describe",
            "preview_refs": [], "content_schema": copy.deepcopy(family["content_schema"]),
            "fields_contract": copy.deepcopy(variant["fields"]),
            "style_scope": "classic + report-14pt; solid fills only; reviewed vector replacement policy",
            "status_scope": "callable source-anchor derivation; fixed topology, not semantic reflow or visual acceptance",
            "source_relation": "derived version of source_id; original remains separately callable",
            "compile_contract": "design-compose --output-template NEW_TEMPLATE -> ordinary author; build with global --template NEW_TEMPLATE",
            "limitations": [item["limits"], "Content changes require re-derivation; existing template copies do not remeasure their source fields.",
                            "Long labels may fail source capacity; no automatic text rewriting or font shrinking."],
            "example": {"design_request_version": "0.1", "project_id": "source-design-example", "brief": {"synthetic": True, "palette_id": "classic"},
                        "pages": [{"id": "source-example", "design": item["id"], "content": copy.deepcopy(variant["prototype_content"])}]},
            "recompose": "Rerun design-compose into a new template copy after content changes, then build with that copy."})
    for record in records:
        supported = record["derivation_method"] == "measured-layout" or record.get("block_capability", {}).get("supported") is True
        record["block_capability"] = {**record.get("block_capability", {}), "executable": supported,
            "scope": "geometry-free layout subtree; parent grid measures capacity; not a miniature full-page image" if supported else
                     "Source-anchor block embedding is not available through this entry; use the full-page derivation contract."}
        if supported:
            example = record["example"]
            record["block_request"] = copy.deepcopy(record.get("block_example", {"design_block_version": "0.1", **copy.deepcopy(example["pages"][0]),
                "include_heading": True, "brief": copy.deepcopy(example.get("brief", {})), "facts": copy.deepcopy(example.get("facts", {}))}))
            record["block_request"].pop("job", None)
            record["block_request"].pop("notes", None)
    records.sort(key=lambda record: record["id"])
    if identifier is not None:
        record = next((r for r in records if r["id"] == identifier), None)
        if record is None:
            raise TemplateInputError(f"unknown template design {identifier!r}")
        return record
    return records


def compose_design_block(request, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                         profile="report-14pt", asset_root=None):
    if not isinstance(request, dict) or request.get("design_block_version") != "0.1":
        raise TemplateInputError("design_block_version must be 0.1")
    if not isinstance(request.get("design"), str):
        raise TemplateInputError("design block requires a registered design ID")
    record = design_catalog(request["design"], template_root=template_root)
    if not record["block_capability"]["executable"]:
        raise TemplateInputError(record["block_capability"]["scope"])
    if record["derivation_method"] == "source-anchor":
        from presentation_source_designs import instantiate_source_design_block
        if request.get("config"):
            raise TemplateInputError("source-region blocks do not accept full-page config; use field_roles and parent layout constraints")
        return instantiate_source_design_block(request, template_root=template_root, tokens=tokens,
                                               profile=profile, asset_root=asset_root)
    from presentation_template_designs import instantiate_template_design_block
    return instantiate_template_design_block(request, template_root=template_root, tokens=tokens,
                                              profile=profile, asset_root=asset_root)


def compose_design_document(request, *, template_root=DEFAULT_TEMPLATE, output_template=None,
                            tokens=None, profile="report-14pt", asset_root=None, source_root=None):
    """Return a normal persistent author and the real derivation/preflight report."""
    from presentation_template_designs import instantiate_template_design
    from presentation_document import evaluate_facts, resolve_value, validate_document
    from presentation_library import profile_identity
    if not isinstance(request, dict) or request.get("design_request_version") != "0.1":
        raise TemplateInputError("design_request_version must be 0.1")
    allowed = {"design_request_version", "project_id", "revision", "brief", "facts", "sources", "pages"}
    if set(request) - allowed:
        raise TemplateInputError(f"unsupported design request fields: {sorted(set(request) - allowed)}")
    if not isinstance(request.get("pages"), list) or not request["pages"]:
        raise TemplateInputError("design pages must be a nonempty array")
    if not isinstance(request.get("project_id"), str) or not request["project_id"]:
        raise TemplateInputError("design project_id must be nonempty text")
    if not isinstance(request.get("brief", {}), dict):
        raise TemplateInputError("design brief must be an object")
    if profile != "report-14pt":
        raise TemplateInputError("derived designs require report-14pt")
    ids, measured, anchored = [], [], []
    catalog_by_id = {record["id"]: record for record in design_catalog(template_root=template_root)}
    for page in request["pages"]:
        if not isinstance(page, dict) or set(page) - {"id", "design", "content", "config", "job", "notes"}:
            raise TemplateInputError("design page requires id/design/content and optional config/job/notes")
        if not isinstance(page.get("design"), str):
            raise TemplateInputError("design page requires a registered design ID")
        if not isinstance(page.get("content"), dict):
            raise TemplateInputError("design page content must be an object")
        record = catalog_by_id.get(page["design"])
        if record is None:
            from presentation_source_designs import _require_active
            _require_active(page["design"])
            raise TemplateInputError(f"unknown template design {page['design']!r}")
        (measured if record["derivation_method"] == "measured-layout" else anchored).append((page, record))
        ids.append(page.get("id"))
    if any(not isinstance(identifier, str) or not identifier for identifier in ids) or len(ids) != len(set(ids)):
        raise TemplateInputError("design page IDs must be nonempty unique strings")
    if anchored and output_template is None:
        raise TemplateInputError("source-anchor designs require --output-template NEW_TEMPLATE and subsequent build with --template NEW_TEMPLATE")
    if anchored and tokens is not None:
        raise TemplateInputError("source-anchor designs use report-14pt and the selected palette; custom tokens are unsupported")
    author = {"schema_version": "0.1", "project_id": request["project_id"], "revision": request.get("revision", 1),
              "brief": copy.deepcopy(request.get("brief", {})), "sources": copy.deepcopy(request.get("sources", [])),
              "facts": copy.deepcopy(request.get("facts", {})), "pages": []}
    author["brief"]["design_profile"] = profile_identity(profile)
    author["brief"].setdefault("palette_id", "classic")
    # Source-anchor derivation writes a separate template. Invalid evidence must
    # be rejected before that write, not only by the final geometry preflight.
    validate_document(author)
    from presentation_sources import SourceSnapshot
    source_snapshot = SourceSnapshot(author, source_root)
    facts = evaluate_facts(author)
    report = {"design_version": "0.1", "valid": False, "pages": [], "methods": {}, "visual_acceptance": "not_assessed"}
    pages_by_id = {}
    if measured:
        adapted = {**request, "pages": [page for page, _ in measured]}
        derived, detail = instantiate_template_design(adapted, template_root=template_root, tokens=tokens,
                                                      profile=profile, asset_root=asset_root, source_root=source_root)
        pages_by_id.update((page["id"], page) for page in derived["pages"])
        report["methods"]["measured-layout"] = detail
        report["pages"].extend(detail["pages"])
    build_template = Path(template_root).resolve()
    if anchored:
        from presentation_source_designs import derive_source_designs
        source_request = {"source_design_version": "0.1", "project_id": request["project_id"],
            "palette_id": author["brief"]["palette_id"], "pages": [{"id": page["id"], "family": record["family"],
                "variant": record["variant"], "content": resolve_value(page["content"], facts),
                **({"job": page["job"]} if "job" in page else {})} for page, record in anchored]}
        derived, detail = derive_source_designs(source_request, template_root=template_root, output_template=output_template)
        for page, (original, record) in zip(derived["pages"], anchored):
            page["template"]["content"] = copy.deepcopy(original["content"])
            if "config" in original:
                page["template"]["config"] = copy.deepcopy(original["config"])
            if "notes" in original:
                page["notes"] = copy.deepcopy(original["notes"])
            page["template_design_source"] = {"id": record["id"], "source_id": record["source_id"],
                "version": "0.1", "content": copy.deepcopy(original["content"]), "config": copy.deepcopy(original.get("config", {}))}
            pages_by_id[original["id"]] = page
        report["methods"]["source-anchor"] = detail
        report["pages"].extend({**page, "page_id": page["id"]} for page in detail["pages"])
        build_template = Path(output_template).resolve()
        author["brief"]["source_design"] = copy.deepcopy(derived["brief"]["source_design"])
    author["pages"] = [pages_by_id[identifier] for identifier in ids]
    for number, page in enumerate(author["pages"], 1):
        pending = [page.get("layout", {})]
        while pending:
            node = pending.pop()
            if node.get("id") == page["id"] + "--page_number":
                node["element"]["text"] = str(number)
            pending.extend(node.get("children", []))
    author["brief"]["template_design_usage"] = [{"page_id": page["id"], "design_id": page["design"],
        "source_id": "template." + page["design"].split(".", 1)[1]} for page in request["pages"]]
    validate_document(author)
    from presentation_preflight import preflight_document
    report["preflight"] = preflight_document(author, template_root=build_template, tokens=tokens,
                                             asset_root=asset_root, source_root=source_root)
    source_snapshot.stable()
    report["valid"] = report["preflight"]["valid"]
    if not report["valid"]:
        from presentation_template_designs import TemplateDesignError
        raise TemplateDesignError("derived design exceeds a measured geometry or rendering constraint", report)
    report["pages"].sort(key=lambda page: ids.index(page["page_id"]))
    report["build_template"] = str(build_template)
    report["asset_root"] = str(Path(asset_root).resolve()) if asset_root else None
    report["recompose"] = "Rerun design-compose after source content or semantic structure changes, then build the returned author."
    return author, report
