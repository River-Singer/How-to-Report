"""Phase A Tests: Dual-Track SVG Engine (Native <a:gradFill>, OOXML Dual-Stream <asvg:svgBlip>, Fit/Align/Clip/Role)."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ppt_runtime  # noqa: E402
import presentation_compiler as pcomp  # noqa: E402
from presentation_canvas_svg import CanvasSvgError, inspect_canvas_svg  # noqa: E402


NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main",
}


class SvgPhaseADualStreamAndGradientsTests(unittest.TestCase):
    def _doc(self, pid, pages):
        return {
            "schema_version": "0.1",
            "project_id": pid,
            "revision": 1,
            "brief": {"audience": "高管", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": pages,
        }

    def test_01_native_canvas_svg_hoists_linear_and_radial_gradients_to_ooxml_gradfill(self):
        grad_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 240">
  <defs>
    <linearGradient id="brandGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="primary"/>
      <stop offset="100%" stop-color="#2FA4FF"/>
    </linearGradient>
    <radialGradient id="haloGrad" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#FEF3C7" stop-opacity="0.1"/>
    </radialGradient>
  </defs>
  <rect x="20" y="30" width="240" height="160" rx="12" fill="url(#brandGrad)" stroke="#0F4C81" stroke-width="2"/>
  <circle cx="440" cy="110" r="80" fill="url(#haloGrad)"/>
  <text x="140" y="118" text-anchor="middle" font-size="18" font-weight="700" fill="#FFFFFF">原生渐变形状</text>
</svg>"""
        doc = self._doc("pA-grad", [{
            "id": "p1",
            "kind": "layout",
            "intent": "architecture",
            "blocks": [
                {"id": "hdr", "block": "slide_header", "title": "原生可编辑渐变矢量校验"},
                {"id": "art", "block": "custom_svg", "role": "diagram", "fallback": "reject", "svg": grad_svg},
            ],
        }])
        with tempfile.TemporaryDirectory(prefix="htr-svgA-grad-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "grad.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            diag = pcomp.read_json(built / "content-diagnostics.json")
            rec = diag["pages"][0]["canvas_svgs"][0]
            self.assertEqual(rec["editability"], "native_shapes")
            self.assertEqual(len(rec["native_gradients"]), 2)
            self.assertEqual(ppt_runtime.check_project(built, built / "tokens.json")["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            self.assertEqual(len(slide.findall(".//p:pic", NS)), 0, "Native gradient diagram must emit zero <p:pic>")
            grads = slide.findall(".//a:gradFill", NS)
            self.assertGreaterEqual(len(grads), 2, "Expected native <a:gradFill> for linear + radial gradients")
            self.assertTrue(any(g.find("a:lin", NS) is not None for g in grads))
            self.assertTrue(any(g.find("a:path", NS) is not None for g in grads))

    def test_02_illustration_role_emits_ooxml_dual_stream_svgblip_with_cover_crop_and_rounded_clip(self):
        artwork_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0B2545"/>
      <stop offset="100%" stop-color="#1E6091"/>
    </linearGradient>
    <radialGradient id="sun" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#F59E0B" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="innerClip"><rect x="16" y="16" width="768" height="368" rx="18"/></clipPath>
    <filter id="glow"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-opacity="0.25"/></filter>
  </defs>
  <g clip-path="url(#innerClip)">
    <rect x="0" y="0" width="800" height="400" fill="url(#sky)"/>
    <circle cx="620" cy="120" r="110" fill="url(#sun)"/>
    <path d="M 40 360 A 260 150 0 0 1 560 320 L 800 340 L 800 400 L 0 400 Z" fill="#FFFFFF" fill-opacity="0.18" filter="url(#glow)"/>
    <icon name="shield" cx="160" cy="180" size="48" color="#FFFFFF"/>
  </g>
</svg>"""
        doc = self._doc("pA-illus", [{
            "id": "p1",
            "kind": "scene",
            "intent": "summary",
            "elements": [{
                "id": "hero_art",
                "type": "canvas_svg",
                "role": "illustration",
                "fit": "cover",
                "align": "right",
                "clip_rx": 18,
                "frame": [80.0, 120.0, 480.0, 440.0],
                "svg": artwork_svg,
                "alt": "AI 原画概念插图",
            }],
        }])
        with tempfile.TemporaryDirectory(prefix="htr-svgA-illus-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "illus.pptx"
            pcomp.build_project(doc, built, geometry_policy="legacy-replay")
            diag = pcomp.read_json(built / "content-diagnostics.json")
            rec = diag["pages"][0]["canvas_svgs"][0]
            self.assertEqual(rec["editability"], "vector_picture_svgblip")
            self.assertTrue(rec["dual_stream_svg"])
            self.assertEqual(rec["role"], "illustration")
            self.assertEqual(rec["fit"], "cover")
            self.assertEqual(rec["align"], "right")
            self.assertEqual(ppt_runtime.check_project(built, built / "tokens.json")["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")

            with ZipFile(pptx) as zf:
                names = zf.namelist()
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                svg_media = [n for n in names if n.startswith("ppt/media/") and n.endswith(".svg")]
                png_media = [n for n in names if n.startswith("ppt/media/") and n.endswith(".png")]
                self.assertEqual(len(svg_media), 1, f"Expected embedded lossless SVG in ppt/media: {names}")
                self.assertEqual(len(png_media), 1, f"Expected HiDPI PNG fallback in ppt/media: {names}")
                embedded_svg_text = zf.read(svg_media[0]).decode("utf-8")
                # Lossless embedded SVG MUST retain its original gradients, filter, and clipPath!
                self.assertIn("linearGradient", embedded_svg_text)
                self.assertIn("radialGradient", embedded_svg_text)
                self.assertIn("feDropShadow", embedded_svg_text)
                self.assertIn("clipPath", embedded_svg_text)

            pics = slide.findall(".//p:pic", NS)
            self.assertEqual(len(pics), 1)
            self.assertIsNotNone(pics[0].find(".//asvg:svgBlip", NS), "Missing native <asvg:svgBlip> inside <p:pic>")
            self.assertIsNotNone(pics[0].find(".//a:srcRect", NS), "fit='cover' must emit native <a:srcRect> crop")
            prst = pics[0].find(".//p:spPr/a:prstGeom", NS)
            self.assertIsNotNone(prst)
            self.assertEqual(prst.get("prst"), "roundRect", "clip_rx=18 must emit native roundRect clip geometry")

    def test_03_native_align_anchors_shift_coordinates_cleanly_within_slot(self):
        sq_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect id="sq" x="0" y="0" width="100" height="100" fill="#0F4C81"/></svg>'
        doc = self._doc("pA-align", [{
            "id": "p1",
            "kind": "scene",
            "intent": "demo",
            "elements": [
                {"id": "tl", "type": "canvas_svg", "align": "top-left", "frame": [100.0, 100.0, 400.0, 200.0], "svg": sq_svg},
                {"id": "br", "type": "canvas_svg", "align": "bottom-right", "frame": [100.0, 340.0, 400.0, 200.0], "svg": sq_svg},
            ],
        }])
        with tempfile.TemporaryDirectory(prefix="htr-svgA-align-") as tmp:
            built = Path(tmp) / "built"
            pcomp.build_project(doc, built, geometry_policy="legacy-replay")
            diag = pcomp.read_json(built / "content-diagnostics.json")
            recs = {c["node_id"]: c for c in diag["pages"][0]["canvas_svgs"]}
            # Slot width 400, height 200 -> 100x100 scales to 200x200: top-left at x=100..300, bottom-right at x=300..500
            self.assertAlmostEqual(recs["tl"]["ink_bounds"][0], 100.0, places=1)
            self.assertAlmostEqual(recs["br"]["ink_bounds"][0], 300.0, places=1)

    def test_04_illustration_security_blocks_scripts_events_and_external_urls(self):
        bad_svgs = [
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><script>alert(1)</script><rect width="100" height="100"/></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect onclick="x()" width="100" height="100"/></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><style>@import url("https://evil.test/x.css");</style><rect width="100" height="100"/></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><use href="https://evil.test/a.svg#x"/></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect fill="url(https://evil.test/p)" width="100" height="100"/></svg>',
        ]
        for svg in bad_svgs:
            with self.assertRaises(CanvasSvgError):
                inspect_canvas_svg({"type": "canvas_svg", "role": "illustration", "svg": svg})


if __name__ == "__main__":
    unittest.main()
