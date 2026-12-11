"""Registered, data-driven chart assets. Geometry is calculated inside the engine.

The FT vocabulary is a discovery taxonomy, not a renderer. Every executable
entry below selects an actual algorithm and validated data contract. Examples
are explicitly synthetic. Geographic or statistical algorithms not implemented
remain discoverable but cannot be instantiated.
"""
from __future__ import annotations

import copy
import json
import math
import statistics
from dataclasses import dataclass
from decimal import Context, Decimal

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
COMMON_DATA = {"unit", "period", "scope"}
OPTIONS = {
    "title", "note", "bins", "symbol_unit", "bandwidth",
    "show_values", "show_totals", "legend_position", "label_content",
    "number_format", "decimals", "highlight_categories", "highlight_tone",
    "show_gridlines", "x_label", "y_label", "center_label",
    "scenario", "favorable_direction", "chart_style",
}
USE = {
    "deviation": "比较相对零点或明确参考值的正负偏差。", "correlation": "观察变量共同变化，不能据此声称因果。",
    "ranking": "比较有序位置，保留同口径和并列关系。", "distribution": "观察真实样本的分布、范围及异常值。",
    "change-over-time": "显示有顺序的时间变化，保持期间与频率一致。", "magnitude": "在共同尺度下比较数量大小。",
    "part-to-whole": "展示同一整体内互斥且完整的组成。", "spatial": "使用真实地理边界、坐标和明确连接键。",
    "flow": "表达有定义的连接或守恒的数量流。",
}


def _id(identifier):
    if not isinstance(identifier, str):
        raise TemplateInputError("chart asset ID must be text")
    return identifier.removeprefix("chart.")


def _family(identifier):
    for name, values in (("category", CATEGORY), ("xy", XY), ("samples", SAMPLES), ("ranges", RANGES),
                         ("matrix", MATRIX), ("timeline", TIMELINE), ("hierarchy", HIERARCHY), ("graph", GRAPH),
                         ("geography", GEOGRAPHY), ("field", FIELD), ("sets", SETS), ("voronoi", VORONOI)):
        if identifier in values:
            return name
    return "unavailable"


def _num(value, where):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise TemplateInputError(f"{where}: finite numeric value required")
    return float(value)


def _list(value, where, lower=1, upper=200):
    if not isinstance(value, list) or not lower <= len(value) <= upper:
        raise TemplateInputError(f"{where}: list size must be {lower}..{upper}")
    return value


def _label(value, where):
    if not isinstance(value, str) or not value.strip() or len(value) > 60:
        raise TemplateInputError(f"{where}: nonempty text of at most 60 characters required")
    return value


def _object(value, allowed, where, required=()):
    if not isinstance(value, dict) or set(value) - allowed or set(required) - set(value):
        raise TemplateInputError(f"{where}: expected fields {sorted(allowed)}; required {sorted(required)}")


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
    for index, step in enumerate(steps):
        where = f"waterfall steps[{index}]"
        kind = step.get("kind") if isinstance(step, dict) else None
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
                raise TemplateInputError(f"{where}: {kind} is computed from prior steps and cannot have a value")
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
    _object(data, required | COMMON_DATA | extras, "chart data", required)
    _object(options, _option_fields(identifier), "chart options")
    for key in COMMON_DATA & data.keys():
        _label(data[key], key)
    for key in ("title", "note", "x_label", "y_label", "center_label"):
        if key in options:
            _label(options[key], key)
    if bridge:
        _bridge_columns(data)
        return copy.deepcopy(data), copy.deepcopy(options)
    for key in ("bins", "symbol_unit", "bandwidth"):
        if key in options and _num(options[key], key) <= 0:
            raise TemplateInputError(f"{key} must be positive")
    if "bins" in options and (type(options["bins"]) is not int or options["bins"] > 30):
        raise TemplateInputError("bins must be an integer from 1 to 30")
    for bkey in ("show_values", "show_totals", "show_gridlines", "show_percentages", "show_link_values", "sort_nodes"):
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
            values = _list(row[value_key], value_key, upper=200)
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
            validate_and_compute_reference_lines(identifier, family, data)
    return copy.deepcopy(data), copy.deepcopy(options)


def _option_fields(identifier):
    if identifier == "waterfall":
        return {"title", "note", "chart_style"}
    fields = {
        "title", "note", "legend_position", "show_values", "show_totals",
        "label_content", "number_format", "decimals", "highlight_categories",
        "highlight_tone", "show_gridlines", "x_label", "y_label", "center_label",
        "scenario", "favorable_direction", "chart_style",
    }
    if identifier in {"histogram", "frequency-polygons"}: fields.add("bins")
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
            if abs(_polygon_area(boundary)) < 1e-12:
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
        fields={k:number for k in ({"low","high","open","close"} if identifier=="candlestick" else {"low","high","value"})}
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
        "network":"Deterministic circular node layout; line width encodes link weight. No automatic community discovery or force-directed optimization.",
        "sankey":"Acyclic flow network with multi-pass barycenter crossing minimization, port-sorted translucent cubic Bezier ribbons, semantic/source coloring, stage column headers, collision-free labels, strict flow conservation by default, and optional opt-in residual sink/source nodes (balance_mode='auto_residual').",
        "treemap":"Recursive slice-and-dice rectangles. Not a squarified treemap; very small leaves may have no internal label.",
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
            tc_caps.extend(["reference_lines", "formulas"])
        if fam == "xy" or identifier in {"line", "column"}:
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
        raise TemplateInputError(f"unknown chart asset {identifier!r}")
    limits = ["PPT output is editable shapes; change the data and rebuild to recalculate. It is not an Excel-linked native chart.",
              "Grid blocks require an explicit aspect_ratio, not intrinsic chart sizing. The example ratio is a starting constraint; capacity still depends on chart, labels and data. Rebuild and inspect the actual output after changes.",
              "Examples are synthetic. This contract does not establish business comparability or causality."]
    if not record["executable"]:
        limits = ["No executable algorithm for this named chart. Selection is rejected until its specialized data and geometry contract is implemented."]
    limits.extend(_limits(key))
    option_schemas = {
        "title": {"type": "string", "minLength": 1, "maxLength": 60},
        "note": {"type": "string", "minLength": 1, "maxLength": 60},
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
    # The standalone story owns its page title; embedded charts own options.title.
    element.get("options", {}).pop("title", None)
    note = "Synthetic data / algorithm preview" if synthetic else " / ".join(str(data[k]) for k in ("unit", "period", "scope") if k in data)
    if (options or {}).get("note"): note += " / " + options["note"]
    return {"schema_version": "0.1", "project_id": "chart-story-" + _id(identifier), "revision": 1,
            "brief": {"audience": "组件库使用者", "design_profile": profile_identity(), "synthetic": synthetic},
            "sources": [], "facts": {}, "pages": [{"id": "story", "kind": "layout", "layout_version": "0.1", "title": title,
                "layout": {"id": "page", "type": "column", "padding": [48, 32, 48, 30], "gap": 16, "children": [
                    {"id": "title", "type": "leaf", "element": {"type": "text", "role": "title", "text": title, "style": {"align": "center", "color": "#000000"}}},
                    {"id": "chart", "type": "leaf", "height": 510, "element": element},
                    {"id": "context", "type": "leaf", "element": {"type": "text", "role": "caption", "text": note or "Data supplied by caller"}}]}}]}


class _Canvas:
    def __init__(self, renderer, item):
        from presentation_svg import frame, svg_node
        from presentation_typography import resolve_text_style
        self.node = svg_node("g", {"id": item["id"]})
        self.add = lambda tag, attrs: svg_node(tag, attrs, self.node)
        self.x, self.y, self.w, self.h = frame(item["frame"], item["id"], renderer.canvas)
        self.node.set("data-pptx-bounds", f"{self.x:g} {self.y:g} {self.w:g} {self.h:g}")
        role = item.get("role", "dataCaption")
        if role == "dataCaption" and "dataCaption" not in renderer.tokens.get("font", {}).get("textStyles", {}):
            role = "caption"
        self.style = resolve_text_style(renderer.tokens, role)
        from presentation_palette import palette_style
        self.policy = palette_style(renderer.tokens, "chart")
        self.style["font_size"] = max(self.style["font_size"], self.policy["minimum_font_px"])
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
            return self.negative if self.highlight_tone == "risk" else (self.colors[1] if len(self.colors) > 1 else self.colors[0])
        return "#C8D0D8"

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

    def text(self, text, x, y, anchor="start", color=None):
        from text_measure import measure_text
        width = measure_text(str(text), size=self.size, family=self.style["font_family"], weight=str(self.style["weight"]))
        left = x-width/2 if anchor=="middle" else (x-width if anchor=="end" else x)
        if left < self.x-.1 or left+width > self.x+self.w+.1 or y-self.size < self.y-.1 or y+self.size*.3 > self.y+self.h+.1:
            raise TemplateInputError(f"chart label {str(text)!r} exceeds its allocated container; shorten labels or enlarge the container")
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

    def legend(self, labels):
        if len(labels) <= 1 or self.legend_position == "none":
            return
        if self.legend_position == "direct" and self._direct_anchors:
            # think-cell inline direct series labels at right edge, collision-resolved vertically
            placed = []
            min_sep = self.size * 1.15
            for idx, (lbl, ax, ay, col) in enumerate(sorted(self._direct_anchors, key=lambda t: t[2])):
                y_pos = max(self.top + self.size * .7, min(self.bottom, ay + self.size * .35))
                for prev_y in placed:
                    if y_pos - prev_y < min_sep:
                        y_pos = prev_y + min_sep
                if y_pos > self.y + self.h - self.size * .4:
                    y_pos = self.y + self.h - self.size * .4
                placed.append(y_pos)
                self.line(ax + 4, ay, self.right + 8, y_pos - self.size * .3, col, 1.2)
                node = self.add("text", {"x": self.right + 12, "y": y_pos, "text-anchor": "start",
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
            node = self.add("text", {"x": self.left, "y": max(self.y + self.size, self.top - self.size * .45),
                                     "text-anchor": "start", "font-size": max(12, self.size - 1),
                                     "font-family": self.style["font_family"], "font-weight": "700", "fill": "#505050"})
            node.text = str(self.options["y_label"])
        if self.options.get("x_label"):
            node = self.add("text", {"x": self.left + self.width / 2, "y": min(self.y + self.h - self.size * .3, self.bottom + self.size * 2.4),
                                     "text-anchor": "middle", "font-size": max(12, self.size - 1),
                                     "font-family": self.style["font_family"], "font-weight": "700", "fill": "#505050"})
            node.text = str(self.options["x_label"])

    def axes(self, lo, hi, horizontal=False, descending=False, integer=False, tick_format=".3g"):
        self.line(self.left, self.bottom, self.right, self.bottom)
        self.line(self.left, self.top, self.left, self.bottom)
        use_int = bool(integer) or (
            self._data_is_integer
            and abs(lo - round(lo)) < 1e-9
            and abs(hi - round(hi)) < 1e-9
            and (hi - lo) >= 2
        )
        ticks = compute_nice_axis_ticks(lo, hi, integer=use_int)
        for value in ticks:
            fraction = (value - lo) / (hi - lo) if hi != lo else 0.0
            label_txt = _format_axis_tick(value, tick_format)
            if horizontal:
                x = self.left + self.width * fraction
                if self.gridlines:
                    self.line(x, self.top, x, self.bottom, self.policy["grid_color"])
                self.text(label_txt, x, self.bottom + self.size * 1.3, "middle")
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
    return bool(nums) and all(abs(v - round(v)) < 1e-9 for v in nums)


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
    return bool(nums) and all(abs(v - round(v)) < 1e-9 for v in nums)


def _format_axis_tick(v: float, tick_format: str = ".3g") -> str:
    if abs(v) < 1e-12:
        v = 0.0
    if abs(v - round(v)) < 1e-9 and tick_format in {".3g", "g"}:
        return str(int(round(v)))
    if tick_format == ".3g" and 1000 <= abs(v) < 1e7:
        return f"{v:.0f}" if abs(v - round(v)) < 1e-6 else f"{v:.1f}"
    return format(v, tick_format)


def compute_nice_axis_ticks(lo: float, hi: float, *, integer: bool = False, target_intervals: int = 4) -> list[float]:
    """Compute human-friendly uniform axis ticks within [lo, hi], enforcing integer ticks on integer domains."""
    lo_f, hi_f = float(lo), float(hi)
    span = hi_f - lo_f
    if not math.isfinite(span) or span <= 0:
        return [lo_f]

    exp = math.floor(math.log10(span))
    candidates: set[float] = set()
    for p in range(exp - 2, exp + 2):
        base = 10.0 ** p
        for m in (1.0, 2.0, 2.5, 5.0):
            step = m * base
            if integer:
                if step >= 1.0 and abs(step - round(step)) < 1e-9:
                    candidates.add(float(int(round(step))))
            else:
                candidates.add(step)

    if integer:
        # Also include exact integer divisors of span yielding 3..5 intervals when endpoints align
        span_i = int(round(span))
        if abs(span - span_i) < 1e-9 and span_i >= 2:
            for k in (3, 4, 5):
                if span_i % k == 0:
                    candidates.add(float(span_i // k))
        candidates.add(float(max(1, math.ceil(span / max(1, target_intervals)))))

    best_ticks: list[float] | None = None
    best_score = float("inf")
    eps = span * 1e-9 + 1e-12
    for step in sorted(candidates):
        if step <= 0:
            continue
        start_idx = math.ceil((lo_f - eps) / step)
        end_idx = math.floor((hi_f + eps) / step)
        n_ticks = end_idx - start_idx + 1
        if n_ticks < 2 or n_ticks > 8:
            continue
        ticks = [round(idx * step, 10) for idx in range(start_idx, end_idx + 1)]
        if integer:
            ticks = [float(int(round(t))) for t in ticks]
        # Score: prefer 3..6 ticks near target_intervals+1, strong bonus for hitting exact lo & hi
        n_int = n_ticks - 1
        hits_lo = abs(ticks[0] - lo_f) <= eps
        hits_hi = abs(ticks[-1] - hi_f) <= eps
        coverage = (ticks[-1] - ticks[0]) / span
        # Standard {1,2,5}*10^k gets slight preference over 2.5 or arbitrary divisors
        norm = step / (10.0 ** math.floor(math.log10(step)))
        is_125 = any(abs(norm - d) < 1e-6 for d in (1.0, 2.0, 5.0))
        is_25 = abs(norm - 2.5) < 1e-6
        niceness_pen = 0.0 if is_125 else (0.15 if is_25 else 0.45)
        score = (
            abs(n_int - target_intervals) * 0.7
            + (0.0 if (hits_lo and hits_hi) else (0.6 if (hits_lo or hits_hi) else 1.4))
            + (1.0 - coverage) * 2.5
            + (2.0 if n_ticks > 6 else 0.0)
            + niceness_pen
        )
        if score < best_score:
            best_score = score
            best_ticks = ticks

    if best_ticks is not None:
        return best_ticks
    if integer:
        step_i = max(1, math.ceil(span / max(1, target_intervals)))
        return [float(v) for v in range(math.ceil(lo_f), math.floor(hi_f) + 1, step_i)]
    return [lo_f + span * (i / target_intervals) for i in range(target_intervals + 1)]


def _extent(values, zero=True):
    lo, hi = min(values), max(values)
    if zero:
        lo, hi = min(0, lo), max(0, hi)
    if lo == hi:
        hi = lo + max(1, abs(lo) * .1)
    return lo, hi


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
    for column in columns.values():
        lines, _, oversized = wrap_text(column.label, max_width=pitch * .92, **style)
        amount = _bridge_number(column.amount, signed=column.kind == "delta")
        if oversized or len(lines) > 2 or measure_text(amount, **style) > pitch * .92:
            raise TemplateInputError(f"waterfall label {column.label!r} exceeds its column; widen the chart or shorten the label")
        labels[column.id] = (lines, amount)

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
    low, high = _extent([float(column.level) for column in columns.values()])
    if not math.isfinite(high - low):
        raise TemplateInputError("waterfall axis exceeds the supported numeric range")
    c.axes(low, high, tick_format="g")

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


def _category(c, key, data, options):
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
        total = sum(values[0])
        if key in {"pie", "doughnut"}:
            radius = min(c.width * .34, c.height * .46)
            cx, cy = c.left + radius, c.top + c.height / 2
            angle = -math.pi / 2
            lcontent = options.get("label_content", "both")
            for i, value in enumerate(values[0]):
                end = angle + math.tau * value / total
                if value:
                    _sector(c, cx, cy, radius, radius * .62 if key == "doughnut" else 0, angle, end, palette[i % 6])
                angle = end
                c.rect(c.left + c.width * .58, c.top + i * c.size * 1.7, c.size * .6, c.size * .6, palette[i % 6])
                if lcontent == "percent":
                    lbl_txt = f"{cats[i]}  {value / total:.1%}"
                elif lcontent == "value":
                    lbl_txt = f"{cats[i]}  {c.fmt(value)}"
                else:
                    lbl_txt = f"{cats[i]}  {value:g} ({value / total:.1%})"
                c.text(lbl_txt, c.left + c.width * .58 + c.size, c.top + i * c.size * 1.7 + c.size * .7)
            if key == "doughnut" and (options.get("center_label") or options.get("show_totals")):
                clbl = options.get("center_label")
                if not clbl or clbl == "auto":
                    clbl = c.fmt(total, unit=data.get("unit", ""))
                node = c.add("text", {"x": cx, "y": cy + c.size * .35, "text-anchor": "middle",
                                      "font-size": c.size + 3, "font-family": c.style["font_family"],
                                      "font-weight": "700", "fill": c.colors[0]})
                node.text = str(clbl)
            if n * c.size * 1.7 > c.height:
                raise TemplateInputError("pie legend exceeds chart height")
            return
        unit = options.get("symbol_unit", 1)
        counts = [v / unit for v in values[0]]
        if any(abs(v - round(v)) > 1e-8 for v in counts) or not 1 <= sum(counts) <= 400:
            raise TemplateInputError("symbol charts need integer counts per symbol_unit, total 1..400; never silently round shares")
        sequence = [i for i, value in enumerate(counts) for _ in range(round(value))]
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
        c.legend(cats)
        return
    if key in {"proportional-symbol", "ordered-proportional-symbol"}:
        maximum = max(values[0]); step = c.width / n
        for i, value in enumerate(values[0]):
            radius = min(step * .4, c.height * .4) * math.sqrt(value / maximum)
            c.circle(c.left + step * (i + .5), c.top + c.height / 2, radius, palette[i % 6])
            c.text(cats[i], c.left + step * (i + .5), c.bottom + c.size, "middle")
            c.text(f"{value:g}", c.left + step * (i + .5), c.top + c.height / 2 - radius - c.size * .3, "middle")
        return
    if key in {"radar", "parallel-coordinates"}:
        maximum = max(max(v) for v in values) or 1
        if key == "radar":
            radius = min(c.width, c.height) * .4; cx = c.left + c.width / 2; cy = c.top + c.height / 2
            for i, label in enumerate(cats):
                angle = -math.pi / 2 + math.tau * i / n
                c.line(cx, cy, cx + radius * math.cos(angle), cy + radius * math.sin(angle))
                c.text(label, cx + (radius + c.size) * math.cos(angle), cy + (radius + c.size) * math.sin(angle), "middle")
            for j, row in enumerate(values):
                c.path([(cx + radius * row[i] / maximum * math.cos(-math.pi / 2 + math.tau * i / n), cy + radius * row[i] / maximum * math.sin(-math.pi / 2 + math.tau * i / n)) for i in range(n)], palette[j % 6], True)
        else:
            lo, hi = _extent([v for row in values for v in row], False)
            for i, label in enumerate(cats):
                x = c.left + c.width * i / max(1, n - 1); c.line(x, c.top, x, c.bottom); c.text(label, x, c.bottom + c.size, "middle")
            for j, row in enumerate(values):
                c.path([(c.left + c.width * i / max(1, n - 1), c.bottom - c.height * (v - lo) / (hi - lo)) for i, v in enumerate(row)], palette[j % 6])
        c.legend([s["name"] for s in series]); return
    if key == "bump":
        values = [[1 + sum(values[k][i] > values[j][i] for k in range(m)) for i in range(n)] for j in range(m)]
    if key == "spine":
        totals = [sum(row[i] for row in values) for i in range(n)]
        values = [[row[i] / totals[i] * 100 for i in range(n)] for row in values]
    if key == "population-pyramid":
        values[0] = [-v for v in values[0]]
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
    stacked = key in {"stacked-column-bar", "diverging-stacked-bar", "proportional-stacked-bar", "spine", "population-pyramid", "area", "streamgraph", "marimekko"}
    if key == "proportional-stacked-bar":
        totals = [sum(row[i] for row in values) for i in range(n)]
        values = [[row[i] / totals[i] * 100 for i in range(n)] for row in values]
    domain = [v for row in values for v in row]
    if stacked: domain += [sum(max(0, row[i]) for row in values) for i in range(n)] + [sum(min(0, row[i]) for row in values) for i in range(n)]
    lo, hi = _extent(domain)
    if key == "bump":lo,hi=_extent(domain,False)
    if key == "streamgraph":
        hi = max(sum(row[i] for row in values) for i in range(n)) / 2; lo = -hi
    horizontal = key in {"bar", "ordered-bar", "paired-bar", "diverging-bar", "diverging-stacked-bar", "population-pyramid", "spine", "proportional-stacked-bar"}
    lines = key in {"line", "slope", "bump", "area", "surplus-deficit-filled-line", "streamgraph", "frequency-polygons", "seismogram"}
    if key == "marimekko":
        from text_measure import measure_text
        widths = [sum(row[i] for row in values) for i in range(n)]; total = sum(widths)
        # Precompute exact column centers for think-cell annotations on Marimekko
        pos_tmp = c.left
        col_centers = []
        for width in widths:
            w = c.width * width / total
            col_centers.append(pos_tmp + w / 2)
            pos_tmp += w
        if data.get("annotations"):
            _draw_category_annotations(c, key, data, cats, values, x_positions=col_centers)
        show_tot = bool(options.get("show_totals") or options.get("show_values"))
        if show_tot:
            c.top += c.size * 1.6
            c.height = c.bottom - c.top
        pos = c.left
        m_style = dict(size=max(12, c.size - 1), family=c.style["font_family"], weight="700")
        lcontent = options.get("label_content", "both" if options.get("show_values") else "value")
        for i, width in enumerate(widths):
            w = c.width * width / total; y = c.bottom
            for j, row in enumerate(values):
                h = c.height * row[i] / width
                col_fill = palette[j % 6]
                c.rect(pos, y - h, max(1, w - 1.5), max(1, h - 1.0), col_fill)
                if options.get("show_values") and h >= c.size * 1.45:
                    pct = row[i] * 100.0 / width
                    seg_txt = f"{pct:.0f}%" if lcontent == "percent" else (f"{c.fmt(row[i])} ({pct:.0f}%)" if lcontent == "both" else c.fmt(row[i]))
                    if measure_text(seg_txt, **m_style) <= w - 8:
                        tn = c.add("text", {"x": pos + w / 2, "y": y - h / 2 + m_style["size"] * .35, "text-anchor": "middle",
                                            "font-size": m_style["size"], "font-family": c.style["font_family"],
                                            "font-weight": "700", "fill": c.contrast(col_fill)})
                        tn.text = seg_txt
                if i == n - 1 and c.legend_position == "direct":
                    c._direct_anchors.append((series[j]["name"], pos + w, y - h / 2, col_fill))
                y -= h
            if show_tot:
                pct_w = width * 100.0 / total
                top_lbl = f"{c.fmt(width)} ({pct_w:.0f}%)"
                if measure_text(top_lbl, **m_style) <= w + 12:
                    c.text(top_lbl, pos + w / 2, c.top - c.size * .35, "middle")
                else:
                    c.text(c.fmt(width), pos + w / 2, c.top - c.size * .35, "middle")
            c.text(cats[i], pos + w / 2, c.bottom + c.size * 1.25, "middle"); pos += w
        c.legend([s["name"] for s in series]); return
    if key in ANNOTATABLE_CATEGORY and data.get("annotations") and not horizontal:
        _draw_category_annotations(c, key, data, cats, values)
    show_totals = key in {"stacked-column-bar", "proportional-stacked-bar"} and bool(options.get("show_totals"))
    show_vals = bool(options.get("show_values"))
    if (show_totals or (show_vals and not horizontal)) and key not in {"area", "streamgraph", "seismogram"}:
        c.top += c.size * 1.4
        c.height = c.bottom - c.top
    if horizontal and (show_vals or show_totals):
        c.right -= c.size * 3.2
        c.width = c.right - c.left
    c.axes(lo, hi, horizontal, descending=key == "bump", integer=key == "bump")
    scale = lambda v: (c.left + (v - lo) / (hi - lo) * c.width) if horizontal else (c.top + (v - lo) / (hi - lo) * c.height if key == "bump" else c.bottom - (v - lo) / (hi - lo) * c.height)
    step = (c.height if horizontal else c.width) / n
    if n * c.size * 1.25 > (c.height if horizontal else c.width):
        raise TemplateInputError("category label count exceeds chart capacity")
    for i, label in enumerate(cats):
        if horizontal: c.text(label, c.left - c.size * .5, c.top + step * (i + .5) + c.size * .3, "end")
        else: c.text(label, c.left + step * (i + .5), c.bottom + c.size * 1.3, "middle")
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
                        c.text(c.fmt(row[idx_pt]), x, max(c.top + c.size, y - c.size * .45), "middle", palette[j % 6])
            if coords and c.legend_position == "direct":
                c._direct_anchors.append((series[j]["name"], coords[-1][0], coords[-1][1], palette[j % 6]))
            if stacked: accumulated = [accumulated[i] + row[i] for i in range(n)]
    else:
        from text_measure import measure_text
        seg_style = dict(size=max(12, c.size - 1), family=c.style["font_family"], weight="700")
        pos, neg = [0] * n, [0] * n
        cat_totals = [sum(max(0, row[i]) for row in values) for i in range(n)]
        for j, row in enumerate(values):
            for i, value in enumerate(row):
                base = (pos[i] if value >= 0 else neg[i]) if stacked else 0
                start, end = scale(base), scale(base + value)
                band = step * .7 / (1 if stacked else m); offset = step * .15 + (0 if stacked else j * band)
                bar_col = c.cat_color(cats[i], palette[j % 6]) if (m == 1 and not stacked) else palette[j % 6]
                if key == "diverging-bar" and not c.highlight_categories:
                    bar_col = c.positive if value >= 0 else c.negative
                if key == "lollipop":
                    cx_l = c.left + step * (i + .5)
                    c.line(cx_l, scale(0), cx_l, end, bar_col, 2.2); c.circle(cx_l, end, 5.5, bar_col)
                    if show_vals:
                        c.text(c.fmt(value), cx_l, end - c.size * .55, "middle")
                elif horizontal:
                    rx, ry, rw, rh = min(start, end), c.top + i * step + offset, abs(end - start), band
                    c.rect(rx, ry, rw, rh, bar_col)
                    if show_vals:
                        if stacked:
                            lbl = f"{value:.0f}%" if key == "proportional-stacked-bar" else c.fmt(value)
                            if rw >= measure_text(lbl, **seg_style) + 8 and rh >= seg_style["size"] * 1.1:
                                tn = c.add("text", {"x": rx + rw / 2, "y": ry + rh / 2 + seg_style["size"] * .35, "text-anchor": "middle",
                                                    "font-size": seg_style["size"], "font-family": c.style["font_family"],
                                                    "font-weight": "700", "fill": c.contrast(bar_col)})
                                tn.text = lbl
                        else:
                            v_txt = c.fmt(value, signed=(key == "diverging-bar"))
                            if value >= 0:
                                c.text(v_txt, rx + rw + 6, ry + rh / 2 + c.size * .35, "start")
                            else:
                                c.text(v_txt, max(c.left + 4, rx - 6), ry + rh / 2 + c.size * .35, "end")
                else:
                    bx = c.left + i * step + offset
                    by, bh = min(start, end), abs(end - start)
                    c.rect(bx, by, band, bh, bar_col)
                    if stacked and i == n - 1 and c.legend_position == "direct":
                        c._direct_anchors.append((series[j]["name"], bx + band, by + bh / 2, bar_col))
                    if show_vals:
                        if stacked:
                            pct = (value * 100.0 / cat_totals[i]) if cat_totals[i] > 0 else 0
                            lcont = options.get("label_content", "value")
                            lbl = f"{pct:.0f}%" if lcont == "percent" else (f"{c.fmt(value)} ({pct:.0f}%)" if lcont == "both" else c.fmt(value))
                            if bh >= seg_style["size"] * 1.35 and measure_text(lbl, **seg_style) <= band - 6:
                                tn = c.add("text", {"x": bx + band / 2, "y": by + bh / 2 + seg_style["size"] * .35, "text-anchor": "middle",
                                                    "font-size": seg_style["size"], "font-family": c.style["font_family"],
                                                    "font-weight": "700", "fill": c.contrast(bar_col)})
                                tn.text = lbl
                        else:
                            c.text(c.fmt(value) if options.get("number_format") else _bridge_number(Decimal(str(value))),
                                   bx + band / 2, by - c.size * .35, "middle")
                if value >= 0: pos[i] += value
                else: neg[i] += value
        if show_totals:
            for i in range(n):
                top_val = pos[i]
                t_txt = c.fmt(top_val) if options.get("number_format") else _bridge_number(Decimal(str(top_val)))
                if horizontal:
                    c.text(t_txt, scale(top_val) + 6, c.top + (i + .5) * step + c.size * .35, "start")
                else:
                    c.text(t_txt, c.left + (i + .5) * step, scale(top_val) - c.size * .35, "middle")
    if data.get("reference_lines"):
        from presentation_chart_thinkcell import draw_reference_lines, validate_and_compute_reference_lines
        rls = validate_and_compute_reference_lines(key, "category", data)
        draw_reference_lines(c, rls, horizontal=horizontal, lo=lo, hi=hi, scale_v=scale, step=step)
    c.legend([s["name"] for s in series])


def _xy(c, key, data):
    series = data["series"]; points = [p for s in series for p in s["points"]]
    x_is_int, y_is_int = _xy_axis_integer_flags(series)
    raw_xmin, raw_xmax = _extent([p[0] for p in points], False)
    raw_ymin, raw_ymax = _extent([p[1] for p in points], False)
    pad = min(c.width, c.height) * .08 if key == "bubble" else 4
    xextra = (raw_xmax - raw_xmin) * pad / (c.width - 2 * pad); yextra = (raw_ymax - raw_ymin) * pad / (c.height - 2 * pad)
    xmin, xmax = raw_xmin - xextra, raw_xmax + xextra; ymin, ymax = raw_ymin - yextra, raw_ymax + yextra
    strips = key in {"dot-strip-plot", "barcode-plot", "beeswarm"}
    x_int_snap = bool(x_is_int and (raw_xmax - raw_xmin) >= 2)
    y_int_snap = bool(y_is_int and (raw_ymax - raw_ymin) >= 2)
    if strips: c.axes(xmin, xmax, True, integer=x_int_snap)
    else: c.axes(ymin, ymax, integer=y_int_snap)
    xx = lambda v: c.left + (v - xmin) / (xmax - xmin) * c.width
    yy = lambda v: c.bottom - (v - ymin) / (ymax - ymin) * c.height
    maximum = max((p[2] for p in points if len(p) > 2), default=1)
    pt_labels = data.get("point_labels") or []
    pt_cursor = 0
    for j, s in enumerate(series):
        coords = []; occupied = []
        for p in s["points"]:
            x, y = xx(p[0]), yy(p[1])
            if key in {"dot-strip-plot", "barcode-plot", "beeswarm"}:
                y = c.top + (j + .5) * c.height / len(series)
                if key == "beeswarm":
                    for delta in [0] + [v for i in range(1, 101) for v in (i * 8, -i * 8)]:
                        if all((x - a) ** 2 + (y + delta - b) ** 2 >= 64 for a, b in occupied):
                            y += delta; break
                    if not c.top <= y <= c.bottom: raise TemplateInputError("beeswarm requires a larger plot or fewer samples")
                occupied.append((x, y))
            coords.append((x, y))
            rad = min(c.width, c.height) * .08 * math.sqrt(p[2] / maximum) if key == "bubble" else 4.5
            if key == "barcode-plot": c.line(x, y - 12, x, y + 12, c.colors[j % 6])
            else: c.circle(x, y, rad, c.colors[j % 6])
            if not strips and pt_cursor < len(pt_labels):
                lbl_y = max(c.top + c.size, y - rad - 4)
                node = c.add("text", {"x": x, "y": lbl_y, "text-anchor": "middle",
                                      "font-size": max(12, c.size - 1), "font-family": c.style["font_family"],
                                      "font-weight": "600", "fill": c.text_color})
                node.text = str(pt_labels[pt_cursor])
            elif not strips and c.options.get("show_values"):
                lbl_y = max(c.top + c.size, y - rad - 4)
                val_txt = c.fmt(p[2]) if (key == "bubble" and len(p) > 2) else f"({c.fmt(p[0])},{c.fmt(p[1])})"
                node = c.add("text", {"x": x, "y": lbl_y, "text-anchor": "middle",
                                      "font-size": max(12, c.size - 1), "font-family": c.style["font_family"],
                                      "fill": c.text_color})
                node.text = val_txt
            pt_cursor += 1
        if key == "connected-scatterplot": c.path(coords, c.colors[j % 6])
    if not strips:
        for tv in compute_nice_axis_ticks(xmin, xmax, integer=x_int_snap):
            c.text(_format_axis_tick(tv), c.left + c.width * (tv - xmin) / (xmax - xmin), c.bottom + c.size * 1.3, "middle")
        if data.get("reference_lines"):
            from presentation_chart_thinkcell import draw_reference_lines, validate_and_compute_reference_lines
            rls = validate_and_compute_reference_lines(key, "xy", data)
            draw_reference_lines(c, rls, horizontal=False, lo=ymin, hi=ymax, scale_v=yy, scale_x=xx, x_bounds=(xmin, xmax))
    c.legend([s["name"] for s in series])


def _quantile(values,q):
    values=sorted(values); x=(len(values)-1)*q; i=int(x)
    return values[i]+(values[min(i+1,len(values)-1)]-values[i])*(x-i)


def _samples(c,key,data,options):
    series=data["series"]; all_values=[v for s in series for v in s["values"]]; lo,hi=_extent(all_values,False)
    if key in {"dot-strip-plot","barcode-plot","beeswarm"}:
        _xy(c,key,{"series":[{"name":s["name"],"points":[[v,0] for v in s["values"]]} for s in series]})
        return
    if key in {"boxplot","violin-plot"}:
        c.axes(lo,hi)
        for j,s in enumerate(series):
            values=s["values"]; x=c.left+c.width*(j+.5)/len(series); half=c.width/len(series)*.3
            yy=lambda v:c.bottom-(v-lo)/(hi-lo)*c.height
            if key=="boxplot":
                q1,med,q3=[_quantile(values,q) for q in (.25,.5,.75)]; low=max(min(values),q1-1.5*(q3-q1)); high=min(max(values),q3+1.5*(q3-q1))
                low=min(v for v in values if v>=low); high=max(v for v in values if v<=high)
                c.line(x,yy(low),x,yy(high)); c.rect(x-half,yy(q3),2*half,yy(q1)-yy(q3),c.colors[j%6]); c.line(x-half,yy(med),x+half,yy(med),"#FFFFFF",2)
                for v in values:
                    if v<low or v>high:c.circle(x,yy(v),3,c.colors[j%6])
            else:
                sd=statistics.stdev(values) if len(set(values))>1 else (hi-lo)/10
                bandwidth=options.get("bandwidth",max(sd*1.06*len(values)**(-.2),(hi-lo)/100))
                grid=[lo+(hi-lo)*i/60 for i in range(61)]; density=[sum(math.exp(-.5*((v-sample)/bandwidth)**2) for sample in values) for v in grid]; peak=max(density)
                pts=[(x+half*d/peak,yy(v)) for v,d in zip(grid,density)]+[(x-half*d/peak,yy(v)) for v,d in reversed(list(zip(grid,density)))]; c.path(pts,c.colors[j%6],True,c.colors[j%6])
            c.text(s["name"],x,c.bottom+c.size*1.3,"middle")
        return
    if key=="cumulative-curve":
        c.axes(0,1)
        for j,s in enumerate(series):
            values=sorted(s["values"]); pts=[(c.left, c.bottom)]
            for i,v in enumerate(values):
                x=c.left+(v-lo)/(hi-lo)*c.width; pts.extend([(x,c.bottom-c.height*i/len(values)),(x,c.bottom-c.height*(i+1)/len(values))])
            c.path(pts,c.colors[j%6])
        for i in range(5):c.text(f"{lo+(hi-lo)*i/4:.3g}",c.left+c.width*i/4,c.bottom+c.size*1.3,"middle")
        c.legend([s["name"] for s in series]);return
    bins=options.get("bins",max(2,min(20,math.ceil(math.sqrt(len(all_values)))))); counts=[]
    for s in series:
        row=[0]*bins
        for v in s["values"]:row[min(bins-1,int((v-lo)/(hi-lo)*bins))]+=1
        counts.append({"name":s["name"],"values":row})
    if key=="frequency-polygons":
        _category(c,"line",{"categories":[f"{lo+(hi-lo)*(i+.5)/bins:.2g}" for i in range(bins)],"series":counts},{})
    else:
        maximum=max(max(s["values"]) for s in counts) or 1;c.axes(0,maximum,integer=True);band=c.width/bins
        for j,row in enumerate(counts):
            for i,count in enumerate(row["values"]):
                # Shared bins, touching rectangles; series use translucent overlays.
                h=count/maximum*c.height
                node=c.add("rect",{"x":c.left+i*band,"y":c.bottom-h,"width":band,"height":h,"fill":c.colors[j%6],"stroke":"#FFFFFF","stroke-width":.5,"fill-opacity":1 if len(counts)==1 else .5})
        for i in range(5):c.text(f"{lo+(hi-lo)*i/4:.3g}",c.left+c.width*i/4,c.bottom+c.size*1.3,"middle")
        c.legend([s["name"] for s in series])


def _ranges(c, key, data):
    rows = data["ranges"]; lo, hi = _extent([v for r in rows for v in r.values()]); horizontal = key in {"dot-plot", "bullet"}
    if horizontal and c.options.get("show_values"):
        c.right -= c.size * 5.2
        c.width = c.right - c.left
    c.axes(lo, hi, horizontal)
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
            c.rect(xx(r["low"]), y - 15, xx(r["high"]) - xx(r["low"]), 30, c.colors[3]); c.rect(xx(min(0, r["value"])), y - 6, abs(xx(r["value"]) - xx(0)), 12, c.colors[1])
            if "target" in r: c.line(xx(r["target"]), y - 20, xx(r["target"]), y + 20, c.colors[0], 3)
        elif key == "candlestick":
            color = c.positive if r["close"] >= r["open"] else c.negative; c.line(x, yy(r["low"]), x, yy(r["high"]), color, 2); c.rect(x - c.width / len(rows) * .15, min(yy(r["open"]), yy(r["close"])), c.width / len(rows) * .3, max(1, abs(yy(r["open"]) - yy(r["close"]))), color)
        if horizontal:
            c.text(label, c.left - c.size * .5, y + c.size * .3, "end")
            if c.options.get("show_values"):
                val_s = c.fmt(r["value"])
                if "target" in r:
                    diff = r["value"] - r["target"]
                    val_s = f"{val_s} ({c.fmt(diff, signed=True)})"
                node = c.add("text", {"x": c.right + 8, "y": y + c.size * .3, "text-anchor": "start",
                                      "font-size": max(12, c.size - 1), "font-family": c.style["font_family"],
                                      "font-weight": "700", "fill": c.text_color})
                node.text = val_s
        else: c.text(label, fan_x(i) if key == "fan-chart" else x, c.bottom + c.size * 1.3, "middle")
    if data.get("reference_lines"):
        from presentation_chart_thinkcell import draw_reference_lines, validate_and_compute_reference_lines
        rls = validate_and_compute_reference_lines(key, "ranges", data)
        draw_reference_lines(c, rls, horizontal=horizontal, lo=lo, hi=hi, scale_v=xx if horizontal else yy)


def _matrix(c,data):
    rows,cols=len(data["y_labels"]),len(data["x_labels"]); lo,hi=_extent([v for row in data["values"] for v in row],False)
    if c.width/cols<c.size*1.5 or c.height/rows<c.size*1.5:raise TemplateInputError("heatmap labels exceed available capacity")
    for j,row in enumerate(data["values"]):
        for i,v in enumerate(row):
            t=(v-lo)/(hi-lo);rgb=[round(a+(b-a)*t) for a,b in zip((238,244,250),(7,86,184))];color=c.ramp(v,lo,hi) if c.palette else "#"+"".join(f"{n:02X}" for n in rgb);x=c.left+i*c.width/cols;y=c.top+j*c.height/rows
            c.rect(x,y,c.width/cols-2,c.height/rows-2,color);c.text(f"{v:g}",x+c.width/cols/2,y+c.height/rows/2+c.size*.3,"middle",c.contrast(color) if c.palette else ("#FFFFFF" if t>.55 else c.text_color))
        c.text(data["y_labels"][j],c.left-c.size*.5,c.top+(j+.5)*c.height/rows,"end")
    for i,label in enumerate(data["x_labels"]):c.text(label,c.left+(i+.5)*c.width/cols,c.bottom+c.size*1.3,"middle")


def _timeline(c,key,data):
    rows=data["rows"];lo,hi=_extent([v for r in rows for v in (r["start"],r["end"])],False);maximum=max(r["value"] for r in rows) or 1
    for i,r in enumerate(rows):
        if key=="vertical-timeline":
            x=c.left+c.width*(i+.5)/len(rows);y1=c.top+(r["start"]-lo)/(hi-lo)*c.height;y2=c.top+(r["end"]-lo)/(hi-lo)*c.height;c.line(x,y1,x,y2,c.colors[i%6],10);c.text(r["label"],x,c.bottom+c.size,"middle")
        else:
            y=c.top+c.height*(i+.5)/len(rows);x1=c.left+(r["start"]-lo)/(hi-lo)*c.width;x2=c.left+(r["end"]-lo)/(hi-lo)*c.width
            c.line(x1,y,x2,y,c.colors[i%6],18 if key=="priestley-timeline" else 2)
            if key=="circle-timeline":c.circle((x1+x2)/2,y,min(25,c.height/len(rows)*.35)*math.sqrt(r["value"]/maximum),c.colors[i%6])
            c.text(r["label"],c.left-c.size*.5,y+c.size*.3,"end")
    for i in range(5):
        if key=="vertical-timeline":c.text(f"{lo+(hi-lo)*i/4:.3g}",c.left-c.size*.5,c.top+c.height*i/4+c.size*.3,"end")
        else:c.text(f"{lo+(hi-lo)*i/4:.3g}",c.left+c.width*i/4,c.bottom+c.size*1.3,"middle")


def _hierarchy(c,key,data):
    root={"children":{},"value":0}
    for path,value in zip(data["paths"],data["values"]):
        node=root;node["value"]+=value
        for label in path:
            node=node["children"].setdefault(label,{"children":{},"value":0});node["value"]+=value
    if key=="treemap":
        def draw(node,x,y,w,h,depth=0):
            cursor=0
            for i,(label,child) in enumerate(node["children"].items()):
                share=child["value"]/node["value"]
                a,b,d,e=(x+cursor*w,y,w*share,h) if w>=h else (x,y+cursor*h,w,h*share)
                if child["children"]:draw(child,a,b,d,e,depth+1)
                else:
                    c.rect(a,b,max(0,d-2),max(0,e-2),c.colors[(i+depth)%6])
                    if d>len(label)*c.size*.65 and e>c.size*2:c.text(label,a+d/2,b+e/2,"middle",c.contrast(c.colors[(i+depth)%6]))
                cursor+=share
        draw(root,c.left,c.top,c.width,c.height)
    else:
        levels=max(map(len,data["paths"]));radius=min(c.width,c.height)*.45;cx=c.left+c.width/2;cy=c.top+c.height/2
        def draw(node,start,end,depth):
            cursor=start
            for i,(label,child) in enumerate(node["children"].items()):
                nxt=cursor+(end-start)*child["value"]/node["value"]
                _sector(c,cx,cy,radius*(depth+1)/levels,radius*depth/levels,cursor,nxt,c.colors[(i+depth)%6])
                middle=(cursor+nxt)/2;rr=radius*(depth+.5)/levels
                if rr*(nxt-cursor)>len(label)*c.size*.7 and radius/levels>c.size*1.5:
                    c.text(label,cx+rr*math.cos(middle),cy+rr*math.sin(middle),"middle",c.contrast(c.colors[(i+depth)%6]))
                if child["children"]:draw(child,cursor,nxt,depth+1)
                cursor=nxt
        draw(root,-math.pi/2,math.pi*1.5,0)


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
    num = f"{float(value):,.2f}".rstrip("0").rstrip(".") if abs(value) >= 1000 and unit else f"{float(value):g}"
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
                    col_hex = c.negative if c.highlight_tone == "risk" else primary_accent
                elif tone not in {"negative", "warning"}:
                    col_hex = "#B8C2CC"
            node_colors[nid] = col_hex

    # Format node labels: preserve single-line 'A (50)' when compact & no unit/pct;
    # use clean 2-line stacked executive labels (Name / Value · Pct) when unit or percentages present!
    use_two_line = bool(show_values and (unit or show_pct))
    node_label_lines = {}
    for nd in nodes:
        nid = nd["id"]
        val = node_values[nid]
        if show_values:
            val_txt = _sankey_fmt_val(c, val, unit=unit)
            if use_two_line:
                if show_pct:
                    pct = (val / total_flow) * 100.0
                    pct_txt = f"{pct:.0f}%" if pct >= 9.95 else f"{pct:.1f}%"
                    sub_txt = f"{val_txt} · {pct_txt}"
                else:
                    sub_txt = val_txt
                node_label_lines[nid] = [nd["label"], sub_txt]
            else:
                node_label_lines[nid] = [f"{nd['label']} ({val_txt})"]
        else:
            node_label_lines[nid] = [nd["label"]]

    def _node_label_width(nid):
        lines = node_label_lines[nid]
        if len(lines) == 1:
            return measure_text(lines[0], **bold_kw)
        return max(measure_text(lines[0], **bold_kw), measure_text(lines[1], **style_kw))

    plot_top = float(c.top)
    plot_bottom = float(c.bottom)
    if stage_labels:
        header_h = font_size * 2.1
        plot_top = c.top + header_h
    plot_h = plot_bottom - plot_top

    node_w = 16.0
    left_label_ws = [_node_label_width(nid) for nid in levels.get(0, [])]
    right_label_ws = [_node_label_width(nid) for nid in levels.get(n_cols - 1, [])]
    max_left_w = max(left_label_ws, default=0.0)
    max_right_w = max(right_label_ws, default=0.0)

    outer_left = (max_left_w + 18.0) <= c.w * 0.24
    outer_right = (max_right_w + 18.0) <= c.w * 0.24
    cand_left = (c.x + max_left_w + 14.0) if outer_left else float(c.left)
    cand_right = (c.x + c.w - max_right_w - 14.0) if outer_right else float(c.right)
    min_span = max(140.0, (n_cols - 1) * 95.0)
    if (cand_right - cand_left) < min_span:
        outer_left = False
        outer_right = False
        plot_left = float(c.left)
        plot_right = float(c.right)
    else:
        plot_left = cand_left
        plot_right = cand_right

    plot_w = max(40.0, plot_right - plot_left)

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
                rcolor = c.negative if c.highlight_tone == "risk" else primary_accent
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

    # Place collision-free link value labels (searching along Bezier t AND vertical band inside thick ribbons)
    if show_values and show_link_values:
        for idx, e, sx0, sy0, c1x, c2x, tx0, ty0, w in sorted(ribbon_records, key=lambda r: -r[8]):
            if w < font_size * 0.72 and len(links) > 6:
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
            if not placed and len(links) <= 6:
                bx = (sx0 + tx0) / 2.0
                by = (sy0 + ty0) / 2.0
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
    radius=min(c.width,c.height)*.38;cx=c.left+c.width/2;cy=c.top+c.height/2;positions={i:(cx+radius*math.cos(math.tau*j/len(ids)-math.pi/2),cy+radius*math.sin(math.tau*j/len(ids)-math.pi/2)) for j,i in enumerate(ids)}
    maximum=max(e["value"] for e in links)
    for e in links:
        a,b=positions[e["source"]],positions[e["target"]];width=1+8*e["value"]/maximum
        if key=="chord":c.add("path",{"d":f"M {a[0]} {a[1]} Q {cx} {cy} {b[0]} {b[1]}","fill":"none","stroke":c.colors[3],"stroke-width":width})
        else:c.line(*a,*b,c.colors[3],width)
    for i,node in enumerate(nodes):
        x,y=positions[node["id"]];c.circle(x,y,9,c.colors[i%6]);c.text(node["label"],x,y-c.size,"middle")


def render_chart_asset(renderer, item):
    key = _id(item.get("asset")); data, options = _validate(key, item.get("data"), item.get("options", {}))
    extras = set(item) - {"id", "type", "asset", "data", "options", "frame", "metadata", "source_ref", "content_ref", "relation_ref", "role", "opacity"}
    if extras: raise TemplateInputError(f"chart asset does not accept raw style or geometry fields: {sorted(extras)}")
    c = _Canvas(renderer, item); family = _family(key)
    if family in {"category", "xy", "ranges", "samples"} and data.get("formulas"):
        from presentation_chart_thinkcell import draw_formula_strip, validate_and_compute_formulas
        draw_formula_strip(c, validate_and_compute_formulas(key, family, data))
    if family == "category": _category(c, key, data, options)
    elif family == "xy": _xy(c, key, data)
    elif family == "samples": _samples(c, key, data, options)
    elif family == "ranges": _ranges(c, key, data)
    elif family == "matrix": _matrix(c, data)
    elif family == "timeline": _timeline(c, key, data)
    elif family == "hierarchy": _hierarchy(c, key, data)
    elif family == "graph": _graph(c, key, data, options)
    elif family == "geography": _geography(c, key, data)
    elif family == "field": _field(c, key, data)
    elif family == "sets": _sets(c, data)
    elif family == "voronoi": _voronoi(c, data)
    c.draw_axis_labels()
    if c.title:
        from presentation_chart_chrome import chart_chrome, render_chrome
        render_chrome(c.node, chart_chrome((c.x, c.y, c.w, c.h), c.title, [], c.style), c.colors)
    return c.node


def _combo(c, data, options=None):
    options = options or {}
    bars, line = data["series"]
    lo, hi = _extent(bars["values"]); llo, lhi = _extent(line["values"])
    # A separate, explicitly labelled scale is part of the contract, never hidden.
    c.right -= c.size * 3; c.width = c.right - c.left
    if data.get("annotations"):
        _draw_category_annotations(c, "column-line", data, data["categories"], [bars["values"], line["values"]])
    if options.get("show_values"):
        c.top += c.size * 1.4
        c.height = c.bottom - c.top
    c.axes(lo,hi); c.line(c.right,c.top,c.right,c.bottom)
    c.text(data["series_units"][0],c.left,c.top)
    c.text(data["series_units"][1],c.right,c.top,"end")
    for tv in compute_nice_axis_ticks(llo, lhi, integer=(all(abs(v-round(v))<1e-9 for v in line["values"]) and (lhi-llo)>=2)):
        c.text(_format_axis_tick(tv), c.right+c.size*.4, c.bottom-c.height*(tv-llo)/(lhi-llo)+c.size*.3)
    step=c.width/len(data["categories"]); coords=[]
    yy=lambda v:c.bottom-c.height*(v-lo)/(hi-lo)
    for i,(label,value,rate) in enumerate(zip(data["categories"],bars["values"],line["values"])):
        x=c.left+step*(i+.5); y=yy(value)
        c.rect(x-step*.3,min(yy(0),y),step*.6,abs(yy(0)-y),c.colors[1])
        if options.get("show_values"):
            c.text(_bridge_number(Decimal(str(value))), x, min(yy(0), y) - c.size * .35, "middle")
        coords.append((x,c.bottom-c.height*(rate-llo)/(lhi-llo)))
        c.text(label,x,c.bottom+c.size*1.3,"middle")
    c.path(coords,c.colors[2],width=3)
    for x,y in coords:c.circle(x,y,4,c.colors[2])
    # Legend colours correspond to the two marks rather than the default slots.
    for i,(row,color) in enumerate(zip(data["series"],[c.colors[1],c.colors[2]])):
        x=c.left+i*c.width/2;c.rect(x,c.y+c.h-c.size,c.size*.7,c.size*.7,color);c.text(row["name"],x+c.size,c.y+c.h-.4*c.size)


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


def _geography(c,key,data):
    regions=data["regions"]; points=[p for r in regions for p in r["boundary"]]+data.get("points",[])
    project=_projector(c,points,data["coordinates"])
    polygons={r["id"]:[project(p) for p in r["boundary"]] for r in regions}
    centers={i:_centroid(p) for i,p in polygons.items()}
    values=[r["value"] for r in regions];lo,hi=_extent(values,False) if values else (0,1)
    if key=="equalised-cartogram":
        # Equal-size tiles preserve approximate relative position; each tile is one region.
        pitch=min(c.width,c.height)/max(2,math.ceil(math.sqrt(len(regions))));used=set()
        for i,r in enumerate(sorted(regions,key=lambda r:(centers[r["id"]][1],centers[r["id"]][0]))):
            cx,cy=centers[r["id"]];cols=max(1,int(c.width/pitch));rows=max(1,int(c.height/pitch))
            cells=[(x,y) for x in range(cols) for y in range(rows) if (x,y) not in used]
            if not cells:raise TemplateInputError("equalised cartogram needs a larger plot")
            x,y=min(cells,key=lambda p:((c.left+(p[0]+.5)*pitch-cx)**2+(c.top+(p[1]+.5)*pitch-cy)**2,p))
            used.add((x,y));c.rect(c.left+x*pitch,c.top+y*pitch,pitch-3,pitch-3,c.colors[i%6]);c.text(r["label"],c.left+(x+.5)*pitch,c.top+(y+.5)*pitch,"middle",c.contrast(c.colors[i%6]))
        return
    if key=="scaled-cartogram":
        # Noncontiguous cartogram: polygon area, not radius, encodes the value.
        # A common scale prevents touching/overlapping polygons after centroid scaling.
        max_scale=min(abs(_polygon_area(polygons[r["id"]]))/r["value"] for r in regions if r["value"]>0)*.72
        for r in regions:
            p=polygons[r["id"]];cx,cy=centers[r["id"]];factor=math.sqrt(r["value"]*max_scale/abs(_polygon_area(p)))
            polygons[r["id"]]=[(cx+(x-cx)*factor,cy+(y-cy)*factor) for x,y in p]
        for _ in range(60):
            boxes=[(min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)) for p in polygons.values()]
            overlaps=any(min(a[2],b[2])-max(a[0],b[0])>1e-6 and min(a[3],b[3])-max(a[1],b[1])>1e-6 for i,a in enumerate(boxes) for b in boxes[i+1:])
            if not overlaps:break
            polygons={i:[(centers[i][0]+(x-centers[i][0])*.85,centers[i][1]+(y-centers[i][1])*.85) for x,y in p] for i,p in polygons.items()}
        else:raise TemplateInputError("cartogram region centroids coincide; cannot place nonoverlapping scaled polygons")
    for i,r in enumerate(regions):
        color=c.ramp(r["value"],lo,hi) if key=="choropleth" else (c.colors[i%6] if key=="scaled-cartogram" else "#EEF4FA")
        c.path(polygons[r["id"]],"#A6A6A6",True,color,1)
        x,y=centers[r["id"]]
        if key=="map-proportional-symbol":c.circle(x,y,min(c.width,c.height)*.12*math.sqrt(r["value"]/max(values)),c.colors[1])
        c.text(r["label"],x,y-c.size*.4,"middle",c.text_color)
    if key=="dot-density":
        for p in data["points"]:c.circle(*project(p),3,c.colors[1])
    if key=="flow-map":
        maximum=max(e["value"] for e in data["links"])
        for e in data["links"]:
            a,b=centers[e["source"]],centers[e["target"]];width=1+9*e["value"]/maximum
            c.line(*a,*b,c.colors[1],width)
            dx,dy=b[0]-a[0],b[1]-a[1];norm=math.hypot(dx,dy)
            if norm<=1e-9:raise TemplateInputError("flow-map endpoints have coincident centroids; supply distinct regional geometries")
            ux,uy=dx/norm,dy/norm
            c.path([b,(b[0]-12*ux+5*uy,b[1]-12*uy-5*ux),(b[0]-12*ux-5*uy,b[1]-12*uy+5*ux)],c.colors[1],True,c.colors[1])
    if key=="choropleth":
        for i in range(5):
            value=lo+(hi-lo)*i/4;x=c.left+i*c.width/5;c.rect(x,c.y+c.h-c.size,c.size*.7,c.size*.7,c.ramp(value,lo,hi));c.text(f"{value:.3g}",x+c.size,c.y+c.h-.4*c.size)


def _field(c,key,data):
    xs,ys,values,levels=data["x"],data["y"],data["values"],data["levels"]
    project=_projector(c,[(xs[0],ys[0]),(xs[-1],ys[-1])],data["coordinates"])
    if key=="map-heatmap":
        bin_colors = [c.ramp(i, 0, len(levels)) for i in range(len(levels)+1)]
        if c.palette:
            low = min(min(v for row in values for v in row), levels[0])
            high = max(max(v for row in values for v in row), levels[-1])
            representatives = [(low+levels[0])/2]+[(a+b)/2 for a,b in zip(levels,levels[1:])]+[(levels[-1]+high)/2]
            bin_colors = [c.ramp(v, low, high) for v in representatives]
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
    if key=="map-heatmap":
        # Every cell colour describes a threshold interval, including tails.
        # Use the same bin-index colour scale in the legend as in the plot.
        labels=[f"≤{levels[0]:g}"]+[f"({a:g}, {b:g}]" for a,b in zip(levels,levels[1:])]+[f">{levels[-1]:g}"]
        for i,label in enumerate(labels):
            x=c.left+i*c.width/len(labels)
            c.rect(x,c.y+c.h-c.size,c.size*.7,c.size*.7,bin_colors[i])
            c.text(label,x+c.size,c.y+c.h-.4*c.size)
    else:
        for i,value in enumerate(levels):
            x=c.left+i*c.width/len(levels);c.rect(x,c.y+c.h-c.size,c.size*.7,c.size*.7,c.ramp(value,levels[0],levels[-1]));c.text(f"{value:g}",x+c.size,c.y+c.h-.4*c.size)


def _clip_halfplane(poly,a,b,threshold):
    result=[]
    for p,q in zip(poly,poly[1:]+poly[:1]):
        pv=a*p[0]+b*p[1]-threshold;qv=a*q[0]+b*q[1]-threshold
        if pv<=1e-10:result.append(p)
        if (pv<=0)!=(qv<=0):
            t=pv/(pv-qv);result.append((p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])))
    return result


def _voronoi_cells(data):
    x1,y1,x2,y2=data["bounds"];cells=[]
    for site in data["sites"]:
        poly=[(x1,y1),(x2,y1),(x2,y2),(x1,y2)];sx,sy=site["point"]
        for other in data["sites"]:
            if other is site:continue
            ox,oy=other["point"];poly=_clip_halfplane(poly,2*(ox-sx),2*(oy-sy),ox*ox+oy*oy-sx*sx-sy*sy)
        cells.append(poly)
    return cells


def _voronoi(c,data):
    x1,y1,x2,y2=data["bounds"];project=_projector(c,[(x1,y1),(x2,y2)])
    for i,(site,poly) in enumerate(zip(data["sites"],_voronoi_cells(data))):
        c.path([project(p) for p in poly],"#FFFFFF",True,c.colors[i%6],2)
        x,y=project(site["point"]);contrast=c.contrast(c.colors[i%6]);c.circle(x,y,3,contrast);c.text(site["label"],x,y-c.size*.3,"middle",contrast)


def _sets(c,data):
    sets=data["sets"];n=len(sets);cx=c.left+c.width/2;cy=c.top+c.height/2;r=min(c.width*.22,c.height*.33)
    centers=[(cx-r*.55,cy),(cx+r*.55,cy)] if n==2 else [(cx-r*.55,cy-r*.25),(cx+r*.55,cy-r*.25),(cx,cy+r*.65)]
    for i,(s,(x,y)) in enumerate(zip(sets,centers)):
        c.add("circle",{"cx":x,"cy":y,"r":r,"fill":c.colors[i],"fill-opacity":.18,"stroke":c.colors[i],"stroke-width":2})
        c.text(s["label"],x,y-r-c.size*.4,"middle")
    members=set(v for s in sets for v in s["members"]);counts={i:0 for i in range(1,2**n)}
    for value in members:counts[sum(2**i for i,s in enumerate(sets) if value in s["members"])]+=1
    spots={1:(cx-r*.95,cy),2:(cx+r*.95,cy),3:(cx,cy)} if n==2 else {1:(cx-r*.95,cy-r*.35),2:(cx+r*.95,cy-r*.35),3:(cx,cy-r*.55),4:(cx,cy+r*.95),5:(cx-r*.5,cy+r*.4),6:(cx+r*.5,cy+r*.4),7:(cx,cy+r*.15)}
    for mask,(x,y) in spots.items():c.text(str(counts[mask]),x,y+c.size*.3,"middle")
    c.text("Schematic area; labels show exact set counts",c.left,c.y+c.h-c.size*.3)
