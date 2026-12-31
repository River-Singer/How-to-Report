"""Review visible slide copy: length budget and written-register (voice) lint.

Source estimates are advisory. Audience publication requires the final measured
copy limit, as specified by references/report-standard.md.

- copy budget: non-whitespace characters an audience actually reads on a slide (titles,
  labels, table cells, block text and canvas_svg <text>), excluding source footers, speaker
  notes and author-only fields.
- voice lint: first-person pronouns, addressing the audience, colloquial fillers, empty
  slogans and coaching narration, on slide copy and on speaker notes.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys
from typing import Any
from xml.etree import ElementTree

_here = Path(__file__).resolve().parent
_shared = _here.parents[1] / "shared" / "scripts"
if (_here.parents[1].name == "skill-src" and not (_here / "pptx_copy_rules.py").is_file()
        and not (_here.parent / "bundle-manifest.json").is_file()
        and _shared.is_dir() and str(_shared) not in sys.path):
    sys.path.insert(0, str(_shared))

from pptx_copy_rules import (
    CJK_RE as _CJK_RE, SOURCE_LINE_RE as _SOURCE_LINE_RE, COPY_PROFILES, LIMIT, RECOMMENDED_MAX,
    EN_LIMIT_WORDS, EN_RECOMMENDED_MAX_WORDS, classify_copy, count as _count,
    count_words as _count_words, detect_language_profile as _detect_language_profile, form_only_body,
    resolve_copy_profile as _resolve_copy_profile,
    split_narrative_and_chrome as _split_narrative_and_chrome, verbatim_reason,
)
from pptx_facts import inspect_pptx_facts, invalid_author_binding
from presentation_audience_svg import count_rendered_svg_chars as count_rendered_svg_chars

_VALID_VERBATIM_CATEGORIES = frozenset({"official_form", "approval_sheet", "legal_clause"})

SKIP_KEYS = frozenset({
    "id", "block", "type", "kind", "intent", "job", "notes", "svg_path", "svg", "alt",
    "accent", "accent_color", "highlight", "highlights", "highlight_color", "highlight_phrase", "note_highlight", "fallback", "layout_version",
    "source_ref", "content_ref", "relation_ref", "ref", "role", "sizing", "align", "justify",
    "align_self", "justify_self", "surface", "fill", "stroke", "connector_style", "paint_order",
    "metadata", "icon", "variant", "style", "tone", "preset", "chart_asset", "asset", "asset_id",
    "format", "column_alignments", "design_brief", "message_contract", "audience_handoff",
    "status", "date", "kicker_color", "rule_color", "card_fill",
    "focus_role", "orientation", "canvas_width", "direction", "focus_quadrant",
    "start", "end", "baseline_end", "status_date", "from", "to", "milestone", "series",
    "start_col", "span", "current_period", "col", "badge",
    "takeaway_highlight", "takeaway_highlight_color", "takeaway_rail", "takeaway_rail_color",
    "takeaway_color", "subtitle_color", "title_color",
    "side", "from_step", "to_step", "aspect_ratio", "legend_position", "label_content",
    "number_format", "decimals", "highlight_tone", "show_values", "show_totals", "show_gridlines",
    "op", "agg", "periods", "series", "show_equation", "bins", "symbol_unit", "bandwidth",
    "icon_key", "auto_icons", "sparkline", "progress", "target_mark", "caption",
    "priority", "category", "tier", "section",
    "route", "bidirectional", "header_tone", "dashed", "score", "weight",
    "column", "left_ratio", "boxed", "muted", "bold", "col_weights", "note_tone", "verbatim_artifact",
    "merge_approvers", "code", "start_stage", "end_stage", "baseline", "layout",
    "comparison_group_id", "series_consistency", "requires_2d_role_lookup", "scenario", "favorable_direction",
    "table_style", "card_style", "flow_style", "chart_style", "style_variant", "design",
    "highlight_categories", "lane", "polarity", "loop_type", "deck_skin_lock",
    "preserved_terms", "confidentiality_level", "discourse_profile", "header_mode", "force_takeaway", "glossary",
    "borderless", "border_color", "body_color", "label_size", "numbered",
    "fit", "render_mode", "clip_rx", "ratio", "scrim_side", "scrim_tone",
    "scrim_opacity", "scrim_ratio", "art_position", "art_height", "layout_mode",
    "anchor", "opacity", "columns", "headline_size", "axis_min", "axis_max", "relation", "quality_gates",
})
PAGE_SKIP_KEYS = frozenset({"id", "kind", "intent", "job", "notes", "padding", "gap", "justify",
                            "design_brief", "background", "page_role", "section", "verbatim_artifact",
                            "comparison_group_id", "series_consistency", "requires_2d_role_lookup",
                            "gaze_pattern", "deductive_hops"})
FOOTER_BLOCKS = frozenset({"source_footer"})

VISUAL_TOPOLOGY_BLOCKS = frozenset({
    "status_track", "fork_paths", "interval_timeline", "composition_bar",
    "process_flow", "swimlane_flow", "step_sequence", "sequence_diagram", "fishbone_cause",
    "gantt_roadmap", "workstream_roadmap", "chevron_flow", "porter_value_chain",
    "house_pillars", "architecture_frame", "business_capability_map", "entity_topology", "org_chart", "mind_map",
    "tree_diagram", "decision_tree", "pyramid_tiers", "onion_layers", "cycle_loop",
    "quadrant_matrix", "value_matrix", "dimension_compare", "relationship_matrix", "form_template",
    "triage_flow", "state_transition", "small_multiples", "funnel_flow", "venn_overlap", "bridge_gap",
    "as_is_to_be", "decision_ask", "ft_chart", "custom_svg",
    "budget_bridge", "hub_spoke", "input_platform_output", "template_design",
    "annotated_figure",
    # v0.37.0 visual archetypes (18 new native editable diagram blocks)
    "raci_matrix", "swot_grid", "risk_heatmap", "maturity_ladder", "okr_cascade",
    "service_blueprint", "vsm_flow", "kanban_board", "option_cards", "pros_cons_balance",
    "organic_split_focus", "milestone_wave", "issue_tree", "bpmn_gateway_flow",
    "causal_loop", "executive_dashboard", "governance_escalation", "data_lineage_flow",
    # v0.37.3 editorial SVG illustration composition blocks + v0.41 native card_grid + v0.50 Phase D gaze primitives
    "editorial_split", "annotated_illustration", "hero_backdrop", "spot_card_grid", "card_grid",
    "kappa_flow_track", "radial_focus_map", "convergent_funnel_arc", "spatial_zone_canvas", "digital_tree",
    # v1.1 native playbook & operational manual blocks
    "chat_dialogue", "folder_anatomy", "two_phase_loop",
    # v1.6 executive diagram archetypes
    "anchor_feature_grid", "equation_synthesis", "bipolar_watershed",
})
VERBATIM_ARTIFACT_BLOCKS = frozenset({"form_template"})
NON_CONTENT_INTENTS = frozenset({"cover", "toc", "chapter", "section", "ending", "closing", "divider", "demo"})
TABLE_ONLY_BLOCKS = frozenset({"evidence_table", "decision_matrix", "risk_mitigation_rows", "stage_table_with_rules"})
HIGHLIGHT_TONES = frozenset({"focus", "recommend", "risk", "accent"})
LEGACY_VISUAL_COMPONENTS = frozenset({"topology", "partition", "comparison", "evidence-map", "progress-ring"})
ACCENT_TEXT_COLORS = frozenset({"secondary", "accent2", "#0077c8", "danger", "accent5", "#cb333b", "positive", "negative"})
BODY_TEXT_ROLES = frozenset({"", "body", "compactBody"})
TOP_CRUSHED_MAX_Y = 440.0
INTRA_CARD_VOID_MIN_W = 260.0
INTRA_CARD_VOID_MIN_H = 160.0
INTRA_CARD_MIN_INK_W = 0.55
INTRA_CARD_MAX_SIDE_VOID = 0.36
INTRA_CARD_SEVERE_INK_W = 0.42
FOOTER_LEAK_CATEGORIES = frozenset({"coaching_narration", "draft_placeholder", "internal_ref_leak"})
HARD_VOICE_LEAK_CATEGORIES = frozenset({"coaching_narration", "draft_placeholder", "internal_ref_leak", "machine_disclaimer"})

# (category, pattern, advice). Patterns run on visible slide copy and on speaker notes.
VOICE_RULES = (
    ("first_person", re.compile(r"(?<![自])我们|(?<![自])我(?![国司部厂局院所行])|本人|笔者"),
     "隐性第一人称：删去“我/我们”，让事项或责任方作主语"),
    ("addresses_audience", re.compile(r"请您|您|各位领导|各位|咱们|大家好"),
     "不对听众说话：把请求写成“需确定事项/建议/下一步”"),
    ("colloquial", re.compile(r"掰开|拍胸脯|说白了|搞定|搞失真|整明白|咋|啥|口子|虚火|行不行|好不好|[吧呢啊嘛哈](?=[，。！？,.!?\s]|$)"),
     "用平实书面语替换口头俗语与语气词"),
    ("empty_slogan", re.compile(r"赋能|闭环|抓手|底座|态势良好|总体向好|持续夯实|有序推进|显著提升|有效支撑|走深走实|展望未来|综上所述|具有重要意义|提质增效|凝心聚力"),
     "空壳套话：还原成具体对象、动作、卡点和结果（若为原资料正式专有名词，可在 brief.preserved_terms 显式登记豁免）"),
    ("coaching_narration", re.compile(r"建议汇报人|此处(?:建议|需要)?强调|讲法提示|本页要|汇报时可以|\bui\.[a-z_]+\b|\b(?:open_fork|steelman|focus_role|canvas_svg)\b|纵轴为纯组织|横轴为纯阶段"),
     "作者旁白、内部方法词或组件 ID（如 ui.xxx / open_fork / 纵轴为纯组织）不得进入听众页面或页脚"),
    ("draft_placeholder", re.compile(r"请据实补充|请替换为真实|待补充完整|\bTODO[:：\s]|TBD_PLACEHOLDER"),
     "脚手架草稿占位句未替换：不得残留进正式听众页面或演讲备注"),
    ("internal_ref_leak", re.compile(r"[（(]\s*ref\s*\d+(?:\s*[-–—,，]\s*ref\s*\d+)*\s*[）)]|\bref\d+\s*[-–—]\s*ref\d+\b", re.IGNORECASE),
     "内部引用编号（如 (ref1-ref5)）不得泄露到听众页面或页脚；请写成真实文档或部门出处"),
    ("machine_disclaimer", re.compile(r"未随本次材料提供|暂未随本次材料提供|源材料未披露，暂不展开|待外部数据核验"),
     "机械式免责提示不得直接上屏；请改写为自然平实的事实口径边界"),
)

# English-only register lint (preserves idiomatic English active executive voice such as "We recommend..."
# while blocking internal scaffolding leaks, placeholders, and hollow buzzword fillers).
EN_VOICE_RULES = (
    ("empty_slogan", re.compile(r"\b(?:synergiz(?:e|ing)|holistic ecosystem|moving forward seamlessly|leverage synergies|in conclusion,\s*as we can see)\b", re.IGNORECASE),
     "Replace hollow buzzwords with concrete actors, actions, constraints, and quantified outcomes"),
    ("coaching_narration", re.compile(r"\bui\.[a-z_]+\b|\b(?:open_fork|steelman|focus_role|canvas_svg)\b|presenter should emphasize|speaker note hint", re.IGNORECASE),
     "Internal scaffolding tokens or authoring narration must not appear on audience-facing slides or footers"),
    ("draft_placeholder", re.compile(r"\bTODO[:：\s]|TBD_PLACEHOLDER|\[insert real data\]|replace with actual", re.IGNORECASE),
     "Unresolved draft placeholder text must be replaced before delivery"),
    ("internal_ref_leak", re.compile(r"\(\s*ref\s*\d+(?:\s*[-–—,]\s*ref\s*\d+)*\s*\)|\bref\d+\s*[-–—]\s*ref\d+\b", re.IGNORECASE),
     "Remove internal reference tokens like (ref1-ref5) from audience-facing slides"),
)


def _svg_markup(element: dict, base: Path | None) -> str | None:
    if isinstance(element.get("svg"), str):
        return element["svg"]
    rel = element.get("svg_path")
    if isinstance(rel, str) and base is not None:
        path = base / rel
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return None


def _svg_texts(element: dict, base: Path | None) -> list[str]:
    markup = _svg_markup(element, base)
    if not markup:
        return []
    try:
        root = ElementTree.fromstring(markup)
    except ElementTree.ParseError:
        return []
    return ["".join(node.itertext()) for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "text"]


def _collect_strings(node, out: list[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in SKIP_KEYS:
                continue
            if isinstance(value, str):
                out.append(value)
            else:
                _collect_strings(value, out)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, str):
                out.append(item)
            else:
                _collect_strings(item, out)


def _walk(node, base: Path | None, acc: dict, *, in_table: bool = False, in_quoted_ui: bool = False) -> None:
    if isinstance(node, dict):
        if node.get("block") in FOOTER_BLOCKS:
            # Footer copy is excluded from visible_chars budget, but still checked for internal jargon / placeholder leaks.
            _collect_strings(node, acc.setdefault("footer", []))
            return
        bname = str(node.get("block") or "").strip().removeprefix("ui.")
        next_table = in_table or (bname in TABLE_ONLY_BLOCKS) or (node.get("type") == "table")
        next_quoted = in_quoted_ui or (bname == "chat_dialogue") or (node.get("quoted_ui_speech") is True)
        is_chart_blk = (bname in {"ft_chart", "budget_bridge", "composition_bar", "small_multiples"}) or (node.get("type") == "chart")
        # Unified SVG visible-text extraction across BOTH low-level `type='canvas_svg'` AND author blocks
        # (`block='ui.custom_svg'`, `editorial_split`, `annotated_illustration`, `hero_backdrop`, `spot_card_grid`)
        if node.get("type") == "canvas_svg":
            svg_t = _svg_texts(node, base)
            acc["svg"].extend(svg_t)
            if next_quoted:
                acc.setdefault("quoted_ui", []).extend(svg_t)
            else:
                acc.setdefault("narrator_svg", []).extend(svg_t)
            acc.setdefault("tagged", []).extend((t, next_table) for t in svg_t)
            return
        if "svg" in node or "svg_path" in node:
            svg_t = _svg_texts(node, base)
            acc["svg"].extend(svg_t)
            if next_quoted:
                acc.setdefault("quoted_ui", []).extend(svg_t)
            else:
                acc.setdefault("narrator_svg", []).extend(svg_t)
            acc.setdefault("tagged", []).extend((t, next_table) for t in svg_t)
        for key, value in node.items():
            if key in SKIP_KEYS:
                continue
            child_data = next_table or (is_chart_blk and key in {"data", "steps", "nodes", "links", "categories", "series", "unit", "period", "stage_labels", "segments"})
            # Title/heading and mapping_panel of a chat_dialogue window are narrator chrome; turns are quoted UI speech.
            child_quoted = next_quoted and not (bname == "chat_dialogue" and key in {"title", "heading", "window_badge", "mapping_panel"})
            if isinstance(value, str):
                acc["text"].append(value)
                if child_quoted:
                    acc.setdefault("quoted_ui", []).append(value)
                else:
                    acc.setdefault("narrator_text", []).append(value)
                acc.setdefault("tagged", []).append((value, child_data))
            else:
                _walk(value, base, acc, in_table=child_data, in_quoted_ui=child_quoted)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, str):
                acc["text"].append(item)
                if in_quoted_ui:
                    acc.setdefault("quoted_ui", []).append(item)
                else:
                    acc.setdefault("narrator_text", []).append(item)
                acc.setdefault("tagged", []).append((item, in_table))
            else:
                _walk(item, base, acc, in_table=in_table, in_quoted_ui=in_quoted_ui)


def _mask_preserved(text: str, preserved_terms: list[str]) -> str:
    masked = text
    for term in preserved_terms:
        if term and term in masked:
            masked = masked.replace(term, " " * len(term))
    return masked


def voice_flags(
    texts,
    *,
    preserved_terms: list[str] | None = None,
    categories: frozenset[str] | set[str] | None = None,
    language: str = "zh",
) -> list[dict]:
    found = {}
    cleaned_terms = sorted({str(t).strip() for t in (preserved_terms or []) if str(t).strip()}, key=len, reverse=True)
    for text in texts:
        if not isinstance(text, str) or not text:
            continue
        # Mixed-language per-segment check: even on predominantly EN slides, any segment containing CJK
        # characters MUST still be audited against Chinese VOICE_RULES (prevents hiding "请您/我建议" behind EN text).
        active_rules = list(EN_VOICE_RULES if language == "en" else VOICE_RULES)
        if language == "en" and _CJK_RE.search(text):
            active_rules.extend(VOICE_RULES)
        for category, pattern, advice in active_rules:
            if categories is not None and category not in categories:
                continue
            target = _mask_preserved(text, cleaned_terms) if (category == "empty_slogan" and cleaned_terms) else text
            for match in pattern.finditer(target):
                key = (category, match.group(0))
                entry = found.setdefault(key, {"category": category, "term": match.group(0),
                                               "count": 0, "advice": advice, "example": text[:60]})
                entry["count"] += 1
    return list(found.values())


def _merge_voice_flags(primary: list[dict], extra: list[dict]) -> list[dict]:
    if not extra:
        return primary
    merged = {(f["category"], f["term"]): dict(f) for f in primary}
    for f in extra:
        key = (f["category"], f["term"])
        if key in merged:
            merged[key]["count"] += f["count"]
        else:
            merged[key] = dict(f)
    return list(merged.values())


def inspect_svg_ink_balance(svg_markup: str) -> dict | None:
    """Lightweight static SVG horizontal ink balance check for standalone unit/inline inspection."""
    if not isinstance(svg_markup, str) or "<svg" not in svg_markup:
        return None
    try:
        root = ElementTree.fromstring(svg_markup)
    except ElementTree.ParseError:
        return None
    vb = root.get("viewBox")
    if not vb:
        return None
    parts = [float(p) for p in re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", vb)]
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
        return None
    vx, vy, vw, vh = parts
    min_x, max_x = float("inf"), float("-inf")

    def _rec_x(x1: float, x2: float) -> None:
        nonlocal min_x, max_x
        lo, hi = (x1, x2) if x1 <= x2 else (x2, x1)
        min_x = min(min_x, lo)
        max_x = max(max_x, hi)

    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "rect":
            try:
                rx = float(el.get("x") or 0.0)
                rw = float(el.get("width") or 0.0)
                rh = float(el.get("height") or 0.0)
            except ValueError:
                continue
            if rw <= 0 or rh <= 0:
                continue
            if rw >= vw * 0.90 and rh >= vh * 0.90:
                continue
            _rec_x(rx, rx + rw)
        elif tag in {"circle", "ellipse"}:
            try:
                cx = float(el.get("cx") or 0.0)
                r = float(el.get("r") or el.get("rx") or 0.0)
            except ValueError:
                continue
            if r > 0:
                _rec_x(cx - r, cx + r)
        elif tag == "line":
            try:
                x1, y1 = float(el.get("x1") or 0.0), float(el.get("y1") or 0.0)
                x2, y2 = float(el.get("x2") or 0.0), float(el.get("y2") or 0.0)
            except ValueError:
                continue
            if abs(y2 - y1) <= 2.5 and abs(x2 - x1) >= vw * 0.85:
                continue
            _rec_x(x1, x2)
        elif tag == "text":
            txt = "".join(el.itertext()).strip()
            if not txt:
                continue
            try:
                tx = float(el.get("x") or 0.0)
                fs = float(re.sub(r"[^0-9.]+", "", el.get("font-size") or "14") or 14.0)
            except ValueError:
                continue
            est_w = sum(fs * (1.02 if ord(ch) > 127 else 0.56) for ch in txt)
            anc = (el.get("text-anchor") or "start").strip()
            if anc == "middle":
                _rec_x(tx - est_w / 2.0, tx + est_w / 2.0)
            elif anc == "end":
                _rec_x(tx - est_w, tx)
            else:
                _rec_x(tx, tx + est_w)
    if max_x <= min_x:
        return None
    cx1 = max(vx, min(vx + vw, min_x))
    cx2 = max(vx, min(vx + vw, max_x))
    ink_w_ratio = round(max(0.0, cx2 - cx1) / vw, 3)
    max_side_void = round(max(cx1 - vx, (vx + vw) - cx2) / vw, 3)
    return {
        "viewBox": [vx, vy, vw, vh],
        "ink_width_ratio": ink_w_ratio,
        "max_side_void_ratio": max_side_void,
        "has_horizontal_void": (
            vw >= INTRA_CARD_VOID_MIN_W and vh >= INTRA_CARD_VOID_MIN_H
            and ((ink_w_ratio < INTRA_CARD_MIN_INK_W and max_side_void >= INTRA_CARD_MAX_SIDE_VOID)
                 or ink_w_ratio < INTRA_CARD_SEVERE_INK_W)
        ),
    }


def _is_visual_node(node) -> str | None:
    if not isinstance(node, dict):
        return None
    b = node.get("block")
    if isinstance(b, str):
        clean = b.removeprefix("ui.")
        if clean == "ft_chart" and isinstance(node.get("asset"), str):
            return f"ui.ft_chart:{node['asset']}"
        if clean == "template_design" and isinstance(node.get("design"), str):
            return f"ui.template_design:{node['design']}"
        if clean in VISUAL_TOPOLOGY_BLOCKS:
            return f"ui.{clean}"
    el = node.get("element")
    if isinstance(el, dict):
        if el.get("type") in {"canvas_svg", "chart"}:
            return el.get("asset") or el.get("type")
        if el.get("type") == "component" and el.get("component") in LEGACY_VISUAL_COMPONENTS:
            return f"component.{el['component']}"
    if node.get("type") in {"canvas_svg", "chart"}:
        return node.get("asset") or node.get("type")
    if node.get("type") == "component" and node.get("component") in LEGACY_VISUAL_COMPONENTS:
        return f"component.{node['component']}"
    return None


def _is_content_page(page: dict) -> bool:
    page_role = str(page.get("page_role") or "").strip().lower()
    if page_role in {"cover", "closing", "divider"}:
        return False
    intent = str(page.get("intent") or "").strip().lower()
    if intent in NON_CONTENT_INTENTS:
        return False
    if not intent:
        pid = re.sub(r"^(?:p?\d+[_-]*)", "", str(page.get("id") or "").strip().lower())
        if pid in NON_CONTENT_INTENTS:
            return False
    return True


def _page_section_label(page: dict) -> str:
    sec = str(page.get("section") or "").strip().lower()
    if sec in {"backup", "appendix"}:
        return "backup"
    if sec == "main":
        return "main"
    if str(page.get("page_role") or "").strip().lower() in {"backup", "divider"}:
        return "backup"
    if str(page.get("intent") or "").strip().lower() == "appendix":
        return "backup"
    return "main"


def _raw_text_str(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_raw_text_str(v) for v in value)
    if isinstance(value, dict):
        if isinstance(value.get("text"), str):
            return value["text"]
        if isinstance(value.get("parts"), list):
            return _raw_text_str(value["parts"])
    return ""


def _audit_body_color_abuse(page: dict) -> tuple[int, int]:
    """Return (accent_body_chars, total_body_chars) for both raw layout text leaves and page.blocks."""
    accent_chars = 0
    total_chars = 0
    _BLOCK_BODY_KEYS = frozenset({
        "text", "detail", "summary", "body", "description", "takeaway",
        "bullets", "lines", "conclusion", "rationale",
    })
    _BLOCK_COLOR_KEYS = ("color", "text_color", "body_color", "takeaway_color")

    def _count_rich_value(val, inherited_clr: str = ""):
        nonlocal accent_chars, total_chars
        if isinstance(val, str):
            cnt = _count(val)
            total_chars += cnt
            if inherited_clr in ACCENT_TEXT_COLORS:
                accent_chars += cnt
        elif isinstance(val, list):
            for it in val:
                if isinstance(it, dict) and "text" in it and not any(k in it for k in ("block", "items", "cards", "rows")):
                    cnt = _count(_raw_text_str(it.get("text", "")))
                    total_chars += cnt
                    rclr = str(it.get("color") or inherited_clr).strip().lower()
                    if rclr in ACCENT_TEXT_COLORS:
                        accent_chars += cnt
                else:
                    _count_rich_value(it, inherited_clr)
        elif isinstance(val, dict):
            if isinstance(val.get("runs"), list):
                _count_rich_value(val["runs"], str(val.get("color") or inherited_clr).strip().lower())
            elif isinstance(val.get("parts"), list):
                _count_rich_value(val["parts"], str(val.get("color") or inherited_clr).strip().lower())
            elif isinstance(val.get("text"), str):
                cnt = _count(val["text"])
                total_chars += cnt
                rclr = str(val.get("color") or inherited_clr).strip().lower()
                if rclr in ACCENT_TEXT_COLORS:
                    accent_chars += cnt

    def _walk_blocks(cur, inherited_clr: str = ""):
        if isinstance(cur, dict):
            blk = str(cur.get("block") or "").removeprefix("ui.").strip().lower()
            if blk in FOOTER_BLOCKS:
                return
            node_clr = inherited_clr
            for ck in _BLOCK_COLOR_KEYS:
                if isinstance(cur.get(ck), str) and cur[ck].strip():
                    # takeaway_color only applies to takeaway, not the whole slide_header
                    if ck == "takeaway_color":
                        continue
                    node_clr = cur[ck].strip().lower()
                    break
            for k, v in cur.items():
                if k == "takeaway":
                    tk_clr = str(cur.get("takeaway_color") or node_clr).strip().lower()
                    _count_rich_value(v, tk_clr)
                elif k in _BLOCK_BODY_KEYS:
                    _count_rich_value(v, node_clr)
                elif isinstance(v, (dict, list)) and k not in SKIP_KEYS:
                    _walk_blocks(v, node_clr)
        elif isinstance(cur, list):
            for it in cur:
                _walk_blocks(it, inherited_clr)

    def _walk_el(cur):
        nonlocal accent_chars, total_chars
        if isinstance(cur, dict):
            if "block" in cur:
                _walk_blocks(cur)
                return
            el = cur.get("element") if cur.get("type") == "leaf" else None
            if isinstance(el, dict) and el.get("type") == "text":
                role = str(el.get("role") or "")
                if role in BODY_TEXT_ROLES:
                    style = el.get("style") if isinstance(el.get("style"), dict) else {}
                    base_clr = str(style.get("color") or "").strip().lower()
                    runs = el.get("runs")
                    if isinstance(runs, list):
                        for run in runs:
                            if not isinstance(run, dict):
                                continue
                            cnt = _count(_raw_text_str(run.get("text", "")))
                            total_chars += cnt
                            rclr = str(run.get("color") or base_clr).strip().lower()
                            if rclr in ACCENT_TEXT_COLORS:
                                accent_chars += cnt
                    else:
                        cnt = _count(_raw_text_str(el.get("text", "")))
                        total_chars += cnt
                        if base_clr in ACCENT_TEXT_COLORS:
                            accent_chars += cnt
                return
            for val in cur.values():
                if isinstance(val, (dict, list)):
                    _walk_el(val)
        elif isinstance(cur, list):
            for it in cur:
                _walk_el(it)

    if isinstance(page.get("layout"), dict):
        _walk_el(page["layout"])
    if isinstance(page.get("blocks"), list):
        _walk_blocks(page["blocks"])
    return accent_chars, total_chars


def _has_structured_layout_source(page: dict) -> bool:
    if "blocks" in page:
        return True
    if any(k in page for k in ("wireframe_source", "grid_source", "template_design_source", "recipe_source", "template")):
        return True
    layout = page.get("layout")
    if not isinstance(layout, dict):
        return True
    stack = [layout]
    while stack:
        cur = stack.pop()
        if not isinstance(cur, dict):
            continue
        if cur.get("type") in {"ui_block", "split", "stack"} or ("block" in cur and cur.get("type") not in {"column", "row", "grid", "overlay", "leaf"}):
            return True
        el = cur.get("element")
        if isinstance(el, dict) and el.get("type") in {"canvas_svg", "chart", "image"}:
            return True
        if isinstance(el, dict) and el.get("type") == "component" and el.get("component") == "table":
            return True
        stack.extend(cur.get("children") or [])
    return False


def measure_body_geometry(page, layout, *, observations=None, occupancy=None, canvas_svgs=None, canvas=None):
    """Separate the last non-footer slot from the last page slot, both in layout pixels.

    A pinned source is evidence about page alignment, never about use of the
    space above it. Slot extents do not estimate ink or prove a page can merge.
    """
    layout = layout or {}
    width, height = canvas or (layout.get("bounds") or [0, 0, 1280, 720])[2:]
    nodes = [n for n in layout.get("nodes") or [] if isinstance(n, dict)]
    footer_ids = set()
    pending = [page]
    while pending:
        block = pending.pop()
        if not isinstance(block, dict):
            continue
        if str(block.get("block")).removeprefix("ui.") in FOOTER_BLOCKS and block.get("id"):
            footer_ids.add(block["id"])
        for key in ("blocks", "items", "children"):
            if isinstance(block.get(key), list):
                pending.extend(block[key])
        if isinstance(block.get("layout"), dict):
            pending.append(block["layout"])
    parents = {}
    for node in nodes:
        nid = node.get("node_id") or node.get("id")
        if nid:
            parents[nid] = node.get("parent_id")
            if (node.get("metadata") or {}).get("ui_block_id") in FOOTER_BLOCKS:
                footer_ids.add(nid)

    def is_footer(nid):
        seen = set()
        while nid and nid not in seen:
            if nid in footer_ids:
                return True
            seen.add(nid)
            nid = parents.get(nid)
        return False

    frames = []
    if nodes:
        for node in nodes:
            if node.get("type") == "leaf":
                frames.append((node.get("node_id") or node.get("id"), node.get("frame")))
    else:
        # Older build receipts and recipe-based scenes lack layout leaf nodes.
        for item in (observations or {}).get("text_regions") or []:
            if isinstance(item, dict) and _SOURCE_LINE_RE.match(str(item.get("text", ""))):
                footer_ids.add(item.get("id"))
        for items, rect_key in (((observations or {}).get("text_regions"), "rectangle"),
                                ((occupancy or {}).get("allocation_regions"), "rectangle"),
                                (canvas_svgs, "slot_frame")):
            for item in items or []:
                if isinstance(item, dict):
                    frames.append((item.get("node_id") or item.get("id"), item.get(rect_key)))
        footer_ids.update(f"{bid}--{suffix}" for bid in tuple(footer_ids) for suffix in ("text", "right"))
    body_end = page_end = 0.0
    footer_top = None
    for nid, frame in frames:
        if not isinstance(frame, (list, tuple)) or len(frame) != 4:
            continue
        _, y, w, h = map(float, frame)
        if w <= 0 or h <= 0 or (w >= width * 1200 / 1280 and h >= height * 680 / 720):
            continue
        page_end = max(page_end, y + h)
        if is_footer(nid):
            footer_top = y if footer_top is None else min(footer_top, y)
        else:
            body_end = max(body_end, y + h)
    threshold = height * TOP_CRUSHED_MAX_Y / 720
    return {
        "source": "layout_leaf_frames" if nodes else "scene_regions",
        "max_bottom_y_px": round(body_end, 3) if body_end else None,
        "page_max_bottom_y_px": round(page_end, 3) if page_end else None,
        "footer_top_y_px": round(footer_top, 3) if footer_top is not None else None,
        "gap_before_footer_px": round(footer_top - body_end, 3) if body_end and footer_top is not None else None,
        "canvas_height_px": height, "threshold_y_px": round(threshold, 3),
        "underfilled": _is_content_page(page) and 0 < body_end < threshold,
        "page_top_crushed": _is_content_page(page) and 0 < page_end < threshold,
    }


def inspect_layout_geometry(layout_pages: list[dict], *, author_pages: dict[str, dict] | None = None) -> dict:
    """Detect top-crushed / floating-footer pages, intra-card horizontal voids, and pill-to-text vertical crowding."""
    by_page: dict[str, dict] = {}
    crushed_pages: list[str] = []
    body_underfill_pages: list[str] = []
    void_pages: list[str] = []
    crowding_pages: list[str] = []
    author_map = author_pages or {}
    for entry in layout_pages or []:
        if not isinstance(entry, dict):
            continue
        pid = str(entry.get("page_id") or entry.get("id") or "")
        if not pid:
            continue
        raw_page = author_map.get(pid, {"id": pid, "intent": entry.get("intent")})
        is_content = _is_content_page(raw_page)
        geometry = entry.get("body_geometry") or measure_body_geometry(
            raw_page, entry.get("layout"), observations=entry.get("observations"),
            occupancy=entry.get("occupancy"), canvas_svgs=entry.get("canvas_svgs"),
        )
        if geometry["underfilled"]:
            body_underfill_pages.append(pid)
        flags: list[dict] = []
        if geometry["page_top_crushed"]:
            max_y = geometry["page_max_bottom_y_px"]
            height = geometry["canvas_height_px"]
            blank_pct = round((height - max_y) / height * 100.0, 1)
            flags.append({
                "category": "floating_footer_or_top_crushed",
                "max_bottom_y_px": round(max_y, 1),
                "bottom_blank_pct": blank_pct,
                "summary": f"整页内容止于 y={round(max_y)}px/{round(height)}px，底部 {blank_pct}% 未分配内容",
                "advice": "改用 page.blocks（slide_header + 主图示积木 + source_footer 自动贴底），或在裸 layout 根节点设 justify='space-between' 避免上挤下空",
            })
            crushed_pages.append(pid)
        if is_content:
            page_has_void = False
            page_has_crowding = False
            for csvg in entry.get("canvas_svgs") or []:
                if not isinstance(csvg, dict):
                    continue
                nid = str(csvg.get("node_id") or "canvas_svg")
                crowd_warns = [
                    w for w in (csvg.get("text_box_warnings") or [])
                    if isinstance(w, dict) and w.get("code") == "canvas_svg_pill_text_crowding"
                ]
                if crowd_warns:
                    min_gap = min(float(w.get("gap_px", 0.0)) for w in crowd_warns)
                    sample = str(crowd_warns[0].get("text_excerpt") or "")
                    flags.append({
                        "category": "pill_text_vertical_crowding",
                        "node_id": nid,
                        "count": len(crowd_warns),
                        "min_gap_px": round(min_gap, 2),
                        "summary": f"容器 {nid} 内存在 {len(crowd_warns)} 处胶囊/徽标底边与下方正文垂直净距不足（最小 {min_gap:.1f}px < 5px，示例「{sample}」）",
                        "advice": "增大胶囊底边到下方正文字顶垂直净距至 ≥8px（或将状态胶囊移至列头/改为行内并排）",
                    })
                    page_has_crowding = True
                widow_warns = [
                    w for w in (csvg.get("text_warnings") or [])
                    if isinstance(w, dict) and w.get("code") == "canvas_svg_trailing_widow"
                ]
                if widow_warns:
                    w_sample = str(widow_warns[0].get("text_excerpt") or "")
                    flags.append({
                        "category": "trailing_widow_char",
                        "node_id": nid,
                        "count": len(widow_warns),
                        "summary": f"容器 {nid} 内存在 {len(widow_warns)} 处窄栏末行孤字折行（示例「{w_sample}」）",
                        "advice": "略微精简该句 1–3 字或微调栏宽，避免末行仅剩单个孤字或孤立百分比",
                    })
                    page_has_crowding = True
                sf = csvg.get("slot_frame")
                ink_w = csvg.get("ink_width_ratio")
                side_v = csvg.get("max_side_void_ratio")
                if not (isinstance(sf, list) and len(sf) == 4 and isinstance(ink_w, (int, float)) and isinstance(side_v, (int, float))):
                    continue
                fw, fh = float(sf[2]), float(sf[3])
                if fw < INTRA_CARD_VOID_MIN_W or fh < INTRA_CARD_VOID_MIN_H:
                    continue
                if (ink_w < INTRA_CARD_MIN_INK_W and side_v >= INTRA_CARD_MAX_SIDE_VOID) or ink_w < INTRA_CARD_SEVERE_INK_W:
                    flags.append({
                        "category": "intra_card_horizontal_void",
                        "node_id": nid,
                        "ink_width_ratio": round(float(ink_w), 3),
                        "max_side_void_ratio": round(float(side_v), 3),
                        "summary": f"容器 {nid} 内图示横向仅占 {round(float(ink_w) * 100)}%（单侧留白 {round(float(side_v) * 100)}%），存在大片卡内死空",
                        "advice": "横向居中并撑满容器卡片、补足右侧指标说明列，或改换更匹配该长宽比的水平条图/拓扑（如 ui.ft_chart: chart.ordered-bar）",
                    })
                    page_has_void = True
            if page_has_void:
                void_pages.append(pid)
            if page_has_crowding:
                crowding_pages.append(pid)
        by_page[pid] = {
            "max_bottom_y_px": geometry["max_bottom_y_px"],
            "page_max_bottom_y_px": geometry["page_max_bottom_y_px"],
            "body_geometry": geometry,
            "rendered_svg_chars": entry.get("rendered_svg_chars"),
            "audience_observations": entry.get("audience_observations"),
            "layout_flags": flags,
        }
    return {
        "by_page": by_page,
        "layout_crushed_pages": crushed_pages,
        "body_underfill_pages": body_underfill_pages,
        "void_flagged_pages": void_pages,
        "crowding_flagged_pages": crowding_pages,
    }


_COMPOUND_DIM_LABEL_RE = re.compile(
    r"(?:(?:边界|时效|期限|条件|前提|范围|阈值).{0,2}(?:审批|权限|责任|归口|对接))"
    r"|(?:(?:审批|权限|责任).{0,2}(?:边界|时效|条件|范围))"
    r"|(?:(?:条件|触发).{0,2}(?:处置|方案|动作))"
    r"|(?:(?:validity|boundary|trigger|condition)\s*[/&+]\s*(?:approv|owner|action))"
    r"|(?:(?:approv|owner)\s*[/&+]\s*(?:validity|boundary|trigger|condition))",
    re.IGNORECASE,
)
_ENTITY_PREFIX_RE = re.compile(r"^(?:[A-Za-z0-9]{1,2}[\.\)、:：\s-]+|[①②③④⑤⑥⑦⑧⑨⑩]\s*)")


def _norm_compare_token(text: str) -> str:
    s = _ENTITY_PREFIX_RE.sub("", str(text or "").strip())
    return re.sub(r"[\s·•\-_/()（）【】\[\]：:，,。.;；]+", "", s).lower()


def _audit_matrix_orthogonality(page: dict) -> list[dict]:
    """Check 2D matrices (dimension_compare / decision_matrix) for compound multi-axis rows or header-echoing triage misuse."""
    flags: list[dict] = []

    def _walk_m(node):
        if isinstance(node, list):
            for it in node:
                _walk_m(it)
            return
        if not isinstance(node, dict):
            return
        b = str(node.get("block", "")).removeprefix("ui.")
        bid = str(node.get("id") or b or "matrix")
        if b == "dimension_compare":
            entities = node.get("entities") or []
            dims = node.get("dimensions") or []
            ent_norms = [
                _norm_compare_token(e.get("name") if isinstance(e, dict) else str(e))
                for e in entities
            ]
            for r_idx, dim in enumerate(dims):
                if not isinstance(dim, dict):
                    continue
                row_lbl = str(dim.get("label") or "").strip()
                cells = dim.get("cells") or []
                cell_texts = [
                    str((c.get("text") if isinstance(c, dict) else c) or "").strip()
                    for c in cells
                ]
                non_empty = [t for t in cell_texts if t]
                pipe_hits = [t for t in non_empty if ("|" in t or "｜" in t)]
                compound_lbl = bool(_COMPOUND_DIM_LABEL_RE.search(row_lbl))
                if compound_lbl or (len(non_empty) >= 2 and len(pipe_hits) >= 2 and len(pipe_hits) * 2 >= len(non_empty)):
                    flags.append({
                        "category": "matrix_compound_dimension",
                        "node_id": bid,
                        "row_label": row_lbl,
                        "summary": f"对比矩阵 {bid} 第 {r_idx + 1} 行「{row_lbl}」疑似拼凑多轴复合假维度（含 {len(pipe_hits)}/{len(non_empty)} 格以「｜」强拼无关概念或行标混轴），破坏行列正交",
                        "advice": "每行必须保持单一纯粹维度（禁把时效/前提/对接人/审批方用｜塞进同一行）；若表达「触发情形→处置→审批」条件分流，请改用 ui.triage_flow",
                    })
                # Check if row cells largely echo the column entity names (signal that triage rules were forced into dimension_compare)
                if len(ent_norms) >= 2 and len(cell_texts) >= 2:
                    echo_hits = 0
                    comparable = 0
                    for en, ct in zip(ent_norms, cell_texts):
                        cn = _norm_compare_token(ct)
                        if not en or not cn:
                            continue
                        comparable += 1
                        short_len = min(len(en), len(cn))
                        if short_len >= 3 and (en in cn or cn in en):
                            echo_hits += 1
                        elif len(en) >= 3 and len(cn) >= 3:
                            overlap = sum(1 for ch in set(en) if ch in cn)
                            if overlap / max(1, min(len(set(en)), len(set(cn)))) >= 0.75:
                                echo_hits += 1
                    if comparable >= 2 and echo_hits >= 2 and echo_hits * 2 >= comparable:
                        flags.append({
                            "category": "matrix_row_echoes_header",
                            "node_id": bid,
                            "row_label": row_lbl,
                            "summary": f"对比矩阵 {bid} 第 {r_idx + 1} 行「{row_lbl}」有 {echo_hits}/{comparable} 格直接复述列标题，说明强行将「条件→处置→审批」分流规则套入了横评矩阵",
                            "advice": "严禁靠删行或拼凑复合行掩盖冗余；请改用条件分级分流图 ui.triage_flow（触发情形 → 处置方案与边界 → 审批收口）",
                        })
        for val in node.values():
            if isinstance(val, (dict, list)):
                _walk_m(val)

    _walk_m(page.get("blocks") or page.get("layout"))
    return flags


def _inspect_structured_table_page(page: dict) -> tuple[bool, bool, dict[str, Any]]:
    """Classify structured data/evidence tables vs prose-stuffed tables.

    Tables are first-class carriers for exact evidence, financial allocation, and multi-column
    lookup (`kpi_strip + evidence_table` is NOT a text wall). Only tables stuffed with long prose
    paragraphs (`mean_cell_chars > 38` and low numeric density) remain flagged.
    """
    has_kpi = False
    tables_meta: list[dict[str, Any]] = []
    num_re = re.compile(r"\d")

    def _walk_t(node):
        nonlocal has_kpi
        if isinstance(node, dict):
            b = str(node.get("block") or "").strip().removeprefix("ui.")
            if b == "kpi_strip":
                has_kpi = True
            elif b in TABLE_ONLY_BLOCKS:
                cols = node.get("columns") or []
                rows = node.get("rows") or []
                if isinstance(rows, list) and len(rows) >= 2:
                    cell_lens: list[int] = []
                    num_cells = 0
                    for r in rows:
                        cells = r if isinstance(r, list) else (r.get("cells") if isinstance(r, dict) else [])
                        if not isinstance(cells, list):
                            continue
                        for c in cells:
                            txt = str(c.get("text") if isinstance(c, dict) else c).strip()
                            if not txt:
                                continue
                            cell_lens.append(len(txt))
                            if num_re.search(txt):
                                num_cells += 1
                    col_n = len(cols) if isinstance(cols, list) and cols else (len(rows[0]) if isinstance(rows[0], list) else 0)
                    if col_n >= 2 and cell_lens:
                        mean_len = sum(cell_lens) / len(cell_lens)
                        num_ratio = num_cells / len(cell_lens)
                        tables_meta.append({
                            "block": f"ui.{b}",
                            "cols": col_n,
                            "rows": len(rows),
                            "mean_cell_chars": round(mean_len, 1),
                            "numeric_cell_ratio": round(num_ratio, 3),
                        })
            for v in node.values():
                if isinstance(v, (dict, list)):
                    _walk_t(v)
        elif isinstance(node, list):
            for it in node:
                _walk_t(it)

    _walk_t(page.get("blocks") or page.get("layout"))
    if not tables_meta:
        return False, False, {}
    # Any table with long prose paragraphs (>38 chars avg per cell and <15% numeric cells) is prose-stuffed
    prose_stuffed = all(t["mean_cell_chars"] > 38.0 and t["numeric_cell_ratio"] < 0.15 for t in tables_meta)
    structured_ok = any(
        (t["mean_cell_chars"] <= 34.0) or (t["numeric_cell_ratio"] >= 0.20) or (has_kpi and t["mean_cell_chars"] <= 42.0)
        for t in tables_meta
    ) and not prose_stuffed
    return structured_ok, prose_stuffed, {"has_kpi": has_kpi, "tables": tables_meta}


def _count_visual_anchors(node) -> tuple[int, int, list[str]]:
    """Return (icon_count, micro_visual_count, table_blocks) across a page tree."""
    icons, micros = 0, 0
    tables: list[str] = []

    def _walk_anchors(cur):
        nonlocal icons, micros
        if isinstance(cur, dict):
            b = str(cur.get("block", "")).removeprefix("ui.")
            if b in TABLE_ONLY_BLOCKS:
                tables.append(f"ui.{b}")
            if isinstance(cur.get("icon"), str) and cur["icon"].strip():
                icons += 1
            if isinstance(cur.get("icon_key"), str) and cur["icon_key"].strip():
                icons += 1
            if isinstance(cur.get("svg"), str):
                icons += len(re.findall(r"<icon\b", cur["svg"]))
            if isinstance(cur.get("sparkline"), list) and len(cur["sparkline"]) >= 3:
                micros += 1
            if isinstance(cur.get("progress"), (int, float)) and not isinstance(cur.get("progress"), bool):
                micros += 1
            # Recognize first-class image_card / image_gallery blocks AND raw image leaves
            # so image-rich advisory/case slides are never falsely penalized as pure text walls.
            if b == "image_card" and (cur.get("path") or cur.get("image_path") or cur.get("src")):
                micros += 1
            elif b == "image_gallery":
                gal_items = cur.get("items") if isinstance(cur.get("items"), list) else cur.get("images")
                if isinstance(gal_items, list) and gal_items:
                    micros += len(gal_items)
            elif b == "paired_evidence_card":
                pec_items = cur.get("items")
                if isinstance(pec_items, list) and pec_items:
                    micros += len(pec_items)
            elif b == "structured_list_card":
                slc_items = cur.get("items")
                if isinstance(slc_items, list) and slc_items:
                    micros += 1
            if cur.get("type") == "leaf":
                el = cur.get("element")
                if isinstance(el, dict) and el.get("type") == "image" and isinstance(el.get("path"), str) and el["path"].strip():
                    h_val = cur.get("height")
                    if h_val is None or (isinstance(h_val, (int, float)) and float(h_val) >= 48.0):
                        micros += 1
            for val in cur.values():
                if isinstance(val, (dict, list)):
                    _walk_anchors(val)
        elif isinstance(cur, list):
            for it in cur:
                _walk_anchors(it)

    _walk_anchors(node)
    return icons, micros, tables


def _count_highlighted_in_block(block: dict) -> tuple[int, int]:
    """Return (highlighted_count, total_items) for parameterized diagrams to detect over-highlighting."""
    clean = str(block.get("block", "")).removeprefix("ui.")
    if clean in {"tree_diagram", "decision_tree"}:
        tot, hi = 0, 0
        stack = [block.get("root")]
        while stack:
            cur = stack.pop()
            if not isinstance(cur, dict):
                continue
            tot += 1
            if cur.get("tone") in HIGHLIGHT_TONES:
                hi += 1
            for ch in cur.get("children") or []:
                stack.append(ch)
            for br in ("yes", "no"):
                if isinstance(cur.get(br), dict):
                    stack.append(cur[br])
        return hi, tot
    if clean == "workstream_roadmap":
        all_items = [it for ws in (block.get("workstreams") or []) if isinstance(ws, dict) for it in (ws.get("items") or []) if isinstance(it, dict)]
        hi = sum(1 for it in all_items if it.get("tone") in HIGHLIGHT_TONES)
        return hi, len(all_items)
    list_key = {
        "status_track": "items", "fork_paths": "paths", "interval_timeline": "events",
        "composition_bar": "parts", "process_flow": "nodes", "swimlane_flow": "nodes",
        "gantt_roadmap": "tasks", "house_pillars": "pillars", "architecture_frame": "layers",
        "cycle_loop": "stages", "quadrant_matrix": "items",
        "chevron_flow": "stages", "funnel_flow": "stages", "venn_overlap": "sets",
    }.get(clean)
    if not list_key:
        return 0, 0
    items = block.get(list_key)
    if not isinstance(items, list) or not items:
        return 0, 0
    hi = 0
    for it in items:
        if not isinstance(it, dict):
            continue
        if (it.get("tone") in HIGHLIGHT_TONES or it.get("highlight") is True
                or it.get("emphasis") is True or it.get("status") == "risk"):
            hi += 1
    return hi, len(items)


def page_focus_review(page: dict) -> dict:
    """Inspect a page for Whole-vs-Part / principal-contradiction visual balance (advisory)."""
    visuals: list[str] = []
    flags: list[dict] = []

    def _contains_visual(node) -> bool:
        if _is_visual_node(node):
            return True
        if isinstance(node, dict) and (node.get("block") in {"stack", "split"} or node.get("type") in {"stack", "split"}):
            return any(_contains_visual(ch) for ch in (node.get("items") or []))
        return False

    def _scan(node):
        if isinstance(node, dict):
            if node.get("block") == "split" or node.get("type") == "split":
                items = node.get("items") or []
                ratios = node.get("ratios") or [1] * len(items)
                vis_children = [it for it in items if _contains_visual(it)]
                if len(vis_children) >= 2 and len(ratios) == len(items):
                    has_role = any(isinstance(it, dict) and it.get("focus_role") in {"focal", "context"} for it in items)
                    min_r, max_r = min(ratios), max(ratios)
                    if not has_role and min_r > 0 and (max_r / min_r) < 1.35:
                        flags.append({
                            "category": "equal_weight_split",
                            "summary": f"split({node.get('id', '?')}) 双拓扑比例接近均分 ({ratios}) 且未标注主辅角色",
                            "advice": "按整体与局部/主要矛盾拉开面积比（如 1.85:1）并标注 focus_role='focal'/'context'",
                        })
                for it in items:
                    _scan(it)
                return
            if node.get("block") == "stack" or node.get("type") == "stack":
                for it in (node.get("items") or []):
                    _scan(it)
                return
            v = _is_visual_node(node)
            if v:
                if v == "ui.custom_svg" and str(node.get("role") or "").strip().lower() == "layout_band":
                    return
                visuals.append(v)
                if v == "ui.decision_ask" and str(node.get("variant") or "tiered").strip().lower() == "table":
                    decs = node.get("decisions") or []
                    if isinstance(decs, list) and len(decs) >= 2:
                        flags.append({
                            "category": "flat_table_for_tiered_decision",
                            "summary": "decision_ask 在多事项拍板/资源请示场景下使用了平权表格 variant='table'",
                            "advice": "决策与资源请示具有明确重要性分级，请改用默认分级卡片布局（variant='tiered'：P0 首要拍板主焦点卡 → P1 配套授权次卡 → 底部轻量协调条）",
                        })
                hi, tot = _count_highlighted_in_block(node)
                if tot >= 4 and hi >= 3 and (hi / tot) > 0.5:
                    flags.append({
                        "category": "over_highlighted_nodes",
                        "summary": f"{v} 中 {hi}/{tot} 个节点标为重点色（超过半数）",
                        "advice": "重点过多等于没有重点：仅保留 1–2 处决定性节点标蓝/红，其余退居黑灰白",
                    })
                return
            for key in ("blocks", "children", "items"):
                if isinstance(node.get(key), list):
                    for ch in node[key]:
                        _scan(ch)
            if isinstance(node.get("layout"), dict):
                _scan(node["layout"])
        elif isinstance(node, list):
            for ch in node:
                _scan(ch)

    _scan(page)
    if len(visuals) >= 3:
        flags.append({
            "category": "too_many_topologies",
            "summary": f"单页堆叠 {len(visuals)} 个视觉拓扑/图表 ({', '.join(visuals)})",
            "advice": "一页最多 1 个主拓扑 + 1 个轻量辅拓扑，多余拓扑请拆页",
        })
    return {"visual_blocks": visuals, "visual_count": len(visuals), "focus_flags": flags}


def _audit_cover_hierarchy_and_spot_svg(page: dict) -> list[dict]:
    """Detect counter-intuitive design.cover/split title/subtitle inversion and embedded <text> in spot_card_grid SVGs."""
    flags: list[dict] = []
    sub_prefixes = ("重点：", "重点:", "副题：", "副题:", "副标题：", "摘要：", "要点：", "目录：", "Focus:", "Subtitle:")
    title_signals = ("汇报", "报告", "方案", "复盘", "总结", "计划", "综述", "分析", "评估", "Report", "Review", "Plan")

    def _walk_nodes(node):
        if isinstance(node, dict):
            blk = str(node.get("block") or "").removeprefix("ui.")
            if blk == "template_design" and node.get("design") == "design.cover/split":
                content = node.get("content") if isinstance(node.get("content"), dict) else {}
                if "hero_title" not in content and "eyebrow" not in content:
                    t = str(content.get("title") or "").strip()
                    s = str(content.get("subtitle") or "").strip()
                    s_has_prefix = any(s.startswith(px) for px in sub_prefixes)
                    s_bullet_cnt = s.count("·") + s.count("•") + s.count("、") + s.count("；")
                    t_looks_like_hero = any(sig in t for sig in title_signals)
                    s_looks_like_hero = any(sig in s for sig in title_signals)
                    if s and t and (
                        s_has_prefix
                        or (s_bullet_cnt >= 2 and len(s) >= 20 and len(s) > len(t) + 4 and t_looks_like_hero and not s_looks_like_hero)
                    ):
                        flags.append({
                            "category": "cover_hierarchy_inverted",
                            "title_field": t,
                            "subtitle_field": s,
                            "summary": f"design.cover/split 封面主副标题疑似倒挂：大主标题槽(subtitle)填了较长要点/副说明 '{s[:28]}'，而眉标槽(title)填了主标题 '{t}'",
                            "advice": "design.cover/split 中 subtitle 是大主标题、title 是横线上方眉标、topic 是副主题；请互换 title/subtitle，或直接改用更直观的 hero_title + eyebrow + topic 字段",
                        })
            elif blk == "spot_card_grid":
                cards = node.get("cards") if isinstance(node.get("cards"), list) else []
                text_card_idxs = []
                for idx, c in enumerate(cards):
                    if isinstance(c, dict) and isinstance(c.get("svg"), str) and re.search(r"<(?:text|tspan)\b", c["svg"], re.I):
                        text_card_idxs.append(idx)
                if text_card_idxs:
                    flags.append({
                        "category": "spot_svg_embedded_text",
                        "cards": text_card_idxs,
                        "summary": f"spot_card_grid 第 {text_card_idxs} 张卡片的内联微插画 SVG 中内嵌了 <text>，小框缩放易与图形重叠或在无中文字体环境中乱码",
                        "advice": "把所有文字移到卡片原生 badge / metric / title / detail 字段，SVG 仅保留纯几何图形；若仅为常规 3–4 列文字要点请改用 ui.card_grid / ui.option_cards + 内置 icon",
                    })
            for k in ("blocks", "items", "children"):
                if isinstance(node.get(k), list):
                    for ch in node[k]:
                        _walk_nodes(ch)
            if isinstance(node.get("layout"), dict):
                _walk_nodes(node["layout"])
        elif isinstance(node, list):
            for ch in node:
                _walk_nodes(ch)

    _walk_nodes(page)
    return flags


_TELEGRAPHIC_HEADLINE_RE = re.compile(
    r"(?:合预判|落默认(?![档项区])|默认覆(?![盖])|人均耗(?![费])|单人增|(?<![单每])月耗\s*\d|(?<![不未已可])覆\s*\d+(?:\.\d+)?%)"
)
_LABEL_ONLY_METRIC_TITLE_RE = re.compile(
    r"^(?:人均|单人|月均|年度|核心|总体)?[\u4e00-\u9fff]{2,6}\s*[≈~+\-−]?\d[\d,\.]*\s*(?:万|亿|千|元|点|人|%|席)?(?:[（(][^）)]{1,14}[）)])?$"
)
_ARROW_TABLE_CELL_RE = re.compile(r"\d[^\n]{0,18}(?:→|->)\s*[^\n]{0,18}\d")
_NUMERIC_TABLE_CELL_RE = re.compile(
    r"^[+\-−≈~]?\s*\d[\d,\.]*(?:\s*(?:%|万|亿|千|元|点|人|席|个|天|月|年|k|K|M|B))?(?:\s*(?:→|->)\s*[+\-−≈~]?\s*\d[\d,\.]*(?:\s*(?:%|万|亿|千|元|点|人|席|个|天|月|年|k|K|M|B))?)?$"
)
_PURE_ZH_POLICY_CELL_RE = re.compile(r"^[\u4e00-\u9fff]{2,10}$")


def _audit_headline_quality(page: dict) -> list[dict]:
    """Detect telegraphic shorthand or dashboard-label-only headlines on content slides."""
    if not _is_content_page(page):
        return []
    header = None
    stack = list(page.get("blocks") or [])
    while stack:
        blk = stack.pop(0)
        if not isinstance(blk, dict):
            continue
        if str(blk.get("block") or "").strip().removeprefix("ui.") == "slide_header":
            header = blk
            break
        for ck in ("items", "children"):
            if isinstance(blk.get(ck), list):
                stack.extend(blk[ck])
    if not header:
        return []
    title = str(header.get("title") or "").strip()
    takeaway = str(header.get("takeaway") or header.get("subtitle") or "").strip()
    flags: list[dict] = []
    combined = f"{title} {takeaway}".strip()
    m_tel = _TELEGRAPHIC_HEADLINE_RE.search(combined)
    if m_tel:
        flags.append({
            "category": "telegraphic_headline",
            "term": m_tel.group(0),
            "summary": f"页眉出现电报式缩略残句「{m_tel.group(0)}」（疑为凑 200 字砍残标题），损害听众扫读可读性",
            "advice": "遵循标题优先权：恢复完整自然的主谓判断句（先删正文与卡片重复报数，严禁砍残页眉标题）",
        })
    if title and _LABEL_ONLY_METRIC_TITLE_RE.match(title) and (not takeaway or len(takeaway) < 12 or not re.search(r"[，。；]|已|降|升|超|稳|撑|占|需|因|致|仅|为", takeaway)):
        flags.append({
            "category": "label_only_headline",
            "term": title,
            "summary": f"主标题「{title}」呈看板指标标签形态且副标题缺乏完整业务判断，不像汇报人面向听众陈述结论",
            "advice": "以汇报人立场提炼本页核心业务判断（回答“所以呢”），避免主标题沦为下方 KPI 卡片的机械复读",
        })
    return flags


def _audit_table_anti_patterns(page: dict) -> list[dict]:
    """Detect multi-column A→B arrow-crammed tables and policy-text mixed into numeric columns."""
    if not _is_content_page(page):
        return []
    flags: list[dict] = []
    stack = list(page.get("blocks") or [])
    while stack:
        blk = stack.pop(0)
        if not isinstance(blk, dict):
            continue
        bname = str(blk.get("block") or "").strip().removeprefix("ui.")
        if bname == "evidence_table":
            rows = blk.get("rows") or []
            cols = blk.get("columns") or []
            bid = str(blk.get("id") or "evidence_table")
            if isinstance(rows, list) and len(rows) >= 2 and isinstance(cols, list):
                arrow_cols: set[int] = set()
                arrow_cells = 0
                for r in rows:
                    if not isinstance(r, list):
                        continue
                    for ci, cell in enumerate(r):
                        if _ARROW_TABLE_CELL_RE.search(str(cell or "").strip()):
                            arrow_cells += 1
                            arrow_cols.add(ci)
                if len(arrow_cols) >= 2 and arrow_cells >= 4:
                    flags.append({
                        "category": "arrow_crammed_table",
                        "block_id": bid,
                        "arrow_cells": arrow_cells,
                        "arrow_columns": len(arrow_cols),
                        "summary": f"表格 {bid} 在 {len(arrow_cols)} 列共 {arrow_cells} 个单元格中硬塞 A→B 箭拼字符串，抹平多维变化幅度并迫使听众心算",
                        "advice": "将多周期/多变量剧烈变化拆为明确的「本年 / 明年 / 变动（幅度）」列，或用多步分解桥/对照图直觉编码，勿把两期变化压成箭头串",
                    })
                for ci in range(1, len(cols)):
                    col_vals = [str(r[ci] or "").strip() for r in rows if isinstance(r, list) and ci < len(r)]
                    num_n = sum(1 for v in col_vals if _NUMERIC_TABLE_CELL_RE.match(v))
                    txt_hits = [v for v in col_vals if _PURE_ZH_POLICY_CELL_RE.match(v)]
                    if num_n >= 2 and txt_hits:
                        flags.append({
                            "category": "table_numeric_col_text_mix",
                            "block_id": bid,
                            "column": str(cols[ci]),
                            "text_value": txt_hits[0],
                            "summary": f"表格 {bid} 数值列「{cols[ci]}」混入非数值政策词「{txt_hits[0]}」，违反列同质正交规则",
                            "advice": "数值列汇总行若无可加单价/比率，应填“—”并将政策说明移入副标题或表注，保持每列数据类型纯粹",
                        })
        for ck in ("items", "children"):
            if isinstance(blk.get(ck), list):
                stack.extend(blk[ck])
    return flags


def _has_structured_prose_explanation(page: dict) -> bool:
    """Carrier #1 (Structured Prose & Narrative Explanation): allow clean page.blocks prose/KPI/callout pages
    without triggering false `text_wall_no_visual` warnings, while still catching raw unstyled text walls."""
    if not isinstance(page, dict) or not isinstance(page.get("blocks"), list):
        return False
    seen: set[str] = set()
    stack = list(page.get("blocks") or [])
    while stack:
        blk = stack.pop()
        if not isinstance(blk, dict):
            continue
        bname = str(blk.get("block") or "").strip().removeprefix("ui.")
        if bname:
            seen.add(bname)
        for k in ("items", "children"):
            if isinstance(blk.get(k), list):
                stack.extend(blk[k])
    if "kpi_strip" in seen:
        return True
    if str(page.get("carrier_role") or "").strip().lower() in {"prose", "prose_explanation", "narrative"}:
        return bool(seen & {"callout_banner", "kpi_strip", "bullets", "body_copy", "text_card"})
    return False


def page_copy(
    page: dict, base: Path | None = None, *,
    preserved_terms: list[str] | None = None,
    doc_language: str | None = None,
    copy_profile: str | None = None,
) -> dict:
    acc: dict[str, Any] = {"text": [], "svg": [], "footer": [], "tagged": [], "narrator_text": [], "narrator_svg": [], "quoted_ui": []}
    for key, value in page.items():
        if key in PAGE_SKIP_KEYS:
            continue
        if isinstance(value, str):
            if key not in SKIP_KEYS:
                acc["text"].append(value)
                acc["narrator_text"].append(value)
                acc["tagged"].append((value, False))
        else:
            _walk(value, base, acc)
    visible_texts = acc["text"] + acc["svg"]
    part = _split_narrative_and_chrome(acc["tagged"])
    lang_profile = _detect_language_profile(visible_texts)
    if isinstance(doc_language, str) and doc_language.strip().lower().startswith("en"):
        lang_profile = "en"
    svg_chars = sum(_count(t) for t in acc["svg"])
    total = sum(_count(t) for t in acc["text"]) + svg_chars
    visible_words = sum(_count_words(t) for t in visible_texts)
    narrative_chars = part["narrative_chars"]
    narrative_words = part["narrative_words"]
    data_chrome_chars = part["data_chrome_chars"]
    notes = page.get("notes")
    focus = page_focus_review(page)
    exemption = verbatim_reason(page)
    is_verbatim = bool(exemption)
    page_section = _page_section_label(page)
    rules = classify_copy(narrative_chars, narrative_words, lang_profile, is_verbatim, section=page_section, copy_profile=copy_profile)
    # Per-block visible character breakdown so `measure` pinpoints exactly which block spends the copy budget
    by_block: dict[str, int] = {}
    header_chars = 0
    def _collect_block_chars(node_list):
        nonlocal header_chars
        for blk in node_list or []:
            if not isinstance(blk, dict):
                continue
            bkind = str(blk.get("block") or "").strip().removeprefix("ui.")
            if bkind == "source_footer":
                continue
            if bkind in {"split", "stack", "auto_layout"} and isinstance(blk.get("items"), list):
                _collect_block_chars(blk.get("items"))
                continue
            b_acc: dict[str, Any] = {"text": [], "svg": [], "footer": [], "tagged": []}
            _walk(blk, base, b_acc)
            cnt = sum(_count(t) for t in b_acc["text"]) + sum(_count(t) for t in b_acc["svg"])
            bid = str(blk.get("id") or bkind or "block")
            by_block[bid] = by_block.get(bid, 0) + cnt
            if bkind == "slide_header":
                header_chars += cnt
    if isinstance(page.get("blocks"), list):
        _collect_block_chars(page["blocks"])
    body_non_header_chars = max(0, total - header_chars)
    text_wall_hit = narrative_words >= 45 if lang_profile == "en" else narrative_chars >= 90
    text_wall_unit = f"{narrative_words} words" if lang_profile == "en" else f"{narrative_chars} 字"
    icon_cnt, micro_cnt, table_blocks = _count_visual_anchors(page)
    structured_table_ok, prose_stuffed_table, table_stats = _inspect_structured_table_page(page)
    structured_prose_ok = _has_structured_prose_explanation(page) and not rules["exceeds_user_200_limit"]
    is_content = _is_content_page(page)
    primary_visual = (focus["visual_blocks"][0] if focus["visual_blocks"]
                      else (table_blocks[0] if table_blocks else ("prose_explanation" if structured_prose_ok else None)))
    v_flags: list[dict] = []
    if is_content and prose_stuffed_table and focus["visual_count"] == 0:
        v_flags.append({
            "category": "prose_stuffed_table",
            "summary": "表格单元格平均字数偏长且缺乏数值/短词结构（疑把长段散文硬塞进表格伪装结构化）",
            "advice": "表格适合精确论据、逐项摊算与多维短词核对；若在讲背景原理或逻辑机制，请改用结构化文字说明或对应图示模板（ui.*）",
        })
    if is_content and text_wall_hit and focus["visual_count"] == 0 and micro_cnt == 0 and not structured_table_ok and not structured_prose_ok:
        v_flags.append({
            "category": "text_wall_no_visual",
            "summary": f"正文页含 {text_wall_unit} 叙事正文但无任何指标锚点、逻辑拓扑、FT 图表、结构化数据表、自定义 SVG 或微图形（去文本墙预警）",
            "advice": "先按四类载体分工运行 `report_engine.py route --intent \"...\"`：背景机制用 KPI+结构化文字说明、思路逻辑用图示、量化分析用图表、精确核对用原生表格",
        })
        if not _has_structured_layout_source(page):
            v_flags.append({
                "category": "raw_layout_text_only",
                "summary": "该页直接手写裸 layout 纯文本框而未走 page.blocks 积木轨，易导致版式死板、页脚悬空与色阶失控",
                "advice": "用 `draft --init` 起步并采用 `page.blocks`（slide_header + 主载体积木 + source_footer）",
            })
    elif is_content and "blocks" not in page and any(v == "component.topology" for v in focus["visual_blocks"]):
        v_flags.append({
            "category": "legacy_primitive_topology",
            "summary": "使用了旧版裸 component.topology（默认窄框易断字且无箭头），建议升级为弹性图示积木",
            "advice": "改用 page.blocks 下的 ui.chevron_flow / ui.step_sequence / ui.gantt_roadmap / ui.swimlane_flow / ui.process_flow",
        })
    acc_chars, body_chars = _audit_body_color_abuse(page)
    if body_chars >= 60 and (acc_chars / body_chars) >= 0.35:
        v_flags.append({
            "category": "accent_color_body_abuse",
            "accent_chars": acc_chars,
            "body_chars": body_chars,
            "summary": f"正文 {acc_chars}/{body_chars} 字误用强调色（Classic 中 secondary=#0077C8 是亮蓝而非次要深灰，违反 10–15% 点缀底线）",
            "advice": "正文保持黑色 text (#000000)，次要文字用 muted / textMuted (#505050)，强调蓝仅限 10–15% 核心重点",
        })
    v_flags.extend(_audit_matrix_orthogonality(page))
    v_flags.extend(_audit_table_anti_patterns(page))
    v_flags.extend(_audit_cover_hierarchy_and_spot_svg(page))
    h_flags = _audit_headline_quality(page)
    # Flag verbatim_artifact exemption on non-form tables lacking official_form/approval_sheet/legal_clause category
    if page.get("verbatim_artifact") is True and not form_only_body(page):
        v_cat = str(page.get("verbatim_category") or "").strip().lower()
        if v_cat not in _VALID_VERBATIM_CATEGORIES and total > LIMIT:
            v_flags.append({
                "category": "verbatim_exemption_scope_advisory",
                "summary": f"非标准表单页（{total} 字）声明 verbatim_artifact 豁免但未标注 official_form/approval_sheet/legal_clause；普通通知/问答摘录应优先在备查页按题号索引并随附原件",
                "advice": "若确属原样审批表或法条，请显式标注 verbatim_category；否则精简为索引页并将完整原文随附",
            })
    from presentation_semantic_compiler import audit_page_topology_fit
    v_flags.extend(audit_page_topology_fit(page))
    narrator_texts = acc["narrator_text"] + acc["narrator_svg"]
    body_voice = voice_flags(narrator_texts, preserved_terms=preserved_terms, language=lang_profile)
    quoted_leaks = voice_flags(acc["quoted_ui"], categories=HARD_VOICE_LEAK_CATEGORIES, language=lang_profile)
    footer_leaks = voice_flags(acc["footer"], categories=FOOTER_LEAK_CATEGORIES, language=lang_profile)
    notes_lang = _detect_language_profile([notes]) if isinstance(notes, str) else lang_profile
    return {
        "page_id": page.get("id"), "section": page_section,
        "language_profile": lang_profile,
        "effective_visible_chars": total, "effective_visible_chars_source": "author_estimated_chars",
        "effective_narrative_chars": narrative_chars,
        "author_estimated_chars": total,
        "visible_chars": total, "visible_words": visible_words, "svg_chars": svg_chars,
        "narrative_chars": narrative_chars, "narrative_words": narrative_words,
        "data_chrome_chars": data_chrome_chars,
        "status": rules["copy_level"],
        "header_chars": header_chars,
        "body_chars": body_non_header_chars,
        "char_limit": rules["char_limit"],
        "copy_profile": rules["copy_profile"],
        "by_block_chars": by_block,
        "exceeds_user_200_limit": rules["exceeds_user_200_limit"],
        "user_hard_line_status": rules["user_hard_line_status"],
        "user_hard_line_source": "narrative_words" if lang_profile == "en" else "narrative_chars",
        "verbatim_artifact": is_verbatim, "verbatim_reason": exemption,
        "headline_flags": h_flags,
        "voice_flags": _merge_voice_flags(_merge_voice_flags(body_voice, quoted_leaks), footer_leaks),
        "notes_voice_flags": voice_flags([notes], preserved_terms=preserved_terms, language=notes_lang) if isinstance(notes, str) else [],
        "visual_count": focus["visual_count"],
        "primary_visual": primary_visual,
        "icon_count": icon_cnt,
        "micro_visual_count": micro_cnt,
        "focus_flags": focus["focus_flags"],
        "visual_flags": v_flags,
    }


def count_pptx_slide_texts(pptx_path: Path | str, page_ids: list[str] | None = None) -> list[dict]:
    """Recount ordinary slide and table runs, in *presentation* order.

    Caller IDs are labels for unbound positions only. They can never grant
    verbatim exemptions. Manifest-free unit-test fixtures are explicitly marked.
    """
    if not Path(pptx_path).is_file():
        return []
    facts = inspect_pptx_facts(pptx_path, allow_legacy=True)
    rows = facts["pages"]
    if page_ids and (len(set(page_ids)) != len(rows) or len(page_ids) != len(rows)):
        raise ValueError("Slide counts or page IDs do not match")
    for idx, row in enumerate(rows):
        row["mapping"] = facts["mapping"]
        if facts["author_binding"] != "bound":
            row["page_id"] = page_ids[idx] if page_ids else f"slide-{idx + 1}"
    return rows


def _record_rendered_limit(page: dict, source: str) -> None:
    """Keep source evidence while reconciling effective copy level and hard line (Option A narrative split)."""
    page["effective_visible_chars"] = page[source]
    page["effective_visible_chars_source"] = source
    page.setdefault("author_status", page.get("status"))
    page.setdefault("author_user_hard_line_status", page.get("user_hard_line_status"))
    page.setdefault("author_exceeds_user_200_limit", page.get("exceeds_user_200_limit"))
    narr_source = source.removesuffix("_chars") + "_narrative_chars"
    narr_word_source = source.removesuffix("_chars") + "_narrative_words"
    word_source = source.removesuffix("_chars") + "_words"
    lang = page.get("language_profile") or "zh"
    eff_chars = page.get(narr_source, page[source])
    words = page.get(narr_word_source, page.get(word_source, page.get("visible_words", 0)))
    page["effective_narrative_chars"] = eff_chars
    page["effective_narrative_words"] = words
    measured = classify_copy(
        eff_chars, words, lang, bool(page.get("verbatim_artifact")),
        section=page.get("section"), copy_profile=page.get("copy_profile"),
    )
    page["status"] = measured["copy_level"]
    page["char_limit"] = measured["char_limit"]
    page["copy_profile"] = measured["copy_profile"]
    page["user_hard_line_status"] = measured["user_hard_line_status"]
    page["exceeds_user_200_limit"] = measured["exceeds_user_200_limit"]
    chrome_key = source.replace("_chars", "_data_chrome_chars")
    has_chrome = int(page.get(chrome_key, 0) or 0) > 0
    if lang == "en":
        page["user_hard_line_source"] = (
            narr_word_source if (has_chrome and narr_word_source in page)
            else (word_source if word_source in page else "visible_words")
        )
    else:
        page["user_hard_line_source"] = narr_source if (has_chrome and narr_source in page) else source


def reconcile_copy_budget_with_pptx(review: dict, pptx_path: Path | str | None,
                                    *, author=None) -> dict:
    """PPTX facts win over SVG and source estimates. Hidden text is never a credit for a mask."""
    if not isinstance(review, dict) or pptx_path is None:
        return review
    if not Path(pptx_path).is_file():
        raise ValueError(f"Requested PPTX not found: {pptx_path}")
    pages = review.get("pages") or []
    facts = inspect_pptx_facts(pptx_path, author=author, allow_legacy=True)
    stats = facts["pages"]
    ids = [str(p.get("page_id") or "") for p in pages if isinstance(p, dict)]
    if len(pages) != len(stats) or len(set(ids)) != len(pages) or not all(ids):
        raise ValueError("Cannot reconcile mismatched pages or ambiguous page IDs")
    if facts["author_binding"] == "bound" and ids != [p["page_id"] for p in stats]:
        raise ValueError("PPTX author bindings do not match the reviewed pages")
    if invalid_author_binding(facts["author_binding"]):
        raise ValueError("PPTX copy binding is stale or belongs to a different author")
    for page, observed in zip(pages, stats):
        page["author_estimated_chars"] = page["visible_chars"]
        page.setdefault("author_language_profile", page["language_profile"])
        page["author_verbatim_artifact"] = page.get("verbatim_artifact", False)
        page["verbatim_artifact"] = bool(observed["verbatim_reason"])
        for key in ("slide_part", "slide_hidden", "rendered_pptx_chars", "rendered_pptx_words",
                    "rendered_pptx_narrative_chars", "rendered_pptx_narrative_words", "rendered_pptx_data_chrome_chars",
                    "language_profile", "verbatim_reason", "small_font_chars_le_10_5pt", "ellipsis_count"):
            if key in observed:
                page[key] = observed[key]
        page["rendered_vs_author_char_delta"] = page["rendered_pptx_chars"] - page["visible_chars"]
        _record_rendered_limit(page, "rendered_pptx_chars")
    review["rendered_pptx_counted"] = True
    review["pptx_mapping"] = facts["mapping"]
    review["author_binding"] = facts["author_binding"]
    review["rendered_over_200_pages"] = [
        p["page_id"] for p in pages if p["exceeds_user_200_limit"] and not p["slide_hidden"]]
    review["exceeds_user_200_pages"] = list(review["rendered_over_200_pages"])
    review["rendered_over_260_pages"] = [
        p["page_id"] for p in pages if p["status"] == "over" and p["language_profile"] != "en" and not p["slide_hidden"]]
    review["over_limit_pages"] = [p["page_id"] for p in pages if p["status"] == "over" and not p["slide_hidden"]]
    review["ellipsis_truncation_pages"] = [p["page_id"] for p in pages if p["ellipsis_count"] and not p["slide_hidden"]]
    return review


def copy_budget(document: dict, base: Path | None = None, *, layout_pages: list[dict] | None = None,
                pptx_path: Path | str | None = None) -> dict:
    source_author = document
    # Resolve inline {{fact:...}} bindings before estimating author characters so counts match live facts
    if isinstance(document, dict) and isinstance(document.get("facts"), dict) and document["facts"]:
        from presentation_document import evaluate_facts, resolve_document_fact_bindings
        try:
            _facts = evaluate_facts(document)
            document, _ = resolve_document_fact_bindings(document, _facts, enforce_strict=False)
        except Exception:
            pass
    raw_pages = [p for p in document.get("pages", []) if isinstance(p, dict)]
    brief = document.get("brief")
    if not isinstance(brief, dict):
        brief = {}
    preserved_terms = [str(t).strip() for t in (brief.get("preserved_terms") or []) if str(t).strip()]
    doc_lang = str(brief.get("language") or "").strip() or None
    doc_copy_profile = _resolve_copy_profile(brief)
    pages = [page_copy(p, base, preserved_terms=preserved_terms, doc_language=doc_lang, copy_profile=doc_copy_profile) for p in raw_pages]
    author_map = {str(p.get("id") or ""): p for p in raw_pages}

    layout_crushed_pages: list[str] = []
    body_underfill_pages: list[str] = []
    void_flagged_pages: list[str] = []
    crowding_flagged_pages: list[str] = []
    if layout_pages:
        geom = inspect_layout_geometry(layout_pages, author_pages=author_map)
        layout_crushed_pages = geom["layout_crushed_pages"]
        body_underfill_pages = geom["body_underfill_pages"]
        void_flagged_pages = geom["void_flagged_pages"]
        crowding_flagged_pages = geom["crowding_flagged_pages"]
        for p in pages:
            info = geom["by_page"].get(str(p.get("page_id") or ""))
            if info:
                p["max_bottom_y_px"] = info["max_bottom_y_px"]
                p["page_max_bottom_y_px"] = info["page_max_bottom_y_px"]
                p["body_geometry"] = info["body_geometry"]
                if info["rendered_svg_chars"] is not None:
                    observed = info.get("audience_observations")
                    if observed:
                        p["author_language_profile"] = p["language_profile"]
                        if not (isinstance(doc_lang, str) and doc_lang.lower().startswith("en")):
                            p["language_profile"] = observed["language_profile"]
                        p["rendered_svg_words"] = observed["rendered_svg_words"]
                        if "rendered_svg_narrative_chars" in observed:
                            p["rendered_svg_narrative_chars"] = observed["rendered_svg_narrative_chars"]
                            p["rendered_svg_narrative_words"] = observed["rendered_svg_narrative_words"]
                            p["rendered_svg_data_chrome_chars"] = observed["rendered_svg_data_chrome_chars"]
                        p["svg_occlusions"] = observed["occlusions"]
                    p["rendered_svg_chars"] = info["rendered_svg_chars"]
                    p["author_estimated_chars"] = p["visible_chars"]
                    _record_rendered_limit(p, "rendered_svg_chars")
                    p["rendered_svg_exceeds_200"] = p["exceeds_user_200_limit"]
                if info["layout_flags"]:
                    p["visual_flags"].extend(info["layout_flags"])

    # Deck-level visual rhythm & anti-monotony review
    deck_visual_flags: list[dict] = []
    content_visuals: list[tuple[str, str]] = []
    body_content_pages: list[str] = []
    text_wall_pages: list[str] = []
    for raw_p, p in zip(raw_pages, pages):
        pid = str(p.get("page_id") or "?")
        pv = p.get("primary_visual")
        if _is_content_page(raw_p):
            if p["visible_chars"] >= 90 or p["visual_count"] > 0 or p["micro_visual_count"] > 0 or pv:
                body_content_pages.append(pid)
            if any(f["category"] == "text_wall_no_visual" for f in p.get("visual_flags", [])):
                text_wall_pages.append(pid)
            if pv:
                content_visuals.append((pid, pv))

    if len(body_content_pages) >= 3 and (len(text_wall_pages) / len(body_content_pages)) >= 0.5:
        pct = round(100 * len(text_wall_pages) / len(body_content_pages))
        deck_visual_flags.append({
            "category": "deck_pure_text_wall",
            "text_wall_pages": text_wall_pages,
            "content_slides": len(body_content_pages),
            "ratio": round(len(text_wall_pages) / len(body_content_pages), 2),
            "summary": f"整套 {len(body_content_pages)} 页正文中有 {len(text_wall_pages)} 页（{pct}%）为纯文字墙，缺少主图示、FT 图表或微图形",
            "advice": "改用 page.blocks 积木轨，每页先运行 `report_engine.py route --intent \"...\" --used \"...\"` 匹配 66 弹性拓扑 / 68 FT 图表 / ui.custom_svg",
        })

    def _series_scale_signature(raw_page: dict) -> dict[str, Any]:
        """Extract declared series units / time window / scale for comparability verification."""
        units: set[str] = set()
        windows: set[str] = set()
        scales: set[str] = set()
        if raw_page.get("series_unit"):
            units.add(str(raw_page["series_unit"]).strip())
        if raw_page.get("series_time_window"):
            windows.add(str(raw_page["series_time_window"]).strip())
        if raw_page.get("series_scale"):
            scales.add(str(raw_page["series_scale"]).strip())
        stack = list(raw_page.get("blocks") or [])
        while stack:
            blk = stack.pop()
            if not isinstance(blk, dict):
                continue
            if blk.get("unit"):
                units.add(str(blk["unit"]).strip())
            if blk.get("categories") and isinstance(blk["categories"], list):
                windows.add("|".join(str(x).strip() for x in blk["categories"]))
            if blk.get("baseline") is not None:
                scales.add(f"baseline:{blk['baseline']}")
            if blk.get("scenario"):
                scales.add(f"scenario:{blk['scenario']}")
            for k in ("items", "children"):
                if isinstance(blk.get(k), list):
                    stack.extend(blk[k])
        return {
            "units": sorted(units),
            "time_windows": sorted(windows),
            "scales": sorted(scales),
        }

    def _check_series_consistency(page_ids: list[str]) -> tuple[bool, list[str], str]:
        """Verify declared series_consistency / shared comparison_group_id AND comparable units/scales."""
        if len(page_ids) < 2:
            return False, [], ""
        raws = [author_map.get(pid, {}) for pid in page_ids]
        group_ids = [str(r.get("comparison_group_id") or "").strip() for r in raws]
        all_same_group = bool(group_ids[0]) and all(g == group_ids[0] for g in group_ids)
        all_series_flag = all(r.get("series_consistency") is True for r in raws)
        if not (all_same_group or all_series_flag):
            return False, [], ""
        sigs = [_series_scale_signature(r) for r in raws]
        mismatches: list[str] = []
        nonempty_units = [tuple(s["units"]) for s in sigs if s["units"]]
        if len(nonempty_units) >= 2 and len(set(nonempty_units)) > 1:
            mismatches.append(f"unit_mismatch:{sorted(set(nonempty_units))}")
        nonempty_windows = [tuple(s["time_windows"]) for s in sigs if s["time_windows"]]
        if len(nonempty_windows) >= 2 and len(set(nonempty_windows)) > 1:
            mismatches.append(f"time_window_mismatch:{sorted(set(nonempty_windows))}")
        nonempty_scales = [tuple(s["scales"]) for s in sigs if s["scales"]]
        if len(nonempty_scales) >= 2 and len(set(nonempty_scales)) > 1:
            mismatches.append(f"scale_mismatch:{sorted(set(nonempty_scales))}")
        basis = f"comparison_group_id={group_ids[0]}" if all_same_group else "series_consistency=true"
        return (len(mismatches) == 0), mismatches, basis

    series_consistency_exemptions: list[dict] = []
    for (pid1, v1), (pid2, v2) in zip(content_visuals, content_visuals[1:]):
        if v1 == v2:
            ok_exempt, mismatches, basis = _check_series_consistency([pid1, pid2])
            if ok_exempt:
                series_consistency_exemptions.append({
                    "scope": "consecutive_pair",
                    "pages": [pid1, pid2],
                    "visual": v1,
                    "basis": basis,
                })
                continue
            if mismatches:
                deck_visual_flags.append({
                    "category": "series_consistency_scale_mismatch",
                    "pages": [pid1, pid2],
                    "visual": v1,
                    "mismatches": mismatches,
                    "summary": f"相邻两页 ({pid1}, {pid2}) 声明系列一致但单位/时间窗/基线口径不一致（{'; '.join(mismatches)}）",
                    "advice": "跨页系列对比必须保持相同单位、时间窗与坐标基线；若口径不同请明确标注差异或切换互补视觉形态",
                })
                continue
            deck_visual_flags.append({
                "category": "consecutive_same_visual",
                "pages": [pid1, pid2],
                "visual": v1,
                "summary": f"相邻两页 ({pid1}, {pid2}) 连续复用同一视觉形态 {v1}",
                "advice": "相邻内容页应切换互补视觉形态（运行 `route --used ...`）以维持视觉节奏；确属同口径系列对比请标注相同 comparison_group_id 予以豁免",
            })

    variety_score = None
    if content_visuals:
        counts: dict[str, int] = {}
        visual_pages: dict[str, list[str]] = {}
        for pid, v in content_visuals:
            counts[v] = counts.get(v, 0) + 1
            visual_pages.setdefault(v, []).append(pid)
        denom = len(content_visuals) + len(text_wall_pages)
        variety_score = round(len(counts) / max(1, denom), 2)
        if len(content_visuals) >= 4:
            top_v, top_c = max(counts.items(), key=lambda kv: kv[1])
            if (top_c >= 3 and top_c / len(content_visuals) >= 0.5) or len(counts) <= 2:
                top_pids = visual_pages.get(top_v, [])
                ok_deck_exempt, deck_mismatches, deck_basis = _check_series_consistency(top_pids)
                if ok_deck_exempt:
                    series_consistency_exemptions.append({
                        "scope": "deck_series",
                        "pages": top_pids,
                        "visual": top_v,
                        "basis": deck_basis,
                        "verified_comparability": True,
                    })
                elif deck_mismatches:
                    deck_visual_flags.append({
                        "category": "series_consistency_scale_mismatch",
                        "pages": top_pids,
                        "visual": top_v,
                        "mismatches": deck_mismatches,
                        "summary": f"整套重复系列 {top_v} ({len(top_pids)} 页) 声明系列一致但单位/时间窗/坐标尺度不一致（{'; '.join(deck_mismatches)}）",
                        "advice": "统一同系列各页的单位、时间窗与坐标基线后再保留 series_consistency 豁免，避免跨页不可比误读",
                    })
                else:
                    deck_visual_flags.append({
                        "category": "deck_template_monotony",
                        "dominant_visual": top_v,
                        "distinct_visuals": len(counts),
                        "content_slides": len(content_visuals),
                        "summary": f"整套 {len(content_visuals)} 页正文仅使用 {len(counts)} 种视觉形态（{top_v} 重复 {top_c} 次），存在模板单调轮换",
                        "advice": "按各页核心逻辑关系用 `report_engine.py route --intent ... --used ...` 匹配专属拓扑、FT 68 图表或 ui.custom_svg",
                    })
    elif len(body_content_pages) >= 3:
        variety_score = 0.0

    over = [p["page_id"] for p in pages if p["status"] == "over"]
    exceeds_user_200_pages = [p["page_id"] for p in pages if p.get("exceeds_user_200_limit")]
    flagged = [p["page_id"] for p in pages if p["voice_flags"] or p["notes_voice_flags"]]
    headline_flagged = [p["page_id"] for p in pages if p.get("headline_flags")]
    focus_flagged = [p["page_id"] for p in pages if p.get("focus_flags")]
    visual_flagged = [p["page_id"] for p in pages if p.get("visual_flags")]
    accent_abuse = [
        p["page_id"] for p in pages
        if any(f["category"] == "accent_color_body_abuse" for f in p.get("visual_flags", []))
    ]
    cover_inverted = [
        p["page_id"] for p in pages
        if any(f["category"] == "cover_hierarchy_inverted" for f in p.get("visual_flags", []))
    ]
    orthogonality_flagged = [
        p["page_id"] for p in pages
        if any(f["category"] in {"matrix_compound_dimension", "matrix_row_echoes_header"} for f in p.get("visual_flags", []))
    ]
    archetype_flagged = [
        p["page_id"] for p in pages
        if any(f["category"] in {"swimlane_sparse_diagonal", "house_pillars_generic_shell", "chart_misuse_advisory"} for f in p.get("visual_flags", []))
    ]
    advice = []
    if over or exceeds_user_200_pages:
        advice.append("trim duplicate body/KPI notes, simplify labels, or move detail to Backup — NEVER mutilate slide_header title/takeaway into telegraphic shorthand to meet the char limit")
    if headline_flagged:
        advice.append("rewrite telegraphic or label-only headlines into complete, audience-readable presenter statements summarizing the slide's key business judgment")
    if flagged:
        advice.append("rewrite flagged terms in the written argumentative register (references/report-standard.md)")
    if focus_flagged:
        advice.append("rebalance visual focus: at most 1 focal + 1 context topology per slide, asymmetric ratios, <=2 highlighted nodes (references/diagram-logic-and-focus.md)")
    if accent_abuse:
        advice.append("fix body text color: Classic 'secondary' (#0077C8) is accent blue; use 'text' (#000000) or 'muted'/'textMuted' (#505050) for body copy")
    if cover_inverted:
        advice.append("fix inverted design.cover/split hierarchy: subtitle is the hero title and title is the top eyebrow (or use hero_title + eyebrow aliases)")
    if layout_crushed_pages:
        advice.append("fix floating footer / top-crushed slides: use page.blocks (auto bottom-pinned source_footer) or justify='space-between'")
    if body_underfill_pages:
        advice.append("Review the space after the last non-footer slot. Compare arrangements of the same evidence before adding or removing content.")
    if void_flagged_pages:
        advice.append("fix intra-card horizontal void slides: fill card width cleanly or switch to a horizontal bar/chart suited to the card aspect ratio")
    if crowding_flagged_pages:
        advice.append("fix pill-to-text vertical crowding slides: ensure >=8px clearance between badge/pill bottom and text top below it")
    if orthogonality_flagged:
        advice.append("fix matrix axis orthogonality: keep every row a single pure dimension (no pipe-spliced compound rows like '边界审批'); switch IF-THEN routing/triage rules from ui.dimension_compare to ui.triage_flow")
    if archetype_flagged:
        advice.append("fix topology archetype fit: replace sparse diagonal strict-chain swimlanes (occupancy < 35%) with ui.step_sequence + owner strip, and replace hollow/generic-shell house_pillars with ui.business_capability_map or ui.architecture_frame")
    if visual_flagged or deck_visual_flags:
        advice.append("elevate visual intuition and variety: route each slide's logic via `report_engine.py route`, use page.blocks, add semantic icons / micro-visuals, and avoid repeating the same template across slides")
    main_page_count = sum(1 for p in pages if p.get("section") != "backup")
    backup_page_count = sum(1 for p in pages if p.get("section") == "backup")
    spot_svg_embedded_text_pages = [
        p["page_id"] for p in pages
        if any(f.get("category") == "spot_svg_embedded_text" for f in p.get("visual_flags", []))
    ]
    hard_voice_leak_pages = [
        p["page_id"] for p in pages
        if any(f.get("category") in HARD_VOICE_LEAK_CATEGORIES for f in (p.get("voice_flags") or []) + (p.get("notes_voice_flags") or []))
    ]
    out_review = {
        "standard": "references/report-standard.md",
        "copy_profile": doc_copy_profile,
        "profile_limits": dict(COPY_PROFILES[doc_copy_profile]),
        "recommended_max": COPY_PROFILES[doc_copy_profile]["zh_main"],
        "limit": max(LIMIT, COPY_PROFILES[doc_copy_profile]["zh_backup"]),
        "en_recommended_max_words": COPY_PROFILES[doc_copy_profile]["en_main"],
        "en_limit_words": max(EN_LIMIT_WORDS, COPY_PROFILES[doc_copy_profile]["en_backup"]),
        "scope": "visible slide copy excluding source footers; voice lint also covers speaker notes and internal-jargon leaks in footers; focus, color & visual intuition review checks topology balance, pure-text decks, accent-blue body abuse, top-crushed layouts, intra-card horizontal voids, pill-to-text vertical crowding, 2D matrix axis orthogonality and deck variety",
        "main_page_count": main_page_count,
        "backup_page_count": backup_page_count,
        "pages": pages,
        "over_limit_pages": over,
        "exceeds_user_200_pages": exceeds_user_200_pages,
        "rendered_svg_over_200_pages": [p["page_id"] for p in pages if p.get("rendered_svg_exceeds_200")],
        "voice_flagged_pages": flagged,
        "headline_flagged_pages": headline_flagged,
        "hard_voice_leak_pages": hard_voice_leak_pages,
        "spot_svg_embedded_text_pages": spot_svg_embedded_text_pages,
        "focus_flagged_pages": focus_flagged,
        "visual_flagged_pages": visual_flagged,
        "accent_color_abuse_pages": accent_abuse,
        "cover_inverted_pages": cover_inverted,
        "layout_crushed_pages": layout_crushed_pages,
        "body_underfill_pages": body_underfill_pages,
        "void_flagged_pages": void_flagged_pages,
        "crowding_flagged_pages": crowding_flagged_pages,
        "orthogonality_flagged_pages": orthogonality_flagged,
        "archetype_flagged_pages": archetype_flagged,
        "deck_visual_flags": deck_visual_flags,
        "series_consistency_exemptions": series_consistency_exemptions,
        "visual_variety_score": variety_score,
        "advice": advice or None,
    }
    if pptx_path is not None:
        out_review = reconcile_copy_budget_with_pptx(out_review, pptx_path, author=source_author)
    return out_review


def enforce_audience_design(document: dict, base: Path | None, *, allow_text_wall=False) -> None:
    """Apply only evidence available before rendering. The waiver has one scope."""
    review = copy_budget(document, base)
    wall = next((flag for flag in review["deck_visual_flags"] if flag["category"] == "deck_pure_text_wall"), None)
    issues = []
    if wall and allow_text_wall is not True:
        issues.append(
            f"pure-text-wall deck rejected: {wall['summary']}. "
            f"Switch pages {wall['text_wall_pages']} to page.blocks and choose a diagram or chart "
            "(--allow-text-wall only when pure text was explicitly locked by the user)"
        )
    if review["accent_color_abuse_pages"]:
        issues.append(
            f"accent-color body text abuse on pages {review['accent_color_abuse_pages']}: "
            "use 'text' or 'muted'/'textMuted' for body copy and reserve 'secondary' for accent"
        )
    if review["cover_inverted_pages"]:
        issues.append(
            f"inverted design.cover/split hierarchy on pages {review['cover_inverted_pages']}: "
            "'subtitle' is the hero title and 'title' is the eyebrow. Swap them or use hero_title + eyebrow + topic"
        )
    if issues:
        raise ValueError("; ".join(issues))
