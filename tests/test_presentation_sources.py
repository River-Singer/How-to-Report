"""Exact cognition/local material bindings and byte-stable author compilation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / "skill-src/how-to-report"
sys.path.insert(0, str(PROJECT / "skill-src/shared/scripts"))
sys.path.insert(0, str(OWN / "scripts"))
from presentation_sources import SourceSnapshot, run_identity
from presentation_document import validate_document
from presentation_compiler import build_project
from ppt_runtime import _fingerprint


def author():
    return {"schema_version": "0.1", "project_id": "source-fixture", "revision": 1,
            "brief": {}, "sources": [], "facts": {}, "pages": [{"id": "page", "kind": "layout",
            "layout_version": "0.1", "layout": {"id": "root", "type": "column", "padding": 60,
            "children": [{"id": "title", "type": "leaf", "element": {"type": "text", "text": "Synthetic source fixture"}}]}}]}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.material = self.root / "source.txt"
        self.material.write_bytes(b"observed material")
        self.value = author()
        self.value["sources"] = [{"id": "source", "revision": 1, "binding": {"kind": "local", "ref": "source.txt", "sha256": hashlib.sha256(self.material.read_bytes()).hexdigest()}}]

    def run_source(self, *, selected=False):
        run = {"contract_version": "0.1", "run_id": "run-one", "mode": "analyze-first", "work_status": "in_progress",
               "sources": [{"id": "s", "revision": 1, "ref": "source.txt"}], "artifacts": [], "checks": [], "semantic_ref": "semantic.json"}
        semantic = {"contract_version": "0.1", "run_id": "run-one", "nodes": [{"id": "claim", "revision": 1, "kind": "claim", "text": "Synthetic finding", "uses": [{"id": "s", "revision": 1}]}]}
        refs = [{"id": "claim", "revision": 1}]
        if selected:
            run["version_state"] = {"version": "0.1", "acceptances": [], "selections": [
                {"decision_id": name, "target": {"id": name, "revision": 1}, "reason": "fixture"} for name in ("s", "claim")]}
        write(self.root / "run.json", run)
        write(self.root / "semantic.json", semantic)
        selection = "current" if selected else "frozen"
        identity, _ = run_identity(self.root / "run.json", refs, selection)
        self.value["sources"][0]["binding"] = {"kind": "run", "ref": "run.json", "run_id": "run-one", "refs": refs, "selection": selection, "sha256": identity["sha256"]}
        return run, semantic

    def test_local_snapshot_is_portable_and_enters_export_fingerprint(self):
        target = self.root / "built"
        result = build_project(self.value, target, source_root=self.root, geometry_policy="computed")
        receipt = result["source_bindings"]
        self.assertEqual(receipt["verified"], 1)
        manifest = json.loads((target / receipt["ref"]).read_bytes())
        entry = manifest["bindings"][0]["files"][0]
        self.assertEqual((target / entry["ref"]).read_bytes(), self.material.read_bytes())
        before = _fingerprint(target)
        (target / entry["ref"]).write_bytes(b"tampered")
        self.assertNotEqual(before, _fingerprint(target))

    def test_expected_hash_root_and_fact_revision_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "source_root"):
            SourceSnapshot(self.value)
        self.material.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            SourceSnapshot(self.value, self.root)
        self.value["facts"] = {"fact": {"value": 1, "source_ref": {"id": "source", "revision": 2}}}
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            validate_document(self.value)

    def test_source_change_during_compile_refuses_publication(self):
        original = SourceSnapshot.write
        def change(snapshot, output):
            original(snapshot, output)
            self.material.write_bytes(b"changed during compilation")
        with patch.object(SourceSnapshot, "write", change), self.assertRaisesRegex(ValueError, "changed during"):
            build_project(self.value, self.root / "rejected", source_root=self.root, geometry_policy="computed")
        self.assertFalse((self.root / "rejected").exists())

    def test_frozen_run_exact_closure_and_unrelated_append(self):
        run, semantic = self.run_source()
        first = SourceSnapshot(self.value, self.root)
        self.assertEqual(first.bindings[0]["currentness"], "not_assessed")
        run["artifacts"].append({"id": "unrelated", "revision": 1, "ref": "source.txt"})
        write(self.root / "run.json", run)
        second = SourceSnapshot(self.value, self.root)
        self.assertEqual(first.bindings[0]["closure_sha256"], second.bindings[0]["closure_sha256"])
        self.assertNotEqual(first.bindings[0]["run_record_sha256"], second.bindings[0]["run_record_sha256"])
        semantic["nodes"][0]["text"] = "changed cognition"
        write(self.root / "semantic.json", semantic)
        with self.assertRaisesRegex(ValueError, "closure SHA-256 mismatch"):
            SourceSnapshot(self.value, self.root)

    def test_snapshot_omits_unadopted_historical_payloads_but_keeps_used_artifact(self):
        run, semantic = self.run_source()
        original_identity = self.value["sources"][0]["binding"]["sha256"]
        old_deck = self.root / "old-deck.pptx"
        old_bundle = self.root / "old-evidence.zip"
        old_deck.write_bytes(b"unadopted historical presentation\n" * 65536)
        old_bundle.write_bytes(b"unadopted nested historical evidence\n" * 65536)
        run["artifacts"].extend([
            {"id": "old-deck", "revision": 1, "ref": old_deck.name},
            {"id": "old-evidence", "revision": 1, "ref": old_bundle.name}])
        write(self.root / "run.json", run)
        snapshot = SourceSnapshot(self.value, self.root)
        binding = snapshot.bindings[0]
        names = {Path(f["origin"]).name for f in binding["files"]}
        self.assertEqual(names, {"run.json", "semantic.json", "source.txt"})
        self.assertFalse(binding["run_restore_supported"])
        self.assertEqual(binding["omitted_observed_file_count"], 2)
        self.assertEqual(binding["closure_sha256"], original_identity)
        self.assertIn(old_bundle.resolve(), snapshot.observed)
        self.assertLess(sum(map(len, snapshot.payloads.values())), 4096)
        snapshot.write(self.root / "project")
        self.assertEqual(sum(p.stat().st_size for p in (self.root / "project/inputs/sources").rglob("*.bin")),
                         sum(map(len, snapshot.payloads.values())))

        semantic["nodes"][0]["uses"].append({"id": "old-deck", "revision": 1})
        write(self.root / "semantic.json", semantic)
        expected, _ = run_identity(self.root / "run.json", [{"id": "claim", "revision": 1}], "frozen")
        self.value["sources"][0]["binding"]["sha256"] = expected["sha256"]
        adopted = SourceSnapshot(self.value, self.root)
        files = {Path(item["origin"]).name: item for item in adopted.bindings[0]["files"]}
        self.assertIn(old_deck.name, files)
        self.assertNotIn(old_bundle.name, files)
        self.assertEqual(adopted.payloads[files[old_deck.name]["ref"]], old_deck.read_bytes())

    def test_snapshot_keeps_context_counterevidence_and_dispositions_via_resolved_locators(self):
        run, semantic = self.run_source()
        detail = self.root / "details"
        detail.mkdir()
        payloads = {"context.txt": "explicit decision scope", "positive.txt": "synthetic supporting check",
                    "negative.txt": "synthetic conflicting check", "disposition.txt": "synthetic recorded disposition",
                    "counter finding.txt": "synthetic adopted counterfinding", "progress.txt": "ordinary progress only"}
        for name, text in payloads.items():
            (detail / name).write_text(text, encoding="utf-8")
        run["sources"].append({"id": "context", "revision": 1, "ref": "details/context.txt"})
        run["decision_context"] = {"version": "0.1", "target": {"id": "context", "revision": 1}, "decision_id": "scope", "reason": "fixture"}
        run["notes_ref"] = "details/progress.txt"
        node = semantic["nodes"][0]
        node.update(status="verified", verification_refs=["positive"], verification_dispositions=[{
            "check_id": "negative", "disposition": "withdrawn", "reason": "synthetic recorded withdrawal", "detail_ref": "details/disposition.txt"}])
        node["uses"].append({"id": "counter", "revision": 1})
        semantic["nodes"].append({"id": "counter", "revision": 1, "kind": "finding", "text_ref": "details/counter%20finding.txt#finding"})
        run["checks"] = [{"id": name, "target": {"id": "claim", "revision": 1}, "status": status,
                          "method": "synthetic test", "scope": "protocol", "detail_ref": f"details/{name}.txt"}
                         for name, status in (("positive", "pass"), ("negative", "fail"))]
        write(self.root / "run.json", run)
        write(self.root / "semantic.json", semantic)
        expected, _ = run_identity(self.root / "run.json", [{"id": "claim", "revision": 1}], "frozen")
        self.value["sources"][0]["binding"]["sha256"] = expected["sha256"]
        snapshot = SourceSnapshot(self.value, self.root)
        binding = snapshot.bindings[0]
        files = {Path(item["origin"]).name: item for item in binding["files"]}
        for name in payloads.keys() - {"progress.txt"}:
            self.assertEqual(snapshot.payloads[files[name]["ref"]], (detail / name).read_bytes())
        self.assertNotIn("progress.txt", files)
        self.assertIn((detail / "progress.txt").resolve(), snapshot.observed)
        self.assertEqual(binding["closure_sha256"], expected["sha256"])

    def test_omitted_observed_file_change_still_blocks_publication(self):
        run, _ = self.run_source()
        old = self.root / "unadopted.zip"
        old.write_bytes(b"previous evidence")
        run["artifacts"].append({"id": "history", "revision": 1, "ref": old.name})
        write(self.root / "run.json", run)
        original = SourceSnapshot.write
        def change(snapshot, output):
            names = {Path(item["origin"]).name for item in snapshot.bindings[0]["files"]}
            self.assertNotIn(old.name, names)
            original(snapshot, output)
            old.write_bytes(b"changed unadopted evidence after capture")
        with patch.object(SourceSnapshot, "write", change), self.assertRaisesRegex(ValueError, "changed during"):
            build_project(self.value, self.root / "not-published", source_root=self.root, geometry_policy="computed")
        self.assertFalse((self.root / "not-published").exists())

    def test_task_metadata_is_persisted_when_task_is_adopted(self):
        run, _ = self.run_source()
        run["tasks_ref"] = "tasks.json"
        tasks = {"contract_version": "0.1", "run_id": "run-one", "tasks": [{
            "id": "t", "revision": 1, "objective": "synthetic verification", "completion": "recorded",
            "status": "completed", "input_refs": [{"id": "claim", "revision": 1}], "prerequisites": [], "result_refs": []}]}
        write(self.root / "tasks.json", tasks)
        write(self.root / "run.json", run)
        unadopted = SourceSnapshot(self.value, self.root)
        self.assertNotIn("tasks.json", {Path(f["origin"]).name for f in unadopted.bindings[0]["files"]})
        refs = [{"id": "t", "revision": 1}]
        expected, _ = run_identity(self.root / "run.json", refs, "frozen")
        self.value["sources"][0]["binding"].update(refs=refs, sha256=expected["sha256"])
        adopted = SourceSnapshot(self.value, self.root)
        files = {Path(f["origin"]).name: f for f in adopted.bindings[0]["files"]}
        self.assertEqual(set(files), {"run.json", "semantic.json", "tasks.json", "source.txt"})
        self.assertEqual(adopted.payloads[files["tasks.json"]["ref"]], (self.root / "tasks.json").read_bytes())
        self.assertEqual(adopted.payloads[files["source.txt"]["ref"]], self.material.read_bytes())

    def test_current_selection_and_stale_cognition(self):
        run, semantic = self.run_source(selected=True)
        self.assertEqual(SourceSnapshot(self.value, self.root).bindings[0]["currentness"], "current")
        semantic["nodes"][0]["status"] = "stale"
        write(self.root / "semantic.json", semantic)
        with self.assertRaisesRegex(ValueError, "not current"):
            SourceSnapshot(self.value, self.root)

    def test_wrong_run_exact_ref_unselected_and_unfetched(self):
        self.run_source()
        binding = self.value["sources"][0]["binding"]
        binding["run_id"] = "different"
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            SourceSnapshot(self.value, self.root)
        binding["run_id"] = "run-one"
        binding["refs"][0]["revision"] = 2
        with self.assertRaisesRegex(ValueError, "exact reference"):
            SourceSnapshot(self.value, self.root)
        binding["refs"][0]["revision"] = 1
        binding["selection"] = "current"
        with self.assertRaisesRegex(ValueError, "explicit Run selections"):
            SourceSnapshot(self.value, self.root)
        run, _ = self.run_source()
        run["sources"][0]["ref"] = "https://example.com/unfetched"
        write(self.root / "run.json", run)
        with self.assertRaisesRegex(ValueError, "unfetched"):
            SourceSnapshot(self.value, self.root)

    def test_normal_cli_uses_author_root_independently_of_image_assets(self):
        path = self.root / "author.json"
        write(path, self.value)
        result = subprocess.run([sys.executable, str(OWN / "scripts/report_engine.py"), "build", "--input", str(path),
                                 "--output", str(self.root / "cli"), "--assets", str(self.root / "elsewhere")], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(json.loads(result.stdout)["page_count"], 1)

    def test_legacy_declaration_stays_unverified(self):
        self.value["sources"] = [{"id": "old", "ref": "unavailable"}]
        snapshot = SourceSnapshot(self.value)
        self.assertEqual(snapshot.receipt["unverified"], 1)
        self.assertEqual(snapshot.receipt["verified"], 0)

    def test_frozen_handoff_manifest_and_cli_identity(self):
        self.run_source()
        manifest = {"version": "0.1", "run_id": "run-one", "run_sha256": hashlib.sha256((self.root / "run.json").read_bytes()).hexdigest(),
                    "files": {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in ("run.json", "semantic.json", "source.txt")}}
        write(self.root / "handoff-manifest.json", manifest)
        result = subprocess.run([sys.executable, str(OWN / "scripts/report_engine.py"), "source-identity", "--run", str(self.root),
                                 "--ref", "claim@1", "--selection", "frozen"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(json.loads(result.stdout)["sha256"], self.value["sources"][0]["binding"]["sha256"])
        manifest["files"]["semantic.json"] = "0" * 64
        write(self.root / "handoff-manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "handoff file SHA-256"):
            SourceSnapshot(self.value, self.root)

    def test_symlink_local_and_run_material_are_refused(self):
        link = self.root / "linked.txt"
        try:
            link.symlink_to(self.material)
        except OSError as exc:
            self.skipTest(f"OS does not permit symlink creation: {exc}")
        self.value["sources"][0]["binding"]["ref"] = link.name
        with self.assertRaisesRegex(ValueError, "link/reparse"):
            SourceSnapshot(self.value, self.root)
        run, _ = self.run_source()
        run["sources"][0]["ref"] = link.name
        write(self.root / "run.json", run)
        with self.assertRaisesRegex(ValueError, "link/reparse"):
            SourceSnapshot(self.value, self.root)


if __name__ == "__main__":
    unittest.main()
