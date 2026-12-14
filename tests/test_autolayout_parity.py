"""Parity between rendered preflight and build, including unknown SVG interiors."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_compiler import build_project
from presentation_content_diagnostics import analyze_page
from presentation_copy_budget import (
    copy_budget, count_rendered_svg_chars, inspect_layout_geometry, reconcile_copy_budget_with_pptx,
)
from presentation_library import profile_identity
from presentation_preflight import preflight_document
from presentation_ui_blocks import UI_BLOCKS


class AutoLayoutParityTests(unittest.TestCase):
    def test_rendered_preflight_uses_compiler_diagnostics_and_semantic_blocks(self):
        doc = {"schema_version": "0.1", "project_id": "diagnostic-parity", "revision": 1,
               "brief": {"design_profile": profile_identity()}, "facts": {}, "sources": [],
               "pages": [{"id": "stages", "kind": "layout", "intent": "process", "blocks": [
                   {"id": "headline", "block": "slide_header", "title": "实施阶段", "takeaway": "筹备工作尚待核实"},
                   deepcopy(UI_BLOCKS["chevron_flow"]["example"]),
                   {"id": "ledger", "block": "source_footer", "text": "来源：计划表", "right_text": "备查"},
               ]}]}
        before = deepcopy(doc)
        pre = preflight_document(doc)["pages"][0]
        self.assertTrue(pre["valid"], pre.get("error"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "built"
            build_project(doc, path, geometry_policy="computed")
            built = json.loads((path / "content-diagnostics.json").read_text(encoding="utf-8"))["pages"][0]
        self.assertEqual(doc, before)
        for key in ("visual_field", "attention_contract", "rendered_svg_chars", "body_geometry", "occupancy", "warnings"):
            self.assertEqual(pre[key], built[key], key)
        features = pre["attention_contract"]["visual_features"]
        self.assertFalse(features["measurement_gaps"])
        self.assertGreater(features["raw"]["text_box_count"], 4)
        self.assertGreater(pre["occupancy"]["known_canvas_svg_text_fraction"], 0)
        body = pre["body_geometry"]
        self.assertLess(body["max_bottom_y_px"], body["footer_top_y_px"])
        self.assertGreater(body["page_max_bottom_y_px"], body["footer_top_y_px"])
        self.assertEqual(copy_budget(doc, layout_pages=[pre]), copy_budget(doc, layout_pages=[built]))

    def test_pinned_source_does_not_hide_body_gap_or_block_delivery(self):
        page = {"id": "sample", "intent": "process", "blocks": [{"block": "ui.source_footer", "id": "legal"}]}
        report = {"page_id": "sample", "layout": {"bounds": [0, 0, 640, 360], "nodes": [
            {"node_id": "content", "type": "leaf", "frame": [5, 20, 600, 170]},
            {"node_id": "legal", "type": "grid", "frame": [5, 330, 600, 20]},
            {"node_id": "arbitrary", "type": "leaf", "parent_id": "legal", "frame": [5, 330, 400, 20]},
        ]}}
        review = inspect_layout_geometry([report], author_pages={"sample": page})
        self.assertEqual(review["layout_crushed_pages"], [])
        self.assertEqual(review["body_underfill_pages"], ["sample"])
        geometry = review["by_page"]["sample"]["body_geometry"]
        self.assertEqual(geometry["max_bottom_y_px"], 190)
        self.assertEqual(geometry["page_max_bottom_y_px"], 350)
        self.assertEqual(geometry["gap_before_footer_px"], 140)
        report["layout"]["nodes"][0]["frame"][3] = 200
        self.assertEqual(inspect_layout_geometry([report], author_pages={"sample": page})["body_underfill_pages"], [])
        report["layout"]["nodes"] = [{"type": "leaf", "frame": [5, 20, 600, 170]}]
        self.assertEqual(inspect_layout_geometry([report])["layout_crushed_pages"], ["sample"])

    def test_old_scene_receipts_include_diagram_slots_and_exclude_attribution(self):
        report = {"page_id": "past", "observations": {"text_regions": [
            {"id": "header", "rectangle": [20, 20, 400, 80]},
            {"id": "attribution", "text": "Source: ledger", "rectangle": [20, 640, 400, 20]},
        ]}, "canvas_svgs": [{"node_id": "diagram", "slot_frame": [20, 120, 1000, 380]}]}
        result = inspect_layout_geometry([report])["by_page"]["past"]
        self.assertEqual(result["max_bottom_y_px"], 500)
        self.assertEqual(result["page_max_bottom_y_px"], 660)

    def test_unknown_visual_bounds_are_unions_and_low_only_when_upper_bound_is_low(self):
        page = {"id": "unknown", "intent": "analysis"}
        tokens = {"canvas": {"width": 100, "height": 100}}
        for height, low in ((29, True), (30, False), (80, False)):
            scene = {"elements": [
                {"id": "first", "type": "canvas_svg", "frame": [0, 0, 60, height]},
                {"id": "overlap", "type": "canvas_svg", "frame": [40, 0, 70, height]},
                {"id": "hidden", "type": "canvas_svg", "frame": [0, 0, 100, 100], "opacity": 0},
            ]}
            result = analyze_page(page, scene, tokens)
            occ = result["occupancy"]
            self.assertEqual(occ["status"], "partial")
            self.assertIsNone(occ["estimated_blank_fraction"])
            self.assertEqual(occ["content_fraction_bounds"], [0.0, height / 100])
            self.assertEqual(occ["allocated_fraction"], height / 100)
            codes = {warning["code"] for warning in result["warnings"]}
            self.assertIn("measurement_incomplete", codes)
            self.assertEqual("low_content_occupancy" in codes, low)

    def test_rendered_copy_excludes_master_and_sources_but_preserves_runs(self):
        root = ElementTree.fromstring(
            '<svg xmlns="http://www.w3.org/2000/svg"><g data-pptx-layer="master"><text>母版</text></g>'
            '<text data-pptx-layer="layout">版式</text><defs><text>隐藏</text></defs>'
            '<text>来源<tspan>：底表</tspan></text><text><tspan>实</tspan> 际 2</text></svg>')
        self.assertEqual(count_rendered_svg_chars(root), 3)

    def test_xml_overrides_svg_and_svg_overrides_author_at_200(self):
        doc = {"pages": [{"id": "a", "blocks": [{"id": "copy", "block": "callout_banner", "text": "结" * 200}]}]}
        estimate = copy_budget(doc)["pages"][0]
        self.assertEqual(estimate["effective_visible_chars"], 200)
        self.assertEqual(estimate["effective_visible_chars_source"], "author_estimated_chars")
        review = copy_budget(doc, layout_pages=[{"page_id": "a", "rendered_svg_chars": 201}])
        self.assertEqual(review["pages"][0]["effective_visible_chars"], 201)
        self.assertEqual(review["pages"][0]["effective_visible_chars_source"], "rendered_svg_chars")
        self.assertEqual(review["pages"][0]["author_estimated_chars"], 200)
        self.assertEqual(review["rendered_svg_over_200_pages"], ["a"])
        self.assertEqual(review["exceeds_user_200_pages"], ["a"])
        self.assertFalse(review["pages"][0]["author_exceeds_user_200_limit"])
        self.assertEqual(review["pages"][0]["user_hard_line_source"], "rendered_svg_chars")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.pptx"
            with ZipFile(path, "w") as zf:
                zf.writestr("ppt/slides/slide1.xml", '<a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                            f'<a:r><a:t>{"结" * 200}</a:t></a:r></a:p>')
            reconcile_copy_budget_with_pptx(review, path)
        self.assertEqual(review["pages"][0]["effective_visible_chars"], 200)
        self.assertEqual(review["pages"][0]["effective_visible_chars_source"], "rendered_pptx_chars")
        self.assertEqual(review["exceeds_user_200_pages"], [])
        self.assertEqual(review["rendered_svg_over_200_pages"], ["a"])
        self.assertEqual(review["pages"][0]["user_hard_line_source"], "rendered_pptx_chars")
        self.assertEqual(review["pages"][0]["visible_chars"], 200)


if __name__ == "__main__":
    unittest.main()
