"""Check exact whole-symbol counts and read back both unit labels from real SVG."""
from __future__ import annotations

import math
import unittest
from decimal import Decimal
from itertools import product
from xml.etree import ElementTree as ET

import test_chart_spatial_fit as geometry

charts = geometry.charts
SYMBOLS = ("isotype", "grouped-symbol", "arc", "gridplot")


def _records(values):
    return {"categories": ["东区", "西区"], "series": [{"name": "登记", "values": values}]}


def _dual():
    return {
        "categories": list("甲乙丙丁"),
        "series_units": ["units", "ratio"],
        "series": [{"name": "本期", "values": [100.157, 100.127, 100.126, 100.149]},
                   {"name": "同期", "values": [.6676, .66736, .66738, .66764666666667]}],
    }


class ChartUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry.SpatialFitTests.setUpClass()
        cls.fixture = geometry.SpatialFitTests()

    def render(self, key, data, options=None, width=840, height=360):
        item = {"id": "asset", "type": "chart", "asset": "chart." + key, "data": data,
                "options": options or {}, "frame": [0, 0, width, height]}
        return charts.render_chart_asset(self.fixture.renderer, item)

    def assert_clear(self, root, labels):
        self.fixture.assert_text_clear(root)
        texts = [node for node in geometry.elements(root, "text") if node.text in labels]
        self.assertCountEqual([t.text for t in texts], labels)
        for node in texts:
            box = geometry.text_bounds(node)
            for disk in geometry.elements(root, "circle"):
                self.assertGreater(geometry.disk_gap(box, geometry.numbers(disk, "cx cy r")), 0)
            for rect in geometry.elements(root, "rect"):
                x, y, w, h = geometry.numbers(rect, "x y width height")
                self.assertTrue(box[2] <= x or x + w <= box[0] or box[3] <= y or y + h <= box[1])

    def test_nonmultiples_are_rejected_before_expanding_or_rounding(self):
        big = 2**53 + 1
        cases = [
            ([1e-9, 5], 1), ([math.nextafter(2, 0), 3], 1),
            ([.1 + .2, .1], .1), ([1, 2], .333333333333),
            ([2 * big + 1, big], big), ([1e17, 1], 1e17),
            ([1, 1], 5e-324), ([200, 201], 1),
        ]
        for key, (values, unit) in product(SYMBOLS, cases):
            with self.subTest(key=key, unit=unit, values=values), self.assertRaisesRegex(
                geometry.TemplateInputError, "^symbol charts need integer counts per symbol_unit"
            ):
                self.render(key, _records(values), {"symbol_unit": unit})

    def test_decimal_input_is_recoverable_independently_of_number_format(self):
        exact = 2**53 + 1
        cases = [
            ([.12, .18], .06), ([1e-323, 1.5e-323], 5e-324),
            ([2e200, 3e200], 1e200), ([2 * exact, 3 * exact], exact),
            ([2 * 10**200, 3 * 10**200], 10**200),
        ]
        for key, (values, unit) in product(SYMBOLS, cases):
            with self.subTest(key=key, unit=unit):
                plot = self.render(key, _records(values), {"symbol_unit": unit, "decimals": 0,
                                                            "legend_position": "none"})
                rows = [node.text.split() for node in geometry.elements(plot, "text")]
                self.assertEqual(len(rows), 1)
                self.assertEqual(len(rows[0]), 2)
                self.assertEqual(Decimal(rows[0][1]), Decimal(str(unit)))
                self.assertEqual(len(geometry.elements(plot, "rect" if key == "gridplot" else "circle")), 5)

    def test_scaled_marks_add_visible_copy_but_unit_one_preserves_output(self):
        from presentation_copy_budget import count_rendered_svg_chars

        for key in SYMBOLS:
            with self.subTest(key=key):
                data = {**_records([2, 3]), "unit": "件"}
                original = self.render(key, data)
                self.assertEqual(ET.tostring(original), ET.tostring(self.render(key, data, {"symbol_unit": 1.0})))
                for scale, values in [(10, [20, 30]), (.5, [1, 1.5])]:
                    scaled = self.render(key, {**_records(values), "unit": "件"}, {"symbol_unit": scale})
                    label = f"每个标记代表 {scale} 件"
                    self.assert_clear(scaled, [label])
                    self.assertEqual(count_rendered_svg_chars(scaled) - count_rendered_svg_chars(original),
                                     len(label.replace(" ", "")))

    def test_unit_has_space_alongside_axis_labels_legend_title_and_formula(self):
        data = {**_records([2.5, 1.75]), "unit": "千美元", "formulas": [{"op": "sum", "label": "合计"}]}
        for key, pos in product(SYMBOLS, ("top", "bottom", "direct", "right", "none")):
            options = {"title": "区域", "x_label": "分区", "y_label": "记录量", "legend_position": pos,
                       "symbol_unit": .25}
            with self.subTest(key=key, pos=pos):
                plot = self.render(key, data, options, 357, 310)
                self.assert_clear(plot, ["每个标记代表 0.25 千美元"])
                texts = [node.text for node in geometry.elements(plot, "text")]
                self.assertTrue({"区域", "分区", "记录量"}.issubset(texts))
                self.assertTrue(any(t.startswith("合计") for t in texts))
                self.assertEqual("东区" in texts, pos != "none")

    def test_an_unplaceable_scale_cannot_silently_disappear(self):
        with self.assertRaisesRegex(geometry.TemplateInputError, "exceeds its allocated container"):
            self.render("gridplot", {**_records([20, 30]), "unit": "单位" * 25}, {"symbol_unit": 10}, 340, 300)

    def test_dual_axis_moves_marks_only_when_the_corners_are_occupied(self):
        data = _dual()
        for width, height, narrow in [(432.8, 247.314, True), (1152, 235.006, False)]:
            with self.subTest(width=width):
                root = self.render("column-line", data, width=width, height=height)
                self.assert_clear(root, data["series_units"])
                texts = geometry.elements(root, "text")
                unit = next(n for n in texts if n.text == "units")
                upper_mark = min(float(n.get("cy")) for n in geometry.elements(root, "circle"))
                if narrow:
                    self.assertLess(geometry.text_bounds(unit)[3], upper_mark - 4)
                else:
                    self.assertAlmostEqual(float(unit.get("y")), upper_mark)

    def test_large_tick_labels_are_exact_and_only_use_available_space(self):
        data = _dual()
        values = [10**14, 3 * 10**13, 2 * 10**13, 10**14]
        for row in data["series"]:
            row["values"] = values
        root = self.render("column-line", data, width=380, height=320)
        self.assert_clear(root, data["series_units"])
        numeric = [Decimal(n.text) for n in geometry.elements(root, "text") if n.text[0].isdigit()]
        expected = [Decimal(str(n)) for n in charts.compute_nice_axis_ticks(0, max(values), integer=True)]
        self.assertCountEqual(numeric, expected * 2)

    def test_categories_can_reclaim_the_unused_part_of_tick_margins(self):
        data = _dual()
        data["categories"] = list("甲乙丙丁戊己庚辛壬癸")
        for row in data["series"]:
            row["values"] = [-i * 10**12 for i in range(1, 11)]
        plot = self.render("column-line", data, width=320, height=239)
        self.assert_clear(plot, data["series_units"])
        labels = [n.text for n in geometry.elements(plot, "text")]
        self.assertTrue(set(data["categories"]).issubset(labels))
        data["categories"] = [f"第{i}个分区" for i in range(10)]
        with self.assertRaisesRegex(geometry.TemplateInputError, "categories or legend cannot fit"):
            self.render("column-line", data, width=320, height=239)

    def test_short_outer_bars_leave_room_in_both_corners(self):
        data = _dual()
        data["series_units"] = ["件", "吨"]
        for row in data["series"]:
            row["values"] = [1, 5, 8, 2]
        root = self.render("column-line", data, width=440, height=250)
        self.assert_clear(root, data["series_units"])
        baseline = next(float(n.get("y")) for n in geometry.elements(root, "text") if n.text == "件")
        self.assertAlmostEqual(baseline, min(float(n.get("cy")) for n in geometry.elements(root, "circle")))

    def test_dual_axis_allows_options_without_hiding_units(self):
        data = _dual()
        data["formulas"] = [{"op": "sum", "series": 0, "label": "合计"}]
        data["annotations"] = [{"type": "diff", "from": "甲", "to": "乙", "label": "变化"}]
        options = {"x_label": "分区", "y_label": "记录", "title": "对比", "show_gridlines": True,
                   "show_values": True}
        self.assert_clear(self.render("column-line", data, options, 770, 416), data["series_units"])
        data["series_units"] = ["件" * 50, "百分比" * 18]
        with self.assertRaisesRegex(geometry.TemplateInputError, "units cannot fit"):
            self.render("column-line", data, options, 770, 416)

