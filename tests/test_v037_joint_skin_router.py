"""Tests for v0.37 Stage 2: Expanded Multi-Style Skins across Existing Blocks & 4-Layer Joint (Archetype, Skin) Router."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from presentation_storyline_bridge import plan_storyline  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
from presentation_ui_styles import recommend_visual_skin  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402

ENGINE = HTR_SCRIPTS / "report_engine.py"


class JointSkinRouterAndExpandedSkinsTests(unittest.TestCase):
    def test_01_layer1_hard_gates_and_layer3_audience_domain_differentiation(self):
        # 1a. Wide financial audit ledger -> MUST choose full_grid_white and block borderless_clean
        fin = recommend_visual_skin(
            "ui.evidence_table",
            "财务审计底稿逐格核对成本明细台账",
            features={"cols": 7, "rows": 8, "exact_reconciliation": True},
            audience_context={"raw_description": "财务审计组逐项核算", "current_task": {"objective": "audit_reconciliation"}},
        )
        self.assertEqual(fin["active_skin_family"], "table")
        self.assertEqual(fin["recommended_skin"], "full_grid_white")
        self.assertIn("borderless_clean", fin["all_families"]["table"]["blocked"])
        self.assertIn("highlight_col", fin["all_families"]["table"]["blocked"])

        # 1b. Sparse executive summary table -> MUST choose bottom_rule_white and block heavy full_grid_white
        exec_tbl = recommend_visual_skin(
            "ui.evidence_table",
            "给高管10分钟战略拍板的精简预算摘要",
            features={"cols": 3, "rows": 3},
            audience_context={
                "raw_description": "高管结论前置、讨厌冗长网格",
                "current_task": {"objective": "executive_decision", "time_budget_seconds": 600},
                "active_preferences": ["结论前置"],
            },
        )
        self.assertEqual(exec_tbl["recommended_skin"], "bottom_rule_white")
        self.assertIn("full_grid_white", exec_tbl["all_families"]["table"]["blocked"])

        # 1c. Focal recommendation column unlocks highlight_col
        hi = recommend_visual_skin(
            "ui.evidence_table",
            "对比三套报价方案并高亮推荐列",
            features={"cols": 4, "rows": 4, "has_focal_column": True},
        )
        self.assertEqual(hi["recommended_skin"], "highlight_col")

    def test_02_layer2_density_and_theme_dark_canvas_guards(self):
        high_card = recommend_visual_skin(
            "ui.option_cards",
            "研发团队多方案评估",
            density="high",
            theme_dark_canvas=True,
        )
        self.assertIn("dark_header_body", high_card["all_families"]["card"]["blocked"])
        self.assertIn("bottom_rule_white", high_card["all_families"]["card"]["blocked"])

        high_flow = recommend_visual_skin(
            "ui.step_sequence",
            "8步全链路研发上线步骤",
            density="high",
        )
        self.assertIn("dark_header_step", high_flow["all_families"]["flow"]["blocked"])

    def test_03_layer4_deck_skin_lock_coherence_and_hard_gate_exception(self):
        # Lock deck to bottom_rule_white (table) + top_accent_white (card)
        lock = {"table_style": "bottom_rule_white", "card_style": "top_accent_white", "flow_style": "minimal_numbered"}

        # Normal slide honors deck_skin_lock even under product_engineering domain
        s_norm = recommend_visual_skin(
            "ui.evidence_table",
            "产品模块对比清单",
            deck_skin_lock=lock,
        )
        self.assertEqual(s_norm["recommended_skin"], "bottom_rule_white")
        self.assertTrue(s_norm["lock_applied"])
        self.assertFalse(s_norm["lock_exception"])

        # Slide with high-density dark canvas vs wide financial audit appendix triggers explicit hard-gate override
        # while keeping primary deck_skin_lock_next preserved for remaining slides
        lock_borderless = {"table_style": "borderless_clean", "card_style": "top_accent_white"}
        s_exc = recommend_visual_skin(
            "ui.evidence_table",
            "附录财务审计底稿逐格核对宽表",
            features={"cols": 7, "rows": 8, "exact_reconciliation": True},
            deck_skin_lock=lock_borderless,
        )
        self.assertEqual(s_exc["recommended_skin"], "full_grid_white")
        self.assertTrue(s_exc["lock_exception"])
        self.assertIsNotNone(s_exc["lock_exception_reason"])
        self.assertEqual(s_exc["deck_skin_lock_next"]["table_style"], "borderless_clean")

    def test_04_route_visual_cli_and_storyline_propagate_skin_lock(self):
        res = route_visual(
            "用 RACI 权责矩阵明确四个部门在财务审计底稿审批中的唯一终责",
            features={"cols": 5, "rows": 4, "exact_reconciliation": True},
        )
        self.assertEqual(res["primary_recommendation"]["target"], "ui.raci_matrix")
        self.assertEqual(res["skin_recommendation"]["recommended_skin"], "full_grid_white")
        self.assertEqual(res["primary_recommendation"]["starter_skeleton"].get("table_style"), "full_grid_white")
        self.assertIn("deck_skin_lock_next", res)

        # CLI route with --density and --deck-skin-lock
        proc = subprocess.run(
            [
                sys.executable, "-X", "utf8", str(ENGINE), "route",
                "--intent", "高管一页预算摘要明细表",
                "--density", "low",
                "--deck-skin-lock", "bottom_rule_white",
            ],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        cli_out = json.loads(proc.stdout)
        self.assertEqual(cli_out["skin_recommendation"]["recommended_table_style"], "bottom_rule_white")
        self.assertTrue(cli_out["skin_recommendation"]["all_families"]["table"]["lock_applied"])

        # Whole-deck storyline propagation
        story = {
            "storyline_version": "0.1",
            "project_id": "skin-lock-story",
            "audience": "高管执委会 10分钟战略拍板",
            "decision_goal": "确定配额治理方案与审批入口",
            "pages": [
                {"id": "p1", "role": "cover", "title": "AI 配额治理方案"},
                {"id": "p2", "role": "summary", "title": "执行步骤", "claim": "四步完成割接上线，预计节省30%耗时", "logic_relation": "四步序推进流程", "source": "项目计划"},
                {"id": "p3", "role": "argument", "title": "方案对比", "claim": "方案B综合成本最低建议采纳", "logic_relation": "多方案档位精选对比卡", "source": "财务测算"},
                {"id": "p4", "role": "decision", "title": "今日拍板", "claim": "需确定唯一审批入口，不决将延误下月上线，截止周五", "logic_relation": "四要件拍板决策", "source": "治理组"},
            ],
        }
        planned = plan_storyline(story)
        self.assertTrue(planned["valid"], planned)
        self.assertIn("deck_skin_lock", planned["deck_visual_summary"])
        self.assertTrue(planned["deck_visual_summary"]["deck_skin_lock"])

    def test_05_expanded_existing_blocks_export_cleanly_with_orthogonal_skins(self):
        # Verify 9 existing high-frequency blocks compile & export cleanly to native PPTX with explicit skins
        skin_cases = [
            ("step_sequence", {"flow_style": "dark_header_step"}),
            ("step_sequence", {"flow_style": "bottom_rule_white"}),
            ("dimension_compare", {"table_style": "full_grid_white"}),
            ("dimension_compare", {"table_style": "bottom_rule_white"}),
            ("triage_flow", {"card_style": "solid_outline_white"}),
            ("house_pillars", {"card_style": "bottom_rule_white"}),
            ("process_flow", {"flow_style": "boxed_outline_white"}),
            ("business_capability_map", {"card_style": "top_accent_white"}),
            ("stage_table_with_rules", {"table_style": "full_grid_white", "card_style": "bottom_rule_white"}),
            ("hub_spoke", {"card_style": "solid_outline_white"}),
            ("service_blueprint", {"flow_style": "soft_flat"}),
        ]
        pages = []
        for idx, (bid, overrides) in enumerate(skin_cases, 1):
            ex = copy.deepcopy(UI_BLOCKS[bid]["example"])
            ex["id"] = f"blk-{idx}"
            ex.update(overrides)
            pages.append({
                "id": f"p{idx:02d}-{bid}",
                "kind": "layout",
                "intent": "analysis",
                "padding": [50, 26, 50, 22],
                "gap": 10,
                "job": f"Verify skin overrides {overrides} on {bid}",
                "notes": f"Expanded skin verification for {bid}.",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "kicker": f"皮肤拓展 {idx:02d}", "title": f"{bid} · {list(overrides.values())[0]}", "takeaway": "正交皮肤无损切换验证"},
                    ex,
                ],
            })
        author = {
            "schema_version": "0.1", "project_id": "v037-expanded-skins-pptx", "revision": 1,
            "brief": {"audience": "皮肤回归检验", "palette_id": "classic"}, "sources": [], "facts": {}, "pages": pages,
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            apath = tdir / "author.json"
            bdir = tdir / "build"
            pptx = tdir / "expanded-skins.pptx"
            apath.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(ENGINE), "build", "--input", str(apath), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                slides = [n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                self.assertEqual(len(slides), len(skin_cases))


if __name__ == "__main__":
    unittest.main()
