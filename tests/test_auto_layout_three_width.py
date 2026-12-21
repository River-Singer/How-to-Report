"""Relational three-column fallback, measured chart reflow and peer gates."""
from __future__ import annotations

from copy import deepcopy
import json
import math
import unittest
from unittest.mock import patch

from test_step2_multi_visual_layout import _base_doc
import presentation_auto_layout as solver
from presentation_multi_visual import effective_quality_gates


def _doc(pos=1, relation="claim_evidence", rows=9, *, chart=False, **gates):
    items = []
    for i in range(3):
        role = "focal" if i == pos else "context"
        block: dict = dict(id=f"case{i}", focus_role=role)
        if i == pos and chart:
            block.update(block="ft_chart", asset="chart.bar", data=dict(
                categories=list("ABCD"), series=[dict(name="Observed", values=[25, 40, 30, 55])]))
        else:
            block.update(block="evidence_table", heading=f"项目{i}", columns=["指标", "得分"],
                         rows=[[f"因素{j+1}", str(2*j+i)] for j in range(rows)])
        items.append(block)
    group = dict(id="trial", block="auto_layout", relation=relation, items=items)
    if gates:
        group["quality_gates"] = gates
    return _base_doc([group])


def _block(doc):
    return doc["pages"][0]["blocks"][1]


def _extra(plan):
    return [t for t in plan["trials"] if "width_refinement" in t]


class ThreeColumnWidthTests(unittest.TestCase):
    def reject(self, doc):
        original = deepcopy(doc)
        with self.assertRaises(solver.AutoLayoutError) as ex:
            solver.solve_auto_layout(doc)
        self.assertEqual(original, doc)
        plan = ex.exception.report["pages"][0]
        self.assertIsNone(plan["choice"])
        self.assertIn("recovery_plan", plan)
        self.assertNotIn("error", plan["diagnosis"])
        return plan

    def test_relation_floor_preserves_reading_order_for_every_focal_position(self):
        for pos, relation, ratios in (
            (0, "overview_detail", [38, 31, 31]),
            (1, "mechanism_rules", [3, 4, 3]),
            (2, "cause_effect", [8, 8, 9]),
        ):
            with self.subTest(pos=pos):
                doc = _doc(pos, relation)
                original = deepcopy(doc)
                author, report = solver.solve_auto_layout(doc)
                self.assertEqual(doc, original)
                self.assertEqual(_block(author)["items"], _block(doc)["items"])
                self.assertEqual(_block(author)["ratios"], ratios)
                plan = report["pages"][0]
                trial, = _extra(plan)
                self.assertTrue(trial["valid"])
                self.assertEqual(trial["width_refinement"]["step"], "focal_minimum")
                self.assertEqual(trial["width_refinement"]["item_id"], f"case{pos}")
                self.assertEqual(plan["first_feasible_at"], len(plan["trials"]))
                self.assertEqual(plan["metrics"]["focal_share"], ratios[pos] / sum(ratios))
                self.assertEqual(plan["metrics"]["rendered_svg_chars"], 154)
                self.assertGreaterEqual(plan["metrics"]["font_min_pt"], 12)
                self.assertFalse(plan["metrics"]["missing_fields"])

    def test_fact_bindings_and_unrelated_lock_survive_custom_minimum_and_replay(self):
        doc = _doc(min_focal_share=.42)
        doc["facts"] = {"rank": {"value": "因素1"}}
        doc["brief"]["fact_binding_policy"] = "strict"
        _block(doc)["items"][1]["rows"][0][0] = "{{fact:rank}}"
        doc["locks"] = [{"path": "/brief/audience", "value": doc["brief"]["audience"]}]
        author, cold = solver.solve_auto_layout(doc)
        self.assertEqual(_block(author)["ratios"], [29, 42, 29])
        self.assertEqual(_block(author)["items"], _block(doc)["items"])
        self.assertEqual(author["locks"], doc["locks"])
        self.assertEqual(author["facts"], doc["facts"])
        again, warm = solver.solve_auto_layout(doc, prior=json.loads(json.dumps(cold, allow_nan=False)))
        self.assertEqual(author, again)
        self.assertEqual(warm["pages"][0]["metrics"], cold["pages"][0]["metrics"])
        self.assertEqual(_extra(warm["pages"][0]), _extra(cold["pages"][0]))
        self.assertEqual(warm["measured"] + warm["cache_hits"], cold["measured"])

    def test_nested_lock_conflict_does_not_disqualify_measured_same_order_row(self):
        path = "/pages/0/blocks/1/items/0"
        for suffix in ("", "/rows"):
            with self.subTest(suffix=suffix):
                doc = _doc(rows=5, chart=True)
                item = _block(doc)["items"][0]
                doc["locks"] = {path + suffix: deepcopy(item["rows"] if suffix else item)}
                original = deepcopy(doc)
                author, report = solver.solve_auto_layout(doc)
                self.assertEqual(doc, original)
                self.assertEqual(author["locks"], doc["locks"])
                self.assertEqual(_block(author)["ratios"], [31, 38, 31])
                self.assertEqual(_block(author)["items"][0]["rows"], item["rows"])
                plan = report["pages"][0]
                trial, = _extra(plan)
                self.assertTrue(trial["valid"])
                anchor, = trial["width_refinement"]["from_indices"]
                flat = plan["trials"][anchor]
                self.assertEqual(flat["candidate"]["topology"], "split")
                self.assertEqual(flat["code"], "focal_hierarchy_breach")
                self.assertNotIn("additional_blockers", flat)
                self.assertTrue(any(t.get("code") == "invalid_contract" for t in plan["trials"]))
                if not suffix:
                    self.assertEqual(_block(author)["items"], _block(doc)["items"])
                    self.assertEqual(plan["table_expansion"]["skipped"], "locked_component")
                    self.assertEqual(plan["table_expansion"]["preflights"], 0)
                warm, _ = solver.solve_auto_layout(doc, prior=report)
                self.assertEqual(warm, author)

    def test_nested_lock_exception_requires_valid_locks_and_only_a_share_deficit(self):
        path = "/pages/0/blocks/1/items/0"
        doc = _doc(rows=5, chart=True)
        doc["locks"] = {path: deepcopy(_block(doc)["items"][0])}
        wrong = deepcopy(doc)
        wrong["locks"][path]["heading"] = "其他内容"
        ratio = deepcopy(doc)
        ratio["locks"]["/pages/0/blocks/1/ratios"] = [1, 1, 1]
        sparse = deepcopy(doc)
        _block(sparse)["quality_gates"] = {"max_unused_inner": .1}
        stale = deepcopy(doc)
        stale["locks"][path + "/rows/10/0"] = "expired"
        for name, case in (("wrong", wrong), ("ratio", ratio), ("additional gate", sparse), ("stale", stale)):
            with self.subTest(name=name):
                self.assertFalse(_extra(self.reject(case)))
        missing = deepcopy(doc)
        _block(missing)["items"][2]["rows"][0][0] = "{{fact:expired}}"
        missing["brief"]["fact_binding_policy"] = "strict"
        with self.assertRaises(solver.AutoLayoutError) as err:
            solver.solve_auto_layout(missing)
        self.assertIn("expired", str(err.exception))
        self.assertFalse(any(_extra(plan) for plan in err.exception.report["pages"]))

    def test_only_chart_void_triggers_second_measurement_from_real_frames(self):
        doc = _doc(rows=8, chart=True)
        author, report = solver.solve_auto_layout(doc)
        self.assertEqual(_block(author)["items"], _block(doc)["items"])
        page = report["pages"][0]
        first, second = _extra(page)
        self.assertEqual(first["code"], "inner_void_excess")
        self.assertNotIn("additional_blockers", first)
        m = first["metrics"]
        frame = m["inner_space"]["case1"]
        w, h = frame["child_xywh"][2:]
        target = m["slots"]["case1"][2] - w + (1 - .45) * frame["wrapper_xywh"][3] * w / h
        evidence = second["width_refinement"]
        self.assertEqual(evidence["step"], "measured_chart")
        self.assertEqual(evidence["from_indices"], [first["index"]])
        self.assertAlmostEqual(evidence["estimated_width_px"], target, places=6)
        self.assertEqual(evidence["target_width_px"], math.ceil(target))
        self.assertAlmostEqual(page["metrics"]["slots"]["case1"][2], math.ceil(target))
        self.assertLessEqual(max(page["metrics"]["unused_inner"]), .45)
        self.assertTrue(all(row["status"] == "passed" for row in page["metrics"]["quality_checks"]))
        self.assertFalse(page["metrics"]["text_box_warnings"])
        self.assertFalse(page["metrics"]["conflicts"])
        self.assertFalse(page["metrics"]["ellipsis"])
        chart = _block(doc)["items"][1]
        for changes in ({"heading": "说明"}, {"min_height": 150}, {"options": {"note": "口径"}},
                        {"data": {"annotations": [{}]}}, {"block": "evidence_table"}):
            self.assertIsNone(solver._chart_void_width(first, {**chart, **changes}, .45))
        blocked = dict(first, additional_blockers=[dict(code="copy_budget")])
        self.assertIsNone(solver._chart_void_width(blocked, chart, .45))

    def test_no_second_attempt_if_widening_breaks_support_floor_or_void_gate_disabled(self):
        rejected = self.reject(_doc(rows=8, chart=True, min_item_share=.31))
        first, = _extra(rejected)
        self.assertEqual(first["code"], "inner_void_excess")
        _, report = solver.solve_auto_layout(_doc(rows=8, chart=True, max_unused_inner=None))
        only, = _extra(report["pages"][0])
        self.assertTrue(only["valid"])

    def test_previous_success_and_disabled_hierarchy_keep_base_trials_unchanged(self):
        for doc in (_doc(0, "summary_breakdown", rows=2), _doc(min_focal_share=None)):
            with patch.object(solver, "_three_width_refinements", return_value=()):
                old_author, old_report = solver.solve_auto_layout(doc)
            author, report = solver.solve_auto_layout(doc)
            self.assertEqual(author, old_author)
            self.assertEqual(report["pages"][0]["trials"], old_report["pages"][0]["trials"])
            self.assertFalse(_extra(report["pages"][0]))

    def test_no_retry_on_locked_ratios_conflicting_share_requirements_or_copy_floor(self):
        locked = _doc()
        locked["locks"] = [{"path": "/pages/0/blocks/1/ratios", "value": [1, 1, 1]}]
        for doc in (locked, _doc(min_item_share=.32), _doc(max_peer_share_ratio=1.05)):
            self.assertFalse(_extra(self.reject(doc)))
        over = self.reject(_doc(rows=13))
        self.assertGreater(over["copy_floor"]["minimum_excess"], 0)
        self.assertFalse(_extra(over))

    def test_exhausted_capacity_stays_rejected_and_no_transform_cross_product(self):
        tall = self.reject(_doc(rows=10))
        extra, = _extra(tall)
        self.assertEqual(extra["code"], "slot_capacity")
        doc = _doc(rows=8)
        _block(doc)["items"][0]["notes"] = ["仅供归档"]
        author, report = solver.solve_auto_layout(doc)
        self.assertEqual(_block(author)["items"][0]["notes"], ["仅供归档"])
        plan = report["pages"][0]
        row, = _extra(plan)
        self.assertTrue(any(t["transforms"] != row["transforms"] for t in plan["trials"]))
        anchor, = row["width_refinement"]["from_indices"]
        self.assertEqual(plan["trials"][anchor]["transforms"], row["transforms"])

    def test_explicit_focal_does_not_switch_off_peer_balance(self):
        doc = _doc(relation="parallel_compare", rows=2)
        _, report = solver.solve_auto_layout(doc)
        plan = report["pages"][0]
        self.assertEqual(plan["choice"]["ratios"], [1, 1, 1])
        self.assertTrue(any(t.get("code") == "parallel_balance_breach" for t in plan["trials"]))
        self.assertFalse(_extra(plan))
        group = _block(doc)
        self.assertEqual((effective_quality_gates(group) or {})["min_item_share"], .24)
        group["items"].pop()
        default = effective_quality_gates(group) or {}
        self.assertEqual(default["min_item_share"], .38)
        self.assertEqual(default["max_peer_share_ratio"], 1.65)
        group["quality_gates"] = dict(min_item_share=None, max_peer_share_ratio=1.25)
        custom = effective_quality_gates(group) or {}
        self.assertIsNone(custom["min_item_share"])
        self.assertEqual(custom["max_peer_share_ratio"], 1.25)


if __name__ == "__main__":
    unittest.main()
