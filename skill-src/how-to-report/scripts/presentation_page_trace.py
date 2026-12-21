"""Reverse lookup in all bound message diagnostics of one registered PPTX."""
from __future__ import annotations

from presentation_checkpoint import bound_diagnostics, bound_report, verified_build
from presentation_acceptance import EvidenceFiles
from presentation_host_evidence import _shape_text_lines
from presentation_sources import run_identity
from report_ppt import fingerprint
from report_versions import key
from run_store import sha


def _verify_run_binding(binding, source, run_path, files):
    frozen = binding["closure"]
    digest = fingerprint(frozen)
    expected = source.get("binding", {})
    if (digest != binding["closure_sha256"] or digest != expected.get("sha256")
            or binding["status"] != "bytes_verified" or expected.get("kind") != "run"
            or expected.get("run_id") != frozen["run_id"] or binding["run_id"] != frozen["run_id"]
            or binding["adopted_refs"] != expected.get("refs") or binding["selection"] != expected.get("selection")
            or frozen["selection"] != binding["selection"]
            or set(map(key, frozen["adopted_refs"])) != set(map(key, binding["adopted_refs"]))):
        raise ValueError("frozen source manifest differs from author Run binding")

    # Recompute the immutable objects and bytes. A later selection, Check or
    # unrelated new revision is legitimate. The old selected decisions and
    # Checks still have to exist with their original contents.
    actual, view = run_identity(run_path, frozen["adopted_refs"], "frozen")
    if actual["closure"]["run_id"] != frozen["run_id"] or view.raw != files.reader.observed[run_path]:
        raise ValueError("selected Run identity changed during source comparison")
    if ("decision_context" in frozen
            and fingerprint(actual["closure"].get("decision_context")) != fingerprint(frozen["decision_context"])):
        raise ValueError(f"adopted Run decision context changed for source {source['id']}")
    live_entries = {key(entry["target"]): entry for entry in actual["closure"]["dependencies"]}
    # Match the source identity's canonical JSON, including free metadata
    # types. Python object equality treats true, 1 and 1.0 as equal.
    def immutable_hash(entry):
        return fingerprint({k: v for k, v in entry.items() if k not in {"selection", "checks"}})

    for previous in frozen["dependencies"]:
        live = live_entries.get(key(previous["target"]), {})
        live_checks = {fingerprint(check) for check in live.get("checks", [])}
        if (immutable_hash(live) != immutable_hash(previous)
                or any(fingerprint(check) not in live_checks for check in previous.get("checks", []))
                or ("selection" in previous and previous["selection"] not in view.state["selections"])):
            raise ValueError(f"adopted Run closure changed for source {source['id']} at {previous['target']}")
    for path, raw in view.validator.observed.items():
        if files.reader.observed.setdefault(path, raw) != raw:
            raise ValueError(f"Run input changed during source comparison: {path}")
    return {key(entry["target"]): entry for entry in frozen["dependencies"]}, view.validator.kinds


def _native_wording(raw, final, events, page, message):
    obj = message["object"]
    # A semantic shape emits one native event for its SVG group. The child
    # label keeps its independent source identity in the compiler receipt.
    embedded = "native_text_owner" in obj
    target = obj.get("native_text_owner", obj)
    if embedded and (not isinstance(target, dict) or not isinstance(target.get("svg_id"), str)
                     or not target["svg_id"] or type(target.get("source_shape_id")) is not int):
        return {"status": "native_address_unverified"}
    matches = [e for e in events if e.get("decision") == "native" and e.get("tag") == ("g" if embedded else "text")
               and e.get("id") == target["svg_id"] and e.get("data-pptx-shape-id") == str(target["source_shape_id"])]
    if len(matches) != 1 or "shape_id" not in matches[0]:
        return {"status": "native_address_unverified"}
    native_id = str(matches[0]["shape_id"])
    address = final["final_roster"][page["part"]]["objects"].get(native_id)
    names = {target["svg_id"]}
    # The exporter preserves a structured text placeholder's slot name and ID
    # on its final carrier. A conversion ID in isolation is pre-postprocessing.
    slot = "slot-" + obj["svg_id"]
    if not embedded and any(e.get("id") == slot and str(e.get("shape_id")) == native_id for e in events):
        names.add(slot + " Placeholder Carrier")
    if not address or address.get("name") not in names:
        return {"status": "native_address_unverified"}
    try:
        paragraphs = _shape_text_lines(raw, page["part"], native_id)
    except ValueError:
        return {"status": "native_text_unverified", "native_id": native_id}
    actual = "\n".join(line for paragraph in paragraphs for line in paragraph)
    result = {"status": "exact_text" if actual == message["text"] else "different_text",
            "native_id": native_id, "text": actual, "text_sha256": sha(actual.encode("utf-8"))}
    if "rendered_line_lengths" in message:
        # A hard author newline is a paragraph boundary. The measured group
        # exporter also inserts explicit line breaks at soft wrap points.
        # Compare their exact positions as well as the native character stream.
        lengths = [[len(line) for line in lines] for lines in paragraphs]
        wording = "\n".join("".join(lines) for lines in paragraphs)
        result["layout_match"] = lengths == message["rendered_line_lengths"] and wording == message["text"]
    return result


def _message_uses(authored, message, page_id, objects):
    node = message["node_id"]
    obj = message["object"]
    rendered = {"node_id": node, "text_sha256": message["text_sha256"], "object": obj}
    if (obj.get("page_id") != page_id or obj.get("author_id") != node or obj.get("kind") != "text"
            or rendered not in objects or sha(message["text"].encode("utf-8")) != message["text_sha256"]):
        raise ValueError(f"message text or object differs from compiler mapping on {page_id}/{node}")
    uses = []
    semantic = message.get("semantic")
    if semantic is not None:
        uses.append(("semantic", semantic))
    uses.extend(("evidence", e) for e in message["evidence"])
    declared = ([authored["semantic_ref"]] if "semantic_ref" in authored else []) + authored.get("evidence_refs", [])
    if (bool(authored.get("semantic_ref")) != bool(semantic) or len(declared) != len(uses)
            or any({k: use[k] for k in ("source_ref", "target_ref", "locator") if k in use} != declaration
                   for declaration, (_, use) in zip(declared, uses))):
        raise ValueError(f"observed source uses differ from author message on {page_id}/{node}")
    return uses


def trace_page_sources(pptx, build_dir, run, original_refs, followup_refs, evidence_refs=()):
    """Return every direct semantic/evidence use of these IDs, at its observed revision."""
    files = EvidenceFiles()
    root = files.path(build_dir)
    artifact, raw = files.read(pptx)
    sidecar = artifact.with_name(artifact.name + ".final-binding.json")
    if not sidecar.exists():
        # report_versions snapshots the PPTX under a UUID. The export pins
        # the original sidecar by digest even when its PPTX has moved.
        _, exported = files.json(root / "validation/ppt-export.json")
        sidecar = files.path(exported["final_binding"]["path"], root)
    author, identity, proof, receipt, hashes = verified_build(files, root, artifact, final_binding=sidecar)
    sidecar, final = files.json(sidecar)
    if hashes[str(sidecar)] != sha(files.reader.observed[sidecar]) or proof["artifact_sha256"] != sha(raw):
        raise ValueError("PPTX or final binding changed during inspection")
    manifest = bound_report(files, root, receipt, "source_bindings", "inputs/sources/manifest.json", hashes)
    diagnostic = bound_diagnostics(files, root, receipt, author, hashes)
    run_path = files.path(run)
    if run_path.is_dir():
        run_path = files.path(run_path / "run.json")
    if run_path.name != "run.json":
        raise ValueError("selected Run must be a directory or its run.json")
    _, selected = files.json(run_path)
    sources = {s["id"]: s for s in author.get("sources", [])}
    verified, foreign = {}, []
    for b in (manifest or {}).get("bindings", []):
        if b.get("kind") != "run":
            continue
        if b["run_id"] != selected["run_id"]:
            foreign.append({"source_ref": {"id": b["id"], "revision": b["revision"]}, "run_id": b["run_id"]})
            continue
        source = sources[b["id"]]
        if source["revision"] != b["revision"]:
            raise ValueError("source revisions differ across author and manifest")
        entries, kinds = _verify_run_binding(b, source, run_path, files)
        verified[b["id"], b["revision"]] = (b, entries, kinds)
    if foreign and not verified:
        raise ValueError("build has Run bindings only for a different Run")

    categories = {key(r): "related_evidence" for r in evidence_refs}
    categories.update((key(r), "original") for r in original_refs)
    categories.update((key(r), "followup") for r in followup_refs)
    ids = {identifier for identifier, _ in categories}
    usages, pages = [], []
    for i, (page, location) in enumerate(zip(author["pages"], proof["pages"])):
        page_id = page["id"]
        address = {"page_id": page_id, "slide_num": location["slide_num"], "part": location["part"]}
        compiled = receipt["pages"][i]
        contract = diagnostic["pages"][i].get("message_contract") if diagnostic else None
        messages = (contract or {}).get("messages", [])
        nodes = [m["node_id"] for m in messages]
        unbound = []
        status = "observed" if contract else "no_bound_message_contract" if diagnostic else "no_bound_diagnostics"
        pages.append({**address, "status": status, "message_node_ids": nodes,
                      "other_object_ids": [o["author_id"] for o in compiled["objects"] if o["author_id"] not in nodes],
                      "nodes_without_selected_run_binding": unbound})
        if not contract:
            continue
        declarations = page.get("design_brief", {}).get("messages", [])
        if [d["node_id"] for d in declarations] != nodes:
            raise ValueError(f"observed message nodes differ from author page {page_id}")
        handoff = contract.get("audience_handoff", {})
        disclosure_roles = {d["node_id"]: d["role"] for d in handoff.get("disclosures", [])}
        if "claim" in handoff:
            disclosure_roles[handoff["claim"]["node_id"]] = "claim"
        events = [e for trace in final.get("conversion_trace", [])
                  if trace.get("slide_num") == location["slide_num"] and trace.get("svg") == compiled["svg"]
                  for e in trace.get("events", [])]
        for j, (declaration, msg) in enumerate(zip(declarations, messages)):
            node = msg["node_id"]
            uses = _message_uses(declaration, msg, page_id, compiled.get("message_objects", []))
            if not any(key(use["source_ref"]) in verified for _, use in uses):
                unbound.append(node)
            wording = None
            for role, use in uses:
                source_key = key(use["source_ref"])
                if source_key not in verified:
                    continue
                binding, entries, kinds = verified[source_key]
                target = key(use["target_ref"])
                if (use["status"] != "bytes_verified" or use.get("run_id") != binding["run_id"]
                        or use.get("closure_sha256") != binding["closure_sha256"] or target not in entries
                        or use.get("selection") != binding["selection"] or use.get("domain") != kinds.get(target[0])
                        or any(use.get(k) != v for k, v in entries[target].items() if k != "selection")):
                    raise ValueError(f"message reference differs from verified Run closure on {page_id}/{node}")
                if target[0] not in ids:
                    continue
                if wording is None:
                    wording = _native_wording(raw, final, events, location, msg)
                usages.append({**address, "node_id": node, "text": msg["text"], "text_sha256": msg["text_sha256"],
                               "pptx_wording": wording, "role": role, "message_role": msg.get("role"),
                               "disclosure_role": disclosure_roles.get(node), "wording": msg.get("wording"),
                               **{k: use[k] for k in ("source_ref", "target_ref", "locator", "run_id", "closure_sha256") if k in use},
                               "relation": categories.get(target, "other_revision"),
                               "diagnostic_ref": f"content-diagnostics.json#/pages/{i}/message_contract/messages/{j}"})
    files.finish()
    return {**identity, "pptx": str(artifact), "artifact_sha256": proof["artifact_sha256"],
            "build_dir": str(root), "run_id": selected["run_id"], "pages": pages, "usages": usages,
            "coverage": {"scope": "direct semantic and evidence references on exported build message contracts",
                         "selected_run_bindings": len(verified), "other_run_bindings": foreign,
                         "run_comparison": "Frozen dependencies, evidence bytes and recorded decisions within the selected Run; later additions allowed.",
                         "text_basis": "Full emitted compiler text. pptx_wording separately checks an identifiable native slide shape.",
                         "unbound_content": "unknown", "visual_visibility_and_reader_effect": "not_assessed"}}
