"""Read one page and its registered work from existing presentation evidence."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from presentation_sources import run_identity  # Also locates shared Run helpers in a source checkout.
from presentation_acceptance import EvidenceFiles, validate_provenance
from presentation_document import document_hash
from report_versions import key
from run_store import sha


def preview(values, limit=3):
    return {"items": values[:limit], "total": len(values)}


def excerpt(text):
    return text[:237] + "…" if isinstance(text, str) and len(text) > 238 else text


def fields(record, names):
    prose = {"text", "review_question", "question", "completion", "objective", "observation", "action", "reason"}
    return {name: excerpt(record[name]) if name in prose else record[name] for name in names if name in record}


def select_index(values, field, requested):
    for i, value in enumerate(values):
        if requested is None or value[field] == requested:
            return i
    raise ValueError(f"no observed {field} matches {requested!r}")


def artifact_only(files, pptx, page):
    import ppt_runtime
    ppt_runtime._engine_modules()
    from svg_to_pptx.pptx_package.final_binding import package_roster
    path, raw = files.read(pptx)
    try:
        _, slides = package_roster(BytesIO(raw))
    except (BadZipFile, ET.ParseError, KeyError) as exc:
        raise ValueError(f"cannot inspect PPTX page roster: {exc}") from exc
    selected = slides[select_index(slides, "part", page)]
    return {"mode": "artifact_only", "pptx": str(path), "artifact_sha256": sha(raw),
            "page_count": len(slides), "page": selected, "build_evidence": "not_supplied",
            "message_contract": "unknown", "run": "unknown", "controller": "unknown",
            "pagination": "unknown", "content_review": "unknown"}


def attach_audit(result, files, audit_return):
    if audit_return is None:
        result["external_reviews"] = "unobserved"
        return
    from audit_handoff import verify
    path, raw = files.read(audit_return)
    returned, receipt = verify(path)
    if receipt["sha256"] != sha(raw) or returned["target"]["sha256"] != result["artifact_sha256"]:
        raise ValueError("audit return or audited target differs from the supplied PPTX bytes")
    plan_ref = returned["plan"]
    plan_path, plan = files.json(plan_ref["path"])
    if sha(files.reader.observed[plan_path]) != plan_ref["sha256"]:
        raise ValueError("audit plan changed during inspection")
    planned = {row["id"]: row for row in plan["items"]}
    observations = []
    for item in returned["items"]:
        observations.append({**fields(item, ("id", "origin", "status", "locator", "observation", "action")),
                             **fields(planned.get(item["id"], {}), ("previous_status", "previous_locator", "previous_origin"))})
    unresolved = [item for item in observations if item["status"] != "pass"]
    result["external_reviews"] = "supplied_audit_return_only"
    result["audit_return"] = {"ref": receipt, "audit_run_id": returned["run_id"],
                             "audit_target": fields(returned["target"], ("id", "revision", "sha256")),
                             "target_scope": "artifact_bytes", "page_node_mapping": "free_text_locators_not_resolved",
                             "scope": returned["scope"], "exposure": returned["exposure"],
                             "independence": returned["independence"], "item_count": len(returned["items"]),
                             "unresolved": preview(unresolved),
                             "recorded_passes": preview([item for item in observations if item["status"] == "pass"], 1),
                             "first_read": returned["first_read"], "findings": returned["findings"], "plan": plan_ref}


def bound_report(files, root, receipt, field, name, hashes):
    """Only project declared compiler evidence pinned by the actual export."""
    entry = receipt.get(field)
    if entry is None:
        return None
    path, data = files.json(root / name)
    digest = sha(files.reader.observed[path])
    if (entry.get("ref") != name or entry.get("sha256") != digest
            or hashes.get(str(path)) != digest):
        raise ValueError(f"{name} differs from compiler/export binding")
    return data


def verified_build(files, root, pptx, *, author_path=None, final_binding=None):
    _, author = files.json(root / "inputs/presentation.project.json")
    identity = {"project_id": author["project_id"], "document_revision": author["revision"],
                "document_hash": document_hash(author)}
    if author_path and document_hash(files.json(author_path)[1]) != identity["document_hash"]:
        raise ValueError("current author differs from the frozen author document; rebuild with the current version")
    proof = validate_provenance(identity, pptx, root, final_binding=final_binding)
    hashes = {f["path"]: f["sha256"] for f in proof["files"]}
    receipt_path, receipt = files.json(root / "engine-receipt.json")
    if sha(files.reader.observed[receipt_path]) != hashes[str(receipt_path)]:
        raise ValueError("compiler receipt changed during inspection")
    return author, identity, proof, receipt, hashes


def bound_diagnostics(files, root, receipt, author, hashes):
    diag = bound_report(files, root, receipt, "content_diagnostics", "content-diagnostics.json", hashes)
    if diag is not None and (diag.get("input_sha256") != receipt["input_sha256"]
            or diag.get("revision") != author["revision"] or diag.get("project_id") != author["project_id"]
            or [p["page_id"] for p in diag["pages"]] != [p["id"] for p in author["pages"]]):
        raise ValueError("content diagnostic author or page identity mismatch")
    return diag


def source_work(bindings, run, files):
    """Keep frozen author evidence distinct from any supplied live Run."""
    snapshots = [(i, b) for i, b in enumerate(bindings) if b.get("kind") == "run"]
    work, sources, related_tasks = [], [], set()
    live_id = None
    if run is not None:
        run_path, live = files.json(Path(run) / "run.json")
        live_id = live["run_id"]
        if not any(b["run_id"] == live_id for _, b in snapshots):
            raise ValueError("supplied Run has no matching author source binding")
    for i, b in snapshots:
        source = fields(b, ("id", "revision", "run_id", "selection", "closure_sha256"))
        source["adopted_refs"] = preview(b["adopted_refs"])
        source["live_comparison"] = "not_supplied"
        entries = b["closure"]["dependencies"]
        if run is not None and b["run_id"] == live_id:
            actual, view = run_identity(run_path, b["adopted_refs"], b["selection"])
            if actual["sha256"] != b["closure_sha256"]:
                raise ValueError(f"adopted Run closure changed for source {b['id']}; review affected pages and rebuild")
            source["live_comparison"] = "exact_closure_matches"
            superseded = [e["target"] for e in entries if e["target"]["id"] in view.selected
                          and key(view.selected[e["target"]["id"]]["target"]) != key(e["target"])]
            if superseded:
                source.update(live_comparison="frozen_selection_superseded", superseded=preview(superseded))
            adopted = {key(e["target"]) for e in entries}
            # A task may consume an adopted claim without being an input to it.
            for target in view.validator.tasks:
                task = view.validator.objects[target][0]
                selected = view.selected.get(target[0])
                if ((selected and key(selected["target"]) != target) or target in adopted or target in related_tasks
                        or not any(key(r) in adopted for r in task["input_refs"])):
                    continue
                related_tasks.add(target)
                work.append({"run_id": live_id, "source": "live_related_task",
                             "ref": view.record["tasks_ref"], **fields(task, ("id", "revision", "objective", "status", "completion")),
                             "selection": "selected" if selected else "unselected"})
            view.validator.stable()
        elif run is not None:
            source["live_comparison"] = "different_run_not_compared"
        for j, entry in enumerate(entries):
            obj = entry["object"]
            if "ref" in obj:  # Source and artifact records may carry arbitrary descriptive fields.
                continue
            semantic = "text" in obj or "text_ref" in obj
            if semantic and obj.get("kind") != "obligation":
                continue
            if not semantic and not {"objective", "completion", "input_refs", "result_refs", "prerequisites"} <= obj.keys():
                continue
            record = obj.get("record")
            inquiry = record.get("inquiry", {}) if isinstance(record, dict) else {}
            if not isinstance(inquiry, dict):
                raise ValueError("adopted obligation inquiry must be an object")
            work.append({"run_id": b["run_id"], "source": "frozen_dependency",
                         "ref": f"inputs/sources/manifest.json#/bindings/{i}/closure/dependencies/{j}",
                         **fields(obj, ("id", "revision", "kind", "status", "text", "text_ref", "objective", "completion")),
                         "inquiry": fields(inquiry, ("question", "status", "owner")),
                         "evidence_requirements": preview([excerpt(item) for item in inquiry.get("evidence_requirements", [])]),
                         "checks": preview([fields(c["check"], ("id", "status", "detail_ref")) for c in entry.get("checks", [])])})
        sources.append(source)
    # Keep completed/cancelled work locatable without displacing an open item.
    def terminal(item):
        return (item.get("status") in {"completed", "cancelled", "invalidated"}
                or item.get("inquiry", {}).get("status") in {"resolved", "waived"})
    work.sort(key=terminal)
    return {"ref": "inputs/sources/manifest.json", "binding_count": len(bindings),
            "live_run": str(run_path) if run is not None else None,
            "verified_at_build": sum(b["status"] == "bytes_verified" for b in bindings),
            "unverified_declarations": sum(b["status"] == "unverified_declaration" for b in bindings),
            "run_bindings": preview(sources), "declared_work": preview(work),
            "scope": "document_source_closures", "page_node_mapping": "not_established",
            "work_scope": "All adopted dependencies and supplied Run tasks consuming them across this document."}


def contract_view(diagnostic, declaration, node, ref):
    contract = diagnostic.get("message_contract")
    if not contract:
        if node:
            raise ValueError("selected page has no observed message contract")
        return {"status": "declared_without_observation" if declaration is not None else "not_declared"}
    messages = contract["messages"]
    if (declaration is None or [m["node_id"] for m in declaration["messages"]] != [m["node_id"] for m in messages]
            or declaration["audience_move"] != contract["audience_move"]):
        raise ValueError("observed message scope differs from the selected author page")
    primary = next((m["node_id"] for m in messages if m.get("role") == "primary"), None)
    i = select_index(messages, "node_id", node or primary)
    message = messages[i]
    refs = ([message["semantic"]] if message.get("semantic") else []) + message["evidence"]
    return {"status": "observed_in_build", "audience_move": excerpt(contract["audience_move"]),
            "message_count": len(messages), "node_id": message["node_id"], "text_excerpt": excerpt(message["text"]),
            "text_sha256": message["text_sha256"], "claim_kind": message["claim_kind"],
            "svg_object": fields(message["object"], ("page_id", "svg_id", "source_shape_id")),
            "source_refs": preview([fields(r, ("source_ref", "target_ref", "run_id", "status", "locator", "closure_sha256")) for r in refs]),
            "facts": preview([fields(f, ("id", "value")) for f in message["fact_chain"]]),
            "unanchored_message": message["unanchored_message"], "ref": f"{ref}/message_contract/messages/{i}"}


def controller_view(files, controller, author, proof):
    if controller is None:
        return {"status": "not_supplied"}
    import presentation_controller
    path, state = files.json(controller)
    presentation_controller._state(state)
    if (state["project_id"] != proof["project_id"] or state["document_revision"] != proof["document_revision"]
            or state["document_hash"] != proof["document_hash"]):
        raise ValueError("controller author identity differs from this build")
    artifact = state.get("artifact")
    if artifact and (artifact["sha256"] != proof["artifact_sha256"]
                     or artifact.get("document_hash") != proof["document_hash"]
                     or artifact.get("document_revision") != proof["document_revision"]):
        raise ValueError("controller artifact differs from this author or PPTX")
    release = presentation_controller.evaluate_release(state, author)
    checks = [c for c in state["checks"] if presentation_controller._current(c, state)]
    review = next((c for c in checks if c["id"] == "content_review"), None)
    content = {"status": "no_current_record"}
    if review is not None:
        try:
            _, detail = files.read(review["detail_path"])
            matches = sha(detail) == review["detail_hash"]
        except (ValueError, OSError):
            matches = False
        content = {"status": "recorded" if matches and release["status"] != "failed" else "unconfirmed",
                   "recorded_result": review["status"], "detail_path": review["detail_path"],
                   "detail_bytes_match": matches, **fields(review, ("detail_ref", "method", "scope"))}
    return {"ref": str(path), "status": "evaluated" if artifact else "no_bound_artifact",
            "release_status": release["status"], "reasons": preview(release["reasons"]),
            "open_blockers": preview(release["open_blockers"]),
            "checks": preview([fields(c, ("id", "status", "method", "scope", "detail_ref")) for c in checks]),
            "content_review": content,
            "scope": "registered controller jobs; check status is the recorded result"}


def content_review_evidence(result):
    evidence = {}
    if "ref" in result.get("content", {}):
        evidence["selected_page_diagnostics"] = result["content"]["ref"]
    controller = result.get("controller")
    if isinstance(controller, dict):
        check = controller.get("content_review", {})
        if "detail_path" in check:
            evidence["controller"] = {"state": controller["ref"], **fields(check, ("detail_path", "detail_bytes_match", "scope"))}
    if "audit_return" in result:
        returned = result["audit_return"]
        evidence["artifact_audit"] = {"return": returned["ref"], "findings": returned["findings"],
                                      "page_node_mapping": returned["page_node_mapping"]}
    return evidence


def checkpoint(pptx, build_dir=None, *, author_path=None, run=None, controller=None, audit_return=None,
               page=None, node=None, reviews=()):
    files = EvidenceFiles()
    if build_dir is None:
        if any((author_path, run, controller, node)):
            raise ValueError("--author, --run, --controller and --node require --build-dir")
        result = artifact_only(files, pptx, page)
        attach_audit(result, files, audit_return)
        result["requested_reviews"] = {
            r: {"basis": "explicit_request", "observation": "scoped_audit_return_available"
                if audit_return and r == "content" else "no_build_receipts_supplied"} for r in reviews}
        if "content" in reviews:
            result["requested_reviews"]["content"]["evidence"] = content_review_evidence(result)
        files.finish()
        return result

    root = files.path(build_dir)
    author, identity, proof, receipt, hashes = verified_build(files, root, pptx, author_path=author_path)
    index = select_index(author["pages"], "id", page)
    selected = author["pages"][index]
    page_ids = [p["id"] for p in author["pages"]]
    result = {"mode": "computed_build", "geometry_policy": proof["geometry_policy"], **identity, "artifact_sha256": proof["artifact_sha256"],
              "pptx": str(files.path(pptx)), "build_dir": str(root), "page_count": len(page_ids),
              "page": {**proof["pages"][index], "job": excerpt(selected.get("job")),
                       "author_ref": f"inputs/presentation.project.json#/pages/{index}"},
              "audience": excerpt(author.get("brief", {}).get("audience")),
              "author_comparison": "matches" if author_path else "compiled_snapshot_only",
              "export": {"status": "bytes_verified", "ref": "validation/ppt-export.json"},
              "requested_reviews": {}}
    manifest = bound_report(files, root, receipt, "source_bindings", "inputs/sources/manifest.json", hashes)
    result["sources"] = source_work((manifest or {}).get("bindings", []), run, files)
    if manifest is None:
        result["sources"] = {"status": "no_bound_manifest"}
    diag = bound_diagnostics(files, root, receipt, author, hashes)
    diag_ref = f"content-diagnostics.json#/pages/{index}"
    if diag is None:
        result.update(content={"status": "no_bound_receipt"},
                      message_contract=contract_view({}, selected.get("design_brief"), node, diag_ref))
    else:
        d = diag["pages"][index]
        result["content"] = {"ref": diag_ref, **fields(d, ("semantic_quality", "review_required")),
                             "warnings": preview([fields(w, ("code", "review_question")) for w in d["warnings"]])}
        result["message_contract"] = contract_view(d, selected.get("design_brief"), node, diag_ref)

    pagination = bound_report(files, root, receipt, "pagination_review", "pagination-review.json", hashes)
    if pagination is None:
        result["pagination"] = {"status": "no_bound_receipt"}
    else:
        if (pagination.get("author_sha256") != identity["document_hash"]
                or [p["id"] for p in pagination["pages"]] != page_ids):
            raise ValueError("pagination review author or page identity mismatch")
        result["pagination"] = {"ref": "pagination-review.json", **fields(pagination, ("input_mode", "status",
                                 "search_performed", "before_page_count", "actual_page_count", "semantic_review", "independent_review"))}
        neighbors = []
        for j in (index - 1, index):
            if 0 <= j < len(pagination.get("adjacent_pairs", [])):
                pair = pagination["adjacent_pairs"][j]
                neighbors.append({"pages": page_ids[j:j + 2], "ref": f"pagination-review.json#/adjacent_pairs/{j}",
                                  **fields(pair, ("status", "reason")),
                                  "declared_reviews": preview([fields(r, ("basis", "decision", "reason")) for r in pair.get("merge_reviews", [])])})
        result["pagination"]["neighbor_pairs"] = neighbors
    result["controller"] = controller_view(files, controller, author, proof)
    attach_audit(result, files, audit_return)
    for review in reviews:
        # The caller supplies the question. Geometry/diagnostics cannot decide it.
        if review == "pagination":
            state = ("no_bound_receipt" if not pagination else "candidates_measured" if pagination["search_performed"]
                     else "no_adjacent_pages" if len(page_ids) == 1 else "candidate_search_not_performed")
        else:
            state = result["controller"].get("content_review", {}).get("status", "no_current_record")
            if audit_return:
                state = "scoped_audit_return_available"
        result["requested_reviews"][review] = {
            "observation": state,
            "basis": "explicit_request", "evidence": (content_review_evidence(result) if review == "content" else result[review].get("ref")),
            "consult": "references/ppt-pagination.md" if review == "pagination" else "references/reporting-method.md",
            "next": ("Inspect declared boundaries, retained-page reasons and candidate measurements for this version."
                     if review == "pagination" else "Compare the visible claim and its qualifications with the exact sources and current review detail.")}
    files.finish()
    return result
