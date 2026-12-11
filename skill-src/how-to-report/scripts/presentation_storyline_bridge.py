"""Executable Storyline-to-PPT (`storyline.json` -> `page.blocks` `author.json`) Bridge.

Closes the chronic execution gap between organizing reporting ideas (`汇报思路 / 汇报方案.md`)
and generating visually intuitive, native-editable `page.blocks` decks:
1. Audits narrative & argumentative structure BEFORE generating slides (missing claims,
   duplicate titles, missing debate/counter-argument, missing decision ask or source grounding).
2. Runs whole-deck anti-monotony visual routing across all pages in sequence (respecting
   explicit `visual_hint` / `split:left+right` combos or auto-routing via `route_visual`).
3. Compiles a `measure`-ready and `build --for-audience`-ready `page.blocks` `author.json`
   with anchored `slide_header` + routed visual block/split + bottom-pinned `source_footer`
   + written oral-delivery starter `notes` (zero layout meta-commentary).
"""
from __future__ import annotations

import copy
from pathlib import Path
import re
import sys

from presentation_chart_assets import describe_chart_asset
from presentation_library import profile_identity
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_styles import recommend_visual_skin
from presentation_visual_router import route_visual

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


def _validate_storyline_shape(storyline: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(storyline, dict):
        return ["storyline must be a JSON object"]
    pages = storyline.get("pages")
    if not isinstance(pages, list) or not pages:
        return ["storyline.pages must be a nonempty array"]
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
    return errors


def audit_storyline(storyline: dict) -> dict:
    """Audit thinking, argumentative completeness, and grounding BEFORE building any slide."""
    errors = _validate_storyline_shape(storyline)
    warnings: list[dict] = []
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings}

    pages = storyline["pages"]
    deck_kind = str(storyline.get("deck_kind") or "decision").strip().lower()
    if not str(storyline.get("decision_goal") or "").strip():
        warnings.append({
            "code": "missing_decision_goal",
            "page_id": "_deck",
            "message": "storyline 缺少 decision_goal（本场希望听众形成什么判断或拍什么板），易导致全稿沦为工作流水账。",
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

        if section == "main" and role not in {"decision", "debate", "summary"}:
            expository_blob = f"{title} {page.get('kicker') or ''} {logic}"
            if any(sig in expository_blob for sig in EXPOSITORY_SIGNALS):
                warnings.append({
                    "code": "expository_page_in_main_consider_backup",
                    "page_id": pid,
                    "message": "该页偏概念解释/主体定义/背景说明文，非主汇报拍板必经页；建议标 section='backup' 下沉至末尾 Backup 备查组，保持主片高信息密度。",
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
        if not logic and not vhint:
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
    if deck_kind in {"decision", "proposal", "review"} and len(content_pages) >= 3 and not has_counter:
        warnings.append({
            "code": "missing_counter_argument_or_debate",
            "page_id": "_deck",
            "message": "全稿未设 role='debate' 页或 counter_argument（最强反方质疑与边界），易陷入“只摆论据的说明文病”。",
        })

    if len(main_content_pages) >= 7 and not backup_pages:
        warnings.append({
            "code": "main_deck_too_long_consider_backup",
            "page_id": "_deck",
            "message": f"主片正文已达 {len(main_content_pages)} 页且未分出 Backup 备查组；请复核详略，将概念定义、背景铺垫与细项明细标 section='backup' 移至末尾。",
        })

    return {
        "valid": True,
        "errors": [],
        "warnings": warnings,
        "content_page_count": len(content_pages),
        "main_page_count": len(main_content_pages),
        "backup_page_count": len(backup_pages),
        "has_decision_page": "decision" in roles,
        "has_counter_argument": has_counter,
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
    ex = copy.deepcopy(entry.get("example") or {"id": block_id, "block": clean})
    ex = _reid_block(ex, block_id)
    return ex, clean, entry.get("label", clean)


def _compact_for_split(blk: dict) -> dict:
    """Keep split-column starter skeletons crisp enough to pass 1-line label & 9pt checks in 35-65% columns."""
    out = copy.deepcopy(blk)
    kind = out.get("block")
    if kind == "fork_paths":
        if isinstance(out.get("source"), dict):
            out["source"]["label"] = "现状基线"
            out["source"]["detail"] = ["关键卡点待解"]
        if isinstance(out.get("cause"), dict):
            out["cause"]["title"] = "核心症结"
            out["cause"]["note"] = "延误成本放大"
        if isinstance(out.get("paths"), list):
            for idx, p in enumerate(out["paths"]):
                if isinstance(p, dict):
                    p["title"] = f"A｜维持现状" if idx == 0 else f"B｜推荐方案"
                    p["points"] = ["请填动作要点 1", "请填动作要点 2"]
                    p["outcome"] = "风险扩大" if idx == 0 else "达标可控"
    elif kind == "composition_bar":
        if isinstance(out.get("parts"), list):
            for p in out["parts"]:
                if isinstance(p, dict) and len(str(p.get("label") or "")) > 6:
                    p["label"] = str(p["label"])[:6]
    return out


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
    left_blk = _compact_for_split(left_blk)
    right_blk = _compact_for_split(right_blk)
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
        # Note: in design.cover/split, visual hero (36pt) is `subtitle` while `title` is the 18pt top eyebrow above the rule.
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
                    "title": eyebrow,
                    "topic": str(page.get("topic") or "核心判断与推进方案"),
                    "subtitle": hero_title,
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
                "actions": [
                    {
                        "action": str(a.get("action") or ""),
                        "owner": str(a.get("owner") or ""),
                        "date": str(a.get("date") or ""),
                    }
                    for a in actions[:4]
                    if isinstance(a, dict)
                ],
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

    # 2. Explicit single block / chart (with optional secondary_hint / secondary_logic split)
    if vhint:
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

    return {
        "page_id": page["id"],
        "role": role,
        "selection_mode": mode,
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


def plan_storyline(storyline: dict) -> dict:
    """Audit a storyline and run whole-deck anti-monotony visual routing without mutating disk."""
    audit = audit_storyline(storyline)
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
            prim = entry["visual_keys"][0]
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
    """Generate clean written oral-delivery starter notes (zero layout/widget meta-commentary)."""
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


def compile_storyline_to_author(storyline: dict, *, theme_pack: str | None = None) -> tuple[dict, dict]:
    """Compile `storyline.json` into a valid `page.blocks` `author.json` + bridge report."""
    plan = plan_storyline(storyline)
    if not plan["valid"]:
        raise ValueError("invalid storyline: " + "; ".join(plan["storyline_audit"]["errors"]))

    brief: dict = {
        "audience": str(storyline.get("audience") or "决策班子"),
        "design_profile": profile_identity(),
    }
    if storyline.get("decision_goal"):
        brief["decision_goal"] = str(storyline["decision_goal"])
    if isinstance(storyline.get("scene_brief"), dict):
        brief["scene_brief"] = copy.deepcopy(storyline["scene_brief"])
    tp = theme_pack or storyline.get("theme_pack")
    if tp:
        brief["theme_pack"] = str(tp)
    else:
        brief["palette_id"] = str(storyline.get("palette_id") or "classic")

    cover_pages: list[dict] = []
    main_pages: list[dict] = []
    backup_author_pages: list[dict] = []
    ending_pages: list[dict] = []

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
                hdr["kicker"] = "BACKUP · 备查材料"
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
        if src_text and not src_text.startswith(("来源", "注")):
            src_text = f"来源：{src_text}"
        elif not src_text:
            src_text = "来源：请替换为真实材料出处与统计口径。"

        footer = {
            "id": f"{slug}-foot",
            "block": "source_footer",
            "text": src_text,
        }
        out_page = {
            "id": pid,
            "kind": "layout",
            "intent": "appendix" if is_backup else ROLE_INTENT_MAP.get(role, "analysis"),
            "section": "backup" if is_backup else "main",
            "job": str(raw_page.get("job") or raw_page.get("logic_relation") or raw_page.get("claim") or raw_page["title"]),
            "notes": str(raw_page["notes"]) if raw_page.get("notes") else _starter_notes(raw_page),
            "blocks": [hdr, routed["block"], footer],
        }
        if is_backup:
            out_page["page_role"] = "backup"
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

    author = {
        "schema_version": "0.1",
        "project_id": str(storyline.get("project_id") or "new-report"),
        "revision": int(storyline.get("revision") or 1),
        "brief": brief,
        "sources": copy.deepcopy(storyline.get("sources") or []),
        "facts": copy.deepcopy(storyline.get("facts") or {}),
        "pages": author_pages,
    }
    if storyline.get("fact_registry") is not None:
        author["fact_registry"] = copy.deepcopy(storyline["fact_registry"])
    if storyline.get("fact_disposition") is not None:
        author["fact_disposition"] = copy.deepcopy(storyline["fact_disposition"])

    report = {k: v for k, v in plan.items() if k != "_compiled_plans"}
    try:
        _here = Path(__file__).resolve()
        for _cand in (_here.parent, _here.parents[2] / "shared" / "scripts"):
            if (_cand / "fact_disposition.py").is_file() and str(_cand) not in sys.path:
                sys.path.insert(0, str(_cand))
        import fact_disposition as _fd
        report["fact_disposition_audit"] = _fd.audit_deck_fact_disposition(author)
    except Exception:
        pass
    report["next_steps"] = [
        "1. 用真实业务事实、数字、日期、权责与口径替换每个主图示骨架中的示例字段（保留 slide_header + 主图示 + source_footer 结构）",
        "2. 运行 `report_engine.py measure --input author.json` 校验 0 溢出、≥9pt、0 纯文本墙、0 强调蓝正文滥用与 0 悬空页脚",
        "3. 运行 `report_engine.py build --for-audience --render-pngs --input author.json --output built --pptx report.pptx` 生成成稿并逐页目检 PNG",
        "4. 派发干净上下文的独立 `report-audit` 审计并运行 `audit_checklist.py verify` 确认 gate_status=pass",
    ]
    return author, report
