"""Regression tests for v0.52.1 fixes:
1. draft --storyline without auto_layout block must not KeyError on semantic_quality.
2. auto_layout accepts intentional dual-stream illustration vector_picture_svgblip while still blocking unintended fallbacks.
3. assets.visual accepts htr-svg-illustration-0.2 (up to 512 KiB / 12,000 commands / 2048px preview).
4. fill_small_holes_grid + trace_lineart_grid + report_engine.py trace-lineart CLI produce smooth Cubic Beziers without beaded loops.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SRC_SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
sys.path[:0] = [str(SRC_SCRIPTS), str(SHARED_SCRIPTS)]

import presentation_auto_layout as auto_layout
import presentation_curve_fit as curve_fit
from presentation_visual_assets import VisualAssetSnapshot, visual_items
from svg_asset_validator import ILLUSTRATION_PROFILE, PROFILE


class V052FixesTests(unittest.TestCase):
    def test_bug1_draft_storyline_without_auto_layout_block_has_no_keyerror(self):
        storyline = {
            "schema_version": "0.1",
            "project_id": "no-autolayout-storyline",
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "pages": [
                {
                    "id": "p1-direct",
                    "title": "单块直出页面无需自动排版求解",
                    "claim": "直接声明块结构的 storyline 在无 auto_layout 块时应正常编译出 author.json",
                    "source": "来源：单元测试夹具",
                    "blocks": [
                        {
                            "id": "p1-note",
                            "block": "callout_banner",
                            "label": "核心结论",
                            "text": "该页不含 auto_layout 块，但包含显式 blocks 列表。",
                        },
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            sl_path = td / "storyline.json"
            out_path = td / "author.json"
            rep_path = td / "layout.json"
            sl_path.write_text(json.dumps(storyline, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable, "-B", str(SRC_SCRIPTS / "report_engine.py"),
                    "draft", "--storyline", str(sl_path),
                    "--output", str(out_path),
                    "--report", str(rep_path),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["valid"])
            self.assertEqual(payload["semantic_quality"], "not_assessed")
            self.assertTrue(out_path.is_file())
            rep = json.loads(rep_path.read_text(encoding="utf-8"))
            self.assertEqual(rep["auto_layout"]["semantic_quality"], "not_assessed")

    def test_bug2_auto_layout_allows_intentional_illustration_svgblip_but_blocks_fallback(self):
        def _mk_page(canvases):
            return {
                "valid": True,
                "measurement": {
                    "missing_fields": [], "ellipsis": [], "conflicts": [],
                    "font_min_pt": 11.0, "body_min_pt": 14.0,
                    "available_height_px": 500, "loss": [0.0, 0.0, -0.5],
                },
                "rendered_svg_chars": 90,
                "canvas_svgs": canvases,
                "warnings": [],
            }

        # Intentional illustration track (role='illustration' + editability='vector_picture_svgblip') -> PASS
        for canvas in (
            {"role": "illustration", "render_mode": "auto", "editability": "vector_picture_svgblip"},
            {"role": "editorial_backdrop", "render_mode": "auto", "editability": "vector_picture_svgblip"},
            {"role": "spot_accent", "render_mode": "auto", "editability": "vector_picture_svgblip"},
            {"role": "diagram", "render_mode": "vector_picture", "editability": "vector_picture_svgblip"},
        ):
            row = {}
            auto_layout._assess(row, _mk_page([canvas]))
            self.assertTrue(row.get("valid"), msg=f"Expected pass for intentional svgBlip {canvas}, got {row}")

        # Unintended fallback on a diagram MUST still fail with non_native!
        row_bad = {}
        auto_layout._assess(
            row_bad,
            _mk_page([{"role": "diagram", "render_mode": "auto", "editability": "vector_picture_fallback"}]),
        )
        self.assertFalse(row_bad.get("valid"))
        self.assertEqual(row_bad.get("code"), "non_native")

    def test_bug3_assets_visual_accepts_illustration_02_over_4096_commands(self):
        # Build a valid 5,000-command illustration SVG (> static 4,096 command cap, <= illustration 12,000 cap)
        segs = ["M 10 10"] + [f"L {10 + (i % 80) * 2} {10 + (i // 80) * 2}" for i in range(1, 5000)]
        d_attr = " ".join(segs)
        raw = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">'
            f'<defs><linearGradient id="g1"><stop offset="0%" stop-color="#0077C8"/>'
            f'<stop offset="100%" stop-color="#0F172A"/></linearGradient></defs>'
            f'<path d="{d_attr}" fill="none" stroke="url(#g1)" stroke-width="1.5"/>'
            f'</svg>'
        ).encode("utf-8")

        decl_item = {
            "id": "dense-sketch",
            "version": 1,
            "type": "illustration",
            "path": "dense.svg",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "media_type": "image/svg+xml",
            "profile": ILLUSTRATION_PROFILE,
            "editability_target": "vector_picture",
            "alt_text": "Dense 5000-command illustration fixture",
            "source": {"kind": "ai_generated", "ref": "unit-test"},
            "request": {
                "purpose": "Verify htr-svg-illustration-0.2 acceptance in assets.visual",
                "subject": "Dense vector path",
                "must_communicate": ["Preserves >4096 commands"],
                "must_not_imply": [],
                "composition": "Centered",
                "background": "transparent",
                "aspect_ratio": 1.0,
                "palette": ["#0077C8", "#0F172A"],
            },
        }
        doc = {"assets": {"visual": {"version": "0.1", "items": [decl_item]}}}
        items = visual_items(doc)
        self.assertIn("dense-sketch", items)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dense.svg").write_bytes(raw)
            snap = VisualAssetSnapshot(doc, root)
            prepared = snap.prepare("dense-sketch")
            self.assertEqual(prepared["profile"], ILLUSTRATION_PROFILE)
            self.assertEqual(prepared["receipt"]["validation"]["profile"], ILLUSTRATION_PROFILE)
            self.assertEqual(prepared["receipt"]["validation"]["path_commands"], 5000)

        # Static 0.1 profile must still reject >4,096 commands
        decl_static = dict(decl_item, profile=PROFILE)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dense.svg").write_bytes(raw)
            with self.assertRaises(ValueError):
                VisualAssetSnapshot({"assets": {"visual": {"version": "0.1", "items": [decl_static]}}}, root).prepare("dense-sketch")

    def test_bug4_fill_small_holes_and_trace_lineart_cli(self):
        # Construct a 120x80 synthetic curved ink stroke with 1px interior pinholes
        w, h = 120, 80
        grid = [[0] * w for _ in range(h)]
        import math
        for t in range(100):
            x = int(round(10 + t * 1.0))
            y = int(round(40 + 22 * math.sin(t / 16.0)))
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    if 0 <= x + dx < w and 0 <= y + dy < h:
                        grid[y + dy][x + dx] = 1
        # Punch three 1-px JPEG pinholes strictly inside the ink stroke
        for t in (25, 50, 75):
            px = int(round(10 + t))
            py = int(round(40 + 22 * math.sin(t / 16.0)))
            grid[py][px] = 0

        cleaned = curve_fit.fill_small_holes_grid(grid, max_hole_pixels=8)
        for t in (25, 50, 75):
            px = int(round(10 + t))
            py = int(round(40 + 22 * math.sin(t / 16.0)))
            self.assertEqual(cleaned[py][px], 1)

        traced = curve_fit.trace_lineart_grid(grid, max_hole_pixels=8)
        self.assertGreaterEqual(traced["stroke_count"], 1)
        self.assertLessEqual(traced["stroke_count"], 3)
        self.assertGreater(traced["cubic_count"], 0)
        self.assertLess(traced["one_seg_stub_ratio"], 0.35)
        self.assertIn('fill="none"', traced["svg"])
        self.assertIn(" C ", traced["svg"])

        # End-to-end CLI smoke test for default 3-tone layered_ink + transparent open_curves + centerline
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            img_p = td / "wave.png"
            svg_p = td / "wave.svg"
            pptx_p = td / "wave.pptx"
            svg_oc = td / "wave_open.svg"
            pptx_oc = td / "wave_open.pptx"
            svg_cl = td / "wave_cl.svg"
            im = Image.new("RGB", (w, h), (255, 255, 255))
            for y in range(h):
                for x in range(w):
                    if grid[y][x]:
                        im.putpixel((x, y), (48, 40, 56))
            im.save(img_p)

            # Default mode: 3-tone layered_ink (2026-12-21 benchmark replication, 0-bitmap native PPTX)
            proc = subprocess.run(
                [
                    sys.executable, "-B", str(SRC_SCRIPTS / "report_engine.py"),
                    "trace-lineart", "--input", str(img_p),
                    "--output", str(svg_p), "--pptx", str(pptx_p),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            res = json.loads(proc.stdout)
            self.assertTrue(res["valid"])
            self.assertEqual(res["trace_mode"], "layered_ink")
            self.assertGreater(res["cubic_count"], 0)
            self.assertTrue(svg_p.is_file())
            self.assertTrue(pptx_p.is_file())
            with ZipFile(pptx_p, "r") as zf:
                sxml = zf.read("ppt/slides/slide1.xml").decode("utf-8", errors="ignore")
                self.assertEqual(sxml.count("<p:pic>") + sxml.count("<p:pic "), 0)
                self.assertGreater(sxml.count("<a:cubicBezTo"), 0)

            # Transparent 2x-upscaled variable-width open_curves mode (0 white masks, 0 bitmaps)
            proc_oc = subprocess.run(
                [
                    sys.executable, "-B", str(SRC_SCRIPTS / "report_engine.py"),
                    "trace-lineart", "--mode", "open_curves",
                    "--input", str(img_p), "--output", str(svg_oc), "--pptx", str(pptx_oc),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc_oc.returncode, 0, msg=f"STDOUT:\n{proc_oc.stdout}\nSTDERR:\n{proc_oc.stderr}")
            res_oc = json.loads(proc_oc.stdout)
            self.assertEqual(res_oc["trace_mode"], "open_curves")
            self.assertGreater(res_oc["open_curves"], 0)
            self.assertIn('fill="none"', svg_oc.read_text(encoding="utf-8"))
            with ZipFile(pptx_oc, "r") as zf:
                sxml_oc = zf.read("ppt/slides/slide1.xml").decode("utf-8", errors="ignore")
                self.assertEqual(sxml_oc.count("<p:pic>") + sxml_oc.count("<p:pic "), 0)
                self.assertGreater(sxml_oc.count("<a:cubicBezTo"), 0)

            # Explicit centerline mode for uniform-width schematics
            proc_cl = subprocess.run(
                [
                    sys.executable, "-B", str(SRC_SCRIPTS / "report_engine.py"),
                    "trace-lineart", "--mode", "centerline",
                    "--input", str(img_p), "--output", str(svg_cl),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc_cl.returncode, 0, msg=f"STDOUT:\n{proc_cl.stdout}\nSTDERR:\n{proc_cl.stderr}")
            res_cl = json.loads(proc_cl.stdout)
            self.assertEqual(res_cl["trace_mode"], "centerline")
            self.assertGreater(res_cl["cubic_count"], 0)
            self.assertIn('fill="none"', svg_cl.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
