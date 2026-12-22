"""Regression tests for v0.44.0 constitutional SKILL.md, headline audit gate, multi-period table checks, and chart fixes:
- SKILL.md structured first-screen constitution (no 6 KB byte cap; structured sections + Good/Bad headline table)
- copy_budget header_chars / body_chars split + headline_flags (telegraphic & label-only headlines)
- copy_budget & doctor multi-column A->B arrow-crammed table + numeric column policy-text mix detection
- audit_checklist A3_narrative_voice.headline_reviews mandatory hard gate (coverage, rewrite->P1 linkage, anti-boilerplate)
- chart.waterfall strict option validation on bridges (rejects favorable_direction='down', honors 'lower') + uniform spaced_ticks
- chart.column-line dark charcoal dual-axis line + show_line_values option
- chart.histogram enterprise sample capacity (>200 rows, e.g. 6,221 observations)
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = ROOT / "skill-src" / "shared" / "scripts"
ENGINE_SCRIPTS = ROOT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS, ENGINE_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import presentation_chart_assets as pca  # noqa: E402
import presentation_copy_budget as pcb  # noqa: E402
from presentation_doctor import run_doctor  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


class V044HeadlineAuditTableAndChartTests(unittest.TestCase):
    def test_01_skill_md_is_structured_without_6kb_cap_and_carries_headline_constitution(self):
        htr_md = (ROOT / "skill-src/how-to-report/SKILL.md").read_text(encoding="utf-8")
        ra_md = (ROOT / "skill-src/report-audit/SKILL.md").read_text(encoding="utf-8")
        headings = [ln for ln in htr_md.splitlines() if ln.startswith("## ")]
        self.assertGreaterEqual(len(headings), 6)
        self.assertLess(max(len(ln) for ln in htr_md.splitlines()), 700)
        for token in ("第一性原则", "标题的概括能力", "标题优先权", "favorable_direction", "A→B", "Coverage^-", "76 积木", "55 弹性拓扑", "25 模板", "24 皮肤"):
            self.assertIn(token, htr_md)
        self.assertIn("headline_reviews", ra_md)
        self.assertIn("A→B", ra_md)
        self.assertLess(max(len(ln) for ln in ra_md.splitlines()), 600)

    def test_02_copy_budget_and_doctor_flag_telegraphic_headlines_and_arrow_crammed_tables(self):
        bad_doc = {
            "schema_version": "0.1", "project_id": "v044-bad", "revision": 1,
            "brief": {"audience": "IT负责人", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p_bad_hl", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "动态档位", "title": "三档管控生效，88.5% 落默认", "takeaway": "月耗 210–239 万合预判"},
                        {"id": "t1", "block": "evidence_table", "columns": ["版本", "席位", "单价(元)", "年费(万)"],
                         "rows": [
                             ["E3", "7,700→250", "1,700→2,329", "1,309→58.2"],
                             ["E1", "800→6,000", "658→793", "52.6→475.8"],
                             ["合计", "8,500→6,250", "无折扣", "1,361.6→534.0"],
                         ]},
                    ],
                },
                {
                    "id": "p_good", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "动态档位", "title": "三档管控已将月消耗稳在预判区间，88.4% 活跃用户未超默认档",
                         "takeaway": "较 9 月 449 万腰斩至 10–11 月 211–240 万，99.3% 在 3,000 点内"},
                        {"id": "t2", "block": "evidence_table", "columns": ["版本", "本年席位", "明年席位", "变动幅度"],
                         "rows": [["E3", "7,700", "250", "−96.8%"], ["E1", "800", "6,000", "+650.0%"], ["合计", "8,500", "6,250", "−26.5%"]]},
                    ],
                },
            ],
        }
        cb = pcb.copy_budget(bad_doc)
        self.assertEqual(cb["headline_flagged_pages"], ["p_bad_hl"])
        p_bad = cb["pages"][0]
        self.assertGreater(p_bad["header_chars"], 0)
        self.assertGreater(p_bad["body_chars"], 0)
        self.assertEqual(p_bad["header_chars"] + p_bad["body_chars"], p_bad["visible_chars"])
        self.assertIn("telegraphic_headline", {f["category"] for f in p_bad["headline_flags"]})
        v_cats = {f["category"] for f in p_bad["visual_flags"]}
        self.assertIn("arrow_crammed_table", v_cats)
        self.assertIn("table_numeric_col_text_mix", v_cats)
        p_good = cb["pages"][1]
        self.assertEqual(p_good["headline_flags"], [])
        self.assertEqual({f["category"] for f in p_good["visual_flags"]} & {"arrow_crammed_table", "table_numeric_col_text_mix"}, set())

        with tempfile.TemporaryDirectory() as tmp:
            ap = Path(tmp) / "author.json"
            ap.write_text(json.dumps(bad_doc, ensure_ascii=False), encoding="utf-8")
            dr = run_doctor(author_path=ap, run_preflight=False)
            codes = {d["code"] for d in (dr.get("warnings") or []) + (dr.get("blockers") or [])}
            self.assertIn("DOC_HEADLINE_TELEGRAPHIC_OR_LABEL", codes)
            self.assertIn("DOC_ARROW_CRAMMED_TABLE", codes)
            self.assertIn("DOC_TABLE_NUMERIC_COL_TEXT_MIX", codes)

    def test_03_audit_checklist_enforces_a3_headline_reviews_hard_gate(self):
        doc = {
            "schema_version": "0.1", "project_id": "v044-hl-gate", "revision": 1,
            "brief": {"audience": "IT负责人", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1", "kind": "layout", "intent": "analysis",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "预算", "title": "E3 转 E1 省 827.6 万", "takeaway": "单人增 1,526 点"},
                        {"id": "t1", "block": "evidence_table", "columns": ["版本", "席位", "单价", "年费"],
                         "rows": [["E3", "7,700→250", "1,700→2,329", "1,309→58.2"], ["E1", "800→6,000", "658→793", "52.6→475.8"], ["合计", "8,500→6,250", "无折扣", "1,361.6→534.0"]]},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / "built"
            (built / "inputs").mkdir(parents=True)
            (built / "inputs/presentation.project.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            (built / "engine-receipt.json").write_text(json.dumps({
                "project_id": "v044-hl-gate", "revision": 1, "input_sha256": "b" * 64,
                "pages": [{"id": "p1", "svg": "svg_output/01_p1.svg", "ui_blocks": {"ui.slide_header": 1, "ui.evidence_table": 1}, "chart_assets": {}, "components": {}}],
            }), encoding="utf-8")
            (built / "content-diagnostics.json").write_text(json.dumps({"pages": [{"page_id": "p1", "canvas_svgs": []}]}), encoding="utf-8")
            (built / "object-map.json").write_text(json.dumps({"pages": [{"page_id": "p1", "objects": []}]}), encoding="utf-8")
            (built / "svg_output").mkdir(parents=True, exist_ok=True)
            (built / "svg_output/01_p1.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><text>E3 转 E1</text></svg>', encoding="utf-8")
            cl = ac.build_audit_checklist(built)
            self.assertEqual(cl["headline_review_pages"], ["p1"])
            self.assertEqual(cl["pages"][0]["observed_header"]["title"], "E3 转 E1 省 827.6 万")
            # Arrow-crammed table rival hint is auto-seeded into counterfactual_rival_hints
            self.assertTrue(any("箭拼" in h["prompt"] for h in cl["pages"][0]["counterfactual_rival_hints"]))

            cl_p = built / "validation/audit-checklist.json"
            cl_p.parent.mkdir(parents=True, exist_ok=True)
            cl_p.write_text(json.dumps(cl, ensure_ascii=False, indent=2), encoding="utf-8")
            sc = ac.build_audit_scaffold(cl_p, build_dir=built)
            self.assertEqual(len(sc["objectives"]["A3_narrative_voice"]["headline_reviews"]), 1)

            # Fill valid A1-A5 except A3 headline rewrite missing P1 finding -> MUST FAIL!
            sc["auditor"]["blind_first_read"] = True
            sc["auditor"]["method"] = "独立盲读与逐页看图"
            sc["auditor"]["viewed_png_pages"] = ["p1"]
            for oid in ("A1_goal", "A2_audience", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft"):
                sc["objectives"][oid]["status"] = "pass"
                sc["objectives"][oid]["note"] = "完成审阅"
            sc["objectives"]["A5_visual_craft"]["carrier_challenges"] = [{
                "page_id": "p1", "cognitive_role": "精确核算与变动对照",
                "competing_alternatives": [{"modality": "chart", "candidate": "ui.budget_bridge", "comparison": "多步预算桥可拆解涨价对冲"}],
                "enrichment_check": "需改拆本年/明年/变动列", "verdict": "keep", "rationale": "暂留作标题测试夹具",
            }]
            sc["objectives"]["A3_narrative_voice"]["headline_reviews"] = [{
                "page_id": "p1",
                "summarization_assessment": "主标题仅贴结果数字，未点明释放预算支撑明年3k档的业务含义",
                "declarative_assessment": "副标题“单人增 1,526 点”属电报残句，缺少主语与完整陈述",
                "verdict": "rewrite",
                "suggested_rewrite": "O365 由 E3 转 E1 净省 827.6 万元，释放预算支撑明年提至 3,000 档",
            }]
            sc["gate_status"] = "pass"
            sc["notes"] = "测试标题改写未联动 P1 必须拦截"
            with self.assertRaisesRegex(ac.AuditValidationError, "headline_reviews"):
                ac.verify_audit_results(cl_p, sc, build_dir=built)

            # Link P1 finding + conditional status -> MUST PASS & expose headline_rewrite_pages!
            sc["objectives"]["A3_narrative_voice"]["status"] = "conditional"
            sc["objectives"]["A3_narrative_voice"]["findings"] = [
                {"page_id": "p1", "severity": "P1", "summary": "标题呈电报标签腔且未提炼业务含义，须按示范重写"}
            ]
            sc["gate_status"] = "conditional"
            ver = ac.verify_audit_results(cl_p, sc, build_dir=built)
            self.assertTrue(ver["valid"])
            self.assertTrue(ver["headline_reviews_verified"])
            self.assertEqual(ver["headline_rewrite_pages"][0]["page_id"], "p1")

    def test_04_waterfall_favorable_direction_validation_and_uniform_ticks(self):
        wf_data = {
            "unit": "万",
            "steps": [
                {"id": "orig", "label": "本年", "value": 1361.6, "kind": "start"},
                {"id": "save", "label": "净省", "value": -827.6, "kind": "delta"},
                {"id": "next", "label": "明年", "kind": "total"},
            ],
        }
        # Invalid favorable_direction='down' must raise TemplateInputError on waterfall bridge!
        with self.assertRaisesRegex(TemplateInputError, "favorable_direction"):
            pca.instantiate_chart_asset("chart.waterfall", copy.deepcopy(wf_data), {"favorable_direction": "down"})

        # Valid favorable_direction='lower' swaps delta colors so negative cost saving uses positive/blue, NOT red!
        from presentation_compiler import build_project
        doc = {
            "schema_version": "0.1", "project_id": "v044-wf", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "O365 年度总费桥验证", "takeaway": "净降 827.6 万元，坐标刻度均匀且色义正向"},
                    {"id": "wf", "block": "ft_chart", "asset": "chart.waterfall", "aspect_ratio": 2.6,
                     "data": copy.deepcopy(wf_data),
                     "options": {"favorable_direction": "lower", "legend_position": "none"}},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            svg = next(out_dir.rglob("*.svg")).read_text(encoding="utf-8")
        root = ET.fromstring(svg)
        fills = [n.get("fill") for n in root.iter() if n.tag.endswith("rect")]
        self.assertNotIn("#CB333B", fills, "Cost saving under favorable_direction='lower' must NOT be painted risk red")
        y_texts = []
        for t in root.iter():
            if t.tag.endswith("text") and t.get("text-anchor") == "end":
                txt = (t.text or "").strip()
                if txt.replace(".", "", 1).isdigit():
                    y_texts.append(float(txt))
        self.assertGreaterEqual(len(y_texts), 2)
        if len(y_texts) >= 3:
            diffs = [round(y_texts[i + 1] - y_texts[i], 4) for i in range(len(y_texts) - 1)]
            self.assertEqual(len(set(diffs)), 1, f"Y-axis ticks must be uniformly spaced, got {y_texts}")

    def test_05_column_line_show_line_values_and_histogram_enterprise_sample_cap(self):
        from presentation_compiler import build_project
        doc = {
            "schema_version": "0.1", "project_id": "v044-cl", "revision": 1,
            "brief": {"audience": "管理层", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [{
                "id": "p1", "kind": "layout", "intent": "analysis",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "活跃用户帕累托分档", "takeaway": "88.4% 活跃用户在默认 1,000 点档内"},
                    {"id": "cl", "block": "ft_chart", "asset": "chart.column-line", "aspect_ratio": 2.6,
                     "data": {
                         "categories": ["≤227", "228–500", "501–1k", "1k–3k"],
                         "series": [
                             {"name": "人数", "values": [4094, 754, 652, 677]},
                             {"name": "累计", "values": [65.8, 77.9, 88.4, 99.3]},
                         ],
                         "series_units": ["人", "%"],
                     },
                     "options": {"show_values": True, "show_line_values": True, "highlight_categories": ["≤227", "228–500", "501–1k"]}},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            svg = next(out_dir.rglob("*.svg")).read_text(encoding="utf-8")
        self.assertIn("65.8%", svg)
        self.assertIn("88.4%", svg)
        self.assertIn("99.3%", svg)
        # Dual-axis line uses crisp dark charcoal (#333F48) and non-highlighted bars dim to #C8D0D8
        self.assertIn('stroke="#333F48"', svg)
        self.assertIn('fill="#C8D0D8"', svg)

        # Histogram now accepts enterprise-scale 6,221 observations cleanly
        big_vals = [float(i % 4000) for i in range(6221)]
        h_el = pca.instantiate_chart_asset(
            "chart.histogram",
            {"series": [{"name": "活跃用户", "values": big_vals}]},
            {"bin_edges": [0, 227, 500, 1000, 3000, 5000], "axis_min": 0},
        )
        self.assertEqual(h_el["asset"], "chart.histogram")


if __name__ == "__main__":
    unittest.main()
