"""Read-only layout feedback through the normal lowering and SVG validation path.

No project, runtime manifest, PowerPoint file or target-software image is built.
"""
from __future__ import annotations

import copy
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
from time import perf_counter
import uuid

from report_ppt import (DEFAULT_TEMPLATE, TemplateInputError, external_target, fingerprint, load_template, read_json,
                        shared_scripts_dir, use_shared_scripts)
from presentation_ops_common import is_managed_target

_PREFLIGHT_CACHE_SCHEMA = "how-to-report.preflight-page-cache.v2"


@lru_cache(maxsize=1)
def _engine_scripts_sha256():
    """Fingerprint local engine scripts + runtime helpers so any code edit invalidates cached preflights."""
    scripts_dir = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for p in sorted(scripts_dir.glob("*.py")):
        h.update(p.name.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    shared_dir = shared_scripts_dir()
    if shared_dir != scripts_dir and shared_dir.is_dir():
        for p in sorted(shared_dir.glob("*.py")):
            h.update(b"shared:")
            h.update(p.name.encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    rt_dir = scripts_dir.parent / "runtime" / "ppt-engine" / "scripts"
    if rt_dir.is_dir():
        for p in sorted(rt_dir.rglob("*.py")) + sorted(rt_dir.rglob("font_advances.json")):
            rel = p.relative_to(rt_dir).as_posix()
            h.update(b"rt:")
            h.update(rel.encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()


def _page_external_file_hashes(authored_page, asset_root):
    """Hash local SVG/image files referenced directly by authored_page so edits bust the cache."""
    if asset_root is None:
        return {}
    root = Path(asset_root).resolve()
    refs = set()

    def _walk(node):
        if isinstance(node, dict):
            for k in ("svg_path", "path", "image_path"):
                v = node.get(k)
                if isinstance(v, str) and v.strip():
                    refs.add(v.strip())
            for val in node.values():
                if isinstance(val, (dict, list)):
                    _walk(val)
        elif isinstance(node, list):
            for it in node:
                _walk(it)

    _walk(authored_page)
    digests = {}
    for rel in sorted(refs):
        try:
            cand = (root / rel).resolve()
            if cand.is_relative_to(root) and cand.is_file():
                digests[rel] = hashlib.sha256(cand.read_bytes()).hexdigest()
            else:
                digests[rel] = "missing"
        except OSError:
            digests[rel] = "error"
    return digests


def _page_cache_key(authored_page, *, brief, facts, tokens_sha256, geometry_policy,
                    source_bindings, visual_assets, external_files):
    return fingerprint([
        _PREFLIGHT_CACHE_SCHEMA,
        _engine_scripts_sha256(),
        authored_page,
        brief,
        facts,
        tokens_sha256,
        geometry_policy,
        source_bindings,
        visual_assets,
        external_files,
    ])


def _read_cached_page(cache_root, key):
    path = cache_root / f"{key}.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("schema") != _PREFLIGHT_CACHE_SCHEMA or payload.get("cache_key") != key:
        return None
    result = payload.get("result")
    if not isinstance(result, dict):
        return None
    out = copy.deepcopy(result)
    out["cache_hit"] = True
    return out


def _write_cached_page(cache_root, key, result):
    try:
        cache_root.mkdir(parents=True, exist_ok=True)
        target = cache_root / f"{key}.json"
        if is_managed_target(target):
            return
        tmp = cache_root / f".{key}-{uuid.uuid4().hex}.tmp"
        payload = {"schema": _PREFLIGHT_CACHE_SCHEMA, "cache_key": key, "result": result}
        tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass


def preflight_document(document, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                       page_ids=None, asset_root=None, geometry_policy="computed",
                       page_observer=None, source_root=None,
                       collect_all_errors=False, cache_dir=None, for_audience=False):
    started = perf_counter()
    from presentation_document import (
        resolve_document_fact_bindings,
        resolve_text,
        resolve_value,
        validate_document,
        validate_document_header,
        validate_expanded_page,
    )
    from presentation_library import profile_path, resolve_profile_tokens, SYSTEM
    from presentation_layout import lower_layout_page
    from presentation_composition import expand_page
    from presentation_svg import SceneRenderer
    from presentation_text_profile import validate_profile_text_floor
    from presentation_palette import apply_palette

    # Installed packages materialize shared helpers beside these scripts. Source
    # checkouts keep them in shared/scripts; read-only preflight has no write
    # boundary call to initialize that path as build does.
    use_shared_scripts()
    if geometry_policy not in {"computed", "legacy-replay"}:
        raise TemplateInputError("geometry_policy must be computed or legacy-replay")
    cache_root = None
    if cache_dir is not None and page_observer is None:
        cache_root = external_target(cache_dir) / "preflight-v1"
    from presentation_sources import SourceSnapshot, _path
    source = _path(str(Path(document).absolute()), None) if isinstance(document, (str, Path)) else None
    data = read_json(source) if source else copy.deepcopy(document)
    facts, base_identifiers, _ = validate_document_header(data)
    source_snapshot = SourceSnapshot(data, source_root or (source.parent if source else None), source)
    from presentation_wireframes import validate_source_refs
    validate_source_refs(data, snapshot=source_snapshot)
    selected = set(page_ids or [page["id"] for page in data["pages"]])
    unknown = selected - {page["id"] for page in data["pages"]}
    if unknown:
        raise TemplateInputError(f"unknown page IDs: {sorted(unknown)}")
    read_finished = perf_counter()
    use_report_14pt = bool(for_audience or data.get("brief", {}).get("theme_pack") is not None)
    resolved_tokens = resolve_profile_tokens(data, tokens)
    if resolved_tokens is None and use_report_14pt:
        resolved_tokens = profile_path("report-14pt")
    profile_snapshot = None
    declared_profile = data.get("brief", {}).get("design_profile")
    if isinstance(declared_profile, dict):
        profile_snapshot = Path(resolved_tokens).read_bytes()
        if hashlib.sha256(profile_snapshot).hexdigest() != declared_profile["sha256"]:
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
    if data.get("brief", {}).get("layout_style") is not None and not values.get("theme_pack"):
        from presentation_layout_styles import apply_layout_style
        values = apply_layout_style(values, data["brief"]["layout_style"])
    if data.get("brief", {}).get("custom_skin") is not None:
        from presentation_ui_styles import normalize_custom_skin
        norm_skin = normalize_custom_skin(data["brief"]["custom_skin"], has_locked_theme_pack=bool(values.get("theme_pack")))
        values = copy.deepcopy(values)
        values["_custom_skin"] = norm_skin
        if norm_skin.get("palette_overrides") and not values.get("theme_pack"):
            po = norm_skin["palette_overrides"]
            pal_obj = values.setdefault("color", {}).setdefault("palette", {})
            roles = pal_obj.setdefault("roles", {})
            roles.update(po)
            slots = values.setdefault("theme", {}).setdefault("slots", {})
            if po.get("primary"):
                slots["accent1"] = po["primary"]
                slots["dk1"] = po["primary"]
            if po.get("secondary"):
                slots["accent2"] = po["secondary"]
            if po.get("accent"):
                slots["accent3"] = po["accent"]
            elif po.get("muted"):
                slots["accent3"] = po["muted"]
            if po.get("positive"):
                slots["accent4"] = po["positive"]
            if po.get("danger"):
                slots["accent5"] = po["danger"]
            cat = [po.get(k) for k in ("primary", "secondary", "accent", "muted", "positive", "danger") if po.get(k)]
            if len(cat) >= 3:
                pal_obj["categorical"] = cat
    from presentation_library import apply_language_typography
    values = apply_language_typography(values, data.get("brief"))
    from presentation_ui_blocks import expand_ui_blocks_in_document, expand_ui_blocks_in_page_collect
    from presentation_registration import validate_registered, stable_registrations
    authored_hash = fingerprint(data)
    tokens_hash = fingerprint(values)
    try:
        resolved_data, fact_binding_report = resolve_document_fact_bindings(data, facts, enforce_strict=False)
    except ValueError as exc:
        raise TemplateInputError(str(exc)) from exc
    assets = asset_root or (source.parent if source else None)
    authored_pages = {p["id"]: p for p in resolved_data["pages"]}
    if not collect_all_errors:
        expanded_doc, _ = expand_ui_blocks_in_document(resolved_data, tokens=values, asset_root=assets)
        validate_document(data, _preexpanded_doc=expanded_doc)
        data = expanded_doc
        registrations = validate_registered(data, template_root=root, values=values, geometry_policy=geometry_policy)
    else:
        registrations = []
    prepared = perf_counter()
    canvas = (values["canvas"]["width"], values["canvas"]["height"])
    from presentation_visual_assets import VisualAssetSnapshot
    visual_snapshot = VisualAssetSnapshot(data, assets)
    visual_assets_meta = data.get("assets", {}).get("visual", {}) if isinstance(data.get("assets"), dict) else {}
    reports = []
    expanded_valid_pages = []
    cache_hits = 0
    cache_misses = 0
    pages_iter = resolved_data["pages"] if collect_all_errors else data["pages"]
    for index, raw_page in enumerate(pages_iter, 1):
        pid = raw_page["id"]
        if pid not in selected:
            continue
        page_started = perf_counter()
        stage_started = page_started
        stage = "ui_block_expansion" if collect_all_errors else "layout"
        timings = {}
        result = {"page_id": pid, "valid": False, "timings_ms": timings}

        cache_key = None
        if cache_root is not None:
            cache_key = _page_cache_key(
                authored_pages[pid],
                brief=data.get("brief", {}),
                facts=facts,
                tokens_sha256=tokens_hash,
                geometry_policy=geometry_policy,
                source_bindings=source_snapshot.receipt,
                visual_assets=visual_assets_meta,
                external_files=_page_external_file_hashes(authored_pages[pid], assets),
            )
            cached = _read_cached_page(cache_root, cache_key)
            if cached is not None:
                cached["timings_ms"] = {**cached.get("timings_ms", {}), "cache_lookup": (perf_counter() - page_started) * 1000}
                reports.append(cached)
                cache_hits += 1
                continue
            cache_misses += 1

        try:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", pid):
                raise TemplateInputError(f"{pid}: page ID must be a safe stable filename identifier")
            if collect_all_errors:
                expanded_page, _, block_errors = expand_ui_blocks_in_page_collect(raw_page, tokens=values, asset_root=assets)
                timings[stage] = (perf_counter() - stage_started) * 1000
                if block_errors:
                    from presentation_capacity import error_fix_hint
                    enriched = []
                    for err in block_errors:
                        item = dict(err)
                        item["page_id"] = pid
                        hint = error_fix_hint(
                            item.get("error", ""),
                            block_id=item.get("block"),
                            slot_width=item.get("slot_width"),
                            slot_height=item.get("slot_height"),
                            diagnostic=item.get("diagnostic"),
                        )
                        if hint:
                            item["fix_hint"] = hint
                        enriched.append(item)
                    result["error"] = enriched[0]["error"]
                    result["diagnostic"] = copy.deepcopy(enriched[0].get("diagnostic") or {
                        "code": "ui_block_expansion_failed", "node_id": pid, "reason": enriched[0]["error"],
                    })
                    result["diagnostic"].update(page_id=pid, stage="ui_block_expansion")
                    result["errors"] = enriched
                    timings["total"] = (perf_counter() - page_started) * 1000
                    reports.append(result)
                    continue
                page = expanded_page
                stage, stage_started = "page_validation", perf_counter()
                validate_expanded_page(page, facts=facts, base_identifiers=base_identifiers, document=data)
                one_page_doc = dict(data)
                one_page_doc["pages"] = [page]
                page_regs = validate_registered(one_page_doc, template_root=root, values=values, geometry_policy=geometry_policy)
                if isinstance(page_regs, list):
                    registrations.extend(page_regs)
                timings[stage] = (perf_counter() - stage_started) * 1000
                stage, stage_started = "layout", perf_counter()
            else:
                page = raw_page

            kind = page.get("kind", "scene")
            if kind not in {"layout", "scene", "template"}:
                raise TemplateInputError(f"{pid}: unsupported page kind")
            scene = page
            if kind == "layout":
                scene, result["layout"] = lower_layout_page(
                    page, facts, canvas, values, asset_root=assets,
                    authored_page=authored_pages[pid] if geometry_policy == "computed" else None)
            elif kind == "scene" and geometry_policy == "computed":
                from presentation_recipes import lower_recipe_page
                recipe = page.get("recipe_source")
                if not isinstance(recipe, dict):
                    error = TemplateInputError("computed geometry requires a layout tree or saved recipe source")
                    error.diagnostic = {"code": "computed_geometry_required", "node_id": pid,
                                        "path": f"pages[{index-1}]", "reason": str(error)}
                    raise error
                if recipe.get("id") != pid:
                    raise TemplateInputError("recipe_source.id must match page ID")
                scene = lower_recipe_page(recipe, values, facts, index, len(pages_iter),
                                          schema=read_json(SYSTEM / "recipe-request.schema.json"))
                result["layout"] = {"algorithm_version": "recipe-0.1", "recipe": recipe["recipe"]}
            timings[stage] = (perf_counter()-stage_started)*1000
            stage, stage_started = "component_expansion", perf_counter()
            expanded = expand_page(scene, facts, canvas, values,
                                   layout_report=result.get("layout")) if kind != "template" else None
            timings[stage] = (perf_counter()-stage_started)*1000
            stage, stage_started = "render_validation", perf_counter()
            if kind == "template":
                from presentation_compiler import _template_parameters
                from report_ppt import render_page, validate_document as validate_template
                parameters = _template_parameters(page.get("template", {}), catalog, facts, f"pages.{index-1}.template")
                parameters.update(id=pid, notes=resolve_text(page.get("notes", ""), facts))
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
            from pptx_copy_rules import resolve_copy_profile
            diagnostics = analyze_page(
                page, expanded, values, facts, layout_report=result.get("layout"),
                rendered_svg=svg, authored_page=authored_pages[pid],
                copy_profile=resolve_copy_profile(data),
            )
            for key in ("visual_field", "attention_contract", "body_geometry",
                        "rendered_svg_chars", "audience_observations", "occupancy", "warnings"):
                result[key] = diagnostics[key]
            timings[stage] = (perf_counter()-stage_started)*1000
            if page_observer is not None:
                stage, stage_started = "measurement", perf_counter()
                result["measurement"] = page_observer(page=page, scene=expanded, svg=svg,
                    tokens=values, facts=facts, layout_report=result.get("layout"), canvas=canvas)
                timings[stage] = (perf_counter()-stage_started)*1000
            result["valid"] = True
            if collect_all_errors:
                expanded_valid_pages.append(page)
        except (ValueError, TypeError, KeyError, OSError) as exc:
            timings[stage] = (perf_counter()-stage_started)*1000
            result["error"] = str(exc)
            result["diagnostic"] = copy.deepcopy(getattr(exc, "diagnostic", None) or {
                "code": "layout_preflight_failed", "node_id": pid, "reason": str(exc)})
            result["diagnostic"].setdefault("reason", str(exc))
            result["diagnostic"].update(page_id=pid, stage=stage)
            if collect_all_errors:
                from presentation_capacity import error_fix_hint
                entry = {
                    "page_id": pid,
                    "stage": stage,
                    "error": str(exc),
                    "diagnostic": copy.deepcopy(result["diagnostic"]),
                }
                hint = error_fix_hint(str(exc), diagnostic=result["diagnostic"])
                if hint:
                    entry["fix_hint"] = hint
                result["errors"] = [entry]
        timings["total"] = (perf_counter()-page_started)*1000
        if cache_root is not None and cache_key is not None and result["valid"]:
            _write_cached_page(cache_root, cache_key, result)
        reports.append(result)
    if collect_all_errors and page_ids is None and reports and all(page.get("valid") for page in reports):
        # Always verify cross-page relations & message contracts even when pages came from cache.
        if len(expanded_valid_pages) == len(resolved_data["pages"]):
            full_expanded = dict(resolved_data)
            full_expanded["pages"] = expanded_valid_pages
        else:
            full_expanded, _ = expand_ui_blocks_in_document(resolved_data, tokens=values, asset_root=assets)
        validate_document(data, _preexpanded_doc=full_expanded)
    if profile_snapshot is not None and Path(resolved_tokens).read_bytes() != profile_snapshot:
        raise TemplateInputError("profile bytes changed during preflight")
    source_snapshot.stable()
    visual_snapshot.stable()
    if registrations:
        stable_registrations(registrations, root)
    out = {
        "source_bindings": source_snapshot.receipt,
        "production_inputs": registrations,
        "preflight_version": "0.1",
        "valid": bool(reports) and all(page["valid"] for page in reports),
        "project_id": data["project_id"],
        "revision": data["revision"],
        "geometry_policy": geometry_policy,
        "input_sha256": authored_hash,
        "tokens_sha256": tokens_hash,
        "pages": reports,
        "timings_ms": {
            "read_validate": (read_finished - started) * 1000,
            "prepare_tokens_facts": (prepared - read_finished) * 1000,
            "pages": (perf_counter() - prepared) * 1000,
            "total": (perf_counter() - started) * 1000,
        },
        "scope": "layout, component expansion, renderer text-fit and profile floor; no PPTX export or target rendering",
        "timing_scope": "in-process invocation; excludes interpreter startup and report-file publication; total includes child stages",
        "semantic_quality": "not_assessed",
    }
    if collect_all_errors:
        errors_by_page = {}
        total_errors = 0
        for p in reports:
            if not p.get("valid"):
                errs = p.get("errors") or [{"page_id": p["page_id"], "error": p.get("error", ""), "diagnostic": p.get("diagnostic")}]
                errors_by_page[p["page_id"]] = errs
                total_errors += len(errs)
        out["error_summary"] = {
            "failed_page_count": len(errors_by_page),
            "total_error_count": total_errors,
            "errors_by_page": errors_by_page,
        }
    if cache_root is not None:
        out["cache_stats"] = {"enabled": True, "hits": cache_hits, "misses": cache_misses}
    return out
