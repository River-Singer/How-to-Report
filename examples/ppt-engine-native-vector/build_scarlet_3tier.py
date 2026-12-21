"""3-Tier Escalating Stress Test Builder for `ppt-engine` (Remilia & Flandre Scarlet Fan Art).

Compiles three progressively harder anime illustration tiers into 100% pure native
PowerPoint DrawingML (.pptx, ZERO bitmaps `<p:pic> == 0`):
- Tier 1 (Line Art): Pure black ink -> 100% transparent `<a:noFill/>` open `<a:cubicBezTo>` curves.
- Tier 2 (Flat Cel): Flat solid fills (no perspective/gradients) -> seam-bled Cubic Bezier cel fills
  + crisp open-curve ink linework overlay (anime cel-layer architecture).
- Tier 3 (Key Visual / 原画): Complex lighting, perspective, cast shadows & gradients ->
  high-density Cubic Bezier regions with PER-REGION LEAST-SQUARES FITTED NATIVE `<linearGradient>`
  (`objectBoundingBox` -> real PowerPoint `<a:gradFill>`) + luminous `<radialGradient>` bloom overlays
  + crisp ink accents, strictly `<p:pic> == 0`.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape as _xml_escape

import cv2
import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
REPORT_ENGINE = SCRIPTS_DIR / "report_engine.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import presentation_curve_fit as pcf  # noqa: E402
import presentation_layered_polygons as lp  # noqa: E402


def _f(v: float) -> str:
    r = round(float(v), 2)
    return "0" if r == 0.0 else f"{r:.2f}".rstrip("0").rstrip(".")


def rgb_to_hex(rgb) -> str:
    r, g, b = [max(0, min(255, int(round(float(v))))) for v in rgb]
    return f"#{r:02X}{g:02X}{b:02X}"


def load_rgb(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGB"))


def extract_foreground_contours(mask_u8: np.ndarray) -> list[np.ndarray]:
    """Return ONLY true foreground contours (even RETR_TREE depth: outer bodies & islands inside holes).
    Never returns odd-depth hole boundaries (which would wrongly fill holes with parent color!)."""
    cnts, hier = cv2.findContours(mask_u8, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    if not cnts or hier is None:
        return []
    h0 = hier[0]
    out: list[np.ndarray] = []
    for idx, cc in enumerate(cnts):
        depth = 0
        par = int(h0[idx][3])
        while par != -1:
            depth += 1
            par = int(h0[par][3])
        if depth % 2 == 0:
            out.append(cc)
    return out


def zhang_suen_thinning_fast(binary_u8: np.ndarray) -> np.ndarray:
    img = np.pad((binary_u8 > 0).astype(np.uint8), 1, mode="constant", constant_values=0)

    def _sub(arr: np.ndarray, step: int) -> np.ndarray:
        P2, P3, P4 = arr[:-2, 1:-1], arr[:-2, 2:], arr[1:-1, 2:]
        P5, P6, P7 = arr[2:, 2:], arr[2:, 1:-1], arr[2:, :-2]
        P8, P9, C = arr[1:-1, :-2], arr[:-2, :-2], arr[1:-1, 1:-1]
        B = P2 + P3 + P4 + P5 + P6 + P7 + P8 + P9
        A = (
            ((P2 == 0) & (P3 == 1)).astype(np.uint8)
            + ((P3 == 0) & (P4 == 1)).astype(np.uint8)
            + ((P4 == 0) & (P5 == 1)).astype(np.uint8)
            + ((P5 == 0) & (P6 == 1)).astype(np.uint8)
            + ((P6 == 0) & (P7 == 1)).astype(np.uint8)
            + ((P7 == 0) & (P8 == 1)).astype(np.uint8)
            + ((P8 == 0) & (P9 == 1)).astype(np.uint8)
            + ((P9 == 0) & (P2 == 1)).astype(np.uint8)
        )
        m1, m2 = (P2 * P4 * P6, P4 * P6 * P8) if step == 1 else (P2 * P4 * P8, P2 * P6 * P8)
        return (C == 1) & (B >= 2) & (B <= 6) & (A == 1) & (m1 == 0) & (m2 == 0)

    for _ in range(45):
        r1 = _sub(img, 1)
        if np.any(r1):
            img[1:-1, 1:-1][r1] = 0
        r2 = _sub(img, 2)
        if np.any(r2):
            img[1:-1, 1:-1][r2] = 0
        if not (np.any(r1) or np.any(r2)):
            break
    return img[1:-1, 1:-1]


def run_report_engine_build(author: dict, work_dir: Path, out_pptx: Path, tag: str) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    author_path = work_dir / f"{tag}_author.json"
    author_path.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
    built_dir = work_dir / f"built_{tag}"
    if built_dir.exists():
        shutil.rmtree(built_dir)
    staged_pptx = work_dir / out_pptx.name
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
        raise RuntimeError(f"[{tag}] report_engine build failed (rc={res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    shutil.copy2(staged_pptx, out_pptx)


# ---------------------------------------------------------------------------
# TIER 1: Anime Line Art -> 100% Transparent Open Cubic-Bezier Curve Collection
# ---------------------------------------------------------------------------

def build_tier1_lineart(ref_path: Path, out_dir: Path, work_dir: Path, pptx_name: str) -> dict:
    rgb = load_rgb(ref_path)
    gray_raw = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    H, W = gray_raw.shape[:2]

    dark_px = np.where(gray_raw < 215)
    y0_c = max(0, int(dark_px[0].min()) - 14)
    y1_c = min(H, int(dark_px[0].max()) + 14)
    x0_c = max(0, int(dark_px[1].min()) - 14)
    x1_c = min(W, int(dark_px[1].max()) + 14)
    gray_crop = gray_raw[y0_c:y1_c, x0_c:x1_c]
    CH, CW = gray_crop.shape[:2]

    # Normalize working height to ~1150px before 2x upscale so detail stays consistent & within 3,500 element cap
    target_h = 820
    if CH > target_h:
        r = target_h / float(CH)
        gray_crop = cv2.resize(gray_crop, (max(16, int(round(CW * r))), target_h), interpolation=cv2.INTER_AREA)
        CH, CW = gray_crop.shape[:2]

    gray_clean = cv2.bilateralFilter(gray_crop, d=5, sigmaColor=16, sigmaSpace=2.5)
    UP = 2
    UH, UW = CH * UP, CW * UP
    gray_up = cv2.resize(gray_clean, (UW, UH), interpolation=cv2.INTER_CUBIC)
    gray_up_f = cv2.GaussianBlur(gray_up.astype(np.float32), (3, 3), 0.7)

    ink_mask = (gray_up_f < 210.0).astype(np.uint8) * 255
    dt = cv2.distanceTransform(ink_mask, cv2.DIST_L2, 5)
    skel = zhang_suen_thinning_fast(ink_mask)

    ys, xs = np.nonzero(skel)
    raw_strokes = pcf.decompose_skeleton_strokes(
        list(zip(xs.tolist(), ys.tolist())),
        spur_max_len=7,
        max_join_angle_deg=42.0,
        min_stroke_pts=5,
    )

    pad_x, pad_y = 32.0, 20.0
    scale_orig = min((1280.0 - 2 * pad_x) / float(CW), (720.0 - 2 * pad_y) / float(CH))
    scale_up = scale_orig / float(UP)
    ox = (1280.0 - CW * scale_orig) * 0.5
    oy = (720.0 - CH * scale_orig) * 0.5

    zones = [
        ("L01_remilia_wings_and_dress", 1, "#1E3A5F"),
        ("L02_remilia_head_and_cap", 2, "#B91C1C"),
        ("L03_flandre_crystal_wings", 3, "#7C3AED"),
        ("L04_flandre_head_and_dress", 4, "#B45309"),
        ("L05_ink_accents", 5, "#111827"),
    ]
    col_map = {z[0]: z[2] for z in zones}

    # Candidate open strokes scored by arc length so we stay safely within 2,400 curves (well below 3,500 cap!)
    candidates = []
    for pts_up, is_closed in raw_strokes:
        rads = [float(dt[int(py), int(px)]) for px, py in pts_up]
        grays = [float(gray_up[int(py), int(px)]) for px, py in pts_up]
        r_med = float(np.percentile(rads, 65))
        g_core = float(np.percentile(grays, 30))
        if len(pts_up) < 7 and g_core > 192.0:
            continue
        mapped = [(px * scale_up + ox, py * scale_up + oy) for px, py in pts_up]
        arc_px = sum(math.hypot(mapped[i + 1][0] - mapped[i][0], mapped[i + 1][1] - mapped[i][1]) for i in range(len(mapped) - 1))
        if arc_px < 2.2:
            continue
        candidates.append((arc_px, mapped, is_closed, r_med, g_core, pts_up))

    # Keep all substantial curves up to 2,200 to guarantee crisp speed & budget headroom
    candidates.sort(key=lambda t: -t[0])
    candidates = candidates[:2200]

    layer_ink: dict[str, list[dict]] = {z[0]: [] for z in zones}
    layer_col: dict[str, list[dict]] = {z[0]: [] for z in zones}
    total_cubics = 0
    total_lines = 0
    curve_seq = 0

    for arc_px, mapped, is_closed, r_med, g_core, pts_up in candidates:
        try:
            fitted = pcf.fit_cubic_bezier_path(
                mapped, closed=is_closed,
                error_tol=0.45, line_tol=0.30, corner_angle_deg=46.0,
                corner_scales=(3.0, 6.2), taubin_iters=4, resample_step=1.2,
            )
        except ValueError:
            continue
        sw = max(0.60, min(2.85, 2.0 * r_med * scale_up))
        ink_hex = "#14161D" if g_core <= 120 else ("#262933" if g_core <= 165 else "#505562")

        nx = (sum(p[0] for p in pts_up) / (len(pts_up) * UP)) / float(CW)
        ny = (sum(p[1] for p in pts_up) / (len(pts_up) * UP)) / float(CH)
        if nx < 0.505:
            if 0.24 <= nx <= 0.47 and ny < 0.285:
                lid = "L02_remilia_head_and_cap"
            else:
                lid = "L01_remilia_wings_and_dress"
        else:
            if nx >= 0.755 and ny < 0.52:
                lid = "L03_flandre_crystal_wings"
            else:
                lid = "L04_flandre_head_and_dress"

        curve_seq += 1
        rec = {
            "id": f"{lid}_c{curve_seq:04d}",
            "name": f"{lid}_curve_{curve_seq:04d}",
            "kind": "path",
            "d": fitted["d"],
            "hull": fitted["hull"],
            "fill": "none",
            "stroke": ink_hex,
            "stroke_width": round(sw, 2),
        }
        layer_ink[lid].append(rec)
        layer_col[lid].append({**rec, "stroke": col_map[lid]})
        total_cubics += fitted["cubic_count"]
        total_lines += fitted["line_count"]

    # Small solid dark ink accents (pupils, tiny dark bow cores)
    solid_mask = ((dt >= 4.2) & (gray_up_f < 120.0)).astype(np.uint8) * 255
    solid_mask = cv2.morphologyEx(solid_mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    cnts, _ = cv2.findContours(solid_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    solid_seq = 0
    for cc in sorted(cnts, key=cv2.contourArea, reverse=True)[:120]:
        if cv2.contourArea(cc) < 40.0:
            continue
        pts_c = [(float(p[0][0]) * scale_up + ox, float(p[0][1]) * scale_up + oy) for p in cc]
        try:
            fitted = pcf.fit_cubic_bezier_path(pts_c, closed=True, error_tol=0.35, line_tol=0.22, taubin_iters=3)
        except ValueError:
            continue
        solid_seq += 1
        rec_s = {
            "id": f"L05_s{solid_seq:03d}", "name": f"L05_accent_{solid_seq:03d}",
            "kind": "path", "d": fitted["d"], "hull": fitted["hull"],
            "fill": "#14161D", "stroke": "none",
        }
        layer_ink["L05_ink_accents"].append(rec_s)
        layer_col["L05_ink_accents"].append({**rec_s, "fill": "#111827"})
        total_cubics += fitted["cubic_count"]
        total_lines += fitted["line_count"]

    def make_scene(sdict: dict[str, list[dict]], title: str) -> dict:
        layers = [{"id": lid, "name": lid, "z_index": zi, "shapes": sdict[lid]} for lid, zi, _ in zones if sdict[lid]]
        return lp.validate_layered_scene({"title": title, "viewBox": [0.0, 0.0, 1280.0, 720.0], "layers": layers})

    svg_ink = lp.compile_layered_svg(make_scene(layer_ink, "Scarlet Sisters Open Curves"), mode="composite")
    svg_col = lp.compile_layered_svg(make_scene(layer_col, "Scarlet Sisters Colored Curves"), mode="composite")

    author = {
        "schema_version": "0.1", "project_id": "scarlet-tier1-lineart", "revision": 1,
        "sources": [], "facts": {}, "brief": {"audience": "engine-stress-test", "palette_id": "classic"},
        "pages": [
            {
                "id": "p1-direct", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r1", "type": "column", "padding": 0, "children": [{
                    "id": "t1-art", "type": "leaf", "grow": 1,
                    "element": {
                        "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                        "preserve_layer_groups": False, "ungroup_root": True,
                        "svg": svg_ink, "alt": "Tier 1 Scarlet Sisters open Bezier line art",
                    },
                }]},
            },
            {
                "id": "p2-cream", "kind": "layout", "layout_version": "0.1",
                "layout": {
                    "id": "r2", "type": "column", "padding": [30, 18, 30, 18], "gap": 6,
                    "children": [
                        {"id": "p2-t", "type": "leaf", "element": {"type": "text", "role": "heading", "text": f"强度一·线稿：暖色底板透明实证（{curve_seq} 条开放贝塞尔曲线 · 0 白色遮罩 · 0 位图）"}},
                        {"id": "p2-c", "type": "column", "height": 600, "surface": {"fill": "#F5EFE4", "stroke": "#DDD3C2", "stroke_width": 1, "rx": 8}, "padding": 8, "children": [{
                            "id": "t1-cream", "type": "leaf", "height": 584,
                            "element": {
                                "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                                "preserve_layer_groups": True, "ungroup_root": False,
                                "svg": svg_ink, "alt": "Tier 1 transparent curves on cream card",
                            },
                        }]},
                    ],
                },
            },
            {
                "id": "p3-color", "kind": "layout", "layout_version": "0.1",
                "layout": {
                    "id": "r3", "type": "column", "padding": [30, 18, 30, 18], "gap": 6,
                    "children": [
                        {"id": "p3-t", "type": "leaf", "element": {"type": "text", "role": "heading", "text": f"强度一·线稿：按角色与部件分色（{total_cubics} 条贝塞尔段 · 逐根独立可改色）"}},
                        {"id": "t1-col", "type": "leaf", "height": 600, "element": {
                            "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                            "preserve_layer_groups": True, "ungroup_root": False,
                            "svg": svg_col, "alt": "Tier 1 colored open curves",
                        }},
                    ],
                },
            },
        ],
    }
    pptx_path = out_dir / pptx_name
    run_report_engine_build(author, work_dir, pptx_path, "tier1")
    return {
        "tier": 1, "pptx": str(pptx_path), "pptx_bytes": pptx_path.stat().st_size,
        "open_curves": curve_seq, "solid_accents": solid_seq,
        "total_shapes": curve_seq + solid_seq, "total_cubics": total_cubics,
        "svg_bytes": len(svg_ink.encode("utf-8")),
    }


# ---------------------------------------------------------------------------
# TIER 2: Flat-Color Cel Illustration -> Layered Cubic Bezier Fills + Ink Overlay
# ---------------------------------------------------------------------------

def build_tier2_flat_cel(ref_path: Path, out_dir: Path, work_dir: Path, pptx_name: str) -> dict:
    rgb_orig = load_rgb(ref_path)
    # Work at clean 1280x720 16:9 canvas (fit preserve-aspect onto 1280x720)
    H0, W0 = rgb_orig.shape[:2]
    scale = min(1280.0 / W0, 720.0 / H0)
    nw, nh = int(round(W0 * scale)), int(round(H0 * scale))
    ox, oy = (1280.0 - nw) * 0.5, (720.0 - nh) * 0.5
    rgb = cv2.resize(rgb_orig, (nw, nh), interpolation=cv2.INTER_AREA)

    # 1. Edge-preserving flat cel quantization (kills JPEG noise while keeping razor-sharp cel edges!)
    smooth = cv2.bilateralFilter(rgb, d=9, sigmaColor=28, sigmaSpace=9)
    smooth = cv2.bilateralFilter(smooth, d=7, sigmaColor=22, sigmaSpace=7)
    lab = cv2.cvtColor(smooth, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)

    K = 26
    rng = np.random.default_rng(7)
    sample = lab[rng.choice(len(lab), size=min(45000, len(lab)), replace=False)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.4)
    _, _, centers = cv2.kmeans(sample, K, None, crit, 3, cv2.KMEANS_PP_CENTERS)

    dists = np.linalg.norm(lab[:, None, :] - centers[None, :, :], axis=2)
    labels = np.argmin(dists, axis=1).reshape(nh, nw).astype(np.uint8)
    # Median mode filter removes 1px anti-alias boundary speckle cleanly
    labels = cv2.medianBlur(labels, 3)

    # Compute exact median RGB for each cluster
    cluster_rgbs = []
    for k in range(K):
        m = labels == k
        cluster_rgbs.append(np.median(rgb[m], axis=0) if np.any(m) else np.array([128, 128, 128]))

    # Identify dominant background color for L00 base backing canvas
    counts = np.bincount(labels.ravel(), minlength=K)
    dom_k = int(np.argmax(counts))
    bg_hex = rgb_to_hex(cluster_rgbs[dom_k])

    # Extract clean connected components per cluster (using RETR_EXTERNAL + painter's area sort + seam bleed!)
    # Larger backing patches render FIRST with slight seam bleed, smaller detail fills paint cleanly ON TOP!
    raw_regions = []
    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    for k in range(K):
        mask = (labels == k).astype(np.uint8) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k_close)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k_open)
        # Extract ONLY even-depth foreground contours (outer + islands inside holes, NEVER holes!)
        cnts = extract_foreground_contours(mask)
        col_hex = rgb_to_hex(cluster_rgbs[k])
        for cc in cnts:
            area = float(cv2.contourArea(cc))
            if area < 14.0:
                continue
            pts = [(float(p[0][0]) + ox, float(p[0][1]) + oy) for p in cc]
            raw_regions.append((area, col_hex, pts))

    # Sort strictly largest-to-smallest (painter's order: big background/dress blocks -> medium hair/wings -> tiny eyes/gems!)
    raw_regions.sort(key=lambda t: -t[0])
    # Cap at 1,500 highest-impact flat regions so total SVG stays fast & well within 3,500 element budget
    kept_regions = raw_regions[:1500]

    bg_shapes = [{
        "id": "L00_backdrop_base", "name": "L00_backdrop_base", "kind": "polygon",
        "points": [(round(ox, 2), round(oy, 2)), (round(ox + nw, 2), round(oy, 2)), (round(ox + nw, 2), round(oy + nh, 2)), (round(ox, 2), round(oy + nh, 2))],
        "fill": bg_hex,
    }]
    macro_fills: list[dict] = []
    detail_fills: list[dict] = []
    total_cubics = 0
    seq = 0
    for area, col_hex, pts in kept_regions:
        # Seam-sealing bleed on macro/medium shapes eliminates PowerPoint hairline cracks!
        bleed = 0.65 if area >= 220.0 else (0.35 if area >= 45.0 else 0.0)
        pts_clean = pcf.deduplicate_points(pts, closed=True, min_step=0.8)
        if len(pts_clean) < 3:
            continue
        if bleed > 0.0:
            pts_clean = lp.apply_seam_bleed(pts_clean, bleed, clip_box=(ox, oy, ox + nw, oy + nh), miter_limit=1.8)
        e_tol = 0.85 if area >= 600.0 else (0.58 if area >= 100.0 else 0.42)
        l_tol = 0.65 if area >= 600.0 else 0.35
        try:
            fitted = pcf.fit_cubic_bezier_path(
                pts_clean, closed=True,
                error_tol=e_tol, line_tol=l_tol,
                corner_angle_deg=38.0, corner_scales=(4.0, 8.5),
                taubin_iters=5 if area >= 200 else 3,
                resample_step=1.5 if area >= 800 else 0.0,
            )
        except ValueError:
            continue
        if len(fitted["hull"]) < 3:
            continue
        seq += 1
        is_macro = area >= 450.0
        lid = "L01_cel_macro_fills" if is_macro else "L02_cel_detail_fills"
        rec = {
            "id": f"{lid}_{seq:04d}", "name": f"{lid}_patch_{seq:04d}",
            "kind": "path", "d": fitted["d"], "hull": fitted["hull"],
            "fill": col_hex, "stroke": "none",
        }
        if is_macro:
            macro_fills.append(rec)
        else:
            detail_fills.append(rec)
        total_cubics += fitted["cubic_count"]

    # 2. Extract crisp dark anime cel linework on top (L03_cel_ink_linework) via open-curve skeleton!
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    # Dark ink pixels (low luminance AND darker than local neighborhood -> avoids large black fills like bat wings!)
    local_mean = cv2.GaussianBlur(gray.astype(np.float32), (11, 11), 3.0)
    ink_bin = ((gray < 82) & ((local_mean - gray.astype(np.float32)) > 16.0)).astype(np.uint8) * 255
    dt = cv2.distanceTransform(ink_bin, cv2.DIST_L2, 5)
    skel = zhang_suen_thinning_fast(ink_bin)
    ys, xs = np.nonzero(skel)
    strokes = pcf.decompose_skeleton_strokes(list(zip(xs.tolist(), ys.tolist())), spur_max_len=4, max_join_angle_deg=42.0, min_stroke_pts=5)

    ink_cands = []
    for pts_s, is_c in strokes:
        mapped = [(float(px) + ox, float(py) + oy) for px, py in pts_s]
        arc = sum(math.hypot(mapped[i + 1][0] - mapped[i][0], mapped[i + 1][1] - mapped[i][1]) for i in range(len(mapped) - 1))
        if arc < 3.5:
            continue
        r_med = float(np.percentile([float(dt[int(py), int(px)]) for px, py in pts_s], 65))
        ink_cands.append((arc, mapped, is_c, r_med))
    ink_cands.sort(key=lambda t: -t[0])

    ink_shapes: list[dict] = []
    for idx_i, (arc, mapped, is_c, r_med) in enumerate(ink_cands[:750]):
        try:
            fitted = pcf.fit_cubic_bezier_path(mapped, closed=is_c, error_tol=0.48, line_tol=0.32, taubin_iters=3, resample_step=1.2)
        except ValueError:
            continue
        sw = max(0.75, min(2.4, 1.9 * r_med))
        ink_shapes.append({
            "id": f"L03_ink_{idx_i:04d}", "name": f"L03_ink_line_{idx_i:04d}",
            "kind": "path", "d": fitted["d"], "hull": fitted["hull"],
            "fill": "none", "stroke": "#18151E", "stroke_width": round(sw, 2),
        })
        total_cubics += fitted["cubic_count"]

    scene_full = lp.validate_layered_scene({
        "title": "Scarlet Sisters Tier 2 Flat Cel Illustration",
        "viewBox": [0.0, 0.0, 1280.0, 720.0],
        "layers": [
            {"id": "L00_backdrop", "name": "L00_backdrop", "z_index": 0, "shapes": bg_shapes},
            {"id": "L01_cel_macro_fills", "name": "L01_cel_macro_fills", "z_index": 1, "shapes": macro_fills},
            {"id": "L02_cel_detail_fills", "name": "L02_cel_detail_fills", "z_index": 2, "shapes": detail_fills},
            {"id": "L03_cel_ink_linework", "name": "L03_cel_ink_linework", "z_index": 3, "shapes": ink_shapes},
        ],
    })
    svg_full = lp.compile_layered_svg(scene_full, mode="composite")
    svg_fills_only = lp.compile_layered_svg(scene_full, mode="progressive", max_layer_index=2)
    svg_ink_only = lp.compile_layered_svg(
        lp.validate_layered_scene({
            "title": "Ink Only", "viewBox": [0.0, 0.0, 1280.0, 720.0],
            "layers": [{"id": "L03_cel_ink_linework", "name": "L03_cel_ink_linework", "z_index": 0, "shapes": ink_shapes}],
        }),
        mode="composite",
    )

    n_fills = len(bg_shapes) + len(macro_fills) + len(detail_fills)
    n_ink = len(ink_shapes)
    n_total = n_fills + n_ink

    author = {
        "schema_version": "0.1", "project_id": "scarlet-tier2-flat-cel", "revision": 1,
        "sources": [], "facts": {}, "brief": {"audience": "engine-stress-test", "palette_id": "classic"},
        "pages": [
            # Slide 1: Full-bleed composite (4 named <p:grpSp> cel layers, 0 bitmaps!)
            {
                "id": "p1-cel-composite", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r1", "type": "column", "padding": 0, "children": [{
                    "id": "t2-full", "type": "leaf", "grow": 1,
                    "element": {
                        "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                        "preserve_layer_groups": True, "ungroup_root": False,
                        "svg": svg_full, "alt": "Tier 2 Scarlet Sisters flat-color cel vector illustration",
                    },
                }]},
            },
            # Slide 2: Direct-select DISSASSEMBLED canvas (ungroup_root=True, Ctrl+A selects all fills & lines!)
            {
                "id": "p2-cel-direct", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r2", "type": "column", "padding": 0, "children": [{
                    "id": "t2-direct", "type": "leaf", "grow": 1,
                    "element": {
                        "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                        "preserve_layer_groups": False, "ungroup_root": True,
                        "svg": svg_full, "alt": "Tier 2 direct-select cel vector shapes",
                    },
                }]},
            },
            # Slide 3: Cel Production Layer Breakdown (Color Fills Layer vs Transparent Ink Linework Layer)
            {
                "id": "p3-cel-breakdown", "kind": "layout", "layout_version": "0.1",
                "layout": {
                    "id": "r3", "type": "column", "padding": [32, 22, 32, 22], "gap": 10,
                    "children": [
                        {"id": "p3-t", "type": "leaf", "element": {"type": "text", "role": "heading", "text": f"强度二·平涂插画：赛璐璐分层拆解（{n_fills} 色块填色 + {n_ink} 透明描边线稿 · 0 位图）"}},
                        {"id": "p3-row", "type": "row", "gap": 16, "grow": 1, "children": [
                            {
                                "id": "c-fill", "type": "column", "basis": 0, "grow": 1, "gap": 6,
                                "surface": {"fill": "#F8FAFC", "stroke": "#D8E1EC", "stroke_width": 1, "rx": 6}, "padding": 10,
                                "children": [
                                    {"id": "cf-l", "type": "leaf", "element": {"type": "text", "role": "caption", "text": f"色块层（L00–L02：{n_fills} 块纯色贝塞尔填色 + 接缝外扩防漏白）"}},
                                    {"id": "cf-s", "type": "leaf", "height": 490, "element": {"type": "canvas_svg", "role": "illustration", "render_mode": "native", "preserve_layer_groups": True, "svg": svg_fills_only, "alt": "Cel color fills layer"}},
                                ],
                            },
                            {
                                "id": "c-ink", "type": "column", "basis": 0, "grow": 1, "gap": 6,
                                "surface": {"fill": "#F8FAFC", "stroke": "#D8E1EC", "stroke_width": 1, "rx": 6}, "padding": 10,
                                "children": [
                                    {"id": "ci-l", "type": "leaf", "element": {"type": "text", "role": "caption", "text": f"线稿叠层（L03：{n_ink} 条透明开放曲线压盖缝隙）"}},
                                    {"id": "ci-s", "type": "leaf", "height": 490, "element": {"type": "canvas_svg", "role": "illustration", "render_mode": "native", "preserve_layer_groups": True, "svg": svg_ink_only, "alt": "Cel ink linework layer"}},
                                ],
                            },
                        ]},
                    ],
                },
            },
        ],
    }
    pptx_path = out_dir / pptx_name
    run_report_engine_build(author, work_dir, pptx_path, "tier2")
    return {
        "tier": 2, "pptx": str(pptx_path), "pptx_bytes": pptx_path.stat().st_size,
        "cel_fills": n_fills, "ink_curves": n_ink, "total_shapes": n_total,
        "total_cubics": total_cubics, "svg_bytes": len(svg_full.encode("utf-8")),
    }


# ---------------------------------------------------------------------------
# TIER 3: Complex Key Visual (Perspective + Shadows + Gradients) -> Native <a:gradFill>!
# ---------------------------------------------------------------------------

def fit_region_linear_gradient(
    rgb_img: np.ndarray,
    region_mask: np.ndarray,
    bbox: tuple[int, int, int, int],
    *,
    min_color_span: float = 16.0,
) -> dict | None:
    """Least-squares 2D linear RGB plane fit -> canonical SVG objectBoundingBox <linearGradient>.

    Maps region pixels into normalized [0,1]^2 bbox coordinates, fits RGB(u,v) = J*[u,v]^T + c0,
    extracts dominant gradient axis via SVD of J, and returns 3-stop native linearGradient spec
    convertible directly into PowerPoint `<a:gradFill><a:lin ang="..."/></a:gradFill>`!
    """
    bx, by, bw, bh = bbox
    if bw < 6 or bh < 6:
        return None
    sub_m = region_mask[by : by + bh, bx : bx + bw] > 0
    ys, xs = np.nonzero(sub_m)
    if len(xs) < 40:
        return None
    if len(xs) > 2500:
        step = max(1, len(xs) // 2500)
        xs, ys = xs[::step], ys[::step]

    u = xs.astype(np.float64) / max(1.0, float(bw - 1))
    v = ys.astype(np.float64) / max(1.0, float(bh - 1))
    cols = rgb_img[by + ys, bx + xs].astype(np.float64)  # (N, 3)

    # Fit linear model: [u, v, 1] @ W ≈ cols
    A = np.column_stack([u, v, np.ones_like(u)])
    try:
        W, _, _, _ = np.linalg.lstsq(A, cols, rcond=None)  # (3, 3): rows = [du, dv, c0], cols = [R, G, B]
    except np.linalg.LinAlgError:
        return None

    J = W[:2, :].T  # (3, 2): RGB gradient w.r.t. (u, v)
    # Top right singular vector of J gives principal direction in (u, v) of maximum color variation
    _, svals, vt = np.linalg.svd(J, full_matrices=False)
    if len(svals) == 0 or svals[0] < 4.0:
        return None
    du, dv = float(vt[0, 0]), float(vt[0, 1])
    norm = math.hypot(du, dv)
    if norm < 1e-6:
        return None
    du, dv = du / norm, dv / norm

    # Project normalized coordinates onto principal axis centered at (0.5, 0.5)
    proj = (u - 0.5) * du + (v - 0.5) * dv
    p05, p50, p95 = float(np.percentile(proj, 5)), float(np.percentile(proj, 50)), float(np.percentile(proj, 95))
    if p95 - p05 < 0.15:
        return None

    # Evaluate fitted RGB along axis endpoints
    def eval_rgb(p_val: float) -> np.ndarray:
        uu = 0.5 + p_val * du
        vv = 0.5 + p_val * dv
        return np.clip(uu * W[0] + vv * W[1] + W[2], 0.0, 255.0)

    c0 = eval_rgb(p05)
    c1 = eval_rgb(p50)
    c2 = eval_rgb(p95)
    span = float(np.linalg.norm(c2 - c0))
    if span < min_color_span:
        return None

    # Canonical SVG objectBoundingBox endpoints clamped cleanly to [0, 1]
    x1 = max(0.0, min(1.0, 0.5 + p05 * du))
    y1 = max(0.0, min(1.0, 0.5 + p05 * dv))
    x2 = max(0.0, min(1.0, 0.5 + p95 * du))
    y2 = max(0.0, min(1.0, 0.5 + p95 * dv))
    if math.hypot(x2 - x1, y2 - y1) < 0.08:
        return None

    return {
        "x1": round(x1 * 100.0, 1),
        "y1": round(y1 * 100.0, 1),
        "x2": round(x2 * 100.0, 1),
        "y2": round(y2 * 100.0, 1),
        "stops": [
            ("0%", rgb_to_hex(c0)),
            ("50%", rgb_to_hex(c1)),
            ("100%", rgb_to_hex(c2)),
        ],
        "span": round(span, 1),
    }


def build_tier3_key_visual_gradfill(ref_path: Path, out_dir: Path, work_dir: Path, pptx_name: str) -> dict:
    """Coarse-to-Fine Residual-Driven Native Vector Painting Pyramid (ZERO bitmaps):
    - L01 (Underpainting + Native Linear Gradients): K=18 coarse partition covering ~99% of canvas
      so NO bright face/window/reflection ever drops through to dark backdrop!
    - L02 (Midtone & Lighting Refinement): K=46 regions ranked by EXACT L1 residual reduction
      against the L01 rendered canvas (plus native `<a:gradFill>` where shaded!).
    - L03 (Crisp Unblurred Micro-Details): K=46 raw unblurred fine regions ranked by exact
      residual reduction & contrast (recovers anime eyes, crimson irises, speculars, crystals, stained glass!).
    - L04 (Zero-Edge Native Radial Blooms): `<radialGradient>` hitting 0% alpha at 64% (no oval edge!).
    - L05 (Subtle Crisp Contour Accents): thin contrast-weighted open Bezier strokes.
    """
    rgb_orig = load_rgb(ref_path)
    H0, W0 = rgb_orig.shape[:2]
    scale = min(1280.0 / W0, 720.0 / H0)
    nw, nh = int(round(W0 * scale)), int(round(H0 * scale))
    ox, oy = (1280.0 - nw) * 0.5, (720.0 - nh) * 0.5
    rgb = cv2.resize(rgb_orig, (nw, nh), interpolation=cv2.INTER_AREA)
    rgb_f = rgb.astype(np.float32)

    lab_raw = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    chroma_map = np.hypot(lab_raw[:, :, 1] - 128.0, lab_raw[:, :, 2] - 128.0)
    gray_f = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)

    def _wlab(arr_rgb: np.ndarray, chroma_boost: float = 1.25) -> np.ndarray:
        arr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        arr[:, :, 1] = 128.0 + (arr[:, :, 1] - 128.0) * chroma_boost
        arr[:, :, 2] = 128.0 + (arr[:, :, 2] - 128.0) * chroma_boost
        return arr.reshape(-1, 3)

    def _kmeans_labels(feat: np.ndarray, k_val: int, seed: int, probs: np.ndarray | None = None) -> np.ndarray:
        rng = np.random.default_rng(seed)
        idx = rng.choice(len(feat), size=min(55000, len(feat)), replace=False, p=probs)
        sample = feat[idx].astype(np.float32)
        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.4)
        _, _, centers = cv2.kmeans(sample, k_val, None, crit, 3, cv2.KMEANS_PP_CENTERS)
        out_l = np.empty(len(feat), dtype=np.uint8)
        for s0 in range(0, len(feat), 160000):
            sub = feat[s0 : s0 + 160000]
            d2 = np.sum((sub[:, None, :] - centers[None, :, :]) ** 2, axis=2)
            out_l[s0 : s0 + 160000] = np.argmin(d2, axis=1).astype(np.uint8)
        return out_l.reshape(nh, nw)

    smooth_coarse = cv2.bilateralFilter(rgb, d=11, sigmaColor=32, sigmaSpace=12)
    smooth_mid = cv2.bilateralFilter(rgb, d=7, sigmaColor=20, sigmaSpace=8)
    s_weights = (1.0 + 0.07 * chroma_map).reshape(-1)
    s_probs = s_weights / float(s_weights.sum())

    # Stage 1: Coarse 18-cluster complete base underpainting (~99% full coverage!)
    K1 = 18
    labels_c = cv2.medianBlur(_kmeans_labels(_wlab(smooth_coarse, 1.15), K1, seed=11, probs=s_probs), 3)
    dom_k = int(np.argmax(np.bincount(labels_c.ravel(), minlength=K1)))
    bg_rgb = np.median(rgb[labels_c == dom_k], axis=0)
    bg_hex = rgb_to_hex(bg_rgb)

    k_morph = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    coarse_cands = []
    for k in range(K1):
        m = (labels_c == k).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k_morph)
        cnts = extract_foreground_contours(m)
        for cc in cnts:
            area = float(cv2.contourArea(cc))
            if area < 30.0:
                continue
            bx, by, bw, bh = cv2.boundingRect(cc)
            sub_m = np.zeros((bh, bw), dtype=np.uint8)
            cv2.drawContours(sub_m, [cc - np.array([[[bx, by]]], dtype=cc.dtype)], -1, 255, thickness=cv2.FILLED)
            px = rgb[by : by + bh, bx : bx + bw][sub_m > 0]
            if len(px) < 10:
                continue
            c_rgb = np.median(px, axis=0)
            coarse_cands.append((area, c_rgb, rgb_to_hex(c_rgb), cc, (bx, by, bw, bh), k))

    # Keep top 420 largest coarse regions covering the entire canvas in strict Painter's Order
    coarse_cands.sort(key=lambda t: -t[0])
    kept_l1 = coarse_cands[:420]

    # Maintain an exact in-memory painted canvas so L02 & L03 pick shapes by TRUE L1 error reduction!
    canvas = np.empty((nh, nw, 3), dtype=np.float32)
    canvas[:, :] = bg_rgb.astype(np.float32)
    for area, c_rgb, _chex, cc, _bb, _k in kept_l1:
        cv2.drawContours(canvas, [cc], -1, tuple(float(v) for v in c_rgb), thickness=cv2.FILLED)

    # Stage 2: Fine 48-cluster partition (smoothed for L02 midtones, raw unblurred for L03 crisp micro-details!)
    K2 = 48
    wlab_mid = _wlab(smooth_mid, 1.35)
    rng2 = np.random.default_rng(29)
    idx2 = rng2.choice(len(wlab_mid), size=min(60000, len(wlab_mid)), replace=False, p=s_probs)
    crit2 = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 45, 0.35)
    _, _, centers2 = cv2.kmeans(wlab_mid[idx2].astype(np.float32), K2, None, crit2, 3, cv2.KMEANS_PP_CENTERS)

    def _assign2(feat: np.ndarray) -> np.ndarray:
        out_l = np.empty(len(feat), dtype=np.uint8)
        for s0 in range(0, len(feat), 160000):
            sub = feat[s0 : s0 + 160000]
            d2 = np.sum((sub[:, None, :] - centers2[None, :, :]) ** 2, axis=2)
            out_l[s0 : s0 + 160000] = np.argmin(d2, axis=1).astype(np.uint8)
        return out_l.reshape(nh, nw)

    labels_m = cv2.medianBlur(_assign2(wlab_mid), 3)
    labels_f = _assign2(_wlab(rgb, 1.35))

    def _score_contour_gain(cc: np.ndarray, cur_canvas: np.ndarray, min_mean_gain: float, chroma_boost_w: float) -> tuple[float, np.ndarray, tuple[int, int, int, int]] | None:
        bx, by, bw, bh = cv2.boundingRect(cc)
        if bw < 2 or bh < 2:
            return None
        sub_m = np.zeros((bh, bw), dtype=np.uint8)
        cv2.drawContours(sub_m, [cc - np.array([[[bx, by]]], dtype=cc.dtype)], -1, 255, thickness=cv2.FILLED)
        sel = sub_m > 0
        n_px = int(sel.sum())
        if n_px < 4:
            return None
        px_ref = rgb_f[by : by + bh, bx : bx + bw][sel]
        px_cur = cur_canvas[by : by + bh, bx : bx + bw][sel]
        c_rgb = np.median(px_ref, axis=0)
        err_before = np.abs(px_ref - px_cur).mean(axis=1)
        err_after = np.abs(px_ref - c_rgb[None, :]).mean(axis=1)
        gain_per_px = float((err_before - err_after).mean())
        if gain_per_px < min_mean_gain:
            return None
        ch_mean = float(chroma_map[by : by + bh, bx : bx + bw][sel].mean())
        # Total residual reduction weighted slightly by chroma salience (keeps eyes/crystals/spear/windows crisp!)
        score = float(n_px ** 0.72) * gain_per_px * (1.0 + chroma_boost_w * ch_mean)
        return score, c_rgb, (bx, by, bw, bh)

    # Extract L02 midtone & shading refinements (area >= 45)
    l2_cands = []
    for k in range(K2):
        m = (labels_m == k).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k_morph)
        cnts = extract_foreground_contours(m)
        for cc in cnts:
            area = float(cv2.contourArea(cc))
            if area < 45.0:
                continue
            scored = _score_contour_gain(cc, canvas, min_mean_gain=7.0, chroma_boost_w=0.015)
            if scored is None:
                continue
            score, c_rgb, bb = scored
            l2_cands.append((score, area, c_rgb, rgb_to_hex(c_rgb), cc, bb, k))

    l2_cands.sort(key=lambda t: -t[0])
    kept_l2 = sorted(l2_cands[:720], key=lambda t: -t[1])

    # Update painted canvas with L02 so L03 specifically targets remaining high-contrast residuals!
    for _sc, _area, c_rgb, _chex, cc, _bb, _k in kept_l2:
        cv2.drawContours(canvas, [cc], -1, tuple(float(v) for v in c_rgb), thickness=cv2.FILLED)

    # Extract L03 unblurred fine micro-details (4.5 <= area < 260) ranked by EXACT remaining error reduction!
    # Automatically rescues anime eyes, crimson irises, white eye highlights, crystals, lace & stained-glass panes!
    l3_cands = []
    for k in range(K2):
        m = (labels_f == k).astype(np.uint8) * 255
        cnts = extract_foreground_contours(m)
        for cc in cnts:
            area = float(cv2.contourArea(cc))
            if area < 4.5 or area >= 260.0:
                continue
            min_g = 14.0 if area < 15.0 else 9.0
            scored = _score_contour_gain(cc, canvas, min_mean_gain=min_g, chroma_boost_w=0.025)
            if scored is None:
                continue
            score, c_rgb, bb = scored
            l3_cands.append((score, area, c_rgb, rgb_to_hex(c_rgb), cc, bb, k))

    l3_cands.sort(key=lambda t: -t[0])
    kept_l3 = sorted(l3_cands[:640], key=lambda t: -t[1])

    grad_defs: list[str] = []
    layer_bg_paths: list[str] = []
    layer_mid_paths: list[str] = []
    layer_detail_paths: list[str] = []
    grad_count = 0
    total_cubics = 0
    total_shapes = 1  # L00 backdrop rect

    layer_bg_paths.append(
        f'    <polygon id="L00_canvas" data-pptx-shape-name="L00_canvas_backdrop" '
        f'fill="{bg_hex}" stroke="none" points="{_f(ox)},{_f(oy)} {_f(ox+nw)},{_f(oy)} {_f(ox+nw)},{_f(oy+nh)} {_f(ox)},{_f(oy+nh)}"/>'
    )

    def _emit_region(
        sid: str, sname: str, area: float, col_hex: str, cc: np.ndarray,
        bbox: tuple[int, int, int, int], label_map: np.ndarray, k_id: int,
        allow_grad: bool, is_fine: bool,
    ) -> str | None:
        nonlocal grad_count, total_cubics, total_shapes
        pts = [(float(p[0][0]) + ox, float(p[0][1]) + oy) for p in cc]
        pts = pcf.deduplicate_points(pts, closed=True, min_step=0.65 if is_fine else 0.9)
        if len(pts) < 3:
            return None
        bleed = 0.72 if area >= 260.0 else (0.35 if (area >= 55.0 and not is_fine) else 0.0)
        if bleed > 0.0:
            pts = lp.apply_seam_bleed(pts, bleed, clip_box=(ox, oy, ox + nw, oy + nh), miter_limit=1.8)
        e_tol = 1.05 if area >= 1000.0 else (0.70 if area >= 180.0 else (0.38 if is_fine else 0.52))
        l_tol = 0.80 if area >= 1000.0 else (0.28 if is_fine else 0.45)
        try:
            fitted = pcf.fit_cubic_bezier_path(
                pts, closed=True, error_tol=e_tol, line_tol=l_tol,
                corner_angle_deg=38.0, corner_scales=(3.5, 7.5) if is_fine else (4.5, 9.0),
                taubin_iters=2 if is_fine else (5 if area >= 240 else 3),
                resample_step=1.8 if area >= 1200 else 0.0,
            )
        except ValueError:
            return None
        if len(fitted["hull"]) < 3:
            return None

        fill_attr = col_hex
        if allow_grad and area >= 180.0 and grad_count < 185:
            loc_m = np.zeros((nh, nw), dtype=np.uint8)
            cv2.drawContours(loc_m, [cc], -1, 255, thickness=cv2.FILLED)
            loc_m = cv2.bitwise_and(loc_m, (label_map == k_id).astype(np.uint8) * 255)
            g_spec = fit_region_linear_gradient(rgb, loc_m, bbox, min_color_span=13.0)
            if g_spec is not None:
                grad_count += 1
                gid = f"lg_{grad_count:03d}"
                stops_xml = "".join(f'<stop offset="{off}" stop-color="{sc}"/>' for off, sc in g_spec["stops"])
                grad_defs.append(
                    f'    <linearGradient id="{gid}" gradientUnits="objectBoundingBox" '
                    f'x1="{g_spec["x1"]}%" y1="{g_spec["y1"]}%" x2="{g_spec["x2"]}%" y2="{g_spec["y2"]}%">'
                    f'{stops_xml}</linearGradient>'
                )
                fill_attr = f"url(#{gid})"

        d_esc = _xml_escape(fitted["d"])
        total_cubics += fitted["cubic_count"]
        total_shapes += 1
        return f'    <path id="{sid}" data-pptx-shape-name="{sname}" fill="{fill_attr}" stroke="none" d="{d_esc}"/>'

    for i, (area, _rgb, chex, cc, bb, kid) in enumerate(kept_l1):
        el = _emit_region(f"l1_{i:04d}", f"L01_base_{i:04d}", area, chex, cc, bb, labels_c, kid, allow_grad=True, is_fine=False)
        if el:
            layer_bg_paths.append(el)

    for i, (_sc, area, _rgb, chex, cc, bb, kid) in enumerate(kept_l2):
        el = _emit_region(f"l2_{i:04d}", f"L02_mid_{i:04d}", area, chex, cc, bb, labels_m, kid, allow_grad=True, is_fine=False)
        if el:
            layer_mid_paths.append(el)

    for i, (_sc, area, _rgb, chex, cc, bb, kid) in enumerate(kept_l3):
        el = _emit_region(f"l3_{i:04d}", f"L03_detail_{i:04d}", area, chex, cc, bb, labels_f, kid, allow_grad=False, is_fine=True)
        if el:
            layer_detail_paths.append(el)

    # L04: Seamless zero-edge radial light blooms (opacity hits 0% at offset=64%, inside PowerPoint's 70.7% rim!)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    bright_mask = ((hsv[:, :, 2] > 236) & (hsv[:, :, 1] > 55)).astype(np.uint8) * 255
    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    b_cnts, _ = cv2.findContours(bright_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    glow_paths: list[str] = []
    rad_count = 0
    for bc in sorted(b_cnts, key=cv2.contourArea, reverse=True)[:10]:
        if float(cv2.contourArea(bc)) < 110.0:
            continue
        bx, by, bw, bh = cv2.boundingRect(bc)
        cx_g = bx + bw * 0.5 + ox
        cy_g = by + bh * 0.5 + oy
        base_r = max(bw, bh) * 0.62
        rx_g = min(145.0, max(16.0, base_r))
        ry_g = min(145.0, max(16.0, base_r))
        sub_m = np.zeros((nh, nw), dtype=np.uint8)
        cv2.drawContours(sub_m, [bc], -1, 255, thickness=cv2.FILLED)
        g_col = rgb_to_hex(np.percentile(rgb[sub_m > 0], 88, axis=0))
        rad_count += 1
        rgid = f"rg_{rad_count:02d}"
        grad_defs.append(
            f'    <radialGradient id="{rgid}" gradientUnits="objectBoundingBox" cx="50%" cy="50%" r="50%">'
            f'<stop offset="0%" stop-color="{g_col}" stop-opacity="0.32"/>'
            f'<stop offset="28%" stop-color="{g_col}" stop-opacity="0.15"/>'
            f'<stop offset="50%" stop-color="{g_col}" stop-opacity="0.03"/>'
            f'<stop offset="64%" stop-color="{g_col}" stop-opacity="0"/>'
            f'<stop offset="100%" stop-color="{g_col}" stop-opacity="0"/>'
            f'</radialGradient>'
        )
        glow_paths.append(
            f'    <ellipse id="L04_glow_{rad_count:02d}" data-pptx-shape-name="L04_light_bloom_{rad_count:02d}" '
            f'cx="{_f(cx_g)}" cy="{_f(cy_g)}" rx="{_f(rx_g)}" ry="{_f(ry_g)}" fill="url(#{rgid})" stroke="none"/>'
        )
        total_shapes += 1

    # L05: Subtle thin dark contour accents (0.70–0.95px so delicate face/eyelash lines stay crisp without blobbing!)
    loc_m_blur = cv2.GaussianBlur(gray_f, (9, 9), 2.0)
    contrast_drop = loc_m_blur - gray_f
    edge_ink = ((gray_f < 105.0) & (contrast_drop > 22.0)).astype(np.uint8) * 255
    skel = zhang_suen_thinning_fast(edge_ink)
    ys, xs = np.nonzero(skel)
    strokes = pcf.decompose_skeleton_strokes(list(zip(xs.tolist(), ys.tolist())), spur_max_len=3, max_join_angle_deg=42.0, min_stroke_pts=4)
    acc_cands = []
    for pts_s, is_c in strokes:
        mapped = [(float(px) + ox, float(py) + oy) for px, py in pts_s]
        arc = sum(math.hypot(mapped[i + 1][0] - mapped[i][0], mapped[i + 1][1] - mapped[i][1]) for i in range(len(mapped) - 1))
        if arc < 4.5:
            continue
        mean_drop = float(np.mean([float(contrast_drop[int(py), int(px)]) for px, py in pts_s]))
        mean_loc = float(np.mean([float(loc_m_blur[int(py), int(px)]) for px, py in pts_s]))
        score = (arc ** 0.72) * (mean_drop ** 1.25) * (1.0 + 0.006 * mean_loc)
        acc_cands.append((score, arc, mapped, is_c))
    acc_cands.sort(key=lambda t: -t[0])

    accent_paths: list[str] = []
    for idx_a, (_sc, arc, mapped, is_c) in enumerate(acc_cands[:320]):
        try:
            fitted = pcf.fit_cubic_bezier_path(mapped, closed=is_c, error_tol=0.45, line_tol=0.30, taubin_iters=3, resample_step=1.2)
        except ValueError:
            continue
        d_esc = _xml_escape(fitted["d"])
        sw = 0.72 if arc < 18.0 else 0.92
        accent_paths.append(
            f'    <path id="L05_acc_{idx_a:03d}" data-pptx-shape-name="L05_contour_accent_{idx_a:03d}" '
            f'fill="none" stroke="#1A1220" stroke-width="{sw}" stroke-opacity="0.70" '
            f'stroke-linecap="round" stroke-linejoin="round" d="{d_esc}"/>'
        )
        total_cubics += fitted["cubic_count"]
        total_shapes += 1

    def compose_svg(include_layers: set[str]) -> str:
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">']
        if grad_defs:
            parts.append("  <defs>")
            parts.extend(grad_defs)
            parts.append("  </defs>")
        layer_map = [
            ("L01", "L01_perspective_and_lighting_gradients", layer_bg_paths),
            ("L02", "L02_midtone_shaded_structures", layer_mid_paths),
            ("L03", "L03_fine_details_and_cast_shadows", layer_detail_paths),
            ("L04", "L04_luminous_radial_glows", glow_paths),
            ("L05", "L05_ink_contour_accents", accent_paths),
        ]
        for key, lname, elems in layer_map:
            if key in include_layers and elems:
                parts.append(f'  <g id="{lname}" data-htr-layer="{lname}" data-pptx-object="group" data-pptx-shape-name="{lname}">')
                parts.extend(elems)
                parts.append("  </g>")
        parts.append("</svg>")
        return "\n".join(parts)

    svg_full = compose_svg({"L01", "L02", "L03", "L04", "L05"})
    svg_stage1 = compose_svg({"L01"})
    svg_stage2 = compose_svg({"L01", "L02"})

    author = {
        "schema_version": "0.1", "project_id": "scarlet-tier3-key-visual", "revision": 1,
        "sources": [], "facts": {}, "brief": {"audience": "engine-stress-test", "palette_id": "classic"},
        "pages": [
            # Slide 1: Full-bleed Pure Native Vector Key Visual with REAL PowerPoint <a:gradFill> (0 Bitmaps!)
            {
                "id": "p1-kv-native", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r1", "type": "column", "padding": 0, "children": [{
                    "id": "t3-full", "type": "leaf", "grow": 1,
                    "element": {
                        "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                        "preserve_layer_groups": True, "ungroup_root": False,
                        "svg": svg_full, "alt": "Tier 3 Scarlet Sisters key visual with native PowerPoint gradients and glows",
                    },
                }]},
            },
            # Slide 2: Direct-select DISSASSEMBLED canvas (Ctrl+A selects every gradient shape & glow!)
            {
                "id": "p2-kv-direct", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "r2", "type": "column", "padding": 0, "children": [{
                    "id": "t3-direct", "type": "leaf", "grow": 1,
                    "element": {
                        "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                        "preserve_layer_groups": False, "ungroup_root": True,
                        "svg": svg_full, "alt": "Tier 3 direct-select native gradient shapes",
                    },
                }]},
            },
            # Slide 3: Lighting & Perspective Layer Breakdown (Macro Gradients -> +Midtone Shading)
            {
                "id": "p3-kv-layers", "kind": "layout", "layout_version": "0.1",
                "layout": {
                    "id": "r3", "type": "column", "padding": [32, 22, 32, 22], "gap": 10,
                    "children": [
                        {"id": "p3-t", "type": "leaf", "element": {"type": "text", "role": "heading", "text": f"强度三·复杂原画：{grad_count} 线性渐变 + {rad_count} 径向光晕原生分层（{total_shapes} 形状 · 0 位图）"}},
                        {"id": "p3-row", "type": "row", "gap": 16, "grow": 1, "children": [
                            {
                                "id": "c-s1", "type": "column", "basis": 0, "grow": 1, "gap": 6,
                                "surface": {"fill": "#F8FAFC", "stroke": "#D8E1EC", "stroke_width": 1, "rx": 6}, "padding": 10,
                                "children": [
                                    {"id": "cs1-l", "type": "leaf", "element": {"type": "text", "role": "caption", "text": f"L01 透视底景与大面积线性渐变（{len(layer_bg_paths)} 块原生 <a:gradFill>）"}},
                                    {"id": "cs1-s", "type": "leaf", "height": 490, "element": {"type": "canvas_svg", "role": "illustration", "render_mode": "native", "preserve_layer_groups": True, "svg": svg_stage1, "alt": "Macro perspective gradient layer"}},
                                ],
                            },
                            {
                                "id": "c-s2", "type": "column", "basis": 0, "grow": 1, "gap": 6,
                                "surface": {"fill": "#F8FAFC", "stroke": "#D8E1EC", "stroke_width": 1, "rx": 6}, "padding": 10,
                                "children": [
                                    {"id": "cs2-l", "type": "leaf", "element": {"type": "text", "role": "caption", "text": f"+L02 人物与建筑中景明暗切面（累计 {len(layer_bg_paths)+len(layer_mid_paths)} 块原生矢量）"}},
                                    {"id": "cs2-s", "type": "leaf", "height": 490, "element": {"type": "canvas_svg", "role": "illustration", "render_mode": "native", "preserve_layer_groups": True, "svg": svg_stage2, "alt": "Midtone shaded structures layer"}},
                                ],
                            },
                        ]},
                    ],
                },
            },
        ],
    }
    pptx_path = out_dir / pptx_name
    run_report_engine_build(author, work_dir, pptx_path, "tier3")
    return {
        "tier": 3, "pptx": str(pptx_path), "pptx_bytes": pptx_path.stat().st_size,
        "total_shapes": total_shapes, "linear_gradients": grad_count, "radial_glows": rad_count,
        "ink_accents": len(accent_paths), "total_cubics": total_cubics,
        "svg_bytes": len(svg_full.encode("utf-8")),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier1-ref", required=True)
    ap.add_argument("--tier2-ref", required=True)
    ap.add_argument("--tier3-ref", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--tiers", default="1,2,3")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    work_dir = Path(args.work_dir)
    wanted = {int(x.strip()) for x in args.tiers.split(",") if x.strip()}
    res = []
    if 1 in wanted:
        res.append(build_tier1_lineart(Path(args.tier1_ref), out_dir, work_dir, "Scarlet_Sisters_01_LineArt_OpenCurves.pptx"))
    if 2 in wanted:
        res.append(build_tier2_flat_cel(Path(args.tier2_ref), out_dir, work_dir, "Scarlet_Sisters_02_FlatCel_Vector.pptx"))
    if 3 in wanted:
        res.append(build_tier3_key_visual_gradfill(Path(args.tier3_ref), out_dir, work_dir, "Scarlet_Sisters_03_KeyVisual_NativeGradFill.pptx"))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
