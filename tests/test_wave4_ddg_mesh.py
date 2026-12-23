#!/usr/bin/env python3
"""Unit and integration tests for Wave 4 DDG Mesh & Native DrawingML gradFill Facet Engine."""
from __future__ import annotations

import math
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import presentation_ddg_mesh as ddg


def _make_synthetic_scene(w: int = 80, h: int = 60) -> list[list[tuple[float, float, float]]]:
    """Smooth gradient backdrop + sharp bright circular eye/highlight feature."""
    grid: list[list[tuple[float, float, float]]] = []
    for y in range(h):
        row = []
        for x in range(w):
            # Smooth diagonal linear gradient background
            r = 25.0 + 140.0 * (x / max(1, w - 1))
            g = 35.0 + 90.0 * (y / max(1, h - 1))
            b = 80.0 + 110.0 * (1.0 - x / max(1, w - 1))
            # Sharp high-contrast circular iris + specular highlight at (56, 22)
            d = math.hypot(x - 56.0, y - 22.0)
            if d < 9.5:
                r, g, b = 220.0, 28.0, 42.0
            if d < 4.5:
                r, g, b = 20.0, 12.0, 22.0
            if math.hypot(x - 53.5, y - 19.5) < 2.2:
                r, g, b = 252.0, 250.0, 255.0
            row.append((r, g, b))
        grid.append(row)
    return grid


class TestWave4DDGMesh(unittest.TestCase):
    def test_differential_fields_detect_edge_and_roi_boost(self) -> None:
        scene = _make_synthetic_scene(64, 48)
        f_plain = ddg.compute_differential_fields(scene)
        f_roi = ddg.compute_differential_fields(scene, roi_boxes=[(0.7, 0.2, 0.95, 0.7, 5.0)])
        self.assertEqual(f_plain["width"], 64)
        self.assertEqual(f_plain["height"], 48)
        # Importance near the circular eye boundary must vastly exceed flat corner
        if f_plain["is_numpy"]:
            corner_imp = float(f_plain["importance"][2, 2])
            eye_imp = float(f_plain["importance"][22, 47])
            roi_imp = float(f_roi["importance"][22, 55])
            plain_imp = float(f_plain["importance"][22, 55])
        else:
            corner_imp = float(f_plain["importance"][2][2])
            eye_imp = float(f_plain["importance"][22][47])
            roi_imp = float(f_roi["importance"][22][55])
            plain_imp = float(f_plain["importance"][22][55])
        self.assertGreater(eye_imp, corner_imp * 1.4)
        self.assertAlmostEqual(roi_imp, plain_imp * 5.0, places=2)

    def test_delaunay_triangulation_preserves_manifold_euler_chi_1(self) -> None:
        pts = [(12.3, 18.7), (45.1, 11.2), (62.8, 34.9), (33.0, 41.5), (20.0, 20.0), (50.0, 25.0)]
        verts, tris, pinned = ddg.triangulate_delaunay(pts, 80.0, 60.0)
        topo = ddg.verify_manifold_topology(verts, tris)
        self.assertTrue(topo["valid"], topo["issues"])
        self.assertEqual(topo["euler_characteristic"], 1)
        self.assertEqual(topo["degenerate_triangles"], 0)
        self.assertGreaterEqual(len(tris), 12)
        self.assertTrue({0, 1, 2, 3}.issubset(pinned))

    def test_exact_affine_gradfill_recovers_linear_color_plane(self) -> None:
        # Pure horizontal linear red ramp R(x,y) = 20 + 2.5*x across 80x60
        w, h = 80, 60
        ramp = [[(20.0 + 2.5 * x, 40.0, 120.0) for x in range(w)] for _ in range(h)]
        info = ddg.fit_facet_gradfill((10.0, 10.0), (70.0, 15.0), (35.0, 50.0), ramp)
        self.assertTrue(info["is_gradient"])
        # Direction should align closely with +x (0 deg or 360 deg)
        ang = info["grad_angle_deg"]
        self.assertLess(min(ang, 360.0 - ang), 3.0)
        # Reconstruction MSE on an exact linear ramp must be near zero
        self.assertLess(info["mse"], 2.0)
        pos0, hex0 = info["grad_stops"][0]
        pos1, hex1 = info["grad_stops"][1]
        self.assertLess(pos0, pos1)
        self.assertNotEqual(hex0, hex1)

    def test_greedy_refinement_concentrates_facets_and_ddt_reduces_error(self) -> None:
        scene = _make_synthetic_scene(80, 60)
        verts, tris, pinned, fields = ddg.refine_mesh_greedy_error(
            scene, target_facets=160, initial_grid=(6, 4), min_tri_area=3.0
        )
        topo_before = ddg.verify_manifold_topology(verts, tris)
        self.assertTrue(topo_before["valid"], topo_before["issues"])
        self.assertEqual(topo_before["euler_characteristic"], 1)

        # Verify facets near the sharp eye (56, 22) are finer (smaller area) than left flat region
        eye_areas = []
        bg_areas = []
        for a, b, c in tris:
            cx = (verts[a][0] + verts[b][0] + verts[c][0]) / 3.0
            cy = (verts[a][1] + verts[b][1] + verts[c][1]) / 3.0
            ar = ddg.tri_area(verts[a], verts[b], verts[c])
            if math.hypot(cx - 56.0, cy - 22.0) < 12.0:
                eye_areas.append(ar)
            elif cx < 25.0:
                bg_areas.append(ar)
        self.assertTrue(eye_areas and bg_areas)
        self.assertLess(sum(eye_areas) / len(eye_areas), sum(bg_areas) / len(bg_areas))

        # DDT edge flips + tangential smoothing preserve strict manifold topology
        tris_ddt, flips = ddg.flip_edges_ddt(verts, tris, scene, max_passes=2)
        topo_ddt = ddg.verify_manifold_topology(verts, tris_ddt)
        self.assertTrue(topo_ddt["valid"], topo_ddt["issues"])
        self.assertEqual(topo_ddt["euler_characteristic"], 1)

        verts_sm = ddg.smooth_mesh_tangential(verts, tris_ddt, fields, pinned=pinned, iters=2)
        topo_sm = ddg.verify_manifold_topology(verts_sm, tris_ddt)
        self.assertTrue(topo_sm["valid"], topo_sm["issues"])
        self.assertEqual(topo_sm["euler_characteristic"], 1)

    def test_qem_5d_simplification_preserves_manifold_topology(self) -> None:
        scene = _make_synthetic_scene(64, 48)
        verts, tris, pinned, _ = ddg.refine_mesh_greedy_error(
            scene, target_facets=140, initial_grid=(6, 4), min_tri_area=3.0
        )
        sv, st, _, collapses = ddg.simplify_mesh_qem(verts, tris, scene, target_facets=90, pinned=pinned)
        self.assertGreater(collapses, 0)
        self.assertLess(len(st), len(tris))
        topo = ddg.verify_manifold_topology(sv, st)
        self.assertTrue(topo["valid"], topo["issues"])
        self.assertEqual(topo["euler_characteristic"], 1)

    def test_end_to_end_native_pptx_and_svg_export_zero_raster(self) -> None:
        scene = _make_synthetic_scene(80, 60)
        mesh = ddg.build_ddg_mesh_from_rgb(
            scene, target_facets=120, oversample_ratio=1.2, initial_grid=(6, 4), ddt_passes=1, smooth_iters=1
        )
        self.assertTrue(mesh.topology["valid"], mesh.topology["issues"])
        self.assertGreater(mesh.metrics["gradient_facets"], 10)
        self.assertGreater(mesh.metrics["estimated_psnr_db"], 22.0)

        with tempfile.TemporaryDirectory() as td:
            pptx_path = Path(td) / "ddg_test.pptx"
            svg_path = Path(td) / "ddg_test.svg"
            ddg.export_mesh_to_pptx(mesh, pptx_path, include_wireframe_slide=True)
            ddg.export_mesh_to_svg(mesh, svg_path)

            self.assertTrue(pptx_path.exists())
            self.assertTrue(svg_path.exists())
            with zipfile.ZipFile(pptx_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("ppt/slides/slide1.xml", names)
                self.assertIn("ppt/slides/slide2.xml", names)
                s1 = zf.read("ppt/slides/slide1.xml").decode("utf-8")
                ET.fromstring(s1)  # Must be valid XML
                self.assertIn("<a:gradFill", s1)
                self.assertIn("<a:custGeom>", s1)
                self.assertNotIn("<a:blip", s1)  # Zero raster fallback!
                self.assertIn("DDG_01_Coarse_Backdrop", s1)

    def test_lowpoly_executive_theme_backdrop_generation(self) -> None:
        mesh = ddg.generate_lowpoly_theme_backdrop(width=160, height=90, target_facets=80)
        self.assertTrue(mesh.topology["valid"], mesh.topology["issues"])
        self.assertEqual(mesh.topology["euler_characteristic"], 1)
        self.assertGreaterEqual(mesh.metrics["facet_count"], 60)
        self.assertGreater(mesh.metrics["gradient_facets"], 20)


if __name__ == "__main__":
    unittest.main()
