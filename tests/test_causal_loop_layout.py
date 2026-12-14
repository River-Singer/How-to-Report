"""Regression coverage for composed feedback loops, including a narrow context slot."""
from __future__ import annotations

import math
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
for folder in ("how-to-report", "shared"):
    path = str(SOURCE / folder / "scripts")
    if path not in sys.path:
        sys.path.insert(0, path)

from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
from presentation_ui_v037_batch import causal_loop_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


class CausalLoopLayoutTests(unittest.TestCase):
    def assert_visible(self, spec):
        markup, width, height = causal_loop_svg(spec, {})
        self.assertLessEqual(height, spec["_max_height"])
        root = ET.fromstring(markup)
        circles = root.findall("{*}circle")
        cards = [el for el in root.findall("{*}rect")[1:] if float(el.get("height")) > 30]
        self.assertEqual(len(cards), len(spec["nodes"]))
        self.assertEqual(len(circles), 1 if "links" not in spec else len(cards) + 1)
        self.assertEqual(len(root.findall("{*}polygon")), len(cards))
        for card in cards:
            x, y, w, h = (float(card.get(k)) for k in ("x", "y", "width", "height"))
            self.assertGreaterEqual(min(x, y, width - x - w, height - y - h), 0)
            for circle in circles:
                cx, cy, r = (float(circle.get(k)) for k in ("cx", "cy", "r"))
                gap = math.hypot(max(x - cx, 0, cx - x - w), max(y - cy, 0, cy - y - h)) - r
                self.assertGreater(gap, 1)
        texts = root.findall("{*}text")
        shown = "".join("".join(el.itertext()) for el in texts)
        expected = [spec["loop_type"], spec["loop_title"]]
        for node in spec["nodes"]:
            expected.extend([node["label"], node.get("detail", "")])
        self.assertTrue("".join(shown.split()).endswith("".join("".join(expected).split())))
        self.assertGreaterEqual(min(float(t.get("font-size")) for t in texts), 13)
        return texts

    def test_narrow_context_keeps_the_core_and_complete_labels(self):
        spec = dict(UI_BLOCKS["causal_loop"]["example"], canvas_width=356, _max_height=420)
        texts = self.assert_visible(spec)
        self.assertEqual([t.text for t in texts[:4]], ["+", "+", "//", "+"])
        self.assertIn("员工提前囤积额度", [t.text for t in texts])
        self.assertEqual(causal_loop_svg(spec, {}), causal_loop_svg(spec, {}))

    def test_reflow_for_different_node_counts_and_dark_headers(self):
        for n in range(3, 7):
            with self.subTest(n=n):
                nodes = [dict(label=f"变量{i}", detail="测试反馈", highlight=i == 0) for i in range(n)]
                spec = dict(nodes=nodes, loop_title="资源反馈调节回路", loop_type="B-",
                            card_style="dark_header_body", canvas_width=940, _max_height=385)
                texts = self.assert_visible(spec)
                self.assertTrue(all(el.get("fill") == "#FFFFFF" for el in texts if el.text.startswith("变量")))

    def test_no_feasible_ring_requests_reflow_instead_of_clipping(self):
        example = UI_BLOCKS["causal_loop"]["example"]
        for attrs in [dict(canvas_width=160), dict(_max_height=180), dict(loop_title="反馈" * 32),
                      dict(nodes=[dict(label="A" * 60)] * 3)]:
            with self.subTest(attrs=attrs), self.assertRaisesRegex(TemplateInputError, "cannot fit"):
                causal_loop_svg(dict(example, **attrs, links=[dict(polarity="+")] * len(attrs.get("nodes", example["nodes"]))), {})

    def test_signed_edges_determine_loop_type(self):
        for polarities, expected in [
                (["NEG", "+", "+"], ["−", "+", "+", "B-", "调节回路"]),
                (["−", "neg", "pos"], ["−", "−", "+", "R+", "增强回路"])]:
            spec = dict(nodes=list("甲乙丙"), links=[dict(polarity=p) for p in polarities])
            markup = causal_loop_svg(spec, {})[0]
            self.assertEqual([t.text for t in ET.fromstring(markup).findall("{*}text")][:5], expected)
            with self.assertRaisesRegex(TemplateInputError, "contradicts"):
                causal_loop_svg(dict(spec, loop_type="B-" if expected[3] == "R+" else "R+"), {})

    def test_incomplete_or_unknown_edges_never_default_to_positive(self):
        example = dict(nodes=list("甲乙丙"))
        pos = dict(polarity="+")
        for links in [None, "+++", [], [pos] * 2, [pos] * 4, [pos, pos, {}],
                      [pos, pos, None], [pos, pos, dict(polarity="other")]]:
            with self.subTest(links=links), self.assertRaisesRegex(TemplateInputError, "links"):
                causal_loop_svg(dict(example, links=links), {})
        with self.assertRaisesRegex(TemplateInputError, "loop_type"):
            causal_loop_svg(dict(example, links=[pos, pos, dict(polarity="delay")]), {})
        self.assertIn("R+", causal_loop_svg(example, {})[0])
        unsigned = causal_loop_svg(dict(example, loop_type="B-"), {})[0]
        self.assertNotIn(">+</text>", unsigned)
