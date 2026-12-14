"""Local illustration routing, fixed art tracks and measured card flow."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skill-src"
for folder in ("how-to-report", "shared"):
    scripts = str(ROOT / folder / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)

from presentation_canvas_svg import CanvasSvgError, inspect_canvas_svg, lower_canvas_svg
from presentation_layout import lower_layout_page
from presentation_ui_blocks import UI_BLOCKS, lower_ui_block
from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, load_template


def _nodes(tree):
    yield tree
    for child in tree.get("children", ()):
        yield from _nodes(child)


def _example():
    return copy.deepcopy(UI_BLOCKS["spot_card_grid"]["example"])


class SpotCardLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.tokens = load_template(DEFAULT_TEMPLATE)

    def art(self, **fields):
        spec = _example()
        spec["cards"][0].update(fields)
        if fields.get("svg_path"):
            del spec["cards"][0]["svg"]
        node = lower_ui_block(spec, tokens=self.tokens)
        return next(n["element"] for n in _nodes(node) if n["id"].endswith("--c0-art"))

    def measure(self, spec, w, h, pad=0):
        source = copy.deepcopy(spec)
        node = lower_ui_block(spec, tokens=self.tokens, slot_width=w, slot_height=h-pad)
        pg = {"id": "test", "kind": "layout", "layout_version": "0.1", "intent": "analysis", "layout": node}
        _, report = lower_layout_page(pg, {}, (w, h), self.tokens)
        self.assertEqual(source, spec)
        return {n["id"]: n for n in report["nodes"]}, {n["id"]: n for n in _nodes(node)}

    def test_safe_shapes_preserve_source_and_opacity(self):
        spec = _example()
        node = lower_ui_block(spec, tokens=self.tokens)
        arts = [n["element"] for n in _nodes(node) if n["id"].endswith("-art")]
        self.assertEqual(len(arts), 3)
        for i, art in enumerate(arts):
            self.assertEqual(art["svg"], spec["cards"][i]["svg"])
            self.assertEqual(art["alt"], spec["cards"][i]["title"])
            self.assertEqual(art["render_mode"], "native")
            self.assertNotIn("clip_rx", art)
            group, media, receipt = lower_canvas_svg(dict(art, id="probe"), (0, 0, 180, 90), self.tokens)
            self.assertEqual(receipt["editability"], "native_shapes")
            self.assertEqual(receipt["shape_count"], 2)
            self.assertFalse(media)
            self.assertAlmostEqual(float(group[0].get("fill-opacity")), (0.2, 0.15, 0.25)[i])

    def test_author_options_and_path_stay_locked(self):
        for option in ({"clip_rx": 8}, {"role": "spot_accent"}, {"role": "illustration"},
                       {"render_mode": "vector_picture"}, {"fit": "cover"}, {"align": "top-right"}):
            with self.subTest(option=option):
                art = self.art(**option)
                self.assertEqual(inspect_canvas_svg(art)["editability"], "vector_picture_svgblip")
                for name, value in option.items():
                    self.assertEqual(art[name], value)
        self.assertEqual(self.art(svg_path="source.svg")["svg_path"], "source.svg")
        self.assertEqual(self.art(render_mode="native")["render_mode"], "native")
        with self.assertRaises(CanvasSvgError):
            inspect_canvas_svg(self.art(render_mode="native", clip_rx=5))
        for value in (-1, float("nan"), float("inf")):
            with self.assertRaises(TemplateInputError):
                self.art(clip_rx=value)

    def test_proof_abstains_for_silhouette_or_paint_it_cannot_bound(self):
        for shape in ('<circle cx="2" cy="30" r="5"/>', '<rect x="1" y="1" width="4" height="4"/>',
                      '<circle cx="30" cy="30" r="29" stroke="red" stroke-width="4"/>',
                      '<circle cx="30" cy="30" r="5" transform="translate(35)"/>',
                      '<text x="1" y="15">限定信息</text>', '<path d="M30 30 L42 0 L0 0 Z"/>',
                      '<rect x="26" y="26" width="5" height="5" style="opacity:0.3"/>'):
            with self.subTest(shape=shape):
                raw = f'<svg viewBox="0 0 60 60">{shape}</svg>'
                art = self.art(svg=raw)
                self.assertEqual(art["svg"], raw)
                self.assertEqual(inspect_canvas_svg(art)["editability"], "vector_picture_svgblip")
        with self.assertRaises(CanvasSvgError):
            self.art(svg='<svg viewBox="0 0 60 60"><script/></svg>')

    def test_left_is_a_fixed_track_and_zero_is_visible(self):
        spec = _example()
        spec.update(art_position="left", art_height=80)
        spec["cards"][0].update(metric=0, badge=0)
        frames, nodes = self.measure(spec, 1180, 480)
        self.assertEqual(frames["scg--c0-well"]["frame"][2], 96)
        self.assertEqual(frames["scg--c0-art"]["frame"][2:], [80, 80])
        self.assertGreater(frames["scg--c0-txt"]["frame"][2], 300)
        meta = nodes["scg--c0-meta"]["element"]["runs"]
        self.assertEqual([row["text"] for row in meta], ["0", "  ·  ", "0"])
        self.assertGreaterEqual(nodes["scg--c1-detail"]["element"]["style"]["font_size"], 16)

    def test_size_and_content_recompute_instead_of_dropping_labels(self):
        spec = _example()
        spec["focus_role"] = "focal"
        for w in (460.8, 493.714):
            frames, _ = self.measure(spec, w, 460, 20)
            self.assertIn("scg--c0-row", frames)
            self.assertEqual(frames["scg--c0-title"]["line_count"], 1)
            self.assertGreaterEqual(frames["scg--c0-art"]["frame"][2], 100)
        frames, _ = self.measure(spec, 460.8, 380, 20)
        self.assertNotIn("scg--c0-row", frames)
        self.assertGreater(frames["scg--c0-detail"]["line_count"], 1)
        spec.update(columns=3, art_position="top", art_height=88)
        frames, _ = self.measure(spec, 620, 460, 20)
        self.assertEqual(frames["scg--c0-art"]["frame"][3], 88)
        self.assertNotIn("scg--c0-row", frames)


if __name__ == "__main__":
    unittest.main()
