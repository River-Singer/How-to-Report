"""A rejected stack may explain its height deficit, never trade away content."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver


def _doc(*, footer=False, reverse=False, floor=.81):
    items = [
        dict(id="help", block="callout_banner", focus_role="context", label="进展", text="试制验收阶段\n投产依赖原料"),
        dict(id="main", block="callout_banner", focus_role="focal", label="计划", text="仍需补齐证据"),
    ]
    pair = dict(id="group", block="auto_layout", relation="mechanism_rules",
                items=items[::-1] if reverse else items, quality_gates={"min_focal_share": floor})
    blocks = [dict(id="head", block="slide_header", title="排程", takeaway="元件交付受样品影响"), pair]
    if footer:
        blocks.append(dict(id="foot", block="source_footer", text="来源：样品记录"))
    return dict(schema_version="0.1", project_id="qa", revision=1, facts={}, sources=[],
                brief=dict(audience="技术验证", palette_id="classic"),
                pages=[dict(id="pg", kind="layout", intent="analysis", blocks=blocks)])


def _assess(slots, share, *, floor=.5, copy=40, **obs):
    group = _doc(floor=floor)["pages"][0]["blocks"][1]
    m = dict(slots=slots, missing_fields=[], ellipsis=[], conflicts=[], font_min_pt=12, body_min_pt=12,
             unused_inner=[0, 0], focal_share=share)
    trial = {"candidate": {"block": "stack"}}
    page = dict(valid=True, warnings=[], measurement=m, rendered_svg_chars=copy, audience_observations=obs)
    solver._assess(trial, page, group=group)
    return trial


class StackHeightTests(unittest.TestCase):
    def reject(self, doc):
        frozen = deepcopy(doc)
        with self.assertRaises(solver.AutoLayoutError) as caught:
            solver.solve_auto_layout(doc)
        self.assertEqual(doc, frozen)
        result = caught.exception.report["pages"][0]
        self.assertIsNone(result["choice"])
        self.assertEqual(len(result["trials"]), 5)
        stack, = [t for t in result["trials"] if t["candidate"]["block"] == "stack"]
        self.assertEqual(stack["code"], "focal_hierarchy_breach")
        return result["diagnosis"]["first_step"], stack["metrics"]

    def test_occupied_height_includes_gap_and_safe_padding(self):
        doc = _doc(floor=.5)
        doc["pages"][0]["blocks"][1]["items"] = [
            dict(deepcopy(solver.UI_BLOCKS["state_transition"]["example"]), focus_role="context"),
            dict(id="series", block="ft_chart", asset="chart.histogram", focus_role="focal",
                 data=dict(series=[dict(name="A", values=[2, 3, 3, 5, 6, 8, 8, 9, 10, 12]),
                                   dict(name="B", values=[4, 4, 6, 7, 8, 9, 10, 14])])),
        ]
        # Keep the original five-trial diagnostic as a control. The new
        # measured retry applies only after those trials have all failed.
        with patch("presentation_stack_reflow.stack_refinements", return_value=()):
            step, m = self.reject(doc)
        gap = m["stack_height"]
        self.assertEqual(step["stack_height"], gap)
        self.assertEqual((gap["status"], gap["advisory_only"]), ("measured", True))
        self.assertEqual((gap["focal_id"], gap["focal_share"]), ("series", m["focal_share"]))
        self.assertEqual((gap["min_focal_share"], gap["tolerance"]), (.5, .000001))
        self.assertEqual(gap["bottom"]["slack_px"], 0)
        self.assertEqual(gap["bottom"]["basis"], "safe_bottom")
        heights = [slot[3] for slot in m["slots"].values()]
        self.assertAlmostEqual(m["available_height_px"] - sum(heights), 28 + 12, places=5)
        self.assertAlmostEqual(gap["increase_focal_alone_px"], heights[0] - heights[1], places=5)
        self.assertAlmostEqual(gap["transfer_at_constant_total_px"], (heights[0] - heights[1])/2, places=5)
        author, report = solver.solve_auto_layout(doc)
        plan = report["pages"][0]
        self.assertEqual(len(plan["trials"]), 6)
        self.assertEqual(plan["trials"][4]["metrics"], m)
        self.assertEqual(plan["trials"][4]["code"], "focal_hierarchy_breach")
        self.assertEqual(plan["trials"][5]["height_refinement"]["from_indices"], [4])
        self.assertGreaterEqual(plan["metrics"]["focal_share"], gap["min_focal_share"])
        self.assertEqual(plan["metrics"]["rendered_svg_chars"], m["rendered_svg_chars"])
        self.assertEqual(author["pages"][0]["blocks"][1]["items"], doc["pages"][0]["blocks"][1]["items"])
        again, warm = solver.solve_auto_layout(doc, prior=report)
        self.assertEqual(again, author)
        self.assertEqual(warm["pages"][0]["metrics"], plan["metrics"])

    def test_footer_reserve_role_order_and_selected_split(self):
        for reverse in (True, False):
            with self.subTest(reverse=reverse):
                step, m = self.reject(_doc(footer=True, reverse=reverse))
                self.assertNotIn("stack_height", step)  # The closest trial is a split.
                gap = m["stack_height"]
                self.assertEqual((gap["focal_id"], gap["context_id"]), ("main", "help"))
                edge = gap["bottom"]
                self.assertEqual((edge["basis"], edge["footer_id"]), ("pinned_footer", "foot"))
                self.assertEqual((edge["footer_gap_px"], edge["slot_gap_px"]), (12, 12))
                nominal = m["available_height_px"] - sum(box[3] for box in m["slots"].values())
                self.assertAlmostEqual(edge["slack_px"], nominal - 12 - 12, places=5)
                self.assertGreater(edge["slack_px"], 0)
                self.assertGreater(gap["increase_focal_alone_px"], edge["slack_px"])
        doc = _doc(footer=True)
        doc["pages"][0]["blocks"].insert(2, dict(id="extra", block="callout_banner", label="范围", text="二类材料"))
        _, m = self.reject(doc)
        self.assertEqual(m["stack_height"]["status"], "partial")
        self.assertIsNone(m["stack_height"]["bottom"]["slack_px"])

    def test_unequal_widths_do_not_hide_other_blockers_or_invent_spare_room(self):
        slots = {"main": [0, 92, 200, 20], "help": [0, 0, 100, 80]}
        t = _assess(slots, .333333, copy=201, occlusions=[{"target": "title", "masks": ["card"]}])
        self.assertEqual(t["code"], "text_frame_occluded")
        self.assertEqual([row["code"] for row in t["additional_blockers"]], ["copy_budget", "focal_hierarchy_breach"])
        gap = t["metrics"]["stack_height"]
        self.assertEqual(gap["status"], "partial")
        self.assertEqual(gap["bottom"], {"status": "not_assessable", "slack_px": None})
        self.assertEqual(gap["target_focal_area_px2"], 8000)
        self.assertEqual(gap["increase_focal_alone_px"], 20)
        self.assertEqual(gap["transfer_at_constant_total_px"], 13.333333)
        for missing in ({}, dict(slots, help=[0, 0, 100, 0]), dict(slots, extra=[0, 0, 10, 20]),
                        dict(slots, main=[0, 92, 200, float("nan")]), dict(slots, main=[0, 92, 200, 30])):
            gap = _assess(missing, .333333)["metrics"]["stack_height"]
            self.assertEqual(gap["status"], "not_assessable")
            self.assertNotIn("increase_focal_alone_px", gap)
            json.dumps(gap, allow_nan=False)

    def test_only_the_rejected_decimal_gate_emits_an_estimate(self):
        slots = {"main": [0, 562.001, 100, 449.999], "help": [0, 0, 100, 550.001]}
        exact = _assess(slots, .449999, floor=.45)
        self.assertTrue(exact["valid"])
        self.assertNotIn("stack_height", exact["metrics"])
        beyond = _assess(slots, .449999, floor=.4500002)
        self.assertFalse(beyond["valid"])
        self.assertEqual(beyond["metrics"]["stack_height"]["transfer_at_constant_total_px"], .0012)
        with patch.dict(sys.modules, {"presentation_layout_diagnosis": None}):
            unavailable = _assess(slots, .449999, floor=.4500002)
        self.assertEqual(unavailable["code"], "focal_hierarchy_breach")
        self.assertEqual(unavailable["metrics"]["stack_height"]["status"], "not_assessable")


if __name__ == "__main__":
    unittest.main()
