"""Wave 3 Tests: 8-Axis Constructive Linguistics (Theme-Rheme, Epistemic Modality & Bilingual Symmetry)."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
if str(HTR_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(HTR_SCRIPTS))

import presentation_register_syntax as prs  # noqa: E402


class Wave3LinguisticsDeepeningTests(unittest.TestCase):
    def test_zh_clean_human_executive_prose_passes_all_8_axes(self):
        texts = [
            "10 月启用 800 点默认动态档后，月耗压降至 92 万点。",
            "800 点默认档覆盖 89.4% 活跃用户，日常办公保持无感。",
            "当前月耗 98 万点距月均上限仅余 2%，若 12 月环比续增 6.5%，预计两个周期内触顶，须提前上线 85%/95% 双档预警。",
            "本次汇报仅作机制说明。",
        ]
        res = prs.analyze_register_syntax(texts, report_type="explain", language="zh-CN")
        self.assertTrue(res["clean"], res["advisories"])
        self.assertEqual(res["empty_theme_hits"], [])
        self.assertEqual(res["overconfident_projection_hits"], [])
        self.assertEqual(res["weasel_hedge_hits"], [])
        self.assertEqual(res["translationese_hits"], [])
        self.assertIsNotNone(res["theme_chain_coherence"])
        self.assertGreater(res["theme_chain_coherence"], 0.0)

    def test_zh_catches_empty_theme_modality_mismatch_and_translationese(self):
        slop = [
            "从整体情况来看，本季度在某种程度上大概完成了指标。",
            "值得注意的是，上线该系统后必然实现年降本 480 万元且绝对不会出现返工。",
            "针对当前存在明显流程卡顿的跨部门协同审批机制的全面梳理的专项方案已经启动。",
        ]
        res = prs.analyze_register_syntax(slop, report_type="decision", language="zh-CN")
        self.assertFalse(res["clean"])
        codes = {a["code"] for a in res["advisories"]}
        self.assertIn("REG_EMPTY_THEME_FRAMING", codes)
        self.assertIn("REG_OVERCONFIDENT_PROJECTION", codes)
        self.assertIn("REG_WEASEL_HEDGE_ON_FACT", codes)
        self.assertIn("REG_ZH_TRANSLATIONESE", codes)

    def test_conditional_projection_is_not_flagged_as_overconfident(self):
        # Explicit conditional premise "若..." justifies calibrated projection
        texts = ["若试点阶段返工率压降至 8% 以下，则预计必然实现交付周期缩短 35%。"]
        res = prs.analyze_register_syntax(texts, report_type="proposal", language="zh-CN")
        codes = {a["code"] for a in res["advisories"]}
        self.assertNotIn("REG_OVERCONFIDENT_PROJECTION", codes)

    def test_en_catches_empty_theme_weasel_overconfident_and_weak_hypotaxis(self):
        slop_en = [
            "It is worth noting that the engineering quota program somewhat improved monthly usage across four thousand active staff members.",
            "The new tier policy is guaranteed to save three hundred thousand dollars next year across all departments.",
            "Monthly burn dropped from two million points in September down to nine hundred eighty thousand points in November.",
            "The finance team reviewed the annual contract ceiling and confirmed the remaining balance stands at two percent today.",
            "Operations leaders met with regional managers to review escalation workflows and ticket turnaround metrics across all sites.",
        ]
        res = prs.analyze_register_syntax(slop_en, report_type="explain", language="en-US")
        codes = {a["code"] for a in res["advisories"]}
        self.assertIn("REG_EMPTY_THEME_FRAMING", codes)
        self.assertIn("REG_OVERCONFIDENT_PROJECTION", codes)
        self.assertIn("REG_WEASEL_HEDGE_ON_FACT", codes)
        self.assertIn("REG_EN_WEAK_HYPOTAXIS", codes)

    def test_en_crisp_hypotactic_executive_prose_passes(self):
        clean_en = [
            "Dynamic 800-point default caps cut monthly burn by 53%.",
            "Oct-Nov usage stabilized at 920K-980K points, driven by heavy-tail capping while keeping 89% of active engineers uninterrupted.",
            "Because remaining headroom is only 2%, alerts at 85% and 95% will trigger before year-end expansion is considered.",
            "No budget approval is requested today.",
        ]
        res = prs.analyze_register_syntax(clean_en, report_type="explain", language="en-US")
        self.assertTrue(res["clean"], res["advisories"])


if __name__ == "__main__":
    unittest.main()
