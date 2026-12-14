"""Height proposals cannot change the chosen split, its data, or its gates."""
import hashlib
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_auto_layout as solver
import presentation_chart_expansion as expansion
from test_auto_layout_solver import _document, _page


def _intent():
    page = _page("volumes")
    page["blocks"][0].pop("kicker")
    chart = dict(id="s", block="ft_chart", focus_role="context", asset="chart.ordered-bar",
                 heading="分区记录", focus_tag="抽查",
                 data=dict(categories=list("甲乙丙丁戊"),
                           series=[dict(name="件数", values=[25, 40, 30, 55, {"ref": "qty"}])]))
    # The companion lives in a colliding textual prefix, not in the chart.
    other = dict(deepcopy(solver.UI_BLOCKS["risk_heatmap"]["example"]), id="s--detail", focus_role="focal")
    page["blocks"][1]["items"] = [chart, other]
    return dict(_document(page), facts={"qty": {"value": 44}})


class ChartExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = _intent()
        with patch.object(expansion, "_compare", wraps=expansion._compare) as compare, \
                patch.object(expansion, "_snapshot", wraps=expansion._snapshot) as snapshots, \
                patch.object(solver, "preflight_document", wraps=solver.preflight_document) as preflight:
            cls.author, cls.report = solver.solve_auto_layout(doc)
        cls.intent, cls.plan, cls.calls = doc, cls.report["pages"][0], preflight.call_count
        cls.comparison = compare.call_args.args
        cls.paint_args = snapshots.call_args.args

    def test_fixed_split_replay_and_warm_prior(self):
        plan, doc = self.plan, self.intent
        self.assertEqual(doc, _intent())
        note = plan["chart_expansion"]
        base, = (t for t in plan["trials"] if t["index"] == note["base_trial_index"])
        chosen = note["attempts"][note["selected"]]
        self.assertEqual(chosen["outcome"], "improved")
        self.assertEqual(chosen["svg_sha256"], plan["metrics"]["svg_sha256"])
        self.assertNotEqual(chosen["svg_sha256"], base["metrics"]["svg_sha256"])
        self.assertEqual((plan["choice"], plan["transforms"]), (base["candidate"], base["transforms"]))
        self.assertEqual(note["preflights"], len(note["attempts"]))
        self.assertEqual(self.calls, self.report["measured"] + self.report["expansion_preflights"] + 1)
        self.assertEqual(self.report["measured"], len(plan["trials"]))
        self.assertEqual(self.report, json.loads(json.dumps(self.report, allow_nan=False)))
        self.assertGreater(min(chosen["occupied_delta"].values()), 0)
        self.assertGreater(chosen["mark_span_gain_px"]["s"], 1)
        self.assertEqual(base["metrics"]["slots"], plan["metrics"]["slots"])
        materialized = deepcopy(self.author)
        pair = materialized["pages"][0]["blocks"][1]
        ratio = pair["items"][0].pop("aspect_ratio")
        self.assertEqual(ratio, chosen["aspect_ratios"]["s"])
        self.assertGreaterEqual(ratio, 4/3)
        self.assertEqual(pair["items"], doc["pages"][0]["blocks"][1]["items"])
        self.assertEqual(materialized["facts"], doc["facts"])
        again, warm = solver.solve_auto_layout(doc, prior=self.report)
        self.assertEqual(again, self.author)
        self.assertEqual(warm["pages"][0]["chart_expansion"], note)
        self.assertEqual(warm["pages"][0]["metrics"], plan["metrics"])
        self.assertEqual(warm["measured"] + warm["cache_hits"], self.report["measured"])
        for author, expected in ((self.author, chosen), (materialized, base["metrics"])):
            result = solver.preflight_document(
                author, page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())
            self.assertEqual(result["pages"][0]["measurement"], expected["svg_sha256"])

    def test_bounded_reserve_and_unavailable_tail(self):
        page = self.intent["pages"][0]
        before = dict(frames={"volumes-header": [0, 30, 1000, 90], "volumes-pair": [0, 150, 1000, 300]},
                      plots={"s": dict(frame=[0, 0, 600, 200], gap=25, span=160)})
        def heights():
            rows = expansion._proposals(page, 1, before, {"available_height_px": 420}, {})
            return [round(600 / r["aspect_ratios"]["s"], 2) for r in rows]

        self.assertEqual(heights(), [224.99, 269.99, 314.99])
        page = deepcopy(page)
        page["blocks"].insert(-1, dict(id="extra", block="badge_row"))
        self.assertEqual(heights(), [224.99])
        before["plots"]["s"]["gap"] = 11.
        self.assertEqual(heights(), [])

    def test_only_unlocked_ordinal_charts(self):
        chart = self.intent["pages"][0]["blocks"][1]["items"][0]
        self.assertEqual(expansion._targets({}, [chart]), {"s"})
        for attrs in (dict(aspect_ratio=1.75), dict(min_height=1), dict(grow=1), dict(_slot_width=600),
                      dict(asset="chart.slope"), dict(asset="chart.choropleth"), dict(asset="chart.unknown"),
                      dict(data={"reference_lines": [{"kind": "linear_trend"}]}),
                      dict(data={"annotations": [{"type": "cagr"}]})):
            self.assertFalse(expansion._targets({}, [dict(chart, **attrs)]))
        for page in (dict(comparison_group_id="annual"), dict(series_consistency=True)):
            self.assertFalse(expansion._targets(page, [chart]))
        raw = _intent()
        raw["pages"][0]["blocks"][1]["items"][0]["aspect_ratio"] = 1.75
        with self.assertRaisesRegex(solver.AutoLayoutError, "aspect_ratio"):
            solver.solve_auto_layout(raw)

    def test_incomparable_or_worse_measurements_never_win(self):
        for change in ("partial", "unknown", "model", "grid", "blank", "tail", "occupied", "flat", "font",
                       "new_object", "smaller", "mark", "loss", "duplicate"):
            with self.subTest(change=change):
                old, new, before, after, trial = deepcopy(self.comparison)
                space = new["visual_space"]
                ref = old["visual_space"]["trained10"]
                if change == "partial":
                    space["status"] = "partial"
                elif change == "unknown":
                    space["unknown"] = {"image": 1}
                elif change == "model":
                    space["model"] += "-other"
                elif change == "grid":
                    space["grid"][0] += 1
                elif change == "blank":
                    space["trained10"]["blank_cells"] = ref["blank_cells"] + 1
                elif change == "tail":
                    space["trained10"]["bottom_rows"] = ref["bottom_rows"] + 1
                elif change in {"occupied", "flat"}:
                    space["trained10"]["occupied_cells"] = ref["occupied_cells"] - int(change == "occupied")
                elif change == "font":
                    new["font_min_pt"] -= .01
                elif change in {"new_object", "duplicate"}:
                    code, severity, ids = next(iter(before["warnings"]))
                    after["warnings"][code, severity, ids if change == "duplicate" else ("other",)] += 1
                elif change == "smaller":
                    after["inner"]["s--detail"][2] -= .1
                elif change == "mark":
                    after["plots"]["s"]["span"] = before["plots"]["s"]["span"]
                else:
                    new["loss"][1] = old["loss"][1] + .01
                self.assertNotEqual(expansion._compare(old, new, before, after, trial), "improved")

    def test_identity_includes_axis_order_styles_values_and_companion_artwork(self):
        expected = expansion._snapshot(*self.paint_args)["signature"]
        for change in ("style", "order", "data", "canvas"):
            paint, group, targets = deepcopy(self.paint_args)
            if change == "data":
                chart, = (c for c in paint["scene"]["elements"] if c["type"] == "chart")
                chart["data"]["series"][0]["values"][0] += 1
            elif change == "canvas":
                paint["canvases"][0]["sha256"] = "0" * 64
            else:
                tree = ET.fromstring(paint["svg"])
                axis = list(tree.find(".//*[@id='s--chart']").iterfind("{*}text"))
                if change == "style":
                    axis[0].set("font-size", "17")
                else:
                    axis[0].text, axis[1].text = axis[1].text, axis[0].text
                paint["svg"] = ET.tostring(tree, encoding="unicode")
            self.assertNotEqual(expansion._snapshot(paint, group, targets)["signature"], expected)

    def test_optional_failure_restores_base_but_environment_change_still_fails(self):
        preflight = solver.preflight_document

        def rerender(doc, **kwargs):
            chart = doc["pages"][0]["blocks"][1]["items"][0]
            changing = "page_ids" in kwargs and "aspect_ratio" in chart
            if changing and mode == "error":
                raise RuntimeError("isolated proposal fault")
            result = preflight(doc, **kwargs)
            if changing and mode == "identity":
                result["tokens_sha256"] = "0" * 64
            if mode == "final" and "page_ids" not in kwargs:
                result["pages"][0]["measurement"] = "0" * 64
            return result

        with patch.object(solver, "preflight_document", side_effect=rerender):
            mode = "error"
            author, report = solver.solve_auto_layout(self.intent)
            plan = report["pages"][0]
            note = plan["chart_expansion"]
            self.assertEqual(note["error"], "RuntimeError")
            self.assertIsNone(note["selected"])
            self.assertEqual(plan["metrics"], self.comparison[0])
            self.assertNotIn("aspect_ratio", author["pages"][0]["blocks"][1]["items"][0])
            for mode, reason in (("identity", "tokens changed"), ("final", "rendered content changed")):
                with self.assertRaisesRegex(solver.AutoLayoutError, reason):
                    solver.solve_auto_layout(self.intent)
