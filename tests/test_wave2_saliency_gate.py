"""Wave 2 Tests: Visual Saliency & Scanpath Geometry Gate (`saliency_gate.py`) + Doctor & Inspect-Brief Integration."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
for p in (SHARED_SCRIPTS, HTR_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_checklist as ac  # noqa: E402
import presentation_doctor as pd  # noqa: E402
import saliency_gate as sg  # noqa: E402


class SaliencyGatePhysicsTests(unittest.TestCase):
    def test_focal_chart_dominates_and_follows_reading_gravity(self):
        scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "p1-hdr--t", "type": "text", "frame": [48, 24, 900, 72], "font_size": 28, "bold": True},
                {"id": "p1-chart--plot", "type": "chart", "asset": "chart.waterfall", "frame": [48, 140, 760, 470], "fill": "#0077C8"},
                {"id": "p1-note--box", "type": "rect", "frame": [840, 140, 392, 470], "fill": "#F3F4F6", "stroke": "#E2E8F0"},
                {"id": "p1-note--txt", "type": "text", "frame": [860, 160, 350, 200], "font_size": 14},
                {"id": "p1-foot--t", "type": "text", "frame": [48, 672, 900, 28], "font_size": 11},
            ],
        }
        res = sg.analyze_scene_saliency(scene, page_meta={
            "deductive_hops": [
                {"hop": 1, "block_id": "p1-chart", "role": "claim", "label": "Left waterfall"},
                {"hop": 2, "block_id": "p1-note", "role": "boundary", "label": "Right note", "answers_hop": 1},
            ]
        })
        self.assertFalse(res["skipped"])
        self.assertEqual(res["focal_block_id"], "p1-chart")
        self.assertGreater(res["focal_dominance_ratio"], 0.60)
        self.assertEqual([x["block_id"] for x in res["predicted_scanpath"]], ["p1-chart", "p1-note"])
        self.assertIsNone(res["scanpath_inversion"])
        self.assertEqual(res["advisories"], [])

    def test_detects_flat_visual_hierarchy_wall_of_equal_boxes(self):
        elements = []
        for idx, (x, y) in enumerate([(48, 140), (660, 140), (48, 390), (660, 390)], 1):
            elements.append({"id": f"box{idx}--bg", "type": "rect", "frame": [x, y, 560, 220], "fill": "#F3F4F6", "stroke": "#CBD5E1"})
            elements.append({"id": f"box{idx}--t", "type": "text", "frame": [x + 20, y + 20, 520, 160], "font_size": 14})
        res = sg.analyze_scene_saliency({"background": "#FFFFFF", "elements": elements})
        codes = {a["code"] for a in res["advisories"]}
        self.assertIn("SAL_FLAT_VISUAL_HIERARCHY", codes)

    def test_detects_html_micro_card_soup_and_bottom_dead_void(self):
        elements = []
        # 12 tiny micro-cards squished into top third of body (y=140..300 -> huge bottom void!)
        for i in range(12):
            col = i % 6
            row = i // 6
            elements.append({
                "id": f"grid--pill-{i}",
                "type": "round_rect",
                "frame": [56 + col * 190, 140 + row * 72, 170, 56],
                "fill": "#FFFFFF",
                "stroke": "#CBD5E1",
            })
        res = sg.analyze_scene_saliency({"background": "#FFFFFF", "elements": elements})
        codes = {a["code"] for a in res["advisories"]}
        self.assertIn("SAL_MICRO_CARD_SOUP", codes)
        self.assertIn("SAL_BOTTOM_DEAD_VOID", codes)
        self.assertGreater(res["bottom_void_ratio"], 0.65)
        self.assertEqual(res["micro_card_count"], 12)

    def test_detects_scanpath_deduction_inversion(self):
        scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "top-left--box", "type": "rect", "frame": [48, 140, 560, 440], "fill": "#E2E8F0"},
                {"id": "bot-right--box", "type": "rect", "frame": [660, 390, 560, 220], "fill": "#0077C8"},
            ],
        }
        # Claim Hop 1 is bottom-right while Hop 2 is top-left -> spatial inversion!
        res = sg.analyze_scene_saliency(scene, page_meta={
            "deductive_hops": [
                {"hop": 1, "block_id": "bot-right", "role": "claim", "label": "Claim buried bottom-right"},
                {"hop": 2, "block_id": "top-left", "role": "proof", "label": "Proof at top-left", "answers_hop": 1},
            ]
        })
        codes = {a["code"] for a in res["advisories"]}
        self.assertIn("SAL_SCANPATH_DEDUCTION_INVERSION", codes)
        self.assertIsNotNone(res["scanpath_inversion"])

    def test_radial_focus_intervention_anchors_center_first(self):
        scene = {
            "background": "#FFFFFF",
            "elements": [
                {"id": "spoke-tl--box", "type": "rect", "frame": [80, 160, 240, 140], "fill": "#F1F5F9"},
                {"id": "core--hub", "type": "path", "d": "M 540 385 C 540 310 740 310 740 385 Z", "frame": [540, 310, 200, 150], "fill": "#0077C8"},
                {"id": "spoke-br--box", "type": "rect", "frame": [920, 460, 240, 140], "fill": "#F1F5F9"},
            ],
        }
        res = sg.analyze_scene_saliency(scene, page_meta={
            "gaze_pattern": {"mode": "radial_focus", "entry_anchor": "center", "flow_backbone": "radial_spokes", "intervention_strength": "strong"},
        })
        self.assertEqual(res["predicted_scanpath"][0]["block_id"], "core")
        self.assertEqual(res["focal_block_id"], "core")


class Wave2EndToEndIntegrationTests(unittest.TestCase):
    def test_compiled_gaze_deck_populates_doctor_and_inspect_brief_saliency(self):
        example = PROJECT_ROOT / "skill-src" / "how-to-report" / "assets" / "design-system" / "examples" / "gaze-guidance-deck.json"
        engine = PROJECT_ROOT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            built = root / "built"
            pptx = root / "gaze.pptx"
            proc = subprocess.run(
                [sys.executable, "-B", str(engine), "build", "--for-audience", "--geometry-policy", "computed",
                 "--input", str(example), "--output", str(built), "--pptx", str(pptx)],
                capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

            # 1. Doctor populates saliency_scanpath without false blockers
            doc_rep = pd.run_doctor(author_path=example, build_dir=built, pptx_path=pptx)
            self.assertTrue(doc_rep["valid"], doc_rep["blockers"])
            self.assertIsNotNone(doc_rep.get("saliency_scanpath"))
            self.assertEqual(len(doc_rep["saliency_scanpath"]["pages"]), 2)

            # 2. Auditor inspect-brief includes saliency scanpath metrics on content pages
            brief = ac.build_auditor_inspect_brief(built)
            content_with_sal = [p for p in brief["pages"] if p.get("saliency") is not None]
            self.assertGreaterEqual(len(content_with_sal), 1)
            for p in content_with_sal:
                self.assertIn("focal_dominance_ratio", p["saliency"])
                self.assertIn("predicted_scanpath", p["saliency"])
                self.assertGreaterEqual(len(p["saliency"]["predicted_scanpath"]), 1)

    def test_packaged_skills_include_saliency_gate(self):
        for rel in (
            "skills/how-to-report/scripts/saliency_gate.py",
            "skills/report-audit/scripts/saliency_gate.py",
        ):
            self.assertTrue((PROJECT_ROOT / rel).is_file(), f"missing packaged script: {rel}")


if __name__ == "__main__":
    unittest.main()
