"""Synthetic two-block fit prior. Use to order trials only. Always measure the result.

Reproduce with evaluation/tools/train_composition_fit.py (collect, then fit).
Targets are computed preflight and SVG text survival, not human judgements,
visual quality, factual accuracy, or an approval to skip validation.
"""
from __future__ import annotations

import math
from unicodedata import east_asian_width


# Fields, not example IDs or user vocabulary. Unseen components abstain.
_ROW_KEYS = {
    "status_track": "items", "chevron_flow": "stages", "process_flow": "nodes",
    "composition_bar": "parts", "gantt_roadmap": "tasks", "evidence_table": "rows",
    "decision_matrix": "rows", "step_sequence": "steps", "kpi_strip": "items",
    "risk_mitigation_rows": "rows", "hub_spoke": "spokes", "interval_timeline": "events",
    "pyramid_tiers": "tiers", "funnel_flow": "stages", "cycle_loop": "stages",
    "maturity_ladder": "levels",
}
_HORIZONTAL = frozenset(("status_track", "chevron_flow", "process_flow", "composition_bar",
                         "step_sequence", "kpi_strip", "interval_timeline", "maturity_ladder"))
# Approximate canvas requirements from presentation_ui_topologies.
_MIN_WIDTH = {"gantt_roadmap": 640, "chevron_flow": 640, "funnel_flow": 380}

# BEGIN GENERATED FIT
# Measured dataset SHA-256 9bc14a54bd8077d5021123de46a087f2c9dc980d0cf27a130f831f9bbb15f3aa
_WEIGHTS = {
    "bias": 2.8293437,
    "chevron_flow.count": -1.9564634,
    "chevron_flow.height": -0.0451062,
    "chevron_flow.length": 0.1184156,
    "chevron_flow.narrow": -1.5622635,
    "chevron_flow.presence": -0.8643319,
    "chevron_flow.stack": -0.5251945,
    "chevron_flow.wrap": -0.7032411,
    "composition_bar.count": 0.0413573,
    "composition_bar.height": 0.0195187,
    "composition_bar.length": 0.2785823,
    "composition_bar.narrow": 1.5496353,
    "composition_bar.presence": 2.3751061,
    "composition_bar.stack": 0.055993,
    "composition_bar.wrap": 1.6375489,
    "cycle_loop.count": -0.0138977,
    "cycle_loop.height": -2.1554602,
    "cycle_loop.length": -0.1745288,
    "cycle_loop.narrow": 0.635281,
    "cycle_loop.presence": 1.3944687,
    "cycle_loop.stack": -4.8081139,
    "decision_matrix.count": -1.8396226,
    "decision_matrix.height": -1.5842316,
    "decision_matrix.length": -1.3986381,
    "decision_matrix.narrow": -0.045035,
    "decision_matrix.presence": 1.1719137,
    "decision_matrix.stack": -1.6608995,
    "evidence_table.count": -0.2557165,
    "evidence_table.height": -1.7966596,
    "evidence_table.length": -0.8768916,
    "evidence_table.narrow": 1.2146329,
    "evidence_table.presence": 2.1130612,
    "evidence_table.stack": 0.4406653,
    "funnel_flow.count": 0.0111484,
    "funnel_flow.height": -1.3484511,
    "funnel_flow.length": -0.4953919,
    "funnel_flow.narrow": 1.1055162,
    "funnel_flow.presence": 1.7353184,
    "funnel_flow.stack": -1.4785092,
    "gantt_roadmap.count": -0.1781716,
    "gantt_roadmap.height": 0.2571076,
    "gantt_roadmap.length": -0.1501743,
    "gantt_roadmap.narrow": 0.0752112,
    "gantt_roadmap.presence": 1.1450879,
    "gantt_roadmap.stack": 0.9034986,
    "horizontal": -2.6696035,
    "hub_spoke.count": -1.3243227,
    "hub_spoke.height": -2.0609276,
    "hub_spoke.length": -0.7929186,
    "hub_spoke.narrow": -0.2349664,
    "hub_spoke.presence": 1.4080209,
    "hub_spoke.stack": -1.5698985,
    "interval_timeline.count": 0.0048179,
    "interval_timeline.height": 0.1623263,
    "interval_timeline.length": -0.5018951,
    "interval_timeline.narrow": 2.6122014,
    "interval_timeline.presence": 2.0027909,
    "interval_timeline.stack": 2.6026072,
    "interval_timeline.wrap": 1.3217914,
    "kpi_strip.count": -0.1908417,
    "kpi_strip.height": 0.1705197,
    "kpi_strip.length": 0.9391797,
    "kpi_strip.narrow": 0.6790001,
    "kpi_strip.presence": 2.0059924,
    "kpi_strip.stack": 4.3851494,
    "kpi_strip.wrap": -1.429202,
    "maturity_ladder.count": -1.757427,
    "maturity_ladder.height": -0.0847785,
    "maturity_ladder.length": -1.8081197,
    "maturity_ladder.narrow": -2.2345947,
    "maturity_ladder.presence": -0.8788649,
    "maturity_ladder.stack": -2.1909855,
    "maturity_ladder.wrap": -5.4018899,
    "process_flow.count": 0.2887965,
    "process_flow.height": 0.1072596,
    "process_flow.length": -0.0504747,
    "process_flow.narrow": 1.3481923,
    "process_flow.presence": 2.0377642,
    "process_flow.stack": 1.3122372,
    "process_flow.wrap": -0.5543924,
    "pyramid_tiers.count": 0.1487465,
    "pyramid_tiers.height": -2.3076222,
    "pyramid_tiers.length": -5.5654702,
    "pyramid_tiers.narrow": 0.3973637,
    "pyramid_tiers.presence": -0.60036,
    "pyramid_tiers.stack": -1.9996843,
    "risk_mitigation_rows.count": -2.3108989,
    "risk_mitigation_rows.height": -1.0749069,
    "risk_mitigation_rows.length": -1.8863451,
    "risk_mitigation_rows.narrow": -2.43024,
    "risk_mitigation_rows.presence": -1.228218,
    "risk_mitigation_rows.stack": -2.8710276,
    "stack": -3.9920321,
    "status_track.count": -0.1520827,
    "status_track.height": -0.3576871,
    "status_track.length": -1.0372162,
    "status_track.narrow": 1.4291039,
    "status_track.presence": 1.554386,
    "status_track.stack": -2.0625263,
    "status_track.wrap": 0.3223295,
    "step_sequence.count": -2.1460319,
    "step_sequence.height": 0.0826219,
    "step_sequence.length": -2.9248221,
    "step_sequence.narrow": -2.6261469,
    "step_sequence.presence": -2.9959833,
    "step_sequence.stack": 0.4227352,
    "step_sequence.wrap": -1.1678532,
    "under_min": -8.5605341,
    "vertical": -0.2596401
}
# END GENERATED FIT


def _number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("finite dimension required")
    return float(x)


def _label_units(row):
    if isinstance(row, list) and row:
        label = row[0]
    elif isinstance(row, dict):
        label = next((row[k] for k in ("label", "title", "name", "risk") if row.get(k)), "")
    else:
        raise ValueError("expected a component record")
    if not isinstance(label, str) or not label:
        raise ValueError("missing resolved label")
    return sum(1.0 if east_asian_width(c) in ("F", "W") else 0.55 for c in label)


def _child_load(child, width, height, stack):
    kind = child["block"].removeprefix("ui.")
    rows = child[_ROW_KEYS[kind]]
    if not isinstance(rows, list) or not 2 <= len(rows) <= 6:
        raise ValueError("out of scope")
    n = len(rows)
    label = max(_label_units(row) for row in rows)
    role = child.get("focus_role")
    width -= {"context": 28, "focal": 20, None: 0}[role]
    height -= {"context": 24, "focal": 20, None: 0}[role]
    if role and child.get("focus_tag"):
        height -= 28
    if width < 200 or height < 100:
        raise ValueError("unsupported slot")
    # Width and height stress are dimensionless. These are ranking features,
    # not canvas coordinates or substitutes for actual glyph measurement.
    across = kind in _HORIZONTAL and not (kind == "status_track" and width <= 560)
    width_floor = _MIN_WIDTH.get(kind, 300)
    if kind == "process_flow":
        gap = max(32, min(68, width * 0.055))
        width_floor = n * 98 + gap * (n - 1)
    nominal_w = (16 * label + 30) * (n if across else 1)
    nominal_h = 140 if across else 50 + 52 * n
    horizontal, vertical = max(width_floor, nominal_w) / width, nominal_h / height
    features = {
        "presence": 1.0,
        "stack": float(stack),
        "count": n - 4.0,
        "length": (label - 5.0) / 3.0,
        "narrow": (560 - width) / 200 if not stack else 0.0,
        "wrap": max(0.0, nominal_w / width - 0.8),
        "height": max(0.0, vertical - 0.6),
    }
    return kind, features, width < width_floor, horizontal, vertical


def composition_features(block, *, width=1180.0, height=480.0):
    """Return features for a resolved split/stack or None outside the fit domain."""
    try:
        w, h = _number(width), _number(height)
        if not (900 <= w <= 1400 and 350 <= h <= 650):
            return None
        layout = block.get("block") or block.get("type")
        items = block["items"]
        if layout not in ("split", "stack") or not isinstance(items, list) or len(items) != 2:
            return None
        stack = layout == "stack"
        if stack:
            gap = _number(block.get("gap", 12))
            widths = (w, w)
            h = (h - gap) / 2
        else:
            gap = _number(block.get("column_gap", block.get("gap", 28)))
            ratios = block.get("ratios", [1, 1])
            if not isinstance(ratios, (list, tuple)) or len(ratios) != 2:
                return None
            a, b = map(_number, ratios)
            if min(a, b) <= 0 or not math.isfinite(a + b):
                return None
            widths = tuple((w - gap) * (v / (a + b)) for v in (a, b))
        if not 0 <= gap <= 100:
            return None
        loads = [_child_load(child, slot, h, stack) for child, slot in zip(items, widths)]
        if loads[0][0] == loads[1][0]:
            return None
        features = {
            "bias": 1.0,
            "stack": float(stack),
            "under_min": float(any(load[2] for load in loads)),
            "horizontal": max(load[3] for load in loads),
            "vertical": max(load[4] for load in loads),
        }
        for kind, spec, *_ in loads:
            features.update({f"{kind}.{key}": value for key, value in spec.items()})
        return features
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None


def predict_composition_fit(block, *, width=1180.0, height=480.0) -> float | None:
    """Higher means measure earlier. None preserves the caller's original ordering."""
    if not _WEIGHTS:
        return None
    features = composition_features(block, width=width, height=height)
    if features is None:
        return None
    score = math.fsum(value * _WEIGHTS.get(key, 0.0) for key, value in features.items())
    return 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, score))))
