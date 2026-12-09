"""Batch 1 (and extensible v0.37+) High-ROI Visual Archetypes leveraging Analytical Curves & Live A* Route IR.

Batch 1 adds 4 native-editable SVG->PPTX UI blocks (expanding curated catalog 63 -> 67):
  1. organic_split_focus - 有机 S 曲线双区聚焦图 (left context/pain -> S-curve divider -> exact de Casteljau attention arc -> right focal action)
  2. milestone_wave      - 波浪形里程碑 / S-Curve 演进图 (smooth Bezier wave or S-curve + alternating milestone cards + tangent arrow)
  3. issue_tree          - 麦肯锡 MECE 横向议题树 (root contradiction -> 2..4 MECE branches -> right-aligned evidence/action column)
  4. bpmn_gateway_flow   - 带菱形网关与 A* 避障回退环的规范 BPMN 流程图 (Start/End, XOR/AND diamonds, live route_grid_orthogonal)
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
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


def _resolve_wrap_text():
    """Load runtime/ppt-engine/scripts/text_measure.wrap_text safely when available."""
    try:
        from text_measure import wrap_text
        return wrap_text
    except ImportError:
        eng = Path(__file__).resolve().parents[1] / "runtime" / "ppt-engine" / "scripts"
        if eng.is_dir():
            s_eng = str(eng)
            if s_eng not in sys.path:
                sys.path.insert(0, s_eng)
            try:
                from text_measure import wrap_text
                return wrap_text
            except ImportError:
                return None
    return None


def _wrap_lines(
    text: str,
    max_w: float,
    size: float,
    bold: bool = False,
    *,
    family: str = FONT,
    max_lines: int | None = None,
) -> list[str]:
    """Measure and wrap text using genuine text_measure.wrap_text() with CJK orphan/quote protection."""
    s = str(text or "").strip()
    if not s:
        return []
    wrap_fn = _resolve_wrap_text()
    if wrap_fn is not None:
        wrapped_out = wrap_fn(
            s,
            max_width=max(24.0, float(max_w)),
            size=float(size),
            family=family,
            weight="bold" if bold else "normal",
        )
        lines = list(wrapped_out[0]) if isinstance(wrapped_out, tuple) else list(wrapped_out)
    else:
        # Deterministic character-width fallback when engine is absent
        lines = []
        cur = ""
        for ch in s:
            cand = cur + ch
            if cur and text_width(cand, size, bold) > max_w:
                lines.append(cur)
                cur = ch
            else:
                cur = cand
        if cur:
            lines.append(cur)
    lines = [ln for ln in lines if ln != ""]
    if not lines:
        return [s]
    if max_lines is not None and len(lines) > max_lines:
        kept = lines[: max(1, max_lines)]
        kept[-1] = _fit("".join(lines[max(1, max_lines) - 1 :]), max_w, size, bold)
        return kept
    return lines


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

    # Measure left context cards & right focal action cards using genuine wrap_text() BEFORE sizing canvas/cards
    left_inner_w = left_w - 32.0
    right_inner_w = right_w - 40.0
    gap_l = 14.0
    gap_r = 14.0
    n_l = len(ctx_cards)
    n_r = len(act_cards)

    focal_indices = [
        i for i, c in enumerate(ctx_cards)
        if isinstance(c, dict) and (c.get("focal") or str(c.get("tone", "")).lower() in {"risk", "danger", "bottleneck"})
    ]
    focal_left_idx = focal_indices[0] if focal_indices else (n_l - 1)

    # Measure wrapped lines for every left card
    left_layouts: list[dict] = []
    for i, card in enumerate(ctx_cards):
        is_f = (i == focal_left_idx)
        tag = str(card.get("tag") or card.get("kicker") or "").strip()
        headline = str(card.get("headline") or card.get("title") or "").strip()
        detail = str(card.get("detail") or card.get("subtitle") or "").strip()
        hsize = 19.0 if (n_l <= 2 and is_f) else 16.5
        tag_lines = _wrap_lines(tag, left_inner_w, 13.0, True, family=p["font"], max_lines=2) if tag else []
        head_lines = _wrap_lines(headline, left_inner_w, hsize, True, family=p["font"], max_lines=2) if headline else []
        det_lines = _wrap_lines(detail, left_inner_w, 13.0, False, family=p["font"], max_lines=3) if detail else []
        h_need = (
            26.0
            + len(tag_lines) * 18.0 + (6.0 if tag_lines else 0.0)
            + len(head_lines) * (hsize * 1.24) + (6.0 if head_lines and det_lines else 0.0)
            + len(det_lines) * 18.0
        )
        left_layouts.append({
            "card": card, "is_f": is_f, "hsize": hsize,
            "tag_lines": tag_lines, "head_lines": head_lines, "det_lines": det_lines,
            "demand": max(86.0 if is_f else 74.0, h_need),
        })

    # Measure wrapped lines for every right card (title + all multi-line bullets, zero single-line truncation)
    right_layouts: list[dict] = []
    for i, card in enumerate(act_cards):
        is_primary = (i == 0)
        tsize = 15.0 if is_primary else 13.5
        bsize = 13.0
        title = str(card.get("title") or card.get("headline") or "").strip()
        raw_bullets = list(card.get("bullets") or ([] if not card.get("detail") else [card["detail"]]))[:4]
        title_lines = _wrap_lines(title, right_inner_w, tsize, True, family=p["font"], max_lines=2) if title else []
        wrapped_bullets: list[list[str]] = []
        for b in raw_bullets:
            btxt = f"· {b}" if len(raw_bullets) > 1 and not str(b).startswith(("·", "•", "-")) else str(b)
            wrapped_bullets.append(_wrap_lines(btxt, right_inner_w, bsize, False, family=p["font"], max_lines=3))
        total_b_lines = sum(len(bl) for bl in wrapped_bullets)
        t_lh = round(tsize * 1.32, 1)
        b_lh = 18.5
        b_gap = 5.0
        top_chrome = 38.0 if (is_primary and style_v == "dark_header_body") else 24.0
        h_need = (
            top_chrome
            + len(title_lines) * t_lh
            + (8.0 if title_lines and wrapped_bullets else 0.0)
            + total_b_lines * b_lh
            + max(0, len(wrapped_bullets) - 1) * b_gap
            + 18.0
        )
        right_layouts.append({
            "card": card, "is_primary": is_primary, "tsize": tsize, "bsize": bsize,
            "t_lh": t_lh, "b_lh": b_lh, "b_gap": b_gap,
            "title_lines": title_lines, "wrapped_bullets": wrapped_bullets,
            "demand": max(76.0, h_need),
        })

    # Expand canvas H gracefully up to max_h if wrapped content needs slightly more room (never truncate!)
    req_left = sum(x["demand"] for x in left_layouts) + gap_l * max(0, n_l - 1)
    req_right = sum(x["demand"] for x in right_layouts) + gap_r * max(0, n_r - 1)
    max_h_cap = max(430.0, float(spec.get("_max_height") or 460.0))
    needed_canvas_h = top_y + max(req_left, req_right) + 28.0
    if needed_canvas_h > H:
        H = min(max_h_cap, round(needed_canvas_h, 1))
        avail_h = H - top_y - 26.0
        els[0] = f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>'

    def _allocate_heights(demands: list[float], total_avail: float, gap: float) -> list[float]:
        n = len(demands)
        if n == 1:
            return [round(total_avail, 1)]
        usable = max(60.0 * n, total_avail - gap * (n - 1))
        sum_d = sum(demands) or 1.0
        if sum_d <= usable:
            # Distribute surplus proportionally while preserving demand floor
            surplus = usable - sum_d
            raw = [d + surplus * (d / sum_d) for d in demands]
        else:
            # Proportionally compress while keeping relative content weights intact
            scale = usable / sum_d
            raw = [d * scale for d in demands]
        out = [round(v, 1) for v in raw]
        out[-1] = round(usable - sum(out[:-1]), 1)
        return out

    # Organic S-curve region divider (drawn with final H)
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
    left_demands = [
        x["demand"] * (1.15 if (n_l == 2 and x["is_f"]) else 1.0)
        for x in left_layouts
    ]
    left_heights = _allocate_heights(left_demands, avail_h, gap_l)

    cy = top_y
    left_centers: list[float] = []
    src_anchor = (left_x + left_w, top_y + avail_h * 0.7)
    guide_color = p["risk"]
    for i, lay in enumerate(left_layouts):
        card = lay["card"]
        ch = left_heights[i]
        is_f = lay["is_f"]
        tone = str(card.get("tone") or ("risk" if is_f else "neutral"))
        col, soft = _tone_colors(tone, p)
        mid_y_i = round(cy + ch * 0.5, 1)
        left_centers.append(mid_y_i)
        if is_f:
            guide_color = col if col != p["border"] else p["risk"]
            els.append(f'<rect x="{left_x:.1f}" y="{cy:.1f}" width="{left_w:.1f}" height="{ch:.1f}" rx="8" fill="{soft}" stroke="{guide_color}" stroke-width="1.9"/>')
            src_anchor = (left_x + left_w, round(cy + ch * 0.52, 1))
        else:
            els.append(f'<rect x="{left_x:.1f}" y="{cy:.1f}" width="{left_w:.1f}" height="{ch:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.2"/>')
        hsize = lay["hsize"]
        tag_lines, head_lines, det_lines = lay["tag_lines"], lay["head_lines"], lay["det_lines"]
        h_lh = round(hsize * 1.22, 1)
        d_lh = 17.5
        t_lh_l = 17.5
        content_h = (
            len(tag_lines) * t_lh_l + (5.0 if tag_lines and head_lines else 0.0)
            + len(head_lines) * h_lh + (5.0 if head_lines and det_lines else 0.0)
            + len(det_lines) * d_lh
        )
        ty = cy + max(18.0, (ch - content_h) * 0.5) + 12.0
        for tl in tag_lines:
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{guide_color if is_f else p["muted"]}">{_esc(tl)}</text>')
            ty += t_lh_l
        if tag_lines and head_lines:
            ty += 5.0
        for hl in head_lines:
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{hsize:.1f}" font-weight="700" fill="{guide_color if is_f else p["ink"]}">{_esc(hl)}</text>')
            ty += h_lh
        if head_lines and det_lines:
            ty += 4.0
        for dl in det_lines:
            els.append(f'<text x="{left_x + 16:.1f}" y="{min(cy + ch - 8.0, ty):.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(dl)}</text>')
            ty += d_lh
        cy += ch + gap_l

    # Source anchor mode: "converge" collects ALL left cards via a right-side bracket; "focal" originates from single focal card;
    # "auto" converges whenever >=3 left cards form a multi-cause cluster (or converge_all=True / focal count != 1).
    source_mode = str(spec.get("source_mode") or "auto").strip().lower()
    use_converge = (
        source_mode == "converge"
        or bool(spec.get("converge_all"))
        or (source_mode == "auto" and n_l >= 2 and (n_l >= 3 or len(focal_indices) != 1))
    )
    if use_converge and n_l >= 2:
        bx = round(left_x + left_w + 14.0, 1)
        y_top_c, y_bot_c = left_centers[0], left_centers[-1]
        conv_y = round((y_top_c + y_bot_c) * 0.5, 1)
        # Draw subtle convergence collector bracket touching every left card right-center
        els.append(
            f'<polyline points="{left_x + left_w:.1f},{y_top_c:.1f} {bx:.1f},{y_top_c:.1f} '
            f'{bx:.1f},{y_bot_c:.1f} {left_x + left_w:.1f},{y_bot_c:.1f}" '
            f'fill="none" stroke="#64748B" stroke-width="1.8" stroke-linejoin="round"/>'
        )
        for mid_c in left_centers[1:-1]:
            els.append(
                f'<line x1="{left_x + left_w:.1f}" y1="{mid_c:.1f}" x2="{bx:.1f}" y2="{mid_c:.1f}" '
                f'stroke="#64748B" stroke-width="1.6"/>'
            )
        els.append(f'<circle cx="{bx:.1f}" cy="{conv_y:.1f}" r="4.0" fill="{guide_color}"/>')
        src_anchor = (bx, conv_y)

    # Right focal action cards: true wrap_text()-measured vertical height weighting & multi-line zero-truncation layout
    right_heights = _allocate_heights([x["demand"] for x in right_layouts], avail_h, gap_r)

    ry = top_y
    dst_anchor = (right_x, round(top_y + right_heights[0] * 0.5, 1))
    for i, lay in enumerate(right_layouts):
        ch = right_heights[i]
        is_primary = lay["is_primary"]
        tsize, bsize = lay["tsize"], lay["bsize"]
        t_lh, b_lh, b_gap = lay["t_lh"], lay["b_lh"], lay["b_gap"]
        title_lines = lay["title_lines"]
        wrapped_bullets = lay["wrapped_bullets"]
        if is_primary:
            els.extend(render_styled_card_svg(
                right_x, ry, right_w, ch,
                style_variant=style_v, accent_color=p["accent"], soft_fill=p["accent_soft"],
                border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=True,
            ))
            dst_anchor = (right_x, round(ry + ch * 0.50, 1))
        else:
            els.append(f'<rect x="{right_x:.1f}" y="{ry:.1f}" width="{right_w:.1f}" height="{ch:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.2"/>')
        hdr_ink = "#FFFFFF" if (is_primary and style_v == "dark_header_body") else (p["accent"] if is_primary else p["ink"])
        total_b_lines = sum(len(bl) for bl in wrapped_bullets)
        # Fit line heights gracefully inside ch if card was compressed slightly
        avail_text_h = ch - (42.0 if (is_primary and style_v == "dark_header_body") else 24.0)
        raw_text_h = (
            len(title_lines) * t_lh
            + (8.0 if title_lines and wrapped_bullets else 0.0)
            + total_b_lines * b_lh
            + max(0, len(wrapped_bullets) - 1) * b_gap
        )
        eff_b_lh = b_lh
        eff_b_gap = b_gap
        if raw_text_h > avail_text_h and total_b_lines > 0:
            shrink = max(0.84, avail_text_h / max(1.0, raw_text_h))
            eff_b_lh = max(15.5, round(b_lh * shrink, 1))
            eff_b_gap = max(2.0, round(b_gap * shrink, 1))
            raw_text_h = (
                len(title_lines) * t_lh
                + (6.0 if title_lines and wrapped_bullets else 0.0)
                + total_b_lines * eff_b_lh
                + max(0, len(wrapped_bullets) - 1) * eff_b_gap
            )
        if is_primary and style_v == "dark_header_body":
            ty = ry + 20.0
            for tl in title_lines[:1]:
                els.append(f'<text x="{right_x + 20:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{tsize:.1f}" font-weight="700" fill="{hdr_ink}">{_esc(tl)}</text>')
            by = ry + 50.0
        else:
            top_pad = max(16.0, (ch - raw_text_h) * 0.5)
            ty = ry + top_pad + tsize * 0.85
            for tl in title_lines:
                els.append(f'<text x="{right_x + 20:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{tsize:.1f}" font-weight="700" fill="{hdr_ink}">{_esc(tl)}</text>')
                ty += t_lh
            by = ty + (4.0 if title_lines else 0.0)
        body_ink = p["ink"] if is_primary else p["muted"]
        for bl in wrapped_bullets:
            for li, ln in enumerate(bl):
                lx = right_x + 20.0 + (10.0 if (li > 0 and bl[0].startswith(("· ", "• ", "- "))) else 0.0)
                els.append(f'<text x="{lx:.1f}" y="{min(ry + ch - 8.0, by):.1f}" font-family="{p["font"]}" font-size="{bsize:.0f}" fill="{body_ink}">{_esc(ln)}</text>')
                by += eff_b_lh
            by += eff_b_gap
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


# ============================================================================
# 5. ui.causal_loop (带正负极性 +/- 与 R+/B- 核心的系统因果回路图)
# ============================================================================

def causal_loop_svg(spec: dict, colors: dict, *, where: str = "causal_loop") -> tuple[str, float, float]:
    nodes = spec.get("nodes")
    if not isinstance(nodes, list) or not 3 <= len(nodes) <= 6:
        raise TemplateInputError(f"{where}: nodes requires 3..6 causal variables")
    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "solid_outline_white").strip().lower()
    W, H = float(spec.get("canvas_width", 1120)), min(430.0, max(360.0, float(spec.get("_max_height") or 405.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    cx, cy = W * 0.5, H * 0.5
    rx_orbit, ry_orbit = W * 0.34, H * 0.34
    nw, nh = (206.0, 68.0) if len(nodes) <= 4 else (184.0, 62.0)
    n = len(nodes)
    centers: list[tuple[float, float]] = []
    for i in range(n):
        ang = -math.pi / 2.0 + (2.0 * math.pi * i) / n
        centers.append((round(cx + rx_orbit * math.cos(ang), 1), round(cy + ry_orbit * math.sin(ang), 1)))

    def _box_edge(c_from: tuple[float, float], c_to: tuple[float, float], bw: float, bh: float) -> tuple[float, float]:
        dx, dy = c_to[0] - c_from[0], c_to[1] - c_from[1]
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            return c_from
        tx = (bw * 0.5 + 3.0) / abs(dx) if abs(dx) > 1e-6 else 1e9
        ty = (bh * 0.5 + 3.0) / abs(dy) if abs(dy) > 1e-6 else 1e9
        t = min(tx, ty)
        return (round(c_from[0] + dx * t, 1), round(c_from[1] + dy * t, 1))

    # Draw curved feedback arcs between consecutive nodes with exact de Casteljau tangent arrowheads
    links = spec.get("links") if isinstance(spec.get("links"), list) else []
    for i in range(n):
        j = (i + 1) % n
        a, b = centers[i], centers[j]
        mid = ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)
        # Bow slightly outward away from loop center for clean organic curvature
        ox, oy = mid[0] - cx, mid[1] - cy
        onorm = max(1e-6, math.hypot(ox, oy))
        bow = 42.0 if n <= 4 else 28.0
        ctrl_mid = (mid[0] + (ox / onorm) * bow, mid[1] + (oy / onorm) * bow)
        p_start = _box_edge(a, ctrl_mid, nw, nh)
        p_end = _box_edge(b, ctrl_mid, nw, nh)
        c1 = (round(p_start[0] + (ctrl_mid[0] - p_start[0]) * 0.65, 1), round(p_start[1] + (ctrl_mid[1] - p_start[1]) * 0.65, 1))
        c2 = (round(p_end[0] + (ctrl_mid[0] - p_end[0]) * 0.65, 1), round(p_end[1] + (ctrl_mid[1] - p_end[1]) * 0.65, 1))

        lk = links[i] if i < len(links) and isinstance(links[i], dict) else {}
        pol = str(lk.get("polarity") or "+").strip()
        is_neg = pol in {"-", "−", "neg", "B-"}
        is_delay = pol.lower() in {"delay", "//"}
        acol = p["risk"] if is_neg else (p["warn"] if is_delay else p["accent"])
        els.extend(render_bezier_curve_svg(
            [p_start, c1, c2, p_end], role="attention_guide",
            stroke=acol, stroke_width=2.6, dashed=is_delay, arrow_size=9.0,
        ))
        # Polarity badge near arc midpoint
        bx = round(0.125 * p_start[0] + 0.375 * c1[0] + 0.375 * c2[0] + 0.125 * p_end[0], 1)
        by = round(0.125 * p_start[1] + 0.375 * c1[1] + 0.375 * c2[1] + 0.125 * p_end[1], 1)
        sym = "−" if is_neg else ("//" if is_delay else "+")
        els.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="13" fill="#FFFFFF" stroke="{acol}" stroke-width="1.8"/>')
        els.append(f'<text x="{bx:.1f}" y="{by + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{acol}">{sym}</text>')

    # Center loop-polarity core emblem (R+ reinforcing / B- balancing)
    ltype = str(spec.get("loop_type") or "R+").strip()
    ltitle = str(spec.get("loop_title") or ("增强回路" if ltype.startswith("R") else "调节回路")).strip()
    is_bal = ltype.upper().startswith("B")
    lcol = p["risk"] if is_bal else p["accent"]
    lsoft = p["risk_soft"] if is_bal else p["accent_soft"]
    els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="54" fill="{lsoft}" stroke="{lcol}" stroke-width="2.2" stroke-dasharray="6 4"/>')
    els.append(f'<text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="22" font-weight="700" fill="{lcol}">{_esc(ltype)}</text>')
    els.append(f'<text x="{cx:.1f}" y="{cy + 20:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(ltitle, 96, 13, True))}</text>')

    # Draw variable cards cleanly on top
    for i, nd in enumerate(nodes):
        obj = nd if isinstance(nd, dict) else {"label": str(nd)}
        nx, ny = centers[i][0] - nw * 0.5, centers[i][1] - nh * 0.5
        is_hi = bool(obj.get("highlight") or obj.get("focal"))
        col, soft = _tone_colors(obj.get("tone") or ("risk" if is_hi else "neutral"), p)
        if col == p["border"]:
            col = p["accent"] if is_hi else p["dark"]
        els.extend(render_styled_card_svg(
            nx, ny, nw, nh,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=is_hi,
        ))
        lbl = str(obj.get("label") or obj.get("title") or "").strip()
        det = str(obj.get("detail") or "").strip()
        hdr_ink = "#FFFFFF" if (is_hi and style_v == "dark_header_body") else (col if is_hi else p["ink"])
        ty = ny + (20.0 if (is_hi and style_v == "dark_header_body") else (28.0 if det else nh * 0.56))
        els.append(f'<text x="{centers[i][0]:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(_fit(lbl, nw - 20, 14, True))}</text>')
        if det:
            els.append(f'<text x="{centers[i][0]:.1f}" y="{ny + nh - 13.0:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(det, nw - 20, 13))}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 6. ui.executive_dashboard (一页纸高管 RAG 信号灯驾驶舱)
# ============================================================================

def executive_dashboard_svg(spec: dict, colors: dict, *, where: str = "executive_dashboard") -> tuple[str, float, float]:
    kpis = spec.get("kpis")
    tracks = spec.get("tracks")
    if not isinstance(kpis, list) or not 2 <= len(kpis) <= 4:
        raise TemplateInputError(f"{where}: kpis requires 2..4 executive metrics")
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 6:
        raise TemplateInputError(f"{where}: tracks requires 2..6 RAG status rows")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    esc_bar = spec.get("escalation")
    esc_h = 42.0 if esc_bar else 0.0
    H = min(435.0, max(360.0, float(spec.get("_max_height") or 415.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    # Top KPI strip
    gap_k = 14.0
    kw = round((W - 24.0 - gap_k * (len(kpis) - 1)) / len(kpis), 1)
    kh = 88.0
    kx = 12.0
    for kp in kpis:
        hi = bool(kp.get("highlight"))
        col, soft = _tone_colors(kp.get("tone") or ("focus" if hi else "neutral"), p)
        if col == p["border"]:
            col = p["dark"]
        els.extend(render_styled_card_svg(
            kx, 8.0, kw, kh,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=7, is_focal=hi,
        ))
        els.append(f'<text x="{kx + 14:.1f}" y="31" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(_fit(kp.get("label") or "", kw - 28, 13, True))}</text>')
        els.append(f'<text x="{kx + 14:.1f}" y="66" font-family="{p["font"]}" font-size="23" font-weight="700" fill="{col if hi else p["ink"]}">{_esc(_fit(str(kp.get("value") or ""), kw - 28, 23, True))}</text>')
        delta = str(kp.get("delta") or "").strip()
        if delta:
            els.append(f'<text x="{kx + kw - 14:.1f}" y="64" text-anchor="end" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(_fit(delta, kw * 0.45, 13, True))}</text>')
        kx += kw + gap_k

    # Middle RAG status grid
    rag_top = 110.0
    rag_hdr = 32.0
    rag_avail = H - rag_top - rag_hdr - esc_h - (18.0 if esc_bar else 10.0)
    row_h = min(48.0, max(34.0, rag_avail / len(tracks)))
    c_x = [12.0, 210.0, 326.0, 500.0, 960.0]
    els.append(f'<rect x="12" y="{rag_top:.1f}" width="{W - 24:.1f}" height="{rag_hdr:.1f}" fill="{p["header"]}" rx="4"/>')
    for hx, hlbl in zip(c_x, ("业务模块", "RAG 状态", "核心进度/指标", "关键进展与偏差摘要", "责任人")):
        els.append(f'<text x="{hx + 12:.1f}" y="{rag_top + 21:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{hlbl}</text>')

    ry = rag_top + rag_hdr
    rag_map = {
        "green": (p["success"], p["success_soft"], "正常"),
        "ok": (p["success"], p["success_soft"], "正常"),
        "amber": (p["warn"], p["warn_soft"], "关注"),
        "yellow": (p["warn"], p["warn_soft"], "关注"),
        "warn": (p["warn"], p["warn_soft"], "关注"),
        "red": (p["risk"], p["risk_soft"], "阻塞"),
        "risk": (p["risk"], p["risk_soft"], "阻塞"),
    }
    for i, tr in enumerate(tracks):
        st = str(tr.get("status") or "green").strip().lower()
        scol, ssoft, slbl = rag_map.get(st, (p["success"], p["success_soft"], "正常"))
        row_bg = ssoft if st in {"red", "risk"} else ("#FFFFFF" if i % 2 == 0 else p["surface"])
        els.append(f'<rect x="12" y="{ry:.1f}" width="{W - 24:.1f}" height="{row_h:.1f}" fill="{row_bg}"/>')
        els.append(f'<line x1="12" y1="{ry + row_h:.1f}" x2="{W - 12:.1f}" y2="{ry + row_h:.1f}" stroke="{p["border"]}" stroke-width="1.0"/>')
        mid_y = ry + row_h * 0.5 + 4.5
        els.append(f'<text x="{c_x[0] + 12:.1f}" y="{mid_y:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(tr.get("domain") or "", 182, 13.5, True))}</text>')
        els.append(f'<circle cx="{c_x[1] + 22:.1f}" cy="{ry + row_h * 0.5:.1f}" r="6.5" fill="{scol}"/>')
        els.append(f'<text x="{c_x[1] + 36:.1f}" y="{mid_y:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{scol}">{_esc(tr.get("status_label") or slbl)}</text>')
        els.append(f'<text x="{c_x[2] + 12:.1f}" y="{mid_y:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(tr.get("metric") or "", 158, 13, True))}</text>')
        els.append(f'<text x="{c_x[3] + 12:.1f}" y="{mid_y:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"] if st in ("red", "risk") else p["muted"]}">{_esc(_fit(tr.get("summary") or "", 442, 13))}</text>')
        els.append(f'<text x="{c_x[4] + 12:.1f}" y="{mid_y:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(tr.get("owner") or "", 130, 13))}</text>')
        ry += row_h

    if esc_bar:
        ey = H - esc_h - 4.0
        etxt = esc_bar.get("title", str(esc_bar)) if isinstance(esc_bar, dict) else str(esc_bar)
        eright = f'{esc_bar.get("owner", "")} · {esc_bar.get("deadline", "")}'.strip(" ·") if isinstance(esc_bar, dict) else ""
        els.append(f'<rect x="12" y="{ey:.1f}" width="{W - 24:.1f}" height="{esc_h:.1f}" rx="6" fill="{p["risk_soft"]}" stroke="{p["risk"]}" stroke-width="1.5"/>')
        els.append(f'<text x="26" y="{ey + 26:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{p["risk"]}">{_esc(_fit("升级阻塞与求助：" + etxt, W - 240, 13.5, True))}</text>')
        if eright:
            els.append(f'<text x="{W - 26:.1f}" y="{ey + 26:.1f}" text-anchor="end" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(eright, 200, 13, True))}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 7. ui.governance_escalation (分级授权与升级路径图 L1–L4)
# ============================================================================

def governance_escalation_svg(spec: dict, colors: dict, *, where: str = "governance_escalation") -> tuple[str, float, float]:
    levels = spec.get("levels")
    if not isinstance(levels, list) or not 3 <= len(levels) <= 4:
        raise TemplateInputError(f"{where}: levels requires 3..4 governance escalation tiers")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(430.0, max(360.0, float(spec.get("_max_height") or 405.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    n = len(levels)
    gap = 28.0
    cw = round((W - 28.0 - gap * (n - 1)) / n, 1)
    ch = 192.0
    step_rise = 48.0 if n == 3 else 38.0
    base_y = H - ch - 28.0
    rects: list[tuple[float, float, float, float]] = []

    for i, lv in enumerate(levels):
        x = round(14.0 + i * (cw + gap), 1)
        y = round(base_y - i * step_rise, 1)
        rects.append((x, y, cw, ch))
        is_top = (i == n - 1)
        is_hi = bool(lv.get("highlight") or lv.get("focal"))
        col = p["risk"] if is_top else (p["accent"] if is_hi else p["dark"])
        soft = p["risk_soft"] if is_top else (p["accent_soft"] if is_hi else p["surface"])
        els.extend(render_styled_card_svg(
            x, y, cw, ch,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=(is_top or is_hi),
        ))
        tier = str(lv.get("tier") or f"L{i + 1}").strip()
        sla = str(lv.get("sla") or "").strip()
        role = str(lv.get("role") or "").strip()
        thresh = str(lv.get("threshold") or "").strip()
        scope = str(lv.get("scope") or "").strip()

        # Tier pill + SLA right tag
        els.append(f'<rect x="{x + 14:.1f}" y="{y + 18:.1f}" width="46" height="24" rx="12" fill="{col}"/>')
        els.append(f'<text x="{x + 37:.1f}" y="{y + 34.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(tier)}</text>')
        if sla:
            els.append(f'<text x="{x + cw - 14:.1f}" y="{y + 34.5:.1f}" text-anchor="end" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(_fit(sla, cw - 80, 13, True))}</text>')
        els.append(f'<text x="{x + 14:.1f}" y="{y + 74:.1f}" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(role, cw - 28, 15.5, True))}</text>')
        if thresh:
            els.append(f'<rect x="{x + 14:.1f}" y="{y + 88:.1f}" width="{cw - 28:.1f}" height="34" rx="6" fill="{soft}"/>')
            els.append(f'<text x="{x + 22:.1f}" y="{y + 110:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(_fit(thresh, cw - 44, 13, True))}</text>')
        if scope:
            els.append(f'<text x="{x + 14:.1f}" y="{y + 150:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(scope, cw - 28, 13))}</text>')

        # Stepped escalation arrow from card i -> card i+1
        if i > 0:
            px, py, pw, ph = rects[i - 1]
            sx, sy = px + pw, round(py + ph * 0.45, 1)
            ex, ey = x, round(y + ch * 0.55, 1)
            mx = round((sx + ex) * 0.5, 1)
            els.append(f'<polyline points="{sx:.1f},{sy:.1f} {mx:.1f},{sy:.1f} {mx:.1f},{ey:.1f} {ex - 7:.1f},{ey:.1f}" fill="none" stroke="{p["accent"]}" stroke-width="2.0"/>')
            poly, _ = render_tangent_arrowhead_svg((ex, ey), (1.0, 0.0), color=p["accent"], arrow_size=7.0, anchor="tip")
            els.append(poly)

    # Optional bottom review/reclaim feedback caption
    review_note = str(spec.get("review_loop") or "").strip()
    if review_note:
        els.append(f'<text x="14" y="{H - 8:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(_fit("升级与复核原则：" + review_note, W - 28, 13, True))}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 8. ui.data_lineage_flow (端到端数据/系统血缘流向图)
# ============================================================================

def data_lineage_flow_svg(spec: dict, colors: dict, *, where: str = "data_lineage_flow") -> tuple[str, float, float]:
    layers = spec.get("layers")
    links = spec.get("links") or []
    if not isinstance(layers, list) or not 3 <= len(layers) <= 4:
        raise TemplateInputError(f"{where}: layers requires 3..4 architectural lineage columns")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(435.0, max(360.0, float(spec.get("_max_height") or 410.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    n_l = len(layers)
    col_gap = 64.0 if n_l == 3 else 46.0
    col_w = round((W - 28.0 - col_gap * (n_l - 1)) / n_l, 1)
    hdr_h = 34.0
    body_top = 56.0
    body_h = H - body_top - 14.0

    # Compute all node frames first so wires draw cleanly underneath
    node_frames: dict[str, tuple[float, float, float, float]] = {}
    node_draw: list[tuple[dict, tuple[float, float, float, float], str]] = []
    for ci, lay in enumerate(layers):
        lx = round(14.0 + ci * (col_w + col_gap), 1)
        lcol, lsoft = _tone_colors(lay.get("tone") or ("accent" if ci == 1 else "neutral"), p)
        if lcol == p["border"]:
            lcol = p["header"]
        # Column band backdrop + header
        els.append(f'<rect x="{lx:.1f}" y="10" width="{col_w:.1f}" height="{hdr_h:.1f}" rx="6" fill="{lcol}"/>')
        els.append(f'<text x="{lx + col_w * 0.5:.1f}" y="32" text-anchor="middle" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="#FFFFFF">{_esc(_fit(lay.get("title") or f"层 {ci + 1}", col_w - 16, 13.5, True))}</text>')
        els.append(f'<rect x="{lx:.1f}" y="{body_top - 4:.1f}" width="{col_w:.1f}" height="{body_h + 8:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.0" stroke-dasharray="5 4"/>')

        lnodes = lay.get("nodes") or []
        if not isinstance(lnodes, list) or not 1 <= len(lnodes) <= 5:
            raise TemplateInputError(f"{where}: layer {ci} requires 1..5 nodes")
        ngap = 12.0
        nh = min(72.0, max(44.0, (body_h - 16.0 - ngap * (len(lnodes) - 1)) / len(lnodes)))
        total_nh = len(lnodes) * nh + ngap * (len(lnodes) - 1)
        ny = body_top + (body_h - total_nh) * 0.5
        for nd in lnodes:
            nid = str(nd.get("id") or nd.get("label"))
            fr = (lx + 12.0, round(ny, 1), col_w - 24.0, round(nh, 1))
            node_frames[nid] = fr
            node_draw.append((nd, fr, str(lay.get("tone") or "")))
            ny += nh + ngap

    # Draw smooth S-curve lineage wires with exact de Casteljau tangent arrowheads flush on borders
    for lk in links:
        u, v = str(lk.get("from") or ""), str(lk.get("to") or "")
        if u not in node_frames or v not in node_frames or u == v:
            continue
        fx, fy, fw, fh = node_frames[u]
        tx, ty, tw, th = node_frames[v]
        sx, sy = fx + fw, round(fy + fh * 0.5, 1)
        ex, ey = tx, round(ty + th * 0.5, 1)
        mx = round((sx + ex) * 0.5, 1)
        st = str(lk.get("style") or "solid").strip().lower()
        wcol = p["risk"] if st == "risk" else (p["accent"] if st == "focus" else "#64748B")
        els.extend(render_bezier_curve_svg(
            [(sx, sy), (mx, sy), (mx, ey), (ex, ey)],
            role="attention_guide", stroke=wcol, stroke_width=2.1 if st != "solid" else 1.7,
            dashed=(st in {"risk", "dashed"}), arrow_size=7.0,
        ))

    # Draw nodes crisply on top
    for nd, (nx, ny, nw, nh), ltone in node_draw:
        is_hi = bool(nd.get("highlight") or nd.get("focal"))
        col, soft = _tone_colors(nd.get("tone") or ("focus" if is_hi else ltone), p)
        if col == p["border"]:
            col = p["dark"]
        els.extend(render_styled_card_svg(
            nx, ny, nw, nh,
            style_variant=style_v, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=6, is_focal=is_hi,
        ))
        lbl = str(nd.get("label") or "").strip()
        sub = str(nd.get("sub") or nd.get("detail") or "").strip()
        hdr_ink = "#FFFFFF" if (is_hi and style_v == "dark_header_body") else (col if is_hi else p["ink"])
        ty = ny + (18.0 if (is_hi and style_v == "dark_header_body") else (nh * 0.44 if sub else nh * 0.58))
        els.append(f'<text x="{nx + 12:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_ink}">{_esc(_fit(lbl, nw - 24, 13.5, True))}</text>')
        if sub:
            els.append(f'<text x="{nx + 12:.1f}" y="{ny + nh - 10.0:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(sub, nw - 24, 13))}</text>')

    return _svg_wrap(W, H, els)


V037_BATCH_GENERATORS = {
    "organic_split_focus": organic_split_focus_svg,
    "milestone_wave": milestone_wave_svg,
    "issue_tree": issue_tree_svg,
    "bpmn_gateway_flow": bpmn_gateway_flow_svg,
    "causal_loop": causal_loop_svg,
    "executive_dashboard": executive_dashboard_svg,
    "governance_escalation": governance_escalation_svg,
    "data_lineage_flow": data_lineage_flow_svg,
}
