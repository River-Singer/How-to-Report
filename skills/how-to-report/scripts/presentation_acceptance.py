"""Read-only provenance reconciliation for an exported author presentation.

This verifies local byte consistency, not a signed execution history or business
approval. Existing compilation/export and final-object contracts remain owners.
"""
from __future__ import annotations

from io import BytesIO
from copy import deepcopy
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from presentation_document import document_hash, validate_document
from run_store import ObservedValidator, no_links, sha
from validate_run import unique_keys

PRODUCTION_POLICY = "production-v1"


class EvidenceFiles:
    """Pin actual read bytes, reject linked inputs and recheck before returning."""
    def __init__(self):
        self.reader = ObservedValidator(Path.cwd())

    def path(self, value, base=None):
        if not isinstance(value, (str, Path)) or not str(value):
            raise ValueError("evidence requires a local file path")
        path = Path(value)
        if str(path).startswith(("\\\\", "//")) or ".." in path.parts:
            raise ValueError("evidence path must be local without parent traversal")
        if any(":" in part for part in path.parts if part != path.anchor):
            raise ValueError("evidence path contains an alternate stream")
        if not path.is_absolute() and base is not None:
            path = Path(base) / path
        return no_links(path).resolve(strict=True)

    def read(self, value, base=None, *, allow_empty=False):
        path = self.path(value, base)
        data = self.reader.capture(path)
        if not data and not allow_empty:
            raise ValueError(f"empty evidence file: {path}")
        return path, data

    def json(self, value, base=None):
        path, data = self.read(value, base)
        result = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(result, dict):
            raise ValueError(f"evidence must be a JSON object: {path}")
        document_hash(result)  # Reject nonfinite JSON, including nested values.
        return path, result

    def finish(self):
        for path in self.reader.observed:
            no_links(path)
        self.reader.stable()
        return [{"path": str(path), "sha256": sha(raw), "bytes": len(raw)}
                for path, raw in sorted(self.reader.observed.items())]


def identity(state):
    return {"project_id": state["project_id"],
            "document_revision": state["document_revision"],
            "document_hash": state["document_hash"]}


def validate_provenance(state, artifact_path, project_dir, *, export_receipt=None, final_binding=None):
    """Match author, frozen compiler inputs, export and actual final ZIP roster."""
    import ppt_runtime
    ppt_runtime._engine_modules()
    from svg_to_pptx.pptx_package.final_binding import package_roster, validate_final_binding

    files = EvidenceFiles()
    root = files.path(project_dir)
    artifact, raw = files.read(artifact_path)
    _, author = files.json(root / "inputs/presentation.project.json")
    _, compiled = files.json(root / "engine-receipt.json")
    _, objects = files.json(root / "object-map.json")
    export_path, exported = files.json(export_receipt or root / "validation/ppt-export.json")
    map_path, binding = files.json(final_binding or artifact.with_name(artifact.name + ".final-binding.json"))
    validate_document(author)
    expected = identity(state)
    if ({"project_id": author["project_id"], "document_revision": author["revision"],
         "document_hash": document_hash(author)} != expected
            or compiled.get("project_id") != expected["project_id"]
            or compiled.get("revision") != expected["document_revision"]
            or compiled.get("input_sha256") != expected["document_hash"]):
        raise ValueError("compile receipt/author snapshot differs from controller author identity")
    if (objects.get("project_id") != author["project_id"] or objects.get("revision") != author["revision"]
            or objects.get("pages") != compiled.get("pages")):
        raise ValueError("compiler object map differs from compile receipt")
    if compiled.get("geometry_policy") != "computed":
        raise ValueError("production-v1 requires computed geometry; legacy/native replay has a separate scope")
    checked = exported.get("checked_inputs")
    if not isinstance(checked, dict) or not isinstance(checked.get("sources"), dict):
        raise ValueError("export receipt lacks checked inputs")
    sources = checked["sources"]
    required = {"engine-receipt.json", "inputs/presentation.project.json", "object-map.json", "tokens.json"}
    if not required <= sources.keys():
        raise ValueError("export receipt does not bind required compiler input files")
    for relative, digest in sources.items():
        if not isinstance(relative, str) or Path(relative).is_absolute():
            raise ValueError("checked source must be project-relative")
        path, data = files.read(relative, root, allow_empty=True)
        if not path.is_relative_to(root) or sha(data) != digest:
            raise ValueError(f"checked input bytes differ: {relative}")
    if sources != ppt_runtime._fingerprint(root):
        raise ValueError("project inputs differ from exported checked inputs")
    _, tokens = files.json(root / "tokens.json")
    if (checked.get("runtime_sha256") != compiled.get("runtime_sha256")
            or checked.get("tokens_sha256") != compiled.get("tokens_sha256")
            or checked.get("tokens_sha256") != document_hash(tokens)):
        raise ValueError("compile/export runtime or tokens identity mismatch")
    if checked.get("notes_sha256") != document_hash(ppt_runtime._notes(root)):
        raise ValueError("exported notes differ from frozen author project notes")
    map_record = exported.get("final_binding", {})
    if not isinstance(map_record, dict):
        raise ValueError("export receipt final_binding must be an object")
    if (exported.get("status") != "pass" or exported.get("sha256") != sha(raw)
            or binding.get("artifact_sha256") != sha(raw)
            or map_record.get("sha256") != sha(files.reader.observed[map_path])
            or binding.get("checked_inputs") != checked):
        raise ValueError("export receipt, final binding and artifact hash mismatch")
    try:
        validate_final_binding(artifact, binding)
        _, slides = package_roster(BytesIO(raw))
    except (BadZipFile, KeyError, ET.ParseError) as exc:
        raise ValueError(f"invalid final presentation package: {exc}") from exc
    page_ids = [p["id"] for p in author["pages"]]
    pages = compiled.get("pages", [])
    export_pages = exported.get("slides")
    if (not isinstance(pages, list) or not all(isinstance(p, dict) for p in pages)
            or not isinstance(export_pages, list) or not all(isinstance(p, dict) for p in export_pages)):
        raise ValueError("compile/export pages must be arrays of page records")
    if (compiled.get("page_count") != len(slides) or len(slides) != len(page_ids)
            or [p.get("id") for p in pages] != page_ids
            or [p.get("part") for p in export_pages] != [p["part"] for p in slides]):
        raise ValueError("public page count/order differs across author and exported artifact")
    production_inputs = compiled.get("production_inputs")
    if production_inputs is not None and (not isinstance(production_inputs, list)
            or len(production_inputs) != len(page_ids)
            or any(not isinstance(item, dict) or item.get("mode") not in {"registered", "custom"}
                   for item in production_inputs)
            or [item.get("page_id") for item in production_inputs] != page_ids):
        raise ValueError("compiler production input scope does not match public pages")
    result = {"policy": PRODUCTION_POLICY, **expected, "artifact_sha256": sha(raw),
              "project_dir": str(root), "export_receipt": str(export_path), "final_binding": str(map_path),
              "pages": [{**slide, "author_page_id": page_ids[i]} for i, slide in enumerate(slides)],
              "geometry_policy": compiled.get("geometry_policy"), "final_binding_scope": binding.get("scope"),
              "production_inputs": deepcopy(production_inputs),
              "registration_scope": "per-page compile declaration" if production_inputs is not None else "not_reported",
              "operation_support": "not_assessed", "files": files.finish()}
    result["binding_sha256"] = document_hash(result)
    return result


def revalidate_provenance(state):
    artifact = state.get("artifact") or {}
    old = artifact.get("provenance")
    if not isinstance(old, dict):
        raise ValueError("production policy requires verified export provenance")
    current = validate_provenance(state, artifact["path"], old["project_dir"],
                                  export_receipt=old["export_receipt"], final_binding=old["final_binding"])
    if current != old:
        raise ValueError("bound provenance files or identity changed")
    return current
