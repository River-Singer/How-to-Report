"""Tests for Step 2: relation-driven 2-3 visual auto_layout, hard quality gates, and recovery plans."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED = ROOT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from presentation_auto_layout import AutoLayoutError, solve_auto_layout
from presentation_preflight import preflight_document
from presentation_storyline_bridge import compile_storyline_to_author, plan_storyline


def _base_doc(page_blocks, *, pid="p1", title="测试页", takeaway="核心论点清晰可核验"):
    return {
        "schema_version": "0.1",
        "project_id": "step2-multi-visual",
        "revision": 1,
        "brief": {"audience": "决策班子", "purpose": "audience_report"},
        "sources": [{"id": "s1", "title": "内部台账"}],
        "facts": {},
        "pages": [
            {
                "id": pid,
                "kind": "layout",
                "intent": "analysis",
                "blocks": [
                    {"id": f"{pid}-hdr", "block": "slide_header", "title": title, "takeaway": takeaway},
                    *page_blocks,
                    {"id": f"{pid}-foot", "block": "source_footer", "text": "来源：内部台账"},
                ],
            }
        ],
    }


class RelationMultiVisualAutoLayoutTests(unittest.TestCase):
    def test_parallel_compare_two_equal_items_without_focus_role(self):
        doc = _base_doc([
            {
                "id": "cmp",
                "block": "auto_layout",
                "relation": "parallel_compare",
                "items": [
                    {
                        "id": "opt-a",
                        "block": "evidence_table",
                        "heading": "方案甲",
                        "columns": ["指标", "数值"],
                        "rows": [["投入", "120万"], ["周期", "6周"]],
                    },
                    {
                        "id": "opt-b",
                        "block": "evidence_table",
                        "heading": "方案乙",
                        "columns": ["指标", "数值"],
                        "rows": [["投入", "180万"], ["周期", "4周"]],
                    },
                ],
            }
        ])
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        page_plan = report["pages"][0]
        self.assertEqual(page_plan["relation"], "parallel_compare")
        # Materialized block must be ordinary split/stack with no auto_layout metadata left over
        group = author["pages"][0]["blocks"][1]
        self.assertIn(group["block"], {"split", "stack"})
        self.assertNotIn("relation", group)
        self.assertNotIn("quality_gates", group)
        # Equal peer balance preserved
        shares = list(page_plan["metrics"]["item_shares"].values())
        self.assertLessEqual(max(shares) / min(shares), 1.65)
        self.assertTrue(preflight_document(author)["valid"])

    def test_three_item_summary_breakdown_t_layout(self):
        doc = _base_doc([
            {
                "id": "bd",
                "block": "auto_layout",
                "relation": "summary_breakdown",
                "items": [
                    {
                        "id": "top-kpi",
                        "block": "kpi_strip",
                        "items": [
                            {"label": "总样本", "value": "120单"},
                            {"label": "达标率", "value": "88%"},
                            {"label": "超时项", "value": "14单"},
                        ],
                    },
                    {
                        "id": "left-tbl",
                        "block": "evidence_table",
                        "heading": "区域分布",
                        "columns": ["区域", "超时"],
                        "rows": [["华东", "9单"], ["华南", "5单"], ["华北", "2单"], ["西南", "1单"]],
                    },
                    {
                        "id": "right-tbl",
                        "block": "evidence_table",
                        "heading": "处置安排",
                        "columns": ["动作", "时限"],
                        "rows": [["核查华东", "24h"], ["调整分派", "48h"], ["预警升级", "72h"], ["复盘闭环", "周五"]],
                    },
                ],
            }
        ], title="总盘达标88%但华东超时集中", takeaway="14单超时中9单位于华东队列")
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        plan = report["pages"][0]
        self.assertEqual(plan["relation"], "summary_breakdown")
        self.assertEqual(plan["choice"]["topology"], "t_layout")
        self.assertEqual(len(plan["metrics"]["item_shares"]), 3)
        self.assertLessEqual(max(plan["metrics"]["unused_inner"]), 0.45 + 1e-6)
        self.assertTrue(preflight_document(author)["valid"])

    def test_three_item_mechanism_rules_with_focal_hierarchy(self):
        doc = _base_doc([
            {
                "id": "mech",
                "block": "auto_layout",
                "relation": "mechanism_rules",
                "items": [
                    {
                        "id": "flow",
                        "block": "process_flow",
                        "focus_role": "focal",
                        "nodes": [
                            {"id": "n1", "label": "提交申请"},
                            {"id": "n2", "label": "额度校验"},
                            {"id": "n3", "label": "分级审批"},
                        ],
                        "edges": [
                            {"from": "n1", "to": "n2"},
                            {"from": "n2", "to": "n3"},
                        ],
                    },
                    {
                        "id": "rule-a",
                        "block": "callout_banner",
                        "focus_role": "context",
                        "label": "硬封顶",
                        "text": "月度上限1000点。",
                    },
                    {
                        "id": "rule-b",
                        "block": "callout_banner",
                        "focus_role": "context",
                        "label": "回收周期",
                        "text": "临时包次月清零。",
                    },
                ],
            }
        ], title="三级审批与月度封顶并行生效", takeaway="主流程前置校验配合两项硬约束")
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        plan = report["pages"][0]
        self.assertGreaterEqual(plan["metrics"]["focal_share"], 0.40 - 1e-6)
        self.assertTrue(preflight_document(author)["valid"])

    def test_hard_inner_void_gate_blocks_q240_empty_box_and_picks_balanced_layout(self):
        # Tall 6-row table paired with a tiny 1-line callout: split stretches callout into a >60% empty box.
        doc = _base_doc([
            {
                "id": "q240",
                "block": "auto_layout",
                "relation": "claim_evidence",
                "items": [
                    {
                        "id": "tall-tbl",
                        "block": "evidence_table",
                        "focus_role": "focal",
                        "heading": "分项核验",
                        "columns": ["项目", "状态", "备注"],
                        "rows": [
                            ["项1", "通过", "完成"],
                            ["项2", "通过", "完成"],
                            ["项3", "通过", "完成"],
                            ["项4", "通过", "完成"],
                            ["项5", "待核", "缺单"],
                            ["项6", "待核", "延期"],
                        ],
                    },
                    {
                        "id": "tiny-note",
                        "block": "callout_banner",
                        "focus_role": "context",
                        "label": "结论",
                        "text": "两项待补单。",
                    },
                ],
            }
        ], title="六项核验中两项待补单", takeaway="短结论卡不应被拉伸成大面积空框")
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        plan = report["pages"][0]
        # Verify at least one split trial was explicitly rejected by inner_void_excess!
        rejected_void = [t for t in plan["trials"] if t.get("code") == "inner_void_excess"]
        self.assertTrue(rejected_void, f"Expected inner_void_excess rejection in trials: {plan['trials']}")
        # Winning layout must honor max_unused_inner <= 0.45 (naturally selects stack!)
        self.assertLessEqual(max(plan["metrics"]["unused_inner"]), 0.45 + 1e-6)
        self.assertEqual(plan["choice"]["block"], "stack")
        self.assertTrue(preflight_document(author)["valid"])

    def test_exhausted_three_visual_emits_structured_recovery_plan(self):
        # Intentionally pack >200 chars across 3 blocks so co-layout must fail and emit recovery_plan
        long_note = "这是一段刻意超出两百字单页阅读预算的详细业务背景说明与跨部门衔接约束条件核查清单。"
        doc = _base_doc([
            {
                "id": "over",
                "block": "auto_layout",
                "relation": "cause_effect",
                "items": [
                    {"id": "c1", "block": "callout_banner", "label": "原因一", "text": long_note * 2},
                    {"id": "c2", "block": "callout_banner", "label": "原因二", "text": long_note * 2},
                    {"id": "eff", "block": "callout_banner", "label": "举措", "text": long_note * 2},
                ],
            }
        ])
        with self.assertRaises(AutoLayoutError) as ctx:
            solve_auto_layout(doc)
        plan = ctx.exception.report["pages"][0]
        self.assertIn("recovery_plan", plan)
        rec = plan["recovery_plan"]
        self.assertEqual(rec["relation"], "cause_effect")
        self.assertEqual(len(rec["compact_adjustments"]), 3)
        split_prop = rec["recommended_two_slide_split"]
        self.assertEqual(split_prop["slide_a_items"], ["c1", "c2"])
        self.assertEqual(split_prop["slide_b_items"], ["eff"])
        self.assertTrue(rec["degrade_options"])
        # Failure diagnosis must also complete cleanly for 3-item layouts without IndexError/KeyError
        self.assertIn("diagnosis", plan)
        self.assertNotIn("error", plan["diagnosis"])

    def test_storyline_route_and_compile_support_relation_parallel_compare(self):
        storyline = {
            "storyline_version": "0.1",
            "project_id": "story-rel",
            "audience": "评审组",
            "decision_goal": "选定试点方案",
            "pages": [
                {
                    "id": "cmp-slide",
                    "role": "debate",
                    "title": "两方案并排对照",
                    "claim": "方案甲投入低，方案乙周期短",
                    "source": "内部测算台账",
                    "blocks": [
                        {
                            "id": "pair",
                            "block": "auto_layout",
                            "relation": "parallel_compare",
                            "items": [
                                {"id": "a", "block": "callout_banner", "label": "方案甲", "text": "投入120万，周期6周。"},
                                {"id": "b", "block": "callout_banner", "label": "方案乙", "text": "投入180万，周期4周。"},
                            ],
                        }
                    ],
                }
            ],
        }
        routed = plan_storyline(storyline)
        self.assertEqual(routed["pages"][0]["relation"], "parallel_compare")
        self.assertEqual(routed["pages"][0]["focus_roles"], ["equal", "equal"])
        author, report = compile_storyline_to_author(storyline)
        self.assertTrue(report["auto_layout"]["valid"])
        self.assertTrue(preflight_document(author)["valid"])

    def test_focal_hierarchy_hard_gate_rejects_underweighted_focal(self):
        doc = _base_doc([
            {
                "id": "hier",
                "block": "auto_layout",
                "relation": "overview_detail",
                "quality_gates": {"min_focal_share": 0.55},
                "items": [
                    {
                        "id": "ctx-tbl",
                        "block": "evidence_table",
                        "focus_role": "context",
                        "heading": "背景",
                        "columns": ["项", "值"],
                        "rows": [["样本", "30"], ["复核", "23"]],
                    },
                    {
                        "id": "main-tbl",
                        "block": "evidence_table",
                        "focus_role": "focal",
                        "heading": "核心拆解",
                        "columns": ["原因", "件数"],
                        "rows": [["缺字段", "5"], ["超期", "2"]],
                    },
                ],
            }
        ])
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        plan = report["pages"][0]
        # 1:1 (50%) and stack (~50%) must be rejected by focal_hierarchy_breach!
        breached = [t for t in plan["trials"] if t.get("code") == "focal_hierarchy_breach"]
        self.assertTrue(breached, f"Expected focal_hierarchy_breach in trials: {plan['trials']}")
        self.assertGreaterEqual(plan["metrics"]["focal_share"], 0.55 - 1e-6)
        self.assertTrue(preflight_document(author)["valid"])

    def test_parallel_compare_syncs_shared_axis_max_across_peer_charts(self):
        doc = _base_doc([
            {
                "id": "cmp-charts",
                "block": "auto_layout",
                "relation": "parallel_compare",
                "items": [
                    {
                        "id": "ch-a",
                        "block": "ft_chart",
                        "asset": "chart.bar",
                        "data": {"categories": ["开发", "运维"], "series": [{"name": "甲", "values": [50, 20]}]},
                        "options": {"title": "方案甲"},
                    },
                    {
                        "id": "ch-b",
                        "block": "ft_chart",
                        "asset": "chart.bar",
                        "data": {"categories": ["开发", "运维"], "series": [{"name": "乙", "values": [100, 40]}]},
                        "options": {"title": "方案乙"},
                    },
                ],
            }
        ])
        author, report = solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        items = author["pages"][0]["blocks"][1]["items"]
        self.assertEqual(items[0]["options"]["axis_max"], 100.0)
        self.assertEqual(items[1]["options"]["axis_max"], 100.0)
        self.assertTrue(preflight_document(author)["valid"])


if __name__ == "__main__":
    unittest.main()
