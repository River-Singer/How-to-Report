"""Tests for v0.37 Batch 3: 4 Governance/Curve/Lineage Blocks + 4 Chart Skins + Curve Restraint + ZH/EN/DE Calibration."""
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
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS  # noqa: E402
from presentation_ui_diagrams import text_width  # noqa: E402
from presentation_ui_styles import CHART_STYLE_VARIANTS, recommend_visual_skin, style_variants_catalog  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402

P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
BATCH3_BLOCKS = ("causal_loop", "executive_dashboard", "governance_escalation", "data_lineage_flow")


class V037Batch3Tests(unittest.TestCase):
    def test_01_batch3_blocks_and_4_chart_skins_registered_and_routed(self):
        clear_compiler_caches()
        self.assertGreaterEqual(len(UI_BLOCKS), 71)
        reg = load_asset_registry()
        self.assertEqual(reg["counts"]["ui_block"], len(UI_BLOCKS))
        self.assertEqual(reg["counts"]["page_template"], 25)
        self.assertEqual(reg["counts"]["ft_chart"], 68)
        self.assertEqual(len(CHART_STYLE_VARIANTS), 4)
        cat = style_variants_catalog()
        self.assertEqual(cat["chart_styles_count"], 4)

        for bid in BATCH3_BLOCKS:
            self.assertIn(bid, UI_BLOCKS)
            self.assertIn(bid, DIAGRAM_BLOCKS)

        probes = [
            ("画系统动力学因果回路图展示增强回路 R+ 正负反馈恶性循环", "ui.causal_loop"),
            ("画一页高管驾驶舱用红黄绿 RAG 信号灯汇总健康度与升级项", "ui.executive_dashboard"),
            ("画 L1 到 L4 分级授权阶梯与审批权限升级路径及 SLA", "ui.governance_escalation"),
            ("画三层端到端数据血缘流向图追溯上游源系统到下游消费", "ui.data_lineage_flow"),
        ]
        for q, exp in probes:
            res = route_visual(q)
            self.assertEqual(res["primary_recommendation"]["target"], exp, f"query={q!r}")

        # Verify chart skin recommendation on ft_chart
        sk_fin = recommend_visual_skin("ui.ft_chart", intent="财务审计精准核对预算明细")
        self.assertEqual(sk_fin["recommended_chart_style"], "finance_audit")
        sk_corp = recommend_visual_skin("ui.ft_chart", intent="日常汇报", has_theme_pack=True)
        self.assertEqual(sk_corp["recommended_chart_style"], "corporate_theme")

    def test_02_batch3_blocks_and_chart_skins_export_to_native_pptx_zero_raster(self):
        author = {
            "schema_version": "0.1", "project_id": "v037-batch3-e2e", "revision": 1,
            "brief": {"audience": "Batch 3 回归", "palette_id": "classic"},
            "sources": [], "facts": {},
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "analysis", "padding": [50, 26, 50, 22], "gap": 12, "job": "causal loop", "notes": "n1", "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "01", "title": "系统因果回路", "takeaway": "R+ 回路"},
                    dict(UI_BLOCKS["causal_loop"]["example"]),
                ]},
                {"id": "p2", "kind": "layout", "intent": "summary", "padding": [50, 26, 50, 22], "gap": 12, "job": "exec dashboard", "notes": "n2", "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "02", "title": "高管 RAG 驾驶舱", "takeaway": "红黄绿灯"},
                    dict(UI_BLOCKS["executive_dashboard"]["example"]),
                ]},
                {"id": "p3", "kind": "layout", "intent": "decision", "padding": [50, 26, 50, 22], "gap": 12, "job": "gov escalation", "notes": "n3", "blocks": [
                    {"id": "h3", "block": "slide_header", "kicker": "03", "title": "分级授权阶梯", "takeaway": "L1-L4 升级"},
                    dict(UI_BLOCKS["governance_escalation"]["example"]),
                ]},
                {"id": "p4", "kind": "layout", "intent": "architecture", "padding": [50, 26, 50, 22], "gap": 12, "job": "data lineage", "notes": "n4", "blocks": [
                    {"id": "h4", "block": "slide_header", "kicker": "04", "title": "数据血缘流向", "takeaway": "三层血缘"},
                    dict(UI_BLOCKS["data_lineage_flow"]["example"]),
                ]},
                {"id": "p5", "kind": "layout", "intent": "comparison", "padding": [50, 26, 50, 22], "gap": 12, "job": "chart skins", "notes": "n5", "blocks": [
                    {"id": "h5", "block": "slide_header", "kicker": "05", "title": "图表正交皮肤对比", "takeaway": "4 套皮肤"},
                    {"id": "sp", "block": "split", "ratios": [1, 1], "column_gap": 24, "items": [
                        {"id": "c1", "block": "ft_chart", "asset": "chart.line", "data": {"categories": ["Q1", "Q2", "Q3"], "series": [{"name": "A", "values": [10, 20, 15]}]}, "options": {"chart_style": "consulting_minimal"}},
                        {"id": "c2", "block": "ft_chart", "asset": "chart.line", "data": {"categories": ["Q1", "Q2", "Q3"], "series": [{"name": "A", "values": [10, 20, 15]}]}, "options": {"chart_style": "finance_audit"}},
                    ]},
                ]},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            ap = t / "a.json"
            bdir = t / "build"
            pptx = t / "batch3.pptx"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "computed",
                 "--input", str(ap), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                for i in range(1, 6):
                    root = ET.fromstring(zf.read(f"ppt/slides/slide{i}.xml"))
                    self.assertEqual(len(root.findall(f".//{P_NS}pic")), 0, f"slide{i} must have zero raster fallback")

    def test_03_zh_en_de_text_width_calibration_and_curve_restraint_docs(self):
        # German umlauts must be measured as proportional Latin (~0.54*size), never full-width CJK (1.0*size)
        self.assertLess(text_width("äöüß", 14, False), 14 * 4 * 0.65)
        self.assertAlmostEqual(text_width("上汽大众", 14, False), 56.0, places=3)
        # Narrow Latin string must be measurably narrower than wide Latin string of same length
        self.assertLess(text_width("ililil", 14, False), text_width("mwMWmw", 14, False) * 0.5)

        # Curve restraint guidance present in both HTR ppt-handoff.md and bd-htr-handoff.md + i18n calibration doc
        ppt_handoff = (PROJECT_ROOT / "skill-src/how-to-report/references/ppt-handoff.md").read_text(encoding="utf-8")
        bd_handoff = (PROJECT_ROOT / "skill-src/how-to-report/references/bd-htr-handoff.md").read_text(encoding="utf-8")
        i18n_doc = (PROJECT_ROOT / "skill-src/how-to-report/references/multilingual-text-width-calibration.md").read_text(encoding="utf-8")
        self.assertIn("最多 1–2 页", ppt_handoff)
        self.assertIn("render_bezier_curve_svg", ppt_handoff)
        self.assertIn("不得默认要求画曲线", bd_handoff)
        self.assertIn("Qualitätssicherung", i18n_doc)

    def test_04_copy_budget_tracks_all_diagram_blocks_and_template_designs(self):
        from presentation_copy_budget import SKIP_KEYS, VISUAL_TOPOLOGY_BLOCKS, copy_budget

        # Every DIAGRAM_BLOCKS member MUST be recognized by copy_budget as a visual block
        missing = set(DIAGRAM_BLOCKS) - set(VISUAL_TOPOLOGY_BLOCKS)
        self.assertEqual(missing, set(), f"Missing from VISUAL_TOPOLOGY_BLOCKS: {missing}")
        for k in ("table_style", "card_style", "flow_style", "chart_style", "design"):
            self.assertIn(k, SKIP_KEYS)
        cb = copy_budget({
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "summary", "blocks": [
                    {"id": "b1", "block": "organic_split_focus", "card_style": "top_accent_white", "context_cards": [{"headline": "甲"}], "action_cards": [{"title": "乙"}]},
                ]},
                {"id": "p2", "kind": "layout", "intent": "comparison", "blocks": [
                    {"id": "b2", "block": "template_design", "design": "design.split/chart-left-insight-right", "content": {"headline": "丙"}},
                ]},
                {"id": "p3", "kind": "layout", "intent": "process", "blocks": [
                    {"id": "b3", "block": "template_design", "design": "design.timeline/roadmap-banded", "content": {"risk_strip": "丁"}},
                ]},
            ],
        })
        self.assertEqual(cb["pages"][0]["primary_visual"], "ui.organic_split_focus")
        self.assertEqual(cb["pages"][1]["primary_visual"], "ui.template_design:design.split/chart-left-insight-right")
        self.assertEqual(cb["pages"][2]["primary_visual"], "ui.template_design:design.timeline/roadmap-banded")
        self.assertEqual(cb["visual_flagged_pages"], [])
        self.assertEqual(cb["deck_visual_flags"], [])


if __name__ == "__main__":
    unittest.main()
