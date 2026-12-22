"""Regression locks for v0.29 visual-first guardrails, color abuse, floating-footer, and audit gate enforcement.

Locks the 8 defects uncovered in the 2026-12-06 real-world test:
1. deck_pure_text_wall fires even when 0 visuals exist across the entire deck (fixing empty content_visuals blind spot).
2. accent_color_body_abuse flags raw layout body text painted with Classic 'secondary' (#0077C8) or 'danger'.
3. floating_footer_or_top_crushed flags raw layout slides crushed into upper <440px in both measure and build/audit.
4. --allow-text-wall only waives the pure-text wall, never an independent accent-color violation.
5. audit_checklist.py generate & build emit full visual_flags, accent_color_abuse_pages, layout_crushed_pages, deck_visual_flags.
6. verify_audit_results() blocks rubber-stamped A5_visual_craft=pass / gate_status=pass when objective visual blockers exist.
7. _render_slide_pngs falls back to cairosvg when Playwright is unavailable.
8. capabilities, SKILL.md (<=6144B), report-audit/SKILL.md and reference docs converge on page.blocks primary rail.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SRC = PROJECT / "skill-src"
HTR = SRC / "how-to-report"
SHARED = SRC / "shared"
ENGINE = HTR / "scripts" / "report_engine.py"
AUDIT_PY = SHARED / "scripts" / "audit_checklist.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(HTR / "scripts"))

import audit_checklist as audit_mod  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
import report_engine  # noqa: E402


def _run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(ENGINE), *args],
        cwd=str(cwd or PROJECT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _raw_text_page(pid: str, title: str, body: str, *, body_color: str = "primary"):
    return {
        "id": pid,
        "kind": "layout",
        "layout_version": "0.1",
        "layout": {
            "id": f"{pid}-root",
            "type": "column",
            "gap": 18,
            "padding": [48, 56, 48, 56],
            "children": [
                {"id": f"{pid}-t", "type": "leaf", "element": {"type": "text", "role": "title", "text": title}},
                {"id": f"{pid}-b", "type": "leaf", "element": {"type": "text", "role": "body", "text": body, "style": {"color": body_color}}},
                {"id": f"{pid}-f", "type": "leaf", "element": {"type": "text", "role": "caption", "text": "来源：测试通知材料", "style": {"color": "muted"}}},
            ],
        },
    }


def _bad_text_wall_doc(*, blue_body: bool = True) -> dict:
    long_prose = (
        "活动覆盖公司各基层党组织，要求围绕用户满意、流程堵点与标杆车企岗位差距开展排查，"
        "每名党员须对照六项要素逐条填报具体场景、发生环节、影响范围、发生频次、涉及部门与初步建议，并在七个工作日内反馈核实结果。"
    )
    return {
        "schema_version": "0.1",
        "project_id": "v029-bad-text-wall",
        "revision": 1,
        "brief": {"audience": "支委会", "palette_id": "classic", "design_profile": profile_identity()},
        "sources": [],
        "facts": {},
        "pages": [
            _raw_text_page("cover", "汇报封面", "短副题"),
            _raw_text_page("summary", "汇报概要", long_prose, body_color="secondary" if blue_body else "primary"),
            _raw_text_page("background", "活动背景", long_prose, body_color="primary"),
            _raw_text_page("tasks", "支部任务", long_prose, body_color="secondary" if blue_body else "primary"),
            _raw_text_page("status", "当前进度", long_prose, body_color="primary"),
        ],
    }


class VisualGuardrailsAndAuditGatesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="htr-v029-")
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_copy_budget_catches_zero_visual_deck_blue_body_and_crushed_footer(self):
        doc = _bad_text_wall_doc(blue_body=True)
        author = self.root / "bad.json"
        author.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

        res = _run_cli("measure", "--input", str(author), cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        measured = json.loads(res.stdout)
        cb = measured["copy_budget"]

        # 1. Zero visuals across 4 content pages must trigger deck_pure_text_wall and 0.0 variety
        deck_cats = {f["category"] for f in cb["deck_visual_flags"]}
        self.assertIn("deck_pure_text_wall", deck_cats)
        self.assertEqual(cb["visual_variety_score"], 0.0)
        self.assertEqual(cb["visual_flagged_pages"], ["summary", "background", "tasks", "status"])

        # 2. Classic 'secondary' (#0077C8) on body copy must trigger accent_color_body_abuse
        self.assertEqual(cb["accent_color_abuse_pages"], ["summary", "tasks"])

        # 3. Raw layout without bottom-pinned footer must trigger floating_footer_or_top_crushed
        self.assertEqual(cb["layout_crushed_pages"], ["summary", "background", "tasks", "status"])

    def test_build_for_audience_waives_only_the_text_wall_and_retains_technical_audit_evidence(self):
        doc = _bad_text_wall_doc(blue_body=True)
        author = self.root / "bad.json"
        author.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        built = self.root / "blocked-built"

        # Without waiver -> blocked before publishing any directory
        res = _run_cli("build", "--for-audience", "--input", str(author), "--output", str(built), cwd=self.root)
        self.assertEqual(res.returncode, 1)
        self.assertFalse(built.exists())
        self.assertIn("pure-text-wall deck rejected", res.stderr)
        self.assertIn("accent-color body text abuse", res.stderr)

        bypass = _run_cli(
            "build", "--for-audience", "--allow-text-wall", "--input", str(author),
            "--output", str(built), "--pptx", str(self.root / "blocked.pptx"), cwd=self.root,
        )
        self.assertEqual(bypass.returncode, 1)
        self.assertIn("accent-color body text abuse", bypass.stderr)
        self.assertNotIn("pure-text-wall deck rejected", bypass.stderr)
        self.assertFalse(built.exists())
        self.assertFalse((self.root / "blocked.pptx").exists())

        neutral = self.root / "neutral.json"
        neutral.write_text(json.dumps(_bad_text_wall_doc(blue_body=False)), encoding="utf-8")
        accepted = _run_cli(
            "build", "--for-audience", "--allow-text-wall", "--input", str(neutral),
            "--output", str(self.root / "neutral"), "--pptx", str(self.root / "neutral.pptx"), cwd=self.root,
        )
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertTrue((self.root / "neutral.pptx").is_file())

        # A technical export of the original blue-body document must retain all four audit findings.
        waived_built = self.root / "technical-built"
        pptx = self.root / "technical.pptx"
        res_ok = _run_cli(
            "build", "--input", str(author), "--output", str(waived_built), "--pptx", str(pptx),
            cwd=self.root,
        )
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        cl_path = waived_built / "validation" / "audit-checklist.json"
        cl = json.loads(cl_path.read_text(encoding="utf-8"))
        self.assertEqual(cl["accent_color_abuse_pages"], ["summary", "tasks"])
        self.assertEqual(cl["layout_crushed_pages"], ["summary", "background", "tasks", "status"])
        self.assertTrue(any(f["category"] == "deck_pure_text_wall" for f in cl["deck_visual_flags"]))
        self.assertEqual(cl["visual_variety_ratio"], 0.0)

        # Standalone audit_checklist.py generate must preserve copy_review & visual flags too!
        res_gen = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(AUDIT_PY), "generate",
             "--build-dir", str(waived_built), "--pptx", str(pptx)],
            cwd=str(self.root), capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(res_gen.returncode, 0, res_gen.stderr)
        standalone_cl = json.loads(res_gen.stdout)
        self.assertEqual(standalone_cl["accent_color_abuse_pages"], ["summary", "tasks"])
        self.assertEqual(standalone_cl["layout_crushed_pages"], ["summary", "background", "tasks", "status"])
        self.assertTrue(any(f["category"] == "deck_pure_text_wall" for f in standalone_cl["deck_visual_flags"]))

        # Rubber-stamped audit-results.json claiming A5_visual_craft=pass + gate_status=pass MUST BE REJECTED!
        fake_results = {
            "schema": audit_mod.RESULTS_SCHEMA,
            "project_id": cl["project_id"],
            "revision": cl["revision"],
            "checklist_sha256": audit_mod.file_sha256(cl_path),
            "input_sha256": cl["input_sha256"],
            "pptx_sha256": audit_mod.file_sha256(pptx),
            "auditor": {
                "context": "isolated_clean",
                "blind_first_read": True,
                "viewed_png_pages": [p["page_id"] for p in cl["pages"]],
            },
            "pages_covered": [p["page_id"] for p in cl["pages"]],
            "objectives": {
                oid: (
                    {
                        "status": "pass", "findings": [],
                        "carrier_challenges": [
                            {
                                "page_id": pid,
                                "cognitive_role": f"{pid} 内容结构展示",
                                "competing_alternatives": [{"modality": "chart", "candidate": f"alt_chart_{i}", "comparison": f"{pid} 对比专业图表与当前文本表达差异"}],
                                "enrichment_check": f"{pid} 核查微图形与图标补充需求",
                                "verdict": "keep",
                                "rationale": f"{pid} 回归测试占位核验",
                            }
                            for i, pid in enumerate(cl.get("visual_carrier_challenge_pages", []))
                        ],
                    }
                    if oid == "A5_visual_craft" else (
                        {
                            "status": "pass", "findings": [],
                            "headline_reviews": [
                                {
                                    "page_id": pid,
                                    "summarization_assessment": f"{pid} 回归测试占位标题概括能力核验",
                                    "declarative_assessment": f"{pid} 回归测试占位陈述能力与听众视角核验",
                                    "verdict": "pass",
                                    "suggested_rewrite": None,
                                }
                                for pid in cl.get("headline_review_pages", [])
                            ],
                        }
                        if oid == "A3_narrative_voice" else {"status": "pass", "findings": []}
                    )
                )
                for oid, _ in audit_mod.CORE_OBJECTIVES
            },
            "additional_checks": [],
            "gate_status": "pass",
        }
        with self.assertRaisesRegex(audit_mod.AuditValidationError, "overclaims gate_status='pass'"):
            audit_mod.verify_audit_results(cl_path, fake_results, build_dir=waived_built, pptx_path=pptx)

        # A blocked report identifies all four machine-observed defects.
        fake_results["gate_status"] = "blocked"
        fake_results["objectives"]["A5_visual_craft"]["status"] = "fail"
        out_blk = audit_mod.verify_audit_results(cl_path, fake_results, build_dir=waived_built, pptx_path=pptx)
        self.assertEqual(out_blk["gate_status"], "blocked")
        blk_cats = {b["category"] for b in out_blk["objective_visual_blockers"]}
        self.assertEqual(
            blk_cats,
            {"deck_pure_text_wall", "accent_color_body_abuse", "floating_footer_or_top_crushed", "widespread_body_underfill"},
        )

    def test_clean_page_blocks_deck_passes_build_and_audit_with_zero_blockers(self):
        pages = [
            {
                "id": "cover", "kind": "layout", "intent": "cover",
                "blocks": [{
                    "id": "cov", "block": "template_design", "design": "design.cover/split",
                    "content": {"topic": "专项汇报", "title": "推进情况汇报", "subtitle": "核心判断", "department": "支部", "date": "2026-11-27"},
                }],
            },
            {
                "id": "p1", "kind": "layout", "intent": "process",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "专项推进", "title": "四阶段推进安排", "takeaway": "11-16 启动至 2 月底完成汇报收口"},
                    UI_BLOCKS["chevron_flow"]["example"],
                    {"id": "f1", "block": "source_footer", "text": "来源：公司党委通知（2026-11-13）"},
                ],
            },
            {
                "id": "p2", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "专项推进", "title": "当前进度偏差", "takeaway": "动员窗口已过，距 11-30 截止仅剩 2 个工作日"},
                    UI_BLOCKS["status_track"]["example"],
                    {"id": "f2", "block": "source_footer", "text": "来源：支部组织员 2026-11-27 确认"},
                ],
            },
            {
                "id": "p3", "kind": "layout", "intent": "decision",
                "blocks": [
                    {"id": "h3", "block": "slide_header", "kicker": "专项推进", "title": "需决策事项", "takeaway": "支委会今日敲定动员时间与分工以守住 11-30 死线"},
                    # A local fixture for this meeting. The full catalog example
                    # is rendered separately by test_report_standard.
                    {"id": "decision", "block": "decision_ask", "decisions": [
                        {"priority": "P0", "category": "时间", "topic": "动员时间",
                         "options": ["A 今日集中", "B 明日分批"], "recommendation": "建议 A，统一口径",
                         "resource": "会议室", "impact": "11-30 前难以汇总",
                         "owner": "支委会", "deadline": "今日"},
                        {"priority": "P1", "category": "分工", "topic": "反馈核实",
                         "recommendation": "联络员收集，支委复核", "impact": "缺项难以补正",
                         "owner": "支委会", "deadline": "今日"}],
                     "supports": [{"blocker": "名单待核", "ask": "核对参会名册",
                                   "owner": "组织员", "deadline": "会前"}]},
                    {"id": "f3", "block": "source_footer", "text": "来源：支委会审议事项"},
                ],
            },
            {
                "id": "closing", "kind": "layout",
                "blocks": [{
                    "id": "end", "block": "template_design", "design": "design.ending/thanks",
                    "content": {"title": "汇报完毕", "closing_message": "以上汇报，提请审议决策"},
                }],
            },
        ]
        doc = {
            "schema_version": "0.1", "project_id": "v029-clean-blocks", "revision": 1,
            "brief": {"audience": "支委会", "palette_id": "classic", "design_profile": profile_identity()},
            "sources": [], "facts": {}, "pages": pages,
        }
        author = self.root / "clean.json"
        author.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        built = self.root / "clean-built"
        pptx = self.root / "clean.pptx"

        res = _run_cli("build", "--for-audience", "--input", str(author), "--output", str(built), "--pptx", str(pptx), cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["copy_budget"]["visual_flagged_pages"], [])
        self.assertEqual(out["copy_budget"]["accent_color_abuse_pages"], [])
        self.assertEqual(out["copy_budget"]["layout_crushed_pages"], [])
        self.assertEqual(out["copy_budget"]["deck_visual_flags"], [])
        self.assertEqual(out["copy_budget"]["visual_variety_score"], 1.0)
        cover_svg = (built / "svg_output" / "01_cover.svg").read_text(encoding="utf-8")
        closing_svg = (built / "svg_output" / "05_closing.svg").read_text(encoding="utf-8")
        self.assertIn("推进情况汇报", cover_svg)
        self.assertIn("汇报完毕", closing_svg)

        cl_path = built / "validation" / "audit-checklist.json"
        cl = json.loads(cl_path.read_text(encoding="utf-8"))
        self.assertEqual(cl["pages"][3]["page_id"], "p3")
        self.assertLessEqual(cl["pages"][3]["copy_review"]["rendered_pptx_chars"], 200)
        with ZipFile(pptx) as deck:
            page = ET.fromstring(deck.read("ppt/slides/slide4.xml"))
        visible = "".join("".join(e.text or "" for e in page.iterfind(".//{*}t")).split())
        for phrase in ("P0", "A今日集中", "B明日分批", "建议A", "会议室", "11-30前难以汇总",
                       "P1", "联络员收集，支委复核", "缺项难以补正", "核对参会名册", "组织员"):
            self.assertIn(phrase, visible)
        self.assertNotIn("华东客户", visible)
        self.assertNotIn("PLC", visible)
        all_pids = ["cover", "p1", "p2", "p3", "closing"]
        results = {
            "schema": audit_mod.RESULTS_SCHEMA,
            "project_id": cl["project_id"],
            "revision": cl["revision"],
            "checklist_sha256": audit_mod.file_sha256(cl_path),
            "input_sha256": cl["input_sha256"],
            "pptx_sha256": audit_mod.file_sha256(pptx),
            "auditor": {"context": "isolated_clean", "blind_first_read": True, "viewed_png_pages": all_pids},
            "pages_covered": all_pids,
            "objectives": {
                **{
                    oid: (
                        {
                            "status": "pass", "findings": [],
                            "carrier_challenges": [
                                {
                                    "page_id": pid,
                                    "cognitive_role": f"{pid} 核心表达任务",
                                    "competing_alternatives": [{"modality": "table", "candidate": f"alt_tbl_{i}", "comparison": f"{pid} 对比结构化表格与当前主视觉的直觉性"}],
                                    "enrichment_check": f"{pid} 语义图标与微图形比例克制",
                                    "verdict": "keep",
                                    "rationale": f"{pid} 当前视觉载体与逻辑关系匹配",
                                }
                                for i, pid in enumerate(cl.get("visual_carrier_challenge_pages", []))
                            ],
                        }
                        if oid == "A5_visual_craft" else (
                        {
                            "status": "pass", "findings": [],
                            "headline_reviews": [
                                {
                                    "page_id": pid,
                                    "summarization_assessment": f"{pid} 回归测试占位标题概括能力核验",
                                    "declarative_assessment": f"{pid} 回归测试占位陈述能力与听众视角核验",
                                    "verdict": "pass",
                                    "suggested_rewrite": None,
                                }
                                for pid in cl.get("headline_review_pages", [])
                            ],
                        }
                        if oid == "A3_narrative_voice" else {"status": "pass", "findings": []}
                    )
                    )
                    for oid, _ in audit_mod.CORE_OBJECTIVES
                },
                audit_mod.A8_ID: {
                    "status": "pass", "findings": [],
                    "page_checks": [
                        {"page_id": pid, "preserved": ["核心口径"], "simplified": ["图示化"], "omitted": [], "critical_distortion": False}
                        for pid in cl["a8_triggered_pages"]
                    ],
                },
            },
            "additional_checks": [],
            "gate_status": "pass",
        }
        ver = audit_mod.verify_audit_results(cl_path, results, build_dir=built, pptx_path=pptx)
        self.assertEqual(ver["gate_status"], "pass")
        self.assertEqual(ver["objective_visual_blockers"], [])

    def test_render_slide_pngs_falls_back_to_cairosvg_when_playwright_missing(self):
        proj = self.root / "svg-proj"
        (proj / "svg_output").mkdir(parents=True)
        (proj / "svg_output" / "01_test.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">'
            '<rect width="1280" height="720" fill="#FFFFFF"/></svg>',
            encoding="utf-8",
        )
        fake_cairo = mock.MagicMock()

        def _fake_svg2png(*, bytestring, write_to, output_width, output_height):
            Path(write_to).write_bytes(b"\x89PNG\r\n\x1a\nfake")

        fake_cairo.svg2png.side_effect = _fake_svg2png
        with mock.patch.dict(sys.modules, {"playwright": None, "playwright.sync_api": None, "cairosvg": fake_cairo}):
            info = report_engine._render_slide_pngs(proj)
        self.assertEqual(info["status"], "ok")
        self.assertEqual(info["renderer"], "cairosvg")
        self.assertEqual(len(info["files"]), 1)
        self.assertTrue(Path(info["files"][0]).is_file())

    def test_capabilities_skill_md_and_docs_converge_on_page_blocks_rail(self):
        res = _run_cli("capabilities", cwd=self.root)
        self.assertEqual(res.returncode, 0, res.stderr)
        caps = json.loads(res.stdout)
        self.assertIn("route", caps["new_author"]["primary_front_door"])
        self.assertIn("page.blocks", caps["new_author"]["preferred_page_format"])
        self.assertEqual(caps["new_author"]["start"], "draft --init --output author.json")

        skill_text = (HTR / "SKILL.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(len([ln for ln in skill_text.splitlines() if ln.startswith("## ")]), 5)
        self.assertIn("page.blocks", skill_text)
        self.assertIn("#0077C8", skill_text)
        self.assertIn("--for-audience", skill_text)

        audit_skill = (SRC / "report-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("deck_pure_text_wall", audit_skill)
        self.assertIn("accent_color_body_abuse", audit_skill)

        for rel in ("ppt-production.md", "ppt-handoff.md", "ppt-engine.md", "ppt-layout.md", "ppt-design-preflight.md", "topic-index.md"):
            txt = (HTR / "references" / rel).read_text(encoding="utf-8")
            self.assertIn("page.blocks", txt, f"{rel} should direct authors to page.blocks")


if __name__ == "__main__":
    unittest.main()
