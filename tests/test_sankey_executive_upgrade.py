"""Regression & Contract Tests for Executive-Grade chart.sankey & VRC SSOT Alignment.

Verifies:
1. Multi-pass barycenter + adjacent-swap crossing minimization reduces tangled 3-stage flows to 0 crossings.
2. Multi-source solid-color + translucent alpha ribbons, semantic tone overrides, stage column headers,
   unit + percentage formatting, zero gradients/bitmaps, >=12px font floor, and SVG quality checker pass.
3. Strict flow conservation default vs opt-in `balance_mode="auto_residual"` synthesizing exact tagged
   loss/inflow residual nodes without faking conservation.
4. Explicit `stage` placement validation & `highlight_categories` focal de-emphasis.
5. Full native PPTX export (`presentation_compiler` + `ppt_runtime`) emitting editable `<a:cubicBezTo>`
   shapes with `<a:alpha>` translucency and zero raster fallbacks.
6. All 12 `presentation_vrc.VISUAL_TASK_ONTOLOGY` preferred_blocks strictly match SSOT `visual-asset-registry.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_chart_assets as charts  # noqa: E402
import presentation_compiler as pcomp  # noqa: E402
import presentation_vrc as vrc  # noqa: E402
from presentation_document import resolve_text, resolve_value  # noqa: E402
from presentation_layout import lower_layout_page  # noqa: E402
from presentation_library import resolve_profile_tokens  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
import ppt_runtime  # noqa: E402
from ppt_runtime import _engine_modules  # noqa: E402
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"


class ExecutiveSankeyUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _, _, cls.tokens = load_template(
            DEFAULT_TEMPLATE,
            resolve_profile_tokens(charts.chart_story("sankey"), None),
        )

    def _render_sankey(self, data: dict, options: dict | None = None):
        author = charts.chart_story("sankey", data, options or {})
        scene, report = lower_layout_page(author["pages"][0], {}, (1280, 720), self.tokens)
        svg, _, _ = SceneRenderer(scene, self.tokens, None, resolve_text, resolve_value, {}).render()
        return ET.fromstring(svg), scene, report

    def test_01_barycenter_and_swap_eliminates_tangled_crossings(self) -> None:
        # Deliberately scrambled node order across 3 stages producing heavy initial crossings
        tangled = {
            "nodes": [
                {"id": "S1", "label": "来源一"},
                {"id": "S2", "label": "来源二"},
                {"id": "S3", "label": "来源三"},
                {"id": "M3", "label": "中枢三"},
                {"id": "M1", "label": "中枢一"},
                {"id": "M2", "label": "中枢二"},
                {"id": "T2", "label": "去向二"},
                {"id": "T3", "label": "去向三"},
                {"id": "T1", "label": "去向一"},
            ],
            "links": [
                {"source": "S1", "target": "M1", "value": 40},
                {"source": "S2", "target": "M2", "value": 35},
                {"source": "S3", "target": "M3", "value": 25},
                {"source": "M1", "target": "T1", "value": 40},
                {"source": "M2", "target": "T2", "value": 35},
                {"source": "M3", "target": "T3", "value": 25},
            ],
        }
        model_sorted = charts.compute_sankey_model(tangled, {"sort_nodes": True})
        self.assertGreater(model_sorted["crossings_before"], 0.0)
        self.assertEqual(model_sorted["crossings_after"], 0.0)
        self.assertEqual(model_sorted["levels"][0], ["S1", "S2", "S3"])
        self.assertEqual(model_sorted["levels"][1], ["M1", "M2", "M3"])
        self.assertEqual(model_sorted["levels"][2], ["T1", "T2", "T3"])

        xml, _, _ = self._render_sankey(tangled, {"sort_nodes": True})
        chart_g = next(g for g in xml.iter(SVG + "g") if g.get("data-sankey-crossings-after") is not None)
        self.assertEqual(float(chart_g.get("data-sankey-crossings-after")), 0.0)

    def test_02_executive_budget_flow_headers_semantics_alpha_and_svg_quality(self) -> None:
        budget_data = {
            "unit": "万元",
            "stage_labels": ["资金来源", "统筹预算池", "业务投放", "执行结果"],
            "nodes": [
                {"id": "capex", "label": "专项资本金", "group": "capex"},
                {"id": "opex", "label": "经营性预算", "group": "opex"},
                {"id": "pool_it", "label": "数字化池"},
                {"id": "pool_mfg", "label": "产线技改池"},
                {"id": "ai_plat", "label": "AI 平台底座"},
                {"id": "erp_up", "label": "ERP 升级"},
                {"id": "auto_line", "label": "智能装配线"},
                {"id": "done", "label": "已验收交付", "tone": "positive"},
                {"id": "wip", "label": "在建推进", "tone": "primary"},
                {"id": "overrun", "label": "变更损耗", "tone": "negative"},
            ],
            "links": [
                {"source": "capex", "target": "pool_it", "value": 180},
                {"source": "capex", "target": "pool_mfg", "value": 320},
                {"source": "opex", "target": "pool_it", "value": 120},
                {"source": "pool_it", "target": "ai_plat", "value": 190},
                {"source": "pool_it", "target": "erp_up", "value": 110},
                {"source": "pool_mfg", "target": "auto_line", "value": 320},
                {"source": "ai_plat", "target": "done", "value": 150},
                {"source": "ai_plat", "target": "wip", "value": 40},
                {"source": "erp_up", "target": "done", "value": 80},
                {"source": "erp_up", "target": "overrun", "value": 30, "tone": "negative"},
                {"source": "auto_line", "target": "done", "value": 240},
                {"source": "auto_line", "target": "wip", "value": 60},
                {"source": "auto_line", "target": "overrun", "value": 20, "tone": "negative"},
            ],
        }
        xml, _, _ = self._render_sankey(
            budget_data,
            {"title": "年度重点资金流向与执行去向", "show_percentages": True, "color_mode": "source"},
        )
        # Zero gradients / zero raster bitmaps
        self.assertFalse(list(xml.iter(SVG + "linearGradient")))
        self.assertFalse(list(xml.iter(SVG + "radialGradient")))
        self.assertFalse(list(xml.iter(SVG + "image")))

        # Every text node satisfies >=12px readable floor & stage headers are present
        texts = [t.text or "" for t in xml.iter(SVG + "text")]
        self.assertTrue(all(float(t.get("font-size")) >= 12.0 for t in xml.iter(SVG + "text")))
        for hdr in budget_data["stage_labels"]:
            self.assertIn(hdr, texts)
        self.assertTrue(any("万元" in t and "%" in t for t in texts))

        # Multiple distinct solid colors & translucent alpha ribbons
        ribbons = [p for p in xml.iter(SVG + "path") if p.get("data-sankey-link")]
        self.assertEqual(len(ribbons), len(budget_data["links"]))
        fills = {p.get("fill") for p in ribbons}
        self.assertGreaterEqual(len(fills), 3, f"Expected multi-color ribbons, got {fills}")
        for p in ribbons:
            op = float(p.get("fill-opacity"))
            self.assertTrue(0.15 <= op <= 0.85, f"Unexpected ribbon opacity {op}")

        # Must pass PPT Engine SVG quality checker with zero errors
        checker = _engine_modules()[0]()
        checker.scan_banner = False
        with tempfile.TemporaryDirectory(prefix="htr-sankey-svg-") as tmp:
            svg_p = Path(tmp) / "sankey.svg"
            ET.ElementTree(xml).write(svg_p, encoding="utf-8", xml_declaration=True)
            checked = checker.check_file(str(svg_p), expected_viewbox="0 0 1280 720")
            self.assertEqual(checked["errors"], [])

    def test_03_auto_residual_balances_material_loss_honestly(self) -> None:
        # Material flow: 100t input -> stamping 100t -> welding 92t (8t scrap) -> finished 88t (4t rework loss)
        material = {
            "unit": "吨",
            "stage_labels": ["原料投入", "冲压工序", "焊接总成", "产出与损耗"],
            "nodes": [
                {"id": "coil", "label": "钢卷投料"},
                {"id": "stamp", "label": "冲压成型"},
                {"id": "weld", "label": "焊接总成"},
                {"id": "good", "label": "合格成品", "tone": "positive"},
            ],
            "links": [
                {"source": "coil", "target": "stamp", "value": 100},
                {"source": "stamp", "target": "weld", "value": 92},
                {"source": "weld", "target": "good", "value": 88},
            ],
        }
        # Strict default MUST reject unbalanced intermediate nodes
        with self.assertRaisesRegex(TemplateInputError, "conserve"):
            self._render_sankey(material)

        # Opt-in auto_residual synthesizes exact tagged loss nodes (8t and 4t)
        model = charts.compute_sankey_model(material, {"balance_mode": "auto_residual"})
        self.assertEqual(len(model["residuals_added"]), 2)
        res_vals = sorted(r["value"] for r in model["residuals_added"])
        self.assertEqual(res_vals, [4.0, 8.0])

        xml, _, _ = self._render_sankey(material, {"balance_mode": "auto_residual", "show_percentages": True})
        res_nodes = [r for r in xml.iter(SVG + "rect") if r.get("data-sankey-residual") == "true"]
        res_links = [p for p in xml.iter(SVG + "path") if p.get("data-sankey-residual") == "true"]
        self.assertEqual(len(res_nodes), 2)
        self.assertEqual(len(res_links), 2)

    def test_04_stage_order_validation_and_highlight_categories(self) -> None:
        bad_stage = {
            "nodes": [
                {"id": "A", "label": "上游", "stage": 2},
                {"id": "B", "label": "下游", "stage": 1},
            ],
            "links": [{"source": "A", "target": "B", "value": 50}],
        }
        with self.assertRaisesRegex(TemplateInputError, "left to right"):
            self._render_sankey(bad_stage)

        data = charts.describe_chart_asset("sankey")["example"]["data"]
        xml, _, _ = self._render_sankey(data, {"highlight_categories": ["B"], "highlight_tone": "risk"})
        ribbons = {p.get("data-sankey-link"): p.get("fill") for p in xml.iter(SVG + "path") if p.get("data-sankey-link")}
        self.assertEqual(ribbons["A->C"], "#CBD5E1")
        self.assertNotEqual(ribbons["A->B"], "#CBD5E1")

    def test_05_native_pptx_export_preserves_cubic_bezier_and_alpha_zero_raster(self) -> None:
        doc = {
            "schema_version": "0.1",
            "project_id": "sankey-exec-pptx",
            "revision": 1,
            "brief": {"audience": "经营决策委员会", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-capital-flow",
                    "kind": "layout",
                    "intent": "analysis",
                    "job": "展示年度资金来源、分配与执行去向",
                    "padding": [50, 26, 50, 22],
                    "gap": 12,
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "年度专项资金流向与结余分布", "takeaway": "82% 资金进入已验收及在建主航道，8% 变更损耗集中在 ERP 升级与装配线"},
                        {
                            "id": "sk1",
                            "block": "ft_chart",
                            "asset": "chart.sankey",
                            "data": {
                                "unit": "万元",
                                "stage_labels": ["资金来源", "预算池", "执行状态"],
                                "nodes": [
                                    {"id": "s1", "label": "总部专项"},
                                    {"id": "s2", "label": "事业部自筹"},
                                    {"id": "m1", "label": "数字化升级"},
                                    {"id": "m2", "label": "产线自动化"},
                                    {"id": "t1", "label": "已验收交付", "tone": "positive"},
                                    {"id": "t2", "label": "在建推进", "tone": "primary"},
                                    {"id": "t3", "label": "变更损耗", "tone": "negative"},
                                ],
                                "links": [
                                    {"source": "s1", "target": "m1", "value": 240},
                                    {"source": "s1", "target": "m2", "value": 360},
                                    {"source": "s2", "target": "m1", "value": 160},
                                    {"source": "m1", "target": "t1", "value": 280},
                                    {"source": "m1", "target": "t2", "value": 80},
                                    {"source": "m1", "target": "t3", "value": 40, "tone": "negative"},
                                    {"source": "m2", "target": "t1", "value": 260},
                                    {"source": "m2", "target": "t2", "value": 80},
                                    {"source": "m2", "target": "t3", "value": 20, "tone": "negative"},
                                ],
                            },
                            "options": {"show_percentages": True, "color_mode": "source"},
                        },
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-sankey-pptx-") as tmp:
            built = Path(tmp) / "built"
            pptx_out = Path(tmp) / "sankey-exec.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built)["status"], "pass")
            exp = ppt_runtime.export_project(built, pptx_out, built / "tokens.json")
            self.assertEqual(exp["status"], "pass")
            with ZipFile(pptx_out) as zf:
                slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
                media = [n for n in zf.namelist() if n.startswith("ppt/media/")]
            self.assertEqual(media, [], f"Unexpected raster media in native Sankey PPTX: {media}")
            self.assertIn("cubicBezTo", slide_xml)
            self.assertIn("<a:alpha ", slide_xml)

    def test_06_vrc_ontology_preferred_blocks_strictly_match_ssot_registry(self) -> None:
        reg_path = PROJECT / "skill-src" / "how-to-report" / "assets" / "design-system" / "visual-asset-registry.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        valid_ids = {a["id"] for a in reg["assets"]} | {"table"}
        for vt_id, spec in vrc.VISUAL_TASK_ONTOLOGY.items():
            for blk in spec["preferred_blocks"]:
                self.assertIn(blk, valid_ids, f"VRC {vt_id} references unregistered SSOT block {blk!r}")
        self.assertEqual(vrc.VISUAL_TASK_ONTOLOGY["VT08_FLOW"]["preferred_blocks"][0], "chart.sankey")


if __name__ == "__main__":
    unittest.main()
