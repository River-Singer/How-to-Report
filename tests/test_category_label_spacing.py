"""Read the rendered chart back independently of the label allocator."""
from __future__ import annotations

import unittest
from copy import deepcopy
from itertools import combinations, pairwise

import test_chart_spatial_fit as geometry

charts = geometry.charts
NAMES = ("本期", "前期", "上年")


def _series(categories, *rows):
    return {"categories": categories, "series": [{"name": name, "values": row} for name, row in zip(NAMES, rows)]}


def _nodes(root, labels):
    return [t for t in geometry.elements(root, "text") if t.text in labels]


class CategorySpacingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry.SpatialFitTests.setUpClass()
        cls.fixture = geometry.SpatialFitTests()

    def render(self, kind, data, width=410, height=317, **options):
        item = {"id": "asset", "type": "chart", "asset": "chart." + kind, "data": data,
                "options": options, "frame": [3, 5, width, height]}
        before = deepcopy(item)
        root = charts.render_chart_asset(self.fixture.renderer, item)
        self.assertEqual(item, before)
        self.fixture.assert_text_clear(root)
        return root

    def centres(self, root, labels, width):
        from text_measure import measure_text
        nodes = _nodes(root, labels)
        self.assertEqual([t.text for t in nodes], labels)
        xs, spans = [], []
        for t in nodes:
            x, y, size = geometry.numbers(t, "x y font-size")
            self.assertEqual(t.get("text-anchor"), "middle")
            self.assertGreaterEqual(size, 16)
            advance = measure_text(t.text, size=size, family=t.get("font-family"), weight="400", include_headroom=False)
            # Outward reserves based on observed PowerPoint bounds, in em.
            left, right = (0, .31) if all("一" <= c <= "鿿" for c in t.text) else (.12, .51)
            lo, hi = x - advance / 2 - size * left, x + advance / 2 + size * right
            self.assertGreaterEqual(lo, 3)
            self.assertLessEqual(hi, 3 + width)
            xs.append(x)
            spans.append((lo, hi, y, size))
        for a, b in combinations(spans, 2):
            self.assertGreaterEqual(max(b[0] - a[1], abs(b[2] - a[2]) - 1.2 * a[3]), .2 * a[3] - .01)
        for x, nxt in pairwise(xs):
            self.assertGreater(nxt, x)
            self.assertAlmostEqual(nxt - x, xs[1] - xs[0], places=5)
        return xs

    def test_native_overhang_and_legend_are_reserved_at_multiple_widths(self):
        cats = ["直营网点", "经销商网络", "线上服务", "渠道代理"]
        for width in (345, 409.76, 421.28, 444.32, 574, 945):
            with self.subTest(width=width):
                root = self.render("paired-column", _series(cats, [75, 120, 90, 165], [105, 84, 135, 126]), width)
                centres = self.centres(root, cats, width)
                bars = geometry.elements(root, "rect")[:8]
                for i, x in enumerate(centres):
                    first = float(bars[i].get("x"))
                    last, band = geometry.numbers(bars[i + 4], "x width")
                    self.assertAlmostEqual((first + last + band) / 2, x)

    def test_spacing_boundary_retains_natural_step_when_it_fits(self):
        from text_measure import measure_text
        labels = ["直营渠道", "新品推广", "产品质量", "渠道服务"]
        data = _series(labels, [19, 43, 24, 13])
        ref = _nodes(self.render("column", data), labels)[0]
        size = float(ref.get("font-size"))
        family = ref.get("font-family")
        half = measure_text(labels[0], size=size, family=family, weight="400", include_headroom=False) / 2
        guard = measure_text(labels[0], size=size, family=family, weight="400") / 2
        limit = max(guard, half + .025 * size) + max(guard, half + .325 * size) + .2 * size
        for initial in (limit - .1, limit + .1):
            width = len(labels) * initial + 7 * size
            root = self.render("column", data, width)
            xs = self.centres(root, labels, width)
            self.assertAlmostEqual(xs[1] - xs[0], max(initial, limit), places=5)
            self.assertEqual(len({t.get("y") for t in _nodes(root, labels)}), 1)

    def test_axis_ends_multilingual_sort_and_shared_centres(self):
        labels = ["华中经销商网络", "7%回购", "FY26 Q4", "External Sales"]
        for kind in ("column", "ordered-column", "proportional-symbol", "ordered-proportional-symbol",
                     "line", "seismogram", "area", "lollipop", "candlestick"):
            with self.subTest(kind=kind):
                values = [7, 45, 16, 12]
                data = _series(labels, values)
                if kind == "candlestick":
                    data = {"categories": labels, "ranges": [{"low": 1, "open": 3, "close": 5, "high": 8}] * 4}
                root = self.render(kind, data, 406.24)
                ordered = [labels[i] for i in (1, 2, 3, 0)] if kind.startswith("ordered-") else labels
                xs = self.centres(root, ordered, 406.24)
                if kind == "candlestick":
                    for line, x in zip(geometry.elements(root, "line")[-4:], xs, strict=True):
                        self.assertAlmostEqual(float(line.get("x1")), x)
                if "symbol" in kind:
                    circles = geometry.elements(root, "circle")
                    scale = float(circles[0].get("r")) ** 2 / values[labels.index(ordered[0])]
                    for disk, x, label in zip(circles, xs, ordered, strict=True):
                        self.assertAlmostEqual(float(disk.get("cx")), x)
                        self.assertAlmostEqual(float(disk.get("r")) ** 2 / values[labels.index(label)], scale)

    def test_shallow_windows_reuse_only_horizontally_empty_space(self):
        labels = ["直销门店", "联合经营"]
        data = _series(labels, [3.2, 6.2], [8.1, 3.8])
        root = self.render("slope", data, 790.1, 142, x_label="区域", title="业务表现")
        self.centres(root, labels, 790.1)
        self.assertEqual(len(_nodes(root, ["区域", "业务表现", "本期", "前期"])), 4)
        root = self.render("proportional-symbol", _series(labels, [62, 62]), 1080, 155,
                           x_label="区域", y_label="件数", title="业务表现")
        self.assertEqual(len(_nodes(root, ["62"])), 2)
        self.assertEqual(len(geometry.elements(root, "circle")), 2)

    def test_wide_grouped_columns_keep_formatted_values_on_their_bars(self):
        data = _series(["一组", "二组"], [31, 42], [12, 17])
        root = self.render("paired-column", data, 840, legend_position="none", show_values=True,
                           number_format="signed", decimals=1)
        figures = _nodes(root, ["+31.0", "+42.0", "+12.0", "+17.0"])
        self.assertEqual(len(figures), 4)
        for node, bar in zip(figures, geometry.elements(root, "rect"), strict=True):
            x, y, width = geometry.numbers(bar, "x y width")
            self.assertAlmostEqual(float(node.get("x")), x + width / 2)
            self.assertLess(geometry.text_bounds(node)[3], y)

    def test_tight_paired_columns_preserve_keys_values_and_category_alignment(self):
        labels = ["执行计划", "品牌", "活跃用户", "经销商网络", "责任部门", "新渠道"]
        rows = [[53, 105, 82, 67, 98, 42], [12, 51, 86, 12, 61, 75]]
        for pos, width in (("direct", 310), ("top", 420), ("bottom", 420), ("right", 480)):
            with self.subTest(pos=pos):
                root = self.render("paired-column", _series(labels, *rows), width, x_label="区域",
                                   show_values=True, legend_position=pos)
                xs = self.centres(root, labels, width)
                keys = _nodes(root, NAMES)
                self.assertEqual([t.text for t in keys], list(NAMES[:2]))
                for key, row in zip(keys, rows):
                    parts = [t for t in geometry.elements(root, "text") if t is not key and t.get("y") == key.get("y")]
                    self.assertEqual([t.text for t in parts], list(map(str, row)))
                    for part, x in zip(parts, xs):
                        self.assertAlmostEqual(float(part.get("x")), x)
                        lo, top, hi, bottom = geometry.text_bounds(part)
                        for rect in geometry.elements(root, "rect"):
                            rx, ry, w, h = geometry.numbers(rect, "x y width height")
                            self.assertTrue(hi <= rx or lo >= rx + w or bottom <= ry or top >= ry + h)
                if pos == "bottom":
                    self.assertGreater(float(keys[0].get("y")), float(_nodes(root, ["区域"])[0].get("y")))

    def test_stacked_values_totals_and_three_whole_lanes(self):
        cats = ["活跃用户", "核心生产基地", "经销商网络", "品牌", "客户覆盖", "联合经营"]
        values = [[31, 58, 33, 24, 106, 46], [95, 84, 11, 94, 84, 89]]
        root = self.render("stacked-column-bar", _series(cats, *values), 310, legend_position="top",
                           x_label="区域", show_values=True)
        self.centres(root, cats, 310)
        self.assertEqual(len({t.get("y") for t in _nodes(root, cats)}), 3)
        parts = [t.text for t in geometry.elements(root, "text") if t.get("text-anchor") == "middle" and t.text.isdigit()]
        self.assertEqual(parts, list(map(str, values[0] + values[1])))
        data = _series(["渠道一", "渠道二"], [3.1, 12.7], [8.7, 11.6])
        root = self.render("stacked-column-bar", data, 760, show_values=True, show_totals=True, label_content="both")
        readings = [t.text for t in geometry.elements(root, "text") if t.get("text-anchor") == "middle"]
        self.assertCountEqual(readings, ["渠道一", "渠道二", "3.1 (26%)", "12.7 (52%)", "8.7 (74%)",
                                         "11.6 (48%)", "11.8", "24.3"])

    def test_no_implicit_readings_or_hidden_fields_when_capacity_runs_out(self):
        cats = ["客户覆盖", "区域分公司", "招聘成本", "活跃用户", "自主车企", "新渠道"]
        data = _series(cats, [50, 71, 19, 86, 11, 21], [51, 30, 24, 85, 88, 22])
        for options in ({}, {"show_values": False}):
            root = self.render("paired-column", data, 310, legend_position="none", **options)
            self.assertEqual([t.text for t in geometry.elements(root, "text") if t.get("text-anchor") == "middle"], cats)
        with self.assertRaisesRegex(geometry.TemplateInputError, "capacity"):
            self.render("paired-column", data, 310, legend_position="none", show_values=True)
        with self.assertRaisesRegex(geometry.TemplateInputError, "capacity|insufficient"):
            self.render("column", _series(["超过容器的完整词组" * 3, "第二项"], [10, 20]), 280)
        with self.assertRaisesRegex(geometry.TemplateInputError, "positive"):
            self.render("stacked-column-bar", _series(["甲", "乙"], [12, 0], [1, 0]), show_values=True,
                        label_content="percent")


if __name__ == "__main__":
    unittest.main()
