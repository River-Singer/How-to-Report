"""Bind a scoped author plan and an auditor's recorded findings to local evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import unquote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_run import unique_keys, validate_run
from write_boundary import require_external_write


SCHEMA = "htr.audit-handoff/1"
EXPOSURES = ("body_only", "author_material_seen", "recheck", "unknown")


def required(condition, message):
    if not condition:
        raise ValueError(message)


def string(record, key):
    value = record.get(key)
    required(isinstance(value, str) and value.strip(), f"missing text: {key}")
    return value


def rows(record, key):
    values = record.get(key)
    required(isinstance(values, list) and all(isinstance(v, dict) for v in values),
             f"expected array of objects: {key}")
    return values


def exact(record):
    required(isinstance(record, dict), "expected an object with id and revision")
    revision = record.get("revision")
    required(type(revision) is int and revision > 0, "expected positive integer revision")
    return string(record, "id"), revision


def local(path, base=None):
    path = Path(path)
    required(not str(path).startswith(("\\\\", "//")), "expected a local file")
    return ((base or Path.cwd()) / path).resolve(strict=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(path):
    path = local(path)
    return {"path": str(path), "sha256": digest(path.read_bytes())}


def read(path, kind=None):
    path = local(path)
    data = path.read_bytes()
    record = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    required(isinstance(record, dict), f"expected an object in {path}")
    if kind:
        required(record.get("schema") == SCHEMA and record.get("kind") == kind,
                 f"expected {SCHEMA} {kind} in {path}")
    return record, {"path": str(path), "sha256": digest(data)}


def envelope(kind, **fields):
    return {"schema": SCHEMA, "kind": kind, **fields}


def asset(record, path):
    name, revision = exact(record)
    return {"id": name, "revision": revision, **snapshot(path)}


def audit_target(directory):
    run, _ = read(directory / "run.json")
    required(run.get("mode") == "audit" and run.get("contract_version") == "0.1",
             "expected an Audit Run 0.1")
    targets = [s for s in rows(run, "sources") if s.get("role") == "audit_target"]
    required(len(targets) == 1, "expected one source with role audit_target")
    target = run_asset(directory, targets[0])
    return run, target


def run_asset(directory, record):
    ref = string(record, "ref").split("#", 1)[0]
    required("://" not in ref, "evidence must be a local Run source")
    result = asset(record, local(unquote(ref), directory))
    required(result["sha256"] == string(record, "content_hash").lower(),
             f"changed or unbound Run source: {result['id']}")
    return result


def plan(brief_path, target_path, target_id, target_revision, previous=None, visited=(), version_bytes=None):
    brief, brief_ref = read(brief_path, "brief")
    target = asset({"id": target_id, "revision": target_revision}, target_path)
    sources = [asset(row, local(string(row, "path"), Path(brief_ref["path"]).parent))
               for row in rows(brief, "sources")]
    keys = [exact(row) for row in [target, *sources]]
    required(len(keys) == len(set(keys)), "duplicate target/source revision")
    if version_bytes is None:
        version_bytes = {}
    for row in [target, *sources]:
        identity = exact(row)
        required(version_bytes.setdefault(identity, row["sha256"]) == row["sha256"],
                 f"conflicting bytes for the same target/source revision in the plan history: {identity}")
    items = {}
    for row in rows(brief, "items"):
        identity = string(row, "id")
        required(identity not in items, f"duplicate question: {identity}")
        items[identity] = {key: string(row, key) for key in ("id", "question", "locator")}
    previous_ref = None
    if previous:
        prior, previous_ref = verify(previous, visited, version_bytes)
        old = prior["target"]
        required(old["id"] == target_id and old["revision"] <= target_revision,
                 "recheck must use the same target identity and a current revision")
        required(old["sha256"] == target["sha256"] or old["revision"] < target_revision,
                 "changed report bytes require a new target revision")
        for finding in prior["items"]:
            if finding["status"] != "pass":
                row = items.setdefault(finding["id"], {
                    "id": finding["id"], "locator": finding["locator"],
                    "question": finding["action"],
                })
                row["previous_locator"] = finding["locator"]
                row["previous_observation"] = finding["observation"]
                row["previous_status"] = finding["status"]
                row["previous_origin"] = finding["origin"]
    return envelope("plan", brief=brief_ref, goal=string(brief, "goal"), target=target,
                    sources=sources, items=list(items.values()), previous=previous_ref)


def first_read(directory, note, exposure):
    run, target = audit_target(directory)
    required(exposure in EXPOSURES, "unsupported first-read exposure")
    required(local(note).read_text(encoding="utf-8-sig").strip(), "empty first-read note")
    return envelope("first-read", run_id=string(run, "run_id"), target=target,
                    note=snapshot(note), exposure=exposure)


def findings_rows(run, directory, target, planned, findings, detail_path, sources):
    planned_items = {v["id"]: v for v in planned}
    checks = {v["id"]: v for v in run["checks"]}
    attached = {i for i, check in checks.items()
                if local(unquote(check["detail_ref"].split("#", 1)[0]), directory) == detail_path}
    registered = {exact(row): row for row in run["sources"]}
    bound = {exact(row): row for row in [target, *sources]}
    bound_ids = {identity for identity, revision in bound}
    results = {}
    for row in rows(findings, "items"):
        identity = string(row, "id")
        required(identity in attached and identity not in results,
                 f"missing, duplicate or mismatched Run check: {identity}")
        check = checks[identity]
        required(exact(check["target"]) == exact(target), f"wrong check target: {identity}")
        locator = string(check, "scope")
        if identity in planned_items:
            required(locator == planned_items[identity]["locator"], f"wrong target locator: {identity}")
        evidence = []
        for reference in rows(row, "evidence"):
            key = exact(reference)
            required(key in registered, f"unknown Run evidence: {key}")
            current = run_asset(directory, registered[key])
            required(key[0] not in bound_ids or current == bound.get(key),
                     f"Run/plan source revision or file conflict: {key}")
            evidence.append({**current, "locator": string(reference, "locator")})
        status = check["status"]
        required(evidence or status in ("not_run", "not_assessable"), f"missing evidence: {identity}")
        results[identity] = {
            "id": identity, "origin": "plan" if identity in planned_items else "auditor",
            "status": status, "locator": locator, "evidence": evidence,
            "method": check.get("method"),
            "observation": string(row, "observation"),
            "action": string(row, "action") if status != "pass" else row.get("action", ""),
        }
    required(attached == results.keys(), "findings must cover every check attached to this file")
    for identity, item in planned_items.items():
        if identity not in results:
            required(identity not in checks, f"planned check points to a different detail: {identity}")
            results[identity] = {"id": identity, "origin": "plan", "status": "not_run",
                                 "locator": item["locator"], "evidence": [],
                                 "observation": "尚无本版检查记录", "action": item["question"]}
    return list(results.values())


def check(directory, plan_path, first_path, findings_path, visited=(), version_bytes=None):
    directory = local(directory)
    validation = validate_run(directory, changed=())
    required(validation["valid"], "; ".join(validation["errors"]))
    run, target = audit_target(directory)
    bound, plan_ref = read(plan_path, "plan")
    first, first_ref = read(first_path, "first-read")
    findings, detail_ref = read(findings_path, "findings")
    required(Path(detail_ref["path"]).is_relative_to(directory), "findings must belong to Audit Run")
    required(findings.get("plan_sha256") == plan_ref["sha256"] and
             findings.get("first_read_sha256") == first_ref["sha256"],
             "findings do not match this plan or first-read receipt")
    previous = bound.get("previous")
    renewed = plan(bound["brief"]["path"], target["path"], *exact(target),
                   previous["path"] if previous else None, visited, version_bytes)
    required(bound == renewed, "stale plan: target, brief, sources or prior return changed")
    required(first == first_read(directory, first["note"]["path"], first["exposure"]),
             "first-read no longer matches the Run, target, or note")
    items = findings_rows(run, directory, target, bound["items"], findings,
                          Path(detail_ref["path"]), bound["sources"])
    return envelope("return", audit_directory=str(directory), run_id=run["run_id"],
                    target=target, plan=plan_ref, first_read=first_ref, findings=detail_ref,
                    exposure=first["exposure"],
                    items=items, independence="not_verified_by_command",
                    scope="recorded_checks_and_local_file_bytes")


def verify(path, visited=(), version_bytes=None):
    path = local(path)
    required(path not in visited, "cycle in audit return history")
    prior, receipt_ref = read(path, "return")
    rebuilt = check(prior["audit_directory"], prior["plan"]["path"],
                    prior["first_read"]["path"], prior["findings"]["path"], (*visited, path), version_bytes)
    required(prior == rebuilt, "stored return differs from current Run or evidence")
    return prior, receipt_ref


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    freeze = commands.add_parser("plan", help="freeze an author's current brief and local files")
    freeze.add_argument("brief")
    freeze.add_argument("--target", required=True)
    freeze.add_argument("--target-id", default="audit-target")
    freeze.add_argument("--target-revision", type=int, default=1)
    freeze.add_argument("--previous", help="prior audit return whose unresolved findings carry forward")
    first = commands.add_parser("first-read", help="record an already returned audience-body reading")
    first.add_argument("audit_directory", type=Path)
    first.add_argument("--note", required=True)
    first.add_argument("--exposure", choices=EXPOSURES, default="unknown")
    review = commands.add_parser("check", help="project this Run's recorded results and open questions")
    review.add_argument("audit_directory")
    for flag in ("plan", "first-read", "findings"):
        review.add_argument("--" + flag, required=True)
    for command in (freeze, first, review):
        command.add_argument("--output", required=command is not review, type=Path)
    verify_parser = commands.add_parser("verify", help="recheck an existing return before reuse")
    verify_parser.add_argument("receipt")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            result = plan(args.brief, args.target, args.target_id, args.target_revision, args.previous)
        elif args.command == "first-read":
            result = first_read(args.audit_directory, args.note, args.exposure)
        elif args.command == "check":
            result = check(args.audit_directory, args.plan, args.first_read, args.findings)
        else:
            result, _ = verify(args.receipt)
        data = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        output = getattr(args, "output", None)
        if output:
            path = require_external_write(output, (Path(__file__).resolve().parents[1],))
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(data)
            print(json.dumps({"output": str(path), "sha256": digest(data.encode("utf-8"))}))
        else:
            print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"schema": SCHEMA, "valid": False, "error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
