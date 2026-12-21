"""Read an existing native XML directory as an immutable configuration snapshot."""
from __future__ import annotations

import hashlib

from presentation_ops_common import OpsError, digest
from presentation_ops_native import inspect_bytes, legacy_snapshot


def read_legacy(request: dict) -> dict:
    """Never upgrade or publish to a directory owned by the legacy commands."""
    if request["action"] not in {"native-inspect", "object.list"}:
        raise OpsError("UNSUPPORTED", "legacy_read_only", stage="project",
                       supported=["native-inspect", "object.list"])

    data, report = legacy_snapshot(request["project"])
    # There is no version counter in an XML directory. Bind the single readable
    # version to the complete configuration, including any local edits.
    fingerprint = report["configuration_sha256"]
    project_id = "legacy-" + fingerprint
    manifest_hash = digest({"configuration": fingerprint, "parts": report["part_sha256"]})
    identity = {
        "project_kind": "legacy_native", "read_only": True, "project_id": project_id,
        "current_revision": 1, "manifest_hash": manifest_hash,
        "configuration_sha256": fingerprint, "source_sha256": report["source"]["sha256"],
        "artifact_sha256": hashlib.sha256(data).hexdigest(),
        "fidelity_baseline": "reconstructed_configuration",
    }
    for field, actual in (("project_id", project_id), ("base_revision", 1),
                          ("manifest_hash", manifest_hash)):
        if field in request and request[field] != actual:
            raise OpsError("CONFLICT", "legacy_snapshot_changed", stage="revision",
                           field=field, expected=request[field], actual=actual, **identity)

    index = inspect_bytes(data, project_id)
    for obj in index["objects"]:
        obj.update(editable=False, edit_reason="legacy_read_only")
        for run in obj["runs"]:
            run.update(editable=False, edit_reason="legacy_read_only")
    from presentation_ops_store import query_index
    return {**query_index(request, index), **identity}
