"""Measured field breaks on ladder cards and safe parent widths in a tree."""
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
from presentation_ui_topologies import _shape_measure, tree_diagram_svg
from presentation_ui_v037_blocks import maturity_ladder_svg
from report_ppt import TemplateInputError


def example(kind, **updates):
    original = UI_BLOCKS[kind]["example"]
    assert isinstance(original, dict)
    return {**deepcopy(original), **updates}


def elements(root, tag):
    return [n for n in root if re.search(rf"-{tag}\d+$", n.get("id", ""))]


def headers(root):
    return [n.text for n in root if n.get("font-size") == "13.5"]


def ports(root):
    return [tuple(n.attrib[key] for key in ("x1", "y1", "x2", "y2"))
            for n in root if n.tag.endswith("}line")]


def box(rect):
    x, y, w, h = (float(rect.attrib[key]) for key in ("x", "y", "width", "height"))
    return x + w / 2, y, w, h


class DiagramFieldReflow(unittest.TestCase):
    def render(self, fn, spec):
        before = deepcopy(spec)
        markup, width, height = fn(spec, diagram_colors())
        self.assertEqual(before, spec)
        self.assertNotIn("…", markup)
        root = ET.fromstring(markup)
        self.assertEqual([0, 0, width, height], list(map(float, root.attrib["viewBox"].split())))
        return root

    def test_ladder_wraps_at_fields_only_where_two_lines_were_needed(self):
        for width in (433, 441, 470, 638, 1120):
            with self.subTest(width=width):
                spec = example("maturity_ladder", canvas_width=width)
                root = self.render(maturity_ladder_svg, spec)
                expected = []
                for stage in spec["levels"]:
                    pair = [stage["level"], stage["title"]]
                    expected.extend(pair if width <= 441 else [" ".join(pair)])
                self.assertEqual(headers(root), expected)
                self.assertEqual([n.text for n in root if n.text in {"当前水位", "目标水位"}], ["当前水位", "目标水位"])
                self.assertEqual(root.attrib["height"], "400")

    def test_custom_level_preserves_explicit_breaks_and_long_name_fallback(self):
        data: dict = dict(canvas_width=323, levels=[
            {"level": "A1", "title": "业务核对"}, {"level": "乙", "title": "交付"}, {"level": "C3", "title": "执行"},
        ])
        first = self.render(maturity_ladder_svg, data)
        self.assertEqual(headers(first), ["A1", "业务核对", "乙 交付", "C3 执行"])
        data["levels"][0]["title"] = "业务\n核对"
        explicit = self.render(maturity_ladder_svg, data)
        self.assertEqual(headers(explicit)[:2], ["A1 业务", "核对"])
        # Same box, baselines, typography, and step profile as an explicit
        # two-line header. Only the allocation of the characters changes.
        self.assertEqual([n.attrib for n in first], [n.attrib for n in explicit])
        data["levels"][0]["title"] = "全流程定额审查"
        fallback = self.render(maturity_ladder_svg, data)
        label = headers(fallback)[:2]
        self.assertEqual("".join(label), "A1 全流程定额审查")
        self.assertNotEqual(label[0], "A1")
        self.assertTrue(all(_shape_measure()(s, 13.5, True) <= (323 - 48) / 3 - 22 for s in label))

    def test_dark_ladder_header_never_spills_into_the_body(self):
        spec = example("maturity_ladder", style_variant="dark_header_body", canvas_width=638)
        root = self.render(maturity_ladder_svg, spec)
        self.assertEqual(headers(root), [f"{v['level']} {v['title']}" for v in spec["levels"]])
        with self.assertRaisesRegex(TemplateInputError, r"levels\[0\].title"):
            self.render(maturity_ladder_svg, dict(spec, canvas_width=441))

    def test_wide_latin_code_fits_as_a_field_without_displacing_the_badge(self):
        data = dict(canvas_width=306, levels=[
            dict(level="WMW", title="自动预警", detail="预警复核", traits=["会签"]),
            dict(level="L2", title="目标", marker="target"), dict(level="L3", title="复核")])
        first = self.render(maturity_ladder_svg, data)
        self.assertEqual(headers(first), ["WMW", "自动预警", "L2 目标", "L3 复核"])
        self.assertEqual(ET.tostring(first), ET.tostring(self.render(maturity_ladder_svg, data)))
        cards = [box(r) for r in first.findall("{*}rect") if r.get("rx") == "6.0"]
        self.assertEqual(len(cards), 3)
        for n in first.findall("{*}text"):
            cx, cy = float(n.attrib["x"]), float(n.attrib["y"])
            if n.text == "目标水位":
                self.assertAlmostEqual(cx, cards[1][0], delta=.1)
                self.assertLess(cy + 6, cards[1][1])
                continue
            size = float(n.attrib["font-size"])
            width = _shape_measure()(n.text, size, n.get("font-weight") == "700")
            self.assertTrue(any(x - w/2 < cx < cx + width <= x + w/2 - 6 and
                                y + 5 < cy - size and cy + size * .35 <= y + h - 4
                                for x, y, w, h in cards))
        with self.assertRaisesRegex(TemplateInputError, r"levels\[0\].title"):
            self.render(maturity_ladder_svg, dict(data, card_style="dark_header_body"))

    def test_tree_widens_only_wrapped_parents_inside_their_leaf_interval(self):
        for width, target in ((606, None), (606, 245), (564, 245), (884, None)):
            with self.subTest(width=width, target=target):
                spec = example("tree_diagram", canvas_width=width, _joint_height=target)
                control = deepcopy(spec)
                for p in control["root"]["children"]:
                    if width < 884:
                        p["label"] = p["label"][:3] + "\n" + p["label"][3:]
                old = self.render(tree_diagram_svg, control)
                new = self.render(tree_diagram_svg, spec)
                self.assertEqual(old.attrib, new.attrib)
                self.assertEqual(ports(old), ports(new))
                cards = [box(r) for r in elements(new, "nd")]
                previous = [box(r) for r in elements(old, "nd")]
                self.assertEqual(len(cards), len(previous))
                self.assertEqual(len(cards), 10)
                for i, (card, before) in enumerate(zip(cards, previous)):
                    self.assertAlmostEqual(card[0], before[0], delta=.1)
                    self.assertEqual(card[1::2], before[1::2])
                    if i not in {2, 5, 8}:
                        self.assertEqual(card, before)
                for i, branch in enumerate(spec["root"]["children"]):
                    left, right, parent = cards[3 * i:3 * i + 3]
                    name = branch["label"]
                    self.assertIn(name, [n.text for n in elements(new, "nt")])
                    self.assertGreaterEqual(parent[2], _shape_measure()(name, 15, True) + 18)
                    self.assertGreaterEqual(parent[0] - parent[2] / 2, left[0] - left[2] / 2)
                    self.assertLessEqual(parent[0] + parent[2] / 2, right[0] + right[2] / 2)
                    if width == 884:
                        self.assertEqual(parent[2], previous[3 * i + 2][2])
                    else:
                        self.assertGreater(parent[2], previous[3 * i + 2][2])

    def test_skewed_tree_respects_both_edges_and_existing_subtitle_height(self):
        name = "总部交付门店联合验收进度评审"
        children = [{"label": "甲"}, {"label": "乙", "children": [{"label": f"任务{i}"} for i in range(3)]}]
        spec: dict = dict(canvas_width=390, root=dict(label=name, subtitle="决议", children=children))
        base = self.render(tree_diagram_svg, spec)
        control = self.render(tree_diagram_svg, dict(spec, root=dict(spec["root"], label=name[:7] + "\n" + name[7:])))
        self.assertEqual(base.attrib, control.attrib)
        self.assertEqual(ports(base), ports(control))
        self.assertEqual(elements(base, "ns")[0].text, "决议")
        self.assertEqual(elements(base, "nt")[-1].text, name)
        cx, _, width, _ = box(elements(base, "nd")[-1])
        self.assertGreater(cx - width / 2, 0)
        self.assertGreater(width, 240)
        spec["root"]["label"] += "通过"
        wider = self.render(tree_diagram_svg, spec)
        self.assertEqual(box(elements(wider, "nd")[-1])[2], 240)
        self.assertEqual("".join(n.text for n in elements(wider, "nt")[-2:]), name + "通过")
        self.assertEqual(ports(wider), ports(base))

    def test_unary_parent_cannot_take_space_from_its_sibling(self):
        children = [{"label": "交付台账审核", "children": [{"label": "查验"}]}]
        children.extend({"label": f"任务{i}"} for i in range(5))
        root = self.render(tree_diagram_svg, dict(canvas_width=606, root=dict(label="进度", children=children)))
        cards = [box(r) for r in elements(root, "nd")]
        self.assertEqual(cards[0][2], cards[1][2])
        self.assertEqual("".join(n.text for n in elements(root, "nt")[1:3]), "交付台账审核")
        self.assertGreaterEqual(cards[2][0] - cards[2][2] / 2 - cards[1][0] - cards[1][2] / 2, 11.9)

    def test_native_width_and_early_wrap_failure_use_only_the_owned_subtree(self):
        for label in ("WMS/WMS", "售后服务工单流转审核"):
            for target in (None, 245):
                with self.subTest(label=label, target=target):
                    spec = example("tree_diagram", canvas_width=606, _joint_height=target)
                    branch = spec["root"]["children"][0]
                    branch.update(label="核查", subtitle=0)
                    control = self.render(tree_diagram_svg, spec)
                    branch["label"] = label
                    root = self.render(tree_diagram_svg, spec)
                    self.assertEqual(ET.tostring(root), ET.tostring(self.render(tree_diagram_svg, spec)))
                    self.assertEqual(ports(root), ports(control))
                    self.assertIn("0", [n.text for n in elements(root, "ns")])
                    self.assertIn(label, [n.text for n in elements(root, "nt")])
                    cards = [box(r) for r in elements(root, "nd")]
                    left, right, parent = cards[:3]
                    self.assertGreaterEqual(parent[2], _shape_measure()(label, 15, True) + 18)
                    self.assertGreater(parent[0] - parent[2] / 2, left[0] - left[2] / 2)
                    self.assertLess(parent[0] + parent[2] / 2, right[0] + right[2] / 2)
                    self.assertEqual(cards[3:], [box(r) for r in elements(control, "nd")][3:])
        # A terminal node does not own adjacent leaf intervals.
        branch["children"][0]["label"] = "WWWWWW"
        with self.assertRaisesRegex(TemplateInputError, "WWWWWW"):
            self.render(tree_diagram_svg, spec)
