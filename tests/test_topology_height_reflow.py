"""Semantic and geometric checks for measured stack retries in native diagrams."""
from copy import deepcopy
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import (
    _shape_measure, decision_tree_svg, gantt_roadmap_svg, house_pillars_svg, tree_diagram_svg, workstream_roadmap_svg,
)
from report_ppt import TemplateInputError


def example(generator, **updates):
    original = UI_BLOCKS[generator.__name__.removesuffix("_svg")]["example"]
    assert isinstance(original, dict)
    return {**deepcopy(original), **updates}


def elements(root, tag):
    return [n for n in root if re.search(rf"-{tag}\d+$", n.get("id", ""))]


def text(root):
    return [(n.text, n.attrib["font-size"], n.attrib.get("font-weight"), n.attrib["fill"]) for n in root
            if n.tag.endswith("}text")]


def box(node):
    x, y, w, h = (float(node.attrib[k]) for k in ("x", "y", "width", "height"))
    return x, y, x + w, y + h


def segments(path):
    start, y, *legs = map(float, re.findall(r"[\d.]+", path.attrib["d"]))
    for i, value in enumerate(legs):
        x1, y1 = (value, y) if i % 2 == 0 else (start, value)
        yield min(start, x1), min(y, y1), max(start, x1), max(y, y1)
        start, y = x1, y1


class TopologyHeightReflow(unittest.TestCase):
    def render(self, generator, spec, target=None):
        before = deepcopy(spec)
        args = dict(spec, _joint_height=target) if target is not None else spec
        svg, w, h = generator(args, diagram_colors())
        self.assertEqual(before, spec)
        self.assertNotIn("…", svg)
        root = ET.fromstring(svg)
        self.assertEqual(root.attrib["viewBox"], f"0 0 {w} {h}")
        if target is not None:
            self.assertLessEqual(h, target)
        return root, h

    def test_only_explicit_budget_repacks_without_losing_marks_or_type(self):
        for generator, natural, target in (
            (workstream_roadmap_svg, 286, 245), (tree_diagram_svg, 324, 245),
            (decision_tree_svg, 328, 272), (gantt_roadmap_svg, 347, 272),
            (house_pillars_svg, 430, 257),
        ):
            with self.subTest(block=generator.__name__):
                spec = example(generator)
                old, height = self.render(generator, spec)
                self.assertEqual(height, natural)
                self.assertEqual(generator(spec, diagram_colors()),
                                 generator(dict(spec, _max_height=target), diagram_colors()))
                for request in (target, (natural + target) // 2):
                    new, new_h = self.render(generator, spec, request)
                    self.assertEqual(request, new_h)
                    self.assertEqual(text(old), text(new))
                    self.assertEqual([(n.tag, n.get("id")) for n in old], [(n.tag, n.get("id")) for n in new])
                for invalid in (0, True, 245.5, float("nan"), "250", 32):
                    with self.assertRaisesRegex(TemplateInputError, "joint height"):
                        self.render(generator, spec, invalid)

    def test_tree_wrap_subtitle_and_buses_reach_the_resized_cards(self):
        spec = example(tree_diagram_svg)
        spec["root"]["label"] = "停机损失\n分产线测算"
        for direction in ("top_down", "left_right"):
            with self.subTest(direction=direction):
                root, _ = self.render(tree_diagram_svg, dict(spec, direction=direction), 245)
                self.assertIn(spec["root"]["subtitle"], [n.text for n in elements(root, "ns")])
                cards = [box(n) for n in elements(root, "nd")]
                self.assertEqual(10, len(cards))
                self.assertEqual(9, len(elements(root, "ec")))
                for line in elements(root, "ec"):
                    x2, y2 = (float(line.attrib[k]) for k in ("x2", "y2"))
                    self.assertTrue(any(
                        (abs(y2 - y) < .15 and x < x2 < right) if direction == "top_down"
                        else (abs(x2 - x) < .15 and y < y2 < bottom)
                        for x, y, right, bottom in cards))
                for label in elements(root, "nt") + elements(root, "ns"):
                    x, y = (float(label.attrib[k]) for k in ("x", "y"))
                    half = .7 * float(label.attrib["font-size"])
                    self.assertTrue(any(l < x < r and t <= y - half and y + half <= b for l, t, r, b in cards))
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(tree_diagram_svg, spec, 190)

    def test_house_roof_bounds_follow_the_actual_polygon_and_caption(self):
        measure = _shape_measure()
        for width, target, caption in ((1180, None, None), (638, None, None), (1180, 257, None),
                                       (638, None, "复核边界与统计口径按项目组台账为准"),
                                       (638, None, ""), (1180, 249, "")):
            with self.subTest(width=width, target=target, caption=caption):
                spec = example(house_pillars_svg, canvas_width=width)
                if caption is not None:
                    spec["roof"]["subtitle"] = caption
                root, _ = self.render(house_pillars_svg, spec, target)
                polygon = elements(root, "roof")[0]
                points = [list(map(float, p.split(","))) for p in polygon.attrib["points"].split()]
                if width == 1180 and target is None:
                    self.assertEqual(points, [[491, 0], [982, 96], [0, 96]])
                width, pitch = points[1]
                height = points[2][1]
                labels = elements(root, "rt") + elements(root, "rs")
                self.assertEqual(1 + bool(spec["roof"]["subtitle"]), len(labels))
                last = 0
                for label in labels:
                    size, y = (float(label.attrib[k]) for k in ("font-size", "y"))
                    top, bottom = y - .7 * size, y + .7 * size
                    span = measure(label.text, size, label.get("font-weight") == "700")
                    self.assertGreater(top - pitch * span / width, 3)
                    self.assertGreater(top - last, 1.8)
                    self.assertGreater(height - bottom, 3)
                    last = bottom
        spec["roof"]["subtitle"] = "过长的说明" * 32
        with self.assertRaisesRegex(TemplateInputError, "roof.subtitle"):
            self.render(house_pillars_svg, spec)

    def test_house_inline_foundation_side_rail_and_content_minima(self):
        spec = example(house_pillars_svg)
        root, _ = self.render(house_pillars_svg, spec, 257)
        title = elements(root, "ft")[0]
        cells = elements(root, "fi")
        self.assertEqual(4, len(cells))
        title_right = float(title.attrib["x"]) + _shape_measure()(title.text, 17, True) / 2
        self.assertLess(title_right, box(cells[0])[0])
        self.assertTrue(all(t.attrib["y"] == title.attrib["y"] for t in elements(root, "fit")))
        self.assertEqual(3, len([n for n in root if n.tag.endswith("}icon")]))
        self.assertEqual(len(spec["side_rail"]["items"]), len(elements(root, "ri")))
        self.assertAlmostEqual(box(elements(root, "fnd")[0])[3], box(elements(root, "rail")[0])[3], delta=.15)
        spec["pillars"][0]["items"].append("独立复核")
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(house_pillars_svg, spec, 257)
        spec["side_rail"]["items"] = ["核查"] * 9
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(house_pillars_svg, spec, 300)
        spec = example(house_pillars_svg, canvas_width=638)
        narrow, _ = self.render(house_pillars_svg, spec, 365)
        self.assertLess(float(elements(narrow, "ft")[0].attrib["y"]), box(elements(narrow, "fi")[0])[1])

    def test_decision_uneven_outcomes_raise_only_their_own_row_floor(self):
        spec = example(decision_tree_svg)
        spec["root"]["yes"]["yes"]["outcome"] = "资金分批发放\n先验证再执行"
        spec["root"]["yes_label"] = "通过"
        root, _ = self.render(decision_tree_svg, spec, 278)
        cards = [box(n) for n in elements(root, "lf")]
        self.assertGreater(cards[0][3] - cards[0][1], cards[-1][3] - cards[-1][1])
        self.assertEqual(4, len(elements(root, "ld")))
        self.assertIn("通过", [n.text for n in elements(root, "pillt")])
        for tag in ("by", "bn"):
            self.assertEqual(3, len(elements(root, tag)))
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(decision_tree_svg, spec, 265)
        spec["root"]["no_label"] = "驳回后重新提交"
        with self.assertRaisesRegex(TemplateInputError, "no_label"):
            self.render(decision_tree_svg, spec, 278)

    def test_roadmap_parallel_deliverables_wrapped_name_owner_and_gate_clearance(self):
        spec = example(workstream_roadmap_svg)
        stream = spec["workstreams"][0]
        stream["items"].append({"label": "并行接口验收", "start_col": .25, "span": 1.5})
        stream["name"] = "主数据治理\n对接外部接口"
        root, _ = self.render(workstream_roadmap_svg, spec, 288)
        self.assertEqual(4, len(elements(root, "sn")))
        self.assertEqual(3, len(elements(root, "so")))
        self.assertEqual(3, len(elements(root, "gd")))
        self.assertIn("并行接口验收", [n.text for n in elements(root, "bt")])
        lanes = [box(n) for n in elements(root, "pbg")]
        for bar in elements(root, "bar"):
            x0, y0, x1, y1 = box(bar)
            self.assertTrue(any(l <= x0 < x1 <= r and t + 6 <= y0 < y1 <= b - 6 for l, t, r, b in lanes))
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(workstream_roadmap_svg, spec, 245)
        spec["gates"][1]["col"] = spec["gates"][0]["col"]
        with self.assertRaisesRegex(TemplateInputError, r"gates\[1\]"):
            self.render(workstream_roadmap_svg, spec, 288)
        stream["owner"] = "外部系统信息安全人工确认责任委员会"
        with self.assertRaisesRegex(TemplateInputError, "owner"):
            self.render(workstream_roadmap_svg, spec, 288)

    def test_gantt_exact_dates_multiple_tracks_and_dependency_gutters(self):
        spec = example(gantt_roadmap_svg)
        spec["milestones"].append(dict(spec["milestones"][0], label="验收批复"))
        spec["dependencies"].append({"from": "t3", "to": "t2"})
        old, _ = self.render(gantt_roadmap_svg, spec)
        root, _ = self.render(gantt_roadmap_svg, spec, 320)
        self.assertEqual(text(old), text(root))
        self.assertEqual(3, len(elements(root, "dep")))
        self.assertIn("+16天", [n.text for n in elements(root, "slipt")])
        self.assertEqual(2, len(elements(root, "grpt")))
        self.assertEqual(4, len(elements(root, "to")))
        for tag, attr in (("today", "x1"), ("msd", "points"), ("ms", "points"),
                          ("bar", "x"), ("slip", "width"), ("mst", "x")):
            def dates(svg):
                values = [m.attrib[attr] for m in elements(svg, tag)]
                if attr == "points":
                    values = [points.split(",")[0] for points in values]
                return values
            self.assertTrue(dates(old))
            self.assertEqual(dates(old), dates(root))
        self.assertEqual(2, len(set(n.attrib["y"] for n in elements(root, "mst"))))
        for edge in elements(root, "dep"):
            for x0, y0, x1, y1 in segments(edge):
                for obstacle in elements(root, "bar") + elements(root, "slip") + elements(root, "btrk"):
                    l, t, r, b = box(obstacle)
                    self.assertTrue(x1 <= l + .15 or x0 >= r - .15 or y1 <= t or y0 >= b)
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(gantt_roadmap_svg, spec, 272)

    def test_inline_milestones_require_clear_space_without_moving_any_dates(self):
        spec = example(gantt_roadmap_svg)
        normal, _ = self.render(gantt_roadmap_svg, spec, 272)
        inline, _ = self.render(gantt_roadmap_svg, spec, 256)
        self.assertEqual(text(normal), text(inline))
        measure = _shape_measure()
        intervals = []
        for old, mark, label in zip(elements(normal, "msd"), elements(inline, "msd"), elements(inline, "mst")):
            self.assertEqual(old.attrib["points"].split(",")[0], mark.attrib["points"].split(",")[0])
            points = [tuple(map(float, pt.split(","))) for pt in mark.attrib["points"].split()]
            self.assertEqual(points[1][1], float(label.attrib["y"]))
            intervals.append((points[-1][0], points[1][0]))
            width = measure(label.text, 14, True)
            x = float(label.attrib["x"])
            left = x if label.get("text-anchor") == "start" else x - width
            intervals.append((left, left + width))
        intervals.sort()
        self.assertTrue(all(b + 3.9 < c for (_, b), (c, _) in zip(intervals, intervals[1:])))
        # The first mark cannot place its label outside the calendar. Keep
        # the standard two-level track or decline the shorter budget.
        spec["milestones"][0]["date"] = spec["start"]
        self.render(gantt_roadmap_svg, spec, 272)
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(gantt_roadmap_svg, spec, 256)
        spec["milestones"][0]["date"] = spec["milestones"][1]["date"]
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            self.render(gantt_roadmap_svg, spec, 256)

    def test_gantt_preserves_calendar_line_around_percentage_or_refuses_missing_content(self):
        spec = example(gantt_roadmap_svg, status_date="2026-02-24")
        root, _ = self.render(gantt_roadmap_svg, spec, 272)
        self.assertGreaterEqual(len(elements(root, "today")), 2)
        percent = elements(root, "ptx")[0]
        for line in elements(root, "today"):
            self.assertFalse(float(line.attrib["y1"]) < float(percent.attrib["y"]) < float(line.attrib["y2"]))
        spec["tasks"][1]["end"] = spec["end"]
        # The slippage label now fits to the left. A finish-to-start
        # dependency still needs an exit beyond this calendar's final day.
        with self.assertRaisesRegex(TemplateInputError, r"dependencies\[0\].*exit"):
            self.render(gantt_roadmap_svg, spec, 272)

    def test_gantt_regular_and_compact_share_date_scale_and_never_omit_progress(self):
        spec = example(gantt_roadmap_svg, dependencies=[])
        first, second, *_ = spec["tasks"]
        first.update(end=spec["end"], progress=99.99999)
        second.update(start="2026-03-20", end="2026-03-21")
        for height in (None, 272):
            with self.subTest(height=height):
                root, _ = self.render(gantt_roadmap_svg, spec, height)
                percentage = elements(root, "ptx")[0]
                self.assertEqual(percentage.text, "99.99999%")
                self.assertEqual(percentage.get("text-anchor"), "end")
                x0, _, x1, _ = box(elements(root, "bprg")[0])
                anchor = float(percentage.attrib["x"])
                self.assertLessEqual(anchor, x1 - 5.8)
                self.assertGreater(anchor - _shape_measure()(percentage.text, 14), x0)
                # One active day and one delayed day share exactly two
                # calendar units. A minimum-width bar would move the end.
                full = box(elements(root, "msband")[0])[2] - 230 - 110
                for key in ("bar", "slip"):
                    self.assertAlmostEqual(float(elements(root, key)[0].attrib["width"]), full / 181, delta=.1)
                last = deepcopy(spec)
                last["tasks"][0]["start"] = spec["end"]
                narrow, _ = self.render(gantt_roadmap_svg, last, height)
                label = elements(narrow, "ptx")[0]
                self.assertEqual(label.text, "99.99999%")
                self.assertEqual(label.get("text-anchor"), "end")
                self.assertLess(float(label.attrib["x"]), box(elements(narrow, "btrk")[0])[0])
                late = deepcopy(spec)
                late["tasks"][1]["end"] = spec["end"]
                delayed, _ = self.render(gantt_roadmap_svg, late, height)
                label = elements(delayed, "slipt")[0]
                self.assertEqual(label.text, "+102天")
                self.assertEqual(label.get("text-anchor"), "end")
                self.assertLess(float(label.attrib["x"]), box(elements(delayed, "bar")[0])[0])

    def test_gantt_dependency_clearance_also_applies_without_height_request(self):
        spec = example(gantt_roadmap_svg, status_date="2026-02-24")
        root, _ = self.render(gantt_roadmap_svg, spec)
        percentage = elements(root, "ptx")[0]
        self.assertTrue(all(not float(line.attrib["y1"]) < float(percentage.attrib["y"]) < float(line.attrib["y2"])
                            for line in elements(root, "today")))
        for edge in elements(root, "dep"):
            for x0, y0, x1, y1 in segments(edge):
                for obstacle in elements(root, "bar") + elements(root, "slip") + elements(root, "btrk"):
                    l, t, r, b = box(obstacle)
                    self.assertTrue(x1 <= l + .15 or x0 >= r - .15 or y1 <= t or y0 >= b)
        combined = deepcopy(spec)
        combined["tasks"][0]["baseline_end"] = "2026-02-04"
        mixed, _ = self.render(gantt_roadmap_svg, combined)
        progress = elements(mixed, "ptx")[0]
        slip = elements(mixed, "slipt")[0]
        self.assertEqual((progress.text, slip.text), ("100%", "+16天"))
        self.assertEqual(progress.get("y"), slip.get("y"))
        self.assertLess(float(progress.attrib["x"]), box(elements(mixed, "slip")[0])[0])
        self.assertGreater(float(slip.attrib["x"]), box(elements(mixed, "slip")[0])[2])
        for edit, reason in [({"id": "t2"}, "unique"), ({"group": "阶段" * 25}, "group"),
                             ({"baseline_end": "2026-02-30"}, "baseline_end")]:
            invalid = deepcopy(spec)
            invalid["tasks"][0].update(edit)
            with self.assertRaisesRegex(TemplateInputError, reason):
                self.render(gantt_roadmap_svg, invalid)

    def test_ordinary_branch_and_roadmap_cannot_overpaint_authored_fields(self):
        spec = example(decision_tree_svg)
        spec["root"]["yes_label"] = "驳回后重新提交"
        with self.assertRaisesRegex(TemplateInputError, "yes_label"):
            self.render(decision_tree_svg, spec)
        spec = example(decision_tree_svg)
        spec["root"]["outcome"] = "跳过所有分支"
        with self.assertRaisesRegex(TemplateInputError, "outcome"):
            self.render(decision_tree_svg, spec)
        for item, update, reason in (("workstreams", {"owner": "复核组" * 12}, "owner"),
                                     ("gates", {"col": 2}, "gates")):
            spec = example(workstream_roadmap_svg)
            spec[item][0].update(update)
            with self.assertRaisesRegex(TemplateInputError, reason):
                self.render(workstream_roadmap_svg, spec)
        spec = example(workstream_roadmap_svg)
        spec["workstreams"][0]["items"][0].update(start_col=3.99, span=.01, label="交付")
        with self.assertRaisesRegex(TemplateInputError, "span"):
            self.render(workstream_roadmap_svg, spec)

    def test_unary_left_right_tree_fits_parent_and_leaf_even_without_a_height_request(self):
        spec = {"direction": "left_right", "root": {"label": "总项", "children": [
            {"label": "工作包", "children": [{"label": "任务一\n核对原件"}]}, {"label": "任务二"}]}}
        for height in (None, 160):
            root, _ = self.render(tree_diagram_svg, spec, height)
            cards = [box(n) for n in elements(root, "nd")]
            self.assertGreaterEqual(min(y for _, y, _, _ in cards), 0)
            for title in elements(root, "nt"):
                x, y = (float(title.attrib[k]) for k in ("x", "y"))
                half = .7 * float(title.attrib["font-size"])
                self.assertTrue(any(l < x < r and t <= y - half and y + half <= b for l, t, r, b in cards))
