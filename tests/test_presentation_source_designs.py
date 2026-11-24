"""Source derivations preserve editable geometry and declare real constraints."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src/shared/scripts"))
from presentation_source_designs import (derive_source_designs, source_design_catalog,
                                       instantiate_source_design_block, withdrawn_source_designs)
from presentation_library import profile_identity
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template


class SourceDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name) / "derived"
        cls.root, cls.catalog, _ = load_template()
        cls.original = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in
                        (DEFAULT_TEMPLATE / "templates/source-geometry").glob("*.svg")}
        cls.request = {"source_design_version": "0.1", "pages": [
            {"id": "dense", "family": "source-house", "variant": "page-04"},
            {"id": "vectors", "family": "source-circular", "variant": "page-16"},
            {"id": "raster", "family": "source-architecture", "variant": "page-01"},
            {"id": "same-source-second", "family": "source-house", "variant": "page-04"}]}
        cls.author, cls.report = derive_source_designs(cls.request, output_template=cls.out)
        _, cls.derived, _ = load_template(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_catalog_contains_only_95_retained_sources(self):
        records = source_design_catalog()
        self.assertEqual(95, len(records))
        self.assertEqual(95, len({record["id"] for record in records}))
        self.assertEqual(33, len(withdrawn_source_designs()))
        self.assertEqual(95, len(self.original))
        self.assertTrue(all(record["id"].startswith("design.source-") for record in records))
        for path, digest in self.original.items():
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
            copy_path = self.out / path.relative_to(DEFAULT_TEMPLATE)
            self.assertEqual(digest, hashlib.sha256(copy_path.read_bytes()).hexdigest())

    def test_withdrawn_definitions_and_unshared_assets_are_physically_absent(self):
        for record in withdrawn_source_designs():
            family, variant = record["id"].removeprefix("design.").split("/")
            self.assertNotIn(variant, self.catalog["families"][family]["variants"])
            source_id = record["source_page_id"]
            for relative in (f"templates/source-geometry/{source_id}.svg",
                             f"templates/prototypes/source-{source_id}.svg",
                             f"docs/source-pages/{source_id}.md"):
                self.assertFalse((DEFAULT_TEMPLATE / relative).exists(), relative)
                self.assertFalse((self.out / relative).exists(), relative)

    def test_all_retained_variant_records_preserved(self):
        for family_id, family in self.catalog["families"].items():
            for variant_id, original in family["variants"].items():
                self.assertEqual(original, self.derived["families"][family_id]["variants"][variant_id])

    def test_normal_authors_profile_and_repeated_source_instances(self):
        self.assertEqual(profile_identity(), self.author["brief"]["design_profile"])
        self.assertEqual(["dense", "vectors", "raster", "same-source-second"], [p["id"] for p in self.author["pages"]])
        first, second = self.author["pages"][0], self.author["pages"][3]
        self.assertNotEqual(first["template"]["variant"], second["template"]["variant"])
        self.assertTrue(all(p["kind"] == "template" for p in self.author["pages"]))

    def test_derived_geometry_has_no_gradients_or_hidden_images(self):
        for page in self.author["pages"]:
            params = page["template"]
            variant = self.derived["families"][params["family"]]["variants"][params["variant"]]
            root = ET.parse(self.out / variant["geometry"]).getroot()
            tags = [node.tag.rsplit("}", 1)[-1] for node in root.iter()]
            self.assertFalse(set(tags) & {"linearGradient", "radialGradient", "image"})
            self.assertFalse(any("url(#ggrad" in value for node in root.iter() for value in node.attrib.values()))

    def test_original_native_paths_are_retained(self):
        for page in self.author["pages"]:
            params = page["template"]
            variant = self.derived["families"][params["family"]]["variants"][params["variant"]]
            original = self.catalog["families"][params["family"]]["variants"][variant["derived_source_design"]["source_variant"]]
            before = [n.get("d") for n in ET.parse(DEFAULT_TEMPLATE / original["geometry"]).getroot().iter() if n.tag.endswith("}path")]
            after = [n.get("d") for n in ET.parse(self.out / variant["geometry"]).getroot().iter() if n.tag.endswith("}path")]
            self.assertTrue(all(path in after for path in before))

    def test_floor_prose_semantics_and_full_visible_envelope(self):
        for page in self.report["pages"]:
            for field in page["fields"]:
                self.assertGreaterEqual(field["font_pt"], 9)
                if field["role"] == "body":
                    self.assertGreaterEqual(field["font_pt"], 14)
                self.assertGreaterEqual(field["frame"][3], field["required_envelope_height"])
                self.assertGreaterEqual(field["ink"]["contrast"], 4.5)

    def test_replacement_content_remeasures_without_shrinking(self):
        source = self.catalog["families"]["source-house"]["variants"]["page-01"]
        content = copy.deepcopy(source["prototype_content"])
        content["nodes"]["shape_114"] = "这里保留完整说明文字并验证更新内容之后实际宽度会计算更多的行"
        with tempfile.TemporaryDirectory() as temp:
            author, report = derive_source_designs({"source_design_version": "0.1", "pages": [
                {"family": "source-house", "variant": "page-01", "content": content}]}, output_template=Path(temp) / "derived")
        field = next(f for f in report["pages"][0]["fields"] if f["field"] == "shape_114")
        self.assertEqual(14, field["font_pt"])
        self.assertGreater(field["frame"][3], field["original_frame"][3])
        self.assertEqual(content, author["pages"][0]["template"]["content"])

    def test_existing_output_is_not_replaced(self):
        with self.assertRaisesRegex(TemplateInputError, "already exists"):
            derive_source_designs(self.request, output_template=self.out)

    def test_user_withdrawn_designs_reject_new_instantiation(self):
        for record in withdrawn_source_designs():
            with self.assertRaisesRegex(TemplateInputError, "withdrawn by user request"):
                instantiate_source_design_block({"design_block_version":"0.1","design":record["id"]})

    def _render_region(self, width, height):
        from presentation_library import profile_path
        from presentation_svg import SceneRenderer
        from presentation_composition import expand_page
        from presentation_document import resolve_text, resolve_value
        _,_,tokens=load_template(tokens=profile_path())
        block,_=instantiate_source_design_block({"design_block_version":"0.1","design":"design.source-circular/page-13",
                                                 "id":"region","include_heading":False})
        element={**block["element"],"id":"region","frame":[48,140,width,height]}
        page=expand_page({"id":"region-probe","elements":[element]}, {}, [1280,720],tokens)
        return SceneRenderer(page,tokens,None,resolve_text,resolve_value,{}).render()

    def test_source_region_measures_parent_frame_without_font_scaling(self):
        svg,mapping,assets=self._render_region(550,300)
        root=ET.fromstring(svg)
        texts=[n for n in root.iter() if n.tag.endswith("}text")]
        self.assertEqual(17,len(texts))
        self.assertTrue(all(float(n.get("font-size"))>=12 for n in texts))
        self.assertTrue(any(n.tag.endswith("}path") for n in root.iter()))
        self.assertFalse(any(n.tag.endswith("}image") for n in root.iter()))
        self.assertEqual(len(mapping),18)
        invisible = root.find(".//*[@data-htr-source-ref='slide:8']")
        self.assertIsNotNone(invisible)
        self.assertEqual("#FFFFFF", invisible.get("fill"))

    def test_too_small_parent_rejects_instead_of_shrinking(self):
        with self.assertRaises(TemplateInputError) as error:
            self._render_region(120,50)
        self.assertIn(getattr(error.exception,"diagnostic",{}).get("code"),
                      {"source_region_text_capacity","source_region_text_overlap"})

    def test_normal_computed_cli_exports_source_region_with_registered_chart(self):
        block,_=instantiate_source_design_block({"design_block_version":"0.1","design":"design.source-circular/page-13","id":"source"})
        author={"schema_version":"0.1","project_id":"source-native-regression","revision":1,
                "brief":{"design_profile":profile_identity(),"palette_id":"report-default"},"facts":{},"sources":[],
                "pages":[{"id":"mixed","kind":"layout","layout_version":"0.1","title":"原生源结构与图表",
                          "layout":{"id":"root","type":"grid","padding":48,"columns":[{"fr":1},{"fr":1}],"gap":24,"align":"stretch","children":[
                              {"id":block["id"],**block["layout"]},
                              {"id":"chart","type":"leaf","aspect_ratio":1.35,"element":{"type":"chart","asset":"chart.line",
                               "data":{"categories":["甲","乙","丙"],"series":[{"name":"合成示例","values":[10,20,30]}],"unit":"件","scope":"测试"},
                               "options":{"title":"合成趋势"}}}]}}]}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); input_path=root/"author.json";pptx=root/"result.pptx"
            input_path.write_text(json.dumps(author,ensure_ascii=False),encoding="utf-8")
            result=subprocess.run([sys.executable,"-B","-X","utf8",str(SCRIPTS/"report_engine.py"),"build","--input",str(input_path),
                                   "--output",str(root/"build"),"--geometry-policy","computed","--pptx",str(pptx)],capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(0,result.returncode,result.stdout+result.stderr)
            receipt=json.loads(result.stdout)
            self.assertEqual("pass",receipt["check_status"])
            self.assertEqual({"chart.line":1},receipt["asset_usage"]["chart_assets"])
            with zipfile.ZipFile(pptx) as archive:
                slide=ET.fromstring(archive.read("ppt/slides/slide1.xml"))
            tags=[node.tag.rsplit("}",1)[-1] for node in slide.iter()]
            self.assertIn("grpSp",tags)
            self.assertNotIn("pic",tags)
            self.assertNotIn("gradFill",tags)


if __name__ == "__main__":
    unittest.main()
