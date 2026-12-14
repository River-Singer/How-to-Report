"""Auto-layout reports should route visible defects to the right repair step."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver
from presentation_ui_diagrams import diagram_colors, interval_timeline_svg


class AutoLayoutFailureRoutingTests(unittest.TestCase):
    def test_colliding_labels_are_not_invalid_input(self):
        events = [{"label": s, "offset": n} for s, n in zip(
            ("首批到货", "抽样检验", "入库交接", "年度复核"), (0, 1, 2, 300))]
        with self.assertRaisesRegex(ValueError, "label collides with neighbours") as caught:
            interval_timeline_svg({"events": events, "canvas_width": 800}, diagram_colors())
        for reason in (str(caught.exception), "parts: part labels collide; merge small parts or shorten labels"):
            with self.subTest(reason=reason):
                trial = {}
                solver._failure(trial, reason, "expand")
                self.assertEqual(trial, dict(valid=False, stage="expand", reason=reason, code="label_fit",
                                             layer="readability", action="give_labels_space_without_reducing_font"))

    def test_layout_overflow_keeps_diagnostics_and_recommends_reflow(self):
        for code, message in (("layout_overflow", "required extent exceeds allocation"),
                              ("layout_measurement", "an unbreakable text unit exceeds its frame"),
                              ("layout_measurement", "preserved whitespace exceeds its frame")):
            with self.subTest(message=message):
                diagnostic = dict(code=code, reason=message, stage="layout", node_id="quantity", axis="x",
                                  required=128, available=100, overflow_px=28)
                page = dict(valid=False, error="layout.element: " + message, diagnostic=diagnostic)
                original = deepcopy(page)
                trial = {}
                solver._assess(trial, page)
                self.assertEqual(original, page)
                self.assertEqual(trial, dict(valid=False, code="insufficient_space", layer="capacity",
                                             action="reflow_or_split_at_semantic_boundary", stage="layout",
                                             diagnostic=original["diagnostic"], reason=original["error"]))

    def test_unrelated_failures_and_cache_eligibility_unchanged(self):
        for text, stage, code in (
            ("generated visual ID collides with 'left'", "expand", "invalid_contract"),
            ("event offset must be a number of days", "expand", "invalid_contract"),
            ("unknown fact reference 'label collides with neighbours'", "input", "source_or_fact"),
            ("renderer closed", "layout", "unmeasured"),
            ("container cannot contain its children", "layout", "slot_capacity"),
        ):
            with self.subTest(text=text):
                row = {}
                solver._failure(row, text, stage,
                                diagnostic_code="layout_overflow" if code == "slot_capacity" else None)
                self.assertEqual(row["code"], code)
                self.assertFalse(row["valid"])

    def test_materialized_input_preserves_error_and_explains_next_step(self):
        doc = {"pages": [{"blocks": [{"block": "split"}]}, {"blocks": [{"block": "stack"}]}]}
        original = deepcopy(doc)
        with self.assertRaisesRegex(solver.AutoLayoutError, "expected at least one page.blocks auto_layout") as err:
            solver.solve_auto_layout(doc)
        report = err.exception.report
        self.assertEqual(doc, original)
        self.assertIn("original semantic intent", report["reason"])
        self.assertIn("draft --auto-layout", report["reason"])
        self.assertEqual((report["stage"], report["code"], report["measured"]), ("input", "invalid_contract", 0))


if __name__ == "__main__":
    unittest.main()
