"""Read-only endpoint checks for editable DrawingML connectors and local SVG.

Check actual connection references separately from contact, externally declared
intent and subsequent movement. Neither a matching outline nor proximity can
supply a missing declaration.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import math
import re
from xml.etree import ElementTree as ET

from pptx_visibility import A, P, _IDENTITY, _transform, _transform_int, native_uint

# SVG uses four decimal places. Each axis undergoes independent rounding of
# offset, extent and target. Three EMU cover that error in standard HTR output.
TOLERANCE_EMU = 3
DIRECTIONS = ((0, -1), (-1, 0), (0, 1), (1, 0))
_DIAG = math.sqrt(0.5)
_ELLIPSE = ((0, -1), (-_DIAG, -_DIAG), (-1, 0), (-_DIAG, _DIAG),
            (0, 1), (_DIAG, _DIAG), (1, 0), (_DIAG, -_DIAG))
_STATIONS = {"rect": DIRECTIONS, "roundRect": DIRECTIONS, "diamond": DIRECTIONS, "ellipse": _ELLIPSE}
_LINES = {"line", "straightConnector1", *(f"{t}Connector{i}" for t in ("bent", "curved") for i in range(2, 6))}
_TRUE = {"1", "true", "on"}
_BOOL = _TRUE | {"0", "false", "off"}
_ENDS = (("start", "stCxn"), ("end", "endCxn"))


def expected_from_objects(objects: list[dict]) -> list[dict] | None:
    """Keep opt-in endpoint declarations separate from facts in the final file."""
    return [item for row in objects for item in
            (row.get("canvas_svg", {}).get("snap_diagnostics", {}).get("required") or [])] or None


def _key(value):
    n = native_uint(value)
    return str(n) if n is not None else None


@dataclass
class Shape:
    native_id: str | None
    name: str
    parent: str | None
    preset: str | None
    points: tuple | None = None
    problem: str | None = None


def canvas_target(native_id, name, parent, preset, box):
    """Compute sites in the lowered SVG's own space, before final EMU rounding."""
    if not box or preset not in _STATIONS:
        return Shape(native_id, name, parent, preset, problem="unsupported_target")
    x, y, w, h = box
    if min(w, h) <= 0:
        return Shape(native_id, name, parent, preset, problem="degenerate_target")
    points = tuple((x+(1+u)*w/2, y+(1+v)*h/2) for u, v in _STATIONS[preset])
    return Shape(native_id, name, parent, preset, points=points)


def canvas_edge(name, parent, preset, start, end):
    if preset not in _LINES or start == end:
        return Shape(None, name, parent, preset, problem="unsupported_connector")
    return Shape(None, name, parent, preset, points=(start, end))


def _one(node, path):
    if node is not None:
        hits = node.findall(path)
        if len(hits) == 1:
            return hits[0]
    return None


def _flag_ok(xfrm):
    return all(xfrm.get(k, "0") in _BOOL for k in ("flipH", "flipV"))


def _coords(xfrm, tag, keys):
    elem = _one(xfrm, A + tag)
    if elem is None or any(not re.fullmatch(r"-?[0-9]{1,14}", elem.get(k, "")) for k in keys):
        raise ValueError("incomplete transform")
    return tuple(int(elem.get(k)) for k in keys)


def _group_world(node, world, root):
    props = _one(node, P + "grpSpPr")
    xfrm = _one(props, A + "xfrm")
    if props is None or xfrm is None:
        if root and len(node.findall(P + "grpSpPr")) <= 1 and not node.findall(f"{P}grpSpPr/{A}xfrm"):
            return world
        return None
    if not _flag_ok(xfrm) or any(props.find(A + k) is not None for k in ("scene3d", "sp3d")):
        return None
    try:
        for tag, keys in (("off", ("x", "y")), ("ext", ("cx", "cy")),
                          ("chOff", ("x", "y")), ("chExt", ("cx", "cy"))):
            _coords(xfrm, tag, keys)
        if root and any(xfrm.get(k) in _TRUE for k in ("flipH", "flipV")):
            return None
    except ValueError:
        return None
    mapped = _transform(xfrm, world, group=True, root=root)
    if mapped is not None and any(abs(n) > 10**14 for n in mapped):
        return None
    return mapped


def _points(xfrm, world, offsets, *, connector):
    """Flip about the center before rotating. HTR emits native quarter turns."""
    if xfrm is None or world is None or not _flag_ok(xfrm):
        return None
    try:
        x, y = _coords(xfrm, "off", ("x", "y"))
        w, h = _coords(xfrm, "ext", ("cx", "cy"))
        turns, extra = divmod(_transform_int(xfrm.get("rot", "0"), rotation=True), 5400000)
    except ValueError:
        return None
    if extra or min(w, h) < 0 or not (w + h if connector else w * h):
        return None
    l, t, sx, sy = world
    if turns % 2 and abs(sx) != abs(sy):
        return None
    fx = -1 if xfrm.get("flipH") in _TRUE else 1
    fy = -1 if xfrm.get("flipV") in _TRUE else 1
    points = []
    for u, v in offsets:
        dx, dy = fx*w*u, fy*h*v
        for _ in range(turns % 4):
            dx, dy = -dy, dx
        px, py = l + sx*(2*x+w+dx)/2, t + sy*(2*y+h+dy)/2
        if max(abs(px), abs(py)) > 10**14:
            return None
        points.append((px, py))
    return tuple(points)


def _drawing_shape(node, identity, parent, world, hidden, ids):
    key = _key(identity.get("id")) if identity is not None else None
    name = identity.get("name", "") if identity is not None else ""
    props = _one(node, P + "spPr")
    geom = _one(props, A + "prstGeom")
    preset = geom.get("prst") if geom is not None else None
    obj = Shape(key, name, parent, preset)
    connector = node.tag == P + "cxnSp"
    if key is None:
        obj.problem = "invalid_native_id"
    elif ids[key] != 1:
        obj.problem = "duplicate_native_id"
    elif hidden:
        obj.problem = "hidden_or_unresolved"
    elif (props is None or any(props.find(A + k) is not None for k in ("scene3d", "sp3d", "custGeom"))
          or (preset not in _LINES if connector else node.tag != P + "sp" or preset not in _STATIONS)):
        obj.problem = "unsupported_connector" if connector else "unsupported_target"
    else:
        offsets = ((-1, -1), (1, 1)) if connector else _STATIONS[preset]
        obj.points = _points(_one(props, A + "xfrm"), world, offsets, connector=connector)
        if obj.points is None:
            obj.problem = "unresolved_transform"
    return obj


def _drawings(slide):
    tree = _one(slide, f"{P}cSld/{P}spTree")
    ids = Counter(_key(x.get("id")) for x in slide.iter(P + "cNvPr"))
    shapes, connectors = [], []
    by_id = {}

    def visit(container, world, parent=None, hidden=False, depth=0):
        if depth > 64:
            return
        world = _group_world(container, world, depth == 0)
        for item in container:
            if item.tag not in {P+"sp", P+"pic", P+"graphicFrame", P+"grpSp", P+"cxnSp"}:
                continue
            identity = _one(item, f"*/{P}cNvPr")
            blocked = hidden or identity is None or identity.get("hidden", "0") not in {"0", "false", "off"}
            shape = _drawing_shape(item, identity, parent, world, blocked, ids)
            if item.tag == P + "cxnSp":
                connectors.append((shape, item))
            else:
                shapes.append(shape)
                if shape.native_id is not None and ids[shape.native_id] == 1:
                    by_id[shape.native_id] = shape
            if item.tag == P + "grpSp":
                visit(item, world, shape.name,
                      blocked or shape.problem in {"invalid_native_id", "duplicate_native_id"}, depth+1)

    if tree is not None:
        root = _one(tree, f"{P}nvGrpSpPr/{P}cNvPr")
        visit(tree, _IDENTITY, hidden=root is not None and root.get("hidden", "0") not in {"0", "false", "off"})
    return ids, shapes, connectors, by_id


def _point(point):
    return [round(float(v), 6) for v in point] if point is not None else None


def endpoint(connector, index, target, target_id, site, reason=None):
    """Bind a resolved declaration to one actual station. Retain unknowns."""
    p = connector.points[index] if connector.points else None
    station = contact = gap = None
    if reason is None:
        if target is None:
            reason = "missing_target"
        elif site is None or (target.preset in _STATIONS and site >= len(_STATIONS[target.preset])):
            reason = "invalid_site"
        elif connector.problem or target.problem:
            reason = connector.problem or target.problem
        elif target.points is None or p is None:
            reason = "unresolved_transform"
        else:
            station = target.points[site]
            if all(isinstance(v, Fraction) for v in (*p, *station)):
                # Subtract before rounding: scaled groups can move a bound
                # station just outside tolerance while its display still ties.
                squared = sum((u-v)**2 for u, v in zip(p, station))
                contact = squared <= TOLERANCE_EMU**2
                distance = math.sqrt(squared)
            else:
                distance = math.dist(p, station)
                contact = distance <= TOLERANCE_EMU
            gap = round(distance, 6)
            if not contact:
                reason = "detached"
    point = _point(p)
    result = {"target_id": target_id, "target_name": target.name if target else None, "site": site,
              "bound": target is not None and site is not None and reason != "invalid_site",
              "point_emu": point, "site_emu": _point(station), "contact": contact,
              "gap_emu": gap, "intent": None, "reason": reason}
    # Keep the existing six-place display. A scaled group can put the exact
    # radius on a hard limit even when rounded endpoints put it just below.
    if p is not None and point is not None and all(isinstance(v, Fraction) for v in p) and any(
            Fraction(str(rounded)) != v for rounded, v in zip(point, p)):
        # Bound decimal conversion, including on a Python runtime with the
        # minimum configurable (640 digits) integer-to-string limit.
        bounded = all(max(v.numerator.bit_length(), v.denominator.bit_length()) <= 2048 for v in p)
        result["point_emu_ratio"] = [str(v) for v in p] if bounded else None
    return result


def connection(connector, start, end):
    count = int(start["bound"]) + int(end["bound"])
    return {"native_id": connector.native_id, "name": connector.name, "parent": connector.parent,
            "preset": connector.preset, "start": start, "end": end, "bound_ends": count,
            "both_contact": count == 2 and start["contact"] is True and end["contact"] is True}


def summarize(rows, *, stage, required=None, matched=None, issues=None):
    findings = list(issues or [])
    for row in rows:
        for side, _ in _ENDS:
            end = row[side]
            if end["reason"] and not (end["reason"] == "unbound" and not row["bound_ends"]):
                findings.append({"name": row["name"], "native_id": row["native_id"],
                                 "end": side, "reason": end["reason"]})
    n = Counter(r["bound_ends"] for r in rows)
    return {"stage": stage, "total": len(rows), "any_bound": n[1]+n[2],
            "single_bound": n[1], "both_bound": n[2], "unbound": n[0],
            "both_contact": sum(r["both_contact"] for r in rows),
            "required": required, "matched": matched,
            "requirements_met": None if not required else matched == len(required),
            "issues": findings, "connectors": rows,
            "tolerance_emu": TOLERANCE_EMU, "post_edit": "not_measured"}


def _lookup(shapes):
    index = defaultdict(list)
    for n, shape in enumerate(shapes):
        index["native_id", shape.native_id].append(n)
        index["name", shape.name].append(n)
    return index


def _selector(index, shapes, spec, *, endpoint=False):
    if not isinstance(spec, dict) or len({"name", "native_id"}.intersection(spec)) != 1:
        raise ValueError("Declare exactly one name or native_id per connection selector")
    field = "name" if "name" in spec else "native_id"
    allowed = {field, "parent", "site"} if endpoint else {field, "parent", "start", "end"}
    if (spec.keys() - allowed or not isinstance(spec[field], str) or not spec[field]
            or field == "native_id" and _key(spec[field]) != spec[field]
            or "parent" in spec and (not isinstance(spec["parent"], str) or not spec["parent"])):
        raise ValueError("Invalid connection selector")
    if endpoint and (type(spec.get("site")) is not int or not 0 <= spec["site"] <= 0xFFFFFFFF):
        raise ValueError("The expected site must be a zero-based integer")
    if not endpoint and not {"start", "end"}.issubset(spec):
        raise ValueError("A connection requirement needs both endpoints")
    matches = index.get((field, spec[field]), ())
    if "parent" in spec:
        matches = [n for n in matches if shapes[n].parent == spec["parent"]]
    if len(matches) != 1:
        return None
    return matches[0]


def _compare(rows, edges, shapes, expected):
    edge_index, target_index = _lookup(edges), _lookup(shapes)
    issues, matched, seen = [], 0, set()
    for spec in expected:
        index = _selector(edge_index, edges, spec)
        targets = [_selector(target_index, shapes, spec[side], endpoint=True) for side, _ in _ENDS]
        if index is None:
            issues.append({"reason": "missing_or_ambiguous_connector", "expected": spec})
            continue
        if index in seen:
            raise ValueError("Duplicate requirements for one connector")
        seen.add(index)
        row = rows[index]
        for (side, _), n in zip(_ENDS, targets):
            end, wanted = row[side], spec[side]
            obj = shapes[n] if n is not None else None
            station = wanted["site"]
            if obj is None or obj.native_id is None or obj.problem == "duplicate_native_id":
                why = "missing_or_ambiguous_expected_target"
            elif not end["bound"]:
                why = "unresolved_reference"
            elif obj.native_id != end["target_id"]:
                why = "wrong_target"
            elif station != end["site"]:
                why = "wrong_site"
            else:
                why = "match"
            gap = None
            if obj and obj.points and station < len(obj.points) and end["point_emu"] is not None:
                gap = round(math.dist(end["point_emu"], obj.points[station]), 6)
            end.update(intent=why, expected_gap_emu=gap)
            if why != "match":
                issues.append({"name": row["name"], "native_id": row["native_id"],
                               "end": side, "reason": why, "expected": wanted})
        if row["both_contact"] and all(row[k]["intent"] == "match" for k, _ in _ENDS):
            matched += 1
    return matched, issues


def inspect_connections(slide_root: ET.Element, *, expected=None) -> dict:
    """Check one slide in its own identifier space. No expectation is inferred."""
    if expected is not None and (not isinstance(expected, list) or not expected):
        raise ValueError("Expected connections must be a nonempty list or None")
    if expected is None and slide_root.find(".//" + P + "cxnSp") is None:
        return summarize([], stage="pptx")
    ids, shapes, connectors, by_id = _drawings(slide_root)
    rows = []
    for obj, node in connectors:
        holder = _one(node, f"{P}nvCxnSpPr/{P}cNvCxnSpPr")
        ends = []
        for i, (_, tag) in enumerate(_ENDS):
            refs = holder.findall(A + tag) if holder is not None else []
            site = key = issue = None
            if holder is None:
                issue = "invalid_connector_properties"
            elif not refs:
                issue = "unbound"
            elif len(refs) > 1:
                issue = "duplicate_reference"
            else:
                key = _key(refs[0].get("id"))
                site = native_uint(refs[0].get("idx"))
                if key is None:
                    issue = "invalid_target_id"
                elif ids[key] > 1:
                    issue = "duplicate_target_id"
            ends.append(endpoint(obj, i, by_id.get(key), key, site, issue))
        rows.append(connection(obj, *ends))
    issues = []
    if sum(1 for _ in slide_root.iter(P + "cxnSp")) != len(rows):
        issues.append({"reason": "unresolved_connector_branch"})
    matched = None
    if expected is not None:
        matched, more = _compare(rows, [obj for obj, _ in connectors], shapes, expected)
        issues.extend(more)
    return summarize(rows, stage="pptx", required=expected, matched=matched, issues=issues)
