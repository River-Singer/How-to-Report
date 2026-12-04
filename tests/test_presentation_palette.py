"""Global colour choice travels through real computed builds without re-layout."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(PROJECT / "skill-src/shared/scripts")]
from presentation_palette import (apply_palette, contrast_ratio, describe_palette,
                                  interpolate_scale, label_ink, palette_catalog, palette_color)
from presentation_chart_assets import chart_story
from presentation_compiler import build_project
from presentation_library import profile_path
from presentation_typography import resolve_text_style
from report_ppt import TemplateInputError


class PaletteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ppt-palette-")
        self.root = Path(self.temp.name)
        self.tokens = json.loads(profile_path().read_text(encoding="utf-8"))

    def tearDown(self):
        self.temp.cleanup()

    def author(self, identifier=None):
        author = chart_story("bar", {"categories": ["甲", "乙", "丙"],
            "series": [{"name": "示例", "values": [10, 20, 30]}]}, {"title": "配色传播验证"})
        if identifier is not None:
            author["brief"]["palette_id"] = identifier
        children = author["pages"][0]["layout"]["children"]
        children[1]["height"] = 350
        children.insert(1, {"id": "body", "type": "leaf", "element": {"type": "text", "role": "body", "text": "正文使用经典黑色"}})
        children.insert(2, {"id": "state", "type": "leaf", "height": 30,
            "element": {"type": "shape", "shape": "rect", "fill": "success"}})
        return author

    def test_only_classic_and_printed_rgb_slots(self):
        records = palette_catalog()
        self.assertEqual([r["id"] for r in records], ["classic"])
        item = records[0]
        self.assertEqual(item["categorical"], ["#333F48", "#0077C8", "#A6BBC8", "#FFC72C", "#CB333B", "#84BD00"])
        self.assertEqual(item["theme_slots"], {"dk1":"#000000", "lt1":"#FFFFFF", "dk2":"#505050", "lt2":"#A6BBC8",
            "accent1":"#333F48", "accent2":"#0077C8", "accent3":"#A6BBC8", "accent4":"#FFC72C", "accent5":"#CB333B", "accent6":"#84BD00", "hlink":"#0077C8", "folHlink":"#A6BBC8"})
        self.assertAlmostEqual(contrast_ratio("#000000", "#FFFFFF"), 21)
        self.assertIn("user-provided", item["provenance"]["relationship"])
        self.assertTrue(item["provenance"]["sources"])
        self.assertEqual(item["styles"]["table"]["title_body_height_ratio"], 1)
        self.assertIn("later user correction on 2026-11-26", item["provenance"]["relationship"])

    def test_explicit_palette_preserves_typography_and_custom_tokens_need_no_recolour(self):
        self.assertEqual(apply_palette(self.tokens, None), self.tokens)
        original = copy.deepcopy(self.tokens)
        changed = apply_palette(self.tokens, "classic")
        self.assertEqual(self.tokens, original)
        self.assertEqual(changed["font"], self.tokens["font"])
        self.assertAlmostEqual(resolve_text_style(changed, "body")["font_size"] * .75, 14)
        self.assertEqual(palette_color(changed, "danger"), "#CB333B")
        self.assertEqual(palette_color(changed, "body"), "#000000")
        self.assertEqual(changed["theme"]["slots"], describe_palette("classic")["theme_slots"])

    def test_real_builds_default_and_selected_classic_match_actual_colour(self):
        svgs = []
        for key in (None, "classic"):
            out = self.root / (key or "omitted")
            build_project(self.author(key), out, geometry_policy="computed")
            svgs.append(next((out / "svg_output").glob("*.svg")).read_text(encoding="utf-8"))
            receipt = json.loads((out / "engine-receipt.json").read_text(encoding="utf-8"))
            tokens = json.loads((out / "tokens.json").read_text(encoding="utf-8"))
            self.assertIn("assets/design-system/palettes.json", receipt["data_dependencies"])
            self.assertEqual(receipt["palette_id"], key)
            self.assertEqual(tokens["theme"]["slots"], describe_palette("classic")["theme_slots"])
            for color in ("#000000", "#84BD00", "#333F48"):
                self.assertIn(color, svgs[-1])
        self.assertEqual(svgs[0], svgs[1])

    def test_invalid_id_cannot_publish(self):
        for key in ("unknown", 123, {}, "../../custom", "report-default", "ant-business", "carbon-teal", "carbon-indigo", "nord-report", "consulting-spectrum"):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    build_project(self.author(key), self.root / "invalid", geometry_policy="computed")
                self.assertFalse((self.root / "invalid").exists())

    def test_scale_endpoints_and_neutral_are_not_reversed(self):
        selected = describe_palette("classic")
        self.assertEqual(interpolate_scale(selected["sequential"], 0, 0, 10), selected["sequential"][0])
        self.assertEqual(interpolate_scale(selected["sequential"], 10, 0, 10), selected["sequential"][-1])
        self.assertEqual(interpolate_scale(selected["diverging"], 0, -10, 10), '#D9D9D9')

    def test_small_labels_use_actual_luminance_contrast(self):
        for palette in palette_catalog():
            for color in palette["categorical"]:
                self.assertGreaterEqual(contrast_ratio(label_ink(color), color), 4.5)
        self.assertEqual(label_ink("#FFFFFF"), "#333F48")

    def test_chart_cli_carries_top_level_palette_id(self):
        req = {"asset": "chart.bar", "data": {"categories": ["A", "B"],
            "series": [{"name": "observed", "values": [10, 20]}]}, "palette_id": "classic"}
        path = self.root / "request.json"
        path.write_text(json.dumps(req), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"), "chart-build",
            "--request", str(path), "--output", str(self.root / "cli")], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        author = json.loads((self.root / "cli/inputs/presentation.project.json").read_text(encoding="utf-8"))
        self.assertEqual(author["brief"]["palette_id"], "classic")


if __name__ == "__main__":
    unittest.main()
