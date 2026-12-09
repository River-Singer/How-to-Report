"""Phase 0 (v0.37.2) Engineering Closure Regression Tests.

Locks in all Phase 0 items from doc/20261209/more modification.md:
1. RACI Accountability uniqueness validation (0 A / >=2 A warnings + strict_raci + diagnostics surfacing).
2. ui.organic_split_focus genuine wrap_text() measurement & zero-truncation multi-line wrapping.
3. Per-axis integer XY chart tick detection (independent X vs Y integrality even with _xy() padding).
4. Full-page CJK orphan & short-quote wrap protection end-to-end through native PPTX export & XML readback.
5. Honest Route IR maturity split in deferred-work-registry.yaml & GitHub Actions CI workflow validity.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_compiler as pcomp
import presentation_ui_v037_batch as pv37b
import presentation_ui_v037_blocks as pv37
import ppt_runtime
from report_ppt import TemplateInputError


def _author(pages: list[dict], project_id: str = "phase0-closure") -> dict:
    return {
        "schema_version": "0.1",
        "project_id": project_id,
        "revision": 1,
        "brief": {"audience": "评审委员会", "palette_id": "classic"},
        "sources": [],
        "facts": {},
        "pages": pages,
    }


class Phase0V0372ClosureTests(unittest.TestCase):
    def test_01_raci_accountability_uniqueness_validation_and_diagnostics(self):
        roles = ["党委办", "支部书记", "业务部门", "HRBP"]
        valid_tasks = [
            {"name": "机制发布", "assignments": ["A", "R", "C", "I"]},
            {"name": "季度督导", "assignments": ["A/R", "R", "C", "I"]},
        ]
        self.assertEqual(pv37.validate_raci_accountability(roles, valid_tasks), [])
        svg_ok, _, _ = pv37.raci_matrix_svg({"roles": roles, "tasks": valid_tasks}, {})
        self.assertIn('data-raci-warnings="0"', svg_ok)

        bad_tasks = [
            {"name": "无终责活动", "assignments": ["R", "R", "C", "I"]},
            {"name": "双重终责活动", "assignments": ["A", "A/R", "C", "I"]},
        ]
        warns = pv37.validate_raci_accountability(roles, bad_tasks)
        self.assertEqual(len(warns), 2)
        self.assertEqual([w["code"] for w in warns], ["raci_missing_accountable", "raci_multiple_accountable"])

        svg_bad, _, _ = pv37.raci_matrix_svg({"roles": roles, "tasks": bad_tasks}, {})
        self.assertIn('data-raci-warnings="2"', svg_bad)
        self.assertIn("raci_missing_accountable", svg_bad)
        self.assertIn("raci_multiple_accountable", svg_bad)

        with self.assertRaises(TemplateInputError):
            pv37.raci_matrix_svg({"roles": roles, "tasks": bad_tasks, "strict_raci": True}, {})

        doc = _author([{
            "id": "p1",
            "kind": "layout",
            "intent": "decision",
            "job": "明确组织权责矩阵",
            "padding": [50, 26, 50, 22],
            "gap": 12,
            "blocks": [
                {"id": "h1", "block": "slide_header", "title": "权责矩阵校验", "takeaway": "核验每行唯一终责人"},
                {"id": "raci_1", "block": "ui.raci_matrix", "roles": roles, "tasks": bad_tasks},
            ],
        }], project_id="p0-raci")
        with tempfile.TemporaryDirectory(prefix="htr-p0-raci-") as tmp:
            out_dir = Path(tmp) / "built"
            pcomp.build_project(doc, out_dir, geometry_policy="computed")
            diag_path = out_dir / "content-diagnostics.json"
            if not diag_path.is_file():
                diag_path = next(out_dir.rglob("content-diagnostics.json"))
            diag = json.loads(diag_path.read_text(encoding="utf-8"))
            codes = [w["code"] for w in diag["pages"][0]["warnings"]]
            self.assertIn("raci_accountability_violation", codes)
            obs_raci = diag["pages"][0]["observations"]["raci_accountability_warnings"]
            total_violations = sum(int(w.get("count", 1)) for w in obs_raci)
            self.assertEqual(total_violations, 2)
            all_codes = {c for w in obs_raci for c in (w.get("codes") or ([w["code"]] if "code" in w else []))}
            self.assertEqual(all_codes, {"raci_missing_accountable", "raci_multiple_accountable"})

    def test_02_organic_split_focus_true_wrap_text_and_zero_truncation(self):
        long_b1 = "统一月度算力额度基线并建立自动触发预警机制，确保高算力专项需求可在两个工作日内完成分级审批与配额释放"
        long_b2 = "建立季度复核与未用额度自动回收闭环，避免一次性专项配额长期固化挤占企业公共算力池"
        spec = {
            "context_cards": [
                {"tag": "现状痛点一", "headline": "跨部门算力配额缺乏封顶基线导致单月超耗严重", "detail": "普通用户无月上限导致峰值挤占企业公共池 68% 额度"},
                {"tag": "现状痛点二", "headline": "多入口审批割裂导致口径不一致", "detail": "ITSM 与飞书审批并存且缺少留痕"},
                {"tag": "现状痛点三", "headline": "临时配额无自动回收触发机制", "detail": "一次性活动结束后额度长期沉淀"},
            ],
            "action_cards": [
                {
                    "title": "动作一：实施 1,000 点封顶与四类分级审批闭环",
                    "bullets": [long_b1, long_b2],
                },
                {
                    "title": "配套保障",
                    "bullets": ["统一飞书入口并保留季度复核机制"],
                },
            ],
        }
        svg, _, _ = pv37b.organic_split_focus_svg(spec, {})
        root = ET.fromstring(svg)
        texts = ["".join(t.itertext()) for t in root.iter() if t.tag.endswith("text")]
        joined = "".join(texts)
        self.assertNotIn("…", joined, f"Unexpected truncation in wrapped organic_split_focus: {texts}")
        self.assertIn("配额释放", joined)
        self.assertIn("公共算力池", joined)
        rects = [
            (float(r.get("x")), float(r.get("y")), float(r.get("width")), float(r.get("height")))
            for r in root.iter()
            if r.tag.endswith("rect") and float(r.get("width", 0)) > 400 and float(r.get("x", 0)) > 450
        ]
        self.assertGreaterEqual(len(rects), 2)
        rects_sorted = sorted(rects, key=lambda t: t[1])
        primary_h, secondary_h = rects_sorted[0][3], rects_sorted[1][3]
        self.assertGreater(primary_h, secondary_h * 1.45, f"Expected wrapped primary_h={primary_h} >> secondary_h={secondary_h}")

    def test_03_per_axis_integer_xy_charts_with_padding(self):
        doc = _author([
            {
                "id": "p_int_x",
                "kind": "layout",
                "intent": "analysis",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "blocks": [
                    {"id": "h1", "block": "slide_header", "title": "整数 X 轴与小数 Y 轴", "takeaway": "独立判定各轴整数域"},
                    {
                        "id": "c1",
                        "block": "ft_chart",
                        "asset": "chart.scatterplot",
                        "data": {"series": [{"name": "方案", "points": [[0, 0.15], [10, 0.42], [20, 0.68], [30, 0.85]]}]},
                        "options": {"title": "评分 vs 通过率"},
                    },
                ],
            },
            {
                "id": "p_int_y",
                "kind": "layout",
                "intent": "analysis",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "blocks": [
                    {"id": "h2", "block": "slide_header", "title": "小数 X 轴与整数 Y 轴", "takeaway": "仅 Y 轴取整"},
                    {
                        "id": "c2",
                        "block": "ft_chart",
                        "asset": "chart.scatterplot",
                        "data": {"series": [{"name": "方案", "points": [[1.2, 0], [2.4, 10], [3.6, 20], [4.8, 30]]}]},
                        "options": {"title": "投入倍数 vs 评分"},
                    },
                ],
            },
            {
                "id": "p_both_int",
                "kind": "layout",
                "intent": "analysis",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "blocks": [
                    {"id": "h3", "block": "slide_header", "title": "双整数气泡图", "takeaway": "双轴含内边距仍严格取整"},
                    {
                        "id": "c3",
                        "block": "ft_chart",
                        "asset": "chart.bubble",
                        "data": {"series": [{"name": "项目", "points": [[0, 0, 5], [10, 35, 10], [20, 70, 15], [30, 100, 20]]}]},
                        "options": {"title": "工期 vs 评分"},
                    },
                ],
            },
        ], project_id="p0-xy-int")

        def _extract_chart_ticks(svg_path: Path) -> tuple[list[str], list[str]]:
            root = ET.parse(svg_path).getroot()
            chart_g = next(
                (g for g in root.iter() if g.tag.endswith("g") and (g.get("data-htr-chart-asset") or (g.get("id") or "").startswith("c"))),
                root,
            )
            nums = [
                (float(t.get("x")), float(t.get("y")), (t.text or "").strip())
                for t in chart_g.iter()
                if t.tag.endswith("text") and re.fullmatch(r"-?\d+(\.\d+)?", (t.text or "").strip())
            ]
            max_y = max(y for _, y, _ in nums)
            x_ticks = [txt for _, y, txt in nums if abs(y - max_y) < 3.0]
            y_ticks = [txt for _, y, txt in nums if abs(y - max_y) >= 3.0]
            return x_ticks, y_ticks

        with tempfile.TemporaryDirectory(prefix="htr-p0-xy-") as tmp:
            built = Path(tmp) / "built"
            pcomp.build_project(doc, built, geometry_policy="computed")
            svgs = sorted((built / "svg_output").glob("*.svg"))
            self.assertEqual(len(svgs), 3)

            # Page 1: X integer, Y float
            x1, y1 = _extract_chart_ticks(svgs[0])
            self.assertGreaterEqual(len(x1), 3)
            self.assertTrue(all("." not in t for t in x1), f"Integer X axis produced decimal ticks: {x1}")
            self.assertTrue(any("." in t for t in y1), f"Float Y axis lost decimal ticks: {y1}")

            # Page 2: X float, Y integer
            x2, y2 = _extract_chart_ticks(svgs[1])
            self.assertGreaterEqual(len(y2), 3)
            self.assertTrue(all("." not in t for t in y2), f"Integer Y axis produced decimal ticks: {y2}")

            # Page 3: Both X and Y integer despite bubble padding!
            x3, y3 = _extract_chart_ticks(svgs[2])
            self.assertGreaterEqual(len(x3), 3)
            self.assertGreaterEqual(len(y3), 3)
            self.assertTrue(all("." not in t for t in x3), f"Both-int bubble X produced decimals: {x3}")
            self.assertTrue(all("." not in t for t in y3), f"Both-int bubble Y produced decimals: {y3}")

    def test_04_full_page_cjk_orphan_and_quote_wrap_pptx_end_to_end(self):
        doc = _author([{
            "id": "cjk_page",
            "kind": "layout",
            "intent": "decision",
            "job": "验证整页中文防孤字与护引号在原生 PPTX 中的导出一致性",
            "padding": [50, 26, 50, 22],
            "gap": 12,
            "blocks": [
                {
                    "id": "h1",
                    "block": "slide_header",
                    "title": "建立「双轨并进」考核机制并形成年度提升清单",
                    "takeaway": "对照三类关键任务拆解责任与季度闭环",
                },
                {
                    "id": "cb_cjk",
                    "block": "callout_banner",
                    "label": "考核闭环要求",
                    "text": "围绕「双轨并进」考核机制固化月度例会与季度复核，对照三项标准形成支部年度能力提升清单并落实「闭环销号」制度",
                },
                {
                    "id": "risks_cjk",
                    "block": "risk_mitigation_rows",
                    "heading": "重点整改任务与闭环措施",
                    "rows": [
                        {
                            "risk": "支部基础建设缺乏统一台账",
                            "impact": "难以对照「双轨并进」标准核验季度执行质量",
                            "action": "固化月度例会纪要并输出支部年度能力提升清单",
                        },
                        {
                            "risk": "跨部门专项攻坚职责交叉",
                            "impact": "导致关键验收节点延误且缺少责任追溯依据",
                            "action": "明确唯一终责人并按「闭环销号」制度逐项销账",
                        },
                    ],
                },
            ],
        }], project_id="p0-cjk")
        with tempfile.TemporaryDirectory(prefix="htr-p0-cjk-") as tmp:
            built = Path(tmp) / "built"
            pptx_out = Path(tmp) / "cjk-regression.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built)["status"], "pass")
            res = ppt_runtime.export_project(built, pptx_out, built / "tokens.json")
            self.assertEqual(res["status"], "pass")
            ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            with ZipFile(pptx_out) as zf:
                slide_xml = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            para_lines = []
            for p_el in slide_xml.findall(".//a:p", ns):
                txt = "".join(t.text or "" for t in p_el.findall(".//a:t", ns)).strip()
                if txt:
                    para_lines.append(txt)
            # Verify card body text actually wrapped into multiple lines in native PPTX XML
            self.assertGreaterEqual(len(para_lines), 8, f"Expected multi-line wrapped native PPTX paragraphs: {para_lines}")
            for ln in para_lines:
                if len(ln) == 1 and "\u4e00" <= ln <= "\u9fff":
                    self.fail(f"Found 1-character CJK orphan line in exported PPTX XML: {para_lines}")
            joined = "\n".join(para_lines)
            self.assertIn("「双轨并进」", joined, f"Quoted phrase torn across lines: {para_lines}")
            self.assertIn("「闭环销号」", joined, f"Quoted phrase torn across lines: {para_lines}")

    def test_05_deferred_registry_honesty_and_github_ci_present(self):
        reg_txt = (PROJECT / "evaluation" / "deferred-work-registry.yaml").read_text(encoding="utf-8")
        self.assertIn('id: "route-ir-svg-dynamic-snap-connectors"', reg_txt)
        self.assertIn('maturity: "EXPERIMENTAL"', reg_txt)
        self.assertIn("49.35%", reg_txt)
        ci_path = PROJECT / ".github" / "workflows" / "ci.yml"
        self.assertTrue(ci_path.is_file(), "GitHub Actions CI workflow missing")
        ci_txt = ci_path.read_text(encoding="utf-8")
        self.assertIn("tools/package_skills.py check", ci_txt)
        self.assertIn("eval_infra.py check-private-boundary", ci_txt)
        self.assertIn("unittest discover", ci_txt)


if __name__ == "__main__":
    unittest.main()
