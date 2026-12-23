"""Prism Glacier Morphological Diagram Engine (Direction B: Sunlit Blue-Ice Core).

Reconstructs 6 classic presentation archetypes from first principles when the
``prism_glacier`` skin (``style_archetype == "faceted_architectural"``) is active,
or whenever an explicit ``prism_*`` variant is requested:

  1. ``prism_card_grid_svg``        (card_grid, 4 items)      -> 冰原裂隙 · 放射四棱片
  2. ``prism_refracted_stages_svg`` (step_sequence/chevron)   -> 冰川折光带 · 渐展放射切面
  3. ``prism_glacial_house_svg``    (house_pillars, 2..4)     -> 冰山棱冠 · 顶点放射扶壁晶体
  4. ``prism_fork_paths_svg``       (fork_paths, 2 paths)     -> 非对称斜切晶棱 · 光学折射双路径
  5. ``prism_onion_layers_svg``     (onion_layers, 3..4)      -> 正六棱晶层 · 同心穿透架构
  6. ``prism_diamond_matrix_svg``   (value_matrix, 2x2)       -> 45° 旋正菱晶矩阵

Optical & Geometric Design Laws (User-Locked Direction B):
  - **Slow Global Chromatic Field**: Every crystal facet samples ONE continuous
    cool optical dispersion spectrum (213° sunlit cobalt #245796 -> 208° cerulean
    #357BB8 -> 201° refractive blue-ice #55AAD9 -> 195° prism ice-aqua #8DD3EE ->
    #DCF3FC) with only gentle +-4-8% facet-angle light shimmer across specular ridges.
    Zero pitch-black navy slabs (#0A1C3C) and zero harsh single-facet cliff jumps.
  - **Unified Material Hierarchy**: 1 focal blade + crystal core anchor carries
    luminous sunlit blue-ice (#235894 -> #5AA8DC) with crisp white typography;
    sibling blades carry sunlit ice-field frost (#EDF7FE -> #FFFFFF) with deep
    fjord ink (#102A4C).
  - **Geometric Tension Law**: Never use upright flat-bottom isosceles triangles
    or 0° flat rectangle grids. Regular mineral-symmetry polygons (45° rotated
    square ◇, pointy-top hexagon ⬡, octagon ⯃) serve strictly as focal crystal
    nuclei / concentric crystal rings with off-center internal facet hubs, paired
    with asymmetric cleaved outer blades and ridge-free inscribed text safe zones.
  - **100% Native DrawingML**: Pure Python standard library SVG `<polygon>` +
    `<linearGradient>` + `<line>` + `<text>`, lowered strictly via ``canvas_svg``
    with ``fallback="reject"`` (0 raster, 0 svgBlip).
"""
from __future__ import annotations

import math
from typing import Any

from presentation_ui_diagrams import _Svg, wrap

# Calibrated Deep Polar-Sea -> Refractive Blue-Ice -> Sunlit Frost Spectrum:
# Combines unmistakable Deep Polar Sea focal authority (#0B1F42) for instant 0.3s
# executive gaze anchoring with a slow 6-stop cool-spectrum optical dispersion
# (218° -> 214° -> 209° -> 202° -> 197° -> 195°) — ZERO harsh single-facet cliffs!
SPECTRUM_BLUE_ICE: list[tuple[float, str]] = [
    (0.00, "#0B1F42"),  # 218° Deep Polar Sea (unmistakable executive saliency anchor!)
    (0.22, "#143E78"),  # 214° Abyssal Royal Glacier
    (0.46, "#2268AD"),  # 209° Luminous Cobalt Blue-Ice
    (0.68, "#3E97D3"),  # 202° Refractive Glacier Cerulean
    (0.86, "#7AC5EC"),  # 197° Prism Ice-Aqua Mist
    (1.00, "#DCF3FC"),  # 195° Sunlit Glacial Frost
]

FOCAL_BLADE_STOPS = [("0%", "#0C2146"), ("34%", "#14407C"), ("70%", "#2168AD"), ("100%", "#378ECC")]
FOCAL_BEVEL_STOPS = [("0%", "#459ED8"), ("54%", "#7AC6EC"), ("100%", "#BCEBFB")]
FROST_GLASS_FILL = "#0B1D3D"
FROST_GLASS_OPACITY = 0.66
INK_DEEP = "#0C1E3C"
INK_BODY = "#38526D"
INK_ACCENT = "#165798"
INK_MUTED = "#5D758D"
RISK_CORAL = "#D45360"
RISK_INK = "#C43643"


def _hex_to_rgb(h: str) -> tuple[float, float, float]:
    s = h.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(r)))),
        max(0, min(255, int(round(g)))),
        max(0, min(255, int(round(b)))),
    )


def sample_blue_ice(t: float, *, lift: float = 0.0) -> str:
    """Smoothstep sampling along Direction B's cool chromatic glacier spectrum."""
    t = max(0.0, min(1.0, t))
    stops = SPECTRUM_BLUE_ICE
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1 or i == len(stops) - 2:
            u = 0.0 if t1 <= t0 else max(0.0, min(1.0, (t - t0) / (t1 - t0)))
            u = u * u * (3.0 - 2.0 * u)
            r0, g0, b0 = _hex_to_rgb(c0)
            r1, g1, b1 = _hex_to_rgb(c1)
            r = r0 + (r1 - r0) * u
            g = g0 + (g1 - g0) * u
            b = b0 + (b1 - b0) * u
            if lift > 0.0:
                r += (255.0 - r) * lift
                g += (255.0 - g) * lift
                b += (255.0 - b) * lift
            elif lift < 0.0:
                f = 1.0 + lift
                r *= f
                g *= f
                b *= f
            return _rgb_to_hex(r, g, b)
    return stops[-1][1]


def _field_t(x: float, y: float, W: float, H: float) -> float:
    return max(0.0, min(1.0, 0.62 * (x / max(1.0, W)) + 0.38 * (y / max(1.0, H))))


def _facet_field_grad(
    svg: _Svg,
    coords: list[tuple[float, float]],
    W: float,
    H: float,
    *,
    lift: float = 0.0,
    tag: str = "fg",
    t_scale: float = 1.12,
    t_bias: float = -0.03,
) -> tuple[str, str]:
    """Sample a slow, continuous gradient for one crystal facet from the full-canvas light field."""
    projs = [_field_t(x, y, W, H) * t_scale + t_bias for x, y in coords]
    t0 = min(projs)
    t1 = max(projs)
    tm = 0.5 * (t0 + t1)
    c0 = sample_blue_ice(t0, lift=lift)
    cm = sample_blue_ice(tm, lift=lift)
    c1 = sample_blue_ice(t1, lift=lift)
    gid = svg.linear_gradient([("0%", c0), ("50%", cm), ("100%", c1)], x1=0, y1=0, x2=1, y2=1, tag=tag)
    return gid, cm


def _facet_bbox_grad(
    svg: _Svg,
    coords: list[tuple[float, float]],
    bbox: tuple[float, float, float, float],
    *,
    t_lo: float = 0.02,
    t_hi: float = 0.88,
    lift: float = 0.0,
    tag: str = "bg",
) -> tuple[str, str]:
    """Sample a continuous Direction B gradient across a local multi-facet structure's bounding box."""
    x0, y0, x1, y1 = bbox
    dx = max(1.0, x1 - x0)
    dy = max(1.0, y1 - y0)
    us = [max(0.0, min(1.0, 0.68 * ((x - x0) / dx) + 0.32 * ((y - y0) / dy))) for x, y in coords]
    t0 = t_lo + min(us) * (t_hi - t_lo)
    t1 = t_lo + max(us) * (t_hi - t_lo)
    tm = 0.5 * (t0 + t1)
    c0 = sample_blue_ice(t0, lift=lift)
    cm = sample_blue_ice(tm, lift=lift)
    c1 = sample_blue_ice(t1, lift=lift)
    gid = svg.linear_gradient([("0%", c0), ("50%", cm), ("100%", c1)], x1=0, y1=0, x2=1, y2=1, tag=tag)
    return gid, cm


def _pts(coords: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)


def _poly(
    svg: _Svg,
    coords: list[tuple[float, float]],
    fill: str,
    *,
    stroke: str = "none",
    sw: float = 0.0,
    fill_opacity: float | None = None,
    stroke_opacity: float | None = None,
    tag: str = "pl",
) -> None:
    attrs = [f'id="{svg._id(tag)}"', f'points="{_pts(coords)}"', f'fill="{fill}"']
    if fill_opacity is not None and fill_opacity < 0.999:
        attrs.append(f'fill-opacity="{fill_opacity:.2f}"')
    if stroke and stroke != "none":
        attrs.append(f'stroke="{stroke}"')
        attrs.append(f'stroke-width="{sw:.2f}"')
        attrs.append('stroke-linejoin="round"')
        if stroke_opacity is not None and stroke_opacity < 0.999:
            attrs.append(f'stroke-opacity="{stroke_opacity:.2f}"')
    else:
        attrs.append('stroke="none"')
    svg.parts.append(f"<polygon {' '.join(attrs)}/>")
    for _, y in coords:
        svg._grow(y)


def _reg_poly(cx: float, cy: float, r: float, sides: int, start_deg: float = -90.0) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(math.radians(start_deg + i * 360.0 / sides)),
         cy + r * math.sin(math.radians(start_deg + i * 360.0 / sides)))
        for i in range(sides)
    ]


def _safe_wrap(text: str, size: float, max_w: float, max_lines: int, tag: str, *, bold: bool = False) -> list[str]:
    clean = " ".join(str(text or "").split())
    if not clean:
        return []
    try:
        return wrap(clean, size, max(60.0, max_w), max_lines, tag, bold=bold)
    except Exception:
        # Graceful ellipsis clamp so arbitrary long copy never crashes a skin switch
        est_chars = max(4, int(max_w / max(7.0, size * (0.98 if any(ord(c) > 127 for c in clean) else 0.56))))
        out: list[str] = []
        rem = clean
        for li in range(max_lines):
            if len(rem) <= est_chars:
                out.append(rem)
                break
            if li == max_lines - 1:
                out.append(rem[: max(2, est_chars - 1)].rstrip() + "…")
            else:
                out.append(rem[:est_chars].rstrip())
                rem = rem[est_chars:].lstrip()
        return out


def _multiline(
    svg: _Svg,
    x: float,
    y: float,
    text: str,
    size: float,
    max_w: float,
    max_lines: int,
    fill: str,
    *,
    bold: bool = False,
    anchor: str = "start",
    step: float | None = None,
    tag: str = "t",
) -> float:
    lines = _safe_wrap(text, size, max_w, max_lines, tag, bold=bold)
    dy = step if step is not None else size * 1.38
    cur = y
    for ln in lines:
        svg.text(x, cur, ln, size, fill, bold=bold, anchor=anchor, tag=tag)
        cur += dy
    return cur


def _finalize_prism_svg(svg: _Svg, H: float, variant_attr: str, variant_val: str) -> tuple[str, int, int]:
    svg._grow(H)
    markup, w, h = svg.markup(bottom_pad=0)
    markup = markup.replace(
        "<svg ",
        f'<svg data-htr-skin-applied="1" data-htr-prism-skin="blue_ice_b" {variant_attr}="{variant_val}" ',
        1,
    )
    return markup, int(round(w)), int(round(h))


def _runs_to_str(val: Any) -> str:
    if isinstance(val, list):
        return "".join(str(r.get("text", "") if isinstance(r, dict) else r) for r in val).strip()
    return str(val or "").strip()


def _item_body_text(item: dict[str, Any]) -> str:
    body = _runs_to_str(item.get("runs")) if "runs" in item else str(item.get("detail") or item.get("body") or "").strip()
    pts = item.get("points") or item.get("items")
    if isinstance(pts, list) and pts:
        joined = "；".join(str(p).strip() for p in pts if str(p).strip())
        if body and joined:
            return f"{body} {joined}"
        return body or joined
    return body


# ============================================================================
# 1. card_grid (4 items) -> 「冰原裂隙 · 放射四棱片」
# ============================================================================
def prism_card_grid_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "card_grid") -> tuple[str, int, int]:
    """4 asymmetric radiating crystal blades around an 8-facet Direction B Blue-Ice Glacial Core."""
    raw_items = spec.get("items") if isinstance(spec.get("items"), list) else spec.get("cards")
    if not isinstance(raw_items, list) or len(raw_items) != 4:
        raise ValueError(f"{where}: prism_card_grid_svg requires exactly 4 items")
    W = float(max(920, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    sx = W / 1180.0
    sy = H / 470.0

    def S(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x * sx, y * sy) for x, y in pts]

    svg = _Svg(W, str(spec.get("_prefix") or "pg4"))
    cx, cy = 572.0 * sx, 236.0 * sy

    # Ambient glacial light veins radiating from core
    for px, py in ((40.0, 12.0), (1145.0, 34.0), (1162.0, 446.0), (26.0, 452.0), (595.0, 6.0), (542.0, 466.0)):
        svg.ridge_line(cx, cy, px * sx, py * sy, "#C2E3F7", sw=0.85, opacity=0.46, tag="aray")

    # Translucent optical halo shards behind blades
    g_ha = svg.linear_gradient([("0%", "#70ACE2"), ("50%", "#9ADAF1"), ("100%", "#F5FBFF")], x1=0.8, y1=1, x2=0, y2=0, tag="hg")
    g_hb = svg.linear_gradient([("0%", "#6CC4E6"), ("55%", "#A9E4F5"), ("100%", "#F5FBFF")], x1=0.2, y1=0, x2=1, y2=1, tag="hg")
    for hpts, g in (
        ([(572.0, 236.0), (340.0, 14.0), (585.0, 32.0)], g_ha),
        ([(572.0, 236.0), (848.0, 444.0), (558.0, 456.0)], g_hb),
        ([(572.0, 236.0), (1152.0, 152.0), (1118.0, 316.0)], g_hb),
        ([(572.0, 236.0), (22.0, 188.0), (76.0, 314.0)], g_ha),
    ):
        _poly(svg, S(hpts), g, fill_opacity=0.20, tag="hsh")

    # Determine single focal shard (default index 0 if none explicitly highlighted)
    focal_idx = next(
        (i for i, it in enumerate(raw_items)
         if isinstance(it, dict) and (it.get("highlight") or str(it.get("tone") or "").lower() in {"focus", "accent", "recommend", "primary"})),
        0,
    )

    shard_geoms = [
        {   # 0: Top-Left wedge pointing bottom-right into core
            "outer": [(22.0, 26.0), (492.0, 14.0), (542.0, 186.0), (434.0, 214.0), (16.0, 206.0)],
            "bevel": [(374.0, 17.0), (492.0, 14.0), (542.0, 186.0), (434.0, 214.0)],
            "ridge": ((374.0, 17.0), (434.0, 214.0)),
            "accent_edge": ((492.0, 14.0), (542.0, 186.0)),
            "tx": 44.0, "ty": 54.0, "tw": 322.0,
        },
        {   # 1: Top-Right wedge pointing bottom-left into core
            "outer": [(614.0, 174.0), (694.0, 22.0), (1158.0, 18.0), (1134.0, 212.0), (702.0, 218.0)],
            "bevel": [(614.0, 174.0), (694.0, 22.0), (764.0, 22.0), (702.0, 218.0)],
            "ridge": ((764.0, 22.0), (702.0, 218.0)),
            "accent_edge": ((614.0, 174.0), (694.0, 22.0)),
            "tx": 768.0, "ty": 52.0, "tw": 336.0,
        },
        {   # 2: Bottom-Left wedge pointing top-right into core
            "outer": [(42.0, 254.0), (476.0, 250.0), (534.0, 286.0), (448.0, 454.0), (16.0, 444.0)],
            "bevel": [(404.0, 250.0), (476.0, 250.0), (534.0, 286.0), (448.0, 454.0)],
            "ridge": ((404.0, 250.0), (448.0, 454.0)),
            "accent_edge": ((476.0, 250.0), (534.0, 286.0)),
            "tx": 52.0, "ty": 288.0, "tw": 334.0,
        },
        {   # 3: Bottom-Right wedge pointing top-left into core
            "outer": [(618.0, 282.0), (724.0, 252.0), (1162.0, 260.0), (1142.0, 454.0), (674.0, 448.0)],
            "bevel": [(618.0, 282.0), (724.0, 252.0), (776.0, 254.0), (674.0, 448.0)],
            "ridge": ((776.0, 254.0), (674.0, 448.0)),
            "accent_edge": ((618.0, 282.0), (724.0, 252.0)),
            "tx": 768.0, "ty": 288.0, "tw": 338.0,
        },
    ]

    for idx, (item, gm) in enumerate(zip(raw_items, shard_geoms)):
        is_focal = (idx == focal_idx)
        tone = str(item.get("tone") or "").strip().lower()
        is_risk = tone in {"risk", "danger", "negative"} and not is_focal
        outer = S(gm["outer"])
        bevel = S(gm["bevel"])
        r0, r1 = S([gm["ridge"][0], gm["ridge"][1]])
        ae0, ae1 = S([gm["accent_edge"][0], gm["accent_edge"][1]])

        if is_focal:
            g_main = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"fg{idx}")
            g_bev = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"fb{idx}")
            _poly(svg, outer, g_main, stroke="#75C2EC", sw=1.35, tag=f"sh{idx}")
            _poly(svg, bevel, g_bev, fill_opacity=0.50, tag=f"shb{idx}")
            svg.ridge_line(r0[0], r0[1], r1[0], r1[1], "#FFFFFF", sw=1.0, opacity=0.78, tag=f"shr{idx}")
            k_col, t_col, b_col = "#C7ECFF", "#FFFFFF", "#EDF8FF"
        else:
            g_bg = svg.linear_gradient([("0%", "#EDF7FE"), ("52%", "#F8FCFF"), ("100%", "#FFFFFF")], x1=0, y1=1, x2=1, y2=0, tag=f"sg{idx}")
            bev_stops = [("0%", "#E2838E"), ("100%", "#FCE8EA")] if is_risk else [("0%", "#66BAE6"), ("60%", "#A8DFF5"), ("100%", "#E5F6FD")]
            g_bev = svg.linear_gradient(bev_stops, x1=0, y1=1, x2=1, y2=0, tag=f"sb{idx}")
            _poly(svg, outer, g_bg, stroke=RISK_CORAL if is_risk else "#95C8E9", sw=1.15, tag=f"sh{idx}")
            _poly(svg, bevel, g_bev, fill_opacity=0.36, tag=f"shb{idx}")
            svg.ridge_line(r0[0], r0[1], r1[0], r1[1], "#FFFFFF", sw=1.0, opacity=0.80, tag=f"shr{idx}")
            svg.ridge_line(ae0[0], ae0[1], ae1[0], ae1[1], RISK_CORAL if is_risk else "#59AEE0", sw=1.55, opacity=0.86, tag=f"sha{idx}")
            k_col = RISK_INK if is_risk else INK_ACCENT
            t_col, b_col = INK_DEEP, INK_BODY

        tx, ty, tw = gm["tx"] * sx, gm["ty"] * sy, gm["tw"] * sx
        badge = str(item.get("badge") or item.get("tag") or "").strip()
        metric = str(item.get("metric") or "").strip()
        meta_parts = [f"0{idx + 1}"]
        if badge:
            meta_parts.append(badge)
        if metric:
            meta_parts.append(metric)
        meta_line = " · ".join(meta_parts)

        svg.text(tx, ty, _safe_wrap(meta_line, 13.5, tw, 1, f"k{idx}", bold=True)[0], 13.5, k_col, bold=True, tag=f"k{idx}")
        t_next = _multiline(svg, tx, ty + 29.0 * sy, str(item.get("title") or ""), 17.5, tw, 2, t_col, bold=True, step=23.0 * sy, tag=f"t{idx}")
        body_txt = _item_body_text(item)
        if body_txt:
            _multiline(svg, tx, t_next + 8.0 * sy, body_txt, 14.0, tw, 3, b_col, step=20.0 * sy, tag=f"d{idx}")

    # Central 8-Facet Deep Polar-Sea -> Blue-Ice Glacial Core (slow continuous wrap, strong focal depth!)
    core_hub = (582.0 * sx, 244.0 * sy)
    hull_raw = [
        (566.0, 148.0), (636.0, 168.0), (666.0, 224.0), (642.0, 294.0),
        (580.0, 326.0), (506.0, 296.0), (478.0, 232.0), (502.0, 166.0),
    ]
    hull = S(hull_raw)
    outer_ring = [(cx + (px - cx) * 1.18, cy + (py - cy) * 1.18) for px, py in hull]
    _poly(svg, outer_ring, "#46A0D8", fill_opacity=0.13, stroke="#88C8EE", sw=0.9, stroke_opacity=0.52, tag="cring")

    core_box = (478.0 * sx, 148.0 * sy, 666.0 * sx, 326.0 * sy)
    lifts = [-0.04, +0.02, +0.09, +0.16, +0.10, +0.03, -0.04, -0.02]
    for i in range(len(hull)):
        p_cur = hull[i]
        p_nxt = hull[(i + 1) % len(hull)]
        gid, seam_c = _facet_bbox_grad(svg, [core_hub, p_cur, p_nxt], core_box, t_lo=0.04, t_hi=0.80, lift=lifts[i], tag="cfg")
        _poly(svg, [core_hub, p_cur, p_nxt], gid, stroke=seam_c, sw=0.45, tag="cfac")
    for i, p_cur in enumerate(hull):
        p_nxt = hull[(i + 1) % len(hull)]
        svg.ridge_line(core_hub[0], core_hub[1], p_cur[0], p_cur[1], "#FFFFFF", sw=0.95, opacity=0.72, tag="crdg")
        svg.ridge_line(p_cur[0], p_cur[1], p_nxt[0], p_nxt[1], "#F2FAFF", sw=1.15, opacity=0.86, tag="crim")

    inner_badge = [(cx + (px - cx) * 0.64, cy + (py - cy) * 0.58) for px, py in hull]
    _poly(svg, inner_badge, FROST_GLASS_FILL, fill_opacity=FROST_GLASS_OPACITY, stroke="#CBEBFF", sw=0.95, stroke_opacity=0.82, tag="cglass")
    core_title = str(spec.get("core_title") or spec.get("heading") or "核心底座").strip()
    core_sub = str(spec.get("core_subtitle") or "").strip()
    if core_sub:
        svg.text(cx, cy - 10.0 * sy, _safe_wrap(core_title, 15.5, 118.0 * sx, 1, "ct", bold=True)[0], 15.5, "#FFFFFF", bold=True, anchor="middle", tag="ct")
        svg.text(cx, cy + 12.0 * sy, _safe_wrap(core_sub, 13.5, 118.0 * sx, 1, "cs", bold=True)[0], 13.5, "#D4F0FF", bold=True, anchor="middle", tag="cs")
    else:
        clines = _safe_wrap(core_title, 15.0, 112.0 * sx, 2, "ct", bold=True)
        cy0 = cy - (len(clines) - 1) * 10.0 * sy
        for li, ln in enumerate(clines):
            svg.text(cx, cy0 + li * 20.0 * sy, ln, 15.0, "#FFFFFF", bold=True, anchor="middle", tag="ct")

    return _finalize_prism_svg(svg, H, "data-htr-card-variant", "prism_radial_shards")


# ============================================================================
# 2. step_sequence / chevron_flow (3..5 stages) -> 「冰川折光带 · 渐展放射切面」
# ============================================================================
def prism_refracted_stages_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "step_sequence") -> tuple[str, int, int]:
    """3..5 progressively expanding sheared prism shards along an upward refracted beam."""
    raw = spec.get("steps") if isinstance(spec.get("steps"), list) else spec.get("stages")
    if not isinstance(raw, list) or not 3 <= len(raw) <= 5:
        raise ValueError(f"{where}: prism_refracted_stages_svg requires 3..5 steps/stages")
    n = len(raw)
    W = float(max(840, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    svg = _Svg(W, str(spec.get("_prefix") or "prb"))

    # Subtle radial dispersion fan from lower-left light source
    ox, oy = -110.0, H + 12.0
    for ty in (14.0, H * 0.34, H * 0.68, H - 12.0):
        svg.ridge_line(ox, oy, W, ty, "#C2E3F7", sw=0.85, opacity=0.45, tag="bray")
    g_fan = svg.linear_gradient([("0%", "#245796"), ("52%", "#55AAD9"), ("100%", "#F0F8FF")], x1=0, y1=1, x2=1, y2=0, tag="fg")
    _poly(svg, [(14.0, H * 0.84), (W - 14.0, 20.0), (W - 14.0, H - 24.0), (14.0, H - 34.0)], g_fan, fill_opacity=0.07, tag="fan")

    focal_idx = next(
        (i for i, st in enumerate(raw)
         if isinstance(st, dict) and (st.get("highlight") or str(st.get("tone") or "").lower() in {"focus", "recommend", "accent"})),
        (n - 2 if n >= 4 else n - 1),
    )

    margin_x = 16.0
    gap = 18.0
    usable_w = W - 2 * margin_x - gap * (n - 1)
    seg_w = usable_w / n
    shear = min(46.0, seg_w * 0.16)
    bevel_w = min(56.0, seg_w * 0.21)

    def top_y_at(x: float) -> float:
        u = max(0.0, min(1.0, (x - margin_x) / max(1.0, W - 2 * margin_x)))
        return 216.0 - u * 198.0

    def bot_y_at(x: float) -> float:
        u = max(0.0, min(1.0, (x - margin_x) / max(1.0, W - 2 * margin_x)))
        return (H - 34.0) - u * 24.0

    for i, st in enumerate(raw):
        is_focal = (i == focal_idx)
        tone = str(st.get("tone") or "").strip().lower()
        is_risk = tone in {"risk", "danger", "negative"} and not is_focal

        x_tl = margin_x + i * (seg_w + gap) + (shear * 0.45 if i > 0 else 0.0)
        x_tr = margin_x + (i + 1) * seg_w + i * gap + (shear * 0.45 if i < n - 1 else 0.0)
        x_bl = margin_x + i * (seg_w + gap) - (shear * 0.45 if i > 0 else 0.0)
        x_br = margin_x + (i + 1) * seg_w + i * gap - (shear * 0.45 if i < n - 1 else 0.0)
        x_bl = max(margin_x, x_bl)
        x_tr = min(W - margin_x, x_tr)
        x_br = min(W - margin_x - 8.0, x_br)

        p0 = (x_tl, top_y_at(x_tl))
        p1 = (x_tr, top_y_at(x_tr))
        p2 = (x_br, bot_y_at(x_br))
        p3 = (x_bl, bot_y_at(x_bl))

        bx_top = p1[0] - bevel_w
        bx_bot = p2[0] - bevel_w * 0.88
        b0 = (bx_top, top_y_at(bx_top))
        b3 = (bx_bot, bot_y_at(bx_bot))
        bevel = [b0, p1, p2, b3]

        if is_focal:
            g_bg = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=1, x2=1, y2=0, tag=f"stg{i}")
            g_bv = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"sbv{i}")
            _poly(svg, [p0, p1, p2, p3], g_bg, stroke="#7AC6EE", sw=1.4, tag=f"sh{i}")
            _poly(svg, bevel, g_bv, fill_opacity=0.48, tag=f"sb{i}")
            svg.ridge_line(p0[0], p0[1], p1[0], p1[1], "#FFFFFF", sw=2.0, opacity=0.90, tag=f"sc{i}")
            svg.ridge_line(b0[0], b0[1], b3[0], b3[1], "#EDF8FF", sw=0.95, opacity=0.78, tag=f"sr{i}")
            k_col, t_col, m_col, d_col = "#C7ECFF", "#FFFFFF", "#D8F2FF", "#EDF8FF"
        else:
            bg0 = "#F4FAFE" if i % 2 == 0 else "#ECF6FE"
            g_bg = svg.linear_gradient([("0%", bg0), ("100%", "#FFFFFF")], x1=0, y1=1, x2=1, y2=0, tag=f"stg{i}")
            bv_s = [("0%", "#E2838E"), ("100%", "#FCE8EA")] if is_risk else [("0%", "#66BAE6"), ("60%", "#A8DFF5"), ("100%", "#E8F6FE")]
            g_bv = svg.linear_gradient(bv_s, x1=0, y1=0, x2=1, y2=1, tag=f"sbv{i}")
            _poly(svg, [p0, p1, p2, p3], g_bg, stroke=RISK_CORAL if is_risk else "#92C5E7", sw=1.1, tag=f"sh{i}")
            _poly(svg, bevel, g_bv, fill_opacity=0.34, tag=f"sb{i}")
            svg.ridge_line(p0[0], p0[1], p1[0], p1[1], RISK_CORAL if is_risk else "#4A9FD6", sw=1.6, opacity=0.86, tag=f"sc{i}")
            svg.ridge_line(b0[0], b0[1], b3[0], b3[1], "#FFFFFF", sw=0.95, opacity=0.80, tag=f"sr{i}")
            k_col = RISK_INK if is_risk else INK_ACCENT
            t_col, m_col, d_col = INK_DEEP, (RISK_INK if is_risk else INK_ACCENT), INK_BODY

        # Strict ridge-free inscribed text safe corridor (always left of min(b0[0], b3[0]) - 14)
        tx = x_tl + 14.0
        safe_right = min(b0[0], b3[0]) - 14.0
        tw = max(110.0, safe_right - tx)
        ty = p0[1] + 34.0

        badge = str(st.get("badge") or st.get("tag") or "").strip()
        kicker = f"0{i + 1} · {badge}" if badge else f"STAGE 0{i + 1}"
        svg.text(tx, ty, _safe_wrap(kicker, 13.5, tw, 1, f"k{i}", bold=True)[0], 13.5, k_col, bold=True, tag=f"k{i}")
        cur_y = _multiline(svg, tx, ty + 28.0, str(st.get("title") or ""), 17.5 if n <= 4 else 16.0, tw, 2, t_col, bold=True, step=22.0, tag=f"t{i}")

        metric = str(st.get("metric") or st.get("subtitle") or st.get("footer") or "").strip()
        if metric:
            cur_y = _multiline(svg, tx, cur_y + 8.0, metric, 17.5 if n <= 4 else 15.5, tw, 1, m_col, bold=True, step=22.0, tag=f"m{i}")

        body_txt = _item_body_text(st)
        if body_txt:
            _multiline(svg, tx, cur_y + 8.0, body_txt, 13.5, tw, 3, d_col, step=19.5, tag=f"d{i}")

    svg.ridge_line(margin_x, H - 24.0, W - margin_x, H - 46.0, "#4BA4DA", sw=1.8, opacity=0.65, tag="base")
    return _finalize_prism_svg(svg, H, "data-htr-flow-variant", "prism_refracted_beam")


# ============================================================================
# 3. house_pillars (2..4 pillars, no side_rail) -> 「冰山棱冠 · 顶点放射扶壁晶体」
# ============================================================================
def prism_glacial_house_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "house_pillars") -> tuple[str, int, int]:
    """Asymmetric 7-facet twin-peak glacial crown + flared crystal buttresses + fractured bedrock."""
    roof = spec.get("roof") or {}
    pillars = spec.get("pillars") or []
    foundation = spec.get("foundation") or {}
    if not isinstance(pillars, list) or not 2 <= len(pillars) <= 4:
        raise ValueError(f"{where}: prism_glacial_house_svg requires 2..4 pillars")
    n = len(pillars)
    W = float(max(840, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    sx = W / 1180.0
    sy = H / 470.0

    def S(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x * sx, y * sy) for x, y in pts]

    svg = _Svg(W, str(spec.get("_prefix") or "pgh"))
    apex = (552.0 * sx, 12.0 * sy)

    # Radiant sky fracture rays descending from glacial apex
    for ex in (36.0, 392.0, 776.0, 1142.0):
        svg.ridge_line(apex[0], apex[1], ex * sx, 456.0 * sy, "#C2E2F6", sw=0.85, opacity=0.50, tag="aray")

    # --- Layer 1: Asymmetric Twin-Peak Glacial Crown (continuous Direction B field, calm center plane!) ---
    sub_peak = (824.0 * sx, 46.0 * sy)
    l_shoulder = (358.0 * sx, 57.6 * sy)
    l_eave = (76.0 * sx, 122.0 * sy)
    r_eave = (1112.0 * sx, 122.0 * sy)
    m1 = (288.0 * sx, 122.0 * sy)
    m2 = (824.0 * sx, 122.0 * sy)
    m3 = (974.0 * sx, 122.0 * sy)
    r_slope_mid = (956.0 * sx, 81.0 * sy)
    roof_box = (l_eave[0], apex[1], r_eave[0], l_eave[1])

    roof_facets = [
        ([l_eave, l_shoulder, m1], -0.05),
        ([m1, l_shoulder, apex, sub_peak, m2], 0.00),
        ([sub_peak, r_slope_mid, m2], +0.06),
        ([r_slope_mid, m3, m2], +0.14),
        ([r_slope_mid, r_eave, m3], +0.24),
    ]
    for fpts, lift in roof_facets:
        gid, seam_c = _facet_bbox_grad(svg, fpts, roof_box, t_lo=0.00, t_hi=0.92, lift=lift, tag="pg")
        _poly(svg, fpts, gid, stroke=seam_c, sw=0.45, tag="pk")
    _poly(svg, [l_shoulder, apex, (470.0 * sx, 42.0 * sy)], "#5BB3E4", fill_opacity=0.24, tag="pk")

    for a, b in (
        (l_eave, apex), (l_shoulder, m1), (apex, sub_peak),
        (sub_peak, m2), (sub_peak, r_eave), (r_slope_mid, m2), (r_slope_mid, m3),
    ):
        svg.ridge_line(a[0], a[1], b[0], b[1], "#EDF8FF", sw=1.05, opacity=0.76, tag="pkrdg")
    svg.ridge_line(l_eave[0], l_eave[1], r_eave[0], r_eave[1], "#A2D8F9", sw=2.0, opacity=0.88, tag="pkeave")

    r_title = str(roof.get("title") or "").strip()
    r_sub = str(roof.get("subtitle") or "").strip()
    svg.text(566.0 * sx, (72.0 if r_sub else 84.0) * sy, _safe_wrap(r_title, 20.0, 480.0 * sx, 1, "pkt", bold=True)[0], 20.0, "#FFFFFF", bold=True, anchor="middle", tag="pkt")
    if r_sub:
        svg.text(566.0 * sx, 100.0 * sy, _safe_wrap(r_sub, 13.5, 490.0 * sx, 1, "pks")[0], 13.5, "#DFF2FF", anchor="middle", tag="pks")

    # Optional sleek frosted beam strip
    beam = spec.get("beam")
    pil_top = 140.0 * sy
    if beam:
        btxt = beam["title"] if isinstance(beam, dict) else str(beam)
        bh = 30.0 * sy
        bpts = S([(72.0, 134.0), (1114.0, 134.0), (1122.0, 164.0), (64.0, 164.0)])
        _poly(svg, bpts, "#EDF7FE", stroke="#8CC2E6", sw=1.0, tag="beam")
        svg.text(W / 2.0, 149.0 * sy, _safe_wrap(btxt, 14.0, W * 0.78, 1, "bt", bold=True)[0], 14.0, INK_DEEP, bold=True, anchor="middle", tag="bt")
        pil_top = 176.0 * sy

    pil_bot = 366.0 * sy
    focal_idx = next(
        (i for i, p in enumerate(pillars)
         if isinstance(p, dict) and (p.get("highlight") or str(p.get("tone") or "").lower() in {"focus", "accent", "recommend"})),
        (1 if n == 3 else 0),
    )

    # Compute n dynamically flared crystal buttresses aligned with outer alpine slope
    top_l, top_r = 76.0 * sx, 1106.0 * sx
    bot_l, bot_r = 24.0 * sx, 1156.0 * sx
    gap = 20.0 * sx
    top_w = (top_r - top_l - gap * (n - 1)) / n
    bot_w = (bot_r - bot_l - gap * (n - 1)) / n

    for i, pil in enumerate(pillars):
        is_focal = (i == focal_idx)
        tl = top_l + i * (top_w + gap)
        tr = tl + top_w
        bl = bot_l + i * (bot_w + gap)
        br = bl + bot_w
        pts = [(tl, pil_top), (tr, pil_top), (br, pil_bot), (bl, pil_bot)]
        bev_w = min(44.0 * sx, top_w * 0.14)

        if is_focal:
            bevel = [(tr - bev_w, pil_top), (tr, pil_top), (br, pil_bot), (br - bev_w, pil_bot)]
            g_b2 = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"b{i}g")
            g_bf = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"b{i}f")
            _poly(svg, pts, g_b2, stroke="#7AC6EE", sw=1.35, tag=f"but{i}")
            _poly(svg, bevel, g_bf, fill_opacity=0.46, tag=f"but{i}f")
            svg.ridge_line(tr - bev_w, pil_top, br - bev_w, pil_bot, "#EDF8FF", sw=1.0, opacity=0.78, tag=f"b{i}r")
            svg.ridge_line(tl, pil_top, tr, pil_top, "#B8E4FF", sw=2.0, opacity=0.86, tag=f"b{i}t")
            safe_l = max(tl, bl) + 18.0 * sx
            safe_r = min(tr - bev_w, br - bev_w) - 14.0 * sx
            k_col, t_col, sep_col, i_col = "#C7ECFF", "#FFFFFF", "#94D4F6", "#EDF8FF"
        else:
            on_left = (i < focal_idx)
            bevel = (
                [(tl, pil_top), (tl + bev_w, pil_top), (bl + bev_w, pil_bot), (bl, pil_bot)]
                if on_left else
                [(tr - bev_w, pil_top), (tr, pil_top), (br, pil_bot), (br - bev_w, pil_bot)]
            )
            g_w = svg.linear_gradient([("0%", "#F4FAFE"), ("100%", "#FFFFFF")], x1=0, y1=0, x2=1, y2=1, tag=f"b{i}g")
            g_e = svg.linear_gradient([("0%", "#59AEE0"), ("60%", "#A8DFF5"), ("100%", "#E5F6FD")], x1=0, y1=0, x2=0, y2=1, tag=f"b{i}e")
            _poly(svg, pts, g_w, stroke="#95C5E5", sw=1.1, tag=f"but{i}")
            _poly(svg, bevel, g_e, fill_opacity=0.34, tag=f"but{i}e")
            outer_a, outer_b = ((tl, pil_top), (bl, pil_bot)) if on_left else ((tr, pil_top), (br, pil_bot))
            svg.ridge_line(outer_a[0], outer_a[1], outer_b[0], outer_b[1], "#469CD6", sw=1.7, opacity=0.85, tag=f"b{i}r")
            safe_l = (max(tl, bl) + bev_w + 14.0 * sx) if on_left else (max(tl, bl) + 18.0 * sx)
            safe_r = (min(tr, br) - 16.0 * sx) if on_left else (min(tr, br) - bev_w - 14.0 * sx)
            k_col, t_col, sep_col, i_col = INK_ACCENT, INK_DEEP, "#CBE0F0", "#29445E"

        mid_x = (safe_l + safe_r) / 2.0
        safe_w = max(110.0, safe_r - safe_l)
        kicker = str(pil.get("badge") or pil.get("kicker") or (f"核心主攻" if is_focal else f"支柱 0{i + 1}")).strip()
        svg.text(mid_x, pil_top + 28.0 * sy, _safe_wrap(kicker, 13.5, safe_w, 1, f"b{i}k", bold=True)[0], 13.5, k_col, bold=True, anchor="middle", tag=f"b{i}k")
        t_end = _multiline(svg, mid_x, pil_top + 56.0 * sy, str(pil.get("title") or ""), 17.5 if n <= 3 else 16.0, safe_w, 2, t_col, bold=True, anchor="middle", step=22.0 * sy, tag=f"b{i}ti")
        div_y = t_end + 4.0 * sy
        svg.line(safe_l + 6.0, div_y, safe_r - 6.0, div_y, sep_col, sw=0.9, tag=f"b{i}l")

        raw_pts = [str(it).strip() for it in (pil.get("items") or []) if str(it).strip()][:4]
        iy = div_y + 24.0 * sy
        avail_per_item = max(24.0 * sy, (pil_bot - iy - 10.0 * sy) / max(1, len(raw_pts)))
        for k_idx, it_txt in enumerate(raw_pts):
            max_ln = 2 if avail_per_item >= 42.0 * sy else 1
            iy_next = _multiline(svg, safe_l + 4.0, iy, f"• {it_txt}", 14.0 if n <= 3 else 13.5, safe_w - 8.0, max_ln, i_col, step=19.0 * sy, tag=f"b{i}p{k_idx}")
            iy = max(iy_next + 8.0 * sy, iy + min(avail_per_item, 34.0 * sy))

    # --- Layer 3: Fractured Direction B Blue-Ice Bedrock Base (cleavage lines strictly in inter-pill gaps!) ---
    bed_top, bed_bot = 384.0 * sy, 452.0 * sy
    bed_pts = [(16.0 * sx, bed_top), (1164.0 * sx, bed_top), (1146.0 * sx, bed_bot), (34.0 * sx, bed_bot)]
    g_bed = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=0, x2=1, y2=0, tag="bdg")
    _poly(svg, bed_pts, g_bed, tag="bed")
    svg.ridge_line(16.0 * sx, bed_top, 1164.0 * sx, bed_top, "#98D7F8", sw=1.8, opacity=0.86, tag="bdtop")

    f_title = str(foundation.get("title") or "").strip()
    f_items = [str(it).strip() for it in (foundation.get("items") or []) if str(it).strip()][:4]
    mid_bed_y = (bed_top + bed_bot) / 2.0
    if f_items:
        title_zone_w = 240.0 * sx
        svg.text(34.0 * sx + title_zone_w / 2.0, mid_bed_y, _safe_wrap(f_title, 16.0, title_zone_w - 16.0, 1, "bdt", bold=True)[0], 16.0, "#FFFFFF", bold=True, anchor="middle", tag="bdt")
        pills_x0 = 34.0 * sx + title_zone_w + 18.0 * sx
        pills_x1 = 1136.0 * sx
        pgap = 28.0 * sx
        pill_w = (pills_x1 - pills_x0 - pgap * (len(f_items) - 1)) / len(f_items)
        # Cleavage line strictly left of pill 0 and in each inter-pill gap!
        svg.ridge_line(pills_x0 - 12.0 * sx, bed_top, pills_x0 - 26.0 * sx, bed_bot, "#E0F4FF", sw=0.95, opacity=0.62, tag="bdrdg")
        for pi, lbl in enumerate(f_items):
            px0 = pills_x0 + pi * (pill_w + pgap)
            svg.parts.append(
                f'<rect id="{svg._id("bdp")}" x="{px0:.1f}" y="{mid_bed_y - 17.0 * sy:.1f}" width="{pill_w:.1f}" height="{34.0 * sy:.1f}" rx="3" '
                f'fill="#FFFFFF" fill-opacity="0.16" stroke="#CBEBFF" stroke-width="0.9" stroke-opacity="0.72"/>'
            )
            svg.text(px0 + pill_w / 2.0, mid_bed_y, _safe_wrap(lbl, 14.0, pill_w - 16.0, 1, f"bdpt{pi}", bold=True)[0], 14.0, "#FFFFFF", bold=True, anchor="middle", tag=f"bdpt{pi}")
            if pi + 1 < len(f_items):
                gx = px0 + pill_w + pgap / 2.0
                svg.ridge_line(gx + 6.0 * sx, bed_top, gx - 8.0 * sx, bed_bot, "#EDF8FF", sw=0.95, opacity=0.66, tag="bdrdg")
    else:
        svg.text(W / 2.0, mid_bed_y, _safe_wrap(f_title, 16.5, W * 0.78, 1, "bdt", bold=True)[0], 16.5, "#FFFFFF", bold=True, anchor="middle", tag="bdt")

    return _finalize_prism_svg(svg, H, "data-htr-house-variant", "prism_glacial_peak")


# ============================================================================
# 4. fork_paths (2 paths) -> 「非对称斜切晶棱 · 光学折射双路径」
# ============================================================================
def prism_fork_paths_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "fork_paths") -> tuple[str, int, int]:
    """Tilted asymmetric 6-facet cut crystal (NO upright isosceles triangle!) splitting 1 baseline into 2 paths."""
    src = spec.get("source") or {}
    cause = spec.get("cause") or {}
    paths = spec.get("paths") or []
    if not isinstance(paths, list) or len(paths) != 2:
        raise ValueError(f"{where}: prism_fork_paths_svg requires exactly 2 paths")
    W = float(max(860, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    sx = W / 1180.0
    sy = H / 470.0

    def S(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x * sx, y * sy) for x, y in pts]

    svg = _Svg(W, str(spec.get("_prefix") or "pfp"))

    # Choose which path goes to the upper luminous Blue-Ice focal beam vs lower risk/alt beam
    tones = [str(p.get("tone") or "").strip().lower() for p in paths]
    if tones[1] in {"focus", "recommend", "positive", "accent"} or (tones[0] in {"risk", "danger", "negative"} and tones[1] not in {"risk", "danger", "negative"}):
        up_p, dn_p = paths[1], paths[0]
    else:
        up_p, dn_p = paths[0], paths[1]
    dn_is_risk = str(dn_p.get("tone") or "").strip().lower() in {"risk", "danger", "negative"} or True

    # Tilted 6-vertex asymmetric scalene crystal (zero horizontal base, zero mirror axis!)
    p_top = (474.0 * sx, 74.0 * sy)
    p_ul = (368.0 * sx, 174.0 * sy)
    p_ll = (332.0 * sx, 326.0 * sy)
    p_br = (488.0 * sx, 404.0 * sy)
    p_ur = (552.0 * sx, 232.0 * sy)
    p_core = (452.0 * sx, 240.0 * sy)
    p_mid_r = (520.0 * sx, 318.0 * sy)

    # --- Layer 0: Incoming Beam & Diverging Refracted Cones ---
    beam_in = S([(16.0, 172.0), (368.0, 198.0), (344.0, 278.0), (16.0, 316.0)])
    g_in = svg.linear_gradient([("0%", "#F2F7FD"), ("55%", "#E0EEFA"), ("100%", "#C5DDF4")], x1=0, y1=0.5, x2=1, y2=0.5, tag="ing")
    _poly(svg, beam_in, g_in, stroke="#9CC0E0", sw=1.0, tag="inbeam")
    svg.ridge_line(16.0 * sx, 172.0 * sy, 368.0 * sx, 198.0 * sy, "#75A5CE", sw=1.25, opacity=0.72, tag="inrdg")

    cone_up = S([(526.0, 180.0), (1162.0, 18.0), (1162.0, 230.0), (546.0, 260.0)])
    g_cup = svg.linear_gradient([("0%", "#68B9E5"), ("45%", "#9BDDF2"), ("100%", "#F2FBFF")], x1=0, y1=0.6, x2=1, y2=0.2, tag="cug")
    _poly(svg, cone_up, g_cup, fill_opacity=0.24, tag="coneup")
    svg.ridge_line(526.0 * sx, 180.0 * sy, 1162.0 * sx, 18.0 * sy, "#6EBCE6", sw=1.35, opacity=0.72, tag="curdg")
    svg.ridge_line(546.0 * sx, 260.0 * sy, 1162.0 * sx, 230.0 * sy, "#9BD8F2", sw=0.95, opacity=0.60, tag="curdg")

    cone_dn = S([(536.0, 276.0), (1162.0, 268.0), (1162.0, 452.0), (512.0, 344.0)])
    g_cdn = svg.linear_gradient([("0%", "#A4B8CB"), ("55%", "#DDE7F0"), ("100%", "#F9FBFD")], x1=0, y1=0, x2=1, y2=1, tag="cdg")
    _poly(svg, cone_dn, g_cdn, fill_opacity=0.22, tag="conedn")
    svg.ridge_line(512.0 * sx, 344.0 * sy, 1162.0 * sx, 452.0 * sy, RISK_CORAL if dn_is_risk else "#7DA8CE", sw=1.25, opacity=0.70, tag="cdrdg")

    # --- Layer 1: Central Tilted Crystal sampled from ONE Slow Direction B Field ---
    crystal_hull = [p_top, p_ur, p_mid_r, p_br, p_ll, p_ul]
    aura_hull = S([(478.0, 58.0), (568.0, 228.0), (534.0, 326.0), (492.0, 420.0), (316.0, 334.0), (354.0, 166.0)])
    _poly(svg, aura_hull, "#7BC7EC", fill_opacity=0.13, stroke="#A9DBF5", sw=0.85, stroke_opacity=0.55, tag="paura")

    prism_box = (332.0 * sx, 74.0 * sy, 552.0 * sx, 404.0 * sy)
    prism_facets = [
        ([p_top, p_core, p_ul], -0.05),
        ([p_top, p_ur, p_core], +0.06),
        ([p_ul, p_core, p_ll], -0.01),
        ([p_core, p_br, p_ll], +0.04),
        ([p_core, p_mid_r, p_br], +0.10),
        ([p_ur, p_mid_r, p_core], +0.16),
    ]
    for fpts, lift in prism_facets:
        gid, seam_c = _facet_bbox_grad(svg, fpts, prism_box, t_lo=0.04, t_hi=0.82, lift=lift, tag="prg")
        _poly(svg, fpts, gid, stroke=seam_c, sw=0.45, tag="pfac")

    for i, pt in enumerate(crystal_hull):
        nxt = crystal_hull[(i + 1) % len(crystal_hull)]
        svg.ridge_line(p_core[0], p_core[1], pt[0], pt[1], "#FFFFFF", sw=0.95, opacity=0.72, tag="prdg")
        svg.ridge_line(pt[0], pt[1], nxt[0], nxt[1], "#F2FAFF", sw=1.15, opacity=0.86, tag="prim")
    svg.ridge_line(496.0 * sx, 22.0 * sy, p_top[0], p_top[1], "#8FD1F2", sw=0.95, opacity=0.55, tag="pglint")
    svg.ridge_line(p_br[0], p_br[1], 502.0 * sx, 454.0 * sy, "#8FD1F2", sw=0.95, opacity=0.55, tag="pglint")

    tag_poly = S([(384.0, 212.0), (524.0, 202.0), (510.0, 276.0), (370.0, 286.0)])
    _poly(svg, tag_poly, FROST_GLASS_FILL, fill_opacity=FROST_GLASS_OPACITY, stroke="#CBEBFF", sw=0.95, stroke_opacity=0.82, tag="pglass")
    c_title = str(cause.get("title") or spec.get("pivot_title") or "关键分水岭").strip()
    c_sub = str(cause.get("detail") or cause.get("subtitle") or "").strip()
    if c_sub:
        svg.text(447.0 * sx, 234.0 * sy, _safe_wrap(c_title, 15.0, 124.0 * sx, 1, "pt1", bold=True)[0], 15.0, "#FFFFFF", bold=True, anchor="middle", tag="pt1")
        svg.text(447.0 * sx, 258.0 * sy, _safe_wrap(c_sub, 13.5, 126.0 * sx, 1, "pt2", bold=True)[0], 13.5, "#D0EEFF", bold=True, anchor="middle", tag="pt2")
    else:
        clines = _safe_wrap(c_title, 14.5, 124.0 * sx, 2, "pt1", bold=True)
        cy0 = 244.0 * sy - (len(clines) - 1) * 10.0 * sy
        for li, ln in enumerate(clines):
            svg.text(447.0 * sx, cy0 + li * 20.0 * sy, ln, 14.5, "#FFFFFF", bold=True, anchor="middle", tag="pt1")

    # --- Layer 2: Upper Recommended Blue-Ice Shard & Lower Alternative/Risk Shard ---
    up_card = S([(628.0, 42.0), (1152.0, 28.0), (1138.0, 214.0), (596.0, 220.0)])
    up_fac = S([(1078.0, 30.0), (1152.0, 28.0), (1138.0, 214.0), (1054.0, 215.0)])
    g_up = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=0, x2=1, y2=1, tag="upg")
    g_upf = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag="upfg")
    _poly(svg, up_card, g_up, stroke="#7AC6EE", sw=1.35, tag="upcrd")
    _poly(svg, up_fac, g_upf, fill_opacity=0.45, tag="upfac")
    svg.ridge_line(1078.0 * sx, 30.0 * sy, 1054.0 * sx, 215.0 * sy, "#FFFFFF", sw=1.05, opacity=0.80, tag="uprdg")

    up_k = str(up_p.get("label") or up_p.get("badge") or "推荐路径").strip()
    up_t = str(up_p.get("outcome") or up_p.get("title") or up_k).strip()
    up_d = str(up_p.get("detail") or up_p.get("description") or "").strip()
    if up_t == up_k:
        up_k = "推荐路径"
    tw_up = 402.0 * sx
    svg.text(644.0 * sx, 72.0 * sy, _safe_wrap(up_k, 13.5, tw_up, 1, "upk", bold=True)[0], 13.5, "#C7ECFF", bold=True, tag="upk")
    ny = _multiline(svg, 644.0 * sx, 104.0 * sy, up_t, 17.5, tw_up, 2, "#FFFFFF", bold=True, step=23.0 * sy, tag="upt")
    if up_d:
        _multiline(svg, 644.0 * sx, ny + 8.0 * sy, up_d, 14.0, tw_up, 2, "#EDF8FF", step=20.0 * sy, tag="upd")

    dn_card = S([(608.0, 268.0), (1134.0, 274.0), (1148.0, 442.0), (636.0, 432.0)])
    dn_edge = S([(608.0, 268.0), (636.0, 268.0), (662.0, 433.0), (636.0, 432.0)])
    g_dn = svg.linear_gradient([("0%", "#FFFFFF"), ("100%", "#F5F9FC")], x1=0, y1=0, x2=1, y2=1, tag="dng")
    _poly(svg, dn_card, g_dn, stroke="#CBD8E4", sw=1.05, tag="dncrd")
    _poly(svg, dn_edge, RISK_CORAL if dn_is_risk else "#7EBBE6", fill_opacity=0.84, tag="dnedg")
    svg.ridge_line(636.0 * sx, 268.0 * sy, 662.0 * sx, 433.0 * sy, "#FBE2E5" if dn_is_risk else "#E5F5FD", sw=0.9, opacity=0.82, tag="dnrdg")

    dn_k = str(dn_p.get("label") or dn_p.get("badge") or "风险 / 对照路径").strip()
    dn_t = str(dn_p.get("outcome") or dn_p.get("title") or dn_k).strip()
    dn_d = str(dn_p.get("detail") or dn_p.get("description") or "").strip()
    if dn_t == dn_k:
        dn_k = "风险路径"
    tw_dn = 420.0 * sx
    svg.text(678.0 * sx, 298.0 * sy, _safe_wrap(dn_k, 13.5, tw_dn, 1, "dnk", bold=True)[0], 13.5, RISK_INK if dn_is_risk else INK_ACCENT, bold=True, tag="dnk")
    ny2 = _multiline(svg, 678.0 * sx, 330.0 * sy, dn_t, 17.5, tw_dn, 2, INK_DEEP, bold=True, step=23.0 * sy, tag="dnt")
    if dn_d:
        _multiline(svg, 678.0 * sx, ny2 + 8.0 * sy, dn_d, 14.0, tw_dn, 2, INK_BODY, step=20.0 * sy, tag="dnd")

    # Left Incoming Beam Typography
    src_k = str(src.get("kicker") or "当前基线").strip()
    src_t = str(src.get("label") or "").strip()
    src_d = str(src.get("detail") or src.get("note") or "").strip()
    tw_in = 286.0 * sx
    svg.text(36.0 * sx, 208.0 * sy, _safe_wrap(src_k, 13.5, tw_in, 1, "ink", bold=True)[0], 13.5, INK_ACCENT, bold=True, tag="ink")
    ny3 = _multiline(svg, 36.0 * sx, 238.0 * sy, src_t, 16.5, tw_in, 2, INK_DEEP, bold=True, step=22.0 * sy, tag="int")
    if src_d:
        _multiline(svg, 36.0 * sx, ny3 + 6.0 * sy, src_d, 13.5, tw_in, 2, INK_BODY, step=19.0 * sy, tag="ind")

    return _finalize_prism_svg(svg, H, "data-htr-fork-variant", "prism_optical_dispersion")


# ============================================================================
# 5. onion_layers (3..4 layers) -> 「正六棱晶层 · 同心穿透架构」
# ============================================================================
def prism_onion_layers_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "onion_layers") -> tuple[str, int, int]:
    """3..4 concentric regular Hexagons (quartz/ice crystal lattice!) + right cleaved explanation blades."""
    layers = spec.get("layers") or []
    if not isinstance(layers, list) or not 3 <= len(layers) <= 4:
        raise ValueError(f"{where}: prism_onion_layers_svg requires 3..4 layers")
    n = len(layers)
    W = float(max(860, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    sx = W / 1180.0
    sy = H / 470.0
    svg = _Svg(W, str(spec.get("_prefix") or "phx"))

    cx, cy = 266.0 * sx, 236.0 * sy
    radii = [200.0 * sy, 136.0 * sy, 74.0 * sy] if n == 3 else [204.0 * sy, 156.0 * sy, 110.0 * sy, 66.0 * sy]
    hexes = [_reg_poly(cx, cy, r, 6, -90.0) for r in radii]

    # Ambient 60-degree crystal rays
    for pt in hexes[0]:
        dx, dy = pt[0] - cx, pt[1] - cy
        svg.ridge_line(cx, cy, cx + dx * 1.16, cy + dy * 1.16, "#C2E1F6", sw=0.85, opacity=0.45, tag="hray")

    # Outer & intermediate hexagonal rings (outer -> inner, each split into 6 slow directional gradient facets!)
    ring_lift_bands = [
        [0.44, 0.56, 0.50, 0.36, 0.28, 0.40],
        [0.06, 0.20, 0.32, 0.14, -0.02, 0.02],
        [-0.04, 0.08, 0.18, 0.06, -0.06, -0.04],
    ]
    for ri in range(n - 1):
        h_o, h_i = hexes[ri], hexes[ri + 1]
        lifts = ring_lift_bands[min(ri, len(ring_lift_bands) - 1)]
        ring_box = (cx - radii[0], cy - radii[0], cx + radii[0], cy + radii[0])
        for s in range(6):
            ns = (s + 1) % 6
            quad = [h_o[s], h_o[ns], h_i[ns], h_i[s]]
            gid, seam_c = _facet_bbox_grad(svg, quad, ring_box, t_lo=0.06 + (0.28 if ri == 0 else 0.0), t_hi=0.86, lift=lifts[s], tag=f"hr{ri}")
            _poly(svg, quad, gid, stroke="#9CC9E8" if ri == 0 else seam_c, sw=0.55, tag=f"hrm{ri}")
        for s in range(6):
            ns = (s + 1) % 6
            svg.ridge_line(h_o[s][0], h_o[s][1], h_o[ns][0], h_o[ns][1], "#8AC3EA" if ri == 0 else "#E8F6FF", sw=1.05, opacity=0.78, tag=f"hrd{ri}")
            svg.ridge_line(h_i[s][0], h_i[s][1], h_o[s][0], h_o[s][1], "#FFFFFF", sw=0.9, opacity=0.76, tag=f"hsk{ri}")

    # Innermost Core Regular Hexagon with OFF-CENTER internal crystal hub (breaks rigid symmetry!)
    h_core = hexes[-1]
    hub = (cx + 10.0 * sx, cy + 8.0 * sy)
    core_box = (cx - radii[-1], cy - radii[-1], cx + radii[-1], cy + radii[-1])
    core_lifts = [-0.05, +0.04, +0.16, +0.10, -0.02, -0.06]
    for s in range(6):
        ns = (s + 1) % 6
        gid, seam_c = _facet_bbox_grad(svg, [hub, h_core[s], h_core[ns]], core_box, t_lo=0.00, t_hi=0.74, lift=core_lifts[s], tag="hic")
        _poly(svg, [hub, h_core[s], h_core[ns]], gid, stroke=seam_c, sw=0.45, tag="hir")
    for s in range(6):
        ns = (s + 1) % 6
        svg.ridge_line(hub[0], hub[1], h_core[s][0], h_core[s][1], "#FFFFFF", sw=0.9, opacity=0.62, tag="hisp")
        svg.ridge_line(h_core[s][0], h_core[s][1], h_core[ns][0], h_core[ns][1], "#CBEBFF", sw=1.25, opacity=0.88, tag="hirm")

    # Innermost core frosted hex badge
    core_layer = layers[-1]
    h_badge = _reg_poly(cx, cy, radii[-1] * 0.68, 6, -90.0)
    _poly(svg, h_badge, FROST_GLASS_FILL, fill_opacity=FROST_GLASS_OPACITY, stroke="#CBEBFF", sw=0.95, stroke_opacity=0.82, tag="hglass")
    c_lbl = str(core_layer.get("label") or "核心层").strip()
    c_met = str(core_layer.get("metric") or "").strip()
    if c_met:
        svg.text(cx, cy - 8.0 * sy, _safe_wrap(c_lbl, 14.5, 92.0 * sx, 1, "hct", bold=True)[0], 14.5, "#FFFFFF", bold=True, anchor="middle", tag="hct")
        svg.text(cx, cy + 12.0 * sy, _safe_wrap(c_met, 13.5, 92.0 * sx, 1, "hcs", bold=True)[0], 13.5, "#CBEBFF", bold=True, anchor="middle", tag="hcs")
    else:
        clines = _safe_wrap(c_lbl, 14.0, 88.0 * sx, 2, "hct", bold=True)
        for li, ln in enumerate(clines):
            svg.text(cx, cy - (len(clines) - 1) * 9.0 * sy + li * 18.0 * sy, ln, 14.0, "#FFFFFF", bold=True, anchor="middle", tag="hct")

    # Outer ring labels inside subtle translucent frost pills (prevents vertical vertex ridge crossing text!)
    for ri in range(n - 1):
        band_y = cy - (radii[ri] + radii[ri + 1]) * 0.48
        lbl = _safe_wrap(str(layers[ri].get("label") or ""), 13.5, 136.0 * sx, 1, f"hrl{ri}", bold=True)[0]
        pill_w = min(142.0 * sx, max(86.0 * sx, len(lbl) * 14.5 * sx + 20.0))
        is_outer = (ri == 0)
        svg.parts.append(
            f'<rect id="{svg._id("hrp")}" x="{cx - pill_w / 2.0:.1f}" y="{band_y - 11.5 * sy:.1f}" width="{pill_w:.1f}" height="{23.0 * sy:.1f}" rx="4" '
            f'fill="{"#FFFFFF" if is_outer else FROST_GLASS_FILL}" fill-opacity="{"0.82" if is_outer else "0.62"}" '
            f'stroke="{"#8CC2E6" if is_outer else "#CBEBFF"}" stroke-width="0.8" stroke-opacity="0.80"/>'
        )
        svg.text(cx, band_y + 1.0 * sy, lbl, 13.5, INK_ACCENT if is_outer else "#FFFFFF", bold=True, anchor="middle", tag=f"hrt{ri}")

    # --- Layer 2: Right-Side Asymmetric Cleaved Blades (Core Focal at top -> Outer layers below, zero line crossing!) ---
    ordered_right = list(reversed(list(enumerate(layers))))  # [(n-1, core), (n-2, mid), ..., (0, outer)]
    top_pad, bot_pad, rgap = 24.0 * sy, 22.0 * sy, 18.0 * sy
    blade_h = (H - top_pad - bot_pad - rgap * (n - 1)) / n
    bx_l, bx_r = 556.0 * sx, 1154.0 * sx
    bev_w = 72.0 * sx

    for row_i, (orig_i, layer) in enumerate(ordered_right):
        is_focal = (row_i == 0)
        y0 = top_pad + row_i * (blade_h + rgap)
        y1 = y0 + blade_h
        ym = (y0 + y1) / 2.0
        tilt = 14.0 * sx if row_i % 2 == 0 else -14.0 * sx

        poly = [(bx_l + tilt * 0.5, y0), (bx_r, y0 - 4.0 * sy), (bx_r - tilt, y1), (bx_l - tilt * 0.5, y1 + 2.0 * sy)]
        bev = [(bx_r - bev_w, y0 - 3.0 * sy), (bx_r, y0 - 4.0 * sy), (bx_r - tilt, y1), (bx_r - bev_w - tilt, y1)]

        # Anchor on right edge of ring `orig_i` with clean monotonic vertical elevation (zero crossing!)
        r_ring = radii[orig_i]
        ang_deg = -26.0 + (row_i / max(1, n - 1)) * 66.0  # -26° (core upper-right) -> +40° (outer lower-right)
        ax = cx + r_ring * 0.90 * math.cos(math.radians(ang_deg))
        ay = cy + r_ring * 0.90 * math.sin(math.radians(ang_deg))
        mid_x = 492.0 * sx
        con_col = "#3B8AC4" if is_focal else "#7EBBE6"
        svg.ridge_line(ax, ay, mid_x, ay, con_col, sw=1.6 if is_focal else 1.2, opacity=0.86, tag=f"hc{row_i}")
        svg.ridge_line(mid_x, ay, bx_l, ym, con_col, sw=1.6 if is_focal else 1.2, opacity=0.86, tag=f"hc{row_i}")
        _poly(svg, _reg_poly(ax, ay, 5.2, 4, -90.0), "#FFFFFF" if is_focal else INK_ACCENT, stroke=INK_ACCENT, sw=1.1, tag=f"hnd{row_i}")

        if is_focal:
            g_bg = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"lbg{row_i}")
            g_bv = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"lbv{row_i}")
            _poly(svg, poly, g_bg, stroke="#7AC6EE", sw=1.35, tag=f"lsh{row_i}")
            _poly(svg, bev, g_bv, fill_opacity=0.46, tag=f"lshb{row_i}")
            svg.ridge_line(bev[0][0], bev[0][1], bev[3][0], bev[3][1], "#FFFFFF", sw=1.0, opacity=0.78, tag=f"lrd{row_i}")
            k_col, t_col, d_col = "#C7ECFF", "#FFFFFF", "#EDF8FF"
        else:
            g_bg = svg.linear_gradient([("0%", "#F3F9FE"), ("100%", "#FFFFFF")], x1=0, y1=0, x2=1, y2=1, tag=f"lbg{row_i}")
            g_bv = svg.linear_gradient([("0%", "#66BAE6"), ("60%", "#A8DFF5"), ("100%", "#E8F6FE")], x1=0, y1=0, x2=1, y2=1, tag=f"lbv{row_i}")
            _poly(svg, poly, g_bg, stroke="#8CC2E6", sw=1.05, tag=f"lsh{row_i}")
            _poly(svg, bev, g_bv, fill_opacity=0.32, tag=f"lshb{row_i}")
            svg.ridge_line(bev[0][0], bev[0][1], bev[3][0], bev[3][1], "#FFFFFF", sw=0.95, opacity=0.80, tag=f"lrd{row_i}")
            k_col, t_col, d_col = INK_ACCENT, INK_DEEP, INK_BODY

        tx = bx_l + 24.0 * sx
        tw = max(200.0, min(bev[0][0], bev[3][0]) - tx - 18.0 * sx)
        lvl_tag = f"L{row_i + 1} · {layer.get('label') or ''}"
        metric_s = str(layer.get("metric") or "").strip()
        if metric_s:
            lvl_tag = f"{lvl_tag}（{metric_s}）"
        title_s = str(layer.get("title") or layer.get("label") or "").strip()
        det_s = str(layer.get("detail") or layer.get("description") or "").strip()
        if title_s == str(layer.get("label") or "").strip() and det_s:
            # Onion schema often puts main statement in label + detail
            title_s = f"{title_s} · {metric_s}" if metric_s else title_s
        ty = y0 + (24.0 if n == 3 else 18.0) * sy
        svg.text(tx, ty, _safe_wrap(lvl_tag, 13.5, tw, 1, f"lk{row_i}", bold=True)[0], 13.5, k_col, bold=True, tag=f"lk{row_i}")
        ny = _multiline(svg, tx, ty + (27.0 if n == 3 else 23.0) * sy, title_s, 17.0 if n == 3 else 15.5, tw, 1, t_col, bold=True, tag=f"lt{row_i}")
        if det_s:
            _multiline(svg, tx, ny + 4.0 * sy, det_s, 13.5, tw, 2 if n == 3 else 1, d_col, step=19.0 * sy, tag=f"ld{row_i}")

    return _finalize_prism_svg(svg, H, "data-htr-onion-variant", "prism_hex_crystal")


# ============================================================================
# 6. value_matrix (2x2) -> 「45° 旋正菱晶矩阵」
# ============================================================================
def prism_diamond_matrix_svg(spec: dict[str, Any], colors: dict[str, Any] | None = None, where: str = "value_matrix") -> tuple[str, int, int]:
    """2x2 strategic matrix reconstructed with a 45° rotated regular Square crystal core + cleaved quadrants."""
    rows = spec.get("rows") or []
    cols = spec.get("cols") or []
    cells = spec.get("cells") or []
    if len(rows) != 2 or len(cols) != 2:
        raise ValueError(f"{where}: prism_diamond_matrix_svg requires a 2x2 value_matrix")
    W = float(max(860, min(1180, int(spec.get("canvas_width") or spec.get("_slot_width") or 1180))))
    H = 456.0
    sx = W / 1180.0
    sy = H / 470.0

    def S(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x * sx, y * sy) for x, y in pts]

    svg = _Svg(W, str(spec.get("_prefix") or "pdm"))
    cx, cy = 590.0 * sx, 236.0 * sy

    # Coordinate axes + axis labels
    svg.ridge_line(40.0 * sx, cy, 1140.0 * sx, cy, "#9ACCEB", sw=1.1, opacity=0.65, tag="axh")
    svg.ridge_line(cx, 18.0 * sy, cx, 448.0 * sy, "#9ACCEB", sw=1.1, opacity=0.65, tag="axv")
    y_hi = str(rows[0] or spec.get("y_axis") or "高优先级").strip()
    y_lo = str(rows[1] or "低优先级").strip()
    x_lo = str(cols[0] or "常规投入").strip()
    x_hi = str(cols[1] or spec.get("x_axis") or "高确定性").strip()
    svg.text(cx, 15.0 * sy, f"{y_hi} ▲", 13.5, INK_ACCENT, bold=True, anchor="middle", tag="axl")
    svg.text(cx, 460.0 * sy, f"▼ {y_lo}", 13.5, INK_MUTED, anchor="middle", tag="axl")
    svg.text(1148.0 * sx, cy - 10.0 * sy, f"{x_hi} ▶", 13.5, INK_ACCENT, bold=True, anchor="end", tag="axl")
    svg.text(32.0 * sx, cy - 10.0 * sy, f"◀ {x_lo}", 13.5, INK_MUTED, anchor="start", tag="axl")

    cell_map: dict[tuple[int, int], dict[str, Any]] = {}
    for c in cells:
        if isinstance(c, dict) and isinstance(c.get("row"), int) and isinstance(c.get("col"), int):
            cell_map[(c["row"], c["col"])] = c

    # Pick single focal cell (explicit focus/recommend tone, else top-right (0,1))
    focal_rc = next(
        (rc for rc, c in cell_map.items() if str(c.get("tone") or "").lower() in {"focus", "recommend", "accent", "primary"}),
        (0, 1),
    )

    quad_specs = {
        (0, 1): {  # Top-Right
            "poly": [(616.0, 34.0), (1148.0, 24.0), (1126.0, 206.0), (702.0, 212.0), (616.0, 126.0)],
            "bev": [(1068.0, 26.0), (1148.0, 24.0), (1126.0, 206.0), (1036.0, 207.0)],
            "diag": ((616.0, 126.0), (702.0, 212.0)),
            "tx": 706.0, "ty": 60.0, "tw": 318.0,
        },
        (0, 0): {  # Top-Left
            "poly": [(40.0, 26.0), (564.0, 34.0), (564.0, 126.0), (478.0, 212.0), (58.0, 208.0)],
            "bev": [(40.0, 26.0), (102.0, 27.0), (124.0, 208.0), (58.0, 208.0)],
            "diag": ((564.0, 126.0), (478.0, 212.0)),
            "tx": 134.0, "ty": 60.0, "tw": 340.0,
        },
        (1, 1): {  # Bottom-Right
            "poly": [(702.0, 260.0), (1126.0, 264.0), (1146.0, 438.0), (616.0, 430.0), (616.0, 346.0)],
            "bev": [(1058.0, 263.0), (1126.0, 264.0), (1146.0, 438.0), (1076.0, 437.0)],
            "diag": ((702.0, 260.0), (616.0, 346.0)),
            "tx": 716.0, "ty": 292.0, "tw": 324.0,
        },
        (1, 0): {  # Bottom-Left
            "poly": [(58.0, 264.0), (478.0, 260.0), (564.0, 346.0), (564.0, 430.0), (38.0, 438.0)],
            "bev": [(58.0, 264.0), (96.0, 264.0), (76.0, 437.0), (38.0, 438.0)],
            "diag": ((478.0, 260.0), (564.0, 346.0)),
            "tx": 122.0, "ty": 292.0, "tw": 342.0,
        },
    }

    for rc, gm in quad_specs.items():
        cell = cell_map.get(rc, {})
        is_focal = (rc == focal_rc)
        tone = str(cell.get("tone") or "").strip().lower()
        is_muted = (rc == (1, 0) and not is_focal and tone not in {"risk", "warn"})
        poly = S(gm["poly"])
        bev = S(gm["bev"])
        d0, d1 = S([gm["diag"][0], gm["diag"][1]])

        if is_focal:
            g_q = svg.linear_gradient(FOCAL_BLADE_STOPS, x1=0, y1=1, x2=1, y2=0, tag=f"qg{rc[0]}{rc[1]}")
            g_b = svg.linear_gradient(FOCAL_BEVEL_STOPS, x1=0, y1=0, x2=1, y2=1, tag=f"qb{rc[0]}{rc[1]}")
            _poly(svg, poly, g_q, stroke="#7AC6EE", sw=1.35, tag=f"q{rc[0]}{rc[1]}")
            _poly(svg, bev, g_b, fill_opacity=0.46, tag=f"qbe{rc[0]}{rc[1]}")
            svg.ridge_line(bev[0][0], bev[0][1], bev[3][0], bev[3][1], "#FFFFFF", sw=1.0, opacity=0.80, tag=f"qr{rc[0]}{rc[1]}")
            svg.ridge_line(d0[0], d0[1], d1[0], d1[1], "#B8E4FF", sw=1.8, opacity=0.90, tag=f"qd{rc[0]}{rc[1]}")
            k_col, t_col, b_col = "#C7ECFF", "#FFFFFF", "#EDF8FF"
        elif is_muted:
            g_s = svg.linear_gradient([("0%", "#F5F8FB"), ("100%", "#FFFFFF")], x1=0, y1=0, x2=1, y2=1, tag=f"qg{rc[0]}{rc[1]}")
            _poly(svg, poly, g_s, stroke="#C6D4E1", sw=1.05, tag=f"q{rc[0]}{rc[1]}")
            _poly(svg, bev, "#8FA4B8", fill_opacity=0.22, tag=f"qbe{rc[0]}{rc[1]}")
            svg.ridge_line(d0[0], d0[1], d1[0], d1[1], "#9DB0C2", sw=1.3, opacity=0.78, tag=f"qd{rc[0]}{rc[1]}")
            k_col, t_col, b_col = INK_MUTED, "#334E68", "#59718A"
        else:
            g_w = svg.linear_gradient([("0%", "#F4FAFE"), ("100%", "#FFFFFF")], x1=0, y1=0, x2=1, y2=1, tag=f"qg{rc[0]}{rc[1]}")
            bev_s = [("0%", "#E2838E"), ("100%", "#FCE8EA")] if tone in {"risk", "warn"} else [("0%", "#66BAE6"), ("60%", "#A8DFF5"), ("100%", "#E5F6FD")]
            g_b = svg.linear_gradient(bev_s, x1=0, y1=0, x2=1, y2=1, tag=f"qb{rc[0]}{rc[1]}")
            _poly(svg, poly, g_w, stroke=RISK_CORAL if tone in {"risk", "warn"} else "#92C4E6", sw=1.1, tag=f"q{rc[0]}{rc[1]}")
            _poly(svg, bev, g_b, fill_opacity=0.30, tag=f"qbe{rc[0]}{rc[1]}")
            svg.ridge_line(d0[0], d0[1], d1[0], d1[1], RISK_CORAL if tone in {"risk", "warn"} else "#4A9FD6", sw=1.5, opacity=0.84, tag=f"qd{rc[0]}{rc[1]}")
            k_col = RISK_INK if tone in {"risk", "warn"} else INK_ACCENT
            t_col, b_col = INK_DEEP, INK_BODY

        tx, ty, tw = gm["tx"] * sx, gm["ty"] * sy, gm["tw"] * sx
        kicker = str(cell.get("badge") or cell.get("tag") or f"{rows[rc[0]]} · {cols[rc[1]]}").strip()
        title = str(cell.get("title") or "").strip()
        body = _item_body_text(cell)
        svg.text(tx, ty, _safe_wrap(kicker, 13.5, tw, 1, f"qk{rc[0]}{rc[1]}", bold=True)[0], 13.5, k_col, bold=True, tag=f"qk{rc[0]}{rc[1]}")
        cur_y = _multiline(svg, tx, ty + 28.0 * sy, title or kicker, 17.0, tw, 2, t_col, bold=True, step=22.0 * sy, tag=f"qt{rc[0]}{rc[1]}")
        if body:
            _multiline(svg, tx, cur_y + 8.0 * sy, body, 13.5, tw, 2, b_col, step=19.5 * sy, tag=f"qd{rc[0]}{rc[1]}")

    # Central 45° Rotated Regular Square Crystal Anchor (◇) — slow Direction B field!
    sq_out = _reg_poly(cx, cy, 106.0 * sy, 4, -90.0)
    sq_aura = _reg_poly(cx, cy, 122.0 * sy, 4, -90.0)
    _poly(svg, sq_aura, "#74C4EC", fill_opacity=0.12, stroke="#98D2F2", sw=0.85, stroke_opacity=0.52, tag="sqau")

    sq_hub = (cx + 12.0 * sx, cy + 10.0 * sy)
    sq_box = (cx - 106.0 * sy, cy - 106.0 * sy, cx + 106.0 * sy, cy + 106.0 * sy)
    sq_lifts = [-0.04, +0.08, +0.20, +0.02]
    for i in range(4):
        j = (i + 1) % 4
        gid, seam_c = _facet_bbox_grad(svg, [sq_hub, sq_out[i], sq_out[j]], sq_box, t_lo=0.02, t_hi=0.84, lift=sq_lifts[i], tag="sqg")
        _poly(svg, [sq_hub, sq_out[i], sq_out[j]], gid, stroke=seam_c, sw=0.45, tag="sqf")
    for i in range(4):
        j = (i + 1) % 4
        svg.ridge_line(sq_hub[0], sq_hub[1], sq_out[i][0], sq_out[i][1], "#FFFFFF", sw=0.95, opacity=0.70, tag="sqsp")
        svg.ridge_line(sq_out[i][0], sq_out[i][1], sq_out[j][0], sq_out[j][1], "#F2FAFF", sw=1.25, opacity=0.86, tag="sqrm")

    sq_in = _reg_poly(cx, cy, 64.0 * sy, 4, -90.0)
    _poly(svg, sq_in, FROST_GLASS_FILL, fill_opacity=FROST_GLASS_OPACITY, stroke="#CBEBFF", sw=0.95, stroke_opacity=0.82, tag="sqgl")
    core_t = str(spec.get("core_title") or spec.get("inner_heading") or "优先级").strip()
    core_s = str(spec.get("core_subtitle") or "决策晶核").strip()
    svg.text(cx, cy - 8.0 * sy, _safe_wrap(core_t, 15.0, 96.0 * sx, 1, "sqt", bold=True)[0], 15.0, "#FFFFFF", bold=True, anchor="middle", tag="sqt")
    svg.text(cx, cy + 13.0 * sy, _safe_wrap(core_s, 13.5, 96.0 * sx, 1, "sqs", bold=True)[0], 13.5, "#D4F0FF", bold=True, anchor="middle", tag="sqs")

    return _finalize_prism_svg(svg, H, "data-htr-matrix-variant", "prism_diamond_matrix")
