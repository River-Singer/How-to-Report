"""Classic guidelines consumed by actual computed SVG and native chart XML."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "skill-src/how-to-report/scripts"), str(ROOT / "skill-src/shared/scripts")]
from presentation_compiler import build_project
from presentation_library import profile_identity
from presentation_palette import describe_palette, classic_style
from presentation_chart_assets import chart_story
import ppt_runtime


class ClassicChartTests(unittest.TestCase):
    def author(self, kind="column", position="bottom"):
        element = {"type": "chart", "chart_type": kind, "title": "Observed samples",
            "categories": ["A", "B"], "series": [{"name": "S" + str(i), "values": [i + 1, i + 2]} for i in range(6)],
            "show_legend": True, "legend_position": position}
        if kind in {"pie", "doughnut"}:
            element.update(categories=["A", "B", "C"], series=[{"name": "Observed", "values": [2, 3, 4]}])
        return {"schema_version": "0.1", "project_id": "classic", "revision": 1,
            "brief": {"design_profile": profile_identity(), "palette_id": "classic"}, "facts": {}, "sources": [],
            "pages": [{"id": "p", "kind": "layout", "layout_version": "0.1",
                "layout": {"id": "root", "type": "column", "padding": 40,
                    "children": [{"id": "chart", "type": "leaf", "height": 600, "element": element}]}}]}

    def test_actual_native_chart_theme_and_chrome(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "build"
            build_project(self.author(), out, geometry_policy="computed")
            svg = ET.parse(next((out / "svg_output").glob("*.svg"))).getroot()
            payload = json.loads(svg.find(".//{*}metadata").text)
            self.assertEqual(payload["style"]["colors"], describe_palette("classic")["categorical"])
            self.assertEqual(payload["style"]["chart_area_fill"], "none")
            self.assertEqual(payload["style"]["plot_area_fill"], "none")
            self.assertFalse(payload["axes"]["value"]["major_gridlines"])
            title = next(n for n in svg.iter("{http://www.w3.org/2000/svg}text") if n.text == "Observed samples")
            self.assertEqual(title.get("text-anchor"), "middle")
            self.assertEqual(title.get("fill"), "#000000")
            self.assertGreaterEqual(float(title.get("font-size")), 16)
            ppt_runtime.check_project(out, out / "tokens.json")
            path = Path(temp) / "chart.pptx"
            ppt_runtime.export_project(out, path, out / "tokens.json")
            ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart", "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            with ZipFile(path) as z:
                chart = ET.fromstring(z.read(next(n for n in z.namelist() if n.startswith("ppt/charts/chart") and n.endswith(".xml"))))
                theme = ET.fromstring(z.read("ppt/theme/theme1.xml"))
            self.assertIsNone(chart.find(".//c:majorGridlines", ns))
            self.assertIsNotNone(chart.find("c:spPr/a:noFill", ns))
            self.assertIsNotNone(chart.find(".//c:plotArea/c:spPr/a:noFill", ns))
            self.assertEqual(chart.find(".//c:legend/c:legendPos", ns).get("val"), "b")
            self.assertTrue(chart.findall(".//c:legend//a:defRPr", ns))
            for node in chart.findall(".//c:legend//a:defRPr", ns) + chart.findall(".//c:title//a:rPr", ns):
                self.assertGreaterEqual(int(node.get("sz")), 1200)
            self.assertEqual(chart.find(".//c:title//a:pPr", ns).get("algn"), "ctr")
            for slot, value in describe_palette("classic")["theme_slots"].items():
                self.assertEqual(theme.find(f".//a:clrScheme/a:{slot}/*", ns).get("val"), value[1:])

    def test_right_and_pie_legend_actual_metadata_and_no_output_on_bad_input(self):
        with tempfile.TemporaryDirectory() as temp:
            for kind in ("column", "pie", "doughnut"):
                out = Path(temp) / kind
                build_project(self.author(kind, "right"), out, geometry_policy="computed")
                svg = ET.parse(next((out / "svg_output").glob("*.svg"))).getroot()
                payload = json.loads(svg.find(".//{*}metadata").text)
                self.assertEqual(payload["legend_position"], "right")
                self.assertEqual(payload["text_styles"]["legend"]["color"], "#000000")
            for value in ("top", None, [], ""):
                bad = self.author(position=value)
                with self.assertRaises(ValueError):
                    build_project(bad, Path(temp) / "bad", geometry_policy="computed")
                self.assertFalse((Path(temp) / "bad").exists())

    def test_custom_external_chart_text_colors_survive_three_render_paths(self):
        from presentation_library import profile_path
        with tempfile.TemporaryDirectory() as temp:
            tokens = json.loads(profile_path().read_text(encoding="utf-8"))
            tokens["font"]["textStyles"]["dataCaption"]["color"] = "#7A2450"
            profile = Path(temp) / "tokens.json"
            profile.write_text(json.dumps(tokens), encoding="utf-8")
            author = self.author()
            author["brief"] = {}
            asset = chart_story("paired-bar")["pages"][0]
            def prefix_ids(node):
                if isinstance(node, dict):
                    if "id" in node:
                        node["id"] = "asset-" + node["id"]
                    for value in node.values():
                        prefix_ids(value)
                elif isinstance(node, list):
                    for value in node:
                        prefix_ids(value)
            prefix_ids(asset)
            asset["id"] = "asset"
            asset["layout"]["children"][1]["element"]["options"]["title"] = "External asset title"
            author["pages"].append(asset)
            author["pages"].append({"id": "template", "kind": "template", "template": {
                "family": "chart", "variant": "wide", "content": {
                    "title": "External template", "categories": ["A", "B"],
                    "series": [{"name": "Observed", "values": [1, 2]}], "conclusions": "Evidence"},
                "config": {"show_legend": True}}})
            output = Path(temp) / "custom"
            build_project(author, output, tokens=profile, geometry_policy="computed")
            for name, expected_text in (("p", "Observed samples"), ("asset", "External asset title"), ("template", "Observed")):
                svg = ET.parse(next((output / "svg_output").glob("*" + name + ".svg"))).getroot()
                matches = [n for n in svg.findall(".//{*}text") if "".join(n.itertext()).strip() == expected_text]
                self.assertTrue(matches, (name, ["".join(n.itertext()) for n in svg.findall(".//{*}text")]))
                text = matches[0]
                self.assertEqual(text.get("fill"), "#7A2450")
                self.assertGreaterEqual(float(text.get("font-size")), 16)
                metadata = svg.find(".//{*}metadata")
                if metadata is not None:
                    payload = json.loads(metadata.text)
                    self.assertEqual(payload["text_styles"]["legend"]["color"], "#7A2450")
            ppt_runtime.check_project(output, output / "tokens.json")
            target = Path(temp) / "custom.pptx"
            ppt_runtime.export_project(output, target, output / "tokens.json")
            ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main", "c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
            with ZipFile(target) as archive:
                charts = [ET.fromstring(archive.read(name)) for name in archive.namelist()
                    if name.startswith("ppt/charts/chart") and name.endswith(".xml")]
            self.assertEqual(len(charts), 2)
            for chart in charts:
                legend = chart.find(".//c:legend/c:txPr/a:p/a:pPr/a:defRPr/a:solidFill/a:srgbClr", ns)
                self.assertIsNotNone(legend)
                self.assertEqual(legend.get("val"), "7A2450")

    def test_compact_template_title_unit_and_plot_have_separate_rows(self):
        import report_ppt as ppt
        root, catalog, tokens = ppt.load_template()
        variant = catalog["families"]["source-house"]["variants"]["page-03"]
        page = {"id": "review", "family": "source-house", "variant": "page-03",
                "content": copy.deepcopy(variant["prototype_content"])}
        page["content"]["charts"]["chart_130"].update(title="Quarterly revenue totals", axis_title="Revenue", unit="USD",
            series=[{"name": "Observed", "values": [1, 3, 2]}], show_data_labels=True)
        document = ppt.validate_document({"schema_version": 1, "template_id": "business-blue-v1", "pages": [page]}, catalog, root)
        svg, bindings, _ = ppt.render_page(document["pages"][0], catalog, tokens, root)
        fields = {b["field"]: b for b in bindings}
        title = fields["charts.chart_130.title"]
        unit = fields["charts.chart_130.axis_caption"]
        self.assertGreaterEqual(title["resolved_style"]["font_size"], 16)
        self.assertGreaterEqual(unit["frame"][1], title["frame"][1] + title["frame"][3])
        native = json.loads(ET.fromstring(svg).find(".//{*}metadata").text)
        self.assertGreaterEqual(native["plot_area"]["y"], unit["frame"][1] + unit["frame"][3])
        self.assertGreater(native["plot_area"]["height"], 0)
        self.assertEqual(native["title"]["color"], "#000000")
        self.assertEqual(native["axis_titles"]["value"], "Revenue（USD）")
        self.assertEqual(native["series"][0]["values"], [1, 3, 2])
        data_labels = [b for b in bindings if b["field"].startswith("charts.chart_130.value_labels.")]
        self.assertEqual([b["text"] for b in data_labels], ["1", "3", "2"])
        self.assertGreaterEqual(min(b["frame"][1] for b in data_labels), unit["frame"][1] + unit["frame"][3])

    def test_embedded_asset_title_and_no_default_grid(self):
        with tempfile.TemporaryDirectory() as temp:
            author = chart_story("bar")
            leaf = author["pages"][0]["layout"]["children"][1]
            leaf["element"]["options"]["title"] = "Embedded chart title"
            build_project(author, Path(temp) / "asset", geometry_policy="computed")
            svg = ET.parse(next((Path(temp) / "asset/svg_output").glob("*.svg"))).getroot()
            texts = [n for n in svg.iter("{http://www.w3.org/2000/svg}text") if n.text == "Embedded chart title"]
            self.assertEqual(len(texts), 1)
            self.assertEqual(texts[0].get("text-anchor"), "middle")
            self.assertGreaterEqual(float(texts[0].get("font-size")), 16)
            self.assertFalse([n for n in svg.iter("{http://www.w3.org/2000/svg}line") if n.get("stroke") == classic_style("chart")["grid_color"]])


if __name__ == "__main__":
    unittest.main()
