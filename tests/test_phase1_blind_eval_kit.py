"""Tests for Phase 1 Turnkey Cognitive Empirical Handoff Kit."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
EVAL_TOOLS = PROJECT / "evaluation" / "tools"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import phase1_blind_eval_kit as p1  # noqa: E402


class Phase1BlindEvalKitTests(unittest.TestCase):
    def test_01_audience_12_case_plan_is_separate_from_dmm_and_covers_4x3(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "aud"
            plan = p1.build_audience_switching_plan(output_dir=out)
            self.assertEqual(plan["total_cases"], 12)
            self.assertEqual(plan["persona_count"], 4)
            self.assertEqual(plan["decoupled_from"], "dmm-shadow-pilot-144")
            for persona, objs in plan["tasks_per_persona"].items():
                self.assertEqual(len(objs), 3, f"{persona} should have 3 distinct tasks")
                self.assertEqual(len(set(objs)), 3)
            self.assertTrue((out / "audience-pilot-12-plan.json").is_file())
            self.assertTrue((out / "audience-pilot-12-responses-template.jsonl").is_file())

    def test_02_double_blind_randomization_and_fake_reviewer_rejection(self):
        pairs = [
            {
                "pair_id": f"P-{i:02d}",
                "case_id": f"CASE-{i:02d}",
                "business_problem": "预算与路线对比",
                "audience_and_goal": "评审会拍板",
                "candidate_a": {"origin_label": "arm_C", "summary": "方案C"},
                "candidate_b": {"origin_label": "arm_D", "summary": "方案D"},
            }
            for i in range(1, 11)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            pack, key = p1.build_double_blind_preference_pack(pairs, seed="seed-42", output_dir=Path(tmp))
            self.assertEqual(pack["pair_count"], 10)
            # Order randomization actually swaps some pairs while keeping others unswapped
            swaps = [v["swapped"] for v in key["mapping"].values()]
            self.assertTrue(any(swaps) and not all(swaps))
            # Blind pack does NOT expose origin_label
            pack_txt = (Path(tmp) / "blind-preference-pack.json").read_text(encoding="utf-8")
            self.assertNotIn("arm_C", pack_txt)
            self.assertNotIn("arm_D", pack_txt)

            # Reject LLM self-voting posing as independent reviewers
            fake_subs = [
                {"pair_id": "P-01", "reviewer_id": "gpt4_vote_1", "reviewer_type": "llm", "choice": "X_better", "reasons": ["ok"]},
                {"pair_id": "P-01", "reviewer_id": "human_01", "reviewer_type": "human_domain_expert", "choice": "X_better", "reasons": ["业务口径更准"]},
            ]
            rep_fake = p1.validate_blind_preference_submissions(fake_subs, key)
            self.assertFalse(rep_fake["valid"])
            self.assertFalse(rep_fake["m05_3_reviewer_gate_met"])

            # Accept 3 distinct human reviewers with explicit business reasons
            good_subs = [
                {"pair_id": "P-01", "reviewer_id": "rev_alice", "reviewer_type": "human_domain_expert", "choice": "X_better", "reasons": ["更准确表达决策分岔"]},
                {"pair_id": "P-01", "reviewer_id": "rev_bob", "reviewer_type": "human_domain_expert", "choice": "X_better", "reasons": ["听众一眼看懂"]},
                {"pair_id": "P-01", "reviewer_id": "rev_chen", "reviewer_type": "human_domain_expert", "choice": "tie", "reasons": ["两者业务结论一致"]},
            ]
            rep_ok = p1.validate_blind_preference_submissions(good_subs, key)
            self.assertTrue(rep_ok["valid"], rep_ok["errors"])
            self.assertEqual(rep_ok["independent_human_reviewer_count"], 3)
            self.assertTrue(rep_ok["m05_3_reviewer_gate_met"])
            self.assertFalse(rep_ok["m04_300_pair_gate_met"])

    def test_03_c_vs_d_net_gain_evaluator_gates_primitive_consolidation(self):
        # Pending when empty
        self.assertEqual(p1.evaluate_c_vs_d_net_gain([])["status"], "pending_real_runs")
        # Clear D > C net gain
        rows_win = [
            {"arm": "C_llm_fixed_tools", "correctness_score": 0.72, "cognitive_quality_score": 0.65, "evidence_discipline_score": 0.90, "total_tokens": 1200, "latency_sec": 3.0, "tool_calls": 2, "failed": 0},
            {"arm": "D_llm_dmm_shadow", "correctness_score": 0.88, "cognitive_quality_score": 0.85, "evidence_discipline_score": 0.92, "total_tokens": 1700, "latency_sec": 4.2, "tool_calls": 3, "failed": 0},
        ]
        res_win = p1.evaluate_c_vs_d_net_gain(rows_win)
        self.assertTrue(res_win["consolidate_primitives_recommended"])
        self.assertGreater(res_win["c_vs_d_delta"]["correctness_gain"], 0.1)

        # Flat D == C -> do NOT consolidate calculators prematurely!
        rows_flat = [
            {"arm": "C_llm_fixed_tools", "correctness_score": 0.80, "cognitive_quality_score": 0.78, "evidence_discipline_score": 0.90, "total_tokens": 1200, "latency_sec": 3.0, "tool_calls": 2, "failed": 0},
            {"arm": "D_llm_dmm_shadow", "correctness_score": 0.81, "cognitive_quality_score": 0.79, "evidence_discipline_score": 0.89, "total_tokens": 2200, "latency_sec": 5.5, "tool_calls": 4, "failed": 0},
        ]
        res_flat = p1.evaluate_c_vs_d_net_gain(rows_flat)
        self.assertFalse(res_flat["consolidate_primitives_recommended"])


if __name__ == "__main__":
    unittest.main()
