"""Contract, source retention and measured-capacity checks for derived designs."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skill-src/how-to-report"
sys.path.insert(0, str(SOURCE / "scripts"))
sys.path.insert(0, str(ROOT / "skill-src/shared/scripts"))
from presentation_template_designs import template_design_catalog, instantiate_template_design, instantiate_template_design_block, TemplateDesignError
from presentation_compiler import build_project
from presentation_palette import describe_palette
from report_ppt import load_template


def walk(node):
    yield node
    for child in node.get("children", []):
        yield from walk(child)


class TemplateDesignTests(unittest.TestCase):
    def request(self, fid="parallel", vid="columns-3"):
        _, catalog, _ = load_template()
        family = catalog["families"][fid]
        variant = family["variants"][vid]
        content = deepcopy(family["prototype_content"])
        content.update(deepcopy(variant.get("prototype_content", {})))
        key = family.get("array_key")
        if key:
            content[key] = content[key][:variant["capacity"]]
        return {"design_request_version": "0.1", "project_id": "design-test", "pages": [
            {"id": "sample", "design": f"design.{fid}/{vid}", "content": content, "config": {"show_page_number": False}}]}

    def test_discovery_keeps_all_19_active_source_identities_and_capacities(self):
        records = template_design_catalog()
        self.assertEqual(19, len(records))
        self.assertEqual(9, len({r["family"] for r in records}))
        self.assertEqual(19, len({r["source_id"] for r in records}))
        for record in records:
            self.assertTrue((SOURCE / record["source_prototype"]).is_file())
            self.assertIn("content_schema", record)
            self.assertIn("capacity", record)
        with self.assertRaisesRegex(ValueError, "unsupported"):
            template_design_catalog("design.source-house/p01")

    def test_capacity_rejects_without_deleting_or_shrinking(self):
        request = self.request("parallel", "columns-2")
        request["pages"][0]["content"]["items"].append(deepcopy(request["pages"][0]["content"]["items"][0]))
        with self.assertRaises(TemplateDesignError) as error:
            instantiate_template_design(request)
        self.assertIn("capacity", str(error.exception))
        self.assertFalse(error.exception.report["valid"])
        self.assertEqual(len(request["pages"][0]["content"]["items"]), 3)

    def test_fact_reference_remains_live_in_numeric_metric(self):
        request = self.request("kpi", "cards-3")
        request["facts"] = {"value": {"value": 1234.5}}
        request["pages"][0]["content"]["metrics"][0].update(value={"ref": "value"}, decimals=1)
        author, _ = instantiate_template_design(request)
        value = next(n["element"]["text"] for n in walk(author["pages"][0]["layout"]) if n["id"] == "sample--metrics-0-value")
        self.assertEqual(value, {"ref": "value", "format": ",.1f"})

    def test_reusable_blocks_have_no_page_fill_and_retain_source_provenance(self):
        record = template_design_catalog("design.parallel/columns-2")
        request = record["block_example"]
        request["content"]["source"] = "合成来源，完整保留"
        block, report = instantiate_template_design_block(request)
        self.assertEqual(block["id"], request["id"])
        self.assertNotIn("id", block["layout"])
        self.assertNotIn("grow", block["layout"])
        self.assertNotIn("justify", block["layout"])
        self.assertEqual(block["layout"]["metadata"]["template_design_source"]["content"], request["content"])
        self.assertEqual(report["geometry"], "not_measured_parent_width")
        self.assertTrue(any(n.get("element", {}).get("text") == request["content"]["source"] for n in walk(block["layout"])))

    def test_two_design_blocks_and_registered_chart_fit_one_measured_page(self):
        from presentation_grid_planner import plan_grid_document
        request = json.loads((SOURCE / "assets/design-system/examples/template-design-composition.json").read_text(encoding="utf-8"))
        author, report = plan_grid_document(request)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(len(author["pages"]), 1)
        nodes = list(walk(author["pages"][0]["layout"]))
        designs = [n["metadata"]["template_design_source"]["id"] for n in nodes if "template_design_source" in n.get("metadata", {})]
        self.assertEqual(designs, ["design.parallel/columns-2", "design.comparison/pairs-2"])
        self.assertTrue(any(n.get("element", {}).get("asset") == "chart.lollipop" for n in nodes))

    def test_icon_geometry_staged_portably_and_native_build_has_no_gradients(self):
        request = self.request()
        request["pages"][0]["content"]["items"][0]["icon_key"] = "document"
        with tempfile.TemporaryDirectory(prefix="template-design-") as directory:
            base = Path(directory)
            author, report = instantiate_template_design(request, asset_root=base / "assets")
            dependency = report["pages"][0]["asset_dependencies"][0]
            self.assertTrue((base / "assets" / dependency["path"]).is_file())
            build_project(author, base / "project", asset_root=base / "assets", geometry_policy="computed")
            svgs = list((base / "project").glob("**/*.svg"))
            self.assertTrue(svgs)
            for path in svgs:
                xml = ET.parse(path)
                self.assertFalse(any(n.tag.rsplit("}", 1)[-1].endswith("Gradient") for n in xml.iter()))
                for text in xml.iter("{http://www.w3.org/2000/svg}text"):
                    if "".join(text.itertext()).strip():
                        self.assertGreaterEqual(float(text.get("font-size", 1000)) * .75, 14 - 1e-6)


if __name__ == "__main__":
    unittest.main()
