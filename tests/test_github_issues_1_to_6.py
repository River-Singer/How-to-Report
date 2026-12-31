"""Regression tests for GitHub Issues #1-#6 and Wave 1 Engine/Gate fixes (v1.4.0).

Covers:
  - Issue #1: ui.swimlane_flow system_strip (list[str] + dict + error on invalid) & schema example,
              plus zero edge-pill vs node-box overlap and zero fan-in trunk vs pill collision.
  - Issue #2: design.cover/split draft --storyline emits eyebrow/hero_title/topic matching schema & SKILL.md,
              generic template visual order is hero_title above topic, passes cover inversion check.
  - Issue #3: ui.budget_bridge sign-crossing waterfall Y-axis bounds enclose max_bar_top (35 -> top tick 50)
              and min_bar_bottom (-75 -> bottom tick -75) with ticks [-75, -50, -25, 0, 25, 50].
  - Issue #4: Default >=3-slide build/deliver emits native <a:fld type="slidenum"> on content slides
              with 0 DOC_MISSING_NATIVE_SLIDENUM warnings in doctor.
  - Issue #5: explain concept-teaching/quiz decks reuse advisory_readahead (380/440 chars) with non-blocking
              hints in bd_cli.check_brief and draft --storyline + alias resolution.
  - Issue #6: Standalone dimension_compare (<=5x<=4) and structured_list_card (<=4 items) render 12-14pt
              body/cell text in exported PPTX XML, reduce bottom void, and remove focus-column double border.
  - Real Bug A: saliency_gate._is_header_or_footer_id filters '-ft' and y0>=635 footers.
  - Real Bug B: presentation_doctor._collect_page_visible_text extracts <text>/<tspan> inside custom_svg,
                catching DOC_TERM_DRIFT inside hand-drawn SVGs.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import bd_cli
import pptx_copy_rules
import presentation_chart_assets as pca
import presentation_copy_budget as pcb
import presentation_doctor as doc_mod
import presentation_storyline_bridge as psb
import presentation_ui_blocks as pub
import presentation_ui_relations as pur
import presentation_ui_topologies as put
import report_engine
import saliency_gate
from report_ppt import TemplateInputError, load_template


def _svg_tag(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], tol: float = 0.5) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return (ax0 < bx1 - tol) and (ax1 > bx0 + tol) and (ay0 < by1 - tol) and (ay1 > by0 + tol)


def _parse_svg_path_segments(d: str) -> list[tuple[float, float, float, float]]:
    tokens = re.findall(r"[MHVmhv]|-?\d+(?:\.\d+)?", d or "")
    segs: list[tuple[float, float, float, float]] = []
    i = 0
    cx = cy = 0.0
    cmd = ""
    while i < len(tokens):
        if tokens[i] in "MHVmhv":
            cmd = tokens[i]
            i += 1
            continue
        if cmd == "M":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            i += 2
        elif cmd == "H":
            nx = float(tokens[i])
            segs.append((cx, cy, nx, cy))
            cx = nx
            i += 1
        elif cmd == "V":
            ny = float(tokens[i])
            segs.append((cx, cy, cx, ny))
            cy = ny
            i += 1
        else:
            i += 1
    return segs


def _vseg_hits_box(x: float, y0: float, y1: float, box: tuple[float, float, float, float], tol: float = 0.5) -> bool:
    bx0, by0, bx1, by1 = box
    lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
    return (bx0 + tol < x < bx1 - tol) and (hi > by0 + tol) and (lo < by1 - tol)


class TestGitHubIssues1To6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template()
        cls.colors = pub._diagram_colors_for(cls.tokens)

    # ------------------------------------------------------------------
    # Issue #1: swimlane_flow system_strip + edge badge non-overlap
    # ------------------------------------------------------------------
    def test_issue_1_swimlane_system_strip_and_edge_badges(self):
        repro = {
            "id": "p4-swim",
            "block": "swimlane_flow",
            "stages": ["业务触发", "科目规则", "凭证过账", "报表查询"],
            "lanes": [
                {"id": "mm", "label": "采购 MM"},
                {"id": "sd", "label": "销售 SD"},
                {"id": "fi", "label": "财务 FI"},
                {"id": "rep", "label": "报表分析"},
            ],
            "nodes": [
                {"id": "n1", "lane": "mm", "stage": 0, "label": "收货校验\nMIGO/MIRO"},
                {"id": "n2", "lane": "sd", "stage": 0, "label": "发货开票\nVL02N/VF01"},
                {"id": "n3", "lane": "fi", "stage": 1, "label": "自动定科目\nOBYC / VKOA", "tone": "focus"},
                {"id": "n4", "lane": "fi", "stage": 2, "label": "生成借贷\n40借/50贷", "tone": "focus"},
                {"id": "n5", "lane": "rep", "stage": 3, "label": "出表与查询\nFB03/FAGLL03"},
            ],
            "edges": [
                {"from": "n1", "to": "n3", "label": "入库"},
                {"from": "n2", "to": "n3", "label": "开票"},
                {"from": "n3", "to": "n4", "label": "分录"},
                {"from": "n4", "to": "n5", "label": "汇总"},
            ],
            "system_strip": ["底层统一表：SAP S/4HANA 通用日记账 ACDOCA"],
        }
        # 1a. list[str] system_strip renders cleanly (not silently ignored!)
        svg_str, w, h = put.swimlane_flow_svg(repro, self.colors, "p4-swim")
        self.assertIn("ACDOCA", svg_str)
        self.assertIn("scard", svg_str)

        # 1b. dict system_strip renders cleanly
        repro_dict = dict(repro)
        repro_dict["system_strip"] = {
            "title": "统一账簿",
            "items": [{"title": "ACDOCA 通用日记账", "start_stage": 0, "end_stage": 3, "tone": "focus"}],
        }
        svg_dict, _, _ = put.swimlane_flow_svg(repro_dict, self.colors, "p4-swim")
        self.assertIn("ACDOCA 通用日记账", svg_dict)

        # 1c. Invalid non-dict/non-list system_strip raises TemplateInputError
        repro_bad = dict(repro, system_strip=12345)
        with self.assertRaises(TemplateInputError):
            put.swimlane_flow_svg(repro_bad, self.colors, "p4-swim")

        # 1d. Schema example documents system_strip
        sw_example = pub.UI_BLOCKS["swimlane_flow"]["example"]
        self.assertIn("system_strip", sw_example)
        self.assertIsInstance(sw_example["system_strip"], dict)

        # 1e. Geometric non-overlap: zero pill overlaps any node box, and zero OTHER fan-in vertical trunk slices a pill
        root = ET.fromstring(svg_str)
        node_boxes: list[tuple[float, float, float, float]] = []
        pill_boxes: list[tuple[str, tuple[float, float, float, float]]] = []
        v_trunks: list[tuple[str, float, float, float]] = []
        for el in root.iter():
            tag = _svg_tag(el)
            eid = el.get("id") or ""
            if tag == "rect" and re.search(r"-nd\d+$", eid):
                x, y = float(el.get("x")), float(el.get("y"))
                rw, rh = float(el.get("width")), float(el.get("height"))
                node_boxes.append((x, y, x + rw, y + rh))
            elif tag == "rect" and re.search(r"-pill\d+$", eid):
                x, y = float(el.get("x")), float(el.get("y"))
                rw, rh = float(el.get("width")), float(el.get("height"))
                pill_boxes.append((eid, (x, y, x + rw, y + rh)))
            elif tag == "path" and re.search(r"-ed\d+$", eid):
                for x0, y0, x1, y1 in _parse_svg_path_segments(el.get("d") or ""):
                    if abs(x0 - x1) < 1e-3 and abs(y1 - y0) > 2.0:
                        v_trunks.append((eid, x0, y0, y1))

        self.assertEqual(len(node_boxes), 5)
        self.assertEqual(len(pill_boxes), 4)
        for pid, pbox in pill_boxes:
            for nbox in node_boxes:
                self.assertFalse(
                    _rects_overlap(pbox, nbox, tol=0.2),
                    f"Edge pill {pid} {pbox} overlaps node box {nbox}",
                )
        # For the two fan-in edges (n1->n3 and n2->n3), vertical trunks must sit at distinct X gutters
        # and neither vertical trunk may intersect a DIFFERENT edge's pill
        self.assertGreaterEqual(len(v_trunks), 2)
        fanin_xs = sorted({round(x, 1) for _, x, _, _ in v_trunks[:2]})
        self.assertEqual(len(fanin_xs), 2, f"Fan-in edges should use staggered X gutters, got {v_trunks}")
        for idx_p, (pid, pbox) in enumerate(pill_boxes[:2]):
            for idx_t, (tid, tx, ty0, ty1) in enumerate(v_trunks[:2]):
                if idx_p == idx_t:
                    continue
                self.assertFalse(
                    _vseg_hits_box(tx, ty0, ty1, pbox, tol=0.5),
                    f"Fan-in trunk {tid} (x={tx}, y={ty0}..{ty1}) slices sibling pill {pid} {pbox}",
                )

    # ------------------------------------------------------------------
    # Issue #2: design.cover/split intuitive slots & generic template order
    # ------------------------------------------------------------------
    def test_issue_2_cover_split_draft_and_generic_order(self):
        sl = {
            "project_id": "cover-slot-test",
            "brief": {"language": "zh-CN", "report_type": "explain", "audience": "业务团队"},
            "pages": [
                {
                    "id": "p0",
                    "role": "cover",
                    "kicker": "专题培训",
                    "title": "第 1 课：从借贷记账到三张报表勾稽",
                    "topic": "会计基础与 SAP FI 凭证映射",
                    "author": "财务数字化小组",
                    "date": "2026-12",
                }
            ],
        }
        author, _ = psb.compile_storyline_to_author(sl)
        cov_blk = author["pages"][0]["blocks"][0]
        content = cov_blk["content"]
        # 2a. draft --storyline emits eyebrow / hero_title / topic (not inverted title / subtitle)
        self.assertIn("eyebrow", content)
        self.assertIn("hero_title", content)
        self.assertIn("topic", content)
        self.assertNotIn("title", content)
        self.assertNotIn("subtitle", content)
        self.assertEqual(content["eyebrow"], "专题培训")
        self.assertEqual(content["hero_title"], "第 1 课：从借贷记账到三张报表勾稽")

        # 2b. Passes cover inversion check cleanly
        cb = pcb.copy_budget(author)
        self.assertEqual(cb.get("cover_inverted_pages") or [], [])

        # 2c. Generic template compiles hero_title (subtitle, role='hero') visually ABOVE topic (role='heading')
        lowered = pub.lower_ui_block(cov_blk, tokens=self.tokens)
        dumped_order = []
        def _walk_texts(node):
            if isinstance(node, dict):
                el = node.get("element")
                if isinstance(el, dict) and el.get("type") == "text":
                    dumped_order.append((node.get("id", ""), el.get("role", ""), el.get("text", "")))
                for ch in node.get("children") or []:
                    _walk_texts(ch)
        _walk_texts(lowered)
        roles_and_texts = [(r, t) for _, r, t in dumped_order]
        hero_idx = next(i for i, (r, t) in enumerate(roles_and_texts) if r == "hero")
        topic_idx = next(i for i, (r, t) in enumerate(roles_and_texts) if t == "会计基础与 SAP FI 凭证映射")
        self.assertLess(hero_idx, topic_idx, f"Generic cover hero_title must render above topic; got {roles_and_texts}")

    # ------------------------------------------------------------------
    # Issue #3: budget_bridge sign-crossing waterfall Y-axis bounds
    # ------------------------------------------------------------------
    def test_issue_3_budget_bridge_sign_crossing_y_ticks(self):
        repro_data = {
            "unit": "万元",
            "steps": [
                {"id": "ni", "label": "本期净利润", "kind": "start", "value": 25},
                {"id": "ar", "label": "应收增加", "kind": "delta", "value": -100},
                {"id": "inv", "label": "存货净减", "kind": "delta", "value": 30},
                {"id": "ap", "label": "应付增加", "kind": "delta", "value": 30},
                {"id": "def", "label": "预收增加", "kind": "delta", "value": 50},
                {"id": "ocf", "label": "经营现金流", "kind": "total", "value": 35},
            ],
            "comparison": {"from": "ni", "to": "ocf"},
        }
        lo, hi, ticks = pca._enclosing_nice_axis(-75.0, 35.0, integer=True)
        self.assertLessEqual(lo, -75.0)
        self.assertGreaterEqual(hi, 35.0)
        self.assertEqual(ticks, [-75.0, -50.0, -25.0, 0.0, 25.0, 50.0])

        # Render full chart SVG via real engine build and verify '-75' .. '50' Y-axis tick labels appear in SVG
        wf_doc = {
            "schema_version": "0.1",
            "project_id": "issue-3-wf",
            "revision": 1,
            "brief": {"language": "zh-CN", "report_type": "explain", "audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1",
                    "kind": "layout",
                    "intent": "analysis",
                    "blocks": [
                        {"id": "p1-h", "block": "slide_header", "title": "净利润至经营现金流桥接"},
                        {
                            "id": "p1-bridge",
                            "block": "budget_bridge",
                            "heading": "净利润至经营现金流桥接（万元）",
                            "favorable_direction": "higher",
                            "chart_style": "finance_audit",
                            **repro_data,
                        },
                        {"id": "p1-ft", "block": "source_footer", "text": "来源：测算样本。"},
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ap = tdp / "author.json"
            out_dir = tdp / "built"
            ap.write_text(json.dumps(wf_doc, ensure_ascii=False), encoding="utf-8")
            rc = report_engine.main(["build", "--input", str(ap), "--output", str(out_dir)])
            self.assertEqual(rc, 0)
            svg_files = sorted(out_dir.rglob("*.svg"))
            self.assertTrue(svg_files)
            svg_xml = "\n".join(p.read_text(encoding="utf-8") for p in svg_files)
            for expected_tick in ("-75", "-50", "-25", "0", "25", "50"):
                self.assertIn(f">{expected_tick}<", svg_xml, f"Expected Y-axis tick {expected_tick} in waterfall SVG")

    # ------------------------------------------------------------------
    # Issue #4 & #6: End-to-end PPTX build for native slidenum + spacious fonts
    # ------------------------------------------------------------------
    def test_issue_4_and_6_native_slidenum_and_spacious_fonts_and_focus_border(self):
        # First check dimension_compare focus column has zero colliding dark bottom line on last row
        dc_spec = {
            "id": "p2-dc",
            "block": "dimension_compare",
            "table_style": "bottom_rule_white",
            "canvas_width": 1180,
            "_max_height": 480.0,
            "entities": [
                {"name": "资产", "subtitle": "资源占用"},
                {"name": "负债", "subtitle": "外部义务"},
                {"name": "所有者权益", "subtitle": "净资产"},
                {"name": "收入", "subtitle": "流入增量"},
                {"name": "费用", "subtitle": "耗费支出", "tone": "focus"},
            ],
            "dimensions": [
                {"label": "借贷方向", "cells": ["借增贷减", "贷增借减", "贷增借减", "贷增借减", "借增贷减"]},
                {"label": "归属报表", "cells": ["资产负债表", "资产负债表", "资产负债表", "利润表", "利润表"]},
                {"label": "SAP 对应", "cells": ["总账/固定资产", "应付/借款科目", "实收/留存收益", "主营业务收入", "成本中心/费用科目"]},
            ],
        }
        dc_svg, dc_w, dc_h = pur.dimension_compare_svg(dc_spec, self.colors, "p2-dc")
        dc_root = ET.fromstring(dc_svg)
        cell_fs_vals = [
            float(el.get("font-size"))
            for el in dc_root.iter()
            if _svg_tag(el) == "text" and el.text and "资产负债表" in el.text
        ]
        self.assertTrue(cell_fs_vals and all(fs >= 16.0 for fs in cell_fs_vals), f"Expected >=16px cell font, got {cell_fs_vals}")
        self.assertGreaterEqual(dc_h, 380, f"Standalone dimension_compare should expand height cleanly, got {dc_h}")

        # Verify focus column last row has NO dark bottom <line> colliding with the blue focus border
        focus_rects = [
            el for el in dc_root.iter()
            if _svg_tag(el) == "rect" and el.get("fill-opacity") == "0.45"
        ]
        self.assertEqual(len(focus_rects), 1)
        fx0 = float(focus_rects[0].get("x"))
        fx1 = fx0 + float(focus_rects[0].get("width"))
        fy_bot = float(focus_rects[0].get("y")) + float(focus_rects[0].get("height"))
        dark_lines_on_focus_bottom = [
            el for el in dc_root.iter()
            if _svg_tag(el) == "line"
            and float(el.get("x1")) >= fx0 - 2
            and float(el.get("x2")) <= fx1 + 2
            and abs(float(el.get("y1")) - fy_bot) <= 10.0
        ]
        self.assertEqual(dark_lines_on_focus_bottom, [], "Focus column last row must not draw dark bottom rule on top of blue frame")

        # Now build a real 3-slide PPTX with no corporate template & no explicit show_slide_numbers
        author_doc = {
            "schema_version": "0.1",
            "project_id": "issue-4-6-verify",
            "revision": 1,
            "brief": {
                "language": "zh-CN",
                "report_type": "explain",
                "copy_profile": "advisory_readahead",
                "audience": "业务团队",
                "palette_id": "classic",
                "design_profile": "report-14pt",
            },
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p0-cover",
                    "kind": "layout",
                    "intent": "cover",
                    "page_role": "cover",
                    "justify": "center",
                    "blocks": [
                        {
                            "id": "cov",
                            "block": "template_design",
                            "design": "design.cover/split",
                            "content": {
                                "eyebrow": "专题培训",
                                "hero_title": "会计五要素与实务核对",
                                "topic": "借贷方向与常见误区拆解",
                                "author": "培训小组",
                                "date": "2026-12",
                            },
                        }
                    ],
                },
                {
                    "id": "p1-dc",
                    "kind": "layout",
                    "intent": "comparison",
                    "blocks": [
                        {"id": "p1-h", "block": "slide_header", "kicker": "01", "title": "五大会计要素核心属性对照", "takeaway": "按借贷方向、报表归属与 SAP 对应拆清五类要素边界"},
                        {k: v for k, v in dc_spec.items() if k not in {"canvas_width", "_max_height"}},
                        {"id": "p1-ft", "block": "source_footer", "text": "来源：内部会计核算口径规范。"},
                    ],
                },
                {
                    "id": "p2-slc",
                    "kind": "layout",
                    "intent": "summary",
                    "blocks": [
                        {"id": "p2-h", "block": "slide_header", "kicker": "02", "title": "四项高频入账自查要点", "takeaway": "结账前按四步逐项核对，避免跨期串户与税码错配"},
                        {
                            "id": "p2-card",
                            "block": "structured_list_card",
                            "title": "月结前四项必查清单",
                            "columns": 1,
                            "items": [
                                {"lead": "核对权责归属期", "detail": "跨月发票按服务发生月计提，不得直接按开票日一次性入账。"},
                                {"lead": "复核费用归集对象", "detail": "研发、销售与管理费用须绑定正确成本中心，防止利润中心失真。"},
                                {"lead": "校验进项税码与抵扣凭证", "detail": "专票与普票区分税码，未认证凭证暂挂待认证进项税过渡科目。"},
                                {"lead": "比对总账与明细账余额", "detail": "应收、应付及存货统驭科目须与辅助账逐笔核平后方可关账。"},
                            ],
                        },
                        {"id": "p2-ft", "block": "source_footer", "text": "来源：月结标准作业规程（SOP）。"},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            author_path = tdp / "author.json"
            out_dir = tdp / "built"
            pptx_path = tdp / "out.pptx"
            author_path.write_text(json.dumps(author_doc, ensure_ascii=False, indent=2), encoding="utf-8")
            rc = report_engine.main([
                "build", "--input", str(author_path), "--output", str(out_dir), "--pptx", str(pptx_path),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(pptx_path.is_file())

            # Issue #4: Verify native <a:fld type="slidenum"> exists on content slides & 0 DOC_MISSING_NATIVE_SLIDENUM
            diag = doc_mod.run_doctor(author_path=author_path, build_dir=out_dir, pptx_path=pptx_path)
            all_findings = list(diag.get("blockers") or []) + list(diag.get("warnings") or []) + list(diag.get("info") or [])
            codes = [f["code"] for f in all_findings]
            self.assertNotIn("DOC_MISSING_NATIVE_SLIDENUM", codes, f"Unexpected slidenum warning: {all_findings}")
            with zipfile.ZipFile(pptx_path, "r") as zf:
                slidenum_fields = sum(
                    zf.read(name).decode("utf-8", errors="ignore").count('type="slidenum"')
                    for name in zf.namelist()
                    if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
                )
            self.assertGreaterEqual(slidenum_fields, 2, f"Expected >=2 native slidenum fields in PPTX, got {slidenum_fields}")

            # Issue #6: Verify PPTX XML body/cell font sizes on slide2 (dimension_compare) and slide3 (structured_list_card) >= 12pt
            with zipfile.ZipFile(pptx_path, "r") as zf:
                for slide_xml_name, probe_txt in [
                    ("ppt/slides/slide2.xml", "资产负债表"),
                    ("ppt/slides/slide3.xml", "跨月发票按服务发生月计提"),
                ]:
                    root_xml = ET.fromstring(zf.read(slide_xml_name))
                    ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
                    found_pts = []
                    for r in root_xml.findall(".//a:r", ns):
                        t = r.find("a:t", ns)
                        rpr = r.find("a:rPr", ns)
                        if t is not None and t.text and probe_txt in t.text and rpr is not None and rpr.get("sz"):
                            found_pts.append(int(rpr.get("sz")) / 100.0)
                    self.assertTrue(found_pts, f"Probe text {probe_txt!r} not found in {slide_xml_name}")
                    self.assertTrue(
                        all(pt >= 11.8 for pt in found_pts),
                        f"Expected >=12pt PPTX font for {probe_txt!r} in {slide_xml_name}, got {found_pts}",
                    )
            self.assertNotIn("DOC_SMALL_FONT_SHARE_HIGH", codes, f"Unexpected small font warning: {all_findings}")

    # ------------------------------------------------------------------
    # Issue #5: explain teaching copy_profile -> reuse advisory_readahead
    # ------------------------------------------------------------------
    def test_issue_5_explain_teaching_copy_profile_guidance(self):
        # Alias resolves directly to advisory_readahead (380/440) without creating a new tier
        self.assertEqual(pptx_copy_rules.resolve_copy_profile("teaching"), "advisory_readahead")
        self.assertEqual(pptx_copy_rules.profile_char_limit("teaching", section="main"), 380)

        # bd_cli.check_brief emits non-blocking hint for explain teaching deck on default profile
        teach_brief = bd_cli.init_brief(
            mode="report",
            report_type="explain",
            topic="Phase 1 第 1 课：会计借贷与 SAP FI 凭证映射（含随堂测验与术语释义）",
            audience="业务转岗学员",
            project_id="fi-lesson-1",
        )
        teach_brief["objective"] = "通过多步例题与4道随堂测验讲清借贷记账与 SAP FI 凭证映射，首次出现专业术语需附白话释义"
        teach_brief["sources"] = [{"id": "s1", "path": "inputs/fi-syllabus.md", "trust_tier": "L2", "verified_by_user": True, "note": "会计培训讲义"}]
        teach_brief["core_contradiction"] = {
            "situation": "业务转岗学员熟悉业务单据但不熟悉借贷方向与 SAP FI 科目映射",
            "complication": "直接背诵会计分录口诀在跨期与税码场景下极易记反",
            "tension": "既要首次出现术语即附白话释义，又要通过多步例题与随堂测验建立肌肉记忆",
        }
        teach_brief["known_facts"] = [
            {"id": "F1", "statement": "五大会计要素中资产与费用借增贷减，负债权益收入贷增借减", "source_id": "s1", "trust_tier": "L2"},
        ]
        teach_brief["audience_objections"] = [
            {"id": "Q1", "question": "业务单据进入 SAP 后如何自动生成借贷分录？", "severity": "blocking", "answered_by_page_id": "p2"},
        ]
        teach_brief["proposed_pages"] = [
            {"id": "p1", "role": "summary", "section": "main", "title": "借贷方向与五要素映射", "claim": "资产费用借增贷减，负债权益收入贷增借减", "evidence_summary": "F1 规则对照", "raises_question": "跨期业务如何做例题分录与随堂测验？", "visual_hint": "dimension_compare", "source": "来源：s1"},
            {"id": "p2", "role": "argument", "section": "main", "title": "随堂测验与分录复盘", "claim": "通过 4 道实务例题巩固跨期与税码处理", "evidence_summary": "F1 4道例题", "answers_from_page_id": "p1", "answers_objection_ids": ["Q1"], "visual_hint": "structured_list_card", "source": "来源：s1"},
        ]
        res = bd_cli.check_brief(teach_brief)
        self.assertTrue(res["valid"], f"Expected valid teaching brief, got {res['errors']}")
        warn_codes = [w["code"] for w in res["warnings"]]
        self.assertIn("explain_teaching_copy_profile_hint", warn_codes)

        # Once copy_profile='advisory_readahead' is set, hint disappears
        teach_brief["copy_profile"] = "advisory_readahead"
        res2 = bd_cli.check_brief(teach_brief)
        self.assertNotIn("explain_teaching_copy_profile_hint", [w["code"] for w in res2["warnings"]])

    # ------------------------------------------------------------------
    # Real Bug A & B: saliency_gate footer filter + doctor SVG term drift scan
    # ------------------------------------------------------------------
    def test_real_bug_a_saliency_gate_footer_filter(self):
        self.assertEqual(saliency_gate._is_header_or_footer_id("p5-ft", 645.0, 665.0), "footer")
        self.assertEqual(saliency_gate._is_header_or_footer_id("p5_ft", 645.0, 665.0), "footer")
        self.assertEqual(saliency_gate._is_header_or_footer_id("custom-src-box", 642.0, 662.0), "footer")
        self.assertEqual(saliency_gate._is_header_or_footer_id("slide-number", 700.0, 712.0), "footer")
        self.assertIsNone(saliency_gate._is_header_or_footer_id("p5-body-card", 420.0, 620.0))

    def test_real_bug_b_doctor_term_drift_scans_custom_svg_text(self):
        svg_with_legacy = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 200">'
            '<rect x="10" y="10" width="200" height="60" fill="#FFFFFF"/>'
            '<text x="20" y="40">飞书数字员工 · 党务技能</text>'
            '</svg>'
        )
        page = {
            "id": "p4",
            "kind": "layout",
            "intent": "analysis",
            "blocks": [
                {"id": "p4-h", "block": "slide_header", "title": "数字员工能力构成"},
                {"id": "p4-svg", "block": "custom_svg", "svg": svg_with_legacy},
            ],
        }
        vis = doc_mod._collect_page_visible_text(page)
        self.assertIn("党务技能", vis)
        self.assertNotIn("<rect", vis)

        # Confirm Gate F DOC_TERM_DRIFT fires on legacy term inside custom_svg!
        author = {
            "schema_version": "0.1",
            "project_id": "svg-term-drift-test",
            "revision": 1,
            "brief": {
                "language": "zh-CN",
                "report_type": "explain",
                "audience": "管理层",
                "glossary": [
                    {"canonical": "飞书数字员工", "forbidden": ["党建小助手", "党务技能"]},
                ],
            },
            "pages": [page],
        }
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ap = tdp / "author.json"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            diag = doc_mod.run_doctor(author_path=ap, run_preflight=False)
            all_findings = list(diag.get("blockers") or []) + list(diag.get("warnings") or [])
            drift_findings = [f for f in all_findings if f["code"] == "DOC_TERM_DRIFT"]
            self.assertTrue(drift_findings, f"Expected DOC_TERM_DRIFT to catch legacy term inside custom_svg, got {all_findings}")
            self.assertIn("党务技能", drift_findings[0]["actual"])

    def test_chat_dialogue_cjk_ai_label_fits_avatar_circle_without_overflow(self) -> None:
        from presentation_ui_playbook import render_chat_dialogue

        svg, w, h = render_chat_dialogue(
            {
                "title": "飞书数字员工 · 四大基层场景演示",
                "ai_label": "飞书数字员工",
                "turns": [
                    {"user": "请问当前处于哪个阶段？", "ai": "当前为第三阶段支部汇总（1/1–1/27）。"},
                    {"user": "请发附件 2 标准空白表。", "ai": "已调取最新版标准空白表。"},
                ],
            },
            width=620,
        )
        self.assertIn(">飞</text>", svg)
        self.assertNotIn(">飞书数字</text>", svg)
        self.assertGreater(w, 400)
        self.assertGreater(h, 200)


if __name__ == "__main__":
    unittest.main()
