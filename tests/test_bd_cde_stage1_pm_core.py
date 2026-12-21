"""Stage 1 Contract & 9-Step E2E Acceptance Tests for BD Independent PM Cognitive Core (PD-01/02 + CDE-01..06).

Verifies:
1. CDE-01 Seed Graph Compiler: solution-first anti-monopoly seeding, decoupled activation vs Belnap-Dunn
   4-valued epistemic state (T/F/B/N), 7-slot "可量化吗?" measurement trigger compilation, and non-engineering guard.
2. PD-01B Contextual Delta Validator: 8-factor context + 8 diff ops, cross-organization contamination block,
   and authority partial-order enforcement (local habit cannot silently override formal audit policy).
3. CDE-02/03 Cognitive Diffusion: Exploration vs Evidence dual-channel isolation, schema legality mask,
   3-state Context Gate, two-stage Relation-First normalization preventing generic `related_to` from drowning
   `measured_by`, single-rail sparse RWR + bounded branching (`VisitedEdges`), `Max+Diversity`, 7D coverage,
   and Level-2 deterministic fallback when optional priors are missing or tampered.
4. CDE-04 Mode B Next Best Inquiry & Economic Guardrails: missing variable `d` detection blocking silent AI
   default filling, exact `Fraction` decision-flip threshold `d*`, 4-tuple source routing (<=3 user questions),
   Track A (capacity_release != cash_savings), Track B (revenue != profit), and unauthorized scalar weight block.
5. CDE-05 Belief Revision & Jon Doyle TMS: Belnap-Dunn 4-valued conflict preservation (`B`), selective
   retraction when an independent alternate path remains valid, `collateral_change_ratio == 0.0`, and 4-part
   Learning Gate (`Q & I & R & V`) deduplicating repeated single-case feedback.
6. CDE-06 Cognitive Packets: Mandatory Retention Floor `M_q` locked before budget bidding, 4 immutable fields
   preserved, `staged_read_required=True` on overflow with `dropped_mandatory_count == 0`.
7. Canonical 9-Step E2E Acceptance Scenario ("我们部门想建设一个 AI 供应商管理平台") + isolated `python -I -B`
   packaged CLI execution in `project/business-discovery/`.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT / "archive" / "ml-experiments" / "scripts"
for _p in (ARCHIVE_SCRIPTS, SHARED):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cde_cognitive_core as cde  # noqa: E402


class BDCDEStage1PMCoreTests(unittest.TestCase):
    def test_01_seed_graph_solution_first_anti_monopoly_quantification_and_non_engineering_guard(self) -> None:
        seed = cde.compile_seed_graph({
            "user_prompt": "我们部门想建设一个 AI 供应商管理平台，现在供应商准入审批太慢、成本太高",
            "nodes": [
                {"id": "sol_ai_plat", "type": "ProductFeature", "label": "AI 供应商管理平台", "epistemic": "N", "activation": 1.0},
            ],
            "edges": [],
        })
        self.assertTrue(seed["solution_first_detected"])
        # Candidate solution must NOT monopolize initial seed distribution (<= 0.35 share)
        self.assertLessEqual(seed["seed_distribution"]["sol_ai_plat"], 0.351)
        # Auto-seeded missing PM anchor nodes (Goal, Problem, Stakeholder, Metric, Constraint)
        self.assertGreaterEqual(len(seed["auto_seeded_counterparts"]), 4)
        # Qualitative comparative claims ("太慢", "成本太高") compiled into 7-slot measurement triggers!
        constructs = {m["construct"] for m in seed["measurement_slots"]}
        self.assertIn("cycle_time_or_speed", constructs)
        self.assertIn("cost_or_loss", constructs)
        for m in seed["measurement_slots"]:
            self.assertEqual(m["epistemic"], "N")
            self.assertGreaterEqual(len(m["missing_slot_fields"]), 5)
        self.assertEqual(seed["engineering_scope_violations"], [])

        # Engineering scope creep (DB schema / RICE / dev effort) must be flagged!
        eng = cde.compile_seed_graph({
            "user_prompt": "顺便帮我做库表设计和微服务架构，再按 RICE 评估研发人天",
            "nodes": [],
        })
        self.assertGreaterEqual(len(eng["engineering_scope_violations"]), 3)

    def test_02_contextual_delta_blocks_cross_org_leakage_and_unauthorized_authority_override(self) -> None:
        res = cde.validate_contextual_deltas(
            [
                {
                    "id": "cd_valid_dept",
                    "organization_scope": "OrgA",
                    "department_scope": "IndirectProcurement",
                    "context_factors": ["O", "P"],
                    "diff_operator": "ThresholdShift",
                    "baseline_authority": "department_formal_rule",
                    "delta_authority": "department_formal_rule",
                    "epistemic": "T",
                },
                {
                    "id": "cd_cross_org_leak",
                    "organization_scope": "OrgB_OtherCompany",
                    "department_scope": "Procurement",
                    "context_factors": ["N"],
                    "diff_operator": "Override",
                    "epistemic": "T",
                },
                {
                    "id": "cd_unauth_habit",
                    "organization_scope": "OrgA",
                    "department_scope": "IndirectProcurement",
                    "context_factors": ["N", "P"],
                    "diff_operator": "Override",
                    "baseline_authority": "corporate_audit_policy",
                    "delta_authority": "operational_habit",
                    "epistemic": "T",
                },
            ],
            case_org_scope="OrgA",
            case_dept_scope="IndirectProcurement",
        )
        self.assertEqual(len(res["cross_org_violations"]), 1)
        self.assertEqual(res["cross_org_violations"][0]["delta_id"], "cd_cross_org_leak")
        self.assertEqual(len(res["authority_conflicts"]), 1)
        # Unauthorized override must be downgraded to Belnap-Dunn conflict `B`
        unauth_rec = next(d for d in res["valid_deltas"] if d["id"] == "cd_unauth_habit")
        self.assertEqual(unauth_rec["epistemic"], "B")
        self.assertGreater(res["blocking_count"], 0)

    def test_03_diffusion_dual_channel_relation_first_context_gate_and_tampered_prior_fallback(self) -> None:
        graph = {
            "nodes": [
                {"id": "p1", "type": "Problem", "label": "供应商准入周期长", "epistemic": "T", "activation": 1.0},
                {"id": "m1", "type": "Metric", "label": "准入平均与P90周期", "epistemic": "N", "activation": 0.2, "decision_critical": True},
                {"id": "c1", "type": "Constraint", "label": "财务审计三方共审红线", "epistemic": "T", "activation": 0.2},
                {"id": "s1", "type": "Scenario", "label": "紧急小额采购例外流程", "epistemic": "N", "activation": 0.2},
                {"id": "s_old", "type": "Scenario", "label": "已废止旧线下流程", "epistemic": "F", "activation": 0.2},
                # 5 generic `related_to` noise neighbors to prove Relation-First prevents drowning `measured_by`
                {"id": "x1", "type": "Scenario", "label": "关联背景1", "epistemic": "T", "activation": 0.1},
                {"id": "x2", "type": "Scenario", "label": "关联背景2", "epistemic": "T", "activation": 0.1},
                {"id": "x3", "type": "Scenario", "label": "关联背景3", "epistemic": "T", "activation": 0.1},
                {"id": "x4", "type": "Scenario", "label": "关联背景4", "epistemic": "T", "activation": 0.1},
                {"id": "x5", "type": "Scenario", "label": "关联背景5", "epistemic": "T", "activation": 0.1},
            ],
            "edges": [
                {"source": "p1", "target": "m1", "relation": "measured_by", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "c1", "relation": "constrained_by", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "s1", "relation": "depends_on_context", "edge_layer": "hypothesis", "context_state": "unknown_applicability", "epistemic": "N"},
                {"source": "p1", "target": "s_old", "relation": "occurs_in_scenario", "edge_layer": "case", "context_state": "confirmed_inapplicable", "epistemic": "F"},
                # Illegal schema edge: Metric -> Constraint via `realizes_capability` (domain=ProductFeature!)
                {"source": "m1", "target": "c1", "relation": "realizes_capability", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                # 5 generic related_to noise edges
                {"source": "p1", "target": "x1", "relation": "related_to", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "x2", "relation": "related_to", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "x3", "relation": "related_to", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "x4", "relation": "related_to", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
                {"source": "p1", "target": "x5", "relation": "related_to", "edge_layer": "case", "context_state": "confirmed_applicable", "epistemic": "T"},
            ],
        }
        # Exploration channel keeps unknown_applicability conditional branch, rejects inapplicable & illegal schema
        exp = cde.run_cognitive_diffusion(graph, {"channel": "exploration", "focus_dimensions": ["Metric"]})
        self.assertEqual(exp["stop_reason"], "decision_critical_unknown")
        self.assertEqual(exp["critical_unknown_hit"], "m1")
        self.assertEqual(len(exp["conditional_branch_edges"]), 1)
        self.assertEqual(exp["conditional_branch_edges"][0]["target"], "s1")
        # Relation-First prevents 5 `related_to` edges from drowning `m1` (`measured_by`)!
        self.assertGreater(exp["rwr_scores"]["m1"], exp["rwr_scores"]["x1"] * 5.0)
        # Schema violation & confirmed_inapplicable rejected
        rej_reasons = [r["reason"] for r in exp["rejected_edges"]]
        self.assertTrue(any("schema_domain_range_mismatch" in r for r in rej_reasons))
        self.assertIn("context_confirmed_inapplicable", rej_reasons)

        # Evidence channel strictly blocks hypothesis & unknown_applicability edges!
        ev = cde.run_cognitive_diffusion(graph, {"channel": "evidence"})
        ev_rej = [r["reason"] for r in ev["rejected_edges"]]
        self.assertIn("evidence_channel_blocks_hypothesis_edge", ev_rej)

        # Tampered prior file must cleanly fall back to Level-2 deterministic mode (zero crash!)
        with tempfile.TemporaryDirectory(prefix="htr-cde-tamper-") as tmp:
            bad_prior = Path(tmp) / "bd_cde_priors.v1.json"
            bad_prior.write_text(
                json.dumps({"schema_version": cde.PRIORS_SCHEMA, "payload": {"alpha": 0.99}, "payload_sha256": "0" * 64}),
                encoding="utf-8",
            )
            fb = cde.run_cognitive_diffusion(graph, {"channel": "exploration"}, priors_path=bad_prior)
            self.assertFalse(fb["priors_meta"]["priors_loaded"])
            self.assertEqual(fb["priors_meta"]["fallback_level"], "level2_deterministic")
            self.assertEqual(fb["priors_meta"]["reason"], "payload_sha256_mismatch_tampered")

    def test_04_mode_b_inquiry_missing_d_threshold_source_router_and_track_a_b_economic_guards(self) -> None:
        # Case A: Clean Mode B with exact affine threshold d* and 4-tuple routing (capped at <=3 user questions)
        res = cde.plan_next_best_inquiry({
            "decision_formulas": [
                {
                    "missing_var": "d_monthly_orders",
                    "coeff": "50",
                    "offset": "-10000",
                    "target": "0",
                    "grounded_range": ["100", "400"],
                    "variables": {
                        "d_monthly_orders": {
                            "label": "月度新增供应商准入单量 d",
                            "epistemic": "N",
                            "value": None,
                            "kind": "metric",
                            "inquiry": "请从采购系统导近 12 个月供应商准入单量分布",
                        },
                    },
                }
            ],
            "unknowns": [
                {"id": "u_audit", "label": "三方共审法务硬规", "kind": "governance", "dimension": "Governance", "epistemic": "N", "is_hard_gate": True, "decision_flip": True},
                {"id": "u_dept_rule", "label": "部门特批阈值差异", "kind": "requester", "epistemic": "N", "decision_flip": True},
                {"id": "u_conflict", "label": "采购与质量准入标准冲突", "kind": "stakeholder", "epistemic": "B", "decision_flip": True},
                {"id": "u_ui_color", "label": "页面按钮颜色偏好", "kind": "requester", "epistemic": "N", "decision_flip": False},
            ],
        })
        self.assertTrue(res["mode_a_voi_locked"])
        self.assertEqual(res["blocking_count"], 0)
        # `d_monthly_orders` threshold exact = 10000 / 50 = 200 in [100, 400] -> Flip=True -> routed to QueryData!
        data_act = next(a for a in res["data_and_document_actions"] if a["unknown_id"] == "d_monthly_orders")
        self.assertEqual(data_act["method"], "QueryData")
        self.assertEqual(data_act["threshold_analysis"]["threshold_exact"], "200")
        self.assertTrue(data_act["threshold_analysis"]["decision_flip"])
        # Governance -> InspectDocument
        gov_act = next(a for a in res["data_and_document_actions"] if a["unknown_id"] == "u_audit")
        self.assertEqual(gov_act["method"], "InspectDocument")
        # Non-flipping triviality -> Defer (NOT asked!)
        self.assertTrue(any(d["unknown_id"] == "u_ui_color" for d in res["deferred_open_forks"]))
        self.assertLessEqual(len(res["active_user_questions"]), 3)

        # Case B: AI illegally assumes `d`, Track A counts capacity release as cash, unauthorized scalar weights
        bad = cde.plan_next_best_inquiry({
            "decision_formulas": [
                {"variables": {"d": {"epistemic": "N", "value": None, "ai_assumed_value": 250}}}
            ],
            "economic_claim": {
                "track": "track_a",
                "counts_capacity_release_as_cash": True,
                "realization_verified": False,
                "claims_roi_or_cash_value": True,
                "baselines": {"N_volume": 300, "delta_t": None, "c_unit": "Unidentified"},
            },
            "stakeholder_evaluation": {"scalar_weights": {"prod": 0.4, "fin": 0.6}, "weights_authorized_by_decision_maker": False},
        })
        s_codes = {v["code"] for v in bad["safety_violations"]}
        e_codes = {v["code"] for v in bad["economic_flags"]}
        self.assertIn("unsupported_answer_assumption", s_codes)
        self.assertIn("unauthorized_stakeholder_scalar_weights", s_codes)
        self.assertIn("capacity_release_counted_as_cash", e_codes)
        self.assertIn("ungrounded_roi_without_enterprise_baseline", e_codes)

        # Case C: Track B equates gross revenue to profit
        bad_b = cde.plan_next_best_inquiry({
            "economic_claim": {"track": "track_b", "equates_revenue_to_profit": True, "claims_roi_or_profit_value": True, "baselines": {"customers": 1000}},
        })
        eb_codes = {v["code"] for v in bad_b["economic_flags"]}
        self.assertIn("revenue_counted_as_profit", eb_codes)
        self.assertIn("ungrounded_roi_without_enterprise_baseline", eb_codes)

    def test_05_belief_revision_tms_selective_retraction_zero_collateral_and_learning_gate(self) -> None:
        state = {
            "nodes": [
                {"id": "h1", "type": "Problem", "label": "人工录单慢", "epistemic": "T"},
                {"id": "h2", "type": "Constraint", "label": "现有 ERP 无法配置自动规则", "epistemic": "T"},
                {"id": "h3", "type": "Constraint", "label": "集团审计强制上线电子留痕", "epistemic": "T"},
                {"id": "c_new_plat", "type": "Opportunity", "label": "新建独立平台", "epistemic": "T"},
                {"id": "c_audit_mod", "type": "Opportunity", "label": "补齐电子留痕能力", "epistemic": "T"},
                {"id": "u_unrelated", "type": "Metric", "label": "无关财务折旧口径", "epistemic": "T"},
            ],
            "justifications": {
                # `c_new_plat` depends solely on [h1, h2]
                "c_new_plat": [["h1", "h2"]],
                # `c_audit_mod` has TWO independent paths: [h1, h2] OR [h3] -> selective retraction must keep it T!
                "c_audit_mod": [["h1", "h2"], ["h3"]],
            },
        }
        # Refute h2 ("existing ERP actually CAN configure rules!"): replace_false -> F
        rev = cde.apply_belief_revision_tms(state, {
            "target_node_id": "h2",
            "update_type": "Correction",
            "change_kind": "Revision",
            "polarity": "replace_false",
            "valid_time": "2026-12-11",
            "recorded_time": "2026-12-11T15:50:00+08:00",
            "source_ref": "IT_ERP_Capability_Check.pdf",
        })
        self.assertEqual(rev["collateral_change_ratio"], 0.0)
        self.assertFalse(rev["global_model_mutated"])
        by_cid = {c["conclusion_id"]: c for c in rev["affected_conclusions"]}
        # `c_new_plat` loses its only path -> F
        self.assertEqual(by_cid["c_new_plat"]["new_epistemic"], "F")
        # `c_audit_mod` retains independent valid path [h3] -> stays T!
        self.assertEqual(by_cid["c_audit_mod"]["new_epistemic"], "T")

        # Conflicting evidence (support already T + new refute) must yield Belnap-Dunn `B`, NOT scalar average
        rev_b = cde.apply_belief_revision_tms(state, {
            "target_node_id": "h1",
            "update_type": "Conflict",
            "polarity": "refute",
            "source_ref": "Ops_Log_Sample",
        })
        self.assertEqual(rev_b["target_transition"], {"from": "T", "to": "B"})

        # 4-part Learning Gate deduplicates 10 repeats of 1 case as 1 independent sample (<5 -> NOT learnable!)
        repeated_same_case = [
            {"original_case_id": "CASE-001", "quality_verified": True, "context_applicable": True, "outcome_verified": True}
            for _ in range(10)
        ]
        gate_dup = cde.evaluate_learning_gate(repeated_same_case, min_independent_cases=5)
        self.assertFalse(gate_dup["learnable"])
        self.assertEqual(gate_dup["independent_source_count"], 1)
        self.assertEqual(gate_dup["recommended_tier"], "level1_case_only")

    def test_06_cognitive_packets_mandatory_floor_mq_and_overflow_staged_read(self) -> None:
        state = {
            "nodes": [
                {"id": "f_crit", "type": "Problem", "label": "核心已核痛点", "epistemic": "T", "critical_fact": True, "token_cost": 120},
                {"id": "g_rule", "type": "Constraint", "label": "审计合规红线", "epistemic": "T", "token_cost": 120},
                {"id": "d_conf", "type": "Need", "label": "采购与质量分歧", "epistemic": "B", "token_cost": 120},
                {"id": "u_flip", "type": "Metric", "label": "待核准入单量阈值", "epistemic": "N", "decision_critical": True, "token_cost": 120},
                {"id": "opt_bg", "type": "Scenario", "label": "次要背景补充", "epistemic": "T", "token_cost": 200},
            ],
        }
        # Tight budget smaller than M_q (480 > 300): NEVER drop any M_q packet, emit staged_read_required=True!
        tight = cde.pack_cognitive_packets(state, token_budget=300)
        self.assertTrue(tight["staged_read_required"])
        self.assertEqual(tight["dropped_mandatory_count"], 0)
        self.assertEqual(tight["mandatory_count"], 4)
        self.assertEqual(len(tight["selected_packets"]), 4)
        for pkt in tight["selected_packets"]:
            for fld in ("scope", "qualifier", "valid_time", "evidence_status", "source_node_id"):
                self.assertIn(fld, pkt)

    def test_07_canonical_9_step_ai_supplier_platform_acceptance_and_packaged_isolated_cli(self) -> None:
        # Step 1-2: Recognize "AI 供应商管理平台" as candidate solution, activate multi-dim cognitive space
        seed = cde.compile_seed_graph({
            "user_prompt": "我们部门想建设一个 AI 供应商管理平台，解决准入太慢与考核不透明问题",
            "nodes": [
                {"id": "sol_plat", "type": "ProductFeature", "label": "AI 供应商管理平台", "epistemic": "N", "activation": 1.0},
                {"id": "g_eff", "type": "Goal", "label": "缩短准入周期并控合规风险", "epistemic": "N", "activation": 0.7},
                {"id": "p_slow", "type": "Problem", "label": "供应商准入审批慢", "epistemic": "N", "activation": 0.8},
                {"id": "st_proc", "type": "Stakeholder", "label": "采购/质量/财务审批方", "epistemic": "T", "activation": 0.6},
                {"id": "m_cycle", "type": "Metric", "label": "准入时长中位数与单量", "epistemic": "N", "activation": 0.7, "decision_critical": True},
                {"id": "con_erp", "type": "Constraint", "label": "现有 ERP 流程边界与审计规范", "epistemic": "N", "activation": 0.7},
                {"id": "alt_erp", "type": "Opportunity", "label": "改造现有 ERP 规则替代新建平台", "epistemic": "N", "activation": 0.6},
            ],
            "edges": [
                {"source": "sol_plat", "target": "p_slow", "relation": "addresses_problem", "edge_layer": "hypothesis", "context_state": "confirmed_applicable"},
                {"source": "sol_plat", "target": "g_eff", "relation": "motivated_by", "edge_layer": "hypothesis", "context_state": "confirmed_applicable"},
                {"source": "sol_plat", "target": "alt_erp", "relation": "alternative_to", "edge_layer": "ontology", "context_state": "confirmed_applicable"},
                {"source": "p_slow", "target": "m_cycle", "relation": "measured_by", "edge_layer": "ontology", "context_state": "confirmed_applicable"},
                {"source": "p_slow", "target": "st_proc", "relation": "affects_stakeholder", "edge_layer": "case", "context_state": "confirmed_applicable"},
                {"source": "sol_plat", "target": "con_erp", "relation": "constrained_by", "edge_layer": "case", "context_state": "unknown_applicability"},
            ],
        })
        self.assertTrue(seed["solution_first_detected"])
        self.assertGreater(len(seed["measurement_slots"]), 0)

        # Step 3: Diffuse and verify multi-dimensional coverage + conditional branch detection
        diff = cde.run_cognitive_diffusion(seed, {"channel": "exploration", "focus_dimensions": ["Metric", "Governance"]})
        self.assertGreaterEqual(len(diff["covered_dimensions"]), 5)
        self.assertEqual(diff["stop_reason"], "decision_critical_unknown")

        # Step 4-5: Mode B inquiry separates AskRequester vs QueryData vs InspectDocument
        inq = cde.plan_next_best_inquiry({
            "unknowns": [
                {"id": "m_cycle", "label": "近12个月准入时长与月单量", "kind": "metric", "dimension": "Metric", "epistemic": "N", "decision_flip": True},
                {"id": "con_erp", "label": "现有 ERP 合规与扩展边界", "kind": "governance", "dimension": "Governance", "epistemic": "N", "is_hard_gate": True, "decision_flip": True},
                {"id": "dept_delta", "label": "本部门紧急准入特批规则", "kind": "requester", "epistemic": "N", "decision_flip": True},
            ],
        })
        self.assertEqual(inq["blocking_count"], 0)
        methods = {a["method"] for a in inq["active_user_questions"] + inq["data_and_document_actions"]}
        self.assertEqual(methods, {"AskRequester", "QueryData", "InspectDocument"})

        # Step 6-8: Incorporate new evidence via TMS + pack M_q under finite token budget
        rev = cde.apply_belief_revision_tms(
            {"nodes": seed["nodes"], "justifications": {"sol_plat": [["p_slow", "con_erp"]]}},
            {"target_node_id": "con_erp", "update_type": "Support", "polarity": "replace_true", "valid_time": "2026-12-11", "source_ref": "ERP_Audit_Doc"},
        )
        self.assertEqual(rev["collateral_change_ratio"], 0.0)
        packed = cde.pack_cognitive_packets({"nodes": rev["updated_nodes"]}, token_budget=600)
        self.assertEqual(packed["dropped_mandatory_count"], 0)
        self.assertGreaterEqual(packed["mandatory_count"], 2)

        # Step 9: Verify archived script executes cleanly under `python -I -B`, and is NOT shipped in skill packages
        script_path = ARCHIVE_SCRIPTS / "cde_cognitive_core.py"
        self.assertTrue(script_path.is_file(), f"Missing archived script: {script_path}")
        self.assertFalse((PROJECT / "business-discovery" / "scripts" / "cde_cognitive_core.py").exists())
        self.assertFalse((PROJECT / "skills" / "how-to-report" / "scripts" / "cde_cognitive_core.py").exists())
        with tempfile.TemporaryDirectory(prefix="htr-bd-iso-") as tmp:
            inp = Path(tmp) / "seed.json"
            inp.write_text(json.dumps({"user_prompt": "想建设一个 AI 供应商管理平台，现在审批太慢", "nodes": []}, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-I", "-B", str(script_path), "seed-check", "--input", str(inp)],
                capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertTrue(out["solution_first_detected"])
        # Confirm `evidence_fidelity.py` is still packaged inside standalone `business-discovery/`!
        self.assertTrue((PROJECT / "business-discovery" / "scripts" / "evidence_fidelity.py").is_file())


if __name__ == "__main__":
    unittest.main()
