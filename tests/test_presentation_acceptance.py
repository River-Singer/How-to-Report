"""Real compile/export provenance and synthetic typed-evidence contract probes.

Synthetic PNG/Office declarations exercise validation only, not Office execution.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))
from presentation_compiler import build_project
import presentation_controller as control
from presentation_acceptance import validate_provenance
from presentation_host_evidence import validate_host_evidence, P, A
import ppt_runtime
from PIL import Image


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def author():
    return {"schema_version": "0.1", "project_id": "acceptance-fixture", "revision": 1,
            "brief": {}, "sources": [], "facts": {}, "pages": [
                {"id": "first", "kind": "layout", "layout_version": "0.1", "job": "Technical fixture",
                 "layout": {"id": "body", "type": "column", "padding": 40, "children": [
                     {"id": "heading", "type": "leaf", "element": {"type": "text", "text": "Fixture"}}]}}]}


class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = tempfile.TemporaryDirectory(prefix="htr-acceptance-base-")
        cls.base = Path(cls.suite.name)
        cls.doc = author()
        build_project(cls.doc, cls.base / "compiled", geometry_policy="computed")
        ppt_runtime.check_project(cls.base / "compiled", cls.base / "compiled/tokens.json")
        ppt_runtime.export_project(cls.base / "compiled", cls.base / "deck.pptx", cls.base / "compiled/tokens.json")

    @classmethod
    def tearDownClass(cls):
        cls.suite.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="htr-acceptance-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(self.base, self.root, dirs_exist_ok=True)
        self.project = self.root / "compiled"
        self.artifact = self.root / "deck.pptx"
        self.state = control.new_control_state(self.doc, validation_policy="production-v1", now=100)
        self.state = control.bind_artifact(self.state, self.artifact, project_dir=self.project)
        self.detail = self.root / "review.md"
        self.detail.write_text("Synthetic review declaration for contract tests only.", encoding="utf-8")

    def host_record(self, kind="target_render"):
        collector = self.root / "collector.ps1"
        collector.write_text("# synthetic test collector", encoding="utf-8")
        image = self.root / "page.png"
        Image.new("RGB", (160, 90), "white").save(image)
        return {"schema": "htr-host-evidence/0.1", "kind": kind, "policy": "production-v1",
                "artifact_sha256": digest(self.artifact), "project_id": self.state["project_id"],
                "document_revision": self.state["document_revision"], "document_hash": self.state["document_hash"],
                "host": {"name": "Microsoft PowerPoint", "version": "test", "build": "test",
                         "platform": "synthetic", "fonts": "unknown"},
                "collector": {"path": "collector.ps1", "sha256": digest(collector)},
                "saved_state": "disk", "source_unchanged": True, "source_sha256_after": digest(self.artifact),
                "requested_pages": [1], "succeeded_pages": [1], "failed_pages": [], "not_run_pages": [],
                "renders": [{"page": 1, "path": "page.png", "sha256": digest(image), "width": 160, "height": 90}]}

    def edit_record(self):
        record = self.host_record("editability")
        saved = self.root / "saved-copy.pptx"
        part = self.state["artifact"]["provenance"]["pages"][0]["part"]
        with ZipFile(self.artifact) as source, ZipFile(saved, "w") as target:
            for item in source.infolist():
                raw = source.read(item.filename)
                if item.filename == part:
                    tree = ET.fromstring(raw)
                    shape = next(s for s in tree.iter(f"{{{P}}}sp") if s.find(f"{{{P}}}txBody") is not None)
                    native_id = shape.find(f"{{{P}}}nvSpPr/{{{P}}}cNvPr").get("id")
                    text = shape.find(f".//{{{A}}}t")
                    before = text.text
                    text.text = "Changed fixture"
                    raw = ET.tostring(tree, encoding="utf-8")
                target.writestr(item, raw)
        record["operation"] = {"page": 1, "part": part, "native_id": native_id, "property": "text",
                               "before": before, "after": "Changed fixture"}
        record["saved_copy"] = {"path": "saved-copy.pptx", "sha256": digest(saved)}
        record["reopened"] = {"closed_before_reopen": True, "artifact_sha256": digest(saved),
                              "part": part, "native_id": native_id, "text": "Changed fixture"}
        return record

    def test_actual_export_tuple_and_legacy_upgrade(self):
        self.assertEqual(self.state["artifact"]["provenance"]["pages"][0]["author_page_id"], "first")
        self.assertFalse(control.evaluate_release(self.state, now=101)["production_ready"])
        legacy = control.new_control_state(self.doc, required_checks=["build"], now=100)
        legacy = control.bind_artifact(legacy, self.artifact)
        legacy = control.record_check(legacy, "build", "pass", str(self.detail), method="synthetic", scope="test")
        self.assertEqual(control.evaluate_release(legacy, now=101)["status"], "ready")
        self.assertFalse(control.evaluate_release(legacy, now=101)["production_ready"])
        upgraded = control.upgrade_policy(legacy)
        self.assertEqual(upgraded["budget"], legacy["budget"])
        self.assertEqual(upgraded["checks"], legacy["checks"])
        self.assertEqual(upgraded["artifact_history"], [legacy["artifact"]])
        self.assertNotEqual(control.evaluate_release(upgraded, now=101)["status"], "ready")
        upgraded = control.bind_artifact(upgraded, self.artifact, project_dir=self.project)
        self.assertEqual(control.evaluate_release(upgraded, now=101)["check_ids"], [])
        with self.assertRaisesRegex(ValueError, "requires all"):
            control.new_control_state(self.doc, required_checks=["build"], validation_policy="production-v1")

    def test_wrong_author_and_fake_or_changed_pptx_reject(self):
        other = deepcopy(self.doc)
        other["revision"] = 2
        state = control.new_control_state(other, validation_policy="production-v1")
        with self.assertRaisesRegex(ValueError, "author identity"):
            control.bind_artifact(state, self.artifact, project_dir=self.project)
        with self.assertRaisesRegex(ValueError, "project_dir"):
            control.bind_artifact(state, self.artifact)
        self.artifact.write_bytes(b"fake pptx")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            control.bind_artifact(self.state, self.artifact, project_dir=self.project)
        self.assertEqual(control.evaluate_release(self.state, now=101)["status"], "failed")

    def test_legacy_replay_cannot_acquire_new_production_scope(self):
        project = self.root / "legacy-project"
        build_project(self.doc, project, geometry_policy="legacy-replay")
        ppt_runtime.check_project(project, project / "tokens.json")
        output = self.root / "legacy.pptx"
        ppt_runtime.export_project(project, output, project / "tokens.json")
        with self.assertRaisesRegex(ValueError, "requires computed"):
            control.bind_artifact(self.state, output, project_dir=project)

    def test_changed_compile_source_and_map_reject(self):
        for path in (self.project / "engine-receipt.json", self.project / "inputs/presentation.project.json",
                     self.root / "deck.pptx.final-binding.json", self.project / "validation/ppt-export.json"):
            with self.subTest(path=path.name):
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                self.assertEqual(control.evaluate_release(self.state, now=101)["status"], "failed")
                path.write_bytes(raw)

    def test_provenance_rechecks_observed_bytes(self):
        from presentation_acceptance import EvidenceFiles
        original = EvidenceFiles.finish
        def changed(files):
            path = self.project / "object-map.json"
            path.write_bytes(path.read_bytes() + b" ")
            return original(files)
        with patch.object(EvidenceFiles, "finish", changed):
            with self.assertRaisesRegex(ValueError, "observed file changed"):
                validate_provenance(self.state, self.artifact, self.project)

    def test_typed_render_rejects_wrong_host_coverage_and_placeholder(self):
        path = self.root / "render.json"
        record = self.host_record()
        for mutate in (lambda r: r["host"].update(name="LibreOffice"),
                       lambda r: r.update(succeeded_pages=[]),
                       lambda r: r.update(kind="visual_review"),
                       lambda r: r.update(document_revision=True),
                       lambda r: r["renders"][0].update(width=161),
                       lambda r: r.update(artifact_sha256="0" * 64)):
            bad = deepcopy(record)
            mutate(bad)
            write_json(path, bad)
            with self.assertRaises(ValueError):
                validate_host_evidence(self.state, path, "target_render")
        (self.root / "page.png").write_bytes(b"placeholder")
        record["renders"][0]["sha256"] = digest(self.root / "page.png")
        write_json(path, record)
        with self.assertRaisesRegex(ValueError, "decodable image"):
            validate_host_evidence(self.state, path, "target_render")

    def test_bare_text_cannot_record_a_production_host_pass(self):
        with self.assertRaises(ValueError):
            control.record_check(self.state, "target_render", "pass", str(self.detail),
                                 method="claimed render", scope="all slides")

    def test_declared_capture_attachments_are_bound_and_rechecked(self):
        record = self.host_record()
        path = self.root / "render.json"
        for name in ("wrapper", "observation"):
            attachment = self.root / (name + ".txt")
            attachment.write_text("synthetic capture attachment", encoding="utf-8")
            record[name] = {"path": attachment.name, "sha256": digest(attachment)}
        write_json(path, record)
        state = control.record_check(self.state, "target_render", "pass", str(path),
                                     method="synthetic", scope="fixture")
        for name in ("wrapper", "observation"):
            attachment = self.root / record[name]["path"]
            raw = attachment.read_bytes()
            attachment.write_bytes(b"replaced capture evidence")
            with self.assertRaisesRegex(ValueError, name + " bytes changed"):
                validate_host_evidence(self.state, path, "target_render")
            self.assertTrue(any("evidence unavailable: target_render" in reason
                                for reason in control.evaluate_release(state, now=101)["reasons"]))
            attachment.write_bytes(raw)

    def test_controller_fingerprint_preserves_unresolved_path_for_guard(self):
        from presentation_acceptance import EvidenceFiles
        link_path = self.root / "linked-detail.json"
        # OS-independent rejection probe: the guard must see the original path,
        # not the resolved regular target. Actual link tests may require privilege.
        original = EvidenceFiles.path
        def reject_link(files, value, base=None):
            if Path(value) == link_path:
                raise ValueError("link/reparse input")
            return original(files, value, base)
        with patch.object(EvidenceFiles, "path", reject_link):
            with self.assertRaisesRegex(ValueError, "link/reparse"):
                control.record_check(self.state, "build", "pass", str(link_path),
                                     method="synthetic", scope="fixture")

    def test_typed_current_checks_and_changed_images(self):
        state = self.state
        for kind in control.DEFAULT_CHECKS:
            detail = self.detail
            if kind in {"target_render", "editability"}:
                detail = self.root / (kind + ".json")
                write_json(detail, self.edit_record() if kind == "editability" else self.host_record())
            state = control.record_check(state, kind, "pass", str(detail), method="synthetic contract probe", scope="fixture")
        self.assertTrue(control.evaluate_release(state, now=101)["production_ready"])
        (self.root / "page.png").write_bytes(b"changed")
        self.assertFalse(control.evaluate_release(state, now=101)["production_ready"])

    def test_edit_evidence_saved_object_must_match(self):
        path = self.root / "edit.json"
        record = self.edit_record()
        write_json(path, record)
        summary = validate_host_evidence(self.state, path, "editability")
        self.assertEqual(summary["scope"], "isolated-native-text-edit-save-reopen")
        for field, value in (("text", "not saved"), ("closed_before_reopen", False), ("native_id", "99999")):
            bad = deepcopy(record)
            bad["reopened"][field] = value
            write_json(path, bad)
            with self.assertRaises(ValueError):
                validate_host_evidence(self.state, path, "editability")


if __name__ == "__main__":
    unittest.main()
