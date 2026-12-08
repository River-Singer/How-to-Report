"""Regression tests for v0.34.0 layout polish, intra-card void detection, router rebalance & guards:
- Vertical composition_bar full-width callout cards + bottom-label clamp (no 55% dead right void or dangling elbow)
- Intra-card horizontal void detection (canvas_svg ink_width_ratio / max_side_void_ratio -> copy_budget & audit-checklist)
- cycle_loop exact 2+2 / 3+3 symmetry + explicit newline support preventing mid-word CJK splits
- architecture_frame arrow_direction='up'|'none' + sequential_modules horizontal arrows + wider badge padding
- swimlane_flow _max_height adaptation (5 lanes + system_strip fits tight corporate safe padding) + same-column gutter routing
- mind_map _max_height adaptation + 13.5px text floor avoiding 8.94pt < 9pt cliff with bottom callout_banner
- copy_budget brief.preserved_terms whitelist + source_footer internal-jargon leak detection without inflating visible_chars
- Visual router: all 19/19 active template_design rules, cold business-intent keywords, swimlane/house debias, fallback rotation, storyline_bridge explicit-hint alternatives & design.* tokens
- Corporate Theme Pack brief.confidentiality_level auto-checking + design.chapter/band flush-left alignment
"""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
SHARED = PROJECT / "skill-src/shared/scripts"
sys.path[:0] = [str(SCRIPTS), str(SHARED)]

from audit_checklist import build_audit_checklist  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget, inspect_svg_ink_balance  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_storyline_bridge import compile_storyline_to_author, plan_storyline  # noqa: E402
from presentation_template_designs import template_design_catalog  # noqa: E402
from presentation_theme_pack import _apply_confidentiality_level  # noqa: E402
from presentation_ui_diagrams import composition_bar_svg, diagram_colors  # noqa: E402
from presentation_ui_topologies import (  # noqa: E402
    architecture_frame_svg,
    cycle_loop_svg,
    swimlane_flow_svg,
)
from presentation_visual_router import TEMPLATE_ROUTING_RULES, route_visual  # noqa: E402


def _minimal_theme_pack(conf_bar: str) -> dict:
    return {
        "schema": "how-to-report.theme-pack.v1",
        "id": "demo-corp",
        "label": "Demo Corp Theme",
        "theme_slots": {
            "dk1": "#111111", "lt1": "#FFFFFF", "dk2": "#333F48", "lt2": "#F2F4F7",
            "accent1": "#333F48", "accent2": "#0077C8", "accent3": "#5B6770",
            "accent4": "#8895A0", "accent5": "#CB333B", "accent6": "#2E7D32",
            "hlink": "#0077C8", "folHlink": "#5B6770",
        },
        "fonts": {"title": "Microsoft YaHei", "body": "Microsoft YaHei", "latin": "Arial"},
        "role_backgrounds": {
            "cover": {"kind": "solid", "color": "#1E293B"},
            "content": {"kind": "solid", "color": "#FFFFFF"},
            "closing": {"kind": "solid", "color": "#1E293B"},
        },
        "chrome": {
            "header_bar": {"enabled": True, "color": "#0077C8", "height": 4},
            "confidentiality_bar": conf_bar,
            "confidentiality_style": {"x": 40, "y": 706, "align": "start", "font_size": 12, "color": "#0077C8"},
            "show_on_roles": ["content"],
            "safe_padding": [32, 40, 32, 59],
        },
    }


class V034LayoutVoidRouterAndGuardsTests(unittest.TestCase):
    def test_composition_bar_vertical_fills_card_and_clamps_bottom_labels(self):
        colors = diagram_colors()
        spec = {
            "canvas_width": 390,
            "_max_height": 390,
            "unit": "分",
            "total": 100,
            "parts": [
                {"label": "党建赋能", "value": 30, "tone": "focus"},
                {"label": "业务成果", "value": 30, "tone": "focus"},
                {"label": "奋斗精神", "value": 20},
                {"label": "群众认可", "value": 10},
                {"label": "可复制性", "value": 10},
            ],
        }
        markup, w, h = composition_bar_svg(spec, colors)
        balance = inspect_svg_ink_balance(markup)
        self.assertIsNotNone(balance)
        self.assertFalse(balance["has_horizontal_void"], balance)
        self.assertGreaterEqual(balance["ink_width_ratio"], 0.85)
        self.assertLessEqual(balance["max_side_void_ratio"], 0.10)

        # Ensure bottom-most callout card stays within the bar bottom (no dangling elbow below bar!)
        root = ET.fromstring(markup)
        seg_bottom = 0.0
        card_bottom = 0.0
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "rect":
                eid = el.get("id") or ""
                y2 = float(el.get("y") or 0) + float(el.get("height") or 0)
                if "-seg" in eid:
                    seg_bottom = max(seg_bottom, y2)
                elif "-pc" in eid:
                    card_bottom = max(card_bottom, y2)
        self.assertGreater(seg_bottom, 0)
        self.assertGreater(card_bottom, 0)
        self.assertLessEqual(card_bottom, seg_bottom + 4.0)

        # End-to-end preflight in a 1:1.85 split produces zero void flags
        doc = {
            "schema_version": "0.1", "project_id": "v034-comp", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic", "preserved_terms": ["党建赋能"]},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-comp", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "百分制权重与递进机制"},
                    {
                        "id": "sp1", "block": "split", "ratios": [1, 1.85], "column_gap": 22,
                        "items": [
                            {"id": "cb1", "block": "composition_bar", "focus_role": "context", "focus_tag": "百分制权重",
                             "unit": "分", "total": 100, "parts": spec["parts"]},
                            {"id": "cf1", "block": "chevron_flow", "focus_role": "focal", "focus_tag": "三级递进",
                             "stages": [
                                 {"title": "月度先锋", "tone": "focus", "items": ["一等 2 名", "二等 4 名"]},
                                 {"title": "季度标杆", "items": ["路演答辩", "荣誉激励"]},
                                 {"title": "年度榜样", "items": ["年终评优", "案例汇编"]},
                             ]},
                        ],
                    },
                    {"id": "f1", "block": "source_footer", "text": "来源：方案细则。"},
                ],
            }],
        }
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertEqual(budget["void_flagged_pages"], [])
        self.assertEqual(budget["voice_flagged_pages"], [])

    def test_intra_card_horizontal_void_detector_catches_lopsided_svg_and_propagates_to_checklist(self):
        lopsided_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 320">'
            '<rect x="0" y="20" width="54" height="260" fill="#0077C8"/>'
            '<text x="72" y="80" font-size="15" fill="#111111">甲项</text>'
            '<text x="72" y="180" font-size="15" fill="#111111">乙项</text>'
            '</svg>'
        )
        balanced_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 320">'
            '<rect x="70" y="20" width="260" height="260" fill="#0077C8"/>'
            '<text x="200" y="160" text-anchor="middle" font-size="18" fill="#FFFFFF">居中卡片</text>'
            '</svg>'
        )
        self.assertTrue(inspect_svg_ink_balance(lopsided_svg)["has_horizontal_void"])
        self.assertFalse(inspect_svg_ink_balance(balanced_svg)["has_horizontal_void"])

        doc = {
            "schema_version": "0.1", "project_id": "v034-void", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-void", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "左偏死空检测样本"},
                    {
                        "id": "sp1", "block": "split", "ratios": [1, 1.8], "column_gap": 20,
                        "items": [
                            {"id": "badsvg", "block": "custom_svg", "focus_role": "context", "svg": lopsided_svg},
                            {"id": "goodsvg", "block": "custom_svg", "focus_role": "focal", "svg": balanced_svg},
                        ],
                    },
                    {"id": "f1", "block": "source_footer", "text": "来源：内部测试。"},
                ],
            }],
        }
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertIn("p1-void", budget["void_flagged_pages"])
        cats = {f["category"] for f in budget["pages"][0]["visual_flags"]}
        self.assertIn("intra_card_horizontal_void", cats)

        with tempfile.TemporaryDirectory(prefix="htr-v034-void-") as td:
            out_dir = Path(td) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            checklist = build_audit_checklist(out_dir)
            self.assertIn("p1-void", checklist["void_flagged_pages"])

    def test_cycle_loop_four_stage_exact_symmetry_and_explicit_newline(self):
        colors = diagram_colors()
        spec = {
            "canvas_width": 1160,
            "center": {"title": "巡查机制", "subtitle": "达标 · 出彩"},
            "stages": [
                {"badge": "01", "title": "建标明责", "detail": "明确四类达标基线与责任人"},
                {"badge": "02", "title": "日常自查", "detail": "支部按月对照清单开展自查"},
                {"badge": "03", "title": "巡查整改\n销号", "tone": "focus", "detail": "党委办抽查并限期闭环销号"},
                {"badge": "04", "title": "结果复用", "detail": "结果挂钩评优与年度星级"},
            ],
        }
        markup, w, _ = cycle_loop_svg(spec, colors)
        root = ET.fromstring(markup)
        card_xs = []
        texts = []
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "rect" and "-sc" in (el.get("id") or "") and "-scb" not in (el.get("id") or ""):
                card_xs.append(float(el.get("x") or 0))
            elif tag == "text":
                texts.append("".join(el.itertext()).strip())
        left_cards = [x for x in card_xs if x < w / 2]
        right_cards = [x for x in card_xs if x > w / 2]
        self.assertEqual(len(left_cards), 2)
        self.assertEqual(len(right_cards), 2)
        self.assertIn("巡查整改", texts)
        self.assertIn("销号", texts)
        self.assertNotIn("巡查整", texts)

    def test_architecture_frame_upward_arrows_and_sequential_modules(self):
        colors = diagram_colors()
        spec = {
            "canvas_width": 1160,
            "arrow_direction": "up",
            "layers": [
                {"name": "应用决策层", "icon": "target", "modules": ["党委统筹决策", "基层减负示范"]},
                {"name": "AI五类辅审层", "icon": "cpu", "tone": "focus", "sequential_modules": True,
                 "modules": ["初筛提炼", "规则核验", "风险预警", "人工终审"]},
                {"name": "基础台账层", "icon": "server", "modules": ["支部工作台账", "考评指标库"]},
            ],
        }
        markup, _, _ = architecture_frame_svg(spec, colors)
        root = ET.fromstring(markup)
        up_arrows = 0
        seq_lines = 0
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            eid = el.get("id") or ""
            if tag == "polygon" and "-ah" in eid:
                pts = [tuple(float(v) for v in p.split(",")) for p in (el.get("points") or "").split()]
                # Upward arrow tip has middle point strictly higher (smaller y) than wing points
                if len(pts) == 3 and pts[1][1] < pts[0][1] and pts[1][1] < pts[2][1]:
                    up_arrows += 1
            elif tag == "line" and "-ma" in eid:
                seq_lines += 1
        self.assertEqual(up_arrows, 2)
        self.assertEqual(seq_lines, 3)

        # Verify arrow_direction="none" suppresses inter-layer arrows
        markup_none, _, _ = architecture_frame_svg({**spec, "arrow_direction": "none"}, colors)
        self.assertNotIn('id="af-fa', markup_none)

    def test_swimlane_five_lanes_with_system_strip_fits_tight_height_and_routes_around_blockers(self):
        colors = diagram_colors()
        spec = {
            "canvas_width": 1180,
            "_max_height": 468.0,
            "stages": ["提报", "联审", "终审", "公示"],
            "lanes": [
                {"id": "l1", "label": "党委办"},
                {"id": "l2", "label": "组织部"},
                {"id": "l3", "label": "纪委办"},
                {"id": "l4", "label": "工会团委"},
                {"id": "l5", "label": "基层支部"},
            ],
            "nodes": [
                {"id": "n1", "lane": "l1", "stage": "提报", "label": "发起统筹"},
                {"id": "n2", "lane": "l2", "stage": "提报", "label": "口径前置校验"},
                {"id": "n3", "lane": "l4", "stage": "提报", "label": "基层推荐汇总"},
                {"id": "n4", "lane": "l3", "stage": "联审", "label": "廉洁合规核查"},
                {"id": "n5", "lane": "l1", "stage": "终审", "label": "上会拍板"},
                {"id": "n6", "lane": "l5", "stage": "公示", "label": "张榜公示兑现"},
            ],
            "edges": [
                {"from": "n1", "to": "n3"},  # Same column, jumps across n2 -> must route around via gutter <path>!
                {"from": "n3", "to": "n2"},
                {"from": "n2", "to": "n4"},
                {"from": "n4", "to": "n5"},
                {"from": "n5", "to": "n6"},
            ],
            "system_strip": {
                "title": "承载工具",
                "items": [{"title": "党建协同台账"}, {"title": "AI 辅审工具"}],
            },
        }
        markup, _, h = swimlane_flow_svg(spec, colors)
        self.assertLessEqual(h, 470.0)
        root = ET.fromstring(markup)
        edge_paths = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "path" and "-ed" in (el.get("id") or "")]
        self.assertGreaterEqual(len(edge_paths), 1, "non-adjacent same-column edge should route via gutter <path>")

        # End-to-end preflight under tight corporate 59px bottom safe_padding (no manual gap override!)
        sw_block = {k: v for k, v in spec.items() if k not in {"canvas_width", "_max_height"}}
        doc = {
            "schema_version": "0.1", "project_id": "v034-sw-tight", "revision": 1,
            "brief": {
                "audience": "管理层",
                "theme_pack": _minimal_theme_pack("保密级别 ☐ C3-Secret ☐ C2-Confidential ☐ C1-Internal ☐ C0-Public"),
            },
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-sw", "kind": "layout", "intent": "process",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "04 协同推进", "title": "五部门协同联审路线",
                     "takeaway": "在 59px 企业模板底边距下无需手工调 gap 即可自动适配"},
                    {"id": "sw1", "block": "swimlane_flow", **sw_block},
                    {"id": "f1", "block": "source_footer", "text": "来源：协同方案。"},
                ],
            }],
        }
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])

    def test_mind_map_with_bottom_callout_respects_9pt_floor(self):
        doc = {
            "schema_version": "0.1", "project_id": "v034-mindmap", "revision": 1,
            "brief": {
                "audience": "管理层",
                "theme_pack": _minimal_theme_pack("保密级别 ☐ C3-Secret ☐ C2-Confidential ☐ C1-Internal ☐ C0-Public"),
                "confidentiality_level": "C1",
            },
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-mm", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "五类 AI 辅助场景全景"},
                    {
                        "id": "mm1", "block": "mind_map",
                        "center": {"title": "AI 辅审矩阵", "subtitle": "严守人工终审", "icon": "cpu"},
                        "branches": [
                            {"label": "材料初筛", "side": "left", "tone": "focus", "items": ["要点抽取", "查重比对", "格式核验"]},
                            {"label": "会议纪要", "side": "left", "items": ["待办拆解", "责任人抽取", "死线提醒"]},
                            {"label": "台账核查", "side": "left", "items": ["缺项预警", "超期提醒", "异常聚合"]},
                            {"label": "案例提炼", "side": "right", "tone": "focus", "items": ["一线亮点抓取", "跨车间复用", "月度简报"]},
                            {"label": "合规底线", "side": "right", "tone": "risk", "items": ["脱敏不外传", "严禁代写表态", "人工终审"]},
                        ],
                    },
                    {"id": "cb1", "block": "callout_banner", "icon": "shield", "label": "安全红线",
                     "text": "涉密文件与人事评价严禁进入公网模型，AI 输出须经支部与党委办双复核。"},
                    {"id": "f1", "block": "source_footer", "text": "来源：AI 辅助试点方案。"},
                ],
            }],
        }
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])

    def test_copy_budget_preserved_terms_and_footer_internal_jargon_leak(self):
        doc = {
            "brief": {"preserved_terms": ["党建赋能"]},
            "pages": [
                {
                    "id": "p1-ok", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "党建赋能 30 分权重核定"},
                        {"id": "f1", "block": "source_footer", "text": "来源：原方案口径。"},
                    ],
                },
                {
                    "id": "p2-leak", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "全面赋能各线条并落地"},
                        {"id": "f2", "block": "source_footer", "text": "来源：待定（open_fork，纵轴为纯组织）。"},
                    ],
                },
            ],
        }
        rep = copy_budget(doc)
        p1, p2 = rep["pages"]
        self.assertEqual(p1["voice_flags"], [])
        self.assertNotIn("p1-ok", rep["voice_flagged_pages"])

        self.assertIn("p2-leak", rep["voice_flagged_pages"])
        p2_terms = {(f["category"], f["term"]) for f in p2["voice_flags"]}
        self.assertIn(("empty_slogan", "赋能"), p2_terms)
        self.assertIn(("coaching_narration", "open_fork"), p2_terms)
        self.assertIn(("coaching_narration", "纵轴为纯组织"), p2_terms)
        # Footer text must NOT inflate visible_chars count
        self.assertEqual(p2["visible_chars"], len("全面赋能各线条并落地"))

    def test_router_all_19_templates_cold_business_intents_debias_and_fallback_rotation(self):
        # All 19/19 active templates are registered in TEMPLATE_ROUTING_RULES
        catalog_ids = {rec["id"] for rec in template_design_catalog()}
        routed_tpl_ids = {r["template_id"] for r in TEMPLATE_ROUTING_RULES}
        self.assertEqual(len(catalog_ids), 19)
        self.assertEqual(routed_tpl_ids, catalog_ids)

        tpl_probes = [
            ("三列并列展示三项重点举措概览", "design.parallel/columns-3"),
            ("双组对比新旧两项核心机制差异", "design.comparison/pairs-2"),
            ("四指标横条呈现全年核心经营盘面", "design.kpi/strip-4"),
            ("4x3查询矩阵速查四类场景三项口径", "design.matrix/grid-4x3"),
            ("三图画廊展示三张现场图整改效果", "design.image/gallery-3"),
            ("行动收口列出责任人行动清单", "design.ending/actions"),
            ("备查分隔页切分正片与附录", "design.chapter/band"),
        ]
        for intent, expected_tpl in tpl_probes:
            with self.subTest(tpl=expected_tpl):
                r = route_visual(intent)
                self.assertEqual(r["primary_recommendation"]["target"], "ui.template_design")
                self.assertEqual(r["primary_recommendation"].get("template_id"), expected_tpl)

        cold_probes = [
            ("百分制权重对比与五项分值排行", "ui.ft_chart", "chart.ordered-bar"),
            ("现状与目标差距在哪里以及如何补齐短板跨越能力缺口", "ui.bridge_gap", None),
            ("复盘为什么卡壳与多因一果深层原因剖析", "ui.fishbone_cause", None),
            ("核心与外延由内向外分层渗透实现试点到全量", "ui.onion_layers", None),
            ("多线并行分季度年度节奏推进计划", "ui.workstream_roadmap", None),
        ]
        for intent, exp_target, exp_asset in cold_probes:
            with self.subTest(cold=exp_asset or exp_target):
                r = route_visual(intent)
                self.assertEqual(r["primary_recommendation"]["target"], exp_target)
                if exp_asset:
                    self.assertEqual(r["primary_recommendation"].get("ft_asset"), exp_asset)

        # Debias: generic corporate words ("部门", "协同") must NOT hijack a 3-column parallel overview to swimlane_flow
        debias = route_visual("各部门协同完成三项重点三列并列概览")
        self.assertNotEqual(debias["primary_recommendation"]["target"], "ui.swimlane_flow")

        # Zero-match fallback rotates away from already-used fork_paths
        fb1 = route_visual("xyzzy-unmatched-topic")
        fb2 = route_visual("xyzzy-unmatched-topic", used_blocks=[fb1["primary_recommendation"]["target"]])
        self.assertNotEqual(fb1["primary_recommendation"]["target"], fb2["primary_recommendation"]["target"])

        # storyline_bridge populates complementary alternatives even on explicit visual_hint & accepts design.* hints
        storyline = {
            "project_id": "v034-sl", "audience": "班子会", "decision_goal": "审定三项重点方案与责任分工",
            "pages": [
                {"id": "cover", "role": "cover", "title": "重点方案汇报"},
                {"id": "p1", "role": "argument", "title": "三项重点推进总览",
                 "claim": "三项任务并行落地需同步锁定年度节奏", "visual_hint": "house_pillars",
                 "logic_relation": "多线并行分季度年度节奏推进计划", "source": "项目台账"},
                {"id": "p2", "role": "argument", "title": "三项举措并列清单",
                 "claim": "三项举措各自独立推进需明确目标", "visual_hint": "design.parallel/columns-3",
                 "source": "项目台账"},
                {"id": "p3", "role": "debate", "title": "反方质疑与边界",
                 "claim": "严控成本上限避免流于形式", "counter_argument": "执行过重", "source": "试点数据"},
                {"id": "p4", "role": "decision", "title": "需拍板事项",
                 "claim": "本周五锁定方案并启动试点", "source": "项目台账"},
            ],
        }
        plan = plan_storyline(storyline)
        self.assertTrue(plan["valid"], plan.get("storyline_audit"))
        p1_plan = next(p for p in plan["pages"] if p["page_id"] == "p1")
        p2_plan = next(p for p in plan["pages"] if p["page_id"] == "p2")
        self.assertTrue(len(p1_plan["alternatives"]) >= 2)
        self.assertNotIn("ui.house_pillars", p1_plan["alternatives"])
        self.assertEqual(p2_plan["visual_keys"], ["template_design:design.parallel/columns-3"])
        compiled_doc, _ = compile_storyline_to_author(storyline)
        p2_authored = next(p for p in compiled_doc["pages"] if p["id"] == "p2")
        p2_vis = next(b for b in p2_authored["blocks"] if b.get("block") == "template_design")
        self.assertEqual(p2_vis["design"], "design.parallel/columns-3")

    def test_theme_pack_confidentiality_level_and_chapter_band_alignment(self):
        raw_bar = "保密级别 ☐ C3-Secret ☐ C2-Confidential ☐ C1-Internal ☐ C0-Public"
        checked = _apply_confidentiality_level(raw_bar, "C1")
        self.assertIn("☑ C1-Internal", checked)
        self.assertIn("☐ C3-Secret", checked)
        self.assertIn("☐ C2-Confidential", checked)
        self.assertIn("☐ C0-Public", checked)

        doc = {
            "schema_version": "0.1", "project_id": "v034-conf-band", "revision": 1,
            "brief": {
                "audience": "管理层",
                "theme_pack": _minimal_theme_pack(raw_bar),
                "confidentiality_level": "C1",
            },
            "sources": [], "facts": {},
            "pages": [{
                "id": "b00-divider", "kind": "layout", "intent": "section", "page_role": "divider", "section": "backup",
                "blocks": [{
                    "id": "bdiv", "block": "template_design", "design": "design.chapter/band",
                    "include_heading": False,
                    "content": {"title": "备查材料", "chapter_number": "BACKUP", "description": "备查材料与细项支撑"},
                }],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v034-conf-") as td:
            out_dir = Path(td) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            svg_text = (out_dir / "svg_output" / "01_b00-divider.svg").read_text(encoding="utf-8")
            self.assertIn("☑ C1-Internal", svg_text)
            # Check BACKUP and description are flush-left aligned (no ~18px indent bug!)
            root = ET.fromstring(svg_text)
            xs = {}
            for el in root.iter():
                if el.tag.rsplit("}", 1)[-1] == "text":
                    txt = "".join(el.itertext()).strip()
                    if txt == "BACKUP":
                        xs["num"] = float(el.get("x") or 0)
                    elif txt == "备查材料与细项支撑":
                        xs["desc"] = float(el.get("x") or 0)
            self.assertIn("num", xs)
            self.assertIn("desc", xs)
            self.assertLessEqual(abs(xs["num"] - xs["desc"]), 2.0, xs)


if __name__ == "__main__":
    unittest.main()
