"""Tests for v0.37 Batch 1: 4 Curve, MECE Issue-Tree, and BPMN Gateway UI Archetypes."""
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

from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS  # noqa: E402
from presentation_ui_styles import SKIN_FAMILY_BY_BLOCK, recommend_visual_skin  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402

P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
BATCH1_BLOCKS = ("organic_split_focus", "milestone_wave", "issue_tree", "bpmn_gateway_flow")


class V037Batch1ArchetypeTests(unittest.TestCase):
    def test_01_batch1_blocks_registered_and_routed(self):
        self.assertGreaterEqual(len(UI_BLOCKS), 67)
        for bid in BATCH1_BLOCKS:
            self.assertIn(bid, UI_BLOCKS)
            self.assertIn(bid, DIAGRAM_BLOCKS)
            self.assertIn(bid, SKIN_FAMILY_BY_BLOCK)

        checks = [
            ("用有机 S 曲线分隔现状盘面，再用视线牵引直指唯一核心破局动作", "ui.organic_split_focus"),
            ("画一页四季度波浪里程碑与 S-Curve 增长爬坡拐点演进曲线", "ui.milestone_wave"),
            ("按麦肯锡 MECE 议题树把企业池耗尽问题横向拆解为子假设与动作", "ui.issue_tree"),
            ("画带 XOR 菱形网关、跨轨升级支路和打回返工回退环的 BPMN 流程图", "ui.bpmn_gateway_flow"),
        ]
        for query, expected in checks:
            res = route_visual(query)
            self.assertEqual(res["primary_recommendation"]["target"], expected, f"query={query!r}")
            skin = res.get("skin_recommendation") or recommend_visual_skin(expected, query)
            self.assertIsNotNone(skin["recommended_skin"])

    def test_02_batch1_native_pptx_export_zero_raster_and_native_curves(self):
        msw_scurve = dict(UI_BLOCKS["milestone_wave"]["example"])
        msw_scurve["id"] = "msw-sc"
        msw_scurve["variant"] = "s_curve"

        author = {
            "schema_version": "0.1",
            "project_id": "v037-batch1-e2e",
            "revision": 1,
            "brief": {"audience": "Batch 1 回归验收", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {"id": "p1", "kind": "layout", "intent": "decision", "padding": [50, 26, 50, 22], "gap": 12, "job": "organic split focus", "notes": "n1", "blocks": [
                    {"id": "h1", "block": "slide_header", "kicker": "01", "title": "有机曲线双区聚焦", "takeaway": "聚焦唯一动作"},
                    dict(UI_BLOCKS["organic_split_focus"]["example"]),
                ]},
                {"id": "p2", "kind": "layout", "intent": "process", "padding": [50, 26, 50, 22], "gap": 12, "job": "milestone wave", "notes": "n2", "blocks": [
                    {"id": "h2", "block": "slide_header", "kicker": "02", "title": "波浪形里程碑", "takeaway": "节奏演进"},
                    dict(UI_BLOCKS["milestone_wave"]["example"]),
                ]},
                {"id": "p3", "kind": "layout", "intent": "process", "padding": [50, 26, 50, 22], "gap": 12, "job": "milestone s-curve", "notes": "n3", "blocks": [
                    {"id": "h3", "block": "slide_header", "kicker": "03", "title": "S-Curve 爬坡里程碑", "takeaway": "跨过拐点"},
                    msw_scurve,
                ]},
                {"id": "p4", "kind": "layout", "intent": "analysis", "padding": [50, 26, 50, 22], "gap": 12, "job": "issue tree", "notes": "n4", "blocks": [
                    {"id": "h4", "block": "slide_header", "kicker": "04", "title": "MECE 横向议题树", "takeaway": "穷尽拆解"},
                    dict(UI_BLOCKS["issue_tree"]["example"]),
                ]},
                {"id": "p5", "kind": "layout", "intent": "process", "padding": [50, 26, 50, 22], "gap": 12, "job": "bpmn gateway flow", "notes": "n5", "blocks": [
                    {"id": "h5", "block": "slide_header", "kicker": "05", "title": "BPMN 网关避障流程", "takeaway": "零穿障回退环"},
                    dict(UI_BLOCKS["bpmn_gateway_flow"]["example"]),
                ]},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            ap = t / "a.json"
            out_dir = t / "build"
            pptx = t / "batch1.pptx"
            ap.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "computed",
                 "--input", str(ap), "--output", str(out_dir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                for i in range(1, 6):
                    root = ET.fromstring(zf.read(f"ppt/slides/slide{i}.xml"))
                    self.assertEqual(len(root.findall(f".//{P_NS}pic")), 0, f"slide{i} must have zero raster fallback")
                # Slides 1, 2, 3 must contain native cubicBezTo curves!
                for i in (1, 2, 3):
                    root = ET.fromstring(zf.read(f"ppt/slides/slide{i}.xml"))
                    self.assertGreaterEqual(len(root.findall(f".//{A_NS}cubicBezTo")), 1, f"slide{i} missing native cubicBezTo")


if __name__ == "__main__":
    unittest.main()
