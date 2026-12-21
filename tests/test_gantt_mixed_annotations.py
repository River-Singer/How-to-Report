"""A calendar bar and its progress report describe independent quantities."""
from copy import deepcopy
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import _shape_measure, gantt_roadmap_svg
from report_ppt import TemplateInputError


def day(number):
    return f"2027-04-{number:02d}"


def task(tid, first, last, **fields):
    return dict(id=tid, name=tid, start=day(first), end=day(last), owner="运营组", **fields)


def spec(*tasks, **updates):
    return dict(start=day(1), end=day(30), tasks=list(tasks), **updates)


def elements(root, tag):
    return [n for n in root if re.search(rf"-{tag}\d+$", n.get("id", ""))]


def rect_x(node):
    x = float(node.attrib["x"])
    return x, x + float(node.attrib["width"])


def span(node):
    width = _shape_measure()(node.text, 14, node.get("font-weight") == "700")
    x = float(node.attrib["x"])
    return (x - width, x) if node.get("text-anchor") == "end" else (x, x + width)


class GanttMixedAnnotations(unittest.TestCase):
    def render(self, data, **colors):
        before = deepcopy(data)
        svg, _, h = gantt_roadmap_svg(data, diagram_colors(**colors))
        self.assertEqual(before, data)
        if data.get("_joint_height"):
            self.assertLessEqual(h, data["_joint_height"])
        root = ET.fromstring(svg)
        for tag in ("ptx", "slipt"):
            for n in elements(root, tag):
                self.assertEqual(n.get("font-size"), "14")
                self.assertNotIn("…", n.text)
        return root

    def test_delay_progress_and_early_finish_survive_in_source_order(self):
        data = spec(task("建账", 1, 4, progress=100),
                    task("去重", 3, 16, baseline_end=day(8), progress=42),
                    task("验收", 17, 23, baseline_end=day(25), progress=30),
                    task("复核", 27, 30, baseline_end=day(29), progress=67.5),
                    status_date=day(7), dependencies=[{"from": "去重", "to": "验收"}])
        for w in (640, 1180):
            for height in (None, 195):
                with self.subTest(width=w, height=height):
                    root = self.render(dict(data, canvas_width=w, _joint_height=height))
                    self.assertEqual([n.text for n in elements(root, "ptx")], ["100%", "42%", "30%", "67.5%"])
                    self.assertEqual([n.text for n in elements(root, "slipt")], ["+8天", "+1天"])
                    self.assertEqual(2, len(elements(root, "btrk")))
                    self.assertEqual(1, len(elements(root, "dep")))
                    for index, annotation in enumerate(elements(root, "ptx")):
                        self.assertEqual(annotation.get("y"), elements(root, "tn")[index].get("y"))
                    # The delayed bar is divided at midnight after day 8,
                    # regardless of the progress value on this row.
                    plot_l = rect_x(elements(root, "hname")[0])[1]
                    plot_r = rect_x(elements(root, "hown")[0])[0]
                    unit = (plot_r - plot_l) / 30
                    planned, late = elements(root, "bar")[0], elements(root, "slip")[0]
                    self.assertAlmostEqual(rect_x(planned)[0], plot_l + 2 * unit, delta=.15)
                    self.assertAlmostEqual(rect_x(planned)[1], plot_l + 8 * unit, delta=.15)
                    self.assertAlmostEqual(rect_x(late)[0], plot_l + 8 * unit, delta=.15)
                    self.assertAlmostEqual(rect_x(late)[1], plot_l + 16 * unit, delta=.15)
                    self.assertAlmostEqual(rect_x(elements(root, "slip")[1])[1], plot_r, delta=.15)
                    self.assertGreater(span(elements(root, "slipt")[0])[0], rect_x(late)[1] + 13)
                    self.assertLess(span(elements(root, "slipt")[1])[1], rect_x(elements(root, "bar")[1])[0])
                    for node in elements(root, "ptx") + elements(root, "slipt"):
                        left, right = span(node)
                        self.assertGreater(left, plot_l)
                        self.assertLessEqual(right, plot_r + .1)
                        for line in elements(root, "today"):
                            if left <= float(line.attrib["x1"]) <= right:
                                y = float(node.attrib["y"])
                                self.assertTrue(y + 9.8 < float(line.attrib["y1"]) or
                                                y - 9.8 > float(line.attrib["y2"]))

    def test_short_final_task_reserves_its_incoming_arrow_and_both_labels(self):
        data = spec(task("采集", 2, 12), task("签收", 29, 30, baseline_end=day(29), progress=67.5),
                    canvas_width=640, dependencies=[{"from": "采集", "to": "签收"}])
        root = self.render(data)
        left = rect_x(elements(root, "bar")[-1])[0]
        delay = elements(root, "slipt")[0]
        progress = elements(root, "ptx")[0]
        self.assertEqual((delay.get("text-anchor"), progress.get("text-anchor")), ("end", "end"))
        self.assertGreaterEqual(span(delay)[0] - span(progress)[1], 11.8)
        self.assertGreaterEqual(left - span(delay)[1], 15.8)
        edge = elements(root, "dep")[0].attrib["d"]
        self.assertAlmostEqual(float(edge.rsplit("H", 1)[1]), left - 6, delta=.1)
        self.assertEqual(delay.get("fill"), diagram_colors()["risk"])
        self.assertNotEqual(progress.get("fill"), delay.get("fill"))

    def test_full_period_uses_solid_backgrounds_with_contrasting_ink(self):
        data = spec(task("盘点", 1, 30, progress=55.5, baseline_end=day(17)),
                    task("复查", 1, 30, progress=0, baseline_end=day(30)),
                    canvas_width=640, status_date=day(16))
        for colors, expected in (({}, "#FFFFFF"), (dict(dark="#EFEFEF", risk="#FFEEDD"), "#000000")):
            with self.subTest(colors=colors):
                root = self.render(data, **colors)
                for box, label in (("bar", "ptx"), ("slip", "slipt")):
                    rect, node = elements(root, box)[0], elements(root, label)[0]
                    self.assertEqual(node.get("fill"), expected)
                    self.assertGreater(span(node)[0], rect_x(rect)[0] + 5.8)
                    self.assertLess(span(node)[1], rect_x(rect)[1] - 5.8)
                self.assertEqual("0%", elements(root, "ptx")[1].text)
                self.assertEqual(0, len(elements(root, "bprg")))
                self.assertEqual(1, len(elements(root, "slipt")))
                self.assertGreaterEqual(len(elements(root, "today")), 2)

    def test_preserve_zero_hundred_and_fraction_without_moving_slip(self):
        for value, text in ((0, "0%"), (100, "100%"), (99.99999, "99.99999%"),
                            ("99.999999999999999999", "99.999999999999999999%")):
            with self.subTest(progress=value):
                data = spec(task("登记", 2, 10, progress=value, baseline_end=day(1)),
                            task("交付", 13, 17, progress=value, baseline_end=day(19)))
                root = self.render(data)
                self.assertEqual([n.text for n in elements(root, "ptx")], [text, text])
                self.assertEqual([n.text for n in elements(root, "slipt")], ["+9天"])
                self.assertEqual(0, len(elements(root, "bar")))
                self.assertEqual(1, len(elements(root, "slip")))

    def test_bad_progress_and_no_horizontal_capacity_are_field_errors(self):
        for value in (False, -1, 101, "100.00000000000000001", "NaN", float("inf"), "bad", "12." + "3" * 160):
            with self.subTest(progress=value):
                data = spec(task("登记", 2, 10, progress=value, baseline_end=day(5)),
                            task("交付", 11, 25), canvas_width=640)
                with self.assertRaisesRegex(TemplateInputError, r"tasks\[0\].*progress"):
                    self.render(data)

    def test_milestone_keeps_date_and_note_but_cannot_silently_ignore_a_bar_field(self):
        marker = dict(name="签收", milestone=True, date=day(28), note="确认")
        data = spec(task("登记", 2, 15), marker)
        root = self.render(data)
        self.assertEqual(elements(root, "msl")[0].text, "4/28 确认")
        for key, value in (("progress", 0), ("baseline_end", day(26))):
            with self.assertRaisesRegex(TemplateInputError, rf"tasks\[1\].{key}"):
                self.render(spec(task("登记", 2, 15), dict(marker, **{key: value})))

    def test_last_day_diamonds_and_status_mark_stay_inside_without_shifting_dates(self):
        data = spec(dict(id="a", name="核查", start=day(1), end=day(8)),
                    dict(id="b", name="签收", milestone=True, date=day(30), note=0),
                    canvas_width=640, status_date=day(30),
                    milestones=[dict(date=day(30), label="收口")],
                    dependencies=[{"from": "a", "to": "b"}])
        data["start"] = "2027-01-01"
        root = self.render(data)
        self.assertEqual(elements(root, "msl")[0].text, "4/30 0")
        day_width = (640 - rect_x(elements(root, "hname")[0])[1]) / 120
        for tag in ("ms", "msd", "today_mark"):
            points = elements(root, tag)[0].attrib["points"].split()
            xs = [float(p.split(",")[0]) for p in points]
            self.assertLessEqual(max(xs), 640)
            center = 640 - day_width * (1 if tag == "today_mark" else .5)
            self.assertAlmostEqual((max(xs) + min(xs)) / 2, center, delta=.1)
            if tag == "ms":
                path = elements(root, "dep")[0].attrib["d"]
                self.assertAlmostEqual(float(path.rsplit("H", 1)[1]), min(xs) - 6, delta=.11)

    def test_today_marker_also_avoids_the_first_compressed_percentage(self):
        data = spec(task("采集", 1, 5, progress=89), task("签收", 10, 15),
                    canvas_width=640, status_date=day(7), _joint_height=133)
        root = self.render(data)
        text = elements(root, "ptx")[0]
        left, right = span(text)
        marker = elements(root, "today_mark")[0]
        points = [tuple(map(float, p.split(","))) for p in marker.attrib["points"].split()]
        self.assertLess(left, points[-1][0])
        self.assertLess(points[-1][0], right)
        self.assertLessEqual(points[-1][1], float(text.attrib["y"]) - 9.8 - 2)
        self.assertEqual(points[-1][0], float(elements(root, "today_tick")[0].attrib["x1"]))
        self.assertEqual(points[-1][1], float(elements(root, "hname")[0].attrib["y"]))
