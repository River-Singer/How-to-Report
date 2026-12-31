"""Registered, data-driven chart assets. Geometry is calculated inside the engine.

The FT vocabulary is a discovery taxonomy, not a renderer. Every executable
entry below selects an actual algorithm and validated data contract. Examples
are explicitly synthetic. Geographic or statistical algorithms not implemented
remain discoverable but cannot be instantiated.
"""
from __future__ import annotations

import copy
import difflib
import json
import math
import re
import statistics
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from itertools import combinations, pairwise

from presentation_chart_context import (
    CONTEXT_KEYS,
    chart_label_style,
    draw_note,
    reserve_note,
)
from report_ppt import SKILL_ROOT, TemplateInputError

VOCABULARY = SKILL_ROOT / "assets/design-system/visual-vocabulary.json"
VERSION = "0.1"
CATEGORY = {"diverging-bar", "diverging-stacked-bar", "spine", "surplus-deficit-filled-line",
    "ordered-bar", "ordered-column", "slope", "lollipop", "bump", "line", "column", "area",
    "seismogram", "streamgraph", "bar", "paired-column", "paired-bar", "marimekko", "column-line",
    "radar", "parallel-coordinates", "stacked-column-bar", "pie", "doughnut", "waterfall",
    "proportional-stacked-bar", "population-pyramid",
    "ordered-proportional-symbol", "proportional-symbol", "isotype", "grouped-symbol", "arc", "gridplot"}
XY = {"scatterplot", "connected-scatterplot", "bubble"}
SAMPLES = {"histogram", "boxplot", "violin-plot", "cumulative-curve", "frequency-polygons", "dot-strip-plot", "barcode-plot", "beeswarm"}
RANGES = {"dot-plot", "bullet", "fan-chart", "candlestick"}
# A reference requires a rendered axis in the supplied units. A rank,
# mirrored/normalised stack, centred river or area-only symbol has none.
_REFERENCE_CATEGORIES = frozenset({
    "bar", "ordered-bar", "paired-bar", "diverging-bar", "diverging-stacked-bar",
    "column", "ordered-column", "paired-column", "stacked-column-bar", "column-line",
    "line", "area", "surplus-deficit-filled-line", "seismogram", "slope", "lollipop",
    "parallel-coordinates",
})
MATRIX = {"xy-heatmap", "calendar-heatmap"}
TIMELINE = {"priestley-timeline", "circle-timeline", "vertical-timeline"}
HIERARCHY = {"treemap", "sunburst"}
GRAPH = {"network", "sankey", "chord"}
GEOGRAPHY = {"choropleth", "map-proportional-symbol", "flow-map", "equalised-cartogram", "scaled-cartogram", "dot-density"}
FIELD = {"contour-map", "map-heatmap"}
SETS = {"venn"}
VORONOI = {"voronoi"}
IMPLEMENTED = CATEGORY | XY | SAMPLES | RANGES | MATRIX | TIMELINE | HIERARCHY | GRAPH | GEOGRAPHY | FIELD | SETS | VORONOI
FAMILY_FIELDS = {
    "category": {"categories", "series"}, "xy": {"series"}, "samples": {"series"},
    "ranges": {"categories", "ranges"}, "matrix": {"x_labels", "y_labels", "values"},
    "timeline": {"rows"}, "hierarchy": {"paths", "values"}, "graph": {"nodes", "links"},
    "geography": {"regions", "coordinates"}, "field": {"x", "y", "values", "levels", "coordinates"},
    "sets": {"sets"}, "voronoi": {"sites", "bounds"},
}
COMMON_DATA = set(CONTEXT_KEYS)
OPTIONS = {
    "title", "note", "bins", "symbol_unit", "bandwidth",
    "show_values", "show_totals", "legend_position", "label_content",
    "number_format", "decimals", "highlight_categories", "highlight_tone",
    "show_gridlines", "x_label", "y_label", "center_label",
    "scenario", "favorable_direction", "chart_style", "axis_min", "axis_max",
}
USE = {
    "deviation": "比较相对零点或明确参考值的正负偏差。", "correlation": "观察变量共同变化，不能据此声称因果。",
    "ranking": "比较有序位置，保留同口径和并列关系。", "distribution": "观察真实样本的分布、范围及异常值。",
    "change-over-time": "显示有顺序的时间变化，保持期间与频率一致。", "magnitude": "在共同尺度下比较数量大小。",
    "part-to-whole": "展示同一整体内互斥且完整的组成。", "spatial": "使用真实地理边界、坐标和明确连接键。",
    "flow": "表达有定义的连接或守恒的数量流。",
}


_CHART_ALIASES = {
    "donut": "doughnut",
    "donut-chart": "doughnut",
    "ring": "doughnut",
    "pie-chart": "pie",
    "heatmap": "xy-heatmap",
    "matrix-heatmap": "xy-heatmap",
    "waffle": "gridplot",
    "waffle-chart": "gridplot",
    "stacked-column": "stacked-column-bar",
    "stacked-bar": "stacked-column-bar",
    "grouped-column": "paired-column",
    "grouped-bar": "paired-bar",
    "clustered-column": "paired-column",
    "clustered-bar": "paired-bar",
    "dumbbell": "dot-plot",
    "combo": "column-line",
    "bar-line": "column-line",
    "scatter": "scatterplot",
    "area-chart": "area",
    "line-chart": "line",
    "bar-chart": "bar",
    "column-chart": "column",
}


def _id(identifier):
    if not isinstance(identifier, str):
        raise TemplateInputError("chart asset ID must be text")
    raw = identifier.strip().removeprefix("chart.")
    return _CHART_ALIASES.get(raw.lower(), raw)


def _family(identifier):
    for name, values in (("category", CATEGORY), ("xy", XY), ("samples", SAMPLES), ("ranges", RANGES),
                         ("matrix", MATRIX), ("timeline", TIMELINE), ("hierarchy", HIERARCHY), ("graph", GRAPH),
                         ("geography", GEOGRAPHY), ("field", FIELD), ("sets", SETS), ("voronoi", VORONOI)):
        if identifier in values:
            return name
    return "unavailable"


def _num(value, where):
    try:
        finite = type(value) in (int, float) and math.isfinite(value)
    except OverflowError as exc:
        raise TemplateInputError(f"{where}: value exceeds the supported numeric range") from exc
    if not finite:
        raise TemplateInputError(f"{where}: finite numeric value required")
    return float(value)


def _reference_kinds(identifier):
    kinds = ("target", "average", "median")
    if identifier in XY or identifier in _REFERENCE_CATEGORIES:
        return (*kinds, "linear_trend")
    return kinds if identifier in SAMPLES or identifier in RANGES else ()


def _validate_reference_axes(identifier, data, lines, options=None):
    kinds = _reference_kinds(identifier)
    opts = options or {}
    for i, line in enumerate(lines):
        where = f"chart reference_lines[{i}]: unsupported reference line"
        if line["kind"] not in kinds:
            raise TemplateInputError(
                f"{where} {line['kind']} on chart.{identifier}; select a chart with a matching value axis")
        if identifier == "column-line" and line.get("series") == "total" and opts.get("single_axis") is not True:
            raise TemplateInputError(f"{where} across two axes; select series 0 or 1")
        if identifier in SAMPLES and line["kind"] == "target":
            samples = [v for row in data["series"] for v in row["values"]]
            lo_b, hi_b = min(samples), max(samples)
            if identifier == "histogram":
                if "bin_edges" in opts and isinstance(opts["bin_edges"], list) and len(opts["bin_edges"]) >= 2:
                    lo_b = min(lo_b, float(opts["bin_edges"][0]))
                    hi_b = max(hi_b, float(opts["bin_edges"][-1]))
                if "axis_min" in opts:
                    lo_b = min(lo_b, float(opts["axis_min"]))
                if "axis_max" in opts:
                    hi_b = max(hi_b, float(opts["axis_max"]))
            if not lo_b <= line["value"] <= hi_b:
                raise TemplateInputError(
                    f"{where} outside the observed sample domain; retain the sample support or choose a comparison chart")


def _list(value, where, lower=1, upper=200):
    if not isinstance(value, list) or not lower <= len(value) <= upper:
        raise TemplateInputError(f"{where}: list size must be {lower}..{upper}")
    return value


def _label(value, where, max_len=60):
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        extra = f" (got {len(value)} chars)" if isinstance(value, str) else ""
        raise TemplateInputError(f"{where}: nonempty text of at most {max_len} characters required{extra}")
    return value


def _object(value, allowed, where, required=()):
    if not isinstance(value, dict):
        raise TemplateInputError(f"{where}: expected object with fields {sorted(allowed)}; required {sorted(required)}")
    extra = sorted(set(value) - allowed)
    missing = sorted(set(required) - set(value))
    if extra or missing:
        parts = []
        if extra:
            parts.append(f"unexpected={extra}")
        if missing:
            parts.append(f"missing={missing}")
        raise TemplateInputError(f"{where}: {', '.join(parts)}; expected fields {sorted(allowed)}; required {sorted(required)}")


@dataclass(frozen=True)
class _BridgeColumn:
    id: str
    label: str
    kind: str
    base: Decimal
    level: Decimal
    series: str | None = None
    segments: tuple = ()

    @property
    def amount(self):
        return _BRIDGE_DECIMALS.subtract(self.level, self.base)


# Up to 30 finite binary64-range inputs, including subnormal values expressed in decimal.
_BRIDGE_DECIMALS = Context(prec=650)


def _bridge_columns(data):
    """Resolve ordered waterfall changes, optional stacked segments, comparisons and span brackets."""
    steps = _list(data["steps"], "waterfall steps", 2, 30)
    columns = {}
    order = []
    level = Decimal(0)
    stacked = False
    seg_order = []
    seg_labels = {}
    seg_balances = {}
    _WF_KIND_ALIAS = {
        "initial": "start", "base": "start", "baseline": "start", "begin": "start",
        "change": "delta", "step": "delta", "diff": "delta", "increase": "delta", "decrease": "delta",
        "end": "total", "net": "total", "final": "total", "result": "total", "ending": "total",
        "sub": "subtotal", "intermediate": "subtotal",
    }
    for index, step in enumerate(steps):
        where = f"waterfall steps[{index}]"
        raw_kind = step.get("kind") if isinstance(step, dict) else None
        kind = _WF_KIND_ALIAS.get(str(raw_kind).strip().lower(), raw_kind) if isinstance(raw_kind, str) else raw_kind
        allowed = {"id", "label", "kind"}
        if kind == "start":
            allowed |= {"value", "segments"}
        elif kind == "delta":
            allowed |= {"value", "series", "series_label"}
        else:
            allowed |= {"value"}
        _object(step, allowed, where, {"id", "label", "kind"})
        key = _label(step["id"], where + ".id")
        label = _label(step["label"], where + ".label")
        if key in columns:
            raise TemplateInputError(f"{where}: duplicate waterfall step ID {key!r}")
        if kind not in ("start", "delta", "subtotal", "total"):
            raise TemplateInputError(f"{where}: unknown waterfall step kind")
        if (index == 0) != (kind == "start") or (index == len(steps) - 1) != (kind == "total"):
            raise TemplateInputError(f"{where}: start must be first and total must be last")
        base = level if kind == "delta" else Decimal(0)
        series_id = None
        col_segments = ()
        if kind == "start":
            if "segments" in step:
                raw_segs = _list(step["segments"], where + ".segments", 1, 8)
                stacked = True
                seg_total = Decimal(0)
                for s_idx, seg in enumerate(raw_segs):
                    sw = f"{where}.segments[{s_idx}]"
                    _object(seg, {"id", "label", "value"}, sw, {"id", "label", "value"})
                    sid = _label(seg["id"], sw + ".id")
                    slbl = _label(seg["label"], sw + ".label")
                    if sid in seg_balances:
                        raise TemplateInputError(f"{sw}: duplicate segment ID {sid!r}")
                    try:
                        sval = _num(seg["value"], sw + ".value")
                    except OverflowError as exc:
                        raise TemplateInputError(f"{sw}.value: finite numeric value required") from exc
                    if sval < 0:
                        raise TemplateInputError(f"{sw}.value: segment value must be nonnegative")
                    dval = Decimal(str(seg["value"]))
                    seg_order.append(sid)
                    seg_labels[sid] = slbl
                    seg_balances[sid] = dval
                    seg_total = _BRIDGE_DECIMALS.add(seg_total, dval)
                if "value" in step:
                    try:
                        _num(step["value"], where + ".value")
                    except OverflowError as exc:
                        raise TemplateInputError(f"{where}.value: finite numeric value required") from exc
                    if Decimal(str(step["value"])) != seg_total:
                        raise TemplateInputError(f"{where}: start value must equal sum of segments ({seg_total})")
                level = seg_total
                col_segments = tuple((sid, seg_labels[sid], seg_balances[sid]) for sid in seg_order if seg_balances[sid] > 0)
            else:
                value = step.get("value")
                try:
                    _num(value, where + ".value")
                except OverflowError as exc:
                    raise TemplateInputError(f"{where}.value: finite numeric value required") from exc
                level = Decimal(str(value))
        elif kind == "delta":
            value = step.get("value")
            try:
                _num(value, where + ".value")
            except OverflowError as exc:
                raise TemplateInputError(f"{where}.value: finite numeric value required") from exc
            dv = Decimal(str(value))
            level = _BRIDGE_DECIMALS.add(base, dv)
            if "series" in step:
                series_id = _label(step["series"], where + ".series")
                if stacked:
                    if series_id not in seg_balances:
                        seg_order.append(series_id)
                        seg_labels[series_id] = _label(step.get("series_label", series_id), where + ".series_label")
                        seg_balances[series_id] = Decimal(0)
                    seg_balances[series_id] = _BRIDGE_DECIMALS.add(seg_balances[series_id], dv)
                    if seg_balances[series_id] < 0:
                        raise TemplateInputError(f"{where}: segment {series_id!r} balance cannot be negative ({seg_balances[series_id]})")
            elif stacked:
                raise TemplateInputError(f"{where}: delta step requires 'series' when start declares stacked segments")
        else:
            if "value" in step:
                if kind != "total":
                    raise TemplateInputError(f"{where}: {kind} is computed from prior steps and cannot have a value")
                stated_v = Decimal(str(_num(step["value"], where + ".value")))
                tol = max(Decimal("0.5"), abs(level) * Decimal("0.02"))
                if abs(stated_v - level) > tol:
                    raise TemplateInputError(
                        f"{where}: {kind} value {stated_v} disagrees with running sum {level}; omit 'value' or fix step arithmetic"
                    )
            if stacked:
                col_segments = tuple((sid, seg_labels[sid], seg_balances[sid]) for sid in seg_order if seg_balances[sid] > 0)
        if not math.isfinite(float(level)):
            raise TemplateInputError(f"{where}: waterfall level exceeds the supported numeric range")
        columns[key] = _BridgeColumn(key, label, kind, base, level, series=series_id, segments=col_segments)
        order.append(key)

    comp_items = []
    if "comparison" in data:
        comp_items.append(("waterfall comparison", data["comparison"]))
    if "comparisons" in data:
        for idx, item in enumerate(_list(data["comparisons"], "waterfall comparisons", 1, 4)):
            comp_items.append((f"waterfall comparisons[{idx}]", item))
    for where, comparison in comp_items:
        _object(comparison, {"from", "to", "label"}, where, {"from", "to"})
        endpoints = [_label(comparison[k], where + "." + k) for k in ("from", "to")]
        if endpoints[0] == endpoints[1] or any(key not in columns for key in endpoints):
            raise TemplateInputError("waterfall comparison requires two distinct existing step IDs")
        if "label" in comparison:
            _label(comparison["label"], where + ".label")

    if "brackets" in data:
        pos_map = {k: i for i, k in enumerate(order)}
        for idx, br in enumerate(_list(data["brackets"], "waterfall brackets", 1, 4)):
            where = f"waterfall brackets[{idx}]"
            _object(br, {"id", "from", "to", "label"}, where, {"from", "to", "label"})
            if "id" in br:
                _label(br["id"], where + ".id")
            _label(br["label"], where + ".label")
            fid = _label(br["from"], where + ".from")
            tid = _label(br["to"], where + ".to")
            if fid not in pos_map or tid not in pos_map or pos_map[fid] > pos_map[tid]:
                raise TemplateInputError(f"{where}: requires existing step IDs with from <= to")
            span = [columns[k] for k in order[pos_map[fid]:pos_map[tid] + 1]]
            if any(c.kind != "delta" for c in span):
                raise TemplateInputError(f"{where}: bracket span may only cover delta steps")
    return columns


def compute_waterfall_model(data):
    """Return exact Decimal computed waterfall columns, stacked segments, comparisons and brackets."""
    columns = _bridge_columns(data)
    order = list(columns.keys())
    pos_map = {k: i for i, k in enumerate(order)}
    comps = []
    raw_comps = ([data["comparison"]] if "comparison" in data else []) + list(data.get("comparisons", []))
    for comp in raw_comps:
        src, dst = columns[comp["from"]], columns[comp["to"]]
        change = _BRIDGE_DECIMALS.subtract(dst.level, src.level)
        pct = (change * 100 / src.level) if src.level > 0 else None
        comps.append({"from": src.id, "to": dst.id, "label": comp.get("label"), "change": change, "percent": pct})
    brackets = []
    for br in data.get("brackets", []):
        span = [columns[k] for k in order[pos_map[br["from"]]:pos_map[br["to"]] + 1]]
        total = Decimal(0)
        for col in span:
            total = _BRIDGE_DECIMALS.add(total, col.amount)
        brackets.append({"id": br.get("id"), "from": br["from"], "to": br["to"],
                         "label": br["label"], "step_ids": [c.id for c in span], "total": total})
    return {"columns": columns, "comparisons": comps, "brackets": brackets}


ANNOTATABLE_CATEGORY = {
    "column", "ordered-column", "paired-column", "stacked-column-bar",
    "proportional-stacked-bar", "marimekko", "column-line", "line", "area",
    "slope", "bar", "ordered-bar", "diverging-bar", "lollipop",
}


def compute_chart_formulas(identifier, data):
    """Public verifiable Decimal/statistical formula evaluator for any registered chart."""
    from presentation_chart_thinkcell import validate_and_compute_formulas
    key = _id(identifier)
    return validate_and_compute_formulas(key, _family(key), data)


def _validate_category_annotations(identifier, data, cats, series):
    if "annotations" not in data:
        return
    anns = _list(data["annotations"], "chart annotations", 1, 4)
    cat_index = {c: i for i, c in enumerate(cats)}
    stack_total_ok = identifier in {"stacked-column-bar", "proportional-stacked-bar", "marimekko"}
    for idx, ann in enumerate(anns):
        where = f"chart annotations[{idx}]"
        kind = ann.get("type") if isinstance(ann, dict) else None
        if kind in {"diff", "pp_diff"}:
            _object(ann, {"type", "from", "to", "series", "label"}, where, {"type", "from", "to"})
        elif kind == "cagr":
            _object(ann, {"type", "from", "to", "periods", "series", "label"}, where, {"type", "from", "to", "periods"})
            if type(ann["periods"]) is not int or ann["periods"] < 1:
                raise TemplateInputError(f"{where}.periods: positive integer required")
        elif kind == "bracket":
            _object(ann, {"type", "from", "to", "series", "label", "agg"}, where, {"type", "from", "to", "label"})
            if ann.get("agg", "sum") not in {"sum", "mean"}:
                raise TemplateInputError(f"{where}.agg: expected 'sum' or 'mean'")
        else:
            raise TemplateInputError(f"{where}.type: expected 'diff', 'cagr', 'pp_diff' or 'bracket'")
        fcat = _label(ann["from"], where + ".from")
        tcat = _label(ann["to"], where + ".to")
        if fcat not in cat_index or tcat not in cat_index:
            raise TemplateInputError(f"{where}: requires existing categories")
        if kind != "bracket" and fcat == tcat:
            raise TemplateInputError(f"{where}: requires two distinct existing categories")
        if kind == "bracket" and cat_index[fcat] > cat_index[tcat]:
            raise TemplateInputError(f"{where}: bracket 'from' must not follow 'to'")
        if "label" in ann:
            _label(ann["label"], where + ".label")
        sref = ann.get("series", "total" if stack_total_ok else 0)
        if sref == "total":
            if not stack_total_ok:
                raise TemplateInputError(f"{where}.series: 'total' only applies to stacked-column-bar / proportional-stacked-bar / marimekko charts")
            v1 = sum(row["values"][cat_index[fcat]] for row in series)
            v2 = sum(row["values"][cat_index[tcat]] for row in series)
        elif type(sref) is int and 0 <= sref < len(series):
            v1 = series[sref]["values"][cat_index[fcat]]
            v2 = series[sref]["values"][cat_index[tcat]]
        else:
            raise TemplateInputError(f"{where}.series: expected valid series index 0..{len(series) - 1}")
        if kind == "cagr" and (v1 <= 0 or v2 <= 0):
            raise TemplateInputError(f"{where}: CAGR requires positive start and end values (got {v1}, {v2})")


def _validate(identifier, data, options):
    from presentation_chart_thinkcell import validate_and_compute_formulas, validate_and_compute_reference_lines
    family = _family(identifier)
    if family == "unavailable":
        raise TemplateInputError(f"chart.{identifier}: algorithm is not implemented; no placeholder output is generated")
    extras = {"points", "links", "metric_type"} if family == "geography" else ({"series_units"} if identifier == "column-line" else set())
    if identifier in ANNOTATABLE_CATEGORY:
        extras = set(extras) | {"annotations"}
    if family in {"category", "xy", "ranges", "samples"}:
        extras = set(extras) | {"reference_lines", "formulas"}
    if family == "xy":
        extras = set(extras) | {"point_labels"}
    if identifier == "sankey":
        extras = set(extras) | {"stage_labels"}
    bridge = identifier == "waterfall" and isinstance(data, dict) and "steps" in data
    required = {"steps"} if bridge else FAMILY_FIELDS[family]
    if bridge:
        extras = {"comparison", "comparisons", "brackets"}
        if "formulas" in data:
            raise TemplateInputError("chart formulas: unsupported for cumulative waterfall steps; select a series-based chart")
        if "reference_lines" in data:
            raise TemplateInputError("chart reference_lines: unsupported reference line on cumulative waterfall steps; select a series-based chart")
    _object(data, required | COMMON_DATA | extras, "chart data", required)
    if isinstance(options, dict):
        for field in ("formulas", "reference_lines"):
            if field in options:
                raise TemplateInputError(f"chart options.{field}: unsupported placement; submit {field} in chart data")
    _object(options, _option_fields(identifier), "chart options")
    for key in COMMON_DATA & data.keys():
        _label(data[key], key)
    for key in ("title", "x_label", "y_label", "center_label"):
        if key in options:
            _label(options[key], key)
    if "note" in options:
        _label(options["note"], "note", max_len=140)
    for key in ("bins", "symbol_unit", "bandwidth"):
        if key in options and _num(options[key], key) <= 0:
            raise TemplateInputError(f"{key} must be positive")
    if "bins" in options and (type(options["bins"]) is not int or options["bins"] > 30):
        raise TemplateInputError("bins must be an integer from 1 to 30")
    for bkey in ("show_values", "show_line_values", "show_totals", "show_gridlines", "show_percentages", "show_link_values", "sort_nodes", "single_axis"):
        if bkey in options and type(options[bkey]) is not bool:
            raise TemplateInputError(f"{bkey} must be boolean")
    if "color_mode" in options and options["color_mode"] not in {"source", "target", "semantic", "monochrome"}:
        raise TemplateInputError("color_mode must be source, target, semantic or monochrome")
    if "balance_mode" in options and options["balance_mode"] not in {"strict", "auto_residual"}:
        raise TemplateInputError("balance_mode must be strict or auto_residual")
    if "residual_label" in options:
        _label(options["residual_label"], "residual_label")
    if "ribbon_opacity" in options:
        rop = _num(options["ribbon_opacity"], "ribbon_opacity")
        if not (0.15 <= rop <= 0.85):
            raise TemplateInputError("ribbon_opacity must lie in [0.15, 0.85]")
    if "legend_position" in options and options["legend_position"] not in {"bottom", "top", "right", "direct", "none"}:
        raise TemplateInputError("legend_position must be bottom, top, right, direct or none")
    if "label_content" in options and options["label_content"] not in {"value", "percent", "both", "category_value"}:
        raise TemplateInputError("label_content must be value, percent, both or category_value")
    if "number_format" in options and options["number_format"] not in {"auto", "comma", "percent", "pp", "currency", "signed"}:
        raise TemplateInputError("number_format must be auto, comma, percent, pp, currency or signed")
    if "decimals" in options and (type(options["decimals"]) is not int or not 0 <= options["decimals"] <= 4):
        raise TemplateInputError("decimals must be integer 0..4")
    if "highlight_tone" in options and options["highlight_tone"] not in {"focus", "risk"}:
        raise TemplateInputError("highlight_tone must be focus or risk")
    if "scenario" in options and options["scenario"] not in {"actual", "plan", "forecast", "prior_actual"}:
        raise TemplateInputError("scenario must be actual, plan, forecast or prior_actual")
    if "favorable_direction" in options and options["favorable_direction"] not in {"higher", "lower", "target_band", "unknown"}:
        raise TemplateInputError("favorable_direction must be higher, lower, target_band or unknown")
    if "chart_style" in options and options["chart_style"] not in {"consulting_minimal", "finance_audit", "exec_highlight", "corporate_theme"}:
        raise TemplateInputError("chart_style must be consulting_minimal, finance_audit, exec_highlight or corporate_theme")
    if bridge:
        _bridge_columns(data)
        return copy.deepcopy(data), copy.deepcopy(options)
    if "axis_min" in options:
        _num(options["axis_min"], "axis_min")
    if "axis_max" in options:
        _num(options["axis_max"], "axis_max")
    if "axis_min" in options and "axis_max" in options and float(options["axis_min"]) >= float(options["axis_max"]):
        raise TemplateInputError("axis_min must be less than axis_max")
    for ax_k in ("x_axis_min", "x_axis_max", "y_axis_min", "y_axis_max"):
        if ax_k in options:
            _num(options[ax_k], ax_k)
    if "x_axis_min" in options and "x_axis_max" in options and float(options["x_axis_min"]) >= float(options["x_axis_max"]):
        raise TemplateInputError("x_axis_min must be less than x_axis_max")
    if "y_axis_min" in options and "y_axis_max" in options and float(options["y_axis_min"]) >= float(options["y_axis_max"]):
        raise TemplateInputError("y_axis_min must be less than y_axis_max")
    if "bin_edges" in options:
        edges = _list(options["bin_edges"], "bin_edges", 3, 31)
        vals_e = [_num(e, "bin_edges") for e in edges]
        if any(b <= a for a, b in zip(vals_e, vals_e[1:])):
            raise TemplateInputError("bin_edges must be strictly increasing numbers")
    if "x_scale" in options and options["x_scale"] not in {"linear", "log"}:
        raise TemplateInputError("x_scale must be 'linear' or 'log'")
    if "tick_count" in options and (type(options["tick_count"]) is not int or not 2 <= options["tick_count"] <= 12):
        raise TemplateInputError("tick_count must be integer 2..12")
    if "tick_format" in options and options["tick_format"] not in {"auto", "integer", "comma", "compact", "percent", "decimal1", "decimal2"}:
        raise TemplateInputError("tick_format must be auto, integer, comma, compact, percent, decimal1 or decimal2")
    if "density_overlay" in options:
        ov = options["density_overlay"]
        if not isinstance(ov, dict) or ov.get("kind") not in {"kde", "lognormal", "normal"}:
            raise TemplateInputError("density_overlay must be object with kind in {'kde', 'lognormal', 'normal'}")
        if "bandwidth" in ov:
            bw = _num(ov["bandwidth"], "density_overlay.bandwidth")
            if bw <= 0:
                raise TemplateInputError("density_overlay.bandwidth must be positive")
        if "stroke" in ov and (not isinstance(ov["stroke"], str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", ov["stroke"])):
            raise TemplateInputError("density_overlay.stroke must be #RRGGBB")
        if "label" in ov:
            _label(ov["label"], "density_overlay.label")
    if "highlight_categories" in options:
        hcs = _list(options["highlight_categories"], "highlight_categories", 1, 10)
        for hc in hcs:
            _label(hc, "highlight_category")
    if family in {"category", "ranges"}:
        cats = _list(data["categories"], "categories", upper=30)
        for c in cats:
            _label(c, "category")
        if len(set(cats)) != len(cats):
            raise TemplateInputError("category names must be unique")
    if family in {"category", "xy", "samples"}:
        series = _list(data["series"], "series", upper=6)
        for row in series:
            value_key = "points" if family == "xy" else "values"
            _object(row, {"name", value_key}, "series row", {"name", value_key})
            _label(row["name"], "series name")
            sample_cap = 25000 if identifier == "histogram" else 200
            values = _list(row[value_key], value_key, upper=sample_cap)
            if family == "category" and len(values) != len(cats):
                raise TemplateInputError("series length must equal category count")
            for value in values:
                if family == "xy":
                    point = _list(value, "point", 3 if identifier == "bubble" else 2, 3 if identifier == "bubble" else 2)
                    for n in point:
                        _num(n, "point")
                    if identifier == "bubble" and point[2] <= 0:
                        raise TemplateInputError("bubble size must be positive")
                else:
                    _num(value, "value")
        flat = [v for s in series for v in s.get("values", [])]
        if len({s["name"] for s in series}) != len(series):
            raise TemplateInputError("series names must be unique")
        nonnegative = {"pie", "doughnut", "spine", "population-pyramid", "stacked-column-bar", "proportional-stacked-bar",
                       "marimekko", "proportional-symbol", "ordered-proportional-symbol", "isotype", "grouped-symbol", "arc", "gridplot", "streamgraph", "area", "radar"}
        if identifier in nonnegative and (min(flat) < 0 or sum(flat) <= 0):
            raise TemplateInputError(f"{identifier} needs nonnegative values and a positive total")
        single = {"pie", "doughnut", "waterfall", "isotype", "grouped-symbol", "arc", "gridplot", "proportional-symbol", "ordered-proportional-symbol", "surplus-deficit-filled-line"}
        if identifier in single and len(series) != 1:
            raise TemplateInputError(f"{identifier} needs exactly one series")
        if identifier in {"spine", "population-pyramid", "paired-bar", "paired-column"} and len(series) != 2:
            raise TemplateInputError(f"{identifier} requires two series")
        if identifier == "column-line":
            if len(series) != 2 or len(_list(data.get("series_units"), "series_units", 2, 2)) != 2:
                raise TemplateInputError("column-line requires two series and explicit series_units for both axes")
            for unit in data["series_units"]:
                _label(unit, "series unit")
        if identifier == "slope" and len(cats) not in {2, 3}:
            raise TemplateInputError("slope requires two or three ordered categories")
        if identifier == "radar" and len(cats) < 3:
            raise TemplateInputError("radar requires at least three axes")
        if identifier in {"spine", "marimekko", "proportional-stacked-bar"} and any(sum(s["values"][i] for s in series) <= 0 for i in range(len(cats))):
            raise TemplateInputError("each normalized stack needs a positive total")
        if identifier in {"boxplot", "violin-plot"} and any(len(s["values"]) < 4 for s in series):
            raise TemplateInputError("distribution requires at least four real samples per series")
        if identifier in ANNOTATABLE_CATEGORY:
            _validate_category_annotations(identifier, data, cats, series)
    elif family == "ranges":
        ranges = _list(data["ranges"], "ranges", upper=30)
        if len(ranges) != len(cats):
            raise TemplateInputError("ranges must match categories")
        for row in ranges:
            required = {"low", "high", "open", "close"} if identifier == "candlestick" else {"low", "high", "value"}
            _object(row, required | {"target"}, "range", required)
            for key, value in row.items():
                _num(value, key)
            if row["low"] > row["high"] or any(not row["low"] <= row[k] <= row["high"] for k in required - {"low", "high"}):
                raise TemplateInputError("range values must lie between low and high")
    elif family == "matrix":
        xs, ys = _list(data["x_labels"], "x_labels", upper=31), _list(data["y_labels"], "y_labels", upper=12)
        for label in xs + ys:
            _label(label, "matrix label")
        if len(_list(data["values"], "matrix rows", upper=12)) != len(ys):
            raise TemplateInputError("matrix row count must match y_labels")
        for row in data["values"]:
            if len(_list(row, "matrix row", upper=31)) != len(xs):
                raise TemplateInputError("matrix column count must match x_labels")
            for value in row:
                _num(value, "matrix value")
        if identifier == "calendar-heatmap" and (len(xs) != 7 or xs != ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            raise TemplateInputError("calendar-heatmap columns must be Mon..Sun, rows are explicit weeks")
    elif family == "timeline":
        for row in _list(data["rows"], "timeline rows", upper=20):
            _object(row, {"label", "start", "end", "value"}, "timeline row", {"label", "start", "end", "value"})
            _label(row["label"], "row label")
            if _num(row["end"], "end") < _num(row["start"], "start") or _num(row["value"], "value") < 0:
                raise TemplateInputError("timeline end must not precede start and value must be nonnegative")
    elif family == "hierarchy":
        paths = _list(data["paths"], "paths", upper=40)
        if len(paths) != len(_list(data["values"], "values", upper=40)):
            raise TemplateInputError("hierarchy paths and values must match")
        for path, value in zip(paths, data["values"]):
            for label in _list(path, "path", upper=4):
                _label(label, "path label")
            if _num(value, "leaf value") <= 0:
                raise TemplateInputError("hierarchy leaf values must be positive")
        if len({tuple(p) for p in paths}) != len(paths) or any(a != b and a == b[:len(a)] for a in paths for b in paths):
            raise TemplateInputError("paths must be unique leaves, never both parent and child")
    elif family == "graph":
        sankey_tones = {"neutral", "primary", "positive", "negative", "warning", "muted"}
        node_allowed = {"id", "label", "stage", "tone", "group"} if identifier == "sankey" else {"id", "label"}
        link_allowed = {"source", "target", "value", "tone", "label"} if identifier == "sankey" else {"source", "target", "value"}
        nodes = _list(data["nodes"], "nodes", upper=20)
        for node in nodes:
            _object(node, node_allowed, "node", {"id", "label"})
            _label(node["id"], "node id")
            _label(node["label"], "node label")
            if "stage" in node:
                if type(node["stage"]) is not int or node["stage"] < 0 or node["stage"] > 10:
                    raise TemplateInputError("sankey node stage must be an integer in 0..10")
            if "tone" in node and node["tone"] not in sankey_tones:
                raise TemplateInputError(f"sankey node tone must be one of {sorted(sankey_tones)}")
            if "group" in node:
                _label(node["group"], "node group")
        ids = [n["id"] for n in nodes]
        if len(set(ids)) != len(ids):
            raise TemplateInputError("node IDs must be unique")
        for edge in _list(data["links"], "links", upper=80):
            _object(edge, link_allowed, "link", {"source", "target", "value"})
            if edge["source"] not in ids or edge["target"] not in ids or edge["source"] == edge["target"] or _num(edge["value"], "link value") <= 0:
                raise TemplateInputError("links require distinct existing endpoints and positive values")
            if "tone" in edge and edge["tone"] not in sankey_tones:
                raise TemplateInputError(f"sankey link tone must be one of {sorted(sankey_tones)}")
            if "label" in edge:
                _label(edge["label"], "link label")
        if identifier == "sankey" and "stage_labels" in data:
            for slbl in _list(data["stage_labels"], "stage_labels", 1, 12):
                _label(slbl, "stage_label")
        if any(not any(e["source"] == node or e["target"] == node for e in data["links"]) for node in ids):
            raise TemplateInputError("each graph node must participate in at least one link")
    elif family in {"geography", "field", "sets", "voronoi"}:
        _validate_special(identifier, data)
    if family == "xy" and "point_labels" in data:
        pl = _list(data["point_labels"], "point_labels", 1, 200)
        for lbl in pl:
            _label(lbl, "point_label")
    if family in {"category", "xy", "ranges", "samples"}:
        if "formulas" in data:
            validate_and_compute_formulas(identifier, family, data)
        if "reference_lines" in data:
            _validate_reference_axes(identifier, data, validate_and_compute_reference_lines(identifier, family, data), options=options)
    return copy.deepcopy(data), copy.deepcopy(options)


def _option_fields(identifier):
    if identifier == "waterfall":
        return {
            "title", "note", "chart_style", "legend_position",
            "show_values", "show_totals", "number_format", "decimals",
            "favorable_direction", "scenario",
        }
    fields = {
        "title", "note", "legend_position", "show_values", "show_totals",
        "label_content", "number_format", "decimals", "highlight_categories",
        "highlight_tone", "show_gridlines", "x_label", "y_label", "center_label",
        "scenario", "favorable_direction", "chart_style", "axis_min", "axis_max",
    }
    if identifier in {"histogram", "frequency-polygons"}: fields.add("bins")
    if identifier == "histogram":
        fields.update({"bin_edges", "x_scale", "density_overlay", "tick_count", "tick_format",
                       "x_axis_min", "x_axis_max", "y_axis_min", "y_axis_max"})
    if identifier == "column-line":
        fields.update({"single_axis", "show_line_values"})
    if identifier == "violin-plot": fields.add("bandwidth")
    if identifier in {"isotype", "grouped-symbol", "arc", "gridplot"}: fields.add("symbol_unit")
    if identifier == "sankey":
        fields.update({"color_mode", "show_percentages", "show_link_values", "balance_mode", "residual_label", "sort_nodes", "ribbon_opacity"})
    return fields


def _pair(value, where):
    return [_num(v, where) for v in _list(value, where, 2, 2)]


def _validate_special(key, data):
    family = _family(key)
    if family in {"geography", "field"} and data["coordinates"] not in {"planar", "lonlat"}:
        raise TemplateInputError("coordinates must be planar or lonlat; lonlat uses a local equirectangular projection")
    if family == "geography":
        regions = _list(data["regions"], "regions", 0 if key == "dot-density" else 1, 30)
        ids = []
        for region in regions:
            _object(region, {"id", "label", "boundary", "value"}, "region", {"id", "label", "boundary", "value"})
            ids.append(_label(region["id"], "region id")); _label(region["label"], "region label")
            boundary = [_pair(p, "boundary point") for p in _list(region["boundary"], "boundary", 3, 300)]
            if key in {"equalised-cartogram", "dot-density"}:
                # Preserve small areas at large offsets in the source plane.
                # Integer coordinates keep the quadratic edge check inexpensive.
                source = _tile_vertices(region["boundary"])
                area = abs(_polygon_area(source))
                scale = math.lcm(*(v.denominator for point in source for v in point))
                boundary = [(int(x * scale), int(y * scale)) for x, y in source]
            else:
                area = abs(_polygon_area(boundary))
            if area < 1e-12:
                raise TemplateInputError("region polygon must have positive area")
            _validate_polygon(boundary)
            if _num(region["value"], "region value") < 0:
                raise TemplateInputError("geographic values must be nonnegative")
        if len(set(ids)) != len(ids): raise TemplateInputError("region IDs must be unique")
        if key == "choropleth" and data.get("metric_type") not in {"rate", "ratio", "density"}:
            raise TemplateInputError("choropleth requires explicit metric_type rate, ratio or density; raw counts need proportional symbols")
        if key in {"map-proportional-symbol", "scaled-cartogram"} and sum(r["value"] for r in regions) <= 0:
            raise TemplateInputError("proportional geographic charts need positive total values")
        if key == "dot-density":
            for p in _list(data.get("points"), "observed event points", 1, 1000): _pair(p, "point")
        elif "points" in data: raise TemplateInputError("points applies only to dot-density")
        if key == "flow-map":
            for link in _list(data.get("links"), "map links", 1, 80):
                _object(link, {"source", "target", "value"}, "map link", {"source", "target", "value"})
                if link["source"] not in ids or link["target"] not in ids or link["source"] == link["target"] or _num(link["value"], "link value") <= 0:
                    raise TemplateInputError("map links require existing distinct region IDs and positive values")
        elif "links" in data: raise TemplateInputError("links applies only to flow-map")
        if key != "choropleth" and "metric_type" in data: raise TemplateInputError("metric_type applies only to choropleth")
    elif family == "field":
        for axis in ("x", "y"):
            coords = [_num(v, axis) for v in _list(data[axis], axis, 2, 40)]
            if any(a >= b for a,b in zip(coords,coords[1:])):
                raise TemplateInputError("field coordinates must be strictly increasing")
        if len(_list(data["values"], "field rows", 2, 40)) != len(data["y"]): raise TemplateInputError("field rows must match y")
        for row in data["values"]:
            if len(_list(row, "field columns", 2, 40)) != len(data["x"]): raise TemplateInputError("field columns must match x")
            for value in row: _num(value, "field value")
        levels = [_num(v, "level") for v in _list(data["levels"], "contour levels", 1, 10)]
        if levels != sorted(set(levels)): raise TemplateInputError("contour levels must be unique and increasing")
    elif family == "sets":
        sets = _list(data["sets"], "sets", 2, 3)
        for row in sets:
            _object(row, {"label", "members"}, "set", {"label", "members"}); _label(row["label"], "set label")
            members = _list(row["members"], "members", 0, 200)
            for member in members: _label(member, "member")
            if len(set(members)) != len(members): raise TemplateInputError("set members must be unique")
        if len({s["label"] for s in sets}) != len(sets): raise TemplateInputError("set labels must be unique")
    elif family == "voronoi":
        sites = _list(data["sites"], "sites", 2, 30)
        bounds = [_num(v, "bounds") for v in _list(data["bounds"], "bounds", 4, 4)]
        if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]: raise TemplateInputError("bounds must be [xmin,ymin,xmax,ymax]")
        coords = []
        for site in sites:
            _object(site, {"label", "point"}, "site", {"label", "point"}); _label(site["label"], "site label")
            x,y = _pair(site["point"], "site point"); coords.append((x,y))
            if not (bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]): raise TemplateInputError("site lies outside bounds")
        if len(set(coords)) != len(coords): raise TemplateInputError("Voronoi sites must be distinct")


def _polygon_area(points):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))/2


def _validate_polygon(points):
    polygon=points[:-1] if points[0]==points[-1] else points
    if len({tuple(p) for p in polygon})!=len(polygon):raise TemplateInputError("polygon vertices must be unique apart from an optional closing vertex")
    def orientation(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    edges=list(zip(polygon,polygon[1:]+polygon[:1]))
    for i,(a,b) in enumerate(edges):
        for j,(c,d) in enumerate(edges[i+1:],i+1):
            if j==i+1 or (i==0 and j==len(edges)-1):continue
            if orientation(a,b,c)*orientation(a,b,d)<0 and orientation(c,d,a)*orientation(c,d,b)<0:
                raise TemplateInputError("self-intersecting polygon boundaries are not supported")


def _example(identifier):
    family = _family(identifier)
    if identifier == "waterfall":
        data = {"unit": "万元", "scope": "示例数据", "steps": [
            {"id": "opening", "label": "期初费用", "kind": "start", "value": 5000},
            {"id": "management", "label": "管理层调整", "kind": "delta", "value": 0},
            {"id": "frontline", "label": "基层调整", "kind": "delta", "value": -1000},
            {"id": "existing", "label": "调整后小计", "kind": "subtotal"},
            {"id": "fee1", "label": "新增费用一", "kind": "delta", "value": 200},
            {"id": "fee2", "label": "新增费用二", "kind": "delta", "value": 150},
            {"id": "fee3", "label": "新增费用三", "kind": "delta", "value": 150},
            {"id": "closing", "label": "期末费用", "kind": "total"},
        ], "comparison": {"from": "opening", "to": "closing"}}
    elif family == "category":
        data = {"categories": ["A", "B", "C", "D"], "series": [{"name": "Observed", "values": [25, 40, 30, 55]}]}
        if identifier in {"paired-bar", "paired-column", "spine", "population-pyramid", "stacked-column-bar", "diverging-stacked-bar", "proportional-stacked-bar", "marimekko", "bump", "streamgraph"}:
            data["series"].append({"name": "Reference", "values": [35, 28, 45, 42]})
        if identifier == "column-line":
            data["series"].append({"name": "Rate", "values": [.2, .3, .4, .35]})
            data["series_units"] = ["units", "ratio"]
        if identifier == "slope":
            data = {"categories": ["Before", "After"], "series": [{"name": "A", "values": [25, 40]}, {"name": "B", "values": [45, 30]}]}
        if identifier in {"diverging-bar", "diverging-stacked-bar", "surplus-deficit-filled-line", "seismogram"}:
            data["series"][0]["values"] = [25, -10, 30, -15]
    elif family == "xy":
        data = {"series": [{"name": "A", "points": [[1, 2], [2, 4], [3, 3], [4, 6], [5, 5]]}]}
        if identifier == "bubble":
            data["series"][0]["points"] = [[1, 2, 10], [2, 4, 20], [3, 3, 35], [4, 6, 15]]
    elif family == "samples":
        data = {"series": [{"name": "A", "values": [2, 3, 3, 5, 6, 8, 8, 9, 10, 12]}, {"name": "B", "values": [4, 4, 6, 7, 8, 9, 10, 14]}]}
    elif family == "ranges":
        data = {"categories": ["A", "B", "C"], "ranges": [{"low": 10, "high": 40, "value": 25, "target": 30}, {"low": 20, "high": 55, "value": 40, "target": 45}, {"low": 30, "high": 70, "value": 50, "target": 55}]}
        if identifier == "candlestick":
            data["ranges"] = [{"low": 10, "high": 40, "open": 20, "close": 30}, {"low": 20, "high": 55, "open": 45, "close": 30}, {"low": 30, "high": 70, "open": 40, "close": 60}]
    elif family == "matrix":
        data = {"x_labels": ["A", "B", "C"], "y_labels": ["Group 1", "Group 2"], "values": [[2, 8, 4], [7, 3, 9]]}
        if identifier == "calendar-heatmap":
            data = {"x_labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "y_labels": ["Week 1", "Week 2"], "values": [[1, 3, 8, 5, 2, 0, 0], [2, 5, 4, 6, 3, 1, 0]]}
    elif family == "timeline":
        data = {"rows": [{"label": "A", "start": 0, "end": 4, "value": 10}, {"label": "B", "start": 2, "end": 8, "value": 20}, {"label": "C", "start": 6, "end": 10, "value": 15}]}
    elif family == "hierarchy":
        data = {"paths": [["North", "A"], ["North", "B"], ["South", "C"], ["South", "D"]], "values": [30, 20, 40, 10]}
    elif family == "graph":
        data = {"nodes": [{"id": c, "label": c} for c in "ABCD"], "links": [{"source": "A", "target": "B", "value": 30}, {"source": "A", "target": "C", "value": 20}, {"source": "B", "target": "D", "value": 30}, {"source": "C", "target": "D", "value": 20}]}
    elif family == "geography":
        data = {"coordinates": "planar", "regions": [{"id":label,"label":label,"boundary":[[x,y],[x+1,y],[x+1,y+1],[x,y+1]],"value":value} for label,x,y,value in [("A",0,0,.2),("B",1,0,.5),("C",0,1,.7),("D",1,1,.9)]]}
        if identifier == "choropleth": data["metric_type"] = "rate"
        if identifier == "flow-map": data["links"] = [{"source":"A","target":"D","value":30},{"source":"B","target":"C","value":10}]
        if identifier == "dot-density": data["points"] = [[.2,.3],[.4,.6],[.7,.3],[1.4,.2],[1.6,1.7]]
    elif family == "field":
        data = {"coordinates":"planar","x":[0,1,2,3],"y":[0,1,2,3],"values":[[1,2,3,2],[2,4,6,3],[3,5,7,4],[2,3,4,2]],"levels":[2.5,4.5,6.5]}
    elif family == "sets":
        data = {"sets":[{"label":"A","members":["1","2","3","4"]},{"label":"B","members":["3","4","5"]},{"label":"C","members":["4","5","6"]}]}
    elif family == "voronoi":
        data = {"bounds":[0,0,10,6],"sites":[{"label":"A","point":[2,2]},{"label":"B","point":[6,1]},{"label":"C","point":[4,5]},{"label":"D","point":[9,4]}]}
    else:
        data = {}
    return {"asset": "chart." + identifier, "data": data, "options": {}}


def _schema(identifier):
    family = _family(identifier)
    label={"type":"string","minLength":1,"maxLength":60,"pattern":r"\S"}
    number={"type":"number"};nonnegative={"type":"number","minimum":0};positive={"type":"number","exclusiveMinimum":0}
    def arr(items,low=1,high=200,unique=False):
        result={"type":"array","items":items,"minItems":low,"maxItems":high}
        if unique:result["uniqueItems"]=True
        return result
    def obj(properties,required=None):
        return {"type":"object","properties":properties,"required":list(properties if required is None else required),"additionalProperties":False}
    pair=arr(number,2,2)
    link=obj({"source":label,"target":label,"value":positive})
    categories=arr(label,1,30,True)
    if family in {"category","samples","xy"}:
        field="points" if family=="xy" else "values"
        item=arr(number,3,3) if identifier=="bubble" else pair if family=="xy" else number
        samples=arr(item,4 if identifier in {"boxplot","violin-plot"} else 1,200)
        single=identifier in {"pie","doughnut","waterfall","isotype","grouped-symbol","arc","gridplot","proportional-symbol","ordered-proportional-symbol","surplus-deficit-filled-line"}
        paired=identifier in {"spine","population-pyramid","paired-bar","paired-column","column-line"}
        properties={"series":arr(obj({"name":label,field:samples}),2 if paired else 1,1 if single else 2 if paired else 6)}
        if family=="category":properties["categories"]=categories
        if identifier=="column-line":properties["series_units"]=arr(label,2,2)
    elif family=="ranges":
        # Keep required-field order stable across hash seeds and schema exports.
        keys = ("open", "high", "low", "close") if identifier == "candlestick" else ("high", "low", "value")
        fields = dict.fromkeys(keys, number)
        row=obj({**fields,"target":number},fields)
        properties={"categories":categories,"ranges":arr(row,1,30)}
    elif family=="matrix":
        properties={"x_labels":arr(label,1,31),"y_labels":arr(label,1,12),"values":arr(arr(number,1,31),1,12)}
    elif family=="timeline":
        properties={"rows":arr(obj({"label":label,"start":number,"end":number,"value":nonnegative}),1,20)}
    elif family=="hierarchy":
        properties={"paths":arr(arr(label,1,4),1,40,True),"values":arr(positive,1,40)}
    elif family=="graph":
        if identifier=="sankey":
            sankey_tone={"enum":["neutral","primary","positive","negative","warning","muted"]}
            s_node=obj({"id":label,"label":label,"stage":{"type":"integer","minimum":0,"maximum":10},"tone":sankey_tone,"group":label},["id","label"])
            s_link=obj({"source":label,"target":label,"value":positive,"tone":sankey_tone,"label":label},["source","target","value"])
            properties={"nodes":arr(s_node,1,20),"links":arr(s_link,1,80),"stage_labels":arr(label,1,12)}
        else:
            properties={"nodes":arr(obj({"id":label,"label":label}),1,20),"links":arr(link,1,80)}
    elif family=="geography":
        region=obj({"id":label,"label":label,"boundary":arr(pair,3,300),"value":nonnegative})
        properties={"regions":arr(region,0 if identifier=="dot-density" else 1,30),"coordinates":{"enum":["planar","lonlat"]}}
        if identifier=="dot-density":properties["points"]=arr(pair,1,1000)
        if identifier=="flow-map":properties["links"]=arr(link,1,80)
        if identifier=="choropleth":properties["metric_type"]={"enum":["rate","ratio","density"]}
    elif family=="field":
        properties={"x":arr(number,2,40),"y":arr(number,2,40),"values":arr(arr(number,2,40),2,40),"levels":arr(number,1,10,True),"coordinates":{"enum":["planar","lonlat"]}}
    elif family=="sets":
        properties={"sets":arr(obj({"label":label,"members":arr(label,0,200,True)}),2,3)}
    elif family=="voronoi":
        properties={"sites":arr(obj({"label":label,"point":pair}),2,30),"bounds":arr(number,4,4)}
    else:properties={}
    common = {k: label for k in sorted(COMMON_DATA)}
    required_props = [k for k in properties if not (identifier == "sankey" and k == "stage_labels")]
    if family in {"category", "samples", "xy", "ranges"}:
        selector = {"oneOf": [{"const": "total"}, {"type": "integer", "minimum": 0,
                              "maximum": properties["series"]["maxItems"] - 1 if "series" in properties else 0}]}
        formula = {"label": {**label, "maxLength": 30}, "series": selector,
                   "decimals": {"type": "integer", "minimum": 0, "maximum": 4},
                   "format": {"enum": ["auto", "signed", "comma", "percent", "pp", "currency"]}}
        scalar = ["sum", "mean", "median", "min", "max", "spread"]
        if family in {"category", "xy"}:
            scalar.append("r_squared")
        forms = [obj({**formula, "op": {"enum": scalar}}, ["label", "op"])]
        if family == "category":
            pair_fields = {**formula, "from": label, "to": label}
            forms.extend([
                obj({**pair_fields, "op": {"enum": ["diff", "change_pct", "ratio"]}}, ["label", "op", "from", "to"]),
                obj({**pair_fields, "op": {"const": "cagr"}, "periods": {"type": "integer", "minimum": 1}},
                    ["label", "op", "from", "to", "periods"]),
                obj({**formula, "op": {"const": "share"}, "category": label}, ["label", "op", "category"]),
            ])
        properties["formulas"] = arr({"oneOf": forms}, 1, 4)
        if family == "xy":
            properties["point_labels"] = arr(label)
        kinds = _reference_kinds(identifier)
        if kinds:
            line = {"label": label, "tone": {"enum": ["focus", "risk", "muted"]},
                    "series": {"enum": [0, 1]} if identifier == "column-line" else selector}
            rules = [obj({**line, "kind": {"const": "target"}, "value": number}, ["kind", "value"]),
                     obj({**line, "kind": {"enum": ["average", "median"]}}, ["kind"])]
            if "linear_trend" in kinds:
                rules.append(obj({**line, "kind": {"const": "linear_trend"}, "show_equation": {"type": "boolean"}}, ["kind"]))
            properties["reference_lines"] = arr({"oneOf": rules}, 1, 4)
    contract = obj({**properties, **common}, required_props)
    if identifier == "waterfall":
        identity = {"id": label, "label": label}
        step = {"oneOf": [
            obj({**identity, "kind": {"enum": ["start", "delta"]}, "value": number}),
            obj({**identity, "kind": {"enum": ["subtotal", "total"]}}),
        ]}
        bridge = obj({**common, "steps": arr(step, 2, 30), "comparison": obj({"from": label, "to": label})}, ["steps"])
        contract = {"oneOf": [contract, bridge]}
    return {"$schema":"https://json-schema.org/draft/2020-12/schema","title":"Data for chart."+identifier,
            **contract,"x-engine-family":family,
            "description":"Structural JSON Schema. Engine additionally validates finite values, aligned arrays, semantic counts, graph conservation and measured chart capacity."}


def _avoid(identifier):
    common=["Do not invent missing data or replace unknown values with zero.","Keep units, populations, periods and denominators comparable."]
    family=_family(identifier)
    if family=="samples":common.append("Provide observed samples, not summary averages presented as a distribution.")
    if identifier in {"pie","doughnut","spine","proportional-stacked-bar","treemap","sunburst","marimekko"}:common.append("Parts must be mutually exclusive and belong to the same complete population.")
    if identifier in {"line","slope","bump","column-line","area","streamgraph","seismogram","fan-chart"}:common.append("Order must have an explicit meaning; equal category spacing assumes equal time intervals.")
    if identifier in {"scatterplot","bubble","connected-scatterplot","column-line"}:common.append("Association does not demonstrate causality. A dual axis must not imply equal units or scale.")
    if family in {"geography","field"}:common.append("Do not substitute invented geographic boundaries, random point locations, or unmatched administrative IDs.")
    if identifier=="venn":common.append("Circle areas are schematic, never a quantitative encoding of set sizes.")
    if identifier=="voronoi":common.append("Voronoi area is determined by distance to sites, not the magnitude of category values.")
    if identifier in {"radar","parallel-coordinates"}:common.append("Axes require comparable numeric units; normalize externally and declare that normalization when necessary.")
    if identifier=="sankey":common.append("Intermediate inflow and outflow must balance; cycles and missing flows are rejected.")
    return common


def _limits(identifier):
    family=_family(identifier);limits=[]
    if family=="category":limits.append("Category positions are equally spaced; irregular time intervals require connected-scatterplot with numeric time coordinates.")
    if family in {"geography","field"}:limits.append("Only planar coordinates or regional equirectangular lonlat projection. No antimeridian crossing, polar projection, automatic geocoding, polygon holes or multipolygons.")
    specific={
        "scaled-cartogram":"Noncontiguous polygon-area cartogram; relative area is proportional to value. It is not a contiguous topology-preserving cartogram.",
        "equalised-cartogram":"One equal-size tile per region. Deterministic nearest-free grid assignment approximates relative location; boundaries and adjacency are not preserved.",
        "choropleth":"Requires already-normalized rate, ratio or density values. Engine does not infer denominators.",
        "dot-density":"One point per supplied observed event location; no random population redistribution or synthetic density dots.",
        "map-heatmap":"Sample-centred grid cells with explicit thresholds; midpoint cell boundaries support nonuniform sample spacing. No spatial interpolation.",
        "contour-map":"Marching-squares isolines from a supplied rectangular sample grid. Saddle ambiguity uses centre value; contours do not invent observations.",
        "flow-map":"Straight centroid-to-centroid directed links; widths encode supplied flow. Geographic routes are not inferred.",
        "voronoi":"Unweighted Euclidean Voronoi cells, clipped to supplied bounds. This is not a weighted part-to-whole treemap.",
        "venn":"Two or three finite member sets. Intersections are computed exactly, but circle geometry is schematic.",
        "violin-plot":"Gaussian KDE with Scott/Silverman-style bandwidth based on sample standard deviation; automatic bandwidth is recorded by formula, optional explicit bandwidth. Density support is clipped to observed pooled extrema.",
        "boxplot":"Linear interpolated quartiles; Tukey 1.5-IQR whiskers terminate at observed samples. Outliers stay visible.",
        "histogram":"Equal-width bins across pooled observed samples; automatic bin count ceil(sqrt(n)), capped at20. Multiple distributions overlay translucent count bars.",
        "frequency-polygons":"Equal-width bins from pooled real samples; lines connect bin-centre counts. Same bin edges for every series.",
        "cumulative-curve":"Empirical cumulative distribution (ECDF), not a cumulative monetary or percentage sum.",
        "fan-chart":"One externally supplied interval band and central estimate. Engine does not produce forecasts or infer statistical confidence.",
        "waterfall":"Use ordered steps with unique IDs: start and delta take signed values; subtotal and final total are cumulative. Optional comparison.from/to bind ending levels by ID. Signed change is divided by a strictly positive source level for the percent label. Legacy categories/series still draws increments from zero. Single bridge, unstacked totals, one comparison. Rebuild from the request to refresh editable PowerPoint shapes.",
        "chord":"Incident arc allocation and ribbon widths represent supplied link values. Aggregated directional endpoints are recorded, but ribbons have no directional arrowheads.",
        "network":"Deterministic elliptical node layout with bounded crossing reduction. Line width encodes link weight. No automatic community discovery or force-directed optimization.",
        "sankey":"Acyclic flow network with multi-pass barycenter crossing minimization, port-sorted translucent cubic Bezier ribbons, semantic/source coloring, stage column headers, collision-free labels, strict flow conservation by default, and optional opt-in residual sink/source nodes (balance_mode='auto_residual').",
        "treemap":"Recursive area-proportional slices. Each leaf contains its complete measured path. Enlarge the chart if any path cannot fit.",
        "sunburst":"Hierarchical leaf paths determine branch totals and arc spans. Maximum four levels; labels appear only where measured capacity permits.",
        "gridplot":"Whole symbols only. Every category count must be an integer multiple of symbol_unit; at most400 symbols.",
        "isotype":"Repeated editable person glyphs; whole people only, never fractional body parts. At most400 symbols.",
        "arc":"Schematic hemicycle seats from integer counts, max400. Seat colours encode categories; positions do not encode ideological order unless caller orders categories.",
        "grouped-symbol":"Repeated equal-size circles from integer counts, max400. symbol_unit controls the count represented by one circle.",
        "surplus-deficit-filled-line":"Single signed-deviation series with a zero reference. Positive and negative regions are split exactly at interpolated zero crossings.",
        "column-line":"Exactly two series with explicit units. Bars use the left axis and line the right axis; independent scales are always labelled.",
        "bump":"Competition ranks are calculated independently at each category; ties share a rank. Rank1 appears at the top.",
        "spine":"Two complementary nonnegative series, independently normalized to100% per category.",
        "population-pyramid":"Two nonnegative groups on opposing sides of a zero baseline, with shared magnitude scale.",
    }
    if identifier in specific:limits.append(specific[identifier])
    return limits


def chart_assets():
    from presentation_chart_thinkcell import CHART_CN_NAMES, FT_CATEGORIES_CN
    vocabulary = json.loads(VOCABULARY.read_text(encoding="utf-8"))
    records = []
    for entry in vocabulary["entries"]:
        identifier = entry["id"]
        fam = _family(identifier)
        tc_caps = ["legend_position", "data_labels", "number_format"]
        if identifier in ANNOTATABLE_CATEGORY:
            tc_caps.extend(["diff_arrow", "cagr_arrow", "pp_diff_arrow", "span_bracket", "highlight_categories"])
        if fam in {"category", "xy", "ranges", "samples"}:
            tc_caps.append("formulas" if identifier != "waterfall" else "legacy_series_formulas")
        kinds = _reference_kinds(identifier)
        if kinds:
            tc_caps.append("reference_lines")
        if "linear_trend" in kinds:
            tc_caps.append("ols_linear_trend")
        if identifier in {"stacked-column-bar", "proportional-stacked-bar", "marimekko", "doughnut"}:
            tc_caps.append("auto_totals")
        if identifier == "waterfall":
            tc_caps.extend(["stacked_segments", "level_arrows", "span_brackets"])
        records.append({"id": "chart." + identifier, "kind": "chart", "label": entry["label"], "display_name": entry["label"],
                        "label_cn": CHART_CN_NAMES.get(identifier, entry["label"]),
                        "categories": entry["categories"],
                        "categories_cn": [FT_CATEGORIES_CN[c]["name_cn"] for c in entry["categories"] if c in FT_CATEGORIES_CN],
                        "relations": entry["categories"],
                        "thinkcell_features": tc_caps,
                        "reference_line_kinds": list(kinds),
                        "executable": identifier in IMPLEMENTED, "status": "executable" if identifier in IMPLEMENTED else "planned",
                        "version": VERSION, "family": fam, "provenance": {"sources": entry["source"], "license": vocabulary.get("license")},
                        "editable_output": "engine-calculated-native-shapes" if identifier in IMPLEMENTED else "not_implemented",
                        "data_schema": _schema(identifier), "use_cases": [USE.get(c, c) for c in entry["categories"]],
                        "avoid": _avoid(identifier),
                        "preview_refs": [], "validation": {"scope": "algorithm contract; per-artifact Office review separate"}})
    return records


def describe_chart_asset(identifier):
    key = _id(identifier)
    record = next((r for r in chart_assets() if r["id"] == "chart." + key), None)
    if record is None:
        close = difflib.get_close_matches(key.lower(), sorted(IMPLEMENTED), n=4, cutoff=0.45)
        did = [f"chart.{c}" for c in close] if close else ["chart.doughnut", "chart.lollipop", "chart.bar", "chart.column-line"]
        raise TemplateInputError(
            f"unknown chart asset {identifier!r}; did_you_mean={did}; "
            "run `report_engine.py schema <chart1,chart2>` for exact fields"
        )
    limits = ["PPT output is editable shapes; change the data and rebuild to recalculate. It is not an Excel-linked native chart.",
              "Grid blocks require an explicit aspect_ratio, not intrinsic chart sizing. The example ratio is a starting constraint; capacity still depends on chart, labels and data. Rebuild and inspect the actual output after changes.",
              "Examples are synthetic. This contract does not establish business comparability or causality."]
    if not record["executable"]:
        limits = ["No executable algorithm for this named chart. Selection is rejected until its specialized data and geometry contract is implemented."]
    limits.extend(_limits(key))
    if record["reference_line_kinds"]:
        limits.append("Use data.reference_lines. Each label and its dashed key share an index. Coincident lines share a projection.")
        if key in SAMPLES:
            limits.append("References use the observed sample scale; out-of-range targets are rejected to preserve the distribution.")
        if key in _REFERENCE_CATEGORIES:
            limits.append("Trend x is the zero-based display index, after sorting, not elapsed time. Values are in source units.")
        if key == "column-line":
            limits.append("Choose the left axis with series 0 (default) or the right axis with series 1. No total reference.")
    elif record["family"] == "category":
        limits.append("No reference lines for this chart. Select a chart with an unambiguous value axis.")
        if key == "waterfall":
            limits.append("Only the legacy categories/series input supports data.formulas, evaluated on increments.")
    option_schemas = {
        "title": {"type": "string", "minLength": 1, "maxLength": 60},
        "note": {"type": "string", "minLength": 1, "maxLength": 140},
        "bins": {"type": "integer", "minimum": 1, "maximum": 30},
        "symbol_unit": {"type": "number", "exclusiveMinimum": 0},
        "bandwidth": {"type": "number", "exclusiveMinimum": 0},
        "show_values": {"type": "boolean", "default": False},
        "show_totals": {"type": "boolean", "default": False},
        "legend_position": {"type": "string", "enum": ["bottom", "top", "right", "direct", "none"]},
        "label_content": {"type": "string", "enum": ["value", "percent", "both", "category_value"]},
        "number_format": {"type": "string", "enum": ["auto", "comma", "percent", "pp", "currency", "signed"]},
        "decimals": {"type": "integer", "minimum": 0, "maximum": 4},
        "highlight_categories": {"type": "array", "items": {"type": "string"}},
        "highlight_tone": {"type": "string", "enum": ["focus", "risk"]},
        "show_gridlines": {"type": "boolean"},
        "chart_style": {"type": "string", "enum": ["consulting_minimal", "finance_audit", "exec_highlight", "corporate_theme"]},
        "x_label": {"type": "string", "minLength": 1, "maxLength": 60},
        "y_label": {"type": "string", "minLength": 1, "maxLength": 60},
        "center_label": {"type": "string", "minLength": 1, "maxLength": 60},
        "scenario": {"type": "string", "enum": ["actual", "plan", "forecast", "prior_actual"]},
        "favorable_direction": {"type": "string", "enum": ["higher", "lower", "target_band", "unknown"]},
        "color_mode": {"type": "string", "enum": ["source", "target", "semantic", "monochrome"]},
        "show_percentages": {"type": "boolean", "default": False},
        "show_link_values": {"type": "boolean", "default": True},
        "balance_mode": {"type": "string", "enum": ["strict", "auto_residual"]},
        "residual_label": {"type": "string", "minLength": 1, "maxLength": 60},
        "sort_nodes": {"type": "boolean", "default": True},
        "ribbon_opacity": {"type": "number", "minimum": 0.15, "maximum": 0.85},
        "axis_min": {"type": "number"},
        "axis_max": {"type": "number"},
        "x_axis_min": {"type": "number"},
        "x_axis_max": {"type": "number"},
        "y_axis_min": {"type": "number"},
        "y_axis_max": {"type": "number"},
        "bin_edges": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 31},
        "x_scale": {"type": "string", "enum": ["linear", "log"]},
        "tick_count": {"type": "integer", "minimum": 2, "maximum": 12},
        "tick_format": {"type": "string", "enum": ["auto", "integer", "comma", "compact", "percent", "decimal1", "decimal2"]},
        "density_overlay": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["kde", "lognormal", "normal"]}, "bandwidth": {"type": "number"}, "stroke": {"type": "string"}, "label": {"type": "string"}}, "required": ["kind"]},
        "single_axis": {"type": "boolean"},
        "show_line_values": {"type": "boolean"},
    }
    example = _example(key)
    grid_block = {"id": "chart-" + key, "aspect_ratio": 2,
                  "element": {"type": "chart", "asset": record["id"],
                              "data": copy.deepcopy(example["data"]), "options": copy.deepcopy(example.get("options", {}))}}
    return {**record, "options_schema": {"type": "object", "additionalProperties": False, "properties": {k: option_schemas[k] for k in sorted(_option_fields(key))}},
            "example": _example(key), "use_cases": [USE.get(c, c) for c in record["categories"]],
            "grid_block": grid_block,
            "usage": {"ui_block": "Use directly in page.blocks via {\"id\": \"...\", \"block\": \"ft_chart\", \"asset\": \"" + record["id"] + "\", \"data\": {...}, \"options\": {...}}",
                      "grid_block": "Insert grid_block into pages[].groups[].blocks; run grid-compose, then build --geometry-policy computed. Give each block a unique ID. Palette is inherited from the enclosing document brief.",
                      "layout_leaf": "Add type=leaf to grid_block to use it in an ordinary persistent layout tree.",
                      "standalone": "Pass example to chart-build for a standalone full-page chart story; its fixed story height is not a sub-block sizing contract."},
            "avoid": _avoid(key),
            "limitations": limits, "geometry_policy": "computed", "typography_profile": "report-14pt"}


def instantiate_chart_asset(identifier, data, options=None):
    key = _id(identifier)
    describe_chart_asset(key)
    values, settings = _validate(key, data, {} if options is None else options)
    return {"type": "chart", "asset": "chart." + key, "data": values, "options": settings}


def chart_story(identifier, data=None, options=None):
    from presentation_library import profile_identity
    item = describe_chart_asset(identifier)
    synthetic = data is None
    element = instantiate_chart_asset(identifier, item["example"]["data"] if synthetic else data, options)
    title = (options or {}).get("title", item["label"])
    # The standalone story owns its page title and caption. Embedded charts
    # render both options in their own bounds instead.
    element.get("options", {}).pop("title", None)
    element.get("options", {}).pop("note", None)
    note = "Synthetic data / algorithm preview" if synthetic else " / ".join(str(data[k]) for k in CONTEXT_KEYS if k in data)
    if options and options.get("note"):
        note = " / ".join(filter(None, (note, options["note"])))
    return {"schema_version": "0.1", "project_id": "chart-story-" + _id(identifier), "revision": 1,
            "brief": {"audience": "组件库使用者", "design_profile": profile_identity(), "synthetic": synthetic},
            "sources": [], "facts": {}, "pages": [{"id": "story", "kind": "layout", "layout_version": "0.1", "title": title,
                "layout": {"id": "page", "type": "column", "padding": [48, 32, 48, 30], "gap": 16, "children": [
                    {"id": "title", "type": "leaf", "element": {"type": "text", "role": "title", "text": title, "style": {"align": "center", "color": "#000000"}}},
                    {"id": "chart", "type": "leaf", "height": 510, "element": element},
                    {"id": "context", "type": "leaf", "element": {"type": "text", "role": "caption", "text": note or "Data supplied by caller"}}]}}]}


class _Canvas:
    map_label_tail: float = 0.
    map_authored_lines: dict[str, tuple[str, ...]] | None = None

    def __init__(self, renderer, item):
        from presentation_svg import frame, svg_node
        self.node = svg_node("g", {"id": item["id"]})
        self.add = lambda tag, attrs: svg_node(tag, attrs, self.node)
        self.x, self.y, self.w, self.h = frame(item["frame"], item["id"], renderer.canvas)
        self.node.set("data-pptx-bounds", f"{self.x:g} {self.y:g} {self.w:g} {self.h:g}")
        from presentation_palette import palette_style
        self.policy = palette_style(renderer.tokens, "chart")
        self.style = chart_label_style(renderer.tokens, item.get("role", "dataCaption"), self.policy)
        self.style["color"] = renderer.color(self.style["color"])
        self.size = self.style["font_size"]
        if self.w < self.size * 16 or self.h < self.size * 8:
            raise TemplateInputError("chart asset container too small for readable labels")
        slots = renderer.tokens["theme"]["slots"]
        self.colors = [slots[f"accent{i}"] for i in range(1, 7)]
        self.palette = renderer.tokens.get("color", {}).get("palette")
        if self.palette:
            self.colors = self.palette["categorical"]
        self.positive = self.palette["roles"]["positive"] if self.palette else self.colors[2]
        self.negative = self.palette["roles"]["negative"] if self.palette else self.colors[4]
        self.risk_color = self.negative
        _focus_cand = None
        if self.palette and isinstance(self.palette.get("roles"), dict):
            _focus_cand = self.palette["roles"].get("secondary") or self.palette["roles"].get("accent")
        self.focus = _focus_cand if (isinstance(_focus_cand, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", _focus_cand)) else "#0077C8"
        self.single_axis = False
        self.text_color = renderer.color(self.style["color"])
        self.options = item.get("options") or {}
        self.scenario = self.options.get("scenario")
        self.favorable_direction = self.options.get("favorable_direction")
        if self.favorable_direction == "lower":
            self.positive, self.negative = self.negative, self.positive
        elif self.favorable_direction == "unknown":
            self.positive = self.colors[0]
            self.negative = self.colors[0]
        if self.scenario:
            self.node.set("data-ibcs-scenario", str(self.scenario))
        if self.favorable_direction:
            self.node.set("data-ibcs-polarity", str(self.favorable_direction))
        self.data = item.get("data") or {}
        self.references = []
        self.reference_scale = {}
        self.min_reference_axis = 0.
        self.left = self.x + max(self.size * 5, self.w * .1)
        self.title = self.options.get("title")
        # Orthogonal Chart Skin defaults (consulting_minimal | finance_audit | exec_highlight | corporate_theme)
        _skin = str(self.options.get("chart_style") or "").strip().lower()
        _skin_defaults = {
            "consulting_minimal": {"legend_position": "direct", "show_gridlines": False, "show_values": True},
            "finance_audit": {"legend_position": "top", "show_gridlines": True, "show_values": True, "show_totals": True},
            "exec_highlight": {"legend_position": "none", "show_gridlines": False, "show_values": True},
            "corporate_theme": {"legend_position": "top", "show_gridlines": False, "show_values": True},
        }.get(_skin, {})
        if _skin in {"consulting_minimal", "finance_audit", "exec_highlight", "corporate_theme"}:
            self.node.set("data-chart-style", _skin)
        self.legend_position = self.options.get("legend_position", _skin_defaults.get("legend_position", "bottom"))
        self.number_format = self.options.get("number_format", "auto")
        self.decimals = self.options.get("decimals")
        self.label_content = self.options.get("label_content", "value")
        self.highlight_categories = set(self.options.get("highlight_categories") or [])
        self.highlight_tone = self.options.get("highlight_tone", "focus")
        default_grid = _skin_defaults.get("show_gridlines", _id(item.get("asset")) in {"scatterplot", "connected-scatterplot", "bubble"})
        self.gridlines = self.options.get("show_gridlines", default_grid)
        self.top = self.y + self.size * (3 if self.title else 1)
        self.right = self.x + self.w - self.size * 2
        self.bottom = self.y + self.h - self.size * 3
        self.tick_offset = 1.3
        if self.legend_position == "top":
            self.top += self.size * 2.0
        elif self.legend_position == "right":
            self.right -= max(self.size * 7.5, self.w * .16)
        elif self.legend_position == "direct":
            self.right -= max(self.size * 6.0, self.w * .13)
        if self.options.get("y_label"):
            self.top += self.size * 1.1
        if self.options.get("x_label"):
            self.bottom -= self.size * 1.1
        self.width, self.height = self.right - self.left, self.bottom - self.top
        self._direct_anchors = []
        self._point_values = []
        self._data_is_integer = _data_values_are_integers(item.get("data"))
        if self.scenario:
            _sc_tags = {"actual": "[AC]", "plan": "[PL]", "forecast": "[FC]", "prior_actual": "[PY]"}
            tag = _sc_tags.get(str(self.scenario))
            if tag:
                self.add("text", {
                    "x": f"{self.right:.2f}",
                    "y": f"{self.y + self.size * 1.3:.2f}",
                    "font-size": f"{max(10.0, self.size * 0.9):.1f}",
                    "font-weight": "700",
                    "fill": self.text_color,
                    "text-anchor": "end",
                }).text = tag

    def fmt(self, value, *, signed=False, unit=""):
        from presentation_chart_thinkcell import format_number
        return format_number(value, self.number_format, decimals=self.decimals, unit=unit, signed=signed)

    def cat_color(self, cat_name, default_color):
        if not self.highlight_categories:
            return default_color
        if cat_name in self.highlight_categories:
            return self.risk_color if self.highlight_tone == "risk" else (self.colors[1] if len(self.colors) > 1 else self.colors[0])
        return "#C8D0D8"

    def resolve_highlight_set(self, categories):
        """Resolve highlight_categories against actual categories with token-overlap resilience.

        Prevents stale highlight strings (e.g. 'Techown (SAP 29227)' after shortening the category
        to 'Techown 29227') from muting an entire chart flat grey.
        """
        raw = [str(x or "").strip() for x in (self.highlight_categories or []) if str(x or "").strip()]
        if not raw:
            return set()
        cat_strs = [str(x or "").strip() for x in categories]
        exact = {c for c in cat_strs if c in raw}
        if exact:
            return exact
        def _toks(s):
            return {t for t in re.split(r"[^a-z0-9\u4e00-\u9fff]+", s.lower()) if len(t) >= 2}
        raw_toks = [_toks(r) for r in raw]
        matched = set()
        for c_str in cat_strs:
            ct = _toks(c_str)
            if not ct:
                continue
            for rt in raw_toks:
                if not rt:
                    continue
                overlap = ct & rt
                if len(overlap) >= min(2, len(ct), len(rt)) or (len(ct) == 1 and ct <= rt):
                    matched.add(c_str)
                    break
        return matched

    def ramp(self, value, low, high):
        if not self.palette:
            return _ramp(value, low, high)
        from presentation_palette import interpolate_scale
        if low < 0 < high:
            colors = self.palette["diverging"]
            return interpolate_scale(colors[:2], value, low, 0) if value <= 0 else interpolate_scale(colors[1:], value, 0, high)
        return interpolate_scale(self.palette["sequential"], value, low, high)

    def contrast(self, color):
        if not self.palette:
            return _contrast_color(color)
        from presentation_palette import label_ink
        return label_ink(color)

    def text_width(self, text):
        from text_measure import measure_text
        return measure_text(str(text), size=self.size, family=self.style["font_family"], weight=str(self.style["weight"]))

    def text(self, text, x, y, anchor="start", color=None):
        width = self.text_width(text)
        left = x-width/2 if anchor=="middle" else (x-width if anchor=="end" else x)
        if left < self.x-.1 or left+width > self.x+self.w+.1 or y-self.size < self.y-.1 or y+self.size*.3 > self.y+self.h+.1:
            avail_w = max(10.0, (self.x + self.w - left) if anchor == "start" else self.w)
            max_chars = max(4, int(len(str(text)) * (avail_w / max(width, 1.0)) * 0.92))
            raise TemplateInputError(
                f"chart label {str(text)!r} exceeds its allocated container; shorten labels or enlarge the container "
                f"(text_w={width:.1f}px vs avail={avail_w:.1f}px; target <=~{max_chars} chars)"
            )
        node = self.add("text", {"x": x, "y": y, "text-anchor": anchor, "font-size": self.size, "font-family": self.style["font_family"], "fill": color or self.text_color})
        node.text = str(text)

    def line(self, x1, y1, x2, y2, color=None, width=None):
        self.add("line", {"x1": x1, "y1": y1, "x2": x2, "y2": y2,
                          "stroke": color or self.policy["axis_color"],
                          "stroke-width": self.policy["line_width_px"] if width is None else width})

    def rect(self, x, y, w, h, color):
        if w > 0 and h > 0:
            self.add("rect", {"x": x, "y": y, "width": w, "height": h, "fill": color})

    def circle(self, x, y, radius, color):
        if radius > 0:
            self.add("circle", {"cx": x, "cy": y, "r": radius, "fill": color})

    def path(self, points, color, close=False, fill="none", width=2):
        if points:
            d = "M " + " L ".join(f"{x:g} {y:g}" for x, y in points) + (" Z" if close else "")
            self.add("path", {"d": d, "stroke": color, "stroke-width": width, "fill": fill})

    def legend(self, labels, *, stacked_columns=False):
        if len(labels) <= 1 or self.legend_position == "none":
            return
        if self.legend_position == "direct" and self._direct_anchors:
            # think-cell inline direct series labels at right edge, collision-resolved vertically
            placed = []
            label_x = self.right + (1.1 * self.size if any(a[1] is None for a in self._direct_anchors) else 12)
            min_sep = self.size * (1.5 if stacked_columns or self.references or self.data.get("formulas") else 1.15)
            if stacked_columns and self.height < self.size * .7 + (len(labels) - 1) * min_sep:
                raise TemplateInputError("chart direct legend exceeds chart capacity; enlarge the container")
            for idx, (lbl, ax, ay, col) in enumerate(sorted(self._direct_anchors, key=lambda t: t[2])):
                y_pos = max(self.top + self.size * .7, min(self.bottom, ay + self.size * .35))
                if stacked_columns:
                    y_pos = min(y_pos, self.bottom - min_sep * (len(labels) - 1 - idx))
                for prev_y in placed:
                    if y_pos - prev_y < min_sep:
                        y_pos = prev_y + min_sep
                if y_pos > self.y + self.h - self.size * .4:
                    y_pos = self.y + self.h - self.size * .4
                placed.append(y_pos)
                if ax is None:
                    # A zero-height final mosaic cell has no mark to lead to.
                    self.rect(self.right + .2 * self.size, y_pos - .7 * self.size, .65 * self.size, .65 * self.size, col)
                else:
                    self.line(ax + 4, ay, self.right + 8, y_pos - self.size * .3, col, 1.2)
                node = self.add("text", {"x": label_x, "y": y_pos, "text-anchor": "start",
                                         "font-size": self.size, "font-family": self.style["font_family"],
                                         "font-weight": "700", "fill": col})
                node.text = str(lbl)
            return
        from presentation_chart_chrome import chart_chrome, render_chrome
        pos = "bottom" if self.legend_position == "direct" else self.legend_position
        bounds = (self.x, self.y + (self.size * 2 if (pos == "top" and self.title) else 0),
                  self.w, self.h - (self.size * 2 if (pos == "top" and self.title) else 0))
        chrome = chart_chrome(bounds, None, labels, self.style, position=pos, allow_top=True)
        render_chrome(self.node, chrome, self.colors)

    def draw_axis_labels(self):
        if self.options.get("y_label"):
            baseline = getattr(self, "y_label_baseline", self.top - self.size * .45)
            node = self.add("text", {"x": getattr(self, "y_label_x", self.left), "y": max(self.y + self.size, baseline),
                                     "text-anchor": "start", "font-size": max(12, self.size - 1),
                                     "font-family": self.style["font_family"], "font-weight": "700", "fill": "#505050"})
            node.text = str(self.options["y_label"])
        if self.options.get("x_label"):
            label_offset = 2.4 if self.tick_offset == 1.3 else self.tick_offset + 1.5
            node = self.add("text", {"x": self.left + self.width / 2, "y": min(self.y + self.h - self.size * .3, self.bottom + self.size * label_offset),
                                     "text-anchor": "middle", "font-size": max(12, self.size - 1),
                                     "font-family": self.style["font_family"], "font-weight": "700", "fill": "#505050"})
            node.text = str(self.options["x_label"])

    def reserve_ticks(self, *, x_labels=(), y_labels=(), legend=False):
        """Reserve label bounds before projecting points, including the origin corner."""
        if x_labels:
            self.left = max(self.left, self.x + self.text_width(x_labels[0]) / 2)
            self.right = min(self.right, self.x + self.w - self.text_width(x_labels[-1]) / 2)
            # Text boxes occupy [baseline - 1em, baseline + .3em]. The bottom
            # Y tick is at +.3em, so the X baseline must be at least +1.6em.
            self.tick_offset = 1.8
            below = 1.5 if self.options.get("x_label") else 0
            if legend and self.legend_position in {"bottom", "direct"}:
                below += 1.5 + .5
            self.bottom = min(self.bottom, self.y + self.h - self.size * (self.tick_offset + below))
        if y_labels:
            self.left = max(self.left, self.x + max(map(self.text_width, y_labels)) + self.size * .5)
        self.width, self.height = self.right - self.left, self.bottom - self.top
        if min(self.width, self.height) < self.size * 1.5:
            raise TemplateInputError("chart ticks leave insufficient plot area; enlarge the container")

    def spaced_ticks(self, scale, horizontal):
        """Keep uniform spacing when thinning dense numeric ticks; avoid uneven jumps like 0/500/1250."""
        if len(scale) < 2:
            return scale
        length = self.width if horizontal else self.height
        def interval(tick):
            pos, label = tick
            radius = self.text_width(label) / 2 if horizontal else self.size * .65
            return pos * length - radius, pos * length + radius
        gap = self.size * .2
        right = interval(scale[0])[1]
        limit = interval(scale[-1])[0]
        if right + gap > limit:
            raise TemplateInputError("outer numeric ticks overlap; enlarge the chart container")
        # Prefer uniform stride thinning whenever input scale has uniform numeric intervals
        if len(scale) >= 3:
            diffs = [scale[i + 1][0] - scale[i][0] for i in range(len(scale) - 1)]
            is_uniform = max(diffs) - min(diffs) <= 1e-4 * max(1.0, max(diffs))
            if is_uniform:
                for stride in range(1, len(scale)):
                    cand = scale[::stride]
                    if len(cand) < 2:
                        break
                    ivs = [interval(t) for t in cand]
                    if all(ivs[i][1] + gap <= ivs[i + 1][0] for i in range(len(ivs) - 1)):
                        return cand
        selected = [scale[0]]
        for tick in scale[1:-1]:
            a, b = interval(tick)
            if a >= right + gap and b + gap <= limit:
                selected.append(tick)
                right = b
        return selected + [scale[-1]]

    def x_ticks(self, scale):
        for fraction, label in self.spaced_ticks(scale, True):
            self.text(label, self.left + self.width * fraction, self.bottom + self.size * self.tick_offset, "middle")

    def axis_ticks(self, lo, hi, integer=False, tick_format=".3g"):
        use_int = bool(integer) or (
            self._data_is_integer
            and float(lo).is_integer()
            and float(hi).is_integer()
            and (hi - lo) >= 2
        )
        return _axis_scale(lo, hi, integer=use_int, tick_format=tick_format)

    def axes(self, lo, hi, horizontal=False, descending=False, integer=False, tick_format=".3g", *, scale=None):
        self.line(self.left, self.bottom, self.right, self.bottom)
        self.line(self.left, self.top, self.left, self.bottom)
        if scale is None:
            scale = self.axis_ticks(lo, hi, integer, tick_format)
        for fraction, label_txt in self.spaced_ticks(scale, horizontal):
            if horizontal:
                x = self.left + self.width * fraction
                if self.gridlines:
                    self.line(x, self.top, x, self.bottom, self.policy["grid_color"])
                self.text(label_txt, x, self.bottom + self.size * self.tick_offset, "middle")
            else:
                y = self.top + self.height * fraction if descending else self.bottom - self.height * fraction
                if self.gridlines:
                    self.line(self.left, y, self.right, y, self.policy["grid_color"])
                self.text(label_txt, self.left - self.size * .5, y + self.size * .3, "end")


def _values_are_integers(values) -> bool:
    """Return True iff `values` contains finite numeric entries and all of them are exact integers."""
    nums: list[float] = []
    for v in values or ():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
            nums.append(float(v))
    return bool(nums) and all(v.is_integer() for v in nums)


def _xy_axis_integer_flags(series) -> tuple[bool, bool]:
    """Independently detect whether X and Y coordinates in XY series are exact integer domains."""
    xs: list[float] = []
    ys: list[float] = []
    for s in series or ():
        if not isinstance(s, dict):
            continue
        for pt in s.get("points") or ():
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                xs.append(pt[0])
                ys.append(pt[1])
            elif isinstance(pt, dict):
                if "x" in pt:
                    xs.append(pt["x"])
                if "y" in pt:
                    ys.append(pt["y"])
    return _values_are_integers(xs), _values_are_integers(ys)


def _data_values_are_integers(data) -> bool:
    """Return True iff the chart data carries numeric observations and all of them are exact integers."""
    if not isinstance(data, dict):
        return False
    nums: list[float] = []
    if isinstance(data.get("series"), list):
        for s in data["series"]:
            if isinstance(s, dict) and isinstance(s.get("values"), list):
                for v in s["values"]:
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                        nums.append(float(v))
            if isinstance(s, dict) and isinstance(s.get("points"), list):
                for pt in s["points"]:
                    if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                        for v in pt[:2]:
                            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                                nums.append(float(v))
                    elif isinstance(pt, dict):
                        for k in ("x", "y"):
                            v = pt.get(k)
                            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                                nums.append(float(v))
    for key in ("values", "start", "end", "x", "y"):
        val = data.get(key)
        if isinstance(val, list):
            for v in val:
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                    nums.append(float(v))
    if isinstance(data.get("points"), list):
        for pt in data["points"]:
            if isinstance(pt, dict):
                for k in ("x", "y"):
                    v = pt.get(k)
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                        nums.append(float(v))
            elif isinstance(pt, (list, tuple)) and len(pt) >= 2:
                for v in pt[:2]:
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                        nums.append(float(v))
    if isinstance(data.get("items"), list):
        for it in data["items"]:
            if isinstance(it, dict):
                for k in ("value", "score", "actual", "target"):
                    v = it.get(k)
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                        nums.append(float(v))
    return bool(nums) and all(v.is_integer() for v in nums)


def _format_axis_tick(v: float, tick_format: str = ".3g") -> str:
    """Keep ordinary integers (especially years) and never round two grid values together."""
    if tick_format not in {".3g", "g"}:
        return format(v, tick_format)
    value = float(v)
    if value.is_integer() and abs(value) < 1e16:
        return str(int(value))
    # repr is the shortest round-tripping decimal for the grid point. Prefer
    # the compact form only if it denotes exactly the same float.
    compact = format(value, tick_format)
    return compact if float(compact) == value and len(compact) < len(repr(value)) else repr(value)


def compute_nice_axis_ticks(lo: float, hi: float, *, integer: bool = False, target_intervals: int = 4) -> list[float]:
    """Score 1/2/2.5/5 decimal lattices inside the supplied (binary64) domain."""
    lo_f, hi_f = float(lo), float(hi)
    if not (math.isfinite(lo_f) and math.isfinite(hi_f)) or hi_f <= lo_f:
        return [lo_f]

    # Construct the grid in decimal, then convert each point once. Neither a
    # fixed epsilon nor decimal-place rounding is valid across data scales.
    with localcontext() as ctx:
        ctx.prec = 40
        lower, upper = Decimal(str(lo_f)), Decimal(str(hi_f))
        span = upper - lower
        steps = {m.scaleb(p) for p in range(span.adjusted() - 2, span.adjusted() + 2)
                 for m in (Decimal(1), Decimal(2), Decimal("2.5"), Decimal(5))}
        if integer:
            steps = {step for step in steps if step == step.to_integral_value()}
            if span == span.to_integral_value() and span >= 2:
                steps.update(Decimal(int(span) // k) for k in (3, 4, 5) if int(span) % k == 0)
            steps.add(Decimal(math.ceil(span / max(1, target_intervals))))

        best_ticks = None
        best_score = math.inf
        for step in sorted(steps):
            start, end = math.ceil(lower / step), math.floor(upper / step)
            count = end - start + 1
            if not 2 <= count <= 8:
                continue
            ticks = [float(step * i) for i in range(start, end + 1)]
            # Near the subnormal limit or adjacent representable floats,
            # different decimal points can still map to a single float.
            if ticks[0] < lo_f or ticks[-1] > hi_f or any(a >= b for a, b in zip(ticks, ticks[1:])):
                continue
            hits = (ticks[0] == lo_f) + (ticks[-1] == hi_f)
            coverage = float(step * (count - 1) / span)
            norm = step.scaleb(-step.adjusted())
            penalty = 0.0 if norm in (1, 2, 5) else (0.15 if norm == Decimal("2.5") else 0.45)
            score = (abs(count - 1 - target_intervals) * 0.7 + (1.4, 0.6, 0.0)[hits]
                     + (1.0 - coverage) * 2.5 + (2.0 if count > 6 else 0.0) + penalty)
            if score < best_score:
                best_score = score
                best_ticks = ticks
    if best_ticks:
        return best_ticks
    if integer:
        first, last = math.ceil(lo_f), math.floor(hi_f)
        if first > last:
            return []
        return sorted({float(first), float(last)})
    return [lo_f, hi_f]


def _axis_scale(lo, hi, *, integer=False, tick_format=".3g"):
    return [((v - lo) / (hi - lo) if hi != lo else 0.0, _format_axis_tick(v, tick_format))
            for v in compute_nice_axis_ticks(lo, hi, integer=integer)]


def _observation_ratio(lo, hi):
    """Centre decoded decimal observations before converting a ratio to pixels."""
    start = Fraction(str(lo))
    span = Fraction(str(hi)) - start
    if span <= 0:
        raise TemplateInputError("chart axis exceeds the supported numeric range; no distinct decimal endpoints")

    def ratio(value):
        return float((Fraction(str(value)) - start) / span)

    return ratio


def _observation_ticks(lo, hi, ratio, *, integer, bounded=False):
    # The nice-grid helper proposes binary64 values. A JSON integer endpoint
    # can be more precise. Do not plot a rounded tick outside the real axis.
    grid = _bounded_scale if bounded else compute_nice_axis_ticks
    ticks = [(ratio(v), _format_axis_tick(v)) for v in grid(lo, hi, integer=integer)]
    ticks = [(t, text) for t, text in ticks if 0 <= t <= 1]
    if len(ticks) < 2 or (bounded and (ticks[0][0] != 0 or ticks[-1][0] != 1)):
        return [(0., str(lo)), (1., str(hi))]
    return ticks


def _bounded_scale(lo, hi, *, integer=False):
    """Keep the observed endpoints of a distribution, timeline or colour key."""
    with localcontext() as ctx:
        ctx.prec = 40
        start, stop = Decimal(str(lo)), Decimal(str(hi))
        span = stop - start
        count = 4
        if integer and span == span.to_integral_value():
            count = next((n for n in (4, 5, 3, 2) if int(span) % n == 0), None)
        if count:
            values = {float(start + span * i / count) for i in range(1, count)}
        else:
            values = set(compute_nice_axis_ticks(lo, hi, integer=True))
        return sorted({float(lo), float(hi), *(v for v in values if lo < v < hi)})


def _bounded_ticks(lo, hi, *, integer=False):
    return [((v - lo) / (hi - lo), _format_axis_tick(v)) for v in _bounded_scale(lo, hi, integer=integer)]


def _bin_labels(lo, hi, count):
    """Midpoints may be recurring decimals. Bound display error by 1% of a bin."""
    with localcontext() as ctx:
        ctx.prec = 40
        start, stop = Decimal(str(lo)), Decimal(str(hi))
        width = (stop - start) / count
        centers = [start + width * (2 * i + 1) / 2 for i in range(count)]
        for precision in range(3, ctx.prec + 1):
            labels = [str(int(value)) if value == value.to_integral_value() and abs(value) < 10**16
                      else format(value.normalize(), f".{precision}g").replace("E", "e") for value in centers]
            if all(abs(Decimal(label) - value) <= width / 100 for label, value in zip(labels, centers)):
                return labels
    raise TemplateInputError("frequency bin centers cannot be represented distinctly")


def _extent(values, zero=True):
    lo, hi = min(values), max(values)
    if zero:
        lo, hi = min(0, lo), max(0, hi)
    if lo == hi:
        pad = max(1, abs(lo) * .1)
        if math.isfinite(lo + pad):
            hi = lo + pad
        else:
            lo -= pad
    # Finite endpoints can still overflow the denominator of the affine
    # projection. Do not emit NaN coordinates or feed Infinity to Decimal.
    try:
        finite = math.isfinite(hi - lo)
    except OverflowError as exc:
        raise TemplateInputError("chart axis exceeds the supported numeric range") from exc
    if not finite:
        raise TemplateInputError("chart axis exceeds the supported numeric range")
    return lo, hi


def _reference_extent(c, values, zero=True, *, series=None, allow_nonzero_min=False):
    """Expand an unlocked axis before measuring ticks; keep at least 1px of observed span."""
    lo, hi = _extent(values, zero)
    if (series is None or series == 0) and isinstance(c.options, dict):
        if "axis_min" in c.options:
            req_min = float(c.options["axis_min"])
            if allow_nonzero_min:
                if values and req_min > min(values):
                    raise TemplateInputError(f"axis_min ({req_min:g}) cannot exceed minimum data value ({min(values):g})")
                lo = req_min
            else:
                lo = min(lo, req_min)
        if "axis_max" in c.options:
            req_max = float(c.options["axis_max"])
            if values and req_max < max(values):
                raise TemplateInputError(f"axis_max ({req_max:g}) cannot be less than maximum data value ({max(values):g})")
            hi = max(hi, req_max)
    if not c.references:
        return lo, hi
    # Single-series averages and medians are already inside their observed
    # domain. Only external targets or aligned category totals can extend it.
    specs = c.data["reference_lines"]
    rows = c.data.get("series", ())
    aligned = series is None and "categories" in c.data and len(rows) > 1 and "series_units" not in c.data
    targets = [line["value"] for line, spec in zip(c.references, specs)
               if "value" in line and line.get("axis") != "x" and line.get("series") == series
               and (line["kind"] == "target" or (aligned and spec.get("series") == "total"))]
    if aligned and any(s["kind"] == "linear_trend" and s.get("series") == "total" for s in specs):
        # Adjacent bars show components, so the selected aggregate can be
        # entirely outside their range. Include its observed category sums,
        # then clip the fit itself. Keep both original signed endpoints.
        for column in zip(*(row["values"] for row in rows)):
            targets.append(sum(Fraction(str(v)) for v in column))
    low, high = _extent([lo, hi, *targets], False)
    if (low, high) != (lo, hi):
        c.min_reference_axis = max(c.min_reference_axis, (high - low) / (hi - lo))
    return low, high


def _sector(c, cx, cy, outer, inner, start, end, color):
    # Polygonal vector boundary, with bounded angular sampling; never a raster.
    steps = max(2, math.ceil((end - start) / (math.pi / 60)))
    angles = [start + (end - start) * i / steps for i in range(steps + 1)]
    pts = [(cx + outer * math.cos(a), cy + outer * math.sin(a)) for a in angles]
    pts += [(cx + inner * math.cos(a), cy + inner * math.sin(a)) for a in reversed(angles)] if inner else [(cx, cy)]
    c.path(pts, "#FFFFFF", True, color, 1)


def _bridge_number(value, signed=False):
    number = format(value.copy_abs(), "f")
    if "." in number:
        number = number.rstrip("0").rstrip(".")
    sign = "-" if value < 0 else "+" if value > 0 and signed else ""
    return sign + number


def _enclosing_nice_axis(lo: float, hi: float, *, integer: bool = False, explicit_min: float | None = None, explicit_max: float | None = None) -> tuple[float, float, list[float]]:
    """Compute enclosing nice axis bounds & uniform ticks so max(ticks) >= hi and min(ticks) <= lo (Issue #3)."""
    lo_f = float(explicit_min) if explicit_min is not None else float(lo)
    hi_f = float(explicit_max) if explicit_max is not None else float(hi)
    if not (math.isfinite(lo_f) and math.isfinite(hi_f)) or hi_f <= lo_f:
        hi_f = lo_f + 1.0
    with localcontext() as ctx:
        ctx.prec = 40
        lower, upper = Decimal(str(lo_f)), Decimal(str(hi_f))
        span = upper - lower
        steps = sorted({
            m.scaleb(p)
            for p in range(span.adjusted() - 2, span.adjusted() + 2)
            for m in (Decimal(1), Decimal(2), Decimal("2.5"), Decimal(5))
        })
        if integer:
            int_steps = [s for s in steps if s == s.to_integral_value() and s >= 1]
            if int_steps:
                steps = int_steps
        best = None
        best_score = math.inf
        for step in steps:
            if step <= 0:
                continue
            start = math.floor(lower / step)
            end = math.ceil(upper / step)
            intervals = end - start
            if not 2 <= intervals <= 7:
                continue
            nice_lo = float(step * start)
            nice_hi = float(step * end)
            if nice_lo > lo_f + 1e-12 or nice_hi < hi_f - 1e-12:
                continue
            ticks = [float(step * i) for i in range(start, end + 1)]
            coverage = float(span / (step * intervals))
            norm = step.scaleb(-step.adjusted())
            step_pen = 0.0 if norm in (Decimal(1), Decimal(2), Decimal(5)) else 0.12
            endpoint_hits = int(abs(nice_lo - lo_f) <= 1e-9) + int(abs(nice_hi - hi_f) <= 1e-9)
            # Prefer 4..5 intervals, exact endpoint hits, and tight coverage with clean top headroom
            int_pen = 0.0 if 4 <= intervals <= 5 else abs(intervals - 4.5) * 0.45
            score = int_pen + (1.0 - coverage) * 2.0 + step_pen - 0.25 * endpoint_hits
            if score < best_score:
                best_score = score
                best = (nice_lo, nice_hi, ticks)
        if best is not None:
            return best
    # Fallback via nice_axis_bounds
    from presentation_chart_frames import nice_axis_bounds
    nlo, nhi, nticks = nice_axis_bounds(lo_f, hi_f, tick_count=6, integer=integer, explicit_min=explicit_min, explicit_max=explicit_max)
    return nlo, nhi, list(nticks)


def _draw_bridge(c, data):
    from text_measure import measure_text, wrap_text

    model = compute_waterfall_model(data)
    columns = model["columns"]
    comparisons = model["comparisons"]
    brackets = model["brackets"]
    pitch = c.width / len(columns)
    positions = {key: c.left + (i + .5) * pitch for i, key in enumerate(columns)}
    style = dict(size=c.size, family=c.style["font_family"], weight=str(c.style["weight"]))
    labels = {}
    max_label_lines_allowed = 3 if (len(columns) <= 6 and pitch >= c.size * 6.0) else 2
    for column in columns.values():
        lines, _, oversized = wrap_text(column.label, max_width=pitch * .92, **style)
        amount = _bridge_number(column.amount, signed=column.kind == "delta")
        if oversized or len(lines) > max_label_lines_allowed or measure_text(amount, **style) > pitch * .92:
            raise TemplateInputError(f"waterfall label {column.label!r} exceeds its column; widen the chart or shorten the label")
        labels[column.id] = (lines, amount)
    max_label_lines = max((len(ls) for ls, _ in labels.values()), default=1)
    if max_label_lines >= 3:
        c.bottom -= c.size * 1.25

    # Detect stacked segments (ordered by first appearance) and reserve a bottom legend strip if present.
    seg_order, seg_labels = [], {}
    for column in columns.values():
        for sid, slbl, _ in column.segments:
            if sid not in seg_labels:
                seg_order.append(sid)
                seg_labels[sid] = slbl
    seg_palette = [c.colors[0], "#6B7780", c.colors[1] if len(c.colors) > 1 else "#0077C8",
                   "#A3ABB1", "#D0D4D7", c.colors[3] if len(c.colors) > 3 else "#FFC72C", "#4A5A67", "#8A97A2"]
    seg_colors = {sid: seg_palette[i % len(seg_palette)] for i, sid in enumerate(seg_order)}
    if seg_order:
        c.bottom -= c.size * 1.6

    half_bar = .33 * pitch
    unit_suffix = (" " + data["unit"]) if "unit" in data else ""

    # Allocate separate top bands for each comparison (think-cell level arrows).
    for comp in comparisons:
        source = columns[comp["from"]]
        target = columns[comp["to"]]
        change = comp["change"]
        prefix = comp["label"] if comp.get("label") else f"{source.label} → {target.label}"
        sep = "  " if comp.get("label") else "   "
        label = f"{prefix}{sep}{_bridge_number(change, signed=True)}{unit_suffix}"
        if comp["percent"] is not None:
            percent = comp["percent"]
            rate = f"{percent:+.2g}" if 0 < abs(percent) < Decimal("0.01") else _bridge_number(Decimal(format(percent, ".2f")), signed=True)
            label += f" ({rate}%)"
        width = measure_text(label, **style)
        if width > c.width:
            raise TemplateInputError("waterfall comparison label exceeds the plot width; widen the chart or shorten the endpoints")
        source_x, target_x = positions[source.id], positions[target.id]
        midpoint = min(c.right - width / 2, max(c.left + width / 2, (source_x + target_x) / 2))
        c.text(label, midpoint, c.top + c.size, "middle")
        line_y = c.top + 1.35 * c.size
        c.path([(source_x, line_y + .4 * c.size), (source_x, line_y),
                (target_x, line_y), (target_x, line_y + .4 * c.size)], c.policy["axis_color"])
        c.top += 2.2 * c.size

    # Allocate separate bands for cross-column span brackets (think-cell range subtotals).
    for br in brackets:
        total_str = _bridge_number(br["total"], signed=True)
        label = f"{br['label']}  {total_str}{unit_suffix}"
        width = measure_text(label, **style)
        if width > c.width:
            raise TemplateInputError(f"waterfall bracket label {br['label']!r} exceeds the plot width")
        left_x = positions[br["from"]] - half_bar
        right_x = positions[br["to"]] + half_bar
        midpoint = min(c.right - width / 2, max(c.left + width / 2, (left_x + right_x) / 2))
        c.text(label, midpoint, c.top + c.size, "middle", color=c.colors[1] if len(c.colors) > 1 else c.colors[0])
        by = c.top + 1.3 * c.size
        c.path([(left_x, by + .35 * c.size), (left_x, by), (right_x, by), (right_x, by + .35 * c.size)],
               c.colors[1] if len(c.colors) > 1 else c.policy["axis_color"], width=1.6)
        c.top += 2.0 * c.size

    c.top += c.size * 1.5
    c.height = c.bottom - c.top
    if c.height < c.size * 3:
        raise TemplateInputError("waterfall plot is too short after allocating labels; increase chart height")
    raw_vals = [float(column.base) for column in columns.values()] + [float(column.level) for column in columns.values()]
    raw_lo, raw_hi = _extent(raw_vals)
    exp_min = float(c.options["axis_min"]) if isinstance(c.options, dict) and "axis_min" in c.options else None
    exp_max = float(c.options["axis_max"]) if isinstance(c.options, dict) and "axis_max" in c.options else None
    low, high, y_ticks = _enclosing_nice_axis(
        raw_lo, raw_hi, integer=_values_are_integers(raw_vals), explicit_min=exp_min, explicit_max=exp_max
    )
    y_scale = [((t - low) / (high - low) if high != low else 0.0, _format_axis_tick(t, "g")) for t in y_ticks]
    c.axes(low, high, tick_format="g", scale=y_scale)

    def ordinate(value):
        return c.bottom - (float(value) - low) / (high - low) * c.height

    if low < 0 < high:
        c.line(c.left, ordinate(0), c.right, ordinate(0))
    previous = None
    for column in columns.values():
        center = positions[column.id]
        base_y, end_y = ordinate(column.base), ordinate(column.level)
        if previous:
            previous_y = ordinate(previous.level)
            c.line(positions[previous.id] + half_bar, previous_y, center - half_bar, previous_y)
        color = c.colors[0]
        if column.kind == "delta":
            color = c.positive if column.amount >= 0 else c.negative
        if column.segments and column.kind in ("start", "subtotal", "total"):
            acc = Decimal(0)
            for s_idx, (sid, _, seg_amt) in enumerate(column.segments):
                sy0 = ordinate(acc)
                acc = _BRIDGE_DECIMALS.add(acc, seg_amt)
                sy1 = ordinate(acc)
                seg_h = abs(sy0 - sy1)
                scolor = seg_colors[sid]
                c.rect(center - half_bar, min(sy0, sy1), 2 * half_bar, seg_h, scolor)
                if s_idx > 0:
                    c.line(center - half_bar, sy0, center + half_bar, sy0, "#FFFFFF", 1.5)
                seg_txt = _bridge_number(seg_amt)
                if seg_h >= c.size * 1.45 and measure_text(seg_txt, **style) <= 2 * half_bar * 0.9:
                    c.text(seg_txt, center, (sy0 + sy1) / 2 + c.size * .35, "middle", color=c.contrast(scolor))
        elif base_y == end_y:
            c.line(center - half_bar, end_y, center + half_bar, end_y, color, 3)
        else:
            c.rect(center - half_bar, min(base_y, end_y), 2 * half_bar, abs(base_y - end_y), color)
        lines, amount = labels[column.id]
        c.text(amount, center, min(base_y, end_y) - c.size * .35, "middle")
        for row, line in enumerate(lines):
            c.text(line, center, c.bottom + c.size * (1.3 + 1.22 * row), "middle")
        previous = column

    if seg_order:
        # Render centered single-row segment legend below category labels.
        ly = c.y + c.h - c.size * .45
        sw = c.size * .75
        gap = c.size * 1.4
        entries = [(seg_colors[sid], seg_labels[sid], measure_text(seg_labels[sid], **style)) for sid in seg_order]
        total_w = sum(sw + c.size * .45 + w for _, _, w in entries) + gap * max(0, len(entries) - 1)
        lx = max(c.x + 4, c.left + (c.width - total_w) / 2)
        for scolor, slbl, w in entries:
            c.rect(lx, ly - sw * .85, sw, sw, scolor)
            c.text(slbl, lx + sw + c.size * .45, ly, "start")
            lx += sw + c.size * .45 + w + gap


def _draw_category_annotations(c, key, data, cats, values, x_positions=None):
    """Allocate top lanes and draw think-cell style diff / CAGR / pp_diff / bracket annotations."""
    anns = data.get("annotations") or []
    if not anns:
        return
    from text_measure import measure_text
    style = dict(size=c.size, family=c.style["font_family"], weight=str(c.style["weight"]))
    cat_index = {name: i for i, name in enumerate(cats)}
    n = len(cats)
    step = c.width / n
    unit_suffix = (" " + data["unit"]) if "unit" in data else ""
    accent = c.colors[1] if len(c.colors) > 1 else c.colors[0]
    stack_total_default = key in {"stacked-column-bar", "proportional-stacked-bar", "marimekko"}
    for ann in anns:
        i1, i2 = cat_index[ann["from"]], cat_index[ann["to"]]
        sref = ann.get("series", "total" if stack_total_default else 0)
        def _val_at(idx):
            return sum(row[idx] for row in values) if sref == "total" else values[sref][idx]
        v1, v2 = _val_at(i1), _val_at(i2)
        kind = ann["type"]
        if kind == "cagr":
            periods = ann["periods"]
            rate = ((v2 / v1) ** (1.0 / periods) - 1.0) * 100.0
            prefix = ann.get("label", "CAGR")
            text = f"{prefix} {rate:+.1f}%"
        elif kind == "pp_diff":
            diff_pp = Decimal(str(v2)) - Decimal(str(v1))
            prefix = ann.get("label", f"{ann['from']} → {ann['to']}")
            text = f"{prefix}  {_bridge_number(diff_pp, signed=True)} pp"
        elif kind == "bracket":
            span_vals = [_val_at(idx) for idx in range(i1, i2 + 1)]
            agg = ann.get("agg", "sum")
            agg_val = sum(span_vals) if agg == "sum" else (sum(span_vals) / len(span_vals))
            val_str = c.fmt(agg_val, unit=data.get("unit", ""))
            text = f"{ann['label']}  {val_str}"
        else:
            change = Decimal(str(v2)) - Decimal(str(v1))
            prefix = ann.get("label", f"{ann['from']} → {ann['to']}")
            text = f"{prefix}  {_bridge_number(change, signed=True)}{unit_suffix}"
            if v1 > 0:
                pct = float(change) * 100.0 / v1
                text += f" ({pct:+.1f}%)"
        tw = measure_text(text, **style)
        if tw > c.width:
            raise TemplateInputError(f"chart annotation {text!r} exceeds plot width; widen chart or shorten label")
        if x_positions is not None:
            x1, x2 = x_positions[i1], x_positions[i2]
        else:
            x1 = c.left + (i1 + .5) * step
            x2 = c.left + (i2 + .5) * step
        if kind == "bracket":
            pad_b = (step * .32) if x_positions is None else 12.0
            x1, x2 = max(c.left, x1 - pad_b), min(c.right, x2 + pad_b)
        mid = min(c.right - tw / 2, max(c.left + tw / 2, (x1 + x2) / 2))
        c.text(text, mid, c.top + c.size, "middle", color=accent)
        ly = c.top + 1.35 * c.size
        c.path([(x1, ly + .4 * c.size), (x1, ly), (x2, ly), (x2, ly + .4 * c.size)], accent, width=1.8)
        if kind != "bracket":
            ah = c.size * .28
            c.path([(x2 - ah, ly + .4 * c.size - ah), (x2, ly + .4 * c.size), (x2 + ah, ly + .4 * c.size - ah)], accent, width=1.8)
        c.top += 2.25 * c.size
    c.height = c.bottom - c.top
    if c.height < c.size * 3:
        raise TemplateInputError("chart plot too short after allocating annotations; increase chart height")


def _symbol_sequence(values, unit):
    """Use the input's round-trippable decimal, even for a subnormal unit."""
    scale = Fraction(str(unit))
    counts = [Fraction(str(value)) / scale for value in values]
    if any(v.denominator != 1 or v < 0 for v in counts) or not 1 <= sum(counts) <= 400:
        raise TemplateInputError("symbol charts need integer counts per symbol_unit, total 1..400; never silently round shares")
    return [i for i, count in enumerate(counts) for _ in range(count.numerator)]


def _draw_symbol_scale(c, data, unit):
    """Keep the quantity per mark visible independently of the category legend."""
    number = str(unit).removesuffix(".0")
    if type(unit) is int and len(number) > 16:
        # Compress only exact trailing zeros. Converting a large integer to
        # float or applying the chart's decimals setting would change its value.
        digits = number.rstrip("0")
        compact = f"{digits}e+{len(number) - len(digits)}"
        if len(compact) < len(number):
            number = compact
    label = f"每个标记代表 {number}" + (f" {data['unit']}" if "unit" in data else "")
    cats = data["categories"]
    # The formula strip has advanced top. Keep [baseline - 1em, baseline
    # + .3em] clear, including the Y caption drawn above the final plot.
    if c.scenario:
        c.top = max(c.top, c.y + 1.9 * c.size)
    baseline = c.top + c.size
    center = c.x + c.w / 2
    c.top += 1.5 * c.size
    if c.options.get("y_label"):
        from text_measure import measure_text
        caption_width = measure_text(c.options["y_label"], size=max(12, c.size - 1),
                                     family=c.style["font_family"], weight="700")
        half = c.text_width(label) / 2
        after_caption = c.left + caption_width + .2 * c.size + half
        if after_caption + half <= c.x + c.w:
            center = max(center, after_caption)
        else:
            c.top += 1.5 * c.size
    if c.options.get("x_label") and len(cats) > 1 and c.legend_position in {"bottom", "direct"}:
        c.bottom -= .3 * c.size
    c.height = c.bottom - c.top
    if c.legend_position == "right" and len(cats) > 1:
        from presentation_chart_chrome import chart_chrome, render_chrome
        chrome = chart_chrome((c.x, c.top, c.w, c.height), None, cats, c.style, position="right")
        c.right = min(c.right, c.x + c.w - chrome["right"])
        c.width = c.right - c.left
        render_chrome(c.node, chrome, c.colors)
    else:
        c.legend(cats)
    if min(c.width, c.height) < c.size * 1.5:
        raise TemplateInputError("symbol unit leaves insufficient plot area; enlarge the container")
    c.text(label, center, baseline, "middle")


def _label_span(c, label):
    """Left/right extents of a centre-anchored label in the chart's font."""
    from text_measure import measure_text

    advance = measure_text(label, size=c.size, family=c.style["font_family"],
                           weight=str(c.style["weight"]), include_headroom=False)
    # Rounded outwards from single-line PowerPoint bounds relative to glyph
    # advance. The two sides need different reserves, even for centred Han.
    if all("\u4e00" <= ch <= "\u9fff" for ch in label):
        left, right = .025, .325
    elif all(ch in "0123456789.,+-%−" for ch in label):
        left, right = .15, .45
    else:
        left, right = .25, .55
    half = c.text_width(label) / 2
    return max(half, advance / 2 + c.size * left), max(half, advance / 2 + c.size * right)


def _legend_extent(c, series):
    return max(c.text_width(s["name"]) for s in series) + 2.5 * c.size


def _label_rows(spans, gap, maximum):
    """Greedy interval colouring at the widest feasible step, then tighten it."""
    order = sorted(range(len(spans)), key=lambda i: i * maximum - spans[i][0])
    for count in range(1, min(len(spans), 3) + 1):
        ends, lanes = [-math.inf] * count, [0] * len(spans)
        for i in order:
            left, right = spans[i]
            start = i * maximum - left
            row = i % count
            if ends[row] > start:
                row = ends.index(min(ends))
                if ends[row] > start:
                    break
            ends[row] = i * maximum + right + gap
            lanes[i] = row
        else:
            step, prior = 0., {}
            for i, row in enumerate(lanes):
                if row in prior:
                    j = prior[row]
                    step = max(step, (spans[j][1] + gap + spans[i][0]) / (i - j))
                prior[row] = i
            return lanes, step
    raise TemplateInputError("chart category label count exceeds chart capacity; enlarge the container")


def _category_lanes(c, categories, ticks=(), series=(), direct=False, readouts=(), totals=(), min_step=0.):
    """Fit whole category labels on the column centres before placing any marks."""
    n, size = len(categories), c.size
    gap = .2 * size
    spans = [_label_span(c, label) for label in categories]
    tick_margin = max(c.text_width(label) for _, label in ticks) + .5 * size + gap if ticks else gap
    below, right_margin = False, gap
    if len(series) > 1 and c.legend_position == "right":
        right_margin = _legend_extent(c, series)
    elif len(series) > 1 and c.legend_position == "direct" and direct and not readouts:
        right_margin = max(c.x + c.w - c.right, _legend_extent(c, series) - 2 * size + 12)
    elif len(series) > 1 and c.legend_position in {"bottom", "direct"}:
        below = not readouts or c.legend_position == "bottom"
    # Readouts and column totals have one row per series / aggregation,
    # anchored on the same group centres. Keys belong to their own row.
    strips = []
    for key, row in zip(series, readouts):
        start = c.x + gap
        if len(series) > 1 and c.legend_position != "right":
            start += 1.65 * size + c.text_width(key["name"])
        strips.append((start, [_label_span(c, label) for label in row]))
    total_spans = [_label_span(c, label) for label in totals]
    if total_spans:
        strips.append((c.x + gap, total_spans))

    # A category centre is L + (i + .5) * step. Eliminate L between
    # horizontal constraints to find all feasible step lengths.
    minimum, maximum = max(1.25 * size, min_step), c.w / n
    if total_spans and ticks:
        minimum = max(minimum, 2 * (total_spans[0][0] + gap))
        minimum = max(minimum, (max(max(span) for span in total_spans) + gap) / .65)
    end = c.x + c.w - right_margin
    lower = [(0., c.x + tick_margin)]
    upper = [(float(n), end)]
    for i, (left, right) in enumerate(spans):
        lower.append((i + .5, c.x + gap + left))
        upper.append((i + .5, end - right))
    for start, strip in strips:
        lower.append((.5, start + strip[0][0]))
        upper.append((n - .5, end - strip[-1][1]))
        for prev, nxt in pairwise(strip):
            minimum = max(minimum, prev[1] + gap + nxt[0])
    axis_name = c.options.get("x_label")
    axis_left, axis_right = _label_span(c, axis_name) if axis_name else (0., 0.)
    if axis_name:
        lower.append((n / 2, c.x + gap + axis_left))
        upper.append((n / 2, end - axis_right))
    if c.options.get("y_label") and ticks:
        upper.append((0., end - gap - c.text_width(c.options["y_label"])))
    for a, lo in lower:
        for b, hi in upper:
            if b > a:
                maximum = min(maximum, (hi - lo) / (b - a))
            elif b < a:
                minimum = max(minimum, (hi - lo) / (b - a))
            elif lo > hi:
                maximum = 0.
    if maximum < minimum:
        raise TemplateInputError("chart category label count exceeds chart capacity; enlarge the container")
    lanes, required = _label_rows(spans, gap, maximum)
    step = max(required, minimum, min(maximum, c.width / n))
    origin = (c.left + c.right - n * step) / 2
    left = max(max(lo - a * step for a, lo in lower),
               min(origin, min(hi - b * step for b, hi in upper)))
    if ticks and c.options.get("y_label"):
        c.y_label_x = left + gap
    corner = step / 2 >= spans[0][0] + gap

    def clear(lo, hi):
        return all(left + (i + .5) * step + right + gap <= lo or
                   left + (i + .5) * step - span - gap >= hi
                   for i, (span, right) in enumerate(spans))

    base = 1.8 if ticks else 1.
    if (not max(lanes) and not readouts and abs(left - c.left) < 1e-8 and abs(n * step - c.width) < 1e-8
            and (not ticks or (corner and not axis_name))):
        base = 1.3 if ticks else 1.
        if not below:
            return [base] * n
        # A full-width legend may still sit directly below a middle category.
        half = (sum(c.text_width(s["name"]) for s in series) + size * (2.5 * len(series) - 1)) / 2
        if clear(c.x + c.w / 2 - half, c.x + c.w / 2 + half):
            return [base] * n
    c.left, c.right = left, left + n * step
    offsets = [base + row * 1.5 for row in lanes]
    footer = (1.5 if axis_name else 0.) + (2. if below else .5)
    if below and readouts:
        footer += 1.5 * (len(readouts) - 1)
    limit = c.y + c.h - size * (max(offsets) + footer)
    c.bottom = min(c.bottom, limit) if c.bottom - c.top >= 1.5 * size else limit
    if ticks and not (c.scenario or c.data.get("formulas") or c.data.get("annotations")):
        needed = 1.5 * size / (ticks[-1][0] - ticks[0][0]) if len(ticks) > 1 else 1.5 * size
        if c.bottom - c.top < needed and (not readouts or below):
            middle = left + n * step / 2
            displaced = axis_name and not max(lanes)
            if corner and base == 1.8 and (not displaced or clear(middle - axis_left, middle + axis_right)):
                offsets = [offset - .5 for offset in offsets]
                # The original 1.3em tick baseline puts the axis name at
                # 2.4em. Reuse it only between horizontally separate labels.
                limit += (.9 if displaced else .5) * size
            # Reclaim unused padding while preserving title and legend rows.
            c.bottom = limit
            top = 2.2 if c.title else .7
            if len(series) > 1 and c.legend_position == "top":
                top = 4.3 if c.title else 2.3
            head = c.y + size * (top + (.75 if c.options.get("y_label") else 0.))
            c.top = max(head, min(c.top, c.bottom - needed - 1e-6))
    c.tick_offset = max(offsets)
    c.reserve_ticks()
    return offsets


def _column_label(c, value):
    return c.fmt(value) if c.options.get("number_format") else _bridge_number(Decimal(str(value)))


def _segment_label(c, value, total):
    if c.label_content not in {"percent", "both"}:
        return c.fmt(value)
    if total <= 0:
        raise TemplateInputError("chart segment percentages require a positive category total")
    share = f"{Decimal(str(value)) * 100 / total:.0f}%"
    return share if c.label_content == "percent" else f"{c.fmt(value)} ({share})"


def _group_step(c, values, labels, height, extent):
    """A shorter bar's label must also clear the side of the taller neighbour."""
    step, band, gap = 0., .7 / len(values), .2 * c.size
    prior = []
    for i, column in enumerate(zip(*values)):
        for j, value in enumerate(column):
            x = i + .15 + (j + .5) * band
            y = -max(value, 0) / extent * height
            left, right = _label_span(c, labels[j][i])
            step = max(step, (left + gap) / x, (right + gap) / (len(values[0]) - x))
            for px, py, pr in prior:
                if abs(y - py) < 1.5 * c.size:
                    step = max(step, (pr + left + gap) / (x - px))
                if y != py:
                    step = max(step, ((pr if y < py else left) + gap) / (x - px - band / 2))
            prior.append((x, y, right))
    return step


def _segment_fits(c, height, band, label):
    from text_measure import measure_text

    size = max(12, c.size - 1)
    min_h = max(1.5 * c.size if c.legend_position == "direct" else 0., 1.35 * size)
    return (height >= min_h and
            measure_text(label, size=size, family=c.style["font_family"], weight="700") <= band - 6)


def _column_readouts(c, cats, ticks, series, values, stacked, extent, totals, labels):
    """Keep the original labels if every requested reading fits its own mark."""
    # This dry run does not draw or mutate the canvas. Category packing can
    # change both dimensions, even when the text requested is unchanged.
    probe = copy.copy(c)
    try:
        _category_lanes(probe, cats, ticks, series, stacked, totals=totals)
        band = .7 * probe.width / len(cats)
        height = probe.height - c.size * (1.4 + 2.25 * len(c.data.get("annotations") or []))
        probe.height = height
        probe.spaced_ticks(ticks, False)
        if stacked:
            if all(_segment_fits(c, height * (v / extent), band, label)
                   for row, strings in zip(values, labels) for v, label in zip(row, strings)):
                return [], 0.
        else:
            step = _group_step(probe, values, labels, height, extent)
            if step > probe.width / len(cats):
                _category_lanes(copy.copy(c), cats, ticks, series, min_step=step)
            return [], step
    except TemplateInputError:
        pass
    if len(series) > 1 and c.legend_position == "none":
        raise TemplateInputError("chart column labels exceed chart capacity; enlarge the container")
    return labels, 0.


def _draw_column_readouts(c, series, readouts, *, centres=()):
    """Integrate series names, colour keys and values in the declared legend."""
    size, position = c.size, c.legend_position
    body = (len(readouts) - 1) * 1.5 * size
    if position == "bottom" and len(series) > 1:
        baseline = c.y + c.h - .5 * size - body
    else:
        baseline = c.top
        if not c.data.get("formulas"):
            if position == "top":
                baseline -= 1.9 * size
            if c.options.get("y_label"):
                baseline -= 1.1 * size
        if c.scenario:
            baseline = max(baseline, c.y + 2.8 * size)
        c.top = baseline + body + (1.95 if c.options.get("y_label") else 1.2) * size
        c.reserve_ticks()
    key_x = c.x + c.w - _legend_extent(c, series) + .5 * size if position == "right" else c.x + .2 * size
    for j, row in enumerate(readouts):
        y = baseline + j * size * 1.5
        if len(series) > 1:
            c.rect(key_x, y - .7 * size, .65 * size, .65 * size, c.colors[j % 6])
            c.text(series[j]["name"], key_x + .95 * size, y)
        for i, label in enumerate(row):
            x = centres[i] if centres else c.left + (i + .5) * c.width / len(row)
            c.text(label, x, y, "middle")


_HORIZONTAL_BARS = {"bar", "ordered-bar", "paired-bar", "diverging-bar",
                    "diverging-stacked-bar", "population-pyramid", "spine", "proportional-stacked-bar"}
_NORMALIZED_BARS = {"proportional-stacked-bar", "spine"}


def _share_text(c, value, total):
    """Percent from the original denominator, including very small nonzero parts."""
    if total <= 0 or value < 0 or value > total:
        raise TemplateInputError("chart percentage needs a nonnegative part and a positive denominator")
    digits = c.decimals or 0
    unit = Decimal(1).scaleb(-digits)
    rounded = (value * 100 / total).quantize(unit)
    if value and not rounded:
        return f"<{unit:.{digits}f}%"
    if value < total and rounded == 100:
        return f">{100 - unit:.{digits}f}%"
    return f"{rounded:.{digits}f}%"


def _bar_number(c, value, *, signed=False):
    """Round once in decimal, preserving a real zero and the sign of tiny readings."""
    fmt, digits = c.number_format, c.decimals
    if digits is None and fmt in {"auto", "signed"}:
        return c.fmt(value, signed=signed)
    if digits is None:
        digits = 1 if fmt in {"percent", "pp"} or value != value.to_integral_value() else 0
    money = c.data.get("unit")
    prefix = (money if money in {"$", "¥", "€", "£"} else "¥") if fmt == "currency" else ""
    suffix = {"percent": "%", "pp": " pp"}.get(fmt, "")
    pattern = ("," if fmt in {"currency", "comma"} else "") + f".{digits}f"
    amount = format(value.copy_abs(), pattern)
    if value and not Decimal(amount.replace(",", "")):
        threshold = prefix + format(Decimal(1).scaleb(-digits), pattern) + suffix
        return f"-{threshold}<值<0" if value < 0 else f"0<值<{threshold}"
    sign = "-" if value < 0 else "+" if value and (signed or fmt in {"signed", "pp"}) else ""
    return sign + prefix + amount + suffix


def _part_text(c, cat, value, total, mode, *, signed=False):
    literal = _bar_number(c, value, signed=signed)
    if mode == "category_value":
        return f"{cat} {literal}"
    if mode in {"percent", "both"}:
        if total is None:
            if c.number_format == "percent":
                return literal
            if c.data.get("unit") in {"%", "％"} and c.number_format not in {"pp", "currency"}:
                return literal + "%"
            raise TemplateInputError("chart share labels require an explicit percentage unit or a normalized stack")
        pct = _share_text(c, value, total)
        return pct if mode == "percent" else f"{literal} ({pct})"
    return literal


def _horizontal_ticks(c, ticks, length):
    """Keep ends and zero. Optimise spacing over the at-most-eight grid points."""
    spans = [_label_span(c, label) for _, label in ticks]
    fixed = {0, len(ticks) - 1} | {i for i, (_, t) in enumerate(ticks) if t in {"0", "0%"}}
    optional = [i for i in range(len(ticks)) if i not in fixed]
    for count in reversed(range(len(optional) + 1)):
        candidates = []
        for extra in combinations(optional, count):
            pick = sorted(fixed.union(extra))
            dist = [(ticks[j][0] - ticks[i][0]) * length for i, j in pairwise(pick)]
            if all(d >= spans[i][1] + spans[j][0] + .2 * c.size for d, (i, j) in zip(dist, pairwise(pick))):
                candidates.append((-min(dist, default=0.), sum(d * d for d in dist), pick))
        if candidates:
            return [ticks[i] for i in min(candidates)[2]]
    raise TemplateInputError("outer numeric ticks overlap; enlarge the chart container")


def _bar_key_rows(c, names, key):
    """Pack complete legend entries into the fewest consecutive rows."""
    if len(names) < 2 or key in {"right", "none"}:
        return []
    rows = [[]]
    used = 0.
    for i, name in enumerate(names):
        entry = c.text_width(name) + 1.5 * c.size
        if entry > c.w:
            return None
        if used and used + entry > c.w:
            rows.append([])
            used = 0.
        rows[-1].append((i, name, entry))
        used += entry + c.size
    if len(rows) > 1 and key == "top" and (c.scenario or c.data.get("formulas")):
        return None
    return rows


def _draw_bar_key(c, names, rows, *, mosaic=False, inset=0.):
    if len(rows) <= 1 and not inset:
        c.legend(names, stacked_columns=mosaic)
        return
    size = c.size
    y = c.y + (3.1 if c.title else 1.1) * size if c.legend_position == "top" else (
        c.y + c.h - (.5 + 1.5 * (len(rows) - 1)) * size)
    for index, row in enumerate(rows):
        width = sum(entry for _, _, entry in row) + (len(row) - 1) * size
        x = c.x + (c.w - width - (inset if index == len(rows) - 1 else 0.)) / 2
        for i, name, entry in row:
            c.rect(x, y - .7 * size, .65 * size, .65 * size, c.colors[i % 6])
            c.text(name, x + size, y)
            x += entry + size
        y += 1.5 * size


def _horizontal_frame(c, cats, names, bounds, ticks, labels, totals, stacked, references, *, edge=None):
    """Solve the plot and its margins together for each permitted label position."""
    from text_measure import measure_text

    size, gap = c.size, c.size * .2
    n, m = len(cats), len(names)
    axis_size = max(12, size - 1)  # Match _Canvas.draw_axis_labels, including the bold face.
    axis_width = max((measure_text(c.options[k], size=axis_size, weight="700", family=c.style["font_family"])
                      + 1.1 * axis_size for k in ("x_label", "y_label") if c.options.get(k)), default=0.)
    category_width = max(map(c.text_width, cats)) + gap
    tick_left = _label_span(c, ticks[0][1])[0]
    tick_right = _label_span(c, ticks[-1][1])[1]
    last_pos = ticks[-1][0]
    if edge:
        extra = sum(_label_span(c, edge[1])) + gap
        if edge[0] == 0:
            tick_left += extra
        else:
            tick_right += extra
            last_pos = 1.
    spans = [[max(_label_span(c, t)) for t in row] for row in labels]
    positions = ["plain"] if not labels else ["inside", "table"] if stacked else ["outside", "inside", "table"]
    if labels and not bounds:
        positions = ["table"]
    keys = [c.legend_position]
    if m > 1 and c.legend_position == "bottom" and not c.options.get("legend_position"):
        keys.append("right")
    for mode, key in ((p, k) for k in keys for p in positions):
        table = mode == "table"
        if table and m > 1 and key == "none":
            continue
        if references and labels and not table:
            continue
        legend = m > 1 and key != "none" and not table
        rows = _bar_key_rows(c, names, key) if legend else []
        if rows is None:
            continue
        extra_rows = max(0, len(rows) - 1)
        side = _legend_extent(c, c.data["series"]) if legend and key == "right" else 0.
        pads = [0., 0.]
        if mode == "outside":
            for row, segments in zip(spans, bounds):
                for radius, (a, b) in zip(row, segments):
                    sign = int(b >= a)
                    pads[sign] = max(pads[sign], 2 * radius + 2 * gap)
        columns = []
        if table:
            for name, row in zip(names, spans):
                head = name if m > 1 else ""
                width = max(2 * max(row), c.text_width(head) + 1.5 * size if head else 0.)
                columns.append((head, width))
        if totals:
            width = max(c.text_width("合计") + size, 2 * max(max(_label_span(c, t)) for t in totals))
            columns.append(("合计", width))
        width = sum(w + .5 * size for _, w in columns)
        headers = any(name for name, _ in columns)
        end = c.x + c.w - side - gap
        label_pad = (.65 if bounds else 1.) * size + pads[0]
        low = c.x + max(category_width + label_pad, tick_left + gap)
        high = end - width - pads[1]
        if high - low < size * 1.5:
            continue
        top = c.top + (1.5 * size * extra_rows if key == "top" else 0.)
        bottom_key = (legend and key in {"bottom", "direct"}) or (headers and key == "bottom")
        header_y = c.y + c.h - .5 * size
        key_inset = 0.
        if headers and key == "bottom" and rows:
            right_space = (c.w - sum(w + size for _, _, w in rows[-1]) + size) / 2
            if right_space < width <= 2 * right_space:
                key_inset = width
            elif right_space < width:
                header_y -= 1.5 * size * len(rows)
                extra_rows += 1
        if headers and key != "bottom":
            if key == "top" and not legend:
                header_y = c.y + size * (3.1 if c.title else 1.1)
            else:
                header_y = top
                top += 1.5 * size
        if key == "top" and not headers and not legend and not c.data.get("formulas"):
            top -= 2 * size
        footer = 1.35 + (1.5 if c.options.get("x_label") else 0.) + (2. if bottom_key else .5)
        if bottom_key:
            footer += 1.5 * extra_rows
        bottom = c.y + c.h - size * footer
        # Numeric ticks are below the bars and any row readings. Only a
        # vertically centred right legend can still occupy their last row.
        if last_pos > 0:
            limit = c.x + c.w - gap
            if side and bottom + size * .35 < c.y + (c.h + m * size * 1.5) / 2:
                limit -= side
            high = min(high, low + (limit - tick_right - low) / last_pos)
            if high - low < 1.5 * size:
                continue
        minimum = size * 1.5
        if mode == "inside":
            minimum = max(minimum, 2 * size * (1 if stacked else m))
        elif mode == "outside" and m > 1:
            minimum = 1.5 * size * m / .7
        if not (c.scenario or c.data.get("formulas")):
            last = c.y + size if c.title else c.y - size
            if key == "top" and legend:
                last = c.y + size * ((3.1 if c.title else 1.1) + 1.5 * extra_rows)
            if headers and key != "bottom":
                last = max(last, header_y)
            first = max(c.y + .2 * size, last + .5 * size)
            if c.options.get("y_label"):
                first = max(c.y + 1.45 * size, last + 1.95 * size)
            top = max(first, min(top, bottom - minimum * n - 1e-6))
        name_y = top - .45 * size
        step = (bottom - top) / n
        band = .7 * step / (1 if stacked else m)
        if step < size * 1.5 or (mode == "inside" and band < 1.4 * size):
            continue
        if mode == "outside" and m > 1 and band < 1.5 * size:
            continue
        if mode == "inside" and any(abs(b - a) * (high - low) < 2 * (r + gap)
                                    for row, bars in zip(spans, bounds) for r, (a, b) in zip(row, bars)):
            continue
        if axis_width > high - low:
            continue
        try:
            axis = _horizontal_ticks(c, ticks, high - low)
        except TemplateInputError:
            continue
        if (not labels and not totals and not references and axis_width <= c.width
                and c.left >= low and c.right <= high):
            try:
                axis = _horizontal_ticks(c, ticks, c.width)
            except TemplateInputError:
                pass
            else:
                low, high = c.left, c.right
        c.left, c.right, c.width = low, high, high - low
        c.top, c.bottom, c.height = top, bottom, bottom - top
        c.legend_position = key
        c.tick_offset = 1.35
        c.y_label_baseline = name_y
        c.y_label_x = c.left + gap
        key_x = end - width
        centres = []
        for j, (name, w) in enumerate(columns):
            key_x += .5 * size
            x = key_x + w / 2
            centres.append(x)
            if name:
                if table and j < m:
                    c.rect(key_x, header_y - .7 * size, .65 * size, .65 * size, c.colors[j % 6])
                    c.text(name, key_x + size, header_y)
                else:
                    c.text(name, x, header_y, "middle")
            key_x += w
        if legend:
            _draw_bar_key(c, names, rows, inset=key_inset)
        return mode, axis, centres, low - label_pad, spans
    raise TemplateInputError("chart horizontal labels exceed chart capacity; enlarge the container")


def _bar_axis(c, zero, axis, edge):
    """Draw the origin at the actual baseline even for asymmetric signed domains."""
    origin = c.left + zero * c.width
    c.line(c.left, c.bottom, c.right, c.bottom)
    c.line(origin, c.top, origin, c.bottom, c.colors[0] if zero else None, 1.5 if zero else None)
    for pos, text in axis:
        x = c.left + pos * c.width
        if c.gridlines and pos != zero:
            c.line(x, c.top, x, c.bottom, c.policy["grid_color"])
        c.text(text, x, c.bottom + c.size * c.tick_offset, "middle")
    if edge:
        # A nice-number lattice can have no tick at all on the shorter side.
        # Label its real endpoint, with a short leader when zero is too close.
        pos, text = edge
        end = c.left + pos * c.width
        pad = _label_span(c, "0")[pos] + _label_span(c, text)[1 - pos] + .2 * c.size
        x = max(end, origin + pad) if pos else min(end, origin - pad)
        c.line(end, c.bottom, x, c.bottom + .32 * c.size)
        c.text(text, x, c.bottom + c.size * c.tick_offset, "middle")


def _horizontal_bars(c, key, cats, series, values):
    """Separate signed geometry from the numbers attested by the source."""

    if c.data.get("annotations"):
        raise TemplateInputError("chart horizontal category annotations need row-oriented brackets")
    normalized = key in _NORMALIZED_BARS
    mirror = key == "population-pyramid"
    stacked = normalized or mirror or key == "diverging-stacked-bar"
    if c.options.get("show_totals") and not stacked:
        raise TemplateInputError("chart horizontal totals require stacked data")
    mode = c.options.get("label_content", "percent" if normalized else "value")
    names = [s["name"] for s in series]
    n, m = len(cats), len(values)
    raw = [[Decimal(str(v)) for v in row] for row in values]
    with localcontext(Context(prec=640)):
        sums = [sum(col) for col in zip(*raw)]
        totals = [_bar_number(c, v) for v in sums] if c.options.get("show_totals") else []
        labels = []
        if c.options.get("show_values"):
            labels = [[_part_text(c, cat, v, total if normalized else None, mode, signed=key == "diverging-bar")
                       for cat, v, total in zip(cats, row, sums)] for row in raw]
        endpoints = []
        pos, neg = [Decimal(0)] * n, [Decimal(0)] * n
        for j, row in enumerate(raw):
            bars = []
            for i, value in enumerate(row):
                val = -value if mirror and j == 0 else value
                sign = pos if val >= 0 else neg
                a = sign[i] if stacked else Decimal(0)
                sign[i] = b = a + val
                bars.append((float(100 * a / sums[i]), float(100 * b / sums[i])) if normalized else (float(a), float(b)))
            endpoints.append(bars)
    domain = [p for row in endpoints for segment in row for p in segment]
    if not all(map(math.isfinite, domain)):
        raise TemplateInputError("chart axis exceeds the supported numeric range")
    references = c.references
    lo, hi = _reference_extent(c, domain)
    if mirror and any(domain):
        lo, hi = -max(-lo, hi), max(-lo, hi)
        if not math.isfinite(hi - lo):
            raise TemplateInputError("chart axis exceeds the supported numeric range")
    ticks = c.axis_ticks(lo, hi)
    edge = None
    if not references and not any(domain):
        ticks = [(0., "0")]
    elif mirror:
        ticks = [(x, text.lstrip("-")) for x, text in ticks]
    elif normalized:
        ticks = [(x, text + "%") for x, text in ticks]
    elif lo < 0 < hi:
        if ticks[0][1] == "0":
            edge = (0, _format_axis_tick(lo))
        elif ticks[-1][1] == "0":
            edge = (1, _format_axis_tick(hi))
    bounds = [[((a - lo) / (hi - lo), (b - lo) / (hi - lo)) for a, b in row] for row in endpoints]
    placement, axis, centres, category_x, spans = _horizontal_frame(
        c, cats, names, bounds, ticks, labels, totals, stacked, references, edge=edge)
    _bar_axis(c, -lo / (hi - lo), axis, edge)
    step = c.height / n
    band = step * .7 / (1 if stacked else m)
    for i, cat in enumerate(cats):
        c.text(cat, category_x, c.top + (i + .5) * step + .3 * c.size, "end")
    for j, row in enumerate(bounds):
        for i, (a, b) in enumerate(row):
            x0, x1 = c.left + a * c.width, c.left + b * c.width
            if x0 == x1 and raw[j][i]:
                raise TemplateInputError("chart bar exceeds the supported numeric range")
            y = c.top + (i + .15) * step + (0 if stacked else j * band)
            fill = c.colors[j % 6]
            if m == 1 and not stacked:
                fill = c.cat_color(cats[i], fill)
            if key == "diverging-bar" and m == 1 and not c.highlight_categories:
                fill = c.positive if b >= a else c.negative
            c.rect(min(x0, x1), y, abs(x1 - x0), band, fill)
            if labels:
                cy = y + band / 2
                color = c.text_color
                if placement == "inside":
                    x, color = (x0 + x1) / 2, c.contrast(fill)
                elif placement == "outside":
                    x = x1 + (1 if b >= a else -1) * (spans[j][i] + .2 * c.size)
                else:
                    x, cy = centres[j], c.top + (i + .5) * step
                c.text(labels[j][i], x, cy + .35 * c.size, "middle", color)
    for i, label in enumerate(totals):
        c.text(label, centres[-1], c.top + (i + .5) * step + .35 * c.size, "middle")
    if references:
        c.reference_scale = dict(horizontal=True, lo=lo, hi=hi, grouped=not stacked, step=step,
                                 scale_v=lambda v: c.left + (v - lo) / (hi - lo) * c.width)


def _mosaic_rows(spans, centres, gap, limit=3):
    """Partition intact variable-width labels, anchored to their actual column."""
    lanes = [0] * len(spans)
    ends = [-math.inf] * limit
    for i in sorted(range(len(spans)), key=lambda j: centres[j] - spans[j][0]):
        start = centres[i] - spans[i][0]
        for lane, end in enumerate(ends):
            if end <= start:
                lanes[i] = lane
                ends[lane] = centres[i] + spans[i][1] + gap
                break
        else:
            raise TemplateInputError("chart mosaic labels exceed chart capacity; enlarge the container")
    return lanes


def _mosaic_frame(c, cats, series, columns, heights, labels, totals):
    """Maximise the span without stretching any category or rounding a cell up."""
    size, gap, m = c.size, .2 * c.size, len(series)
    key = c.legend_position
    fractions = [(a + b) / 2 for a, b in pairwise(columns)]
    cat_spans = [_label_span(c, cat) for cat in cats]
    total_spans = [_label_span(c, t) for t in totals]
    spans = [[_label_span(c, label) for label in row] for row in labels]
    for table in (False, True):
        if table and (not labels or (key == "none" and m > 1)):
            continue
        rows = _bar_key_rows(c, [s["name"] for s in series], key) if not table and key != "direct" else []
        if rows is None:
            continue
        side = m > 1 and (key == "right" or (key == "direct" and not table))
        end = c.x + c.w - (_legend_extent(c, series) if side else gap)
        lower, upper = [(0., c.x + gap)], [(1., end)]
        if c.options.get("x_label"):
            left, right = _label_span(c, c.options["x_label"])
            lower.append((.5, c.x + gap + left))
            upper.append((.5, end - right))
        if c.options.get("y_label"):
            upper.append((0., end - c.text_width(c.options["y_label"]) - .5 * size))
        for row in (cat_spans, total_spans):
            for pos, (left, right) in zip(fractions, row):
                lower.append((pos, c.x + gap + left))
                upper.append((pos, end - right))
        if table:
            for name, row in zip(series, spans):
                key_end = c.x + gap
                if key != "right" and m > 1:
                    key_end += c.text_width(name["name"]) + 1.65 * size
                lower.append((fractions[0], key_end + row[0][0]))
                upper.append((fractions[-1], end - row[-1][1]))
        width = min((hi - lo) / (b - a) for a, lo in lower for b, hi in upper if b > a)
        origin = max(lo - pos * width for pos, lo in lower)
        if width < size * 1.5 or origin > min(hi - pos * width for pos, hi in upper) + 1e-8:
            continue
        centres = [origin + width * f for f in fractions]
        lanes = _mosaic_rows(cat_spans, centres, gap)
        tops = _mosaic_rows(total_spans, centres, gap)
        if table:
            for row in spans:
                _mosaic_rows(row, centres, gap, 1)
        bottom_rows = (m if table else len(rows)) if key == "bottom" and m > 1 else 0
        offset = 1.35 + 1.5 * max(lanes)
        footer = offset + .5 + 1.5 * (bottom_rows + bool(c.options.get("x_label")))
        bottom = c.y + c.h - size * footer
        top_rows = (1 + max(tops)) if tops else 0
        head = size * (2.25 * len(c.data.get("annotations") or []) + 1.5 * top_rows)
        top = c.top + (1.5 * size * max(0, len(rows) - 1) if key == "top" else 0.)
        height = bottom - top - head
        if not table and any(height * ratio < 1.4 * size or width * (b - a) < 2 * (max(span) + gap)
                             for row, weights in zip(spans, heights)
                             for span, ratio, (a, b) in zip(row, weights, pairwise(columns))):
            continue
        c.left, c.right, c.width = origin, origin + width, width
        c.top = top
        c.bottom, c.tick_offset = bottom, offset
        if table:
            _draw_column_readouts(c, series, labels, centres=centres)
        c.y_label_baseline = c.top - .45 * size
        c.reserve_ticks()
        return table, centres, lanes, tops, rows
    raise TemplateInputError("chart mosaic labels exceed chart capacity; enlarge the container")


def _marimekko(c, data, cats, series, values):
    mode = c.options.get("label_content", "both")
    with localcontext(Context(prec=640)):
        raw = [[Decimal(str(v)) for v in row] for row in values]
        sums = [sum(col) for col in zip(*raw)]
        grand = sum(sums)
        columns = [0.]
        before = Decimal(0)
        for total in sums:
            before += total
            columns.append(float(before / grand))
        if any(a >= b for a, b in pairwise(columns)):
            raise TemplateInputError("chart mosaic widths exceed the supported numeric range")
        heights = [[float(v / total) for v, total in zip(row, sums)] for row in raw]
        totals, labels = [], []
        if c.options.get("show_totals"):
            totals = [f"{_bar_number(c, total)} ({_share_text(c, total, grand)})" for total in sums]
        if c.options.get("show_values"):
            labels = [[_part_text(c, cat, v, total, mode) for cat, v, total in zip(cats, row, sums)] for row in raw]
    table, centres, lanes, tops, rows = _mosaic_frame(c, cats, series, columns, heights, labels, totals)
    if data.get("annotations"):
        _draw_category_annotations(c, "marimekko", data, cats, values, x_positions=centres)
    if totals:
        c.top += c.size * 1.5 * (1 + max(tops))
        c.reserve_ticks()
        for text, x, lane in zip(totals, centres, tops):
            c.text(text, x, c.top - c.size * (.5 + lane * 1.5), "middle")
    for i, ((a, b), x) in enumerate(zip(pairwise(columns), centres)):
        left, width = c.left + c.width * a, c.width * (b - a)
        y = c.bottom
        for j, row in enumerate(heights):
            height, fill = c.height * row[i], c.colors[j % 6]
            if height > 0:
                c.add("rect", {"x": left, "y": y - height, "width": width, "height": height, "fill": fill,
                               "stroke": "#FFFFFF", "stroke-width": min(.8, .1 * min(width, height))})
            elif raw[j][i]:
                raise TemplateInputError("chart mosaic heights exceed the supported numeric range")
            if labels and not table:
                c.text(labels[j][i], x, y - height / 2 + c.size * .35, "middle", c.contrast(fill))
            if i == len(cats) - 1 and c.legend_position == "direct" and not table:
                c._direct_anchors.append((series[j]["name"], left + width if height else None, y - height / 2, fill))
            y -= height
        c.text(cats[i], x, c.bottom + c.size * (1.35 + 1.5 * lanes[i]), "middle")
    if not table:
        _draw_bar_key(c, [s["name"] for s in series], rows, mosaic=True)


def _category(c, key, data, options, *, numeric_bins=False):
    if key == "waterfall" and "steps" in data:
        _draw_bridge(c, data)
        return
    cats, series = data["categories"], data["series"]
    values = [s["values"][:] for s in series]
    if key.startswith("ordered-"):
        order = sorted(range(len(cats)), key=lambda i: values[0][i], reverse=True)
        cats, values = [cats[i] for i in order], [[row[i] for i in order] for row in values]
    n, m = len(cats), len(values)
    palette = c.colors
    if key == "column-line":
        _combo(c, data, options)
        return
    if key in {"pie", "doughnut", "gridplot", "arc", "isotype", "grouped-symbol"}:
        if (c.data.get("formulas") and options.get("x_label")
                and c.legend_position in {"bottom", "direct"} and key not in {"pie", "doughnut"}):
            c.bottom -= .4 * c.size
            c.reserve_ticks()
        total = sum(values[0])
        if key in {"pie", "doughnut"}:
            is_pct_declared = (
                str(data.get("unit") or "").strip() == "%"
                or (str(options.get("number_format") or "").strip().lower() == "percent" and total <= 200.0)
            )
            if is_pct_declared:
                if max(values[0]) > 1.0 and abs(total - 100.0) > 1.0:
                    raise TemplateInputError(
                        f"{key}: percentage slices sum to {total:g}% (expected 100%); fix slice values or add an explicit remainder slice instead of silent renormalization"
                    )
                if max(values[0]) <= 1.0 and abs(total - 1.0) > 0.01:
                    raise TemplateInputError(
                        f"{key}: fractional percentage slices sum to {total:g} (expected 1.0 / 100%); fix slice values or add an explicit remainder slice"
                    )
            pie_left = c.x + 12.0
            pie_w = max(120.0, c.w - 24.0)
            lcontent = options.get("label_content", "both")
            # Adapt pie radius slightly downward if legend labels are wide, preventing pointless legend-width crashes
            est_max_lbl = 0.0
            for i_est, val_est in enumerate(values[0]):
                cs_est = str(cats[i_est] or "").strip()
                if "(" in cs_est and cs_est.endswith(")"):
                    cs_est = cs_est[:cs_est.index("(")].strip()
                vs_est = f"{val_est / total:.1%}" if lcontent == "percent" else (f"{c.fmt(val_est)}" if lcontent == "value" else f"{val_est:g} ({val_est / total:.1%})")
                est_max_lbl = max(est_max_lbl, c.text_width(f"{cs_est}  {vs_est}"))
            base_r = min(pie_w * .24, c.height * .45)
            avail_at_base = max(60.0, (c.x + c.w - 10.0) - (pie_left + base_r * 2 + 28.0 + c.size * 1.05))
            if est_max_lbl > avail_at_base:
                radius = max(pie_w * .16, min(base_r, (pie_w - est_max_lbl - 38.0 - c.size * 1.05) * 0.5))
                radius = min(radius, c.height * .43)
            else:
                radius = base_r
            cx, cy = pie_left + radius + 6.0, c.top + c.height / 2
            leg_x = cx + radius + 20.0
            leg_text_x = leg_x + c.size * 1.05
            leg_avail_w = max(80.0, (c.x + c.w - 10.0) - leg_text_x)
            angle = -math.pi / 2
            hl_cats = c.resolve_highlight_set(cats)
            # If highlight_categories only matched an 'Others' slice (which must stay neutral grey), ignore so focal slices keep executive palette
            non_other_hl = {h for h in hl_cats if not (h.lower().startswith("other") or h.startswith(("其他", "其余")))}
            if not non_other_hl:
                hl_cats = set()
                # Executive monochrome + single-accent default (black/grey/white + <=15% semantic accent):
                # focus the largest non-Other slice in c.focus and step remaining slices along _hl_muted_ramp (no rainbow slices!)
                non_other_pairs = [
                    (str(cats[i] or "").strip(), values[0][i])
                    for i in range(len(values[0]))
                    if not (str(cats[i] or "").strip().lower().startswith("other") or str(cats[i] or "").strip().startswith(("其他", "其余")))
                ]
                if non_other_pairs:
                    top_cat = max(non_other_pairs, key=lambda kv: kv[1])[0]
                    hl_cats = {top_cat}
            legend_rows: list[tuple[str, str, str | None, str, float]] = []
            non_other_idx = 0
            # Harmonious neutral-slate ramp for non-focal slices when highlight_categories focuses 1-2 slices
            _hl_muted_ramp = ("#334155", "#475569", "#64748B", "#7C93AA", "#94A3B8", "#B0BEC5")
            for i, value in enumerate(values[0]):
                cat_str = str(cats[i] or "").strip()
                cat_low = cat_str.lower()
                is_other = (
                    cat_low.startswith("other")
                    or cat_str.startswith(("其他", "其余"))
                )
                if is_other:
                    slice_col = "#CBD5E1"
                elif hl_cats:
                    if cat_str in hl_cats:
                        slice_col = c.focus
                    else:
                        slice_col = _hl_muted_ramp[non_other_idx % len(_hl_muted_ramp)]
                        non_other_idx += 1
                else:
                    slice_col = palette[non_other_idx % len(palette)]
                    non_other_idx += 1
                end = angle + math.tau * value / total
                if value:
                    _sector(c, cx, cy, radius, radius * .60 if key == "doughnut" else 0, angle, end, slice_col)
                angle = end
                if lcontent == "percent":
                    val_suffix = f"{value / total:.1%}"
                elif lcontent == "value":
                    val_suffix = f"{c.fmt(value)}"
                else:
                    val_suffix = f"{value:g} ({value / total:.1%})"
                full_lbl = f"{cat_str}  {val_suffix}"
                # Wrap parenthetical example note OR over-wide non-parenthetical label onto a crisp 2nd line automatically
                sub_line = None
                sub_color = "#64748B"
                main_lbl = full_lbl
                if c.text_width(full_lbl) > leg_avail_w:
                    if "(" in cat_str and cat_str.endswith(")"):
                        pidx = cat_str.index("(")
                        head_cat = cat_str[:pidx].strip()
                        paren_note = cat_str[pidx:].strip()
                        main_lbl = f"{head_cat}  {val_suffix}"
                        sub_line = paren_note
                    if c.text_width(main_lbl) > leg_avail_w and " " in cat_str:
                        words = cat_str.split()
                        line1_parts: list[str] = []
                        rest_parts: list[str] = []
                        for wi, wtok in enumerate(words):
                            cand = " ".join(line1_parts + [wtok])
                            if line1_parts and c.text_width(cand) > leg_avail_w:
                                rest_parts = words[wi:]
                                break
                            line1_parts.append(wtok)
                        if rest_parts:
                            main_lbl = " ".join(line1_parts)
                            sub_line = f"{' '.join(rest_parts)}  {val_suffix}" + (f" {sub_line}" if sub_line else "")
                            sub_color = c.text_color
                        elif c.text_width(cat_str) <= leg_avail_w:
                            main_lbl = cat_str
                            sub_line = val_suffix + (f" {sub_line}" if sub_line else "")
                            sub_color = "#475569"
                sub_sz = max(9.5, c.size - 1.5)
                if sub_line:
                    # Clip sub_line softly if a long parenthetical example still slightly exceeds width
                    while len(sub_line) > 12 and sum(sub_sz * (0.95 if ord(ch) > 127 else 0.56) for ch in sub_line) > leg_avail_w + 8.0:
                        sub_line = sub_line[:-4].rstrip(", ") + "…)" if sub_line.endswith(")") else sub_line[:-2] + "…"
                row_h = (c.size * 1.38 + sub_sz * 1.28) if sub_line else (c.size * 1.58)
                legend_rows.append((slice_col, main_lbl, sub_line, sub_color, row_h))
            raw_total_h = sum(r[4] for r in legend_rows)
            pitch_scale = 1.0
            if raw_total_h > c.height and raw_total_h > 1.0:
                pitch_scale = max(0.74, (c.height - 2.0) / raw_total_h)
            cur_y = c.top + (4.0 if pitch_scale >= 0.95 else 1.5)
            for slice_col, main_lbl, sub_line, sub_color, row_h in legend_rows:
                c.rect(leg_x, cur_y + c.size * .12, c.size * .62, c.size * .62, slice_col)
                c.text(main_lbl, leg_text_x, cur_y + c.size * .72)
                if sub_line:
                    sub_sz = max(9.5, c.size - 1.5)
                    sn = c.add("text", {
                        "x": leg_text_x, "y": cur_y + c.size * .72 + sub_sz * (1.22 * pitch_scale),
                        "font-size": sub_sz, "font-family": c.style["font_family"],
                        "fill": sub_color,
                    })
                    sn.text = sub_line
                cur_y += row_h * pitch_scale
            if key == "doughnut" and (options.get("center_label") or options.get("show_totals")):
                clbl = options.get("center_label")
                if not clbl or clbl == "auto":
                    clbl = c.fmt(total, unit=data.get("unit", ""))
                clines = [ln.strip() for ln in str(clbl).split("\n") if ln.strip()]
                inner_r = radius * 0.60
                hole_w = max(36.0, 2.0 * inner_r * 0.84)
                # Auto-split long single-line center_label into 2 balanced lines so it never bleeds onto the ring
                if len(clines) == 1 and clines[0]:
                    s0 = clines[0]
                    est_1 = c.text_width(s0) * ((c.size + 3.0) / max(c.size, 1.0))
                    if est_1 > hole_w and " " in s0:
                        toks = s0.split()
                        # Prefer splitting right after a leading numeric/currency token (e.g. "10,865 ride records")
                        if len(toks) >= 2 and re.search(r"\d", toks[0]) and not re.search(r"\d", toks[1]):
                            clines = [toks[0], " ".join(toks[1:])]
                        else:
                            mid = max(1, len(toks) // 2)
                            clines = [" ".join(toks[:mid]), " ".join(toks[mid:])]
                def _fit_hole_size(text_s: str, target_px: float, floor_px: float = 12.0) -> float:
                    tw = c.text_width(text_s) * (target_px / max(c.size, 1.0))
                    if tw <= hole_w or tw <= 1e-6:
                        return target_px
                    return max(floor_px, round(target_px * (hole_w / tw), 1))

                if len(clines) == 1:
                    sz1 = _fit_hole_size(clines[0], c.size + 3.0, floor_px=12.0)
                    node = c.add("text", {"x": cx, "y": cy + sz1 * .35, "text-anchor": "middle",
                                          "font-size": sz1, "font-family": c.style["font_family"],
                                          "font-weight": "700", "fill": c.colors[0]})
                    node.text = clines[0]
                elif len(clines) >= 2:
                    top_sz = _fit_hole_size(clines[0], c.size + 4.0, floor_px=12.0)
                    sub_sz = _fit_hole_size(clines[1], max(11.0, c.size - 1.0), floor_px=10.5)
                    n1 = c.add("text", {"x": cx, "y": cy - 1.5, "text-anchor": "middle",
                                        "font-size": top_sz, "font-family": c.style["font_family"],
                                        "font-weight": "700", "fill": c.colors[0]})
                    n1.text = clines[0]
                    n2 = c.add("text", {"x": cx, "y": cy + sub_sz * 1.22, "text-anchor": "middle",
                                        "font-size": sub_sz, "font-family": c.style["font_family"],
                                        "fill": "#64748B"})
                    n2.text = clines[1]
            if (cur_y - c.top) > c.height + c.size * 0.6:
                raise TemplateInputError(
                    f"pie legend exceeds chart height (needed {cur_y - c.top:.0f}px > chart_h {c.height:.0f}px; "
                    f"decrease aspect_ratio to give more height or shorten legend categories)"
                )
            return
        unit = options.get("symbol_unit", 1)
        sequence = _symbol_sequence(values[0], unit)
        if unit != 1:
            _draw_symbol_scale(c, data, unit)
        if key == "arc":
            outer=min(c.width/2,c.height)*.94
            spacing=math.sqrt(math.pi*outer*outer/(2*len(sequence)))*.7
            locations=[];radius=outer-spacing/2
            while radius>spacing/2:
                capacity=max(1,int(math.pi*radius/spacing))
                locations.extend((c.left+c.width/2+radius*math.cos(math.pi+math.pi*(i+.5)/capacity),c.bottom+radius*math.sin(math.pi+math.pi*(i+.5)/capacity)) for i in range(capacity))
                radius-=spacing
            if len(locations)<len(sequence): raise TemplateInputError("hemicycle cannot place symbols at the requested capacity")
            for i,(x,y) in zip(sequence,locations):c.circle(x,y,spacing*.32,palette[i%6])
            if unit == 1:
                c.legend(cats)
            return
        columns = max(1, math.ceil(math.sqrt(len(sequence) * c.width / c.height)))
        rows = math.ceil(len(sequence) / columns)
        pitch = min(c.width / columns, c.height / rows)
        for j, i in enumerate(sequence):
            if key == "isotype":
                x = c.left + (j % columns + .4) * pitch; y = c.top + (j // columns) * pitch
                c.circle(x,y+pitch*.12,pitch*.10,palette[i%6]); c.rect(x-pitch*.13,y+pitch*.25,pitch*.26,pitch*.3,palette[i%6])
                for dx in (-.08,.08): c.line(x+dx*pitch,y+pitch*.52,x+dx*pitch,y+pitch*.8,palette[i%6],pitch*.09)
            elif key == "grouped-symbol":
                c.circle(c.left + (j % columns + .4) * pitch,c.top + (j // columns + .4) * pitch,pitch*.32,palette[i%6])
            else:
                c.rect(c.left + (j % columns) * pitch, c.top + (j // columns) * pitch, pitch * .8, pitch * .8, palette[i % 6])
        if unit == 1:
            c.legend(cats)
        return
    if key in {"proportional-symbol", "ordered-proportional-symbol"}:
        markers = [f"{value:g}" for value in values[0]]
        offsets = _category_lanes(c, cats, totals=markers)
        maximum = max(values[0]); step = c.width / n
        # A left-hand unit consumes vertical space only if the marker labels
        # reach it. Move all disks as a group and preserve their area ratios.
        first = step / 2 - _label_span(c, markers[0])[0]
        floor = c.y + (2.5 if c.title else 1.) * c.size
        if c.options.get("y_label") and first < c.text_width(c.options["y_label"]) + .7 * c.size:
            floor = max(floor, c.top + 1.05 * c.size)
        if c.data.get("formulas") or c.scenario:
            floor = max(floor, c.top + c.size)
        max_radius = min(step * .4, c.height * .4, (c.bottom - floor - c.size * .5) / 2)
        if max_radius <= 0:
            raise TemplateInputError("chart category label count exceeds chart capacity; enlarge the container")
        centre = max(c.top + c.height / 2, floor + c.size * .3 + max_radius)
        for i, value in enumerate(values[0]):
            radius = max_radius * math.sqrt(value / maximum)
            c.circle(c.left + step * (i + .5), centre, radius, palette[i % 6])
            c.text(cats[i], c.left + step * (i + .5), c.bottom + c.size * offsets[i], "middle")
            c.text(markers[i], c.left + step * (i + .5), centre - radius - c.size * .3, "middle")
        return
    if key in {"radar", "parallel-coordinates"}:
        maximum = max(max(v) for v in values) or 1
        if key == "radar":
            radius = min(c.width, c.height) * .4; cx = c.left + c.width / 2; cy = c.top + c.height / 2
            if c.data.get("formulas"):
                # Label anchors sit a full em beyond the polygon. Limit the
                # radius by the residual rectangle, including the ascent of A
                # at twelve o'clock and the widths of off-axis labels.
                for i, label in enumerate(cats):
                    angle = -math.pi / 2 + math.tau * i / n
                    dx, dy = math.cos(angle), math.sin(angle)
                    left, right = _label_span(c, label)
                    if abs(dx) > 1e-9:
                        room = (cx - c.x - left) if dx < 0 else (c.x + c.w - cx - right)
                        radius = min(radius, room / abs(dx) - c.size)
                    if abs(dy) > 1e-9:
                        room = (cy - c.y - c.size) if dy < 0 else (c.y + c.h - cy - .3 * c.size)
                        radius = min(radius, room / abs(dy) - c.size)
                if radius < c.size:
                    raise TemplateInputError("chart radar labels cannot fit below the formula rows")
            for i, label in enumerate(cats):
                angle = -math.pi / 2 + math.tau * i / n
                c.line(cx, cy, cx + radius * math.cos(angle), cy + radius * math.sin(angle))
                c.text(label, cx + (radius + c.size) * math.cos(angle), cy + (radius + c.size) * math.sin(angle), "middle")
            for j, row in enumerate(values):
                c.path([(cx + radius * row[i] / maximum * math.cos(-math.pi / 2 + math.tau * i / n), cy + radius * row[i] / maximum * math.sin(-math.pi / 2 + math.tau * i / n)) for i in range(n)], palette[j % 6], True)
        else:
            lo, hi = _reference_extent(c, [v for row in values for v in row], False)
            ratio = _observation_ratio(lo, hi)
            for i, label in enumerate(cats):
                x = c.left + c.width * i / max(1, n - 1); c.line(x, c.top, x, c.bottom); c.text(label, x, c.bottom + c.size, "middle")
            for j, row in enumerate(values):
                c.path([(c.left + c.width * i / max(1, n - 1), c.bottom - c.height * ratio(v)) for i, v in enumerate(row)], palette[j % 6])
            if c.references:
                c.reference_scale = dict(lo=lo, hi=hi, scale_x=lambda x: c.left + c.width * x / max(1, n - 1),
                                         scale_v=lambda v: c.bottom - c.height * ratio(v))
        c.legend([s["name"] for s in series]); return
    if key == "bump":
        values = [[1 + sum(values[k][i] > values[j][i] for k in range(m)) for i in range(n)] for j in range(m)]
    if key in _HORIZONTAL_BARS:
        return _horizontal_bars(c, key, cats, series, values)
    if key == "marimekko":
        return _marimekko(c, data, cats, series, values)
    if key == "waterfall":
        levels = [0]
        for value in values[0]: levels.append(levels[-1] + value)
        lo, hi = _extent(levels); c.axes(lo, hi)
        step = c.width / n
        for i, value in enumerate(values[0]):
            y1 = c.bottom - (levels[i] - lo) / (hi - lo) * c.height; y2 = c.bottom - (levels[i+1] - lo) / (hi - lo) * c.height
            c.rect(c.left + step * (i + .15), min(y1, y2), step * .7, abs(y2 - y1), (c.positive if value >= 0 else c.negative) if c.palette else palette[1 if value >= 0 else 4])
            c.text(cats[i], c.left + step * (i + .5), c.bottom + c.size, "middle")
            if i < n - 1: c.line(c.left + step * (i + .85), y2, c.left + step * (i + 1.15), y2)
        return
    stacked = key in {"stacked-column-bar", "area", "streamgraph"}
    domain = [v for row in values for v in row]
    if stacked: domain += [sum(max(0, row[i]) for row in values) for i in range(n)] + [sum(min(0, row[i]) for row in values) for i in range(n)]
    lo, hi = _extent(domain) if numeric_bins else _reference_extent(c, domain, allow_nonzero_min=(key in {"line", "slope"}))
    if key == "bump":lo,hi=_extent(domain,False)
    if key == "streamgraph":
        hi = max(sum(row[i] for row in values) for i in range(n)) / 2; lo = -hi
    lines = key in {"line", "slope", "bump", "area", "surplus-deficit-filled-line", "streamgraph", "frequency-polygons", "seismogram"}
    ticks, offsets, readouts = None, [], []
    column_labels, total_labels = [], []
    show_totals = key == "stacked-column-bar" and bool(options.get("show_totals"))
    # Sparse lollipop comparisons display exact values above dots by default unless explicitly disabled
    show_vals = (key == "lollipop") if "show_values" not in options else bool(options.get("show_values"))
    if not numeric_bins:
        ticks = c.axis_ticks(lo, hi, integer=key == "bump")
        if key == "stacked-column-bar" and (show_vals or show_totals):
            # Sum decimal inputs before formatting. The display should not
            # inherit the binary rounding of the geometric projection.
            with localcontext(Context(prec=640)):  # full finite float exponent range
                sums = [sum(Decimal(str(v)) for v in col) for col in zip(*values)]
                if show_totals:
                    total_labels = [_column_label(c, total) for total in sums]
                if show_vals:
                    column_labels = [[_segment_label(c, v, s) for v, s in zip(row, sums)] for row in values]
        elif show_vals and key in {"column", "paired-column", "ordered-column"} and m > 1:
            column_labels = [[_column_label(c, value) for value in row] for row in values]
        min_step = 0.
        if column_labels:
            readouts, min_step = _column_readouts(c, cats, ticks, series, values, stacked, hi - lo, total_labels, column_labels)
        offsets = _category_lanes(c, cats, ticks, series, lines or stacked, readouts, total_labels, min_step)
        if readouts:
            _draw_column_readouts(c, series, readouts)
            show_vals = False
        if c.options.get("y_label") and (readouts or show_totals or show_vals):
            c.y_label_baseline = c.top - .45 * c.size
    if key in ANNOTATABLE_CATEGORY and data.get("annotations"):
        _draw_category_annotations(c, key, data, cats, values)
    neg_val_lane = False
    if (show_totals or show_vals) and key not in {"area", "streamgraph", "seismogram"}:
        c.top += c.size * 1.4
        if show_vals and not lines and not stacked and domain and min(domain) < 0:
            c.bottom -= c.size * 1.1
            neg_val_lane = True
        c.height = c.bottom - c.top
    c.axes(lo, hi, descending=key == "bump", integer=key == "bump", scale=ticks)

    def scale(v):
        height = (v - lo) / (hi - lo) * c.height
        return c.top + height if key == "bump" else c.bottom - height

    step = c.width / n
    if not numeric_bins and n * c.size * 1.25 > c.width:
        raise TemplateInputError("category label count exceeds chart capacity")
    if numeric_bins:
        c.x_ticks([((i + .5) / n, label) for i, label in enumerate(cats)])
    else:
        lane_shift = 1.1 if neg_val_lane else 0.0
        for i, label in enumerate(cats):
            c.text(label, c.left + step * (i + .5), c.bottom + c.size * (offsets[i] + lane_shift), "middle")
    if lines:
        accumulated = [0] * n
        if key == "streamgraph": accumulated = [-sum(row[i] for row in values) / 2 for i in range(n)]
        for j, row in enumerate(values):
            coords = [(c.left + step * (i + .5), scale(v + accumulated[i] if stacked else v)) for i, v in enumerate(row)]
            if key == "surplus-deficit-filled-line":
                for i in range(n - 1):
                    a, b = coords[i], coords[i + 1]; va, vb = row[i], row[i + 1]; zero = scale(0)
                    if va * vb < 0:
                        cross = a[0] + (b[0] - a[0]) * (-va) / (vb - va)
                        c.path([a, (cross, zero), (a[0], zero)], (c.positive if va >= 0 else c.negative), True, (c.positive if va >= 0 else c.negative), 0)
                        c.path([(cross, zero), b, (b[0], zero)], (c.positive if vb >= 0 else c.negative), True, (c.positive if vb >= 0 else c.negative), 0)
                    else: c.path([a, b, (b[0], zero), (a[0], zero)], (c.positive if va + vb >= 0 else c.negative), True, (c.positive if va + vb >= 0 else c.negative), 0)
                c.path(coords, palette[0])
            elif key in {"area", "streamgraph"}:
                baseline = [(c.left + step * (i + .5), scale(accumulated[i])) for i in reversed(range(n))]
                c.path(coords + baseline, palette[j % 6], True, palette[j % 6], 1)
            elif key == "seismogram":
                for i, v in enumerate(row): c.line(c.left + step * (i + .5), scale(0), c.left + step * (i + .5), scale(v), palette[j % 6], max(1, step * .4))
            else:
                c.path(coords, palette[j % 6])
                for idx_pt, (x, y) in enumerate(coords):
                    c.circle(x, y, 3.5, palette[j % 6])
                    if show_vals and key in {"line", "slope", "bump"}:
                        label = c.fmt(row[idx_pt])
                        c._point_values.append((idx_pt, x, y, label, palette[j % 6], _label_span(c, label)))
            if coords and c.legend_position == "direct":
                c._direct_anchors.append((series[j]["name"], coords[-1][0], coords[-1][1], palette[j % 6]))
            if stacked: accumulated = [accumulated[i] + row[i] for i in range(n)]
    else:
        pos, neg = [0] * n, [0] * n
        fav_dir = str(options.get("favorable_direction") or "").strip().lower()
        resolved_hl = c.resolve_highlight_set(cats) if (m == 1 and not stacked) else set()
        auto_best_val = None
        if m == 1 and not stacked and not resolved_hl and fav_dir in {"lower", "higher"} and len(values[0]) >= 2:
            auto_best_val = min(values[0]) if fav_dir == "lower" else max(values[0])
        for j, row in enumerate(values):
            for i, value in enumerate(row):
                base = (pos[i] if value >= 0 else neg[i]) if stacked else 0
                start, end = scale(base), scale(base + value)
                band = step * .7 / (1 if stacked else m); offset = step * .15 + (0 if stacked else j * band)
                if m == 1 and not stacked and resolved_hl:
                    bar_col = (c.risk_color if c.highlight_tone == "risk" else (c.colors[1] if len(c.colors) > 1 else c.colors[0])) if cats[i] in resolved_hl else "#C8D0D8"
                elif auto_best_val is not None:
                    bar_col = (c.colors[1] if len(c.colors) > 1 else c.colors[0]) if value == auto_best_val else "#C8D0D8"
                else:
                    bar_col = palette[j % 6]
                if key == "lollipop":
                    cx_l = c.left + step * (i + .5)
                    c.line(cx_l, scale(0), cx_l, end, bar_col, 2.4 if bar_col != "#C8D0D8" else 1.8)
                    c.circle(cx_l, end, 6.2 if bar_col != "#C8D0D8" else 5.2, bar_col)
                    if show_vals:
                        ly = (end - c.size * .65) if value >= 0 else (end + c.size * 1.15)
                        c.text(c.fmt(value), cx_l, ly, "middle")
                else:
                    bx = c.left + i * step + offset
                    by, bh = min(start, end), abs(end - start)
                    c.rect(bx, by, band, bh, bar_col)
                    if stacked and i == n - 1 and c.legend_position == "direct" and not readouts:
                        c._direct_anchors.append((series[j]["name"], bx + band, by + bh / 2, bar_col))
                    if show_vals:
                        if stacked:
                            lbl = column_labels[j][i]
                            size = max(12, c.size - 1)
                            if not _segment_fits(c, bh, band, lbl):
                                raise TemplateInputError("chart segment labels exceed chart capacity; enlarge the container")
                            tn = c.add("text", {"x": bx + band / 2, "y": by + bh / 2 + size * .35, "text-anchor": "middle",
                                                "font-size": size, "font-family": c.style["font_family"],
                                                "font-weight": "700", "fill": c.contrast(bar_col)})
                            tn.text = lbl
                        else:
                            ly = (by - c.size * .35) if value >= 0 else (by + bh + c.size * 1.05)
                            c.text(_column_label(c, value), bx + band / 2, ly, "middle")
                if value >= 0: pos[i] += value
                else: neg[i] += value
        if show_totals:
            for i in range(n):
                top_val = pos[i]
                c.text(total_labels[i], c.left + (i + .5) * step, scale(top_val) - c.size * .35, "middle")
    if c.references and not numeric_bins:
        c.reference_scale = dict(lo=lo, hi=hi, scale_v=scale, step=step,
                                 grouped=key in {"column", "ordered-column", "paired-column"})
    if not readouts:
        c.legend([s["name"] for s in series], stacked_columns=key == "stacked-column-bar")


def _swarm_y(x, center, radius, top, bottom, occupied):
    """Find the nearest available ordinate, keeping each sample's exact X coordinate."""
    low, high = top + radius, bottom - radius
    intervals = []
    for ox, oy, other_radius in occupied:
        dx = abs(x - ox)
        distance = radius + other_radius + .5  # half-pixel separation after SVG rounding
        if dx < distance:
            dy = math.sqrt(distance * distance - dx * dx)
            intervals.append((oy - dy, oy + dy))
    choices = []
    for start, end in sorted(intervals):
        if low <= min(start, high):
            choices.append(min(max(center, low), start, high))
        low = max(low, end)
    if low <= high:
        choices.append(min(max(center, low), high))
    if not choices:
        raise TemplateInputError("beeswarm requires a larger plot or fewer samples")
    return min(choices, key=lambda y: abs(y - center))


def _xy(c, key, data):
    series = data["series"]; points = [p for s in series for p in s["points"]]
    x_is_int, y_is_int = _xy_axis_integer_flags(series)
    raw_xmin, raw_xmax = _extent([p[0] for p in points], False)
    strips = key in {"dot-strip-plot", "barcode-plot", "beeswarm"}
    ys = [p[1] for p in points]
    raw_ymin, raw_ymax = _extent(ys, False) if strips else _reference_extent(c, ys, False)
    x_int_snap = bool(x_is_int and (raw_xmax - raw_xmin) >= 2)
    y_int_snap = bool(y_is_int and (raw_ymax - raw_ymin) >= 2)
    radius = 4.5
    x_ratio = _observation_ratio(raw_xmin, raw_xmax)
    y_ratio = _observation_ratio(raw_ymin, raw_ymax)
    x_scale = _observation_ticks(raw_xmin, raw_xmax, x_ratio, integer=x_int_snap)
    y_scale = [] if strips else _observation_ticks(raw_ymin, raw_ymax, y_ratio, integer=y_int_snap)
    c.reserve_ticks(x_labels=[s for _, s in x_scale], y_labels=[s for _, s in y_scale], legend=len(series) > 1)
    pad = min(c.width, c.height) * .08 if key == "bubble" else radius
    # Pad in pixels, not by extending data bounds: a sub-ULP extension is lost
    # on narrow domains with large offsets. Marks and labels share one mapping.
    def padded(fraction, length):
        return (pad + fraction * (length - 2 * pad)) / length
    x_scale = [(padded(f, c.width), label) for f, label in x_scale]
    y_scale = [(padded(f, c.height), label) for f, label in y_scale]
    if strips:
        c.axes(raw_xmin, raw_xmax, True, scale=x_scale)
    else:
        c.axes(raw_ymin, raw_ymax, scale=y_scale)
    xx = lambda v: c.left + padded(x_ratio(v), c.width) * c.width
    yy = lambda v: c.bottom - padded(y_ratio(v), c.height) * c.height
    maximum = max((p[2] for p in points if len(p) > 2), default=1)
    pt_labels = data.get("point_labels") or []
    pt_cursor = 0
    occupied = []
    for j, s in enumerate(series):
        coords = []
        for p in s["points"]:
            x, y = xx(p[0]), yy(p[1])
            if key in {"dot-strip-plot", "barcode-plot", "beeswarm"}:
                y = c.top + (j + .5) * c.height / len(series)
                if key == "beeswarm":
                    y = _swarm_y(x, y, radius, c.top, c.bottom, occupied)
                    occupied.append((x, y, radius))
            coords.append((x, y))
            rad = min(c.width, c.height) * .08 * math.sqrt(p[2] / maximum) if key == "bubble" else radius
            if key == "barcode-plot": c.line(x, y - 12, x, y + 12, c.colors[j % 6])
            else: c.circle(x, y, rad, c.colors[j % 6])
            named = pt_cursor < len(pt_labels)
            if not strips and (named or c.options.get("show_values")):
                lbl_y = max(c.top + c.size, y - rad - 4)
                if named:
                    val_txt = str(pt_labels[pt_cursor])
                else:
                    val_txt = c.fmt(p[2]) if key == "bubble" else f"({c.fmt(p[0])},{c.fmt(p[1])})"
                lbl_x = x
                if c.references or c.data.get("formulas"):
                    room = max(_label_span(c, val_txt)) + 2
                    lbl_x = max(c.left + room, min(c.right - room, x))
                    lbl_y = y + rad + c.size + 3 if lbl_y > y - rad - 4 else lbl_y
                node = c.add("text", {"x": lbl_x, "y": lbl_y, "text-anchor": "middle",
                                      "font-size": max(12, c.size - 1), "font-family": c.style["font_family"],
                                      "fill": c.text_color})
                if named:
                    node.set("font-weight", "600")
                node.text = val_txt
            pt_cursor += 1
        if key == "connected-scatterplot": c.path(coords, c.colors[j % 6])
    if not strips:
        c.x_ticks(x_scale)
        if c.references:
            c.reference_scale = dict(lo=raw_ymin, hi=raw_ymax, scale_v=yy, scale_x=xx)
    elif c.references:
        c.reference_scale = dict(horizontal=True, lo=raw_xmin, hi=raw_xmax, scale_v=xx)
    c.legend([s["name"] for s in series])


def _quantile(values,q):
    values=sorted(values); x=(len(values)-1)*q; i=int(x)
    return values[i]+(values[min(i+1,len(values)-1)]-values[i])*(x-i)


def _format_hist_tick(val, options):
    tf = str(options.get("tick_format") or "auto").strip().lower()
    nf = str(options.get("number_format") or "auto").strip().lower()
    dec = options.get("decimals")
    v = float(val)
    if tf == "integer" or dec == 0:
        return f"{round(v):,}" if (nf == "comma" or tf == "comma") else str(round(v))
    if tf == "comma" or nf == "comma":
        if dec is not None:
            return f"{v:,.{dec}f}"
        return f"{round(v):,}" if abs(v - round(v)) < 1e-6 else f"{v:,.1f}"
    if tf == "compact":
        if abs(v) >= 1e6:
            return f"{v / 1e6:g}M"
        if abs(v) >= 1e3:
            return f"{v / 1e3:g}k"
        return f"{v:g}"
    if tf == "percent" or nf == "percent":
        d = dec if dec is not None else 0
        return f"{v * 100:.{d}f}%" if abs(v) <= 1.5 else f"{v:.{d}f}%"
    if tf == "decimal1":
        return f"{v:.1f}"
    if tf == "decimal2":
        return f"{v:.2f}"
    if dec is not None:
        return f"{v:.{dec}f}"
    return _format_axis_tick(v)


def _smooth_cubic_svg_path(pts):
    """Convert dense polyline points into a smooth Catmull-Rom cubic Bezier SVG path (native <a:cubicBezTo>)."""
    if len(pts) < 2:
        return ""
    if len(pts) == 2:
        return f"M {pts[0][0]:.2f} {pts[0][1]:.2f} L {pts[1][0]:.2f} {pts[1][1]:.2f}"
    cmds = [f"M {pts[0][0]:.2f} {pts[0][1]:.2f}"]
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        cmds.append(f"C {c1x:.2f} {c1y:.2f} {c2x:.2f} {c2y:.2f} {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(cmds)


def _histogram_density_curve(c, all_values, counts, edges, x_of, maximum, options):
    """Draw smooth density overlay ('kde' | 'lognormal' | 'normal') via Layer-1 PCHIP C^1 Jacobian."""
    ov = options.get("density_overlay")
    if not isinstance(ov, dict) or not all_values:
        return
    from presentation_chart_transforms import compute_histogram_density_curve
    kind = ov["kind"]
    stroke = ov.get("stroke") or c.focus
    max_bar = max(max(row["values"]) for row in counts) or 1
    bw_opt = float(ov["bandwidth"]) if "bandwidth" in ov else None
    try:
        res = compute_histogram_density_curve(all_values, edges, kind=kind, bandwidth=bw_opt, grid_n=48)
    except ValueError as exc:
        raise TemplateInputError(str(exc)) from exc
    norm_pts = res.get("points") or []
    if not norm_pts:
        return
    # Scale smoothly to match plotted peak bar height (max_bar / maximum * c.height)
    peak_y_h = (max_bar / maximum) * c.height
    curve_pts = [
        (c.left + u_n * c.width, max(c.top, min(c.bottom, c.bottom - d_n * peak_y_h)))
        for u_n, d_n in norm_pts
    ]
    d_path = _smooth_cubic_svg_path(curve_pts)
    if d_path:
        c.add("path", {
            "d": d_path, "fill": "none", "stroke": stroke, "stroke-width": 2.6,
            "stroke-linecap": "round", "stroke-linejoin": "round",
            "data-htr-chart-part": "density-overlay",
            "data-htr-density-kind": kind,
            "data-htr-density-jacobian": res.get("jacobian_mode", "linear"),
        })


def _samples(c,key,data,options):
    series=data["series"]; all_values=[v for s in series for v in s["values"]]; lo,hi=_extent(all_values,False)
    if key in {"dot-strip-plot","barcode-plot","beeswarm"}:
        _xy(c,key,{"series":[{"name":s["name"],"points":[[v,0] for v in s["values"]]} for s in series]})
        return
    if key == "histogram":
        custom_edges = [float(e) for e in options["bin_edges"]] if "bin_edges" in options else None
        x_scale = str(options.get("x_scale") or "linear").strip().lower()
        if custom_edges is not None:
            lo, hi = custom_edges[0], custom_edges[-1]
        else:
            if "x_axis_min" in options:
                lo = min(lo, float(options["x_axis_min"]))
            elif "axis_min" in options:
                lo = min(lo, float(options["axis_min"]))
            if "x_axis_max" in options:
                hi = max(hi, float(options["x_axis_max"]))
            elif "axis_max" in options:
                hi = max(hi, float(options["axis_max"]))
            if x_scale == "log":
                pos_vals = [float(v) for v in all_values if float(v) > 0]
                if not pos_vals or lo <= 0:
                    if not pos_vals:
                        raise TemplateInputError("histogram x_scale='log' requires positive observations")
                    lo = min(pos_vals)
        if custom_edges is not None:
            n_bins = len(custom_edges) - 1
            def _piecewise_ratio(v):
                fv = float(v)
                if fv <= custom_edges[0]:
                    return 0.0
                if fv >= custom_edges[-1]:
                    return 1.0
                for k in range(n_bins):
                    if custom_edges[k] <= fv <= custom_edges[k + 1]:
                        return (k + (fv - custom_edges[k]) / max(1e-12, custom_edges[k + 1] - custom_edges[k])) / n_bins
                return 1.0
            ratio = _piecewise_ratio
        elif x_scale == "log":
            log_lo, log_hi = math.log10(float(lo)), math.log10(float(hi))
            span_l = max(1e-12, log_hi - log_lo)
            ratio = lambda v: max(0.0, min(1.0, (math.log10(max(float(lo), float(v))) - log_lo) / span_l))
        else:
            ratio = _observation_ratio(lo, hi)
        if c.references:
            c.reference_scale = dict(lo=lo, hi=hi, horizontal=True,
                                     scale_v=lambda v: c.left + ratio(v) * c.width)
        if custom_edges is not None:
            n_bins = len(custom_edges) - 1
            scale = [(i / n_bins, _format_hist_tick(e, options)) for i, e in enumerate(custom_edges)]
            edges = custom_edges
        elif x_scale == "log":
            bins = options.get("bins", max(2, min(20, math.ceil(math.sqrt(len(all_values))))))
            log_lo, log_hi = math.log10(float(lo)), math.log10(float(hi))
            edges = [10 ** (log_lo + i * (log_hi - log_lo) / bins) for i in range(bins + 1)]
            t_cnt = int(options.get("tick_count") or min(6, bins + 1))
            scale = [(i / (t_cnt - 1), _format_hist_tick(10 ** (log_lo + i * (log_hi - log_lo) / (t_cnt - 1)), options)) for i in range(t_cnt)]
        else:
            bins = options.get("bins", max(2, min(20, math.ceil(math.sqrt(len(all_values))))))
            edges = [float(lo) + i * (float(hi) - float(lo)) / bins for i in range(bins + 1)]
            if any(k in options for k in ("tick_count", "tick_format", "decimals", "number_format", "axis_min", "axis_max")):
                t_cnt = int(options.get("tick_count") or 5)
                scale = [(i / (t_cnt - 1), _format_hist_tick(float(lo) + i * (float(hi) - float(lo)) / (t_cnt - 1), options)) for i in range(t_cnt)]
            else:
                scale = _observation_ticks(lo, hi, ratio, integer=_values_are_integers(all_values), bounded=True)
            # Detect strong skewness (>1) on linear uniform bins for diagnostic guidance
            if len(all_values) >= 5:
                vals_f = [float(v) for v in all_values]
                mu_s = sum(vals_f) / len(vals_f)
                sd_s = statistics.stdev(vals_f) if len(set(vals_f)) > 1 else 0.0
                if sd_s > 0:
                    skew = sum(((v - mu_s) / sd_s) ** 3 for v in vals_f) / len(vals_f)
                    if skew > 1.0:
                        c.node.set("data-htr-skew-advisory", f"skew={skew:.2f}; consider bin_edges or x_scale='log'")
        ov = options.get("density_overlay")
        ov_label = (ov.get("label") if isinstance(ov, dict) else None)
        legend_names = [s["name"] for s in series] + ([ov_label] if ov_label else [])
        counts = []
        n_bins = len(edges) - 1
        if custom_edges is not None or x_scale == "log":
            for s in series:
                row = [0] * n_bins
                for v in s["values"]:
                    fv = float(v)
                    placed = False
                    for bi in range(n_bins):
                        if (fv >= edges[bi] and fv < edges[bi + 1]) or (bi == n_bins - 1 and fv >= edges[bi]):
                            row[bi] += 1
                            placed = True
                            break
                    if not placed:
                        row[0 if fv < edges[0] else n_bins - 1] += 1
                counts.append({"name": s["name"], "values": row})
        else:
            with localcontext() as ctx:
                ctx.prec = 40
                start = Decimal(str(lo))
                span = Decimal(str(hi)) - start
                for s in series:
                    row = [0] * n_bins
                    for v in s["values"]:
                        index = int((Decimal(str(v)) - start) * n_bins / span)
                        row[max(0, min(n_bins - 1, index))] += 1
                    counts.append({"name": s["name"], "values": row})
        raw_max = max(max(s["values"]) for s in counts) or 1
        if "y_axis_max" in options or "y_axis_min" in options:
            from presentation_chart_frames import build_cartesian_frame
            cframe = build_cartesian_frame(lo, hi, 0.0, float(raw_max), options, integer_y=True)
            maximum = max(float(raw_max), cframe.y_max)
            y_scale = [(t / maximum, f"{int(round(t))}") for t in cframe.y_ticks if 0.0 <= t <= maximum + 1e-9]
            c.node.set("data-htr-frame", "cartesian")
        else:
            maximum = raw_max
            y_scale = c.axis_ticks(0, maximum, integer=True)
        if options.get("show_values") or data.get("reference_lines"):
            c.top += c.size * 1.45
        c.reserve_ticks(x_labels=[s for _, s in scale], y_labels=[s for _, s in y_scale], legend=len(legend_names) > 1)
        c.axes(0, maximum, integer=True, scale=y_scale)
        band = c.width / n_bins
        for j, row in enumerate(counts):
            for i, cnt in enumerate(row["values"]):
                h = cnt / maximum * c.height
                c.add("rect", {"x": c.left + i * band, "y": c.bottom - h, "width": band, "height": h,
                               "fill": c.colors[j % 6], "stroke": "#FFFFFF", "stroke-width": .5,
                               "fill-opacity": 1 if len(counts) == 1 else .5})
                if options.get("show_values") and cnt > 0:
                    c.text(str(cnt), c.left + (i + 0.5) * band, c.bottom - h - c.size * 0.3, "middle")
        _histogram_density_curve(c, all_values, counts, edges, lambda v: c.left + ratio(v) * c.width, maximum, options)
        c.x_ticks(scale)
        c.legend(legend_names)
        return
    ratio = _observation_ratio(lo, hi)
    if key in {"boxplot","violin-plot"}:
        scale = _observation_ticks(lo, hi, ratio, integer=c._data_is_integer and hi - lo >= 2)
        c.reserve_ticks(x_labels=[s["name"] for s in series], y_labels=[s for _, s in scale])
        c.axes(lo, hi, scale=scale)
        yy = lambda value: c.bottom - ratio(value) * c.height
        for j,s in enumerate(series):
            x=c.left+c.width*(j+.5)/len(series); half=c.width/len(series)*.3
            if key=="boxplot":
                # Keep the IQR fence exact. Rounding first can move a sample
                # on the fence into the outlier set at a large offset.
                values = [Fraction(str(v)) for v in s["values"]]
                q1, med, q3 = [_quantile(values, Fraction(i, 4)) for i in (1, 2, 3)]
                spread = 3 * (q3 - q1) / 2
                low, high = q1 - spread, q3 + spread
                low=min(v for v in values if v>=low); high=max(v for v in values if v<=high)
                c.line(x,yy(low),x,yy(high)); c.rect(x-half,yy(q3),2*half,yy(q1)-yy(q3),c.colors[j%6]); c.line(x-half,yy(med),x+half,yy(med),"#FFFFFF",2)
                for v in values:
                    if v<low or v>high:c.circle(x,yy(v),3,c.colors[j%6])
            else:
                # Compute the Gaussian profile in [0,1]. The bandwidth and
                # intermediate samples may underflow in the original units.
                samples = [ratio(v) for v in s["values"]]
                sd = statistics.stdev(samples) if len(set(samples)) > 1 else .1
                if "bandwidth" in options:
                    span = Fraction(str(hi)) - Fraction(str(lo))
                    try:
                        bandwidth = float(Fraction(str(options["bandwidth"])) / span)
                    except OverflowError as exc:
                        raise TemplateInputError("violin bandwidth exceeds the supported numeric range") from exc
                else:
                    bandwidth = max(sd * 1.06 * len(samples) ** (-.2), .01)
                if not 0 < bandwidth < math.inf:
                    raise TemplateInputError("violin bandwidth exceeds the supported numeric range")
                profile = []
                for i in range(61):
                    t = i / 60
                    gaps = ((t - sample) / bandwidth for sample in samples)
                    profile.append((c.bottom - t * c.height, sum(math.exp(-.5 * z * z) for z in gaps)))
                peak = max(d for _, d in profile)
                if peak == 0:
                    raise TemplateInputError("violin bandwidth cannot resolve the sampling grid")
                pts = ([(x + half * d / peak, y) for y, d in profile] +
                       [(x - half * d / peak, y) for y, d in reversed(profile)])
                c.path(pts, c.colors[j % 6], True, c.colors[j % 6])
            c.text(s["name"],x,c.bottom+c.size*c.tick_offset,"middle")
        if c.references:
            c.reference_scale = dict(lo=lo, hi=hi, scale_v=yy)
        return
    if c.references:
        c.reference_scale = dict(lo=lo, hi=hi, horizontal=True,
                                 scale_v=lambda v: c.left + ratio(v) * c.width)
    scale = _observation_ticks(lo, hi, ratio, integer=_values_are_integers(all_values), bounded=True)
    if key != "frequency-polygons":
        c.reserve_ticks(x_labels=[s for _, s in scale], legend=len(series) > 1)
    if key=="cumulative-curve":
        c.axes(0,1)
        for j,s in enumerate(series):
            values=sorted(s["values"]); pts=[(c.left, c.bottom)]
            for i,v in enumerate(values):
                x=c.left+ratio(v)*c.width; pts.extend([(x,c.bottom-c.height*i/len(values)),(x,c.bottom-c.height*(i+1)/len(values))])
            c.path(pts,c.colors[j%6])
        c.x_ticks(scale)
        c.legend([s["name"] for s in series]);return
    bins=options.get("bins",max(2,min(20,math.ceil(math.sqrt(len(all_values)))))); counts=[]
    # Half-open bins, with the final one closed. Use the same decimal domain
    # as the labels so an exact boundary does not slip into the preceding bin.
    with localcontext() as ctx:
        ctx.prec = 40
        start = Decimal(str(lo))
        span = Decimal(str(hi)) - start
        for s in series:
            row = [0] * bins
            for v in s["values"]:
                index = int((Decimal(str(v)) - start) * bins / span)
                row[min(bins - 1, index)] += 1
            counts.append({"name": s["name"], "values": row})
    if key=="frequency-polygons":
        labels = _bin_labels(lo, hi, bins)
        c.reserve_ticks(x_labels=labels, legend=len(series) > 1)
        _category(c,"line",{"categories":labels,"series":counts},{},numeric_bins=True)
    else:
        maximum=max(max(s["values"]) for s in counts) or 1;c.axes(0,maximum,integer=True);band=c.width/bins
        for j,row in enumerate(counts):
            for i,count in enumerate(row["values"]):
                # Shared bins, touching rectangles; series use translucent overlays.
                h=count/maximum*c.height
                c.add("rect",{"x":c.left+i*band,"y":c.bottom-h,"width":band,"height":h,"fill":c.colors[j%6],"stroke":"#FFFFFF","stroke-width":.5,"fill-opacity":1 if len(counts)==1 else .5})
        c.x_ticks(scale)
        c.legend([s["name"] for s in series])


def _ranges(c, key, data):
    rows = data["ranges"]
    lo, hi = _reference_extent(c, [v for r in rows for v in r.values()])
    horizontal = key in {"dot-plot", "bullet"}
    offsets = []
    readings, centres, category_x, axis = [], [], c.left, None
    if key == "candlestick":
        offsets = _category_lanes(c, data["categories"], c.axis_ticks(lo, hi))
    if key == "fan-chart":
        c.reserve_ticks(x_labels=data["categories"], y_labels=[s for _, s in _axis_scale(lo, hi)])
    if horizontal:
        if c.options.get("show_values"):
            for cat, row in zip(data["categories"], rows):
                value = Decimal(str(row["value"]))
                label = _part_text(c, cat, value, None, c.label_content)
                if "target" in row:
                    diff = value - Decimal(str(row["target"]))
                    label = f"{label} ({_bar_number(c, diff, signed=True)})"
                readings.append(label)
        _, axis, centres, category_x, _ = _horizontal_frame(
            c, data["categories"], [""], (), c.axis_ticks(lo, hi), [readings] if readings else [], [], False, c.references)
    c.axes(lo, hi, horizontal, scale=axis)
    xx = lambda v: c.left + (v - lo) / (hi - lo) * c.width; yy = lambda v: c.bottom - (v - lo) / (hi - lo) * c.height
    if key == "fan-chart":
        step = c.width / max(1, len(rows) - 1)
        fan_x = lambda i: c.left + c.width / 2 if len(rows) == 1 else c.left + i * step
        pts = [(fan_x(i), yy(r["high"])) for i, r in enumerate(rows)] + [(fan_x(i), yy(r["low"])) for i, r in reversed(list(enumerate(rows)))]; c.path(pts, c.colors[3], True, c.colors[3]); c.path([(fan_x(i), yy(r["value"])) for i, r in enumerate(rows)], c.colors[1])
    for i, (label, r) in enumerate(zip(data["categories"], rows)):
        x = c.left + c.width * (i + .5) / len(rows); y = c.top + c.height * (i + .5) / len(rows)
        if key == "dot-plot":
            c.line(xx(r["low"]), y, xx(r["high"]), y, c.colors[3], 5); c.circle(xx(r["value"]), y, 5, c.colors[1])
        elif key == "bullet":
            half = min(20., c.height / len(rows) * .4)
            c.rect(xx(r["low"]), y - .75 * half, xx(r["high"]) - xx(r["low"]), 1.5 * half, c.colors[3])
            c.rect(xx(min(0, r["value"])), y - .3 * half, abs(xx(r["value"]) - xx(0)), .6 * half, c.colors[1])
            if "target" in r:
                c.line(xx(r["target"]), y - half, xx(r["target"]), y + half, c.colors[0], 3)
        elif key == "candlestick":
            color = c.positive if r["close"] >= r["open"] else c.negative; c.line(x, yy(r["low"]), x, yy(r["high"]), color, 2); c.rect(x - c.width / len(rows) * .15, min(yy(r["open"]), yy(r["close"])), c.width / len(rows) * .3, max(1, abs(yy(r["open"]) - yy(r["close"]))), color)
        if horizontal:
            c.text(label, category_x, y + c.size * .3, "end")
            if readings:
                c.text(readings[i], centres[0], y + c.size * .35, "middle")
        else:
            offset = offsets[i] if key == "candlestick" else c.tick_offset
            c.text(label, fan_x(i) if key == "fan-chart" else x, c.bottom + c.size * offset, "middle")
    if c.references:
        c.reference_scale = dict(horizontal=horizontal, lo=lo, hi=hi, scale_v=xx if horizontal else yy)


def _matrix(c,data):
    rows,cols=len(data["y_labels"]),len(data["x_labels"]); lo,hi=_extent([v for row in data["values"] for v in row],False)
    if c.width/cols<c.size*1.5 or c.height/rows<c.size*1.5:raise TemplateInputError("heatmap labels exceed available capacity")
    for j,row in enumerate(data["values"]):
        for i,v in enumerate(row):
            t=(v-lo)/(hi-lo);rgb=[round(a+(b-a)*t) for a,b in zip((238,244,250),(7,86,184))];color=c.ramp(v,lo,hi) if c.palette else "#"+"".join(f"{n:02X}" for n in rgb);x=c.left+i*c.width/cols;y=c.top+j*c.height/rows
            c.rect(x,y,c.width/cols-2,c.height/rows-2,color);c.text(f"{v:g}",x+c.width/cols/2,y+c.height/rows/2+c.size*.3,"middle",c.contrast(color) if c.palette else ("#FFFFFF" if t>.55 else c.text_color))
        c.text(data["y_labels"][j],c.left-c.size*.5,c.top+(j+.5)*c.height/rows,"end")
    for i,label in enumerate(data["x_labels"]):c.text(label,c.left+(i+.5)*c.width/cols,c.bottom+c.size*1.3,"middle")


def _timeline(c, key, data, *, joint=False):
    rows=data["rows"];lo,hi=_extent([v for r in rows for v in (r["start"],r["end"])],False);maximum=max(r["value"] for r in rows) or 1
    times = [v for r in rows for v in (r["start"], r["end"])]
    scale = _bounded_ticks(lo, hi, integer=_values_are_integers(times))
    labels, categories = [s for _, s in scale], [r["label"] for r in rows]
    if key == "vertical-timeline":
        c.reserve_ticks(y_labels=labels, x_labels=categories)
    else:
        c.reserve_ticks(x_labels=labels, y_labels=categories)
    stroke = 18 if key == "priestley-timeline" else 2
    if key == "priestley-timeline" and joint:
        # Pitch must cover the full 1.3em label and a .2em line gap.
        # Keep equal ink and whitespace, capped for very sparse charts.
        pitch = c.height / len(rows)
        if pitch < 1.5 * c.size:
            raise TemplateInputError("priestley-timeline rows leave insufficient room for readable labels")
        stroke = min(pitch / 2, 2.5 * c.size)
    for i,r in enumerate(rows):
        if key=="vertical-timeline":
            x=c.left+c.width*(i+.5)/len(rows);y1=c.top+(r["start"]-lo)/(hi-lo)*c.height;y2=c.top+(r["end"]-lo)/(hi-lo)*c.height;c.line(x,y1,x,y2,c.colors[i%6],10);c.text(r["label"],x,c.bottom+c.size*c.tick_offset,"middle")
        else:
            y=c.top+c.height*(i+.5)/len(rows);x1=c.left+(r["start"]-lo)/(hi-lo)*c.width;x2=c.left+(r["end"]-lo)/(hi-lo)*c.width
            c.line(x1,y,x2,y,c.colors[i%6],stroke)
            if key=="circle-timeline":c.circle((x1+x2)/2,y,min(25,c.height/len(rows)*.35)*math.sqrt(r["value"]/maximum),c.colors[i%6])
            c.text(r["label"],c.left-c.size*.5,y+c.size*.3,"end")
    if key == "vertical-timeline":
        for fraction, label in c.spaced_ticks(scale, False):
            c.text(label, c.left - c.size * .5, c.top + c.height * fraction + c.size * .3, "end")
    else:
        c.x_ticks(scale)


def _sunburst(c, root, levels):
    """Fit complete labels in annular sectors or call out complete leaf paths."""
    from presentation_topology_pava import solve_bounded_weighted_pava

    sectors = []

    def visit(node, start, stop, path):
        cursor = start
        for i, (label, child) in enumerate(node["children"].items()):
            end = cursor + (stop - start) * child["value"] / node["value"]
            full = path + (label,)
            color = c.colors[(len(path) + i) % 6]
            sectors.append((full, cursor, end, color, not child["children"], c.text_width(label)))
            visit(child, cursor, end, full)
            cursor = end

    visit(root, -math.pi / 2, 1.5 * math.pi, ())
    top = c.top if c.title or c.options.get("y_label") else c.y
    if c.scenario:
        top = max(top, c.y + 2 * c.size)
    bottom = c.bottom if c.options.get("x_label") else c.y + c.h
    cx, cy = c.x + c.w / 2, (top + bottom) / 2
    radius = min(c.w, bottom - top) / 2 - c.size / 4
    if radius <= 0:
        raise TemplateInputError("sunburst labels leave no room for sectors")

    def fit(sector, rotation):
        path, start, end, _, _, width = sector
        outer, inner = radius * len(path) / levels, radius * (len(path) - 1) / levels
        angle = (start + end) / 2 + rotation
        hw, hh = width / 2 + 2, .65 * c.size + 2
        for step in (0, -1, 1, -2, 2, -3, 3):
            rr = (outer + inner) / 2 + step * (outer - inner) / 8
            dx, dy = rr * math.cos(angle), rr * math.sin(angle)
            # Chordal approximation in _sector lies inside the outer circle.
            if math.hypot(abs(dx) + hw, abs(dy) + hh) > outer * math.cos(math.pi / 120):
                continue
            if math.hypot(max(0, abs(dx) - hw), max(0, abs(dy) - hh)) <= inner:
                continue
            # A rectangle excluding the origin attains its angular extrema
            # on vertices. Unwrap about the bisector to handle the 0/2π seam.
            if all(abs(math.remainder(math.atan2(y, x) - angle, math.tau)) < (end - start) / 2
                   for x in (dx - hw, dx + hw) for y in (dy - hh, dy + hh)):
                return cx + dx, cy + dy
        return None

    def draw(rotation):
        for path, start, end, color, _, _ in sectors:
            _sector(c, cx, cy, radius * len(path) / levels, radius * (len(path) - 1) / levels,
                    start + rotation, end + rotation, color)

    # Rotate the entire hierarchy, never individual sectors or their ratios.
    for rotation in (0., math.pi / 2, math.pi / 4, -math.pi / 4):
        positions = [fit(s, rotation) for s in sectors]
        if all(positions):
            draw(rotation)
            for (path, _, _, color, _, _), (x, y) in zip(sectors, positions):
                c.text(path[-1], x, y + .35 * c.size, "middle", c.contrast(color))
            return

    # No safe all-inline rotation. At the rim the leaves are already in
    # monotone y order on each side, so ordered callouts need no crossings.
    sides = {-1: [], 1: []}
    for path, start, end, _, leaf, _ in sectors:
        if leaf:
            angle = (start + end) / 2
            side = 1 if math.cos(angle) >= 0 else -1
            label = " › ".join(path)
            sides[side].append((angle, label, len(path), c.text_width(label)))
    gap = c.size * 1.5
    left, right = [max((item[3] + gap for item in rows), default=0.) for rows in sides.values()]
    radius = min(radius, (c.w - left - right) / 2 - 2)
    if radius < levels * c.size / 2:
        raise TemplateInputError("sunburst path labels leave insufficient width for the rings")
    cx += (left - right) / 2
    draw(0.)
    for side, rows in sides.items():
        if not rows:
            continue
        rows.sort(key=lambda row: math.sin(row[0]))
        targets = [cy + radius * math.sin(row[0]) for row in rows]
        count = len(rows)
        result = solve_bounded_weighted_pava(targets, [1.] * count, [gap] * (count - 1),
                                            [top + .7 * c.size] * count, [bottom - .7 * c.size] * count)
        if result.status != "FEASIBLE":
            raise TemplateInputError("sunburst path labels exceed available callout height")
        edge = cx + side * radius
        for (angle, label, depth, _), target, y in zip(rows, targets, result.positions):
            dx, dy = radius * math.cos(angle), radius * math.sin(angle)
            path = [(cx + dx * depth / levels, cy + dy * depth / levels)] if depth < levels else []
            path.extend([(cx + dx, target), (edge, target), (edge + side * c.size, y)])
            c.path(path, c.text_color, width=1)
            c.text(label, edge + side * gap, y + .35 * c.size, "start" if side > 0 else "end")


def _treemap(c, root):
    """Search both cut axes per branch, preserving order and exact leaf areas."""
    from text_measure import wrap_text

    top = c.top if c.title or c.options.get("y_label") else c.y
    if c.scenario:
        top = max(top, c.y + 2 * c.size)
    bottom = c.bottom if c.options.get("x_label") else c.y + c.h
    pad, leading = max(3.0, c.size * .25), c.size * 1.55
    if not math.isfinite(root["value"]):
        raise TemplateInputError("chart axis exceeds the supported numeric range")

    def fit(node, path, x, y, w, h):
        if w <= 2 * pad or h < 2 * pad + 1.3 * c.size:
            return None
        if not node["children"]:
            label = " › ".join(path)
            lines, widths, oversized = wrap_text(
                label, max_width=w - 2 * pad, size=c.size, family=c.style["font_family"], weight=str(c.style["weight"])
            )
            text_h = (len(lines) - 1) * leading + 1.3 * c.size
            if oversized or text_h > h - 2 * pad:
                return None
            if len(lines) > 1:
                # Retry at the mean line width plus half a glyph, keeping the
                # same line count. This avoids stranding short CJK suffixes.
                target = sum(widths) / len(lines) + c.size / 2
                if target < w - 2 * pad:
                    alt, advances, large = wrap_text(
                        label, max_width=target, size=c.size, family=c.style["font_family"], weight=str(c.style["weight"])
                    )
                    if (not large and len(alt) == len(lines) and
                            max(advances) - min(advances) < max(widths) - min(widths)):
                        lines = alt
            # Prefer fewer wraps and less elongated leaves. Neither preference
            # can override a failed measurement or change the size of a leaf.
            cost = (len(lines) - 1) + abs(math.log(w / h))
            return cost, [(x, y, w, h, lines)], []

        candidates = []
        for along_x in (True, False) if len(node["children"]) > 1 else (True,):
            cursor, cost = 0.0, 0.0
            leaves, seams = [], []
            for label, child in node["children"].items():
                share = child["value"] / node["value"]
                a, b, dw, dh = (x + cursor*w, y, w*share, h) if along_x else (x, y + cursor*h, w, h*share)
                result = fit(child, path + (label,), a, b, dw, dh)
                if result is None:
                    break
                if cursor:
                    seams.append((a, b, a, b+h) if along_x else (a, b, a+w, b))
                cost += result[0]
                leaves.extend(result[1])
                seams.extend(result[2])
                cursor += share
            else:
                candidates.append((cost, leaves, seams))
        return min(candidates, key=lambda item: item[0]) if candidates else None

    plan = fit(root, (), c.x, top, c.w, bottom - top)
    if plan is None:
        raise TemplateInputError("treemap cannot fit all path labels inside their proportional rectangles")
    _, leaves, seams = plan
    # Stroke shared edges only. A fixed inset would distort the smallest areas.
    for i, (x, y, w, h, _) in enumerate(leaves):
        c.rect(x, y, w, h, c.colors[i % len(c.colors)])
    for edge in seams:
        c.line(*edge, color="#FFFFFF", width=1.0)
    for i, (x, y, w, h, lines) in enumerate(leaves):
        first = y + h / 2 - (len(lines) - 1) * leading / 2 + .35 * c.size
        ink = c.contrast(c.colors[i % len(c.colors)])
        for row, text in enumerate(lines):
            c.text(text, x + w/2, first + row * leading, "middle", ink)


def _hierarchy(c,key,data):
    root={"children":{},"value":0}
    for path,value in zip(data["paths"],data["values"]):
        node=root;node["value"]+=value
        for label in path:
            node=node["children"].setdefault(label,{"children":{},"value":0});node["value"]+=value
    if key=="treemap":
        _treemap(c, root)
    else:
        _sunburst(c, root, max(map(len, data["paths"])))


def _count_bipartite_crossings(left_order, right_order, edges):
    """Count value-weighted crossings between two adjacent Sankey columns."""
    l_pos = {n: i for i, n in enumerate(left_order)}
    r_pos = {n: i for i, n in enumerate(right_order)}
    pairs = []
    for e in edges:
        if e["source"] in l_pos and e["target"] in r_pos:
            pairs.append((l_pos[e["source"]], r_pos[e["target"]], float(e["value"])))
    crossings = 0.0
    n = len(pairs)
    for i in range(n):
        u1, v1, w1 = pairs[i]
        for j in range(i + 1, n):
            u2, v2, w2 = pairs[j]
            if (u1 - u2) * (v1 - v2) < 0:
                crossings += w1 * w2
    return crossings


def compute_sankey_model(data, options=None):
    """Compute validated Sankey topology, optional auto-residual conservation, and crossing-minimized stage order."""
    opts = options or {}
    nodes = [dict(n) for n in data["nodes"]]
    links = [dict(e) for e in data["links"]]
    ids = [n["id"] for n in nodes]
    node_map = {n["id"]: n for n in nodes}

    # 1. Acyclic check (Kahn's algorithm) + longest-predecessor topological rank
    degrees = {i: sum(e["target"] == i for e in links) for i in ids}
    topo_ranks = {i: 0 for i in ids}
    queue = [i for i in ids if degrees[i] == 0]
    seen = []
    while queue:
        cur = queue.pop(0)
        seen.append(cur)
        for e in links:
            if e["source"] == cur:
                tgt = e["target"]
                topo_ranks[tgt] = max(topo_ranks[tgt], topo_ranks[cur] + 1)
                degrees[tgt] -= 1
                if degrees[tgt] == 0:
                    queue.append(tgt)
    if len(seen) != len(ids):
        raise TemplateInputError("sankey supports acyclic flows only")

    # Respect explicit integer `stage` if supplied, while strictly enforcing left-to-right flow
    ranks = {i: (node_map[i]["stage"] if "stage" in node_map[i] else topo_ranks[i]) for i in ids}
    if any("stage" in n for n in nodes):
        for cur in seen:
            for e in links:
                if e["source"] == cur and "stage" not in node_map[e["target"]]:
                    ranks[e["target"]] = max(ranks[e["target"]], ranks[cur] + 1)
        for e in links:
            if ranks[e["source"]] >= ranks[e["target"]]:
                raise TemplateInputError(
                    f"sankey stage order must flow strictly left to right ({e['source']} stage {ranks[e['source']]} -> {e['target']} stage {ranks[e['target']]})"
                )

    incoming = {i: 0.0 for i in ids}
    outgoing = {i: 0.0 for i in ids}
    for e in links:
        incoming[e["target"]] += float(e["value"])
        outgoing[e["source"]] += float(e["value"])

    # 2. Strict flow conservation (default) or explicit opt-in residual synthesis
    balance_mode = str(opts.get("balance_mode") or "strict")
    residual_custom = opts.get("residual_label")
    residuals_added = []
    for i in list(ids):
        inc, out = incoming[i], outgoing[i]
        if inc > 0 and out > 0 and abs(inc - out) > 1e-8 * max(inc, out):
            if balance_mode != "auto_residual":
                raise TemplateInputError("sankey intermediate nodes must conserve flow")
            diff = inc - out
            base_lbl = node_map[i]["label"]
            if diff > 0:
                rid = f"__residual_out_{i}"
                while rid in node_map:
                    rid += "_"
                rlbl = str(residual_custom) if residual_custom else f"{base_lbl}损耗"
                rnode = {"id": rid, "label": rlbl, "tone": "negative", "_is_residual": True}
                rlink = {"source": i, "target": rid, "value": round(diff, 6), "tone": "negative", "_is_residual": True}
                nodes.append(rnode)
                links.append(rlink)
                ids.append(rid)
                node_map[rid] = rnode
                ranks[rid] = ranks[i] + 1
                incoming[rid] = diff
                outgoing[rid] = 0.0
                outgoing[i] += diff
                residuals_added.append({"node_id": rid, "from": i, "kind": "loss_or_unallocated", "value": round(diff, 6)})
            else:
                add_val = -diff
                if ranks[i] == 0:
                    ranks = {k: v + 1 for k, v in ranks.items()}
                rid = f"__residual_in_{i}"
                while rid in node_map:
                    rid += "_"
                rlbl = str(residual_custom) if residual_custom else f"{base_lbl}补入"
                rnode = {"id": rid, "label": rlbl, "tone": "warning", "_is_residual": True}
                rlink = {"source": rid, "target": i, "value": round(add_val, 6), "tone": "warning", "_is_residual": True}
                nodes.append(rnode)
                links.append(rlink)
                ids.append(rid)
                node_map[rid] = rnode
                ranks[rid] = ranks[i] - 1
                incoming[rid] = 0.0
                outgoing[rid] = add_val
                incoming[i] += add_val
                residuals_added.append({"node_id": rid, "to": i, "kind": "external_inflow", "value": round(add_val, 6)})

    # Compress distinct stage values to contiguous column indices 0..K-1
    distinct_ranks = sorted(set(ranks.values()))
    rank_to_col = {r: idx for idx, r in enumerate(distinct_ranks)}
    cols = {i: rank_to_col[ranks[i]] for i in ids}
    n_cols = len(distinct_ranks)
    input_order = {i: idx for idx, i in enumerate(ids)}
    levels = {col: [i for i in ids if cols[i] == col] for col in range(n_cols)}

    def _total_crossings(lvls):
        tot = 0.0
        for col in range(n_cols - 1):
            tot += _count_bipartite_crossings(lvls[col], lvls[col + 1], links)
        return tot

    crossings_before = _total_crossings(levels)

    # 3. Deterministic 4-pass Sugiyama weighted barycenter + adjacent-swap crossing minimization
    if opts.get("sort_nodes", True) and n_cols >= 2:
        in_edges = {i: [] for i in ids}
        out_edges = {i: [] for i in ids}
        for e in links:
            out_edges[e["source"]].append(e)
            in_edges[e["target"]].append(e)

        def _barycenter_sort(col_idx, neighbor_lookup):
            items = levels[col_idx]
            if len(items) <= 1:
                return
            pos_maps = {c_i: {nid: p for p, nid in enumerate(levels[c_i])} for c_i in range(n_cols)}
            cur_pos = pos_maps[col_idx]
            scored = []
            for nid in items:
                edges_here = neighbor_lookup(nid)
                wsum = 0.0
                psum = 0.0
                for other_id, w in edges_here:
                    other_col = cols[other_id]
                    if other_col != col_idx:
                        denom = max(1, len(levels[other_col]) - 1)
                        psum += w * (pos_maps[other_col][other_id] / denom)
                        wsum += w
                bary = (psum / wsum) if wsum > 0 else (cur_pos[nid] / max(1, len(items) - 1))
                res_bias = 1 if node_map[nid].get("_is_residual") else 0
                scored.append((res_bias, bary, input_order[nid], nid))
            scored.sort()
            levels[col_idx] = [t[3] for t in scored]

        for _sweep in range(4):
            for col_idx in range(1, n_cols):
                _barycenter_sort(col_idx, lambda nid: [(e["source"], float(e["value"])) for e in in_edges[nid]])
            for col_idx in range(n_cols - 2, -1, -1):
                _barycenter_sort(col_idx, lambda nid: [(e["target"], float(e["value"])) for e in out_edges[nid]])

        for _pass in range(2):
            improved = False
            for col_idx in range(n_cols):
                arr = levels[col_idx]
                for idx in range(len(arr) - 1):
                    if node_map[arr[idx]].get("_is_residual") != node_map[arr[idx + 1]].get("_is_residual"):
                        continue
                    cur_c = 0.0
                    if col_idx > 0:
                        cur_c += _count_bipartite_crossings(levels[col_idx - 1], arr, links)
                    if col_idx + 1 < n_cols:
                        cur_c += _count_bipartite_crossings(arr, levels[col_idx + 1], links)
                    arr[idx], arr[idx + 1] = arr[idx + 1], arr[idx]
                    new_c = 0.0
                    if col_idx > 0:
                        new_c += _count_bipartite_crossings(levels[col_idx - 1], arr, links)
                    if col_idx + 1 < n_cols:
                        new_c += _count_bipartite_crossings(arr, levels[col_idx + 1], links)
                    if new_c < cur_c - 1e-9:
                        improved = True
                    else:
                        arr[idx], arr[idx + 1] = arr[idx + 1], arr[idx]
            if not improved:
                break

    crossings_after = _total_crossings(levels)
    node_values = {i: max(incoming[i], outgoing[i]) for i in ids}
    total_flow = sum(node_values[i] for i in levels[0]) if levels.get(0) else max(1e-9, sum(node_values.values()))
    return {
        "nodes": nodes,
        "links": links,
        "node_map": node_map,
        "incoming": incoming,
        "outgoing": outgoing,
        "node_values": node_values,
        "cols": cols,
        "n_cols": n_cols,
        "levels": levels,
        "total_flow": total_flow,
        "residuals_added": residuals_added,
        "crossings_before": round(crossings_before, 4),
        "crossings_after": round(crossings_after, 4),
    }


def _sankey_fmt_val(c, value, unit=""):
    if c.number_format and c.number_format != "auto":
        return c.fmt(value, unit=unit)
    num = f"{float(value):,.2f}".rstrip("0").rstrip(".") if abs(value) >= 1000 else f"{float(value):g}"
    if not unit:
        return num
    sep = "" if unit.startswith("%") else " "
    return f"{num}{sep}{unit}"


def _render_sankey(c, data, options):
    from text_measure import measure_text

    model = compute_sankey_model(data, options)
    nodes = model["nodes"]
    links = model["links"]
    node_map = model["node_map"]
    node_values = model["node_values"]
    cols = model["cols"]
    n_cols = model["n_cols"]
    levels = model["levels"]
    total_flow = max(1e-9, model["total_flow"])

    show_values = options.get("show_values", True)
    show_link_values = options.get("show_link_values", True)
    show_pct = bool(options.get("show_percentages", False))
    color_mode = str(options.get("color_mode") or "source")
    base_ribbon_opacity = float(options.get("ribbon_opacity", 0.36))
    unit = str(data.get("unit") or "").strip()
    stage_labels = list(data.get("stage_labels") or [])

    font_size = max(12.0, float(c.size))
    style_kw = {"size": font_size, "family": c.style["font_family"], "weight": str(c.style["weight"])}
    bold_kw = {"size": font_size, "family": c.style["font_family"], "weight": "700"}

    # Executive restrained solid-color palette (zero gradients; translucent alpha on ribbons)
    primary_accent = c.colors[1] if len(c.colors) > 1 else "#005A9C"
    exec_cycle = [
        primary_accent,
        "#2F6F6D",
        "#4F6D9A",
        "#C47D2B",
        "#6B5B8E",
        "#4A6572",
        "#8C5E58",
        "#5B7B53",
    ]
    tone_colors = {
        "primary": primary_accent,
        "positive": c.positive,
        "negative": c.negative,
        "warning": "#D97706",
        "muted": "#94A3B8",
        "neutral": "#475569",
    }

    group_color_map = {}
    root_color_map = {}
    for idx, nid in enumerate(levels.get(0, [])):
        root_color_map[nid] = exec_cycle[idx % len(exec_cycle)]

    in_by_target = {n["id"]: [] for n in nodes}
    for e in links:
        in_by_target[e["target"]].append(e)

    # Propagate distinct restrained hues: if a narrow root fans out into wider downstream pools,
    # differentiate the fan-out stage so multi-column Sankeys stay visually separable without rainbow clutter.
    fanout_col = 0
    if color_mode == "source" and n_cols >= 3 and len(levels.get(0, [])) <= 2 and len(levels.get(1, [])) >= 2:
        fanout_col = 1

    node_colors = {}
    for col_idx in range(n_cols):
        for idx, nid in enumerate(levels[col_idx]):
            nd = node_map[nid]
            tone = nd.get("tone")
            grp = nd.get("group")
            if tone in tone_colors:
                col_hex = tone_colors[tone]
            elif grp:
                if grp not in group_color_map:
                    group_color_map[grp] = exec_cycle[len(group_color_map) % len(exec_cycle)]
                col_hex = group_color_map[grp]
            elif color_mode == "monochrome":
                col_hex = primary_accent if col_idx == 0 else "#475569"
            elif col_idx == 0:
                col_hex = root_color_map[nid]
            elif col_idx == fanout_col:
                col_hex = exec_cycle[idx % len(exec_cycle)]
            elif color_mode == "target" and col_idx == n_cols - 1:
                col_hex = exec_cycle[idx % len(exec_cycle)]
            else:
                inc_links = in_by_target.get(nid) or []
                if inc_links:
                    dom_src = max(inc_links, key=lambda e: float(e["value"]))["source"]
                    col_hex = node_colors.get(dom_src, exec_cycle[idx % len(exec_cycle)])
                else:
                    col_hex = exec_cycle[idx % len(exec_cycle)]
            if c.highlight_categories:
                is_hi = (nid in c.highlight_categories) or (nd["label"] in c.highlight_categories)
                if is_hi:
                    col_hex = c.risk_color if c.highlight_tone == "risk" else primary_accent
                elif tone not in {"negative", "warning"}:
                    col_hex = "#B8C2CC"
            node_colors[nid] = col_hex

    # Layer-2 dedicated FlowFrame: decoupled from Cartesian XY margins, with smart 2-line Latin
    # wrapping and duplicate-number suppression so outer labels never crush center ribbons.
    from presentation_chart_frames import compute_flow_frame
    fframe = compute_flow_frame(
        box_x=float(c.x),
        box_y=float(c.y),
        box_w=float(c.w),
        box_h=float(c.h),
        title_present=bool(c.title),
        has_stage_labels=bool(stage_labels),
        base_font_size=float(c.size),
        font_family=c.style["font_family"],
        font_weight=str(c.style["weight"]),
        nodes=nodes,
        node_values=node_values,
        levels=levels,
        n_cols=n_cols,
        total_flow=total_flow,
        show_values=bool(show_values),
        show_pct=show_pct,
        unit=unit,
        fmt_value_fn=lambda v, u: _sankey_fmt_val(c, v, unit=u),
    )
    c.node.set("data-htr-frame", "flow")
    font_size = fframe.font_size
    style_kw = {"size": font_size, "family": c.style["font_family"], "weight": str(c.style["weight"])}
    bold_kw = {"size": font_size, "family": c.style["font_family"], "weight": "700"}
    node_label_lines = fframe.node_label_lines

    def _node_label_width(nid):
        lines = node_label_lines[nid]
        if len(lines) == 1:
            return measure_text(lines[0], **bold_kw)
        return max(measure_text(lines[0], **bold_kw), measure_text(lines[1], **style_kw))

    plot_top = fframe.plot_top
    plot_bottom = fframe.plot_bottom
    plot_h = fframe.plot_height
    node_w = 16.0
    outer_left = fframe.outer_left
    outer_right = fframe.outer_right
    plot_left = fframe.plot_left
    plot_right = fframe.plot_right
    plot_w = fframe.plot_width

    max_col_count = max(len(v) for v in levels.values())
    node_gap = 20.0 if max_col_count <= 5 else (14.0 if max_col_count <= 8 else 10.0)
    if any(plot_h - node_gap * (len(v) - 1) <= 0 for v in levels.values()):
        raise TemplateInputError("sankey has too many nodes at one level for the available height; enlarge or split the chart")

    units = min(
        (plot_h - node_gap * (len(v) - 1)) / max(1e-9, sum(node_values[i] for i in v))
        for v in levels.values()
    )

    positions = {}
    col_x_centers = {}
    for col_idx in range(n_cols):
        items = levels[col_idx]
        col_x = plot_left + (col_idx / max(1, n_cols - 1)) * (plot_w - node_w)
        col_x_centers[col_idx] = col_x + node_w / 2.0
        col_total_h = sum(node_values[i] * units for i in items) + node_gap * max(0, len(items) - 1)
        y = plot_top + max(0.0, (plot_h - col_total_h) / 2.0)
        for nid in items:
            nh = max(2.0, node_values[nid] * units)
            positions[nid] = (col_x, y, nh)
            y += node_values[nid] * units + node_gap

    placed_boxes = []
    if stage_labels:
        hdr_y = c.top + font_size * 1.15
        c.line(plot_left, plot_top - font_size * 0.45, plot_right, plot_top - font_size * 0.45, "#D8DFE6", 1.0)
        for col_idx, slbl in enumerate(stage_labels[:n_cols]):
            sx = col_x_centers[col_idx]
            sw = measure_text(slbl, **bold_kw)
            anchor = "middle"
            if col_idx == 0 and not outer_left:
                sx = plot_left
                anchor = "start"
            elif col_idx == n_cols - 1 and not outer_right:
                sx = plot_right
                anchor = "end"
            else:
                sx = max(c.x + sw / 2.0 + 2.0, min(c.x + c.w - sw / 2.0 - 2.0, sx))
            hdr_el = c.add("text", {
                "x": f"{sx:.2f}",
                "y": f"{hdr_y:.2f}",
                "text-anchor": anchor,
                "font-size": f"{font_size:.1f}",
                "font-family": c.style["font_family"],
                "font-weight": "700",
                "fill": "#334155",
            })
            hdr_el.text = slbl
            bx0 = sx - sw / 2.0 if anchor == "middle" else (sx - sw if anchor == "end" else sx)
            placed_boxes.append((bx0 - 2, hdr_y - font_size, bx0 + sw + 2, hdr_y + 3))

    out_links_by_src = {n["id"]: [] for n in nodes}
    in_links_by_tgt = {n["id"]: [] for n in nodes}
    for idx, e in enumerate(links):
        out_links_by_src[e["source"]].append((idx, e))
        in_links_by_tgt[e["target"]].append((idx, e))

    out_offset = {}
    for src, lst in out_links_by_src.items():
        lst.sort(key=lambda pair: (positions[pair[1]["target"]][1] + positions[pair[1]["target"]][2] / 2.0, cols[pair[1]["target"]], pair[0]))
        acc = 0.0
        for idx, e in lst:
            out_offset[idx] = acc
            acc += float(e["value"]) * units

    in_offset = {}
    for tgt, lst in in_links_by_tgt.items():
        lst.sort(key=lambda pair: (positions[pair[1]["source"]][1] + positions[pair[1]["source"]][2] / 2.0, cols[pair[1]["source"]], pair[0]))
        acc = 0.0
        for idx, e in lst:
            in_offset[idx] = acc
            acc += float(e["value"]) * units

    ribbon_records = []
    draw_order = sorted(
        range(len(links)),
        key=lambda idx: (
            1 if (links[idx].get("tone") in {"negative", "warning"} or links[idx].get("_is_residual")) else 0,
            -float(links[idx]["value"]),
        ),
    )
    for idx in draw_order:
        e = links[idx]
        src, tgt = e["source"], e["target"]
        x1, ny1, _ = positions[src]
        x2, ny2, _ = positions[tgt]
        y1 = ny1 + out_offset[idx]
        y2 = ny2 + in_offset[idx]
        w = max(1.0, float(e["value"]) * units)
        sx0 = x1 + node_w
        tx0 = x2
        dx = max(12.0, tx0 - sx0)
        c1x = sx0 + dx * 0.48
        c2x = tx0 - dx * 0.48

        etone = e.get("tone")
        if etone in tone_colors:
            rcolor = tone_colors[etone]
        elif color_mode == "target":
            rcolor = node_colors[tgt]
        elif color_mode == "semantic":
            rcolor = tone_colors.get(node_map[tgt].get("tone") or node_map[src].get("tone") or "neutral", primary_accent)
        else:
            rcolor = node_colors[src]

        opacity = base_ribbon_opacity
        if etone in {"negative", "warning"} or e.get("_is_residual"):
            opacity = min(0.62, max(base_ribbon_opacity + 0.14, 0.48))
        elif c.highlight_categories:
            hi_hit = (
                src in c.highlight_categories or tgt in c.highlight_categories
                or node_map[src]["label"] in c.highlight_categories or node_map[tgt]["label"] in c.highlight_categories
            )
            if hi_hit:
                rcolor = c.risk_color if c.highlight_tone == "risk" else primary_accent
                opacity = min(0.60, max(base_ribbon_opacity + 0.14, 0.48))
            else:
                rcolor = "#CBD5E1"
                opacity = 0.24

        d = (
            f"M {sx0:.2f} {y1:.2f} "
            f"C {c1x:.2f} {y1:.2f} {c2x:.2f} {y2:.2f} {tx0:.2f} {y2:.2f} "
            f"L {tx0:.2f} {y2 + w:.2f} "
            f"C {c2x:.2f} {y2 + w:.2f} {c1x:.2f} {y1 + w:.2f} {sx0:.2f} {y1 + w:.2f} Z"
        )
        attrs = {
            "d": d,
            "fill": rcolor,
            "fill-opacity": f"{opacity:.2f}",
            "data-sankey-link": f"{src}->{tgt}",
        }
        if e.get("_is_residual"):
            attrs["data-sankey-residual"] = "true"
        c.add("path", attrs)
        ribbon_records.append((idx, e, sx0, y1 + w / 2.0, c1x, c2x, tx0, y2 + w / 2.0, w))

    for nd in nodes:
        nid = nd["id"]
        nx, ny, nh = positions[nid]
        attrs = {
            "x": f"{nx:.2f}",
            "y": f"{ny:.2f}",
            "width": f"{node_w:.2f}",
            "height": f"{nh:.2f}",
            "rx": "2",
            "fill": node_colors[nid],
            "data-sankey-node": nid,
        }
        if nd.get("_is_residual"):
            attrs["data-sankey-residual"] = "true"
        c.add("rect", attrs)

    def _boxes_overlap(b1, b2, pad=2.0):
        return not (b1[2] + pad <= b2[0] or b2[2] + pad <= b1[0] or b1[3] + pad <= b2[1] or b2[3] + pad <= b1[1])

    def _draw_label_block(lines, lx, ly_center, anchor, color_hex, *, sub_color="#475569", bold_first=True, halo=False):
        line_h = font_size * 1.24
        widths = [
            measure_text(ln, **(bold_kw if (i == 0 and bold_first) else style_kw))
            for i, ln in enumerate(lines)
        ]
        tw = max(widths)
        total_h = font_size + line_h * max(0, len(lines) - 1)
        top_y = ly_center - total_h / 2.0
        x0 = lx - tw / 2.0 if anchor == "middle" else (lx - tw if anchor == "end" else lx)
        y0 = top_y
        x1 = x0 + tw
        y1 = top_y + total_h
        if halo:
            c.add("rect", {
                "x": f"{x0 - 4.0:.2f}",
                "y": f"{y0 - 2.0:.2f}",
                "width": f"{tw + 8.0:.2f}",
                "height": f"{total_h + 4.0:.2f}",
                "rx": "3",
                "fill": "#FFFFFF",
                "fill-opacity": "0.88",
            })
        for i, ln in enumerate(lines):
            base_y = top_y + font_size * 0.88 + i * line_h
            t_el = c.add("text", {
                "x": f"{lx:.2f}",
                "y": f"{base_y:.2f}",
                "text-anchor": anchor,
                "font-size": f"{font_size:.1f}",
                "font-family": c.style["font_family"],
                "font-weight": "700" if (i == 0 and bold_first) else str(c.style["weight"]),
                "fill": color_hex if i == 0 else sub_color,
            })
            t_el.text = ln
        box = (x0 - (4.0 if halo else 1.0), y0 - (2.0 if halo else 1.0), x1 + (4.0 if halo else 1.0), y1 + (2.0 if halo else 1.0))
        placed_boxes.append(box)
        return box

    # Place node labels with full cross-column collision awareness
    line_h = font_size * 1.24
    for col_idx in range(n_cols):
        last_y_bottom = plot_top - 2.0
        for nid in levels[col_idx]:
            nd = node_map[nid]
            nx, ny, nh = positions[nid]
            lines = node_label_lines[nid]
            tw = _node_label_width(nid)
            total_h = font_size + line_h * max(0, len(lines) - 1)
            is_first = col_idx == 0
            is_last = col_idx == n_cols - 1

            # Build candidate (lx, anchor, need_halo) options and pick first non-colliding inside bounds
            cands = []
            if is_first and outer_left:
                cands.append((nx - 8.0, "end", False))
            elif is_last and outer_right:
                cands.append((nx + node_w + 8.0, "start", False))
            elif is_last:
                cands.append((nx - 6.0, "end", True))
                cands.append((nx + node_w + 6.0, "start", True))
            elif is_first:
                cands.append((nx + node_w + 6.0, "start", True))
            else:
                # Intermediate node: prefer side with less neighbor conflict (right first, then left)
                if nd.get("_is_residual"):
                    cands.append((nx - 8.0, "end", True))
                    cands.append((nx + node_w + 6.0, "start", True))
                else:
                    cands.append((nx + node_w + 6.0, "start", True))
                    cands.append((nx - 8.0, "end", True))

            ly_center = max(plot_top + total_h / 2.0, min(c.y + c.h - total_h / 2.0 - 2.0, ny + nh / 2.0))
            if ly_center - total_h / 2.0 < last_y_bottom:
                ly_center = min(c.y + c.h - total_h / 2.0 - 2.0, last_y_bottom + total_h / 2.0 + 3.0)

            chosen = None
            for lx_c, anc_c, halo_c in cands:
                x0 = lx_c - tw if anc_c == "end" else lx_c
                x1 = x0 + tw
                if x0 < c.x + 2.0 or x1 > c.x + c.w - 2.0:
                    continue
                for dy in (0.0, -total_h - 4.0, total_h + 4.0, -nh / 2.0 - total_h / 2.0 - 4.0):
                    yc = max(plot_top + total_h / 2.0, min(c.y + c.h - total_h / 2.0 - 2.0, ly_center + dy))
                    box = (x0 - 4.0, yc - total_h / 2.0 - 2.0, x1 + 4.0, yc + total_h / 2.0 + 2.0)
                    if not any(_boxes_overlap(box, pb, pad=2.0) for pb in placed_boxes):
                        chosen = (lx_c, yc, anc_c, halo_c)
                        break
                if chosen:
                    break
            if chosen is None:
                lx_c, anc_c, halo_c = cands[0]
                if anc_c == "start" and lx_c + tw > c.x + c.w - 2.0:
                    lx_c = max(c.x + 2.0, c.x + c.w - 2.0 - tw)
                elif anc_c == "end" and lx_c - tw < c.x + 2.0:
                    lx_c = min(c.x + c.w - 2.0, c.x + 2.0 + tw)
                chosen = (lx_c, ly_center, anc_c, halo_c)

            lx, yc, anc, need_halo = chosen
            lbl_col = tone_colors["negative"] if nd.get("tone") == "negative" else c.text_color
            sub_col = tone_colors["negative"] if nd.get("tone") == "negative" else "#475569"
            box = _draw_label_block(lines, lx, yc, anc, lbl_col, sub_color=sub_col, bold_first=True, halo=need_halo)
            last_y_bottom = max(last_y_bottom, box[3] + 2.0)

    # Place collision-free link value labels (skip redundant 1:1 stickers on compact plots; never overlap)
    if show_values and show_link_values:
        compact_span = plot_w < 380.0
        for idx, e, sx0, sy0, c1x, c2x, tx0, ty0, w in sorted(ribbon_records, key=lambda r: -r[8]):
            if w < font_size * 0.72 and len(links) > 6:
                continue
            src, tgt = e["source"], e["target"]
            is_redundant_1to1 = (
                compact_span
                and not e.get("label")
                and (len(in_links_by_tgt[tgt]) == 1 or len(out_links_by_src[src]) == 1)
            )
            if is_redundant_1to1:
                continue
            val_txt = _sankey_fmt_val(c, float(e["value"]), unit=unit)
            if e.get("label"):
                val_txt = f"{e['label']} {val_txt}"
            tw = measure_text(val_txt, **style_kw)
            placed = False
            v_offsets = [0.0]
            if w >= font_size * 2.2:
                shift = min(w * 0.28, font_size * 1.4)
                v_offsets.extend([shift, -shift])
            for t in (0.50, 0.64, 0.36, 0.74, 0.26):
                mt = 1.0 - t
                bx = (mt ** 3) * sx0 + 3 * (mt ** 2) * t * c1x + 3 * mt * (t ** 2) * c2x + (t ** 3) * tx0
                by_mid = (mt ** 3) * sy0 + 3 * (mt ** 2) * t * sy0 + 3 * mt * (t ** 2) * ty0 + (t ** 3) * ty0
                for v_off in v_offsets:
                    by = by_mid + v_off
                    box = (bx - tw / 2.0 - 4.0, by - font_size / 2.0 - 2.0, bx + tw / 2.0 + 4.0, by + font_size / 2.0 + 2.0)
                    if box[0] < c.x + 2.0 or box[2] > c.x + c.w - 2.0 or box[1] < plot_top - 2.0 or box[3] > c.y + c.h - 2.0:
                        continue
                    if not any(_boxes_overlap(box, pb, pad=2.0) for pb in placed_boxes):
                        lcol = tone_colors["negative"] if e.get("tone") == "negative" else "#1E293B"
                        _draw_label_block([val_txt], bx, by, "middle", lcol, bold_first=False, halo=True)
                        placed = True
                        break
                if placed:
                    break
            if not placed and not compact_span and len(links) <= 6:
                bx = (sx0 + tx0) / 2.0
                by = (sy0 + ty0) / 2.0
                box = (bx - tw / 2.0 - 4.0, by - font_size / 2.0 - 2.0, bx + tw / 2.0 + 4.0, by + font_size / 2.0 + 2.0)
                if not any(_boxes_overlap(box, pb, pad=1.0) for pb in placed_boxes):
                    _draw_label_block([val_txt], bx, by, "middle", "#1E293B", bold_first=False, halo=True)

    c.node.set("data-sankey-crossings-before", str(model["crossings_before"]))
    c.node.set("data-sankey-crossings-after", str(model["crossings_after"]))
    if model["residuals_added"]:
        c.node.set("data-sankey-residuals", str(len(model["residuals_added"])))


def _graph(c,key,data,options):
    nodes,links=data["nodes"],data["links"];ids=[n["id"] for n in nodes];incoming={i:0. for i in ids};outgoing={i:0. for i in ids}
    for e in links:incoming[e["target"]]+=e["value"];outgoing[e["source"]]+=e["value"]
    if key=="chord":
        radius=min(c.width,c.height)*.38;cx=c.left+c.width/2;cy=c.top+c.height/2;gap=.05
        total=sum(incoming[i]+outgoing[i] for i in ids);angle=-math.pi/2;spans={};cursors={}
        for j,node in enumerate(nodes):
            i=node["id"];span=(math.tau-gap*len(ids))*(incoming[i]+outgoing[i])/total
            spans[i]=(angle,angle+span);cursors[i]=angle
            _sector(c,cx,cy,radius+9,radius,angle,angle+span,c.colors[j%6])
            middle=angle+span/2;c.text(node["label"],cx+(radius+c.size*2)*math.cos(middle),cy+(radius+c.size*2)*math.sin(middle),"middle")
            angle+=span+gap
        for e in links:
            slices=[]
            for node in (e["source"],e["target"]):
                start=cursors[node];end=start+(spans[node][1]-spans[node][0])*e["value"]/(incoming[node]+outgoing[node]);cursors[node]=end
                steps=max(2,math.ceil((end-start)/.05));slices.append([(cx+radius*math.cos(start+(end-start)*i/steps),cy+radius*math.sin(start+(end-start)*i/steps)) for i in range(steps+1)])
            a,b=slices
            path="M "+" L ".join(f"{x:g} {y:g}" for x,y in a)+f" Q {cx:g} {cy:g} {b[0][0]:g} {b[0][1]:g} L "+" L ".join(f"{x:g} {y:g}" for x,y in b[1:])+f" Q {cx:g} {cy:g} {a[0][0]:g} {a[0][1]:g} Z"
            c.add("path",{"d":path,"fill":c.colors[ids.index(e["source"])%6],"fill-opacity":.55})
        return
    if key=="sankey":
        _render_sankey(c, data, options)
        return
    from presentation_chart_network import draw_network
    draw_network(c, nodes, links, _label_span, _voronoi_cells, _flow_label_center)


def render_chart_asset(renderer, item):
    key = _id(item.get("asset")); data, options = _validate(key, item.get("data"), item.get("options", {}))
    extras = set(item) - {"id", "type", "asset", "data", "options", "frame", "metadata", "source_ref", "content_ref", "relation_ref", "role", "opacity"}
    if extras: raise TemplateInputError(f"chart asset does not accept raw style or geometry fields: {sorted(extras)}")
    c = _Canvas(renderer, item); family = _family(key)
    if key == "column-line":
        c.single_axis = _is_combo_single_axis(data, options)
    if key == "column-line" and not c.single_axis and sum(map(c.text_width, data["series_units"])) + .2 * c.size > c.w:
        raise TemplateInputError("column-line axis units cannot fit together; enlarge the container")
    note = reserve_note(c, options["note"], renderer.helpers) if "note" in options else None
    if data.get("formulas") or data.get("reference_lines"):
        from presentation_chart_thinkcell import (
            draw_formula_strip, plotted_reference_lines, validate_and_compute_formulas,
        )
        c.references = plotted_reference_lines(key, family, data)
        draw_formula_strip(c, validate_and_compute_formulas(key, family, data), c.references, identifier=key)
    if family == "category": _category(c, key, data, options)
    elif family == "xy": _xy(c, key, data)
    elif family == "samples": _samples(c, key, data, options)
    elif family == "ranges": _ranges(c, key, data)
    elif family == "matrix": _matrix(c, data)
    elif family == "timeline":
        metadata = item.get("metadata")
        target = metadata.get("joint_height_px") if isinstance(metadata, dict) else None
        _timeline(c, key, data, joint=type(target) is int and target > 0)
    elif family == "hierarchy": _hierarchy(c, key, data)
    elif family == "graph": _graph(c, key, data, options)
    elif family == "geography":
        metadata = item.get("metadata")
        if (key in {"map-proportional-symbol", "scaled-cartogram"} and not options
                and "role" not in item and "opacity" not in item
                and isinstance(metadata, dict) and metadata.get("ui_block_id") == "ft_chart"
                and metadata.keys() == {"ui_block_id", "ui_block_instance_id"}
                and isinstance(metadata["ui_block_instance_id"], str)
                and metadata["ui_block_instance_id"].strip()):
            # These bare FT maps have no axis text, key or footer. Reclaim
            # the Cartesian gutters symmetrically before uniform projection.
            inset = c.size / 2
            c.left, c.right = c.x + inset, c.x + c.w - inset
            c.top, c.bottom = c.y + inset, c.y + c.h - inset
            c.width, c.height = c.right - c.left, c.bottom - c.top
            # Native PowerPoint text bounds can extend about .3em to the
            # right of the measured run, even with a centred SVG anchor.
            c.map_label_tail = .35 * c.size
            authored = _map_authored_lines(data["regions"])
            c.map_authored_lines = authored
            try:
                _geography(c, key, data)
            except TemplateInputError:
                # Retry on an untouched canvas. Even a late label failure
                # must not leave duplicated regions or orphaned symbols.
                c = _Canvas(renderer, item)
                c.map_authored_lines = authored
                _geography(c, key, data)
        else:
            _geography(c, key, data)
    elif family == "field": _field(c, key, data)
    elif family == "sets": _sets(c, data)
    elif family == "voronoi": _voronoi(c, data)
    c.draw_axis_labels()
    if c.title:
        from presentation_chart_chrome import chart_chrome, render_chrome
        render_chrome(c.node, chart_chrome((c.x, c.y, c.w, c.h), c.title, [], c.style), c.colors)
    if note:
        draw_note(c, note)
    if c.references or data.get("formulas"):
        from presentation_chart_thinkcell import check_analytical_labels
        check_analytical_labels(c)
    if c.references:
        from presentation_chart_thinkcell import draw_reference_lines
        if c.min_reference_axis > (c.width if c.reference_scale.get("horizontal") else c.height):
            raise TemplateInputError("chart reference_lines cannot fit without reducing the observed range below one pixel")
        draw_reference_lines(c, c.references, **c.reference_scale)
    if c._point_values:
        # All series, legend leaders, axis labels and analytical overlays now
        # have final coordinates. Keep the original series/category order.
        from presentation_chart_point_labels import draw_point_values
        draw_point_values(c, c._point_values, _map_band)
    return c.node


def _combo_tick_labels(c, labels, available):
    """Try an equivalent decimal exponent only when the original margin is too narrow."""
    if max(map(c.text_width, labels)) <= available:
        return labels
    with localcontext(Context(prec=40)):
        return [min(label, format(Decimal(label).normalize(), "e").replace("e+", "e"), key=c.text_width)
                for label in labels]


def _combo_unit_lane(c, step, point_radius, bar_domain, line_domain):
    """Reuse the plot corners only if the marks cannot reach either unit."""
    size = c.size
    widths = [c.text_width(unit) for unit in c.data["series_units"]]
    show_values = c.options.get("show_values")
    gap = .2 * size
    left, right = c.left, c.right
    if sum(widths) + gap > c.width:
        # A separate row can extend above the two numeric tick columns.
        left, right = c.x, c.x + c.w
    baseline = c.top
    if c.data.get("formulas") or c.data.get("annotations"):
        baseline += size
    if c.scenario:
        baseline = max(baseline, c.y + 2.8 * size)
    if c.options.get("y_label"):
        c.y_label_baseline = baseline
        baseline += 1.5 * size
    # The nearest column edge is (.5 - .3) steps in, and the nearest
    # line point is half a step in, less its radius. Gridlines span both.
    clearance = min(.2 * step, .5 * step - point_radius)
    separate = left != c.left or c.gridlines or show_values or bool(c.references)
    if not separate and max(widths) + gap > clearance:
        lo, hi = bar_domain
        llo, lhi = line_domain
        bars, line = c.data["series"]
        height = c.bottom - baseline
        depth = .3 * size + gap
        previous = None

        def near_unit(start, end):
            return start < left + widths[0] + gap or end > right - widths[1] - gap

        for i, (value, rate) in enumerate(zip(bars["values"], line["values"])):
            x = c.left + step * (i + .5)
            bar = height * ((hi - max(0, value)) / (hi - lo))
            point = height * ((lhi - rate) / (lhi - llo))
            # Bound each joining segment by its endpoints plus the marker radius.
            if ((bar <= depth and value and near_unit(x - .3 * step, x + .3 * step))
                    or (point <= depth + point_radius and near_unit(x - point_radius, x + point_radius))
                    or (previous is not None and min(previous, point) <= depth + point_radius
                        and near_unit(x - step - point_radius, x + point_radius))):
                separate = True
                break
            previous = point
    if separate:
        # A tick at the maximum starts .7em above the axis. A bar value
        # starts 1.35em above it. A marker extends a radius above its centre.
        above = max(point_radius, size * (1.35 if show_values else .7))
        c.top = baseline + .3 * size + gap + above
    else:
        c.top = baseline
    c.height = c.bottom - c.top
    if c.height < size * 1.5:
        raise TemplateInputError("column-line units leave insufficient plot height; enlarge the container")
    return left, right, baseline


def _is_combo_single_axis(data, options=None):
    opts = options or {}
    if opts.get("single_axis") is True:
        return True
    if opts.get("single_axis") is False:
        return False
    units = data.get("series_units") or []
    if len(units) == 2 and str(units[0]).strip() == str(units[1]).strip():
        if not any(isinstance(r, dict) and r.get("series") == 1 for r in (data.get("reference_lines") or [])):
            return True
    return False


def _combo(c, data, options=None):
    options = options or {}
    bars, line = data["series"]
    single_axis = bool(getattr(c, "single_axis", False))
    if single_axis:
        lo, hi = _reference_extent(c, list(bars["values"]) + list(line["values"]), series=0)
        llo, lhi = lo, hi
    else:
        lo, hi = _reference_extent(c, bars["values"], series=0)
        llo, lhi = _reference_extent(c, line["values"], series=1)
    # A separate, explicitly labelled scale is part of the contract on dual-axis mode;
    # single_axis shares one unified scale when both series use identical units.
    left_ticks = _axis_scale(lo, hi, integer=c._data_is_integer and (hi - lo) >= 2)
    left_labels = _combo_tick_labels(c, [label for _, label in left_ticks], c.left - c.x - .5 * c.size)
    left_ticks = [(pos, label) for (pos, _), label in zip(left_ticks, left_labels)]
    min_left = c.x + max(map(c.text_width, left_labels)) + c.size * .5
    if single_axis:
        right_values, right_text = [], {}
        max_right = c.x + c.w - c.size * .8
        c.left, c.right = max(c.left, min_left), min(c.right, max_right)
    else:
        right_values = compute_nice_axis_ticks(llo, lhi, integer=_values_are_integers(line["values"]) and (lhi - llo) >= 2)
        c.right -= c.size * 3
        right_labels = _combo_tick_labels(c, [_format_axis_tick(v) for v in right_values], c.x + c.w - c.right - .4 * c.size)
        right_text = dict(zip(right_values, right_labels))
        max_right = c.x + c.w - max(map(c.text_width, right_labels)) - c.size * .4
        c.left, c.right = max(c.left, min_left), min(c.right, max_right)
    # Reclaim unused tick margins only if adjacent categories or the first
    # legend item would run into their neighbours at the default spacing.
    # text_width already includes glyph headroom. The two category centres
    # must be separated by at least the sum of the measured half-widths.
    advances = [c.text_width(label) for label in data["categories"]]
    min_step = max(((a + b) / 2 for a, b in pairwise(advances)), default=0)
    if not options.get("x_label"):
        min_step = max(min_step, advances[0] - .6 * c.size, advances[-1] - .4 * c.size)
    required = len(advances) * min_step
    legend = [bars["name"], line["name"]]
    explicit_axes = bool(c.references or data.get("formulas")) and not single_axis
    if explicit_axes:
        # Bind the full names once, even when there are eight analytics.
        # This row is below both tick columns and can use the whole slot.
        legend = ["左轴 " + legend[0], "右轴 " + legend[1]]
        widths = [c.size + c.text_width(text) for text in legend]
        span = sum(widths) + c.size
        if span > c.w:
            raise TemplateInputError("column-line series names and axes cannot fit together; enlarge the container")
        first = c.x + (c.w - span) / 2
        positions = [first, first + widths[0] + c.size]
    else:
        required = max(required, 2 * (c.text_width(legend[0]) + 1.2 * c.size))
    if c.right - c.left < required:
        c.left, c.right = min_left, max_right
        if c.right - c.left < required:
            raise TemplateInputError("column-line categories or legend cannot fit between ticks; enlarge the container")
    if options.get("x_label"):
        c.tick_offset = 1.8
        c.bottom -= c.size * 1.2
    c.reserve_ticks()
    if data.get("annotations"):
        _draw_category_annotations(c, "column-line", data, data["categories"], [bars["values"], line["values"]])
    step = c.width / len(data["categories"])
    point_radius = 4
    left, right, baseline = _combo_unit_lane(c, step, point_radius, (lo, hi), (llo, lhi))
    c.axes(lo, hi, scale=left_ticks)
    if single_axis:
        c.text(data["series_units"][0], left, baseline)
    else:
        c.line(c.right, c.top, c.right, c.bottom)
        c.text(data["series_units"][0], left, baseline)
        c.text(data["series_units"][1], right, baseline, "end")

    def project(value, lower=lo, upper=hi):
        scaled = c.height * (value - lower)
        if not math.isfinite(scaled):
            return c.bottom - c.height * ((value - lower) / (upper - lower))
        return c.bottom - scaled / (upper - lower)

    if not single_axis:
        right_ticks = [((v - llo) / (lhi - llo), v) for v in right_values]
        for _, tv in c.spaced_ticks(right_ticks, False):
            c.text(right_text[tv], c.right + c.size * .4, project(tv, llo, lhi) + c.size * .3)
    coords = []
    zero = project(0)
    bar_col = c.colors[0] if single_axis else c.colors[1]
    bar_fills = []
    for i,(label,value,rate) in enumerate(zip(data["categories"],bars["values"],line["values"])):
        x=c.left+step*(i+.5); y=project(value)
        bfill = c.cat_color(label, bar_col)
        bar_fills.append(bfill)
        c.rect(x-step*.3,min(zero,y),step*.6,abs(zero-y),bfill)
        if options.get("show_values"):
            ly = (min(zero, y) - c.size * .35) if value >= 0 else (max(zero, y) + c.size * 1.05)
            c.text(_bridge_number(Decimal(str(value))), x, ly, "middle")
        coords.append((x, project(rate, llo, lhi)))
        c.text(label,x,c.bottom+c.size*c.tick_offset,"middle")
    line_col = c.focus if single_axis else c.colors[0]
    c.path(coords, line_col, width=3)
    line_unit = str((data.get("series_units") or ["", ""])[1] or "").strip()
    is_pct_line = "%" in line_unit
    for idx_pt, ((x, y), rate, bar_val, bfill) in enumerate(zip(coords, line["values"], bars["values"], bar_fills)):
        c.circle(x, y, point_radius, line_col)
        if options.get("show_line_values"):
            lbl_s = f"{_bridge_number(Decimal(str(rate)))}%" if is_pct_line else _bridge_number(Decimal(str(rate)))
            bar_top = min(zero, project(bar_val))
            bar_bot = max(zero, project(bar_val))
            # Prefer above the marker; flip cleanly below when near plot top ceiling or colliding with bar value label.
            ly_pt = y - point_radius - c.size * .48
            near_top = (ly_pt - c.size * .85) < c.top
            hits_bar_val = bool(options.get("show_values")) and abs(ly_pt - (bar_top - c.size * .35)) < c.size * 1.15
            if near_top or hits_bar_val:
                ly_pt = y + point_radius + c.size * 1.18
            ly_pt = max(c.top + c.size * .85, min(c.bottom - c.size * .25, ly_pt))
            # Switch label color to crisp white only when the text fits both vertically AND horizontally inside a dark bar.
            # If vertically inside a narrow dark bar (label wider than bar), draw a crisp white halo pill + dark ink to prevent edge clipping.
            bar_w = step * .6
            lbl_w = c.text_width(lbl_s)
            inside_bar_v = (bar_bot - bar_top) > c.size * 1.4 and (bar_top + c.size * .85) <= ly_pt <= (bar_bot - c.size * .15)
            is_dark_bar = str(bfill).upper() != "#C8D0D8"
            if inside_bar_v and is_dark_bar:
                if lbl_w <= bar_w - 4:
                    c.text(lbl_s, x, ly_pt, "middle", color="#FFFFFF")
                else:
                    pad_x = 3.0
                    pill_h = c.size * 1.12
                    pill_x = max(c.x + 1.0, min(c.x + c.w - lbl_w - pad_x * 2 - 1.0, x - lbl_w / 2 - pad_x))
                    pill_y = ly_pt - c.size * .88
                    c.add("rect", {
                        "x": f"{pill_x:.2f}",
                        "y": f"{pill_y:.2f}",
                        "width": f"{lbl_w + pad_x * 2:.2f}",
                        "height": f"{pill_h:.2f}",
                        "rx": "3",
                        "fill": "#FFFFFF",
                        "stroke": "#E2E8F0",
                        "stroke-width": "0.75",
                    })
                    c.text(lbl_s, x, ly_pt, "middle", color=line_col)
            else:
                c.text(lbl_s, x, ly_pt, "middle", color=line_col)
    # Legend colours correspond to the two marks rather than the default slots.
    if not explicit_axes:
        positions = [c.left, c.left + c.width / 2]
    for x, name, color in zip(positions, legend, (bar_col, line_col)):
        c.rect(x, c.y + c.h - c.size, c.size * .7, c.size * .7, color)
        c.text(name, x + c.size, c.y + c.h - .4 * c.size)
    if c.references:
        c.reference_scale = dict(lo=lo, hi=hi, scale_v=project, step=step,
                                 secondary=None if single_axis else (llo, lhi, lambda v: project(v, llo, lhi)))


def _projector(c, points, coordinates="planar"):
    if coordinates == "lonlat":
        if any(not -180<=x<=180 or not -85<=y<=85 for x,y in points):
            raise TemplateInputError("lonlat input requires longitude [-180,180], latitude [-85,85]")
        if max(p[0] for p in points)-min(p[0] for p in points)>180:
            raise TemplateInputError("antimeridian crossing requires a dedicated projection; this asset supports regional maps only")
        factor=math.cos(math.radians(sum(p[1] for p in points)/len(points)))
    else:factor=1
    xs=[p[0]*factor for p in points];ys=[p[1] for p in points];xmin,xmax=_extent(xs,False);ymin,ymax=_extent(ys,False)
    scale=min(c.width/(xmax-xmin),c.height/(ymax-ymin));ox=c.left+(c.width-(xmax-xmin)*scale)/2;oy=c.top+(c.height-(ymax-ymin)*scale)/2
    return lambda p:(ox+(p[0]*factor-xmin)*scale,oy+(ymax-p[1])*scale)


def _centroid(points):
    area=_polygon_area(points)
    return tuple(sum((a[j]+b[j])*(a[0]*b[1]-b[0]*a[1]) for a,b in zip(points,points[1:]+points[:1]))/(6*area) for j in (0,1))


def _ramp(value, lo, hi):
    t=(value-lo)/(hi-lo) if hi>lo else .5
    return "#"+"".join(f"{round(a+(b-a)*t):02X}" for a,b in zip((225,235,245),(7,86,184)))


def _contrast_color(color):
    r,g,b=(int(color[i:i+2],16) for i in (1,3,5))
    return "#333333" if .2126*r+.7152*g+.0722*b>155 else "#FFFFFF"


def _map_band(a, b, u, v, half):
    """Project the part of a segment inside |y| <= half onto the x axis."""
    if b > v:
        a, b, u, v = u, v, a, b
    if b > half or v < -half:
        return None
    if v > b:
        dx = u - a
        a, u = a + dx * max(0., (-half - b) / (v - b)), u - dx * max(0., (v - half) / (v - b))
    return min(a, u), max(a, u)


def _map_strip(a, b, u, v, half):
    """Distances left and right to the edge (a,b)-(u,v) clipped to |y| <= half."""
    span = _map_band(a, b, u, v, half)
    if span is None:
        return math.inf, math.inf
    a, u = span
    if u < 0:
        return -u, math.inf
    if a > 0:
        return math.inf, a
    return 0., 0.


def _map_room(c, polygons, region, center, hw, hh):
    """Clearance for a disk and the swept box of a horizontal or vertical label.

    A point test alone misses re-entrant edges. Intersect every boundary with
    the two padded strips through the centroid, including adjacent regions.
    """
    x, y = center
    left, right, up, down = x - c.left, c.right - x, y - c.top, c.bottom - y
    radius = min(left, right, up, down)
    for key, points in polygons.items():
        inside = False
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            a, b, u, v = ax - x, ay - y, bx - x, by - y
            if (b > 0) != (v > 0) and a - b * (u - a) / (v - b) > 0:
                inside = not inside
            dx, dy = u - a, v - b
            length2 = dx * dx + dy * dy
            t = min(1., max(0., -(a * dx + b * dy) / length2)) if length2 else 0.
            radius = min(radius, math.hypot(a + t * dx, b + t * dy))
            lft, rgt = _map_strip(a, b, u, v, hh)
            top, bot = _map_strip(b, a, v, u, hw)
            left, right = min(left, lft), min(right, rgt)
            up, down = min(up, top), min(down, bot)
        if inside != (key == region):
            raise TemplateInputError(f"map region {region!r}: centroid outside region or ambiguous ownership")
    return radius, up, right, down, left


def _map_label_lines(c, label, regions):
    """Keep the original first. Only a failed fit requests a balanced split."""
    yield (label,)
    # Without a declared unit span, do not split a potentially quantified label.
    if any(ch.isdigit() for ch in label):
        return
    from text_measure import _has_unclosed_cjk_delimiter, _protected_units
    units = _protected_units(label)
    if "".join(units) != label:
        return  # preserve author whitespace and explicit line breaks
    # Eligible starts are lexical/grapheme boundaries outside a quoted phrase.
    cuts = {}
    pos = 0
    for unit in units[:-1]:
        pos += len(unit)
        if not _has_unclosed_cjk_delimiter(label[:pos]):
            cuts[pos] = c.text_width(label[:pos])
    if not cuts:
        return
    full = c.text_width(label)

    def nearest(target):
        # Resolve equal advance distances independently of floating noise.
        return min(cuts, key=lambda p: (round(abs(cuts[p] - target), 6), -p))

    # Equal-width labels with a common first half benefit from keeping that
    # same break across regions. Bisect both halves if thirds would lose it.
    mid = nearest(full / 2)
    shared = mid not in (nearest(full / 3), nearest(2 * full / 3)) and any(
        r["label"] != label and r["label"].startswith(label[:mid])
        and abs(c.text_width(r["label"]) - full) < .01 for r in regions)
    for n in ((2, 4, 3) if shared else (2, 3, 4)):
        if len(cuts) < n - 1:
            continue
        ends = [0, *(nearest(full * i / n) for i in range(1, n)), len(label)]
        lines = tuple(label[a:b] for a, b in zip(ends, ends[1:]))
        if all(len(line.strip()) >= 2 for line in lines):
            yield lines  # never rescue a cramped label with isolated characters


def _map_authored_lines(regions):
    """Preserve explicit FT line breaks even on a classic-viewport retry."""
    authored = {}
    for region in regions:
        label = region["label"]
        lines = tuple(label.splitlines())
        if lines == (label,):
            continue
        if (not lines or not label.endswith(lines[-1])
                or any(not line or line.strip() != line or "\t" in line or "  " in line for line in lines)):
            raise TemplateInputError(f"map region {region['id']!r}: blank line or ambiguous multiline whitespace")
        authored[region["id"]] = lines
    return authored


def _paint_region_map(c, key, regions, polygons, centers, lo, hi):
    from presentation_palette import contrast_ratio, label_ink

    # The label box extends one em above and .3 em below its baseline.
    # Keep a 2 px inset from the outline and another 2 px from the disk.
    pad = 2.
    bubble = key == "map-proportional-symbol"
    maximum = max(r["value"] for r in regions)
    scale = .12 * min(c.width, c.height)
    least = math.sqrt(min(r["value"] for r in regions if r["value"]) / maximum) if bubble else 0.
    leading = 1.3 * c.size + pad
    rows = []
    for i, r in enumerate(regions):
        rid, label = r["id"], r["label"]
        x, y = centers[rid]
        color = (c.ramp(r["value"], lo, hi) if key == "choropleth" else
                 c.colors[i % 6] if key == "scaled-cartogram" else "#EEF4FA")
        ink = c.contrast(color)
        if contrast_ratio(ink, color) < 4.5:
            ink = label_ink(color)
        # A single scale for all positive values preserves every area ratio.
        # For each direction, leave the full label dimension beyond the disk.
        ratio = 0.
        if bubble and r["value"]:
            ratio = math.sqrt(r["value"] / maximum)
            if not ratio:
                raise TemplateInputError(f"map region {rid!r}: positive symbol below numeric resolution")
        fits_label = False
        authored = c.map_authored_lines and c.map_authored_lines.get(rid)
        candidates = (authored,) if authored else _map_label_lines(c, label, regions)
        for lines in candidates:
            hw = max(map(c.text_width, lines)) / 2 + pad
            hh = .65 * c.size + pad + (len(lines) - 1) * leading / 2
            radius, up, right, down, left = _map_room(c, polygons, rid, (x, y), hw, hh)
            if min(up, down) < hh or min(left, right) < hw:
                continue
            fits_label = True
            room = (up - 2 * hh, right - 2 * hw, down - 2 * hh, left - 2 * hw)
            if ratio:
                limit = (min(radius, max(room)) - pad) / ratio
                if limit * least < 1:
                    continue
                scale = min(scale, limit)
            rows.append((r, color, ink, hw, hh, ratio, room, lines))
            break
        else:
            if fits_label:
                raise TemplateInputError(f"map region {rid!r}: insufficient room for a positive value symbol and label")
            raise TemplateInputError(f"chart map region {rid!r}: label exceeds its allocated container inside the region")

    # Prefer a consistent direction, with a stable tie break up/right/down/left.
    def support(d):
        return sum(bool(ratio and room[d] >= ratio * scale + pad - 1e-7)
                   for _, _, _, _, _, ratio, room, _ in rows)

    order = sorted(range(4), key=support, reverse=True)
    for r, _, _, _, _, ratio, _, _ in rows:
        if ratio and ratio * scale < 1:
            raise TemplateInputError(f"map region {r['id']!r}: insufficient room for a positive value symbol and label")
    shift = c.map_label_tail / 2
    domains = _region_domains(c, polygons) if shift else {}
    full_scale = scale
    floor_scale = min(scale, math.nextafter(1 / least, math.inf)) if least else 0.
    # Allow .01 px per axis against rounding at coincident corner contacts.
    epsilon = .01
    if shift and bubble:
        # A label inside the region must also fit its bounding rectangle.
        # The farthest corner bounds disk clearance. Eliminate infeasible
        # radii in one pass, even for a grid of many small regions.
        for r, _, _, hw, hh, ratio, _, _ in rows:
            if not ratio:
                continue
            rid = r["id"]
            x, y = centers[rid]
            left, top, right, bottom = domains[rid][0]
            gap_x = max(0., max(x - left, right - x) - 2 * (hw + shift))
            gap_y = max(0., max(y - top, bottom - y) - 2 * hh)
            ceiling = math.hypot(gap_x, gap_y)
            if ratio * full_scale > ceiling:
                scale = min(scale, max(floor_scale, (ceiling - 2 * epsilon) / ratio))

    def locate(row, symbol_scale):
        r, _, _, hw, hh, ratio, room, _ = row
        rid = r["id"]
        x, y = centers[rid]
        dx = 0
        radius = ratio * symbol_scale
        if ratio:
            distance = radius + pad
            direction = next(d for d in order if room[d] >= distance - 1e-7)
            dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[direction]
            x, y = x + dx * (distance + hw), y + dy * (distance + hh)
        if not shift:
            return x, y
        # Move only the padded text box within this region, restoring
        # its SVG anchor after solving against the actual symbol radius.
        bounds, local = domains[rid]
        if symbol_scale < full_scale:
            left, top, right, bottom = bounds
            bounds = left + epsilon, top + epsilon, right - epsilon, bottom - epsilon
        disks = [(*centers[rid], radius)] if ratio else []
        views = [bounds]
        if dx:
            # Try the current row and lower corner first. Floating-point
            # ties must not flip a lateral label when the slot moves.
            left, top, right, bottom = bounds
            views.insert(0, (left, max(top, y - hh), right, bottom))
        anchor = (x + shift, y)
        for view in views:
            center = _flow_label_center(anchor, view, hw + shift, hh, rid, local, (), disks)
            if center is not None:
                return (x, y) if math.dist(center, anchor) <= 1e-7 else (center[0] - shift, center[1])
        return None

    # Test every region against the same scale. A blocked region gets one
    # extra bounded scan for a witness at its largest sampled clearance.
    # Taking the minimum only afterwards keeps area ratios independent of
    # input order, without changing the order of paths, labels or symbols.
    positions = []
    for row in rows:
        r, _, _, hw, hh, ratio, _, _ = row
        rid = r["id"]
        fitted = scale
        pos = locate(row, scale)
        if pos is None and ratio and scale > floor_scale:
            bounds, local = domains[rid]
            origin = centers[rid]
            disk = (*origin, ratio * floor_scale)
            center = _flow_label_center(origin, bounds, hw + shift, hh, rid, local, (), [disk],
                                        maximize_clearance=True)
            if center is not None:
                clearance = _map_box_distance(center, origin, hw + shift, hh)
                fitted = min(scale, max(floor_scale, (clearance - 2 * epsilon) / ratio))
                pos = center[0] - shift, center[1]
        if pos is None:
            raise TemplateInputError(f"map region {rid!r}: label cannot fit clear of symbol and boundary")
        positions.append((pos, fitted))

    scale = min(fitted for _, fitted in positions)
    for r, color, *_ in rows:
        c.path(polygons[r["id"]], "#A6A6A6", True, color, 1)
    for row, (pos, fitted) in zip(rows, positions, strict=True):
        r, _, ink, _, _, ratio, _, lines = row
        # A placement verified against a larger disk is still safe. Prefer
        # the closer position when another region reduced the common scale.
        x, y = (locate(row, scale) or pos) if scale < fitted else pos
        if ratio:
            c.circle(*centers[r["id"]], ratio * scale, c.colors[1])
        for j, line in enumerate(lines):
            offset = (j - (len(lines) - 1) / 2) * leading
            c.text(line, x, y + .35 * c.size + offset, "middle", ink)


def _flow_blocked(y, hw, hh, rid, regions, marks, disks=()):
    """Forbidden label-center intervals on one scanline.

    Even/odd crossings ensure unique region ownership. Excluding all edges
    across the *full* text band also catches concave notches and enclosed
    islands. Thus two labels in distinct regions cannot share any area.
    """
    for key, edges in regions.items():
        crossings = []
        for (a, b), (u, v) in edges:
            if (b > y) != (v > y):
                crossings.append(a + (u - a) * (y - b) / (v - b))
            span = _map_band(a, b - y, u, v - y, hh)
            if span is not None:
                yield span[0] - hw, span[1] + hw
        if key == rid:
            crossings.extend((-math.inf, math.inf))  # exclude the exterior
        crossings.sort()
        yield from zip(crossings[::2], crossings[1::2], strict=True)
    for edges, radius in marks:
        # A segment and a filled triangular arrow are both convex. Their
        # clipped projections are single intervals. Inflate in both axes by
        # half the stroke for a conservative bound even at a diagonal cap.
        spans = [part for (a, b), (u, v) in edges
                 if (part := _map_band(a, b - y, u, v - y, hh + radius)) is not None]
        if spans:
            yield min(v[0] for v in spans) - hw - radius, max(v[1] for v in spans) + hw + radius
    for x, v, radius in disks:
        # Intersect the actual disk with the padded vertical label band.
        dy = max(0., abs(v - y) - hh)
        if dy < radius:
            reach = hw + math.sqrt(radius * radius - dy * dy)
            yield x - reach, x + reach


def _map_box_distance(center, point, hw, hh):
    return math.hypot(max(0., abs(center[0] - point[0]) - hw),
                      max(0., abs(center[1] - point[1]) - hh))


def _flow_label_center(anchor, bounds, hw, hh, rid, regions, marks, disks=(), *, maximize_clearance=False):
    """Minimize label displacement or maximize box clearance from a symbol."""
    cx, cy = anchor
    left, top, right, bottom = bounds
    left, top, right, bottom = left + hw, top + hh, right - hw, bottom - hh
    if right < left or bottom < top:
        return None
    # Keep the search bounded. Include exact contact heights for horizontal
    # strokes and tips so a narrow corridor between links is not skipped.
    n = max(1, min(128, math.ceil(bottom - top)))
    rows = {top + (bottom - top) * i / n for i in range(n + 1)}
    rows.add(min(bottom, max(top, cy)))
    for edges, radius in marks:
        for edge in edges:
            for _, v in edge:
                for y in (v - hh - radius - .01, v + hh + radius + .01):
                    if top <= y <= bottom:
                        rows.add(y)
    if disks:
        # Dot charts accept up to 1,000 events. Limit additional exact
        # tangency rows while testing *all* nearby events at every row.
        contacts = {y for _, v, radius in disks for y in (v - hh - radius - .01, v + hh + radius + .01)
                    if top <= y <= bottom}
        rows.update(sorted(contacts, key=lambda y: (abs(y - cy), y))[:32])
    best = None
    for y in sorted(rows, key=lambda v: (abs(v - cy), v)):
        if not maximize_clearance and best is not None and (y - cy) ** 2 > best[0]:
            break
        start = left
        blocked = sorted(_flow_blocked(y, hw, hh, rid, regions, marks, disks))
        for lo, hi in blocked + [(right, math.inf)]:
            if lo >= start:
                if maximize_clearance:
                    # On a free horizontal interval distance to the padded
                    # box is convex. Its maximum occurs at an endpoint.
                    x = max((start, min(lo, right)), key=lambda u: abs(u - cx))
                    candidate = (-round(_map_box_distance((x, y), anchor, hw, hh), 8), y, x)
                else:
                    x = min(max(cx, start), lo, right)
                    candidate = ((x - cx) ** 2 + (y - cy) ** 2, y, x)
                if best is None or candidate < best:
                    best = candidate
            start = max(start, hi)
            if start > right:
                break
    return (best[2], best[1]) if best is not None else None


def _region_domains(c, polygons):
    """Clip label ownership to its plot and the outlines meeting this cell."""
    edges = {k: list(pairwise(p + p[:1])) for k, p in polygons.items()}
    boxes = {}
    for key, polygon in polygons.items():
        x_coords, y_coords = zip(*polygon)
        boxes[key] = min(x_coords), min(y_coords), max(x_coords), max(y_coords)
    domains = {}
    for rid, (left, top, right, bottom) in boxes.items():
        local = {k: edges[k] for k, (l, t, r, b) in boxes.items()
                 if l < right and r > left and t < bottom and b > top}
        bounds = max(c.left, left), max(c.top, top), min(c.right, right), min(c.bottom, bottom)
        domains[rid] = bounds, local
    return domains


def _paint_flow_map(c, regions, polygons, centers, links):
    from presentation_palette import contrast_ratio, label_ink

    paths, marks = [], []
    maximum = max(e["value"] for e in links)
    for link in links:
        a, b = centers[link["source"]], centers[link["target"]]
        length = math.dist(a, b)
        if length <= 1e-9:
            raise TemplateInputError("flow-map endpoints have coincident centroids; supply distinct regional geometries")
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        width = 1 + 9 * (link["value"] / maximum)
        arrow = [b, (b[0] - 12 * ux + 5 * uy, b[1] - 12 * uy - 5 * ux),
                 (b[0] - 12 * ux - 5 * uy, b[1] - 12 * uy + 5 * ux)]
        paths.append((a, b, width, arrow))
        marks.extend([([(a, b)], width / 2), (list(pairwise(arrow + [b])), 1.)])

    pad = 2.
    leading = 1.3 * c.size + pad
    labels = []
    domains = _region_domains(c, polygons)
    for region in regions:
        rid = region["id"]
        bounds, local = domains[rid]
        cx, cy = centers[rid]
        for lines in _map_label_lines(c, region["label"], regions):
            # Retain the established 1.3em label box and allow for side
            # bearings in native single-glyph PowerPoint text boxes.
            hw = max(map(c.text_width, lines)) / 2 + .25 * c.size + pad
            hh = .65 * c.size + pad + (len(lines) - 1) * leading / 2
            center = _flow_label_center((cx, cy - .75 * c.size), bounds, hw, hh, rid, local, marks)
            if center is not None:
                labels.append((lines, center))
                break
        else:
            raise TemplateInputError(f"flow-map region {rid!r}: label cannot fit clear of boundaries, links and arrows")

    fill = "#EEF4FA"
    ink = c.text_color if contrast_ratio(c.text_color, fill) >= 4.5 else label_ink(fill)
    for polygon in polygons.values():
        c.path(polygon, "#A6A6A6", True, fill, 1)
    for a, b, width, arrow in paths:
        c.line(*a, *b, c.colors[1], width)
        c.path(arrow, c.colors[1], True, c.colors[1], 2)
    for lines, (x, y) in labels:
        for j, line in enumerate(lines):
            c.text(line, x, y + .35 * c.size + (j - (len(lines) - 1) / 2) * leading, "middle", ink)


def _tile_vertices(points):
    """Retain source decimals through signed area and centroid calculation."""
    return [(Fraction(str(x)), Fraction(str(y))) for x, y in points]


def _paint_equalised_cartogram(c, regions, coordinates):
    from presentation_palette import contrast_ratio, label_ink

    # The supported regional projection is affine, with positive longitude
    # scale and inverted latitude. Order before projection so translated
    # viewports cannot swap the colours of regions on the same parallel.
    polygons = {r["id"]: _tile_vertices(r["boundary"]) for r in regions}
    centers = {rid: _centroid(polygon) for rid, polygon in polygons.items()}
    project = _projector(c, [p for poly in polygons.values() for p in poly], coordinates)
    count = max(2, math.ceil(math.sqrt(len(regions))))
    pitch = min(c.width, c.height) / count
    if pitch <= 3:
        raise TemplateInputError("equalised cartogram needs a larger plot")
    cols, rows = max(count, int(c.width / pitch)), max(count, int(c.height / pitch))
    free = {(i, j) for i in range(cols) for j in range(rows)}

    def north_west(region):
        x, y = centers[region["id"]]
        return -y, x  # stable sort retains input order for coincident centers

    for i, region in enumerate(sorted(regions, key=north_west)):
        cx, cy = project(centers[region["id"]])
        tx, ty = (cx - c.left) / pitch - .5, (cy - c.top) / pitch - .5
        # Tie-break numerically indistinguishable cell distances in local
        # grid units. Grid rounding never affects the source ordering.
        x, y = min(free, key=lambda cell: (round(math.dist((tx, ty), cell), 12), cell))
        free.remove((x, y))
        color = c.colors[i % 6]
        ink = c.contrast(color)
        if contrast_ratio(ink, color) < 4.5:
            ink = label_ink(color)
        # Validate the coloured square, not just the containing plot. A
        # neighbouring tile may be drawn over a protruding label later.
        side = pitch - 3
        pad = 2.
        leading = 1.3 * c.size + pad
        for lines in _map_label_lines(c, region["label"], regions):
            hw = max(map(c.text_width, lines)) / 2 + .25 * c.size + pad
            hh = .65 * c.size + pad + (len(lines) - 1) * leading / 2
            if 2 * max(hw, hh) <= side:
                break
        else:
            raise TemplateInputError(f"equalised cartogram region {region['id']!r}: label cannot fit in its tile")
        px, py = c.left + x * pitch, c.top + y * pitch
        c.rect(px, py, side, side, color)
        # Keep the normal grid anchor whenever the entire label fits.
        if (len(lines) == 1 and hw <= side - pitch / 2
                and c.size + pad <= pitch / 2 and .3 * c.size + pad <= side - pitch / 2):
            c.text(lines[0], c.left + (x + .5) * pitch, c.top + (y + .5) * pitch, "middle", ink)
        else:
            for j, line in enumerate(lines):
                baseline = py + side / 2 + .35 * c.size + (j - (len(lines) - 1) / 2) * leading
                c.text(line, px + side / 2, baseline, "middle", ink)


def _paint_point_regions(c, key, rows, polygons, anchors, dots):
    """Keep data positions fixed. Label each region in its own unobstructed area."""
    from presentation_palette import contrast_ratio, label_ink

    density = key == "dot-density"
    stroke, radius = (1 if density else 2), 3
    if any(not (c.left - .01 <= x <= c.right + .01 and c.top - .01 <= y <= c.bottom + .01)
           for x, y in dots):
        raise TemplateInputError(f"{key}: point outside the finite projected viewport")
    gap = max(3., .2 * c.size)
    inset = stroke / 2 + gap
    leading = 1.3 * c.size + gap
    edges = "#A6A6A6" if density else "#FFFFFF"
    labels, inks = [], []
    domains = _region_domains(c, polygons)
    for i, row in enumerate(rows):
        rid = row["id"] if density else i
        bounds, local = domains[rid]
        left, top, right, bottom = bounds
        obstacles = [(x, y, radius) for x, y in dots
                     if left - radius < x < right + radius and top - radius < y < bottom + radius]
        fill = "#EEF4FA" if density else c.colors[rid % 6]
        ink = c.text_color if density else c.contrast(fill)
        if contrast_ratio(ink, fill) < 4.5:
            ink = label_ink(fill)
        inks.append(ink)
        cx, cy = anchors[rid]
        cy -= (.75 if density else .65) * c.size
        authored = tuple(row["label"].splitlines())
        candidates = (authored,) if len(authored) > 1 else _map_label_lines(c, row["label"], rows)
        for lines in candidates:
            # Native text extends farther to the right of the SVG anchor.
            # Solve for the measured box center, then restore that anchor.
            before, after = (max(side) for side in zip(*(_label_span(c, line) for line in lines)))
            shift = (after - before) / 2
            hw = (before + after) / 2 + inset
            hh = .65 * c.size + inset + (len(lines) - 1) * leading / 2
            center = _flow_label_center((cx + shift, cy), bounds, hw, hh, rid, local, (), obstacles)
            if center is not None:
                labels.append((lines, center[0] - shift, center[1], ink))
                break
        else:
            raise TemplateInputError(f"{key} region {rid!r}: label cannot fit clear of points and boundaries")
        c.path(polygons[rid], edges, True, fill, stroke)
    # A later neighboring cell must not overpaint a marker near its edge.
    dot_ink = c.colors[1]
    if density and contrast_ratio(dot_ink, "#EEF4FA") < 3:
        dot_ink = label_ink("#EEF4FA")
    for i, (x, y) in enumerate(dots):
        c.circle(x, y, radius, dot_ink if density else inks[i])
    for lines, x, y, ink in labels:
        for j, line in enumerate(lines):
            if line.strip():
                c.text(line, x, y + .35 * c.size + (j - (len(lines) - 1) / 2) * leading, "middle", ink)


def _reserve_point_region_header(c):
    # The scenario tag is emitted before the region fills. A shape behind
    # the label solver could otherwise overpaint the lower half of the tag.
    if c.scenario:
        c.top = max(c.top, c.y + 2 * c.size)
        c.height = c.bottom - c.top


def _geography(c,key,data):
    if key == "equalised-cartogram":
        _paint_equalised_cartogram(c, data["regions"], data["coordinates"])
        return
    if key == "dot-density":
        _reserve_point_region_header(c)
    regions=data["regions"]; points=[p for r in regions for p in r["boundary"]]+data.get("points",[])
    project=_projector(c,points,data["coordinates"])
    polygons={r["id"]:[project(p) for p in r["boundary"]] for r in regions}
    region_map = key in {"choropleth", "scaled-cartogram", "map-proportional-symbol"}
    if region_map or key in {"flow-map", "dot-density"}:
        if min(c.width, c.height) <= 0:
            raise TemplateInputError("insufficient space for projected map regions")
        for rid, points in polygons.items():
            area = abs(_polygon_area(points))
            if not math.isfinite(area) or area < 1e-8:
                raise TemplateInputError(f"map region {rid!r} too small at projected resolution")
    centers={i:_centroid(p) for i,p in polygons.items()}
    if key == "flow-map":
        _paint_flow_map(c, regions, polygons, centers, data["links"])
        return
    if key == "dot-density":
        _paint_point_regions(c, key, regions, polygons, centers, [project(p) for p in data["points"]])
        return
    values=[r["value"] for r in regions];lo,hi=_extent(values,False) if values else (0,1)
    if key=="scaled-cartogram":
        if any(not v for v in values):
            raise TemplateInputError("scaled cartogram cannot place a label inside a zero-area region")
        # Noncontiguous cartogram: polygon area, not radius, encodes the value.
        # A common scale prevents touching/overlapping polygons after centroid scaling.
        largest = max(values)
        shares = {r["id"]: r["value"] / largest for r in regions}
        if not all(shares.values()):
            raise TemplateInputError("scaled cartogram positive area below numeric resolution")
        max_scale=min(abs(_polygon_area(p))/shares[i] for i,p in polygons.items())*.72
        for r in regions:
            p=polygons[r["id"]];cx,cy=centers[r["id"]];factor=math.sqrt(shares[r["id"]]*max_scale/abs(_polygon_area(p)))
            polygons[r["id"]]=[(cx+(x-cx)*factor,cy+(y-cy)*factor) for x,y in p]
        for _ in range(60):
            boxes=[(min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)) for p in polygons.values()]
            overlaps=any(min(a[2],b[2])-max(a[0],b[0])>1e-6 and min(a[3],b[3])-max(a[1],b[1])>1e-6 for i,a in enumerate(boxes) for b in boxes[i+1:])
            if not overlaps:break
            polygons={i:[(centers[i][0]+(x-centers[i][0])*.85,centers[i][1]+(y-centers[i][1])*.85) for x,y in p] for i,p in polygons.items()}
        else:raise TemplateInputError("cartogram region centroids coincide; cannot place nonoverlapping scaled polygons")
    _paint_region_map(c, key, regions, polygons, centers, lo, hi)
    if key=="choropleth":
        # Keep both range ends and share exact numeric values with the colour function.
        values = _bounded_scale(lo, hi, integer=_values_are_integers(values))
        for count in range(min(5, len(values)), 1, -1):
            samples = [values[round(i * (len(values) - 1) / (count - 1))] for i in range(count)]
            if all(c.text_width(_format_axis_tick(v)) + c.size * 1.3 <= c.width / count for v in samples):
                break
        else:
            raise TemplateInputError("choropleth colour labels exceed available capacity")
        for i, value in enumerate(samples):
            x = c.left + i * c.width / count
            c.rect(x, c.y + c.h - c.size, c.size * .7, c.size * .7, c.ramp(value, lo, hi))
            c.text(_format_axis_tick(value), x + c.size, c.y + c.h - .4 * c.size)


def _field(c,key,data):
    xs,ys,values,levels=data["x"],data["y"],data["values"],data["levels"]
    if key=="map-heatmap":
        bin_colors = [c.ramp(i, 0, len(levels)) for i in range(len(levels)+1)]
        if c.palette:
            low = min(min(v for row in values for v in row), levels[0])
            high = max(max(v for row in values for v in row), levels[-1])
            representatives = [(low+levels[0])/2]+[(a+b)/2 for a,b in zip(levels,levels[1:])]+[(levels[-1]+high)/2]
            bin_colors = [c.ramp(v, low, high) for v in representatives]
        # Every cell colour describes a threshold interval, including tails.
        # Use the same bin-index colour scale in the legend as in the plot.
        labels=[f"≤{levels[0]:g}"]+[f"({a:g}, {b:g}]" for a,b in zip(levels,levels[1:])]+[f">{levels[-1]:g}"]
        legend_items = list(zip(labels, bin_colors))
    else:
        legend_items = [(f"{value:g}", c.ramp(value,levels[0],levels[-1])) for value in levels]
    legend_plan = _plan_swatch_legend(c, legend_items, key)
    project=_projector(c,[(xs[0],ys[0]),(xs[-1],ys[-1])],data["coordinates"])
    if key=="map-heatmap":
        # Sample-centred cells; midpoint boundaries preserve irregular spatial spacing.
        xb=[xs[0]]+[(a+b)/2 for a,b in zip(xs,xs[1:])]+[xs[-1]]
        yb=[ys[0]]+[(a+b)/2 for a,b in zip(ys,ys[1:])]+[ys[-1]]
        for j,row in enumerate(values):
            for i,value in enumerate(row):
                a=project((xb[i],yb[j+1]));b=project((xb[i+1],yb[j]));bin_index=sum(value>v for v in levels)
                c.rect(a[0],a[1],b[0]-a[0],b[1]-a[1],bin_colors[bin_index])
    else:
        # Marching squares with the centre-value decider for ambiguous saddles.
        for level in levels:
            color=c.ramp(level,levels[0],levels[-1])
            for j in range(len(ys)-1):
                for i in range(len(xs)-1):
                    ps=[(xs[i],ys[j]),(xs[i+1],ys[j]),(xs[i+1],ys[j+1]),(xs[i],ys[j+1])];vs=[values[j][i],values[j][i+1],values[j+1][i+1],values[j+1][i]];hits=[]
                    for k in range(4):
                        q=(k+1)%4
                        if (vs[k]>level)!=(vs[q]>level):
                            t=(level-vs[k])/(vs[q]-vs[k]);hits.append((k,project((ps[k][0]+t*(ps[q][0]-ps[k][0]),ps[k][1]+t*(ps[q][1]-ps[k][1])))))
                    if len(hits)==2:c.line(*hits[0][1],*hits[1][1],color,2)
                    elif len(hits)==4:
                        use_offset=(sum(vs)/4>level)==(vs[0]>level);ordered=hits[1:]+hits[:1] if use_offset else hits
                        for a,b in (ordered[:2],ordered[2:]):c.line(*a[1],*b[1],color,2)
    _draw_swatch_legend(c, legend_plan)


def _plan_swatch_legend(c, items, owner):
    """Plan swatch legend rows and reserve plot height before projection.

    Accounts for swatch width, positive swatch-to-label clearance, measured font
    width, and native PowerPoint right-side text-box bearing. Preserves equal
    single-row slots on wide charts, packs or wraps into aligned rows when the
    slot is narrower but tall enough, and raises a locatable TemplateInputError
    when available width or remaining plot height is insufficient.
    """
    if not items:
        return None
    n = len(items)
    swatch = c.size * .7
    pad = c.size * .3
    bearing = max(c.size * .25, 2.0 * 96.0 / 72.0)
    min_gap = c.size * .35
    preferred_gap = c.size * .8
    row_step = c.size * 1.55
    min_plot_height = max(c.size * 4.0, 48.0)

    eff_widths = [swatch + pad + c.text_width(label) + bearing for label, _ in items]
    max_entry = max(eff_widths)
    if c.width <= 0 or max_entry > c.width + 1e-9:
        raise TemplateInputError(
            f"{owner} legend entry needs {max_entry:.1f}px width but only {max(0.0, c.width):.1f}px is "
            f"available for {n} entries; enlarge the chart, use fewer threshold levels or shorter labels")

    def place_rows():
        # Tier 1: equal-width single row (identical to legacy wide layout)
        slot = c.width / n
        if all(w + min_gap <= slot + 1e-9 for w in eff_widths):
            return [[(c.left + i * slot, items[i]) for i in range(n)]]
        # Tier 2: packed single row by measured width
        need_one = sum(eff_widths) + min_gap * (n - 1)
        if need_one <= c.width + 1e-9:
            gap = preferred_gap if n == 1 else min(preferred_gap, (c.width - sum(eff_widths)) / (n - 1))
            row, x = [], c.left
            for idx, w in enumerate(eff_widths):
                row.append((x, items[idx]))
                x += w + gap
            return [row]
        # Tier 3: minimal-row wrapped layout (aligned columns preferred, else greedy rows)
        for num_rows in range(2, n + 1):
            cols = math.ceil(n / num_rows)
            chunks = [list(range(r * cols, min(n, (r + 1) * cols))) for r in range(num_rows)]
            chunks = [ch for ch in chunks if ch]
            col_slot = c.width / cols
            if all(eff_widths[idx] + min_gap <= col_slot + 1e-9 for idx in range(n)):
                return [[(c.left + ci * col_slot, items[idx]) for ci, idx in enumerate(ch)] for ch in chunks]
            col_widths = [max(eff_widths[ch[ci]] for ch in chunks if ci < len(ch)) for ci in range(cols)]
            if sum(col_widths) + min_gap * max(0, cols - 1) <= c.width + 1e-9:
                gap = preferred_gap if cols == 1 else min(preferred_gap, (c.width - sum(col_widths)) / (cols - 1))
                col_starts, x = [], c.left
                for cw in col_widths:
                    col_starts.append(x)
                    x += cw + gap
                return [[(col_starts[ci], items[idx]) for ci, idx in enumerate(ch)] for ch in chunks]
            # Greedy sequential wrap if unequal entry lengths pack into <= num_rows rows
            greedy, cur, cur_w = [], [], 0.0
            for idx, w in enumerate(eff_widths):
                added = w if not cur else min_gap + w
                if cur and cur_w + added > c.width + 1e-9:
                    greedy.append(cur)
                    cur, cur_w = [idx], w
                else:
                    cur.append(idx)
                    cur_w += added
            if cur:
                greedy.append(cur)
            if len(greedy) <= num_rows:
                placed = []
                for ch in greedy:
                    spare = c.width - sum(eff_widths[idx] for idx in ch)
                    gap = preferred_gap if len(ch) == 1 else min(preferred_gap, spare / (len(ch) - 1))
                    row, x = [], c.left
                    for idx in ch:
                        row.append((x, items[idx]))
                        x += eff_widths[idx] + gap
                    placed.append(row)
                return placed
        return [[(c.left, item)] for item in items]

    rows = place_rows()
    extra_h = (len(rows) - 1) * row_step
    new_bottom = c.bottom - extra_h
    new_height = new_bottom - c.top
    if new_height < min_plot_height - 1e-9:
        need_h = min_plot_height + extra_h
        raise TemplateInputError(
            f"{owner} legend needs {len(rows)} rows ({extra_h:.1f}px extra height) across {c.width:.1f}px width "
            f"for {n} entries, leaving {new_height:.1f}px plot height below {min_plot_height:.1f}px minimum "
            f"(available plot height {c.height:.1f}px, need {need_h:.1f}px); enlarge the chart or use fewer levels")
    if extra_h > 0:
        c.bottom = new_bottom
        c.height = new_height
    return {"rows": rows, "swatch": swatch, "pad": pad, "row_step": row_step}


def _draw_swatch_legend(c, plan):
    if not plan:
        return
    rows = plan["rows"]
    swatch, pad, row_step = plan["swatch"], plan["pad"], plan["row_step"]
    num_rows = len(rows)
    base_swatch_y = c.y + c.h - c.size
    base_text_y = c.y + c.h - .4 * c.size
    for r, row in enumerate(rows):
        dy = (num_rows - 1 - r) * row_step
        sy = base_swatch_y - dy
        ty = base_text_y - dy
        for x, (label, colour) in row:
            c.rect(x, sy, swatch, swatch, colour)
            c.text(label, x + swatch + pad, ty)


def _clip_halfplane(poly, site, other):
    """Clip at the perpendicular bisector without subtracting squared coordinates."""
    sx, sy = site
    ox, oy = other
    dx, dy = ox - sx, oy - sy
    norm = math.hypot(dx, dy)
    if not norm or not math.isfinite(norm):
        raise TemplateInputError("voronoi sites cannot be distinguished at projected resolution")
    a, b = dx / norm, dy / norm
    # A single signed-distance predicate for both inclusion and crossings
    # prevents an absolute tolerance from accepting both sides at small scales.
    distances = [a * ((x - sx) - dx / 2) + b * ((y - sy) - dy / 2) for x, y in poly]
    result = []
    for i, p in enumerate(poly):
        j = (i + 1) % len(poly)
        q = poly[j]
        pv, qv = distances[i], distances[j]
        if pv <= 0:
            result.append(p)
        if (pv < 0 < qv) or (qv < 0 < pv):
            t = pv / (pv - qv)
            result.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return result


def _voronoi_cells(data):
    x1,y1,x2,y2=data["bounds"];cells=[]
    for site in data["sites"]:
        poly=[(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
        for other in data["sites"]:
            if other is site:continue
            poly = _clip_halfplane(poly, site["point"], other["point"])
        cells.append(poly)
    return cells


def _voronoi(c, data):
    _reserve_point_region_header(c)
    x1, y1, x2, y2 = data["bounds"]
    # Work in a translated frame. Rounding a new fractional intersection
    # back to a large source offset can move it by several screen pixels.
    width, height = x2 - x1, y2 - y1
    project = _projector(c, [(0, 0), (width, height)])
    sites = [{"point": (x - x1, y - y1)} for x, y in (site["point"] for site in data["sites"])]
    cells = _voronoi_cells({"bounds": (0, 0, width, height), "sites": sites})
    polygons = {i: [project(p) for p in poly] for i, poly in enumerate(cells)}
    for i, points in polygons.items():
        area = abs(_polygon_area(points))
        if min(c.width, c.height) <= 0 or not math.isfinite(area) or area < 1e-8:
            raise TemplateInputError(f"voronoi region {i}: cell too small at projected resolution")
    dots = [project(site["point"]) for site in sites]
    _paint_point_regions(c, "voronoi", data["sites"], polygons, dots, dots)


def _sets(c, data):
    sets = data["sets"]
    n, size = len(sets), c.size
    membership = {}
    for i, row in enumerate(sets):
        for member in row["members"]:
            membership[member] = membership.get(member, 0) | (1 << i)
    counts = [0] * (1 << n)
    for mask in membership.values():
        counts[mask] += 1

    # Reserve disjoint rows for the two upper names, the optional lower name
    # and the complete note. This chart has no numeric axes of its own.
    leading, pad = 1.6 * size, size / 4
    note = [""]
    for word in "Schematic area; labels show exact set counts".split():
        trial = (note[-1] + " " + word).strip()
        if c.text_width(trial) > c.w - 2 * pad:
            note.append(word)
        else:
            note[-1] = trial
    top = c.top if c.title or c.options.get("y_label") else c.y + pad
    if c.scenario:
        top = max(top, c.y + 2 * size)
    bottom = c.bottom if c.options.get("x_label") else c.y + c.h - pad
    note_top = bottom - leading * len(note)
    names = [row["label"].splitlines() for row in sets]
    upper = top + leading * max(len(name) for name in names[:2])
    lower = note_top - (leading * len(names[2]) if n == 3 else 0)
    triangle = math.sqrt(3) / 2 if n == 3 else 0.
    r = min((c.w - 2 * pad) / 3, (lower - upper) / (2 + triangle))
    if r <= 0:
        raise TemplateInputError("venn labels and note leave no room for the circles")
    cx, cy = c.x + c.w / 2, (upper + lower) / 2 - triangle * r / 6
    offsets = [(-.5, -triangle / 3), (.5, -triangle / 3), (0., 2 * triangle / 3)][:n]
    centers = [(cx + r * dx, cy + r * dy) for dx, dy in offsets]
    # The circle projection is fixed. Use the spare leading in the lower
    # rows to clear the full outer stroke and the subsequent caption.
    stroke = 2
    clearance = .2 * size
    below = max(y for _, y in centers) + r + stroke / 2 + clearance
    if n == 3:
        lower = max(lower, below)
        below = lower + (len(names[2]) - 1) * leading + 1.3 * size + clearance
    note_top = max(note_top, below)
    if note_top + (len(note) - 1) * leading + 1.3 * size > bottom:
        raise TemplateInputError("venn names and caption cannot clear the circle outlines")
    for i, (lines, (x, y)) in enumerate(zip(names, centers, strict=True)):
        c.add("circle", {"cx": x, "cy": y, "r": r, "fill": c.colors[i],
                         "fill-opacity": .18, "stroke": c.colors[i], "stroke-width": stroke})
        hw = max(map(c.text_width, lines)) / 2
        if i < 2:
            x = cx + (-1 if i == 0 else 1) * max(r / 2, hw + pad)
        for j, line in enumerate(lines):
            if line.strip():
                c.text(line, x, (top if i < 2 else lower) + size + j * leading, "middle")

    # For the three-set lens opposite vertex v, balance clearance to the
    # excluded disk and the two included disks along -k*v. The unit side is
    # one radius, so k+1 + sqrt(k^2-k+1) = 2*sqrt(3).
    d = 2 * math.sqrt(3) - 1
    k = (d * d - 1) / (2 * d - 1)
    for mask in range(1, 1 << n):
        indices = [i for i in range(n) if mask & (1 << i)]
        scale = 0 if len(indices) == n else (2 if len(indices) == 1 else k)
        x = cx + scale * r * sum(offsets[i][0] for i in indices)
        y = cy + scale * r * sum(offsets[i][1] for i in indices)
        label = str(counts[mask])
        # Include the native 2pt right-side bearing in the checked box,
        # without moving its SVG anchor or changing any circle or count.
        bearing = 2 * 96 / 72
        hw, hh = (c.text_width(label) + bearing) / 2, .65 * size
        # Verify the entire label against each actual circle, including
        # exclusions (checking just the four corners misses edge crossings).
        for i, (sx, sy) in enumerate(centers):
            dx, dy = abs(x + bearing / 2 - sx), abs(y - sy)
            clearance = (r - math.hypot(dx + hw, dy + hh) if i in indices else
                         math.hypot(max(0, dx - hw), max(0, dy - hh)) - r)
            if clearance < 2:
                raise TemplateInputError(f"venn region {mask}: count label exceeds available intersection")
        c.text(label, x, y + .35 * size, "middle")
    for i, line in enumerate(note):
        c.text(line, cx, note_top + i * leading + size, "middle")
