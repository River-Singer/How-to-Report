"""Read back map marks including the trailing width of native text."""
from copy import deepcopy
from itertools import pairwise
import math
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base
from test_chart_map_insets import FT, SCALED, SYMBOL, _polygon
from test_chart_spatial_fit import corners, disk_gap, inside, numbers, text_bounds
from test_joint_chart_geometry import _separated

charts = base.charts


def grid(labels=("1", "L", "Y", "H"), *, columns=2, diamond=False):
    regions = []
    for i, label in enumerate(labels):
        x, y = i % columns, i // columns
        vertices = ([(.5, 0), (1, .5), (.5, 1), (0, .5)] if diamond else
                    [(0, 0), (1, 0), (1, 1), (0, 1)])
        regions.append(dict(id=f"zone-{i}", label=label, value=i+2,
                            boundary=[[x+a, y+b] for a, b in vertices]))
    return {"coordinates": "planar", "regions": regions}


class RegionPaddingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def draw(self, data, height, *, origin=(0, 0), key=SYMBOL, metadata=FT, options=None):
        item = dict(id="map", type="chart", asset="chart."+key, frame=[*origin, 400, height],
                    data=data, metadata=metadata, options=options or {})
        original = deepcopy(item)
        root = charts.render_chart_asset(self.renderer, item)
        self.assertEqual(item, original)
        return root

    def assert_clear(self, label, polygon, disks):
        a, b, u, v = text_bounds(label)
        u += .35 * float(label.get("font-size"))
        native = (a, b, u, v)
        self.assertTrue(all(inside(p, polygon) for p in corners(native)))
        self.assertTrue(all(disk_gap(native, d) > 1.99 for d in disks))
        # A re-entrant edge can cross the label without losing any corner.
        rect = ((a+u)/2, (b+v)/2, (u-a)/2, (v-b)/2)
        for edge in pairwise(polygon + polygon[:1]):
            self.assertTrue(_separated(rect, list(edge), 1.99))

    def inspect(self, node, data, *, symbols=True):
        disks = [numbers(n, "cx cy r") for n in node.findall("./{*}circle")]
        labels = node.findall("./{*}text")
        paths = node.findall("./{*}path")
        self.assertEqual(len(disks), sum(r["value"] > 0 for r in data["regions"]) if symbols else 0)
        scales = []
        for row, path, label in zip(data["regions"], paths, labels, strict=True):
            polygon = _polygon(path)
            self.assertEqual(label.text, row["label"])
            self.assertEqual(float(label.get("font-size")), 16.)
            self.assert_clear(label, polygon, disks)
            if symbols and row["value"]:
                cx, cy, radius = disks[len(scales)]
                self.assertGreaterEqual(radius, 1)
                self.assertAlmostEqual(cx, sum(p[0] for p in polygon)/4, delta=.001)
                self.assertAlmostEqual(cy, sum(p[1] for p in polygon)/4, delta=.001)
                scales.append(radius**2 / row["value"])
        if scales:
            self.assertAlmostEqual(min(scales), max(scales))
        return disks

    def test_diagonal_retains_full_symbol_size_under_translation(self):
        data = grid()
        baseline = None
        for x, y in [(0, 0), (113.5, 22.12), (64, 152.866667)]:
            node = self.draw(data, 164.5, origin=(x, y))
            disks = self.inspect(node, data)
            tx, ty = numbers(node.findall("./{*}text")[-1], "x y")
            cx, cy, radius = disks[-1]
            # The original shared radius is limited by the final label's
            # advance and padding. Clearing the native tail must not reduce it.
            a, _, b, _ = text_bounds(node.findall("./{*}text")[-1])
            self.assertAlmostEqual(radius, (164.5-16)/4 - (b-a) - 6)
            self.assertGreater(tx, cx)
            self.assertGreater(ty - .35*16, cy + radius)
            current = [(float(t.get("x"))-x, float(t.get("y"))-y) for t in node.findall("./{*}text")]
            if baseline is not None:
                for point, old in zip(current, baseline, strict=True):
                    self.assertLess(math.dist(point, old), 1e-6)
            baseline = current

    def test_compressed_chart_keeps_zero_and_tiny_positive_floor(self):
        data = grid(("0", "L", "西", "北"))
        data["regions"][0]["value"] = 0
        for height in (128, 140):
            disks = self.inspect(self.draw(data, height), data)
            self.assertLess(disks[-1][2], .12*(height-16))
        data["regions"][0]["value"] = 1e-12
        with self.assertRaisesRegex(base.TemplateInputError, "insufficient room"):
            self.draw(data, 140)

    def test_maximum_grid_has_one_solve_per_cell_and_rejects_extra_region(self):
        data = grid(["D"]*30, columns=6)
        for i, row in enumerate(data["regions"]):
            row["value"] = 100 + i
        with patch.object(charts, "_flow_label_center", wraps=charts._flow_label_center) as solve:
            node = self.draw(data, 336)
        disks = self.inspect(node, data)
        self.assertEqual(solve.call_count, 30)
        self.assertGreater(disks[-1][2], 11)
        with self.assertRaisesRegex(base.TemplateInputError, "regions"):
            self.draw(grid(["D"]*31, columns=6), 336)

    def test_diamond_refinement_is_bounded_and_preserves_verified_positions(self):
        data = grid(["D"]*4, diamond=True)
        for row in data["regions"]:
            row["value"] = 1
        with patch.object(charts, "_flow_label_center", wraps=charts._flow_label_center) as solve:
            node = self.draw(data, 175)
        self.inspect(node, data)
        self.assertGreater(solve.call_count, 4)
        # At most two initial views, one clearance scan and two final views.
        self.assertLessEqual(solve.call_count, 5*4)
        self.assertEqual(ET.tostring(node), ET.tostring(self.draw(data, 175)))

    def test_common_scale_is_independent_of_diamond_order(self):
        data = grid(["D"]*4, diamond=True)
        rows = data["regions"]
        for height, feasible in ((177, 4.5), (240, 20.25)):
            reference = None
            for order in (rows, rows[::-1], rows[2:]+rows[:2]):
                specimen = dict(data, regions=order)
                with patch.object(charts, "_flow_label_center", wraps=charts._flow_label_center) as solve:
                    node = self.draw(specimen, height)
                self.assertLessEqual(solve.call_count, 5*len(rows))
                disks = self.inspect(node, specimen)
                actual = {r["id"]: d for r, d in zip(order, disks, strict=True)}
                # Both limits were attainable with the most constrained cell
                # first. A shared search budget previously reduced 20 to 1.58.
                self.assertGreater(actual["zone-3"][2], feasible)
                if reference is not None:
                    self.assertEqual(actual, reference)
                reference = actual
        with self.assertRaisesRegex(base.TemplateInputError, "zone-0.*insufficient room"):
            self.draw(data, 160)

    def test_reentrant_edge_and_mixed_regions_keep_their_own_labels(self):
        data = grid("ABCD", diamond=True)
        rows = data["regions"]
        rows[0]["boundary"] = [[0, 0], [1, 0], [1, 1], [.60, 1], [.60, .80], [.45, .80], [.45, 1], [0, 1]]
        for key in (SYMBOL, SCALED):
            reference = None
            for order in (rows, rows[::-1]):
                node = self.draw(dict(data, regions=order), 240, key=key)
                disks = [numbers(d, "cx cy r") for d in node.findall("./{*}circle")]
                self.assertEqual(len(disks), 4 if key == SYMBOL else 0)
                if reference is not None:
                    self.assertEqual(disks, reference[::-1])
                reference = disks
                for row, path, label in zip(order, node.findall("./{*}path"), node.findall("./{*}text"), strict=True):
                    self.assertEqual(label.text, row["label"])
                    self.assert_clear(label, _polygon(path), disks)

    def test_author_line_breaks_preserved_on_both_viewports(self):
        data = grid(["A\nB", "C", "D", "E"])
        for key in (SYMBOL, SCALED):
            node = self.draw(data, 240, key=key)
            labels = node.findall("./{*}text")
            self.assertEqual([label.text for label in labels], list("ABCDE"))
            self.assertEqual(labels[0].get("x"), labels[1].get("x"))
            self.assertAlmostEqual(float(labels[1].get("y")) - float(labels[0].get("y")), 22.8)
            disks = [numbers(d, "cx cy r") for d in node.findall("./{*}circle")]
            for label in labels[:2]:
                self.assert_clear(label, _polygon(node.find("./{*}path")), disks)
            marked = grid(["A\u00a0B\r\nC\u3000D", "E", "F", "G"])
            with patch.object(charts, "_flow_label_center", return_value=None):
                retry = self.draw(marked, 400, key=key)
            self.assertEqual([n.text for n in retry.findall("./{*}text")], ["A\u00a0B", "C\u3000D", "E", "F", "G"])
            for ambiguous in ("A\n\nB", "A\n", "A\n\u3000B", "A\tB\nC"):
                with self.assertRaisesRegex(base.TemplateInputError, "zone-0.*whitespace"):
                    self.draw(grid([ambiguous, "C", "D", "E"]), 400, key=key)

    def test_scaled_text_clearance_and_infeasible_retry(self):
        data = grid(("北", "Q", "3", "Y"))
        data["regions"][0]["value"] = 1
        node = self.draw(data, 178, key=SCALED)
        self.inspect(node, data, symbols=False)
        with patch.object(charts, "_flow_label_center", return_value=None) as solve:
            fallback = self.draw(data, 315)
            standalone = self.draw(data, 315, metadata={})
            self.assertEqual(ET.tostring(fallback), ET.tostring(standalone))
            self.assertLessEqual(solve.call_count, 4)
            solve.reset_mock()
            self.draw(data, 315, options={"title": "区域分布"})
            solve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
