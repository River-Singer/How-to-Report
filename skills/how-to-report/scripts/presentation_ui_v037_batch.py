"""Batch 1 (and extensible v0.37+) High-ROI Visual Archetypes leveraging Analytical Curves & Live A* Route IR.

Batch 1 adds 4 native-editable SVG->PPTX UI blocks (expanding curated catalog 63 -> 67):
  1. organic_split_focus - 有机 S 曲线双区聚焦图 (left context/pain -> S-curve divider -> exact de Casteljau attention arc -> right focal action)
  2. milestone_wave      - 波浪形里程碑 / S-Curve 演进图 (smooth Bezier wave or S-curve + alternating milestone cards + tangent arrow)
  3. issue_tree          - 麦肯锡 MECE 横向议题树 (root contradiction -> 2..4 MECE branches -> right-aligned evidence/action column)
  4. bpmn_gateway_flow   - 带菱形网关与 A* 避障回退环的规范 BPMN 流程图 (Start/End, XOR/AND diamonds, live route_grid_orthogonal)
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape as _xml_escape

import presentation_route_ir as route_ir
from presentation_ui_diagrams import FONT, _tint, text_width
from presentation_ui_styles import (
    render_bezier_curve_svg,
    render_styled_card_svg,
    render_styled_flow_node_svg,
    render_tangent_arrowhead_svg,
)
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


def _pal(colors) -> dict:
    c = colors if isinstance(colors, dict) else {}
    dark = c.get("dark", "#111827")
    accent = c.get("accent", "#0077C8")
    risk = c.get("risk", "#CB333B")
    return {
        "dark": dark,
        "header": "#24303B",
        "ink": "#111827",
        "muted": c.get("muted", "#5A6672"),
        "border": c.get("border", "#CBD5E1"),
        "surface": c.get("surface", "#F8FAFC"),
        "white": "#FFFFFF",
        "accent": accent,
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "risk": risk,
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "warn": "#B45309",
        "warn_soft": "#FEF3C7",
        "success": "#1F7A4C",
        "success_soft": "#EAF6EF",
        "font": FONT,
    }


def _svg_wrap(W: float, H: float, els: list[str]) -> tuple[str, float, float]:
    body = "\n".join(els)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
        f'viewBox="0 0 {W:.0f} {H:.0f}">\n{body}\n</svg>'
    )
    return svg, W, H


def _tone_colors(tone: str, p: dict) -> tuple[str, str]:
    t = str(tone or "").strip().lower()
    if t in {"risk", "danger", "alert", "bottleneck", "red"}:
        return p["risk"], p["risk_soft"]
    if t in {"warn", "warning", "amber"}:
        return p["warn"], p["warn_soft"]
    if t in {"success", "ok", "green", "positive"}:
        return p["success"], p["success_soft"]
    if t in {"focus", "accent", "primary", "blue"}:
        return p["accent"], p["accent_soft"]
    return p["border"], p["surface"]


# ============================================================================
# 1. ui.organic_split_focus (有机 S 曲线双区聚焦图)
# ============================================================================

def organic_split_focus_svg(spec: dict, colors: dict, *, where: str = "organic_split_focus") -> tuple[str, float, float]:
    ctx_cards = spec.get("context_cards")
    act_cards = spec.get("action_cards")
    if not isinstance(ctx_cards, list) or not 1 <= len(ctx_cards) <= 3:
        raise TemplateInputError(f"{where}: context_cards requires 1..3 items")
    if not isinstance(act_cards, list) or not 1 <= len(act_cards) <= 3:
        raise TemplateInputError(f"{where}: action_cards requires 1..3 items")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(430.0, max(340.0, float(spec.get("_max_height") or 400.0)))
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    left_x, left_w = 20.0, round(W * 0.295, 1)  # ~330px
    div_x = round(W * 0.395, 1)                 # ~442px
    right_x = round(W * 0.495, 1)               # ~554px
    right_w = W - right_x - 20.0                # ~546px
    top_y = 48.0
    avail_h = H - top_y - 26.0

    # Zone headers
    ctx_title = str(spec.get("context_title") or "全局背景与核心症结")
    act_title = str(spec.get("action_title") or "唯一破局动作（视线落点）")
    els.append(f'<text x="{left_x:.1f}" y="30" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{p["muted"]}">{_esc(_fit(ctx_title, left_w, 14, True))}</text>')
    els.append(f'<text x="{right_x:.1f}" y="30" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{p["accent"]}">{_esc(_fit(act_title, right_w, 14, True))}</text>')

    # Organic S-curve region divider
    div_pts = [
        (div_x, 14.0),
        (div_x - 52.0, round(H * 0.33, 1)),
        (div_x + 52.0, round(H * 0.67, 1)),
        (div_x, H - 24.0),
    ]
    els.extend(render_bezier_curve_svg(div_pts, role="region_divider", stroke="#94A3B8", stroke_width=2.0, dashed=True))
    div_lbl = str(spec.get("divider_label") or "").strip()
    if div_lbl:
        els.append(f'<text x="{div_x:.1f}" y="{H - 6:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(div_lbl, 190, 13))}</text>')

    # Left context cards
    gap_l = 16.0
    n_l = len(ctx_cards)
    focal_left_idx = next(
        (i for i, c in enumerate(ctx_cards) if isinstance(c, dict) and (c.get("focal") or str(c.get("tone", "")).lower() in {"risk", "danger", "bottleneck"})),
        n_l - 1,
    )
    # Give focal pain card slightly more height when 2 cards exist
    if n_l == 2:
        h_other = round((avail_h - gap_l) * 0.43, 1)
        h_focal = round(avail_h - gap_l - h_other, 1)
        left_heights = [h_focal if i == focal_left_idx else h_other for i in range(2)]
    else:
        each = round((avail_h - gap_l * (n_l - 1)) / n_l, 1)
        left_heights = [each] * n_l

    cy = top_y
    src_anchor = (left_x + left_w, top_y + avail_h * 0.7)
    guide_color = p["risk"]
    for i, card in enumerate(ctx_cards):
        ch = left_heights[i]
        is_f = (i == focal_left_idx)
        tone = str(card.get("tone") or ("risk" if is_f else "neutral"))
        col, soft = _tone_colors(tone, p)
        if is_f:
            guide_color = col if col != p["border"] else p["risk"]
            els.append(f'<rect x="{left_x:.1f}" y="{cy:.1f}" width="{left_w:.1f}" height="{ch:.1f}" rx="8" fill="{soft}" stroke="{guide_color}" stroke-width="1.9"/>')
            src_anchor = (left_x + left_w, round(cy + ch * 0.52, 1))
        else:
            els.append(f'<rect x="{left_x:.1f}" y="{cy:.1f}" width="{left_w:.1f}" height="{ch:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.2"/>')
        tag = str(card.get("tag") or card.get("kicker") or "").strip()
        headline = str(card.get("headline") or card.get("title") or "").strip()
        detail = str(card.get("detail") or card.get("subtitle") or "").strip()
        ty = cy + 28.0
        if tag:
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{guide_color if is_f else p["muted"]}">{_esc(_fit(tag, left_w - 32, 13, True))}</text>')
            ty += 34.0
        else:
            ty += 8.0
        hsize = 21.0 if ch >= 115 else 17.0
        els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{hsize:.0f}" font-weight="700" fill="{guide_color if is_f else p["ink"]}">{_esc(_fit(headline, left_w - 32, hsize, True))}</text>')
        if detail:
            els.append(f'<text x="{left_x + 16:.1f}" y="{min(cy + ch - 14.0, ty + 28.0):.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(detail, left_w - 32, 13))}</text>')
        cy += ch + gap_l

    # Right focal action cards
    gap_r = 16.0
    n_r = len(act_cards)
    if n_r == 2:
        rh0 = round((avail_h - gap_r) * 0.58, 1)
        right_heights = [rh0, round(avail_h - gap_r - rh0, 1)]
    elif n_r == 3:
        rh0 = round((avail_h - gap_r * 2) * 0.44, 1)
        rh_rest = round((avail_h - gap_r * 2 - rh0) / 2.0, 1)
        right_heights = [rh0, rh_rest, rh_rest]
    else:
        right_heights = [avail_h]

    ry = top_y
    dst_anchor = (right_x, round(top_y + right_heights[0] * 0.5, 1))
    for i, card in enumerate(act_cards):
        ch = right_heights[i]
        is_primary = (i == 0)
        if is_primary:
            els.extend(render_styled_card_svg(
                right_x, ry, right_w, ch,
                style_variant=style_v, accent_color=p["accent"], soft_fill=p["accent_soft"],
                border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=True,
            ))
            dst_anchor = (right_x, round(ry + ch * 0.50, 1))
        else:
            els.append(f'<rect x="{right_x:.1f}" y="{ry:.1f}" width="{right_w:.1f}" height="{ch:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.2"/>')
        title = str(card.get("title") or card.get("headline") or "").strip()
        bullets = card.get("bullets") or ([] if not card.get("detail") else [card["detail"]])
        hdr_ink = "#FFFFFF" if (is_primary and style_v == "dark_header_body") else (p["accent"] if is_primary else p["ink"])
        title_y = ry + (20.0 if (is_primary and style_v == "dark_header_body") else 34.0)
        els.append(f'<text x="{right_x + 20:.1f}" y="{title_y:.1f}" font-family="{p["font"]}" font-size="{15 if is_primary else 13.5:.1f}" font-weight="700" fill="{hdr_ink}">{_esc(_fit(title, right_w - 40, 15 if is_primary else 13.5, True))}</text>')
        by = title_y + (32.0 if is_primary else 28.0)
        step = min(28.0, max(20.0, (ry + ch - by - 8.0) / max(1, len(bullets[:3]))))
        for b in bullets[:3]:
            btxt = f"· {b}" if len(bullets) > 1 and not str(b).startswith(("·", "•", "-")) else str(b)
            els.append(f'<text x="{right_x + 20:.1f}" y="{by:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"] if is_primary else p["muted"]}">{_esc(_fit(btxt, right_w - 40, 13))}</text>')
            by += step
        ry += ch + gap_r

    # Exact de Casteljau trimmed attention-guide Bezier curve from left edge -> right edge
    sx, sy = src_anchor
    dx, dy = dst_anchor
    mid_x = round((sx + dx) * 0.5, 1)
    guide_pts = [(sx, sy), (mid_x + 8.0, sy), (mid_x - 8.0, dy), (dx, dy)]
    els.extend(render_bezier_curve_svg(
        guide_pts, role="attention_guide", stroke=guide_color, stroke_width=3.0, arrow_size=10.0,
    ))
    bridge_lbl = str(spec.get("bridge_label") or "").strip()
    if bridge_lbl:
        pw = min(162.0, max(96.0, text_width(bridge_lbl, 13, True) + 26.0))
        ph = 26.0
        px = round(mid_x - pw * 0.5, 1)
        py = round((sy + dy) * 0.5 - ph * 0.5, 1)
        els.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="13" fill="{guide_color}"/>')
        els.append(f'<text x="{mid_x:.1f}" y="{py + 17.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(bridge_lbl, pw - 16, 13, True))}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 2. ui.milestone_wave (波浪形里程碑 / S-Curve 演进图)
# ============================================================================

def milestone_wave_svg(spec: dict, colors: dict, *, where: str = "milestone_wave") -> tuple[str, float, float]:
    milestones = spec.get("milestones")
    if not isinstance(milestones, list) or not 3 <= len(milestones) <= 6:
        raise TemplateInputError(f"{where}: milestones requires 3..6 items")

    p = _pal(colors)
    variant = str(spec.get("variant") or "wave").strip().lower()
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    summary = str(spec.get("summary") or "").strip()
    sum_h = 34.0 if summary else 0.0
    H = min(430.0, max(350.0, float(spec.get("_max_height") or 400.0)))
    body_h = H - sum_h - (10.0 if summary else 0.0)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    n = len(milestones)
    left_m, right_m = 92.0, W - 108.0
    xs = [round(left_m + i * ((right_m - left_m) / max(1, n - 1)), 1) for i in range(n)]
    mid_y = round(body_h * 0.50, 1)

    if variant == "s_curve":
        # Smooth rising logistic S-curve from bottom-left to top-right
        y_low, y_high = round(body_h * 0.78, 1), round(body_h * 0.24, 1)
        s_p0 = (32.0, y_low)
        s_c1 = (round(W * 0.42, 1), y_low)
        s_c2 = (round(W * 0.56, 1), y_high)
        s_p3 = (W - 24.0, y_high)

        def _eval_s(t: float) -> tuple[float, float]:
            u = 1.0 - t
            return (
                round(u**3 * s_p0[0] + 3 * u**2 * t * s_c1[0] + 3 * u * t**2 * s_c2[0] + t**3 * s_p3[0], 1),
                round(u**3 * s_p0[1] + 3 * u**2 * t * s_c1[1] + 3 * u * t**2 * s_c2[1] + t**3 * s_p3[1], 1),
            )

        anchors = [_eval_s(0.10 + i * (0.78 / max(1, n - 1))) for i in range(n)]
        curve_pts = [s_p0, s_c1, s_c2, s_p3]
    else:
        # Smooth alternating sinusoidal wave passing cleanly through all milestone anchors
        amp = 30.0
        anchors = [(xs[i], round(mid_y + (-amp if i % 2 == 0 else amp), 1)) for i in range(n)]
        start_pt = (26.0, round(mid_y + 18.0, 1))
        end_pt = (W - 22.0, round(anchors[-1][1] - 10.0, 1))
        all_pts = [start_pt, *anchors, end_pt]
        # Build Catmull-Rom-style horizontal-tangent cubic Bezier spline through all_pts (3k + 1 points)
        curve_pts = [all_pts[0]]
        for i in range(len(all_pts) - 1):
            a, b = all_pts[i], all_pts[i + 1]
            dx = (b[0] - a[0]) * 0.42
            curve_pts.extend([(round(a[0] + dx, 1), a[1]), (round(b[0] - dx, 1), b[1]), b])

    # Render main curve with exact de Casteljau trimmed tangent arrowhead
    els.extend(render_bezier_curve_svg(
        curve_pts, role="attention_guide", stroke=p["accent"], stroke_width=3.6, arrow_size=10.5,
    ))

    # Render milestone nodes + alternating cards with clean vertical leaders (zero overlap)
    card_w = min(215.0, max(155.0, (W - 44.0) / max(3, math.ceil(n / 2.0) + 0.6)))
    card_h = 104.0
    for i, ms in enumerate(milestones):
        ax, ay = anchors[i]
        is_hi = bool(ms.get("highlight") or ms.get("focal"))
        col = p["accent"] if is_hi else p["dark"]
        soft = p["accent_soft"] if is_hi else p["surface"]
        # Place card above on even indices (or left half of S-curve) and below on odd indices
        place_above = (i % 2 == 0) if variant != "s_curve" else (ay > body_h * 0.52)
        if place_above:
            cy = max(10.0, min(ay - 28.0 - card_h, body_h * 0.06))
            leader_y1, leader_y2 = cy + card_h, ay - 12.0
        else:
            cy = min(body_h - card_h - 8.0, max(ay + 28.0, body_h - card_h - 14.0))
            leader_y1, leader_y2 = ay + 12.0, cy
        cx = max(14.0, min(W - card_w - 14.0, round(ax - card_w * 0.5, 1)))

        # Leader line
        if leader_y2 > leader_y1 + 2:
            els.append(f'<line x1="{ax:.1f}" y1="{leader_y1:.1f}" x2="{ax:.1f}" y2="{leader_y2:.1f}" stroke="{col if is_hi else p["border"]}" stroke-width="1.4" stroke-dasharray="4 3"/>')

        # Card
        els.extend(render_styled_card_svg(
            cx, cy, card_w, card_h,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=7, is_focal=is_hi,
        ))
        phase = str(ms.get("phase") or ms.get("date") or f"阶段 {i + 1}").strip()
        title = str(ms.get("title") or "").strip()
        metric = str(ms.get("metric") or ms.get("detail") or "").strip()
        hdr_ink = "#FFFFFF" if (is_hi and style_v == "dark_header_body") else (p["accent"] if is_hi else p["muted"])
        py0 = cy + (18.0 if (is_hi and style_v == "dark_header_body") else 24.0)
        els.append(f'<text x="{cx + 12:.1f}" y="{py0:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{hdr_ink}">{_esc(_fit(phase, card_w - 24, 13, True))}</text>')
        els.append(f'<text x="{cx + 12:.1f}" y="{py0 + 27.0:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{p["ink"]}">{_esc(_fit(title, card_w - 24, 14, True))}</text>')
        if metric:
            els.append(f'<text x="{cx + 12:.1f}" y="{py0 + 52.0:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(metric, card_w - 24, 13))}</text>')

        # Milestone anchor node sitting on top of the curve
        els.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="13" fill="{col if is_hi else "#FFFFFF"}" stroke="{col}" stroke-width="2.4"/>')
        els.append(f'<text x="{ax:.1f}" y="{ay + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{"#FFFFFF" if is_hi else col}">{i + 1}</text>')

    if summary:
        sy = H - sum_h - 2.0
        els.append(f'<rect x="14" y="{sy:.1f}" width="{W - 28:.1f}" height="{sum_h:.1f}" rx="6" fill="{p["accent_soft"]}" stroke="{p["accent"]}" stroke-width="1.2"/>')
        els.append(f'<text x="28" y="{sy + 21.5:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(summary, W - 56, 13, True))}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 3. ui.issue_tree (麦肯锡 MECE 横向议题树)
# ============================================================================

def issue_tree_svg(spec: dict, colors: dict, *, where: str = "issue_tree") -> tuple[str, float, float]:
    root = spec.get("root")
    branches = spec.get("branches")
    if isinstance(root, str):
        root = {"title": root}
    if not isinstance(root, dict) or not str(root.get("title") or "").strip():
        raise TemplateInputError(f"{where}: root with non-empty title is required")
    if not isinstance(branches, list) or not 2 <= len(branches) <= 4:
        raise TemplateInputError(f"{where}: branches requires 2..4 MECE primary branches")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "left_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(440.0, max(340.0, float(spec.get("_max_height") or 410.0)))
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    hdr_h = 30.0
    c1_x, c1_w = 14.0, 214.0
    c2_x, c2_w = 276.0, 244.0
    c3_x, c3_w = 572.0, W - 572.0 - 14.0
    bus1_x = round((c1_x + c1_w + c2_x) * 0.5, 1)
    bus2_x = round((c2_x + c2_w + c3_x) * 0.5, 1)

    # Column headers
    els.append(f'<text x="{c1_x:.1f}" y="20" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(spec.get("root_col_title") or "核心议题 / 主要矛盾")}</text>')
    els.append(f'<text x="{c2_x:.1f}" y="20" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(spec.get("branch_col_title") or "MECE 一级拆解")}</text>')
    els.append(f'<text x="{c3_x:.1f}" y="20" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["accent"]}">{_esc(spec.get("right_col_title") or "子假设 · 证据 / 破局动作")}</text>')

    # Count total leaves to allocate proportional vertical bands
    norm_branches = []
    total_leaves = 0
    for br in branches:
        leaves = br.get("leaves") or []
        if not isinstance(leaves, list) or not 1 <= len(leaves) <= 3:
            raise TemplateInputError(f"{where}: each branch requires 1..3 leaves")
        norm_branches.append((br, leaves))
        total_leaves += len(leaves)

    avail_h = H - hdr_h - 14.0
    br_gap = 14.0
    leaf_gap = 8.0
    usable_h = avail_h - br_gap * (len(norm_branches) - 1) - leaf_gap * (total_leaves - len(norm_branches))
    leaf_h = min(56.0, max(34.0, usable_h / max(1, total_leaves)))
    total_used = total_leaves * leaf_h + leaf_gap * (total_leaves - len(norm_branches)) + br_gap * (len(norm_branches) - 1)
    cur_y = hdr_h + max(4.0, (avail_h - total_used) * 0.5)

    branch_centers: list[tuple[float, bool, str]] = []
    for br, leaves in norm_branches:
        band_h = len(leaves) * leaf_h + leaf_gap * (len(leaves) - 1)
        br_h = min(band_h, max(54.0, min(80.0, band_h)))
        br_y = round(cur_y + (band_h - br_h) * 0.5, 1)
        br_cy = round(br_y + br_h * 0.5, 1)
        is_hi = bool(br.get("highlight") or br.get("focal"))
        col = p["accent"] if is_hi else p["dark"]
        soft = p["accent_soft"] if is_hi else p["surface"]
        branch_centers.append((br_cy, is_hi, col))

        # Branch card
        els.extend(render_styled_card_svg(
            c2_x, br_y, c2_w, br_h,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=6, is_focal=is_hi,
        ))
        b_title = str(br.get("title") or "").strip()
        b_sub = str(br.get("subtitle") or br.get("weight") or "").strip()
        hdr_ink = "#FFFFFF" if (is_hi and style_v == "dark_header_body") else (p["accent"] if is_hi else p["ink"])
        els.append(f'<text x="{c2_x + 14:.1f}" y="{br_y + (20.0 if (is_hi and style_v == "dark_header_body") else (br_h * 0.44 if b_sub else br_h * 0.56)):.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_ink}">{_esc(_fit(b_title, c2_w - 26, 13.5, True))}</text>')
        if b_sub:
            els.append(f'<text x="{c2_x + 14:.1f}" y="{br_y + br_h - 14.0:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(b_sub, c2_w - 26, 13))}</text>')

        # Leaves + strict orthogonal bus connector from branch -> leaves
        leaf_cys: list[float] = []
        ly = cur_y
        for lf in leaves:
            lf_obj = lf if isinstance(lf, dict) else {"text": str(lf)}
            lcy = round(ly + leaf_h * 0.5, 1)
            leaf_cys.append(lcy)
            ltone = str(lf_obj.get("tone") or ("accent" if is_hi else "neutral"))
            lcol, lsoft = _tone_colors(ltone, p)
            els.append(f'<rect x="{c3_x:.1f}" y="{ly:.1f}" width="{c3_w:.1f}" height="{leaf_h:.1f}" rx="5" fill="{lsoft if ltone in ("risk", "warn", "success") else "#FFFFFF"}" stroke="{lcol if ltone in ("risk", "warn", "success", "accent") else p["border"]}" stroke-width="{1.4 if is_hi else 1.1}"/>')
            ltxt = str(lf_obj.get("text") or lf_obj.get("title") or "").strip()
            tag = str(lf_obj.get("metric") or lf_obj.get("status") or lf_obj.get("owner") or "").strip()
            tag_w = min(142.0, max(62.0, text_width(tag, 13, True) + 20.0)) if tag else 0.0
            els.append(f'<text x="{c3_x + 12:.1f}" y="{lcy + 4.5:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(ltxt, c3_w - 24 - (tag_w + 10 if tag else 0), 13))}</text>')
            if tag:
                tx = c3_x + c3_w - tag_w - 10.0
                ty = lcy - 11.5
                els.append(f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{tag_w:.1f}" height="23" rx="11.5" fill="{lsoft}" stroke="{lcol}" stroke-width="0.9"/>')
                els.append(f'<text x="{tx + tag_w * 0.5:.1f}" y="{lcy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{lcol if lcol != p["border"] else p["ink"]}">{_esc(_fit(tag, tag_w - 12, 13, True))}</text>')
            ly += leaf_h + leaf_gap

        # Branch -> leaf orthogonal bus
        wire_col = p["accent"] if is_hi else "#94A3B8"
        els.append(f'<line x1="{c2_x + c2_w:.1f}" y1="{br_cy:.1f}" x2="{bus2_x:.1f}" y2="{br_cy:.1f}" stroke="{wire_col}" stroke-width="1.6"/>')
        if len(leaf_cys) > 1:
            els.append(f'<line x1="{bus2_x:.1f}" y1="{min(leaf_cys):.1f}" x2="{bus2_x:.1f}" y2="{max(leaf_cys):.1f}" stroke="{wire_col}" stroke-width="1.6"/>')
        for lcy in leaf_cys:
            els.append(f'<line x1="{bus2_x:.1f}" y1="{lcy:.1f}" x2="{c3_x - 8:.1f}" y2="{lcy:.1f}" stroke="{wire_col}" stroke-width="1.6"/>')
            poly, _ = render_tangent_arrowhead_svg((c3_x, lcy), (1.0, 0.0), color=wire_col, arrow_size=6.5, anchor="tip")
            els.append(poly)

        cur_y += band_h + br_gap

    # Root card centered across branch vertical span
    root_cy = round((branch_centers[0][0] + branch_centers[-1][0]) * 0.5, 1)
    root_h = 112.0
    root_y = round(root_cy - root_h * 0.5, 1)
    els.append(f'<rect x="{c1_x:.1f}" y="{root_y:.1f}" width="{c1_w:.1f}" height="{root_h:.1f}" rx="8" fill="{p["header"]}" stroke="{p["dark"]}" stroke-width="1.5"/>')
    r_title = str(root.get("title") or "").strip()
    r_sub = str(root.get("subtitle") or "").strip()
    els.append(f'<text x="{c1_x + 14:.1f}" y="{root_y + (44.0 if r_sub else 60.0):.1f}" font-family="{p["font"]}" font-size="14.5" font-weight="700" fill="#FFFFFF">{_esc(_fit(r_title, c1_w - 28, 14.5, True))}</text>')
    if r_sub:
        els.append(f'<text x="{c1_x + 14:.1f}" y="{root_y + 74.0:.1f}" font-family="{p["font"]}" font-size="13" fill="#CBD5E1">{_esc(_fit(r_sub, c1_w - 28, 13))}</text>')

    # Root -> branch orthogonal bus
    els.append(f'<line x1="{c1_x + c1_w:.1f}" y1="{root_cy:.1f}" x2="{bus1_x:.1f}" y2="{root_cy:.1f}" stroke="{p["dark"]}" stroke-width="1.8"/>')
    els.append(f'<line x1="{bus1_x:.1f}" y1="{branch_centers[0][0]:.1f}" x2="{bus1_x:.1f}" y2="{branch_centers[-1][0]:.1f}" stroke="{p["dark"]}" stroke-width="1.8"/>')
    for bcy, is_hi, bcol in branch_centers:
        wcol = p["accent"] if is_hi else p["dark"]
        els.append(f'<line x1="{bus1_x:.1f}" y1="{bcy:.1f}" x2="{c2_x - 8:.1f}" y2="{bcy:.1f}" stroke="{wcol}" stroke-width="1.8"/>')
        poly, _ = render_tangent_arrowhead_svg((c2_x, bcy), (1.0, 0.0), color=wcol, arrow_size=7.0, anchor="tip")
        els.append(poly)

    return _svg_wrap(W, H, els)


# ============================================================================
# 4. ui.bpmn_gateway_flow (带菱形网关与 A* 避障回退环的规范 BPMN 流程图)
# ============================================================================

def bpmn_gateway_flow_svg(spec: dict, colors: dict, *, where: str = "bpmn_gateway_flow") -> tuple[str, float, float]:
    nodes = spec.get("nodes")
    edges = spec.get("edges")
    if not isinstance(nodes, list) or not 3 <= len(nodes) <= 8:
        raise TemplateInputError(f"{where}: nodes requires 3..8 BPMN nodes")
    if not isinstance(edges, list) or not 2 <= len(edges) <= 14:
        raise TemplateInputError(f"{where}: edges requires 2..14 sequence flows")

    p = _pal(colors)
    flow_style = str(spec.get("flow_style") or spec.get("style_variant") or "boxed_outline_white").strip().lower()
    W = 1120.0
    pitch = 10
    has_lane1 = any(int(nd.get("lane", 0)) >= 1 for nd in nodes)
    H = 400.0 if has_lane1 else 300.0
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    # Subtle lane guide strip when 2 lanes exist
    lane_labels = spec.get("lane_labels") or ["主流程干道", "例外 / 升级支路"]
    if has_lane1:
        els.append(f'<line x1="16" y1="220" x2="{W - 16:.0f}" y2="220" stroke="{p["border"]}" stroke-width="1.1" stroke-dasharray="6 5"/>')
        els.append(f'<text x="18" y="24" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(lane_labels[0])}</text>')
        els.append(f'<text x="18" y="244" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(lane_labels[1] if len(lane_labels) > 1 else "异常分支")}</text>')

    # Place nodes on exact 10px A* grid coordinates so ALL same-lane centers share exact horizontal centerline!
    lane0_nodes = [nd for nd in nodes if int(nd.get("lane", 0)) == 0]
    lane1_nodes = [nd for nd in nodes if int(nd.get("lane", 0)) >= 1]
    frames: dict[str, tuple[float, float, float, float]] = {}
    node_meta: dict[str, dict] = {}

    def _snap(v: float) -> float:
        return float(int(round(v / pitch)) * pitch)

    def _place_lane(lnodes: list[dict], cy_target: float) -> None:
        m = len(lnodes)
        if m == 0:
            return
        usable = W - 200.0
        for idx, nd in enumerate(lnodes):
            nid = str(nd.get("id") or f"n{idx}")
            kind = str(nd.get("kind") or "task").strip().lower()
            node_meta[nid] = {**nd, "id": nid, "kind": kind}
            if kind in {"start", "end"}:
                nw, nh = 40.0, 40.0
            elif kind.startswith("gateway"):
                nw, nh = 60.0, 60.0
            else:
                nw, nh = 140.0, 60.0
            cx = 90.0 + (idx * (usable / max(1, m - 1)) if m > 1 else usable * 0.5)
            x = max(40.0, min(W - nw - 60.0, _snap(cx - nw * 0.5)))
            y = _snap(cy_target - nh * 0.5)
            frames[nid] = (x, y, nw, nh)

    _place_lane(lane0_nodes, 130.0 if has_lane1 else 150.0)
    _place_lane(lane1_nodes, 310.0)

    # Build A* obstacle list (all node bounding boxes on 10px grid, inflated 1 cell for clean breathing clearance)
    gx_max = int(W // pitch) - 1
    gy_max = int(H // pitch) - 1
    blocked = [
        (int(fx // pitch), int(fy // pitch), int((fx + fw) // pitch), int((fy + fh) // pitch))
        for (fx, fy, fw, fh) in frames.values()
    ]

    def _port_xy(fr: tuple[float, float, float, float], port: str) -> tuple[float, float]:
        fx, fy, fw, fh = fr
        if port == "right":
            return (fx + fw, fy + fh * 0.5)
        if port == "left":
            return (fx, fy + fh * 0.5)
        if port == "top":
            return (fx + fw * 0.5, fy)
        return (fx + fw * 0.5, fy + fh)

    # Track which nodes have edges touching their bottom/top ports so labels never collide with wires!
    bottom_port_used: set[str] = set()
    top_port_used: set[str] = set()
    routed_edge_specs: list[tuple[dict, str, str, list[list[float]]]] = []

    for e in edges:
        u, v = str(e.get("from") or ""), str(e.get("to") or "")
        if u not in frames or v not in frames or u == v:
            continue
        fu, fv = frames[u], frames[v]
        style = str(e.get("style") or "solid").strip().lower()
        explicit_ret = style in {"return", "back", "rework", "risk", "reject"}
        if fv[1] > fu[1] + 60 and not explicit_ret:
            # Downward cross-lane branch (e.g., gateway -> lane 1 exception task)
            fp = "bottom"
            tp = "top" if abs((fu[0] + fu[2] * 0.5) - (fv[0] + fv[2] * 0.5)) <= 120 else ("left" if fv[0] >= fu[0] else "right")
        elif fv[1] + 60 < fu[1] and not explicit_ret:
            # Upward merge back to main lane
            fp, tp = "right", "bottom"
        elif explicit_ret or fv[0] < fu[0]:
            fp, tp = "top", "top"
        else:
            fp, tp = "right", "left"

        if fp == "bottom":
            bottom_port_used.add(u)
        if tp == "bottom":
            bottom_port_used.add(v)
        if fp == "top":
            top_port_used.add(u)
        if tp == "top":
            top_port_used.add(v)

        sx, sy = _port_xy(fu, fp)
        ex, ey = _port_xy(fv, tp)
        stub_c = 4 if (fp == "top" and tp == "top") else 2
        res = route_ir.route_grid_orthogonal(
            grid_max=(gx_max, gy_max),
            start=(int(round(sx / pitch)), int(round(sy / pitch))),
            end=(int(round(ex / pitch)), int(round(ey / pitch))),
            blocked_rects_inclusive=blocked,
            from_port=fp, to_port=tp, port_stub_cells=stub_c,
        )
        if res["status"] == "ROUTED":
            wps = [[pt[0] * pitch, pt[1] * pitch] for pt in res["waypoints"]]
        else:
            wps = route_ir.route_port_normal_orthogonal((sx, sy), fp, (ex, ey), tp, from_frame=fu, to_frame=fv, stub=28.0)
        routed_edge_specs.append((e, fp, tp, wps))

    # 1. Draw routed edges FIRST so nodes sit crisply above line stubs
    for e, fp, tp, wps in routed_edge_specs:
        style = str(e.get("style") or "solid").strip().lower()
        ecol = p["risk"] if style in {"return", "risk", "reject", "rework"} else (p["accent"] if style == "focus" else "#475569")
        dashed = style in {"return", "risk", "rework", "reject", "dashed"}
        dash_attr = ' stroke-dasharray="6 4"' if dashed else ""
        draw_wps = [list(pt) for pt in wps]
        tan = (draw_wps[-1][0] - draw_wps[-2][0], draw_wps[-1][1] - draw_wps[-2][1])
        tnorm = math.hypot(*tan)
        if tnorm > 10.0:
            ux, uy = tan[0] / tnorm, tan[1] / tnorm
            draw_wps[-1] = [draw_wps[-1][0] - ux * 7.5, draw_wps[-1][1] - uy * 7.5]
        pts_str = " ".join(f"{pt[0]:.1f},{pt[1]:.1f}" for pt in draw_wps)
        els.append(f'<polyline points="{pts_str}" fill="none" stroke="{ecol}" stroke-width="2.0" stroke-linejoin="round"{dash_attr}/>')
        if tnorm > 1e-6:
            poly, _ = render_tangent_arrowhead_svg((wps[-1][0], wps[-1][1]), tan, color=ecol, arrow_size=7.0, anchor="tip")
            els.append(poly)

        elbl = str(e.get("label") or "").strip()
        if elbl and len(wps) >= 2:
            # Place label centered on longest segment (pushed cleanly away from node borders)
            best_seg = max(range(len(wps) - 1), key=lambda k: math.hypot(wps[k + 1][0] - wps[k][0], wps[k + 1][1] - wps[k][1]))
            lx = (wps[best_seg][0] + wps[best_seg + 1][0]) * 0.5
            ly = (wps[best_seg][1] + wps[best_seg + 1][1]) * 0.5
            if fp == "bottom" and abs(wps[best_seg][0] - wps[best_seg + 1][0]) < 1e-3:
                ly = max(ly, min(wps[best_seg][1], wps[best_seg + 1][1]) + 54.0)
            lw = min(136.0, max(54.0, text_width(elbl, 13, True) + 18.0))
            els.append(f'<rect x="{lx - lw * 0.5:.1f}" y="{ly - 11.5:.1f}" width="{lw:.1f}" height="23" rx="11.5" fill="#FFFFFF" stroke="{ecol}" stroke-width="1.0"/>')
            els.append(f'<text x="{lx:.1f}" y="{ly + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{ecol}">{_esc(_fit(elbl, lw - 10, 13, True))}</text>')

    # 2. Draw BPMN nodes cleanly on top (labels automatically dodge active top/bottom wire ports!)
    for nid, (fx, fy, fw, fh) in frames.items():
        nd = node_meta[nid]
        kind = nd["kind"]
        lbl = str(nd.get("label") or nid).strip()
        is_hi = bool(nd.get("highlight") or nd.get("focal"))
        col = p["accent"] if is_hi else p["dark"]
        soft = p["accent_soft"] if is_hi else p["surface"]
        cx, cy = fx + fw * 0.5, fy + fh * 0.5
        lbl_above = (nid in bottom_port_used) and (nid not in top_port_used)

        if kind == "start":
            els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="18" fill="{p["success_soft"]}" stroke="{p["success"]}" stroke-width="2.2"/>')
            ly_txt = fy - 10.0 if lbl_above else fy + fh + 20.0
            els.append(f'<text x="{cx:.1f}" y="{ly_txt:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(lbl, 96, 13, True))}</text>')
        elif kind == "end":
            els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="18" fill="{p["surface"]}" stroke="{p["dark"]}" stroke-width="3.2"/>')
            els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="13" fill="none" stroke="{p["dark"]}" stroke-width="1.2"/>')
            ly_txt = fy - 10.0 if lbl_above else fy + fh + 20.0
            els.append(f'<text x="{cx:.1f}" y="{ly_txt:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(lbl, 96, 13, True))}</text>')
        elif kind.startswith("gateway"):
            dpts = f"{cx:.1f},{fy:.1f} {fx + fw:.1f},{cy:.1f} {cx:.1f},{fy + fh:.1f} {fx:.1f},{cy:.1f}"
            gcol = p["warn"] if "xor" in kind else p["accent"]
            gsoft = p["warn_soft"] if "xor" in kind else p["accent_soft"]
            sym = "×" if "xor" in kind else "+"
            els.append(f'<polygon points="{dpts}" fill="{gsoft}" stroke="{gcol}" stroke-width="2.0"/>')
            els.append(f'<text x="{cx:.1f}" y="{cy + 7:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="20" font-weight="700" fill="{gcol}">{sym}</text>')
            ly_txt = fy - 10.0 if lbl_above else fy + fh + 20.0
            els.append(f'<text x="{cx:.1f}" y="{ly_txt:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(lbl, 124, 13, True))}</text>')
        else:
            node_els, t_ink = render_styled_flow_node_svg(
                fx, fy, fw, fh,
                flow_style=flow_style, accent_color=col, soft_fill=soft,
                border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=is_hi,
            )
            els.extend(node_els)
            owner = str(nd.get("owner") or "").strip()
            ty = fy + (20.0 if (is_hi and flow_style == "dark_header_step") else (26.0 if owner else 35.0))
            els.append(f'<text x="{cx:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{t_ink}">{_esc(_fit(lbl, fw - 14, 13, True))}</text>')
            if owner:
                els.append(f'<text x="{cx:.1f}" y="{fy + fh - 11.0:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(owner, fw - 14, 13))}</text>')

    return _svg_wrap(W, H, els)


V037_BATCH_GENERATORS = {
    "organic_split_focus": organic_split_focus_svg,
    "milestone_wave": milestone_wave_svg,
    "issue_tree": issue_tree_svg,
    "bpmn_gateway_flow": bpmn_gateway_flow_svg,
}
