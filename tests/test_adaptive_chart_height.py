"""Measured FT-chart height recovery must preserve explicit constraints, content and build parity."""
import hashlib
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]

from presentation_compiler import build_project
from presentation_layout import LayoutError, lower_layout_page
from presentation_library import profile_identity, resolve_profile_tokens
from presentation_measurement import measure_document
from presentation_preflight import preflight_document
from presentation_ui_blocks import expand_ui_blocks_in_page
from report_ppt import DEFAULT_TEMPLATE, load_template


def chart(name, **options):
    return dict(id=name, block="ft_chart", asset="chart.column", data={
        "categories": ["甲", "乙", "丙"], "series": [{"name": "服务", "values": [14, 38, 26]}]}, **options)


def sample(*blocks):
    return {"id": "flow", "kind": "layout", "intent": "analysis", "blocks": list(blocks), "padding": 0, "gap": 0}


def document(page):
    return {"schema_version": "0.1", "project_id": "height", "revision": 1,
            "brief": {"design_profile": profile_identity()}, "facts": {}, "sources": [], "pages": [page]}


def chart_study():
    return document({"id": "example", "kind": "layout", "intent": "analysis", "blocks": [
        {"id": "head", "block": "slide_header", "title": "服务数据", "takeaway": "核对服务记录"},
        {"id": "pair", "block": "stack", "items": [
            chart("first", heading="服务记录", focus_role="context"),
            chart("second", focus_role="focal")]},
        {"id": "foot", "block": "source_footer", "text": "来源：测试台账"}]})


class AdaptiveChartHeightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(DEFAULT_TEMPLATE, resolve_profile_tokens(chart_study(), None))

    def layout(self, authored, height, **options):
        expanded, _ = expand_ui_blocks_in_page(authored, tokens=self.tokens)
        previous = deepcopy(expanded)
        scene, report = lower_layout_page(expanded, {}, (1280, height), self.tokens,
                                          authored_page=authored, **options)
        self.assertEqual(expanded, previous)
        frames = {el["id"]: el["frame"] for el in scene["elements"] if el["type"] == "chart"}
        if "adaptive_chart_height" in report:
            fit = report["adaptive_chart_height"]
            self.assertEqual(fit["floor_px"], 140)
            self.assertGreater(fit["overflow_px"], .01)
            projected = fit["charts"]
            nodes = {n["id"]: n for n in report["nodes"]}
            self.assertAlmostEqual(sum(x["preferred_height_px"] - x["assigned_height_px"] for x in projected),
                                   fit["overflow_px"], places=5)
            for item in projected:
                self.assertGreaterEqual(item["assigned_height_px"], 140)
                self.assertLessEqual(item["assigned_height_px"], item["preferred_height_px"])
                self.assertEqual(nodes[item["id"]]["minimum_height"], 140)
                self.assertAlmostEqual(frames[item["id"]][3], item["assigned_height_px"], places=5)
        return frames, report

    def test_default_ratio_only_when_measured_root_needs_height(self):
        src = sample(chart("first"))
        plain, report = self.layout(src, 720)
        self.assertNotIn("adaptive_chart_height", report)
        height = plain["first"][3]
        near, edge = self.layout(src, height - .005)
        self.assertEqual(near, plain)  # preserve the existing 0.01 px tolerance
        self.assertNotIn("adaptive_chart_height", edge)
        frames, minimum = self.layout(src, 140)
        self.assertEqual(frames["first"][3], 140)
        diagnostic = minimum["adaptive_chart_height"]["initial_diagnostic"]
        self.assertEqual((diagnostic["axis"], diagnostic["path"], diagnostic["code"]),
                         ("y", "layout", "layout_overflow"))
        with self.assertRaises(LayoutError) as cm:
            self.layout(src, 139.999)
        self.assertAlmostEqual(cm.exception.diagnostic["required"], height, places=5)

    def test_equally_shared_relative_shrink_and_freezing_at_lower_bound(self):
        src = sample(chart("a"), chart("b", heading="服务明细"))
        plain, report = self.layout(src, 1000)
        self.assertNotIn("adaptive_chart_height", report)
        chrome = plain["b--chart"][1] - plain["a"][3]
        for budget in (300, 284, 280):
            with self.subTest(budget=budget):
                frames, _ = self.layout(src, budget + chrome)
                a, b = frames["a"][3], frames["b--chart"][3]
                self.assertAlmostEqual(a + b, budget, places=5)
                if budget > 284:
                    self.assertGreater(b, 140)
                    self.assertAlmostEqual(a / plain["a"][3], b / plain["b--chart"][3], places=6)
                else:
                    self.assertEqual(b, 140)
        with self.assertRaises(LayoutError):
            self.layout(src, chrome + 279.99)

    def test_nested_stack_distributes_across_all_charts_in_one_pass(self):
        src = sample({"id": "pair", "block": "stack", "gap": 0, "items": [chart("a"), chart("b")]}, chart("c"))
        frames, trace = self.layout(src, 440)
        self.assertEqual(len(trace["adaptive_chart_height"]["charts"]), 3)
        self.assertEqual([frames[name][3] for name in "abc"], [140, 140, 160])
        self.assertEqual([frames[name][1] for name in "abc"], [0, 140, 280])

    def test_mixed_explicit_and_automatic_sizes_and_disambiguated_inner_ids(self):
        for spec, expected in (({"height": 300}, 300), ({"aspect_ratio": 4}, 320)):
            with self.subTest(spec=spec):
                src = sample(chart("locked", **spec),
                             dict(chart("auto--inner", focus_role="context"), block="ui.ft_chart"))
                frames, report = self.layout(src, 510)
                self.assertEqual(frames["locked"][3], expected)
                self.assertEqual(len(frames), 2)
                applied, = report["adaptive_chart_height"]["charts"]
                self.assertEqual(applied["block_id"], "auto--inner")
                self.assertEqual(applied["id"], "auto--inner--inner")
                self.assertAlmostEqual(applied["assigned_height_px"], 510 - 24 - expected)

    def test_raw_layout_ui_layout_and_forged_metadata_do_not_enable_projection(self):
        for lock in ({"aspect_ratio": 2.55}, {"height": 320}, {"margin": 1},
                     {"min_height": 180}, {"_slot_height": 320}, {"max_height": 340}):
            with self.subTest(lock=lock), self.assertRaises(LayoutError):
                self.layout(sample(chart("locked", **lock)), 210)
        source = sample(chart("raw", metadata={"ui_block_id": "ft_chart", "automatic_chart_height": True}))
        expanded, _ = expand_ui_blocks_in_page(source, tokens=self.tokens)
        raw = json.loads(json.dumps(expanded))
        for provenance in (None, raw, dict(source, id="other")):
            with self.subTest(items=provenance), self.assertRaises(LayoutError):
                lower_layout_page(raw, {}, (1280, 180), self.tokens, authored_page=provenance)
        declared = {"id": "flow", "kind": "layout", "layout_version": "0.1",
                    "layout": {"id": "regular", "type": "column", "children": [dict(chart("raw"), type="ui_block")]}}
        with self.assertRaises(LayoutError):
            self.layout(declared, 180)
        with self.assertRaises(LayoutError):
            self.layout(source, 720, bounds=[0, 0, 1280, 230])

    def test_no_sum_of_parallel_tracks_or_reinterpretation_of_child_errors(self):
        for branch in ("split", "stack"):
            items = [chart("first"), chart("second")]
            group: dict[str, object] = {"id": "pair", "block": branch, "items": items}
            if branch == "stack":
                group["height"] = 350
            with self.subTest(branch=branch), self.assertRaises(LayoutError) as cm:
                self.layout(sample(group), 185 if branch == "split" else 720)
            expected = "layout" if branch == "split" else "layout.children[0]"
            self.assertEqual(cm.exception.diagnostic["path"], expected)

    def test_content_change_remeasures_the_same_author_instead_of_persisting_sizes(self):
        doc = chart_study()
        first = preflight_document(doc)["pages"][0]
        first_chart = doc["pages"][0]["blocks"][1]["items"][0]
        original = first_chart.pop("heading")
        shorter = preflight_document(doc)["pages"][0]
        self.assertTrue(shorter["valid"], shorter.get("error"))
        self.assertNotIn("adaptive_chart_height", shorter["layout"])
        self.assertNotIn("height", first_chart)
        first_chart["heading"] = original
        self.assertEqual(preflight_document(doc)["pages"][0]["layout"], first["layout"])

    def test_author_roundtrip_measures_and_builds_identically_with_legacy_replay_preserved(self):
        doc = chart_study()
        initial = deepcopy(doc)
        old = preflight_document(doc, geometry_policy="legacy-replay")["pages"][0]
        self.assertFalse(old["valid"])
        self.assertEqual(old["diagnostic"]["code"], "layout_overflow")
        pre = preflight_document(doc, page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())["pages"][0]
        self.assertTrue(pre["valid"], pre.get("error"))
        report = pre["layout"]
        fit = report["adaptive_chart_height"]
        self.assertEqual(len(fit["charts"]), 2)
        self.assertEqual(fit["initial_diagnostic"]["overflow_px"], old["diagnostic"]["overflow_px"])
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder) / "input.json", Path(folder) / "built"
            source.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            measured = measure_document(source)["pages"][0]
            self.assertTrue(measured["valid"], measured.get("error"))
            self.assertEqual(measured["layout"], report)
            build_project(source, out, geometry_policy="computed")
            path, = (out / "layout").glob("*.report.json")
            actual = json.loads(path.read_text(encoding="utf-8"))["report"]
            self.assertEqual(actual, report)
            svg, = (out / "svg_output").glob("*.svg")
            # The compiler fingerprints Unicode SVG before platform text-file newline conversion.
            self.assertEqual(hashlib.sha256(svg.read_text(encoding="utf-8").encode()).hexdigest(), pre["measurement"])
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), initial)
        self.assertEqual(doc, initial)


if __name__ == "__main__":
    unittest.main()
