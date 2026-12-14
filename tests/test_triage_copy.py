"""Approval text is checked under its own route, including after a fact changes."""
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src/shared/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"))

from presentation_auto_layout import _missing, _read_marks, _required
from presentation_triage import approvals
from presentation_ui_relations import triage_flow_svg
from report_ppt import TemplateInputError


def specimen(*notes, merge=True):
    return {
        "id": "calendar", "block": "triage_flow", "merge_approvers": merge,
        "tracks": [
            {"code": chr(65 + i), "trigger": f"批次{i}", "action": "复核", "approver": "甲组",
             "condition": f"{i + 1}日", "boundary": "只核实收记录", "approver_note": note}
            for i, note in enumerate(notes)
        ],
    }


def marks(block):
    root = ET.fromstring(triage_flow_svg(block)[0])
    return [(n.get("id", ""), "".join((n.text or "").split())) for n in root.findall("{*}text")]


class TriageCopyTests(unittest.TestCase):
    def test_different_notes_remain_under_their_own_arrows(self):
        block = specimen("当日备案", "七日内办理", "七日内办理")
        self.assertEqual([(g.first, g.last, g.note) for g in approvals(block)], [
            (0, 0, "当日备案"), (1, 2, "七日内办理"),
        ])
        labels = marks(block)
        self.assertEqual(_missing(block, labels), [])
        self.assertEqual([t for _, t in labels].count("甲组"), 2)
        changed = deepcopy(block)
        changed["tracks"][0]["approver_note"] = "七日内办理"
        self.assertTrue(_missing(changed, labels))

    def test_historic_single_caption_and_partial_repetitions(self):
        for values in (("共用", "", ""), ("", "共用", ""), ("共用",) * 3):
            with self.subTest(values=values):
                block = specimen(*values)
                required = dict(_required(block))
                self.assertEqual(list(required.values()).count("甲组"), 1)
                self.assertEqual(list(required.values()).count("共用"), 1)
                self.assertIn("A·B·C", [v for _, v in marks(block)])
                self.assertEqual(_missing(block, marks(block)), [])
        partial = specimen("仅甲", "", "仅甲")
        self.assertEqual(len(list(approvals(partial))), 3)
        self.assertEqual(_missing(partial, marks(partial)), [])
        repeated = specimen("甲组", "甲组", "甲组", merge=False)
        self.assertEqual(list(dict(_required(repeated)).values()).count("甲组"), 6)
        self.assertEqual(_missing(repeated, marks(repeated)), [])

    def test_order_and_owner_spelling_are_preserved(self):
        block = specimen("同批", "同批", "同批")
        for tr, owner in zip(block["tracks"], ("PMO", "Pmo", "PMO")):
            tr["approver"] = owner
        self.assertEqual([g.owner for g in approvals(block)], ["PMO", "Pmo", "PMO"])
        self.assertEqual(_missing(block, marks(block)), [])

    def test_one_note_is_shared_unless_the_author_disables_merging(self):
        shared = specimen("", "组内共用", "")
        self.assertEqual([(g.first, g.last, g.note_row) for g in approvals(shared)], [(0, 2, 1)])
        separate = dict(shared, merge_approvers=False)
        self.assertEqual([g.note for g in approvals(separate)], ["", "组内共用", ""])
        self.assertEqual(_missing(separate, marks(separate)), [])
        self.assertTrue(_missing(separate, marks(shared)))
        with self.assertRaisesRegex(TemplateInputError, "merge_approvers"):
            triage_flow_svg(dict(shared, merge_approvers="false"))

    def test_different_scopes_are_separate_even_when_adjacent_names_match(self):
        for key in ("group", "scope", "approver_id"):
            with self.subTest(key=key):
                block = specimen("共用", "", "共用", "")
                for row, value in zip(block["tracks"], ("区内", "区内", "跨区", "跨区")):
                    row[key] = value
                self.assertEqual([(g.first, g.last) for g in approvals(block)], [(0, 1), (2, 3)])
                self.assertEqual([v for _, v in marks(block)].count("共用"), 2)
                self.assertEqual(_missing(block, marks(block)), [])

    def test_optional_zeros_aggregate_codes_and_deleted_notes(self):
        block = specimen("首批备案", "")
        block["tracks"][0].update(code=0, condition=0, boundary=0)
        labels = marks(block)
        self.assertIn("0·B", [v for _, v in labels])
        self.assertEqual(_missing(block, labels), [])
        changed = [(key, "B·0" if "-codes-" in key else val) for key, val in labels]
        self.assertIn("calendar.tracks[0].code", _missing(block, changed))
        del block["tracks"][0]["approver_note"]
        self.assertIn("calendar.tracks[0].approver_note", _missing(block, labels))

    def test_swapped_notes_and_missing_codes_cannot_use_other_marks(self):
        block = specimen("甲", "乙")
        data = marks(block)
        wrong = [(k, {"甲": "乙", "乙": "甲"}[v] if "-note-" in k else v) for k, v in data]
        self.assertCountEqual(_missing(block, wrong), [
            "calendar.tracks[0].approver_note", "calendar.tracks[1].approver_note",
        ])
        block = specimen("共用", "")
        missing = [(k, v) for k, v in marks(block) if "row-0-code" not in k]
        self.assertEqual(_missing(block, missing), ["calendar.tracks[0].code"])

    def test_same_action_on_two_lines_needs_two_sources(self):
        block = specimen("共用", "")
        block.update(trigger_header="产品", approver_header="审核", action_header="动作")
        labels = marks(block)
        self.assertEqual(_missing(block, labels), [])
        subset = [(f"calendar--inner--{k}-27", v) for k, v in labels if "row-0-action" not in k]
        self.assertEqual(_missing(block, subset), ["calendar.tracks[0].action"])
        self.assertIn("calendar.trigger_header", dict(_required(block)))

    def test_replay_unscoped_legacy_marks(self):
        block = specimen("共用", "", "")
        legacy = [("old", text) for _, text in marks(block)]
        self.assertEqual(_missing(block, legacy), [])
        changed = deepcopy(block)
        changed["tracks"][1]["approver_note"] = "仅中间一项"
        self.assertIn("calendar.tracks[1].approver_note", _missing(changed, legacy))

    def test_wrap_expands_rows_and_cannot_truncate_an_extra_note(self):
        block = specimen("需先核对各地合同数量并补足缺失记录", "原合同更新后重新办理")
        block.update(canvas_width=720, _max_height=150)
        svg, _, height = triage_flow_svg(block)
        self.assertGreater(height, 150)
        self.assertNotIn("…", svg)
        self.assertEqual(_missing(block, marks(block)), [])
        block["tracks"][0]["approver_note"] = "核对" * 70
        with self.assertRaisesRegex(TemplateInputError, r"tracks\[0\].approver_note"):
            triage_flow_svg(block)

    def test_six_short_codes_and_adversarial_id(self):
        block = specimen("已复核", "", "", "", "", "")
        block.update(id="N036n3--triage-approval-0-3-note-1", canvas_width=720)
        data = marks(block)
        self.assertIn("A·B·C·D·E·F", [v for _, v in data])
        self.assertFalse(any("…" in v for _, v in data))
        self.assertEqual(_missing(block, data), [])
        root = ET.fromstring(triage_flow_svg(block)[0])
        for i, node in enumerate(root.findall("{*}text")):
            node.set("id", f"{block['id']}--inner--{node.get('id')}-{i}")
        lines = _read_marks(root, [block["id"]])[0][block["id"]]
        self.assertEqual(_missing(block, lines), [])


if __name__ == "__main__":
    unittest.main()
