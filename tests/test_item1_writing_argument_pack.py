#!/usr/bin/env python3
"""Unit & integration tests for Item 1: Writing, Argumentation & Faithfulness Pack.

Verifies:
  1. Signed `item1_writing_argument_priors.v1.json` SHA-256 verification, 0% source/issue/article
     group overlap across CoEdIT, Webis-ArgQuality-20, FRANK, and Level-1 tamper fallback.
  2. Compact operational reference card `prose-argument-polish.md` links `report-standard.md`
     and is indexed & selectable by packaged `knowledge_pack.py` on plain-text writing queries.
  3. Non-blocking `writing_argument_fact_checks` in `audit_checklist.py` detects long sentences,
     hedge-heavy prose, and claims without evidence/boundary while keeping `hard_gate=False`.
  4. Packaged skills (`skills/how-to-report/`, `skills/report-audit/`) ship both prior & card.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))


class TestItem1WritingArgumentPack(unittest.TestCase):
    def test_01_signed_priors_verified_zero_overlap_and_tamper_fallback(self) -> None:
        import audit_checklist as ac

        prior_path = PROJECT_ROOT / "archive" / "ml-experiments" / "priors" / "item1_writing_argument_priors.v1.json"
        self.assertTrue(prior_path.is_file(), f"Missing {prior_path}")
        payload, status = ac.load_verified_item1_priors(prior_path)
        self.assertTrue(status["priors_loaded"], status)
        self.assertEqual(status["mode"], "verified_signed_priors")
        self.assertTrue(payload["source_provenance"]["public_open_license_only"])
        self.assertFalse(payload["source_provenance"]["corporate_data_included"])

        # Strict zero group overlap across all 3 modeled datasets
        self.assertEqual(payload["coedit_prose_polish_priors"]["source_overlap_train_test"], 0)
        self.assertEqual(payload["webis_argument_quality_priors"]["issue_overlap_train_test"], 0)
        self.assertEqual(payload["frank_summedits_faithfulness_priors"]["article_overlap_train_test"], 0)
        self.assertGreater(payload["coedit_prose_polish_priors"]["n_heldout_test"], 100)
        self.assertGreater(payload["webis_argument_quality_priors"]["n_heldout_test"], 50)
        self.assertGreater(payload["frank_summedits_faithfulness_priors"]["n_heldout_test"], 100)
        self.assertIn("EntE", payload["frank_summedits_faithfulness_priors"]["error_taxonomy_distribution"])

        # Tampered file MUST fall back cleanly to Level-1 hard defaults!
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "tampered.json"
            bad.write_text(json.dumps({
                "schema_version": ac.ITEM1_PRIORS_SCHEMA,
                "payload_sha256": "0" * 64,
                "payload": {"operational_thresholds": {"en_long_sentence_words_advisory": 999}},
            }), encoding="utf-8")
            p_bad, st_bad = ac.load_verified_item1_priors(bad)
            self.assertIsNone(p_bad)
            self.assertFalse(st_bad["priors_loaded"])
            self.assertEqual(st_bad["reason"], "payload_sha256_mismatch_tampered")

    def test_02_prose_argument_card_compact_linked_and_packable_for_plaintext(self) -> None:
        card = PROJECT_ROOT / "skill-src" / "shared" / "references" / "prose-argument-polish.md"
        self.assertTrue(card.is_file())
        text = card.read_text(encoding="utf-8")
        self.assertLessEqual(len(text), 4500)
        self.assertIn("report-standard.md", text)
        self.assertIn("EntE", text)
        self.assertIn("Local Sufficiency", text)

        pkg_kp = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "knowledge_pack.py"
        cp = subprocess.run(
            [
                sys.executable, "-I", str(pkg_kp), "pack",
                "--query", "请把这份审批备忘录改写成简洁有力的书面论证，去冗余弱化词并核查事实一致性，不做PPT",
                "--budget", "28000",
            ],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        out = json.loads(cp.stdout)
        self.assertEqual(out["deliverable_mode"], "plain_text")
        self.assertFalse(out["visual_slot_reserved"])
        loaded = [d["id"] for d in out["documents"]]
        self.assertIn("ref-prose-argument-polish", loaded, loaded)

    def test_03_non_blocking_writing_argument_fact_checks_in_audit_checklist(self) -> None:
        import audit_checklist as ac

        author = {
            "pages": [
                {
                    "id": "p-weak-prose",
                    "intent": "decision",
                    "blocks": [
                        {
                            "id": "b1",
                            "block": "callout_banner",
                            "label": "方案建议",
                            "text": "或许建议推进优化加强落实该项方案，某种程度上似乎应该加快全面铺开并推动各部门按计划持续开展后续落地动作，这里故意写成一句超长空泛的口号化判断句用来触发检出。",
                        }
                    ],
                },
                {
                    "id": "p-clean-prose",
                    "intent": "decision",
                    "blocks": [
                        {
                            "id": "b2",
                            "block": "callout_banner",
                            "label": "核心判断",
                            "text": "建议先放行 25 万元先验验证预算；依据二期压测报告，若延迟超 200ms 则暂缓全面扩容。",
                        }
                    ],
                },
            ]
        }
        chk = ac._compute_writing_argument_fact_checks(author)
        self.assertTrue(chk["advisory_only"])
        self.assertFalse(chk["hard_gate"])
        self.assertEqual(chk["priors_status"]["mode"], "level1_deterministic")
        self.assertIn("p-weak-prose", chk["coedit_prose_clarity"]["long_sentence_pages"])
        self.assertIn("p-weak-prose", chk["coedit_prose_clarity"]["hedge_heavy_pages"])
        self.assertIn("p-weak-prose", chk["webis_argument_cogency"]["claim_without_evidence_or_boundary_pages"])
        self.assertNotIn("p-clean-prose", chk["webis_argument_cogency"]["claim_without_evidence_or_boundary_pages"])
        self.assertIn("EntE", chk["frank_factual_error_checklist"]["class_definitions"])

    def test_04_packages_ship_card_and_prose_lint_not_archived_ml_prior(self) -> None:
        for pkg in ("how-to-report", "report-audit"):
            self.assertTrue((PROJECT_ROOT / "skills" / pkg / "references" / "prose-argument-polish.md").is_file())
            self.assertTrue((PROJECT_ROOT / "skills" / pkg / "scripts" / "prose_lint.py").is_file())
            self.assertFalse(
                (PROJECT_ROOT / "skills" / pkg / "references" / "priors" / "item1_writing_argument_priors.v1.json").exists()
            )


if __name__ == "__main__":
    unittest.main()
