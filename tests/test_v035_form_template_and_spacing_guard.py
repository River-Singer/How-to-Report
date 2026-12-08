"""Regression tests for v0.35.0:
1. ui.dimension_compare pill-to-text vertical clearance fix (>= 8px gap, 0 crowding warnings).
2. Automatic canvas_svg_pill_text_crowding detection in presentation_canvas_svg (and zero false positives).
3. copy_budget + audit_checklist propagation of crowding_flagged_pages.
4. ui.form_template (dual-column & single-column native verbatim enterprise forms) + verbatim_exempt copy budget.
5. presentation_visual_router Chinese & English routing to ui.form_template.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
RUNTIME_DIR = ROOT / "runtime" / "ppt-engine"
for p in (SCRIPTS, SHARED_SCRIPTS, RUNTIME_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ppt_runtime  # noqa: E402
from audit_checklist import build_audit_checklist  # noqa: E402
from presentation_canvas_svg import lower_canvas_svg  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402


class TestV035FormTemplateAndSpacingGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="htr-v035-")
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _base_doc(self, project_id, pages):
        return {
            "schema_version": "0.1",
            "project_id": project_id,
            "revision": 1,
            "brief": {
                "audience": "Executive Committee",
                "decision_goal": "Verify form reproduction & pill spacing guardrails",
                "design_profile": profile_identity(),
                "palette_id": "classic",
            },
            "sources": [],
            "facts": {},
            "pages": pages,
        }

    # ------------------------------------------------------------------
    # 1. dimension_compare pill-to-text vertical clearance >= 8px
    # ------------------------------------------------------------------
    def test_dimension_compare_pill_clearance_and_zero_crowding(self):
        spec = {
            "id": "dcmp-pill",
            "block": "dimension_compare",
            "corner_label": "Dimension",
            "entities": [
                {"name": "A. Temp Event", "tag": "Temp", "icon": "clock", "tone": "focus"},
                {"name": "B. Sustained", "tag": "Perm", "icon": "trend"},
                {"name": "C. AI Employee", "tag": "ROI", "icon": "users"},
                {"name": "D. Pool Exhausted", "tag": "Expand", "icon": "building"},
            ],
            "dimensions": [
                {
                    "label": "Trigger",
                    "cells": [
                        {"text": "One-off special event"},
                        {"text": ">80% for 2 months"},
                        {"text": "New AI Employee"},
                        {"text": "Enterprise pool full"},
                    ],
                },
                {
                    "label": "Action",
                    "cells": [
                        {"tag": "Auto-Reclaim", "tone": "focus", "text": "3K / 5K / 10K pack"},
                        {"text": "Raise monthly limit"},
                        {"text": "5,000 pts / unit"},
                        {"text": "Purchase enterprise pack"},
                    ],
                },
                {
                    "label": "Approver",
                    "cells": [
                        {"text": "AI Governance"},
                        {"text": "AI Governance"},
                        {"text": "AI Governance (ROI)"},
                        {"tag": "3-Party", "tone": "risk", "text": "IT + Finance + Proc"},
                    ],
                },
            ],
        }
        node = lower_ui_block(spec)
        svg = node["element"]["svg"]
        root_el = ET.fromstring(svg)
        ns = "{http://www.w3.org/2000/svg}"

        # Collect cell status pills (height == 22, rx == 11) and body texts underneath
        pills = []
        texts = []
        for el in root_el.iter():
            tag = el.tag.replace(ns, "")
            if tag == "rect":
                h = float(el.attrib.get("height", "0"))
                rx = float(el.attrib.get("rx", "0"))
                if abs(h - 22.0) < 0.5 and abs(rx - 11.0) < 0.5:
                    pills.append((
                        float(el.attrib["x"]),
                        float(el.attrib["y"]),
                        float(el.attrib["x"]) + float(el.attrib["width"]),
                        float(el.attrib["y"]) + h,
                    ))
            elif tag == "text":
                texts.append((
                    float(el.attrib["x"]),
                    float(el.attrib["y"]),
                    float(el.attrib.get("font-size", "13")),
                    (el.text or "").strip(),
                ))

        self.assertGreaterEqual(len(pills), 2, "Expected at least 2 status pills in dimension_compare")
        checked_pairs = 0
        for px1, py1, px2, py2 in pills:
            for tx, ty, fs, txt in texts:
                if txt in {"3K / 5K / 10K pack", "IT + Finance + Proc"} and (px1 - 6 <= tx <= px2 + 6) and ty > py2:
                    t_top = ty - fs * 0.90
                    gap = t_top - py2
                    self.assertGreaterEqual(gap, 8.0, f"Pill bottom {py2} too close to '{txt}' top {t_top} (gap={gap:.2f}px)")
                    checked_pairs += 1
        self.assertEqual(checked_pairs, 2)

        # Lower via presentation_canvas_svg and confirm zero crowding warnings
        _, _, receipt = lower_canvas_svg(
            {"id": "dcmp-pill", "type": "canvas_svg", "svg": svg},
            [40, 260, 1180, 380],
            {},
        )
        crowding = [w for w in receipt["text_box_warnings"] if w.get("code") == "canvas_svg_pill_text_crowding"]
        self.assertEqual(crowding, [], f"Unexpected crowding warnings: {crowding}")

    # ------------------------------------------------------------------
    # 2. Synthetic pill-to-text crowding detector + zero false positives
    # ------------------------------------------------------------------
    def test_canvas_svg_catches_synthetic_pill_text_crowding_and_avoids_false_positives(self):
        crowded_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 140">
  <rect x="20" y="10" width="90" height="22" rx="11" fill="#E6F2FB"/>
  <text x="65" y="25" font-size="12" font-weight="700" fill="#0077C8" text-anchor="middle">次月回收</text>
  <text x="20" y="43" font-size="13" fill="#111827">3K/5K/10K包</text>
</svg>"""
        _, _, res_bad = lower_canvas_svg(
            {"id": "bad-pill", "type": "canvas_svg", "svg": crowded_svg},
            [40, 100, 400, 140],
            {},
        )
        codes = [w.get("code") for w in res_bad["text_box_warnings"]]
        self.assertIn("canvas_svg_pill_text_crowding", codes)
        # Pill internal text itself must NOT be flagged
        flagged_texts = [w.get("text_excerpt") for w in res_bad["text_box_warnings"] if w.get("code") == "canvas_svg_pill_text_crowding"]
        self.assertEqual(flagged_texts, ["3K/5K/10K包"])

        clean_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 140">
  <rect x="20" y="10" width="90" height="22" rx="11" fill="#E6F2FB"/>
  <text x="65" y="25" font-size="12" font-weight="700" fill="#0077C8" text-anchor="middle">次月回收</text>
  <text x="20" y="54" font-size="13" fill="#111827">3K/5K/10K包</text>
</svg>"""
        _, _, res_ok = lower_canvas_svg(
            {"id": "ok-pill", "type": "canvas_svg", "svg": clean_svg},
            [40, 100, 400, 140],
            {},
        )
        crowding_ok = [w for w in res_ok["text_box_warnings"] if w.get("code") == "canvas_svg_pill_text_crowding"]
        self.assertEqual(crowding_ok, [])

    # ------------------------------------------------------------------
    # 3. copy_budget + audit_checklist surface crowding_flagged_pages
    # ------------------------------------------------------------------
    def test_copy_budget_and_audit_checklist_surface_crowding_flagged_pages(self):
        crowded_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 220">
  <rect x="20" y="20" width="110" height="22" rx="11" fill="#FCEAEA"/>
  <text x="75" y="35" font-size="12" font-weight="700" fill="#CB333B" text-anchor="middle">Three-Party</text>
  <text x="20" y="53" font-size="13" fill="#111827">IT + Finance + Procurement</text>
</svg>"""
        pages = [
            {
                "id": "p1-crowded",
                "kind": "layout",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "Crowded Pill Test", "takeaway": "Synthetic crowding triggers guard"},
                    {"id": "cs1", "block": "custom_svg", "svg": crowded_svg},
                    {"id": "f1", "block": "source_footer", "text": "Source: synthetic test."},
                ],
            },
            {
                "id": "p2-clean",
                "kind": "layout",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "Clean Compare Test", "takeaway": "Fixed dimension_compare passes cleanly"},
                    UI_BLOCKS["dimension_compare"]["example"],
                    {"id": "f2", "block": "source_footer", "text": "Source: synthetic test."},
                ],
            },
        ]
        doc = self._base_doc("crowding-check", pages)
        out = self.root / "crowding_built"
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertEqual(budget["crowding_flagged_pages"], ["p1-crowded"])
        p1_flags = {f["category"] for f in budget["pages"][0]["visual_flags"]}
        self.assertIn("pill_text_vertical_crowding", p1_flags)
        p2_flags = {f["category"] for f in budget["pages"][1]["visual_flags"]}
        self.assertNotIn("pill_text_vertical_crowding", p2_flags)

        build_project(doc, out, geometry_policy="computed")
        checklist = build_audit_checklist(out)
        self.assertEqual(checklist["crowding_flagged_pages"], ["p1-crowded"])

    # ------------------------------------------------------------------
    # 4. ui.form_template compiles cleanly + verbatim_exempt copy budget
    # ------------------------------------------------------------------
    def test_form_template_dual_and_single_column_compile_and_verbatim_exempt(self):
        en_single_form = {
            "id": "en-form",
            "block": "form_template",
            "form_title": "AI Points Quota Adjustment Application Form",
            "badge": "Ready for Feishu Approval",
            "columns": 1,
            "sections": [
                {
                    "title": "1. Basic Information",
                    "items": [
                        {
                            "kind": "fields",
                            "fields": [
                                {"label": "Applicant:", "value": "Name / ID / Dept", "weight": 1.5},
                                {"label": "Date:", "value": "YYYY-MM-DD", "weight": 1.0},
                            ],
                        },
                        {
                            "kind": "checkboxes",
                            "label": "Urgency:",
                            "options": [
                                {"label": "Standard (3 working days)"},
                                {"label": "Urgent (24h, R1 approval required)", "tone": "risk"},
                            ],
                        },
                    ],
                },
                {
                    "title": "2. Request Type (Single Choice)",
                    "items": [
                        {"kind": "checkboxes", "options": [{"label": "Personal Quota Increase (Doubao Work / Partner)"}]},
                        {
                            "kind": "option_bar",
                            "label": "Temp Boost:",
                            "options": [{"label": "3,000"}, {"label": "5,000"}, {"label": "10,000 pts"}],
                            "note": "Draft typo: calibrate 3K/5K/10K",
                            "note_tone": "risk",
                        },
                    ],
                },
                {
                    "title": "3. Business Justification (Required)",
                    "items": [
                        {
                            "kind": "textarea",
                            "label": "(1) Specific Use Case",
                            "placeholder": "e.g., auto-classification of support tickets, batch generation of sales visit minutes",
                            "height": 48,
                        },
                    ],
                },
                {
                    "title": "4. Approval Workflow",
                    "items": [
                        {
                            "kind": "table",
                            "headers": ["Approval Node", "Decision"],
                            "col_weights": [0.44, 0.56],
                            "rows": [
                                [
                                    {"text": "Dept Manager R2", "sub": "Urgent: escalate to R1"},
                                    {"checkboxes": [{"label": "Approve"}, {"label": "Reject"}]},
                                ],
                                [
                                    {"text": "AI Governance", "bold": True},
                                    {"checkboxes": [{"label": "Approve"}, {"label": "Adjust to ___"}, {"label": "Reject"}]},
                                ],
                            ],
                        },
                    ],
                },
            ],
            "footer_note": "Calibration pending: unify AI Colleague vs AI Employee naming and ITSM vs Feishu portal before rollout.",
        }

        pages = [
            {
                "id": "p1-cn-form",
                "kind": "layout",
                "intent": "decision",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "申请表单模板", "takeaway": "按企业审批单原样保留全部字段与签核节点"},
                    UI_BLOCKS["form_template"]["example"],
                    {"id": "f1", "block": "source_footer", "text": "来源：原稿第三部分申请表单模板。"},
                ],
            },
            {
                "id": "p2-en-form",
                "kind": "layout",
                "intent": "decision",
                "notes": "请您确认字段口径。",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "Application Form Template", "takeaway": "Reproduced verbatim in approval-form style with calibration tags"},
                    en_single_form,
                    {"id": "f2", "block": "source_footer", "text": "Source: Section 3 Application Form Template."},
                ],
            },
        ]
        doc = self._base_doc("form-template-test", pages)
        out = self.root / "form_built"
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        build_project(doc, out, geometry_policy="computed")
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        exp = ppt_runtime.export_project(out, self.root / "forms.pptx", out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["counts"]["slides"], 2)

        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertEqual(budget["crowding_flagged_pages"], [])
        self.assertEqual(budget["over_limit_pages"], [])
        # Second page exceeds 200 chars -> must be verbatim_exempt, AND notes voice_flags still caught
        p2_budget = budget["pages"][1]
        self.assertGreater(p2_budget["visible_chars"], 200)
        self.assertEqual(p2_budget["status"], "verbatim_exempt")
        self.assertTrue(p2_budget["verbatim_artifact"])
        self.assertEqual({f["category"] for f in p2_budget["notes_voice_flags"]}, {"addresses_audience"})

    # ------------------------------------------------------------------
    # 5. Visual router routes Chinese & English verbatim form intents
    # ------------------------------------------------------------------
    def test_visual_router_routes_verbatim_form_intents_cn_and_en(self):
        cn = route_visual("三、申请表单模板，可直接做成飞书审批单，需要原样照搬申请表样式")
        self.assertEqual(cn["primary_recommendation"]["target"], "ui.form_template")
        self.assertEqual(cn["primary_recommendation"]["family"], "verbatim_artifact")

        en = route_visual("Verbatim application form template for Feishu approval sign-off sheet")
        self.assertEqual(en["primary_recommendation"]["target"], "ui.form_template")
        self.assertEqual(en["primary_recommendation"]["family"], "verbatim_artifact")

    # ------------------------------------------------------------------
    # 6. ui.triage_flow compiles with kpi_strip + contiguous approver merging
    # ------------------------------------------------------------------
    def test_triage_flow_renders_under_kpi_strip_and_merges_approvers(self):
        en_triage = {
            "id": "trgf-en",
            "block": "triage_flow",
            "trigger_header": "Trigger Scenario",
            "action_header": "Quota Action & Validity",
            "approver_header": "Approval Convergence",
            "tracks": [
                {
                    "code": "A", "trigger": "One-Off Temp Activity",
                    "condition": "Special project or short-term spike",
                    "action": "3K / 5K / 10K Temp Boost Pack",
                    "boundary": "Valid current month · auto-reclaimed next month",
                    "approver": "AI Governance Group",
                    "approver_note": "Internal fast-track review",
                    "tone": "focus",
                },
                {
                    "code": "B", "trigger": "Sustained Business Growth",
                    "condition": "Usage >80% for 2 consecutive months",
                    "action": "Permanently Raise Monthly Quota",
                    "boundary": "Ongoing limit · periodic review rule TBD",
                    "approver": "AI Governance Group",
                },
                {
                    "code": "C", "trigger": "New AI Employee",
                    "condition": "New role-level automated agent",
                    "action": "Issue 5,000 pts / unit",
                    "boundary": "Business ROI justification required",
                    "approver": "AI Governance Group",
                },
                {
                    "code": "D", "trigger": "Enterprise Pool Exhausted",
                    "condition": "Tenant-wide quota pool reached cap",
                    "action": "Purchase Doubao Enterprise Pack",
                    "boundary": "Initiate procurement via account manager",
                    "approver": "IT + Finance + Procurement",
                    "approver_note": "Three-party expansion sign-off",
                    "tone": "risk",
                },
            ],
        }
        node = lower_ui_block(en_triage)
        svg = node["element"]["svg"]
        # Contiguous A/B/C share "AI Governance Group" -> merged convergence span label "A · B · C"
        self.assertIn("A · B · C", svg)
        self.assertIn("AI Governance Group", svg)
        self.assertIn("IT + Finance + Procurement", svg)

        pages = [
            {
                "id": "p1-cn-triage",
                "kind": "layout",
                "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "四类分级分流", "takeaway": "按触发情形左向右流转并收口审批"},
                    UI_BLOCKS["triage_flow"]["example"],
                    {"id": "f1", "block": "source_footer", "text": "来源：原稿第四步分级处置规则。"},
                ],
            },
            {
                "id": "p2-en-kpi-triage",
                "kind": "layout",
                "intent": "analysis",
                "padding": [40, 32, 40, 59],
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "Quota Rules & Triage", "takeaway": "Standard 1,000-pt cap routes into four tiered tracks"},
                    {
                        "id": "k2", "block": "kpi_strip", "value_size": 24,
                        "items": [
                            {"label": "Unlimited", "icon": "globe", "value": "Unlimited", "note": "Minutes · Docs · EXCOM"},
                            {"label": "Leaders & AI", "icon": "star", "value": "5,000", "unit": "pts/mo", "note": "R2/R1 · AI Employee"},
                            {"label": "Core Tools", "icon": "flame", "value": "1,000", "unit": "pts/mo", "highlight": True, "note": "Bitable · Doubao"},
                            {"label": "External", "icon": "block", "value": "Blocked", "note": "Prohibited"},
                        ],
                    },
                    en_triage,
                    {"id": "f2", "block": "source_footer", "text": "Source: Part I Quota Rules and Part II Step 4."},
                ],
            },
        ]
        doc = self._base_doc("triage-flow-test", pages)
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        out = self.root / "triage_built"
        build_project(doc, out, geometry_policy="computed")
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        exp = ppt_runtime.export_project(out, self.root / "triage.pptx", out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["counts"]["slides"], 2)

        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertEqual(budget["crowding_flagged_pages"], [])
        self.assertEqual(budget["void_flagged_pages"], [])
        self.assertEqual(budget["orthogonality_flagged_pages"], [])

    # ------------------------------------------------------------------
    # 7. Router routes CN & EN conditional triage intents to ui.triage_flow
    # ------------------------------------------------------------------
    def test_visual_router_routes_triage_intents_cn_and_en(self):
        cn = route_visual("按四类情形分级处置配额，明确触发条件、处置策略与审批层级收口")
        self.assertEqual(cn["primary_recommendation"]["target"], "ui.triage_flow")

        en = route_visual("Tiered handling and conditional triage routing rules by trigger condition and approval threshold")
        self.assertEqual(en["primary_recommendation"]["target"], "ui.triage_flow")

    # ------------------------------------------------------------------
    # 8. Matrix orthogonality guard catches compound rows & header echoes
    # ------------------------------------------------------------------
    def test_matrix_orthogonality_guard_catches_compound_and_header_echo_bugs(self):
        # Reproduces exact r4 bug (compound row '边界审批' with pipe-spliced unrelated axes)
        bad_compound_page = {
            "id": "p1-compound",
            "kind": "layout",
            "blocks": [
                {"id": "h1", "block": "slide_header", "title": "混维测试"},
                {
                    "id": "dc-bad1",
                    "block": "dimension_compare",
                    "entities": [
                        {"name": "A.一次性活动"}, {"name": "B.持续增长"},
                        {"name": "C.新增AI员工"}, {"name": "D.企业池不足"},
                    ],
                    "dimensions": [
                        {"label": "配额处置", "cells": [
                            {"text": "3K/5K/10K临时包"}, {"text": "连2月超80%永久提额"},
                            {"text": "5,000点/个核发"}, {"text": "购豆包企业用量套餐"},
                        ]},
                        {"label": "边界审批", "cells": [
                            {"text": "当月有效｜治理组"}, {"text": "长期生效｜治理组"},
                            {"text": "须附ROI｜治理组"}, {"text": "客户经理｜IT+财务+采购"},
                        ]},
                    ],
                },
                {"id": "f1", "block": "source_footer", "text": "来源：合成回归。"},
            ],
        }
        # Reproduces exact r3 bug (row '条件' echoing column entity titles)
        bad_echo_page = {
            "id": "p2-echo",
            "kind": "layout",
            "blocks": [
                {"id": "h2", "block": "slide_header", "title": "复述列头测试"},
                {
                    "id": "dc-bad2",
                    "block": "dimension_compare",
                    "entities": [
                        {"name": "A.一次性活动"}, {"name": "B.持续增长"},
                        {"name": "C.新增AI员工"}, {"name": "D.企业池不足"},
                    ],
                    "dimensions": [
                        {"label": "触发条件", "cells": [
                            {"text": "一次性临时活动"}, {"text": "连2月超80%"},
                            {"text": "新增AI员工"}, {"text": "企业额度池不足"},
                        ]},
                        {"label": "审批方", "cells": [
                            {"text": "治理组"}, {"text": "治理组"},
                            {"text": "治理组"}, {"text": "IT+财务+采购"},
                        ]},
                    ],
                },
                {"id": "f2", "block": "source_footer", "text": "来源：合成回归。"},
            ],
        }
        clean_compare_page = {
            "id": "p3-clean",
            "kind": "layout",
            "blocks": [
                {"id": "h3", "block": "slide_header", "title": "正交横评测试"},
                UI_BLOCKS["dimension_compare"]["example"],
                {"id": "f3", "block": "source_footer", "text": "来源：合成回归。"},
            ],
        }
        doc = self._base_doc("orthogonality-guard-test", [bad_compound_page, bad_echo_page, clean_compare_page])
        pre = preflight_document(doc)
        self.assertTrue(pre["valid"], [p.get("diagnostic") for p in pre["pages"]])
        budget = copy_budget(doc, layout_pages=pre["pages"])
        self.assertEqual(budget["orthogonality_flagged_pages"], ["p1-compound", "p2-echo"])
        self.assertIn("matrix_compound_dimension", {f["category"] for f in budget["pages"][0]["visual_flags"]})
        self.assertIn("matrix_row_echoes_header", {f["category"] for f in budget["pages"][1]["visual_flags"]})
        self.assertEqual(
            {f["category"] for f in budget["pages"][2]["visual_flags"]} & {"matrix_compound_dimension", "matrix_row_echoes_header"},
            set(),
        )

        out = self.root / "ortho_built"
        build_project(doc, out, geometry_policy="computed")
        checklist = build_audit_checklist(out)
        self.assertEqual(checklist["orthogonality_flagged_pages"], ["p1-compound", "p2-echo"])


if __name__ == "__main__":
    unittest.main()
