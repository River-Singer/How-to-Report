"""Regression checks for the actual preflight/compose cross-layer path."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import test_presentation_architecture_integration as fixture
import test_presentation_wireframe_integration as wireframe_fixture
import test_presentation_tables as table_fixture
from presentation_document import validate_document
from presentation_preflight import preflight_document
from presentation_visual_assets import VisualAssetSnapshot
from presentation_wireframes import compose_wireframe_document, definitions, lower_source
from presentation_registration import lock_document
from presentation_compiler import build_project
from report_ppt import fingerprint
from report_ppt import load_template
from presentation_tables import measure_table
import presentation_compiler as compiler
import hashlib


class ArchitectureReleaseChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="release-cross-layer-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "figure.svg").write_bytes(fixture.RAW)

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def request(self):
        request = json.loads((fixture.OWN / "assets/design-system/examples/wireframes.json").read_text(encoding="utf-8"))
        request["pages"] = request["pages"][:1]
        return request

    def test_calendar_axis_bytes_are_bound_to_registration(self):
        identity = compiler._compiler_identity()
        name = "presentation_table_axis.py"
        self.assertEqual(identity[name], hashlib.sha256((fixture.OWN / "scripts" / name).read_bytes()).hexdigest())
        author, _ = compose_wireframe_document(self.request(), asset_root=self.root)
        locked = lock_document(author)
        before = self.files()
        changed = {**identity, name: "0" * 64}
        with patch.object(compiler, "_compiler_identity", return_value=changed), self.assertRaisesRegex(ValueError, "dependenc|identity|registration"):
            build_project(locked, self.root / "stale-axis", asset_root=self.root, geometry_policy="computed")
        self.assertEqual(self.files(), before)
        self.assertFalse((self.root / "stale-axis").exists())

    def test_visual_preflight_and_wireframe_compose_share_real_asset_snapshot(self):
        data = fixture.author()
        original = self.files()
        checked = preflight_document(data, asset_root=self.root)
        self.assertTrue(checked["valid"], checked["pages"])
        self.assertEqual(self.files(), original)
        request = self.request()
        request["assets"] = deepcopy(data["assets"])
        request["pages"][0]["bindings"]["left"] = {
            "id": "bound-image", "aspect_ratio": 2,
            "element": {"type": "image", "asset_ref": "illustration"}}
        author, report = compose_wireframe_document(request, asset_root=self.root)
        self.assertTrue(report["preflight"]["valid"])
        self.assertEqual(self.files(), original)
        receipt = build_project(lock_document(author), self.root / "build", asset_root=self.root,
                                geometry_policy="computed")
        self.assertEqual(receipt["visual_assets"]["items"][0]["uses"],
                         [{"asset_id": "illustration", "page_id": "page-1", "node_id": "bound-image"}])

    def test_visual_preflight_invalid_and_changed_sources_publish_nothing(self):
        data = fixture.author()
        original = self.files()
        bad = deepcopy(data)
        bad["assets"]["visual"]["items"][0]["sha256"] = "0" * 64
        report = preflight_document(bad, asset_root=self.root)
        self.assertFalse(report["valid"])
        self.assertIn("SHA-256", report["pages"][0]["error"])
        self.assertEqual(self.files(), original)
        image = VisualAssetSnapshot.image
        def change_after_read(snapshot, *args):
            prepared = image(snapshot, *args)
            (self.root / "figure.svg").write_bytes(fixture.RAW + b"\n")
            return prepared
        with patch.object(VisualAssetSnapshot, "image", change_after_read):
            with self.assertRaisesRegex(ValueError, "changed during build"):
                preflight_document(data, asset_root=self.root)
        self.assertEqual(set(self.files()), set(original))
        self.assertEqual(data, fixture.author())

    def test_wireframe_interior_annotations_are_validated(self):
        request = self.request()
        source = {"mode": "builtin", "definition": definitions()[request["pages"][0]["wireframe"]],
                  "bindings": request["pages"][0]["bindings"]}
        source["definition_sha256"] = fingerprint(source["definition"])
        binding = source["bindings"]["left"]
        binding["aspect_ratio"] = 2
        binding["element"] = {"type": "component", "component": "topology", "layout": "arch",
            "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "interior": {"id": "inside", "type": "column", "children": [
                {"id": "inside-text", "type": "leaf", "element": {"type": "text", "text": "Body"}}]}}
        page, _ = lower_source(source, "p")
        page["wireframe_source"] = source
        author = {"schema_version": "0.1", "project_id": "interior-ref", "revision": 1,
                  "brief": {}, "sources": [], "facts": {}, "pages": [page]}
        validate_document(author)
        for field, value in (("source_ref", {"id": "missing", "revision": 1}),
                             ("relation_ref", "missing"),
                             ("content_ref", {"source_ref": {"id": "missing", "revision": 1},
                                              "target_ref": {"id": "claim", "revision": 1}})):
            bad = deepcopy(author)
            interior = bad["pages"][0]["wireframe_source"]["bindings"]["left"]["element"]["interior"]
            interior["children"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_document(bad)

    def test_preflight_checks_wireframe_exact_adopted_closure(self):
        # Reuse a real minimal Run fixture; no second mock source index.
        fixture_case = wireframe_fixture.WireframeIntegrationTests()
        fixture_case.setUp()
        self.addCleanup(fixture_case.doCleanups)
        fixture_case.run_source()
        author = fixture_case.author()
        self.assertTrue(preflight_document(author, source_root=fixture_case.root)["valid"])
        source = author["pages"][0]["wireframe_source"]
        source["bindings"]["left"]["content_ref"]["target_ref"]["id"] = "outside"
        with self.assertRaisesRegex(ValueError, "outside the adopted semantic closure"):
            preflight_document(author, source_root=fixture_case.root)

    def test_table_plain_text_expression_is_closed_and_faithful(self):
        tokens = load_template()[2]
        bad_values = [{"text": "A", "parts": ["B"]},
                      {"text": "Condition", "style": {"color": "none"}},
                      {"parts": ["A"], "unexpected": True},
                      [{"text": "A", "color": "red"}], [float("nan")]]
        for value in bad_values:
            item = table_fixture.item()
            item["rows"][0][0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                measure_table(item, {}, tokens, 1200)
        item = table_fixture.item()
        item["rows"][0][0] = {"parts": [" A\r\n", {"ref": "detail"}, {"text": " B "}]}
        measured = measure_table(item, {"detail": "Exact"}, tokens, 1200)
        self.assertEqual(measured["metrics"]["cells"][3]["text"], " A\nExact B ")

    def test_table_native_padding_matches_measured_declaration(self):
        fixture_case = table_fixture.TableTests()
        fixture_case.tokens = load_template()[2]
        item = table_fixture.item()
        item["font_size"] = 20
        item["rows"][0][1] = "First\nSecond"
        item["rows"][1][1] = "Single line"
        lowered, _ = fixture_case.computed(item)
        out, _, _ = fixture_case.export(lowered, self.root)
        with ZipFile(out) as archive:
            slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
        ns = table_fixture.ppt_runtime.NS
        table = slide.find(".//a:tbl", ns)
        report = lowered["metadata"]["table_report"]
        for cell in report["cells"]:
            native = table.findall("a:tr", ns)[cell["row"]].findall("a:tc", ns)[cell["column"]]
            props = native.find("a:tcPr", ns)
            for margin in ("marL", "marR", "marT", "marB"):
                self.assertEqual(int(props.get(margin)), round(report["padding"] * 9525))
            self.assertGreaterEqual(cell["frame"][3] + 1e-6,
                                    cell["native_minimum_text_height"] + report["padding"] * 2)


if __name__ == "__main__":
    unittest.main()
