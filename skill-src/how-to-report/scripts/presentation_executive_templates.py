"""Six High-Frequency Executive Body Page Skeleton Templates (v0.37 Batch 2: 19 -> 25 Page Templates).

Complements the 19 immutable `business-blue-v1` prototype templates with 6 asymmetric, high-ROI
executive body layouts compiled directly into computed PLE layout subtrees (zero fixed slide frames,
full native PowerPoint charts/tables/vectors, orthogonal skin support, >=13px SVG / >=9pt floor):
  1. design.split/chart-left-insight-right  - 64/36 左主图 + 右结构化结论拆解
  2. design.split/asymmetric-1-plus-3       - 左 1 深色锚点主结论 + 右 3 支撑论据行（金字塔骨架）
  3. design.table/annotated-focus           - 左原生可编辑重点表（支持 8 种表皮肤）+ 右侧批注解读栏
  4. design.summary/exec-one-pager          - 顶 KPI 摘要 + 左方案盘面 + 右风险与拍板请求（一页纸）
  5. design.case/before-after-metric        - 改造前后双栏对比 + 底部量化收益 Δ 徽章条
  6. design.timeline/roadmap-banded         - 分轨季度路线图 + 当前期高亮带 + 底部里程碑/风险条
"""
from __future__ import annotations

import copy
from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _tint, text_width
from presentation_ui_styles import render_styled_card_svg, render_tangent_arrowhead_svg
from report_ppt import TemplateInputError


def _esc(text) -> str:
    return _xml_escape(str(text or ""))


def _fit(text, max_w: float, size: float, bold: bool = False) -> str:
    s = str(text or "").strip()
    if text_width(s, size, bold) <= max_w:
        return s
    ell = "…"
    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(s[:mid] + ell, size, bold) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return (s[:lo] + ell) if lo > 0 else ell


def _pal(tokens: dict | None) -> dict:
    color_cfg = (tokens or {}).get("color") or {}
    pal = color_cfg.get("palette") or {}
    roles = pal.get("roles") if isinstance(pal.get("roles"), dict) else {}
    slots = ((tokens or {}).get("theme") or {}).get("slots") or {}
    fonts = ((tokens or {}).get("font") or {}).get("families") or {}

    def _pick(*vals: str | None, fallback: str) -> str:
        for v in vals:
            if isinstance(v, str) and v.startswith("#") and len(v) == 7:
                return v
        return fallback

    accent = _pick(roles.get("secondary"), pal.get("accent"), slots.get("accent2"), fallback="#0077C8")
    risk = _pick(roles.get("danger"), pal.get("risk"), slots.get("accent5"), fallback="#CB333B")
    primary = _pick(roles.get("primary"), slots.get("accent1"), fallback="#333F48")
    ink = _pick(roles.get("text"), roles.get("body"), slots.get("dk1"), fallback="#000000")
    muted = _pick(roles.get("muted"), roles.get("textMuted"), slots.get("dk2"), fallback="#505050")
    border = _pick(roles.get("border"), roles.get("tertiary"), slots.get("lt2"), fallback="#A6BBC8")
    surface = _pick(roles.get("accentSurface"), fallback="#F2F2F2")
    success = _pick(roles.get("success"), slots.get("accent6"), fallback="#84BD00")
    warn = _pick(roles.get("warning"), roles.get("accent"), slots.get("accent4"), fallback="#FFC72C")
    body_font = str(fonts.get("body") or FONT).strip() or FONT
    return {
        "dark": primary,
        "header": primary,
        "ink": ink,
        "muted": muted,
        "border": border,
        "surface": surface,
        "white": "#FFFFFF",
        "accent": accent,
        "accent_soft": _tint(accent, 0.90),
        "risk": risk,
        "risk_soft": _tint(risk, 0.92),
        "warn": warn,
        "warn_soft": _tint(warn, 0.88),
        "success": success,
        "success_soft": _tint(success, 0.88),
        "font": body_font,
    }


def _tone(tone: str, p: dict) -> tuple[str, str]:
    t = str(tone or "").strip().lower()
    if t in {"risk", "danger", "red"}:
        return p["risk"], p["risk_soft"]
    if t in {"warn", "warning", "amber"}:
        return p["warn"], p["warn_soft"]
    if t in {"success", "ok", "green", "positive"}:
        return p["success"], p["success_soft"]
    if t in {"focus", "accent", "primary", "blue"}:
        return p["accent"], p["accent_soft"]
    return p["dark"], p["surface"]


def _svg_node(bid: str, svg: str, w: float, h: float, alt: str, tokens: dict | None = None) -> dict:
    from presentation_ui_blocks import _b_custom_svg
    return _b_custom_svg(bid, {"svg": svg, "alt": alt, "aspect_ratio": round(w / max(1.0, h), 4)}, tokens or {})


def _svg_wrap(w: float, h: float, els: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.0f} {h:.0f}">\n' + "\n".join(els) + "\n</svg>"
    )


def _insight_panel_svg(
    headline: str,
    metric: str,
    insights: list[dict],
    p: dict,
    *,
    w: float = 400.0,
    h: float = 410.0,
    card_style: str = "left_accent_white",
) -> str:
    els = [f'<rect x="0" y="0" width="{w:.0f}" height="{h:.0f}" fill="#FFFFFF"/>']
    y = 4.0
    if headline or metric:
        hero_h = 104.0 if (headline and metric) else 78.0
        els.append(f'<rect x="4" y="{y:.1f}" width="{w - 8:.1f}" height="{hero_h:.1f}" rx="8" fill="{p["header"]}"/>')
        if metric:
            els.append(f'<text x="20" y="{y + 38:.1f}" font-family="{p["font"]}" font-size="24" font-weight="700" fill="#FFFFFF">{_esc(_fit(metric, w - 40, 24, True))}</text>')
        if headline:
            hy = y + (74.0 if metric else 44.0)
            els.append(f'<text x="20" y="{hy:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="#E2E8F0">{_esc(_fit(headline, w - 40, 14, True))}</text>')
        y += hero_h + 14.0

    items = insights[:3]
    avail = max(120.0, h - y - 6.0)
    gap = 12.0
    ch = round((avail - gap * max(0, len(items) - 1)) / max(1, len(items)), 1)
    for idx, it in enumerate(items):
        obj = it if isinstance(it, dict) else {"title": str(it)}
        col, soft = _tone(obj.get("tone") or ("accent" if idx == 0 else "neutral"), p)
        is_f = (idx == 0) or str(obj.get("tone") or "").lower() in {"risk", "focus", "accent", "success"}
        els.extend(render_styled_card_svg(
            4.0, y, w - 8.0, ch,
            style_variant=card_style, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=7, is_focal=is_f,
        ))
        hdr_ink = "#FFFFFF" if card_style == "dark_header_body" else (col if is_f else p["ink"])
        ty = y + (19.0 if card_style == "dark_header_body" else 28.0)
        els.append(f'<text x="20" y="{ty:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(_fit(obj.get("title") or "", w - 40, 14, True))}</text>')
        det = str(obj.get("detail") or obj.get("text") or "").strip()
        if det:
            els.append(f'<text x="20" y="{min(y + ch - 14.0, ty + 28.0):.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(det, w - 40, 13))}</text>')
        y += ch + gap
    return _svg_wrap(w, h, els)


# ============================================================================
# Compilers for the 6 Executive Body Page Templates
# ============================================================================

def _compile_chart_left_insight_right(bid: str, content: dict, tokens: dict) -> dict:
    from presentation_ui_blocks import _b_ft_chart

    chart_spec = content.get("chart")
    insights = content.get("insights")
    if not isinstance(chart_spec, dict) or not chart_spec.get("asset"):
        raise TemplateInputError(f"{bid}: design.split/chart-left-insight-right requires content.chart with 'asset'")
    if not isinstance(insights, list) or not 1 <= len(insights) <= 3:
        raise TemplateInputError(f"{bid}: design.split/chart-left-insight-right requires 1..3 content.insights")

    p = _pal(tokens)
    c_spec = copy.deepcopy(chart_spec)
    c_spec.setdefault("block", "ft_chart")
    if "data" not in c_spec and ("categories" in c_spec or "series" in c_spec or "items" in c_spec):
        data_keys = ("categories", "series", "items", "points", "values", "rows", "links", "nodes")
        c_spec["data"] = {k: c_spec.pop(k) for k in data_keys if k in c_spec}
        opt_keys = ("highlight_categories", "legend_position", "show_values", "chart_style", "unit", "reference_lines")
        opts = dict(c_spec.get("options") or {})
        for ok in opt_keys:
            if ok in c_spec:
                opts[ok] = c_spec.pop(ok)
        if opts:
            c_spec["options"] = opts
    left_node = _b_ft_chart(f"{bid}--chart", c_spec, tokens)
    left_node["grow"] = 1.75
    left_node["basis"] = 0

    card_style = str(content.get("card_style") or content.get("style_variant") or "left_accent_white")
    r_svg = _insight_panel_svg(
        str(content.get("headline") or ""),
        str(content.get("metric") or ""),
        insights,
        p,
        w=400.0,
        h=410.0,
        card_style=card_style,
    )
    right_node = _svg_node(f"{bid}--insights", r_svg, 400.0, 410.0, "右侧核心结论与洞察拆解")
    right_node["grow"] = 1.0
    right_node["basis"] = 0
    return {"id": bid, "type": "row", "gap": 18, "align": "stretch", "children": [left_node, right_node]}


def _compile_asymmetric_1_plus_3(bid: str, content: dict, tokens: dict) -> dict:
    anchor = content.get("anchor")
    items = content.get("items")
    if not isinstance(anchor, dict) or not str(anchor.get("headline") or "").strip():
        raise TemplateInputError(f"{bid}: design.split/asymmetric-1-plus-3 requires content.anchor.headline")
    if not isinstance(items, list) or not 2 <= len(items) <= 4:
        raise TemplateInputError(f"{bid}: design.split/asymmetric-1-plus-3 requires 2..4 content.items")

    p = _pal(tokens)
    card_style = str(content.get("card_style") or content.get("style_variant") or "left_accent_white")
    W, H = 1120.0, 410.0
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    ax, ay, aw, ah = 12.0, 12.0, 368.0, H - 24.0
    els.append(f'<rect x="{ax:.1f}" y="{ay:.1f}" width="{aw:.1f}" height="{ah:.1f}" rx="10" fill="{p["header"]}"/>')
    els.append(f'<rect x="{ax:.1f}" y="{ay:.1f}" width="{aw:.1f}" height="6" rx="3" fill="{p["accent"]}"/>')
    kicker = str(anchor.get("kicker") or "核心主论断").strip()
    metric = str(anchor.get("metric") or "").strip()
    headline = str(anchor.get("headline") or "").strip()
    summary = str(anchor.get("summary") or "").strip()
    els.append(f'<text x="{ax + 24:.1f}" y="{ay + 42:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="#93C5FD">{_esc(_fit(kicker, aw - 48, 13.5, True))}</text>')
    ty = ay + 84.0
    if metric:
        els.append(f'<text x="{ax + 24:.1f}" y="{ty + 14:.1f}" font-family="{p["font"]}" font-size="34" font-weight="700" fill="#FFFFFF">{_esc(_fit(metric, aw - 48, 34, True))}</text>')
        ty += 62.0
    els.append(f'<text x="{ax + 24:.1f}" y="{ty + 8:.1f}" font-family="{p["font"]}" font-size="19" font-weight="700" fill="#FFFFFF">{_esc(_fit(headline, aw - 48, 19, True))}</text>')
    if summary:
        els.append(f'<text x="{ax + 24:.1f}" y="{ty + 48:.1f}" font-family="{p["font"]}" font-size="13.5" fill="#CBD5E1">{_esc(_fit(summary, aw - 48, 13.5))}</text>')

    rx = ax + aw + 46.0
    rw = W - rx - 12.0
    gap = 14.0
    n = len(items)
    rh = round((ah - gap * (n - 1)) / n, 1)
    bus_x = round(ax + aw + 22.0, 1)
    cy_list: list[float] = []
    ry = ay
    for i, it in enumerate(items):
        col, soft = _tone(it.get("tone") or ("accent" if i == 0 else "neutral"), p)
        is_f = (i == 0) or str(it.get("tone") or "").lower() in {"risk", "focus", "accent", "success"}
        els.extend(render_styled_card_svg(
            rx, ry, rw, rh,
            style_variant=card_style, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=is_f,
        ))
        rcy = round(ry + rh * 0.5, 1)
        cy_list.append(rcy)
        els.append(f'<circle cx="{rx + 28:.1f}" cy="{rcy:.1f}" r="14" fill="{col if is_f else p["surface"]}" stroke="{col}" stroke-width="1.4"/>')
        els.append(f'<text x="{rx + 28:.1f}" y="{rcy + 5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{"#FFFFFF" if is_f else col}">0{i + 1}</text>')
        tag = str(it.get("tag") or "").strip()
        tag_w = min(130.0, max(58.0, text_width(tag, 13, True) + 20.0)) if tag else 0.0
        title_w = rw - 72.0 - (tag_w + 12.0 if tag else 0.0)
        hdr_ink = "#FFFFFF" if card_style == "dark_header_body" else (col if is_f else p["ink"])
        els.append(f'<text x="{rx + 56:.1f}" y="{ry + (20.0 if card_style == "dark_header_body" else rh * 0.42):.1f}" font-family="{p["font"]}" font-size="15" font-weight="700" fill="{hdr_ink}">{_esc(_fit(it.get("title") or "", title_w, 15, True))}</text>')
        det = str(it.get("detail") or "").strip()
        if det:
            els.append(f'<text x="{rx + 56:.1f}" y="{ry + rh - 18.0:.1f}" font-family="{p["font"]}" font-size="13.5" fill="{p["muted"]}">{_esc(_fit(det, rw - 76, 13.5))}</text>')
        if tag:
            tx = rx + rw - tag_w - 14.0
            ty_p = ry + 14.0
            els.append(f'<rect x="{tx:.1f}" y="{ty_p:.1f}" width="{tag_w:.1f}" height="24" rx="12" fill="{soft}" stroke="{col}" stroke-width="1.0"/>')
            els.append(f'<text x="{tx + tag_w * 0.5:.1f}" y="{ty_p + 16.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(_fit(tag, tag_w - 12, 13, True))}</text>')
        ry += rh + gap

    # Clean orthogonal bus connector from left anchor -> right evidence rows
    mid_y = round(ay + ah * 0.5, 1)
    els.append(f'<line x1="{ax + aw:.1f}" y1="{mid_y:.1f}" x2="{bus_x:.1f}" y2="{mid_y:.1f}" stroke="{p["dark"]}" stroke-width="1.8"/>')
    els.append(f'<line x1="{bus_x:.1f}" y1="{cy_list[0]:.1f}" x2="{bus_x:.1f}" y2="{cy_list[-1]:.1f}" stroke="{p["dark"]}" stroke-width="1.8"/>')
    for rcy in cy_list:
        els.append(f'<line x1="{bus_x:.1f}" y1="{rcy:.1f}" x2="{rx - 8:.1f}" y2="{rcy:.1f}" stroke="{p["accent"]}" stroke-width="1.8"/>')
        poly, _ = render_tangent_arrowhead_svg((rx, rcy), (1.0, 0.0), color=p["accent"], arrow_size=7.0, anchor="tip")
        els.append(poly)

    return _svg_node(bid, _svg_wrap(W, H, els), W, H, "左一锚点主结论加右三论据金字塔骨架")


def _compile_table_annotated_focus(bid: str, content: dict, tokens: dict) -> dict:
    from presentation_ui_blocks import _b_evidence_table

    columns = content.get("columns")
    rows = content.get("rows")
    annotations = content.get("annotations")
    if not isinstance(columns, list) or not isinstance(rows, list) or not rows:
        raise TemplateInputError(f"{bid}: design.table/annotated-focus requires content.columns and non-empty content.rows")
    if not isinstance(annotations, list) or not 1 <= len(annotations) <= 3:
        raise TemplateInputError(f"{bid}: design.table/annotated-focus requires 1..3 content.annotations")

    p = _pal(tokens)
    tbl_spec = {
        "columns": columns,
        "rows": rows,
        "table_style": content.get("table_style") or "bottom_rule_white",
        "highlight_column": content.get("highlight_column"),
        "heading": content.get("table_heading"),
    }
    left_tbl = _b_evidence_table(f"{bid}--table", tbl_spec, tokens)
    left_tbl["grow"] = 1.75
    left_tbl["basis"] = 0

    card_style = str(content.get("card_style") or "left_accent_white")
    r_svg = _insight_panel_svg(
        str(content.get("focus_headline") or "重点核对与批注"),
        str(content.get("focus_metric") or ""),
        annotations,
        p,
        w=390.0,
        h=410.0,
        card_style=card_style,
    )
    right_notes = _svg_node(f"{bid}--notes", r_svg, 390.0, 410.0, "右侧表格重点批注解读")
    right_notes["grow"] = 1.0
    right_notes["basis"] = 0
    return {"id": bid, "type": "row", "gap": 18, "align": "stretch", "children": [left_tbl, right_notes]}


def _compile_exec_one_pager(bid: str, content: dict, tokens: dict) -> dict:
    kpis = content.get("kpis")
    summary_points = content.get("summary_points")
    ask_items = content.get("ask_items")
    if not isinstance(kpis, list) or not 2 <= len(kpis) <= 4:
        raise TemplateInputError(f"{bid}: design.summary/exec-one-pager requires 2..4 content.kpis")
    if not isinstance(summary_points, list) or not 2 <= len(summary_points) <= 4:
        raise TemplateInputError(f"{bid}: design.summary/exec-one-pager requires 2..4 content.summary_points")
    if not isinstance(ask_items, list) or not 1 <= len(ask_items) <= 3:
        raise TemplateInputError(f"{bid}: design.summary/exec-one-pager requires 1..3 content.ask_items")

    p = _pal(tokens)
    card_style = str(content.get("card_style") or "top_accent_white")
    W, H = 1120.0, 415.0
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    # Top KPI strip
    n_k = len(kpis)
    gap_k = 14.0
    kw = round((W - 24.0 - gap_k * (n_k - 1)) / n_k, 1)
    kh = 104.0
    kx = 12.0
    for kp in kpis:
        hi = bool(kp.get("highlight"))
        col = p["accent"] if hi else p["dark"]
        soft = p["accent_soft"] if hi else p["surface"]
        els.extend(render_styled_card_svg(
            kx, 8.0, kw, kh,
            style_variant=card_style, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=7, is_focal=hi,
        ))
        els.append(f'<text x="{kx + 16:.1f}" y="34" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(_fit(kp.get("label") or "", kw - 32, 13, True))}</text>')
        val = f'{kp.get("value", "")}{kp.get("unit", "")}'
        els.append(f'<text x="{kx + 16:.1f}" y="74" font-family="{p["font"]}" font-size="25" font-weight="700" fill="{col if hi else p["ink"]}">{_esc(_fit(val, kw - 32, 25, True))}</text>')
        sub = str(kp.get("subtitle") or "").strip()
        if sub:
            els.append(f'<text x="{kx + 16:.1f}" y="98" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(sub, kw - 32, 13))}</text>')
        kx += kw + gap_k

    # Bottom dual panel: Left core summary (54%) + Right decision ask / risk (46%)
    by = 128.0
    bh = H - by - 10.0
    lw = round((W - 40.0) * 0.54, 1)
    rw = W - 40.0 - lw
    rx = 12.0 + lw + 16.0

    # Left panel
    els.append(f'<rect x="12" y="{by:.1f}" width="{lw:.1f}" height="{bh:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.3"/>')
    els.append(f'<text x="30" y="{by + 34:.1f}" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(content.get("summary_title") or "方案要点与关键判断", lw - 36, 15.5, True))}</text>')
    py = by + 68.0
    p_step = min(54.0, max(36.0, (bh - 78.0) / len(summary_points)))
    for i, sp in enumerate(summary_points):
        stxt = sp.get("text", str(sp)) if isinstance(sp, dict) else str(sp)
        els.append(f'<circle cx="36" cy="{py - 4:.1f}" r="10" fill="{p["white"]}" stroke="{p["dark"]}" stroke-width="1.2"/>')
        els.append(f'<text x="36" y="{py + 1:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["dark"]}">{i + 1}</text>')
        els.append(f'<text x="56" y="{py + 1:.1f}" font-family="{p["font"]}" font-size="13.5" fill="{p["ink"]}">{_esc(_fit(stxt, lw - 74, 13.5))}</text>')
        py += p_step

    # Right focal ask panel
    els.append(f'<rect x="{rx:.1f}" y="{by:.1f}" width="{rw:.1f}" height="{bh:.1f}" rx="8" fill="#FFFFFF" stroke="{p["accent"]}" stroke-width="2.0"/>')
    els.append(f'<rect x="{rx:.1f}" y="{by:.1f}" width="{rw:.1f}" height="6" rx="3" fill="{p["accent"]}"/>')
    els.append(f'<text x="{rx + 20:.1f}" y="{by + 36:.1f}" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["accent"]}">{_esc(_fit(content.get("ask_title") or "需拍板事项与风险边界", rw - 40, 15.5, True))}</text>')
    ay = by + 64.0
    a_step = min(68.0, max(48.0, (bh - 78.0) / len(ask_items)))
    for it in ask_items:
        obj = it if isinstance(it, dict) else {"title": str(it)}
        col, soft = _tone(obj.get("tone") or "focus", p)
        els.append(f'<rect x="{rx + 16:.1f}" y="{ay:.1f}" width="{rw - 32:.1f}" height="{a_step - 10:.1f}" rx="6" fill="{soft}" stroke="{col}" stroke-width="1.2"/>')
        els.append(f'<text x="{rx + 28:.1f}" y="{ay + 24:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(obj.get("title") or "", rw - 56, 13.5, True))}</text>')
        det = str(obj.get("detail") or obj.get("owner") or "").strip()
        if det:
            els.append(f'<text x="{rx + 28:.1f}" y="{ay + 44:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(det, rw - 56, 13))}</text>')
        ay += a_step

    return _svg_node(bid, _svg_wrap(W, H, els), W, H, "高管一页纸决策摘要模板")


def _compile_before_after_metric(bid: str, content: dict, tokens: dict) -> dict:
    before = content.get("before")
    after = content.get("after")
    impacts = content.get("impacts")
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise TemplateInputError(f"{bid}: design.case/before-after-metric requires content.before and content.after")
    if not isinstance(impacts, list) or not 2 <= len(impacts) <= 4:
        raise TemplateInputError(f"{bid}: design.case/before-after-metric requires 2..4 content.impacts")

    p = _pal(tokens)
    W, H = 1120.0, 415.0
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    top_h = 266.0
    cw = 508.0
    lx, rx = 12.0, W - 12.0 - cw
    # Left Before card
    els.append(f'<rect x="{lx:.1f}" y="10" width="{cw:.1f}" height="{top_h:.1f}" rx="8" fill="{p["risk_soft"]}" stroke="{p["risk"]}" stroke-width="1.6"/>')
    els.append(f'<text x="{lx + 20:.1f}" y="42" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["risk"]}">{_esc(_fit(before.get("title") or "改造前 · 核心痛点", cw - 40, 15.5, True))}</text>')
    by = 78.0
    for pt in (before.get("points") or [])[:4]:
        els.append(f'<text x="{lx + 22:.1f}" y="{by:.1f}" font-family="{p["font"]}" font-size="13.5" fill="{p["ink"]}">{_esc(_fit("· " + str(pt), cw - 44, 13.5))}</text>')
        by += 44.0

    # Center bold arrow
    ax1, ax2, acy = lx + cw + 14.0, rx - 14.0, 10.0 + top_h * 0.5
    els.append(f'<line x1="{ax1:.1f}" y1="{acy:.1f}" x2="{ax2 - 12:.1f}" y2="{acy:.1f}" stroke="{p["accent"]}" stroke-width="3.6"/>')
    poly, _ = render_tangent_arrowhead_svg((ax2, acy), (1.0, 0.0), color=p["accent"], arrow_size=11.0, anchor="tip")
    els.append(poly)

    # Right After card
    els.append(f'<rect x="{rx:.1f}" y="10" width="{cw:.1f}" height="{top_h:.1f}" rx="8" fill="#FFFFFF" stroke="{p["accent"]}" stroke-width="2.0"/>')
    els.append(f'<rect x="{rx:.1f}" y="10" width="{cw:.1f}" height="6" rx="3" fill="{p["accent"]}"/>')
    els.append(f'<text x="{rx + 20:.1f}" y="44" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["accent"]}">{_esc(_fit(after.get("title") or "改造后 · 目标状态", cw - 40, 15.5, True))}</text>')
    ay = 78.0
    for pt in (after.get("points") or [])[:4]:
        els.append(f'<text x="{rx + 22:.1f}" y="{ay:.1f}" font-family="{p["font"]}" font-size="13.5" fill="{p["ink"]}">{_esc(_fit("· " + str(pt), cw - 44, 13.5))}</text>')
        ay += 44.0

    # Bottom quantified Δ impact strip
    iy = 294.0
    ih = H - iy - 10.0
    gap = 14.0
    n_i = len(impacts)
    iw = round((W - 24.0 - gap * (n_i - 1)) / n_i, 1)
    ix = 12.0
    for imp in impacts:
        col, soft = _tone(imp.get("tone") or "success", p)
        els.append(f'<rect x="{ix:.1f}" y="{iy:.1f}" width="{iw:.1f}" height="{ih:.1f}" rx="8" fill="{soft}" stroke="{col}" stroke-width="1.4"/>')
        els.append(f'<text x="{ix + 16:.1f}" y="{iy + 30:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(_fit(imp.get("label") or "", iw - 32, 13, True))}</text>')
        els.append(f'<text x="{ix + 16:.1f}" y="{iy + 68:.1f}" font-family="{p["font"]}" font-size="25" font-weight="700" fill="{col}">{_esc(_fit(imp.get("delta") or "", iw - 32, 25, True))}</text>')
        det = str(imp.get("detail") or "").strip()
        if det:
            els.append(f'<text x="{ix + 16:.1f}" y="{iy + 94:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(det, iw - 32, 13))}</text>')
        ix += iw + gap

    return _svg_node(bid, _svg_wrap(W, H, els), W, H, "改造前后对比与量化收益徽章条模板")


def _compile_roadmap_banded(bid: str, content: dict, tokens: dict) -> dict:
    periods = content.get("periods")
    tracks = content.get("tracks")
    if not isinstance(periods, list) or not 3 <= len(periods) <= 6:
        raise TemplateInputError(f"{bid}: design.timeline/roadmap-banded requires 3..6 content.periods")
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 4:
        raise TemplateInputError(f"{bid}: design.timeline/roadmap-banded requires 2..4 content.tracks")

    p = _pal(tokens)
    W, H = 1120.0, 415.0
    risk_note = str(content.get("risk_strip") or "").strip()
    risk_h = 38.0 if risk_note else 0.0
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    label_w = 190.0
    hdr_h = 42.0
    n_p = len(periods)
    col_w = (W - 24.0 - label_w) / n_p
    cur_p = content.get("current_period")
    body_top = 10.0 + hdr_h
    body_h = H - body_top - risk_h - (18.0 if risk_note else 10.0)
    row_h = body_h / len(tracks)

    # Current-period vertical highlight band
    for idx, per in enumerate(periods):
        px = 12.0 + label_w + idx * col_w
        if cur_p is not None and (str(per) == str(cur_p) or idx == cur_p):
            els.append(f'<rect x="{px:.1f}" y="{body_top:.1f}" width="{col_w:.1f}" height="{body_h:.1f}" fill="{p["accent_soft"]}" fill-opacity="0.55"/>')
        els.append(f'<rect x="{px:.1f}" y="10" width="{col_w:.1f}" height="{hdr_h:.1f}" fill="{p["header"]}" stroke="#FFFFFF" stroke-width="1"/>')
        els.append(f'<text x="{px + col_w * 0.5:.1f}" y="36" text-anchor="middle" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(per), col_w - 12, 13.5, True))}</text>')
        els.append(f'<line x1="{px:.1f}" y1="{body_top:.1f}" x2="{px:.1f}" y2="{body_top + body_h:.1f}" stroke="{p["border"]}" stroke-width="1.0" stroke-dasharray="4 4"/>')

    els.append(f'<rect x="12" y="10" width="{label_w:.1f}" height="{hdr_h:.1f}" fill="{p["dark"]}"/>')
    els.append(f'<text x="24" y="36" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="#FFFFFF">工作流轨道</text>')

    for r_idx, tr in enumerate(tracks):
        ry = body_top + r_idx * row_h
        bg = "#FFFFFF" if r_idx % 2 == 0 else p["surface"]
        els.append(f'<rect x="12" y="{ry:.1f}" width="{W - 24:.1f}" height="{row_h:.1f}" fill="{bg}" fill-opacity="0.55" stroke="{p["border"]}" stroke-width="1.0"/>')
        els.append(f'<text x="24" y="{ry + row_h * 0.44:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{p["ink"]}">{_esc(_fit(tr.get("name") or "", label_w - 22, 14, True))}</text>')
        owner = str(tr.get("owner") or "").strip()
        if owner:
            els.append(f'<text x="24" y="{ry + row_h * 0.72:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(owner, label_w - 22, 13))}</text>')
        for bar in (tr.get("bars") or []):
            sc = max(0, min(n_p - 1, int(bar.get("start_col", 0))))
            sp = max(1, min(n_p - sc, int(bar.get("span", 1))))
            bx = 12.0 + label_w + sc * col_w + 8.0
            bw = sp * col_w - 16.0
            bh = min(44.0, row_h - 22.0)
            by = ry + (row_h - bh) * 0.5
            col, soft = _tone(bar.get("tone") or "accent", p)
            is_hi = str(bar.get("tone") or "accent").lower() in {"accent", "focus", "primary", "risk"}
            els.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="6" fill="{col if is_hi else soft}" stroke="{col}" stroke-width="1.4"/>')
            els.append(f'<text x="{bx + 12:.1f}" y="{by + bh * 0.5 + 5:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{"#FFFFFF" if is_hi else p["ink"]}">{_esc(_fit(bar.get("label") or "", bw - 22, 13, True))}</text>')

    if risk_note:
        ny = H - risk_h - 4.0
        els.append(f'<rect x="12" y="{ny:.1f}" width="{W - 24:.1f}" height="{risk_h:.1f}" rx="6" fill="{p["warn_soft"]}" stroke="{p["warn"]}" stroke-width="1.3"/>')
        els.append(f'<text x="26" y="{ny + 24:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(risk_note, W - 52, 13, True))}</text>')

    return _svg_node(bid, _svg_wrap(W, H, els), W, H, "分轨季度路线图整页模板")


EXECUTIVE_PAGE_TEMPLATES: dict[str, dict] = {
    "design.split/chart-left-insight-right": {
        "id": "design.split/chart-left-insight-right",
        "family": "split",
        "variant": "chart-left-insight-right",
        "label": "左图右结论 · 65/35 黄金双栏（design.split/chart-left-insight-right）",
        "purpose": "左侧呈现高信噪比 FT 数据图，右侧承载大字核心结论与 2–3 条结构化洞察拆解",
        "relations": ["chart-and-insight", "asymmetric-split"],
        "compiler": _compile_chart_left_insight_right,
        "example": {
            "id": "tpl-clir", "block": "template_design", "design": "design.split/chart-left-insight-right",
            "content": {
                "headline": "高算力占池占比 68% 为唯一主矛盾", "metric": "3.2× 超额",
                "chart": {"asset": "chart.ordered-bar", "data": {"categories": ["高算力", "多维表", "AI员工", "常规功能"], "series": [{"name": "月均点数", "values": [3200, 1450, 980, 420]}], "unit": "点/人/月"}, "options": {"highlight_categories": ["高算力"], "show_values": True}},
                "insights": [
                    {"title": "头部挤占失控", "detail": "前 8% 高算力用户消耗 68% 企业池", "tone": "risk"},
                    {"title": "其余业务整体平稳", "detail": "常规文档与妙计使用波动 < 5%", "tone": "neutral"},
                    {"title": "1K 封顶可立降 45%", "detail": "临时包次月回收防长期占池", "tone": "focus"},
                ],
            },
        },
    },
    "design.split/asymmetric-1-plus-3": {
        "id": "design.split/asymmetric-1-plus-3",
        "family": "split",
        "variant": "asymmetric-1-plus-3",
        "label": "左 1 锚点结论 + 右 3 支撑论据（design.split/asymmetric-1-plus-3）",
        "purpose": "经典金字塔论证页骨架：左 35% 深色强调主论断，右 65% 正交总线展开 2–4 条编号论据",
        "relations": ["pyramid-argument", "claim-evidence"],
        "compiler": _compile_asymmetric_1_plus_3,
        "example": {
            "id": "tpl-1p3", "block": "template_design", "design": "design.split/asymmetric-1-plus-3",
            "content": {
                "anchor": {"kicker": "核心建议", "metric": "降本 45%", "headline": "实施分级封顶与统一审批", "summary": "两周内恢复企业额度池安全冗余"},
                "items": [
                    {"title": "规则锚定：普通员工 1,000 点硬封顶", "detail": "阻断高频无序消耗，保留 EXCOM 与基础普惠不限量", "tag": "立即执行", "tone": "focus"},
                    {"title": "分流闭环：四类情形走对应审批轨", "detail": "临时包次月自动回收，D 类扩容由 IT+财+采三方共审", "tag": "制度化", "tone": "neutral"},
                    {"title": "风险兜底：季末复核回收永久提额", "detail": "解决长期空占额度问题，避免年底池枯竭", "tag": "待补齐", "tone": "warn"},
                ],
            },
        },
    },
    "design.table/annotated-focus": {
        "id": "design.table/annotated-focus",
        "family": "table",
        "variant": "annotated-focus",
        "label": "重点表格 + 右侧批注解读（design.table/annotated-focus）",
        "purpose": "左侧原生可编辑 PowerPoint 表格（支持 8 种表皮肤），右侧同步给出重点行批注与判断",
        "relations": ["annotated-table", "lookup-with-insight"],
        "compiler": _compile_table_annotated_focus,
        "example": {
            "id": "tpl-taf", "block": "template_design", "design": "design.table/annotated-focus",
            "content": {
                "table_style": "bottom_rule_white",
                "columns": ["类别", "触发条件", "核发额度", "审批路径"],
                "rows": [["A 临时活动", "专项冲刺", "3K/5K/10K", "治理组"], ["B 持续增长", "连 2 月 >80%", "永久调高", "治理组"], ["C AI 员工", "新增岗位", "5,000 点/个", "治理组+ROI"], ["D 池不足", "企业池触顶", "增购套餐", "IT+财+采"]],
                "focus_headline": "审批分层关键边界", "focus_metric": "4 类分流",
                "annotations": [
                    {"title": "A 类自动回收最关键", "detail": "仅当月有效，防止临时包固化为长期占用", "tone": "focus"},
                    {"title": "D 类必须三方共审", "detail": "涉及现金预算支出，需 IT+财务+采购联签", "tone": "risk"},
                ],
            },
        },
    },
    "design.summary/exec-one-pager": {
        "id": "design.summary/exec-one-pager",
        "family": "summary",
        "variant": "exec-one-pager",
        "label": "高管一页纸决策摘要（design.summary/exec-one-pager）",
        "purpose": "顶 KPI 摘要 + 左方案盘面 + 右需拍板事项与风险边界，一页内完成立项或例会决策",
        "relations": ["executive-summary", "one-pager"],
        "compiler": _compile_exec_one_pager,
        "example": {
            "id": "tpl-eop", "block": "template_design", "design": "design.summary/exec-one-pager",
            "content": {
                "kpis": [
                    {"label": "当前占池比例", "value": "68%", "subtitle": "高算力无封顶", "highlight": True},
                    {"label": "目标压降幅度", "value": "-45%", "subtitle": "两周内见效"},
                    {"label": "待决分岔项", "value": "2 项", "subtitle": "入口与复核周期"},
                ],
                "summary_title": "核心方案要点",
                "summary_points": ["普通员工高算力统一实施 1,000 点/人/月硬封顶", "四类超额申请按临时/永久/AI员工/扩容分级分流", "审批表单按企业飞书审批规范原样固化上线"],
                "ask_title": "今日需拍板 2 项边界",
                "ask_items": [
                    {"title": "拍板 1：统一审批入口选飞书审批（取代 ITSM）", "detail": "责任方：IT 治理组 · 本周内定稿", "tone": "focus"},
                    {"title": "拍板 2：设定永久提额按季末复核回收", "detail": "防止离岗或项目结束后额度长期闲置", "tone": "risk"},
                ],
            },
        },
    },
    "design.case/before-after-metric": {
        "id": "design.case/before-after-metric",
        "family": "case",
        "variant": "before-after-metric",
        "label": "改造前后对比 + 量化收益 Δ 徽章条（design.case/before-after-metric）",
        "purpose": "直观对比改造前痛点与改造后机制，底部用 2–4 枚量化 Δ 徽章收束收益证据",
        "relations": ["before-after", "transformation-impact"],
        "compiler": _compile_before_after_metric,
        "example": {
            "id": "tpl-bam", "block": "template_design", "design": "design.case/before-after-metric",
            "content": {
                "before": {"title": "改造前 · 无序占池与多头审批", "points": ["普通员工高算力无封顶，单月挤占企业池 68%", "ITSM 与线下邮件并存，平均审批周期 5 个工作日", "临时提额缺少自动回收机制，年底频发池枯竭"]},
                "after": {"title": "改造后 · 分级封顶与统一闭环", "points": ["普通员工 1,000 点硬封顶，四类分级按轨处置", "统一飞书审批表单，常规 3 工作日 / 紧急 24h", "临时包次月自动回收，永久提额按季末复核"]},
                "impacts": [
                    {"label": "无序消耗压降", "delta": "-45%", "detail": "两周内恢复池冗余", "tone": "success"},
                    {"label": "审批时效提速", "delta": "-60%", "detail": "紧急场景 24h 内办结", "tone": "focus"},
                    {"label": "闲置额度回收", "delta": "100%", "detail": "临时包次月自动清零", "tone": "success"},
                ],
            },
        },
    },
    "design.timeline/roadmap-banded": {
        "id": "design.timeline/roadmap-banded",
        "family": "timeline",
        "variant": "roadmap-banded",
        "label": "分轨季度路线图整页模板（design.timeline/roadmap-banded）",
        "purpose": "顶部周期标尺 + 2–4 条业务轨道条 + 当前期高亮带 + 底部里程碑/风险提示栏",
        "relations": ["quarterly-roadmap", "banded-timeline"],
        "compiler": _compile_roadmap_banded,
        "example": {
            "id": "tpl-rmb", "block": "template_design", "design": "design.timeline/roadmap-banded",
            "content": {
                "periods": ["Q1 筑基", "Q2 贯通", "Q3 推广", "Q4 稳态"],
                "current_period": "Q2 贯通",
                "tracks": [
                    {"name": "制度与限额", "owner": "AI 治理组", "bars": [{"start_col": 0, "span": 1, "label": "四类限额发布", "tone": "neutral"}, {"start_col": 1, "span": 2, "label": "季末复核与回收试点", "tone": "focus"}]},
                    {"name": "审批系统贯通", "owner": "IT / 运维", "bars": [{"start_col": 1, "span": 1, "label": "飞书表单上线", "tone": "focus"}, {"start_col": 2, "span": 2, "label": "自动配额下发与预警", "tone": "success"}]},
                    {"name": "采购与预算", "owner": "财务 / 采购", "bars": [{"start_col": 2, "span": 1, "label": "D 类扩容池评审", "tone": "warn"}, {"start_col": 3, "span": 1, "label": "年度 ROI 结算", "tone": "neutral"}]},
                ],
                "risk_strip": "关键卡点：Q2 须先拍板统一审批入口（飞书 vs ITSM），否则 Q3 自动配额下发延期 3 周",
            },
        },
    },
}


def executive_page_template_catalog(identifier: str | None = None):
    if identifier is not None:
        if identifier not in EXECUTIVE_PAGE_TEMPLATES:
            raise TemplateInputError(f"unsupported executive page template {identifier!r}")
        rec = copy.deepcopy(EXECUTIVE_PAGE_TEMPLATES[identifier])
        rec.pop("compiler", None)
        return rec
    out = []
    for rec in EXECUTIVE_PAGE_TEMPLATES.values():
        item = copy.deepcopy(rec)
        item.pop("compiler", None)
        out.append(item)
    return out


def compile_executive_template_block(bid: str, design_id: str, content: dict, tokens: dict) -> dict:
    if design_id not in EXECUTIVE_PAGE_TEMPLATES:
        raise TemplateInputError(f"{bid}: unsupported executive template {design_id!r}")
    return EXECUTIVE_PAGE_TEMPLATES[design_id]["compiler"](bid, content, tokens)
