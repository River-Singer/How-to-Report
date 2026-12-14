"""Architecture labels, module groups and side rails must reflow without losing copy."""
from __future__ import annotations

import re
import sys
import unittest
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

SRC = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SRC / "how-to-report/scripts"), str(SRC / "shared/scripts")]

from presentation_canvas_svg import _engine_helpers
from presentation_ui_blocks import UI_BLOCKS
from presentation_ui_diagrams import diagram_colors
from presentation_ui_topologies import architecture_frame_svg
from report_ppt import TemplateInputError


def example(**overrides):
    spec = deepcopy(UI_BLOCKS["architecture_frame"]["example"])
    if not isinstance(spec, dict):
        raise TypeError("missing architecture example")
    return {**spec, **overrides}


def tagged(root, tag):
    return [el for el in root if re.fullmatch(f"{tag}[0-9]+", el.attrib["id"].rsplit("-", 1)[-1])]


def content(root, tag):
    return [el.text for el in tagged(root, tag)]


def box(rect):
    x, y, w, h = (float(rect.attrib[k]) for k in ("x", "y", "width", "height"))
    return x, y, x + w, y + h


class ArchitectureLayerFitTests(unittest.TestCase):
    def render(self, spec):
        before = deepcopy(spec)
        svg, width, height = architecture_frame_svg(spec, diagram_colors())
        self.assertEqual(spec, before)
        self.assertNotIn("…", svg)
        self.assertEqual(width, spec["canvas_width"])
        root = ET.fromstring(svg)
        measure = _engine_helpers()["measure_text"]
        owners = {"lnt": "ll", "lns": "ll", "mt": "mod", "md": "module", "lgt": "lg", "gmt": "gm",
                  "srht": "srh", "srit": "sri"}
        bounds, marks = {}, []
        for el in root:
            tag = el.attrib["id"].rsplit("-", 1)[-1].rstrip("0123456789")
            if el.tag.endswith("rect"):
                a, b, c, d = bounds[tag] = box(el)
                self.assertGreater(min(c - a, d - b), 0)
                self.assertGreaterEqual(min(a, b, width - c, height - d), -.1)
                if tag in ("mod", "gm"):
                    bounds["module"] = bounds[tag]
            elif el.tag.endswith("icon"):
                x, y, size = (float(el.attrib[k]) for k in ("cx", "cy", "size"))
                marks.append((x - size / 2, y - size / 2, x + size / 2, y + size / 2))
            elif el.tag.endswith("text"):
                x, y, size = (float(el.attrib[k]) for k in ("x", "y", "font-size"))
                self.assertGreaterEqual(size, 13.5)
                self.assertEqual(el.get("text-anchor"), "middle")
                span = measure(el.text, size=size, family=el.get("font-family"), weight=el.get("font-weight", "400"))
                # Native single-line extents are taller than the nominal em.
                a, b, c, d = x - span / 2, y - .65 * size, x + span / 2, y + .55 * size
                l, t, r, bottom = bounds[owners[tag]]
                self.assertGreaterEqual(min(a - l, b - t, r - c, bottom - d), 1.5, el.text)
                marks.append((a, b, c, d))
        for a, b in combinations(marks, 2):
            self.assertGreaterEqual(max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]), 1.5)
        self.assertEqual(len(tagged(root, "ic")), sum(bool(layer.get("icon")) for layer in spec["layers"]))
        return root, height

    def test_compact_and_wide_layers_preserve_all_names_and_column_alignment(self):
        for width in (540, 556, 640, 763, 960, 1160):
            with self.subTest(width=width):
                spec = example(canvas_width=width)
                root, _ = self.render(spec)
                self.assertEqual("".join(content(root, "lnt")), "".join(q["name"] for q in spec["layers"]))
                self.assertTrue(all(el.get("font-size") == "16" for el in tagged(root, "lnt")))
                for tag in ("ll", "lc"):
                    self.assertEqual(len({(box(el)[0], box(el)[2]) for el in tagged(root, tag)}), 1)
                for side in ("left_rail", "right_rail"):
                    self.assertIn("".join(spec[side]["items"]), "".join(content(root, "srit")))
                if width == 556:
                    self.assertIn("引擎层", content(root, "lnt"))
                    self.assertIn("ERP", content(root, "mt"))
                    self.assertIn("结算明细", content(root, "mt"))
                    members = [m for g in spec["layers"][1]["groups"] for m in g["modules"]]
                    self.assertEqual(content(root, "gmt"), members)
                if width == 1160:
                    self.assertEqual(len(tagged(root, "lnt")), len(spec["layers"]))

    def test_dense_subtitles_and_distinct_sizes_survive_slot_pressure(self):
        for count in (6, 7):
            layers = [{"name": "业务服务层", "subtitle": f"第{i}组", "icon": "server",
                       "modules": [{"title": "计量复核", "detail": "每日一次"}, "报表提交"]}
                      for i in range(count)]
            spec = {"canvas_width": 780, "layers": layers}
            normal, h = self.render(spec)
            squeezed, tight_h = self.render(dict(spec, _max_height=h - 24))
            self.assertLessEqual(tight_h, h - 24)
            for tag, size in (("lnt", "15"), ("lns", "13.5"), ("mt", "15"), ("md", "14")):
                self.assertEqual(content(normal, tag), content(squeezed, tag))
                self.assertEqual({e.get("font-size") for e in tagged(squeezed, tag)}, {size})
            self.assertEqual(content(squeezed, "lns"), [q["subtitle"] for q in layers])
            self.assertEqual(content(squeezed, "md"), ["每日一次"] * count)

    def test_group_fields_explicit_breaks_and_quantities_are_verbatim(self):
        groups = [{"title": "月度\n更新", "modules": [{"title": "销售", "detail": "目标 12.5%"}, "回款"]},
                  {"title": "年度复核", "modules": ["预算", {"title": "支出", "detail": "计入 20 万元"}]}]
        layers = [{"name": "进度\n更新", "groups": groups}, {"name": "季度汇总", "modules": ["反馈", "确认"]}]
        root, _ = self.render({"canvas_width": 1100, "layers": layers})
        self.assertEqual(content(root, "lnt"), ["进度", "更新", "季度汇总"])
        self.assertEqual(content(root, "lgt"), ["月度", "更新", "年度复核"])
        self.assertEqual(content(root, "md"), ["目标 12.5%", "计入 20 万元"])
        self.assertEqual(content(root, "gmt"), ["销售", "回款", "预算", "支出"])

    def test_dense_side_rails_can_reclaim_padding_at_fixed_font_size(self):
        left = {"title": "访问权限", "items": [f"级别{i}" for i in range(7)]}
        right = {"title": "通知范围", "items": [f"部门{i}" for i in range(8)]}
        spec = example(canvas_width=1024, left_rail=left, right_rail=right)
        natural, h = self.render(spec)
        fitted, fitted_h = self.render(dict(spec, _max_height=320))
        self.assertGreater(h, 320)
        self.assertLessEqual(fitted_h, 320)
        for tag in ("srht", "srit", "lns", "lnt", "mt", "gmt"):
            self.assertEqual([(e.text, e.get("font-size")) for e in tagged(fitted, tag)],
                             [(e.text, e.get("font-size")) for e in tagged(natural, tag)])

    def test_tall_rail_sets_canvas_floor_without_erasing_items(self):
        rail = {"title": "监督范围", "items": [f"第{i}项" for i in range(8)]}
        layers = [{"name": "申请", "modules": ["起草"]}, {"name": "核验", "modules": ["归档"]}]
        root, height = self.render({"canvas_width": 580, "layers": layers, "right_rail": rail, "_max_height": 190})
        self.assertGreater(height, 190)
        self.assertEqual(content(root, "srit"), rail["items"])
        self.assertAlmostEqual(box(tagged(root, "sr")[0])[3], box(tagged(root, "lc")[-1])[3], delta=.1)

    def test_no_clipping_or_ambiguous_input_fallback(self):
        for changes, message in [
            ({"name": "显式\n三行\n拒绝"}, "name"),
            ({"name": "HTTP" * 36}, "name"),
            ({"modules": ["负载" + str(i) for i in range(18)]}, "insufficient width"),
            ({"groups": [{"title": "并列"}]}, "modules or groups"),
            ({"modules": "条目"}, "modules"),
            ({"modules": [{"detail": "缺少标题"}]}, "title"),
        ]:
            with self.subTest(changes=changes):
                spec = example(canvas_width=540)
                spec["layers"][0].update(changes)
                with self.assertRaisesRegex(TemplateInputError, message):
                    architecture_frame_svg(spec, diagram_colors())


if __name__ == "__main__":
    unittest.main()
