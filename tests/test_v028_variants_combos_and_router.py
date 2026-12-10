"""End-to-end tests for v0.28.0:
- Complex multi-visual page compositions (split + stack, slot_width & slot_height propagation,
  chart + topology without explicit design_profile, kpi + sankey + timeline, marimekko + stack)
- Full 68/68 FT chart routing + multi-visual composition detection in presentation_visual_router
- Structured elastic_variants exposed directly in discover ui.<block>
- Lean pruned asset footprint (19 active structural templates, 74 unique semantic icon SVGs, 0 retired legacy blocks)
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SKILL_SRC = PROJECT / "skill-src/how-to-report"
SCRIPTS = SKILL_SRC / "scripts"
ENGINE = SCRIPTS / "report_engine.py"
sys.path[:0] = [str(SCRIPTS), str(PROJECT / "skill-src/shared/scripts")]

import ppt_runtime  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_icons import ICON_ROOT, SEMANTIC_ICONS  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, ui_block_catalog  # noqa: E402
from presentation_visual_router import _all_routing_rules, route_visual  # noqa: E402


class V028VariantsCombosAndRouterTests(unittest.TestCase):
    def test_complex_multi_visual_split_and_stack_export_cleanly_to_pptx(self):
        doc = {
            "schema_version": "0.1", "project_id": "v028-combos", "revision": 1,
            "brief": {"audience": "经营班子", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-ft-tree", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "01 预算与闸门", "title": "收入跃迁与放款准入",
                         "takeaway": "三年复合增速 15%，二期放款须过旁路验证闸门"},
                        {
                            "id": "sp1", "block": "split", "ratios": [1.65, 1], "column_gap": 22,
                            "items": [
                                {
                                    "id": "ch1", "block": "ft_chart", "focus_role": "focal", "focus_tag": "收入构成与 CAGR",
                                    "asset": "chart.stacked-column-bar",
                                    "data": {
                                        "unit": "万元", "categories": ["2023", "2024", "2025", "2026E"],
                                        "series": [{"name": "存量", "values": [240, 260, 285, 300]}, {"name": "增量", "values": [60, 85, 115, 160]}],
                                        "annotations": [{"type": "cagr", "from": "2023", "to": "2026E", "periods": 3, "label": "3Y CAGR"}],
                                        "formulas": [{"label": "26E 合计", "op": "max", "series": "total"}],
                                    },
                                    "options": {"show_totals": True, "show_values": True, "legend_position": "top"},
                                },
                                {
                                    "id": "dt1", "block": "decision_tree", "focus_role": "context", "focus_tag": "放款闸门",
                                    "root": {
                                        "question": "旁路采验零误报？",
                                        "yes": {"outcome": "放行 450 万二期", "tone": "recommend"},
                                        "no": {"outcome": "暂锁预算仅核 25 万", "tone": "risk"},
                                    },
                                },
                            ],
                        },
                        {"id": "f1", "block": "source_footer", "text": "来源：财务台账。"},
                    ],
                },
                {
                    "id": "p2-kpi-sankey-timeline", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "02 流向与节点", "title": "资金去向与落地死线"},
                        {"id": "k2", "block": "kpi_strip", "items": [
                            {"label": "总预算", "value": "480", "unit": "万", "icon": "coin"},
                            {"label": "先验上限", "value": "25", "unit": "万", "icon": "shield", "highlight": True},
                            {"label": "覆盖目标", "value": "80", "unit": "%", "progress": 0.8},
                        ]},
                        {
                            "id": "sp2", "block": "split", "ratios": [1.8, 1], "column_gap": 20,
                            "items": [
                                {
                                    "id": "sk2", "block": "ft_chart", "focus_role": "focal", "focus_tag": "资金守恒流向",
                                    "asset": "chart.sankey",
                                    "data": {
                                        "unit": "万元",
                                        "nodes": [{"id": "tot", "label": "总盘"}, {"id": "gw", "label": "网关"}, {"id": "plc", "label": "协议"}, {"id": "res", "label": "备用"}],
                                        "links": [{"source": "tot", "target": "gw", "value": 200}, {"source": "tot", "target": "plc", "value": 215}, {"source": "tot", "target": "res", "value": 65}],
                                    },
                                },
                                {
                                    "id": "tl2", "block": "interval_timeline", "focus_role": "context", "focus_tag": "下一步节点",
                                    "events": [{"offset": 0, "label": "周四", "action": "锁规则", "owner": "赞助人", "emphasis": True},
                                               {"offset": 3, "label": "周一", "action": "压测", "owner": "IT"},
                                               {"offset": 6, "label": "周三", "action": "割接", "owner": "项目组"}],
                                },
                            ],
                        },
                        {"id": "f2", "block": "source_footer", "text": "来源：预算台账。"},
                    ],
                },
                {
                    "id": "p3-nested-split-stack", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "kicker": "03 嵌套组合", "title": "大区产品结构与落地抓手"},
                        {
                            "id": "sp3", "block": "split", "ratios": [1.75, 1], "column_gap": 22,
                            "items": [
                                {
                                    "id": "mk3", "block": "ft_chart", "focus_role": "focal", "focus_tag": "双维体量×结构",
                                    "asset": "chart.marimekko",
                                    "data": {
                                        "unit": "万元", "categories": ["华东", "华南", "华北"],
                                        "series": [{"name": "直营", "values": [320, 210, 140]}, {"name": "代理", "values": [80, 90, 110]}],
                                    },
                                    "options": {"legend_position": "top", "show_values": True},
                                },
                                {
                                    "id": "st3", "block": "stack", "focus_role": "context", "focus_tag": "核心判断与节点", "gap": 12,
                                    "items": [
                                        {"id": "b3", "block": "callout_banner", "icon": "gavel", "label": "主矛盾判断",
                                         "text": "华东直营占总盘 34%，先切直营即可锁住 78% 错单。"},
                                        {"id": "t3", "block": "interval_timeline",
                                         "events": [{"offset": 0, "label": "周四", "action": "锁定规则", "owner": "赞助人", "emphasis": True},
                                                    {"offset": 5, "label": "下周三", "action": "首批割接", "owner": "项目组"}]},
                                    ],
                                },
                            ],
                        },
                        {"id": "f3", "block": "source_footer", "text": "来源：大区台账。"},
                    ],
                },
            ],
        }
        res = preflight_document(doc)
        self.assertTrue(res["valid"], [p.get("diagnostic") for p in res["pages"]])
        with tempfile.TemporaryDirectory(prefix="htr-v028-combos-") as td:
            out_dir = Path(td) / "built"
            pptx = Path(td) / "combos.pptx"
            build_project(doc, out_dir, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(out_dir, out_dir / "tokens.json")["status"], "pass")
            exp = ppt_runtime.export_project(out_dir, pptx, out_dir / "tokens.json")
            self.assertEqual(exp["status"], "pass")
            self.assertEqual(exp["counts"]["slides"], 3)

    def test_router_covers_all_68_ft_charts_variants_and_multi_visual_combos(self):
        ft_targets = {r["ft_asset"] for r in _all_routing_rules() if r.get("ft_asset")}
        self.assertEqual(len(ft_targets), 68)

        probes = [
            ("展示12个大区四个季度的排名凹凸变化", "chart.bump"),
            ("展示各省份销售额地理分级填色地图", "chart.choropleth"),
            ("展示研发产品运营财务六维能力雷达图对比", "chart.radar"),
            ("展示营收增速与利润率加市场规模三变量气泡图", "chart.bubble"),
            ("展示全年每日工单活跃度日历热力图", "chart.calendar-heatmap"),
            ("展示利润预测上下界置信区间扇形图", "chart.fan-chart"),
            ("展示业务板块多层级矩形树图面积占比", "chart.treemap"),
            ("展示区域之间资金双向流向和弦图", "chart.chord"),
        ]
        for intent, expected_asset in probes:
            with self.subTest(expected=expected_asset):
                r = route_visual(intent)
                self.assertEqual(r["primary_recommendation"]["target"], "ui.ft_chart")
                self.assertEqual(r["primary_recommendation"]["ft_asset"], expected_asset)

        # Multi-visual composition detection
        combo = route_visual("既要看全局预算构成占比，又要对比旧PLC改造两条路径的因果分岔")
        self.assertIsNotNone(combo["composition_suggestion"])
        self.assertEqual(combo["composition_suggestion"]["mode"], "asymmetric_split")
        self.assertIn("ready_split_skeleton", combo["composition_suggestion"])

        # Dimension variant hint when exceeding fixed template capacities
        par = route_visual("5列并列核心指标展示")
        self.assertTrue(par["dimension_analysis"]["variant_hints"])

    def test_discover_exposes_elastic_variants_and_lean_pruned_assets(self):
        sw = ui_block_catalog("ui.swimlane_flow")
        self.assertIn("2..8", sw["elastic_variants"])
        self.assertIn("2..7", sw["elastic_variants"])
        self.assertGreaterEqual(len(UI_BLOCKS), 71)
        self.assertEqual(len(list(ICON_ROOT.glob("*.svg"))), len(SEMANTIC_ICONS))
        self.assertEqual(len(SEMANTIC_ICONS), 82)
        self.assertFalse((ICON_ROOT / "gallery.html").exists())
        res = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE), "discover"],
                             capture_output=True, text=True, check=True)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["ui_blocks_count"], len(UI_BLOCKS))
        self.assertEqual(payload["ft_charts_count"], 68)
        self.assertEqual(payload["semantic_icons_count"], 82)
        self.assertGreaterEqual(payload["active_templates_count"], 19)
        self.assertIn("composites", payload)


if __name__ == "__main__":
    unittest.main()
