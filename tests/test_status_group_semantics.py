"""Status captions preserve evidence strength and fit their group lane."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_canvas_svg import _engine_helpers
from presentation_ui_diagrams import TemplateInputError, diagram_colors, status_track_svg


def render(width, states, **kw):
    items = [dict(label=f"检查{i}", status=s) for i, s in enumerate(states)]
    spec = dict(items=items, canvas_width=width, **kw)
    before = deepcopy(spec)
    markup, _, _ = status_track_svg(spec, diagram_colors())
    assert spec == before
    return [e for e in ET.fromstring(markup) if e.get("id", "").startswith("st-grp")]


def span(e):
    w = _engine_helpers()["measure_text"](e.text, size=float(e.get("font-size")),
                                          family=e.get("font-family"), weight=e.get("font-weight"))
    x = float(e.get("x")) - (w / 2 if e.get("text-anchor") == "middle" else 0.)
    return x, x + w


class StatusGroupTests(unittest.TestCase):
    def test_risk_does_not_imply_delay(self):
        for states, text in [(("risk", "risk"), "风险"), (("DELAYED", "lagging"), "滞后"),
                             (("blocked", "blocked"), "阻塞"), (("blocked", "lagging"), "风险"),
                             (("risk", "delayed"), "风险")]:
            with self.subTest(states=states):
                a, b = ("completed", *states, "in_progress"), ("done", *states, "on_track")
                self.assertEqual([e.text for e in render(1000, a)],
                                 ["已完成 1 项", f"{text} 2 项", "推进中 1 项"])
                self.assertEqual(render(420, b)[0].text, f"已完成 1项 · 推进中 1项 · {text} 2项")

    def test_scope_changes_with_run_and_orientation(self):
        states = ["blocked", "active", "delayed", "lagging"]
        self.assertEqual([e.text for e in render(900, states)], ["阻塞 1 项", "推进中 1 项", "滞后 2 项"])
        self.assertEqual(render(410, states)[0].text, "推进中 1项 · 风险 3项")
        labels = dict(risk="待查", active="计划")
        self.assertEqual(render(410, states, group_labels=labels)[0].text, "计划 1项 · 待查 3项")
        self.assertEqual([e.text for e in render(900, states, group_labels=labels)],
                         ["待查 1 项", "计划 1 项", "待查 2 项"])
        self.assertFalse(render(410, states, summary=dict(value="3项", label="口径待核")))

    def test_horizontal_displacement_and_vertical_wrapping_keep_counts(self):
        states = ["risk", "active", "risk", "done", "active"]
        labels = dict(risk="必须先行核实", active="计划阶段")
        horizontal = render(800, states, group_labels=labels)
        self.assertEqual([e.text for e in horizontal],
                         ["必须先行核实 1 项", "计划阶段 1 项", "必须先行核实 1 项", "已完成 1 项", "计划阶段 1 项"])
        intervals = list(map(span, horizontal))
        self.assertGreaterEqual(intervals[0][0], 0)
        self.assertLessEqual(intervals[-1][1], 800)
        self.assertGreaterEqual(min(b[0] - a[1] for a, b in zip(intervals, intervals[1:])), 4.9)
        vertical = render(300, states, group_labels=labels)
        self.assertEqual([e.text for e in vertical], ["已完成 1项 · 计划阶段 2项", "必须先行核实 2项"])
        self.assertGreaterEqual(float(vertical[1].get("y")) - float(vertical[0].get("y")), 24)
        self.assertTrue(all(span(e)[1] <= 296 for e in vertical))

    def test_impossible_caption_reports_capacity(self):
        for width in (320, 680):
            with self.subTest(width=width), self.assertRaisesRegex(TemplateInputError, "group_labels: cannot fit"):
                render(width, ["risk", "active", "done"], group_labels={"risk": "待核事项" * 15})


if __name__ == "__main__":
    unittest.main()
