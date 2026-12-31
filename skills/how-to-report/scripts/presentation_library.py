"""Bounded discovery over existing primitives, components, templates and recipes."""
from __future__ import annotations

import copy
import hashlib
import json
from itertools import zip_longest
from pathlib import Path

from report_ppt import DEFAULT_TEMPLATE, SKILL_ROOT, fingerprint, load_template, read_json


SYSTEM = SKILL_ROOT / "assets/design-system"
KINDS = {"primitive", "component", "ui-block", "template", "template-design", "profile", "chart", "chart-vocabulary", "recipe", "icon", "grid-pattern", "wireframe", "palette", "native-page"}
LAYERS = {"wireframe", "component", "visual-reference", "design-token"}


def asset_layer(kind):
    if kind in {"wireframe", "grid-pattern"}:
        return "wireframe"
    if kind in {"profile", "palette"}:
        return "design-token"
    if kind in {"template", "template-design"} or kind.startswith("native-"):
        return "visual-reference"
    return "component"

STATUSES = {"high_level", "backend_only", "planned", "executable"}
COMPONENT_RELATIONS = {
    "exploded-layers": ["spatial-layering", "categorical", "轴测", "爆炸分层", "扇环", "侧壁"],
    "partition": ["part-to-whole", "组成", "比例"],
    "comparison": ["magnitude", "comparison", "比较"],
    "progress-ring": ["part-to-whole", "比例", "占比"],
    "paragraph-flow": ["explanation", "解释"],
    "evidence-map": ["evidence-action", "证据", "行动"],
    "topology": ["relationship", "hierarchy", "cycle", "routing", "结构", "拓扑", "架构", "闭环", "厚曲箭头", "曲率", "曲线", "避障", "连接器"],
}


def profile_path(identifier="report-14pt"):
    if identifier != "report-14pt":
        raise ValueError(f"unknown design profile {identifier!r}")
    return SKILL_ROOT / "assets/design-profiles/report-14pt.json"


def profile_identity(identifier="report-14pt"):
    path = profile_path(identifier)
    return {"id": identifier, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "hash_method": "sha256-file-bytes"}


def author_atoms(identifier=None):
    """Describe insertable, geometry-free nodes for the existing computed author format."""
    atoms = read_json(SYSTEM / "atoms.json")
    if identifier is None:
        return {"items": [{"id": key, "kind": item["kind"], "purpose": item["purpose"]}
                          for key, item in atoms.items()],
                "author": {"schema_version": "0.1", "project_id": "my-report", "revision": 1,
                           "brief": {"palette_id": "classic", "design_profile": profile_identity()},
                           "sources": [], "facts": {}, "pages": [{"id": "page-1", "kind": "layout",
                               "layout_version": "0.1", "layout": {"id": "page", "type": "column",
                                   "padding": [48, 36, 48, 30], "gap": 16,
                                   "children": [atoms["text"]["node"]]}}]},
                "usage": "将 author 保存为 author.json。从 atoms ID 取 node 替换或加入 children。示例事实均为虚构；换成本场汇报者向实际听众陈述的事实。为全稿中的页、节点与子项指定唯一 id，复制分层节点时同步更新 paint_order。按本页信息关系选择容器和嵌套顺序。",
                "build": "build --input author.json --geometry-policy computed --output built --pptx report.pptx"}
    if identifier not in atoms:
        raise ValueError(f"unknown author atom {identifier!r}; run atoms to list IDs")
    result = {"id": identifier, **atoms[identifier]}
    source = result.pop("asset_example", None)
    if source is not None:
        source_path = Path(source)
        image_ref = result["node"]["element"]["asset_ref"]
        visual = read_json(SKILL_ROOT / source_path)["assets"]["visual"]
        entry = next(item for item in visual["items"] if item["id"] == image_ref)
        result["assets"] = {"visual": {"version": visual["version"], "items": [entry]}}
        result["copy_file"] = {"from_skill": (source_path.parent / entry["path"]).as_posix(), "to_author": entry["path"]}
        result["usage"] = "将 assets.visual.items 合入作者工程，按 copy_file 复制局部 SVG 至作者工程目录。原创图替换路径、哈希、图意和所需净尺寸。"
    return result


def apply_language_typography(values, brief):
    """Propagate brief.language, discourse_profile & header_mode into tokens; use Arial on Latin decks."""
    if not isinstance(values, dict) or not isinstance(brief, dict):
        return values
    lang = brief.get("language")
    dprof = str(brief.get("discourse_profile") or "").strip().lower()
    hmode = str(brief.get("header_mode") or "").strip().lower()
    has_lang = isinstance(lang, str) and bool(lang.strip())
    if not has_lang and not dprof and not hmode:
        return values
    out = copy.deepcopy(values)
    if dprof:
        out["discourse_profile"] = dprof
    if hmode:
        out["header_mode"] = hmode
    elif dprof == "zh_institutional":
        out["header_mode"] = "zh_nominal_topic"
    elif dprof in {"en_executive", "jv_bilingual_en"}:
        out["header_mode"] = "en_kicker_action"
    if not has_lang:
        return out
    lang_clean = lang.strip()
    out["language"] = lang_clean
    is_latin = lang_clean.lower().startswith(("en", "de"))
    out["language_layout"] = (
        {
            "strategy": "en_focal_open_rail",
            "split_gap": 32,
            "card_gap": 22,
            "page_gap": 18,
            "max_cards_per_row": 3,
            "prose_line_height": 1.38,
            "open_rail_default": True,
            "default_font": "Arial",
        }
        if is_latin
        else {
            "strategy": "zh_holistic_multinuclear",
            "split_gap": 24,
            "card_gap": 18,
            "page_gap": 16,
            "max_cards_per_row": 4,
            "prose_line_height": 1.32,
            "open_rail_default": False,
            "default_font": "Microsoft YaHei",
        }
    )
    if is_latin:
        font = out.get("font")
        if isinstance(font, dict):
            fams = font.get("families")
            if isinstance(fams, dict):
                for k in ("title", "body", "heading", "latin", "fallback"):
                    if fams.get(k) == "Microsoft YaHei":
                        fams[k] = "Arial"
            for k in ("title", "body", "heading", "latin", "fallback"):
                if font.get(k) == "Microsoft YaHei":
                    font[k] = "Arial"
            ts = font.get("textStyles")
            if isinstance(ts, dict):
                for st in ts.values():
                    if isinstance(st, dict):
                        for fk in ("font_family", "family"):
                            if st.get(fk) == "Microsoft YaHei":
                                st[fk] = "Arial"
    return out


def resolve_profile_tokens(document, tokens=None):
    """Pin declared built-in profiles across compose, CLI builds and Python builds.

    Supports both full verified identity dicts (`{id, sha256, hash_method}`) and
    ergonomic string shorthand (`"report-14pt"`).
    """
    declared = document.get("brief", {}).get("design_profile")
    if declared is None:
        return tokens
    if isinstance(declared, str) and declared.strip():
        pid = declared.strip().removeprefix("profile.")
        actual = profile_identity(pid)
        path = profile_path(pid)
        if tokens is not None and hashlib.sha256(Path(tokens).read_bytes()).hexdigest() != actual["sha256"]:
            raise ValueError("explicit tokens conflict with brief.design_profile; patch the profile declaration first")
        return path if tokens is None else tokens
    if not isinstance(declared, dict) or set(declared) != {"id", "sha256", "hash_method"}:
        raise ValueError("brief.design_profile requires id/sha256/hash_method")
    actual = profile_identity(declared["id"])
    if declared != actual:
        raise ValueError("declared design profile identity changed; patch its identity before building")
    path = profile_path(declared["id"])
    if tokens is not None and hashlib.sha256(Path(tokens).read_bytes()).hexdigest() != actual["sha256"]:
        raise ValueError("explicit tokens conflict with brief.design_profile; patch the profile declaration first")
    return path if tokens is None else tokens


def _record(identifier, kind, purpose, relations=(), **extra):
    return {"id": identifier, "kind": kind, "version": "0.1", "status": "high_level",
            "purpose": purpose, "relations": [relations] if isinstance(relations, str) else list(relations), "schema_ref": None,
            "executable": kind in {"primitive", "component", "template", "recipe", "icon"},
            "compile_contract": {"primitive": "scene element", "component": "scene component",
                                 "template": "template page", "recipe": "compose request", "icon": "template icon_key or individual image asset"}.get(kind),
            "status_scope": "normal author entry availability; evidence maturity is separate",
            "schema_scope": "inline-on-describe", "preview_refs": [],
            "validation": {"scope": "implementation contract; target results require their own evidence",
                           "user_quality_acceptance": "not_established"}, **extra}


def _records(template, *, include_icons=True):
    from presentation_svg import scene_contracts
    from presentation_composition import COMPONENTS
    from presentation_assets import variant_summary
    records = []
    records.extend(_native_pages())
    from presentation_source_designs import withdrawn_source_designs
    withdrawn = {item["id"].replace("design.", "template.", 1) for item in withdrawn_source_designs()}
    from presentation_grid_planner import grid_pattern_catalog
    records.extend(grid_pattern_catalog())
    from presentation_wireframes import wireframe_catalog
    records.extend(wireframe_catalog())
    from presentation_ui_blocks import ui_block_catalog
    records.extend(ui_block_catalog())
    from presentation_palette import palette_catalog
    for palette in palette_catalog():
        key = palette["id"]
        records.append({**_record("palette." + key, "palette", palette["label"]), **palette,
                        "id": "palette." + key, "palette_id": key})
    from presentation_designs import design_catalog
    records.extend({key: copy.deepcopy(value) for key, value in record.items() if key not in {"example", "content_schema", "fields_contract"}}
                   for record in design_catalog(template_root=template))
    for name, definition in scene_contracts().items():
        if definition.get("internal_only"):
            continue
        records.append(_record("primitive." + name, "primitive", "Editable scene " + name,
                               compiler_ref="scripts/presentation_svg.py"))
    for name, definition in COMPONENTS.items():
        visual = {}
        if name == "topology":
            preview_manifest = read_json(SYSTEM / "previews/topology-arrow-ring.json")
            visual = {"preview_refs": preview_manifest["preview_refs"],
                      "variant_examples": {"arrow-ring": {"example_ref": preview_manifest["example_ref"],
                          "compile_contract": "normal build --geometry-policy computed",
                          "scope": "qualitative cycle; 3..6 measured thick arrows; not quantitative shares"}}}
        records.append(_record("component." + name, "component", definition["purpose"],
                               COMPONENT_RELATIONS.get(name, []), capacity=definition.get("capacity"),
                               compiler_ref={"topology": "scripts/presentation_topology.py", "exploded-layers": "scripts/presentation_spatial.py"}.get(name, "scripts/presentation_composition.py"), **visual))
    if include_icons:
        from presentation_icons import icon_catalog
        icon_offset = 0
        while True:
            icon_page = icon_catalog(offset=icon_offset, limit=100)
            for icon in icon_page["items"]:
                records.append(_record("icon." + icon["key"], "icon", icon.get("title", icon.get("name", icon["key"])),
                                       icon.get("tags", []), icon_key=icon["key"],
                                       compiler_ref="scripts/presentation_icons.py", asset_ref=icon["asset"],
                                       editability=icon.get("editability"), source=icon.get("source"),
                                       preview_refs=[{"ref": icon["preview"], "scope": "package", "format": "svg"}]))
            icon_offset += len(icon_page["items"])
            if icon_offset >= icon_page["total"] or not icon_page["items"]:
                break
    root, catalog, _ = load_template(template)
    catalog_hash = fingerprint(catalog)
    for family_id, family in catalog["families"].items():
        for variant_id, variant in family["variants"].items():
            if f"template.{family_id}/{variant_id}" in withdrawn:
                continue
            summary = variant_summary(root, catalog, family_id, family, variant_id, variant)
            preview = Path(summary.pop("preview")) if summary.get("preview") else None
            preview_refs = []
            if preview is not None:
                try:
                    reference = preview.relative_to(SKILL_ROOT).as_posix()
                    scope = "package"
                except ValueError:
                    reference = preview.relative_to(root).as_posix()
                    scope = "template-root"
                preview_refs = [{"ref": reference, "scope": scope, "format": "svg"}]
            records.append(_record("template." + summary["id"], "template", summary["purpose"],
                summary["relations"], family=family_id, variant=variant_id, capacity=summary["capacity"],
                label=summary["label"], description=summary["description"], preview_refs=preview_refs,
                presentation_role="structural-template",
                selection_guidance="结构基础候选；成稿前查看实际预览，并与匹配语义和容量的 designed-composition 比较。可执行不等于视觉设计已完成。",
                catalog_revision=catalog.get("revision"), catalog_sha256=catalog_hash,
                compiler_ref="scripts/report_ppt.py", schema_scope="catalog-adapter-on-describe"))
    registry = read_json(SYSTEM / "registry.json")
    for record in registry["recipes"]:
        records.append(_record(record["id"], "recipe", record["purpose"], **{
            key: copy.deepcopy(value) for key, value in record.items() if key not in {"id", "kind", "purpose"}}))
    identity = profile_identity()
    records.append(_record("profile.report-14pt", "profile", "14pt正文、最低9pt；Classic黑/深灰文字",
        tokens_ref="assets/design-profiles/report-14pt.json", identity=identity,
        status_scope="available theme parameter profile; not a drawing child",
        compiler_ref="scripts/presentation_typography.py"))
    vocabulary = read_json(SYSTEM / "visual-vocabulary.json")
    from presentation_chart_assets import chart_assets
    for asset in chart_assets():
        records.append({**_record(asset["id"], "chart", asset["label"]), **copy.deepcopy(asset),
            "compiler_ref": "scripts/presentation_chart_assets.py",
            "compile_contract": "geometry-free chart element in a computed layout or grid block; chart-build also supported",
            "status_scope": "chart-assets algorithm availability; editable shapes, not an Excel-linked native chart"})
    for entry in vocabulary["entries"]:
        records.append(_record("chart-vocabulary." + entry["id"], "chart-vocabulary", entry["label"],
            entry["categories"], status=entry["readiness"], versions=entry["versions"],
            compiler_ref=None, schema_scope="vocabulary-mapping-not-an-executable-child",
            status_scope="data-expression mapping readiness; not an independent executable asset",
            executable_asset_id="chart." + entry["id"],
            compatibility="Legacy vocabulary ID only; use executable_asset_id as element.asset and describe that ID for the live contract.",
            editable_output=entry["editable_output"], limitations=entry["notes"],
            provenance={"license": vocabulary["license"], "sources": entry["source"]}))
    from presentation_selection import selection_metadata
    return [{**record, "asset_layer": asset_layer(record["kind"]), **selection_metadata(record)} for record in records]


NATIVE_PAGE_RELATIONS = {
    "native:business-blue:p0250:page": [
        "inclusive-date-duration",
        "schedule-gantt",
        "gantt",
        "甘特图",
        "年度计划",
    ],
}


def _native_pages():
    """Adapt shipped source pages, retaining their native-only execution boundary."""
    from presentation_native_catalog import load_native_assets
    for root, source, asset in load_native_assets():
        if asset["kind"] != "page":
            continue
        preview = asset.get("preview") or {}
        refs = []
        if preview.get("image"):
            image = root / preview["image"]
            refs = [{"ref": image.relative_to(SKILL_ROOT).as_posix(), "scope": "package",
                     "format": image.suffix.lstrip(".")}]
        capabilities = copy.deepcopy(asset.get("capabilities", {}))
        slots = capabilities.pop("text_slots", [])
        capabilities["text_slot_count"] = len(slots)
        relations = asset.get("relations") or NATIVE_PAGE_RELATIONS.get(asset["id"], [])
        yield _record(asset["id"], "native-page", asset.get("text_excerpt") or asset["name"],
            relations, label=asset["name"], status="executable", executable=asset["executable"],
            source_id=source["id"], source_page_id=asset["id"], source_sha256=source["source_sha256"],
            source=copy.deepcopy(source.get("source")), slide_number=asset["slide_number"],
            structure_fingerprint=asset["structure_fingerprint"],
            capabilities=capabilities, automatic_reflow=capabilities.get("automatic_reflow", False),
            geometry_method=asset["geometry_method"], presentation_role="source-native",
            mode="source-native", preview_refs=refs, compiler_ref="scripts/presentation_native_catalog.py",
            compile_contract="catalog-build --request REQUEST --pptx OUTPUT; source-native preservation",
            status_scope="native source extraction and declared text slots; not computed author layout",
            style_scope="保留此源页字体、颜色和形状；全局Classic不覆盖原生源样式",
            selection_guidance="查看原页与文字槽合同；源页不自动重排，不替代computed新稿所需的计算设计。",
            limitations=copy.deepcopy(asset.get("limitations", [])) + [
                "文字替换受原槽字符数限制，未测字形适配；任务数、日期轴、节点与几何不自动重排，须另行检查目标PPTX。"],
            invocation={"mode": "native", "request": {"asset_ids": [asset["id"]], "texts": {}}})


def library(template=DEFAULT_TEMPLATE, *, identifier=None, kind=None, relationship=None,
            status=None, executable=None, layer=None, query="", offset=0, limit=20, scenario="daily-report"):
    from presentation_selection import priority_rank, SCENARIOS
    if scenario not in SCENARIOS:
        raise ValueError("unknown selection scenario")
    if layer is not None and layer not in LAYERS:
        raise ValueError("unknown asset layer")
    if kind is not None and kind not in KINDS:
        raise ValueError("unknown library kind")
    if status is not None and status not in STATUSES:
        raise ValueError("unknown library status")
    if executable is not None and type(executable) is not bool:
        raise ValueError("executable filter must be boolean")
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("offset must be nonnegative and limit must be 1..100")
    if not isinstance(query, str) or len(query) > 256:
        raise ValueError("query must be text of at most 256 characters")
    if relationship is not None and (not isinstance(relationship, str) or len(relationship) > 100):
        raise ValueError("relationship must be text of at most 100 characters")
    include_icons = identifier.startswith("icon.") if isinstance(identifier, str) else kind in {None, "icon"}
    if isinstance(identifier, str):
        from presentation_source_designs import _require_active
        _require_active(identifier.replace("template.", "design.", 1))
    records = _records(template, include_icons=include_icons)
    if identifier is not None:
        record = next((record for record in records if record["id"] == identifier), None)
        if record is None:
            raise ValueError(f"unknown library ID {identifier!r}")
        return _describe(record, template)
    terms = query.casefold().split()
    role_query = query.strip().casefold()
    known_roles = {record["presentation_role"].casefold() for record in records if record.get("presentation_role")}
    exact_role = role_query in known_roles
    matches = [record for record in records
               if (kind is None or record["kind"] == kind)
               and (layer is None or record["asset_layer"] == layer)
               and (status is None or record["status"] == status)
               and (executable is None or record["executable"] == executable)
               and (relationship is None or relationship in record["relations"])
               and (record.get("presentation_role", "").casefold() == role_query if exact_role
                    else all(term in json.dumps(record, ensure_ascii=False).casefold() for term in terms))]
    # Give each kind a turn at the same priority, across the full filtered
    # catalog. Pagination then remains independent of the requested page size.
    priorities = {}
    for record in sorted(matches, key=lambda record: record["id"]):
        priority = (not record["executable"], priority_rank(record, scenario))
        kinds = priorities.setdefault(priority, {})
        kinds.setdefault(record["kind"], []).append(record)
    matches = []
    for priority in sorted(priorities):
        for turn in zip_longest(*priorities[priority].values()):
            matches.extend(record for record in turn if record is not None)
    return {"library_version": "0.1", "total": len(matches), "offset": offset, "limit": limit,
            "next_offset": offset + limit if offset + limit < len(matches) else None,
            "items": matches[offset:offset + limit],
            "scenario": scenario,
            "sort_scope": "executable first, explicit task-context priority; equal-priority kinds take turns in stable ID order before pagination; not semantic inference or an aesthetic score",
            "status_scope": "read status per kind; executable indicates an author entry, and evidence/quality maturity is separate"}


def _describe(record, template):
    result = copy.deepcopy(record)
    if record["kind"] == "native-page":
        from presentation_native_catalog import describe_native_asset
        result["contract"] = describe_native_asset(None, record["id"])
        return result
    kind, identifier = record["kind"], record["id"].split(".", 1)[1]
    if kind == "wireframe":
        from presentation_wireframes import wireframe_catalog
        result.update(wireframe_catalog(record["id"]))
    elif kind == "ui-block":
        from presentation_ui_blocks import ui_block_catalog, CONTACT_SHEETS
        result.update(ui_block_catalog(record["id"]))
        result["contact_sheets"] = copy.deepcopy(CONTACT_SHEETS)
    elif kind == "palette":
        from presentation_palette import describe_palette
        result.update(describe_palette(identifier))
        result.update(id=record["id"], palette_id=identifier)
    elif kind == "primitive":
        from presentation_svg import scene_contracts
        result["contract"] = scene_contracts()[identifier]
    elif kind == "chart":
        from presentation_chart_assets import describe_chart_asset
        result.update(describe_chart_asset(record["id"]))
    elif kind == "template-design":
        from presentation_designs import design_catalog
        result.update(design_catalog(record["id"], template_root=template))
    elif kind == "icon":
        from presentation_icons import icon_catalog
        result["contract"] = icon_catalog(identifier)
        result["usage"] = {"template": {"field": "icon_key", "value": identifier, "scope": "templates that expose an icon_key slot"},
                           "layout_leaf": {"type": "leaf", "id": "selected-icon", "height": 64, "aspect_ratio": 1,
                                           "element": {"type": "image", "path": record["asset_ref"], "fit": "contain"}},
                           "asset_root": "pass --assets <installed-Skill-directory> for package-relative image paths",
                           "native_editing": {"template_icon_key": record.get("editability"),
                                              "image_leaf": "SVG image object; internal paths are not individually editable PowerPoint shapes"}}
    elif kind == "component":
        from presentation_composition import component_catalog
        _, _, values = load_template(template)
        result["contract"] = component_catalog(identifier, values)
    elif kind == "template":
        _, catalog, _ = load_template(template)
        family = catalog["families"][record["family"]]
        result["contract"] = {"content_schema": family["content_schema"],
                              "variant": family["variants"][record["variant"]],
                              "prototype_content": family.get("prototype_content", {})}
    elif kind == "profile":
        from presentation_typography import typography_catalog
        values = read_json(profile_path(identifier))
        result["contract"] = typography_catalog(values)
        result["tokens"] = values
    elif kind == "recipe":
        result["schema"] = read_json(SYSTEM / "recipe-request.schema.json")
        result["example"] = read_json(SKILL_ROOT / result.get("example_ref", "assets/design-system/examples/three-recipes.json"))
    elif kind == "grid-pattern":
        from presentation_grid_planner import grid_pattern_catalog
        result["contract"] = grid_pattern_catalog(record["id"])["contract"]
        example = read_json(SKILL_ROOT / record["example_ref"])
        example["pages"] = [page for page in example["pages"] if record["id"] in page["patterns"]]
        result["example"] = example
    else:
        vocabulary = read_json(SYSTEM / "visual-vocabulary.json")
        result["definition"] = next(entry for entry in vocabulary["entries"] if entry["id"] == identifier)
        result["version_summary"] = vocabulary["summary"]
    return result
