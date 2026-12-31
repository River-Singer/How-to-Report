"""HTR v1.6.0 Tests: Executive Plan A Archetypes, Smart Defaults & Holistic Anti-Amnesia Locks."""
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

import presentation_copy_budget as pcb
import presentation_ui_blocks as pub
import presentation_visual_router as pvr
import presentation_zero_path as pzp
from presentation_ui_executive_diagrams import (
    render_anchor_feature_grid,
    render_bipolar_watershed,
    render_chat_with_mapping,
    render_cycle_executive_quad,
    render_equation_synthesis,
    render_rich_ipo_pipeline,
)


class TestV160ExecutiveDiagramArchetypes(unittest.TestCase):
    def _assert_svg_clean(self, svg_str: str, w: float, h: float, label: str) -> None:
        gov = pzp.inspect_svg_governance(
            svg_str,
            slot_width=min(1180.0, w),
            slot_height=min(560.0, h),
            card_radius=0.0,
        )
        self.assertNotIn("<linearGradient", svg_str, f"{label}: body diagram must not use linearGradient")
        self.assertNotIn("<radialGradient", svg_str, f"{label}: body diagram must not use radialGradient")
        self.assertTrue(
            gov.get("valid"),
            f"{label}: inspect_svg_governance failed: fix_hints={gov.get('fix_hints')} gov={gov}",
        )

    def test_01_all_six_executive_archetypes_pass_svg_governance(self):
        cases = [
            ("anchor_feature_grid", render_anchor_feature_grid, copy.deepcopy(pub.UI_BLOCKS["anchor_feature_grid"]["example"])),
            ("equation_synthesis", render_equation_synthesis, copy.deepcopy(pub.UI_BLOCKS["equation_synthesis"]["example"])),
            ("bipolar_watershed", render_bipolar_watershed, copy.deepcopy(pub.UI_BLOCKS["bipolar_watershed"]["example"])),
            ("rich_ipo_pipeline", render_rich_ipo_pipeline, copy.deepcopy(pub.UI_BLOCKS["input_platform_output"]["example"])),
            ("chat_with_mapping", render_chat_with_mapping, copy.deepcopy(pub.UI_BLOCKS["chat_dialogue"]["example"])),
            ("cycle_executive_quad", render_cycle_executive_quad, copy.deepcopy(pub.UI_BLOCKS["cycle_loop"]["example"])),
        ]
        for name, fn, spec in cases:
            with self.subTest(archetype=name):
                svg, w, h = fn(spec, colors={"card_radius": 0})
                self.assertGreaterEqual(w, 760.0)
                self.assertGreaterEqual(h, 180.0)
                self._assert_svg_clean(svg, w, h, name)

    def test_02_lower_ui_block_and_backward_compatibility(self):
        # 1. Plain string input_platform_output still lowers to layout row (backward compat)
        plain_ipo = {
            "id": "ipo_old", "block": "input_platform_output",
            "inputs": {"title": "输入", "items": ["A", "B"]},
            "platform": {"title": "平台", "modules": ["M1", "M2", "M3"]},
            "outputs": {"title": "输出", "items": ["O1", "O2"]},
        }
        node_plain = pub.lower_ui_block(plain_ipo, tokens={})
        self.assertEqual(node_plain["type"], "row")

        # 2. Rich dict input_platform_output lowers to native canvas_svg leaf
        rich_ipo = copy.deepcopy(pub.UI_BLOCKS["input_platform_output"]["example"])
        node_rich = pub.lower_ui_block(rich_ipo, tokens={"shape": {"cardRadius": 0}})
        self.assertEqual(node_rich["type"], "leaf")
        self.assertEqual(node_rich["element"]["type"], "canvas_svg")

        # 3. chat_dialogue with mapping_panel lowers to canvas_svg containing dashed connectors
        chat_map = copy.deepcopy(pub.UI_BLOCKS["chat_dialogue"]["example"])
        node_chat = pub.lower_ui_block(chat_map, tokens={"shape": {"cardRadius": 0}})
        self.assertIn("stroke-dasharray", node_chat["element"]["svg"])

        # 4. cycle_loop with variant=executive_cards lowers to 4-corner executive flywheel
        cyc_exec = copy.deepcopy(pub.UI_BLOCKS["cycle_loop"]["example"])
        node_cyc = pub.lower_ui_block(cyc_exec, tokens={"shape": {"cardRadius": 0}})
        self.assertEqual(node_cyc["element"]["type"], "canvas_svg")
        self.assertIn("立规矩", node_cyc["element"]["svg"])

        # 5. Plain cycle_loop (no variant / no tag) retains original circle-node generator
        cyc_plain = {
            "id": "cy_old", "block": "cycle_loop",
            "center": {"title": "核心"},
            "stages": [{"title": "S1", "detail": "D1"}, {"title": "S2", "detail": "D2"}, {"title": "S3", "detail": "D3"}],
        }
        node_cp = pub.lower_ui_block(cyc_plain, tokens={"shape": {"cardRadius": 0}})
        self.assertIn("-arc", node_cp["element"]["svg"])

    def test_03_paired_evidence_card_smart_context_top_default(self):
        spec_multi = {
            "id": "pec_auto", "block": "paired_evidence_card", "columns": 2,
            "items": [
                {"path": "a.png", "badge": "端一", "title": "场景一", "detail": "说明一"},
                {"path": "b.png", "badge": "端二", "title": "场景二", "detail": "说明二"},
            ],
        }
        node = pub.lower_ui_block(spec_multi, tokens={"shape": {"cardRadius": 0}})
        first_pair = node["children"][0]
        # context_top places caption card BEFORE image box vertically
        self.assertEqual(first_pair["type"], "column")
        self.assertTrue(first_pair["children"][0]["id"].endswith("-cap"))
        self.assertTrue(first_pair["children"][1]["id"].endswith("-imgbox"))

        # Explicit orientation='horizontal' still respected
        spec_horiz = {**spec_multi, "id": "pec_h", "orientation": "horizontal"}
        node_h = pub.lower_ui_block(spec_horiz, tokens={"shape": {"cardRadius": 0}})
        self.assertEqual(node_h["children"][0]["type"], "grid")

    def test_04_holistic_anti_amnesia_locks(self):
        sk_text = (PROJECT / "skill-src" / "how-to-report" / "SKILL.md").read_text(encoding="utf-8")
        # 1. Every single DIAGRAM_BLOCK must be surfaced in SKILL.md (prevents silent deletion!)
        missing_sk = sorted(b for b in pub.DIAGRAM_BLOCKS if b not in sk_text)
        self.assertEqual(missing_sk, [], f"DIAGRAM_BLOCKS missing from SKILL.md: {missing_sk}")

        # 2. `route --intent` must remain in SKILL.md O(1) CLI fast-lane
        self.assertIn("report_engine.py\" route --intent", sk_text)

        # 3. Every line in SKILL.md stays under 700 chars
        self.assertLess(max(len(ln) for ln in sk_text.splitlines()), 700)

        # 4. Every single DIAGRAM_BLOCK must be routable in ROUTING_RULES
        routed_targets = {r["target"].removeprefix("ui.") for r in pvr.ROUTING_RULES if r["kind"] == "ui_block"}
        missing_route = sorted(set(pub.DIAGRAM_BLOCKS) - routed_targets)
        self.assertEqual(missing_route, [], f"DIAGRAM_BLOCKS missing from ROUTING_RULES: {missing_route}")

        # 5. Every single DIAGRAM_BLOCK must be in VISUAL_TOPOLOGY_BLOCKS
        missing_cb = sorted(set(pub.DIAGRAM_BLOCKS) - set(pcb.VISUAL_TOPOLOGY_BLOCKS))
        self.assertEqual(missing_cb, [], f"DIAGRAM_BLOCKS missing from VISUAL_TOPOLOGY_BLOCKS: {missing_cb}")

    def test_05_visual_router_resolves_new_executive_archetypes(self):
        r1 = pvr.route_visual("介绍平台定位、开放时间节点和四大核心功能特性")
        self.assertEqual(r1["primary_recommendation"]["target"], "ui.anchor_feature_grid")

        r2 = pvr.route_visual("用底座加技能和知识库的构成公式推演工作目标与三大抓手")
        self.assertEqual(r2["primary_recommendation"]["target"], "ui.equation_synthesis")

        r3 = pvr.route_visual("技术是把双刃剑，左正面案例右安全风险警示，用双向箭头收口双轨目标")
        self.assertEqual(r3["primary_recommendation"]["target"], "ui.bipolar_watershed")

        r4 = pvr.route_visual("群内气泡对话演示与主动提醒场景映射")
        self.assertEqual(r4["primary_recommendation"]["target"], "ui.chat_dialogue")

    def test_06_full_pptx_build_all_six_archetypes(self):
        import report_engine as re_mod
        pages = []
        for idx, bname in enumerate(
            ("anchor_feature_grid", "equation_synthesis", "bipolar_watershed",
             "input_platform_output", "chat_dialogue", "cycle_loop"),
            start=1,
        ):
            ex = copy.deepcopy(pub.UI_BLOCKS[bname]["example"])
            ex["id"] = f"p{idx}-{bname}"
            pages.append({
                "id": f"p{idx}", "kind": "layout", "intent": "analysis",
                "notes": f"展示内置高管原生图示 {bname} 的实际排布与阅读逻辑。",
                "blocks": [
                    {"id": f"p{idx}-h", "block": "slide_header", "title": f"高管原生图示验证：{bname}"},
                    ex,
                    {"id": f"p{idx}-f", "block": "source_footer", "text": "来源：HTR v1.6.0 内置组件验证样稿。"},
                ],
            })
        doc = {
            "schema_version": "0.1", "project_id": "v160-exec-archetypes", "revision": 1,
            "brief": {
                "language": "zh-CN", "report_type": "explain",
                "discourse_profile": "zh_institutional", "header_mode": "zh_nominal_topic",
                "audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt",
            },
            "sources": [], "facts": {}, "pages": pages,
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ap = td_p / "author.json"
            ap.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            out_dir = td_p / "built"
            pptx_p = td_p / "v160_showcase.pptx"
            rc = re_mod.main([
                "build", "--input", str(ap), "--output", str(out_dir),
                "--pptx", str(pptx_p), "--geometry-policy", "computed", "--overwrite",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(pptx_p.is_file())
            self.assertGreater(pptx_p.stat().st_size, 30000)

    def test_07_downscale_font_floor_roadmap_compat_and_icon_aliases(self):
        import re
        import presentation_icons as picons

        # 1. All 6 executive renderers keep >= 14.0px SVG font floor so 0.86x downscaling stays >= 9.0pt
        cases = [
            ("anchor_feature_grid", render_anchor_feature_grid, copy.deepcopy(pub.UI_BLOCKS["anchor_feature_grid"]["example"])),
            ("equation_synthesis", render_equation_synthesis, copy.deepcopy(pub.UI_BLOCKS["equation_synthesis"]["example"])),
            ("bipolar_watershed", render_bipolar_watershed, copy.deepcopy(pub.UI_BLOCKS["bipolar_watershed"]["example"])),
            ("rich_ipo_pipeline", render_rich_ipo_pipeline, copy.deepcopy(pub.UI_BLOCKS["input_platform_output"]["example"])),
            ("chat_with_mapping", render_chat_with_mapping, copy.deepcopy(pub.UI_BLOCKS["chat_dialogue"]["example"])),
            ("cycle_executive_quad", render_cycle_executive_quad, {**copy.deepcopy(pub.UI_BLOCKS["cycle_loop"]["example"]), "compact": True}),
        ]
        for name, fn, spec in cases:
            svg, w, h = fn(spec, colors={"card_radius": 0})
            sizes = [float(m) for m in re.findall(r'font-size="([0-9.]+)"', svg)]
            self.assertTrue(sizes, f"{name}: expected <text font-size=...>")
            self.assertGreaterEqual(min(sizes), 14.0, f"{name}: min font-size {min(sizes)}px < 14.0px downscale floor")
            # Verify 0.86x vertical downscale still passes inspect_svg_governance (>= 9pt)
            gov = pzp.inspect_svg_governance(svg, slot_width=min(1180.0, w), slot_height=round(h * 0.86, 1), card_radius=0.0)
            self.assertTrue(gov.get("valid"), f"{name}: 0.86x downscale governance failed: {gov.get('fix_hints')}")

        # 2. equation_synthesis tolerates stage2.items + roadmap.goal schema cleanly
        eq_alt = {
            "base": {"title": "底座", "items": [{"title": "基础能力", "detail": "理解与权限"}]},
            "focus": {"title": "重点培养", "columns": [{"title": "技能", "detail": "固化步骤"}]},
            "outcome": {"badge": "目标", "title": "上岗就绪", "bullets": ["有依据"]},
            "roadmap": {
                "heading": "三条工作方向",
                "arrow_label": "落到岗位",
                "stage1": {"title": "① 方向一", "items": [{"title": "子项 A", "detail": "说明 A"}]},
                "stage2": {"title": "② 方向二", "items": [{"title": "子项 B", "detail": "说明 B"}]},
                "goal": {"title": "③ 方向三", "detail": "统一知识库与规范口径"},
            },
        }
        eq_svg, eq_w, eq_h = render_equation_synthesis(eq_alt, colors={"card_radius": 0})
        self.assertIn("子项 B", eq_svg)
        self.assertIn("统一知识库与规范口径", eq_svg)
        self._assert_svg_clean(eq_svg, eq_w, eq_h, "equation_synthesis_alt_roadmap")

        # 3. Common LLM-guessed icon aliases resolve cleanly + icon_catalog surfaces semantic_icon_names
        for alias, expected in (("folder", "document"), ("doc", "document"), ("bot", "cpu"), ("ai", "cpu"), ("chat", "comment"), ("users", "team")):
            canon, _, _ = picons.resolve_icon_key(alias)
            self.assertEqual(canon, expected)
        cat = picons.icon_catalog(limit=5)
        self.assertIn("semantic_icon_names", cat)
        self.assertIn("document", cat["semantic_icon_names"])


if __name__ == "__main__":
    unittest.main()
