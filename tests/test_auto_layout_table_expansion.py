"""Larger three-column text must survive the native table and final render."""
from copy import deepcopy
import hashlib
import json
import unittest
from unittest.mock import patch

from test_auto_layout_three_width import _doc, _block
import presentation_auto_layout as solver
import presentation_table_expansion as expansion


def _intent(rows=4, asset="ordered-bar", *, footer=False):
    doc = _doc(rows=rows, relation="overview_detail")
    if not footer:
        doc["pages"][0]["blocks"].pop()
    group = _block(doc)
    if asset:
        group["items"][1] = dict(id="case1", block="ft_chart", focus_role="focal", asset="chart." + asset,
                                 data=dict(categories=list("ABCD"),
                                           series=[dict(name="Observed", values=[25, 40, 30, 55])]))
    else:
        group["relation"] = "parallel_compare"
        for item in group["items"]:
            item.pop("focus_role")
    return doc


class TableExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _intent()
        with patch.object(expansion, "_compare", wraps=expansion._compare) as compare, \
                patch.object(expansion, "_snapshot", wraps=expansion._snapshot) as snapshot, \
                patch.object(solver, "preflight_document", wraps=solver.preflight_document) as measure:
            cls.author, cls.report = solver.solve_auto_layout(cls.doc)
        cls.calls = measure.call_count
        cls.comparison = compare.call_args.args
        cls.renders = [call.args for call in snapshot.call_args_list]

    def check_result(self, doc, author, report):
        page = report["pages"][0]
        note = page["table_expansion"]
        self.assertNotIn("chart_expansion", page)
        self.assertEqual(note["preflights"], report["expansion_preflights"])
        self.assertEqual(note["preflights"], len(note["attempts"]))
        self.assertLessEqual(note["preflights"], 2)
        selected = note["attempts"][note["selected"]]
        self.assertEqual(selected["outcome"], "improved")
        self.assertGreater(min(selected["occupied_delta"].values()), 0)
        self.assertEqual(note["content_sha256"], selected["content_sha256"])
        self.assertEqual((note["original_font_pt"], note["font_pt"]), (12, 14))
        original = next(t for t in page["trials"] if t["index"] == note["base_trial_index"])
        self.assertEqual(original["candidate"], page["choice"])
        a, b = original["metrics"], page["metrics"]
        self.assertEqual(selected["svg_sha256"], b["svg_sha256"])
        self.assertNotEqual(a["svg_sha256"], b["svg_sha256"])
        self.assertLess(b["page_space"]["whitespace_ratio"], a["page_space"]["whitespace_ratio"])
        self.assertLess(b["tail"], a["tail"])
        self.assertGreaterEqual(b["tail"], a["tail"] / 2 - 1e-6)
        self.assertFalse(set(b["review_codes"]) - set(a["review_codes"]))
        self.assertFalse(b["text_box_warnings"] or b["missing_fields"] or b["conflicts"] or b["ellipsis"])
        for k in ("focal_share", "item_shares", "rendered_svg_chars"):
            self.assertEqual(b[k], a[k])
        items = deepcopy(_block(author)["items"])
        for item in items:
            for key, value in selected["fields"].get(item["id"], {}).items():
                self.assertEqual(item.pop(key), value)
                if key == "font_size":
                    self.assertEqual(value * .75, 14)
                elif key == "row_min_height":
                    self.assertLessEqual(value, 3 * 14 / .75)
                else:
                    self.assertEqual(key, "aspect_ratio")
                    self.assertGreater(selected["chart_area_gain_px2"], 0)
        self.assertEqual(items, _block(doc)["items"])
        return note

    def test_materialized_native_font_copy_and_deterministic_replay(self):
        self.assertEqual(self.doc, _intent())
        note = self.check_result(self.doc, self.author, self.report)
        self.assertEqual(self.calls, self.report["measured"] + note["preflights"] + 1)

        def observe(scene, svg, **_):
            tables = [el["table_payload"] for el in scene["elements"] if el["type"] == "table"]
            self.assertEqual(len(tables), 2)
            for table in tables:
                cells = [c for row in table["rows"] for c in row]
                self.assertTrue(all(c["font_size"] * .75 == 14 for c in cells))
                self.assertTrue(all(len(c["paragraphs"]) == 1 for c in cells))
                self.assertEqual(set(table["row_heights"]), {56.})
            return hashlib.sha256(svg.encode()).hexdigest()

        materialized = json.loads(json.dumps(self.author, allow_nan=False))
        replay = solver.preflight_document(materialized, collect_all_errors=True, page_observer=observe)
        self.assertEqual(replay["pages"][0]["measurement"], self.report["pages"][0]["metrics"]["svg_sha256"])
        warm, report = solver.solve_auto_layout(self.doc, prior=json.loads(json.dumps(self.report, allow_nan=False)))
        self.assertEqual(warm, self.author)
        self.assertEqual(report["pages"][0]["table_expansion"], note)

    def test_updated_fact_and_decimal_copy_reach_the_native_table_on_warm_solve(self):
        doc = _intent(rows=5, asset="bar", footer=True)
        doc["brief"]["fact_binding_policy"] = "strict"
        doc["facts"]["score"] = {"value": 12.305}
        first = _block(doc)["items"][0]
        first["rows"][0][1] = "{{fact:score}}"
        first["rows"][1][1] = 1.005
        first["rows"][2][1] = "-4.000"
        prior = None
        for value in (12.305, 11.805):
            doc["facts"]["score"]["value"] = value
            author, report = solver.solve_auto_layout(doc, prior=prior)
            note = self.check_result(doc, author, report)
            if prior:
                self.assertNotEqual(prior["pages"][0]["table_expansion"]["content_sha256"],
                                    note["content_sha256"])

            def read_cells(scene, **_):
                table = next(e["table_payload"] for e in scene["elements"] if e["type"] == "table")
                return [row[1]["paragraphs"][0]["text"] for row in table["rows"][1:4]]

            page, = solver.preflight_document(author, page_observer=read_cells)["pages"]
            self.assertEqual(page["measurement"], [str(value), "1.005", "-4.000"])
            prior = report

    def test_new_warning_reverts_only_the_row_minimum(self):
        doc = _intent(rows=5)
        author, report = solver.solve_auto_layout(doc)
        note = self.check_result(doc, author, report)
        self.assertEqual(note["selected"], 1)
        self.assertEqual(note["attempts"][0]["added_review_codes"], ["large_chart_few_records"])
        self.assertNotIn("row_min_height", _block(author)["items"][0])

    def test_only_native_fields_change_on_pie_and_peer_tables_with_fact_bindings(self):
        for asset in ("pie", None):
            doc = _intent(asset=asset, footer=bool(asset))
            doc["facts"]["first"] = dict(value="因素1")
            doc["brief"]["fact_binding_policy"] = "strict"
            _block(doc)["items"][0]["rows"][0][0] = "{{fact:first}}"
            doc["locks"] = {"/brief/audience": doc["brief"]["audience"]}
            original = deepcopy(doc)
            author, report = solver.solve_auto_layout(doc)
            self.assertEqual(doc, original)
            self.assertEqual(author["facts"], doc["facts"])
            self.assertEqual(author["locks"], doc["locks"])
            self.check_result(doc, author, report)

    def test_component_lock_and_unsupported_sizes_keep_the_original(self):
        doc = _intent(asset=None)
        doc["locks"] = [{"path": "/pages/0/blocks/1/items/0", "value": deepcopy(_block(doc)["items"][0])}]
        sized = _intent()
        _block(sized)["items"][0]["min_height"] = 160
        for case in (doc, sized, _intent(rows=8), _intent(asset="line")):
            author, report = solver.solve_auto_layout(case)
            note = report["pages"][0]["table_expansion"]
            self.assertIsNone(note["selected"])
            self.assertEqual(note["preflights"], 0)
            self.assertEqual(_block(case)["items"], _block(author)["items"])
        for field in ("font_size", "row_min_height"):
            invalid = _intent()
            _block(invalid)["items"][0][field] = 56
            with self.assertRaises(solver.AutoLayoutError) as error:
                solver.solve_auto_layout(invalid)
            self.assertEqual(error.exception.report["stage"], "input")
            self.assertIn("computed geometry forbids", error.exception.report["reason"])
            self.assertIn(field, error.exception.report["reason"])

    def test_theme_comparison_and_explicit_style_are_excluded(self):
        old, *_ = self.comparison
        paint, group, _ = self.renders[0]
        page = self.doc["pages"][0]
        for attrs in (dict(comparison_group_id="q"), dict(series_consistency=True)):
            self.assertFalse(expansion._eligible({**page, **attrs}, 1, group, old, paint))
        themed = {**paint, "tokens": {"theme_pack": {"chrome": {}}}}
        self.assertFalse(expansion._eligible(page, 1, group, old, themed))
        for change in (dict(compact=False), dict(table_style="default"), dict(notes=["核对"]), dict(basis=100)):
            candidate = deepcopy(group)
            candidate["items"][0].update(change)
            self.assertFalse(expansion._eligible(page, 1, candidate, old, paint))

    def test_missing_text_data_geometry_or_occupancy_prevents_a_win(self):
        for change in ("font", "copy", "colour", "value", "dominance", "share", "gap", "blank", "area", "model"):
            with self.subTest(change=change):
                old, new, before, after, attempt = deepcopy(self.comparison)
                paint, group, size = deepcopy(self.renders[-1])
                if change in {"font", "copy", "colour", "value"}:
                    elements = paint["scene"]["elements"]
                    table = next(e["table_payload"] for e in elements if e["type"] == "table")
                    cell = table["rows"][-1][0]
                    if change == "font":
                        cell["font_size"] = 16
                    elif change == "copy":
                        cell["paragraphs"][0]["text"] = "被替换的原文"
                    elif change == "colour":
                        cell["color"] = "#FF0000"
                    else:
                        chart = next(e for e in elements if e["type"] == "chart")
                        chart["data"]["series"][0]["values"][0] += 1
                    after = expansion._snapshot(paint, group, size)
                elif change == "dominance":
                    new["visual_space"]["geom3"]["occupied_cells"] = old["visual_space"]["geom3"]["occupied_cells"]
                elif change == "share":
                    new["focal_share"] -= .01
                elif change == "gap":
                    new["inner_space"]["case0"]["unused_fraction"] += .1
                elif change == "blank":
                    new["page_space"]["max_empty_rect"][3] = 1000
                elif change == "area":
                    after["areas"][0] += 1000
                else:
                    new["visual_space"]["model"] = "different"
                self.assertNotEqual(expansion._compare(old, new, before, after, attempt), "improved")


if __name__ == "__main__":
    unittest.main()
