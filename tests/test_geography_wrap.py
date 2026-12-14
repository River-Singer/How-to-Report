"""Long map labels must retain visible text in the right region at full font size."""
import math
from itertools import pairwise
import unittest

import test_presentation_chart_assets as base
from presentation_palette import contrast_ratio

charts = base.charts
K = ('map-proportional-symbol', 'scaled-cartogram', 'choropleth')


class GeographyWrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.ChartAssetsTests.setUpClass()
        cls.renderer = base.SceneRenderer({}, base.ChartAssetsTests.tokens, None,
                                          base.resolve_text, base.resolve_value, {})

    def draw(self, key, label, width=1184, height=510):
        data = charts._example(key)['data']
        data['regions'][0].update(label=label, value=.25)
        chart = charts.render_chart_asset(self.renderer, dict(
            id='map', type='chart', asset='chart.' + key, data=data, frame=[0, 0, width, height]))
        return chart, data

    def verify(self, key, label):
        from text_measure import measure_text
        chart, data = self.draw(key, label)
        texts = [e for e in chart.findall('./{*}text') if e.get('text-anchor') == 'middle']
        self.assertEqual([e.text for e in texts[-3:]], ['B', 'C', 'D'])
        lines = texts[:-3]
        self.assertEqual(''.join(t.text for t in lines), label)
        path = chart.find('./{*}path')
        coords = [float(v) for v in path.get('d').split() if v not in ('M', 'L', 'Z')]
        xx, yy = coords[::2], coords[1::2]
        for t in lines:
            x, y, size = (float(t.get(a)) for a in ('x', 'y', 'font-size'))
            self.assertEqual(size, 16)
            hw = measure_text(t.text, size=size, family=t.get('font-family')) / 2
            self.assertGreaterEqual(contrast_ratio(path.get('fill'), t.get('fill')), 4.5)
            self.assertGreater(min(x - hw - min(xx), max(xx) - x - hw,
                                   y - size - min(yy), max(yy) - y - .3 * size), 1.95)
            for disk in chart.findall('./{*}circle'):
                cx, cy, r = (float(disk.get(k)) for k in ('cx', 'cy', 'r'))
                d = math.hypot(max(0., abs(x - cx) - hw), max(0., y - size - cy, cy - y - .3 * size))
                self.assertGreater(d - r, 3.95)
        for a, b in pairwise(lines):
            self.assertEqual(a.get('x'), b.get('x'))
            self.assertGreater(float(b.get('y')) - float(a.get('y')), 1.3 * 16 + 1.95)
        if key == K[0]:
            scales = [float(node.get('r')) ** 2 / row['value']
                      for node, row in zip(chart.findall('./{*}circle'), data['regions'], strict=True)]
            self.assertAlmostEqual(min(scales), max(scales))
        return [t.text for t in lines]

    def test_use_fewest_balanced_rows_inside_area(self):
        for key in K:
            with self.subTest(key=key):
                self.assertEqual(len(self.verify(key, '售后渠道响应率同比降幅区域甲')),
                                 3 if key == K[1] else 2)
        self.assertEqual(len(self.verify(K[1], '服务完成度阶段统计区域汇总负荷标记')), 4)

    def test_short_label_keeps_one_line(self):
        for key in K:
            with self.subTest(key=key):
                self.assertEqual(self.verify(key, '华南地区'), ['华南地区'])

    def test_narrow_sibling_preserves_shared_midpoint(self):
        data = charts._example(K[1])['data']
        data['regions'][0]['value'] = .25
        for row, suffix in zip(data['regions'], '甲乙丙丁', strict=True):
            row['label'] = '售后渠道响应率同比降幅区域' + suffix
        node = charts.render_chart_asset(self.renderer, dict(
            id='map', type='chart', asset='chart.' + K[1], data=data, frame=[0, 0, 1184, 510]))
        lines = [e.text for e in node.findall('./{*}text')]
        self.assertEqual(lines[:4], ['售后渠道', '响应率', '同比降幅', '区域甲'])
        self.assertEqual(''.join(lines[:2]), lines[4])
        self.assertEqual(''.join(lines), ''.join(row['label'] for row in data['regions']))

    def test_avoid_punctuation_and_unit_splits(self):
        lines = self.verify(K[1], '周期（实际）均值，月末日')
        self.assertTrue(any('（实际）' in s for s in lines))
        self.assertFalse(any(s.startswith('，') or s.endswith('（') for s in lines))
        for label in ('年度销售业务增长已滞后9 天', 'LongUnbreakableLabel', '甲乙丙丁' * 12):
            with self.subTest(label=label), self.assertRaisesRegex(base.TemplateInputError, 'label exceeds'):
                self.draw(K[1], label)

    def test_short_remainder_cannot_become_a_single_character_line(self):
        with self.assertRaisesRegex(base.TemplateInputError, 'label exceeds'):
            self.draw(K[2], '南山区', 310, 164)

    def test_out_of_range_integers_are_input_errors(self):
        for key in K:
            data = charts._example(key)['data']
            for v in (10 ** 400, -(10 ** 5000)):
                data['regions'][0]['value'] = v
                with self.subTest(key=key), self.assertRaisesRegex(base.TemplateInputError,
                                                                   'region value: .*numeric range'):
                    charts.chart_story(key, data)
        self.assertEqual(charts._num(10 ** 300, 'number'), 1e300)
        for v in (True, '3', float('nan'), float('inf')):
            with self.assertRaisesRegex(base.TemplateInputError, 'finite numeric value'):
                charts._num(v, 'number')


if __name__ == '__main__':
    unittest.main()
