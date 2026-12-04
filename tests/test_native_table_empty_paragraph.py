"""Native table blank paragraphs retain explicit typography and spacing."""
from copy import deepcopy
import html
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(OWN / "scripts"), str(PROJECT / "skill-src/shared/scripts"),
                str(OWN / "runtime/ppt-engine/scripts")]
from svg_to_pptx.native_objects.table import (_build_native_table, _table_cell_paragraphs,
    _table_text_height_emu)
from svg_to_pptx.drawingml.context import ConvertContext
import ppt_runtime
from report_ppt import load_template

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS = {"a": A, "p": P}


def payload(cell=None):
    return {"schema": "ppt-master.semantic-table.v2", "name": "blank-cell-regression",
        "x": 40, "y": 80, "width": 800, "height": 72, "column_widths": [200, 600],
        "row_heights": [36, 36], "header_rows": 0, "strict_grid": True,
        "rows": [["A", cell if cell is not None else {"text": "", "font_size": 12}],
                 ["B", {"paragraphs": [{"text": "", "line_spacing_percent": 120,
                    "space_before_px": 0, "space_after_px": 0}], "font_size": 12}]],
        "style": {"font_family": "Microsoft YaHei", "font_size": 12, "padding": 8}}


class NativeEmptyParagraphTests(unittest.TestCase):
    def native(self, data, source=False):
        attrs = {"id": "table"}
        if source:
            attrs["data-pptx-import-source"] = "pptx"
        result = _build_native_table(ET.Element("g", attrs), ConvertContext(), deepcopy(data))
        return ET.fromstring(f'<root xmlns:a="{A}" xmlns:p="{P}">{result.xml}</root>')

    def test_plain_empty_cells_have_typed_paragraph_mark_without_dummy_text(self):
        root = self.native(payload())
        rows = root.findall(".//a:tr", NS)
        for index, row in enumerate(rows):
            paragraph = row.findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
            self.assertFalse(paragraph.findall("a:r", NS))
            self.assertFalse(paragraph.findall(".//a:t", NS))
            for path in ("a:pPr/a:defRPr", "a:endParaRPr"):
                props = paragraph.find(path, NS)
                self.assertEqual(props.get("sz"), "900")
                self.assertEqual(props.find("a:ea", NS).get("typeface"), "Microsoft YaHei")
            properties = paragraph.find("a:pPr", NS)
            self.assertEqual([n.tag.rsplit("}", 1)[-1] for n in properties],
                             ["lnSpc", "spcBef", "spcAft", "defRPr"])
            self.assertEqual(properties.find("a:lnSpc/a:spcPct", NS).get("val"),
                             "100000" if index == 0 else "120000")
            for path in ("a:spcBef/a:spcPts", "a:spcAft/a:spcPts"):
                self.assertEqual(properties.find(path, NS).get("val"), "0")

    def test_optional_spacing_is_exact_and_estimator_consumes_line_spacing(self):
        cell = {"font_size": 20, "paragraphs": [
            {"text": "", "line_spacing_percent": 150, "space_before_px": 2, "space_after_px": 7},
            {"text": "Second", "line_spacing_percent": 100, "space_before_px": 0, "space_after_px": 0}]}
        data = payload(cell); data["height"] = 200; data["row_heights"] = [160, 40]
        root = self.native(data)
        paragraphs = root.findall(".//a:tr", NS)[0].findall("a:tc", NS)[1].findall("a:txBody/a:p", NS)
        self.assertEqual(paragraphs[0].find("a:pPr/a:spcBef/a:spcPts", NS).get("val"), "150")
        self.assertEqual(paragraphs[0].find("a:pPr/a:spcAft/a:spcPts", NS).get("val"), "525")
        raw = ''.join(ET.tostring(p, encoding="unicode") for p in paragraphs)
        # Independent arithmetic: 20px * 1.4 * (1.5 + 1.0) + 2px + 7px.
        self.assertEqual(_table_text_height_emu(raw), round(79 * 9525))
        with_before_only = payload({"font_size": 12, "paragraphs": [{"text": "", "space_before_px": 3}]})
        p = self.native(with_before_only).find(".//a:tr", NS).findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
        self.assertEqual([c.tag.rsplit("}", 1)[-1] for c in p.find("a:pPr", NS)],
                         ["lnSpc", "spcBef", "spcAft", "defRPr"])

    def test_empty_rich_paragraph_uses_final_effective_run_format(self):
        samples = [
            ([{"text": "", "font_size": 20, "font_family": "Arial"}], "1500", "Arial"),
            ([{"text": "", "font_size": 36, "font_family": "Arial"},
              {"text": "", "font_size": 12, "font_family": "Courier New"}], "900", "Courier New"),
        ]
        for runs, size, face in samples:
            with self.subTest(runs=runs):
                root = self.native(payload({"paragraphs": [{"runs": runs}]}))
                p = root.find(".//a:tr", NS).findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
                self.assertFalse(p.findall("a:r", NS))
                self.assertFalse(p.findall(".//a:t", NS))
                for path in ("a:pPr/a:defRPr", "a:endParaRPr"):
                    props = p.find(path, NS)
                    self.assertEqual(props.get("sz"), size)
                    self.assertEqual(props.find("a:latin", NS).get("typeface"), face)
                    self.assertEqual(props.find("a:ea", NS).get("typeface"), face)
        mixed = [{"text": "", "font_size": 36}, {"text": "Visible", "font_size": 12}]
        p = self.native(payload({"paragraphs": [{"runs": mixed}]})).find(
            ".//a:tr", NS).findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
        self.assertEqual([r.find("a:rPr", NS).get("sz") for r in p.findall("a:r", NS)], ["2700", "900"])
        self.assertEqual([r.find("a:t", NS).text or "" for r in p.findall("a:r", NS)], ["", "Visible"])
        self.assertIsNone(p.find("a:endParaRPr", NS))

    def test_imported_mixed_size_paragraphs_keep_established_padding(self):
        data = payload({"paragraphs": [
            {"runs": [{"text": "Large", "font_size": 36}]},
            {"runs": [{"text": "Small", "font_size": 12}]}]})
        data["height"] = 120
        data["row_heights"] = [80, 40]
        imported = self.native(data, source=True).find(".//a:tr", NS).findall("a:tc", NS)[1]
        generated = self.native(data).find(".//a:tr", NS).findall("a:tc", NS)[1]
        # The old import estimate uses max(36, 12) * 1.4 * 2 = 100.8px,
        # exhausting the 80px row. New generated tables use (36 + 12) * 1.4,
        # leaving 12.8px for symmetric margins. Neither branch changes row h.
        for side in ("marT", "marB"):
            self.assertEqual(imported.find("a:tcPr", NS).get(side), "0")
            self.assertEqual(generated.find("a:tcPr", NS).get(side), "60960")
        self.assertEqual([t.text for t in imported.findall(".//a:t", NS)], ["Large", "Small"])
        self.assertEqual([p.find("a:r/a:rPr", NS).get("sz") for p in imported.findall("a:txBody/a:p", NS)],
                         ["2700", "900"])

    def test_invalid_spacing_rejected_and_nonempty_rich_or_imported_text_preserved(self):
        for field in ("space_before_px", "space_after_px"):
            for value in (-1, True, None, float("nan"), float("inf"), 1e99):
                with self.subTest(field=field, value=value), self.assertRaises(RuntimeError):
                    _table_cell_paragraphs({"paragraphs": [{"text": "", field: value}]})
        rich = {"paragraphs": [{"runs": [{"text": " A ", "bold": True, "font_size": 20},
                                         {"text": "B", "italic": True, "font_size": 16}]}]}
        p = self.native(payload(rich)).find(".//a:tr", NS).findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
        self.assertEqual([t.text for t in p.findall("a:r/a:t", NS)], [" A ", "B"])
        self.assertIsNone(p.find("a:endParaRPr", NS))
        self.assertEqual(p.findall("a:r", NS)[0].find("a:rPr", NS).get("b"), "1")
        self.assertEqual(p.findall("a:r", NS)[1].find("a:rPr", NS).get("i"), "1")
        imported = self.native(payload(), source=True)
        p = imported.find(".//a:tr", NS).findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
        self.assertIsNone(p.find("a:endParaRPr", NS))
        self.assertEqual(p.find("a:r/a:rPr", NS).get("sz"), "900")

    def test_actual_pptx_contains_blank_typed_cells_and_original_row_geometry(self):
        data = payload()
        with tempfile.TemporaryDirectory(prefix="native-blank-table-") as folder:
            root = Path(folder); project = root / "compiled"
            (project / "svg_output").mkdir(parents=True)
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" '
                   'data-pptx-master="empty" data-pptx-master-name="Empty" data-pptx-layout="empty" data-pptx-layout-name="Empty">'
                   '<rect id="canvas" width="1280" height="720" fill="#FFFFFF"/>'
                   '<g id="table" data-pptx-replace-with="table" data-pptx-native-authority="json" data-pptx-bounds="40 80 800 72">'
                   f'<metadata type="application/json">{html.escape(json.dumps(data))}</metadata>'
                   '<rect x="40" y="80" width="800" height="72" fill="#FFFFFF"/></g></svg>')
            (project / "svg_output/01.svg").write_text(svg, encoding="utf-8")
            tokens = load_template()[2]
            ppt_runtime.check_project(project, tokens)
            output = root / "empty.pptx"
            ppt_runtime.export_project(project, output, tokens)
            with ZipFile(output) as archive:
                slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
            rows = slide.findall(".//a:tr", NS)
            self.assertEqual([int(r.get("h")) for r in rows], [36 * 9525] * 2)
            for row in rows:
                paragraph = row.findall("a:tc", NS)[1].find("a:txBody/a:p", NS)
                self.assertEqual(paragraph.find("a:endParaRPr", NS).get("sz"), "900")
                self.assertFalse(paragraph.findall(".//a:t", NS))


if __name__ == "__main__":
    unittest.main()
