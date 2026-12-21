"""Read native PPTX snapshots and replace bound plain-text values in memory.

The source package is authoritative. A candidate must pass a fresh import,
a full XML-tree comparison with the requested values and a byte comparison of
every other part. No rendering, Office session, external fetch or file write.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
import re
from xml.parsers import expat
from xml.sax.saxutils import escape
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED
import zlib

import presentation_native as native
from presentation_native import A, CT, MC, P, R, REL
from presentation_ops_common import OpsError, digest
from presentation_ops_objects import P14, children, project_objects, rel_attrs, root, unsigned

_TYPES = "[Content_Types].xml"
_CHART = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_MEDIA = "http://schemas.microsoft.com/office/2007/relationships/media"
_ERRORS = (BadZipFile, ValueError, OSError, RuntimeError, RecursionError, zlib.error, expat.ExpatError)


@dataclass
class _Snapshot:
    raw: dict
    trees: dict
    relationships: dict
    index: dict


def legacy_snapshot(project):
    """Reconstruct the old configuration without writing or claiming original ZIP identity."""
    try:
        directory, report, entries = native._load_project(project)
        out = BytesIO()
        with ZipFile(out, "w") as package:
            for name, value in sorted(entries.items()):
                info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                package.writestr(info, value)
        for name, expected in report["input_sha256"].items():
            if native._hash(native._local_file(directory, name).read_bytes()) != expected:
                raise OpsError("CONFLICT", "legacy_snapshot_changed", stage="legacy", part=name)
        return out.getvalue(), report
    except _ERRORS + (TypeError, KeyError, IndexError, AttributeError) as exc:
        raise OpsError("VALIDATION_FAILED", "invalid_legacy_project", stage="legacy", error=str(exc)) from exc


def _validate_png(data, part):
    """Check PNG framing/CRC, including IDAT corruption; no pixel/decoder claim."""
    offset, chunks = 8, set()
    while data.startswith(b"\x89PNG\r\n\x1a\n") and offset + 12 <= len(data):
        size = int.from_bytes(data[offset:offset + 4], "big")
        tag = data[offset + 4:offset + 8]
        end = offset + size + 8
        if end + 4 > len(data) or zlib.crc32(data[offset + 4:end]) != int.from_bytes(data[end:end + 4], "big"):
            break
        if not chunks and (tag != b"IHDR" or size != 13):
            break
        if tag == b"IEND":
            if not size and b"IDAT" in chunks and end + 4 == len(data):
                return
            break
        chunks.add(tag)
        offset = end + 4
    raise OpsError("VALIDATION_FAILED", "invalid_png", stage="package", part=part)


def _read_package(data):
    names = native._zip_inventory(BytesIO(data))
    if _TYPES not in names:
        raise OpsError("VALIDATION_FAILED", "missing_content_types", stage="package")
    with ZipFile(BytesIO(data)) as package:
        directories = set()
        for info in package.infolist():
            if info.orig_filename != info.filename or (info.is_dir() and info.file_size):
                raise OpsError("VALIDATION_FAILED", "invalid_member", stage="package")
            if info.is_dir():
                directory = native._part_path(info.filename[:-1]).casefold()
                if directory in directories or (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise OpsError("VALIDATION_FAILED", "invalid_member", stage="package")
                directories.add(directory)
        raw = {name: package.read(name) for name in names}
    trees = {_TYPES: native._xml_config(raw[_TYPES], _TYPES)}
    types = root(trees[_TYPES])
    if (not native._is(types, CT, "Types")
            or any(n["kind"] == "element" and not (native._is(n, CT, "Default") or native._is(n, CT, "Override"))
                   for n in types["children"])):
        raise OpsError("VALIDATION_FAILED", "invalid_content_types", stage="package")
    content_types = native._content_types(trees, set(names))
    for name, payload in raw.items():
        if name == _TYPES:
            continue
        mime = content_types[name]
        if mime == "image/png" or name.lower().endswith(".png"):
            _validate_png(payload, name)
        elif (native._xml_content_type(mime) or name.lower().endswith((".rels", ".xml", ".vml", ".svg"))
                or payload.lstrip().startswith(b"<?xml")):
            trees[name] = native._xml_config(payload, name)
            if name.endswith(".rels"):
                rels = root(trees[name])
                if (not native._is(rels, REL, "Relationships")
                        or any(n["kind"] == "element" and not native._is(n, REL, "Relationship")
                               for n in rels["children"])):
                    raise OpsError("VALIDATION_FAILED", "invalid_relationship_part", stage="package", part=name)
    return raw, trees, content_types


def _check_media_click(tree, path, rels):
    """The media action is local to a real media-bearing picture; its ID is not a relationship."""
    if len(path) >= 4:
        picture = native._node(tree, path[:-3])
        parent = native._node(tree, path[:-2])
        identity = native._node(tree, path[:-1])
        if (native._is(picture, P, "pic") and native._is(parent, P, "nvPicPr")
                and native._is(identity, P, "cNvPr")):
            click = rel_attrs(native._node(tree, path)).get("id")
            for source in children(parent, P, "nvPr"):
                for _, node in native._owned(source, []):
                    kind = _media_kind(node)
                    if kind and any((not click or rid == click) and rels.get(rid, {}).get("type") == kind
                                    for rid in rel_attrs(node).values()):
                        return
    raise OpsError("VALIDATION_FAILED", "unbound_media_action", stage="relationships",
                   part=tree["part"], binding=path)


def _media_kind(node):
    if native._is(node, P14, "media"):
        return _MEDIA
    if native._is(node, A, "audioFile") or native._is(node, A, "wavAudioFile"):
        return R + "/audio"
    if native._is(node, A, "videoFile"):
        return R + "/video"
    return None


def _check_branch(tree, node, path):
    if native._local(node) in {"Choice", "Fallback"}:
        if len(path) < 2 or not native._is(native._node(tree, path[:-1]), MC, "AlternateContent"):
            raise OpsError("VALIDATION_FAILED", "orphan_branch", stage="package", part=tree["part"])
    elif native._is(node, MC, "AlternateContent"):
        branches = [n for n in node["children"] if n["kind"] == "element"]
        if branches and native._is(branches[-1], MC, "Fallback"):
            branches.pop()
        if not branches or any(not native._is(n, MC, "Choice") or not n["attrs"].get("Requires", "").strip()
                               for n in branches):
            raise OpsError("VALIDATION_FAILED", "invalid_branch", stage="package", part=tree["part"])


def _expected_link(tree, path, node):
    """Required links must be checked even when the entire r:* attribute was removed."""
    media = _media_kind(node)
    if media:
        return media, ("link", "embed")
    if native._is(node, _CHART, "externalData"):
        return R + "/package", ("id",)
    if native._is(node, P, "sldMasterId"):
        return R + "/slideMaster", ("id",)
    if native._is(node, P, "sldLayoutId"):
        return R + "/slideLayout", ("id",)
    if native._is(node, A, "hlinkClick") and node["attrs"].get("action") == "ppaction://hlinksldjump":
        return R + "/slide", ("id",)
    if len(path) >= 2 and native._is(node, _CHART, "chart"):
        if native._is(native._node(tree, path[:-1]), A, "graphicData"):
            return R + "/chart", ("id",)
    if native._is(node, A, "blip"):
        required = len(path) >= 2 and native._is(native._node(tree, path[:-1]), P, "blipFill")
        return R + "/image", ("link", "embed") if required else ()
    return None, ()


_INTERNAL_ROOTS = {
    R + "/chart": (_CHART, "chartSpace"), R + "/slideMaster": (P, "sldMaster"),
    R + "/slideLayout": (P, "sldLayout"), R + "/slide": (P, "sld"), R + "/theme": (A, "theme"),
}
_RESOURCE_TYPES = {
    R + "/image": ("image/",), R + "/audio": ("audio/",), R + "/video": ("video/",),
    _MEDIA: ("audio/", "video/"),
    R + "/package": ("application/vnd.openxmlformats-officedocument.spreadsheetml.",
                     "application/vnd.ms-excel"),
}


def _references(trees, relationships, types):
    markers, extensions = set(), {}
    for name, tree in trees.items():
        rels = relationships.get(name, {})
        # Layout/master/theme links are implicit, with no r:id in the slide XML.
        for rid, rel in rels.items():
            if rel["type"] in _INTERNAL_ROOTS:
                target = trees.get(rel["target"])
                if rel["external"] or not target or not native._is(root(target), *_INTERNAL_ROOTS[rel["type"]]):
                    raise OpsError("VALIDATION_FAILED", "invalid_relationship_target", stage="relationships",
                                   part=name, relationship_id=rid, expected=rel["type"])
        if tree["version"] != "1.0":
            raise OpsError("VALIDATION_FAILED", "invalid_xml_version", stage="package", part=name)
        for path, node in native._walk(tree):
            if node["kind"] != "element":
                continue
            if node["ns"] not in {A, P, REL, CT, MC}:
                extensions.setdefault(name, set()).add(node["ns"] or "")
            if node["ns"] == MC:
                _check_branch(tree, node, path)
            if (node["ns"] == P and native._local(node) in {"cNvPr", "sldId"}
                    and not unsigned(node["attrs"].get("id"))):
                raise OpsError("VALIDATION_FAILED", "invalid_native_id", stage="objects",
                               part=name, binding=path, native_id=node["attrs"].get("id"))
            refs = rel_attrs(node)
            if native._is(node, A, "hlinkClick") and node["attrs"].get("action") == "ppaction://media":
                _check_media_click(tree, path, rels)
                if refs.get("id") == "":
                    markers.add((name, tuple(path)))
            expected, required = _expected_link(tree, path, node)
            if required and not any(refs.get(key) for key in required):
                raise OpsError("VALIDATION_FAILED", "missing_reference", stage="relationships",
                               part=name, binding=path, expected=expected)
            if expected:
                for key, rid in refs.items():
                    rel = rels.get(rid)
                    if not rel or rel["type"] != expected or (key == "embed" and rel["external"]):
                        raise OpsError("VALIDATION_FAILED", "invalid_relationship", stage="relationships",
                                       part=name, relationship_id=rid, expected=expected)
                    if not rel["external"] and expected in _RESOURCE_TYPES:
                        mime = types[rel["target"]].lower()
                        if not mime.startswith(_RESOURCE_TYPES[expected]):
                            raise OpsError("VALIDATION_FAILED", "invalid_relationship_target", stage="relationships",
                                           part=name, relationship_id=rid, expected=expected, actual=mime)
    native._validate_references(trees, relationships, empty_id_markers=markers)
    return markers, extensions


def _snapshot(data, project_id, stage="inspect"):
    try:
        raw, trees, types = _read_package(data)
        relationships = native._relationships(trees, set(raw))
        presentation, slides = native._ordered_slides(trees, relationships)
        markers, extensions = _references(trees, relationships, types)
        signed = (any(name.startswith("_xmlsignatures/") for name in raw)
                  or any("/digital-signature/" in rel["type"] for rels in relationships.values()
                         for rel in rels.values()))
        pages, objects = project_objects(trees, relationships, presentation, slides, project_id, signed)
    except _ERRORS as exc:
        raise OpsError("VALIDATION_FAILED", "invalid_package", stage=stage, error=str(exc)) from exc
    parts, opaque = [], []
    for name, payload in raw.items():
        kind = "xml" if name in trees else "asset"
        entry = {"part": name, "kind": kind, "size": len(payload),
                 "content_type": types[name], "sha256": native._hash(payload)}
        parts.append(entry)
        if name in extensions or kind == "asset":
            opaque.append({"part": name, "sha256": entry["sha256"], "kind": kind,
                           "namespaces": sorted(extensions.get(name, ()))})
    links = [{"source": name, "id": rid, **rel} for name, rels in relationships.items()
             for rid, rel in rels.items()]
    site_checks = {link["site_check"] for obj in objects for link in obj["connections"]}
    checks = {"package": "pass", "references": "pass", "animation_targets": "pass",
              "connection_sites": ("not_applicable" if not site_checks else
                                   "pass" if site_checks == {"pass"} else "not_fully_verified"),
              "empty_media_markers": len(markers), "png_crc": "checked_if_present",
              "playback": "not_run", "visibility": "not_measured", "office": "not_run",
              "media_decode": "not_run", "external_targets": "not_fetched"}
    index = {"pages": pages, "objects": objects, "parts": parts, "relationships": links,
             "opaque_parts": opaque, "checks": checks}
    return _Snapshot(raw, trees, relationships, index)


def inspect_bytes(data: bytes, project_id: str) -> dict:
    """Project a validated, frozen package. No source path is read or recorded."""
    return _snapshot(data, project_id).index


def _protection(snapshot, protect, objects):
    """Close groups over descendants and requested dependencies over references."""
    pages = {p["page_id"]: p["part"] for p in snapshot.index["pages"]}
    descendants, members = defaultdict(list), defaultdict(list)
    for obj_id, obj in objects.items():
        descendants[obj["parent_id"]].append(obj_id)
        members[obj["page_id"]].append(obj_id)
    protected, expanded, parts, scanned = set(), set(), set(), set()
    for pos, item in enumerate(protect):
        scope = item.keys() - {"include_dependencies"}
        deep = item.get("include_dependencies", False)
        if scope == {"page_id"} and item["page_id"] in pages:
            queue = list(members[item["page_id"]])
            part = pages[item["page_id"]]
            parts.add(part)
            sources = [part] if deep else []
        elif scope == {"object_id"} and item["object_id"] in objects:
            queue = [item["object_id"]]
            sources = []
        else:
            raise OpsError("CONFLICT", "unknown_protection", stage="protect", protect_index=pos, protect=item)
        while queue:
            key = queue.pop()
            if key in (expanded if deep else protected):
                continue
            protected.add(key)
            queue.extend(descendants[key])
            if deep:
                expanded.add(key)
                obj = objects[key]
                for connection in obj["connections"]:
                    queue.extend(connection["object_ids"])
                for rid in obj["relationship_ids"]:
                    rel = snapshot.relationships[obj["part"]][rid]
                    if not rel["external"]:
                        sources.append(rel["target"])
        while sources:
            owner = sources.pop()
            if owner in scanned:
                continue
            scanned.add(owner)
            parts.add(owner)
            sources.extend(rel["target"] for rel in snapshot.relationships.get(owner, {}).values()
                           if not rel["external"])
    return {"protected_parts": sorted(parts), "protected_object_ids": sorted(protected),
            "parts_digest": digest(snapshot.index["parts"]),
            "relationships_digest": digest(snapshot.index["relationships"])}


_TEXT_KEYS = {"op", "object_id", "run_id", "expected_text", "text"}
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _selection(snapshot, operations, protect, requirements):
    if (requirements.keys() - {"editable_as", "allow_loss"}
            or requirements.get("editable_as", "native_text") != "native_text"
            or requirements.get("allow_loss", False) is not False):
        raise OpsError("UNSUPPORTED", "unsupported_requirement", stage="select")
    if not operations:
        raise OpsError("INVALID_INPUT", "empty_batch", stage="select")
    objects = {obj["object_id"]: obj for obj in snapshot.index["objects"]}
    read_set = _protection(snapshot, protect, objects)
    selected, seen = [], set()
    for index, op in enumerate(operations):
        key = op.get("object_id")
        at = {"stage": "select", "index": index, "object_id": key}
        if op.get("op") != "text.run" or set(op) != _TEXT_KEYS:
            raise OpsError("UNSUPPORTED", "unsupported_operation", **at)
        if not all(isinstance(value, str) for value in op.values()):
            raise OpsError("INVALID_INPUT", "invalid_text_operation", **at)
        obj = objects.get(key)
        if obj is None:
            raise OpsError("CONFLICT", "unknown_object", **at)
        if obj["part"] in read_set["protected_parts"] or key in read_set["protected_object_ids"]:
            raise OpsError("CONFLICT", "protected_target", **at)
        if obj["locked"]:
            raise OpsError("CONFLICT", "native_lock", locks=obj["locks"], **at)
        if not obj["editable"]:
            raise OpsError("UNSUPPORTED", obj["edit_reason"], **at)
        run = next((run for run in obj["runs"] if run["run_id"] == op["run_id"]), None)
        if not run:
            raise OpsError("CONFLICT", "unknown_run", **at)
        if not run["editable"]:
            raise OpsError("UNSUPPORTED", run["edit_reason"], **at)
        if op["run_id"] in seen:
            raise OpsError("INVALID_INPUT", "duplicate_run", **at)
        if run["text"] != op["expected_text"]:
            raise OpsError("CONFLICT", "expected_text_mismatch", expected=op["expected_text"],
                           actual=run["text"], **at)
        if selected and selected[0][0] != key:
            raise OpsError("UNSUPPORTED", "multiple_text_objects", **at)
        if _INVALID_XML.search(op["text"]):
            raise OpsError("INVALID_INPUT", "invalid_xml_character", **at)
        if any(c in op["text"] for c in "\r\n\t\u2028\u2029"):
            raise OpsError("UNSUPPORTED", "structured_text", **at)
        seen.add(op["run_id"])
        selected.append((key, run, op["text"]))
    return objects[selected[0][0]], selected, read_set


_START_TAG = re.compile(r"""<(?:[^<>"']|"[^"]*"|'[^']*')*>""")


def _element_offsets(raw, tree, bindings):
    """Anchor byte offsets to the exact elements of an already validated tree."""
    elements = ((tuple(path), node["tag"]) for path, node in native._walk(tree) if node["kind"] == "element")
    parser = expat.ParserCreate()
    encoding = "utf-8"
    if raw.startswith((b"\xff\xfe", b"<\x00")):
        encoding = "utf-16-le"
    if raw.startswith((b"\xfe\xff", b"\x00<")):
        encoding = "utf-16-be"
    stack, offsets = [], {}

    def declaration(version, charset, standalone):
        if charset and charset.lower().replace("-", "") not in {"utf8", "utf16", "utf16be", "utf16le"}:
            raise OpsError("UNSUPPORTED", "xml_encoding", stage="patch", encoding=charset)

    def start(name, attrs):
        path, tag = next(elements, (None, None))
        if tag != name:
            raise OpsError("VALIDATION_FAILED", "invalid_binding", stage="patch")
        stack.append((path, parser.CurrentByteIndex))

    def end(name):
        path, begin = stack.pop()
        if path in bindings:
            offsets[path] = begin, parser.CurrentByteIndex, name

    parser.XmlDeclHandler = declaration
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.Parse(raw, True)
    if len(offsets) != len(bindings) or next(elements, None) is not None:
        raise OpsError("VALIDATION_FAILED", "missing_binding", stage="patch")
    return encoding, offsets


def _replace_text(raw, tree, changes):
    """Patch by checked element event offsets, preserving prefixes, comments and whitespace."""
    encoding, offsets = _element_offsets(raw, tree, changes)
    edits = []
    for path, (begin, stop, name) in offsets.items():
        match = _START_TAG.match(raw[begin:stop].decode(encoding))
        if not match:
            raise OpsError("VALIDATION_FAILED", "invalid_binding", stage="patch")
        tag = match.group()
        replacement = escape(changes[path])
        if tag.endswith("/>"):
            replacement = tag[:-2] + ">" + replacement + "</" + name + ">"
        else:
            begin += len(tag.encode(encoding))
        edits.append((begin, stop, replacement.encode(encoding)))

    offset, output = 0, []
    for start_offset, end_offset, value in edits:
        if start_offset < offset:
            raise OpsError("VALIDATION_FAILED", "overlapping_bindings", stage="patch")
        output.extend((raw[offset:start_offset], value))
        offset = end_offset
    output.append(raw[offset:])
    return b"".join(output)


def _candidate(data, original, part, payload):
    output = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(output, "w") as target:
        target.comment = source.comment
        for info in source.infolist():
            value = payload if info.filename == part else original.get(info.filename, b"")
            target.writestr(info, value)
    return output.getvalue()


def _verify_parts(before, after, part, payload):
    if before.raw.keys() != after.raw.keys():
        raise OpsError("VALIDATION_FAILED", "part_inventory_changed", stage="readback")
    for name, raw in before.raw.items():
        expected = payload if name == part else raw
        if after.raw[name] != expected:
            raise OpsError("VALIDATION_FAILED", "unexpected_part_change", stage="readback", part=name)
    for field in ("pages", "relationships"):
        if before.index[field] != after.index[field]:
            raise OpsError("VALIDATION_FAILED", "readback_mismatch", stage="readback", field=field)


def _verify(before, after, part, payload, edits):
    _verify_parts(before, after, part, payload)
    # Construct expected semantics from the request, independently of patch offsets.
    for key, run, value in edits:
        node = native._node(before.trees[part], run["binding"])
        node["children"] = [{"kind": "text", "value": value}] if value else []
        run["text"] = value
    if before.trees[part] != after.trees[part]:
        raise OpsError("VALIDATION_FAILED", "unexpected_xml_change", stage="readback", part=part)
    if before.index["objects"] != after.index["objects"]:
        raise OpsError("VALIDATION_FAILED", "readback_mismatch", stage="readback", field="objects")


def edit_bytes(data: bytes, project_id: str, operations: list, protect: list, requirements: dict):
    """Validate the entire batch, produce an isolated candidate, then reopen and verify it."""
    snapshot = _snapshot(data, project_id)
    obj, selected, read_set = _selection(snapshot, operations, protect, requirements)
    part = obj["part"]
    edits = [(key, run, value) for key, run, value in selected if run["text"] != value]
    changes = {tuple(run["binding"]): value for _, run, value in edits}
    source = snapshot.raw[part]
    try:
        payload = _replace_text(source, snapshot.trees[part], changes) if changes else source
        candidate = _candidate(data, snapshot.raw, part, payload) if changes else data
        after = _snapshot(candidate, project_id, "readback")
        _verify(snapshot, after, part, payload, edits)
    except OpsError as exc:
        exc.details.setdefault("object_id", obj["object_id"])
        exc.details.setdefault("index", 0)
        raise
    except _ERRORS as exc:
        raise OpsError("VALIDATION_FAILED", "candidate_failed", stage="patch", error=str(exc),
                       index=0, object_id=obj["object_id"]) from exc
    delta = [{"part": part, "before_sha256": native._hash(source),
              "after_sha256": native._hash(payload)}] if changes else []
    checks = {**after.index["checks"], "text_readback": "pass", "xml_delta": "pass",
              "untouched_parts": "pass", "protected_structure": "pass", "layers": "pass",
              "editable_as": "native_text", "text_fit": "not_measured"}
    return candidate, {"changed_ids": [obj["object_id"]] if changes else [],
                       "changed_parts": [part] if changes else [],
                       "part_delta": delta, "checks": checks, "read_set": read_set}
