"""Unit & Contract Tests for Option A Audit & Cross-Modal Evaluation Pack (v0.38.0).

Verifies:
1. Signed `audit_crossmodal_eval_priors.v1.json` loads and passes SHA-256 verification across
   `skill-src/shared` and packaged `skills/how-to-report` & `skills/report-audit`, and falls back
   gracefully on missing or tampered signature.
2. Strict zero-overlap invariants (ChartCheck t2=0, RAGTruth=0, CFQA clean=0) and strict provenance
   separation (`derived_controlled_regression` separate from public counts; enterprise human gold 0/300).
3. RAGTruth-calibrated `audit_response_against_source()` and `locate_ungrounded_sentences()` cleanly
   separate faithful vs hallucinated drafts and pinpoint ungrounded spans.
4. Chinese financial / annual-report `audit_chinese_financial_evidence()` passes 5/5 faithful summaries,
   catches 15/15 controlled mutations (`wrong_year`, `segment_as_group`, `undisclosed_as_zero`), and
   enforces physical page citation integrity.
5. `get_calvi_misleader_risk_prior()` & `get_balance_annotation_guidance()` expose honest empirical
   rankings and explicit single-line-chart scope caveat.
6. `audit_checklist.build_audit_checklist()` wires `evidence_fidelity_eval_priors` cleanly with zero
   forbidden verdict keys.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (str(SHARED_SCRIPTS), str(EVAL_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_checklist as ac  # noqa: E402
import evidence_fidelity as ef  # noqa: E402
import eval_audit_crossmodal_pack as pack_mod  # noqa: E402


ARCHIVE_PRIORS = PROJECT_ROOT / "archive" / "ml-experiments" / "priors"


class OptionAAuditCrossModalEvalPackTests(unittest.TestCase):
    def test_01_signed_priors_load_and_tamper_fallback(self) -> None:
        src_prior = ARCHIVE_PRIORS / ef.PRIOR_FILENAME
        self.assertTrue(src_prior.is_file(), f"Missing archived signed prior: {src_prior}")
        payload, meta = ef.load_verified_eval_priors(src_prior)
        self.assertIsNotNone(payload)
        self.assertTrue(meta["verified"])
        self.assertEqual(meta["mode"], "verified_signed_priors")
        self.assertEqual(len(meta["payload_sha256"]), 64)

        # Offline RAGTruth ML prior file must NOT be shipped inside skill-src/ or skills/ anymore
        for skill in ("how-to-report", "report-audit"):
            pkg_prior = PROJECT_ROOT / "skills" / skill / "references" / "priors" / ef.PRIOR_FILENAME
            self.assertFalse(pkg_prior.exists(), f"Archived ML prior should not ship in {skill}: {pkg_prior}")

        # Tampered payload must gracefully fail closed to fallback_signature_mismatch
        with tempfile.TemporaryDirectory(prefix="htr-tamper-") as tmp:
            tampered = Path(tmp) / ef.PRIOR_FILENAME
            doc = json.loads(src_prior.read_text(encoding="utf-8"))
            doc["payload"]["pack_id"] = "tampered_pack"
            tampered.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            p_bad, m_bad = ef.load_verified_eval_priors(tampered)
            self.assertIsNone(p_bad)
            self.assertFalse(m_bad["verified"])
            self.assertEqual(m_bad["mode"], "fallback_signature_mismatch")

            missing = Path(tmp) / "nonexistent_prior.json"
            p_miss, m_miss = ef.load_verified_eval_priors(missing)
            self.assertIsNone(p_miss)
            self.assertFalse(m_miss["verified"])
            self.assertEqual(m_miss["mode"], "fallback_missing")

    def test_02_zero_overlap_and_provenance_separation_invariants(self) -> None:
        payload, meta = ef.load_verified_eval_priors(ARCHIVE_PRIORS / ef.PRIOR_FILENAME)
        self.assertTrue(meta["verified"])
        assert payload is not None

        # Strict honesty & 0/300 enterprise preference boundary
        policy = payload["strict_provenance_policy"]
        self.assertIn("0/300", policy)
        self.assertIn("ZERO corporate data", policy)

        # 1. ChartCheck unseen t2: zero overlap with train/val/test1, honest low text-only AUC
        cc = payload["chartcheck_unseen_t2_calibration"]
        self.assertEqual(cc["chart_overlap_train_val_test1_vs_t2"], 0)
        self.assertEqual(cc["unseen_t2_charts"], 151)
        self.assertEqual(cc["unseen_t2_claims"], 981)
        self.assertLess(cc["text_only_caption_baseline_on_t2"]["roc_auc"], 0.70)

        # 2. RAGTruth official source_id-disjoint test split: zero overlap, meaningful AUC
        rt = payload["ragtruth_faithfulness_calibration"]
        self.assertEqual(rt["source_id_overlap_train_test"], 0)
        self.assertEqual(rt["n_test_sources"], 450)
        self.assertGreaterEqual(rt["heldout_test_eval"]["roc_auc"], 0.75)

        # 3. Striking a Balance: preference & readback strictly separated + explicit scope caveat
        sb = payload["striking_balance_comprehension_baseline"]
        self.assertEqual(sb["n_participants"], 302)
        self.assertEqual(sb["n_coded_takeaways"], 747)
        self.assertIn("preference_ranking_separate_from_comprehension", sb)
        self.assertIn("readback_comprehension_separate_from_preference", sb)
        self.assertIn("single-variable line-chart", sb["scope_caveat"])

        # 4. CALVI: 497 participants, 11 misleader codes
        calvi = payload["calvi_deception_baseline"]
        self.assertEqual(calvi["n_participants"], 497)
        self.assertEqual(len(calvi["misleader_ranking"]), 11)
        self.assertGreater(calvi["trick_item_deception_error_rate"], 0.50)

        # 5. CFQA: zero company overlap after deduplication & strict derived regression separation
        cfqa = payload["cfqa_chinese_evidence_and_regression"]
        self.assertEqual(cfqa["public_cfqa_corpus_profile"]["clean_company_overlap_train_test"], 0)
        derived = cfqa["derived_controlled_regression_prototype"]
        self.assertEqual(derived["provenance"], "derived_controlled_regression")
        self.assertTrue(derived["strictly_separated_from_public_counts"])
        self.assertEqual(derived["faithful_pass_count"], 5)
        self.assertEqual(derived["mutation_exact_catch_count"], 15)

    def test_03_ragtruth_calibrated_response_audit_and_span_locator(self) -> None:
        source = (
            "In 2024, Project Aurora achieved 18.5% cost reduction across 4 manufacturing plants, "
            "saving $12.4 million. The steering committee approved Phase 2 for Q3 2025 with a cap of $3.0 million."
        )
        faithful_draft = (
            "Project Aurora delivered an 18.5% cost reduction across 4 plants in 2024, saving $12.4 million. "
            "Phase 2 was approved for Q3 2025 with a $3.0 million cap."
        )
        hallucinated_draft = (
            "Project Aurora delivered an 18.5% cost reduction across 4 plants in 2024. "
            "In 2026, Meridian Robotics expanded the rollout to 19 facilities, generating $84.7 million in bonus revenue."
        )

        res_ok = ef.audit_response_against_source(source, faithful_draft, task_type="Summary", prior_path=ARCHIVE_PRIORS / ef.PRIOR_FILENAME)
        res_bad = ef.audit_response_against_source(source, hallucinated_draft, task_type="Summary", prior_path=ARCHIVE_PRIORS / ef.PRIOR_FILENAME)

        self.assertTrue(res_ok["priors_status"]["verified"])
        self.assertEqual(res_ok["flagged_sentences"], [])
        self.assertGreater(res_bad["hallucination_risk_prob"], res_ok["hallucination_risk_prob"])
        self.assertGreaterEqual(len(res_bad["flagged_sentences"]), 1)
        flagged0 = res_bad["flagged_sentences"][0]
        self.assertIn("2026", flagged0["ungrounded_years"])
        self.assertTrue(any(n in flagged0["ungrounded_numbers"] for n in ("19", "84.7")))

    def test_04_chinese_financial_evidence_controlled_regression_and_citations(self) -> None:
        # Run all 5 base excerpts x 4 variants = 20 cases
        for case in pack_mod.DERIVED_CFQA_CONTROLLED_FIXTURES:
            r_ok = ef.audit_chinese_financial_evidence(case["source_pages"], case["faithful"], require_page_citations=True)
            self.assertTrue(r_ok["passed"], f"Faithful case {case['fixture_id']} unexpectedly failed: {r_ok}")

            for vname, mut_type in (
                ("mut_wrong_year", "wrong_year"),
                ("mut_segment_as_group", "segment_as_group"),
                ("mut_undisclosed_as_zero", "undisclosed_as_zero"),
            ):
                r_mut = ef.audit_chinese_financial_evidence(case["source_pages"], case[vname], require_page_citations=True)
                self.assertFalse(r_mut["passed"], f"Mutation {case['fixture_id']}:{mut_type} was missed!")
                self.assertIn(mut_type, r_mut["error_types"], f"Expected {mut_type}, got {r_mut['error_types']}")

        # Verify invalid & missing page citation checks
        pages = {12: "2024年公司合并口径研发投入12.5亿元。"}
        r_bad_pg = ef.audit_chinese_financial_evidence(pages, "2024年合并口径研发投入12.5亿元 [p.99]。", require_page_citations=True)
        self.assertFalse(r_bad_pg["passed"])
        self.assertIn("invalid_page_citation", r_bad_pg["error_types"])

        r_miss_pg = ef.audit_chinese_financial_evidence(pages, "2024年合并口径研发投入12.5亿元。", require_page_citations=True)
        self.assertFalse(r_miss_pg["passed"])
        self.assertIn("missing_page_citation", r_miss_pg["error_types"])

    def test_05_calvi_and_balance_prior_helpers(self) -> None:
        calvi = ef.get_calvi_misleader_risk_prior()
        self.assertTrue(calvi["priors_status"]["verified"])
        top_codes = [r["code"] for r in calvi["misleader_ranking"][:4]]
        self.assertEqual(top_codes, ["MD", "OP", "MN", "MS-ISR"])

        bal = ef.get_balance_annotation_guidance(prior_path=ARCHIVE_PRIORS / ef.PRIOR_FILENAME)
        self.assertTrue(bal["priors_status"]["verified"])
        set_a = bal["preference_ranking_separate_from_comprehension"]["set_a_chart_vs_text_mix"]
        self.assertLess(
            set_a["chart_with_equal_text"]["mean_rank_lower_is_better"],
            set_a["text_only_no_chart"]["mean_rank_lower_is_better"],
        )
        self.assertIn("MUST NOT", bal["scope_caveat"])

    def test_06_audit_checklist_wires_eval_priors_with_zero_forbidden_keys(self) -> None:
        with tempfile.TemporaryDirectory(prefix="htr-cl-eval-") as tmp:
            root = Path(tmp)
            (root / "inputs").mkdir(parents=True)
            (root / "inputs" / "presentation.project.json").write_text(
                json.dumps({
                    "project_id": "eval-pack-smoke",
                    "revision": 1,
                    "pages": [{"id": "p1", "intent": "decision", "title": "预算结论", "job": "确认预算"}],
                }, ensure_ascii=False),
                encoding="utf-8",
            )
            (root / "engine-receipt.json").write_text(
                json.dumps({
                    "project_id": "eval-pack-smoke",
                    "revision": 1,
                    "input_sha256": "a" * 64,
                    "pages": [{"id": "p1", "svg": "01_p1.svg", "ui_blocks": {"ui.decision_ask": 1}, "chart_assets": {}}],
                }),
                encoding="utf-8",
            )
            (root / "content-diagnostics.json").write_text(json.dumps({"pages": []}), encoding="utf-8")

            cl = ac.build_audit_checklist(root, copy_review={})
            ac.validate_audit_checklist(cl)
            ep = cl.get("evidence_fidelity_eval_priors")
            self.assertIsInstance(ep, dict)
            self.assertTrue(ep["advisory_only"])
            self.assertFalse(ep["hard_gate"])
            self.assertTrue(ep["priors_meta"]["verified"])
            self.assertEqual(len(ep["calvi_top_deception_risks"]), 5)
            self.assertEqual(ep["calvi_top_deception_risks"][0]["code"], "MD")


if __name__ == "__main__":
    unittest.main()
