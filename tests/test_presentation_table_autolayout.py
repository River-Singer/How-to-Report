"""Content-dependent column allocation and actual native table geometry."""
import copy
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import test_presentation_tables as table_tests
from test_presentation_tables import item, gantt
from presentation_tables import measure_table, lower_table
from report_ppt import load_template, TemplateInputError
import ppt_runtime


class AutoTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_template()[2]
        table_tests.TableTests.setUpClass()

    def auto(self):
        value = item()
        value.pop("column_weights")
        value["columns"] = ["ID", "Explanation"]
        value["rows"] = [["A", "Short"], ["B", "Pending"]]
        return value

    def measure(self, value, width=700, tokens=None):
        return measure_table(value, {}, tokens or self.tokens, width)

    def test_column_alignment_reaches_svg_and_native_paragraphs_and_preserves_geometry(self):
        value = self.auto()
        value.update(title="Totals", columns=["Owner", "Period", "Amount"],
                     rows=[["West\nEast", "May", "123"], ["North", "June", "7"]],
                     column_weights=[2, 1, 1], padding=9)
        height = self.measure(value, 520)["natural_height"]
        value["frame"] = [30, 20, 520, height]
        centered = lower_table(value, {}, [1280, 720], self.tokens)
        self.assertEqual(centered, lower_table(dict(value, column_alignments=["center"] * 3),
                                               {}, [1280, 720], self.tokens))
        aligned = lower_table(dict(value, column_alignments=["left", "center", "right"]),
                              {}, [1280, 720], self.tokens)
        report = aligned["metadata"]["table_report"]
        for field in ("row_heights", "column_widths", "frame"):
            self.assertEqual(report[field], centered["metadata"]["table_report"][field])
        with tempfile.TemporaryDirectory() as temp:
            out, _, svg = table_tests.TableTests().export(aligned, Path(temp))
            with ZipFile(out) as archive:
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
        nodes = {n.text: n for n in svg.iter() if n.tag.rsplit("}", 1)[-1] == "text"}
        ns = ppt_runtime.NS
        rows = slide.findall(".//a:tbl/a:tr", ns)
        for cell in report["cells"]:
            r, c = cell["row"], cell["column"]
            align = "ctr" if r == 0 else ("l", "ctr", "r")[c]
            x, _, width, _ = cell["frame"]
            anchor, text_x = {"l": ("start", x + 9), "ctr": ("middle", x + width / 2),
                              "r": ("end", x + width - 9)}[align]
            native = rows[r].findall("a:tc", ns)[c]
            paragraphs = native.findall("./a:txBody/a:p", ns)
            self.assertEqual(len(paragraphs), len(cell["measurement"]["lines"]))
            for paragraph, line in zip(paragraphs, cell["measurement"]["lines"]):
                self.assertEqual(paragraph.find("a:pPr", ns).get("algn"), align)
                self.assertEqual(nodes[line].get("text-anchor"), anchor)
                self.assertAlmostEqual(float(nodes[line].get("x")), text_x)

    def test_column_alignment_rejects_invalid_shape_or_value(self):
        for invalid in (None, "left", ["right"], ["left", "justify"], ["center", {}]):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(TemplateInputError, "column_alignments"):
                self.measure(dict(self.auto(), column_alignments=invalid))

    def test_content_lengths_font_and_canvas_recompute_columns_and_rows(self):
        short = self.auto()
        long = copy.deepcopy(short)
        long["rows"][0][1] = "材料与依据需要核验。 Explain the conditions and evidence without inventing results. " * 3
        a, b = self.measure(short), self.measure(long)
        self.assertGreater(b["metrics"]["column_widths"][1], a["metrics"]["column_widths"][1])
        self.assertGreater(b["natural_height"], a["natural_height"])
        self.assertLess(self.measure(long, 1000)["natural_height"], self.measure(long, 500)["natural_height"])
        larger = copy.deepcopy(long); larger["font_size"] = 24
        self.assertGreater(self.measure(larger)["natural_height"], b["natural_height"])
        arial = copy.deepcopy(self.tokens); arial["font"]["families"]["body"] = "Arial"
        courier = copy.deepcopy(self.tokens); courier["font"]["families"]["body"] = "Courier New"
        f1, f2 = self.measure(short, tokens=arial), self.measure(short, tokens=courier)
        self.assertNotEqual(f1["metrics"]["column_allocation"]["columns"], f2["metrics"]["column_allocation"]["columns"])
        self.assertEqual(self.measure(short), self.measure(short))
        self.assertEqual(short["rows"][0][1], "Short")

    def test_single_line_title_header_and_body_share_one_height(self):
        value = self.auto()
        value["title"] = "Title"
        result = self.measure(value)
        metrics = result["metrics"]
        self.assertEqual(metrics["row_heights"], [metrics["base_row_height"]] * 4)
        value["frame"] = [0, 0, 700, result["natural_height"]]
        lowered = lower_table(value, {}, [1280, 720], self.tokens)
        self.assertEqual(lowered["metadata"]["table_report"]["title_body_base_ratio"], 1)
        with tempfile.TemporaryDirectory() as temp:
            out, _, _ = table_tests.TableTests().export(lowered, Path(temp))
            with ZipFile(out) as archive:
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
            heights = [int(row.get("h")) for row in slide.findall(".//a:tbl/a:tr", ppt_runtime.NS)]
            self.assertLessEqual(max(heights) - min(heights), 1)
            self.assertTrue(all(abs(h - metrics["base_row_height"] * 9525) <= 1 for h in heights))

    def test_multiline_only_expands_its_row_from_shared_baseline(self):
        value = self.auto(); value["title"] = "Title"
        value["rows"][0][1] = "First paragraph\nSecond paragraph\nThird paragraph"
        metrics = self.measure(value)["metrics"]
        self.assertGreater(metrics["row_heights"][2], metrics["base_row_height"])
        for row in (0, 1, 3):
            self.assertEqual(metrics["row_heights"][row], metrics["base_row_height"])
        value["title"] = "Title\nDetail"
        title_metrics = self.measure(value)["metrics"]
        self.assertGreater(title_metrics["row_heights"][0], title_metrics["base_row_height"])
        self.assertEqual(title_metrics["row_heights"][3], title_metrics["base_row_height"])

    def test_compact_gantt_shares_maximum_single_line_font_baseline(self):
        metrics = self.measure(gantt(), 1200)["metrics"]
        base = metrics["base_row_height"]
        self.assertEqual(metrics["font_size"], 12)
        self.assertEqual(metrics["row_heights"][0], base)
        self.assertEqual(metrics["row_heights"][2:], [base, base])
        # The calendar header contains its real date-domain line and axis.
        self.assertGreater(metrics["row_heights"][1], base + metrics["axis"]["height"])
        calendar = next(c for c in metrics["cells"] if c["row"] == 1 and c["column"] == 1)
        self.assertEqual(len(calendar["measurement"]["lines"]), 2)
        self.assertTrue(all(c["font_size"] == 16 for c in metrics["cells"] if c["row"] < 2))
        self.assertTrue(all(c["font_size"] == 12 for c in metrics["cells"] if c["row"] >= 2))

    def test_fixed_auto_and_bounds_use_existing_allocator_without_overflow(self):
        value = self.auto()
        value["column_constraints"] = [{"width": 140}, {"min_width": 200, "max_width": 360}]
        result = self.measure(value, 700)
        self.assertEqual(result["metrics"]["column_widths"], [140, 360])
        self.assertEqual(result["width"], 500)
        self.assertEqual(result["metrics"]["column_allocation"]["unused_width"], 200)
        value["frame"] = [20, 20, 700, 650]
        lowered = lower_table(value, {}, [1280, 720], self.tokens)
        self.assertEqual(lowered["frame"][2], 500)
        self.assertEqual(lowered["metadata"]["table_report"]["allocated_frame"][2], 700)
        for constraints in [[{"width": 20}, {}], [{"min_width": 400}, {"min_width": 400}],
                            [{}, {"max_width": 20}], [{"width": float("nan")}, {}],
                            [{"min_width": True}, {}], [{"typo": 10}, {}]]:
            bad = self.auto(); bad["column_constraints"] = constraints
            with self.subTest(constraints=constraints), self.assertRaises((ValueError, TemplateInputError)):
                self.measure(bad, 600)
        bad = self.auto(); bad["column_constraints"] = [{}, {}]; bad["column_weights"] = [1, 2]
        with self.assertRaisesRegex(TemplateInputError, "alternative"):
            self.measure(bad)
        weighted = item()
        self.assertEqual(self.measure(weighted, 800)["metrics"]["column_widths"], [200, 600])

    def test_measured_physical_lines_padding_spacing_and_fonts_reach_native_xml(self):
        value = self.auto()
        value.update(font_family="Arial", font_size=20, padding=11, line_height=1.5, paragraph_gap=7)
        value["rows"] = [["A", "保留原文与依据。 Alpha beta gamma delta epsilon zeta eta theta.\nSecond paragraph."], ["B", ""]]
        value["column_constraints"] = [{"width": 90}, {"width": 310}]
        result = self.measure(value, 400)
        value["frame"] = [30, 20, 400, result["natural_height"]]
        lowered = lower_table(value, {}, [1280, 1000], self.tokens)
        report = lowered["metadata"]["table_report"]
        body_cell = next(c for c in report["cells"] if c["row"] == report["body_start"] and c["column"] == 1)
        self.assertGreater(len(body_cell["paragraphs"]), 2)
        self.assertEqual(sum(p["space_after_px"] for p in body_cell["paragraphs"]), 7)
        with tempfile.TemporaryDirectory() as temp:
            out, _, svg = table_tests.TableTests().export(lowered, Path(temp))
            with ZipFile(out) as archive:
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
            ns = ppt_runtime.NS; table = slide.find(".//a:tbl", ns)
            for actual, expected in zip(table.findall("a:tblGrid/a:gridCol", ns), [90*9525,310*9525]):
                self.assertAlmostEqual(int(actual.get("w")), expected, delta=2)
            self.assertEqual(sum(int(c.get("w")) for c in table.findall("a:tblGrid/a:gridCol", ns)), 400*9525)
            for actual, expected in zip(table.findall("a:tr", ns), report["row_heights"]):
                self.assertAlmostEqual(int(actual.get("h")), round(expected*9525), delta=2)
            cells = table.findall("a:tr", ns)[report["body_start"]].findall("a:tc", ns)
            native = cells[1]
            self.assertEqual([p.text or "" for p in native.findall(".//a:t", ns)], [p["text"] for p in body_cell["paragraphs"]])
            self.assertTrue(all(n.get("sz") == "1500" for n in native.findall(".//a:rPr", ns)))
            self.assertTrue(all(n.get("typeface") == "Arial" for n in native.findall(".//a:latin", ns)))
            self.assertTrue(all(n.get("font-family") == "Arial" for n in svg.iter() if n.tag.rsplit("}",1)[-1] == "text"))
            self.assertTrue(all(n.get("val") == "150000" for n in native.findall(".//a:lnSpc/a:spcPct", ns)))
            self.assertEqual(sum(int(n.get("val")) for n in native.findall(".//a:spcAft/a:spcPts", ns)), 525)
            tcpr = native.find("a:tcPr", ns)
            self.assertTrue(all(int(tcpr.get(key)) == 11*9525 for key in ["marL","marR","marT","marB"]))

    def test_axis_and_point_milestone_follow_final_cells_without_fake_duration(self):
        value = gantt(); value.pop("column_weights")
        value["gantt"].pop("intervals")
        value["gantt"]["milestones"] = [{"id":"decision", "row":1, "date":"2027-01-01"}]
        value["gantt"]["axis_unit"] = "day"
        value["frame"] = [40, 40, 1100, 630]
        lowered = lower_table(value, {}, [1280, 720], self.tokens)
        report = lowered["metadata"]["table_report"]
        self.assertEqual(report["axis"]["granularity"], "day")
        self.assertEqual(report["overlays"], [])
        point = report["milestones"][0]
        self.assertEqual(point["date"], "2027-01-01")
        self.assertNotIn("start", point); self.assertNotIn("end", point)
        r = report["body_start"]+1
        self.assertAlmostEqual(point["point"][1],40+sum(report["row_heights"][:r])+report["row_heights"][r]/2)
        with tempfile.TemporaryDirectory() as temp:
            out, _, svg = table_tests.TableTests().export(lowered, Path(temp))
            marker = next(n for n in svg.iter() if n.get("data-pptx-replace-with") == "table")
            self.assertFalse(any("milestone" in n.get("id", "") or "axis-label" in n.get("id", "") for n in marker.iter()))
            with ZipFile(out) as archive:
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
            self.assertIn("2027-01-01", " ".join(n.text or "" for n in slide.findall(".//a:t", ppt_runtime.NS)))
            self.assertGreater(len(slide.findall(".//p:sp",ppt_runtime.NS)), 5)

    def test_style_constraints_and_capacity_are_explicit(self):
        for key, invalid in [("font_family", ""),("line_height", .5),("line_height", float("nan")),
                             ("paragraph_gap", -1),("padding", -1),("row_min_height", True), ("column_gap", 8)]:
            value = self.auto(); value[key] = invalid
            with self.subTest(key=key), self.assertRaises((ValueError, TemplateInputError)):
                self.measure(value)
        value = self.auto(); value.update(padding=0,row_min_height=80)
        measured = self.measure(value)
        self.assertTrue(all(h>=80 for h in measured["metrics"]["row_heights"]))
        value["frame"]=[0,0,700,40]
        with self.assertRaisesRegex(TemplateInputError,"no shrinking"):
            lower_table(value,{},[1280,720],self.tokens)


if __name__ == "__main__":
    unittest.main()
