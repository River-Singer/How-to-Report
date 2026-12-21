"""Exercise the native project ledger with actual PPTX bytes and OS processes."""
from __future__ import annotations

from contextlib import closing
import hashlib
import multiprocessing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from presentation_ops import execute_operation
from presentation_ops_common import APPLICATION_ID, SCHEMA
import presentation_ops_files as files
import presentation_ops_store as store
from test_presentation_ops_native import SLIDE, fixture, operation, package, shape, unpack


def _compete(request, barrier, queue):
    """Both writers must have validated the same bytes before either can commit."""
    prepare = store._prepare

    def ready(*args):
        candidate = prepare(*args)
        barrier.wait(timeout=20)
        return candidate

    with patch.object(store, "_prepare", ready):
        result = execute_operation(request)
    queue.put({k: result.get(k) for k in ("status", "reason", "result_revision", "replayed", "retryable")})


def _interrupt(request, phase):
    """Faults are injected by test code only, at real transaction boundaries."""
    original = store._write_version

    def spill(db, *args):
        db.execute("PRAGMA cache_size=1")
        if phase == "receipt":
            os._exit(86)
        return original(db, *args)

    store._write_version = spill
    hook = {"candidate": "_prepare", "receipt": "_commit", "bytes": "_verify_version",
            "verified": "_verify_version", "precommit": "_commit", "response": "_commit",
            "export": "_publish_new", "export_response": "_publish_new"}[phase]
    function = getattr(store, hook)

    def stop(*args, **kwargs):
        if hook == "_verify_version" and args[2] != 2:
            return function(*args, **kwargs)
        if phase in {"candidate", "verified", "response", "export_response"}:
            function(*args, **kwargs)
        os._exit(86)

    setattr(store, hook, stop)
    result = execute_operation(request)
    raise AssertionError(f"fault not reached: {phase}, {result}")


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="native-store-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "原件.pptx"
        self.project = self.root / "工程 +#% 1.htrops"
        target = shape(2, "同名", body="<a:r><a:t>待处理</a:t></a:r><a:r><a:t>第二段</a:t></a:r>")
        locked = shape(6, "禁止修改", locks='<a:spLocks noTextEdit="1"/>')
        self.raw = package(fixture(target=target, tail=locked))
        self.source.write_bytes(self.raw)
        self.import_request = self.request("native-import", input=str(self.source))
        self.start = self.success(self.import_request)
        self.initial = self.project.read_bytes()
        self.target, = self.success(self.request("object.list", page=2, name="同名"))["objects"]
        self.edit = operation(self.target)
        self.plan = self.request("plan", self.start, operations=[self.edit])
        self.apply = {**self.plan, "action": "apply", "operation_id": "first"}

    def request(self, action, head=None, **options):
        base = {} if head is None else {
            "project_id": head["project_id"], "base_revision": head["current_revision"],
            "manifest_hash": head["manifest_hash"],
        }
        return {"schema": SCHEMA, "project": str(self.project), "action": action, **base, **options}

    def success(self, request):
        result = execute_operation(request)
        self.assertEqual(result["status"], "OK", result)
        return result

    def reject(self, request, reason=None):
        result = execute_operation(request)
        self.assertNotEqual(result["status"], "OK", result)
        self.assertFalse(result["committed"])
        if reason:
            self.assertEqual(result["reason"], reason, result)
        return result

    def inspect(self):
        return self.success(self.request("native-inspect"))

    def export(self, head, name="copy.pptx"):
        output = self.root / name
        result = self.success(self.request("native-build", head, output=str(output)))
        self.assertFalse(result["committed"])
        self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), result["artifact_sha256"])
        return output.read_bytes()

    def change_sql(self, statement, parameters=()):
        with closing(sqlite3.connect(self.project)) as db:
            db.execute(statement, parameters)
            db.commit()

    def test_read_only_queries_plan_and_detached_export(self):
        self.assertEqual(self.start["current_revision"], 1)
        self.assertEqual(self.start["source_sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(int.from_bytes(self.initial[68:72], "big"), APPLICATION_ID)
        self.source.unlink()
        candidates = self.success(self.request("object.list", name="同名", type="sp"))
        self.assertTrue(candidates["ambiguous"])
        self.assertEqual(candidates["count"], 2)
        self.assertEqual(len({obj["object_id"] for obj in candidates["objects"]}), 2)
        query = self.request("object.list", self.start, page_id=self.target["page_id"],
                             object_id=self.target["object_id"], fields=["runs"])
        selected = self.success(query)
        self.assertFalse(selected["ambiguous"])
        self.assertEqual(selected["objects"], [{k: self.target[k] for k in ("page_id", "object_id", "runs")}])
        self.assertEqual(self.success({**query, "page": 1})["count"], 0)
        projected = self.success(self.request("native-inspect", fields=["relationships"]))
        self.assertIn("relationships", projected)
        self.assertNotIn("pages", projected)
        preview = self.success(self.plan)
        self.assertFalse(preview["committed"])
        self.assertEqual(preview["read_set"]["artifact_sha256"], self.start["source_sha256"])
        self.assertEqual(preview["changed_parts"], [SLIDE])
        self.assertEqual(self.export(self.start, "子目录/copy.pptx"), self.raw)
        self.reject(self.request("native-build", self.start, output=str(self.source)), "source_path_reserved")
        self.assertFalse(self.source.exists())
        self.assertEqual(self.project.read_bytes(), self.initial)

    def test_one_batch_receipt_and_one_latest_undo(self):
        label, = self.success(self.request("object.list", name="页眉"))["objects"]
        chart, = self.success(self.request("object.list", name="图表"))["objects"]
        protect = [{"page_id": self.start["pages"][0]["page_id"]}, {"object_id": label["object_id"]},
                   {"object_id": chart["object_id"], "include_dependencies": True}]
        plan = {**self.plan, "operations": [self.edit, operation(self.target, "已归档", 1)], "protect": protect}
        preview = self.success(plan)
        request = {**plan, "action": "apply", "operation_id": "batch", "plan_hash": preview["plan_hash"]}
        applied = self.success({**request, "return": ["changed_ids"]})
        self.assertNotIn("part_delta", applied)
        self.assertEqual(applied["current_revision"], 2)
        self.assertEqual(applied["request_hash"], preview["request_hash"])
        self.assertEqual(applied["artifact_sha256"], preview["candidate_sha256"])
        self.assertEqual(applied["changed_ids"], [self.target["object_id"]])
        self.assertEqual(applied["recovery"]["manifest_hash"], self.start["manifest_hash"])
        output = self.export(applied)
        before, after = unpack(self.raw), unpack(output)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual([p for p in before if before[p] != after[p]], [SLIDE])
        self.assertIn("已关闭".encode(), after[SLIDE])
        self.assertIn("已归档".encode(), after[SLIDE])
        self.assertIn("保留".encode(), after[SLIDE])
        self.assertEqual(self.source.read_bytes(), self.raw)
        undo = self.request("undo", applied, operation_id="back")
        restored = self.success(undo)
        self.assertEqual(restored["current_revision"], 3)
        self.assertEqual(restored["restored_revision"], 1)
        self.assertNotEqual(restored["manifest_hash"], self.start["manifest_hash"])
        self.assertEqual(self.export(restored, "undo.pptx"), self.raw)
        replay = self.success(request)
        self.assertEqual(replay["current_revision"], 3)
        self.assertEqual(replay["result_revision"], 2)
        self.assertEqual(replay["result_manifest_hash"], applied["manifest_hash"])
        self.assertEqual(replay["manifest_hash"], restored["manifest_hash"])
        self.assertEqual(replay["part_delta"], preview["part_delta"])
        self.assertEqual(restored["part_delta"][0]["after_sha256"], replay["part_delta"][0]["before_sha256"])
        self.assertTrue(self.success(undo)["replayed"])
        self.reject(self.request("undo", restored, operation_id="again"), "nothing_to_undo")

    def test_failed_tail_leaves_no_receipt_or_bytes_and_no_op_does_not_advance(self):
        locked, = self.success(self.request("object.list", name="禁止修改"))["objects"]
        label, = self.success(self.request("object.list", name="页眉"))["objects"]
        for tail in (operation(locked), {**self.edit, "run_id": "missing"},
                     {**operation(locked), "extra": 1}, operation(label), self.edit):
            result = self.reject({**self.apply, "operations": [self.edit, tail]})
            self.assertEqual((result["index"], result["object_id"]), (1, tail["object_id"]))
            self.assertEqual(self.project.read_bytes(), self.initial)
        same = {**self.apply, "operations": [{**self.edit, "text": self.edit["expected_text"]}]}
        unchanged = self.success(same)
        self.assertFalse(unchanged["committed"])
        self.assertEqual(unchanged["reason"], "no_change")
        self.assertEqual(unchanged["manifest_hash"], self.start["manifest_hash"])
        self.assertTrue(self.success(same)["replayed"])
        self.reject(self.apply, "operation_id_reused")
        self.reject(self.request("undo", self.start, operation_id="none"), "nothing_to_undo")
        self.assertEqual(self.success({**self.apply, "operation_id": "other"})["current_revision"], 2)

    def test_plan_pins_input_protection_and_rechecks_lock_before_publish(self):
        preview = self.success(self.plan)
        for field, value in (("manifest_hash", "f"*64), ("project_id", "another"), ("base_revision", 8)):
            self.reject({**self.apply, field: value}, "revision_changed")
        explicit = {**self.apply, "plan_hash": preview["plan_hash"]}
        for fields in ({"plan_hash": "0" * 64}, {"operations": [{**self.edit, "text": " 已关闭"}]},
                       {"protect": [{"page_id": self.start["pages"][0]["page_id"]}]}):
            self.reject({**explicit, **fields}, "plan_changed")
        self.assertEqual(self.project.read_bytes(), self.initial)
        prepare = store._prepare

        def lock_during_plan(*args):
            result = prepare(*args)
            self.change_sql("UPDATE project SET locked=1")
            return result

        with patch.object(store, "_prepare", lock_during_plan):
            self.reject(explicit, "project_locked")
        self.reject(self.plan, "project_locked")
        self.reject(self.request("undo", self.start, operation_id="none"), "project_locked")
        for action in ("native-inspect", "object.list"):
            args = {"fields": ["objects"]} if action == "native-inspect" else {}
            blocked = self.success(self.request(action, **args))
            self.assertTrue(blocked["read_only"])
            self.assertFalse(any(obj["editable"] or any(r["editable"] for r in obj["runs"])
                                 for obj in blocked["objects"]))
        self.change_sql("UPDATE project SET locked=0")
        committed = self.success(explicit)
        self.reject({**self.apply, "operation_id": "old"}, "revision_changed")
        self.reject({**explicit, "plan_hash": "0"*64}, "operation_id_reused")
        self.reject(self.request("native-build", self.start, output=str(self.root / "old.pptx")),
                    "revision_changed")
        self.assertEqual(self.inspect()["manifest_hash"], committed["manifest_hash"])

    def test_candidate_and_file_identity_are_rechecked_before_publish(self):
        prepare = store._prepare

        def substituted_candidate(*args):
            data, details = prepare(*args)
            return data + b"not approved", details

        with patch.object(store, "_prepare", substituted_candidate):
            self.reject(self.apply, "candidate_changed")
        self.assertEqual(self.project.read_bytes(), self.initial)

        def replace_project(*args):
            result = prepare(*args)
            other = self.root / "elsewhere.htrops"
            other.write_bytes(self.initial)
            os.replace(other, self.project)
            return result

        with patch.object(store, "_prepare", replace_project):
            self.reject(self.apply, "project_replaced")
        self.assertEqual(self.project.read_bytes(), self.initial)
        self.assertEqual(self.success(self.apply)["current_revision"], 2)

    def test_live_writer_cannot_be_displaced_and_same_request_can_retry(self):
        connect = sqlite3.connect

        def brief_wait(*args, **kwargs):
            return connect(*args, **{**kwargs, "timeout": 0.05})

        with closing(connect(self.project)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("UPDATE project SET locked=1")
            with patch.object(store.sqlite3, "connect", brief_wait):
                conflict = self.reject(self.apply, "project_busy")
            self.assertTrue(conflict["retryable"])
            self.assertTrue(writer.in_transaction)
            writer.rollback()
        self.assertEqual(self.success(self.apply)["current_revision"], 2)

    def test_replay_after_compaction_preserves_head_and_original(self):
        first = current = self.success(self.apply)
        text = self.edit["text"]
        for number in range(9):
            next_text = f"状态{number}"
            edit = {**self.edit, "expected_text": text, "text": next_text}
            request = self.request("apply", current, operations=[edit], operation_id=f"next{number}")
            current = self.success(request)
            text = next_text
        with patch.object(store, "_prepare", side_effect=AssertionError("should not reapply")):
            replay = self.success(self.apply)
        self.assertTrue(replay["replayed"])
        self.assertFalse(replay["result_available"])
        self.assertEqual(replay["result_manifest_hash"], first["manifest_hash"])
        self.assertEqual(replay["current_revision"], 11)
        self.assertEqual(replay["manifest_hash"], current["manifest_hash"])
        self.reject({**self.apply, "operations": [{**self.edit, "text": "另一个"}]}, "operation_id_reused")
        restored = self.success(self.request("undo", current, operation_id="back"))
        self.assertEqual(restored["current_revision"], 12)
        self.assertIn("状态7".encode(), unpack(self.export(restored))[SLIDE])
        with closing(sqlite3.connect(self.project)) as db:
            self.assertEqual(db.execute("SELECT payload FROM versions WHERE revision=1").fetchone()[0], self.raw)
            self.assertIsNone(db.execute("SELECT payload FROM versions WHERE revision=2").fetchone()[0])

    def test_new_targets_aliases_installations_and_sidecars(self):
        self.reject(self.import_request, "target_exists")
        self.reject({**self.import_request, "project": str(self.source)})
        occupied = self.root / "existing.pptx"
        occupied.write_bytes(b"keep this")
        output = self.request("native-build", self.start, output=str(occupied))
        self.reject(output, "target_exists")
        self.assertEqual(occupied.read_bytes(), b"keep this")
        package_root = self.root / "package"
        package_root.mkdir()
        (package_root / "SKILL.md").write_text("installed")
        self.reject({**output, "output": str(package_root / "bad.pptx")}, "unsafe_path")
        self.reject({**self.import_request, "project": str(package_root / "bad.htrops")}, "unsafe_path")
        for name in ("native-project.json", "SKILL.md", "bundle-manifest.json", "fake.PPTX",
                     "foo-wal", "foo-shm", "foo-journal", "bad.htrops.", "bad:alias.htrops"):
            self.reject({**self.import_request, "project": str(self.root / name)})
        for suffix in ("-journal", "-shm", "-wal"):
            side = Path(str(self.project) + suffix)
            side.write_bytes(b"other file")
            self.reject(self.apply, "unsafe_path")
            self.assertEqual(side.read_bytes(), b"other file")
            side.unlink()
        self.assertEqual(self.project.read_bytes(), self.initial)
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_inspect_foreign_wal_database_does_not_create_sidecars(self):
        foreign = self.root / "foreign.sqlite"
        with closing(sqlite3.connect(foreign)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE unrelated (value TEXT)")
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.reject(self.request("native-inspect", project=str(foreign)), "invalid_project_format")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_reject_linked_project_input_and_sidecars(self):
        alias = self.root / "alias.htrops"
        try:
            os.link(self.project, alias)
        except OSError:
            self.skipTest("hard links unavailable")
        self.reject(self.apply, "unsafe_path")
        self.reject({**self.apply, "project": str(alias)}, "unsafe_path")
        alias.unlink()
        journal = Path(str(self.project) + "-journal")
        os.link(self.source, journal)
        self.reject(self.apply, "unsafe_path")
        journal.unlink()
        os.link(self.source, self.root / "alias.pptx")
        self.reject({**self.import_request, "project": str(self.root / "other.htrops")}, "unsafe_path")
        self.assertEqual(self.project.read_bytes(), self.initial)
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_linked_directory_is_rejected_for_project_and_missing_output(self):
        target, alias = self.root / "outside", self.root / "link"
        target.mkdir()
        (target / self.project.name).write_bytes(self.initial)
        if os.name == "nt":
            # Match the packaging tests: junctions need no symlink privilege.
            subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(target)],
                           check=True, capture_output=True)
            self.addCleanup(os.rmdir, alias)
        else:
            alias.symlink_to(target, target_is_directory=True)
        self.reject({**self.apply, "project": str(alias / self.project.name)}, "unsafe_path")
        self.reject(self.request("native-build", self.start, output=str(alias / "out.pptx")), "unsafe_path")
        self.assertFalse((target / "out.pptx").exists())
        self.assertEqual((target / self.project.name).read_bytes(), self.initial)

    def test_late_collision_and_failed_export_do_not_replace_or_edit(self):
        target = self.root / "collision.pptx"
        request = self.request("native-build", self.start, output=str(target))
        api = "rename" if os.name == "nt" else "link"
        publish = getattr(os, api)

        def race(candidate, destination):
            target.write_bytes(b"winner")
            publish(candidate, destination)

        with patch.object(files.os, api, race):
            self.reject(request, "target_exists")
        self.assertEqual(target.read_bytes(), b"winner")
        target.unlink()
        with patch.object(store, "_publish_new", side_effect=OSError("injected")):
            result = self.reject(request, "export_failed")
        self.assertTrue(result["retryable"])
        self.assertFalse(target.exists())
        self.assertEqual(result["manifest_hash"], self.start["manifest_hash"])
        self.assertEqual(self.export(self.start, target.name), self.raw)
        self.assertEqual(self.project.read_bytes(), self.initial)
        self.assertFalse(list(self.root.glob(".htr-*")))

    def test_integrity_errors_do_not_serve_or_replay_tampered_bytes(self):
        edited = self.success(self.apply)
        archive = self.project.read_bytes()
        for statement in (
            "UPDATE versions SET payload=x'00' WHERE revision=1",
            "UPDATE versions SET payload=x'00' WHERE revision=2",
            "UPDATE operations SET receipt='{}'",
            "UPDATE project SET current_revision=1",
            "UPDATE versions SET manifest_hash='wrong' WHERE revision=2",
            "CREATE TRIGGER bad AFTER INSERT ON operations BEGIN UPDATE project SET locked=0; END",
        ):
            with self.subTest(statement=statement):
                self.project.write_bytes(archive)
                self.change_sql(statement)
                output = self.root / "corrupt.pptx"
                for request in (self.apply, self.request("native-inspect"),
                                self.request("native-build", edited, output=str(output))):
                    self.assertEqual(self.reject(request)["status"], "VALIDATION_FAILED")
                self.assertFalse(output.exists())

    def test_real_writers_recheck_same_revision_and_racing_replay(self):
        context = multiprocessing.get_context("spawn")
        for same_id in (False, True):
            with self.subTest(same_id=same_id):
                self.project.write_bytes(self.initial)
                barrier, queue = context.Barrier(2), context.Queue()
                other = self.apply if same_id else {**self.apply, "operation_id": "other",
                                                     "operations": [{**self.edit, "text": "另值"}]}
                writers = [context.Process(target=_compete, args=(req, barrier, queue))
                           for req in (self.apply, other)]
                try:
                    for process in writers:
                        process.start()
                    for process in writers:
                        process.join(timeout=30)
                        self.assertEqual(process.exitcode, 0)
                    results = [queue.get(timeout=5) for _ in writers]
                finally:
                    for process in writers:
                        if process.is_alive():
                            process.kill()
                            process.join()
                    queue.close()
                self.assertEqual(self.inspect()["current_revision"], 2)
                self.assertEqual(sum(r["reason"] == "applied" for r in results), 1, results)
                other_result, = [r for r in results if r["reason"] != "applied"]
                if same_id:
                    self.assertTrue(other_result["replayed"] or other_result["retryable"], results)
                    self.assertEqual(self.success(self.apply)["result_revision"], 2)
                else:
                    self.assertEqual(other_result["status"], "CONFLICT", results)
                with closing(sqlite3.connect(self.project)) as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM operations").fetchone()[0], 1)

    def test_process_death_before_and_after_commit_and_independent_export(self):
        context = multiprocessing.get_context("spawn")
        for phase in ("candidate", "receipt", "bytes", "verified", "precommit", "response",
                      "export", "export_response"):
            with self.subTest(phase=phase):
                self.project.write_bytes(self.initial)
                output = self.root / f"{phase}.pptx"
                exporting = phase.startswith("export")
                request = self.apply
                if exporting:
                    edited = self.success(self.apply)
                    request = self.request("native-build", edited, output=str(output))
                worker = context.Process(target=_interrupt, args=(request, phase))
                worker.start()
                worker.join(timeout=30)
                if worker.is_alive():
                    worker.kill()
                    worker.join()
                self.assertEqual(worker.exitcode, 86)
                reopened = self.inspect()
                committed = phase == "response" or exporting
                self.assertEqual(reopened["current_revision"], 2 if committed else 1)
                if not committed:
                    self.assertEqual(reopened["artifact_sha256"], self.start["source_sha256"])
                if exporting:
                    if phase == "export_response":
                        self.reject(request, "target_exists")
                    else:
                        self.assertFalse(output.exists())
                        self.success(request)
                    self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), edited["artifact_sha256"])
                retry = self.success(self.apply)
                self.assertEqual(retry["replayed"], committed)
                self.assertEqual(retry["result_revision"], 2)
                self.assertEqual(self.inspect()["current_revision"], 2)


if __name__ == "__main__":
    unittest.main()
