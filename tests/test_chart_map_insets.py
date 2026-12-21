"""Plain FT map slots reclaim only the gutters normally used by Cartesian axes."""
from copy import deepcopy
import math
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base
from test_chart_spatial_fit import corners, disk_gap, inside, numbers, text_bounds

charts = base.charts
SYMBOL, SCALED = "map-proportional-symbol", "scaled-cartogram"
FT = {"ui_block_id": "ft_chart", "ui_block_instance_id": "map"}


def _polygon(path):
    xy = [float(v) for v in path.get("d").split() if v not in ("M", "L", "Z")]
    return list(zip(xy[::2], xy[1::2], strict=True))


class MapInsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def draw(self, key, *, frame=(0, 0, 840, 460), data=None, metadata=FT, **extra):
        item = dict(id="map", type="chart", frame=list(frame), asset="chart." + key,
                    data=data or charts._example(key)["data"], metadata=metadata, **extra)
        before = deepcopy(item)
        root = charts.render_chart_asset(self.renderer, item)
        self.assertEqual(item, before)
        return root

    def test_uniform_scale_centers_area_and_label_ownership(self):
        for key in (SYMBOL, SCALED):
            for lonlat in (False, True):
                data = charts._example(key)["data"]
                # Four rectangles share the same source area. Use a nontrivial
                # latitude to detect separate horizontal and vertical scaling.
                data["coordinates"] = "lonlat" if lonlat else "planar"
                lon, lat = (110, 30) if lonlat else (0, 0)
                factor = math.cos(math.radians(lat))
                for row, name in zip(data["regions"], "甲乙丙丁", strict=True):
                    row.update(label=name, boundary=[[lon+a-1, lat+b-1] for a, b in row["boundary"]])
                reference = self.draw(key, data=data, metadata={})
                for frame in [(0, 0, 560, 312), (31.25, 64.5, 560, 312), (122, 77, 360, 515)]:
                    with self.subTest(key=key, lonlat=lonlat, frame=frame):
                        node = self.draw(key, frame=frame, data=data)
                        self.assertEqual(ET.tostring(node), ET.tostring(self.draw(key, frame=frame, data=data)))
                        self.assertEqual([(n.tag, n.get("fill"), n.get("font-size"), n.text) for n in node],
                                         [(n.tag, n.get("fill"), n.get("font-size"), n.text) for n in reference])
                        x, y, w, h = frame
                        size = float(node.find("./{*}text").get("font-size"))
                        scale = min((w-size)/(2*factor), (h-size)/2)
                        disks = [numbers(d, "cx cy r") for d in node.findall("./{*}circle")]
                        self.assertEqual(len(disks), 4 if key == SYMBOL else 0)
                        areas = []
                        for i, (row, label, path) in enumerate(zip(data["regions"], node.findall("./{*}text"),
                                                                   node.findall("./{*}path"), strict=True)):
                            vertices = _polygon(path)
                            xx, yy = zip(*vertices)
                            cx = x + w/2 + (row["boundary"][0][0]+.5-lon)*factor*scale
                            cy = y + h/2 - (row["boundary"][0][1]+.5-lat)*scale
                            self.assertAlmostEqual(sum(xx)/4, cx, delta=.002)
                            self.assertAlmostEqual(sum(yy)/4, cy, delta=.002)
                            self.assertGreaterEqual(min(min(xx)-x, min(yy)-y, x+w-max(xx), y+h-max(yy)),
                                                    size/2 - .002)
                            self.assertAlmostEqual((max(xx)-min(xx))/(max(yy)-min(yy)), factor, delta=.0001)
                            self.assertEqual(label.text, row["label"])
                            box = text_bounds(label)
                            self.assertTrue(all(inside(p, vertices) for p in corners(box)))
                            self.assertTrue(all(disk_gap(box, d) > 3.95 for d in disks))
                            if key == SYMBOL:
                                dx, dy, radius = disks[i]
                                self.assertAlmostEqual(dx, cx)
                                self.assertAlmostEqual(dy, cy)
                                area = math.pi * radius**2
                            else:
                                area = (max(xx)-min(xx))*(max(yy)-min(yy))
                            areas.append(area/row["value"])
                        self.assertLess(max(areas)/min(areas), 1.0001)

    def test_standalone_and_custom_slots_keep_classic_gutters(self):
        for key in (SYMBOL, SCALED):
            standalone = self.draw(key, metadata={})
            self.assertNotEqual(ET.tostring(self.draw(key)), ET.tostring(standalone))
            for fields in ({"options": {"title": "区域情况"}}, {"options": {"note": "不含在建项目"}},
                           {"options": {"x_label": "经度", "y_label": "纬度"}}, {"options": {"scenario": "plan"}},
                           {"options": {"chart_style": "corporate_theme"}}, {"role": "dataCaption"}, {"opacity": .8}):
                with self.subTest(key=key, fields=fields):
                    self.assertEqual(ET.tostring(self.draw(key, **fields)),
                                     ET.tostring(self.draw(key, metadata={}, **fields)))
            for metadata in ({"ui_block_id": "other"}, dict(FT, joint_height_px=420),
                             {"ui_block_id": "ft_chart"}, dict(FT, ui_block_instance_id=" "),
                             dict(FT, ui_block_instance_id=None), dict(FT, ui_block_instance_id=12)):
                self.assertEqual(ET.tostring(self.draw(key, metadata=metadata)), ET.tostring(standalone))

    def test_real_focal_and_context_chart_instances_keep_the_reclaimed_plot(self):
        from presentation_ui_blocks import lower_ui_block

        for key in (SYMBOL, SCALED):
            for role in ("focal", "context"):
                with self.subTest(key=key, role=role):
                    spec = dict(id="region", block="ft_chart", asset="chart." + key,
                                data=charts._example(key)["data"], focus_role=role)
                    compiled = lower_ui_block(spec, slot_width=840, slot_height=460)
                    leaf = compiled["children"][0]["children"][0]
                    self.assertEqual(leaf["metadata"]["ui_block_instance_id"], spec["id"])
                    self.assertNotEqual(leaf["id"], spec["id"])
                    self.assertEqual(ET.tostring(self.draw(key, metadata=leaf["metadata"])),
                                     ET.tostring(self.draw(key)))

    def test_other_map_families_unchanged(self):
        for key in sorted(charts.GEOGRAPHY - {SYMBOL, SCALED}):
            with self.subTest(key=key):
                self.assertEqual(ET.tostring(self.draw(key)), ET.tostring(self.draw(key, metadata={})))

    def test_late_failure_discards_every_mark_and_retries_once(self):
        original = charts._geography
        for key in (SYMBOL, SCALED):
            expected = self.draw(key, metadata={})
            widths = []

            def draw_then_reject(canvas, kind, data):
                widths.append(canvas.width)
                original(canvas, kind, data)
                if len(widths) == 1:
                    raise base.TemplateInputError("map label exceeds available capacity")

            with patch.object(charts, "_geography", draw_then_reject):
                actual = self.draw(key)
            self.assertEqual(len(widths), 2)
            self.assertGreater(widths[0], widths[1])
            self.assertEqual(ET.tostring(actual), ET.tostring(expected))

        data = charts._example(SCALED)["data"]
        data["regions"][1]["value"] = 0
        with self.assertRaisesRegex(base.TemplateInputError, "zero-area"):
            self.draw(SCALED, data=data)

        data = charts._example(SYMBOL)["data"]
        data["regions"][1]["value"] = 0
        node = self.draw(SYMBOL, data=data)
        self.assertEqual(len(node.findall("./{*}circle")), 3)
        self.assertEqual([n.text for n in node.findall("./{*}text")], [r["label"] for r in data["regions"]])


if __name__ == "__main__":
    unittest.main()
