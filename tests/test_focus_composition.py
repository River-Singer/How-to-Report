"""Composition checks with synthetic data, independent of archived author files."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

SRC = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SRC / "how-to-report/scripts"), str(SRC / "shared/scripts")]

from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block
from report_ppt import load_template


def _intent():
    summary = dict(id="summary", block="composition_bar", focus_role="focal", unit="册", total=90,
                   parts=[{"label": "在库", "value": 70}, {"label": "外借", "value": 20}])
    table = dict(id="details", block="evidence_table", focus_role="context", heading="各区库存",
                 columns=["区域", "在库", "外借"], rows=[["东区", "30", "15"], ["西区", "40", "5"]],
                 notes_heading="核对范围", notes=[dict(label="提示", text="东区归还记录待复核，西区借阅台账需按书号逐一核对。")])
    page = dict(id="inventory", kind="layout", intent="analysis", blocks=[
        dict(id="head", block="slide_header", title="图书盘点",
             takeaway="现有{{fact:stock}}册图书在库", takeaway_highlight="{{fact:stock}}册"),
        dict(id="pair", block="auto_layout", items=[summary, table]),
        dict(id="foot", block="source_footer", text="来源：合成数据")])
    return dict(schema_version="0.1", project_id="library", revision=1, brief={"audience": "运营部"},
                facts={"stock": {"value": 70}}, pages=[page])


def _ids(node):
    yield node["id"]
    for child in node.get("children", []):
        yield from _ids(child)


class FocusCompositionTests(unittest.TestCase):
    def test_every_curated_example_has_distinct_layout_ids(self):
        tokens = load_template()[2]
        for name, record in UI_BLOCKS.items():
            for role in ("context", "focal"):
                with self.subTest(name=name, role=role):
                    block = dict(deepcopy(record["example"]), focus_role=role, focus_tag="参考")
                    ids = list(_ids(lower_ui_block(block, tokens, slot_width=1180)))
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertIn(block["id"] + "--body", ids)
                    self.assertIn(block["id"] + "--inner", ids)

    def test_nested_user_identifiers_take_precedence_over_wrapper_ids(self):
        children = [dict(id="group--" + key, block="callout_banner", text="待核")
                    for key in ("inner", "body", "body--focus1", "ftag")]
        block = dict(id="group", block="stack", items=children, focus_role="focal", focus_tag="风险")
        root = lower_ui_block(block, load_template()[2], slot_width=980)
        ids = list(_ids(root))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(item["id"] in ids for item in children))
        self.assertIn("group--body--focus2", ids)

    def test_side_and_below_keep_heading_notes_and_bindings(self):
        document = _intent()
        before = deepcopy(document)
        author, result = solve_auto_layout(document)
        self.assertEqual(document, before)
        plan = result["pages"][0]
        self.assertEqual(plan["measured"], 16)
        self.assertGreater(plan["feasible_count"], 0)
        self.assertEqual(plan["metrics"]["missing_fields"], [])
        self.assertEqual(author["pages"][0]["blocks"][0], before["pages"][0]["blocks"][0])
        original = before["pages"][0]["blocks"][1]["items"][1]
        actual = deepcopy(author["pages"][0]["blocks"][1]["items"][1])
        mode = actual.pop("layout_mode", "side")
        self.assertEqual(original, actual)
        self.assertEqual(mode == "below", any(t["kind"] == "table_notes_below" for t in plan["transforms"]))
        self.assertEqual(sum(bool(t["transforms"]) for t in plan["trials"]), 8)
        rendered = preflight_document(author)["pages"][0]
        self.assertTrue(rendered["valid"], rendered.get("error"))
        nodes = {node["id"]: node for node in rendered["layout"]["nodes"]}
        self.assertIn("details--body", nodes)
        self.assertNotEqual(nodes["details--inner"]["parent_id"], "details--body")
        note = nodes["details--n1"]
        metric = plan["metrics"]
        self.assertEqual(set(metric["note_wrap"]), {"details"})
        cost = metric["note_wrap"]["details"]
        self.assertEqual(cost["line_counts"], [note["line_count"]])
        extra = note["frame"][3] * (1 - 1 / note["line_count"])
        self.assertAlmostEqual(cost["extra_height_px"], extra, places=5)
        self.assertAlmostEqual(cost["deficit"], extra / metric["available_height_px"], places=5)
        self.assertGreaterEqual(metric["loss"][0], cost["deficit"])
        self.assertGreaterEqual(metric["loss"][0], metric["tail"])
        self.assertTrue(any(t["valid"] and t["metrics"]["note_wrap"]["details"]["extra_height_px"] > 0
                            for t in plan["trials"]))

    def test_explicit_layout_is_not_changed_or_penalized(self):
        for mode in ("side", "below"):
            document = _intent()
            item = document["pages"][0]["blocks"][1]["items"][1]
            item["title"] = item.pop("heading")
            item["layout_mode"] = mode
            author, report = solve_auto_layout(document)
            self.assertEqual(report["measured"], 8)
            self.assertEqual(author["pages"][0]["blocks"][1]["items"][1], item)
            self.assertNotIn("note_wrap", report["pages"][0]["metrics"])
            self.assertFalse(report["pages"][0]["metrics"]["missing_fields"])

    def test_unmatched_plain_highlight_stops_before_trials(self):
        document = _intent()
        head = document["pages"][0]["blocks"][0]
        head["takeaway_highlight"] = "70册在库"
        with self.assertRaisesRegex(AutoLayoutError, "takeaway_highlight") as error:
            solve_auto_layout(document)
        report = error.exception.report
        self.assertEqual(report["code"], "unmatched_takeaway_highlight")
        self.assertEqual((report["page_id"], report["block_id"], report["measured"]), ("inventory", "head", 0))

    def test_rich_takeaway_is_not_checked_as_plain_text(self):
        document = _intent()
        head = document["pages"][0]["blocks"][0]
        head["takeaway"] = [{"text": "图书盘点"}, {"text": "{{fact:stock}}册", "weight": 700}]
        head["takeaway_highlight"] = "现有"
        # A rich-text author owns run styling. Preserve it unchanged.
        author, report = solve_auto_layout(document)
        self.assertTrue(report["valid"])
        self.assertEqual(head, author["pages"][0]["blocks"][0])


if __name__ == "__main__":
    unittest.main()
