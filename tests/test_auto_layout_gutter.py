"""Evidence, limits and revalidation for the final automatic split probe."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver
from presentation_svg import chart_fragment
from report_ppt import TemplateInputError
from test_auto_layout_solver import _document, _page


def _bridge_page(name):
    page = _page(name)
    bridge = deepcopy(solver.UI_BLOCKS["budget_bridge"]["example"])
    # Calibrate comparison label length to the exact 63:37@24 vs 19:11@16 gutter bracket
    # under measured Microsoft YaHei TrueType glyph advances.
    bridge["steps"][0]["value"] = 200
    bridge["steps"][0]["label"] = "上年基盘I"
    bridge["steps"][1]["value"] = 26
    bridge["steps"][2]["value"] = -15
    bridge.update(id=name + "-plot", focus_role="focal")
    radar = dict(id=name + "-plot--detail", block="ft_chart", asset="chart.radar", focus_role="context",
                 data=dict(categories=["A组", "West", "华北", "Q4"], series=[dict(name="Q1", values=[25, 40, 30, 55])]))
    page["blocks"][1]["items"] = [bridge, radar]
    return page


def _failed_splits():
    group = _page("a")["blocks"][1]
    variants = list(solver._alternatives(group, group))
    trials = [dict(index=i, candidate=choice, valid=False, code="slot_capacity", layer="capacity")
              for i, (choice, *_) in enumerate(variants)]
    return variants, dict(trials=trials, copy_floor={"minimum_excess": 0})


class GutterFitTests(unittest.TestCase):
    def test_bridge_and_chart_use_actual_leaf_then_recheck_the_whole_deck(self):
        first, second = _bridge_page("a"), _bridge_page("b")
        second["blocks"][1]["items"].reverse()
        first["blocks"][0]["takeaway"] = "{{fact:review}}"
        doc = _document(first, second)
        doc["facts"] = {"review": {"value": "仓库盘点仍需复核"}}
        before = deepcopy(doc)
        with patch.object(solver, "preflight_document", wraps=solver.preflight_document) as calls:
            author, report = solver.solve_auto_layout(doc)
        self.assertEqual(doc, before)
        self.assertEqual(calls.call_count, report["measured"] + 1)
        self.assertNotIn("page_ids", calls.call_args.kwargs)
        for page, plan, computed in zip(doc["pages"], report["pages"], author["pages"]):
            children = page["blocks"][1]["items"]
            self.assertEqual(computed["blocks"][1]["items"], children)
            trials = {t["index"]: t for t in plan["trials"]}
            last = plan["trials"][-1]
            self.assertTrue(last["valid"])
            self.assertEqual(plan["feasible_count"], 1)
            self.assertEqual(last["candidate"]["column_gap"] * .75, 12)
            self.assertIsNone(last["predicted_fit"])
            self.assertLessEqual(len(trials), len(solver._CHOICES) + 4 + 1)
            evidence = last["width_refinement"]
            self.assertEqual(evidence["kind"], "gutter_bracket")
            edges = [trials[i] for i in evidence["from_indices"]]
            self.assertEqual([t["code"] for t in edges], ["waterfall_capacity", "chart_label_capacity"])
            self.assertEqual([solver._width_pressure(t, children) for t in edges], ["focal", "context"])
            for t in edges:
                d = t["diagnostic"]
                self.assertEqual((d["page_id"], d["stage"], d["reason"]),
                                 (page["id"], "render_validation", t["reason"]))
                self.assertNotEqual(d["node_id"], page["id"])
            a, b = [t["candidate"]["ratios"] for t in edges]
            out = plan["choice"]["ratios"]
            self.assertEqual(Fraction(out[0], sum(out)), (Fraction(a[0], sum(a)) + Fraction(b[0], sum(b))) / 2)
            self.assertFalse(plan["metrics"]["missing_fields"] or plan["metrics"]["ellipsis"])
            self.assertLessEqual(plan["metrics"]["rendered_svg_chars"], 200)
            self.assertGreaterEqual(plan["metrics"]["font_min_pt"], 9)
        again, warm = solver.solve_auto_layout(doc, prior=report)
        self.assertEqual(author, again)
        self.assertGreater(warm["cache_hits"], 0)
        self.assertEqual(report["measured"], warm["measured"] + warm["cache_hits"])
        self.assertEqual([p["metrics"] for p in report["pages"]], [p["metrics"] for p in warm["pages"]])

    def test_owner_fallback_is_renderer_specific_and_ambiguity_does_not_create_evidence(self):
        bridge, chart = _bridge_page("a")["blocks"][1]["items"]
        step_error = {"code": "waterfall_capacity"}
        self.assertEqual(solver._width_pressure(step_error, [bridge, chart]), "focal")
        self.assertIsNone(solver._width_pressure(step_error, [chart]))
        self.assertEqual(solver._width_pressure({"code": "chart_label_capacity"}, [bridge, chart]), "ambiguous")
        chart["asset"] = "chart.waterfall"  # Legacy category renderers do not call the stepped renderer.
        self.assertEqual(solver._width_pressure(step_error, [bridge, chart]), "focal")
        figure = dict(chart, block="annotated_figure",
                      figure=dict(type="chart", asset="waterfall", data={"steps": bridge["steps"]}))
        self.assertEqual(solver._width_pressure(step_error, [bridge, figure]), "ambiguous")
        external = dict(step_error, diagnostic={"node_id": "outside", "chart_asset": "chart.waterfall"})
        self.assertIsNone(solver._width_pressure(external, [bridge, chart]))
        original = TemplateInputError("chart legend exceeds width")
        detail = original.diagnostic = dict(node_id="inside-label", code="label", reason=str(original))
        with patch("presentation_chart_assets.render_chart_asset", side_effect=original):
            with self.assertRaises(TemplateInputError) as caught:
                chart_fragment(None, chart)
        self.assertIs(caught.exception.diagnostic, detail)

    def test_unconfirmed_or_unrelated_interiors_cannot_trigger_the_probe(self):
        variants, plan = _failed_splits()
        ts = plan["trials"]
        for i, role in ((1, "a-track"), (3, "a-context")):
            ts[i].update(code="insufficient_space", diagnostic={"node_id": role})
        for j, weights in enumerate(([47, 53], [46, 54])):
            ts.append(dict(ts[1], index=8 + j, candidate={"block": "split", "ratios": weights},
                           width_refinement={"kind": "bracket", "from_indices": [1, 3]}))
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])
        ts[-1]["diagnostic"] = ts[3]["diagnostic"]
        (proposal,) = solver._gutter_refinements(variants, plan)
        self.assertEqual(proposal[0][0]["ratios"], [13, 15])
        ts.reverse()
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [proposal])
        ts[0]["width_refinement"]["from_indices"] = [3, 5]
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])

    def test_edge_needs_measured_improvement_and_all_existing_solutions_take_priority(self):
        variants, plan = _failed_splits()
        for i in (4, 6):
            plan["trials"][i].update(code="incomplete_copy", layer="visibility", metrics=dict(
                missing_fields=["a-context.title"], ellipsis=["a-context--label"], rendered_svg_chars=150))
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])
        plan["trials"][6]["metrics"]["rendered_svg_chars"] += 1
        (row,) = solver._gutter_refinements(variants, plan)
        self.assertEqual(row[1], dict(kind="gutter_copy", from_indices=[4, 6], role="context"))
        for guard in ({"valid": True}, {"valid": True, "adaptive_chart_height": {"charts": [1]}},
                      {"layer": "evidence"}, {"layer": "contract"}, {"code": "non_native"},
                      {"code": "unmeasured"}, {"additional_blockers": [{"code": "copy_budget"}]}):
            rejected = deepcopy(plan)
            rejected["trials"][0].update(guard)
            self.assertEqual(list(solver._gutter_refinements(variants, rejected)), [], guard)
        plan["copy_floor"]["minimum_excess"] = 1
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])

    def test_only_height_demand_from_the_same_child_counts(self):
        variants, plan = _failed_splits()
        for i in (4, 6):
            solver._failure(plan["trials"][i], "a-context (chevron_flow): insufficient space for steps, need 336px height", "expand")
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])
        plan["trials"][4]["reason"] = "other (chevron_flow): insufficient space for steps, need 420px height"
        self.assertEqual(list(solver._gutter_refinements(variants, plan)), [])
        plan["trials"][4]["reason"] = "a-context (chevron_flow): insufficient space for steps, need 420px height"
        (row,) = solver._gutter_refinements(variants, plan)
        self.assertEqual(row[1]["kind"], "gutter_height")
        self.assertEqual(row[0][0]["ratios"], [2, 1])

    def test_only_known_unsupported_chart_contracts_are_reclassified(self):
        for reason in (
            "chart reference_lines[0]: unsupported reference line target on chart.pie; select a chart with a matching value axis",
            "chart reference_lines[2]: unsupported reference line outside the plotted axis",
            "chart reference_lines: unsupported reference line on this chart; select a value axis",
            "chart reference_lines: unsupported reference line on cumulative waterfall steps; select a series-based chart",
            "chart options.formulas: unsupported placement; submit formulas in chart data",
            "chart options.reference_lines: unsupported placement; submit reference_lines in chart data",
            "chart formulas: unsupported for cumulative waterfall steps; select a series-based chart",
        ):
            trial = {}
            solver._failure(trial, reason, "render_validation")
            self.assertEqual((trial["code"], trial["layer"], trial["reason"]), ("invalid_contract", "contract", reason))
        for reason, code in (("chart options.name: unsupported placement", "unmeasured"),
                             ("chart reference_lines[x]: unsupported reference line", "unmeasured"),
                             ("chart reference_lines[1]: cannot fit labels", "insufficient_space"),
                             ("chart legend exceeds width", "chart_label_capacity")):
            trial = {}
            solver._failure(trial, reason, "render_validation")
            self.assertEqual(trial["code"], code)
