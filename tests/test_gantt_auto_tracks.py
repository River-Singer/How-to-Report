"""Regression and feasibility checks for calendar-anchored editable Gantt milestones."""
from copy import deepcopy
from datetime import date, timedelta
from itertools import product
import math
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / path) for path in (
    "how-to-report/scripts", "shared/scripts", "how-to-report/runtime/ppt-engine/scripts",
)]

from presentation_ui_blocks import lower_ui_block  # noqa: E402
from presentation_ui_diagrams import diagram_colors, text_width  # noqa: E402
from presentation_ui_topologies import gantt_roadmap_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402

START = date(2028, 1, 1)
END = date(2028, 4, 30)


def sample(offsets, width=640):
    return {
        "id": "g", "block": "gantt_roadmap", "canvas_width": width,
        "start": START.isoformat(), "end": END.isoformat(),
        "tasks": [
            {"name": "整理", "start": "2028-01-01", "end": "2028-02-01"},
            {"name": "复核", "start": "2028-02-02", "end": "2028-04-30"},
        ],
        "milestones": [
            {"date": (START + timedelta(days=d)).isoformat(), "label": f"交付复核{i}"}
            for i, d in enumerate(offsets)
        ],
    }


def elements(svg, kind):
    return [node for node in ET.fromstring(svg).iter() if f"-{kind}" in node.get("id", "")]


def text_span(node):
    width = text_width(node.text, float(node.get("font-size")), True)
    left = float(node.get("x")) - width * {"start": 0, "middle": 0.5, "end": 1}[node.get("text-anchor")]
    return left, left + width


def center(node):
    vertices = [tuple(map(float, p.split(","))) for p in node.get("points").split()]
    return tuple(round(sum(axis) / len(vertices), 1) for axis in zip(*vertices))


def render(spec):
    return gantt_roadmap_svg(spec, diagram_colors())


def minimum_tracks(spec):
    """Enumerate all assignments for small cases using a right-to-left packing oracle."""
    width = spec["canvas_width"]
    x0 = 230.0 if width >= 960 else max(168.0, width * 0.24)
    marks = []
    for v in spec["milestones"]:
        day = (date.fromisoformat(v["date"]) - START).days
        x = round(round(x0 + (day + 0.5) / 121 * (width - x0), 1) * 10)
        half = math.ceil(text_width(v["label"], 14, True) * 5)
        marks.append((x, half))

    def fits(track):
        edge, next_x = int(width * 10) - 20, math.inf
        for x, half in sorted(track, reverse=True):
            cx = min(edge - half, x + half + 40)
            if cx - half < math.ceil(x0 * 10) + 20 or cx + half < x - 40 or next_x - x < 160:
                return False
            edge, next_x = cx - half - 40, x
        return True

    for n in range(1, len(marks) + 1):
        for rows in product(range(n), repeat=len(marks) - 1):
            groups = [[] for _ in range(n)]
            for k, mark in zip((0,) + rows, marks):
                groups[k].append(mark)
            if all(fits(g) for g in groups):
                return n
    raise AssertionError("unexpectedly infeasible test fixture")


class GanttTrackTests(unittest.TestCase):
    def test_clear_original_edge_alignment_and_inclusive_calendar(self):
        spec = sample([0, 60, 120], 1150)
        spec["tasks"][0]["owner"] = "产品组"
        before = deepcopy(spec)
        svg, width, height = render(spec)
        self.assertEqual(spec, before)
        self.assertEqual((width, height), (1150, 185))
        labels = elements(svg, "mst")
        self.assertEqual([t.get("text-anchor") for t in labels], ["start", "middle", "end"])
        self.assertEqual([float(t.get("x")) for t in labels], [234.0, 635.0, 1036.0])
        for mark, i in zip(elements(svg, "msd"), [0, 60, 120]):
            self.assertAlmostEqual(center(mark)[0], 230 + (i + 0.5) / 121 * 810, delta=0.1)
        bars = elements(svg, "bar")
        self.assertAlmostEqual(float(bars[0].get("width")), 32 / 121 * 810, delta=0.1)
        self.assertAlmostEqual(float(bars[1].get("x")), 230 + 32 / 121 * 810, delta=0.1)

    def test_single_track_projection_keeps_diamonds_at_dates(self):
        spec = sample([23, 28])
        svg, _, _ = render(spec)
        self.assertEqual(float(elements(svg, "msband")[0].get("height")), 46)
        first, second = map(text_span, elements(svg, "mst"))
        self.assertGreaterEqual(second[0] - first[1], 4 - 1e-6)
        for mark, d in zip(elements(svg, "msd"), (23, 28)):
            self.assertAlmostEqual(center(mark)[0], 168 + (d + 0.5) / 121 * 472, delta=0.1)

    def test_coincident_dates_reflow_height_without_shrinking_type_or_losing_labels(self):
        spec = sample([23] * 4, 1150)
        svg, width, height = render(spec)
        base = render(sample([23, 47, 71, 95], 1150))
        self.assertEqual(height, base[2] + 3 * 46)
        self.assertEqual(lower_ui_block(spec)["aspect_ratio"], round(width / height, 4))
        diamonds = [center(p) for p in elements(svg, "msd")]
        self.assertEqual(len({p[0] for p in diamonds}), 1)
        self.assertEqual(len({p[1] for p in diamonds}), 4)
        labels = elements(svg, "mst")
        self.assertCountEqual([p.text for p in labels], [m["label"] for m in spec["milestones"]])
        self.assertTrue(all(float(p.get("font-size")) == 14 for p in labels))

    def test_minimum_tracks_and_order_invariance_against_enumeration(self):
        for offsets in ([0, 0, 5, 13], [31, 31, 33, 37, 41], [11, 14, 17, 20, 23],
                        [40, 40, 40, 40, 55], [98, 103, 111, 120, 120]):
            for width in (640, 880, 1150):
                with self.subTest(days=offsets, width=width):
                    spec = sample(offsets, width)
                    spec["milestones"][1].update(label="评估", tone="risk")
                    svg, _, _ = render(spec)
                    self.assertEqual(float(elements(svg, "msband")[0].get("height")), minimum_tracks(spec) * 46)
                    spec["milestones"].reverse()
                    reverse, _, _ = render(spec)
                    def positions(xml):
                        return {t.text: (center(p), t.get("x"), t.get("y"), t.get("fill"))
                                for p, t in zip(elements(xml, "msd"), elements(xml, "mst"))}
                    self.assertEqual(positions(svg), positions(reverse))

    def test_status_line_avoids_band_and_task_milestones_without_moving_status_date(self):
        for day in (23, 26, 48):
            spec = sample([23, 23, 28, 85])
            spec["status_date"] = (START + timedelta(days=day)).isoformat()
            spec["tasks"].append({"name": "复审", "milestone": True, "date": "2028-01-24", "note": "交付复核"})
            svg, _, _ = render(spec)
            lines = [node for node in elements(svg, "today") if node.get("stroke-dasharray")]
            self.assertTrue(lines)
            for segment in lines:
                x = float(segment.get("x1"))
                self.assertAlmostEqual(x, 168 + day / 121 * 472, delta=0.1)
                self.assertEqual(segment.get("x1"), segment.get("x2"))
                top, bottom = [float(segment.get(k)) for k in ("y1", "y2")]
                for label in elements(svg, "mst") + elements(svg, "msl"):
                    left, right = text_span(label)
                    if left - 1 <= x <= right + 1:
                        y = float(label.get("y"))
                        self.assertTrue(y + 7 < top or y - 7 > bottom)
                for mark in elements(svg, "msd"):
                    mx, my = center(mark)
                    if abs(mx - x) < 9:
                        self.assertTrue(my + 8 < top or my - 8 > bottom)

    def test_infeasible_label_and_invalid_date_are_explicit(self):
        spec = sample([0, 120])
        spec["milestones"][0]["label"] = "未核实" * 30
        with self.assertRaisesRegex(TemplateInputError, r"milestones\[0\].label"):
            render(spec)
        with self.assertRaisesRegex(TemplateInputError, "outside"):
            render(sample([0, 121]))


if __name__ == "__main__":
    unittest.main()
