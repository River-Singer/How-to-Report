"""Pre-authoring slot geometry, capacity, and character-budget introspection.

Gives authoring agents deterministic, engine-calibrated item counts and ZH/EN
character limits BEFORE writing slide JSON — eliminating blind overflow retries.
Pure read-only calculation with zero PPTX/runtime-export imports.
"""
from __future__ import annotations

import math
import re

from presentation_copy_budget import EN_RECOMMENDED_MAX_WORDS, RECOMMENDED_MAX
from presentation_ui_blocks import UI_BLOCKS, _FOCUS_PADDING
from report_ppt import TemplateInputError

CANVAS_W = 1280.0
CANVAS_H = 720.0
DEFAULT_PADDING = (50.0, 34.0, 50.0, 28.0)  # [left, top, right, bottom]
HEADER_EST_H = 98.0
FOOTER_EST_H = 26.0
DEFAULT_PAGE_GAP = 16.0
DEFAULT_COLUMN_GAP = 28.0
MIN_BODY_FONT_PX = 12.0
BODY_FONT_PX = 13.5
TITLE_FONT_PX = 15.0
LABEL_FONT_PX = 12.5

# Standard split presets evaluated for every block's split_suitability table.
STANDARD_SLOTS = (
    ("full_1180", 1180.0, 496.0),
    ("wide_700", 691.0, 496.0),   # split 3:2 left (1180 - 28) * 3/5
    ("half_576", 576.0, 496.0),   # split 1:1 (1180 - 28) / 2
    ("narrow_420", 461.0, 496.0), # split 3:2 right (1180 - 28) * 2/5
)

# Structural archetypes covering all 75 curated UI_BLOCKS.
# Each profile encodes empirically safe widths/heights and inner geometry ratios.
_ARCHETYPE_DEFAULTS = {
    "card_track": {
        "min_comfortable_w": 520.0,
        "min_tight_w": 380.0,
        "min_comfortable_h": 150.0,
        "min_item_w": 155.0,
        "gap": 14.0,
        "pad_x": 24.0,
        "min_items": 2,
        "recommended_items": 3,
        "max_items_cap": 5,
        "max_body_lines": 3,
        "tip": "横向卡片/状态轨道；栏数超过 4 或窄栏时优先转竖向列表或降为 2-3 项。",
    },
    "flow_horizontal": {
        "min_comfortable_w": 640.0,
        "min_tight_w": 460.0,
        "min_comfortable_h": 200.0,
        "min_item_w": 150.0,
        "gap": 24.0,
        "pad_x": 20.0,
        "min_items": 2,
        "recommended_items": 4,
        "max_items_cap": 6,
        "max_body_lines": 2,
        "tip": "横向步骤/流程节点受单栏宽度强约束；节点标题控制在 6-10 个中文字内可避免折行溢出。",
    },
    "matrix_grid": {
        "min_comfortable_w": 640.0,
        "min_tight_w": 460.0,
        "min_comfortable_h": 260.0,
        "min_item_w": 140.0,
        "gap": 10.0,
        "pad_x": 18.0,
        "min_items": 2,
        "recommended_items": 4,
        "max_items_cap": 6,
        "max_body_lines": 2,
        "tip": "二维表/矩阵保持行列轴正交，禁止在单元格用 '｜' 硬拼多个概念；每格建议 <= 2 行。",
    },
    "wide_schedule": {
        "min_comfortable_w": 740.0,
        "min_tight_w": 560.0,
        "min_comfortable_h": 280.0,
        "min_item_w": 165.0,
        "gap": 12.0,
        "pad_x": 20.0,
        "min_items": 2,
        "recommended_items": 5,
        "max_items_cap": 8,
        "max_body_lines": 2,
        "tip": "甘特/泳道/路线图需要左列标签 + 右侧多期刻度，窄栏 (<560px) 极易发生刻度或文字拥挤。",
    },
    "topology_canvas": {
        "min_comfortable_w": 620.0,
        "min_tight_w": 460.0,
        "min_comfortable_h": 300.0,
        "min_item_w": 160.0,
        "gap": 18.0,
        "pad_x": 22.0,
        "min_items": 3,
        "recommended_items": 5,
        "max_items_cap": 8,
        "max_body_lines": 2,
        "tip": "拓扑/层级/架构图应优先占据主视觉宽槽 (>=620px)，节点标签保持短词组以防锚点重叠。",
    },
    "chart_canvas": {
        "min_comfortable_w": 520.0,
        "min_tight_w": 390.0,
        "min_comfortable_h": 240.0,
        "min_item_w": 75.0,
        "gap": 12.0,
        "pad_x": 64.0,  # y-axis ticks + right margin
        "min_items": 2,
        "recommended_items": 6,
        "max_items_cap": 10,
        "max_body_lines": 1,
        "tip": "数据图表留足坐标轴与数值标签空间；类别过多时优先水平条形图或合并尾部项，避免内部大面积空框。",
    },
    "list_vertical": {
        "min_comfortable_w": 360.0,
        "min_tight_w": 280.0,
        "min_comfortable_h": 180.0,
        "min_item_w": 260.0,
        "gap": 10.0,
        "pad_x": 26.0,
        "min_items": 1,
        "recommended_items": 4,
        "max_items_cap": 6,
        "max_body_lines": 2,
        "tip": "纵向列表/说明/风险条天然适合窄辅栏 (380-480px)，非常适合作为主图旁的要点或行动区。",
    },
    "skeleton_chrome": {
        "min_comfortable_w": 360.0,
        "min_tight_w": 260.0,
        "min_comfortable_h": 60.0,
        "min_item_w": 240.0,
        "gap": 8.0,
        "pad_x": 20.0,
        "min_items": 1,
        "recommended_items": 1,
        "max_items_cap": 4,
        "max_body_lines": 2,
        "tip": "页眉/页脚/结论横幅属于骨架控件，控制单行或双行精炼句。",
    },
    "editorial_full": {
        "min_comfortable_w": 760.0,
        "min_tight_w": 560.0,
        "min_comfortable_h": 340.0,
        "min_item_w": 220.0,
        "gap": 20.0,
        "pad_x": 28.0,
        "min_items": 1,
        "recommended_items": 3,
        "max_items_cap": 6,
        "max_body_lines": 3,
        "tip": "整页级/编辑型模板或表单载体宜占满主体区，避免再硬塞进窄分栏。",
    },
}

_BLOCK_ARCHETYPE = {
    # skeleton
    "slide_header": "skeleton_chrome",
    "source_footer": "skeleton_chrome",
    "callout_banner": "list_vertical",
    "badge_row": "skeleton_chrome",
    "kpi_strip": "card_track",
    "ft_chart": "chart_canvas",
    # budget
    "budget_bridge": "card_track",
    "evidence_table": "matrix_grid",
    "decision_matrix": "matrix_grid",
    "risk_mitigation_rows": "list_vertical",
    "stage_table_with_rules": "wide_schedule",
    "template_design": "editorial_full",
    "raci_matrix": "wide_schedule",
    "risk_heatmap": "matrix_grid",
    "option_cards": "card_track",
    # architecture
    "hub_spoke": "topology_canvas",
    "input_platform_output": "flow_horizontal",
    "annotated_figure": "chart_canvas",
    "custom_svg": "topology_canvas",
    "architecture_frame": "topology_canvas",
    "org_chart": "topology_canvas",
    "mind_map": "topology_canvas",
    "entity_topology": "topology_canvas",
    "business_capability_map": "wide_schedule",
    "swot_grid": "matrix_grid",
    "okr_cascade": "topology_canvas",
    "data_lineage_flow": "wide_schedule",
    "editorial_split": "editorial_full",
    "annotated_illustration": "editorial_full",
    "hero_backdrop": "editorial_full",
    "spot_card_grid": "card_track",
    "card_grid": "card_track",
    # activity
    "status_track": "card_track",
    "interval_timeline": "wide_schedule",
    "gantt_roadmap": "wide_schedule",
    "workstream_roadmap": "wide_schedule",
    "chevron_flow": "flow_horizontal",
    "porter_value_chain": "wide_schedule",
    "kanban_board": "wide_schedule",
    "milestone_wave": "flow_horizontal",
    "bpmn_gateway_flow": "wide_schedule",
    "executive_dashboard": "editorial_full",
    # diagram
    "fork_paths": "card_track",
    "process_flow": "flow_horizontal",
    "swimlane_flow": "wide_schedule",
    "step_sequence": "flow_horizontal",
    "sequence_diagram": "wide_schedule",
    "fishbone_cause": "topology_canvas",
    "triage_flow": "wide_schedule",
    "state_transition": "topology_canvas",
    "pros_cons_balance": "card_track",
    "organic_split_focus": "editorial_full",
    "issue_tree": "topology_canvas",
    "causal_loop": "topology_canvas",
    "governance_escalation": "topology_canvas",
    # roadmap
    "composition_bar": "chart_canvas",
    "quadrant_matrix": "matrix_grid",
    "value_matrix": "matrix_grid",
    "funnel_flow": "topology_canvas",
    "venn_overlap": "topology_canvas",
    "bridge_gap": "flow_horizontal",
    "as_is_to_be": "card_track",
    "decision_ask": "list_vertical",
    "dimension_compare": "matrix_grid",
    "relationship_matrix": "matrix_grid",
    "form_template": "editorial_full",
    "small_multiples": "matrix_grid",
    "maturity_ladder": "flow_horizontal",
    # topology
    "house_pillars": "topology_canvas",
    "tree_diagram": "topology_canvas",
    "decision_tree": "topology_canvas",
    "pyramid_tiers": "topology_canvas",
    "onion_layers": "topology_canvas",
    "cycle_loop": "topology_canvas",
    "service_blueprint": "wide_schedule",
    "vsm_flow": "wide_schedule",
    "chat_dialogue": "topology_canvas",
    "folder_anatomy": "topology_canvas",
    "two_phase_loop": "wide_schedule",
    "digital_tree": "topology_canvas",
    "kappa_flow_track": "flow_horizontal",
    "radial_focus_map": "topology_canvas",
    "convergent_funnel_arc": "topology_canvas",
    "spatial_zone_canvas": "topology_canvas",
    "section_band": "card_track",
    "structured_list_card": "list_vertical",
    "paired_evidence_card": "card_track",
    "anchor_feature_grid": "topology_canvas",
    "equation_synthesis": "wide_schedule",
    "bipolar_watershed": "wide_schedule",
}

# Targeted per-block overrides where empirical layout constraints are sharper than archetype defaults.
_BLOCK_OVERRIDES = {
    "swimlane_flow": {"min_comfortable_w": 780.0, "min_tight_w": 620.0, "max_items_cap": 8},
    "gantt_roadmap": {"min_comfortable_w": 760.0, "min_tight_w": 580.0, "max_items_cap": 18},
    "step_sequence": {"min_comfortable_w": 640.0, "min_tight_w": 460.0, "max_items_cap": 10},
    "interval_timeline": {"min_comfortable_w": 520.0, "min_tight_w": 360.0, "max_items_cap": 8},
    "card_grid": {"min_comfortable_w": 520.0, "min_tight_w": 380.0, "min_comfortable_h": 180.0, "min_items": 2, "recommended_items": 4, "max_items_cap": 6},
    "triage_flow": {"min_comfortable_w": 720.0, "min_tight_w": 540.0, "max_items_cap": 6},
    "sequence_diagram": {"min_comfortable_w": 740.0, "min_tight_w": 560.0, "max_items_cap": 7},
    "raci_matrix": {"min_comfortable_w": 720.0, "min_tight_w": 540.0, "max_items_cap": 8},
    "kpi_strip": {"min_comfortable_w": 420.0, "min_tight_w": 320.0, "min_comfortable_h": 110.0, "max_items_cap": 6},
    "status_track": {"min_comfortable_w": 460.0, "min_tight_w": 340.0, "min_comfortable_h": 140.0, "min_items": 3, "max_items_cap": 10},
    "callout_banner": {"min_comfortable_w": 320.0, "min_tight_w": 240.0, "min_comfortable_h": 72.0},
    "decision_ask": {"min_comfortable_w": 380.0, "min_tight_w": 360.0, "min_comfortable_h": 180.0},
    "risk_mitigation_rows": {"min_comfortable_w": 380.0, "min_tight_w": 300.0, "min_comfortable_h": 180.0},
    "evidence_table": {"min_comfortable_w": 520.0, "min_tight_w": 380.0, "min_comfortable_h": 200.0},
    "composition_bar": {"min_comfortable_w": 460.0, "min_tight_w": 340.0, "min_comfortable_h": 160.0},
    "as_is_to_be": {"min_comfortable_w": 520.0, "min_tight_w": 360.0, "min_items": 2, "recommended_items": 2, "max_items_cap": 2},
    "pros_cons_balance": {"min_comfortable_w": 540.0, "min_tight_w": 400.0, "min_items": 2, "recommended_items": 2, "max_items_cap": 2},
    "fork_paths": {"min_comfortable_w": 540.0, "min_tight_w": 400.0, "min_items": 2, "recommended_items": 2, "max_items_cap": 3},
}

# Complex chart assets that require wider slots than standard bars/lines.
_WIDE_CHART_ASSETS = frozenset({
    "sankey", "marimekko", "waterfall", "grouped-bar", "grouped-column",
    "heatmap", "calendar-heatmap", "chord", "small-multiples-line",
    "bullet", "gantt-bar", "slope-graph", "bump-chart",
})


def _chars_for_width(avail_px: float, font_px: float, *, bold: bool = False) -> dict[str, int]:
    """Calibrated safe single-line ZH & EN character counts matching text_width()."""
    usable = max(24.0, float(avail_px) * 0.90)  # 10% wrap/punctuation safety margin
    scale = 1.05 if bold else 1.0
    zh = max(2, int(math.floor(usable / (font_px * 1.0 * scale))))
    en = max(4, int(math.floor(usable / (font_px * 0.56 * scale))))
    return {"zh_chars": zh, "en_chars": en, "font_px": round(font_px, 1)}


def parse_split_ratios(spec: str | list | tuple | None) -> list[float] | None:
    """Parse '3:2', '2:1:1', or [3, 2] into positive float weights."""
    if spec is None or spec == "":
        return None
    if isinstance(spec, (list, tuple)):
        vals = [float(x) for x in spec]
    elif isinstance(spec, str):
        parts = [p.strip() for p in re.split(r"[:/,xX]+", spec.strip()) if p.strip()]
        vals = [float(p) for p in parts]
    else:
        raise TemplateInputError(f"unsupported split ratios: {spec!r}")
    if len(vals) < 2 or len(vals) > 4 or any(not math.isfinite(v) or v <= 0 for v in vals):
        raise TemplateInputError(f"split ratios must contain 2..4 positive numbers, got {spec!r}")
    return vals


def slot_geometry(
    *,
    canvas_width: float = CANVAS_W,
    canvas_height: float = CANVAS_H,
    padding: tuple[float, float, float, float] = DEFAULT_PADDING,
    has_header: bool = True,
    has_footer: bool = True,
    split_ratios: list[float] | None = None,
    slot_index: int = 0,
    column_gap: float = DEFAULT_COLUMN_GAP,
    stack_count: int = 1,
    row_gap: float = DEFAULT_PAGE_GAP,
    focus_role: str | None = None,
) -> tuple[float, float]:
    """Compute exact inner (slot_width, slot_height) matching expand_ui_blocks_in_page."""
    pad_l, pad_t, pad_r, pad_b = padding
    inner_w = max(640.0, float(canvas_width) - pad_l - pad_r)
    inner_h = max(420.0, float(canvas_height) - pad_t - pad_b)
    chrome_h = 0.0
    gaps = 0
    if has_header:
        chrome_h += HEADER_EST_H
        gaps += 1
    if has_footer:
        chrome_h += FOOTER_EST_H
        gaps += 1
    body_h = max(180.0, inner_h - chrome_h - DEFAULT_PAGE_GAP * gaps - 12.0)

    slot_w = inner_w
    if split_ratios:
        if not 0 <= slot_index < len(split_ratios):
            raise TemplateInputError(f"slot_index {slot_index} out of range for {len(split_ratios)} split columns")
        usable_w = max(320.0, inner_w - float(column_gap) * (len(split_ratios) - 1))
        slot_w = max(240.0, usable_w * (float(split_ratios[slot_index]) / float(sum(split_ratios))))

    slot_h = body_h
    if stack_count > 1:
        slot_h = max(140.0, (body_h - float(row_gap) * (stack_count - 1)) / float(stack_count))

    if focus_role in _FOCUS_PADDING:
        fp = _FOCUS_PADDING[focus_role]
        slot_w = max(220.0, slot_w - fp[0] - fp[2])
        slot_h = max(120.0, slot_h - fp[1] - fp[3])

    return round(slot_w, 1), round(slot_h, 1)


def _profile_for(block_id: str, chart_asset: str | None = None) -> tuple[str, dict]:
    clean = str(block_id).removeprefix("ui.")
    if clean not in UI_BLOCKS:
        raise TemplateInputError(f"unknown ui_block {block_id!r}; available: {', '.join(sorted(UI_BLOCKS))}")
    archetype = _BLOCK_ARCHETYPE.get(clean, "topology_canvas")
    profile = dict(_ARCHETYPE_DEFAULTS[archetype])
    if clean in _BLOCK_OVERRIDES:
        profile.update(_BLOCK_OVERRIDES[clean])
    if clean == "ft_chart" and chart_asset:
        asset_name = str(chart_asset).removeprefix("chart.")
        if asset_name in _WIDE_CHART_ASSETS:
            profile["min_comfortable_w"] = max(profile["min_comfortable_w"], 620.0)
            profile["min_tight_w"] = max(profile["min_tight_w"], 460.0)
            profile["min_comfortable_h"] = max(profile["min_comfortable_h"], 270.0)
    return archetype, profile


def _verdict(slot_w: float, slot_h: float, profile: dict) -> tuple[str, str]:
    min_ok_w = profile["min_comfortable_w"]
    min_tight_w = profile["min_tight_w"]
    min_ok_h = profile["min_comfortable_h"]
    min_tight_h = max(90.0, min_ok_h * 0.72)

    if slot_w < min_tight_w:
        return "avoid", f"slot_width {slot_w:g}px < min_tight_width {min_tight_w:g}px (risk of label wrap/truncation)"
    if slot_h < min_tight_h:
        return "avoid", f"slot_height {slot_h:g}px < min_tight_height {min_tight_h:g}px (risk of vertical overflow)"
    if slot_w < min_ok_w or slot_h < min_ok_h:
        reasons = []
        if slot_w < min_ok_w:
            reasons.append(f"width {slot_w:g}px < comfortable {min_ok_w:g}px")
        if slot_h < min_ok_h:
            reasons.append(f"height {slot_h:g}px < comfortable {min_ok_h:g}px")
        return "tight", "; ".join(reasons) + " — keep labels short and reduce item count"
    return "comfortable", "fits comfortably at >=12pt body typography without crowding"


def block_capacity(
    block_id: str,
    *,
    slot_width: float = 1180.0,
    slot_height: float = 496.0,
    item_count: int | None = None,
    language: str = "zh",
    focus_role: str | None = None,
    chart_asset: str | None = None,
) -> dict:
    """Compute pre-authoring capacity and field character budgets for a UI block."""
    clean = str(block_id).removeprefix("ui.")
    archetype, profile = _profile_for(clean, chart_asset=chart_asset)

    eff_w = float(slot_width)
    eff_h = float(slot_height)
    if focus_role in _FOCUS_PADDING:
        fp = _FOCUS_PADDING[focus_role]
        eff_w = max(220.0, eff_w - fp[0] - fp[2])
        eff_h = max(120.0, eff_h - fp[1] - fp[3])

    verdict, reason = _verdict(eff_w, eff_h, profile)

    # Compute horizontal/vertical item capacity from actual slot dimensions.
    if archetype in {"list_vertical", "skeleton_chrome"}:
        # Height-driven item capacity
        row_h = 62.0 if clean != "callout_banner" else 56.0
        max_at_slot = max(profile["min_items"], min(profile["max_items_cap"], int(eff_h // row_h)))
        eff_items = item_count if item_count is not None else min(profile["recommended_items"], max_at_slot)
        eff_items = max(1, int(eff_items))
        unit_inner_w = max(160.0, eff_w - profile["pad_x"] * 2.0)
    elif archetype == "wide_schedule":
        # Left task/lane column (~24-30%) + right timeline/stage grid
        left_w = max(130.0, min(260.0, eff_w * 0.26))
        right_w = max(200.0, eff_w - left_w - profile["pad_x"])
        max_cols = max(2, min(profile["max_items_cap"], int((right_w + profile["gap"]) // (profile["min_item_w"] * 0.65))))
        max_rows = max(2, min(profile["max_items_cap"], int((eff_h - 56.0) // 52.0)))
        max_at_slot = max_rows
        eff_items = item_count if item_count is not None else min(profile["recommended_items"], max_rows)
        eff_items = max(1, int(eff_items))
        unit_inner_w = max(90.0, (right_w - profile["gap"] * max(0, max_cols - 1)) / max(1, max_cols) - 12.0)
    elif archetype == "chart_canvas":
        plot_w = max(180.0, eff_w - profile["pad_x"] - 24.0)
        max_at_slot = max(profile["min_items"], min(profile["max_items_cap"], int(plot_w // profile["min_item_w"])))
        eff_items = item_count if item_count is not None else min(profile["recommended_items"], max_at_slot)
        eff_items = max(1, int(eff_items))
        unit_inner_w = max(64.0, plot_w / max(1, eff_items) - 8.0)
    else:
        # Horizontal tracks / matrices / topologies
        max_at_slot = max(
            profile["min_items"],
            min(
                profile["max_items_cap"],
                int((eff_w + profile["gap"]) // (profile["min_item_w"] + profile["gap"])),
            ),
        )
        eff_items = item_count if item_count is not None else min(profile["recommended_items"], max_at_slot)
        eff_items = max(1, int(eff_items))
        cols = min(eff_items, 4) if archetype in {"topology_canvas", "editorial_full"} else eff_items
        unit_inner_w = max(95.0, (eff_w - profile["gap"] * max(0, cols - 1)) / max(1, cols) - profile["pad_x"])

    title_budget = _chars_for_width(eff_w - 32.0, TITLE_FONT_PX, bold=True)
    label_budget = _chars_for_width(unit_inner_w, LABEL_FONT_PX, bold=True)
    body_budget = _chars_for_width(unit_inner_w, BODY_FONT_PX, bold=False)
    body_budget["max_lines"] = profile["max_body_lines"]
    body_budget["total_zh_chars_per_item"] = body_budget["zh_chars"] * profile["max_body_lines"]
    body_budget["total_en_chars_per_item"] = body_budget["en_chars"] * profile["max_body_lines"]

    split_table = {}
    for preset_name, pw, ph in STANDARD_SLOTS:
        v, _ = _verdict(pw, ph, profile)
        split_table[preset_name] = v

    spec = UI_BLOCKS[clean]
    result = {
        "id": f"ui.{clean}",
        "block_id": clean,
        "label": spec["label"],
        "group": spec["group"],
        "archetype": archetype,
        "slot_width_px": round(eff_w, 1),
        "slot_height_px": round(eff_h, 1),
        "focus_role": focus_role,
        "min_comfortable_width_px": profile["min_comfortable_w"],
        "min_tight_width_px": profile["min_tight_w"],
        "min_comfortable_height_px": profile["min_comfortable_h"],
        "fit_verdict": verdict,
        "fit_reason": reason,
        "item_bounds": {
            "min_items": profile["min_items"],
            "recommended_items": min(profile["recommended_items"], max_at_slot),
            "max_items_at_slot": max_at_slot,
            "evaluated_items": eff_items,
            "estimated_unit_inner_width_px": round(unit_inner_w, 1),
        },
        "field_char_budgets": {
            "block_title_single_line": title_budget,
            "item_label_single_line": label_budget,
            "item_body_per_line": body_budget,
        },
        "split_suitability": split_table,
        "page_copy_budget": {
            "language": language,
            "recommended_page_max": RECOMMENDED_MAX if language != "en" else EN_RECOMMENDED_MAX_WORDS,
            "unit": "chars" if language != "en" else "words",
        },
        "required_fields": list(spec["required"]),
        "authoring_tip": profile["tip"],
    }
    if chart_asset:
        result["chart_asset"] = chart_asset
    return result


def plan_slide_capacity(
    block_ids: list[str],
    *,
    mode: str = "split",
    ratios: list[float] | None = None,
    has_header: bool = True,
    has_footer: bool = True,
    column_gap: float = DEFAULT_COLUMN_GAP,
    row_gap: float = DEFAULT_PAGE_GAP,
    language: str = "zh",
) -> dict:
    """Preview exact per-slot widths, fit verdicts, and copy budget split for 1..4 blocks on a slide."""
    if not block_ids or len(block_ids) > 4:
        raise TemplateInputError("plan_slide_capacity requires 1..4 block IDs")
    if mode not in {"split", "stack", "single"}:
        raise TemplateInputError(f"unsupported layout mode {mode!r}; expected split, stack, or single")
    if mode == "single" and len(block_ids) != 1:
        raise TemplateInputError("single mode requires exactly 1 block ID")
    if mode == "split":
        eff_ratios = ratios if ratios is not None else [1.0] * len(block_ids)
        if len(eff_ratios) != len(block_ids):
            raise TemplateInputError("split ratios length must match block count")
    else:
        eff_ratios = None

    slots = []
    avoid_blocks = []
    tight_blocks = []
    total_page_budget = RECOMMENDED_MAX if language != "en" else EN_RECOMMENDED_MAX_WORDS
    # Reserve ~35 chars (zh) or ~22 words (en) for slide_header title + subtitle
    body_copy_pool = max(80, total_page_budget - (35 if language != "en" else 22))
    weights = eff_ratios if eff_ratios else [1.0] * len(block_ids)
    weight_sum = float(sum(weights))

    for idx, bid in enumerate(block_ids):
        if mode == "split":
            sw, sh = slot_geometry(
                has_header=has_header, has_footer=has_footer,
                split_ratios=eff_ratios, slot_index=idx, column_gap=column_gap,
            )
        elif mode == "stack":
            sw, sh = slot_geometry(
                has_header=has_header, has_footer=has_footer,
                stack_count=len(block_ids), row_gap=row_gap,
            )
        else:
            sw, sh = slot_geometry(has_header=has_header, has_footer=has_footer)
        cap = block_capacity(bid, slot_width=sw, slot_height=sh, language=language)
        cap["slot_index"] = idx
        cap["suggested_copy_share"] = int(round(body_copy_pool * (weights[idx] / weight_sum)))
        slots.append(cap)
        if cap["fit_verdict"] == "avoid":
            avoid_blocks.append(cap["id"])
        elif cap["fit_verdict"] == "tight":
            tight_blocks.append(cap["id"])

    overall = "avoid" if avoid_blocks else ("tight" if tight_blocks else "comfortable")
    recommendation = (
        f"Avoid current {mode} for {', '.join(avoid_blocks)}: widen their slot ratio, switch to stack, or split across 2 slides."
        if avoid_blocks
        else (
            f"Tight fit for {', '.join(tight_blocks)}: stay strictly within item_label_single_line and suggested_copy_share."
            if tight_blocks
            else "All blocks fit comfortably within target slot dimensions."
        )
    )
    return {
        "mode": mode,
        "ratios": eff_ratios,
        "overall_fit": overall,
        "avoid_blocks": avoid_blocks,
        "tight_blocks": tight_blocks,
        "page_copy_budget_limit": total_page_budget,
        "header_copy_reserve": total_page_budget - body_copy_pool,
        "recommendation": recommendation,
        "slots": slots,
    }


def error_fix_hint(
    error_text: str,
    *,
    block_id: str | None = None,
    slot_width: float | None = None,
    slot_height: float | None = None,
    diagnostic: dict | None = None,
) -> dict:
    """Attach concrete, machine-readable repair guidance to a preflight/expansion error."""
    msg = str(error_text or "")
    hint: dict = {}
    if block_id:
        clean = str(block_id).removeprefix("ui.")
        if clean in UI_BLOCKS:
            sw = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
            sh = float(slot_height) if isinstance(slot_height, (int, float)) else 496.0
            cap = block_capacity(clean, slot_width=sw, slot_height=sh)
            hint["block_id"] = f"ui.{clean}"
            hint["slot_width_px"] = cap["slot_width_px"]
            hint["slot_height_px"] = cap["slot_height_px"]
            hint["fit_verdict"] = cap["fit_verdict"]
            hint["item_label_zh_budget"] = cap["field_char_budgets"]["item_label_single_line"]["zh_chars"]
            hint["max_items_at_slot"] = cap["item_bounds"]["max_items_at_slot"]
            if "missing required field" in msg:
                hint["required_fields"] = cap["required_fields"]
                hint["action"] = "add_required_field"
                return hint

    diag = diagnostic if isinstance(diagnostic, dict) else {}
    overflow_px = diag.get("overflow_px")
    if isinstance(overflow_px, (int, float)) and overflow_px > 0:
        hint["overflow_px"] = round(float(overflow_px), 1)
        hint["axis"] = diag.get("axis")
        if diag.get("axis") == "y":
            lines_over = max(1, int(math.ceil(float(overflow_px) / 20.0)))
            hint["estimated_lines_to_trim"] = lines_over
            hint["action"] = "shorten_text_or_reduce_items_or_split_slide"
        elif diag.get("axis") == "x":
            zh_over = max(1, int(math.ceil(float(overflow_px) / 13.5)))
            hint["estimated_zh_chars_to_trim"] = zh_over
            hint["action"] = "shorten_label_or_widen_slot"
        return hint

    need_h = re.search(r"need\s+(\d+(?:\.\d+)?)px\s+height", msg)
    if need_h:
        hint["required_height_px"] = float(need_h.group(1))
        hint["action"] = "reduce_rows_or_increase_slot_height_or_split_slide"
        return hint
    if "insufficient space" in msg or "exceeds its allocated container" in msg:
        hint["action"] = "widen_slot_or_trim_labels_or_split_slide"
        return hint
    if "unknown ui_block" in msg:
        hint["action"] = "run_discover_to_pick_registered_block"
        return hint
    if "missing required field" in msg:
        hint["action"] = "add_required_field"
        return hint
    return hint
