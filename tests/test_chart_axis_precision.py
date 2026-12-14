"""Axis labels must resolve the plotted values, even on compact or offset domains."""
from __future__ import annotations

from decimal import Decimal
from itertools import combinations
import math
import random
import unittest

import test_presentation_chart_assets as base

charts = base.charts
SVG = base.SVG


class AxisPrecisionTests(unittest.TestCase):
    def assert_axis(self, lo, hi, integer=False):
        ticks = charts.compute_nice_axis_ticks(lo, hi, integer=integer)
        self.assertTrue(2 <= len(ticks) <= 8, ticks)
        self.assertTrue(lo <= ticks[0] and ticks[-1] <= hi, ticks)
        self.assertTrue(all(a < b for a, b in zip(ticks, ticks[1:])), ticks)
        if integer:
            self.assertTrue(all(v.is_integer() for v in ticks))
        for style in (".3g", "g"):
            labels = [charts._format_axis_tick(v, style) for v in ticks]
            self.assertEqual(len(set(labels)), len(labels), labels)
            self.assertEqual(list(map(float, labels)), ticks)
        return ticks

    def test_decimal_grid_round_trips_from_subnormal_to_large_offsets(self):
        checks = [(100.1, 100.2), (1000.001, 1000.002), (0, 1e-10),
                  (0, math.ulp(0.0)), (1.0, math.nextafter(1.0, 2.0)),
                  (-1e308, 1e308), (1e-300, 1.1e-300)]
        for lo, hi in checks:
            with self.subTest(lo=lo, hi=hi):
                self.assert_axis(lo, hi)
        self.assertEqual(self.assert_axis(100.1, 100.2), [100.1, 100.125, 100.15, 100.175, 100.2])
        self.assertEqual(self.assert_axis(0, 1e-10), [0, 2.5e-11, 5e-11, 7.5e-11, 1e-10])
        self.assertEqual(self.assert_axis(0, 30, True), [0, 10, 20, 30])
        self.assertEqual(charts._format_axis_tick(-0.), "0")
        self.assertEqual(charts._format_axis_tick(2026.), "2026")
        self.assertFalse(charts._values_are_integers([1, 1e-11]))
        self.assertFalse(charts._data_values_are_integers({"values": [1, 2.0000000001]}))

    def test_seeded_domains_preserve_strict_order_and_exact_labels(self):
        rng = random.Random(73419)
        for _ in range(300):
            center, span = rng.randint(-10000, 10000), rng.randint(1, 300)
            self.assert_axis(center, center + span, integer=True)
            center *= 10 ** rng.randrange(10)
            scale = Decimal(1).scaleb(rng.randint(-42, 8))
            self.assert_axis(float(scale * center), float(scale * (center + span)))

    def test_bin_centers_preserve_precision_and_years(self):
        self.assertEqual(charts._bounded_scale(6, 42, integer=True), [6, 15, 24, 33, 42])
        self.assertEqual(charts._bounded_scale(12, 84, integer=True), [12, 30, 48, 66, 84])
        self.assertEqual(charts._bin_labels(2020, 2028, 4), ["2021", "2023", "2025", "2027"])
        for lo, hi in [(100.1, 100.2), (0, 1e-10), (-1.01, -.99)]:
            labels = charts._bin_labels(lo, hi, 17)
            step = (hi - lo) / 17
            self.assertEqual(len(set(labels)), 17)
            for i, label in enumerate(labels):
                self.assertAlmostEqual(float(label), lo + step * (i + .5), delta=step * .01)


class AxisRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.ChartAssetsTests()

    def render(self, key, data, options=None):
        xml, _, _ = self.renderer.render(key, data, options)
        return next(n for n in xml.iter(SVG + "g") if n.get("id") == "chart")

    def test_sampling_axes_and_fan_have_distinct_text_rows(self):
        values = [100.1, 100.125, 100.15, 100.175, 100.2]
        for key in ("histogram", "cumulative-curve", "frequency-polygons", "fan-chart", "scatterplot"):
            with self.subTest(key=key):
                opts = {"bins": 4} if key in {"histogram", "frequency-polygons"} else {}
                data = {"series": [{"name": "Sample", "values": values}]}
                if key == "fan-chart":
                    data = charts._example(key)["data"]
                    data["categories"] = ["first", "middle", "last"]
                elif key == "scatterplot":
                    data = {"series": [{"name": "Sample", "points": [[v, v] for v in values]}]}
                plot = self.render(key, data, opts)
                rows = list(plot.iter(SVG + "text"))
                xs = [n for n in rows if n.get("text-anchor") == "middle"]
                ys = [n for n in rows if n.get("text-anchor") == "end"]
                self.assertGreater(min(float(n.get("y")) - float(n.get("font-size")) for n in xs),
                                   max(float(n.get("y")) + .3 * float(n.get("font-size")) for n in ys))
                if key in {"histogram", "cumulative-curve", "scatterplot"}:
                    self.assertEqual([float(n.text) for n in xs], values)
                if key == "histogram":
                    heights = [float(n.get("height")) for n in plot.iter(SVG + "rect")]
                    self.assertEqual([round(h / heights[0], 4) for h in heights], [1, 1, 1, 2])

    def test_projection_checks_span_and_preserves_normalized_density(self):
        for key in ("histogram", "cumulative-curve", "scatterplot"):
            vals = [-1e308, 0.0, 1e308]
            row = {"points": [[v, v] for v in vals]} if key == "scatterplot" else {"values": vals}
            with self.subTest(key=key), self.assertRaisesRegex(base.TemplateInputError, "numeric range"):
                self.render(key, {"series": [dict(name="A", **row)]})
        constant = self.render("histogram", {"series": [dict(name="A", values=[1.79e308] * 4)]})
        self.assertTrue(list(constant.iter(SVG + "rect")))

        def shape(unit):
            data = {"series": [dict(name="A", values=[0, unit, unit * 2, unit * 3])]}
            return next(self.render("violin-plot", data).iter(SVG + "path")).get("d")
        tiny = shape(math.ulp(0.0))
        self.assertNotIn("nan", tiny)
        self.assertNotIn("inf", tiny)
        # Axis labels can have different widths. Compare Y samples, not X.
        self.assertEqual(tiny.split()[2::3], shape(1).split()[2::3])

    def test_timeline_years_and_small_geographic_legend(self):
        for key in ("priestley-timeline", "vertical-timeline", "circle-timeline"):
            data = charts._example(key)["data"]
            for i, row in enumerate(data["rows"]):
                row.update(start=2020 + i * 2, end=2024 + i * 2)
            labels = [n.text for n in self.render(key, data).iter(SVG + "text") if not n.text.isalpha()]
            self.assertEqual(labels, ["2020", "2022", "2024", "2026", "2028"])
        data = charts._example("choropleth")["data"]
        for row, value in zip(data["regions"], [1000.001, 1000.0012, 1000.0015, 1000.002]):
            row["value"] = value
        labels = [float(n.text) for n in self.render("choropleth", data).iter(SVG + "text")
                  if n.get("text-anchor") == "start"]
        self.assertEqual(labels, sorted(set(labels)))
        self.assertEqual((labels[0], labels[-1]), (1000.001, 1000.002))

    def test_beeswarm_handles_shared_positions_and_reports_exhaustion(self):
        data = {"series": [{"name": str(i), "values": [2] * 7 + [2.001, 4]} for i in range(4)]}
        plot = self.render("beeswarm", data)
        dots = [tuple(float(n.get(k)) for k in ("cx", "cy", "r")) for n in plot.iter(SVG + "circle")]
        self.assertEqual(len(dots), 36)
        for (x, y, r), (u, v, s) in combinations(dots, 2):
            self.assertGreaterEqual(math.hypot(x - u, y - v), r + s)
        x_axis, y_axis = list(plot.iter(SVG + "line"))[:2]
        for x, y, r in dots:
            self.assertLessEqual(float(x_axis.get("x1")), x - r + 1e-6)
            self.assertGreaterEqual(float(x_axis.get("x2")), x + r - 1e-6)
            self.assertLessEqual(float(y_axis.get("y1")), y - r + 1e-6)
            self.assertGreaterEqual(float(y_axis.get("y2")), y + r - 1e-6)
        with self.assertRaisesRegex(base.TemplateInputError, "beeswarm requires"):
            self.render("beeswarm", {"series": [{"name": "A", "values": [5] * 80}]})


if __name__ == "__main__":
    unittest.main()

