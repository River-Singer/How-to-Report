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

import presentation_canvas_svg as csvg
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


if __name__ == "__main__":
    unittest.main()
