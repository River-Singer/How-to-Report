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
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (ARCHIVE_SCRIPTS, HTR_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS):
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
                "route", "--full", "--intent", "跨部门接口调用时序",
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

    def test_wired_cli_route_emit_signals_bd_handoff_create_and_dmm_affine_threshold(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="wired-cli-") as tmp:
            root = Path(tmp)
            # 1. Initialize a real BD Run via discovery_state.py
            bd_run = root / "bd-run"
            init_proc = subprocess.run(
                [sys.executable, "-I", "-B", str(SHARED_SCRIPTS / "discovery_state.py"),
                 "init", str(bd_run), "--run-id", "wired-demo", "--context", "评估6阶段审批流是否需二维泳道"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)

            # 2. Run report_engine.py route with --emit-gate-signals
            sig_path = root / "signals.json"
            route_proc = subprocess.run(
                [sys.executable, "-I", "-B", str(HTR_SCRIPTS / "report_engine.py"),
                 "route", "--intent", "跨部门6阶段审批泳道",
                 "--features-json", json.dumps({"role_count": 4, "stage_count": 6}),
                 "--emit-gate-signals", str(sig_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(route_proc.returncode, 0, route_proc.stderr)
            route_out = json.loads(route_proc.stdout)
            self.assertEqual(route_out["gate_signals_output"], str(sig_path.resolve()))
            signals = json.loads(sig_path.read_text(encoding="utf-8"))
            self.assertEqual(signals["schema_version"], "htr.gate-signals.v1")
            self.assertGreater(len(signals["missing_evidence_fields"]), 0)

            # 3. Create validated BD-HTR handoff + missing_input_brief via bd_htr_handoff.py create --run
            triage_items = []
            for i, mf in enumerate(signals["missing_evidence_fields"]):
                if i == 0:
                    triage_items.append({
                        "field": mf,
                        "disposition": "decision_flipping_ask",
                        "question": "听众是否需按角色×阶段反查移交责任？",
                        "decision_flip": {"if_A_then": "保留二维泳道", "if_B_then": "改为步序图"},
                    })
                elif i == 1:
                    triage_items.append({
                        "field": mf,
                        "disposition": "self_verifiable_from_sources",
                        "source_locator_plan": "从附件审批SOP第2节核对步骤与角色映射",
                    })
                else:
                    triage_items.append({
                        "field": mf,
                        "disposition": "irrelevant_to_decision",
                        "rationale": "不影响本场审批决策焦点",
                    })
            triage_path = root / "triage.json"
            triage_path.write_text(json.dumps(triage_items, ensure_ascii=False), encoding="utf-8")
            handoff_path = root / "handoff.json"
            cr_proc = subprocess.run(
                [sys.executable, "-I", "-B", str(SHARED_SCRIPTS / "bd_htr_handoff.py"),
                 "create", "--run", str(bd_run), "--signals", str(sig_path),
                 "--triage", str(triage_path), "--output", str(handoff_path)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(cr_proc.returncode, 0, cr_proc.stderr + cr_proc.stdout)
            ho = json.loads(handoff_path.read_text(encoding="utf-8"))
            self.assertEqual(ho["missing_input_brief"]["delivery_mode"], "ask_before_drafting")
            self.assertFalse(ho["missing_input_brief"]["ready_to_draft_without_asking"])
            self.assertEqual(len(ho["missing_input_brief"]["blocking_user_asks"]), 1)

            # 4. Verify check-freshness --run directly against the live BD Run
            fr_proc = subprocess.run(
                [sys.executable, "-I", "-B", str(SHARED_SCRIPTS / "bd_htr_handoff.py"),
                 "check-freshness", "--handoff", str(handoff_path), "--run", str(bd_run)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(fr_proc.returncode, 0, fr_proc.stderr + fr_proc.stdout)
            self.assertEqual(json.loads(fr_proc.stdout)["freshness_status"], "FRESH")

            # 5. Verify dmm_shadow.py affine-threshold CLI computes exact break-even flip
            aff_in = root / "affine.json"
            aff_in.write_text(json.dumps({
                "unknown_name": "monthly_gpu_hours",
                "option_a": {"intercept": 100, "slope": 2},
                "option_b": {"intercept": 40, "slope": 5},
                "interval": [10, 30],
                "sense": "min",
            }), encoding="utf-8")
            aff_proc = subprocess.run(
                [sys.executable, "-I", "-B", str(ARCHIVE_SCRIPTS / "dmm_shadow.py"),
                 "affine-threshold", "--input", str(aff_in)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(aff_proc.returncode, 0, aff_proc.stderr)
            aff_out = json.loads(aff_proc.stdout)
            self.assertEqual(aff_out["break_even_exact"], "20")
            self.assertTrue(aff_out["flips_decision"])
            self.assertEqual(aff_out["decision_relevance"], "DECISION_FLIP_INSIDE_INTERVAL")


if __name__ == "__main__":
    unittest.main()
