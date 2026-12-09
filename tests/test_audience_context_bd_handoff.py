"""Tests for v0.37 P0-2 Audience Context v1 & BD-HTR Versioned Handoff Contract."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import bd_htr_handoff  # noqa: E402
import eval_infra  # noqa: E402
import presentation_semantic_compiler as vsc  # noqa: E402
import presentation_visual_router as router  # noqa: E402


class AudienceContextAndBDHandoffTests(unittest.TestCase):
    def test_forbids_personality_score_in_audience_context(self):
        with self.assertRaises(ValueError):
            vsc.normalize_audience_context({
                "raw_description": "test",
                "personality_score": {"analytical": 0.9},
            })

    def test_same_audience_switches_constraints_across_three_tasks(self):
        base_obs = [
            {"behavior": "周会只看3分钟结论，跳过技术细节", "source_ref": "o1", "epistemic_status": "observed", "applicable_context": "routine_sync"},
            {"behavior": "预算审批追问投资回报与精确口径", "source_ref": "o2", "epistemic_status": "observed", "applicable_context": "budget_approval"},
            {"behavior": "涉密项目要求详细安全控制与技术细节", "source_ref": "o3", "epistemic_status": "observed", "applicable_context": "security_review"},
        ]
        routine = vsc.normalize_audience_context({
            "raw_description": "分管副总",
            "observations": base_obs,
            "current_task": {"objective": "routine_sync", "time_budget_seconds": 300},
            "active_preferences": ["结论前置"],
            "mandatory_obligations": [],
        })
        budget = vsc.normalize_audience_context({
            "raw_description": "分管副总",
            "observations": base_obs,
            "current_task": {"objective": "budget_approval", "time_budget_seconds": 600},
            "mandatory_obligations": ["预算口径需精确对账"],
        })
        security = vsc.normalize_audience_context({
            "raw_description": "分管副总",
            "observations": base_obs,
            "current_task": {"objective": "security_review", "sensitivity_level": "sensitive", "time_budget_seconds": 1800},
            "mandatory_obligations": ["重大安全风险不得遗漏", "必须提供技术细节"],
        })

        # Same audience activates strictly different observations per task
        self.assertEqual(len(routine["active_observations"]), 1)
        self.assertEqual(routine["inactive_observations_count"], 2)
        self.assertIn("routine_sync", routine["active_observations"][0]["applicable_context"])

        self.assertEqual(len(budget["active_observations"]), 1)
        self.assertTrue(budget["formalized_constraints"].get("evidence_precision_required"))
        self.assertFalse(budget["formalized_constraints"].get("risk_disclosure_required", False))

        self.assertEqual(len(security["active_observations"]), 1)
        self.assertTrue(security["formalized_constraints"].get("risk_disclosure_required"))
        self.assertTrue(security["formalized_constraints"].get("technical_detail_required"))
        # Different formalized task vectors without any personality_score
        self.assertNotEqual(routine["task_context_vector"], security["task_context_vector"])
        self.assertGreater(routine["task_context_vector"][0], security["task_context_vector"][0])
        self.assertGreater(security["task_context_vector"][2], routine["task_context_vector"][2])

    def test_route_visual_accepts_audience_context_and_preserves_legacy_profile(self):
        ctx = {
            "raw_description": "安全与合规评审官",
            "observations": [
                {"behavior": "涉密架构要求展示安全边界与技术细节", "source_ref": "o-sec", "epistemic_status": "observed", "applicable_context": "security_review"},
            ],
            "current_task": {"objective": "security_review", "sensitivity_level": "sensitive", "time_budget_seconds": 600},
            "mandatory_obligations": ["重大安全风险不得遗漏"],
            "unknowns": ["第三方网关是否过测评"],
        }
        res = router.route_visual(
            "跨部门系统接口调用与安全校验时序",
            features={"role_count": 4, "stage_count": 6},
            audience_context=ctx,
            audience_profile="it_finance_reviewer",
        )
        sc = res["semantic_compiler"]
        self.assertEqual(sc["audience_profile"]["preset"], "it_finance_reviewer")
        self.assertTrue(sc["audience_context"]["active"])
        self.assertEqual(sc["audience_context"]["mandatory_obligations"], ["重大安全风险不得遗漏"])
        self.assertTrue(sc["audience_context"]["formalized_constraints"]["risk_disclosure_required"])

        # CLI smoke test for --audience-context-json
        proc = subprocess.run(
            [
                sys.executable, "-I", str(HTR_SCRIPTS / "report_engine.py"),
                "route", "--intent", "跨部门接口调用时序",
                "--audience-context-json", json.dumps(ctx, ensure_ascii=False),
            ],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cli_out = json.loads(proc.stdout)
        self.assertTrue(cli_out["semantic_compiler"]["audience_context"]["active"])

    def test_bd_htr_handoff_prevents_blind_questioning_and_detects_staleness(self):
        route_res = router.route_visual(
            "跨部门6阶段审批泳道",
            features={"role_count": 4, "stage_count": 6},
        )
        signals = bd_htr_handoff.build_htr_signal_packet(route_res)
        self.assertGreater(len(signals["missing_evidence_fields"]), 0)

        bd_summary_v1 = {
            "run_id": "run-20261209-demo",
            "work_status": "active",
            "run_record_sha256": "a" * 64,
            "inputs_sha256": "b" * 64,
        }

        # Negative test: turning missing field into user ask WITHOUT decision_flip MUST fail
        bad_triage = [
            {
                "field": f,
                "disposition": "decision_flipping_ask",
                "question": f"请补充 {f}？",
            }
            for f in signals["missing_evidence_fields"]
        ]
        with self.assertRaises(ValueError):
            bd_htr_handoff.create_handoff(bd_summary_v1, signals, bad_triage)

        # Positive test: BD triages missing fields across dispositions cleanly
        good_triage = []
        for idx, f in enumerate(signals["missing_evidence_fields"]):
            if idx == 0:
                good_triage.append({
                    "field": f,
                    "disposition": "decision_flipping_ask",
                    "question": "听众是否需要按部门×阶段二维反查移交责任？",
                    "decision_flip": {
                        "if_A_then": "保留二维泳道图（豁免稀疏警告）",
                        "if_B_then": "改用步序图+底部责任条以降低认知负荷",
                    },
                })
            elif idx == 1:
                good_triage.append({
                    "field": f,
                    "disposition": "open_fork_conditional",
                    "conditional_branches": ["若存在退回闭环则用流程图", "若严格单链则用步序图"],
                    "minimal_evidence_checklist": ["向流程负责人确认是否存在驳回返工路径"],
                })
            else:
                good_triage.append({
                    "field": f,
                    "disposition": "irrelevant_to_decision",
                    "rationale": "不影响当前审批决策核心矛盾",
                })

        handoff = bd_htr_handoff.create_handoff(
            bd_summary_v1,
            signals,
            good_triage,
            contradiction_frame_ref="cf-rev-1",
            proof_obligations=[{"id": "ob-risk", "evidence_refs": ["ev-1"]}],
        )
        self.assertEqual(len(handoff["handoff_sha256"]), 64)

        # Freshness check passes on identical BD snapshot
        fresh = bd_htr_handoff.check_handoff_freshness(handoff, bd_summary_v1)
        self.assertTrue(fresh["valid"])
        self.assertEqual(fresh["freshness_status"], "FRESH")

        # Mutating BD inputs_sha256 or retracting referenced evidence triggers STALE_REQUIRES_RECOMPILE
        bd_summary_v2 = dict(bd_summary_v1, inputs_sha256="c" * 64)
        stale_hash = bd_htr_handoff.check_handoff_freshness(handoff, bd_summary_v2)
        self.assertFalse(stale_hash["valid"])
        self.assertEqual(stale_hash["freshness_status"], "STALE_REQUIRES_RECOMPILE")
        self.assertIn("bd_inputs_sha256_changed", stale_hash["stale_reasons"])

        stale_retract = bd_htr_handoff.check_handoff_freshness(
            handoff, bd_summary_v1, retracted_evidence_ids=["ev-1"]
        )
        self.assertFalse(stale_retract["valid"])
        self.assertTrue(any("evidence_retracted:ev-1" in r for r in stale_retract["stale_reasons"]))

    def test_12_case_audience_bd_pilot_pack_valid(self):
        pilot_path = PROJECT_ROOT / "evaluation" / "pilots" / "audience-bd-handoff-pilot-12.jsonl"
        rep = eval_infra.validate_benchmark_dataset([pilot_path])
        self.assertTrue(rep["valid"], rep["errors"])
        self.assertEqual(rep["total_cases"], 12)
        self.assertEqual(rep["source_group_counts_by_provenance"]["synthetic_control"], 4)
        # Ensure every pilot audience_context normalizes cleanly without personality_score
        for row in eval_infra.load_jsonl(pilot_path):
            ac = vsc.normalize_audience_context(row["scenario"]["audience_context"])
            self.assertTrue(ac["active"])
            self.assertEqual(len(ac["active_observations"]), 1)
            self.assertEqual(ac["inactive_observations_count"], 2)


if __name__ == "__main__":
    unittest.main()
