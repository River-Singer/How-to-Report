#!/usr/bin/env python3
"""Unit & integration tests for Stage 4:
- AKR-04 Attribution Suite (SC, LOO, MC, Shapley, Beta-Shapley, exact 2nd-order SII vs empty-set I_jk, RG_i)
- AKR-04 5-Arm Utility Matrix Completion Benchmark (Arm D Hybrid Context MF + IPS + Huber + Bootstrap beats A/B/C on cold-start)
- AKR-04 Active Ablation Planner (EVI / Cost ranking & paired power sample size)
- Stage 4 15-Case 3-Arm Ablation Handoff Pack integrity & deterministic blind scorer
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
HANDOFF_DIR = PROJECT_ROOT / "evaluation" / "stage4-ablation-handoff"

for p in (EVAL_TOOLS, HANDOFF_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import akr04_utility_mf_lab as lab  # noqa: E402
import stage4_ablation_scorer as scorer  # noqa: E402


class TestAKR04AttributionAndMFLab(unittest.TestCase):
    def test_attributions_distinguish_sii_from_empty_set_interaction_and_compute_rg(self) -> None:
        # 3-item synthetic game with 3rd-order interaction so exact SII != empty-set pairwise I_jk!
        items = ["K1", "K2", "K3"]

        def value_fn(s: frozenset[str]) -> float:
            base = 0.0
            if "K1" in s:
                base += 1.0
            if "K2" in s:
                base += 0.8
            if "K3" in s:
                base += 0.4
            if "K_alt" in s:
                base += 0.75
            # Pairwise synergy K1+K2
            if {"K1", "K2"} <= s:
                base += 0.5
            # 3-way saturation penalty when K1+K2+K3 all present -> makes SII differ from empty-set I_12!
            if {"K1", "K2", "K3"} <= s:
                base -= 0.4
            return base

        res = lab.compute_attributions(
            items,
            value_fn,
            baseline_set=frozenset(["K1"]),
            replacements={"K2": ["K_alt"]},
        )
        self.assertTrue(res["exact_mode"])
        # Shapley efficiency axiom: sum(phi_i) == v(N) - v(empty)
        self.assertAlmostEqual(sum(res["shapley_phi"].values()), res["v_full"] - res["v_empty"], places=5)
        # Empty-set I_{12} == 0.5, while full-coalition SII_{12} averages S={} (+0.5) and S={K3} (+0.1) => 0.3!
        self.assertAlmostEqual(res["empty_set_pairwise_I_jk"]["K1__K2"], 0.5, places=5)
        self.assertAlmostEqual(res["sii_2nd_order"]["K1__K2"], 0.3, places=5)
        self.assertGreater(res["sii_vs_empty_max_diff"], 0.15)
        # Replacement gap of K2 vs K_alt should be positive (K2 has synergy with K1 that K_alt lacks)
        self.assertGreater(res["replacement_gap_RG"]["K2"], 0.0)

    def test_5arm_mf_benchmark_arm_d_beats_baselines_on_cold_start(self) -> None:
        res = lab.run_5arm_mf_benchmark(
            n_tasks=45, n_items=60, n_parents=6, dx=8, dz=8, obs_rate=0.28, n_bootstrap=5, seed=7
        )
        self.assertTrue(res["promotion_gate_passed"])
        cold = res["cold_start_heldout"]
        self.assertLess(cold["D_hybrid_context_mf_ips_huber"]["rmse"], cold["A_global_mean"]["rmse"])
        self.assertLess(cold["D_hybrid_context_mf_ips_huber"]["rmse"], cold["C_biased_mf"]["rmse"])
        self.assertGreater(cold["D_hybrid_context_mf_ips_huber"]["mean_bootstrap_sigma"], 0.0)

    def test_active_ablation_evi_planner_and_power_size(self) -> None:
        n_req = lab.paired_power_sample_size(sigma_d=0.10, delta=0.05)
        self.assertEqual(n_req, 32)  # matches chat-with-gpt.md L61805!

        cands = [
            {"id": "certain_high", "mean_utility": 0.90, "sigma": 0.01, "experiment_cost": 1.0},
            {"id": "borderline_uncertain", "mean_utility": 0.52, "sigma": 0.35, "experiment_cost": 1.0},
            {"id": "borderline_expensive", "mean_utility": 0.52, "sigma": 0.35, "experiment_cost": 5.0},
            {"id": "certain_low", "mean_utility": 0.05, "sigma": 0.01, "experiment_cost": 1.0},
        ]
        plan = lab.plan_active_ablations(cands, budget_k=2, n_mc=300, seed=42)
        self.assertEqual(plan[0]["id"], "borderline_uncertain")
        self.assertGreater(plan[0]["evi_per_cost"], plan[1]["evi_per_cost"])


class TestStage4AblationHandoffAndScorer(unittest.TestCase):
    def test_frozen_15_case_pack_exists_and_scorer_computes_deltas(self) -> None:
        tasks_file = HANDOFF_DIR / "ablation_tasks.json"
        self.assertTrue(tasks_file.is_file(), "Frozen Stage 4 15-case ablation_tasks.json must exist")
        tasks = json.loads(tasks_file.read_text(encoding="utf-8"))
        self.assertEqual(tasks["case_count"], 15)
        self.assertEqual(tasks["zh_cases"], 10)
        self.assertEqual(tasks["en_cases"], 5)
        self.assertEqual(tasks["execution_policy"], "user_run_per_AGENTS_20261026_zero_autonomous_bulk_llm")

        # Test deterministic scorer on a synthetic filled score sheet (zero LLM calls)
        with tempfile.TemporaryDirectory() as td:
            scores_path = Path(td) / "filled_scores.json"
            entries = []
            for c in tasks["cases"][:4]:
                entries.append({
                    "case_id": c["case_id"],
                    "language": c["language"],
                    "arm0": {"scores": {"Q_f": 0.92, "Q_coverage": 0.72, "Q_logic": 0.75, "Q_audience": 0.70, "Q_style": 0.80, "Q_concise": 0.85, "Q_visual": 0.75}, "hard_gate_failures": []},
                    "arm1": {"scores": {"Q_f": 0.94, "Q_coverage": 0.80, "Q_logic": 0.82, "Q_audience": 0.78, "Q_style": 0.84, "Q_concise": 0.84, "Q_visual": 0.80}, "hard_gate_failures": []},
                    "arm2": {"scores": {"Q_f": 0.96, "Q_coverage": 0.90, "Q_logic": 0.88, "Q_audience": 0.88, "Q_style": 0.88, "Q_concise": 0.86, "Q_visual": 0.85}, "hard_gate_failures": []},
                    "blind_pref_arm2_vs_arm1": "arm2_better",
                })
            scores_path.write_text(json.dumps({"entries": entries}), encoding="utf-8")
            rep = scorer.score_blind_results(tasks_file, scores_path)
            self.assertEqual(rep["scored_cases"], 4)
            self.assertGreater(rep["paired_delta_arm2_minus_arm1"]["mean"], 0.0)
            self.assertEqual(rep["blind_preference_arm2_vs_arm1"]["arm2_better"], 4)


if __name__ == "__main__":
    unittest.main()
