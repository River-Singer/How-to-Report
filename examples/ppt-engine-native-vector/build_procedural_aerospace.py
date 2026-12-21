"""Original Pure Procedural Aerospace Vector Showcase (`HTR-V1 ORBITAL`) for Public README.

100% original mathematical/parametric Python artwork (zero raster tracing, zero external images).
Demonstrates `ppt-engine` pure native DrawingML vector capabilities:
- Exact analytical Cubic Beziers (`<a:cubicBezTo>`) + straight edges (`<a:lnTo>`)
- 9 clean mechanical/atmospheric semantic layers (`L00`..`L08`) solved by `solve_z_order_dag`
- Independent intact 3D sub-assemblies (5 parabolic bell nozzles, 4 titanium landing legs,
  2 lattice grid fins, carbon interstage, raceway conduit, payload fairing cutaway, Mach shock
  diamonds, mathematical orbital patch)
- 3 native rotated PowerPoint TextBoxes (`kind="text"` -> `<p:sp><p:txBody>` with `rot` & `spc`):
  `HTR-V1`, `STAGE 1`, `ORBITAL`
- 3 slides: Composite (named `<p:grpSp>` layers), Direct-Select `DISSASSEMBLED` (`ungroup_root=True`),
  and Exploded Multi-Layer Structural Assembly. Zero bitmaps (`<p:pic> == 0`).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
REPORT_ENGINE = SCRIPTS_DIR / "report_engine.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import presentation_layered_polygons as lp  # noqa: E402

CANVAS_W = 1280.0
CANVAS_H = 720.0
KAPPA = 0.5522847498307936

# Vehicle body coordinate frame:
# Origin (0, 0) at center of main booster; +X along nose axis (pitching up-right at -17.5 deg),
# +Y perpendicular downward-right. Everything transforms analytically into 1280x720 slide space!
PITCH_DEG = -17.5
CX0 = 640.0
CY0 = 368.0


def _f(v: float) -> str:
    r = round(float(v), 2)
    return "0" if r == 0.0 else f"{r:.2f}".rstrip("0").rstrip(".")


def to_world(lx: float, ly: float, *, cx: float = CX0, cy: float = CY0, deg: float = PITCH_DEG) -> tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)


def build_mixed_path(cmds: list[tuple], *, closed: bool = True) -> tuple[str, list[tuple[float, float]]]:
    parts: list[str] = []
    hull: list[tuple[float, float]] = []
    cur = (0.0, 0.0)
    for c in cmds:
        op = c[0]
        if op in ("M", "L"):
            p = c[1]
            parts.append(f"{op} {_f(p[0])} {_f(p[1])}")
            hull.append((float(p[0]), float(p[1])))
            cur = p
        elif op == "C":
            c1, c2, p = c[1], c[2], c[3]
            parts.append(f"C {_f(c1[0])} {_f(c1[1])} {_f(c2[0])} {_f(c2[1])} {_f(p[0])} {_f(p[1])}")
            for t in (0.33, 0.67, 1.0):
                mt = 1.0 - t
                x = mt**3 * cur[0] + 3 * mt**2 * t * c1[0] + 3 * mt * t**2 * c2[0] + t**3 * p[0]
                y = mt**3 * cur[1] + 3 * mt**2 * t * c1[1] + 3 * mt * t**2 * c2[1] + t**3 * p[1]
                hull.append((x, y))
            cur = p
    if closed:
        parts.append("Z")
    return " ".join(parts), hull


def local_path(
    sid: str,
    name: str,
    local_cmds: list[tuple],
    *,
    fill: str = "none",
    stroke: str = "none",
    stroke_width: float = 0.0,
    closed: bool = True,
    above: list[str] | None = None,
    below: list[str] | None = None,
    opacity: float = 1.0,
) -> dict:
    w_cmds = []
    for c in local_cmds:
        if c[0] in ("M", "L"):
            w_cmds.append((c[0], to_world(c[1][0], c[1][1])))
        elif c[0] == "C":
            w_cmds.append((
                "C",
                to_world(c[1][0], c[1][1]),
                to_world(c[2][0], c[2][1]),
                to_world(c[3][0], c[3][1]),
            ))
    d, hull = build_mixed_path(w_cmds, closed=closed)
    rec = {
        "id": sid, "name": name, "kind": "path", "d": d, "hull": hull,
        "fill": fill, "stroke": stroke, "stroke_width": stroke_width, "opacity": opacity,
    }
    if above:
        rec["above"] = list(above)
    if below:
        rec["below"] = list(below)
    return rec


def local_poly(
    sid: str,
    name: str,
    local_pts: list[tuple[float, float]],
    *,
    fill: str,
    stroke: str = "none",
    stroke_width: float = 0.0,
    above: list[str] | None = None,
    below: list[str] | None = None,
    opacity: float = 1.0,
) -> dict:
    rec = {
        "id": sid, "name": name, "kind": "polygon",
        "points": [to_world(x, y) for x, y in local_pts],
        "fill": fill, "stroke": stroke, "stroke_width": stroke_width, "opacity": opacity,
    }
    if above:
        rec["above"] = list(above)
    if below:
        rec["below"] = list(below)
    return rec


def local_ellipse(
    sid: str,
    name: str,
    lx: float,
    ly: float,
    rx: float,
    ry: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    stroke_width: float = 0.0,
    above: list[str] | None = None,
    opacity: float = 1.0,
) -> dict:
    k = KAPPA
    cmds = [
        ("M", (lx + rx, ly)),
        ("C", (lx + rx, ly + k * ry), (lx + k * rx, ly + ry), (lx, ly + ry)),
        ("C", (lx - k * rx, ly + ry), (lx - rx, ly + k * ry), (lx - rx, ly)),
        ("C", (lx - rx, ly - k * ry), (lx - k * rx, ly - ry), (lx, ly - ry)),
        ("C", (lx + k * rx, ly - ry), (lx + rx, ly - k * ry), (lx + rx, ly)),
    ]
    return local_path(sid, name, cmds, fill=fill, stroke=stroke, stroke_width=stroke_width, closed=True, above=above, opacity=opacity)


def clip_band_polygon(y_top_fn, y_bot_fn, w: float = CANVAS_W, h: float = CANVAS_H) -> list[tuple[float, float]]:
    """Exact Sutherland-Hodgman clipped diagonal band in [0, w] x [0, h]."""
    x0, x1 = -60.0, w + 60.0
    poly = [(x0, y_top_fn(x0)), (x1, y_top_fn(x1)), (x1, y_bot_fn(x1)), (x0, y_bot_fn(x0))]

    def clip_edge(pts, inside_fn, isect_fn):
        if not pts:
            return []
        out = []
        prev = pts[-1]
        pin = inside_fn(prev)
        for cur in pts:
            cin = inside_fn(cur)
            if cin:
                if not pin:
                    out.append(isect_fn(prev, cur))
                out.append(cur)
            elif pin:
                out.append(isect_fn(prev, cur))
            prev, pin = cur, cin
        return out

    def lx(a, b, xv):
        d = b[0] - a[0]
        return (xv, a[1]) if abs(d) < 1e-9 else (xv, a[1] + (xv - a[0]) / d * (b[1] - a[1]))

    def ly(a, b, yv):
        d = b[1] - a[1]
        return (a[0], yv) if abs(d) < 1e-9 else (a[0] + (yv - a[1]) / d * (b[0] - a[0]), yv)

    poly = clip_edge(poly, lambda p: p[0] >= 0.0, lambda a, b: lx(a, b, 0.0))
    poly = clip_edge(poly, lambda p: p[0] <= w, lambda a, b: lx(a, b, w))
    poly = clip_edge(poly, lambda p: p[1] >= 0.0, lambda a, b: ly(a, b, 0.0))
    poly = clip_edge(poly, lambda p: p[1] <= h, lambda a, b: ly(a, b, h))
    return [(round(x, 2), round(y, 2)) for x, y in poly]


def bell_nozzle_shapes(prefix: str, x_mount: float, y_center: float, length: float, r_throat: float, r_exit: float, *, shade_shift: int = 0) -> list[dict]:
    """Build ONE complete, independently editable parabolic rocket engine bell nozzle."""
    x_exit = x_mount - length
    c_body = "#4B5563" if shade_shift == 0 else ("#374151" if shade_shift > 0 else "#5A6575")
    c_hi = "#94A3B8" if shade_shift <= 0 else "#64748B"
    c_dk = "#1E293B"
    c_glow = "#F59E0B"

    id_body = f"{prefix}_bell"
    id_hi = f"{prefix}_highlight"
    id_sh = f"{prefix}_shadow"
    id_rim = f"{prefix}_exit_throat"
    id_glow = f"{prefix}_core_glow"
    id_ring = f"{prefix}_cooling_band"

    # Parabolic bell contour (Cubic Bezier flared exit!)
    body_cmds = [
        ("M", (x_mount, y_center - r_throat)),
        ("C", (x_mount - length * 0.35, y_center - r_throat * 1.15), (x_exit + length * 0.25, y_center - r_exit * 0.96), (x_exit, y_center - r_exit)),
        ("L", (x_exit, y_center + r_exit)),
        ("C", (x_exit + length * 0.25, y_center + r_exit * 0.96), (x_mount - length * 0.35, y_center + r_throat * 1.15), (x_mount, y_center + r_throat)),
    ]
    hi_cmds = [
        ("M", (x_mount - 2.0, y_center - r_throat * 0.72)),
        ("C", (x_mount - length * 0.40, y_center - r_throat * 0.90), (x_exit + length * 0.25, y_center - r_exit * 0.78), (x_exit + 3.0, y_center - r_exit * 0.78)),
        ("L", (x_exit + 3.0, y_center - r_exit * 0.30)),
        ("C", (x_exit + length * 0.25, y_center - r_exit * 0.34), (x_mount - length * 0.40, y_center - r_throat * 0.32), (x_mount - 2.0, y_center - r_throat * 0.28)),
    ]
    sh_cmds = [
        ("M", (x_mount - 1.0, y_center + r_throat * 0.25)),
        ("C", (x_mount - length * 0.38, y_center + r_throat * 0.45), (x_exit + length * 0.25, y_center + r_exit * 0.45), (x_exit + 2.0, y_center + r_exit * 0.42)),
        ("L", (x_exit, y_center + r_exit)),
        ("C", (x_exit + length * 0.25, y_center + r_exit * 0.96), (x_mount - length * 0.35, y_center + r_throat * 1.15), (x_mount, y_center + r_throat)),
    ]
    # Regenerative cooling manifold band mid-bell
    xm = x_mount - length * 0.56
    rm = r_throat + (r_exit - r_throat) * 0.68
    ring_cmds = [("M", (xm, y_center - rm)), ("L", (xm, y_center + rm))]

    return [
        local_path(id_body, f"{prefix}_nozzle_bell", body_cmds, fill=c_body),
        local_path(id_hi, f"{prefix}_nozzle_highlight", hi_cmds, fill=c_hi, above=[id_body]),
        local_path(id_sh, f"{prefix}_nozzle_shadow", sh_cmds, fill=c_dk, above=[id_body]),
        local_path(id_ring, f"{prefix}_cooling_ring", ring_cmds, fill="none", stroke="#CBD5E1", stroke_width=1.4, closed=False, above=[id_hi, id_sh]),
        local_ellipse(id_rim, f"{prefix}_nozzle_interior", x_exit, y_center, r_exit * 0.30, r_exit * 0.92, fill="#111827", above=[id_hi, id_sh]),
        local_ellipse(id_glow, f"{prefix}_nozzle_plasma_core", x_exit - 0.8, y_center, r_exit * 0.16, r_exit * 0.54, fill=c_glow, above=[id_rim]),
    ]


def grid_fin_shapes(prefix: str, x0: float, y0: float, w: float, h: float, *, dir_y: int = -1) -> list[dict]:
    """Build an aerodynamic titanium lattice grid fin (deployed at angle, positive overlays, zero evenodd)."""
    # Swept parallelogram profile protruding outward from fuselage
    skew = -14.0
    y1 = y0 + dir_y * h
    frame = [(x0, y0), (x0 + w, y0), (x0 + w + skew, y1), (x0 + skew, y1)]
    id_base = f"{prefix}_frame"
    id_hinge = f"{prefix}_actuator"
    shapes = [
        local_poly(id_hinge, f"{prefix}_hinge_pod", [(x0 + 4, y0 - dir_y * 4), (x0 + w - 4, y0 - dir_y * 4), (x0 + w - 2, y0 + dir_y * 6), (x0 + 2, y0 + dir_y * 6)], fill="#334155"),
        local_poly(id_base, f"{prefix}_titanium_frame", frame, fill="#475569", stroke="#1E293B", stroke_width=1.5, above=[id_hinge]),
    ]
    # Crisp lattice waffle cells (3x4 positive dark cutouts -> zero evenodd issues!)
    rows, cols = 3, 4
    for r in range(rows):
        for c in range(cols):
            u0 = (c + 0.16) / cols
            u1 = (c + 0.84) / cols
            v0 = (r + 0.18) / rows
            v1 = (r + 0.82) / rows

            def interp(u, v):
                px = x0 + u * w + v * skew
                py = y0 + dir_y * (v * h)
                return (px, py)

            cell_pts = [interp(u0, v0), interp(u1, v0), interp(u1, v1), interp(u0, v1)]
            shapes.append(
                local_poly(
                    f"{prefix}_cell_{r}_{c}", f"{prefix}_lattice_cell_{r}_{c}", cell_pts,
                    fill="#142338", above=[id_base],
                )
            )
    return shapes


def build_orbital_rocket_scene(*, include_text_boxes: bool = True) -> dict:
    """Construct complete 9-layer original `HTR-V1 ORBITAL` heavy launch vehicle scene."""

    # --- L00: Original 6-Band Geometric Stratosphere Ascent Backdrop (pitch -17.5 deg) ---
    m = math.tan(math.radians(PITCH_DEG))  # -0.31530
    intercepts = [138.0, 292.0, 446.0, 622.0, 745.0]
    band_colors = [
        ("L00_band_0_deep_space", "#061121"),
        ("L00_band_1_thermosphere", "#0B2240"),
        ("L00_band_2_stratosphere", "#163F6B"),
        ("L00_band_3_horizon_ice", "#EEF3F8"),
        ("L00_band_4_twilight_navy", "#0D2748"),
        ("L00_band_5_orbital_gold", "#B46A2E"),
    ]
    l00_shapes = []
    for k, (bname, bhex) in enumerate(band_colors):
        yt = (lambda x: -240.0) if k == 0 else (lambda x, bk=intercepts[k - 1]: m * x + bk)
        yb = (lambda x: CANVAS_H + 240.0) if k == 5 else (lambda x, bk=intercepts[k]: m * x + bk + 2.5)
        pts = clip_band_polygon(yt, yb)
        if len(pts) >= 3:
            l00_shapes.append({
                "id": f"L00_b{k}", "name": bname, "kind": "polygon",
                "points": pts, "fill": bhex,
                "below": [f"L00_b{k + 1}"] if k < 5 else [],
            })
    # Subtle mathematical orbital trajectory arc in upper-left space sky (pure open Cubic Bezier!)
    orb_cmds = [
        ("M", (35.0, 225.0)),
        ("C", (280.0, 95.0), (620.0, 38.0), (1040.0, 26.0)),
    ]
    d_orb, h_orb = build_mixed_path(orb_cmds, closed=False)
    l00_shapes.append({
        "id": "L00_orbital_arc", "name": "L00_orbital_trajectory_arc", "kind": "path",
        "d": d_orb, "hull": h_orb, "fill": "none", "stroke": "#3B70A8", "stroke_width": 1.4,
        "opacity": 0.55, "above": [f"L00_b{k}" for k in range(6)],
    })
    # Crisp 4-point star glints in deep space sky
    for idx_s, (sx, sy, sr) in enumerate([(128, 76, 4.5), (274, 48, 3.2), (432, 92, 3.8), (820, 44, 3.5)]):
        st_pts = [
            (sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28),
            (sx + sr, sy), (sx + sr * 0.28, sy + sr * 0.28),
            (sx, sy + sr), (sx - sr * 0.28, sy + sr * 0.28),
            (sx - sr, sy), (sx - sr * 0.28, sy - sr * 0.28),
        ]
        l00_shapes.append({
            "id": f"L00_star_{idx_s}", "name": f"L00_space_star_{idx_s}", "kind": "polygon",
            "points": st_pts, "fill": "#D8E8FA", "opacity": 0.78,
            "above": ["L00_orbital_arc"],
        })

    # --- L01: Procedural Propulsion Exhaust Plume & Mach Shock Diamonds ---
    l01_shapes = [
        # Outer warm-amber exhaust envelope (smooth parabolic expansion!)
        local_path(
            "L01_plume_outer", "L01_exhaust_plume_outer",
            [
                ("M", (-368.0, -48.0)),
                ("C", (-455.0, -68.0), (-560.0, -62.0), (-645.0, 0.0)),
                ("C", (-560.0, 62.0), (-455.0, 68.0), (-368.0, 48.0)),
            ],
            fill="#E07A2F", opacity=0.86,
        ),
        # Mid bright solar-gold core envelope
        local_path(
            "L01_plume_mid", "L01_exhaust_plume_mid_core",
            [
                ("M", (-368.0, -34.0)),
                ("C", (-435.0, -44.0), (-515.0, -36.0), (-582.0, 0.0)),
                ("C", (-515.0, 36.0), (-435.0, 44.0), (-368.0, 34.0)),
            ],
            fill="#F6B84E", above=["L01_plume_outer"],
        ),
        # Inner incandescent plasma jet
        local_path(
            "L01_plume_inner", "L01_exhaust_plume_plasma_jet",
            [
                ("M", (-368.0, -21.0)),
                ("C", (-415.0, -23.0), (-468.0, -16.0), (-512.0, 0.0)),
                ("C", (-468.0, 16.0), (-415.0, 23.0), (-368.0, 21.0)),
            ],
            fill="#FFF7DC", above=["L01_plume_mid"],
        ),
        # 3 Analytical Mach Shock Diamonds along the supersonic plume centerline
        local_poly("L01_mach_1", "L01_mach_shock_diamond_1", [(-398.0, 0.0), (-422.0, -13.0), (-446.0, 0.0), (-422.0, 13.0)], fill="#FFFFFF", above=["L01_plume_inner"]),
        local_poly("L01_mach_2", "L01_mach_shock_diamond_2", [(-454.0, 0.0), (-476.0, -10.0), (-498.0, 0.0), (-476.0, 10.0)], fill="#FEF3C7", above=["L01_plume_inner"]),
        local_poly("L01_mach_3", "L01_mach_shock_diamond_3", [(-506.0, 0.0), (-524.0, -7.0), (-542.0, 0.0), (-524.0, 7.0)], fill="#FDE68A", above=["L01_plume_inner"]),
    ]

    # --- L02: Aft Engine Bay Skirt + 5 Independent 3D Parabolic Bell Nozzles ---
    l02_shapes = [
        # Dark carbon aft propulsion thrust skirt
        local_path(
            "L02_thrust_skirt", "L02_aft_engine_thrust_skirt",
            [
                ("M", (-334.0, -54.0)),
                ("L", (-310.0, -56.0)),
                ("L", (-310.0, 56.0)),
                ("L", (-334.0, 54.0)),
                ("C", (-342.0, 32.0), (-342.0, -32.0), (-334.0, -54.0)),
            ],
            fill="#1F2937",
        ),
    ]
    # 2 outer rear nozzles -> 2 mid-flank nozzles -> 1 center foreground gimbal nozzle (exact depth layering!)
    nozzle_specs = [
        ("L02_eng_top_outer", -334.0, -36.0, 36.0, 9.5, 16.5, -1),
        ("L02_eng_bot_outer", -334.0, 36.0, 36.0, 9.5, 16.5, 1),
        ("L02_eng_top_mid", -337.0, -18.5, 40.0, 10.2, 18.0, 0),
        ("L02_eng_bot_mid", -337.0, 18.5, 40.0, 10.2, 18.0, 0),
        ("L02_eng_center", -340.0, 0.0, 44.0, 11.0, 19.5, 0),
    ]
    prev_ids = ["L02_thrust_skirt"]
    for nid, xm, yc, length, rt, re, sh in nozzle_specs:
        n_shapes = bell_nozzle_shapes(nid, xm, yc, length, rt, re, shade_shift=sh)
        for ns in n_shapes:
            ns["above"] = list(dict.fromkeys(ns.get("above", []) + prev_ids))
        l02_shapes.extend(n_shapes)
        prev_ids = [s["id"] for s in n_shapes]

    # --- L03: Intact Continuous 2-Stage Fuselage Cylinder + Von Karman Ogive Payload Fairing ---
    # R = 56px main stage radius; fairing expands smoothly to R_fair = 64px at x=210..335, tapering cleanly via Cubic Bezier ogive to nose tip x=532!
    hull_cmds = [
        ("M", (-326.0, -56.0)),
        ("L", (175.0, -56.0)),
        # Smooth boat-tail expansion into wider payload fairing
        ("C", (192.0, -56.0), (206.0, -64.0), (226.0, -64.0)),
        ("L", (322.0, -64.0)),
        # Aerodynamic Von Karman / tangent ogive nosecone curve
        ("C", (405.0, -64.0), (484.0, -34.0), (532.0, 0.0)),
        ("C", (484.0, 34.0), (405.0, 64.0), (322.0, 64.0)),
        ("L", (226.0, 64.0)),
        ("C", (206.0, 64.0), (192.0, 56.0), (175.0, 56.0)),
        ("L", (-326.0, 56.0)),
    ]
    # 3D Cylindrical Shading: upper specular highlight band + lower metallic core shadow + underside bounce light!
    upper_sheen = [
        ("M", (-324.0, -48.0)),
        ("L", (176.0, -48.0)),
        ("C", (194.0, -48.0), (208.0, -55.0), (228.0, -55.0)),
        ("L", (322.0, -55.0)),
        ("C", (398.0, -55.0), (468.0, -28.0), (518.0, -2.5)),
        ("C", (464.0, -18.0), (392.0, -34.0), (322.0, -34.0)),
        ("L", (226.0, -34.0)),
        ("C", (206.0, -34.0), (192.0, -28.0), (174.0, -28.0)),
        ("L", (-324.0, -28.0)),
    ]
    lower_mid_shade = [
        ("M", (-326.0, 12.0)),
        ("L", (176.0, 12.0)),
        ("C", (194.0, 12.0), (208.0, 16.0), (228.0, 16.0)),
        ("L", (322.0, 16.0)),
        ("C", (400.0, 16.0), (474.0, 8.0), (528.0, 0.0)),
        ("C", (482.0, 34.0), (404.0, 64.0), (322.0, 64.0)),
        ("L", (226.0, 64.0)),
        ("C", (206.0, 64.0), (192.0, 56.0), (175.0, 56.0)),
        ("L", (-326.0, 56.0)),
    ]
    lower_deep_shade = [
        ("M", (-326.0, 34.0)),
        ("L", (175.0, 34.0)),
        ("C", (193.0, 34.0), (207.0, 41.0), (227.0, 41.0)),
        ("L", (322.0, 41.0)),
        ("C", (396.0, 41.0), (466.0, 22.0), (522.0, 3.0)),
        ("C", (480.0, 35.0), (404.0, 64.0), (322.0, 64.0)),
        ("L", (226.0, 64.0)),
        ("C", (206.0, 64.0), (192.0, 56.0), (175.0, 56.0)),
        ("L", (-326.0, 56.0)),
    ]
    l03_shapes = [
        local_path("L03_hull_base", "L03_main_vehicle_hull", hull_cmds, fill="#E8EDF2"),
        local_path("L03_hull_sheen", "L03_cylindrical_specular_highlight", upper_sheen, fill="#F8FAFC", above=["L03_hull_base"]),
        local_path("L03_hull_mid_shade", "L03_cylindrical_lower_midtone", lower_mid_shade, fill="#B8C2CC", above=["L03_hull_base"]),
        local_path("L03_hull_deep_shade", "L03_cylindrical_underside_shadow", lower_deep_shade, fill="#7D8A99", above=["L03_hull_mid_shade"]),
        # Dark titanium thermal nosecone cap
        local_path(
            "L03_nose_cap", "L03_thermal_nosecone_cap",
            [
                ("M", (501.0, -15.5)),
                ("C", (514.0, -10.0), (524.0, -4.5), (532.0, 0.0)),
                ("C", (524.0, 4.5), (514.0, 10.0), (501.0, 15.5)),
                ("C", (505.0, 6.0), (505.0, -6.0), (501.0, -15.5)),
            ],
            fill="#1E293B", above=["L03_hull_deep_shade", "L03_hull_sheen"],
        ),
    ]

    # --- L04: Carbon Interstage Ring, Tank Structural Flanges, Fairing Clamshell Seam & Raceway Conduit ---
    l04_shapes = [
        # Matte carbon-composite interstage separating Stage 1 & Stage 2 (x = 40..118)
        local_poly("L04_interstage_base", "L04_carbon_interstage_base", [(40.0, -56.0), (118.0, -56.0), (118.0, 56.0), (40.0, 56.0)], fill="#1E293B"),
        local_poly("L04_interstage_sheen", "L04_carbon_interstage_highlight", [(40.0, -46.0), (118.0, -46.0), (118.0, -24.0), (40.0, -24.0)], fill="#334155", above=["L04_interstage_base"]),
        local_poly("L04_interstage_shade", "L04_carbon_interstage_shadow", [(40.0, 22.0), (118.0, 22.0), (118.0, 56.0), (40.0, 56.0)], fill="#0F172A", above=["L04_interstage_base"]),
        # Accent aerospace-blue band on Stage 2 forward section (x = 152..170)
        local_poly("L04_s2_accent_band", "L04_stage2_orbital_accent_stripe", [(150.0, -56.0), (168.0, -56.0), (168.0, 56.0), (150.0, 56.0)], fill="#005B9E"),
        local_poly("L04_s2_accent_shade", "L04_stage2_accent_shadow", [(150.0, 20.0), (168.0, 20.0), (168.0, 56.0), (150.0, 56.0)], fill="#003966", above=["L04_s2_accent_band"]),
        # Stage 1 LOX/RP-1 structural weld rings & fairing separation seam
        local_path("L04_seam_aft", "L04_aft_tank_weld_ring", [("M", (-168.0, -56.0)), ("L", (-168.0, 56.0))], stroke="#64748B", stroke_width=1.4, closed=False),
        local_path("L04_seam_mid", "L04_mid_tank_weld_ring", [("M", (-18.0, -56.0)), ("L", (-18.0, 56.0))], stroke="#64748B", stroke_width=1.4, closed=False),
        local_path("L04_fairing_collar", "L04_fairing_separation_collar", [("M", (226.0, -64.0)), ("L", (226.0, 64.0))], stroke="#475569", stroke_width=2.0, closed=False),
        # Payload fairing longitudinal clamshell split line (exact curved axis along center of fairing!)
        local_path("L04_fairing_split", "L04_fairing_clamshell_seam", [("M", (226.0, 0.0)), ("L", (503.0, 0.0))], stroke="#64748B", stroke_width=1.35, closed=False),
        # Continuous avionics raceway conduit running along upper fuselage spine
        local_poly("L04_raceway_body", "L04_avionics_raceway_conduit", [(-318.0, -24.0), (212.0, -24.0), (218.0, -18.0), (-318.0, -18.0)], fill="#CBD5E1", above=["L04_interstage_sheen", "L04_s2_accent_band"]),
        local_poly("L04_raceway_shadow", "L04_avionics_raceway_shadow", [(-318.0, -18.0), (218.0, -18.0), (215.0, -14.5), (-318.0, -14.5)], fill="#64748B", above=["L04_raceway_body"]),
        # Fairing acoustic vents & umbilical access ports
        local_ellipse("L04_vent_1", "L04_fairing_acoustic_vent_1", 282.0, -32.0, 6.5, 4.0, fill="#334155"),
        local_ellipse("L04_vent_2", "L04_fairing_acoustic_vent_2", 282.0, 32.0, 6.5, 4.0, fill="#1E293B"),
        local_poly("L04_umbilical_panel", "L04_umbilical_quick_disconnect", [(-124.0, 18.0), (-92.0, 18.0), (-92.0, 34.0), (-124.0, 34.0)], fill="#334155", stroke="#1E293B", stroke_width=1.2),
    ]
    if include_text_boxes:
        p_stg = to_world(79.0, 9.0)
        l04_shapes.append({
            "id": "L04_text_STAGE_1",
            "name": "L04_text_STAGE_1",
            "kind": "text",
            "x": round(p_stg[0], 2),
            "y": round(p_stg[1], 2),
            "text": "STAGE-1",
            "font_size": 14.5,
            "font_family": "Bahnschrift",
            "font_weight": "bold",
            "fill": "#E2E8F0",
            "rotate_deg": PITCH_DEG,
            "text_anchor": "middle",
            "letter_spacing": 1.8,
            "above": ["L04_interstage_base", "L04_interstage_sheen", "L04_interstage_shade"],
        })

    # --- L05: 4 Independent Folded Titanium Landing Legs + 2 Upper Lattice Grid Fins ---
    l05_shapes: list[dict] = [
        # Upper dorsal folded landing leg (silhouette protruding slightly above booster!)
        local_path(
            "L05_leg_top_body", "L05_landing_leg_dorsal",
            [("M", (-330.0, -56.0)), ("L", (-188.0, -56.0)), ("L", (-214.0, -68.0)), ("C", (-260.0, -69.0), (-305.0, -66.0), (-330.0, -56.0))],
            fill="#334155",
        ),
        local_path(
            "L05_leg_top_hi", "L05_landing_leg_dorsal_bevel",
            [("M", (-326.0, -57.5)), ("L", (-215.0, -66.5)), ("L", (-202.0, -61.0)), ("L", (-324.0, -56.0))],
            fill="#64748B", above=["L05_leg_top_body"],
        ),
        # Lower ventral folded landing leg
        local_path(
            "L05_leg_bot_body", "L05_landing_leg_ventral",
            [("M", (-330.0, 56.0)), ("L", (-188.0, 56.0)), ("L", (-214.0, 68.0)), ("C", (-260.0, 69.0), (-305.0, 66.0), (-330.0, 56.0))],
            fill="#1E293B",
        ),
        local_path(
            "L05_leg_bot_hi", "L05_landing_leg_ventral_bevel",
            [("M", (-324.0, 56.5)), ("L", (-215.0, 63.0)), ("L", (-205.0, 58.0)), ("L", (-324.0, 56.0))],
            fill="#475569", above=["L05_leg_bot_body"],
        ),
        # Foreground side-mounted sculpted carbon-titanium landing leg (hero 3D component on side of Stage 1!)
        local_path(
            "L05_leg_side_shadow", "L05_landing_leg_side_cast_shadow",
            [("M", (-328.0, -16.0)), ("L", (-182.0, 4.0)), ("L", (-182.0, 14.0)), ("L", (-328.0, 34.0))],
            fill="#475569", opacity=0.45,
        ),
        local_path(
            "L05_leg_side_body", "L05_landing_leg_side_fairing",
            [
                ("M", (-329.0, -22.0)),
                ("C", (-270.0, -18.0), (-216.0, -10.0), (-186.0, -1.5)),
                ("L", (-186.0, 13.5)),
                ("C", (-216.0, 22.0), (-270.0, 28.0), (-329.0, 26.0)),
            ],
            fill="#283546", above=["L05_leg_side_shadow"],
        ),
        local_path(
            "L05_leg_side_bevel", "L05_landing_leg_side_upper_bevel",
            [
                ("M", (-326.0, -20.0)),
                ("C", (-270.0, -16.5), (-218.0, -9.0), (-190.0, -1.0)),
                ("L", (-190.0, 4.5)),
                ("C", (-220.0, -1.5), (-272.0, -6.5), (-326.0, -8.5)),
            ],
            fill="#64748B", above=["L05_leg_side_body"],
        ),
        local_path(
            "L05_leg_side_hinge", "L05_landing_leg_side_hinge_bracket",
            [("M", (-328.0, -12.0)), ("L", (-310.0, -12.0)), ("L", (-310.0, 16.0)), ("L", (-328.0, 16.0))],
            fill="#0F172A", above=["L05_leg_side_bevel"],
        ),
    ]
    # Add 2 deployed upper titanium lattice grid fins (mounted cleanly at interstage x=68!)
    l05_shapes.extend(grid_fin_shapes("L05_gridfin_top", 56.0, -56.0, 42.0, 38.0, dir_y=-1))
    l05_shapes.extend(grid_fin_shapes("L05_gridfin_bot", 56.0, 56.0, 42.0, 38.0, dir_y=1))

    # --- L06: Technical Details, RCS Thruster Pods, Telemetry Antennas & Payload Window ---
    l06_shapes = [
        # Cold-gas attitude-control RCS thruster pods near Stage 1 top
        local_poly("L06_rcs_top", "L06_rcs_thruster_pod_top", [(14.0, -56.0), (32.0, -56.0), (28.0, -64.0), (16.0, -64.0)], fill="#334155"),
        local_poly("L06_rcs_bot", "L06_rcs_thruster_pod_bot", [(14.0, 56.0), (32.0, 56.0), (28.0, 64.0), (16.0, 64.0)], fill="#1E293B"),
        # Forward telemetry blade antennas on fairing
        local_poly("L06_ant_1", "L06_telemetry_blade_antenna_1", [(238.0, -64.0), (249.0, -64.0), (240.0, -76.0), (235.0, -75.0)], fill="#E2E8F0"),
        local_poly("L06_ant_2", "L06_telemetry_blade_antenna_2", [(130.0, -56.0), (140.0, -56.0), (132.0, -66.0), (128.0, -65.0)], fill="#CBD5E1"),
        # Crisp amber safety hazard chevron decal near interstage separation plane
        local_path(
            "L06_sep_chevron_1", "L06_separation_hazard_chevron",
            [("M", (34.0, -14.0)), ("L", (22.0, 0.0)), ("L", (34.0, 14.0))],
            fill="none", stroke="#D97706", stroke_width=2.4, closed=False,
        ),
        local_path(
            "L06_sep_chevron_2", "L06_separation_hazard_bar",
            [("M", (38.0, -20.0)), ("L", (38.0, 20.0))],
            fill="none", stroke="#B45309", stroke_width=1.5, closed=False,
        ),
        # Payload fairing metallic latch pins along clamshell seam
        local_poly("L06_latch_1", "L06_fairing_latch_1", [(260.0, -2.6), (274.0, -2.6), (274.0, 2.6), (260.0, 2.6)], fill="#334155"),
        local_poly("L06_latch_2", "L06_fairing_latch_2", [(332.0, -2.6), (346.0, -2.6), (346.0, 2.6), (332.0, 2.6)], fill="#334155"),
        local_poly("L06_latch_3", "L06_fairing_latch_3", [(404.0, -2.6), (418.0, -2.6), (418.0, 2.6), (404.0, 2.6)], fill="#334155"),
    ]

    # --- L07: Pure Mathematical Mission Patch (Orbital Compass Emblem on Fairing) ---
    mx, my = 314.0, -28.0
    star4 = [
        (mx, my - 13.5), (mx + 3.4, my - 3.4), (mx + 13.5, my), (mx + 3.4, my + 3.4),
        (mx, my + 13.5), (mx - 3.4, my + 3.4), (mx - 13.5, my), (mx - 3.4, my - 3.4),
    ]
    l07_shapes = [
        local_ellipse("L07_patch_outer", "L07_mission_patch_outer_ring", mx, my, 20.0, 20.0, fill="#0B2240"),
        local_ellipse("L07_patch_orbit", "L07_mission_patch_orbit_ring", mx, my, 15.2, 8.2, fill="none", stroke="#F59E0B", stroke_width=1.8, above=["L07_patch_outer"]),
        local_poly("L07_patch_star", "L07_mission_patch_polar_star", star4, fill="#F8FAFC", above=["L07_patch_orbit"]),
    ]

    # --- L08: Native Rotated PowerPoint TextBoxes (`HTR-V1`, `ORBITAL`) ---
    l08_shapes: list[dict] = []
    if include_text_boxes:
        p_htr = to_world(-96.0, 11.0)
        p_orb = to_world(374.0, 34.0)
        l08_shapes.extend([
            {
                "id": "L08_text_HTR_V1",
                "name": "L08_text_HTR_V1",
                "kind": "text",
                "x": round(p_htr[0], 2),
                "y": round(p_htr[1], 2),
                "text": "HTR-V1",
                "font_size": 32.0,
                "font_family": "Bahnschrift",
                "font_weight": "bold",
                "fill": "#0F172A",
                "rotate_deg": PITCH_DEG,
                "text_anchor": "middle",
                "letter_spacing": 4.2,
            },
            {
                "id": "L08_text_ORBITAL",
                "name": "L08_text_ORBITAL",
                "kind": "text",
                "x": round(p_orb[0], 2),
                "y": round(p_orb[1], 2),
                "text": "ORBITAL",
                "font_size": 18.0,
                "font_family": "Bahnschrift",
                "font_weight": "bold",
                "fill": "#0B2240",
                "rotate_deg": PITCH_DEG,
                "text_anchor": "middle",
                "letter_spacing": 2.4,
            },
        ])

    layers = [
        {"id": "L00_stratosphere_backdrop", "name": "L00_stratosphere_backdrop", "z_index": 0, "shapes": l00_shapes},
        {"id": "L01_exhaust_plume_mach", "name": "L01_exhaust_plume_mach", "z_index": 1, "shapes": l01_shapes},
        {"id": "L02_aft_engine_cluster", "name": "L02_aft_engine_cluster", "z_index": 2, "shapes": l02_shapes},
        {"id": "L03_vehicle_fuselage_hull", "name": "L03_vehicle_fuselage_hull", "z_index": 3, "shapes": l03_shapes},
        {"id": "L04_interstage_and_seams", "name": "L04_interstage_and_seams", "z_index": 4, "shapes": l04_shapes},
        {"id": "L05_legs_and_grid_fins", "name": "L05_legs_and_grid_fins", "z_index": 5, "shapes": l05_shapes},
        {"id": "L06_rcs_antennas_details", "name": "L06_rcs_antennas_details", "z_index": 6, "shapes": l06_shapes},
        {"id": "L07_mission_patch", "name": "L07_mission_patch", "z_index": 7, "shapes": l07_shapes},
        {"id": "L08_native_rotated_text", "name": "L08_native_rotated_text", "z_index": 8, "shapes": l08_shapes},
    ]
    return {
        "title": "HTR-V1 Orbital Launch Vehicle (Original Pure Procedural PowerPoint Vector)",
        "viewBox": [0.0, 0.0, CANVAS_W, CANVAS_H],
        "layers": layers,
    }


def build_showcase_deck(out_dir: Path, work_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    raw_scene = build_orbital_rocket_scene(include_text_boxes=True)
    solved, dag_report = lp.solve_z_order_dag(raw_scene)

    # Exploded vehicle-only scene (L01..L08, tight viewBox so scale >= 0.85 -> all rotated TextBoxes >= 9.2pt!)
    vehicle_only = {
        **solved,
        "viewBox": [20.0, 120.0, 1210.0, 480.0],
        "layers": solved["layers"][1:],
    }

    svg_comp = lp.compile_layered_svg(solved, mode="composite")
    svg_expl = lp.compile_layered_svg(vehicle_only, mode="exploded", explode_dx=14.0, explode_dy=-20.0)
    (work_dir / "htr_orbital_composite.svg").write_text(svg_comp, encoding="utf-8")

    n_layers = dag_report["layer_count"]
    n_shapes = dag_report["total_shapes"]

    author = {
        "schema_version": "0.1",
        "project_id": "htr-v1-orbital-procedural-showcase",
        "revision": 1,
        "sources": [],
        "facts": {},
        "brief": {"audience": "public-showcase", "palette_id": "classic"},
        "pages": [
            # Slide 1: Full-bleed Composite (9 named <p:grpSp> layers + 3 native rotated TextBoxes, 0 bitmaps)
            {
                "id": "p1-composite",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p1-root",
                    "type": "column",
                    "padding": 0,
                    "children": [{
                        "id": "orbital-composite",
                        "type": "leaf",
                        "grow": 1,
                        "element": {
                            "type": "canvas_svg",
                            "role": "illustration",
                            "render_mode": "native",
                            "preserve_layer_groups": True,
                            "ungroup_root": False,
                            "svg": svg_comp,
                            "alt": "HTR-V1 Orbital Launch Vehicle pure procedural PowerPoint native vector artwork",
                        },
                    }],
                },
            },
            # Slide 2: Directly Selectable DISSASSEMBLED Canvas (ungroup_root=True, 0 outer group!)
            {
                "id": "p2-disassembled",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p2-root",
                    "type": "column",
                    "padding": 0,
                    "children": [{
                        "id": "orbital-direct",
                        "type": "leaf",
                        "grow": 1,
                        "element": {
                            "type": "canvas_svg",
                            "role": "illustration",
                            "render_mode": "native",
                            "preserve_layer_groups": False,
                            "ungroup_root": True,
                            "svg": svg_comp,
                            "alt": "HTR-V1 directly selectable flat native shapes and rotated TextBoxes",
                        },
                    }],
                },
            },
            # Slide 3: Exploded 8-Layer Vehicle Structural Assembly (all mechanical parts cleanly separated)
            {
                "id": "p3-exploded",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p3-root",
                    "type": "column",
                    "padding": [34, 20, 34, 20],
                    "gap": 8,
                    "children": [
                        {
                            "id": "p3-title",
                            "type": "leaf",
                            "element": {
                                "type": "text",
                                "role": "heading",
                                "text": f"HTR-V1 分体爆炸图（{n_layers} 语义图层 · {n_shapes} 原生对象 · 3 个旋转文本框 · 0 位图）",
                            },
                        },
                        {
                            "id": "p3-card",
                            "type": "column",
                            "height": 594,
                            "surface": {"fill": "#F8FAFC", "stroke": "#D8E1EC", "stroke_width": 1, "rx": 8},
                            "padding": 8,
                            "children": [{
                                "id": "p3-art",
                                "type": "leaf",
                                "height": 578,
                                "element": {
                                    "type": "canvas_svg",
                                    "role": "illustration",
                                    "render_mode": "native",
                                    "preserve_layer_groups": True,
                                    "ungroup_root": False,
                                    "svg": svg_expl,
                                    "alt": "HTR-V1 exploded 8-layer structural assembly",
                                },
                            }],
                        },
                    ],
                },
            },
        ],
    }

    author_path = work_dir / "htr_orbital_author.json"
    author_path.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
    built_dir = work_dir / "built-orbital"
    if built_dir.exists():
        shutil.rmtree(built_dir)
    staged_pptx = work_dir / "HTR_Procedural_Aerospace_Vector.pptx"
    for stale in (staged_pptx, Path(str(staged_pptx) + ".final-binding.json")):
        if stale.exists():
            stale.unlink()

    res = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(REPORT_ENGINE),
         "build", "--geometry-policy", "computed",
         "--input", str(author_path), "--output", str(built_dir), "--pptx", str(staged_pptx)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if res.returncode != 0:
        raise RuntimeError(f"report_engine build failed (rc={res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    pptx_path = out_dir / "HTR_Procedural_Aerospace_Vector.pptx"
    shutil.copy2(staged_pptx, pptx_path)

    return {
        "pptx": str(pptx_path),
        "pptx_bytes": pptx_path.stat().st_size,
        "svg_bytes": len(svg_comp.encode("utf-8")),
        "dag": dag_report,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "examples" / "ppt-engine-native-vector"))
    ap.add_argument("--work-dir", default=str(PROJECT_ROOT.parent / "tmp" / "20261221-readme-showcase"))
    args = ap.parse_args()
    summary = build_showcase_deck(Path(args.out_dir), Path(args.work_dir))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
