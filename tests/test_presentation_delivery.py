"""Real compile/export/Run transport, plus explicit mocked acceptance gate tests.

No Office/model invocation. Mocked production-ready tests isolate Run acceptance;
they are not evidence that host/visual/business reviews occurred.
"""
from copy import deepcopy
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OWN = ROOT / "skill-src/how-to-report"
sys.path.insert(0, str(ROOT / "skill-src/shared/scripts"))
sys.path.insert(0, str(OWN / "scripts"))
import presentation_delivery as delivery
from presentation_sources import run_identity
from presentation_compiler import build_project
import presentation_controller as control
import ppt_runtime
import report_versions
from run_store import sha


def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def frozen_zip(members):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    return output.getvalue()


class FrozenBundleTests(unittest.TestCase):
    def bundle(self, *, member="files/000000.bin", size=1, declarations=b"{}", manifest_raw=None):
        manifest = {"schema": "htr-delivery-evidence/0.1", "files": [
            {"ref": member, "origin": "C:/frozen/source", "bytes": size, "sha256": sha(b"x")}],
            "declarations_sha256": sha(declarations)}
        return frozen_zip({"manifest.json": manifest_raw or json.dumps(manifest).encode("utf-8"),
                           "declarations.json": declarations, member: b"x"})

    def test_frozen_archive_rejects_non_indexed_paths_and_boolean_lengths(self):
        for member in ("files/..", "files/../source", "files//source", "files\\source", "files/000001.bin"):
            with self.subTest(member=member), self.assertRaises(ValueError):
                delivery.inspect_bundle(self.bundle(member=member))
        with self.assertRaises(ValueError):
            delivery.inspect_bundle(self.bundle(size=True))

    def test_frozen_json_rejects_duplicate_keys_non_finite_and_non_object(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"[]"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                delivery.inspect_bundle(self.bundle(declarations=raw))
        with self.assertRaises(ValueError):
            delivery.inspect_bundle(self.bundle(manifest_raw=b'{"schema":"invalid","schema":"htr-delivery-evidence/0.1","files":[]}'))

    def test_bad_or_incomplete_zip_has_normal_validation_error(self):
        for raw in (b"not a ZIP", frozen_zip({"manifest.json": b"{}"})):
            with self.subTest(raw=raw[:10]), self.assertRaises(ValueError):
                delivery.inspect_bundle(raw)


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="delivery-base-")
        cls.base = Path(cls.temp.name)
        run = cls.base / "run"
        run.mkdir()
        (run / "material.txt").write_bytes(b"synthetic measured source")
        record = {"contract_version": "0.1", "run_id": "serial-fixture", "mode": "create", "work_status": "in_progress",
                  "sources": [{"id": "material", "revision": 1, "ref": "material.txt"}], "artifacts": [], "checks": [],
                  "semantic_ref": "semantic.json", "version_state": {"version": "0.1", "acceptances": [], "selections": [
                      {"decision_id": name + "-one", "target": {"id": name, "revision": 1}, "reason": "synthetic selection"}
                      for name in ("material", "finding")]}}
        write(run / "run.json", record)
        write(run / "semantic.json", {"contract_version": "0.1", "run_id": "serial-fixture", "nodes": [{
            "id": "finding", "revision": 1, "kind": "claim", "text": "Synthetic finding", "uses": [{"id": "material", "revision": 1}]}]})
        refs = [{"id": "finding", "revision": 1}]
        identity, _ = run_identity(run / "run.json", refs, "current")
        cls.author = {"schema_version": "0.1", "project_id": "serial-fixture", "revision": 1, "brief": {},
            "sources": [{"id": "cognition", "revision": 1, "binding": {"kind": "run", "ref": "run/run.json", "run_id": "serial-fixture",
                "refs": refs, "selection": "current", "sha256": identity["sha256"]}}], "facts": {}, "pages": [{
                "id": "page", "kind": "layout", "layout_version": "0.1", "layout": {"id": "root", "type": "column", "padding": 40,
                "children": [{"id": "heading", "type": "leaf", "element": {"type": "text", "text": "Synthetic serial handoff"}}]}}]}
        write(cls.base / "author.json", cls.author)
        build_project(cls.base / "author.json", cls.base / "compiled", geometry_policy="computed")
        ppt_runtime.check_project(cls.base / "compiled", cls.base / "compiled/tokens.json")
        ppt_runtime.export_project(cls.base / "compiled", cls.base / "deck.pptx", cls.base / "compiled/tokens.json")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="delivery-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(self.base, self.root, dirs_exist_ok=True)
        self.run = self.root / "run"
        controller = control.new_control_state(self.author, validation_policy="production-v1")
        controller = control.bind_artifact(controller, self.root / "deck.pptx", project_dir=self.root / "compiled")
        write(self.root / "controller.json", controller)
        self.plan = self.root / "handoff/plan.json"

    def prepare(self):
        return delivery.prepare(self.plan.parent, operation_id="serial-test", run_directory=self.run, author_path=self.root / "author.json",
            controller_path=self.root / "controller.json", author_target={"id": "author", "revision": 1},
            evidence_target={"id": "technical", "revision": 1}, deck_target={"id": "deck", "revision": 1},
            uses=[{"id": "finding", "revision": 1}], reason="synthetic deterministic transport")

    def step(self, action="register", **kwargs):
        status = delivery.recover(self.plan)
        return delivery.step(self.plan, expected_plan_sha256=status["plan_sha256"], expected_run_sha256=status["run_record_sha256"], action=action, **kwargs)

    def test_actual_chain_registers_three_exact_objects_without_checks(self):
        self.prepare()
        for role in delivery.ROLES:
            result = self.step()
            self.assertEqual(result["role"], role)
            self.assertTrue(result["committed"])
        record = json.loads((self.run / "run.json").read_bytes())
        self.assertEqual(len(record["artifacts"]), 3)
        self.assertEqual(record["checks"], [])
        self.assertEqual(record["version_state"]["acceptances"], [])
        deck = record["artifacts"][-1]
        self.assertEqual(deck["content_hash"], sha((self.root / "deck.pptx").read_bytes()))
        self.assertEqual(deck["uses"], [{"id": "author", "revision": 1}, {"id": "technical", "revision": 1}])
        self.assertFalse(self.step(role="deck")["committed"])

    def test_recovery_after_committed_step_but_receipt_failure(self):
        self.prepare()
        original = delivery.exclusive
        receipt = self.root / "step.json"
        def fail(path, raw):
            if path.name == receipt.name:
                raise OSError("injected receipt write failure")
            return original(path, raw)
        with patch.object(delivery, "exclusive", fail), self.assertRaisesRegex(ValueError, "was committed"):
            self.step(receipt_path=receipt)
        status = delivery.recover(self.plan)
        self.assertEqual(status["next_registration"], "evidence")
        self.assertEqual(self.step()["role"], "evidence")
        self.assertEqual(len(json.loads((self.run / "run.json").read_bytes())["artifacts"]), 2)

    def test_changed_material_inside_writer_refuses_pointer_commit_and_releases_lock(self):
        self.prepare()
        before = (self.run / "run.json").read_bytes()
        original = report_versions.exclusive
        def race(path, raw):
            result = original(path, raw)
            if path.name.startswith(".run-"):
                (self.run / "material.txt").write_bytes(b"changed at commit window")
            return result
        with patch.object(report_versions, "exclusive", race), self.assertRaises(ValueError):
            self.step()
        self.assertEqual((self.run / "run.json").read_bytes(), before)
        self.assertFalse((self.run / ".report-versions.lock").exists())
        self.assertTrue(list((self.run / "versions/files").iterdir()))  # retained orphan, no rollback fiction

    def test_writer_precondition_failure_precedes_snapshot_side_effects(self):
        raw = (self.run / "run.json").read_bytes()
        def refuse(view):
            raise ValueError("injected read-only guard failure")
        with self.assertRaisesRegex(ValueError, "no state commit"):
            report_versions.mutate(self.run, sha(raw), "register", reason="guard test", kind="artifact",
                identity="guarded", revision=1, file=self.root / "author.json", uses=[("finding", 1)], precondition=refuse)
        self.assertEqual((self.run / "run.json").read_bytes(), raw)
        self.assertFalse((self.run / "versions").exists())
        self.assertFalse((self.run / ".report-versions.lock").exists())

    def test_local_source_mapping_checks_bytes_without_bd(self):
        author = deepcopy(self.author)
        author["sources"] = [{"id": "local", "revision": 1, "binding": {"kind": "local", "ref": "run/material.txt",
                             "sha256": sha((self.run / "material.txt").read_bytes())}}]
        view = delivery._view(self.run)
        write(self.root / "local.json", author)
        with self.assertRaises(ValueError):
            delivery._source_closure(author, self.root / "local.json", view, [("material", 1)], {})
        snapshot = delivery._source_closure(author, self.root / "local.json", view, [("material", 1)], {"local": {"id": "material", "revision": 1}})
        self.assertEqual(snapshot.receipt["verified"], 1)
        with self.assertRaisesRegex(ValueError, "existing Run Source"):
            delivery._source_closure(author, self.root / "local.json", delivery._view(self.run), [("finding", 1)], {"local": {"id": "finding", "revision": 1}})

    def test_bundle_freezes_current_check_detail_bytes_and_detects_live_changes(self):
        detail = self.root / "content-review.txt"
        detail.write_text("Synthetic evidence declaration for an engineering test.", encoding="utf-8")
        controller = json.loads((self.root / "controller.json").read_bytes())
        controller = control.record_check(controller, "content_review", "pass", str(detail), method="synthetic protocol fixture", scope="test only")
        write(self.root / "controller.json", controller)
        self.prepare()
        bundle = (self.plan.parent / "evidence.zip").read_bytes()
        manifest = delivery.inspect_bundle(bundle)
        self.assertIn("content_review", manifest["current_check_ids"])
        self.assertTrue(any(Path(f["origin"]).name == detail.name and f["sha256"] == sha(detail.read_bytes()) for f in manifest["files"]))
        detail.write_bytes(b"changed live evidence")
        self.assertEqual(delivery.inspect_bundle(bundle), manifest)  # portable frozen proof still self-consistent
        with self.assertRaisesRegex(ValueError, "technical evidence differs|Check detail changed"):
            delivery.recover(self.plan)

    def test_source_selection_change_blocks_but_unrelated_append_does_not(self):
        self.prepare()
        self.step()
        status = delivery.recover(self.plan)
        report_versions.mutate(self.run, status["run_record_sha256"], "register", kind="artifact", identity="unrelated", revision=1,
                               file=self.root / "author.json", no_dependencies=True, reason="unrelated fixture")
        self.assertEqual(self.step()["role"], "evidence")
        record = json.loads((self.run / "run.json").read_bytes())
        record["version_state"]["selections"] = [s for s in record["version_state"]["selections"] if s["target"]["id"] != "finding"]
        write(self.run / "run.json", record)
        with self.assertRaisesRegex(ValueError, "not current"):
            delivery.recover(self.plan)
        partial = delivery.recorded_progress(self.plan)
        self.assertEqual([s["recorded_state"] for s in partial["steps"]], ["registered", "registered", "absent"])

    def test_plan_tampering_and_conflicting_target_never_overwrite(self):
        self.prepare()
        plan = json.loads(self.plan.read_bytes())
        plan["reason"] = "tampered"
        write(self.plan, plan)
        with self.assertRaisesRegex(ValueError, "plan identity"):
            delivery.recover(self.plan)
        plan["reason"] = "synthetic deterministic transport"
        write(self.plan, plan)
        status = delivery.recover(self.plan)
        report_versions.mutate(self.run, status["run_record_sha256"], "register", kind="artifact", identity="author", revision=1,
            file=self.root / "controller.json", uses=[("finding", 1)], reason="conflicting candidate")
        before = (self.run / "run.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "conflicts"):
            delivery.recover(self.plan)
        self.assertEqual((self.run / "run.json").read_bytes(), before)

    def rewrite_plan(self, plan):
        plan.pop("plan_sha256", None)
        plan["plan_sha256"] = delivery.document_hash(plan)
        write(self.plan, plan)

    def test_rehashed_plan_cannot_redirect_production_objects_or_dependencies(self):
        self.prepare()
        original = json.loads(self.plan.read_bytes())
        unrelated = self.root / "unrelated.txt"
        unrelated.write_bytes(b"unrelated bytes, not the accepted production object")
        mutations = (
            lambda p: p["entries"][0].update(path=str(unrelated), sha256=sha(unrelated.read_bytes())),
            lambda p: p["entries"][2].update(path=str(unrelated), sha256=sha(unrelated.read_bytes())),
            lambda p: p["entries"][1].update(uses=[{"id": "finding", "revision": 1}]),
            lambda p: p["entries"][2].update(uses=[{"id": "finding", "revision": 1}]),
        )
        before = (self.run / "run.json").read_bytes()
        for mutate_plan in mutations:
            with self.subTest(mutation=mutations.index(mutate_plan)):
                candidate = deepcopy(original)
                mutate_plan(candidate)
                self.rewrite_plan(candidate)
                with self.assertRaises(ValueError):
                    delivery.recover(self.plan)
                self.assertEqual((self.run / "run.json").read_bytes(), before)

    def test_rehashed_bundle_cannot_omit_frozen_inputs_or_replace_declarations(self):
        self.prepare()
        plan = json.loads(self.plan.read_bytes())
        evidence = self.plan.parent / "evidence.zip"
        original = evidence.read_bytes()
        for replacement in ("files", "declarations"):
            with self.subTest(replacement=replacement):
                with ZipFile(BytesIO(original)) as archive:
                    members = {name: archive.read(name) for name in archive.namelist()}
                manifest = json.loads(members["manifest.json"])
                if replacement == "files":
                    removed = manifest["files"].pop()
                    members.pop(removed["ref"])
                else:
                    members["declarations.json"] = b'{"version":"0.1","unrelated":true}'
                    manifest["declarations_sha256"] = sha(members["declarations.json"])
                members["manifest.json"] = json.dumps(manifest).encode("utf-8")
                raw = frozen_zip(members)
                self.assertEqual(delivery.inspect_bundle(raw), manifest)  # internally consistent, wrong production closure
                evidence.write_bytes(raw)
                candidate = deepcopy(plan)
                candidate["entries"][1]["sha256"] = sha(raw)
                self.rewrite_plan(candidate)
                with self.assertRaisesRegex(ValueError, "technical evidence differs"):
                    delivery.recover(self.plan)

    def test_accept_requires_production_ready_then_actual_checks(self):
        self.prepare()
        for role in delivery.ROLES:
            self.step()
            self.step("select", role=role)
        with self.assertRaisesRegex(ValueError, "production-ready"):
            self.step("accept", acceptance_id="accepted", check_ids=["business-review"])
        # Only isolate the bridge into real View.evidence; no host pass asserted.
        with patch.object(delivery, "evaluate_release", return_value={"production_ready": True, "scope": "mocked engineering gate"}):
            with self.assertRaises(ValueError):
                self.step("accept", acceptance_id="accepted", check_ids=["business-review"])
            record = json.loads((self.run / "run.json").read_bytes())
            (self.run / "review.txt").write_text("Synthetic deterministic declared check, not real business review.", encoding="utf-8")
            record["checks"].append({"id": "business-review", "target": {"id": "deck", "revision": 1}, "status": "pass",
                "method": "synthetic test", "scope": "Run protocol only", "detail_ref": "review.txt"})
            write(self.run / "run.json", record)
            result = self.step("accept", acceptance_id="accepted", check_ids=["business-review"])
            self.assertTrue(result["committed"])
            self.assertTrue(self.step("accept", acceptance_id="accepted", check_ids=["business-review"])["already_applied"])
            self.assertEqual(len(json.loads((self.run / "run.json").read_bytes())["checks"]), 1)

    def test_controller_and_artifact_changes_are_not_refreshed(self):
        self.prepare()
        controller = self.root / "controller.json"
        original = controller.read_bytes()
        controller.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "Controller changed"):
            delivery.recover(self.plan)
        controller.write_bytes(original)
        (self.root / "deck.pptx").write_bytes(b"not the bound deck")
        with self.assertRaises(ValueError):
            delivery.recover(self.plan)

    def test_real_cli_prepare_recover_and_single_step(self):
        script = OWN / "scripts/presentation_delivery.py"
        command = [sys.executable, str(script), "prepare", "--output", str(self.plan.parent), "--operation-id", "cli-fixture",
                   "--run", str(self.run), "--author", str(self.root / "author.json"), "--controller", str(self.root / "controller.json"),
                   "--author-target", "author@1", "--evidence-target", "technical@1", "--deck-target", "deck@1", "--uses", "finding@1", "--reason", "synthetic CLI"]
        process = subprocess.run(command, capture_output=True)
        self.assertEqual(process.returncode, 0, process.stdout.decode("utf-8") + process.stderr.decode("utf-8"))
        plan = json.loads(process.stdout)
        process = subprocess.run([sys.executable, str(script), "step", str(self.plan), "--action", "register",
            "--expect-plan-sha256", plan["plan_sha256"], "--expect-run-sha256", plan["run_record_sha256"]], capture_output=True)
        self.assertEqual(process.returncode, 0, process.stdout.decode("utf-8") + process.stderr.decode("utf-8"))
        self.assertEqual(json.loads(process.stdout)["next_registration"], "evidence")


if __name__ == "__main__":
    unittest.main()
