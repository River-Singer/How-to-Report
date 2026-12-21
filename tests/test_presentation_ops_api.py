"""Public Python/CLI parity, invalid request isolation and legacy boundaries."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
import presentation_ops as ops
from presentation_ops_common import APPLICATION_ID, SCHEMA, OpsError, digest
import report_engine as engine
from test_presentation_ops_native import SLIDE, fixture, operation, package, unpack


def request(action, **values):
    return {"schema": SCHEMA, "action": action, **values}


def version(receipt):
    return {"project_id": receipt["project_id"], "base_revision": receipt["current_revision"],
            "manifest_hash": receipt["manifest_hash"]}


class OperationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="htr-api-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "副本.pptx"
        self.source.write_bytes(package(fixture()))
        self.project = self.root / "deck.htrops"
        self.file = self.root / "request.json"

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"),
                               *map(str, args)], cwd=self.root, encoding="utf-8",
                              capture_output=True, timeout=45)

    def run_ops(self, *args):
        process = self.cli("ops", *args)
        self.assertEqual(process.stderr, "")
        result = json.loads(process.stdout)
        self.assertEqual(process.returncode, 0 if result["status"] == "OK" else 1, result)
        self.assertEqual(result["schema"], SCHEMA)
        self.assertIs(type(result["committed"]), bool)
        self.assertIs(type(result["retryable"]), bool)
        self.assertIn("action", result)
        self.assertTrue(result["reason"])
        if result["status"] != "OK":
            self.assertTrue(result["stage"])
        return result

    def cli_request(self, value):
        self.file.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8-sig")
        return self.run_ops("--request", self.file.name)

    def test_registry_and_live_catalogs(self):
        payload = request("capabilities")
        cap = engine.execute_operation(payload)
        self.assertEqual(cap, self.cli_request(payload))
        self.assertIsNone(cap["backend_error"])
        self.assertEqual(cap["count"], 8)
        self.assertEqual(set(cap["operations"]), {"capabilities", "native-import", "native-inspect",
                         "object.list", "plan", "apply", "undo", "native-build"})
        self.assertEqual(cap["primitives"]["text.run"]["within"], ["plan", "apply"])
        self.assertEqual(cap["verification"]["powerpoint"], "not_run")
        for name, spec in cap["operations"].items():
            with self.subTest(name=name):
                self.assertTrue(spec["available"])
                self.assertEqual(set(spec["parameters"]), set(spec["required"] + spec["optional"]))
                for key in ("positive", "negative"):
                    self.assertTrue(callable(getattr(self, spec["evidence"][key].split(".")[-1])))
                self.assertEqual(spec["evidence"]["visibility"], "not_measured")
                ops._validate(spec["example"])
                one = engine.execute_operation(request("capabilities", operation=name))
                self.assertEqual(one["operations"], {name: spec})
        cap["operations"]["apply"]["example"]["operations"][0]["text"] = "tamper"
        reloaded = engine.execute_operation(request("capabilities", operation="apply"))
        self.assertEqual(reloaded["operations"]["apply"]["example"]["operations"][0]["text"], "已关闭")
        old = engine.execute(engine.parser().parse_args(["capabilities"]))
        discovered = engine.execute(engine.parser().parse_args(["discover"]))
        self.assertEqual(old["new_author"]["assets"], cap["assets"])
        for key, count in cap["assets"].items():
            self.assertEqual(discovered[key], count, key)
        self.assertIn("2-3", old["new_author"]["auto_layout"])
        self.assertIn("no automatic reflow", old["native_roundtrip"]["scope"])
        self.assertEqual(old["geometry_policy"]["default"], "computed")

    def test_registry_distinguishes_unavailable_unknown_and_missing(self):
        with patch.object(ops, "_backend", side_effect=OpsError(
                "UNSUPPORTED", "backend_unavailable", stage="backend")):
            cap = engine.execute_operation(request("capabilities"))
            self.assertTrue(cap["operations"]["capabilities"]["available"])
            self.assertFalse(cap["operations"]["apply"]["available"])
            self.assertFalse(cap["primitives"]["text.run"]["available"])
        for value, reason in (
            (request("capabilities", operation="shape.move"), "unknown_operation"),
            (request("text.run"), "unknown_action"),
            (request("apply"), "missing_field"),
            (request("capabilities", schema="htr.operations.v2"), "unsupported_schema"),
            (request("native-import", project=str(self.project), input=str(self.source),
                     alias=True), "unknown_field"),
        ):
            with self.subTest(value=value):
                result = engine.execute_operation(value)
                self.assertEqual(result["reason"], reason)
                self.assertEqual(result, self.cli_request(value))
                self.assertFalse(self.project.exists())

    def test_json_and_command_errors_are_receipts(self):
        for args in ((), ("--request",), ("--request", "x", "--bad"), ("--req", "x"),
                     ("--request", "x", "--request", "y")):
            with self.subTest(args=args):
                self.assertEqual(self.run_ops(*args)["reason"], "invalid_arguments")
        self.assertEqual(self.run_ops("--request", "absent.json")["status"], "IO_ERROR")
        for raw in (b"{", b"\xff", b"null", b'{"schema":"a","schema":"b"}',
                    b'{"schema":"htr.operations.v1","action":"\\ud800"}',
                    b'{"schema":"htr.operations.v1","action":"object.list","project":"p","page":NaN}',
                    b'{"schema":"htr.operations.v1","action":"object.list","project":"p","page":1e900}'):
            with self.subTest(raw=raw):
                self.file.write_bytes(raw)
                self.assertEqual(self.run_ops("--request", self.file)["status"], "INVALID_INPUT")

    def test_request_types_and_unknown_nested_fields_never_reach_store(self):
        base = request("apply", operation_id="op", project=str(self.project),
                       project_id="deck", base_revision=1, manifest_hash="1" * 64)
        run = {"op": "text.run", "object_id": "o", "run_id": "r", "expected_text": "a", "text": "b"}
        base["operations"] = [run]
        cases = [
            None, [], {1: 2}, {"schema": SCHEMA, "action": []},
            *[{**base, key: value} for key, value in (
                ("project", ""), ("base_revision", True), ("base_revision", 1.0),
                ("base_revision", 0), ("manifest_hash", "0" * 63), ("plan_hash", True),
                ("operations", []), ("operations", {}), ("requirements", []),
                ("requirements", {"allow_loss": 0}), ("requirements", {"allow_loss": True}),
                ("requirements", {"editable_as": "image"}), ("requirements", {"allow_guess": False}),
                ("protect", [None]), ("protect", [{}]), ("protect", [{"object_id": "o", "page_id": "p"}]),
                ("protect", [{"page_id": "p", "include_dependencies": "false"}]),
                ("protect", [{"object_id": "o", "unlock": True}]), ("return", ["zzz"]),
                ("return", ["checks", "checks"]), ("return", [False]), ("project_id", "\ud800"),
                ("operation_id", " "), ("operation_id", "\x00"), ("operation_id", 1),
            )],
            request("object.list", project="p", page=True), request("object.list", project="p", fields="runs"),
            request("object.list", project="p", fields=["parts"]),
            request("native-inspect", project="p", fields=["runs"]),
        ]
        with patch.object(ops, "_backend", side_effect=AssertionError("invalid request reached backend")):
            for value in cases:
                with self.subTest(value=value):
                    result = engine.execute_operation(value)
                    self.assertIn(result["status"], {"INVALID_INPUT", "UNSUPPORTED"}, result)
                    self.assertFalse(result["committed"])
                    self.assertIn("field", result)
                    json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
            for last in (dict(run), {**run, "extra": 1}, {**run, "text": float("nan")},
                         {**run, "op": "shape.move"}, {"op": "text.run", "object_id": "o"}):
                response = engine.execute_operation({**base, "operations": [run, last]})
                self.assertEqual((response["index"], response["object_id"]), (1, "o"))
                self.assertTrue(response["field"].startswith("operations[1]"))

    def test_two_entry_points_edit_export_and_undo(self):
        before = self.source.read_bytes()
        results = []
        for transport, call in (("py", engine.execute_operation), ("cli", self.cli_request)):
            with self.subTest(transport=transport):
                project = self.root / (transport + ".htrops")
                output = self.root / (transport + ".pptx")
                def send(action, **kwargs):
                    value = request(action, project=str(project), **kwargs)
                    frozen = deepcopy(value)
                    result = call(value)
                    self.assertEqual(value, frozen)
                    self.assertEqual(result["status"], "OK", result)
                    return result
                imported = send("native-import", input=str(self.source))
                base = version(imported)
                inspected = send("native-inspect", fields=["pages"], **base)
                self.assertEqual(inspected["pages"], imported["pages"])
                listing = send("object.list", name="同名", **base)
                self.assertTrue(listing["ambiguous"])
                first, target = listing["objects"]
                self.assertNotEqual(first["object_id"], target["object_id"])
                self.assertEqual((target["page"], target["native_id"]), (2, "2"))
                selected = send("object.list", page_id=target["page_id"], type="sp",
                                object_id=target["object_id"], fields=["runs"], **base)
                self.assertEqual(set(selected["objects"][0]), {"page_id", "object_id", "runs"})
                edit = {**base, "operations": [operation(target)], "protect": [{"page_id": first["page_id"]}],
                        "requirements": {"editable_as": "native_text", "allow_loss": False}}
                stale = request("apply", project=str(project), operation_id="bad", **edit)
                stale["operations"] = [*edit["operations"], {**operation(first), "bad": True}]
                invalid = call(stale)
                self.assertEqual((invalid["index"], invalid["object_id"]), (1, first["object_id"]))
                self.assertEqual(invalid["reason"], "unknown_field")
                plan = send("plan", **edit)
                self.assertFalse(plan["committed"])
                applied = send("apply", operation_id="a", plan_hash=plan["plan_hash"], **edit)
                self.assertTrue(applied["committed"])
                self.assertEqual(applied["changed_parts"], [SLIDE])
                self.assertEqual(applied["changed_ids"], [target["object_id"]])
                exported = send("native-build", output=str(output), **version(applied))
                self.assertEqual(exported["artifact_sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
                self.assertIn("已关闭".encode(), unpack(output.read_bytes())[SLIDE])
                undone = send("undo", operation_id="u", **version(applied))
                self.assertEqual(undone["artifact_sha256"], imported["artifact_sha256"])
                self.assertEqual(undone["current_revision"], 3)
                results.append((invalid["status"], plan["reason"], applied["reason"],
                                applied["part_delta"], exported["reason"], undone["reason"]))
        self.assertEqual(results[0], results[1])
        self.assertEqual(before, self.source.read_bytes())

    def test_failure_paths_preserve_revision(self):
        project = str(self.project)
        create = request("native-import", project=project, input=str(self.source))
        imported = engine.execute_operation(create)
        base = version(imported)
        stale = {**base, "base_revision": 2}
        target, = engine.execute_operation(request(
            "object.list", project=project, page=2, name="同名"))["objects"]
        bad = [{**operation(target), "expected_text": "未核对"}]
        before = self.project.read_bytes()
        for value, reason in (
            (create, "target_exists"),
            (request("native-inspect", project=project, **stale), "revision_changed"),
            (request("object.list", project=project, **stale), "revision_changed"),
            (request("plan", project=project, operations=bad, **base), "expected_text_mismatch"),
            (request("apply", project=project, operations=bad, operation_id="a", **base),
             "expected_text_mismatch"),
            (request("undo", project=project, operation_id="undo", **base), "nothing_to_undo"),
            (request("native-build", project=project, output=str(self.source), **base), "target_exists"),
        ):
            with self.subTest(value=value):
                result = engine.execute_operation(value)
                self.assertEqual(result["reason"], reason, result)
                self.assertEqual(result["status"], "CONFLICT")
                self.assertEqual(result, self.cli_request(value))
                self.assertEqual(before, self.project.read_bytes())

    def test_python_dispatch_freezes_mutable_requests(self):
        value = request("object.list", project="p", fields=["runs"])

        def read(frozen):
            value["fields"].clear()
            self.assertEqual(frozen["fields"], ["runs"])
            return {"reason": "listed", "objects": [], "count": 0}

        with patch.object(ops, "_backend", return_value=read):
            self.assertEqual(engine.execute_operation(value)["status"], "OK")

    def test_old_xml_project_remains_read_only_and_invalidates_changed_selection(self):
        directory = self.root / "legacy"
        old = self.cli("native-import", "--input", self.source.name, "--output", directory)
        self.assertEqual(old.returncode, 0, old.stderr)
        self.source.unlink()
        manifest = directory / "native-project.json"
        before = {p: p.read_bytes() for p in directory.rglob("*") if p.is_file()}
        inspect = self.cli_request(request("native-inspect", project=str(directory), fields=["pages"]))
        self.assertEqual(inspect["status"], "OK", inspect)
        self.assertTrue(inspect["read_only"])
        self.assertEqual(inspect["fidelity_baseline"], "reconstructed_configuration")
        self.assertNotIn("parts", inspect)
        base = version(inspect)
        value = request("object.list", project=str(manifest), page=2, name="同名", **base)
        listing = engine.execute_operation(value)
        self.assertEqual(listing, self.cli_request(value))
        obj, = listing["objects"]
        self.assertFalse(obj["editable"])
        self.assertFalse(obj["runs"][0]["editable"])
        denied = engine.execute_operation(request("apply", project=str(directory), operation_id="x",
                                                  operations=[operation(obj)], **base))
        self.assertEqual(denied["reason"], "legacy_read_only")
        self.assertEqual(before, {p: p.read_bytes() for p in directory.rglob("*") if p.is_file()})
        config = directory / json.loads(manifest.read_bytes())["slides"][1]["config"]
        doc = json.loads(config.read_bytes())
        doc["objects"][0]["text_runs"][0]["text"] = "changed"
        config.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(engine.execute_operation(value)["status"], "CONFLICT")

    def test_old_write_paths_leave_database_and_sidecars_intact(self):
        from presentation_preflight import _write_cached_page
        db = self.root / "cached.json"
        conn = sqlite3.connect(db)
        try:
            conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
        finally:
            conn.close()
        original = db.read_bytes()
        for suffix in ("", "-journal", "-wal", "-shm"):
            target = str(db) + suffix
            proc = self.cli("route", "--intent", "进度", "--emit-gate-signals", target)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("managed", json.loads(proc.stderr)["error"])
            if suffix:
                self.assertFalse(Path(target).exists())
        _write_cached_page(self.root, "cached", {"valid": True})
        self.assertEqual(db.read_bytes(), original)
        ordinary = self.root / "ordinary.json"
        ordinary.write_text("stale", encoding="utf-8")
        _write_cached_page(self.root, "ordinary", {"valid": True})
        self.assertTrue(json.loads(ordinary.read_bytes())["result"]["valid"])
        engine._write_gate_signals(ordinary, {"valid": False})
        self.assertEqual(json.loads(ordinary.read_bytes()), {"valid": False})
        with patch.object(engine, "is_managed_target", return_value=False):
            with self.assertRaisesRegex(ValueError, "managed"):
                engine._write_gate_signals(db, {"valid": False})
        self.assertEqual(db.read_bytes(), original)

    def test_digest_matches_canonical_json_and_rejects_nan(self):
        value = {"z": [False, None, 5], "a": "保留"}
        self.assertEqual(digest(value), hashlib.sha256('{"a":"保留","z":[false,null,5]}'.encode()).hexdigest())
        with self.assertRaises(ValueError):
            digest({"value": float("nan")})


if __name__ == "__main__":
    unittest.main()
