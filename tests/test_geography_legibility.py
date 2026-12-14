"""Geometry and ink on projected regions, with no raster fallback."""
from itertools import combinations
import math
import unittest
from xml.etree import ElementTree as ET

import test_presentation_chart_assets as base
from presentation_palette import contrast_ratio

charts = base.charts
SVG = base.SVG
SYMBOL = 'map-proportional-symbol'
CARTOGRAM = 'scaled-cartogram'
CHOROPLETH = 'choropleth'


class GeographyLegibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def render(self, key, data, w=432.8, h=247.314):
        item = dict(id='map', type='chart', asset='chart.'+key, data=data, frame=[0, 0, w, h])
        return charts.render_chart_asset(self.renderer, item)

    def assert_rectangles(self, node, rows):
        from text_measure import measure_text
        paths = list(node.iter(SVG+'path'))
        labels = [e for e in node.iter(SVG+'text') if e.get('text-anchor') == 'middle']
        disks = [tuple(float(e.get(k)) for k in ('cx', 'cy', 'r')) for e in node.iter(SVG+'circle')]
        for path, label, row in zip(paths, labels, rows, strict=True):
            points = [float(v) for v in path.get('d').split() if v not in ('M', 'L', 'Z')]
            xx, yy = points[::2], points[1::2]
            self.assertEqual(label.text, row['label'])
            self.assertGreaterEqual(contrast_ratio(label.get('fill'), path.get('fill')), 4.5)
            x, y, size = (float(label.get(k)) for k in ('x', 'y', 'font-size'))
            self.assertGreaterEqual(size, 12)
            hw = measure_text(label.text, size=size, family=label.get('font-family')) / 2
            self.assertGreater(min(x - hw - min(xx), max(xx) - x - hw, y - size - min(yy),
                                   max(yy) - y - size * .3), 1.95)
            for cx, cy, radius in disks:
                gap = math.hypot(max(0., abs(cx - x) - hw), max(0., y - size - cy, cy - y - .3 * size))
                self.assertGreater(gap - radius, 3.95)
        return disks

    def test_symbols_preserve_area_centers_and_avoid_every_label(self):
        data = charts._example(SYMBOL)['data']
        for w, h in ((432.8, 247.314), (663.2, 378.971), (440.8, 251.886), (980, 490)):
            with self.subTest(w=w, h=h):
                root = self.render(SYMBOL, data, w, h)
                self.assertEqual(ET.tostring(root), ET.tostring(self.render(SYMBOL, data, w, h)))
                disks = self.assert_rectangles(root, data['regions'])
                scales = []
                for (cx, cy, r), path, row in zip(disks, root.iter(SVG+'path'), data['regions'], strict=True):
                    nums = [float(v) for v in path.get('d').split() if v not in ('M', 'L', 'Z')]
                    self.assertAlmostEqual(cx, sum(nums[::2])/4, delta=.01)
                    self.assertAlmostEqual(cy, sum(nums[1::2])/4, delta=.01)
                    scales.append(r * r / row['value'])
                self.assertAlmostEqual(max(scales), min(scales))
                for (x, y, r), (a, b, s) in combinations(disks, 2):
                    self.assertGreater(math.hypot(x-a, y-b), r+s)

    def test_color_and_bounds_after_scaling(self):
        for key in (CARTOGRAM, CHOROPLETH):
            with self.subTest(key=key):
                data = charts._example(key)['data']
                root = self.render(key, data)
                self.assert_rectangles(root, data['regions'])
                if key == CARTOGRAM:
                    scales = []
                    for path, row in zip(root.iter(SVG+'path'), data['regions'], strict=True):
                        xy = [float(v) for v in path.get('d').split() if v not in ('M', 'L', 'Z')]
                        area = abs(charts._polygon_area(list(zip(xy[::2], xy[1::2]))))
                        scales.append(area / row['value'])
                    self.assertLess(max(scales) / min(scales), 1.001)

    def test_shared_scale_under_pressure_and_zero_value(self):
        d = charts._example(SYMBOL)['data']
        d['regions'][0]['value'] = 0
        for i, row in enumerate(d['regions']):
            row['label'] = '甲乙丙丁'[i]
        node = self.render(SYMBOL, d, 400, 212)
        disks = self.assert_rectangles(node, d['regions'])
        self.assertEqual(len(disks), 3)
        self.assertLess(max(r for x, y, r in disks), .12*(212-64))
        scales = [r*r/row['value'] for (x, y, r), row in zip(disks, d['regions'][1:], strict=True)]
        self.assertAlmostEqual(min(scales), max(scales))
        with self.assertRaisesRegex(base.TemplateInputError, 'zero-area'):
            self.render(CARTOGRAM, d)

    def test_exhaustion_cannot_hide_ink_or_data(self):
        for key in (SYMBOL, CARTOGRAM, CHOROPLETH):
            d = charts._example(key)['data']
            d['regions'][0]['label'] = '长名称' * 10
            with self.subTest(key=key), self.assertRaisesRegex(base.TemplateInputError, 'label exceeds'):
                self.render(key, d)
        d = charts._example(SYMBOL)['data']
        d['regions'][0]['value'] = 1e-14
        with self.assertRaisesRegex(base.TemplateInputError, 'positive value'):
            self.render(SYMBOL, d)

    def test_ambiguous_or_concave_centroid_is_rejected(self):
        d = charts._example(SYMBOL)['data']
        d['regions'][1]['boundary'] = d['regions'][0]['boundary']
        with self.assertRaisesRegex(base.TemplateInputError, 'ambiguous'):
            self.render(SYMBOL, d)
        d['regions'] = d['regions'][:1]
        d['regions'][0]['boundary'] = [[0,0], [8,0], [8,8], [7,8], [7,1], [1,1], [1,8], [0,8]]
        with self.assertRaisesRegex(base.TemplateInputError, 'centroid outside'):
            self.render(SYMBOL, d)

    def test_returning_edge_in_label_band_blocks_an_unsafe_fit(self):
        # A transverse edge wholly between corners must constrain the reservation.
        self.assertEqual(charts._map_strip(-2, 1, 2, 1, 2), (0., 0.))
        self.assertEqual(charts._map_strip(2, -8, 10, 8, 2), (math.inf, 5.))
        self.assertEqual(charts._map_strip(-10, 8, -2, -8, 2), (5., math.inf))
        self.assertEqual(charts._map_strip(0, 3, 1, 3, 2), (math.inf, math.inf))
        d = charts._example(SYMBOL)['data']
        d['regions'][0]['boundary'].append([0,0])
        self.assert_rectangles(self.render(SYMBOL, d), d['regions'])


if __name__ == '__main__':
    unittest.main()
