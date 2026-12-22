#!/usr/bin/env python3
"""Regression tests for Audit 2026-12-11 Batch 1 (P0):
1. Independent report-audit stricter gate_status preservation (declared blocked MUST NOT become pass; exit code 2).
2. quality_calibration.py unit-vs-ten score scale validation, NaN/Inf/missing-dim rejection, and model_id binding.
3. stage4_ablation_scorer.py strict schema validation (duplicate/unknown/NaN/unnormalized), exact 3/10/15 replay,
   95% paired-t CI, and zero-delta-char efficiency exclusion.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
HANDOFF_DIR = PROJECT_ROOT / "evaluation" / "stage4-ablation-handoff"

for p in (ARCHIVE_SCRIPTS, SHARED_SCRIPTS, HANDOFF_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import quality_calibration as qc  # noqa: E402
import stage4_ablation_scorer as s4  # noqa: E402


def _make_clean_audit_pair(tmp: Path, declared_gate: str | None) -> tuple[Path, Path]:
    (tmp / "inputs").mkdir(exist_ok=True)
    receipt = {
        "project_id": "p0-gate-test",
        "revision": 1,
        "input_sha256": "a" * 64,
        "pages": [{"id": "p01", "svg": "01.svg", "ui_blocks": {}, "chart_assets": {}}],
    }
    author = {"pages": [{"id": "p01", "intent": "content", "title": "结论", "body": "Q3 成本降 12%。"}]}
    (tmp / "engine-receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    (tmp / "inputs" / "presentation.project.json").write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
    cl = ac.build_audit_checklist(tmp, copy_review={})
    cl_path = tmp / "audit-checklist.json"
    cl_path.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
    cl_sha = hashlib.sha256(cl_path.read_bytes()).hexdigest()

    res: dict = {
        "schema": "how-to-report.audit-results.v1",
        "project_id": cl["project_id"],
        "revision": cl["revision"],
        "input_sha256": cl["input_sha256"],
        "checklist_sha256": cl_sha,
        "auditor": {"context": "isolated_clean", "blind_first_read": True, "method": "independent subagent", "viewed_png_pages": ["p01"]},
        "png_pages_viewed": [],
        "objectives": {
            gid: (
                {
                    "status": "pass", "findings": [],
                    "carrier_challenges": [
                        {
                            "page_id": pid,
                            "cognitive_role": f"{pid} 结论展示",
                            "competing_alternatives": [{"modality": "chart", "candidate": f"alt_chart_{i}", "comparison": f"{pid} 对比图表与当前载体直观度"}],
                            "enrichment_check": f"{pid} 检查微图形与图标需求",
                            "verdict": "keep",
                            "rationale": f"{pid} 当前载体满足交付要求",
                        }
                        for i, pid in enumerate(cl.get("visual_carrier_challenge_pages", []))
                    ],
                }
                if gid == "A5_visual_craft" else (
                    {
                        "status": "pass", "findings": [],
                        "headline_reviews": [
                            {
                                "page_id": pid,
                                "summarization_assessment": f"{pid} 标题概括了本页核心结论与动作含义",
                                "declarative_assessment": f"{pid} 陈述自然完整，符合汇报人面向听众视角",
                                "verdict": "pass",
                                "suggested_rewrite": None,
                            }
                            for pid in cl.get("headline_review_pages", [])
                        ],
                    }
                    if gid == "A3_narrative_voice" else {"status": "pass", "findings": []}
                )
            )
            for gid, _ in ac.CORE_OBJECTIVES
        },
        "additional_checks": [],
        "pages_covered": ["p01"],
    }
    if declared_gate is not None:
        res["gate_status"] = declared_gate
    res_path = tmp / "audit-results.json"
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return cl_path, res_path


class TestAuditBatch1P0(unittest.TestCase):
    def test_p0_audit_gate_preserves_stricter_auditor_verdict_and_cli_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Machine computes pass, auditor explicitly declares blocked -> MUST stay blocked & exit code 2!
            cl_path, res_path = _make_clean_audit_pair(root, declared_gate="blocked")
            out = ac.verify_audit_results(cl_path, res_path)
            self.assertEqual(out["computed_gate_status"], "pass")
            self.assertEqual(out["declared_gate_status"], "blocked")
            self.assertEqual(out["gate_status"], "blocked")
            self.assertTrue(out["auditor_stricter_override"])

            # CLI exit code must be 2 (blocked), never 0!
            proc = subprocess.run(
                [sys.executable, "-B", str(SHARED_SCRIPTS / "audit_checklist.py"), "verify", "--checklist", str(cl_path), "--results", str(res_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["gate_status"], "blocked")

            # Machine computes pass, auditor declares conditional -> stays conditional
            cl2, res2 = _make_clean_audit_pair(root, declared_gate="conditional")
            out2 = ac.verify_audit_results(cl2, res2)
            self.assertEqual(out2["gate_status"], "conditional")
            self.assertTrue(out2["auditor_stricter_override"])

            # Machine computes blocked (A1 fail), auditor tries to overclaim pass -> MUST raise!
            r_data = json.loads(res_path.read_text(encoding="utf-8"))
            first_goal = next(iter(r_data["objectives"]))
            r_data["objectives"][first_goal]["status"] = "fail"
            r_data["gate_status"] = "pass"
            res_bad = root / "audit-results-overclaim.json"
            res_bad.write_text(json.dumps(r_data), encoding="utf-8")
            with self.assertRaises(ac.AuditValidationError):
                ac.verify_audit_results(cl_path, res_bad)

    def test_p0_quality_pareto_rejects_nan_missing_dim_and_unnormalized_ten_scale(self) -> None:
        ten_scores = {d: 8.5 for d in qc.QUALITY_DIMS}
        nan_scores = {d: 0.95 for d in qc.QUALITY_DIMS}
        nan_scores["Q_f"] = float("nan")
        missing_scores = {d: 0.95 for d in qc.QUALITY_DIMS if d != "Q_style"}
        valid_unit = {d: 0.95 for d in qc.QUALITY_DIMS}

        res_unit = qc.evaluate_pareto_quality(
            [
                {"id": "raw_ten_in_unit", "scores": ten_scores},
                {"id": "nan_fact", "scores": nan_scores},
                {"id": "missing_dim", "scores": missing_scores},
                {"id": "valid_unit", "scores": valid_unit},
            ],
            score_scale="unit",
        )
        self.assertEqual(res_unit["feasible_ids"], ["valid_unit"])
        self.assertEqual(res_unit["pareto_frontier_ids"], ["valid_unit"])
        rej_ids = {r["id"] for r in res_unit["hard_gate_rejected"]}
        self.assertEqual(rej_ids, {"raw_ten_in_unit", "nan_fact", "missing_dim"})

        # Explicit score_scale="ten": 8.5 -> 0.85 fails Q_f >= 0.90 floor, while 9.2 passes!
        pass_ten = {d: 9.2 for d in qc.QUALITY_DIMS}
        res_ten = qc.evaluate_pareto_quality(
            [{"id": "below_9", "scores": ten_scores}, {"id": "above_9", "scores": pass_ten}],
            score_scale="ten",
        )
        self.assertEqual(res_ten["feasible_ids"], ["above_9"])

        # Model binding guard: mismatched model_id returns T=1.0 uncalibrated
        fake_priors = {"akr06_split_language_calibration": {"model_id": "wpbench_7d_logreg_v1", "recommended_temperatures": {"zh": 1.54}}}
        c_mis = qc.calibrate_logit(1.2, language="zh", priors_payload=fake_priors, model_id="helpsteer2_davidson")
        self.assertFalse(c_mis["calibrated"])
        self.assertEqual(c_mis["temperature_T"], 1.0)
        self.assertEqual(c_mis["temperature_source"], "uncalibrated_model_mismatch")

    def test_p0_stage4_scorer_replays_exact_3_10_15_and_rejects_bad_inputs(self) -> None:
        tasks_p = HANDOFF_DIR / "ablation_tasks.json"
        scores_p = HANDOFF_DIR / "blind_scores_ai_judge.json"
        # Without explicit score_scale="ten", raw 0-10 scores MUST raise ValueError
        with self.assertRaises(ValueError):
            s4.score_blind_results(tasks_p, scores_p)

        # With explicit score_scale="ten", reproduces exact audit counts 3 / 10 / 15
        rep = s4.score_blind_results(tasks_p, scores_p, score_scale="ten")
        self.assertEqual(rep["hard_gate_pass_count"], {"arm0": 3, "arm1": 10, "arm2": 15})
        self.assertEqual(rep["hard_gate_pass_by_language"]["zh"]["arm0"], 1)
        self.assertEqual(rep["hard_gate_pass_by_language"]["zh"]["arm1"], 8)
        self.assertEqual(rep["hard_gate_pass_by_language"]["zh"]["arm2"], 10)
        self.assertEqual(rep["hard_gate_pass_by_language"]["en"]["arm0"], 2)
        self.assertEqual(rep["hard_gate_pass_by_language"]["en"]["arm1"], 2)
        self.assertEqual(rep["hard_gate_pass_by_language"]["en"]["arm2"], 5)
        self.assertAlmostEqual(rep["paired_delta_arm2_minus_arm1"]["ci95_low"], -0.0385, places=4)
        self.assertAlmostEqual(rep["paired_delta_arm2_minus_arm1"]["ci95_high"], 0.3223, places=4)
        self.assertEqual(rep["efficiency_gain_per_1k_chars_nonzero_cases"]["arm1"]["n"], 13)
        self.assertAlmostEqual(rep["efficiency_gain_per_1k_chars_nonzero_cases"]["arm1"]["mean"], 0.01686, places=4)

        # Reject duplicate case_id
        with tempfile.TemporaryDirectory() as td:
            raw = json.loads(scores_p.read_text(encoding="utf-8"))
            raw["entries"].append(raw["entries"][0])
            dup_p = Path(td) / "dup.json"
            dup_p.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(ValueError):
                s4.score_blind_results(tasks_p, dup_p, score_scale="ten")


if __name__ == "__main__":
    unittest.main()
