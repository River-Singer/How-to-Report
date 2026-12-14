"""Keep quantities in one line when a fork label can do so without extra rows."""
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

import presentation_ui_diagrams as diagrams
from report_ppt import TemplateInputError


def _cause(text, width=663, title=False):
    cause = dict(title=text) if title else dict(title="原因", note=text)
    spec = dict(canvas_width=width, source={"label": "分类"}, cause=cause,
                paths=[dict(title=t, outcome=t) for t in ("甲", "乙")])
    svg, _, _ = diagrams.fork_paths_svg(spec, diagrams.diagram_colors())
    tag = "ct" if title else "cn"
    return [node for node in ET.fromstring(svg) if re.fullmatch("fk-" + tag + r"\d+", node.get("id", ""))]


class ForkQuantityTests(unittest.TestCase):
    def assert_rows(self, text, expected, width=663, title=False):
        nodes = _cause(text, width, title)
        self.assertEqual([n.text for n in nodes], expected)
        self.assertEqual("".join(text.split()), "".join("".join(expected).split()))
        measure = diagrams._track_measure()
        for node in nodes:
            size = float(node.get("font-size"))
            self.assertEqual(size, 16 if title else 14)
            self.assertEqual(node.get("font-weight") == "700", title)
            self.assertLessEqual(measure(node.text, size, title), (width - 116) * .17 - 18)

    def test_actual_width_retry_keeps_days_together(self):
        room = (663 - 116) * .17 - 18
        text = "已滞后 9 天"
        self.assertEqual(diagrams.wrap(text, 14, room, 2, "note"), [text])
        self.assertGreater(diagrams._track_measure()(text, 14), room)
        self.assert_rows(text, ["已滞后", "9 天"])
        self.assert_rows(text, [text], width=800)

    def test_primary_break_moves_only_in_the_fork_label(self):
        text = "合计 9 个工作日"
        self.assert_rows(text, ["合计", "9 个工作日"])
        self.assertEqual(diagrams.wrap(text, 14, (663 - 116) * .17 - 18, 2, "note"),
                         ["合计 9", "个工作日"])

    def test_grouped_signed_decimal_percent_and_latin_units_are_preserved(self):
        for width, text, expected in [
            (700, "实收1,840条", ["实收", "1,840条"]),
            (700, "项目 -2.4 天", ["项目", "-2.4 天"]),
            (663, "合计 34.65 万元", ["合计", "34.65 万元"]),
            (663, "增长了 9.5 %", ["增长了", "9.5 %"]),
            (663, "增长 9.5 ％", ["增长", "9.5 ％"]),
            (850, "上周增加 8.2 GB", ["上周增加", "8.2 GB"]),
            (730, "估计 23.3 天后", ["估计", "23.3 天后"]),
        ]:
            with self.subTest(text=text):
                self.assert_rows(text, expected, width)

    def test_multiple_quantities_and_punctuation(self):
        self.assert_rows("发生 9 次、3 天", ["发生", "9 次、3 天"])
        self.assert_rows("等待“9 天”内", ["等待", "“9 天”内"])
        self.assert_rows("等待 9 天后完成 2 项", ["等待", "9 天后完", "成 2 项"], title=True)

    def test_hard_break_has_priority_even_inside_a_quantity(self):
        self.assert_rows("已滞后 9\n天", ["已滞后 9", "天"])
        self.assert_rows("本周\n预计 9 天内", ["本周", "预计", "9 天内"], title=True)
        with self.assertRaises(TemplateInputError):
            _cause("尚需\n9\n天")

    def test_do_not_reinterpret_trailing_digits_or_overflow_the_slot(self):
        self.assert_rows("订单 8/9 天", ["订单 8/9", "天"])
        self.assert_rows("123.45 个工作日", ["123.45", "个工作日"])
        for text in ("SKU9 台", "AB-9 天", "9 kgf", "1.2.3 人", "22:45 分", "A12.4 天"):
            with self.subTest(text=text):
                self.assertIsNone(diagrams._FORK_QUANTITY.search(text))
        with self.assertRaises(TemplateInputError):
            _cause("复核 9 天的工作量" * 20)


if __name__ == "__main__":
    unittest.main()
