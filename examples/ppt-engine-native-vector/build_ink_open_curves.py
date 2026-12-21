"""Original AI Ink Line-Art -> Transparent Open Cubic-Bezier Curve Collection Showcase.

Demonstrates `ppt-engine` pure-stdlib curve synthesis pipeline (`presentation_curve_fit.py` +
`presentation_layered_polygons.py`):
- Extracts 1-pixel morphological ink skeleton & local stroke thickness (Distance Transform);
- Decomposes into flowing continuous strokes via `decompose_skeleton_strokes()` (smooth-continuation
  junction chaining keeps feathers, pine needles, and cloud scrolls intact across crossings);
- Fits silky-smooth native PowerPoint open `<a:cubicBezTo>` paths (`<a:noFill/>` + rounded strokes,
  zero opaque white cutout masks, zero bitmaps `<p:pic> == 0`);
- Emits 3 slides:
  1. Direct-select flat curve collection on white canvas (`ungroup_root=True`, 0 outer group!);
  2. Semantic layer groups on warm cream paper card (`#F5EFE4`) proving 100% transparency;
  3. Color-coded semantic zones (crane head/wings/legs, pine branch/needles, auspicious clouds).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
REPORT_ENGINE = SCRIPTS_DIR / "report_engine.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import presentation_curve_fit as pcf  # noqa: E402
import presentation_layered_polygons as lp  # noqa: E402


def zhang_suen_thinning_fast(binary_u8: np.ndarray) -> np.ndarray:
    """Vectorized Zhang-Suen morphological thinning (matches stdlib `pcf.thin_binary_grid`)."""
    img = np.pad((binary_u8 > 0).astype(np.uint8), 1, mode="constant", constant_values=0)

    def _sub(arr: np.ndarray, step: int) -> np.ndarray:
        P2 = arr[:-2, 1:-1]
        P3 = arr[:-2, 2:]
        P4 = arr[1:-1, 2:]
        P5 = arr[2:, 2:]
        P6 = arr[2:, 1:-1]
        P7 = arr[2:, :-2]
        P8 = arr[1:-1, :-2]
        P9 = arr[:-2, :-2]
        C = arr[1:-1, 1:-1]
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
        if step == 1:
            m1, m2 = P2 * P4 * P6, P4 * P6 * P8
        else:
            m1, m2 = P2 * P4 * P8, P2 * P6 * P8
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


def classify_crane_pine_zone(cx: float, cy: float, w: float, h: float) -> str:
    """Assign clean semantic artistic layers via exact normalized polygon regions."""
    nx, ny = cx / w, cy / h
    # 1. Auspicious swirling clouds: 3 clean cloud pockets strictly separated from pine branches & needles
    cloud_left = [(0.10, 0.705), (0.31, 0.705), (0.37, 0.688), (0.435, 0.702), (0.445, 0.765), (0.10, 0.765)]
    cloud_mid_r = [(0.655, 0.662), (0.785, 0.662), (0.785, 0.715), (0.655, 0.715)]
    cloud_bot_r = [(0.515, 0.782), (0.640, 0.778), (0.690, 0.785), (0.790, 0.745), (0.905, 0.745), (0.905, 0.895), (0.515, 0.895)]
    for poly in (cloud_left, cloud_mid_r, cloud_bot_r):
        if lp.point_in_polygon(nx, ny, poly):
            return "L01_auspicious_clouds"
    # 2. Crane head, beak & graceful curved neck (strictly stopping before front wing shoulder!)
    crane_head = [(0.13, 0.35), (0.335, 0.35), (0.365, 0.44), (0.375, 0.495), (0.25, 0.495), (0.13, 0.44)]
    if lp.point_in_polygon(nx, ny, crane_head):
        return "L04_crane_head_and_neck"
    # 3. Crane slender trailing legs extending diagonally down-right over pine
    if nx >= 0.54 and 0.515 <= ny <= 0.665 and (ny < 0.44 + 0.30 * nx):
        return "L03_crane_wings_and_body"
    # 4. Crane wings & body (above pine horizon)
    pine_split_y = 0.515 + 0.08 * max(0.0, nx - 0.35)
    if ny < pine_split_y:
        return "L03_crane_wings_and_body"
    # 5. Classical gnarled pine branch & needle fans
    return "L02_pine_branch_and_needles"


ZONES = [
    ("L01_auspicious_clouds", 1, "#B45309"),
    ("L02_pine_branch_and_needles", 2, "#0F766E"),
    ("L03_crane_wings_and_body", 3, "#1B365D"),
    ("L04_crane_head_and_neck", 4, "#B91C1C"),
    ("L05_ink_accents", 5, "#111827"),
]


def build_ink_showcase_deck(ref_path: Path, out_dir: Path, work_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    # PIL read avoids OpenCV issues with non-ASCII Windows paths
    from PIL import Image
    rgb = np.array(Image.open(ref_path).convert("RGB"))
    gray_raw = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    H, W = gray_raw.shape[:2]

    # Tight content bounding box so artwork fills the 16:9 canvas gracefully with generous margin
    dark_px = np.where(gray_raw < 215)
    y0_c = max(0, int(dark_px[0].min()) - 18)
    y1_c = min(H, int(dark_px[0].max()) + 18)
    x0_c = max(0, int(dark_px[1].min()) - 18)
    x1_c = min(W, int(dark_px[1].max()) + 18)
    gray_crop = gray_raw[y0_c:y1_c, x0_c:x1_c]
    CH, CW = gray_crop.shape[:2]

    gray_clean = cv2.bilateralFilter(gray_crop, d=5, sigmaColor=16, sigmaSpace=2.5)
    UP = 2
    UH, UW = CH * UP, CW * UP
    gray_up = cv2.resize(gray_clean, (UW, UH), interpolation=cv2.INTER_CUBIC)
    gray_up_f = cv2.GaussianBlur(gray_up.astype(np.float32), (3, 3), 0.7)

    ink_mask = (gray_up_f < 212.0).astype(np.uint8) * 255
    dt = cv2.distanceTransform(ink_mask, cv2.DIST_L2, 5)
    skel = zhang_suen_thinning_fast(ink_mask)

    ys, xs = np.nonzero(skel)
    skel_pts = list(zip(xs.tolist(), ys.tolist()))
    raw_strokes = pcf.decompose_skeleton_strokes(
        skel_pts,
        spur_max_len=7,
        max_join_angle_deg=42.0,
        min_stroke_pts=5,
    )

    # Fit cleanly into 1280x720 with balanced vertical breathing room
    pad_y = 26.0
    draw_h = 720.0 - 2.0 * pad_y
    scale_orig = draw_h / float(CH)
    scale_up = scale_orig / float(UP)
    draw_w = float(CW) * scale_orig
    ox = (1280.0 - draw_w) * 0.5
    oy = pad_y

    layer_ink: dict[str, list[dict]] = {lid: [] for lid, _, _ in ZONES}
    layer_col: dict[str, list[dict]] = {lid: [] for lid, _, _ in ZONES}
    col_map = {lid: col for lid, _, col in ZONES}

    total_cubics = 0
    total_lines = 0
    curve_seq = 0

    for pts_up, is_closed in raw_strokes:
        rads = [float(dt[int(py), int(px)]) for px, py in pts_up]
        grays = [float(gray_up[int(py), int(px)]) for px, py in pts_up]
        r_med = float(np.percentile(rads, 65))
        g_core = float(np.percentile(grays, 30))

        if len(pts_up) < 8 and g_core > 195.0:
            continue
        mapped = [(px * scale_up + ox, py * scale_up + oy) for px, py in pts_up]
        arc_px = sum(math.hypot(mapped[i + 1][0] - mapped[i][0], mapped[i + 1][1] - mapped[i][1]) for i in range(len(mapped) - 1))
        if arc_px < 1.9:
            continue

        try:
            fitted = pcf.fit_cubic_bezier_path(
                mapped,
                closed=is_closed,
                error_tol=0.40,
                line_tol=0.26,
                corner_angle_deg=46.0,
                corner_scales=(3.0, 6.2),
                taubin_iters=4,
                resample_step=1.1,
            )
        except ValueError:
            continue

        sw = max(0.65, min(2.90, 2.05 * r_med * scale_up))
        if g_core <= 115.0:
            ink_hex = "#14161D"
        elif g_core <= 155.0:
            ink_hex = "#242730"
        elif g_core <= 185.0:
            ink_hex = "#4B4F5B"
        else:
            ink_hex = "#737885"

        # Classify using FULL original image normalized coordinates for exact zone thresholds!
        cx_full = (sum(p[0] for p in pts_up) / (len(pts_up) * UP)) + x0_c
        cy_full = (sum(p[1] for p in pts_up) / (len(pts_up) * UP)) + y0_c
        lid = classify_crane_pine_zone(cx_full, cy_full, W, H)

        curve_seq += 1
        sid = f"{lid}_c{curve_seq:04d}"
        rec_ink = {
            "id": sid,
            "name": f"{lid}_curve_{curve_seq:04d}",
            "kind": "path",
            "d": fitted["d"],
            "hull": fitted["hull"],
            "fill": "none",
            "stroke": ink_hex,
            "stroke_width": round(sw, 2),
        }
        layer_ink[lid].append(rec_ink)
        layer_col[lid].append({**rec_ink, "stroke": col_map[lid]})
        total_cubics += fitted["cubic_count"]
        total_lines += fitted["line_count"]

    # Small solid dark ink accents (e.g., crane eye pupil & pine bark knots where dt >= 4.2)
    solid_mask = ((dt >= 4.2) & (gray_up_f < 135.0)).astype(np.uint8) * 255
    solid_mask = cv2.morphologyEx(solid_mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    cnts, _ = cv2.findContours(solid_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    solid_seq = 0
    for cc in cnts:
        if cv2.contourArea(cc) < 35.0:
            continue
        pts_c = [(float(p[0][0]) * scale_up + ox, float(p[0][1]) * scale_up + oy) for p in cc]
        try:
            fitted = pcf.fit_cubic_bezier_path(pts_c, closed=True, error_tol=0.32, line_tol=0.20, taubin_iters=3)
        except ValueError:
            continue
        solid_seq += 1
        rec_s = {
            "id": f"L05_solid_{solid_seq:03d}",
            "name": f"L05_ink_accent_{solid_seq:03d}",
            "kind": "path",
            "d": fitted["d"],
            "hull": fitted["hull"],
            "fill": "#14161D",
            "stroke": "none",
        }
        layer_ink["L05_ink_accents"].append(rec_s)
        layer_col["L05_ink_accents"].append({**rec_s, "fill": "#111827"})
        total_cubics += fitted["cubic_count"]
        total_lines += fitted["line_count"]

    def make_scene(sdict: dict[str, list[dict]], title: str) -> dict:
        layers = [
            {"id": lid, "name": lid, "z_index": zi, "shapes": sdict[lid]}
            for lid, zi, _ in ZONES if sdict[lid]
        ]
        return lp.validate_layered_scene({"title": title, "viewBox": [0.0, 0.0, 1280.0, 720.0], "layers": layers})

    scene_ink = make_scene(layer_ink, "Original Crane & Pine Open Cubic-Bezier Curve Collection")
    scene_col = make_scene(layer_col, "Original Crane & Pine Semantic-Colored Open Curves")
    svg_ink = lp.compile_layered_svg(scene_ink, mode="composite")
    svg_col = lp.compile_layered_svg(scene_col, mode="composite")
    (work_dir / "crane_open_curves.svg").write_text(svg_ink, encoding="utf-8")

    n_total = curve_seq + solid_seq
    n_groups = len(scene_ink["layers"])

    author = {
        "schema_version": "0.1",
        "project_id": "htr-original-ink-open-curves",
        "revision": 1,
        "sources": [],
        "facts": {},
        "brief": {"audience": "public-showcase", "palette_id": "classic"},
        "pages": [
            # Slide 1: ALL transparent open Bezier curves DIRECTLY on canvas (Ctrl+A selects every curve!)
            {
                "id": "p1-direct-curves",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p1-root",
                    "type": "column",
                    "padding": 0,
                    "children": [{
                        "id": "crane-curves",
                        "type": "leaf",
                        "grow": 1,
                        "element": {
                            "type": "canvas_svg",
                            "role": "illustration",
                            "render_mode": "native",
                            "preserve_layer_groups": False,
                            "ungroup_root": True,
                            "svg": svg_ink,
                            "alt": "Original pen-and-ink crane rendered as transparent directly selectable native PowerPoint open Cubic Bezier curves",
                        },
                    }],
                },
            },
            # Slide 2: Semantic layer groups on warm cream paper card (proves 100% transparency, 0 white masks!)
            {
                "id": "p2-transparent-layers",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p2-root",
                    "type": "column",
                    "padding": [32, 18, 32, 18],
                    "gap": 6,
                    "children": [
                        {
                            "id": "p2-title",
                            "type": "leaf",
                            "element": {
                                "type": "text",
                                "role": "heading",
                                "text": f"按画面语义分 {n_groups} 个命名图层组（宣纸米底验证零白色遮罩、100% 透明开放曲线）",
                            },
                        },
                        {
                            "id": "p2-card",
                            "type": "column",
                            "height": 600,
                            "surface": {"fill": "#F5EFE4", "stroke": "#DDD3C2", "stroke_width": 1, "rx": 8},
                            "padding": 8,
                            "children": [{
                                "id": "crane-layers",
                                "type": "leaf",
                                "height": 584,
                                "element": {
                                    "type": "canvas_svg",
                                    "role": "illustration",
                                    "render_mode": "native",
                                    "preserve_layer_groups": True,
                                    "ungroup_root": False,
                                    "svg": svg_ink,
                                    "alt": "Semantic layer groups of transparent open Bezier curves on warm cream paper",
                                },
                            }],
                        },
                    ],
                },
            },
            # Slide 3: Semantic-colored open Bezier curves (head=red, wings=navy, pine=teal, clouds=amber)
            {
                "id": "p3-colored-curves",
                "kind": "layout",
                "layout_version": "0.1",
                "layout": {
                    "id": "p3-root",
                    "type": "column",
                    "padding": [32, 18, 32, 18],
                    "gap": 6,
                    "children": [
                        {
                            "id": "p3-title",
                            "type": "leaf",
                            "element": {
                                "type": "text",
                                "role": "heading",
                                "text": f"开放贝塞尔曲线集按主体着色（{curve_seq} 条独立透明曲线 · {total_cubics} 条贝塞尔段 · 0 位图）",
                            },
                        },
                        {
                            "id": "p3-art",
                            "type": "leaf",
                            "height": 600,
                            "element": {
                                "type": "canvas_svg",
                                "role": "illustration",
                                "render_mode": "native",
                                "preserve_layer_groups": True,
                                "ungroup_root": False,
                                "svg": svg_col,
                                "alt": "Semantic-colored transparent open Cubic Bezier curve collection",
                            },
                        },
                    ],
                },
            },
        ],
    }

    author_path = work_dir / "crane_open_author.json"
    author_path.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
    built_dir = work_dir / "built-crane"
    if built_dir.exists():
        shutil.rmtree(built_dir)
    staged_pptx = work_dir / "HTR_Original_Ink_Open_Curves.pptx"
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
    pptx_path = out_dir / "HTR_Original_Ink_Open_Curves.pptx"
    shutil.copy2(staged_pptx, pptx_path)

    return {
        "pptx": str(pptx_path),
        "pptx_bytes": pptx_path.stat().st_size,
        "svg_bytes": len(svg_ink.encode("utf-8")),
        "open_curves": curve_seq,
        "solid_accents": solid_seq,
        "total_shapes": n_total,
        "total_cubics": total_cubics,
        "total_lines": total_lines,
        "layers": [{"id": l["id"], "shape_count": len(l["shapes"])} for l in scene_ink["layers"]],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True, help="Path to clean black-on-white ink line-art image")
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "examples" / "ppt-engine-native-vector"))
    ap.add_argument("--work-dir", default=str(PROJECT_ROOT.parent / "tmp" / "20261221-readme-showcase"))
    args = ap.parse_args()
    print(json.dumps(build_ink_showcase_deck(Path(args.ref), Path(args.out_dir), Path(args.work_dir)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
