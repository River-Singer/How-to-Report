"""Parameter/template regressions using structural values, without model calls."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import report_ppt as ppt


class ReportPptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.catalog, cls.tokens = ppt.load_template()

    def document(self, family="kpi", variant="strip-4"):
        content = copy.deepcopy(self.catalog["families"][family]["prototype_content"])
        content.update(self.catalog["families"][family]["variants"][variant].get("prototype_content", {}))
        return {"schema_version": 1, "template_id": "business-blue-v1", "pages": [{"id": "structure", "family": family, "variant": variant, "content": content}]}

    def test_all_variants_bind_every_text_and_use_common_frames(self):
        total = 0
        for family_id, family in self.catalog["families"].items():
            for variant_id, variant in family["variants"].items():
                content = copy.deepcopy(family["prototype_content"])
                content.update(variant.get("prototype_content", {}))
                if family.get("array_key"):
                    key = family["array_key"]
                    content[key] = content[key][:variant["capacity"]]
                page = {"id": "structure", "family": family_id, "variant": variant_id, "content": content, "config": {**{key: self.catalog["config_defaults"][key] for key in family["config_fields"]}, **variant.get("config_defaults", {})}}
                svg, bindings, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
                self.assertEqual(svg, (self.root / "templates" / "prototypes" / variant["prototype"]).read_text(encoding="utf-8"))
                xml = ET.fromstring(svg)
                self.assertEqual(xml.get("viewBox"), "0 0 1280 720")
                self.assertEqual(xml.find(".//*[@id='canvas-background']").get("fill"), "#FFFFFF")
                self.assertEqual(bindings[0]["frame"], self.tokens["header"]["titleFrame"])
                self.assertEqual({text.get("id") for text in xml.findall(".//{*}text")}, {binding["selector"] for binding in bindings})
                for binding in bindings:
                    self.assertLessEqual(binding["min_length"], binding["max_length"])
                total += 1
        self.assertEqual(total, 19)

    def test_101_pages_keep_parameter_order_in_native_slides_and_notes(self):
        from zipfile import ZipFile
        import posixpath
        sys.path.insert(0, str(ROOT / "skill-src" / "shared" / "scripts"))
        import ppt_runtime as runtime
        document = self.document()
        example = document["pages"][0]
        document["pages"] = []
        for index in range(1, 102):
            page = copy.deepcopy(example)
            page["id"] = f"page-{index}"
            page["content"]["title"] = f"顺序第{index}页"
            page["notes"] = f"notes-{index}"
            document["pages"].append(page)
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "ordered"
            receipt = ppt.build_project(document, target)
            self.assertEqual(receipt["pages"][0]["svg"], "svg_output/001_page-1.svg")
            self.assertEqual(receipt["pages"][-1]["svg"], "svg_output/101_page-101.svg")
            runtime.check_project(target, self.tokens)
            output = Path(temporary) / "ordered.pptx"
            inspection = runtime.export_project(target, output, self.tokens)
            self.assertEqual(inspection["counts"]["slides"], 101)
            with ZipFile(output) as package:
                for index, slide in enumerate(inspection["slides"], 1):
                    page_number = next(shape for shape in slide["shapes"] if "page_number" in (shape["name"] or ""))
                    self.assertEqual(page_number["text"], [str(index)])
                    title = next(shape for shape in slide["shapes"] if "slot-text-title" in (shape["name"] or ""))
                    self.assertEqual(title["text"], [f"顺序第{index}页"])
                    slide_path = slide["part"]
                    relationship_path = posixpath.join(posixpath.dirname(slide_path), "_rels", posixpath.basename(slide_path) + ".rels")
                    relationships = ET.fromstring(package.read(relationship_path))
                    relation = next(item for item in relationships if item.get("Type", "").endswith("/notesSlide"))
                    self.assertNotEqual(relation.get("TargetMode"), "External")
                    note_path = posixpath.normpath(posixpath.join(posixpath.dirname(slide_path), relation.get("Target")))
                    note = ET.fromstring(package.read(note_path))
                    self.assertIn(f"notes-{index}", [node.text for node in note.findall(".//a:t", runtime.NS)])

    def test_unknown_variant_and_unknown_field_fail(self):
        doc = self.document()
        doc["pages"][0]["variant"] = "unknown"
        with self.assertRaisesRegex(ppt.TemplateInputError, "variant"):
            ppt.validate_document(doc, self.catalog, self.root)
        doc = self.document()
        doc["pages"][0]["content"]["unexpected"] = "text"
        with self.assertRaisesRegex(ppt.TemplateInputError, "unexpected"):
            ppt.validate_document(doc, self.catalog, self.root)

    def test_variant_capacity_is_enforced(self):
        with self.assertRaisesRegex(ppt.TemplateInputError, "capacity 3"):
            ppt.validate_document(self.document(variant="cards-3"), self.catalog, self.root)

    def test_title_character_range_and_whitespace(self):
        for value in [" ", "x" * 33, "\ud800", "bad\x01value"]:
            doc = self.document()
            doc["pages"][0]["content"]["title"] = value
            with self.assertRaises(ppt.TemplateInputError):
                ppt.validate_document(doc, self.catalog, self.root)

    def test_measured_overflow_fails_without_truncation(self):
        doc = self.document("cover", "split")
        doc["pages"][0]["content"]["subtitle"] = "说明" * 20
        page = ppt.validate_document(doc, self.catalog, self.root)["pages"][0]
        with self.assertRaisesRegex(ppt.TemplateInputError, "measured"):
            ppt.render_page(page, self.catalog, self.tokens, self.root)

    def test_token_changes_change_the_actual_svg(self):
        page = ppt.validate_document(self.document(), self.catalog, self.root)["pages"][0]
        first, _, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
        tokens = copy.deepcopy(self.tokens)
        tokens["theme"]["slots"]["accent1"] = "#5385C5"
        tokens["spacing"]["lg"] = 32
        second, _, _ = ppt.render_page(page, self.catalog, tokens, self.root)
        self.assertNotEqual(first, second)
        self.assertIn("#5385C5", second)

    def test_config_rejects_fields_for_other_families(self):
        doc = self.document()
        doc["pages"][0]["config"] = {"chart_type": "line"}
        with self.assertRaisesRegex(ppt.TemplateInputError, "do not apply"):
            ppt.validate_document(doc, self.catalog, self.root)

    def test_icon_and_page_number_configuration_reaches_svg(self):
        doc = self.document("parallel", "columns-3")
        doc["pages"][0]["content"]["items"][0]["icon_key"] = "team"
        page = ppt.validate_document(doc, self.catalog, self.root)["pages"][0]
        svg, bindings, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
        self.assertTrue(ET.fromstring(svg).findall(".//{*}path"))
        page["config"]["show_icons"] = False
        page["config"]["show_page_number"] = False
        svg, bindings, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
        self.assertFalse(ET.fromstring(svg).findall(".//{*}path"))
        self.assertEqual(next(item for item in bindings if item["field"] == "page_number")["text"], "")

    def test_private_copy_is_exact_and_rejects_existing_target(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "template"
            receipt = ppt.copy_template(self.root, output)
            self.assertGreater(receipt["files"], 70)
            self.assertEqual((output / "templates" / "tokens.json").read_bytes(), (self.root / "templates" / "tokens.json").read_bytes())
            with self.assertRaisesRegex(ppt.TemplateInputError, "exists"):
                ppt.copy_template(self.root, output)

    def test_build_is_external_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "report"
            receipt = ppt.build_project(self.document(), output)
            self.assertEqual(len(receipt["pages"]), 1)
            self.assertTrue((output / "parameter-receipt.json").is_file())
            with self.assertRaisesRegex(ppt.TemplateInputError, "exists"):
                ppt.build_project(self.document(), output)

    def test_docs_and_binding_receipts_are_current(self):
        receipt = ppt.read_json(self.root / "templates" / "text-bindings.json")
        self.assertEqual(receipt["tokens_sha256"], ppt.fingerprint(self.tokens))
        self.assertEqual(receipt["catalog_sha256"], ppt.fingerprint(self.catalog))
        self.assertEqual(receipt["pages_schema_sha256"], ppt.fingerprint(ppt.read_json(self.root / "templates" / "pages.schema.json")))
        self.assertEqual(len(receipt["variants"]), 19)

    def test_cover_uses_complete_source_arrow_with_uniform_scale(self):
        page = ppt.validate_document(self.document("cover", "arrow"), self.catalog, self.root)["pages"][0]
        svg, _, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
        arrow = next(node for node in ET.fromstring(svg).findall(".//{*}polygon") if node.get("id") == "cover-rising-arrow")
        points = [tuple(map(float, point.split(","))) for point in arrow.get("points").split()]
        self.assertEqual(len(points), 14)
        xs, ys = zip(*points)
        self.assertAlmostEqual((max(xs) - min(xs)) / (max(ys) - min(ys)), 11727179 / 6393179, places=4)
        self.assertGreater(min(xs), 48 + 1184 * .78)
        self.assertLessEqual(max(xs), 1232)
        self.assertEqual(points[0][1], points[-1][1])

    def test_parallel_two_and_four_cards_choose_matching_layouts(self):
        for count, variant in ((2, "columns-2"), (4, "grid-4")):
            doc = self.document("parallel", variant)
            doc["pages"][0].pop("variant")
            limits = self.catalog["families"]["parallel"]["variants"][variant]["item_text_limits"]
            doc["pages"][0]["content"]["items"] = [{"title": "中" * limits["title"], "body": "中" * limits["body"]} for _ in range(count)]
            page = ppt.validate_document(doc, self.catalog, self.root)["pages"][0]
            self.assertEqual(page["variant"], variant)
            svg, bindings, _ = ppt.render_page(page, self.catalog, self.tokens, self.root)
            cards = ET.fromstring(svg).findall(".//{*}rect")[1:]
            self.assertEqual(len(cards), count)
            self.assertTrue(all(binding["measured_height"] <= binding["frame"][3] for binding in bindings))
        doc = self.document("parallel", "columns-3")
        doc["pages"][0].pop("variant")
        self.assertEqual(ppt.validate_document(doc, self.catalog, self.root)["pages"][0]["variant"], "columns-3")


if __name__ == "__main__":
    unittest.main()
