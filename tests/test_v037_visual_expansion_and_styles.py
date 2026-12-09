"""Tests for v0.37 P2-2 Visual Archetype Expansion (53 -> 63) & Orthogonal Multi-Style Skins."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from presentation_semantic_compiler import clear_compiler_caches, load_asset_registry  # noqa: E402
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS, ui_block_catalog  # noqa: E402
from presentation_ui_styles import CARD_STYLE_VARIANTS, FLOW_STYLE_VARIANTS, TABLE_STYLE_VARIANTS  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402

A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
NEW_10_BLOCKS = (
    "raci_matrix", "swot_grid", "risk_heatmap", "maturity_ladder", "okr_cascade",
    "service_blueprint", "vsm_flow", "kanban_board", "option_cards", "pros_cons_balance",
)


class V037VisualExpansionAndStylesTests(unittest.TestCase):
    def test_01_registry_counts_63_blocks_150_assets_and_20_style_skins(self):
        clear_compiler_caches()
        self.assertGreaterEqual(len(UI_BLOCKS), 63)
        self.assertGreaterEqual(len(DIAGRAM_BLOCKS), 47)
        self.assertEqual(len(ui_block_catalog()), len(UI_BLOCKS))
        for bid in NEW_10_BLOCKS:
            self.assertIn(bid, UI_BLOCKS)
            self.assertIn(bid, DIAGRAM_BLOCKS)
        reg = load_asset_registry()
        self.assertEqual(reg["counts"]["ui_block"], len(UI_BLOCKS))
        self.assertGreaterEqual(len(reg["assets"]), 150)
        self.assertEqual(len(TABLE_STYLE_VARIANTS), 8)
        self.assertEqual(len(CARD_STYLE_VARIANTS), 7)
        self.assertEqual(len(FLOW_STYLE_VARIANTS), 5)

        proc = subprocess.run(
            [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "discover", "--styles"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cat = json.loads(proc.stdout)
        self.assertEqual(cat["table_styles_count"], 8)
        self.assertEqual(cat["card_styles_count"], 7)
        self.assertIn("full_grid_white", cat["table_styles"])
        self.assertIn("bottom_rule_white", cat["table_styles"])

    def test_02_router_targets_new_archetypes(self):
        checks = [
            ("用 RACI 权责矩阵明确四个部门的唯一终责", "ui.raci_matrix"),
            ("画一页 SWOT 战略四宫格分析内部优势与外部机会", "ui.swot_grid"),
            ("按发生概率与影响程度画 5x5 风险评估矩阵热力图", "ui.risk_heatmap"),
            ("展示治理能力 L1 到 L5 成熟度阶梯当前水位与目标水位", "ui.maturity_ladder"),
            ("将季度 OKR 关键结果与落地举措做战略解码指标树", "ui.okr_cascade"),
            ("画客户动作与前台后台可见线互动线的服务蓝图", "ui.service_blueprint"),
            ("精益价值流图 VSM 对比工序增值时间与等待库存", "ui.vsm_flow"),
            ("用看板状态列墙跟踪迭代 WIP 在制品与阻塞项", "ui.kanban_board"),
            ("将三套报价方案做成档位对比推荐方案卡", "ui.option_cards"),
            ("用利弊权衡正反收益与风险双栏总结拍板建议", "ui.pros_cons_balance"),
        ]
        for intent, expected in checks:
            res = route_visual(intent)
            self.assertEqual(res["primary_recommendation"]["target"], expected, f"intent={intent!r} got {res['primary_recommendation']['target']}")

    def test_03_native_pptx_table_styles_full_grid_white_vs_bottom_rule_white(self):
        # Verify real native PowerPoint <a:tbl> cell borders & white fill across user-requested table styles!
        cols = ["科目", "2024 实际", "2025 实际", "同比变动"]
        rows = [["研发投入", "120 万", "135 万", "+15 万"], ["算力费用", "85 万", "72 万", "-13 万"]]
        author = {
            "schema_version": "0.1",
            "project_id": "v037-table-and-card-skins",
            "revision": 1,
            "brief": {"audience": "财务评审", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1-full-grid-white", "kind": "layout", "intent": "comparison",
                    "padding": [50, 26, 50, 22], "gap": 12,
                    "job": "Verify black 4-side full-grid border with white fill table style",
                    "notes": "Table style full_grid_white check.",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "kicker": "表格样式 01", "title": "黑色四周描边加白色填充", "takeaway": "全框边界适合精确核对"},
                        {"id": "t1", "block": "evidence_table", "table_style": "full_grid_white", "columns": cols, "rows": rows},
                    ],
                },
                {
                    "id": "p2-bottom-rule-white", "kind": "layout", "intent": "comparison",
                    "padding": [50, 26, 50, 22], "gap": 12,
                    "job": "Verify black bottom-only border with white fill table style and bottom-rule cards",
                    "notes": "Table style bottom_rule_white and card_style check.",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "表格样式 02", "title": "黑色底部描边加白色填充", "takeaway": "无竖线极简底线适合高管扫读"},
                        {"id": "k2", "block": "kpi_strip", "card_style": "bottom_rule_white", "items": [
                            {"label": "总预算", "value": "207", "unit": "万", "highlight": True},
                            {"label": "净增量", "value": "+2", "unit": "万"},
                        ]},
                        {"id": "t2", "block": "evidence_table", "table_style": "bottom_rule_white", "columns": cols, "rows": rows},
                    ],
                },
                {
                    "id": "p3-booktabs-and-hi", "kind": "layout", "intent": "comparison",
                    "padding": [50, 26, 50, 22], "gap": 12,
                    "job": "Verify booktabs_academic and highlight_col native table styles",
                    "notes": "Booktabs and highlight_col verification.",
                    "blocks": [
                        {"id": "h3", "block": "slide_header", "kicker": "表格样式 03", "title": "三线表与推荐列高亮", "takeaway": "多样式正交切换"},
                        {"id": "t3", "block": "evidence_table", "table_style": "highlight_col", "highlight_column": 2, "columns": cols, "rows": rows},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            apath = tdir / "author.json"
            bdir = tdir / "build"
            pptx = tdir / "table-skins.pptx"
            apath.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--input", str(apath), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                s1 = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                s2 = ET.fromstring(zf.read("ppt/slides/slide2.xml"))

            def _assert_white_fill(tcPr):
                sf = tcPr.find(f"{A_NS}solidFill")
                self.assertIsNotNone(sf, "cell missing solidFill")
                srgb = sf.find(f"{A_NS}srgbClr")
                scheme = sf.find(f"{A_NS}schemeClr")
                if srgb is not None:
                    self.assertEqual(srgb.get("val"), "FFFFFF")
                else:
                    self.assertIsNotNone(scheme, "cell solidFill has neither srgbClr nor schemeClr")
                    self.assertIn(scheme.get("val"), ("bg1", "lt1"))

            def _assert_dark_border(ln, label: str):
                self.assertIsNotNone(ln, f"missing {label}")
                sf = ln.find(f"{A_NS}solidFill")
                self.assertIsNotNone(sf, f"{label} missing solidFill")
                srgb = sf.find(f"{A_NS}srgbClr")
                scheme = sf.find(f"{A_NS}schemeClr")
                if srgb is not None:
                    self.assertEqual(srgb.get("val"), "111827")
                else:
                    self.assertIsNotNone(scheme, f"{label} solidFill has neither srgbClr nor schemeClr")
                    self.assertIn(scheme.get("val"), ("tx1", "dk1"))

            # Slide 1 (full_grid_white): every cell has white solidFill AND solid lnL, lnR, lnT, lnB
            tc_s1 = s1.findall(f".//{A_NS}tc")
            self.assertEqual(len(tc_s1), 12)
            for tc in tc_s1:
                tcPr = tc.find(f"{A_NS}tcPr")
                self.assertIsNotNone(tcPr)
                _assert_white_fill(tcPr)
                for ln_tag in ("lnL", "lnR", "lnT", "lnB"):
                    _assert_dark_border(tcPr.find(f"{A_NS}{ln_tag}"), f"full_grid_white {ln_tag}")

            # Slide 2 (bottom_rule_white): every cell has white solidFill, solid lnB, and NO solid lnL/lnR/lnT
            tc_s2 = s2.findall(f".//{A_NS}tc")
            self.assertEqual(len(tc_s2), 12)
            for tc in tc_s2:
                tcPr = tc.find(f"{A_NS}tcPr")
                self.assertIsNotNone(tcPr)
                _assert_white_fill(tcPr)
                _assert_dark_border(tcPr.find(f"{A_NS}lnB"), "bottom_rule_white lnB")
                for ln_tag in ("lnL", "lnR", "lnT"):
                    ln = tcPr.find(f"{A_NS}{ln_tag}")
                    if ln is not None:
                        self.assertIsNone(ln.find(f"{A_NS}solidFill"), f"bottom_rule_white should not have solid {ln_tag}")

    def test_04_all_10_new_archetypes_export_end_to_end_to_native_pptx(self):
        pages = []
        for idx, bid in enumerate(NEW_10_BLOCKS):
            ex = dict(UI_BLOCKS[bid]["example"])
            pages.append({
                "id": f"p{idx + 1}-{bid}",
                "kind": "layout",
                "intent": "analysis",
                "padding": [50, 26, 50, 22],
                "gap": 10,
                "job": f"End-to-end compile and PPTX export check for {bid}",
                "notes": f"Archetype {bid} verification.",
                "blocks": [
                    {"id": f"h{idx}", "block": "slide_header", "kicker": f"新增图示 {idx + 1:02d}", "title": bid, "takeaway": "原生可编辑导出校验"},
                    ex,
                ],
            })
        author = {
            "schema_version": "0.1", "project_id": "v037-new-10-archetypes", "revision": 1,
            "brief": {"audience": "评审验收", "palette_id": "classic"}, "sources": [], "facts": {}, "pages": pages,
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            apath = tdir / "author.json"
            bdir = tdir / "build"
            pptx = tdir / "new-10.pptx"
            apath.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--input", str(apath), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                slides = [n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
                self.assertEqual(len(slides), 10)


if __name__ == "__main__":
    unittest.main()
