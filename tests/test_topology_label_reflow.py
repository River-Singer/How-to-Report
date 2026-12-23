"""Measured native diagram reflow. Preserve the fields, roles and geometry of the original data."""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
HTR = SOURCE / "how-to-report"
sys.path[:0] = [str(HTR / "scripts"), str(SOURCE / "shared/scripts")]

from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import _track_measure, joint_height
from presentation_ui_topologies_ext import (
    mind_map_svg, onion_layers_svg, org_chart_svg, porter_value_chain_svg, sequence_diagram_svg,
)
from report_ppt import TemplateInputError

SVG = "{http://www.w3.org/2000/svg}"


def example(kind, **params):
    original = UI_BLOCKS[kind]["example"]
    assert isinstance(original, dict)
    return {**deepcopy(original), **params}


def parse(generator, spec):
    before = deepcopy(spec)
    svg, w, h = generator(spec)
    assert spec == before
    assert "…" not in svg and "..." not in svg
    root = ET.fromstring(svg)
    assert [float(n) for n in root.attrib["viewBox"].split()] == [0, 0, w, h]
    return root, w, h


def words(root):
    return [node.text or "" for node in root.iter(SVG + "text")]


def plain(text):
    return "".join(text.split())


def bounds(label):
    x, y, size = (float(label.attrib[k]) for k in ("x", "y", "font-size"))
    width = _track_measure()(label.text or "", size, label.get("font-weight") in {"600", "700"})
    x -= width * {"middle": .5, "end": 1}.get(label.get("text-anchor"), 0)
    return x, y - size, x + width, y + size * .35


class TopologyLabelReflow(unittest.TestCase):
    def test_onion_chords_leaders_and_text_survive_reflow(self):
        for w in (1180, 548, 466):
            with self.subTest(width=w):
                spec = example("onion_layers", canvas_width=w)
                root, _, _ = parse(onion_layers_svg, spec)
                circles = list(root.iter(SVG + "circle"))
                rings = circles[::2]
                self.assertEqual(len(rings), len(spec["layers"]))
                centers = [float(node.attrib["cx"]) for node in rings]
                self.assertEqual(len(set(centers)), 1)
                labels = [t for t in root.iter(SVG + "text") if t.get("text-anchor") == "middle"]
                for i, ring in enumerate(rings):
                    radius = float(ring.attrib["r"])
                    cy = float(ring.attrib["cy"])
                    cx = centers[i]
                    dot = circles[2*i + 1]
                    for label in labels[i:i+1] if i + 1 < len(rings) else labels[i:]:
                        left, top, right, bottom = bounds(label)
                        self.assertLess(max(math.hypot(x - cx, y - cy) for x in (left, right)
                                            for y in (top, bottom)), radius)
                        self.assertGreater(float(dot.attrib["cx"]) - float(dot.attrib["r"]), right)
                        if i + 1 < len(rings):
                            inner = rings[i+1]
                            self.assertLess(bottom, float(inner.attrib["cy"]) - float(inner.attrib["r"]))
                for item in spec["layers"]:
                    for key in ("label", "metric", "detail"):
                        self.assertIn(plain(item[key]), plain("".join(words(root))))
                if w == 1180:
                    self.assertAlmostEqual(float(rings[0].attrib["r"]), 162.)
                    self.assertIn(spec["layers"][0]["label"] + "  ·  " + spec["layers"][0]["metric"], words(root))

    def test_onion_layer_counts_and_rejection(self):
        for n in range(2, 6):
            layers = [dict(label=f"层{i}", metric=0 if i == n - 1 else i + 2, detail="分组说明")
                      for i in range(n)]
            nodes, _, _ = parse(onion_layers_svg, dict(layers=layers, canvas_width=640))
            self.assertEqual(len(list(nodes.iter(SVG + "circle"))), 2*n)
            self.assertIn("0", words(nodes))
        with self.assertRaisesRegex(TemplateInputError, "onion_layers"):
            onion_layers_svg(example("onion_layers", canvas_width=260))
        too_long = example("onion_layers")
        too_long["layers"][1]["detail"] = "a" * 180
        with self.assertRaisesRegex(TemplateInputError, "detail"):
            onion_layers_svg(too_long)

    def test_sequence_labels_keep_direction_and_clear_lifelines(self):
        for w in (1180, 548, 466, 433):
            with self.subTest(width=w):
                spec = example("sequence_diagram", canvas_width=w)
                root, _, height = parse(sequence_diagram_svg, spec)
                content = plain("".join(words(root)))
                self.assertEqual(len(list(root.iter(SVG + "icon"))), len(spec["participants"]))
                for participant in spec["participants"]:
                    self.assertIn(plain(participant["label"]), content)
                    self.assertIn(plain(participant["role"]), content)
                for i, row in enumerate(spec["messages"], 1):
                    self.assertIn(str(i) + plain(row["label"]), content)
                self.assertTrue(any("12月" in text for text in words(root)))
                arrows = [line.attrib["points"].split() for line in root.iter(SVG + "polygon")]
                self.assertEqual(len(arrows), len(spec["messages"]))
                tips = [float(a[0].split(",")[0]) - float(a[1].split(",")[0]) for a in arrows]
                self.assertGreater(tips[0], 0)
                self.assertLess(tips[2], 0)
                lifelines = [node for node in root.iter(SVG + "line")
                             if node.get("x1") == node.get("x2") and node.get("stroke-dasharray")]
                for text in root.iter(SVG + "text"):
                    x0, y0, x1, y1 = bounds(text)
                    self.assertTrue(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= height, text.text)
                    for line in lifelines:
                        if x0 <= float(line.attrib["x1"]) <= x1:
                            self.assertTrue(y1 <= float(line.attrib["y1"]) or y0 >= float(line.attrib["y2"]),
                                            text.text)
                if w == 1180:
                    self.assertEqual(height, 390)
                else:
                    self.assertGreater(height, 390)

    def test_phase_bands_self_return_and_two_digit_badge(self):
        actors = [dict(id="x", label="源"), dict(id="y", label="目标")]
        messages = [{"from": "x", "to": "y", "label": f"批次{i}收件处置与状态同步"} for i in range(9)]
        messages.append({"from": "y", "to": "y", "label": "内部复核通过", "kind": "self"})
        phases = [dict(label="第一阶段统一接入", from_step=1, to_step=4),
                  dict(label="第二阶段完成核验", from_step=5, to_step=10)]
        spec = dict(participants=actors, messages=messages, phases=phases, canvas_width=320)
        root, w, h = parse(sequence_diagram_svg, spec)
        bands = [r for r in root.iter(SVG + "rect") if r.get("stroke-dasharray")]
        self.assertEqual(len(bands), 2)
        self.assertLess(float(bands[0].attrib["y"]) + float(bands[0].attrib["height"]),
                        float(bands[1].attrib["y"]))
        self.assertIn(phases[1]["label"], words(root))
        self.assertIn("10", words(root))
        self.assertGreater(float(list(root.iter(SVG + "circle"))[-1].attrib["r"]), 10)
        tail = list(root.iter(SVG + "text"))[-1]
        self.assertEqual(tail.get("text-anchor"), "end")
        left, top, right, bottom = bounds(tail)
        self.assertTrue(0 < left < right < w and 0 < top < bottom < h)

    def test_sequence_unsatisfiable_or_ambiguous_input(self):
        spec = example("sequence_diagram", canvas_width=490)
        for code, change in (
                ("duplicate", {"participants": [spec["participants"][0]]*2}),
                ("phase", {"phases": [dict(from_step=1, to_step=2), dict(from_step=2, to_step=4)]}),
                ("self", {"messages": [dict(spec["messages"][0], kind="self")]*2}),
                ("messages", {"messages": [dict(spec["messages"][0], label="a"*160)]*2})):
            with self.subTest(reason=code), self.assertRaisesRegex(TemplateInputError, code):
                sequence_diagram_svg({**spec, **change})

    def test_org_height_conserves_content_and_advisor_bounds(self):
        natural, _, height = parse(org_chart_svg, example("org_chart"))
        self.assertEqual(height, 306)
        for target in (256, 274, 305, 360):
            compact, _, h = parse(org_chart_svg, example("org_chart", _joint_height=target))
            self.assertEqual(words(natural), words(compact))
            self.assertEqual(h, min(height, target))
            self.assertEqual(len(list(natural.iter(SVG + "line"))), len(list(compact.iter(SVG + "line"))))
        with self.assertRaisesRegex(TemplateInputError, "groups"):
            org_chart_svg(example("org_chart", _joint_height=255))
        narrow, w, _ = parse(org_chart_svg, example("org_chart", canvas_width=786))
        for box in narrow.iter(SVG + "rect"):
            self.assertGreaterEqual(float(box.attrib["x"]), 0)
            self.assertLessEqual(float(box.attrib["x"]) + float(box.attrib["width"]), w + .1)
        with self.assertRaisesRegex(TemplateInputError, "advisors"):
            org_chart_svg(example("org_chart", canvas_width=560))

    def test_org_advisor_and_group_limits_never_drop_tail(self):
        spec = example("org_chart")
        spec["groups"][0]["items"].extend(["三号", "四号", "尾项完整"])
        spec["advisors"] = [dict(title="左席", side="left"), dict(title="右席")]
        root, _, h = parse(org_chart_svg, spec)
        self.assertIn("尾项完整", words(root))
        self.assertIn("左席", words(root))
        self.assertIn("右席", words(root))
        self.assertGreater(h, 306)
        with self.assertRaisesRegex(TemplateInputError, "groups"):
            org_chart_svg(dict(spec, _joint_height=256))
        with self.assertRaisesRegex(TemplateInputError, "advisors"):
            org_chart_svg(dict(spec, advisors=[dict(title="左席", side="left")]*2))
        with self.assertRaisesRegex(TemplateInputError, "advisors"):
            org_chart_svg(dict(spec, advisors=spec["advisors"]+[dict(title="第三席")]))

    def test_mind_map_measured_rows_and_tail_item(self):
        plain_spec = example("mind_map")
        normal, _, height = parse(mind_map_svg, plain_spec)
        compact, _, h = parse(mind_map_svg, dict(plain_spec, _joint_height=245))
        self.assertEqual(height, 270)
        self.assertEqual(h, 245)
        self.assertEqual(words(normal), words(compact))
        with self.assertRaisesRegex(TemplateInputError, "branches"):
            mind_map_svg(dict(plain_spec, _joint_height=180))
        plain_spec["branches"][0]["items"].append("第四叶完整")
        extended, _, h = parse(mind_map_svg, plain_spec)
        self.assertIn("第四叶完整", words(extended))
        self.assertGreater(h, height)
        with self.assertRaisesRegex(TemplateInputError, "branches"):
            mind_map_svg(dict(plain_spec, _joint_height=245))
        with self.assertRaisesRegex(TemplateInputError, "width"):
            mind_map_svg(dict(plain_spec, canvas_width=500))

    def test_mind_map_titles_clear_icons_at_full_size_and_outcome_zero_survives(self):
        spec = example("mind_map")
        spec["branches"][0]["label"] = "供应商结算流程复核"
        for budget in (None, 245):
            root, _, _ = parse(mind_map_svg, dict(spec, _joint_height=budget))
            title = [el for el in root.iter(SVG + "text")
                     if el.text and el.text in spec["branches"][0]["label"]]
            self.assertEqual(len(title), 2)
            self.assertEqual("".join(n.text or "" for n in title), spec["branches"][0]["label"])
            self.assertTrue(all(n.get("font-size") == "14" for n in title))
        with self.assertRaisesRegex(TemplateInputError, "inner_heading"):
            mind_map_svg(dict(spec, inner_heading="复核范围" * 30))
        with self.assertRaisesRegex(TemplateInputError, "center.title"):
            mind_map_svg(dict(spec, center={"icon": "target"}))
        root, _, _ = parse(porter_value_chain_svg, example("porter_value_chain", outcome={"metric": 0}))
        self.assertIn("0", words(root))

    def test_porter_reflow_keeps_separators_items_and_arrow_labels(self):
        wide, _, _ = parse(porter_value_chain_svg, example("porter_value_chain"))
        original = plain("".join(words(wide)))
        for width in (1180, 548, 466, 433):
            with self.subTest(width=width):
                spec = example("porter_value_chain", canvas_width=width)
                root, _, _ = parse(porter_value_chain_svg, spec)
                values = words(root)
                self.assertEqual(original, plain("".join(values)))
                self.assertFalse(any(v.startswith(("·", "•")) for v in values))
                self.assertFalse(any(len(v) == 1 for v in values))
                self.assertEqual(2, "".join(values).count("·"))
                self.assertEqual(8, len(list(root.iter(SVG + "circle"))))
                arrows = list(root.iter(SVG + "polygon"))
                self.assertEqual(5, len(arrows))
                # Test the actual top/bottom chords of the output arrow
                # and the cuts at the ends of every chevron.
                children = list(root)
                for arrow in arrows:
                    pts = [tuple(map(float, pair.split(","))) for pair in arrow.attrib["points"].split()]
                    for label in children[children.index(arrow) + 1:]:
                        if label.tag != SVG + "text":
                            break
                        l, t, r, b = bounds(label)
                        if arrow is arrows[-1]:
                            edge, (tip, cy) = pts[1], pts[2]
                            right = tip - (tip - edge[0]) * max(abs(t - cy), abs(b - cy)) / (cy - edge[1])
                            self.assertLessEqual(r, right)
                            self.assertGreaterEqual(l, pts[0][0])
                        else:
                            self.assertGreaterEqual(l, pts[-1][0])
                            self.assertLessEqual(r, pts[1][0])
                        self.assertTrue(pts[0][1] <= t < b <= pts[3][1])

    def test_porter_retains_tail_wraps_outcome_and_rejects_impossible_width(self):
        spec = example("porter_value_chain", canvas_width=548)
        col = spec["primary_activities"][2]
        col["items"].extend(["复核账单", "归档备查"])
        spec["outcome"]["label"] = "区域年度降损总额"
        root, _, _ = parse(porter_value_chain_svg, spec)
        self.assertEqual(10, len(list(root.iter(SVG + "circle"))))
        all_text = plain("".join(words(root)))
        self.assertIn("复核账单归档备查错账归零", all_text)
        self.assertIn("区域年度降损总额", all_text)
        with self.assertRaisesRegex(TemplateInputError, "primary_activities|support_activities"):
            parse(porter_value_chain_svg, dict(spec, canvas_width=300))
        spec["outcome"]["label"] = "无法容纳的过长结果" * 10
        with self.assertRaisesRegex(TemplateInputError, "outcome.label"):
            parse(porter_value_chain_svg, spec)
        col["items"] = "不接受逐字拆分"
        with self.assertRaisesRegex(TemplateInputError, "items"):
            parse(porter_value_chain_svg, spec)

    def test_target_is_optional_positive_whole_height(self):
        self.assertIsNone(joint_height({}, "chart"))
        for invalid in (0, -1, True, 1.5, float("nan"), float("inf"), "22"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(TemplateInputError, "chart"):
                joint_height({"_joint_height": invalid}, "chart")

    def test_porter_reflow_cannot_win_by_hiding_items_or_crossing_copy_budget(self):
        sample = HTR/"assets/design-system/chart-assets/examples/proportional-stacked-bar.json"
        chart = dict(json.loads(sample.read_text(encoding="utf-8")), id="data", block="ft_chart", focus_role="focal")
        view = example("porter_value_chain", id="view", focus_role="context")
        header = dict(id="head", block="slide_header", title="组合试验", takeaway="仅检查部件容量和可见性并额外补充完整叙述文字确保叙事正文超限核验")
        group = dict(id="combo", block="auto_layout", relation="mechanism_rules", items=[view, chart])
        page = dict(id="check", kind="layout", intent="analysis", blocks=[header, group])
        doc: dict = dict(schema_version="0.1", project_id="diagrams", revision=1, sources=[], facts={},
                         brief=dict(audience="工程验证", palette_id="classic"), pages=[page])
        with self.assertRaises(AutoLayoutError) as failure:
            solve_auto_layout(doc)
        trials = failure.exception.report["pages"][0]["trials"]
        measured = [t for t in trials if "rendered_svg_chars" in t.get("metrics", {})]
        self.assertGreaterEqual(len(measured), 2)
        self.assertEqual({t["metrics"]["rendered_svg_chars"] for t in measured}, {223})
        self.assertEqual({t["code"] for t in measured}, {"copy_budget"})

    def test_fresh_intent_to_rendered_text(self):
        for kind, chart, relation in [("sequence_diagram", "bar", "summary_breakdown"),
                                      ("onion_layers", "dot-strip-plot", "overview_detail"),
                                      ("porter_value_chain", "scaled-cartogram", "overview_detail")]:
            with self.subTest(kind=kind):
                sample = HTR/"assets/design-system/chart-assets/examples"/(chart + ".json")
                data = json.loads(sample.read_text(encoding="utf-8"))
                view = example(kind, id="left", focus_role="context")
                series = dict(data, id="right", block="ft_chart", focus_role="focal")
                header = dict(id="head", block="slide_header", title="组件验证", takeaway="检验可用空间与显示")
                group = dict(id="combo", block="auto_layout", relation=relation, items=[view, series])
                page = dict(id="check", kind="layout", intent="analysis", blocks=[header, group])
                doc: dict = dict(schema_version="0.1", project_id="diagrams", revision=1, sources=[], facts={},
                                 brief=dict(audience="工程验证", palette_id="classic"), pages=[page])
                before = deepcopy(doc)
                author, report = solve_auto_layout(doc)
                self.assertEqual(doc, before)
                expanded = (report["pages"][0].get("chart_expansion") or {}).get("selected") is not None
                actual_items = [
                    ({k: v for k, v in it.items() if k != "aspect_ratio"} if expanded and it.get("block") == "ft_chart" else it)
                    for it in author["pages"][0]["blocks"][1]["items"]
                ]
                self.assertEqual(actual_items, before["pages"][0]["blocks"][1]["items"])
                metrics = report["pages"][0]["metrics"]
                for key in ("missing_fields", "ellipsis", "conflicts", "text_box_warnings"):
                    self.assertFalse(metrics[key])
                self.assertGreaterEqual(metrics["font_min_pt"], 9)
                self.assertLessEqual(metrics["rendered_svg_chars"], 200)


if __name__ == "__main__":
    unittest.main()
