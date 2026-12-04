"""WF integration observes actual geometry without certifying historical sources."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(OWN / "scripts"), str(PROJECT / "skill-src/shared/scripts")]
from report_ppt import read_json
from presentation_wireframes import compose_wireframe_document
from presentation_registration import lock_document
from presentation_document import validate_document
from presentation_compiler import build_project, _compiler_identity
from presentation_sources import run_identity


class WireframeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="wireframe-integration-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.request = read_json(OWN / "assets/design-system/examples/wireframes.json")
        self.request["pages"] = self.request["pages"][:1]

    def author(self):
        return compose_wireframe_document(self.request, asset_root=self.root)[0]

    def build(self, author, name="build"):
        output = self.root / name
        return build_project(author, output, source_root=self.root, geometry_policy="computed"), output

    def test_annotated_figure_preserves_template_and_native_paint_order(self):
        from presentation_wireframes import wireframe_catalog
        from ppt_runtime import check_project, export_project, NS
        self.request = wireframe_catalog("wireframe.annotated-figure")["example"]
        locked = lock_document(self.author())
        receipt, output = self.build(locked)
        projection = receipt["pages"][0]["wireframe"]
        self.assertEqual(projection["reading_order"][:3], ["batch-heading", "batch-reading", "batch-mix"])
        nodes = read_json(output / receipt["pages"][0]["layout"]["report_ref"])["report"]["nodes"]
        plot = next(n for n in nodes if n["type"] == "overlay")
        self.assertEqual(plot["paint_order"], ["batch-mix", "batch-reading"])
        self.assertEqual(projection["paint_scopes"], [{"node_id": plot["node_id"], "child_order": plot["child_order"],
                                                      "paint_order": plot["paint_order"]}])
        self.assertEqual(projection, read_json(output / "object-map.json")["pages"][0]["wireframe"])
        center = lambda rect: [rect[0]+rect[2]/2, rect[1]+rect[3]/2]
        frames = projection["slot_frames"]
        for val, target in zip(center(frames["figure"]["frame"]), center(frames["annotation"]["frame"])):
            self.assertAlmostEqual(val, target, places=4)
        self.assertEqual(receipt["asset_usage"]["template_designs"], {"design.parallel/columns-2": 1})
        self.assertEqual(receipt["asset_usage"]["native_charts"], {"doughnut": 1})
        svg = ET.parse(output / receipt["pages"][0]["svg"])
        swatches = [n.get("fill") for n in svg.getroot().iter() if n.get("id", "").endswith("--accent-rule")]
        ring = next(n for n in svg.getroot().iter() if n.get("id") == "batch-mix")
        sectors = [p.get("fill") for p in ring.iter() if p.tag.rsplit("}", 1)[-1] == "path"]
        self.assertEqual(len(set(swatches)), 2)
        self.assertEqual(sectors, swatches)
        target = self.root / "export.pptx"
        check_project(output, output / "tokens.json")
        export_project(output, target, output / "tokens.json")
        with ZipFile(target) as z:
            slide = ET.fromstring(z.read("ppt/slides/slide1.xml"))
        shapes = list(slide.find(".//p:spTree", NS))
        chart_index, = [i for i, child in enumerate(shapes) if child.tag == "{"+NS["p"]+"}graphicFrame"]
        label_index, = [i for i, child in enumerate(shapes)
                        if "".join(t.text or "" for t in child.findall(".//a:t", NS)) == "40 / 50"]
        self.assertLess(chart_index, label_index)
        del self.request["pages"][0]["bindings"]["annotation"]
        sparse = lock_document(self.author())
        plot = sparse["pages"][0]["layout"]["children"][1]["children"][0]
        self.assertEqual(plot["paint_order"], ["batch-mix"])

    def test_registered_mapping_and_frames_are_actual_saved_layout(self):
        self.request["pages"][0]["bindings"].pop("scope")
        author = lock_document(self.author())
        receipt, output = self.build(author)
        page = receipt["pages"][0]
        projection = page["wireframe"]
        self.assertTrue(projection["source_match"])
        self.assertEqual(projection["registration_mode"], "registered")
        self.assertEqual(projection["mapping_status"], "observed_layout")
        self.assertEqual(projection["omitted_slots"], ["scope"])
        self.assertEqual(projection["omitted_relationship_ids"], ["scope-for-groups"])
        report_path = output / page["layout"]["report_ref"]
        solved = read_json(report_path)["report"]
        self.assertEqual(solved["wireframe"], projection)
        nodes = {node["node_id"]: node for node in solved["nodes"]}
        for slot, actual in projection["slot_frames"].items():
            self.assertEqual(actual["frame"], nodes[projection["slots"][slot]]["frame"])
        self.assertEqual(hashlib.sha256(report_path.read_bytes()).hexdigest(), page["layout"]["report_sha256"])
        self.assertEqual(read_json(output / "object-map.json")["pages"][0]["wireframe"], projection)
        helper = OWN / "scripts/presentation_wireframes.py"
        self.assertEqual(receipt["compiler_files"][helper.name], hashlib.sha256(helper.read_bytes()).hexdigest())

    def test_custom_retained_source_is_not_reported_as_current_mapping(self):
        author = self.author()
        author["pages"][0]["layout"]["children"][1]["children"][0]["element"]["text"] = "A legitimately changed custom statement."
        original = deepcopy(author)
        # A detached custom tree can keep a historical builtin definition.
        with patch("presentation_wireframes.definitions", return_value={}):
            receipt, output = self.build(author)
        self.assertEqual(original, author)
        projection = receipt["pages"][0]["wireframe"]
        self.assertFalse(projection["source_match"])
        self.assertEqual(projection["registration_mode"], "custom")
        self.assertEqual(projection["mapping_status"], "not_applied_to_custom_layout")
        for field in ("slots", "slot_frames", "reading_order", "relationships"):
            self.assertNotIn(field, projection)
        self.assertEqual(receipt["production_inputs"][0]["mode"], "custom")
        self.assertIn("legitimately", (output / receipt["pages"][0]["svg"]).read_text(encoding="utf-8"))

    def test_retained_source_is_bounded_and_references_do_not_hide_in_it(self):
        author = self.author()
        # Mutate frozen source only; the displayed layout stays valid.
        changes = [
            ("source_ref", {"id": "missing", "revision": 1}),
            ("source_ref", {"id": "known", "revision": True}),
            ("source_ref", "missing#paragraph"),
            ("relation_ref", "missing-relation"),
            ("content_ref", {"source_ref": {"id": "known", "revision": 1}, "target_ref": {"id": "claim", "revision": 1}}),
        ]
        author["sources"] = [{"id": "known", "revision": 1}]
        for field, value in changes:
            bad = deepcopy(author)
            bad["pages"][0]["wireframe_source"]["bindings"]["left"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError): validate_document(bad)
        for value in (None, [], {}, {"mode": "forged"}):
            bad = deepcopy(author); bad["pages"][0]["wireframe_source"] = value
            with self.subTest(source=value), self.assertRaises(ValueError): validate_document(bad)
        bad = deepcopy(author)
        bad["pages"][0]["wireframe_source"]["bindings"]["left"]["element"]["text"] = {"ref": "unknown-fact"}
        with self.assertRaisesRegex(ValueError, "unknown fact"):
            validate_document(bad)
        bad = deepcopy(author)
        block = bad["pages"][0]["wireframe_source"]["bindings"]["left"]
        block["source_ref"] = {"id": "known", "revision": 1}
        block["element"]["source_ref"] = {"id": "known", "revision": 2}
        with self.assertRaisesRegex(ValueError, "conflicting source_ref"):
            validate_document(bad)

    def run_source(self):
        (self.root / "material.txt").write_bytes(b"synthetic input")
        run = {"contract_version": "0.1", "run_id": "wf-source", "mode": "analyze-first", "work_status": "in_progress",
               "sources": [{"id": "s", "revision": 1, "ref": "material.txt"}], "artifacts": [], "checks": [], "semantic_ref": "semantic.json"}
        semantic = {"contract_version": "0.1", "run_id": "wf-source", "nodes": [
            {"id": "claim", "revision": 1, "kind": "hypothesis", "text": "An explicitly limited hypothesis.", "uses": [{"id": "s", "revision": 1}]},
            {"id": "outside", "revision": 1, "kind": "hypothesis", "text": "Unadopted text."}]}
        for name, value in (("run.json", run), ("semantic.json", semantic)):
            (self.root / name).write_text(json.dumps(value), encoding="utf-8")
        refs = [{"id": "claim", "revision": 1}]
        identity, _ = run_identity(self.root / "run.json", refs, "frozen")
        self.request["sources"] = [{"id": "adopted", "revision": 1, "binding": {"kind": "run", "ref": "run.json",
            "run_id": "wf-source", "refs": refs, "selection": "frozen", "sha256": identity["sha256"]}}]
        use = {"source_ref": {"id": "adopted", "revision": 1}, "target_ref": refs[0]}
        self.request["pages"][0]["bindings"]["left"].update(content_ref=use, source_ref=use["source_ref"])
        self.request["pages"][0]["bindings"]["left"]["element"]["text"] = semantic["nodes"][0]["text"]
        return use

    def test_frozen_content_ref_consumes_adopted_snapshot_and_qm(self):
        use = self.run_source()
        self.request["pages"][0]["design_brief"] = {"version": "0.1", "audience_move": "Recognize the limit", "messages": [{
            "node_id": "page-1-left", "claim_kind": "hypothesis", "semantic_ref": use, "wording": "verbatim", "preserve_node_ids": ["page-1-scope"]}]}
        author = self.author()
        receipt, _ = self.build(lock_document(author))
        self.assertIn("message_objects", receipt["pages"][0])
        self.assertEqual(receipt["pages"][0]["wireframe"]["mapping_status"], "observed_layout")
        # Source-only annotations must not bypass closure validation when detached
        # from the current custom layout and omitted from the QM selection.
        bad = deepcopy(author)
        bad["pages"][0]["wireframe_source"]["bindings"]["left"]["content_ref"]["target_ref"] = {"id": "outside", "revision": 1}
        with self.assertRaisesRegex(ValueError, "adopted semantic closure"):
            self.build(bad, "bad")
        self.assertFalse((self.root / "bad").exists())

    def test_missing_solver_mapping_is_refused_and_helper_change_invalidates_lock(self):
        import presentation_layout
        import presentation_compiler
        author = lock_document(self.author())
        original = presentation_layout.lower_layout_page
        def missing(*args, **kwargs):
            scene, report = original(*args, **kwargs)
            report["nodes"] = [n for n in report["nodes"] if n["node_id"] != "page-1-left"]
            return scene, report
        with patch.object(presentation_layout, "lower_layout_page", missing), self.assertRaisesRegex(ValueError, "missing from actual"):
            self.build(author, "missing")
        self.assertFalse((self.root / "missing").exists())
        changed = _compiler_identity(); changed["presentation_wireframes.py"] = "f" * 64
        with patch.object(presentation_compiler, "_compiler_identity", return_value=changed), self.assertRaisesRegex(ValueError, "identity changed"):
            self.build(author, "stale")
        self.assertFalse((self.root / "stale").exists())


if __name__ == "__main__": unittest.main()
