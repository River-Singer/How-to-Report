"""Regression tests for v0.52.3 conditional 3-tier derivation transparency and pure arithmetic formula chrome split.

Covers:
1. Canonical specs (`report-standard.md`, `numeric-evidence.md`, `how-to-report/SKILL.md`, `report-audit/SKILL.md`,
   and `audit_checklist.py` scaffold) encode the conditional 3-tier derivation rule without forcing main-slide
   accounting tables.
2. `pptx_copy_rules.is_pure_arithmetic_expression`, `extract_inline_arithmetic`, `is_data_chrome_token`, and
   `split_narrative_and_chrome` accurately classify pure numeric formulas (ZH + EN, standalone table cells and
   inline runs) into `data_chrome_chars` while conserving every character and never misclassifying prose, dates,
   ranges, or alphanumeric IDs (`E3`, `R1`, `FY26`).
3. End-to-end `copy_budget` + `build_project` + `export_project` + `inspect_pptx_facts` verify that a realistic
   `Backup · 测算依据` slide containing explicit arithmetic formulas passes cleanly under the Backup 260-char
   narrative cap across author, SVG, and PPTX stages, while an actual prose wall (>260 narrative chars) is still
   hard-blocked.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import ppt_runtime  # noqa: E402
import pptx_copy_rules as pcr  # noqa: E402
import presentation_copy_budget as pcb  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from pptx_facts import inspect_pptx_facts  # noqa: E402


class V0523DerivationTransparencyTests(unittest.TestCase):
    def test_01_specs_and_audit_encode_three_tier_derivation_rule(self):
        std = (ROOT / "skill-src/shared/references/report-standard.md").read_text(encoding="utf-8")
        num = (ROOT / "skill-src/shared/references/numeric-evidence.md").read_text(encoding="utf-8")
        htr = (ROOT / "skill-src/how-to-report/SKILL.md").read_text(encoding="utf-8")
        ra = (ROOT / "skill-src/report-audit/SKILL.md").read_text(encoding="utf-8")

        for tok in ("三档可复算分层", "原表直读数", "一步简单除法", "Backup · 测算依据", "纯算术公式表达式"):
            self.assertIn(tok, std)
        for tok in ("结论数字三档披露规则", "一档：原表直读数", "二档：一步简单除法/比例", "三档：多步派生", "≤15"):
            self.assertIn(tok, num)
        for tok in ("纯算术公式", "三档可复算", "Backup · 测算依据", "≤15", "执行相锁铁律", "严禁传 `--full`", "chart.sankey"):
            self.assertIn(tok, htr)
        for tok in ("派生数字三档可复算抽检", "Backup · 测算依据", "纯算术公式"):
            self.assertIn(tok, ra)

        scaffold_src = (ROOT / "skill-src/shared/scripts/audit_checklist.py").read_text(encoding="utf-8")
        self.assertIn("Backup 测算依据页", scaffold_src)

    def test_02_pure_arithmetic_expressions_are_classified_as_data_chrome(self):
        pure_formulas = [
            "5,200 × (793 − 1,700) = −471.6 万",
            "2,250 × (0 − 1,700) = −382.5 万",
            "99 万 ÷ 2,000 万 = 0.0495 元/点",
            "907 ÷ 12 = 75.6 元/月 ÷ 0.0495 ≈ 1,527 点",
            "13,616,400 − 5,340,250 = 8,276,150 元",
            "RMB 13,616,400 − 5,340,250 = RMB 8,276,150",
            "RMB 990K ÷ 20M = RMB 0.0495/pt",
            "RMB 907 ÷ 12 = RMB 75.6/mo ÷ 0.0495 ≈ 1,527 pts",
            "10.8 + 15.7 = 26.5 万",
            "5,200 + 2,250 + 250 = 7,700",
            "(2,329 − 1,700) × 250 = +157,250",
        ]
        for expr in pure_formulas:
            with self.subTest(expr=expr):
                self.assertTrue(pcr.is_pure_arithmetic_expression(expr))
                self.assertTrue(pcr.is_data_chrome_token(expr))

        non_formulas = [
            "2026-06-01",
            "10-11 月",
            "按年度合同均摊，7,300 名员工人均月配额仅 227 点",
            "金额 = 席位 × 价差",
            "全年投入 99 万用于平台升级",
            "E3 改配 E1 年省 907 元",
            "5,200 × (793 − 1,700) = −471.6 万，降幅明显。",
        ]
        for txt in non_formulas:
            with self.subTest(txt=txt):
                self.assertFalse(pcr.is_pure_arithmetic_expression(txt))

    def test_03_inline_arithmetic_extraction_conserves_chars_and_spares_ids(self):
        line_zh = "单账号：99 万÷2,000 万 = 0.0495 元/点；907 ÷ 12 = 75.6 元/月 ÷ 0.0495 ≈ 1,527 点。"
        rem_zh, spans_zh = pcr.extract_inline_arithmetic(line_zh)
        self.assertEqual(len(spans_zh), 2)
        self.assertIn("99 万÷2,000 万 = 0.0495 元/点", spans_zh[0])
        self.assertIn("907 ÷ 12 = 75.6 元/月 ÷ 0.0495 ≈ 1,527 点", spans_zh[1])
        self.assertEqual(pcr.count(rem_zh) + sum(pcr.count(s) for s in spans_zh), pcr.count(line_zh))
        self.assertIn("单账号：", rem_zh)

        # Alphanumeric IDs like E3/R1/FY26, ISO dates, and N×M shorthands (7×24, 16×9) must NOT be torn apart
        id_line = "2026-06-01 起由 R1 联络员 7×24 监控 E3 改配 E1（16×9 宽屏 · FY26 口径）"
        rem_id, spans_id = pcr.extract_inline_arithmetic(id_line)
        self.assertEqual(spans_id, [])
        self.assertEqual(rem_id, id_line)
        self.assertFalse(pcr.is_pure_arithmetic_expression("7×24"))
        self.assertFalse(pcr.is_pure_arithmetic_expression("16×9"))

        # Split conservation check across zh + en inline runs
        part = pcr.split_narrative_and_chrome([
            (line_zh, False),
            ("Per seat: RMB 990K ÷ 20M = RMB 0.0495/pt.", False),
        ])
        self.assertEqual(
            part["narrative_chars"] + part["data_chrome_chars"],
            part["total_chars"],
        )
        self.assertGreater(part["data_chrome_chars"], 55)
        self.assertLess(part["narrative_chars"], 25)

    def test_04_end_to_end_derivation_backup_slide_passes_while_prose_wall_blocks(self):
        derivation_page = {
            "id": "b2-derivation",
            "kind": "layout",
            "section": "backup",
            "page_role": "backup",
            "intent": "appendix",
            "blocks": [
                {
                    "id": "h1",
                    "block": "slide_header",
                    "kicker": "BACKUP 2 · 测算依据",
                    "title": "年净省 827.6 万与月折 1,527 点逐项算式可复算",
                    "takeaway": "按 O365 席位单价与 0.0495 元/点直算，涨价 26.5 万由两项复原构成",
                },
                {
                    "id": "t1",
                    "block": "evidence_table",
                    "heading": "逐项变动测算（元）",
                    "columns": ["变动项", "席位", "计算公式（元）", "金额(万)"],
                    "rows": [
                        ["E3 改配 E1", "5,200", "5,200 × (793 − 1,700) = −4,716,400", "−471.6"],
                        ["削减冗余 E3", "2,250", "2,250 × (0 − 1,700) = −3,825,000", "−382.5"],
                        ["存量 E1 复原", "800", "800 × (793 − 658) = +108,000", "+10.8"],
                        ["留存 E3 复原", "250", "250 × (2,329 − 1,700) = +157,250", "+15.7"],
                        ["合计净省", "8,500", "13,616,400 − 5,340,250 = 8,276,150", "−827.6"],
                    ],
                },
                {
                    "id": "c1",
                    "block": "callout_banner",
                    "label": "单账号折点与总池测算",
                    "text": "单账号：99 万 ÷ 2,000 万 = 0.0495 元/点；907 ÷ 12 = 75.6 元/月 ÷ 0.0495 ≈ 1,527 点。\n涨价合计：10.8 + 15.7 = 26.5 万；净省 827.6 万摊 7,300 人月增 1,909 点。",
                },
            ],
        }
        prose_wall_backup = {
            "id": "b3-prose-over",
            "kind": "layout",
            "section": "backup",
            "page_role": "backup",
            "intent": "appendix",
            "blocks": [
                {"id": "h2", "block": "slide_header", "title": "超限叙事备查页校验"},
                {
                    "id": "c2",
                    "block": "callout_banner",
                    "label": "超长说明",
                    "text": "这是一段故意超长不含算式用于验证备查页两百六十字叙事正网红线依然严格阻断的测试文本。" * 8,
                },
            ],
        }
        doc = {
            "schema_version": "0.1",
            "project_id": "v0523-derivation",
            "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [derivation_page, prose_wall_backup],
        }
        cb = pcb.copy_budget(doc)
        p_deriv = cb["pages"][0]
        p_over = cb["pages"][1]
        self.assertGreater(p_deriv["visible_chars"], 280)
        self.assertGreater(p_deriv["data_chrome_chars"], 160)
        self.assertLessEqual(p_deriv["narrative_chars"], 200)
        self.assertFalse(p_deriv["exceeds_user_200_limit"])
        self.assertTrue(p_over["exceeds_user_200_limit"])
        self.assertEqual(cb["exceeds_user_200_pages"], ["b3-prose-over"])

        with tempfile.TemporaryDirectory(prefix="v0523-deriv-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "deriv.pptx"
            single_doc = {**doc, "pages": [derivation_page]}
            build_project(single_doc, built, geometry_policy="computed", for_audience=True)
            ppt_runtime.check_project(built)
            ppt_runtime.export_project(built, pptx, built / "tokens.json")
            facts = inspect_pptx_facts(pptx, author=single_doc)
            obs = facts["pages"][0]
            self.assertGreater(obs["rendered_pptx_data_chrome_chars"], 160)
            self.assertLessEqual(obs["rendered_pptx_narrative_chars"], 260)
            self.assertFalse(obs["exceeds_user_200_limit"])
            self.assertEqual(facts["blockers"], [])

            checklist_obj = ac.build_audit_checklist(built, pptx_path=pptx)
            checklist_path = built / "validation" / "audit-checklist.json"
            checklist_path.parent.mkdir(parents=True, exist_ok=True)
            checklist_path.write_text(json.dumps(checklist_obj, ensure_ascii=False, indent=2), encoding="utf-8")
            scaffold = ac.build_audit_scaffold(
                checklist_path,
                build_dir=built,
                pptx_path=pptx,
                include_blind_storyline=True,
                include_scanpath_deduction=True,
            )
            hops = scaffold["scanpath_deduction"][0]["hops_observed"]
            self.assertTrue(any("Backup 测算依据页" in h for h in hops))


if __name__ == "__main__":
    unittest.main()
