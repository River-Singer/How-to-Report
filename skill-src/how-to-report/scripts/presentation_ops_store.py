"""Versioned native projects. The SQLite file owns the PPTX bytes and receipts.

Projection and planning run against an immutable snapshot. Only a short,
conditional write transaction can change the head. Export is independent.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
import hashlib
import json
import os
import sqlite3
import uuid

from presentation_native import MAX_PACKAGE_BYTES
from presentation_ops_common import (APPLICATION_ID, INSPECT_FIELDS, OBJECT_FIELDS,
                                     RETURN_FIELDS, SCHEMA, OpsError, digest)
from presentation_ops_files import (check_sidecars, local_path, path_hash,
                                   publish_new as _publish_new, source_bytes, staging_file)
from presentation_ops_native import edit_bytes, inspect_bytes
from presentation_ops_state_contract import ADAPTER as STATE_ADAPTER, KINDS as STATE_OPS


_FORMAT = 1
_ADAPTER = "native-text.v1"
_KEEP = 8  # Keep the original, the latest snapshots and every operation receipt.
_TABLES = (
    """CREATE TABLE project (
        id INTEGER PRIMARY KEY CHECK(id = 1), project_id TEXT NOT NULL,
        source_sha256 TEXT NOT NULL, source_path_hash TEXT NOT NULL,
        current_revision INTEGER NOT NULL, manifest_hash TEXT NOT NULL,
        locked INTEGER NOT NULL DEFAULT 0 CHECK(locked IN (0, 1)))""",
    """CREATE TABLE operations (
        operation_id TEXT PRIMARY KEY NOT NULL, receipt TEXT NOT NULL,
        receipt_hash TEXT NOT NULL)""",
    """CREATE TABLE versions (
        revision INTEGER PRIMARY KEY, manifest_hash TEXT NOT NULL UNIQUE,
        parent_hash TEXT NOT NULL, artifact_sha256 TEXT NOT NULL,
        operation_id TEXT UNIQUE REFERENCES operations(operation_id), payload BLOB)""",
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _corrupt(reason="project_integrity_failed"):
    return OpsError("VALIDATION_FAILED", reason, stage="integrity")


@contextmanager
def _transaction(path, *, write=False, create=False):
    """DELETE journals permit a normal reader to recover a crashed writer.

    Never create a missing database on a read or edit. SQLite must be allowed
    to roll back a hot journal, even if the request itself is read-only.
    """
    local_path(path, "project")
    journal = check_sidecars(path, new=create)
    if not create:
        # A normal read-only connection to a foreign WAL database can create
        # sidecars even without a pre-existing journal. Probe without recovery.
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro&immutable=1", uri=True)) as probe:
            if probe.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                raise _corrupt("invalid_project_format")
    mode = "rw" if write or journal else "ro"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True,
                                 timeout=5, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA foreign_keys = ON")
        if write:
            db.execute("PRAGMA synchronous = FULL")
        else:
            db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            if create:
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                db.execute(f"PRAGMA user_version = {_FORMAT}")
                for sql in _TABLES:
                    db.execute(sql)
            if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                    or db.execute("PRAGMA user_version").fetchone()[0] != _FORMAT
                    or db.execute("PRAGMA journal_mode").fetchone()[0] != "delete"
                    or {r[0] for r in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
                    != set(_TABLES)):
                raise _corrupt("invalid_project_format")
            yield db
        finally:
            if db.in_transaction:
                db.rollback()


def _commit(db):
    db.commit()


def _receipt(db, operation_id):
    row = db.execute("SELECT * FROM operations WHERE operation_id=?", (operation_id,)).fetchone()
    if not row:
        return None
    try:
        body = json.loads(row["receipt"])
        if (not isinstance(body, dict) or body.get("operation_id") != operation_id
                or digest(body) != row["receipt_hash"]):
            raise _corrupt("receipt_integrity_failed")
    except (TypeError, ValueError, RecursionError) as exc:
        raise _corrupt("receipt_integrity_failed") from exc
    return body


def _manifest(project, revision, parent_hash, artifact_sha256, receipt):
    return digest({
        "format": _FORMAT, "project_id": project["project_id"], "revision": revision,
        "source_sha256": project["source_sha256"], "source_path_hash": project["source_path_hash"],
        "parent_hash": parent_hash, "artifact_sha256": artifact_sha256,
        "receipt_hash": digest(receipt) if receipt else None,
    })


def _verify_version(db, project, revision, *, allow_pruned=False):
    """Rehash the stored bytes, their identity, parent pointer and receipt."""
    row = db.execute("SELECT * FROM versions WHERE revision=?", (revision,)).fetchone()
    if not row:
        raise _corrupt()
    payload = row["payload"]
    if payload is None:
        if not allow_pruned or revision == 1 or revision > project["current_revision"] - _KEEP:
            raise _corrupt("snapshot_missing")
    elif not isinstance(payload, bytes) or _sha(payload) != row["artifact_sha256"]:
        raise _corrupt("snapshot_hash_mismatch")
    receipt = None
    if revision == 1:
        if (row["parent_hash"] or row["operation_id"] is not None
                or row["artifact_sha256"] != project["source_sha256"]):
            raise _corrupt()
    else:
        receipt = _receipt(db, row["operation_id"])
        parent = db.execute("SELECT manifest_hash FROM versions WHERE revision=?", (revision - 1,)).fetchone()
        if (not parent or parent[0] != row["parent_hash"] or not receipt or not receipt["committed"]
                or receipt["base_revision"] != revision - 1 or receipt["result_revision"] != revision
                or receipt["base_manifest_hash"] != parent[0]
                or receipt["result_artifact_sha256"] != row["artifact_sha256"]):
            raise _corrupt()
    actual = _manifest(project, revision, row["parent_hash"], row["artifact_sha256"], receipt)
    if actual != row["manifest_hash"]:
        raise _corrupt("manifest_hash_mismatch")
    return {**row, "receipt": receipt}


def _head(db, path):
    row = db.execute("SELECT * FROM project WHERE id=1").fetchone()
    if not row or row["current_revision"] != db.execute("SELECT MAX(revision) FROM versions").fetchone()[0]:
        raise _corrupt()
    current = _verify_version(db, row, row["current_revision"])
    if current["manifest_hash"] != row["manifest_hash"]:
        raise _corrupt("manifest_hash_mismatch")
    if row["current_revision"] != 1:
        _verify_version(db, row, 1)
    info = path.stat()
    return {**row, **current, "locked": bool(row["locked"] or not info.st_mode & 0o222),
            "file_info": info}


def _write_version(db, project, data, receipt):
    revision = project["current_revision"] + 1
    parent = project["manifest_hash"]
    artifact = receipt["result_artifact_sha256"] if receipt else project["source_sha256"]
    manifest = _manifest(project, revision, parent, artifact, receipt)
    db.execute("INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?)",
               (revision, manifest, parent, artifact, receipt and receipt["operation_id"], data))
    verified = _verify_version(db, project, revision)
    updated = db.execute(
        """UPDATE project SET current_revision=?, manifest_hash=?
           WHERE id=1 AND project_id=? AND current_revision=? AND manifest_hash=? AND locked=0""",
        (revision, manifest, project["project_id"], revision - 1, parent))
    if updated.rowcount != 1:
        raise OpsError("CONFLICT", "revision_changed", stage="commit")
    if revision > _KEEP + 1:
        db.execute("UPDATE versions SET payload=NULL WHERE revision=?", (revision - _KEEP,))
    return {**project, **verified, "current_revision": revision}


def _identity(head):
    return {
        "project_kind": "managed_native", "project_id": head["project_id"],
        "current_revision": head["current_revision"], "manifest_hash": head["manifest_hash"],
        "source_sha256": head["source_sha256"], "artifact_sha256": head["artifact_sha256"],
        "read_only": bool(head["locked"]), "fidelity_baseline": "original_package",
    }


def _check_base(request, head):
    for field, key in (("project_id", "project_id"), ("base_revision", "current_revision"),
                       ("manifest_hash", "manifest_hash")):
        if field in request and request[field] != head[key]:
            raise OpsError("CONFLICT", "revision_changed", stage="revision", field=field,
                           expected=request[field], actual=head[key], **_identity(head))
    if head["locked"] and request["action"] in {"plan", "apply", "undo"}:
        raise OpsError("CONFLICT", "project_locked", stage="lock", **_identity(head))


def query_index(request, index, *, locked=False):
    """Use identical projections for managed and legacy read-only snapshots."""
    result = {"committed": False}
    if locked:
        for obj in index["objects"]:
            obj.update(locked=True, editable=False, edit_reason="project_locked")
            for run in obj["runs"]:
                run.update(editable=False, edit_reason="project_locked")
    if request["action"] == "object.list":
        fields = set(request.get("fields", OBJECT_FIELDS)) | {"page_id", "object_id"}
        filters = {k: request[k] for k in ("page", "page_id", "object_id", "name", "type")
                   if k in request}
        objects = [{k: v for k, v in obj.items() if k in fields}
                   for obj in index["objects"] if all(obj[k] == v for k, v in filters.items())]
        return {**result, "reason": "listed", "objects": objects, "count": len(objects),
                "ambiguous": len(objects) > 1}
    importing = request["action"] == "native-import"
    defaults = ("pages", "opaque_parts") if importing else tuple(k for k in INSPECT_FIELDS if k != "objects")
    result.update({k: index[k] for k in request.get("fields", defaults)})
    return {**result, "reason": "imported" if importing else "inspected",
            "page_count": len(index["pages"]), "object_count": len(index["objects"]),
            "part_count": len(index["parts"]), "checks": index["checks"]}


def _import(request, target):
    check_sidecars(target, new=True)
    source = local_path(request["input"], "input")
    data = source_bytes(source, MAX_PACKAGE_BYTES)
    project_id = uuid.uuid4().hex
    index = inspect_bytes(data, project_id)
    with staging_file(target, "project") as candidate:
        with _transaction(candidate, write=True, create=True) as db:
            db.execute("INSERT INTO project VALUES (1, ?, ?, ?, 0, '', 0)",
                       (project_id, _sha(data), path_hash(source)))
            project = db.execute("SELECT * FROM project").fetchone()
            _write_version(db, project, data, None)
            _commit(db)
        with _transaction(candidate) as db:
            head = _head(db, candidate)
        _publish_new(candidate, target, "project")
    return {**_identity(head), **query_index(request, index), "committed": True, "result_revision": 1}


def _export(request, head):
    target = local_path(request["output"], "output", new=True)
    if path_hash(target) == head["source_path_hash"]:
        raise OpsError("CONFLICT", "source_path_reserved", stage="export")
    with staging_file(target, "output", head["payload"]) as candidate:
        _publish_new(candidate, target, "output")
    return {**_identity(head), "committed": False, "reason": "exported", "output": str(target),
            "checks": {"archive_sha256": "verified", "visibility": "not_run", "office": "not_run"}}


def _request_hash(request):
    # Response fields and path spelling do not change a mutation's identity.
    return digest({
        "schema": SCHEMA, "action": "undo" if request["action"] == "undo" else "apply",
        "project_id": request["project_id"], "base_revision": request["base_revision"],
        "manifest_hash": request["manifest_hash"], "operations": request.get("operations", []),
        "protect": request.get("protect", []), "requirements": request.get("requirements", {}),
    })


def _project_result(request, result):
    omitted = set(RETURN_FIELDS) - set(request.get("return", RETURN_FIELDS))
    return {k: v for k, v in result.items() if k not in omitted}


def _replay(db, request, head, request_hash):
    body = _receipt(db, request["operation_id"])
    if not body:
        return None
    if (body["request_hash"] != request_hash
            or "plan_hash" in request and request["plan_hash"] != body.get("plan_hash")):
        raise OpsError("CONFLICT", "operation_id_reused", stage="replay", **_identity(head))
    version = _verify_version(db, head, body["result_revision"], allow_pruned=True)
    if (body["result_artifact_sha256"] != version["artifact_sha256"]
            or body["committed"] and version["operation_id"] != body["operation_id"]):
        raise _corrupt("receipt_integrity_failed")
    return _project_result(request, {
        **body, **_identity(head), "result_manifest_hash": version["manifest_hash"],
        "result_available": version["payload"] is not None, "reason": "replayed",
        "original_reason": body["reason"], "replayed": True,
    })


def _prepare(request, head, request_hash):
    protect = request.get("protect", [])
    operations = request["operations"]
    args = head["payload"], head["project_id"], operations, protect, request.get("requirements", {})
    if operations[0]["op"] == "layer.compose":
        from presentation_ops_layers import compose_bytes
        candidate, details = compose_bytes(*args)
        adapter = "native-layers.v1"
        write_set = details["allowed_write_set"]
        changed = {key for entry in write_set for key in entry["pair"]}
    elif operations[0]["op"] in STATE_OPS:
        from presentation_ops_state import state_bytes
        candidate, details = state_bytes(head, operations[0], protect)
        adapter = STATE_ADAPTER
        write_set = details["allowed_write_set"]
        changed = {entry["object_id"] for entry in write_set}
    else:
        candidate, details = edit_bytes(*args)
        adapter = _ADAPTER
        changed = {op["object_id"] for op in operations if op["expected_text"] != op["text"]}
        write_set = [{"object_id": op["object_id"], "run_id": op["run_id"], "property": "text"}
                     for op in operations]
    if changed != set(details["changed_ids"]) or bool(changed) != (candidate != head["payload"]):
        raise OpsError("VALIDATION_FAILED", "unexpected_change", stage="verify")
    details = {
        **details, "request_hash": request_hash, "candidate_sha256": _sha(candidate),
        "read_set": {**details.get("read_set", {}), "manifest_hash": head["manifest_hash"],
                     "artifact_sha256": head["artifact_sha256"],
                     "project_locked": head["locked"], "protect": protect, "adapter": adapter},
        "allowed_write_set": write_set,
    }
    details["plan_hash"] = digest(details)
    if "plan_hash" in request and request["plan_hash"] != details["plan_hash"]:
        raise OpsError("CONFLICT", "plan_changed", stage="plan", expected=request["plan_hash"],
                       actual=details["plan_hash"])
    return candidate, details


def _undo(db, head):
    latest = head["receipt"]
    if not latest or latest["reason"] != "applied":
        raise OpsError("CONFLICT", "nothing_to_undo", stage="undo", **_identity(head))
    previous = _verify_version(db, head, latest["base_revision"])
    if previous["manifest_hash"] != head["parent_hash"]:
        raise _corrupt()
    restored = inspect_bytes(previous["payload"], head["project_id"])
    checks = restored["checks"]
    if latest.get("read_set", {}).get("adapter") == "native-layers.v1":
        from presentation_ops_layers import restored_mapping
        checks["layer"] = restored_mapping(restored, latest["checks"]["layer"])
    elif latest.get("read_set", {}).get("adapter") == STATE_ADAPTER:
        checks["state_pair"] = {"status": "RESTORED", "previous_target_valid": False}
    return previous["payload"], {
        "restored_revision": previous["revision"], "undone_operation_id": latest["operation_id"],
        "changed_ids": latest["changed_ids"], "changed_parts": latest["changed_parts"],
        "part_delta": [{"part": p["part"], "before_sha256": p["after_sha256"],
                        "after_sha256": p["before_sha256"]} for p in latest["part_delta"]],
        "checks": {**checks, "restored_sha256": "verified"},
    }


def _apply(path, request, request_hash, candidate, details, file_info):
    artifact = _sha(candidate)
    if request["action"] == "apply":
        expected_plan = digest({k: v for k, v in details.items() if k != "plan_hash"})
        if details["plan_hash"] != expected_plan or details["candidate_sha256"] != artifact:
            raise _corrupt("candidate_changed")
    with _transaction(path, write=True) as db:
        head = _head(db, path)
        if not os.path.samestat(file_info, head["file_info"]):
            raise OpsError("CONFLICT", "project_replaced", stage="commit", **_identity(head))
        replay = _replay(db, request, head, request_hash)
        if replay:
            return replay
        _check_base(request, head)
        if request["action"] == "undo":
            previous = _verify_version(db, head, head["current_revision"] - 1)
            if previous["artifact_sha256"] != artifact:
                raise _corrupt("candidate_changed")
        changed = candidate != head["payload"]
        reason = "undone" if request["action"] == "undo" else "applied" if changed else "no_change"
        body = {
            **details, "reason": reason, "operation_id": request["operation_id"],
            "request_hash": request_hash, "base_revision": head["current_revision"],
            "base_manifest_hash": head["manifest_hash"], "committed": changed,
            "result_revision": head["current_revision"] + int(changed),
            "result_artifact_sha256": artifact,
            "recovery": {"revision": head["current_revision"], "manifest_hash": head["manifest_hash"],
                         "artifact_sha256": head["artifact_sha256"]},
        }
        db.execute("INSERT INTO operations VALUES (?, ?, ?)",
                   (body["operation_id"], json.dumps(body, ensure_ascii=False, allow_nan=False), digest(body)))
        if changed:
            head = _write_version(db, head, candidate, body)
        if not os.path.samestat(file_info, local_path(path, "project").stat()):
            raise OpsError("CONFLICT", "project_replaced", stage="commit")
        _commit(db)
    return _project_result(request, {
        **body, **_identity(head), "replayed": False, "result_available": True,
        "result_manifest_hash": head["manifest_hash"],
    })


def _dispatch(request):
    action = request["action"]
    if (action == "apply" and any(op.get("op") != "text.run" for op in request["operations"])
            and "plan_hash" not in request):
        raise OpsError("INVALID_INPUT", "missing_field", stage="request", field="plan_hash", index=0)
    path = local_path(request["project"], "project", new=action == "native-import")
    if action == "native-import":
        return _import(request, path)
    if path.is_dir() or path.name.lower() == "native-project.json":
        from presentation_ops_legacy import read_legacy
        return read_legacy({**request, "project": str(path)})
    with _transaction(path) as db:
        head = _head(db, path)
        if action in {"apply", "undo"}:
            replay = _replay(db, request, head, _request_hash(request))
            if replay:
                return replay
        _check_base(request, head)
        if action == "undo":
            candidate, details = _undo(db, head)
    try:
        if action in {"native-inspect", "object.list"}:
            index = inspect_bytes(head["payload"], head["project_id"])
            return {**query_index(request, index, locked=head["locked"]), **_identity(head)}
        if action == "native-build":
            return _export(request, head)
        request_hash = _request_hash(request)
        if action in {"plan", "apply"}:
            candidate, details = _prepare(request, head, request_hash)
        if action == "plan":
            return _project_result(request, {**details, **_identity(head), "reason": "planned",
                                            "base_revision": head["current_revision"], "committed": False})
        return _apply(path, request, request_hash, candidate, details, head["file_info"])
    except OpsError as exc:
        if action == "native-build":
            exc.details.setdefault("retry_action", action)
        for key, value in _identity(head).items():
            exc.details.setdefault(key, value)
        raise
    except OSError as exc:
        if action != "native-build":
            raise
        raise OpsError("IO_ERROR", "export_failed", stage="export", retryable=True,
                       retry_action=action, **_identity(head)) from exc


def dispatch(request: dict) -> dict:
    """Receive validated operations from the common Python and CLI registry."""
    try:
        return _dispatch(request)
    except sqlite3.Error as exc:
        code = getattr(exc, "sqlite_errorcode", 0) & 255
        if code in (5, 6) or "locked" in str(exc).lower():
            raise OpsError("CONFLICT", "project_busy", stage="transaction", retryable=True) from exc
        if code in (11, 26) or "not a database" in str(exc).lower():
            raise _corrupt("invalid_project_format") from exc
        raise OpsError("IO_ERROR", "database_error", stage="transaction", retryable=True) from exc
    except OSError as exc:
        raise OpsError("IO_ERROR", "file_error", stage="storage", retryable=True) from exc
