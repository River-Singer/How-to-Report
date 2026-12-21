"""Bounds clearance for composition_bar titles and measured orientation for interval_timeline."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from presentation_ui_diagrams import (
    TemplateInputError,
    composition_bar_svg,
    diagram_colors,
    interval_timeline_svg,
)

SVG = "{http://www.w3.org/2000/svg}"


class UiDiagramBoundsAndOrientationTests(unittest.TestCase):
    def setUp(self):
        self.colors = diagram_colors()
        self.events = [
            {"offset": 0, "label": "本周四 17:00 前", "action": "确定默认合并规则", "owner": "项目赞助人", "emphasis": True},
            {"offset": 1, "label": "周五上午前", "action": "提交例外清单", "owner": "销售大区"},
            {"offset": 6, "label": "下周三", "action": "执行 ERP 割接", "owner": "项目组"},
        ]

    def _axis_orientation(self, markup):
        root = ET.fromstring(markup)
        ax = next(el for el in root.iter(SVG + "line") if (el.get("id") or "").endswith("-ax1"))
        dx = abs(float(ax.get("x2")) - float(ax.get("x1")))
        dy = abs(float(ax.get("y2")) - float(ax.get("y1")))
        return "horizontal" if dx > dy else "vertical", root

    def test_composition_bar_title_insets_from_slot_left_edge(self):
        parts = [{"label": "主营业务", "value": 300, "tone": "focus"}, {"label": "配套服务", "value": 180}]
        for width in (374.7, 920.0):
            with self.subTest(width=width):
                markup, w, _ = composition_bar_svg(
                    {"canvas_width": width, "unit": "万元", "total": 480, "parts": parts}, self.colors
                )
                root = ET.fromstring(markup)
                tot = next(el for el in root.iter(SVG + "text") if (el.get("id") or "").endswith("-tot1"))
                self.assertGreaterEqual(float(tot.get("x")), 2.0)
                self.assertEqual(w, int(width))

    def test_interval_timeline_auto_uses_proportional_horizontal_in_landscape_slot(self):
        # Covers both half-slide (556x364) and wide 3-column split with slide ceiling (478, max_h=515)
        for width, max_h in ((556.0, 364.0), (478.0, 515.0)):
            with self.subTest(width=width, max_h=max_h):
                markup, w, h = interval_timeline_svg(
                    {"canvas_width": width, "_max_height": max_h, "events": self.events}, self.colors
                )
                orient, root = self._axis_orientation(markup)
                self.assertEqual(orient, "horizontal")
                self.assertLessEqual(h, max_h + 0.5)
                nodes = [float(el.get("cx")) for el in root.iter(SVG + "circle")]
                self.assertEqual(len(nodes), 3)
                # Preserve exact (0, 1, 6) time proportion
                ratio = (nodes[1] - nodes[0]) / (nodes[2] - nodes[0])
                self.assertAlmostEqual(ratio, 1.0 / 6.0, places=3)

    def test_interval_timeline_respects_explicit_vertical_orientation(self):
        markup, _, _ = interval_timeline_svg(
            {"canvas_width": 556.0, "_max_height": 364.0, "orientation": "vertical", "events": self.events},
            self.colors,
        )
        orient, _ = self._axis_orientation(markup)
        self.assertEqual(orient, "vertical")

    def test_interval_timeline_stays_vertical_in_portrait_or_shallow_slots(self):
        # Portrait slot (W < max_h) stays vertical
        m_portrait, _, _ = interval_timeline_svg(
            {"canvas_width": 360.0, "_max_height": 480.0, "events": self.events}, self.colors
        )
        self.assertEqual(self._axis_orientation(m_portrait)[0], "vertical")

        # Landscape slot shorter than horizontal natural height falls back to vertical without shrinking fonts
        m_shallow, _, _ = interval_timeline_svg(
            {"canvas_width": 548.0, "_max_height": 211.0, "events": self.events}, self.colors
        )
        self.assertEqual(self._axis_orientation(m_shallow)[0], "vertical")

        # Narrow landscape slot where horizontal labels collide falls back to vertical
        m_narrow, _, _ = interval_timeline_svg(
            {"canvas_width": 330.0, "_max_height": 320.0, "events": self.events}, self.colors
        )
        self.assertEqual(self._axis_orientation(m_narrow)[0], "vertical")

    def test_wide_auto_timeline_still_reports_label_collision(self):
        crowded = [{"label": s, "offset": n} for s, n in zip(("首批到货", "抽样检验", "入库交接", "年度复核"), (0, 1, 2, 300))]
        with self.assertRaisesRegex(TemplateInputError, "label collides with neighbours"):
            interval_timeline_svg({"canvas_width": 800.0, "_max_height": 360.0, "events": crowded}, self.colors)


if __name__ == "__main__":
    unittest.main()
