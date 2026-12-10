"""Unit tests for bilingual English/Chinese measurement in `presentation_copy_budget.py`.

Locks that Chinese rules (200/260 chars + all Chinese VOICE_RULES) remain 100% intact,
while English slides use word-based density budgets (95/125 words) instead of falsely
counting each Latin character as a Chinese character.
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
if str(HTR_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(HTR_SCRIPTS))

from presentation_copy_budget import (  # noqa: E402
    EN_LIMIT_WORDS,
    EN_RECOMMENDED_MAX_WORDS,
    LIMIT,
    RECOMMENDED_MAX,
    copy_budget,
    page_copy,
    voice_flags,
)


class BilingualCopyBudgetTests(unittest.TestCase):
    def test_english_concise_executive_slide_is_ok_not_false_over(self):
        # 65 English words (~390 non-whitespace Latin characters): previously false-flagged as 'over' (>260 chars)!
        en_page = {
            "id": "p-en-1",
            "kind": "layout",
            "intent": "summary",
            "blocks": [
                {
                    "id": "h",
                    "block": "slide_header",
                    "title": "Q4 Cloud Cost Optimization",
                    "takeaway": "We recommend shifting batch inference to regional preemptible capacity to cut unit cost by 42%.",
                },
                {
                    "id": "k",
                    "block": "kpi_strip",
                    "items": [
                        {"label": "Monthly Spend", "value": "$48K", "unit": "baseline"},
                        {"label": "Target Run Rate", "value": "$28K", "unit": "post-cut"},
                        {"label": "Payback Window", "value": "6", "unit": "weeks"},
                    ],
                },
                {
                    "id": "b",
                    "block": "callout_banner",
                    "label": "Decision Gate",
                    "text": "Our analysis confirms latency SLAs stay within 180ms across all three production regions during peak load.",
                },
                {"id": "f", "block": "source_footer", "text": "Source: FinOps Q4 Ledger."},
            ],
        }
        res = page_copy(en_page)
        self.assertEqual(res["language_profile"], "en")
        self.assertGreater(res["visible_chars"], LIMIT)
        self.assertLessEqual(res["visible_words"], EN_RECOMMENDED_MAX_WORDS)
        self.assertEqual(res["status"], "ok")
        # Idiomatic English "We recommend" / "Our analysis" must NOT be flagged
        self.assertEqual(res["voice_flags"], [])

    def test_english_overloaded_slide_is_still_caught_and_leaks_flagged(self):
        bloated = " ".join(f"metric{i} shows operational improvement across regional cluster" for i in range(22))
        en_page = {
            "id": "p-en-over",
            "kind": "layout",
            "intent": "diagnosis",
            "notes": "TODO: verify final APAC numbers before board review.",
            "blocks": [
                {
                    "id": "h",
                    "block": "slide_header",
                    "title": "Overloaded Slide With ui.swimlane_flow Leak",
                    "takeaway": "We must synergize across the holistic ecosystem immediately.",
                },
                {"id": "b", "block": "callout_banner", "label": "Details", "text": bloated},
            ],
        }
        res = copy_budget({"pages": [en_page]})
        self.assertEqual(res["en_recommended_max_words"], EN_RECOMMENDED_MAX_WORDS)
        self.assertEqual(res["en_limit_words"], EN_LIMIT_WORDS)
        self.assertEqual(res["over_limit_pages"], ["p-en-over"])
        pg = res["pages"][0]
        self.assertEqual(pg["language_profile"], "en")
        self.assertGreater(pg["visible_words"], EN_LIMIT_WORDS)
        self.assertEqual(pg["status"], "over")
        cats = {f["category"] for f in pg["voice_flags"]}
        self.assertIn("coaching_narration", cats)
        self.assertIn("empty_slogan", cats)
        note_cats = {f["category"] for f in pg["notes_voice_flags"]}
        self.assertIn("draft_placeholder", note_cats)

    def test_chinese_rules_remain_strictly_unchanged(self):
        # 270 Chinese characters must still fail > 260, and Chinese first_person/addresses_audience still fire
        zh_text = "项目当前按计划推进并完成阶段核验，" * 17  # 272 chars
        zh_page = {
            "id": "p-zh-strict",
            "kind": "layout",
            "intent": "summary",
            "blocks": [
                {"id": "h", "block": "slide_header", "title": "我们请您确认进度"},
                {"id": "b", "block": "callout_banner", "label": "摘要", "text": zh_text},
            ],
        }
        res = copy_budget({"pages": [zh_page]})
        self.assertEqual(res["recommended_max"], RECOMMENDED_MAX)
        self.assertEqual(res["limit"], LIMIT)
        self.assertEqual(res["over_limit_pages"], ["p-zh-strict"])
        pg = res["pages"][0]
        self.assertEqual(pg["language_profile"], "zh")
        self.assertEqual(pg["status"], "over")
        cats = {f["category"] for f in pg["voice_flags"]}
        self.assertIn("first_person", cats)
        self.assertIn("addresses_audience", cats)
        # Default voice_flags() remains Chinese
        self.assertTrue(any(f["category"] == "first_person" for f in voice_flags(["我们建议调整方案"])))


if __name__ == "__main__":
    unittest.main()
