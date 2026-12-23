"""Measured diagram bands must keep all marks and fit the actual space, including labels."""
from collections import Counter
from copy import deepcopy
import re
import unittest
from xml.etree import ElementTree as ET

from test_auto_layout_stack_reflow import _extra, _group, _pair
from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_route_ir import orthogonal_segment_intersects_box
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import _fork_quantity_lines, _track_measure, diagram_colors, fork_paths_svg
from presentation_ui_relations import dimension_compare_svg
from presentation_ui_vsc_blocks import business_capability_map_svg, state_transition_svg
from report_ppt import TemplateInputError


def _example(kind):
    return dict(deepcopy(UI_BLOCKS[kind]["example"]), canvas_width=1152)


def _render(fn, spec, target=None):
    before = deepcopy(spec)
    raw = dict(spec, _joint_height=target) if target is not None else spec
    svg, width, height = fn(raw, diagram_colors())
    if spec != before or target is not None and height > target:
        raise AssertionError("mutated input or exceeded the available height")
    root = ET.fromstring(svg)
    for r in root.iterfind(".//{*}rect"):
        x, y, w, h = _box(r)
        if min(x, y, w, h) < 0 or max(x + w - width, y + h - height) > .11:
            raise AssertionError(r.attrib)
    return root


def _box(r):
    return tuple(float(r.attrib[k]) for k in ("x", "y", "width", "height"))


def _texts(root):
    return [el.text for el in root.iterfind(".//{*}text")]


def _named(root, key):
    return [el for el in root if re.fullmatch(rf"fk-{key}\d+", el.get("id", ""))]


def _states(n, pairs):
    return dict(states=[dict(id=f"s{i}", label=f"节点{i}", detail=f"阶段{i}") for i in range(n)],
                transitions=[{"from": f"s{u}", "to": f"s{v}", "trigger": f"事件{i}"} for i, (u, v) in enumerate(pairs)])


class TestMeasuredDiagrams(unittest.TestCase):
    def test_declarative_retries_keep_authored_items_and_all_labels(self):
        for kind, chart, floor, reverse in [
            ("fork_paths", "sunburst", .5, False),
            ("business_capability_map", "ordered-proportional-symbol", .5, False),
            ("dimension_compare", "cumulative-curve", .45, True),
            ("state_transition", "histogram", .5, True),
        ]:
            with self.subTest(kind=kind):
                doc = _pair(kind, chart, floor=floor, reverse=reverse)
                if kind == "dimension_compare":
                    _group(doc)["relation"] = "summary_breakdown"
                before = deepcopy(doc)
                author, report = solve_auto_layout(doc)
                self.assertEqual(doc, before)
                self.assertEqual(_group(author)["items"], _group(before)["items"])
                plan, = report["pages"]
                attempts = _extra(plan)
                self.assertEqual([t["height_refinement"]["basis"] for t in attempts],
                                 (["slot_estimate"] if kind == "fork_paths" else []) + ["measured"])
                self.assertTrue(attempts[-1]["valid"])
                original = plan["trials"][attempts[-1]["height_refinement"]["from_indices"][0]]["metrics"]
                new = plan["metrics"]
                self.assertLess(original["focal_share"], floor)
                self.assertGreaterEqual(new["focal_share"], floor)
                self.assertGreaterEqual(new["font_min_pt"] + .001, original["font_min_pt"])
                self.assertGreaterEqual(new["body_min_pt"], 12)
                self.assertLessEqual(new["rendered_svg_chars"], 200)
                for field in ("missing_fields", "ellipsis", "conflicts", "text_box_warnings"):
                    self.assertFalse(new[field], field)

    def test_more_ticks_can_push_a_comparison_over_the_limit(self):
        doc = _pair("dimension_compare", "cumulative-curve", floor=.45, reverse=True)
        _group(doc)["relation"] = "summary_breakdown"
        header = doc["pages"][0]["blocks"][0]
        header["title"] += "交付范围"
        header["takeaway"] += "并核验分项数据口径与交付边界对照清单表注"
        _, report = solve_auto_layout(doc)
        self.assertEqual(report["pages"][0]["metrics"]["rendered_svg_chars"], 220)
        header["takeaway"] += "核"
        with self.assertRaises(AutoLayoutError) as cm:
            solve_auto_layout(doc)
        trials = cm.exception.report["pages"][0]["trials"]
        self.assertTrue(any(t.get("code") == "copy_budget" for t in trials))

    def test_actual_size_shapes_and_text_survive_all_four_compressions(self):
        for kind, fn, target in [
            ("fork_paths", fork_paths_svg, 245), ("dimension_compare", dimension_compare_svg, 272),
            ("business_capability_map", business_capability_map_svg, 245), ("state_transition", state_transition_svg, 245),
        ]:
            with self.subTest(kind=kind):
                spec = _example(kind)
                regular = _render(fn, spec)
                tight = _render(fn, spec, target)
                def glyphs(root):
                    return Counter((c, el.get("font-size")) for el in root.iterfind(".//{*}text")
                                   for c in el.text or "" if not c.isspace())
                self.assertEqual(glyphs(regular), glyphs(tight))
                self.assertNotIn("…", "".join(_texts(tight)))
                for shape in ("icon", "circle", "polygon"):
                    self.assertEqual(len(regular.findall("{*}" + shape)), len(tight.findall("{*}" + shape)))
                for bad in (True, 0, 45.5, 90):
                    with self.assertRaises(TemplateInputError):
                        _render(fn, spec, bad)
                self.assertEqual(ET.tostring(_render(fn, spec)), ET.tostring(regular))

    def test_fork_limits_account_for_status_value_badge_and_each_bullet(self):
        spec = _example("fork_paths")
        art = _render(fork_paths_svg, spec, 245)
        self.assertEqual([t.text for t in _named(art, "ot")], [path["outcome"] for path in spec["paths"]])
        self.assertEqual(len(_named(art, "bu")), sum(len(p["points"]) for p in spec["paths"]))
        for edge in _named(art, "ao"):
            self.assertGreaterEqual(float(edge.attrib["x2"]) - float(edge.attrib["x1"]), 22)
        badge, = _named(art, "tg")
        _, y, _, h = _box(badge)
        first = next(el for el in _named(art, "pp") if float(el.attrib["y"]) > y)
        self.assertGreaterEqual(float(first.attrib["y"]) - .7*float(first.attrib["font-size"]) - y - h, 9)
        spec["paths"][1].update(title="首选\n保留", icon="clock")
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            _render(fork_paths_svg, spec, 245)
        art = _render(fork_paths_svg, spec, 290)
        self.assertEqual(len(_named(art, "ic")), 1)
        self.assertTrue({"首选", "保留"}.issubset(_texts(art)))
        spec["source"]["detail"] = ["详情"] * 15
        with self.assertRaisesRegex(TemplateInputError, "source"):
            _render(fork_paths_svg, spec, 290)

    def test_fork_measured_value_clears_first_detail_and_keeps_last_inside(self):
        spec = _example("fork_paths")
        for count, height in ((3, 245), (4, 251)):
            spec["source"]["detail"] = [f"复核{i}" for i in range(count)]
            art = _render(fork_paths_svg, spec, height)
            bottom = max(float(t.attrib["y"]) + .7 * float(t.attrib["font-size"])
                         for t in _named(art, "sv") + _named(art, "su"))
            details = _named(art, "sd")
            self.assertEqual([n.text for n in details], spec["source"]["detail"])
            self.assertGreater(float(details[0].attrib["y"]) - 10.5 - bottom, 1.8)
            _, y, _, h = _box(_named(art, "src")[0])
            self.assertLess(float(details[-1].attrib["y"]) + 10.5, y + h - 2)

    def test_weekdays_and_dates_keep_hard_breaks_and_remain_together_when_possible(self):
        for text, old, keep in [
            ("本轮评审至周三执行", ["本轮评审至周", "三执行"], "周三"),
            ("会签下周三 ERP 交付", ["会签下周", "三 ERP 交付"], "下周三"),
            ("核对12月3日前记录", ["核对12月", "3日前记录"], "12月3日"),
        ]:
            lines = _fork_quantity_lines(text, old, 15, 130, False, _track_measure(), calendar=True)
            self.assertTrue(any(keep in line for line in lines))
            self.assertEqual("".join(text.split()), "".join("".join(lines).split()))
            locked = _fork_quantity_lines("\n".join(old), old, 15, 130, False, _track_measure(), calendar=True)
            self.assertEqual(locked, old)

    def test_map_all_nested_fields_in_both_orientations_or_explicit_failure(self):
        spec = _example("business_capability_map")
        for mode, height in (("columns", 245), ("rows", 360)):
            spec["layout"] = mode
            art = _render(business_capability_map_svg, spec, height)
            text = _texts(art)
            self.assertEqual(len(art.findall("{*}icon")), len(spec["domains"]))
            for d in spec["domains"]:
                self.assertIn(d["name"], text)
                for cap in d["capabilities"]:
                    for key in ("status", "detail", "name"):
                        self.assertIn(cap[key], text)
            for enabler in spec["shared_enablers"]["items"]:
                self.assertIn(enabler["name"], text)
            with self.assertRaisesRegex(TemplateInputError, "joint height"):
                _render(business_capability_map_svg, spec, 198)
        spec["shared_enablers"]["items"] = ["支撑"] * 7
        with self.assertRaisesRegex(TemplateInputError, "shared_enablers"):
            _render(business_capability_map_svg, spec)
        spec = _example("business_capability_map")
        spec["domains"][0]["capabilities"][0]["status"] = "未完成" * 10
        with self.assertRaisesRegex(TemplateInputError, "status"):
            _render(business_capability_map_svg, spec, 245)

    def test_dark_domain_icon_has_contrast_and_zero_values_are_retained(self):
        spec = _example("business_capability_map")
        spec["card_style"] = "dark_header_body"
        spec["domains"][0]["capabilities"][0].update(icon="clock", tone="focus", detail=0, status=0)
        for target in (None, 245):
            root = _render(business_capability_map_svg, spec, target)
            self.assertEqual(_texts(root).count("0"), 2)
            icon = next(el for el in root.findall("{*}icon") if el.get("name") == "clock")
            self.assertEqual(icon.get("color"), diagram_colors()["white"])
        states = _states(3, [(0, 1), (1, 2)])
        states["states"][0]["detail"] = 0
        states["transitions"][0]["guard"] = 0
        art = _render(state_transition_svg, states, 245)
        self.assertIn("0", _texts(art))
        self.assertIn("事件0 [0]", _texts(art))

    def test_compare_honors_authored_canvas_and_discrete_score_values(self):
        reading = {"score": 0, "text": 15.125}
        spec = {"entities": [{"name": "甲", "subtitle": 0}, {"name": "乙"}], "dimensions": [
            {"label": "存量", "cells": [0, reading]},
            {"label": "目标", "cells": [{"score": 5.0}, {"tag": 0}]},
        ]}
        for width in (580, 1350):
            for target in (None, 212):
                root = _render(dimension_compare_svg, dict(spec, canvas_width=width), target)
                self.assertEqual(float(root.attrib["width"]), width)
                self.assertEqual(_texts(root).count("0"), 3)
                self.assertIn("15.125", _texts(root))
                self.assertEqual(len(root.findall("{*}circle")), 10)
        for invalid in (False, -1, 2.5, 6, float("inf")):
            with self.assertRaisesRegex(TemplateInputError, "score"):
                reading["score"] = invalid
                _render(dimension_compare_svg, spec)

    def test_compare_row_heights_preserve_clearance_scores_and_wrapped_labels(self):
        spec = _example("dimension_compare")
        spec["dimensions"][0]["cells"][2].update(text="保留说明\n与口径")
        spec["entities"][1]["name"] = "甲方\n第二组"
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            _render(dimension_compare_svg, spec, 272)
        art = _render(dimension_compare_svg, spec, 310)
        self.assertTrue({"甲方", "第二组", "保留说明", "与口径"}.issubset(_texts(art)))
        self.assertEqual(len(art.findall("{*}circle")), 15)
        text = next(q for q in art.findall("{*}text") if q.text == "保留说明")
        x, y = float(text.attrib["x"]), float(text.attrib["y"])
        bottom = max(ry+h for rx, ry, w, h in map(_box, art.findall("{*}rect"))
                     if h == 22 and rx <= x <= rx+w and ry+h < y)
        self.assertGreaterEqual(y - 13 - bottom, 9)
        spec["dimensions"][1]["cells"][0].update(tag="标签" * 8)
        with self.assertRaisesRegex(TemplateInputError, "score and tag"):
            _render(dimension_compare_svg, spec, 310)

    def test_multiple_buses_do_not_hit_other_labels_or_collapse_onto_one_line(self):
        spec = _states(4, [(0, 1), (1, 2), (2, 3), (3, 1), (3, 0), (2, 0)])
        art = _render(state_transition_svg, spec, 245)
        paths = art.findall("{*}path")
        self.assertEqual(len(paths), 3)
        badges = [_box(r) for r in art.findall("{*}rect") if r.attrib.get("height") == "24.0"]
        self.assertEqual(len(badges), 6)
        self.assertEqual(len({b[1] for b in badges[3:]}), 3)
        for i, path in enumerate(paths):
            points = [(float(x), float(y)) for x, y in re.findall(r"[ML] ([\d.]+) ([\d.]+)", path.attrib["d"])]
            self.assertEqual(len(points), 4)
            for a, b in zip(points, points[1:]):
                for j, badge in enumerate(badges):
                    if j != i+3:
                        self.assertFalse(orthogonal_segment_intersects_box(a, b, badge, clearance=2))
        spec["transitions"][0]["guard"] = "条件" * 20
        with self.assertRaisesRegex(TemplateInputError, "label"):
            _render(state_transition_svg, spec)
        dense = _states(4, [(0, 2), (0, 3), (1, 3), (0, 0), (2, 0)])
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            _render(state_transition_svg, dense, 245)

    def test_two_row_turn_loop_and_return_are_distinct_and_never_cross_a_card(self):
        spec = _states(6, [(0, 1), (1, 2), (2, 3), (3, 3), (3, 2), (2, 4), (4, 5)])
        art = _render(state_transition_svg, spec, 420)
        self.assertEqual(len([t for t in _texts(art) if t.startswith("事件")]), 7)
        cards = [_box(r) for r in art.findall("{*}rect") if r.attrib.get("rx") == "12" and float(r.attrib["height"]) > 24]
        self.assertEqual(len(cards), 6)
        for path in art.findall("{*}path"):
            points = [(float(x), float(y)) for x, y in re.findall(r"[ML] ([\d.]+) ([\d.]+)", path.attrib["d"])]
            for a, b in zip(points, points[1:]):
                if a != b:
                    self.assertFalse(any(orthogonal_segment_intersects_box(a, b, card) for card in cards))
        with self.assertRaisesRegex(TemplateInputError, "joint height"):
            _render(state_transition_svg, spec, 245)


if __name__ == "__main__":
    unittest.main()
