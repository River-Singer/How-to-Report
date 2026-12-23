"""A tight headed fork can borrow edge space, never text or connector clearance."""
from copy import deepcopy
import unittest

from test_auto_layout_stack_reflow import _group, _pair
from test_joint_compact_diagrams import _box, _example, _named, _render
from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_ui_diagrams import diagram_colors, fork_paths_svg
from report_ppt import TemplateInputError


def _number(shape, key):
    return float(shape.attrib[key])


def _content(svg):
    return [(e.tag, e.get("id"), e.get("font-size"), e.get("height"), e.text) for e in svg]


class ForkJointInsetsTests(unittest.TestCase):
    def check_limits(self, spec, height, floor):
        art = _render(fork_paths_svg, spec, height)
        self.assertEqual(int(art.attrib["viewBox"].split()[-1]), height)
        rule, = _named(art, "hr")
        line_y = _number(rule, "y1")
        half_stroke = _number(rule, "stroke-width") / 2
        labels = _named(art, "hd")
        self.assertEqual([n.text for n in labels], spec["headers"])
        for label in labels:
            y, half = _number(label, "y"), .7 * _number(label, "font-size")
            self.assertGreaterEqual(y - half, 2)
            self.assertGreaterEqual(line_y - half_stroke - y - half, 1.5)
        paths = _named(art, "pb")
        self.assertEqual(len(paths), len(spec["paths"]))
        rooms = [_box(el) for el in paths]
        for (_, y, _, h), (_, following, _, _) in zip(rooms, rooms[1:]):
            self.assertGreaterEqual(following - y - h, 8)
        top = rooms[0][1]
        bottom = rooms[-1][1] + rooms[-1][3]
        self.assertEqual(bottom - top, floor)
        for shape in paths + _named(art, "src") + _named(art, "cz") + _named(art, "ob"):
            _, y, _, h = _box(shape)
            stroke = float(shape.get("stroke-width", "0")) / 2
            self.assertGreaterEqual(y - stroke - line_y - half_stroke, 2.75)
            self.assertGreaterEqual(height - y - h - stroke, 3.25)
        for tag in ("pt", "pp"):
            for node in _named(art, tag):
                y, half = _number(node, "y"), .7 * _number(node, "font-size")
                self.assertTrue(any(y - half >= start + 2 and y + half <= start + h - 2
                                    for _, start, _, h in rooms))
        return art

    def test_reclaims_only_the_measured_shortfall(self):
        spec = _example("fork_paths")
        normal = self.check_limits(spec, 244, 202)
        self.assertEqual(_number(_named(normal, "hd")[0], "y"), 16)
        self.assertEqual(_number(_named(normal, "pb")[0], "y"), 36)
        for target in range(238, 244):
            with self.subTest(target=target):
                tight = self.check_limits(spec, target, 202)
                self.assertEqual(_content(tight), _content(normal))
        with self.assertRaisesRegex(TemplateInputError, "202px of rows"):
            _render(fork_paths_svg, spec, 237)
        del spec["headers"]
        self.assertFalse(_named(_render(fork_paths_svg, spec, 218), "hd"))
        with self.assertRaisesRegex(TemplateInputError, "202px of rows"):
            _render(fork_paths_svg, spec, 217)

    def test_compact_three_way_tracks_and_extra_lines(self):
        paths: list[dict] = [dict(title="路径" + k, points=["核实记录"], outcome="检查") for k in "甲乙丙"]
        spec = dict(canvas_width=790, source={"label": "总量"}, headers=["起点", "分支", "结论"], paths=paths)
        self.check_limits(spec, 219, 184)
        with self.assertRaisesRegex(TemplateInputError, "184px of rows"):
            _render(fork_paths_svg, spec, 218)
        paths[-1]["points"].append("保留末项")
        with self.assertRaisesRegex(TemplateInputError, "204px of rows"):
            _render(fork_paths_svg, spec, 219)
        larger = self.check_limits(spec, 239, 204)
        self.assertEqual(_named(larger, "pp")[-1].text, "保留末项")

    def test_tallest_parallel_column_sets_the_floor_and_replays_without_drift(self):
        source = _example("fork_paths")
        source["source"]["detail"] = [f"复核第{i}行" for i in range(4)]
        cause = _example("fork_paths")
        cause["source"] = {"label": "总量"}
        cause["cause"] = {"title": "一项\n二项\n三项", "note": "四项\n五项"}
        for path in cause["paths"]:
            path["points"] = ["核实"]
        for spec, field, tag, minimum in ((source, "source", "src", 245), (cause, "cause", "cz", 212)):
            with self.subTest(field=field):
                before = deepcopy(spec)
                natural = fork_paths_svg(spec, diagram_colors())
                regular = _render(fork_paths_svg, spec, minimum + 6)
                tight = _render(fork_paths_svg, spec, minimum)
                self.assertEqual(_content(tight), _content(regular))
                _, y, _, h = _box(_named(tight, tag)[0])
                rule_y = _number(_named(tight, "hr")[0], "y1")
                self.assertGreaterEqual(y - rule_y, 4)
                self.assertGreaterEqual(minimum - y - h, 4)
                for key in ("sl", "sv", "su", "sd") if tag == "src" else ("ct", "cn"):
                    for text in _named(tight, key):
                        cy = _number(text, "y")
                        half = .7 * _number(text, "font-size")
                        self.assertGreaterEqual(cy - half, y + 2)
                        self.assertLessEqual(cy + half, y + h - 2)
                request = dict(spec, _joint_height=minimum)
                rendered = fork_paths_svg(request, diagram_colors())
                self.assertEqual(rendered[2], minimum)
                with self.assertRaisesRegex(TemplateInputError, field):
                    _render(fork_paths_svg, spec, minimum - 1)
                self.assertEqual(fork_paths_svg(request, diagram_colors()), rendered)
                self.assertEqual(fork_paths_svg(spec, diagram_colors()), natural)
                self.assertEqual(spec, before)

    def test_same_items_pass_measured_stack_and_still_obey_copy_limit(self):
        doc = _pair("fork_paths", "paired-column", floor=.49, reverse=True)
        head = doc["pages"][0]["blocks"][0]
        head.update(title="组件排版试验", takeaway="检验字号、空间与主次关系", kicker="结构测量")
        source = _group(doc)["items"][1]["source"]
        doc["facts"]["quantity"] = {"value": source["value"]}
        source["value"] = {"ref": "quantity"}
        for t_add, tw_add, count in (("", "", 194), ("测验", "核验记录口径边界对比清单明细范", 211)):
            head["title"] += t_add
            head["takeaway"] += tw_add
            original = deepcopy(doc)
            author, report = solve_auto_layout(doc)
            self.assertEqual(doc, original)
            self.assertEqual(author["facts"], original["facts"])
            self.assertEqual(_group(author)["items"], _group(doc)["items"])
            page, = report["pages"]
            self.assertEqual(page["choice"]["joint_reflow"], "measured")
            metrics = page["metrics"]
            self.assertEqual(metrics["rendered_svg_chars"], count)
            self.assertGreaterEqual(metrics["focal_share"], .49)
            self.assertGreaterEqual(metrics["body_min_pt"], 12)
            self.assertGreaterEqual(metrics["font_min_pt"], 9)
            for key in ("missing_fields", "conflicts", "ellipsis", "text_box_warnings"):
                self.assertFalse(metrics[key], key)
        head["title"] += "补充说明核验表"
        with self.assertRaises(AutoLayoutError) as cm:
            solve_auto_layout(doc)
        blocked_page = cm.exception.report["pages"][0]
        self.assertTrue(
            blocked_page.get("copy_floor", {}).get("minimum_excess", 0) > 0
            or any(t.get("code") == "copy_budget" for t in blocked_page["trials"])
        )
