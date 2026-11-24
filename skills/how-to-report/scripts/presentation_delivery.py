#!/usr/bin/env python3
"""Explicit serial presentation-to-Run registration and recoverable acceptance.

One invocation mutates at most one Run step. No model, scheduler, implicit check,
cross-domain transaction, revision choice or business approval is performed.
"""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SHARED = HERE.parents[1] / "shared/scripts"
if SHARED.is_dir():
    sys.path.insert(0, str(SHARED))
from presentation_acceptance import EvidenceFiles, PRODUCTION_POLICY, revalidate_provenance
from presentation_controller import evaluate_release, _current as current_check
from presentation_document import document_hash
from presentation_sources import SourceSnapshot, SourceValidator
from report_versions import View, key, ref, mutate
from run_store import encoded, exclusive, sha
from validate_run import parse_changed, unique_keys
from write_boundary import require_external_write

VERSION = "0.1"
ROLES = ("author", "evidence", "deck")


def _view(directory):
    view = View(Path(directory), validator_type=SourceValidator)
    result = view.summary()
    if not result["valid"]:
        raise ValueError("invalid delivery Run: " + "; ".join(result["errors"]))
    return view


def _refs(values):
    keys = [key(value) for value in values]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate exact delivery input reference")
    return keys


def _source_closure(author, author_path, view, uses, source_map):
    """Keep local mappings explicit; Run strings never cross identity domains."""
    snapshot = SourceSnapshot(author, author_path.parent, author_path)
    supplied = set(uses)
    bindings = {source["id"]: source for source in snapshot.bindings}
    if set(source_map) - set(bindings):
        raise ValueError("source_map contains unknown author source")
    for source in author.get("sources", []):
        binding = source.get("binding")
        if binding is None:
            raise ValueError("delivery requires explicit byte-bound author sources")
        item = bindings[source["id"]]
        if binding["kind"] == "run":
            raw_path = Path(binding["ref"])
            path = raw_path if raw_path.is_absolute() else author_path.parent / raw_path
            if path.resolve() != view.directory / "run.json" or binding["run_id"] != view.record["run_id"]:
                raise ValueError("cross-Run bindings must first be registered as local Run sources; direct cross-Run delivery is unsupported")
            if not set(_refs(binding["refs"])) <= supplied:
                raise ValueError("delivery uses must contain every adopted exact Run reference")
        else:
            target = key(source_map.get(source["id"]))
            if target not in supplied or target not in view.validator.objects or view.validator.kinds[target[0]] != "source":
                raise ValueError("local material requires explicit existing Run Source mapping included in uses")
            obj = view.validator.objects[target][0]
            if view.file_fingerprint(obj["ref"]) != item["expected_sha256"]:
                raise ValueError("local material differs from mapped Run Source bytes")
    for path, raw in snapshot.observed.items():
        if view.validator.capture(path) != raw:
            raise ValueError("delivery source changed while reading")
    snapshot.stable()
    return snapshot


def _technical_declarations(files, controller, provenance):
    project = Path(provenance["project_dir"])
    technical = {"version": VERSION, "scope": "frozen technical declarations and byte provenance; no business review performed",
                 "controller": controller, "provenance": provenance}
    for field, path in (("compile", project / "engine-receipt.json"), ("export", provenance["export_receipt"]),
                        ("final_binding", provenance["final_binding"]), ("sources", project / "inputs/sources/manifest.json")):
        _, technical[field] = files.json(path)
    return technical


def _technical_members(files, technical, controller, provenance):
    """Capture the complete current closure before adding the bundle itself."""
    for record in provenance["files"]:
        path, raw = files.read(record["path"], allow_empty=True)
        if sha(raw) != record["sha256"]:
            raise ValueError("technical provenance file changed during freeze")
    covered = []
    for check in controller["checks"]:
        if not current_check(check, controller):
            continue
        covered.append(check["id"])
        _, raw = files.read(check["detail_path"])
        if sha(raw) != check["detail_hash"]:
            raise ValueError("current Check detail changed during freeze")
        if check.get("host_evidence") is not None:
            from presentation_host_evidence import validate_host_evidence
            observed = validate_host_evidence(controller, check["detail_path"], check["id"])
            if observed != check["host_evidence"]:
                raise ValueError("current host evidence changed during freeze")
            for item in observed["files"]:
                _, raw = files.read(item["path"], allow_empty=True)
                if sha(raw) != item["sha256"]:
                    raise ValueError("current host attachment changed during freeze")
    files.finish()
    entries, members = [], {"declarations.json": encoded(technical)}
    for index, (path, raw) in enumerate(sorted(files.reader.observed.items())):
        name = f"files/{index:06d}.bin"
        members[name] = raw
        entries.append({"origin": str(path), "ref": name, "sha256": sha(raw), "bytes": len(raw)})
    manifest = {"schema": "htr-delivery-evidence/0.1", "files": entries,
        "declarations_sha256": sha(members["declarations.json"]), "current_check_ids": covered,
        "scope": "frozen production inputs, artifact provenance and current Controller evidence; historical external checks excluded",
        "content_review": "not_performed_by_delivery", "external_monitoring": False}
    members["manifest.json"] = encoded(manifest)
    return manifest, members


def _technical_bundle(files, technical, controller, provenance):
    """Freeze actual current evidence bytes; paths become indexed ZIP members."""
    _, members = _technical_members(files, technical, controller, provenance)
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name, raw in sorted(members.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, raw)
    return output.getvalue()


def inspect_bundle(raw):
    """Verify the self-contained frozen evidence without reading original paths."""
    def invalid_constant(value):
        raise ValueError(f"non-finite frozen evidence JSON value: {value}")

    def object_json(value):
        result = json.loads(value.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=invalid_constant)
        if not isinstance(result, dict):
            raise ValueError("frozen evidence JSON must be an object")
        return result

    try:
        with ZipFile(BytesIO(raw)) as archive:
            names = archive.namelist()
            manifest = object_json(archive.read("manifest.json"))
            if manifest.get("schema") != "htr-delivery-evidence/0.1" or not isinstance(manifest.get("files"), list):
                raise ValueError("unsupported frozen evidence manifest")
            expected = {"manifest.json", "declarations.json"}
            origins = set()
            for index, item in enumerate(manifest["files"]):
                if not isinstance(item, dict):
                    raise ValueError("invalid frozen evidence file record")
                name = item.get("ref")
                if name != f"files/{index:06d}.bin":
                    raise ValueError("duplicate or invalid frozen evidence member")
                origin = item.get("origin")
                if (not isinstance(origin, str) or not origin.strip() or origin in origins
                        or type(item.get("bytes")) is not int or item["bytes"] < 0
                        or not isinstance(item.get("sha256"), str) or re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is None):
                    raise ValueError("invalid or duplicate frozen evidence file identity")
                origins.add(origin)
                expected.add(name)
                payload = archive.read(name)
                if len(payload) != item["bytes"] or sha(payload) != item["sha256"]:
                    raise ValueError("frozen evidence member bytes changed")
            if len(set(names)) != len(names) or set(names) != expected:
                raise ValueError("frozen evidence member set differs from manifest")
            declarations = archive.read("declarations.json")
            object_json(declarations)
            if sha(declarations) != manifest["declarations_sha256"]:
                raise ValueError("frozen evidence declarations changed")
            return manifest
    except (BadZipFile, KeyError, UnicodeError, RuntimeError) as exc:
        raise ValueError(f"invalid frozen evidence bundle: {exc}") from exc


def prepare(output, *, operation_id, run_directory, author_path, controller_path,
            author_target, evidence_target, deck_target, uses, source_map=None, reason):
    """Freeze a reviewable plan and technical evidence, without modifying the Run."""
    if not isinstance(operation_id, str) or not operation_id.strip() or not isinstance(reason, str) or not reason.strip():
        raise ValueError("delivery operation_id and reason are required")
    output = require_external_write(output)
    if output.exists():
        raise ValueError("delivery output must be a new directory; plans are immutable")
    files = EvidenceFiles()
    author_file, author = files.json(author_path)
    controller_file, controller = files.json(controller_path)
    if controller.get("validation_policy") != PRODUCTION_POLICY:
        raise ValueError("delivery requires an explicit production-v1 controller")
    provenance = revalidate_provenance(controller)
    if (author["project_id"] != controller["project_id"] or author["revision"] != controller["document_revision"]
            or document_hash(author) != controller["document_hash"]):
        raise ValueError("delivery author does not match Controller")
    view = _view(files.path(run_directory))
    used = _refs(uses)
    if not used or any(target not in view.validator.objects for target in used):
        raise ValueError("delivery requires explicit existing Run input refs")
    targets = [key(target) for target in (author_target, evidence_target, deck_target)]
    if len({target[0] for target in targets}) != len(targets):
        raise ValueError("author, evidence and deck require distinct object IDs")
    source_map = source_map or {}
    _source_closure(author, author_file, view, used, source_map)
    deck_file, deck_bytes = files.read(controller["artifact"]["path"])
    technical = _technical_declarations(files, controller, provenance)
    evidence_bytes = _technical_bundle(files, technical, controller, provenance)
    entries = [
        {"role": "author", "target": ref(targets[0]), "path": str(author_file), "sha256": sha(files.reader.observed[author_file]), "uses": uses},
        {"role": "evidence", "target": ref(targets[1]), "path": str(output / "evidence.zip"), "sha256": sha(evidence_bytes), "uses": [ref(targets[0])]},
        {"role": "deck", "target": ref(targets[2]), "path": str(deck_file), "sha256": sha(deck_bytes), "uses": [ref(targets[0]), ref(targets[1])]},
    ]
    plan = {"version": VERSION, "operation_id": operation_id, "reason": reason, "run_directory": str(view.directory),
            "run_id": view.record["run_id"], "author_path": str(author_file), "controller_path": str(controller_file),
            "controller_sha256": sha(files.reader.observed[controller_file]), "author_hash": document_hash(author),
            "binding_sha256": provenance["binding_sha256"], "source_map": source_map, "entries": entries}
    plan["plan_sha256"] = document_hash(plan)
    files.finish()
    view.validator.stable()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir()
    # No authoritative domain pointer changes here. If publication fails, retain
    # this uniquely created partial plan directory for inspection.
    exclusive(output / "evidence.zip", evidence_bytes)
    exclusive(output / "plan.json", encoded(plan))
    return {"plan": str(output / "plan.json"), "plan_sha256": plan["plan_sha256"],
            "run_record_sha256": sha(view.raw), "registered": False, "content_review": "not_performed"}


def _load(plan_path):
    files = EvidenceFiles()
    path, plan = files.json(plan_path)
    digest = plan.get("plan_sha256")
    body = {k: v for k, v in plan.items() if k != "plan_sha256"}
    if plan.get("version") != VERSION or digest != document_hash(body):
        raise ValueError("delivery plan identity changed")
    entries = plan.get("entries")
    if (not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries)
            or [e.get("role") for e in entries] != list(ROLES)):
        raise ValueError("delivery plan requires author/evidence/deck order")
    targets = [key(e["target"]) for e in entries]
    if len({target[0] for target in targets}) != 3:
        raise ValueError("delivery targets must have distinct IDs")
    for entry in entries:
        _refs(entry["uses"])
    if (not entries[0]["uses"] or _refs(entries[1]["uses"]) != [targets[0]]
            or set(_refs(entries[2]["uses"])) != {targets[0], targets[1]}):
        raise ValueError("delivery dependencies must be inputs -> author -> evidence, then author + evidence -> deck")
    files.finish()
    return path, plan


def _inspect(plan, view, *, acceptance=False):
    files = EvidenceFiles()
    author_path, author = files.json(plan["author_path"])
    ctrl_path, controller = files.json(plan["controller_path"])
    if sha(files.reader.observed[ctrl_path]) != plan["controller_sha256"]:
        raise ValueError("Controller changed after plan freeze; prepare a new explicit plan")
    if controller.get("validation_policy") != PRODUCTION_POLICY:
        raise ValueError("delivery policy is not production-v1")
    provenance = revalidate_provenance(controller)
    if provenance["binding_sha256"] != plan["binding_sha256"] or document_hash(author) != plan["author_hash"]:
        raise ValueError("delivery author or production binding changed")
    if (author["project_id"] != controller["project_id"] or author["revision"] != controller["document_revision"]
            or document_hash(author) != controller["document_hash"]):
        raise ValueError("delivery author does not match Controller")
    if view.record["run_id"] != plan["run_id"]:
        raise ValueError("delivery Run identity mismatch")
    _source_closure(author, Path(plan["author_path"]), view, _refs(plan["entries"][0]["uses"]), plan["source_map"])
    deck_path, deck_raw = files.read(controller["artifact"]["path"])
    for entry, expected_path, expected_raw in ((plan["entries"][0], author_path, files.reader.observed[author_path]),
                                              (plan["entries"][2], deck_path, deck_raw)):
        if files.path(entry["path"]) != expected_path or entry["sha256"] != sha(expected_raw):
            raise ValueError(f"delivery {entry['role']} entry differs from actual production object")
    technical = _technical_declarations(files, controller, provenance)
    expected_manifest, _ = _technical_members(files, technical, controller, provenance)
    states = []
    for entry in plan["entries"]:
        path, raw = files.read(entry["path"])
        if sha(raw) != entry["sha256"]:
            raise ValueError(f"delivery {entry['role']} bytes changed")
        if entry["role"] == "evidence":
            if inspect_bundle(raw) != expected_manifest:
                raise ValueError("current technical evidence differs from frozen delivery bundle")
        target = key(entry["target"])
        obj = view.validator.objects.get(target)
        registered = obj is not None
        if registered:
            actual = obj[0]
            if (view.validator.kinds[target[0]] != "artifact" or actual.get("content_hash") != entry["sha256"]
                    or set(_refs(actual.get("uses", []))) != set(_refs(entry["uses"]))
                    or view.file_fingerprint(actual["ref"]) != entry["sha256"]):
                raise ValueError(f"delivery target conflicts with existing Run object: {entry['role']}")
        elif target[0] in view.validator.kinds and view.validator.kinds[target[0]] != "artifact":
            raise ValueError("delivery target ID belongs to another Run object kind")
        selected = view.selected.get(target[0], {}).get("target") == entry["target"]
        states.append({"role": entry["role"], "target": entry["target"], "registered": registered, "selected": selected})
    release = evaluate_release(controller, author)
    if acceptance and not release.get("production_ready"):
        raise ValueError("Run acceptance requires current production-ready Controller evidence")
    for observed in provenance["files"]:
        path, raw = files.read(observed["path"], allow_empty=True)
        if sha(raw) != observed["sha256"]:
            raise ValueError("production evidence changed while reading")
    for path, raw in files.reader.observed.items():
        if view.validator.capture(path) != raw:
            raise ValueError("delivery evidence changed while reading")
    files.finish()
    view.validator.stable()
    return {"operation_id": plan["operation_id"], "plan_sha256": plan["plan_sha256"],
            "run_id": view.record["run_id"], "run_record_sha256": sha(view.raw), "steps": states,
            "next_registration": next((s["role"] for s in states if not s["registered"]), None),
            "controller": release, "acceptances": view.summary()["acceptances"],
            "content_review": "not_performed_by_delivery", "scope": "observed serial state; no cross-domain atomic transaction"}


def recover(plan_path):
    """Read actual domain state; a missing/stale receipt never invents progress."""
    _, plan = _load(plan_path)
    return _inspect(plan, _view(plan["run_directory"]))


def recorded_progress(plan_path):
    """Report partial committed facts after a refusal, without currentness claims."""
    _, plan = _load(plan_path)
    view = _view(plan["run_directory"])
    entries = []
    for item in plan["entries"]:
        target = key(item["target"])
        obj = view.validator.objects.get(target)
        state = "absent"
        if obj is not None:
            actual = obj[0]
            state = "registered" if (view.validator.kinds[target[0]] == "artifact"
                and actual.get("content_hash") == item["sha256"]
                and set(_refs(actual.get("uses", []))) == set(_refs(item["uses"]))
                and view.file_fingerprint(actual["ref"]) == item["sha256"]) else "conflict"
        entries.append({"role": item["role"], "target": item["target"], "recorded_state": state})
    view.validator.stable()
    return {"scope": "actual Run registrations only; source/evidence currentness not established", "steps": entries,
            "run_record_sha256": sha(view.raw)}


def step(plan_path, *, expected_plan_sha256, expected_run_sha256, action, role=None,
         acceptance_id=None, check_ids=(), receipt_path=None):
    path, plan = _load(plan_path)
    if plan["plan_sha256"] != expected_plan_sha256:
        raise ValueError("stale expected delivery plan SHA-256")
    if action not in {"register", "select", "accept"}:
        raise ValueError("delivery action must be register, select or accept")
    view = _view(plan["run_directory"])
    if sha(view.raw) != expected_run_sha256:
        raise ValueError("stale expected delivery Run SHA-256")
    status = _inspect(plan, view, acceptance=action == "accept")
    chosen = "deck" if action == "accept" else role or status["next_registration"]
    if chosen not in ROLES:
        raise ValueError("explicit role required when all registrations already exist")
    entry = next(e for e in plan["entries"] if e["role"] == chosen)
    progress = next(s for s in status["steps"] if s["role"] == chosen)
    if receipt_path is not None:
        receipt_path = require_external_write(receipt_path)
        if receipt_path.exists():
            raise ValueError("delivery step receipt must be a new file")
    target = key(entry["target"])
    if action == "register" and progress["registered"] or action == "select" and progress["selected"]:
        status.update(action=action, role=chosen, committed=False, already_applied=True)
        return status
    arguments = {"reason": plan["reason"]}
    if action == "register":
        if chosen != status["next_registration"]:
            raise ValueError("register the next unresolved delivery step in order")
        arguments.update(kind="artifact", identity=target[0], revision=target[1], file=Path(entry["path"]), uses=_refs(entry["uses"]))
    elif action == "select":
        if not progress["registered"]:
            raise ValueError("register delivery object before selection")
        arguments["target"] = target
    else:
        if not acceptance_id or not check_ids:
            raise ValueError("acceptance requires explicit ID and already existing actual Run Check IDs")
        if not progress["registered"] or not all(s["selected"] for s in status["steps"]):
            raise ValueError("select the registered author, technical evidence and deck before acceptance")
        old = next((a for a in view.state["acceptances"] if a["id"] == acceptance_id), None)
        if old is not None:
            context, evidence = view.evidence(target, check_ids)
            if (old["target"] == entry["target"] and old["check_ids"] == list(check_ids)
                    and old["context_sha256"] == context and old["evidence_sha256"] == evidence):
                status.update(action=action, role=chosen, committed=False, already_applied=True)
                return status
            raise ValueError("acceptance identity already exists for different or stale evidence")
        arguments.update(target=target, acceptance_id=acceptance_id, check_ids=check_ids)

    def precondition(locked_view):
        _, current = _load(path)
        if current != plan:
            raise ValueError("delivery plan changed before commit")
        locked_view.validator.capture(path)
        _inspect(plan, locked_view, acceptance=action == "accept")

    result = mutate(plan["run_directory"], expected_run_sha256, action, precondition=precondition, **arguments)
    try:
        status = recover(path)
        status.update(action=action, role=chosen, committed=result["committed"], already_applied=False)
        if receipt_path is not None:
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            exclusive(receipt_path, encoded(status))
        return status
    except (ValueError, OSError) as exc:
        raise ValueError(f"Run step was committed; recover actual Run state, no rollback: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    for name in ("output", "run", "author", "controller"):
        create.add_argument("--" + name, required=True, type=Path)
    create.add_argument("--operation-id", required=True)
    create.add_argument("--reason", required=True)
    for name in ROLES:
        create.add_argument("--" + name + "-target", required=True, type=parse_changed)
    create.add_argument("--uses", required=True, action="append", type=parse_changed)
    create.add_argument("--source-map", action="append", default=[], help="author-source-id=Run-source-id@revision")
    inspect = commands.add_parser("recover")
    inspect.add_argument("plan", type=Path)
    update = commands.add_parser("step")
    update.add_argument("plan", type=Path)
    update.add_argument("--expect-plan-sha256", required=True)
    update.add_argument("--expect-run-sha256", required=True)
    update.add_argument("--action", choices=("register", "select", "accept"), required=True)
    update.add_argument("--role", choices=ROLES)
    update.add_argument("--acceptance-id")
    update.add_argument("--check", action="append", default=[])
    update.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            source_map = {}
            for item in args.source_map:
                source, target = item.split("=", 1)
                if source in source_map:
                    raise ValueError("duplicate source mapping")
                source_map[source] = ref(parse_changed(target))
            result = prepare(args.output, operation_id=args.operation_id, run_directory=args.run, author_path=args.author,
                             controller_path=args.controller, author_target=ref(args.author_target), evidence_target=ref(args.evidence_target),
                             deck_target=ref(args.deck_target), uses=[ref(t) for t in args.uses], source_map=source_map, reason=args.reason)
        elif args.command == "recover":
            result = recover(args.plan)
        else:
            result = step(args.plan, expected_plan_sha256=args.expect_plan_sha256, expected_run_sha256=args.expect_run_sha256,
                          action=args.action, role=args.role, acceptance_id=args.acceptance_id, check_ids=args.check, receipt_path=args.receipt)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, argparse.ArgumentTypeError) as exc:
        failure = {"valid": False, "error": str(exc), "content_review": "not_performed_by_delivery"}
        if getattr(args, "plan", None) is not None:
            try:
                failure["recorded_progress"] = recorded_progress(args.plan)
            except (ValueError, OSError, KeyError, TypeError) as progress_error:
                failure["progress_unavailable"] = str(progress_error)
        print(json.dumps(failure, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
