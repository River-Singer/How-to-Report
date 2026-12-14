"""Source values and units must fit their actual fork_paths card."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
from presentation_ui_diagrams import diagram_colors, fork_paths_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


def render(width, **source):
    spec = dict(canvas_width=width, source={"label": "总量", "detail": ["初核", "复核"], **source},
                cause={"title": "分类"}, paths=[{"title": t, "outcome": t} for t in ("甲", "乙")])
    xml, _, _ = fork_paths_svg(spec, diagram_colors())
    return {node.attrib["id"][3:5]: node for node in ET.fromstring(xml)}


class ForkPathsFitTests(unittest.TestCase):
    def assert_fields(self, width, value, unit, expected, same_line):
        nodes = render(width, value=value, unit=unit)
        number = nodes["sv"]
        suffix = nodes["su"]
        self.assertEqual((number.text, suffix.text), (expected, unit))
        from text_measure import measure_text
        boxes = []
        for node in (number, suffix):
            x, y, size = (float(node.attrib[k]) for k in ("x", "y", "font-size"))
            self.assertGreaterEqual(size, 16)
            radius = measure_text(node.text, size=size, family=node.attrib["font-family"],
                                  weight=node.get("font-weight", "400")) / 2
            self.assertGreater(x - radius, 9)
            self.assertLess(x + radius, float(nodes["sr"].attrib["width"]) - 9)
            boxes.append((x - radius, y - .65 * size, x + radius, y + .65 * size))
        a, b = boxes
        if same_line:
            self.assertGreater(b[0] - a[2], 12)
        else:
            self.assertGreater(b[1] - a[3], 8)

    def test_narrow_source_prefers_separate_lines(self):
        for width in (663, 740):
            with self.subTest(width=width):
                self.assert_fields(width, 1840, "条", "1,840", False)

    def test_wide_source_keeps_precision_and_inline_spacing(self):
        self.assert_fields(1140, 1840, "条", "1,840", True)
        self.assert_fields(1140, 0.125, "万元", "0.125", True)
        self.assertEqual(render(1140, value=0)["sv"].text, "0")
        self.assertNotIn("sv", render(1140))

    def test_bad_values_or_insufficient_space_fail_explicitly(self):
        for source in (dict(value=1e25, unit="条"), dict(value=7, unit="计量单位"*8),
                       dict(value=float("inf")), dict(unit="吨"), dict(value=True)):
            with self.subTest(source=source), self.assertRaises(TemplateInputError):
                render(740, **source)
