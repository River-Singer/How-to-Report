"""PLE-M06 Template Visual Fields (25/25) & UI Block Negative-Space Declarations (75/75).

Strictly ADVISORY-ONLY diagnostics (per architecture review §4.4):
- Never acts as a hard quality gate before 30-50 real slides of human false-positive review.
- Explicitly distinguishes intentional strategic whitespace (`reserved_negative_space`)
  from accidental crowding or blocked-zone intrusion (`placement_blocked`).
- Pure Python stdlib, deterministic, 100% SSOT-aligned with all 25 page templates
  and all 75 active UI blocks.
"""
from __future__ import annotations

import math
from typing import Any, Sequence


def _norm24(grid_4x6: Sequence[Sequence[float]]) -> tuple[float, ...]:
    flat = [max(0.0, float(v)) for row in grid_4x6 for v in row]
    if len(flat) != 24:
        raise ValueError(f"target_visual must have 4x6=24 cells, got {len(flat)}")
    s = sum(flat) or 1.0
    return tuple(round(v / s, 6) for v in flat)


# Reusable semantic 6x4 target density prototypes (row 0 = top header, rows 1-2 = body, row 3 = footer/base)
_DIST_CENTER_BALANCED = _norm24([
    [0.02, 0.04, 0.05, 0.05, 0.04, 0.02],
    [0.04, 0.09, 0.11, 0.11, 0.09, 0.04],
    [0.04, 0.09, 0.11, 0.11, 0.09, 0.04],
    [0.01, 0.02, 0.03, 0.03, 0.02, 0.01],
])
_DIST_LEFT_HEAVY = _norm24([
    [0.03, 0.05, 0.05, 0.03, 0.02, 0.01],
    [0.07, 0.13, 0.12, 0.07, 0.05, 0.02],
    [0.07, 0.13, 0.12, 0.07, 0.05, 0.02],
    [0.02, 0.03, 0.03, 0.02, 0.01, 0.01],
])
_DIST_RIGHT_HERO = _norm24([
    [0.02, 0.03, 0.03, 0.04, 0.04, 0.02],
    [0.04, 0.06, 0.07, 0.11, 0.12, 0.07],
    [0.04, 0.06, 0.07, 0.11, 0.12, 0.07],
    [0.01, 0.02, 0.02, 0.03, 0.03, 0.02],
])
_DIST_COVER_FOCAL = _norm24([
    [0.01, 0.02, 0.02, 0.02, 0.02, 0.01],
    [0.04, 0.12, 0.16, 0.12, 0.06, 0.02],
    [0.03, 0.08, 0.11, 0.08, 0.04, 0.02],
    [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
])
_DIST_CHAPTER_BAND = _norm24([
    [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
    [0.05, 0.12, 0.15, 0.14, 0.10, 0.04],
    [0.03, 0.06, 0.08, 0.07, 0.05, 0.02],
    [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
])
_DIST_KPI_TOP_HEAVY = _norm24([
    [0.03, 0.06, 0.07, 0.07, 0.06, 0.03],
    [0.06, 0.11, 0.12, 0.12, 0.11, 0.06],
    [0.02, 0.04, 0.05, 0.05, 0.04, 0.02],
    [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
])
_DIST_SPLIT_1_PLUS_3 = _norm24([
    [0.03, 0.05, 0.04, 0.04, 0.04, 0.02],
    [0.07, 0.11, 0.05, 0.09, 0.10, 0.05],
    [0.07, 0.11, 0.05, 0.09, 0.10, 0.05],
    [0.02, 0.03, 0.02, 0.03, 0.03, 0.02],
])
_DIST_BANDED_TIMELINE = _norm24([
    [0.02, 0.04, 0.05, 0.05, 0.04, 0.02],
    [0.06, 0.09, 0.10, 0.10, 0.09, 0.06],
    [0.05, 0.08, 0.09, 0.09, 0.08, 0.05],
    [0.02, 0.03, 0.03, 0.03, 0.03, 0.02],
])
_DIST_TABLE_ANNOTATION = _norm24([
    [0.02, 0.04, 0.05, 0.05, 0.03, 0.02],
    [0.06, 0.11, 0.12, 0.11, 0.06, 0.04],
    [0.06, 0.11, 0.12, 0.11, 0.06, 0.04],
    [0.02, 0.03, 0.03, 0.03, 0.02, 0.02],
])
_DIST_SPARSE_ENDING = _norm24([
    [0.01, 0.01, 0.02, 0.02, 0.01, 0.01],
    [0.02, 0.08, 0.15, 0.15, 0.08, 0.02],
    [0.02, 0.06, 0.12, 0.12, 0.06, 0.02],
    [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
])

# Standard chrome blocked regions in normalized [x, y, w, h] coordinates
_CHROME_TOP_RIGHT_LOGO = (0.86, 0.0, 0.14, 0.10)
_CHROME_BOTTOM_FOOTER = (0.0, 0.93, 1.0, 0.07)
_STD_BLOCKED = (_CHROME_TOP_RIGHT_LOGO, _CHROME_BOTTOM_FOOTER)


# All 25 active page templates (19 prototypes + 6 executive computed templates)
TEMPLATE_VISUAL_FIELDS: dict[str, dict[str, Any]] = {
    # --- 19 Prototype Page Templates ---
    "design.cover/arrow": {
        "composition_intent": "cover_focal_left_with_strategic_right_whitespace",
        "target_visual": _DIST_COVER_FOCAL,
        "reserved_negative_space": ((0.68, 0.15, 0.28, 0.72), (0.04, 0.78, 0.60, 0.14)),
        "placement_blocked": (_CHROME_TOP_RIGHT_LOGO,),
        "allows_strategic_whitespace": True,
    },
    "design.cover/split": {
        "composition_intent": "cover_split_left_title_right_accent",
        "target_visual": _DIST_LEFT_HEAVY,
        "reserved_negative_space": ((0.04, 0.78, 0.52, 0.14),),
        "placement_blocked": (_CHROME_TOP_RIGHT_LOGO,),
        "allows_strategic_whitespace": True,
    },
    "design.toc/grid6": {
        "composition_intent": "center_balanced_6_tile_agenda",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.0, 0.86, 1.0, 0.07),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.toc/list4": {
        "composition_intent": "left_aligned_4_item_agenda_with_right_breathing_space",
        "target_visual": _DIST_LEFT_HEAVY,
        "reserved_negative_space": ((0.64, 0.18, 0.32, 0.70),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.chapter/number": {
        "composition_intent": "chapter_divider_focal_numeral",
        "target_visual": _DIST_CHAPTER_BAND,
        "reserved_negative_space": ((0.04, 0.72, 0.92, 0.20), (0.65, 0.12, 0.31, 0.55)),
        "placement_blocked": (_CHROME_TOP_RIGHT_LOGO,),
        "allows_strategic_whitespace": True,
    },
    "design.chapter/band": {
        "composition_intent": "chapter_divider_horizontal_band",
        "target_visual": _DIST_CHAPTER_BAND,
        "reserved_negative_space": ((0.04, 0.12, 0.92, 0.18), (0.04, 0.72, 0.92, 0.20)),
        "placement_blocked": (_CHROME_TOP_RIGHT_LOGO,),
        "allows_strategic_whitespace": True,
    },
    "design.kpi/strip-4": {
        "composition_intent": "top_heavy_4_kpi_strip_with_clean_bottom_breathing",
        "target_visual": _DIST_KPI_TOP_HEAVY,
        "reserved_negative_space": ((0.04, 0.76, 0.92, 0.14),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.kpi/cards-3": {
        "composition_intent": "balanced_3_metric_cards",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.04, 0.80, 0.92, 0.10),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.parallel/columns-3": {
        "composition_intent": "center_balanced_3_columns",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.04, 0.84, 0.92, 0.08),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    "design.parallel/rows-3": {
        "composition_intent": "banded_3_horizontal_rows",
        "target_visual": _DIST_BANDED_TIMELINE,
        "reserved_negative_space": ((0.04, 0.86, 0.92, 0.06),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    "design.parallel/columns-2": {
        "composition_intent": "symmetric_2_column_comparison",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.47, 0.20, 0.06, 0.66),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    "design.parallel/grid-4": {
        "composition_intent": "symmetric_2x2_quadrant_grid",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.48, 0.20, 0.04, 0.68),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    "design.comparison/pairs-3": {
        "composition_intent": "paired_3_row_contrast",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.46, 0.20, 0.08, 0.68),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    "design.comparison/pairs-2": {
        "composition_intent": "paired_2_row_contrast",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.46, 0.22, 0.08, 0.62),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.image/hero-right": {
        "composition_intent": "left_narrative_right_hero_visual",
        "target_visual": _DIST_RIGHT_HERO,
        "reserved_negative_space": ((0.44, 0.18, 0.05, 0.70),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.image/gallery-3": {
        "composition_intent": "balanced_3_visual_gallery",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.04, 0.84, 0.92, 0.08),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.ending/thanks": {
        "composition_intent": "closing_sparse_focal_statement",
        "target_visual": _DIST_SPARSE_ENDING,
        "reserved_negative_space": ((0.04, 0.10, 0.92, 0.22), (0.04, 0.68, 0.92, 0.22)),
        "placement_blocked": (_CHROME_TOP_RIGHT_LOGO,),
        "allows_strategic_whitespace": True,
    },
    "design.ending/actions": {
        "composition_intent": "closing_next_steps_summary",
        "target_visual": _DIST_LEFT_HEAVY,
        "reserved_negative_space": ((0.04, 0.80, 0.92, 0.12),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.matrix/grid-4x3": {
        "composition_intent": "center_balanced_4x3_matrix",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.04, 0.86, 0.92, 0.06),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": False,
    },
    # --- 6 Executive Computed Body Page Templates (v0.37 Batch 2) ---
    "design.split/chart-left-insight-right": {
        "composition_intent": "left_heavy_chart_right_executive_insights",
        "target_visual": _DIST_LEFT_HEAVY,
        "reserved_negative_space": ((0.59, 0.18, 0.04, 0.72),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.split/asymmetric-1-plus-3": {
        "composition_intent": "asymmetric_left_anchor_plus_3_stacked_right",
        "target_visual": _DIST_SPLIT_1_PLUS_3,
        "reserved_negative_space": ((0.41, 0.18, 0.04, 0.72),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.table/annotated-focus": {
        "composition_intent": "left_structured_table_right_audit_callouts",
        "target_visual": _DIST_TABLE_ANNOTATION,
        "reserved_negative_space": ((0.65, 0.18, 0.04, 0.72),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.summary/exec-one-pager": {
        "composition_intent": "executive_one_pager_kpi_plus_2col_brief",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.04, 0.34, 0.92, 0.04),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.case/before-after-metric": {
        "composition_intent": "asymmetric_before_after_metric_impact",
        "target_visual": _DIST_CENTER_BALANCED,
        "reserved_negative_space": ((0.45, 0.22, 0.10, 0.62),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
    "design.timeline/roadmap-banded": {
        "composition_intent": "banded_phase_roadmap_with_gate_markers",
        "target_visual": _DIST_BANDED_TIMELINE,
        "reserved_negative_space": ((0.04, 0.85, 0.92, 0.07),),
        "placement_blocked": _STD_BLOCKED,
        "allows_strategic_whitespace": True,
    },
}


# All 71 active UI blocks: visual intent + intentional reserved negative space
_BLOCK_GROUP_DEFAULTS: dict[str, dict[str, Any]] = {
    "skeleton": {
        "visual_intent": "structural_framing_and_signposting",
        "target_whitespace_range": (0.35, 0.65),
        "reserved_negative_space": ((0.0, 0.0, 1.0, 0.10),),
        "allows_strategic_whitespace": True,
    },
    "diagram": {
        "visual_intent": "argument_and_flow_topology",
        "target_whitespace_range": (0.28, 0.55),
        "reserved_negative_space": ((0.02, 0.02, 0.96, 0.06),),
        "allows_strategic_whitespace": True,
    },
    "topology": {
        "visual_intent": "relational_graph_and_hierarchy",
        "target_whitespace_range": (0.30, 0.58),
        "reserved_negative_space": ((0.02, 0.02, 0.96, 0.06),),
        "allows_strategic_whitespace": True,
    },
    "activity": {
        "visual_intent": "temporal_schedule_and_workflow",
        "target_whitespace_range": (0.25, 0.50),
        "reserved_negative_space": ((0.02, 0.90, 0.96, 0.08),),
        "allows_strategic_whitespace": True,
    },
    "architecture": {
        "visual_intent": "layered_system_and_capability_structure",
        "target_whitespace_range": (0.24, 0.48),
        "reserved_negative_space": ((0.02, 0.02, 0.96, 0.05),),
        "allows_strategic_whitespace": False,
    },
    "budget": {
        "visual_intent": "structured_comparison_and_governance_table",
        "target_whitespace_range": (0.22, 0.48),
        "reserved_negative_space": ((0.02, 0.90, 0.96, 0.08),),
        "allows_strategic_whitespace": False,
    },
    "roadmap": {
        "visual_intent": "contrast_progression_and_decision_matrix",
        "target_whitespace_range": (0.26, 0.52),
        "reserved_negative_space": ((0.02, 0.90, 0.96, 0.08),),
        "allows_strategic_whitespace": True,
    },
}

_BLOCK_OVERRIDES: dict[str, dict[str, Any]] = {
    "organic_split_focus": {
        "visual_intent": "asymmetric_attention_shift_via_organic_s_divider",
        "target_whitespace_range": (0.34, 0.62),
        "reserved_negative_space": ((0.35, 0.12, 0.14, 0.78),),  # S-curve corridor must breathe
        "allows_strategic_whitespace": True,
    },
    "milestone_wave": {
        "visual_intent": "momentum_wave_and_inflection_points",
        "target_whitespace_range": (0.34, 0.60),
        "reserved_negative_space": ((0.04, 0.42, 0.92, 0.16),),
        "allows_strategic_whitespace": True,
    },
    "causal_loop": {
        "visual_intent": "reinforcing_and_balancing_feedback_flywheel",
        "target_whitespace_range": (0.38, 0.66),
        "reserved_negative_space": ((0.32, 0.28, 0.36, 0.44),),  # Center polarity core
        "allows_strategic_whitespace": True,
    },
    "callout_banner": {
        "visual_intent": "high_salience_executive_takeaway",
        "target_whitespace_range": (0.45, 0.75),
        "reserved_negative_space": ((0.0, 0.0, 1.0, 0.15),),
        "allows_strategic_whitespace": True,
    },
    "decision_ask": {
        "visual_intent": "focused_decision_gate_and_signoff",
        "target_whitespace_range": (0.35, 0.65),
        "reserved_negative_space": ((0.02, 0.85, 0.96, 0.12),),
        "allows_strategic_whitespace": True,
    },
    "raci_matrix": {
        "visual_intent": "accountability_matrix_with_legend_strip",
        "target_whitespace_range": (0.25, 0.55),
        "reserved_negative_space": ((0.02, 0.88, 0.96, 0.10),),
        "allows_strategic_whitespace": False,
    },
    "bpmn_gateway_flow": {
        "visual_intent": "orthogonal_astar_gateway_routing_corridors",
        "target_whitespace_range": (0.30, 0.58),
        "reserved_negative_space": ((0.02, 0.04, 0.96, 0.10), (0.02, 0.86, 0.96, 0.10)),
        "allows_strategic_whitespace": True,
    },
    "data_lineage_flow": {
        "visual_intent": "layered_many_to_many_bezier_lineage",
        "target_whitespace_range": (0.28, 0.55),
        "reserved_negative_space": ((0.22, 0.12, 0.08, 0.78), (0.50, 0.12, 0.08, 0.78), (0.76, 0.12, 0.08, 0.78)),
        "allows_strategic_whitespace": True,
    },
    "kpi_strip": {
        "visual_intent": "headline_kpi_anchor_strip",
        "target_whitespace_range": (0.38, 0.68),
        "reserved_negative_space": ((0.02, 0.82, 0.96, 0.14),),
        "allows_strategic_whitespace": True,
    },
    "ft_chart": {
        "visual_intent": "quantitative_data_visualization_with_axis_margins",
        "target_whitespace_range": (0.28, 0.58),
        "reserved_negative_space": ((0.0, 0.0, 0.10, 1.0), (0.0, 0.88, 1.0, 0.12)),
        "allows_strategic_whitespace": True,
    },
    "issue_tree": {
        "visual_intent": "mece_left_to_right_branching_tree",
        "target_whitespace_range": (0.28, 0.56),
        "reserved_negative_space": ((0.28, 0.10, 0.06, 0.82), (0.60, 0.10, 0.06, 0.82)),
        "allows_strategic_whitespace": True,
    },
    "executive_dashboard": {
        "visual_intent": "rag_kpi_and_escalation_cockpit",
        "target_whitespace_range": (0.22, 0.45),
        "reserved_negative_space": ((0.02, 0.30, 0.96, 0.04),),
        "allows_strategic_whitespace": False,
    },
    "governance_escalation": {
        "visual_intent": "tiered_sla_escalation_ladder",
        "target_whitespace_range": (0.28, 0.55),
        "reserved_negative_space": ((0.02, 0.88, 0.96, 0.10),),
        "allows_strategic_whitespace": True,
    },
    "editorial_split": {
        "visual_intent": "editorial_narrative_paired_with_bespoke_svg_illustration",
        "target_whitespace_range": (0.24, 0.52),
        "reserved_negative_space": ((0.47, 0.14, 0.06, 0.76),),
        "allows_strategic_whitespace": True,
    },
    "annotated_illustration": {
        "visual_intent": "clean_center_illustration_with_leader_callout_margins",
        "target_whitespace_range": (0.26, 0.56),
        "reserved_negative_space": ((0.25, 0.10, 0.06, 0.80), (0.69, 0.10, 0.06, 0.80)),
        "allows_strategic_whitespace": True,
    },
    "hero_backdrop": {
        "visual_intent": "full_bleed_atmospheric_svg_backdrop_with_wcag_scrim",
        "target_whitespace_range": (0.15, 0.55),
        "reserved_negative_space": ((0.54, 0.10, 0.42, 0.80),),
        "allows_strategic_whitespace": True,
    },
    "spot_card_grid": {
        "visual_intent": "uniform_editorial_cards_with_cohesive_spot_illustrations",
        "target_whitespace_range": (0.26, 0.54),
        "reserved_negative_space": ((0.02, 0.88, 0.96, 0.10),),
        "allows_strategic_whitespace": True,
    },
}


def build_block_visual_intents() -> dict[str, dict[str, Any]]:
    """Return complete visual_intent + reserved_negative_space map for all 75 active UI blocks."""
    import presentation_ui_blocks as pub

    out: dict[str, dict[str, Any]] = {}
    for bid, meta in sorted(pub.UI_BLOCKS.items()):
        grp = str(meta.get("group") or "diagram")
        base = dict(_BLOCK_GROUP_DEFAULTS.get(grp, _BLOCK_GROUP_DEFAULTS["diagram"]))
        if bid in _BLOCK_OVERRIDES:
            base.update(_BLOCK_OVERRIDES[bid])
        base["block_id"] = bid
        base["group"] = grp
        out[bid] = base
    return out


def compute_edt_grid_metrics(
    rectangles: Sequence[Sequence[float]],
    bounds: Sequence[float],
    *,
    grid_w: int = 24,
    grid_h: int = 14,
    reserved_negative_space: Sequence[Sequence[float]] = (),
    placement_blocked: Sequence[Sequence[float]] = (),
) -> dict[str, Any]:
    """Exact 2D Euclidean Distance Transform (EDT) on a 24x14 canvas grid + zone checks.

    Measures local crowding, empty breathing clearance, intentional strategic negative
    space preservation, and blocked-zone intrusion — strictly Advisory.
    """
    bx, by, bw, bh = [float(v) for v in bounds]
    bw = max(1e-9, bw)
    bh = max(1e-9, bh)
    cw = bw / grid_w
    ch = bh / grid_h

    occ = [[False] * grid_w for _ in range(grid_h)]
    for rect in rectangles:
        rx, ry, rw, rh = [float(v) for v in rect]
        if rw <= 0 or rh <= 0:
            continue
        x1 = max(0, int(math.floor((rx - bx) / cw)))
        x2 = min(grid_w - 1, int(math.floor((rx + rw - bx - 1e-6) / cw)))
        y1 = max(0, int(math.floor((ry - by) / ch)))
        y2 = min(grid_h - 1, int(math.floor((ry + rh - by - 1e-6) / ch)))
        for gy in range(y1, y2 + 1):
            for gx in range(x1, x2 + 1):
                occ[gy][gx] = True

    occ_cells = [(gx, gy) for gy in range(grid_h) for gx in range(grid_w) if occ[gy][gx]]
    total_cells = grid_w * grid_h
    if not occ_cells:
        edt_mean_px = round(math.hypot(bw, bh) * 0.5, 2)
        edt_max_px = round(math.hypot(bw, bh), 2)
        crowded_frac = 0.0
    else:
        dists: list[float] = []
        crowded = 0
        for gy in range(grid_h):
            for gx in range(grid_w):
                if occ[gy][gx]:
                    dists.append(0.0)
                    # Count occupied cell whose 4-neighbors are all occupied (dense interior core)
                    n_occ = sum(
                        1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= gx + dx < grid_w and 0 <= gy + dy < grid_h and occ[gy + dy][gx + dx]
                    )
                    if n_occ >= 4:
                        crowded += 1
                else:
                    best = min(math.hypot((gx - ox) * cw, (gy - oy) * ch) for ox, oy in occ_cells)
                    dists.append(best)
        edt_mean_px = round(sum(dists) / total_cells, 2)
        edt_max_px = round(max(dists), 2)
        crowded_frac = round(crowded / total_cells, 4)

    def _zone_occupancy(zones: Sequence[Sequence[float]]) -> float | None:
        if not zones:
            return None
        z_cells = 0
        z_occ = 0
        for zx, zy, zw, zh in zones:
            x1 = max(0, int(math.floor(zx * grid_w)))
            x2 = min(grid_w - 1, int(math.floor((zx + zw) * grid_w - 1e-6)))
            y1 = max(0, int(math.floor(zy * grid_h)))
            y2 = min(grid_h - 1, int(math.floor((zy + zh) * grid_h - 1e-6)))
            for gy in range(y1, y2 + 1):
                for gx in range(x1, x2 + 1):
                    z_cells += 1
                    if occ[gy][gx]:
                        z_occ += 1
        if z_cells == 0:
            return None
        return round(z_occ / z_cells, 4)

    res_occ = _zone_occupancy(reserved_negative_space)
    blk_occ = _zone_occupancy(placement_blocked)
    return {
        "grid_resolution": [grid_w, grid_h],
        "edt_mean_clearance_px": edt_mean_px,
        "edt_max_empty_distance_px": edt_max_px,
        "dense_core_fraction": crowded_frac,
        "strategic_whitespace_preserved_ratio": (round(1.0 - res_occ, 4) if res_occ is not None else None),
        "blocked_zone_intrusion_ratio": blk_occ,
    }


def _jsd_24(obs_bins: Sequence[float], ref_bins: Sequence[float]) -> float | None:
    os_sum = sum(obs_bins)
    if os_sum <= 1e-12:
        return None
    rs_sum = sum(ref_bins) or 1.0
    div = 0.0
    for o, r in zip(obs_bins, ref_bins):
        p = o / os_sum
        q = r / rs_sum
        m = 0.5 * (p + q)
        if p > 1e-12 and m > 1e-12:
            div += 0.5 * p * math.log2(p / m)
        if q > 1e-12 and m > 1e-12:
            div += 0.5 * q * math.log2(q / m)
    return round(div, 4)


def compute_template_visual_field_advisory(
    rectangles: Sequence[Sequence[float]],
    bounds: Sequence[float],
    obs_bins_24: Sequence[float],
    *,
    template_id: str | None = None,
    block_ids: Sequence[str] = (),
    block_instances: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute template-aware & per-instance block-aware EDT + JSD visual field Advisory telemetry."""
    bx, by, bw, bh = [float(v) for v in bounds]
    safe_bw = max(1e-9, bw)
    safe_bh = max(1e-9, bh)

    tpl_raw = str(template_id).strip() if template_id is not None else ""
    tpl = TEMPLATE_VISUAL_FIELDS.get(tpl_raw) if tpl_raw else None
    if tpl is not None:
        template_support_status = "supported"
    elif tpl_raw:
        template_support_status = "unknown"
    else:
        template_support_status = "undeclared"

    block_map = build_block_visual_intents()
    matched_blocks = [block_map[b.removeprefix("ui.")] for b in block_ids if b.removeprefix("ui.") in block_map]

    reserved_zones: list[Sequence[float]] = []
    blocked_zones: list[Sequence[float]] = []
    block_instance_zones: list[dict[str, Any]] = []
    allows_strategic_ws = False
    composition_intent = "unknown" if template_support_status == "unknown" else "generic_reip_prior"
    target_jsd = None

    if tpl is not None:
        composition_intent = tpl["composition_intent"]
        reserved_zones.extend(tpl.get("reserved_negative_space") or ())
        blocked_zones.extend(tpl.get("placement_blocked") or ())
        allows_strategic_ws = bool(tpl.get("allows_strategic_whitespace"))
        target_jsd = _jsd_24(obs_bins_24, tpl["target_visual"])

    if block_instances:
        seen_instance_blocks: list[str] = []
        for inst in block_instances:
            if not isinstance(inst, dict):
                continue
            bid_clean = str(inst.get("block_id") or "").removeprefix("ui.").strip()
            bm = block_map.get(bid_clean)
            if bm is None:
                continue
            seen_instance_blocks.append(bid_clean)
            if bm.get("allows_strategic_whitespace"):
                allows_strategic_ws = True
            frame = inst.get("frame")
            if isinstance(frame, (list, tuple)) and len(frame) == 4:
                ix, iy, iw, ih = [float(v) for v in frame]
                inst_norm_zones: list[list[float]] = []
                inst_px_zones: list[list[float]] = []
                for rx, ry, rw, rh in (bm.get("reserved_negative_space") or ()):
                    zx = ix + float(rx) * iw
                    zy = iy + float(ry) * ih
                    zw = float(rw) * iw
                    zh = float(rh) * ih
                    nx1 = max(0.0, min(1.0, (zx - bx) / safe_bw))
                    ny1 = max(0.0, min(1.0, (zy - by) / safe_bh))
                    nx2 = max(0.0, min(1.0, (zx + zw - bx) / safe_bw))
                    ny2 = max(0.0, min(1.0, (zy + zh - by) / safe_bh))
                    if nx2 > nx1 and ny2 > ny1:
                        nz = [round(nx1, 4), round(ny1, 4), round(nx2 - nx1, 4), round(ny2 - ny1, 4)]
                        reserved_zones.append(nz)
                        inst_norm_zones.append(nz)
                        inst_px_zones.append([round(zx, 2), round(zy, 2), round(zw, 2), round(zh, 2)])
                block_instance_zones.append({
                    "instance_id": str(inst.get("instance_id") or bid_clean),
                    "block_id": bid_clean,
                    "slot_frame_px": [round(ix, 2), round(iy, 2), round(iw, 2), round(ih, 2)],
                    "reserved_negative_space_px": inst_px_zones,
                    "reserved_negative_space_norm": inst_norm_zones,
                    "allows_strategic_whitespace": bool(bm.get("allows_strategic_whitespace")),
                })
            else:
                reserved_zones.extend(bm.get("reserved_negative_space") or ())
        if not matched_blocks and seen_instance_blocks:
            matched_blocks = [block_map[b] for b in seen_instance_blocks]
    else:
        for bm in matched_blocks:
            reserved_zones.extend(bm.get("reserved_negative_space") or ())
            if bm.get("allows_strategic_whitespace"):
                allows_strategic_ws = True

    edt = compute_edt_grid_metrics(
        rectangles,
        bounds,
        reserved_negative_space=reserved_zones,
        placement_blocked=blocked_zones,
    )
    notes: list[str] = []
    if template_support_status == "unknown":
        notes.append(
            f"Template {tpl_raw!r} is outside supported TEMPLATE_VISUAL_FIELDS; template_target_jsd is unknown (null) and only EDT/REIP spatial geometry is reported."
        )
    if edt["blocked_zone_intrusion_ratio"] is not None and edt["blocked_zone_intrusion_ratio"] > 0.15:
        notes.append(
            f"Advisory: {edt['blocked_zone_intrusion_ratio']:.0%} of placement_blocked chrome region overlaps content; verify logo/footer clearance."
        )
    if target_jsd is not None and target_jsd > 0.35 and not allows_strategic_ws:
        notes.append(
            f"Advisory: visual density JSD ({target_jsd:.3f}) deviates from {template_id} target intent ({composition_intent}); review intentional balance."
        )
    if allows_strategic_ws:
        notes.append("Strategic negative space is declared intentional for this template/block; whitespace is NOT penalized as waste.")

    return {
        "advisory_only": True,
        "hard_gate": False,
        "template_id": tpl_raw or None,
        "template_support_status": template_support_status,
        "matched_block_ids": [bm["block_id"] for bm in matched_blocks],
        "block_instance_zones": block_instance_zones,
        "reserved_zone_coordinate_mode": "instance_slot_transformed" if block_instance_zones else "block_type_normalized_fallback",
        "composition_intent": composition_intent,
        "allows_strategic_whitespace": allows_strategic_ws,
        "template_target_jsd": target_jsd,
        "edt": edt,
        "advisory_notes": notes,
    }
