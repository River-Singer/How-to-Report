"""HTR v1.7.0 Tests: 4-Style Layout Eigenvalues Engine (`brief.layout_style`) & Point-Vector-Field v2."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import point_vector_field as pvf
import presentation_layout_styles as pls
import presentation_ui_blocks as pub
import presentation_zero_path as pzp
from presentation_ui_executive_diagrams import (
    render_anchor_feature_grid,
    render_bipolar_watershed,
    render_chat_with_mapping,
    render_cycle_executive_quad,
    render_equation_synthesis,
    render_rich_ipo_pipeline,
)


def _sample_4style_deck(layout_style: str) -> dict:
    pages = []
    for idx, bname in enumerate(
        ("anchor_feature_grid", "equation_synthesis", "bipolar_watershed", "cycle_loop"),
        start=1,
    ):
        ex = copy.deepcopy(pub.UI_BLOCKS[bname]["example"])
        ex["id"] = f"p{idx}-{bname}"
        pages.append({
            "id": f"p{idx}",
            "kind": "layout",
            "intent": "analysis",
            "notes": f"验证 {layout_style} 风格下的 {bname} 渲染与编辑能力。",
            "blocks": [
                {"id": f"p{idx}-h", "block": "slide_header", "kicker": f"0{idx} 样式验证", "title": f"特征值风格演示：{bname}"},
                ex,
                {"id": f"p{idx}-f", "block": "source_footer", "text": f"来源：HTR v1.7.0 四风格正交引擎验证（{layout_style}）。"},
            ],
        })
    return {
        "schema_version": "0.1",
        "project_id": f"v170-style-{layout_style}",
        "revision": 1,
        "brief": {
            "language": "zh-CN",
            "report_type": "explain",
            "discourse_profile": "zh_institutional",
            "header_mode": "zh_nominal_topic",
            "layout_style": layout_style,
            "audience": "管理层",
            "palette_id": "classic",
            "design_profile": "report-14pt",
        },
        "sources": [],
        "facts": {},
        "pages": pages,
    }


class TestV170LayoutStylesAndPvfV2(unittest.TestCase):
    def test_01_all_four_layout_styles_compile_same_author_to_native_pptx(self):
        import report_engine as re_mod
        canvas_bgs = {}
        for sid, expected_bg in (
            ("classic_grid", "#FFFFFF"),
            ("soft_capsule_bento", "#F3F6FA"),
            ("heterogeneous_topology", "#FFFFFF"),
            ("frameless_swiss", "#FAF9F5"),
        ):
            with self.subTest(layout_style=sid), tempfile.TemporaryDirectory() as td:
                td_p = Path(td)
                ap = td_p / "author.json"
                ap.write_text(json.dumps(_sample_4style_deck(sid), ensure_ascii=False, indent=2), encoding="utf-8")
                out_dir = td_p / "built"
                pptx_p = td_p / f"{sid}.pptx"
                rc = re_mod.main([
                    "build", "--input", str(ap), "--output", str(out_dir),
                    "--pptx", str(pptx_p), "--geometry-policy", "computed", "--overwrite",
                ])
                self.assertEqual(rc, 0, f"{sid}: build failed")
                self.assertTrue(pptx_p.is_file())
                self.assertGreater(pptx_p.stat().st_size, 25000)
                svg_files = sorted(out_dir.rglob("*.svg"))
                self.assertTrue(svg_files, f"{sid}: no rendered slide SVGs found in {out_dir}")
                svg1 = svg_files[0].read_text(encoding="utf-8")
                self.assertIn(f'fill="{expected_bg}"', svg1, f"{sid}: expected canvas bg {expected_bg}")
                canvas_bgs[sid] = svg1
        # Verify genuinely distinct SVG outputs across all 4 styles for identical author input
        self.assertEqual(len(set(canvas_bgs.values())), 4)

    def test_02_locked_theme_pack_never_overridden_by_layout_style(self):
        tokens = {
            "canvas": {"background": "#FFFFFF"},
            "shape": {"cardRadius": 0},
            "theme_pack": {"pack_id": "corp-locked", "allow_nonwhite_canvas": False},
        }
        res = pls.apply_layout_style(tokens, "soft_capsule_bento")
        self.assertEqual(res["canvas"]["background"], "#FFFFFF")
        self.assertEqual(res["shape"]["cardRadius"], 0)
        self.assertNotIn("layout_style", res)

    def test_03_all_six_executive_diagrams_morph_geometry_across_four_styles(self):
        renderers = [
            ("anchor_feature_grid", render_anchor_feature_grid, pub.UI_BLOCKS["anchor_feature_grid"]["example"]),
            ("equation_synthesis", render_equation_synthesis, pub.UI_BLOCKS["equation_synthesis"]["example"]),
            ("bipolar_watershed", render_bipolar_watershed, pub.UI_BLOCKS["bipolar_watershed"]["example"]),
            ("rich_ipo_pipeline", render_rich_ipo_pipeline, pub.UI_BLOCKS["input_platform_output"]["example"]),
            ("chat_with_mapping", render_chat_with_mapping, pub.UI_BLOCKS["chat_dialogue"]["example"]),
            ("cycle_executive_quad", render_cycle_executive_quad, pub.UI_BLOCKS["cycle_loop"]["example"]),
        ]
        for name, fn, ex in renderers:
            svgs = {}
            for sid in ("classic_grid", "soft_capsule_bento", "heterogeneous_topology", "frameless_swiss"):
                prof = pls.LAYOUT_STYLE_PROFILES[sid]
                svg, w, h = fn(copy.deepcopy(ex), colors={"layout_style": sid, "card_radius": prof["card_radius"]})
                gov = pzp.inspect_svg_governance(
                    svg,
                    slot_width=min(1180.0, w),
                    slot_height=min(560.0, h),
                    card_radius=float(prof["card_radius"]),
                )
                self.assertTrue(gov.get("valid"), f"{name}/{sid} failed governance: {gov.get('fix_hints')}")
                svgs[sid] = svg
            self.assertEqual(len(set(svgs.values())), 4, f"{name} must produce 4 distinct style outputs")
            # True geometric grammar checks
            self.assertIn('rx="18"', svgs["soft_capsule_bento"], f"{name}: bento must use rx=18 cards")
            self.assertIn("<polygon", svgs["heterogeneous_topology"], f"{name}: heterogeneous must use chamfer/poly geometry")
            self.assertIn("<line", svgs["frameless_swiss"], f"{name}: frameless_swiss must use crisp hairlines")

    def test_04_pvf_v2_field_physics_whitespace_vcom_and_crowding(self):
        # Airy frameless layout: 2 spaced nodes
        airy_nodes = [
            pvf.PointNode("n1", "要点一", 80, 160, 560, 320, modality="text"),
            pvf.PointNode("n2", "要点二", 680, 160, 1160, 320, modality="text"),
        ]
        r_airy = pvf.solve_point_vector_field(airy_nodes, [], layout_style="frameless_swiss", check_intent_gravity=False)
        self.assertEqual(r_airy["schema_version"], "2.0")
        self.assertGreater(r_airy["field_physics"]["whitespace_ratio"], 0.45)
        self.assertEqual(r_airy["field_physics"]["breathing_grade"], "editorial_airy")
        self.assertIn("呼吸感强", r_airy["aesthetic"]["tags"])

        # Suffocated wall-to-wall 6-box layout -> triggers PV_FIELD_CROWDING_SUFFOCATION
        packed_nodes = [
            pvf.PointNode(f"c{r}{c}", f"块{r}{c}", 50 + c * 392, 112 + r * 270, 50 + c * 392 + 390, 112 + r * 270 + 268, modality="diagram_node")
            for r in range(2) for c in range(3)
        ]
        r_pack = pvf.solve_point_vector_field(packed_nodes, [], check_intent_gravity=False)
        self.assertLess(r_pack["field_physics"]["whitespace_ratio"], 0.14)
        self.assertEqual(r_pack["field_physics"]["breathing_grade"], "suffocated")
        self.assertTrue(any(d["code"] == "PV_FIELD_CROWDING_SUFFOCATION" for d in r_pack["diagnostics"]))

        # Top-heavy layout -> gravity_bias == "top_heavy"
        top_nodes = [
            pvf.PointNode("t1", "顶部重块", 100, 120, 1180, 260, modality="banner", contrast_pop=0.8),
            pvf.PointNode("t2", "顶部次块", 100, 270, 620, 330, modality="text"),
        ]
        r_top = pvf.solve_point_vector_field(top_nodes, [], check_intent_gravity=False)
        self.assertEqual(r_top["field_physics"]["gravity_bias"], "top_heavy")

    def test_05_pvf_v2_gestalt_four_law_grouping_chunks_frameless_peers(self):
        # Two tight clusters separated cleanly across the canvas (no container boxes needed)
        nodes = [
            pvf.PointNode("g1_a", "左一", 80, 180, 300, 280, modality="text", hue_family="blue_accent"),
            pvf.PointNode("g1_b", "左二", 80, 300, 300, 400, modality="text", hue_family="blue_accent"),
            pvf.PointNode("g2_a", "右一", 900, 180, 1120, 280, modality="chart", hue_family="red_alert"),
            pvf.PointNode("g2_b", "右二", 900, 300, 1120, 400, modality="chart", hue_family="red_alert"),
        ]
        res = pvf.solve_point_vector_field(nodes, [], layout_style="frameless_swiss", check_intent_gravity=False)
        groups = res["gestalt_groups"]
        self.assertEqual(len(groups), 2)
        g_sets = {frozenset(g["node_ids"]) for g in groups}
        self.assertEqual(g_sets, {frozenset({"g1_a", "g1_b"}), frozenset({"g2_a", "g2_b"})})

    def test_06_pvf_v2_graph_isomorphism_checks(self):
        # 1. Parallel relation drawn as a unidirectional serial arrow chain -> MISMATCH
        p_nodes = [
            pvf.PointNode("a", "方案一", 80, 240, 340, 420, modality="diagram_node"),
            pvf.PointNode("b", "方案二", 460, 240, 720, 420, modality="diagram_node"),
            pvf.PointNode("c", "方案三", 840, 240, 1100, 420, modality="diagram_node"),
        ]
        serial_vecs = [
            pvf.VectorEdge("a", "b", 340, 330, 460, 330, "explicit", "arrow"),
            pvf.VectorEdge("b", "c", 720, 330, 840, 330, "explicit", "arrow"),
        ]
        r_par = pvf.solve_point_vector_field(p_nodes, serial_vecs, declared_logic_relation="parallel", check_intent_gravity=False)
        self.assertEqual(r_par["graph_isomorphism"]["status"], "MISMATCH")
        self.assertTrue(any(d.get("subtype") == "parallel_drawn_as_serial_chain" for d in r_par["diagnostics"]))

        # 2. Cycle relation missing return loop -> cycle_open_broken_loop
        r_cyc = pvf.solve_point_vector_field(p_nodes, serial_vecs, declared_logic_relation="cycle", check_intent_gravity=False)
        self.assertEqual(r_cyc["graph_isomorphism"]["status"], "MISMATCH")
        self.assertTrue(any(d.get("subtype") == "cycle_open_broken_loop" for d in r_cyc["diagnostics"]))

        # 3. Causal relation with 0 arrows and 0 ordinals -> causal_missing_vector_flow
        r_cau = pvf.solve_point_vector_field(p_nodes, [], declared_logic_relation="causal", check_intent_gravity=False)
        self.assertEqual(r_cau["graph_isomorphism"]["status"], "MISMATCH")
        self.assertTrue(any(d.get("subtype") == "causal_missing_vector_flow" for d in r_cau["diagnostics"]))

        # 4. Convergent relation where core goal shoots arrows OUTWARD at evidence -> convergent_inverted_to_divergent
        c_nodes = [
            pvf.PointNode("goal", "核心宣传目标", 460, 260, 760, 400, modality="hub"),
            pvf.PointNode("e1", "标杆案例一", 80, 260, 320, 400, modality="diagram_node"),
            pvf.PointNode("e2", "风险案例二", 900, 260, 1140, 400, modality="diagram_node"),
        ]
        out_vecs = [
            pvf.VectorEdge("goal", "e1", 460, 330, 320, 330, "explicit", "arrow"),
            pvf.VectorEdge("goal", "e2", 760, 330, 900, 330, "explicit", "arrow"),
        ]
        r_conv = pvf.solve_point_vector_field(c_nodes, out_vecs, declared_logic_relation="convergent", check_intent_gravity=False)
        self.assertEqual(r_conv["graph_isomorphism"]["status"], "MISMATCH")
        self.assertTrue(any(d.get("subtype") == "convergent_inverted_to_divergent" for d in r_conv["diagnostics"]))


if __name__ == "__main__":
    unittest.main()
