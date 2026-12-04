"""Real small exports and fault probes for final structured-layout identity."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import test_ppt_runtime as base

runtime = base.runtime
ACCENT = '<rect id="shared-accent" data-pptx-layer="layout" x="48" y="110" width="1184" height="8" fill="#003591"/>'
GROUP = ('<g id="shared-accent" data-pptx-layer="layout">'
         '<g id="nested"><rect id="left" x="48" y="110" width="200" height="8" fill="#003591"/>'
         '<rect id="right" x="248" y="110" width="200" height="8" fill="#5385C5"/></g></g>')


@unittest.skipUnless(importlib.util.find_spec("pptx"), "python-pptx unavailable")
class FinalBindingTests(unittest.TestCase):
    setUp = base.PptRuntimeTests.setUp

    def export_pair(self, accent=ACCENT, suffix="one", insert=""):
        for number in (1, 2):
            svg = base.SVG.replace('<text id="title"', insert + accent + '<text id="title"')
            svg = svg.replace('Technical geometry check', f'Synthetic page {number}')
            (self.project / "svg_output" / f"{number:02}.svg").write_text(svg, encoding="utf-8")
        runtime.check_project(self.project, self.tokens)
        output = self.base / f"{suffix}.pptx"
        receipt = runtime.export_project(self.project, output, self.tokens)
        sidecar = Path(receipt["final_binding"]["path"])
        binding = json.loads(sidecar.read_text(encoding="utf-8"))
        return output, sidecar, binding, receipt

    def test_actual_shared_layout_promotes_both_source_occurrences(self):
        output, sidecar, binding, receipt = self.export_pair()
        self.assertEqual(len(binding["bindings"]), 1)
        item = binding["bindings"][0]
        self.assertEqual(item["svg_id"], "shared-accent")
        self.assertEqual(item["affected_slides"], [1, 2])
        self.assertEqual(len(item["occurrences"]), 2)
        self.assertEqual(len(item["target_ids"]), 1)
        # Same local ID on two source slides remains two distinct occurrences.
        first, second = item["occurrences"]
        self.assertNotEqual(first["source_part"], second["source_part"])
        self.assertEqual(first["id_map"], second["id_map"])
        with ZipFile(output) as package:
            target = ET.fromstring(package.read(item["target_part"]))
            self.assertEqual(sum(x.get("id") in item["target_ids"] for x in target.iter(f'{{{runtime.NS["p"]}}}cNvPr')), 1)
            for occurrence in item["occurrences"]:
                source = ET.fromstring(package.read(occurrence["source_part"]))
                self.assertFalse(set(occurrence["id_map"]) & {x.get("id") for x in source.iter(f'{{{runtime.NS["p"]}}}cNvPr')})
        self.assertEqual(receipt["final_binding"]["sha256"], hashlib.sha256(sidecar.read_bytes()).hexdigest())
        self.assertEqual(binding["artifact_sha256"], receipt["sha256"])
        self.assertEqual(binding["checked_inputs"], receipt["checked_inputs"])
        self.assertEqual(runtime.inspect_binding(output, sidecar)["status"], "pass")
        self.assertEqual(binding["host_render"], "not_run")
        self.assertTrue(all(not Path(x["svg"]).is_absolute() for x in binding["conversion_trace"]))
        self.assertFalse((self.project / "object-map.json").exists())

    def test_promotion_preserves_logical_identity_after_source_renumbering(self):
        _, _, old, _ = self.export_pair()
        _, _, new, _ = self.export_pair(ACCENT, "two", '<rect id="extra" data-pptx-layer="master" x="50" y="250" width="10" height="10" fill="#000000"/>')
        a, b = old["bindings"][0], new["bindings"][0]
        self.assertEqual(a["svg_id"], b["svg_id"])
        self.assertNotEqual(list(a["occurrences"][0]["id_map"]), list(b["occurrences"][0]["id_map"]))
        for event in (a, b):
            for occurrence in event["occurrences"]:
                self.assertEqual(list(occurrence["id_map"].values()), event["target_ids"])
            self.assertEqual(event["operation_support"], "not_assessed")

    def test_append_maps_nested_native_group_and_refuses_duplicate_source_ids(self):
        runtime._engine_modules()
        from svg_to_pptx.pptx_package.builder import _append_shape_to_part
        from svg_to_pptx.pptx_package.template_structure import TemplateStructureError
        # Structured SVG currently rejects fixed groups. Exercise the actual
        # append primitive without claiming that public production capability.
        namespace = runtime.NS['p']
        part = self.base / 'layout.xml'
        part.write_text(f'<p:sldLayout xmlns:p="{namespace}"><p:cSld><p:spTree>'
                        '<p:nvGrpSpPr><p:cNvPr id="1"/></p:nvGrpSpPr>'
                        '</p:spTree></p:cSld></p:sldLayout>', encoding='utf-8')
        group = ET.fromstring(f'<p:grpSp xmlns:p="{namespace}">'
                             '<p:nvGrpSpPr><p:cNvPr id="19"/></p:nvGrpSpPr>'
                             '<p:grpSp><p:nvGrpSpPr><p:cNvPr id="20"/></p:nvGrpSpPr>'
                             '<p:sp><p:nvSpPr><p:cNvPr id="23"/></p:nvSpPr></p:sp>'
                             '</p:grpSp></p:grpSp>')
        mapping = _append_shape_to_part(part, group)
        self.assertEqual(mapping, {'19': '2', '20': '3', '23': '4'})
        self.assertEqual([x.get('id') for x in group.iter(f'{{{namespace}}}cNvPr')], ['19', '20', '23'])
        self.assertEqual([x.get('id') for x in ET.parse(part).getroot().iter(f'{{{namespace}}}cNvPr')], ['1', '2', '3', '4'])
        original = part.read_bytes()
        list(group.iter(f'{{{namespace}}}cNvPr'))[-1].set('id', '19')
        with self.assertRaisesRegex(TemplateStructureError, 'duplicate source shape ids'):
            _append_shape_to_part(part, group)
        self.assertEqual(part.read_bytes(), original)

    def test_stale_map_and_wrong_shared_scope_reject(self):
        output, sidecar, binding, _ = self.export_pair()
        other, _, _, _ = self.export_pair(ACCENT.replace('#003591', '#5385C5'), 'other')
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            runtime.inspect_binding(other, sidecar)
        from svg_to_pptx.pptx_package.final_binding import validate_final_binding
        altered = copy.deepcopy(binding)
        altered["bindings"][0]["affected_slides"] = [1]
        with self.assertRaisesRegex(ValueError, "shared slide scope"):
            validate_final_binding(output, altered)
        altered = copy.deepcopy(binding)
        altered["bindings"][0]["target_ids"] = ["999999"]
        with self.assertRaisesRegex(ValueError, "target mismatch"):
            validate_final_binding(output, altered)
        for malformed in ([], {"schema": binding["schema"]},
                          dict(binding, bindings=[{}])):
            with self.assertRaises(ValueError):
                validate_final_binding(output, malformed)

    def test_missing_or_duplicate_final_native_id_rejects(self):
        output, _, binding, _ = self.export_pair()
        from svg_to_pptx.pptx_package.final_binding import package_roster
        part = binding["bindings"][0]["target_part"]
        altered = self.base / "duplicate.pptx"
        with ZipFile(output) as source, ZipFile(altered, 'w') as target:
            for name in source.namelist():
                data = source.read(name)
                if name == part:
                    tree = ET.fromstring(data)
                    identities = list(tree.iter(f'{{{runtime.NS["p"]}}}cNvPr'))
                    identities[-1].set("id", identities[0].get("id"))
                    data = ET.tostring(tree)
                target.writestr(name, data)
        with self.assertRaisesRegex(ValueError, "Duplicate/invalid"):
            package_roster(altered)
        missing = self.base / "missing.pptx"
        with ZipFile(output) as source, ZipFile(missing, 'w') as target:
            for name in source.namelist():
                if name != part:
                    target.writestr(name, source.read(name))
        with self.assertRaisesRegex(ValueError, "Invalid final relationship"):
            package_roster(missing)

    def test_sidecar_failure_and_existing_sidecar_preserve_outputs(self):
        runtime.check_project(self.project, self.tokens)
        output = self.base / "out.pptx"
        sidecar = output.with_name(output.name + '.final-binding.json')
        publish = runtime._publish_candidate

        def fail_binding(candidate, target):
            if target.name == sidecar.name:
                raise OSError('sidecar publication failed')
            return publish(candidate, target)

        with patch.object(runtime, '_publish_candidate', side_effect=fail_binding):
            with self.assertRaisesRegex(OSError, 'sidecar publication failed'):
                runtime.export_project(self.project, output, self.tokens)
        self.assertFalse(output.exists())
        self.assertFalse(sidecar.exists())
        self.assertFalse((self.project / 'validation/ppt-export.json').exists())
        sidecar.write_bytes(b'prior binding')
        with self.assertRaisesRegex(runtime.PptRuntimeError, 'final binding already exists'):
            runtime.export_project(self.project, output, self.tokens)
        self.assertEqual(sidecar.read_bytes(), b'prior binding')
        self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
