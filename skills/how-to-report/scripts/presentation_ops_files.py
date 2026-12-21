"""Local file boundary for managed native projects and independent exports."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import stat
import tempfile

from presentation_ops_common import OpsError, digest
from report_ppt import external_target


_OFFICE_SUFFIXES = {".ppt", ".pptx", ".pptm", ".pot", ".potx", ".potm", ".pps", ".ppsx",
                    ".ppsm", ".xls", ".xlsx", ".xlsm", ".doc", ".docx", ".docm"}


def _unsafe(field):
    return OpsError("INVALID_INPUT", "unsafe_path", stage="path", field=field)


def _regular(path, field):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise _unsafe(field)
    return info


def local_path(value, field, *, new=False):
    """Check the spelling *before* resolving it, including Windows path aliases."""
    path = Path(value)
    if (not path.name or path.drive and not path.root
            or any(part.endswith((".", " ")) for part in path.parts if part != path.anchor)
            or path.name.lower().endswith(("-journal", "-wal", "-shm"))):
        raise _unsafe(field)
    try:
        path = external_target(path)
    except (ValueError, RuntimeError) as exc:
        raise _unsafe(field) from exc
    if field in ("input", "output") and path.suffix.lower() != ".pptx":
        raise OpsError("INVALID_INPUT", "expected_pptx", stage="path", field=field)
    if new:
        if field == "project" and (path.suffix.lower() in _OFFICE_SUFFIXES or
                                   path.name.lower() in {"native-project.json", "skill.md", "bundle-manifest.json"}):
            raise OpsError("INVALID_INPUT", "reserved_project_name", stage="path", field=field)
        if os.path.lexists(path):
            raise OpsError("CONFLICT", "target_exists", stage="path", field=field)
    elif field != "project" or not path.is_dir():
        try:
            _regular(path, field)
        except FileNotFoundError as exc:
            raise OpsError("IO_ERROR", "file_not_found", stage="path", field=field) from exc
    return path


def path_hash(path):
    # Recognize a reused source path even after the PPTX has been moved away.
    return digest(os.path.normcase(os.fspath(path)))


def check_sidecars(project, *, new=False):
    """Only allow SQLite's own rollback journal. A live writer can remove it."""
    journal = False
    for suffix in ("-wal", "-shm", "-journal"):
        side = Path(str(project) + suffix)
        try:
            _regular(side, "project")
            if new or suffix != "-journal":
                raise _unsafe("project")
            try:
                external_target(side)
            except ValueError as exc:
                raise _unsafe("project") from exc
            # A pending DELETE journal starts with a zero header. A hot one
            # carries SQLite's journal magic and may need rollback on restart.
            with side.open("rb") as stream:
                header = stream.read(8)
            if header not in (b"", bytes(8), bytes.fromhex("d9d505f920a163d7")):
                raise _unsafe("project")
            journal = True
        except FileNotFoundError:
            continue
    return journal


def source_bytes(path, limit):
    """Take one frozen input for both import and its hash."""
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not os.path.samestat(info, _regular(path, "input")):
            raise _unsafe("input")
        if info.st_size > limit:
            raise OpsError("INVALID_INPUT", "input_too_large", stage="import", limit=limit)
        data = stream.read(info.st_size + 1)
        after = _regular(path, "input")
        if (not os.path.samestat(info, after) or len(data) != info.st_size
                or info.st_mtime_ns != after.st_mtime_ns):
            raise OpsError("CONFLICT", "input_changed", stage="import")
    return data


@contextmanager
def staging_file(target, field, payload=None):
    """Create and clean up only our own unpublished file in the target directory."""
    target.parent.mkdir(parents=True, exist_ok=True)
    local_path(target, field, new=True)
    stream = tempfile.NamedTemporaryFile(dir=target.parent, prefix=".htr-", delete=False)
    candidate = Path(stream.name)
    info = os.fstat(stream.fileno())
    try:
        # Write via the exclusive handle. Never reopen a temporary name with
        # truncation, even if another process swaps a file into the directory.
        with stream:
            if payload is not None:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
                stream.seek(0)
                if stream.read() != payload:
                    raise OpsError("VALIDATION_FAILED", "export_hash_mismatch", stage="export")
        if not os.path.samestat(info, _regular(candidate, field)):
            raise _unsafe(field)
        yield candidate
    finally:
        try:
            if os.path.samestat(info, candidate.lstat()):
                candidate.unlink()
        except FileNotFoundError:
            pass


def publish_new(candidate, target, field):
    """Never fall back to overwriting or incrementally copying a visible file."""
    local_path(target, field, new=True)
    _regular(candidate, field)
    if field == "project":
        check_sidecars(target, new=True)
    try:
        if os.name == "nt":
            os.rename(candidate, target)
        else:
            os.link(candidate, target)
    except FileExistsError as exc:
        raise OpsError("CONFLICT", "target_exists", stage="publish", field=field) from exc
