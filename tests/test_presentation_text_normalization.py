"""Content and style conservation across rich-text newline/run boundaries."""
from __future__ import annotations

import copy
import re
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))

from presentation_document import resolve_text, resolve_value
from presentation_layout import lower_layout_page
from presentation_svg import SceneRenderer
from presentation_typography import normalize_text_runs
from report_ppt import TemplateInputError, load_template
import presentation_svg


def expected_characters(runs, facts=None):
    """Independent regex oracle; a CRLF token keeps its first source position."""
    original = [(char, str(run.get("weight", 400)), run.get("color", "#112233"))
                for run in runs for char in resolve_text(run["text"], facts or {})]
    raw = "".join(char for char, _, _ in original)
    return [("\n" if token.group() in ("\r", "\r\n") else token.group(),
             *original[token.start()][1:]) for token in re.finditer(r"\r\n|\r|[^\r]", raw)]


class TextNormalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template()

    def render(self, runs, *, facts=None, width=600):
        tokens = copy.deepcopy(self.tokens)
        tokens["canvas"].update(width=width, height=720)
        page = {"id": "text-boundaries", "kind": "layout", "layout_version": "0.1",
                "job": "Synthetic text conservation", "layout": {
                    "id": "body", "type": "column", "padding": 20, "children": [{
                        "id": "copy", "type": "leaf", "element": {"type": "text", "runs": runs,
                            "style": {"font_size": 20, "line_height": 1.3, "color": "#112233"}}}]}}
        original, original_facts = copy.deepcopy(page), copy.deepcopy(facts)
        scene, report = lower_layout_page(page, facts or {}, [width, 720], tokens)
        svg = SceneRenderer(scene, tokens, None, resolve_text, resolve_value, facts or {}).render()[0]
        node = ET.fromstring(svg).find('.//{*}text[@id="copy"]')
        self.assertIsNotNone(node)
        self.assertEqual(page, original)
        self.assertEqual(facts, original_facts)
        visible = [(char, span.get("font-weight"), span.get("fill"))
                   for line in node for span in line for char in (span.text or "")]
        self.assertEqual(visible, [item for item in expected_characters(runs, facts) if item[0] != "\n"])
        return ["".join(line.itertext()) for line in node], report

    def test_helper_normalizes_whole_stream_with_source_ownership(self):
        for value in ("A\r\nB", "\r\r\n\nA\r", "A\n\nB", " e\u0301Ａ\tB "):
            for first in range(len(value) + 1):
                for second in range(first, len(value) + 1):
                    runs = [{"text": value[:first], "weight": 400}, {"text": "", "weight": 700},
                            {"text": value[first:second], "weight": 700},
                            {"text": value[second:], "weight": 400, "color": "#0000FF"}]
                    with self.subTest(value=value, first=first, second=second):
                        original = copy.deepcopy(runs)
                        text, characters = normalize_text_runs(runs)
                        oracle = expected_characters(runs)
                        self.assertEqual(text, value.replace("\r\n", "\n").replace("\r", "\n"))
                        self.assertEqual([(char, str(run.get("weight", 400)), run.get("color", "#112233"))
                                          for run, char in characters], oracle)
                        self.assertEqual(runs, original)

    def test_same_run_and_split_crlf_preserve_exact_lines_and_styles(self):
        cases = ((["A\r", "\nB"], ["A", "B"]),
                 (["A\r\n", "B"], ["A", "B"]),
                 (["A\n", "B"], ["A", "B"]),
                 (["A\r", "", "\nBC"], ["A", "BC"]),
                 (["A\r", "\nB\r", "\nC"], ["A", "B", "C"]))
        for fragments, expected in cases:
            with self.subTest(fragments=fragments):
                runs = [{"text": value, "weight": 700 if index % 2 else 400,
                         "color": ("#FF0000", "#00AA00", "#0000FF")[index % 3]}
                        for index, value in enumerate(fragments)]
                self.assertEqual(self.render(runs)[0], expected)

    def test_empty_paragraphs_lone_cr_and_start_end_breaks_are_not_collapsed(self):
        for fragments, expected in ((["\r", "\nA\r", "\n"], ["", "A", ""]),
                                    (["A\n", "\nB"], ["A", "", "B"]),
                                    (["A\r", "B\r\r", "\nC"], ["A", "B", "", "C"]),
                                    (["", "\r", "\n", "\n"], ["", "", ""]),
                                    (["", ""], [""])):
            with self.subTest(fragments=fragments):
                self.assertEqual(self.render([{"text": text} for text in fragments])[0], expected)

    def test_fact_and_parts_resolution_precedes_global_normalization(self):
        runs = [{"text": {"parts": ["Source ", {"ref": "tail"}]}, "color": "#FF0000"},
                {"text": {"parts": [{"ref": "start"}, " text"]}, "weight": 700, "color": "#0000FF"}]
        self.assertEqual(self.render(runs, facts={"tail": "A\r", "start": "\nB"})[0],
                         ["Source A", "B text"])

    def test_automatic_wrapping_uses_global_positions_without_losing_spaces(self):
        runs = [{"text": "First segment keeps  spaces\r", "weight": 400, "color": "#FF0000"},
                {"text": "\nSecond segment wraps with bold text ", "weight": 700, "color": "#0000FF"},
                {"text": "and regular ending.", "weight": 400, "color": "#00AA00"}]
        lines, _ = self.render(runs, width=230)
        self.assertGreater(len(lines), 2)
        self.assertEqual("".join(lines), "".join(item[0] for item in expected_characters(runs) if item[0] != "\n"))

    def test_invalid_measurement_coordinate_stream_fails_instead_of_dropping_text(self):
        measure = presentation_svg.measure_text_block
        def malformed(*args, **kwargs):
            result = measure(*args, **kwargs)
            result["ranges"] = [(0, 1), (1, 2)]  # Same-sized slice points at LF rather than B.
            return result
        with patch.object(presentation_svg, "measure_text_block", side_effect=malformed):
            with self.assertRaisesRegex(TemplateInputError, "measured text range differs"):
                self.render([{"text": "A\r"}, {"text": "\nB", "weight": 700}])

    def test_nested_group_keeps_identical_characters_in_their_original_styles(self):
        # Exercise the renderer's group branch, which removes carrier metadata
        # and changes absolute y to relative dy after text normalization.
        runs = [{"text": "A\r", "weight": 400, "color": "#AA0000"},
                {"text": "", "weight": 700},
                {"text": "\nA\n\nA", "weight": 700, "color": "#0000AA"}]
        scene = {"id": "group-newlines", "elements": [{"id": "text-group", "type": "group", "children": [{
            "id": "copy", "type": "text", "frame": [40, 40, 400, 200], "runs": runs,
            "style": {"font_size": 20, "line_height": 1.3}}]}]}
        original = copy.deepcopy(scene)
        svg = SceneRenderer(scene, self.tokens, None, resolve_text, resolve_value, {}).render()[0]
        node = ET.fromstring(svg).find('.//{*}text[@id="copy"]')
        self.assertNotIn("data-pptx-carrier", node.attrib)
        self.assertEqual(["".join(line.itertext()) for line in node], ["A", "A", "", "A"])
        self.assertTrue(all("y" not in line.attrib and "dy" in line.attrib for line in node))
        characters = [(char, span.get("font-weight"), span.get("fill"))
                      for line in node for span in line for char in (span.text or "")]
        self.assertEqual(characters, [("A", "400", "#AA0000"), ("A", "700", "#0000AA"), ("A", "700", "#0000AA")])
        self.assertEqual(scene, original)


if __name__ == "__main__":
    unittest.main()
