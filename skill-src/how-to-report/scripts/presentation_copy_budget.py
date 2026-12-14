"""Review visible slide copy: length budget and written-register (voice) lint.

Both checks are advisory and never block a build; they make the report-writing standard
(references/report-standard.md) visible every time an author runs `measure` or `build`.

- copy budget: non-whitespace characters an audience actually reads on a slide (titles,
  labels, table cells, block text and canvas_svg <text>), excluding source footers, speaker
  notes and author-only fields.
- voice lint: first-person pronouns, addressing the audience, colloquial fillers, empty
  slogans and coaching narration, on slide copy and on speaker notes.
"""
from __future__ import annotations

from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_SOURCE_LINE_RE = re.compile(r"^\s*(?:来源|数据来源|资料来源|Source|Sources)\s*[:：]", re.IGNORECASE)
_VALID_VERBATIM_CATEGORIES = frozenset({"official_form", "approval_sheet", "legal_clause"})

RECOMMENDED_MAX = 200
LIMIT = 260
EN_RECOMMENDED_MAX_WORDS = 95
EN_LIMIT_WORDS = 125

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*|[\u4e00-\u9fff\u3400-\u4dbf]")

SKIP_KEYS = frozenset({
    "id", "block", "type", "kind", "intent", "job", "notes", "svg_path", "svg", "alt",
    "accent", "accent_color", "highlight", "highlight_color", "fallback", "layout_version",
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
    "preserved_terms", "confidentiality_level",
    "fit", "render_mode", "clip_rx", "ratio", "scrim_side", "scrim_tone",
    "scrim_opacity", "scrim_ratio", "art_position", "art_height", "layout_mode",
    "anchor", "opacity", "columns", "headline_size", "axis_min", "axis_max", "relation", "quality_gates",
})
PAGE_SKIP_KEYS = frozenset({"id", "kind", "intent", "job", "notes", "padding", "gap", "justify",
                            "design_brief", "background", "page_role", "section", "verbatim_artifact",
                            "comparison_group_id", "series_consistency", "requires_2d_role_lookup"})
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
    # v0.37.3 editorial SVG illustration composition blocks
    "editorial_split", "annotated_illustration", "hero_backdrop", "spot_card_grid",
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
FOOTER_LEAK_CATEGORIES = frozenset({"coaching_narration", "draft_placeholder"})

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
)


def _count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def count_rendered_svg_chars(root: ElementTree.Element) -> int:
    """Pre-export estimate using rendered text runs and the slide XML source filter."""
    total = 0

    def visit(node):
        nonlocal total
        tag = node.tag.rsplit("}", 1)[-1]
        if (tag in {"defs", "metadata", "clipPath", "mask", "symbol"}
                or node.get("data-pptx-layer") in {"master", "layout"}
                or node.get("display") == "none" or node.get("visibility") == "hidden"
                or node.get("opacity") == "0"):
            return
        if tag == "text":
            line = "".join(node.itertext()).strip()
            if not _SOURCE_LINE_RE.match(line):
                total += _count(line)
            return
        for child in node:
            visit(child)

    visit(root)
    return total


def _count_words(text: str) -> int:
    return len(_WORD_TOKEN_RE.findall(text or ""))


def _detect_language_profile(texts: list[str]) -> str:
    """Detect 'en' for predominantly Latin-script slides while keeping Chinese/mixed slides strictly on 'zh'."""
    joined = " ".join(t for t in texts if isinstance(t, str))
    cjk = len(_CJK_RE.findall(joined))
    latin = len(_LATIN_CHAR_RE.findall(joined))
    if latin >= 20 and (cjk / max(1, cjk + latin)) < 0.20:
        return "en"
    return "zh"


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


def _walk(node, base: Path | None, acc: dict) -> None:
    if isinstance(node, dict):
        if node.get("block") in FOOTER_BLOCKS:
            # Footer copy is excluded from visible_chars budget, but still checked for internal jargon / placeholder leaks.
            _collect_strings(node, acc.setdefault("footer", []))
            return
        # Unified SVG visible-text extraction across BOTH low-level `type='canvas_svg'` AND author blocks
        # (`block='ui.custom_svg'`, `editorial_split`, `annotated_illustration`, `hero_backdrop`, `spot_card_grid`)
        if node.get("type") == "canvas_svg":
            acc["svg"].extend(_svg_texts(node, base))
            return
        if "svg" in node or "svg_path" in node:
            acc["svg"].extend(_svg_texts(node, base))
        for key, value in node.items():
            if key in SKIP_KEYS:
                continue
            if isinstance(value, str):
                acc["text"].append(value)
            else:
                _walk(value, base, acc)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, str):
                acc["text"].append(item)
            else:
                _walk(item, base, acc)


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
    """Return (accent_body_chars, total_body_chars) for manually authored raw text leaves."""
    accent_chars = 0
    total_chars = 0

    def _walk_el(cur):
        nonlocal accent_chars, total_chars
        if isinstance(cur, dict):
            if "block" in cur:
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
                            "summary": f"design.cover/split 封面主副标题疑似倒挂：36pt 大主标题槽(subtitle)填了较长要点/副说明 '{s[:28]}'，而 18pt 眉标槽(title)填了主标题 '{t}'",
                            "advice": "design.cover/split 中 subtitle 是 36pt 大主标题、title 是横线上方 18pt 眉标、topic 是副主题；请互换 title/subtitle，或直接改用更直观的 hero_title + eyebrow + topic 字段",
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


def page_copy(page: dict, base: Path | None = None, *, preserved_terms: list[str] | None = None) -> dict:
    acc = {"text": [], "svg": [], "footer": []}
    for key, value in page.items():
        if key in PAGE_SKIP_KEYS:
            continue
        if isinstance(value, str):
            if key not in SKIP_KEYS:
                acc["text"].append(value)
        else:
            _walk(value, base, acc)
    visible_texts = acc["text"] + acc["svg"]
    lang_profile = _detect_language_profile(visible_texts)
    svg_chars = sum(_count(t) for t in acc["svg"])
    total = sum(_count(t) for t in acc["text"]) + svg_chars
    visible_words = sum(_count_words(t) for t in visible_texts)
    notes = page.get("notes")
    focus = page_focus_review(page)
    is_verbatim = bool(page.get("verbatim_artifact")) or any(
        v.removeprefix("ui.") in VERBATIM_ARTIFACT_BLOCKS for v in focus["visual_blocks"]
    )
    if lang_profile == "en":
        if is_verbatim and (visible_words > EN_RECOMMENDED_MAX_WORDS or total > LIMIT):
            status = "verbatim_exempt"
            user_hard_line_status = "verbatim_exempt"
        else:
            status = "ok" if visible_words <= EN_RECOMMENDED_MAX_WORDS else ("dense" if visible_words <= EN_LIMIT_WORDS else "over")
            user_hard_line_status = "en_word_budget_ok" if visible_words <= EN_RECOMMENDED_MAX_WORDS else "en_word_budget_exceeded"
        exceeds_user_200 = False
        text_wall_hit = visible_words >= 45
        text_wall_unit = f"{visible_words} words"
    else:
        if is_verbatim and total > RECOMMENDED_MAX:
            status = "verbatim_exempt"
            user_hard_line_status = "verbatim_exempt"
            exceeds_user_200 = False
        else:
            status = "ok" if total <= RECOMMENDED_MAX else ("dense" if total <= LIMIT else "over")
            exceeds_user_200 = total > RECOMMENDED_MAX
            user_hard_line_status = "compliant_le_200" if not exceeds_user_200 else "exceeds_200_hard_line"
        text_wall_hit = total >= 90
        text_wall_unit = f"{total} 字"
    icon_cnt, micro_cnt, table_blocks = _count_visual_anchors(page)
    is_content = _is_content_page(page)
    primary_visual = (focus["visual_blocks"][0] if focus["visual_blocks"]
                      else (table_blocks[0] if table_blocks else None))
    v_flags: list[dict] = []
    if is_content and text_wall_hit and focus["visual_count"] == 0 and micro_cnt == 0:
        v_flags.append({
            "category": "text_wall_no_visual",
            "summary": f"正文页含 {text_wall_unit} 但无任何逻辑拓扑、FT 图表、自定义 SVG 或微图形（去文本墙预警）",
            "advice": "先运行 `report_engine.py route --intent \"...\"` 把抽象文字转为对应拓扑/图表/ui.custom_svg，或配语义图标与 sparkline",
        })
        if not _has_structured_layout_source(page):
            v_flags.append({
                "category": "raw_layout_text_only",
                "summary": "该页直接手写裸 layout 纯文本框而未走 page.blocks 积木轨，易导致版式死板、页脚悬空与色阶失控",
                "advice": "用 `draft --init` 起步并采用 `page.blocks`（slide_header + 主图示积木 + source_footer）",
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
    v_flags.extend(_audit_cover_hierarchy_and_spot_svg(page))
    # Flag verbatim_artifact exemption on non-form tables lacking official_form/approval_sheet/legal_clause category
    if bool(page.get("verbatim_artifact")) and not any(
        v.removeprefix("ui.") in VERBATIM_ARTIFACT_BLOCKS for v in focus["visual_blocks"]
    ):
        v_cat = str(page.get("verbatim_category") or "").strip().lower()
        if v_cat not in _VALID_VERBATIM_CATEGORIES and total > LIMIT:
            v_flags.append({
                "category": "verbatim_exemption_scope_advisory",
                "summary": f"非标准表单页（{total} 字）声明 verbatim_artifact 豁免但未标注 official_form/approval_sheet/legal_clause；普通通知/问答摘录应优先在备查页按题号索引并随附原件",
                "advice": "若确属原样审批表或法条，请显式标注 verbatim_category；否则精简为索引页并将完整原文随附",
            })
    from presentation_semantic_compiler import audit_page_topology_fit
    v_flags.extend(audit_page_topology_fit(page))
    body_voice = voice_flags(visible_texts, preserved_terms=preserved_terms, language=lang_profile)
    footer_leaks = voice_flags(acc["footer"], categories=FOOTER_LEAK_CATEGORIES, language=lang_profile)
    notes_lang = _detect_language_profile([notes]) if isinstance(notes, str) else lang_profile
    return {
        "page_id": page.get("id"), "section": _page_section_label(page),
        "language_profile": lang_profile,
        "effective_visible_chars": total, "effective_visible_chars_source": "author_estimated_chars",
        "author_estimated_chars": total,
        "visible_chars": total, "visible_words": visible_words, "svg_chars": svg_chars, "status": status,
        "exceeds_user_200_limit": exceeds_user_200,
        "user_hard_line_status": user_hard_line_status,
        "user_hard_line_source": "visible_words" if lang_profile == "en" else "visible_chars",
        "verbatim_artifact": is_verbatim,
        "voice_flags": _merge_voice_flags(body_voice, footer_leaks),
        "notes_voice_flags": voice_flags([notes], preserved_terms=preserved_terms, language=notes_lang) if isinstance(notes, str) else [],
        "visual_count": focus["visual_count"],
        "primary_visual": primary_visual,
        "icon_count": icon_cnt,
        "micro_visual_count": micro_cnt,
        "focus_flags": focus["focus_flags"],
        "visual_flags": v_flags,
    }


def count_pptx_slide_texts(pptx_path: Path | str, page_ids: list[str] | None = None) -> list[dict]:
    """Recount actual visible non-whitespace characters directly from exported PPTX slide XML.

    Excludes slide master/layout XML, speaker notes XML, and source-attribution paragraphs
    starting with `来源：` / `Source:`, matching the exact independent audit counting standard.
    Also tracks characters rendered at `<= 10.5pt` (`sz <= 1050`) and literal ellipsis (`…`) counts.
    """
    p = Path(pptx_path)
    if not p.is_file():
        return []
    out: list[dict] = []
    with ZipFile(p, "r") as zf:
        slide_names = [
            name for name in zf.namelist()
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
        ]
        slide_names.sort(key=lambda s: int(re.search(r"slide(\d+)\.xml$", s).group(1)))
        for idx, name in enumerate(slide_names):
            root = ElementTree.fromstring(zf.read(name))
            visible_chunks: list[str] = []
            small_font_chars = 0
            ellipsis_count = 0
            for para in root.iter(f"{{{_A_NS}}}p"):
                para_runs: list[tuple[str, int | None]] = []
                for run in para.findall(f"{{{_A_NS}}}r"):
                    t_el = run.find(f"{{{_A_NS}}}t")
                    if t_el is None or not t_el.text:
                        continue
                    rpr = run.find(f"{{{_A_NS}}}rPr")
                    sz_val = None
                    if rpr is not None and rpr.get("sz"):
                        try:
                            sz_val = int(rpr.get("sz"))
                        except ValueError:
                            sz_val = None
                    para_runs.append((t_el.text, sz_val))
                if not para_runs:
                    continue
                para_text = "".join(txt for txt, _ in para_runs).strip()
                if not para_text or _SOURCE_LINE_RE.match(para_text):
                    continue
                visible_chunks.append(para_text)
                ellipsis_count += para_text.count("…") + len(re.findall(r"\.\.\.", para_text))
                for txt, sz_val in para_runs:
                    if sz_val is not None and sz_val <= 1050:
                        small_font_chars += _count(txt)
            joined = "".join(visible_chunks)
            rendered_chars = _count(joined)
            pid = page_ids[idx] if (page_ids and idx < len(page_ids)) else f"slide-{idx + 1}"
            out.append({
                "page_index": idx + 1,
                "page_id": pid,
                "rendered_pptx_chars": rendered_chars,
                "small_font_chars_le_10_5pt": small_font_chars,
                "ellipsis_count": ellipsis_count,
            })
    return out


def _record_rendered_limit(page: dict, source: str) -> None:
    """Keep the author estimate, but prefer exported XML over SVG over authored copy."""
    # Character measurements are still informative on English and verbatim pages,
    # even though their hard limit is determined independently.
    page["effective_visible_chars"] = page[source]
    page["effective_visible_chars_source"] = source
    if page.get("language_profile") == "en" or page.get("verbatim_artifact"):
        return
    page.setdefault("author_user_hard_line_status", page.get("user_hard_line_status"))
    page.setdefault("author_exceeds_user_200_limit", page.get("exceeds_user_200_limit"))
    exceeded = page[source] > RECOMMENDED_MAX
    page["user_hard_line_source"] = source
    page["exceeds_user_200_limit"] = exceeded
    page["user_hard_line_status"] = "exceeds_200_hard_line" if exceeded else "compliant_le_200"


def reconcile_copy_budget_with_pptx(review: dict, pptx_path: Path | str | None) -> dict:
    """Attach authoritative post-export PPTX XML character counts to an author copy_budget report."""
    if not isinstance(review, dict) or not pptx_path or not Path(pptx_path).is_file():
        return review
    pages = review.get("pages") or []
    page_ids = [str(p.get("page_id") or "") for p in pages if isinstance(p, dict)]
    pptx_stats = count_pptx_slide_texts(pptx_path, page_ids=page_ids)
    by_pid = {s["page_id"]: s for s in pptx_stats}

    rendered_over_200: list[str] = []
    rendered_over_260: list[str] = []
    ellipsis_pages: list[str] = []
    for p in pages:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("page_id") or "")
        st = by_pid.get(pid)
        if not st:
            continue
        r_chars = st["rendered_pptx_chars"]
        a_chars = int(p.get("visible_chars") or 0)
        p["author_estimated_chars"] = a_chars
        p["rendered_pptx_chars"] = r_chars
        _record_rendered_limit(p, "rendered_pptx_chars")
        p["rendered_vs_author_char_delta"] = r_chars - a_chars
        p["small_font_chars_le_10_5pt"] = st["small_font_chars_le_10_5pt"]
        p["ellipsis_count"] = st["ellipsis_count"]
        if st["ellipsis_count"] > 0:
            ellipsis_pages.append(pid)
        if p.get("language_profile") != "en" and not p.get("verbatim_artifact"):
            if r_chars > RECOMMENDED_MAX:
                rendered_over_200.append(pid)
            if r_chars > LIMIT:
                rendered_over_260.append(pid)

    review["rendered_pptx_counted"] = True
    review["exceeds_user_200_pages"] = [p["page_id"] for p in pages if isinstance(p, dict) and p.get("exceeds_user_200_limit")]
    review["rendered_over_200_pages"] = rendered_over_200
    review["rendered_over_260_pages"] = rendered_over_260
    review["ellipsis_truncation_pages"] = ellipsis_pages
    # Merge rendered >260 into over_limit_pages so post-export overruns are never hidden!
    merged_over = list(review.get("over_limit_pages") or [])
    for pid in rendered_over_260:
        if pid not in merged_over:
            merged_over.append(pid)
    review["over_limit_pages"] = merged_over
    return review


def copy_budget(document: dict, base: Path | None = None, *, layout_pages: list[dict] | None = None,
                pptx_path: Path | str | None = None) -> dict:
    # Resolve inline {{fact:...}} bindings before estimating author characters so counts match live facts
    if isinstance(document, dict) and isinstance(document.get("facts"), dict) and document["facts"]:
        try:
            from presentation_document import evaluate_facts, resolve_document_fact_bindings
            _facts = evaluate_facts(document)
            document, _ = resolve_document_fact_bindings(document, _facts, enforce_strict=False)
        except Exception:
            pass
    raw_pages = [p for p in document.get("pages", []) if isinstance(p, dict)]
    brief = document.get("brief") if isinstance(document.get("brief"), dict) else {}
    preserved_terms = [str(t).strip() for t in (brief.get("preserved_terms") or []) if str(t).strip()]
    pages = [page_copy(p, base, preserved_terms=preserved_terms) for p in raw_pages]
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
            "advice": "改用 page.blocks 积木轨，每页先运行 `report_engine.py route --intent \"...\" --used \"...\"` 匹配 29 弹性拓扑 / 68 FT 图表 / ui.custom_svg",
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
    if over:
        advice.append("split the page or move the argument into a diagram block / canvas_svg with short labels")
    if flagged:
        advice.append("rewrite flagged terms in the written argumentative register (references/report-standard.md)")
    if focus_flagged:
        advice.append("rebalance visual focus: at most 1 focal + 1 context topology per slide, asymmetric ratios, <=2 highlighted nodes (references/diagram-logic-and-focus.md)")
    if accent_abuse:
        advice.append("fix body text color: Classic 'secondary' (#0077C8) is accent blue; use 'text' (#000000) or 'muted'/'textMuted' (#505050) for body copy")
    if cover_inverted:
        advice.append("fix inverted design.cover/split hierarchy: subtitle is the 36pt hero title and title is the 18pt top eyebrow (or use hero_title + eyebrow aliases)")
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
    out_review = {
        "standard": "references/report-standard.md",
        "recommended_max": RECOMMENDED_MAX,
        "limit": LIMIT,
        "en_recommended_max_words": EN_RECOMMENDED_MAX_WORDS,
        "en_limit_words": EN_LIMIT_WORDS,
        "scope": "visible slide copy excluding source footers; voice lint also covers speaker notes and internal-jargon leaks in footers; focus, color & visual intuition review checks topology balance, pure-text decks, accent-blue body abuse, top-crushed layouts, intra-card horizontal voids, pill-to-text vertical crowding, 2D matrix axis orthogonality and deck variety",
        "main_page_count": main_page_count,
        "backup_page_count": backup_page_count,
        "pages": pages,
        "over_limit_pages": over,
        "exceeds_user_200_pages": exceeds_user_200_pages,
        "rendered_svg_over_200_pages": [p["page_id"] for p in pages if p.get("rendered_svg_exceeds_200")],
        "voice_flagged_pages": flagged,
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
        out_review = reconcile_copy_budget_with_pptx(out_review, pptx_path)
    return out_review
