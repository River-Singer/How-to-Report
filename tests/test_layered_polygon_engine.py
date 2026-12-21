"""Native layered polygon illustration engine, Z-order containment DAG, bleed expansion, and PPTX group emission."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import math
import presentation_canvas_svg as csvg
import presentation_curve_fit as pcf
import presentation_layered_polygons as lp

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


class LayeredPolygonEngineTests(unittest.TestCase):
    def test_z_order_dag_orders_outer_below_contained_inner_and_preserves_layers(self):
        # Deliberately pass inner star BEFORE middle circle BEFORE outer fuselage bar inside one layer
        scene = {
            "viewBox": [0, 0, 200, 100],
            "layers": [
                {
                    "id": "L01_markings",
                    "name": "L01_markings",
                    "z_index": 1,
                    "shapes": [
                        {"id": "star", "points": [[95, 45], [105, 45], [105, 55], [95, 55]], "fill": "#FFFFFF"},
                        {"id": "ring", "points": [[80, 30], [120, 30], [120, 70], [80, 70]], "fill": "#0A2B55"},
                        {"id": "bar", "points": [[50, 20], [150, 20], [150, 80], [50, 80]], "fill": "#D8DCE0"},
                    ],
                },
                {
                    "id": "L00_backdrop",
                    "name": "L00_backdrop",
                    "z_index": 0,
                    "shapes": [
                        {"id": "bg", "points": [[0, 0], [200, 0], [200, 100], [0, 100]], "fill": "#003B71"},
                    ],
                },
            ],
        }
        solved, report = lp.solve_z_order_dag(scene)
        self.assertEqual([l["id"] for l in solved["layers"]], ["L00_backdrop", "L01_markings"])
        self.assertEqual([s["id"] for s in solved["layers"][1]["shapes"]], ["bar", "ring", "star"])
        self.assertGreaterEqual(report["containment_edges"], 3)
        self.assertEqual(report["cycle_breaks"], [])

    def test_seam_bleed_expands_outward_without_spiking_acute_corners(self):
        # Sharp acute triangle (aircraft nose tip at x=200, y=50)
        tri = [(0.0, 40.0), (200.0, 50.0), (0.0, 60.0)]
        expanded = lp.apply_seam_bleed(tri, bleed_px=1.5, clip_box=(0.0, 0.0, 220.0, 100.0), miter_limit=2.0)
        self.assertGreater(lp.polygon_area(expanded), lp.polygon_area(tri))
        # Acute tip shift must remain capped by miter_limit * bleed_px = 3.0px
        self.assertLessEqual(expanded[1][0] - tri[1][0], 3.01)

    def test_high_density_native_illustration_budget_and_layer_groups_in_pptx(self):
        # Build a 2-layer scene with 1,600 small polygons (> standard 1,500 limit, within native illustration 3,500 tier)
        bg_layer = {
            "id": "L00_backdrop",
            "name": "L00_backdrop",
            "z_index": 0,
            "shapes": [
                {"id": "band_navy", "name": "L00_band_navy", "points": [[0, 0], [1280, 0], [1280, 720], [0, 720]], "fill": "#0B2545"},
                {"id": "band_white", "name": "L00_band_white", "points": [[0, 220], [1280, 100], [1280, 420], [0, 540]], "fill": "#FFFFFF"},
            ],
        }
        facets = []
        for idx in range(1600):
            r, col = divmod(idx, 40)
            x, y = 100.0 + col * 20.0, 100.0 + r * 12.0
            facets.append({
                "id": f"facet_{idx:04d}",
                "name": f"L01_facet_{idx:04d}",
                "points": [[x, y], [x + 18.0, y], [x + 18.0, y + 10.0], [x, y + 10.0]],
                "fill": "#88929B" if idx % 2 == 0 else "#D2D7DC",
            })
        scene = {
            "viewBox": [0, 0, 1280, 720],
            "layers": [
                bg_layer,
                {"id": "L01_facets", "name": "L01_facets", "z_index": 1, "shapes": facets},
            ],
        }
        svg = lp.compile_layered_svg(scene, mode="composite")

        # Diagram role must still enforce standard 1,500 element cap
        with self.assertRaises(csvg.CanvasSvgError):
            csvg.inspect_canvas_svg({"svg": svg, "role": "diagram", "render_mode": "native"})

        # Explicit illustration + native mode unlocks 3,500 budget and preserves nested layer groups
        info = csvg.inspect_canvas_svg({"svg": svg, "role": "illustration", "render_mode": "native"})
        self.assertEqual(info["editability"], "native_shapes")

        # Compile small 3-layer scene end-to-end into a real PPTX and verify nested <p:grpSp> + Selection Pane names + 0 <p:pic>
        small_scene = {
            "viewBox": [0, 0, 1280, 720],
            "layers": [
                bg_layer,
                {
                    "id": "L01_fuselage",
                    "name": "L01_fuselage",
                    "z_index": 1,
                    "shapes": [
                        {"id": "hull_main", "name": "L01_hull_main", "points": [[200, 340], [1050, 260], [1080, 310], [220, 410]], "fill": "#E4E7EA", "bleed_px": 1.0},
                    ],
                },
                {
                    "id": "L02_markings",
                    "name": "L02_markings",
                    "z_index": 2,
                    "shapes": [
                        {"id": "insignia_outer", "name": "L02_insignia_outer", "points": [[480, 320], [540, 315], [540, 355], [480, 360]], "fill": "#0A2B55"},
                        {"id": "insignia_core", "name": "L02_insignia_core", "points": [[500, 330], [520, 328], [520, 345], [500, 347]], "fill": "#FFFFFF"},
                    ],
                },
            ],
        }
        solved, _ = lp.solve_z_order_dag(small_scene)
        small_svg = lp.compile_layered_svg(solved, mode="composite")

        with tempfile.TemporaryDirectory(prefix="layered-poly-pptx-") as td:
            td_path = Path(td)
            author = {
                "schema_version": "0.1",
                "project_id": "layered-poly-test",
                "revision": 1,
                "sources": [],
                "facts": {},
                "brief": {"audience": "engine-test", "palette_id": "classic"},
                "pages": [{
                    "id": "p1-art",
                    "kind": "layout",
                    "layout_version": "0.1",
                    "layout": {
                        "id": "root",
                        "type": "column",
                        "padding": 0,
                        "children": [{
                            "id": "aircraft-art",
                            "type": "leaf",
                            "grow": 1,
                            "element": {
                                "type": "canvas_svg",
                                "role": "illustration",
                                "render_mode": "native",
                                "preserve_layer_groups": True,
                                "svg": small_svg,
                                "alt": "layered native polygon test",
                            },
                        }],
                    },
                }],
            }
            ap = td_path / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            pptx = td_path / "out.pptx"
            res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                 "build", "--geometry-policy", "computed", "--input", str(ap),
                 "--output", str(td_path / "built"), "--pptx", str(pptx)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                pics = slide.findall(f".//{{{NS_P}}}pic")
                self.assertEqual(len(pics), 0)
                grp_names = [
                    g.find(f"./{{{NS_P}}}nvGrpSpPr/{{{NS_P}}}cNvPr").attrib.get("name")
                    for g in slide.findall(f".//{{{NS_P}}}grpSp")
                ]
                for expected in ("L00_backdrop", "L01_fuselage", "L02_markings"):
                    self.assertIn(expected, grp_names)
                # Verify exact painter's order in slide XML: L00 before L01 before L02
                self.assertLess(grp_names.index("L00_backdrop"), grp_names.index("L01_fuselage"))
                self.assertLess(grp_names.index("L01_fuselage"), grp_names.index("L02_markings"))
                sp_names = [
                    sp.find(f"./{{{NS_P}}}nvSpPr/{{{NS_P}}}cNvPr").attrib.get("name")
                    for sp in slide.findall(f".//{{{NS_P}}}sp")
                ]
                self.assertIn("L01_hull_main", sp_names)
                self.assertIn("L02_insignia_outer", sp_names)
                self.assertIn("L02_insignia_core", sp_names)
                self.assertLess(sp_names.index("L02_insignia_outer"), sp_names.index("L02_insignia_core"))

    def test_progressive_wireframe_and_exploded_compile_modes(self):
        scene = {
            "viewBox": [0, 0, 200, 100],
            "layers": [
                {"id": "L00_bg", "name": "L00_bg", "z_index": 0, "shapes": [{"id": "s0", "points": [[0, 0], [200, 0], [200, 100], [0, 100]], "fill": "#003058"}]},
                {"id": "L01_mid", "name": "L01_mid", "z_index": 1, "shapes": [{"id": "s1", "points": [[40, 20], [160, 20], [160, 80], [40, 80]], "fill": "#E6E7E9"}]},
                {"id": "L02_top", "name": "L02_top", "z_index": 2, "shapes": [{"id": "s2", "points": [[80, 35], [120, 35], [120, 65], [80, 65]], "fill": "#22262C"}]},
            ],
        }
        prog = lp.compile_layered_svg(scene, mode="progressive", max_layer_index=1)
        self.assertIn('data-htr-layer="L00_bg"', prog)
        self.assertIn('data-htr-layer="L01_mid"', prog)
        self.assertNotIn('data-htr-layer="L02_top"', prog)

        wire = lp.compile_layered_svg(scene, mode="wireframe", wireframe_stroke="#0F294A")
        self.assertIn('stroke="#0F294A"', wire)
        self.assertIn('fill-opacity="0.14"', wire)

        expl = lp.compile_layered_svg(scene, mode="exploded", explode_dx=15.0, explode_dy=-10.0)
        self.assertIn('transform="translate(15 -10)"', expl)
        self.assertIn('transform="translate(30 -20)"', expl)
        self.assertIn('viewBox="0 -20 230 120"', expl)

    def test_curve_fit_taubin_corners_schneider_bezier_and_pptx_cubicbezto(self):
        # 1. Noisy staircase along a straight wing edge + curved nose arc:
        #    Must reject 1px jitter as corners, collapse straight edge to 1 'L', and fit smooth 'C' arc!
        pts = []
        # Straight bottom edge with +/-0.7px staircase jitter (120px long)
        for i in range(60):
            x = i * 2.0
            y = 100.0 + (0.6 if i % 2 == 0 else -0.6)
            pts.append((x, y))
        # Smooth semicircular nose arc from (120, 100) to (120, 20)
        for i in range(1, 32):
            ang = math.pi * 0.5 - math.pi * (i / 32.0)
            pts.append((120.0 + 40.0 * math.cos(ang), 60.0 + 40.0 * math.sin(ang)))
        # Straight top edge back to (0, 20)
        for i in range(60):
            x = 120.0 - i * 2.0
            y = 20.0 + (0.5 if i % 2 == 0 else -0.5)
            pts.append((x, y))
        # Straight left closing edge
        for i in range(1, 20):
            pts.append((0.0, 20.0 + i * 4.0))

        fitted = pcf.fit_cubic_bezier_path(
            pts, closed=True, error_tol=0.65, line_tol=0.75, corner_angle_deg=42.0, taubin_iters=5
        )
        # Dramatic compression: 170 noisy points -> <= 12 smooth Line+Cubic segments!
        self.assertLessEqual(fitted["line_count"] + fitted["cubic_count"], 12)
        self.assertGreaterEqual(fitted["cubic_count"], 2)
        self.assertIn(" C ", fitted["d"])

        # 2. Sub-pixel Marching Squares on a smooth circle distance field (sub-pixel accuracy!)
        N = 48
        cx, cy, R = 24.0, 24.0, 14.35
        grid = [[math.hypot(x - cx, y - cy) - R for x in range(N)] for y in range(N)]
        loops = pcf.extract_subpixel_isocontours(grid, level=0.0, inside_below=True)
        self.assertEqual(len(loops), 1)
        radii = [math.hypot(px - cx, py - cy) for px, py in loops[0]]
        max_rad_err = max(abs(r - R) for r in radii)
        self.assertLess(max_rad_err, 0.12)

        # 3. Tapered calligraphic ribbon path & analytical parametric curve
        ribbon = pcf.build_tapered_ribbon_path([
            (10.0, 10.0, 0.4), (40.0, 18.0, 2.6), (80.0, 42.0, 1.8), (110.0, 75.0, 0.3),
        ])
        self.assertGreaterEqual(ribbon["cubic_count"], 2)
        sine = pcf.fit_parametric_curve(lambda t: (t * 200.0, 50.0 + 30.0 * math.sin(t * math.pi)), 0.0, 1.0, closed=False)
        self.assertGreaterEqual(sine["cubic_count"], 1)
        self.assertFalse(sine["d"].endswith("Z"))

        # 4. End-to-end PPTX emission emits native <a:cubicBezTo> with 0 <p:pic>!
        scene = {
            "viewBox": [0, 0, 240, 120],
            "layers": [{
                "id": "L00_curved",
                "name": "L00_curved",
                "z_index": 0,
                "shapes": [{
                    "id": "airfoil",
                    "name": "L00_smooth_airfoil",
                    "points": pts,
                    "fill": "#003058",
                    "curve_fit": {"error_tol": 0.65, "line_tol": 0.75, "corner_angle_deg": 42.0, "taubin_iters": 5},
                }],
            }],
        }
        svg = lp.compile_layered_svg(scene, mode="composite")
        self.assertIn("<path ", svg)
        with tempfile.TemporaryDirectory(prefix="cubic-bez-pptx-") as td:
            td_path = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "cubic-bez-test", "revision": 1,
                "sources": [], "facts": {}, "brief": {"audience": "engine-test", "palette_id": "classic"},
                "pages": [{
                    "id": "p1", "kind": "layout", "layout_version": "0.1",
                    "layout": {
                        "id": "root", "type": "column", "padding": 0,
                        "children": [{
                            "id": "art", "type": "leaf", "grow": 1,
                            "element": {
                                "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                                "preserve_layer_groups": True, "svg": svg, "alt": "cubic bezier test",
                            },
                        }],
                    },
                }],
            }
            ap = td_path / "author.json"
            ap.write_text(json.dumps(author), encoding="utf-8")
            pptx = td_path / "out.pptx"
            res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                 "build", "--geometry-policy", "computed", "--input", str(ap),
                 "--output", str(td_path / "built"), "--pptx", str(pptx)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                self.assertEqual(len(slide.findall(f".//{{{NS_P}}}pic")), 0)
                cubics = slide.findall(f".//{{{NS_A}}}cubicBezTo")
                self.assertGreaterEqual(len(cubics), 2)

    def test_skeleton_open_strokes_smooth_crossing_and_ungroup_root(self):
        # Build an X-crossing of 2 straight lines (horizontal y=20, x=0..40; vertical x=20, y=0..40)
        # Smooth-continuation chaining must reconstruct 2 continuous strokes (NOT 4 chopped stubs!)
        skel = {(x, 20) for x in range(41)} | {(20, y) for y in range(41)}
        strokes = pcf.decompose_skeleton_strokes(skel, spur_max_len=3, max_join_angle_deg=35.0, min_stroke_pts=5)
        self.assertEqual(len(strokes), 2)
        lengths = sorted(len(pts) for pts, _ in strokes)
        self.assertGreaterEqual(lengths[0], 35)

        # Verify ungroup_root=True emits open <a:noFill/> curves directly on slide <p:spTree> (0 outer <p:grpSp>!)
        scene = {
            "viewBox": [0, 0, 200, 100],
            "layers": [{
                "id": "L01_strokes",
                "name": "L01_strokes",
                "z_index": 1,
                "shapes": [
                    {"id": "c1", "name": "curve_1", "kind": "path", "d": "M 10 20 C 60 10 140 30 190 20", "fill": "none", "stroke": "#1E1C24", "stroke_width": 1.6},
                    {"id": "c2", "name": "curve_2", "kind": "path", "d": "M 10 70 C 60 60 140 80 190 70", "fill": "none", "stroke": "#1E1C24", "stroke_width": 1.2},
                ],
            }],
        }
        svg = lp.compile_layered_svg(scene, mode="composite")
        with tempfile.TemporaryDirectory(prefix="open-curves-ungroup-") as td:
            td_path = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "open-curves-test", "revision": 1,
                "sources": [], "facts": {}, "brief": {"audience": "engine-test", "palette_id": "classic"},
                "pages": [{
                    "id": "p1", "kind": "layout", "layout_version": "0.1",
                    "layout": {
                        "id": "root", "type": "column", "padding": 0,
                        "children": [{
                            "id": "art", "type": "leaf", "grow": 1,
                            "element": {
                                "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                                "preserve_layer_groups": False, "ungroup_root": True,
                                "svg": svg, "alt": "open curves direct on canvas",
                            },
                        }],
                    },
                }],
            }
            ap = td_path / "author.json"
            ap.write_text(json.dumps(author), encoding="utf-8")
            pptx = td_path / "out.pptx"
            res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                 "build", "--geometry-policy", "computed", "--input", str(ap),
                 "--output", str(td_path / "built"), "--pptx", str(pptx)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                spTree = slide.find(f".//{{{NS_P}}}cSld/{{{NS_P}}}spTree")
                self.assertEqual(len(spTree.findall(f"./{{{NS_P}}}grpSp")), 0)
                self.assertEqual(len(spTree.findall(f"./{{{NS_P}}}sp")), 2)
                self.assertEqual(len(slide.findall(f".//{{{NS_P}}}spPr/{{{NS_A}}}noFill")), 2)
                self.assertEqual(len(slide.findall(f".//{{{NS_A}}}cubicBezTo")), 2)

    def test_nesting_tree_thin_grid_and_native_rotated_text_in_pptx(self):
        # 1. Contour nesting tree: outer square (depth 0) -> hole (depth 1) -> inner island (depth 2)
        outer = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
        hole = [(20.0, 20.0), (80.0, 20.0), (80.0, 80.0), (20.0, 80.0)]
        island = [(40.0, 40.0), (60.0, 40.0), (60.0, 60.0), (40.0, 60.0)]
        tree = pcf.build_contour_nesting_tree([island, outer, hole])
        self.assertEqual(tree["depths"], [2, 0, 1])
        self.assertEqual(tree["parents"], [2, -1, 1])

        # 2. Pure-stdlib Zhang-Suen thinning on a 3px-thick plus sign -> 2 clean crossing strokes
        grid = [[0] * 35 for _ in range(35)]
        for x in range(3, 32):
            for dy in (-1, 0, 1):
                grid[17 + dy][x] = 1
        for y in range(3, 32):
            for dx in (-1, 0, 1):
                grid[y][17 + dx] = 1
        skel = pcf.thin_binary_grid(grid)
        self.assertGreater(len(skel), 40)
        strokes = pcf.decompose_skeleton_strokes(skel, spur_max_len=3, max_join_angle_deg=35.0, min_stroke_pts=5)
        self.assertEqual(len(strokes), 2)

        # 3. Hybrid layered scene with kind="text" (rotated + letter-spacing + Selection Pane name)
        scene = {
            "viewBox": [0, 0, 640, 360],
            "layers": [
                {
                    "id": "L00_hull",
                    "name": "L00_hull",
                    "z_index": 0,
                    "shapes": [
                        {"id": "bg", "name": "L00_bg", "points": [[0, 0], [640, 0], [640, 360], [0, 360]], "fill": "#E7E8EA"},
                    ],
                },
                {
                    "id": "L01_markings",
                    "name": "L01_markings",
                    "z_index": 1,
                    "shapes": [
                        {
                            "id": "txt_navy",
                            "name": "L01_text_NAVY",
                            "kind": "text",
                            "x": 280.0,
                            "y": 190.0,
                            "text": "NAVY",
                            "font_size": 28.0,
                            "font_family": "Arial",
                            "font_weight": "bold",
                            "fill": "#1C2128",
                            "rotate_deg": -12.5,
                            "text_anchor": "middle",
                            "letter_spacing": 4.0,
                        },
                    ],
                },
            ],
        }
        solved, rep = lp.solve_z_order_dag(scene)
        self.assertEqual(rep["total_shapes"], 2)
        svg = lp.compile_layered_svg(solved, mode="composite")
        self.assertIn('transform="rotate(-12.5 280 190)"', svg)
        self.assertIn('letter-spacing="4"', svg)

        with tempfile.TemporaryDirectory(prefix="hybrid-rot-text-") as td:
            td_path = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "hybrid-rot-text", "revision": 1,
                "sources": [], "facts": {}, "brief": {"audience": "engine-test", "palette_id": "classic"},
                "pages": [{
                    "id": "p1", "kind": "layout", "layout_version": "0.1",
                    "layout": {
                        "id": "root", "type": "column", "padding": 0,
                        "children": [{
                            "id": "art", "type": "leaf", "grow": 1,
                            "element": {
                                "type": "canvas_svg", "role": "illustration", "render_mode": "native",
                                "preserve_layer_groups": True, "svg": svg, "alt": "hybrid rotated text test",
                            },
                        }],
                    },
                }],
            }
            ap = td_path / "author.json"
            ap.write_text(json.dumps(author), encoding="utf-8")
            pptx = td_path / "out.pptx"
            res = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                 "build", "--geometry-policy", "computed", "--input", str(ap),
                 "--output", str(td_path / "built"), "--pptx", str(pptx)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                self.assertEqual(len(slide.findall(f".//{{{NS_P}}}pic")), 0)
                text_sps = [
                    sp for sp in slide.findall(f".//{{{NS_P}}}sp")
                    if "".join(t.text or "" for t in sp.findall(f".//{{{NS_A}}}t")) == "NAVY"
                ]
                self.assertEqual(len(text_sps), 1)
                cnv = text_sps[0].find(f"./{{{NS_P}}}nvSpPr/{{{NS_P}}}cNvPr")
                self.assertEqual(cnv.attrib.get("name"), "L01_text_NAVY")
                xfrm = text_sps[0].find(f"./{{{NS_P}}}spPr/{{{NS_A}}}xfrm")
                self.assertEqual(int(xfrm.attrib.get("rot", "0")), -750000)
                rpr = text_sps[0].find(f".//{{{NS_A}}}rPr")
                self.assertIn("spc", rpr.attrib)
                self.assertGreater(int(rpr.attrib["spc"]), 0)


if __name__ == "__main__":
    unittest.main()
