"""Unit & Integration Tests for Whole-Canvas Point-Vector Field, Dual-Graph Intent Audit,
Causal Vector Inversion, Slot-Height Adaptability, and Evidence Citation Fix (v1.5.0).
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
for p in (SHARED_SCRIPTS, HTR_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import evidence_fidelity as ef  # noqa: E402
import point_vector_field as pvf  # noqa: E402
import presentation_ui_topologies as ui_topo  # noqa: E402
import presentation_zero_path as pzp  # noqa: E402
import saliency_gate as sg  # noqa: E402


class PointVectorDarkLineTests(unittest.TestCase):
    def test_2x2_checkerboard_default_tl_and_semantic_flip(self):
        def _make_nodes(bind_bl: bool) -> list[pvf.PointNode]:
            return [
                pvf.PointNode(
                    "tl_text", "左上说明", 70, 118, 605, 365, modality="text",
                    meta={"full_text": "见左下图：9 月高峰 4.49M 触发限流" if bind_bl else "常规说明文本"},
                ),
                pvf.PointNode("tr_chart", "右上图表", 675, 118, 1210, 365, modality="chart"),
                pvf.PointNode("bl_chart", "左下图表", 70, 400, 605, 645, modality="chart"),
                pvf.PointNode("br_text", "右下说明", 675, 400, 1210, 645, modality="text"),
            ]

        # Case A: neutral 2x2 -> TL default origin, diagonals TL->BR and TR->BL, X-crossing flagged
        res_a = pvf.solve_point_vector_field(_make_nodes(False), [], check_intent_gravity=False)
        self.assertEqual(res_a["anchor_id"], "tl_text")
        self.assertEqual(res_a["anchor_mode"], "top_left_default")
        codes_a = {d["code"] for d in res_a["diagnostics"]}
        self.assertIn("PV_DARKLINE_X_CROSSING", codes_a)
        self.assertIn("PV_ORPHAN_ISLAND_DISCONNECT", codes_a)
        self.assertEqual(res_a["priority_chain"][0], "1:tl_text(text)")

        # Case B: TL semantically binds BL -> BL priority rises ahead of TR and unifies components
        res_b = pvf.solve_point_vector_field(_make_nodes(True), [], check_intent_gravity=False)
        self.assertEqual(res_b["anchor_id"], "tl_text")
        self.assertEqual(res_b["aesthetic"]["components"], 1)
        chain_ids = [item.split(":")[1].split("(")[0] for item in res_b["priority_chain"]]
        self.assertLess(chain_ids.index("bl_chart"), chain_ids.index("tr_chart"))
        codes_b = {d["code"] for d in res_b["diagnostics"]}
        self.assertIn("PV_DARKLINE_X_CROSSING", codes_b)
        self.assertNotIn("PV_ORPHAN_ISLAND_DISCONNECT", codes_b)

    def test_pyramid_contour_slope_and_venn3_radial_tension(self):
        # Pyramid: 4 monotonically widening tiers -> contour_slope bottom->apex, single connected component
        pyr_nodes = [
            pvf.PointNode("p1", "顶层战略", 520, 125, 760, 235, modality="diagram_node", meta={"is_pyramid_tier": True}),
            pvf.PointNode("p2", "中层能力", 410, 245, 870, 365, modality="diagram_node", meta={"is_pyramid_tier": True}),
            pvf.PointNode("p3", "业务流程", 300, 375, 980, 495, modality="diagram_node", meta={"is_pyramid_tier": True}),
            pvf.PointNode("p4", "底座基础", 190, 505, 1090, 625, modality="diagram_node", meta={"is_pyramid_tier": True}),
        ]
        res_p = pvf.solve_point_vector_field(pyr_nodes, [], check_intent_gravity=False)
        self.assertEqual(res_p["anchor_mode"], "pyramid_apex")
        self.assertEqual(res_p["aesthetic"]["components"], 1)
        self.assertIn("contour_slope", res_p["implicit_kinds"])
        self.assertEqual(res_p["diagnostics"], [])

        # 3 intersecting circles -> unified intersection core + outward radial vectors ("强张力·中心放射")
        r = 155.0
        venn_nodes = [
            pvf.PointNode("v1", "技能", 640 - r, 290 - r, 640 + r, 290 + r, modality="diagram_node", is_circle=True, radius=r),
            pvf.PointNode("v2", "知识库", 549 - r, 448 - r, 549 + r, 448 + r, modality="diagram_node", is_circle=True, radius=r),
            pvf.PointNode("v3", "合规", 731 - r, 448 - r, 731 + r, 448 + r, modality="diagram_node", is_circle=True, radius=r),
        ]
        res_v = pvf.solve_point_vector_field(venn_nodes, [], check_intent_gravity=False)
        self.assertEqual(res_v["anchor_mode"], "radial_intersection_core")
        self.assertIn("radial_centroid", res_v["implicit_kinds"])
        self.assertIn("强张力", res_v["aesthetic"]["tension"])
        self.assertEqual(res_v["diagnostics"], [])


class DualGraphIntentAndCausalAuditTests(unittest.TestCase):
    def test_catches_head_heavy_buried_goal_mismatch(self):
        # 6 large evidence case cards on top (76% area) + thin goal banner squashed at bottom (y=540, 22% area)
        nodes = [
            pvf.PointNode("c1", "宝马案例", 50, 100, 610, 196, modality="diagram_node", meta={"full_text": "采购质量 宝马案例 8D 根因初析"}),
            pvf.PointNode("c2", "长城案例", 50, 206, 610, 302, modality="diagram_node", meta={"full_text": "客户服务 长城案例 实测提效 50%"}),
            pvf.PointNode("c3", "博世案例", 50, 312, 610, 408, modality="diagram_node", meta={"full_text": "制造维护 博世案例 设备预警"}),
            pvf.PointNode("c4", "财务入侵", 670, 100, 1230, 196, modality="diagram_node", meta={"full_text": "网安 财务入侵 失款 1800 万事故"}),
            pvf.PointNode("c5", "境外泄密", 670, 206, 1230, 302, modality="diagram_node", meta={"full_text": "信安 境外泄密 国安部通报事故"}),
            pvf.PointNode("c6", "违规翻墙", 670, 312, 1230, 408, modality="diagram_node", meta={"full_text": "网安 违规翻墙 罚没 105.8 万事故"}),
            pvf.PointNode("goal", "宣传目标", 50, 496, 1230, 588, modality="banner", meta={"full_text": "AI 党建工作小组宣传目标：正向推广与安全宣贯"}),
        ]
        res = pvf.solve_point_vector_field(nodes, [], check_intent_gravity=True)
        codes = {d["code"] for d in res["diagnostics"]}
        self.assertIn("PV_INTENT_VISUAL_GRAVITY_MISMATCH", codes)
        self.assertEqual(res["intent_alignment"]["status"], "MISMATCH")

    def test_catches_causal_vector_inversion_vs_convergent_and_undirected(self):
        def _build_radial(edge_mode: str) -> dict:
            hub = pvf.PointNode(
                "hub_goal", "工作小组宣传目标", 445, 138, 835, 592,
                modality="hub", contrast_pop=0.68,
                meta={"full_text": "AI 党建工作小组核心目标与行动方案"},
            )
            c1 = pvf.PointNode("c1", "宝马案例", 50, 148, 372, 274, modality="diagram_node", meta={"full_text": "宝马案例 8D 根因初析"})
            c2 = pvf.PointNode("c2", "长城案例", 50, 304, 372, 430, modality="diagram_node", meta={"full_text": "长城案例 客服实测提效"})
            c3 = pvf.PointNode("c3", "财务入侵", 908, 148, 1230, 274, modality="diagram_node", meta={"full_text": "财务入侵 失款事故案例"})
            c4 = pvf.PointNode("c4", "境外泄密", 908, 304, 1230, 430, modality="diagram_node", meta={"full_text": "境外泄密 事故通报案例"})
            vecs = []
            for c in (c1, c2, c3, c4):
                if edge_mode == "outward_inverted":
                    vecs.append(pvf.VectorEdge(hub.id, c.id, hub.cx, hub.cy, c.cx, c.cy, "explicit", "arrow"))
                elif edge_mode == "inward_causal":
                    vecs.append(pvf.VectorEdge(c.id, hub.id, c.cx, c.cy, hub.cx, hub.cy, "explicit", "arrow"))
                else:
                    vecs.append(pvf.VectorEdge(hub.id, c.id, hub.cx, hub.cy, c.cx, c.cy, "explicit", "radial_spoke"))
            return pvf.solve_point_vector_field([hub, c1, c2, c3, c4], vecs, check_intent_gravity=True)

        # 1. Outward causal arrows Goal -> Historical Cases: aligned gravity, BUT causal inversion caught!
        r_inv = _build_radial("outward_inverted")
        self.assertEqual(r_inv["intent_alignment"]["status"], "ALIGNED")
        self.assertIn("PV_CAUSAL_VECTOR_INVERSION", {d["code"] for d in r_inv["diagnostics"]})

        # 2. Inward convergent arrows Cases -> Goal: aligned gravity AND valid causality -> CLEAN!
        r_in = _build_radial("inward_causal")
        self.assertEqual(r_in["intent_alignment"]["status"], "ALIGNED")
        self.assertNotIn("PV_CAUSAL_VECTOR_INVERSION", {d["code"] for d in r_in["diagnostics"]})

        # 3. Undirected spokes Hub -- Cases (template-style): aligned gravity AND zero causal inversion -> CLEAN!
        r_sp = _build_radial("undirected_spoke")
        self.assertEqual(r_sp["intent_alignment"]["status"], "ALIGNED")
        self.assertNotIn("PV_CAUSAL_VECTOR_INVERSION", {d["code"] for d in r_sp["diagnostics"]})


class SvgCheckSlotHeightAndCitationTests(unittest.TestCase):
    def test_check_svg_blocks_backwards_arrows_and_warns_static_hexagons(self):
        # Exact GLM S10 bug: 3 blue triangles pointing LEFT (tip x=278 < base x=318) between L->R boxes
        bad_cycle_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 250">'
            '<rect x="40" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
            '<rect x="330" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
            '<rect x="620" y="30" width="230" height="92" fill="#F4F5F6" stroke="#D8DCE0"/>'
            '<polygon points="278,76 318,58 318,94" fill="#0077C8"/>'
            '<polygon points="568,76 608,58 608,94" fill="#0077C8"/>'
            '<text x="155" y="75" font-size="20" text-anchor="middle">问题文化</text>'
            '<text x="445" y="75" font-size="20" text-anchor="middle">对标文化</text>'
            '<text x="735" y="75" font-size="20" text-anchor="middle">奋斗文化</text>'
            '</svg>'
        )
        rep_bad = pzp.inspect_svg_governance(bad_cycle_svg, slot_width=1180, slot_height=250)
        self.assertFalse(rep_bad["valid"])
        self.assertGreaterEqual(rep_bad["vector_error_count"], 1)
        self.assertEqual(rep_bad["vector_errors"][0]["code"], "PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT")

        # Flipping tips to point RIGHT (tip x=318 > base x=278) passes cleanly!
        good_cycle_svg = bad_cycle_svg.replace("278,76 318,58 318,94", "318,76 278,58 278,94").replace("568,76 608,58 608,94", "608,76 568,58 568,94")
        rep_good = pzp.inspect_svg_governance(good_cycle_svg, slot_width=1180, slot_height=250)
        self.assertTrue(rep_good["valid"], rep_good)
        self.assertEqual(rep_good["vector_error_count"], 0)

        # GLM S7 bug: symmetric double-pointed static hexagons with 0 arrows -> warning
        hex_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 132">'
            '<polygon points="24,66 44,36 400,36 420,66 400,96 44,96" fill="#F4F5F6" stroke="#D8DCE0"/>'
            '<polygon points="430,66 450,36 806,36 826,66 806,96 450,96" fill="#EAF2F8" stroke="#0077C8"/>'
            '<text x="222" y="70" font-size="18" text-anchor="middle">一、原料</text>'
            '<text x="628" y="70" font-size="18" text-anchor="middle">二、建库</text>'
            '</svg>'
        )
        rep_hex = pzp.inspect_svg_governance(hex_svg, slot_width=1180, slot_height=132)
        self.assertGreaterEqual(rep_hex["vector_warning_count"], 1)
        self.assertEqual(rep_hex["vector_warnings"][0]["code"], "PV_STATIC_HEXAGON_NO_FLOW")

    def test_chevron_and_cycle_loop_adapt_to_compact_slot_height(self):
        colors = {
            "primary": "#1D4263", "dark": "#333F48", "accent": "#0077C8", "risk": "#CB333B",
            "white": "#FFFFFF", "rule": "#CBD5E1", "line": "#94A3B8", "surface": "#F8FAFC",
            "text": "#111827", "muted": "#64748B", "font": "Microsoft YaHei", "card_radius": 0,
        }
        chev_spec = {
            "_slot_width": 1180,
            "stages": [
                {"title": "第一步", "items": ["收集台账"]},
                {"title": "第二步", "items": ["规则初查"]},
                {"title": "第三步", "items": ["输出提醒"]},
            ],
        }
        _, _, h_default = ui_topo.chevron_flow_svg(dict(chev_spec), colors)
        _, _, h_compact = ui_topo.chevron_flow_svg({**chev_spec, "_slot_height": 180}, colors)
        self.assertLess(h_compact, h_default)
        self.assertLessEqual(h_compact, 190)

        cyc_spec = {
            "_slot_width": 1180,
            "center": {"title": "核心"},
            "stages": [
                {"title": "问题"}, {"title": "对标"}, {"title": "奋斗"}, {"title": "战功"},
            ],
        }
        _, _, cyc_default = ui_topo.cycle_loop_svg(dict(cyc_spec), colors)
        _, _, cyc_compact = ui_topo.cycle_loop_svg({**cyc_spec, "_slot_height": 340}, colors)
        self.assertLess(cyc_compact, cyc_default)

    def test_internal_slide_crossref_not_flagged_as_invalid_source_pdf_page(self):
        src_pages = {1: "2026年总投入为100万元。"}
        # Internal slide footer reference should NOT trigger invalid_page_citation
        r_internal = ef.audit_chinese_financial_evidence(src_pages, "案例来源见第 7 页页脚，2026年投入100万元。")
        self.assertNotIn("invalid_page_citation", r_internal["error_types"])

        # Explicit source-PDF page citation [p.99] or 年报第99页 MUST still be caught
        r_pdf = ef.audit_chinese_financial_evidence(src_pages, "2026年投入100万元[p.99]。")
        self.assertIn("invalid_page_citation", r_pdf["error_types"])
        r_cn_pdf = ef.audit_chinese_financial_evidence(src_pages, "据年报第 99 页披露，2026年投入100万元。")
        self.assertIn("invalid_page_citation", r_cn_pdf["error_types"])

    def test_saliency_gate_v3_embeds_point_vector_field(self):
        scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "h1--t", "type": "text", "frame": [48, 24, 900, 72], "font_size": 28, "bold": True},
                {"id": "p1--chart", "type": "chart", "asset": "chart.bar", "frame": [48, 140, 720, 460], "fill": "#0077C8"},
                {"id": "p2--box", "type": "rect", "frame": [800, 140, 420, 460], "fill": "#F3F4F6"},
            ],
        }
        res = sg.analyze_scene_saliency(scene)
        self.assertEqual(res["schema_version"], "3.0")
        self.assertIsInstance(res.get("point_vector_field"), dict)
        self.assertIn("aesthetic", res["point_vector_field"])
        self.assertIn("intent_alignment", res["point_vector_field"])

    def test_ssot_svg_parser_unification_and_gaze_ir_dual_graph_bridge(self):
        # 1. Verify saliency_gate.parse_svg_cognitive_structure no longer misses 7-vertex block arrows
        #    or polygon hexagons (delegates to SSOT point_vector_field with zero contradiction!)
        dual_arrow_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 150">'
            '<polygon points="24,75 96,39 96,61 556,61 556,89 96,89 96,111" fill="#0077C8"/>'
            '<polygon points="1156,75 1084,39 1084,61 624,61 624,89 1084,89 1084,111" fill="#CB333B"/>'
            '<rect x="552" y="45" width="76" height="60" fill="#333F48"/>'
            '<text x="590" y="83" font-size="22" text-anchor="middle">双刃剑</text>'
            '</svg>'
        )
        parsed = sg.parse_svg_cognitive_structure(dual_arrow_svg)
        self.assertGreaterEqual(parsed["arrows_count"], 2)
        self.assertEqual(parsed["flow_type"], "bilateral_symmetric")

        # 2. Verify Gaze IR (`gaze_pattern.mode="radial_focus"`) feeds directly into Dual-Graph F_intent:
        #    declaring radial_focus when visual anchor sits at top-left edge MUST fire PV_INTENT_VISUAL_GRAVITY_MISMATCH!
        off_center_scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "tl--card", "type": "rect", "frame": [50, 140, 320, 160], "fill": "#0077C8"},
                {"id": "br--card", "type": "rect", "frame": [880, 440, 320, 160], "fill": "#F3F4F6"},
            ],
        }
        sal_mismatch = sg.analyze_scene_saliency(
            off_center_scene,
            page_meta={"gaze_pattern": {"mode": "radial_focus", "entry_anchor": "center"}},
        )
        pvf_out = sal_mismatch["point_vector_field"]
        self.assertEqual(pvf_out["intent_alignment"]["status"], "MISMATCH")
        self.assertEqual(pvf_out["intent_alignment"]["intent_source"], "gaze_pattern")
        self.assertIn("PV_INTENT_VISUAL_GRAVITY_MISMATCH", pvf_out["diagnostics"])

    def test_clockwise_serpentine_return_leg_not_flagged_as_backwards_flow(self):
        import presentation_ui_playbook as pup

        spec = {
            "title": "两阶段闭环流程",
            "phase1": {
                "title": "阶段 ① · 需求对齐",
                "steps": [
                    {"title": "明确目标", "note": "对齐范围"},
                    {"title": "拆解方案", "note": "定义验收"},
                    {"title": "对抗评审", "note": "识别风险"},
                    {"title": "冻结基线", "note": "锁定清单"},
                ],
            },
            "phase2": {
                "title": "阶段 ② · 可验收小步",
                "steps": [
                    {"title": "小步实现", "note": "单点改动"},
                    {"title": "自动单测", "note": "验证断言"},
                    {"title": "独立复核", "note": "盲测验收"},
                    {"title": "回归闭环", "note": "归档留痕"},
                ],
            },
        }
        svg_text, _, _ = pup.render_two_phase_loop(spec)
        gov = pzp.inspect_svg_governance(svg_text, slot_width=900, slot_height=460)
        self.assertTrue(gov["valid"], gov)
        self.assertEqual(gov["vector_error_count"], 0)

    def test_radial_hub_with_four_symmetric_callouts_has_no_false_x_crossing(self):
        # ui.cycle_loop renders a center hub + 4 symmetric outer callout boxes (TL/TR/BL/BR):
        # similarity_pair must NOT shoot diagonal X-crossing lines straight through the center hub!
        hub = pvf.PointNode("hub", "飞书数字员工培养", 575, 220, 705, 350, modality="hub", is_circle=True, radius=65, contrast_pop=0.6)
        tl = pvf.PointNode("tl", "问题文化说明", 60, 140, 340, 210, modality="diagram_node")
        tr = pvf.PointNode("tr", "对标文化说明", 940, 140, 1220, 210, modality="diagram_node")
        bl = pvf.PointNode("bl", "战功文化说明", 60, 360, 340, 430, modality="diagram_node")
        br = pvf.PointNode("br", "奋斗文化说明", 940, 360, 1220, 430, modality="diagram_node")
        res = pvf.solve_point_vector_field([hub, tl, tr, bl, br], [], check_intent_gravity=False)
        self.assertEqual(res["anchor_mode"], "radial_hub")
        self.assertNotIn("PV_DARKLINE_X_CROSSING", {d["code"] for d in res["diagnostics"]})


if __name__ == "__main__":
    unittest.main()
