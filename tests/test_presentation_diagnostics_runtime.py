"""Page-local measurement reuse preserves estimates and runtime isolation."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src/how-to-report"
sys.path[:0] = [str(SOURCE / "scripts"), str(SOURCE.parent / "shared/scripts")]

import ppt_runtime
from presentation_content_diagnostics import (
    _chart_content, _occupancy, _text_region, analyze_page,
)
from presentation_library import profile_path
from report_ppt import load_template


class DiagnosticRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(tokens=profile_path())

    def setUp(self):
        self.page = {"id": "runtime-scope", "intent": "analysis"}
        self.texts = [
            {"id": "plain", "type": "text", "text": "页面分析 Page analysis", "frame": [40, 40, 400, 80]},
            {"id": "runs", "type": "text", "runs": [{"text": "正常 "}, {"text": "Bold", "weight": 700}],
             "style": {"align": "center"}, "frame": [460, 40, 400, 80]},
            {"id": "rotated", "type": "text", "text": "第一行\n第二行", "rotation": 8,
             "frame": [40, 160, 400, 120]},
        ]
        self.charts = [{"id": name, "type": "chart", "asset": "chart.bar",
                        "frame": [x, 350, 300, 200],
                        "data": {"categories": ["A"], "series": [{"name": "n", "values": [10]}]}}
                       for name, x in (("chart-a", 40), ("chart-b", 440))]
        self.scene = {"elements": [*self.texts, {"id": "nested", "type": "group", "children": self.charts}]}
        # The diagnostic consumes actual emitted chart marks. These small direct
        # SVG fixtures exercise supported asset bars, surfaces and measured labels.
        self.svg = '<svg xmlns="http://www.w3.org/2000/svg">' + ''.join(
            f'<g id="{name}"><rect x="{x}" y="350" width="300" height="200" fill="#ffffff"/>'
            f'<rect x="{x+40}" y="400" width="140" height="30" fill="#003591"/>'
            f'<text x="{x+40}" y="470" font-size="16" font-family="Arial">A 10</text></g>'
            for name, x in (("chart-a", 40), ("chart-b", 440))) + '</svg>'

    def analyze(self):
        return analyze_page(self.page, self.scene, self.tokens, rendered_svg=self.svg)

    def test_mixed_text_and_charts_share_one_check_without_changing_measurements(self):
        expected_texts = [_text_region(item, {}, self.tokens) for item in self.texts]
        expected_occupancy = _occupancy(self.page, self.scene, expected_texts,
                                      (1280, 720), None, self.svg)
        before = copy.deepcopy(self.scene)
        with patch.object(ppt_runtime, "_engine_modules", wraps=ppt_runtime._engine_modules) as resolve:
            report = self.analyze()
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(report["observations"]["text_regions"], expected_texts)
        self.assertEqual(report["occupancy"], expected_occupancy)
        self.assertEqual(self.scene, before)
        self.assertGreater(report["occupancy"]["known_chart_footprint_fraction"], 0)

    def test_standalone_helpers_and_each_analysis_revalidate(self):
        svg_index = {node.get("id"): node for node in ET.fromstring(self.svg).iter() if node.get("id")}
        with patch.object(ppt_runtime, "_engine_modules", wraps=ppt_runtime._engine_modules) as resolve:
            first = self.analyze()
            self.assertEqual(resolve.call_count, 1)
            self.assertEqual(first, self.analyze())
            self.assertEqual(resolve.call_count, 2)
            _text_region(self.texts[0], {}, self.tokens)
            self.assertEqual(resolve.call_count, 3)
            _chart_content(self.charts[0], svg_index)
            self.assertEqual(resolve.call_count, 4)

    def test_new_analysis_rejects_changed_module_origin_and_missing_helper(self):
        self.analyze()
        import text_measure
        from svg_quality import checker
        with patch.object(text_measure, "__file__", str(SOURCE / "foreign-text-measure.py")):
            with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "conflicting PPT module"):
                self.analyze()
        with patch.object(checker, "_estimate_single_line_text_frame_width", None):
            with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "measurement helpers"):
                self.analyze()
        # A failed resolution must not poison the next analysis.
        self.assertEqual(self.analyze()["occupancy"]["status"], "complete_estimate")

    def test_new_analysis_rejects_switching_runtime_package(self):
        self.analyze()
        with tempfile.TemporaryDirectory(prefix="diagnostic-foreign-runtime-") as temporary:
            engine = Path(temporary)
            (engine / "scripts").mkdir()
            (engine / "scripts/text_measure.py").write_text("# alternate runtime\n", encoding="utf-8")
            with patch.object(ppt_runtime, "ENGINE", engine):
                with self.assertRaisesRegex(ppt_runtime.PptRuntimeError, "conflicting PPT module"):
                    self.analyze()

    def test_unmeasurable_or_hidden_content_does_not_load_runtime(self):
        scenes = [None, {"elements": []}, {"elements": [
            {**self.texts[0], "opacity": 0},
            {**self.texts[1], "metadata": {"decorative": True}},
            {**self.texts[2], "text": "   "},
            {"id": "unknown", "type": "image", "frame": [40, 40, 400, 300]},
        ]}]
        with patch.object(ppt_runtime, "_engine_modules", side_effect=AssertionError("unexpected runtime load")):
            for scene in scenes:
                analyze_page(self.page, scene, self.tokens)


if __name__ == "__main__":
    unittest.main()
