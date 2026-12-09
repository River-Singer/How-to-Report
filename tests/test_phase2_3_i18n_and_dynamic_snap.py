"""Phase 2.3 Tests: Japanese & Long-URL Wrapping Calibration + canvas_svg Dynamic Snap Connectors."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
ENG_SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
for p in (str(SCRIPTS), str(SHARED), str(ENG_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_compiler as pcomp  # noqa: E402
import presentation_ui_diagrams as pdiag  # noqa: E402
import ppt_runtime  # noqa: E402
import text_measure as tm  # noqa: E402


class Phase23I18nAndDynamicSnapTests(unittest.TestCase):
    def test_01_long_url_splits_cleanly_at_breakpoints_with_zero_overflow(self):
        url = "https://enterprise.example.com/api/v2/governance/quota-approval?dept=engineering&year=2026&mode=audit"
        lines, widths, oversized = tm.wrap_text(url, size=16.0, max_width=280.0, family="Calibri")
        self.assertGreaterEqual(len(lines), 3, f"Expected multi-line URL wrap: {lines}")
        self.assertNotEqual(lines[0], "https://", f"Scheme should stay attached to host: {lines}")
        self.assertEqual(oversized, [], f"Long URL should never overflow max_width: {oversized}")
        self.assertTrue(all(w <= 280.0 + 1e-6 for w in widths))
        self.assertEqual("".join(lines), url)

    def test_02_japanese_mixed_script_orphan_and_kinsoku_protection(self):
        ja = "ガバナンス体制の強化と四半期レビューにより品質管理プロセスを標準化する"
        lines, widths, oversized = tm.wrap_text(ja, size=18.67, max_width=320.0, family="Microsoft YaHei")
        self.assertGreaterEqual(len(lines), 2)
        self.assertEqual(oversized, [])
        # Never strand a single lone Japanese kana/kanji character on the final line
        self.assertGreaterEqual(len(lines[-1].strip()), 2, f"Japanese 1-char orphan found: {lines}")
        # Half-width Katakana calibrated narrower than full-width Kanji in SVG text_width
        w_half = pdiag.text_width("ｼｽﾃﾑ移行", 16.0)
        w_full = pdiag.text_width("システム移行", 16.0)
        self.assertLess(w_half, w_full)

    def test_03_canvas_svg_dynamic_snap_connector_emits_native_stcxn_and_endcxn(self):
        snap_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="900" height="220" viewBox="0 0 900 220">
  <rect x="0" y="0" width="900" height="220" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>
  <rect id="n_a" data-htr-snap-node="svg_node_a" x="40" y="60" width="180" height="72" rx="8" fill="#EBF5FF" stroke="#0077C8" stroke-width="2"/>
  <text x="130" y="102" text-anchor="middle" font-family="Microsoft YaHei" font-size="16" font-weight="700" fill="#0077C8">起点</text>
  <rect id="n_b" data-htr-snap-node="svg_node_b" x="440" y="60" width="180" height="72" rx="8" fill="#FEF2F2" stroke="#CB333B" stroke-width="2"/>
  <text x="530" y="102" text-anchor="middle" font-family="Microsoft YaHei" font-size="16" font-weight="700" fill="#CB333B">终点</text>
  <line id="c_svg" data-htr-connector="true" data-htr-prst="bentConnector3" data-htr-start-node="svg_node_a" data-htr-start-site="3" data-htr-end-node="svg_node_b" data-htr-end-site="1" x1="220" y1="96" x2="440" y2="96" stroke="#0077C8" stroke-width="2.5"/>
</svg>"""
        doc = {
            "schema_version": "0.1",
            "project_id": "p23-snap-test",
            "revision": 1,
            "brief": {"audience": "Tech", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [{
                "id": "p1",
                "kind": "scene",
                "intent": "demo",
                "elements": [{
                    "id": "snap_canvas",
                    "type": "canvas_svg",
                    "frame": [80.0, 200.0, 900.0, 220.0],
                    "svg": snap_svg,
                }],
            }],
        }
        with tempfile.TemporaryDirectory(prefix="htr-p23-snap-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "snap.pptx"
            pcomp.build_project(doc, built, geometry_policy="legacy-replay")
            self.assertEqual(ppt_runtime.check_project(built)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            ns = {
                "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
                "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
            }
            with ZipFile(pptx) as zf:
                slide = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            cxns = slide.findall(".//p:cxnSp", ns)
            self.assertEqual(len(cxns), 1, "Expected 1 native <p:cxnSp> inside canvas_svg group")
            st = cxns[0].find(".//a:stCxn", ns)
            en = cxns[0].find(".//a:endCxn", ns)
            self.assertIsNotNone(st, "Missing <a:stCxn> binding")
            self.assertIsNotNone(en, "Missing <a:endCxn> binding")
            self.assertEqual(st.get("idx"), "3")
            self.assertEqual(en.get("idx"), "1")
            # Referenced shape IDs must exist on actual slide shapes!
            shape_ids = {sp.find("p:nvSpPr/p:cNvPr", ns).get("id") for sp in slide.findall(".//p:sp", ns)}
            self.assertIn(st.get("id"), shape_ids)
            self.assertIn(en.get("id"), shape_ids)


if __name__ == "__main__":
    unittest.main()
