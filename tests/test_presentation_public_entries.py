"""New public entrypoints enforce active selection and actual parent sizing."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(PROJECT / "skill-src/shared/scripts")]
from presentation_designs import design_catalog, compose_design_block
from presentation_library import library
from presentation_grid_planner import plan_grid_document
from presentation_compiler import build_project
from presentation_chart_assets import describe_chart_asset, chart_story
from presentation_source_designs import withdrawn_source_designs
from report_ppt import TemplateInputError


class PublicEntriesTests(unittest.TestCase):
    def test_withdrawn_ids_are_excluded_in_both_namespaces_and_explicit_calls_fail(self):
        active = {r["id"] for r in design_catalog()}
        for item in withdrawn_source_designs():
            self.assertNotIn(item["id"], active)
            for identifier in (item["id"], item["id"].replace("design.", "template.", 1)):
                with self.subTest(identifier=identifier), self.assertRaisesRegex(TemplateInputError, "withdrawn"):
                    library(identifier=identifier)

    def test_context_priority_is_explicit_and_large_topology_is_still_callable(self):
        daily = library(kind="template-design", scenario="daily-report", limit=100)
        self.assertEqual(daily["scenario"], "daily-report")
        self.assertTrue(all(r["selection_priority"]["daily-report"]["rank"] == -1 for r in daily["items"][:10]))
        first_page = library(limit=10)["items"]
        self.assertEqual({r["kind"] for r in first_page}, {"native-page", "template-design", "recipe", "chart"})
        architecture = library(kind="template-design", scenario="architecture", limit=100)
        self.assertNotEqual([r["id"] for r in daily["items"]], [r["id"] for r in architecture["items"]])
        large = next(r for r in architecture["items"] if r["topology_complexity"]["large_topology_proxy"])
        self.assertTrue(library(identifier=large["id"])["executable"])
        self.assertEqual(large["selection_priority"]["daily-report"]["rank"], 2)

    def test_nested_fixed_rule_uses_normal_layout_but_top_level_still_needs_ratio(self):
        block = {"id": "module", "layout": {"type": "column", "children": [
            {"id": "rule", "type": "leaf", "height": 24, "element": {"type": "shape", "shape": "rect", "fill": "primary"}},
            {"id": "copy", "type": "leaf", "element": {"type": "text", "text": "Synthetic body"}}]}}
        request = {"grid_request_version": "0.1", "project_id": "fixed-rule", "pages": [
            {"id": "p", "title": "Synthetic rule", "patterns": ["grid.G01"], "groups": [{"id": "g", "role": "flow", "blocks": [block]}]}]}
        author, _ = plan_grid_document(request)
        author["pages"][0]["template_design_source"] = {"id": "grid.G01"}
        author["pages"][0]["layout"].setdefault("metadata", {})["template_design_source"] = {"id": "primitive.text"}
        with tempfile.TemporaryDirectory() as temp:
            receipt = build_project(author, Path(temp) / "built", geometry_policy="computed")
        page = receipt["pages"][0]
        self.assertEqual(page["grid"]["pattern"], "grid.G01")
        self.assertEqual(page["template_designs"], {})
        self.assertEqual({item["id"] for item in page["uncounted_design_sources"]}, {"grid.G01", "primitive.text"})
        request["pages"][0]["groups"][0]["blocks"] = [{"id": "top", "element": block["layout"]["children"][0]["element"]}]
        with self.assertRaisesRegex(TemplateInputError, "aspect_ratio"):
            plan_grid_document(request)

    def test_source_region_and_chart_share_page_and_count_design_once(self):
        request = design_catalog("design.source-circular/page-13")["block_request"]
        request.update(include_heading=False, aspect_ratio=1.8)
        request["content"]["nodes"] = {key: "节点" for key in request["content"]["nodes"]}
        block, _ = compose_design_block(request)
        grid = {"grid_request_version": "0.1", "project_id": "source-chart", "pages": [
            {"id": "mixed", "title": "Synthetic source and chart", "patterns": ["grid.G02"], "groups": [
                {"id": "source", "role": "peer", "blocks": [block]},
                {"id": "chart", "role": "peer", "blocks": [describe_chart_asset("chart.line")["grid_block"]]}]}]}
        author, _ = plan_grid_document(grid)
        with tempfile.TemporaryDirectory() as temp:
            receipt = build_project(author, Path(temp) / "built", geometry_policy="computed")
        self.assertEqual(receipt["asset_usage"]["template_designs"], {"design.source-circular/page-13": 1})
        self.assertEqual(receipt["asset_usage"]["chart_assets"], {"chart.line": 1})
        page = receipt["pages"][0]
        self.assertEqual(page["grid"]["pattern"], "grid.G02")
        self.assertEqual(page["template_design_sources"][0]["evidence"], "rendered-source-region")
        self.assertTrue(any(item.get("source_design") and item.get("field") for item in page["objects"]))

    def test_copied_declarations_and_foreign_field_targets_do_not_count(self):
        request = design_catalog("design.parallel/columns-2")["block_request"]
        request["id"] = "real-block"
        block, _ = compose_design_block(request)
        original = block["layout"]["metadata"]["template_design_source"]
        quote = {"id": "quote", "element": {"type": "text", "text": "Short statement"}}
        grid = {"grid_request_version": "0.1", "project_id": "attribution", "pages": [
            {"id": "mixed", "title": "Synthetic", "patterns": ["grid.G02"], "groups": [
                {"id": "left", "role": "peer", "blocks": [block]},
                {"id": "right", "role": "peer", "blocks": [quote]}]}]}
        author, _ = plan_grid_document(grid)
        page = author["pages"][0]
        grouped = page["layout"]["children"][1]["children"]
        fake_root, true_root = grouped[1], grouped[0]["children"][0]
        fake_root["metadata"]["template_design_source"] = copy.deepcopy(original)
        page["template_design_source"] = {key: copy.deepcopy(value) for key, value in original.items() if key != "field_targets"}
        with tempfile.TemporaryDirectory() as temp:
            receipt = build_project(author, Path(temp) / "copied", geometry_policy="computed")["pages"][0]
            self.assertEqual(receipt["template_designs"], {original["id"]: 1})
            self.assertEqual({item["node_id"] for item in receipt["uncounted_design_sources"]}, {"mixed", "right"})
            true_root["metadata"]["template_design_source"]["field_targets"][0]["object_id"] = "quote"
            receipt = build_project(author, Path(temp) / "crossed", geometry_policy="computed")["pages"][0]
            self.assertEqual(receipt["template_designs"], {})

    def test_chart_body_role_retains_default_and_uses_requested_type_scale(self):
        author = chart_story("chart.column")
        graphic = author["pages"][0]["layout"]["children"][1]["element"]
        graphic["role"] = "body"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "chart"
            receipt = build_project(author, root, geometry_policy="computed")
            svg = ET.parse(root / receipt["pages"][0]["svg"])
            chart = next(node for node in svg.iter() if node.get("id") == "chart")
            sizes = [float(node.get("font-size")) for node in chart.iter() if node.tag.endswith("}text")]
            self.assertTrue(sizes)
            self.assertTrue(all(abs(size * .75 - 14) < .001 for size in sizes))

    def test_paginate_measurement_and_quality_are_normal_cli_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            commands = [
                ("paginate", "--input", PROJECT / "skill-src/how-to-report/assets/design-system/examples/pagination-ordered.json", "--output", root / "author.json", "--report", root / "pagination.json"),
                ("measure-layout", "--input", root / "author.json", "--report", root / "measurement.json"),
                ("layout-quality", "--input", PROJECT / "skill-src/how-to-report/assets/design-system/examples/layout-quality.json", "--output", root / "quality.json")]
            results = []
            for args in commands:
                process = subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"), *map(str, args)], cwd=root,
                                         capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                results.append(json.loads(process.stdout))
            self.assertEqual(results[0]["page_count"], 2)
            self.assertIs(results[0]["optimal"], True)
            self.assertIn("required", results[1]["pages"][0]["flow"])
            self.assertEqual(results[2]["ranking"][0], "aligned-natural")


if __name__ == "__main__":
    unittest.main()
