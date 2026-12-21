"""Native map marks and Priestley intervals under computed chart resizing."""
from copy import deepcopy
from itertools import pairwise
import unittest
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base

charts = base.charts


def _points(path):
    values = [float(v) for v in path.get("d").split() if v not in {"M", "L", "Z"}]
    return list(zip(values[::2], values[1::2], strict=True))


def _separated(rect, polygon, pad):
    """Independent separating-axis test for a segment or filled arrow."""
    x, y, w, h = rect
    axes = [(1, 0), (0, 1)]
    axes.extend((b - v, u - a) for (a, b), (u, v) in pairwise(polygon + polygon[:1]))
    for dx, dy in axes:
        points = [dx * u + dy * v for u, v in polygon]
        mid = dx * x + dy * y
        margin = abs(dx) * (w + pad) + abs(dy) * (h + pad)
        if mid + margin < min(points) or max(points) < mid - margin:
            return True
    return False


class JointChartGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def render(self, key="flow-map", *, data=None, width=440.8, height=251.88, origin=(0, 0),
               options=None, metadata=None):
        return charts.render_chart_asset(self.renderer, {
            "id": "asset", "type": "chart", "asset": "chart." + key,
            "data": data if data is not None else charts._example(key)["data"],
            "options": options or {}, "frame": [*origin, width, height], "metadata": metadata or {},
        })

    def check_flow(self, node, data):
        from text_measure import measure_text

        regions, links = data["regions"], data["links"]
        polygons = [_points(p) for p in node.findall("./{*}path")]
        self.assertEqual(len(polygons), len(regions) + len(links))
        centers = {r["id"]: charts._centroid(poly)
                   for r, poly in zip(regions, polygons[:len(regions)], strict=True)}
        shapes = list(node)
        text = node.findall("./{*}text")
        first_text = shapes.index(text[0])
        self.assertTrue(all(e.tag == base.SVG + "text" for e in shapes[first_text:]))
        self.assertEqual("".join(e.text for e in text), "".join(r["label"] for r in regions))
        maximum = max(e["value"] for e in links)
        marks = []
        for link, line, tip in zip(links, node.findall("./{*}line"), polygons[len(regions):], strict=True):
            segment = [(float(line.get("x" + i)), float(line.get("y" + i))) for i in ("1", "2")]
            stroke = float(line.get("stroke-width"))
            self.assertAlmostEqual(stroke, 1 + 9 * link["value"] / maximum)
            for point, key in zip(segment, ("source", "target"), strict=True):
                for actual, expected in zip(point, centers[link[key]], strict=True):
                    self.assertAlmostEqual(actual, expected, delta=.01)
            for actual, expected in zip(tip[0], segment[1], strict=True):
                self.assertAlmostEqual(actual, expected, delta=.01)
            marks.extend([(segment, stroke / 2), (tip, 1.)])
        boxes = []
        for label in text:
            x, y, size = (float(label.get(k)) for k in ("x", "y", "font-size"))
            self.assertEqual(size, 16)
            hw = measure_text(label.text, size=size, family=label.get("font-family")) / 2
            box = (x, y - .35 * size, hw, .65 * size)
            for mark, radius in marks:
                self.assertTrue(_separated(box, mark, radius + 1.95), (label.text, box, mark))
            for cx, cy, w, h in boxes:
                self.assertTrue(abs(cx - box[0]) >= w + hw or abs(cy - box[1]) >= h + box[3])
            boxes.append(box)
        return boxes, polygons

    def test_diagonal_links_retain_centroids_weights_and_all_native_text(self):
        data = charts._example("flow-map")["data"]
        original = deepcopy(data)
        for w, h in ((440.8, 251.88), (663.2, 378.971), (1184, 490)):
            with self.subTest(width=w):
                node = self.render(data=data, width=w, height=h)
                boxes, polygons = self.check_flow(node, data)
                for (cx, cy, hw, hh), poly in zip(boxes, polygons[:4], strict=True):
                    x, y = zip(*poly)
                    self.assertGreater(min(cx - hw - min(x), max(x) - cx - hw,
                                           cy - hh - min(y), max(y) - cy - hh), 1.95)
                self.assertEqual(ET.tostring(node), ET.tostring(self.render(data=data, width=w, height=h)))
        self.assertEqual(data, original)

    def test_thin_arrow_and_vertical_links_do_not_cross_labels(self):
        data = charts._example("flow-map")["data"]
        data["links"] = [{"source": "A", "target": "B", "value": 1},
                         {"source": "A", "target": "C", "value": 100},
                         {"source": "C", "target": "D", "value": 40}]
        self.check_flow(self.render(data=data), data)

    def test_link_through_a_third_region_avoids_its_label_and_keeps_title(self):
        data = charts._example("flow-map")["data"]
        data["regions"] = data["regions"][:3]
        for i, region in enumerate(data["regions"]):
            region["boundary"] = [[i, 0], [i + 1, 0], [i + 1, 1], [i, 1]]
        data["links"] = [{"source": "A", "target": "C", "value": 12}]
        node = self.render(data=data, width=660, height=380, options={"title": "区域间流向"})
        self.assertEqual(node[-1].text, "区域间流向")
        node.remove(node[-1])
        self.check_flow(node, data)

    def test_concave_notch_and_noncrossing_labels(self):
        data = charts._example("flow-map")["data"]
        first, second = data["regions"][:2]
        first.update(label="完整分组中心",
                     boundary=[[0, 0], [4, 0], [4, 4], [2.1, 4], [2.1, 1], [1.9, 1], [1.9, 4], [0, 4]])
        second["boundary"] = [[4, 0], [8, 0], [8, 4], [4, 4]]
        data.update(regions=[first, second], links=[{"source": "A", "target": "B", "value": 1}])
        node = self.render(data=data, width=860, height=480)
        boxes, polys = self.check_flow(node, data)
        cx, cy, hw, hh = boxes[0]
        notch = polys[0][3:7]
        self.assertTrue(_separated((cx, cy, hw, hh), notch, 1.95))

    def test_balanced_wrap_or_declared_capacity_failure(self):
        data = charts._example("flow-map")["data"]
        data["regions"][0]["label"] = "服务闭环应急处置小组"
        node = self.render(data=data, width=520, height=300)
        boxes, _ = self.check_flow(node, data)
        self.assertEqual(len(boxes), 5)
        self.assertEqual(boxes[0][0], boxes[1][0])
        data["regions"][0]["label"] = "应急小组2026年12月29日跨区域响应情况"
        with self.assertRaisesRegex(base.TemplateInputError, "flow-map region 'A'"):
            self.render(data=data)
        with self.assertRaisesRegex(base.TemplateInputError, "cannot fit"):
            self.render(width=350, height=152)
        data = charts._example("flow-map")["data"]
        data["regions"][1]["boundary"] = data["regions"][0]["boundary"]
        with self.assertRaisesRegex(base.TemplateInputError, "cannot fit"):
            self.render(data=data)

    def tiles(self, data, origin=(0, 0), width=548, height=313.142857):
        node = self.render("equalised-cartogram", data=data, width=width, height=height, origin=origin)
        shapes = node.findall("./{*}rect")
        labels = node.findall("./{*}text")
        self.assertEqual(len(labels), len(data["regions"]))
        self.assertEqual(len({e.attrib["width"] for e in shapes}), 1)
        result = []
        for label, tile in zip(labels, shapes, strict=True):
            self.assertEqual(tile.attrib["width"], tile.attrib["height"])
            pos = tuple(round(float(tile.attrib[k]) - a, 8) for k, a in zip(("x", "y"), origin))
            result.append((label.text, tile.attrib["fill"], pos))
        self.assertEqual(len({p for _, _, p in result}), len(result))
        return result

    def test_tile_colors_follow_geographic_order_across_frames(self):
        data = charts._example("equalised-cartogram")["data"]
        before = deepcopy(data)
        initial = self.tiles(data)
        self.assertEqual([name for name, _, _ in initial], list("CDAB"))
        self.assertEqual(len({fill for _, fill, _ in initial}), 4)
        self.assertEqual(initial, self.tiles(data, (661.2, 152.866667)))
        for ratio in (1.75, 1.6, 1.5, 1.4, 4/3, 1.25, 1.2, 1.15, 1.1, 1.05):
            with self.subTest(ratio=ratio):
                moved = self.tiles(data, (711.62, 161.8581), height=548/ratio)
                self.assertEqual([r[:2] for r in initial], [r[:2] for r in moved])
        self.assertEqual(data, before)

    def test_tile_text_stays_inside_its_region_or_fails_without_changing_precision(self):
        from presentation_palette import contrast_ratio
        from text_measure import measure_text

        data = charts._example("equalised-cartogram")["data"]
        data["regions"][0]["label"] = "南部新材料科技园服务网"
        original = deepcopy(data)
        group = self.render("equalised-cartogram", data=data, width=548, height=313)
        labels = {}
        for obj in group:
            if obj.tag == base.SVG + "rect":
                left, top, w, h = (float(obj.get(k)) for k in ("x", "y", "width", "height"))
                background = obj.attrib["fill"]
                labels[(left, top)] = []
            elif obj.tag == base.SVG + "text":
                x, y, size = (float(obj.get(k)) for k in ("x", "y", "font-size"))
                half = measure_text(obj.text, size=size, family=obj.get("font-family")) / 2
                self.assertEqual(size, 16)
                self.assertGreaterEqual(contrast_ratio(obj.get("fill"), background), 4.5)
                self.assertGreaterEqual(min(x-half-left, left+w-x-half, y-size-top, top+h-y-.3*size), 1.99)
                labels[(left, top)].append(obj.text)
        self.assertEqual(["".join(lines) for lines in labels.values()], ["C", "D", data["regions"][0]["label"], "B"])
        self.assertEqual([len(lines) for lines in labels.values()], [1, 1, 2, 1])
        self.assertEqual(data, original)
        data["regions"][0]["label"] = "超长地理区域名称2026Q4"
        with self.assertRaisesRegex(base.TemplateInputError, "region 'A': label cannot fit"):
            self.render("equalised-cartogram", data=data, width=548, height=313)

    def test_tile_centroids_keep_real_differences_and_tied_source_order(self):
        data = charts._example("equalised-cartogram")["data"]
        for i, region in enumerate(data["regions"]):
            region["boundary"] = [[x, y + (1e-12 if i == 3 else 0)] for x, y in region["boundary"]]
        self.assertEqual([r[0] for r in self.tiles(data)], list("DCAB"))
        data["regions"].reverse()
        for region in data["regions"]:
            region["boundary"] = data["regions"][0]["boundary"]
        initial = self.tiles(data)
        self.assertEqual([r[0] for r in initial], list("DCBA"))
        self.assertEqual(initial, self.tiles(data, (430.02, 148.77)))

    def test_tile_coordinates_preserve_small_polygons_and_large_offsets(self):
        for mode, x0, y0, step in (("planar", 10**20, -(10**20), 1),
                                   ("lonlat", 120, -30, 1e-6)):
            data = charts._example("equalised-cartogram")["data"]
            data["coordinates"] = mode
            for region in data["regions"]:
                bounds = [[x0 + x * step, y0 + y * step] for x, y in region["boundary"]]
                region["boundary"] = list(reversed(bounds + bounds[:1]))
            self.assertEqual([r[0] for r in self.tiles(data)], list("CDAB"))
            self.assertEqual(self.tiles(data), self.tiles(data, (50, 120)))

    def test_tile_map_rejects_degenerate_geometry_and_invalid_projection(self):
        for message, bounds in (
                ("positive area", [[120, 30], [120.0000001, 30], [120, 30.0000001]]),
                ("positive area", [[1, 1], [2, 2], [3, 3]]),
                ("antimeridian", [[179, 10], [-179, 10], [-179, 11]]),
                ("lonlat", [[120, 85], [121, 85], [121, 86]])):
            data = charts._example("equalised-cartogram")["data"]
            data["coordinates"] = "lonlat"
            data["regions"][0]["boundary"] = bounds
            with self.subTest(message=message), self.assertRaisesRegex(base.TemplateInputError, message):
                self.tiles(data)
        with self.assertRaisesRegex(base.TemplateInputError, "larger plot"):
            self.render("equalised-cartogram", width=280, height=128,
                        options={"title": "测试", "legend_position": "top"})

    def test_priestley_uses_real_pitch_without_moving_times_or_labels(self):
        key = "priestley-timeline"
        for height, expected in ((136, 12), (244, 30), (450, 40)):
            with self.subTest(height=height):
                original = self.render(key, height=height)
                active = self.render(key, height=height, metadata={"joint_height_px": 166})
                lines = active.findall("./{*}line")
                self.assertEqual(len(lines), 3)
                for line in lines:
                    self.assertEqual(float(line.get("stroke-width")), expected)
                    line.set("stroke-width", "18")
                self.assertEqual(ET.tostring(original), ET.tostring(active))
        with self.assertRaisesRegex(base.TemplateInputError, "insufficient room"):
            self.render(key, height=135, metadata={"joint_height_px": 166})

    def test_other_timelines_and_unmarked_charts_retain_native_styles(self):
        for key in ("vertical-timeline", "circle-timeline", "priestley-timeline"):
            reference = ET.tostring(self.render(key))
            for value in (False, True, -1, 0, 2.5, "180", None, 180):
                if key == "priestley-timeline" and value == 180:
                    continue
                self.assertEqual(reference, ET.tostring(self.render(key, metadata={"joint_height_px": value})))

    def test_computed_stack_uses_final_row_pitch_in_priestley_chart(self):
        from test_auto_layout_stack_reflow import _pair
        from presentation_auto_layout import solve_auto_layout
        from presentation_preflight import preflight_document

        doc = _pair("tree_diagram", "priestley-timeline", reverse=True, floor=.5)
        author, report = solve_auto_layout(doc)
        self.assertEqual(report["pages"][0]["choice"]["joint_reflow"], "measured")

        def measure(svg, scene, **_):
            chart, = [e for e in scene["elements"] if e["type"] == "chart"]
            root, = ET.fromstring(svg).findall(f".//*[@id='{chart['id']}']")
            lines = root.findall("./{*}line")
            pitch = float(lines[1].attrib["y1"]) - float(lines[0].attrib["y1"])
            for line in lines:
                self.assertAlmostEqual(float(line.attrib["stroke-width"]), pitch / 2)
            return pitch

        result = preflight_document(author, page_observer=measure)
        self.assertTrue(result["valid"])
        self.assertGreater(result["pages"][0]["measurement"], 36)
