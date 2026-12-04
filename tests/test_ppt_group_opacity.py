"""Native group compositing: isolation, local alpha and supported boundaries."""
from __future__ import annotations

from xml.etree import ElementTree as ET
from zipfile import ZipFile
import unittest

import test_ppt_runtime as base

PAIR = ('<rect id="red" x="20" y="20" width="100" height="80" fill="#FF0000"/>'
        '<rect id="blue" x="70" y="40" width="100" height="80" fill="#0000FF"/>')


class GroupOpacityTests(unittest.TestCase):
    setUp = base.PptRuntimeTests.setUp

    def export(self, body, *, root_attributes=''):
        svg = base.SVG.replace('data-pptx-master="user-white"',
                               root_attributes + ' data-pptx-master="user-white"')
        start = svg.index('<text id="title"')
        self.slide.write_text(svg[:start] + body + '</svg>', encoding='utf-8')
        base.runtime.check_project(self.project, self.tokens)
        output = self.base / 'group.pptx'
        base.runtime.export_project(self.project, output, self.tokens)
        with ZipFile(output) as package:
            return ET.fromstring(package.read('ppt/slides/slide1.xml'))

    def group(self, body=PAIR, attrs='opacity="0.5"'):
        return f'<g id="alpha" data-pptx-bounds="20 20 150 100" {attrs}>{body}</g>'

    def test_group_alpha_is_post_composition_not_child_alpha(self):
        root = self.export(self.group())
        ns = base.runtime.NS
        self.assertEqual([n.get('amt') for n in root.findall('.//a:effectDag/a:alphaModFix', ns)], ['50000'])
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', ns), [])
        group = root.find('.//p:grpSp', ns)
        self.assertEqual(len(group.findall('p:sp', ns)), 2)
        self.assertEqual(root.findall('.//p:pic', ns), [])

    def test_nested_and_single_child_groups_retain_independent_isolation(self):
        body = self.group('<g opacity="0.4">' + PAIR + '</g>', 'opacity="0.5"')
        root = self.export(body)
        ns = base.runtime.NS
        self.assertEqual([n.get('amt') for n in root.findall('.//a:effectDag/a:alphaModFix', ns)], ['50000', '40000'])
        self.assertEqual(len(root.findall('.//p:grpSp', ns)), 2)
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', ns), [])

    def test_fill_stroke_and_leaf_opacity_remain_local(self):
        leaf = ('<rect x="20" y="20" width="100" height="80" fill="#FF0000" '
                'stroke="#0000FF" stroke-width="2" opacity="0.8"/>')
        root = self.export(self.group(leaf, 'opacity="0.5" fill-opacity="0.5" stroke-opacity="0.25"'))
        ns = base.runtime.NS
        self.assertEqual([n.get('amt') for n in root.findall('.//a:alphaModFix', ns)], ['50000'])
        shape = root.find('.//p:grpSp/p:sp', ns)
        self.assertEqual(shape.find('p:spPr/a:solidFill/a:srgbClr/a:alpha', ns).get('val'), '40000')
        self.assertEqual(shape.find('p:spPr/a:ln/a:solidFill/a:srgbClr/a:alpha', ns).get('val'), '20000')

    def test_inline_opacity_overrides_attribute_without_inheriting_it(self):
        root = self.export(self.group(attrs='opacity="0.2" style="opacity:0.6"'))
        ns = base.runtime.NS
        self.assertEqual(root.find('.//a:alphaModFix', ns).get('amt'), '60000')
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', ns), [])

    def test_zero_opacity_remains_isolated_and_one_has_no_effect(self):
        root = self.export(self.group(attrs='opacity="0"'))
        self.assertEqual(root.find('.//a:alphaModFix', base.runtime.NS).get('amt'), '0')

    def test_opaque_group_does_not_gain_effect(self):
        root = self.export(self.group(attrs='opacity="1"'))
        self.assertEqual(root.findall('.//a:alphaModFix', base.runtime.NS), [])

    def test_local_use_expansion_retains_group_isolation(self):
        body = '<defs><g id="pair">' + PAIR + '</g></defs>'
        body += self.group('<use href="#pair"/>')
        root = self.export(body)
        self.assertEqual(root.find('.//a:alphaModFix', base.runtime.NS).get('amt'), '50000')
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', base.runtime.NS), [])

    def test_group_rotation_keeps_compositing_container(self):
        root = self.export(self.group(attrs='opacity="0.5" transform="rotate(20 90 70)"'))
        group = root.find('.//p:grpSp', base.runtime.NS)
        self.assertIsNotNone(group.find('p:grpSpPr/a:effectDag/a:alphaModFix', base.runtime.NS))
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', base.runtime.NS), [])

    def test_use_local_opacity_is_rechecked_after_expansion(self):
        body = '<defs><g id="pair">' + PAIR + '</g></defs>'
        body += self.group('<use href="#pair" opacity="0.5"/>', 'opacity="1"')
        root = self.export(body)
        self.assertEqual(root.find('.//a:alphaModFix', base.runtime.NS).get('amt'), '50000')
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', base.runtime.NS), [])

    def test_use_and_referenced_group_keep_two_opacity_scopes(self):
        body = '<defs><g id="pair" opacity="0.4">' + PAIR + '</g></defs>'
        body += '<use href="#pair" style="opacity:0.5"/>'
        root = self.export(body)
        self.assertEqual([n.get('amt') for n in root.findall('.//a:alphaModFix', base.runtime.NS)], ['50000', '40000'])
        self.assertEqual(root.findall('.//a:srgbClr/a:alpha', base.runtime.NS), [])

    def test_invalid_opacity_numbers_fail_before_export(self):
        for value in ('NaN', 'Infinity', '-Infinity'):
            with self.subTest(value=value), self.assertRaises(base.runtime.PptRuntimeError):
                self.export(self.group(attrs=f'opacity="{value}"'))
        self.assertFalse((self.base / 'group.pptx').exists())

    def test_negative_opacity_clamps_to_isolated_zero(self):
        root = self.export(self.group(attrs='opacity="-0.1"'))
        self.assertEqual(root.find('.//a:alphaModFix', base.runtime.NS).get('amt'), '0')

    def test_opacity_above_one_clamps_to_opaque(self):
        root = self.export(self.group(attrs='opacity="1.1"'))
        self.assertEqual(root.findall('.//a:alphaModFix', base.runtime.NS), [])

    def test_child_fill_override_does_not_flatten_parent_compositing(self):
        leaf = '<rect x="20" y="20" width="100" height="80" fill="#FF0000" fill-opacity="0.8"/>'
        root = self.export(self.group(leaf, 'style="opacity:0.5;fill-opacity:0.25"'))
        ns = base.runtime.NS
        self.assertEqual(root.find('.//p:grpSp/p:grpSpPr/a:effectDag/a:alphaModFix', ns).get('amt'), '50000')
        self.assertEqual(root.find('.//p:grpSp/p:sp/p:spPr/a:solidFill/a:srgbClr/a:alpha', ns).get('val'), '80000')

    def test_root_opacity_is_rejected_before_structured_export(self):
        for opacity in ('0', '0.5'):
            with self.subTest(opacity=opacity), self.assertRaisesRegex(base.runtime.PptRuntimeError, 'isolated opacity'):
                self.export(self.group(attrs=''), root_attributes=f'opacity="{opacity}"')

    def test_unverified_filter_carrier_anchor_and_viewport_combinations_are_rejected(self):
        base.runtime._engine_modules()
        from svg_to_pptx.drawingml.utils import project_opacity_errors
        cases = [
            '<g opacity="0.5" filter="url(#shadow)"/>',
            '<g opacity="0.5" data-pptx-semantic-object="shape"/>',
            '<g opacity="0.5"><g data-pptx-replace-with="native-chart"/></g>',
            '<g style="opacity:0.5"><g data-pptx-roundtrip-object="native-restore-placeholder"/></g>',
            '<svg opacity="0.5"/>', '<a opacity="0.5"/>',
        ]
        for body in cases:
            with self.subTest(body=body):
                root = ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg">' + body + '</svg>')
                self.assertTrue(project_opacity_errors(root))


if __name__ == '__main__':
    unittest.main()
