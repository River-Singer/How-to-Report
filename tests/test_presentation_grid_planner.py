"""Finite grid selection, semantic preservation and normal CLI failure behavior."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(SOURCE / "scripts"))
from presentation_document import evaluate_facts
from presentation_grid_planner import GridPlanningError, grid_pattern_catalog, plan_grid_document
from presentation_layout import lower_layout_page
from presentation_library import _record, library, profile_path
from report_ppt import read_json


def nodes(tree):
    yield tree
    for child in tree.get("children", []):
        yield from nodes(child)


class GridPlannerTests(unittest.TestCase):
    def setUp(self):
        self.request = read_json(SOURCE / "assets/design-system/examples/grid-patterns.json")

    def one(self, pattern):
        request = deepcopy(self.request)
        request["pages"] = [page for page in request["pages"] if page["patterns"] == [pattern]]
        return request

    def test_all_registered_patterns_are_executable_and_discoverable(self):
        self.assertEqual(len(grid_pattern_catalog()), 7)
        result = library(kind="grid-pattern", query="栅格")
        self.assertEqual(result["total"], 7)
        for item in result["items"]:
            described = library(identifier=item["id"])
            self.assertEqual(described["example"]["pages"][0]["patterns"], [item["id"]])
            self.assertTrue(described["executable"])
        self.assertEqual(_record("test", "template", "test", "比较")["relations"], ["比较"])

    def test_seven_examples_keep_content_roles_and_ids_without_final_frames(self):
        original = deepcopy(self.request)
        author, report = plan_grid_document(self.request)
        self.assertEqual(self.request, original)
        self.assertEqual(author["facts"], original["facts"])
        self.assertEqual(report["status"], "pass")
        for page, source, evidence in zip(author["pages"], original["pages"], report["pages"]):
            self.assertEqual(page["kind"], "layout")
            leaves = {node["id"]: node for node in nodes(page["layout"]) if node["type"] == "leaf"}
            for group in source["groups"]:
                for block in group["blocks"]:
                    self.assertEqual(leaves[block["id"]]["element"], block["element"])
            self.assertEqual([node["id"] for node in nodes(page["layout"]) if node["id"] in evidence["block_order"]], evidence["block_order"])
            self.assertTrue(all("frame" not in node for node in nodes(page["layout"])))
            self.assertTrue(all("frame" not in node["element"] for node in leaves.values()))

    def test_selection_is_deterministic_and_remeasures_actual_ratios(self):
        request = self.one("grid.G03")
        first, report = plan_grid_document(request)
        self.assertEqual((first, report), plan_grid_document(request))
        candidates = report["pages"][0]["candidates"]
        widths = [next(node["measurement_width"] for node in candidate["layout_report"]["nodes"] if node["id"] == "g03-copy-2") for candidate in candidates]
        self.assertGreater(widths[1], widths[0])
        self.assertEqual(report["pages"][0]["selected"]["score"], min(candidate["score"] for candidate in candidates))

    def test_fact_edit_reflows_saved_tree_without_planning_or_font_change(self):
        author, report = plan_grid_document(self.one("grid.G02"))
        tokens = read_json(profile_path())
        page = author["pages"][0]
        _, before = lower_layout_page(page, evaluate_facts(author), [1280, 720], tokens)
        author["facts"]["scope"]["value"] = "完整事实和必要条件不得删除。" * 10
        _, after = lower_layout_page(page, evaluate_facts(author), [1280, 720], tokens)
        height = lambda r: next(node["frame"][3] for node in r["nodes"] if node["id"] == "g02-copy-1")
        self.assertGreater(height(after), height(before))
        self.assertEqual(page["layout"], report["pages"][0]["selected_tree"])

    def test_ineligible_pattern_does_not_reorder_roles(self):
        request = self.one("grid.G03")
        request["pages"][0]["patterns"] = ["grid.G04", "grid.G03"]
        author, report = plan_grid_document(request)
        self.assertEqual(report["pages"][0]["candidates"][-1]["status"], "ineligible")
        request["pages"][0]["patterns"] = ["grid.G04"]
        with self.assertRaises(GridPlanningError) as caught:
            plan_grid_document(request)
        self.assertEqual(caught.exception.report["pages"][0]["group_order"], ["g03-group-1", "g03-group-2"])

    def test_page_ids_match_normal_build_filename_contract(self):
        request = self.one("grid.G01")
        request["pages"][0]["id"] = "colon:page"
        with self.assertRaisesRegex(ValueError, "safe stable filename"):
            plan_grid_document(request)
        request["pages"][0]["id"] = "01-page"
        author, report = plan_grid_document(request)
        self.assertEqual(author["pages"][0]["id"], "01-page")
        self.assertEqual(report["status"], "pass")

    def test_grid_planning_rejects_profile_changes_during_measurement(self):
        request = self.one("grid.G01")
        original = profile_path().read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder)/"tokens.json"
            profile.write_bytes(original)

            def change_profile(*args, **kwargs):
                result = lower_layout_page(*args, **kwargs)
                profile.write_bytes(original+b" ")
                return result

            with patch("presentation_library.profile_path", return_value=profile), patch(
                    "presentation_grid_planner.lower_layout_page", side_effect=change_profile):
                with self.assertRaisesRegex(ValueError, "profile bytes changed during grid planning"):
                    plan_grid_document(request)

    def test_unsupported_pattern_geometry_and_reordered_bands_fail(self):
        for mode in ("unsupported", "geometry", "bands"):
            request = self.one("grid.G10")
            page = request["pages"][0]
            if mode == "unsupported":
                page["patterns"] = ["grid.G15"]
            elif mode == "geometry":
                page["groups"][0]["blocks"][0]["element"]["frame"] = [0, 0, 100, 100]
            else:
                page["bands"] = list(reversed(page["bands"]))
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                plan_grid_document(request)

    def test_all_failures_keep_content_and_precise_capacity_evidence(self):
        request = self.one("grid.G03")
        request["facts"]["scope"]["value"] = "保留全部必要限制条件" * 200
        before = deepcopy(request)
        with self.assertRaises(GridPlanningError) as caught:
            plan_grid_document(request)
        evidence = caught.exception.report
        self.assertEqual(request, before)
        self.assertEqual(evidence["status"], "fail")
        self.assertEqual(len(evidence["pages"][0]["candidates"]), 2)
        for candidate in evidence["pages"][0]["candidates"]:
            self.assertEqual(candidate["status"], "fail")
            self.assertIn("node_id", candidate["diagnostic"])
            self.assertGreater(candidate["diagnostic"]["required"], candidate["diagnostic"]["available"])

    def test_intrinsic_components_use_facts_and_actual_measured_width(self):
        request = self.one("grid.G02")
        request["facts"]["numerator"] = {"value": 25}
        request["facts"]["denominator"] = {"value": 100}
        block = request["pages"][0]["groups"][0]["blocks"][1]
        block["element"] = {"type": "component", "component": "progress-ring", "value": {"ref": "numerator"},
                            "total": {"ref": "denominator"}, "label": "Measured ring", "detail": "Explicit denominator"}
        author, report = plan_grid_document(request)
        leaf = next(node for node in nodes(author["pages"][0]["layout"]) if node["id"] == block["id"])
        self.assertEqual(leaf["sizing"], "intrinsic")
        measured = next(node for node in report["pages"][0]["candidates"][0]["layout_report"]["nodes"] if node["id"] == block["id"])
        self.assertIn("component_intrinsic", measured)
        self.assertEqual(leaf["element"]["value"], {"ref": "numerator"})

    def test_same_semantic_content_can_recover_from_narrow_variant_failure(self):
        request = self.one("grid.G03")
        request["pages"][0]["groups"][1]["blocks"][1]["element"]["text"] = "范围和限制需要完整保留，不得遗漏。" * 28
        _, report = plan_grid_document(request)
        candidates = report["pages"][0]["candidates"]
        self.assertEqual([candidate["status"] for candidate in candidates], ["fail", "pass"])
        self.assertEqual(report["pages"][0]["selected"]["variant"], "3-2")

    def test_cli_failure_writes_report_but_no_partial_author(self):
        request = self.one("grid.G03")
        request["facts"]["scope"]["value"] = "完整内容" * 400
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, author, report = [directory / name for name in ("request.json", "author.json", "report.json")]
            source.write_text(json.dumps(request), encoding="utf-8")
            run = subprocess.run([sys.executable, str(SOURCE / "scripts/report_engine.py"), "grid-compose",
                "--input", str(source), "--output", str(author), "--report", str(report)],
                cwd=temporary, capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(author.exists())
            self.assertEqual(read_json(report)["status"], "fail")

    def test_bands_survive_flow_alternative_and_no_final_geometry_is_authored(self):
        request = self.one("grid.G10")
        request["pages"][0]["patterns"] = ["grid.G01"]
        author, report = plan_grid_document(request)
        body_id = author["pages"][0]["content_diagnostics"]["region_node_id"]
        body = next(node for node in nodes(author["pages"][0]["layout"]) if node["id"] == body_id)
        self.assertEqual([[node["id"] for node in band["children"]] for band in body["children"]], request["pages"][0]["bands"])

    def test_arbitrary_aspect_primitive_and_source_metadata_survive(self):
        request = self.one("grid.G01")
        request["sources"] = [{"id": "source-1", "ref": "synthetic-input.json"}]
        group = request["pages"][0]["groups"][0]
        group["source_ref"] = "source-1"
        group["metadata"] = {"purpose": "Explicit content grouping"}
        group["blocks"].append({"id": "proportioned-shape", "aspect_ratio": 8,
            "element": {"type": "shape", "shape": "rect", "fill": "surfaceMuted"}})
        author, report = plan_grid_document(request)
        result_group = next(node for node in nodes(author["pages"][0]["layout"]) if node["id"] == group["id"])
        self.assertEqual(result_group["source_ref"], "source-1")
        self.assertEqual(result_group["metadata"]["purpose"], group["metadata"]["purpose"])
        self.assertEqual(author["sources"], request["sources"])
        measured = next(node for node in report["pages"][0]["candidates"][0]["layout_report"]["nodes"] if node["id"] == "proportioned-shape")
        self.assertAlmostEqual(measured["frame"][2] / measured["frame"][3], 8)

    def test_storybook_grid_requests_generate_real_portable_previews(self):
        from presentation_storybook import _builtin_records, _component_previews, build_storybook
        from report_ppt import DEFAULT_TEMPLATE
        records = [record for record in _builtin_records(DEFAULT_TEMPLATE) if record["kind"] == "grid-pattern"]
        self.assertEqual(len(records), 7)
        for record in records:
            self.assertEqual(record["mode"], "computed")
            self.assertEqual(record["invocation"]["mode"], "grid")
            self.assertEqual(record["invocation"]["request"]["pages"][0]["patterns"], [record["id"]])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _component_previews(records, root / "compiled", DEFAULT_TEMPLATE)
            self.assertTrue(all(Path(record["preview"]["image"]).is_file() for record in records))
            build_storybook(None, root / "site", include_builtin=False, extra_records=records)
            text = (root / "site/data/chunk-0000.js").read_text(encoding="utf-8")
            portable = json.loads(text.split("=", 1)[1].rstrip(";\n"))
            for record in portable:
                self.assertTrue((root / "site" / record["preview"]["image"]).is_file())
                self.assertEqual(record["invocation"]["mode"], "grid")
            frontend = (root / "site/storybook.js").read_text(encoding="utf-8")
            self.assertIn('if(mode==="grid")', frontend)
            self.assertIn('grid-compose --input request.json --output author.json --report grid-report.json', frontend)

    @unittest.skipUnless(shutil.which("node"), "Node required for actual browser palette binding")
    def test_grid_browser_palette_preserves_request_content(self):
        script = "const assert=require('node:assert/strict');const {applyPalette}=require(process.argv[1]);const x={pages:[{groups:[{id:'group'}]}]};const y=applyPalette(x,'grid','carbon-teal');assert.equal(y.brief.palette_id,'carbon-teal');assert.deepEqual(x.pages,y.pages);assert.equal(x.brief,undefined);"
        run = subprocess.run(["node", "-e", script, str(SOURCE / "assets/storybook/storybook-requests.js")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
