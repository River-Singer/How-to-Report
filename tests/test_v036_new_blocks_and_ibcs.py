"""Stage 4 Regression Tests for 3 New Native-Editable UI Blocks (50 -> 53) & IBCS Polarity/Scenario Support:
- ui.business_capability_map (roofless capability domains + nested sub-cards + shared enablers)
- ui.state_transition (initial/normal/risk/terminal states + trigger/guard/rollback/self-loop)
- ui.small_multiples (uniform Y-axis scale + baseline + bar/line/diverging + IBCS)
- IBCS options (`scenario` & `favorable_direction`) in `presentation_chart_assets.py`
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT / "skill-src" / "shared" / "scripts"
for _p in (SCRIPTS, SHARED_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ppt_runtime  # noqa: E402
from presentation_chart_assets import instantiate_chart_asset, render_chart_asset  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_semantic_compiler import evaluate_asset_gates, load_asset_registry  # noqa: E402
from presentation_svg import SceneRenderer  # noqa: E402
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS, ui_block_catalog  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402
from report_ppt import TemplateInputError, load_template  # noqa: E402


class TestNewVscBlocksAndIbcsV036(unittest.TestCase):
    def test_01_registry_and_catalog_counts_updated_to_53(self):
        self.assertGreaterEqual(len(UI_BLOCKS), 63)
        self.assertGreaterEqual(len(DIAGRAM_BLOCKS), 47)
        self.assertEqual(len(ui_block_catalog()), len(UI_BLOCKS))
        for bid in ("business_capability_map", "state_transition", "small_multiples"):
            self.assertIn(bid, UI_BLOCKS)
            self.assertIn(bid, DIAGRAM_BLOCKS)
        reg = load_asset_registry()
        self.assertEqual(reg["counts"]["ui_block"], len(UI_BLOCKS))
        self.assertEqual(len(reg["assets"]), len(UI_BLOCKS) + reg["counts"]["page_template"] + 68)

    def test_02_router_and_policy_gates_for_three_new_blocks(self):
        r_bcm = route_visual("用无屋顶业务能力地图按三个能力域盘点成熟度短板")
        self.assertEqual(r_bcm["primary_recommendation"]["target"], "ui.business_capability_map")

        r_fsm = route_visual("呈现配额工单从草稿到终态的有限状态转换图与驳回触发条件")
        self.assertEqual(r_fsm["primary_recommendation"]["target"], "ui.state_transition")

        r_sm = route_visual("用同尺度小倍图多面板对比四个部门季度用量走势")
        self.assertEqual(r_sm["primary_recommendation"]["target"], "ui.small_multiples")

        # Policy gates enforce preconditions under Kleene 3-valued logic
        self.assertEqual(evaluate_asset_gates("ui.business_capability_map", {"domain_count": 1})["gate_status"], "blocked")
        self.assertEqual(evaluate_asset_gates("ui.business_capability_map", {"domain_count": 3})["gate_status"], "admissible")
        self.assertEqual(evaluate_asset_gates("ui.state_transition", {"state_count": 2, "triggers_verified": True})["gate_status"], "blocked")
        self.assertEqual(evaluate_asset_gates("ui.small_multiples", {"panel_count": 4, "shared_unit_verified": False})["gate_status"], "blocked")
        self.assertEqual(evaluate_asset_gates("ui.small_multiples", {"panel_count": 4, "shared_unit_verified": True})["gate_status"], "admissible")

    def test_03_three_new_blocks_end_to_end_preflight_build_and_native_pptx(self):
        # Include row layout for business_capability_map, 6-state serpentine + self-loop for state_transition,
        # and bar/line/diverging variants for small_multiples
        bcm_rows = copy.deepcopy(UI_BLOCKS["business_capability_map"]["example"])
        bcm_rows["id"] = "bcm-rows"
        bcm_rows["layout"] = "rows"

        fsm_rich = {
            "id": "fsm-rich", "block": "state_transition",
            "states": [
                {"id": "s1", "label": "新建申请", "detail": "自助核验", "kind": "initial"},
                {"id": "s2", "label": "部门审核", "detail": "R2/R1"},
                {"id": "s3", "label": "治理评审", "detail": "A-D分级", "tone": "focus"},
                {"id": "s4", "label": "挂起补材", "detail": "补ROI", "kind": "risk"},
                {"id": "s5", "label": "后台配置", "detail": "IT执行"},
                {"id": "s6", "label": "生效归档", "detail": "次月复核", "kind": "terminal"},
            ],
            "transitions": [
                {"from": "s1", "to": "s2", "trigger": "提交"},
                {"from": "s2", "to": "s3", "trigger": "通过"},
                {"from": "s3", "to": "s4", "trigger": "材料不全", "tone": "risk", "style": "dashed"},
                {"from": "s4", "to": "s4", "trigger": "补充中"},
                {"from": "s4", "to": "s3", "trigger": "重提", "tone": "focus"},
                {"from": "s3", "to": "s5", "trigger": "批准", "tone": "focus"},
                {"from": "s5", "to": "s6", "trigger": "调限完成", "tone": "focus"},
            ],
        }

        sm_div = {
            "id": "sm-div", "block": "small_multiples",
            "kind": "diverging", "unit": "%", "categories": ["Q1", "Q2", "Q3", "Q4"],
            "scenario": "actual", "favorable_direction": "lower",
            "panels": [
                {"title": "产线 A 成本偏差", "summary": "-6.2%", "tone": "focus", "values": [2.1, -1.5, -4.0, -6.2]},
                {"title": "产线 B 成本偏差", "summary": "+3.8%", "tone": "risk", "values": [-0.5, 1.2, 2.5, 3.8]},
                {"title": "产线 C 成本偏差", "summary": "-1.8%", "values": [0.8, 0.2, -0.9, -1.8]},
            ],
        }
        sm_line = {
            "id": "sm-line", "block": "small_multiples",
            "kind": "line", "unit": "千点", "categories": ["1月", "2月", "3月", "4月"],
            "baseline": 75, "baseline_label": "目标线", "scenario": "forecast",
            "panels": [
                {"title": "研发", "summary": "92", "tone": "focus", "values": [55, 68, 81, 92]},
                {"title": "运营", "summary": "64", "values": [48, 52, 59, 64]},
            ],
        }

        doc = {
            "schema_version": "0.1",
            "project_id": "v036-new-blocks-test",
            "revision": 1,
            "brief": {"audience": "管理层", "design_profile": profile_identity(), "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-bcm-cols", "intent": "architecture", "job": "业务能力地图竖列版",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "业务能力地图", "takeaway": "聚焦配额治理与审批入口"},
                        copy.deepcopy(UI_BLOCKS["business_capability_map"]["example"]),
                        {"id": "f1", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
                {
                    "id": "p2-bcm-rows", "intent": "architecture", "job": "业务能力地图横排版",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "横排能力域", "takeaway": "按能力域横排盘点短板"},
                        bcm_rows,
                        {"id": "f2", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
                {
                    "id": "p3-fsm", "intent": "process", "job": "六态有限状态机",
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "title": "工单生命周期状态机", "takeaway": "显性呈现挂起自环与补材回退"},
                        fsm_rich,
                        {"id": "f3", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
                {
                    "id": "p4-sm-bar", "intent": "comparison", "job": "小倍图同尺柱图",
                    "blocks": [
                        {"id": "h4", "block": "slide_header", "title": "四部门同尺用量对比", "takeaway": "研发触顶94%，职能仅45%"},
                        copy.deepcopy(UI_BLOCKS["small_multiples"]["example"]),
                        {"id": "f4", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
                {
                    "id": "p5-sm-div-line", "intent": "comparison", "job": "小倍图偏差极性与折线预测",
                    "blocks": [
                        {"id": "h5", "block": "slide_header", "title": "产线成本偏差与预测", "takeaway": "成本下降标蓝为优，上升标红预警"},
                        sm_div,
                        {"id": "f5", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
                {
                    "id": "p6-sm-line", "intent": "comparison", "job": "小倍图折线预测",
                    "blocks": [
                        {"id": "h6", "block": "slide_header", "title": "趋势预测对比", "takeaway": "研发持续高于基线"},
                        sm_line,
                        {"id": "f6", "block": "source_footer", "text": "来源：内部测试"},
                    ],
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            author_path = tdir / "author.json"
            author_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            pre = preflight_document(author_path, geometry_policy="computed")
            self.assertTrue(pre["valid"], pre)
            budget = copy_budget(doc, layout_pages=pre["pages"])
            self.assertEqual(budget["crowding_flagged_pages"], [])
            self.assertEqual(budget["archetype_flagged_pages"], [])

            build_dir = tdir / "build"
            pptx_path = tdir / "out.pptx"
            receipt = build_project(author_path, build_dir, geometry_policy="computed")
            self.assertEqual(receipt["page_count"], 6)
            check = ppt_runtime.check_project(build_dir, build_dir / "tokens.json")
            self.assertEqual(check["status"], "pass")
            exp = ppt_runtime.export_project(build_dir, pptx_path, build_dir / "tokens.json")
            self.assertEqual(exp["status"], "pass")
            self.assertEqual(exp["counts"]["slides"], 6)

    def test_04_ibcs_scenario_and_polarity_in_ft_chart_assets(self):
        _, _, tokens = load_template()
        data = {
            "unit": "%",
            "categories": ["产线A", "产线B"],
            "series": [{"name": "成本偏差", "values": [-5.0, 4.0]}],
        }
        el_high = instantiate_chart_asset(
            "chart.diverging-bar", copy.deepcopy(data),
            {"scenario": "actual", "favorable_direction": "higher", "show_values": True},
        )
        el_low = instantiate_chart_asset(
            "chart.diverging-bar", copy.deepcopy(data),
            {"scenario": "plan", "favorable_direction": "lower", "show_values": True},
        )
        el_unk = instantiate_chart_asset(
            "chart.diverging-bar", copy.deepcopy(data),
            {"favorable_direction": "unknown"},
        )
        r = SceneRenderer({"id": "ibcs-test"}, tokens, Path("."), lambda t, f: t, lambda v, f: v, {})
        g_high = render_chart_asset(r, {**el_high, "id": "c-high", "frame": [60, 60, 800, 380]})
        g_low = render_chart_asset(r, {**el_low, "id": "c-low", "frame": [60, 60, 800, 380]})
        g_unk = render_chart_asset(r, {**el_unk, "id": "c-unk", "frame": [60, 60, 800, 380]})

        self.assertEqual(g_high.get("data-ibcs-scenario"), "actual")
        self.assertEqual(g_low.get("data-ibcs-scenario"), "plan")
        self.assertEqual(g_low.get("data-ibcs-polarity"), "lower")
        self.assertIn("[PL]", ET.tostring(g_low, encoding="unicode"))

        def _bar_fills(g):
            return [el.get("fill") for el in g.iter() if el.tag.endswith("rect") and el.get("fill") and el.get("fill") != "none"]

        fills_high = _bar_fills(g_high)
        fills_low = _bar_fills(g_low)
        fills_unk = _bar_fills(g_unk)
        # First bar (-5.0) and second bar (+4.0) swap colors under favorable_direction='lower'!
        self.assertEqual(fills_high[-2:], [fills_low[-1], fills_low[-2]])
        # Under unknown polarity, both bars share the neutral primary slate color
        self.assertEqual(fills_unk[-2], fills_unk[-1])

        # Invalid IBCS option values are rejected cleanly
        with self.assertRaises(TemplateInputError):
            instantiate_chart_asset("chart.diverging-bar", copy.deepcopy(data), {"scenario": "invalid"})
        with self.assertRaises(TemplateInputError):
            instantiate_chart_asset("chart.diverging-bar", copy.deepcopy(data), {"favorable_direction": "sideways"})


if __name__ == "__main__":
    unittest.main()
