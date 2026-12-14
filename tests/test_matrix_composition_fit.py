"""Check the actual text frames, plotted values and label ownership in dense diagrams."""
from __future__ import annotations

from copy import deepcopy
from itertools import combinations
import math
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

SRC = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SRC / "how-to-report/scripts"), str(SRC / "shared/scripts")]

from presentation_canvas_svg import _engine_helpers
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import as_is_to_be_svg, quadrant_matrix_svg, venn_overlap_svg
from report_ppt import TemplateInputError


def fixture(name, **overrides):
    spec = deepcopy(UI_BLOCKS[name]["example"])
    if not isinstance(spec, dict):
        raise AssertionError(f"{name}: missing example object")
    spec.update(overrides)
    return spec


def tagged(root, kind):
    return [e for e in root if re.fullmatch(f"{kind}[0-9]+", e.attrib["id"].rsplit("-", 1)[-1])]


def content(root, kind):
    return "".join("".join(e.text for e in tagged(root, kind)).split())


def rect(e):
    x, y, w, h = (float(e.attrib[k]) for k in ("x", "y", "width", "height"))
    return x, y, x + w, y + h


def disk(e):
    return tuple(float(e.attrib[k]) for k in ("cx", "cy", "r"))


def clearance(circle, box):
    x, y, r = circle
    a, b, c, d = box
    return math.hypot(max(0, a - x, x - c), max(0, b - y, y - d)) - r


class MatrixCompositionFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = _engine_helpers()

    def render(self, render, spec):
        old = deepcopy(spec)
        svg, width, height = render(spec, diagram_colors())
        self.assertEqual(spec, old)
        self.assertNotIn("…", svg)
        self.assertLessEqual(height, spec.get("_max_height", math.inf))
        root = ET.fromstring(svg)
        boxes = {}
        for el in root.findall("{*}text"):
            size = float(el.attrib["font-size"])
            self.assertGreaterEqual(size, 14)
            w = self.engine["measure_text"](el.text, family=el.get("font-family"), size=size,
                                            weight=el.get("font-weight", "400"))
            box = self.engine["text_box"](x=float(el.attrib["x"]), baseline_y=float(el.attrib["y"]) + .35 * size,
                                          size=size, lines=1, dy=size * 1.25, width=w, anchor=el.get("text-anchor"))
            a, b, c, d = box["x"], box["top"], box["x"] + box["width"], box["bottom"]
            self.assertGreaterEqual(min(a, b, width - c, height - d), 0, el.text)
            boxes[el] = (a, b, c, d)
        for a, b in combinations(boxes.values(), 2):
            self.assertGreaterEqual(max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]), 1.5)
        return root, boxes

    def test_quadrant_text_occupies_its_own_quadrant_and_avoids_every_dot(self):
        for width in (433, 466, 548, 630, 748, 1180):
            with self.subTest(width=width):
                spec = fixture("quadrant_matrix", canvas_width=width, _max_height=422)
                root, boxes = self.render(quadrant_matrix_svg, spec)
                regions = [rect(q) for q in tagged(root, "qb")]
                dots = [disk(e) for e in tagged(root, "pt")]
                self.assertEqual(len(dots), len(spec["items"]))
                for i, item in enumerate(spec["items"]):
                    x, y, _ = dots[i]
                    x0, y0 = regions[0][:2]
                    x1, y1 = regions[-1][2:]
                    self.assertAlmostEqual(x, x0 + 24 + item["x"] * (x1 - x0 - 48) / 100, delta=.2)
                    self.assertAlmostEqual(y, y1 - 24 - item["y"] * (y1 - y0 - 48) / 100, delta=.2)
                    for b in boxes.values():
                        self.assertGreaterEqual(clearance(dots[i], b), 2.8)
                pieces = iter(tagged(root, "pl"))
                for item in spec["items"]:
                    key = int(item["x"] >= 50) + (0 if item["y"] >= 50 else 2)
                    x0, y0, x1, y1 = regions[key]
                    phrase = "".join(item["label"].split())
                    text = ""
                    while text != phrase:
                        el = next(pieces)
                        a, b, c, d = boxes[el]
                        self.assertGreaterEqual(min(a - x0, b - y0, x1 - c, y1 - d), 2)
                        text += "".join(el.text.split())
                        self.assertTrue(phrase.startswith(text))
                self.assertIsNone(next(pieces, None))

    def test_quadrant_rejects_collocated_markers_and_nonnumeric_axes(self):
        spec = fixture("quadrant_matrix")
        a, b = spec["items"][:2]
        b.update(x=a["x"], y=a["y"])
        with self.assertRaisesRegex(TemplateInputError, "markers"):
            quadrant_matrix_svg(spec, diagram_colors())
        for value in (False, float("nan"), -1, 101):
            b.update(x=value)
            with self.subTest(value=value), self.assertRaisesRegex(TemplateInputError, "numeric x, y"):
                quadrant_matrix_svg(spec, diagram_colors())
        with self.assertRaisesRegex(TemplateInputError, "insufficient space"):
            quadrant_matrix_svg(fixture("quadrant_matrix", _max_height=105), diagram_colors())

    def test_comparison_reserves_both_metric_and_delta_without_sacrificing_the_premises(self):
        for width in (630, 748, 1180):
            with self.subTest(width=width):
                spec = fixture("as_is_to_be", canvas_width=width, _max_height=433)
                root, boxes = self.render(as_is_to_be_svg, spec)
                badge = rect(tagged(root, "pill")[0])
                metric = boxes[tagged(root, "rmv")[0]]
                caption = boxes[tagged(root, "rml")[0]]
                self.assertGreaterEqual(max(badge[0] - metric[2], badge[1] - metric[3]), 7.9)
                self.assertGreaterEqual(caption[1] - badge[3], 8)
                self.assertEqual(content(root, "rmv"), "74%–80%")
                self.assertEqual(content(root, "pillt"), "+38~44pct")
                self.assertEqual(content(root, "rml"), "3,100–3,350家")
                self.assertEqual(content(root, "pl"), "".join("".join(spec["assumptions"]["premises"]).split()))
                self.assertIn("15%例外白名单复核", content(root, "rr"))
                self.assertTrue(tagged(root, "pb")[0].get("stroke-dasharray"))
                self.assertIsNone(tagged(root, "ab")[0].get("stroke-dasharray"))

    def test_missing_metric_rebuttal_and_short_slots_fail_explicitly(self):
        spec = fixture("as_is_to_be")
        del spec["to_be"]["metric"]
        with self.assertRaisesRegex(TemplateInputError, "metric"):
            as_is_to_be_svg(spec, diagram_colors())
        with self.assertRaisesRegex(TemplateInputError, "rebuttal"):
            as_is_to_be_svg(fixture("as_is_to_be", rebuttal={"concern": "未通过复核"}), diagram_colors())
        with self.assertRaisesRegex(TemplateInputError, "insufficient space"):
            as_is_to_be_svg(fixture("as_is_to_be", _max_height=140), diagram_colors())

    def test_venn_exclusive_text_corners_clear_the_other_disks_and_center_badge(self):
        for width, count in ((356, 3), (433, 3), (630, 3), (740, 2), (1180, 3)):
            with self.subTest(width=width, count=count):
                spec = fixture("venn_overlap", canvas_width=width, _max_height=433)
                spec["sets"] = spec["sets"][:count]
                root, boxes = self.render(venn_overlap_svg, spec)
                disks = [disk(e) for e in tagged(root, "vc")]
                self.assertEqual(len(disks), count)
                badge = rect(tagged(root, "ib")[0])
                self.assertEqual(content(root, "vi"), "".join("".join(
                    p for group in spec["sets"] for p in group["items"]).split()))
                for i, (x, y, r) in enumerate(disks):
                    self.assertLess(math.hypot((badge[0] + badge[2]) / 2 - x, (badge[1] + badge[3]) / 2 - y), r)
                    # This sample fits in three lines. Keep title and both items inside the same set.
                    for node in [tagged(root, "vl")[i], *tagged(root, "vi")[2 * i:2 * i + 2]]:
                        b = boxes[node]
                        for u in b[::2]:
                            for v in b[1::2]:
                                self.assertLess(math.hypot(x - u, y - v), r - 2)
                        for j, circle in enumerate(disks):
                            if i != j:
                                self.assertGreater(clearance(circle, b), 2)
                        self.assertGreater(max(b[0] - badge[2], badge[0] - b[2], b[1] - badge[3], badge[1] - b[3]), 3)

    def test_venn_never_silently_discards_a_third_item(self):
        spec = fixture("venn_overlap")
        spec["sets"][1]["items"].append("范围限制必须保留")
        with self.assertRaisesRegex(TemplateInputError, r"sets\[1\]\.items"):
            venn_overlap_svg(spec, diagram_colors())


if __name__ == "__main__":
    unittest.main()
