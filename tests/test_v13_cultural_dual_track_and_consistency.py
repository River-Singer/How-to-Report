"""HTR v1.3 regression suite: Bilingual Cultural Dual-Track, 5-Dim Consistency Bus & Relation Font/Radius Fixes."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SRC = PROJECT / "skill-src"
SHARED = SRC / "shared"
OWN = SRC / "how-to-report"
ENGINE = OWN / "scripts" / "report_engine.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

from bd_cli import brief_to_storyline, init_brief  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from presentation_library import apply_language_typography, profile_identity  # noqa: E402
from presentation_register_syntax import analyze_register_syntax  # noqa: E402
from presentation_ui_blocks import expand_ui_blocks_in_document, lower_ui_block  # noqa: E402
from presentation_ui_relations import triage_flow_svg  # noqa: E402


class V13CulturalDualTrackAndConsistencyTests(unittest.TestCase):
    def test_01_zh_institutional_header_mode_and_verdict_strip(self):
        tok = apply_language_typography(
            {"font": {"families": {"body": "Microsoft YaHei"}, "sizes": {"body": 18.6667}}},
            {"language": "zh-CN", "discourse_profile": "zh_institutional"},
        )
        self.assertEqual(tok["discourse_profile"], "zh_institutional")
        self.assertEqual(tok["header_mode"], "zh_nominal_topic")

        # Redundant takeaway suppressed automatically under zh_nominal_topic
        hdr = lower_ui_block(
            {"id": "h1", "block": "slide_header", "title": "背景与现实需求", "takeaway": "应被隐藏的冗余导语"},
            tokens=tok,
        )
        ids = [c["id"] for c in hdr["children"]]
        self.assertIn("h1--title", ids)
        self.assertNotIn("h1--takeaway", ids)
        self.assertNotIn("h1--takeaway-box", ids)

        # force_takeaway=True overrides suppression when explicitly requested
        hdr_force = lower_ui_block(
            {"id": "h2", "block": "slide_header", "title": "背景与现实需求", "takeaway": "显式保留导语", "force_takeaway": True},
            tokens=tok,
        )
        ids_f = [c["id"] for c in hdr_force["children"]]
        self.assertTrue("h2--takeaway-box" in ids_f or "h2--takeaway" in ids_f)

        # Compact calm verdict_strip variant on callout_banner
        vs = lower_ui_block(
            {
                "id": "vs1",
                "block": "callout_banner",
                "variant": "verdict_strip",
                "label": "小结",
                "text": "基于公司内部飞书与既有通知规则，可实现活动材料五项要点自动初查。",
            },
            tokens=tok,
        )
        self.assertEqual(vs["padding"], [14, 8, 14, 8])
        self.assertEqual(vs["surface"]["accent"]["color"], "primary")
        self.assertEqual(vs["children"][0]["element"]["runs"][0]["text"], "小结：")

        # Metadata keys must NOT leak into copy_budget visible_chars
        doc = {
            "schema_version": "0.1", "project_id": "v13-meta-skip", "revision": 1,
            "brief": {"language": "zh-CN", "discourse_profile": "zh_institutional", "header_mode": "zh_nominal_topic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "summary",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "header_mode": "zh_nominal_topic", "title": "背景与现实需求"},
                    {"id": "v1", "block": "callout_banner", "variant": "verdict_strip", "label": "小结", "text": "工作推进平稳。"},
                ],
            }],
        }
        cb = copy_budget(doc)["pages"][0]
        self.assertLessEqual(cb["visible_chars"], 20)

    def test_02_triage_flow_honors_en_arial_font_and_card_radius_zero(self):
        tok_en = apply_language_typography(
            {
                "font": {"families": {"body": "Microsoft YaHei", "heading": "Microsoft YaHei"}},
                "shape": {"cardRadius": 0},
            },
            {"language": "en-US", "discourse_profile": "en_executive"},
        )
        self.assertEqual(tok_en["font"]["families"]["body"], "Arial")
        self.assertEqual(tok_en["header_mode"], "en_kicker_action")

        svg, w, h = triage_flow_svg(
            {
                "id": "tf-en",
                "trigger_header": "Trigger Condition",
                "action_header": "Handling & Boundary",
                "approver_header": "Approval",
                "tracks": [
                    {"code": "T1", "trigger": "Standard Tier (<=1,000 pts)", "condition": "88.4% active users",
                     "action": "Auto-fulfilled within default cap", "boundary": "No approval required", "approver": "Auto"},
                    {"code": "T2", "trigger": "Department Top-Up", "condition": "1,001-3,000 pts/mo",
                     "action": "Liaison reviews & grants uplift", "boundary": "Capped within dept pool", "approver": "Dept Liaison", "tone": "focus"},
                ],
            },
            colors={"font": "Arial", "card_radius": 0},
        )
        self.assertIn('font-family="Arial"', svg)
        self.assertNotIn("Microsoft YaHei", svg)
        self.assertNotIn('rx="6"', svg)
        self.assertNotIn('rx="5"', svg)
        self.assertGreater(h, 190)

    def test_03_glossary_and_auto_term_drift_gates(self):
        author = {
            "schema_version": "0.1", "project_id": "v13-glossary", "revision": 1,
            "brief": {
                "language": "zh-CN", "audience": "上汽大众公司党委领导", "palette_id": "classic",
                "bd_bypass_reason": "unit test",
                "glossary": [
                    {"canonical": "标准空白表", "forbidden": ["空白表", "空白表格", "空白表库"]},
                    {"canonical": "党建业务知识库", "forbidden": ["党建知识库"]},
                ],
            },
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-clean", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "党建业务知识库建设方案"},
                        {"id": "c1", "block": "callout_banner", "label": "说明", "text": "通过党建业务知识库统一维护标准空白表。"},
                    ],
                },
                {
                    "id": "p2-drift", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "党建知识库应用"},
                        {"id": "c2", "block": "callout_banner", "label": "说明", "text": "基层按需下载空白表格并核验。"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v13-gl-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        p1_drift = [w for w in rep["warnings"] if w["code"] == "DOC_TERM_DRIFT" and w["page_id"] == "p1-clean"]
        p2_drift = [w for w in rep["warnings"] if w["code"] == "DOC_TERM_DRIFT" and w["page_id"] == "p2-drift"]
        # Substring '空白表' inside canonical '标准空白表' must NOT false-positive on p1-clean!
        self.assertEqual(p1_drift, [])
        self.assertGreaterEqual(len(p2_drift), 2)

        # Auto-drift detection even without explicit glossary (Seat Cut vs Redundant E3 Cut)
        author_en = {
            "schema_version": "0.1", "project_id": "v13-en-drift", "revision": 1,
            "brief": {"language": "en-US", "audience": "Executive Board", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "Seat Cut offsets FY26 pricing uplift"},
                ]},
                {"id": "p2", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "Redundant E3 Cut funds the 1.67M gap"},
                ]},
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v13-en-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author_en, ensure_ascii=False), encoding="utf-8")
            rep_en = run_doctor(author_path=ap, run_preflight=False)
        self.assertIn("DOC_TERM_DRIFT", {w["code"] for w in rep_en["warnings"]})

    def test_04_stale_crossref_duplicate_kicker_and_duplicate_ordinal_series(self):
        author = {
            "schema_version": "0.1", "project_id": "v13-xref", "revision": 1,
            "brief": {"language": "zh-CN", "audience": "管理层", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "02 · 方案说明", "title": "方案详见 Backup 3 口径"},
                        {"id": "sb1", "block": "section_band", "title": "一、案例清单", "entries": [
                            {"label": "案例 01", "text": "财务系统入侵"},
                            {"label": "案例 02", "text": "境外 AI 泄密"},
                        ]},
                        {"id": "sb2", "block": "section_band", "title": "二、宣传职责", "entries": [
                            {"label": "01 警示宣传", "text": "整理案例常敲警钟"},
                            {"label": "02 合规提醒", "text": "内部文件不传境外 AI"},
                        ]},
                    ],
                },
                {
                    "id": "p2", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "02 · 重复章节号", "title": "第二页测试"},
                    ],
                },
                {
                    "id": "b1", "kind": "layout", "intent": "appendix", "section": "backup", "page_role": "backup",
                    "blocks": [{"id": "hb1", "block": "slide_header", "title": "备查页"}],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v13-xref-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        w_codes = {w["code"] for w in rep["warnings"]}
        self.assertIn("DOC_STALE_CROSSREF", w_codes)
        self.assertIn("DOC_DUPLICATE_ORDINAL_SERIES", w_codes)

    def test_05_zh_institutional_title_register_and_11_axis_syntax(self):
        author = {
            "schema_version": "0.1", "project_id": "v13-zh-reg", "revision": 1,
            "brief": {
                "language": "zh-CN", "discourse_profile": "zh_institutional",
                "audience": "上汽大众公司党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test",
            },
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-bad", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "建好党建业务知识库，必须立即强化全员安全宣传"},
                        {"id": "c1", "block": "callout_banner", "label": "说明", "text": "把通知喂给 AI 逐行核对，带来四项省心效果，必须立即执行。"},
                    ],
                },
                {
                    "id": "p2-good", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "党建业务知识库建设方案"},
                        {"id": "c2", "block": "callout_banner", "variant": "verdict_strip", "label": "小结",
                         "text": "基于四年智慧党群积淀，可实现七大党务规范集中检索与标准空白表统一维护。"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v13-zhreg-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        p1_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p1-bad"}
        p2_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p2-good"}
        self.assertIn("DOC_ZH_INSTITUTIONAL_TITLE_REGISTER", p1_codes)
        self.assertNotIn("DOC_ZH_INSTITUTIONAL_TITLE_REGISTER", p2_codes)

        # Register syntax axes 9-10
        info_codes = {i["code"] for i in rep["info"]}
        self.assertIn("REG_ZH_COLLOQUIAL_TECH_LEAK", info_codes)
        self.assertIn("REG_ZH_UPWARD_DEONTIC", info_codes)

        # EN plain business stats advisory (executive discourse_profile catches 'heavy-tail')
        syn_en = analyze_register_syntax(
            ["Usage follows an extreme heavy-tail pattern driven by the top 10% heavy users."],
            report_type="explain",
            language="en-US",
            discourse_profile="en_executive",
        )
        self.assertIn("REG_EN_PLAIN_BUSINESS", {a["code"] for a in syn_en["advisories"]})

    def test_06_bd_cli_and_end_to_end_deliver_zh_institutional_deck(self):
        b = init_brief(mode="report", report_type="explain", topic="AI 党建探索", audience="公司党委领导", project_id="bd-v13")
        b["discourse_profile"] = "zh_institutional"
        b["glossary"] = [{"canonical": "标准空白表", "forbidden": ["空白表格"]}]
        sl = brief_to_storyline(b)
        self.assertEqual(sl["discourse_profile"], "zh_institutional")
        self.assertEqual(sl["glossary"], b["glossary"])

        # End-to-end atomic deliver with zh_institutional + verdict_strip
        with tempfile.TemporaryDirectory(prefix="htr-v13-e2e-") as td:
            root = Path(td)
            author = {
                "schema_version": "0.1", "project_id": "v13-zh-e2e", "revision": 1,
                "brief": {
                    "language": "zh-CN",
                    "discourse_profile": "zh_institutional",
                    "report_type": "explain",
                    "audience": "上汽大众公司党委领导",
                    "palette_id": "classic",
                    "design_profile": profile_identity(),
                    "bd_bypass_reason": "unit test",
                    "glossary": [{"canonical": "标准空白表", "forbidden": ["空白表格"]}],
                },
                "sources": [], "facts": {},
                "pages": [{
                    "id": "p1", "kind": "layout", "intent": "summary",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "背景与现实需求"},
                        {
                            "id": "tl1", "block": "interval_timeline",
                            "heading": "一、技术阶段演进",
                            "events": [
                                {"offset": 0, "label": "2024 年", "action": "单次对话问答", "owner": "辅助查询"},
                                {"offset": 2, "label": "2025 年", "action": "长文资料整理", "owner": "局部提效"},
                                {"offset": 4, "label": "2026 年", "action": "固定步骤技能与知识库", "owner": "契合 32 号文", "emphasis": True},
                            ],
                        },
                        {
                            "id": "sb1", "block": "section_band",
                            "title": "二、基层党务痛点与应对方向",
                            "entries": [
                                {"label": "材料初查", "text": "人工核对耗时，需建初查清单"},
                                {"label": "表格流转", "text": "邮件易混版本，需统管标准空白表"},
                                {"label": "进度跟踪", "text": "多支部跨阶段需自动汇总提醒"},
                            ],
                        },
                        {
                            "id": "vs1", "block": "callout_banner", "variant": "verdict_strip",
                            "label": "小结",
                            "text": "基于内部飞书与既有制度基础，可稳步推进场景探索与安全宣传。",
                        },
                        {"id": "f1", "block": "source_footer", "text": "来源：SAIC-VW 委（2026）32 号文。"},
                    ],
                }],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "deliver",
                 "--input", str(ap), "--output", str(root / "built"), "--pptx", str(root / "out.pptx")],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            res = json.loads(proc.stdout)
            self.assertTrue(res["valid"], res)
            self.assertEqual(res["doctor_blockers"], [])
            self.assertEqual(res["doctor_warnings_count"], 0, res)
            self.assertTrue(Path(res["actual_pptx_path"]).is_file())

    def test_07_topology_degradation_and_screenshot_before_context_gates(self):
        author = {
            "schema_version": "0.1", "project_id": "v131-scanpath", "revision": 1,
            "brief": {"language": "zh-CN", "discourse_profile": "zh_institutional", "audience": "党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-textwall", "kind": "layout", "intent": "summary",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "背景与现实需求"},
                        {"id": "sb1", "block": "section_band", "title": "一、需求", "entries": [{"label": "项一", "text": "说明"}]},
                        {"id": "sb2", "block": "section_band", "title": "二、基础", "entries": [{"label": "项二", "text": "说明"}]},
                        {"id": "sb3", "block": "section_band", "title": "三、规划", "entries": [{"label": "项三", "text": "说明"}]},
                    ],
                },
                {
                    "id": "p2-img-first", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "办公提效实践"},
                        {
                            "id": "stk1", "block": "stack",
                            "items": [
                                {"id": "im1", "block": "image_card", "path": "assets/demo.png", "caption": "截图"},
                                {"id": "cd1", "block": "structured_list_card", "title": "技能名称与说明",
                                 "items": [{"lead": "输入", "detail": "台账"}, {"lead": "产出", "detail": "看板"}]},
                            ],
                        },
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v131-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        p1_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p1-textwall"}
        p2_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p2-img-first"}
        self.assertIn("DOC_SECTION_BAND_TEXT_WALL", p1_codes)
        self.assertIn("DOC_SCREENSHOT_BEFORE_CONTEXT", p2_codes)

        # numbered=False on structured_list_card omits ordinal boxes cleanly; continued ①② -> ③④ across sibling cards triggers warning
        unnum = lower_ui_block(
            {
                "id": "slc-unnum", "block": "structured_list_card", "title": "多项目协同", "numbered": False,
                "items": [{"lead": "怎么运转", "detail": "规则计算"}, {"lead": "产出效果", "detail": "看板与提醒"}],
            }
        )
        # Ensure no --num badge node is emitted
        flat_ids = json.dumps(unnum, ensure_ascii=False)
        self.assertNotIn("--i0-num", flat_ids)

        author_cont = {
            "schema_version": "0.1", "project_id": "v131-cont", "revision": 1,
            "brief": {"language": "zh-CN", "audience": "领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-cont", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "独立场景对比"},
                    {"id": "c1", "block": "structured_list_card", "title": "场景一：多项目跟踪",
                     "items": [{"num": "①", "lead": "痛点", "detail": "A"}, {"num": "②", "lead": "成效", "detail": "B"}]},
                    {"id": "c2", "block": "structured_list_card", "title": "场景二：图表制作",
                     "items": [{"num": "③", "lead": "痛点", "detail": "C"}, {"num": "④", "lead": "成效", "detail": "D"}]},
                ],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v131-cont-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author_cont, ensure_ascii=False), encoding="utf-8")
            rep_c = run_doctor(author_path=ap, run_preflight=False)
        self.assertIn("DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS", {w["code"] for w in rep_c["warnings"]})


if __name__ == "__main__":
    unittest.main()
