"""Computed diagram and FT labels must survive conversion to editable text."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
SCRIPTS = SOURCE / "how-to-report/scripts"
sys.path[:0] = [str(SCRIPTS), str(SOURCE / "shared/scripts")]

import presentation_svg as svg
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block


def _chart():
    return dict(id="bar", block="ft_chart", asset="chart.ordered-bar",
                data={"categories": ["·项目", "• 子项", "◇标记", "中间 · 符号", "  ◆  前置"],
                      "series": [{"name": "成本", "values": [6, 5, 4, 3, 2]}]})


def _custom():
    return dict(id="hand", block="custom_svg", strict_shape_bounds=True, alt="option_cards",
                svg="<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 960 250'>"
                    "<text x='50' y='50' font-size='20' font-family='Microsoft YaHei'>• 手绘列表</text></svg>")


def _marked(root):
    return ["".join(el.itertext()) for el in root.findall('.//{*}text[@data-htr-list-markers="literal"]')]


class GeneratedMarkerTests(unittest.TestCase):
    def build(self, pages, policy="computed"):
        doc = dict(schema_version="0.1", project_id="markers", revision=1, facts={}, sources=[],
                   brief=dict(audience="技术验证", palette_id="classic", show_slide_numbers=False), pages=pages)
        folder = tempfile.TemporaryDirectory(prefix="generated-markers-")
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        source, project, output = base / "input.json", base / "project", base / "deck.pptx"
        source.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "report_engine.py"),
                                 "build", "--input", str(source), "--output", str(project),
                                 "--geometry-policy", policy, "--pptx", str(output)],
                                cwd=base, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        svgs = [ET.parse(p).getroot() for p in sorted((project / "svg_output").glob("*.svg"))]
        self.assertEqual(len(svgs), len(pages))
        package = ZipFile(output)
        self.addCleanup(package.close)
        slides = [ET.fromstring(package.read(f"ppt/slides/slide{i+1}.xml")) for i in range(len(pages))]
        return svgs, slides, package

    def test_computed_artwork_and_ft_labels_retain_characters_in_native_text(self):
        cards = deepcopy(UI_BLOCKS["option_cards"]["example"])
        cards.update(heading="选项", focus_role="focal", metadata={"source": "review"})
        # Pin a visual line break independently of the generator's current wrap width.
        for item, title in zip(cards["options"], ("◦无间距", "方案 B\n· 增量扩容", "◇ 字符")):
            item["title"] = title
        chart = _chart()
        pages = [dict(id=block["id"] + "p", kind="layout", intent="analysis", blocks=[block])
                 for block in (cards, chart, _custom())]
        native = dict(type="chart", chart_type="column", categories=["·原生", "◆ 工作簿"],
                      series=[dict(name="金额", values=[21, 25])])
        pages.append(dict(id="native", kind="layout", intent="analysis", layout_version="0.1",
                          layout=dict(id="body", type="column", padding=48, children=[
                              dict(id="column", type="leaf", height=360, element=native)])))
        roots, slides, package = self.build(pages)

        self.assertCountEqual(_marked(roots[0]), ["选项", "◦无间距", "· 增量扩容", "◇ 字符"])
        self.assertCountEqual(_marked(roots[1]), ["·项目", "• 子项", "◇标记", "  ◆  前置"])
        for slide, expected in ((slides[0], ["◦无间距", "方案 B", "· 增量扩容", "◇ 字符"]),
                                (slides[1], chart["data"]["categories"])):
            self.assertEqual(slide.findall(".//{*}buChar"), [])
            texts = [el.text for el in slide.findall(".//{*}t")]
            for label in expected:
                self.assertEqual(texts.count(label), 1, texts)

        # Identical alt and bounds flags do not turn a custom drawing into a built-in.
        self.assertEqual(_marked(roots[2]), [])
        self.assertEqual([x.get("char") for x in slides[2].findall(".//{*}buChar")], ["•"])
        self.assertEqual([x.text for x in slides[2].findall(".//{*}t")], ["手绘列表"])
        self.assertEqual(_marked(roots[3]), [])
        self.assertTrue(any(path.endswith(".xlsx") for path in package.namelist()))
        chart_path = next(p for p in package.namelist() if p.startswith("ppt/charts/chart") and p.endswith(".xml"))
        values = [el.text for el in ET.fromstring(package.read(chart_path)).findall(".//{*}v")]
        for category in native["categories"]:
            self.assertIn(category, values)

    def test_legacy_replay_keeps_bullet_inference_even_with_generated_provenance(self):
        chart = lower_ui_block(_chart())["element"]
        page = dict(id="legacy", kind="scene", job="preserve native lists", elements=[
            dict(chart, id="bars", frame=[40, 40, 1080, 340]),
            dict(id="art", type="canvas_svg", svg=_custom()["svg"], frame=[40, 430, 1080, 220],
                 metadata={"_htr_generated_diagram": True})])
        roots, slides, _ = self.build([page], "legacy-replay")
        self.assertEqual(_marked(roots[0]), [])
        self.assertCountEqual([x.get("char") for x in slides[0].findall(".//{*}buChar")],
                              ["•", "•", "◇", "◆", "•"])

    def test_positioned_rows_and_inline_runs_use_the_runtime_marker_set(self):
        svg.runtime_helpers()
        from svg_to_pptx.drawingml.elements import _TEXT_BULLET_MARKERS

        for marker in _TEXT_BULLET_MARKERS:
            with self.subTest(marker=marker):
                root = ET.fromstring(
                    f'<svg xmlns="{svg.SVG_NS}"><text><tspan dy="0">首行</tspan>'
                    f'<tspan dy="20"><tspan> {marker}</tspan><tspan>标记</tspan></tspan></text>'
                    f'<text><tspan dy="0"><tspan>中间</tspan><tspan>{marker}标记</tspan></tspan></text>'
                    f'<text>{marker}</text><text>正常标签</text></svg>')
                before = ["".join(x.itertext()) for x in root]
                svg._preserve_generated_labels(root)
                self.assertEqual(_marked(root), [before[0]])
                self.assertEqual(["".join(x.itertext()) for x in root], before)

    def test_direct_artwork_keeps_leaf_metadata_and_provenance(self):
        spec = deepcopy(UI_BLOCKS["option_cards"]["example"])
        for metadata in ({}, {"metadata": {"source": "review"}}):
            author = dict(spec, **metadata)
            before = deepcopy(author)
            node = lower_ui_block(author)
            meta = node["element"]["metadata"]
            self.assertIs(meta["_htr_generated_diagram"], True)
            self.assertEqual({key: meta[key] for key in node["metadata"]}, node["metadata"])
            self.assertEqual(author, before)
        with self.assertRaisesRegex(svg.TemplateInputError, "metadata must be an object"):
            lower_ui_block(dict(spec, metadata="invalid"))


if __name__ == "__main__":
    unittest.main()
