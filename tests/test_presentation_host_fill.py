"""Synthetic ZIP and fake-COM checks; never launches Office or compiles a deck."""
from copy import deepcopy
from io import BytesIO
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'skill-src/shared/scripts'))
sys.path.insert(0, str(PROJECT / 'skill-src/how-to-report/scripts'))
import presentation_host_evidence as evidence
import presentation_powerpoint as host
from presentation_native_fill import A, P, shape_fill, srgb

PART = 'ppt/slides/slide7.xml'
SLIDE = f'''<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree><p:grpSp>
<p:nvGrpSpPr><p:cNvPr id="2" name="group"/></p:nvGrpSpPr><p:grpSpPr/>
<p:sp><p:nvSpPr><p:cNvPr id="12" name="freeform"/><p:nvPr/></p:nvSpPr><p:spPr>
<a:custGeom><a:pathLst><a:path w="100" h="100"><a:moveTo><a:pt x="0" y="0"/></a:moveTo>
<a:lnTo><a:pt x="100" y="0"/></a:lnTo><a:lnTo><a:pt x="50" y="100"/></a:lnTo><a:close/>
</a:path></a:pathLst></a:custGeom><a:solidFill><a:srgbClr val="2468AC"/></a:solidFill></p:spPr>
<p:txBody><a:p><a:r><a:t>Before</a:t></a:r></a:p></p:txBody></p:sp>
</p:grpSp></p:spTree></p:cSld></p:sld>'''


def package(slide=SLIDE):
    stream = BytesIO()
    relationships = 'http://schemas.openxmlformats.org/package/2006/relationships'
    with ZipFile(stream, 'w') as zipfile:
        zipfile.writestr(PART, slide)
        zipfile.writestr('ppt/slideLayouts/slideLayout9.xml', f'<p:sldLayout xmlns:p="{P}"/>')
        zipfile.writestr('ppt/presentation.xml', f'<p:presentation xmlns:p="{P}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId r:id="s7"/></p:sldIdLst></p:presentation>')
        zipfile.writestr('ppt/_rels/presentation.xml.rels', f'<Relationships xmlns="{relationships}"><Relationship Id="s7" Type="x/slide" Target="slides/slide7.xml"/></Relationships>')
        zipfile.writestr('ppt/slides/_rels/slide7.xml.rels', f'<Relationships xmlns="{relationships}"><Relationship Id="l9" Type="x/slideLayout" Target="../slideLayouts/slideLayout9.xml"/></Relationships>')
    return stream.getvalue()


class NativeFillTests(unittest.TestCase):
    def test_nested_native_shape_and_canonical_rgb(self):
        self.assertEqual(shape_fill(package(), PART, '12'), '2468AC')
        self.assertEqual(srgb('abC012'), 'ABC012')
        self.assertEqual(shape_fill(package(SLIDE.replace('val="2468AC"/>', 'val="2468AC"><a:alpha val="100000"/></a:srgbClr>')), PART, '12'), '2468AC')
        for value in ('#2468AC', ' 2468AC', '+2468A', '2468ACFF', '', True, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                srgb(value)
        with self.assertRaises(ValueError):
            srgb('abcdef', canonical=True)

    def test_unsupported_shape_fill_and_geometry_are_rejected(self):
        variants = [
            SLIDE.replace('id="12"', 'id="2"'),
            SLIDE.replace('<p:sp>', '<p:pic>').replace('</p:sp>', '</p:pic>'),
            SLIDE.replace('<p:nvPr/>', '<p:nvPr><p:ph/></p:nvPr>'),
            SLIDE.replace('custGeom', 'prstGeom'),
            SLIDE.replace('<a:close/>', ''),
            SLIDE.replace('x="50" y="100"', 'x="50" y="0"'),
            SLIDE.replace('x="50"', 'x="adjustment"'),
            SLIDE.replace('w="100" h="100"', 'w="100" h="100" fill="none"'),
            SLIDE.replace('w="100" h="100"', 'w="100" h="100" fill="darken"'),
            SLIDE.replace('<a:solidFill><a:srgbClr val="2468AC"/></a:solidFill>', ''),
            SLIDE.replace('solidFill', 'gradFill'),
            SLIDE.replace('<a:srgbClr val="2468AC"/>', '<a:schemeClr val="accent1"/>'),
            SLIDE.replace('<a:srgbClr val="2468AC"/>', '<a:srgbClr val="2468AC"><a:alpha val="50000"/></a:srgbClr>'),
            SLIDE.replace('<a:srgbClr val="2468AC"/>', '<a:srgbClr val="2468AC"><a:lumMod val="100000"/></a:srgbClr>'),
            SLIDE.replace('<a:solidFill>', '<a:noFill/><a:solidFill>'),
            SLIDE.replace('p:sld', 'p:sldLayout'),
        ]
        for index, slide in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                shape_fill(package(slide), PART, '12')
        for native_id in ('2', 'missing'):
            with self.assertRaises(ValueError):
                shape_fill(package(), PART, native_id)

    def test_duplicate_part_and_non_zip_are_rejected(self):
        import warnings
        stream = BytesIO(package())
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with ZipFile(stream, 'a') as zipfile:
                zipfile.writestr(PART, SLIDE)
        for raw in (stream.getvalue(), b'not a ZIP'):
            with self.assertRaises(ValueError):
                shape_fill(raw, PART, '12')


class HostFillTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'source.pptx'
        self.source.write_bytes(package())
        self.document = {'schema_version': '0.1', 'project_id': 'fill-unit', 'revision': 1,
                         'brief': {}, 'sources': [], 'facts': {}, 'pages': []}
        self.counter = 0

    def observation(self, color):
        r, g, b = [int(color[i:i+2], 16) for i in (0, 2, 4)]
        return {'native_id': '12', 'page': 1, 'shape_type': 5, 'fill_type': 1, 'color_type': 1,
                'visible': -1, 'transparency': 0, 'rgb_long': r | g << 8 | b << 16, 'fill_srgb': color}

    def backend(self, request_path, *, saved_slide=None, change_raw=None):
        from PIL import Image
        request = json.loads(request_path.read_text())
        root = request_path.parent
        Image.new('RGB', (request['width'], request['height']), 'white').save(root / 'page.png')
        (root / 'edited-copy.pptx').write_bytes(package(saved_slide or SLIDE.replace('2468AC', 'C86432')))
        raw = {'status': 'completed', 'cleanup': 'owned-instance-closed',
               'host': {'name': 'Microsoft PowerPoint', 'version': 'synthetic', 'build': 'unit',
                        'platform': 'fake backend, no Office', 'fonts': 'unknown'},
               'renders': [{'page': 1, 'path': 'page.png'}], 'closed_before_reopen': True,
               'before_fill': self.observation('2468AC'), 'after_fill': self.observation('C86432'),
               'reopened_fill': self.observation('C86432')}
        if change_raw:
            change_raw(raw)
        (root / 'observation.json').write_text(json.dumps(raw))

    def collect(self, **kwargs):
        self.counter += 1
        parameters = dict(mode='edit-fill', page=1, native_id='12', expected_fill='2468AC', new_fill='C86432')
        parameters.update(kwargs)
        return host.collect(self.source, self.document, self.base / str(self.counter), **parameters)

    def state(self):
        return {'project_id': self.document['project_id'], 'document_revision': 1,
                'document_hash': host.document_hash(self.document),
                'artifact': {'path': str(self.source), 'sha256': host.digest(self.source),
                             'provenance': {'pages': host.public_pages(self.source)[1]}}}

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_fill_wrapper_and_typed_actual_zip_validation(self):
        original = self.source.read_bytes()
        with patch.object(host, '_run_backend', side_effect=self.backend):
            result = self.collect(expected_fill='2468ac', new_fill='c86432')
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(result['schema'], evidence.FILL_SCHEMA)
        self.assertEqual(result['operation']['before'], '2468AC')
        summary = evidence.validate_host_evidence(self.state(), self.base / '1/evidence.json', 'editability')
        self.assertEqual(summary['schema'], evidence.FILL_SCHEMA)
        self.assertEqual(summary['scope'], 'isolated-native-freeform-solid-fill-save-reopen')
        self.assertEqual(summary['visual_quality'], 'not_assessed')

    def test_invalid_inputs_fail_before_host_and_before_output(self):
        variants = [{'page': True}, {'page': 2}, {'native_id': '2'}, {'native_id': 'missing'},
                    {'expected_fill': 'FFFFFF'}, {'new_fill': '2468AC'}, {'new_fill': '#C86432'},
                    {'expected_text': 'unexpected'}]
        with patch.object(host, '_run_backend', side_effect=AssertionError('must not start Office')):
            for changes in variants:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    self.collect(**changes)
                self.assertFalse((self.base / str(self.counter)).exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_saved_bytes_and_raw_observation_cannot_fake_the_edit(self):
        cases = [(SLIDE, None), (SLIDE.replace('2468AC', 'FFFFFF'), None),
                 (SLIDE.replace('2468AC', 'C86432').replace('solidFill', 'gradFill'), None),
                 (SLIDE.replace('2468AC', 'C86432').replace('<a:close/>', ''), None),
                 (None, lambda r: r['reopened_fill'].update(native_id='13')),
                 (None, lambda r: r['reopened_fill'].update(rgb_long=0xC86432)),
                 (None, lambda r: r.update(closed_before_reopen=False)),
                 (None, lambda r: r.update(cleanup='exit-not-confirmed')),
                 (None, lambda r: r['before_fill'].update(fill_type=3)),
                 (None, lambda r: r['after_fill'].update(transparency=True))]
        for saved, change in cases:
            with self.subTest(saved=saved, change=change):
                with patch.object(host, '_run_backend', side_effect=lambda p: self.backend(p, saved_slide=saved, change_raw=change)):
                    with self.assertRaises(ValueError):
                        self.collect()
                self.assertFalse((self.base / str(self.counter) / 'evidence.json').exists())
                self.assertTrue((self.base / str(self.counter) / 'failure.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_version_operation_coverage_and_other_object_substitution_rejected(self):
        with patch.object(host, '_run_backend', side_effect=self.backend):
            record = self.collect()
        detail = self.base / '1/evidence.json'
        for modify in (lambda r: r.update(schema=evidence.SCHEMA),
                       lambda r: r.update(kind='target_render'),
                       lambda r: r['operation'].update(property='text'),
                       lambda r: r['operation'].update(before='FFFFFF'),
                       lambda r: r['operation'].update(page=True),
                       lambda r: r.update(succeeded_pages=[]),
                       lambda r: r.pop('native_fill_reader'),
                       lambda r: r['native_fill_reader'].update(sha256='0' * 64),
                       lambda r: r['reopened'].update(native_id='13')):
            candidate = deepcopy(record)
            modify(candidate)
            detail.write_text(json.dumps(candidate))
            with self.assertRaises(ValueError):
                evidence.validate_host_evidence(self.state(), detail, candidate['kind'])
        # Another genuine saved object with the requested color cannot stand in
        # for the original ID, even though that other object passes shape_fill.
        tree = ET.fromstring(SLIDE)
        copy_shape = deepcopy(tree.find('.//{' + P + '}sp'))
        copy_shape.find('{' + P + '}nvSpPr/{' + P + '}cNvPr').set('id', '13')
        copy_shape.find('{' + P + '}spPr/{' + A + '}solidFill/{' + A + '}srgbClr').set('val', 'C86432')
        tree.find('.//{' + P + '}spTree').append(copy_shape)
        saved = self.base / '1/edited-copy.pptx'
        saved.write_bytes(package(ET.tostring(tree)))
        record['saved_copy']['sha256'] = host.digest(saved)
        record['reopened'].update(artifact_sha256=host.digest(saved), native_id='13')
        detail.write_text(json.dumps(record))
        self.assertEqual(shape_fill(saved.read_bytes(), PART, '13'), 'C86432')
        with self.assertRaisesRegex(ValueError, 'same part and native object'):
            evidence.validate_host_evidence(self.state(), detail, 'editability')

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_reader_change_during_capture_refuses_publication(self):
        reader = self.base / 'reader.py'
        reader.write_bytes(host.FILL_READER.read_bytes())
        def backend(path):
            self.backend(path)
            reader.write_bytes(reader.read_bytes() + b'\n# changed reader\n')
        with patch.object(host, 'FILL_READER', reader), patch.object(host, '_run_backend', side_effect=backend):
            with self.assertRaisesRegex(ValueError, 'reader changed'):
                self.collect()
        self.assertFalse((self.base / '1/evidence.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_saved_copy_change_after_read_refuses_publication(self):
        calls = 0
        def inspect(raw, part, native_id):
            nonlocal calls
            calls += 1
            result = shape_fill(raw, part, native_id)
            if calls == 2:
                (self.base / '1/edited-copy.pptx').write_bytes(b'changed after captured read')
            return result
        with patch.object(host, 'shape_fill', side_effect=inspect), patch.object(host, '_run_backend', side_effect=self.backend):
            with self.assertRaisesRegex(ValueError, 'changed before evidence'):
                self.collect()
        self.assertFalse((self.base / '1/evidence.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_fill_dependencies_changed_during_saved_zip_read_refuse_publication(self):
        reader, backend, wrapper = [self.base / name for name in ('reader.py', 'backend.ps1', 'wrapper.py')]
        originals = {reader: host.FILL_READER.read_bytes(), backend: host.BACKEND.read_bytes(),
                     wrapper: Path(host.__file__).read_bytes()}
        for selected in ('reader', 'backend', 'wrapper', 'source', 'input', 'image', 'observation'):
            with self.subTest(selected=selected):
                self.source.write_bytes(package())
                for path, raw in originals.items():
                    path.write_bytes(raw)
                calls = 0
                def inspect(raw, part, native_id):
                    nonlocal calls
                    calls += 1
                    result = shape_fill(raw, part, native_id)
                    if calls == 2:
                        output = self.base / str(self.counter)
                        path = {'reader': reader, 'backend': backend, 'wrapper': wrapper, 'source': self.source,
                                'input': output / 'input.pptx', 'image': output / 'page.png',
                                'observation': output / 'observation.json'}[selected]
                        path.write_bytes(path.read_bytes() + b'\nchanged after early checks\n')
                    return result
                with patch.object(host, 'FILL_READER', reader), patch.object(host, 'BACKEND', backend), \
                        patch.object(host, '__file__', str(wrapper)), patch.object(host, 'shape_fill', side_effect=inspect), \
                        patch.object(host, '_run_backend', side_effect=self.backend):
                    with self.assertRaisesRegex(ValueError, 'dependency changed before publication'):
                        self.collect()
                self.assertFalse((self.base / str(self.counter) / 'evidence.json').exists())
                self.assertTrue((self.base / str(self.counter) / 'failure.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_raw_observation_hash_binds_parsed_bytes_not_a_later_replacement(self):
        original = host._images
        def replace_observation(raw, output):
            images = original(raw, output)
            path = output / 'observation.json'
            replacement = json.loads(path.read_bytes())
            replacement['reopened_fill']['fill_srgb'] = 'FFFFFF'
            path.write_text(json.dumps(replacement))
            return images
        with patch.object(host, '_images', side_effect=replace_observation), patch.object(host, '_run_backend', side_effect=self.backend):
            with self.assertRaisesRegex(ValueError, 'dependency changed before publication'):
                self.collect()
        self.assertFalse((self.base / '1/evidence.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_typed_reader_attachment_change_during_saved_read_is_rejected(self):
        reader = self.base / 'reader.py'
        reader.write_bytes(host.FILL_READER.read_bytes())
        with patch.object(host, 'FILL_READER', reader), patch.object(host, '_run_backend', side_effect=self.backend):
            self.collect()
        calls = 0
        def inspect(raw, part, native_id):
            nonlocal calls
            calls += 1
            result = shape_fill(raw, part, native_id)
            if calls == 2:
                reader.write_bytes(reader.read_bytes() + b'\nchanged typed reader\n')
            return result
        with patch.object(evidence, 'shape_fill', side_effect=inspect), self.assertRaisesRegex(ValueError, 'changed'):
            evidence.validate_host_evidence(self.state(), self.base / '1/evidence.json', 'editability')

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_legacy_render_and_text_keep_original_summary_schema_and_scope(self):
        with patch.object(host, '_run_backend', side_effect=self.backend):
            record = self.collect()
        record.update(schema=evidence.SCHEMA)
        record['operation'].update(property='text', before='Before', after='After')
        saved = self.base / '1/edited-copy.pptx'
        saved.write_bytes(package(SLIDE.replace('Before', 'After')))
        record['saved_copy']['sha256'] = host.digest(saved)
        record['reopened'] = dict(closed_before_reopen=True, artifact_sha256=host.digest(saved), part=PART, native_id='12', text='After')
        detail = self.base / '1/evidence.json'
        detail.write_text(json.dumps(record))
        summary = evidence.validate_host_evidence(self.state(), detail, 'editability')
        self.assertEqual((summary['schema'], summary['scope']), (evidence.SCHEMA, 'isolated-native-text-edit-save-reopen'))
        record['kind'] = 'target_render'
        detail.write_text(json.dumps(record))
        summary = evidence.validate_host_evidence(self.state(), detail, 'target_render')
        self.assertEqual((summary['schema'], summary['scope']), (evidence.SCHEMA, 'all-public-pages-rendered'))

    @unittest.skipUnless(sys.platform == 'win32', 'PowerShell helper-only check')
    def test_real_powershell_channel_conversion_without_com_or_office(self):
        path = str(host.BACKEND).replace("'", "''")
        command = f'''$errors=$null; $tokens=$null
$ast=[Management.Automation.Language.Parser]::ParseFile('{path}',[ref]$tokens,[ref]$errors)
if($errors.Count){{throw ($errors|Out-String)}}
$functions=$ast.FindAll({{param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in @('Release-Com','Read-Fill','Set-Fill')}},$true)
foreach($f in $functions){{. ([scriptblock]::Create($f.Extent.Text))}}
$shape=[pscustomobject]@{{Id=12;Type=5;Fill=[pscustomobject]@{{Visible=-1;Type=1;Transparency=0;ForeColor=[pscustomobject]@{{Type=1;RGB=0}}}}}}
Set-Fill $shape 'C86432'
Read-Fill $shape 1 | ConvertTo-Json -Compress
'''
        encoded = base64.b64encode(command.encode('utf-16le')).decode('ascii')
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode('utf-8', errors='replace'))
        actual = json.loads(result.stdout.decode('utf-8-sig'))
        self.assertEqual(actual['rgb_long'], 0x3264C8)
        self.assertEqual(actual['fill_srgb'], 'C86432')
        self.assertEqual(actual['native_id'], '12')


if __name__ == '__main__':
    unittest.main()
