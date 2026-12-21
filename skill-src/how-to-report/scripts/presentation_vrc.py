"""Visual Representation Compiler (VRC) — Item 2 Cognitive Presentation Module.

Pure Python 3.10+ stdlib (zero third-party dependencies, `python -I` portable).

Implements four deterministic capabilities:
1. 12-Class Visual Task Ontology (VT01–VT12) explicitly separating commonly
   conflated relation families:
   - `VT08_FLOW`       (volume / budget / throughput / funnel flow & drop-off)
   - `VT09_PROCESS`    (chronological step / stage / role-handoff workflow)
   - `VT11_DEPENDENCY` (blocking prerequisite / critical path / causal DAG)
2. Cleveland–McGill perceptual encoding channel ranking for quantitative marks.
3. Draco-style hard & soft visual encoding constraints (`evaluate_draco_constraints`).
4. Cross-modal text-visual & causal-vs-correlation fidelity auditor
   (`audit_cross_modal_fidelity`), directly reinforcing Report Audit A8.
"""
from __future__ import annotations

import re
from typing import Any


# 1) Cleveland–McGill perceptual precision ranking (higher = more accurate quantitative judgment)
CLEVELAND_MCGILL_RANK: dict[str, dict[str, Any]] = {
    "position_common_scale": {"rank": 1, "precision_score": 1.00, "examples": ("bar", "column", "dot", "scatter", "line", "waterfall")},
    "position_unaligned": {"rank": 2, "precision_score": 0.88, "examples": ("small_multiples", "stacked_bar_base", "slope")},
    "length": {"rank": 3, "precision_score": 0.80, "examples": ("gantt_bar", "stacked_segment", "bullet", "interval_bar")},
    "direction_slope": {"rank": 4, "precision_score": 0.72, "examples": ("line_trend", "slope_chart", "sparkline")},
    "angle_arc": {"rank": 5, "precision_score": 0.64, "examples": ("donut", "pie", "gauge")},
    "area": {"rank": 6, "precision_score": 0.56, "examples": ("treemap", "bubble", "marimekko", "funnel_width")},
    "volume_curvature": {"rank": 7, "precision_score": 0.48, "examples": ("sankey_ribbon", "chord")},
    "color_saturation_hue": {"rank": 8, "precision_score": 0.40, "examples": ("heatmap", "choropleth", "status_badge")},
}

# 2) 12-Class Visual Task Ontology (explicitly distinguishing VT08 Flow / VT09 Process / VT11 Dependency)
VISUAL_TASK_ONTOLOGY: dict[str, dict[str, Any]] = {
    "VT01_COMPARISON": {
        "label": "类别与方案对比 (Categorical / Option Comparison)",
        "primary_channel": "position_common_scale",
        "preferred_blocks": ("ui.dimension_compare", "ui.option_cards", "ui.pros_cons_balance", "chart.bar", "chart.ordered-bar"),
        "forbidden_confusions": ("VT09_PROCESS", "VT11_DEPENDENCY"),
        "keywords": ("对比", "比较", "优劣", "方案比较", "横评", "排名", "compare", "comparison", "versus", "vs", "benchmark", "rank"),
        "causal_allowed": False,
    },
    "VT02_COMPOSITION": {
        "label": "构成拆解与桥接 (Part-to-Whole / Bridge Composition)",
        "primary_channel": "length",
        "preferred_blocks": ("ui.composition_bar", "ui.budget_bridge", "chart.waterfall", "chart.proportional-stacked-bar", "chart.marimekko"),
        "forbidden_confusions": ("VT03_TREND",),
        "keywords": ("占比", "构成", "结构拆解", "桥接", "瀑布", "增减构成", "份额", "breakdown", "composition", "share", "waterfall", "bridge"),
        "causal_allowed": False,
    },
    "VT03_TREND": {
        "label": "时间序列演进 (Time-Series Trend & Cadence)",
        "primary_channel": "direction_slope",
        "preferred_blocks": ("chart.line", "ui.interval_timeline", "ui.workstream_roadmap", "chart.area"),
        "forbidden_confusions": ("VT02_COMPOSITION",),
        "keywords": ("趋势", "走势", "同比", "环比", "季度变化", "月度变化", "演进", "历史变化", "trend", "trajectory", "over time", "yoy", "mom"),
        "causal_allowed": False,
    },
    "VT04_DISTRIBUTION": {
        "label": "分布离散与分位 (Distribution & Variance)",
        "primary_channel": "position_common_scale",
        "preferred_blocks": ("chart.histogram", "chart.boxplot", "chart.dot-strip-plot", "chart.violin-plot"),
        "forbidden_confusions": ("VT09_PROCESS",),
        "keywords": ("分布", "离散", "方差", "分位", "区间", "波动", "直方图", "distribution", "quantile", "variance", "spread", "histogram"),
        "causal_allowed": False,
    },
    "VT05_CORRELATION": {
        "label": "相关性与双维象限 (Correlation / Non-Causal Co-Variation)",
        "primary_channel": "position_common_scale",
        "preferred_blocks": ("ui.quadrant_matrix", "chart.scatterplot", "chart.bubble", "ui.value_matrix"),
        "forbidden_confusions": ("VT11_DEPENDENCY", "VT09_PROCESS"),
        "keywords": ("相关", "散点", "象限", "矩阵定位", "正交", "同期变化", "相关性", "correlation", "scatter", "quadrant", "2x2", "co-variation"),
        "causal_allowed": False,
    },
    "VT06_HIERARCHY": {
        "label": "层级包含与架构分层 (Hierarchy / Containment / Layered Architecture)",
        "primary_channel": "position_unaligned",
        "preferred_blocks": ("ui.architecture_frame", "ui.org_chart", "ui.mind_map", "ui.house_pillars", "ui.pyramid_tiers"),
        "forbidden_confusions": ("VT08_FLOW",),
        "keywords": ("层级", "分层", "包含", "架构", "组织结构", "模块拆分", "体系", "底座", "hierarchy", "layered", "architecture", "containment", "taxonomy"),
        "causal_allowed": False,
    },
    "VT07_SPATIAL_TOPOLOGY": {
        "label": "物理与网络空间拓扑 (Spatial / Physical / Bespoke Topology)",
        "primary_channel": "position_common_scale",
        "preferred_blocks": ("ui.custom_svg", "ui.entity_topology", "ui.hub_spoke"),
        "forbidden_confusions": ("VT10_EVIDENCE_MATRIX",),
        "keywords": ("拓扑", "物理", "部署架构", "dmz", "防火墙", "机房", "产线", "网络", "空间布局", "topology", "network", "deployment", "spatial", "schematic"),
        "causal_allowed": True,
    },
    "VT08_FLOW": {
        "label": "流量/资金/吞吐流转 (Throughput / Resource / Funnel Flow)",
        "primary_channel": "area",
        "preferred_blocks": ("chart.sankey", "ui.funnel_flow", "chart.chord", "chart.flow-map", "ui.vsm_flow"),
        "forbidden_confusions": ("VT09_PROCESS", "VT11_DEPENDENCY"),
        "keywords": ("漏斗", "转化率", "流失", "资金流", "流量分配", "吞吐", "资源流向", "桑基", "配额分配", "物料流", "成本去向", "funnel", "throughput", "conversion", "sankey", "resource flow", "allocation flow", "material flow"),
        "causal_allowed": False,
    },
    "VT09_PROCESS": {
        "label": "顺序步骤与跨部门流转 (Chronological Process / Swimlane / Sequence)",
        "primary_channel": "position_common_scale",
        "preferred_blocks": ("ui.step_sequence", "ui.swimlane_flow", "ui.process_flow", "ui.sequence_diagram", "ui.chevron_flow"),
        "forbidden_confusions": ("VT01_COMPARISON", "VT08_FLOW", "VT11_DEPENDENCY"),
        "keywords": ("流程", "步骤", "泳道", "审批流", "交接", "时序", "操作步骤", "闭环", "阶段推进", "workflow", "process", "swimlane", "step", "approval flow", "handoff"),
        "causal_allowed": False,
    },
    "VT10_EVIDENCE_MATRIX": {
        "label": "多维证据表与权责矩阵 (Structured Evidence Matrix / RACI / Scorecard)",
        "primary_channel": "position_unaligned",
        "preferred_blocks": ("ui.raci_matrix", "ui.evidence_table", "ui.decision_matrix", "table"),
        "forbidden_confusions": ("VT09_PROCESS",),
        "keywords": ("矩阵表", "raci", "权责", "评分卡", "清单表", "核查表", "台账", "明细表", "matrix", "scorecard", "table", "ledger", "checklist"),
        "causal_allowed": False,
    },
    "VT11_DEPENDENCY": {
        "label": "前置依赖与因果/关键路径 DAG (Prerequisite / Blocking Dependency / Causal DAG)",
        "primary_channel": "direction_slope",
        "preferred_blocks": ("ui.gantt_roadmap", "ui.fork_paths", "ui.decision_tree", "ui.fishbone_cause", "ui.causal_loop"),
        "forbidden_confusions": ("VT01_COMPARISON", "VT05_CORRELATION", "VT09_PROCESS"),
        "keywords": ("依赖", "前置条件", "阻塞", "关键路径", "因果", "根因", "触发条件", "决策树", "分岔", "dependency", "prerequisite", "blocking", "critical path", "causal", "root cause", "dag"),
        "causal_allowed": True,
    },
    "VT12_VERBATIM_CARRIER": {
        "label": "原样照搬表单/条款载体 (Verbatim Approval Form / Policy Template)",
        "primary_channel": "position_unaligned",
        "preferred_blocks": ("ui.form_template", "ui.stage_table_with_rules", "table"),
        "forbidden_confusions": ("VT09_PROCESS", "VT01_COMPARISON"),
        "keywords": ("申请表", "表单模板", "审批表", "照搬", "原文条款", "飞书审批", "原样保留", "form template", "verbatim", "approval form", "application form"),
        "causal_allowed": False,
    },
}

# Mapping common HTR block IDs -> primary visual task & Cleveland-McGill encoding channel
BLOCK_TO_VRC_META: dict[str, dict[str, Any]] = {
    "ui.comparison_matrix": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.option_cards": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.pros_cons": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.composition_bar": {"task": "VT02_COMPOSITION", "channel": "length"},
    "ui.waterfall_bridge": {"task": "VT02_COMPOSITION", "channel": "position_common_scale"},
    "ui.interval_timeline": {"task": "VT03_TREND", "channel": "position_common_scale"},
    "ui.milestone_roadmap": {"task": "VT03_TREND", "channel": "position_common_scale"},
    "ui.quadrant_matrix": {"task": "VT05_CORRELATION", "channel": "position_common_scale"},
    "ui.matrix_2x2": {"task": "VT05_CORRELATION", "channel": "position_common_scale"},
    "ui.layered_architecture": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.house_architecture": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.org_tree": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.pyramid_tiers": {"task": "VT06_HIERARCHY", "channel": "area"},
    "ui.custom_svg": {"task": "VT07_SPATIAL_TOPOLOGY", "channel": "position_common_scale"},
    "chart.sankey": {"task": "VT08_FLOW", "channel": "area"},
    "chart.chord": {"task": "VT08_FLOW", "channel": "volume_curvature"},
    "chart.flow-map": {"task": "VT08_FLOW", "channel": "length"},
    "ui.funnel_flow": {"task": "VT08_FLOW", "channel": "area"},
    "ui.vsm_flow": {"task": "VT08_FLOW", "channel": "length"},
    "ui.budget_bridge": {"task": "VT02_COMPOSITION", "channel": "position_common_scale"},
    "chart.waterfall": {"task": "VT02_COMPOSITION", "channel": "position_common_scale"},
    "ui.dimension_compare": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.pros_cons_balance": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.architecture_frame": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.house_pillars": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.org_chart": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.entity_topology": {"task": "VT07_SPATIAL_TOPOLOGY", "channel": "position_common_scale"},
    "ui.evidence_table": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.decision_matrix": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.fishbone_cause": {"task": "VT11_DEPENDENCY", "channel": "direction_slope"},
    "ui.causal_loop": {"task": "VT11_DEPENDENCY", "channel": "direction_slope"},
    "ui.funnel_conversion": {"task": "VT08_FLOW", "channel": "area"},
    "ui.step_sequence": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.swimlane_flow": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.process_flow": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.sequence_diagram": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.chevron_flow": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.porter_value_chain": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.raci_matrix": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.structured_table": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.gantt_roadmap": {"task": "VT11_DEPENDENCY", "channel": "length"},
    "ui.fork_paths": {"task": "VT11_DEPENDENCY", "channel": "direction_slope"},
    "ui.decision_tree": {"task": "VT11_DEPENDENCY", "channel": "direction_slope"},
    "ui.status_track": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.card_grid": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.workstream_roadmap": {"task": "VT03_TREND", "channel": "length"},
    "ui.mind_map": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.tree_diagram": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.onion_layers": {"task": "VT06_HIERARCHY", "channel": "area"},
    "ui.business_capability_map": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.cycle_loop": {"task": "VT09_PROCESS", "channel": "direction_slope"},
    "ui.state_transition": {"task": "VT09_PROCESS", "channel": "direction_slope"},
    "ui.service_blueprint": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.triage_flow": {"task": "VT11_DEPENDENCY", "channel": "position_common_scale"},
    "ui.decision_ask": {"task": "VT11_DEPENDENCY", "channel": "position_unaligned"},
    "ui.kpi_strip": {"task": "VT01_COMPARISON", "channel": "position_common_scale"},
    "ui.as_is_to_be": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.swot_grid": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.small_multiples": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.bridge_gap": {"task": "VT02_COMPOSITION", "channel": "length"},
    "ui.venn_overlap": {"task": "VT05_CORRELATION", "channel": "area"},
    "ui.value_matrix": {"task": "VT05_CORRELATION", "channel": "position_common_scale"},
    "ui.risk_heatmap": {"task": "VT05_CORRELATION", "channel": "color_saturation_hue"},
    "ui.relationship_matrix": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.risk_mitigation_rows": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.kanban_board": {"task": "VT09_PROCESS", "channel": "position_unaligned"},
    "ui.maturity_ladder": {"task": "VT03_TREND", "channel": "position_common_scale"},
    "ui.okr_cascade": {"task": "VT06_HIERARCHY", "channel": "position_unaligned"},
    "ui.hub_spoke": {"task": "VT07_SPATIAL_TOPOLOGY", "channel": "position_common_scale"},
    "ui.input_platform_output": {"task": "VT09_PROCESS", "channel": "position_common_scale"},
    "ui.annotated_figure": {"task": "VT07_SPATIAL_TOPOLOGY", "channel": "position_common_scale"},
    "ui.spot_card_grid": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.ft_chart": {"task": "VT01_COMPARISON", "channel": "position_common_scale"},
    "table": {"task": "VT10_EVIDENCE_MATRIX", "channel": "position_unaligned"},
    "ui.form_template": {"task": "VT12_VERBATIM_CARRIER", "channel": "position_unaligned"},
    "ui.kpi_strip": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
    "ui.kpi_cards": {"task": "VT01_COMPARISON", "channel": "position_unaligned"},
}

_CAUSAL_TEXT_RE = re.compile(
    r"(?:直接导致|引发|造成|驱动了|促使|决定了|因果关系|因为.{1,16}所以|causes?\b|caused by|drives?\b|directly leads? to|results? in)",
    re.I,
)
_CORRELATION_DISCLAIMER_RE = re.compile(
    r"(?:相关|伴随|同期|并行|未必因果|非因果|correlat|co-?occur|associat|not causal|non-causal)",
    re.I,
)
_UP_TEXT_RE = re.compile(r"(?:增长|上升|提升|提高|扩大|净增|同比\+|环比\+|increas|grew|growth|rose|up by|\+\d+%)", re.I)
_DOWN_TEXT_RE = re.compile(r"(?:下降|降低|减少|缩减|下滑|削减|净降|同比-|环比-|decreas|declin|drop|fell|down by|-\d+%)", re.I)


def classify_visual_task(intent_text: str, *, data_shape: str = "") -> dict[str, Any]:
    """Classify a slide intent into the 12-class Visual Task Ontology (VT01–VT12)."""
    text = f"{intent_text or ''} {data_shape or ''}".strip().casefold()
    scores: dict[str, float] = {}
    matched_terms: dict[str, list[str]] = {}
    for vt_id, spec in VISUAL_TASK_ONTOLOGY.items():
        sc = 0.0
        hits: list[str] = []
        for kw in spec["keywords"]:
            if kw.casefold() in text:
                sc += 2.0 if len(kw) >= 3 else 1.2
                hits.append(kw)
        if sc > 0:
            scores[vt_id] = round(sc, 3)
            matched_terms[vt_id] = hits

    # Explicit disambiguation for VT08 Flow vs VT09 Process vs VT11 Dependency
    if "VT12_VERBATIM_CARRIER" in scores and scores["VT12_VERBATIM_CARRIER"] >= 2.0:
        primary = "VT12_VERBATIM_CARRIER"
    elif scores:
        primary = max(scores.items(), key=lambda kv: (kv[1], kv[0]))[0]
    else:
        primary = "VT01_COMPARISON"

    spec = VISUAL_TASK_ONTOLOGY[primary]
    ch = spec["primary_channel"]
    ch_meta = CLEVELAND_MCGILL_RANK[ch]
    secondary = [k for k, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True) if k != primary][:2]
    return {
        "primary_task": primary,
        "label": spec["label"],
        "secondary_tasks": secondary,
        "matched_keywords": matched_terms.get(primary, []),
        "cleveland_mcgill_channel": ch,
        "cleveland_mcgill_rank": ch_meta["rank"],
        "cleveland_mcgill_precision": ch_meta["precision_score"],
        "preferred_blocks": list(spec["preferred_blocks"]),
        "forbidden_confusions": list(spec["forbidden_confusions"]),
        "causal_allowed": bool(spec["causal_allowed"]),
        "flow_process_dependency_guard": {
            "VT08_FLOW": "Use for conserved quantities, throughput, budget/resource split, or funnel drop-off.",
            "VT09_PROCESS": "Use for chronological steps, stage progression, or role-handoff workflows.",
            "VT11_DEPENDENCY": "Use for blocking prerequisites, critical-path DAGs, or verified causal/root-cause chains.",
        },
    }


def score_visual_encoding_channel(channel: str) -> dict[str, Any]:
    """Return Cleveland–McGill perceptual precision score for an encoding channel."""
    key = str(channel or "").strip().lower()
    if key in CLEVELAND_MCGILL_RANK:
        return {"channel": key, **CLEVELAND_MCGILL_RANK[key], "known": True}
    return {"channel": key, "rank": 9, "precision_score": 0.30, "examples": (), "known": False}


def evaluate_draco_constraints(
    *,
    visual_task: str,
    block_id: str,
    encoding_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate Draco-style hard and soft visual encoding constraints."""
    enc = encoding_spec or {}
    hard_violations: list[dict[str, Any]] = []
    soft_warnings: list[dict[str, Any]] = []

    vt_spec = VISUAL_TASK_ONTOLOGY.get(visual_task)
    blk_meta = BLOCK_TO_VRC_META.get(block_id)

    # Hard H1: Non-zero baseline on bar/column length encodings
    if enc.get("mark") in {"bar", "column"} and enc.get("zero_baseline") is False:
        hard_violations.append({
            "rule": "H1_NON_ZERO_BAR_BASELINE",
            "message": "Bar/column length encodings must start at zero baseline to avoid area/length distortion.",
        })

    # Hard H2: Part-to-whole composition sum integrity
    if enc.get("mark") in {"pie", "donut", "stacked_100"} and enc.get("parts_sum_to_whole") is False:
        hard_violations.append({
            "rule": "H2_SUM_100_COMPOSITION",
            "message": "Part-to-whole composition marks require mutually exclusive slices summing to 100%.",
        })

    # Hard H3: Dual-axis distortion ban unless explicitly justified
    if enc.get("dual_axis") is True and not enc.get("dual_axis_justified"):
        hard_violations.append({
            "rule": "H3_NO_DUAL_AXIS_DISTORTION",
            "message": "Dual Y-axes risk artificial correlation; use small multiples or indexed change instead.",
        })

    # Hard H4: Task-vs-block forbidden confusion (e.g., VT11 Dependency vs VT05 Correlation vs VT01 Comparison)
    if vt_spec and blk_meta:
        blk_task = blk_meta["task"]
        if blk_task in vt_spec["forbidden_confusions"]:
            hard_violations.append({
                "rule": "H4_TASK_RELATION_CONFUSION",
                "message": f"Task {visual_task} must not be encoded with {block_id} ({blk_task}); relation semantics diverge.",
            })

    # Hard H5: Verbatim carrier must preserve exact form/table structure
    if visual_task == "VT12_VERBATIM_CARRIER" and block_id not in {"ui.form_template", "ui.verbatim_card", "table", "ui.structured_table"}:
        hard_violations.append({
            "rule": "H5_VERBATIM_CARRIER_REQUIRED",
            "message": f"Verbatim form/policy material requires ui.form_template or table, not {block_id}.",
        })

    # Soft S1: Prefer higher Cleveland-McGill channel for quantitative comparisons
    if enc.get("channel") and visual_task in {"VT01_COMPARISON", "VT02_COMPOSITION", "VT03_TREND"}:
        ch_info = score_visual_encoding_channel(str(enc["channel"]))
        if ch_info["rank"] >= 5:
            soft_warnings.append({
                "rule": "S1_LOW_PERCEPTUAL_PRECISION_CHANNEL",
                "message": f"Encoding channel '{ch_info['channel']}' (rank {ch_info['rank']}) is less accurate than common-scale position or length.",
            })

    # Soft S2: Category cardinality cap
    cat_n = int(enc.get("category_count") or 0)
    if cat_n > 8 and enc.get("mark") in {"pie", "donut", "stacked_bar", "bar"}:
        soft_warnings.append({
            "rule": "S2_HIGH_CATEGORY_CARDINALITY",
            "message": f"Category count {cat_n} exceeds recommended visual scan limit (8); group tail items into 'Other' or use a ranked table.",
        })

    return {
        "valid": len(hard_violations) == 0,
        "hard_violations": hard_violations,
        "soft_warnings": soft_warnings,
    }


def _collect_page_text(page: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("title", "subtitle", "takeaway", "headline", "kicker", "summary"):
        val = page.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    for blk in page.get("blocks") or []:
        if not isinstance(blk, dict):
            continue
        for k in ("title", "label", "text", "summary", "takeaway", "caption", "subtitle"):
            v = blk.get(k)
            if isinstance(v, str) and v.strip():
                parts.append(v.strip())
    return " ".join(parts)


def _extract_series_direction(page: dict[str, Any]) -> tuple[str | None, list[float]]:
    """Inspect explicit numeric series in chart blocks (including ft_chart dict data) to detect start->end direction."""
    vals: list[float] = []
    for blk in _iter_semantic_blocks(page):
        if not isinstance(blk, dict):
            continue
        # Handle ft_chart structured dict `data`: {"series": [{"values": [...]}]} or {"values": [...]}
        data_obj = blk.get("data")
        if isinstance(data_obj, dict):
            candidates = []
            if isinstance(data_obj.get("values"), list):
                candidates.append(data_obj["values"])
            if isinstance(data_obj.get("series"), list):
                for s in data_obj["series"]:
                    if isinstance(s, dict) and isinstance(s.get("values"), list):
                        candidates.append(s["values"])
            for cand in candidates:
                nums = [float(x) for x in cand if isinstance(x, (int, float)) and not isinstance(x, bool)]
                if len(nums) >= 2:
                    vals = nums
                    break
            if vals:
                break
        for key in ("values", "series", "data", "points"):
            raw = blk.get(key)
            if isinstance(raw, list) and len(raw) >= 2:
                extracted: list[float] = []
                for item in raw:
                    if isinstance(item, (int, float)) and not isinstance(item, bool):
                        extracted.append(float(item))
                    elif isinstance(item, dict):
                        for nk in ("value", "y", "amount", "score"):
                            nv = item.get(nk)
                            if isinstance(nv, (int, float)) and not isinstance(nv, bool):
                                extracted.append(float(nv))
                                break
                if len(extracted) >= 2:
                    vals = extracted
                    break
        if vals:
            break
    if len(vals) < 2:
        return None, []
    delta = vals[-1] - vals[0]
    if abs(delta) <= 1e-9:
        return "flat", vals
    return ("up" if delta > 0 else "down"), vals


_VRC_CONTAINER_TYPES = frozenset({"stack", "split", "row", "column", "grid", "group", "ui.stack", "ui.split", "ui.row", "ui.column", "ui.grid"})


def normalize_vrc_block_id(raw_id: Any) -> str:
    """Normalize authored bare block names ('process_flow') to canonical 'ui.process_flow'."""
    bid = str(raw_id or "").strip()
    if not bid:
        return ""
    if bid in BLOCK_TO_VRC_META:
        return bid
    if not bid.startswith(("ui.", "ft.", "chart.", "design.", "recipe.")) and f"ui.{bid}" in BLOCK_TO_VRC_META:
        return f"ui.{bid}"
    if bid.startswith("ft.") and bid not in BLOCK_TO_VRC_META:
        return "ui.ft_chart"
    return bid


def _iter_semantic_blocks(node: Any) -> list[dict[str, Any]]:
    """Recursively yield all authored semantic blocks across top-level, split/stack items, children, and columns."""
    out: list[dict[str, Any]] = []

    def _walk(cur: Any) -> None:
        if isinstance(cur, list):
            for x in cur:
                _walk(x)
            return
        if not isinstance(cur, dict):
            return
        raw_t = str(cur.get("block") or cur.get("type") or "").strip()
        if raw_t in _VRC_CONTAINER_TYPES:
            for ck in ("items", "columns", "children", "blocks", "left", "right", "top", "bottom"):
                if ck in cur:
                    _walk(cur[ck])
            return
        if raw_t:
            out.append(cur)
        # Also descend into nested block lists inside compound containers
        for ck in ("columns", "children", "blocks"):
            if isinstance(cur.get(ck), list):
                _walk(cur[ck])
        if isinstance(cur.get("items"), list) and cur["items"] and all(
            isinstance(x, dict) and ("block" in x or "blocks" in x) for x in cur["items"]
        ):
            _walk(cur["items"])

    if isinstance(node, dict) and isinstance(node.get("blocks"), list):
        _walk(node["blocks"])
    elif isinstance(node, dict) and isinstance(node.get("layout"), dict):
        _walk(node["layout"])
    elif isinstance(node, list):
        _walk(node)
    return out


def audit_cross_modal_fidelity(page: dict[str, Any], *, facts: dict[str, Any] | None = None) -> dict[str, Any]:
    """Cross-modal text-visual & causal-vs-correlation consistency check (advisory).

    Recursively inspects authored semantic blocks (normalizing bare names like `process_flow`
    to `ui.process_flow` and recursing into `split`/`stack` `items`). Never reports `consistent`
    when zero visual tasks were detected — reports `not_assessed` instead.
    """
    del facts
    text = _collect_page_text(page)
    blocks = _iter_semantic_blocks(page)
    block_ids: list[str] = []
    detected_tasks: list[str] = []
    detected_blocks: list[dict[str, Any]] = []
    for blk in blocks:
        raw_bid = str(blk.get("block") or blk.get("type") or "").strip()
        # Handle ft_chart specific chart assets (asset='chart.bar' or legacy chart_type='bar')
        if raw_bid in {"ft_chart", "ui.ft_chart"}:
            raw_asset = str(blk.get("asset") or "").strip().lower()
            raw_ct = str(blk.get("chart_type") or "").strip().lower()
            cand = raw_asset if raw_asset.startswith("chart.") else (f"chart.{raw_asset}" if raw_asset else (f"chart.{raw_ct}" if raw_ct else ""))
            bid = cand if cand in BLOCK_TO_VRC_META else "ui.ft_chart"
        else:
            bid = normalize_vrc_block_id(raw_bid)
        if not bid:
            continue
        block_ids.append(bid)
        if bid in BLOCK_TO_VRC_META:
            task = BLOCK_TO_VRC_META[bid]["task"]
            detected_tasks.append(task)
            detected_blocks.append({
                "id": str(blk.get("id") or ""),
                "block": bid,
                "visual_task": task,
                "channel": BLOCK_TO_VRC_META[bid]["channel"],
                "_raw_block": blk,
            })

    findings: list[dict[str, Any]] = []
    has_causal_visual = any(VISUAL_TASK_ONTOLOGY[t]["causal_allowed"] for t in detected_tasks)

    # 1) Causal-overclaim vs non-causal visual / correlation check
    if _CAUSAL_TEXT_RE.search(text) and not _CORRELATION_DISCLAIMER_RE.search(text):
        if detected_tasks and not has_causal_visual:
            findings.append({
                "code": "causal_overclaim_on_non_causal_visual",
                "severity": "advisory",
                "tasks": sorted(set(detected_tasks)),
                "message": "Slide prose asserts causal causation while rendered visual encodes comparison/correlation/process without causal DAG evidence.",
            })

    # 2) Numeric direction mismatch between headline/prose and chart data series
    direction, series_vals = _extract_series_direction(page)
    if direction in {"up", "down"}:
        claims_up = bool(_UP_TEXT_RE.search(text))
        claims_down = bool(_DOWN_TEXT_RE.search(text))
        if direction == "down" and claims_up and not claims_down:
            findings.append({
                "code": "numeric_direction_mismatch",
                "severity": "advisory",
                "series_start": series_vals[0],
                "series_end": series_vals[-1],
                "message": "Slide text asserts increase/growth while embedded quantitative series trends downward.",
            })
        elif direction == "up" and claims_down and not claims_up:
            findings.append({
                "code": "numeric_direction_mismatch",
                "severity": "advisory",
                "series_start": series_vals[0],
                "series_end": series_vals[-1],
                "message": "Slide text asserts decline/reduction while embedded quantitative series trends upward.",
            })

    # 3) Draco visual-encoding & task-relation check (both explicit visual_task and inferred from slide text)
    declared_vt = str(page.get("visual_task") or "").strip().upper()
    inferred_vt_info = classify_visual_task(text) if text.strip() else None
    active_vt = declared_vt if declared_vt in VISUAL_TASK_ONTOLOGY else (
        inferred_vt_info["primary_task"] if (inferred_vt_info and inferred_vt_info.get("matched_keywords")) else ""
    )

    def _derive_encoding_spec(blk_entry: dict[str, Any]) -> dict[str, Any] | None:
        raw = blk_entry.get("_raw_block")
        if not isinstance(raw, dict):
            return None
        enc: dict[str, Any] = {"channel": blk_entry.get("channel")}
        raw_b = str(raw.get("block") or "").removeprefix("ui.")
        asset = str(raw.get("asset") or raw.get("chart_type") or "").lower()
        opts = raw.get("options") if isinstance(raw.get("options"), dict) else {}
        data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
        if raw_b == "ft_chart" or asset.startswith("chart."):
            if any(k in asset for k in ("bar", "column", "waterfall")):
                enc["mark"] = "stacked_bar" if "stack" in asset else "bar"
            elif any(k in asset for k in ("pie", "donut")):
                enc["mark"] = "pie"
            elif "line" in asset:
                enc["mark"] = "line"
            axis_min = opts.get("axis_min")
            if isinstance(axis_min, (int, float)) and axis_min > 0:
                enc["zero_baseline"] = False
            if opts.get("dual_axis") or "dual" in asset or "combo" in asset:
                enc["dual_axis"] = True
                if opts.get("dual_axis_justified") or (data.get("unit") and data.get("secondary_unit") and data.get("unit") != data.get("secondary_unit")):
                    enc["dual_axis_justified"] = True
            cats = data.get("categories") or data.get("labels") or data.get("slices") or []
            if isinstance(cats, list):
                enc["category_count"] = len(cats)
        return enc

    if active_vt in VISUAL_TASK_ONTOLOGY and detected_blocks:
        for bentry in detected_blocks:
            bid = bentry["block"]
            enc_spec = _derive_encoding_spec(bentry)
            draco = evaluate_draco_constraints(visual_task=active_vt, block_id=bid, encoding_spec=enc_spec)
            for hv in draco["hard_violations"]:
                # Only trigger H4/H5 automatically when explicitly declared or high-confidence lexical match
                if hv["rule"] in {"H4_TASK_RELATION_CONFUSION", "H5_VERBATIM_CARRIER_REQUIRED"} and not declared_vt:
                    if not (inferred_vt_info and len(inferred_vt_info.get("matched_keywords") or []) >= 2):
                        continue
                findings.append({
                    "code": hv["rule"].lower(),
                    "severity": "advisory",
                    "block_id": bid,
                    "visual_task": active_vt,
                    "declared_visual_task": declared_vt or None,
                    "message": hv["message"],
                })
            for sw in draco["soft_warnings"]:
                findings.append({
                    "code": sw["rule"].lower(),
                    "severity": "advisory",
                    "block_id": bid,
                    "visual_task": active_vt,
                    "message": sw["message"],
                })

    clean_detected_blocks = [{k: v for k, v in b.items() if k != "_raw_block"} for b in detected_blocks]

    if findings:
        vrc_status = "review_recommended"
    elif not detected_tasks:
        vrc_status = "not_assessed"
    else:
        vrc_status = "consistent"

    return {
        "advisory_only": True,
        "status": vrc_status,
        "inferred_visual_task": active_vt or None,
        "detected_visual_tasks": sorted(set(detected_tasks)),
        "detected_blocks": clean_detected_blocks,
        "findings": findings,
    }
