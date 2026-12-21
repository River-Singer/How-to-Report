"""Final-split budgets and equal-area chart invariants in the normal solver."""
from copy import deepcopy
import hashlib
import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from test_auto_layout_stack_reflow import _group, _pair
import presentation_auto_layout as solver
import presentation_chart_expansion as expansion


def _intent(kind, chart, relation, *, reverse=True, focal=False):
    doc = _pair(kind, chart, diagram_is_focal=focal, reverse=reverse)
    _group(doc)["relation"] = relation
    _group(doc).pop("quality_gates")
    return doc


def _capture(doc):
    original = deepcopy(doc)
    with patch.object(expansion, "_snapshot", wraps=expansion._snapshot) as snapshot, \
            patch.object(expansion, "_compare", wraps=expansion._compare) as compare, \
            patch.object(solver, "preflight_document", wraps=solver.preflight_document) as preflight:
        author, report = solver.solve_auto_layout(doc)
    return dict(doc=doc, original=original, author=author, report=report, calls=preflight.call_count,
                comparison=compare.call_args.args, paint=[c.args for c in snapshot.call_args_list])


class EndExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.end = _capture(_intent("causal_loop", "gridplot", "overview_detail"))
        cls.tiles = _capture(_intent("raci_matrix", "equalised-cartogram", "mechanism_rules",
                                     reverse=False, focal=True))

    def test_measured_winners_preserve_payload_and_replay_without_extra_trials(self):
        for case in (self.end, self.tiles):
            doc, author, report = case["doc"], case["author"], case["report"]
            self.assertEqual(doc, case["original"])
            plan = report["pages"][0]
            note = plan["chart_expansion"]
            self.assertEqual(note["preflights"], 1)
            self.assertEqual(case["calls"], report["measured"] + report["expansion_preflights"] + 1)
            base = next(t for t in plan["trials"] if t["index"] == note["base_trial_index"])
            self.assertEqual(plan["choice"], base["candidate"])
            self.assertEqual(plan["transforms"], base["transforms"])
            attempt = note["attempts"][note["selected"]]
            self.assertEqual(attempt["outcome"], "improved")
            self.assertGreater(min(attempt["occupied_delta"].values()), 0)
            self.assertGreater(attempt["mark_span_gain_px"]["series"], 1)
            old, new = base["metrics"], plan["metrics"]
            self.assertLess(new["loss"][1], old["loss"][1])
            self.assertLessEqual(new["loss"][0], old["loss"][0])
            for field in ("font_min_pt", "body_min_pt", "focal_share", "rendered_svg_chars"):
                self.assertEqual(new[field], old[field])
            self.assertFalse(new["missing_fields"] or new["ellipsis"] or new["conflicts"])
            self.assertLessEqual(set(new["review_codes"]), set(old["review_codes"]))
            restored = json.loads(json.dumps(author, allow_nan=False))
            items = deepcopy(_group(restored)["items"])
            chart = next(c for c in items if c["id"] == "series")
            self.assertEqual(chart.pop("aspect_ratio"), attempt["aspect_ratios"]["series"])
            self.assertEqual(items, _group(doc)["items"])
            replay = solver.preflight_document(restored, collect_all_errors=True,
                                               page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())
            self.assertEqual(replay["pages"][0]["measurement"], new["svg_sha256"])
            warm, again = solver.solve_auto_layout(doc, prior=report)
            self.assertEqual(author, warm)
            self.assertEqual(note, again["pages"][0]["chart_expansion"])

    def test_final_chart_claims_only_the_verified_share_of_the_tail(self):
        old, new, _, _, attempt = self.end["comparison"]
        note = self.end["report"]["pages"][0]["chart_expansion"]
        budget = note["terminal_budget"]
        self.assertLess(note["charts"]["series"]["inner_spare_px"], 12)
        self.assertEqual(budget["reserve_px"], 40.)
        limit = budget["unused_fraction"] / (1/budget["peer_height_px"] - 1/budget["available_height_px"])
        self.assertAlmostEqual(budget["growth_limit_px"], min(limit, budget["spare_px"]))
        self.assertGreater(attempt["row_gain_px"], 0)
        self.assertLessEqual(attempt["row_gain_px"], budget["growth_limit_px"])
        self.assertLess(new["page_space"]["whitespace_ratio"], old["page_space"]["whitespace_ratio"])
        self.assertLess(new["tail"], old["tail"])
        self.assertGreaterEqual(new["available_height_px"] - new["slots"]["series"][3], 40.)

    def test_inconsistent_or_nonterminal_geometry_proves_no_extra_room(self):
        old, _, before, _, _ = self.end["comparison"]
        original = self.end["doc"]["pages"][0]
        for change in ("last", "header", "justify", "bounds", "sequence", "slots", "padding", "measure",
                       "missing", "partial", "tail", "inner"):
            with self.subTest(change=change):
                page, base, measured = deepcopy((original, before, old))
                layout = base["layout"]
                root = layout["nodes"][0]
                if change == "last":
                    page["blocks"].append(dict(block="badge_row", id="more"))
                elif change == "header":
                    page["blocks"][0]["block"] = "source_footer"
                elif change == "justify":
                    page["justify"] = "space-between"
                elif change == "bounds":
                    layout["bounds"][3] -= 5
                elif change == "sequence":
                    layout["nodes"].append(dict(id="unknown", parent_id=root["id"]))
                elif change == "slots":
                    measured["slots"]["series"] = [1, 2, 3, 4]
                elif change == "padding":
                    root["effective_padding"][-1] += 40
                elif change == "measure":
                    root["minimum_height"] = float("nan")
                elif change == "missing":
                    base.pop("layout")
                elif change == "partial":
                    measured["page_space"]["status"] = "not_assessable"
                elif change == "tail":
                    measured["tail"] = 0
                else:
                    measured["inner_space"]["series"]["status"] = "not_assessable"
                self.assertIsNone(expansion._end_budget(page, 1, base, measured, 24.))
        themed = deepcopy(before)
        root = themed["layout"]["nodes"][0]
        root["effective_padding"][-1] += 60
        root["minimum_height"] += 60
        budget = expansion._end_budget(original, 1, themed, old, 24.)
        self.assertIsNotNone(budget)
        self.assertEqual((budget or {})["reserve_px"], 88.)

    def test_existing_aligned_winner_remains_the_incumbent(self):
        doc = _intent("fishbone_cause", "paired-bar", "cause_effect", focal=True)
        with patch.object(expansion, "_end_budget", return_value=None):
            original, base = solver.solve_auto_layout(doc)
        author, report = solver.solve_auto_layout(doc)
        note = report["pages"][0]["chart_expansion"]
        self.assertEqual(note["terminal_budget"]["skipped"], "preserve_aligned_winner")
        self.assertEqual(note["attempts"], base["pages"][0]["chart_expansion"]["attempts"])
        self.assertEqual(note["preflights"], 1)
        self.assertEqual(original, author)
        self.assertEqual(report["pages"][0]["metrics"], base["pages"][0]["metrics"])

    def test_growth_estimate_alone_cannot_authorize_a_worse_or_unmeasured_render(self):
        page = self.end["doc"]["pages"][0]
        old, new, _, _, _ = self.end["comparison"]
        (paint, group, _), (replay, _, _) = self.end["paint"]
        for change in ("safe_bottom", "whitespace", "loss", "occupancy", "unverified"):
            with self.subTest(change=change):
                measured, result = deepcopy((new, replay))
                if change == "safe_bottom":
                    result["layout"]["nodes"][0]["effective_padding"][-1] += 1
                elif change == "whitespace":
                    measured["page_space"]["whitespace_ratio"] = old["page_space"]["whitespace_ratio"]
                elif change == "loss":
                    measured["loss"][1] = old["loss"][1]
                elif change == "occupancy":
                    measured["visual_space"]["geom3"]["occupied_cells"] = old["visual_space"]["geom3"]["occupied_cells"]
                else:
                    measured["page_space"]["status"] = "not_assessable"
                note: dict = dict(attempts=[], selected=None, preflights=0)
                improved = expansion.expand_chart_height(
                    page, 1, group, old, paint, lambda _: (dict(valid=True, metrics=measured), result), note)
                self.assertIsNone(improved)
                self.assertEqual(note["preflights"], 1)
                self.assertNotEqual(note["attempts"][0]["outcome"], "improved")

    def test_tile_growth_is_uniform_and_reclaims_only_inner_space(self):
        old, new, before, after, attempt = self.tiles["comparison"]
        self.assertEqual(old["slots"], new["slots"])
        self.assertEqual(old["page_space"], new["page_space"])
        self.assertLess(new["inner_space"]["series"]["unused_fraction"], .001)
        proof = attempt["tile_growth"]
        self.assertEqual(proof["count"], 4)
        for record in (before, after):
            self.assertEqual(record["plots"]["series"]["tiles"]["grid_sha256"], proof["grid_sha256"])
        self.assertGreater(proof["side_after_px"], proof["side_before_px"])
        self.assertAlmostEqual(proof["side_after_px"] - proof["side_before_px"],
                               proof["pitch_after_px"] - proof["pitch_before_px"], places=5)

    def test_changes_to_grid_order_labels_placement_style_or_data_cannot_pass(self):
        old, new, before, _, attempt = self.tiles["comparison"]
        for change in ("moved", "swapped", "label", "extra", "non_square", "colour", "font", "offset",
                       "opacity", "data", "distance", "order"):
            with self.subTest(change=change):
                paint, group, targets = deepcopy(self.tiles["paint"][-1])
                svg = ET.fromstring(paint["svg"])
                node = svg.find(".//*[@id='series--inner']")
                self.assertIsNotNone(node)
                if node is None:
                    continue
                if change == "moved":
                    for n in node[:2]:
                        n.set("x", str(float(n.attrib["x"]) + 5))
                elif change == "swapped":
                    for i in (0, 1):
                        x0, x1 = node[i].attrib["x"], node[i+2].attrib["x"]
                        node[i].set("x", x1)
                        node[i+2].set("x", x0)
                elif change == "label":
                    node[1].text = node[3].text
                elif change == "extra":
                    node.append(deepcopy(node[-1]))
                elif change == "non_square":
                    node[0].set("height", "90")
                elif change == "colour":
                    node[0].set("fill", node[2].attrib["fill"])
                elif change == "font":
                    node[1].set("font-size", "15")
                elif change == "offset":
                    node[3].set("y", str(float(node[3].attrib["y"]) - 1))
                elif change == "opacity":
                    node[0].set("opacity", "0")
                elif change == "data":
                    chart, = (e for e in paint["scene"]["elements"] if e["type"] == "chart")
                    chart["data"]["regions"][0]["value"] += 1
                elif change == "distance":
                    for n in node[-4:]:
                        n.set("y", str(float(n.attrib["y"]) + 8))
                else:
                    node[:4] = [*node[2:4], *node[:2]]
                paint["svg"] = ET.tostring(svg, encoding="unicode")
                after = expansion._snapshot(paint, group, targets)
                self.assertNotEqual(expansion._compare(old, new, before, after, deepcopy(attempt)), "improved")

    def test_only_plain_unlocked_equal_area_tiles_can_be_selected(self):
        first, chart = _group(self.tiles["doc"])["items"]
        self.assertEqual(expansion._targets({}, [first, chart]), {"series"})
        duplicate = deepcopy(chart["data"])
        duplicate["regions"][1]["label"] = duplicate["regions"][0]["label"]
        for attrs in (dict(asset="chart.scaled-cartogram"), dict(asset="chart.choropleth"),
                      dict(asset="chart.flow-map"), dict(asset="chart.line"), dict(heading="地区"),
                      dict(data=duplicate), dict(options={"legend_position": "right"}),
                      dict(data={**chart["data"], "annotations": []}), dict(options={"note": "保留说明"}),
                      dict(min_height=140), dict(aspect_ratio=1.75), dict(series_consistency=True)):
            self.assertFalse(expansion._targets({}, [first, dict(chart, **attrs)]))
        self.assertFalse(expansion._targets({}, [dict(chart, id="other"), chart]))


if __name__ == "__main__":
    unittest.main()
