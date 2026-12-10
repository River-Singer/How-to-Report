#!/usr/bin/env python3
"""Unit tests for Stage 5 Offline Research & Shadow Mathematical Lab.

Strictly enforces:
  1. All 5 mathematical engines (M05-A Dawid-Skene EM, M05-B Group/Chi2-DRO, M04 LinUCB/Thompson+K1K2 Guard,
     M12 EWC+PSI+Page-Hinkley, M11 Deterministic vs POMDP & M09/M10 Controlled Local CEC) satisfy mathematical
     invariants and safety assertions.
  2. ZERO production routing intrusion: no file under `project/skill-src/` imports `stage5_offline_research_lab`.
  3. Registry honesty: `deferred-work-registry.yaml` keeps all Stage 5 adaptive items in `RESEARCH` maturity
     with `can_start_now: false` until >=300 real human blind pairs and >=3 independent domain reviewers exist.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "evaluation" / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import stage5_offline_research_lab as s5  # noqa: E402


class TestStage5OfflineResearchLab(unittest.TestCase):
    def test_m05a_dawid_skene_beats_majority_vote_with_adversarial_rater(self) -> None:
        rng = np.random.default_rng(7)
        n = 400
        y_true = rng.integers(0, 3, size=n)
        ann = np.zeros((n, 5), dtype=np.int64)

        def noisy(acc: float) -> np.ndarray:
            out = y_true.copy()
            flip = rng.random(n) > acc
            out[flip] = (out[flip] + rng.integers(1, 3, size=int(np.sum(flip)))) % 3
            return out

        ann[:, 0] = noisy(0.90)
        ann[:, 1] = noisy(0.86)
        ann[:, 2] = noisy(0.55)
        # R3 biased toward class 2
        r3 = noisy(0.60)
        r3[rng.random(n) < 0.45] = 2
        ann[:, 3] = r3
        # R4 adversarial inverted (0 <-> 2)
        inv = np.array([2, 1, 0])
        ann[:, 4] = np.where(rng.random(n) < 0.85, inv[y_true], y_true)

        res = s5.dawid_skene_em(ann, num_classes=3)
        em_acc = float(np.mean(res["em_predictions"] == y_true))
        mv_acc = float(np.mean(res["mv_predictions"] == y_true))
        self.assertGreater(em_acc, mv_acc + 0.05)
        self.assertGreater(em_acc, 0.90)
        # Adversarial rater must have low diagonal competence (<0.50) AND high 0<->2 inversion mass (>0.70)
        self.assertLess(res["rater_estimated_diag_accuracy"][4], 0.50)
        cm4 = res["confusion_matrices"][4]
        self.assertGreater(cm4[0][2], 0.70)
        self.assertGreater(cm4[2][0], 0.70)

    def test_m05b_chi2_dro_monotone_in_rho_and_dominates_mean(self) -> None:
        losses = np.array([0.1, 0.2, 0.3, 0.9, 1.8, 0.15, 0.25, 1.4], dtype=np.float64)
        mean_l = float(np.mean(losses))
        r0 = s5.chi2_dro_upper_bound(losses, rho=0.0)
        r25 = s5.chi2_dro_upper_bound(losses, rho=0.25)
        r50 = s5.chi2_dro_upper_bound(losses, rho=0.50)
        self.assertAlmostEqual(r0, mean_l, places=3)
        self.assertGreater(r25, r0)
        self.assertGreater(r50, r25)

    def test_m04_bandit_k1k2_guard_triggers_only_under_poisoning(self) -> None:
        rng = np.random.default_rng(11)
        w_true = np.array([1.8, 1.2, 0.7, 0.2, 0.1])
        rows = []
        for _ in range(4500):
            x = rng.normal(0.0, 1.0, size=5)
            p = 1.0 / (1.0 + np.exp(-float(x @ w_true)))
            y = 2 if rng.random() < p else 0
            rows.append({"delta_5d": x.tolist(), "outcome_3way": y})
        res = s5.run_contextual_bandit_stress(rows, seed=11)
        self.assertTrue(res["clean_stream_zero_false_rollback"])
        self.assertFalse(res["clean_stream"]["guarded_linucb"]["rollback_triggered"])
        self.assertTrue(res["adversarial_poison_stream"]["guarded_linucb"]["rollback_triggered"])
        self.assertGreaterEqual(res["adversarial_poison_stream"]["guarded_linucb"]["detection_latency"], 0)
        self.assertTrue(res["k1k2_safety_guard_verified"])

    def test_m12_psi_and_page_hinkley_detect_distribution_shift(self) -> None:
        rng = np.random.default_rng(19)
        ref = rng.normal(0.0, 1.0, size=600)
        same = rng.normal(0.0, 1.0, size=600)
        shifted = rng.normal(1.2, 1.0, size=600)
        self.assertLess(s5.compute_psi(ref, same), 0.10)
        self.assertGreater(s5.compute_psi(ref, shifted), 0.25)

        stream = [0.20] * 150 + [0.85] * 100
        ph = s5.page_hinkley_detector(stream, delta=0.05, threshold=8.0)
        self.assertTrue(ph["detected"])
        self.assertGreaterEqual(ph["detected_at_index"], 150)

    def test_m11_pomdp_and_m09_controlled_cec_safety_invariants(self) -> None:
        m11 = s5.run_m11_deterministic_vs_pomdp_study()
        self.assertEqual(m11["n_scenarios"], 20)
        self.assertGreaterEqual(m11["pomdp_2step_total_net_voi"], m11["deterministic_total_net_voi"])

        cec = s5.run_m09_controlled_cec_stress(n_trajectories=40, seed=42)
        self.assertTrue(cec["safety_gates_passed"])
        self.assertEqual(cec["controlled_local_cec"]["ping_pong_oscillation_rate"], 0.0)
        self.assertEqual(cec["controlled_local_cec"]["fact_lock_destruction_rate"], 0.0)
        self.assertEqual(cec["controlled_local_cec"]["bounded_termination_rate"], 1.0)
        self.assertGreater(cec["uncontrolled_greedy"]["ping_pong_oscillation_rate"], 0.25)

    def test_zero_production_routing_intrusion_and_registry_lock(self) -> None:
        # 1. Verify NO file under skill-src/ references stage5_offline_research_lab
        skill_src = PROJECT_ROOT / "skill-src"
        hits = []
        for py in skill_src.rglob("*.py"):
            txt = py.read_text(encoding="utf-8", errors="ignore")
            if "stage5_offline_research_lab" in txt:
                hits.append(str(py))
        self.assertEqual(hits, [], f"Stage 5 offline lab must NEVER be imported in skill-src/: {hits}")

        # 2. Verify deferred-work-registry.yaml keeps Stage 5 items strictly locked in RESEARCH
        reg_text = (PROJECT_ROOT / "evaluation" / "deferred-work-registry.yaml").read_text(encoding="utf-8")
        for locked_id in (
            "m04-online-preference-learning",
            "m05-dro-dawid-skene",
            "m12-ewc-continual-learning",
            "m11-pomdp-probabilistic-voi",
            "m09-m10-controlled-cec",
        ):
            idx = reg_text.find(f'id: "{locked_id}"')
            self.assertGreater(idx, -1, f"Missing registry entry {locked_id}")
            block = reg_text[idx : idx + 450]
            self.assertIn('maturity: "RESEARCH"', block, f"{locked_id} must remain RESEARCH")
            self.assertIn("can_start_now: false", block, f"{locked_id} production promotion must remain locked")


if __name__ == "__main__":
    unittest.main()
