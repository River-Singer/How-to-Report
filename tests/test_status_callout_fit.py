"""Status track action cards fit measured text without changing the payload."""
from copy import deepcopy
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_ui_diagrams import diagram_colors, status_track_svg, TemplateInputError
from presentation_canvas_svg import _engine_helpers


def track(width, lines, *, title="待办"):
    return {"items": [{"label": name, "note": "核实日期", "status": "active" if i else "risk"}
                      for i, name in enumerate(["计划", "验收", "报批", "交付"])],
            "canvas_width": width, "callout": {"title": title, "lines": lines}}


def tags(root, name):
    return [el for el in root if re.fullmatch(r"st-" + name + r"\d+", el.get("id"))]


def geometry(el):
    measure = _engine_helpers()["measure_text"]
    width = measure(el.text, size=float(el.get("font-size")), family=el.get("font-family"),
                    weight=el.get("font-weight", "400"))
    x = float(el.get("x")) - {"start": 0, "middle": .5, "end": 1}[el.get("text-anchor")] * width
    return x, x + width


class StatusCalloutFitTests(unittest.TestCase):
    def test_inline_actions_fit_in_order_at_readable_size(self):
        for width in (320, 430, 560, 960, 1180):
            with self.subTest(width=width):
                doc = track(width, ["复核签收单", "登记入库量"])
                before = deepcopy(doc)
                svg, w, _ = status_track_svg(doc, diagram_colors())
                self.assertEqual(doc, before)
                root = ET.fromstring(svg)
                box = tags(root, "cb")[0]
                labels = tags(root, "ct") + tags(root, "cl")
                self.assertEqual([el.text for el in labels], ["待办", "复核签收单", "登记入库量"])
                self.assertEqual(len({el.get("y") for el in labels}), 1)
                self.assertGreaterEqual(min(float(el.get("font-size")) for el in labels + tags(root, "nt")), 16.)
                spans = [geometry(el) for el in labels]
                left = float(box.get("x"))
                right = left + float(box.get("width"))
                self.assertGreaterEqual(left, 0)
                self.assertLessEqual(right, w + .1)
                self.assertLessEqual(max(spans[0][0] - left, right - spans[-1][1]), (right-left) * .4)
                self.assertGreaterEqual(min(b[0]-a[1] for a, b in zip(spans, spans[1:])), 16.)

    def test_breaks_and_dense_cards_remain_stacked(self):
        for lines in (["检查合同\n核对目录"], ["货物签收到货发货核算记录登记表同步至系统，完成后复核仓库单据"],
                      ["阶段一", "阶段二", "阶段三"]):
            with self.subTest(lines=lines):
                svg, _, _ = status_track_svg(track(320, lines), diagram_colors())
                root = ET.fromstring(svg)
                items = tags(root, "cl")
                self.assertEqual("".join(e.text for e in items), "".join(lines).replace("\n", ""))
                self.assertEqual(len(items), len({e.get("y") for e in items}))
                self.assertEqual(len({e.get("x") for e in tags(root, "ct") + items}), 1)
        with self.assertRaisesRegex(TemplateInputError, "callout.lines"):
            status_track_svg(track(320, ["验收资料" * 20]), diagram_colors())

    def test_long_status_note_leaves_legacy_row_size_and_protects_gutter(self):
        doc = track(320, ["复核签收单", "登记入库量"])
        doc["items"][0]["note"] = "先核对签收记录及缺货数量明细单"
        root = ET.fromstring(status_track_svg(doc, diagram_colors())[0])
        self.assertEqual({e.get("font-size") for e in tags(root, "nt")}, {"14"})
        for label, note in zip(tags(root, "lb"), tags(root, "nt")):
            self.assertLess(geometry(label)[1], geometry(note)[0])

    def test_tiny_horizontal_card_keeps_link_with_target(self):
        doc = track(1100, [], title="查")
        doc["callout"]["target"] = 2
        root = ET.fromstring(status_track_svg(doc, diagram_colors())[0])
        box = tags(root, "cb")[0]
        x = float(tags(root, "lk")[0].get("x1"))
        self.assertAlmostEqual(float(tags(root, "nd")[2].get("cx")), x, places=1)
        self.assertGreater(x, float(box.get("x")))
        self.assertLess(x, float(box.get("x")) + float(box.get("width")))


if __name__ == "__main__":
    unittest.main()
