"""Source regressions for fact impact, swimlane fidelity and process-flow constraints."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / path) for path in (
    "how-to-report/scripts", "shared/scripts", "how-to-report/runtime/ppt-engine/scripts",
)]

from presentation_document import (  # noqa: E402
    _affected_pages, apply_patch_to_document, evaluate_facts, resolve_document_fact_bindings, resolve_string_facts,
)
from presentation_preflight import preflight_document  # noqa: E402
from presentation_ui_diagrams import diagram_colors  # noqa: E402
from presentation_ui_topologies import process_flow_svg, swimlane_flow_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


def swimlane(lanes, stages, axis="horizontal"):
    return {
        "block": "swimlane_flow", "id": "grid", "orientation": axis,
        "stages": [f"阶段{i}" for i in range(stages)],
        "lanes": [{"id": k, "label": k} for k in "ABCDEFG"[:lanes]],
        "nodes": [
            {"id": "a", "lane": "A", "stage": 0, "label": "确认", "note": "不得提前上报"},
            {"id": "b", "lane": "B", "stage": 1, "label": "提报"},
        ],
        "edges": [{"from": "a", "to": "b"}],
    }


def document(block):
    return {
        "schema_version": "0.1", "project_id": "flow-test", "revision": 1,
        "brief": {"audience": "经理", "decision_goal": "核对时间"},
        "pages": [{"id": "flow", "kind": "layout", "intent": "process", "section": "main",
                   "job": "核对", "notes": "核对", "blocks": [block]}],
    }


def marks(svg, tag, prefix):
    return [el for el in ET.fromstring(svg).iter() if el.tag.endswith("}" + tag) and prefix in el.get("id", "")]


class FactImpactTests(unittest.TestCase):
    def test_immutable_patch_reports_inline_note_and_skips_unrelated(self):
        block = swimlane(7, 2)
        block["nodes"][0]["note"] = "{{fact:limit}}"
        doc = document(block)
        doc["brief"]["fact_binding_policy"] = "strict"
        doc["facts"] = {"limit": {"value": "不得提前上报"}}
        doc["pages"].append({"id": "unrelated", "kind": "scene", "elements": []})
        ops = [{"op": "replace", "path": "/facts/limit/value", "value": "仅限当月上报"}]
        patched = apply_patch_to_document(doc, ops, 1, "change-limit")
        self.assertEqual(patched["_patch_history"][-1]["affected_pages"], ["flow"])
        self.assertEqual(doc["facts"]["limit"]["value"], "不得提前上报")
        self.assertEqual(apply_patch_to_document(patched, ops, 1, "change-limit"), patched)

    def test_input_metadata_flows_through_derived_refs_and_semantic_links(self):
        before = {
            "facts": {
                "raw": {"value": 2},
                "d": {"derived": {"op": "sum", "args": ["raw"]}},
                "e": {"derived": {"op": "product", "args": ["d", "raw"]}},
            },
            "pages": [
                {"id": "inline", "blocks": [{"children": [{"text": "{{fact:e:.2f}}"}]}]},
                {"id": "structured", "layout": {"parts": [{"ref": "d"}]}},
                {"id": "meta", "blocks": [{"fact_ref": " raw "}]},
                {"id": "notes", "notes": "核对 {{fact:raw}} 和 {{fact:raw:integer}}"},
                {"id": "unrelated", "notes": "raw 是普通文案"},
            ],
        }
        after = deepcopy(before)
        after["facts"]["raw"]["epistemic_state"] = "unverified"
        self.assertEqual(_affected_pages(before, after), ["inline", "structured", "meta", "notes"])

    def test_colon_ids_take_precedence_over_format_suffix(self):
        facts = {"ns:rate": 0.5}
        self.assertEqual(resolve_string_facts("{{fact:ns:rate:percent}}", facts), "50.0%")
        self.assertEqual(resolve_string_facts("{{fact:ns:rate:.2f}}", facts), "0.50")
        self.assertEqual(resolve_string_facts("{{fact:ns:rate:.1%}}", facts), "50.0%")
        before = {"facts": {"ns:rate": {"value": 0.5}},
                  "pages": [{"id": "p", "notes": "{{fact:ns:rate:percent}}"}]}
        after = deepcopy(before)
        after["facts"]["ns:rate:percent"] = {"value": "核对"}
        self.assertEqual(resolve_string_facts(before["pages"][0]["notes"], evaluate_facts(after)), "核对")
        self.assertEqual(_affected_pages(before, after), ["p"])
        self.assertEqual(_affected_pages(after, before), ["p"])

    def test_formatted_and_structured_unverified_facts_cannot_claim_done(self):
        for label in ("{{fact:rate:percent}}", {"ref": "rate", "format": "percent"}):
            doc = document({"block": "status_track", "items": [{"label": label, "status": "done"}]})
            doc["facts"] = {"rate": {"value": 0.5, "epistemic_state": "unverified"}}
            with self.assertRaisesRegex(ValueError, "unverified completion"):
                resolve_document_fact_bindings(doc, evaluate_facts(doc), enforce_strict=True)


class SwimlaneIntegrityTests(unittest.TestCase):
    def test_bound_note_visible_after_full_preflight_with_seventh_lane(self):
        for rows in (6, 7):
            block = swimlane(rows, 2)
            block["nodes"][0]["note"] = "{{fact:limit}}"
            doc = document(block)
            doc["brief"]["fact_binding_policy"] = "strict"
            doc["facts"] = {"limit": {"value": "不得提前上报"}}
            result = preflight_document(
                doc, page_observer=lambda **kw: [el.text for el in marks(kw["svg"], "text", "")],
            )
            self.assertTrue(result["valid"], result["pages"][0].get("error"))
            self.assertEqual(result["pages"][0]["measurement"].count("不得提前上报"), 1)

    def test_note_retained_for_dense_dimensions_and_both_axes(self):
        for lanes in range(2, 8):
            for stages in range(2, 9):
                for axis in ("horizontal", "vertical"):
                    with self.subTest(lanes=lanes, stages=stages, axis=axis):
                        svg, _, _ = swimlane_flow_svg(swimlane(lanes, stages, axis), diagram_colors())
                        self.assertEqual([el.text for el in marks(svg, "text", "-nn")], ["不得提前上报"])

    def test_multiline_note_reflows_or_reports_the_offending_field(self):
        for axis in ("horizontal", "vertical"):
            block = swimlane(7, 8, axis)
            block["nodes"][0]["note"] = "未经复核\n不得提前上报"
            svg, _, _ = swimlane_flow_svg(block, diagram_colors())
            self.assertEqual([el.text for el in marks(svg, "text", "-nn")], ["未经复核", "不得提前上报"])
            block["nodes"][0]["note"] = "证据尚未核实" * 30
            with self.assertRaisesRegex(TemplateInputError, r"a\.note"):
                swimlane_flow_svg(block, diagram_colors())


class ProcessFlowIntegrityTests(unittest.TestCase):
    def test_conflicting_explicit_columns_fail_on_either_lane(self):
        for lane in (0, 1):
            nodes = [{"id": k, "col": 0, "lane": lane, "label": k} for k in "AB"]
            if lane:
                nodes.insert(0, {"id": "start", "label": "开始"})
            with self.assertRaisesRegex(TemplateInputError, "duplicate cell"):
                process_flow_svg({"nodes": nodes}, diagram_colors())

    def test_auto_nodes_respect_later_main_and_branch_reservations(self):
        nodes = [{"id": k, "label": k, "lane": int(k in "CD")} for k in "ABCD"]
        nodes[1]["col"] = nodes[3]["col"] = 0
        svg, _, _ = process_flow_svg({"nodes": nodes}, diagram_colors())
        cells = [(r.get("x"), r.get("y")) for r in marks(svg, "rect", "-st")]
        self.assertEqual(len(set(cells)), 4)
        self.assertEqual(cells[1][0], cells[3][0])
        self.assertNotEqual(cells[1][1], cells[3][1])

    def test_invalid_columns_report_field(self):
        for col in (-1, 0.5, True, "NaN", None):
            with self.assertRaisesRegex(TemplateInputError, r"nodes\[0\]\.col"):
                process_flow_svg({"nodes": [{"label": "A", "col": col}, {"label": "B"}]}, diagram_colors())

    def test_adjacent_wide_labels_separate_after_svg_rounding_and_keep_anchors(self):
        labels = {"B": "经财务复核并确认后进入下一阶段", "C": "经部门负责人签字确认后方可报送"}
        spec = {"nodes": [{"id": k, "label": k} for k in "ABCDEF"],
                "edges": [{"from": k, "to": v, "label": labels.get(k, "")} for k, v in zip("ABCDE", "BCDEF")]}
        for width in (960, 1080, 1180, 1280, 1440):
            spec["canvas_width"] = width
            for reverse in (False, True):
                if reverse:
                    spec["edges"].reverse()
                svg, _, _ = process_flow_svg(spec, diagram_colors())
                badges = sorted((float(r.get("x")), float(r.get("width"))) for r in marks(svg, "rect", "-pill"))
                anchors = sorted(float(r.get("x1")) for r in marks(svg, "line", "-ed_tick"))
                self.assertEqual((len(badges), len(anchors)), (2, 2))
                gap = badges[1][0] - badges[0][0] - badges[0][1]
                self.assertGreaterEqual(round(gap, 1), 8.0)
                if width == 1180:
                    self.assertEqual(round(gap, 1), 8.0)
                for (x, w), anchor in zip(badges, anchors):
                    self.assertLessEqual(x + 4, anchor)
                    self.assertLessEqual(anchor, x + w - 4)
                    self.assertGreaterEqual(x, 4)
                    self.assertLessEqual(x + w, width - 4)

    def test_oversized_label_fails_without_truncating_or_detaching(self):
        spec = {"nodes": [{"id": k, "label": k} for k in "AB"],
                "edges": [{"from": "A", "to": "B", "label": "核验" * 80}]}
        with self.assertRaisesRegex(TemplateInputError, "edge labels"):
            process_flow_svg(spec, diagram_colors())


if __name__ == "__main__":
    unittest.main()
