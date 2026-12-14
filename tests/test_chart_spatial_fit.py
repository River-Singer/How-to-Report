"""Read back the rendered geometry, independent of the layout candidates."""
from __future__ import annotations

from collections import Counter
from itertools import combinations, product
import math
from pathlib import Path
import random
import sys
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
import presentation_chart_assets as charts
from presentation_library import resolve_profile_tokens
from presentation_svg import SceneRenderer
from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import cycle_loop_svg
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template


def elements(root, tag):
    return list(root.iter("{http://www.w3.org/2000/svg}" + tag))


def numbers(node, attrs):
    return tuple(float(node.get(k)) for k in attrs.split())


def text_bounds(node):
    from text_measure import measure_text
    x, y, size = numbers(node, "x y font-size")
    width = measure_text(node.text, family=node.get("font-family"), size=size, weight=node.get("font-weight", "400"))
    x -= {"middle": .5, "end": 1}.get(node.get("text-anchor"), 0) * width
    y -= (.65 if node.get("dominant-baseline") == "middle" else 1) * size
    return x, y, x + width, y + 1.3 * size


def corners(box):
    return product(box[::2], box[1::2])


def disk_gap(box, circle):
    x, y, r = circle
    left, top, right, bottom = box
    return math.hypot(max(left - x, x - right, 0), max(top - y, y - bottom, 0)) - r


def inside(point, polygon):
    x, y = point
    return sum((b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a
               for (a, b), (c, d) in zip(polygon, polygon[1:] + polygon[:1])) % 2 == 1


class SpatialFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, tokens = load_template(DEFAULT_TEMPLATE, resolve_profile_tokens(charts.chart_story("bar"), None))
        cls.renderer = SceneRenderer({}, tokens, None, None, None, {})

    def chart(self, key, data, width, height):
        return charts.render_chart_asset(self.renderer, {"id": "asset", "type": "chart", "asset": "chart." + key,
                                                        "data": data, "frame": [3, 5, width, height]})

    def assert_text_clear(self, root):
        boxes = [(node.text, text_bounds(node)) for node in elements(root, "text")]
        for (s, a), (t, b) in combinations(boxes, 2):
            overlap = min(min(a[i + 2], b[i + 2]) - max(a[i], b[i]) for i in (0, 1))
            self.assertLessEqual(overlap, .01, f"{s!r} intersects {t!r}")

    def assert_venn(self, root, data):
        sets = [set(row["members"]) for row in data["sets"]]
        memberships = Counter(tuple(v in s for s in sets) for v in set.union(*sets))
        disks = [numbers(node, "cx cy r") for node in elements(root, "circle")]
        self.assertEqual(len(disks), len(sets))
        texts = elements(root, "text")
        self.assertEqual([t.text for t in texts[:len(sets)]], [s["label"] for s in data["sets"]])
        seen = set()
        for t in texts[len(sets):len(sets) + 2 ** len(sets) - 1]:
            box = text_bounds(t)
            key = tuple(disk_gap(box, disk) < 0 for disk in disks)
            for present, (x, y, r) in zip(key, disks):
                if present:
                    self.assertLess(max(math.dist(p, (x, y)) for p in corners(box)), r - 1)
                else:
                    self.assertGreater(disk_gap(box, (x, y, r)), 1)
            self.assertTrue(any(key))
            self.assertNotIn(key, seen)
            self.assertEqual(int(t.text), memberships[key])
            seen.add(key)
        self.assertEqual(len(seen), 2 ** len(sets) - 1)
        self.assert_text_clear(root)

    def assert_cycle(self, root, stages):
        disks = [numbers(node, "cx cy r") for node in elements(root, "circle")]
        self.assertEqual(len(disks), len(stages) + 1)
        for (x, y, r), (u, v, s) in combinations(disks, 2):
            self.assertGreater(math.hypot(x - u, y - v), r + s + 2)
        for node in elements(root, "rect"):
            x, y, w, h = numbers(node, "x y width height")
            for disk in disks:
                self.assertGreater(disk_gap((x, y, x + w, y + h), disk), 2)
        for node in elements(root, "path"):
            if "-arc" in node.get("id"):
                points = [tuple(map(float, xy.split())) for xy in node.get("d")[1:].split(" L")]
                center = disks[0][:2]
                self.assertLess(sum(map(math.dist, points, points[1:])),
                                math.tau * math.dist(center, points[0]) / len(stages))
        labels = elements(root, "text")
        for i, (x, y, r) in enumerate(disks[1:]):
            owned = [t.text for t in labels if all(math.dist(p, (x, y)) < r for p in corners(text_bounds(t)))]
            self.assertEqual(owned[0], stages[i].get("badge", f"0{i + 1}"))
            self.assertIn(stages[i]["title"].replace("\n", ""), "".join(owned[1:]))
        details = "".join(t.text for t in labels if "-sdt" in t.get("id"))
        for row in stages:
            if row.get("detail"):
                self.assertIn(row["detail"], details)
                details = details.replace(row["detail"], "", 1)
        self.assertFalse(details)
        self.assert_text_clear(root)

    def test_sunburst_checks_sectors_and_keeps_overflow_paths(self):
        data = charts.describe_chart_asset("sunburst")["example"]["data"]
        root = self.chart("sunburst", data, 1152, 222.48)
        labels = elements(root, "text")
        self.assertEqual([t.text for t in labels], ["North", "A", "B", "South", "C", "D"])
        self.assert_text_clear(root)
        for t, sector in zip(labels, elements(root, "path")):
            polygon = [tuple(map(float, p.split())) for p in sector.get("d")[2:-2].split(" L ")]
            self.assertTrue(all(inside(p, polygon) for p in corners(text_bounds(t))))
        data["values"] = [1, 999, 2, 7]
        root = self.chart("sunburst", data, 860, 240)
        self.assertCountEqual([t.text for t in elements(root, "text")], [" › ".join(p) for p in data["paths"]])
        self.assert_text_clear(root)

    def test_venn_geometric_membership_matches_exact_count(self):
        rng = random.Random(5139)
        data = charts.describe_chart_asset("venn")["example"]["data"]
        for size in [(663.2, 378.97), (1152, 222.48)]:
            self.assert_venn(self.chart("venn", data, *size), data)
        for n in (2, 3):
            for _ in range(10):
                data = {"sets": [{"label": f"样本{i}", "members": [str(j) for j in range(200) if rng.getrandbits(1)]}
                                 for i in range(n)]}
                self.assert_venn(self.chart("venn", data, rng.randrange(400, 970), rng.randrange(315, 480)), data)
        with self.assertRaisesRegex(TemplateInputError, "venn"):
            self.chart("venn", data, 450, 140)

    def test_cycle_width_reflows_and_angular_gaps_remain_positive(self):
        rng = random.Random(9573)
        for n in range(3, 9):
            stages = [{"title": f"环节{i}", "detail": rng.choice(["复测", "调整顺序", "抽样复核"])} for i in range(n)]
            for w in (356 if n < 8 else 410, rng.randrange(520, 820), rng.randrange(870, 1180)):
                spec = {"canvas_width": w, "center": {"title": "抽样检查"}, "stages": stages}
                self.assert_cycle(ET.fromstring(cycle_loop_svg(spec, diagram_colors())[0]), stages)
        spec["canvas_width"] = 320
        spec["stages"][0]["detail"] = "冗长说明" * 20
        with self.assertRaises(TemplateInputError):
            cycle_loop_svg(spec, diagram_colors())


if __name__ == "__main__":
    unittest.main()
