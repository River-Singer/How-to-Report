#!/usr/bin/env python3
"""Unit & integration tests for Stage 3:
- AKR-02 ADUM v2: 5-state provenance, Reader vs Session split, topic-scoped knowledge gaps G_j,
  multi-stakeholder non-averaged Pareto mandatory union, personality_score hard prohibition
- AKR-06 quality_calibration.py: 7D non-compensatory hard gates + Pareto frontier, Bradley-Terry,
  Davidson Tie Model, Plackett-Luce, Brier/LogLoss/ECE, split-language calibration & Level-1 fallback
- Offline verification of Stage 3 RST XML parsing & Davidson/BT solvers (`stage3_gcp_rst_and_calibration.py`)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
STAGE3_PRIORS = PROJECT_ROOT / "archive" / "ml-experiments" / "priors" / "stage3_rst_and_calibration_priors.v1.json"

for p in (ARCHIVE_SCRIPTS, SHARED_SCRIPTS, HTR_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import bd_htr_handoff  # noqa: E402
import presentation_semantic_compiler as vsc  # noqa: E402
import quality_calibration as qc  # noqa: E402
import stage3_gcp_rst_and_calibration as s3  # noqa: E402


class TestADUMv2(unittest.TestCase):
    def test_five_state_provenance_topic_gaps_and_multistakeholder_pareto_union(self) -> None:
        ctx = {
            "raw_description": "季度IT算力扩容与预算追加评审，CFO与制造副总裁联合参会",
            "reader_profile": {
                "role": "Manufacturing VP",
                "authority": "approver",
                "domain_knowledge": {"manufacturing": 0.92, "cloud_kubernetes": 0.25},
            },
            "current_task": {
                "objective": "budget_approval",
                "domain": "finance",
                "time_budget_seconds": 600,
            },
            "observations": [
                {
                    "behavior": "审批会必核投资回报ROI与现金流口径",
                    "provenance": "confirmed",
                    "source_ref": "Q2_review_minutes",
                    "applicable_context": ["budget_approval"],
                },
                {
                    "behavior": "疑似偏好极简技术架构图",
                    "provenance": "inferred",
                    "applicable_context": ["budget_approval"],
                },
                {
                    "behavior": "旧年度只关注研发风险",
                    "provenance": "stale",
                    "applicable_context": ["budget_approval"],
                },
            ],
            "topic_knowledge_requirements": [
                {"topic": "产线良率归因", "domain": "manufacturing", "required_level": 0.80},
                {"topic": "K8s GPU 算力调度池化", "domain": "cloud_kubernetes", "required_level": 0.85},
            ],
            "mandatory_obligations": ["披露总预算上限"],
            "stakeholders": [
                {
                    "role": "CFO",
                    "authority": "veto",
                    "mandatory_obligations": ["披露现金流风险与回收期"],
                    "unknowns": ["Q4 集团资本开支红线"],
                },
                {
                    "role": "CISO",
                    "authority": "approver",
                    "mandatory_obligations": ["披露数据跨境与合规边界"],
                },
            ],
        }
        norm = vsc.normalize_audience_context(ctx)
        # 1. Stale observation filtered out; inferred kept as untrusted for hard constraints
        self.assertEqual(norm["inactive_observations_count"], 1)
        self.assertEqual(norm["unverified_or_stale_observations_count"], 2)
        inferred_entries = [o for o in norm["active_observations"] if o["provenance"] == "inferred"]
        self.assertEqual(len(inferred_entries), 1)
        self.assertFalse(inferred_entries[0]["trusted_for_hard_constraints"])

        # 2. Topic-scoped knowledge gap G_j = max(0, E_j - K_{r,d})
        gaps = {g["topic"]: g for g in norm["topic_knowledge_gaps"]}
        self.assertEqual(gaps["产线良率归因"]["gap"], 0.0)
        self.assertFalse(gaps["产线良率归因"]["needs_background_context"])
        self.assertAlmostEqual(gaps["K8s GPU 算力调度池化"]["gap"], 0.60, places=3)
        self.assertTrue(gaps["K8s GPU 算力调度池化"]["needs_background_context"])

        # 3. Non-averaged multi-stakeholder Pareto mandatory union
        self.assertEqual(norm["stakeholders_summary"]["policy"], "pareto_non_averaged_mandatory_union")
        self.assertEqual(norm["stakeholders_summary"]["count"], 2)
        self.assertIn("CFO", norm["stakeholders_summary"]["veto_roles"])
        for ob in ("披露总预算上限", "披露现金流风险与回收期", "披露数据跨境与合规边界"):
            self.assertIn(ob, norm["mandatory_obligations"])
        self.assertIn("Q4 集团资本开支红线", norm["unknowns"])

        # 4. Handoff signal packet preserves topic knowledge gaps & mandatory union
        sig = bd_htr_handoff.build_htr_signal_packet({"intent": "budget_approval"}, audience_context=norm)
        self.assertEqual(len(sig["audience_topic_knowledge_gaps"]), 1)
        self.assertEqual(sig["audience_topic_knowledge_gaps"][0]["topic"], "K8s GPU 算力调度池化")
        self.assertIn("披露现金流风险与回收期", sig["audience_mandatory_obligations"])

    def test_reader_profile_and_stakeholders_forbid_personality_score(self) -> None:
        with self.assertRaises(ValueError):
            vsc.normalize_audience_context({"reader_profile": {"personality_score": 0.8}})
        with self.assertRaises(ValueError):
            vsc.normalize_audience_context({"stakeholders": [{"role": "CFO", "personality_scores": [1, 2]}]})


class TestQualityCalibrationAKR06(unittest.TestCase):
    def test_7d_non_compensatory_hard_gates_before_pareto(self) -> None:
        candidates = [
            # High style/concise/visual, but FAILS factual integrity Q_f < 0.90 -> MUST be rejected!
            {
                "id": "slick_hallucinator",
                "scores": {"Q_f": 0.72, "Q_coverage": 0.95, "Q_logic": 0.95, "Q_audience": 0.95, "Q_style": 0.99, "Q_concise": 0.99, "Q_visual": 0.99},
            },
            # Feasible and concise-dominant
            {
                "id": "concise_exec",
                "scores": {"Q_f": 0.96, "Q_coverage": 0.82, "Q_logic": 0.90, "Q_audience": 0.92, "Q_style": 0.88, "Q_concise": 0.94, "Q_visual": 0.88},
            },
            # Feasible and coverage-dominant (Pareto non-dominated vs concise_exec)
            {
                "id": "thorough_audit",
                "scores": {"Q_f": 0.98, "Q_coverage": 0.96, "Q_logic": 0.92, "Q_audience": 0.90, "Q_style": 0.86, "Q_concise": 0.76, "Q_visual": 0.85},
            },
            # Strictly dominated by concise_exec across all 7 dims
            {
                "id": "strictly_inferior",
                "scores": {"Q_f": 0.92, "Q_coverage": 0.80, "Q_logic": 0.85, "Q_audience": 0.85, "Q_style": 0.80, "Q_concise": 0.80, "Q_visual": 0.80},
            },
        ]
        res = qc.evaluate_pareto_quality(candidates)
        self.assertEqual([r["id"] for r in res["hard_gate_rejected"]], ["slick_hallucinator"])
        self.assertEqual(res["pareto_frontier_ids"], ["concise_exec", "thorough_audit"])
        self.assertEqual(res["dominated_feasible"], {"strictly_inferior": ["concise_exec"]})

    def test_davidson_plackett_luce_and_calibration_metrics(self) -> None:
        # Equal scores with nu=1.0 -> P(A)=P(tie)=P(B)=1/3
        d = qc.davidson_preference(1.0, 1.0, nu=1.0)
        self.assertAlmostEqual(d["p_a_wins"], 1.0 / 3.0, places=4)
        self.assertAlmostEqual(d["p_tie"], 1.0 / 3.0, places=4)
        self.assertAlmostEqual(d["p_a_wins"] + d["p_tie"] + d["p_b_wins"], 1.0, places=4)

        # Plackett-Luce higher probability for correctly ordered descending scores than reversed
        p_good = qc.plackett_luce_ranking_prob([3.0, 1.5, 0.0])
        p_bad = qc.plackett_luce_ranking_prob([0.0, 1.5, 3.0])
        self.assertGreater(p_good, p_bad)

        # Calibration metrics sanity
        cal = qc.evaluate_calibration([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0])
        self.assertLess(cal["brier_score"], 0.05)
        self.assertLess(cal["ece"], 0.20)

    def test_tampered_stage3_priors_fallback_to_identity_T1(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "tampered_s3.json"
            bad.write_text(json.dumps({
                "schema_version": qc.STAGE3_PRIORS_SCHEMA,
                "payload_sha256": "f" * 64,
                "payload": {"akr06_split_language_calibration": {"recommended_temperatures": {"zh": 9.9}}},
            }), encoding="utf-8")
            payload, st = qc.load_verified_stage3_priors(bad, allow_auto_discover=False)
            self.assertIsNone(payload)
            self.assertFalse(st["priors_loaded"])
            self.assertEqual(st["reason"], "payload_sha256_mismatch_tampered")
            c = qc.calibrate_logit(1.2, language="zh", priors_payload=payload)
            self.assertEqual(c["temperature_T"], 1.0)
            self.assertEqual(c["temperature_source"], "fallback_identity")

    def test_live_verified_stage3_priors_split_language_calibration(self) -> None:
        if not STAGE3_PRIORS.is_file():
            self.skipTest("Stage 3 GCP priors JSON not generated yet")
        payload, st = qc.load_verified_stage3_priors(STAGE3_PRIORS, allow_auto_discover=False)
        self.assertTrue(st["priors_loaded"], f"Stage 3 priors failed verification: {st}")
        # Omitting model_id MUST refuse applying registered temperatures (return uncalibrated T=1.0)
        cal_nomodel = qc.calibrate_logit(1.5, language="zh", priors_payload=payload)
        self.assertFalse(cal_nomodel["calibrated"])
        self.assertEqual(cal_nomodel["temperature_T"], 1.0)
        self.assertEqual(cal_nomodel["temperature_source"], "uncalibrated_missing_model_id")
        cal_zh = qc.calibrate_logit(1.5, language="zh", priors_payload=payload, model_id="wpbench_7d_logreg_v1")
        cal_en = qc.calibrate_logit(1.5, language="en", priors_payload=payload, model_id="wpbench_7d_logreg_v1")
        self.assertEqual(cal_zh["temperature_source"], "calibrated_zh")
        self.assertEqual(cal_en["temperature_source"], "calibrated_en")
        self.assertGreater(cal_zh["temperature_T"], 0.1)
        self.assertGreater(cal_en["temperature_T"], 0.1)


class TestStage3GcpModelingOfflineHelpers(unittest.TestCase):
    def test_rst_xml_parser_and_davidson_solver(self) -> None:
        xml_sample = b"""<rst><header><relations>
            <rel name="causal-cause" type="rst"/>
            <rel name="joint-list" type="multinuc"/>
            <rel name="adversative-concession" type="rst"/>
        </relations></header><body>
            <segment id="1" relname="span">A</segment>
            <segment id="2" relname="causal-cause">B</segment>
            <segment id="3" relname="joint-list">C</segment>
            <segment id="4" relname="adversative-concession">D</segment>
        </body></rst>"""
        parsed = s3.parse_rst_xml_bytes(xml_sample, "GUM_news_demo.rs4", "en")
        self.assertEqual(parsed["genre"], "news")
        self.assertEqual(parsed["edu_count"], 4)
        self.assertEqual(parsed["mononuclear_edges"], 2)
        self.assertEqual(parsed["multinuclear_edges"], 1)
        self.assertEqual(parsed["coarse_relation_counts"]["causal"], 1)
        self.assertEqual(parsed["coarse_relation_counts"]["joint"], 1)
        self.assertEqual(parsed["coarse_relation_counts"]["adversative"], 1)

        # Synthetic Davidson recovery test
        rng = np.random.default_rng(7)
        X = rng.normal(size=(240, 2))
        logits = X @ np.array([1.4, -0.8])
        probs = s3.davidson_probs(logits, math.log(0.9))
        y = np.array([rng.choice(3, p=probs[i]) for i in range(len(X))], dtype=np.int64)
        w_hat, nu_hat = s3.fit_davidson_tie_model(X, y, l2=0.5)
        self.assertGreater(w_hat[0], 0.5)
        self.assertLess(w_hat[1], -0.2)
        self.assertGreater(nu_hat, 0.3)


if __name__ == "__main__":
    unittest.main()
