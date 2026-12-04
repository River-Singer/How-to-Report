"""think-cell grade analytics, formulas, labels, legends & FT Chinese taxonomy for all 68 FT charts.

Zero fabricated metrics: every formula (sum, mean, median, spread, diff, change_pct,
cagr, share, ratio, OLS linear_trend + R^2) is computed deterministically from caller data.
"""
from __future__ import annotations

from decimal import Decimal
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


def format_number(value, fmt="auto", decimals=None, unit="", signed=False):
    """think-cell grade deterministic number formatting."""
    if isinstance(value, Decimal):
        fval = float(value)
        dval = value
    else:
        fval = float(value)
        dval = Decimal(str(fval))
    sign = "-" if fval < 0 else ("+" if (fval > 0 and (signed or fmt == "signed")) else "")
    abs_f = abs(fval)
    abs_d = dval.copy_abs()

    if fmt == "percent":
        dec = 1 if decimals is None else decimals
        # If caller passes 0..1 ratio or 0..100 already? Keep numeric literal value + % cleanly
        return f"{sign}{abs_f:.{dec}f}%"
    if fmt == "pp":
        dec = 1 if decimals is None else decimals
        s = "-" if fval < 0 else ("+" if fval > 0 else "")
        return f"{s}{abs_f:.{dec}f} pp"
    if fmt == "comma":
        if decimals is not None:
            core = f"{abs_f:,.{decimals}f}"
        elif abs(abs_f - round(abs_f)) < 1e-6:
            core = f"{round(abs_f):,d}"
        else:
            core = f"{abs_f:,.1f}"
        return f"{sign}{core}{(' ' + unit) if unit else ''}"
    if fmt == "currency":
        dec = 0 if (decimals is None and abs(abs_f - round(abs_f)) < 1e-6) else (decimals if decimals is not None else 1)
        prefix = unit if unit in {"¥", "$", "€", "£"} else "¥"
        suffix = f" {unit}" if (unit and unit not in {"¥", "$", "€", "£"}) else ""
        return f"{sign}{prefix}{abs_f:,.{dec}f}{suffix}"

    # auto / signed
    if decimals is not None:
        core = f"{abs_f:.{decimals}f}"
    else:
        core = format(abs_d, "f")
        if "." in core:
            core = core.rstrip("0").rstrip(".")
        if abs_f >= 10000 and "." not in core:
            core = f"{int(core):,d}"
    return f"{sign}{core}{(' ' + unit) if unit else ''}"


def _series_values(data, sref="total", cats=None, family="category"):
    """Extract numeric list for series index or 'total' across categories."""
    if family == "ranges":
        return [float(r.get("value", r.get("close", 0))) for r in data.get("ranges", [])]
    series = data.get("series") or []
    if family == "xy":
        idx = 0 if sref == "total" else sref
        return [float(pt[1]) for pt in series[idx]["points"]]
    if sref == "total":
        n = len(cats) if cats is not None else len(series[0]["values"])
        return [sum(float(s["values"][i]) for s in series) for i in range(n)]
    return [float(v) for v in series[sref]["values"]]


def compute_ols(xs, ys):
    """Exact Ordinary Least Squares y = slope*x + intercept and R^2 from observed pairs."""
    n = len(xs)
    if n < 2:
        raise TemplateInputError("linear_trend requires at least 2 observed points")
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-12:
        raise TemplateInputError("linear_trend requires non-constant x values")
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    syy = sum((y - my) ** 2 for y in ys)
    if syy <= 1e-12:
        r2 = 1.0
    else:
        ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
        r2 = max(0.0, min(1.0, 1.0 - ss_res / syy))
    return {"slope": slope, "intercept": intercept, "r2": r2}


def validate_and_compute_formulas(identifier, family, data):
    """Validate and deterministically compute think-cell analytical formulas."""
    raw = data.get("formulas")
    if raw is None:
        return []
    if not isinstance(raw, list) or not 1 <= len(raw) <= 4:
        raise TemplateInputError("chart formulas: list of 1..4 formula specs required")
    cats = data.get("categories") or []
    cat_idx = {c: i for i, c in enumerate(cats)}
    series = data.get("series") or []
    unit = str(data.get("unit", "")).strip()
    allowed_ops = {"sum", "mean", "median", "min", "max", "spread", "cagr", "change_pct", "diff", "share", "ratio", "r_squared"}
    evaluated = []

    for idx, spec in enumerate(raw):
        where = f"chart formulas[{idx}]"
        if not isinstance(spec, dict) or "op" not in spec or "label" not in spec:
            raise TemplateInputError(f"{where}: requires 'op' and 'label'")
        op = spec["op"]
        if op not in allowed_ops:
            raise TemplateInputError(f"{where}.op: unsupported formula op {op!r}; allowed {sorted(allowed_ops)}")
        label = str(spec["label"]).strip()
        if not label or len(label) > 30:
            raise TemplateInputError(f"{where}.label: nonempty text <= 30 chars required")
        sref = spec.get("series", "total" if (family == "category" and len(series) > 1 and op in {"sum", "cagr", "change_pct", "diff"}) else 0)
        if sref != "total" and (type(sref) is not int or not (0 <= sref < max(1, len(series)))):
            raise TemplateInputError(f"{where}.series: invalid series reference {sref!r}")
        decimals = spec.get("decimals")
        if decimals is not None and (type(decimals) is not int or not 0 <= decimals <= 4):
            raise TemplateInputError(f"{where}.decimals: integer 0..4 required")

        if op == "r_squared":
            if family == "xy":
                s_idx = 0 if sref == "total" else sref
                pts = series[s_idx]["points"]
                xs, ys = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
            elif family == "category":
                ys = _series_values(data, sref, cats, family)
                xs = [float(i) for i in range(len(ys))]
            else:
                raise TemplateInputError(f"{where}: r_squared requires xy or category data")
            ols = compute_ols(xs, ys)
            val = ols["r2"]
            formatted = f"R² = {val:.{2 if decimals is None else decimals}f}"
        elif op in {"sum", "mean", "median", "min", "max", "spread"}:
            vals = _series_values(data, sref, cats, family)
            if not vals:
                raise TemplateInputError(f"{where}: empty data series")
            if op == "sum":
                val = sum(vals)
            elif op == "mean":
                val = sum(vals) / len(vals)
            elif op == "median":
                val = statistics.median(vals)
            elif op == "min":
                val = min(vals)
            elif op == "max":
                val = max(vals)
            else:
                val = max(vals) - min(vals)
            formatted = format_number(val, spec.get("format", "comma"), decimals=decimals if decimals is not None else (1 if op in {"mean", "median"} else None), unit=unit)
        elif op in {"cagr", "change_pct", "diff", "ratio"}:
            if family != "category":
                raise TemplateInputError(f"{where}: {op} requires category data")
            fcat, tcat = spec.get("from"), spec.get("to")
            if fcat not in cat_idx or tcat not in cat_idx or fcat == tcat:
                raise TemplateInputError(f"{where}: {op} requires two distinct existing categories 'from' and 'to'")
            vals = _series_values(data, sref, cats, family)
            v1, v2 = vals[cat_idx[fcat]], vals[cat_idx[tcat]]
            if op == "cagr":
                periods = spec.get("periods")
                if type(periods) is not int or periods < 1:
                    raise TemplateInputError(f"{where}.periods: positive integer required for cagr")
                if v1 <= 0 or v2 <= 0:
                    raise TemplateInputError(f"{where}: cagr requires positive endpoints")
                val = ((v2 / v1) ** (1.0 / periods) - 1.0) * 100.0
                formatted = format_number(val, "percent", decimals=1 if decimals is None else decimals, signed=True)
            elif op == "change_pct":
                if v1 <= 0:
                    raise TemplateInputError(f"{where}: change_pct requires positive start value")
                val = (v2 - v1) * 100.0 / v1
                formatted = format_number(val, "percent", decimals=1 if decimals is None else decimals, signed=True)
            elif op == "ratio":
                if abs(v1) <= 1e-12:
                    raise TemplateInputError(f"{where}: ratio requires nonzero denominator")
                val = v2 / v1
                formatted = f"{val:.{2 if decimals is None else decimals}f}×"
            else:
                val = v2 - v1
                formatted = format_number(val, spec.get("format", "signed"), decimals=decimals, unit=unit, signed=True)
        elif op == "share":
            if family != "category":
                raise TemplateInputError(f"{where}: share requires category data")
            cat = spec.get("category")
            if cat not in cat_idx:
                raise TemplateInputError(f"{where}: share requires existing 'category'")
            vals = _series_values(data, sref, cats, family)
            tot = sum(vals)
            if tot <= 0:
                raise TemplateInputError(f"{where}: share requires positive total")
            val = vals[cat_idx[cat]] * 100.0 / tot
            formatted = format_number(val, "percent", decimals=1 if decimals is None else decimals)

        evaluated.append({"label": label, "op": op, "value": val, "formatted": formatted})
    return evaluated


def validate_and_compute_reference_lines(identifier, family, data):
    """Validate and resolve think-cell target / average / median / OLS linear_trend lines."""
    raw = data.get("reference_lines")
    if raw is None:
        return []
    if not isinstance(raw, list) or not 1 <= len(raw) <= 4:
        raise TemplateInputError("chart reference_lines: list of 1..4 reference lines required")
    cats = data.get("categories") or []
    series = data.get("series") or []
    unit = str(data.get("unit", "")).strip()
    resolved = []

    for idx, line in enumerate(raw):
        where = f"chart reference_lines[{idx}]"
        if not isinstance(line, dict) or line.get("kind") not in {"target", "average", "median", "linear_trend"}:
            raise TemplateInputError(f"{where}.kind: expected 'target', 'average', 'median' or 'linear_trend'")
        kind = line["kind"]
        tone = line.get("tone", "focus" if kind in {"target", "linear_trend"} else "muted")
        if tone not in {"focus", "risk", "muted"}:
            raise TemplateInputError(f"{where}.tone: expected 'focus', 'risk' or 'muted'")

        if kind == "target":
            val = line.get("value")
            if type(val) not in (int, float) or not math.isfinite(val):
                raise TemplateInputError(f"{where}.value: finite number required for target line")
            val = float(val)
            lbl = str(line.get("label", "目标")).strip()
            text = f"{lbl} {format_number(val, 'auto', unit=unit)}"
            resolved.append({"kind": "target", "value": val, "label": text, "tone": tone})
        elif kind in {"average", "median"}:
            sref = line.get("series", 0)
            vals = _series_values(data, sref, cats, family)
            if not vals:
                raise TemplateInputError(f"{where}: no data values available")
            val = (sum(vals) / len(vals)) if kind == "average" else float(statistics.median(vals))
            lbl = str(line.get("label", "均值" if kind == "average" else "中位数")).strip()
            text = f"{lbl} {format_number(val, 'auto', decimals=1, unit=unit)}"
            resolved.append({"kind": kind, "value": val, "label": text, "tone": tone})
        else:
            sref = line.get("series", 0)
            if family == "xy":
                s_idx = 0 if sref == "total" else sref
                pts = series[s_idx]["points"]
                xs, ys = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
            elif family == "category":
                ys = _series_values(data, sref, cats, family)
                xs = [float(i) for i in range(len(ys))]
            else:
                raise TemplateInputError(f"{where}: linear_trend requires xy or category chart")
            ols = compute_ols(xs, ys)
            show_eq = line.get("show_equation", True)
            lbl = str(line.get("label", "")).strip()
            sign_b = "+" if ols["intercept"] >= 0 else "-"
            eq = f"y = {ols['slope']:.2f}x {sign_b} {abs(ols['intercept']):.2f} (R²={ols['r2']:.2f})"
            text = f"{lbl} {eq}".strip() if show_eq else (lbl or f"线性趋势 R²={ols['r2']:.2f}")
            resolved.append({"kind": "linear_trend", "ols": ols, "xs": xs, "label": text, "tone": tone})
    return resolved


def draw_formula_strip(c, formulas):
    """Render think-cell computed formula pills along top band of chart container."""
    if not formulas:
        return
    from text_measure import measure_text
    style = dict(size=max(12, c.size - 1), family=c.style["font_family"], weight="700")
    sz = style["size"]
    pill_h = sz + 10
    gap = 10
    pills = []
    for f in formulas:
        txt = f"{f['label']}: {f['formatted']}"
        tw = measure_text(txt, **style)
        pills.append((txt, tw + 18))
    total_w = sum(w for _, w in pills) + gap * (len(pills) - 1)
    # Place centered or right-aligned cleanly within [c.x + 8, c.x + c.w - 8]
    sx = max(c.x + 8, c.left + (c.width - total_w) / 2)
    if sx + total_w > c.x + c.w - 6:
        sx = c.x + 6
    py = c.top
    accent = c.colors[1] if len(c.colors) > 1 else c.colors[0]
    for txt, pw in pills:
        if sx + pw > c.x + c.w + 1:
            break
        c.add("rect", {"x": sx, "y": py, "width": pw, "height": pill_h, "rx": 4,
                       "fill": "#EDF4FA", "stroke": accent, "stroke-width": 1})
        node = c.add("text", {"x": sx + pw / 2, "y": py + pill_h - 6, "text-anchor": "middle",
                              "font-size": sz, "font-family": c.style["font_family"],
                              "font-weight": "700", "fill": c.colors[0]})
        node.text = txt
        sx += pw + gap
    c.top += pill_h + 10
    c.height = c.bottom - c.top


def draw_reference_lines(c, ref_lines, *, horizontal=False, lo=0.0, hi=1.0, scale_v=None, scale_x=None, x_bounds=None, step=None):
    """Draw dashed target/average/median/linear_trend reference lines with crisp labels."""
    if not ref_lines:
        return
    from text_measure import measure_text
    sz = max(12, c.size - 1)
    style = dict(size=sz, family=c.style["font_family"], weight="700")
    accent = c.colors[1] if len(c.colors) > 1 else "#0077C8"
    risk = c.negative if hasattr(c, "negative") else "#CB333B"

    def _col(tone):
        return risk if tone == "risk" else (accent if tone == "focus" else "#5A6772")

    for rl in ref_lines:
        col = _col(rl["tone"])
        lbl = rl["label"]
        if rl["kind"] == "linear_trend":
            ols = rl["ols"]
            if scale_x is not None and x_bounds is not None:
                x0, x1 = x_bounds
                y0 = ols["slope"] * x0 + ols["intercept"]
                y1 = ols["slope"] * x1 + ols["intercept"]
                # Clamp line endpoints smoothly to plot vertical bounds
                px0, py0 = scale_x(x0), max(c.top, min(c.bottom, scale_v(y0)))
                px1, py1 = scale_x(x1), max(c.top, min(c.bottom, scale_v(y1)))
            else:
                n_pts = len(rl["xs"])
                px0 = c.left + step * 0.5
                px1 = c.left + step * (n_pts - 0.5)
                py0 = max(c.top, min(c.bottom, scale_v(ols["slope"] * 0 + ols["intercept"])))
                py1 = max(c.top, min(c.bottom, scale_v(ols["slope"] * (n_pts - 1) + ols["intercept"])))
            c.add("line", {"x1": px0, "y1": py0, "x2": px1, "y2": py1,
                           "stroke": col, "stroke-width": 2, "stroke-dasharray": "6,4"})
            tw = measure_text(lbl, **style)
            # Place equation pill in the naturally open quadrant opposite the trend slope (zero point overlap!)
            if ols["slope"] >= 0:
                lx = c.left + tw / 2 + 12
                ly = c.top + sz + 10
            else:
                lx = c.right - tw / 2 - 12
                ly = c.top + sz + 10
            c.add("rect", {"x": lx - tw / 2 - 5, "y": ly - sz, "width": tw + 10, "height": sz + 5, "rx": 3,
                           "fill": "#FFFFFF", "stroke": col, "stroke-width": 1})
            tn = c.add("text", {"x": lx, "y": ly - 1, "text-anchor": "middle", "font-size": sz,
                                "font-family": c.style["font_family"], "font-weight": "700", "fill": col})
            tn.text = lbl
            continue

        val = rl["value"]
        if not (lo <= val <= hi):
            continue
        tw = measure_text(lbl, **style)
        if horizontal:
            px = scale_v(val)
            c.add("line", {"x1": px, "y1": c.top, "x2": px, "y2": c.bottom,
                           "stroke": col, "stroke-width": 1.8, "stroke-dasharray": "5,4"})
            lx = min(c.right - tw / 2 - 4, max(c.left + tw / 2 + 4, px))
            c.add("rect", {"x": lx - tw / 2 - 4, "y": c.top - sz - 3, "width": tw + 8, "height": sz + 4, "rx": 3,
                           "fill": "#FFFFFF", "stroke": col, "stroke-width": 0.9})
            tn = c.add("text", {"x": lx, "y": c.top - 4, "text-anchor": "middle", "font-size": sz,
                                "font-family": c.style["font_family"], "font-weight": "700", "fill": col})
            tn.text = lbl
        else:
            py = scale_v(val)
            c.add("line", {"x1": c.left, "y1": py, "x2": c.right, "y2": py,
                           "stroke": col, "stroke-width": 1.8, "stroke-dasharray": "5,4"})
            # Place horizontal reference-line pill on the left edge (open sky above lower initial bars, clear of right direct legends)
            bx = c.left + 8
            by = max(c.top + 2, py - sz - 4)
            c.add("rect", {"x": bx, "y": by, "width": tw + 8, "height": sz + 4, "rx": 3,
                           "fill": "#FFFFFF", "stroke": col, "stroke-width": 0.9})
            tn = c.add("text", {"x": bx + 4, "y": by + sz, "text-anchor": "start", "font-size": sz,
                                "font-family": c.style["font_family"], "font-weight": "700", "fill": col})
            tn.text = lbl
