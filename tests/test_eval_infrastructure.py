"""Tests for v0.37 P0-1 HTR Evaluation Infrastructure, Registry, Telemetry & Clean-Clone Reproducibility."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
SCRIPTS_DIR = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import eval_infra  # noqa: E402


class EvalInfrastructureTest(unittest.TestCase):
    def test_deferred_work_registry_valid(self):
        reg_path = PROJECT_ROOT / "evaluation" / "deferred-work-registry.yaml"
        report = eval_infra.validate_deferred_registry(reg_path)
        self.assertTrue(report["valid"], report["errors"])
        self.assertGreaterEqual(report["item_count"], 18)
        self.assertIn("vcb-benchmark-curation", report["startable_now"])
        self.assertIn("route-ir-native-connector", report["startable_now"])
        self.assertNotIn("m04-online-preference-learning", report["startable_now"])
        self.assertNotIn("m09-m10-controlled-cec", report["startable_now"])

    def test_vcb_104_public_provenance_stratification_and_form_repair(self):
        vcb_path = PROJECT_ROOT / "evaluation" / "vcb" / "vcb-104-public.jsonl"
        report = eval_infra.validate_benchmark_dataset([vcb_path])
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["total_cases"], 104)
        self.assertEqual(report["stratified_provenance_counts"]["public_real"], 42)
        self.assertEqual(report["stratified_provenance_counts"]["literature"], 18)
        self.assertEqual(report["stratified_provenance_counts"]["synthetic_control"], 44)
        self.assertEqual(report["source_group_counts_by_provenance"]["public_real"], 9)
        self.assertEqual(report["stratum_counts"]["form"], 5)
        self.assertEqual(report["human_gold_counts"]["total"], 0)
        self.assertTrue(report["real_vs_non_real_strict_split"]["mixing_forbidden"])

    def test_blocks_source_group_split_leakage_and_private_in_public(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            bad_jsonl = tdir / "leak.jsonl"
            base = {
                "schema_version": "htr.benchmark-case.v1",
                "case_id": "LEAK-01",
                "provenance": {
                    "type": "public_real",
                    "source_group": "GRP-1",
                    "source_refs": ["S1"],
                    "anonymized": True,
                    "storage_tier": "public",
                },
                "scenario": {
                    "domain": "financial_analysis",
                    "stratum": "financial",
                    "intent": "compare",
                    "title": "Case 1",
                    "experiment_type": "preference",
                    "audience_context": {},
                    "split_group": "train",
                },
                "evidence": {"facts": {}, "assumptions": [], "unknowns": [], "obligations": []},
                "candidates": [{"candidate_id": "A", "asset_or_strategy": "ui.kpi_strip", "output_ref": None}],
                "evaluation": {
                    "human_preference": "A_better",
                    "reasons": ["clearer"],
                    "reviewer_ref": "rev-1",
                    "evidence_refs": [],
                    "status": "labeled",
                },
                "execution": {
                    "model_version": None, "policy_version": None, "asset_registry_version": None,
                    "prompt_hash": None, "render_hash": None,
                },
            }
            case2 = json.loads(json.dumps(base))
            case2["case_id"] = "LEAK-02"
            case2["scenario"]["split_group"] = "test"
            case3 = json.loads(json.dumps(base))
            case3["case_id"] = "PRIV-LEAK"
            case3["provenance"]["type"] = "internal_real"
            case3["provenance"]["storage_tier"] = "public"
            bad_jsonl.write_text(
                "\n".join(json.dumps(c) for c in (base, case2, case3)) + "\n",
                encoding="utf-8",
            )
            rep = eval_infra.validate_benchmark_dataset([bad_jsonl])
            self.assertFalse(rep["valid"])
            self.assertIn("GRP-1", rep["split_leakage_groups"])
            self.assertTrue(any("internal_real" in e for e in rep["errors"]))

    def test_report_engine_trace_out_and_unified_receipt_inspector(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            trace_file = tdir / "route-trace.json"
            proc = subprocess.run(
                [
                    sys.executable, "-I", str(SCRIPTS_DIR / "report_engine.py"),
                    "route", "--intent", "跨部门审批流程泳道图，6阶段4部门",
                    "--trace-out", str(trace_file),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(trace_file.is_file())
            inspected = eval_infra.inspect_unified_receipt(trace_file)
            self.assertTrue(inspected["valid"])
            self.assertEqual(inspected["kind"], "htr_execution_trace")
            self.assertEqual(inspected["command"], "route")
            self.assertIsNotNone(inspected["policy_version"])
            self.assertIsNotNone(inspected["asset_registry_version"])
            raw_trace = json.loads(trace_file.read_text(encoding="utf-8"))
            self.assertEqual(raw_trace["outcome_summary"]["top_candidate"], "ui.swimlane_flow")

            # Also verify failure archival into a runtime_failure benchmark case
            archived = eval_infra.archive_failure_case(
                case_id="FAIL-001",
                title="Swimlane sparse false positive",
                domain="business_process",
                stratum="process",
                intent="role x stage lookup",
                failure_summary="FLOW-02 warned without checking lane_query_required",
                trace_path=trace_file,
                storage_tier="private_external",
            )
            self.assertEqual(archived["provenance"]["type"], "runtime_failure")
            self.assertEqual(archived["execution"]["receipt_sha256"], inspected["receipt_sha256"])

            # Verify compatibility with report_calculate.py receipt format
            calc_receipt = tdir / "calculation-receipt.json"
            calc_receipt.write_text(
                json.dumps({
                    "calculation_profile": "0.1",
                    "input_sha256": "a" * 64,
                    "spec_sha256": "b" * 64,
                    "result_sha256": "c" * 64,
                    "independent_review": "not_run",
                    "source_authenticity": "not_assessed",
                }),
                encoding="utf-8",
            )
            calc_info = eval_infra.inspect_unified_receipt(calc_receipt)
            self.assertTrue(calc_info["valid"])
            self.assertEqual(calc_info["kind"], "report_calculate_receipt")
            self.assertEqual(calc_info["statuses"]["audit_status"], "not_run")

    def test_private_boundary_clean(self):
        rep = eval_infra.check_private_boundary(PROJECT_ROOT)
        self.assertTrue(rep["valid"], rep["forbidden_path_hits"])

    def test_solve_and_validate_standalone_clone_compatible(self):
        solver = PROJECT_ROOT / "docs" / "research" / "20261209-math-vsc-ple" / "solve_and_validate_htr_models.py"
        env = dict(os.environ)
        # Force non-existent external paths to simulate a clean standalone Git clone
        env["HTR_EXTERNAL_FEISHU_CN"] = str(PROJECT_ROOT / "__nonexistent_cn__.json")
        env["HTR_EXTERNAL_FEISHU_EN"] = str(PROJECT_ROOT / "__nonexistent_en__.json")
        proc = subprocess.run([sys.executable, str(solver)], capture_output=True, text=True, env=env, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["evidence_provenance"]["standalone_clone_compatible"])
        self.assertEqual(payload["part1_vsc_tri_state_and_feishu"]["assertions_passed"], 42)
        self.assertFalse(payload["evidence_provenance"]["optional_external_decks_present"]["feishu_cn"])


if __name__ == "__main__":
    unittest.main()
