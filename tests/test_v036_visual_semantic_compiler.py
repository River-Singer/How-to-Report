"""Stage 3 Regression Tests for Visual Semantic Compiler (VSC v0.36.0),
Extensible Audience/BD Modulation, IIA-Proof Nested Logit, and Topology Archetype Lints.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parent
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_semantic_compiler import (  # noqa: E402
    audit_page_topology_fit,
    certify_m05_dominance,
    compute_nested_family_probabilities,
    evaluate_asset_gates,
    evaluate_rule,
    kleene_eval,
    load_asset_registry,
    load_visual_policy,
    normalize_audience_profile,
    normalize_bd_context,
    resolve_asset_profile,
    score_asset_utility,
)
from presentation_visual_router import route_visual  # noqa: E402


class TestVisualSemanticCompilerV036(unittest.TestCase):
    def test_01_kleene_three_valued_logic_and_unknown_handling(self):
        # Missing field -> None (Unknown), never False/True
        self.assertIsNone(kleene_eval({"op": "eq", "field": "x", "value": True}, {}))
        self.assertIsNone(kleene_eval({"op": "lt", "field": "x", "value": 0.35}, {"x": None}))
        self.assertIsNone(kleene_eval({"op": "lt", "field": "x", "value": 0.35}, {"x": float("nan")}))
        # Kleene strong tables: all(F, U) = F; all(T, U) = U; any(T, U) = T; any(F, U) = U; not(U) = U
        all_expr = {"op": "all", "args": [{"op": "eq", "field": "a", "value": True}, {"op": "eq", "field": "b", "value": True}]}
        any_expr = {"op": "any", "args": [{"op": "eq", "field": "a", "value": True}, {"op": "eq", "field": "b", "value": True}]}
        self.assertIs(kleene_eval(all_expr, {"a": False}), False)
        self.assertIsNone(kleene_eval(all_expr, {"a": True}))
        self.assertIs(kleene_eval(any_expr, {"a": True}), True)
        self.assertIsNone(kleene_eval(any_expr, {"a": False}))
        self.assertIsNone(kleene_eval({"op": "not", "arg": {"op": "eq", "field": "a", "value": True}}, {}))

    def test_02_all_30_synthetic_vsc_policy_cases_pass_on_production_policy(self):
        pol = load_visual_policy()
        reg = load_asset_registry()
        self.assertGreaterEqual(len(reg["assets"]), 137)
        self.assertGreaterEqual(len(pol["rules"]), 55)
        rules_by_id = {r["id"]: r for r in pol["rules"]}

        # Always verify core rules directly even if external doc/ kit is absent
        self.assertEqual(
            evaluate_rule(rules_by_id["FLOW-02"], {
                "strict_chain": True, "lane_query_required": False, "nested_lanes_material": False,
                "concurrent_stage_count": 0, "return_edge_count": 0, "lane_occupancy": 0.25,
            }),
            "warning",
        )
        self.assertEqual(
            evaluate_rule(rules_by_id["FLOW-02"], {
                "strict_chain": True, "lane_query_required": True, "nested_lanes_material": False,
                "concurrent_stage_count": 0, "return_edge_count": 0, "lane_occupancy": 0.25,
            }),
            "clear",
        )
        self.assertEqual(evaluate_rule(rules_by_id["VERB-01"], {"verbatim_carrier": True}), "block")
        self.assertEqual(evaluate_rule(rules_by_id["VERB-01"], {}), "not_assessable")

        # Also replay all 30 cases from doc/20261208 research kit when present
        kit_cases = REPO / "doc" / "20261208" / "HTR-visual-semantic-compiler-research" / "htr-visual-optimization" / "regression-cases.json"
        if kit_cases.is_file():
            cases = json.loads(kit_cases.read_text(encoding="utf-8"))["cases"]
            total = 0
            for c in cases:
                for rid, expected in c["expected_rule_results"].items():
                    total += 1
                    self.assertEqual(evaluate_rule(rules_by_id[rid], c["features"]), expected, f"{c['id']}:{rid}")
            self.assertEqual(total, 42)

    def test_03_non_compensatory_hard_gate_and_verbatim_fallback(self):
        # Even with overwhelming house_pillars keywords, failing ARCH-01 blocks house_pillars completely
        res = route_visual(
            "战略屋 房型图 顶层目标 三大抓手 支柱 地基 体系框架",
            features={
                "goal_grounded": True,
                "pillar_goal_links_grounded": True,
                "shared_foundation_grounded": False,
            },
        )
        self.assertNotEqual(res["primary_recommendation"]["target"], "ui.house_pillars")
        blocked_targets = [b["target"] for b in res["semantic_compiler"]["blocked_candidates"]]
        self.assertIn("ui.house_pillars", blocked_targets)

        # Verbatim form lock holds even under extreme adversarial audience profile
        res_form = route_visual(
            "申请表单模板 照搬审批单 流程卡片",
            features={"verbatim_carrier": True},
            audience_profile={"dimensions": {"time_pressure": 99.0, "audit_precision": -99.0, "risk_governance": -99.0}},
        )
        self.assertEqual(res_form["primary_recommendation"]["target"], "ui.form_template")
        blocked_form = [b["target"] for b in res_form["semantic_compiler"]["blocked_candidates"]]
        self.assertIn("ui.process_flow", blocked_form)
        self.assertIn("ui.dimension_compare", blocked_form)
        self.assertIn("ui.house_pillars", blocked_form)

    def test_04_nested_logit_red_bus_blue_bus_iia_invariance(self):
        base = compute_nested_family_probabilities([
            {"id": "a1", "family": "flow", "utility": 2.0},
            {"id": "b1", "family": "matrix", "utility": 2.0},
        ])
        plus9 = compute_nested_family_probabilities(
            [{"id": f"a{i}", "family": "flow", "utility": 2.0} for i in range(10)]
            + [{"id": "b1", "family": "matrix", "utility": 2.0}]
        )
        self.assertAlmostEqual(base["family_probabilities"]["flow"], 0.5, places=4)
        self.assertAlmostEqual(plus9["family_probabilities"]["flow"], 0.5, places=4)

    def test_05_extensible_headroom_dynamic_asset_audience_and_bd_slots(self):
        # Dynamic unknown future block never crashes and synthesizes neutral contract
        prof = resolve_asset_profile("ui.future_v040_value_stream_map")
        self.assertTrue(prof["introspected"])
        self.assertEqual(len(prof["capability_phi"]), 5)

        # Neutral audience -> zero vector; clamping + confidence + extra_dimensions preserved
        n_aud = normalize_audience_profile(None)
        self.assertFalse(n_aud["active"])
        self.assertEqual(n_aud["vector"], [0.0, 0.0, 0.0])

        custom_aud = normalize_audience_profile({
            "preset": "executive_c_suite",
            "dimensions": {"time_pressure": 5.0, "mbti_decisiveness": 0.8},
            "confidence": 0.5,
        })
        self.assertTrue(custom_aud["active"])
        self.assertEqual(custom_aud["vector"][0], 0.5)  # clamped to 1.0 * 0.5 confidence
        self.assertEqual(custom_aud["extra_dimensions"]["mbti_decisiveness"], 0.8)

        # Unknown BD context keys never crash
        bd = normalize_bd_context({"decision_stakes": "high", "future_bd_metric_v2": 42})
        self.assertTrue(bd["active"])
        self.assertIn("future_bd_metric_v2", bd["extra_fields"])

        # Audience shifts utility in theoretically expected direction (scan vs precision)
        phi_scan = [0.85, 0.95, 0.40, 0.90, 0.05]
        phi_prec = [0.85, 0.40, 0.95, 0.65, 0.05]
        exec_vec = normalize_audience_profile("executive_c_suite")["vector"]
        audit_vec = normalize_audience_profile("it_finance_reviewer")["vector"]
        u_scan_exec, _ = score_asset_utility(phi_scan, exec_vec)
        u_prec_exec, _ = score_asset_utility(phi_prec, exec_vec)
        u_scan_aud, _ = score_asset_utility(phi_scan, audit_vec)
        u_prec_aud, _ = score_asset_utility(phi_prec, audit_vec)
        self.assertGreater(u_scan_exec, u_prec_exec)
        self.assertGreater(u_prec_aud, u_scan_aud)

        # M05 error box certifies strict dominance vs tie zone
        dom_strict = certify_m05_dominance(4.0, 3.0, [1.8, 0.8, 0.8, 0.7, -1.1])
        dom_tie = certify_m05_dominance(3.70, 3.60, [1.8, 0.8, 0.8, 0.7, -1.1])
        self.assertTrue(dom_strict["certified_strict_dominance"])
        self.assertTrue(dom_tie["author_discretion_tie"])

    def test_06_zero_match_fallback_excludes_strong_semantic_shells(self):
        res = route_visual("xyzzy-totally-unmatched-neutral-topic-12345", top_k=6)
        returned = [res["primary_recommendation"]["target"]] + [a["target"] for a in res["alternatives"]]
        for forbidden in ("ui.house_pillars", "ui.dimension_compare", "ui.fork_paths"):
            self.assertNotIn(forbidden, returned)

    def test_07_series_consistency_exemption_in_router_and_copy_budget(self):
        # Router exempts prev_block penalty when comparison_group_id matches
        r_normal = route_visual("三个方案多维对比横评评分对比优劣对比", used_blocks=["dimension_compare"])
        r_exempt = route_visual(
            "三个方案多维对比横评评分对比优劣对比",
            used_blocks=["dimension_compare"],
            comparison_group_id="carline-cost-q4",
            prev_comparison_group="carline-cost-q4",
        )
        self.assertTrue(r_exempt["semantic_compiler"]["series_consistency_exempt"])
        self.assertEqual(r_exempt["primary_recommendation"]["target"], "ui.dimension_compare")
        self.assertGreater(r_exempt["primary_recommendation"]["score"], r_normal["primary_recommendation"]["score"])

        # Copy budget exempts consecutive_same_visual when adjacent slides share comparison_group_id
        def _bar_page(pid: str, group_id: str | None) -> dict:
            p = {
                "id": pid, "intent": "comparison",
                "blocks": [
                    {"id": f"{pid}-h", "block": "slide_header", "title": "同口径对比", "takeaway": "对比各产线达成"},
                    {"id": f"{pid}-v", "block": "ft_chart", "asset": "chart.bar_horizontal", "data": {"categories": ["A", "B"], "values": [10, 20]}},
                ],
            }
            if group_id:
                p["comparison_group_id"] = group_id
            return p

        b_no_grp = copy_budget({"pages": [_bar_page("p1", None), _bar_page("p2", None)]})
        b_same_grp = copy_budget({"pages": [_bar_page("p1", "line-bench"), _bar_page("p2", "line-bench")]})
        self.assertIn("consecutive_same_visual", [f["category"] for f in b_no_grp["deck_visual_flags"]])
        self.assertNotIn("consecutive_same_visual", [f["category"] for f in b_same_grp["deck_visual_flags"]])

    def test_08_topology_archetype_lints_swimlane_house_and_charts(self):
        # 1. Sparse diagonal 4x6 swimlane (25% occupancy, strict chain -> flagged)
        sparse_swim = {
            "id": "p3-swim", "intent": "process",
            "blocks": [{
                "id": "sw1", "block": "swimlane_flow",
                "stages": ["1", "2", "3", "4", "5", "6"],
                "lanes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}, {"id": "c", "label": "C"}, {"id": "d", "label": "D"}],
                "nodes": [
                    {"id": "n1", "lane": "a", "stage": 0, "label": "S1"},
                    {"id": "n2", "lane": "a", "stage": 1, "label": "S2"},
                    {"id": "n3", "lane": "b", "stage": 2, "label": "S3"},
                    {"id": "n4", "lane": "c", "stage": 3, "label": "S4"},
                    {"id": "n5", "lane": "d", "stage": 4, "label": "S5"},
                    {"id": "n6", "lane": "c", "stage": 5, "label": "S6"},
                ],
                "edges": [
                    {"from": "n1", "to": "n2"}, {"from": "n2", "to": "n3"}, {"from": "n3", "to": "n4"},
                    {"from": "n4", "to": "n5"}, {"from": "n5", "to": "n6"},
                ],
            }],
        }
        flags = audit_page_topology_fit(sparse_swim)
        self.assertEqual([f["category"] for f in flags], ["swimlane_sparse_diagonal"])
        self.assertEqual(flags[0]["occupancy"], 0.25)

        # Explicitly declaring requires_2d_role_lookup=True clears the sparse warning
        sparse_swim_opt = json.loads(json.dumps(sparse_swim))
        sparse_swim_opt["blocks"][0]["requires_2d_role_lookup"] = True
        self.assertEqual(audit_page_topology_fit(sparse_swim_opt), [])

        # Adding a rework back-edge clears the sparse diagonal warning
        sparse_swim_rework = json.loads(json.dumps(sparse_swim))
        sparse_swim_rework["blocks"][0]["edges"].append({"from": "n4", "to": "n2"})
        self.assertEqual(audit_page_topology_fit(sparse_swim_rework), [])

        # 2. Hollow / sequential house_pillars -> flagged
        bad_house = {
            "id": "p4-house", "intent": "architecture",
            "blocks": [{
                "id": "hp1", "block": "house_pillars",
                "roof": {"title": "战略目标"},
                "foundation": {"title": "组织保障"},
                "pillars": [{"title": "第一步 调研"}, {"title": "第二步 试点"}, {"title": "第三步 推广"}],
            }],
        }
        h_flags = audit_page_topology_fit(bad_house)
        self.assertEqual([f["category"] for f in h_flags], ["house_pillars_generic_shell"])

        # Grounded house_pillars -> clean
        good_house = {
            "id": "p4-good", "intent": "architecture",
            "blocks": [{
                "id": "hp2", "block": "house_pillars",
                "roof": {"title": "年度降本 1.2 亿元"},
                "foundation": {"title": "共享数据与核算机制", "items": ["统一成本口径库", "月度穿透台账"]},
                "pillars": [{"title": "采购集采"}, {"title": "工艺减重"}, {"title": "物流直发"}],
            }],
        }
        self.assertEqual(audit_page_topology_fit(good_house), [])

        # 3. Non-monotonic funnel & overcrowded pie -> flagged
        bad_charts = {
            "id": "p5-charts", "intent": "comparison",
            "blocks": [
                {"id": "fn1", "block": "funnel_flow", "stages": [{"label": "A", "value": 100}, {"label": "B", "value": 140}]},
                {"id": "pie1", "block": "ft_chart", "asset": "chart.pie", "data": {"categories": list("ABCDEFGH"), "values": [1] * 8}},
            ],
        }
        c_flags = audit_page_topology_fit(bad_charts)
        self.assertEqual(len(c_flags), 2)
        self.assertTrue(all(f["category"] == "chart_misuse_advisory" for f in c_flags))

        # Copy budget aggregates archetype_flagged_pages cleanly
        budget = copy_budget({"pages": [sparse_swim, bad_house, good_house]})
        self.assertEqual(budget["archetype_flagged_pages"], ["p3-swim", "p4-house"])

    def test_09_cli_route_accepts_vsc_flags(self):
        engine = SCRIPTS / "report_engine.py"
        proc = subprocess.run(
            [
                sys.executable, "-B", str(engine), "route", "--full",
                "--intent", "六步跨部门配额审批流程",
                "--audience-json", "executive_c_suite",
                "--features-json", json.dumps({
                    "strict_chain": True, "lane_query_required": False, "nested_lanes_material": False,
                    "concurrent_stage_count": 0, "return_edge_count": 0, "lane_occupancy": 0.25,
                }),
            ],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["semantic_compiler"]["audience_profile"]["preset"], "executive_c_suite")
        self.assertEqual(payload["primary_recommendation"]["target"], "ui.step_sequence")


if __name__ == "__main__":
    unittest.main()
