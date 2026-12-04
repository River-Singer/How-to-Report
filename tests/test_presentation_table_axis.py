"""Real calendar and measured-label constraints for the computed table axis."""
import copy
from datetime import date
import math
from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_table_axis import measure_calendar_axis, MAX_SEGMENTS
from presentation_typography import resolve_text_style
from presentation_svg import runtime_helpers
from report_ppt import load_template, TemplateInputError


class CalendarAxisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.style = resolve_text_style(load_template()[2], "body", {"font_size": 16, "font_family": "Arial", "weight": 400})
        cls.helpers = runtime_helpers()

    def axis(self, start, end, width=1000, unit="auto", **style):
        return measure_calendar_axis(start, end, width, {**self.style, **style}, self.helpers, granularity=unit)

    def assert_geometry(self, axis):
        self.assertGreater(axis["height"], 0)
        self.assertEqual(len(axis["ticks"]), len(axis["segments"]) + 1)
        self.assertEqual(axis["ticks"][0]["x"], 0)
        self.assertEqual(axis["ticks"][-1]["x"], axis["width"])
        self.assertEqual(axis["segments"][0]["ordinal_start"], axis["ordinal_start"])
        self.assertEqual(axis["segments"][-1]["ordinal_end_exclusive"], axis["ordinal_end_exclusive"])
        previous = None
        for segment in axis["segments"]:
            x, y, w, h = segment["label_frame"]
            self.assertGreaterEqual(x, 0)
            self.assertLessEqual(x+w, axis["width"]+.01)
            self.assertEqual(segment["measurement"]["lines"], [segment["label"]])
            self.assertGreater(h, 0)
            if previous is not None:
                self.assertGreaterEqual(x + .01, previous + axis["minimum_label_gap"])
            previous = x+w
            expected = (segment["ordinal_end_exclusive"]-segment["ordinal_start"]) / (axis["ordinal_end_exclusive"]-axis["ordinal_start"]) * axis["width"]
            self.assertAlmostEqual(segment["x2"]-segment["x1"], expected)

    def test_finest_readable_unit_changes_with_span_and_canvas(self):
        cases = [("2026-01-01", "2026-01-07", 1000, "day"),
                 ("2026-01-01", "2026-01-31", 1000, "week"),
                 ("2026-01-01", "2026-12-31", 1000, "month"),
                 ("2024-01-01", "2026-12-31", 1000, "quarter")]
        for start, end, width, unit in cases:
            with self.subTest(unit=unit):
                result = self.axis(start, end, width)
                self.assertEqual(result["granularity"], unit)
                self.assert_geometry(result)
        wide = self.axis("2026-01-01", "2026-01-07", 1000)
        narrow = self.axis("2026-01-01", "2026-01-07", 160)
        self.assertEqual(wide["granularity"], "day")
        self.assertNotEqual(narrow["granularity"], "day")
        self.assert_geometry(narrow)

    def test_real_calendar_month_lengths_and_leap_day(self):
        leap = self.axis("2024-01-01", "2024-03-31", unit="month")
        days = [s["ordinal_end_exclusive"]-s["ordinal_start"] for s in leap["segments"]]
        self.assertEqual(days, [31, 29, 31])
        self.assertAlmostEqual(leap["segments"][1]["x2"]-leap["segments"][1]["x1"], 1000*29/91)
        ordinary = self.axis("2025-01-01", "2025-03-31", unit="month")
        self.assertEqual(ordinary["segments"][1]["ordinal_end_exclusive"]-ordinary["segments"][1]["ordinal_start"], 28)
        self.assert_geometry(leap)

    def test_iso_week_year_and_partial_periods_keep_exact_domain(self):
        week = self.axis("2026-12-29", "2027-01-10", 500, "week")
        self.assertEqual([s["label"] for s in week["segments"]], ["2026-W53", "2027-W01"])
        self.assertEqual(week["segments"][0]["period_start"], "2026-12-28")
        self.assertEqual(week["segments"][0]["visible_start"], "2026-12-29")
        self.assertTrue(week["segments"][0]["partial"])
        self.assertFalse(week["segments"][1]["partial"])
        quarter = self.axis("2025-11-15", "2026-02-15", 500, "quarter")
        self.assertEqual([s["label"] for s in quarter["segments"]], ["2025 Q4", "2026 Q1"])
        self.assertTrue(all(s["partial"] for s in quarter["segments"]))
        self.assert_geometry(week); self.assert_geometry(quarter)

    def test_partial_edge_label_ink_is_clamped_without_moving_ticks(self):
        result = self.axis("2026-01-01", "2026-04-01", 800, "quarter")
        last = result["segments"][-1]
        self.assertEqual(last["visible_start"], "2026-04-01")
        self.assertEqual(last["visible_end"], "2026-04-01")
        self.assertAlmostEqual(last["x2"]-last["x1"], 800/91)
        self.assertAlmostEqual(last["label_frame"][0]+last["label_frame"][2], 800)
        self.assert_geometry(result)

    def test_font_size_family_and_spacing_are_real_measurement_inputs(self):
        base = self.axis("2026-01-01", "2026-01-07", 700, "day")
        mono = self.axis("2026-01-01", "2026-01-07", 1000, "day", font_family="Consolas")
        self.assertNotEqual(base["segments"][0]["label_frame"][2], mono["segments"][0]["label_frame"][2])
        larger = self.axis("2026-01-01", "2026-01-07", 700, font_size=24)
        self.assertNotEqual(larger["granularity"], "day")
        self.assertGreater(larger["height"], base["height"])
        self.assertEqual(larger["style"]["font_size"], 24)
        self.assert_geometry(larger)

    def test_explicit_unit_capacity_refuses_instead_of_coarsening_or_skipping(self):
        with self.assertRaisesRegex(TemplateInputError, "day.*widen"):
            self.axis("2026-01-01", "2026-01-31", 300, "day")
        with self.assertRaisesRegex(TemplateInputError, "quarter"):
            self.axis("2000-01-01", "2500-12-31", 1000, "quarter")
        with self.assertRaisesRegex(TemplateInputError, "no readable auto"):
            self.axis("2026-01-01", "2026-01-01", 10)

    def test_single_day_extreme_date_and_budget_are_finite(self):
        for start in ["0001-01-01", "2024-02-29", "9999-12-31"]:
            result = self.axis(start, start, 300)
            self.assertEqual(result["granularity"], "day")
            self.assertEqual(result["ordinal_end_exclusive"]-result["ordinal_start"], 1)
            self.assertEqual(result["segments"][0]["label"], start)
            self.assert_geometry(result)
        result = self.axis("2024-01-01", "2026-12-31", 1000)
        self.assertEqual(result["attempts"][0]["reason"], "period_budget")
        self.assertLessEqual(len(result["segments"]), MAX_SEGMENTS)

    def test_invalid_inputs_and_input_immutability(self):
        before = copy.deepcopy(self.style)
        result = self.axis("2026-01-01", "2026-01-07")
        self.assertEqual(self.style, before)
        result["style"]["font_size"] = 1
        self.assertEqual(self.style, before)
        for start, end, width, unit in [("2026-02-30", "2026-03-01", 1000, "auto"),
                                       ("2026-01-02", "2026-01-01", 1000, "auto"),
                                       ("2026-W01-1", "2026-01-01", 1000, "auto"),
                                       ("2026-01-01", "2026-01-01", math.inf, "auto"),
                                       ("2026-01-01", "2026-01-01", True, "auto"),
                                       ("2026-01-01", "2026-01-01", 1000, [])]:
            with self.subTest(start=start, width=width, unit=unit), self.assertRaises(TemplateInputError):
                self.axis(start, end, width, unit)
        for key, value in [("font_size", True), ("font_family", ""), ("weight", 900), ("line_height", math.nan)]:
            with self.subTest(key=key), self.assertRaises(TemplateInputError):
                self.axis("2026-01-01", "2026-01-01", **{key:value})


if __name__ == "__main__":
    unittest.main()
