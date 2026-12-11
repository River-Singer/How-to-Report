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

from presentation_ui_diagrams import FONT, _tint, text_width, wrap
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
    risk = c.get("risk", "#CB333B")
    return {
        "ink": ink,
        "accent": accent,
        "risk": risk,
        "muted": c.get("muted", "#5A6772"),
        "border": c.get("border", "#CBD3DA"),
        "surface": c.get("surface", "#F4F6F8"),
        "white": c.get("white", "#FFFFFF"),
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "font": FONT,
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


def pyramid_tiers_svg(spec, tokens=None, where="pyramid_tiers"):
    """Layered pyramid (3-5 tiers) on left + horizontal leader callouts on right."""
    p = _palette(tokens)
    tiers = spec.get("tiers")
    if not isinstance(tiers, list) or not 3 <= len(tiers) <= 6:
        raise TemplateInputError("pyramid_tiers: requires 3..6 tiers")
    heading = str(spec.get("inner_heading", "")).strip()
    inverted = str(spec.get("direction", "up")).lower() == "down"
    W = int(spec.get("canvas_width") or 1180)
    n = len(tiers)
    top_y = 40 if heading else 14
    tier_h = 68 if n <= 4 else 58
    gap_y = 8
    total_h = n * tier_h + (n - 1) * gap_y
    H = int(top_y + total_h + 18)

    # Center the combined [pyramid + leader + callout] ensemble horizontally inside W
    pyr_w = min(490.0, W * 0.44)
    leader_w = 54.0
    card_w = min(520.0, W - pyr_w - leader_w - 40.0)
    block_w = pyr_w + leader_w + card_w
    ox = max(12.0, (W - block_w) / 2.0)
    pyr_cx = ox + pyr_w / 2.0
    card_x = ox + pyr_w + leader_w

    shades = [p["ink"], "#45525D", "#5E6B76", "#788590", "#95A1AC"]
    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="{ox:.1f}" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    min_top_frac = 0.24
    for i, t in enumerate(tiers):
        if not isinstance(t, dict) or not t.get("label"):
            raise TemplateInputError(f"pyramid_tiers.tiers[{i}]: requires label")
        y0 = top_y + i * (tier_h + gap_y)
        y1 = y0 + tier_h
        ym = (y0 + y1) / 2.0
        if inverted:
            f_top = 1.0 - (1.0 - min_top_frac) * (i / n)
            f_bot = 1.0 - (1.0 - min_top_frac) * ((i + 1) / n)
        else:
            f_top = min_top_frac + (1.0 - min_top_frac) * (i / n)
            f_bot = min_top_frac + (1.0 - min_top_frac) * ((i + 1) / n)
            if i == 0:
                f_top = 0.14
        w_top = pyr_w * f_top
        w_bot = pyr_w * f_bot
        x_tl, x_tr = pyr_cx - w_top / 2.0, pyr_cx + w_top / 2.0
        x_bl, x_br = pyr_cx - w_bot / 2.0, pyr_cx + w_bot / 2.0

        tone = t.get("tone")
        fill = _tone_color(tone, p) if tone in {"focus", "recommend", "risk", "warn"} else shades[i % len(shades)]
        pts = f"{x_tl:.1f},{y0:.1f} {x_tr:.1f},{y0:.1f} {x_br:.1f},{y1:.1f} {x_bl:.1f},{y1:.1f}"
        out.append(f'<polygon points="{pts}" fill="{fill}"/>')

        # Tier label inside trapezoid
        inner_w = max(80.0, min(w_top, w_bot) - 18.0) if i > 0 else max(80.0, (w_top + w_bot) * 0.44)
        lbl = _fit(str(t["label"]), inner_w, 15)
        out.append(
            f'<text x="{pyr_cx:.1f}" y="{ym + 5.5:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(lbl)}</text>'
        )

        # Leader line from right slanted edge midpoint to callout card
        edge_rx = (x_tr + x_br) / 2.0
        line_c = fill if tone in {"focus", "recommend", "risk"} else p["border"]
        out.append(f'<line x1="{edge_rx + 4:.1f}" y1="{ym:.1f}" x2="{card_x - 6:.1f}" y2="{ym:.1f}" stroke="{line_c}" stroke-width="1.6"/>')
        out.append(f'<circle cx="{card_x - 6:.1f}" cy="{ym:.1f}" r="3.5" fill="{line_c}"/>')

        # Right callout card
        card_fill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else p["surface"]
        card_stroke = fill if tone in {"focus", "recommend", "risk"} else p["border"]
        out.append(
            f'<rect x="{card_x:.1f}" y="{y0 + 3:.1f}" width="{card_w:.1f}" height="{tier_h - 6:.1f}" rx="5" fill="{card_fill}" stroke="{card_stroke}" stroke-width="{"1.6" if tone else "1"}"/>'
        )
        out.append(f'<rect x="{card_x:.1f}" y="{y0 + 3:.1f}" width="4" height="{tier_h - 6:.1f}" rx="2" fill="{fill}"/>')
        metric = str(t.get("metric", "")).strip()
        detail = str(t.get("detail", "")).strip()
        if metric and detail:
            m_fit = _fit(metric, card_w - 28, 15)
            d_fit = _fit(detail, card_w - 28, 13)
            out.append(f'<text x="{card_x + 16:.1f}" y="{y0 + 26:.1f}" font-size="15" font-weight="700" fill="{fill if tone else p["ink"]}">{_esc(m_fit)}</text>')
            out.append(f'<text x="{card_x + 16:.1f}" y="{y0 + 47:.1f}" font-size="13" fill="{p["muted"]}">{_esc(d_fit)}</text>')
        else:
            txt = _fit(detail or metric or str(t["label"]), card_w - 28, 14)
            out.append(f'<text x="{card_x + 16:.1f}" y="{ym + 5:.1f}" font-size="14" font-weight="600" fill="{p["ink"]}">{_esc(txt)}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


def onion_layers_svg(spec, tokens=None, where="onion_layers"):
    """Concentric nested onion circles (3-4 layers, outer->inner) + right structured legend cards."""
    p = _palette(tokens)
    layers = spec.get("layers")
    if not isinstance(layers, list) or not 2 <= len(layers) <= 5:
        raise TemplateInputError("onion_layers: requires 2..5 layers (outer to inner)")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    n = len(layers)
    top_y = 40 if heading else 14
    max_r = 162.0
    H = int(top_y + max_r * 2 + 24)

    diag_w = max_r * 2 + 12.0
    leader_w = 56.0
    card_w = min(560.0, W - diag_w - leader_w - 40.0)
    block_w = diag_w + leader_w + card_w
    ox = max(16.0, (W - block_w) / 2.0)
    cx = ox + max_r + 6.0
    base_y = top_y + max_r * 2 + 4.0  # Bottom-tangent nesting keeps clean readable top bands!
    card_x = ox + diag_w + leader_w

    ring_fills = ["#F3F5F7", "#E3E9EE", "#CED8E1", p["accent"]]
    ring_strokes = ["#B8C4CE", "#9BAAB7", "#7D91A2", p["accent"]]
    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="{ox:.1f}" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    radii = [max_r * (1.0 - i * (0.64 / max(1, n - 1))) for i in range(n)]
    card_h = (max_r * 2 - (n - 1) * 12.0) / n

    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or not layer.get("label"):
            raise TemplateInputError(f"onion_layers.layers[{i}]: requires label")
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

        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{"2" if is_core or tone else "1.4"}"/>')

        # Label in upper crescent (or center for core)
        if is_core:
            ly = cy - 4.0 if layer.get("metric") else cy + 5.0
            out.append(f'<text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="15" font-weight="700" fill="{txt_c}">{_esc(_fit(str(layer["label"]), r * 1.7, 15))}</text>')
            if layer.get("metric"):
                out.append(f'<text x="{cx:.1f}" y="{cy + 18:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#E6F2FA">{_esc(_fit(str(layer["metric"]), r * 1.6, 14))}</text>')
        else:
            band_top = cy - r
            band_bot = base_y - 2 * radii[i + 1]
            ly = (band_top + band_bot) / 2.0 + 5.0
            out.append(f'<text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{txt_c}">{_esc(_fit(str(layer["label"]), r * 1.35, 13))}</text>')

        # Leader line from right side of circle band to corresponding right card
        cy_card = top_y + 4.0 + i * (card_h + 12.0)
        card_mid = cy_card + card_h / 2.0
        # Anchor point on right edge of ring i
        if is_core:
            ax, ay = cx + r * 0.85, cy
        else:
            band_mid_y = (band_top + band_bot) / 2.0
            dy_c = band_mid_y - cy
            dx_c = math.sqrt(max(16.0, r * r - dy_c * dy_c)) * 0.88
            ax, ay = cx + dx_c, band_mid_y
        bend_x = ox + diag_w + 18.0
        lc = stroke
        out.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bend_x:.1f}" y2="{ay:.1f}" stroke="{lc}" stroke-width="1.4"/>')
        out.append(f'<line x1="{bend_x:.1f}" y1="{ay:.1f}" x2="{bend_x:.1f}" y2="{card_mid:.1f}" stroke="{lc}" stroke-width="1.4"/>')
        out.append(f'<line x1="{bend_x:.1f}" y1="{card_mid:.1f}" x2="{card_x - 6:.1f}" y2="{card_mid:.1f}" stroke="{lc}" stroke-width="1.4"/>')
        out.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="3.2" fill="{lc}"/>')

        # Right structured card
        c_fill = _tone_fill(tone, p) if (is_core or tone in {"focus", "risk"}) else p["surface"]
        c_stroke = stroke if (is_core or tone in {"focus", "risk"}) else p["border"]
        out.append(f'<rect x="{card_x:.1f}" y="{cy_card:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="5" fill="{c_fill}" stroke="{c_stroke}" stroke-width="{"1.8" if is_core else "1"}"/>')
        out.append(f'<rect x="{card_x:.1f}" y="{cy_card:.1f}" width="4" height="{card_h:.1f}" rx="2" fill="{stroke}"/>')
        title_txt = str(layer["label"]) + (f"  ·  {layer['metric']}" if layer.get("metric") else "")
        out.append(f'<text x="{card_x + 16:.1f}" y="{cy_card + 25:.1f}" font-size="15" font-weight="700" fill="{stroke if is_core or tone else p["ink"]}">{_esc(_fit(title_txt, card_w - 28, 15))}</text>')
        detail = str(layer.get("detail", "")).strip()
        if detail:
            out.append(f'<text x="{card_x + 16:.1f}" y="{cy_card + 48:.1f}" font-size="13" fill="{p["muted"]}">{_esc(_fit(detail, card_w - 28, 13))}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


def fishbone_cause_svg(spec, tokens=None, where="fishbone_cause"):
    """Ishikawa fishbone root-cause diagram: 4-6 angled category ribs feeding core effect head."""
    p = _palette(tokens)
    effect = spec.get("effect")
    bones = spec.get("bones")
    if not effect or not isinstance(bones, list) or not 3 <= len(bones) <= 8:
        raise TemplateInputError("fishbone_cause: requires effect and 3..8 bones")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14
    H = int(top_y + 372)
    spine_y = top_y + 186.0

    head_w = 200.0
    head_h = 94.0
    margin_x = 24.0
    spine_x0 = margin_x + 12.0
    head_x = W - margin_x - head_w
    spine_x1 = head_x - 14.0

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="{margin_x}" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Main horizontal spine + arrowhead into effect head
    out.append(f'<line x1="{spine_x0:.1f}" y1="{spine_y:.1f}" x2="{spine_x1:.1f}" y2="{spine_y:.1f}" stroke="{p["ink"]}" stroke-width="3.2"/>')
    out.append(
        f'<polygon points="{spine_x1 + 12:.1f},{spine_y:.1f} {spine_x1 - 2:.1f},{spine_y - 8:.1f} {spine_x1 - 2:.1f},{spine_y + 8:.1f}" fill="{p["ink"]}"/>'
    )

    # Effect fish-head card on right
    eff_label = effect["label"] if isinstance(effect, dict) else str(effect)
    eff_metric = effect.get("metric", "") if isinstance(effect, dict) else ""
    eff_tone = effect.get("tone", "risk") if isinstance(effect, dict) else "risk"
    eff_c = _tone_color(eff_tone, p)
    hy = spine_y - head_h / 2.0
    out.append(f'<rect x="{head_x:.1f}" y="{hy:.1f}" width="{head_w:.1f}" height="{head_h:.1f}" rx="8" fill="{eff_c}"/>')
    out.append(f'<text x="{head_x + head_w / 2:.1f}" y="{hy + 26:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFE6E8">核心问题 / 结果</text>')
    out.append(f'<text x="{head_x + head_w / 2:.1f}" y="{hy + 52:.1f}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(eff_label), head_w - 20, 16))}</text>')
    if eff_metric:
        out.append(f'<text x="{head_x + head_w / 2:.1f}" y="{hy + 76:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(eff_metric), head_w - 20, 13))}</text>')

    # Split bones evenly into top row & bottom row
    top_bones = [b for idx, b in enumerate(bones) if idx % 2 == 0]
    bot_bones = [b for idx, b in enumerate(bones) if idx % 2 == 1]

    def _draw_row(row_bones, is_top):
        cnt = len(row_bones)
        usable_w = spine_x1 - spine_x0 - 44.0
        col_pitch = usable_w / max(1, cnt)
        rib_dx = 54.0
        cat_y = top_y + 6.0 if is_top else H - 40.0
        rib_y_outer = cat_y + 34.0 if is_top else cat_y
        for i, bone in enumerate(row_bones):
            if not isinstance(bone, dict) or not bone.get("category"):
                raise TemplateInputError("fishbone_cause.bones: each bone requires category")
            tone = bone.get("tone")
            bc = _tone_color(tone, p) if tone in {"risk", "focus", "recommend"} else p["ink"]
            bfill = _tone_fill(tone, p) if tone in {"risk", "focus", "recommend"} else p["surface"]
            # Anchor point on spine and outer tip
            sx = spine_x0 + 96.0 + (i + 0.5) * col_pitch
            sx = min(spine_x1 - 24.0, sx)
            ox_tip = max(margin_x + 60.0, sx - rib_dx)
            out.append(f'<line x1="{ox_tip:.1f}" y1="{rib_y_outer:.1f}" x2="{sx:.1f}" y2="{spine_y:.1f}" stroke="{bc}" stroke-width="{"2.6" if tone else "1.8"}"/>')
            out.append(f'<circle cx="{sx:.1f}" cy="{spine_y:.1f}" r="3.6" fill="{bc}"/>')

            # Category pill at tip
            pill_w = min(156.0, col_pitch * 0.72)
            px = max(margin_x, ox_tip - pill_w / 2.0)
            out.append(
                f'<rect x="{px:.1f}" y="{cat_y:.1f}" width="{pill_w:.1f}" height="32" rx="4" fill="{bc if tone else p["ink"]}"/>'
            )
            out.append(
                f'<text x="{px + pill_w / 2:.1f}" y="{cat_y + 21:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(bone["category"]), pill_w - 14, 14))}</text>'
            )

            # Sub-cause horizontal twigs hanging left of each rib
            causes = [str(c) for c in (bone.get("causes") or [])[:3]]
            for ci, cause in enumerate(causes):
                frac = (ci + 1) / (len(causes) + 1)
                ry = rib_y_outer + (spine_y - rib_y_outer) * frac
                rx = ox_tip + (sx - ox_tip) * frac
                twig_len = min(col_pitch * 0.62, 168.0)
                tx0 = max(margin_x, rx - twig_len)
                out.append(f'<line x1="{tx0:.1f}" y1="{ry:.1f}" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{bc if tone else p["border"]}" stroke-width="1.2"/>')
                out.append(f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="2.6" fill="{bc}"/>')
                c_txt = _fit(cause, rx - tx0 - 8.0, 13)
                out.append(
                    f'<text x="{rx - 8:.1f}" y="{ry - 5:.1f}" text-anchor="end" font-size="13" font-weight="{"700" if tone else "400"}" fill="{bc if tone else p["ink"]}">{_esc(c_txt)}</text>'
                )

    _draw_row(top_bones, True)
    _draw_row(bot_bones, False)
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


def org_chart_svg(spec, tokens=None, where="org_chart"):
    """Governance Org Chart: Top committee + optional dashed advisors + 2-4 reporting workstreams."""
    p = _palette(tokens)
    root = spec.get("root")
    groups = spec.get("groups")
    if not isinstance(root, dict) or not root.get("title") or not isinstance(groups, list) or not 2 <= len(groups) <= 6:
        raise TemplateInputError("org_chart: requires root and 2..6 groups")
    advisors = [a for a in (spec.get("advisors") or []) if isinstance(a, dict) and a.get("title")][:2]
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14

    root_w, root_h = 300.0, 70.0
    root_x = (W - root_w) / 2.0
    root_y = top_y + 4.0
    bus_y = root_y + root_h + 34.0
    grp_y = bus_y + 24.0

    max_items = max((len(g.get("items") or []) for g in groups), default=2)
    grp_h = 74.0 + max(1, min(4, max_items)) * 34.0
    H = int(grp_y + grp_h + 18)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Top Root Governance Node
    rc = _tone_color(root.get("tone"), p) if root.get("tone") in {"focus", "recommend", "risk"} else p["ink"]
    out.append(f'<rect x="{root_x:.1f}" y="{root_y:.1f}" width="{root_w:.1f}" height="{root_h:.1f}" rx="6" fill="{rc}"/>')
    out.append(f'<text x="{W / 2:.1f}" y="{root_y + 28:.1f}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(root["title"]), root_w - 24, 16))}</text>')
    sub = " · ".join(x for x in (str(root.get("role", "")).strip(), str(root.get("owner", "")).strip()) if x)
    if sub:
        out.append(f'<text x="{W / 2:.1f}" y="{root_y + 52:.1f}" text-anchor="middle" font-size="13" fill="#D8E2EA">{_esc(_fit(sub, root_w - 24, 13))}</text>')

    # Optional side Advisors connected via dashed lines (虚线协同/审计监督)
    adv_w, adv_h = 240.0, 56.0
    adv_y = root_y + (root_h - adv_h) / 2.0
    for idx, adv in enumerate(advisors):
        side = str(adv.get("side") or ("right" if idx == 0 else "left")).lower()
        if side == "left":
            ax = root_x - 56.0 - adv_w
            lx1, lx2 = ax + adv_w, root_x
        else:
            ax = root_x + root_w + 56.0
            lx1, lx2 = root_x + root_w, ax
        ay_mid = adv_y + adv_h / 2.0
        out.append(f'<line x1="{lx1:.1f}" y1="{ay_mid:.1f}" x2="{lx2:.1f}" y2="{ay_mid:.1f}" stroke="{p["muted"]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
        out.append(f'<rect x="{ax:.1f}" y="{adv_y:.1f}" width="{adv_w:.1f}" height="{adv_h:.1f}" rx="5" fill="{p["surface"]}" stroke="{p["muted"]}" stroke-width="1.2" stroke-dasharray="5,3"/>')
        out.append(f'<text x="{ax + adv_w / 2:.1f}" y="{adv_y + 23:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="{p["ink"]}">{_esc(_fit(str(adv["title"]), adv_w - 20, 14))}</text>')
        if adv.get("role"):
            out.append(f'<text x="{ax + adv_w / 2:.1f}" y="{adv_y + 43:.1f}" text-anchor="middle" font-size="13" fill="{p["muted"]}">{_esc(_fit(str(adv["role"]), adv_w - 20, 13))}</text>')

    # Trunk + horizontal bus down to reporting groups
    n = len(groups)
    gap_x = 20.0
    grp_w = (W - gap_x * (n - 1)) / n
    centers = [i * (grp_w + gap_x) + grp_w / 2.0 for i in range(n)]
    out.append(f'<line x1="{W / 2:.1f}" y1="{root_y + root_h:.1f}" x2="{W / 2:.1f}" y2="{bus_y:.1f}" stroke="{p["ink"]}" stroke-width="2"/>')
    out.append(f'<line x1="{centers[0]:.1f}" y1="{bus_y:.1f}" x2="{centers[-1]:.1f}" y2="{bus_y:.1f}" stroke="{p["ink"]}" stroke-width="2"/>')

    for i, grp in enumerate(groups):
        if not isinstance(grp, dict) or not grp.get("title"):
            raise TemplateInputError(f"org_chart.groups[{i}]: requires title")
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
        out.append(f'<text x="{gcx + (10 if g_icon else 0):.1f}" y="{grp_y + 25:.1f}" text-anchor="middle" font-size="{t_fs}" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(grp["title"]), grp_w - (36 if g_icon else 20), t_fs))}</text>')
        meta = " · ".join(x for x in (str(grp.get("owner", "")).strip(), str(grp.get("headcount", "")).strip()) if x)
        if meta:
            out.append(f'<text x="{gcx:.1f}" y="{grp_y + 58:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{gc if tone else p["muted"]}">{_esc(_fit(meta, grp_w - 20, 13))}</text>')
        iy = grp_y + 72.0
        for item in [str(x) for x in (grp.get("items") or [])[:4]]:
            out.append(f'<rect x="{gx + 12:.1f}" y="{iy:.1f}" width="{grp_w - 24:.1f}" height="28" rx="4" fill="{p["surface"] if not tone else "#FFFFFF"}" stroke="{p["border"]}" stroke-width="0.8"/>')
            out.append(f'<text x="{gx + 22:.1f}" y="{iy + 19:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(item, grp_w - 42, 13))}</text>')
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

    left_b, right_b = [], []
    for i, b in enumerate(branches):
        if not isinstance(b, dict) or not b.get("label"):
            raise TemplateInputError(f"mind_map.branches[{i}]: requires label")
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
        leaf_w = max(260.0, W - (hub_x + hub_w + wing_gap + br_w + leaf_gap) - 16.0)
    else:
        leaf_w = max(180.0, hub_x - wing_gap - br_w - leaf_gap - 10.0)

    # Pre-wrap every branch leaf WITHOUT silent ellipsis truncation:
    # allow 1-2 clean lines per leaf; overflow raises TemplateInputError so measure/build catches it immediately.
    max_leaves = 3 if rows_max <= 4 else 2
    leaf_font = 13.5
    leaf_lh_1 = 24.0 if rows_max > 4 else 26.0
    leaf_lh_2 = 40.0
    leaf_line_step = 16.0
    leaf_inner_w = leaf_w - 18.0

    def _prepare_wing(w_branches, side_name):
        prepared = []
        for idx, b in enumerate(w_branches):
            b_icon = b.get("icon")
            br_inner_w = br_w - (34.0 if b_icon else 16.0)
            b_lbl = str(b["label"])
            b_size = 14.0
            if text_width(b_lbl, b_size, bold=True) <= br_inner_w:
                b_lines = [b_lbl]
            elif text_width(b_lbl, 12.5, bold=True) <= br_inner_w:
                b_size = 12.5
                b_lines = [b_lbl]
            else:
                b_size = 12.5
                b_lines = wrap(b_lbl, b_size, br_inner_w, 2, f"{where}.{side_name}[{idx}].label", bold=True)
            raw_items = [str(it) for it in (b.get("items") or [])[:max_leaves]]
            wrapped_items = []
            for li, item in enumerate(raw_items):
                max_ln = 2 if (len(raw_items) <= 2 and rows_max <= 4) else 1
                lines = wrap(item, leaf_font, leaf_inner_w, max_ln, f"{where}.{side_name}[{idx}].items[{li}]")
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
    max_h = spec.get("_max_height")
    if isinstance(max_h, (int, float)) and max_h > 0:
        avail_h = float(max_h) - top_y - 18.0
        if rows_max * slot_h + (rows_max - 1) * slot_gap > avail_h:
            slot_gap = min(slot_gap, 10.0)
            min_slot = max(84.0 if rows_max <= 3 else 54.0, min_req_slot)
            slot_h = max(min_slot, round((avail_h - (rows_max - 1) * slot_gap) / rows_max, 1))
    total_h = rows_max * slot_h + (rows_max - 1) * slot_gap
    H = int(top_y + total_h + 18)
    mid_y = top_y + total_h / 2.0
    hub_y = mid_y - hub_h / 2.0

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Center / root hub (no silent truncation)
    c_title = str(center["title"] if isinstance(center, dict) else center)
    c_sub = str(center.get("subtitle", "") if isinstance(center, dict) else "")
    c_icon = center.get("icon") if isinstance(center, dict) else None
    c_t_lines = wrap(c_title, 16.0, hub_w - 18.0, 2, f"{where}.center.title", bold=True)
    c_s_lines = wrap(c_sub, 13.5, hub_w - 18.0, 1, f"{where}.center.subtitle") if c_sub else []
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


def porter_value_chain_svg(spec, tokens=None, where="porter_value_chain"):
    """Porter Value Chain: Horizontal support activities on top + interlocked primary chevrons below + right margin arrow."""
    p = _palette(tokens)
    supports = spec.get("support_activities")
    primaries = spec.get("primary_activities")
    margin = spec.get("outcome") or spec.get("value_arrow") or {"label": "价值 / 利润", "metric": ""}
    if not isinstance(supports, list) or not 1 <= len(supports) <= 5:
        raise TemplateInputError("porter_value_chain: requires 1..5 support_activities")
    if not isinstance(primaries, list) or not 3 <= len(primaries) <= 7:
        raise TemplateInputError("porter_value_chain: requires 3..7 primary_activities")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14

    margin_w = 156.0
    body_w = W - margin_w - 14.0
    sup_h = 38.0
    sup_gap = 6.0
    sup_total = len(supports) * sup_h + (len(supports) - 1) * sup_gap
    prim_y = top_y + sup_total + 16.0
    prim_h = 186.0
    total_h = (prim_y + prim_h) - top_y
    H = int(top_y + total_h + 18)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    # Support activity horizontal bars (top)
    sup_label_w = 190.0
    for i, s in enumerate(supports):
        if not isinstance(s, dict) or not s.get("label"):
            raise TemplateInputError(f"porter_value_chain.support_activities[{i}]: requires label")
        sy = top_y + i * (sup_h + sup_gap)
        tone = s.get("tone")
        sc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        sfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else p["surface"]
        out.append(f'<rect x="0" y="{sy:.1f}" width="{body_w:.1f}" height="{sup_h:.1f}" rx="4" fill="{sfill}" stroke="{sc if tone else p["border"]}" stroke-width="{"1.6" if tone else "1"}"/>')
        out.append(f'<rect x="0" y="{sy:.1f}" width="{sup_label_w:.1f}" height="{sup_h:.1f}" rx="4" fill="{sc}"/>')
        out.append(f'<text x="{sup_label_w / 2:.1f}" y="{sy + 24:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(s["label"]), sup_label_w - 18, 14))}</text>')
        det = str(s.get("detail", "")).strip()
        if det:
            out.append(f'<text x="{sup_label_w + 18:.1f}" y="{sy + 24:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(det, body_w - sup_label_w - 32, 13))}</text>')

    # Primary activity interlocked chevron columns (bottom)
    n = len(primaries)
    col_gap = 8.0
    col_w = (body_w - col_gap * (n - 1)) / n
    chev_h = 44.0
    tip = 14.0
    for i, pr in enumerate(primaries):
        if not isinstance(pr, dict) or not pr.get("label"):
            raise TemplateInputError(f"porter_value_chain.primary_activities[{i}]: requires label")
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
        tx = px + (col_w - tip / 2.0) / 2.0 + (tip / 2.0 if i > 0 else 0.0)
        out.append(f'<text x="{tx:.1f}" y="{prim_y + 27:.1f}" text-anchor="middle" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(pr["label"]), col_w - 28, 14))}</text>')

        # Column body
        by = prim_y + chev_h + 6.0
        bh = prim_h - chev_h - 6.0
        out.append(f'<rect x="{px:.1f}" y="{by:.1f}" width="{col_w:.1f}" height="{bh:.1f}" rx="4" fill="{pfill}" stroke="{pc if tone else p["border"]}" stroke-width="{"1.6" if tone else "1"}"/>')
        iy = by + 26.0
        for item in [str(x) for x in (pr.get("items") or [])[:3]]:
            out.append(f'<circle cx="{px + 14:.1f}" cy="{iy - 4:.1f}" r="2.5" fill="{pc}"/>')
            out.append(f'<text x="{px + 22:.1f}" y="{iy:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(item, col_w - 30, 13))}</text>')
            iy += 28.0
        metric = str(pr.get("metric", "")).strip()
        if metric:
            out.append(f'<rect x="{px + 8:.1f}" y="{by + bh - 30:.1f}" width="{col_w - 16:.1f}" height="22" rx="3" fill="{pc if tone else p["surface"]}"/>')
            out.append(f'<text x="{px + col_w / 2:.1f}" y="{by + bh - 15:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{"#FFFFFF" if tone else p["ink"]}">{_esc(_fit(metric, col_w - 24, 13))}</text>')

    # Right full-height Margin / Value Arrow uniting Support + Primary
    mx = body_w + 14.0
    m_mid_y = top_y + total_h / 2.0
    m_pts = f"{mx:.1f},{top_y:.1f} {W - 44:.1f},{top_y:.1f} {W:.1f},{m_mid_y:.1f} {W - 44:.1f},{top_y + total_h:.1f} {mx:.1f},{top_y + total_h:.1f}"
    mc = _tone_color(margin.get("tone") or "focus", p)
    out.append(f'<polygon points="{m_pts}" fill="{mc}"/>')
    mcx = mx + (margin_w - 28.0) / 2.0
    out.append(f'<text x="{mcx:.1f}" y="{m_mid_y - 18:.1f}" text-anchor="middle" font-size="16" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(margin.get("label", "价值产出")), margin_w - 36, 16))}</text>')
    if margin.get("metric"):
        out.append(f'<text x="{mcx:.1f}" y="{m_mid_y + 12:.1f}" text-anchor="middle" font-size="20" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(margin["metric"]), margin_w - 36, 20))}</text>')
    if margin.get("detail"):
        out.append(f'<text x="{mcx:.1f}" y="{m_mid_y + 38:.1f}" text-anchor="middle" font-size="13" fill="#E3F1FB">{_esc(_fit(str(margin["detail"]), margin_w - 36, 13))}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


def step_sequence_svg(spec, tokens=None, where="step_sequence"):
    """Elastic numbered step sequence (步序图): 2-10 steps (1-row horizontal for 2-5, 2-row S-flow for 6-10) + icons."""
    p = _palette(tokens)
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 2 <= len(steps) <= 10:
        raise TemplateInputError("step_sequence: requires 2..10 steps")
    variant = str(spec.get("variant") or "auto").strip().lower()
    if variant not in {"auto", "horizontal", "serpentine"}:
        raise TemplateInputError("step_sequence: variant must be auto / horizontal / serpentine")
    heading = str(spec.get("inner_heading", "")).strip()
    W = int(spec.get("canvas_width") or 1180)
    top_y = 40 if heading else 14
    n = len(steps)

    two_rows = (variant == "serpentine") or (variant == "auto" and n >= 6)
    cols = ((n + 1) // 2) if two_rows else n
    arrow_w = 22.0 if cols >= 5 else 28.0
    card_w = (W - arrow_w * (cols - 1)) / cols
    card_h = 158.0 if two_rows else 224.0
    row_gap = 42.0 if two_rows else 0.0
    total_h = (card_h * 2 + row_gap) if two_rows else card_h
    H = int(top_y + total_h + 18)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    for idx, st in enumerate(steps):
        if not isinstance(st, dict) or not st.get("title"):
            raise TemplateInputError(f"step_sequence.steps[{idx}]: requires title")
        if two_rows:
            r = 0 if idx < cols else 1
            c_i = idx if r == 0 else (idx - cols)
        else:
            r, c_i = 0, idx
        x = c_i * (card_w + arrow_w)
        y = top_y + r * (card_h + row_gap)
        tone = st.get("tone")
        sc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        sfill = _tone_fill(tone, p) if tone in {"focus", "recommend", "risk"} else "#FFFFFF"
        fstyle = str(spec.get("flow_style") or spec.get("style_variant") or "").strip().lower()
        is_dark_step = fstyle == "dark_header_step"
        if fstyle:
            from presentation_ui_styles import render_styled_flow_node_svg
            node_els, hdr_ink = render_styled_flow_node_svg(
                x, y, card_w, card_h,
                flow_style=fstyle, accent_color=sc, soft_fill=sfill if tone else p["surface"],
                border_color=p["border"], dark_color=p["ink"], rx=6.0, is_focal=bool(tone),
            )
            out.extend(node_els)
        else:
            hdr_ink = sc if tone else p["ink"]
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="6" fill="{sfill}" stroke="{sc if tone else p["border"]}" stroke-width="{"1.8" if tone else "1.1"}"/>')
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{card_w:.1f}" height="5" rx="2" fill="{sc}"/>')

        num_str = f"{idx + 1:02d}"
        if is_dark_step:
            out.append(f'<rect x="{x + 12:.1f}" y="{y + 8:.1f}" width="32" height="22" rx="4" fill="#FFFFFF"/>')
            out.append(f'<text x="{x + 28:.1f}" y="{y + 23.5:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{sc}">{num_str}</text>')
            st_icon = st.get("icon")
            if st_icon:
                out.append(_icon_tag(st_icon, x + card_w - 22.0, y + 19.0, 16.0, "#FFFFFF"))
            t_fs = 14 if cols >= 5 else 15
            t_avail = card_w - (86 if st_icon else 62)
            out.append(f'<text x="{x + 52:.1f}" y="{y + 24:.1f}" font-size="{t_fs}" font-weight="700" fill="{hdr_ink}">{_esc(_fit(str(st["title"]), max(60.0, t_avail), t_fs))}</text>')
        else:
            out.append(f'<rect x="{x + 12:.1f}" y="{y + 18:.1f}" width="32" height="24" rx="4" fill="{sc}"/>')
            out.append(f'<text x="{x + 28:.1f}" y="{y + 34.5:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{num_str}</text>')
            st_icon = st.get("icon")
            if st_icon:
                out.append(_icon_tag(st_icon, x + card_w - 22.0, y + 30.0, 17.0, sc))
            t_fs = 14 if cols >= 5 else 15
            t_avail = card_w - (86 if st_icon else 62)
            out.append(f'<text x="{x + 52:.1f}" y="{y + 35:.1f}" font-size="{t_fs}" font-weight="700" fill="{hdr_ink}">{_esc(_fit(str(st["title"]), max(60.0, t_avail), t_fs))}</text>')

        items = [str(it) for it in (st.get("items") or [])[:(2 if two_rows else 3)]]
        iy = y + 66.0
        for item in items:
            out.append(f'<circle cx="{x + 18:.1f}" cy="{iy - 4:.1f}" r="2.5" fill="{sc}"/>')
            out.append(f'<text x="{x + 28:.1f}" y="{iy:.1f}" font-size="13" fill="{p["ink"]}">{_esc(_fit(item, max(60.0, card_w - 38), 13))}</text>')
            iy += 28.0 if not two_rows else 24.0

        owner = str(st.get("owner", "")).strip()
        gate = str(st.get("gate", "")).strip()
        if owner or gate:
            fy = y + card_h - 34.0
            out.append(f'<rect x="{x + 10:.1f}" y="{fy:.1f}" width="{card_w - 20:.1f}" height="24" rx="4" fill="{sc if tone else p["surface"]}"/>')
            foot_txt = " · ".join(v for v in (owner, gate) if v)
            out.append(
                f'<text x="{x + card_w / 2:.1f}" y="{fy + 16:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{"#FFFFFF" if tone else p["muted"]}">{_esc(_fit(foot_txt, max(60.0, card_w - 28), 13))}</text>'
            )

        in_row_last = (c_i == cols - 1) if r == 0 else (idx == n - 1)
        if not in_row_last and idx < n - 1:
            ax0 = x + card_w + 3.0
            ax1 = x + card_w + arrow_w - 3.0
            ay = y + card_h / 2.0
            out.append(f'<line x1="{ax0:.1f}" y1="{ay:.1f}" x2="{ax1 - 6:.1f}" y2="{ay:.1f}" stroke="{p["muted"]}" stroke-width="2"/>')
            out.append(f'<polygon points="{ax1:.1f},{ay:.1f} {ax1 - 8:.1f},{ay - 5:.1f} {ax1 - 8:.1f},{ay + 5:.1f}" fill="{p["muted"]}"/>')

    if two_rows and n > cols:
        y_mid_gap = top_y + card_h + row_gap / 2.0
        x_r1 = (cols - 1) * (card_w + arrow_w) + card_w / 2.0
        x_r2 = card_w / 2.0
        out.append(f'<line x1="{x_r1:.1f}" y1="{top_y + card_h:.1f}" x2="{x_r1:.1f}" y2="{y_mid_gap:.1f}" stroke="{p["muted"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
        out.append(f'<line x1="{x_r1:.1f}" y1="{y_mid_gap:.1f}" x2="{x_r2:.1f}" y2="{y_mid_gap:.1f}" stroke="{p["muted"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
        out.append(f'<line x1="{x_r2:.1f}" y1="{y_mid_gap:.1f}" x2="{x_r2:.1f}" y2="{top_y + card_h + row_gap - 6:.1f}" stroke="{p["muted"]}" stroke-width="1.8"/>')
        out.append(f'<polygon points="{x_r2:.1f},{top_y + card_h + row_gap:.1f} {x_r2 - 5:.1f},{top_y + card_h + row_gap - 8:.1f} {x_r2 + 5:.1f},{top_y + card_h + row_gap - 8:.1f}" fill="{p["muted"]}"/>')

    out.append("</svg>")
    return "\n".join(out), W, H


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
    col_span = (W - actor_w) / max(1, n_a - 1)
    actor_cx = {}
    actor_ids = []
    for i, a in enumerate(actors):
        if not isinstance(a, dict) or not a.get("id") or not a.get("label"):
            raise TemplateInputError(f"sequence_diagram.participants[{i}]: requires id and label")
        aid = str(a["id"])
        actor_ids.append(aid)
        actor_cx[aid] = actor_w / 2.0 + i * col_span

    row_h = 44.0 if len(messages) <= 6 else (38.0 if len(messages) <= 10 else 33.0)
    msg_top = top_y + actor_h + 26.0
    life_bot = msg_top + len(messages) * row_h + 16.0
    H = int(life_bot + 16)

    out = [_svg_header(W, H, p["font"])]
    if heading:
        out.append(f'<text x="0" y="24" font-size="16" font-weight="700" fill="{p["ink"]}">{_esc(heading)}</text>')

    for ph in (spec.get("phases") or []):
        if not isinstance(ph, dict):
            continue
        f_s = int(ph.get("from_step", 1)) - 1
        t_s = int(ph.get("to_step", len(messages))) - 1
        if 0 <= f_s <= t_s < len(messages):
            py0 = msg_top + f_s * row_h - 12.0
            py1 = msg_top + (t_s + 1) * row_h - 5.0
            out.append(f'<rect x="4" y="{py0:.1f}" width="{W - 8:.1f}" height="{py1 - py0:.1f}" rx="4" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1" stroke-dasharray="4,3"/>')
            if ph.get("label"):
                out.append(f'<rect x="4" y="{py0:.1f}" width="110" height="20" rx="3" fill="{p["border"]}"/>')
                out.append(f'<text x="12" y="{py0 + 14:.1f}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(str(ph["label"]), 96, 13))}</text>')

    for i, a in enumerate(actors):
        aid = str(a["id"])
        cx = actor_cx[aid]
        tone = a.get("tone")
        ac = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else p["ink"]
        out.append(f'<line x1="{cx:.1f}" y1="{top_y + actor_h:.1f}" x2="{cx:.1f}" y2="{life_bot:.1f}" stroke="{ac if tone else p["border"]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
        ax = cx - actor_w / 2.0
        out.append(f'<rect x="{ax:.1f}" y="{top_y:.1f}" width="{actor_w:.1f}" height="{actor_h:.1f}" rx="6" fill="{ac}"/>')
        a_icon = a.get("icon")
        role = str(a.get("role", "")).strip()
        if a_icon:
            out.append(_icon_tag(a_icon, ax + 18.0, top_y + actor_h / 2.0, 17.0, "#FFFFFF"))
        tx = cx + (10 if a_icon else 0)
        t_w = actor_w - (34 if a_icon else 16)
        a_fs = 14 if n_a >= 6 else 15
        out.append(f'<text x="{tx:.1f}" y="{top_y + (24 if role else 33):.1f}" text-anchor="middle" font-size="{a_fs}" font-weight="700" fill="#FFFFFF">{_esc(_fit(str(a["label"]), max(60.0, t_w), a_fs))}</text>')
        if role:
            out.append(f'<text x="{tx:.1f}" y="{top_y + 44:.1f}" text-anchor="middle" font-size="13" fill="#DCE6EE">{_esc(_fit(role, max(60.0, t_w), 13))}</text>')

    # Draw numbered interaction messages + activation bars
    for idx, msg in enumerate(messages):
        if not isinstance(msg, dict) or not msg.get("from") or not msg.get("to") or not msg.get("label"):
            raise TemplateInputError(f"sequence_diagram.messages[{idx}]: requires from, to, label")
        src, dst = str(msg["from"]), str(msg["to"])
        if src not in actor_cx or dst not in actor_cx:
            raise TemplateInputError(f"sequence_diagram.messages[{idx}]: unknown participant {src!r} or {dst!r}")
        y = msg_top + idx * row_h + row_h * 0.52
        kind = str(msg.get("kind", "sync")).lower()
        tone = msg.get("tone")
        mc = _tone_color(tone, p) if tone in {"focus", "recommend", "risk"} else (p["muted"] if kind == "return" else p["ink"])
        dash = ' stroke-dasharray="6,4"' if kind in {"return", "async"} else ""
        x1, x2 = actor_cx[src], actor_cx[dst]
        num = f"{idx + 1}"

        # Activation bar on receiver (or sender for self)
        out.append(f'<rect x="{x2 - 5:.1f}" y="{y - 12:.1f}" width="10" height="24" rx="2" fill="{_tone_fill(tone, p) if tone else "#E5ECF2"}" stroke="{mc}" stroke-width="1"/>')

        if src == dst or kind == "self":
            loop_w = 46.0
            out.append(f'<line x1="{x1 + 5:.1f}" y1="{y - 8:.1f}" x2="{x1 + loop_w:.1f}" y2="{y - 8:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<line x1="{x1 + loop_w:.1f}" y1="{y - 8:.1f}" x2="{x1 + loop_w:.1f}" y2="{y + 10:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<line x1="{x1 + loop_w:.1f}" y1="{y + 10:.1f}" x2="{x1 + 11:.1f}" y2="{y + 10:.1f}" stroke="{mc}" stroke-width="1.8"/>')
            out.append(f'<polygon points="{x1 + 5:.1f},{y + 10:.1f} {x1 + 13:.1f},{y + 5.5:.1f} {x1 + 13:.1f},{y + 14.5:.1f}" fill="{mc}"/>')
            out.append(f'<circle cx="{x1 + loop_w + 14:.1f}" cy="{y + 1:.1f}" r="9" fill="{mc}"/>')
            out.append(f'<text x="{x1 + loop_w + 14:.1f}" y="{y + 5:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{num}</text>')
            out.append(f'<text x="{x1 + loop_w + 28:.1f}" y="{y + 5:.1f}" font-size="13" font-weight="{"700" if tone else "600"}" fill="{mc}">{_esc(_fit(str(msg["label"]), 220, 13))}</text>')
        else:
            going_right = x2 > x1
            sx = x1 + (5.0 if going_right else -5.0)
            ex = x2 + (-5.0 if going_right else 5.0)
            tip_back = ex + (-9.0 if going_right else 9.0)
            out.append(f'<line x1="{sx:.1f}" y1="{y:.1f}" x2="{tip_back:.1f}" y2="{y:.1f}" stroke="{mc}" stroke-width="{"2.2" if tone else "1.8"}"{dash}/>')
            out.append(f'<polygon points="{ex:.1f},{y:.1f} {tip_back:.1f},{y - 5:.1f} {tip_back:.1f},{y + 5:.1f}" fill="{mc}"/>')
            # Number badge + message label centered above arrow
            mid_x = (sx + ex) / 2.0
            span_w = abs(ex - sx) - 26.0
            lbl = _fit(str(msg["label"]), max(80.0, span_w), 13)
            out.append(f'<circle cx="{sx + (14 if going_right else -14):.1f}" cy="{y - 12:.1f}" r="8.5" fill="{mc}"/>')
            out.append(f'<text x="{sx + (14 if going_right else -14):.1f}" y="{y - 8:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{num}</text>')
            out.append(f'<text x="{mid_x:.1f}" y="{y - 8:.1f}" text-anchor="middle" font-size="13" font-weight="{"700" if tone else "600"}" fill="{mc}">{_esc(lbl)}</text>')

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
