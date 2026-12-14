"""Fishbone cells must not clamp a category onto its neighbor."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
for folder in ("how-to-report", "shared"):
    path = str(SOURCE / folder / "scripts")
    if path not in sys.path:
        sys.path.insert(0, path)

from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
from presentation_ui_topologies_ext import fishbone_cause_svg  # noqa: E402
from report_ppt import TemplateInputError  # noqa: E402


class FishboneLayoutTests(unittest.TestCase):
    def check_layout(self, spec):
        markup, w, h = fishbone_cause_svg(spec)
        self.assertLessEqual(h, spec["_max_height"])
        root = ET.fromstring(markup)
        cards = []
        for el in root.findall("{*}rect"):
            x, y, a, b = (float(el.get(k)) for k in ("x", "y", "width", "height"))
            self.assertGreaterEqual(min(x, y, w - x - a, h - y - b), 0)
            for left, top, right, bottom in cards:
                self.assertFalse(max(x, left) < min(x + a, right) and max(y, top) < min(y + b, bottom))
            cards.append((x, y, x + a, y + b))
        self.assertEqual(len(cards), 1 + len(spec["bones"]))
        texts = root.findall("{*}text")
        self.assertGreaterEqual(min(float(t.get("font-size")) for t in texts), 13)
        shown = "".join("".join(el.itertext()) for el in texts)
        self.assertNotIn("…", shown)
        self.assertIn(spec["effect"]["label"], shown)
        for bone in spec["bones"]:
            self.assertIn(bone["category"] + "".join(bone["causes"]), shown)

    def test_compressed_and_wide_cells_remain_disjoint(self):
        for n in range(3, 9):
            with self.subTest(n=n):
                bones = [dict(category=f"类别{i}", causes=["排期", "数据", "审核", "追溯"]) for i in range(n)]
                spec = dict(effect=dict(label="延误", metric="27%"), bones=bones,
                            canvas_width=466 if n < 5 else 920, _max_height=394)
                self.check_layout(spec)

    def test_wrap_at_measured_width_keeps_every_cause(self):
        for w in (466, 538, 768):
            with self.subTest(w=w):
                self.check_layout(dict(UI_BLOCKS["fishbone_cause"]["example"], canvas_width=w, _max_height=420))

    def test_infeasible_width_height_and_overlong_words_request_reflow(self):
        spec = UI_BLOCKS["fishbone_cause"]["example"]
        for attrs in [dict(canvas_width=230), dict(_max_height=120), dict(effect={"label": "x" * 100})]:
            with self.subTest(attrs=attrs), self.assertRaisesRegex(TemplateInputError, "insufficient|cannot fit"):
                fishbone_cause_svg(dict(spec, **attrs))
