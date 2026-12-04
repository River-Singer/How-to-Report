"""Portable source-page publication, owner isolation and actual installed CLI."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/"skill-src/how-to-report/scripts"))
sys.path.insert(0,str(PROJECT/"tools"))
import presentation_native as n
import presentation_native_catalog as c
from test_presentation_native import native_fixture, rels, xml_semantics

PAGE="native:business-blue:p0250:page"
SOURCE_HASH="4a83d9afa5966861e7fc08db077ebc1ba71d3e678f0814d947615578d6bd6b72"


class PreferredNativeArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="htr-preferred-native-")
        self.root=Path(self.temp.name)

    def tearDown(self):self.temp.cleanup()

    def fixture_catalog(self,sid="business-blue",two_pages=False):
        path=self.root/"source.pptx";parts=native_fixture(path)
        if two_pages:
            parts["ppt/slides/slide2.xml"]=parts["ppt/slides/slide1.xml"]
            parts["ppt/slides/_rels/slide2.xml.rels"]=parts["ppt/slides/_rels/slide1.xml.rels"]
            parts["ppt/presentation.xml"]=parts["ppt/presentation.xml"].replace(b'</p:sldIdLst>',b'<p:sldId id="257" r:id="rId3"/></p:sldIdLst>')
            parts["ppt/_rels/presentation.xml.rels"]=rels(("rId1","slide","slides/slide1.xml"),("rId2","font","fonts/font1.fntdata"),("rId3","slide","slides/slide2.xml"))
            with ZipFile(path,"w",ZIP_DEFLATED) as archive:
                for name,payload in parts.items():archive.writestr(name,payload)
        project=self.root/"source-project";n.extract_native_project(path,project)
        catalog=self.root/"external-catalog";c.build_native_catalog([{"id":sid,"project":str(project)}],catalog)
        return catalog

    def test_published_page_retains_native_configuration_and_only_one_slide(self):
        owner,data=c._catalog(c.DEFAULT_NATIVE_CATALOG)
        source=data["sources"][0]
        self.assertEqual(source["source_sha256"],SOURCE_HASH)
        self.assertEqual([p["number"] for p in source["pages"]],[250])
        page=c.describe_native_asset(None,PAGE)
        self.assertEqual(page["structure_fingerprint"],"8f11bc3d31cbad3c494aa43138bffaf14e9d5b69dbdfb92a3ebb2e8af8470491")
        self.assertFalse(page["capabilities"]["automatic_reflow"])
        self.assertEqual([a["id"] for a in c.list_native_assets()["items"]],[PAGE])
        self.assertEqual(c.list_native_assets(include_hidden=True)["total"],39)
        self.assertEqual(len(page["capabilities"]["text_slots"]),113)
        self.assertFalse(Path(page["preview"]["image"]).is_absolute())
        self.assertTrue((owner/page["preview"]["image"]).is_file())
        pack=c._Pack(owner,source)
        try:
            self.assertEqual([r["number"] for r in pack.manifest["slides"]],[250])
            self.assertEqual(len(pack.parts),17)
            for part in pack.manifest["parts"]:
                if part["kind"]=="xml":
                    self.assertEqual(part["source_tree_sha256"],n._tree_hash(pack.tree(part["name"])))
            out=self.root/"original.pptx";receipt=c.instantiate_native_assets(None,[PAGE],out)
            self.assertEqual(receipt["source_assets"][0]["source_sha256"],SOURCE_HASH)
            self.assertEqual(receipt["source_assets"][0]["pack_sha256"],source["pack_sha256"])
            self.assertIsNone(receipt["layout"])
            with ZipFile(out) as archive:
                self.assertEqual([name for name in archive.namelist() if name.startswith("ppt/slides/") and name.endswith(".xml")],["ppt/slides/slide250.xml"])
                for name in ("ppt/slides/slide250.xml","ppt/theme/theme1.xml","ppt/tableStyles.xml"):
                    self.assertEqual(xml_semantics(archive.read(name)),xml_semantics(n._xml_bytes(pack.tree(name))),name)
                slide=ET.fromstring(archive.read("ppt/slides/slide250.xml"))
                self.assertEqual(len(slide.findall(f'.//{{{n.A}}}tbl/{{{n.A}}}tr')),9)
                self.assertEqual(len(slide.findall(f'.//{{{n.A}}}tblGrid/{{{n.A}}}gridCol')),15)
        finally:pack.close()

    def test_subset_helper_preserves_source_number_and_omits_other_page(self):
        external=self.fixture_catalog("fixture",two_pages=True)
        original=(external/"catalog.json").read_bytes()
        out=self.root/"subset"
        c.archive_native_page(external,"native:fixture:p0002:page",out,
                              preview=c.DEFAULT_NATIVE_CATALOG.parent/"previews/business-blue-p0250.png")
        self.assertEqual((external/"catalog.json").read_bytes(),original)
        owner,data=c._catalog(out);pack=c._Pack(owner,data["sources"][0])
        try:
            self.assertEqual([s["number"] for s in pack.manifest["slides"]],[2])
            self.assertIn("ppt/slides/slide2.xml",pack.parts)
            self.assertNotIn("ppt/slides/slide1.xml",pack.parts)
        finally:pack.close()
        # The sparse source number remains executable after its source project disappears.
        (self.root/"source-project").rename(self.root/"unavailable-source")
        receipt=c.instantiate_native_assets(out,["native:fixture:p0002:page"],self.root/"subset.pptx")
        self.assertEqual(receipt["status"],"pass")
        with ZipFile(self.root/"subset.pptx") as archive:self.assertIn("ppt/slides/slide2.xml",archive.namelist())

    def test_same_source_id_at_different_roots_uses_each_real_owner(self):
        external=self.fixture_catalog()
        # This external source has the same source_id but different, non-overlapping pages.
        atom=next(a for _,_,a in c.load_native_assets(external) if a["slide_number"]==1 and a["object_id"]=="5")
        bundled=next(a for _,_,a in c.load_native_assets() if a["kind"]=="atom" and a["executable"] and a["bbox_emu"] and min(a["bbox_emu"][2:])>0 and not a["capabilities"]["text_slots"])
        receipt=c.instantiate_native_assets(external,[atom["id"],bundled["id"]],self.root/"owners.pptx")
        self.assertEqual(len(receipt["layout"]["items"]),2)
        self.assertNotEqual(receipt["source_assets"][0]["source_sha256"],receipt["source_assets"][1]["source_sha256"])
        self.assertEqual(receipt["source_assets"][1]["source_sha256"],SOURCE_HASH)

    def test_same_source_id_different_pack_cannot_bypass_embedded_font_boundary(self):
        shape='<p:sp><p:nvSpPr><p:cNvPr id="7" name="Embedded font text"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1000000" cy="500000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="1400"><a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:latin typeface="Synthetic"/></a:rPr><a:t>Readable</a:t></a:r></a:p></p:txBody></p:sp>'
        source=self.root/"font-source.pptx";native_fixture(source,extra_shape=shape)
        project=self.root/"font-project";n.extract_native_project(source,project)
        external=self.root/"font-catalog";c.build_native_catalog([{"id":"business-blue","project":str(project)}],external)
        text=next(a for _,_,a in c.load_native_assets(external) if a["slide_number"]==1 and a["object_id"]=="7")
        bundled=next(a for _,_,a in c.load_native_assets() if a["kind"]=="atom" and a["executable"] and a["bbox_emu"] and min(a["bbox_emu"][2:])>0 and not a["capabilities"]["text_slots"])
        self.assertEqual(text["source_id"],bundled["source_id"])
        output=self.root/"foreign-fonts.pptx"
        with self.assertRaisesRegex(ValueError,"cross-source embedded fonts"):
            c.instantiate_native_assets(external,[bundled["id"],text["id"]],output)
        self.assertFalse(output.exists())
        # The same actual pack still retains its presentation-level font closure.
        local=next(a for _,_,a in c.load_native_assets(external) if a["slide_number"]==1 and a["object_id"]=="5")
        valid=self.root/"same-owner.pptx"
        c.instantiate_native_assets(external,[text["id"],local["id"]],valid)
        with ZipFile(valid) as archive:
            self.assertIn("ppt/fonts/font1.fntdata",archive.namelist())

    def test_identical_ids_dedupe_to_external_owner_and_conflicts_reject_without_output(self):
        external=self.root/"copy";shutil.copytree(c.DEFAULT_NATIVE_CATALOG.parent,external)
        rows=c.load_native_assets(external)
        self.assertEqual(len(rows),39)
        self.assertEqual(next(root for root,_,a in rows if a["id"]==PAGE),external.resolve())
        catalog=json.loads((external/"catalog.json").read_bytes())
        record=catalog["sources"][0]["pages"][0]
        page=json.loads((external/record["index"]).read_bytes())
        page["assets"][0]["capabilities"]["text_slots"][0]["text"]="changed same structure"
        payload=c._json(page);(external/record["index"]).write_bytes(payload)
        record["sha256"]=hashlib.sha256(payload).hexdigest()
        (external/"catalog.json").write_bytes(c._json(catalog))
        with self.assertRaisesRegex(ValueError,"conflicting native asset identity"):
            c.instantiate_native_assets(external,[PAGE],self.root/"must-not-exist.pptx")
        self.assertFalse((self.root/"must-not-exist.pptx").exists())

    def test_installed_cli_after_package_move_without_external_catalog(self):
        import package_skills
        payload=package_skills.expected_packages(PROJECT)["how-to-report"]
        initial=self.root/"installation-before-move"
        for relative,data in payload.items():
            path=initial/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        installed=self.root/"relocated-skill";initial.rename(installed)
        script=installed/"scripts/report_engine.py"
        def run(*args):
            result=subprocess.run([sys.executable,"-X","utf8",str(script),*map(str,args)],cwd=self.root,text=True,encoding="utf-8",capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            return json.loads(result.stdout)
        asset=run("catalog",PAGE)
        self.assertEqual(asset["id"],PAGE)
        self.assertFalse(Path(asset["preview"]["image"]).is_absolute())
        request=self.root/"request.json";request.write_text(json.dumps({"asset_ids":[PAGE]}),encoding="utf-8")
        receipt=run("catalog-build","--request",request,"--pptx",self.root/"installed.pptx")
        self.assertEqual(receipt["part_count"],17)
        self.assertEqual(receipt["source_assets"][0]["source_sha256"],SOURCE_HASH)
        self.assertFalse(receipt["automatic_text_reflow"])
        # The preference does not make a native page an author/computed layout asset.
        with self.assertRaisesRegex(ValueError,"whole pages"):
            c.instantiate_native_assets(None,[PAGE,PAGE],self.root/"not-computed.pptx")
        slot=asset["capabilities"]["text_slots"][0]
        with self.assertRaisesRegex(ValueError,"longer text"):
            c.instantiate_native_assets(None,[PAGE],self.root/"longer.pptx",texts={PAGE:{slot["id"]:slot["text"]+"longer"}})


if __name__=="__main__":unittest.main()
