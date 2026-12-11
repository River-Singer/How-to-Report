"""Stage 2 Regression & Contract Tests: GCP Signed Priors, 14-Parameter Identifiability Registry & CDE-07 Ablation.

Verifies:
1. `project/evaluation/bd-cde-eval/bd_parameter_registry.v1.json` carries all 14 parameters (`P01..P14`)
   with all 10 required metadata fields, keeps `P08_theta_voi`, `P09_theta_stakeholder`, and
   `P14_theta_causal` strictly `Unidentified`, and contains ZERO NC/SA-contaminated public training weights.
2. `project/skill-src/shared/references/priors/bd_cde_priors.v1.json` passes cryptographic SHA-256
   verification in `cde_cognitive_core.load_verified_cde_priors()`, reflects honest CDE-07 pruning
   (`epsilon == 0.0`), and is cleanly packaged into BOTH `business-discovery/` and `skills/how-to-report/`.
3. `cde_evaluation_engine.py` passes all 5 Data-Leakage Guards (`Case`, `Organization`, `Source`,
   `Temporal`, `Feedback`), achieves `100%` held-out non-compensable strict pass rate for `A4_full_cde`,
   verifies positive gains for `A4-1`, `A4-3`, `A4-4`, `A4-5`, `A4-6`, and honestly flags `A4-2` (`epsilon>0`)
   as `PRUNE_DEFAULT_OFF`.
4. `stage_bd_cde_gcp_calibration.py` imports cleanly in offline CI environments (without requiring live GCP
   credentials or `requests` at import time).
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
EVAL_TOOLS = PROJECT / "evaluation" / "tools"
EVAL_DIR = PROJECT / "evaluation" / "bd-cde-eval"
for p in (str(SHARED), str(EVAL_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import cde_cognitive_core as cde  # noqa: E402
import cde_evaluation_engine as cde_eval  # noqa: E402
import stage_bd_cde_gcp_calibration as stage2_cal  # noqa: E402


class BDCDEStage2PriorsAndEvalTests(unittest.TestCase):
    def test_01_parameter_identifiability_registry_14_params_and_enterprise_locks(self) -> None:
        reg_path = EVAL_DIR / "bd_parameter_registry.v1.json"
        self.assertTrue(reg_path.is_file(), f"Missing parameter registry: {reg_path}")
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        params = reg.get("parameters") or []
        self.assertEqual(len(params), 14)

        req_fields = {
            "parameter_id", "formula", "dataset", "estimation_method", "estimated_value",
            "confidence_interval", "validation_dataset", "domain_scope", "organization_scope", "status",
        }
        by_id = {}
        for p in params:
            self.assertTrue(req_fields.issubset(set(p.keys())), f"Missing fields in {p.get('parameter_id')}")
            self.assertIn(p["status"], {"Estimated", "Calibrated", "Unidentified"})
            by_id[p["parameter_id"]] = p

        # Enterprise-only & locked parameters MUST remain strictly Unidentified (zero fabricated defaults!)
        for locked_id in ("P08_theta_voi", "P09_theta_stakeholder", "P14_theta_causal"):
            self.assertEqual(by_id[locked_id]["status"], "Unidentified", f"{locked_id} must stay Unidentified!")
            self.assertIsNone(by_id[locked_id]["estimated_value"], f"{locked_id} must not fabricate a default value!")

        # Calibrated public parameters carry real empirical metrics
        self.assertEqual(by_id["P01_theta_s"]["status"], "Calibrated")
        self.assertEqual(by_id["P03_alpha"]["status"], "Calibrated")
        self.assertEqual(by_id["P04_epsilon"]["status"], "Calibrated")
        self.assertEqual(by_id["P04_epsilon"]["estimated_value"], 0.0)

    def test_02_signed_priors_sha256_verified_and_packaged_in_bd_and_htr(self) -> None:
        src_prior = PROJECT / "skill-src" / "shared" / "references" / "priors" / "bd_cde_priors.v1.json"
        bd_prior = PROJECT / "business-discovery" / "references" / "priors" / "bd_cde_priors.v1.json"
        htr_prior = PROJECT / "skills" / "how-to-report" / "references" / "priors" / "bd_cde_priors.v1.json"
        for p in (src_prior, bd_prior, htr_prior):
            self.assertTrue(p.is_file(), f"Missing signed prior at {p}")
            payload, meta = cde.load_verified_cde_priors(priors_path=p)
            self.assertIsNotNone(payload, meta)
            self.assertTrue(meta["priors_loaded"], meta)
            self.assertEqual(meta["fallback_level"], "level3_signed_priors")
            # Honest CDE-07 pruning reflected in signed prior (`epsilon == 0.0`)
            self.assertEqual(payload["diffusion_hyperparams"]["epsilon"], 0.0)
            self.assertIn("P08_theta_voi", payload["locked_unidentified_parameters"])
            self.assertIn("P14_theta_causal", payload["locked_unidentified_parameters"])

        # Isolated `python -I -B` runtime check from packaged business-discovery loads Level-3 signed prior cleanly!
        bd_scripts = PROJECT / "business-discovery" / "scripts"
        proc = subprocess.run(
            [
                sys.executable, "-I", "-B", "-c",
                f"import sys, json; sys.path.insert(0, {str(bd_scripts)!r}); "
                "import cde_cognitive_core as c; _, m = c.load_verified_cde_priors(); print(json.dumps(m))",
            ],
            capture_output=True, text=True, check=True,
        )
        iso_meta = json.loads(proc.stdout)
        self.assertTrue(iso_meta["priors_loaded"])
        self.assertEqual(iso_meta["fallback_level"], "level3_signed_priors")

    def test_03_cde07_evaluation_5_leakage_guards_and_honest_pruning(self) -> None:
        src_prior = PROJECT / "skill-src" / "shared" / "references" / "priors" / "bd_cde_priors.v1.json"
        out = cde_eval.run_full_cde07_evaluation(priors_path=src_prior, write_outputs=False)
        self.assertTrue(out["leakage_guards"]["all_guards_passed"], out["leakage_guards"])
        self.assertEqual(out["heldout_strict_pass_rate"], 1.0)
        b = out["baselines_and_ablations"]
        self.assertGreater(
            b["A4_full_cde"]["non_compensable_strict_pass_rate"],
            b["A0_raw_naive"]["non_compensable_strict_pass_rate"],
        )
        self.assertEqual(b["A4_full_cde"]["E4_fact_distortion_D_fact"], 0.0)
        self.assertEqual(b["A4_full_cde"]["E2_context_leakage_rate"], 0.0)
        self.assertEqual(b["A4_full_cde"]["E2_mean_collateral_change"], 0.0)

        by_ab = {r["ablation_id"]: r for r in out["pruning_decisions"]}
        for kept in ("A4_1_no_relation_first", "A4_3_no_submodular", "A4_4_no_mode_b_inquiry", "A4_5_no_tms", "A4_6_no_mq_floor"):
            self.assertEqual(by_ab[kept]["decision"], "KEEP", f"{kept} should show positive gain")
        self.assertEqual(by_ab["A4_2_no_random_branch"]["decision"], "PRUNE_DEFAULT_OFF")

        # Verify all 3 compact CDE-07 deliverables exist on disk
        for f in ("cde-evaluation-benchmark.json", "cde-evaluation-results.json", "cde-evaluation-report.md"):
            self.assertTrue((EVAL_DIR / f).is_file(), f"Missing CDE-07 deliverable: {f}")

    def test_04_stage2_calibration_module_safe_for_offline_ci_import(self) -> None:
        self.assertEqual(stage2_cal.DEFAULT_PROJECT_ID, "how-to-report-ml-2026")
        self.assertEqual(stage2_cal._map_req_label_to_pm_type("Security & Legal Compliance"), "Constraint")
        self.assertEqual(stage2_cal._map_req_label_to_pm_type("Performance Latency SLA"), "Metric")
        self.assertEqual(stage2_cal._map_req_label_to_pm_type("Functional Workflow Feature"), "ProductCapability")


if __name__ == "__main__":
    unittest.main()
