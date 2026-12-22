"""Regression tests for v0.45.0 systemic overhaul:
1. Pre-Proposal Alignment Gate, 4 report types (anti-forced-decision), L1-L4 Source Trust Registry, and 4-carrier taxonomy in SKILL.md / report-standard.md / report-audit/SKILL.md.
2. Option A narrative vs data_chrome copy budget split across copy_budget, svg_observations, and inspect_pptx_facts:
   - Pure chart axis ticks/values/units & numeric/short-header table cells are excluded from the 200-char narrative cap while total visible chars remain transparently reported.
   - Real prose walls (>200 narrative chars) are STILL hard-blocked.
3. Carrier #1 (Structured Prose & Narrative Explanation): KPI + concise explanatory prose slides built via page.blocks are NOT falsely penalized as text_wall_no_visual.
4. Router 4-carrier cross_modality_check surfaces `prose` for background/strategy/terminology intents.
5. De-HTML executive flat styling for default `ui.decision_ask` and `ui.as_is_to_be` (no nested alert icons / pill clutter, distinct 7 card styles preserved).
6. True Blind Audit (`blind_first_read_reconstruction` without proposal doc) & L1-L4 `source_trust_checks` hard gates in `audit_checklist.py`.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import pptx_copy_rules as pcr  # noqa: E402
import presentation_audience_svg as pas  # noqa: E402
import presentation_copy_budget as pcb  # noqa: E402
import presentation_ui_diagrams as pud  # noqa: E402
import presentation_ui_topologies as put  # noqa: E402
import presentation_visual_router as pvr  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
import ppt_runtime  # noqa: E402
from pptx_facts import inspect_pptx_facts  # noqa: E402


class V045SystemicOverhaulTests(unittest.TestCase):
    def test_01_constitutions_encode_pre_alignment_four_carriers_trust_tiers_and_anti_forced_decision(self):
        htr = (ROOT / "skill-src/how-to-report/SKILL.md").read_text(encoding="utf-8")
        ra = (ROOT / "skill-src/report-audit/SKILL.md").read_text(encoding="utf-8")
        std = (ROOT / "skill-src/shared/references/report-standard.md").read_text(encoding="utf-8")
        for tok in ("前置对齐简报", "Source Trust Registry", "文字说明与解释", "并非所有汇报都要", "data_chrome_chars", "去 HTML/SaaS"):
            self.assertIn(tok, htr)
        for tok in ("blind_first_read_reconstruction", "严禁接收作者《汇报方案.md》", "L1 > L2 > L3 > L4", "文字说明与解释", "非决策型汇报严禁强加"):
            self.assertIn(tok, ra)
        for tok in ("四类载体认知分工", "文字说明与解释", "L1 > L2 > L3 > L4", "data_chrome_chars", "伪决策页"):
            self.assertIn(tok, std)

    def test_02_option_a_narrative_vs_data_chrome_split_preserves_prose_gate_and_spares_chart_table_numbers(self):
        # Pure numeric / axis / short table headers are data chrome; prose sentences are narrative
        self.assertTrue(pcr.is_data_chrome_token("1361.6"))
        self.assertTrue(pcr.is_data_chrome_token("-471.6"))
        self.assertTrue(pcr.is_data_chrome_token("65.8%"))
        self.assertTrue(pcr.is_data_chrome_token("1k–3k"))
        self.assertTrue(pcr.is_data_chrome_token("点/月"))
        self.assertTrue(pcr.is_data_chrome_token("席位", in_table=True))
        self.assertTrue(pcr.is_data_chrome_token("7,700", in_table=True))
        self.assertFalse(pcr.is_data_chrome_token("按年度合同均摊，7,300 名员工人均月配额仅 227 点"))
        self.assertFalse(pcr.is_data_chrome_token("来源：表列", in_table=True))  # sentence punctuation stays narrative

        # Slide with ~145 narrative chars + ~95 chars of chart/table pure numbers -> total >200, narrative <=200 -> PASS!
        doc = {
            "schema_version": "0.1", "project_id": "v045-opt-a", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p_data", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "成本测算",
                         "title": "削减微软 E3 许可并转用 E1 预计年净省 827.6 万元，可为未来扩容提供预算空间",
                         "takeaway": "虽取消旧折扣使留存账号单价上浮 26.5 万元，整体年费仍下降 60.8%，单账号月省约 75.6 元"},
                        {"id": "t1", "block": "evidence_table",
                         "columns": ["版本", "期次", "席位", "元/年", "万元"],
                         "rows": [
                             ["E3", "本年", "7,700", "1,700", "1,309.0"],
                             ["E3", "明年", "250", "2,329", "58.2"],
                             ["E1", "本年", "800", "658", "52.6"],
                             ["E1", "明年", "6,000", "793", "475.8"],
                             ["合计", "本年", "8,500", "—", "1,361.6"],
                             ["合计", "明年", "6,250", "—", "534.0"],
                         ]},
                    ],
                },
                {
                    "id": "p_prose_over", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "超限叙事校验"},
                        {"id": "c2", "block": "callout_banner", "title": "说明", "body": "这是一段故意超长用于触发两百字叙事正网红线校验的测试文本。" * 9},
                    ],
                },
            ],
        }
        cb = pcb.copy_budget(doc)
        p_data = cb["pages"][0]
        self.assertGreater(p_data["visible_chars"], 180)
        self.assertGreater(p_data["data_chrome_chars"], 80)
        self.assertLessEqual(p_data["narrative_chars"], 160)
        self.assertFalse(p_data["exceeds_user_200_limit"])
        p_over = cb["pages"][1]
        self.assertTrue(p_over["exceeds_user_200_limit"])
        self.assertEqual(cb["exceeds_user_200_pages"], ["p_prose_over"])

        # End-to-end build + PPTX export verifies Option A across rendered SVG & exported PPTX
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "opt_a.pptx"
            single_doc = {**doc, "pages": [doc["pages"][0]]}
            build_project(single_doc, built, geometry_policy="computed", for_audience=True)
            ppt_runtime.check_project(built)
            ppt_runtime.export_project(built, pptx, built / "tokens.json")
            facts = inspect_pptx_facts(pptx, author=single_doc)
            obs = facts["pages"][0]
            self.assertGreater(obs["rendered_pptx_data_chrome_chars"], 70)
            self.assertLessEqual(obs["rendered_pptx_narrative_chars"], 200)
            self.assertFalse(obs["exceeds_user_200_limit"])
            self.assertEqual(facts["blockers"], [])

    def test_03_carrier_one_prose_explanation_with_kpi_not_flagged_as_text_wall(self):
        doc = {
            "schema_version": "0.1", "project_id": "v045-prose", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1-bg", "kind": "layout", "intent": "background",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "合同基线",
                     "title": "按年度合同均摊，7,300 名员工人均月配额仅 227 点",
                     "takeaway": "年度采购 2,000 万点（99 万元），不加管控将在下次采买前提前耗尽"},
                    {"id": "k1", "block": "kpi_strip", "items": [
                        {"label": "年度合同总量", "value": "2,000万点"},
                        {"label": "年度合同费用", "value": "99万元"},
                        {"label": "覆盖核心员工", "value": "7,300人"},
                        {"label": "均摊月配额", "value": "227点/人/月"},
                    ]},
                    {"id": "b1", "block": "callout_banner", "title": "核心管控矛盾",
                     "body": "9 月免费试用期单月消耗达 449 万点；若放任自然消耗将在续约前耗尽，若按 227 点一刀切限额又会阻断日常办公体验。"},
                ],
            }],
        }
        cb = pcb.copy_budget(doc)
        v_cats = {f["category"] for f in cb["pages"][0]["visual_flags"]}
        self.assertNotIn("text_wall_no_visual", v_cats)
        self.assertFalse(cb["pages"][0]["exceeds_user_200_limit"])

        routed = pvr.route_visual("交代飞书AI年度合同背景基线与为什么采用动态管控策略说明")
        cm = routed["cross_modality_check"]
        self.assertIn("文字说明", cm["principle"])
        self.assertIn("prose", cm["rival_by_modality"])

    def test_04_de_html_executive_decision_ask_and_as_is_to_be_are_flat_and_clean(self):
        colors = pud.diagram_colors(None)
        da_spec = {
            "decisions": [{
                "topic": "批准明年预算安排",
                "options": ["方案 A：维持原额度", "方案 B：适度扩容"],
                "recommendation": "建议采用方案 B",
                "impact": "若延期决策将错过续约窗口",
                "owner": "IT 与财务",
                "deadline": "明年 5 月",
            }],
        }
        da_svg, _, _ = put.decision_ask_svg(da_spec, colors)
        # No fragmented SaaS pill boxes (`hbg`, `hddlb`) or alert triangle icon in default editorial mode
        self.assertNotIn('id="da-hbg"', da_svg)
        self.assertNotIn('id="da-hddlb"', da_svg)
        self.assertIn("P0 · 首要拍板", da_svg)
        self.assertIn("不决后果 / 阻塞影响", da_svg)

        ab_spec = {
            "as_is": {"title": "现状基线", "metric": "1,000 点", "points": ["默认档覆盖 88.4% 活跃用户"]},
            "to_be": {"title": "扩容预案", "metric": "3,000 点", "points": ["覆盖 99.3% 活跃用户"]},
            "assumptions": {"actions": ["削减冗余 E3 许可"], "premises": ["预算腾挪获批"]},
        }
        ab_svg, _, _ = put.as_is_to_be_svg(ab_spec, colors)
        # Clean top accent bar + open typography instead of rounded nested bullet boxes (`rx="4"`)
        self.assertNotIn('rx="6"', ab_svg)

    def test_05_audit_blind_storyline_and_source_trust_gates_reject_contamination_and_unflagged_l3(self):
        doc = {
            "schema_version": "0.1", "project_id": "v045-audit", "revision": 1,
            "brief": {"audience": "IT负责人", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "background",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "合同均摊人均月配额仅 227 点", "takeaway": "2,000 万点覆盖 7,300 名员工"},
                    {"id": "k1", "block": "kpi_strip", "items": [{"label": "总量", "value": "2,000万点"}]},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            (built / "inputs").mkdir(parents=True)
            (built / "inputs/presentation.project.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            (built / "engine-receipt.json").write_text(json.dumps({
                "project_id": "v045-audit", "revision": 1, "input_sha256": "c" * 64,
                "pages": [{"id": "p1", "svg": "svg_output/01_p1.svg", "ui_blocks": {"ui.slide_header": 1, "ui.kpi_strip": 1}, "chart_assets": {}, "components": {}}],
            }), encoding="utf-8")
            (built / "content-diagnostics.json").write_text(json.dumps({"pages": [{"page_id": "p1", "canvas_svgs": []}]}), encoding="utf-8")
            (built / "object-map.json").write_text(json.dumps({"pages": [{"page_id": "p1", "objects": []}]}), encoding="utf-8")
            (built / "svg_output").mkdir(parents=True, exist_ok=True)
            (built / "svg_output/01_p1.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><text>227</text></svg>', encoding="utf-8")
            cl = ac.build_audit_checklist(built)
            cl_p = built / "validation/audit-checklist.json"
            cl_p.parent.mkdir(parents=True, exist_ok=True)
            cl_p.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            sc = ac.build_audit_scaffold(cl_p, build_dir=built, include_blind_storyline=True)
            self.assertIn("blind_first_read_reconstruction", sc)
            self.assertIn("source_trust_checks", sc)

            sc["auditor"]["blind_first_read"] = True
            sc["auditor"]["method"] = "独立干净上下文真盲读（未看汇报方案.md）与逐页PNG目检"
            sc["auditor"]["viewed_png_pages"] = ["p1"]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                sc["objectives"][oid]["status"] = "pass"
                sc["objectives"][oid]["note"] = "审阅通过"
            sc["objectives"]["A3_narrative_voice"]["headline_reviews"] = [{
                "page_id": "p1", "summarization_assessment": "主副标题准确提炼了合同总量与人均基线判断",
                "declarative_assessment": "完整自然中文陈述句，无电报体", "verdict": "pass", "suggested_rewrite": None,
            }]
            sc["objectives"]["A5_visual_craft"]["carrier_challenges"] = [{
                "page_id": "p1", "cognitive_role": "背景基线说明(prose)",
                "competing_alternatives": [{"modality": "prose", "candidate": "kpi_strip+结构化文字说明", "comparison": "优于带依据列的核算表"}],
                "enrichment_check": "大数清晰、版面干净", "verdict": "keep", "rationale": "背景页采用KPI加简洁说明最直觉",
            }]
            sc["gate_status"] = "pass"
            sc["notes"] = "测试真盲读与来源权威分级门禁"

            # 1) Unedited TODO in blind_first_read_reconstruction MUST raise!
            with self.assertRaisesRegex(ac.AuditValidationError, "placeholder"):
                ac.verify_audit_results(cl_p, sc, build_dir=built)

            # 2) Contaminated blind read (without_proposal_doc=False) prevents delivery_approved=True!
            sc["blind_first_read_reconstruction"] = {
                "without_proposal_doc": False,
                "reconstructed_storyline": "本页交代了飞书AI点数年度合同总额与7300名员工均摊基线。",
                "inferred_report_goal": "策略说明型汇报：让管理层快速理解合同基线与管控必要性。",
                "jargon_or_logic_friction": [],
            }
            sc["source_trust_checks"] = {
                "sources_graded": [{"source": "Feishu AI Pts Calculation v1.1.pptx", "tier": "L1", "note": "官方算表真源"}],
                "l3_unverified_derivation_found": False,
            }
            ver_contam = ac.verify_audit_results(cl_p, sc, build_dir=built)
            self.assertFalse(ver_contam["blind_storyline_verified"])
            self.assertFalse(ver_contam["status_stages"]["delivery_approved"])
            self.assertTrue(any("contaminated" in g for g in ver_contam["evidence_gaps"]))

            # 3) Unflagged L3 unverified derivation MUST raise if A4 lacks P0/P1 finding!
            sc["blind_first_read_reconstruction"]["without_proposal_doc"] = True
            sc["source_trust_checks"]["l3_unverified_derivation_found"] = True
            with self.assertRaisesRegex(ac.AuditValidationError, "l3_unverified_derivation_found"):
                ac.verify_audit_results(cl_p, sc, build_dir=built)

            # 4) Clean blind read + clean L1 source trust -> FULL PASS!
            sc["source_trust_checks"]["l3_unverified_derivation_found"] = False
            ver_ok = ac.verify_audit_results(cl_p, sc, build_dir=built)
            self.assertTrue(ver_ok["valid"])
            self.assertTrue(ver_ok["blind_storyline_verified"])
            self.assertTrue(ver_ok["source_trust_verified"])
            self.assertTrue(ver_ok["status_stages"]["delivery_approved"])

    def test_06_chart_risk_tone_and_column_line_narrow_bar_halo(self):
        doc = {
            "schema_version": "0.1", "project_id": "v045-chart-fixes", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p_risk", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "风险柱色义校验"},
                        {
                            "id": "ch_risk", "block": "ft_chart", "asset": "chart.bar", "aspect_ratio": 2.2,
                            "data": {"categories": ["9月试用", "合同月池"], "series": [{"name": "万点", "values": [449.4, 166.7]}]},
                            "options": {"show_values": True, "legend_position": "none", "favorable_direction": "lower",
                                        "highlight_categories": ["9月试用"], "highlight_tone": "risk"},
                        },
                    ],
                },
                {
                    "id": "p_combo", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "title": "窄柱折线标签防裁切校验"},
                        {
                            "id": "sp_combo", "block": "split", "left_ratio": 0.55,
                            "items": [
                                {
                                    "id": "ch_combo", "block": "ft_chart", "asset": "chart.column-line", "aspect_ratio": 2.45,
                                    "data": {
                                        "categories": ["≤227", "228–500", "501–1k", "1k–3k", "3k–5k", ">5k"],
                                        "series": [
                                            {"name": "人数", "values": [4094, 754, 652, 677, 38, 6]},
                                            {"name": "累计", "values": [65.8, 77.9, 88.4, 99.3, 99.9, 100.0]},
                                        ],
                                        "series_units": ["人", "%"],
                                    },
                                    "options": {"show_values": True, "show_line_values": True, "highlight_categories": ["≤227", "228–500", "501–1k"]},
                                },
                                {
                                    "id": "note_combo", "block": "callout_banner", "label": "说明", "text": "占位辅栏。",
                                },
                            ],
                        },
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            build_project(doc, built, geometry_policy="computed", for_audience=True)
            risk_svg = (built / "svg_output/01_p_risk.svg").read_text(encoding="utf-8")
            # Highlight tone "risk" MUST stay danger red (#CB333B) even when favorable_direction="lower"
            self.assertIn('fill="#CB333B"', risk_svg)
            self.assertNotIn('fill="#0077C8"', risk_svg)
            combo_svg = (built / "svg_output/02_p_combo.svg").read_text(encoding="utf-8")
            # Narrow dark bar "65.8%" must NOT render unbacked white ink spilling outside the bar; uses white pill + dark ink
            root = ET.fromstring(combo_svg)
            lbl_658 = [el for el in root.iter() if el.tag.endswith("text") and (el.text or "").strip() == "65.8%"]
            self.assertEqual(len(lbl_658), 1)
            self.assertNotEqual((lbl_658[0].get("fill") or "").upper(), "#FFFFFF")
            self.assertIn('stroke="#E2E8F0"', combo_svg)

    def test_07_report_14pt_auto_default_rich_text_and_paragraphs(self):
        # Without explicit brief.design_profile, for_audience=True MUST auto-default to report-14pt
        # (14pt body, 14pt bold bodyStrong, 11.2pt bold labelStrong, >=14pt bold takeaway, rich-text runs, and paragraph_gap)
        doc = {
            "schema_version": "0.1", "project_id": "v045-typo", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "summary",
                "blocks": [
                    {
                        "id": "h1", "block": "slide_header", "kicker": "01 基线",
                        "title": "年度合同均摊仅 227 点",
                        "takeaway": "9 月免费试用月耗已达合同月池 2.7 倍",
                        "takeaway_highlight": "合同月池 2.7 倍",
                        "takeaway_highlight_color": "danger",
                    },
                    {
                        "id": "k1", "block": "kpi_strip",
                        "items": [{"label": "人均月配", "value": "227", "unit": "点", "delta": "11.2元/月", "highlight": True}],
                    },
                    {
                        "id": "c1", "block": "callout_banner", "label": "管控两难",
                        "runs": [
                            {"text": "第一段：按 9 月速率 "},
                            {"text": "不足 5 个月耗尽", "weight": 700, "color": "danger"},
                            {"text": "。\n第二段：一刀切卡在 227 点会阻断正常办公。"},
                        ],
                        "accent_color": "danger",
                    },
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "typo.pptx"
            build_project(doc, built, geometry_policy="computed", for_audience=True)
            ppt_runtime.check_project(built)
            ppt_runtime.export_project(built, pptx, built / "tokens.json")
            svg_text = (built / "svg_output/01_p1.svg").read_text(encoding="utf-8")
            # Auto-bound report-14pt -> body=18.6667px (14pt), auto paragraph_gap=8 on multi-paragraph callout
            self.assertIn('data-paragraph-space-before="8"', svg_text)
            diag = json.loads((built / "content-diagnostics.json").read_text(encoding="utf-8"))
            page_diag = diag["pages"][0]
            warn_codes = {w["code"] for w in page_diag.get("warnings", [])}
            self.assertNotIn("silent_role_fallback", warn_codes)
            self.assertNotIn("body_font_size_off_spec", warn_codes)
            self.assertNotIn("takeaway_smaller_than_body", warn_codes)
            # Verify actual PPTX XML font sizes & bold weights (matched by text content across slide shapes)
            import zipfile
            ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main", "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
            with zipfile.ZipFile(pptx) as zf:
                s1 = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            shapes_runs = []
            for sp in s1.findall(".//p:sp", ns):
                runs = []
                for r in sp.findall(".//a:r", ns):
                    t = (r.find("a:t", ns).text if r.find("a:t", ns) is not None else "") or ""
                    rpr = r.find("a:rPr", ns)
                    sz = int(rpr.get("sz")) / 100.0 if (rpr is not None and rpr.get("sz")) else None
                    b = rpr.get("b") if rpr is not None else None
                    runs.append((t, sz, b))
                if runs:
                    full_txt = "".join(x[0] for x in runs)
                    shapes_runs.append((full_txt, runs))
            def find_runs(sub):
                for ft, rs in shapes_runs:
                    if sub in ft:
                        return rs
                raise AssertionError(f"text {sub!r} not found in PPTX shapes: {[x[0] for x in shapes_runs]}")
            # Body = 14.0pt + rich-text bold run preserved; bodyStrong label = 14.0pt BOLD; kpi labelStrong = 11.2pt BOLD
            body_rs = find_runs("不足 5 个月耗尽")
            self.assertAlmostEqual(body_rs[0][1], 14.0, places=1)
            self.assertTrue(any("不足 5 个月耗尽" in t and b == "1" for t, _, b in body_rs))
            lbl_rs = find_runs("管控两难")
            self.assertAlmostEqual(lbl_rs[0][1], 14.0, places=1)
            self.assertEqual(lbl_rs[0][2], "1")
            kpi_lbl_rs = find_runs("人均月配")
            self.assertAlmostEqual(kpi_lbl_rs[0][1], 11.2, places=1)
            self.assertEqual(kpi_lbl_rs[0][2], "1")
            # Verify shorthand string brief.design_profile = "report-14pt" works directly
            from presentation_library import resolve_profile_tokens, profile_path
            self.assertEqual(resolve_profile_tokens({"brief": {"design_profile": "report-14pt"}}), profile_path("report-14pt"))

    def test_08_audit_blocks_strawman_table_challenge_without_chart_rival(self):
        # Even when a Backup page pairs waterfall + evidence_table, audit verify MUST reject
        # carrier_challenges that dodge the table with only prose/diagram strawmen (no modality='chart' rival).
        doc = {
            "schema_version": "0.1", "project_id": "v045-anti-strawman", "revision": 1,
            "brief": {"audience": "IT负责人", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "b1", "kind": "layout", "section": "backup", "intent": "appendix",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "削减 E3 许可可年净省 827.6 万元", "takeaway": "净降 60.8%"},
                    {"id": "t1", "block": "evidence_table", "columns": ["版本", "期次", "席位"], "rows": [["E3", "本年", "7700"], ["E3", "明年", "250"]]},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            (built / "inputs").mkdir(parents=True)
            (built / "inputs/presentation.project.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            (built / "engine-receipt.json").write_text(json.dumps({
                "project_id": "v045-anti-strawman", "revision": 1, "input_sha256": "d" * 64,
                "pages": [{"id": "b1", "svg": "svg_output/01_b1.svg",
                           "ui_blocks": {"ui.slide_header": 1, "ui.evidence_table": 1, "ui.ft_chart": 1},
                           "chart_assets": {"chart.waterfall": 1}, "components": {}}],
            }), encoding="utf-8")
            (built / "content-diagnostics.json").write_text(json.dumps({"pages": [{"page_id": "b1", "canvas_svgs": []}]}), encoding="utf-8")
            (built / "object-map.json").write_text(json.dumps({"pages": [{"page_id": "b1", "objects": []}]}), encoding="utf-8")
            (built / "svg_output").mkdir(parents=True, exist_ok=True)
            (built / "svg_output/01_b1.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><text>827.6</text></svg>', encoding="utf-8")
            cl = ac.build_audit_checklist(built)
            cl_p = built / "validation/audit-checklist.json"
            cl_p.parent.mkdir(parents=True, exist_ok=True)
            cl_p.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            sc = ac.build_audit_scaffold(cl_p, build_dir=built, include_blind_storyline=True)
            sc["auditor"]["blind_first_read"] = True
            sc["auditor"]["method"] = "独立真盲读"
            sc["auditor"]["viewed_png_pages"] = ["b1"]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                sc["objectives"][oid]["status"] = "pass"
                sc["objectives"][oid]["note"] = "审阅通过"
            sc["objectives"]["A3_narrative_voice"]["headline_reviews"] = [{
                "page_id": "b1", "summarization_assessment": "准确概括了净省结果与触发条件",
                "declarative_assessment": "完整自然中文陈述句", "verdict": "pass", "suggested_rewrite": None,
            }]
            sc["blind_first_read_reconstruction"] = {
                "without_proposal_doc": True,
                "reconstructed_storyline": "本页交代削减微软 E3 许可释放预算的前瞻预案。",
                "inferred_report_goal": "策略说明加前瞻预算备查预案，不要求现场拍板。",
                "jargon_or_logic_friction": [],
            }
            sc["source_trust_checks"] = {
                "sources_graded": [{"source": "O365.xlsx", "tier": "L1", "note": "权威真源"}],
                "l3_unverified_derivation_found": False,
            }
            sc["objectives"]["A8_cognitive_translation"] = {
                "status": "pass", "findings": [], "note": "保真",
                "page_checks": [{"page_id": "b1", "preserved": ["7700->250"], "simplified": [], "omitted": [], "critical_distortion": False}],
            }
            sc["gate_status"] = "pass"
            sc["notes"] = "防稻草人单测"
            # 1) Only prose + diagram strawmen (NO chart rival for evidence_table) MUST be rejected!
            sc["objectives"]["A5_visual_craft"]["carrier_challenges"] = [{
                "page_id": "b1", "cognitive_role": "核数表+瀑布图",
                "competing_alternatives": [
                    {"modality": "prose", "candidate": "纯文字摘要", "comparison": "纯文字丢失明细"},
                    {"modality": "diagram", "candidate": "ui.as_is_to_be", "comparison": "定性框图不能量化"},
                ],
                "enrichment_check": "版面干净无遮挡", "verdict": "keep", "rationale": "保留当前核数明细表",
            }]
            with self.assertRaisesRegex(ac.AuditValidationError, "modality='chart'"):
                ac.verify_audit_results(cl_p, sc, build_dir=built)
            # 2) Adding genuine chart.sankey rival satisfies the gate!
            sc["objectives"]["A5_visual_craft"]["carrier_challenges"][0]["competing_alternatives"].append({
                "modality": "chart", "candidate": "chart.sankey（席位流转桑基图）",
                "comparison": "席位守恒流转用桑基图更直观，但需核查单价落位方式",
            })
            ver = ac.verify_audit_results(cl_p, sc, build_dir=built)
            self.assertTrue(ver["valid"])
            self.assertTrue(ver["carrier_challenges_verified"])

    def test_09_split_honors_left_ratio_shorthand(self):
        import presentation_ui_blocks as pub
        node = {
            "id": "sp-asym",
            "block": "split",
            "left_ratio": 0.62,
            "items": [
                {"id": "c1", "block": "callout_banner", "label": "Left", "text": "主区说明"},
                {"id": "c2", "block": "callout_banner", "label": "Right", "text": "辅区说明"},
            ],
        }
        lowered = pub.lower_ui_block(node, tokens=None, slot_width=1180)
        self.assertEqual(lowered.get("columns"), [{"fr": 0.62}, {"fr": 0.38}])

    def test_10_sankey_narrow_english_places_outside_two_line_and_skips_1to1_clutter(self):
        import xml.etree.ElementTree as ET
        import presentation_chart_assets as charts
        from presentation_document import resolve_text, resolve_value
        from presentation_layout import lower_layout_page
        from presentation_library import apply_language_typography, profile_path
        from presentation_svg import SceneRenderer
        from report_ppt import DEFAULT_TEMPLATE, load_template

        _, _, base_tokens = load_template(DEFAULT_TEMPLATE, profile_path("report-14pt"))
        en_tokens = apply_language_typography(base_tokens, {"language": "en-US"})
        self.assertEqual(en_tokens["language"], "en-US")
        self.assertEqual(en_tokens["font"]["families"]["body"], "Arial")
        self.assertEqual(en_tokens["font"]["families"]["title"], "Arial")

        data = {
            "stage_labels": ["FY26/27", "FY27/28"],
            "nodes": [
                {"id": "cur_e3", "label": "E3", "stage": 0, "tone": "neutral"},
                {"id": "cur_e1", "label": "E1", "stage": 0, "tone": "muted"},
                {"id": "nxt_e1", "label": "Next E1", "stage": 1, "tone": "primary"},
                {"id": "cut", "label": "Removed", "stage": 1, "tone": "muted"},
                {"id": "nxt_e3", "label": "Kept E3", "stage": 1, "tone": "neutral"},
            ],
            "links": [
                {"source": "cur_e3", "target": "nxt_e1", "value": 5200, "tone": "primary"},
                {"source": "cur_e3", "target": "cut", "value": 2250, "tone": "muted"},
                {"source": "cur_e3", "target": "nxt_e3", "value": 250, "tone": "neutral"},
                {"source": "cur_e1", "target": "nxt_e1", "value": 800, "tone": "muted"},
            ],
        }
        story = charts.chart_story("sankey", data, {"title": "Seat Flow (8,500 Total)", "color_mode": "semantic"})
        # Simulate a compact 460x300 right-column Sankey slot
        story["pages"][0]["layout"]["padding"] = [410, 40, 410, 40]
        story["pages"][0]["layout"]["children"][1]["height"] = 300
        scene, _ = lower_layout_page(story["pages"][0], {}, (1280, 720), en_tokens)
        svg, _, _ = SceneRenderer(scene, en_tokens, None, resolve_text, resolve_value, {}).render()
        root = ET.fromstring(svg)
        svg_ns = "{http://www.w3.org/2000/svg}"
        texts = [t.text or "" for t in root.iter(svg_ns + "text")]
        # Thousands comma preserved even without unit, and 2-line stacked labels placed outside
        self.assertIn("7,700", texts)
        self.assertIn("6,000", texts)
        self.assertIn("5,200", texts)
        self.assertIn("Removed", texts)
        self.assertNotIn("Removed (2250)", texts)
        # Redundant 1:1 link stickers (2,250 / 250 / 800) only appear ONCE (on their node), NOT duplicated on links!
        self.assertEqual(texts.count("2,250"), 1)
        self.assertEqual(texts.count("250"), 1)
        self.assertEqual(texts.count("800"), 1)
        # All Sankey texts use Arial (not Microsoft YaHei) on en-US deck
        self.assertTrue(all(t.get("font-family") == "Arial" for t in root.iter(svg_ns + "text") if t.get("font-family")))


if __name__ == "__main__":
    unittest.main()
