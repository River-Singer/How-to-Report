"""Check native network topology, weight encoding, order and clearance independently."""
from copy import deepcopy
from fractions import Fraction
from itertools import combinations
import math
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base
import presentation_chart_network as network
from test_chart_spatial_fit import disk_gap, numbers, text_bounds
from test_joint_chart_geometry import _separated

charts = base.charts


def _network(count, links):
    return {"nodes": [{"id": str(i), "label": f"N{i}"} for i in range(count)],
            "links": [{"source": str(i), "target": str(j), "value": v} for i, j, v in links]}


def _distance(point, start, end):
    a, b = start
    dx, dy = end[0] - a, end[1] - b
    x, y = point[0] - a, point[1] - b
    t = min(1., max(0., (x * dx + y * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - t * dx, y - t * dy)


def _opposite(a, b, c, d):
    def side(p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return side(c) * side(d) < 0


class NetworkGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def draw(self, data, width=671.2, height=383.543, **options):
        item = {"id": "asset", "type": "chart", "asset": "chart.network", "data": data,
                "frame": [47.75, 46.5, width, height], "options": options}
        original = deepcopy(item)
        first = charts.render_chart_asset(self.renderer, item)
        self.assertEqual(item, original)
        self.assertEqual(ET.tostring(first), ET.tostring(charts.render_chart_asset(self.renderer, item)))
        return first

    def inspect(self, node, data, *, parallel=False):
        lines, circles = node.findall("./{*}line"), node.findall("./{*}circle")
        expected = [n["label"] for n in data["nodes"]]
        text = node.findall("./{*}text")
        labels = [t for t in text if t.text in expected]
        self.assertEqual([l.text for l in labels], expected)
        shapes = [e for e in node if e in lines + circles + labels]
        self.assertEqual(shapes, lines + circles + labels)
        self.assertEqual(len(circles), len(data["nodes"]))
        self.assertEqual(len(lines), len(data["links"]))
        ids = [n["id"] for n in data["nodes"]]
        sample = charts._Canvas(self.renderer, {"id": "sample", "asset": "chart.network", "frame": [0, 0, 960, 480]})
        points = {}
        for i, (name, circle) in enumerate(zip(ids, circles, strict=True)):
            x, y, radius = numbers(circle, "cx cy r")
            self.assertEqual(radius, 9.)
            self.assertEqual(circle.get("fill"), sample.colors[i % 6])
            points[name] = x, y
        for a, b in combinations(points.values(), 2):
            self.assertGreater(math.dist(a, b), 20.)
        segments = []
        maximum = max(row["value"] for row in data["links"])
        for line, edge in zip(lines, data["links"], strict=True):
            a, b = numbers(line, "x1 y1"), numbers(line, "x2 y2")
            width = float(line.attrib["stroke-width"])
            self.assertEqual(line.get("stroke"), sample.colors[3])
            exact_ratio = Fraction(edge["value"]) / Fraction(maximum)
            self.assertAlmostEqual(width, float(1 + 8 * exact_ratio))
            for p, field in ((a, "source"), (b, "target")):
                delta = math.dist(p, points[edge[field]])
                if parallel:
                    self.assertLessEqual(delta + width / 2, 8.50001)
                else:
                    self.assertLess(delta, 1e-5)
            for key, p in points.items():
                if key not in (edge["source"], edge["target"]):
                    self.assertGreater(_distance(p, a, b) - width / 2 - 9, 2)
            segments.append((a, b, width / 2))
        x0, y0, w, h = map(float, node.attrib["data-pptx-bounds"].split())
        for i, label in enumerate(labels):
            self.assertEqual(float(label.attrib["font-size"]), 16)
            self.assertEqual(label.get("fill"), sample.text_color)
            a, b, u, v = text_bounds(label)
            # Include a possible right shift of two typographic points.
            u += 8 / 3
            self.assertGreater(min(a - x0, b - y0, x0 + w - u, y0 + h - v), 2)
            box = ((a + u) / 2, (b + v) / 2, (u - a) / 2, (v - b) / 2)
            for start, end, radius in segments:
                self.assertTrue(_separated(box, [start, end], 1.5 + radius), (label.text, start, end))
            clearances = [disk_gap((a, b, u, v), (*point, 9)) for point in points.values()]
            self.assertGreater(min(clearances), 1.5)
            self.assertEqual(clearances.index(min(clearances)), i)
            for other in text:
                if other is not label:
                    left, top, right, bottom = text_bounds(other)
                    self.assertGreater(max(a - right, left - u, b - bottom, top - v), 1)
        return points, segments

    def test_reduced_crossings_across_aspect_ratios_preserve_real_bindings(self):
        data = charts._example("network")["data"]
        for w, h in ((1160, 237.134), (671.2, 383.543), (380, 570)):
            with self.subTest(width=w):
                points, lines = self.inspect(self.draw(data, w, h), data)
                xs, ys = zip(*points.values())
                self.assertGreater((max(xs) - min(xs)) / w, .66)
                self.assertGreater((max(ys) - min(ys)) / h, .55)
                for (a, b, _), (c, d, _) in combinations(lines, 2):
                    self.assertFalse(_opposite(a, b, c, d) and _opposite(c, d, a, b))

    def test_long_non_latin_labels_are_clear_of_chrome_and_real_weighted_spokes(self):
        data = _network(6, [(0, i, i * 2.5) for i in range(1, 6)])
        for i, row in enumerate(data["nodes"]):
            row["label"] = f"受理中心 {i} 部"
        data["nodes"] = data["nodes"][2:] + data["nodes"][:2]
        node = self.draw(data, 870, 455, title="业务网络", scenario="actual", note="数据说明",
                         x_label="记录单位", y_label="样本")
        self.inspect(node, data)
        values = [e.text for e in node.findall("./{*}text")]
        for value in ("业务网络", "样本", "记录单位", "数据说明", "[AC]"):
            self.assertIn(value, values)

    def test_pair_dense_graph_and_twenty_nodes_keep_clearance(self):
        for n, edges in [(2, [(1, 0, 30)]),
                         (20, [(i, (i + 1) % 20, 1 + i) for i in range(20)]),
                         (7, [(i, j, 1 + i + j) for i, j in combinations(range(7), 2)])]:
            with self.subTest(nodes=n):
                data = _network(n, edges)
                self.inspect(self.draw(data, 975, 490), data)

    def test_repeated_pairs_use_separate_ports_or_reject_without_merging(self):
        for u, v in ((0, 1), (1, 0)):
            data = _network(2, [(0, 1, 30), (u, v, 20)])
            _, lines = self.inspect(self.draw(data), data, parallel=True)
            (a, _, r), (c, d, s) = lines
            self.assertGreaterEqual(_distance(a, c, d) - r - s, 1.49)
        data = _network(2, [(0, 1, 30), (1, 0, 30)])
        with self.assertRaisesRegex(charts.TemplateInputError, "network links.*parallel"):
            self.draw(data)

    def test_unplaceable_label_fails_without_truncating(self):
        data = _network(2, [(0, 1, 4)])
        data["nodes"][1]["label"] = "极长名称" * 14
        before = deepcopy(data)
        with self.assertRaisesRegex(charts.TemplateInputError, "network"):
            self.draw(data, 320, 180)
        self.assertEqual(data, before)

    def test_translated_frame_at_zero_radius_boundary_uses_next_clear_ellipse(self):
        data = _network(3, [(0, 1, 200), (0, 2, 80)])
        data["nodes"][0]["label"] = "综合管理协调科"
        canvas = charts._Canvas(self.renderer, {"id": "x", "asset": "chart.network", "frame": [0, 0, 640, 250]})
        span = sum(charts._label_span(canvas, data["nodes"][0]["label"]))
        width = math.nextafter(2 * (canvas.size / 2 + 9 + span + .4 * canvas.size + 1), math.inf)
        reference = None
        for origin in (0, 250, 720):
            with self.subTest(origin=origin):
                item = {"id": "asset", "type": "chart", "asset": "chart.network",
                        "data": data, "frame": [origin, 250, width, 250]}
                points, _ = self.inspect(charts.render_chart_asset(self.renderer, item), data)
                relative = [(round(x - origin, 5), round(y, 5)) for x, y in points.values()]
                if reference is None:
                    reference = relative
                self.assertEqual(relative, reference)

    def test_three_oblique_parallel_links_keep_direction_and_finite_widths(self):
        data = _network(3, [(0, 1, 1.2e307), (1, 0, 1e307), (0, 1, 2e307), (1, 2, 1e308)])
        _, lines = self.inspect(self.draw(data, 850, 330), data, parallel=True)
        for (a, b, r), (c, d, s) in combinations(lines[:3], 2):
            self.assertGreaterEqual(min(_distance(a, c, d), _distance(b, c, d)) - r - s, 1.49)

    def test_node_and_edge_limits_keep_search_bounded_without_silent_omissions(self):
        pairs = list(combinations(range(20), 2))[:80]
        data = _network(20, [(i, j, 1 + i + j) for i, j in pairs])
        before = deepcopy(data)
        with patch.object(network, "_positions", wraps=network._positions) as positions:
            with self.assertRaisesRegex(charts.TemplateInputError, "network: no clear placement"):
                self.draw(data, 320, 160)
        self.assertGreater(positions.call_count, 0)
        self.assertLessEqual(positions.call_count, 18)
        self.assertEqual(data, before)
