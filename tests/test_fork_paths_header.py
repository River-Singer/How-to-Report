"""Check real SVG title lanes beside fork icons and opaque branch tags."""
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
sys.path.extend([str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")])
from presentation_ui_diagrams import diagram_colors, fork_paths_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


def diagram(width, title, value=1240):
    spec = dict(canvas_width=width, source={"label": "总量", "value": value, "unit": "条"},
                cause={"title": "核对"}, paths=[
                    {"title": title, "icon": "alert-triangle", "tag": "推荐", "tone": "recommend",
                     "points": ["核对明细"], "outcome": "复核"},
                    {"title": "备选", "outcome": "暂缓"}])
    svg, _, _ = fork_paths_svg(spec, diagram_colors())
    return ET.fromstring(svg)


class ForkHeaderTests(unittest.TestCase):
    def assert_header(self, width, label, line_count):
        root = diagram(width, label)
        from text_measure import measure_text

        def fields(tag):
            return [e for e in root if re.fullmatch(r"fk-" + tag + r"\d+", e.attrib["id"])]

        title = fields("pt")[:-1]
        self.assertEqual(len(title), line_count)
        self.assertEqual("".join(t.text or "" for t in title), label.replace("\n", ""))
        tag = fields("tg")[0]
        icon = fields("ic")[0]
        header = fields("ph")[0]
        self.assertEqual(fields("tgt")[0].text, "推荐")
        self.assertEqual(fields("sv")[0].text, "1,240")
        self.assertEqual(fields("su")[0].text, "条")
        last_bottom = float(header.attrib["y"])
        for line in title:
            x, y, size = (float(line.attrib[k]) for k in ("x", "y", "font-size"))
            w = measure_text(line.text, size=size, family=line.attrib["font-family"], weight="700")
            self.assertGreaterEqual(x - float(icon.attrib["cx"]) - float(icon.attrib["size"])/2, 8)
            self.assertGreaterEqual(float(tag.attrib["x"]) - (x + w), 8)
            self.assertGreater(y - .65*size, last_bottom)
            last_bottom = y + .65*size
        self.assertLess(last_bottom, float(header.attrib["y"]) + float(header.attrib["height"]))
        self.assertGreater(float(fields("pp")[0].attrib["y"]) - last_bottom, 20)

    def test_badge_uses_real_icon_lane_and_both_title_rows(self):
        self.assert_header(700, "需要尽早提交表", 2)
        self.assert_header(850, "先核查\n再提交", 2)
        self.assert_header(1140, "核对明细", 1)

    def test_unplaceable_titles_and_numbers_are_rejected(self):
        with self.assertRaises(TemplateInputError):
            diagram(700, "需要尽早提交表" * 6)
        with self.assertRaises(TemplateInputError):
            diagram(850, "先核查\n再提交\n后复核")
        for value in (10**400, 10**5000):
            with self.assertRaisesRegex(TemplateInputError, "cannot fit"):
                diagram(700, "核实", value)
