"""Regression checks for the shared-scale facet generator."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
for package in ("how-to-report", "shared"):
    scripts = str(PROJECT / "skill-src" / package / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)

from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
from presentation_ui_vsc_blocks import small_multiples_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


def _elements(spec, tag):
    svg, _, _ = small_multiples_svg(spec, {})
    return ET.fromstring(svg).findall(f"{{*}}{tag}")


class TestSmallMultiplesFit(unittest.TestCase):
    def setUp(self):
        self.spec = copy.deepcopy(UI_BLOCKS["small_multiples"]["example"])

    def test_short_wide_slot_reflows_without_losing_numbers(self):
        self.spec.update(canvas_width=1140, _max_height=198.4)
        rects = _elements(self.spec, "rect")
        panels = [r for r in rects if r.get("rx") == "8"]
        bars = [r for r in rects if r.get("rx") == "2"]
        self.assertEqual(len(panels), 4)
        self.assertEqual(len({p.get("y") for p in panels}), 1)
        self.assertEqual(len(bars), 16)
        labels = _elements(self.spec, "text")
        numbers = [t for t in labels if t.get("text-anchor") == "middle" and t.get("font-weight")]
        self.assertEqual([t.text for t in numbers],
                         [str(v) for panel in self.spec["panels"] for v in panel["values"]])
        self.assertTrue(all(float(t.attrib["font-size"]) >= 12.8 for t in labels))
        title_y = max(float(t.attrib["y"]) for t in labels if t.get("font-size") == "13.5")
        mark_y = min([float(b.attrib["y"]) for b in bars] +
                     [float(line.attrib["y1"]) for line in _elements(self.spec, "line")])
        self.assertGreaterEqual(mark_y - title_y, 12)
        self.assertGreater(min(float(t.attrib["y"]) for t in numbers),
                           max(float(b.attrib["y"]) + float(b.attrib["height"]) for b in bars) + 15)

    def test_negative_zero_and_shared_scale(self):
        spec = {"kind": "diverging", "panels": [
            {"title": "甲", "values": [-20, 0, 40]}, {"title": "乙", "values": [-40, 20, 0]}]}
        bars = [r for r in _elements(spec, "rect") if r.get("rx") == "2"]
        self.assertEqual(len(bars), 4)
        small, big, other_big, other_small = [float(r.attrib["height"]) for r in bars]
        self.assertAlmostEqual(big, 2 * small, delta=0.2)
        self.assertEqual(small, other_small)
        self.assertEqual(big, other_big)
        self.assertEqual([t.text for t in _elements(spec, "text") if t.get("text-anchor") == "middle"],
                         ["-20", "+0", "+40", "-40", "+20", "+0"])

    def test_multi_point_series_and_repeated_values_are_not_dropped(self):
        values = [0.12345678, 1, 0, -2, 1, 4]
        spec = {"kind": "line", "panels": [{"title": "甲", "values": values}, {"title": "乙", "values": values}]}
        labels = [t.text for t in _elements(spec, "text") if t.get("text-anchor") == "middle"]
        self.assertEqual(labels, [str(v) for v in values] * 2)
        self.assertEqual(len(_elements(spec, "circle")), 12)
        flat = {"kind": "line", "panels": [{"title": t, "values": [3, 3]} for t in ("甲", "乙")]}
        self.assertEqual(len({c.get("cy") for c in _elements(flat, "circle")}), 1)
        self.assertIn("3 ~ 3", _elements(flat, "text")[0].text)

    def test_full_labels_or_an_explicit_capacity_failure(self):
        self.spec.update(canvas_width=355)
        text = "".join(t.text or "" for t in _elements(self.spec, "text"))
        self.assertIn("80%警戒线", text)
        self.assertIn("AC 实际", text)
        self.assertNotIn("…", text)
        for change in ({"_max_height": 140}, {"categories": ["此口径不可省略" * 6] * 4},
                       {"baseline_label": "很长的警戒线" * 12}):
            with self.subTest(change=change), self.assertRaisesRegex(TemplateInputError, "cannot fit"):
                small_multiples_svg({**self.spec, **change}, {})

    def test_explicit_reference_and_categories_cannot_silently_disappear(self):
        for value in ("80", False, None, float("inf"), float("nan"), 2**53 + 1, 10**400):
            with self.subTest(value=value), self.assertRaisesRegex(TemplateInputError, "baseline"):
                small_multiples_svg(dict(self.spec, baseline=value), {})
        for value in ("Q1,Q2", ["Q1", "Q2"], [None] * 4, [False] * 4):
            for field in ("categories", "labels"):
                spec = copy.deepcopy(self.spec)
                (spec if field == "categories" else spec["panels"][0])[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(TemplateInputError):
                    small_multiples_svg(spec, {})

    def test_integer_precision_and_zero_baseline(self):
        spec = dict(kind="line", baseline=0, categories=[2019, 2020], panels=[
            dict(title="甲", values=[1, 2], labels=["A", "B"]),
            dict(title="乙", values=[2, 1])])
        text = [e.text for e in _elements(spec, "text")]
        self.assertIn("基线 0", text[0])
        self.assertEqual(text[1:], ["甲", "1", "A", "2", "B", "乙", "2", "2019", "1", "2020"])
        del spec["baseline"]
        spec["panels"][0]["values"] = [2**53, 2**53 + 1]
        with self.assertRaisesRegex(TemplateInputError, r"panels\[0\]\.values\[1\]"):
            small_multiples_svg(spec, {})
        spec["panels"][0]["values"] = [2**53, 2**53 + 2]
        self.assertEqual(len(_elements(spec, "circle")), 4)
