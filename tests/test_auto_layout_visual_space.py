"""Computed SVG paint estimates are independent of the solver and copy gates."""
import json
import random
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "shared/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report/scripts"))

import presentation_visual_space as space
from presentation_auto_layout import solve_auto_layout
from presentation_svg import runtime_helpers
from test_auto_layout_solver import _document, _page

_MODELS = ("geom3", "trained3", "trained10")


def _observe(markup, attrs="", canvas=(1280, 720)):
    tree = ET.fromstring(f'<svg viewBox="0 0 1280 720" {attrs}>{markup}</svg>')
    before = ET.tostring(tree)
    report = space.estimate_visual_space(tree, canvas)
    if ET.tostring(tree) != before:
        raise AssertionError("observer changed the render")
    json.dumps(report, allow_nan=False)
    return report


def _brute_blank(mask):
    """Independent upper/lower row sweep with consecutive free columns."""
    best = 0
    for y in range(24):
        covered = [False] * 59
        for stop in range(y, 24):
            width = 0
            for x in range(59):
                covered[x] |= mask[stop*59+x]
                width = 0 if covered[x] else width + 1
                best = max(best, width * (stop+1-y))
    return best


class VisualSpaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # This is already called by _read_marks on the normal authoring path.
        runtime_helpers()

    def test_full_width_band_and_master_exclusion(self):
        report = _observe(
            '<image data-pptx-layer="layout" href="unread.png"/>'
            '<rect data-pptx-layer="master" width="1280" height="720" fill="#FFF"/>'
            '<rect x="0" y="90" width="1280" height="220"/>'
            '<rect y="630" width="1280" height="90"/>',
            'data-pptx-master="theme-light" data-pptx-layout="theme-light-content"')
        self.assertEqual(report["status"], "estimated")
        self.assertEqual(report["window_xywh"], [50, 150, 1180, 480])
        self.assertEqual(report["grid"], [59, 24])
        self.assertEqual(report["shell"], "theme_content")
        self.assertIn("no_occlusion", report["limits"])
        for name in _MODELS:
            data = report[name]
            self.assertEqual(data["occupied_cells"], 59 * 8)
            self.assertEqual(data["bottom_rows"], 16)
            self.assertEqual(data["blank_cells"], 59 * 16)
            self.assertEqual(data["largest_blank"], .6667)
            self.assertEqual(data["blank_xywh"], [50, 310, 1180, 320])

    def test_all_thin_and_strength_thresholds(self):
        weak = _observe('<rect x="50" y="158" width="20" height="0.59"/>')
        exact = _observe('<rect x="50" y="158" width="20" height="0.60"/>')
        self.assertEqual(weak["geom3"]["occupied_cells"], 0)
        self.assertEqual(exact["geom3"]["occupied_cells"], 1)
        self.assertEqual(exact["trained3"]["occupied_cells"], 1)
        self.assertEqual(exact["trained10"]["occupied_cells"], 0)
        self.assertEqual(exact["trained3"]["bottom_rows"], 23)
        full = _observe('<rect width="1280" height="720"/>')
        for name in _MODELS:
            self.assertEqual(full[name]["tiles"], 1.)
            self.assertEqual(full[name]["blank_cells"], 0)
            self.assertEqual(full[name]["bottom_rows"], 0)

    def test_blank_oracle_including_equal_maxima(self):
        rng = random.Random(20261213)
        for density in (0, .01, .09, .3, .5, .7, .95, 1):
            mask = bytearray(rng.random() < density for _ in range(59*24))
            data = space._summary(mask)
            self.assertEqual(data["blank_cells"], _brute_blank(mask))
            x, y, w, h = data["blank_xywh"]
            self.assertEqual(data["blank_cells"] * 400, w*h)
            for j in range((y-150)//20, (y+h-150)//20):
                for i in range((x-50)//20, (x+w-50)//20):
                    self.assertFalse(mask[j*59+i])
            expected = next((k for k in range(24) if any(mask[(23-k)*59:(24-k)*59])), 24)
            self.assertEqual(data["bottom_rows"], expected)

    def test_transformed_path_and_text_match_absolute_placement(self):
        translated = _observe(
            '<g transform="translate(50 150)"><path d="M 0 0 h 40 v 60 h -40 z"/>'
            '<text x="80" y="90" text-anchor="middle" font-size="18"><tspan font-weight="bold">测量</tspan></text></g>')
        direct = _observe(
            '<path d="M 50 150 L 90 150 L 90 210 L 50 210 Z"/>'
            '<text x="130" y="240" font-size="18" text-anchor="middle" font-weight="700">测量</text>')
        self.assertEqual(direct["status"], "estimated")
        for name in _MODELS:
            self.assertEqual(direct[name], translated[name])
            self.assertGreater(direct[name]["occupied_cells"], 6)

    def test_hidden_and_zero_extent_marks_do_not_create_coverage(self):
        result = _observe(
            '<g opacity="0"><rect x="50" y="150" width="400" height="300"/><image/></g>'
            '<rect display="none" width="1280" height="720"/><ellipse cx="200" cy="200" rx="0" ry="9"/>'
            '<rect width="20" height="0" stroke="black" stroke-width="12" x="70" y="300"/>'
            '<text fill-opacity="0" font-size="16" x="150" y="180"><tspan fill="#000">隐藏</tspan></text>'
            '<rect width="1280" height="720" fill-opacity=".01"/>')
        self.assertEqual(result["status"], "estimated")
        self.assertIn("alpha_on_white", result["approximations"])
        for name in _MODELS:
            self.assertEqual(result[name]["occupied_cells"], 0)
            self.assertEqual(result[name]["blank_xywh"], result["window_xywh"])

    def test_compound_paths_and_dashes_identify_approximations(self):
        result = _observe(
            '<path d="M50 150 h20 v20 h-20 z M90 150 h20 v20 h-20 z"/>'
            '<line stroke="black" x1="50" y1="410" x2="270" y2="410" stroke-dasharray="4 2"/>')
        self.assertEqual(result["status"], "estimated")
        self.assertEqual(result["approximations"], {"compound_path": 1, "solid_for_dash": 1})
        self.assertGreaterEqual(result["trained3"]["occupied_cells"], 2)

    def test_partial_evidence_never_suggests_a_complete_empty_page(self):
        result = _observe(
            '<rect x="50" y="150" width="60" height="60"/>'
            '<g mask="url(#mask)"><rect width="1280" height="720"/></g>'
            '<image href="../unread.png"/><use href="#part"/>')
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["unknown"], {"effect": 1, "image": 1, "element": 1})
        for name in _MODELS:
            self.assertNotIn(name, result)

    def test_unavailable_inputs_are_bounded_and_explained(self):
        for reason, result in [
            ("canvas", _observe("", canvas=(1920, 1080))),
            ("master", _observe("", 'data-pptx-master="custom"')),
            ("background", _observe('<rect id="page-background" width="1280" height="720" fill="#333"/>')),
            ("paint", _observe('<circle r="10" fill="url(#gradient)"/>')),
            ("coordinates", _observe('<line stroke="#000" x1="NaN" x2="100" y1="0" y2="100"/>')),
            ("work_budget", _observe('<line stroke="#000" x1="-999999" x2="999999" y1="0" y2="600"/>')),
            ("transform", _observe('<g transform="scale(0)"><rect width="80" height="80"/></g>')),
            ("tree_budget", _observe('<g>'*25 + '</g>'*25)),
            ("path_budget", _observe('<path d="' + 'M 0 0 '*4100 + '"/>')),
            ("text_budget", _observe('<text>' + 'x'*4097 + '</text>')),
        ]:
            with self.subTest(reason=reason):
                self.assertEqual(result["status"], "not_assessable")
                self.assertEqual(result["reason"], reason)
                for name in _MODELS:
                    self.assertNotIn(name, result)

    def test_advisory_data_has_no_influence_on_output_or_gate(self):
        doc = _document(_page("diagnostic"))
        original = deepcopy(doc)
        author, report = solve_auto_layout(doc)
        self.assertEqual(original, doc)
        baseline = report["pages"][0]["metrics"]
        self.assertEqual(baseline["visual_space"]["status"], "estimated")
        self.assertIn("measurement_incomplete", baseline["review_codes"])
        self.assertNotIn("visual_space", json.dumps(author))
        with patch.object(space, "estimate_visual_space", side_effect=RuntimeError("unrelated detail")):
            repeated, broken = solve_auto_layout(doc)
        self.assertEqual(author, repeated)
        self.assertEqual(original, doc)
        self.assertEqual(broken["pages"][0]["metrics"]["visual_space"], {
            "status": "not_assessable", "reason": "diagnostic_error", "error": "RuntimeError"})
        for item in (report, broken):
            page = item["pages"][0]
            self.assertTrue(item["valid"])
            self.assertEqual(page["metrics"]["svg_sha256"], baseline["svg_sha256"])
            for trial in [*page["trials"], page]:
                trial.get("metrics", {}).pop("visual_space", None)
        self.assertEqual(report, broken)
