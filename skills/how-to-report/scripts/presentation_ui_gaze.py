"""Native-Editable Controlled Gaze-Intervention Visual Primitives (Phase D · HTR v2).

Elevates κ-Curves (`presentation_curve_fit.py`) and layered native polygon geometry
(`presentation_layered_polygons.py`) from standalone drawing experiments into four
first-class executive presentation primitives governed by reading-path psychology:

  1. `ui.kappa_flow_track`       — Smooth G1/G2 κ-Curve S-curve / arc track with
                                   alternating floating stage cards & focal spotlight
  2. `ui.radial_focus_map`       — Center-anchored high-mass hub + κ-Curve radiating
                                   spokes to 3..6 strategic engine cards
  3. `ui.convergent_funnel_arc`  — Multi-source upstream pain/inputs sweeping via
                                   monotonic cubic S-ribbons into a unifying pillar → outcomes
  4. `ui.spatial_zone_canvas`    — Non-rectangular layered architectural polygon zones
                                   (house / campus_zones / layered_rings) with seam bleed

All four compile strictly to native PowerPoint DrawingML `<p:grpSp>` via `canvas_svg`
(`fallback="reject"`, `min_text_pt=9.0`) with zero curve-over-text occlusion and full
Token typography/palette inheritance.
"""
from __future__ import annotations

import math

from presentation_curve_fit import fit_kappa_curve_path
from presentation_layered_polygons import apply_seam_bleed
from presentation_ui_diagrams import _Svg, _ink, _tint, diagram_colors, text_width, wrap
from report_ppt import TemplateInputError


def _poly_pts_str(pts: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _tangent_arrow_polygon(
    p_prev: tuple[float, float],
    p_tip: tuple[float, float],
    *,
    length: float = 14.0,
    half_width: float = 6.5,
) -> list[tuple[float, float]]:
    dx = p_tip[0] - p_prev[0]
    dy = p_tip[1] - p_prev[1]
    n = math.hypot(dx, dy)
    if n <= 1e-6:
        ux, uy = 1.0, 0.0
    else:
        ux, uy = dx / n, dy / n
    px, py = -uy, ux
    base = (p_tip[0] - ux * length, p_tip[1] - uy * length)
    left = (base[0] + px * half_width, base[1] + py * half_width)
    right = (base[0] - px * half_width, base[1] - py * half_width)
    return [p_tip, left, right]


def _monotonic_s_curve(p0: tuple[float, float], p3: tuple[float, float], tension: float = 0.50) -> tuple[str, tuple[float, float]]:
    """Return a guaranteed X-monotonic, zero-overshoot horizontal-tangent cubic Bezier S-curve."""
    dx = p3[0] - p0[0]
    c1 = (p0[0] + dx * tension, p0[1])
    c2 = (p3[0] - dx * tension, p3[1])
    d = f"M {p0[0]:.1f} {p0[1]:.1f} C {c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p3[0]:.1f} {p3[1]:.1f}"
    return d, c2


def _resolve_gaze_colors(colors: dict | None) -> dict:
    c = colors if isinstance(colors, dict) else diagram_colors()
    return {
        **diagram_colors(
            dark=c.get("dark"),
            accent=c.get("accent"),
            risk=c.get("risk"),
            ink=c.get("ink"),
            muted=c.get("muted"),
            rule=c.get("rule"),
            surface=c.get("surface"),
            line=c.get("line"),
            font=c.get("font"),
        ),
        "accent_soft": _tint(c.get("accent") or "#0077C8", 0.89),
        "dark_soft": _tint(c.get("dark") or "#333F48", 0.92),
    }


def _stage_tone_colors(item: dict, col: dict) -> tuple[str, str, str, bool]:
    """Return (accent_stroke, card_fill, badge_fill, is_emphasized)."""
    raw_tone = str(item.get("tone") or "").strip().lower()
    is_hi = bool(item.get("highlight"))
    if raw_tone in {"risk", "danger", "negative", "alert"}:
        return col["risk"], col["risk_soft"], col["risk"], True
    if raw_tone in {"focus", "accent", "focal", "recommend", "positive", "ok"} or is_hi:
        return col["accent"], col["accent_soft"], col["accent"], True
    return col["line"], col["white"], col["dark"], False


def _add_multiline(
    svg: _Svg,
    x: float,
    y_top: float,
    lines: list[str],
    size: float,
    fill: str,
    *,
    bold: bool = False,
    anchor: str = "start",
    line_step: float | None = None,
    tag: str = "t",
) -> float:
    step = line_step if line_step is not None else size * 1.34
    y = y_top + size * 0.52
    for ln in lines:
        svg.text(x, y, ln, size, fill, bold=bold, anchor=anchor, tag=tag)
        y += step
    return y_top + len(lines) * step


# ---------------------------------------------------------------------------
# 1. ui.kappa_flow_track — Smooth κ-Curve S-Flow / Arc Track
# ---------------------------------------------------------------------------

def render_kappa_flow_track(spec: dict, colors: dict | None = None, width: int = 1180, prefix: str = "kf") -> tuple[str, float, float]:
    """Render 3..6 stages along an exact G1/G2 κ-Curve S-flow or sweeping arc with zero text/halo overlap."""
    stages = spec.get("stages") or spec.get("steps") or spec.get("items")
    if not isinstance(stages, list) or not 3 <= len(stages) <= 6:
        raise TemplateInputError("kappa_flow_track: requires 3..6 stages")
    col = _resolve_gaze_colors(colors)
    variant = str(spec.get("variant") or "s_curve").strip().lower()
    if variant not in {"s_curve", "arc_sweep"}:
        variant = "s_curve"

    w = max(720.0, float(width))
    n = len(stages)
    slot_h = float(spec.get("_slot_height") or 455.0)
    h = min(468.0, max(295.0, slot_h - 10.0))
    svg = _Svg(w, prefix, font=col["font"])

    top_y = 6.0
    if spec.get("title"):
        svg.text(4.0, top_y + 11.0, str(spec["title"]), 17, col["dark"], bold=True, tag="title")
        top_y += 28.0

    # Measure card width & compact content-fitted card height so there is zero empty bottom half
    pad_x = max(92.0, w * 0.095)
    span_x = w - 2.0 * pad_x
    xs = [pad_x + (span_x * i / max(1, n - 1)) for i in range(n)]

    card_w = min(296.0, max(190.0, (w - 28.0) / n + (56.0 if n >= 4 else 24.0)))
    if n >= 3:
        same_side_gap = (xs[2] - xs[0]) - 22.0
        card_w = min(card_w, max(175.0, same_side_gap))

    # Pre-measure card layouts to pick tight uniform height (all labels >= 14.8px to survive focal scaling >= 9pt)
    pre_cards = []
    max_needed_h = 108.0
    for i, st in enumerate(stages):
        if not isinstance(st, dict):
            raise TemplateInputError(f"kappa_flow_track.stages[{i}]: must be an object")
        step_txt = str(st.get("step") or f"0{i + 1}").strip()
        pill_w = max(36.0, text_width(step_txt, 14.8, bold=True) + 14.0)
        title_max_w = max(70.0, card_w - 24.0 - pill_w - 8.0)
        title_lines = wrap(str(st.get("title") or ""), 16.5, title_max_w, 2, f"kappa_flow_track.stages[{i}].title", bold=True)
        metric_str = str(st.get("metric") or "").strip()
        rate_str = str(st.get("rate") or "").strip()
        detail_str = str(st.get("detail") or st.get("note") or "").strip()
        d_lines = wrap(detail_str, 14.8, card_w - 28.0, 3, f"kappa_flow_track.stages[{i}].detail") if detail_str else []

        inline_rate = False
        if metric_str and rate_str:
            mw = text_width(metric_str, 22, bold=True)
            inline_rate = (card_w - 28.0 - mw - 10.0) >= text_width(rate_str, 14.8, bold=True)

        ch = 14.0 + max(24.0, len(title_lines) * 21.0) + 6.0
        if metric_str:
            ch += 28.0
            if rate_str and not inline_rate:
                ch += 20.0
        elif rate_str:
            ch += 22.0
        if d_lines:
            ch += len(d_lines) * 19.5 + 6.0
        ch += 8.0
        max_needed_h = max(max_needed_h, ch)
        pre_cards.append((st, step_txt, pill_w, title_lines, metric_str, rate_str, inline_rate, d_lines))

    body_h = h - top_y - 10.0
    max_card_fit = max(106.0, (body_h - 68.0) * 0.50)
    card_h = min(148.0, max_card_fit, max(106.0, max_needed_h))
    mid_y = top_y + body_h * 0.50
    stem_clear = min(36.0, max(24.0, (body_h - 2.0 * card_h) * 0.36))
    amp = min(36.0, max(12.0, (body_h - 2.0 * card_h - 2.0 * stem_clear) * 0.45))

    anchors: list[tuple[float, float]] = []
    for i, x in enumerate(xs):
        if variant == "arc_sweep":
            t = i / max(1, n - 1)
            y = mid_y + amp * (0.50 - math.sin(t * math.pi) * 1.05 - 0.28 * t)
        else:
            phase = -1.0 if (i % 2 == 0) else 1.0
            y = mid_y + phase * amp * (0.85 if i in {0, n - 1} else 1.0)
        anchors.append((x, y))

    entry_pt = (max(20.0, anchors[0][0] - 54.0), anchors[0][1] + (8.0 if variant == "arc_sweep" else 0.0))
    exit_pt = (min(w - 24.0, anchors[-1][0] + 58.0), anchors[-1][1] - (8.0 if variant == "arc_sweep" else 0.0))
    kfit = fit_kappa_curve_path([entry_pt, *anchors, exit_pt], closed=False, iterations=12)
    d_path = kfit["d"]

    # Layer 0 (Background): Soft κ-Curve aura ribbon + primary κ-Curve spine + tangent arrow
    svg.parts.append(
        f'<path id="{svg._id("aura")}" d="{d_path}" fill="none" stroke="{col["accent"]}" '
        f'stroke-width="20" stroke-linecap="round" stroke-opacity="0.11"/>'
    )
    svg.parts.append(
        f'<path id="{svg._id("spine")}" d="{d_path}" fill="none" stroke="{col["dark"]}" '
        f'stroke-width="3.4" stroke-linecap="round"/>'
    )
    last_seg = kfit["cubic_segments"][-1]
    arrow_poly = _tangent_arrow_polygon(last_seg[2], last_seg[3], length=16.0, half_width=7.5)
    svg.parts.append(f'<polygon id="{svg._id("arr")}" points="{_poly_pts_str(arrow_poly)}" fill="{col["accent"]}"/>')

    # Layer 1 (Stems + Compact Rich Stage Cards cleanly separated from curve & halos)
    for i, ((st, step_txt, pill_w, title_lines, metric_str, rate_str, inline_rate, d_lines), (ax, ay)) in enumerate(zip(pre_cards, anchors)):
        stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(st, col)
        place_above = (i % 2 == 0) if variant == "s_curve" else (i % 2 == 1)
        cx = max(8.0, min(w - card_w - 8.0, ax - card_w * 0.5))
        if place_above:
            cy = max(top_y + 2.0, ay - stem_clear - card_h)
            stem_y1, stem_y2 = cy + card_h, ay - 16.0
        else:
            cy = min(h - card_h - 8.0, ay + stem_clear)
            stem_y1, stem_y2 = ay + 16.0, cy

        svg.line(ax, stem_y1, ax, stem_y2, badge_c if is_emp else col["line"], sw=2.2 if is_emp else 1.8, dash=None if is_emp else "4,3", tag="stem")
        svg.rect(cx, cy, card_w, card_h, fill_c, stroke=stroke_c, sw=2.2 if is_emp else 1.2, rx=8, tag="card")
        svg.rect(cx + 1.0, cy + 1.0, card_w - 2.0, 5.0 if is_emp else 3.2, badge_c, rx=2, tag="bar")

        svg.rect(cx + 14.0, cy + 12.0, pill_w, 22.0, badge_c, rx=4, tag="step")
        svg.text(cx + 14.0 + pill_w * 0.5, cy + 23.5, step_txt, 14.8, _ink(badge_c), bold=True, anchor="middle", tag="stxt")

        title_x = cx + 14.0 + pill_w + 9.0
        ty = _add_multiline(svg, title_x, cy + 12.0, title_lines, 16.5, col["dark"], bold=True, line_step=20.5, tag="ttl")
        cur_y = max(cy + 39.0, ty + 5.0)

        if metric_str:
            m_color = badge_c if is_emp else col["dark"]
            svg.text(cx + 14.0, cur_y + 12.0, metric_str, 22, m_color, bold=True, tag="met")
            if rate_str and inline_rate:
                mw = text_width(metric_str, 22, bold=True)
                svg.text(cx + 14.0 + mw + 10.0, cur_y + 13.5, rate_str, 14.8, badge_c if is_emp else col["muted"], bold=is_emp, tag="rate")
                cur_y += 28.0
            else:
                cur_y += 26.0
                if rate_str:
                    r_lines = wrap(rate_str, 14.8, card_w - 28.0, 1, f"kappa_flow_track.stages[{i}].rate", bold=is_emp)
                    cur_y = _add_multiline(svg, cx + 14.0, cur_y, r_lines, 14.8, badge_c if is_emp else col["muted"], bold=is_emp, line_step=18.5, tag="rate")
        elif rate_str:
            r_lines = wrap(rate_str, 14.8, card_w - 28.0, 1, f"kappa_flow_track.stages[{i}].rate", bold=True)
            cur_y = _add_multiline(svg, cx + 14.0, cur_y, r_lines, 14.8, badge_c if is_emp else col["muted"], bold=True, line_step=18.5, tag="rate")

        if d_lines:
            _add_multiline(svg, cx + 14.0, cur_y + 2.0, d_lines, 14.8, col["muted"], line_step=19.0, tag="det")

        # Layer 2: Anchor ring ON the κ-Curve
        outer_r = 15.5 if is_emp else 13.5
        if is_emp:
            svg.parts.append(
                f'<circle id="{svg._id("halo")}" cx="{ax:.1f}" cy="{ay:.1f}" r="{outer_r + 6:.1f}" '
                f'fill="{badge_c}" fill-opacity="0.16"/>'
            )
        svg.circle(ax, ay, outer_r, col["white"], stroke=badge_c, sw=3.2 if is_emp else 2.5, tag="nd")
        svg.text(ax, ay + 0.5, str(i + 1), 14.8, badge_c, bold=True, anchor="middle", tag="num")

    svg._grow(h)
    return svg.markup(bottom_pad=4)


# ---------------------------------------------------------------------------
# 2. ui.radial_focus_map — Center-First Hub + κ-Curve Radiating Spokes
# ---------------------------------------------------------------------------

def render_radial_focus_map(spec: dict, colors: dict | None = None, width: int = 1180, prefix: str = "rf") -> tuple[str, float, float]:
    """Render a center-anchored visual mass hub radiating smooth κ-Curve spokes to 3..6 branch cards.

    Supports three aesthetic variants:
      - `standard`: classic executive radial hub + balanced branch cards
      - `orbital_burst`: marketing/growth faceted prism octagon core + dual orbital compass rings + open-rail cards
      - `asymmetric_spotlight`: expands focal branch height ~1.32x to enforce crisp visual hierarchy
    """
    center = spec.get("center") or spec.get("hub")
    branches = spec.get("branches") or spec.get("engines") or spec.get("items")
    if not isinstance(center, dict) or not str(center.get("title") or "").strip():
        raise TemplateInputError("radial_focus_map: requires center object with 'title'")
    if not isinstance(branches, list) or not 3 <= len(branches) <= 6:
        raise TemplateInputError("radial_focus_map: requires 3..6 branches")

    raw_var = str(spec.get("variant") or "").strip().lower()
    variant = raw_var if raw_var in {"standard", "orbital_burst", "asymmetric_spotlight"} else "standard"
    is_orbital = variant == "orbital_burst"
    is_spot = variant == "asymmetric_spotlight"

    col = _resolve_gaze_colors(colors)
    accent_light = (colors.get("accent_light") if isinstance(colors, dict) else None) or col["accent"]
    w = max(760.0, float(width))
    h = min(468.0, max(295.0, float(spec.get("_slot_height") or 450.0) - 10.0))
    svg = _Svg(w, prefix, font=col["font"])

    cx, cy = w * 0.50, h * 0.50
    hub_r = min(106.0 if is_orbital else 104.0, h * 0.245, w * 0.102)

    n = len(branches)
    left_n = (n + 1) // 2
    right_n = n - left_n
    left_items = branches[:left_n]
    right_items = branches[left_n:]

    # Use full canvas width cleanly (only ~12px outer margin, ~82px spoke corridor)
    spoke_corridor = max(78.0 if is_orbital else 76.0, w * 0.074)
    card_w = max(220.0, (w - 2.0 * hub_r - 2.0 * spoke_corridor - 24.0) * 0.5)
    left_x = 12.0
    right_x = w - card_w - 12.0

    def _side_layout(items_list: list[dict]) -> list[tuple[dict, float, float]]:
        count = len(items_list)
        gap = 24.0 if count <= 2 else 16.0
        usable = h - 30.0
        if is_spot and count >= 2:
            weights = [1.34 if _stage_tone_colors(it, col)[3] else 0.88 for it in items_list]
            if len(set(weights)) > 1:
                avail = usable - gap * (count - 1)
                wsum = sum(weights)
                heights = [min(182.0, max(92.0, avail * wt / wsum)) for wt in weights]
                total = sum(heights) + gap * (count - 1)
                cur = (h - total) * 0.5
                res = []
                for it, ch in zip(items_list, heights):
                    res.append((it, cur, ch))
                    cur += ch + gap
                return res
        target_ch = 140.0 if count <= 2 else 120.0
        ch = min(target_ch, (usable - gap * (count - 1)) / count)
        total = count * ch + gap * (count - 1)
        start = (h - total) * 0.5
        return [(it, start + i * (ch + gap), ch) for i, it in enumerate(items_list)]

    placements: list[tuple[dict, float, float, float, float, str]] = []
    for item, y, ch in _side_layout(left_items):
        placements.append((item, left_x, y, card_w, ch, "left"))
    for item, y, ch in _side_layout(right_items):
        placements.append((item, right_x, y, card_w, ch, "right"))

    # Layer 0: Orbital compass aura + smooth κ-Curve radiating spokes from center hub to each card
    if is_orbital:
        outer_orb = hub_r + 36.0
        svg.parts.append(
            f'<circle id="{svg._id("orb3")}" cx="{cx:.1f}" cy="{cy:.1f}" r="{outer_orb:.1f}" '
            f'fill="none" stroke="{accent_light}" stroke-width="1.0" stroke-dasharray="2,6" stroke-opacity="0.36"/>'
        )
        for deg in (0, 45, 90, 135, 180, 225, 270, 315):
            rad = math.radians(deg)
            t1x, t1y = cx + math.cos(rad) * (hub_r + 14.0), cy + math.sin(rad) * (hub_r + 14.0)
            t2x, t2y = cx + math.cos(rad) * (hub_r + 22.0), cy + math.sin(rad) * (hub_r + 22.0)
            svg.line(t1x, t1y, t2x, t2y, accent_light, sw=1.3, tag="otick")

    for item, bx, by, bw, bh, side in placements:
        _, _, badge_c, is_emp = _stage_tone_colors(item, col)
        card_mid_y = by + bh * 0.5
        target = (bx + bw, card_mid_y) if side == "left" else (bx, card_mid_y)
        ang = math.atan2(card_mid_y - cy, target[0] - cx)
        start = (cx + math.cos(ang) * (hub_r + 5.0), cy + math.sin(ang) * (hub_r + 5.0))
        mid = (0.50 * start[0] + 0.50 * target[0], 0.30 * start[1] + 0.70 * target[1])
        kfit = fit_kappa_curve_path([start, mid, target], closed=False, iterations=8)
        d = kfit["d"]
        if is_emp:
            svg.parts.append(
                f'<path id="{svg._id("saura")}" d="{d}" fill="none" stroke="{badge_c}" '
                f'stroke-width="{15 if is_orbital else 12}" stroke-linecap="round" stroke-opacity="{0.15 if is_orbital else 0.16}"/>'
            )
        elif is_orbital:
            svg.parts.append(
                f'<path id="{svg._id("saura")}" d="{d}" fill="none" stroke="{accent_light}" '
                f'stroke-width="7" stroke-linecap="round" stroke-opacity="0.10"/>'
            )
        svg.parts.append(
            f'<path id="{svg._id("spoke")}" d="{d}" fill="none" stroke="{badge_c if is_emp else col["line"]}" '
            f'stroke-width="{3.6 if is_emp else 2.2}" stroke-linecap="round"/>'
        )
        if is_orbital and is_emp:
            svg.parts.append(
                f'<circle id="{svg._id("dotring")}" cx="{target[0]:.1f}" cy="{target[1]:.1f}" r="9.0" '
                f'fill="{badge_c}" fill-opacity="0.16"/>'
            )
        svg.circle(target[0], target[1], 5.5 if is_emp else 4.2, badge_c if is_emp else col["line"], tag="dot")

    # Layer 1: Central High-Mass Visual Anchor (Hop 1 Lock)
    svg.parts.append(
        f'<circle id="{svg._id("hhalo2")}" cx="{cx:.1f}" cy="{cy:.1f}" r="{hub_r + 20:.1f}" '
        f'fill="{accent_light}" fill-opacity="{0.08 if is_orbital else 0.06}"/>'
    )
    svg.parts.append(
        f'<circle id="{svg._id("hhalo1")}" cx="{cx:.1f}" cy="{cy:.1f}" r="{hub_r + 9:.1f}" '
        f'fill="none" stroke="{accent_light}" stroke-width="1.6" stroke-dasharray="5,4" stroke-opacity="0.52"/>'
    )
    if is_orbital:
        # Crisp flat architectural prism octagon core with single subtle crystal light facet
        oct_pts = [
            (cx + hub_r * math.cos(math.radians(22.5 + 45.0 * k)),
             cy + hub_r * math.sin(math.radians(22.5 + 45.0 * k)))
            for k in range(8)
        ]
        svg.parts.append(
            f'<polygon id="{svg._id("hub")}" points="{_poly_pts_str(oct_pts)}" '
            f'fill="{col["dark"]}" stroke="{accent_light}" stroke-width="3.0" stroke-linejoin="round"/>'
        )
        facet_pts = [(cx, cy), oct_pts[6], oct_pts[7], oct_pts[0], oct_pts[1]]
        svg.parts.append(
            f'<polygon id="{svg._id("hfacet")}" points="{_poly_pts_str(facet_pts)}" '
            f'fill="{_tint(col["dark"], 0.14)}" stroke="none"/>'
        )
    else:
        svg.circle(cx, cy, hub_r, col["dark"], stroke=col["accent"], sw=3.2, tag="hub")

    hub_title_lines = wrap(str(center["title"]), 17.5, hub_r * 1.52, 2, "radial_focus_map.center.title", bold=True)
    hub_metric = str(center.get("metric") or center.get("subtitle") or "").strip()
    total_hub_h = len(hub_title_lines) * 23.0 + (28.0 if hub_metric else 0.0)
    hy = cy - total_hub_h * 0.5
    hy = _add_multiline(svg, cx, hy, hub_title_lines, 17.5, col["white"], bold=True, anchor="middle", line_step=23.0, tag="ht")
    if hub_metric:
        m_lines = wrap(hub_metric, 15.0, hub_r * 1.58, 2, "radial_focus_map.center.metric", bold=True)
        _add_multiline(svg, cx, hy + 6.0, m_lines, 15.0, "#D9E2EC", bold=True, anchor="middle", line_step=19.5, tag="hm")

    # Layer 2: Outer Strategic Engine Cards
    for idx, (item, bx, by, bw, bh, side) in enumerate(placements):
        stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(item, col)
        if is_orbital:
            cham = 11.0
            if side == "left":
                c_pts = [(bx + cham, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh), (bx, by + cham)]
            else:
                c_pts = [(bx, by), (bx + bw - cham, by), (bx + bw, by + cham), (bx + bw, by + bh), (bx, by + bh)]
            svg.parts.append(
                f'<polygon id="{svg._id("bcard")}" points="{_poly_pts_str(c_pts)}" '
                f'fill="{fill_c}" stroke="{stroke_c if is_emp else col["line"]}" '
                f'stroke-width="{2.2 if is_emp else 1.0}" stroke-linejoin="round"/>'
            )
            rail_x = (bx + bw - 5.0) if side == "left" else (bx + 1.0)
            svg.rect(rail_x, by + 2.0, 4.0, bh - 4.0, badge_c, rx=1.5, tag="brail")
        else:
            svg.rect(bx, by, bw, bh, fill_c, stroke=stroke_c, sw=2.2 if is_emp else 1.2, rx=8, tag="bcard")
            rail_x = (bx + bw - 5.5) if side == "left" else (bx + 1.0)
            svg.rect(rail_x, by + 2.0, 4.5, bh - 4.0, badge_c, rx=2, tag="brail")

        pad_l = 16.0 if side == "left" else 20.0
        pad_r = 20.0 if side == "left" else 16.0
        inner_w = bw - pad_l - pad_r

        name = str(item.get("name") or item.get("title") or f"分支 {idx + 1}").strip()
        share = str(item.get("share") or "").strip()
        metric = str(item.get("metric") or "").strip()
        note = str(item.get("note") or item.get("detail") or "").strip()

        sw_pill = max(56.0, text_width(share, 15.0, bold=True) + 20.0) if share else 0.0
        t_max = max(80.0, inner_w - sw_pill - 10.0) if share else inner_w
        title_sz = 18.0 if (is_spot and is_emp) else 17.0
        metric_sz = 23.0 if (is_spot and is_emp) else (22.0 if is_orbital else 21.0)
        t_lines = wrap(name, title_sz, t_max, 2, f"radial_focus_map.branches[{idx}].name", bold=True)
        n_lines = wrap(note, 15.0, inner_w, 2, f"radial_focus_map.branches[{idx}].note") if note else []

        content_h = max(24.0, len(t_lines) * 22.0) + (34.0 if metric else 0.0) + (len(n_lines) * 20.0 + 4.0 if n_lines else 0.0)
        cur_y = by + max(12.0, (bh - content_h) * 0.5)

        if share:
            svg.rect(bx + pad_l + inner_w - sw_pill, cur_y - 1.0, sw_pill, 25.0, badge_c, rx=3 if is_orbital else 4, tag="shbg")
            svg.text(bx + pad_l + inner_w - sw_pill * 0.5, cur_y + 12.0, share, 15.0, _ink(badge_c), bold=True, anchor="middle", tag="sh")

        ty = _add_multiline(svg, bx + pad_l, cur_y, t_lines, title_sz, col["dark"], bold=True, line_step=22.0, tag="bt")
        cur_y = max(cur_y + 27.0, ty + 4.0)
        if metric:
            svg.text(bx + pad_l, cur_y + 13.0, metric, metric_sz, badge_c if is_emp else col["dark"], bold=True, tag="bmet")
            cur_y += 32.0
        if n_lines:
            _add_multiline(svg, bx + pad_l, cur_y + 2.0, n_lines, 15.0, col["muted"], line_step=20.0, tag="bnote")

    svg._grow(h)
    markup, w_out, h_out = svg.markup(bottom_pad=4)
    markup = markup.replace("<svg ", f'<svg data-htr-radial-variant="{variant}" ', 1)
    return markup, w_out, h_out


# ---------------------------------------------------------------------------
# 3. ui.convergent_funnel_arc — Multi-Source Inputs -> S-Curves -> Hub -> Outcomes
# ---------------------------------------------------------------------------

def render_convergent_funnel_arc(spec: dict, colors: dict | None = None, width: int = 1180, prefix: str = "cf") -> tuple[str, float, float]:
    """Render 2..5 scattered inputs converging via monotonic S-curves into a unifying hub -> 1..3 outcomes."""
    inputs = spec.get("inputs") or spec.get("pain_points") or spec.get("sources")
    hub = spec.get("hub") or spec.get("core_platform") or spec.get("mechanism")
    outcomes = spec.get("outcomes") or spec.get("results") or spec.get("targets")
    if not isinstance(inputs, list) or not 2 <= len(inputs) <= 5:
        raise TemplateInputError("convergent_funnel_arc: requires 2..5 inputs")
    if not isinstance(hub, dict) or not str(hub.get("title") or "").strip():
        raise TemplateInputError("convergent_funnel_arc: requires hub object with 'title'")
    if not isinstance(outcomes, list) or not 1 <= len(outcomes) <= 3:
        raise TemplateInputError("convergent_funnel_arc: requires 1..3 outcomes")

    col = _resolve_gaze_colors(colors)
    w = max(780.0, float(width))
    h = min(468.0, max(295.0, float(spec.get("_slot_height") or 450.0) - 10.0))
    svg = _Svg(w, prefix, font=col["font"])

    left_w = w * 0.305
    hub_w = w * 0.215
    right_w = w * 0.285
    gap1 = w * 0.095
    gap2 = w - left_w - hub_w - right_w - gap1 - 16.0
    left_x = 8.0
    hub_x = left_x + left_w + gap1
    right_x = hub_x + hub_w + gap2

    def _stack_ys(count: int, target_ch: float, gap: float) -> tuple[list[float], float]:
        usable = h - 28.0
        ch = min(target_ch, (usable - gap * (count - 1)) / count)
        total = count * ch + gap * (count - 1)
        start = (h - total) * 0.5
        return [start + i * (ch + gap) for i in range(count)], ch

    in_ys, in_h = _stack_ys(len(inputs), 108.0 if len(inputs) >= 3 else 132.0, 22.0)
    out_ys, out_h = _stack_ys(len(outcomes), 152.0 if len(outcomes) <= 2 else 118.0, 28.0)

    hub_h = min(316.0, max(220.0, h * 0.68))
    hub_y = (h - hub_h) * 0.5

    # Layer 0: Monotonic, zero-overshoot cubic S-curves (Inputs -> Hub & Hub -> Outcomes)
    for i, y in enumerate(in_ys):
        sy = y + in_h * 0.5
        ty = hub_y + hub_h * ((i + 0.5) / len(inputs))
        p0 = (left_x + left_w, sy)
        p3 = (hub_x - 3.0, ty)
        d, c2 = _monotonic_s_curve(p0, p3, tension=0.52)
        svg.parts.append(
            f'<path id="{svg._id("inaura")}" d="{d}" fill="none" stroke="{col["line"]}" '
            f'stroke-width="11" stroke-linecap="round" stroke-opacity="0.18"/>'
        )
        svg.parts.append(
            f'<path id="{svg._id("inarc")}" d="{d}" fill="none" stroke="{col["dark"]}" '
            f'stroke-width="2.5" stroke-linecap="round"/>'
        )
        arr = _tangent_arrow_polygon(c2, p3, length=12.0, half_width=5.5)
        svg.parts.append(f'<polygon id="{svg._id("inarr")}" points="{_poly_pts_str(arr)}" fill="{col["dark"]}"/>')

    for i, (out_item, y) in enumerate(zip(outcomes, out_ys)):
        _, _, badge_c, is_emp = _stage_tone_colors(out_item, col)
        sy = hub_y + hub_h * ((i + 0.5) / len(outcomes))
        ty = y + out_h * 0.5
        p0 = (hub_x + hub_w, sy)
        p3 = (right_x - 4.0, ty)
        d, c2 = _monotonic_s_curve(p0, p3, tension=0.52)
        arc_c = badge_c if is_emp else col["accent"]
        svg.parts.append(
            f'<path id="{svg._id("outaura")}" d="{d}" fill="none" stroke="{arc_c}" '
            f'stroke-width="13" stroke-linecap="round" stroke-opacity="0.16"/>'
        )
        svg.parts.append(
            f'<path id="{svg._id("outarc")}" d="{d}" fill="none" stroke="{arc_c}" '
            f'stroke-width="3.2" stroke-linecap="round"/>'
        )
        arr = _tangent_arrow_polygon(c2, p3, length=13.0, half_width=6.0)
        svg.parts.append(f'<polygon id="{svg._id("outarr")}" points="{_poly_pts_str(arr)}" fill="{arc_c}"/>')

    # Layer 1: Left Input Cards (vertically centered content)
    for i, (inp, y) in enumerate(zip(inputs, in_ys)):
        if not isinstance(inp, dict):
            raise TemplateInputError(f"convergent_funnel_arc.inputs[{i}]: must be an object")
        stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(inp, col)
        svg.rect(left_x, y, left_w, in_h, fill_c, stroke=stroke_c, sw=1.4, rx=7, tag="incard")
        svg.rect(left_x + 1.0, y + 2.0, 4.5, in_h - 4.0, badge_c if is_emp else col["muted"], rx=2, tag="inrail")
        ttl = str(inp.get("title") or "").strip()
        det = str(inp.get("detail") or inp.get("note") or "").strip()
        t_lines = wrap(ttl, 16.5, left_w - 30.0, 2, f"convergent_funnel_arc.inputs[{i}].title", bold=True)
        d_lines = wrap(det, 15.0, left_w - 30.0, 2, f"convergent_funnel_arc.inputs[{i}].detail") if det else []
        ch = len(t_lines) * 21.5 + (len(d_lines) * 20.0 + 6.0 if d_lines else 0.0)
        cy_t = y + max(10.0, (in_h - ch) * 0.5)
        cy_t = _add_multiline(svg, left_x + 18.0, cy_t, t_lines, 16.5, col["dark"], bold=True, line_step=21.5, tag="int")
        if d_lines:
            _add_multiline(svg, left_x + 18.0, cy_t + 5.0, d_lines, 15.0, col["muted"], line_step=20.0, tag="ind")

    # Layer 2: Central Unifying Pillar
    svg.rect(hub_x, hub_y, hub_w, hub_h, col["dark"], stroke=col["accent"], sw=2.6, rx=10, tag="hubbox")
    svg.rect(hub_x + 1.5, hub_y + 1.5, hub_w - 3.0, 7.5, col["accent"], rx=3, tag="hubtop")
    ht_lines = wrap(str(hub["title"]), 18, hub_w - 28.0, 3, "convergent_funnel_arc.hub.title", bold=True)
    h_det = str(hub.get("detail") or hub.get("subtitle") or "").strip()
    hd_lines = wrap(h_det, 15.0, hub_w - 28.0, 5, "convergent_funnel_arc.hub.detail") if h_det else []
    block_h = len(ht_lines) * 24.0 + (20.0 + len(hd_lines) * 21.0 if hd_lines else 0.0)
    hy = hub_y + (hub_h - block_h) * 0.5
    hy = _add_multiline(svg, hub_x + hub_w * 0.5, hy, ht_lines, 18, col["white"], bold=True, anchor="middle", line_step=24.0, tag="ht")
    if hd_lines:
        svg.line(hub_x + 26.0, hy + 8.0, hub_x + hub_w - 26.0, hy + 8.0, col["accent"], sw=2.0, tag="hrule")
        _add_multiline(svg, hub_x + hub_w * 0.5, hy + 20.0, hd_lines, 15.0, "#DCE8F2", anchor="middle", line_step=21.0, tag="hd")

    # Layer 3: Right Quantified Outcome Cards (vertically centered)
    for i, (out_item, y) in enumerate(zip(outcomes, out_ys)):
        if not isinstance(out_item, dict):
            raise TemplateInputError(f"convergent_funnel_arc.outcomes[{i}]: must be an object")
        stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(out_item, col)
        if not is_emp and i == 0:
            stroke_c, fill_c, badge_c, is_emp = col["accent"], col["accent_soft"], col["accent"], True
        svg.rect(right_x, y, right_w, out_h, fill_c, stroke=stroke_c, sw=2.2 if is_emp else 1.4, rx=8, tag="outcard")
        svg.rect(right_x + 1.0, y + 1.0, right_w - 2.0, 5.5 if is_emp else 3.5, badge_c, rx=2, tag="outbar")
        ttl = str(out_item.get("title") or "").strip()
        met = str(out_item.get("metric") or "").strip()
        det = str(out_item.get("detail") or out_item.get("note") or "").strip()

        t_lines = wrap(ttl, 16.5, right_w - 30.0, 2, f"convergent_funnel_arc.outcomes[{i}].title", bold=True) if ttl else []
        d_lines = wrap(det, 15.0, right_w - 30.0, 2, f"convergent_funnel_arc.outcomes[{i}].detail") if det else []
        ch = len(t_lines) * 21.5 + (38.0 if met else 0.0) + (len(d_lines) * 20.0 + 4.0 if d_lines else 0.0)
        cur_y = y + max(12.0, (out_h - ch) * 0.5)

        if t_lines:
            cur_y = _add_multiline(svg, right_x + 16.0, cur_y, t_lines, 16.5, col["dark"], bold=True, line_step=21.5, tag="outt") + 4.0
        if met:
            svg.text(right_x + 16.0, cur_y + 15.0, met, 27, badge_c if is_emp else col["dark"], bold=True, tag="outm")
            cur_y += 36.0
        if d_lines:
            _add_multiline(svg, right_x + 16.0, cur_y + 2.0, d_lines, 15.0, col["muted"], line_step=20.0, tag="outd")

    svg._grow(h)
    return svg.markup(bottom_pad=4)


# ---------------------------------------------------------------------------
# 4. ui.spatial_zone_canvas — Layered Non-Rectangular Spatial Metaphor Canvas
# ---------------------------------------------------------------------------

def render_spatial_zone_canvas(spec: dict, colors: dict | None = None, width: int = 1180, prefix: str = "sz") -> tuple[str, float, float]:
    """Render non-rectangular layered architectural polygon zones (house / campus_zones / layered_rings)."""
    zones = spec.get("zones") or spec.get("pillars") or spec.get("items")
    if not isinstance(zones, list) or not 2 <= len(zones) <= 6:
        raise TemplateInputError("spatial_zone_canvas: requires 2..6 zones")
    metaphor = str(spec.get("metaphor") or "house").strip().lower()
    if metaphor not in {"house", "campus_zones", "layered_rings"}:
        metaphor = "house"

    col = _resolve_gaze_colors(colors)
    w = max(760.0, float(width))
    h = min(465.0, max(295.0, float(spec.get("_slot_height") or 445.0) - 10.0))
    svg = _Svg(w, prefix, font=col["font"])

    crown = spec.get("crown") or spec.get("roof")
    foundation = spec.get("foundation") or spec.get("base")

    top_y = 8.0
    bot_y = h - 8.0
    if metaphor == "house":
        roof_h = 88.0 if isinstance(crown, dict) else 54.0
        roof_poly = [(w * 0.50, top_y), (w - 22.0, top_y + roof_h), (22.0, top_y + roof_h)]
        roof_bleed = apply_seam_bleed(roof_poly, 1.2)
        svg.parts.append(f'<polygon id="{svg._id("rback")}" points="{_poly_pts_str(roof_bleed)}" fill="{col["dark"]}"/>')
        svg.parts.append(
            f'<polygon id="{svg._id("roof")}" points="{_poly_pts_str(roof_poly)}" '
            f'fill="{col["dark"]}" stroke="{col["accent"]}" stroke-width="2.0"/>'
        )
        if isinstance(crown, dict):
            ct = str(crown.get("title") or "").strip()
            cs = str(crown.get("subtitle") or crown.get("metric") or "").strip()
            svg.text(w * 0.50, top_y + roof_h * 0.57, ct, 19, col["white"], bold=True, anchor="middle", tag="rt")
            if cs:
                svg.text(w * 0.50, top_y + roof_h * 0.83, cs, 15.0, "#C6E2F7", anchor="middle", tag="rs")

        found_h = 68.0 if isinstance(foundation, dict) else 0.0
        zones_top = top_y + roof_h + 16.0
        zones_bot = bot_y - (found_h + 16.0 if found_h else 0.0)
        zones_h = max(160.0, min(255.0, zones_bot - zones_top))
        zones_bot = zones_top + zones_h

        n = len(zones)
        gap = 18.0
        margin_x = 30.0
        zw = (w - 2.0 * margin_x - gap * (n - 1)) / n
        chamfer = 16.0
        for i, z in enumerate(zones):
            if not isinstance(z, dict):
                raise TemplateInputError(f"spatial_zone_canvas.zones[{i}]: must be an object")
            stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(z, col)
            zx = margin_x + i * (zw + gap)
            poly = [
                (zx + chamfer, zones_top),
                (zx + zw - chamfer, zones_top),
                (zx + zw, zones_top + chamfer),
                (zx + zw, zones_top + zones_h),
                (zx, zones_top + zones_h),
                (zx, zones_top + chamfer),
            ]
            svg.parts.append(
                f'<polygon id="{svg._id("zpoly")}" points="{_poly_pts_str(poly)}" '
                f'fill="{fill_c}" stroke="{stroke_c}" stroke-width="{2.2 if is_emp else 1.3}"/>'
            )
            cap_poly = [
                (zx + chamfer, zones_top),
                (zx + zw - chamfer, zones_top),
                (zx + zw, zones_top + chamfer),
                (zx, zones_top + chamfer),
            ]
            svg.parts.append(f'<polygon id="{svg._id("zcap")}" points="{_poly_pts_str(cap_poly)}" fill="{badge_c}"/>')

            ttl = str(z.get("title") or z.get("name") or "").strip()
            met = str(z.get("metric") or "").strip()
            det = str(z.get("detail") or z.get("note") or "").strip()
            t_lines = wrap(ttl, 17, zw - 28.0, 2, f"spatial_zone_canvas.zones[{i}].title", bold=True)
            d_lines = wrap(det, 14.5, zw - 32.0, 4, f"spatial_zone_canvas.zones[{i}].detail") if det else []

            body_area_top = zones_top + chamfer + 10.0
            body_area_h = zones_h - chamfer - 20.0
            content_h = len(t_lines) * 22.0 + (40.0 if met else 0.0) + (len(d_lines) * 21.0 + 12.0 if d_lines else 0.0)
            cur_y = body_area_top + max(6.0, (body_area_h - content_h) * 0.45)

            cur_y = _add_multiline(svg, zx + zw * 0.5, cur_y, t_lines, 17, col["dark"], bold=True, anchor="middle", line_step=22.0, tag="zt") + 8.0
            if met:
                svg.text(zx + zw * 0.5, cur_y + 14.0, met, 26, badge_c if is_emp else col["dark"], bold=True, anchor="middle", tag="zm")
                cur_y += 38.0
            if d_lines:
                svg.line(zx + zw * 0.28, cur_y - 2.0, zx + zw * 0.72, cur_y - 2.0, stroke_c if is_emp else col["rule"], sw=1.4, tag="zdiv")
                _add_multiline(svg, zx + zw * 0.5, cur_y + 10.0, d_lines, 14.5, col["muted"], anchor="middle", line_step=21.0, tag="zd")

        if isinstance(foundation, dict):
            fy = zones_bot + 16.0
            f_poly = [(22.0, fy), (w - 22.0, fy), (w - 12.0, fy + found_h), (12.0, fy + found_h)]
            svg.parts.append(
                f'<polygon id="{svg._id("found")}" points="{_poly_pts_str(f_poly)}" '
                f'fill="{col["surface"]}" stroke="{col["dark"]}" stroke-width="1.6"/>'
            )
            ft = str(foundation.get("title") or "").strip()
            fd = str(foundation.get("detail") or "").strip()
            svg.text(w * 0.50, fy + 24.0, ft, 16, col["dark"], bold=True, anchor="middle", tag="ft")
            if fd:
                svg.text(w * 0.50, fy + 48.0, fd, 15.0, col["muted"], anchor="middle", tag="fd")
            h = max(h, fy + found_h + 6.0)
    else:
        n = len(zones)
        cols = 2 if n <= 4 else 3
        rows = math.ceil(n / cols)
        gap_x, gap_y = 18.0, 18.0
        pad_x = 18.0
        top_offset = 46.0 if isinstance(crown, dict) else 10.0
        if isinstance(crown, dict):
            svg.rect(pad_x, 6.0, w - 2 * pad_x, 32.0, col["dark"], rx=6, tag="hdrbar")
            svg.text(w * 0.50, 22.0, str(crown.get("title") or ""), 16, col["white"], bold=True, anchor="middle", tag="hdrt")
        zw = (w - 2 * pad_x - gap_x * (cols - 1)) / cols
        zh = (h - top_offset - 12.0 - gap_y * (rows - 1)) / rows
        cut = 18.0
        for i, z in enumerate(zones):
            r_idx, c_idx = divmod(i, cols)
            zx = pad_x + c_idx * (zw + gap_x)
            zy = top_offset + r_idx * (zh + gap_y)
            stroke_c, fill_c, badge_c, is_emp = _stage_tone_colors(z, col)
            poly = [
                (zx, zy),
                (zx + zw - cut, zy),
                (zx + zw, zy + cut),
                (zx + zw, zy + zh),
                (zx + cut, zy + zh),
                (zx, zy + zh - cut),
            ]
            svg.parts.append(
                f'<polygon id="{svg._id("cpoly")}" points="{_poly_pts_str(poly)}" '
                f'fill="{fill_c}" stroke="{stroke_c}" stroke-width="{2.2 if is_emp else 1.3}"/>'
            )
            svg.rect(zx + 1.0, zy + 1.0, 5.0, zh - cut - 2.0, badge_c, rx=2, tag="crail")
            ttl = str(z.get("title") or z.get("name") or "").strip()
            met = str(z.get("metric") or "").strip()
            det = str(z.get("detail") or z.get("note") or "").strip()
            t_lines = wrap(ttl, 17, zw - 38.0, 2, f"spatial_zone_canvas.zones[{i}].title", bold=True)
            d_lines = wrap(det, 14.5, zw - 38.0, 3, f"spatial_zone_canvas.zones[{i}].detail") if det else []
            ch = len(t_lines) * 22.0 + (34.0 if met else 0.0) + (len(d_lines) * 20.0 + 4.0 if d_lines else 0.0)
            cur_y = zy + max(14.0, (zh - ch) * 0.45)
            cur_y = _add_multiline(svg, zx + 20.0, cur_y, t_lines, 17, col["dark"], bold=True, line_step=22.0, tag="ct") + 4.0
            if met:
                svg.text(zx + 20.0, cur_y + 12.0, met, 22, badge_c if is_emp else col["dark"], bold=True, tag="cm")
                cur_y += 32.0
            if d_lines:
                _add_multiline(svg, zx + 20.0, cur_y + 2.0, d_lines, 14.5, col["muted"], line_step=20.0, tag="cd")

    svg._grow(h)
    return svg.markup(bottom_pad=4)


# ---------------------------------------------------------------------------
# 5. ui.digital_tree — Sculptural Asymmetric Digital Circuit Tree & Roots
# ---------------------------------------------------------------------------

_DIGITAL_TREE_POLYCHROME = (
    "#0077C8", "#2B6E7D", "#C88A2B", "#6B5B95",
    "#3D7A5A", "#B85C4B", "#4A6FA5", "#8B6F4E",
)
_DIGITAL_TREE_DEFAULT_ICONS = (
    "code", "video", "science", "agent", "factory", "reasoning", "chart", "layers",
)


def _digital_tree_icon_svg(kind: str, cx: float, cy: float, r: float) -> str:
    """Crisp minimalist white vector icons proportionally scaled to varied-size circles."""
    k = str(kind or "").strip().lower()
    s = r * 0.48
    w = f"{max(2.0, r * 0.078):.1f}"
    wt = f"{max(1.6, r * 0.062):.1f}"
    if k in {"code", "dev", "coding", "vibe"}:
        return (
            f'<polyline points="{cx-s*0.42:.1f},{cy-s*0.52:.1f} {cx-s*0.95:.1f},{cy:.1f} {cx-s*0.42:.1f},{cy+s*0.52:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<polyline points="{cx+s*0.42:.1f},{cy-s*0.52:.1f} {cx+s*0.95:.1f},{cy:.1f} {cx+s*0.42:.1f},{cy+s*0.52:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<line x1="{cx+s*0.18:.1f}" y1="{cy-s*0.65:.1f}" x2="{cx-s*0.18:.1f}" y2="{cy+s*0.65:.1f}" '
            f'stroke="#FFFFFF" stroke-width="{w}" stroke-linecap="round"/>'
        )
    if k in {"video", "media", "aigc", "play"}:
        return (
            f'<rect x="{cx-s*0.92:.1f}" y="{cy-s*0.66:.1f}" width="{s*1.84:.1f}" height="{s*1.32:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}"/>'
            f'<polygon points="{cx-s*0.24:.1f},{cy-s*0.36:.1f} {cx+s*0.42:.1f},{cy:.1f} {cx-s*0.24:.1f},{cy+s*0.36:.1f}" fill="#FFFFFF"/>'
        )
    if k in {"science", "cube", "cad", "sim", "ai4s", "model"}:
        return (
            f'<polygon points="{cx:.1f},{cy-s*0.88:.1f} {cx+s*0.82:.1f},{cy-s*0.42:.1f} {cx+s*0.82:.1f},{cy+s*0.42:.1f} '
            f'{cx:.1f},{cy+s*0.88:.1f} {cx-s*0.82:.1f},{cy+s*0.42:.1f} {cx-s*0.82:.1f},{cy-s*0.42:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linejoin="round"/>'
            f'<polyline points="{cx-s*0.82:.1f},{cy-s*0.42:.1f} {cx:.1f},{cy+s*0.04:.1f} {cx+s*0.82:.1f},{cy-s*0.42:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{wt}"/>'
            f'<line x1="{cx:.1f}" y1="{cy+s*0.04:.1f}" x2="{cx:.1f}" y2="{cy+s*0.88:.1f}" stroke="#FFFFFF" stroke-width="{wt}"/>'
        )
    if k in {"agent", "network", "workflow", "nodes", "office"}:
        return (
            f'<circle cx="{cx:.1f}" cy="{cy-s*0.62:.1f}" r="{s*0.26:.1f}" fill="#FFFFFF"/>'
            f'<circle cx="{cx-s*0.68:.1f}" cy="{cy+s*0.48:.1f}" r="{s*0.24:.1f}" fill="#FFFFFF"/>'
            f'<circle cx="{cx+s*0.68:.1f}" cy="{cy+s*0.48:.1f}" r="{s*0.24:.1f}" fill="#FFFFFF"/>'
            f'<line x1="{cx:.1f}" y1="{cy-s*0.36:.1f}" x2="{cx-s*0.54:.1f}" y2="{cy+s*0.28:.1f}" stroke="#FFFFFF" stroke-width="{w}"/>'
            f'<line x1="{cx:.1f}" y1="{cy-s*0.36:.1f}" x2="{cx+s*0.54:.1f}" y2="{cy+s*0.28:.1f}" stroke="#FFFFFF" stroke-width="{w}"/>'
            f'<line x1="{cx-s*0.44:.1f}" y1="{cy+s*0.48:.1f}" x2="{cx+s*0.44:.1f}" y2="{cy+s*0.48:.1f}" stroke="#FFFFFF" stroke-width="{wt}"/>'
        )
    if k in {"factory", "gear", "ops", "manufacturing", "robot", "tool"}:
        pts = []
        for i in range(12):
            ang = math.radians(i * 30.0)
            rad_i = s * (0.90 if i % 2 == 0 else 0.64)
            pts.append(f"{cx + math.cos(ang)*rad_i:.1f},{cy + math.sin(ang)*rad_i:.1f}")
        return (
            f'<polygon points="{" ".join(pts)}" fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linejoin="round"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.30:.1f}" fill="#FFFFFF"/>'
        )
    if k in {"chart", "bar", "data", "analytics", "metric"}:
        bw = s * 0.34
        return (
            f'<rect x="{cx-s*0.78:.1f}" y="{cy+s*0.10:.1f}" width="{bw:.1f}" height="{s*0.68:.1f}" fill="#FFFFFF"/>'
            f'<rect x="{cx-s*0.17:.1f}" y="{cy-s*0.32:.1f}" width="{bw:.1f}" height="{s*1.10:.1f}" fill="#FFFFFF"/>'
            f'<rect x="{cx+s*0.44:.1f}" y="{cy-s*0.74:.1f}" width="{bw:.1f}" height="{s*1.52:.1f}" fill="#FFFFFF"/>'
        )
    if k in {"layers", "stack", "platform", "kb", "knowledge"}:
        return (
            f'<polygon points="{cx:.1f},{cy-s*0.80:.1f} {cx+s*0.88:.1f},{cy-s*0.34:.1f} {cx:.1f},{cy+s*0.12:.1f} {cx-s*0.88:.1f},{cy-s*0.34:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linejoin="round"/>'
            f'<polyline points="{cx-s*0.88:.1f},{cy+s*0.16:.1f} {cx:.1f},{cy+s*0.62:.1f} {cx+s*0.88:.1f},{cy+s*0.16:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{wt}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    if k in {"target", "goal", "focus"}:
        return (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.84:.1f}" fill="none" stroke="#FFFFFF" stroke-width="{w}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.46:.1f}" fill="none" stroke="#FFFFFF" stroke-width="{wt}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.18:.1f}" fill="#FFFFFF"/>'
        )
    if k in {"users", "team", "org", "people"}:
        return (
            f'<circle cx="{cx:.1f}" cy="{cy-s*0.38:.1f}" r="{s*0.30:.1f}" fill="#FFFFFF"/>'
            f'<path d="M {cx-s*0.68:.1f} {cy+s*0.72:.1f} C {cx-s*0.68:.1f} {cy+s*0.16:.1f}, {cx+s*0.68:.1f} {cy+s*0.16:.1f}, {cx+s*0.68:.1f} {cy+s*0.72:.1f}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linecap="round"/>'
        )
    # Default / "reasoning" / "shield" / "security": Shield + checkmark
    return (
        f'<path d="M {cx:.1f} {cy-s*0.88:.1f} L {cx+s*0.76:.1f} {cy-s*0.56:.1f} '
        f'L {cx+s*0.76:.1f} {cy+s*0.10:.1f} C {cx+s*0.76:.1f} {cy+s*0.56:.1f}, {cx+s*0.34:.1f} {cy+s*0.80:.1f}, {cx:.1f} {cy+s*0.92:.1f} '
        f'C {cx-s*0.34:.1f} {cy+s*0.80:.1f}, {cx-s*0.76:.1f} {cy+s*0.56:.1f}, {cx-s*0.76:.1f} {cy+s*0.10:.1f} '
        f'L {cx-s*0.76:.1f} {cy-s*0.56:.1f} Z" fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linejoin="round"/>'
        f'<polyline points="{cx-s*0.34:.1f},{cy+s*0.02:.1f} {cx-s*0.06:.1f},{cy+s*0.30:.1f} {cx+s*0.40:.1f},{cy-s*0.24:.1f}" '
        f'fill="none" stroke="#FFFFFF" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def _digital_tree_size_override(raw_size: str | None, default_r: float) -> float:
    s = str(raw_size or "").strip().lower()
    if s in {"lg", "large", "hero"}:
        return 40.0
    if s in {"md", "medium"}:
        return 30.0
    if s in {"sm", "small"}:
        return 24.0
    return default_r


def render_digital_tree(
    spec: dict,
    *,
    colors: dict | None = None,
    width: int = 1180,
    prefix: str = "dt",
) -> tuple[str, float, float]:
    """Compile `ui.digital_tree` to a sculptural asymmetric Digital Circuit Tree + optional circuit roots.

    Features:
      - 4 parallel trunk strands bifurcating into continuous sweeping botanical arcs (zero 90-deg PCB pipes)
      - Varied-size primary capability circles in diagonal asymmetric balance (uniform accent by default,
        or explicit categorical polychrome equity via `color_mode="polychrome"`)
      - Lush multi-scale tinted satellite canopy bubbles strictly clear of all dashed leader corridors
      - Optional 2..4 continuous digital circuit roots below a subtle curved ground horizon + open root labels.
    """
    branches = spec.get("branches")
    if not isinstance(branches, list) or not (4 <= len(branches) <= 8):
        raise TemplateInputError("digital_tree: requires 4..8 branches")
    roots = spec.get("roots") or []
    if roots and (not isinstance(roots, list) or not (2 <= len(roots) <= 4)):
        raise TemplateInputError("digital_tree: roots must be empty or 2..4 items")

    col = _resolve_gaze_colors(colors)
    accent = col["accent"]
    dark = col["dark"]
    ink = col["ink"]
    muted = col["muted"]
    rule = col["rule"]
    font = col["font"]
    navy = "#1D4263" if dark.upper() in {"#333F48", "#1F2937", "#111827", "#1E293B"} else dark
    sky1 = _tint(accent, 0.62)
    sky2 = _tint(accent, 0.77)

    color_mode = str(spec.get("color_mode") or "monochrome").strip().lower()
    heading = str(spec.get("heading") or spec.get("title") or "").strip()
    y_off = 32.0 if heading else 0.0

    # Base coordinate space 1184 x (468 with roots | 378 without roots)
    W = 1184.0
    has_roots = len(roots) >= 2
    base_h = 468.0 if has_roots else 378.0
    H = base_h + y_off

    # Preset asymmetric curved-bough + multi-scale node layouts for n = 4..8
    # Each node tuple: (side, cx, cy, default_r, callout_y_top, target_x, target_y, elbow_dx)
    n = len(branches)
    if n == 4:
        slots = [
            ("L", 506.0, 128.0, 40.0, 44.0, 463.0, 114.0, 26.0),
            ("L", 408.0, 242.0, 27.0, 198.0, 378.0, 242.0, 22.0),
            ("R", 644.0, 82.0, 30.0, 20.0, 677.0, 82.0, 26.0),
            ("R", 726.0, 206.0, 42.0, 174.0, 771.0, 198.0, 22.0),
        ]
        boughs = [
            ("M 574 352 L 574 306 C 574 268, 502 264, 408 242", 4.2, navy),
            ("M 512 268 C 478 294, 446 312, 412 322", 2.8, navy),
            ("M 584 352 L 584 206 C 584 166, 558 144, 506 128", 4.4, navy),
            ("M 594 352 L 594 176 C 594 132, 632 118, 644 82", 4.4, navy),
            ("M 604 352 L 604 260 C 604 222, 650 208, 726 206", 4.4, navy),
            ("M 604 318 C 660 322, 720 310, 766 292", 3.0, navy),
        ]
        satellites = [
            (506, 128, 452, 66, 16, sky1), (452, 66, 420, 48, 9, sky2),
            (506, 128, 534, 50, 17, sky2), (506, 128, 442, 164, 18, sky2),
            (408, 242, 366, 196, 14, sky2), (408, 242, 366, 286, 13, sky1),
            (644, 82, 694, 30, 20, sky1), (644, 82, 712, 118, 13, sky2),
            (726, 206, 798, 148, 20, sky1), (726, 206, 796, 252, 23, sky1),
            (796, 252, 840, 236, 11, sky2),
        ]
        tip_bubbles = [(412, 322, 15, sky1), (766, 292, 17, sky1)]
    elif n == 5:
        slots = [
            ("L", 514.0, 134.0, 40.0, 28.0, 476.0, 114.0, 26.0),
            ("L", 384.0, 184.0, 26.0, 148.0, 355.0, 184.0, 22.0),
            ("L", 448.0, 266.0, 24.0, 262.0, 421.0, 266.0, 30.0),
            ("R", 644.0, 82.0, 31.0, 26.0, 678.0, 82.0, 26.0),
            ("R", 726.0, 202.0, 42.0, 178.0, 771.0, 194.0, 22.0),
        ]
        boughs = [
            ("M 574 352 L 574 322 C 574 294, 522 292, 476 278 C 446 268, 412 248, 362 222", 4.2, navy),
            ("M 504 287 C 474 302, 444 316, 410 326", 2.8, navy),
            ("M 518 289 C 492 262, 468 234, 446 206", 2.8, navy),
            ("M 584 352 L 584 214 C 584 176, 560 152, 514 134", 4.4, navy),
            ("M 584 248 C 580 198, 522 156, 456 160 C 422 162, 400 172, 384 184", 3.6, navy),
            ("M 594 352 L 594 176 C 594 134, 632 118, 644 82", 4.4, navy),
            ("M 604 352 L 604 256 C 604 218, 650 204, 726 202", 4.4, navy),
            ("M 604 320 C 660 324, 722 312, 768 294", 3.0, navy),
        ]
        satellites = [
            (514, 134, 458, 72, 16, sky1), (458, 72, 428, 56, 9, sky2),
            (514, 134, 534, 54, 18, sky2), (514, 134, 446, 152, 17, sky2),
            (384, 184, 350, 146, 12, sky2), (384, 184, 356, 222, 14, sky1),
            (448, 266, 396, 304, 13, sky2),
            (644, 82, 692, 30, 20, sky1), (644, 82, 712, 118, 13, sky2),
            (726, 202, 796, 146, 20, sky1), (726, 202, 796, 248, 23, sky1),
            (796, 248, 840, 234, 11, sky2),
        ]
        tip_bubbles = [(446, 206, 20, sky1), (410, 326, 15, sky1), (768, 294, 18, sky1)]
    elif n == 6:
        slots = [
            ("L", 514.0, 134.0, 40.0, 28.0, 476.0, 114.0, 26.0),
            ("L", 384.0, 184.0, 26.0, 148.0, 355.0, 184.0, 22.0),
            ("L", 448.0, 266.0, 24.0, 262.0, 421.0, 266.0, 30.0),
            ("R", 636.0, 76.0, 30.0, 12.0, 669.0, 76.0, 26.0),
            ("R", 714.0, 174.0, 42.0, 126.0, 758.0, 166.0, 20.0),
            ("R", 696.0, 272.0, 26.0, 246.0, 725.0, 272.0, 26.0),
        ]
        boughs = [
            ("M 574 352 L 574 322 C 574 294, 522 292, 476 278 C 446 268, 412 248, 362 222", 4.2, navy),
            ("M 504 287 C 474 302, 444 316, 410 326", 2.8, navy),
            ("M 468 304 C 464 318, 464 328, 472 336", 1.9, navy),
            ("M 518 289 C 492 262, 468 234, 446 206", 2.8, navy),
            ("M 584 352 L 584 214 C 584 176, 560 152, 514 134", 4.4, navy),
            ("M 584 248 C 580 198, 522 156, 456 160 C 422 162, 400 172, 384 184", 3.6, navy),
            ("M 594 352 L 594 176 C 594 134, 628 118, 636 76", 4.4, navy),
            ("M 604 352 L 604 238 C 604 196, 640 178, 714 174", 4.4, navy),
            ("M 604 298 C 612 262, 646 254, 696 272", 3.4, navy),
            ("M 604 324 C 658 328, 720 318, 766 304", 3.0, navy),
        ]
        satellites = [
            (514, 134, 458, 72, 16, sky1), (458, 72, 428, 56, 9, sky2),
            (458, 72, 456, 38, 7, sky1), (514, 134, 534, 54, 18, sky2),
            (534, 54, 560, 26, 8, sky1), (514, 134, 446, 152, 17, sky2),
            (384, 184, 350, 146, 12, sky2), (384, 184, 356, 222, 14, sky1),
            (448, 266, 396, 238, 10, sky2), (448, 266, 396, 304, 13, sky2),
            (636, 76, 684, 28, 20, sky1), (684, 28, 646, 16, 7, sky2),
            (636, 76, 706, 108, 13, sky2), (594, 176, 636, 138, 13, sky2),
            (714, 174, 788, 122, 21, sky1), (788, 122, 822, 102, 9, sky2),
            (714, 174, 788, 216, 24, sky1), (788, 216, 836, 200, 12, sky2),
            (788, 216, 824, 244, 11, sky2), (766, 304, 804, 294, 8, sky2),
            (660, 322, 660, 314, 9, sky2),
        ]
        tip_bubbles = [
            (446, 206, 20, sky1), (410, 326, 15, sky1),
            (472, 336, 9, sky2), (766, 304, 18, sky1),
        ]
    else:
        # 7 (4L+3R) or 8 (4L+4R) nodes — preserves exact Digital Tree 7/8 asymmetric cluster
        slots_l = [
            ("L", 514.0, 118.0, 37.0, 12.0, 474.0, 106.0, 24.0),
            ("L", 386.0, 170.0, 25.0, 98.0, 358.0, 170.0, 20.0),
            ("L", 456.0, 236.0, 23.0, 184.0, 430.0, 236.0, 28.0),
            ("L", 498.0, 302.0, 22.0, 270.0, 473.0, 302.0, 26.0),
        ]
        if n == 7:
            slots_r = [
                ("R", 638.0, 74.0, 29.0, 16.0, 670.0, 74.0, 24.0),
                ("R", 714.0, 172.0, 40.0, 132.0, 757.0, 166.0, 20.0),
                ("R", 696.0, 274.0, 26.0, 252.0, 725.0, 274.0, 24.0),
            ]
        else:
            slots_r = [
                ("R", 638.0, 72.0, 28.0, 8.0, 669.0, 72.0, 24.0),
                ("R", 716.0, 152.0, 38.0, 94.0, 757.0, 148.0, 20.0),
                ("R", 704.0, 236.0, 25.0, 180.0, 732.0, 236.0, 24.0),
                ("R", 688.0, 308.0, 22.0, 268.0, 713.0, 308.0, 24.0),
            ]
        slots = slots_l + slots_r
        boughs = [
            ("M 574 352 L 574 322 C 574 304, 538 302, 498 302", 3.8, navy),
            ("M 574 316 C 540 294, 492 268, 456 236", 3.6, navy),
            ("M 584 352 L 584 202 C 584 162, 558 136, 514 118", 4.4, navy),
            ("M 584 236 C 578 188, 520 148, 456 150 C 422 152, 402 160, 386 170", 3.5, navy),
            ("M 594 352 L 594 172 C 594 130, 628 114, 638 72", 4.4, navy),
            ("M 604 352 L 604 226 C 604 184, 642 164, 716 156", 4.4, navy),
            ("M 604 282 C 618 248, 654 236, 704 236", 3.4, navy),
            ("M 604 322 C 646 322, 688 318, 760 302", 3.0, navy),
        ]
        satellites = [
            (514, 118, 460, 56, 15, sky1), (460, 56, 430, 42, 8, sky2),
            (514, 118, 536, 46, 16, sky2), (386, 170, 352, 134, 11, sky2),
            (386, 170, 356, 206, 12, sky1), (498, 302, 438, 330, 12, sky1),
            (638, 72, 686, 26, 18, sky1), (716, 156, 788, 110, 19, sky1),
            (716, 156, 792, 196, 21, sky1), (792, 196, 836, 186, 10, sky2),
        ]
        tip_bubbles = [(760, 302, 15, sky1)]

    # Build clean SVG markup via deterministic string assembly (translated vertically by y_off when heading exists)
    from xml.sax.saxutils import escape as _xml_esc

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}">',
    ]
    if heading:
        parts.append(
            f'<text x="12" y="22" font-family="{font}" font-size="16" font-weight="700" '
            f'fill="{ink}">{_xml_esc(heading)}</text>'
        )

    def _ty(y: float) -> float:
        return y + y_off

    def _shift_path_y(d_str: str, dy: float) -> str:
        if abs(dy) < 1e-6:
            return d_str
        toks = d_str.replace(",", " ").split()
        out: list[str] = []
        i = 0
        while i < len(toks):
            t = toks[i]
            if t in {"M", "L", "Q", "C"}:
                out.append(t)
                cnt = {"M": 1, "L": 1, "Q": 2, "C": 3}[t]
                i += 1
                for _ in range(cnt):
                    x_v = float(toks[i])
                    y_v = float(toks[i + 1]) + dy
                    out.append(f"{x_v:.1f} {y_v:.1f}")
                    i += 2
            else:
                out.append(t)
                i += 1
        return " ".join(out)

    # 0. Ground horizon (or subtle trunk collar when no roots)
    if has_roots:
        parts.append(f'<path d="{_shift_path_y("M 288 358 Q 592 340 896 358", y_off)}" fill="none" stroke="#B8CADB" stroke-width="1.4" stroke-linecap="round"/>')
        parts.append(f'<path d="{_shift_path_y("M 412 362 Q 592 348 772 362", y_off)}" fill="none" stroke="#D8E4F0" stroke-width="1.0" stroke-linecap="round"/>')
    else:
        parts.append(f'<path d="{_shift_path_y("M 480 364 Q 592 350 704 364", y_off)}" fill="none" stroke="#B8CADB" stroke-width="1.4" stroke-linecap="round"/>')

    # 1. Above-ground curved boughs
    for bd, bw, bcol in boughs:
        parts.append(f'<path d="{_shift_path_y(bd, y_off)}" fill="none" stroke="{bcol}" stroke-width="{bw}" stroke-linecap="round"/>')

    # 1B. Continuous 4-strand Digital Circuit Roots (when roots provided)
    if has_roots:
        root_paths = [
            ("M 574 352 C 574 384, 524 396, 434 402 C 386 405, 356 408, 326 408", 3.8, navy),
            ("M 510 390 C 478 380, 448 372, 416 370", 1.8, "#4A7499"),
            ("M 442 401 C 414 414, 388 428, 356 438", 2.1, "#2F5B82"),
            ("M 392 424 C 382 438, 374 448, 362 455", 1.4, "#6B94B8"),
            ("M 584 352 C 584 380, 538 396, 476 414 C 456 420, 444 432, 434 446", 3.0, navy),
            ("M 472 415 C 466 432, 464 444, 460 456", 1.6, "#5C85A8"),
            ("M 526 396 C 506 404, 488 406, 470 402", 1.4, "#6B94B8"),
            ("M 594 352 C 594 378, 593 394, 592 410", 3.8, navy),
            ("M 592 374 C 574 388, 552 398, 528 404", 1.9, "#4A7499"),
            ("M 594 374 C 612 390, 632 398, 654 404", 2.0, "#2F5B82"),
            ("M 626 392 C 638 402, 652 406, 668 408", 1.3, "#6B94B8"),
            ("M 604 352 C 604 380, 656 390, 748 394 C 796 396, 828 398, 858 398", 3.8, navy),
            ("M 604 362 C 612 384, 656 398, 708 412 C 728 418, 740 430, 752 444", 2.8, navy),
            ("M 678 384 C 710 376, 742 368, 774 368", 1.8, "#4A7499"),
            ("M 756 394 C 782 406, 804 418, 828 426", 1.9, "#2F5B82"),
            ("M 796 414 C 808 428, 818 440, 830 448", 1.4, "#6B94B8"),
            ("M 712 414 C 718 430, 722 442, 728 454", 1.5, "#5C85A8"),
            ("M 728 424 C 752 428, 774 434, 794 442", 1.6, "#4A7499"),
        ]
        for rd, rw, rcol in root_paths:
            parts.append(f'<path d="{_shift_path_y(rd, y_off)}" fill="none" stroke="{rcol}" stroke-width="{rw}" stroke-linecap="round"/>')
        root_tips = [
            (416, 370, 6.0, sky2), (356, 438, 8.0, sky1), (362, 455, 4.0, sky2),
            (434, 446, 9.5, sky1), (460, 456, 5.0, sky2), (470, 402, 4.5, sky2),
            (528, 404, 5.5, sky2), (654, 404, 6.5, sky1), (668, 408, 4.0, sky2),
            (752, 444, 10.0, sky1), (728, 454, 5.0, sky2), (794, 442, 5.5, sky2),
            (774, 368, 6.0, sky2), (828, 426, 7.5, sky1), (830, 448, 4.0, sky2),
        ]
        for rx, ry, rr, rc in root_tips:
            parts.append(f'<circle cx="{rx}" cy="{_ty(ry):.1f}" r="{rr}" fill="{rc}"/>')

        # Root anchor coordinates and open label slots for 2, 3, or 4 roots
        if len(roots) == 2:
            root_slots = [
                (326.0, 408.0, "end", 306.0, 404.0, 128.0, 306.0, 411.0, 430.0),
                (858.0, 398.0, "start", 878.0, 394.0, 878.0, 1056.0, 401.0, 420.0),
            ]
        elif len(roots) == 3:
            root_slots = [
                (326.0, 408.0, "end", 306.0, 404.0, 128.0, 306.0, 411.0, 430.0),
                (592.0, 410.0, "middle", 592.0, 436.0, 512.0, 672.0, 442.0, 459.0),
                (858.0, 398.0, "start", 878.0, 394.0, 878.0, 1056.0, 401.0, 420.0),
            ]
        else:
            root_slots = [
                (326.0, 408.0, "end", 306.0, 404.0, 128.0, 306.0, 411.0, 430.0),
                (528.0, 404.0, "middle", 488.0, 436.0, 416.0, 560.0, 442.0, 459.0),
                (654.0, 404.0, "middle", 696.0, 436.0, 624.0, 768.0, 442.0, 459.0),
                (858.0, 398.0, "start", 878.0, 394.0, 878.0, 1056.0, 401.0, 420.0),
            ]
        for idx_r, r_item in enumerate(roots):
            if not isinstance(r_item, dict):
                r_item = {"title": str(r_item)}
            ax, ay, anc, tx_r, ty_t, rx0, rx1, ry_rule, ty_s = root_slots[idx_r]
            parts.append(f'<circle cx="{ax:.1f}" cy="{_ty(ay):.1f}" r="9.5" fill="#FFFFFF"/>')
            parts.append(f'<circle cx="{ax:.1f}" cy="{_ty(ay):.1f}" r="7.0" fill="{navy}"/>')
            parts.append(f'<circle cx="{ax:.1f}" cy="{_ty(ay):.1f}" r="2.8" fill="#FFFFFF"/>')
            rt = str(r_item.get("title") or "").strip()
            rs = str(r_item.get("subtitle") or r_item.get("detail") or "").strip()
            parts.append(f'<line x1="{rx0:.1f}" y1="{_ty(ry_rule):.1f}" x2="{rx1:.1f}" y2="{_ty(ry_rule):.1f}" stroke="{rule}" stroke-width="1.2"/>')
            parts.append(
                f'<text x="{tx_r:.1f}" y="{_ty(ty_t):.1f}" font-family="{font}" font-size="16" font-weight="700" '
                f'fill="{navy}" text-anchor="{anc}">{_xml_esc(rt)}</text>'
            )
            if rs:
                parts.append(
                    f'<text x="{tx_r:.1f}" y="{_ty(ty_s + 2.0):.1f}" font-family="{font}" font-size="15" font-weight="400" '
                    f'fill="{muted}" text-anchor="{anc}">{_xml_esc(rs)}</text>'
                )

    # 2. Satellite canopy twigs and multi-scale bubbles
    for fx, fy, tx_s, ty_s, sr, scol in satellites:
        parts.append(f'<line x1="{fx}" y1="{_ty(fy):.1f}" x2="{tx_s}" y2="{_ty(ty_s):.1f}" stroke="{navy}" stroke-width="2.2"/>')
    for fx, fy, tx_s, ty_s, sr, scol in satellites:
        parts.append(f'<circle cx="{tx_s}" cy="{_ty(ty_s):.1f}" r="{sr}" fill="{scol}"/>')
    for bx_c, by_c, br_c, bcol_c in tip_bubbles:
        parts.append(f'<circle cx="{bx_c}" cy="{_ty(by_c):.1f}" r="{br_c}" fill="{bcol_c}"/>')

    # 3 & 4. Primary circles + staggered borderless open callouts
    compact_rows = n >= 7
    for idx, (item, slot) in enumerate(zip(branches, slots)):
        if not isinstance(item, dict):
            raise TemplateInputError(f"digital_tree: branches[{idx}] must be an object")
        title = str(item.get("title") or item.get("label") or "").strip()
        if not title:
            raise TemplateInputError(f"digital_tree: branches[{idx}] requires title")
        desc = str(item.get("desc") or item.get("detail") or "").strip()
        proof = str(item.get("proof") or item.get("metric") or "").strip()
        badge = str(item.get("badge") or item.get("step") or f"{idx + 1:02d}").strip()
        icon_k = str(item.get("icon") or _DIGITAL_TREE_DEFAULT_ICONS[idx % len(_DIGITAL_TREE_DEFAULT_ICONS)]).strip()

        side, nx, ny, def_r, cy_top, tx_l, ty_l, edx = slot
        rad = _digital_tree_size_override(item.get("size"), def_r)
        raw_tone = str(item.get("tone") or "").strip().lower()
        if color_mode == "polychrome":
            node_fill = _DIGITAL_TREE_POLYCHROME[idx % len(_DIGITAL_TREE_POLYCHROME)]
        elif raw_tone in {"risk", "danger", "alert"}:
            node_fill = col["risk"]
        elif raw_tone in {"neutral", "muted"}:
            node_fill = dark
        else:
            node_fill = accent

        # Draw primary circle + white halo + proportional icon
        parts.append(f'<circle cx="{nx:.1f}" cy="{_ty(ny):.1f}" r="{rad + 3.2:.1f}" fill="#FFFFFF"/>')
        parts.append(f'<circle cx="{nx:.1f}" cy="{_ty(ny):.1f}" r="{rad:.1f}" fill="{node_fill}"/>')
        parts.append(_digital_tree_icon_svg(icon_k, nx, _ty(ny), rad))

        # Recompute rim target x slightly if size was explicitly overridden
        if abs(rad - def_r) > 0.5:
            dy_rim = ty_l - ny
            h_rad = rad + 3.2
            dx_rim = math.sqrt(max(4.0, h_rad * h_rad - dy_rim * dy_rim)) if abs(dy_rim) < h_rad else h_rad
            tx_l = (nx - dx_rim) if side == "L" else (nx + dx_rim)

        # Open borderless callout (expanded 320px width supports crisp 15.5-17.5px executive legibility)
        x0, x1 = (4.0, 324.0) if side == "L" else (860.0, 1180.0)
        rule_y = cy_top + (28.0 if compact_rows else 33.0)
        parts.append(f'<line x1="{x0:.1f}" y1="{_ty(rule_y):.1f}" x2="{x1:.1f}" y2="{_ty(rule_y):.1f}" stroke="{rule}" stroke-width="1.2"/>')
        eff_edx = max(8.0, edx - 12.0)
        if side == "L":
            parts.append(
                f'<polyline points="{x1:.1f},{_ty(rule_y):.1f} {x1 + eff_edx:.1f},{_ty(rule_y):.1f} '
                f'{x1 + eff_edx:.1f},{_ty(ty_l):.1f} {tx_l:.1f},{_ty(ty_l):.1f}" '
                f'fill="none" stroke="#94A3B8" stroke-width="1.2" stroke-dasharray="3 2"/>'
            )
            parts.append(f'<circle cx="{x1:.1f}" cy="{_ty(rule_y):.1f}" r="3.2" fill="{node_fill}"/>')
        else:
            parts.append(
                f'<polyline points="{x0:.1f},{_ty(rule_y):.1f} {x0 - eff_edx:.1f},{_ty(rule_y):.1f} '
                f'{x0 - eff_edx:.1f},{_ty(ty_l):.1f} {tx_l:.1f},{_ty(ty_l):.1f}" '
                f'fill="none" stroke="#94A3B8" stroke-width="1.2" stroke-dasharray="3 2"/>'
            )
            parts.append(f'<circle cx="{x0:.1f}" cy="{_ty(rule_y):.1f}" r="3.2" fill="{node_fill}"/>')

        br_badge = 12.5 if compact_rows else 13.5
        parts.append(f'<circle cx="{x0 + br_badge:.1f}" cy="{_ty(cy_top + 14.0):.1f}" r="{br_badge:.1f}" fill="{node_fill}"/>')
        parts.append(
            f'<text x="{x0 + br_badge:.1f}" y="{_ty(cy_top + 19.0):.1f}" font-family="{font}" font-size="13.5" font-weight="700" '
            f'fill="#FFFFFF" text-anchor="middle">{_xml_esc(badge)}</text>'
        )
        t_size = 15.5 if compact_rows else 17.5
        while t_size > 14.5 and text_width(title, t_size, bold=True) > (x1 - x0 - 36.0):
            t_size -= 0.5
        parts.append(
            f'<text x="{x0 + br_badge * 2 + 8.0:.1f}" y="{_ty(cy_top + 21.0):.1f}" font-family="{font}" font-size="{t_size:.1f}" font-weight="700" '
            f'fill="{ink}">{_xml_esc(title)}</text>'
        )
        col_w = x1 - x0
        b_size = 14.2 if compact_rows else 15.5
        if desc:
            d_lines = wrap(desc, b_size, col_w, 1 if (proof or compact_rows) else 2, f"digital_tree.branches[{idx}].desc")
            y_d = cy_top + (50.0 if compact_rows else 57.0)
            for dl in d_lines:
                parts.append(
                    f'<text x="{x0:.1f}" y="{_ty(y_d):.1f}" font-family="{font}" font-size="{b_size:.1f}" font-weight="400" '
                    f'fill="{ink}">{_xml_esc(dl)}</text>'
                )
                y_d += 22.0
        if proof:
            p_lines = wrap(proof, b_size, col_w, 1, f"digital_tree.branches[{idx}].proof", bold=True)
            y_p = cy_top + (71.0 if compact_rows else (82.0 if desc else 57.0))
            parts.append(
                f'<text x="{x0:.1f}" y="{_ty(y_p):.1f}" font-family="{font}" font-size="{b_size:.1f}" font-weight="700" '
                f'fill="{muted}">{_xml_esc(p_lines[0])}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts), W, H


def _wrap_gaze_gen(fn, default_prefix: str):
    def _gen(spec: dict, colors: dict | None = None, *, where: str = "") -> tuple[str, float, float]:
        w = int(spec.get("canvas_width") or 1180)
        prefix = str(spec.get("_prefix") or default_prefix)
        eff_spec = dict(spec)
        if "_max_height" in spec and "_slot_height" not in eff_spec:
            eff_spec["_slot_height"] = spec["_max_height"]
        try:
            return fn(eff_spec, colors=colors, width=w, prefix=prefix)
        except TemplateInputError:
            raise
        except Exception as exc:
            raise TemplateInputError(f"{where or default_prefix}: {exc}") from exc
    return _gen


GAZE_RENDERERS = {
    "kappa_flow_track": render_kappa_flow_track,
    "radial_focus_map": render_radial_focus_map,
    "convergent_funnel_arc": render_convergent_funnel_arc,
    "spatial_zone_canvas": render_spatial_zone_canvas,
    "digital_tree": render_digital_tree,
}

GAZE_TOPOLOGY_GENERATORS = {
    "kappa_flow_track": _wrap_gaze_gen(render_kappa_flow_track, "kf"),
    "radial_focus_map": _wrap_gaze_gen(render_radial_focus_map, "rf"),
    "convergent_funnel_arc": _wrap_gaze_gen(render_convergent_funnel_arc, "cf"),
    "spatial_zone_canvas": _wrap_gaze_gen(render_spatial_zone_canvas, "sz"),
    "digital_tree": _wrap_gaze_gen(render_digital_tree, "dt"),
}
