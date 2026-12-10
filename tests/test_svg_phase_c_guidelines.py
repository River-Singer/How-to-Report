"""Phase C Tests: AI SVG Illustration Guidelines Lock & Dynamic-Snap Connector Native Arrowheads."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (str(HTR_SCRIPTS), str(SHARED_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ppt_runtime
import presentation_compiler as pcomp


NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}


class SVGPhaseCGuidelinesAndSnapArrowTests(unittest.TestCase):
    def test_01_svg_illustration_guidelines_and_antitriggers_locked_in_source_and_built(self):
        checks = [
            (
                PROJECT_ROOT / "skill-src" / "how-to-report" / "references" / "ppt-handoff.md",
                [
                    "AI 手画 SVG 原画与插图使用与排版规范",
                    "ui.hero_backdrop",
                    "ui.editorial_split",
                    "ui.annotated_illustration",
                    "ui.spot_card_grid",
                    "asvg:svgBlip",
                    "删图检验",
                    "不为画而画",
                    "IT / 网络 / 安全部署架构",
                    "external-app|firewall|load-balancer|api-gateway",
                    "渐变谨慎使用硬红线",
                    "正文默认纯色扁平",
                    "严禁替代量化数据图表",
                    "严禁替代明细核对表与原样审批单",
                    "严禁覆盖企业母版（Theme Pack）锁定外壳",
                    "≤ 25–30%",
                ],
            ),
            (
                PROJECT_ROOT / "skill-src" / "shared" / "references" / "diagram-logic-and-focus.md",
                [
                    "IT/网络/安全部署架构",
                    "严禁为画而画",
                    "默认纯色扁平、禁用花哨渐变",
                ],
            ),
            (
                PROJECT_ROOT / "skill-src" / "how-to-report" / "references" / "bd-htr-handoff.md",
                [
                    "概念原画与插画介入边界",
                    "ui.editorial_split",
                    "ui.annotated_illustration",
                    "不得用概念插画替代证据",
                ],
            ),
            (
                PROJECT_ROOT / "skill-src" / "how-to-report" / "references" / "svg-asset-pipeline.md",
                [
                    "htr-svg-illustration-0.2",
                    "asvg:svgBlip",
                    "2048px",
                ],
            ),
            (
                PROJECT_ROOT / "skill-src" / "report-audit" / "SKILL.md",
                [
                    "AI 手画 SVG 插画越界或风格滥用",
                    "为画而画的纯装饰插画",
                    "正文架构图/框图/卡片滥用花哨渐变",
                    "ui.annotated_illustration",
                    "ui.hero_backdrop",
                    "<4.5:1",
                ],
            ),
        ]
        for path, required in checks:
            self.assertTrue(path.is_file(), f"Missing guideline file: {path}")
            txt = path.read_text(encoding="utf-8")
            for snippet in required:
                self.assertIn(snippet, txt, f"{path.name} missing required Phase C rule: {snippet!r}")

    def test_02_canvas_svg_dynamic_snap_connector_emits_native_arrowhead_and_bindings(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 220">
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#0B3B66"/>
      <stop offset="100%" stop-color="#0077C8"/>
    </linearGradient>
  </defs>
  <rect x="40" y="50" width="220" height="120" rx="10" fill="url(#g1)" stroke="#072847" stroke-width="2" data-htr-snap-node="a"/>
  <rect x="500" y="50" width="220" height="120" rx="10" fill="#F8FAFC" stroke="#0077C8" stroke-width="2" data-htr-snap-node="b"/>
  <line x1="260" y1="110" x2="500" y2="110" stroke="#0077C8" stroke-width="2.5" data-htr-connector="true" data-htr-start-node="a" data-htr-start-site="3" data-htr-end-node="b" data-htr-end-site="1" data-htr-end-arrow="arrow"/>
</svg>"""
        doc = {
            "schema_version": "0.1",
            "project_id": "svg-phase-c-snap-arrow",
            "revision": 1,
            "brief": {"audience": "研发", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "c1", "block": "custom_svg", "role": "diagram", "fallback": "reject", "svg": svg},
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            built = Path(td) / "built"
            pptx = Path(td) / "out.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built, built / "tokens.json")["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            self.assertEqual(len(slide.findall(".//p:pic", NS)), 0)
            cxns = slide.findall(".//p:cxnSp", NS)
            self.assertEqual(len(cxns), 1)
            self.assertIsNotNone(cxns[0].find(".//a:stCxn", NS))
            self.assertIsNotNone(cxns[0].find(".//a:endCxn", NS))
            tail = cxns[0].find(".//a:tailEnd", NS)
            self.assertIsNotNone(tail, "Dynamic-snap connector must emit native <a:tailEnd> arrowhead")
            self.assertEqual(tail.get("type"), "triangle")
            self.assertGreaterEqual(len(slide.findall(".//a:gradFill", NS)), 1)

    def test_03_diagonal_dynamic_snap_connector_auto_uses_native_curved_connector3(self):
        svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 320">
  <rect x="40" y="160" width="180" height="100" rx="8" fill="#FFFFFF" stroke="#333F48" stroke-width="2" data-htr-snap-node="left"/>
  <rect x="340" y="40" width="180" height="100" rx="8" fill="#FFFFFF" stroke="#CB333B" stroke-width="2" data-htr-snap-node="top_mid"/>
  <rect x="580" y="40" width="180" height="100" rx="8" fill="#FFFFFF" stroke="#0077C8" stroke-width="2" data-htr-snap-node="top_right"/>
  <!-- Diagonal offset -> auto curvedConnector3 -->
  <line x1="220" y1="210" x2="340" y2="90" stroke="#CB333B" stroke-width="2.2" data-htr-connector="true" data-htr-start-node="left" data-htr-start-site="3" data-htr-end-node="top_mid" data-htr-end-site="1" data-htr-end-arrow="arrow"/>
  <!-- Strictly horizontal -> crisp straight line -->
  <line x1="520" y1="90" x2="580" y2="90" stroke="#0077C8" stroke-width="2.2" data-htr-connector="true" data-htr-start-node="top_mid" data-htr-start-site="3" data-htr-end-node="top_right" data-htr-end-site="1" data-htr-end-arrow="arrow"/>
</svg>"""
        doc = {
            "schema_version": "0.1",
            "project_id": "svg-curved-snap-connector",
            "revision": 1,
            "brief": {"audience": "架构评审", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1",
                    "intent": "architecture",
                    "blocks": [
                        {"id": "c1", "block": "custom_svg", "role": "diagram", "fallback": "reject", "svg": svg},
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            built = Path(td) / "built"
            pptx = Path(td) / "out.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built, built / "tokens.json")["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            cxns = slide.findall(".//p:cxnSp", NS)
            self.assertEqual(len(cxns), 2)
            prsts = [c.find(".//a:prstGeom", NS).get("prst") for c in cxns]
            self.assertEqual(prsts, ["curvedConnector3", "line"])
            # Diagonal upward connector must also set flipV="1" so curve runs bottom-left -> top-right!
            xfrm0 = cxns[0].find(".//p:spPr/a:xfrm", NS)
            self.assertEqual(xfrm0.get("flipV"), "1")
            for c in cxns:
                self.assertIsNotNone(c.find(".//a:stCxn", NS))
                self.assertIsNotNone(c.find(".//a:endCxn", NS))
                self.assertIsNotNone(c.find(".//a:tailEnd", NS))


if __name__ == "__main__":
    unittest.main()
