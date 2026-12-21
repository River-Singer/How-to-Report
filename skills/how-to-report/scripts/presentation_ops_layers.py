"""Managed local layer edits. No object cache, writer-supplied order or XML input."""
from __future__ import annotations

from collections import Counter
from itertools import combinations
import re

import presentation_native as native
from presentation_native import A, P
from presentation_ops_common import OpsError
from presentation_ops_layers_geometry import (
    connections, group_frame, overlap_policy, rectangle, slide_size,
)
from presentation_ops_layers_order import MAX_STATES, plan_order
from presentation_ops_native import (
    _ERRORS, _candidate, _element_offsets, _protection, _snapshot, _verify_parts,
)
from presentation_ops_objects import children, root


def _objects(snapshot):
    rows = snapshot.index["objects"]
    objects = {r["object_id"]: r for r in rows}
    if len(objects) != len(rows):
        raise OpsError("CONFLICT", "ambiguous_identity", stage="select")
    return objects


def _selection(snapshot, op, protect):
    objects = _objects(snapshot)
    read_set = _protection(snapshot, protect, objects)
    page = next((p for p in snapshot.index["pages"] if p["page_id"] == op["page_id"]), None)
    if not page:
        raise OpsError("CONFLICT", "unknown_page", stage="select", page_id=op["page_id"])
    part = page["part"]
    tree = snapshot.trees[part]
    if page["hidden"]:
        raise OpsError("UNSUPPORTED", "hidden_page", stage="select")
    if page["animation_targets"] or children(root(tree), P, "timing"):
        raise OpsError("UNSUPPORTED", "animated_slide", stage="select")
    counts = Counter(n["attrs"]["id"] for _, n in native._walk(tree) if native._is(n, P, "cNvPr"))
    rows = []
    for member in op["members"]:
        key = member["object_id"]
        where = {"stage": "select", "object_id": key}
        obj = objects.get(key)
        if not obj:
            raise OpsError("CONFLICT", "unknown_object", **where)
        if obj["page_id"] != page["page_id"] or member["binding"] != obj["binding"]:
            raise OpsError("CONFLICT", "layer_binding_changed", **where)
        if part in read_set["protected_parts"] or key in read_set["protected_object_ids"]:
            raise OpsError("CONFLICT", "protected_target", **where)
        if obj["locks"]:
            raise OpsError("CONFLICT", "native_lock", locks=obj["locks"], **where)
        for condition, reason in (
            (obj["scope"] != "slide" or obj["part"] != part, "inherited_layer"),
            (obj["conditional_branches"], "conditional_branch"),
            (obj["parent_id"] or len(obj["binding"]) != 4, "nested_layer"),
            (obj["effective_hidden"], "hidden_layer"),
            (obj["placeholder"] is not None, "unresolved_placeholder"),
        ):
            if condition:
                raise OpsError("UNSUPPORTED", reason, **where)
        if counts[obj["native_id"]] != 1:
            raise OpsError("CONFLICT", "ambiguous_identity", **where)
        rows.append(obj)
    rows.sort(key=lambda r: r["binding"])
    order = [r["object_id"] for r in rows]
    indices = [r["sibling_index"] for r in rows]
    if (indices != list(range(indices[0], indices[0]+len(rows)))
            or len({tuple(r["binding"][:-1]) for r in rows}) != 1):
        raise OpsError("UNSUPPORTED", "noncontiguous_selection", stage="select")
    size = slide_size(snapshot, page)
    facts = {r["object_id"]: rectangle(tree, r, size) for r in rows}
    overlaps, required, owners = overlap_policy(facts, op)
    links = connections(tree, objects, facts, owners, size)
    read_set.update(page_id=page["page_id"], part=part, order=order, members=op["members"],
                    frames=facts, slide_emu=list(size), connections=links, overlaps=overlaps)
    return rows, read_set, required, owners


def _plan(op, order, required):
    groups = op.get("groups", [])
    allowed = set(map(frozenset, op.get("allow_group", [])))
    missing = [group for group in groups if frozenset(group) not in allowed]
    decision = plan_order(order, groups, [*op.get("must_below", []), *required],
                          op.get("can_flip", []), op.get("requestable", []),
                          budget=op.get("budget", MAX_STATES))
    if missing and decision["status"] in {"OPTIMAL", "NEEDS_PERMISSION"}:
        decision = {"status": "NEEDS_PERMISSION", "expanded": decision["expanded"],
                    "needed_permissions": decision.get("needed_permissions", []),
                    "needed_groups": missing, "projected_cost": decision.get("projected_cost", decision.get("cost"))}
    if decision["status"] != "OPTIMAL":
        status = str(decision["status"])
        raise OpsError("CONFLICT", "layer_" + status.lower(), stage="solve", layer=decision)
    return decision


def _spans(raw, tree, rows):
    """Return ranges through the closing '>' of nonempty native elements."""
    bindings = {tuple(r["binding"]) for r in rows}
    encoding, offsets = _element_offsets(raw, tree, bindings)
    if encoding != "utf-8":
        raise OpsError("UNSUPPORTED", "xml_encoding", stage="patch", encoding=encoding)
    result = {}
    for row in rows:
        start, stop, name = offsets[tuple(row["binding"])]
        closing = re.compile(b"</" + re.escape(name.encode()) + rb"[ \t\r\n]*>").match(raw, stop)
        if not closing:
            raise OpsError("VALIDATION_FAILED", "invalid_layer_span", stage="patch")
        result[row["object_id"]] = start, closing.end()
    return result


def _window(raw, spans):
    spans = sorted(spans.values())
    gaps = [raw[prev[1]:cur[0]] for prev, cur in zip(spans, spans[1:])]
    if any(gap.strip(b" \t\r\n") for gap in gaps):
        raise OpsError("UNSUPPORTED", "unselected_xml_in_window", stage="patch")
    return raw[:spans[0][0]], gaps, raw[spans[-1][1]:]


def _group_ids(tree, groups):
    identities = [n["attrs"] for _, n in native._walk(tree) if native._is(n, P, "cNvPr")]
    used = {int(item["id"]) for item in identities}
    names = {item.get("name", "").casefold() for item in identities}
    number = max(used)
    result = {}
    for p, t in groups:
        while True:
            number = number + 1 if number < 2**32 - 1 else 1
            name = f"HTR Group {number}"
            if number not in used and name.casefold() not in names:
                break
        used.add(number)
        result[p] = (t, str(number), name)
    return result


def _wrapper(number, name, frame, raw):
    # New declarations may not shadow a prefix used by a child fragment.
    marker = b"htr"
    while marker + b"p:" in raw or marker + b"a:" in raw:
        marker += b"_"
    p, a = marker.decode() + "p", marker.decode() + "a"
    x, y, w, h = frame
    opening = (
        f'<{p}:grpSp xmlns:{p}="{P}" xmlns:{a}="{A}"><{p}:nvGrpSpPr>'
        f'<{p}:cNvPr id="{number}" name="{name}"/><{p}:cNvGrpSpPr/><{p}:nvPr/>'
        f'</{p}:nvGrpSpPr><{p}:grpSpPr><{a}:xfrm>'
        f'<{a}:off x="{x}" y="{y}"/><{a}:ext cx="{w}" cy="{h}"/>'
        f'<{a}:chOff x="{x}" y="{y}"/><{a}:chExt cx="{w}" cy="{h}"/>'
        f'</{a}:xfrm></{p}:grpSpPr>'
    )
    return opening.encode(), f"</{p}:grpSp>".encode()


def _patch(raw, spans, window, order, facts, groups):
    prefix, gaps, suffix = window
    pieces = {key: raw[a:b] for key, (a, b) in spans.items()}
    for p, (t, number, name) in groups.items():
        opening, closing = _wrapper(number, name, facts[p]["frame_emu"], raw)
        pieces[p] = opening + pieces[p]
        pieces[t] += closing
    return prefix + b"".join(pieces[key] + gap for key, gap in zip(order, [*gaps, b""])) + suffix


def _verify(condition, reason, **details):
    if not condition:
        raise OpsError("VALIDATION_FAILED", reason, stage="readback", **details)


def _readback(before, after, payload, old, groups, decision, read_set, owners, op):
    """Check actual order, membership, world frames, bytes, targets and identity changes."""
    part = read_set["part"]
    _verify_parts(before, after, part, payload)
    tree = after.trees[part]
    objects = _objects(after)
    new_ids = {number for _, number, _ in groups.values()}
    wanted = {r["native_id"] for r in old} | new_ids
    rows = [r for r in objects.values() if r["part"] == part and r["native_id"] in wanted]
    by_number = {r["native_id"]: r for r in rows}
    _verify(len(rows) == len(wanted) and set(by_number) == wanted, "layer_identity_mismatch")
    current = {r["object_id"]: by_number[r["native_id"]] for r in old}
    remaining = set(_objects(before)) - current.keys()
    _verify(remaining == objects.keys() - {r["object_id"] for r in rows}, "outside_identity_changed")
    back = {new["object_id"]: key for key, new in current.items()}
    order = [back[r["object_id"]] for r in rows if r["native_id"] not in new_ids]
    _verify(order == decision["order"], "layer_order_mismatch")
    flips = [[a, b] for a, b in combinations(current, 2) if order.index(a) > order.index(b)]
    _verify(flips == decision["flips"] and len(flips) == decision["cost"]
            and set(map(frozenset, flips)) <= set(map(frozenset, op.get("can_flip", [])))
            and all(order.index(a) < order.index(b) for a, b in op.get("must_below", [])),
            "unexpected_layer_reversal")
    spans = _spans(payload, tree, rows)
    source = before.raw[part]
    parents, containers = {}, []
    for p, (t, number, name) in groups.items():
        row = by_number[number]
        node = native._node(tree, row["binding"])
        children_ids = [current[p]["object_id"], current[t]["object_id"]]
        _verify(row["type"] == "grpSp" and row["name"] == name and row["parent_id"] is None
                and not row["locks"] and not row["effective_hidden"] and not row["conditional_branches"]
                and group_frame(node) == tuple(read_set["frames"][p]["frame_emu"])
                and [r["object_id"] for r in rows if r["parent_id"] == row["object_id"]] == children_ids
                and order.index(t) == order.index(p)+1, "invalid_group_readback")
        start, end = spans[row["object_id"]]
        opening, closing = _wrapper(number, name, read_set["frames"][p]["frame_emu"], source)
        _verify(payload[start:spans[children_ids[0]][0]] == opening
                and payload[spans[children_ids[1]][1]:end] == closing, "group_wrapper_changed")
        parents[p] = parents[t] = row["object_id"]
        containers.append({"object_id": row["object_id"], "native_id": number,
                           "binding": row["binding"], "name": name, "children": children_ids})
    original = _spans(source, before.trees[part], old)
    prefix, gaps, suffix = _window(source, original)
    outer = [spans[r["object_id"]] for r in rows if not r["parent_id"]]
    _verify(outer and payload[:outer[0][0]] == prefix and payload[outer[-1][1]:] == suffix,
            "outside_window_changed")
    for i, (a, b) in enumerate(zip(order, order[1:])):
        left, right = current[a]["object_id"], current[b]["object_id"]
        if parents.get(a) != parents.get(b):
            left, right = parents.get(a, left), parents.get(b, right)
        _verify(payload[spans[left][1]:spans[right][0]] == gaps[i], "unexpected_gap_change")
    mapping, facts, restored = [], {}, []
    for previous in old:
        key = previous["object_id"]
        obj = current[key]
        new_key = obj["object_id"]
        a, b = spans[new_key]
        piece = payload[a:b]
        start, end = original[key]
        _verify(obj["parent_id"] == parents.get(key) and (new_key != key) == (key in parents)
                and piece == source[start:end]
                and native._node(tree, obj["binding"]) == native._node(before.trees[part], previous["binding"]),
                "member_changed", object_id=key)
        facts[new_key] = rectangle(tree, obj, read_set["slide_emu"])
        _verify(facts[new_key] == read_set["frames"][key], "layer_geometry_changed", object_id=key)
        restored.append(piece)
        mapping.append({"native_id": obj["native_id"], "fragment_sha256": native._hash(piece),
                        "old_object_id": key, "new_object_id": new_key,
                        "old_parent_id": previous["parent_id"], "new_parent_id": obj["parent_id"],
                        "old_binding": previous["binding"], "new_binding": obj["binding"],
                        "old_run_ids": [r["run_id"] for r in previous["runs"]],
                        "new_run_ids": [r["run_id"] for r in obj["runs"]]})
    inverse = prefix + b"".join(piece+gap for piece, gap in zip(restored, [*gaps, b""])) + suffix
    _verify(inverse == source, "layer_inverse_failed")
    new_owners = {current[key]["object_id"]: current[target]["object_id"] for key, target in owners.items()}
    links = connections(tree, objects, facts, new_owners, read_set["slide_emu"])
    expected = [{**r, "ends": [{**end, "object_id": current.get(end["object_id"], end)["object_id"]}
                               for end in r["ends"]]} for r in read_set["connections"]]
    _verify(links == expected, "layer_connection_changed")
    return {**decision, "mapping": mapping, "groups": containers, "connections": links,
            "world_frames": "pass", "member_bytes": "pass", "outside_window": "pass",
            "inverse_xml_sha256": native._hash(inverse), "thumbnail": "not_refreshed",
            "external_visibility": "not_measured", "post_edit": "not_measured"}


def compose_bytes(data: bytes, project_id: str, operations: list, protect: list, requirements: dict):
    """Take a validated single-operation batch and derive a new plan from source bytes."""
    if (len(operations) != 1 or operations[0].get("op") != "layer.compose"
            or requirements.keys() - {"editable_as", "allow_loss"}
            or requirements.get("editable_as", "native_shapes") != "native_shapes"
            or requirements.get("allow_loss", False) is not False):
        raise OpsError("UNSUPPORTED", "unsupported_layer_operation", stage="select", index=0)
    op = operations[0]
    try:
        before = _snapshot(data, project_id)
        rows, read_set, required, owners = _selection(before, op, protect)
        part = read_set["part"]
        tree, source = before.trees[part], before.raw[part]
        spans = _spans(source, tree, rows)
        window = _window(source, spans)
        decision = _plan(op, read_set["order"], required)
        groups = _group_ids(tree, op.get("groups", []))
        payload = _patch(source, spans, window, decision["order"], read_set["frames"], groups)
        candidate = _candidate(data, before.raw, part, payload) if payload != source else data
        after = _snapshot(candidate, project_id, "readback")
        layer = _readback(before, after, payload, rows, groups, decision, read_set, owners, op)
    except OpsError as exc:
        exc.details.setdefault("index", 0)
        raise
    except _ERRORS as exc:
        raise OpsError("VALIDATION_FAILED", "candidate_failed", stage="patch", error=str(exc), index=0) from exc
    changed = [r["old_object_id"] for r in layer["mapping"]
               if r["new_parent_id"] or any(r["old_object_id"] in pair for pair in layer["flips"])]
    write_set = [{"property": "sibling_order", "pair": pair} for pair in layer["flips"]]
    write_set.extend({"property": "parent_group", "pair": pair} for pair in op.get("groups", []))
    delta = [{"part": part, "before_sha256": native._hash(source),
              "after_sha256": native._hash(payload)}] if changed else []
    checks = {**after.index["checks"], "xml_delta": "pass", "layer": layer,
              "untouched_parts": "pass", "protected_structure": "pass",
              "editable_as": "native_shapes", "text_fit": "not_measured"}
    return candidate, {"changed_ids": changed, "changed_parts": [part] if changed else [],
                       "part_delta": delta, "checks": checks, "read_set": read_set,
                       "allowed_write_set": write_set}


def restored_mapping(index, layer):
    """Reverse only a verified receipt, checking restored identities against the actual bytes."""
    objects = {r["object_id"]: r for r in index["objects"]}
    inverse = []
    for item in layer["mapping"]:
        obj = objects.get(item["old_object_id"])
        _verify(obj and obj["native_id"] == item["native_id"] and obj["binding"] == item["old_binding"]
                and obj["parent_id"] == item["old_parent_id"]
                and [r["run_id"] for r in obj["runs"]] == item["old_run_ids"], "restore_mapping_mismatch")
        row = dict(item)
        for key in ("binding", "object_id", "parent_id", "run_ids"):
            row["old_" + key], row["new_" + key] = item["new_" + key], item["old_" + key]
        inverse.append(row)
    removed = [row["object_id"] for row in layer["groups"]]
    _verify(not set(removed).intersection(objects), "restore_group_mismatch")
    return {"status": "RESTORED", "mapping": inverse, "removed_group_ids": removed}
