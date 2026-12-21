"""Refine unsolved width intervals without changing the declared semantic pair."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver


def _intent(chart=False):
    kind = "data_lineage_flow" if chart else "org_chart"
    focal = deepcopy(solver.UI_BLOCKS[kind]["example"])
    assert isinstance(focal, dict)
    focal.update(id="unit", focus_role="focal", heading="核对")
    context = {"id": "unit--detail", "focus_role": "context", "heading": "服务运营"}
    if chart:
        context.update(block="ft_chart", asset="chart.paired-column", options={},
                       data={"categories": ["直营网点", "经销商网络", "线上服务", "渠道代理"],
                             "series": [{"name": "调研组1", "values": [75, 120, 90, 165]},
                                        {"name": "调研组2", "values": [105, 84, 135, 126]}]})
    else:
        context.update(block="evidence_table", columns=["区域", "件数", "已核", "待核"],
                       rows=[["海外", "198", "150", "48"], ["华东", "212", "177", "35"],
                             ["东南", "118", "116", "2"], ["西南", "271", "109", "162"]])
    blocks = [{"id": "head", "block": "slide_header", "title": "样本核查", "takeaway": "复核指标与记录"},
              {"id": "pair", "block": "auto_layout", "items": [focal, context]},
              {"id": "foot", "block": "source_footer", "text": "来源：合成样本"}]
    return {"schema_version": "0.1", "project_id": "width", "revision": 1, "brief": {"audience": "核验组"},
            "pages": [{"id": "check", "kind": "layout", "intent": "analysis", "notes": "复核", "blocks": blocks}]}


def _two_forms():
    group = _intent()["pages"][0]["blocks"][1]
    group["items"][1]["notes"] = ["复核范围"]
    variants = list(solver._alternatives(group, group))
    trials = []
    for index, (choice, *_) in enumerate(variants):
        t = dict(index=index, candidate=choice, valid=False)
        solver._failure(t, "unit (org_chart).title: needs more than 1 line(s) at 16px within 80px", "expand")
        trials.append(t)
    return variants, dict(trials=trials, first_feasible_at=None, copy_floor=dict(minimum_excess=0))


def _height():
    return dict(overflow_px=26., floor_px=140.,
                charts=[dict(id="plot", preferred_height_px=210., assigned_height_px=184.)],
                initial_diagnostic=dict(code="layout_overflow", axis="y", overflow_px=26.))


class AutoLayoutAdaptiveFitTests(unittest.TestCase):
    def test_paired_column_readouts_fit_the_regular_widths(self):
        # Category labels can now use multiple rows. Keep the former
        # narrow case to catch a regression back to unnecessary probes.
        doc = _intent(chart=True)
        # Keep the chart narrow even after content-sized lineage reflow.
        nodes = doc["pages"][0]["blocks"][1]["items"][0]["layers"][1]["nodes"]
        nodes[0]["label"] = "统一配额监控与预警及审批引擎"
        original = deepcopy(doc)
        author, cold = solver.solve_auto_layout(doc)
        self.assertEqual(doc, original)
        plan = cold["pages"][0]
        self.assertEqual(len(plan["trials"]), len(solver._CHOICES))
        self.assertTrue(any(t["valid"] and not solver._compressed(t) for t in plan["trials"]))
        self.assertEqual(cold["measured"], len(plan["trials"]))
        self.assertEqual(plan["metrics"]["missing_fields"], [])
        self.assertEqual(plan["metrics"]["conflicts"], [])
        self.assertLessEqual(plan["metrics"]["rendered_svg_chars"], 200)
        group = author["pages"][0]["blocks"][1]
        self.assertEqual(group["items"], original["pages"][0]["blocks"][1]["items"])
        self.assertEqual(plan["choice"]["ratios"], group["ratios"])
        again, warm = solver.solve_auto_layout(doc, prior=cold)
        self.assertEqual(again, author)
        self.assertEqual(warm["pages"][0]["metrics"], plan["metrics"])
        self.assertEqual(warm["measured"] + warm["cache_hits"], cold["measured"])

    def test_lineage_text_is_whole_before_width_refinement(self):
        for title in (None, "直营网点与经销商网络及线上服务和渠道代理调研对照"):
            with self.subTest(title=title):
                doc = _intent(chart=True)
                items = doc["pages"][0]["blocks"][1]["items"]
                if title:
                    items[1]["options"]["title"] = title
                original = deepcopy(doc)
                author, report = solver.solve_auto_layout(doc)
                self.assertEqual(doc, original)
                plan = report["pages"][0]
                self.assertEqual(len(plan["trials"]), len(solver._CHOICES))
                self.assertTrue(any(t["valid"] and not solver._compressed(t) for t in plan["trials"]))
                for key in ("missing_fields", "conflicts", "ellipsis"):
                    self.assertEqual(plan["metrics"][key], [])
                self.assertLessEqual(plan["metrics"]["rendered_svg_chars"], 200)
                note = plan["chart_expansion"]
                chosen = note["attempts"][note["selected"]]
                expected = deepcopy(items)
                expected[1]["aspect_ratio"] = chosen["aspect_ratios"][items[1]["id"]]
                self.assertEqual(author["pages"][0]["blocks"][1]["items"], expected)
                again, warm = solver.solve_auto_layout(doc, prior=report)
                self.assertEqual(again, author)
                self.assertEqual(warm["pages"][0]["metrics"], plan["metrics"])

    def test_real_narrow_interior_rechecks_each_trial_and_full_author(self):
        doc = _intent(chart=True)
        # A single-line plot title requires a wider slot even when the
        # shorter category labels can be staggered across several rows.
        chart = doc["pages"][0]["blocks"][1]["items"][1]
        chart["options"]["title"] = "直营网点与经销商网络及线上服务和渠道代理调研对照"
        # Content-sized lineage columns now fit the original example before
        # refinement. Lengthen the central label to keep a narrow bracket.
        lineage = doc["pages"][0]["blocks"][1]["items"][0]
        lineage["layers"][1]["nodes"][0]["label"] = "统一配额监控与预警及审批引擎"
        original = deepcopy(doc)
        author, cold = solver.solve_auto_layout(doc)
        self.assertEqual(doc, original)
        plan = cold["pages"][0]
        base = len(solver._CHOICES)
        self.assertTrue(all(not t["valid"] or solver._compressed(t) for t in plan["trials"][:base]))
        probes = plan["trials"][base:]
        self.assertLessEqual(len(probes), 4)
        # A failed interior probe cannot rule out neighboring points.
        self.assertFalse(probes[0]["valid"])
        self.assertTrue(any(t["valid"] for t in probes[1:]))
        for t in probes:
            self.assertEqual(t["width_refinement"]["kind"], "bracket")
            self.assertIsNone(t["predicted_fit"])
        self.assertEqual(plan["first_feasible_at"], next(i for i, t in enumerate(plan["trials"], 1) if t["valid"]))
        self.assertEqual(cold["measured"], len(plan["trials"]))
        self.assertEqual(cold, json.loads(json.dumps(cold, allow_nan=False)))
        group = author["pages"][0]["blocks"][1]
        self.assertEqual(group["items"], original["pages"][0]["blocks"][1]["items"])
        self.assertEqual(plan["choice"]["ratios"], group["ratios"])
        self.assertTrue(.60 < plan["metrics"]["focal_share"] < 2 / 3)
        self.assertEqual(plan["metrics"]["missing_fields"], [])
        self.assertEqual(plan["metrics"]["conflicts"], [])
        self.assertLessEqual(plan["metrics"]["rendered_svg_chars"], 200)
        again, warm = solver.solve_auto_layout(doc, prior=cold)
        self.assertEqual(again, author)
        self.assertEqual(warm["pages"][0]["metrics"], plan["metrics"])
        self.assertEqual(warm["measured"] + warm["cache_hits"], cold["measured"])

    def test_real_outer_edge_is_focal_only_and_reversible(self):
        doc = _intent()
        ratios = []
        for _ in range(2):
            author, report = solver.solve_auto_layout(doc)
            page = report["pages"][0]
            self.assertTrue(2 / 3 < page["metrics"]["focal_share"] <= .70)
            self.assertGreaterEqual(page["metrics"]["font_min_pt"], 9)
            self.assertEqual([t["width_refinement"]["kind"] for t in page["trials"][len(solver._CHOICES):]],
                             ["focal_edge", "focal_edge"])
            ratios.append(author["pages"][0]["blocks"][1]["ratios"])
            doc["pages"][0]["blocks"][1]["items"].reverse()
        self.assertEqual(ratios[0], ratios[1][::-1])

    def test_representation_identity_and_guards_survive_trial_reordering(self):
        variants, plan = _two_forms()
        self.assertEqual(len(variants), 2 * len(solver._CHOICES))
        plan["trials"].reverse()
        rows = list(solver._width_refinements(variants, plan))
        self.assertEqual(len(rows), 4)
        for (choice, draft, parsed, transforms, redundant), evidence in rows:
            for index in evidence["from_indices"]:
                _, src, resolved, edits, cards = variants[index]
                self.assertEqual((draft, parsed), (dict(src, **choice), dict(resolved, **choice)))
                self.assertEqual((transforms, redundant), (edits, cards))
        for guard in ("copy_floor", "already_valid", "contract", "evidence", "editability", "copy_budget"):
            test = deepcopy(plan)
            if guard == "copy_floor":
                test["copy_floor"]["minimum_excess"] = 1
            elif guard == "already_valid":
                test["first_feasible_at"] = 1
                test["trials"][0]["valid"] = True
            elif guard == "copy_budget":
                # Only one form made it to SVG, with an independent copy violation.
                test["trials"][0].update(metrics={}, additional_blockers=[{"code": guard}])
            else:
                test["trials"][0]["layer"] = guard
            self.assertEqual(list(solver._width_refinements(variants, test)), [], guard)

    def test_compressed_stack_does_not_hide_width_proposals(self):
        variants, plan = _two_forms()
        original = list(solver._width_refinements(variants, plan))
        plan["first_feasible_at"] = 1
        stack = plan["trials"][0]
        stack.update(valid=True, metrics=dict(adaptive_chart_height=_height()))
        self.assertEqual(list(solver._width_refinements(variants, plan)), original)
        stack.update(valid=False, code="copy_budget", layer="copy")
        plan["first_feasible_at"] = None
        self.assertEqual(list(solver._width_refinements(variants, plan)), original)

    def test_many_opposing_intervals_share_one_limit_per_representation(self):
        variants, plan = _two_forms()
        stride = len(solver._CHOICES)
        for offset in (0, stride):
            splits = [t for t in plan["trials"][offset:offset + stride] if t["candidate"].get("ratios")]
            splits.sort(key=lambda t: t["candidate"]["ratios"][0] / sum(t["candidate"]["ratios"]))
            for t in splits[1::2]:
                t["field_capacity"]["field"] = "unit--detail.title"
        rows = list(solver._width_refinements(variants, plan))
        self.assertEqual(len(rows), 8)
        for index in (0, 1):
            weights = [v[0]["ratios"] for v, e in rows if e["from_indices"][0] // stride == index]
            self.assertEqual(len({tuple(w) for w in weights}), 4)
            self.assertTrue(all(1 / 3 <= w[0] / sum(w) <= .70 for w in weights))
        plan["trials"].reverse()
        self.assertEqual(list(solver._width_refinements(variants, plan)), rows)

    def test_only_measured_height_changes_are_recorded_even_after_render_failure(self):
        layout = dict(adaptive_chart_height=_height())
        item = {}
        solver._assess(item, dict(valid=False, error="renderer closed", layout=layout,
                                  diagnostic=dict(stage="render_validation")))
        self.assertEqual(item["adaptive_chart_height"], _height())
        self.assertEqual(item["code"], "unmeasured")
        self.assertNotIn("metrics", item)
        chart = layout["adaptive_chart_height"]["charts"][0]
        chart["assigned_height_px"] = chart["preferred_height_px"]
        self.assertEqual(solver._height_measurement(layout), {})
        self.assertEqual(solver._height_measurement({}), {})
        self.assertEqual(item["adaptive_chart_height"], _height())

    def test_priority_precedes_loss_and_preserves_ties_within_stage(self):
        def trial(i, loss):
            return dict(index=i, redundant_cards=0,
                        metrics=dict(loss=[loss, loss, -.5], available_height_px=500.))

        regular, refined, compressed = trial(1, .4), trial(8, .1), trial(0, .01)
        refined["width_refinement"] = {"kind": "bracket"}
        compressed["metrics"]["adaptive_chart_height"] = _height()
        for row, stage, expected in [
            ([compressed, refined, regular], "base", regular),
            ([compressed, refined], "width_refinement", refined),
            ([compressed], "adaptive_chart_height", compressed),
        ]:
            winner, log = solver._select_trial(row)
            self.assertEqual(winner, expected)
            self.assertEqual(log["height_fallback"]["selected"], stage)
            self.assertEqual(log["equivalent_indices"], [expected["index"]])
        _, standard = solver._select_trial([regular])
        self.assertNotIn("height_fallback", standard)

    def test_transition_uses_unambiguous_ownership_even_with_prefix_ids(self):
        items = _intent()["pages"][0]["blocks"][1]["items"]
        lo = dict(index=1, code="slot_capacity", candidate=dict(ratios=[1, 1]), diagnostic=dict(node_id="unit"))
        hi = dict(index=2, code="incomplete_copy", candidate=dict(ratios=[4, 3]),
                  metrics=dict(ellipsis=["unit--detail--mark"]))
        self.assertIsNone(solver._width_pressure(lo, items))
        self.assertEqual(solver._width_pressure(hi, items), "context")
        rows = list(solver._width_steps([hi, lo], items))
        self.assertEqual([e["kind"] for _, e in rows], ["transition"])
        both = {**hi, "metrics": {"conflicts": [dict(ids=["unit#title", "unit--detail--mark"])]}}
        self.assertEqual(list(solver._width_steps([both, lo], items)), [])

    def test_chart_inside_figure_can_bound_a_diagram_only_if_owner_is_unique(self):
        diagram = dict(id="tree", block="process_flow", focus_role="focal")
        figure = dict(id="figure", block="annotated_figure", figure=dict(type="chart"), focus_role="context")
        lo = dict(index=2, code="slot_capacity", candidate=dict(ratios=[4, 3]),
                  reason="canvas_width must be positive", cache="verified_failure")
        hi = dict(index=4, code="insufficient_space", candidate=dict(ratios=[3, 2]),
                  stage="render_validation", reason="chart area too small")
        proposals = list(solver._width_steps([hi, lo], [diagram, figure]))
        self.assertEqual(len(proposals), 2)
        self.assertTrue(all(t["kind"] == "capacity_bracket" for _, t in proposals))
        capacity = {"code": "chart_label_capacity"}
        self.assertEqual(solver._width_pressure(capacity, [diagram, figure]), "context")
        self.assertEqual(solver._width_pressure(capacity, [dict(diagram, block="ft_chart"), figure]), "ambiguous")
        for alternate, lhs, rhs in [
            (dict(diagram, block="ft_chart"), lo, hi),
            (diagram, dict(lo, reason="container cannot contain its children"), hi),
            (diagram, lo, dict(hi, stage="expand")),
            (diagram, lo, dict(hi, reason="unknown element too small")),
        ]:
            self.assertEqual(list(solver._width_steps([lhs, rhs], [alternate, figure])), [])

    def test_cached_extra_failure_binds_to_candidate_and_rejects_token_changes(self):
        doc = _intent()
        base = len(solver._CHOICES)
        bracket = drift = False

        def fake(author, **_):
            group = author["pages"][0]["blocks"][1]
            extra = group.get("ratios") not in [c.get("ratios") for c in solver._CHOICES]
            owner = "unit--detail" if bracket and group.get("ratios") == [2, 1] else "unit"
            error = "canvas_width must be larger" if extra else (
                owner + ".label: needs more than 1 line(s) at 16px within 80px")
            return dict(tokens_sha256="drift" if drift and extra else "stable", source_bindings={},
                        pages=[dict(valid=False, error=error, diagnostic=dict(stage="layout"))])

        def rejected(prior=None):
            with self.assertRaises(solver.AutoLayoutError) as exc:
                solver.solve_auto_layout(doc, prior=prior)
            return exc.exception.report

        with patch.object(solver, "preflight_document", side_effect=fake):
            cold = rejected()
            self.assertEqual(cold["measured"], base + 2)
            self.assertEqual(rejected(cold)["cache_hits"], 2)
            with patch.object(solver, "_SESSION", b"different session"):
                external = rejected(cold)
            self.assertEqual((external["cache_hits"], external["deprioritized"], external["measured"]),
                             (0, 2, base + 2))
            # Same document and indices, but changed failure evidence and widths.
            bracket = True
            fresh = rejected(cold)
            self.assertEqual((fresh["cache_hits"], fresh["deprioritized"], fresh["measured"]), (0, 2, base + 4))
            failed = fresh["pages"][0]
            self.assertEqual(failed["failures"]["slot_capacity"], 4)
            self.assertIn("reflow_or_split_at_semantic_boundary", failed["next_actions"])
            drift = True
            self.assertIn("source or rendering tokens changed", rejected()["reason"])
