"""Funnel labels and notes survive constrained slots, with no renderer-side clipping."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SRC = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SRC / "how-to-report/scripts"), str(SRC / "shared/scripts")]

from presentation_canvas_svg import _engine_helpers
from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import funnel_flow_svg
from report_ppt import TemplateInputError


def stage_data():
    return [
        {"label": "客户总数", "value": 4250, "note": "第一批线索复查"},
        {"label": "确认到店", "value": 3180, "note": "按销售区域与门店分组"},
        {"label": "其他条件复核", "value": 250, "note": "跟踪进度\n统一口径"},
        {"label": "资料签收", "value": 92, "note": "保留回执 & 复核"},
    ]


def compact(value):
    return "".join(value.split())


class FunnelNoteLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = _engine_helpers()

    def text_box(self, node):
        size = float(node.get("font-size"))
        self.assertGreaterEqual(size, 14)
        w = self.helpers["measure_text"](node.text, family=node.get("font-family"), size=size,
                                          weight=node.get("font-weight", "400"))
        box = self.helpers["text_box"](x=float(node.get("x")), baseline_y=float(node.get("y")) + .35 * size,
                                        size=size, lines=1, dy=size * 1.25, width=w, anchor=node.get("text-anchor"))
        return box["x"], box["top"], box["x"] + box["width"], box["bottom"]

    def test_compact_and_hidden_rates_keep_each_annotation_with_its_stage(self):
        for width in (380, 461, 494, 619, 620, 1180):
            for rates in (True, False):
                with self.subTest(width=width, rates=rates):
                    stages = stage_data()
                    spec = dict(canvas_width=width, _max_height=365, stages=stages, unit=" 家", show_rates=rates)
                    svg, w, h = funnel_flow_svg(spec, diagram_colors())
                    self.assertLessEqual(h, spec["_max_height"])
                    root = ET.fromstring(svg)
                    nodes = root.findall(".//{*}text")
                    boxes = {node: self.text_box(node) for node in nodes}
                    for a, b, c, d in boxes.values():
                        self.assertGreaterEqual(min(a, b, w - c, h - d), 0)
                    for A, B in combinations(boxes.values(), 2):
                        self.assertGreaterEqual(max(A[0] - B[2], B[0] - A[2], A[1] - B[3], B[1] - A[3]), 1.5)
                    polygons = root.findall(".//{*}polygon")
                    self.assertEqual(len(polygons), len(stages))
                    last_width = w
                    for i, poly in enumerate(polygons):
                        (a, top), (b, _), (c, bottom), (d, _) = [
                            tuple(map(float, p.split(","))) for p in poly.get("points").split()]
                        self.assertLessEqual(b - a, last_width + .1)
                        self.assertLessEqual(c - d, b - a + .1)
                        last_width = c - d
                        note, body, rate = [], [], []
                        for node, (x0, y0, x1, y1) in boxes.items():
                            if not top < float(node.get("y")) < bottom:
                                continue
                            tag = node.get("id")
                            if "-rn" in tag:
                                note.append(node.text)
                            elif "-rr" in tag:
                                rate.append(node.text)
                            else:
                                body.append(node.text)
                                self.assertGreaterEqual(min(x0 - d, c - x1, y0 - top, bottom - y1), 2)
                        st = stages[i]
                        self.assertEqual(compact("".join(note)), compact(st["note"]))
                        self.assertEqual(compact("".join(body)), st["label"] + f"{st['value']:,}家")
                        expected = [f"转化 {st['value'] / stages[i - 1]['value'] * 100:.1f}%"] if i and rates else []
                        self.assertEqual(rate, expected)

    def test_bad_values_and_impossible_capacity_are_explicit_errors(self):
        for value in (0, -1, True, float("inf"), float("nan"), 9000):
            stages = stage_data()
            stages[1]["value"] = value
            with self.subTest(value=value), self.assertRaises(TemplateInputError):
                funnel_flow_svg({"stages": stages}, diagram_colors())
        spec = {"stages": stage_data(), "canvas_width": 380, "_max_height": 115}
        with self.assertRaisesRegex(TemplateInputError, "insufficient space"):
            funnel_flow_svg(spec, diagram_colors())
        spec["_max_height"] = 550
        spec["stages"][2]["note"] = "Indivisible" * 45
        with self.assertRaisesRegex(TemplateInputError, r"stages\[2\].note"):
            funnel_flow_svg(spec, diagram_colors())

    def test_no_notes_and_close_decimal_values_are_not_rounded_into_one(self):
        spec = dict(canvas_width=520, show_rates=False, stages=[
            {"label": "一", "value": 100.125}, {"label": "二", "value": 100.12}, {"label": "三", "value": .001}
        ])
        markup, _, _ = funnel_flow_svg(spec, diagram_colors())
        self.assertNotIn("-rn", markup)
        self.assertNotIn("-rr", markup)
        labels = [n.text for n in ET.fromstring(markup).findall(".//{*}text")]
        for st in spec["stages"]:
            self.assertTrue(any(s.endswith(str(st["value"])) for s in labels))


if __name__ == "__main__":
    unittest.main()

