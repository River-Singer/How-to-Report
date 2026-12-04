"""Collector orchestration checks with a fake backend; these do not run Office."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'skill-src/shared/scripts'))
sys.path.insert(0, str(PROJECT / 'skill-src/how-to-report/scripts'))
import presentation_powerpoint as host


class PowerPointCollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'source.pptx'
        self.source.write_bytes(b'fake backend input, not real Office evidence')
        self.document = {'schema_version': '0.1', 'project_id': 'host-unit', 'revision': 1,
                         'brief': {}, 'sources': [], 'facts': {}, 'pages': []}
        self.pages = [{'slide_num': 1, 'part': 'ppt/slides/slide7.xml', 'layout_part': 'layout'}]
        self.roster = {'ppt/slides/slide7.xml': {'objects': {'12': {'native_id': '12'}}}}
        self.addCleanup(patch.stopall)
        patch.object(host, 'public_pages', return_value=(self.roster, self.pages)).start()

    def fake_backend(self, request_path):
        from PIL import Image
        request = json.loads(request_path.read_text(encoding='utf-8'))
        target = request_path.parent
        Image.new('RGB', (request['width'], request['height']), 'white').save(target / 'page.png')
        raw = {'status': 'completed', 'cleanup': 'owned-instance-closed',
               'host': {'name': 'fake backend; unit test only', 'version': 'test', 'build': 'test',
                        'platform': 'test', 'fonts': 'unknown'},
               'renders': [{'page': 1, 'path': 'page.png'}]}
        if request['mode'] == 'edit-text':
            (target / 'edited-copy.pptx').write_bytes(b'fake saved copy')
            raw.update(before_text=request['operation']['before'],
                       reopened_text=request['operation']['after'], closed_before_reopen=True)
        (target / 'observation.json').write_text(json.dumps(raw), encoding='utf-8')

    def collect(self, name='output', **kwargs):
        return host.collect(self.source, self.document, self.base / name, **kwargs)

    def test_probe_does_not_instantiate_office(self):
        with patch.object(host.subprocess, 'run', side_effect=AssertionError('COM must not start')):
            result = host.probe_host()
        self.assertFalse(result['office_started'])
        self.assertEqual(result['runtime_capability'], 'unknown')

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_render_binds_source_identity_images_and_unknown_visual_quality(self):
        with patch.object(host, '_run_backend', side_effect=self.fake_backend):
            result = self.collect()
        self.assertEqual(result['kind'], 'target_render')
        self.assertEqual(result['artifact_sha256'], host.digest(self.source))
        self.assertEqual(result['renders'][0]['width'], 1600)
        self.assertEqual(result['requested_pages'], [1])
        self.assertEqual(result['visual_quality'], 'not_assessed')
        self.assertEqual(result['document_hash'], host.document_hash(self.document))
        self.assertTrue((self.base / 'output/evidence.json').is_file())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_missing_render_cannot_publish_evidence(self):
        def backend(path):
            self.fake_backend(path)
            (path.parent / 'page.png').write_text('not an image')
        with patch.object(host, '_run_backend', side_effect=backend):
            with self.assertRaises(OSError):
                self.collect()
        self.assertFalse((self.base / 'output/evidence.json').exists())
        self.assertTrue((self.base / 'output/failure.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_source_changed_during_collection_refuses_evidence(self):
        def backend(path):
            self.fake_backend(path)
            self.source.write_bytes(b'changed')
        with patch.object(host, '_run_backend', side_effect=backend):
            with self.assertRaisesRegex(ValueError, 'source changed'):
                self.collect()
        self.assertFalse((self.base / 'output/evidence.json').exists())

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_edit_uses_actual_public_part_and_never_replaces_source(self):
        before = self.source.read_bytes()
        with patch.object(host, '_run_backend', side_effect=self.fake_backend):
            result = self.collect(mode='edit-text', page=1, native_id='12',
                                  expected_text='before', new_text='after')
        self.assertEqual(result['operation']['part'], 'ppt/slides/slide7.xml')
        self.assertEqual(result['reopened']['text'], 'after')
        self.assertEqual(self.source.read_bytes(), before)
        self.assertNotEqual(result['saved_copy']['sha256'], result['artifact_sha256'])

    @unittest.skipUnless(sys.platform == 'win32', 'Windows wrapper contract')
    def test_page_coverage_and_cleanup_are_required(self):
        for field, value in [('renders', []), ('cleanup', 'exit-not-confirmed')]:
            def backend(path):
                self.fake_backend(path)
                record_path = path.parent / 'observation.json'
                raw = json.loads(record_path.read_text())
                raw[field] = value
                record_path.write_text(json.dumps(raw))
            with patch.object(host, '_run_backend', side_effect=backend):
                with self.assertRaises(ValueError):
                    self.collect(name=field)
            self.assertFalse((self.base / field / 'evidence.json').exists())

    def test_invalid_edit_and_existing_destination_do_not_call_host(self):
        with patch.object(host, '_run_backend', side_effect=AssertionError('must reject first')):
            with self.assertRaisesRegex(ValueError, 'native ID'):
                self.collect(mode='edit-text', page=1, native_id='unknown',
                             expected_text='before', new_text='after')
            with self.assertRaisesRegex(ValueError, 'edit parameters'):
                self.collect(page=1)
            with self.assertRaisesRegex(ValueError, 'integer'):
                self.collect(width=True)
            (self.base / 'exists').mkdir()
            with self.assertRaisesRegex(ValueError, 'already exists'):
                self.collect(name='exists')


if __name__ == '__main__':
    unittest.main()
