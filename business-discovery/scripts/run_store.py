"""Small shared Run I/O primitives; no model execution or business decisions."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
from validate_run import Validator, unique_keys

LOCK = ".report-versions.lock"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")

def exclusive(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def _is_dangerous_reparse(info):
    """Reject symlinks, junctions, mount points and unknown reparse tags; allow Windows Cloud Files (OneDrive)."""
    if stat.S_ISLNK(info.st_mode):
        return True
    if not (getattr(info, "st_file_attributes", 0) & 0x400):
        return False
    tag = getattr(info, "st_reparse_tag", 0) or 0
    # IO_REPARSE_TAG_CLOUD* live in 0x90000000..0x9000FFFF with IsReparseTagNameSurrogate (0x20000000) == 0.
    if tag and (tag & 0x20000000) == 0 and (tag & 0xFFFF0000) == 0x90000000:
        return False
    return True


def no_links(path):
    """Reject existing link/junction reparse components before writes, allowing OneDrive cloud placeholders."""
    path = Path(os.path.abspath(path))
    for part in reversed((path, *path.parents)):
        if os.path.lexists(part):
            info = part.lstat()
            if _is_dangerous_reparse(info):
                raise ValueError(f"write path contains a link/reparse point: {part}")
    return path


class ObservedValidator(Validator):
    """Use the base contract while pinning the files actually observed."""
    def __init__(self, directory):
        super().__init__(directory)
        self.observed = {}

    def capture(self, path):
        path = Path(path).resolve(strict=True)
        data = path.read_bytes()
        if path in self.observed and self.observed[path] != data:
            raise ValueError(f"referenced file changed while reading: {path}")
        self.observed[path] = data
        return data

    def read_bytes(self, path):
        return self.capture(path)

    def load(self, path, where):
        try:
            return json.loads(self.capture(path).decode("utf-8-sig"), object_pairs_hook=unique_keys)
        except (ValueError, UnicodeError) as exc:
            self.error(where, f"invalid or unstable JSON: {exc}")
            return {}

    def file_ref(self, value, where, owned=True):
        path = super().file_ref(value, where, owned)
        if path:
            self.capture(path)
        return path

    def stable(self):
        for path, data in self.observed.items():
            if path.read_bytes() != data:
                raise ValueError(f"observed file changed; inspect and retry: {path}")
