"""Explicit author source snapshots; no source discovery or business approval."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from report_ppt import use_shared_scripts
use_shared_scripts()
from run_store import ObservedValidator, no_links, sha
from validate_run import unique_keys


def validate_binding(source):
    binding = source.get("binding")
    if binding is None:
        return
    if type(source.get("revision")) is not int or source["revision"] < 1:
        raise ValueError("bound author source requires a positive revision")
    if not isinstance(binding, dict):
        raise ValueError("source binding must be an object")
    common = {"kind", "ref", "sha256"}
    kind = binding.get("kind")
    fields = common if kind == "local" else common | {"run_id", "refs", "selection"}
    if kind not in {"local", "run"} or set(binding) != fields:
        raise ValueError("source binding requires explicit local/run fields")
    if not isinstance(binding["ref"], str) or not binding["ref"].strip():
        raise ValueError("source binding requires a local ref")
    if not isinstance(binding["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", binding["sha256"]):
        raise ValueError("source binding requires expected SHA-256")
    if kind == "run":
        from report_versions import key
        if not isinstance(binding["run_id"], str) or not binding["run_id"].strip():
            raise ValueError("source binding requires run_id")
        if binding["selection"] not in {"current", "frozen"}:
            raise ValueError("source selection must be current or frozen")
        if not isinstance(binding["refs"], list) or not binding["refs"]:
            raise ValueError("source binding requires adopted exact refs")
        keys = [key(ref) for ref in binding["refs"]]
        if len(set(keys)) != len(keys):
            raise ValueError("source binding has duplicate exact refs")


def _path(ref, root):
    # Source bindings are local file paths, not URL locators. Do not resolve links
    # away before inspecting their ancestry. Relative refs require an author root.
    if "\x00" in ref or ref.startswith(("\\\\", "//")):
        raise ValueError("source binding requires a regular local path")
    path = Path(ref)
    if ":" in ref[2:] or (":" in ref and not re.match(r"^[A-Za-z]:[\\/]", ref)):
        raise ValueError("source binding does not fetch URLs or alternate streams")
    if ".." in path.parts:
        raise ValueError("source binding does not allow parent traversal")
    if not path.is_absolute():
        if root is None:
            raise ValueError("relative source binding requires source_root or author file path")
        path = Path(root) / path
    return no_links(path).resolve(strict=True)


def rebase_source_bindings(document, input_root, output_root):
    """Preserve the files named by source bindings when moving a draft to a new base."""
    if input_root.resolve() == output_root.resolve() or not isinstance(document, dict):
        return
    sources = document.get("sources", [])
    if isinstance(sources, list):
        for source in sources:
            if isinstance(source, dict):
                validate_binding(source)
                binding = source.get("binding")
                if binding is not None:
                    binding["ref"] = str(_path(binding["ref"], input_root))


class SourceValidator(ObservedValidator):
    def file_ref(self, value, where, owned=True):
        if isinstance(value, str):
            drive = bool(re.match(r"^[A-Za-z]:[\\/]", value))
            parsed = None if drive else urlsplit(value)
            if drive or not parsed.scheme:
                path = Path(unquote(value.split("#", 1)[0]))
                no_links(path if path.is_absolute() else self.directory / path)
        return super().file_ref(value, where, owned)


def run_identity(path, refs, selection):
    """Return adopted closure identity and the observed view, never latest-version guessing."""
    from report_versions import View, key, ref
    from report_ppt import fingerprint
    view = View(path.parent, validator_type=SourceValidator)
    if not view.base["valid"] or view.errors:
        raise ValueError(f"source Run is invalid: {view.base.get('errors', []) + view.errors}")
    handoff = path.parent / "handoff-manifest.json"
    if handoff.exists():
        no_links(handoff)
        manifest = json.loads(view.validator.capture(handoff).decode("utf-8-sig"), object_pairs_hook=unique_keys)
        if (manifest.get("version") != "0.1" or manifest.get("run_id") != view.record["run_id"]
                or manifest.get("run_sha256") != sha(view.raw) or not isinstance(manifest.get("files"), dict)
                or manifest["files"].get("run.json") != sha(view.raw)):
            raise ValueError("frozen handoff manifest identity mismatch")
        for locator, digest in manifest["files"].items():
            file = _path(locator, path.parent)
            if not file.is_relative_to(path.parent) or sha(view.validator.capture(file)) != digest:
                raise ValueError("frozen handoff file SHA-256 mismatch")
    closures = set()
    for adopted in refs:
        target = key(adopted)
        if target not in view.validator.objects:
            raise ValueError("source Run exact reference does not exist")
        closures.update(view.closure(target))
        if selection == "current":
            if "version_state" not in view.record:
                raise ValueError("current source requires explicit Run selections; use frozen for unselected snapshots")
            if view.currentness(target)["state"] != "current":
                raise ValueError("source Run adopted reference or dependency is not current")
    entries = []
    for target in sorted(closures):
        obj = view.validator.objects[target][0]
        entry = {"target": ref(target), "object": obj}
        if selection == "current":
            entry["selection"] = view.selected[target[0]]
        locator = obj.get("ref", obj.get("text_ref"))
        if locator is not None:
            file = view.validator.file_ref(locator, "adopted source", owned=False)
            if file is None:
                raise ValueError("adopted source requires accessible local bytes; remote locator is unfetched")
            entry["bytes_sha256"] = sha(view.validator.capture(file))
        check_ids = set(obj.get("verification_refs", []))
        check_ids.update(c["id"] for c in view.validator.checks.values() if c.get("target") == ref(target))
        if check_ids:
            entry["checks"] = [{"check": view.validator.checks[c],
                "detail_sha256": view.file_fingerprint(view.validator.checks[c]["detail_ref"])} for c in sorted(check_ids)]
        dispositions = obj.get("verification_dispositions", [])
        if dispositions:
            entry["disposition_details"] = [view.file_fingerprint(d["detail_ref"]) for d in dispositions]
        entries.append(entry)
    payload = {"version": "0.1", "run_id": view.record["run_id"], "selection": selection,
               "adopted_refs": sorted(refs, key=lambda r: (r["id"], r["revision"])), "dependencies": entries}
    if "decision_context" in view.record:
        payload["decision_context"] = view.record["decision_context"]
    return {"sha256": fingerprint(payload), "closure": payload, "run_record_sha256": sha(view.raw)}, view


def _snapshot_files(view, closure):
    """Persist adopted evidence and metadata, not unrelated historical outputs.

    The validator still observes and checks the complete declared Run. This
    projection only limits copied payload bytes; it is not a restorable Run.
    Locators are resolved by the same validator used to build the closure hash.
    """
    files = {view.directory / "run.json": view.raw}

    def include(locator, *, owned, expected=None):
        path = view.validator.file_ref(locator, "adopted snapshot file", owned)
        if path is None:
            raise ValueError("adopted snapshot requires accessible local bytes")
        raw = view.validator.capture(path)
        if expected is not None and sha(raw) != expected:
            raise ValueError("adopted snapshot bytes differ from source closure")
        files[path] = raw

    if "semantic_ref" in view.record:
        include(view.record["semantic_ref"], owned=True)
    if any(view.validator.kinds[entry["target"]["id"]] == "task" for entry in closure["dependencies"]):
        include(view.record["tasks_ref"], owned=True)
    for entry in closure["dependencies"]:
        obj = entry["object"]
        if "ref" in obj:
            include(obj["ref"], owned=False, expected=entry["bytes_sha256"])
        elif "text_ref" in obj:
            include(obj["text_ref"], owned=True, expected=entry["bytes_sha256"])
        for evidence in entry.get("checks", []):
            include(evidence["check"]["detail_ref"], owned=True, expected=evidence["detail_sha256"])
        for disposition, expected in zip(obj.get("verification_dispositions", []), entry.get("disposition_details", [])):
            include(disposition["detail_ref"], owned=True, expected=expected)
    return files


class SourceSnapshot:
    """Pin actual bytes once, write a portable manifest, recheck before publish."""
    def __init__(self, document, source_root=None, author_path=None):
        self.observed = {}
        self.payloads = {}
        self.bindings = []
        # In-memory domain labels from the same verified View; not a second
        # manifest, source traversal or revision-selection mechanism.
        self.domains = {}
        if author_path is not None:
            path = _path(str(author_path), None)
            raw = self._capture(path)
            actual = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
            if actual != document:
                raise ValueError("author bytes changed while loading")
        for index, source in enumerate(document.get("sources", [])):
            validate_binding(source)
            binding = source.get("binding")
            item = {"id": source["id"], "revision": source.get("revision"),
                    "status": "unverified_declaration"}
            # Persist declared title & four separated provenance date classes in manifest so changing
            # any source date/title deterministically perturbs source_bindings.sha256.
            for meta_key in ("title", "date", "issued_date", "forwarded_date", "planned_date", "executed_date", "document_kind"):
                if meta_key in source and source[meta_key] is not None:
                    val = source[meta_key]
                    if not isinstance(val, str) or not val.strip():
                        raise ValueError(f"source {source['id']}.{meta_key}: expected non-empty string")
                    item[meta_key] = val.strip()
            self.bindings.append(item)
            if binding is None:
                continue
            path = _path(binding["ref"], source_root)
            raw = self._capture(path)
            if binding["kind"] == "local" and sha(raw) != binding["sha256"]:
                raise ValueError(f"source {source['id']}: expected SHA-256 mismatch")
            files = {path: raw}
            if binding["kind"] == "run":
                if path.name != "run.json":
                    raise ValueError("run binding ref must name run.json, including a frozen handoff run.json")
                result, view = run_identity(path, binding["refs"], binding["selection"])
                if view.raw != raw:
                    raise ValueError("source Run changed while loading")
                if view.record.get("run_id") != binding["run_id"]:
                    raise ValueError("source Run identity mismatch")
                if result["sha256"] != binding["sha256"]:
                    raise ValueError("source Run adopted closure SHA-256 mismatch")
                files = _snapshot_files(view, result["closure"])
                for entry in result["closure"]["dependencies"]:
                    target = entry["target"]
                    self.domains[((source["id"], source["revision"]), (target["id"], target["revision"]))] = view.validator.kinds[target["id"]]
                # Retain the full observation set for stability checks even
                # though only adopted evidence is copied into the project.
                for file, payload in view.validator.observed.items():
                    no_links(file)
                    if self._capture(file) != payload:
                        raise ValueError("source Run changed while capturing")
                item.update(run_id=binding["run_id"], adopted_refs=binding["refs"],
                            closure=result["closure"], closure_sha256=result["sha256"],
                            run_record_sha256=result["run_record_sha256"], selection=binding["selection"],
                            currentness="current" if binding["selection"] == "current" else "not_assessed",
                            snapshot_scope="adopted dependency evidence and Run metadata; not a complete restorable Run",
                            run_restore_supported=False, observed_file_count=len(view.validator.observed),
                            omitted_observed_file_count=len(view.validator.observed) - len(files))
            entries = []
            for sequence, (file, payload) in enumerate(sorted(files.items(), key=lambda pair: str(pair[0]))):
                relative = f"inputs/sources/{index:04d}/{sequence:04d}.bin"
                self.payloads[relative] = payload
                entries.append({"origin": str(file), "ref": relative, "sha256": sha(payload), "bytes": len(payload)})
            item.update(status="bytes_verified", kind=binding["kind"], expected_sha256=binding["sha256"], files=entries)
        if "discovery_handoff" in document.get("brief", {}):
            self._validate_report_citations(document)
        self.manifest = {"version": "0.1", "scope": "source bytes and declared references; semantic quality not assessed", "bindings": self.bindings}
        self.raw = (json.dumps(self.manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        self.receipt = {"ref": "inputs/sources/manifest.json", "sha256": sha(self.raw),
                        "verified": sum(b["status"] == "bytes_verified" for b in self.bindings),
                        "unverified": sum(b["status"] == "unverified_declaration" for b in self.bindings)}

    def _validate_report_citations(self, document):
        """Check the current page references against the selected models' frozen source bytes."""
        from discovery_logic import ref_name, selection_digest, selection_roots, walk_inputs
        from presentation_message_contract import _exact
        handoff = document["brief"]["discovery_handoff"]
        if not isinstance(handoff, dict) or not isinstance(handoff.get("models"), list) or not handoff["models"]:
            raise ValueError("discovery_handoff requires selected models")
        run_key = _exact(handoff.get("source_ref"), "discovery Run")
        bindings = {(b["id"], b.get("revision")): b for b in self.bindings
                    if type(b.get("revision")) is int}
        run = bindings.get(run_key, {})
        if run.get("selection") != "frozen":
            raise ValueError("discovery_handoff requires a frozen Run")
        objects, domains = {}, {}
        for entry in run["closure"]["dependencies"]:
            ref = ref_name(entry["target"])
            objects[ref] = entry["object"]
            domains[ref] = self.domains[(run_key, _exact(entry["target"], "Run object"))]
        roots = []
        for model in handoff["models"]:
            if not isinstance(model, dict):
                raise ValueError("invalid model in discovery_handoff")
            selector = bindings.get(_exact(model.get("selector_ref"), "model selector"), {})
            if selector.get("kind") != "local":
                raise ValueError("discovery model requires a frozen selector file")
            raw = self.payloads[selector["files"][0]["ref"]]
            spec = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
            if (not isinstance(spec, dict) or spec.get("schema") != "bd-logic-selection/1"
                    or selection_digest(spec) != model.get("spec_sha256")
                    or any(spec.get(k) != model.get(k) for k in ("model_id", "model_revision", "model_type"))
                    or spec.get("baseline") != handoff.get("baseline")
                    or spec["baseline"]["run_id"] != run["run_id"]
                    or spec["baseline"]["run_record_sha256"] != run["run_record_sha256"]):
                raise ValueError("model selector does not match the frozen handoff")
            roots.extend([spec["scope_ref"], *selection_roots(spec)])
        allowed, citations = set(), set()
        for owner, groups in walk_inputs(roots, objects, domains):
            allowed.add(owner)
            for links in groups.values():
                for link in links:
                    ref = ref_name(link)
                    if domains.get(ref) == "source" and "locator" in link:
                        citations.add((ref, link["locator"]))
        cited = False
        for page in document["pages"]:
            for message in page.get("design_brief", {}).get("messages", []):
                uses = ([message["semantic_ref"]] if "semantic_ref" in message else []) + message.get("evidence_refs", [])
                for use in uses:
                    if use["source_ref"] != handoff["source_ref"]:
                        continue
                    ref = ref_name(use["target_ref"])
                    if ref not in allowed:
                        raise ValueError(f"{page['id']}: {ref} is outside the selected business models")
                    if "locator" in use and (ref, use["locator"]) not in citations:
                        raise ValueError(f"{page['id']}: unregistered locator for {ref}: {use['locator']}")
                    cited = True
        if not cited:
            raise ValueError("report-author requires a page message citing the selected business models")

    def _capture(self, path):
        no_links(path)
        raw = path.read_bytes()
        if path in self.observed and self.observed[path] != raw:
            raise ValueError("source bytes changed while reading")
        self.observed[path] = raw
        return raw

    def write(self, output):
        for relative, raw in {**self.payloads, self.receipt["ref"]: self.raw}.items():
            path = Path(output) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    def stable(self):
        for path, raw in self.observed.items():
            no_links(path)
            if path.read_bytes() != raw:
                raise ValueError(f"source bytes changed during compilation: {path}")
