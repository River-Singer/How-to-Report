"""Measured slot capacity, content fidelity and topology for the v0.37 mixed diagrams."""
from __future__ import annotations

import sys
import unittest
from copy import deepcopy
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
for folder in ("how-to-report", "shared"):
    scripts = str(SOURCE / folder / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)

from presentation_palette import contrast_ratio
from presentation_route_ir import orthogonal_segment_intersects_box
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import _track_measure, text_width
from presentation_ui_v037_batch import V037_BATCH_GENERATORS
from report_ppt import TemplateInputError


def _spec(kind, width, height=420, **values):
    example = UI_BLOCKS[kind]["example"]
    if not isinstance(example, dict):
        raise TypeError("expected a diagram example")
    data: dict = deepcopy(example)
    data.update(canvas_width=width, _max_height=height, **values)
    return data


def _points(node):
    return [tuple(map(float, pair.split(","))) for pair in node.get("points").split()]


class FlowCapacityTests(unittest.TestCase):
    def inspect(self, spec):
        state = deepcopy(spec)
        markup, w, h = V037_BATCH_GENERATORS[spec["block"]](spec, {})
        self.assertEqual(state, spec)
        self.assertEqual(w, spec["canvas_width"])
        self.assertLessEqual(h, spec["_max_height"])
        self.assertNotIn("…", markup)
        root = ET.fromstring(markup)
        self.assertFalse(root.findall(".//{*}image"))
        measure = _track_measure()
        frames = []
        for t in root.findall("{*}text"):
            size = float(t.attrib["font-size"])
            self.assertGreaterEqual(size * .75, 9)
            text = t.text or ""
            self.assertTrue(text)
            bold = t.get("font-weight") == "700"
            width = max(measure(text, size, bold), text_width(text, size, bold))
            x = float(t.attrib["x"]) - width * {"middle": .5, "end": 1}.get(t.get("text-anchor"), 0)
            y = float(t.attrib["y"]) - .85 * size
            self.assertGreaterEqual(min(x, y, w - x - width, h - y - 1.2 * size), -.1, text)
            for a, b, c, d, previous in frames:
                self.assertFalse(min(a + c, x + width) - max(a, x) > .1 and
                                 min(b + d, y + 1.2 * size) - max(b, y) > .1, (text, previous))
            frames.append((x, y, width, 1.2 * size, text))
        return root, "".join("".join(item[-1] for item in frames).split())

    def test_narrow_gateway_keeps_ports_labels_and_all_returns(self):
        for width in (474, 556, 748, 1120):
            with self.subTest(width=width):
                spec = _spec("bpmn_gateway_flow", width)
                root, shown = self.inspect(spec)
                for item in spec["nodes"] + spec["edges"]:
                    for key in ("label", "owner"):
                        if key in item:
                            self.assertIn("".join(item[key].split()), shown)
                events = [c for c in root.findall("{*}circle") if float(c.get("r")) == 20]
                tasks = [r for r in root.findall("{*}rect") if float(r.get("rx", 0)) == 8]
                polygons = [_points(n) for n in root.findall("{*}polygon")]
                tips = [p[0] for p in polygons if len(p) == 3]
                diamond, = [p for p in polygons if len(p) == 4]
                boxes: dict[str, tuple[float, float, float, float]] = {}
                for k, c in zip(("s", "e"), events):
                    boxes[k] = (float(c.attrib["cx"]) - 20, float(c.attrib["cy"]) - 20, 40, 40)
                for k, r in zip(("t1", "t2", "t3"), tasks):
                    x, y, w, h = (float(r.attrib[key]) for key in ("x", "y", "width", "height"))
                    boxes[k] = (x, y, w, h)
                boxes["g1"] = (diamond[3][0], diamond[0][1], diamond[1][0] - diamond[3][0],
                               diamond[2][1] - diamond[0][1])
                ports = {k: {(x, y + b / 2), (x + a, y + b / 2), (x + a / 2, y), (x + a / 2, y + b)}
                         for k, (x, y, a, b) in boxes.items()}
                wires = root.findall("{*}polyline")
                self.assertEqual(len(wires), len(spec["edges"]))
                self.assertEqual(len(tips), len(wires))
                for edge, wire, tip in zip(spec["edges"], wires, tips):
                    points = _points(wire) + [tip]
                    self.assertIn(points[0], ports[edge["from"]])
                    self.assertIn(tip, ports[edge["to"]])
                    if edge.get("style") == "return":
                        self.assertTrue(wire.get("stroke-dasharray"))
                    for a, b in pairwise(points):
                        self.assertTrue(a[0] == b[0] or a[1] == b[1])
                        self.assertFalse(any(orthogonal_segment_intersects_box(a, b, r) for r in boxes.values()))

    def test_task_owner_and_and_gateway_in_dark_skin(self):
        spec = _spec("bpmn_gateway_flow", 748, flow_style="dark_header_step")
        spec["nodes"][2]["kind"] = "gateway_and"
        root, _ = self.inspect(spec)
        self.assertIn("+", [t.text for t in root.findall("{*}text")])
        self.assertEqual([t.get("fill") for t in root.findall("{*}text") if t.text == "自助核验用量"], ["#FFFFFF"])

    def test_no_silent_edge_or_lane_loss(self):
        for category, change in (("nodes", {"id": "e"}), ("nodes", {"lane": 2}),
                                 ("nodes", {"kind": "gateway"}), ("edges", {"to": "missing"}),
                                 ("edges", {"to": "s"}), ("edges", {"label": "材料核查" * 30})):
            spec = _spec("bpmn_gateway_flow", 720)
            spec[category][0].update(change)
            with self.subTest(change=change), self.assertRaises(TemplateInputError):
                V037_BATCH_GENERATORS[spec["block"]](spec, {})
        with (
            patch("presentation_route_ir.route_grid_orthogonal", return_value={"status": "SEARCH_INCOMPLETE"}),
            self.assertRaisesRegex(TemplateInputError, "search incomplete"),
        ):
            V037_BATCH_GENERATORS["bpmn_gateway_flow"](_spec("bpmn_gateway_flow", 720), {})

    def test_tree_headers_and_leaf_text_survive_wrapping(self):
        for width in (556, 638, 748, 1120):
            spec = _spec("issue_tree", width)
            with self.subTest(width=width):
                root, shown = self.inspect(spec)
                self.assertIn("核心议题/主要矛盾", shown)
                for item in [spec["root"], *spec["branches"]]:
                    for field in ("title", "subtitle"):
                        self.assertIn("".join(item[field].split()), shown)
                leaves = [leaf for branch in spec["branches"] for leaf in branch["leaves"]]
                for item in leaves:
                    for field in ("text", "metric"):
                        self.assertIn("".join(item[field].split()), shown)
                self.assertEqual(len(root.findall("{*}polygon")), len(leaves) + len(spec["branches"]))

    def test_zero_metric_and_multiple_leaf_qualifiers(self):
        spec = _spec("issue_tree", 960, card_style="dark_header_body")
        spec["branches"][0]["leaves"][0].update(metric=0, owner="核查组", status="待核")
        root, shown = self.inspect(spec)
        self.assertIn("0·待核·核查组", shown)
        self.assertEqual([t.get("fill") for t in root.findall("{*}text") if t.text.startswith("流程侧")], ["#FFFFFF"])

    def test_tinted_tree_uses_actual_card_background(self):
        root, _ = self.inspect(_spec("issue_tree", 748, card_style="soft_tinted_flat"))
        title = next(t for t in root.findall("{*}text") if t.text.startswith("需求侧"))
        x, y = float(title.attrib["x"]), float(title.attrib["y"])
        cards = []
        for r in root.findall("{*}rect"):
            a, b, w, h = (float(r.attrib[k]) for k in ("x", "y", "width", "height"))
            if a <= x <= a + w and b <= y <= b + h and r.get("fill") not in (None, "none"):
                cards.append(r.attrib["fill"])
        self.assertGreater(len(cards), 1)
        self.assertGreaterEqual(contrast_ratio(title.attrib["fill"], cards[-1]), 4.5)

    def test_workday_phrases_survive_column_search(self):
        tasks = ["核验凭证", "材料核对与申请补录", "核对附件", "核验30个工作日"]
        nodes = [{"id": "0", "kind": "start", "label": "资料送审"}]
        nodes += [{"id": str(i), "kind": "task", "label": name, "owner": "复核专员"}
                  for i, name in enumerate(tasks, 1)]
        nodes.append({"id": "5", "kind": "end", "label": "归档"})
        edges = [{"from": line["id"], "to": next_line["id"]} for line, next_line in pairwise(nodes)]
        flow, _ = self.inspect(_spec("bpmn_gateway_flow", 568, 323, nodes=nodes, edges=edges))
        self.assertTrue(any("30个工作日" in t.text for t in flow.findall("{*}text")))
        kpis = [{"label": f"指标{i}", "value": value, "delta": "持平"} for i, value in enumerate(["9项", "0.08%", 0])]
        tracks = [{"domain": f"大区{i}", "metric": "12件", "owner": "审批组", "status": "red", "summary": value}
                  for i, value in enumerate(["差距为12个工作日", "核实经营结果", "核对年初计划及完成情况"])]
        dashboard, _ = self.inspect(_spec("executive_dashboard", 399, 380, kpis=kpis, tracks=tracks, escalation=None))
        self.assertTrue(any("12个工作日" in t.text for t in dashboard.findall("{*}text")))

    def test_narrow_dashboard_protects_amounts_statuses_and_escalation(self):
        for width in (556, 671, 1120):
            spec = _spec("executive_dashboard", width, 430, card_style="dark_header_body")
            spec["kpis"][0]["value"] = 0
            spec["tracks"][0]["metric"] = 0
            with self.subTest(width=width):
                root, shown = self.inspect(spec)
                self.assertEqual(sum(t.text == "0" for t in root.findall("{*}text")), 2)
                self.assertEqual(len(root.findall("{*}circle")), len(spec["tracks"]))
                self.assertIn("正常", shown)
                self.assertIn("关注", shown)
                self.assertIn("阻塞", shown)
                for row in spec["kpis"] + spec["tracks"] + [spec["escalation"]]:
                    for k in ("value", "label", "delta", "summary", "domain", "metric", "owner", "deadline", "title"):
                        if k in row:
                            self.assertIn("".join(str(row[k]).split()), shown)

    def test_missing_or_invalid_status_cannot_look_healthy(self):
        for overrides in ({"status": None}, {"status": "greenish"}, {"status": "red", "status_label": "正常"}):
            spec = _spec("executive_dashboard", 960)
            spec["tracks"][0].update(overrides)
            with self.subTest(overrides=overrides), self.assertRaisesRegex(TemplateInputError, "status"):
                V037_BATCH_GENERATORS[spec["block"]](spec, {})

    def test_capacity_failures_do_not_truncate_or_shrink(self):
        for kind in ("executive_dashboard", "issue_tree", "bpmn_gateway_flow"):
            for width, height in ((320, 185), (1120, 115)):
                with self.subTest(kind=kind, width=width), self.assertRaisesRegex(TemplateInputError, "cannot fit"):
                    V037_BATCH_GENERATORS[kind](_spec(kind, width, height), {})
