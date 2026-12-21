"""A single native table can use spare height without moving either visual."""
from copy import deepcopy
import hashlib
import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from test_auto_layout_mixed_capacity import _group, _members, _sample
import presentation_auto_layout as solver
import presentation_table_expansion as expansion


def _left_stack():
    return _sample("composition_bar", "frequency-polygons", "DCT", "T",
                   relation="summary_breakdown", rows=6, floor=.443)


class FixedSlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _left_stack()
        with patch.object(expansion, "_snapshot", wraps=expansion._snapshot) as snapshot, \
                patch.object(expansion, "_compare", wraps=expansion._compare) as compare:
            cls.author, cls.report = solver.solve_auto_layout(cls.doc)
        cls.before, cls.after = (call.args for call in snapshot.call_args_list)
        cls.comparison = compare.call_args.args

    def check_expansion(self, author, report):
        page, = report["pages"]
        note = page["table_expansion"]
        self.assertEqual(note["mode"], "fixed_slot")
        self.assertEqual(note["table_ids"], ["table"])
        self.assertEqual(note["preflights"], len(note["attempts"]))
        self.assertEqual(note["preflights"], report["expansion_preflights"])
        self.assertLessEqual(note["preflights"], 2)
        attempt = note["attempts"][note["selected"]]
        base, = (t for t in page["trials"] if t["index"] == note["base_trial_index"])
        self.assertEqual(page["choice"], base["candidate"])
        new, old = page["metrics"], base["metrics"]
        self.assertEqual(attempt["svg_sha256"], new["svg_sha256"])
        self.assertNotEqual(new["svg_sha256"], old["svg_sha256"])
        self.assertEqual(attempt["outcome"], "improved")
        self.assertEqual(attempt["heading_lines"], 1)
        for k in ("content_sha256", "other_elements_sha256", "cell_count", "heading_lines"):
            self.assertEqual(attempt[k], note[k])
        for k in ("slots", "item_shares", "focal_share", "rendered_svg_chars", "tail", "available_height_px"):
            self.assertEqual(old[k], new[k])
        for k in ("diagram", "plot"):
            self.assertEqual(old["inner_space"][k], new["inner_space"][k])
        self.assertFalse(set(new["review_codes"]) - set(old["review_codes"]))
        self.assertLess(new["inner_space"]["table"]["unused_fraction"],
                        old["inner_space"]["table"]["unused_fraction"])
        for model in ("geom3", "trained3", "trained10"):
            delta = new["visual_space"][model]["occupied_cells"] - old["visual_space"][model]["occupied_cells"]
            self.assertGreater(delta, 0)
            self.assertEqual(attempt["occupied_delta"][model], delta)

        def inspect(scene, svg, **_):
            table, = (e["table_payload"] for e in scene["elements"] if e["type"] == "table")
            cells = [cell for row in table["rows"] for cell in row]
            self.assertEqual(len(cells), note["cell_count"])
            self.assertTrue(all(c["font_size"] * .75 == 14 and len(c["paragraphs"]) == 1 for c in cells))
            return hashlib.sha256(svg.encode()).hexdigest()

        result, = solver.preflight_document(author, page_observer=inspect)["pages"]
        self.assertTrue(result["valid"])
        self.assertEqual(result["measurement"], new["svg_sha256"])
        return note

    def test_native_single_table_in_either_independent_column_replays_without_moving_stack(self):
        self.assertEqual(self.doc, _left_stack())
        note = self.check_expansion(self.author, self.report)
        self.assertEqual(note["selected"], 0)
        self.assertEqual(self.report["pages"][0]["choice"]["topology"], "l_left")
        actual = list(_members(deepcopy(_group(self.author))))
        self.assertEqual(actual[-1].pop("font_size"), 14/.75)
        self.assertEqual(actual[-1].pop("row_min_height"), 56)
        self.assertEqual(actual, _group(self.doc)["items"])
        warm, repeated = solver.solve_auto_layout(self.doc, prior=json.loads(json.dumps(self.report)))
        self.assertEqual(warm, self.author)
        self.assertEqual(repeated["pages"][0]["table_expansion"], note)
        self.assertEqual(repeated["pages"][0]["metrics"], self.report["pages"][0]["metrics"])
        right = _sample("interval_timeline", "ordered-column", "TCD", "T", relation="mechanism_rules",
                        rows=7, floor=.395, footer=True)
        author, report = solver.solve_auto_layout(right)
        self.assertEqual(report["pages"][0]["choice"]["topology"], "l_right")
        self.check_expansion(author, report)

    def test_rhythm_that_loses_occupancy_falls_back_to_natural_height_for_focal_and_peer_rows(self):
        for doc in (_sample("status_track", "treemap", "CDT", "D", relation="summary_breakdown", rows=5, footer=True),
                    _sample("maturity_ladder", "spine", "CDT", None, relation="parallel_compare", footer=True)):
            with self.subTest(relation=_group(doc)["relation"]):
                original = deepcopy(doc)
                author, report = solver.solve_auto_layout(doc)
                self.assertEqual(doc, original)
                note = self.check_expansion(author, report)
                self.assertEqual(note["selected"], 1)
                first, accepted = note["attempts"]
                self.assertEqual(first["outcome"], "no_visible_gain")
                self.assertLess(min(first["occupied_delta"].values()), 0)
                self.assertEqual(accepted["fields"], {"table": {"font_size": 14/.75}})
                self.assertNotIn("row_min_height", _group(author)["items"][-1])

    def test_locks_or_explicit_style_or_constraints_prevent_enlargement(self):
        locked = _left_stack()
        locked["locks"] = {"/brief/audience": locked["brief"]["audience"]}
        author, report = solver.solve_auto_layout(locked)
        note = report["pages"][0]["table_expansion"]
        self.assertEqual(note["skipped"], "locked_component")
        self.assertEqual(note["preflights"], 0)
        self.assertEqual(list(_members(_group(author))), _group(locked)["items"])
        paint, base, _ = self.before
        old = self.comparison[0]
        page = self.doc["pages"][0]
        self.assertTrue(expansion._eligible(page, 1, base, old, paint))
        for name in ("font_size", "column_constraints", "column_alignments", "table_style", "banded",
                     "highlight_column", "min_height", "row_min_height", "notes", "comparison_group_id"):
            group = deepcopy(base)
            group["items"][-1][name] = None
            self.assertFalse(expansion._eligible(page, 1, group, old, paint), name)
        themed = dict(paint, tokens=dict(paint["tokens"], theme_pack={"active": True}))
        self.assertFalse(expansion._eligible(page, 1, base, old, themed))

    def test_inadequate_internal_height_skips_both_candidates_without_rendering(self):
        paint, base, _ = self.before
        old = deepcopy(self.comparison[0])
        box = old["inner_space"]["table"]
        box["wrapper_xywh"][3] = box["child_xywh"][3] + 1
        box["unused_fraction"] = 1 / box["wrapper_xywh"][3]
        note = dict(attempts=[], preflights=0, selected=None)
        result = expansion.expand_table_text(self.doc["pages"][0], 1, base, old, paint,
                                             lambda _: self.fail("no room in the fixed slot"), note)
        self.assertIsNone(result)
        self.assertEqual(note["skipped"], "no_single_line_fit_within_budget")
        self.assertEqual(note["attempts"], [])

    def test_cell_style_non_table_artwork_chart_heading_and_layer_changes_are_rejected(self):
        old, new, before, _, _ = self.comparison
        for change in ("text", "fill", "value", "heading", "wrap", "diagram", "svg", "order"):
            with self.subTest(change=change):
                paint, group, size = deepcopy(self.after)
                elements = paint["scene"]["elements"]
                if change in {"text", "fill"}:
                    cell = next(e for e in elements if e["type"] == "table")["table_payload"]["rows"][-1][-1]
                    if change == "text":
                        cell["paragraphs"][0]["text"] = "不一致"
                    else:
                        cell["fill"] = "#001122"
                elif change == "value":
                    chart = next(e for e in elements if e["type"] == "chart")
                    chart["data"]["series"][0]["values"][0] += 1
                elif change == "heading":
                    next(e for e in elements if e["id"] == "table--heading")["frame"][1] += 1
                elif change == "wrap":
                    next(n for n in paint["layout"]["nodes"] if n["id"] == "table--heading")["line_count"] = 2
                elif change == "diagram":
                    next(e for e in elements if e["type"] == "canvas_svg")["frame"][0] += 1
                else:
                    svg = ET.fromstring(paint["svg"])
                    if change == "svg":
                        svg[0].set("opacity", ".8")
                    else:
                        svg.append(svg[0])
                        svg.remove(svg[0])
                    paint["svg"] = ET.tostring(svg, encoding="unicode")
                after = expansion._snapshot(paint, group, size)
                self.assertEqual(expansion._compare(old, new, before, after, {}), "changed_content_or_style")

    def test_no_regression_in_any_slot_or_measurement_is_traded_for_larger_text(self):
        for change in ("shift", "gap", "blank", "tail", "font", "warning", "model", "gain", "new_object"):
            old, new, before, after, _ = deepcopy(self.comparison)
            if change == "shift":
                new["slots"]["plot"][1] += .001
            elif change == "gap":
                new["inner_space"]["diagram"]["unused_fraction"] += .0001
            elif change == "blank":
                new["page_space"]["max_empty_rect"][3] += 1
            elif change == "tail":
                new["tail"] += .001
            elif change == "font":
                new["font_min_pt"] -= .01
            elif change == "warning":
                new["review_codes"].append("new_warning")
            elif change == "model":
                new["visual_space"]["model"] = "changed"
            elif change == "gain":
                new["visual_space"]["trained10"]["occupied_cells"] = old["visual_space"]["trained10"]["occupied_cells"]
            else:
                after["warnings"][("measurement_incomplete", "review", ("table",))] += 1
            self.assertNotEqual(expansion._compare(old, new, before, after, {}), "improved", change)


if __name__ == "__main__":
    unittest.main()
