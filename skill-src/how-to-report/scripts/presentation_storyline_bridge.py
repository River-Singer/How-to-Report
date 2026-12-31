"""Executable Storyline-to-PPT (`storyline.json` -> `page.blocks` `author.json`) Bridge.

Closes the chronic execution gap between organizing reporting ideas (`汇报思路 / 汇报方案.md`)
and generating visually intuitive, native-editable `page.blocks` decks:
1. Audits narrative & argumentative structure BEFORE generating slides (missing claims,
   duplicate titles, missing debate/counter-argument, missing decision ask or source grounding).
2. Runs whole-deck anti-monotony visual routing across all pages in sequence (respecting
   explicit `visual_hint` / `split:left+right` combos or auto-routing via `route_visual`).
3. Routes sketches to illustrative blocks. For supplied focal/context data, measures
   the complete draft once through the regular computed layout solver.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from presentation_chart_assets import describe_chart_asset
from presentation_library import profile_identity
from presentation_ui_blocks import ID_RE, UI_BLOCKS
from presentation_ui_styles import recommend_visual_skin
from presentation_visual_router import route_visual
from report_ppt import DEFAULT_TEMPLATE, read_json, use_shared_scripts, validate_schema

STORYLINE_VERSION = "0.1"
VALID_ROLES = {
    "cover",
    "summary",
    "diagnosis",
    "argument",
    "evidence",
    "debate",
    "plan",
    "decision",
    "ending",
    "appendix",
}
CONTEXT_BIAS_BLOCKS = {
    "composition_bar",
    "status_track",
    "interval_timeline",
    "decision_tree",
    "evidence_table",
    "kpi_strip",
}
ROLE_INTENT_MAP = {
    "cover": "cover",
    "summary": "summary",
    "diagnosis": "analysis",
    "argument": "analysis",
    "evidence": "analysis",
    "debate": "comparison",
    "plan": "process",
    "decision": "decision",
    "ending": "summary",
    "appendix": "appendix",
}
ROLE_DEFAULT_HINTS = {
    "decision": "decision_ask",
    "debate": "as_is_to_be",
}
JUDGMENT_SIGNALS = (
    "需", "须", "应", "建议", "优先", "导致", "占", "超", "剩", "低于", "高于", "增长", "下降",
    "降", "升", "省", "增", "减", "卡在", "滞后", "主因", "根因", "瓶颈", "胜出", "优于",
    "不可", "决定", "拍板", "确定", "明确", "锁定", "关键", "并非", "而是", "%", "万", "亿", "天", "工作日", "≤", "≥",
)
VALID_SECTIONS = {"main", "backup"}
EXPOSITORY_SIGNALS = (
    "概念边界", "边界与定义", "名词解释", "术语定义", "背景介绍", "背景说明", "主体边界",
    "主体定义", "四主体", "三概念", "组织介绍", "基本概念", "基础口径", "口径定义",
    "附录", "备查", "历史沿革",
)


def _page_section(page: dict) -> str:
    """Resolve logical deck section: 'main' (decision-critical) vs 'backup' (Q&A / reference)."""
    raw = str(page.get("section") or "").strip().lower()
    if raw in {"backup", "appendix"}:
        return "backup"
    if raw == "main":
        return "main"
    role = str(page.get("role") or "argument").strip().lower()
    return "backup" if role == "appendix" else "main"


def _slug(value: str, fallback: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value or "").strip()).strip("-").lower()
    return clean or fallback


def storyline_template(project_id: str = "new-report", audience: str = "决策班子") -> dict:
    """Return a clean editable `storyline.json` starter covering cover -> summary -> diagnosis -> debate -> decision."""
    return {
        "storyline_version": STORYLINE_VERSION,
        "project_id": project_id,
        "audience": audience,
        "decision_goal": "写清本场希望听众作出的具体判断或拍板动作（含核心约束与截止时点）",
        "deck_kind": "decision",
        "palette_id": "classic",
        "pages": [
            {
                "id": "cover",
                "role": "cover",
                "kicker": "核心议题决策汇报",
                "title": "专项议题推进与决策汇报",
                "topic": "聚焦主要矛盾 · 明确取舍与落地",
                "author": "汇报主体",
                "department": "所属部门",
                "date": "2026-12-06",
            },
            {
                "id": "p2-summary",
                "role": "summary",
                "kicker": "汇报概要",
                "title": "整体盘面与核心卡点",
                "claim": "全盘 4 项关键指标中 3 项受控，唯一卡点滞后导致下游窗口缩窄，须今日拍板纠偏",
                "claim_highlight": "唯一卡点滞后",
                "evidence_summary": "汇总全盘进度与 1 项红灯卡点的核心数字基线。",
                "logic_relation": "总体受控状态分布与唯一红灯卡点定位",
                "visual_hint": "status_track",
                "source": "内部进度台账（请替换为真实出处与统计截止日）",
            },
            {
                "id": "p3-diagnosis",
                "role": "diagnosis",
                "kicker": "根因拆解",
                "title": "问题占比与机制归因",
                "claim": "表面积压主因不在人员不足，而在核心交接环节返工（占总损耗 42%）",
                "claim_highlight": "占总损耗 42%",
                "evidence_summary": "左侧标定该环节在总盘中的分量，右侧拆解跨部门交接与根因链条。",
                "logic_relation": "全局占比定位 + 因果路径拆解",
                "visual_hint": "split:composition_bar+fork_paths",
                "source": "近三个月工单与交接核验记录（请替换为真实出处）",
            },
            {
                "id": "p4-debate",
                "role": "debate",
                "kicker": "方案辩论 · As-Is vs To-Be",
                "title": "假设测算与反方拆驳",
                "claim": "按推荐方案前置校验后预计可压降返工，并设 2 周试点闸门兜底执行风险",
                "claim_highlight": "2 周试点闸门兜底",
                "evidence_summary": "同口径对比现状基线、干预前提与测算目标区间。",
                "counter_argument": "反方质疑：前置校验是否拉长一线正常流转？拆驳：仅拦截缺项异常单，正常单零新增审批。",
                "logic_relation": "As-Is 与 To-Be 假设对比论证及反方质疑拆驳",
                "visual_hint": "as_is_to_be",
                "source": "试点口径测算底稿（请替换为真实出处）",
            },
            {
                "id": "p5-decision",
                "role": "decision",
                "kicker": "提请决策",
                "title": "今日需拍板与协调事项",
                "claim": "提请今日拍板方案 B 启动范围与核验分工，并明确跨部门接口支持时点",
                "claim_highlight": "今日确定方案 B",
                "evidence_summary": "列清互斥选项 A/B 与推荐、不决影响、有权决策方及截止时点四要件。",
                "logic_relation": "四要件决策拍板与跨部门协调升级卡",
                "visual_hint": "decision_ask",
                "source": "本场审议口径（请替换为真实出处）",
            },
        ],
    }


def _declared(page):
    # A misplaced request must not silently become a demonstration slide.
    if not isinstance(page, dict):
        return False
    if "blocks" in page or "auto_layout" in page:
        return True
    if any(page.get(key) in ("auto_layout", "ui.auto_layout")
           for key in ("block", "type", "visual_hint", "secondary_hint")):
        return True
    for name in ("layout", "scene", "visual", "visual_hint", "content", "composition", "items", "components"):
        child = page.get(name)
        if _declared(child) or (isinstance(child, list) and any(map(_declared, child))):
            return True
    return False


def has_storyline_layout(storyline):
    pages = storyline.get("pages") if isinstance(storyline, dict) else None
    return _declared(storyline) or (isinstance(pages, list) and any(map(_declared, pages)))


def _check_content_geometry(node, where, kind, path=(), chart_data=()):
    """Keep page geometry out of nested payloads without treating data as frames."""
    from presentation_auto_layout import _no_geometry
    if isinstance(node, list):
        for i, child in enumerate(node):
            _check_content_geometry(child, f"{where}[{i}]", kind, path, chart_data)
    if not isinstance(node, dict):
        return
    data = set()
    if kind == "ft_chart" and path == ("data",):
        data.update(chart_data)
    if kind == "quadrant_matrix" and path == ("items",):
        data.update(("x", "y"))
    if ((kind == "tree_diagram" and path[:1] == ("root",))
            or (kind == "entity_topology" and path == ("nodes",))):
        data.add("children")
    if (kind, path) in {("spot_card_grid", ("cards",)), ("annotated_figure", ("figure",))}:
        data.add("svg")
    if kind == "custom_svg" and path == ():
        data.update(("svg", "svg_path"))
    _no_geometry({k: v for k, v in node.items() if k not in data}, where)
    fixed = {"min_width", "max_width", "min_height", "max_height", "basis", "shrink", "grow", "justify_self",
             "geometry", "coordinates", "geometry_policy"}.intersection(node).difference(data)
    if fixed:
        raise ValueError(f"{where}: computed geometry forbids {sorted(fixed)}")
    for key, value in node.items():
        _check_content_geometry(value, f"{where}.{key}", kind, path + (key,), chart_data)


def _validate_declared_page(page, role, reserved):
    from presentation_auto_layout import _kind, _plans
    from presentation_chart_assets import FAMILY_FIELDS, IMPLEMENTED, _family
    from presentation_ui_blocks import UI_BLOCKS

    if role in {"cover", "ending"}:
        raise ValueError("auto_layout is only available on content pages")
    blocks = page.get("blocks")
    if not isinstance(blocks, list) or len(blocks) != 1 or not isinstance(blocks[0], dict):
        raise ValueError("use blocks with exactly one auto_layout group or one content UI block on a content page; "
                         "use draft --auto-layout for additional page.blocks")
    first_kind = _kind(blocks[0])
    is_auto = first_kind == "auto_layout"
    if not is_auto and (first_kind not in UI_BLOCKS or first_kind in {"slide_header", "source_footer"}):
        raise ValueError("use blocks with exactly one auto_layout group or one content UI block on a content page; "
                         "use draft --auto-layout for additional page.blocks")
    conflicts = {"visual_hint", "secondary_hint", "secondary_logic", "left_focus_tag", "right_focus_tag",
                 "auto_layout", "block", "focus_role", "focus_tag", "page_role", "takeaway", "takeaway_highlight",
                 "items", "components", "visual", "composition", "fact_ref"}
    supplied = [key for key in conflicts if key in page and page[key] not in (None, "")]
    if supplied:
        raise ValueError(f"auto_layout conflicts with {sorted(supplied)}; keep the two roles in items")
    for field in ("claim", "source"):
        if not isinstance(page.get(field), str) or not page[field].strip():
            raise ValueError(f"for storyline auto_layout supply {field} as text (may include {{{{fact:<id>}}}})")
    if "请替换为真实" in page["source"] or not page["source"].strip().removeprefix("来源").strip(" ：:"):
        raise ValueError("replace the source placeholder with a citation for the supplied evidence")
    if "claim_highlight" in page and (not isinstance(page["claim_highlight"], str)
                                      or not page["claim_highlight"].strip()):
        raise ValueError("claim_highlight must be text matching claim after fact resolution")
    if page.get("layout_version", "0.1") != "0.1":
        raise ValueError("unsupported layout_version")
    _check_content_geometry({k: v for k, v in page.items() if k != "blocks"}, "page", "")
    if not ID_RE.fullmatch(page["id"]):
        raise ValueError("supply a stable SVG-compatible page id")
    if is_auto:
        _plans({"pages": [page]})
        check_nodes = (blocks[0], *blocks[0]["items"])
    else:
        check_nodes = (blocks[0],)
    for block in check_nodes:
        identity = block.get("id")
        if not isinstance(identity, str) or not ID_RE.fullmatch(identity) or identity in reserved:
            raise ValueError(f"duplicate or invalid block id {identity!r}; use a unique SVG-compatible id")
        reserved.add(identity)
    if is_auto and len(blocks[0]["items"]) == 3:
        sub_id = f"{blocks[0]['id']}--sub"
        if sub_id in reserved:
            raise ValueError(f"reserved nested container id {sub_id!r} collides with an existing id")
        reserved.add(sub_id)
    validate_items = blocks[0]["items"] if is_auto else [blocks[0]]
    for i, item in enumerate(validate_items):
        kind = _kind(item)
        where_i = f"blocks[0].items[{i}]" if is_auto else "blocks[0]"
        if not set(item).difference({"id", "block", "focus_role", "focus_tag"}):
            raise ValueError(f"{where_i}: supply the actual content of the visual")
        fields = ()
        if kind == "ft_chart":
            if not isinstance(item.get("asset"), str) or not isinstance(item.get("data"), dict) or not item["data"]:
                raise ValueError(f"{where_i}: ft_chart requires an asset and data")
            key = item["asset"].removeprefix("chart.")
            if key not in IMPLEMENTED:
                raise ValueError(f"{where_i}: expected an executable chart asset")
            fields = FAMILY_FIELDS[_family(key)]
        _check_content_geometry(item, where_i, kind, chart_data=fields)


def _validate_ending_actions(page, template_root):
    actions = page["actions"]
    if not isinstance(actions, list):
        raise ValueError("actions must be an array")
    if not actions:
        return
    if page.get("brand_closing"):
        raise ValueError("brand_closing cannot display actions; use a separate action page")
    # The template_design block is expanded against the bundled prototype.
    # The selected template may further restrict what that block can show.
    for root in dict.fromkeys((DEFAULT_TEMPLATE, Path(template_root).resolve())):
        catalog = read_json(root / "templates" / "page-catalog.json")
        family = catalog["families"]["ending"]
        schema = family["content_schema"]["properties"]["actions"]
        slots = family["variants"]["actions"]["capacity"]
        limit = min(slots, schema.get("maxItems", slots))
        if len(actions) > limit:
            raise ValueError(f"actions: got {len(actions)}, capacity {limit} for design.ending/actions; "
                             "split the actions across pages")
        validate_schema(actions, schema, "actions")


def _validate_storyline_shape(storyline: dict, template_root=DEFAULT_TEMPLATE) -> list[str]:
    errors: list[str] = []
    if not isinstance(storyline, dict):
        return ["storyline must be a JSON object"]
    pages = storyline.get("pages")
    if not isinstance(pages, list) or not pages:
        return ["storyline.pages must be a nonempty array"]
    reserved = set()
    if has_storyline_layout(storyline):
        if _declared(storyline):
            errors.append("auto_layout belongs in pages[i].blocks")
        if storyline.get("storyline_version", STORYLINE_VERSION) != STORYLINE_VERSION:
            errors.append(f"unsupported storyline_version; expected {STORYLINE_VERSION!r}")
        if storyline.get("schema_version", "0.1") != "0.1":
            errors.append("unsupported presentation schema_version")
        if type(storyline.get("revision", 1)) is not int or storyline.get("revision", 1) < 1:
            errors.append("revision must be a positive integer")
        for other in pages:
            if isinstance(other, dict) and isinstance(other.get("id"), str):
                reserved.add(other["id"])
                if str(other.get("role")).strip().lower() not in {"cover", "ending"}:
                    slug = _slug(other["id"], "slide")
                    reserved.update((f"{slug}-hdr", f"{slug}-foot"))
    seen: set[str] = set()
    for idx, page in enumerate(pages):
        if not isinstance(page, dict):
            errors.append(f"pages[{idx}] must be an object")
            continue
        pid = page.get("id")
        if not isinstance(pid, str) or not pid.strip():
            errors.append(f"pages[{idx}].id must be a nonempty string")
        elif pid in seen:
            errors.append(f"duplicate page id: {pid!r}")
        else:
            seen.add(pid)
        role = str(page.get("role") or "argument").strip().lower()
        if role not in VALID_ROLES:
            errors.append(f"pages[{idx}] ({pid}): unsupported role {role!r}; choose from {sorted(VALID_ROLES)}")
        raw_sec = str(page.get("section") or "").strip().lower()
        if raw_sec and raw_sec not in {"main", "backup", "appendix"}:
            errors.append(f"pages[{idx}] ({pid}): unsupported section {raw_sec!r}; choose from ['backup', 'main']")
        title = page.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"pages[{idx}] ({pid}): nonempty title is required")
        if role == "ending" and "actions" in page:
            try:
                _validate_ending_actions(page, template_root)
            except (KeyError, TypeError, ValueError, OSError) as exc:
                errors.append(f"pages[{idx}] ({pid}): {exc}")
        if _declared(page):
            try:
                _validate_declared_page(page, role, reserved)
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                detail = str(exc).removeprefix("pages[0].").removeprefix("pages[0]: ")
                errors.append(f"pages[{idx}] ({pid}): {detail}")
    return errors


def audit_storyline(storyline: dict, *, template_root=DEFAULT_TEMPLATE) -> dict:
    """Audit thinking, argumentative completeness, and grounding BEFORE building any slide."""
    errors = _validate_storyline_shape(storyline, template_root)
    warnings: list[dict] = []
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings}

    pages = storyline["pages"]
    deck_kind = str(storyline.get("deck_kind") or "explain").strip().lower()
    if deck_kind == "decision" and not str(storyline.get("decision_goal") or "").strip():
        warnings.append({
            "code": "missing_decision_goal",
            "page_id": "_deck",
            "message": "decision 类汇报缺少 decision_goal（本场希望听众拍什么板），易导致全稿沦为工作流水账。",
        })
    if not str(storyline.get("audience") or "").strip():
        warnings.append({
            "code": "missing_audience",
            "page_id": "_deck",
            "message": "storyline 缺少 audience（听众职责与权责背景），可能导致视角错位。",
        })

    content_pages = [p for p in pages if str(p.get("role") or "argument").strip().lower() not in {"cover", "ending"}]
    main_content_pages = [p for p in content_pages if _page_section(p) == "main"]
    backup_pages = [p for p in content_pages if _page_section(p) == "backup"]
    roles = {str(p.get("role") or "argument").strip().lower() for p in pages}
    has_counter = any(str(p.get("counter_argument") or "").strip() for p in content_pages) or ("debate" in roles)

    for page in content_pages:
        pid = page["id"]
        role = str(page.get("role") or "argument").strip().lower()
        section = _page_section(page)
        title = str(page.get("title") or "").strip()
        claim = str(page.get("claim") or "").strip()
        source = str(page.get("source") or "").strip()
        logic = str(page.get("logic_relation") or "").strip()
        vhint = str(page.get("visual_hint") or "").strip()

        if deck_kind == "decision" and section == "main" and role not in {"decision", "debate", "summary"}:
            expository_blob = f"{title} {page.get('kicker') or ''} {logic}"
            if any(sig in expository_blob for sig in EXPOSITORY_SIGNALS):
                warnings.append({
                    "code": "expository_page_in_main_consider_backup",
                    "page_id": pid,
                    "message": "该页偏概念解释/主体定义/背景说明文，非决策汇报必经页；建议标 section='backup' 下沉至末尾 Backup 备查组，保持主片高信息密度。",
                })

        if not claim:
            warnings.append({
                "code": "missing_claim_takeaway",
                "page_id": pid,
                "message": "内容页缺少 claim（判断副标题 takeaway），仅写标题极易退化为说明文目录。",
            })
        else:
            if claim == title:
                warnings.append({
                    "code": "claim_repeats_title",
                    "page_id": pid,
                    "message": "claim 与 title 完全重复；主标题应概括维度（4–10字），claim 写具体判断与依据。",
                })
            if len(claim) >= 6 and not any(sig in claim for sig in JUDGMENT_SIGNALS):
                warnings.append({
                    "code": "weak_judgment_claim",
                    "page_id": pid,
                    "message": "claim 缺少明确判断词、数量或因果/取舍立场，建议改写为可反驳的书面论点句。",
                })
        if not logic and not vhint and "blocks" not in page:
            warnings.append({
                "code": "missing_logic_relation",
                "page_id": pid,
                "message": "未声明 logic_relation 或 visual_hint，将仅凭标题/论点推断图示，建议写清本页论证关系（如跨部泳道/因果分岔/增减桥）。",
            })
        if not source:
            warnings.append({
                "code": "missing_source_grounding",
                "page_id": pid,
                "message": "未填 source（数据或文件出处），请补齐以防脱离源材料与事实失真。",
            })
        if role == "decision":
            joined = " ".join(str(page.get(k) or "") for k in ("claim", "evidence_summary", "logic_relation"))
            if not any(tok in joined for tok in ("选项", "方案", "不决", "影响", "截止", "时点", "今日", "责任", "分工", "四要件")):
                warnings.append({
                    "code": "incomplete_decision_four_elements",
                    "page_id": pid,
                    "message": "决策页建议在思路中写明四要件（互斥选项/推荐、不决后果、决策方、截止时点）。",
                })

    if deck_kind == "decision" and len(content_pages) >= 3 and "decision" not in roles:
        warnings.append({
            "code": "missing_decision_page",
            "page_id": "_deck",
            "message": "决策类汇报（deck_kind='decision'）未设置 role='decision' 页，易出现前面讲完后面不知拍什么板的断点。",
        })
    # Per 2026-12-22 user decision: dialectical counterargument/rebuttal belongs in pre-writing
    # reasoning & speaker notes, NOT forced onto final PPT slides as a warning.

    if len(main_content_pages) >= 7 and not backup_pages:
        warnings.append({
            "code": "main_deck_too_long_consider_backup",
            "page_id": "_deck",
            "message": f"主片正文已达 {len(main_content_pages)} 页且未分出 Backup 备查组；请复核详略，将概念定义、背景铺垫与细项明细标 section='backup' 移至末尾。",
        })

    arg_audit: dict | None = None
    try:
        use_shared_scripts()
        import argument_graph as _ag
        arg_audit = _ag.validate_argument_graph(storyline)
    except (ImportError, OSError, TypeError, ValueError, KeyError, AttributeError):
        arg_audit = None

    if arg_audit and arg_audit.get("active"):
        seen_warn = {(w.get("code"), w.get("page_id")) for w in warnings if isinstance(w, dict)}
        for w in arg_audit.get("warnings") or []:
            key = (w.get("code"), w.get("page_id"))
            if key not in seen_warn:
                warnings.append(w)
                seen_warn.add(key)
        arg_errors = [
            f"{e.get('code')}: {e.get('message')}" if isinstance(e, dict) else str(e)
            for e in (arg_audit.get("errors") or [])
        ]
        if arg_errors:
            return {
                "valid": False,
                "errors": arg_errors,
                "warnings": warnings,
                "content_page_count": len(content_pages),
                "main_page_count": len(main_content_pages),
                "backup_page_count": len(backup_pages),
                "has_decision_page": "decision" in roles,
                "has_counter_argument": has_counter,
                "argument_graph": arg_audit,
            }

    return {
        "valid": True,
        "errors": [],
        "warnings": warnings,
        "content_page_count": len(content_pages),
        "main_page_count": len(main_content_pages),
        "backup_page_count": len(backup_pages),
        "has_decision_page": "decision" in roles,
        "has_counter_argument": has_counter,
        "argument_graph": arg_audit,
    }


def _reid_block(block: dict, prefix: str) -> dict:
    """Assign deterministic page-scoped IDs so multi-page skeletons never collide."""
    out = copy.deepcopy(block)
    out["id"] = prefix
    if out.get("block") in {"split", "stack"} and isinstance(out.get("items"), list):
        out["items"] = [_reid_block(child, f"{prefix}-{i + 1}") for i, child in enumerate(out["items"])]
    return out


def _skeleton_for_token(token: str, block_id: str) -> tuple[dict, str, str]:
    """Resolve an explicit visual token (ui block, design.*, chart.*, or ft_chart:chart.*) into a valid starter block."""
    raw = str(token or "").strip()
    if not raw:
        raise ValueError("empty visual token")
    if raw.startswith("template_design:"):
        raw = raw.split(":", 1)[1].strip()
    if raw.startswith("design."):
        from presentation_template_designs import template_design_catalog
        rec = template_design_catalog(raw)
        ex_page = (rec.get("example") or {}).get("pages", [{}])[0]
        blk = {
            "id": block_id,
            "block": "template_design",
            "design": raw,
            "include_heading": False,
            "content": copy.deepcopy(ex_page.get("content") or {}),
        }
        return blk, f"template_design:{raw}", f"模板版式 ({raw})"
    if raw.startswith("ft_chart:"):
        raw = raw.split(":", 1)[1].strip()
    if raw.startswith("chart."):
        desc = describe_chart_asset(raw)
        ex = copy.deepcopy(desc.get("example") or {})
        blk = {
            "id": block_id,
            "block": "ft_chart",
            "asset": raw,
            "data": ex.get("data", {}),
            "options": {
                **ex.get("options", {}),
                "legend_position": "top",
                "show_values": True,
                "highlight_categories": [],
            },
        }
        return blk, raw, f"FT 图表 ({raw})"
    clean = raw.removeprefix("ui.")
    if clean not in UI_BLOCKS:
        raise ValueError(f"unknown visual block or chart token: {token!r}")
    entry = UI_BLOCKS[clean]
    # Catalog examples demonstrate the full API and often fill a whole slide.
    # A storyline sketch needs room for its own claim, title and companion.
    # Never send author-supplied blocks through the sample path.
    if clean in _STARTER_PAYLOADS:
        ex = {"block": clean, **_STARTER_PAYLOADS[clean]}
    else:
        ex = entry.get("example") or {"block": clean}
    return _reid_block(ex, block_id), clean, entry.get("label", clean)


_EXAMPLE_NOTICE = "图中内容为示例"
_STARTER_PAYLOADS: dict[str, dict] = {
    "status_track": {
        "items": [{"label": "示例甲", "status": "done"}, {"label": "示例乙", "status": "active"},
                  {"label": "示例丙", "status": "risk"}],
        "callout": {"title": "偏差待核", "lines": ["原因待核实", "影响待评估"]},
    },
    "composition_bar": {
        "total_label": "示例合计", "total": 3,
        "parts": [{"label": "示例甲", "value": 2}, {"label": "示例乙", "value": 1, "tone": "focus"}],
    },
    "fork_paths": {
        "headers": ["现状", "症结", "处理路径", "结果"],
        "source": {"label": "现状待核", "detail": ["范围待定"]},
        "cause": {"title": "原因待核"},
        "paths": [{"title": "方案甲", "points": ["措施待定", "条件待核"], "outcome": "影响待评估"},
                  {"title": "方案乙", "points": ["措施待定", "条件待核"], "outcome": "影响待评估"}],
    },
    "as_is_to_be": {
        "as_is": {"title": "现状", "metric": "待核", "points": ["基线待核实", "范围待明确"]},
        "assumptions": {"bridge_label": "推演条件", "actions_title": "措施", "premises_title": "前提",
                        "actions": ["措施待定"], "premises": ["适用条件待核"]},
        "to_be": {"title": "预期", "metric": "待测", "points": ["目标区间待测算", "风险待评估"]},
        "rebuttal": {"concern": "主要异议待核", "response": "回应依据与适用边界待核"},
    },
    "decision_ask": {
        "decisions": [{"priority": "P0", "category": "决策", "topic": "待决事项",
                       "options": ["方案甲待补", "方案乙待补"], "recommendation": "待比较",
                       "impact": "影响待核", "owner": "决策方待明确", "deadline": "时限待定"}],
        "supports": [{"blocker": "待核实", "ask": "协调事项待定", "owner": "责任方待明确", "deadline": "时限待定"}],
    },
}


def _apply_skin_to_block(
    blk: dict,
    token: str,
    *,
    intent_text: str,
    audience_ctx: dict | None,
    deck_skin_lock: dict[str, str] | None,
    page: dict | None = None,
) -> tuple[dict, dict[str, str]]:
    """Recommend and attach orthogonal visual skin to any block (auto, explicit_hint, or split child)."""
    lock_next = dict(deck_skin_lock or {})
    if not isinstance(blk, dict):
        return {}, lock_next
    clean_tok = str(token or blk.get("block") or "").strip().removeprefix("ui.")
    page_obj = page or {}
    rec = recommend_visual_skin(
        clean_tok,
        intent=intent_text,
        audience_context=audience_ctx,
        deck_skin_lock=lock_next,
    )
    param = rec.get("skin_param")
    skin = rec.get("recommended_skin")
    if param and page_obj.get(param):
        skin = str(page_obj[param]).strip().lower()
    elif page_obj.get("style_variant") and param in {"card_style", "table_style", "flow_style"}:
        skin = str(page_obj["style_variant"]).strip().lower()

    if param and skin:
        if blk.get("block") == "ft_chart" or param == "chart_style":
            opts = blk.setdefault("options", {})
            if isinstance(opts, dict) and not opts.get("chart_style"):
                opts["chart_style"] = skin
        elif not blk.get(param):
            blk[param] = skin
        if param in {"table_style", "card_style", "flow_style"} and param not in lock_next:
            lock_next[param] = skin
    return rec, lock_next


def _build_split_combo(
    left_tok: str,
    right_tok: str,
    page_id: str,
    page: dict,
    *,
    intent_text: str = "",
    audience_ctx: dict | None = None,
    deck_skin_lock: dict[str, str] | None = None,
) -> tuple[dict, list[str], str, dict, dict[str, str]]:
    left_blk, left_key, left_lbl = _skeleton_for_token(left_tok, f"{page_id}-left")
    right_blk, right_key, right_lbl = _skeleton_for_token(right_tok, f"{page_id}-right")
    rec_l, lock_1 = _apply_skin_to_block(
        left_blk, left_key, intent_text=intent_text, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock, page=page
    )
    rec_r, lock_2 = _apply_skin_to_block(
        right_blk, right_key, intent_text=intent_text, audience_ctx=audience_ctx, deck_skin_lock=lock_1, page=page
    )

    # Enforce asymmetric 65:35 focal/context rule (never equal 1:1!)
    left_is_ctx = left_key in CONTEXT_BIAS_BLOCKS and right_key not in CONTEXT_BIAS_BLOCKS
    right_is_ctx = right_key in CONTEXT_BIAS_BLOCKS and left_key not in CONTEXT_BIAS_BLOCKS
    if left_is_ctx:
        ratios = [1, 1.9]
        left_blk["focus_role"] = "context"
        left_blk["focus_tag"] = str(page.get("left_focus_tag") or "全局定位 · 辅区")
        right_blk["focus_role"] = "focal"
        right_blk["focus_tag"] = str(page.get("right_focus_tag") or "主要矛盾 · 主区")
    elif right_is_ctx:
        ratios = [1.85, 1]
        left_blk["focus_role"] = "focal"
        left_blk["focus_tag"] = str(page.get("left_focus_tag") or "核心论证 · 主区")
        right_blk["focus_role"] = "context"
        right_blk["focus_tag"] = str(page.get("right_focus_tag") or "边界约束 · 辅区")
    else:
        ratios = [1.75, 1]
        left_blk["focus_role"] = "focal"
        left_blk["focus_tag"] = str(page.get("left_focus_tag") or "主论证区")
        right_blk["focus_role"] = "context"
        right_blk["focus_tag"] = str(page.get("right_focus_tag") or "辅助对照")

    split_blk = {
        "id": f"{page_id}-split",
        "block": "split",
        "ratios": ratios,
        "column_gap": 20,
        "items": [left_blk, right_blk],
    }
    primary_skin = rec_l if rec_l.get("recommended_skin") else rec_r
    return split_blk, [left_key, right_key], f"非对称双图 split ({left_lbl} + {right_lbl})", primary_skin, lock_2


def _route_single_page(
    page: dict,
    used_blocks: list[str],
    *,
    audience_ctx: dict | None = None,
    deck_skin_lock: dict | None = None,
) -> dict:
    pid = _slug(page["id"], "slide")
    role = str(page.get("role") or "argument").strip().lower()
    if role == "cover":
        # Emit intuitive eyebrow / hero_title / topic aliases matching schema & SKILL.md (Issue #2).
        hero_title = str(page.get("title") or "专项汇报")
        eyebrow = str(page.get("kicker") or page.get("subtitle") or "专项推进汇报")
        return {
            "page_id": page["id"],
            "role": role,
            "selection_mode": "structural_cover",
            "visual_keys": ["template_design:design.cover/split"],
            "visual_label": "封面模板 (design.cover/split)",
            "block": {
                "id": f"{pid}-cover",
                "block": "template_design",
                "design": "design.cover/split",
                "content": {
                    "eyebrow": eyebrow,
                    "hero_title": hero_title,
                    "topic": str(page.get("topic") or "核心判断与推进方案"),
                    "author": str(page.get("author") or ""),
                    "department": str(page.get("department") or ""),
                    "date": str(page.get("date") or ""),
                },
            },
            "alternatives": [],
            "dimension_analysis": None,
            "suggested_icons": [],
        }
    if role == "ending":
        actions = page.get("actions")
        if isinstance(actions, list) and actions:
            content = {
                "title": str(page.get("title") or "近期行动安排"),
                "closing_message": str(page.get("claim") or "按既定分工与节点推进落实"),
                "actions": copy.deepcopy(actions),
            }
            design = "design.ending/actions"
        else:
            content = {
                "title": str(page.get("title") or "后续跟进"),
                "closing_message": str(page.get("claim") or "按既定分工与节点推进落实"),
            }
            design = "design.ending/thanks"
        return {
            "page_id": page["id"],
            "role": role,
            "selection_mode": "structural_ending",
            "visual_keys": [f"template_design:{design}"],
            "visual_label": f"收束模板 ({design})",
            "block": {
                "id": f"{pid}-ending",
                "block": "template_design",
                "design": design,
                "content": content,
            },
            "alternatives": [],
            "dimension_analysis": None,
            "suggested_icons": [],
        }

    if "blocks" in page:
        # No demo payload, no remapping of IDs and no skin/tag overrides. Even
        # the internal plan only needs type and role information.
        group = page["blocks"][0]
        is_auto_grp = str(group.get("block") or "").removeprefix("ui.") == "auto_layout"
        items = group["items"] if is_auto_grp else [group]
        keys = [item.get("asset") if item["block"].removeprefix("ui.") == "ft_chart"
                else item["block"].removeprefix("ui.") for item in items]
        entry = {"page_id": page["id"], "role": role,
                 "selection_mode": "declared_auto_layout" if is_auto_grp else "declared_single_block",
                 "visual_keys": keys, "focus_roles": [item.get("focus_role", "equal") for item in items],
                 "visual_label": ("多图示关系组合（待实测）" if group.get("relation") else "主辅证据组合（待实测）") if is_auto_grp else f"显式声明积木（{keys[0]}）",
                 "alternatives": []}
        if is_auto_grp and group.get("relation"):
            entry["relation"] = group["relation"]
        return entry

    vhint = str(page.get("visual_hint") or "").strip()
    sec_hint = str(page.get("secondary_hint") or "").strip()
    sec_logic = str(page.get("secondary_logic") or "").strip()
    page_intent = "；".join(
        p for p in (
            str(page.get("logic_relation") or "").strip(),
            str(page.get("title") or "").strip(),
            str(page.get("claim") or "").strip(),
            str(page.get("evidence_summary") or "").strip(),
        ) if p
    )

    # 1. Explicit split:left+right combo (propagates audience_context & deck_skin_lock to both children!)
    if vhint.lower().startswith("split:") and "+" in vhint:
        pair = vhint.split(":", 1)[1]
        left_tok, right_tok = [p.strip() for p in pair.split("+", 1)]
        blk, keys, label, s_rec, lock_next = _build_split_combo(
            left_tok, right_tok, pid, page,
            intent_text=page_intent, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock,
        )
        return {
            "page_id": page["id"],
            "role": role,
            "selection_mode": "explicit_split_combo",
            "visual_keys": keys,
            "visual_label": label,
            "block": blk,
            "recommended_skin": s_rec.get("recommended_skin"),
            "skin_family": s_rec.get("active_skin_family"),
            "deck_skin_lock_next": lock_next,
            "alternatives": [],
            "dimension_analysis": None,
            "suggested_icons": [],
        }

    # 2. Explicit single block / chart (with Kleene/VRC policy validation + optional secondary split)
    if vhint:
        from presentation_semantic_compiler import evaluate_asset_gates, infer_routing_features
        _vh_norm = vhint if vhint.startswith(("ui.", "chart.", "design.")) else f"ui.{vhint}"
        _vh_feats = infer_routing_features(page_intent, str(page.get("data_shape") or ""))
        _vh_gate = evaluate_asset_gates(_vh_norm, _vh_feats)
        _vh_policy_warnings = list(_vh_gate.get("warning_rules") or [])
        if _vh_norm == "ui.status_track" and _vh_feats.get("has_status_or_risk") is False:
            _vh_policy_warnings.append({
                "id": "STATUS-TRACK-SEMANTIC-GUARD",
                "reason": "页面语义未含进度/风险/状态追踪词，visual_hint='status_track' 会硬编码「已完成/推进中/风险 N 项」；已自动改用 ui.card_grid。",
                "alternatives": ["ui.card_grid", "ui.interval_timeline"],
            })
            vhint = "card_grid"
        if sec_hint:
            blk, keys, label, s_rec, lock_next = _build_split_combo(
                vhint, sec_hint, pid, page,
                intent_text=page_intent, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock,
            )
            return {
                "page_id": page["id"],
                "role": role,
                "selection_mode": "explicit_primary_plus_secondary",
                "visual_keys": keys,
                "visual_label": label,
                "block": blk,
                "recommended_skin": s_rec.get("recommended_skin"),
                "skin_family": s_rec.get("active_skin_family"),
                "deck_skin_lock_next": lock_next,
                "alternatives": [],
                "dimension_analysis": None,
                "suggested_icons": [],
            }
        if sec_logic:
            sec_route = route_visual(
                sec_logic, used_blocks=[*used_blocks, vhint], top_k=2,
                audience_context=audience_ctx, deck_skin_lock=deck_skin_lock,
            )
            sec_pick = sec_route["primary_recommendation"]
            sec_tok = sec_pick.get("ft_asset") or sec_pick["target"]
            blk, keys, label, s_rec, lock_next = _build_split_combo(
                vhint, sec_tok, pid, page,
                intent_text=page_intent, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock,
            )
            return {
                "page_id": page["id"],
                "role": role,
                "selection_mode": "explicit_primary_plus_routed_secondary",
                "visual_keys": keys,
                "visual_label": label,
                "block": blk,
                "recommended_skin": s_rec.get("recommended_skin"),
                "skin_family": s_rec.get("active_skin_family"),
                "deck_skin_lock_next": lock_next,
                "alternatives": [a["target"] for a in sec_route.get("alternatives", [])],
                "dimension_analysis": sec_route.get("dimension_analysis"),
                "suggested_icons": sec_route.get("suggested_icons", []),
            }
        blk, key, label = _skeleton_for_token(vhint, f"{pid}-vis")
        s_rec, lock_next = _apply_skin_to_block(
            blk, key, intent_text=page_intent, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock, page=page
        )
        alt_tokens: list[str] = []
        hint_icons: list[dict] = []
        if page_intent:
            alt_route = route_visual(
                page_intent,
                data_shape=str(page.get("data_shape") or "").strip(),
                used_blocks=[*used_blocks, key],
                top_k=4,
                audience_context=audience_ctx,
                deck_skin_lock=lock_next,
            )
            hint_icons = alt_route.get("suggested_icons", [])
            cand_list = [alt_route["primary_recommendation"], *alt_route.get("alternatives", [])]
            seen_alt = {key, key.removeprefix("ui."), key.removeprefix("template_design:")}
            for cand in cand_list:
                tok = cand.get("template_id") or cand.get("ft_asset") or cand["target"]
                norm = tok.removeprefix("ui.")
                if tok in seen_alt or norm in seen_alt:
                    continue
                seen_alt.add(tok)
                seen_alt.add(norm)
                alt_tokens.append(tok)
                if len(alt_tokens) >= 3:
                    break
        return {
            "page_id": page["id"],
            "role": role,
            "selection_mode": "explicit_hint",
            "visual_keys": [key],
            "visual_label": label,
            "block": blk,
            "recommended_skin": s_rec.get("recommended_skin"),
            "skin_family": s_rec.get("active_skin_family"),
            "deck_skin_lock_next": lock_next,
            "alternatives": alt_tokens,
            "dimension_analysis": None,
            "suggested_icons": hint_icons,
        }

    # 3. Auto-route from logic_relation + claim + evidence_summary + role bias
    intent_parts = [
        str(page.get("logic_relation") or "").strip(),
        str(page.get("title") or "").strip(),
        str(page.get("claim") or "").strip(),
        str(page.get("evidence_summary") or "").strip(),
    ]
    if page.get("counter_argument"):
        intent_parts.append("反方 质疑 拆驳 As-Is To-Be")
    if role == "decision":
        intent_parts.append("拍板 决策 需确定 不决影响")
    elif role == "debate":
        intent_parts.append("As-Is To-Be 反驳 质疑 对比论证")
    elif role == "summary" and not str(page.get("logic_relation") or "").strip():
        intent_parts.append("盘面 状态 总体受控 核心指标")
    combined_intent = "；".join(p for p in intent_parts if p)

    routed = route_visual(
        combined_intent,
        data_shape=str(page.get("data_shape") or "").strip(),
        used_blocks=used_blocks,
        top_k=3,
        audience_context=audience_ctx,
        deck_skin_lock=deck_skin_lock,
    )
    primary = routed["primary_recommendation"]
    skin_rec = routed.get("skin_recommendation") or {}
    primary_tok = primary.get("template_id") or primary.get("ft_asset") or primary["target"]

    # Guard: if auto-routed pick is a pure-text skeleton/callout (unlikely) or if role has strong default
    if primary_tok.removeprefix("ui.") in {"callout_banner", "badge_row"} and role in ROLE_DEFAULT_HINTS:
        primary_tok = ROLE_DEFAULT_HINTS[role]

    if sec_hint or sec_logic:
        if sec_hint:
            sec_tok = sec_hint
        else:
            sec_route = route_visual(
                sec_logic, used_blocks=[*used_blocks, primary_tok], top_k=2,
                audience_context=audience_ctx, deck_skin_lock=deck_skin_lock,
            )
            sec_pick = sec_route["primary_recommendation"]
            sec_tok = sec_pick.get("template_id") or sec_pick.get("ft_asset") or sec_pick["target"]
        blk, keys, label, s_rec, lock_next = _build_split_combo(
            primary_tok, sec_tok, pid, page,
            intent_text=combined_intent, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock,
        )
        skin_rec = s_rec
        routed_lock_next = lock_next
        mode = "auto_routed_split"
    else:
        blk, key, label = _skeleton_for_token(primary_tok, f"{pid}-vis")
        if skin_rec.get("skin_param") and skin_rec.get("recommended_skin") and isinstance(blk, dict):
            if blk.get("block") == "ft_chart" or skin_rec["skin_param"] == "chart_style":
                blk.setdefault("options", {})["chart_style"] = skin_rec["recommended_skin"]
            else:
                blk[skin_rec["skin_param"]] = skin_rec["recommended_skin"]
        routed_lock_next = routed.get("deck_skin_lock_next")
        keys = [key]
        mode = "auto_routed"

    # The router supplies illustrative skeletons with demo values and a fixed
    # split. Preserve the proposed roles only, pending two real payloads.
    suggestion = routed.get("composition_suggestion") if mode == "auto_routed" else None
    composition = None
    if suggestion:
        composition = {
            "mode": suggestion["mode"],
            "focal": suggestion.get("focal") or suggestion.get("main_focal"),
            "context": suggestion.get("context") or suggestion.get("top_context"),
            "status": "requires_bound_data",
            "next_step": "同一论点有两份互补证据时，在该页 blocks 内声明 auto_layout.items 和 focus_role，运行 draft --storyline。已有作者意图可用 draft --auto-layout。",
        }
    return {
        "page_id": page["id"],
        "role": role,
        "selection_mode": mode,
        "composition_suggestion": composition,
        "visual_keys": keys,
        "visual_label": label,
        "block": blk,
        "matched_signals": primary.get("matched_signals", []),
        "elastic_variants": primary.get("elastic_variants"),
        "focus_cue": primary.get("focus_cue"),
        "recommended_skin": skin_rec.get("recommended_skin"),
        "skin_family": skin_rec.get("active_skin_family"),
        "deck_skin_lock_next": routed_lock_next,
        "alternatives": [
            a.get("template_id") or a.get("ft_asset") or a["target"] for a in routed.get("alternatives", [])
        ],
        "dimension_analysis": routed.get("dimension_analysis"),
        "suggested_icons": routed.get("suggested_icons", []),
    }


def plan_storyline(storyline: dict, *, template_root=DEFAULT_TEMPLATE) -> dict:
    """Audit a storyline and run whole-deck anti-monotony visual routing without mutating disk."""
    if has_storyline_layout(storyline) and isinstance(storyline.get("brief"), dict):
        context = {k: storyline["brief"][k] for k in ("audience", "decision_goal", "scene_brief")
                   if k in storyline["brief"]}
        storyline = {**context, **storyline}
    audit = audit_storyline(storyline, template_root=template_root)
    if not audit["valid"]:
        return {"valid": False, "storyline_audit": audit, "pages": []}

    used_blocks: list[str] = []
    plans: list[dict] = []
    consecutive_repeats: list[str] = []
    prev_primary: str | None = None
    deck_skin_lock: dict[str, str] = {}
    audience_ctx: dict = {
        "raw_description": str(storyline.get("audience") or ""),
        "current_task": {"objective": str(storyline.get("decision_goal") or "")},
    }
    if isinstance(storyline.get("scene_brief"), dict):
        audience_ctx["scene_brief"] = copy.deepcopy(storyline["scene_brief"])
    if isinstance(storyline.get("deck_skin_lock"), dict):
        deck_skin_lock = {str(k): str(v) for k, v in storyline["deck_skin_lock"].items() if v}

    for page in storyline["pages"]:
        entry = _route_single_page(page, used_blocks, audience_ctx=audience_ctx, deck_skin_lock=deck_skin_lock)
        entry["section"] = _page_section(page)
        plans.append(entry)
        role = entry["role"]
        if role not in {"cover", "ending"}:
            if isinstance(entry.get("deck_skin_lock_next"), dict) and entry["deck_skin_lock_next"]:
                deck_skin_lock = dict(entry["deck_skin_lock_next"])
            roles = entry.get("focus_roles") or []
            prim = entry["visual_keys"][roles.index("focal") if "focal" in roles else 0]
            if prev_primary and prev_primary == prim:
                consecutive_repeats.append(f"{page['id']} ({prim})")
            prev_primary = prim
            used_blocks.extend(entry["visual_keys"])

    distinct = len(set(used_blocks))
    variety_ratio = round(distinct / len(used_blocks), 2) if used_blocks else 0.0
    return {
        "valid": True,
        "storyline_version": STORYLINE_VERSION,
        "project_id": storyline.get("project_id", "new-report"),
        "audience": storyline.get("audience", "决策班子"),
        "decision_goal": storyline.get("decision_goal", ""),
        "storyline_audit": audit,
        "example_pages": [p["page_id"] for p in plans if p["role"] not in {"cover", "ending"}
                          and p["selection_mode"] != "declared_auto_layout"],
        "deck_visual_summary": {
            "total_pages": len(plans),
            "content_pages": audit["content_page_count"],
            "main_pages": audit["main_page_count"],
            "backup_pages": audit["backup_page_count"],
            "distinct_visuals": distinct,
            "visual_variety_ratio": variety_ratio,
            "used_sequence": used_blocks,
            "consecutive_repeats": consecutive_repeats,
            "deck_skin_lock": deck_skin_lock,
        },
        "pages": [
            {k: v for k, v in p.items() if k != "block"}
            for p in plans
        ],
        "_compiled_plans": plans,
    }


def _starter_notes(page: dict) -> str:
    """Generate concise written notes without layout or widget instructions."""
    parts = []
    claim = str(page.get("claim") or "").strip()
    evidence = str(page.get("evidence_summary") or "").strip()
    counter = str(page.get("counter_argument") or "").strip()
    if claim:
        parts.append(claim.rstrip("。") + "。")
    if evidence:
        parts.append(evidence.rstrip("。") + "。")
    if counter:
        parts.append(counter.rstrip("。") + "。")
    if not parts:
        title = str(page.get("title") or "").strip()
        role = str(page.get("role") or "").strip().lower()
        if role == "cover":
            parts.append(f"本次汇报围绕「{title}」展开，重点交代核心结论、关键依据与待确定事项。")
        else:
            parts.append(f"本页聚焦「{title}」，呈现核心事实、关键依据与适用边界。")
    return "".join(parts)


def _bound_brief(storyline, theme_pack, tokens):
    brief = copy.deepcopy(storyline.get("brief", {}))
    if not isinstance(brief, dict):
        raise TypeError("brief must be an object")
    for key in ("audience", "decision_goal", "scene_brief", "theme_pack", "palette_id", "design_profile",
                "fact_binding_policy", "execution_ledger_verified", "confidentiality_level", "custom_skin"):
        if key in storyline:
            if key in brief and brief[key] != storyline[key]:
                raise ValueError(f"{key} conflicts with brief.{key}")
            brief[key] = copy.deepcopy(storyline[key])
    if theme_pack:
        if brief.get("theme_pack") is not None and brief["theme_pack"] != theme_pack:
            raise ValueError("--theme-pack conflicts with brief.theme_pack")
        brief["theme_pack"] = theme_pack
    if str(brief.get("fact_binding_policy", "advisory")).strip().lower() not in ("advisory", "strict"):
        raise ValueError("brief.fact_binding_policy must be strict or advisory")
    if not isinstance(brief.get("execution_ledger_verified", True), bool):
        raise TypeError("brief.execution_ledger_verified must be a boolean")
    brief.setdefault("audience", "决策班子")
    if tokens is None:
        brief.setdefault("design_profile", profile_identity())
    if brief.get("theme_pack") is None:
        brief.setdefault("palette_id", "classic")
    return brief


def _review_supplied_refs(author):
    """Check author fact IDs and versioned source IDs. Keep free citations for review."""
    sources = {s["id"]: s for s in author["sources"]}
    needs_review = []
    for page in author["pages"]:
        if not any(b["block"] in ("auto_layout", "ui.auto_layout") for b in page["blocks"]):
            continue
        pending = [page]
        review = False
        while pending:
            node = pending.pop()
            if isinstance(node, list):
                pending.extend(node)
            if not isinstance(node, dict):
                continue
            pending.extend(node.values())
            if "fact_ref" in node:
                fid = node["fact_ref"]
                if not isinstance(fid, str) or fid.strip() not in author["facts"]:
                    raise ValueError(f"{page['id']}: unknown fact_ref in supplied data")
            if "source_ref" not in node:
                continue
            ref = node["source_ref"]
            if isinstance(ref, dict) and {"id", "revision"} <= ref.keys():
                source = sources.get(ref["id"])
                if (not source or type(ref["revision"]) is not int or ref["revision"] < 1
                        or type(source.get("revision")) is not int or source["revision"] != ref["revision"]):
                    raise ValueError(f"{page['id']}: source_ref must match an exact source revision")
            else:
                key = ref.split("#", 1)[0] if isinstance(ref, str) else ref.get("id") if isinstance(ref, dict) else None
                if sources.get(key, {}).get("binding") is not None:
                    raise ValueError(f"{page['id']}: bound source_ref requires id and revision")
                review = True
        if review:
            needs_review.append(page["id"])
    return needs_review


def _storyline_intent(storyline, theme_pack, bound_brief=None, *, template_root=DEFAULT_TEMPLATE):
    plan = plan_storyline(storyline, template_root=template_root)
    if not plan["valid"]:
        raise ValueError("invalid storyline: " + "; ".join(plan["storyline_audit"]["errors"]))

    brief = bound_brief
    if brief is None:
        raw_brief = storyline.get("brief") if isinstance(storyline.get("brief"), dict) else {}
        brief = copy.deepcopy(raw_brief)
        brief.setdefault("audience", str(storyline.get("audience") or raw_brief.get("audience") or "决策班子"))
        brief.setdefault("design_profile", profile_identity())
        if storyline.get("decision_goal") and not brief.get("decision_goal"):
            brief["decision_goal"] = str(storyline["decision_goal"])
        if isinstance(storyline.get("scene_brief"), dict) and not isinstance(brief.get("scene_brief"), dict):
            brief["scene_brief"] = copy.deepcopy(storyline["scene_brief"])
        if isinstance(storyline.get("exclusions"), list) and not brief.get("exclusions"):
            brief["exclusions"] = copy.deepcopy(storyline["exclusions"])
        if isinstance(storyline.get("preserved_terms"), list) and not brief.get("preserved_terms"):
            brief["preserved_terms"] = copy.deepcopy(storyline["preserved_terms"])
        if storyline.get("language") and not brief.get("language"):
            brief["language"] = str(storyline["language"])
        if storyline.get("custom_skin") is not None and brief.get("custom_skin") is None:
            brief["custom_skin"] = copy.deepcopy(storyline["custom_skin"])
        for arg_brief_key in ("report_type", "core_contradiction", "open_forks", "audience_objections",
                              "discourse_profile", "header_mode", "glossary"):
            if storyline.get(arg_brief_key) is not None and brief.get(arg_brief_key) is None:
                brief[arg_brief_key] = copy.deepcopy(storyline[arg_brief_key])
        if isinstance(storyline.get("facts"), dict) and storyline["facts"] and not brief.get("fact_binding_policy"):
            brief["fact_binding_policy"] = "strict"
        tp = theme_pack or storyline.get("theme_pack") or raw_brief.get("theme_pack")
        if tp:
            brief["theme_pack"] = str(tp)
        elif not brief.get("palette_id"):
            brief["palette_id"] = str(storyline.get("palette_id") or "classic")

    cover_pages: list[dict] = []
    main_pages: list[dict] = []
    backup_author_pages: list[dict] = []
    ending_pages: list[dict] = []

    is_en_deck = str(brief.get("language") or "").strip().lower().startswith("en")

    def _build_content_page(raw_page: dict, routed: dict, *, is_backup: bool) -> dict:
        pid = raw_page["id"]
        slug = _slug(pid, "slide")
        role = routed["role"]
        hdr: dict = {
            "id": f"{slug}-hdr",
            "block": "slide_header",
            "title": str(raw_page["title"]),
        }
        raw_kicker = str(raw_page.get("kicker") or "").strip()
        if is_backup:
            if not raw_kicker:
                hdr["kicker"] = "BACKUP · Appendix" if is_en_deck else "BACKUP · 备查材料"
            elif not raw_kicker.upper().startswith("BACKUP"):
                hdr["kicker"] = f"BACKUP · {raw_kicker}"
            else:
                hdr["kicker"] = raw_kicker
        elif raw_kicker:
            hdr["kicker"] = raw_kicker
        if raw_page.get("claim"):
            hdr["takeaway"] = str(raw_page["claim"])
        if raw_page.get("claim_highlight"):
            hdr["takeaway_highlight"] = str(raw_page["claim_highlight"])

        src_text = str(raw_page.get("source") or "").strip()
        if is_en_deck:
            if src_text and not src_text.lower().startswith(("source", "note", "来源", "注")):
                src_text = f"Source: {src_text}"
            elif not src_text:
                src_text = "Source: Replace with verified source citation and scope."
        else:
            if src_text and not src_text.startswith(("来源", "注")):
                src_text = f"来源：{src_text}"
            elif not src_text:
                src_text = "来源：请替换为真实材料出处与统计口径。"

        footer = {
            "id": f"{slug}-foot",
            "block": "source_footer",
            "text": src_text,
        }
        if "blocks" not in raw_page:
            footer["right_text"] = _EXAMPLE_NOTICE
        out_page = {
            "id": pid,
            "kind": "layout",
            "intent": "appendix" if is_backup else ROLE_INTENT_MAP.get(role, "analysis"),
            "section": "backup" if is_backup else "main",
            "job": str(raw_page.get("job") or raw_page.get("logic_relation") or raw_page.get("claim") or raw_page["title"]),
            "notes": str(raw_page["notes"]) if raw_page.get("notes") else _starter_notes(raw_page),
            "blocks": [hdr, copy.deepcopy(raw_page["blocks"][0]) if "blocks" in raw_page else routed["block"], footer],
        }
        if is_backup:
            out_page["page_role"] = "backup"
        for gaze_key in ("gaze_pattern", "deductive_hops"):
            if raw_page.get(gaze_key) is not None:
                out_page[gaze_key] = copy.deepcopy(raw_page[gaze_key])
        arg_page_meta = {
            k: copy.deepcopy(raw_page[k])
            for k in ("raises_question", "answers_from_page_id", "answers_objection_ids", "toulmin")
            if raw_page.get(k) is not None
        }
        if arg_page_meta:
            out_page.setdefault("metadata", {})["argument_graph"] = arg_page_meta
        if "blocks" in raw_page:
            for key in ("layout_version", "source_ref", "content_ref", "relation_ref", "metadata"):
                if key in raw_page:
                    out_page[key] = copy.deepcopy(raw_page[key])
        return out_page

    for raw_page, routed in zip(storyline["pages"], plan["_compiled_plans"]):
        pid = raw_page["id"]
        role = routed["role"]
        section = routed.get("section", _page_section(raw_page))
        if role == "cover":
            cover_pages.append({
                "id": pid,
                "kind": "layout",
                "intent": ROLE_INTENT_MAP[role],
                "page_role": "cover",
                "section": "main",
                "justify": "center",
                "job": str(raw_page.get("job") or "交代汇报主题、范围与当前时点"),
                "notes": _starter_notes(raw_page),
                "blocks": [routed["block"]],
            })
        elif role == "ending":
            if raw_page.get("brand_closing"):
                ending_pages.append({
                    "id": pid,
                    "kind": "layout",
                    "intent": "section",
                    "page_role": "closing",
                    "section": "main",
                    "justify": "end",
                    "padding": [50, 26, 50, 56],
                    "job": str(raw_page.get("job") or "企业母版品牌封底"),
                    "notes": _starter_notes(raw_page),
                    "blocks": [{
                        "id": f"{_slug(pid, 'closing')}-meta",
                        "block": "source_footer",
                        "text": str(raw_page.get("footer_text") or " ".join(
                            x for x in (raw_page.get("department"), raw_page.get("date")) if x
                        ) or str(raw_page.get("title") or "")),
                    }],
                })
            else:
                ending_pages.append({
                    "id": pid,
                    "kind": "layout",
                    "intent": ROLE_INTENT_MAP[role],
                    "page_role": "closing",
                    "section": "main",
                    "justify": "center",
                    "job": str(raw_page.get("job") or "简洁收束后续动作与时点"),
                    "notes": _starter_notes(raw_page),
                    "blocks": [routed["block"]],
                })
        elif section == "backup":
            backup_author_pages.append(_build_content_page(raw_page, routed, is_backup=True))
        else:
            main_pages.append(_build_content_page(raw_page, routed, is_backup=False))

    author_pages: list[dict] = [*cover_pages, *main_pages]
    if backup_author_pages:
        want_divider = (
            storyline.get("backup_divider") is True
            or (len(backup_author_pages) >= 2 and storyline.get("backup_divider") is not False)
        )
        if want_divider:
            backup_divider = {
                "id": "backup-divider",
                "kind": "layout",
                "intent": "section",
                "page_role": "divider",
                "section": "backup",
                "justify": "center",
                "job": "主片结束，转入 Backup 备查材料区（供问答核查与口径追溯）",
                "notes": "以下为备查材料，主汇报无需逐页展开，仅在问答或深挖口径细节时按需翻阅。",
                "blocks": [{
                    "id": "backup-divider-tpl",
                    "block": "template_design",
                    "design": "design.chapter/band",
                    "content": {
                        "chapter_number": "BACKUP",
                        "title": str(storyline.get("backup_title") or "备查材料 · 详略分流"),
                        "description": str(storyline.get("backup_subtitle") or "概念边界、背景铺垫与细项核查材料下沉至此，供问答与追溯使用"),
                    },
                }],
            }
            author_pages.append(backup_divider)
        author_pages.extend(backup_author_pages)
    author_pages.extend(ending_pages)

    author_sources = copy.deepcopy(storyline.get("sources") or storyline.get("source_ledger") or [])
    author = {
        "schema_version": "0.1",
        "project_id": str(storyline.get("project_id") or "new-report"),
        "revision": int(storyline.get("revision") or 1),
        "brief": brief,
        "sources": author_sources,
        "facts": copy.deepcopy(storyline.get("facts") or {}),
        "pages": author_pages,
    }
    if storyline.get("fact_registry") is not None:
        author["fact_registry"] = copy.deepcopy(storyline["fact_registry"])
    if storyline.get("fact_disposition") is not None:
        author["fact_disposition"] = copy.deepcopy(storyline["fact_disposition"])
    if bound_brief is not None:
        for key in ("project_id", "revision", "sources", "facts", "assets", "relations", "output_contract"):
            if key in storyline:
                author[key] = copy.deepcopy(storyline[key])

    return author, {k: v for k, v in plan.items() if k != "_compiled_plans"}


def compile_storyline_to_author(storyline: dict, *, theme_pack=None, template_root=DEFAULT_TEMPLATE,
                                tokens=None, asset_root=None, source_root=None, output_root=None,
                                prior=None) -> tuple[dict, dict]:
    """Compile one deck. Only a declared pair opts into whole-document measurement."""
    if has_storyline_layout(storyline):
        from presentation_auto_layout import (
            _ERRORS,
            _SCHEMA,
            AutoLayoutError,
            _failure,
            solve_auto_layout,
        )
        from presentation_sources import rebase_source_bindings

        try:
            brief = _bound_brief(storyline, theme_pack, tokens)
            author, report = _storyline_intent(storyline, theme_pack, brief, template_root=template_root)
            report["unverified_source_ref_pages"] = _review_supplied_refs(author)
            if source_root is not None and output_root is not None:
                rebase_source_bindings(author, Path(source_root), Path(output_root))
            if prior is not None:
                if not isinstance(prior, dict) or not isinstance(prior.get("auto_layout", {}), dict):
                    raise ValueError("--prior-report must contain a JSON object")
                prior = prior.get("auto_layout", prior)
            has_al_group = any(
                isinstance(b, dict) and str(b.get("block") or "").removeprefix("ui.") == "auto_layout"
                for pg in author.get("pages", [])
                for b in (pg.get("blocks") or [])
            )
            if has_al_group:
                author, report["auto_layout"] = solve_auto_layout(
                    author, template_root=template_root, tokens=tokens, asset_root=asset_root,
                    source_root=source_root, prior=prior,
                )
            else:
                report["auto_layout"] = {"schema": _SCHEMA, "valid": True, "pages": [], "measured": 0,
                                         "semantic_quality": "not_assessed",
                                         "skipped_reason": "single_block_declared_pages"}
        except AutoLayoutError:
            raise
        except _ERRORS as exc:
            failure = {"schema": _SCHEMA, "valid": False, "pages": [], "measured": 0,
                       "semantic_quality": "not_assessed"}
            _failure(failure, str(exc), "input")
            raise AutoLayoutError(str(exc), failure) from exc
        declared = {p["page_id"] for p in report["auto_layout"]["pages"]}
        for raw_p in storyline.get("pages", []):
            if isinstance(raw_p, dict) and "blocks" in raw_p and raw_p.get("id"):
                declared.add(raw_p["id"])
        report["supplied_pages"] = [p["id"] for p in author["pages"] if p["id"] in declared]
        for page in report["pages"]:
            if page["page_id"] in declared:
                page["visual_label"] = "主辅证据组合（草稿实测通过）"
    else:
        if prior is not None:
            raise ValueError("--prior-report requires --auto-layout or a storyline with a declared pair")
        author, report = _storyline_intent(storyline, theme_pack, template_root=template_root)
        report["supplied_pages"] = []

    try:
        use_shared_scripts()
        import fact_disposition as _fd
        report["fact_disposition_audit"] = _fd.audit_deck_fact_disposition(author)
    except (ImportError, OSError, TypeError, ValueError, KeyError, AttributeError, IndexError) as exc:
        if "auto_layout" in report:
            report["fact_disposition_warning"] = f"Fact disposition was not assessed: {exc}"
    report["next_steps"] = [
        "1. 核实每页的论点、出处和时点。",
        "2. 运行 `report_engine.py measure --input author.json` 校验 0 溢出、≥9pt、0 纯文本墙、0 强调蓝正文滥用与 0 悬空页脚",
        "3. 运行 `report_engine.py build --for-audience --render-pngs --input author.json --output built --pptx report.pptx` 生成成稿并逐页目检 PNG",
        "4. 派发干净上下文的独立 `report-audit` 审计并运行 `audit_checklist.py verify` 确认 gate_status=pass",
    ]
    if "auto_layout" in report:
        report["next_steps"][0] = "1. 仅通过草稿布局测量，仍需核实论点、出处和证据的关系。修改内容后从 storyline 重新求解。"
    if report["example_pages"]:
        report["next_steps"][0] += (
            f"用真实数据替换 example_pages 的图示样例，确认后再移除页脚右侧的“{_EXAMPLE_NOTICE}”。"
        )
    # Issue #5: Non-blocking copy_profile hint for explain teaching / worked-example / quiz storylines
    _abrief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
    _artype = str(_abrief.get("report_type") or storyline.get("report_type") or "").strip().lower()
    _acprof = str(_abrief.get("copy_profile") or _abrief.get("reading_mode") or "").strip().lower()
    if _artype == "explain" and _acprof in {"", "executive_speech", "executive", "speech", "default"}:
        import json as _json
        _sl_blob = _json.dumps(storyline, ensure_ascii=False)
        if re.search(
            r"(?:教学|培训|课程|第[一二三四五六七八九十0-9]+课|例题|演练|测验|随堂|自测|术语释义|首次出现.{0,6}(?:解释|释义)|"
            r"teaching|training|curriculum|worked\s+example|quiz|lesson\s+\d+)",
            _sl_blob,
            re.IGNORECASE,
        ):
            report.setdefault("warnings", []).append({
                "code": "explain_teaching_copy_profile_hint",
                "suggested_copy_profile": "advisory_readahead",
                "message": "检测到 explain 概念教学/例题/测验或术语首现释义场景：建议在 brief.copy_profile 中复用 'advisory_readahead'（主片 ≤380 字 / Backup ≤440 字），避免 200 字上限导致电报式压缩。",
            })
    return author, report
