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
    def test_prism_starters_dormant_and_classic_palette_lock_intact(self):
        from presentation_palette import palette_catalog
        from presentation_ui_styles import CUSTOM_SKIN_STARTERS, _DORMANT_PRISM_SKINS, normalize_custom_skin

        # Hard invariant locked by test_phase2_dual_track.py
        self.assertEqual([p["id"] for p in palette_catalog()], ["classic"])

        # Prism Glacier family is intentionally shelved/dormant so AI does not discover or invoke it
        for key in ("prism_glacier", "prism_obsidian", "prism_emerald"):
            self.assertNotIn(key, CUSTOM_SKIN_STARTERS)
            self.assertIn(key, _DORMANT_PRISM_SKINS)
            with self.assertRaises(ValueError):
                normalize_custom_skin(key)

        # Standard industry skins remain intact and valid
        for key in ("finance_research", "executive_minimal", "industrial_engineering", "client_keynote"):
            self.assertIn(key, CUSTOM_SKIN_STARTERS)
            norm = normalize_custom_skin(key)
            self.assertEqual(norm["name"], key)

        # Locked corporate Theme Pack behavior remains intact
        locked = normalize_custom_skin("finance_research", has_locked_theme_pack=True)
        self.assertNotIn("palette_overrides", locked)
        self.assertNotIn("backdrop", locked)
        self.assertTrue(locked["theme_pack_locked"])
        self.assertIn("table", locked)

    def test_prism_morphology_dormant_for_ai_blocks(self):
        from presentation_ui_blocks import expand_ui_blocks_in_page

        page = {
            "id": "p-no-prism",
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

    def test_hero_backdrop_explicit_ddg_lowpoly_still_compiles(self):
        import ppt_runtime
        from presentation_compiler import build_project

        author = {
            "schema_version": "0.1",
            "project_id": "ddg-lowpoly-explicit-smoke",
            "revision": 1,
            "brief": {
                "audience": "管理层",
                "palette_id": "classic",
                "design_profile": "report-14pt",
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
                            "ddg_lowpoly": True,
                            "eyebrow": "HTR DESIGN SYSTEM",
                            "headline": "2027 数字化与智能经营战略蓝图",
                            "subtitle": "显式 DDG 低多边形底层引擎能力保留测试",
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
            pptx_path = Path(td) / "ddg_explicit.pptx"
            build_project(author, out_dir, geometry_policy="computed", for_audience=True)
            chk = ppt_runtime.check_project(out_dir, out_dir / "tokens.json")
            self.assertEqual(chk.get("status"), "pass", f"check_project failed: {chk}")
            exp = ppt_runtime.export_project(out_dir, pptx_path, out_dir / "tokens.json")
            self.assertEqual(exp.get("status"), "pass", f"export_project failed: {exp}")
            self.assertTrue(pptx_path.exists())
            with zipfile.ZipFile(pptx_path, "r") as zf:
                slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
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
            "variant": "prism_architectural",
            "roof": {"title": "2027 集团数字化战略屋", "subtitle": "标准高管简洁风格回退测试"},
            "beam": {"title": "统一治理机制 · 全链路指标穿透"},
            "pillars": [
                {"title": "全域获客增长", "highlight": True, "items": ["私域内容转化", "线索自动分级"]},
                {"title": "精益产研协同", "items": ["研发周期压降", "质量前移拦截"]},
                {"title": "数据智能经营", "items": ["指标单一事实源", "实时预警闭环"]},
            ],
            "foundation": {"title": "共享数据与安全底座", "items": ["主数据治理", "零信任安全", "云原生算力"]},
            "side_rail": {"title": "组织保障", "items": ["季度复盘", "预算挂钩"]},
        }
        # Prism architectural variant is dormant; must cleanly render standard executive house_pillars
        svg, w, h = house_pillars_svg(spec, colors)
        self.assertNotIn('data-htr-house-variant="prism_architectural"', svg)
        self.assertNotIn("rfacet", svg)
        self.assertNotIn("rcrest", svg)
        # Tight vertical height reflow still succeeds cleanly
        svg_tight, _, h_tight = house_pillars_svg({**spec, "_joint_height": 340}, colors)
        self.assertLessEqual(h_tight, 345)
        self.assertNotIn('data-htr-house-variant="prism_architectural"', svg_tight)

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

        routed_cover = route_visual("低多边形封面底图，发布会开场视觉海报")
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
