"""Verification tests for Prism Glacier skin, remodeled templates, and Interactive Illustration Proposal Gate."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


class PrismGlacierSkinTests(unittest.TestCase):
    def test_prism_starters_normalized_and_classic_palette_lock_intact(self):
        from presentation_palette import palette_catalog
        from presentation_ui_styles import CUSTOM_SKIN_STARTERS, normalize_custom_skin

        # Hard invariant locked by test_phase2_dual_track.py
        self.assertEqual([p["id"] for p in palette_catalog()], ["classic"])

        for key in ("prism_glacier", "prism_obsidian", "prism_emerald"):
            self.assertIn(key, CUSTOM_SKIN_STARTERS)
            norm = normalize_custom_skin(key)
            self.assertEqual(norm["name"], key)
            self.assertIn("backdrop", norm)
            self.assertEqual(norm["backdrop"]["kind"], "ddg_lowpoly")
            self.assertEqual(norm["backdrop"]["facets"], 140)
            self.assertEqual(len(norm["backdrop"]["quad_palette"]), 4)
            self.assertEqual(norm["geometry"]["style_archetype"], "faceted_architectural")
            self.assertEqual(norm["palette_overrides"]["surface"], "#FFFFFF")
            self.assertEqual(norm["table"]["base_variant"], "booktabs_academic")
            self.assertEqual(norm["flow"]["curve_mode"], "kappa")

        # Locked corporate Theme Pack must suppress palette_overrides, cover backdrop, AND blue-ice morphology
        locked = normalize_custom_skin("prism_glacier", has_locked_theme_pack=True)
        self.assertNotIn("palette_overrides", locked)
        self.assertNotIn("backdrop", locked)
        self.assertNotIn("morphology", locked.get("geometry") or {})
        self.assertTrue(locked["theme_pack_locked"])
        self.assertIn("table", locked)

        glacier = normalize_custom_skin("prism_glacier")
        self.assertEqual(glacier["geometry"].get("morphology"), "prism_blue_ice")
        self.assertEqual(len(glacier["geometry"].get("facet_stops") or []), 6)

    def test_prism_glacier_auto_morphological_dispatch_all_6_blocks_end_to_end(self):
        import ppt_runtime
        from presentation_compiler import build_project

        author = {
            "schema_version": "0.1",
            "project_id": "prism-glacier-morphology-e2e",
            "revision": 1,
            "brief": {
                "audience": "管理层",
                "palette_id": "classic",
                "design_profile": "report-14pt",
                "custom_skin": "prism_glacier",
            },
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-cards",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "四大文化协同落地", "takeaway": "以中心冰原核芯驱动四维放射棱片"},
                        {
                            "id": "cg1", "block": "card_grid", "core_title": "破晓核心", "core_subtitle": "四大文化底座",
                            "items": [
                                {"badge": "核心突破", "title": "问题文化", "detail": "直面漏洞与断点，先查制度背后的真根因。", "highlight": True},
                                {"badge": "外部标尺", "title": "对标文化", "detail": "横向对标主流车企与互联网防护实践。"},
                                {"badge": "跨部破题", "title": "奋斗文化", "detail": "打通 AI、安全与业务边界形成闭环。"},
                                {"badge": "价值验证", "title": "战功文化", "detail": "以可验证业务成果作为唯一验收标尺。"},
                            ],
                        },
                    ],
                },
                {
                    "id": "p2-steps",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "四阶段算力跃迁路线", "takeaway": "折光带逐季抬升强化拐点势能"},
                        {
                            "id": "st1", "block": "step_sequence",
                            "steps": [
                                {"badge": "Q1 · 筑基", "title": "底盘冻结", "metric": "100% 入池", "items": ["冻结编码与限额口径"]},
                                {"badge": "Q2 · 协同", "title": "动态流转", "metric": "审批 -60%", "items": ["R1 联络员直通审批"]},
                                {"badge": "Q3 · 拐点", "title": "算力跃迁", "metric": "降本 38%", "tone": "focus", "items": ["腾挪 827 万支持 3k 档"]},
                                {"badge": "Q4 · 稳态", "title": "价值闭环", "metric": "ROI 2.4x", "items": ["形成可复用经营模板"]},
                            ],
                        },
                    ],
                },
                {
                    "id": "p3-house",
                    "kind": "layout",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "title": "2027 全渠道智能经营战略屋", "takeaway": "双峰冰山棱冠统领三根外展晶体扶壁"},
                        {
                            "id": "hp1", "block": "house_pillars",
                            "roof": {"title": "2027 全渠道智能经营北极星", "subtitle": "增长提速 · 交付提效 · 口径统一"},
                            "pillars": [
                                {"title": "产研协同提速", "items": ["需求与测试前移", "核心模块复用 75%"]},
                                {"title": "私域获客转化", "highlight": True, "items": ["矩阵承接 42% 线索", "高意向 24h 跟进"]},
                                {"title": "算力指标治理", "items": ["冻结单一事实源", "AI 点数三档配额"]},
                            ],
                            "foundation": {"title": "共享技术底座", "items": ["零信任安全", "云原生算力", "全链路审计"]},
                        },
                    ],
                },
                {
                    "id": "p4-fork",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h4", "block": "slide_header", "title": "动态三档管控避免合同池提前耗尽", "takeaway": "斜切晶棱折射两条截然不同的业务路径"},
                        {
                            "id": "fp1", "block": "fork_paths",
                            "source": {"label": "年包 2,000 万点 · 覆盖 7,300 人", "detail": "均摊 227 点但自然消耗高达 616 点"},
                            "cause": {"title": "关键分水岭", "detail": "是否启用动态限额"},
                            "paths": [
                                {"label": "推荐路径 · 动态三档", "outcome": "月耗腰斩至 211–240 万点", "detail": "88.4% 活跃用户无感，R1 联络员承接提额", "tone": "recommend"},
                                {"label": "不作为后果 · 放任消耗", "outcome": "按 449 万/月提前耗尽", "detail": "一刀切 227 点则频繁中断高频办公体验", "tone": "risk"},
                            ],
                        },
                    ],
                },
                {
                    "id": "p5-onion",
                    "kind": "layout",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "h5", "block": "slide_header", "title": "三层正六棱晶架构贯穿引擎与交付", "takeaway": "外环 60° 晶格稳住秩序，偏心核芯锁定事实底盘"},
                        {
                            "id": "on1", "block": "onion_layers",
                            "layers": [
                                {"label": "外层 · 场景触达", "title": "多语言高管汇报与盲读验收", "detail": "中英文自适应叙事与独立审计员验收"},
                                {"label": "中层 · 能力编排", "title": "视觉路由与形态皮肤派发", "detail": "按认知任务自动匹配图/表/图示形态"},
                                {"label": "核心层", "metric": "事实引擎", "title": "单一事实源与原生渲染内核", "detail": "锁定口径计算与 100% DrawingML 编译", "tone": "focus"},
                            ],
                        },
                    ],
                },
                {
                    "id": "p6-matrix",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "h6", "block": "slide_header", "title": "以 45° 旋正菱晶锁定四象限优先级", "takeaway": "聚焦高价值高确定性 P0 动作立即止血"},
                        {
                            "id": "vm1", "block": "value_matrix",
                            "rows": ["高业务价值", "长期孵化价值"],
                            "cols": ["高组织改造阻力", "高落地确定性"],
                            "core_title": "优先级",
                            "core_subtitle": "决策晶核",
                            "cells": [
                                {"row": 0, "col": 0, "badge": "P1 · 专项攻坚", "title": "E3 降级腾挪 827 万", "items": ["跨部门联合评审锁定续约"]},
                                {"row": 0, "col": 1, "badge": "P0 · 立即推进", "title": "动态三档管控落地", "tone": "focus", "items": ["30 天内止血超池风险"]},
                                {"row": 1, "col": 0, "badge": "暂缓观察", "title": "自建私有大模型集群", "items": ["资本开支大待用量稳定评估"]},
                                {"row": 1, "col": 1, "badge": "P2 · 速赢", "title": "全员 AI 安全通识培训", "items": ["零额外采购成本快速铺开"]},
                            ],
                        },
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            pptx_path = Path(td) / "morph6.pptx"
            build_project(author, out_dir, geometry_policy="computed", for_audience=False)
            chk = ppt_runtime.check_project(out_dir, out_dir / "tokens.json")
            self.assertEqual(chk.get("status"), "pass", f"check_project failed: {chk}")
            exp = ppt_runtime.export_project(out_dir, pptx_path, out_dir / "tokens.json")
            self.assertEqual(exp.get("status"), "pass", f"export_project failed: {exp}")
            with zipfile.ZipFile(pptx_path, "r") as zf:
                for idx in range(1, 7):
                    xml = zf.read(f"ppt/slides/slide{idx}.xml").decode("utf-8")
                    self.assertGreaterEqual(xml.count("<a:gradFill"), 8, f"slide {idx} missing native gradFill morphology")
                    self.assertNotIn("svgBlip", xml, f"slide {idx} must be 100% native DrawingML without svgBlip")

    def test_classic_skin_does_not_activate_prism_morphology(self):
        from presentation_ui_blocks import expand_ui_blocks_in_page

        page = {
            "id": "p-classic",
            "kind": "layout",
            "intent": "analysis",
            "blocks": [
                {
                    "id": "cg", "block": "card_grid",
                    "items": [
                        {"title": "一", "detail": "甲"},
                        {"title": "二", "detail": "乙"},
                        {"title": "三", "detail": "丙"},
                        {"title": "四", "detail": "丁"},
                    ],
                }
            ],
        }
        expanded, _ = expand_ui_blocks_in_page(page, tokens=None)
        serialized = json.dumps(expanded, ensure_ascii=False)
        self.assertNotIn("prism_radial_shards", serialized)

    def test_hero_backdrop_auto_synthesizes_native_140_facet_ddg_pptx(self):
        import ppt_runtime
        from presentation_compiler import build_project

        author = {
            "schema_version": "0.1",
            "project_id": "prism-glacier-smoke",
            "revision": 1,
            "brief": {
                "audience": "管理层",
                "palette_id": "classic",
                "design_profile": "report-14pt",
                "custom_skin": "prism_glacier",
            },
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p0-cover",
                    "kind": "layout",
                    "intent": "cover",
                    "page_role": "cover",
                    "blocks": [
                        {
                            "id": "hero",
                            "block": "hero_backdrop",
                            "eyebrow": "HTR DESIGN SYSTEM · 棱镜冰川",
                            "headline": "2027 数字化与智能经营战略蓝图",
                            "subtitle": "140 面 DDG 原生低多边形渐变封面与极简纯白正文规范验证",
                            "metrics": [
                                {"value": "140 面", "label": "原生可编辑三角面"},
                                {"value": "0 贴图", "label": "100% DrawingML"},
                            ],
                            "scrim_side": "left",
                            "scrim_ratio": 0.56,
                            "height": 620,
                        }
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            pptx_path = Path(td) / "prism_glacier.pptx"
            build_project(author, out_dir, geometry_policy="computed", for_audience=True)
            chk = ppt_runtime.check_project(out_dir, out_dir / "tokens.json")
            self.assertEqual(chk.get("status"), "pass", f"check_project failed: {chk}")
            exp = ppt_runtime.export_project(out_dir, pptx_path, out_dir / "tokens.json")
            self.assertEqual(exp.get("status"), "pass", f"export_project failed: {exp}")
            self.assertTrue(pptx_path.exists())
            with zipfile.ZipFile(pptx_path, "r") as zf:
                slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
                # Native DrawingML gradFill facets emitted directly (not raster/svgBlip fallback!)
                grad_count = slide_xml.count("<a:gradFill")
                self.assertGreaterEqual(grad_count, 80, f"expected >=80 native <a:gradFill> facets, got {grad_count}")
                self.assertNotIn("svgBlip", slide_xml)


class RemodeledTemplatesTests(unittest.TestCase):
    def test_house_pillars_prism_architectural_and_height_reflow(self):
        from presentation_ui_diagrams import diagram_colors
        from presentation_ui_topologies import house_pillars_svg

        colors = {
            **diagram_colors(dark="#0C1834", accent="#125EA8", surface="#F2F7FC", line="#C9D8E6"),
            "accent_light": "#3898D6",
            "_skin_geometry": {"style_archetype": "faceted_architectural"},
        }
        spec = {
            "roof": {"title": "2027 集团数字化战略屋", "subtitle": "以棱镜建筑美学呈现目标、支柱与底座"},
            "beam": {"title": "统一治理机制 · 全链路指标穿透"},
            "pillars": [
                {"title": "全域获客增长", "highlight": True, "items": ["私域内容转化", "线索自动分级"]},
                {"title": "精益产研协同", "items": ["研发周期压降", "质量前移拦截"]},
                {"title": "数据智能经营", "items": ["指标单一事实源", "实时预警闭环"]},
            ],
            "foundation": {"title": "共享数据与安全底座", "items": ["主数据治理", "零信任安全", "云原生算力"]},
            "side_rail": {"title": "组织保障", "items": ["季度复盘", "预算挂钩"]},
        }
        # Auto-activates prism_architectural under prism_glacier geometry
        svg, w, h = house_pillars_svg(spec, colors)
        self.assertIn('data-htr-house-variant="prism_architectural"', svg)
        self.assertIn("rfacet", svg)
        self.assertIn("rcrest", svg)
        self.assertIn("pisep", svg)
        self.assertIn("pitick", svg)
        # Tight vertical height reflow still succeeds cleanly
        svg_tight, _, h_tight = house_pillars_svg({**spec, "_joint_height": 340}, colors)
        self.assertLessEqual(h_tight, 345)
        self.assertIn('data-htr-house-variant="prism_architectural"', svg_tight)

    def test_radial_focus_map_orbital_burst_and_asymmetric_spotlight(self):
        from presentation_ui_diagrams import diagram_colors
        from presentation_ui_gaze import render_radial_focus_map
        from presentation_ui_blocks import expand_ui_blocks_in_page

        colors = {
            **diagram_colors(dark="#0C1834", accent="#125EA8", surface="#F2F7FC", line="#C9D8E6"),
            "accent_light": "#3898D6",
        }
        base_spec = {
            "center": {"title": "全域增长中枢", "metric": "目标 120 万线索"},
            "branches": [
                {"name": "内容私域矩阵", "share": "42%", "metric": "50.4 万", "note": "核心攻坚主引擎", "highlight": True},
                {"name": "直营体验网络", "share": "26%", "metric": "31.2 万", "note": "覆盖核心商圈"},
                {"name": "老客口碑裂变", "share": "19%", "metric": "22.8 万", "note": "低成本高信任"},
                {"name": "生态联名导流", "share": "13%", "metric": "15.6 万", "note": "充换电场景联动"},
            ],
        }
        svg_orb, _, _ = render_radial_focus_map({**base_spec, "variant": "orbital_burst"}, colors)
        self.assertIn('data-htr-radial-variant="orbital_burst"', svg_orb)
        self.assertIn("orb3", svg_orb)
        self.assertIn("hfacet", svg_orb)
        self.assertIn("<polygon", svg_orb)

        svg_spot, _, _ = render_radial_focus_map({**base_spec, "variant": "asymmetric_spotlight"}, colors)
        self.assertIn('data-htr-radial-variant="asymmetric_spotlight"', svg_spot)

        # hub_spoke delegates smoothly to orbital_burst when variant="orbital_burst"
        page = {
            "id": "p-hub",
            "kind": "layout",
            "intent": "analysis",
            "blocks": [
                {
                    "id": "hs1",
                    "block": "hub_spoke",
                    "variant": "orbital_burst",
                    "hub": {"title": "营销中台", "detail": "全渠道协同"},
                    "spokes": [
                        {"title": "短视频种草", "share": "45%", "detail": "核心流量池", "highlight": True},
                        {"title": "线下体验店", "share": "30%", "detail": "试驾转化"},
                        {"title": "老客裂变", "share": "25%", "detail": "复购推荐"},
                    ],
                }
            ],
        }
        expanded, _ = expand_ui_blocks_in_page(page, tokens=None)
        serialized = json.dumps(expanded, ensure_ascii=False)
        self.assertIn('data-htr-radial-variant=\\"orbital_burst\\"', serialized)

    def test_onion_layers_smooth_bezier_leaders(self):
        from presentation_ui_diagrams import diagram_colors
        from presentation_ui_topologies_ext import onion_layers_svg

        colors = diagram_colors(dark="#0C1834", accent="#125EA8", surface="#F2F7FC", line="#C9D8E6")
        spec = {
            "layers": [
                {"label": "外圈 · 全量市场", "metric": "4,200 家", "detail": "覆盖全国 5 大区域历史客户"},
                {"label": "中圈 · 活跃主体", "metric": "2,860 家", "detail": "近 12 个月产生开票交易"},
                {"label": "一期核心盘", "metric": "1,120 家", "detail": "首批默认并表优先切入", "tone": "focus"},
            ]
        }
        svg, w, h = onion_layers_svg(spec, colors)
        self.assertGreater(w, 0)
        self.assertGreater(h, 0)
        # Smooth cubic Bezier S-curve leaders instead of staircase 3-line segments
        self.assertIn("<path d=\"M ", svg)
        self.assertIn(" C ", svg)
        self.assertIn('stroke-dasharray="4,3"', svg)


class IllustrationProposalGateTests(unittest.TestCase):
    def test_router_registers_editorial_illustration_blocks(self):
        from presentation_visual_router import ROUTING_RULES, route_visual

        targets = {r["target"] for r in ROUTING_RULES}
        for blk in ("ui.hero_backdrop", "ui.editorial_split", "ui.annotated_illustration", "ui.spot_card_grid"):
            self.assertIn(blk, targets)

        routed_cover = route_visual("棱镜冰川低多边形封面底图，发布会开场视觉海报")
        self.assertEqual(routed_cover["primary_recommendation"]["target"], "ui.hero_backdrop")
        self.assertEqual(routed_cover["illustration_proposal"]["mode"], "proactive_recommend")

    def test_executive_dense_triggers_interactive_proposal_gate(self):
        from presentation_visual_router import evaluate_illustration_proposal, route_visual

        res = evaluate_illustration_proposal(
            "高管季度战略评审汇报：本页信息量非常密集，包含多维协同机制、架构全景与转型痛点拆解",
            audience_profile="executive",
            density="dense",
        )
        self.assertEqual(res["mode"], "propose_to_user_before_inserting")
        self.assertFalse(res["silent_insert_allowed"])
        self.assertTrue(res["requires_user_confirmation"])
        self.assertIn("信息量比较密集", res["user_proposal_prompt"])
        self.assertIn("增加些缓冲", res["user_proposal_prompt"])
        self.assertGreaterEqual(len(res["style_candidates"]), 2)

        # Also exposed inside route_visual()
        routed = route_visual(
            "高管季度汇报：复杂架构全景与多部门协同机制，信息密集需要缓冲",
            audience_profile="executive",
            density="dense",
        )
        self.assertEqual(routed["illustration_proposal"]["mode"], "propose_to_user_before_inserting")
        self.assertTrue(routed["illustration_proposal"]["requires_user_confirmation"])

    def test_marketing_proactive_and_accounting_forbidden(self):
        from presentation_visual_router import evaluate_illustration_proposal

        mkt = evaluate_illustration_proposal("新品营销推广宣传活动方案，展现品牌亮点与获客传播")
        self.assertEqual(mkt["mode"], "proactive_recommend")
        self.assertTrue(mkt["silent_insert_allowed"])
        self.assertFalse(mkt["requires_user_confirmation"])

        fin = evaluate_illustration_proposal("2026 年度财务对账核算表与发票台账逐笔核对")
        self.assertEqual(fin["mode"], "forbidden")
        self.assertFalse(fin["silent_insert_allowed"])

        locked = evaluate_illustration_proposal("企业年终发布封面", has_theme_pack=True, page_role="cover")
        self.assertEqual(locked["mode"], "forbidden")


if __name__ == "__main__":
    unittest.main()
