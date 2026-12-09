"""Tests for v0.37 P2-1 Three-Repository Data Architecture & Sandbox Training -> Local Result Bridge."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import sandbox_bridge as sb  # noqa: E402


def _make_export(**overrides) -> dict:
    payload = overrides.pop("payload", {
        "theta0": [1.5, 1.3, 1.4, 1.0, 1.1],
        "W_context": [[0.2, 0.1, 0.0, 0.0, 0.1]] * 3,
        "learned_decor_weight": -0.35,
    })
    base = {
        "schema_version": sb.SANDBOX_EXPORT_SCHEMA,
        "export_id": "sbx-m04-001",
        "target_module": "M04_preference_weights",
        "target_maturity": "EXPERIMENTAL",
        "created_utc": "2026-12-09T12:00:00Z",
        "sandbox_env": {"python": "3.12", "numpy": "2.2"},
        "datasets_used": [
            {"dataset_id": "OpenBandit", "tier": "direct_available", "sample_count": 50000, "split_grouped_by_source": True},
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": 0,
            "grouped_holdout_verified": True,
            "real_behavioral_trajectories": 0,
        },
        "metrics": {"ope_dr_gain": 0.04},
        "artifact_kind": "visual_policy_shadow_weights",
        "payload": payload,
        "payload_sha256": sb.canonical_sha256(payload),
    }
    base.update(overrides)
    return base


class SandboxDataBridgeTests(unittest.TestCase):
    def test_catalog_covers_all_11_datasets_with_granularity_caveats(self):
        self.assertEqual(len(sb.PUBLIC_DATASET_CATALOG), 11)
        self.assertFalse(sb.DATASET_BY_ID["SlideAudit"]["has_individual_annotator_id"])
        self.assertFalse(sb.DATASET_BY_ID["UICrit"]["has_individual_annotator_id"])
        self.assertTrue(sb.DATASET_BY_ID["Datapoint-2M"]["has_individual_annotator_id"])
        self.assertEqual(sb.DATASET_BY_ID["DesignPref"]["tier"], "requires_author_request")

    def test_3repo_workspace_init_and_sandbox_kit_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            init_rep = sb.init_three_repo_workspace(tdir / "repos")
            self.assertTrue(init_rep["valid"])
            self.assertEqual(len(init_rep["repositories"]), 3)
            self.assertTrue((tdir / "repos" / "01-preference-repo" / "repo-manifest.json").is_file())
            self.assertTrue((tdir / "repos" / "02-behavioral-repo" / "repo-manifest.json").is_file())
            self.assertTrue((tdir / "repos" / "03-engineering-benchmark-repo" / "repo-manifest.json").is_file())

            kit = sb.export_sandbox_kit(tdir / "sandbox-kit")
            self.assertTrue(kit["valid"])
            self.assertEqual(kit["dataset_count"], 11)
            self.assertTrue((tdir / "sandbox-kit" / "sandbox_train_template.py").is_file())
            self.assertTrue((tdir / "sandbox-kit" / "visual-policy.json").is_file())

    def test_sandbox_ingest_blocks_proxy_laundering_tampering_and_k1_poisoning(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # 1. Valid EXPERIMENTAL shadow export succeeds and writes shadow overlay (baseline untouched)
            ok_path = tdir / "ok.json"
            ok_path.write_text(json.dumps(_make_export()), encoding="utf-8")
            res_ok = sb.ingest_sandbox_export(ok_path, local_shadow_dir=tdir / "shadow")
            self.assertTrue(res_ok["valid"], res_ok["errors"])
            self.assertEqual(res_ok["accepted_tier"], "EXPERIMENTAL_SHADOW")
            self.assertTrue(Path(res_ok["written_overlay"]).is_file())
            self.assertTrue(Path(res_ok["written_receipt"]).is_file())

            # 2. Proxy laundering: trying to mark OpenBandit-only export as PRODUCTION MUST FAIL
            launder_path = tdir / "launder.json"
            launder_path.write_text(json.dumps(_make_export(target_maturity="PRODUCTION")), encoding="utf-8")
            res_launder = sb.ingest_sandbox_export(launder_path)
            self.assertFalse(res_launder["valid"])
            self.assertTrue(any("htr_self_built" in e or ">=300" in e for e in res_launder["errors"]))

            # 3. K1 safety violation: positive decorative clutter weight MUST FAIL even in EXPERIMENTAL
            poison_path = tdir / "poison.json"
            poison_path.write_text(json.dumps(_make_export(payload={
                "theta0": [1.0, 1.0, 1.0, 1.0, 1.0],
                "learned_decor_weight": 0.42,
            })), encoding="utf-8")
            res_poison = sb.ingest_sandbox_export(poison_path)
            self.assertFalse(res_poison["valid"])
            self.assertTrue(any("K1" in e for e in res_poison["errors"]))

            # 4. SHA-256 tamper detection
            tamper_path = tdir / "tamper.json"
            tampered = _make_export()
            tampered["payload"]["theta0"][0] = 9.9
            tamper_path.write_text(json.dumps(tampered), encoding="utf-8")
            res_tamper = sb.ingest_sandbox_export(tamper_path)
            self.assertFalse(res_tamper["valid"])
            self.assertTrue(any("payload_sha256 mismatch" in e for e in res_tamper["errors"]))

            # 5. M05 Dawid-Skene warning when SlideAudit lacks annotator IDs + PRODUCTION block
            m05_path = tdir / "m05.json"
            m05_path.write_text(json.dumps(_make_export(
                target_module="M05_dawid_skene_dro",
                target_maturity="PRODUCTION",
                artifact_kind="dawid_skene_posteriors",
                datasets_used=[{"dataset_id": "SlideAudit", "tier": "direct_available", "sample_count": 2400, "split_grouped_by_source": True}],
                payload={"kappa": 0.26},
            )), encoding="utf-8")
            res_m05 = sb.ingest_sandbox_export(m05_path)
            self.assertFalse(res_m05["valid"])
            self.assertGreaterEqual(len(res_m05["warnings"]), 1)

    def test_two_stage_preference_hard_gate_and_behavioral_oscillation_detection(self):
        # 1 case x 3 reviewers = 3 raw judgments, ONLY 1 independent case (never miscounted as 3!)
        base_rec = {
            "schema_version": sb.PREFERENCE_SCHEMA,
            "case_id": "HTR-0001",
            "source_group": "GRP-A",
            "reviewer_id": "R-001",
            "reviewer_domain": "presentation_design",
            "candidate_left": "A",
            "candidate_right": "B",
            "left_right_randomized": True,
            "blind": True,
            "hard_gate": {
                "factual_integrity": True,
                "obligation_complete": True,
                "argument_sound": True,
                "visual_validity": True,
                "task_fit": True,
            },
            "preference": "A_better",
            "preference_strength": "strong",
            "reason": "Clearer hierarchy",
            "timestamp": "2026-12-09T12:00:00Z",
            "model_versions": ["v0.37"],
        }
        r2 = dict(base_rec, reviewer_id="R-002")
        r3 = dict(base_rec, reviewer_id="R-003")
        rep = sb.validate_preference_records([base_rec, r2, r3])
        self.assertTrue(rep["valid"], rep["errors"])
        self.assertEqual(rep["total_raw_judgments"], 3)
        self.assertEqual(rep["independent_cases"], 1)
        self.assertEqual(rep["independent_reviewers"], 3)
        self.assertEqual(rep["cases_with_3plus_independent_reviewers"], 1)
        self.assertFalse(rep["unlock_readiness"]["m04_300_independent_pairs"])
        self.assertTrue(rep["unlock_readiness"]["m05_3_independent_reviewers"])

        # Negative test: hard_gate fails factual_integrity yet preference picks A_better -> BLOCKED
        bad_rec = dict(base_rec, hard_gate=dict(base_rec["hard_gate"], factual_integrity=False))
        rep_bad = sb.validate_preference_records([bad_rec])
        self.assertFalse(rep_bad["valid"])

        # Behavioral trajectory oscillation detection (A -> B -> A ping-pong!)
        hA, hB = "1" * 64, "2" * 64
        traj = {
            "schema_version": sb.TRAJECTORY_SCHEMA,
            "trajectory_id": "traj-001",
            "scenario_ref": "VCB-001",
            "user_context_ref": "U-01",
            "model_version": "v0.37",
            "policy_version": "v0.36.0",
            "rounds": [
                {
                    "round_index": 0, "trigger_reason": "audit_p1",
                    "author_sha256_before": hA, "author_sha256_after": hB,
                    "resolved_target_issue": True, "introduced_new_p0_p1": True,
                    "mutated_facts_or_obligations": False, "stop_reason": "continue",
                },
                {
                    "round_index": 1, "trigger_reason": "audit_p1_revert",
                    "author_sha256_before": hB, "author_sha256_after": hA,
                    "resolved_target_issue": False, "introduced_new_p0_p1": False,
                    "mutated_facts_or_obligations": False, "stop_reason": "oscillation_stop",
                },
            ],
            "final_outcome": {
                "human_accepted": False,
                "human_edit_summary": "reverted oscillation",
                "change_cause": "model_error",
                "timestamp": "2026-12-09T12:10:00Z",
            },
        }
        trep = sb.validate_behavioral_trajectory(traj)
        self.assertTrue(trep["valid"])
        self.assertTrue(trep["oscillation_detected"])


if __name__ == "__main__":
    unittest.main()
