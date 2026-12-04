"""Independent arithmetic oracles for real flow and conservative paint reports."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))

from report_ppt import load_template
from presentation_layout import lower_layout_page, LayoutError
from presentation_measurement import measure_document, measure_svg, _flow_report, _FontSession, _paint_candidates


def shape(identifier, width, height, **extra):
    return {"id": identifier, "type": "leaf", "width": width, "height": height,
            "element": {"type": "shape", "shape": "rect", "fill": "primary"}, **extra}


def page(tree):
    return {"id": "probe", "kind": "layout", "layout_version": "0.1", "job": "Synthetic measurement probe", "layout": tree}


def document(tree):
    return {"schema_version": "0.1", "project_id": "measurement-probe", "revision": 1,
            "brief": {}, "sources": [], "facts": {}, "pages": [page(tree)]}


class MeasurementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template()

    def solve(self, tree, canvas=(500, 500)):
        authored = page(tree)
        scene, layout = lower_layout_page(authored, {}, canvas, self.tokens)
        return scene, _flow_report(authored, layout, canvas)

    def test_flow_margin_arithmetic_oracle(self):
        # Independently calculated: row=(108+8+158+24, 88+24);
        # column=(158+24, 88+8+48+24). Adjacent margins do not collapse.
        for kind, expected in (("row", [298, 112]), ("column", [182, 168])):
            with self.subTest(kind=kind):
                tree = {"id": "root", "type": kind, "padding": 12, "gap": 8, "align": "start",
                        "children": [shape("a", 100, 80, margin=4), shape("b", 150, 40, margin=4)]}
                original = copy.deepcopy(tree)
                scene, report = self.solve(tree)
                self.assertEqual(expected, report["required"])
                self.assertEqual([500-v for v in expected], report["slack"])
                self.assertEqual([16, 16, 100, 80], scene["elements"][0]["frame"])
                self.assertEqual([132, 16, 150, 40] if kind == "row" else [16, 112, 150, 40],
                                 scene["elements"][1]["frame"])
                self.assertEqual(tree, original)

    def test_grid_and_root_margin_reserve_actual_space(self):
        tree = {"id": "root", "type": "grid", "columns": [{"fr": 1}, {"fr": 1}], "gap": 10,
                "margin": [10, 20, 30, 40], "children": [shape("a", 100, 80, margin=4), shape("b", 100, 80, margin=8)]}
        scene, report = self.solve(tree)
        self.assertEqual([10, 20, 460, 440], report["nodes"][0]["frame"])
        self.assertEqual([0, 0, 500, 500], report["nodes"][0]["outer_frame"])
        self.assertEqual([14, 24, 100, 80], scene["elements"][0]["frame"])
        self.assertEqual(8, report["nodes"][2]["margin"][0])

    def test_margin_participates_in_grow_and_overflow(self):
        tree = {"id": "root", "type": "row", "align": "start",
                "children": [shape("a", 100, 80, margin=4, grow=1), shape("b", 100, 40, margin=4, grow=1)]}
        scene, _ = self.solve(tree, (300, 200))
        self.assertEqual(142, scene["elements"][0]["frame"][2])
        with self.assertRaises(LayoutError) as raised:
            self.solve(tree, (200, 200))
        self.assertEqual(216, raised.exception.diagnostic["required"])
        self.assertEqual(16, raised.exception.diagnostic["overflow_px"])

    def test_invalid_margin_and_absolute_position_rejected(self):
        for value in (-1, [1, 2], True, float("inf")):
            with self.subTest(value=value), self.assertRaises(LayoutError):
                self.solve({"id": "root", "type": "column", "children": [shape("a", 50, 40, margin=value)]})
        with self.assertRaises(LayoutError):
            self.solve({"id": "root", "type": "overlay", "x": 10, "children": [shape("a", 50, 40)]})

    def test_overlay_orders_intact_subtrees_independently_of_measurement(self):
        children = [{"id": "front", "type": "column", "margin": 4, "surface": {"fill": "primary"},
                     "align_self": "end", "justify_self": "end", "children": [shape("badge", 50, 20)]},
                    shape("back", 100, 80)]
        tree = {"id": "root", "type": "overlay", "padding": 10, "align": "center", "justify": "center",
                "paint_order": ["back", "front"], "children": children}
        scene, report = self.solve(tree, (200, 150))
        default, other = self.solve({k: v for k, v in tree.items() if k != "paint_order"}, (200, 150))
        frames = lambda r: [(n["id"], n["frame"]) for n in r["nodes"]]
        self.assertEqual(frames(report), frames(other))
        self.assertEqual(report["nodes"][0]["child_order"], ["front", "back"])
        self.assertEqual(report["nodes"][0]["paint_order"], ["back", "front"])
        self.assertEqual(report["required"], [120, 100])
        self.assertEqual([e["id"] for e in default["elements"]], ["front--surface", "badge", "back"])
        self.assertEqual([e["id"] for e in scene["elements"]], ["back", "front--surface", "badge"])
        self.assertEqual(scene["elements"][0]["frame"], [50, 35, 100, 80])
        self.assertEqual(scene["elements"][2]["frame"], [136, 116, 50, 20])
        for order in (["front"], ["back", "back"], ["badge", "front"], None, [[], "front"]):
            with self.subTest(order=order), self.assertRaisesRegex(LayoutError, "every direct child ID"):
                self.solve({**tree, "paint_order": order})

    def test_overlay_capacity_and_occlusion_follow_actual_paint(self):
        text = {"id": "caption", "type": "leaf", "width": 160,
                "element": {"type": "text", "text": "Review", "role": "body"}}
        cover = shape("cover", 240, 120)
        tree = {"id": "root", "type": "overlay", "align": "center", "justify": "center",
                "children": [text, cover]}
        for order, expected in [(["caption", "cover"], "fully_occluded_by_known_opaque_rectangles"),
                                (["cover", "caption"], "no_later_paint_overlap")]:
            result = measure_document(document({**tree, "paint_order": order}))
            item, = result["pages"][0]["measurement"]["layers"]["text_occlusion"]
            self.assertEqual((item["text_id"], item["status"]), ("caption", expected))
        with self.assertRaises(LayoutError) as raised:
            self.solve(tree, (280, 100))
        self.assertEqual(raised.exception.diagnostic["required"], 120)
        self.assertEqual(raised.exception.diagnostic["axis"], "y")

    def test_margin_indefinite_shape_keeps_normal_stretch(self):
        floating = {"id": "a", "type": "leaf", "width": 100, "margin": 4,
                    "element": {"type": "shape", "shape": "rect", "fill": "primary"}}
        for kind in ("row", "grid"):
            with self.subTest(kind=kind):
                tree = {"id": "root", "type": kind, "children": [floating, shape("b", 100, 80)]}
                if kind == "grid":
                    tree["columns"] = [150, 150]
                scene, _ = self.solve(tree)
                self.assertEqual(72 if kind == "grid" else 492, scene["elements"][0]["frame"][3])
        tree = {"id": "root", "type": "column", "children": [{**floating, "grow": 1}]}
        scene, _ = self.solve(tree)
        self.assertEqual([4, 4, 100, 492], scene["elements"][0]["frame"])

    def test_spanned_margin_tracks_and_shrink_keep_content_and_ids(self):
        tree = {"id": "root", "type": "grid", "columns": [100, 100, 100], "column_gap": 10,
                "children": [shape("a", 190, 80, margin=10, column_span=2), shape("b", 100, 40)]}
        scene, report = self.solve(tree)
        self.assertEqual([10, 10, 190, 80], scene["elements"][0]["frame"])
        self.assertEqual({"row": 0, "column": 0, "column_span": 2, "allocated_width": 210},
                         report["nodes"][1]["grid_cell"])
        tree = {"id": "root", "type": "row", "align": "start", "children": [
            shape("a", 100, 80, margin=4, shrink=1, min_width=60),
            shape("b", 100, 40, margin=4, shrink=1, min_width=60)]}
        scene, _ = self.solve(tree, (176, 200))
        self.assertEqual([4, 4, 80, 80], scene["elements"][0]["frame"])
        self.assertEqual([92, 4, 80, 40], scene["elements"][1]["frame"])
        with self.assertRaises(LayoutError) as error:
            self.solve(tree, (100, 200))
        self.assertNotIn("--margin", error.exception.diagnostic["node_id"])

    def test_margin_keeps_sequence_ids_and_author_paths(self):
        tree = {"id": "root", "type": "row", "align": "start", "connect": "sequence", "gap": 8,
                "children": [shape("a", 100, 80, margin=4), shape("a--margin", 100, 40, margin=4)]}
        scene, report = self.solve(tree)
        connector = next(item for item in scene["elements"] if item["type"] == "connector")
        self.assertEqual(("a", "a--margin"), (connector["from"], connector["to"]))
        self.assertEqual("layout.children[0]", report["nodes"][1]["path"])
        self.assertEqual("layout.children[1]", report["nodes"][2]["path"])

    def test_exact_rectangle_union_and_visible_order(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect id="a" x="0" y="0" width="100" height="100" fill="#111111"/><rect id="b" x="50" y="0" width="100" height="100" fill="#222222"/></svg>'
        result = measure_svg(svg, [200, 200])
        self.assertEqual(20000, sum(atom["drawn_area_px2"] for atom in result["atoms"]))
        self.assertEqual(15000, result["paint_footprint"]["exact_opaque_rectangle_union_px2"])
        self.assertEqual([0, 0, 150, 100], result["paint_footprint"]["bounds"])
        self.assertEqual([5000, 10000], [atom["visible_area_px2"] for atom in result["atoms"]])

    def test_master_group_does_not_inflate_content_area(self):
        svg = '<svg><g data-pptx-layer="master"><rect width="500" height="300" fill="#FFFFFF"/></g><rect id="content" width="100" height="100" fill="#111111"/></svg>'
        result = measure_svg(svg, [500, 300])
        self.assertEqual(["content"], [atom["id"] for atom in result["atoms"]])
        self.assertEqual(10000, result["paint_footprint"]["all_drawn_area_px2"])

    def test_text_occlusion_requires_known_opaque_cover_and_respects_order(self):
        text = '<text id="t" x="10" y="30" font-family="Arial" font-size="20">AV</text>'
        cover = '<rect id="cover" x="0" y="0" width="100" height="100" fill="#FFFFFF"/>'
        def analyze(content):
            return measure_svg('<svg xmlns="http://www.w3.org/2000/svg">'+content+'</svg>', [200, 200])
        front, behind = analyze(text+cover), analyze(cover+text)
        self.assertEqual("fully_occluded_by_known_opaque_rectangles", front["text_occlusion"][0]["status"])
        self.assertEqual("no_later_paint_overlap", behind["text_occlusion"][0]["status"])
        self.assertEqual(front["paint_footprint"]["estimated_envelope_union_px2"], behind["paint_footprint"]["estimated_envelope_union_px2"])
        transparent = analyze(text+cover.replace('fill="#FFFFFF"', 'fill="#FFFFFF" opacity="0.5"'))
        self.assertEqual("unknown", transparent["text_occlusion"][0]["status"])
        self.assertIsNone(transparent["paint_footprint"]["all_drawn_area_px2"])
        partial = analyze(text+cover.replace('width="100"', 'width="15"'))
        self.assertEqual("potential_partial_occlusion", partial["text_occlusion"][0]["status"])

    def test_complex_paths_are_unknown_even_if_endpoint_bbox_misses_text(self):
        svg = '<svg><text id="t" x="10" y="30" font-size="20">Hello</text><path id="p" d="M100 100 A100 100 0 1 1 101 101" fill="#FFFFFF"/></svg>'
        result = measure_svg(svg, [300, 300])
        self.assertEqual("unknown", result["text_occlusion"][0]["status"])
        self.assertIn("p", result["paint_footprint"]["unknown_coverage_ids"])

    def test_large_richtext_run_expands_envelope_and_tail_inherits_parent(self):
        svg = '<svg><text id="t" x="10" y="70" font-size="12"><tspan font-size="48">Large<tspan font-weight="700">bold</tspan>tail</tspan></text><rect x="0" y="56" width="400" height="24" fill="#FFFFFF"/></svg>'
        result = measure_svg(svg, [500, 150])
        line = result["text"][0]["lines"][0]
        self.assertEqual([48, 48, 48], [run["font_size"] for run in line["runs"]])
        self.assertGreater(line["envelope"][3], 48)
        self.assertNotEqual("fully_occluded_by_known_opaque_rectangles", result["text_occlusion"][0]["status"])

    def test_stroke_outside_fill_bbox_cannot_certify_no_overlap(self):
        svg = '<svg><text id="t" x="5" y="30" font-size="20">A</text><rect x="80" y="0" width="10" height="40" fill="#FFFFFF" stroke="#000000" stroke-width="160"/></svg>'
        result = measure_svg(svg, [300, 300])
        self.assertEqual("unknown", result["text_occlusion"][0]["status"])
        self.assertIsNone(result["paint_footprint"]["all_drawn_area_px2"])

    def test_source_svg_first_plain_line_is_not_omitted(self):
        svg = '<svg><text id="t" x="5" y="30" font-size="20">First<tspan x="5" dy="30">Second</tspan><tspan x="5" dy="30">Third</tspan></text></svg>'
        result = measure_svg(svg, [300, 300])
        self.assertEqual(["First", "Second", "Third"], [line["text"] for line in result["text"][0]["lines"]])
        self.assertEqual([30, 60, 90], [line["baseline"][1] for line in result["text"][0]["lines"]])
        mixed = '<svg><text id="t" x="5" y="30" font-size="20"><tspan x="5" y="60" font-size="40">Large</tspan>tail</text></svg>'
        result = measure_svg(mixed, [300, 300])
        self.assertEqual([40, 20], [run["font_size"] for run in result["text"][0]["lines"][0]["runs"]])

    def test_optional_shaping_does_not_silently_substitute_italic(self):
        result = _FontSession().shape("AV", "Arial", 20, font_style="italic")
        self.assertEqual("unavailable", result["status"])

    def test_sweep_budget_is_explicit_unknown_not_zero(self):
        atoms = [{"order": n, "bounds": [0, 0, 100, 100]} for n in range(100)]
        _, counters = _paint_candidates(atoms, limit=20)
        self.assertTrue(counters["truncated"])
        self.assertEqual(21, counters["broad_phase_comparisons"])
        sparse = [{"order": n, "bounds": [n*20, 0, 10, 10]} for n in range(1000)]
        _, counters = _paint_candidates(sparse)
        self.assertEqual(0, counters["broad_phase_comparisons"])

        svg = '<svg><text id="t" x="180" y="30" font-size="20">A</text>' + ''.join(
            f'<rect id="r{i}" x="0" y="0" width="100" height="100" fill="#111111"/>' for i in range(10)) + '</svg>'
        with patch("presentation_measurement._paint_candidates", side_effect=lambda values: _paint_candidates(values, limit=5)):
            result = measure_svg(svg, [300, 300])
        self.assertTrue(result["counters"]["truncated"])
        self.assertEqual("unknown", result["text_occlusion"][0]["status"])
        self.assertEqual(10000, result["paint_footprint"]["exact_opaque_rectangle_union_px2"])

    def test_measure_uses_single_normal_lowering_and_render(self):
        from presentation_svg import SceneRenderer
        import presentation_layout
        tree = {"id": "root", "type": "column", "padding": 20, "children": [
            {"id": "copy", "type": "leaf", "width": 180, "element": {"type": "text", "runs": [
                {"text": "中文 English width AVAV "}, {"text": "longer labels longer labels", "weight": 700}]}}]}
        original_render = SceneRenderer.render
        with patch.object(presentation_layout, "lower_layout_page", wraps=lower_layout_page) as lower, \
             patch.object(SceneRenderer, "render", autospec=True, side_effect=original_render) as render:
            report = measure_document(document(tree))
        self.assertTrue(report["valid"], report)
        self.assertEqual(1, lower.call_count)
        self.assertEqual(1, render.call_count)
        measurement = report["pages"][0]["measurement"]
        self.assertGreater(measurement["layers"]["text"][0]["line_count"], 1)
        self.assertIn("measurement", report["pages"][0]["timings_ms"])
        narrow_lines = measurement["layers"]["text"][0]["line_count"]
        tree["children"][0]["width"] = 500
        wide = measure_document(document(tree))
        self.assertTrue(wide["valid"], wide)
        self.assertLess(wide["pages"][0]["measurement"]["layers"]["text"][0]["line_count"], narrow_lines)
        self.assertEqual(measurement["layers"]["text"][0]["resolved_style"]["font_size"],
                         wide["pages"][0]["measurement"]["layers"]["text"][0]["resolved_style"]["font_size"])

    def test_failure_preserves_real_deficit(self):
        report = measure_document(document({"id": "root", "type": "column", "height": 50,
            "children": [shape("a", 100, 80, margin=4)]}))
        self.assertFalse(report["valid"])
        self.assertEqual(88, report["pages"][0]["diagnostic"]["required"])
        self.assertEqual(38, report["pages"][0]["diagnostic"]["overflow_px"])
        self.assertNotIn("measurement", report["pages"][0])

    @unittest.skipUnless(importlib.util.find_spec("uharfbuzz") and sys.platform == "win32", "optional host HarfBuzz/Windows font index")
    def test_real_host_shaping_reports_kerning_and_font_hash(self):
        result = _FontSession().shape("AVATAR", "Arial", 32)
        if result["status"] != "measured":
            self.skipTest(result["reason"])
        self.assertLess(result["kerning_delta_px"], 0)
        self.assertGreater(result["glyph_count"], 0)
        self.assertEqual(64, len(result["fonts"][0]["sha256"]))
        self.assertFalse(result["used_for_layout"])


if __name__ == "__main__":
    unittest.main()
