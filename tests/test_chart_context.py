"""Embedded FT notes are visible, measured and preserved. Metadata is not a disclosure grant."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "shared/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report/scripts"))

from presentation_auto_layout import (
    AutoLayoutError,
    _failure,
    _missing,
    solve_auto_layout,
)
from presentation_chart_assets import (
    chart_story,
    instantiate_chart_asset,
    render_chart_asset,
)
from presentation_chart_context import context_locations
from presentation_compiler import build_project
from presentation_layout import LayoutError, lower_layout_page
from presentation_library import profile_identity, resolve_profile_tokens
from presentation_preflight import preflight_document
from presentation_svg import SceneRenderer
from presentation_ui_blocks import expand_ui_blocks_in_page
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template


def _data():
    return {"categories": ["甲区", "乙区"], "series": [{"name": "已核记录", "values": [14, 26]}]}


def _chart(name, note="", **kwargs):
    block = {"id": name, "block": "ft_chart", "asset": "chart.column", "data": _data(), **kwargs}
    if note:
        block["options"] = {"note": note}
    return block


def _document(*blocks):
    return {"schema_version": "0.1", "project_id": "context", "revision": 1,
            "brief": {"design_profile": profile_identity()}, "facts": {}, "sources": [],
            "pages": [{"id": "flow", "kind": "layout", "intent": "analysis", "blocks": list(blocks)}]}


def _observe(svg, **_):
    root = ET.fromstring(svg)
    labels = ["".join(el.itertext()) for el in root.iter() if el.tag.endswith("}text")]
    return {"labels": labels, "hash": hashlib.sha256(svg.encode()).hexdigest()}


class ChartContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(DEFAULT_TEMPLATE, resolve_profile_tokens(_document(_chart("a")), None))
        cls.renderer = SceneRenderer({}, cls.tokens, None, None, None, {})

    def check(self, doc):
        original = deepcopy(doc)
        page = preflight_document(doc, page_observer=_observe)["pages"][0]
        self.assertTrue(page["valid"], page.get("error"))
        self.assertEqual(original, doc)
        return page

    def test_registered_chart_leaf_and_standalone_own_exactly_one_note(self):
        note = "未含跨期冲销"
        opts = {"title": "入账记录", "note": note}
        data = dict(_data(), unit="万元", scope="复核台账", period="2026年")
        doc = chart_story("column", data, opts)
        report = self.check(doc)
        self.assertEqual("".join(report["measurement"]["labels"]).count(note), 1)
        self.assertNotIn("chart_context_unconfirmed", {w["code"] for w in report["warnings"]})
        self.assertEqual(set(report["occupancy"]["charts"][0]["context_text"].values()), {"page_caption"})
        self.assertEqual(opts["note"], note)
        chart, caption = doc["pages"][0]["layout"]["children"][1:]
        chart["element"] = instantiate_chart_asset("column", data, {"note": note})
        caption["element"]["text"] = "来源：台账"
        inner = self.check(doc)
        self.assertEqual(inner["measurement"]["labels"].count(note), 1)
        self.assertNotIn("复核台账", "".join(inner["measurement"]["labels"]))

    def test_context_references_are_local_and_do_not_disclose_values(self):
        a = _chart("left", "金额（万元）")
        b = _chart("right", "当期口径")
        a["data"].update(unit="元", scope="区域台账内码")
        b["data"].update(unit="万元", scope="当期口径", period="十二月")
        footer = {"id": "foot", "block": "source_footer", "text": "来源：十二月复核台账"}
        doc = _document({"id": "pair", "block": "split", "items": [a, b]}, footer)
        result = self.check(doc)
        alerts = [w for w in result["warnings"] if w["code"] == "chart_context_unconfirmed"]
        self.assertEqual({w["object_ids"][0]: w["observation"]["fields"] for w in alerts},
                         {"left": ["data.unit", "data.scope"], "right": ["data.unit"]})
        self.assertNotIn("区域台账内码", json.dumps(alerts, ensure_ascii=False))
        self.assertNotIn("区域台账内码", "".join(result["measurement"]["labels"]))

    def test_hidden_text_and_adjacent_charts_cannot_supply_mandatory_context(self):
        svg = ET.fromstring("""<svg><g id="chart">
            <text style="opacity:0.00">万元</text><text visibility="hidden">已核</text>
            <text><tspan display="none">上年</tspan><tspan>今年</tspan></text></g>
            <g id="other"><text>万元</text></g></svg>""")
        data = {"chart": {"unit": "万元", "period": "上年", "scope": "已核"}}
        self.assertEqual(set(context_locations(svg, data)["chart"].values()), {"not_found"})
        self.assertEqual(set(context_locations(None, data)["chart"].values()), {"not_measured"})

    def test_bare_category_label_error_is_capacity_only_during_layout(self):
        for stage, label in [("input", "invalid_contract"), ("render_validation", "chart_label_capacity")]:
            trial = {}
            _failure(trial, "category label count exceeds chart capacity", stage)
            self.assertEqual(trial["code"], label)

    def test_wrapping_and_symbol_scale_preserve_explicit_formula_and_axes(self):
        base = {"id": "plot", "type": "chart", "asset": "chart.gridplot", "frame": [3, 5, 357, 365],
                "data": {"categories": ["东区", "西区"], "series": [{"name": "登记", "values": [2.5, 1.75]}],
                         "unit": "千美元", "formulas": [{"op": "sum", "label": "合计"}]},
                "options": {"symbol_unit": .25, "title": "区域记录", "x_label": "分区", "y_label": "记录量",
                            "note": "只含当期已复核记录\n上期冲销另列"}}
        initial = deepcopy(base)
        root = render_chart_asset(self.renderer, base)
        self.assertEqual(base, initial)
        all_text = [e for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "text"]
        labels = [e.text for e in all_text]
        self.assertTrue({"每个标记代表 0.25 千美元", "区域记录", "分区", "记录量"}.issubset(labels))
        self.assertTrue(any(s.startswith("合计") for s in labels))
        self.assertEqual(labels[-2:], ["只含当期已复核记录", "上期冲销另列"])
        self.assertGreater(min(float(n.get("y")) - float(n.get("font-size")) for n in all_text[-2:]),
                           max(float(n.get("y")) + .3 * float(n.get("font-size")) for n in all_text[:-2]))

    def test_note_measurement_rejects_short_core_and_unbreakable_text(self):
        raw = {"id": "plot", "type": "chart", "asset": "chart.column", "data": _data()}
        for note, h in [("核对范围", 140), ("W" * 59, 500)]:
            with self.subTest(note=note), self.assertRaisesRegex(TemplateInputError, "chart options.note exceeds"):
                render_chart_asset(self.renderer, dict(raw, frame=[0, 0, 320, h], options={"note": note}))

    def test_annotated_figure_has_one_note_and_no_sibling_substitution(self):
        note = "未含本月未核台账"
        fig = {"id": "fig", "block": "annotated_figure", "figure": instantiate_chart_asset(
            "column", _data(), {"note": note}), "annotations": ["复核待确认"]}
        doc = _document(fig)
        self.assertEqual(self.check(doc)["measurement"]["labels"].count(note), 1)
        gaps = _missing(fig, [("a", "甲区乙区复核待确认")])
        self.assertIn("fig.figure.options.note", gaps)

    def test_projection_protects_note_cost_in_addition_to_chart_core(self):
        source = _document(_chart("noted", "仅含已签收账目"), _chart("plain"))["pages"][0]
        source.update(padding=0, gap=0)
        layout, _ = expand_ui_blocks_in_page(source, tokens=self.tokens)

        def run(height):
            return lower_layout_page(layout, {}, (1280, height), self.tokens, authored_page=source)[1]
        result = run(340)
        fitted, other = result["adaptive_chart_height"]["charts"]
        self.assertGreater(fitted["note_height_px"], 0)
        self.assertEqual(fitted["minimum_height_px"], 140 + fitted["note_height_px"])
        self.assertNotIn("note_height_px", other)
        threshold = 280 + fitted["note_height_px"]
        smallest = run(threshold)["adaptive_chart_height"]["charts"]
        self.assertEqual([item["assigned_height_px"] for item in smallest], [threshold - 140, 140])
        with self.assertRaises(LayoutError):
            run(threshold - 1)

    def test_bound_note_is_remeasured_and_preflight_matches_computed_build(self):
        pair = {"id": "combo", "block": "auto_layout", "items": [
            _chart("left", "{{fact:note}}", focus_role="context"), _chart("right", focus_role="focal")]}
        doc = _document(pair)
        doc["facts"] = {"note": {"value": "核对三季度入账数"}}
        doc["brief"]["fact_binding_policy"] = "strict"
        original = deepcopy(doc)
        author, report = solve_auto_layout(doc)
        self.assertEqual(doc, original)
        self.assertEqual(author["pages"][0]["blocks"][0]["items"][0]["options"]["note"], "{{fact:note}}")
        first = self.check(author)
        self.assertIn("核对三季度入账数", first["measurement"]["labels"])
        self.assertEqual(first["measurement"]["hash"], report["pages"][0]["metrics"]["svg_sha256"])
        with tempfile.TemporaryDirectory() as temp:
            project, out = Path(temp) / "input.json", Path(temp) / "built"
            project.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            build_project(project, out, geometry_policy="computed")
            svg, = (out / "svg_output").glob("*.svg")
            self.assertEqual(hashlib.sha256(svg.read_text(encoding="utf-8").encode()).hexdigest(),
                             first["measurement"]["hash"])
        doc["facts"]["note"]["value"] = "核对四季度入账数"
        updated, changed = solve_auto_layout(doc, prior=report)
        self.assertIn("核对四季度入账数", self.check(updated)["measurement"]["labels"])
        self.assertNotEqual(first["measurement"]["hash"], changed["pages"][0]["metrics"]["svg_sha256"])

    def test_budget_cannot_be_met_by_dropping_notes(self):
        pair = {"id": "combo", "block": "auto_layout", "items": [
            _chart("left", "收款核对" * 15, focus_role="context"), _chart("right", "到款核对" * 15, focus_role="focal")]}
        doc = _document(pair)
        header = {"id": "head", "block": "slide_header", "title": "入账检查", "takeaway": "对账记录" * 19}
        doc["pages"][0]["blocks"].insert(0, header)
        with self.assertRaises(AutoLayoutError) as err:
            solve_auto_layout(doc)
        page = err.exception.report["pages"][0]
        self.assertGreater(page["copy_floor"]["minimum_excess"], 0)
        self.assertIn("copy_budget", page["failures"])


if __name__ == "__main__":
    unittest.main()
