"""Live chart discovery and actual computed-grid usage retain one asset identity."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(PROJECT / "skill-src/shared/scripts")]

from presentation_chart_assets import chart_assets, describe_chart_asset
from presentation_compiler import build_project
from presentation_grid_planner import plan_grid_document
from presentation_library import library
from presentation_storybook import _builtin_records
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError


class ChartDiscoveryTests(unittest.TestCase):
    def test_library_and_live_registry_have_identical_chart_identity_and_status(self):
        actual = {r["id"]: r for r in library(kind="chart", limit=100)["items"]}
        expected = {r["id"]: r for r in chart_assets()}
        self.assertEqual(set(actual), set(expected))
        for identifier, record in expected.items():
            for field in ("executable", "status", "data_schema", "editable_output"):
                self.assertEqual(actual[identifier][field], record[field])
        executable = library(kind="chart", executable=True, status="executable", limit=100)
        self.assertEqual({r["id"] for r in executable["items"]}, {k for k, r in expected.items() if r["executable"]})

    def test_default_page_executable_first_and_pagination_stable_without_duplicates(self):
        first = library(limit=20)
        self.assertTrue(all(r["executable"] for r in first["items"]))
        self.assertTrue(any(r["kind"] == "chart" for r in first["items"]))
        self.assertIn("not semantic", first["sort_scope"])
        self.assertEqual({r["kind"] for r in first["items"][1:4]}, {"template-design", "recipe", "chart"})
        head = library(limit=7)
        tail = library(offset=head["next_offset"], limit=13)
        self.assertEqual([r["id"] for r in head["items"] + tail["items"]], [r["id"] for r in first["items"]])
        found, offset = [], 0
        while True:
            result = library(kind="chart", offset=offset, limit=17)
            found.extend(r["id"] for r in result["items"])
            if result["next_offset"] is None:
                break
            offset = result["next_offset"]
        self.assertEqual(found, sorted(r["id"] for r in chart_assets()))
        self.assertEqual(len(found), len(set(found)))

    def test_legacy_vocabulary_is_a_mapping_and_real_describe_exposes_grid_block(self):
        old = library(identifier="chart-vocabulary.column")
        self.assertFalse(old["executable"])
        self.assertEqual(old["executable_asset_id"], "chart.column")
        detail = library(identifier=old["executable_asset_id"])
        self.assertEqual(detail["grid_block"], describe_chart_asset("chart.column")["grid_block"])
        block = detail["grid_block"]
        self.assertGreater(block["aspect_ratio"], 0)
        self.assertEqual(block["element"]["asset"], detail["id"])
        self.assertEqual(block["element"]["type"], "chart")
        self.assertFalse({"frame", "height", "width"} & set(block))
        self.assertFalse({"frame", "height", "width"} & set(block["element"]))

    def test_storybook_uses_same_live_charts_once(self):
        records = list(_builtin_records(DEFAULT_TEMPLATE))
        charts = [r for r in records if r["kind"] == "chart"]
        self.assertEqual(len(charts), len(chart_assets()))
        self.assertEqual({r["id"] for r in charts}, {r["id"] for r in chart_assets()})
        self.assertEqual(len(records), len({r["id"] for r in records}))
        self.assertFalse(any(r["kind"] == "chart-vocabulary" for r in records))
        for record in charts:
            self.assertEqual(record["grid_block"], library(identifier=record["id"])["grid_block"])

    def request(self):
        block = describe_chart_asset("chart.column")["grid_block"]
        native = {"id": "native-column", "aspect_ratio": 2,
                  "element": {"type": "chart", **copy.deepcopy(block["element"]["data"])}}
        return {"grid_request_version": "0.1", "project_id": "chart-grid-proof", "revision": 1,
                "pages": [{"id": "mixed", "title": "Synthetic chart comparison", "patterns": ["grid.G02"],
                           "groups": [{"id": "asset-group", "role": "peer", "blocks": [block]},
                                      {"id": "native-group", "role": "peer", "blocks": [native]}]}]}

    def test_normal_cli_grid_build_distinguishes_asset_and_native_column(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            request = root / "request.json"
            request.write_text(json.dumps(self.request()), encoding="utf-8")
            for args in (("grid-compose", "--input", str(request), "--output", str(root / "author.json"), "--report", str(root / "grid-report.json")),
                         ("build", "--input", str(root / "author.json"), "--output", str(root / "built"), "--geometry-policy", "computed")):
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"), *args],
                                        cwd=root, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            receipt = json.loads((root / "built/engine-receipt.json").read_text(encoding="utf-8"))
            object_map = json.loads((root / "built/object-map.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["asset_usage"]["chart_assets"], {"chart.column": 1})
            self.assertEqual(receipt["asset_usage"]["native_charts"], {"column": 1})
            self.assertEqual(object_map["asset_usage"], receipt["asset_usage"])
            page = receipt["pages"][0]
            self.assertEqual(page["chart_assets"], {"chart.column": 1})
            self.assertEqual(page["native_charts"], {"column": 1})
            origins = {item["author_id"]: item["chart_source"] for item in page["objects"] if item.get("chart_source")}
            self.assertEqual(origins["chart-column"], {"mode": "asset", "asset_id": "chart.column", "editable_output": "engine-calculated-native-shapes"})
            self.assertEqual(origins["native-column"], {"mode": "native", "chart_type": "column", "editable_output": "native-chart-with-workbook"})

    def test_bad_chart_data_shape_does_not_publish_successful_receipt(self):
        request = self.request()
        request["pages"][0]["groups"][0]["blocks"][0]["element"]["data"]["series"][0]["values"] = [1]
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "rejected"
            with self.assertRaises(TemplateInputError):
                author, _ = plan_grid_document(request)
                build_project(author, output, geometry_policy="computed")
            self.assertFalse(output.exists())

    def test_layout_native_charts_are_counted_from_rendered_payload(self):
        author = {
            "schema_version": "0.1", "project_id": "native-chart-count", "revision": 1,
            "brief": {}, "facts": {}, "sources": [],
            "pages": [{"id": "p1", "kind": "layout", "layout_version": "0.1", "layout": {
                "id": "root", "type": "column", "padding": 40, "children": [{
                    "id": "c1", "type": "leaf", "height": 480, "element": {
                        "type": "chart", "chart_type": "column",
                        "categories": ["A", "B"], "series": [{"name": "S", "values": [3, 5]}],
                    },
                }],
            }}],
        }
        with tempfile.TemporaryDirectory() as temporary:
            receipt = build_project(author, Path(temporary) / "native", geometry_policy="computed")
        self.assertEqual(receipt["asset_usage"]["chart_assets"], {})
        self.assertEqual(sum(receipt["asset_usage"]["native_charts"].values()), 1)
        chart = next(item for item in receipt["pages"][0]["objects"] if item.get("chart_source"))
        self.assertEqual(chart["chart_source"]["mode"], "native")


if __name__ == "__main__":
    unittest.main()
