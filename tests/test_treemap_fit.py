"""Inspect visible hierarchy, proportional areas and text containment in the final SVG."""
from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "skill-src/how-to-report/scripts"), str(PROJECT / "skill-src/shared/scripts")]
import presentation_chart_assets as charts  # noqa: E402
from presentation_library import resolve_profile_tokens  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template  # noqa: E402


class TreemapFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = resolve_profile_tokens(charts.chart_story("bar"), None)
        _, _, tokens = load_template(DEFAULT_TEMPLATE, profile)
        cls.renderer = SceneRenderer({}, tokens, None, None, None, {})

    def render(self, data, w, h):
        return charts.render_chart_asset(
            self.renderer, {"id": "area", "type": "chart", "asset": "chart.treemap", "data": data, "frame": [3, 5, w, h]}
        )

    def assert_geometry(self, data, w, h):
        root = self.render(data, w, h)
        from text_measure import measure_text

        rects = [tuple(float(r.attrib[k]) for k in ("x", "y", "width", "height")) for r in root.findall("{*}rect")]
        self.assertEqual(len(rects), len(data["paths"]))
        owned = [[] for _ in rects]
        for node in root.findall("{*}text"):
            xc, y, size = (float(node.attrib[k]) for k in ("x", "y", "font-size"))
            self.assertGreaterEqual(size, 12)
            radius = measure_text(node.text, size=size, family=node.attrib["font-family"]) / 2
            owners = [i for i, (a, b, rw, rh) in enumerate(rects)
                      if a < xc-radius and xc+radius < a+rw and b < y-size and y+.3*size < b+rh]
            self.assertEqual(len(owners), 1, node.text)
            lines = owned[owners[0]]
            if lines:
                self.assertGreater(y - lines[-1][0], 1.3 * size)
            lines.append((y, node.text))

        def compact(text):
            return "".join(text.split())

        shares = {compact(" › ".join(path)): v/sum(data["values"]) for path, v in zip(data["paths"], data["values"])}
        for (_, _, rw, rh), lines in zip(rects, owned):
            key = compact("".join(text for _, text in lines))
            self.assertIn(key, shares)
            self.assertAlmostEqual(rw*rh/(w*h), shares.pop(key), places=8)
        self.assertFalse(shares)
        return owned

    def test_interleaved_parents_and_complete_cjk_in_shallow_chart(self):
        data = {"paths": [[region, "服务渠道持续增长的区域" + label] for region, label in
                          zip(["甲区", "乙区", "甲区", "乙区"], "子丑寅卯")], "values": [48, 30, 63, 9]}
        lines = self.assert_geometry(data, 960, 230)
        self.assertGreater(max(map(len, lines)), 1)

    def test_four_levels_and_repeated_leaf_names_preserve_relative_areas(self):
        data = {"paths": [["华东", "甲", "Q1", "线上"], ["华南", "乙", "Q1", "线上"], ["华东", "甲", "Q2", "线下"]],
                "values": [3.5e-11, 7.1e-11, 1.7e-11]}
        self.assert_geometry(data, 785, 390)
        self.assert_geometry(data, 456, 548)

    def test_impossibly_small_leaf_is_not_silently_dropped(self):
        data = {"paths": [["总量", "极小份额"], ["总量", "其他"]], "values": [1, 9999]}
        with self.assertRaisesRegex(TemplateInputError, "cannot fit"):
            self.render(data, 780, 390)

    def test_overflowing_total_cannot_emit_partial_rectangles(self):
        with self.assertRaisesRegex(TemplateInputError, "numeric range"):
            self.render({"paths": [["一"], ["二"]], "values": [1e308, 1e308]}, 780, 390)
