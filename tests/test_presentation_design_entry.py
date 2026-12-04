"""Public derived-design discovery and compose/build preserve old prototypes."""
import copy
import hashlib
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
from presentation_designs import design_catalog, compose_design_document
from presentation_library import library
from presentation_storybook import _builtin_records, _design_previews, build_storybook
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError
from presentation_source_designs import withdrawn_source_designs
ACTIVE_DESIGN_COUNT = 170 - len(withdrawn_source_designs())


class DesignEntryTests(unittest.TestCase):
    def cli(self, root, *args):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"), *map(str, args)],
                                cwd=root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_discovery_keeps_originals_and_declares_two_real_methods(self):
        records = design_catalog()
        self.assertEqual(len(records), ACTIVE_DESIGN_COUNT)
        self.assertEqual(len({r["source_id"] for r in records}), ACTIVE_DESIGN_COUNT)
        self.assertEqual(sum(r["derivation_method"] == "measured-layout" for r in records), 42)
        self.assertEqual(sum(r["derivation_method"] == "source-anchor" for r in records), ACTIVE_DESIGN_COUNT - 42)
        found, offset = [], 0
        while True:
            page = library(kind="template-design", limit=100, offset=offset)
            found.extend(r["id"] for r in page["items"])
            if page["next_offset"] is None:
                break
            offset = page["next_offset"]
        self.assertEqual(set(found), {r["id"] for r in records})
        self.assertEqual(len(found), len(set(found)))
        self.assertEqual(library(kind="template")["total"], ACTIVE_DESIGN_COUNT)
        record = library(identifier="design.parallel/columns-3")
        self.assertEqual(record["source_id"], "template.parallel/columns-3")
        self.assertEqual(record["example"]["pages"][0]["design"], record["id"])

    def test_normal_measured_cli_and_explicit_next_build_command(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = design_catalog("design.parallel/columns-3")["example"]
            (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
            result = self.cli(root, "design-compose", "--input", root / "request.json", "--output", root / "author.json", "--report", root / "report.json")
            self.assertEqual(result["build_template"], str(DEFAULT_TEMPLATE.resolve()))
            author = json.loads((root / "author.json").read_text(encoding="utf-8"))
            self.assertEqual(author["pages"][0]["kind"], "layout")
            self.assertEqual(author["brief"]["palette_id"], "classic")
            self.assertEqual(author["brief"]["design_profile"]["id"], "report-14pt")
            self.cli(root, "build", "--input", root / "author.json", "--output", root / "built", "--geometry-policy", "computed")
            svg = next((root / "built/svg_output").glob("*.svg"))
            self.assertFalse(any(node.tag.rsplit("}", 1)[-1] in {"linearGradient", "radialGradient"} for node in ET.parse(svg).iter()))
            # Authors composed before field targets were recorded retain their source.
            author["pages"][0]["template_design_source"].pop("field_targets")
            (root / "previous-author.json").write_text(json.dumps(author), encoding="utf-8")
            self.cli(root, "build", "--input", root / "previous-author.json", "--output", root / "previous", "--geometry-policy", "computed")
            previous = json.loads((root / "previous/engine-receipt.json").read_text(encoding="utf-8"))
            declared = previous["pages"][0]["template_design_sources"][0]
            self.assertEqual(declared["id"], "design.parallel/columns-3")
            self.assertEqual(declared["evidence"], "replayed-measured-layout")
            self.assertEqual(declared["field_target_source"], "replay")
            self.assertTrue(any(field["observed"] for field in declared["field_targets"]))

    def test_mixed_source_and_measured_cli_keeps_order_and_uses_derived_template(self):
        original_catalog = DEFAULT_TEMPLATE / "templates/page-catalog.json"
        original_hash = hashlib.sha256(original_catalog.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            measured = design_catalog("design.parallel/columns-3")["example"]["pages"][0]
            source = design_catalog("design.source-house/page-01")["example"]["pages"][0]
            repeated = copy.deepcopy(source)
            source["id"], repeated["id"] = "source-one", "source-two"
            request = {"design_request_version": "0.1", "project_id": "mixed-designs", "pages": [source, measured, repeated]}
            (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
            result = self.cli(root, "design-compose", "--input", root / "request.json", "--output", root / "author.json",
                              "--report", root / "report.json", "--output-template", root / "derived")
            author = json.loads((root / "author.json").read_text(encoding="utf-8"))
            self.assertEqual([p["id"] for p in author["pages"]], [p["id"] for p in request["pages"]])
            self.assertNotEqual(author["pages"][0]["template"]["variant"], author["pages"][2]["template"]["variant"])
            self.assertEqual(Path(result["build_template"]), (root / "derived").resolve())
            self.cli(root, "--template", root / "derived", "build", "--input", root / "author.json", "--output", root / "built", "--geometry-policy", "computed")
            receipt = json.loads((root / "built/engine-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["pages"][0]["template_design_sources"][0]["evidence"], "rendered-derived-template")
        self.assertEqual(hashlib.sha256(original_catalog.read_bytes()).hexdigest(), original_hash)

    def test_source_copy_required_and_unknown_design_fail_without_output(self):
        request = design_catalog("design.source-house/page-01")["example"]
        with self.assertRaisesRegex(TemplateInputError, "output-template"):
            compose_design_document(request)
        request["pages"][0]["design"] = "design.missing/nope"
        with self.assertRaisesRegex(TemplateInputError, "unknown"):
            compose_design_document(request)

    def test_two_different_design_blocks_and_asset_chart_share_one_computed_page(self):
        from presentation_chart_assets import describe_chart_asset
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            blocks = []
            for number, identifier in enumerate(("design.parallel/columns-2", "design.timeline/vertical-3")):
                request = design_catalog(identifier)["block_request"]
                request["id"] = "module-" + str(number)
                input_path = root / f"input-{number}.json"
                input_path.write_text(json.dumps(request), encoding="utf-8")
                self.cli(root, "design-block", "--input", input_path, "--output", root / f"block-{number}.json", "--report", root / f"report-{number}.json")
                block = json.loads((root / f"block-{number}.json").read_text(encoding="utf-8"))
                self.assertNotIn("id", block["layout"])
                self.assertEqual(block["layout"]["metadata"]["template_design_source"]["id"], identifier)
                blocks.append(block)
            chart = describe_chart_asset("chart.column")["grid_block"]
            request = {"grid_request_version": "0.1", "project_id": "mixed-design-blocks",
                       "pages": [{"id": "combined", "title": "Synthetic design modules and chart", "patterns": ["grid.G02"],
                                  "groups": [{"id": "left", "role": "peer", "blocks": [blocks[0], chart]},
                                             {"id": "right", "role": "peer", "blocks": [blocks[1]]}]}]}
            (root / "grid.json").write_text(json.dumps(request), encoding="utf-8")
            self.cli(root, "grid-compose", "--input", root / "grid.json", "--output", root / "author.json", "--report", root / "grid-report.json")
            self.cli(root, "build", "--input", root / "author.json", "--output", root / "built", "--geometry-policy", "computed")
            receipt = json.loads((root / "built/engine-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["page_count"], 1)
            self.assertEqual(receipt["asset_usage"]["chart_assets"], {"chart.column": 1})
            self.assertEqual(receipt["asset_usage"]["template_designs"], {"design.parallel/columns-2": 1, "design.timeline/vertical-3": 1})
            self.assertEqual(len(receipt["pages"][0]["template_design_sources"]), 2)
            page = receipt["pages"][0]
            self.assertIn("grid", page)
            for source in page["template_design_sources"]:
                self.assertEqual(source["scope"], "layout-block")
                self.assertTrue(any(field["observed"] for field in source["field_targets"]))

    def test_storybook_design_invocations_previews_and_count_scope(self):
        records = list(_builtin_records(DEFAULT_TEMPLATE))
        designed = [r for r in records if r["kind"] == "template-design"]
        self.assertEqual(len(designed), ACTIVE_DESIGN_COUNT)
        self.assertEqual(len(records), len({r["id"] for r in records}))
        selected = [next(r for r in designed if r["id"] == "design.parallel/columns-3")]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _design_previews(selected, root / "previews", DEFAULT_TEMPLATE)
            self.assertTrue(Path(selected[0]["preview"]["image"]).is_file())
            build_storybook(None, root / "site", include_builtin=False, extra_records=selected)
            index = json.loads((root / "site/data/index.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip(";\n"))
            self.assertEqual(index["template_designs"]["unique_derivation_sources"], 1)
        anchored = next(r for r in designed if r["derivation_method"] == "source-anchor")
        self.assertTrue(anchored["invocation"]["requires_template_copy"])

    def test_relocated_complete_package_design_compose_and_build_from_unrelated_cwd(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("design_test_packager", PROJECT / "tools/package_skills.py")
        packager = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(packager)
        payload = packager.expected_packages(PROJECT)["how-to-report"]
        for path in ("scripts/presentation_designs.py", "scripts/presentation_template_designs.py", "scripts/presentation_source_designs.py",
                     "assets/design-system/source-designs.json", "assets/design-system/source-design-icons/cloud-upload.svg"):
            self.assertIn(path, payload)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            installed, work = root / "installed-skill", root / "work"
            work.mkdir()
            for relative, raw in payload.items():
                target = installed / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            cli = installed / "scripts/report_engine.py"
            request = design_catalog("design.source-house/page-01")["example"]
            measured = design_catalog("design.parallel/columns-2")["example"]["pages"][0]
            request["pages"].append(measured)
            (work / "request.json").write_text(json.dumps(request), encoding="utf-8")
            for args in (("design-compose", "--input", "request.json", "--output", "author.json", "--report", "report.json", "--output-template", "derived"),
                         ("--template", "derived", "build", "--input", "author.json", "--output", "built", "--geometry-policy", "computed")):
                result = subprocess.run([sys.executable, "-B", str(cli), *args], cwd=work, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            author = json.loads((work / "author.json").read_text(encoding="utf-8"))
            self.assertNotIn(str(PROJECT), json.dumps(author))
            receipt = json.loads((work / "built/engine-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["page_count"], 2)
            self.assertEqual(sum(receipt["asset_usage"]["template_designs"].values()), 2)
            self.assertIn("assets/design-system/source-designs.json", receipt["data_dependencies"])


if __name__ == "__main__":
    unittest.main()
