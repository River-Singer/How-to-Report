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
    skin_arch = (colors.get("_skin_geometry") or {}).get("style_archetype") if isinstance(colors, dict) else None
    variant = raw_var if raw_var in {"standard", "orbital_burst", "asymmetric_spotlight"} else (
        "orbital_burst" if skin_arch == "faceted_architectural" and not raw_var else "standard"
    )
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
        _add_multiline(svg, cx, hy + 6.0, m_lines, 15.0, "#CBE9FF", bold=True, anchor="middle", line_step=19.5, tag="hm")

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
}

GAZE_TOPOLOGY_GENERATORS = {
    "kappa_flow_track": _wrap_gaze_gen(render_kappa_flow_track, "kf"),
    "radial_focus_map": _wrap_gaze_gen(render_radial_focus_map, "rf"),
    "convergent_funnel_arc": _wrap_gaze_gen(render_convergent_funnel_arc, "cf"),
    "spatial_zone_canvas": _wrap_gaze_gen(render_spatial_zone_canvas, "sz"),
}
