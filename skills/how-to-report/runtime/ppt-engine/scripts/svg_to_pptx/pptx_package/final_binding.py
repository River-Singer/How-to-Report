"""Reconcile recorded structured promotions against the final package.

This is an identity check, not a renderer, operation permit or semantic check.
Only explicit non-background layout promotions are resolved in this version.
"""
from __future__ import annotations

import copy
import hashlib
import posixpath
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
SCHEMA = "how-to-report.final-binding.v1"


def _relationships(package, part):
    directory, name = posixpath.split(part)
    path = posixpath.join(directory, "_rels", name + ".rels")
    if path not in package.namelist():
        return {}
    result = {}
    for rel in ET.fromstring(package.read(path)):
        if rel.get("TargetMode") == "External":
            continue
        target = rel.get("Target", "")
        resolved = posixpath.normpath(posixpath.join(directory, target)).lstrip("/")
        if resolved.startswith("../") or resolved not in package.namelist():
            raise ValueError(f"Invalid final relationship: {part} -> {target}")
        key = rel.get("Id")
        if not key or key in result:
            raise ValueError(f"Duplicate/absent relationship identity: {part}")
        result[key] = (rel.get("Type", ""), resolved)
    return result


def package_roster(pptx):
    """Read exact addresses and public layout use from final ZIP bytes."""
    roster = {}
    with ZipFile(pptx) as package:
        names = package.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate final ZIP part")
        for part in names:
            if not re.fullmatch(r"ppt/(slides/slide|slideLayouts/slideLayout|slideMasters/slideMaster)\d+\.xml", part):
                continue
            data = package.read(part)
            ids = {}
            for identity in ET.fromstring(data).iter(f"{{{P}}}cNvPr"):
                value = identity.get("id")
                if not value or not value.isdigit() or value in ids:
                    raise ValueError(f"Duplicate/invalid final native ID: {part}#{value}")
                ids[value] = {"native_id": value, "name": identity.get("name")}
            roster[part] = {"sha256": hashlib.sha256(data).hexdigest(), "objects": ids}
        relations = _relationships(package, "ppt/presentation.xml")
        slides = []
        tree = ET.fromstring(package.read("ppt/presentation.xml"))
        for number, slide in enumerate(tree.findall(f"{{{P}}}sldIdLst/{{{P}}}sldId"), 1):
            relation = relations.get(slide.get(f"{{{R}}}id"))
            if relation is None or not relation[0].endswith("/slide"):
                raise ValueError("Public slide has no slide relationship")
            part = relation[1]
            layouts = [target for kind, target in _relationships(package, part).values()
                       if kind.endswith("/slideLayout")]
            if len(layouts) != 1 or part not in roster or layouts[0] not in roster:
                raise ValueError("Public slide/layout missing from final roster")
            slides.append({"slide_num": number, "part": part, "layout_part": layouts[0]})
    return roster, slides


def build_final_binding(pptx, trace, checked_inputs, source_root):
    """Bind actual mutation events to the inspected immutable candidate."""
    roster, slides = package_roster(pptx)
    by_part = {slide["part"]: slide for slide in slides}
    resolved, unresolved = [], []
    for raw in trace.get("postprocess_events", []):
        event = copy.deepcopy(raw)
        for occurrence in event["occurrences"]:
            path = Path(occurrence.pop("svg_path"))
            occurrence["svg_ref"] = path.relative_to(source_root).as_posix()
            expected = checked_inputs["sources"].get(occurrence["svg_ref"])
            if not expected or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("Promotion source is not a checked SVG snapshot")
            occurrence["svg_sha256"] = expected
        if event.get("action") != "promote-shared" or event.get("layer") != "layout":
            event.update(status="unresolved", reason="postprocess-path-not-covered")
            unresolved.append(event)
            continue
        target = event["target_part"]
        ids = event["target_ids"]
        if not ids or len(set(ids)) != len(ids) or target not in roster:
            raise ValueError("Promotion target part/IDs are absent or ambiguous")
        if any(value not in roster[target]["objects"] for value in ids):
            raise ValueError("Promoted object absent from final roster")
        affected = [s["slide_num"] for s in slides if s["layout_part"] == target]
        if not affected:
            raise ValueError("Promoted layout has no public slide instances")
        for occurrence in event["occurrences"]:
            mapping = occurrence["id_map"]
            if list(mapping.values()) != ids:
                raise ValueError("Promotion lost descendant ID mapping")
            source = occurrence["source_part"]
            if source in by_part:
                if by_part[source]["layout_part"] != target:
                    raise ValueError("Source slide does not reference promoted layout")
                if any(value in roster[source]["objects"] for value in mapping):
                    raise ValueError("Promoted source copy still exists in final slide")
            elif occurrence["slide_num"] <= len(slides):
                raise ValueError("Public promotion source slide missing")
        event.update(status="resolved", affected_slides=affected,
                     target_part_sha256=roster[target]["sha256"],
                     operation_support="not_assessed")
        resolved.append(event)
    conversion = copy.deepcopy(trace.get("slides", []))
    # A conversion's first ID is never promoted to a final binding by inference.
    for entry in conversion:
        if "svg" in entry:
            entry["svg"] = Path(entry["svg"]).relative_to(source_root).as_posix()
        entry["final_identity_status"] = "unresolved_except_explicit_promotions"
    return {"schema": SCHEMA, "scope": "structured-layout-static-promotions-only",
            "artifact_sha256": hashlib.sha256(Path(pptx).read_bytes()).hexdigest(),
            "checked_inputs": copy.deepcopy(checked_inputs), "bindings": resolved,
            "unresolved_postprocess": unresolved, "conversion_trace": conversion,
            "final_roster": roster, "public_slides": slides,
            "host_render": "not_run", "editability": "not_assessed"}


def validate_final_binding(pptx, binding):
    """Reject stale package/map pairs before inspecting this limited mapping."""
    if not isinstance(binding, dict) or binding.get("schema") != SCHEMA:
        raise ValueError("Unsupported final binding schema")
    if binding.get("scope") != "structured-layout-static-promotions-only" or not isinstance(binding.get("bindings"), list):
        raise ValueError("Invalid final binding scope/records")
    if hashlib.sha256(Path(pptx).read_bytes()).hexdigest() != binding.get("artifact_sha256"):
        raise ValueError("Final binding artifact hash mismatch")
    roster, slides = package_roster(pptx)
    if roster != binding.get("final_roster") or slides != binding.get("public_slides"):
        raise ValueError("Final binding roster mismatch")
    for event in binding.get("bindings", []):
        if (not isinstance(event, dict) or event.get("action") != "promote-shared"
                or event.get("layer") != "layout" or event.get("status") != "resolved"
                or not isinstance(event.get("target_part"), str)
                or not isinstance(event.get("target_ids"), list)
                or not event["target_ids"]
                or any(not isinstance(value, str) for value in event["target_ids"])
                or len(set(event["target_ids"])) != len(event["target_ids"])):
            raise ValueError("Invalid final promotion record")
        part = event["target_part"]
        if part not in roster or any(value not in roster[part]["objects"] for value in event["target_ids"]):
            raise ValueError("Final binding target mismatch")
        if event.get("affected_slides") != [s["slide_num"] for s in slides if s["layout_part"] == part]:
            raise ValueError("Final binding shared slide scope mismatch")
    return True
