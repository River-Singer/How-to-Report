"""Native value labels must clear all series, including later ones and legends."""
from copy import deepcopy
from itertools import pairwise
import math
import unittest
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base
from test_joint_chart_geometry import _points, _separated

charts = base.charts


def _data(*rows):
    return {"categories": [str(i + 1) for i in range(len(rows[0]))],
            "series": [{"name": f"组{i}", "values": row} for i, row in enumerate(rows)]}


class PointLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def render(self, key, data, *, width=1180, height=465, **options):
        return charts.render_chart_asset(self.renderer, {
            "id": "asset", "type": "chart", "asset": "chart." + key,
            "data": data, "frame": [45.25, 38.5, width, height], "options": options,
        })

    def check(self, node, expected):
        from presentation_palette import contrast_ratio
        from text_measure import measure_text

        x0, y0, width, height = map(float, node.get("data-pptx-bounds").split())
        values = list(node)[-len(expected):]
        self.assertEqual([e.text for e in values], expected)
        obstacles, circles, boxes = [], [], []
        for e in list(node)[:-len(values)]:
            r = float(e.get("stroke-width", "0")) / 2
            if e.tag == base.SVG + "line":
                obstacles.append(([(float(e.get("x" + i)), float(e.get("y" + i))) for i in ("1", "2")], r))
            elif e.tag == base.SVG + "path":
                obstacles.extend(([a, b], r) for a, b in pairwise(_points(e)))
            elif e.tag == base.SVG + "circle":
                circles.append((float(e.get("cx")), float(e.get("cy")), float(e.get("r")) + r))
            elif e.tag == base.SVG + "rect":
                x, y, w, h = (float(e.get(k)) for k in ("x", "y", "width", "height"))
                boxes.append((x + w / 2, y + h / 2, w / 2 + r, h / 2 + r))
            elif e.tag == base.SVG + "text":
                x, y, size = (float(e.get(k)) for k in ("x", "y", "font-size"))
                w = measure_text("".join(e.itertext()), size=size, family=e.get("font-family"),
                                 weight=e.get("font-weight", "400"))
                offset = {"start": .5, "middle": 0, "end": -.5}[e.get("text-anchor", "start")]
                boxes.append((x + w * offset, y - .35 * size, w / 2, .65 * size))
        self.assertEqual(len(circles), len(expected))
        for label, (px, py, _) in zip(values, circles, strict=True):
            self.assertEqual(label.tag, base.SVG + "text")
            self.assertEqual(label.get("text-anchor"), "middle")
            self.assertGreaterEqual(contrast_ratio(label.get("fill"), "#FFFFFF"), 4.5)
            x, y, size = (float(label.get(k)) for k in ("x", "y", "font-size"))
            self.assertEqual(size, 16.)
            y -= .35 * size
            advance = measure_text(label.text, size=size, family=label.get("font-family"), include_headroom=False)
            # Include a 2pt right shift in the acceptance envelope. Check with
            # a separating-axis test, independent of the strip projection.
            rect = (x + 4 / 3, y, advance / 2 + 4 / 3, .65 * size)
            a, b, hw, hh = rect
            self.assertGreater(min(a - hw - x0, b - hh - y0, x0 + width - a - hw, y0 + height - b - hh), 1)
            for segment, radius in obstacles:
                self.assertTrue(_separated(rect, segment, radius + 1), (label.text, rect, segment))
            for cx, cy, radius in circles:
                self.assertGreater(math.hypot(max(abs(cx - a) - hw, 0), max(abs(cy - b) - hh, 0)), radius + 1)
                self.assertLessEqual(math.hypot(px - x, py - y), math.hypot(cx - x, cy - y) + 1e-5)
            for cx, cy, w, h in boxes:
                self.assertGreater(max(abs(cx - a) - w - hw, abs(cy - b) - h - hh), 1)
            boxes.append(rect)
        return list(zip(values, circles, strict=True))

    def test_signed_slope_endpoints_have_outer_flanks_and_original_order(self):
        data = _data([-5.73, 6.09], [-3.75, 2.71], [1.65, 3.46])
        original = deepcopy(data)
        expected = ["-5.73", "6.09", "-3.75", "2.71", "1.65", "3.46"]
        for width, height in ((1180, 462.75), (660, 378)):
            with self.subTest(width=width):
                opts = dict(width=width, height=height, legend_position="top", decimals=2, show_values=True)
                node = self.render("slope", data, **opts)
                for i, (label, (px, _, _)) in enumerate(self.check(node, expected)):
                    self.assertGreater((float(label.get("x")) - px) * (1 if i % 2 else -1), 0)
                self.assertEqual(ET.tostring(node), ET.tostring(self.render("slope", data, **opts)))
                self.assertEqual(data, original)

    def test_later_crossings_rank_values_and_all_legend_positions(self):
        data = _data([20, -10, 2, 10, 5], [-10, 20, 5, 1, 8], [5, 10, 20, 5, 0])
        expected = {"line": "20 -10 2 10 5 -10 20 5 1 8 5 10 20 5 0",
                    "bump": "1 3 3 1 2 3 1 2 3 1 2 2 1 2 3"}
        for key, labels in expected.items():
            for legend in ("top", "bottom", "none", "right", "direct"):
                with self.subTest(key=key, legend=legend):
                    node = self.render(key, data, show_values=True, legend_position=legend)
                    self.check(node, labels.split())
        slope = _data([18, -7, 21], [-4, 19, 3])
        self.check(self.render("slope", slope, show_values=True), "18 -7 21 -4 19 3".split())

    def test_valley_on_bottom_axis_and_reference_line_through_last_point(self):
        data = _data([.3, -.2, .76, .5])
        data["reference_lines"] = [{"kind": "target", "value": .5}]
        node = self.render("line", data, height=650, title="比例", note="样本", x_label="周期", y_label="比例",
                           show_values=True, decimals=2, number_format="percent", show_gridlines=True)
        self.check(node, ["0.30%", "-0.20%", "0.76%", "0.50%"])
        self.assertIn("目标 0.5", "".join(node.itertext()))

    def test_shared_zero_endpoint_keeps_all_series_and_tied_ranks(self):
        data = _data([-2, 0], [2, 0], [5, 0], [9, 0])
        for key in ("line", "slope", "bump"):
            with self.subTest(key=key):
                node = self.render(key, data, width=730.25, height=338.75,
                                   show_values=True, legend_position="direct")
                expected = "4 1 3 1 2 1 1 1" if key == "bump" else "-2 0 2 0 5 0 9 0"
                pairs = self.check(node, expected.split())
                self.assertEqual(len({(x, y) for _, (x, y, _) in pairs[1::2]}), 1)
                self.assertEqual(len({(e.get("x"), e.get("y")) for e, _ in pairs[1::2]}), 4)

    def test_dense_data_rejects_instead_of_hiding_labels_and_opt_out_is_unchanged(self):
        data = _data(*[[i + j % 2 for j in range(18)] for i in range(6)])
        for key in ("line", "bump"):
            with self.subTest(key=key):
                original = ET.tostring(self.render(key, data, width=790, height=235))
                with self.assertRaisesRegex(charts.TemplateInputError, "point labels exceed chart capacity"):
                    self.render(key, data, width=790, height=235, show_values=True, decimals=3)
                self.assertEqual(original, ET.tostring(self.render(key, data, width=790, height=235, show_values=False)))
