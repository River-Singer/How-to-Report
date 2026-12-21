"""Shared, dependency-free contract for native presentation operations."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


SCHEMA = "htr.operations.v1"
APPLICATION_ID = 0x48545242  # HTRB at bytes 68..71 of the SQLite header
INSPECT_FIELDS = ("pages", "parts", "relationships", "opaque_parts", "objects")
OBJECT_FIELDS = (
    "page_id", "page", "object_id", "native_id", "name", "type", "part",
    "parent_id", "sibling_index", "hidden", "effective_hidden", "locked", "runs",
    "scope", "inherited", "ancestor_ids", "hidden_by", "locks", "conditional_branches",
    "binding", "connections", "placeholder", "visibility", "editable", "edit_reason",
    "relationship_ids",
)
RETURN_FIELDS = ("changed_ids", "changed_parts", "part_delta", "checks", "read_set",
                 "allowed_write_set")


class OpsError(Exception):
    """A structured, expected failure, including its stage and recovery details."""

    def __init__(self, status: str, reason: str, **details):
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.details = details


def digest(value) -> str:
    """Hash finite JSON using the author's UTF-8, sorted-key representation."""
    data = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def is_managed_header(header: bytes) -> bool:
    return (header.startswith(b"SQLite format 3\0")
            and header[68:72] == APPLICATION_ID.to_bytes(4, "big"))


def is_managed_target(path: Path) -> bool:
    """Identify a managed database or one of its SQLite sidecars, regardless of suffix."""
    candidates = [path]
    for suffix in ("-journal", "-wal", "-shm"):
        if path.name.lower().endswith(suffix) and len(path.name) > len(suffix):
            candidates.append(path.with_name(path.name[:-len(suffix)]))
    for candidate in candidates:
        if candidate.is_file():
            with candidate.open("rb") as stream:
                header = stream.read(72)
            if is_managed_header(header):
                return True
    return False
