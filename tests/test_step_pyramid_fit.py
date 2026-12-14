"""Composed step cards and pyramid tiers must retain the complete input."""
from itertools import combinations
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_canvas_svg import _engine_helpers
from presentation_ui_diagrams import FONT
from presentation_ui_topologies_ext import step_sequence_svg, pyramid_tiers_svg
from report_ppt import TemplateInputError


def bounds(node):
    helpers = _engine_helpers()
    size = float(node.get("font-size"))
    width = helpers["measure_text"](node.text, family=FONT, size=size, weight=node.get("font-weight", "400"))
    b = helpers["text_box"](x=float(node.get("x")), baseline_y=float(node.get("y")),
                            size=size, lines=1, dy=size * 1.25, width=width, anchor=node.get("text-anchor"))
    return b["x"], b["top"], b["x"] + width, b["bottom"]


class StepPyramidFitTests(unittest.TestCase):
    def check_marks(self, result):
        svg, width, height = result
        self.assertNotIn("…", svg)
        xml = ET.fromstring(svg)
        text = xml.findall(".//{*}text")
        boxes = [bounds(t) for t in text]
        for el, (left, top, right, bottom) in zip(text, boxes):
            self.assertGreaterEqual(float(el.get("font-size")), 13)
            self.assertGreaterEqual(min(left, top, width - right, height - bottom), 0)
        for a, b in combinations(boxes, 2):
            self.assertGreaterEqual(max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]), 1)
        return xml, text

    def test_pyramid_text_fits_narrow_edges_and_direction(self):
        tiers = [{"label": k + "季度订单复测", "detail": "核对\n留档", "metric": f"{i}件"}
                 for i, k in enumerate("甲乙丙丁戊", 1)]
        for direction in ("up", "down"):
            out = pyramid_tiers_svg(dict(direction=direction, tiers=tiers, canvas_width=450, _max_height=448))
            xml, text = self.check_marks(out)
            polygons = xml.findall(".//{*}polygon")
            self.assertEqual(len(polygons), len(tiers))
            ends = []
            for poly, tier in zip(polygons, tiers):
                (a, y), (b, _), (c, yy), (d, _) = [tuple(map(float, q.split(","))) for q in poly.get("points").split()]
                ends.append(b - a)
                row = [t for t in text if y <= float(t.get("y")) <= yy]
                self.assertEqual("".join(t.text for t in row), tier["label"] + tier["metric"] + "核对留档")
                for el in row:
                    if el.get("text-anchor") == "middle":
                        l, t, r, u = bounds(el)
                        self.assertGreater(min(l - max(a, d), min(b, c) - r, t - y, yy - u), 1)
            self.assertEqual(ends, sorted(ends, reverse=direction == "down"))

    def test_short_items_hug_content_and_narrow_slot_reflows(self):
        steps = [{"title": k + "季度订单复测", "items": ["登记"]} for k in "甲乙丙丁"]
        compact = step_sequence_svg(dict(steps=steps, canvas_width=1080))
        narrow = step_sequence_svg(dict(steps=steps, canvas_width=365, _max_height=450))
        self.assertLess(compact[2], 150)
        self.assertGreater(narrow[2], compact[2])
        for output in (compact, narrow):
            xml, text = self.check_marks(output)
            self.assertEqual("".join(t.text for t in text),
                             "".join(f"{i:02d}" + s["title"] + "登记" for i, s in enumerate(steps, 1)))
            self.assertEqual(len(xml.findall(".//{*}polygon")), len(steps) - 1)

    def test_explicit_variants_keep_all_items_icons_and_gates(self):
        steps = [{"title": k + "交接", "items": ["检查", "调整", "登记", "同步\n确认"],
                  "icon": "lock", "owner": "运营组", "gate": "D2"} for k in "甲乙丙丁"]
        for variant, rows in (("horizontal", 1), ("serpentine", 2)):
            xml, text = self.check_marks(step_sequence_svg(dict(
                steps=steps, variant=variant, canvas_width=970, flow_style="dark_header_step")))
            self.assertEqual(len(xml.findall(".//{*}icon")), 4)
            self.assertEqual(len({t.get("y") for t in text if t.text in {"01", "02", "03", "04"}}), rows)
            self.assertEqual("".join(t.text for t in text).replace(" ", ""),
                             "".join(f"{i:02d}" + st["title"] + "检查调整登记同步确认运营组·D2"
                                     for i, st in enumerate(steps, 1)))

    def test_insufficient_room_is_reported_without_truncation(self):
        for gen, key, items in [
                (step_sequence_svg, "steps", [{"title": v} for v in "甲乙丙"]),
                (pyramid_tiers_svg, "tiers", [{"label": v} for v in "甲乙丙"])]:
            with self.assertRaisesRegex(TemplateInputError, "insufficient space"):
                gen({key: items, "_max_height": 56})
            items[0].update({"items": ["W" * 108]} if key == "steps" else {"detail": "过长" * 90})
            with self.assertRaises(TemplateInputError):
                gen({key: items, "canvas_width": 380})
