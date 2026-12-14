"""Read-only layout feedback through the normal lowering and SVG validation path.

No project, runtime manifest, PowerPoint file or target-software image is built.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import sys
from time import perf_counter

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint, load_template, read_json


def preflight_document(document, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                       page_ids=None, asset_root=None, geometry_policy="computed", page_observer=None, source_root=None):
    started = perf_counter()
    from presentation_document import validate_document, evaluate_facts, resolve_text, resolve_value, resolve_document_fact_bindings
    from presentation_library import resolve_profile_tokens, SYSTEM
    from presentation_layout import lower_layout_page
    from presentation_composition import expand_page
    from presentation_svg import SceneRenderer
    from presentation_text_profile import validate_profile_text_floor
    from presentation_palette import apply_palette

    # Installed packages materialize shared helpers beside these scripts. Source
    # checkouts keep them in shared/scripts; read-only preflight has no write
    # boundary call to initialize that path as build does.
    shared = Path(__file__).resolve().parents[2] / "shared/scripts"
    if shared.is_dir() and str(shared) not in sys.path:
        sys.path.insert(0, str(shared))
    if geometry_policy not in {"computed", "legacy-replay"}:
        raise TemplateInputError("geometry_policy must be computed or legacy-replay")
    from presentation_sources import SourceSnapshot, _path
    source = _path(str(Path(document).absolute()), None) if isinstance(document, (str, Path)) else None
    data = read_json(source) if source else copy.deepcopy(document)
    validate_document(data)
    source_snapshot = SourceSnapshot(data, source_root or (source.parent if source else None), source)
    from presentation_wireframes import validate_source_refs
    validate_source_refs(data, snapshot=source_snapshot)
    selected = set(page_ids or [page["id"] for page in data["pages"]])
    unknown = selected - {page["id"] for page in data["pages"]}
    if unknown:
        raise TemplateInputError(f"unknown page IDs: {sorted(unknown)}")
    read_finished = perf_counter()
    resolved_tokens = resolve_profile_tokens(data, tokens)
    profile_snapshot = None
    if data.get("brief", {}).get("design_profile") is not None:
        profile_snapshot = Path(resolved_tokens).read_bytes()
        if hashlib.sha256(profile_snapshot).hexdigest() != data["brief"]["design_profile"]["sha256"]:
            raise TemplateInputError("profile bytes changed after verification")
    root, catalog, values = load_template(template_root, resolved_tokens)
    if profile_snapshot is not None:
        if fingerprint(values) != fingerprint(json.loads(profile_snapshot.decode("utf-8"))):
            raise TemplateInputError("loaded tokens differ from declared profile snapshot")
    if data.get("brief", {}).get("palette_id") is not None:
        values = apply_palette(values, data["brief"]["palette_id"])
    if data.get("brief", {}).get("theme_pack") is not None:
        from presentation_theme_pack import apply_theme_pack
        values = apply_theme_pack(
            values,
            data["brief"]["theme_pack"],
            base_dir=asset_root or source_root or (source.parent if source else None),
            confidentiality_level=data.get("brief", {}).get("confidentiality_level"),
        )
    from presentation_ui_blocks import expand_ui_blocks_in_document
    authored_hash = fingerprint(data)
    facts = evaluate_facts(data)
    try:
        resolved_data, fact_binding_report = resolve_document_fact_bindings(data, facts, enforce_strict=False)
    except ValueError as exc:
        raise TemplateInputError(str(exc)) from exc
    assets = asset_root or (source.parent if source else None)
    authored_pages = {p["id"]: p for p in resolved_data["pages"]}
    data, _ = expand_ui_blocks_in_document(resolved_data, tokens=values, asset_root=assets)
    from presentation_registration import validate_registered, stable_registrations
    registrations = validate_registered(data, template_root=root, values=values, geometry_policy=geometry_policy)
    prepared = perf_counter()
    canvas = (values["canvas"]["width"], values["canvas"]["height"])
    from presentation_visual_assets import VisualAssetSnapshot
    visual_snapshot = VisualAssetSnapshot(data, assets)
    reports = []
    for index, page in enumerate(data["pages"], 1):
        if page["id"] not in selected:
            continue
        page_started = perf_counter()
        stage_started = page_started
        stage = "layout"
        timings = {}
        result = {"page_id": page["id"], "valid": False, "timings_ms": timings}
        try:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", page["id"]):
                raise TemplateInputError(f"{page['id']}: page ID must be a safe stable filename identifier")
            kind = page.get("kind", "scene")
            if kind not in {"layout", "scene", "template"}:
                raise TemplateInputError(f"{page['id']}: unsupported page kind")
            scene = page
            if kind == "layout":
                scene, result["layout"] = lower_layout_page(
                    page, facts, canvas, values, asset_root=assets,
                    authored_page=authored_pages[page["id"]] if geometry_policy == "computed" else None)
            elif kind == "scene" and geometry_policy == "computed":
                from presentation_recipes import lower_recipe_page
                recipe = page.get("recipe_source")
                if not isinstance(recipe, dict):
                    error = TemplateInputError("computed geometry requires a layout tree or saved recipe source")
                    error.diagnostic = {"code": "computed_geometry_required", "node_id": page["id"],
                                        "path": f"pages[{index-1}]", "reason": str(error)}
                    raise error
                if recipe.get("id") != page["id"]:
                    raise TemplateInputError("recipe_source.id must match page ID")
                scene = lower_recipe_page(recipe, values, facts, index, len(data["pages"]),
                                          schema=read_json(SYSTEM / "recipe-request.schema.json"))
                result["layout"] = {"algorithm_version": "recipe-0.1", "recipe": recipe["recipe"]}
            timings[stage] = (perf_counter()-stage_started)*1000
            stage, stage_started = "component_expansion", perf_counter()
            expanded = expand_page(scene, facts, canvas, values) if kind != "template" else None
            timings[stage] = (perf_counter()-stage_started)*1000
            stage, stage_started = "render_validation", perf_counter()
            if kind == "template":
                from presentation_compiler import _template_parameters
                from report_ppt import render_page, validate_document as validate_template
                parameters = _template_parameters(page.get("template", {}), catalog, facts, f"pages.{index-1}.template")
                parameters.update(id=page["id"], notes=resolve_text(page.get("notes", ""), facts))
                wrapper = {"schema_version": 1, "template_id": catalog["template_id"], "pages": [parameters]}
                valid = validate_template(wrapper, catalog, root)["pages"][0]
                svg, _, _ = render_page(valid, catalog, values, root, index, assets)
            else:
                svg, mapping, _ = SceneRenderer(expanded, values, assets, resolve_text, resolve_value, facts, visual_assets=visual_snapshot,
                                          literal_list_markers=geometry_policy == "computed").render()
                result["canvas_svgs"] = [copy.deepcopy(m["canvas_svg"]) for m in mapping if "canvas_svg" in m]
            validate_profile_text_floor(data, page, svg, geometry_policy)
            # Use the compiler's exact diagnostic path. Lowering loses semantic
            # roles, while the authored tree lacks generated labels and marks.
            from presentation_content_diagnostics import analyze_page
            diagnostics = analyze_page(
                page, expanded, values, facts, layout_report=result.get("layout"),
                rendered_svg=svg, authored_page=authored_pages[page["id"]],
            )
            for key in ("visual_field", "attention_contract", "body_geometry",
                        "rendered_svg_chars", "occupancy", "warnings"):
                result[key] = diagnostics[key]
            timings[stage] = (perf_counter()-stage_started)*1000
            if page_observer is not None:
                stage, stage_started = "measurement", perf_counter()
                result["measurement"] = page_observer(page=page, scene=expanded, svg=svg,
                    tokens=values, facts=facts, layout_report=result.get("layout"), canvas=canvas)
                timings[stage] = (perf_counter()-stage_started)*1000
            result["valid"] = True
        except (ValueError, TypeError, KeyError, OSError) as exc:
            timings[stage] = (perf_counter()-stage_started)*1000
            result["error"] = str(exc)
            result["diagnostic"] = copy.deepcopy(getattr(exc, "diagnostic", {
                "code": "layout_preflight_failed", "node_id": page["id"], "reason": str(exc)}))
            result["diagnostic"].update(page_id=page["id"], stage=stage)
        timings["total"] = (perf_counter()-page_started)*1000
        reports.append(result)
    if profile_snapshot is not None and Path(resolved_tokens).read_bytes() != profile_snapshot:
        raise TemplateInputError("profile bytes changed during preflight")
    source_snapshot.stable()
    visual_snapshot.stable()
    stable_registrations(registrations, root)
    return {"source_bindings": source_snapshot.receipt, "production_inputs": registrations, "preflight_version": "0.1", "valid": bool(reports) and all(page["valid"] for page in reports),
            "project_id": data["project_id"], "revision": data["revision"], "geometry_policy": geometry_policy,
            "input_sha256": authored_hash, "tokens_sha256": fingerprint(values), "pages": reports,
            "timings_ms": {"read_validate": (read_finished-started)*1000,
                           "prepare_tokens_facts": (prepared-read_finished)*1000,
                           "pages": (perf_counter()-prepared)*1000, "total": (perf_counter()-started)*1000},
            "scope": "layout, component expansion, renderer text-fit and profile floor; no PPTX export or target rendering",
            "timing_scope": "in-process invocation; excludes interpreter startup and report-file publication; total includes child stages",
            "semantic_quality": "not_assessed"}
