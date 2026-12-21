"""Read projected marks and label envelopes back from native chart SVG."""
from copy import copy, deepcopy
from itertools import combinations, pairwise
import math
import random
import unittest
from xml.etree import ElementTree as ET

import test_chart_spatial_fit as geometry
from test_joint_chart_geometry import _points, _separated
from presentation_palette import contrast_ratio

charts = geometry.charts


class ChartRegionLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry.SpatialFitTests.setUpClass()
        cls.renderer = geometry.SpatialFitTests.renderer

    def draw(self, kind, data, size=(671.2, 383.543), *, renderer=None, **options):
        original = deepcopy(data)
        renderer = self.renderer if renderer is None else renderer
        item = {"id": "asset", "type": "chart", "asset": "chart." + kind,
                "frame": [45.25, 37.5, *size], "data": data}
        if options:
            item["options"] = options
        node = charts.render_chart_asset(renderer, item)
        self.assertEqual(original, data)
        self.assertEqual(ET.tostring(node), ET.tostring(charts.render_chart_asset(renderer, item)))
        return node

    def check_projection(self, node, points, extent, lonlat=False):
        # Derive the expected uniform scale directly from the frame and input.
        x, y, w, h = map(float, node.attrib["data-pptx-bounds"].split())
        left, top, right, bottom = x + max(80., .1 * w), y + 16, x + w - 32, y + h - 48
        factor = math.cos(math.radians(sum(p[1] for p in extent) / len(extent))) if lonlat else 1.
        xs, ys = zip(*extent)
        scale = min((right - left) / ((max(xs) - min(xs)) * factor), (bottom - top) / (max(ys) - min(ys)))
        circles = node.findall("./{*}circle")
        self.assertEqual(len(circles), len(points))
        for (a, b), circle in zip(points, circles, strict=True):
            px, py, r = geometry.numbers(circle, "cx cy r")
            self.assertAlmostEqual(px, (left + right) / 2 + (a - (min(xs) + max(xs)) / 2) * scale * factor, delta=.002)
            self.assertAlmostEqual(py, (top + bottom) / 2 - (b - (min(ys) + max(ys)) / 2) * scale, delta=.002)
            self.assertEqual(r, 3)

    def check_regions(self, node, names):
        paths = node.findall("./{*}path")
        circles = node.findall("./{*}circle")
        labels = node.findall("./{*}text")
        self.assertEqual([l.text for l in labels], names)
        self.assertEqual(list(node), paths + circles + labels)
        polygons = [_points(e) for e in paths]
        for index, label in enumerate(labels):
            self.assertGreaterEqual(contrast_ratio(label.attrib["fill"], paths[index].attrib["fill"]), 4.5)
            self.assertEqual(float(label.attrib["font-size"]), 16.)
            a, b, c, d = geometry.text_bounds(label)
            # Verify clearance with an additional 2pt of right-side bearing.
            c += 8 / 3
            rect = (a, b, c, d)
            for circle in circles:
                self.assertGreater(geometry.disk_gap(rect, geometry.numbers(circle, "cx cy r")), 1.5)
            for j, polygon in enumerate(polygons):
                self.assertTrue(all(geometry.inside(pt, polygon) == (j == index) for pt in geometry.corners(rect)))
                envelope = ((a + c) / 2, (b + d) / 2, (c - a) / 2, (d - b) / 2)
                for u, v in pairwise(polygon + polygon[:1]):
                    self.assertTrue(_separated(envelope, [u, v], float(paths[j].attrib["stroke-width"]) / 2 + 1))

    def test_dot_density_keeps_every_event_and_clears_the_full_region(self):
        data = charts._example("dot-density")["data"]
        for size in ((1160, 238.133), (530, 360), (970, 540)):
            with self.subTest(size=size):
                root = self.draw("dot-density", data, size)
                self.check_regions(root, [r["label"] for r in data["regions"]])
                extent = [p for row in data["regions"] for p in row["boundary"]] + data["points"]
                self.check_projection(root, data["points"], extent)

    def test_concave_lonlat_and_point_only_layers_retain_actual_locations(self):
        polygon = [[0, 0], [4, 0], [4, 4], [3, 4], [3, 1], [1, 1], [1, 4], [0, 4]]
        events = [[.5, 1.5], [3.5, 1], [3, 2], [2, .3], [2, .3]]
        data = {"coordinates": "lonlat", "regions": [{"id": "x", "label": "分组", "boundary": polygon, "value": 0}],
                "points": events}
        root = self.draw("dot-density", data, (520, 306))
        self.check_regions(root, ["分组"])
        self.check_projection(root, events, polygon + events, True)
        data["regions"] = []
        root = self.draw("dot-density", data)
        self.check_projection(root, events, events, True)
        self.assertFalse(root.findall("./{*}text"))

    def test_voronoi_sites_near_boundary_and_random_interior_stay_in_their_cells(self):
        rng = random.Random(43851)
        cases = [[[2, 2], [6, 1], [4, 5], [9, 4]], [[1, 0], [10, 1], [0, 6], [10, 6]]]
        for _ in range(5):
            cases.append([[x + rng.uniform(-.8, .8), y + rng.uniform(-.9, .9)]
                          for x, y in ((2, 1), (8, 1), (2, 5), (8, 5))])
        for i, points in enumerate(cases):
            with self.subTest(positions=i):
                names = list("ABCD" if i == 0 else "东南西北")
                data = {"bounds": [0, 0, 10, 6],
                        "sites": [{"label": name, "point": pt} for name, pt in zip(names, points, strict=True)]}
                root = self.draw("voronoi", data)
                self.check_regions(root, names)
                self.check_projection(root, points, [(0, 0), (10, 6)])
                for path, cell in zip(root.findall("./{*}path"), charts._voronoi_cells(data), strict=True):
                    xy = _points(path)
                    self.assertEqual(len(xy), len(cell))
                    for (x, y), (a, b) in zip(xy, cell, strict=True):
                        # This viewport is height-limited.
                        scale = (383.543 - 64) / 6
                        self.assertAlmostEqual(x, 45.25 + (671.2 + 80 - 32) / 2 + (a - 5) * scale, delta=.002)
                        self.assertAlmostEqual(y, 37.5 + 16 + (6 - b) * scale, delta=.002)

    def test_tiny_cell_and_fully_obstructed_region_fail_without_moving_data(self):
        data = {"bounds": [0, 0, 10, 6],
                "sites": [{"label": "站点", "point": [x, 1]} for x in (1, 1.1, 1.2)]}
        with self.assertRaisesRegex(charts.TemplateInputError, "voronoi region 1"):
            self.draw("voronoi", data)
        square = [[0, 0], [4, 0], [4, 4], [0, 4]]
        data = {"coordinates": "planar", "regions": [{"id": "X", "label": "密集区域", "value": 1, "boundary": square}],
                "points": [[i / 10, j / 6] for i in range(40) for j in range(25)]}
        original = deepcopy(data)
        with self.assertRaisesRegex(charts.TemplateInputError, "dot-density region 'X'"):
            self.draw("dot-density", data, (520, 306))
        self.assertEqual(original, data)

    def test_voronoi_bisectors_are_invariant_to_translation_and_uniform_scale(self):
        for offset, scale in ((0., 1.), (1e10, 1.), (1e14, 1.), (0., 1e-9), (0., 1e158)):
            with self.subTest(offset=offset, scale=scale):
                end = offset + 10 * scale
                top = offset + 6 * scale
                sites = [[offset + x * scale, offset + 3 * scale] for x in (2, 8)]
                data = {"bounds": [offset, offset, end, top],
                        "sites": [{"point": point, "label": label} for point, label in zip(sites, "AB", strict=True)]}
                root = self.draw("voronoi", data)
                self.check_regions(root, ["A", "B"])
                self.check_projection(root, sites, [(offset, offset), (end, top)])
                left, right = map(_points, root.findall("./{*}path"))
                midpoint = 45.25 + (671.2 + 80 - 32) / 2
                self.assertAlmostEqual(max(x for x, _ in left), midpoint, delta=.002)
                self.assertAlmostEqual(min(x for x, _ in right), midpoint, delta=.002)

    def test_large_offset_density_points_keep_their_ink_and_clear_the_scenario(self):
        renderer = copy(self.renderer)
        renderer.tokens = deepcopy(renderer.tokens)
        renderer.tokens["theme"]["slots"]["accent2"] = "#EEF4FA"
        offset = 1e10
        polygon = [[offset + x, offset + y] for x, y in ((0, 0), (10, 0), (10, 6), (0, 6))]
        data = {"coordinates": "planar", "regions": [{"id": "A", "label": "甲", "boundary": polygon, "value": 0}],
                "points": [[offset + 2, offset + 3], [offset + 10, offset + 6]]}
        node = self.draw("dot-density", data, renderer=renderer)
        self.check_projection(node, data["points"], polygon + data["points"])
        for mark in node.findall("./{*}circle"):
            self.assertGreaterEqual(contrast_ratio(mark.attrib["fill"], "#EEF4FA"), 3)
        for kind, source in (("dot-density", data), ("voronoi", charts._example("voronoi")["data"])):
            chart = self.draw(kind, source, (620, 365), scenario="actual")
            tag = chart.findall("./{*}text")[0]
            self.assertEqual(tag.text, "[AC]")
            bottom = float(tag.attrib["y"]) + .3 * float(tag.attrib["font-size"])
            for path in chart.findall("./{*}path"):
                self.assertGreater(min(y for _, y in _points(path)), bottom)
            for circle in chart.findall("./{*}circle"):
                self.assertGreater(float(circle.attrib["cy"]) - float(circle.attrib["r"]), bottom)
        data.update(regions=[], points=[[0, 0], [1e-310, 1e-310]])
        with self.assertRaisesRegex(charts.TemplateInputError, "finite projected viewport"):
            self.draw("dot-density", data)

    def test_maximum_event_count_and_site_count_keep_every_native_mark(self):
        data = {"coordinates": "planar",
                "regions": [{"id": "A", "label": "地块", "boundary": [[0, 0], [10, 0], [10, 6], [0, 6]], "value": 0}],
                "points": [[i % 40 / 10, i // 40 / 10] for i in range(1000)]}
        chart = self.draw("dot-density", data, (1180, 600))
        self.check_regions(chart, ["地块"])
        self.check_projection(chart, data["points"], [(0, 0), (10, 6)])
        sites = [{"point": [x + .5, y + .5], "label": str(y * 6 + x)} for x in range(6) for y in range(5)]
        chart = self.draw("voronoi", {"bounds": [0, 0, 6, 5], "sites": sites}, (1180, 600))
        self.check_regions(chart, [row["label"] for row in sites])
        self.check_projection(chart, [row["point"] for row in sites], [(0, 0), (6, 5)])

    def test_authored_lines_use_the_whole_measured_band_and_keep_quantities(self):
        for kind, field in (("dot-density", "regions"), ("voronoi", "sites")):
            with self.subTest(kind=kind):
                data = charts._example(kind)["data"]
                data[field][0]["label"] = "南段\n15次"
                node = self.draw(kind, data, (860, 510))
                labels = node.findall("./{*}text")
                self.assertEqual([e.text for e in labels[:2]], ["南段", "15次"])
                self.assertEqual(labels[0].get("x"), labels[1].get("x"))
                upper, lower = map(geometry.text_bounds, labels[:2])
                self.assertGreater(lower[1] - upper[3], 2.)
                for box in (upper, lower):
                    for circle in node.findall("./{*}circle"):
                        self.assertGreater(geometry.disk_gap(box, geometry.numbers(circle, "cx cy r")), 2.)

    def test_venn_names_and_caption_clear_outer_strokes_without_resizing_circles(self):
        for count in (2, 3):
            data = {"sets": charts._example("venn")["data"]["sets"][:count]}
            for w, h in ((671.2, 383.543), (1152, 222.48), (340, 420)):
                with self.subTest(count=count, width=w):
                    node = self.draw("venn", data, (w, h))
                    names = node.findall("./{*}text")
                    circles = node.findall("./{*}circle")
                    self.assertEqual([e.text for e in names[:count]], [s["label"] for s in data["sets"]])
                    note = names[count + (1 << count) - 1:]
                    self.assertEqual(" ".join(e.text for e in note), "Schematic area; labels show exact set counts")
                    tri = math.sqrt(3) / 2 if count == 3 else 0.
                    expected = min((w - 8) / 3, (h - 8 - 25.6 * (count - 1 + len(note))) / (2 + tri))
                    for circle in circles:
                        cx, cy, r = geometry.numbers(circle, "cx cy r")
                        self.assertAlmostEqual(r, expected)
                        half_stroke = float(circle.attrib["stroke-width"]) / 2
                        for label in names[:count] + note:
                            gap = geometry.disk_gap(geometry.text_bounds(label), (cx, cy, r + half_stroke))
                            self.assertGreater(gap, 3.)
                    for a, b in combinations(names, 2):
                        a, b = geometry.text_bounds(a), geometry.text_bounds(b)
                        self.assertGreater(max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]), 1)

    def test_multiline_venn_names_and_native_three_digit_counts(self):
        data = {"sets": [{"label": name, "members": [f"{i}-{j}" for j in range(150)]}
                         for i, name in enumerate(("门店", "区域", "部门"))]}
        with self.assertRaisesRegex(charts.TemplateInputError, "venn region .*count label"):
            self.draw("venn", data, (1152, 222.48))
        data["sets"][0]["label"] = "门店\n华东"
        data["sets"][2]["label"] = "部门\n华中"
        chart = self.draw("venn", data, (950, 410))
        texts = chart.findall("./{*}text")
        self.assertEqual([e.text for e in texts[:5]], ["门店", "华东", "区域", "部门", "华中"])
        self.assertEqual([e.text for e in texts[5:12]], ["150", "150", "0", "150", "0", "0", "0"])
        disks = [geometry.numbers(e, "cx cy r") for e in chart.findall("./{*}circle")]
        for name in texts[:5] + texts[12:]:
            for disk in disks:
                self.assertGreater(geometry.disk_gap(geometry.text_bounds(name), disk), 3)
        for mask, label in enumerate(texts[5:12], 1):
            a, b, c, d = geometry.text_bounds(label)
            rect = a, b, c + 8 / 3, d
            for i, (x, y, radius) in enumerate(disks):
                if mask & (1 << i):
                    self.assertLess(max(math.dist(p, (x, y)) for p in geometry.corners(rect)), radius - 1)
                else:
                    self.assertGreater(geometry.disk_gap(rect, (x, y, radius)), 1)
