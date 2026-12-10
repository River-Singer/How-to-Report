"""Offline unit tests for Stage 1 public dataset ETL & exploratory EDA (`stage1_dataset_etl.py`)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
EVAL_TOOLS = PROJECT / "evaluation" / "tools"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import stage1_dataset_etl as etl  # noqa: E402


class Stage1DatasetETLTests(unittest.TestCase):
    def test_process_all_three_schemas_offline(self):
        with tempfile.TemporaryDirectory(prefix="stage1-etl-") as tmp:
            root = Path(tmp)
            vc_dir = root / "vcsum"
            qm_dir = root / "qmsum"
            gov_dir = root / "gov"
            for d in (vc_dir, qm_dir, gov_dir):
                d.mkdir(parents=True)

            # Synthetic VCSum fixture
            for sp in ("train", "dev", "test"):
                (vc_dir / f"long_{sp}.txt").write_text(
                    json.dumps({"id": f"1_{sp}", "av_num": 100, "eos_index": [2, 4], "summary": "此次会议探讨核心挑战，因为预算受限导致延期，建议下周确认。"}, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                (vc_dir / f"short_{sp}.txt").write_text(
                    json.dumps({"id": f"1_{sp}_0", "av_num": 100, "context": [["大家好", "我们看下进度"]], "speaker": [1, 2], "discussion": "确认了首期排期与阻塞项", "agenda": "排期对齐", "highlights": [[0, 1]]}, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            (vc_dir / "overall_context.txt").write_text(
                "\n".join(json.dumps({"id": f"1_{sp}", "av_num": 100, "eos_index": [2, 4], "context": [["开场 okok"], ["预算有困难"]]}, ensure_ascii=False) for sp in ("train", "dev", "test")) + "\n",
                encoding="utf-8",
            )
            (vc_dir / "overall_highlights.txt").write_text(
                "\n".join(json.dumps({"id": f"1_{sp}", "av_num": 100, "eos_index": [2, 4], "highlights": [[[0], [1]]]}) for sp in ("train", "dev", "test")) + "\n",
                encoding="utf-8",
            )

            vc_eda = etl.process_vcsum(vc_dir, root / "out_vcsum.jsonl")
            self.assertEqual(vc_eda["long_meeting_cases"], 3)
            self.assertEqual(vc_eda["short_agenda_cases"], 3)
            self.assertGreater(vc_eda["zh_summary_move_rates"]["causality_mechanism"], 0.9)
            self.assertGreater(vc_eda["asr_oral_noise_rate_long"], 0.9)

            # Synthetic QMSum fixture (discontinuous multi-span specific query)
            qm_row = {
                "topic_list": [{"topic": "Budget", "relevant_text_span": [["0", "2"]]}],
                "general_query_list": [{"query": "Summarize the meeting.", "answer": "The team aligned on budget cuts."}],
                "specific_query_list": [{
                    "query": "Why did the Project Manager disagree with the cost plan?",
                    "answer": "Because unit cost exceeded the cap.",
                    "relevant_text_span": [["0", "1"], ["3", "4"]],
                }],
                "meeting_transcripts": [
                    {"speaker": "Project Manager", "content": "We must stay under budget."},
                    {"speaker": "Marketing", "content": "Cost looks high."},
                    {"speaker": "Industrial Designer", "content": "Material swap helps."},
                    {"speaker": "Project Manager", "content": "I still disagree on vendor A."},
                    {"speaker": "Marketing", "content": "Let us compare vendor B."},
                ],
            }
            for sp in ("train", "val", "test"):
                (qm_dir / f"{sp}.jsonl").write_text(json.dumps(qm_row) + "\n", encoding="utf-8")

            qm_eda = etl.process_qmsum(qm_dir, root / "out_qmsum.jsonl")
            self.assertEqual(qm_eda["total_meetings"], 3)
            self.assertEqual(qm_eda["discontinuous_multi_span_rate_specific"], 1.0)
            self.assertEqual(qm_eda["domain_distribution"]["product_ami"], 3)
            self.assertGreater(qm_eda["query_category_rates"]["disagreement_conflict"], 0.4)

            # Synthetic GovReport-QS fixture (GAO highlight/report/child_questions schema)
            gov_row = {
                "id": "GAO-24-100001",
                "title": "Federal Cloud Migration Oversight",
                "released_date": "2024-03-01T00:00:00",
                "highlight": [
                    {"section_title": "Why GAO Did This Study", "paragraphs": ["Under the statutory mandate, GAO reviewed cloud spending."]},
                    {"section_title": "What GAO Found", "paragraphs": ["GAO found that agencies lacked reliable cost baselines because legacy tracking was incomplete."]},
                    {"section_title": "What GAO Recommends", "paragraphs": ["GAO recommends establishing standardized tracking; the agency partially concurred with this recommendation."]},
                ],
                "report": [
                    {"section_title": "Letter", "paragraphs": ["Intro paragraph here."], "subsections": [{"section_title": "Findings", "paragraphs": ["Detailed finding text."], "subsections": []}]},
                ],
                "annotated_hierarchies": [{
                    "paragraph_index": 0,
                    "questions": [{
                        "question": "Why did agencies lack reliable cost baselines?",
                        "answer": "Legacy tracking was incomplete.",
                        "child_questions": [{"question": "What data limitations existed?", "answer": "Missing cost tags.", "child_questions": []}],
                    }],
                    "aligned_sections": ["Findings"],
                }],
            }
            for sp in ("train", "valid", "test"):
                (gov_dir / f"{sp}.jsonl").write_text(json.dumps(gov_row) + "\n", encoding="utf-8")

            gov_eda = etl.process_gov_report_qs(gov_dir, root / "out_gov.jsonl")
            self.assertEqual(gov_eda["total_cases"], 3)
            self.assertEqual(gov_eda["total_hierarchical_questions"], 6)
            self.assertEqual(gov_eda["max_question_depth_stats"]["max"], 2.0)
            self.assertEqual(gov_eda["question_depth_distribution"], {"1": 3, "2": 3})
            self.assertEqual(gov_eda["gao_top_highlight_sections"]["What GAO Found"], 3)
            self.assertEqual(gov_eda["gao_audit_element_rates"]["agency_response_dissent"], 1.0)
            self.assertEqual(gov_eda["gao_audit_element_rates"]["data_or_scope_limitation"], 1.0)


if __name__ == "__main__":
    unittest.main()
