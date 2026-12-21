"""Conservative static geometry for local layer changes on native slides.

Frames are x,y,width,height in integer EMU. Contact tests use twice the EMU
value, so odd extents do not lose half an EMU at a rectangle midpoint.
"""
from __future__ import annotations

from itertools import combinations
import re

import presentation_native as native
from presentation_native import A, MC, P
from presentation_ops_common import OpsError
from presentation_ops_objects import children, root


def _unsupported(reason, **details):
    raise OpsError("UNSUPPORTED", reason, stage="geometry", **details)


def _one(node, ns, name):
    found = children(node, ns, name)
    if len(found) != 1:
        _unsupported("missing_or_ambiguous_geometry", element=name)
    return found[0]


def _elements(node):
    return [n for n in node["children"] if n["kind"] == "element"]


def _number(attrs, key):
    value = attrs.get(key, "")
    if not re.fullmatch(r"-?[0-9]{1,12}", value):
        _unsupported("invalid_coordinate", field=key)
    return int(value)


def _coords(transform, *, group=False):
    names = ["off", "ext", "chOff", "chExt"] if group else ["off", "ext"]
    if _elements(transform) != [_one(transform, A, name) for name in names]:
        _unsupported("unresolved_transform")
    for child in _elements(transform):
        for key in child["attrs"]:
            _number(child["attrs"], key)
    data = native._transform(transform, [])["coordinates"]
    if group and (data["chOff"] != data["off"] or data["chExt"] != data["ext"]):
        _unsupported("non_identity_group")
    return data["off"]["x"], data["off"]["y"], data["ext"]["cx"], data["ext"]["cy"]


def _orientation(transform):
    attrs = transform["attrs"]
    if (attrs.keys() - {"rot", "flipH", "flipV"}
            or any(attrs.get(k, "0") not in ("0", "1", "true", "false") for k in ("flipH", "flipV"))):
        _unsupported("unresolved_transform")
    rotation = _number(attrs, "rot") if "rot" in attrs else 0
    if rotation % 5400000:
        _unsupported("unsupported_rotation")
    return (rotation // 5400000 % 4, attrs.get("flipH") in ("1", "true"),
            attrs.get("flipV") in ("1", "true"))


def group_frame(group, *, canvas=False):
    props = _one(group, P, "grpSpPr")
    if canvas and not _elements(props):
        return None
    xfrm = _one(props, A, "xfrm")
    if _elements(props) != [xfrm] or any(_orientation(xfrm)):
        _unsupported("non_identity_group")
    return _coords(xfrm, group=True)


def slide_size(snapshot, page):
    presentation, _ = native._ordered_slides(snapshot.trees, snapshot.relationships)
    size = _one(root(snapshot.trees[presentation]), P, "sldSz")["attrs"]
    canvas = _one(_one(root(snapshot.trees[page["part"]]), P, "cSld"), P, "spTree")
    group_frame(canvas, canvas=True)
    return _number(size, "cx"), _number(size, "cy")


def _fill(props):
    fills = [n for n in _elements(props) if native._local(n).endswith("Fill")]
    if len(fills) != 1:
        _unsupported("unresolved_fill")
    fill = fills[0]
    if native._is(fill, A, "noFill") and not _elements(fill):
        return "transparent"
    colors = _elements(fill)
    if (not native._is(fill, A, "solidFill") or len(colors) != 1
            or not native._is(colors[0], A, "srgbClr")
            or not re.fullmatch("[A-Fa-f0-9]{6}", colors[0]["attrs"].get("val", ""))):
        _unsupported("unresolved_fill")
    effects = _elements(colors[0])
    if effects:
        if len(effects) != 1 or not native._is(effects[0], A, "alpha"):
            _unsupported("unresolved_fill")
        value = effects[0]["attrs"].get("val")
        if value == "0":
            return "transparent"
        if value != "100000":
            _unsupported("unresolved_fill")
    return "opaque"


def _properties(tree, obj):
    node = native._node(tree, obj["binding"])
    if obj["relationship_ids"] or any(
            n.get("ns") == MC or native._local(n) in {"hlinkClick", "hlinkHover", "hlinkMouseOver", "fld", "blip"}
            for _, n in native._owned(node, [])):
        _unsupported("complex_layer_dependency", object_id=obj["object_id"])
    props = _one(node, P, "spPr")
    if children(props, A, "custGeom") or children(props, A, "scene3d") or children(props, A, "sp3d"):
        _unsupported("unsupported_geometry")
    return props, _one(props, A, "xfrm"), _one(props, A, "prstGeom")["attrs"].get("prst")


def _outline(node, props):
    """Conservative outward extent for a plain rectangle stroke, in whole EMU."""
    lines = children(props, A, "ln")
    if not lines:
        if any(ref["attrs"].get("idx") != "0" for style in children(node, P, "style")
               for ref in children(style, A, "lnRef")):
            _unsupported("unresolved_outline")
        return 0
    line = _one(props, A, "ln")
    if children(line, A, "noFill"):
        if any(native._local(c).endswith("Fill") and not native._is(c, A, "noFill") for c in _elements(line)):
            _unsupported("unresolved_outline")
        return 0
    width = _number(line["attrs"], "w")
    align = line["attrs"].get("algn", "ctr")
    if (width <= 0 or align not in {"ctr", "in"} or line["attrs"].get("cmpd", "sng") != "sng"
            or any(n["attrs"].get("type") != "none" for name in ("headEnd", "tailEnd")
                   for n in children(line, A, name))):
        _unsupported("unresolved_outline")
    return 0 if align == "in" else (width + 1)//2


def _unbounded_style(node):
    """Shape, text body and individual runs can each extend the painted area."""
    for _, item in native._owned(node, []):
        if item.get("ns") != A:
            continue
        name = native._local(item)
        if (name in {"spAutoFit", "effectDag", "scene3d", "sp3d"}
                or name == "effectLst" and _elements(item)
                or name == "prstTxWarp" and item["attrs"].get("prst") != "textNoShape"):
            return True
    return False


def rectangle(tree, obj, size):
    """Read the local frame. Call only for top-level or verified identity-group children."""
    try:
        if obj["type"] != "sp" or obj["connections"]:
            _unsupported("not_rectangle")
        props, xfrm, preset = _properties(tree, obj)
        if preset != "rect" or any(_orientation(xfrm)):
            _unsupported("not_axis_aligned_rectangle")
        node = native._node(tree, obj["binding"])
        # A slide background fill overrides the local solid colour. A resize-to-fit
        # shape can change its physical bounds when Office opens or groups it.
        if node["attrs"].get("useBgFill", "0") not in ("0", "false"):
            _unsupported("unresolved_fill")
        if children(node, P, "style") and not children(props, A, "effectLst"):
            _unsupported("unresolved_source_effects")
        if _unbounded_style(node) or any(not r["editable"] for r in obj["runs"]):
            _unsupported("complex_layer_style")
        x, y, w, h = _coords(xfrm)
        pad = _outline(node, props)
        box = [x-pad, y-pad, w+2*pad, h+2*pad]
        if x < pad or y < pad or w <= 0 or h <= 0 or x + w + pad > size[0] or y + h + pad > size[1]:
            _unsupported("layer_out_of_bounds", frame_emu=[x, y, w, h], bounds_emu=box, slide_emu=list(size))
        return {"frame_emu": [x, y, w, h], "bounds_emu": box, "fill": _fill(props),
                "text": any(r["text"].strip() for r in obj["runs"])}
    except OpsError as exc:
        exc.details.setdefault("object_id", obj["object_id"])
        raise


def _overlap(a, b):
    return all(max(a[k], b[k]) < min(a[k] + a[k+2], b[k] + b[k+2]) for k in (0, 1))


def overlap_policy(facts, op):
    """Group formation, overlap, and reversal are three independent grants."""
    groups = op.get("groups", [])
    for plate, label in groups:
        back, front = facts[plate], facts[label]
        if (back["text"] or not front["text"] or back["fill"] != "opaque"
                or back["frame_emu"] != front["frame_emu"]):
            _unsupported("invalid_plate_label_pair", pair=[plate, label])
    allowed = set(map(frozenset, op.get("allow_overlap", [])))
    overlaps, forbidden, required, target = [], [], [], {}
    for a, b in combinations(facts, 2):
        if not _overlap(facts[a]["bounds_emu"], facts[b]["bounds_emu"]):
            continue
        overlaps.append([a, b])
        if frozenset((a, b)) not in allowed:
            forbidden.append([a, b])
        if facts[a]["text"] and facts[b]["text"]:
            _unsupported("overlapping_text_rectangles", pair=[a, b])
        if facts[a]["text"] == facts[b]["text"]:
            continue
        p, t = (b, a) if facts[a]["text"] else (a, b)
        required.append([p, t])
        # For coincident plates, connectors must terminate at the physical
        # rectangle, not its transparent text overlay or a hidden backing.
        if facts[p]["frame_emu"] == facts[t]["frame_emu"]:
            owner = t if facts[t]["fill"] == "opaque" else p
            if facts[owner]["fill"] != "opaque" or p in target or t in target:
                _unsupported("ambiguous_plate_owner", pair=[p, t])
            target[p] = target[t] = owner
    if forbidden:
        raise OpsError("CONFLICT", "layer_overlap_forbidden", stage="geometry",
                       layer={"status": "INFEASIBLE", "forbidden_overlaps": forbidden,
                              "scope": "fixed_frames", "expanded": 0})
    return overlaps, required, target


def _sites(frame):
    x, y, w, h = frame
    x, y = x*2, y*2
    return ((x+w, y), (x, y+h), (x+w, y+2*h), (x+2*w, y+h))


def _ends(xfrm):
    x, y, w, h = _coords(xfrm)
    if min(w, h) < 0 or w + h <= 0:
        _unsupported("invalid_connector_bounds")
    rotation, flip_x, flip_y = _orientation(xfrm)
    dx, dy = (-w if flip_x else w), (-h if flip_y else h)
    for _ in range(rotation):
        dx, dy = -dy, dx
    cx, cy = 2*x + w, 2*y + h
    return ((cx-dx, cy-dy), (cx+dx, cy+dy))


def _coincident(tree, objects, selected):
    """Index local rectangle peers once, without requiring unrelated art to be editable."""
    boxes = {}
    for key, row in objects.items():
        if row["part"] != tree["part"] or row["type"] != "sp" or row["effective_hidden"]:
            continue
        if key in selected:
            frame = selected[key]["frame_emu"]
        elif not row["parent_id"]:
            try:
                props = _one(native._node(tree, row["binding"]), P, "spPr")
                if _one(props, A, "prstGeom")["attrs"].get("prst") != "rect":
                    continue
                frame = _coords(_one(props, A, "xfrm"))
            except OpsError:
                continue  # No explicit rectangle frame. External visibility remains unmeasured.
        else:
            continue
        boxes.setdefault(tuple(frame), []).append(key)
    return boxes


def _owner(tree, objects, selected, owners, size, peers, key, fact):
    # A connector can leave the selection. Its other end must still attach
    # to the physical member of a coincident plate/text pair.
    if len(peers) == 1 or all(k in selected for k in peers):
        return owners.get(key, key)
    if len(peers) != 2:
        _unsupported("ambiguous_plate_owner", members=peers)
    other = next(k for k in peers if k != key)
    row = objects[other]
    if row["conditional_branches"] or row["placeholder"] is not None:
        _unsupported("unverified_connector_target", target=other)
    peer = selected[other] if other in selected else rectangle(tree, row, size)
    if fact["text"] == peer["text"]:
        _unsupported("ambiguous_plate_owner", members=peers)
    plate, label = (other, key) if fact["text"] else (key, other)
    # Any pair with an unselected member has a fixed relative order.
    if objects[plate]["sibling_index"] >= objects[label]["sibling_index"]:
        _unsupported("unverified_plate_order", pair=[plate, label])
    return label if (fact if label == key else peer)["fill"] == "opaque" else plate


def connections(tree, objects, selected, owners, size):
    """Verify both endpoints of every connector incident to the selection."""
    affected = {objects[k]["native_id"] for k in selected}
    claimed = set()
    checked = []
    boxes = None
    for obj in objects.values():
        links = obj["connections"]
        if obj["part"] != tree["part"] or not any(link["id"] in affected for link in links):
            continue
        where = {"object_id": obj["object_id"]}
        if (obj["type"] != "cxnSp" or obj["parent_id"] or obj["conditional_branches"]
                or obj["locks"] or obj["effective_hidden"] or obj["placeholder"] is not None
                or [link["kind"] for link in links] != ["stCxn", "endCxn"]):
            _unsupported("unverified_connector", **where)
        _, xfrm, preset = _properties(tree, obj)
        if not re.fullmatch(r"(?:line|straightConnector1|(?:curved|bent)Connector[2-5])", preset or ""):
            _unsupported("unverified_connector_preset", **where)
        parent = _one(_one(native._node(tree, obj["binding"]), P, "nvCxnSpPr"), P, "cNvCxnSpPr")
        checked_links = []
        for link, point in zip(links, _ends(xfrm)):
            binding = link["binding"]
            if (native._node(tree, binding[:-1]) is not parent or len(link["object_ids"]) != 1
                    or link["site_check"] != "pass"):
                _unsupported("unverified_connector_target", **where)
            key, site = link["object_ids"][0], int(link["idx"])
            endpoint = objects[key]
            if (endpoint["conditional_branches"] or endpoint["effective_hidden"] or endpoint["locks"]
                    or endpoint["placeholder"] is not None or endpoint["parent_id"] and key not in selected):
                _unsupported("unverified_connector_target", target=key, **where)
            fact = selected[key] if key in selected else rectangle(tree, endpoint, size)
            if boxes is None:
                boxes = _coincident(tree, objects, selected)
            peers = boxes[tuple(fact["frame_emu"])]
            owner = _owner(tree, objects, selected, owners, size, peers, key, fact)
            if fact["fill"] != "opaque" or owner != key:
                raise OpsError("VALIDATION_FAILED", "wrong_physical_target", stage="geometry",
                               target=key, expected=owner if owner != key else None, **where)
            expected = _sites(fact["frame_emu"])[site]
            gap = max(abs(a-b) for a, b in zip(point, expected))
            if gap > 2:
                raise OpsError("VALIDATION_FAILED", "connector_detached", stage="geometry",
                               target=key, site=site, max_error_emu=gap/2, **where)
            claimed.add(tuple(binding))
            checked_links.append({"kind": link["kind"], "object_id": key, "native_id": link["id"],
                                  "site": site, "contact": "pass", "max_error_emu": gap/2})
        checked.append({**where, "native_id": obj["native_id"], "preset": preset, "ends": checked_links,
                        "whole_path": "not_measured", "post_edit": "not_measured"})
    for path, node in native._walk(tree):
        if ((native._is(node, A, "stCxn") or native._is(node, A, "endCxn"))
                and node["attrs"].get("id") in affected and tuple(path) not in claimed):
            _unsupported("unclaimed_connection", binding=path)
    return checked
