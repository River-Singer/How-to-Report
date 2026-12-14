"""Arithmetic contracts at the public chart API and the reference-line boundary."""
from __future__ import annotations

from decimal import Context, Decimal, ROUND_DOWN, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import random
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(ROOT / "how-to-report/scripts"), str(ROOT / "shared/scripts")]

from presentation_chart_assets import compute_chart_formulas
from presentation_chart_thinkcell import (
    compute_ols, format_number, predict_ols, validate_and_compute_reference_lines,
)
from report_ppt import TemplateInputError


def _data(values, *others):
    return {"categories": list("ABCDEFGH"[:len(values)]), "unit": "元",
            "series": [{"name": f"S{i}", "values": v} for i, v in enumerate((values, *others))]}


def _calculate(data, op, *, chart="line", **options):
    result, = compute_chart_formulas("chart." + chart, {**data, "formulas": [{"op": op, "label": "核对", **options}]})
    json.dumps(result, allow_nan=False)
    return result


def _line(data, kind="average", *, chart="line", family="category", **options):
    result, = validate_and_compute_reference_lines(chart, family, {**data, "reference_lines": [{"kind": kind, **options}]})
    json.dumps(result, allow_nan=False)
    return result


class ChartNumberTests(unittest.TestCase):
    def test_cancellation_is_exact_before_category_and_cross_series_rounding(self):
        rng = random.Random(5142)
        with localcontext(Context(prec=4, rounding=ROUND_DOWN)):
            for _ in range(16):
                mag = 10**rng.randrange(18, 260)
                values = [mag + 7, -mag, .125]
                rng.shuffle(values)
                data = _data(values)
                summed = _calculate(data, "sum", decimals=2)
                self.assertEqual((summed["value"], summed["formatted"]), (7.125, "7.12 元"))
                self.assertEqual(_line(data)["value"], 2.375)
                self.assertEqual(_line(data)["label"], "均值 2.4 元")
                stacked = _data([mag, mag], [.02, .06], [-mag, -mag])
                self.assertEqual(_calculate(stacked, "sum", series="total", decimals=2)["formatted"], "0.08 元")
                self.assertEqual(_line(stacked, "median", series="total")["value"], .04)
        self.assertEqual(_calculate(_data([2**53, 1]), "sum")["value"], 2**53 + 1)

    def test_half_even_and_small_amounts_preserve_the_unit_and_sign(self):
        self.assertEqual(format_number(2.675, "currency", 2, "$"), "$2.68")
        self.assertEqual(format_number(Decimal("-30.395"), "currency", 2, "千美元"), "-30.40 千美元")
        self.assertEqual(format_number(.01, "comma", unit="元"), "0.01 元")
        self.assertEqual(format_number(-0., "pp"), "0.0 pp")
        self.assertEqual(format_number(.22, "percent"), "0.2%")
        for value in (.00001, -.00001):
            label = format_number(value, "signed", decimals=2, unit="元")
            self.assertTrue(label.endswith(" 元"))
            self.assertEqual(Decimal(label.split()[0]), Decimal(str(value)))
        for bad in (True, "4", None, math.nan, math.inf, -math.inf, 10**500, Decimal("sNaN")):
            with self.subTest(bad=bad), self.assertRaises(TemplateInputError):
                format_number(bad)

    def test_large_intermediates_only_fail_when_the_result_cannot_be_represented(self):
        data = _data([1e308, 1e308])
        for op in ("mean", "median"):
            self.assertEqual(float(_calculate(data, op)["value"]), 1e308)
        self.assertEqual(_calculate(data, "share", category="A")["value"], 50)
        with self.assertRaises(TemplateInputError):
            _calculate(data, "sum")
        for values in ([1e308, 1e-308], [1e-308, 1e308]):
            with self.assertRaises(TemplateInputError):
                _calculate(_data(values), "ratio", **{"from": "A", "to": "B"})

    def test_change_cagr_and_ratio_use_exact_endpoints_and_the_declared_period(self):
        ab = {"from": "A", "to": "B"}
        start = 10**120
        near = _data([start, start + 3])
        self.assertEqual(_calculate(near, "diff", **ab)["value"], 3)
        self.assertTrue(math.isclose(_calculate(near, "cagr", periods=3, **ab)["value"], 1e-118, rel_tol=1e-14))
        self.assertEqual(_calculate(_data([1e307, 1e308]), "change_pct", **ab)["value"], 900)
        self.assertEqual(_calculate(_data([1e-250, 1e250]), "cagr", periods=5, **ab)["value"], 10**102 - 100)
        self.assertEqual(_calculate(_data([5e-324, 1e-323]), "ratio", **ab)["value"], 2)
        self.assertEqual(_calculate(_data([-2, 6]), "ratio", **ab)["value"], -3)
        for periods in (0, -2, 3.5, True, 10**500):
            with self.assertRaises(TemplateInputError):
                _calculate(near, "cagr", periods=periods, **ab)
        for values in ([0, 5], [4, 0], [-1, 2]):
            with self.assertRaises(TemplateInputError):
                _calculate(_data(values), "cagr", periods=1, **ab)

    def test_share_and_total_loss_distinguish_true_endpoints(self):
        self.assertEqual(_calculate(_data([99999, 1]), "share", category="A")["formatted"], ">99.9%")
        self.assertEqual(_calculate(_data([1, 0]), "share", category="A")["formatted"], "100.0%")
        for values in ([0, 0], [-1, 4]):
            with self.assertRaises(TemplateInputError):
                _calculate(_data(values), "share", category="B")
        for endpoint, label in [(0, "-100.0%"), (1, ">-100.0%"), (-1, "<-100.0%")]:
            result = _calculate(_data([100000, endpoint]), "change_pct", **{"from": "A", "to": "B"})
            self.assertEqual(result["formatted"], label)

    def test_dual_axes_keep_units_and_never_implicitly_add_unlike_quantities(self):
        data = {**_data([4, 8], [20, 30]), "series_units": ["件", "%"]}
        for options in ({}, {"series": "total"}):
            with self.assertRaisesRegex(TemplateInputError, "series_units"):
                _calculate(data, "sum", chart="column-line", **options)
        self.assertEqual(_calculate(data, "sum", series=0, chart="column-line")["formatted"], "12 件")
        self.assertEqual(_calculate(data, "mean", series=1, chart="column-line")["formatted"], "25.0 %")
        self.assertEqual(_line(data, series=1, chart="column-line")["label"], "均值 25.0 %")
        self.assertEqual(_line(data, "target", chart="column-line", value=3, series=0)["label"], "目标 3 件")
        data["series_units"] = ["件", "件"]
        self.assertEqual(_calculate(data, "sum", chart="column-line")["formatted"], "62 件")

    def test_missing_ranges_and_unaligned_samples_never_become_zero_or_another_series(self):
        for chart, field in (("dot-plot", "value"), ("candlestick", "close")):
            data = {"categories": ["A"], "ranges": [{"high": 12, "low": 0}]}
            with self.assertRaisesRegex(TemplateInputError, field):
                _calculate(data, "mean", chart=chart)
            data["ranges"][0][field] = 0
            self.assertEqual(_calculate(data, "mean", chart=chart)["value"], 0)
        for chart, row in (("histogram", {"values": [3, 4]}), ("scatterplot", {"points": [[2, 3], [5, 4]]})):
            self.assertEqual(_calculate({"series": [row]}, "sum", series="total", chart=chart)["value"], 7)
            with self.assertRaises(TemplateInputError):
                _calculate({"series": [row, row]}, "sum", series="total", chart=chart)

    def test_malformed_selectors_fields_and_values_are_local_input_errors(self):
        for ref in (-1, 1, False, None, "0", [], {}):
            with self.subTest(ref=ref):
                with self.assertRaisesRegex(TemplateInputError, r"formulas\[0\].series"):
                    _calculate(_data([3, 4]), "mean", series=ref)
                for kind in ("average", "linear_trend", "target"):
                    with self.assertRaisesRegex(TemplateInputError, r"reference_lines\[0\].series"):
                        _line(_data([3, 4]), kind, series=ref, **({"value": 2} if kind == "target" else {}))
        for options in ({"label": None}, {"format": []}, {"decimals": True}, {"seres": 0}, {"periods": 2}):
            with self.assertRaises(TemplateInputError):
                _calculate(_data([3, 4]), "sum", **options)
        for options in ({"kind": []}, {"tone": []}, {"show_equation": True}, {"value": 2}):
            with self.assertRaises(TemplateInputError):
                _line(_data([3, 4]), **options)
        for invalid in (True, "2", math.nan, math.inf, 10**500, None, []):
            with self.assertRaises(TemplateInputError):
                _calculate(_data([1, invalid]), "sum")
            with self.assertRaises(TemplateInputError):
                _line(_data([1, invalid]))


class ChartRegressionTests(unittest.TestCase):
    def test_rescaling_and_translating_both_dimensions_preserves_r_squared(self):
        for xscale, yscale in ((1e-165, 1), (1, 1e-110), (1e160, 1e165), (3, -5)):
            xs = [i * xscale for i in range(3)]
            ys = [i * yscale for i in (1, 3, 2)]
            fit = compute_ols(xs, ys)
            self.assertTrue(math.isclose(fit["slope"], .5 * yscale / xscale, rel_tol=1e-13))
            self.assertAlmostEqual(fit["r2"], .25)
        origin = 10**120
        points = [[origin + j, y] for j, y in enumerate([1, 3, 2])]
        result = _line({"series": [{"points": points}]}, "linear_trend", chart="scatterplot", family="xy")
        fit = json.loads(json.dumps(result["ols"]))
        self.assertEqual([predict_ols(fit, x) for x, _ in points], [1.5, 2, 2.5])
        self.assertEqual(predict_ols(fit, origin + Fraction(1, 2), exact=True), Fraction(7, 4))

    def test_constant_y_is_horizontal_with_undefined_r_squared(self):
        data = _data([3, 3, 3])
        fit = _line(data, "linear_trend")
        self.assertEqual(fit["ols"]["slope"], 0)
        self.assertIsNone(fit["ols"]["r2"])
        self.assertIn("R²未定义", fit["label"])
        with self.assertRaisesRegex(TemplateInputError, "undefined"):
            _calculate(data, "r_squared")
        for xs, ys in (([1, 1], [2, 3]), ([0, 1], [1]), ([0, math.inf], [1, 3]), ([0, 1], [True, 3])):
            with self.assertRaises(TemplateInputError):
                compute_ols(xs, ys)

    def test_ordered_trends_follow_the_same_stable_permutation_as_the_marks(self):
        data = _data([3, 6, 6, 1], [20, 40, 30, 10])
        for chart in ("ordered-column", "ordered-bar"):
            trend = _line(data, "linear_trend", chart=chart, series=1)
            self.assertEqual(trend["ols"]["slope"], -10)
            self.assertEqual(_calculate(data, "r_squared", series=1, chart=chart)["value"], 1)
        self.assertNotEqual(_calculate(data, "r_squared", series=1)["value"], 1)

