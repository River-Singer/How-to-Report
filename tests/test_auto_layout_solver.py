"""Bounded candidate selection via the real lowering, layout and SVG paths."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver
from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_preflight import preflight_document


def _page(name, schedule=False):
    context = {"id": name + "-context", "focus_role": "context"}
    if schedule:
        context.update(
            block="gantt_roadmap", start="2025-01-01", end="2025-06-30", status_date="2025-03-12",
            tasks=[dict(id=f"task{k}", name=label, group=f"第{k}批", owner="商店",
                        start=f"2025-0{k}-01", end=f"2025-0{k}-24")
                   for k, label in enumerate(["大仓盘点", "门店盘点", "库存复核", "盘点复核"], 1)],
        )
    else:
        context.update(block="chevron_flow", stages=[
            dict(title=label, subtitle=note) for label, note in zip(
                ["入库", "移库", "出库", "复核"],
                ["核对物料清单", "确认运输批次", "核对发运明细", "抽检到货记录"])])
    track = {"id": name + "-track", "block": "status_track", "focus_role": "focal",
             "items": [dict(label=t, note="待复核", status="risk" if k < 2 else "active")
                       for k, t in enumerate(["供应商", "出库单", "收货单", "库存数"])]}
    if schedule:
        track.update(summary={"value": "12项", "label": "核验范围"},
                     callout={"title": "抽检事项", "lines": ["复核发货单据"]})
    return {"id": name, "kind": "layout", "intent": "analysis", "notes": "抽检信息",
            "blocks": [{"id": name + "-header", "block": "slide_header", "kicker": "进度",
                        "title": "抽检范围", "takeaway": "仓库盘点仍需复核"},
                       {"id": name + "-pair", "block": "auto_layout", "items": [context, track]},
                       {"id": name + "-footer", "block": "source_footer", "text": "来源：抽检记录"}]}


def _document(*pages):
    return {"schema_version": "0.1", "project_id": "test", "revision": 1,
            "brief": {"audience": "生产部门", "fact_binding_policy": "strict"}, "pages": list(pages)}


class AutoLayoutSolverTests(unittest.TestCase):
    def test_pixel_equivalence_is_anchored_and_independent_of_trial_order(self):
        def trial(index, worst, total, share, height=500.):
            return dict(index=index, redundant_cards=0,
                        metrics=dict(loss=[worst, total, -share], available_height_px=height))

        # Candidates 1 and 2 each add 0.75px in the sum. Only the first lies
        # within one pixel of the minimum. Candidate 3 loses on its worst deficit.
        candidates = [trial(0, .2, .4, .30), trial(1, .2015, .4015, .35),
                      trial(2, .2018, .403, .40), trial(3, .203, .38, .50)]
        for order in (candidates, candidates[::-1]):
            best, info = solver._select_trial(order)
            self.assertEqual(best["index"], 1)
            self.assertEqual(info["equivalent_indices"], [0, 1])
            self.assertEqual(info["loss_tolerance"], .002)
        # With twice as much vertical space, the same fraction exceeds one pixel.
        best, _ = solver._select_trial([candidates[0], trial(1, .2015, .4015, .35, 1000.)])
        self.assertEqual(best["index"], 0)

    def test_kpi_text_size_cannot_bypass_computed_geometry(self):
        doc = _document(_page("a"))
        doc["pages"][0]["blocks"][1]["items"][0] = dict(
            solver.UI_BLOCKS["kpi_strip"]["example"], focus_role="context", value_size=20)
        with self.assertRaisesRegex(AutoLayoutError, "value_size") as exc:
            solve_auto_layout(doc)
        self.assertEqual(exc.exception.report["measured"], 0)

    def test_mixed_pages_choose_independently_and_keep_strict_bindings(self):
        ordinary = _page("single")
        del ordinary["blocks"][1]
        doc = _document(_page("a"), ordinary, _page("b", True))
        doc["facts"] = {"note": {"value": "签收待核"}, "batch": {"value": "验收范围"}}
        doc["pages"][0]["blocks"][1]["items"][1]["items"][0]["note"] = "{{fact:note}}"
        doc["pages"][2]["blocks"][1]["items"][1]["summary"]["label"] = {"ref": "batch"}
        doc["pages"][2]["blocks"][1]["items"][0]["tasks"][0]["tone"] = "neutral"
        doc["relations"] = [{"id": "edge", "from": "a", "to": "b", "type": "sequence"}]
        before = deepcopy(doc)
        seen = []

        def reversed_prior(block):
            seen.append(block["items"][1]["items"][0]["note"])
            return 1.0 if block.get("ratios") == [1, 2] else 0.0

        with patch.object(solver, "predict_composition_fit", side_effect=reversed_prior):
            author, report = solve_auto_layout(doc)
        self.assertEqual(before, doc)
        self.assertEqual(seen[0], "签收待核")
        self.assertEqual(report["measured"], 16)
        self.assertEqual(author["pages"][1], ordinary)
        self.assertEqual(author["relations"], doc["relations"])
        self.assertEqual(author["facts"], doc["facts"])
        self.assertEqual([p["choice"]["block"] for p in report["pages"]], ["stack", "split"])
        for p, plan in zip((0, 2), report["pages"]):
            self.assertFalse(plan["trials"][0]["valid"])  # prior cannot approve a failed trial
            self.assertEqual(plan["trials"][0]["candidate"]["ratios"], [1, 2])
            group = author["pages"][p]["blocks"][1]
            self.assertEqual(group["items"], doc["pages"][p]["blocks"][1]["items"])
            self.assertNotIn("orientation", group["items"][1])
            self.assertLessEqual(plan["metrics"]["rendered_svg_chars"], 200)
            self.assertGreaterEqual(plan["metrics"]["body_min_pt"], 12)
            self.assertGreaterEqual(plan["metrics"]["font_min_pt"], 9)
        self.assertTrue(preflight_document(author)["valid"])
        self.assertEqual(report, json.loads(json.dumps(report, allow_nan=False)))

    def test_no_geometry_in_semantic_interface(self):
        for field in ("canvas_width", "ratios", "gap", "orientation", "_slot_width", "x", "frame"):
            doc = _document(_page("a"))
            doc["pages"][0]["blocks"][1]["items"][0][field] = 1
            with self.subTest(field=field), self.assertRaisesRegex(AutoLayoutError, field):
                solve_auto_layout(doc)
        doc = _document(_page("a"))
        doc["pages"][0]["blocks"][1]["items"][1]["focus_role"] = "context"
        with self.assertRaisesRegex(AutoLayoutError, "focal"):
            solve_auto_layout(doc)

    def test_business_gap_and_matrix_coordinates_are_not_page_geometry(self):
        doc = _document(_page("a"))
        items = doc["pages"][0]["blocks"][1]["items"]
        for index, kind in enumerate(("bridge_gap", "quadrant_matrix")):
            spec = deepcopy(solver.UI_BLOCKS[kind]["example"])
            items[index] = dict(spec, focus_role=items[index]["focus_role"])
        self.assertEqual(solver._plans(doc), [(0, 1)])
        items[0]["gap"] = 42
        with self.assertRaisesRegex(AutoLayoutError, "gap"):
            solve_auto_layout(doc)

    def test_unverified_execution_stops_before_layout(self):
        doc = _document(_page("a"))
        doc["brief"]["execution_ledger_verified"] = False
        doc["pages"][0]["blocks"][1]["items"][1]["items"][0]["status"] = "done"
        with self.assertRaises(AutoLayoutError) as exc:
            solve_auto_layout(doc)
        self.assertEqual(exc.exception.report["layer"], "evidence")
        self.assertEqual(exc.exception.report["measured"], 0)

    def test_prior_remeasures_success_and_reopens_on_data_change(self):
        doc = _document(_page("a", True))
        author, cold = solve_auto_layout(doc)
        repeated, warm = solve_auto_layout(doc, prior=cold)
        self.assertEqual(author, repeated)
        self.assertGreater(warm["cache_hits"], 0)
        self.assertEqual(warm["cache_hits"] + warm["measured"], cold["measured"])
        self.assertGreaterEqual(warm["measured"], cold["pages"][0]["feasible_count"])
        # A new process has no proof key. A forged trial can affect order only.
        with patch.object(solver, "_SESSION", b"another session"):
            same, external = solve_auto_layout(doc, prior=cold)
        self.assertEqual(author, same)
        self.assertEqual(external["cache_hits"], 0)
        self.assertGreater(external["deprioritized"], 0)
        self.assertEqual(external["measured"], 8)
        doc["pages"][0]["blocks"][1]["items"][0]["tasks"][1]["name"] = "原料复核"
        changed, fresh = solve_auto_layout(doc, prior=cold)
        self.assertNotEqual(author, changed)
        self.assertEqual((fresh["cache_hits"], fresh["deprioritized"]), (0, 0))
        self.assertNotEqual(fresh["pages"][0]["metrics"]["svg_sha256"], cold["pages"][0]["metrics"]["svg_sha256"])

    def test_calendar_ticks_cannot_disappear_at_partial_month(self):
        doc = _document(_page("a", True))
        gantt = doc["pages"][0]["blocks"][1]["items"][0]
        gantt["end"] = "2025-06-01"  # one day cannot contain an entire month label
        gantt["tasks"][0]["name"] = "备用6月标签"
        with self.assertRaises(AutoLayoutError) as exc:
            solve_auto_layout(doc)
        plan = exc.exception.report["pages"][0]
        self.assertIsNone(plan["choice"])
        self.assertIn("incomplete_copy", plan["failures"])
        fields = [field for t in plan["trials"] for field in t.get("metrics", {}).get("missing_fields", [])]
        self.assertIn("calendar.ticks[5]", fields)

    def test_calendar_block_id_does_not_turn_task_labels_into_time_ticks(self):
        doc = _document(_page("inventory", True))
        doc["pages"][0]["blocks"][1]["items"][0]["id"] = "calendar"
        author, report = solve_auto_layout(doc)
        self.assertEqual(author["pages"][0]["blocks"][1]["items"][0]["id"], "calendar")
        self.assertEqual(report["pages"][0]["metrics"]["missing_fields"], [])

    def test_overlong_owner_cannot_poison_another_pages_candidates(self):
        doc = _document(_page("a", True), _page("b"))
        doc["pages"][0]["blocks"][1]["items"][0]["tasks"][0]["owner"] = "供应商仓储部门的配送服务监督责任单位" * 7
        with self.assertRaises(AutoLayoutError) as exc:
            solve_auto_layout(doc)
        bad, other = exc.exception.report["pages"]
        self.assertIsNone(bad["choice"])
        self.assertGreater(bad["copy_floor"]["minimum_excess"], 0)
        self.assertFalse(bad["copy_floor"]["rendered"])
        overlong = [t for t in bad["trials"] if t.get("code") == "field_too_long"]
        self.assertTrue(overlong)
        self.assertTrue(all(t["field_capacity"]["field"].endswith("tasks[0].owner") for t in overlong))
        self.assertTrue(all(t["layer"] == "copy" for t in overlong))
        self.assertIsNotNone(other["choice"])
        self.assertNotIn("tasks[0].owner", json.dumps(other))

    def test_rendered_copy_overflow_is_not_cured_by_losing_labels(self):
        doc = _document(_page("a"))
        left, right = doc["pages"][0]["blocks"][1]["items"]
        for stage in left["stages"]:
            stage["subtitle"] = "完成抽样后核验相关票据的准确性"
        for item in right["items"]:
            item["note"] = "核查入库记录的有效性"
            item["label"] += "待确认采购订单物料数量及单价"
        with self.assertRaises(AutoLayoutError) as exc:
            solve_auto_layout(doc)
        plan = exc.exception.report["pages"][0]
        self.assertIsNone(plan["choice"])
        self.assertIn("copy_budget", plan["failures"])
        self.assertIn("incomplete_copy", plan["failures"])
        self.assertTrue(all(not t["valid"] for t in plan["trials"]))

    def test_single_bullet_folds_only_when_every_label_survives(self):
        doc = _document(_page("a"))
        left, right = doc["pages"][0]["blocks"][1]["items"]
        for stage in left["stages"]:
            stage["items"] = [stage.pop("subtitle")]
        left["stages"][0].update(items=["{{fact:check}}"], tone="focus")
        right.update(block="kpi_strip", items=[
            dict(label=k, value=str(60 + i), unit="件") for i, k in enumerate(["总库", "门店", "供应商"])])
        doc["facts"] = {"check": {"value": "核对时间"}}
        unchanged = deepcopy(doc)
        author, report = solve_auto_layout(doc)
        self.assertEqual(doc, unchanged)
        plan = report["pages"][0]
        self.assertEqual(len(plan["trials"]), 16)
        self.assertTrue(any(t["valid"] and not t["transforms"] for t in plan["trials"]))
        self.assertEqual(plan["redundant_cards"], 0)
        self.assertEqual(len(plan["transforms"][0]["moves"]), len(left["stages"]))
        stages = author["pages"][0]["blocks"][1]["items"][0]["stages"]
        self.assertEqual(stages[0]["subtitle"], "{{fact:check}}")
        self.assertEqual(stages[0]["tone"], "focus")
        self.assertTrue(all("items" not in row for row in stages))
        doc["facts"]["check"]["value"] = "实施前逐项核对货物到库时间及运输凭证类别"
        full, rerun = solve_auto_layout(doc, prior=report)
        second = rerun["pages"][0]
        self.assertEqual(second["cache_hits"], 0)
        self.assertFalse(second["transforms"])
        self.assertEqual(full["pages"][0]["blocks"][1]["items"][0], left)
        self.assertTrue(any(t["transforms"] and t.get("code") == "incomplete_copy" for t in second["trials"]))

    def test_folding_excludes_rich_labels_and_explicit_stage_fields(self):
        raw = _page("a")["blocks"][1]
        for row in raw["items"][0]["stages"]:
            row["items"] = [row.pop("subtitle")]
        for extra in ({"badge": "01"}, {"icon": "info"}, {"metric": "5项"}, {"subtitle": "另行核对"},
                      {"items": ["甲", "乙"]}, {"items": ["  "]}, {"items": [{"text": "甲"}]}):
            with self.subTest(extra=extra):
                candidate = deepcopy(raw)
                candidate["items"][0]["stages"][1].update(extra)
                variants = list(solver._alternatives(candidate, candidate))
                self.assertEqual(len(variants), 8)
                self.assertTrue(all(not v[3] for v in variants))

    def test_calendar_focus_uses_resolved_inclusive_dates_without_claiming_progress(self):
        doc = _document(_page("a", True))
        gantt = doc["pages"][0]["blocks"][1]["items"][0]
        gantt["status_date"] = "{{fact:asof}}"
        doc["facts"] = {"asof": {"value": "2025-02-24"}}
        for day, target in [("2025-02-24", 1), ("2025-04-01", 3)]:
            doc["facts"]["asof"]["value"] = day
            before = deepcopy(doc)
            author, report = solve_auto_layout(doc)
            self.assertEqual(doc, before)
            actual = author["pages"][0]["blocks"][1]["items"][0]
            expected = deepcopy(gantt)
            expected["tasks"][target]["tone"] = "focus"
            self.assertEqual(actual, expected)
            change, = report["pages"][0]["transforms"]
            self.assertEqual(change["target"], f"tasks[{target}].tone")
            self.assertFalse(change["execution_inferred"])
            self.assertEqual(change["status_date"], day)

    def test_calendar_focus_abstains_from_ambiguous_or_explicit_encodings(self):
        sample = _page("a", True)["blocks"][1]["items"][0]
        for change in ({"tone": "neutral"}, {"progress": 0}, {"baseline_end": "2025-01-24"},
                       {"end": "2025-03-12"}, {"milestone": True, "date": "2025-03-12"}):
            with self.subTest(change=change):
                block = deepcopy(sample)
                block["tasks"][0].update(change)
                self.assertIsNone(solver._calendar_focus(block))
        sample["tasks"][2].update(milestone=True, date="2025-03-12")
        self.assertIsNone(solver._calendar_focus(sample))
        del sample["status_date"]
        self.assertIsNone(solver._calendar_focus(sample))


if __name__ == "__main__":
    unittest.main()
