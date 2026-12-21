"""Phase 2.2 Tests: PLE-M06 Template Visual Fields (25/25) & UI Block Negative Space (75/75) Advisory."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_content_diagnostics as pdiag  # noqa: E402
import presentation_executive_templates as pet  # noqa: E402
import presentation_template_designs as ptd  # noqa: E402
import presentation_ui_blocks as pub  # noqa: E402
import presentation_visual_fields as pvf  # noqa: E402


class Phase22VisualFieldAdvisoryTests(unittest.TestCase):
    def test_01_all_25_templates_have_normalized_target_visual_and_zones(self):
        expected_19 = {x["id"] for x in ptd.template_design_catalog()}
        expected_6 = set(pet.EXECUTIVE_PAGE_TEMPLATES.keys())
        expected_all = expected_19 | expected_6
        self.assertEqual(len(expected_all), 25)
        self.assertEqual(set(pvf.TEMPLATE_VISUAL_FIELDS.keys()), expected_all)

        for tid, spec in pvf.TEMPLATE_VISUAL_FIELDS.items():
            tv = spec["target_visual"]
            self.assertEqual(len(tv), 24, f"{tid} target_visual must be 6x4=24")
            self.assertAlmostEqual(sum(tv), 1.0, places=4, msg=f"{tid} target_visual not normalized")
            self.assertIn("reserved_negative_space", spec)
            self.assertIn("placement_blocked", spec)
            self.assertTrue(spec["composition_intent"])

    def test_02_all_ui_blocks_declare_visual_intent_and_reserved_negative_space(self):
        bmap = pvf.build_block_visual_intents()
        self.assertGreaterEqual(len(pub.UI_BLOCKS), 76)
        self.assertEqual(set(bmap.keys()), set(pub.UI_BLOCKS.keys()))
        for bid, info in bmap.items():
            self.assertTrue(info["visual_intent"], f"{bid} missing visual_intent")
            self.assertIn("reserved_negative_space", info)
            lo, hi = info["target_whitespace_range"]
            self.assertTrue(0.0 < lo < hi < 1.0)
        # Strategic curve & focal blocks explicitly honor "留白不等于浪费"
        self.assertTrue(bmap["organic_split_focus"]["allows_strategic_whitespace"])
        self.assertTrue(bmap["callout_banner"]["allows_strategic_whitespace"])
        self.assertTrue(bmap["causal_loop"]["allows_strategic_whitespace"])

    def test_03_edt_jsd_advisory_respects_template_intent_and_detects_blocked_intrusion(self):
        bounds = (0.0, 0.0, 1280.0, 720.0)
        # Left-heavy conclusion + right strategic whitespace matches design.cover/arrow better than balanced matrix
        left_heavy_rects = [(60.0, 180.0, 480.0, 220.0), (60.0, 420.0, 360.0, 90.0)]
        diag_cover = pdiag.compute_spatial_field_diagnostics(
            left_heavy_rects, bounds, template_id="design.cover/arrow", block_ids=["ui.callout_banner"]
        )
        diag_matrix = pdiag.compute_spatial_field_diagnostics(
            left_heavy_rects, bounds, template_id="design.matrix/grid-4x3"
        )
        adv_cover = diag_cover["visual_field_advisory"]
        adv_matrix = diag_matrix["visual_field_advisory"]
        self.assertTrue(adv_cover["advisory_only"])
        self.assertFalse(adv_cover["hard_gate"])
        self.assertTrue(adv_cover["allows_strategic_whitespace"])
        self.assertGreater(adv_cover["edt"]["strategic_whitespace_preserved_ratio"], 0.85)
        self.assertLess(adv_cover["template_target_jsd"], adv_matrix["template_target_jsd"])

        # Content intruding into top-right corporate logo & bottom footer triggers blocked-zone advisory
        intruding_rects = [(1100.0, 0.0, 180.0, 80.0), (40.0, 665.0, 1200.0, 55.0)]
        diag_bad = pdiag.compute_spatial_field_diagnostics(
            intruding_rects, bounds, template_id="design.table/annotated-focus"
        )
        adv_bad = diag_bad["visual_field_advisory"]
        self.assertGreater(adv_bad["edt"]["blocked_zone_intrusion_ratio"], 0.5)
        self.assertTrue(any("placement_blocked" in n for n in adv_bad["advisory_notes"]))


if __name__ == "__main__":
    unittest.main()
