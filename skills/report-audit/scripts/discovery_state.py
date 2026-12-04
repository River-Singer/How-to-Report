#!/usr/bin/env python3
"""Explicit BD snapshots and handoff; no agent loop or semantic decisions."""
from __future__ import annotations
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT))
from validate_run import REMOTE_SCHEMES, unique_keys
from write_boundary import require_external_write
from run_store import LOCK, ObservedValidator, encoded, exclusive, no_links, sha
from discovery_graph import public_question, render_outputs

PACKAGE = SCRIPT.parent
HEX = re.compile(r"[0-9a-f]{64}")


def read_json(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def exact(value):
    if (not isinstance(value, dict) or set(value) != {"id", "revision"}
            or not isinstance(value["id"], str) or not value["id"].strip()
            or type(value["revision"]) is not int or value["revision"] < 1):
        raise ValueError("expected exact id/revision")
    return value["id"], value["revision"]


def destination(path):
    return require_external_write(path, (PACKAGE,))


def local_input(path):
    # Reuse path policy to reject devices/links; this function does not write.
    path = Path(path)
    if not path.is_absolute():
        path = Path.cwd() / path
    if str(path).startswith(("\\\\", "//")) or ".." in path.parts:
        raise ValueError("source must be a regular local file without parent traversal")
    for component in path.parts:
        if component != path.anchor and (":" in component or re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", component.rstrip(" ."))):
            raise ValueError("source path contains device name or alternate stream")
    path = no_links(path)
    if not path.is_file():
        raise ValueError("source must be an existing regular file")
    return path


def source_record(identity, revision, origin, raw, relative_path, uses):
    return {"id": identity, "revision": revision, "ref": relative_path, "content_hash": sha(raw),
            "uses": uses, "origin": {"path": str(origin), "filename": origin.name}}


def owned_locator(directory, value):
    """Use the validator's local locator semantics, then enforce writer paths."""
    if not isinstance(value, str) or not value.strip() or urlsplit(value).scheme:
        raise ValueError("invalid local semantic_ref")
    path = Path(unquote(value.split("#", 1)[0]))
    if path.is_absolute():
        raise ValueError("semantic_ref must be Run-relative")
    path = destination(directory / path)
    if not path.is_relative_to(directory):
        raise ValueError("semantic_ref escapes Run")
    return path


class Snapshot:
    def __init__(self, directory):
        self.directory = no_links(directory).resolve(strict=True)
        self.validator = ObservedValidator(self.directory)
        result = self.validator.run()
        if not result["valid"]:
            raise ValueError("invalid Run: " + "; ".join(result["errors"]))
        self.raw = self.validator.observed[self.directory / "run.json"]
        self.run = read_json(self.raw)
        if self.run["mode"] == "audit":
            raise ValueError("BD does not mutate or resume audit Runs")
        self.semantic_path = owned_locator(self.directory, self.run["semantic_ref"]) if "semantic_ref" in self.run else None
        self.semantic = (read_json(self.validator.observed[self.semantic_path])
                         if "semantic_ref" in self.run else
                         {"contract_version": "0.1", "run_id": self.run["run_id"], "nodes": []})
        self.validator.stable()

    def fingerprint(self):
        # Names are Run-relative where possible; remote locators stay declarations.
        files = {p.relative_to(self.directory).as_posix() if p.is_relative_to(self.directory) else str(p): sha(data)
                 for p, data in self.validator.observed.items()}
        return sha(encoded(files))

    def summary(self):
        return {"valid": True, "scope": "structure_and_recorded_bytes_only",
                "run_id": self.run["run_id"], "work_status": self.run["work_status"],
                "run_record_sha256": sha(self.raw), "inputs_sha256": self.fingerprint(),
                "semantic_ref": self.run.get("semantic_ref"), "bd": self.semantic.get("bd"),
                "content_work": "not_performed_by_this_command",
                "origin_currentness": "not_assessed"}


class CandidateValidator(ObservedValidator):
    def __init__(self, directory, files):
        super().__init__(directory)
        self.files = {(directory / name).resolve(): data for name, data in files.items()}

    def capture(self, path):
        path = Path(path).resolve()
        if path in self.files:
            return self.files[path]
        return super().capture(path)

    def file_ref(self, value, where, owned=True):
        if isinstance(value, str) and value in {p.relative_to(self.directory).as_posix() for p in self.files}:
            return (self.directory / value).resolve()
        return super().file_ref(value, where, owned)


def validate_candidate(directory, files):
    validator = CandidateValidator(directory, files)
    result = validator.run()
    if not result["valid"]:
        raise ValueError("invalid candidate: " + "; ".join(result["errors"]))
    return validator


def history(snapshot):
    """Follow published predecessor pointers only; missing export history is explicit."""
    entries, seen = [], set()
    run, semantic = snapshot.run, snapshot.semantic
    result = {"complete": False, "entries": entries, "scope": "checkpoint_pointer_chain_and_change_records_only"}
    expected_checkpoint = None
    while True:
        ref = run.get("semantic_ref")
        if ref is None:
            if expected_checkpoint not in (None, 0):
                result["boundary"] = "unavailable history: predecessor checkpoint sequence mismatch"
            else:
                result.update(complete=True, boundary="pre-BD Run without semantic")
            break
        try:
            semantic_path = owned_locator(snapshot.directory, ref)
            if semantic_path in seen:
                result["boundary"] = "cycle in checkpoint predecessor chain"
                break
            seen.add(semantic_path)
            if "bd" not in semantic:
                if expected_checkpoint not in (None, 0):
                    raise ValueError("predecessor checkpoint sequence mismatch")
                result.update(complete=True, boundary="pre-BD semantic; no further BD history promised")
                break
            bd = semantic["bd"]
            if not isinstance(bd, dict) or bd.get("version") != "0.1" or type(bd.get("checkpoint")) is not int or bd["checkpoint"] < 1:
                raise ValueError("invalid predecessor BD metadata")
            change = bd.get("change")
            if (not isinstance(change, dict) or set(change) != {"reason", "changed_refs"}
                    or not isinstance(change["reason"], str) or not change["reason"].strip()
                    or not isinstance(change["changed_refs"], list)):
                raise ValueError("invalid predecessor change record")
            for changed in change["changed_refs"]:
                if not isinstance(changed, dict):
                    raise ValueError("invalid predecessor changed_ref")
                exact({k: changed.get(k) for k in ("id", "revision")})
                if "locator" in changed and (not isinstance(changed["locator"], str) or not changed["locator"].strip()):
                    raise ValueError("invalid predecessor changed_ref locator")
            if expected_checkpoint is not None and bd["checkpoint"] != expected_checkpoint:
                raise ValueError("predecessor checkpoint sequence mismatch")
            entries.append({"checkpoint": bd["checkpoint"], "semantic_ref": ref, "change": change})
            previous = destination(semantic_path.parent / "previous-run.json")
            if not previous.exists():
                if bd["checkpoint"] == 1:
                    result.update(complete=True, boundary="initial BD checkpoint")
                else:
                    result["boundary"] = "missing predecessor: " + previous.relative_to(snapshot.directory).as_posix()
                break
            run = read_json(snapshot.validator.capture(previous))
            if not isinstance(run, dict) or run.get("run_id") != snapshot.run["run_id"] or run.get("contract_version") != "0.1":
                raise ValueError("predecessor Run identity/version mismatch")
            older = run.get("semantic_ref")
            expected_checkpoint = bd["checkpoint"] - 1
            if older is None:
                semantic = {}
                continue
            path = owned_locator(snapshot.directory, older)
            semantic = read_json(snapshot.validator.capture(path))
            if not isinstance(semantic, dict) or semantic.get("run_id") != snapshot.run["run_id"] or semantic.get("contract_version") != "0.1":
                raise ValueError("predecessor semantic identity/version mismatch")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            result["boundary"] = "unavailable history: " + str(exc)
            break
    return result


def rendered_snapshot(snapshot):
    digest = sha(snapshot.validator.observed[snapshot.semantic_path]) if snapshot.semantic_path else None
    objects = {identity: record for identity, (record, _) in snapshot.validator.objects.items()}
    return render_outputs(snapshot.run, snapshot.semantic, sha(snapshot.raw), digest, history(snapshot), objects)


def views(snapshot):
    return rendered_snapshot(snapshot)[0]


def render(snapshot):
    return views(snapshot)["discovery.md"]


def write_view(directory):
    directory = destination(directory)
    snapshot = Snapshot(directory)
    outputs, status, review, focus = rendered_snapshot(snapshot)  # Layout outside the short writer lock.
    paths = {name: destination(directory / name) for name in outputs}
    for name, path in paths.items():
        if snapshot.run.get("notes_ref") == name or path.resolve() in snapshot.validator.observed:
            raise ValueError(name + " is registered; use a new explicit version instead")
    lock = directory / LOCK
    handle = lock.open("xb")
    temporary = []
    try:
        with handle:
            handle.write(b"BD view writer; do not remove while active\n")
        snapshot.validator.stable()
        for name, raw in outputs.items():
            path = destination(directory / (".view-" + uuid.uuid4().hex + ".tmp"))
            temporary.append((path, paths[name]))
            exclusive(path, raw)
        snapshot.validator.stable()
        for source, target in temporary:
            os.replace(source, target)
        return {"view": str(paths["discovery.md"]), "question_output": status, "mandate_review": review,
                "focus_review": focus,
                "views": {n: str(p) for n, p in paths.items() if n.startswith("discovery.")},
                "working_papers": {n: str(p) for n, p in paths.items() if n.startswith("discovery-ledger.")},
                "semantic_ref": snapshot.run.get("semantic_ref")}
    finally:
        for path, _ in temporary:
            if path.exists():
                path.unlink()
        lock.unlink()


def init(directory, run_id, context=None, *, context_file=None):
    if (context is None) == (context_file is None):
        raise ValueError("supply exactly one of context or context_file")
    sources, files, uses = [], {}, []
    if context_file is not None:
        origin = local_input(context_file)
        raw = origin.read_bytes()
        context = raw.decode("utf-8-sig")
        if "\x00" in context:
            raise ValueError("context file must contain UTF-8 text")
        location = "checkpoints/0001/context-source.txt"
        files[location] = raw
        uses.append({"id": "bd-context-source", "revision": 1})
        sources.append(source_record("bd-context-source", 1, origin, raw, location, []))
    if not isinstance(run_id, str) or not run_id.strip() or not isinstance(context, str) or not context.strip():
        raise ValueError("nonempty run ID and actual context are required")
    directory = destination(directory)
    if directory.exists() or not directory.parent.is_dir():
        raise ValueError("new Run requires a missing destination and existing parent")
    semantic_ref = "checkpoints/0001/semantic.json"
    ref = {"id": "bd-context", "revision": 1}
    semantic = {"contract_version": "0.1", "run_id": run_id,
        "nodes": [{**ref, "kind": "context", "text": context, "status": "proposed", "uses": uses}],
        "bd": {"version": "0.1", "checkpoint": 1, "owned_ids": ["bd-context"],
               "context_ref": ref, "focus_refs": [ref], "next_refs": [],
               "change": {"reason": "Explicit initialization; context supplied by caller, not verified", "changed_refs": [ref]}}}
    run = {"contract_version": "0.1", "run_id": run_id, "mode": "analyze-first", "work_status": "in_progress",
           "sources": sources, "artifacts": [], "checks": [], "semantic_ref": semantic_ref}
    files.update({semantic_ref: encoded(semantic), "run.json": encoded(run)})
    validate_candidate(directory, files)
    files["checkpoints/0001/manifest.json"] = files["run.json"]
    with tempfile.TemporaryDirectory(prefix=".bd-init-", dir=directory.parent) as stage:
        staged_run = Path(stage) / "run"
        for name, raw in files.items():
            path = staged_run / name
            path.parent.mkdir(parents=True, exist_ok=True)
            exclusive(path, raw)
        if directory.exists():
            raise ValueError("new Run destination already exists")
        staged_run.rename(directory)
    result = Snapshot(directory).summary()
    try:
        result.update(write_view(directory))
    except (OSError, ValueError) as exc:
        result["view_pending"] = str(exc)
    return result


def make_candidate(snapshot, proposal, folder):
    if not isinstance(proposal, dict) or set(proposal) - {"owned_ids", "nodes", "sources", "bd", "selections"} or not {"owned_ids", "nodes", "sources", "bd"} <= set(proposal):
        raise ValueError("proposal requires owned_ids, nodes, sources, bd only")
    owned = proposal["owned_ids"]
    if (not isinstance(owned, list) or any(not isinstance(x, str) or not x.strip() for x in owned)
            or len(set(owned)) != len(owned)):
        raise ValueError("owned_ids must be distinct nonempty IDs")
    run, sem = deepcopy(snapshot.run), deepcopy(snapshot.semantic)
    previous_owned = set(sem.get("bd", {}).get("owned_ids", []))
    for identity in owned:
        if identity in snapshot.validator.kinds and identity not in previous_owned:
            raise ValueError("cannot take over an existing non-BD identity: " + identity)
    if not previous_owned <= set(owned):
        raise ValueError("must retain previously owned identities")
    if not isinstance(proposal["nodes"], list) or not isinstance(proposal["sources"], list):
        raise ValueError("nodes and sources must be arrays")
    added = []
    for node in proposal["nodes"]:
        if not isinstance(node, dict):
            raise ValueError("node must be an object")
        key = exact({k: node.get(k) for k in ("id", "revision")})
        if key[0] not in owned:
            raise ValueError("new node must be explicitly owned")
        revisions = [n["revision"] for n in sem["nodes"] if n["id"] == key[0]]
        if key[1] != (max(revisions) + 1 if revisions else 1):
            raise ValueError("node revision must append the next immutable version")
        if node.get("kind") == "analysis_step":
            try:
                public_question(node.get("text"))
            except ValueError as exc:
                raise ValueError(f"analysis_step {key[0]}@{key[1]}: {exc}") from exc
        sem["nodes"].append(deepcopy(node))
        added.append({"id": key[0], "revision": key[1]})
    files = {}
    for index, entry in enumerate(proposal["sources"]):
        if not isinstance(entry, dict) or set(entry) - {"id", "revision", "file", "uses"} or "file" not in entry:
            raise ValueError("source requires id/revision/file and optional uses")
        key = exact({k: entry.get(k) for k in ("id", "revision")})
        if key in snapshot.validator.objects or (key[0] in snapshot.validator.kinds and snapshot.validator.kinds[key[0]] != "source"):
            raise ValueError("duplicate source or cross-kind identity")
        revisions = [x["revision"] for x in run["sources"] if x["id"] == key[0]]
        if key[1] != (max(revisions) + 1 if revisions else 1):
            raise ValueError("source revision must append next version")
        origin = local_input(entry["file"])
        raw = snapshot.validator.capture(origin)
        name = folder + f"/sources/{index:04}.bin"
        files[name] = raw
        run["sources"].append(source_record(*key, origin, raw, name, entry.get("uses", [])))
    bd = deepcopy(proposal["bd"])
    required_bd = {"context_ref", "focus_refs", "next_refs", "change"}
    allowed_bd = required_bd | {"frame_ref"}
    if not isinstance(bd, dict) or not required_bd <= set(bd) or set(bd) - allowed_bd:
        raise ValueError("bd proposal requires context_ref/focus_refs/next_refs/change (frame_ref optional)")
    change = bd.get("change")
    if not isinstance(change, dict) or change.get("changed_refs") != added:
        raise ValueError("changed_refs must match appended nodes in order")
    bd.update(version="0.1", checkpoint=sem.get("bd", {}).get("checkpoint", 0) + 1, owned_ids=owned)
    sem["bd"] = bd
    # Explicit synchronized choices use the existing version_state authority.
    # No automatic selection and no copied/new acceptance claims.
    choices = proposal.get("selections", [])
    if not isinstance(choices, list):
        raise ValueError("selections must be an array")
    if choices:
        state = run.get("version_state")
        if (not isinstance(state, dict) or set(state) != {"version", "selections", "acceptances"}
                or state.get("version") != "0.1" or not isinstance(state.get("selections"), list)
                or not isinstance(state.get("acceptances"), list)):
            raise ValueError("synchronized selections require an existing version_state 0.1")
        available = {(n["id"], n["revision"]) for n in sem["nodes"]}
        seen = set()
        for choice in choices:
            key = exact(choice)
            if key not in available or key[0] not in owned or key[0] in seen:
                raise ValueError("selection must uniquely name an owned semantic version")
            seen.add(key[0])
            state["selections"].append({"decision_id": uuid.uuid4().hex, "target": choice,
                                         "reason": bd["change"]["reason"]})
    run["semantic_ref"] = folder + "/semantic.json"
    run["work_status"] = "in_progress"
    files[run["semantic_ref"]] = encoded(sem)
    files["run.json"] = encoded(run)
    return run, sem, files


def commit(directory, proposal_path, expected, expected_inputs):
    if not all(isinstance(h, str) and HEX.fullmatch(h) for h in (expected, expected_inputs)):
        raise ValueError("inspect first; both expected SHA-256 values are required")
    directory = destination(directory)
    snapshot = Snapshot(directory)
    if sha(snapshot.raw) != expected or snapshot.fingerprint() != expected_inputs:
        raise ValueError("stale expected Run/input fingerprint; inspect and reconcile")
    proposal_raw = snapshot.validator.capture(local_input(proposal_path))
    proposal = read_json(proposal_raw)
    number = snapshot.semantic.get("bd", {}).get("checkpoint", 0) + 1
    folder = f"checkpoints/{number:04}-" + uuid.uuid4().hex
    run, sem, files = make_candidate(snapshot, proposal, folder)
    candidate = validate_candidate(directory, files)
    targets = [destination(directory / name) for name in [*files, folder + "/manifest.json", folder + "/previous-run.json"]]
    lock_path = no_links(directory / LOCK)
    handle = lock_path.open("xb")
    committed = False
    temporary = None
    try:
        with handle:
            handle.write(b"BD checkpoint writer; do not remove while active\n")
        snapshot.validator.stable()
        candidate.stable()
        for name, data in files.items():
            if name == "run.json":
                continue
            path = destination(directory / name)
            path.parent.mkdir(parents=True, exist_ok=True)
            exclusive(path, data)
        checkpoint = directory / folder
        exclusive(checkpoint / "manifest.json", files["run.json"])
        exclusive(checkpoint / "previous-run.json", snapshot.raw)
        temporary = destination(directory / (".run-" + uuid.uuid4().hex + ".tmp"))
        exclusive(temporary, files["run.json"])
        snapshot.validator.stable()
        candidate.stable()
        os.replace(temporary, directory / "run.json")
        temporary = None
        committed = True
    except (ValueError, OSError) as exc:
        raise ValueError(str(exc) + ("; state was committed" if committed else "; no state commit; orphan candidates retained")) from exc
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        lock_path.unlink()
    result = Snapshot(directory).summary()
    result["committed"] = True
    try:
        result.update(write_view(directory))
    except (ValueError, OSError) as exc:
        result["view_pending"] = str(exc)
    return result


def export(directory, output):
    snapshot = Snapshot(directory)
    output = destination(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("handoff requires missing destination and existing parent")
    declared_runs = [snapshot.run]
    if snapshot.semantic.get("bd"):
        manifest = snapshot.semantic_path.parent / "manifest.json"
        manifest_bytes = snapshot.validator.capture(manifest)
        frozen = validate_candidate(snapshot.directory, {"run.json": manifest_bytes})
        for path in frozen.observed:
            snapshot.validator.capture(path)
        frozen.stable()
        declared_runs.append(read_json(manifest_bytes))
    files = {}
    for path, data in snapshot.validator.observed.items():
        if not path.is_relative_to(snapshot.directory):
            raise ValueError("external local reference must first be registered as a Run snapshot: " + str(path))
        relative = path.relative_to(snapshot.directory).as_posix()
        destination(output / relative)
        files[relative] = data
    # Cover every carried manifest with the validator's case-insensitive locator policy.
    remote = list(dict.fromkeys(
        asset["ref"] for run in declared_runs for asset in run["sources"] + run["artifacts"]
        if urlsplit(asset["ref"]).scheme.lower() in REMOTE_SCHEMES
    ))
    manifest = {"version": "0.1", "run_id": snapshot.run["run_id"], "run_sha256": sha(snapshot.raw),
                "semantic_ref": snapshot.run.get("semantic_ref"), "self_contained": not remote,
                "history_included": False, "history_scope": "current dependency closure; predecessor chain not copied",
                "unfetched_locators": remote, "files": {k: sha(v) for k, v in sorted(files.items())}}
    snapshot.validator.stable()
    output.mkdir()
    for name, raw in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        exclusive(path, raw)
    exclusive(output / "handoff-manifest.json", encoded(manifest))
    snapshot.validator.stable()
    return {"output": str(output), "self_contained": not remote, "files": len(files), "unfetched_locators": remote,
            "history_included": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "inspect", "commit", "view", "export"):
        sub = subs.add_parser(name)
        sub.add_argument("directory", type=Path)
        if name == "init":
            sub.add_argument("--run-id", required=True)
            commission = sub.add_mutually_exclusive_group(required=True)
            commission.add_argument("--context")
            commission.add_argument("--context-file", type=Path, help="保存原委托 UTF-8 文本及其原始字节")
        elif name == "commit":
            sub.add_argument("--proposal", type=Path, required=True)
            sub.add_argument("--expect-run-sha256", required=True)
            sub.add_argument("--expect-inputs-sha256", required=True)
        elif name == "export":
            sub.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            result = init(args.directory, args.run_id, args.context, context_file=args.context_file)
        elif args.command == "inspect":
            result = Snapshot(args.directory).summary()
        elif args.command == "commit":
            result = commit(args.directory, args.proposal, args.expect_run_sha256, args.expect_inputs_sha256)
        elif args.command == "view":
            result = write_view(args.directory)
        else:
            result = export(args.directory, args.output)
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.stderr.buffer.write(("ERROR: " + str(exc) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
