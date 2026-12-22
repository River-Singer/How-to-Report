"""think-cell grade analytics, formulas, labels, legends & FT Chinese taxonomy for all 68 FT charts.

Zero fabricated metrics: every formula (sum, mean, median, spread, diff, change_pct,
cagr, share, ratio, OLS linear_trend + R^2) is computed deterministically from caller data.
"""
from __future__ import annotations

from decimal import Context, Decimal, localcontext
from fractions import Fraction
import math
import statistics

from report_ppt import TemplateInputError


FT_CATEGORIES_CN = {
    "deviation": {"name_cn": "偏差对比", "name_en": "Deviation", "question": "相对零基线或基准值的正负偏差有多大？"},
    "correlation": {"name_cn": "相关性分析", "name_en": "Correlation", "question": "两个或多个指标是否存在同步变化与回归趋势？"},
    "ranking": {"name_cn": "排序与位次", "name_en": "Ranking", "question": "各主体的高低排位或跨期名次升降如何？"},
    "distribution": {"name_cn": "分布与离散", "name_en": "Distribution", "question": "真实样本的集中趋势、离散区间与异常值在哪里？"},
    "change-over-time": {"name_cn": "趋势与时序", "name_en": "Change over Time", "question": "指标随时间推移如何演变、加速或出现拐点？"},
    "magnitude": {"name_cn": "规模对比", "name_en": "Magnitude", "question": "同一尺度下各分类绝对体量与目标差距如何？"},
    "part-to-whole": {"name_cn": "构成与占比", "name_en": "Part-to-Whole", "question": "整体由哪些互斥分项构成、各自占比与增减桥如何？"},
    "spatial": {"name_cn": "空间与地理", "name_en": "Spatial", "question": "指标在真实地理区域或坐标场中的分布与流向如何？"},
    "flow": {"name_cn": "流向与守恒", "name_en": "Flow", "question": "体量在上下游节点之间如何分流、汇聚或增减？"},
}

CHART_CN_NAMES = {
    # Deviation (4)
    "diverging-bar": "发散条形图",
    "diverging-stacked-bar": "发散堆叠条形图",
    "spine": "正反对比脊柱图",
    "surplus-deficit-filled-line": "盈亏填充折线图",
    # Correlation (5)
    "scatterplot": "散点相关性图",
    "column-line": "双轴柱线组合图",
    "connected-scatterplot": "连线轨迹散点图",
    "bubble": "三变量气泡图",
    "xy-heatmap": "二维相关热力图",
    # Ranking (7)
    "ordered-bar": "降序条形排行图",
    "ordered-column": "降序柱状排行图",
    "ordered-proportional-symbol": "排序比例气泡图",
    "dot-strip-plot": "点带分布排行图",
    "slope": "双期斜率变化图",
    "lollipop": "棒棒糖排行图",
    "bump": "跨期名次凹凸图",
    # Distribution (9 unique + dot-strip-plot)
    "histogram": "频数直方图",
    "dot-plot": "区间范围点图",
    "barcode-plot": "条码密度分布图",
    "boxplot": "箱线四分位图",
    "violin-plot": "小提琴核密度图",
    "population-pyramid": "双向金字塔分布图",
    "cumulative-curve": "累计分布曲线（ECDF）",
    "frequency-polygons": "频数多边形图",
    "beeswarm": "蜂群散点分布图",
    # Change over time (14 incl. overlaps)
    "line": "折线趋势图",
    "column": "柱状对比图",
    "area": "面积趋势图",
    "candlestick": "K 线区间波动图",
    "fan-chart": "区间预测扇形图",
    "calendar-heatmap": "日历热力矩阵图",
    "priestley-timeline": "水平跨度时间带图",
    "circle-timeline": "气泡体量时间轴",
    "vertical-timeline": "纵向跨度时间轴",
    "seismogram": "脉冲振幅时序图",
    "streamgraph": "主题河流面积图",
    # Magnitude
    "bar": "横向条形图",
    "paired-column": "分组并列柱状图",
    "paired-bar": "分组并列条形图",
    "marimekko": "马赛克双维占比图（Marimekko）",
    "proportional-symbol": "比例面积圆图",
    "isotype": "人形图标象形图",
    "radar": "多维能力雷达图",
    "parallel-coordinates": "多维平行坐标图",
    "bullet": "目标达成子弹图",
    "grouped-symbol": "分组计数点阵图",
    # Part-to-whole
    "stacked-column-bar": "堆叠柱状构成图",
    "proportional-stacked-bar": "100% 堆叠占比条形图",
    "pie": "饼状占比图",
    "doughnut": "环形中心指标图",
    "treemap": "层级矩形树图（Treemap）",
    "voronoi": "泰森多边形分区图（Voronoi）",
    "arc": "半圆议席占比图",
    "gridplot": "百格华夫占比图",
    "venn": "精确计数维恩图",
    "waterfall": "增减瀑布桥图（Waterfall）",
    "sunburst": "多层旭日占比图（Sunburst）",
    # Spatial (8)
    "choropleth": "分级填色地图（Choropleth）",
    "map-proportional-symbol": "地理比例气泡图",
    "flow-map": "地理流向箭头图",
    "contour-map": "空间等值线图",
    "equalised-cartogram": "等面积方块地理图",
    "scaled-cartogram": "数值缩放地理图",
    "dot-density": "点密度事件分布图",
    "map-heatmap": "网格阈值地理热力图",
    # Flow (4 incl. waterfall)
    "sankey": "桑基守恒流量图（Sankey）",
    "chord": "和弦双向关联图（Chord）",
    "network": "网络拓扑权重图（Network）",
}


# The decimal span of finite binary64 chart inputs runs from 1e-324 to 1e308.
# Allow for sums across series and categories before rounding for display.
_ANALYTICS = Context(prec=650)
_FORMATS = ("auto", "signed", "comma", "percent", "pp", "currency")


def _finite_float(value, where):
    try:
        result = float(value)
    except (ValueError, OverflowError):
        result = math.inf
    if not math.isfinite(result) or (result == 0 and value != 0):
        raise TemplateInputError(f"{where}: outside finite chart number range")
    return result


def _number(value, where):
    if type(value) not in (int, float, Decimal):
        raise TemplateInputError(f"{where}: finite numeric value required")
    _finite_float(value, where)
    if not value:
        return Decimal(0)
    return Decimal(str(value)) if isinstance(value, float) else Decimal(value)


def _result(value, where):
    """Keep JSON numbers, preserving integers outside the exact binary64 range."""
    number = _finite_float(value, where)
    if value != number and value == value.to_integral_value():
        return int(value)
    return number


def _check_format(fmt, decimals, where):
    if fmt not in _FORMATS:
        raise TemplateInputError(f"{where}.format: expected one of {_FORMATS}")
    if decimals is not None and (type(decimals) is not int or not 0 <= decimals <= 4):
        raise TemplateInputError(f"{where}.decimals: integer 0..4 required")


def format_number(value, fmt="auto", decimals=None, unit="", signed=False):
    """Round the decimal input once. Percent inputs are already in percentage units."""
    _check_format(fmt, decimals, "chart number")
    number = _number(value, "chart number")
    if not isinstance(unit, str):
        raise TemplateInputError("chart number unit must be text")
    sign = "-" if number < 0 else "+" if number and (signed or fmt in ("signed", "pp")) else ""
    amount = number.copy_abs()
    prefix = ""
    suffix = f" {unit}" if unit else ""
    if fmt in ("percent", "pp"):
        suffix = "%" if fmt == "percent" else " pp"
        if decimals is None:
            decimals = 1
    elif fmt == "currency":
        if unit in ("¥", "$", "€", "£"):
            prefix, suffix = unit, ""
        elif not unit:
            prefix = "¥"

    with localcontext(_ANALYTICS):
        if decimals is None and fmt in ("auto", "signed"):
            core = format(amount, "f")
            if "." in core:
                core = core.rstrip("0").rstrip(".")
            if amount >= 10000 and "." not in core:
                core = format(amount, ",.0f")
        else:
            if decimals is None:
                decimals = 0 if amount == amount.to_integral_value() else 1
                if 0 < amount <= Decimal(".05"):
                    decimals = min(4, -amount.adjusted())
            grouping = "," if fmt in ("comma", "currency") else ""
            core = format(amount, f"{grouping}.{decimals}f")
            if amount and not Decimal(core.replace(",", "")):
                # Preserve the sign and scale when a real reading would round to zero.
                core = format(amount, f".{max(1, decimals)}e")
    return f"{sign}{prefix}{core}{suffix}"


def _series_unit(identifier, family, data, sref, where, *, literal=False):
    if not isinstance(data, dict) or family not in ("category", "xy", "ranges", "samples"):
        raise TemplateInputError(f"{where}: unsupported chart family for analytics")
    rows = data.get("series")
    count = len(rows) if isinstance(rows, list) else 0
    if family == "ranges" or (literal and "series" not in data):
        count = 1
    if not count or (sref != "total" and (type(sref) is not int or not 0 <= sref < count)):
        raise TemplateInputError(f"{where}.series: expected an existing series index or 'total'")
    if sref == "total" and count > 1 and family != "category":
        raise TemplateInputError(f"{where}.series: {family} observations have no shared categories for 'total'")
    if identifier == "column-line" or "series_units" in data:
        units = data.get("series_units")
        if (not isinstance(units, list) or len(units) != count or (identifier == "column-line" and count != 2)
                or any(not isinstance(u, str) or not u.strip() for u in units)):
            raise TemplateInputError(f"{where}: series_units must specify a unit for each axis")
        if sref == "total" and len({u.strip() for u in units}) != 1:
            raise TemplateInputError(f"{where}.series: cannot add different series_units, select a series index")
        return units[0 if sref == "total" else sref].strip()
    unit = data.get("unit", "")
    if not isinstance(unit, str):
        raise TemplateInputError(f"{where}.unit: expected text")
    return unit.strip()


def _series_values(data, sref="total", cats=None, family="category", *, identifier=None, where="chart"):
    """Read decimal observations, using category position only for aligned totals."""
    _series_unit(identifier, family, data, sref, where)
    if family not in ("category", "ranges"):
        cats = None
    elif cats is None:
        cats = data.get("categories")
    if cats is not None and (not isinstance(cats, list)
                             or any(not isinstance(c, str) or not c.strip() for c in cats)
                             or len(cats) != len(set(cats))):
        raise TemplateInputError(f"{where}.categories: expected distinct category names")
    if family == "ranges":
        rows = data.get("ranges")
        if not isinstance(rows, list) or not rows or (cats is not None and len(rows) != len(cats)):
            raise TemplateInputError(f"{where}: nonempty ranges must match category count")
        values = []
        for i, row in enumerate(rows):
            path = f"{where}.ranges[{i}]"
            if not isinstance(row, dict):
                raise TemplateInputError(f"{path}: expected a range")
            key = "close" if identifier == "candlestick" or (identifier is None and "close" in row) else "value"
            values.append(_number(row.get(key), f"{path}.{key}"))
        return values

    series = data["series"]
    if family == "xy":
        points = _points(series[0 if sref == "total" else sref], where)
        return [y for _, y in points]
    selected = range(len(series)) if sref == "total" else [sref]
    size = len(cats) if cats is not None else None
    columns = []
    for i in selected:
        row = series[i]
        raw = row.get("values") if isinstance(row, dict) else None
        path = f"{where}.series[{i}].values"
        if not isinstance(raw, list) or not raw or (size is not None and len(raw) != size):
            raise TemplateInputError(f"{path}: nonempty values must match category count")
        size = len(raw)
        columns.append([_number(v, f"{path}[{j}]") for j, v in enumerate(raw)])
    if len(columns) == 1:
        return columns[0]
    with localcontext(_ANALYTICS):
        return [sum(values) for values in zip(*columns)]


def _points(row, where):
    points = row.get("points") if isinstance(row, dict) else None
    if not isinstance(points, list) or not points:
        raise TemplateInputError(f"{where}: nonempty points required")
    pairs = []
    for i, point in enumerate(points):
        path = f"{where}.points[{i}]"
        if not isinstance(point, (list, tuple)) or len(point) not in (2, 3):
            raise TemplateInputError(f"{path}: expected an observed x/y pair")
        pairs.append((_number(point[0], f"{path}.x"), _number(point[1], f"{path}.y")))
    return pairs


def _fit_ols(xs, ys):
    """Exact centered cross-products, avoiding scale-dependent epsilon tests."""
    if (not isinstance(xs, (list, tuple, range)) or not isinstance(ys, (list, tuple, range))
            or len(xs) != len(ys) or len(xs) < 2):
        raise TemplateInputError("linear_trend requires at least 2 matched observed points")
    n = len(xs)
    x = [Fraction(_number(v, f"linear_trend.x[{i}]")) for i, v in enumerate(xs)]
    y = [Fraction(_number(v, f"linear_trend.y[{i}]")) for i, v in enumerate(ys)]
    sx, sy = sum(x), sum(y)
    # n times each centered sum. The common scale cancels in both b and R².
    xx = n * sum(v * v for v in x) - sx * sx
    if not xx:
        raise TemplateInputError("linear_trend requires non-constant x values")
    xy = n * sum(u * v for u, v in zip(x, y)) - sx * sy
    yy = n * sum(v * v for v in y) - sy * sy
    slope = xy / xx
    return slope, (sy - slope * sx) / n, xy * xy / (xx * yy) if yy else None


def _as_decimal(fraction):
    return Decimal(fraction.numerator) / fraction.denominator


def _ols_result(fit):
    slope, intercept, r2 = fit
    return {"slope": _finite_float(slope, "linear_trend slope"),
            "intercept": _finite_float(intercept, "linear_trend intercept"),
            "r2": _finite_float(r2, "linear_trend R²") if r2 is not None else None}


def compute_ols(xs, ys):
    """Fit y = slope*x + intercept. R² is undefined for constant observations."""
    return _ols_result(_fit_ols(xs, ys))


def predict_ols(ols, x, *, exact=False):
    """Keep exact coordinates through clipping when requested by the plotter."""
    slope, intercept = ols.get("_line", (str(ols["slope"]), str(ols["intercept"])))
    coordinate = x if isinstance(x, Fraction) else Fraction(_number(x, "linear_trend x"))
    value = Fraction(slope) * coordinate + Fraction(intercept)
    return value if exact else _finite_float(value, "linear_trend prediction")


def _regression(identifier, family, data, sref, where):
    if family == "xy":
        xs, ys = zip(*_points(data["series"][0 if sref == "total" else sref], where))
    elif family == "category":
        ys = _series_values(data, sref, family=family, identifier=identifier, where=where)
        if identifier.startswith("ordered-"):
            # The renderer stably sorts every series by the first series.
            keys = ys if sref == 0 else _series_values(data, 0, identifier=identifier, where=where)
            ys = [ys[i] for i in sorted(range(len(ys)), key=keys.__getitem__, reverse=True)]
        xs = range(len(ys))
    else:
        raise TemplateInputError(f"{where}: regression requires xy or category data")
    return xs, _fit_ols(xs, ys)


def _growth(start, end, periods, where):
    if type(periods) is not int or periods < 1:
        raise TemplateInputError(f"{where}.periods: positive integer required for cagr")
    if start <= 0 or end <= 0:
        raise TemplateInputError(f"{where}: cagr requires positive endpoints")
    _finite_float(periods, f"{where}.periods")
    if start == end:
        return Decimal(0)
    if periods == 1:
        return (end - start) * 100 / start
    # Reserve digits for the loss when subtracting one after taking the root.
    delta = (end - start) / start
    guard = max(0, -delta.adjusted()) + len(str(periods))
    root_exponent = (end / start).adjusted() // periods
    with localcontext(Context(prec=48 + max(guard, abs(root_exponent)))):
        return ((end / start) ** (Decimal(1) / periods) - 1) * 100


def _formula_value(op, spec, values, cats, where):
    if op == "sum":
        return sum(values)
    if op == "mean":
        return sum(values) / len(values)
    if op == "median":
        return statistics.median(values)
    if op == "min":
        return min(values)
    if op == "max":
        return max(values)
    if op == "spread":
        return max(values) - min(values)
    if op == "share":
        cat = spec.get("category")
        if cat not in cats:
            raise TemplateInputError(f"{where}: share requires existing 'category'")
        total = sum(values)
        if total <= 0 or min(values) < 0:
            raise TemplateInputError(f"{where}: share requires nonnegative parts and a positive total")
        return values[cats.index(cat)] * 100 / total
    start, end = spec.get("from"), spec.get("to")
    if start not in cats or end not in cats or start == end:
        raise TemplateInputError(f"{where}: {op} requires two distinct existing categories 'from' and 'to'")
    v1, v2 = values[cats.index(start)], values[cats.index(end)]
    if op == "cagr":
        return _growth(v1, v2, spec.get("periods"), where)
    if op == "change_pct":
        if v1 <= 0:
            raise TemplateInputError(f"{where}: change_pct requires positive start value")
        return (v2 - v1) * 100 / v1
    if op == "ratio":
        if not v1:
            raise TemplateInputError(f"{where}: ratio requires nonzero denominator")
        return v2 / v1
    return v2 - v1


def validate_and_compute_formulas(identifier, family, data):
    """Validate and deterministically compute think-cell analytical formulas."""
    if not isinstance(data, dict):
        raise TemplateInputError("chart data: object required")
    if "formulas" not in data:
        return []
    raw = data["formulas"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 4:
        raise TemplateInputError("chart formulas: list of 1..4 formula specs required")
    series = data.get("series")
    multi = family == "category" and isinstance(series, list) and len(series) > 1
    category_ops = ("cagr", "change_pct", "diff", "share", "ratio")
    allowed_ops = ("sum", "mean", "median", "min", "max", "spread", "r_squared") + category_ops
    evaluated = []
    for idx, spec in enumerate(raw):
        where = f"chart formulas[{idx}]"
        if not isinstance(spec, dict) or "op" not in spec or "label" not in spec:
            raise TemplateInputError(f"{where}: requires 'op' and 'label'")
        op = spec["op"]
        if op not in allowed_ops:
            raise TemplateInputError(f"{where}.op: unsupported formula, allowed {sorted(allowed_ops)}")
        if op in category_ops and family != "category":
            raise TemplateInputError(f"{where}: {op} requires category data")
        allowed = {"op", "label", "series", "decimals", "format"}
        if op == "share":
            allowed.add("category")
        elif op in category_ops:
            allowed.update(("from", "to"))
            if op == "cagr":
                allowed.add("periods")
        if set(spec) - allowed:
            raise TemplateInputError(f"{where}: {op} only accepts fields {sorted(allowed)}")
        label = spec["label"]
        if not isinstance(label, str) or not label.strip() or len(label) > 30:
            raise TemplateInputError(f"{where}.label: nonempty text <= 30 chars required")
        default_total = multi and op in ("sum", "cagr", "change_pct", "diff")
        sref = spec.get("series", "total" if default_total else 0)
        unit = _series_unit(identifier, family, data, sref, where)
        decimals = spec.get("decimals")
        fmt = spec.get("format", "signed" if op == "diff" else "comma")
        _check_format(fmt, decimals, where)
        with localcontext(_ANALYTICS):
            if op == "r_squared":
                _, (_, _, r2) = _regression(identifier, family, data, sref, where)
                if r2 is None:
                    raise TemplateInputError(f"{where}: r_squared is undefined for constant y")
                val = _as_decimal(r2)
            else:
                vals = _series_values(data, sref, family=family, identifier=identifier, where=where)
                val = _formula_value(op, spec, vals, data.get("categories") or [], where)
            number = _result(val, where)
            if op in ("r_squared", "ratio"):
                literal = format_number(val, decimals=2 if decimals is None else decimals)
                formatted = f"R² = {literal}" if op == "r_squared" else f"{literal}×"
            elif op in ("cagr", "change_pct", "share"):
                digits = 1 if decimals is None else decimals
                formatted = format_number(val, "percent", decimals=digits, signed=op != "share")
                if op == "share" and val < 100 and round(val, digits) == 100:
                    formatted = f">{100 - Decimal(1).scaleb(-digits):.{digits}f}%"
                elif op != "share" and val != -100 and round(val, digits) == -100:
                    formatted = (">" if val > -100 else "<") + formatted
            else:
                if decimals is None and op in ("mean", "median"):
                    decimals = 1
                formatted = format_number(val, fmt, decimals=decimals, unit=unit, signed=op == "diff")
        evaluated.append({"label": label.strip(), "op": op, "value": number, "formatted": formatted})
    return evaluated


def validate_and_compute_reference_lines(identifier, family, data):
    """Validate and resolve think-cell target / average / median / OLS linear_trend lines."""
    if not isinstance(data, dict):
        raise TemplateInputError("chart data: object required")
    if "reference_lines" not in data:
        return []
    raw = data["reference_lines"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 4:
        raise TemplateInputError("chart reference_lines: list of 1..4 reference lines required")
    resolved = []
    for idx, line in enumerate(raw):
        where = f"chart reference_lines[{idx}]"
        if not isinstance(line, dict) or line.get("kind") not in ("target", "average", "median", "linear_trend"):
            raise TemplateInputError(f"{where}.kind: expected 'target', 'average', 'median' or 'linear_trend'")
        kind = line["kind"]
        allowed = {"kind", "label", "series", "tone", "axis", "show_value"}
        if kind == "target":
            allowed.add("value")
        elif kind == "linear_trend":
            allowed.add("show_equation")
        if set(line) - allowed:
            raise TemplateInputError(f"{where}: {kind} only accepts fields {sorted(allowed)}")
        tone = line.get("tone", "focus" if kind in ("target", "linear_trend") else "muted")
        if tone not in ("focus", "accent", "risk", "muted"):
            raise TemplateInputError(f"{where}.tone: expected 'focus', 'accent', 'risk' or 'muted'")
        axis_dir = line.get("axis")
        if axis_dir is not None and axis_dir not in ("x", "y"):
            raise TemplateInputError(f"{where}.axis: expected 'x' or 'y'")
        show_val = line.get("show_value")
        if show_val is not None and type(show_val) is not bool:
            raise TemplateInputError(f"{where}.show_value: boolean required")
        sref = line.get("series", 0)
        literal_target = kind == "target" and "series" not in line
        label = line.get("label", "")
        if "label" in line and (not isinstance(label, str) or not label.strip() or len(label) > 60):
            raise TemplateInputError(f"{where}.label: nonempty text <= 60 chars required")
        label = label.strip()
        record = {"kind": kind, "tone": tone}
        if axis_dir is not None:
            record["axis"] = axis_dir
        if axis_dir == "x" and family == "category":
            if kind != "target":
                raise TemplateInputError(f"{where}: axis='x' on category chart requires kind='target'")
            cats = data.get("categories") or []
            raw_v = line.get("value")
            if isinstance(raw_v, str) and raw_v in cats:
                x_val = Decimal(cats.index(raw_v))
                default_lbl = raw_v
            else:
                x_val = _number(raw_v, f"{where}.value")
                default_lbl = f"X={format_number(x_val, decimals=None)}"
            if not (Decimal("-0.5") <= x_val <= Decimal(len(cats) - 1) + Decimal("0.5")):
                raise TemplateInputError(f"{where}.value: x-axis reference out of category range [0, {len(cats) - 1}]")
            record.update(value=_result(x_val, where), label=label or default_lbl, explicit_label=True)
            resolved.append(record)
            continue
        unit = _series_unit(identifier, family, data, sref, where, literal=literal_target)
        if identifier == "column-line":
            record["series"] = sref
        if kind == "linear_trend":
            xs, fit = _regression(identifier, family, data, sref, where)
            ols = _ols_result(fit)
            # Rational coefficients preserve the small fitted residual at large x.
            ols["_line"] = [str(fit[0]), str(fit[1])]
            show_eq = line.get("show_equation", True)
            if type(show_eq) is not bool:
                raise TemplateInputError(f"{where}.show_equation: boolean required")
            sign_b = "+" if fit[1] >= 0 else "-"
            with localcontext(_ANALYTICS):
                slope = format_number(_as_decimal(fit[0]), decimals=2)
                offset = format_number(_as_decimal(abs(fit[1])), decimals=2)
                score = "R²未定义" if fit[2] is None else f"R²={format_number(_as_decimal(fit[2]), decimals=2)}"
            text = f"{label} y = {slope}x {sign_b} {offset} ({score})".strip() if show_eq else (label or f"线性趋势 {score}")
            record.update(ols=ols, xs=[_result(Decimal(x), where) for x in xs], label=text)
        else:
            if kind == "target":
                val = _number(line.get("value"), f"{where}.value")
                explicit_custom = bool(label) and (show_val is False or any(ch.isdigit() for ch in label))
                label_use = label or "目标"
            else:
                vals = _series_values(data, sref, family=family, identifier=identifier, where=where)
                with localcontext(_ANALYTICS):
                    val = sum(vals) / len(vals) if kind == "average" else statistics.median(vals)
                explicit_custom = bool(label) and (show_val is False)
                label_use = label or ("均值" if kind == "average" else "中位数")
            number = _result(val, where)
            if explicit_custom:
                record.update(value=number, label=label_use, explicit_label=True)
            else:
                literal = format_number(val, decimals=None if kind == "target" else 1, unit=unit)
                record.update(value=number, label=f"{label_use} {literal}")
        resolved.append(record)
    return resolved


def draw_formula_strip(c, formulas, reference_lines=(), *, identifier=""):
    """Give every formula and reference key a complete, measured label above the plot."""
    if not formulas and not reference_lines:
        return
    from presentation_chart_chrome import chart_chrome, render_chrome
    from presentation_palette import label_ink

    size = max(12, c.size - 1)
    style = {"font-size": size, "font-family": c.style["font_family"],
             "font-weight": "700", "text-anchor": "middle"}
    pad, gap = .6 * size, 8.
    entries = list(_annotation_entries(identifier, c.data, formulas, reference_lines, size, single_axis=bool(getattr(c, "single_axis", False))))
    height, rows = _annotation_rows(entries, c.w - gap, size, style["font-family"], gap)

    # Lay out the title and scenario before the strip. All subsequent code,
    # including top/right legends and margin recovery, sees only the residual
    # rectangle. The enclosing group and the reserved note keep their bounds.
    top = c.y + (1.8 * c.size if c.scenario else 0)
    if c.title:
        chrome = chart_chrome((c.x, top, c.w, c.h), c.title, [], c.style)
        render_chrome(c.node, chrome, c.colors)
        top += chrome["top"]
    top += gap / 2
    end = top + height
    origin = end + c.size * (1 + (2 if c.legend_position == "top" else 0)
                             + (1.1 if c.options.get("y_label") else 0))
    if min(c.width, c.bottom - origin) < c.size * 1.5:
        raise TemplateInputError(
            f"chart plot too short after allocating annotations; {len(rows)} rows, "
            f"need {1.5*c.size:.1f}px for marks, have {c.bottom-origin:.1f}px")
    y = top
    for start, picks, used, row_h in rows:
        x = c.x + (c.w - used) / 2
        for k, (w, lines) in enumerate(picks, start):
            part, i, key, operation, _ = entries[k]
            fill = "#FFFFFF" if key else "#EDF4FA"
            if key:
                a, mid = x + pad, y + row_h / 2
                c.add("path", {"d": f"M {a} {mid} L {a+key-pad} {mid}", "fill": "none",
                               "data-htr-chart-part": "reference-key", "data-htr-chart-index": i,
                               **_rule_style(c, reference_lines[i], i)})
            else:
                c.add("rect", {"x": x, "y": y, "width": w, "height": row_h, "rx": 4,
                               "fill": fill, "stroke": c.colors[1], "stroke-width": 1})
            for j, text in enumerate(lines):
                offset = .35 + 1.5 * (j - (len(lines) - 1) / 2)
                node = c.add("text", {**style, "x": x + (w + key) / 2, "y": y + row_h / 2 + offset * size,
                                      "fill": label_ink(fill), "data-htr-chart-operation": operation,
                                      "data-htr-chart-part": part, "data-htr-chart-index": i})
                if "  " in text:
                    node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                node.text = text
            x += w + gap
        y += row_h + gap
    c.title = c.scenario = None
    c.h -= end - c.y
    c.y, c.top, c.height = end, origin, c.bottom - origin


def plotted_reference_lines(identifier, family, data):
    """Preserve centred statistics across the JSON-number-to-pixel boundary."""
    lines = validate_and_compute_reference_lines(identifier, family, data)
    if family not in {"xy", "samples"} and identifier != "parallel-coordinates":
        return lines
    for i, line in enumerate(lines):
        if line["kind"] not in ("average", "median"):
            continue
        spec = data["reference_lines"][i]
        ref = spec.get("series", 0)
        where = f"chart reference_lines[{i}]"
        values = _series_values(data, ref, family=family, identifier=identifier, where=where)
        exact = list(map(Fraction, values))
        value = sum(exact) / len(exact) if line["kind"] == "average" else statistics.median(exact)
        line["value"] = value
        # On a narrow axis, rounding to tenths can make a central estimate
        # look identical to a different observation, or even out of range.
        lo, hi = min(exact), max(exact)
        rounded = round(value, 1)
        if lo < value < hi and rounded != value and (rounded in exact or not lo < rounded < hi):
            label = spec.get("label", _OPERATIONS[line["kind"]]).strip()
            unit = _series_unit(identifier, family, data, ref, where)
            with localcontext(_ANALYTICS):
                decimal = _as_decimal(value)
                distance = min(abs(value - v) for v in exact if v != value)
                places = max(1, 1 - _as_decimal(distance).adjusted())
                fixed = format(decimal, f".{places}f").rstrip("0").rstrip(".")
                scientific = format(Decimal(fixed).normalize(), "e").replace("e+", "e")
                literal = min(fixed, scientific, key=len)
            line["label"] = f"{label} {literal}" + (f" {unit}" if unit else "")
    return lines


# The converter writes these non-preset pairs as a:custDash. Both widths
# divide their absolute lengths into exact hundred-thousandths, so the
# white edge and the ink have the same gaps even after native conversion.
_DASHES = ("5.4,3.6", "1.8,3.6", "10.8,3.6", "3.6,7.2")
_EDGE_WIDTH = 3.6


def _rule_style(c, line, index):
    from presentation_palette import contrast_ratio
    focus_col = getattr(c, "focus", None) or "#0077C8"
    color = {"focus": focus_col, "accent": focus_col, "risk": c.negative, "muted": "#5A6772"}[line["tone"]]
    # Preserve the requested hue on white, including pale corporate accents.
    while contrast_ratio(color, "#FFFFFF") < 3:
        color = "#" + "".join(f"{int(int(color[i:i+2], 16) * .85):02X}" for i in (1, 3, 5))
    return {"stroke": color, "stroke-width": _EDGE_WIDTH / 2, "stroke-dasharray": _DASHES[index],
            "stroke-linecap": "butt"}


_OPERATIONS = {
    "sum": "总和", "mean": "平均", "min": "最小", "max": "最大", "median": "中位数",
    "spread": "极差", "diff": "差额", "change_pct": "增幅", "cagr": "复合增长率",
    "share": "占比", "ratio": "比值", "r_squared": "决定系数", "average": "均值",
    "target": "目标", "linear_trend": "线性趋势",
}


def _display_key(label):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKC", label).casefold() if ch.isalnum())


def _annotation_source(identifier, data, spec, op, *, single_axis=False):
    """State which observations were used, independently of the author's label."""
    if spec.get("axis") == "x":
        return ""
    if single_axis and identifier == "column-line":
        return ""
    if op == "target" and spec.get("label") and (spec.get("show_value") is False or any(ch.isdigit() for ch in str(spec["label"]))):
        return ""
    names = [row["name"].strip() for row in data.get("series", ())]
    if op == "target" and "series" not in spec and identifier != "column-line":
        return ""
    if identifier == "waterfall":
        return "增量"
    raw = identifier in {"bump", "spine", "population-pyramid", "proportional-stacked-bar", "marimekko", "streamgraph"}
    if len(names) < 2:
        return "原值" if raw else ""
    # Mirror the evaluator's category default. Other operations observe one
    # series unless the caller explicitly requests an aligned category total.
    default_total = "categories" in data and op in ("sum", "cagr", "change_pct", "diff")
    index = spec.get("series", "total" if default_total else 0)
    if index == "total":
        source = "系列合计"
    elif identifier == "column-line":
        # The two series names are already attached to these axes at the
        # legend. Repeating them at each value can crowd out the evidence.
        source = "左轴" if index == 0 else "右轴"
    else:
        source = names[index]
        keys = [_display_key(name) for name in names]
        if keys.count(keys[index]) > 1 or keys[index] == "系列合计":
            source = f"系列{index + 1} {source}"
    return source + (" 原值" if raw else "")


def _annotation_entries(identifier, data, formulas, references, size, *, single_axis=False):
    """Retain repeated requests and distinguish equal-looking labels by meaning."""
    items = [("formula", i, 0., f["op"], data["formulas"][i], f["label"] + ":", f["formatted"])
             for i, f in enumerate(formulas)]
    for i, line in enumerate(references):
        suffix = ""
        if line["kind"] == "linear_trend" and "categories" in data:
            order = "排序后序号" if identifier.startswith("ordered-") else "序号"
            suffix = f"（x 为{order}，从 0 起）"
        items.append(("reference-label", i, 2.7 * size, line["kind"], data["reference_lines"][i],
                      line["label"], suffix))
    keys = [_display_key(spec.get("label", _OPERATIONS[op])) for _, _, _, op, spec, _, _ in items]
    entries = []
    for key, (part, i, swatch, op, spec, body, suffix) in zip(keys, items):
        prefix = [_annotation_source(identifier, data, spec, op, single_axis=single_axis)]
        if keys.count(key) > 1:
            if key != _display_key(_OPERATIONS[op]):
                prefix.append(_OPERATIONS[op])
            if "from" in spec:
                prefix.append(f"{spec['from']}→{spec['to']}")
            if "periods" in spec:
                prefix.append(f"{spec['periods']}期")
            if "category" in spec:
                prefix.append(spec["category"])
        entries.append((part, i, swatch, op, (" · ".join(filter(None, prefix)), body, suffix)))
    # Repetition is intentional input. Even identical values, labels, series
    # and conditions retain separate positions and separate line identities.
    visible = [_display_key(" ".join(parts)) for *_, parts in entries]
    for k, (part, i, swatch, op, parts) in zip(visible, entries):
        if visible.count(k) > 1:
            parts = (f"#{i + 1} {parts[0]}".rstrip(), *parts[1:])
        yield part, i, swatch, op, tuple(filter(None, parts))


def _annotation_rows(entries, available, size, family, gap):
    """Minimise height, then line breaks and squared slack in reading order."""
    from text_measure import measure_text

    def width(text):
        return measure_text(text, size=size, family=family, weight="700")

    variants = []
    for part, index, key, _, split in entries:
        full = " ".join(split)
        if any(ch in full for ch in "\r\n\t"):
            raise TemplateInputError(f"chart {part}[{index}] cannot fit hard breaks inside one analytical label")
        choices = []
        forms = [(full,), split]
        if len(split) == 3:
            forms.extend([(split[0], " ".join(split[1:])), (" ".join(split[:2]), split[2])])
        for lines in dict.fromkeys(forms):
            span = max(map(width, lines)) + 1.2 * size + key
            choices.append((span, lines))
        if min(choices)[0] > available:
            raise TemplateInputError(
                f"chart {part}[{index}] exceeds its allocated container; "
                f"need {min(choices)[0]:.1f}px, have {available:.1f}px")
        # Keep parallel quantities on the same line when the row allows
        # it. The narrowest variant is a fallback for mixed-width labels.
        uniform = [choices[0], choices[-1], choices[min(1, len(choices) - 1)]]
        narrow = [min(p for p in choices if len(p[1]) <= limit) for limit in (2, 3)]
        variants.append(uniform + narrow)
    # Source, author label and numeric result occupy up to three lines.
    # No break inside a value, unit, user label, or regression equation.
    best = [(0., 0, 0., [])]
    for end in range(1, len(entries) + 1):
        options = []
        for start in range(end):
            height, breaks, loss, rows = best[start]
            for picks in zip(*variants[start:end]):
                used = sum(w for w, _ in picks) + gap * (len(picks) - 1)
                if used <= available:
                    extra = sum(len(lines) - 1 for _, lines in picks)
                    h = size * (1.4 + 1.5 * (max(len(lines) for _, lines in picks) - 1)) + 5
                    options.append((height + h + gap, breaks + extra, loss + (available - used) ** 2,
                                    rows + [(start, picks, used, h)]))
        best.append(min(options, key=lambda x: x[:3]))
    return best[-1][0], best[-1][3]


def _line_interval(a, b, bounds):
    """Intersect a parametric segment with a closed rectangle, retaining slope."""
    start, stop = 0, 1
    for p, q, lo, hi in zip(a, b, bounds[:2], bounds[2:]):
        if p == q:
            if not lo <= p <= hi:
                return None
            continue
        left, right = sorted(((lo - p) / (q - p), (hi - p) / (q - p)))
        start, stop = max(start, left), min(stop, right)
        if start >= stop:
            return None
    return start, stop


def _interpolate(a, b, t):
    return tuple(float(p + (q - p) * t) for p, q in zip(a, b))


def _reference_segment(c, i, line, lo, hi, scale_v, horizontal, scale_x, step, grouped):
    if line.get("axis") == "x" and not horizontal:
        val = float(line["value"])
        n_cats = len(c.data.get("categories") or [])
        if step is None or n_cats == 0 or not (-0.5 <= val <= n_cats - 0.5):
            raise TemplateInputError(f"chart reference_lines[{i}]: unsupported reference line outside the plotted axis")
        pos = c.left + step * (val + 0.5)
        return ((pos, c.top), (pos, c.bottom))
    if "value" in line:
        value = line["value"]
        if not Fraction(str(lo)) <= Fraction(str(value)) <= Fraction(str(hi)):
            raise TemplateInputError(f"chart reference_lines[{i}]: unsupported reference line outside the plotted axis")
        pos = scale_v(value)
        return ((pos, c.top), (pos, c.bottom)) if horizontal else ((c.left, pos), (c.right, pos))

    first, last = min(line["xs"]), max(line["xs"])
    if scale_x is None:
        # Grouped bars have a distinct centre for each series. A total still
        # refers to the category centre. Both orientations use display order.
        offset = .5
        series = c.data["reference_lines"][i].get("series", 0)
        if grouped and series != "total":
            offset = .15 + .7 * (series + .5) / len(c.data["series"])
        base = c.top if horizontal else c.left
        scale_x = lambda x: base + step * (x + offset)
    # Keep the prediction and normalisation rational until after clipping.
    # Rounding the fitted y first can cancel the variation at a large offset.
    low, high = Fraction(str(lo)), Fraction(str(hi))
    # bottom - height can miss top by one ULP, which would make an entire
    # horizontal fit disappear. Snap only axis anchors, never predictions.
    edges = (c.left, c.right) if horizontal else (c.bottom, c.top)

    def anchor(value, edge):
        projected = scale_v(value)
        return Fraction(edge if math.isclose(projected, edge, rel_tol=0., abs_tol=1e-9) else projected)

    v0, v1 = anchor(lo, edges[0]), anchor(hi, edges[1])

    def point(x):
        value = predict_ols(line["ols"], x, exact=True)
        v = v0 + (value - low) * (v1 - v0) / (high - low)
        pos = Fraction(scale_x(x))
        return (v, pos) if horizontal else (pos, v)

    a, b = point(first), point(last)
    interval = _line_interval(a, b, tuple(map(Fraction, (c.left, c.top, c.right, c.bottom))))
    if not interval:
        raise TemplateInputError(f"chart reference_lines[{i}] cannot fit the trend inside the observed domain")
    return tuple(_interpolate(a, b, t) for t in interval)


def _label_boxes(c):
    from text_measure import measure_text
    note = []
    for node in c.node:
        if node.tag.endswith("}text"):
            x, y, size = (float(node.get(k)) for k in ("x", "y", "font-size"))
            width = measure_text("".join(node.itertext()), size=size, family=node.get("font-family"),
                                 weight=node.get("font-weight", "400"))
            left = x - width * {"middle": .5, "end": 1}.get(node.get("text-anchor"), 0)
            box = left, y - size, left + width, y + .3 * size
            if node.get("data-htr-chart-part") == "note":
                note.append(box)
            else:
                yield box
    if note:
        # The note is one paragraph. Its internal baselines were computed by
        # measure_text_block. Protect its full envelope against other labels.
        lefts, tops, rights, bottoms = zip(*note)
        yield min(lefts), min(tops), max(rights), max(bottoms)


def check_analytical_labels(c):
    """Recheck the whole chart after the strip has changed its plot capacity."""
    x, y, w, h = map(float, c.node.get("data-pptx-bounds").split())
    active = []
    for left, top, right, bottom in sorted(_label_boxes(c)):
        if min(left - x, top - y, x + w - right, y + h - bottom) < -.1:
            raise TemplateInputError("chart analytical label exceeds its allocated container; use a larger chart")
        active = [box for box in active if box[0] > left + .01]
        if any(min(bottom, end) - max(top, start) > .01 for _, start, end in active):
            raise TemplateInputError("chart labels cannot fit without overlap after allocating annotations")
        active.append((right, top, bottom))


def _reference_obstacles(c):
    """Bound native labels and point markers before drawing dashed overlays."""
    for x, y, u, v in _label_boxes(c):
        yield x - 3, y - 3, u + 3, v + 3
    for node in c.node:
        if node.tag.endswith("}circle"):
            x, y, r = (float(node.get(k)) for k in ("cx", "cy", "r"))
            yield x - r - 1, y - r - 1, x + r + 1, y + r + 1


def _visible_intervals(a, b, obstacles):
    """Subtract the union of protected spans; do not redraw a rule through text."""
    hidden = sorted(t for box in obstacles if (t := _line_interval(a, b, box)))
    start = 0.
    for u, v in hidden:
        if start < u:
            yield start, u
        start = max(v, start)
    if start < 1:
        yield start, 1.


def _same_support(a, b, p, q, index):
    """Project the second rule onto the first. Compare only their common extent."""
    length = math.dist(a, b)
    dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length

    def project(point):
        x, y = point[0] - a[0], point[1] - a[1]
        return x * dx + y * dy, y * dx - x * dy

    (u, left), (v, right) = sorted((project(p), project(q)))
    if max(abs(left), abs(right)) <= 64 * math.ulp(max(map(abs, (*a, *b, *p, *q)))):
        return True
    start, stop = max(0., u), min(length, v)
    if stop - start >= min(length, math.dist(p, q)) / 2:
        # A genuine crossing is allowed. Two almost parallel rules that
        # stay inside one another's white edges cannot be read separately.
        slope = (right - left) / (v - u)
        if max(abs(left + (s - u) * slope) for s in (start, stop)) < _EDGE_WIDTH:
            raise TemplateInputError(f"chart reference_lines[{index}] cannot fit a distinguishable rule at this scale")
    return False


def _support_parts(segments):
    """Split coincident rules at all domain boundaries, including partial trends."""
    group = []
    for i, (a, b) in enumerate(segments):
        group.append(i)
        for j, (p, q) in enumerate(segments[:i]):
            if _same_support(p, q, a, b, i):
                group[i] = group[j]
    for first in dict.fromkeys(group):
        indices = [i for i, g in enumerate(group) if g == first]
        a, b = segments[first]
        axis = 0 if abs(a[0] - b[0]) >= abs(a[1] - b[1]) else 1
        direction = 1 if b[axis] > a[axis] else -1
        ends = sorted((p for i in indices for p in segments[i]), key=lambda p: direction * p[axis])
        for p, q in zip(ends, ends[1:]):
            if math.dist(p, q) < 1:
                continue
            mid = (p[axis] + q[axis]) / 2
            owners = [i for i in indices if (segments[i][0][axis] - mid) * (segments[i][1][axis] - mid) < 0]
            if owners:
                yield p, q, owners


def _ink_parts(a, b, owners, obstacles):
    """Share the unobstructed span without shifting or overpainting a value."""
    length = math.dist(a, b)
    spans = [(u, v) for u, v in _visible_intervals(a, b, obstacles) if (v - u) * length >= 5]
    share = sum(v - u for u, v in spans) / len(owners)
    before = 0.
    for u, v in spans:
        for j, i in enumerate(owners):
            x = max(u, u - before + share * j)
            y = min(v, u - before + share * (j + 1))
            if (y - x) * length >= 1:
                yield i, _interpolate(a, b, x), _interpolate(a, b, y)
        before += v - u


def draw_reference_lines(c, ref_lines, *, horizontal=False, lo=0., hi=1., scale_v=None,
                         scale_x=None, step=None, grouped=False, secondary=None):
    """Use the marks' final affine projection; preserve every label and rule identity."""
    if not ref_lines:
        return
    if scale_v is None:
        raise TemplateInputError("chart reference_lines: unsupported reference line on this chart; select a value axis")
    segments = []
    for i, line in enumerate(ref_lines):
        axis = secondary if line.get("series") == 1 else (lo, hi, scale_v)
        a, b = _reference_segment(c, i, line, *axis, horizontal, scale_x, step, grouped)
        if not all(math.isfinite(v) for v in (*a, *b)):
            raise TemplateInputError("chart axis exceeds the supported numeric range")
        if math.dist(a, b) < 10:
            raise TemplateInputError(f"chart reference_lines[{i}] cannot fit a visible rule in the plotted domain")
        segments.append((a, b))
    obstacles = list(_reference_obstacles(c))
    parts = [part for a, b, owners in _support_parts(segments)
             for part in _ink_parts(a, b, owners, obstacles)]
    for i in range(len(ref_lines)):
        longest = max((math.dist(p, q) for j, p, q in parts if i == j), default=0.)
        if longest < max(10, sum(map(float, _DASHES[i].split(",")))):
            raise TemplateInputError(f"chart reference_lines[{i}] cannot fit a visible segment clear of labels and points")
    for i, (x1, y1), (x2, y2) in parts:
        style = _rule_style(c, ref_lines[i], i)
        c.add("path", {"d": f"M {x1} {y1} L {x2} {y2}", "fill": "none", **style,
                       "data-htr-chart-part": "reference-halo", "data-htr-chart-index": i,
                       "stroke": "#FFFFFF", "stroke-width": _EDGE_WIDTH})
        c.add("line", {"x1": x1, "x2": x2, "y1": y1, "y2": y2,
                       "data-htr-chart-part": "reference-line", "data-htr-chart-index": i,
                       **style})
