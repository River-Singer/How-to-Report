"""Computed Classic table adapter and real editable native output."""
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
from report_ppt import load_template, TemplateInputError
from presentation_tables import table_catalog, measure_table, lower_table, render_table
from presentation_layout import lower_layout_page
from presentation_composition import expand_page, component_catalog
from presentation_svg import svg_node
from presentation_palette import classic_style
import ppt_runtime


def item():
    return {"id": "table", **copy.deepcopy(table_catalog()["example"])}


def gantt():
    return {"id": "schedule", "type": "component", "component": "table", "title": "Calendar intervals",
            "columns": ["Task", "Calendar"], "column_weights": [1, 4],
            "rows": [["A", ""], ["B", ""]], "compact": True,
            "gantt": {"column": 1, "start": "2026-12-30", "end": "2027-01-03", "intervals": [
                {"id": "a", "row": 0, "start": "2026-12-31", "end": "2027-01-01", "stroke_dash": "dash", "end_marker": "arrow"},
                {"id": "b", "row": 1, "start": "2027-01-03", "end": "2027-01-03", "color_role": "secondary"}]}}


class TableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_template()[2]

    def computed(self, value, facts=None, width=1200):
        value = copy.deepcopy(value)
        identifier = value.pop("id")
        page = {"id": "p", "kind": "layout", "layout_version": "0.1", "layout": {"id": "root", "type": "column", "padding": 40,
                "children": [{"id": identifier, "type": "leaf", "width": width, "sizing": "intrinsic", "element": value}]}}
        scene, report = lower_layout_page(page, facts or {}, [1280, 720], self.tokens)
        return expand_page(scene, facts or {}, [1280, 720], self.tokens)["elements"][0], report

    def export(self, lowered, folder, mutate=None):
        project = folder / "project"
        (project / "svg_output").mkdir(parents=True)
        svg = svg_node("svg", {"width": 1280, "height": 720, "viewBox": "0 0 1280 720",
            "data-pptx-master": "table-test", "data-pptx-master-name": "Table Test",
            "data-pptx-layout": "table-test", "data-pptx-layout-name": "Table Test"})
        svg_node("rect", {"id": "canvas", "x": 0, "y": 0, "width": 1280, "height": 720, "fill": "#FFFFFF"}, svg)
        svg.append(render_table(SimpleNamespace(identity=lambda value: {"id": value["id"]}), lowered))
        if mutate:
            mutate(svg)
        (project / "svg_output/01.svg").write_text(ET.tostring(svg, encoding="unicode"), encoding="utf-8")
        ppt_runtime.check_project(project, self.tokens)
        out = folder / "table.pptx"
        result = ppt_runtime.export_project(project, out, self.tokens)
        return out, result, svg

    def test_computed_native_table_dimensions_merge_fonts_and_rules(self):
        value = item(); before = copy.deepcopy(value)
        lowered, report = self.computed(value)
        self.assertEqual(value, before)
        self.assertEqual(component_catalog("table")["component_contract"], "0.1")
        measured = lowered["metadata"]["table_report"]
        self.assertAlmostEqual(measured["row_heights"][0], measured["base_row_height"])
        with tempfile.TemporaryDirectory() as temp:
            out, result, _ = self.export(lowered, Path(temp))
            self.assertEqual(result["native_objects"]["tables"], 1)
            with ZipFile(out) as z:
                root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
            ns = ppt_runtime.NS
            table = root.find(".//a:tbl", ns)
            self.assertIsNotNone(table)
            self.assertEqual(table.find("a:tr/a:tc", ns).get("gridSpan"), "2")
            self.assertTrue(all(int(v.get("sz")) >= 1200 for v in table.findall(".//a:rPr", ns)))
            self.assertEqual([n.text for n in table.findall(".//a:t", ns)], [c["text"] for c in measured["cells"]])
            self.assertAlmostEqual(sum(int(n.get("w")) for n in table.findall("a:tblGrid/a:gridCol", ns)), lowered["frame"][2]*9525, delta=2)
            self.assertAlmostEqual(sum(int(n.get("h")) for n in table.findall("a:tr", ns)), lowered["frame"][3]*9525, delta=3)
            self.assertIsNotNone(table.find("a:tr/a:tc/a:tcPr/a:lnL/a:noFill", ns))
            self.assertIsNotNone(table.findall("a:tr", ns)[2].find("a:tc/a:tcPr/a:lnB/a:solidFill", ns))

    def test_remeasurement_and_facts_preserve_source_refs(self):
        value=item(); value["rows"][0][1]={"ref": "copy"}; value["source_ref"]={"id":"source","revision":1}
        short,_=self.computed(value,{"copy":"Short"},width=600)
        long,_=self.computed(value,{"copy":"More detailed evidence and its explicit conditions. "*4},width=600)
        self.assertGreater(long["frame"][3], short["frame"][3])
        self.assertEqual(long["source_ref"],value["source_ref"])
        self.assertIn("explicit conditions",long["metadata"]["table_report"]["cells"][4]["text"])
        bigger=copy.deepcopy(value); bigger["font_size"]=22
        measured=measure_table(bigger,{"copy":"Short"},self.tokens,600)
        self.assertGreater(measured["natural_height"],short["frame"][3])

    def test_gantt_real_dates_and_overlays_survive_table_replacement(self):
        lowered,_=self.computed(gantt())
        report=lowered["metadata"]["table_report"]; first,last=report["overlays"]
        self.assertIn("2026-12-30 — 2027-01-03 (inclusive)", report["cells"][2]["text"])
        self.assertAlmostEqual((first["to"][0]-first["from"][0])/(last["to"][0]-last["from"][0]),2)
        with tempfile.TemporaryDirectory() as temp:
            out,_,svg=self.export(lowered,Path(temp))
            marker=next(v for v in svg.iter() if v.get("data-pptx-replace-with")=="table")
            self.assertFalse(any("interval" in v.get("id","") for v in marker.iter()))
            with ZipFile(out) as z: slide=ET.fromstring(z.read("ppt/slides/slide1.xml"))
            ns=ppt_runtime.NS
            self.assertEqual(len(slide.findall(".//a:tbl",ns)),1)
            self.assertGreaterEqual(len(slide.findall(".//p:sp",ns)),5)
            self.assertIsNotNone(slide.find(".//a:prstDash",ns))
            sizes=[int(n.get("sz")) for n in slide.findall(".//a:tbl//a:rPr",ns)]
            self.assertIn(900,sizes); self.assertTrue(all(v>=900 for v in sizes))

    def test_style_variants_and_bands_use_the_single_classic_record(self):
        style=classic_style("table")
        for variant,key in [("primary","title_fill"),("white","title_light_fill"),("blue","title_blue_fill")]:
            value=item();value["title_variant"]=variant
            lowered,_=self.computed(value)
            self.assertEqual(lowered["metadata"]["table_report"]["cells"][0]["fill"],style[key])
            body=[c for c in lowered["metadata"]["table_report"]["cells"] if c["column"]==0][2:]
            self.assertEqual([v["fill"] for v in body],[style["band_fill"],style["body_fill"]])

    def test_invalid_inputs_fail_without_mutating_source(self):
        bad=[]
        for key,value in [("id",None),("font_size",12),("font_size",float("nan")),("compact",True),("banded",1),("title_variant",[]),("metadata",[]),("column_weights",[1,0])]:
            v=item();v[key]=value;bad.append(v)
        v=item();v["rows"][0].pop();bad.append(v)
        v=item();v["x"]=1;bad.append(v)
        for field,value in [("start","2027-01-04"),("row",True),("stroke_dash",{}),("end_marker","triangle")]:
            v=gantt();v["gantt"]["intervals"][0][field]=value;bad.append(v)
        v=gantt();v["gantt"]["intervals"][1].update(row=0,start="2027-01-01");bad.append(v)
        v=gantt();v["gantt"].update(start="1900-01-01",end="2100-01-01");bad.append(v)
        for value in bad:
            before=json.dumps(value,ensure_ascii=False,sort_keys=True)
            with self.subTest(value=value),self.assertRaises((TemplateInputError,ValueError)):
                measure_table(value,{},self.tokens,800)
            self.assertEqual(json.dumps(value,ensure_ascii=False,sort_keys=True),before)

    def test_insufficient_capacity_never_shrinks_text(self):
        with self.assertRaisesRegex(TemplateInputError,"minimum"):
            measure_table(item(),{},self.tokens,30)
        value=item();value["frame"]=[40,40,1000,20]
        with self.assertRaisesRegex(TemplateInputError,"no shrinking"):
            lower_table(value,{},[1280,720],self.tokens)

    def test_stale_visible_fallback_cannot_silently_export_old_native_table(self):
        lowered,_=self.computed(item())
        def edit_visible_text(root):
            text=next(n for n in root.iter() if n.tag.rsplit("}",1)[-1]=="text")
            text.text="Changed observation"
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(Exception,"fallback was edited"):
                self.export(lowered,Path(temp),edit_visible_text)
            self.assertFalse((Path(temp)/"table.pptx").exists())

if __name__=="__main__": unittest.main()
