"""Extended native-editable consulting & system topologies for HTR UI blocks.

Adds 8 classic consulting/analytical topologies (all strictly htr-svg-editable-0.2
native PowerPoint shapes, >=12px text floor, Theme Pack aware, horizontally centered):
  1. pyramid_tiers_svg       - 金字塔层级图 (3-5 tiers + right leader annotations)
  2. onion_layers_svg        - 同心圆 / 洋葱圈层图 (TAM/SAM/SOM, core-to-ecosystem)
  3. fishbone_cause_svg      - 鱼骨根因分析图 (Ishikawa 4-6 bones -> effect head)
  4. bridge_gap_svg          - 差距弥合桥图 (Current -> Chasm + Levers -> Target)
  5. org_chart_svg           - 治理组织架构图 (Top node + dashed advisors + groups)
  6. value_matrix_svg        - 战略方格矩阵 (2x2 SWOT/BCG or 3x3 GE/risk grid)
  7. mind_map_svg            - 双翼放射思维导图 (Centered hub + left/right branches)
  8. porter_value_chain_svg  - 波特价值链 (Support bars + primary chevrons + margin)
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _tint, joint_height, text_width, wrap
from report_ppt import TemplateInputError


def _esc(text):
    return _xml_escape(str(text))


def _fit(text, max_w, size, bold=False):
    s = str(text)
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


def _palette(colors):
    c = colors if isinstance(colors, dict) else {}
    ink = c.get("dark", "#333F48")
    accent = c.get("accent", "#0077C8")
    accent_light = c.get("accent_light") or accent
    risk = c.get("risk", "#CB333B")
    return {
        "ink": ink,
        "accent": accent,
        "accent_light": accent_light,
        "risk": risk,
        "muted": c.get("muted", "#5A6772"),
        "border": c.get("border") or c.get("line") or c.get("rule") or "#CBD3DA",
        "surface": c.get("surface", "#F4F6F8"),
        "white": c.get("white", "#FFFFFF"),
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "font": c.get("font") or FONT,
    }


def _svg_header(w, h, font):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}" font-family="{_esc(font)}">'
    )


def _icon_tag(name, cx, cy, size, color, *, badge_fill=None, badge_pad=5.0):
    if not name:
        return ""
    extra = f' badge-fill="{_esc(badge_fill)}" badge-pad="{badge_pad:.1f}"' if badge_fill else ""
    return f'<icon name="{_esc(name)}" cx="{cx:.1f}" cy="{cy:.1f}" size="{size:.1f}" color="{_esc(color)}"{extra}/>'


def _tone_color(tone, p):
    if tone in {"focus", "recommend", "accent"}:
        return p["accent"]
    if tone in {"risk", "warn"}:
        return p["risk"]
    return p["ink"]


def _tone_fill(tone, p):
    if tone in {"focus", "recommend", "accent"}:
        return p["accent_soft"]
    if tone in {"risk", "warn"}:
        return p["risk_soft"]
    return p["surface"]


def _diagram_width():
    """Use the wider of the diagram and final DrawingML advances."""
    from functools import lru_cache
    from presentation_ui_diagrams import _track_measure

    measure = _track_measure()

    @lru_cache(maxsize=512)
    def width(text, size, bold=False):
        return max(text_width(text, size, bold), measure(text, size, bold))

    return width


def _diagram_breaker(measure=None, *, reflow=False):
    """Balance lines as usual, but require every line to fit its actual boundary."""
    from functools import lru_cache

    width = measure or _diagram_width()

    @lru_cache(maxsize=512)
    def lines(text, size, room, limit, field, bold=False):
        text = str(text).strip()
        if not text:
            return []
        if room <= 0:
            raise TemplateInputError(f"{field}: insufficient label width")
        if "\n" not in text and width(text, size, bold) <= room:
            return [text]
        result = wrap(text, size, room, limit, field, bold=bold)
        if reflow and limit > 1:
            # The fast estimator in wrap() can underestimate long runs
            # of slashes or digits. Try one corrected wrap before rejecting.
            ratio = min((text_width(s, size, bold) / width(s, size, bold)
                         for s in result if width(s, size, bold) > room), default=1.)
            if ratio < 1:
                result = wrap(text, size, room * ratio, limit, field, bold=bold)
            if len(result) > 1:
                from presentation_ui_diagrams import _fork_quantity_lines
                result = _fork_quantity_lines(text, result, size, room, bold, width)
        # wrap() permits punctuation overhang. There is no overhang allowance
        # against a sloped edge or an adjacent icon.
        if any(width(line, size, bold) > room for line in result):
            raise TemplateInputError(f"{field}: label exceeds available width")
        return result

    return lines


def pyramid_tiers_svg(spec, tokens=None, where="pyramid_tiers"):
    """Layered pyramid with a measured cap and one aligned callout per tier."""
    from presentation_ui_diagrams import _ink

    p = _palette(tokens)
    tiers = spec.get("tiers")
    if not isinstance(tiers, list) or not 3 <= len(tiers) <= 6:
        raise TemplateInputError(f"{where}: requires 3..6 tiers")
    for i, t in enumerate(tiers):
        if not isinstance(t, dict) or not str(t.get("label") or "").strip():
            raise TemplateInputError(f"{where}.tiers[{i}]: requires label")
    inverted = str(spec.get("direction", "up")).lower() == "down"
    order_mode = str(spec.get("order") or "top_down").strip().lower()
    if order_mode == "bottom_up":
        tiers = list(reversed(tiers))
    W = int(spec.get("canvas_width") or 1180)
    n = len(tiers)
    lines = _diagram_breaker()
    heading = lines(spec.get("inner_heading", ""), 16, W - 40, 2, f"{where}.inner_heading", True)
    top_y = 14 + 24 * len(heading)
    gap_y = 8
    leader_w = min(54.0, max(18.0, W * .05))
    # Only compress the spare vertical padding. The text bands, callout
    # borders and inter-tier gutters stay distinct even in a shallow slot.
    preferred_h = 68 if n <= 4 else 58
    if spec.get("_max_height") is not None:
        room = float(spec["_max_height"]) - top_y - 18 - gap_y * (n - 1)
        preferred_h = min(preferred_h, math.floor(room / n))
    usable = W - 40 - leader_w
    preferred = min(490.0, W * .44)
    best = None
    reason = f"{where}: insufficient width for pyramid and callouts"
    # A line is contained if its full advance fits the narrower base, in
    # either direction. Vary the taper and column split before wrapping.
    max_h_limit = float(spec["_max_height"]) if spec.get("_max_height") is not None else None
    rhythm_modes = ((21.5, 18.5, 5.0, 18, 14), (19.5, 17.5, 2.0, 12, 12)) if max_h_limit is not None else ((21.5, 18.5, 5.0, 18, 14),)
    chosen_rhythm = rhythm_modes[0]
    for main_step, sub_step, sub_gap, card_pad, lbl_pad in rhythm_modes:
        cand_best = None
        for pyr_w in sorted({preferred, *(usable * frac for frac in (.38, .50, .56, .62))}):
            card_w = min(520.0, usable - pyr_w)
            if pyr_w <= 0 or card_w <= 28:
                continue
            for cap in (.24, .36, .48, .60):
                widths = [pyr_w * (cap + (1 - cap) * k / n) for k in range(n + 1)]
                if inverted:
                    widths.reverse()
                plan = []
                tier_h = preferred_h
                count = 0
                try:
                    for i, t in enumerate(tiers):
                        field = f"{where}.tiers[{i}]"
                        inside = min(widths[i:i + 2]) - 14
                        label = lines(str(t["label"]), 15, inside, 2, f"{field}.label", True)
                        metric = str(t.get("metric", "")).strip()
                        detail = str(t.get("detail", "")).strip()
                        if metric and detail:
                            main = lines(metric, 15, card_w - 28, 2, f"{field}.metric", True)
                            sub = lines(detail, 13, card_w - 28, 3, f"{field}.detail")
                        else:
                            main = lines(detail or metric or str(t["label"]), 14, card_w - 28, 3,
                                         f"{field}.{'metric' if metric else 'detail'}", True)
                            sub = []
                        main_h = main_step * len(main)
                        sub_h = (sub_gap + sub_step * len(sub)) if sub else 0.0
                        tier_h = max(tier_h, 20 * len(label) + lbl_pad, math.ceil(main_h + sub_h + card_pad))
                        count += len(label) + len(main) + len(sub)
                        plan.append((label, main, sub))
                except TemplateInputError as exc:
                    reason = str(exc)
                    continue
                rank = (tier_h, count, cap, abs(pyr_w - preferred))
                if cand_best is None or rank < cand_best[0]:
                    cand_best = (rank, pyr_w, card_w, widths, plan)
        if cand_best is not None:
            best = cand_best
            chosen_rhythm = (main_step, sub_step, sub_gap, card_pad, lbl_pad)
            cand_H = top_y + n * cand_best[0][0] + (n - 1) * gap_y + 18
            if max_h_limit is None or cand_H <= max_h_limit:
                break
    if best is None:
        raise TemplateInputError(reason)
    main_step, sub_step, sub_gap, _card_pad, _lbl_pad = chosen_rhythm
    (tier_h, *_), pyr_w, card_w, widths, plan = best
    H = top_y + n * tier_h + (n - 1) * gap_y + 18
    if max_h_limit is not None and H > max_h_limit:
        raise TemplateInputError(f"{where}: insufficient space for pyramid, need {H}px height")
    ox = (W - pyr_w - leader_w - card_w) / 2.0
    pyr_cx = ox + pyr_w / 2.0
    card_x = ox + pyr_w + leader_w
    shades = [p["ink"], "#45525D", "#5E6B76", "#788590", "#95A1AC", "#ABB5BE"]
    out = [_svg_header(W, H, p["font"])]
    for j, line in enumerate(heading):
        out.append(f'<text x="20" y="{24 + 24*j}" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(line)}</text>')

    for i, (t, (label, main, sub)) in enumerate(zip(tiers, plan)):
        y0 = top_y + i * (tier_h + gap_y)
        y1 = y0 + tier_h
        ym = (y0 + y1) / 2.0
        w_top, w_bot = widths[i:i + 2]
        x_tl, x_tr = pyr_cx - w_top / 2.0, pyr_cx + w_top / 2.0
        x_bl, x_br = pyr_cx - w_bot / 2.0, pyr_cx + w_bot / 2.0
        tone = t.get("tone")
        fill = _tone_color(tone, p) if tone in {"focus", "recommend", "risk", "warn"} else shades[i]
        pts = f"{x_tl:.1f},{y0:.1f} {x_tr:.1f},{y0:.1f} {x_br:.1f},{y1:.1f} {x_bl:.1f},{y1:.1f}"
        out.append(f'<polygon points="{pts}" fill="{fill}"/>')
        for j, line in enumerate(label):
            ly = ym + 5.5 + 20 * (j - (len(label) - 1) / 2)
            out.append(f'<text x="{pyr_cx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="{_ink(fill)}">{_esc(line)}</text>')
        edge_rx = (x_tr + x_br) / 2.0
        line_c = fill if tone in {"focus", "recommend", "risk"} else p["border"]
        out.append(f'<line x1="{edge_rx + 4:.1f}" y1="{ym:.1f}" x2="{card_x - 6:.1f}" y2="{ym:.1f}" stroke="{line_c}" stroke-width="1.6"/>')
        out.append(f'<circle cx="{card_x - 6:.1f}" cy="{ym:.1f}" r="3.5" fill="{line_c}"/>')
        card_fill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else p["surface"]
        out.append(f'<rect x="{card_x:.1f}" y="{y0 + 3:.1f}" width="{card_w:.1f}" height="{tier_h - 6:.1f}" rx="5" fill="{card_fill}" stroke="{line_c}" stroke-width="{"1.6" if tone else "1"}"/>')
        out.append(f'<rect x="{card_x:.1f}" y="{y0 + 3:.1f}" width="4" height="{tier_h - 6:.1f}" rx="2" fill="{fill}"/>')
        main_h = main_step * len(main)
        sub_h = (sub_gap + sub_step * len(sub)) if sub else 0.0
        block_h = main_h + sub_h
        ty = ym - block_h / 2.0 + 14.0
        for line in main:
            out.append(f'<text x="{card_x + 16:.1f}" y="{ty:.1f}" font-size="{15 if sub else 14}" font-weight="700" fill="{_tone_color(tone, p)}">{_esc(line)}</text>')
            ty += main_step
        if sub:
            ty += sub_gap
        for line in sub:
            out.append(f'<text x="{card_x + 16:.1f}" y="{ty:.1f}" font-size="13" fill="{p["muted"]}">{_esc(line)}</text>')
            ty += sub_step
    out.append("</svg>")
    return "\n".join(out), W, H


def _onion_geometry(layers, width, where):
    """Solve the circle chords and the text demand of the adjacent column together."""
    measure = _diagram_width()
    lines = _diagram_breaker(measure, reflow=True)
    n = len(layers)
    fields = []
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or not str(layer.get("label") or "").strip():
            raise TemplateInputError(f"{where}.layers[{i}]: requires label")
        label = str(layer["label"])
        metric = str(layer.get("metric", "")).strip() if layer.get("metric") is not None else ""
        if "\n" in label or "\n" in metric:
            raise TemplateInputError(f"{where}.layers[{i}]: ring labels and metrics require one line")
        fields.append((label, metric, str(layer.get("detail", "")).strip()))

    # All circles have the same bottom tangent. At the centre of a crescent
    # the offset from the outer centre is exactly the *next* radius. Reserve
    # the narrower chord at the text corners and the leader dot on the midline.
    def radii(outer):
        result = []
        for i in reversed(range(n)):
            label, metric, _ = fields[i]
            if not result:
                half = max(measure(label, 15, True), measure(metric, 14, True)) / 2
                required = max(math.hypot(half + 4, 24 if metric else 13), (half + 8) / .85)
            else:
                inner = result[-1]
                half = measure(label, 13, True) / 2
                required = max(inner + 15, math.hypot(half + 4, inner + 12),
                               math.hypot((half + 8) / .88, inner))
            result.append(max(required, outer * (1 - i * .64 / (n - 1))))
        return result[::-1]

    preferred = radii(162.0)
    minimum = radii(0.0)
    titles = [label + (f"  ·  {metric}" if metric else "") for label, metric, _ in fields]
    # Preserve the original geometry and baselines when the full text fits.
    original_w = min(560.0, width - 2 * preferred[0] - 108)
    if all(measure(title, 15, True) <= original_w - 28 and "\n" not in detail
           and measure(detail, 13) <= original_w - 28
           for title, (_, _, detail) in zip(titles, fields)):
        rows = [([title], [detail] if detail else []) for title, (_, _, detail) in zip(titles, fields)]
        return preferred, 56.0, original_w, 2 * preferred[0], rows

    leader = 32.0
    room = width - 52 - leader
    max_card = min(560.0, room - 2 * minimum[0])
    if max_card <= 28:
        raise TemplateInputError(f"{where}: insufficient width for circle labels and callouts")
    # Try the column widths at actual line-break demands. Convex combinations
    # of valid radius vectors preserve every chord and leader inequality.
    widths = {room - 2 * preferred[0], max_card,
              30 + max(measure(label, 15, True) for label in titles),
              30 + max(measure(text, 15, True) for row in fields for text in row[:2])}
    best = None
    reason = f"{where}: insufficient width for onion callouts"
    for card in sorted(widths):
        if not 28 < card <= max_card:
            continue
        scale = (min(1., max(0., ((room - card) / 2 - minimum[0]) / (preferred[0] - minimum[0])))
                 if preferred[0] > minimum[0] else 1.)
        rings = [lo + (hi - lo) * scale for lo, hi in zip(minimum, preferred)]
        rows = []
        try:
            for i, (label, metric, detail) in enumerate(fields):
                field = f"{where}.layers[{i}]"
                if measure(titles[i], 15, True) <= card - 28:
                    main = [titles[i]]
                else:
                    main = lines(label, 15, card - 28, 2, field + ".label", True)
                    main = main + lines(metric, 15, card - 28, 1, field + ".metric", True)
                sub = lines(detail, 13, card - 28, 3, field + ".detail")
                rows.append((main, sub))
        except TemplateInputError as exc:
            reason = str(exc)
            continue
        counts = [len(a) + len(b) for a, b in rows]
        height = max(324., 2 * rings[0], n * (12 + max(counts) * 21) + (n - 1) * 12)
        rank = (height, sum(counts), -rings[0])
        if best is None or rank < best[0]:
            best = rank, rings, card, rows
    if best is None:
        raise TemplateInputError(reason)
    rank, rings, card, rows = best
    return rings, leader, card, rank[0], rows


def onion_layers_svg(spec, tokens=None, where="onion_layers"):
    """Bottom-tangent circles (outer to inner) with original, measured labels."""
    p = _palette(tokens)
    layers = spec.get("layers")
    if not isinstance(layers, list) or not 2 <= len(layers) <= 5:
        raise TemplateInputError("onion_layers: requires 2..5 layers (outer to inner)")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    n = len(layers)
    top_y = 40 if heading else 14
    radii, leader_w, card_w, column_h, rows = _onion_geometry(layers, W, where)
    max_r = radii[0]
    H = math.ceil(top_y + column_h + 24)
    diag_w = max_r * 2 + 12.0
    block_w = diag_w + leader_w + card_w
    ox = max(16.0, (W - block_w) / 2.0)
    cx = ox + max_r + 6.0
    base_y = top_y + column_h / 2 + max_r + 4.0
    card_x = ox + diag_w + leader_w

    ring_fills = [
        _tint(p["accent"], 0.95),
        _tint(p["accent"], 0.87),
        _tint(p["accent"], 0.77),
        _tint(p["accent"], 0.66),
        p["accent"],
    ]
    ring_strokes = [
        _tint(p["accent"], 0.58),
        _tint(p["accent"], 0.44),
        _tint(p["accent"], 0.28),
        _tint(p["accent"], 0.16),
        p["accent"],
    ]
    out = [_svg_header(W, H, p["font"])]
    if heading:
        _diagram_breaker()(heading, 16, W - ox - 8, 1, f"{where}.inner_heading", True)
        out.append(f'<text x="{ox:.1f}" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    card_h = (column_h - (n - 1) * 12.0) / n
    previous_bend = -math.inf

    for i, layer in enumerate(layers):
        r = radii[i]
        cy = base_y - r
        is_core = (i == n - 1)
        tone = layer.get("tone") or ("focus" if is_core else None)
        if is_core:
            fill = _tone_color(tone, p)
            stroke = fill
            txt_c = "#FFFFFF"
        else:
            fill = _tone_fill(tone, p) if tone in {"focus", "risk"} else ring_fills[min(i, len(ring_fills) - 2)]
            stroke = _tone_color(tone, p) if tone in {"focus", "risk"} else ring_strokes[min(i, len(ring_strokes) - 2)]
            txt_c = _tone_color(tone, p) if tone in {"focus", "risk"} else p["ink"]

        if is_core:
            hr = r + 5.0
            out.append(
                f'<path d="M {cx - hr:.1f} {cy:.1f} A {hr:.1f} {hr:.1f} 0 1 0 {cx + hr:.1f} {cy:.1f} '
                f'A {hr:.1f} {hr:.1f} 0 1 0 {cx - hr:.1f} {cy:.1f}" '
                f'fill="none" stroke="{stroke}" stroke-width="1.4" stroke-dasharray="4,3" stroke-opacity="0.45"/>'
            )
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{"2.2" if is_core or tone else "1.3"}"/>')

        # Label in upper crescent (or center for core)
        if is_core:
            has_metric = layer.get("metric") not in (None, "")
            ly = cy - 4.0 if has_metric else cy + 5.0
            out.append(f'<text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="{txt_c}">{_esc(layer["label"])}</text>')
            if has_metric:
                out.append(f'<text x="{cx:.1f}" y="{cy + 18:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#D9E2EC">{_esc(layer["metric"])}</text>')
        else:
            band_top = cy - r
            band_bot = base_y - 2 * radii[i + 1]
            ly = (band_top + band_bot) / 2.0 + 5.0
            out.append(f'<text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{txt_c}">{_esc(layer["label"])}</text>')

        # Smooth monotonic cubic S-curve leader from ring band to right open-rail card
        cy_card = top_y + 4.0 + i * (card_h + 12.0)
        card_mid = cy_card + card_h / 2.0
        # Anchor point on right edge of ring i
        if is_core:
            ax, ay = cx + r * 0.88, cy
        else:
            band_mid_y = (band_top + band_bot) / 2.0
            dy_c = band_mid_y - cy
            dx_c = math.sqrt(max(16.0, r * r - dy_c * dy_c)) * 0.90
            ax, ay = cx + dx_c, band_mid_y
        if min(ay, card_mid) < previous_bend + 3:
            raise TemplateInputError(f"{where}.layers[{i}]: insufficient vertical space between leaders")
        previous_bend = max(ay, card_mid)
        lc = stroke
        tx_end = card_x - 5.0
        dx_s = max(16.0, tx_end - ax)
        c1x = ax + dx_s * 0.52
        c2x = tx_end - dx_s * 0.48
        d_curve = f"M {ax:.1f} {ay:.1f} C {c1x:.1f} {ay:.1f} {c2x:.1f} {card_mid:.1f} {tx_end:.1f} {card_mid:.1f}"
        out.append(f'<path d="{d_curve}" fill="none" stroke="{lc}" stroke-width="{"2.2" if is_core else "1.5"}" stroke-linecap="round"/>')
        out.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="{"4.0" if is_core else "3.2"}" fill="{lc}"/>')
        out.append(f'<polygon points="{tx_end:.1f},{card_mid - 3.0:.1f} {tx_end + 3.0:.1f},{card_mid:.1f} {tx_end:.1f},{card_mid + 3.0:.1f} {tx_end - 3.0:.1f},{card_mid:.1f}" fill="{lc}"/>')

        # Right open-rail card (crisp white outer rings, tinted focal core)
        c_fill = _tone_fill(tone, p) if (is_core or tone in {"focus", "risk"}) else p["white"]
        c_stroke = stroke if (is_core or tone in {"focus", "risk"}) else p["border"]
        out.append(f'<rect x="{card_x:.1f}" y="{cy_card:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="5" fill="{c_fill}" stroke="{c_stroke}" stroke-width="{"1.8" if is_core else "1.0"}"/>')
        out.append(f'<rect x="{card_x:.1f}" y="{cy_card:.1f}" width="3.5" height="{card_h:.1f}" rx="1.5" fill="{stroke}"/>')
        main, details = rows[i]
        if len(main) == 1 and len(details) == 1:
            ty = card_mid - 7.5
        elif len(main) == 1 and len(details) == 0:
            ty = card_mid + 5.0
        else:
            ty = card_mid + 5.0 - 10.5 * (len(main) + len(details) - 1)
        for line in main:
            out.append(f'<text x="{card_x + 16:.1f}" y="{ty:.1f}" font-size="15" font-weight="700" fill="{stroke if is_core or tone else p["ink"]}">{_esc(line)}</text>')
            ty += 22.0
        for line in details:
            out.append(f'<text x="{card_x + 16:.1f}" y="{ty:.1f}" font-size="13" fill="{p["muted"]}">{_esc(line)}</text>')
            ty += 21.0

    out.append("</svg>")
    return "\n".join(out), W, H


def fishbone_cause_svg(spec, tokens=None, where="fishbone_cause"):
    """Measure each rib in its own lane before connecting it to the spine."""
    from presentation_ui_diagrams import _track_measure

    p = _palette(tokens)
    effect, bones = spec.get("effect"), spec.get("bones")
    if not effect or not isinstance(bones, list) or not 3 <= len(bones) <= 8:
        raise TemplateInputError(f"{where}: requires effect and 3..8 bones")
    eff = effect if isinstance(effect, dict) else {"label": effect}
    if not str(eff.get("label") or "").strip():
        raise TemplateInputError(f"{where}: effect requires label")
    measure = _track_measure()
    wrap_label = _diagram_breaker()

    def width(text, size):
        return max(measure(text, size, True), text_width(text, size, True))

    def split(value, size, room, limit, field, bold):
        # The balanced splitter and the final DrawingML estimator use
        # different headroom. Retry at the measured breakpoints if needed.
        try:
            return wrap_label(value, size, room, limit, field, bold)
        except TemplateInputError:
            from text_measure import wrap_text
            result = []
            for paragraph in value.splitlines():
                lines, _, overflow = wrap_text(paragraph, size=size, max_width=room,
                                                family=FONT, weight="700" if bold else "400")
                if overflow or len(result) + len(lines) > limit:
                    raise TemplateInputError(f"{field}: cannot fit label in {room:g}px and {limit} lines")
                result.extend(lines)
            return result

    W = int(spec.get("canvas_width") or 1180)
    heading = str(spec.get("inner_heading") or "").strip()
    top = 38 if heading else 8
    max_h = int(spec.get("_max_height") or (top + 400))
    margin = 10
    if heading and width(heading, 16) > W - 2 * margin:
        raise TemplateInputError(f"{where}: heading cannot fit available width")

    # Reserve the result and arrow first. Do not force a 200px result box
    # beside a two-character label, or truncate a long result to fit.
    title = "核心问题 / 结果"
    label, metric = str(eff["label"]).strip(), str(eff.get("metric", "")).strip()
    head_w = math.ceil(max(width(title, 13), min(178, max(width(label, 16), width(metric, 13))))) + 22
    head_x = W - margin - head_w
    spine_end = head_x - 14
    track_w = spine_end - 14 - margin
    head_lines = [(title, 13)]
    for value, size, field in [(label, 16, "label"), (metric, 13, "metric")]:
        if value:
            head_lines.extend((s, size) for s in split(value, size, head_w - 22, 6, f"{where}.effect.{field}", True))
    head_h = 22 + len(head_lines) * 24
    row_min = head_h / 2 + 5
    lanes = []
    for i, bone in enumerate(bones):
        if not isinstance(bone, dict) or not str(bone.get("category") or "").strip():
            raise TemplateInputError(f"{where}: bones[{i}] requires category")
        causes = bone.get("causes", [])
        if not isinstance(causes, list) or any(not str(c).strip() for c in causes):
            raise TemplateInputError(f"{where}: bones[{i}].causes requires a list of phrases")
        # The same end-stop for multiple ribs used to merge their tips.
        # Keep the tilted line, its full label lane and the pill in one cell.
        pitch = track_w / len(bones[i % 2::2])
        if pitch < 62:
            raise TemplateInputError(f"{where}: insufficient width for {len(bones)} ribs and result")
        x = margin + (i // 2) * pitch
        sx = x + pitch - 6
        ox = sx - min(54, pitch / 4)
        field = f"{where}.bones[{i}]"
        tone = bone.get("tone")
        category = split(str(bone["category"]), 14, pitch - 26, 4, f"{field}.category", True)
        items = [split(str(v), 13, ox - x - 12, 8, f"{field}.causes[{j}]", bool(tone))
                 for j, v in enumerate(causes)]
        pill_h = 12 + 20 * len(category)
        text_h = 19 * sum(map(len, items))
        row_min = max(row_min, pill_h + max(52, text_h + (len(items) + 1) * 10))
        lanes.append((x, pitch, sx, ox, category, pill_h, items, text_h, tone))

    row_h = min((max_h - top - 8) // 2, max(185, math.ceil(row_min)))
    if row_h < row_min:
        raise TemplateInputError(f"{where}: cannot fit ribs and labels within {max_h}px height")
    H = top + row_h * 2 + 8
    spine = top + row_h
    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="{margin}" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')
    out.append(f'<line x1="{margin}" y1="{spine}" x2="{spine_end}" y2="{spine}" stroke="{p["ink"]}" stroke-width="3.2"/>')
    out.append(f'<polygon points="{spine_end+12},{spine} {spine_end-2},{spine-8} {spine_end-2},{spine+8}" fill="{p["ink"]}"/>')
    hy = spine - head_h / 2
    eff_c = _tone_color(eff.get("tone", "risk"), p)
    out.append(f'<rect x="{head_x}" y="{hy}" width="{head_w}" height="{head_h}" rx="8" fill="{eff_c}"/>')
    for j, (line, size) in enumerate(head_lines):
        out.append(f'<text x="{head_x + head_w/2}" y="{hy + 28 + 24*j}" text-anchor="middle" font-size="{size}" font-weight="700" fill="#FFFFFF">{_esc(line)}</text>')

    for i, (x, pitch, sx, ox, category, pill_h, items, text_h, tone) in enumerate(lanes):
        color = _tone_color(tone, p)
        upper = i % 2 == 0
        py = top if upper else H - 8 - pill_h
        tip = py + pill_h if upper else py
        out.append(f'<line x1="{ox:.1f}" y1="{tip}" x2="{sx:.1f}" y2="{spine}" stroke="{color}" stroke-width="{"2.6" if tone else "1.8"}"/>')
        out.append(f'<circle cx="{sx:.1f}" cy="{spine}" r="3.6" fill="{color}"/>')
        pill_w = min(pitch - 8, max(55, max(width(s, 14) for s in category) + 18))
        px = min(x + pitch - 4 - pill_w, max(x + 4, ox - pill_w / 2))
        out.append(f'<rect x="{px:.1f}" y="{py}" width="{pill_w:.1f}" height="{pill_h}" rx="4" fill="{color}"/>')
        for j, line in enumerate(category):
            out.append(f'<text x="{px + pill_w/2:.1f}" y="{py + 21 + j*20}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(line)}</text>')

        # Each twig carries its own measured lines. Keep labels left of the
        # entire diagonal, including the part above a multiline annotation.
        gap = (abs(spine - tip) - text_h) / (len(items) + 1)
        cursor = tip
        for item in items:
            ry = cursor + gap + 19 * len(item) if upper else cursor - gap
            cursor = ry if upper else ry - 19 * len(item)
            rx = ox + (sx - ox) * (ry - tip) / (spine - tip)
            out.append(f'<line x1="{x+4:.1f}" y1="{ry:.1f}" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{color if tone else p["border"]}" stroke-width="1.2"/>')
            out.append(f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="2.6" fill="{color}"/>')
            for j, line in enumerate(item):
                ty = ry - 6 - (len(item) - 1 - j) * 19
                out.append(f'<text x="{ox - 7:.1f}" y="{ty:.1f}" text-anchor="end" font-size="13" font-weight="{"700" if tone else "400"}" fill="{color}">{_esc(line)}</text>')
    out.append("</svg>")
    return "\n".join(out), W, H


def bridge_gap_svg(spec, tokens=None, where="bridge_gap"):
    """Gap Analysis Bridge: Left Current -> Center Chasm + Upper Lever Deck -> Right Target."""
    p = _palette(tokens)
    cur = spec.get("current")
    tgt = spec.get("target")
    levers = spec.get("levers")
    gap_info = spec.get("gap") or {}
    if not isinstance(cur, dict) or not isinstance(tgt, dict) or not isinstance(levers, list) or not 2 <= len(levers) <= 6:
        raise TemplateInputError("bridge_gap: requires current, target, and 2..6 levers")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14
    card_h = 310.0
    H = int(top_y + card_h + 18)

    side_w = 270.0
    center_gap = 24.0
    mid_w = W - 2 * side_w - 2 * center_gap
    lx = 0.0
    mx = side_w + center_gap
    rx = mx + mid_w + center_gap

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    def _side_card(x, info, is_target):
        hdr_c = p["accent"] if is_target else p["ink"]
        border_c = p["accent"] if is_target else p["border"]
        bg_c = "#FFFFFF" if is_target else p["surface"]
        out.append(f'<rect x="{x:.1f}" y="{top_y:.1f}" width="{side_w:.1f}" height="{card_h:.1f}" rx="6" fill="{bg_c}" stroke="{border_c}" stroke-width="{"1.8" if is_target else "1.2"}"/>')
        out.append(f'<rect x="{x:.1f}" y="{top_y:.1f}" width="{side_w:.1f}" height="40" rx="6" fill="{hdr_c}"/>')
        out.append(f'<rect x="{x:.1f}" y="{top_y + 30:.1f}" width="{side_w:.1f}" height="10" fill="{hdr_c}"/>')
        out.append(f'<text x="{x + 16:.1f}" y="{top_y + 26:.1f}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(info.get("title", "目标态" if is_target else "当前态")), side_w - 32, 15))}</text>')
        y_cur = top_y + 54.0
        if info.get("metric"):
            mb_fill = _tint(p["accent"], 0.91) if is_target else "#FFFFFF"
            out.append(f'<rect x="{x + 14:.1f}" y="{y_cur:.1f}" width="{side_w - 28:.1f}" height="68" rx="5" fill="{mb_fill}" stroke="{border_c}" stroke-width="1"/>')
            out.append(f'<text x="{x + 26:.1f}" y="{y_cur + 34:.1f}" font-size="24" font-weight="700" fill="{p["accent"] if is_target else p["ink"]}">{_esc(_fit(str(info["metric"]), side_w - 52, 24))}</text>')
            if info.get("metric_label"):
                out.append(f'<text x="{x + 26:.1f}" y="{y_cur + 56:.1f}" font-size="13" fill="{p["muted"]}">{_esc(_fit(str(info["metric_label"]), side_w - 52, 13))}</text>')
            y_cur += 82.0
        pts = [str(pt) for pt in (info.get("points") or [])[:3]]
        for pt in pts:
            out.append(f'<rect x="{x + 14:.1f}" y="{y_cur:.1f}" width="{side_w - 28:.1f}" height="44" rx="4" fill="{p["surface"] if is_target else "#FFFFFF"}" stroke="{p["border"]}" stroke-width="0.9"/>')
            out.append(f'<rect x="{x + 14:.1f}" y="{y_cur:.1f}" width="4" height="44" rx="2" fill="{p["accent"] if is_target else p["risk"]}"/>')
            out.append(f'<text x="{x + 28:.1f}" y="{y_cur + 27:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(pt, side_w - 48, 13))}</text>')
            y_cur += 52.0

    _side_card(lx, cur, False)
    _side_card(rx, tgt, True)

    # Upper bridge deck arrow spanning across gap
    deck_y = top_y + 10.0
    deck_h = 34.0
    pts_deck = f"{mx:.1f},{deck_y:.1f} {mx + mid_w - 18:.1f},{deck_y:.1f} {mx + mid_w:.1f},{deck_y + deck_h / 2:.1f} {mx + mid_w - 18:.1f},{deck_y + deck_h:.1f} {mx:.1f},{deck_y + deck_h:.1f}"
    out.append(f'<polygon points="{pts_deck}" fill="{p["accent"]}"/>')
    out.append(f'<text x="{mx + (mid_w - 16) / 2:.1f}" y="{deck_y + 22:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">破局桥梁举措（跨越核心断层）</text>')

    # Lever cards lined horizontally under the bridge deck
    lv_y = deck_y + deck_h + 14.0
    lv_h = 138.0
    lv_gap = 12.0
    lv_w = (mid_w - lv_gap * (len(levers) - 1)) / len(levers)
    for i, lv in enumerate(levers):
        if not isinstance(lv, dict) or not lv.get("title"):
            raise TemplateInputError(f"bridge_gap.levers[{i}]: requires title")
        vx = mx + i * (lv_w + lv_gap)
        tone = lv.get("tone")
        vc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        vfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else "#FFFFFF"
        out.append(f'<rect x="{vx:.1f}" y="{lv_y:.1f}" width="{lv_w:.1f}" height="{lv_h:.1f}" rx="5" fill="{vfill}" stroke="{vc}" stroke-width="{"1.8" if tone else "1.1"}"/>')
        out.append(f'<rect x="{vx:.1f}" y="{lv_y:.1f}" width="{lv_w:.1f}" height="4" rx="2" fill="{vc}"/>')
        out.append(f'<circle cx="{vx + 20:.1f}" cy="{lv_y + 26:.1f}" r="11" fill="{vc}"/>')
        out.append(f'<text x="{vx + 20:.1f}" y="{lv_y + 30.5:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{i + 1}</text>')
        out.append(f'<text x="{vx + 38:.1f}" y="{lv_y + 30.5:.1f}" font-size="14" font-weight="700" fill="{vc}">{_esc(_fit(str(lv["title"]), lv_w - 48, 14))}</text>')
        detail = str(lv.get("detail", "")).strip()
        if detail:
            out.append(f'<text x="{vx + 14:.1f}" y="{lv_y + 68:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(detail, lv_w - 26, 13))}</text>')
        owner = str(lv.get("owner", "")).strip()
        if owner:
            out.append(f'<rect x="{vx + 12:.1f}" y="{lv_y + lv_h - 32:.1f}" width="{lv_w - 24:.1f}" height="22" rx="3" fill="{p["surface"]}"/>')
            out.append(f'<text x="{vx + lv_w / 2:.1f}" y="{lv_y + lv_h - 17:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{p["muted"]}">{_esc(_fit(owner, lv_w - 32, 13))}</text>')

    # Bottom Gap / Chasm box highlighting the contradiction being bridged
    gap_y = lv_y + lv_h + 18.0
    gap_h = top_y + card_h - gap_y
    gap_lbl = str(gap_info.get("label", "核心差距 / 瓶颈鸿沟"))
    gap_det = str(gap_info.get("detail", ""))
    out.append(
        f'<rect x="{mx:.1f}" y="{gap_y:.1f}" width="{mid_w:.1f}" height="{gap_h:.1f}" rx="6" fill="{_tint(p["risk"], 0.93)}" stroke="{p["risk"]}" stroke-width="1.4" stroke-dasharray="6,4"/>'
    )
    out.append(f'<text x="{mx + mid_w / 2:.1f}" y="{gap_y + 32:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="{p["risk"]}">{_esc(_fit(gap_lbl, mid_w - 32, 15))}</text>')
    if gap_det:
        out.append(f'<text x="{mx + mid_w / 2:.1f}" y="{gap_y + 58:.1f}" text-anchor="middle" font-size="13" fill="{p["ink"]}">{_esc(_fit(gap_det, mid_w - 32, 13))}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


def _org_spacing(target, heading, advisors, sub, group_height, where):
    """Interpolate only the free vertical margins, never the contents of a group."""
    preferred = (44 if heading else 18, 70, 34, 24, 18)
    natural = group_height + sum(preferred)
    if target is None or target >= natural:
        return (*preferred[:4], int(natural))
    # The root baseline is at 28px, the optional role/owner baseline at
    # 52px. Keep descenders and five pixels of inset below the last line.
    baseline, size = (52, 13) if sub else (28, 16)
    root_min = max(baseline + math.ceil(.35 * size) + 5, 56 if advisors else 0)
    # Allow one title em on both sides of the horizontal bus. An inner
    # heading has its own baseline at y=24 and must clear the root box.
    minimum = (24 + 12 if heading else 10, root_min, 16, 16, 10)
    required = sum(minimum) + group_height
    if target < required:
        raise TemplateInputError(f"{where}.groups: insufficient space, need {required:g}px height")
    share = (target - required) / (natural - required)
    return (*(lo + (hi - lo) * share for lo, hi in zip(minimum[:4], preferred[:4])), target)


def org_chart_svg(spec, tokens=None, where="org_chart"):
    """Governance chart with a root, two optional advisors and 2–6 workstreams."""
    p = _palette(tokens)
    root = spec.get("root")
    groups = spec.get("groups")
    if not isinstance(root, dict) or not root.get("title") or not isinstance(groups, list) or not 2 <= len(groups) <= 6:
        raise TemplateInputError("org_chart: requires root and 2..6 groups")
    advisors = spec.get("advisors") or []
    if not isinstance(advisors, list) or len(advisors) > 2:
        raise TemplateInputError(f"{where}.advisors: at most one advisor per side")
    for i, grp in enumerate(groups):
        if not isinstance(grp, dict) or not grp.get("title"):
            raise TemplateInputError(f"{where}.groups[{i}]: requires title")
        if not isinstance(grp.get("items", []), list):
            raise TemplateInputError(f"{where}.groups[{i}].items: expected an array")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    fit = _diagram_breaker()

    def one_line(text, room, size, field, bold=False):
        fit(str(text), size, room, 1, f"{where}.{field}", bold)
        return _esc(text)

    root_w = 300.0
    root_x = (W - root_w) / 2.0
    if root_x < 0:
        raise TemplateInputError(f"{where}: insufficient width for root and advisors")
    sub = " · ".join(x for x in (str(root.get("role", "")).strip(), str(root.get("owner", "")).strip()) if x)
    max_items = max(len(g.get("items", [])) for g in groups)
    grp_h = 74.0 + max(1, max_items) * 34.0
    root_y, root_h, trunk, branch, H = _org_spacing(
        joint_height(spec, where), heading, advisors, sub, grp_h, where)
    bus_y = root_y + root_h + trunk
    grp_y = bus_y + branch

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{one_line(heading, W, 16, "inner_heading", True)}</text>')

    # Top Root Governance Node
    rc = _tone_color(root.get("tone"), p) if root.get("tone") in {"focus", "recommend", "risk"} else p["ink"]
    out.append(f'<rect x="{root_x:.1f}" y="{root_y:.1f}" width="{root_w:.1f}" height="{root_h:.1f}" rx="6" fill="{rc}"/>')
    out.append(f'<text x="{W / 2:.1f}" y="{root_y + 28:.1f}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{one_line(root["title"], root_w - 24, 16, "root.title", True)}</text>')
    if sub:
        out.append(f'<text x="{W / 2:.1f}" y="{root_y + 52:.1f}" text-anchor="middle" font-size="13" fill="#D8E2EA">{one_line(sub, root_w - 24, 13, "root.role/owner")}</text>')

    # Optional side Advisors connected via dashed lines (虚线协同/审计监督)
    # Preserve the anchor of each advisor, but contract the box symmetrically
    # if its decorative border would otherwise extend past the canvas.
    edge_to_center = 56 + 240 / 2
    adv_w, adv_h = min(240., 2 * (root_x - edge_to_center - 1)), 56.
    if advisors and adv_w <= 20:
        raise TemplateInputError(f"{where}.advisors: insufficient width for advisor labels")
    gap = edge_to_center - adv_w / 2
    adv_y = root_y + (root_h - adv_h) / 2.0
    occupied = set()
    for idx, adv in enumerate(advisors):
        if not isinstance(adv, dict) or not adv.get("title"):
            raise TemplateInputError(f"{where}.advisors[{idx}]: requires title")
        other = advisors[1 - idx] if len(advisors) == 2 else {}
        reserved = str(other.get("side") or "").lower() if isinstance(other, dict) else ""
        side = str(adv.get("side") or ("left" if "right" in occupied or reserved == "right" else "right")).lower()
        if side not in {"left", "right"} or side in occupied:
            raise TemplateInputError(f"{where}.advisors[{idx}].side: expected an unused side")
        occupied.add(side)
        if side == "left":
            ax = root_x - gap - adv_w
            lx1, lx2 = ax + adv_w, root_x
        else:
            ax = root_x + root_w + gap
            lx1, lx2 = root_x + root_w, ax
        ay_mid = adv_y + adv_h / 2.0
        out.append(f'<line x1="{lx1:.1f}" y1="{ay_mid:.1f}" x2="{lx2:.1f}" y2="{ay_mid:.1f}" stroke="{p["muted"]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
        out.append(f'<rect x="{ax:.1f}" y="{adv_y:.1f}" width="{adv_w:.1f}" height="{adv_h:.1f}" rx="5" fill="{p["surface"]}" stroke="{p["muted"]}" stroke-width="1.2" stroke-dasharray="5,3"/>')
        text = one_line(adv["title"], adv_w - 20, 14, f"advisors[{idx}].title", True)
        out.append(f'<text x="{ax + adv_w / 2:.1f}" y="{adv_y + 23:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{p["ink"]}">{text}</text>')
        if adv.get("role"):
            text = one_line(adv["role"], adv_w - 20, 13, f"advisors[{idx}].role")
            out.append(f'<text x="{ax + adv_w / 2:.1f}" y="{adv_y + 43:.1f}" text-anchor="middle" font-size="13" fill="{p["muted"]}">{text}</text>')

    # Trunk + horizontal bus down to reporting groups
    n = len(groups)
    gap_x = 20.0
    grp_w = (W - gap_x * (n - 1)) / n
    centers = [i * (grp_w + gap_x) + grp_w / 2.0 for i in range(n)]
    out.append(f'<line x1="{W / 2:.1f}" y1="{root_y + root_h:.1f}" x2="{W / 2:.1f}" y2="{bus_y:.1f}" stroke="{p["ink"]}" stroke-width="2"/>')
    out.append(f'<line x1="{centers[0]:.1f}" y1="{bus_y:.1f}" x2="{centers[-1]:.1f}" y2="{bus_y:.1f}" stroke="{p["ink"]}" stroke-width="2"/>')

    for i, grp in enumerate(groups):
        gx = i * (grp_w + gap_x)
        gcx = centers[i]
        tone = grp.get("tone")
        gc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        gfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else "#FFFFFF"
        out.append(f'<line x1="{gcx:.1f}" y1="{bus_y:.1f}" x2="{gcx:.1f}" y2="{grp_y:.1f}" stroke="{gc if tone else p["ink"]}" stroke-width="2"/>')
        out.append(f'<rect x="{gx:.1f}" y="{grp_y:.1f}" width="{grp_w:.1f}" height="{grp_h:.1f}" rx="6" fill="{gfill}" stroke="{gc if tone else p["border"]}" stroke-width="{"1.8" if tone else "1.1"}"/>')
        out.append(f'<rect x="{gx:.1f}" y="{grp_y:.1f}" width="{grp_w:.1f}" height="38" rx="6" fill="{gc}"/>')
        out.append(f'<rect x="{gx:.1f}" y="{grp_y + 28:.1f}" width="{grp_w:.1f}" height="10" fill="{gc}"/>')
        g_icon = grp.get("icon")
        if g_icon:
            out.append(_icon_tag(g_icon, gx + 20.0, grp_y + 19.0, 17.0, "#FFFFFF"))
        t_fs = 14 if n >= 5 else 15
        title = one_line(grp["title"], grp_w - (48 if g_icon else 20), t_fs, f"groups[{i}].title", True)
        out.append(f'<text x="{gcx + (10 if g_icon else 0):.1f}" y="{grp_y + 25:.1f}" text-anchor="middle" font-size="{t_fs}" font-weight="700" fill="#FFFFFF">{title}</text>')
        meta = " · ".join(x for x in (str(grp.get("owner", "")).strip(), str(grp.get("headcount", "")).strip()) if x)
        if meta:
            text = one_line(meta, grp_w - 20, 13, f"groups[{i}].owner/headcount", True)
            out.append(f'<text x="{gcx:.1f}" y="{grp_y + 58:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{gc if tone else p["muted"]}">{text}</text>')
        iy = grp_y + 72.0
        for j, item in enumerate(grp.get("items", [])):
            text = one_line(item, grp_w - 42, 13, f"groups[{i}].items[{j}]")
            out.append(f'<rect x="{gx + 12:.1f}" y="{iy:.1f}" width="{grp_w - 24:.1f}" height="28" rx="4" fill="{p["surface"] if not tone else "#FFFFFF"}" stroke="{p["border"]}" stroke-width="0.8"/>')
            out.append(f'<text x="{gx + 22:.1f}" y="{iy + 19:.1f}" font-size="13" fill="{p["ink"]}">{text}</text>')
            iy += 34.0

    out.append("</svg>")
    return "\n".join(out), W, H


def value_matrix_svg(spec, tokens=None, where="value_matrix"):
    """Elastic discrete M x N strategic grid matrix (2x2 SWOT/BCG, 3x3 GE, 4x4/5x5 risk & capability heatmaps)."""
    p = _palette(tokens)
    rows = spec.get("rows")
    cols = spec.get("cols")
    cells = spec.get("cells")
    if not isinstance(rows, list) or not 2 <= len(rows) <= 5 or not isinstance(cols, list) or not 2 <= len(cols) <= 5:
        raise TemplateInputError("value_matrix: rows and cols must each have 2..5 labels")
    if not isinstance(cells, list) or not cells:
        raise TemplateInputError("value_matrix: requires nonempty cells list")
    heading = str(spec.get("inner_heading", "")).strip()
    x_axis = str(spec.get("x_axis", "")).strip()
    y_axis = str(spec.get("y_axis", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 12
    x_hdr_h = 24.0 if x_axis else 0.0
    col_hdr_h = 34.0
    y_axis_w = 34.0 if y_axis else 0.0
    nr, nc = len(rows), len(cols)
    row_hdr_w = 98.0 if nc >= 4 else 112.0
    grid_x = y_axis_w + row_hdr_w + 10.0
    grid_y = top_y + x_hdr_h + col_hdr_h + 8.0
    grid_w = W - grid_x
    cell_gap = 8.0 if (nr >= 4 or nc >= 4) else 10.0
    cell_w = (grid_w - cell_gap * (nc - 1)) / nc
    cell_h = 148.0 if nr == 2 else (104.0 if nr == 3 else (82.0 if nr == 4 else 68.0))
    grid_h = nr * cell_h + (nr - 1) * cell_gap
    H = int(grid_y + grid_h + 16)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')
    if x_axis:
        out.append(f'<text x="{grid_x + grid_w / 2:.1f}" y="{top_y + 16:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{p["muted"]}">{_esc(x_axis)}</text>')
    if y_axis:
        # Render stacked vertical characters cleanly (no CSS transform needed in PPTX!)
        yc = grid_y + grid_h / 2.0
        chars = list(y_axis[:8])
        ch_step = 18.0
        sy0 = yc - (len(chars) - 1) * ch_step / 2.0
        for ci, ch in enumerate(chars):
            out.append(f'<text x="16" y="{sy0 + ci * ch_step + 5:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{p["muted"]}">{_esc(ch)}</text>')

    # Column headers
    for c_idx, clbl in enumerate(cols):
        cx = grid_x + c_idx * (cell_w + cell_gap)
        cy = top_y + x_hdr_h
        out.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_w:.1f}" height="{col_hdr_h:.1f}" rx="4" fill="{p["ink"]}"/>')
        out.append(f'<text x="{cx + cell_w / 2:.1f}" y="{cy + 22:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(clbl), cell_w - 16, 14))}</text>')

    # Row headers
    for r_idx, rlbl in enumerate(rows):
        ry = grid_y + r_idx * (cell_h + cell_gap)
        out.append(f'<rect x="{y_axis_w:.1f}" y="{ry:.1f}" width="{row_hdr_w:.1f}" height="{cell_h:.1f}" rx="4" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>')
        out.append(f'<text x="{y_axis_w + row_hdr_w / 2:.1f}" y="{ry + cell_h / 2 + 5:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{p["ink"]}">{_esc(_fit(str(rlbl), row_hdr_w - 12, 14))}</text>')

    cell_map = {}
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        r_i, c_i = cell.get("row"), cell.get("col")
        if type(r_i) is not int or type(c_i) is not int or not (0 <= r_i < nr and 0 <= c_i < nc):
            raise TemplateInputError(f"value_matrix: cell coordinates ({r_i}, {c_i}) out of {nr}x{nc} bounds")
        cell_map[(r_i, c_i)] = cell

    for r_i in range(nr):
        for c_i in range(nc):
            cx = grid_x + c_i * (cell_w + cell_gap)
            cy = grid_y + r_i * (cell_h + cell_gap)
            cell = cell_map.get((r_i, c_i), {})
            tone = cell.get("tone")
            is_hi = tone in {"focus", "recommend", "risk", "warn"}
            c_col = _tone_color(tone, p) if is_hi else p["ink"]
            c_fill = _tone_fill(tone, p) if is_hi else ("#FAFBFD" if cell else p["surface"])
            c_stroke = c_col if is_hi else p["border"]
            out.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" rx="5" fill="{c_fill}" stroke="{c_stroke}" stroke-width="{"1.8" if is_hi else "1"}"/>')
            if is_hi:
                out.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_w:.1f}" height="4" rx="2" fill="{c_col}"/>')
            title = str(cell.get("title", "")).strip()
            c_icon = cell.get("icon")
            if c_icon:
                out.append(_icon_tag(c_icon, cx + cell_w - 18.0, cy + 20.0, 15.0, c_col if is_hi else p["muted"]))
            if title:
                t_fs = 13 if (nr >= 4 or nc >= 4) else 14
                out.append(f'<text x="{cx + 12:.1f}" y="{cy + 24:.1f}" font-size="{t_fs}" font-weight="700" fill="{c_col if is_hi else p["ink"]}">{_esc(_fit(title, cell_w - (38 if c_icon else 24), t_fs))}</text>')
            max_cell_items = 3 if nr == 2 else (2 if nr == 3 else 1)
            items = [str(it) for it in (cell.get("items") or [])[:max_cell_items]]
            iy = cy + (44.0 if title else 26.0)
            for it in items:
                out.append(f'<circle cx="{cx + 16:.1f}" cy="{iy - 4:.1f}" r="2.5" fill="{c_col if is_hi else p["muted"]}"/>')
                out.append(f'<text x="{cx + 25:.1f}" y="{iy:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(it, cell_w - 34, 13))}</text>')
                iy += 22.0 if nr <= 3 else 18.0

    out.append("</svg>")
    return "\n".join(out), W, H


def mind_map_svg(spec, tokens=None, where="mind_map"):
    """Elastic Mind Map: 3-8 branches in 'balanced' (dual-wing) or 'right' (left-to-right tree) variant + icons."""
    p = _palette(tokens)
    center = spec.get("center")
    branches = spec.get("branches")
    if not center or not isinstance(branches, list) or not 3 <= len(branches) <= 8:
        raise TemplateInputError("mind_map: requires center and 3..8 branches")
    variant = str(spec.get("variant") or "balanced").strip().lower()
    if variant not in {"balanced", "right"}:
        raise TemplateInputError("mind_map: variant must be 'balanced' or 'right'")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14

    target = joint_height(spec, where)
    left_b, right_b = [], []
    for i, b in enumerate(branches):
        if not isinstance(b, dict) or not b.get("label"):
            raise TemplateInputError(f"mind_map.branches[{i}]: requires label")
        if not isinstance(b.get("items", []), list):
            raise TemplateInputError(f"{where}.branches[{i}].items: expected an array")
        if variant == "right":
            right_b.append(b)
        else:
            side = str(b.get("side", "")).lower()
            if side == "left":
                left_b.append(b)
            elif side == "right":
                right_b.append(b)
            elif len(left_b) <= len(right_b):
                left_b.append(b)
            else:
                right_b.append(b)

    rows_max = max(len(left_b), len(right_b), 2)
    hub_w, hub_h = (200.0, 96.0) if variant == "right" else (180.0, 92.0)
    hub_x = 12.0 if variant == "right" else (W - hub_w) / 2.0
    wing_gap = 38.0
    br_w = 178.0 if variant == "right" else 148.0
    leaf_gap = 22.0
    if variant == "right":
        leaf_w = W - (hub_x + hub_w + wing_gap + br_w + leaf_gap) - 16.0
    else:
        leaf_w = hub_x - wing_gap - br_w - leaf_gap - 10.0
    if leaf_w < 18 and any(b.get("items") for b in branches):
        raise TemplateInputError(f"{where}.branches: insufficient width for leaf nodes")
    if min(hub_x if left_b else W, W - hub_x - hub_w if right_b else W) < wing_gap + br_w:
        raise TemplateInputError(f"{where}.branches: insufficient width for branch nodes")

    # Pre-wrap every branch leaf WITHOUT silent ellipsis truncation:
    # allow 1-2 clean lines per leaf; overflow raises TemplateInputError so measure/build catches it immediately.
    leaf_font = 13.5
    leaf_lh_1 = 24.0 if rows_max > 4 else 26.0
    leaf_lh_2 = 40.0
    leaf_line_step = 16.0
    leaf_inner_w = leaf_w - 18.0
    fit = _diagram_breaker(reflow=True)

    def _prepare_wing(w_branches, side_name):
        prepared = []
        for idx, b in enumerate(w_branches):
            b_icon = b.get("icon")
            b_lbl = str(b["label"])
            b_size = 14.0
            # The label centre is offset 8px. The icon ends 26px from
            # the left edge, leaving 4px between its edge and the title.
            key = f"{where}.{side_name}[{idx}].label"
            b_lines = fit(b_lbl, b_size, br_w - (44 if b_icon else 16), 2, key, True)
            if not b_lines:
                raise TemplateInputError(f"{key}: requires nonempty text")
            raw_items = [str(it) for it in b.get("items", [])]
            wrapped_items = []
            for li, item in enumerate(raw_items):
                key = f"{where}.{side_name}[{idx}].items[{li}]"
                if not item.strip():
                    raise TemplateInputError(f"{key}: requires nonempty text")
                lines = fit(item, leaf_font, leaf_inner_w, 2, key)
                wrapped_items.append(lines)
            prepared.append((b, b_lines, b_size, wrapped_items))
        return prepared

    prep_left = _prepare_wing(left_b, "left")
    prep_right = _prepare_wing(right_b, "right")

    # Compute minimum branch slot height so wrapped 2-line leaves never collide across adjacent branches.
    min_req_slot = 0.0
    for prep in (prep_left, prep_right):
        for _, _, _, w_items in prep:
            if not w_items:
                continue
            lgap_est = 5.0
            req = sum(leaf_lh_2 if len(lns) >= 2 else leaf_lh_1 for lns in w_items) + max(0, len(w_items) - 1) * lgap_est + 12.0
            min_req_slot = max(min_req_slot, req)

    slot_h = 112.0 if rows_max <= 3 else (88.0 if rows_max == 4 else (68.0 if rows_max == 5 else (62.0 if rows_max == 6 else 54.0)))
    slot_h = max(slot_h, min_req_slot)
    slot_gap = 14.0 if rows_max <= 4 else 8.0
    max_h = target if target is not None else spec.get("_max_height")
    if isinstance(max_h, (int, float)) and max_h > 0:
        avail_h = float(max_h) - top_y - 18.0
        if rows_max * slot_h + (rows_max - 1) * slot_gap > avail_h:
            slot_gap = min(slot_gap, 10.0)
            min_slot = max(84.0 if rows_max <= 3 else 54.0, min_req_slot)
            slot_h = max(min_slot, round((avail_h - (rows_max - 1) * slot_gap) / rows_max, 1))
    total_h = rows_max * slot_h + (rows_max - 1) * slot_gap
    H = int(top_y + total_h + 18)
    if target is not None and H > target:
        raise TemplateInputError(f"{where}.branches: insufficient space for leaves, need {H}px height")
    mid_y = top_y + total_h / 2.0

    out = [_svg_header(W, H, p["font"])]
    if heading:
        fit(heading, 16, W - 6, 1, f"{where}.inner_heading", True)
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Center / root hub (no silent truncation)
    if isinstance(center, dict) and not str(center.get("title") or "").strip():
        raise TemplateInputError(f"{where}.center.title: requires nonempty text")
    c_title = str(center["title"] if isinstance(center, dict) else center)
    c_sub = str(center.get("subtitle", "") if isinstance(center, dict) else "")
    c_icon = center.get("icon") if isinstance(center, dict) else None
    c_t_lines = fit(c_title, 16.0, hub_w - 18.0, 2, f"{where}.center.title", True)
    c_s_lines = fit(c_sub, 13.5, hub_w - 18.0, 1, f"{where}.center.subtitle") if c_sub else []
    if c_icon and len(c_t_lines) > 1:
        # The second title line consumes the clearance below the icon.
        hub_h += 20
    if hub_h > total_h:
        raise TemplateInputError(f"{where}.center: insufficient space for center text")
    hub_y = mid_y - hub_h / 2.0
    out.append(f'<rect x="{hub_x:.1f}" y="{hub_y:.1f}" width="{hub_w:.1f}" height="{hub_h:.1f}" rx="12" fill="{p["ink"]}"/>')
    if c_icon:
        out.append(_icon_tag(c_icon, hub_x + hub_w / 2.0, hub_y + 20.0, 20.0, "#FFFFFF"))
    title_y = mid_y + (6 if c_icon else (-6 if c_s_lines else 6)) - (len(c_t_lines) - 1) * 9
    for idx_t, ln in enumerate(c_t_lines):
        out.append(f'<text x="{hub_x + hub_w / 2:.1f}" y="{title_y + idx_t * 19:.1f}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{_esc(ln)}</text>')
    if c_s_lines:
        sub_y = title_y + (len(c_t_lines) - 1) * 19 + 21
        out.append(f'<text x="{hub_x + hub_w / 2:.1f}" y="{sub_y:.1f}" text-anchor="middle" font-size="13.5" fill="#D5E0E8">{_esc(c_s_lines[0])}</text>')

    def _draw_wing(prepared_branches, is_left):
        if not prepared_branches:
            return
        cnt = len(prepared_branches)
        wing_h = cnt * slot_h + (cnt - 1) * slot_gap
        start_y = mid_y - wing_h / 2.0
        spine_x = (hub_x - wing_gap / 2.0) if is_left else (hub_x + hub_w + wing_gap / 2.0)
        hub_edge = hub_x if is_left else (hub_x + hub_w)
        out.append(f'<line x1="{hub_edge:.1f}" y1="{mid_y:.1f}" x2="{spine_x:.1f}" y2="{mid_y:.1f}" stroke="{p["ink"]}" stroke-width="2"/>')
        ys = [start_y + i * (slot_h + slot_gap) + slot_h / 2.0 for i in range(cnt)]
        if cnt > 1:
            out.append(f'<line x1="{spine_x:.1f}" y1="{ys[0]:.1f}" x2="{spine_x:.1f}" y2="{ys[-1]:.1f}" stroke="{p["border"]}" stroke-width="1.8"/>')

        for i, (b, b_lines, b_size, wrapped_items) in enumerate(prepared_branches):
            by_mid = ys[i]
            tone = b.get("tone")
            bc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
            bfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else p["surface"]
            bx = (hub_x - wing_gap - br_w) if is_left else (hub_x + hub_w + wing_gap)
            bh = (46.0 if len(b_lines) >= 2 else (42.0 if rows_max <= 4 else 36.0))
            by = by_mid - bh / 2.0
            b_edge_hub = (bx + br_w) if is_left else bx
            out.append(f'<line x1="{spine_x:.1f}" y1="{by_mid:.1f}" x2="{b_edge_hub:.1f}" y2="{by_mid:.1f}" stroke="{bc if tone else p["border"]}" stroke-width="{"2.2" if tone else "1.6"}"/>')
            out.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{br_w:.1f}" height="{bh:.1f}" rx="5" fill="{bc if tone else p["ink"]}"/>')
            b_icon = b.get("icon")
            if b_icon:
                out.append(_icon_tag(b_icon, bx + 18.0, by_mid, 16.0, "#FFFFFF"))
            tx_center = bx + (br_w + (16 if b_icon else 0)) / 2.0
            if len(b_lines) == 1:
                out.append(f'<text x="{tx_center:.1f}" y="{by_mid + 5:.1f}" text-anchor="middle" font-size="{b_size:g}" font-weight="700" fill="#FFFFFF">{_esc(b_lines[0])}</text>')
            else:
                out.append(f'<text x="{tx_center:.1f}" y="{by_mid - 3:.1f}" text-anchor="middle" font-size="{b_size:g}" font-weight="700" fill="#FFFFFF">{_esc(b_lines[0])}</text>')
                out.append(f'<text x="{tx_center:.1f}" y="{by_mid + 13:.1f}" text-anchor="middle" font-size="{b_size:g}" font-weight="700" fill="#FFFFFF">{_esc(b_lines[1])}</text>')

            if not wrapped_items:
                continue
            lgap = 4.0 if slot_h < 96.0 else 5.0
            leaf_heights = [leaf_lh_2 if len(lns) >= 2 else (24.0 if (rows_max > 4 or slot_h < 96.0) else 26.0) for lns in wrapped_items]
            ltot = sum(leaf_heights) + (len(wrapped_items) - 1) * lgap
            ly0 = by_mid - ltot / 2.0
            b_edge_out = bx if is_left else (bx + br_w)
            lx = (bx - leaf_gap - leaf_w) if is_left else (bx + br_w + leaf_gap)
            l_spine = (b_edge_out - leaf_gap / 2.0) if is_left else (b_edge_out + leaf_gap / 2.0)
            out.append(f'<line x1="{b_edge_out:.1f}" y1="{by_mid:.1f}" x2="{l_spine:.1f}" y2="{by_mid:.1f}" stroke="{bc if tone else p["border"]}" stroke-width="1.4"/>')
            cur_y = ly0
            leaf_mids = []
            for l_h in leaf_heights:
                leaf_mids.append(cur_y + l_h / 2.0)
                cur_y += l_h + lgap
            if len(wrapped_items) > 1:
                out.append(f'<line x1="{l_spine:.1f}" y1="{leaf_mids[0]:.1f}" x2="{l_spine:.1f}" y2="{leaf_mids[-1]:.1f}" stroke="{bc if tone else p["border"]}" stroke-width="1.4"/>')
            cur_y = ly0
            for lines, l_h, lm in zip(wrapped_items, leaf_heights, leaf_mids):
                l_edge = (lx + leaf_w) if is_left else lx
                out.append(f'<line x1="{l_spine:.1f}" y1="{lm:.1f}" x2="{l_edge:.1f}" y2="{lm:.1f}" stroke="{bc if tone else p["border"]}" stroke-width="1.2"/>')
                out.append(f'<rect x="{lx:.1f}" y="{cur_y:.1f}" width="{leaf_w:.1f}" height="{l_h:.1f}" rx="4" fill="{bfill}" stroke="{bc if tone else p["border"]}" stroke-width="{"1.4" if tone else "0.9"}"/>')
                if len(lines) == 1:
                    out.append(f'<text x="{lx + 9:.1f}" y="{lm + 4.5:.1f}" font-size="{leaf_font:g}" fill="{p["ink"]}">{_esc(lines[0])}</text>')
                else:
                    y_first = cur_y + (l_h - leaf_line_step) / 2.0 + 4.0
                    out.append(f'<text x="{lx + 9:.1f}" y="{y_first:.1f}" font-size="{leaf_font:g}" fill="{p["ink"]}">{_esc(lines[0])}</text>')
                    out.append(f'<text x="{lx + 9:.1f}" y="{y_first + leaf_line_step:.1f}" font-size="{leaf_font:g}" fill="{p["ink"]}">{_esc(lines[1])}</text>')
                cur_y += l_h + lgap

    _draw_wing(prep_left, True)
    _draw_wing(prep_right, False)
    out.append("</svg>")
    return "\n".join(out), W, H


def _porter_breaker(measure):
    """Keep inline separators away from the start of a native text shape."""
    wrap_lines = _diagram_breaker(measure, reflow=True)

    def lines(value, size, room, limit, field, bold=False):
        parts = list(wrap_lines(value, size, room, limit, field, bold))
        for i in range(1, len(parts)):
            if not parts[i].startswith(("·", "•")):
                continue
            # PowerPoint converts a leading middle dot into a list bullet.
            # Prefer hanging it off the previous row, keeping the separator
            # in the text. A short word can move with it if that row is full.
            prev, current = parts[i - 1:i + 1]
            prefix = prev + (" " if prev + " " + current[0] in value else "") + current[0]
            if current[1:].strip() and measure(prefix, size, bold) <= room:
                parts[i - 1:i + 1] = [prefix, current[1:].lstrip()]
                continue
            for n in (2, 1):
                tail = prev[-n:]
                if (len(prev) > n and all("\u4e00" <= ch <= "\u9fff" for ch in tail)
                        and measure(tail + " " + current, size, bold) <= room):
                    parts[i - 1:i + 1] = [prev[:-n].rstrip(), tail + " " + current]
                    break
            else:
                raise TemplateInputError(f"{field}: insufficient room to preserve the inline separator")
        return parts

    return lines


def porter_value_chain_svg(spec, tokens=None, where="porter_value_chain"):
    """Porter Value Chain: Horizontal support activities on top + interlocked primary chevrons below + right margin arrow."""
    p = _palette(tokens)
    supports = spec.get("support_activities")
    primaries = spec.get("primary_activities")
    margin = spec.get("outcome") or spec.get("value_arrow") or {"label": "价值 / 利润", "metric": ""}
    if not isinstance(supports, list) or not 1 <= len(supports) <= 5:
        raise TemplateInputError(f"{where}: requires 1..5 support_activities")
    if not isinstance(primaries, list) or not 3 <= len(primaries) <= 7:
        raise TemplateInputError(f"{where}: requires 3..7 primary_activities")
    if not isinstance(margin, dict):
        raise TemplateInputError(f"{where}.outcome: expected an object")
    for name, activities in (("support_activities", supports), ("primary_activities", primaries)):
        for i, activity in enumerate(activities):
            if not isinstance(activity, dict) or not str(activity.get("label") or "").strip():
                raise TemplateInputError(f"{where}.{name}[{i}]: requires label")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14

    measure = _diagram_width()
    lines = _porter_breaker(measure)
    if heading:
        lines(heading, 16, W - 6, 1, f"{where}.inner_heading", True)
    n = len(primaries)
    col_gap = 8.0
    # Retain the full arrow where the activity headers have enough space.
    # For smaller columns reserve its rectangular core using actual advances.
    fields = [("label", str(margin.get("label", "价值产出")), 16, True, -18),
              ("metric", str(margin["metric"]) if margin.get("metric") is not None else "", 20, True, 12),
              ("detail", str(margin["detail"]) if margin.get("detail") is not None else "", 13, False, 38)]
    need = max(measure(value, size, bold) for _, value, size, bold, _ in fields)
    reach = max(max(abs(dy - size), abs(dy + size * .35)) for _, _, size, _, dy in fields)
    # The sloping edge intrudes by at most this fraction of the arrow's
    # width over the single-line stack, even at minimum body height.
    intrusion = .28 * 2 * reach / (38 * len(supports) + 16 + 186)
    minimum = min(156., max(96., math.ceil((need + 10) / (1 - intrusion))))
    col_pref = max(max(measure(str(a["label"]), 14, True) + 36,
                       measure(str(a.get("metric", "")), 13, True) + 24) for a in primaries)
    margin_w = min(156., max(minimum, W - 14 - col_gap * (n - 1) - n * col_pref))
    arrow_tip = 44. if margin_w == 156 else .28 * margin_w
    body_w = W - margin_w - 14.0
    col_w = (body_w - col_gap * (n - 1)) / n
    if col_w < 2 * 14 + 18:
        raise TemplateInputError(f"{where}.primary_activities: canvas too narrow for {n} chevrons")

    # Only take extra space from the support heading if its words still fit.
    title_w = max(measure(str(s["label"]), 14, True) + 18 for s in supports)
    detail_w = max(measure(str(s.get("detail", "")), 13) + 32 for s in supports)
    sup_label_w = min(190., max(title_w, body_w - detail_w), body_w * .6)
    sup_gap = 6.0
    support_rows = []
    for i, s in enumerate(supports):
        field = f"{where}.support_activities[{i}]"
        label = lines(str(s["label"]), 14, sup_label_w - 18, 2, field + ".label", True)
        detail = lines(str(s.get("detail", "")), 13, body_w - sup_label_w - 32, 3, field + ".detail")
        support_rows.append((label, detail, max(38., max(len(label), len(detail)) * 20 + 10)))
    sup_total = sum(h for _, _, h in support_rows) + (len(supports) - 1) * sup_gap
    prim_y = top_y + sup_total + 16.0

    primary_rows = []
    tip = min(14., .14 * col_w)
    chev_h, bh = 44., 136.
    bullet_x, item_x = (10., 17.) if col_w < 30 + 5 * 13 else (14., 22.)
    for i, pr in enumerate(primaries):
        field = f"{where}.primary_activities[{i}]"
        left, right = (tip if i else 0.) + 4, col_w - tip - 4
        label = lines(str(pr["label"]), 14, right - left, 2, field + ".label", True)
        # Clamp the historical optical offset inside the common section
        # of both sloping sides, including the chevron's left-hand notch.
        half = max(measure(line, 14, True) for line in label) / 2
        text_x = (col_w - tip / 2) / 2 + (tip / 2 if i else 0)
        text_x = min(right - half, max(left + half, text_x))
        items = pr.get("items") or []
        if not isinstance(items, list):
            raise TemplateInputError(f"{field}.items: expected a list")
        rows = []
        for k, item in enumerate(items):
            parts = lines(str(item if item is not None else ""), 13, col_w - item_x - 8, 3, f"{field}.items[{k}]")
            if not parts:
                raise TemplateInputError(f"{field}.items[{k}]: expected nonempty text")
            # Rebalance a final single ideograph without splitting a number,
            # a unit, a Latin token or an explicit line break.
            if (len(parts) > 1 and len(parts[-1]) == 1 and len(parts[-2]) >= 3 and "\n" not in str(item)
                    and all("\u4e00" <= c <= "\u9fff" for c in parts[-2] + parts[-1])
                    and measure(parts[-2][-1] + parts[-1], 13) <= col_w - item_x - 8):
                parts = [*parts[:-2], parts[-2][:-1], parts[-2][-1] + parts[-1]]
            rows.append(parts)
        metric = lines(str(pr.get("metric", "")), 13, col_w - 24, 2, field + ".metric", True)
        primary_rows.append((label, text_x, rows, metric))
        chev_h = max(chev_h, 20 * len(label) + 12)
        last = 26 + sum(19 * (len(row) - 1) + 28 for row in rows) - 28 if rows else 0
        bh = max(bh, last + 16 + (30 + 19 * (len(metric) - 1) if metric else 0))
    prim_h = chev_h + 6 + bh
    total_h = (prim_y + prim_h) - top_y
    H = int(top_y + total_h + 18)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Support activity horizontal bars (top)
    sy = top_y
    for s, (label, detail, sup_h) in zip(supports, support_rows):
        tone = s.get("tone")
        sc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        sfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else p["surface"]
        out.append(f'<rect x="0" y="{sy:.1f}" width="{body_w:.1f}" height="{sup_h:.1f}" rx="4" fill="{sfill}" stroke="{sc if tone else p["border"]}" stroke-width="{"1.6" if tone else "1"}"/>')
        out.append(f'<rect x="0" y="{sy:.1f}" width="{sup_label_w:.1f}" height="{sup_h:.1f}" rx="4" fill="{sc}"/>')
        for j, line in enumerate(label):
            ty = sy + sup_h / 2 + 5 + (2 * j + 1 - len(label)) * 10
            out.append(f'<text x="{sup_label_w / 2:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(line)}</text>')
        for j, line in enumerate(detail):
            ty = sy + sup_h / 2 + 5 + (2 * j + 1 - len(detail)) * 10
            out.append(f'<text x="{sup_label_w + 18:.1f}" y="{ty:.1f}" font-size="13" fill="{p["ink"]}">{_esc(line)}</text>')
        sy += sup_h + sup_gap

    # Primary activity interlocked chevron columns (bottom)
    for i, (pr, (label, text_x, rows, metric)) in enumerate(zip(primaries, primary_rows)):
        px = i * (col_w + col_gap)
        tone = pr.get("tone")
        pc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        pfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else "#FFFFFF"

        # Interlocked chevron header
        if i == 0:
            pts = f"{px:.1f},{prim_y:.1f} {px + col_w - tip:.1f},{prim_y:.1f} {px + col_w:.1f},{prim_y + chev_h / 2:.1f} {px + col_w - tip:.1f},{prim_y + chev_h:.1f} {px:.1f},{prim_y + chev_h:.1f}"
        else:
            pts = f"{px:.1f},{prim_y:.1f} {px + col_w - tip:.1f},{prim_y:.1f} {px + col_w:.1f},{prim_y + chev_h / 2:.1f} {px + col_w - tip:.1f},{prim_y + chev_h:.1f} {px:.1f},{prim_y + chev_h:.1f} {px + tip:.1f},{prim_y + chev_h / 2:.1f}"
        out.append(f'<polygon points="{pts}" fill="{pc}"/>')
        for j, line in enumerate(label):
            ty = prim_y + chev_h / 2 + 5 + (2 * j + 1 - len(label)) * 10
            out.append(f'<text x="{px + text_x:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(line)}</text>')

        # Column body
        by = prim_y + chev_h + 6.0
        out.append(f'<rect x="{px:.1f}" y="{by:.1f}" width="{col_w:.1f}" height="{bh:.1f}" rx="4" fill="{pfill}" stroke="{pc if tone else p["border"]}" stroke-width="{"1.6" if tone else "1"}"/>')
        iy = by + 26.0
        for item in rows:
            out.append(f'<circle cx="{px + bullet_x:.1f}" cy="{iy - 4:.1f}" r="2.5" fill="{pc}"/>')
            for part in item:
                out.append(f'<text x="{px + item_x:.1f}" y="{iy:.1f}" font-size="13" fill="{p["ink"]}">{_esc(part)}</text>')
                iy += 19
            iy += 9
        if metric:
            mh = 22 + 19 * (len(metric) - 1)
            my = by + bh - 8 - mh
            out.append(f'<rect x="{px + 8:.1f}" y="{my:.1f}" width="{col_w - 16:.1f}" height="{mh}" rx="3" fill="{pc if tone else p["surface"]}"/>')
            for j, line in enumerate(metric):
                out.append(f'<text x="{px + col_w / 2:.1f}" y="{my + 15 + j * 19:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{"#FFFFFF" if tone else p["ink"]}">{_esc(line)}</text>')

    # Right full-height Margin / Value Arrow uniting Support + Primary
    mx = body_w + 14.0
    m_mid_y = top_y + total_h / 2.0
    m_pts = f"{mx:.1f},{top_y:.1f} {W - arrow_tip:.1f},{top_y:.1f} {W:.1f},{m_mid_y:.1f} {W - arrow_tip:.1f},{top_y + total_h:.1f} {mx:.1f},{top_y + total_h:.1f}"
    mc = _tone_color(margin.get("tone") or "focus", p)
    out.append(f'<polygon points="{m_pts}" fill="{mc}"/>')
    inset = 28.0 if margin_w == 156 else arrow_tip * 2 * reach / total_h
    mcx = mx + (margin_w - inset) / 2.0
    labels = []
    multiline = False
    for _, value, size, bold, dy in fields:
        if not value:
            continue
        # Horizontal section at the upper/lower corners of the native text
        # box. The SVG uses the alphabetic baseline for these labels.
        reach = max(abs(dy - size), abs(dy + size * .35))
        right = W - arrow_tip * reach * 2 / total_h
        if "\n" in value or measure(value, size, bold) + 10 > 2 * min(mcx - mx, right - mcx):
            multiline = True
            break
        labels.append((value, size, bold, m_mid_y + dy))
    if multiline:
        # A taller multiline stack stays inside the rectangular portion of
        # the arrow, independent of the slope and item count.
        mcx = mx + (margin_w - arrow_tip) / 2
        labels = []
        content = []
        for key, value, size, bold, _ in fields:
            if value:
                rows = lines(value, size, margin_w - arrow_tip - 10, 2, f"{where}.outcome.{key}", bold)
                content.append((rows, size, bold, math.ceil(1.4 * size)))
        extent = sum(len(rows) * pitch + 6 for rows, _, _, pitch in content) - 6
        if extent + 16 > total_h:
            raise TemplateInputError(f"{where}.outcome: insufficient height for arrow text")
        ty = m_mid_y - extent / 2
        for rows, size, bold, pitch in content:
            for line in rows:
                labels.append((line, size, bold, ty + pitch / 2 + size * .35))
                ty += pitch
            ty += 6
    for value, size, bold, ty in labels:
        style = 'font-weight="700" fill="#FFFFFF"' if bold else 'fill="#E3F1FB"'
        out.append(f'<text x="{mcx:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="{size}" {style}>{_esc(value)}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


def _step_grid(steps, variant, width, limit, lines, where, *, compact=False):
    """Measure every title, item and gate before assigning heights to the rows."""
    n = len(steps)
    default_cols = n if n <= 5 else (n + 1) // 2
    if variant == "auto":
        options = range(default_cols, 0, -1)
    else:
        options = (n if variant == "horizontal" else (n + 1) // 2,)
    best = None
    failure = f"{where}: insufficient width for numbered steps"
    line_step = 16 if compact else 19
    hdr_base = 38 if compact else 48
    pad_tail_foot = 12 if compact else 18
    pad_tail_plain = 8 if compact else 12
    for cols in options:
        arrow_w = 22 if cols >= 5 else 28
        card_w = (width - arrow_w * (cols - 1)) / cols
        if card_w < 96:
            continue
        row_gap = (18 if compact else 26) if cols == 1 else (24 if compact else 34)
        title_size = 14 if cols >= 5 else 15
        rows = []
        wraps = 0
        try:
            for start in range(0, n, cols):
                cards = []
                height = 0
                for i in range(start, min(n, start + cols)):
                    st = steps[i]
                    field = f"{where}.steps[{i}]"
                    title_w = card_w - (90 if st.get("icon") else 64)
                    title = lines(str(st["title"]), title_size, title_w, 2, f"{field}.title", True)
                    body = [lines(str(item), 13, card_w - 40, 3, f"{field}.items[{j}]")
                            for j, item in enumerate(st.get("items") or [])]
                    body = [part for part in body if part]
                    gate = " · ".join(str(st[key]).strip() for key in ("owner", "gate")
                                      if st.get(key) is not None and str(st[key]).strip())
                    footer = lines(gate, 13, card_w - 32, 2, f"{field}.owner_gate", True)
                    wraps += len(title) - 1 + sum(len(part) - 1 for part in body) + max(0, len(footer) - 1)
                    header_h = hdr_base + (len(title) - 1) * (18 if compact else 20)
                    body_h = sum(len(part) * line_step + (2 if compact else 3) for part in body)
                    footer_h = (4 if compact else 6) + line_step * len(footer) if footer else 0
                    height = max(height, header_h + body_h + footer_h + (pad_tail_foot if footer else pad_tail_plain))
                    cards.append((title, body, footer, header_h, footer_h))
                rows.append((height, cards))
        except TemplateInputError as exc:
            failure = str(exc)
            continue
        total = sum(row[0] for row in rows) + row_gap * (len(rows) - 1)
        # Retain the default horizontal/S layout when it reads without breaking
        # fields. Narrow slots may turn to a single downward chain instead.
        rank = (max(0, total - limit), wraps, total, abs(default_cols - cols))
        if best is None or rank < best[0]:
            best = (rank, rows, title_size, card_w, arrow_w, row_gap, total)
    if best is None:
        raise TemplateInputError(failure)
    return best[1:]


def step_sequence_svg(spec, tokens=None, where="step_sequence"):
    """Numbered steps, preserving every item and the explicit author variant."""
    from presentation_ui_styles import render_styled_flow_node_svg

    p = _palette(tokens)
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 2 <= len(steps) <= 10:
        raise TemplateInputError(f"{where}: requires 2..10 steps")
    for i, st in enumerate(steps):
        if not isinstance(st, dict) or not str(st.get("title") or "").strip():
            raise TemplateInputError(f"{where}.steps[{i}]: requires title")
        if st.get("items") is not None and not isinstance(st["items"], list):
            raise TemplateInputError(f"{where}.steps[{i}]: items must be a list")
    variant = str(spec.get("variant") or "auto").strip().lower()
    if variant not in {"auto", "horizontal", "serpentine"}:
        raise TemplateInputError(f"{where}: variant must be auto / horizontal / serpentine")
    W = int(spec.get("canvas_width") or 1180)
    compact = bool(spec.get("compact"))
    lines = _diagram_breaker()
    heading = lines(spec.get("inner_heading", ""), 16, W, 2, f"{where}.inner_heading", True)
    top_y = (8 if compact else 14) + 24 * len(heading)
    bot_pad = 10 if compact else 18
    limit = float(spec.get("_max_height") or 512) - top_y - bot_pad
    rows, title_size, card_w, arrow_w, row_gap, total = _step_grid(steps, variant, W, limit, lines, where, compact=compact)
    H = top_y + total + bot_pad
    if spec.get("_max_height") is not None and H > float(spec["_max_height"]):
        raise TemplateInputError(f"{where}: insufficient space for steps, need {H}px height")
    fstyle = str(spec.get("flow_style") or spec.get("style_variant") or "").strip().lower()
    dark = fstyle == "dark_header_step"
    out = [_svg_header(W, H, p["font"])]
    if fstyle:
        # The header band and number contrast have already been solved here.
        out[0] = out[0].replace("<svg ", '<svg data-htr-skin-applied="1" ', 1)
    for j, line in enumerate(heading):
        out.append(f'<text x="0" y="{24 + 24*j}" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(line)}</text>')

    idx = 0
    y = top_y
    for r, (card_h, cards) in enumerate(rows):
        for col, (title, body, footer, header_h, footer_h) in enumerate(cards):
            x = col * (card_w + arrow_w)
            st = steps[idx]
            idx += 1
            tone = st.get("tone")
            sc = _tone_color(tone, p)
            sfill = _tone_fill(tone, p) if tone else "#FFFFFF"
            if fstyle:
                node_els, ink = render_styled_flow_node_svg(
                    x, y, card_w, card_h, flow_style=fstyle, accent_color=sc,
                    soft_fill=sfill if tone else p["surface"], border_color=p["border"],
                    dark_color=p["ink"], rx=6.0, is_focal=bool(tone),
                )
                out.extend(node_els)
            else:
                ink = sc
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="6" fill="{sfill}" stroke="{sc if tone else p["border"]}" stroke-width="{"1.8" if tone else "1.1"}"/>')
                out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{card_w:.1f}" height="5" rx="2" fill="{sc}"/>')
            if dark:
                # Continue the dark band below its native rounded top when
                # this particular heading needs a second line.
                out.append(f'<rect x="{x:.1f}" y="{y + 8:.1f}" width="{card_w:.1f}" height="{header_h - 16:.1f}" fill="{sc}"/>')
            cy = y + header_h / 2 + (-4 if dark else 2)
            out.append(f'<rect x="{x + 12:.1f}" y="{cy - 12:.1f}" width="32" height="24" rx="4" fill="{"#FFFFFF" if dark else sc}"/>')
            out.append(f'<text x="{x + 28:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{sc if dark else "#FFFFFF"}">{idx:02d}</text>')
            if st.get("icon"):
                out.append(_icon_tag(st["icon"], x + card_w - 22, cy, 17, ink))
            for j, line in enumerate(title):
                ty = cy + 5 + 20 * (j - (len(title) - 1) / 2)
                out.append(f'<text x="{x + 52:.1f}" y="{ty:.1f}" font-size="{title_size}" font-weight="700" fill="{ink}">{_esc(line)}</text>')

            line_step = 16 if compact else 19
            iy = y + header_h + (10 if compact else 13)
            for item in body:
                out.append(f'<circle cx="{x + 18:.1f}" cy="{iy - 4:.1f}" r="2.5" fill="{sc}"/>')
                for line in item:
                    out.append(f'<text x="{x + 28:.1f}" y="{iy:.1f}" font-size="13" fill="{p["ink"]}">{_esc(line)}</text>')
                    iy += line_step
                iy += 3
            if footer:
                fy = y + card_h - footer_h - 10
                out.append(f'<rect x="{x + 10:.1f}" y="{fy:.1f}" width="{card_w - 20:.1f}" height="{footer_h:.1f}" rx="4" fill="{sc if tone else p["surface"]}"/>')
                for j, line in enumerate(footer):
                    out.append(f'<text x="{x + card_w / 2:.1f}" y="{fy + 17 + 19*j:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{"#FFFFFF" if tone else p["muted"]}">{_esc(line)}</text>')

            if col + 1 < len(cards):
                ax0 = x + card_w + 3.0
                ax1 = x + card_w + arrow_w - 3.0
                ay = y + card_h / 2.0
                out.append(f'<line x1="{ax0:.1f}" y1="{ay:.1f}" x2="{ax1 - 6:.1f}" y2="{ay:.1f}" stroke="{p["muted"]}" stroke-width="2"/>')
                out.append(f'<polygon points="{ax1:.1f},{ay:.1f} {ax1 - 8:.1f},{ay - 5:.1f} {ax1 - 8:.1f},{ay + 5:.1f}" fill="{p["muted"]}"/>')
        y += card_h
        if r + 1 < len(rows):
            ym = y + row_gap / 2
            right = (len(cards) - 1) * (card_w + arrow_w) + card_w / 2
            left = card_w / 2
            if right != left:
                out.append(f'<line x1="{right:.1f}" y1="{y}" x2="{right:.1f}" y2="{ym:.1f}" stroke="{p["muted"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
                out.append(f'<line x1="{right:.1f}" y1="{ym:.1f}" x2="{left:.1f}" y2="{ym:.1f}" stroke="{p["muted"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
            y += row_gap
            out.append(f'<line x1="{left:.1f}" y1="{ym if left != right else y - row_gap:.1f}" x2="{left:.1f}" y2="{y - 6:.1f}" stroke="{p["muted"]}" stroke-width="1.8"/>')
            out.append(f'<polygon points="{left:.1f},{y:.1f} {left - 5:.1f},{y - 8:.1f} {left + 5:.1f},{y - 8:.1f}" fill="{p["muted"]}"/>')
    out.append("</svg>")
    return "\n".join(out), W, H


def _sequence_rows(messages, phases, centers, width, start, where, measure):
    """Reserve real label lines, badge space and phase headers before drawing lifelines."""
    fit = _diagram_breaker(measure, reflow=True)
    base = 44.0 if len(messages) <= 6 else (38.0 if len(messages) <= 10 else 33.0)
    phase_start, occupied = {}, set()
    for i, phase in enumerate(phases):
        field = f"{where}.phases[{i}]"
        if not isinstance(phase, dict):
            raise TemplateInputError(f"{field}: expected a step range")
        first = phase.get("from_step", 1)
        last = phase.get("to_step", len(messages))
        if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(messages):
            raise TemplateInputError(f"{field}: invalid step range")
        steps = range(first, last + 1)
        if occupied.intersection(steps):
            raise TemplateInputError(f"{field}: overlapping phase backgrounds")
        occupied.update(steps)
        phase_start[first] = (last, fit(str(phase.get("label") or ""), 13, width - 32, 2, field, True))

    rows, bands = [], []
    interruptions = {actor: [] for actor in centers}

    def reserve(x0, x1, y0, y1):
        for actor, cx in centers.items():
            if x0 - 3 < cx < x1 + 3:
                interruptions[actor].append((y0, y1))

    cursor, bottom, phase_end = start, start - 10, 0
    phase_top, phase_lines = 0., []
    for step, msg in enumerate(messages, 1):
        field = f"{where}.messages[{step - 1}]"
        if not isinstance(msg, dict) or not msg.get("from") or not msg.get("to") or not str(msg.get("label") or "").strip():
            raise TemplateInputError(f"{field}: requires from, to, label")
        src, dst = str(msg["from"]), str(msg["to"])
        if src not in centers or dst not in centers:
            raise TemplateInputError(f"{field}: unknown participant {src!r} or {dst!r}")
        if src != dst and str(msg.get("kind", "")).lower() == "self":
            raise TemplateInputError(f"{field}: self message requires identical participants")
        if step in phase_start:
            phase_end, phase_lines = phase_start[step]
            phase_top = cursor
            cursor += 6 + 21 * len(phase_lines)
            if phase_lines:
                reserve(4, 20 + max(measure(s, 13, True) for s in phase_lines), phase_top, cursor)

        x1, x2 = centers[src], centers[dst]
        radius = 8.5 if step < 10 else math.ceil(math.hypot(measure(str(step), 13, True) / 2, 7)) + 1
        offset = max(14., radius + 5)
        if src == dst:
            # At the right-hand edge mirror the complete loop, including
            # its arrowhead and label, rather than writing past the canvas.
            direction = 1 if x1 <= width / 2 else -1
            available = width - x1 if direction == 1 else x1
            adjacent = min(abs(cx - x1) for cx in centers.values() if cx != x1)
            elbow = min(46., adjacent - offset - radius - 5)
            if elbow < 24:
                raise TemplateInputError(f"{field}: insufficient width for self loop")
            badge = x1 + direction * (elbow + offset)
            anchor = badge + direction * (radius + 5.5)
            label = fit(str(msg["label"]), 13, available - abs(anchor - x1) - 8, 3, field, True)
            extra = 19 * (len(label) - 1) / 2
            y = max(cursor + base * .52 + extra, bottom + max(12 + extra, radius) + 5)
            ty = y + 5 - extra
            extent = anchor + direction * max(measure(s, 13, True) for s in label)
            reserve(min(extent, anchor), max(extent, anchor), ty - 15, y + extra + 11)
            bottom = y + max(15, extra + 11, radius + 1)
        else:
            direction = 1 if x2 > x1 else -1
            badge = x1 + direction * (5 + offset)
            span = abs(x2 - x1) - 10
            inset = offset + radius + 6
            label = fit(str(msg["label"]), 13, span - inset - 4, 3, field, True)
            actual = max(measure(s, 13, True) for s in label)
            anchor = (x1 + x2) / 2
            if actual > span - 2 * inset:
                anchor += direction * (inset - 4) / 2
            extra = 19 * (len(label) - 1)
            rise = max(12., radius + 3)
            y = max(cursor + base * .52 + extra, bottom + rise + max(10 + extra, radius) + 4)
            ty = y - rise + 4 - extra
            reserve(anchor - actual / 2, anchor + actual / 2, ty - 15, ty + extra + 6)
            bottom = y + 12
        rows.append((y, direction, badge, radius, anchor, ty, label))
        cursor = max(y + base * .48, bottom + 4)
        if step == phase_end:
            bands.append((phase_top, cursor, phase_lines))
            cursor += 10
    return rows, bands, interruptions, cursor + 16


def sequence_diagram_svg(spec, tokens=None, where="sequence_diagram"):
    """Elastic UML Sequence Diagram (时序图): 2-7 lifelines + 2-14 numbered messages + participant icons."""
    p = _palette(tokens)
    actors = spec.get("participants")
    messages = spec.get("messages")
    if not isinstance(actors, list) or not 2 <= len(actors) <= 7:
        raise TemplateInputError("sequence_diagram: requires 2..7 participants")
    if not isinstance(messages, list) or not 2 <= len(messages) <= 14:
        raise TemplateInputError("sequence_diagram: requires 2..14 messages")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14

    n_a = len(actors)
    actor_w = min(190.0, (W - 24.0) / n_a - 14.0)
    actor_h = 54.0
    measure = _diagram_width()
    fit = _diagram_breaker(measure, reflow=True)
    if heading:
        fit(heading, 16, W - 8, 1, f"{where}.inner_heading", True)
    actor_cx = {}
    headers = []
    a_fs = 14 if n_a >= 6 else 15
    # Prefer the normal gutters. Reclaim their surplus before wrapping a
    # participant name, without squeezing the arrow between two lifelines.
    if any(isinstance(a, dict) and measure(str(a.get("label", "")), a_fs, True) > actor_w - 14
           for a in actors):
        actor_w = min(190., (W - 12 * (n_a - 1)) / n_a)
    col_span = (W - actor_w) / (n_a - 1)
    for i, a in enumerate(actors):
        field = f"{where}.participants[{i}]"
        if not isinstance(a, dict) or not a.get("id") or not str(a.get("label") or "").strip():
            raise TemplateInputError(f"{field}: requires id and label")
        aid = str(a["id"])
        if aid in actor_cx:
            raise TemplateInputError(f"{field}: duplicate participant {aid!r}")
        actor_cx[aid] = actor_w / 2.0 + i * col_span
        name, role = str(a["label"]), str(a.get("role") or "").strip()
        # An icon above or beside the subtitle frees the entire title width.
        move = bool(a.get("icon") and max(measure(name, a_fs, True), measure(role, 13)) > actor_w - 42)
        text_w = actor_w - (42 if a.get("icon") and not move else 14)
        labels = fit(name, a_fs, text_w, 2, field + ".label", True)
        roles = fit(role, 13, actor_w - 37 if move else text_w, 2, field + ".role")
        lines = len(labels) + max(len(roles), int(move))
        actor_h = max(actor_h, 14 + lines * 20)
        headers.append((labels, roles, move, lines))

    # With multiline headers the first message still starts a full text
    # clearance below the card. Keep only the necessary end of the lifeline.
    reflow = actor_h > 54
    rows, bands, interruptions, life_bot = _sequence_rows(
        messages, spec.get("phases") or [], actor_cx, W, top_y + actor_h + (12 if reflow else 26), where, measure)
    H = math.ceil(life_bot + (12 if reflow else 16) - 1e-8)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    for py0, py1, labels in bands:
        out.append(f'<rect x="4" y="{py0:.1f}" width="{W - 8:.1f}" height="{py1 - py0:.1f}" rx="4" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1" stroke-dasharray="4,3"/>')
        if labels:
            pw = 16 + max(measure(s, 13, True) for s in labels)
            out.append(f'<rect x="4" y="{py0:.1f}" width="{pw:.1f}" height="{21 * len(labels)}" rx="3" fill="{p["border"]}"/>')
            for j, text in enumerate(labels):
                out.append(f'<text x="12" y="{py0 + 15 + 21*j:.1f}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(text)}</text>')

    for i, a in enumerate(actors):
        aid = str(a["id"])
        cx = actor_cx[aid]
        tone = a.get("tone")
        ac = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        # Break only the lifeline section directly behind a crossing label.
        begin = top_y + actor_h
        for end, resume in [*interruptions[aid], (life_bot, life_bot)]:
            if end > begin:
                out.append(f'<line x1="{cx:.1f}" y1="{begin:.1f}" x2="{cx:.1f}" y2="{end:.1f}" stroke="{ac if tone else p["border"]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
            begin = max(begin, resume)
        ax = cx - actor_w / 2.0
        out.append(f'<rect x="{ax:.1f}" y="{top_y:.1f}" width="{actor_w:.1f}" height="{actor_h:.1f}" rx="6" fill="{ac}"/>')
        a_icon = a.get("icon")
        labels, roles, move, count = headers[i]
        tx = cx + (10 if a_icon and not move else 0)
        ty = top_y + actor_h / 2 + (6 if count == 1 else 7 - 10 * (count - 1))
        role_x = tx
        if a_icon:
            ix, iy = ax + 18.0, top_y + actor_h / 2
            if move:
                ix = cx - 3 - max(measure(r, 13) for r in roles) / 2 if roles else cx
                iy = ty + 20 * len(labels) - 6
                role_x += 11.5
            out.append(_icon_tag(a_icon, ix, iy, 17.0, "#FFFFFF"))
        for text in labels:
            out.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="{a_fs}" font-weight="700" fill="#FFFFFF">{_esc(text)}</text>')
            ty += 20
        for text in roles:
            out.append(f'<text x="{role_x:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="13" fill="#DCE6EE">{_esc(text)}</text>')
            ty += 20

    # Draw numbered interaction messages + activation bars
    for idx, msg in enumerate(messages):
        src, dst = str(msg["from"]), str(msg["to"])
        y, direction, badge, radius, anchor, ty, label = rows[idx]
        kind = str(msg.get("kind", "sync")).lower()
        tone = msg.get("tone")
        mc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else (p["muted"] if kind == "return" else p["ink"])
        dash = ' stroke-dasharray="6,4"' if kind in {"return", "async"} else ""
        x1, x2 = actor_cx[src], actor_cx[dst]
        num = f"{idx + 1}"

        # Activation bar on receiver (or sender for self)
        out.append(f'<rect x="{x2 - 5:.1f}" y="{y - 12:.1f}" width="10" height="24" rx="2" fill="{_tone_fill(tone, p) if tone else "#E5ECF2"}" stroke="{mc}" stroke-width="1"/>')

        if src == dst:
            tip, back = x1 + 5 * direction, x1 + 13 * direction
            elbow = badge - direction * max(14., radius + 5)
            out.append(f'<line x1="{tip:.1f}" y1="{y - 8:.1f}" x2="{elbow:.1f}" y2="{y - 8:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<line x1="{elbow:.1f}" y1="{y - 8:.1f}" x2="{elbow:.1f}" y2="{y + 10:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<line x1="{elbow:.1f}" y1="{y + 10:.1f}" x2="{x1 + 11*direction:.1f}" y2="{y + 10:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<polygon points="{tip:.1f},{y + 10:.1f} {back:.1f},{y + 5.5:.1f} {back:.1f},{y + 14.5:.1f}" fill="{mc}"/>')
            badge_y = y + 1
            radius = max(9, radius)
            align = ' text-anchor="end"' if direction < 0 else ""
        else:
            going_right = x2 > x1
            sx = x1 + (5.0 if going_right else -5.0)
            ex = x2 + (-5.0 if going_right else 5.0)
            tip_back = ex + (-9.0 if going_right else 9.0)
            out.append(f'<line x1="{sx:.1f}" y1="{y:.1f}" x2="{tip_back:.1f}" y2="{y:.1f}" stroke="{mc}" stroke-width="{"2.2" if tone else "1.8"}"{dash}/>')
            out.append(f'<polygon points="{ex:.1f},{y:.1f} {tip_back:.1f},{y - 5:.1f} {tip_back:.1f},{y + 5:.1f}" fill="{mc}"/>')
            badge_y = y - max(12, radius + 3)
            align = ' text-anchor="middle"'
        out.append(f'<circle cx="{badge:.1f}" cy="{badge_y:.1f}" r="{radius:g}" fill="{mc}"/>')
        out.append(f'<text x="{badge:.1f}" y="{badge_y + 4:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{num}</text>')
        for text in label:
            out.append(f'<text x="{anchor:.1f}" y="{ty:.1f}"{align} font-size="13" font-weight="{"700" if tone else "600"}" fill="{mc}">{_esc(text)}</text>')
            ty += 19

    out.append("</svg>")
    return "\n".join(out), W, H


from presentation_ui_relations import RELATION_TOPOLOGY_GENERATORS

EXT_TOPOLOGY_GENERATORS = {
    "pyramid_tiers": pyramid_tiers_svg,
    "onion_layers": onion_layers_svg,
    "fishbone_cause": fishbone_cause_svg,
    "bridge_gap": bridge_gap_svg,
    "org_chart": org_chart_svg,
    "value_matrix": value_matrix_svg,
    "mind_map": mind_map_svg,
    "porter_value_chain": porter_value_chain_svg,
    "step_sequence": step_sequence_svg,
    "sequence_diagram": sequence_diagram_svg,
    **RELATION_TOPOLOGY_GENERATORS,
}
