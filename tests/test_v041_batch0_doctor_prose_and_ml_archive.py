#!/usr/bin/env python3
"""Batch 0 regression tests:
1. Unified deterministic `report_engine.py doctor` CLI (7 diagnostic axes + --profile + exit code 2).
2. Standalone `report_engine.py check-prose` / `prose_lint.py` for non-PPT deliverables.
3. Clean archival of dead/spinning offline ML modules & priors to `project/archive/ml-experiments/`
   and verification that none ship in `project/skill-src/` or `project/skills/`.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_doctor as doc_mod  # noqa: E402
import prose_lint  # noqa: E402


class TestBatch0DoctorProseAndMLArchive(unittest.TestCase):
    def test_01_archived_ml_modules_and_priors_removed_from_skill_src_and_packages(self) -> None:
        archive = PROJECT_ROOT / "archive" / "ml-experiments"
        self.assertTrue((archive / "ARCHIVE_MANIFEST.md").is_file())
        expected_archived = [
            archive / "scripts" / "cde_cognitive_core.py",
            archive / "scripts" / "dmm_shadow.py",
            archive / "scripts" / "quality_calibration.py",
            archive / "scripts" / "presentation_composition_fit.py",
            archive / "priors" / "bd_cde_priors.v1.json",
            archive / "priors" / "stage3_rst_and_calibration_priors.v1.json",
            archive / "priors" / "item1_writing_argument_priors.v1.json",
            archive / "priors" / "audit_crossmodal_eval_priors.v1.json",
            archive / "priors" / "item2_visual_calibration_priors.v1.json",
        ]
        for path in expected_archived:
            self.assertTrue(path.is_file(), f"Missing archived ML artifact: {path}")

        forbidden_shipped = [
            PROJECT_ROOT / "skill-src" / "shared" / "scripts" / "cde_cognitive_core.py",
            PROJECT_ROOT / "skill-src" / "shared" / "scripts" / "dmm_shadow.py",
            PROJECT_ROOT / "skill-src" / "shared" / "scripts" / "quality_calibration.py",
            PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts" / "presentation_composition_fit.py",
            PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "cde_cognitive_core.py",
            PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "dmm_shadow.py",
            PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "quality_calibration.py",
            PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "presentation_composition_fit.py",
            PROJECT_ROOT / "skills" / "report-audit" / "scripts" / "quality_calibration.py",
            PROJECT_ROOT / "business-discovery" / "scripts" / "cde_cognitive_core.py",
            PROJECT_ROOT / "business-discovery" / "scripts" / "dmm_shadow.py",
        ]
        for path in forbidden_shipped:
            self.assertFalse(path.exists(), f"Archived ML artifact must not ship at {path}")

        # Retained empirically validated retrieval prior stays intact
        self.assertTrue(
            (PROJECT_ROOT / "skills" / "how-to-report" / "references" / "priors" / "stage1_empirical_priors.v1.json").is_file()
        )

    def test_02_prose_lint_catches_register_lang_exclusions_and_source_year_errors(self) -> None:
        bad_zh = (
            "各位领导，我们认为本项目进展赋能提质增效 (ref1-ref5)，2026年延期清单如下，未随本次材料提供。"
        )
        res = prose_lint.lint_prose(
            bad_zh,
            target_lang="zh",
            exclusions=["延期"],
            source_texts={"src.md": "2024年公司华东分部营收120万元，未披露全集团利润。"},
        )
        self.assertEqual(res["status"], "blocked")
        self.assertEqual(res["exit_code"], 2)
        codes = {f["code"] for f in res["blockers"] + res["warnings"]}
        self.assertIn("PROSE_AUDIENCE_ADDRESS", codes)
        self.assertIn("PROSE_FIRST_PERSON", codes)
        self.assertIn("PROSE_EMPTY_SLOGAN", codes)
        self.assertIn("PROSE_INTERNAL_REF_LEAK", codes)
        self.assertIn("PROSE_MACHINE_DISCLAIMER", codes)
        self.assertIn("PROSE_EXCLUSION_VIOLATION", codes)
        self.assertIn("PROSE_SOURCE_WRONG_YEAR", codes)

        # English deliverable with leaked Chinese boilerplate must be blocked
        bad_en = "Budget recommendation: approve $20k pilot expansion.\n备注：请领导审批并推进落地。"
        res_en = prose_lint.lint_prose(bad_en, target_lang="en")
        self.assertEqual(res_en["status"], "blocked")
        self.assertIn("PROSE_LANG_MISMATCH", {f["code"] for f in res_en["blockers"]})

        # Clean concise Chinese report passes cleanly
        clean_zh = (
            "2024年华东分部营收120万元。建议批准二期试点预算20万元，若4周内响应时长未低于3小时则暂缓扩面。"
        )
        res_ok = prose_lint.lint_prose(
            clean_zh,
            target_lang="zh",
            exclusions=["延期"],
            source_texts={"src.md": "2024年华东分部营收120万元，试点预算20万元，观察4周内响应时长目标低于3小时。"},
        )
        self.assertEqual(res_ok["status"], "pass", res_ok)
        self.assertEqual(res_ok["exit_code"], 0)

    def test_03_doctor_detects_author_and_ooxml_defects_with_fix_hints(self) -> None:
        with tempfile.TemporaryDirectory(prefix="htr-doc-test-") as td:
            root = Path(td)
            author = {
                "project_id": "doc-smoke",
                "revision": 1,
                "brief": {
                    "language": "zh",
                    "palette": "classic",
                    "exclusions": ["延期清单"],
                },
                "facts": {"budget_wan": {"value": 20, "unit": "万元"}},
                "pages": [
                    {
                        "id": "p01-culture",
                        "intent": "overview",
                        "title": "破晓再出发四大文化解读",
                        "blocks": [
                            {
                                "id": "b1",
                                "block": "status_track",
                                "items": [
                                    {"title": "先锋文化", "detail": "带头攻坚 (ref1-ref2)", "highlight": True},
                                    {"title": "协同文化", "detail": "跨部门联动"},
                                ],
                            }
                        ],
                    },
                    {
                        "id": "p02-spot",
                        "intent": "overview",
                        "title": "延期清单与三条主线",
                        "blocks": [
                            {
                                "id": "b2",
                                "block": "spot_card_grid",
                                "items": [
                                    {
                                        "title": "主线一",
                                        "svg": '<svg viewBox="0 0 100 100"><rect width="100" height="100"/><text x="10" y="50">违规内嵌字</text></svg>',
                                    }
                                ],
                            }
                        ],
                    },
                ],
            }
            author_p = root / "author.json"
            author_p.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")

            # Synthetic PPTX with black-on-black contrast, body gradFill, <9pt run, wrap="none", kinsoku break
            slide_xml = (
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                '<p:cSld><p:spTree>'
                '<p:sp><p:spPr><a:solidFill><a:srgbClr val="111111"/></a:solidFill></p:spPr>'
                '<p:txBody><a:bodyPr wrap="none"><a:noAutofit/></a:bodyPr>'
                '<a:p><a:r><a:rPr sz="800" lang="zh-CN"><a:solidFill><a:srgbClr val="181818"/></a:solidFill>'
                '<a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/></a:rPr>'
                '<a:t>极小字且黑底黑字（</a:t></a:r><a:br/><a:r><a:rPr sz="1200" lang="zh-CN"/>'
                '<a:t>破晓再出发）</a:t></a:r></a:p></p:txBody></p:sp>'
                '<p:sp><p:spPr><a:gradFill><a:gsLst/></a:gradFill></p:spPr></p:sp>'
                '</p:spTree></p:cSld></p:sld>'
            )
            pptx_p = root / "sample.pptx"
            with ZipFile(pptx_p, "w") as zf:
                zf.writestr("ppt/slides/slide1.xml", slide_xml)
                zf.writestr("ppt/slides/slide2.xml", slide_xml)

            report = doc_mod.run_doctor(
                author_path=author_p,
                pptx_path=pptx_p,
                run_preflight=False,
                include_profile=True,
            )
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["exit_code"], 2)
            all_codes = {f["code"] for f in report["blockers"] + report["warnings"]}
            for expected_code in (
                "DOC_STATUS_TRACK_MISUSE",
                "DOC_HIGHLIGHT_KEY_MISMATCH",
                "DOC_SPOT_SVG_EMBEDDED_TEXT",
                "DOC_EXCLUSION_VIOLATION",
                "DOC_FACTS_UNBOUND",
                "DOC_INTERNAL_REF_LEAK",
                "DOC_MICRO_FONT_LT_9PT",
                "DOC_LOW_CONTRAST_WCAG",
                "DOC_BODY_GRADIENT_FORBIDDEN",
                "DOC_CJK_KINSOKU_BREAK",
                "DOC_TEXTBOX_WRAP_NONE",
            ):
                self.assertIn(expected_code, all_codes, f"Missing expected diagnostic {expected_code}; got {sorted(all_codes)}")
            for f in report["blockers"]:
                self.assertTrue(f.get("fix_hint"), f"Blocker {f['code']} missing actionable fix_hint")
            self.assertIn("total_doctor_ms", report["profile"]["stages_ms"])

    def test_04_packaged_cli_doctor_and_check_prose_under_isolated_python(self) -> None:
        pkg_engine = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
        with tempfile.TemporaryDirectory(prefix="htr-cli-b0-") as td:
            md_p = Path(td) / "memo.md"
            md_p.write_text("各位领导，请您审批 (ref1)。", encoding="utf-8")
            cp = subprocess.run(
                [sys.executable, "-I", "-B", str(pkg_engine), "check-prose", "--input", str(md_p)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(cp.returncode, 2, cp.stderr or cp.stdout)
            out = json.loads(cp.stdout)
            self.assertEqual(out["status"], "blocked")

            # Clean memo returns exit 0
            clean_p = Path(td) / "clean.md"
            clean_p.write_text("2025年试点周期响应时长由4.0小时降至2.8小时。建议批准二期2万元预算。", encoding="utf-8")
            cp2 = subprocess.run(
                [sys.executable, "-I", "-B", str(pkg_engine), "check-prose", "--input", str(clean_p)],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(cp2.returncode, 0, cp2.stderr or cp2.stdout)


if __name__ == "__main__":
    unittest.main()
