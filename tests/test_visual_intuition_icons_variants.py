"""End-to-end tests for v0.27.0 Visual Intuition Engine:
- 74 visually verified semantic vector icons (8 categories, Chinese/English lookup) & `<icon/>` macro in canvas_svg
- Elastic topology variants: 6x5 swimlane, vertical swimlane, 8-step serpentine step_sequence, 4x4 value_matrix, right mind_map, 6-card KPI strip with sparkline/progress
- First-class `ui.custom_svg` block (strict native PowerPoint shape export)
- Abstract-to-Visual Routing Engine (`report_engine.py route`) & `discover --icons`
- Anti-text-wall (`text_wall_no_visual`) & anti-monotony (`consecutive_same_visual`, `deck_template_monotony`) diagnostics
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
SHARED = PROJECT / "skill-src/shared/scripts"
ENGINE = SCRIPTS / "report_engine.py"
sys.path[:0] = [str(SCRIPTS), str(SHARED)]

import ppt_runtime  # noqa: E402
from presentation_canvas_svg import CanvasSvgError, lower_canvas_svg  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_icons import (  # noqa: E402
    SEMANTIC_ICONS,
    infer_semantic_icon,
    render_icon_svg_fragment,
    resolve_icon_key,
    semantic_icon_catalog,
)
from presentation_library import profile_identity  # noqa: E402
from presentation_ui_blocks import ICON_CONTACT_SHEET, UI_BLOCKS, lower_ui_block  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


def _run_cli(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(ENGINE), *args],
        capture_output=True, text=True, check=True, cwd=str(PROJECT),
    )
    return json.loads(proc.stdout)


class VisualIntuitionIconsAndVariantsTests(unittest.TestCase):
    def test_82_semantic_icons_chinese_resolution_and_svg_icon_macro(self):
        self.assertEqual(len(SEMANTIC_ICONS), 82)
        cat = semantic_icon_catalog()
        self.assertEqual(cat["count"], 82)
        self.assertEqual(len(cat["categories"]), 8)

        # Every single curated icon resolves and renders a valid pure-vector SVG fragment
        for name in SEMANTIC_ICONS:
            cname, skey, fname = resolve_icon_key(name)
            self.assertEqual(cname, name)
            self.assertTrue(skey.startswith(("ppt-icons-", "htr-icons-")))
            frag = render_icon_svg_fragment(name, cx=40, cy=40, size=24, color="#0077C8")
            self.assertIn("<path ", frag)
            self.assertIn(f'data-htr-icon="{name}"', frag)

        # Chinese semantic resolution & inference (incl. 8 dedicated IT-architecture icons)
        self.assertEqual(resolve_icon_key("风控")[0], "shield")
        self.assertEqual(resolve_icon_key("数据库")[0], "database")
        self.assertEqual(resolve_icon_key("服务器")[0], "server")
        self.assertEqual(resolve_icon_key("防火墙")[0], "firewall")
        self.assertEqual(resolve_icon_key("负载均衡")[0], "load-balancer")
        self.assertEqual(resolve_icon_key("API网关")[0], "api-gateway")
        self.assertEqual(resolve_icon_key("外部应用")[0], "external-app")
        self.assertEqual(resolve_icon_key("容器")[0], "container")
        self.assertEqual(resolve_icon_key("消息队列")[0], "message-queue")
        self.assertEqual(resolve_icon_key("缓存")[0], "cache")
        self.assertEqual(resolve_icon_key("网关")[0], "router")
        self.assertEqual(infer_semantic_icon("旧 PLC 边缘网关旁路接入"), "router")

        # `<icon/>` macro lowers cleanly into 100% native PowerPoint vector shapes
        svg = (
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 420 140'>"
            "<rect x='12' y='12' width='396' height='116' rx='8' fill='#F4F6F8' stroke='#CBD3DA'/>"
            "<icon name='风控' cx='64' cy='70' size='26' color='secondary' badge-fill='#FFFFFF' badge-pad='6'/>"
            "<icon name='server' cx='356' cy='70' size='24' color='primary'/>"
            "<text x='210' y='74' font-size='18' font-weight='700' fill='#333F48' text-anchor='middle'>风控前置直连主库</text>"
            "</svg>"
        )
        group, _, receipt = lower_canvas_svg({"id": "macro-ok", "svg": svg, "fallback": "reject"}, [0, 0, 420, 140], {})
        self.assertEqual(receipt["editability"], "native_shapes")
        self.assertEqual(receipt["icon_count"], 2)
        self.assertGreater(len(group), 0)

        # Unknown icon fails cleanly
        bad_svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 100'><icon name='nonexistent_xyz' cx='50' cy='50'/></svg>"
        with self.assertRaises(CanvasSvgError):
            lower_canvas_svg({"id": "macro-bad", "svg": bad_svg, "fallback": "reject"}, [0, 0, 200, 100], {})

        # CLI `discover --icons` + Sheet 11 exists
        cli_ic = _run_cli("discover", "--icons", "--category", "tech")
        self.assertEqual(cli_ic["count"], 19)
        sheet11 = PROJECT / "skill-src/how-to-report" / ICON_CONTACT_SHEET["path"]
        self.assertTrue(sheet11.is_file())

    def test_elastic_variants_6x5_swimlane_serpentine_4x4_kpi_micros_and_custom_svg_export(self):
        pages = [
            # Page 1: 6-card KPI strip (3x2 grid) with icons + sparkline + progress/target_mark
            {
                "id": "p1-kpi-micros",
                "kind": "layout",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "01 核心大盘", "title": "六项核心运营指标",
                     "takeaway": "首期割接达标率升至 78%，距 85% 门槛尚差 7pp"},
                    {"id": "k1", "block": "kpi_strip", "items": [
                        {"label": "年度运维主盘", "icon": "coin", "value": "320", "unit": "万", "sparkline": [280, 290, 298, 306, 315, 320], "delta": "受控"},
                        {"label": "首批割接覆盖", "icon": "cloud-up", "value": "78", "unit": "%", "progress": 0.78, "target_mark": 0.85, "highlight": True, "delta": "差 7pp"},
                        {"label": "核验 SLA", "icon": "shield", "value": "99.4", "unit": "%", "progress": 0.994, "delta": "+0.6pp"},
                        {"label": "单据日均吞吐", "icon": "dashboard", "value": "4.2", "unit": "万单", "sparkline": [3.1, 3.3, 3.6, 3.8, 4.0, 4.2]},
                        {"label": "异常人工复核", "icon": "warning", "value": "118", "unit": "笔", "sparkline": [260, 220, 195, 160, 134, 118]},
                        {"label": "旁路验证投入", "icon": "router", "value": "25", "unit": "万", "progress": 0.4, "delta": "先验后放"},
                    ]},
                    {"id": "b1", "block": "callout_banner", "icon": "gavel", "label": "收口口径", "text": "首期先锁默认归并规则，旁路网关 10 日内完成 40 点位采验。"},
                    {"id": "f1", "block": "source_footer", "text": "来源：经营监控台账（2026 年 12 月）。"},
                ],
            },
            # Page 2: User's exact 6-column x 5-row swimlane diagram (ZERO truncation!)
            {
                "id": "p2-swimlane-6x5",
                "kind": "layout",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "02 弹性变式", "title": "跨部门六阶段审批流转（6 列 × 5 行）",
                     "takeaway": "市场至 IT 五部门跨六阶段流转，唯一阻塞集中在阶段三财务口径复核"},
                    {"id": "sw65", "block": "swimlane_flow",
                     "stages": ["01 立项申请", "02 需求冻结", "03 口径复核", "04 联调压测", "05 灰度割接", "06 审计归档"],
                     "lanes": [
                         {"id": "mkt", "label": "市场大区", "icon": "globe"},
                         {"id": "sal", "label": "销售运营", "icon": "bag"},
                         {"id": "fin", "label": "财务核算", "icon": "coin", "tone": "focus"},
                         {"id": "leg", "label": "法务风控", "icon": "shield"},
                         {"id": "it", "label": "IT 架构", "icon": "server"},
                     ],
                     "nodes": [
                         {"id": "a1", "lane": "mkt", "stage": 0, "label": "发起客户建档"},
                         {"id": "a2", "lane": "sal", "stage": 1, "label": "提交主数据清单"},
                         {"id": "a3", "lane": "fin", "stage": 2, "label": "重名开票复核", "note": "滞后 9 天", "tone": "risk", "icon": "warning"},
                         {"id": "a4", "lane": "leg", "stage": 2, "label": "白名单合规签批"},
                         {"id": "a5", "lane": "it", "stage": 3, "label": "沙箱全量压测", "tone": "focus", "icon": "cpu"},
                         {"id": "a6", "lane": "sal", "stage": 4, "label": "大区驻点核对"},
                         {"id": "a7", "lane": "it", "stage": 4, "label": "切入前置校验", "tone": "focus"},
                         {"id": "a8", "lane": "fin", "stage": 5, "label": "账龄零偏差验收"},
                         {"id": "a9", "lane": "leg", "stage": 5, "label": "留痕归档入库"},
                     ],
                     "edges": [
                         {"from": "a1", "to": "a2"}, {"from": "a2", "to": "a3", "tone": "risk"},
                         {"from": "a3", "to": "a4"}, {"from": "a4", "to": "a5", "tone": "focus"},
                         {"from": "a5", "to": "a6"}, {"from": "a6", "to": "a8"},
                         {"from": "a5", "to": "a7", "tone": "focus"}, {"from": "a7", "to": "a8"},
                         {"from": "a8", "to": "a9"},
                     ]},
                    {"id": "f2", "block": "source_footer", "text": "来源：跨部门割接流程梳理（完整保留 6 阶段 × 5 泳道，未删减）。"},
                ],
            },
            # Page 3: 8-step serpentine step_sequence + icons
            {
                "id": "p3-step-8-serpentine",
                "kind": "layout",
                "blocks": [
                    {"id": "h3", "block": "slide_header", "kicker": "03 执行步序", "title": "八步割接落地操作手册",
                     "takeaway": "八项步序采用 S 形双行展开，第四步白名单收敛为前置卡点"},
                    {"id": "s8", "block": "step_sequence", "variant": "serpentine", "steps": [
                        {"title": "资产盘点", "icon": "search", "items": ["清点 4,200 存量户"], "owner": "数据组", "gate": "D1"},
                        {"title": "休眠归档", "icon": "lock", "items": ["1,340 壳主体只读"], "owner": "数据组", "gate": "D2"},
                        {"title": "默认并表", "icon": "merge", "items": ["近12月主体自动并"], "owner": "业务组", "gate": "D3"},
                        {"title": "例外报备", "icon": "warning", "tone": "risk", "items": ["白名单上限 ≤15%"], "owner": "华东区", "gate": "D4"},
                        {"title": "规则部署", "icon": "shield", "tone": "focus", "items": ["前置哈希防重推"], "owner": "IT 组", "gate": "D5"},
                        {"title": "沙箱压测", "icon": "cpu", "items": ["账龄零偏差校验"], "owner": "测试组", "gate": "D6"},
                        {"title": "灰度割接", "icon": "cloud-up", "items": ["三直营大区先行"], "owner": "项目组", "gate": "D7"},
                        {"title": "审计复核", "icon": "check-circle", "items": ["首周全量留痕抽检"], "owner": "财务部", "gate": "D10"},
                    ]},
                    {"id": "f3", "block": "source_footer", "text": "来源：割接实施手册 V2.1。"},
                ],
            },
            # Page 4: 4x4 value_matrix (elastic M x N!)
            {
                "id": "p4-matrix-4x4",
                "kind": "layout",
                "blocks": [
                    {"id": "h4", "block": "slide_header", "kicker": "04 风险热力", "title": "四阶风险概率与影响矩阵（4×4）",
                     "takeaway": "高概率高影响格仅集中于华东重名与旧 PLC 协议两项"},
                    {"id": "m44", "block": "value_matrix", "x_axis": "发生概率", "y_axis": "业务影响",
                     "rows": ["严重", "较高", "中等", "较低"],
                     "cols": ["极低", "一般", "较高", "极高"],
                     "cells": [
                         {"row": 0, "col": 3, "title": "P0 阻断风险", "tone": "risk", "icon": "alert-octagon", "items": ["华东重名卡死"]},
                         {"row": 0, "col": 2, "title": "旧 PLC 停机", "tone": "risk", "icon": "router", "items": ["25 万旁路先验"]},
                         {"row": 1, "col": 2, "title": "接口超时", "tone": "focus", "icon": "clock", "items": ["压测前置调优"]},
                         {"row": 2, "col": 1, "title": "字段映射偏差", "icon": "gear", "items": ["双轨比对拦截"]},
                         {"row": 3, "col": 0, "title": "休眠户变更", "icon": "check", "items": ["只读归档隔离"]},
                     ]},
                    {"id": "f4", "block": "source_footer", "text": "来源：项目风险台账（4×4 完整分级）。"},
                ],
            },
            # Page 5: First-class hand-drawn `ui.custom_svg` with `<icon/>` macros
            {
                "id": "p5-custom-svg",
                "kind": "layout",
                "blocks": [
                    {"id": "h5", "block": "slide_header", "kicker": "05 定制物理拓扑", "title": "旧 PLC 物理旁路网关验证方案",
                     "takeaway": "只读串口镜像隔离主产线控制回路，25 万先验锁死 450 万整线风险"},
                    UI_BLOCKS["custom_svg"]["example"],
                    {"id": "f5", "block": "source_footer", "text": "来源：设备部现场勘测与网络隔离架构审定稿。"},
                ],
            },
            # Page 6: Right-variant mind_map (6 branches + icons)
            {
                "id": "p6-mindmap-right",
                "kind": "layout",
                "blocks": [
                    {"id": "h6", "block": "slide_header", "kicker": "06 治理全景", "title": "六维主数据治理能力展开",
                     "takeaway": "右侧发散树完整展开六条治理主干，重点聚焦口径收敛与风控拦截"},
                    {"id": "mmr", "block": "mind_map", "variant": "right",
                     "center": {"title": "零挂账治理", "subtitle": "六维体系", "icon": "target"},
                     "branches": [
                         {"label": "口径收敛", "icon": "merge", "tone": "focus", "items": ["默认并表规则", "例外 ≤15%"]},
                         {"label": "风控拦截", "icon": "shield", "tone": "risk", "items": ["哈希防重推", "双口径冻结"]},
                         {"label": "设备旁路", "icon": "router", "items": ["只读串口采集"]},
                         {"label": "系统压测", "icon": "cpu", "items": ["4,200 户演练"]},
                         {"label": "大区协同", "icon": "globe", "items": ["驻点核对"]},
                         {"label": "审计留痕", "icon": "search", "items": ["全链路日志"]},
                     ]},
                    {"id": "f6", "block": "source_footer", "text": "来源：治理专项总体方案。"},
                ],
            },
        ]

        # Also check vertical swimlane compiles cleanly
        v_sw = lower_ui_block({
            "id": "vsw", "block": "swimlane_flow", "orientation": "vertical", "auto_icons": True,
            "stages": ["S1", "S2", "S3", "S4", "S5", "S6"],
            "lanes": [{"id": "b", "label": "业务部门"}, {"id": "f", "label": "财务核算"}, {"id": "i", "label": "IT 架构"}],
            "nodes": [
                {"id": "v1", "lane": "b", "stage": 0, "label": "提交需求"},
                {"id": "v2", "lane": "f", "stage": 2, "label": "核算复核", "tone": "risk"},
                {"id": "v3", "lane": "i", "stage": 5, "label": "上线割接", "tone": "focus"},
            ],
            "edges": [{"from": "v1", "to": "v2"}, {"from": "v2", "to": "v3"}],
        })
        self.assertEqual(v_sw["element"]["type"], "canvas_svg")

        # Negative gate: custom_svg without svg or svg_path
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "bad_csvg", "block": "custom_svg"})

        doc = {
            "schema_version": "0.1", "project_id": "visual-intuition-v27", "revision": 1,
            "brief": {"palette_id": "classic", "design_profile": profile_identity()},
            "sources": [], "facts": {}, "pages": pages,
        }
        budget = copy_budget(doc)
        self.assertEqual(budget["over_limit_pages"], [])
        self.assertEqual(budget["voice_flagged_pages"], [])
        self.assertEqual(budget["focus_flagged_pages"], [])
        self.assertEqual(budget["visual_flagged_pages"], [])
        self.assertEqual(budget["deck_visual_flags"], [])
        self.assertEqual(budget["visual_variety_score"], 1.0)
        # Verify icons & micro-visuals were tracked
        self.assertGreaterEqual(budget["pages"][0]["icon_count"], 7)
        self.assertEqual(budget["pages"][0]["micro_visual_count"], 6)
        self.assertGreaterEqual(budget["pages"][4]["icon_count"], 3)

        with tempfile.TemporaryDirectory(prefix="htr-v27-") as tmp:
            out = Path(tmp) / "built"
            pptx = Path(tmp) / "v27.pptx"
            receipt = build_project(doc, out, geometry_policy="computed")
            self.assertEqual(receipt["page_count"], 6)
            self.assertEqual(ppt_runtime.check_project(out)["status"], "pass")
            exp = ppt_runtime.export_project(out, pptx, out / "tokens.json")
            self.assertEqual(exp["status"], "pass")
            self.assertEqual(exp["counts"]["slides"], 6)

    def test_route_cli_and_anti_text_wall_and_monotony_diagnostics(self):
        # 1. 6x5 swimlane routing detects exact dimensions & warns against 3x3 truncation
        r1 = _run_cli("route", "--intent", "6列5行跨部门审批流泳道图，市场销售财务法务IT在6个阶段的交接与风控瓶颈")
        self.assertEqual(r1["primary_recommendation"]["target"], "ui.swimlane_flow")
        self.assertEqual(r1["dimension_analysis"]["detected"]["cols"], 6)
        self.assertEqual(r1["dimension_analysis"]["detected"]["rows"], 5)
        self.assertTrue(any("6×5" in h for h in r1["dimension_analysis"]["variant_hints"]))
        self.assertTrue(len(r1["suggested_icons"]) >= 2)

        # 2. Physical bypass schematic routes directly to ui.custom_svg
        r2 = route_visual("旧PLC产线物理旁路只读镜像网关接入拓扑，不中断生产")
        self.assertEqual(r2["primary_recommendation"]["target"], "ui.custom_svg")
        self.assertTrue(any(ic["name"] == "router" for ic in r2["suggested_icons"]))

        # 3. Two-dimensional share routes to chart.marimekko + flags monotony on repeated used blocks
        r3 = route_visual("对比6个大区体量与产品毛利双维占比结构", used_blocks=["fork_paths", "evidence_table", "fork_paths"])
        self.assertEqual(r3["primary_recommendation"]["target"], "ui.ft_chart")
        self.assertEqual(r3["primary_recommendation"]["ft_asset"], "chart.marimekko")
        self.assertIsNotNone(r3["deck_diversity_advice"])

        # 4. Anti-text-wall & deck-monotony diagnostics in copy_budget
        monotonous_doc = {
            "pages": [
                {
                    "id": "p-prose", "intent": "analysis",
                    "blocks": [
                        {"id": "h", "block": "slide_header", "title": "纯文字墙测试页"},
                        {"id": "b", "block": "callout_banner", "text": "这是一段超过九十字但没有任何拓扑图示、没有任何数据图表、没有任何微图形的纯文字墙说明内容，用来验证引擎能够主动预警文本墙并提示调用路由引擎把抽象文字转化为直观图形结构而不是输出大片文字段落。"},
                    ],
                },
                {"id": "p-f1", "intent": "analysis", "blocks": [UI_BLOCKS["fork_paths"]["example"]]},
                {"id": "p-f2", "intent": "analysis", "blocks": [UI_BLOCKS["fork_paths"]["example"]]},
                {"id": "p-f3", "intent": "analysis", "blocks": [UI_BLOCKS["fork_paths"]["example"]]},
                {"id": "p-f4", "intent": "analysis", "blocks": [UI_BLOCKS["evidence_table"]["example"]]},
            ]
        }
        rep = copy_budget(monotonous_doc)
        self.assertIn("p-prose", rep["visual_flagged_pages"])
        cats = {f["category"] for f in rep["deck_visual_flags"]}
        self.assertIn("consecutive_same_visual", cats)
        self.assertIn("deck_template_monotony", cats)


if __name__ == "__main__":
    unittest.main()
