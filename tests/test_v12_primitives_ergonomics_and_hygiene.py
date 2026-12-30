"""HTR v1.2 Regression Suite: Engine Bugfixes, Executive Layout Primitives, Eye-Tracking Hygiene & AI Ergonomics.

Locks all v1.2 architectural upgrades:
  1. P0-1: `_b_image_card` compiles cleanly when alt/caption/heading are all omitted (no Path NameError).
  2. P0-2: `DOC_REVISE_FACT_DROPPED` ignores hex color literals (`#CB333B`, `#1D4263`) and image paths
           while preserving strict 100% conservation of genuine numeric business facts.
  3. P0-3: `voice_flags` exempts authentic simulated user speech inside `ui.chat_dialogue` from
           first-person/audience-address narrator checks while still blocking hard leaks (`coaching_narration`,
           `draft_placeholder`, `internal_ref_leak`).
  4. P0-4: `too_many_topologies` exempts `custom_svg(role='layout_band')` and layout primitives;
           `paired_evidence_card` and `structured_list_card` satisfy visual anchor checks.
  5. P1-Primitives: `ui.section_band`, `ui.structured_list_card`, and `ui.paired_evidence_card` compile to
           pure native layout trees, obey `cardRadius=0`, and export cleanly via `report_engine.py deliver`.
  6. P1-Gates: `DOC_CALLOUT_MISUSED_FOR_LIST`, `DOC_HEADING_META_PARENTHETICAL`, `embedded_images` audit
           inventory (with SHA-256), and `bd_cli.py` `peer_scenario_interruption` warning.
  7. P2-Ergonomics: `report_engine.py deliver` single-shot pipeline, `schema custom_svg` canvas typography
           contract, and BD `role_boundary` / `governance_vetoes` propagation.
"""
from __future__ import annotations

import base64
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
BD_CLI = SHARED / "scripts" / "bd_cli.py"

sys.path.insert(0, str(SHARED / "scripts"))
sys.path.insert(0, str(OWN / "scripts"))

import audit_checklist as ac  # noqa: E402
from bd_cli import brief_to_storyline, check_brief, init_brief  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block  # noqa: E402


def _sharp_tokens() -> dict:
    return {
        "shape": {"cardRadius": 0},
        "color": {
            "primary": "#333F48",
            "secondary": "#0077C8",
            "danger": "#CB333B",
            "text": "#111827",
            "muted": "#5A6672",
            "border": "#CBD5E1",
            "accentSurface": "#EDF5FC",
        },
        "font": {"families": {"body": "Microsoft YaHei"}},
    }


def _tiny_png_bytes() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )


class TestV12PrimitivesErgonomicsAndHygiene(unittest.TestCase):
    def test_01_p0_image_card_omitting_alt_caption_heading_compiles_cleanly(self):
        node = lower_ui_block(
            {"id": "img_bare", "block": "image_card", "path": "assets/dashboard_screen.png", "height": 180},
            tokens=_sharp_tokens(),
        )
        img_leaf = node["children"][0]
        self.assertEqual(img_leaf["element"]["type"], "image")
        self.assertEqual(img_leaf["element"]["alt"], "dashboard_screen")

    def test_02_p0_revise_conservation_ignores_hex_colors_but_catches_real_dropped_number(self):
        prev_doc = {
            "schema_version": "0.1", "project_id": "hex-revise", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "华东客户重名治理进度", "rule_color": "#1D4263"},
                    {"id": "b1", "block": "callout_banner", "accent_color": "#CB333B", "fill": "#FDF2F2",
                     "text": "当前累计清理 1,840 条重复主体记录，整体合规率达 96.5%。"},
                ],
            }],
        }
        next_same_facts = {
            "schema_version": "0.1", "project_id": "hex-revise", "revision": 2,
            "brief": {"audience": "管理层", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "华东客户重名治理进度", "rule_color": "#0077C8"},
                    {"id": "b1", "block": "callout_banner", "accent_color": "#0077C8", "fill": "#EDF5FC",
                     "text": "当前累计清理 1,840 条重复主体记录，整体合规率达 96.5%。"},
                ],
            }],
        }
        next_dropped_fact = {
            "schema_version": "0.1", "project_id": "hex-revise", "revision": 2,
            "brief": {"audience": "管理层", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "华东客户重名治理进度"},
                    {"id": "b1", "block": "callout_banner", "text": "整体合规率达 96.5%。"},
                ],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v12-hex-") as td:
            root = Path(td)
            p_old = root / "prev.json"
            p_ok = root / "ok.json"
            p_bad = root / "bad.json"
            p_old.write_text(json.dumps(prev_doc, ensure_ascii=False), encoding="utf-8")
            p_ok.write_text(json.dumps(next_same_facts, ensure_ascii=False), encoding="utf-8")
            p_bad.write_text(json.dumps(next_dropped_fact, ensure_ascii=False), encoding="utf-8")

            rep_ok = run_doctor(author_path=p_ok, prev_author_path=p_old, run_preflight=False)
            ok_codes = {f["code"] for f in rep_ok["blockers"]}
            self.assertNotIn("DOC_REVISE_FACT_DROPPED", ok_codes, rep_ok["blockers"])

            rep_bad = run_doctor(author_path=p_bad, prev_author_path=p_old, run_preflight=False)
            bad_hits = [f for f in rep_bad["blockers"] if f["code"] == "DOC_REVISE_FACT_DROPPED"]
            self.assertEqual(len(bad_hits), 1)
            self.assertIn("1840", bad_hits[0]["actual"])

    def test_03_p0_chat_dialogue_exempts_simulated_user_voice_but_blocks_hard_leaks(self):
        doc_clean = {
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "process",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "党务问答即时响应基层咨询"},
                    {"id": "c1", "block": "chat_dialogue", "title": "党务窗口示例", "turns": [
                        {"user": "我是某党支部组织委员，请您帮我查下本月规定动作。", "ai": "本月须提交重点问题清单，系统已同步到期提醒。"},
                    ]},
                ],
            }]
        }
        cb_clean = copy_budget(doc_clean)["pages"][0]
        self.assertEqual(cb_clean["voice_flags"], [])

        doc_leak = {
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "process",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "党务问答即时响应基层咨询"},
                    {"id": "c1", "block": "chat_dialogue", "title": "党务窗口示例", "turns": [
                        {"user": "TODO: 补充真实提问", "ai": "此处强调合规底线"},
                    ]},
                ],
            }]
        }
        cb_leak = copy_budget(doc_leak)["pages"][0]
        leak_cats = {f["category"] for f in cb_leak["voice_flags"]}
        self.assertIn("draft_placeholder", leak_cats)
        self.assertIn("coaching_narration", leak_cats)

    def test_04_p0_layout_band_custom_svg_exempt_from_too_many_topologies(self):
        simple_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 80"><text x="10" y="40" font-size="16">带状块</text></svg>'
        doc = {
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "summary",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "多节对齐版面不误报堆叠拓扑"},
                    {"id": "t1", "block": "interval_timeline", "events": [
                        {"offset": 0, "label": "2024", "action": "起步"},
                        {"offset": 2, "label": "2026", "action": "落地"},
                    ]},
                    {"id": "b1", "block": "custom_svg", "role": "layout_band", "svg": simple_svg},
                    {"id": "b2", "block": "custom_svg", "role": "layout_band", "svg": simple_svg},
                ],
            }]
        }
        pg = copy_budget(doc)["pages"][0]
        self.assertEqual(pg["visual_count"], 1)
        self.assertNotIn("too_many_topologies", {f["category"] for f in pg["focus_flags"]})

    def test_05_p1_three_executive_layout_primitives_compile_deliver_and_inventory_images(self):
        for name in ("section_band", "structured_list_card", "paired_evidence_card"):
            self.assertIn(name, UI_BLOCKS)

        with tempfile.TemporaryDirectory(prefix="htr-v12-deliver-") as td:
            root = Path(td)
            assets = root / "assets"
            assets.mkdir()
            img1 = assets / "guide_cover.png"
            img2 = assets / "system_ui.png"
            img1.write_bytes(_tiny_png_bytes())
            img2.write_bytes(_tiny_png_bytes())

            author = {
                "schema_version": "0.1",
                "project_id": "v12-executive-primitives",
                "revision": 1,
                "brief": {
                    "language": "zh-CN",
                    "report_type": "proposal",
                    "copy_profile": "playbook_manual",
                    "audience": "管理层",
                    "palette_id": "classic",
                    "design_profile": "report-14pt",
                    "bd_bypass_reason": "unit test",
                },
                "sources": [],
                "facts": {},
                "pages": [
                    {
                        "id": "p1-primitives",
                        "kind": "layout",
                        "intent": "summary",
                        "gap": 10,
                        "notes": "本页验证三大原生高管版面原语端到端编译与交付。",
                        "blocks": [
                            {"id": "h1", "block": "slide_header", "kicker": "01 · 原语实测",
                             "title": "依托三大原生布局原语构建齐平清晰的高管版面",
                             "takeaway": "同级脊线严格左齐、宏观微观双层分明、图证说明同构绑定"},
                            {
                                "id": "sb-top", "block": "section_band",
                                "title": "一、受控平台三大核心特性", "tag": "全司受控主平台",
                                "entries": [
                                    {"label": "安全可控", "text": "数据留存企业内网，严守隐私红线"},
                                    {"label": "原生联通", "text": "直连文档、知识库与多维表格"},
                                    {"label": "零门槛用", "text": "依托现有账号，群聊即时调用"},
                                ],
                            },
                            {
                                "id": "sp-main", "block": "split", "ratios": [48, 52], "gap": 18,
                                "items": [
                                    {
                                        "id": "sb-left", "block": "section_band",
                                        "title": "二、两大扎实建设基础",
                                        "items": [
                                            {
                                                "id": "pec-1", "block": "paired_evidence_card",
                                                "orientation": "horizontal", "image_ratio": 38, "image_height": 80,
                                                "items": [
                                                    {"path": "assets/guide_cover.png", "badge": "基础一 · 权威指南",
                                                     "title": "实务操作指南 2024 版", "detail": "全面界定基层标准流程。"},
                                                    {"path": "assets/system_ui.png", "badge": "基础二 · 系统积淀",
                                                     "title": "智慧系统稳定运行四年", "detail": "已沉淀四年历史运行脉络。", "orientation": "vertical", "height": 64},
                                                ],
                                            },
                                        ],
                                    },
                                    {
                                        "id": "sb-right", "block": "section_band",
                                        "title": "三、双维审查释放提效价值",
                                        "items": [
                                            {
                                                "id": "slc-1", "block": "structured_list_card",
                                                "title": "查缺漏并挖亮点", "badge": "维度一", "tone": "focus", "header_style": "dark_banner",
                                                "items": [
                                                    {"lead": "月度与频次缺口", "detail": "自动识别未归档月份与低频项"},
                                                    {"lead": "过程质量预警", "detail": "定位缺图占位与敷衍记录"},
                                                    {"lead": "融合亮点推送", "detail": "提炼一线优秀实践直推宣传"},
                                                ],
                                            },
                                        ],
                                    },
                                ],
                            },
                            {"id": "f1", "block": "source_footer", "text": "来源：v1.2 原生高管版面原语合成验证样稿。"},
                        ],
                    }
                ],
            }
            ap = root / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")

            # Must not be flagged as text_wall_no_visual
            cb = copy_budget(author)["pages"][0]
            self.assertNotIn("text_wall_no_visual", {f["category"] for f in cb["visual_flags"]})

            # Single-shot `deliver` CLI pipeline
            out_dir = root / "built"
            pptx_out = root / "v12_demo.pptx"
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(ENGINE), "deliver",
                 "--input", str(ap), "--output", str(out_dir), "--pptx", str(pptx_out)],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            res = json.loads(proc.stdout)
            self.assertTrue(res["valid"], res)
            self.assertEqual(res["check_status"], "pass")
            self.assertEqual(res["doctor_blockers"], [])
            self.assertTrue(Path(res["actual_pptx_path"]).is_file())
            self.assertEqual(res["embedded_images_count"], 2)
            self.assertTrue(all(it["exists"] and it["sha256"] for it in res["embedded_images"]))

            # `inspect-brief` exposes the exact same embedded_images inventory to blind auditors
            brief = ac.build_auditor_inspect_brief(out_dir)
            self.assertEqual(len(brief["embedded_images"]), 2)

    def test_06_p1_eye_tracking_doctor_gates_catch_callout_misuse_and_meta_parentheticals(self):
        author = {
            "schema_version": "0.1", "project_id": "eye-gates", "revision": 1,
            "brief": {"audience": "党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-bad", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "典型安全事故警示（实损金额与窃密规模）"},
                        {"id": "cb1", "block": "callout_banner", "label": "二、受控平台（界面已脱敏）",
                         "text": "• 要点一：严守合规\n• 要点二：内网使用"},
                        {"id": "cb2", "block": "callout_banner", "label": "三项任务",
                         "text": "01 警示宣贯\n02 习惯普及\n03 防骗推广"},
                    ],
                },
                {
                    "id": "p2-clean", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "场景二（上）：依托 How-to-Report（HTR）与实务指南（2024版）提效"},
                        {"id": "cb3", "block": "callout_banner", "label": "核心结论",
                         "text": "依托受控平台稳步推进试点，严守信息安全和合规底线。"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v12-eye-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        warns = rep["warnings"]
        p1_codes = {w["code"] for w in warns if w["page_id"] == "p1-bad"}
        p2_codes = {w["code"] for w in warns if w["page_id"] == "p2-clean"}
        self.assertIn("DOC_CALLOUT_MISUSED_FOR_LIST", p1_codes)
        self.assertIn("DOC_HEADING_META_PARENTHETICAL", p1_codes)
        self.assertNotIn("DOC_CALLOUT_MISUSED_FOR_LIST", p2_codes)
        self.assertNotIn("DOC_HEADING_META_PARENTHETICAL", p2_codes)

    def test_07_p2_schema_canvas_metrics_and_bd_role_boundary_and_peer_rhythm(self):
        # 1. `schema custom_svg` exposes exact 16:9 px<->pt typography contract
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ENGINE), "schema", "custom_svg"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("canvas_typography_contract", data)
        self.assertEqual(data["canvas_typography_contract"]["standard_svg_font_px"]["section_heading_16_8pt"], 22.4)
        self.assertEqual(data["canvas_typography_contract"]["standard_svg_font_px"]["hard_floor_9pt"], 12.0)

        # 2. BD `role_boundary`, `governance_vetoes` & `peer_scenario_interruption`
        b = init_brief(mode="report", report_type="proposal", topic="AI 党建探索", audience="党委领导", project_id="bd-v12")
        b["objective"] = "争取党委支持筹建 AI 党建工作小组"
        b["role_boundary"] = "聚焦 AI 探索与安全意识宣传推广，不替代专业职能部门审批"
        b["governance_vetoes"] = ["不宣传 AI 编程", "不替职能部门做安全执纪"]
        b["sources"] = [{"id": "s1", "path": "data/ledger.xlsx", "trust_tier": "L1", "verified_by_user": True, "note": "26表样本"}]
        b["core_contradiction"] = {"situation": "已有4年基础", "complication": "人工审查耗时", "tension": "提效与安全并重"}
        b["known_facts"] = [{"id": "F1", "statement": "覆盖 26 张电子台账表", "source_id": "s1", "trust_tier": "L1"}]
        b["audience_objections"] = [{"id": "Q1", "question": "如何守住底线？", "severity": "blocking", "answered_by_page_id": "p3"}]
        b["proposed_pages"] = [
            {"id": "p1", "role": "argument", "section": "main", "title": "场景一：办公提效实践", "claim": "沉淀 2 项 Skill", "evidence_summary": "F1", "raises_question": "如何做？"},
            {"id": "p2", "role": "argument", "section": "main", "title": "单点操作实录详述", "claim": "演示对话细节", "evidence_summary": "F1", "answers_from_page_id": "p1", "raises_question": "下个场景？"},
            {"id": "p3", "role": "argument", "section": "main", "title": "场景二：党务助手审查", "claim": "审查 26 张表", "evidence_summary": "F1", "answers_from_page_id": "p2", "answers_objection_ids": ["Q1"]},
        ]
        chk = check_brief(b)
        self.assertTrue(chk["valid"], chk)
        self.assertIn("peer_scenario_interruption", {w["code"] for w in chk["warnings"]})
        sl = brief_to_storyline(b)
        b_rules = sl["compliance_guardrails"]["boundary_rules"]
        self.assertTrue(any("不替代专业职能部门审批" in r for r in b_rules))
        self.assertTrue(any("不宣传 AI 编程" in r for r in b_rules))

        # 3. `bd_cli.py mandate` supports `--role-boundary` and `--add-veto`
        with tempfile.TemporaryDirectory(prefix="htr-v12-mandate-") as td:
            mfile = Path(td) / "mandate.json"
            r = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(BD_CLI), "mandate",
                 "--file", str(mfile),
                 "--role-boundary", "仅负责AI探索与安全意识宣传推广",
                 "--add-veto", "不宣传AI编程,不替安全部审批"],
                cwd=td, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            mdata = json.loads(mfile.read_text(encoding="utf-8"))
            self.assertEqual(mdata["role_boundary"], "仅负责AI探索与安全意识宣传推广")
            self.assertEqual(mdata["governance_vetoes"], ["不宣传AI编程", "不替安全部审批"])

    def test_08_callout_banner_defaults_restrained_neutral_and_flags_decorative_overuse(self):
        # 1. Default callout_banner uses calm neutral primary slate & white surface (not loud secondary blue)
        from presentation_ui_blocks import _b_callout_banner
        tok = {"font": {"sizes": {"body": 18.6667}}, "colors": {}}
        node_default = _b_callout_banner("cb-def", {"label": "分工说明", "text": "仅做初查提醒，最终由党组织把关。"}, tok)
        self.assertEqual(node_default["surface"]["fill"], "surface")
        self.assertEqual(node_default["surface"]["accent"]["color"], "primary")
        self.assertEqual(node_default["surface"].get("stroke"), "border")

        node_accent = _b_callout_banner("cb-acc", {"tone": "accent", "label": "核心判断", "text": "本季度达成率超目标。"}, tok)
        self.assertEqual(node_accent["surface"]["accent"]["color"], "secondary")

        # 2. Doctor flags decorative icon on subordinate note/boundary boxes AND >=3 loud callouts across deck
        author = {
            "schema_version": "0.1", "project_id": "callout-overuse", "revision": 1,
            "brief": {"audience": "公司党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "c1", "block": "callout_banner", "icon": "check", "label": "预审边界", "text": "仅做初查。"}
                ]},
                {"id": "p2", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "c2", "block": "callout_banner", "tone": "accent", "label": "联动效果", "text": "同步刷新。"}
                ]},
                {"id": "p3", "kind": "layout", "intent": "analysis", "blocks": [
                    {"id": "c3", "block": "callout_banner", "icon": "check", "label": "定位边界与说明", "text": "不越权。"}
                ]},
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v12-callout-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        codes = [w["code"] for w in rep["warnings"]]
        self.assertIn("DOC_DECORATIVE_CALLOUT_OVERUSE", codes)

    def test_09_high_schooler_plain_language_jargon_gate_for_non_it_audiences(self):
        # 1. Non-IT leadership audience: opaque IT/consulting jargon triggers DOC_AUDIENCE_JARGON_OPAQUE
        author_jargon = {
            "schema_version": "0.1", "project_id": "jargon-gate", "revision": 1,
            "brief": {"language": "zh-CN", "audience": "上汽大众公司党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-opaque", "kind": "layout", "intent": "summary",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "依托受控平台复用成熟范式，打造同源联动网页看板"},
                    {"id": "c1", "block": "callout_banner", "label": "依据说明",
                     "text": "依托唯一权威信源与脱敏实测 HTML 看板，严防敏数外泄。"},
                ],
            }, {
                "id": "p2-plain", "kind": "layout", "intent": "summary",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "依托公司内部飞书沿用成熟做法，打造党建小助手"},
                    {"id": "c2", "block": "callout_banner", "label": "分工说明",
                     "text": "数据不出公司内网，所有模拟示例均已隐去真实姓名，严防敏感数据外泄。"},
                ],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v12-jargon-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author_jargon, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        p1_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p1-opaque"}
        p2_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p2-plain"}
        self.assertIn("DOC_AUDIENCE_JARGON_OPAQUE", p1_codes)
        self.assertNotIn("DOC_AUDIENCE_JARGON_OPAQUE", p2_codes)

        # 2. Explicitly technical audience (架构师 / 研发团队): exempted from non-IT jargon warning
        author_tech = dict(author_jargon)
        author_tech["brief"] = dict(author_jargon["brief"], audience="平台架构师与研发团队")
        with tempfile.TemporaryDirectory(prefix="htr-v12-jargon-tech-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author_tech, ensure_ascii=False), encoding="utf-8")
            rep_t = run_doctor(author_path=ap, run_preflight=False)
        self.assertNotIn("DOC_AUDIENCE_JARGON_OPAQUE", {w["code"] for w in rep_t["warnings"]})

    def test_10_orphan_ordinal_enumeration_gate_catches_dangling_dimension_one(self):
        author_orphan = {
            "schema_version": "0.1", "project_id": "orphan-ord", "revision": 1,
            "brief": {"language": "zh-CN", "audience": "公司党委领导", "palette_id": "classic", "bd_bypass_reason": "unit test"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-orphan", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "聚焦查缺漏自动初审活动材料"},
                        {"id": "c1", "block": "structured_list_card", "badge": "维度一", "title": "查缺漏五项清单",
                         "items": [{"lead": "核查漏填", "detail": "逐项比对表格字段"}]},
                    ],
                },
                {
                    "id": "p2-clean", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "聚焦查缺漏自动初审活动材料"},
                        {"id": "c2", "block": "structured_list_card", "title": "查缺漏五项清单",
                         "items": [{"lead": "核查漏填", "detail": "逐项比对表格字段"}]},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory(prefix="htr-v12-orphan-") as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(author_orphan, ensure_ascii=False), encoding="utf-8")
            rep = run_doctor(author_path=ap, run_preflight=False)
        p1_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p1-orphan"}
        p2_codes = {w["code"] for w in rep["warnings"] if w["page_id"] == "p2-clean"}
        self.assertIn("DOC_ORPHAN_ORDINAL_ENUMERATION", p1_codes)
        self.assertNotIn("DOC_ORPHAN_ORDINAL_ENUMERATION", p2_codes)


if __name__ == "__main__":
    unittest.main()
