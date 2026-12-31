"""Measured width corrections on exhausted two- and three-item relations."""
from copy import deepcopy
from fractions import Fraction
import json
import math
import unittest
from unittest.mock import patch

from test_auto_layout_stack_height import SOURCE, _doc
import presentation_auto_layout as solver
import presentation_mixed_layout as mixed
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS


def _group(doc):
    return doc["pages"][0]["blocks"][1]


def _sample(kind, asset, order, focal, *, relation="cause_effect", rows=5, floor=None, footer=False):
    doc = _doc(footer=footer)
    spec = SOURCE / "how-to-report/assets/design-system/chart-assets/examples" / f"{asset}.json"
    choices = {
        "D": dict(deepcopy(UI_BLOCKS[kind]["example"]), id="diagram"),
        "C": dict(json.loads(spec.read_text("utf-8-sig")), id="plot", block="ft_chart"),
        "T": dict(id="table", block="evidence_table", heading="本月台账", columns=["批次", "件数"],
                  rows=[[f"第{j+1}批", str(20+j)] for j in range(rows)]),
    }
    group = _group(doc)
    group.update(relation=relation, items=[dict(choices[key], focus_role=(
        "equal" if focal is None else "focal" if focal == key else "context")) for key in order])
    group["quality_gates"] = {} if floor is None else dict(min_focal_share=floor)
    return doc

def _members(group):
    if group["block"] in {"split", "stack"}:
        for item in group["items"]:
            yield from _members(item)
    else:
        yield group


def _new(plan):
    return [t for t in plan["trials"] if (t.get("width_refinement") or {}).get("step") in {
        "support_measure", "table_intrinsic_balance", "support_closest_bound", "peer_midpoint",
        "wide_diagram", "stack_peers", "table_column", "hierarchy_boundary"}]


class MixedCapacityTests(unittest.TestCase):
    def check_solution(self, doc, step):
        original = deepcopy(doc)
        author, report = solver.solve_auto_layout(doc)
        self.assertEqual(doc, original)
        actual = list(_members(_group(author)))
        expected = deepcopy(_group(doc)["items"])
        for item in expected:
            if item.get("focus_role") == "equal":
                item.pop("focus_role")
        plan = report["pages"][0]
        expansion = plan.get("table_expansion", {})
        if expansion.get("selected") is not None:
            attempt = expansion["attempts"][expansion["selected"]]
            table, = (b for b in expected if b["block"].removeprefix("ui.") == "evidence_table")
            self.assertEqual(expansion["mode"], "fixed_slot")
            self.assertEqual(attempt["svg_sha256"], plan["metrics"]["svg_sha256"])
            self.assertTrue(attempt["slots_unchanged"])
            self.assertEqual(set(attempt["fields"]), {table["id"]})
            fields = attempt["fields"][table["id"]]
            self.assertIn(fields, (dict(font_size=14/.75), dict(font_size=14/.75, row_min_height=56)))
            self.assertFalse(set(fields) & set(table))
            table.update(fields)
        self.assertEqual(actual, expected)
        extra = _new(plan)
        self.assertEqual(plan["trials"][-len(extra):], extra)
        self.assertLessEqual(len(extra), len(actual)-1)
        self.assertTrue(all(not t["valid"] for t in plan["trials"][:-1]))
        self.assertEqual(plan["choice"], extra[-1]["candidate"])
        self.assertEqual(extra[-1]["width_refinement"]["step"], step)
        self.assertEqual(plan["measured"], len(plan["trials"]))
        metrics = plan["metrics"]
        self.assertLessEqual(metrics["rendered_svg_chars"], 200)
        self.assertGreaterEqual(metrics["font_min_pt"], 9)
        self.assertGreaterEqual(metrics["body_min_pt"] or 12, 12)
        self.assertFalse(metrics["audience_observations"]["blockers"])
        self.assertFalse(any(metrics[k] for k in ("ellipsis", "conflicts", "missing_fields", "text_box_warnings")))
        self.assertTrue(all(c["status"] != "rejected" for c in metrics["quality_checks"]))
        return author, report

    def test_table_prefers_natural_width_when_both_visuals_can_grow(self):
        doc = _sample("composition_bar", "histogram", "CTD", "D", relation="overview_detail",
                      rows=7, floor=.443)
        doc["facts"] = {"amount": {"value": "21"}}
        _group(doc)["items"][1]["rows"][1][1] = "{{fact:amount}}"
        doc["locks"] = {"/brief/audience": doc["brief"]["audience"]}
        author, report = self.check_solution(doc, "table_intrinsic_balance")
        self.assertEqual(author["locks"], doc["locks"])
        plan = report["pages"][0]
        last, = _new(plan)
        proof = last["width_refinement"]
        columns = sum(proof["unwrapped_preferred"])
        self.assertLess(columns, proof["heading_width_px"])
        table = math.ceil(proof["chrome_px"] + max(columns, proof["heading_width_px"] + proof["heading_reserve_px"]))
        self.assertEqual((proof["max_cell_lines"], proof["heading_lines"]), (1, 1))
        slots = plan["metrics"]["slots"]
        self.assertAlmostEqual(slots["table"][2], table)
        self.assertGreater(slots["plot"][2], proof["target_width_px"])
        self.assertGreater(plan["metrics"]["focal_share"], .443)
        page = preflight_document(author)["pages"][0]
        self.assertTrue(page["valid"])
        title = next(n for n in page["layout"]["nodes"] if n["id"] == proof["heading_id"])
        self.assertEqual(title["line_count"], 1)

    def test_measured_heading_wrap_rejects_narrow_grid_and_replays_wider_table(self):
        doc = _sample("step_sequence", "equalised-cartogram", "CDT", "D", relation="mechanism_rules",
                      rows=5, footer=True)
        verify = mixed.verify_table_lines

        def first_wraps(proof, layout):
            if proof["step"] == "table_intrinsic_balance":
                layout = deepcopy(layout)
                heading = next(n for n in layout["nodes"] if n["id"] == proof["heading_id"])
                heading["line_count"] = 2
            return verify(proof, layout)

        with patch.object(mixed, "verify_table_lines", side_effect=first_wraps):
            _, report = self.check_solution(doc, "support_measure")
        failed, recovered = _new(report["pages"][0])
        self.assertEqual(failed["code"], "insufficient_space")
        self.assertEqual(failed["width_refinement"]["heading_lines"], 2)
        self.assertEqual(recovered["width_refinement"]["heading_lines"], 1)
        self.assertEqual(recovered["width_refinement"]["fallback_after"], failed["code"])
        self.assertGreater(recovered["metrics"]["slots"]["table"][2], failed["metrics"]["slots"]["table"][2])

    def test_wider_support_cannot_overtake_the_focal_or_reduce_its_floor(self):
        doc = _sample("status_track", "treemap", "CDT", "D", relation="summary_breakdown", rows=6)
        _, report = self.check_solution(doc, "support_measure")
        plan = report["pages"][0]
        trial, = _new(plan)
        slots = plan["metrics"]["slots"]
        self.assertAlmostEqual(slots["plot"][2], trial["width_refinement"]["target_width_px"])
        self.assertAlmostEqual(slots["diagram"][2], slots["plot"][2] + 1)
        self.assertGreaterEqual(plan["metrics"]["focal_share"], .35)
        self.assertNotIn("low_content_occupancy", plan["metrics"]["review_codes"])

    def test_widening_the_chart_alone_cannot_wrap_a_single_line_heading_or_cell(self):
        for column, expected in (("heading", (2, 1)), ("cell", (1, 2))):
            doc = _sample("status_track", "treemap", "CDT", "D", relation="summary_breakdown", rows=6)
            table = _group(doc)["items"][-1]
            if column == "heading":
                table["heading"] = "汇总台账表"
            else:
                table["rows"][0][0] = "本月第一批入库"
            original = deepcopy(doc)
            with self.subTest(column=column), self.assertRaises(solver.AutoLayoutError) as exc:
                solver.solve_auto_layout(doc)
            self.assertEqual(doc, original)
            plan = exc.exception.report["pages"][0]
            trial, = _new(plan)
            self.assertEqual(trial["code"], "insufficient_space")
            proof = trial["width_refinement"]
            self.assertEqual(proof["step"], "support_measure")
            self.assertEqual(proof["source_cell_count"], 14)
            self.assertEqual((proof["heading_lines"], proof["max_cell_lines"]), expected)
            source, = proof["from_indices"]
            self.assertLess(trial["metrics"]["slots"]["table"][2], plan["trials"][source]["metrics"]["slots"]["table"][2])

    def test_table_recheck_keeps_existing_multiline_cells_and_requires_complete_measurement(self):
        proof = dict(table_node_id="table", source_cell_count=2, multiline_cells=[0])
        cells = [dict(measurement={"lines": ["原", "文"]}), dict(measurement={"lines": ["值"]})]
        layout = dict(nodes=[dict(id="table", component_intrinsic={"metrics": {"cells": cells}})])
        self.assertTrue(mixed.verify_table_lines(proof, layout))
        cells[1]["measurement"]["lines"] = ["新", "值"]
        self.assertFalse(mixed.verify_table_lines(proof, layout))
        cells.pop()
        self.assertFalse(mixed.verify_table_lines(proof, layout))

    def test_chart_bracket_uses_the_widest_observed_failure_of_the_same_asset(self):
        doc = _sample("interval_timeline", "venn", "DTC", "D", floor=.443, rows=4)
        _, report = self.check_solution(doc, "support_closest_bound")
        plan = report["pages"][0]
        trial, = _new(plan)
        proof = trial["width_refinement"]
        self.assertEqual(proof["lower"], 1 / 3)
        self.assertEqual(proof["limit"], .443)
        self.assertEqual(len(proof["from_indices"]), 2)
        for idx in proof["from_indices"]:
            failed = plan["trials"][idx]
            self.assertEqual(failed["diagnostic"]["chart_asset"], "chart.venn")
            self.assertEqual(failed["code"], "insufficient_space")
        self.assertEqual(mixed._share(trial, 2), (Fraction(1, 3) + Fraction(443, 1000)) / 2)

    def test_chart_short_id_and_prefixed_siblings_preserve_owner_and_replay(self):
        doc = _sample("interval_timeline", "venn", "DTC", "D", floor=.443, rows=4)
        for i, item in enumerate(_group(doc)["items"]):
            item["block"] = "ui." + item["block"]
            item["id"] = "shared" + "--child" * i
        chart = _group(doc)["items"][2]
        chart["asset"] = "venn"
        author, report = self.check_solution(doc, "support_closest_bound")
        plan = report["pages"][0]
        trial, = _new(plan)
        self.assertEqual(_group(author)["items"][2], chart)
        for index in trial["width_refinement"]["from_indices"]:
            witness = plan["trials"][index]
            self.assertTrue(mixed._chart_diagnostic(witness, chart))
            self.assertFalse(mixed._chart_diagnostic(witness, dict(chart, id="shared")))
            self.assertFalse(mixed._chart_diagnostic(witness, dict(chart, asset="chart.bar")))
        warm, repeated = solver.solve_auto_layout(doc, prior=json.loads(json.dumps(report)))
        self.assertEqual(warm, author)
        self.assertEqual(_new(repeated["pages"][0]), [trial])

    def test_equal_diagram_shortfall_uses_peer_cap_without_adding_emphasis(self):
        doc = _sample("maturity_ladder", "spine", "CDT", None, relation="parallel_compare", footer=True)
        author, report = self.check_solution(doc, "peer_midpoint")
        self.assertEqual(_group(author)["ratios"], [133, 172, 133])
        checks = report["pages"][0]["metrics"]["quality_checks"]
        for gate in ("min_item_share", "max_peer_share_ratio"):
            self.assertEqual([c["status"] for c in checks if c["gate"] == gate], ["passed"])

        implicit = deepcopy(doc)
        for item in _group(implicit)["items"]:
            item.pop("focus_role")
        peer, cold = self.check_solution(implicit, "peer_midpoint")
        self.assertEqual(peer, author)
        self.assertEqual(cold["pages"][0]["metrics"], report["pages"][0]["metrics"])
        replay, warm = solver.solve_auto_layout(implicit, prior=json.loads(json.dumps(cold)))
        self.assertEqual(replay, peer)
        self.assertEqual(_new(warm["pages"][0]), _new(cold["pages"][0]))

        partial = deepcopy(implicit)
        _group(partial)["items"][0]["focus_role"] = "equal"
        _group(partial)["items"][1]["focus_role"] = None
        mixed_author, mixed_report = self.check_solution(partial, "peer_midpoint")
        self.assertIsNone(_group(mixed_author)["items"][1]["focus_role"])
        self.assertEqual(mixed_report["pages"][0]["metrics"], report["pages"][0]["metrics"])

    def test_implicit_peers_do_not_override_invalid_roles_or_an_explicit_focus(self):
        base = _sample("maturity_ladder", "spine", "CDT", None, relation="parallel_compare", footer=True)
        for roles in (("focal", "context", "context"), ("focal", "focal", "equal"),
                      ("context", "equal", "equal"), ("", "equal", "equal")):
            doc = deepcopy(base)
            for item, role in zip(_group(doc)["items"], roles):
                item["focus_role"] = role
            with self.subTest(roles=roles), self.assertRaises(solver.AutoLayoutError) as caught:
                solver.solve_auto_layout(doc)
            report = caught.exception.report
            if roles.count("focal") == 1:
                self.assertFalse(_new(report["pages"][0]))
            else:
                self.assertEqual(report["code"], "invalid_contract")
                self.assertFalse(report["pages"])

    def test_rearranging_in_order_is_independent_of_cold_or_signed_slot_failure(self):
        stack_peers_doc = _sample("chevron_flow", "slope", "DTC", None, relation="parallel_compare", rows=4, footer=True)
        # v1.5.1+ content-driven chevron_flow shrinks 1-line stages; populate 3 concise lines per stage
        # so t_layout genuinely overflows vertically and exercises the stack_peers -> l_left [2, 1] path.
        for _st in _group(stack_peers_doc)["items"][0]["stages"]:
            _st["items"] = list(_st.get("items") or []) + ["核对", "签收"]
        for doc, step, topology, widths in (
            (_sample("chevron_flow", "bump", "DTC", "D", relation="overview_detail"),
             "wide_diagram", "inverted_t", [2, 1]),
            (stack_peers_doc,
             "stack_peers", "l_left", [2, 1]),
            (_sample("composition_bar", "frequency-polygons", "DCT", "T",
                     relation="summary_breakdown", rows=6, floor=.443),
             "table_column", "l_left", [1, 2]),
        ):
            with self.subTest(step=step):
                author, report = self.check_solution(doc, step)
                p = report["pages"][0]
                choice = p["choice"]
                self.assertEqual(choice["topology"], topology)
                self.assertEqual(choice.get("ratios") or choice["sub_ratios"], widths)
                if step == "table_column":
                    failed, accepted = _new(p)
                    self.assertEqual(failed["code"], "text_minimum")
                    self.assertLess(failed["diagnostic"]["effective_pt"], 9)
                    self.assertIn(failed["index"], accepted["width_refinement"]["from_indices"])
                warm, repeated = solver.solve_auto_layout(doc, prior=json.loads(json.dumps(report, allow_nan=False)))
                self.assertEqual(warm, author)
                self.assertGreater(repeated["cache_hits"], 0)
                self.assertEqual(repeated["measured"] + repeated["cache_hits"], report["measured"])
                self.assertEqual(repeated["pages"][0]["metrics"], p["metrics"])
                self.assertEqual(_new(repeated["pages"][0]), _new(p))

    def test_adjacent_capacity_and_hierarchy_misses_use_the_original_role_order(self):
        for order, floor, expected in (("DC", None, [11, 9]), ("CD", .47, [47, 53])):
            with self.subTest(order=order):
                doc = _sample("tree_diagram", "radar", order, "C", footer=True, floor=floor)
                author, report = self.check_solution(doc, "hierarchy_boundary")
                self.assertEqual(_group(author)["ratios"], expected)
                plan = report["pages"][0]
                proof = _new(plan)[0]["width_refinement"]
                self.assertLess(proof["lower"], proof["target_focal_share"])
                self.assertGreater(proof["upper"], proof["target_focal_share"])
                self.assertAlmostEqual(plan["metrics"]["focal_share"], floor or .45)
                with patch.object(mixed, "mixed_refinements", return_value=()), self.assertRaises(
                        solver.AutoLayoutError) as old:
                    solver.solve_auto_layout(doc)
                self.assertEqual(old.exception.report["pages"][0]["trials"], plan["trials"][:-1])

    def test_locked_geometry_disabled_peer_gates_and_copy_proof_do_not_trigger_retries(self):
        base = _sample("maturity_ladder", "spine", "CDT", None, relation="parallel_compare", footer=True)
        locked = deepcopy(base)
        locked["locks"] = {"/pages/0/blocks/1/ratios": [1, 1, 1]}
        disabled = deepcopy(base)
        _group(disabled)["quality_gates"] = dict(max_peer_share_ratio=None)
        limited = deepcopy(base)
        _group(limited)["quality_gates"] = dict(max_peer_share_ratio=1)
        over = deepcopy(base)
        _group(over)["items"][2]["rows"] *= 8
        for doc in (locked, disabled, limited, over):
            with self.subTest(variant=_group(doc)["quality_gates"]), self.assertRaises(solver.AutoLayoutError) as exc:
                solver.solve_auto_layout(doc)
            p = exc.exception.report["pages"][0]
            self.assertEqual(_new(p), [])
            if doc is over:
                self.assertGreater(p["copy_floor"]["minimum_excess"], 0)

    def test_unrelated_or_intervening_failure_cannot_bracket_a_pair(self):
        doc = _sample("tree_diagram", "radar", "DC", "C", footer=True)
        group = _group(doc)
        variants = list(solver._alternatives(group, group))
        with patch.object(mixed, "mixed_refinements", return_value=()), self.assertRaises(solver.AutoLayoutError) as exc:
            solver.solve_auto_layout(doc)
        plan = exc.exception.report["pages"][0]
        for scenario in ("unrelated", "blocked", "missing_metrics", "intermediate", "already_valid"):
            p = deepcopy(plan)
            rows = p["trials"]
            if scenario == "unrelated":
                rows[0]["diagnostic"]["node_id"] = "other"
            elif scenario == "blocked":
                rows[1]["additional_blockers"] = [dict(layer="copy", code="copy_budget")]
            elif scenario == "missing_metrics":
                rows[1]["metrics"].pop("quality_checks")
            elif scenario == "intermediate":
                inner = deepcopy(rows[1])
                inner["candidate"]["ratios"] = [11, 9]
                inner["additional_blockers"] = [dict(layer="capacity", code="inner_void_excess")]
                rows.append(inner)
            else:
                rows[0]["valid"] = True
            self.assertEqual(list(mixed.mixed_refinements(group, variants, p, {}, solver._chart_void_width)), [], scenario)


if __name__ == "__main__":
    unittest.main()
