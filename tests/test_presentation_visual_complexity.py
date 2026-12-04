"""Public computed build and surface-specific complexity observations."""
from pathlib import Path
import json
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_compiler import build_project
from presentation_content_diagnostics import analyze_page


class VisualComplexityTests(unittest.TestCase):
    def test_partial_source_svg_only_retains_paint_and_text_but_no_invented_scene(self):
        svg = """<svg><defs><path d="M0,0 L1,1"/></defs><g visibility="hidden"><text>hidden</text></g>
        <g opacity="0.00"><rect fill="red"/></g><g id="g"><path d="M0,0 L1,2 4,5 Z" fill="blue"/>
        <text><tspan y="1" font-weight="700">first</tspan><tspan y="2">two<tspan>!</tspan></tspan></text>
        <image/><line stroke="black" data-pptx-object="connector"/></g></svg>"""
        page = {"id": "p", "intent": "analysis", "job": "判断材料"}
        report = analyze_page(page, None, {"canvas": {"width": 1280, "height": 720}}, rendered_svg=svg)
        profile = report["visual_complexity_profile"]
        self.assertEqual(report["occupancy"]["status"], "not_assessable")
        self.assertEqual(profile["element_count"]["svg_marks_by_tag"], {"path": 1, "text": 1, "image": 1, "line": 1})
        self.assertEqual(profile["element_count"]["explicit_path_command_letters"], {"M": 1, "L": 1, "Z": 1})
        self.assertEqual(profile["text_density"]["text_characters"], 9)
        self.assertEqual(profile["text_density"]["line_length_histogram"], {5: 1, 4: 1})
        self.assertEqual(profile["relation_complexity"]["rendered_connector_marks"], 1)
        self.assertEqual(profile["contrast_structure"]["emphasized_weight_runs"], 1)
        self.assertEqual(profile["spatial_depth"]["svg_group_depth"], 1)
        self.assertIsNone(profile["spatial_depth"]["frame_overlap"])
        self.assertIsNone(profile["semantic_complexity"]["declared_message_count"])
        self.assertEqual(profile["motion_complexity"]["status"], "not_assessed")
        self.assertEqual(profile["semantic_complexity"]["status"], "not_assessed")

    def test_computed_build_binds_actual_frame_order_and_wrap(self):
        author = {"schema_version": "0.1", "project_id": "page-complexity", "revision": 1,
            "brief": {}, "sources": [], "facts": {}, "pages": [{"id": "p", "kind": "layout", "layout_version": "0.1",
            "job": "Explain a pilot finding", "layout": {"id": "shared", "type": "overlay", "height": 160,
                "children": [{"id": "caption", "type": "leaf", "element": {"type": "text", "text": "First line\nSecond line"}},
                {"id": "card", "type": "leaf", "height": 160, "element": {"type": "shape", "shape": "rect", "fill": "neutral"}}],
                "paint_order": ["card", "caption"]}}]}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "built"
            receipt = build_project(author, output, geometry_policy="computed")
            self.assertIn("presentation_content_diagnostics.py", receipt["compiler_files"])
            report = json.loads((output/"content-diagnostics.json").read_bytes())
            profile = report["pages"][0]["visual_complexity_profile"]
            self.assertEqual(set(profile), {"version", "element_count", "relation_complexity", "text_density",
                "contrast_structure", "spatial_depth", "semantic_complexity", "motion_complexity"})
            spatial = profile["spatial_depth"]
            scope = spatial["paint_scopes"][0]
            self.assertEqual(scope["child_order"], ["caption", "card"])
            self.assertEqual(scope["paint_order"], ["card", "caption"])
            self.assertIn({"below": "card", "above": "caption"}, spatial["frame_overlap"]["examples"])
            self.assertEqual(profile["text_density"]["text_lines"], 2)
            self.assertEqual(sum(profile["text_density"]["scene_line_centres_by_canvas_quadrant"].values()), 2)
            self.assertIsNone(profile["semantic_complexity"]["declared_message_count"])

if __name__ == "__main__":
    unittest.main()
