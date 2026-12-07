#!/usr/bin/env python3
"""Explicit, bounded BD knowledge loading; no retrieval model or agent loop."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT))
from validate_run import unique_keys

DEFAULT_CATALOG = SCRIPT.parent / "knowledge/business-discovery/catalog.json"
ID = re.compile(r"[a-z][a-z0-9-]*")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"linked/reparse knowledge path is not supported: {part}")
    if not path.is_file():
        raise ValueError(f"knowledge resource is not a regular file: {path}")
    return path


class Catalog:
    def __init__(self, path):
        self.path = regular(path)
        self.root = self.path.parent
        self.raw = self.path.read_bytes()
        data = json.loads(self.raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(data, dict) or data.get("version") != "0.1" or not isinstance(data.get("entries"), list):
            raise ValueError("unsupported knowledge catalog; expected version 0.1 and entries")
        self.entries = {}
        paths = set()
        for entry in data["entries"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not ID.fullmatch(entry["id"]):
                raise ValueError("catalog entry requires a stable lowercase id")
            name = entry["id"]
            if name in self.entries:
                raise ValueError(f"duplicate catalog id: {name}")
            for field in ("title", "summary", "path"):
                if not isinstance(entry.get(field), str) or not entry[field].strip():
                    raise ValueError(f"{name}: nonempty {field} required")
            value = entry["path"]
            p = PurePosixPath(value)
            if (p.is_absolute() or ".." in p.parts or "\\" in value or ":" in value
                    or p.as_posix() != value or p.suffix != ".md"):
                raise ValueError(f"{name}: unsafe relative Markdown path")
            if value.casefold() in paths:
                raise ValueError(f"duplicate catalog path: {value}")
            paths.add(value.casefold())
            for field in ("requires", "related"):
                refs = entry.get(field, [])
                if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs) or len(set(refs)) != len(refs):
                    raise ValueError(f"{name}: {field} must contain distinct ids")
            self.entries[name] = entry
        for name, entry in self.entries.items():
            for field in ("requires", "related"):
                for ref in entry.get(field, []):
                    if ref not in self.entries or ref == name:
                        raise ValueError(f"{name}: invalid {field} reference {ref}")
        self.order(list(self.entries))  # Reject prerequisite cycles; related may cycle.

    def order(self, names):
        result, visiting, visited = [], set(), set()
        def visit(name):
            if name not in self.entries:
                raise ValueError(f"unknown knowledge id: {name}")
            if name in visiting:
                raise ValueError(f"knowledge prerequisite cycle: {name}")
            if name in visited:
                return
            visiting.add(name)
            for ref in self.entries[name].get("requires", []):
                visit(ref)
            visiting.remove(name)
            visited.add(name)
            result.append(name)
        for name in names:
            visit(name)
        return result

    def resource(self, name):
        entry = self.entries[name]
        path = regular(self.root / entry["path"])
        if not path.resolve().is_relative_to(self.root.resolve()):
            raise ValueError("knowledge path escapes catalog root")
        raw = path.read_bytes()
        return {"id": name, "title": entry["title"], "path": entry["path"],
                "sha256": digest(raw), "text": raw.decode("utf-8-sig")}

    def stable(self):
        if self.path.read_bytes() != self.raw:
            raise ValueError("catalog changed during read; retry with current bytes")

    def load(self, names):
        ordered = self.order(names)
        documents = [self.resource(name) for name in ordered]
        for document in documents:
            if digest(regular(self.root / document["path"]).read_bytes()) != document["sha256"]:
                raise ValueError("knowledge changed during read; retry with current bytes")
        self.stable()
        return {"catalog_version": "0.1", "catalog_sha256": digest(self.raw),
                "requested_ids": names, "loaded_ids": ordered, "documents": documents,
                "selection": "explicit_ids_and_required_prerequisites_only",
                "authorization": "caller_must_have_permission_for_requested_scope",
                "semantic_quality": "not_assessed"}

    def search(self, query, *, limit=8, deep=False):
        raw_q = str(query or "").strip()
        if not raw_q:
            raise ValueError("search requires a nonempty --query")
        tokens = [t.casefold() for t in re.split(r"[\s,，、/|;；]+", raw_q) if t.strip()]
        if not tokens:
            tokens = [raw_q.casefold()]
        scored = []
        for name, entry in self.entries.items():
            title_l = entry["title"].casefold()
            summary_l = entry["summary"].casefold()
            id_l = name.casefold()
            path_l = entry["path"].casefold()
            score = 0.0
            matched = []
            body_l = None
            for tok in tokens:
                hit = False
                if tok in id_l:
                    score += 6.0
                    hit = True
                if tok in title_l:
                    score += 5.0
                    hit = True
                if tok in summary_l:
                    score += 3.5
                    hit = True
                if tok in path_l:
                    score += 2.0
                    hit = True
                if not hit and deep:
                    if body_l is None:
                        body_l = self.resource(name)["text"].casefold()
                    if tok in body_l:
                        score += 1.5
                        hit = True
                if hit:
                    matched.append(tok)
            if score > 0:
                scored.append((score, len(matched), name, entry, matched))
        scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
        self.stable()
        top = scored[:max(1, int(limit))]
        return {
            "catalog_sha256": digest(self.raw),
            "query": raw_q,
            "deep": bool(deep),
            "count": len(top),
            "total_matches": len(scored),
            "matches": [
                {
                    "id": name,
                    "title": entry["title"],
                    "path": entry["path"],
                    "summary": entry["summary"],
                    "score": round(score, 1),
                    "matched_tokens": matched,
                    "requires": entry.get("requires", []),
                    "related": entry.get("related", []),
                }
                for score, _, name, entry, matched in top
            ],
            "next_step": "Load 1-2 selected units with `discovery_context.py load --id <id>` (never dump all disciplines at once).",
        }


def run_context(directory, refs):
    from discovery_state import Snapshot
    snapshot = Snapshot(Path(directory))
    summary = snapshot.summary()
    bd = summary.get("bd")
    if not isinstance(bd, dict):
        raise ValueError("Run has no declared BD frontier")
    selected = [bd["context_ref"]]
    if bd.get("frame_ref"):
        selected.append(bd["frame_ref"])
    selected.extend([*bd["focus_refs"], *bd["next_refs"]])
    if bd.get("frame_ref"):
        frame_pair = (bd["frame_ref"]["id"], bd["frame_ref"]["revision"])
        for node in snapshot.semantic["nodes"]:
            of = node.get("record", {}).get("open_fork") if isinstance(node.get("record"), dict) else None
            if (isinstance(of, dict) and of.get("status") == "open"
                    and isinstance(of.get("frame_ref"), dict)
                    and (of["frame_ref"].get("id"), of["frame_ref"].get("revision")) == frame_pair):
                selected.append({"id": node["id"], "revision": node["revision"]})
    for value in refs:
        try:
            name, revision = value.rsplit("@", 1)
            revision = int(revision)
        except ValueError as error:
            raise ValueError("--ref expects an exact semantic ID@positive-revision") from error
        if not name or revision < 1:
            raise ValueError("--ref expects an exact semantic ID@positive-revision")
        selected.append({"id": name, "revision": revision})
    objects = {(node["id"], node["revision"]): node for node in snapshot.semantic["nodes"]}
    keys = list(dict.fromkeys((ref["id"], ref["revision"]) for ref in selected))
    if any(key not in objects for key in keys):
        raise ValueError("requested exact semantic version is absent")
    snapshot.validator.stable()
    return {"identity": summary, "records": [objects[key] for key in keys],
            "scope": "declared_frontier_plus_explicit_refs; not complete evidence or history",
            "text_ref_policy": "locators retained; bodies not silently inlined",
            "state_authority": "original_Run_and_semantic; this_packet_is_read_only"}


def budgeted(payload, budget):
    if type(budget) is not int or budget < 1:
        raise ValueError("budget-chars must be a positive integer")
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if len(rendered) > budget:
        raise ValueError(f"context exceeds character budget: required={len(rendered)}, budget={budget}; "
                         "no partial output emitted; choose fewer explicit ids/refs or increase budget")
    return rendered


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("catalog", help="Read navigation metadata only")
    sub.add_parser("inspect", help="Validate prerequisite graph and resource bytes without displaying bodies")
    search_cmd = sub.add_parser("search", help="Search catalog entries (including 13 discipline lenses) by keyword")
    search_cmd.add_argument("--query", required=True, help="Keywords separated by spaces/commas (e.g. '瓶颈 排队' or '博弈 激励')")
    search_cmd.add_argument("--limit", type=int, default=8)
    search_cmd.add_argument("--deep", action="store_true", help="Also scan document bodies when metadata does not match")
    for name in ("load", "context"):
        cmd = sub.add_parser(name)
        if name == "context":
            cmd.add_argument("run", type=Path)
            cmd.add_argument("--ref", action="append", default=[])
        cmd.add_argument("--id", action="append", default=[], required=name == "load")
        cmd.add_argument("--budget-chars", type=int, default=24000,
                         help="Exact Unicode characters of JSON output, not model tokens")
    args = parser.parse_args(argv)
    try:
        catalog = Catalog(args.catalog)
        if args.command == "catalog":
            result = {"catalog_sha256": digest(catalog.raw), "entries": list(catalog.entries.values()),
                      "scope": "navigation_metadata_only; no_concept_bodies_read"}
            catalog.stable()
        elif args.command == "search":
            result = catalog.search(args.query, limit=args.limit, deep=args.deep)
        elif args.command == "inspect":
            result = catalog.load(list(catalog.entries))
            for document in result["documents"]:
                document["characters"] = len(document.pop("text"))
            result["valid"] = True
        else:
            result = catalog.load(args.id)
            if args.command == "context":
                result = {"current_state": run_context(args.run, args.ref), "knowledge": result}
            # Preserve exactly the serialized characters counted above. Text
            # stdout on Windows expands every LF to CRLF after budget checking.
            sys.stdout.buffer.write(budgeted(result, args.budget_chars).encode("utf-8"))
            return 0
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return 0
    except (OSError, ValueError, KeyError, UnicodeError) as error:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(error)},
                                           ensure_ascii=False) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
