"""Comprehensive regression & contract tests for v0.42.0 holistic HTR optimization:
- Batch 1: top-left default _apply_focus_role, narrow evidence_table+notes stacking,
  medium-wide status_track 0-px edge overflow, kpi_strip tone='risk', nested stack focus padding.
- Batch 2: max_tail hard gate, horizontal-band focal recognition (band_focal_adjusted) in inverted-T,
  wide-band 3-item candidate generation, secondary small-chart -> table downgrade & doctor void checks.
- κ-Curves (Yan et al. SIGGRAPH 2017): exact waypoint interpolation at local max curvature,
  lossless cubic Bezier degree elevation, closed/open loops, and milestone_wave curve_mode='kappa'.
- Scene-adaptive brief.custom_skin: validation, WCAG contrast auto-guard, Theme Pack lock precedence,
  thin 0.5pt financial table rules & prominent chart inheritance across full preflight/build.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED = ROOT / "skill-src" / "shared" / "scripts"
for _p in (str(SCRIPTS), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import presentation_auto_layout as solver
import presentation_curve_fit as pcf
import presentation_doctor as doctor
import presentation_multi_visual as mv
import presentation_preflight as preflight
import presentation_ui_blocks as ui_blocks
import presentation_ui_diagrams as ui_diagrams
import presentation_ui_styles as ui_styles
from presentation_compiler import build_project


def _make_doc(blocks, *, brief_extra=None, pid="p1"):
    brief = {"audience": "投委会", "purpose": "audience_report", "palette_id": "classic"}
    if brief_extra:
        brief.update(brief_extra)
    return {
        "schema_version": "0.1",
        "project_id": "v042-holistic",
        "revision": 1,
        "brief": brief,
        "sources": [{"id": "s1", "title": "合成核验台账"}],
        "facts": {},
        "pages": [
            {
                "id": pid,
                "kind": "layout",
                "intent": "analysis",
                "blocks": [
                    {"id": f"{pid}-hdr", "block": "slide_header", "title": "核心经营复盘", "takeaway": "重点关注华东缺口与关键节点安排"},
                    *blocks,
                    {"id": f"{pid}-foot", "block": "source_footer", "text": "来源：合成核验台账"},
                ],
            }
        ],
    }


class Batch1EngineAlignmentTests(unittest.TestCase):
    def test_focus_role_defaults_to_top_left_start_not_center(self):
        tbl = {
            "id": "ctx-tbl",
            "block": "evidence_table",
            "focus_role": "context",
            "focus_tag": "辅助明细",
            "heading": "偏差收口台账",
            "columns": ["大区", "缺口"],
            "rows": [["华东", "-92"], ["华中", "-8"]],
        }
        lowered = ui_blocks.lower_ui_block(tbl, slot_width=400.0, slot_height=460.0)
        body_col = next(c for c in lowered["children"] if c.get("type") == "column")
        self.assertEqual(body_col["justify"], "start")
        # Explicit opt-in center still works
        tbl_c = {**tbl, "justify": "center"}
        lowered_c = ui_blocks.lower_ui_block(tbl_c, slot_width=400.0, slot_height=460.0)
        body_col_c = next(c for c in lowered_c["children"] if c.get("type") == "column")
        self.assertEqual(body_col_c["justify"], "center")

    def test_narrow_evidence_table_with_multiline_notes_stacks_below(self):
        tbl = {
            "id": "narrow-tbl",
            "block": "evidence_table",
            "heading": "偏差归因与收口",
            "columns": ["大区", "缺口", "主因"],
            "rows": [["华东", "-92", "口径未定"], ["华中", "-8", "联调待核"], ["华北", "-4", "正常尾项"]],
            "notes": [{"label": "结论", "text": "仅华东需管理层拍板口径，其余按既定计划收口。"}],
        }
        # In a 390px narrow side column, auto-stack notes below the table (column, not side grid)
        narrow = ui_blocks.lower_ui_block(tbl, slot_width=390.0, slot_height=460.0)
        body_narrow = narrow["children"][1]
        self.assertEqual(body_narrow["type"], "column")
        # In a wide 900px column, keep classic side-by-side grid
        wide = ui_blocks.lower_ui_block(tbl, slot_width=900.0, slot_height=460.0)
        body_wide = wide["children"][1]
        self.assertEqual(body_wide["type"], "grid")

    def test_status_track_medium_wide_zero_left_or_right_overflow(self):
        spec = {
            "canvas_width": 640,
            "items": [
                {"label": "编码规范冻结确认", "status": "done"},
                {"label": "主库建模完成", "status": "done"},
                {"label": "华中数据核对", "status": "active", "note": "80%"},
                {"label": "华东客户去重阻断", "status": "risk", "note": "滞后9天"},
            ],
        }
        colors = ui_blocks._diagram_colors_for(None)
        markup, width, _ = ui_diagrams.status_track_svg(spec, colors, where="st_test")
        root = ET.fromstring(markup)
        measure = ui_diagrams._track_measure(colors.get("font"))
        for el in root.iter():
            if el.tag.endswith("text"):
                x = float(el.attrib.get("x", "0"))
                fs = float(el.attrib.get("font-size", "16"))
                bold = el.attrib.get("font-weight") in {"700", "bold"}
                anchor = el.attrib.get("text-anchor", "start")
                w_txt = max(measure(el.text or "", fs, bold), ui_diagrams.text_width(el.text or "", fs, bold))
                left_x = x - w_txt / 2.0 if anchor == "middle" else (x - w_txt if anchor == "end" else x)
                right_x = x + w_txt / 2.0 if anchor == "middle" else (x if anchor == "end" else x + w_txt)
                self.assertGreaterEqual(left_x, -0.5, f"Left overflow for {el.text!r}: {left_x}")
                self.assertLessEqual(right_x, width + 0.5, f"Right overflow for {el.text!r}: {right_x} > {width}")

    def test_kpi_strip_honors_tone_risk_and_positive(self):
        spec = {
            "id": "kpi",
            "block": "kpi_strip",
            "items": [
                {"label": "已完成", "value": "5/6", "tone": "positive"},
                {"label": "华东延期", "value": "9天", "tone": "risk", "delta": "阻断割接"},
                {"label": "总样本", "value": "120", "tone": "neutral"},
            ],
        }
        lowered = ui_blocks.lower_ui_block(spec)
        cards = lowered["children"]
        # Risk card must carry danger rule + danger value + danger delta
        self.assertEqual(cards[1]["surface"]["accent"]["color"], "danger")
        val_leaf = cards[1]["children"][1]
        self.assertEqual(val_leaf["element"]["style"]["color"], "danger")
        delta_leaf = cards[1]["children"][2]
        self.assertEqual(delta_leaf["element"]["style"]["color"], "danger")
        # Positive card carries positive semantic color
        self.assertEqual(cards[0]["surface"]["accent"]["color"], "positive")

    def test_nested_stack_inside_split_does_not_double_subtract_focus_padding(self):
        nested = {
            "id": "sp",
            "block": "split",
            "ratios": [65, 35],
            "items": [
                {"id": "left-c", "block": "callout_banner", "label": "主区", "text": "核心结论"},
                {
                    "id": "right-stack",
                    "block": "stack",
                    "focus_role": "context",
                    "focus_tag": "右侧堆叠",
                    "items": [
                        {"id": "r1", "block": "callout_banner", "label": "要点一", "text": "辅助说明一"},
                        {"id": "r2", "block": "callout_banner", "label": "要点二", "text": "辅助说明二"},
                    ],
                },
            ],
        }
        # Capture exact slot_height passed into _stack_slots: must stay 460 (not 460 - 52!)
        captured = []
        orig = ui_blocks._stack_slots

        def spy(node, sw, sh, scope):
            captured.append(sh)
            return orig(node, sw, sh, scope)

        ui_blocks._stack_slots = spy
        try:
            ui_blocks.lower_ui_block(nested, slot_width=1180.0, slot_height=460.0)
        finally:
            ui_blocks._stack_slots = orig
        self.assertEqual(captured, [460.0])


class Batch2NarrativeLayoutAndVoidGovernanceTests(unittest.TestCase):
    def test_three_item_wide_timeline_uses_inverted_t_with_band_focal_recognition(self):
        doc = _make_doc([
            {
                "id": "tri",
                "block": "auto_layout",
                "relation": "overview_detail",
                "items": [
                    {
                        "id": "tbl",
                        "block": "evidence_table",
                        "focus_role": "context",
                        "heading": "甲区台账",
                        "columns": ["批次", "件数"],
                        "rows": [["第1批", "46"], ["第2批", "61"], ["第3批", "32"]],
                    },
                    {
                        "id": "tbl2",
                        "block": "evidence_table",
                        "focus_role": "context",
                        "heading": "乙区台账",
                        "columns": ["批次", "件数"],
                        "rows": [["第1批", "38"], ["第2批", "54"], ["第3批", "29"]],
                    },
                    {
                        "id": "tl",
                        "block": "interval_timeline",
                        "focus_role": "focal",
                        "spacing": "equal",
                        "events": [
                            {"date": "周四", "label": "确定合并规则", "owner": "赞助人", "tone": "focus"},
                            {"date": "周五", "label": "提交例外清单", "owner": "销售大区"},
                            {"date": "下周三", "label": "执行割接", "owner": "项目组"},
                        ],
                    },
                ],
            }
        ])
        author, report = solver.solve_auto_layout(doc)
        self.assertTrue(report["valid"])
        plan = report["pages"][0]
        # Inverted-T puts the wide timeline full-width across the bottom instead of cramping 3 columns!
        self.assertEqual(plan["choice"]["topology"], "inverted_t")
        self.assertLess(plan["metrics"]["tail"], 0.30)
        self.assertTrue(preflight.preflight_document(author)["valid"])

    def test_max_tail_hard_gate_validation_and_rejection(self):
        group = {
            "id": "g",
            "block": "auto_layout",
            "relation": "parallel_compare",
            "quality_gates": {"max_tail": 0.25},
            "items": [
                {"id": "a", "block": "callout_banner", "label": "甲", "text": "A"},
                {"id": "b", "block": "callout_banner", "label": "乙", "text": "B"},
            ],
        }
        checks = []
        viols = mv.evaluate_quality_gates(
            group,
            {"item_shares": {"a": 0.5, "b": 0.5}, "unused_inner": [0.0, 0.0], "tail": 0.42},
            checks=checks,
        )
        self.assertTrue(any(code == "bottom_void_excess" for code, _, _ in viols))
        self.assertTrue(any(c["gate"] == "max_tail" and c["status"] == "rejected" for c in checks))

    def test_doctor_flags_excessive_bottom_void_and_narrow_small_secondary_chart(self):
        doc = _make_doc([
            {
                "id": "sp",
                "block": "split",
                "ratios": [1, 1, 1],
                "items": [
                    {
                        "id": "tbl",
                        "block": "evidence_table",
                        "focus_role": "context",
                        "heading": "台账",
                        "columns": ["批", "数"],
                        "rows": [["1", "46"], ["2", "61"]],
                    },
                    {
                        "id": "small-ch",
                        "block": "ft_chart",
                        "focus_role": "context",
                        "asset": "chart.bar",
                        "data": {"categories": ["A", "B", "C"], "series": [{"name": "值", "values": [20, 40, 50]}]},
                    },
                    {
                        "id": "tl",
                        "block": "interval_timeline",
                        "focus_role": "focal",
                        "spacing": "equal",
                        "events": [
                            {"date": "D1", "label": "定规则"},
                            {"date": "D2", "label": "报清单"},
                            {"date": "D3", "label": "做割接"},
                        ],
                    },
                ],
            }
        ])
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "author.json"
            ap.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            rep = doctor.run_doctor(work_dir=Path(td))
            codes = {f["code"] for f in (rep.get("blockers") or []) + (rep.get("warnings") or []) + (rep.get("info") or [])}
            self.assertIn("DOC_EXCESSIVE_BOTTOM_VOID", codes)
            self.assertIn("DOC_SECONDARY_CHART_DOWNGRADE_TABLE", codes)

    def test_doctor_status_track_reads_slide_header_in_page_blocks(self):
        # Legitimate progress slide using page.blocks slide_header must NOT be false-blocked
        good_doc = _make_doc([
            {
                "id": "st-ok",
                "block": "status_track",
                "items": [
                    {"label": "步骤一", "status": "done"},
                    {"label": "步骤二", "status": "risk", "note": "滞后"},
                ],
            }
        ])
        good_doc["pages"][0]["blocks"][0]["title"] = "区域割接进度与风险"
        bad_doc = _make_doc([
            {
                "id": "st-bad",
                "block": "status_track",
                "items": [
                    {"label": "问题文化", "status": "done"},
                    {"label": "奋斗文化", "status": "done"},
                ],
            }
        ])
        bad_doc["pages"][0]["blocks"][0]["title"] = "四个文化核心内涵"
        bad_doc["pages"][0]["blocks"][0]["takeaway"] = "凝聚团队文化共识"
        with tempfile.TemporaryDirectory() as td:
            p_good = Path(td) / "g"
            p_good.mkdir()
            (p_good / "author.json").write_text(json.dumps(good_doc, ensure_ascii=False), encoding="utf-8")
            rep_g = doctor.run_doctor(work_dir=p_good)
            codes_g = {f["code"] for f in (rep_g.get("blockers") or []) + (rep_g.get("warnings") or [])}
            self.assertNotIn("DOC_STATUS_TRACK_MISUSE", codes_g)

            p_bad = Path(td) / "b"
            p_bad.mkdir()
            (p_bad / "author.json").write_text(json.dumps(bad_doc, ensure_ascii=False), encoding="utf-8")
            rep_b = doctor.run_doctor(work_dir=p_bad)
            codes_b = {f["code"] for f in (rep_b.get("blockers") or []) + (rep_b.get("warnings") or [])}
            self.assertIn("DOC_STATUS_TRACK_MISUSE", codes_b)


class KappaCurveAndCustomSkinTests(unittest.TestCase):
    def test_kappa_curve_open_and_closed_exact_interpolation_and_cubic_elevation(self):
        waypoints = [(20.0, 120.0), (140.0, 40.0), (260.0, 160.0), (380.0, 50.0), (500.0, 110.0)]
        res_open = pcf.fit_kappa_curve_path(waypoints, closed=False)
        self.assertLess(res_open["max_interpolation_error"], 1e-4)
        self.assertEqual(res_open["cubic_count"], len(waypoints) - 2)
        self.assertTrue(res_open["d"].startswith("M "))
        self.assertIn(" C ", res_open["d"])

        # Closed κ-Curve loop (5 corners -> 5 G2 quadratic->cubic pieces)
        loop_pts = [(100.0, 20.0), (180.0, 80.0), (150.0, 170.0), (50.0, 170.0), (20.0, 80.0)]
        res_closed = pcf.fit_kappa_curve_path(loop_pts, closed=True)
        self.assertLess(res_closed["max_interpolation_error"], 1e-4)
        self.assertEqual(res_closed["cubic_count"], len(loop_pts))
        self.assertTrue(res_closed["d"].endswith("Z"))

        # SVG helper emits valid path + orthogonal tangent arrowhead
        els = ui_styles.render_kappa_curve_svg(waypoints, arrow_end=True, stroke="#0F4C81")
        self.assertEqual(len(els), 2)
        self.assertIn("<path ", els[0])
        self.assertIn("<polygon ", els[1])

    def test_milestone_wave_supports_kappa_curve_mode(self):
        doc = _make_doc([
            {
                "id": "mw",
                "block": "milestone_wave",
                "curve_mode": "kappa",
                "milestones": [
                    {"phase": "Q1", "title": "试点上线", "metric": "3站"},
                    {"phase": "Q2", "title": "流程拐点", "metric": "-30%耗时", "highlight": True},
                    {"phase": "Q3", "title": "全区推广", "metric": "18站"},
                ],
            }
        ])
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))

    def test_custom_skin_finance_research_thin_rules_wcag_and_theme_pack_precedence(self):
        # 1. WCAG auto-correction: pale yellow ink on white header gets corrected to dark ink
        norm = ui_styles.normalize_custom_skin({
            "name": "fin_custom",
            "domain": "财经研报",
            "research_sources": ["FT/券商研报风格调研：0.5pt 细框线 + 高对比图表"],
            "table": {
                "base_variant": "booktabs_academic",
                "inner_rule_width": 0.5,
                "outer_rule_width": 1.5,
                "header_fill": "#FFFFFF",
                "header_ink": "#FFFFAA",  # deliberately low contrast -> must auto-fix!
                "vertical_rules": False,
            },
            "palette_overrides": {"secondary": "#0F4C81"},
        })
        self.assertEqual(norm["table"]["inner_rule_width"], 0.5)
        self.assertEqual(norm["table"]["header_ink"], "#111827")
        self.assertEqual(norm["palette_overrides"]["secondary"], "#0F4C81")

        # 2. Locked Theme Pack suppresses brand palette overrides while keeping table hairline refinements
        norm_locked = ui_styles.normalize_custom_skin(
            {"extends": "finance_research", "palette_overrides": {"secondary": "#0F4C81"}},
            has_locked_theme_pack=True,
        )
        self.assertNotIn("palette_overrides", norm_locked)
        self.assertEqual(norm_locked["table"]["inner_rule_width"], 0.5)

        # 3. Full preflight + compile end-to-end with brief.custom_skin='finance_research'
        doc = _make_doc(
            [
                {
                    "id": "fin-split",
                    "block": "split",
                    "ratios": [60, 40],
                    "items": [
                        {
                            "id": "rev-chart",
                            "block": "ft_chart",
                            "focus_role": "focal",
                            "asset": "chart.column",
                            "data": {
                                "categories": ["Q1", "Q2", "Q3", "Q4"],
                                "series": [{"name": "营收(亿元)", "values": [12.4, 14.8, 16.2, 19.5]}],
                                "unit": "亿元",
                            },
                        },
                        {
                            "id": "fin-tbl",
                            "block": "evidence_table",
                            "focus_role": "context",
                            "heading": "核心财务指标",
                            "columns": ["指标", "FY25", "同比"],
                            "rows": [["毛利率", "34.2%", "+2.1pp"], ["净利率", "11.8%", "+1.4pp"], ["现金流", "4.6亿", "+18%"]],
                        },
                    ],
                }
            ],
            brief_extra={
                "custom_skin": {
                    "extends": "finance_research",
                    "research_sources": ["券商/投行财报样例调研：0.5pt 细表线 + 高对比数据图表"],
                }
            },
        )
        rep = preflight.preflight_document(doc)
        self.assertTrue(rep["valid"], rep.get("errors"))
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "built"
            build_project(doc, out_dir, geometry_policy="computed")
            scene_p = out_dir / "layout" / "01_p1.scene.json"
            self.assertTrue(scene_p.exists())
            # Inspect rendered scene table payload: inner body rule width must be 0.5pt!
            scene = json.loads(scene_p.read_text(encoding="utf-8"))
            tbl_el = next(e for e in scene["scene"]["elements"] if e.get("type") == "table")
            body_row_cell = tbl_el["table_payload"]["rows"][1][0]
            self.assertEqual(body_row_cell["borders"]["bottom"]["width"], 0.5)
            self.assertEqual(body_row_cell["borders"]["left"]["style"], "none")


if __name__ == "__main__":
    unittest.main()
