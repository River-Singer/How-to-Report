"""Real offline BD writer/relocation tests; synthetic data, no model calls."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]


class DiscoveryStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bd-state-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.package = self.root / "standalone"
        scripts = self.package / "scripts"
        shutil.copytree(PROJECT / "skill-src/shared/scripts", scripts,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (self.package / "SKILL.md").write_text("Synthetic installed-package marker", encoding="utf-8")
        spec = importlib.util.spec_from_file_location("bd_under_test", scripts / "discovery_state.py")
        self.helper = importlib.util.module_from_spec(spec)
        names = ("run_store", "validate_run", "write_boundary", "discovery_graph")
        modules = {n: sys.modules.pop(n, None) for n in names}
        before, bytecode = sys.path[:], sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            spec.loader.exec_module(self.helper)
        finally:
            sys.path[:], sys.dont_write_bytecode = before, bytecode
            for n, old in modules.items():
                sys.modules.pop(n, None)
                if old is not None:
                    sys.modules[n] = old
        self.run = self.root / "run"
        self.helper.init(self.run, "synthetic", "Decide a bounded investigation; no project approval")
        self.source = self.root / "source # 50% 原文.md"
        self.source.write_text("Synthetic: 20 of 100 completed without manual intervention", encoding="utf-8")

    def inspect(self):
        return self.helper.Snapshot(self.run).summary()

    def proposal(self):
        return {"owned_ids": ["bd-context", "finding", "next"],
                "sources": [{"id": "s", "revision": 1, "file": str(self.source)}],
                "nodes": [{"id": "finding", "revision": 1, "kind": "finding", "text": "20/100 observed; other channels unknown",
                           "status": "proposed", "uses": [{"id": "s", "revision": 1}]},
                          {"id": "next", "revision": 1, "kind": "obligation", "text": "Measure rework labor", "uses": [{"id": "finding", "revision": 1}]}],
                "bd": {"context_ref": {"id": "bd-context", "revision": 1},
                       "focus_refs": [{"id": "finding", "revision": 1}], "next_refs": [{"id": "next", "revision": 1}],
                       "change": {"reason": "Observed scoped trial", "changed_refs": [{"id": "finding", "revision": 1}, {"id": "next", "revision": 1}]}}}

    def commit(self, proposal=None, state=None):
        state = state or self.inspect()
        p = self.root / "proposal.json"
        p.write_text(json.dumps(proposal or self.proposal()), encoding="utf-8")
        return self.helper.commit(self.run, p, state["run_record_sha256"], state["inputs_sha256"])

    def read(self):
        return json.loads((self.run / "run.json").read_text(encoding="utf-8"))

    def bytes(self):
        return {p.relative_to(self.run).as_posix(): p.read_bytes() for p in self.run.rglob("*") if p.is_file()}

    def test_commit_preserves_history_source_bytes_and_non_bd_nodes(self):
        run = self.read()
        sem = self.run / run["semantic_ref"]
        value = json.loads(sem.read_text(encoding="utf-8"))
        value["nodes"].append({"id": "page", "revision": 1, "kind": "page_plan", "text": "Unrelated authored page"})
        sem.write_text(json.dumps(value), encoding="utf-8")
        before = self.bytes()
        result = self.commit()
        current = self.read()
        self.assertTrue(result["committed"])
        self.assertEqual(result["bd"]["checkpoint"], 2)
        self.assertEqual((self.run / current["sources"][0]["ref"]).read_bytes(), self.source.read_bytes())
        nodes = json.loads((self.run / current["semantic_ref"]).read_text(encoding="utf-8"))["nodes"]
        self.assertIn(value["nodes"][-1], nodes)
        for name, raw in before.items():
            if name not in {"run.json", "discovery.md", "discovery.mmd", "discovery.svg", "discovery.html", "discovery-ledger.md", "discovery-ledger.html"}:
                self.assertEqual((self.run / name).read_bytes(), raw)
        self.assertEqual((self.run / Path(current["semantic_ref"]).parent / "previous-run.json").read_bytes(), before["run.json"])
        self.assertEqual(current["checks"], [])

    def test_explicit_null_bd_is_rejected_by_real_validator_and_writer_clis(self):
        state = self.inspect()
        semantic = self.run / self.read()["semantic_ref"]
        value = json.loads(semantic.read_text(encoding="utf-8"))
        value["bd"] = None
        semantic.write_text(json.dumps(value), encoding="utf-8")
        proposal = self.root / "proposal.json"
        proposal.write_text(json.dumps(self.proposal()), encoding="utf-8")
        before = self.bytes()
        scripts = self.package / "scripts"
        commands = [
            [str(scripts / "validate_run.py"), str(self.run)],
            [str(scripts / "discovery_state.py"), "inspect", str(self.run)],
            [str(scripts / "discovery_state.py"), "commit", str(self.run),
             "--proposal", str(proposal), "--expect-run-sha256", state["run_record_sha256"],
             "--expect-inputs-sha256", state["inputs_sha256"]],
        ]
        for command in commands:
            with self.subTest(command=command[:2]):
                result = subprocess.run([sys.executable, "-B", "-I"] + command,
                                        cwd=self.root, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("semantic.bd", result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stdout + result.stderr)
                self.assertEqual(self.bytes(), before)
        self.assertFalse((self.run / ".report-versions.lock").exists())

    def test_init_from_commission_file_preserves_exact_bytes_and_portability(self):
        original = b"\xef\xbb\xbf" + "向站长交代登记变化。\r\n调查本月业务口径。".encode("utf-8")
        self.source.write_bytes(original)
        new = self.root / "mandate-run"
        self.helper.init(new, "mandate-test", context_file=self.source)
        self.source.unlink()
        portable = self.root / "portable"
        self.helper.export(new, portable)
        for directory in (new, portable):
            snapshot = self.helper.Snapshot(directory)
            context = snapshot.semantic["nodes"][0]
            source, = snapshot.run["sources"]
            self.assertEqual(context["text"], original.decode("utf-8-sig"))
            self.assertEqual(context["uses"], [{"id": source["id"], "revision": source["revision"]}])
            self.assertEqual((directory / source["ref"]).read_bytes(), original)
            self.assertEqual(source["content_hash"], self.helper.sha(original))

    def test_invalid_commission_does_not_leave_a_partial_run(self):
        new = self.root / "invalid"
        for raw in (b"  \r\n", b"\xff\xfe\x00", b"A\x00B"):
            self.source.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.helper.init(new, "mandate-test", context_file=self.source)
            self.assertFalse(new.exists())
        self.source.write_text("Source", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.helper.init(new, "mandate-test", "Another context", context_file=self.source)
        with patch.object(self.helper, "exclusive", side_effect=OSError("simulated write failure")):
            with self.assertRaises(OSError):
                self.helper.init(new, "mandate-test", context_file=self.source)
        self.assertFalse(new.exists())

    def test_absent_bd_remains_legacy_readable(self):
        semantic = self.run / self.read()["semantic_ref"]
        value = json.loads(semantic.read_text(encoding="utf-8"))
        del value["bd"]
        semantic.write_text(json.dumps(value), encoding="utf-8")
        before = self.bytes()
        self.assertTrue(self.inspect()["valid"])
        self.assertIsNone(self.inspect()["bd"])
        command = [sys.executable, "-B", "-I", str(self.package / "scripts/validate_run.py"), str(self.run)]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        self.assertEqual(self.bytes(), before)

    def test_stale_run_and_source_rejected(self):
        state = self.inspect()
        self.commit()
        with self.assertRaisesRegex(ValueError, "stale"):
            self.commit(state=state)
        state = self.inspect()
        run = self.read()
        (self.run / run["sources"][0]["ref"]).write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid Run"):
            self.commit(state=state)

    def test_semantic_change_without_run_change_rejected(self):
        state = self.inspect()
        path = self.run / self.read()["semantic_ref"]
        raw = json.loads(path.read_text(encoding="utf-8"));raw["nodes"][0]["text"] += " changed"
        path.write_text(json.dumps(raw), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.commit(state=state)

    def test_shared_writer_lock_is_never_removed_on_conflict(self):
        lock = self.run / ".report-versions.lock"
        lock.write_bytes(b"other report_versions writer")
        with self.assertRaises(FileExistsError):
            self.commit()
        self.assertEqual(lock.read_bytes(), b"other report_versions writer")

    def test_prepublication_failure_keeps_old_pointer_and_orphan_is_not_current(self):
        before = self.read()
        with patch.object(self.helper.os, "replace", side_effect=OSError("simulated replace failure")):
            with self.assertRaisesRegex(ValueError, "no state commit"):
                self.commit()
        self.assertEqual(self.read(), before)
        self.assertEqual(self.inspect()["bd"]["checkpoint"], 1)
        self.assertGreater(len(list((self.run / "checkpoints").iterdir())), 1)
        self.assertFalse((self.run / ".report-versions.lock").exists())
        self.assertEqual(self.commit()["bd"]["checkpoint"], 2)

    def test_partial_snapshot_failure_and_retry(self):
        original = self.helper.exclusive
        def fail(path, data):
            if path.name == "manifest.json":
                raise OSError("simulated checkpoint failure")
            return original(path, data)
        with patch.object(self.helper, "exclusive", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "no state commit"):
                self.commit()
        self.assertEqual(self.inspect()["bd"]["checkpoint"], 1)
        self.assertTrue(self.commit()["committed"])

    def test_postpublication_view_failure_does_not_rollback(self):
        with patch.object(self.helper, "write_view", side_effect=OSError("view failure")):
            result = self.commit()
        self.assertTrue(result["committed"])
        self.assertIn("view_pending", result)
        self.assertEqual(self.inspect()["bd"]["checkpoint"], 2)
        self.helper.write_view(self.run)
        self.assertIn(self.read()["semantic_ref"], (self.run / "discovery.md").read_text(encoding="utf-8"))

    def test_reject_non_bd_takeover_or_rewrite_and_bad_frontier(self):
        for mutate in (lambda p: p["nodes"][0].update(id="bd-context",revision=1),
                       lambda p: p["bd"].update(next_refs=[{"id":"finding","revision":1}]),
                       lambda p: p["nodes"][0].update(status="verified")):
            before = self.bytes(); proposal = self.proposal(); mutate(proposal)
            with self.assertRaises(ValueError):
                self.commit(proposal)
            self.assertEqual(self.bytes(), before)

    def test_existing_selection_conflict_is_rejected(self):
        run = self.read()
        run["version_state"] = {"version":"0.1","selections":[{"decision_id":"d","target":{"id":"bd-context","revision":1},"reason":"explicit"}],"acceptances":[]}
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        p = self.proposal()
        p["nodes"].append({"id":"bd-context","revision":2,"kind":"context","text":"Changed decision"})
        p["bd"]["context_ref"]={"id":"bd-context","revision":2}
        p["bd"]["change"]["changed_refs"].append({"id":"bd-context","revision":2})
        with self.assertRaisesRegex(ValueError,"conflicts"):
            self.commit(p)

    def test_explicit_selection_and_bd_frontier_commit_together(self):
        run = self.read()
        run["version_state"] = {"version":"0.1","selections":[{"decision_id":"d","target":{"id":"bd-context","revision":1},"reason":"explicit"}],"acceptances":[]}
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        p = self.proposal()
        p["nodes"].append({"id":"bd-context","revision":2,"kind":"context","text":"Changed decision"})
        p["bd"]["context_ref"]={"id":"bd-context","revision":2}
        p["bd"]["change"]["changed_refs"].append({"id":"bd-context","revision":2})
        p["selections"]=[{"id":"bd-context","revision":2}]
        result=self.commit(p)
        self.assertTrue(result["valid"])
        state=self.read()["version_state"]
        self.assertEqual(len(state["selections"]),2)
        self.assertEqual(state["selections"][-1]["target"],p["selections"][0])
        self.assertEqual(state["acceptances"],[])

    def test_observed_source_race_refuses_before_publication(self):
        before=self.bytes()
        original=self.helper.validate_candidate
        def race(directory, files):
            result=original(directory, files)
            self.source.write_bytes(b"changed during preparation")
            return result
        with patch.object(self.helper,"validate_candidate",side_effect=race):
            with self.assertRaisesRegex(ValueError,"observed file changed"):
                self.commit()
        self.assertEqual(self.bytes(),before)

    def test_export_preserves_text_refs_check_details_and_manifest(self):
        run=self.read()
        sempath=self.run/run["semantic_ref"]
        sem=json.loads(sempath.read_text(encoding="utf-8"))
        sem["nodes"][0].pop("text");sem["nodes"][0]["text_ref"]="context-body.md"
        (self.run/"context-body.md").write_bytes(b"synthetic scoped context")
        (self.run/"check.md").write_bytes(b"synthetic explicitly unassessed check")
        run["checks"].append({"id":"check","target":{"id":"bd-context","revision":1},"status":"not_assessable","detail_ref":"check.md"})
        sempath.write_text(json.dumps(sem),encoding="utf-8")
        (self.run/"run.json").write_text(json.dumps(run),encoding="utf-8")
        out=self.root/"handoff"
        self.helper.export(self.run,out)
        for rel in ["context-body.md","check.md","checkpoints/0001/manifest.json"]:
            self.assertEqual((out/rel).read_bytes(),(self.run/rel).read_bytes())
        self.helper.Snapshot(out)
        (self.run/"check.md").unlink()
        with self.assertRaises(ValueError):self.helper.export(self.run,self.root/"missing")
        self.assertFalse((self.root/"missing").exists())

    def test_export_checks_checkpoint_manifest_dependencies_too(self):
        manifest=self.run/"checkpoints/0001/manifest.json"
        data=json.loads(manifest.read_text(encoding="utf-8"))
        data["notes_ref"]="historical.md"
        manifest.write_text(json.dumps(data),encoding="utf-8")
        out=self.root/"handoff"
        with self.assertRaisesRegex(ValueError,"invalid candidate"):
            self.helper.export(self.run,out)
        self.assertFalse(out.exists())
        (self.run/"historical.md").write_bytes(b"history referenced by frozen manifest")
        result=self.helper.export(self.run,out)
        self.assertTrue(result["self_contained"])
        self.assertEqual((out/"historical.md").read_bytes(),(self.run/"historical.md").read_bytes())

    def test_external_local_reference_blocks_incomplete_handoff(self):
        external=self.root/"external.txt";external.write_bytes(b"outside Run")
        run=self.read();run["sources"].append({"id":"external","revision":1,"ref":str(external)})
        (self.run/"run.json").write_text(json.dumps(run),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"external local reference"):
            self.helper.export(self.run,self.root/"handoff")
        self.assertFalse((self.root/"handoff").exists())

    def test_managed_descendant_package_marker_rejected_before_lock(self):
        checkpoint = self.run / "checkpoints"
        (checkpoint / "SKILL.md").write_text("nested package",encoding="utf-8")
        before=self.bytes()
        with self.assertRaises(ValueError): self.commit()
        self.assertEqual(self.bytes(),before)

    def test_registered_view_is_not_overwritten(self):
        run=self.read();run["notes_ref"]="discovery.md"
        (self.run / "run.json").write_text(json.dumps(run),encoding="utf-8")
        before=(self.run / "discovery.md").read_bytes()
        with self.assertRaisesRegex(ValueError,"registered"):
            self.helper.write_view(self.run)
        self.assertEqual(before,(self.run / "discovery.md").read_bytes())

    def test_export_contains_actual_evidence_and_survives_moving(self):
        self.commit()
        target=self.root / "handoff"
        result=self.helper.export(self.run,target)
        self.assertTrue(result["self_contained"])
        before=self.inspect()
        # Original Run is removed only inside this known temporary test root.
        self.assertTrue(self.run.resolve().is_relative_to(self.root))
        shutil.rmtree(self.run)
        copy=self.helper.Snapshot(target).summary()
        self.assertEqual(copy["run_record_sha256"],before["run_record_sha256"])
        self.assertEqual(copy["inputs_sha256"],before["inputs_sha256"])
        with self.assertRaises(ValueError):self.helper.export(target,target)

    def test_remote_export_is_explicitly_incomplete(self):
        run=self.read();run["sources"].append({"id":"remote","revision":1,"ref":"https://example.invalid/not-fetched"})
        (self.run / "run.json").write_text(json.dumps(run),encoding="utf-8")
        result=self.helper.export(self.run,self.root / "handoff")
        self.assertFalse(result["self_contained"])
        self.assertEqual(len(result["unfetched_locators"]),1)

    def test_remote_export_accepts_case_insensitive_schemes(self):
        locator = "HTTPS://example.invalid/not-fetched"
        run = self.read()
        run["sources"].append({"id": "remote", "revision": 1, "ref": locator})
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        output = self.root / "handoff"
        result = self.helper.export(self.run, output)
        manifest = json.loads((output / "handoff-manifest.json").read_text(encoding="utf-8"))
        for record in (result, manifest):
            self.assertFalse(record["self_contained"])
            self.assertEqual(record["unfetched_locators"], [locator])
        self.assertTrue(self.helper.Snapshot(output).summary()["valid"])

    def test_remote_export_covers_carried_checkpoint_manifest(self):
        checkpoint = self.run / "checkpoints/0001/manifest.json"
        frozen = json.loads(checkpoint.read_text(encoding="utf-8"))
        locators = ["https://example.invalid/historical", "PAGE://historical-input"]
        frozen["sources"] = [{"id": "remote-" + str(i), "revision": 1, "ref": ref}
                             for i, ref in enumerate(locators)]
        checkpoint.write_text(json.dumps(frozen), encoding="utf-8")
        self.assertEqual(self.read()["sources"], [])
        output = self.root / "handoff"
        result = self.helper.export(self.run, output)
        manifest = json.loads((output / "handoff-manifest.json").read_text(encoding="utf-8"))
        for record in (result, manifest):
            self.assertFalse(record["self_contained"])
            self.assertEqual(record["unfetched_locators"], locators)
        self.assertEqual((output / "checkpoints/0001/manifest.json").read_bytes(), checkpoint.read_bytes())
        self.assertTrue(self.helper.Snapshot(output).summary()["valid"])

    def test_init_refuses_installed_or_existing_and_inspect_is_readonly(self):
        before=self.bytes()
        self.inspect();self.assertEqual(self.bytes(),before)
        for dest in [self.run,self.package / "new"]:
            with self.assertRaises(ValueError):self.helper.init(dest,"r","context")

    def test_real_cli_relocated_under_isolated_python(self):
        cwd=self.root / "unrelated";cwd.mkdir()
        command=[sys.executable,"-I",str(self.package / "scripts/discovery_state.py")]
        new=self.root / "cli-run"
        created=subprocess.run(command+["init",str(new),"--run-id","cli","--context","Synthetic investigation"],cwd=cwd,capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(created.returncode,0,created.stderr)
        inspected=subprocess.run(command+["inspect",str(new)],cwd=cwd,capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(inspected.returncode,0,inspected.stderr)
        self.assertEqual(json.loads(inspected.stdout)["bd"]["checkpoint"],1)
        self.assertFalse(list(self.package.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
