"""End-to-end tests for v0.26.0:
- Single-topology top-centered layout (16px under rule + horizontally centered, bottom footer)
- 10 new native-editable consulting/system topologies (incl. step_sequence, sequence_diagram,
  fishbone_cause, porter_value_chain, org_chart, mind_map, pyramid_tiers, onion_layers,
  value_matrix, bridge_gap)
- All 68 FT Visual Vocabulary charts callable via ui.ft_chart + discover --charts + 3 FT Contact Sheets
- Full think-cell engine (legend_position top/right/direct/none, data labels & auto-contrast,
  number_format, highlight_categories, diff/cagr/pp_diff/bracket annotations,
  target/average/median/OLS linear_trend reference lines, verifiable formulas)
- Legacy pruning (6 retired UI blocks hidden from active catalog yet backward-compatible;
  23 superseded templates filtered from default discover --templates leaving 19 active)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SKILL_SRC = PROJECT / "skill-src/how-to-report"
SCRIPTS = SKILL_SRC / "scripts"
ENGINE = SCRIPTS / "report_engine.py"
sys.path[:0] = [str(SCRIPTS), str(PROJECT / "skill-src/shared/scripts")]

import ppt_runtime  # noqa: E402
from presentation_chart_assets import chart_assets, compute_chart_formulas  # noqa: E402
from presentation_compiler import build_project  # noqa: E402
from presentation_copy_budget import copy_budget  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_ui_blocks import (  # noqa: E402
    FT_CHART_SHEETS,
    LEGACY_UI_BLOCKS,
    SUPERSEDED_TEMPLATE_DESIGNS,
    UI_BLOCKS,
    lower_ui_block,
)
from report_ppt import TemplateInputError  # noqa: E402

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"


class FtThinkcellAndTopologiesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="htr-ft-thinkcell-")
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _base_doc(self, project_id, pages):
        return {
            "schema_version": "0.1", "project_id": project_id, "revision": 1,
            "brief": {"audience": "经营班子与评审会", "design_profile": profile_identity(), "palette_id": "classic"},
            "sources": [], "facts": {}, "pages": pages,
        }

    def test_ten_new_topologies_export_native_shapes_top_centered_and_negative_gates(self):
        new_ten = [
            "step_sequence", "sequence_diagram", "fishbone_cause", "porter_value_chain",
            "org_chart", "mind_map", "pyramid_tiers", "onion_layers", "value_matrix", "bridge_gap",
        ]
        pages = []
        for idx, bname in enumerate(new_ten, 1):
            pages.append({
                "id": f"t{idx:02d}-{bname.replace('_', '-')}", "kind": "layout",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "kicker": f"{idx:02d} 专题拓扑",
                     "title": f"拓扑示范 {idx}", "takeaway": f"核心论点总结 {idx}：主次聚焦且结构清晰"},
                    UI_BLOCKS[bname]["example"],
                    {"id": f"f{idx}", "block": "source_footer", "text": "来源：合成演示样例。"},
                ],
            })
        doc = self._base_doc("ten-new-topologies", pages)
        cb = copy_budget(doc)
        self.assertEqual(cb["voice_flagged_pages"], [])
        self.assertEqual(cb["focus_flagged_pages"], [])
        out = self.root / "ten_built"
        build_project(doc, out, geometry_policy="computed")
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        pptx = self.root / "ten.pptx"
        exp = ppt_runtime.export_project(out, pptx, out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["counts"]["slides"], 10)
        with ZipFile(pptx) as zf:
            for idx in range(1, 11):
                xml = ET.fromstring(zf.read(f"ppt/slides/slide{idx}.xml"))
                self.assertGreaterEqual(len(xml.findall(f".//{{{NS_P}}}grpSp")), 1)
                self.assertEqual(len(xml.findall(f".//{{{NS_P}}}pic")), 0)

        # Verify single-topology top-centered rhythm on Slide 1 (step_sequence) and Slide 2 (sequence_diagram)
        ns_svg = "{http://www.w3.org/2000/svg}"
        for fname, hid, fid in (("01_t01-step-sequence.svg", "h1", "f1"), ("02_t02-sequence-diagram.svg", "h2", "f2")):
            svg = ET.fromstring((out / "svg_output" / fname).read_text(encoding="utf-8"))
            rule_y = next(float(el.get("y")) + float(el.get("height", "0"))
                          for el in svg.iter(f"{ns_svg}rect") if el.get("id") == f"{hid}--rule")
            grp_bounds = next(el.get("data-pptx-bounds")
                              for el in svg.iter(f"{ns_svg}g") if el.get("data-pptx-object") == "group")
            _, gy, _, _ = [float(x) for x in grp_bounds.split()]
            foot_y = next(float(el.get("y")) for el in svg.iter(f"{ns_svg}text") if el.get("id") == fid)
            self.assertLessEqual(gy - rule_y, 22.0, f"{fname} should be top-centered without excess top void")
            self.assertGreaterEqual(foot_y, 660.0)

        # Negative validation gates on new topologies
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "bad_seq", "block": "sequence_diagram",
                            "participants": [{"id": "a", "label": "A"}], "messages": []})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "bad_fish", "block": "fishbone_cause", "effect": "X", "bones": [{"category": "OnlyOne"}]})
        with self.assertRaises(TemplateInputError):
            lower_ui_block({"id": "bad_vm", "block": "value_matrix", "rows": ["R1", "R2"], "cols": ["C1", "C2"],
                            "cells": [{"row": 3, "col": 0, "title": "OOB"}]})

    def test_thinkcell_engine_formulas_reference_lines_legends_and_marimekko(self):
        # 1. Verifiable Decimal/statistical formula evaluator
        data_stack = {
            "unit": "万元",
            "categories": ["2023", "2024", "2025", "2026E"],
            "series": [
                {"name": "存量基盘", "values": [240, 260, 285, 300]},
                {"name": "新增业务", "values": [60, 85, 115, 160]},
            ],
            "annotations": [
                {"type": "cagr", "from": "2023", "to": "2026E", "periods": 3, "label": "3Y CAGR"},
                {"type": "bracket", "from": "2023", "to": "2024", "label": "前两年合计", "agg": "sum"},
            ],
            "reference_lines": [
                {"kind": "target", "value": 420, "label": "目标线", "tone": "risk"},
                {"kind": "average", "series": "total", "label": "四年均值"},
            ],
            "formulas": [
                {"label": "总和", "op": "sum", "series": "total"},
                {"label": "均值", "op": "mean", "series": "total"},
                {"label": "3Y CAGR", "op": "cagr", "from": "2023", "to": "2026E", "periods": 3, "series": "total"},
                {"label": "首尾增幅", "op": "change_pct", "from": "2023", "to": "2026E", "series": "total"},
            ],
        }
        computed = compute_chart_formulas("chart.stacked-column-bar", data_stack)
        by_op = {f["op"]: f for f in computed}
        self.assertAlmostEqual(by_op["sum"]["value"], 1505.0, places=3)
        self.assertAlmostEqual(by_op["mean"]["value"], 376.25, places=3)
        self.assertAlmostEqual(by_op["cagr"]["value"], ((460 / 300) ** (1 / 3) - 1) * 100, places=2)
        self.assertAlmostEqual(by_op["change_pct"]["value"], (460 - 300) * 100 / 300, places=2)

        # 2. Build a 4-slide think-cell FT showcase deck and verify rendered SVG text & PPTX export
        pages = [
            {
                "id": "tc1-stacked", "kind": "layout",
                "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "01 增长结构", "title": "收入构成与复合增速",
                     "takeaway": "四年复合增速 +15.3%，新增业务驱动 2026E 突破 420 万元目标线"},
                    {"id": "c1", "block": "ft_chart", "asset": "chart.stacked-column-bar", "data": data_stack,
                     "options": {"show_totals": True, "show_values": True, "legend_position": "direct", "number_format": "comma"}},
                    {"id": "f1", "block": "source_footer", "text": "来源：财务预算台账（合成测试）。"},
                ],
            },
            {
                "id": "tc2-marimekko", "kind": "layout",
                "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "02 结构拆解", "title": "区域 × 产品线马赛克结构",
                     "takeaway": "华东大区占全盘 38% 且高毛利产品占比领先，为核心发力区"},
                    {"id": "c2", "block": "ft_chart", "asset": "chart.marimekko",
                     "data": {
                         "unit": "万元",
                         "categories": ["华东", "华南", "华北", "西南"],
                         "series": [{"name": "核心产品", "values": [95, 62, 48, 25]}, {"name": "传统业务", "values": [45, 38, 32, 25]}],
                         "annotations": [{"type": "diff", "from": "西南", "to": "华东", "label": "华东对比西南"}],
                     },
                     "options": {"show_values": True, "show_totals": True, "label_content": "both", "legend_position": "top"}},
                    {"id": "f2", "block": "source_footer", "text": "来源：区域销售明细（合成测试）。"},
                ],
            },
            {
                "id": "tc3-scatter-ols", "kind": "layout",
                "blocks": [
                    {"id": "h3", "block": "slide_header", "kicker": "03 相关回归", "title": "研发投入与降本产出相关性",
                     "takeaway": "投入与年化降本呈显著正相关（OLS 线性回归拟合度 R² > 0.90）"},
                    {"id": "c3", "block": "ft_chart", "asset": "chart.scatterplot",
                     "data": {
                         "series": [{"name": "产线样本", "points": [[10, 22], [20, 41], [30, 58], [40, 81], [50, 99]]}],
                         "point_labels": ["1号线", "2号线", "3号线", "4号线", "5号线"],
                         "reference_lines": [{"kind": "linear_trend", "series": 0, "show_equation": True, "tone": "focus"}],
                         "formulas": [{"label": "拟合度", "op": "r_squared", "series": 0}],
                     },
                     "options": {"legend_position": "none", "x_label": "投入（万元）", "y_label": "年化降本（万元）"}},
                    {"id": "f3", "block": "source_footer", "text": "来源：产线技改台账（合成测试）。"},
                ],
            },
            {
                "id": "tc4-highlight-col", "kind": "layout",
                "blocks": [
                    {"id": "h4", "block": "slide_header", "kicker": "04 重点聚焦", "title": "各大区核验滞后天数",
                     "takeaway": "仅华东区滞后 16 天显著高于均值，其余四大区均受控"},
                    {"id": "c4", "block": "ft_chart", "asset": "chart.ordered-column",
                     "data": {
                         "unit": "天",
                         "categories": ["华东", "华南", "华中", "华北", "西南"],
                         "series": [{"name": "滞后天数", "values": [16, 4, 3, 2, 1]}],
                         "reference_lines": [{"kind": "average", "series": 0, "label": "大区均值"}],
                         "formulas": [{"label": "中位数", "op": "median", "series": 0}, {"label": "峰谷差", "op": "spread", "series": 0}],
                     },
                     "options": {"show_values": True, "highlight_categories": ["华东"], "highlight_tone": "risk", "legend_position": "none"}},
                    {"id": "f4", "block": "source_footer", "text": "来源：项目进度台账（合成测试）。"},
                ],
            },
        ]
        doc = self._base_doc("thinkcell-ft-4", pages)
        out = self.root / "tc_built"
        build_project(doc, out, geometry_policy="computed")
        self.assertEqual(ppt_runtime.check_project(out, out / "tokens.json")["status"], "pass")
        exp = ppt_runtime.export_project(out, self.root / "tc.pptx", out / "tokens.json")
        self.assertEqual(exp["status"], "pass")
        svg1 = (out / "svg_output/01_tc1-stacked.svg").read_text(encoding="utf-8")
        self.assertIn("3Y CAGR +15.3%", svg1)
        self.assertIn("前两年合计", svg1)
        self.assertIn("目标线 420", svg1)
        svg2 = (out / "svg_output/02_tc2-marimekko.svg").read_text(encoding="utf-8")
        self.assertIn("140 (38%)", svg2)
        svg3 = (out / "svg_output/03_tc3-scatter-ols.svg").read_text(encoding="utf-8")
        self.assertIn("R²=", svg3)
        self.assertIn("5号线", svg3)

    def test_discover_charts_ft_sheets_and_legacy_cleanup(self):
        # 1. discover --charts returns all 68 FT charts + 9 Chinese categories + 3 FT sheets
        res = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE), "discover", "--charts"],
                             capture_output=True, text=True, check=True)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["count"], 68)
        self.assertEqual(len(payload["ft_categories"]), 9)
        self.assertEqual(len(payload["ft_chart_sheets"]), 3)

        # 2. All 3 FT Contact Sheets exist and match index.json SHA-256 hashes (covering all 68 charts)
        sheets_dir = SKILL_SRC / "assets/design-system/contact-sheets"
        idx = json.loads((sheets_dir / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(idx["ft_chart_count"], 68)
        self.assertEqual(len(idx["ft_chart_sheets"]), 3)
        covered = set()
        for entry in idx["ft_chart_sheets"]:
            png = SKILL_SRC / entry["path"]
            self.assertTrue(png.is_file(), f"missing FT sheet {png}")
            self.assertEqual(hashlib.sha256(png.read_bytes()).hexdigest(), entry["sha256"])
            covered.update(entry["charts"])
        self.assertEqual(covered, {c["id"] for c in chart_assets()})
        self.assertEqual(len(FT_CHART_SHEETS), 3)

        # 3. Legacy cleanup: 6 retired blocks absent from active UI_BLOCKS yet still lower cleanly for legacy decks
        self.assertEqual(len(LEGACY_UI_BLOCKS), 6)
        for old_id in LEGACY_UI_BLOCKS:
            self.assertNotIn(old_id, UI_BLOCKS)
        node = lower_ui_block({"id": "old_cmp", "block": "compare_columns",
                               "columns": [{"title": "A", "items": ["x"]}, {"title": "B", "items": ["y"]}]})
        self.assertEqual(node["id"], "old_cmp")

        # 4. Template pruning: default discover --templates returns 19 non-overlapping active templates (23 superseded filtered)
        res_t = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE), "discover", "--templates"],
                               capture_output=True, text=True, check=True)
        tp = json.loads(res_t.stdout)
        self.assertEqual(tp["count"], 19)
        self.assertEqual(tp["superseded_filtered"], len(SUPERSEDED_TEMPLATE_DESIGNS))
        res_all = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE), "discover", "--all-templates"],
                                 capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(res_all.stdout)["count"], 42)


if __name__ == "__main__":
    unittest.main()
