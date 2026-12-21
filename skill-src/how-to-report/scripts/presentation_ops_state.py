"""Own the lifetime of a declarative state-pair fragment in one managed project."""
from __future__ import annotations

import presentation_native as native
from presentation_native import P
from presentation_ops_common import OpsError, digest
from presentation_ops_native import _ERRORS, _candidate, _snapshot, _verify_parts
from presentation_ops_state_contract import ADAPTER, KINDS, OBJECTS
from presentation_ops_state_layout import Typography, solve
from presentation_ops_state_native import inspect_overlay, serialize
from presentation_ops_state_page import read_page


def _prior(head, op):
    receipt = head["receipt"] or {}
    previous = receipt.get("checks", {}).get("state_pair")
    same_page = (receipt.get("read_set", {}).get("adapter") == ADAPTER
                 and receipt["read_set"]["page_id"] == op["page_id"])
    if op["op"] == KINDS[0]:
        if same_page:
            raise OpsError("CONFLICT", "state_pair_already_present", stage="select")
        return None
    if (not same_page or not previous or receipt["result_revision"] != head["current_revision"]
            or receipt["result_artifact_sha256"] != head["artifact_sha256"]):
        raise OpsError("CONFLICT", "state_owner_not_current", stage="select")
    if previous["target"] != op["target"] or op["target"]["revision"] != head["current_revision"]:
        raise OpsError("CONFLICT", "state_target_changed", stage="select")
    if receipt["read_set"]["slot"] != op["slot"]:
        raise OpsError("CONFLICT", "state_slot_changed", stage="select")
    return previous


def _allocate(tree, head, op):
    """Fresh native IDs include the root group and all existing identities."""
    identities = [n["attrs"] for _, n in native._walk(tree) if native._is(n, P, "cNvPr")]
    occupied = {int(item["id"]) for item in identities}
    names = {item.get("name", "").casefold() for item in identities}
    number = max(occupied)
    ids = {}
    for role in OBJECTS:
        while True:
            number = number + 1 if number < 2**32-1 else 1
            if number not in occupied:
                break
        ids[role] = str(number)
        occupied.add(number)
    pair_id = "state-" + digest([ADAPTER, head["project_id"], head["manifest_hash"], op["page_id"], ids])
    labels = {role: f"HTR State {pair_id[-12:]} {role}" for role in OBJECTS}
    if any(name.casefold() in names for name in labels.values()):
        raise OpsError("CONFLICT", "state_name_conflict", stage="select")
    return pair_id, ids, labels


def _target(page, pair_id, revision):
    return {"pair_id": pair_id, "revision": revision, "objects": {
        role: {"object_id": row["object_id"], "binding": row["binding"]} for role, row in page.overlay.items()}}


def _sources(snapshot, page):
    raw = snapshot.raw[page.part]
    return raw[:page.start] + raw[page.stop:], raw[page.start:page.stop]


def _old(snapshot, page, previous, revision, font):
    target = previous["target"]
    outside, fragment = _sources(snapshot, page)
    if (_target(page, target["pair_id"], revision) != target
            or native._hash(fragment) != previous["fragment_sha256"]
            or native._hash(outside) != previous["original_xml_sha256"]):
        raise OpsError("CONFLICT", "state_fragment_changed", stage="select")
    inspect_overlay(snapshot, page, previous, font)
    return target["pair_id"], previous["native_ids"], previous["names"]


def _originals(snapshot, page):
    owned = {row["object_id"] for row in page.overlay.values()}
    return [r for r in snapshot.index["objects"] if r["object_id"] not in owned]


def _member_bytes(snapshot, page, key):
    start, stop = page.spans[key]
    return snapshot.raw[page.part][start:stop]


def _readback(before, after, payload, fragment, page, op, protect, model, font, pair_id, revision):
    part = page.part
    _verify_parts(before, after, part, payload)
    result = read_page(after, op, protect, model, font)
    outside, actual = _sources(after, result)
    if (result.part != part or result.start != page.start or actual != fragment
            or outside != _sources(before, page)[0] or result.obstacles != page.obstacles
            or _originals(after, result) != _originals(before, page)):
        raise OpsError("VALIDATION_FAILED", "original_content_changed", stage="state_readback")
    target = _target(result, pair_id, revision)
    if page.overlay and target["objects"] != op["target"]["objects"]:
        raise OpsError("VALIDATION_FAILED", "state_ownership_drift", stage="state_readback")
    proof = inspect_overlay(after, result, model, font)
    model.update(target=target, readback=proof, fragment_sha256=native._hash(fragment),
                 original_xml_sha256=native._hash(outside), original_objects="unchanged",
                 thumbnail="not_refreshed", pixels="not_measured")
    writes = []
    for role, row in result.overlay.items():
        key = row["object_id"]
        if page.overlay and _member_bytes(before, page, key) == _member_bytes(after, result, key):
            continue
        prop = "insert" if not page.overlay else "native_route" if role == "edge" else "label_and_frame"
        writes.append({"property": prop, "role": role, "object_id": key})
    return writes


def state_bytes(head, op, protect):
    """Preview from the immutable ledger bytes, never from client geometry or caller XML."""
    try:
        previous = _prior(head, op)
        original = head["payload"]
        before = _snapshot(original, head["project_id"])
        font = Typography()
        page = read_page(before, op, protect, previous, font)
        part = page.part
        if previous:
            pair_id, ids, names = _old(before, page, previous, head["current_revision"], font)
        else:
            pair_id, ids, names = _allocate(before.trees[part], head, op)
        frames = previous["frames_px"] if previous else {}
        defaults = {k: previous[k] for k in ("font_pt", "placement")} if previous else {"font_pt": 18, "placement": "row"}
        request = {**defaults, **op}
        model = solve(page.slot, page.obstacles, frames, request, font)
        if any(model[k] != request[k] for k in ("labels", "placement", "font_pt")):
            raise OpsError("VALIDATION_FAILED", "state_intent_changed", stage="state_readback")
        model.update(native_ids=ids, names=names)
        fragment = serialize(model)
        raw = before.raw[part]
        payload = raw[:page.start] + fragment + raw[page.stop:]
        changed = raw != payload
        candidate = _candidate(original, before.raw, part, payload) if changed else original
        after = _snapshot(candidate, head["project_id"], "readback")
        writes = _readback(before, after, payload, fragment, page, op, protect, model, font,
                           pair_id, head["current_revision"]+int(changed))
        if changed != bool(writes):
            raise OpsError("VALIDATION_FAILED", "state_write_set_changed", stage="state_readback")
    except OpsError as exc:
        exc.details.setdefault("index", 0)
        if exc.status == "UNSUPPORTED":
            exc.details.setdefault("state_pair", {"status": "UNKNOWN"})
        raise
    except ImportError as exc:
        raise OpsError("UNSUPPORTED", "state_measurement_unavailable", stage="measure", index=0,
                       dependency=exc.name, state_pair={"status": "UNKNOWN"}) from exc
    except _ERRORS as exc:
        raise OpsError("VALIDATION_FAILED", "state_candidate_failed", stage="state_readback",
                       error=str(exc), index=0) from exc
    read_set = {**page.protection, "page_id": op["page_id"], "part": part, "slot": op["slot"],
                "obstacles_px": page.obstacles, "source_text": page.measures,
                "previous_target": op.get("target")}
    checks = {**after.index["checks"], "state_pair": model, "xml_delta": "pass",
              "untouched_parts": "pass", "protected_structure": "pass", "editable_as": "native_shapes"}
    delta = [{"part": part, "before_sha256": native._hash(raw), "after_sha256": native._hash(payload)}] if changed else []
    return candidate, {"changed_ids": [w["object_id"] for w in writes], "changed_parts": [part] if changed else [],
                       "part_delta": delta, "checks": checks, "read_set": read_set, "allowed_write_set": writes}
