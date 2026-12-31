"""Compile a versioned author document to a portable native-PPT project."""
from __future__ import annotations

import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from xml.etree import ElementTree as ET

from report_ppt import (DEFAULT_TEMPLATE, TemplateInputError, external_target, fingerprint,
                        load_template, read_json, render_page, shared_scripts_dir, validate_document as validate_template)
from presentation_svg import SceneRenderer
from presentation_composition import expand_page


def _write_json(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def _tree_identity(root):
    records = {}
    for path in sorted(root.rglob("*")):
        if "__pycache__" in path.parts or path.suffix in {".pyc",".pyo"}:
            continue
        if path.is_symlink() or getattr(path.lstat(),"st_file_attributes",0) & 0x400:
            raise TemplateInputError(f"linked template dependency is unsupported: {path}")
        if path.is_file():
            records[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return fingerprint(records)


def _compiler_identity():
    """Fingerprint every Python script in the active engine/shared scripts directory plus bundle manifest.

    Replaces the prior partial hardcoded file list so changes to UI topologies, styles,
    copy budget, VRC, diagnostics, or audit scripts ALWAYS perturb compiler identity.
    """
    directory = Path(__file__).resolve().parent
    result: dict[str, str] = {}
    for p in sorted(directory.glob("*.py")):
        if p.is_file():
            result[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    shared_dir = shared_scripts_dir()
    if shared_dir != directory and shared_dir.is_dir():
        for p in sorted(shared_dir.glob("*.py")):
            if p.is_file() and p.name not in result:
                result[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    bundle_manifest = directory.parent / "bundle-manifest.json"
    if bundle_manifest.is_file():
        result["bundle-manifest.json"] = hashlib.sha256(bundle_manifest.read_bytes()).hexdigest()
    return result


def _template_text_parts(value, facts, path):
    """Resolve the explicit plain-text wrapper without accepting arbitrary objects."""
    from presentation_document import resolve_text
    if set(value) != {"parts"} or not isinstance(value["parts"], list):
        raise TemplateInputError(f"{path}: text wrapper requires only a parts array")
    for index, part in enumerate(value["parts"]):
        location = f"{path}.parts.{index}"
        if isinstance(part, dict):
            if "parts" in part:
                _template_text_parts(part, facts, location)
            elif "ref" not in part or not set(part).issubset({"ref", "format"}):
                raise TemplateInputError(f"{location}: expected text or a fact reference")
        elif isinstance(part, bool) or not isinstance(part, (str, int, float)):
            raise TemplateInputError(f"{location}: expected text or a fact reference")
    try:
        return resolve_text(value, facts)
    except ValueError as exc:
        raise TemplateInputError(f"{path}: {exc}") from exc


def _resolve_template_text(value, schema, facts, path):
    """Join explicit text parts only where the catalog declares a string slot."""
    if not isinstance(schema, dict):
        return value
    field_type = schema.get("type")
    accepts_text = field_type == "string" or isinstance(field_type, list) and "string" in field_type
    if accepts_text and isinstance(value, dict) and "parts" in value:
        return _template_text_parts(value, facts, path)
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", {})
        if not isinstance(additional, dict):
            additional = {}
        return {key: _resolve_template_text(item, properties.get(key, additional), facts, f"{path}.{key}")
                for key, item in value.items()}
    if isinstance(value, list):
        item_schema = schema.get("items", {})
        return [_resolve_template_text(item, item_schema, facts, f"{path}.{index}")
                for index, item in enumerate(value)]
    return value


def _design_sources(page, rendered_objects, page_usage, catalog, withdrawn, *, page_number, facts, root, palette_id):
    """Project composer lineage and real renderer outputs without treating a layout as a design."""
    from presentation_template_designs import FAMILIES, match_measured_design
    from presentation_source_designs import SOURCE_FAMILIES

    sources, uncounted = [], []
    object_ids = {item.get("svg_id") for item in rendered_objects}
    for item in rendered_objects:
        if item.get("kind") == "source-region" and item.get("source_design"):
            scope = "layout-block" if page_usage["kind"] == "layout" else "scene-object"
            sources.append({"id": item["source_design"], "scope": scope, "node_id": item["author_id"],
                            "evidence": "rendered-source-region"})

    declarations = [(page["id"], "page", page.get("template_design_source"), page.get("layout"))]
    pending = [page["layout"]] if isinstance(page.get("layout"), dict) else []
    while pending:
        node = pending.pop()
        for carrier in (node, node.get("element", {})):
            metadata = carrier.get("metadata") if isinstance(carrier, dict) else None
            if isinstance(metadata, dict) and "template_design_source" in metadata:
                declarations.append((node.get("id"), "layout-block", metadata["template_design_source"], node))
                break
        pending.extend(reversed(node.get("children", [])))
    for node_id, scope, declaration, layout in declarations:
        if not isinstance(declaration, dict):
            continue
        # Source-region blocks were observed directly in the renderer, including
        # the optional heading wrapper emitted by design-block.
        if declaration.get("method") == "source-anchor" and scope == "layout-block":
            continue
        identifier = declaration.get("id", declaration.get("design_id"))
        if not isinstance(identifier, str):
            continue
        family, _, variant = identifier.removeprefix("design.").partition("/")
        source_id = f"template.{family}/{variant}"
        variants = catalog["families"].get(family, {}).get("variants", {})
        record = {"node_id": node_id, "scope": scope, "id": identifier}
        if (not identifier.startswith("design.") or identifier in withdrawn or variant not in variants
                or declaration.get("source_id") != source_id or not isinstance(declaration.get("content"), dict)):
            uncounted.append({**record, "reason": "no matching catalog design and composition source"})
            continue
        detail = {**copy.deepcopy(declaration), **record}
        if scope == "page" and page_usage["kind"] == "template":
            actual = page_usage["template"]
            derivation = variants.get(actual["variant"], {}).get("derived_source_design", {})
            if (family not in SOURCE_FAMILIES or actual["family"] != family or derivation.get("source_variant") != variant
                    or page["template"].get("content") != declaration["content"]
                    or page["template"].get("config", {}) != declaration.get("config", {})):
                uncounted.append({**record, "reason": "rendered template differs from declared source design"})
                continue
            detail["evidence"] = "rendered-derived-template"
        elif family in FAMILIES and variants[variant].get("renderer") != "source-diagram" and page_usage["kind"] == "layout":
            targets = match_measured_design(node_id, detail, layout, page_number=page_number if scope == "page" else None,
                                            facts=facts, catalog=catalog, root=root, palette_id=palette_id)
            if targets is None or ("field_targets" in declaration and declaration["field_targets"] != targets):
                uncounted.append({**record, "reason": "declared source does not replay to this layout and its field targets"})
                continue
            detail["evidence"] = "replayed-measured-layout"
            detail["field_target_source"] = "composer-and-replay" if "field_targets" in declaration else "replay"
            detail["field_targets"] = [{**target, "observed": target["object_id"] in object_ids} for target in targets]
        else:
            uncounted.append({**record, "reason": "no matching rendered design method"})
            continue
        sources.append(detail)
    return sources, uncounted


def _template_parameters(template, catalog, facts, path):
    """Bind template content using its declared text types before normal validation."""
    from presentation_document import resolve_value
    parameters = resolve_value(template, facts)
    if not isinstance(parameters, dict):
        raise TemplateInputError(f"{path}: expected a template object")
    family_id = parameters.get("family")
    family = catalog["families"].get(family_id, {}) if isinstance(family_id, str) else {}
    schema = copy.deepcopy(family.get("content_schema", {}))
    variant_id = parameters.get("variant")
    if variant_id is None:
        content = parameters.get("content", {})
        items = content.get(family.get("array_key"), []) if isinstance(content, dict) else []
        count = len(items) if isinstance(items, list) else 0
        variant_id = family.get("auto_variant_by_items", {}).get(str(count), family.get("default_variant"))
    variant = family.get("variants", {}).get(variant_id, {}) if isinstance(variant_id, str) else {}
    if variant.get("renderer") == "source-diagram":
        properties = schema.get("properties", {})
        # The source renderer validates these maps with the catalog's chart/image types.
        if "charts" in properties:
            properties["charts"]["additionalProperties"] = catalog["families"]["chart"]["content_schema"]
        if "visuals" in properties:
            properties["visuals"]["additionalProperties"] = catalog["families"]["image"]["content_schema"]["properties"]["images"]["items"]
    if "content" in parameters:
        parameters["content"] = _resolve_template_text(parameters["content"], schema, facts, path + ".content")
    return parameters


def build_project(document, output, template_root=DEFAULT_TEMPLATE, tokens=None, asset_root=None, *, geometry_policy="legacy-replay", source_root=None, for_audience=False,
                  allow_text_wall=False, defer_svg_gate=False):
    """Validate and render every page before publishing a new project."""
    if type(allow_text_wall) is not bool or type(defer_svg_gate) is not bool:
        raise TemplateInputError("allow_text_wall and defer_svg_gate must be booleans")
    from presentation_document import artifact_purpose, validate_document, evaluate_facts, resolve_text, resolve_value, resolve_document_fact_bindings
    from presentation_sources import SourceSnapshot, _path
    source = _path(str(Path(document).absolute()), None) if isinstance(document, (str, Path)) else None
    data = read_json(source) if source else copy.deepcopy(document)
    if geometry_policy not in {"computed", "legacy-replay"}:
        raise TemplateInputError("geometry_policy must be computed or legacy-replay")
    direct_pagination = isinstance(data, dict) and "pagination_request_version" in data
    request_bytes = source.read_bytes() if source is not None and direct_pagination else None
    if request_bytes is not None and json.loads(request_bytes.decode("utf-8-sig")) != data:
        raise TemplateInputError("pagination request changed while loading")
    from presentation_pagination import prepare_build_input, review_built_pages
    data, pagination, pagination_mode = prepare_build_input(data, template_root=template_root, tokens=tokens,
        asset_root=asset_root or (source.parent if source else None), source_root=source_root or (source.parent if source else None),
        geometry_policy=geometry_policy)
    validate_document(data)
    purpose = artifact_purpose(data["brief"])
    if for_audience and purpose == "logic_review":
        raise TemplateInputError("this author describes a logic review; compose audience pages from atoms or use report-author with a report draft")
    source_snapshot = SourceSnapshot(data, source_root or (source.parent if source else None), None if direct_pagination else source)
    from presentation_wireframes import validate_source_refs, observe_wireframe_page
    validate_source_refs(data, snapshot=source_snapshot)
    from presentation_library import apply_language_typography, profile_path, resolve_profile_tokens
    use_report_14pt = bool(for_audience or data.get("brief", {}).get("theme_pack") is not None)
    tokens = resolve_profile_tokens(data, tokens)
    if tokens is None and use_report_14pt:
        tokens = profile_path("report-14pt")
    profile_snapshot = None
    declared_profile = data.get("brief", {}).get("design_profile")
    if isinstance(declared_profile, dict):
        profile_snapshot = Path(tokens).read_bytes()
        if hashlib.sha256(profile_snapshot).hexdigest() != declared_profile["sha256"]:
            raise TemplateInputError("profile bytes changed after verification")
    output = external_target(output)
    if output.exists():
        raise TemplateInputError(f"output already exists: {output}")
    from ppt_runtime import ENGINE, _runtime_fingerprint
    runtime_hash = _runtime_fingerprint()
    compiler_identity = _compiler_identity()
    template_hash = _tree_identity(Path(template_root).resolve())
    root, catalog, values = load_template(template_root,tokens)
    if profile_snapshot is not None and fingerprint(values) != fingerprint(json.loads(profile_snapshot.decode("utf-8"))):
        raise TemplateInputError("loaded tokens differ from declared profile snapshot")
    facts = evaluate_facts(data)
    from presentation_message_contract import resolve_message_contract, observe_message_page, project_message_architecture
    message_contract = resolve_message_contract(data, source_snapshot, facts)
    message_receipts = {}
    wireframe_receipts = {}
    if not data["pages"]:
        raise TemplateInputError("pages: provide at least one page")
    assets_root = asset_root or (source.parent if source else None)
    if for_audience:
        from presentation_copy_budget import enforce_audience_design
        enforce_audience_design(data, assets_root, allow_text_wall=allow_text_wall)
    from presentation_visual_assets import VisualAssetSnapshot
    visual_snapshot = VisualAssetSnapshot(data, assets_root)
    rendered=[]
    content_diagnostics = []
    layout_results = {}
    data_snapshots = {}
    palette_id = data.get("brief", {}).get("palette_id")
    from presentation_palette import PALETTES, apply_palette
    palette_bytes = PALETTES.read_bytes()
    data_snapshots[PALETTES] = palette_bytes
    from presentation_source_designs import POLICY as SOURCE_DESIGN_POLICY
    policy_bytes = SOURCE_DESIGN_POLICY.read_bytes()
    data_snapshots[SOURCE_DESIGN_POLICY] = policy_bytes
    source_policy = json.loads(policy_bytes)
    withdrawn = {item["id"] for item in source_policy["withdrawn"]}
    for replacement in source_policy["raster_replacements"].values():
        if replacement.get("action") == "reviewed-vector":
            resource = Path(__file__).resolve().parent.parent / replacement["path"]
            data_snapshots[resource] = resource.read_bytes()
    if palette_id is not None:
        values = apply_palette(values, palette_id)
        snapshot = values.get("color", {}).get("palette")
        if snapshot and snapshot["registry_sha256"] != hashlib.sha256(palette_bytes).hexdigest():
            raise TemplateInputError("palette registry changed during resolution")
    theme_pack_spec = data.get("brief", {}).get("theme_pack")
    if theme_pack_spec is not None:
        from presentation_theme_pack import apply_theme_pack
        values = apply_theme_pack(
            values,
            theme_pack_spec,
            base_dir=assets_root or (source.parent if source else None),
            confidentiality_level=data.get("brief", {}).get("confidentiality_level"),
        )
    layout_style_spec = data.get("brief", {}).get("layout_style")
    if layout_style_spec is not None and not values.get("theme_pack"):
        from presentation_layout_styles import apply_layout_style
        values = apply_layout_style(values, layout_style_spec)
    custom_skin_spec = data.get("brief", {}).get("custom_skin")
    if custom_skin_spec is not None:
        from presentation_ui_styles import normalize_custom_skin
        norm_skin = normalize_custom_skin(custom_skin_spec, has_locked_theme_pack=bool(values.get("theme_pack")))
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
    values = apply_language_typography(values, data.get("brief"))
    from presentation_ui_blocks import expand_ui_blocks_in_document
    authored_data = data
    authored_hash = fingerprint(authored_data)
    try:
        resolved_data, fact_binding_report = resolve_document_fact_bindings(
            data, facts, enforce_strict=bool(for_audience),
        )
    except ValueError as exc:
        raise TemplateInputError(str(exc)) from exc
    authored_pages_by_id = {
        str(p.get("id")): p for p in (resolved_data.get("pages") or []) if isinstance(p, dict) and p.get("id")
    }
    data, ui_block_usage = expand_ui_blocks_in_document(resolved_data, tokens=values, asset_root=assets_root)
    from presentation_registration import validate_registered, stable_registrations, _IdentityScope
    has_registered_pages = any(page.get("registration") is not None for page in data["pages"])
    registration_scope = (_IdentityScope(root, compiler_files=compiler_identity, template_hash=template_hash)
                          if has_registered_pages else None)
    registrations = validate_registered(data, template_root=root, values=values, geometry_policy=geometry_policy,
                                        _scope=registration_scope)
    recipe_schema = None
    page_usage = {}
    family_counts, variant_counts, component_counts = Counter(), Counter(), Counter()
    chart_asset_counts, native_chart_counts = Counter(), Counter()
    design_counts, ui_block_counts = Counter(), Counter()
    kind_counts = Counter()
    for number_index,page in enumerate(data["pages"],1):
        expanded = None
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", page["id"]):
            raise TemplateInputError(f"{page['id']}: page ID must be a safe stable filename identifier")
        if page.get("kind","scene") == "template":
            if geometry_policy == "computed":
                from presentation_source_designs import _require_active
                requested = page.get("template", {})
                _require_active(f"design.{requested.get('family')}/{requested.get('variant')}")
            parameters=_template_parameters(page.get("template",{}),catalog,facts,f"pages.{number_index-1}.template")
            parameters.update({"id":page["id"],"notes":resolve_text(page.get("notes",""),facts)})
            wrapper={"schema_version":1,"template_id":catalog["template_id"],"pages":[parameters]}
            valid=validate_template(wrapper,catalog,root)["pages"][0]
            page_usage[page["id"]] = {"kind": "template", "template": {"family": valid["family"], "variant": valid["variant"]}}
            family_counts[valid["family"]] += 1
            variant_counts[f"{valid['family']}/{valid['variant']}"] += 1
            svg,mapping,assets=render_page(valid,catalog,values,root,number_index,assets_root)
            # Templates expose text bindings rather than scene objects. Read the
            # successfully emitted native-chart payloads to record actual usage.
            for node in ET.fromstring(svg).iter():
                if node.get("data-pptx-replace-with") != "chart":
                    continue
                metadata = node.find("{http://www.w3.org/2000/svg}metadata")
                if metadata is not None and metadata.text:
                    payload = json.loads(metadata.text)
                    mapping.append({"page_id": page["id"], "svg_id": node.get("id"), "kind": "chart",
                                    "chart_source": {"mode": "native", "chart_type": payload["type"],
                                                     "editable_output": "native-chart-with-workbook"}})
        elif page.get("kind","scene") in {"scene", "layout"}:
            kind = page.get("kind", "scene")
            canvas = (values["canvas"]["width"], values["canvas"]["height"])
            scene = page
            if kind == "scene" and geometry_policy == "computed":
                if not isinstance(page.get("recipe_source"), dict):
                    error = TemplateInputError(f"{page['id']}: computed geometry requires a layout tree or saved recipe source; raw scene frames require explicit legacy-replay")
                    error.diagnostic = {"code": "computed_geometry_required", "node_id": page["id"],
                                        "path": f"pages[{number_index-1}]", "reason": "raw scene geometry has no replayable algorithm source",
                                        "suggestions": ["migrate content to kind=layout", "compose a supported recipe and preserve recipe_source",
                                                        "use --geometry-policy legacy-replay only to reproduce historical artifacts"]}
                    raise error
                from presentation_library import SYSTEM
                from presentation_recipes import lower_recipe_page
                if recipe_schema is None:
                    schema_path = SYSTEM / "recipe-request.schema.json"
                    raw_schema = schema_path.read_bytes()
                    data_snapshots[schema_path] = raw_schema
                    recipe_schema = json.loads(raw_schema.decode("utf-8"))
                if page["recipe_source"].get("id") != page["id"]:
                    raise TemplateInputError(f"{page['id']}: recipe_source.id must match page ID")
                scene = lower_recipe_page(page["recipe_source"], values, facts, number_index, len(data["pages"]), schema=recipe_schema)
                page = {**page, "notes": scene["notes"], "job": scene["job"]}
                if "intent" in scene:
                    page["intent"] = scene["intent"]
                layout_results[page["id"]] = (scene, {"algorithm_version": "recipe-0.1", "recipe": page["recipe_source"]["recipe"],
                                                      "source": "recipe_source replay; cached elements ignored"})
            if kind == "layout":
                from presentation_layout import lower_layout_page
                scene, report = lower_layout_page(
                    page, facts, canvas, values, asset_root=assets_root,
                    authored_page=authored_pages_by_id.get(page["id"]) if geometry_policy == "computed" else None)
                if "wireframe_source" in page:
                    report["wireframe"] = observe_wireframe_page(page, report)
                    wireframe_receipts[page["id"]] = report["wireframe"]
                layout_results[page["id"]] = (scene, report)
            expanded = expand_page(scene, facts, canvas, values, layout_report=report if kind == "layout" else None)
            if kind == "layout":
                layout_results[page["id"]] = (expanded, report)
            elif page["id"] in layout_results:
                layout_results[page["id"]] = (expanded, layout_results[page["id"]][1])
            _brief_dict = data.get("brief") if isinstance(data.get("brief"), dict) else {}
            _explicit_snum = _brief_dict.get("show_slide_numbers")
            if _explicit_snum is not None:
                _show_snum = bool(_explicit_snum)
            else:
                _shown_cnt = sum(1 for _p in data.get("pages", []) if isinstance(_p, dict) and not _p.get("hidden"))
                _show_snum = _shown_cnt >= 3
            renderer=SceneRenderer(expanded,values,assets_root,resolve_text,resolve_value,facts, visual_assets=visual_snapshot,
                                   literal_list_markers=geometry_policy == "computed",
                                   page_number=number_index,
                                   show_slide_number=_show_snum)
            svg,mapping,assets=renderer.render()
            if kind == "layout" and any("table" in m for m in mapping):
                report["tables"] = [copy.deepcopy(m["table"]) for m in mapping if "table" in m]
            counts = Counter()
            pending = list(scene.get("elements", []))
            while pending:
                item = pending.pop()
                if item.get("type") == "component":
                    counts[item["component"]] += 1
                pending.extend(item.get("children", []))
                if isinstance(item.get("element"), dict):
                    pending.append(item["element"])
                for field in ("layout", "interior"):
                    if isinstance(item.get(field), dict):
                        pending.append(item[field])
            page_usage[page["id"]] = {"kind": kind, "components": dict(sorted(counts.items()))}
            if page["id"] in ui_block_usage:
                block_counts = Counter(ui_block_usage[page["id"]])
                page_usage[page["id"]]["ui_blocks"] = dict(sorted(block_counts.items()))
                ui_block_counts.update(block_counts)
            if kind == "layout" and isinstance(page.get("grid_source"), dict):
                grid = page["grid_source"]
                page_usage[page["id"]]["grid"] = {"pattern": grid.get("pattern"), "variant": grid.get("variant"),
                    "evidence": "registered-replay" if page.get("registration") else "declared-layout-source"}
            if kind == "scene" and geometry_policy == "computed":
                page_usage[page["id"]]["recipe"] = {"id": "recipe." + page["recipe_source"]["recipe"],
                                                      "evidence": "computed-replay"}
            component_counts.update(counts)
        else:
            raise TemplateInputError(f"{page['id']}: unsupported page kind")
        chart_assets, native_charts = Counter(), Counter()
        for mapped in mapping:
            chart_source = mapped.get("chart_source", {})
            if chart_source.get("mode") == "asset":
                chart_assets[chart_source["asset_id"]] += 1
            elif chart_source.get("mode") == "native":
                native_charts[chart_source["chart_type"]] += 1
        page_usage[page["id"]].update(chart_assets=dict(sorted(chart_assets.items())),
                                     native_charts=dict(sorted(native_charts.items())))
        design_sources, uncounted = _design_sources(page, mapping, page_usage[page["id"]], catalog, withdrawn,
                page_number=number_index, facts=facts, root=root, palette_id=palette_id or "classic")
        designs = Counter(source["id"] for source in design_sources)
        if uncounted:
            page_usage[page["id"]]["uncounted_design_sources"] = uncounted
        page_usage[page["id"]].update(template_designs=dict(sorted(designs.items())), template_design_sources=design_sources)
        design_counts.update(designs)
        chart_asset_counts.update(chart_assets)
        native_chart_counts.update(native_charts)
        kind_counts[page_usage[page["id"]]["kind"]] += 1
        from presentation_text_profile import validate_profile_text_floor
        validate_profile_text_floor(data, page, svg, geometry_policy)
        from presentation_content_diagnostics import analyze_page, VERSION as DIAGNOSTICS_VERSION
        from pptx_copy_rules import resolve_copy_profile
        _doc_copy_profile = resolve_copy_profile(data)
        layout_report = layout_results.get(page["id"], (None, None))[1]
        content_diagnostics.append(analyze_page(
            page, expanded, values, facts,
            layout_report=layout_report, rendered_svg=svg,
            authored_page=authored_pages_by_id.get(page["id"]),
            copy_profile=_doc_copy_profile,
        ))
        content_diagnostics[-1]["visual_assets"] = [u for u in visual_snapshot.uses if u["page_id"] == page["id"]]
        content_diagnostics[-1]["canvas_svgs"] = [copy.deepcopy(m["canvas_svg"]) for m in mapping if "canvas_svg" in m]
        content_diagnostics[-1]["tables"] = [copy.deepcopy(m["table"]) for m in mapping if "table" in m]
        observed_messages = observe_message_page(page, message_contract, expanded, mapping, svg, content_diagnostics[-1], page_usage[page["id"]])
        if observed_messages is not None:
            message_receipts[page["id"]] = observed_messages
        rendered.append((page,svg,mapping,assets))
    if for_audience and not defer_svg_gate:
        blockers = [finding for page in content_diagnostics
                    for finding in page["audience_observations"]["blockers"]]
        if blockers:
            raise TemplateInputError("Rendered SVG audience gate rejected candidate: "
                                     + json.dumps(blockers, ensure_ascii=False))
    message_architecture = project_message_architecture(message_contract, content_diagnostics)
    asset_usage = {"scene_pages": kind_counts["scene"], "template_pages": kind_counts["template"],
                   "families": dict(sorted(family_counts.items())), "variants": dict(sorted(variant_counts.items())),
                   "components": dict(sorted(component_counts.items())),
                   "chart_assets": dict(sorted(chart_asset_counts.items())),
                   "native_charts": dict(sorted(native_chart_counts.items())),
                   "template_designs": dict(sorted(design_counts.items())),
                   "template_design_usage_scope": "replayed measured layouts or rendered source designs, per entry evidence; field target existence does not assess business meaning",
                   "chart_usage_scope": "successfully rendered chart objects with chart_source mappings"}
    if kind_counts["layout"]:
        asset_usage["layout_pages"] = kind_counts["layout"]
    if ui_block_counts:
        asset_usage["ui_blocks"] = dict(sorted(ui_block_counts.items()))
    output.parent.mkdir(parents=True,exist_ok=True)
    temporary=Path(tempfile.mkdtemp(prefix=".presentation-build-",dir=output.parent))
    try:
        for folder in ("svg_output","notes","inputs"):
            (temporary/folder).mkdir()
        page_receipts=[]
        prefix_width=max(2,len(str(len(rendered))))
        for index,(page,svg,mapping,assets) in enumerate(rendered,1):
            stem=f"{index:0{prefix_width}d}_{page['id']}"
            (temporary/"svg_output"/(stem+".svg")).write_bytes(svg.encode("utf-8"))
            (temporary/"notes"/(stem+".md")).write_text(resolve_text(page.get("notes",""),facts),encoding="utf-8")
            for relative,payload in assets.items():
                target=temporary/relative
                target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists() and target.read_bytes()!=payload:
                    raise TemplateInputError(f"asset collision: {relative}")
                target.write_bytes(payload)
            page_receipt = {"id":page["id"],**page_usage[page["id"]],"svg":f"svg_output/{stem}.svg",
                "svg_sha256":hashlib.sha256(svg.encode()).hexdigest(),"objects":mapping}
            if page["id"] in wireframe_receipts:
                page_receipt["wireframe"] = wireframe_receipts[page["id"]]
            if page["id"] in message_receipts:
                page_receipt["message_objects"] = message_receipts[page["id"]]
            if page["id"] in layout_results:
                scene, report = layout_results[page["id"]]
                (temporary / "layout").mkdir(exist_ok=True)
                scene_ref = f"layout/{stem}.scene.json"
                report_ref = f"layout/{stem}.report.json"
                solved = {"project_id": data["project_id"], "revision": data["revision"],
                          "source_page_id": page["id"], "input_sha256": authored_hash,
                          "source_page_sha256": fingerprint(authored_data["pages"][index-1]), "facts_sha256": fingerprint(facts),
                          "tokens_sha256": fingerprint(values), "compiler_files": compiler_identity,
                          "source_bindings": source_snapshot.receipt,
                          "geometry_policy": geometry_policy,
            "palette_id": palette_id,
                          "data_dependencies": {path.relative_to(Path(__file__).resolve().parent.parent).as_posix(): hashlib.sha256(raw).hexdigest()
                                                for path, raw in data_snapshots.items()}}
                _write_json(temporary / scene_ref, {**solved, "scene": scene})
                _write_json(temporary / report_ref, {**solved, "report": report})
                page_receipt["layout"] = {"scene_ref": scene_ref, "report_ref": report_ref,
                                          "scene_sha256": hashlib.sha256((temporary / scene_ref).read_bytes()).hexdigest(),
                                          "report_sha256": hashlib.sha256((temporary / report_ref).read_bytes()).hexdigest()}
            page_receipts.append(page_receipt)
        notes="\n\n".join(f"# {i+1}. {page['id']}\n\n{resolve_text(page.get('notes',''),facts)}" for i,(page,*_) in enumerate(rendered))
        (temporary/"notes"/"total.md").write_text(notes+"\n",encoding="utf-8")
        _write_json(temporary/"inputs"/"presentation.project.json",authored_data)
        source_snapshot.write(temporary)
        _write_json(temporary/"tokens.json",values)
        _write_json(temporary/"object-map.json",{"project_id":data["project_id"],"revision":data["revision"],
                                               "asset_usage": asset_usage,"pages":page_receipts})
        _write_json(temporary/"resolved-facts.json",facts)
        _write_json(temporary/"fact-bindings.json", fact_binding_report)
        diagnostics_payload = {"version": DIAGNOSTICS_VERSION, "project_id": data["project_id"], "revision": data["revision"],
            "input_sha256": authored_hash, "tokens_sha256": fingerprint(values), "geometry_policy": geometry_policy,
            "semantic_quality": "not_assessed", "audience": "author and reviewer only; never slide content",
            "review_required": any(p["review_required"] for p in content_diagnostics), "pages": content_diagnostics}
        if message_architecture is not None:
            diagnostics_payload["message_architecture"] = message_architecture
            diagnostics_payload["review_required"] = True
        _write_json(temporary/"content-diagnostics.json", diagnostics_payload)
        runtime_identity=read_json(ENGINE/"provenance.json")
        receipt={"schema_version":"0.1","project_id":data["project_id"],"revision":data["revision"],
            "input_sha256":authored_hash,"catalog_sha256":fingerprint(catalog),"tokens_sha256":fingerprint(values),
            "runtime_manifest_sha256":fingerprint(runtime_identity),"runtime_sha256":runtime_hash,
            "template_tree_sha256":template_hash,"measurement":"runtime DrawingML estimator",
            "compiler_files":compiler_identity,
            "source_bindings":source_snapshot.receipt, "production_inputs":registrations,
            "fact_bindings": {
                "ref": "fact-bindings.json",
                "sha256": hashlib.sha256((temporary / "fact-bindings.json").read_bytes()).hexdigest(),
                "total_facts": fact_binding_report["total_facts"],
                "bound_facts": fact_binding_report["bound_facts"],
                "unbound_facts": fact_binding_report["unbound_facts"],
                "unverified_completion_claims": fact_binding_report["unverified_completion_claims"],
            },
            "visual_assets":visual_snapshot.receipt(),
            "geometry_policy": geometry_policy,
            "palette_id": palette_id,
            "content_diagnostics": {"ref": "content-diagnostics.json", "sha256": hashlib.sha256((temporary/"content-diagnostics.json").read_bytes()).hexdigest(),
                "review_required": diagnostics_payload["review_required"], "semantic_quality": "not_assessed"},
            "data_dependencies": {path.relative_to(Path(__file__).resolve().parent.parent).as_posix(): hashlib.sha256(raw).hexdigest()
                                  for path, raw in data_snapshots.items()},
            "pages":page_receipts,"page_count":len(rendered),"asset_usage":asset_usage}
        if purpose or for_audience:
            receipt["artifact_purpose"] = purpose or "audience_report"
        if for_audience:
            receipt["enforce_audience"] = True
            receipt["allow_text_wall"] = bool(allow_text_wall)
        if isinstance(values.get("theme_pack"), dict):
            tp = values["theme_pack"]
            receipt["theme_pack"] = {
                "schema": tp.get("schema"),
                "id": tp.get("id"),
                "label": tp.get("label"),
                "source_pptx": tp.get("source_pptx"),
            }
        review = review_built_pages(authored_data, pagination, pagination_mode, page_receipts, content_diagnostics)
        review_path = temporary / "pagination-review.json"
        _write_json(review_path, review)
        receipt["pagination_review"] = {key: review[key] for key in ("input_mode", "status", "search_performed",
                                        "before_page_count", "actual_page_count", "independent_review")}
        receipt["pagination_review"].update(ref=review_path.name, sha256=hashlib.sha256(review_path.read_bytes()).hexdigest())
        _write_json(temporary/"engine-receipt.json",receipt)
        if profile_snapshot is not None and Path(tokens).read_bytes() != profile_snapshot:
            raise TemplateInputError("profile bytes changed during compilation")
        if any(path.read_bytes() != raw for path, raw in data_snapshots.items()):
            raise TemplateInputError("recipe schema bytes changed during compilation")
        current_runtime = _runtime_fingerprint()
        current_template = _tree_identity(root)
        current_compiler = _compiler_identity()
        if current_runtime != runtime_hash or current_template != template_hash or current_compiler != compiler_identity:
            raise TemplateInputError("compiler, runtime or template dependencies changed during compilation")
        if request_bytes is not None and _path(str(source), None).read_bytes() != request_bytes:
            raise TemplateInputError("pagination request changed during compilation")
        source_snapshot.stable()
        visual_snapshot.stable()
        final_registration_scope = (_IdentityScope(root, compiler_files=current_compiler, template_hash=current_template)
                                    if has_registered_pages else None)
        stable_registrations(registrations, root, _scope=final_registration_scope)
        # rename refuses a target created by a concurrent writer.
        temporary.rename(output)
        return receipt
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def preview_visual_assets(document, output, asset_root=None, asset_ids=None):
    """Validate/preview explicit local assets and publish one new directory."""
    from presentation_document import validate_document
    from presentation_visual_assets import VisualAssetSnapshot
    from ppt_runtime import _runtime_fingerprint
    source = Path(document).absolute()
    from presentation_sources import _path
    source = _path(str(source), None)
    raw = source.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    validate_document(data)
    output = external_target(output)
    if output.exists():
        raise TemplateInputError(f"output already exists: {output}")
    compiler_before, runtime_before = _compiler_identity(), _runtime_fingerprint()
    snapshot = VisualAssetSnapshot(data, asset_root or source.parent)
    selected = list(snapshot.items) if asset_ids is None else asset_ids
    if not isinstance(selected, (list, tuple)) or not selected or any(not isinstance(v, str) or not v for v in selected) or len(selected) != len(set(selected)):
        raise ValueError("visual-validate needs nonempty distinct asset IDs")
    files = {}
    for identifier in selected:
        prepared = snapshot.prepare(identifier)
        for name, payload in prepared["files"].items():
            if name in files and files[name] != payload:
                raise ValueError("visual preview resource collision")
            files[name] = payload
    report = {"version":"0.1", "operation":"visual-validate", "author_sha256":hashlib.sha256(raw).hexdigest(),
              "assets":snapshot.receipt(), "compiler_files":compiler_before, "runtime_sha256":runtime_before,
              "bound_to_pages":False, "target_powerpoint":"not_run"}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".visual-preview-", dir=output.parent))
    try:
        for name, payload in files.items():
            target = temporary / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        _write_json(temporary / "visual-assets.json", report)
        snapshot.stable()
        if source.read_bytes() != raw or _compiler_identity() != compiler_before or _runtime_fingerprint() != runtime_before:
            raise ValueError("visual preview dependencies changed before publication")
        temporary.rename(output)
        return report
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
