"""Batch 1 (and extensible v0.37+) High-ROI Visual Archetypes leveraging Analytical Curves & Live A* Route IR.

Batch 1 adds 4 native-editable SVG->PPTX UI blocks (expanding curated catalog 63 -> 67):
  1. organic_split_focus - 有机 S 曲线双区聚焦图 (left context/pain -> S-curve divider -> exact de Casteljau attention arc -> right focal action)
  2. milestone_wave      - 波浪形里程碑 / S-Curve 演进图 (smooth Bezier wave or S-curve + alternating milestone cards + tangent arrow)
  3. issue_tree          - 麦肯锡 MECE 横向议题树 (root contradiction -> 2..4 MECE branches -> right-aligned evidence/action column)
  4. bpmn_gateway_flow   - 带菱形网关与 A* 避障回退环的规范 BPMN 流程图 (Start/End, XOR/AND diamonds, live route_grid_orthogonal)
"""
from __future__ import annotations

import math
import sys
from functools import lru_cache
from itertools import pairwise, product
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

import presentation_route_ir as route_ir
from presentation_palette import label_ink
from presentation_ui_diagrams import FONT, _tint, text_width
from presentation_ui_styles import (
    render_bezier_curve_svg,
    render_kappa_curve_svg,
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

def _card_field(value, field, *, required=False):
    """Keep zero readings and identify malformed entries by their input path."""
    try:
        text = _panel_text(value)
    except TemplateInputError as exc:
        raise TemplateInputError(f"{field}: {exc}") from exc
    if required and not text:
        raise TemplateInputError(f"{field}: requires a complete label")
    return text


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
    max_h_cap = max(430.0, float(spec.get("_max_height") or 460.0))
    measure = _panel_measure()
    fit = _panel_breaker(measure)

    def complete(value, room, size, field, bold=False):
        label = _card_field(value, field)
        if len(label.splitlines()) > 1 or measure(label, size, bold) > room:
            raise TemplateInputError(f"{field}: cannot fit the complete label")
        return label

    def wrapped(value, room, size, field, bold=False):
        text = _card_field(value, field)
        if not text:
            return []
        lines = _wrap_lines(text, room, size, bold, family=p["font"])
        if ("".join("".join(lines).split()) == "".join(text.split())
                and all(measure(line, size, bold) <= room for line in lines)):
            return lines
        return _panel_lines(fit, text, size, room, field, bold=bold, limit=math.floor(max_h_cap / size))

    def reading(card, key, alias, path):
        return (_card_field(card.get(key), f"{path}.{key}")
                or _card_field(card.get(alias), f"{path}.{alias}"))

    # Zone headers
    ctx_title = complete(spec.get("context_title", "全局背景与核心症结"), left_w, 14, f"{where}.context_title", True)
    act_title = complete(spec.get("action_title", "唯一破局动作（视线落点）"), right_w, 14, f"{where}.action_title", True)
    els.append(f'<text x="{left_x:.1f}" y="30" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{p["muted"]}">{_esc(ctx_title)}</text>')
    els.append(f'<text x="{right_x:.1f}" y="30" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{_panel_ink(p["accent"], p["white"])}">{_esc(act_title)}</text>')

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
        path = f"{where}.context_cards[{i}]"
        if not isinstance(card, dict):
            raise TemplateInputError(f"{path}: expected a context card")
        tag = reading(card, "tag", "kicker", path)
        headline = reading(card, "headline", "title", path)
        detail = reading(card, "detail", "subtitle", path)
        hsize = 19.0 if (n_l <= 2 and is_f) else 16.5
        tag_lines = wrapped(tag, left_inner_w, 13.0, f"{path}.tag", True)
        head_lines = wrapped(headline, left_inner_w, hsize, f"{path}.headline", True)
        det_lines = wrapped(detail, left_inner_w, 13.0, f"{path}.detail")
        # The ink envelope is one em above the baseline and .3em below it.
        # Only repeated headline rows need the extra interline allowance.
        h_pitch = math.ceil(hsize * 1.45)
        head_height = hsize * 1.24 + (len(head_lines) - 1) * h_pitch if head_lines else 0.
        tag_gap = 7. if tag_lines and head_lines else 0.
        h_need = (
            26.0
            + len(tag_lines) * 18.0 + tag_gap
            + head_height + (6.0 if head_lines and det_lines else 0.0)
            + len(det_lines) * 18.0
        )
        left_layouts.append({
            "card": card, "is_f": is_f, "hsize": hsize, "h_pitch": h_pitch, "tag_gap": tag_gap,
            "tag_lines": tag_lines, "head_lines": head_lines, "det_lines": det_lines,
            "demand": max(86.0 if is_f else 74.0, h_need),
        })

    # Measure wrapped lines for every right card (title + all multi-line bullets, zero single-line truncation)
    right_layouts: list[dict] = []
    for i, card in enumerate(act_cards):
        is_primary = (i == 0)
        tsize = 15.0 if is_primary else 13.5
        bsize = 13.0
        path = f"{where}.action_cards[{i}]"
        if not isinstance(card, dict):
            raise TemplateInputError(f"{path}: expected an action card")
        title = reading(card, "title", "headline", path)
        raw_bullets = card.get("bullets", [])
        if not isinstance(raw_bullets, list):
            raise TemplateInputError(f"{path}.bullets: expected a list")
        detail = _card_field(card.get("detail"), f"{path}.detail")
        if detail:
            raw_bullets = [detail, *raw_bullets]
        if len(raw_bullets) * bsize > max_h_cap - top_y:
            raise TemplateInputError(f"{path}.bullets: complete list exceeds card capacity")
        title_lines = wrapped(title, right_inner_w, tsize, f"{path}.title", True)
        wrapped_bullets: list[list[str]] = []
        for j, value in enumerate(raw_bullets):
            field = f"{path}.bullets[{j}]"
            b = _card_field(value, field, required=True)
            btxt = f"· {b}" if len(raw_bullets) > 1 and not b.startswith(("·", "•", "-")) else b
            indent = 10 if btxt.startswith(("· ", "• ", "- ")) else 0
            wrapped_bullets.append(wrapped(btxt, right_inner_w - indent, bsize, field))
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
    needed_canvas_h = top_y + max(req_left, req_right) + 28.0
    if needed_canvas_h > H:
        H = min(max_h_cap, round(needed_canvas_h, 1))
        avail_h = H - top_y - 26.0
        els[0] = f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>'

    if req_left > avail_h or req_right > avail_h:
        field = "context_cards" if req_left > req_right else "action_cards (title / bullets)"
        raise TemplateInputError(f"{where}.{field}: complete content exceeds card capacity")

    def _allocate_heights(demands: list[float], total_avail: float, gap: float) -> list[float]:
        n = len(demands)
        if n == 1:
            return [round(total_avail, 1)]
        usable = max(60.0 * n, total_avail - gap * (n - 1))
        sum_d = sum(demands) or 1.0
        # Only the surplus is flexible. Do not compress measured lines.
        surplus = usable - sum_d
        raw = [d + surplus * (d / sum_d) for d in demands]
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
    div_lbl = complete(spec.get("divider_label"), 2 * min(div_x, W - div_x) - 12, 13, f"{where}.divider_label")
    if div_lbl:
        els.append(f'<text x="{div_x:.1f}" y="{H - 6:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(div_lbl)}</text>')

    # Left context cards
    left_demands = [
        x["demand"] * (1.15 if (n_l == 2 and x["is_f"]) else 1.0)
        for x in left_layouts
    ]
    if sum(left_demands) + gap_l * (n_l - 1) > avail_h:
        left_demands = [x["demand"] for x in left_layouts]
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
        bg = soft if is_f else p["surface"]
        tag_ink = _panel_ink(guide_color if is_f else p["muted"], bg)
        head_ink = _panel_ink(guide_color if is_f else p["ink"], bg)
        d_lh = 17.5
        t_lh_l = 17.5
        content_h = (
            len(tag_lines) * t_lh_l + lay["tag_gap"]
            + (h_lh + (len(head_lines) - 1) * lay["h_pitch"] if head_lines else 0.)
            + (5.0 if head_lines and det_lines else 0.0)
            + len(det_lines) * d_lh
        )
        ty = cy + max(18.0, (ch - content_h) * 0.5) + 12.0
        for tl in tag_lines:
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{tag_ink}">{_esc(tl)}</text>')
            ty += t_lh_l
        ty += lay["tag_gap"]
        for j, hl in enumerate(head_lines):
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{hsize:.1f}" font-weight="700" fill="{head_ink}">{_esc(hl)}</text>')
            ty += lay["h_pitch"] if j + 1 < len(head_lines) else h_lh
        if head_lines and det_lines:
            ty += 4.0
        for dl in det_lines:
            els.append(f'<text x="{left_x + 16:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(dl)}</text>')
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
        bg = (p["accent_soft"] if style_v == "soft_tinted_flat" else p["white"]) if is_primary else p["surface"]
        hdr_ink = (_panel_ink("#FFFFFF", p["accent"]) if is_primary and style_v == "dark_header_body"
                   else _panel_ink(p["accent"] if is_primary else p["ink"], bg))
        total_b_lines = sum(len(bl) for bl in wrapped_bullets)
        raw_text_h = (
            len(title_lines) * t_lh
            + (8.0 if title_lines and wrapped_bullets else 0.0)
            + total_b_lines * b_lh
            + max(0, len(wrapped_bullets) - 1) * b_gap
        )
        if is_primary and style_v == "dark_header_body":
            ty = ry + 20.0
            extra = max(0, len(title_lines) - 1) * t_lh
            if extra:
                els.append(f'<rect x="{right_x:.1f}" y="{ry + 28:.1f}" width="{right_w:.1f}" height="{extra:.1f}" fill="{p["accent"]}"/>')
            for tl in title_lines:
                els.append(f'<text x="{right_x + 20:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{tsize:.1f}" font-weight="700" fill="{hdr_ink}">{_esc(tl)}</text>')
                ty += t_lh
            by = ry + 50.0 + extra
        else:
            top_pad = max(16.0, (ch - raw_text_h) * 0.5)
            ty = ry + top_pad + tsize * 0.85
            for tl in title_lines:
                els.append(f'<text x="{right_x + 20:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="{tsize:.1f}" font-weight="700" fill="{hdr_ink}">{_esc(tl)}</text>')
                ty += t_lh
            by = ty + (4.0 if title_lines else 0.0)
        body_ink = _panel_ink(p["ink"] if is_primary else p["muted"], bg)
        for bl in wrapped_bullets:
            for li, ln in enumerate(bl):
                lx = right_x + 20.0 + (10.0 if (li > 0 and bl[0].startswith(("· ", "• ", "- "))) else 0.0)
                els.append(f'<text x="{lx:.1f}" y="{by:.1f}" font-family="{p["font"]}" font-size="{bsize:.0f}" fill="{body_ink}">{_esc(ln)}</text>')
                by += b_lh
            by += b_gap
        ry += ch + gap_r

    # Exact de Casteljau trimmed attention-guide Bezier curve from left edge -> right edge
    sx, sy = src_anchor
    dx, dy = dst_anchor
    mid_x = round((sx + dx) * 0.5, 1)
    guide_pts = [(sx, sy), (mid_x + 8.0, sy), (mid_x - 8.0, dy), (dx, dy)]
    arrow_size = 10.
    els.extend(render_bezier_curve_svg(
        guide_pts, role="attention_guide", stroke=guide_color, stroke_width=3.0, arrow_size=arrow_size,
    ))
    bridge_lbl = _card_field(spec.get("bridge_label"), f"{where}.bridge_label")
    if bridge_lbl:
        # Protect both base corners of the tangent arrowhead even on an
        # oblique approach. Leave the center unchanged on roomy diagrams.
        end = dx - math.hypot(1.28, .56) * arrow_size - 2
        room = end - sx - 5
        lines = _panel_lines(fit, bridge_lbl, 13, room - 16, f"{where}.bridge_label", bold=True, limit=2)
        pw = min(room, max(96.0, max(text_width(line, 13, True) for line in lines) + 26,
                           max(measure(line, 13, True) for line in lines) + 16))
        ph = 26.0 + (len(lines) - 1) * 19
        mid_x = min(mid_x, end - pw * .5)
        px = round(mid_x - pw * 0.5, 1)
        py = round((sy + dy) * 0.5 - ph * 0.5, 1)
        els.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="13" fill="{guide_color}"/>')
        for j, line in enumerate(lines):
            els.append(f'<text x="{mid_x:.1f}" y="{py + 17.5 + j * 19:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{_panel_ink("#FFFFFF", guide_color)}">{_esc(line)}</text>')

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

    curve_mode = str(spec.get("curve_mode") or ("kappa" if variant == "kappa_wave" else "bezier")).strip().lower()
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
        els.extend(render_bezier_curve_svg(
            curve_pts, role="attention_guide", stroke=p["accent"], stroke_width=3.6, arrow_size=10.5,
        ))
    else:
        # Smooth alternating wave passing cleanly through all milestone anchors
        amp = 30.0
        anchors = [(xs[i], round(mid_y + (-amp if i % 2 == 0 else amp), 1)) for i in range(n)]
        if curve_mode == "kappa":
            # G2 κ-Curve (Yan et al., SIGGRAPH 2017): match lead-in & lead-out slopes symmetrically
            # to adjacent interior segments so visual wave crests/troughs align cleanly on every milestone
            # node while passing through every waypoint at exact local maximum curvature (`<a:cubicBezTo>`).
            dx_seg = max(1.0, (xs[1] - xs[0]) if n >= 2 else 180.0)
            start_x = 20.0
            end_x = round(W - 20.0, 1)
            slope0 = (anchors[1][1] - anchors[0][1]) / dx_seg if n >= 2 else 0.0
            slope1 = (anchors[-2][1] - anchors[-1][1]) / dx_seg if n >= 2 else 0.0
            start_pt = (start_x, round(anchors[0][1] + slope0 * (xs[0] - start_x), 1))
            end_pt = (end_x, round(anchors[-1][1] + slope1 * (end_x - xs[-1]), 1))
            all_pts = [start_pt, *anchors, end_pt]
            els.extend(render_kappa_curve_svg(
                all_pts, role="attention_guide", stroke=p["accent"], stroke_width=3.6, arrow_size=10.5,
            ))
        else:
            start_pt = (26.0, round(mid_y + 18.0, 1))
            end_pt = (W - 22.0, round(anchors[-1][1] - 10.0, 1))
            all_pts = [start_pt, *anchors, end_pt]
            # Build Catmull-Rom-style horizontal-tangent cubic Bezier spline through all_pts (3k + 1 points)
            curve_pts = [all_pts[0]]
            for i in range(len(all_pts) - 1):
                a, b = all_pts[i], all_pts[i + 1]
                dx = (b[0] - a[0]) * 0.42
                curve_pts.extend([(round(a[0] + dx, 1), a[1]), (round(b[0] - dx, 1), b[1]), b])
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
        # The native card draws a header on every milestone, including the
        # unhighlighted ones. Resolve foreground against its actual fill.
        if style_v == "dark_header_body":
            hdr_ink = label_ink(col if is_hi else p["ink"])
            py0 = cy + 18.0
        else:
            hdr_ink = p["accent"] if is_hi else p["muted"]
            py0 = cy + 24.0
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


def _panel_size(spec, height, where):
    """Use local, unsquashed SVG units for a measured diagram slot."""
    from presentation_ui_diagrams import _width

    width = _width(spec) if "canvas_width" in spec else 1120
    limit = spec.get("_max_height", height)
    if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not 0 < limit < math.inf:
        raise TemplateInputError(f"{where}: insufficient or invalid height")
    return width, math.floor(min(height, limit))


def _panel_text(value):
    # Zero is a reading. Ellipses from a best-effort fitter lose data.
    if isinstance(value, (dict, list, bool)) or isinstance(value, float) and not math.isfinite(value):
        raise TemplateInputError("expected a finite reading or text label")
    return "" if value is None else str(value).strip()


def _panel_measure():
    from presentation_ui_diagrams import _track_measure

    measure = _track_measure()

    @lru_cache(maxsize=256)
    def width(text, size=13, bold=True):
        return math.ceil(max(text_width(text, size, bold), measure(text, size, bold))) if text else 0

    return width


def _panel_label(els, lines, x, cy, ink, size=13, *, bold=True, anchor="middle"):
    """Center complete labels in the measured line bands. Each line stays editable."""
    pitch = math.ceil(size * 1.45)
    for i, line in enumerate(lines):
        baseline = cy + (i - (len(lines) - 1) / 2) * pitch + size * .30
        els.append(f'<text x="{x:.1f}" y="{baseline:.1f}" text-anchor="{anchor}" font-family="{FONT}" '
                   f'font-size="{size}" font-weight="{700 if bold else 400}" fill="{ink}">{_esc(line)}</text>')


# ============================================================================
# 3. ui.issue_tree (麦肯锡 MECE 横向议题树)
# ============================================================================

def _panel_breaker(measure):
    """Use the same line and quantity boundaries as the other diagram families."""
    from presentation_ui_diagrams import _FORK_QUANTITY, _fork_quantity_lines
    from presentation_ui_topologies_ext import _diagram_breaker

    split = _diagram_breaker()

    @lru_cache(maxsize=512)
    def fit(text, size, width, limit, field, bold=False):
        lines = split(text, size, width, limit, field, bold)
        if 1 < len(lines) <= 3:
            lines = _fork_quantity_lines(text, lines, size, width, bold, measure)
            # A balanced split alone cannot prove the unit stayed beside the
            # reading. If no such break fits, require a wider column instead.
            cuts = [len("".join("".join(lines[:i]).split())) for i in range(1, len(lines))]
            for match in _FORK_QUANTITY.finditer(text):
                first = len("".join(text[:match.start()].split()))
                last = first + len("".join(match.group().split()))
                if any(first < cut < last for cut in cuts):
                    raise TemplateInputError(f"{field}: cannot fit the complete quantity in the column")
        return lines

    return fit


def _panel_lines(fit, value, size, width, field, *, bold=False, limit=3):
    """Keep a complete label, including quantities, inside its measured band."""
    text = _panel_text(value)
    if not text:
        return []
    # Balancing may overhang punctuation at one width but not at the next.
    # Try at most half an em of nearby insets, always at the original size.
    room = math.floor(width)
    first_error = None
    for inset in range(math.ceil(size / 2)):
        try:
            lines = fit(text, size, room - inset, limit, field, bold)
        except TemplateInputError as exc:
            if not inset:
                first_error = exc
            continue
        if "".join("".join(lines).split()) != "".join(text.split()):
            raise TemplateInputError(f"{field}: cannot fit the complete label")
        return lines
    raise first_error or TemplateInputError(f"{field}: insufficient label width")


def _panel_tracks(fields, width, fit, where):
    """Measured width options at successive line budgets. Rows share the same column."""
    def evaluate(w, budget):
        return [fit(text, size, w - pad, min(budget, n), where, bold)
                for text, size, bold, pad, n in fields]

    best = {}
    for budget in range(1, 1 + max(f[-1] for f in fields)):
        lo, hi = 1, width
        # Punctuation and balancing can change where a break falls. Retain
        # only widths actually witnessed to fit, with their complete lines.
        try:
            lines = evaluate(hi, budget)
        except TemplateInputError:
            continue
        while lo < hi:
            mid = (lo + hi) // 2
            try:
                lines = evaluate(mid, budget)
                hi = mid
            except TemplateInputError:
                lo = mid + 1
        best.setdefault(hi, lines)
    return best.items()


def _panel_ink(color, background):
    from presentation_palette import contrast_ratio

    return color if contrast_ratio(color, background) >= 4.5 else label_ink(background)


def _panel_pair(title, tag, width, size, bold, tag_size, fit, measure, where, *, badge):
    """Try an inline label or a second text band. Neither may cover the other."""
    pitch = math.ceil(1.45 * size)
    tag_w = (measure(tag, tag_size) + (16 if badge else 0)) if tag else 0
    if tag_w > width or len(tag.splitlines()) > 1:
        raise TemplateInputError(f"{where}: cannot fit the full trailing label")
    candidates = []
    for separate in ([False, True] if tag else [False]):
        room = width if separate or not tag else width - tag_w - 12
        try:
            lines = fit(title, size, room, 3, where, bold)
        except TemplateInputError:
            continue
        # Keep a full line of vertical clearance below a pill, including on
        # consecutive rows. The badge height is 24 px.
        height = len(lines) * pitch
        if tag:
            height = height + 28 if separate else max(24, height)
        candidates.append((height, len(lines), separate, lines, tag_w))
    if not candidates:
        raise TemplateInputError(f"{where}: cannot fit the complete title and trailing label")
    return min(candidates)


def _panel_pair_svg(els, pair, tag, x, y, width, ink, size, bold, tag_ink, tag_size, *, badge=None):
    h, _, separate, lines, tag_w = pair
    _panel_label(els, lines, x, y - (14 if separate else 0), ink, size, bold=bold, anchor="start")
    if tag:
        cy = y + (h - 24) / 2 if separate else y
        if badge:
            els.append(f'<rect x="{x + width - tag_w:.1f}" y="{cy - 12:.1f}" width="{tag_w}" height="24" '
                       f'rx="12" fill="{badge}" stroke="{tag_ink}" stroke-width="1"/>')
            tag_ink = _panel_ink(tag_ink, badge)
        _panel_label(els, [tag], x + width - tag_w / 2, cy, tag_ink, tag_size)


def _tree_labels(spec, where):
    root = spec.get("root")
    branches = spec.get("branches")
    if isinstance(root, str):
        root = {"title": root}
    if not isinstance(root, dict) or not _panel_text(root.get("title")):
        raise TemplateInputError(f"{where}: root with non-empty title is required")
    if not isinstance(branches, list) or not 2 <= len(branches) <= 4:
        raise TemplateInputError(f"{where}: branches requires 2..4 MECE primary branches")

    def joined(record, keys):
        return " · ".join(x for k in keys if (x := _panel_text(record.get(k))))

    groups = []
    for i, br in enumerate(branches):
        if not isinstance(br, dict) or not _panel_text(br.get("title")):
            raise TemplateInputError(f"{where}.branches[{i}]: branch title is required")
        leaves = br.get("leaves")
        if not isinstance(leaves, list) or not 1 <= len(leaves) <= 3:
            raise TemplateInputError(f"{where}.branches[{i}]: each branch requires 1..3 leaves")
        names = []
        for j, item in enumerate(leaves):
            leaf = item if isinstance(item, dict) else {"text": item}
            title = joined(leaf, ("title", "text"))
            if not title:
                raise TemplateInputError(f"{where}.branches[{i}].leaves[{j}]: text is required")
            tag = joined(leaf, ("metric", "status", "owner"))
            names.append((title, tag, leaf.get("tone")))
        hi = bool(br.get("highlight") or br.get("focal"))
        groups.append((_panel_text(br["title"]), joined(br, ("subtitle", "weight")), hi, names))
    return (_panel_text(root["title"]), _panel_text(root.get("subtitle"))), groups


def _tree_plan(root, groups, headers, width, height, dark, where):
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    gap = max(24, min(48, width // 20))
    usable = width - 20 - 2 * gap
    root_fields = [(headers[0], 13, True, 4, 2), (root[0], 14.5, True, 28, 3), (root[1], 13, False, 28, 3)]
    branch_fields = [(headers[1], 13, True, 4, 2)]
    for title, sub, _, _ in groups:
        branch_fields.extend([(title, 13.5, True, 28, 1 if dark else 3), (sub, 13, False, 28, 3)])
    first = _panel_tracks(root_fields, usable, fit, where)
    second = _panel_tracks(branch_fields, usable, fit, where)
    best = None
    for (w1, left), (w2, mid) in product(first, second):
        w3 = usable - w1 - w2
        try:
            right = fit(headers[2], 13, w3 - 4, 2, where, True)
            rows = []
            for i, (_, _, _, leaves) in enumerate(groups):
                branch = mid[1 + i * 2:3 + i * 2]
                branch_h = 20 * sum(map(len, branch)) + (22 if dark else 16)
                pairs = [_panel_pair(title, tag, w3 - 24, 16.5, False, 13, fit, measure, where, badge=True)
                         for title, tag, _ in leaves]
                leaves_h = sum(pair[0] + 14 for pair in pairs) + 8 * (len(leaves) - 1)
                rows.append((max(branch_h, leaves_h), branch, pairs))
        except TemplateInputError:
            continue
        heads = left[0], mid[0], right
        header = 19 * max(map(len, heads)) + 14
        root_h = 24 + 22 * (len(left[1]) + len(left[2]))
        required = header + max(root_h, sum(row[0] for row in rows) + 12 * (len(rows) - 1)) + 10
        if required > height:
            continue
        line_count = sum(map(len, left + mid + [right])) + sum(
            pair[1] + int(pair[2]) for _, _, pairs in rows for pair in pairs)
        loss = (line_count, required, -w3)
        if best is None or loss < best[0]:
            best = loss, (w1, w2, w3), gap, heads, header, root_h, left, rows
    if best is None:
        raise TemplateInputError(f"{where}: cannot fit three complete tree levels within {width}x{height}px")
    return best[1:]


def issue_tree_svg(spec: dict, colors: dict, *, where: str = "issue_tree") -> tuple[str, float, float]:
    root, groups = _tree_labels(spec, where)
    p = _pal(colors)
    style = str(spec.get("card_style") or spec.get("style_variant") or "left_accent_white").strip().lower()
    dark = style == "dark_header_body"
    width, height = _panel_size(spec, 440 if "_max_height" in spec else 410, where)
    headers = [str(spec.get(field) or default) for field, default in (
        ("root_col_title", "核心议题 / 主要矛盾"), ("branch_col_title", "MECE 一级拆解"),
        ("right_col_title", "子假设 · 证据 / 破局动作"))]
    (w1, w2, w3), gap, heads, top, root_h, left, rows = _tree_plan(
        root, groups, headers, width, height, dark, where)
    # Split any spare height proportionally between the branch bands. Keep the
    # leaf gaps and bus indentation independent of the number of descendants.
    x1, x2, x3 = 10, 10 + w1 + gap, 10 + w1 + w2 + 2 * gap
    extra = height - top - 10 - 12 * (len(rows) - 1) - sum(row[0] for row in rows)
    total = sum(len(row[2]) for row in rows)
    els = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>']
    for x, lines, col in zip((x1, x2, x3), heads, (p["muted"], p["muted"], p["accent"])):
        _panel_label(els, lines, x, top / 2, _panel_ink(col, p["white"]), anchor="start")

    def wire(a, b, color, arrow=False):
        x, y = b
        els.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{x - (6 if arrow else 0):.1f}" '
                   f'y2="{y:.1f}" stroke="{color}" stroke-width="1.6"/>')
        if arrow:
            els.append(render_tangent_arrowhead_svg((x, y), (1, 0), color=color, arrow_size=7, anchor="tip")[0])

    centers = []
    y = top
    for (_, _, hi, leaves), (minimum, branch, pairs) in zip(groups, rows):
        band_h = minimum + extra * len(leaves) / total
        cy = y + band_h / 2
        col = p["accent"] if hi else p["dark"]
        soft = p["accent_soft"] if hi else p["surface"]
        centers.append((cy, col))
        title, sub = branch
        h = min(band_h, max(78, 20 * (len(title) + len(sub)) + 22))
        els.extend(render_styled_card_svg(
            x2, cy - h / 2, w2, h, style_variant=style, accent_color=col,
            soft_fill=soft, border_color=p["border"],
            dark_color=p["ink"], rx=6, is_focal=hi,
        ))
        head = cy - h / 2 + 14 if dark else cy - 10 * len(sub)
        bg = soft if style == "soft_tinted_flat" else p["white"]
        ink = label_ink(col if hi else p["ink"]) if dark else _panel_ink(col, bg)
        _panel_label(els, title, x2 + 14, head, ink, 13.5, anchor="start")
        _panel_label(els, sub, x2 + 14, cy + (14 if dark else 10 * len(title)),
                     _panel_ink(p["muted"], bg), bold=False, anchor="start")

        ys = []
        ly = y
        spare = (band_h - 8 * (len(leaves) - 1) - sum(pair[0] for pair in pairs)) / len(leaves)
        for (_, tag, tone), pair in zip(leaves, pairs):
            h = pair[0] + spare
            mid = ly + h / 2
            ys.append(mid)
            stroke, fill = _tone_colors(tone or ("accent" if hi else "neutral"), p)
            els.append(f'<rect x="{x3}" y="{ly:.1f}" width="{w3}" height="{h:.1f}" rx="5" '
                       f'fill="#FFFFFF" stroke="{stroke}" stroke-width="{1.4 if hi else 1.1}"/>')
            _panel_pair_svg(els, pair, tag, x3 + 12, mid, w3 - 24, p["ink"], 16.5, False,
                            stroke, 13, badge=fill)
            ly += h + 8
        bus = x3 - gap / 2
        wire((x2 + w2, cy), (bus, cy), col)
        if len(ys) > 1:
            wire((bus, ys[0]), (bus, ys[-1]), col)
        for mid in ys:
            wire((bus, mid), (x3, mid), col, True)
        y += band_h + 12

    center = (centers[0][0] + centers[-1][0]) / 2
    root_h = min(height - top - 10, max(102, root_h))
    center = min(height - 10 - root_h / 2, max(top + root_h / 2, center))
    els.append(f'<rect x="{x1}" y="{center - root_h / 2:.1f}" width="{w1}" height="{root_h}" '
               f'rx="8" fill="{p["header"]}" stroke="{p["dark"]}" stroke-width="1.5"/>')
    _panel_label(els, left[1], x1 + 14, center - 11 * len(left[2]), "#FFFFFF", 14.5, anchor="start")
    _panel_label(els, left[2], x1 + 14, center + 11 * len(left[1]), "#CBD5E1", bold=False, anchor="start")
    bus = x2 - gap / 2
    wire((x1 + w1, center), (bus, center), p["dark"])
    wire((bus, min(center, centers[0][0])), (bus, max(center, centers[-1][0])), p["dark"])
    for mid, col in centers:
        wire((bus, mid), (x2, mid), col, True)
    return _svg_wrap(width, height, els)


# ============================================================================
# 4. ui.bpmn_gateway_flow (带菱形网关与 A* 避障回退环的规范 BPMN 流程图)
# ============================================================================

_BPMN_BACK = {"return", "back", "rework", "risk", "reject"}
_BPMN_GRID = 4


def _bpmn_input(spec, where):
    raw, edges = spec.get("nodes"), spec.get("edges")
    if not isinstance(raw, list) or not 3 <= len(raw) <= 8:
        raise TemplateInputError(f"{where}: nodes requires 3..8 BPMN nodes")
    if not isinstance(edges, list) or not 2 <= len(edges) <= 14:
        raise TemplateInputError(f"{where}: edges requires 2..14 sequence flows")
    nodes = {}
    for i, nd in enumerate(raw):
        if not isinstance(nd, dict):
            raise TemplateInputError(f"{where}.nodes[{i}]: expected node object")
        key = _panel_text(nd.get("id", f"n{i}"))
        if not key or key in nodes:
            raise TemplateInputError(f"{where}.nodes[{i}]: expected a unique non-empty id")
        kind = _panel_text(nd.get("kind", "task")).lower()
        if kind not in {"task", "start", "end", "gateway_xor", "gateway_and"}:
            raise TemplateInputError(f"{where}.nodes[{i}]: unknown node kind {kind!r}")
        lane = _panel_text(nd.get("lane", 0))
        if lane not in {"0", "1"}:
            raise TemplateInputError(f"{where}.nodes[{i}]: lane must be 0 or 1")
        label = _panel_text(nd.get("label", key))
        if not label:
            raise TemplateInputError(f"{where}.nodes[{i}]: label is required")
        nodes[key] = dict(nd, id=key, kind=kind, label=label, owner=_panel_text(nd.get("owner")), lane=int(lane))
    if not any(n["lane"] == 0 for n in nodes.values()):
        raise TemplateInputError(f"{where}: primary lane has no nodes")
    links = []
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise TemplateInputError(f"{where}.edges[{i}]: expected edge object")
        u, v = _panel_text(edge.get("from")), _panel_text(edge.get("to"))
        if u not in nodes or v not in nodes or u == v:
            raise TemplateInputError(f"{where}.edges[{i}]: expected distinct, known endpoints")
        label = _panel_text(edge.get("label"))
        if len(label.splitlines()) > 1:
            raise TemplateInputError(f"{where}.edges[{i}]: cannot fit a multiline connector label")
        links.append((u, v, _panel_text(edge.get("style")).lower(), label))
    return nodes, links


def _bpmn_bands(row, lower, gaps, fit, width, style, where):
    """At most two measured wrap variants per node and 2**8 lane arrangements."""
    pitch = _BPMN_GRID
    options = []
    for nd in row:
        task = nd["kind"] == "task"
        dark = task and style == "dark_header_step"
        fields = [(nd["label"], 13, True, 0, 1 if dark else 2), (nd["owner"], 13, False, 0, 2)]
        choices = []
        for text_w, (title, owner) in _panel_tracks(fields, width, fit, where):
            text_h = 19 * (len(title) + len(owner))
            if task:
                # All four ports must lie on the routing grid.
                hw = max(32, pitch * math.ceil((text_w + 20) / (2 * pitch)))
                hh = max(32, pitch * math.ceil((text_h + (26 if dark else 16)) / (2 * pitch)))
            else:
                hw = hh = 28 if nd["kind"].startswith("gateway") else 20
            choices.append({"hw": hw, "hh": hh, "extent": max(hw, math.ceil(text_w / 2)), "title": title,
                            "owner": owner, "task": task, "text_w": text_w, "text_h": text_h,
                            "above": nd["id"] in lower})
        options.append(choices)

    best = None
    for bands in product(*options):
        xs = []
        for i, b in enumerate(bands):
            if not i:
                x = b["extent"] + 8
            else:
                prev = bands[i - 1]
                gap = gaps.get((row[i - 1]["id"], row[i]["id"]), 24)
                x = xs[-1] + max(prev["hw"] + gap + b["hw"], prev["extent"] + b["extent"] + 8)
            xs.append(math.ceil(x / pitch) * pitch)
        free = width - 8 - xs[-1] - bands[-1]["extent"]
        if free < 0:
            continue
        depths = [max(b["hh"] + (b["text_h"] + 8 if not b["task"] and b["above"] == above else 0)
                      for b in bands) for above in (True, False)]
        loss = (sum(depths), sum(b["text_h"] for b in bands), -free)
        if best is None or loss < best[0]:
            best = loss, bands, xs, free, depths
    if best is None:
        raise TemplateInputError(f"{where}: cannot fit BPMN labels, cards and ports within {width}px")
    _, bands, xs, free, depths = best
    # Spread surplus over the gaps with half a gap at either end.
    for i, b in enumerate(bands):
        b["cx"] = xs[i] + pitch * math.floor(free * (i + .5) / (len(xs) * pitch))
    return bands, depths


def _bpmn_layout(nodes, links, headers, width, height, style, measure, where):
    """Solve independent horizontal lanes, reserving caption space and labelled edges."""
    pitch = _BPMN_GRID
    fit = _panel_breaker(measure)
    gaps = {(u, v): measure(lbl) + 16 + 28 for u, v, _, lbl in links if lbl}
    lower = {u for u, v, _, _ in links if nodes[u]["lane"] < nodes[v]["lane"]}
    lower.update(v for u, v, _, _ in links if nodes[u]["lane"] > nodes[v]["lane"])
    layouts = []
    for lane, header in enumerate(headers):
        row = [n for n in nodes.values() if n["lane"] == lane]
        if measure(header) + 24 > width or len(header.splitlines()) > 1:
            raise TemplateInputError(f"{where}: cannot fit lane {lane} heading")
        bands, (top, bottom) = _bpmn_bands(row, lower, gaps, fit, width, style, f"{where}.lane[{lane}]")
        top += (30 if header else 0) + 8
        if any(nodes[u]["lane"] == lane and (style_name in _BPMN_BACK or
               (nodes[v]["lane"] == lane and list(nodes).index(u) > list(nodes).index(v)))
               for u, v, style_name, _ in links):
            top += 40
        layouts.append((row, bands, top, bottom + 8))

    spare = height - sum(top + bottom + pitch for _, _, top, bottom in layouts)
    if spare < 0:
        raise TemplateInputError(f"{where}: cannot fit BPMN lanes, labels and return lines into {height}px")
    frames, captions, dividers = {}, {}, []
    y = 0
    for row, bands, top, bottom in layouts:
        dividers.append(y)
        cy = math.ceil((y + top + spare / (2 * len(layouts))) / pitch) * pitch
        for nd, b in zip(row, bands):
            key, cx, hw, hh = nd["id"], b["cx"], b["hw"], b["hh"]
            frames[key] = (cx - hw, cy - hh, hw * 2, hh * 2)
            if not b["task"]:
                offset = hh + 8 + b["text_h"] / 2
                center = cy + (-offset if b["above"] else offset)
            else:
                center = cy
            captions[key] = (center, b)
        y += top + bottom + pitch + spare / len(layouts)
    return frames, captions, dividers


def _bpmn_paths(nodes, links, frames, captions, obstacles, width, height, where):
    """Reserve ports and obstacles including label boxes. Never silently skip a failed edge."""
    pitch = _BPMN_GRID
    for key, (cy, b) in captions.items():
        if not b["task"]:
            x, _, w, _ = frames[key]
            obstacles.append((x + (w - b["text_w"]) / 2, cy - b["text_h"] / 2, b["text_w"], b["text_h"]))

    def port(key, side):
        x, y, w, h = frames[key]
        nx, ny = route_ir.PORT_OUTWARD_NORMAL[side]
        return int((x + (1 + nx) * w / 2) / pitch), int((y + (1 + ny) * h / 2) / pitch)

    def forbidden(box, pad):
        x, y, w, h = box
        return (math.floor((x - pad) / pitch), math.floor((y - pad) / pitch),
                math.ceil((x + w + pad) / pitch), math.ceil((y + h + pad) / pitch))

    # The caller starts obstacles with the node frames in insertion order.
    # Only the matching normal stub may pass through its own 4px padding.
    node_indices = {key: index for index, key in enumerate(frames)}
    blocked = [forbidden(box, 4) for box in obstacles]
    used, paths, wires = set(), [], []
    for i, (u, v, style, label) in enumerate(links):
        dx = port(v, "top")[0] - port(u, "top")[0]
        dy = nodes[v]["lane"] - nodes[u]["lane"]
        if dy > 0:
            options = [("bottom", "top"), ("bottom", "left" if dx >= 0 else "right")]
        elif dy < 0:
            options = [("right" if dx >= 0 else "left", "bottom"), ("top", "bottom")]
        elif style in _BPMN_BACK or dx < 0:
            options = [("top", "top"), ("bottom", "bottom")]
        else:
            options = [("right", "left"), ("bottom", "bottom"), ("top", "top")]

        for fp, tp in options:
            if (u, fp) in used or (v, tp) in used:
                continue
            # Keep a return loop high enough for its caption.
            stub = 9 if fp == tp and label else 3
            route = route_ir.route_grid_orthogonal(
                grid_max=(width // pitch - 1, height // pitch - 1),
                start=port(u, fp), end=port(v, tp), blocked_rects_inclusive=blocked,
                from_port=fp, to_port=tp, port_stub_cells=stub,
                port_owners=(node_indices[u], node_indices[v]),
            )
            if route["status"] == "SEARCH_INCOMPLETE":
                raise TemplateInputError(f"{where}.edges[{i}]: route search incomplete")
            if route["status"] != "ROUTED":
                continue
            points = [(x * pitch, y * pitch) for x, y in route["waypoints"]]
            valid = route_ir.validate_route_ir(dict(route, schema_version=route_ir.ROUTE_IR_SCHEMA,
                                                     id=str(i), from_id=u, to_id=v, from_port=fp, to_port=tp))
            if not valid["valid"] or math.dist(*points[-2:]) < 10:
                continue
            if any(route_ir.orthogonal_segment_intersects_box(a, b, box) for a, b in pairwise(points)
                   for box in obstacles):
                continue
            if any(route_ir.orthogonal_segment_intersects_box(a, b, wire, clearance=4)
                   for a, b in pairwise(points) for wire in wires):
                continue
            used.update(((u, fp), (v, tp)))
            paths.append(points)
            # A* cannot reuse a previous wire as a shortcut.
            for a, b in pairwise(points):
                wires.append((min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]), abs(a[1] - b[1])))
                blocked.append(forbidden(wires[-1], 0))
            break
        else:
            raise TemplateInputError(f"{where}.edges[{i}]: cannot fit an unobstructed route for {u} to {v}")
    return paths


def _bpmn_badge(path, paths, occupied, width, height, badge_w, where):
    """Find a free interval on this wire. Keep the actual arrowhead and every other wire visible."""
    segments = list(pairwise(path))
    for a, b in sorted(segments, key=lambda pair: -math.dist(*pair)):
        length = math.dist(a, b)
        along = badge_w if a[1] == b[1] else 24
        room = length - along - 24
        if room < 0:
            continue
        for i in range(1 + 2 * int(room / 8)):
            shift = ((i + 1) // 2) * (-4 if i % 2 else 4)
            x = (a[0] + b[0] - badge_w) / 2 + shift * (b[0] - a[0]) / length
            y = (a[1] + b[1] - 24) / 2 + shift * (b[1] - a[1]) / length
            if min(x, y, width - x - badge_w, height - y - 24) < 4:
                continue
            if any(x < u + w + 8 and u < x + badge_w + 8 and y < v + h + 8 and v < y + 32
                   for u, v, w, h in occupied):
                continue
            box = (x, y, badge_w, 24)
            if any(route_ir.orthogonal_segment_intersects_box(c, d, box, clearance=5)
                   for p in paths for c, d in pairwise(p) if p is not path or (c, d) != (a, b)):
                continue
            occupied.append(box)
            return x, y
    raise TemplateInputError(f"{where}: cannot fit edge label without obscuring the route")


def bpmn_gateway_flow_svg(spec: dict, colors: dict, *, where: str = "bpmn_gateway_flow") -> tuple[str, float, float]:
    nodes, links = _bpmn_input(spec, where)
    two = any(n["lane"] for n in nodes.values())
    labels = spec.get("lane_labels", ["主流程干道", "例外 / 升级支路"] if two else [""])
    if not isinstance(labels, list) or len(labels) != (2 if two else 1):
        raise TemplateInputError(f"{where}: lane_labels must match the occupied lanes")
    headers = [_panel_text(s) for s in labels]
    p = _pal(colors)
    style = str(spec.get("flow_style") or spec.get("style_variant") or "boxed_outline_white").strip().lower()
    width, height = _panel_size(spec, 400 if two else 300, where)
    measure = _panel_measure()
    frames, captions, dividers = _bpmn_layout(nodes, links, headers, width, height, style, measure, where)
    els = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>']
    obstacles = list(frames.values())
    for y, header in zip(dividers, headers):
        if y:
            els.append(f'<line x1="12" y1="{y:.1f}" x2="{width - 12}" y2="{y:.1f}" '
                       f'stroke="{p["border"]}" stroke-width="1.1" stroke-dasharray="6 5"/>')
        if header:
            _panel_label(els, [header], 12, y + 17, p["muted"], anchor="start")
            obstacles.append((12, y + 7, measure(header), 20))
    paths = _bpmn_paths(nodes, links, frames, captions, obstacles, width, height, where)
    for i, (edge, path) in enumerate(zip(links, paths)):
        _, _, tone, label = edge
        col = p["risk"] if tone in _BPMN_BACK else (p["accent"] if tone == "focus" else "#475569")
        dash = ' stroke-dasharray="6 4"' if tone in _BPMN_BACK or tone == "dashed" else ""
        tip = path[-1]
        dx, dy = tip[0] - path[-2][0], tip[1] - path[-2][1]
        scale = 6 / math.hypot(dx, dy)
        shaft = path[:-1] + [(tip[0] - dx * scale, tip[1] - dy * scale)]
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in shaft)
        els.append(f'<polyline points="{points}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"{dash}/>')
        els.append(render_tangent_arrowhead_svg(tip, (dx, dy), color=col, arrow_size=7, anchor="tip")[0])
        if label:
            bw = measure(label) + 16
            x, y = _bpmn_badge(path, paths, obstacles, width, height, bw, f"{where}.edges[{i}]")
            els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="24" rx="12" '
                       f'fill="#FFFFFF" stroke="{col}" stroke-width="1"/>')
            _panel_label(els, [label], x + bw / 2, y + 12, _panel_ink(col, p["white"]))
    for key, (x, y, w, h) in frames.items():
        node = nodes[key]
        kind = node["kind"]
        cx, cy = x + w / 2, y + h / 2
        text_cy, b = captions[key]
        ink = p["ink"]
        if kind in {"start", "end"}:
            start = kind == "start"
            els.append(f'<circle cx="{cx}" cy="{cy}" r="{w / 2}" fill="{p["success_soft"] if start else p["surface"]}" '
                       f'stroke="{p["success"] if start else p["dark"]}" stroke-width="{2.2 if start else 3.2}"/>')
            if not start:
                els.append(f'<circle cx="{cx}" cy="{cy}" r="{w / 2 - 5}" fill="none" stroke="{p["dark"]}" stroke-width="1.2"/>')
        elif kind.startswith("gateway"):
            col, soft = _tone_colors("warn" if kind == "gateway_xor" else "accent", p)
            points = f"{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}"
            els.append(f'<polygon points="{points}" fill="{soft}" stroke="{col}" stroke-width="2"/>')
            _panel_label(els, ["×" if kind == "gateway_xor" else "+"], cx, cy, _panel_ink(col, soft), 20)
        else:
            hi = bool(node.get("highlight") or node.get("focal"))
            shapes, ink = render_styled_flow_node_svg(
                x, y, w, h, flow_style=style, accent_color=p["accent"] if hi else p["dark"],
                soft_fill=p["accent_soft"] if hi else p["surface"], border_color=p["border"],
                dark_color=p["ink"], rx=8, is_focal=hi,
            )
            els.extend(shapes)
            if style == "dark_header_step":
                ink = label_ink(p["accent"] if hi else p["ink"])
            else:
                bg = (p["accent_soft"] if hi else p["surface"]) if style == "soft_flat" else p["white"]
                ink = _panel_ink(ink, bg)
        head_cy = text_cy - 9.5 * len(b["owner"])
        if b["task"] and style == "dark_header_step":
            head_cy = y + min(38, max(26, .28 * h)) / 2
        _panel_label(els, b["title"], cx, head_cy, ink)
        _panel_label(els, b["owner"], cx, text_cy + 9.5 * len(b["title"]), p["muted"], bold=False)
    return _svg_wrap(width, height, els)


# ============================================================================
# 5. ui.causal_loop (带正负极性 +/- 与 R+/B- 核心的系统因果回路图)
# ============================================================================


def _loop_feedback(spec, count, where):
    """One directed edge per node, including the final edge back to the first."""
    declared = str(spec.get("loop_type", "")).strip().upper().replace("−", "-")
    if "loop_type" in spec and declared not in {"R+", "B-"}:
        raise TemplateInputError(f"{where}: loop_type must be R+ or B-")
    if "links" not in spec:
        # Keep the legacy all-positive shorthand. A net type alone does not
        # identify which edges are negative, so leave those arcs unsigned.
        return (declared, [None] * count) if declared else ("R+", ["+"] * count)
    links = spec["links"]
    if not isinstance(links, list) or len(links) != count:
        raise TemplateInputError(f"{where}: links requires exactly {count} ordered edges")
    aliases = {"+": "+", "pos": "+", "r+": "+", "-": "-", "neg": "-", "b-": "-",
               "delay": "//", "//": "//"}
    signs = []
    for i, edge in enumerate(links):
        pol = edge.get("polarity") if isinstance(edge, dict) else None
        sign = aliases.get(pol.strip().lower().replace("−", "-")) if isinstance(pol, str) else None
        if sign is None:
            raise TemplateInputError(f"{where}: links[{i}].polarity must be +, -, or delay")
        signs.append(sign)
    if "//" in signs:
        if not declared:
            raise TemplateInputError(f"{where}: delay has no sign; specify loop_type explicitly")
        return declared, signs
    net = "B-" if signs.count("-") % 2 else "R+"
    if declared and declared != net:
        raise TemplateInputError(f"{where}: loop_type {declared} contradicts signed links ({net})")
    return net, signs


# Clockwise perimeter sites. Try a second orientation when the middle row
# needs more width for the core, or another column would truncate a card.
_LOOP_RINGS = {
    3: (((0, -1), (1, 1), (-1, 1)),),
    4: (((0, -1), (1, 0), (0, 1), (-1, 0)),
        ((-1, -1), (1, -1), (1, 1), (-1, 1))),
    5: (((0, -1), (1, 0), (1, 1), (-1, 1), (-1, 0)),
        ((-1, -1), (1, -1), (1, 1), (0, 1), (-1, 1))),
    6: (((-1, -1), (1, -1), (1, 0), (1, 1), (-1, 1), (-1, 0)),
        ((-1, -1), (0, -1), (1, -1), (1, 1), (0, 1), (-1, 1))),
}


def _loop_arc(a, b, cx, cy, nw, nh):
    """Join facing ports. A corner turn arcs outside the central emblem."""
    x, y = a
    u, v = b
    dx, dy = math.copysign(1, u - x), math.copysign(1, v - y)
    if y == v:
        x, u = x + dx * (nw / 2 + 3), u - dx * (nw / 2 + 3)
        bow = math.copysign(min(15, abs(u - x) / 6), y - cy)
        return [(x, y), (x + (u - x) / 3, y + bow), (u + (x - u) / 3, v + bow), (u, v)]
    if x == u:
        y, v = y + dy * (nh / 2 + 3), v - dy * (nh / 2 + 3)
        bow = math.copysign(min(15, abs(v - y) / 6), x - cx)
        return [(x, y), (x + bow, y + (v - y) / 3), (u + bow, v + (y - v) / 3), (u, v)]
    if x == cx:
        start, corner, end = (x + dx * (nw / 2 + 3), y), (u, y), (u, v - dy * (nh / 2 + 3))
    else:
        start, corner, end = (x, y + dy * (nh / 2 + 3)), (x, v), (u - dx * (nw / 2 + 3), v)
    return [start, corner, corner, end]


def _loop_layout(nodes, width, height, radius, dark, measure, where):
    """Bound the cards by row capacity, then size rows from the wrapped labels."""
    from presentation_ui_topologies_ext import _diagram_breaker
    wrap_field = _diagram_breaker()
    pad, gap, core = 6, 62, radius + 8  # 26 px badge + 2 x (arrow length + clearance)
    w, h = width - 2 * pad, height - 2 * pad
    n = len(nodes)
    labels = [(str(nd.get("label") or nd.get("title") or "").strip(), str(nd.get("detail") or "").strip())
              for nd in nodes]
    natural = 206 if n <= 4 else 184
    for label, detail in labels:
        natural = max(natural, 22 + math.ceil(max(measure(label, 14, True), measure(detail, 13),
                                                  text_width(label, 14, True), text_width(detail, 13))))
    capacity = "node cards, polarity badges and core"
    candidates = []
    for ring in _LOOP_RINGS[n]:
        middle = (1, 0) in ring
        columns = 3 if (0, 1) in ring and (1, 1) in ring else 2
        nw = min(natural, math.floor((w - (columns - 1) * gap) / columns))
        if middle:
            nw = min(nw, math.floor(w / 2 - core))
        if nw < 68:
            continue
        lines = []
        nh = 68 if n <= 4 else 62
        for i, (label, detail) in enumerate(labels):
            try:
                limit = max(1, int(h / 20))
                title = wrap_field(label, 14, nw - 22, 1 if dark else limit, f"nodes[{i}].label", True)
                body = wrap_field(detail, 13, nw - 22, limit, f"nodes[{i}].detail")
            except TemplateInputError as exc:
                capacity = str(exc).split(":", 1)[0] + f" at card width {nw}px"
                break
            lines.append((title, body))
            nh = max(nh, 20 * (len(title) + len(body)) + 22)
        if len(lines) < n:
            continue
        rows = 3 if middle and n > 4 else 2
        if h < max(2 * (nh + core), rows * nh + (rows - 1) * gap):
            capacity = f"{rows} rows of {nh}px nodes and a {radius}px radius core"
            continue
        cx, cy = width / 2, height / 2
        rx, ry = (w - nw) / 2, (h - nh) / 2
        centers = [(cx + i * rx, cy + j * ry) for i, j in ring]
        arcs = [_loop_arc(a, b, cx, cy, nw, nh) for a, b in zip(centers, centers[1:] + centers[:1])]
        # Control points are monotone on corner turns. If the midpoint
        # clears both core axes, the entire arc clears at least one axis.
        for a, b, c, d in arcs:
            bx = (a[0] + 3 * b[0] + 3 * c[0] + d[0]) / 8
            by = (a[1] + 3 * b[1] + 3 * c[1] + d[1]) / 8
            if ((b == c and min(abs(bx - cx), abs(by - cy)) < core)
                    or math.hypot(bx - cx, by - cy) < radius + 18
                    or min(math.dist((bx, by), p) for p in (a, d)) < 28):
                break
        else:
            # Preserve the usual orbit on ties. Narrow slots prefer fewer
            # line breaks over forcing all labels into a tight middle row.
            candidates.append((nw, nh, centers, arcs, lines))
    if candidates:
        return min(candidates, key=lambda layout: sum(len(a) + len(b) for a, b in layout[-1]))
    raise TemplateInputError(f"{where}: cannot fit {capacity} within {width:g}x{height:g}px; "
                             "try a larger slot or reflow the composition")


def causal_loop_svg(spec: dict, colors: dict, *, where: str = "causal_loop") -> tuple[str, float, float]:
    nodes = spec.get("nodes")
    if not isinstance(nodes, list) or not 3 <= len(nodes) <= 6:
        raise TemplateInputError(f"{where}: nodes requires 3..6 causal variables")
    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "solid_outline_white").strip().lower()

    W = float(spec.get("canvas_width", 1120))
    H = min(430.0, float(spec.get("_max_height") or 405.0))
    cx, cy = W / 2, H / 2
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']
    ltype, signs = _loop_feedback(spec, len(nodes), where)
    ltitle = str(spec.get("loop_title") or ("增强回路" if ltype.startswith("R") else "调节回路")).strip()
    from presentation_ui_diagrams import _track_measure
    measure = _track_measure()
    radius = 54
    for text, size, baseline in [(ltype, 22, 32), (ltitle, 13, 27)]:
        if len(text.splitlines()) > 1:
            raise TemplateInputError(f"{where}: cannot fit multiline label in loop core")
        width = max(text_width(text, size, True), measure(text, size, True))
        radius = max(radius, math.ceil(math.hypot(width / 2 + 6, baseline)))
    dark = style_v == "dark_header_body"
    cards = [nd if isinstance(nd, dict) else {"label": str(nd)} for nd in nodes]
    nw, nh, centers, arcs, lines = _loop_layout(cards, W, H, radius, dark, measure, where)
    for i, (p_start, c1, c2, p_end) in enumerate(arcs):
        is_neg = signs[i] == "-"
        is_delay = signs[i] == "//"
        acol = p["risk"] if is_neg else (p["warn"] if is_delay else p["accent"])
        els.extend(render_bezier_curve_svg(
            [p_start, c1, c2, p_end], role="attention_guide",
            stroke=acol, stroke_width=2.6, dashed=is_delay, arrow_size=9.0,
        ))
        if signs[i] is None:
            continue
        # Polarity badge near arc midpoint
        bx = round(0.125 * p_start[0] + 0.375 * c1[0] + 0.375 * c2[0] + 0.125 * p_end[0], 1)
        by = round(0.125 * p_start[1] + 0.375 * c1[1] + 0.375 * c2[1] + 0.125 * p_end[1], 1)
        sym = "−" if is_neg else ("//" if is_delay else "+")
        els.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="13" fill="#FFFFFF" stroke="{acol}" stroke-width="1.8"/>')
        els.append(f'<text x="{bx:.1f}" y="{by + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{acol}">{sym}</text>')

    # Center loop-polarity core emblem (R+ reinforcing / B- balancing)
    is_bal = ltype.upper().startswith("B")
    lcol = p["risk"] if is_bal else p["accent"]
    lsoft = p["risk_soft"] if is_bal else p["accent_soft"]
    els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius}" fill="{lsoft}" stroke="{lcol}" stroke-width="2.2" stroke-dasharray="6 4"/>')
    els.append(f'<text x="{cx:.1f}" y="{cy - 4:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="22" font-weight="700" fill="{lcol}">{_esc(ltype)}</text>')
    els.append(f'<text x="{cx:.1f}" y="{cy + 20:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(ltitle)}</text>')

    # Draw variable cards cleanly on top
    for i, obj in enumerate(cards):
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

        title, body = lines[i]
        hdr_ink = "#FFFFFF" if dark else (col if is_hi else p["ink"])
        ty = ny + (19 if dark else nh / 2 - (len(title) + len(body) - 1) * 10 + 5)
        for line in title:
            els.append(f'<text x="{centers[i][0]:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(line)}</text>')
            ty += 20
        if dark:
            ty = ny + 28 + (nh - 28) / 2 - (len(body) - 1) * 10 + 4
        for line in body:
            els.append(f'<text x="{centers[i][0]:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(line)}</text>')
            ty += 20

    return _svg_wrap(W, H, els)


# ============================================================================
# 6. ui.executive_dashboard (一页纸高管 RAG 信号灯驾驶舱)
# ============================================================================

def _dashboard_input(spec, where):
    kpis, tracks = spec.get("kpis"), spec.get("tracks")
    if not isinstance(kpis, list) or not 2 <= len(kpis) <= 4:
        raise TemplateInputError(f"{where}: kpis requires 2..4 executive metrics")
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 6:
        raise TemplateInputError(f"{where}: tracks requires 2..6 RAG status rows")
    metrics = []
    for i, kp in enumerate(kpis):
        if not isinstance(kp, dict) or not _panel_text(kp.get("label")) or not _panel_text(kp.get("value")):
            raise TemplateInputError(f"{where}.kpis[{i}]: label and value are required")
        metrics.append((_panel_text(kp["label"]), _panel_text(kp["value"]), _panel_text(kp.get("delta"))))
    aliases = {"green": "正常", "ok": "正常", "amber": "关注", "yellow": "关注", "warn": "关注",
               "red": "阻塞", "risk": "阻塞"}
    rows = []
    for i, tr in enumerate(tracks):
        if not isinstance(tr, dict) or not _panel_text(tr.get("domain")):
            raise TemplateInputError(f"{where}.tracks[{i}]: domain is required")
        status = _panel_text(tr.get("status")).lower()
        if status not in aliases:
            raise TemplateInputError(f"{where}.tracks[{i}]: explicit green, amber or red status is required")
        label = _panel_text(tr.get("status_label")) or aliases[status]
        if label in aliases.values() and label != aliases[status]:
            raise TemplateInputError(f"{where}.tracks[{i}]: status_label contradicts status")
        rows.append((_panel_text(tr["domain"]), label, _panel_text(tr.get("metric")),
                     _panel_text(tr.get("summary")), _panel_text(tr.get("owner"))))
    request = spec.get("escalation")
    action = None
    if request is not None:
        item = request if isinstance(request, dict) else {"title": request}
        if not _panel_text(item.get("title")):
            raise TemplateInputError(f"{where}.escalation: title is required")
        detail = " · ".join(v for k in ("owner", "deadline") if (v := _panel_text(item.get(k))))
        action = "升级阻塞与求助：" + _panel_text(item["title"]), detail
    return metrics, rows, action


def _dashboard_kpis(metrics, width, dark, fit, measure, where):
    """Reserve column minima for unbroken readings, then try the deltas on a separate line."""
    options = []
    for label, val, delta in metrics:
        fields = [(label, 13, True, 24, 1 if dark else 2), (val, 23, True, 24, 1), (delta, 13, True, 24, 1)]
        options.append(_panel_tracks(fields, width, fit, where))
    best = None
    for group in product(*options):
        spare = width - sum(w for w, _ in group)
        if spare < 0:
            continue
        # Inline value / delta pairs compete for horizontal room within the card.
        demand = [max(0, measure(val, 23) + measure(delta) + 36 - w) if delta else 0
                  for (_, val, delta), (w, _) in zip(metrics, group)]
        inline = sum(demand) <= spare
        free = (spare - (sum(demand) if inline else 0)) / len(metrics)
        labels = [lines[0] for _, lines in group]
        widths = [w + free + (d if inline else 0) for (w, _), d in zip(group, demand)]
        head = 28 if dark else 12 + 19 * max(map(len, labels))
        h = head + 48 + (0 if inline else 22)
        loss = (h, sum(map(len, labels)), max(widths) - min(widths))
        if best is None or loss < best[0]:
            best = loss, (labels, widths, inline, head, h)
    if best is None:
        raise TemplateInputError(f"{where}: cannot fit all KPI labels, readings and deltas")
    return best[1]


_RAG_COLUMNS = (
    # heading, cell font size, bold, horizontal inset incl. status light, max lines
    ("业务模块", 13.5, True, 16, 3), ("RAG 状态", 13, True, 36, 2),
    ("核心进度/指标", 13, True, 16, 1), ("关键进展与偏差摘要", 16.5, False, 16, 3),
    ("责任人", 13, False, 16, 2),
)


def _dashboard_table(rows, width, height, fit, where):
    """Search a bounded product of measured column widths, one common row grid per table."""
    options = []
    for j, (title, size, bold, pad, limit) in enumerate(_RAG_COLUMNS):
        fields = [(title, 13, True, 16, 2)] + [(r[j], size, bold, pad, limit) for r in rows]
        options.append(_panel_tracks(fields, width, fit, where))
    best = None
    for group in product(*options):
        remaining = width - sum(w for w, _ in group)
        if remaining < 0:
            continue
        sizes = [12 + 19 * max(len(lines[0]) for _, lines in group)]
        for i in range(1, len(rows) + 1):
            sizes.append(12 + max(math.ceil(1.45 * col[1]) * len(lines[i])
                                  for col, (_, lines) in zip(_RAG_COLUMNS, group)))
        if sum(sizes) > height:
            continue
        loss = (sum(sum(map(len, lines)) for _, lines in group), sum(sizes), max(sizes))
        if best is None or loss < best[0]:
            total = width - remaining
            best = loss, [(w * width / total, lines) for w, lines in group], sizes
    if best is None:
        raise TemplateInputError(f"{where}: cannot fit five complete RAG columns within {width}x{height}px")
    _, cols, sizes = best
    # Let rows approach the normal rhythm without stretching a small dashboard to fill the slot.
    extra = min(16, (height - sum(sizes)) / len(rows))
    return cols, [sizes[0], *(h + extra for h in sizes[1:])]


def executive_dashboard_svg(spec: dict, colors: dict, *, where: str = "executive_dashboard") -> tuple[str, float, float]:
    metrics, rows, action = _dashboard_input(spec, where)
    p = _pal(colors)
    style = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    dark = style == "dark_header_body"
    width, limit = _panel_size(spec, 435 if "_max_height" in spec else 415, where)
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    gap = 12
    labels, widths, inline, head, kh = _dashboard_kpis(
        metrics, width - gap * (len(metrics) + 1), dark, fit, measure, where)
    pair = _panel_pair(*action, width - 48, 16.5, True, 13, fit, measure, where, badge=False) if action else None
    bottom = pair[0] + 16 + gap if pair else 0
    columns, sizes = _dashboard_table(rows, width - 24, limit - kh - bottom - gap - 16, fit, where)
    height = math.ceil(kh + gap + sum(sizes) + bottom + 16 - 1e-8)
    els = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>']
    x = 12
    for kp, names, (_, value, delta), w in zip(spec["kpis"], labels, metrics, widths):
        hi = bool(kp.get("highlight"))
        col, soft = _tone_colors(kp.get("tone") or ("focus" if hi else "neutral"), p)
        if col == p["border"]:
            col = p["dark"]
        els.extend(render_styled_card_svg(
            x, 8, w, kh, style_variant=style, accent_color=col, soft_fill=soft,
            border_color=p["border"], dark_color=p["ink"], rx=7, is_focal=hi,
        ))
        bg = soft if style == "soft_tinted_flat" else p["white"]
        ink = label_ink(col if hi else p["ink"]) if dark else _panel_ink(p["muted"], bg)
        _panel_label(els, names, x + 12, 8 + head / 2 + (0 if dark else 2), ink, anchor="start")
        _panel_label(els, [value], x + 12, 8 + head + 23, _panel_ink(col if hi else p["ink"], bg), 23, anchor="start")
        if delta:
            _panel_label(els, [delta], x + w - 12, 8 + head + (23 if inline else 53), _panel_ink(col, bg), anchor="end")
        x += w + gap

    y = 8 + kh + gap
    for i, h in enumerate(sizes):
        if i:
            status = _panel_text(spec["tracks"][i - 1]["status"]).lower()
            col, soft = _tone_colors(status, p)
            bg = soft if status in {"red", "risk"} else (p["white"] if i % 2 else p["surface"])
        else:
            col, bg = p["white"], p["header"]
        els.append(f'<rect x="12" y="{y:.1f}" width="{width - 24}" height="{h:.1f}" fill="{bg}"/>')
        x = 12
        for j, ((w, lines), (_, size, bold, pad, _)) in enumerate(zip(columns, _RAG_COLUMNS)):
            cx, cy = x + 8, y + h / 2
            if not i:
                size, bold, ink = 13, True, p["white"]
            elif j == 1:
                els.append(f'<circle cx="{x + 14:.1f}" cy="{cy:.1f}" r="6.5" fill="{col}"/>')
                cx, ink = x + pad - 8, _panel_ink(col, bg)
            else:
                ink = _panel_ink(p["ink"] if j in {0, 2, 3} else p["muted"], bg)
            _panel_label(els, lines[i], cx, cy, ink, size, bold=bold, anchor="start")
            x += w
        y += h
        els.append(f'<line x1="12" y1="{y:.1f}" x2="{width - 12}" y2="{y:.1f}" stroke="{p["border"]}" stroke-width="1"/>')

    if action and pair:
        y += gap
        h = pair[0] + 16
        els.append(f'<rect x="12" y="{y:.1f}" width="{width - 24}" height="{h}" rx="6" '
                   f'fill="{p["risk_soft"]}" stroke="{p["risk"]}" stroke-width="1.5"/>')
        _panel_pair_svg(els, pair, action[1], 24, y + h / 2, width - 48,
                        _panel_ink(p["risk"], p["risk_soft"]), 16.5, True, p["ink"], 13)
    return _svg_wrap(width, height, els)


# ============================================================================
# 7. ui.governance_escalation (分级授权与升级路径图 L1–L4)
# ============================================================================

_GOVERNANCE_FIELDS = (("sla", 13, True), ("role", 15.5, True), ("threshold", 13, True), ("scope", 13, False))


def _governance_layout(levels, review, cw, width, height, dark, where):
    """Align like fields across steps and solve the rise left after text placement."""
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    rows, tiers = [], []
    count = len(levels)
    default_rise = 48.0 if count == 3 else 38.0
    reflow = dark or height < 192 + 28 + default_rise * (count - 1) + 12
    for i, level in enumerate(levels):
        owner = f"{where}.levels[{i}]"
        if not isinstance(level, dict):
            raise TemplateInputError(f"{owner}: expected an escalation level object")
        tier = _panel_text(level.get("tier")) or f"L{i+1}"
        badge = max(46, measure(tier) + 16)
        if badge > cw - 12 or len(tier.splitlines()) > 1:
            raise TemplateInputError(f"{owner}.tier: cannot fit a single-line tier")
        reflow |= badge > 46
        tiers.append((tier, badge))
        row = []
        # Original bands leave room for a tier plus 12px beside the SLA,
        # and a further 8px on each side inside the threshold inset.
        for (name, size, bold), pad in zip(_GOVERNANCE_FIELDS, (86, 28, 44, 28)):
            value = _panel_text(level.get(name))
            if value and (measure(value, size, bold) > cw - pad or len(value.splitlines()) > 1):
                reflow = True
            row.append(_panel_lines(fit, value, size, cw - 18, f"{owner}.{name}", bold=bold))
        rows.append(row)
    notes = _panel_lines(fit, review, 13, width - 28, f"{where}.review_loop", bold=True)
    if not reflow and len(notes) <= 1:
        return tiers, rows, notes, [], 192.0, default_rise, 28.0
    bands = [max(len(row[j]) for row in rows) * math.ceil(size * 1.45)
             for j, (_, size, _) in enumerate(_GOVERNANCE_FIELDS)]
    # Top/bottom insets include the tier and the threshold's 4px inset.
    # Every two consecutive bands have at least 8px clear of the inset.
    ch = 44 + sum(bands) + 12 * max(0, sum(bool(h) for h in bands) - 1) + 16
    bottom = 16 + len(notes) * 19
    rise = min(default_rise, (height - 12 - bottom - ch) / (count - 1))
    if rise < 16:
        raise TemplateInputError(f"{where}: insufficient height for the complete escalation steps")
    return tiers, rows, notes, bands, ch, rise, bottom


def governance_escalation_svg(spec: dict, colors: dict, *, where: str = "governance_escalation") -> tuple[str, float, float]:
    levels = spec.get("levels")
    if not isinstance(levels, list) or not 3 <= len(levels) <= 4:
        raise TemplateInputError(f"{where}: levels requires 3..4 governance escalation tiers")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(430.0, float(spec.get("_max_height", 405.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    n = len(levels)
    gap = 28.0
    cw = round((W - 28.0 - gap * (n - 1)) / n, 1)
    review_note = _panel_text(spec.get("review_loop"))
    review = "升级与复核原则：" + review_note if review_note else ""
    dark = style_v == "dark_header_body"
    tiers, rows, notes, bands, ch, step_rise, bottom = _governance_layout(levels, review, cw, W, H, dark, where)
    base_y = H - ch - bottom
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
        tier, badge = tiers[i]
        if bands:
            cx = x + cw / 2
            if not dark:
                els.append(f'<rect x="{cx - badge / 2:.1f}" y="{y+12:.1f}" width="{badge}" height="24" rx="12" fill="{col}"/>')
            tier_fill = p["ink"] if dark and not (is_top or is_hi) else col
            _panel_label(els, [tier], cx, y + (14 if dark else 24), label_ink(tier_fill))
            top = y + 44
            for lines, (name, size, bold), band in zip(rows[i], _GOVERNANCE_FIELDS, bands):
                if not band:
                    continue
                if name == "threshold" and lines:
                    els.append(f'<rect x="{x+6:.1f}" y="{top-4:.1f}" width="{cw-12:.1f}" height="{band+8}" rx="6" fill="{soft}"/>')
                ink = {"sla": col, "role": p["ink"], "threshold": col, "scope": p["muted"]}[name]
                fill = soft if name == "threshold" or style_v == "soft_tinted_flat" else "#FFFFFF"
                _panel_label(els, lines, cx, top + band / 2, _panel_ink(ink, fill), size, bold=bold)
                top += band + 12
        else:
            # The original one-line geometry passed the stronger measured checks.
            sla, role, thresh, scope = ("".join(lines) for lines in rows[i])
            els.append(f'<rect x="{x + 14:.1f}" y="{y + 18:.1f}" width="46" height="24" rx="12" fill="{col}"/>')
            els.append(f'<text x="{x + 37:.1f}" y="{y + 34.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(tier)}</text>')
            if sla:
                els.append(f'<text x="{x + cw - 14:.1f}" y="{y + 34.5:.1f}" text-anchor="end" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(sla)}</text>')
            els.append(f'<text x="{x + 14:.1f}" y="{y + 74:.1f}" font-family="{p["font"]}" font-size="15.5" font-weight="700" fill="{p["ink"]}">{_esc(role)}</text>')
            if thresh:
                els.append(f'<rect x="{x + 14:.1f}" y="{y + 88:.1f}" width="{cw - 28:.1f}" height="34" rx="6" fill="{soft}"/>')
                els.append(f'<text x="{x + 22:.1f}" y="{y + 110:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(thresh)}</text>')
            if scope:
                els.append(f'<text x="{x + 14:.1f}" y="{y + 150:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(scope)}</text>')

        # Stepped escalation arrow from card i -> card i+1
        if i > 0:
            px, py, pw, ph = rects[i - 1]
            sx, sy = px + pw, round(py + ph * (0.5 if bands else 0.45), 1)
            ex, ey = x, round(y + ch * (0.5 if bands else 0.55), 1)
            mx = round((sx + ex) * 0.5, 1)
            els.append(f'<polyline points="{sx:.1f},{sy:.1f} {mx:.1f},{sy:.1f} {mx:.1f},{ey:.1f} {ex - 7:.1f},{ey:.1f}" fill="none" stroke="{p["accent"]}" stroke-width="2.0"/>')
            poly, _ = render_tangent_arrowhead_svg((ex, ey), (1.0, 0.0), color=p["accent"], arrow_size=7.0, anchor="tip")
            els.append(poly)

    # Optional bottom review/reclaim feedback caption
    if notes and bands:
        _panel_label(els, notes, 14, H - bottom / 2, p["muted"], anchor="start")
    elif notes:
        els.append(f'<text x="14" y="{H - 8:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["muted"]}">{_esc(review)}</text>')

    return _svg_wrap(W, H, els)


# ============================================================================
# 8. ui.data_lineage_flow (端到端数据/系统血缘流向图)
# ============================================================================

def _lineage_columns(layers, width, gap, where):
    """Preserve equal columns when possible, otherwise share only excess width."""
    measure = _panel_measure()
    minima = []
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict):
            raise TemplateInputError(f"{where}.layers[{i}]: expected a layer object")
        title = _panel_text(layer.get("title")) or f"层 {i + 1}"
        fields = [(title, 13.5, True, 16, "title")]
        nodes = layer.get("nodes")
        if not isinstance(nodes, list) or not 1 <= len(nodes) <= 5:
            raise TemplateInputError(f"{where}: layer {i} requires 1..5 nodes")
        for j, node in enumerate(nodes):
            if not isinstance(node, dict):
                raise TemplateInputError(f"{where}.layers[{i}].nodes[{j}]: expected a node object")
            # A node has a 12 px inset in the layer and its own 12 px text inset.
            sub = _panel_text(node.get("sub")) or _panel_text(node.get("detail"))
            fields.extend([(_panel_text(node.get("label")), 13.5, True, 48, f"nodes[{j}].label"),
                           (sub, 13, False, 48, f"nodes[{j}].sub")])
        for text, _, _, _, key in fields:
            if len(text.splitlines()) > 1:
                raise TemplateInputError(f"{where}.layers[{i}].{key}: cannot fit multiline lineage label")
        minima.append(max((measure(text, size, bold) + pad, i, key, size, pad)
                          for text, size, bold, pad, key in fields))
    count = len(layers)
    available = width - 28 - gap * (count - 1)
    equal = round(available / count, 1)
    required, index, field, size, pad = max(minima)
    if required <= equal:
        return [equal] * count
    spare = available - sum(m[0] for m in minima)
    if spare < 0:
        # Even granting this column all space above its siblings' minima
        # cannot keep its widest label on one line.
        raise TemplateInputError(
            f"{where}.layers[{index}].{field}: needs more than 1 line(s) at {size}px "
            f"within {math.floor(required + spare - pad)}px at the available layer widths")
    return [m[0] + spare / count for m in minima]


def data_lineage_flow_svg(spec: dict, colors: dict, *, where: str = "data_lineage_flow") -> tuple[str, float, float]:
    layers = spec.get("layers")
    links = spec.get("links", [])
    if not isinstance(layers, list) or not 3 <= len(layers) <= 4:
        raise TemplateInputError(f"{where}: layers requires 3..4 architectural lineage columns")
    if not isinstance(links, list) or any(not isinstance(link, dict) for link in links):
        raise TemplateInputError(f"{where}.links: expected a list of link objects")

    p = _pal(colors)
    style_v = str(spec.get("card_style") or spec.get("style_variant") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = min(435.0, max(360.0, float(spec.get("_max_height") or 410.0)))
    els = [f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#FFFFFF"/>']

    n_l = len(layers)
    col_gap = 64.0 if n_l == 3 else 46.0
    widths = _lineage_columns(layers, W, col_gap, where)
    hdr_h = 34.0
    body_top = 56.0
    body_h = H - body_top - 14.0

    # Compute all node frames first so wires draw cleanly underneath
    node_frames: dict[str, tuple[float, float, float, float]] = {}
    node_draw: list[tuple[dict, tuple[float, float, float, float], str]] = []
    for ci, lay in enumerate(layers):
        col_w = widths[ci]
        lx = round(14.0 + sum(widths[:ci]) + ci * col_gap, 1)
        lcol, _ = _tone_colors(lay.get("tone") or ("accent" if ci == 1 else "neutral"), p)
        if lcol == p["border"]:
            lcol = p["header"]
        # Column band backdrop + header
        els.append(f'<rect x="{lx:.1f}" y="10" width="{col_w:.1f}" height="{hdr_h:.1f}" rx="6" fill="{lcol}"/>')
        title = _panel_text(lay.get("title")) or f"层 {ci + 1}"
        els.append(f'<text x="{lx + col_w * 0.5:.1f}" y="32" text-anchor="middle" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{_panel_ink("#FFFFFF", lcol)}">{_esc(title)}</text>')
        els.append(f'<rect x="{lx:.1f}" y="{body_top - 4:.1f}" width="{col_w:.1f}" height="{body_h + 8:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1.0" stroke-dasharray="5 4"/>')

        lnodes = lay["nodes"]
        ngap = 12.0
        nh = min(72.0, (body_h - 16.0 - ngap * (len(lnodes) - 1)) / len(lnodes))
        needs_sub = any(_panel_text(nd.get("sub")) or _panel_text(nd.get("detail")) for nd in lnodes)
        if nh < (52.0 if needs_sub and style_v == "dark_header_body" else 44.0):
            raise TemplateInputError(f"{where}.layers[{ci}]: insufficient node height")
        total_nh = len(lnodes) * nh + ngap * (len(lnodes) - 1)
        ny = body_top + (body_h - total_nh) * 0.5
        for nd in lnodes:
            nid = _panel_text(nd.get("id")) or _panel_text(nd.get("label"))
            if not nid:
                raise TemplateInputError(f"{where}.layers[{ci}]: expected a node ID or label")
            if nid in node_frames:
                raise TemplateInputError(f"{where}: duplicate lineage node {nid!r}")
            fr = (lx + 12.0, round(ny, 1), col_w - 24.0, round(nh, 1))
            node_frames[nid] = fr
            node_draw.append((nd, fr, str(lay.get("tone") or "")))
            ny += nh + ngap

    # Draw smooth S-curve lineage wires with exact de Casteljau tangent arrowheads flush on borders
    for lk in links:
        u, v = _panel_text(lk.get("from")), _panel_text(lk.get("to"))
        if u not in node_frames or v not in node_frames or u == v:
            raise TemplateInputError(f"{where}: invalid lineage endpoints {u!r} and {v!r}")
        fx, fy, fw, fh = node_frames[u]
        tx, ty, tw, th = node_frames[v]
        # Draw on the facing borders. A leftward arrow on the target's
        # left edge would be completely hidden once the card is painted.
        sx, ex = (fx, tx + tw) if fx > tx else (fx + fw, tx)
        sy, ey = round(fy + fh * 0.5, 1), round(ty + th * 0.5, 1)
        if fx == tx:
            # Return along the layer's 12px inset, clear of intervening cards.
            # For a cubic with coincident endpoint x, the maximum excursion
            # is 3/4 of the control point displacement.
            ex = sx
            mx = sx + 14
        else:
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
        lbl = _panel_text(nd.get("label"))
        sub = _panel_text(nd.get("sub")) or _panel_text(nd.get("detail"))
        hdr_ink = (_panel_ink("#FFFFFF", col if is_hi else p["ink"])
                   if style_v == "dark_header_body" else (col if is_hi else p["ink"]))
        ty = ny + (18.0 if style_v == "dark_header_body" else (nh * 0.44 if sub else nh * 0.58))
        els.append(f'<text x="{nx + 12:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_ink}">{_esc(lbl)}</text>')
        if sub:
            els.append(f'<text x="{nx + 12:.1f}" y="{ny + nh - 10.0:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(sub)}</text>')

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
