"""Map-heatmap and contour-map swatch legend width, height, wrapping, and narrow-slot rejection."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import test_presentation_chart_assets as base
from text_measure import measure_text

charts = base.charts
SVG = base.SVG


class _ChartRendererStub:
    def __init__(self, tokens, width=1280, height=720):
        self.canvas = (width, height)
        self.tokens = tokens
        self.helpers = {}

    def color(self, value):
        return value


def _legend_entries(node):
    """Extract legend (swatch_rect, text_node) pairs."""
    rects = [el for el in node.iter(SVG + "rect")]
    texts = [el for el in node.iter(SVG + "text")]
    pairs = []
    for txt in texts:
        tx, ty = float(txt.get("x")), float(txt.get("y"))
        size = float(txt.get("font-size"))
        sw = min(
            rects,
            key=lambda r: abs((float(r.get("y")) + float(r.get("height")) / 2) - (ty - 0.25 * size))
            + abs((float(r.get("x")) + float(r.get("width"))) - tx),
        )
        pairs.append((sw, txt))
    return pairs


class ChartFieldLegendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.tokens = base.ChartAssetsTests.tokens

    def render_field(self, key, frame, levels=None, values=None):
        data = charts._example(key)["data"]
        if levels is not None:
            data = {**data, "levels": levels}
        if values is not None:
            data = {**data, "values": values}
        item = {"id": f"t-{key}", "type": "chart_asset", "asset": f"chart.{key}", "data": data, "frame": list(frame)}
        return charts.render_chart_asset(_ChartRendererStub(self.tokens), item)

    def assert_legend_clean(self, node, frame, *, expected_rows=None):
        fx, fy, fw, fh = frame
        pairs = _legend_entries(node)
        self.assertGreaterEqual(len(pairs), 2)
        legend_rects = {sw for sw, _ in pairs}
        plot_rects = [r for r in node.iter(SVG + "rect") if r not in legend_rects]

        by_row = {}
        for sw, txt in pairs:
            sx, sy, sw_w, sw_h = (float(sw.get(k)) for k in ("x", "y", "width", "height"))
            tx, ty, size = float(txt.get("x")), float(txt.get("y")), float(txt.get("font-size"))
            tw = measure_text(txt.text or "", size=size, family=txt.get("font-family"), weight="400")
            # Swatch strictly to the left of label with positive clearance
            self.assertGreaterEqual(tx - (sx + sw_w), size * 0.25)
            # Both swatch and text (including PowerPoint right bearing) inside container
            self.assertGreaterEqual(sx, fx - 0.1)
            self.assertLessEqual(tx + tw + 2.5, fx + fw + 0.1)
            self.assertGreaterEqual(sy, fy - 0.1)
            self.assertLessEqual(ty + size * 0.3, fy + fh + 0.1)
            row_key = round(ty, 1)
            by_row.setdefault(row_key, []).append((sx, sx + sw_w, tx, tx + tw, ty, size))

        row_ys = sorted(by_row)
        if expected_rows is not None:
            self.assertEqual(len(row_ys), expected_rows)

        # Within each row, adjacent entries stay strictly separated even with PowerPoint right bearing
        for ry in row_ys:
            entries = sorted(by_row[ry], key=lambda item: item[0])
            for a, b in zip(entries, entries[1:]):
                prev_right_with_bearing = a[3] + max(a[5] * 0.25, 2.0 * 96.0 / 72.0)
                next_swatch_left = b[0]
                self.assertGreaterEqual(next_swatch_left - prev_right_with_bearing, a[5] * 0.3)

        # Between consecutive rows, vertical step exceeds PowerPoint native text-box height (~1.2em)
        for y_top, y_bot in zip(row_ys, row_ys[1:]):
            size = by_row[y_top][0][5]
            self.assertGreaterEqual(y_bot - y_top, size * 1.45)

        # Plot cells stay cleanly above the top-most legend row
        if plot_rects:
            plot_bottom = max(float(r.get("y")) + float(r.get("height")) for r in plot_rects)
            top_legend_text_top = min(e[4] - e[5] for e in by_row[row_ys[0]])
            self.assertGreaterEqual(top_legend_text_top - plot_bottom, 8.0)

    def test_wide_map_heatmap_and_contour_keep_single_row(self):
        frame = [50, 140, 576, 430]
        for key in ("map-heatmap", "contour-map"):
            with self.subTest(key=key):
                node = self.render_field(key, frame)
                self.assert_legend_clean(node, frame, expected_rows=1)

    def test_three_column_map_heatmap_wraps_cleanly_without_overlap(self):
        # Exact geometry of 1:1:1 three-column slot (374.67 x 470.57 px) where 1-row legend overlapped
        frame = [855.33, 140.87, 374.67, 470.57]
        node = self.render_field("map-heatmap", frame, levels=[2.5, 4.5, 6.5])
        self.assert_legend_clean(node, frame, expected_rows=2)

    def test_packed_single_row_used_when_unequal_entries_fit_one_row(self):
        # Equal slots would fail because (200.5, 999.5] > c.width / 4, while packed 1-row fits cleanly
        frame = [50, 140, 480, 380]
        node = self.render_field("map-heatmap", frame, levels=[1, 200.5, 999.5])
        self.assert_legend_clean(node, frame, expected_rows=1)
        pairs = _legend_entries(node)
        xs = sorted(float(sw.get("x")) for sw, _ in pairs)
        gaps = [b - a for a, b in zip(xs, xs[1:])]
        self.assertGreater(max(gaps) - min(gaps), 5.0)

    def test_contour_map_wraps_in_narrow_tall_slot(self):
        frame = [50, 140, 290, 460]
        node = self.render_field("contour-map", frame, levels=[12.5, 24.5, 36.5, 48.5, 60.5])
        self.assert_legend_clean(node, frame)

    def test_ultra_narrow_entry_rejected_with_locatable_error(self):
        # Minimum _Canvas width is 256px (c.width=144px); long interval labels cannot fit even 1 per row
        frame = [50, 140, 256, 420]
        with self.assertRaisesRegex(base.TemplateInputError, r"map-heatmap legend entry needs .* available"):
            self.render_field("map-heatmap", frame, levels=[123456.7, 234567.8, 345678.9])

    def test_shallow_narrow_slot_rejects_when_wrapped_legend_crowds_plot(self):
        # Narrow + short container: wrapping 4 entries into 4 rows leaves insufficient plot height
        frame = [50, 140, 256, 175]
        with self.assertRaisesRegex(base.TemplateInputError, r"map-heatmap legend needs .* plot height"):
            self.render_field("map-heatmap", frame, levels=[2.5, 4.5, 6.5])


if __name__ == "__main__":
    unittest.main()
