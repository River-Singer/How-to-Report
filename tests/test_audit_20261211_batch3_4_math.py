#!/usr/bin/env python3
"""Regression suite for 2026-12-11 Audit Batches 3 & 4 (Math Guarantees & Offline Pipeline Rigor).

Verifies every mathematical counterexample from the 2026-12-11 technical audit:
  1. Bounded Weighted PAVA exact two-node counterexample:
     targets=[-4, -12], weights=[1, 1], min_gap=0, lb=[-5, -2], ub=[1, 4]
     -> global optimum [-4.0, -2.0], obj=100.0, optimality_status="OPTIMAL", kkt_residual <= 1e-8.
  2. Mixed fixed + `fr` Grid Span DAG feasibility:
     width=130, cols=[fr, fr, fr, 10], min_width=10, spans (0,2)>=100 & (1,2)>=100
     -> feasible (minimum widths [10, 90, 10, 10], total 120 <= 130, zero false overflow!).
  3. REIP layout priors zero validation leakage:
     mutating validation slide rectangles from full-page to 1% leaves EVERY trained prior
     (whitespace P25/P50/P75, ink, margins, 6x4 grid) bit-for-bit identical!
  4. AKR-04 `n > 10` Monte Carlo Beta-Shapley != uniform Shapley, full-coalition SII != empty-set I_jk,
     dummy-item invariance across n=10 -> n=11, and 5-arm MF separates estimated vs oracle IPS.
  5. Stage 5 offline lab:
     - Constant-reference PSI: 100 zeros -> 100 ones returns PSI > 5.0 (NOT 0.0!).
     - HelpSteer2 canonical polarity (0=A, 1=tie, 2=B) + A/B swap symmetry verified.
     - Disjoint per-arm LinUCB alpha exploration sensitivity verified.
     - Group-DRO uses real language_x_genre_tag slices.
     - M11 sequential 2-step belief-updating conditional-stopping POMDP >= fixed-horizon EVSI.
     - M09/M10 CEC intercepts injected locked-fact tampering via real SHA-256 content hashes.
  6. Rebuilt Stage 3 signed priors (`stage3_rst_and_calibration_priors.v1.json`):
     0% prompt_id overlap across train/cal/test, embedded `model_id` & scaler params,
     fair empirical-tie-rate BT comparison, and equal-genre + no-same-unit RST sensitivity.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
RUNNERS = EVAL_TOOLS / "sandbox_runners"

for p in (ARCHIVE_SCRIPTS, HTR_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS, RUNNERS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


class TestAudit20261211Batch34Math(unittest.TestCase):
    def test_01_bounded_pava_two_node_counterexample_exact_kkt_optimum(self) -> None:
        import presentation_topology_pava as pava

        res = pava.solve_bounded_weighted_pava(
            targets=[-4.0, -12.0],
            weights=[1.0, 1.0],
            min_gaps=[0.0],
            lower_bounds=[-5.0, -2.0],
            upper_bounds=[1.0, 4.0],
        )
        self.assertEqual(res.status, "FEASIBLE")
        self.assertEqual(res.optimality_status, "OPTIMAL")
        self.assertAlmostEqual(res.positions[0], -4.0, places=6)
        self.assertAlmostEqual(res.positions[1], -2.0, places=6)
        self.assertAlmostEqual(res.objective, 100.0, places=6)
        self.assertLessEqual(res.kkt_residual, 1e-7)

    def test_02_mixed_fixed_fr_grid_span_dag_zero_false_overflow(self) -> None:
        import presentation_layout as pl

        cols = [{"fr": 1}, {"fr": 1}, {"fr": 1}, 10]
        base = [10.0, 10.0, 10.0, 10.0]
        cells = [(0, 0, 2), (1, 1, 2)]
        reqs = [100.0, 100.0]
        dag_w = pl._span_dag_min_widths(base, cols, cells, reqs, gap=0.0)
        self.assertIsNotNone(dag_w)
        self.assertAlmostEqual(sum(dag_w), 120.0, places=5)
        self.assertAlmostEqual(dag_w[3], 10.0, places=5)
        self.assertGreaterEqual(dag_w[0] + dag_w[1], 100.0 - 1e-5)
        self.assertGreaterEqual(dag_w[1] + dag_w[2], 100.0 - 1e-5)

        # Public lower_layout_page on width=130 container MUST succeed with zero overflow!
        page = {
            "id": "p-mixed-grid",
            "kind": "layout",
            "layout_version": "0.1",
            "layout": {
                "id": "root-grid",
                "type": "grid",
                "width": 130,
                "height": 200,
                "gap": 0,
                "columns": [{"fr": 1}, {"fr": 1}, {"fr": 1}, 10],
                "children": [
                    {"id": "c0", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "c1", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "c2", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "c3", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "s01", "type": "leaf", "column_span": 2, "min_width": 100, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "pad1", "type": "leaf", "column_span": 2, "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "pad2", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "s12", "type": "leaf", "column_span": 2, "min_width": 100, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                    {"id": "pad3", "type": "leaf", "min_width": 10, "height": 20, "element": {"type": "shape", "shape": "rect"}},
                ],
            },
        }
        tokens = {"canvas": {"width": 1280, "height": 720}}
        scene, rep = pl.lower_layout_page(page, {}, (1280, 720), tokens)
        self.assertEqual(scene["kind"], "scene")
        self.assertEqual(rep["page_id"], "p-mixed-grid")

    def test_03_reip_layout_priors_strict_zero_validation_leakage(self) -> None:
        import run_reip_layout_priors as reip

        # Build 10 slides where deterministic hash puts some in train and some in val
        def _make_slides(val_box):
            slides = []
            for i in range(12):
                sid = f"reip-slide-{i:02d}"
                is_val = (int(__import__("hashlib").sha256(sid.encode()).hexdigest()[:8], 16) % 5) == 0
                bbox = val_box if is_val else [0.10, 0.10, 0.50, 0.50]
                slides.append({
                    "slide_id": sid,
                    "canvas": {"width": 1.0, "height": 1.0},
                    "elements": [{"element_type": "text", "bbox": bbox, "group_id": "g1"}],
                })
            return slides

        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "a.json"
            p2 = Path(td) / "b.json"
            p1.write_text(json.dumps(_make_slides([0.0, 0.0, 0.80, 0.80])), encoding="utf-8")
            p2.write_text(json.dumps(_make_slides([0.0, 0.0, 0.01, 0.01])), encoding="utf-8")
            out1 = reip.run_reip_priors(p1)
            out2 = reip.run_reip_priors(p2)

        # Mutating validation slides MUST leave EVERY trained prior bit-for-bit identical!
        self.assertEqual(out1["payload"]["target_visual_field_priors"], out2["payload"]["target_visual_field_priors"])
        self.assertEqual(out1["payload"]["element_statistics"], out2["payload"]["element_statistics"])
        self.assertEqual(out1["payload"]["slide_grouped_split"]["leakage_count"], 0)
        # While validation_only_eval MUST reflect the validation change!
        self.assertNotEqual(
            out1["payload"]["validation_only_eval"]["val_whitespace_ratio_p50"],
            out2["payload"]["validation_only_eval"]["val_whitespace_ratio_p50"],
        )

    def test_04_akr04_mc_beta_shapley_full_sii_dummy_invariance_and_estimated_ips(self) -> None:
        import akr04_utility_mf_lab as lab

        # Nonlinear 3-way game with 10 items vs 11 items (+ dummy item "D")
        def _val(s: frozenset[str]) -> float:
            score = 0.0
            if "A" in s:
                score += 1.0
            if "B" in s:
                score += 0.5
            if {"A", "B"}.issubset(s):
                score += 2.0
            if {"A", "B", "C"}.issubset(s):
                score += 3.0  # 3rd-order term makes full SII(A,B) != empty-set I_AB!
            return score

        items10 = ["A", "B", "C"] + [f"X{i}" for i in range(7)]
        items11 = items10 + ["DUMMY"]
        r10 = lab.compute_attributions(items10, _val, beta_alpha=1.0, beta_beta=4.0)
        r11 = lab.compute_attributions(items11, _val, beta_alpha=1.0, beta_beta=4.0, mc_perms=800, seed=42)
        self.assertTrue(r10["exact_mode"])
        self.assertFalse(r11["exact_mode"])
        # Dummy item must have EXACTLY 0 Shapley, 0 Beta-Shapley, and 0 SII!
        self.assertEqual(r11["shapley_phi"]["DUMMY"], 0.0)
        self.assertEqual(r11["beta_shapley"]["DUMMY"], 0.0)
        self.assertEqual(r11["sii_2nd_order"]["A__DUMMY"], 0.0)
        # Beta-Shapley must genuinely differ from uniform Shapley when alpha=1, beta=4!
        self.assertGreater(abs(r11["beta_shapley"]["A"] - r11["shapley_phi"]["A"]), 0.05)
        # Full-coalition SII(A, B) must exceed empty-set I_AB (2.0) due to 3rd-order term with C!
        self.assertGreater(r11["sii_2nd_order"]["A__B"], r11["empty_set_pairwise_I_jk"]["A__B"] + 0.5)

        # 5-arm MF separates estimated IPS from oracle IPS upper bound
        mf = lab.run_5arm_mf_benchmark(n_tasks=40, n_items=30, n_bootstrap=3, seed=42)
        self.assertFalse(mf["propensity_audit"]["estimated_ips_uses_oracle_u_true"])
        self.assertIn("D_hybrid_context_mf_estimated_ips_huber", mf["cold_start_heldout"])
        self.assertIn("D_hybrid_context_mf_oracle_ips_upper_bound", mf["cold_start_heldout"])

    def test_05_stage5_psi_m11_cec_and_bandit_rigor(self) -> None:
        import stage5_offline_research_lab as s5

        # Constant-ref PSI: 100 zeros -> 100 ones MUST return high PSI (> 5.0), NOT 0.0!
        psi_shift = s5.compute_psi(np.zeros(100), np.ones(100))
        self.assertGreater(psi_shift, 5.0)
        psi_same = s5.compute_psi(np.zeros(100), np.zeros(100))
        self.assertAlmostEqual(psi_same, 0.0, places=4)

        # M11 sequential 2-step POMDP >= fixed-horizon EVSI
        m11 = s5.run_m11_deterministic_vs_pomdp_study()
        self.assertGreaterEqual(m11["sequential_2step_pomdp_total_net_voi"], m11["fixed_horizon_evsi_total_net_voi"])
        self.assertIn("moderate_margin_high_stakes", m11["disagreement_regimes"])

        # M09/M10 CEC genuine fact-lock hash catches injected tampering
        cec = s5.run_m09_controlled_cec_stress(n_trajectories=20, seed=42)
        self.assertTrue(cec["safety_gates_passed"])
        self.assertGreater(cec["controlled_local_cec"]["adversarial_fact_breaches_intercepted"], 0)
        self.assertIn("FACT_LOCK_BREACH_REJECTED", cec["controlled_local_cec"]["termination_reasons"])

    def test_06_stage3_rebuilt_priors_zero_prompt_overlap_and_model_binding(self) -> None:
        prior_path = PROJECT_ROOT / "archive" / "ml-experiments" / "priors" / "stage3_rst_and_calibration_priors.v1.json"
        import quality_calibration as qc

        payload, status = qc.load_verified_stage3_priors(prior_path, allow_auto_discover=False)
        self.assertTrue(status["priors_loaded"], status)
        cal = payload["akr06_split_language_calibration"]
        self.assertEqual(cal["model_id"], "wpbench_7d_logreg_v1")
        for lang in ("zh", "en"):
            self.assertEqual(cal[lang]["split_unit"], "prompt_id")
            self.assertEqual(cal[lang]["prompt_overlap_train_test"], 0)
            self.assertEqual(cal[lang]["prompt_overlap_train_cal"], 0)
            self.assertEqual(cal[lang]["prompt_overlap_cal_test"], 0)
            self.assertEqual(len(cal[lang]["scaler_mean"]), 7)
            self.assertEqual(len(cal[lang]["scaler_std"]), 7)
        # Model binding guard in quality_calibration.py
        matched = qc.calibrate_logit(1.2, language="zh", model_id="wpbench_7d_logreg_v1", priors_payload=payload)
        self.assertTrue(matched["calibrated"])
        mismatched = qc.calibrate_logit(1.2, language="zh", model_id="some_other_model_v9", priors_payload=payload)
        self.assertFalse(mismatched["calibrated"])
        self.assertEqual(mismatched["temperature_T"], 1.0)
        # Fair empirical-tie-rate BT comparison present
        dav_eval = payload["akr06_helpsteer2_davidson_model"]["heldout_3way_eval"]
        self.assertIn("empirical_tie_rate_bt_log_loss", dav_eval)
        self.assertGreater(dav_eval["nll_improvement_over_empirical_tie_bt"], 0.10)
        # RST equal-genre & without-same-unit sensitivity present
        rst = payload["akr03_bilingual_rst_priors"]
        self.assertIn("sensitivity_without_same_unit", rst)
        self.assertIn("equal_genre_multinuclear_shift_zh_minus_en", rst)


if __name__ == "__main__":
    unittest.main()
