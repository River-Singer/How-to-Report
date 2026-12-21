"""A sparse secondary chart must not force needless line breaks in a focal diagram."""
from copy import deepcopy
from itertools import permutations
import unittest
from unittest.mock import patch

from test_auto_layout_stack_reflow import _group, _pair
import presentation_auto_layout as solver


def _doc(reverse):
    doc = _pair("maturity_ladder", diagram_is_focal=True, reverse=reverse)
    _group(doc)["relation"] = "cause_effect"
    _group(doc).pop("quality_gates")
    return doc


def _board(reverse):
    doc = _pair("kanban_board", "dot-plot", diagram_is_focal=True, reverse=reverse)
    _group(doc)["relation"] = "cause_effect"
    _group(doc).pop("quality_gates")
    return doc


class FocalWrapSelectionTests(unittest.TestCase):
    def test_identical_text_fewer_lines_removes_warning_without_reordering_or_reexpanding(self):
        for reverse in (False, True):
            doc = _doc(reverse)
            original = deepcopy(doc)
            author, report = solver.solve_auto_layout(doc)
            self.assertEqual(doc, original)
            page = report["pages"][0]
            proof = page["selection"]["focal_wrap"]
            self.assertEqual(_group(author)["items"], _group(doc)["items"])
            self.assertEqual(_group(author)["ratios"], [3, 4] if reverse else [4, 3])
            self.assertEqual((proof["lines_before"], proof["lines_after"]), (12, 10))
            self.assertEqual(len(proof["ordered_text_sha256"]), 64)
            self.assertEqual(proof["chart_id"], "series")
            self.assertEqual(len(proof["chart_labels_sha256"]), 64)
            self.assertEqual(len(proof["chart_data_sha256"]), 64)
            self.assertEqual(len(proof["eligible_indices"]), 2)
            self.assertEqual(page["chart_expansion"]["preflights"], 0)
            self.assertEqual(page["chart_expansion"]["skipped"], "preserve_focal_wrap")
            first = page["trials"][proof["original_index"]]
            best = page["trials"][proof["selected_index"]]
            self.assertTrue(first["valid"] and best["valid"])
            self.assertEqual(first["candidate"]["ratios"], [1, 1])
            self.assertEqual(best["candidate"], page["choice"])
            a, b = first["metrics"], best["metrics"]
            self.assertGreater(b["focal_share"], a["focal_share"])
            self.assertGreaterEqual(b["font_min_pt"], a["font_min_pt"])
            self.assertLessEqual(b["tail"], a["tail"])
            self.assertEqual(set(b["review_codes"]), set(a["review_codes"]) - {"large_chart_few_records"})
            again, warm = solver.solve_auto_layout(doc, prior=report)
            self.assertEqual(again, author)
            self.assertEqual(warm["pages"][0]["selection"], page["selection"])

    def test_no_candidate_with_weaker_evidence_can_override_normal_selection(self):
        captured = {}
        choose = solver._prefer_focal_wrap

        def capture(rows, best, selection, snapshots):
            chosen, result = choose(rows, best, selection, snapshots)
            captured.update(trial=chosen, base=best, log=selection,
                            records={i: {"focal_record": v["focal_record"]} for i, v in snapshots.items()})
            return chosen, result

        with patch.object(solver, "_prefer_focal_wrap", capture):
            solver.solve_auto_layout(_doc(False))
        base, log = captured["base"], captured["log"]
        changes = [
            ("evidence", "lines", 12), ("evidence", "text_sha256", "different-order"),
            ("evidence", "chart_id", "other-chart"), ("evidence", "chart_labels_sha256", None),
            ("evidence", "chart_labels_sha256", "axis-lost"), ("evidence", "chart_data_sha256", None),
            ("evidence", "chart_data_sha256", "changed-unlabeled-series"),
            ("evidence", "item_id", "different-diagram"), ("candidate", "topology", "l_left"),
            ("candidate", "relation", "parallel_compare"), ("trial", "transforms", [{"kind": "table_notes_below"}]),
            ("metrics", "focal_share", base["metrics"]["focal_share"]), ("metrics", "tail", 1.0),
            ("metrics", "font_min_pt", base["metrics"]["font_min_pt"] - .01),
            ("metrics", "body_min_pt", base["metrics"]["body_min_pt"] - .01),
            ("metrics", "review_codes", ["another_warning"]),
            ("metrics", "review_codes", ["large_chart_few_records"]),
        ]
        for part, key, value in changes:
            with self.subTest(part=part, key=key):
                trial, records = deepcopy((captured["trial"], captured["records"]))
                parts = dict(trial=trial, evidence=records[trial["index"]]["focal_record"],
                             candidate=trial["candidate"], metrics=trial["metrics"])
                parts[part][key] = value
                winner, decision = choose([base, trial], base, log, records)
                self.assertIs(winner, base)
                self.assertIs(decision, log)
        winner, _ = choose([base, captured["trial"]], base, log, {})
        self.assertIs(winner, base)

    def test_competing_alternatives_keep_stable_objective_regardless_of_measurement_order(self):
        original = solver._prefer_focal_wrap

        def permute(rows, best, selection, snapshots):
            result = original(rows, best, selection, snapshots)
            winners = set()
            for order in permutations([row for row in rows if row["index"] in snapshots]):
                winner, proof = original(order, best, selection, snapshots)
                winners.add(winner["index"])
                self.assertEqual(proof, result[1])
            self.assertEqual(winners, {result[1]["focal_wrap"]["selected_index"]})
            return result

        with patch.object(solver, "_prefer_focal_wrap", permute):
            solver.solve_auto_layout(_doc(True))


class FocalStackSelectionTests(unittest.TestCase):
    def test_full_chart_data_and_text_dominance_restores_existing_stack_in_either_order(self):
        for reverse in (False, True):
            doc = _board(reverse)
            original = deepcopy(doc)
            author, report = solver.solve_auto_layout(doc)
            page = report["pages"][0]
            self.assertEqual(doc, original)
            self.assertEqual(_group(author)["items"], _group(doc)["items"])
            self.assertEqual(_group(author)["block"], "stack")
            self.assertNotIn("joint_reflow", _group(author))
            self.assertNotIn("chart_expansion", page)
            selection = page["selection"]
            self.assertNotIn("focal_wrap", selection)
            stage = selection["height_fallback"]
            self.assertEqual(stage["initial_selected"], "base")
            self.assertEqual(stage["selected"], "adaptive_chart_height")
            proof = selection["focal_stack"]
            self.assertEqual((proof["lines_before"], proof["lines_after"], proof["fewest_split_lines"]),
                             (19, 14, 16))
            for key in ("ordered_text_sha256", "chart_data_sha256", "chart_labels_sha256"):
                self.assertEqual(len(proof[key]), 64)
            old = page["trials"][proof["original_index"]]
            chosen = page["trials"][proof["selected_index"]]
            self.assertEqual(chosen["candidate"], page["choice"])
            self.assertEqual(chosen["metrics"], page["metrics"])
            self.assertEqual(old["candidate"]["ratios"], [1, 1])
            self.assertEqual(selection["equivalent_indices"], [chosen["index"]])
            self.assertTrue(old["valid"] and chosen["valid"])
            a, b = old["metrics"], chosen["metrics"]
            self.assertGreater(b["focal_share"], a["focal_share"])
            self.assertLess(b["tail"], a["tail"])
            self.assertLess(max(b["unused_inner"]), max(a["unused_inner"]))
            self.assertLess(b["loss"][0], a["loss"][0])
            self.assertLessEqual(set(b["review_codes"]), set(a["review_codes"]))
            self.assertAlmostEqual(a["font_min_pt"], b["font_min_pt"], places=3)
            again, warm = solver.solve_auto_layout(doc, prior=report)
            self.assertEqual(again, author)
            self.assertEqual(warm["pages"][0]["selection"], selection)

    def test_any_missing_proof_or_failure_of_strict_improvement_keeps_original_priority(self):
        recorded = {}
        choose = solver._prefer_focal_stack

        def capture(rows, best, selection, snapshots, records):
            recorded.update(rows=rows, base=best, first=selection, records=records,
                            split={i: {"focal_record": s["focal_record"]} for i, s in snapshots.items()})
            return choose(rows, best, selection, snapshots, records)

        with patch.object(solver, "_prefer_focal_stack", capture):
            solver.solve_auto_layout(_board(False))
        first, base, rows = recorded["first"], recorded["base"], recorded["rows"]
        splits = recorded["split"]
        stack, = recorded["records"]
        a = base["metrics"]
        for order in permutations(rows):
            before, stage = solver._select_trial(order)
            self.assertIs(before, base)
            self.assertEqual(stage["height_fallback"]["selected"], "base")
            chosen, proof = choose(order, before, stage, splits, recorded["records"])
            self.assertEqual(chosen["index"], stack)
            self.assertEqual(proof["focal_stack"]["selected_index"], stack)
        changes = [
            ("proof", "text_sha256", None), ("proof", "text_sha256", "text-reordered"),
            ("proof", "chart_labels_sha256", "label-lost"), ("proof", "chart_data_sha256", "number-changed"),
            ("proof", "chart_id", "different"), ("proof", "lines", 16), ("proof", "lines", 0),
            ("candidate", "topology", "split"), ("candidate", "relation", "parallel_compare"),
            ("trial", "transforms", [{"kind": "table_notes_below"}]),
            ("height", "algorithm", "unverified"), ("chart", "assigned_height_px", 210),
            ("chart", "preferred_height_px", 140), ("chart", "block_id", "other"),
            ("metrics", "focal_share", a["focal_share"]), ("metrics", "tail", a["tail"]),
            ("metrics", "font_min_pt", a["font_min_pt"] - .001), ("metrics", "body_min_pt", None),
            ("metrics", "review_codes", [*a["review_codes"], "new_warning"]),
            ("metrics", "unused_inner", a["unused_inner"]), ("metrics", "unused_inner", [None, 0.0]),
            ("metrics", "loss", a["loss"]), ("metrics", "loss", [float("nan"), .0, .0]),
        ]
        for part, key, value in changes:
            with self.subTest(part=part, key=key):
                trial = deepcopy(next(t for t in rows if t["index"] == stack))
                evidence = deepcopy(recorded["records"])
                height = trial["metrics"]["adaptive_chart_height"]
                parts = dict(proof=evidence[stack], candidate=trial["candidate"], trial=trial,
                             metrics=trial["metrics"], height=height, chart=height["charts"][0])
                parts[part][key] = value
                winner, log = choose([base, trial], base, first, splits, evidence)
                self.assertIs(winner, base)
                self.assertIs(log, first)
        for missing in ({}, {base["index"]: splits[base["index"]]}):
            winner, _ = choose(rows, base, first, missing, recorded["records"])
            self.assertIs(winner, base)


if __name__ == "__main__":
    unittest.main()
