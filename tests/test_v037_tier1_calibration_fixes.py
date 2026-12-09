import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
RUNNERS_DIR = PROJECT_ROOT / "evaluation" / "tools" / "sandbox_runners"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS, RUNNERS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_content_diagnostics as diag  # noqa: E402
from presentation_visual_router import route_visual  # noqa: E402
import run_reip_layout_priors  # noqa: E402


class Tier1CalibrationRegressionTests(unittest.TestCase):
    def test_viseval_lexical_collision_fixes_and_scatterplot_routing(self):
        cases = [
            # Bare "did" must NOT hijack English questions into Difference-in-Differences (chart.slope)
            ("How many bookings did each customer make? List first name and count in a bar chart.", "chart.bar"),
            ("For employees who did not have any job in the past, draw a bar chart of salary by month.", "chart.bar"),
            # Bare geographic "area" must NOT hijack line/bar charts into chart.area
            ("A line chart showing days per year with pressure > 30.3 for the area with zip code 94107.", "chart.line"),
            ("Give me a bar chart for the number of area of each area.", "chart.bar"),
            # Bare musical instrument "Violin" must NOT hijack pie/bar charts into chart.violin-plot
            ('A pie chart showing performances with attending members whose roles are "Violin".', "chart.pie"),
            # Bare "ending" ("ending date" / "ending with") must NOT hijack charts into Closing Thank-You slide
            ("Show the number of documents in different ending date with a line chart.", "chart.line"),
            ("Show the proportion of first names ending with the letter m using a pie chart.", "chart.pie"),
            # Compound "scatterplot" must route directly to chart.scatterplot
            ("Grouped Scatterplot of minimal stu gpa vs avg(stu gpa) by DEPT_CODE.", "chart.scatterplot"),
            ("Draw a scatterplot of acc percent vs all_games_percent colored by Team_Name.", "chart.scatterplot"),
            # Explicit phrases still work cleanly
            ("Draw an area chart showing cumulative monthly energy output.", "chart.area"),
            ("Plot a violin plot of latency distribution by tier.", "chart.violin-plot"),
            ("Closing thank you slide for executive board review.", "design.ending/thanks"),
        ]
        for query, expected_asset in cases:
            res = route_visual(query, top_k=1)
            top = res["primary_recommendation"]
            got = top.get("ft_asset") or top.get("template_id") or top.get("target")
            self.assertEqual(got, expected_asset, f"query={query!r} got={got!r} expected={expected_asset!r}")

    def test_reip_calibrated_spatial_field_diagnostics(self):
        # Balanced layout (~45% whitespace -> balanced, finite JSD)
        balanced = diag.compute_spatial_field_diagnostics(
            [(60, 40, 1160, 70), (60, 140, 560, 460), (660, 140, 560, 460)],
            (0, 0, 1280, 720),
        )
        self.assertIn("whitespace_ratio", balanced)
        self.assertEqual(balanced["reip_crowding_band"], "balanced")
        self.assertIsNotNone(balanced["reip_spatial_jsd"])
        self.assertGreaterEqual(balanced["reip_spatial_jsd"], 0.0)
        self.assertLessEqual(balanced["reip_spatial_jsd"], 1.0)

        # Crowded top-quartile layout (<28.57% whitespace -> crowded_top_quartile)
        crowded = diag.compute_spatial_field_diagnostics(
            [(20, 20, 1240, 680)],
            (0, 0, 1280, 720),
        )
        self.assertEqual(crowded["reip_crowding_band"], "crowded_top_quartile")
        self.assertLess(crowded["whitespace_ratio"], diag.REIP_WHITESPACE_P25)

    def test_slideaudit_typography_hierarchy_and_line_spacing_checks(self):
        from report_ppt import DEFAULT_TEMPLATE

        tokens = json.loads((DEFAULT_TEMPLATE / "templates" / "tokens.json").read_text(encoding="utf-8"))
        # 1. Defective slide: heading (14px) smaller than body (15px) + cramped multi-line body (line_height=1.05)
        bad_page = {"id": "p-bad", "intent": "analysis", "job": "Test typography defects"}
        bad_scene = {
            "elements": [
                {"id": "h1", "type": "text", "role": "heading", "frame": [60, 40, 600, 40], "text": "Section Heading", "style": {"font_size": 14}},
                {"id": "b1", "type": "text", "role": "body", "frame": [60, 100, 420, 180], "text": "Line one of dense analysis copy.\nLine two of dense analysis copy.\nLine three of dense analysis copy.", "style": {"font_size": 15, "line_height": 1.05}},
            ]
        }
        bad_rep = diag.analyze_page(bad_page, bad_scene, tokens)
        bad_codes = {w["code"] for w in bad_rep["warnings"]}
        self.assertIn("typography_hierarchy_collapse", bad_codes)
        self.assertIn("cramped_line_spacing", bad_codes)

        # 2. Healthy slide: heading (28px) >> body (14px) and line_height=1.35 -> zero typography warnings
        good_page = {"id": "p-good", "intent": "analysis", "job": "Test healthy typography"}
        good_scene = {
            "elements": [
                {"id": "h1", "type": "text", "role": "title", "frame": [60, 40, 800, 56], "text": "Executive Summary", "style": {"font_size": 28}},
                {"id": "b1", "type": "text", "role": "body", "frame": [60, 120, 600, 160], "text": "Line one with generous breathing space.\nLine two with clean readability.", "style": {"font_size": 14, "line_height": 1.35}},
            ]
        }
        good_rep = diag.analyze_page(good_page, good_scene, tokens)
        good_codes = {w["code"] for w in good_rep["warnings"]}
        self.assertNotIn("typography_hierarchy_collapse", good_codes)
        self.assertNotIn("cramped_line_spacing", good_codes)

    def test_reip_official_tsv_loader_and_zero_leakage_split(self):
        sample_tsv = "\n".join([
            "slide_id\telement_type\tz-index\tposition\tsize\trotation\talignment",
            *[
                f"s_{i}\ttext\t0\t5.0,8.0,45.0,30.0\t40.0,22.0\t0.0\t0,0\n"
                f"s_{i}\tpreset\t1\t52.0,15.0,94.0,75.0\t42.0,60.0\t0.0\t0,0"
                for i in range(10)
            ],
        ]) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dataset.txt"
            p.write_text(sample_tsv, encoding="utf-8")
            pkt = run_reip_layout_priors.run_reip_priors(p)
        self.assertEqual(pkt["metrics"]["slides_processed"], 10)
        self.assertEqual(pkt["payload"]["slide_grouped_split"]["leakage_count"], 0)
        self.assertEqual(len(pkt["payload"]["target_visual_field_priors"]["target_visual_prior_6x4"]), 4)
        self.assertGreater(pkt["metrics"]["whitespace_ratio_p50"], 0.4)


if __name__ == "__main__":
    unittest.main()
