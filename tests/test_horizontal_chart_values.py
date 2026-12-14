"""Check observations, signs, origins and variable-width cells in rendered output."""
from __future__ import annotations

import unittest
from copy import deepcopy

import test_chart_spatial_fit as geometry

charts = geometry.charts
error = geometry.TemplateInputError


def _data(cats, *values, names=("本期", "前期", "上年"), **extra):
    return {"categories": cats, "series": [{"name": k, "values": v} for k, v in zip(names, values)], **extra}


def _text(root):
    return [n.text for n in geometry.elements(root, "text")]


def _rows(root):
    axis = geometry.elements(root, "line")[0]
    return [t.text for t in geometry.elements(root, "text")
            if float(t.get("y")) <= float(axis.get("y1")) and t.get("text-anchor") == "middle"]


class HorizontalValueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry.SpatialFitTests.setUpClass()
        cls.fixture = geometry.SpatialFitTests()

    def render(self, kind, data, w=650, h=340, **options):
        item = {"id": "chart", "asset": "chart." + kind, "type": "chart", "data": data,
                "frame": [3, 5, w, h], "options": options}
        before = deepcopy(item)
        root = charts.render_chart_asset(self.fixture.renderer, item)
        self.assertEqual(item, before)
        self.fixture.assert_text_clear(root)
        for t in geometry.elements(root, "text"):
            x, y, right, bottom = geometry.text_bounds(t)
            self.assertGreaterEqual(float(t.get("font-size")), 12)
            self.assertGreaterEqual(min(x - 3, y - 5, 3 + w - right, 5 + h - bottom), -.1, t.text)
        return root

    def test_asymmetric_signed_stack_has_negative_tick_true_zero_and_column_keys(self):
        data = _data(["Retail", "Dept. A"], [-28, 95], [43, 94])
        root = self.render("diverging-stacked-bar", data, 280, 140, show_values=True, legend_position="direct")
        axis, origin, *_ = geometry.elements(root, "line")
        left, right, bottom = geometry.numbers(axis, "x1 x2 y1")
        zero = left + (right - left) * 28 / 217
        self.assertAlmostEqual(float(origin.get("x1")), zero)
        ticks = [t.text for t in geometry.elements(root, "text") if float(t.get("y")) > bottom]
        self.assertCountEqual(ticks, ["-28", "0", "150"])
        self.assertEqual(_rows(root), ["-28", "95", "43", "94"])
        nodes = [t for t in geometry.elements(root, "text") if float(t.get("y")) < bottom]
        for name, a, b in [("本期", "-28", "95"), ("前期", "43", "94")]:
            group = {t.text: float(t.get("x")) for t in nodes if t.text in {name, a, b}}
            self.assertEqual(group[a], group[b])
            self.assertLess(abs(group[name] - group[a]), 32)

    def test_complete_normalized_labels_and_balanced_percent_axis(self):
        data = _data(["新渠道", "利息", "运营费"], [450, 0, 410], [580, 820, 490])
        for kind in ("spine", "proportional-stacked-bar"):
            root = self.render(kind, data, 421.28, 480, show_values=True, show_totals=True,
                               legend_position="right")
            text = _text(root)
            self.assertEqual([v for v in text if v.endswith("%")][:3], ["0%", "50%", "100%"])
            self.assertEqual(_rows(root), ["合计", "44%", "0%", "46%", "56%", "100%", "54%", "1030", "820", "900"])
            self.assertEqual(len([r for r in geometry.elements(root, "rect") if float(r.get("height")) > 12]), 5)
            root = self.render(kind, data, show_values=True, show_totals=False, label_content="value")
            self.assertNotIn("合计", _text(root))
            self.assertEqual(_rows(root), ["450", "0", "410", "580", "820", "490"])

    def test_totals_and_observations_are_independent(self):
        data = _data(["新增量KPI", "YTD", "经销商网络"], [10, 15, 22], [25, 29, 13], names=("在售车系", "计划车系"))
        for options in ({}, {"show_values": False}):
            root = self.render("proportional-stacked-bar", data, 280, 140, show_totals=True, **options)
            self.assertEqual(_rows(root), ["35", "44", "35"])
            self.assertIn("合计", _text(root))
        with self.assertRaisesRegex(error, "stacked"):
            self.render("paired-bar", data, show_totals=True)

    def test_mirrored_counts_do_not_acquire_negative_signs(self):
        root = self.render("population-pyramid", _data(["西区", "经销商网络"], [0, 30], [100, 10]),
                           400, 180, show_values=True)
        self.assertEqual(_rows(root), ["0", "30", "100", "10"])
        self.assertFalse(any(v.startswith("-") for v in _text(root)))
        axis, origin, *_ = geometry.elements(root, "line")
        a, b = geometry.numbers(axis, "x1 x2")
        self.assertAlmostEqual(float(origin.get("x1")), (a + b) / 2)

    def test_no_phantom_zero_or_precision_loss_at_decimal_boundaries(self):
        raw = _data(["甲", "乙", "丙"], [-.004, 0, .004])
        root = self.render("diverging-bar", raw, show_values=True, decimals=2)
        self.assertEqual(_rows(root), ["-0.01<值<0", "0.00", "0<值<0.01"])
        self.assertEqual(len(geometry.elements(root, "rect")), 2)
        raw = _data(["甲", "乙"], [.001, 1], [1, 0])
        root = self.render("spine", raw, show_values=True, show_totals=True, decimals=0)
        self.assertEqual(_rows(root), ["<1%", "100%", ">99%", "0%", "1", "1"])
        raw = _data(["甲", "乙"], [.1, 4.5], [.2, 1.75])
        root = self.render("diverging-stacked-bar", raw, show_totals=True)
        self.assertEqual(_rows(root), ["0.3", "6.25"])

    def test_format_and_unit_conflicts_are_not_silently_inferred(self):
        data = _data(["A", "B"], [12.35, 7.75], unit="$")
        root = self.render("bar", data, show_values=True, number_format="currency", decimals=2)
        self.assertEqual(_rows(root), ["$12.35", "$7.75"])
        with self.assertRaisesRegex(error, "percentage"):
            self.render("bar", data, show_values=True, label_content="percent")
        data["unit"] = "%"
        root = self.render("bar", data, show_values=True, label_content="both", number_format="percent", decimals=2)
        self.assertEqual(_rows(root), ["12.35%", "7.75%"])
        with self.assertRaisesRegex(error, "percentage"):
            self.render("bar", data, show_values=True, label_content="percent", number_format="pp")

    def test_ordered_and_paired_keep_the_category_with_each_observation(self):
        data = _data(["甲", "乙", "丙"], [5, 10, 3], [22, 14, 0])
        expected = ["甲 5", "乙 10", "丙 3", "甲 22", "乙 14", "丙 0"]
        for key in ("paired-bar", "ordered-bar"):
            root = self.render(key, data, 540, 170, show_values=True, label_content="category_value")
            order = (1, 0, 2, 4, 3, 5) if key == "ordered-bar" else range(6)
            self.assertEqual(_rows(root), [expected[i] for i in order])
        with self.assertRaisesRegex(error, "capacity"):
            self.render("paired-bar", data, 280, 140, show_values=True, legend_position="none")
        data["series"][1]["values"][0] = None
        with self.assertRaisesRegex(error, "finite"):
            self.render("paired-bar", data, show_values=True)

    def test_reference_is_in_the_value_domain_and_not_drawn_over_readings(self):
        data = _data(["甲", "乙"], [10, 25], reference_lines=[{"kind": "target", "value": 40}])
        root = self.render("bar", data, show_values=True)
        self.assertIn("目标 40", _text(root))
        axis = geometry.elements(root, "line")[0]
        line, = [v for v in geometry.elements(root, "line") if v.get("stroke-dasharray")]
        self.assertEqual(float(line.get("x1")), float(axis.get("x2")))
        for t in geometry.elements(root, "text"):
            if t.text in {"10", "25"} and float(t.get("y")) < float(axis.get("y1")):
                self.assertGreater(geometry.text_bounds(t)[0], float(line.get("x1")))
        with self.assertRaisesRegex(error, "reference line"):
            self.render("proportional-stacked-bar", data)

    def test_horizontal_range_values_have_dedicated_space(self):
        data = {"categories": ["经销商网络", "分支机构"], "ranges": [
            {"low": 0, "value": 10.1, "high": 11, "target": 10.3},
            {"low": 3, "value": 8, "high": 19, "target": 7}]}
        for key in ("dot-plot", "bullet"):
            root = self.render(key, data, 385, 158, show_values=True)
            self.assertEqual(_rows(root), ["10.1 (-0.2)", "8 (+1)"])
            self.assertIn("经销商网络", _text(root))

    def test_mosaic_width_and_area_follow_original_denominators(self):
        data = _data(["东区", "西区"], [0, 30], [10, 10])
        root = self.render("marimekko", data, show_values=True, show_totals=True, label_content="both")
        cells = [r for r in geometry.elements(root, "rect") if r.get("stroke-width")]
        self.assertEqual(len(cells), 3)
        xwh = [geometry.numbers(r, "x width height") for r in cells]
        self.assertAlmostEqual(xwh[1][1], 4 * xwh[0][1])
        self.assertAlmostEqual(xwh[1][2], 3 * xwh[2][2])
        nodes = {t.text: float(t.get("x")) for t in geometry.elements(root, "text")}
        for cat, labels in [("东区", ["0 (0%)", "10 (100%)", "10 (20%)"]),
                            ("西区", ["30 (75%)", "10 (25%)", "40 (80%)"])]:
            for label in labels:
                self.assertAlmostEqual(nodes[label], nodes[cat])
        root = self.render("marimekko", data, show_values=True, show_totals=False, label_content="category_value")
        self.assertNotIn("10 (20%)", _text(root))
        self.assertIn("东区 0", _text(root))

    def test_final_zero_has_a_colour_key_not_a_leader_to_another_cell(self):
        data = _data(["A", "B"], [25, 0], [35, 50])
        root = self.render("marimekko", data, legend_position="direct", show_values=False)
        cells = [r for r in geometry.elements(root, "rect") if r.get("stroke-width")]
        swatch, = [r for r in geometry.elements(root, "rect") if not r.get("stroke-width")]
        leader, = geometry.elements(root, "line")
        self.assertEqual(swatch.get("fill"), cells[0].get("fill"))
        self.assertEqual(leader.get("stroke"), cells[-1].get("fill"))

    def test_full_width_legend_packs_without_truncating_any_name(self):
        names = ["试点区域", "计划区域", "常规区域", "优化区域", "拓展网点"]
        data = _data(["总部", "销售"], *[[i, i + 20] for i in range(5)], names=names)
        for key, pos in (("bar", "top"), ("marimekko", "bottom")):
            root = self.render(key, data, 325, 320, legend_position=pos, show_values=False)
            entries = [t for t in geometry.elements(root, "text") if t.text in names]
            self.assertEqual([v.text for v in entries], names)
            self.assertGreater(len({v.get("y") for v in entries}), 1)
        with self.assertRaisesRegex(error, "capacity"):
            self.render("marimekko", data, 280, 445, x_label="总部预估未分配渠道与交期", legend_position="right")

    def test_long_axis_name_uses_its_own_measured_bold_width(self):
        data = _data(["利息", "定价", "原材料"], [-7, 95, 78], [30, 50, -68],
                     [-112, 81, 19], [-37, 74, 1], names=list("ABCD"))
        title = "接收日期与分支机构年度"
        root = self.render("diverging-stacked-bar", data, 280, 280, y_label=title, show_gridlines=True)
        node, = [t for t in geometry.elements(root, "text") if t.text == title]
        self.assertEqual(node.get("font-weight"), "700")
        self.assertEqual(float(node.get("font-size")), 15)
        with self.assertRaisesRegex(error, "capacity"):
            self.render("diverging-stacked-bar", data, 280, 280, y_label=title * 2)


if __name__ == "__main__":
    unittest.main()
