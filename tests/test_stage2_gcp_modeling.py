#!/usr/bin/env python3
"""Offline unit tests for Stage 2 GCP empirical modeling helpers (`stage2_gcp_modeling.py`).

Uses synthetic JSONL fixtures — zero network / zero GCP calls required.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import stage2_gcp_modeling as s2  # noqa: E402


class TestStage2GcpModelingOffline(unittest.TestCase):
    def test_cosine_to_prob_matrix_is_bounded_and_monotone(self) -> None:
        sim = np.array([[0.10, 0.40], [0.50, 0.45], [0.80, 0.90]], dtype=np.float32)
        probs = s2._cosine_to_prob_matrix(sim, temperature=0.08, center_quantile=0.50)
        self.assertEqual(probs.shape, sim.shape)
        self.assertTrue(np.all(probs >= 0.0))
        self.assertTrue(np.all(probs <= 0.95))
        self.assertLess(probs[0, 0], probs[2, 0])
        self.assertLess(probs[0, 1], probs[2, 1])

    def test_extract_full_corpus_priors_on_synthetic_stage1_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "vcsum_stage1.jsonl").write_text(
                "\n".join([
                    json.dumps({
                        "case_id": "vc-1",
                        "language": "zh",
                        "source_text": "讨论文本" * 100,
                        "reference_output": "建议推进优化方案并加强落实。",
                    }, ensure_ascii=False),
                    json.dumps({
                        "case_id": "vc-2",
                        "language": "zh",
                        "source_text": "讨论文本" * 100,
                        "reference_output": "预算超支 15%，研发与财务存在分歧和担忧，建议压缩成本。",
                    }, ensure_ascii=False),
                ]) + "\n",
                encoding="utf-8",
            )
            (d / "qmsum_stage1.jsonl").write_text(
                json.dumps({
                    "case_id": "qm-1",
                    "language": "en",
                    "query_or_goal": "What did the project manager say about budget constraints?",
                    "reference_output": "The project manager highlighted capex caps.",
                    "metadata": {
                        "query_type": "specific",
                        "transcript_turns": 100,
                        "relevant_text_spans": [[10, 14], [55, 59]],
                    },
                }) + "\n",
                encoding="utf-8",
            )
            (d / "govreport_qs_stage1.jsonl").write_text(
                json.dumps({
                    "case_id": "gao-1",
                    "language": "en",
                    "source_text": "Background\nContext\nWhat GAO Found\nIssues\nWhat GAO Recommends\nActions\nAgency Comments\nAgency disagreed with recommendation 2 due to data limitation.",
                    "reference_output": "Background\nSummary\nWhat GAO Found\nKey gaps\nWhat GAO Recommends\nFix controls\nAgency Comments\nAgency disagreed.",
                    "metadata": {
                        "source_org": "GAO",
                        "question_tree": [
                            {
                                "question": "How is the program governed?",
                                "child_questions": [
                                    {"question": "What progress did the program achieve?"},
                                    {"question": "What key risks and barriers remain?"},
                                ],
                            }
                        ],
                    },
                }) + "\n",
                encoding="utf-8",
            )

            priors = s2.extract_full_corpus_priors(d)
            self.assertEqual(priors["corpus_totals"]["total_cases"], 4)
            self.assertEqual(priors["akr02_audience_and_span_priors"]["qmsum_role_perspective_query_rate"], 1.0)
            self.assertEqual(priors["akr02_audience_and_span_priors"]["qmsum_mean_relevant_spans"], 2.0)

            d_priors = priors["akr03_discourse_and_move_priors"]
            self.assertEqual(d_priors["vcsum_zh_advice_presence_rate"], 1.0)
            self.assertEqual(d_priors["vcsum_zh_numeric_anchor_rate"], 0.5)
            self.assertEqual(d_priors["vcsum_zh_dissent_retention_rate"], 0.5)
            self.assertEqual(d_priors["gao_agency_dissent_disclosure_rate"], 1.0)
            self.assertEqual(d_priors["gao_data_limitation_disclosure_rate"], 1.0)
            self.assertLess(
                d_priors["gao_move_normalized_positions"]["M_BACKGROUND"]["mean_position"],
                d_priors["gao_move_normalized_positions"]["M_AGENCY_COMMENTS"]["mean_position"],
            )

            q_priors = priors["bd_inquiry_tree_priors"]
            self.assertEqual(q_priors["govreport_total_questions_parsed"], 3)
            self.assertEqual(q_priors["govreport_max_question_depth"], 2)
            self.assertEqual(q_priors["govreport_dual_polarity_parent_rate"], 1.0)

    def test_extract_full_corpus_priors_on_flat_preorder_stage1_v1_schema(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "vcsum_stage1.jsonl").write_text(
                json.dumps({
                    "case_id": "vcsum-1",
                    "language": "zh",
                    "query": "总结整场中文会议",
                    "reference_answer": "建议推进降本方案，目前存在20%偏差与部门分歧。",
                    "metrics": {"source_chars": 5000, "summary_chars": 100},
                }, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            (d / "qmsum_stage1.jsonl").write_text(
                json.dumps({
                    "case_id": "qmsum-1",
                    "language": "en",
                    "query": "What did marketing think about the pricing?",
                    "reference_answer": "Marketing pushed for lower price.",
                    "relevant_text_span": [[2, 5], [20, 24], [50, 52]],
                    "metrics": {"meeting_turns": 200, "span_count": 3, "span_turn_ratio": 0.06},
                }) + "\n",
                encoding="utf-8",
            )
            (d / "govreport_qs_stage1.jsonl").write_text(
                json.dumps({
                    "case_id": "govreportqs-GAO-1",
                    "language": "en",
                    "agency": "GAO",
                    "title": "IT Acquisition Oversight",
                    "highlight_sections": ["Why GAO Did This Study", "What GAO Found", "What GAO Recommends", "Agency Comments"],
                    "reference_answer": "Agency partially agreed and noted data limitations.",
                    "hierarchical_questions": [
                        {"depth": 1, "question": "How did IT projects perform?", "child_count": 2},
                        {"depth": 2, "question": "What progress did agencies achieve?", "child_count": 0},
                        {"depth": 2, "question": "What cost overruns and delays occurred?", "child_count": 0},
                    ],
                }) + "\n",
                encoding="utf-8",
            )
            priors = s2.extract_full_corpus_priors(d)
            self.assertEqual(priors["akr02_audience_and_span_priors"]["qmsum_mean_relevant_spans"], 3.0)
            self.assertAlmostEqual(priors["akr02_audience_and_span_priors"]["qmsum_median_span_coverage_ratio"], 0.06, places=3)
            self.assertEqual(priors["bd_inquiry_tree_priors"]["govreport_total_questions_parsed"], 3)
            self.assertEqual(priors["bd_inquiry_tree_priors"]["govreport_dual_polarity_parent_rate"], 1.0)
            self.assertEqual(priors["akr03_discourse_and_move_priors"]["gao_agency_dissent_disclosure_rate"], 1.0)
            self.assertEqual(priors["akr03_discourse_and_move_priors"]["gao_data_limitation_disclosure_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
