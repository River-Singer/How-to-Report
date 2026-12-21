"""Resolve a supervised chart-adjacent slot and protect every original object."""
from __future__ import annotations

from dataclasses import dataclass
import math

import presentation_native as native
from presentation_curve_geometry import EMU
from presentation_native import A, MC, P, R
from presentation_ops_common import OpsError
from presentation_ops_layers import _objects, _spans
from presentation_ops_layers_geometry import (
    _coords, _elements, _fill, _number, _one, _orientation, _outline, _overlap, rectangle, slide_size,
)
from presentation_ops_native import _CHART, _element_offsets, _protection
from presentation_ops_objects import children, rel_attrs, root
from presentation_ops_state_contract import FACE, OBJECTS, supported_line
from presentation_ops_state_layout import stop


@dataclass
class Page:
    part: str
    size: tuple
    slot: list
    obstacles: dict
    overlay: dict
    spans: dict
    start: int
    stop: int
    measures: dict
    protection: dict


def _unknown(reason, **facts):
    stop("UNKNOWN", reason, stage="geometry", **facts)


def _inherited_typography(snapshot, master):
    """Ordinary shapes inherit level-one defaults even on a blank layout."""
    presentation, _ = native._ordered_slides(snapshot.trees, snapshot.relationships)
    defaults = children(root(snapshot.trees[presentation]), P, "defaultTextStyle")
    for styles in children(master, P, "txStyles"):
        defaults.extend(children(styles, P, "otherStyle"))
    for default in defaults:
        for level in children(default, A, "defPPr") + children(default, A, "lvl1pPr"):
            if (any(level["attrs"].get(k, "0") != "0" for k in ("marL", "marR", "indent", "rtl"))
                    or any(native._local(n) not in {"defRPr", "buNone"} for n in _elements(level))):
                _unknown("unverified_text_defaults")
            for style in children(level, A, "defRPr"):
                if (style["attrs"].keys() - {"sz", "kern", "lang", "altLang", "dirty"}
                        or any(native._local(n) not in {"latin", "ea", "cs", "solidFill"} for n in _elements(style))):
                    _unknown("unverified_text_defaults")


def _background(snapshot, page):
    """Admit a plain slide or the standard light blank layout, without resolving custom themes."""
    chain = {item["kind"]: root(snapshot.trees[item["part"]]) for item in page["inheritance"]["chain"]}
    parts = [page["part"], *(item["part"] for item in page["inheritance"]["chain"])]
    if (any(rel["type"] == R + "/themeOverride" for part in parts
            for rel in snapshot.relationships.get(part, {}).values())
            or any(n.get("ns") == MC for part in parts[1:] for _, n in native._walk(snapshot.trees[part]))):
        _unknown("unverified_slide_inheritance")
    slide = root(snapshot.trees[page["part"]])
    for kind, node in {"slide": slide, **chain}.items():
        if kind == "theme":
            continue
        if (kind == "slideLayout" and node["attrs"].get("type") != "blank"
                or children(node, P, "timing") or children(node, P, "transition")):
            _unknown("unverified_slide_inheritance")
        common = _one(node, P, "cSld")
        if children(common, P, "bg") and kind != "slideMaster":
            _unknown("unverified_slide_background")
        for override in children(node, P, "clrMapOvr"):
            if len(_elements(override)) != 1 or not children(override, A, "masterClrMapping"):
                _unknown("unverified_color_map")
    if set(chain) != {"slideLayout", "slideMaster", "theme"}:
        _unknown("unverified_slide_inheritance")
    master = chain["slideMaster"]
    _inherited_typography(snapshot, master)
    bg = _one(_one(master, P, "cSld"), P, "bg")
    ref = _one(bg, P, "bgRef")
    elements = _one(chain["theme"], A, "themeElements")
    style = _one(_one(elements, A, "fmtScheme"), A, "bgFillStyleLst")
    light = _elements(_one(_one(elements, A, "clrScheme"), A, "lt1"))
    fill = _elements(style)
    if (len(_elements(bg)) != 1 or ref["attrs"].get("idx") != "1001"
            or len(_elements(ref)) != 1 or _one(ref, A, "schemeClr")["attrs"].get("val") != "bg1"
            or _elements(_one(ref, A, "schemeClr"))
            or _one(master, P, "clrMap")["attrs"].get("bg1") != "lt1"
            or len(light) != 1 or _elements(light[0])
            or not (native._is(light[0], A, "srgbClr") and light[0]["attrs"].get("val") == "FFFFFF"
                    or native._is(light[0], A, "sysClr") and light[0]["attrs"].get("val") == "window"
                    and light[0]["attrs"].get("lastClr") == "FFFFFF")
            or not fill or not native._is(fill[0], A, "solidFill") or len(_elements(fill[0])) != 1
            or _one(fill[0], A, "schemeClr")["attrs"].get("val") != "phClr"
            or _elements(_one(fill[0], A, "schemeClr"))):
        _unknown("unverified_slide_background")


def _validate_source(snapshot, page, rows):
    if page["hidden"] or page["animation_targets"]:
        _unknown("hidden_or_animated_page")
    if (any(r["external"] for r in snapshot.index["relationships"])
            or any("macroenabled" in r["content_type"].lower() or "vbaproject" in r["part"].lower()
                   for r in snapshot.index["parts"])):
        _unknown("external_or_macro_package")
    tree = snapshot.trees[page["part"]]
    if any(n.get("ns") == MC or native._is(n, A, "blip") for _, n in native._walk(tree)):
        _unknown("conditional_or_picture_layer")
    for obj in rows:
        key = obj["object_id"]
        if obj["inherited"]:
            slots = ("dt", "ftr", "sldNum")
            if obj["scope"] == "slideMaster":
                slots += ("title", "body")
            if (obj["placeholder"] is None or obj["placeholder"].get("type") not in slots
                    or obj["type"] != "sp" or obj["conditional_branches"]):
                _unknown("unmeasured_inherited_obstacle", object_id=key)
            continue
        if obj["parent_id"] or obj["effective_hidden"] or obj["placeholder"] is not None:
            _unknown("unsupported_slide_layer", object_id=key)
        if any(lock["source"] != key for lock in obj["locks"]):
            raise OpsError("CONFLICT", "native_lock", stage="select", object_id=key, locks=obj["locks"])
    _background(snapshot, page)


def _window(snapshot, part, rows, overlay):
    raw, tree = snapshot.raw[part], snapshot.trees[part]
    parent = rows[0]["binding"][:-1]
    canvas = native._node(tree, parent)
    nodes = _elements(canvas)
    ext = nodes.pop() if nodes and native._is(nodes[-1], P, "extLst") else None
    if (not native._is(canvas, P, "spTree") or len(parent) != 3
            or nodes != [_one(canvas, P, "nvGrpSpPr"), _one(canvas, P, "grpSpPr"),
                         *(native._node(tree, row["binding"]) for row in rows)]):
        _unknown("unresolved_slide_object")
    bindings = {tuple(parent)}
    if ext is not None:
        ext_path = (*parent, canvas["children"].index(ext))
        bindings.add(ext_path)
    encoding, offsets = _element_offsets(raw, tree, bindings)
    if encoding != "utf-8":
        _unknown("xml_encoding", encoding=encoding)
    end = offsets[ext_path][0] if ext is not None else offsets[tuple(parent)][1]
    spans = _spans(raw, tree, overlay.values()) if overlay else {}
    if not spans:
        return end, end, {}
    ranges = list(spans.values())
    if ranges[-1][1] != end or any(x[1] != y[0] for x, y in zip(ranges, ranges[1:])):
        raise OpsError("CONFLICT", "state_fragment_changed", stage="select")
    return ranges[0][0], end, spans


def _chart(snapshot, obj, node, size):
    graphic = _one(_one(node, A, "graphic"), A, "graphicData")
    chart = _one(graphic, _CHART, "chart")
    links = snapshot.relationships.get(obj["part"], {})
    link = links.get(rel_attrs(chart).get("id"), {})
    xfrm = _one(node, P, "xfrm")
    if (link.get("type") != R + "/chart" or link.get("external") or graphic["attrs"].get("uri") != _CHART
            or _elements(graphic) != [chart] or any(_orientation(xfrm))):
        _unknown("unverified_chart", object_id=obj["object_id"])
    # Chart decorations live in a different part. The graphicFrame alone cannot
    # bound a shadow, reflection or overlay drawing added by the chart author.
    tree = snapshot.trees[link["target"]]
    space = root(tree)
    if (len(children(space, _CHART, "chart")) != 1
            or any(n.get("ns") == MC or native._is(n, _CHART, "userShapes")
                   or n.get("ns") == A and (native._local(n) in {"effectDag", "scene3d", "sp3d"}
                                            or native._is(n, A, "effectLst") and _elements(n))
                   for _, n in native._walk(tree))):
        _unknown("unverified_chart_extent", object_id=obj["object_id"])
    pad = _outline(space, _one(space, _CHART, "spPr")) if children(space, _CHART, "spPr") else 0
    x, y, w, h = _coords(xfrm)
    if min(x, y) < pad or min(w, h) <= 0 or x+w+pad > size[0] or y+h+pad > size[1]:
        _unknown("chart_out_of_bounds", object_id=obj["object_id"])
    return {"frame_emu": [x, y, w, h], "bounds_emu": [x-pad, y-pad, w+2*pad, h+2*pad]}


def _old_text(obj, node, frame, font):
    """The initial domain is one horizontal, unwarped, explicitly styled line."""
    key = obj["object_id"]
    body = _one(node, P, "txBody")
    props = _one(body, A, "bodyPr")
    para = _one(body, A, "p")
    spec = _one(para, A, "pPr")
    run = _one(para, A, "r")
    style = _one(run, A, "rPr")
    bold = style["attrs"].get("b")
    if (len(obj["runs"]) != 1 or not supported_line(obj["runs"][0]["text"]) or _elements(para) != [spec, run]
            or any(_elements(n) for n in children(body, A, "lstStyle"))
            or props["attrs"].get("wrap") != "none" or props["attrs"].get("anchor") != "ctr"
            or props["attrs"].keys() - {"wrap", "anchor", "rot", "vert", "lIns", "rIns", "tIns", "bIns"}
            or props["attrs"].get("vert", "horz") != "horz" or props["attrs"].get("rot", "0") != "0"
            or _elements(props) != [_one(props, A, "noAutofit")]
            or any(props["attrs"].get(k) != "0" for k in ("lIns", "rIns", "tIns", "bIns"))
            or spec["attrs"].get("algn") not in {"l", "ctr", "r"}
            or spec["attrs"].keys() - {"algn", "marL", "marR", "indent"}
            or any(spec["attrs"].get(k, "0") != "0" for k in ("marL", "marR", "indent"))
            or any(native._local(e) not in {"spcBef", "spcAft", "buNone"} for e in _elements(spec))
            or any(_one(e, A, "spcPts")["attrs"].get("val") != "0" for e in _elements(spec)
                   if not native._is(e, A, "buNone"))
            or _fill(style) != "opaque"
            or any(_one(style, A, k)["attrs"] != {"typeface": FACE} for k in ("latin", "ea"))
            or any(n["attrs"] != {"typeface": FACE} for n in children(style, A, "cs"))
            or any(native._local(e) not in {"latin", "ea", "cs", "solidFill"} for e in _elements(style))
            or style["attrs"].keys() - {"sz", "b", "lang", "dirty", "i"}
            or style["attrs"].get("i", "0") not in {"0", "false"} or bold not in {"1", "0", "true", "false"}):
        _unknown("unmeasured_source_text", object_id=key)
    pt = _number(style["attrs"], "sz")/100
    if not 1 <= pt <= 400:
        _unknown("unmeasured_source_text", object_id=key)
    measured = font.measure(obj["runs"][0]["text"], pt, bold=bold in {"1", "true"})
    if measured["width_px"] > frame[2]/EMU or max(1.2*pt/.75, measured["ink_height_px"]) > frame[3]/EMU:
        _unknown("source_text_overflow", object_id=key)
    return {**measured, "rgb": _one(_one(style, A, "solidFill"), A, "srgbClr")["attrs"]["val"].upper()}


def _role_slot(slot, originals, facts, obstacles):
    for role, ref in slot.items():
        key = ref["object_id"]
        if key not in originals or originals[key]["binding"] != ref["binding"]:
            raise OpsError("CONFLICT", "slot_binding_changed", stage="select", object_id=key, role=role)
        if ((originals[key]["type"] == "graphicFrame") != (role == "data")
                or role == "heading" and not facts[key]["text"]
                or role in ("divider", "footer") and (facts[key]["text"] or facts[key]["fill"] != "opaque")):
            raise OpsError("CONFLICT", "slot_role_mismatch", stage="select", object_id=key, role=role)
    for role, ref in slot.items():
        key = ref["object_id"]
        for other, box in obstacles.items():
            if other != key and _overlap(obstacles[key], box):
                _unknown("unverified_slot_overlap", object_id=key, role=role, other=other)
    heading, divider, data, footer = (obstacles[slot[r]["object_id"]]
                                      for r in ("heading", "divider", "data", "footer"))
    if not (heading[0] < divider[0] and heading[0]+heading[2] <= divider[0]
            and divider[0]+divider[2] <= data[0] and divider[3] > divider[2] and footer[2] > footer[3]
            and footer[0] <= heading[0] and footer[0]+footer[2] >= heading[0]+heading[2]
            and divider[1] < data[1]+data[3] and divider[1]+divider[3] > data[1]):
        raise OpsError("CONFLICT", "invalid_slot_roles", stage="geometry")
    # Strokes enlarge obstacles, never the available width or height of the slot.
    x, _, width, _ = facts[slot["heading"]["object_id"]]["frame_emu"]
    _, y, _, height = facts[slot["data"]["object_id"]]["frame_emu"]
    left = math.ceil(x/EMU)
    right = math.floor(min((x+width)/EMU, divider[0]-12, data[0]-12))
    top = math.ceil(max(heading[1]+heading[3]+12, y/EMU))
    bottom = math.floor(min(footer[1]-12, (y+height)/EMU))
    if right <= left or bottom <= top:
        stop("INFEASIBLE", "empty_state_slot", slot_ltrb_px=[left, top, right, bottom])
    return [left, top, right-left, bottom-top]


def read_page(snapshot, op, protect, expected, font):
    page = next((p for p in snapshot.index["pages"] if p["page_id"] == op["page_id"]), None)
    if page is None:
        raise OpsError("CONFLICT", "unknown_page", stage="select")
    part = page["part"]
    objects = _objects(snapshot)
    protection = _protection(snapshot, protect, objects)
    if part in protection["protected_parts"]:
        raise OpsError("CONFLICT", "protected_target", stage="select", part=part)
    all_rows = [r for r in objects.values() if r["page_id"] == page["page_id"]]
    _validate_source(snapshot, page, all_rows)
    size = slide_size(snapshot, page)
    rows = [r for r in all_rows if r["scope"] == "slide"]
    original = rows[:-3] if expected else rows
    if not 4 <= len(original) <= 62:
        _unknown("state_obstacle_count", count=len(original))
    overlay = dict(zip(OBJECTS, rows[-3:])) if expected else {}
    for role, row in overlay.items():
        key = row["object_id"]
        if key in protection["protected_object_ids"]:
            raise OpsError("CONFLICT", "protected_target", stage="select", object_id=key)
        if row["locks"]:
            raise OpsError("CONFLICT", "native_lock", stage="select", object_id=key)
        if (row["native_id"] != expected["native_ids"][role] or row["name"] != expected["names"][role]
                or row["type"] != ("cxnSp" if role == "edge" else "sp") or row["relationship_ids"]):
            raise OpsError("CONFLICT", "state_identity_changed", stage="select", object_id=key)
    start, end, spans = _window(snapshot, part, rows, overlay)
    tree = snapshot.trees[part]
    facts, measures, obstacles = {}, {}, {}
    for obj in original:
        key = obj["object_id"]
        node = native._node(tree, obj["binding"])
        if obj["type"] == "graphicFrame":
            facts[key] = _chart(snapshot, obj, node, size)
        elif obj["type"] == "sp":
            facts[key] = rectangle(tree, obj, size)
            if facts[key]["text"]:
                measures[key] = _old_text(obj, node, facts[key]["frame_emu"], font)
                if op["slot"]["heading"]["object_id"] == key:
                    props = _one(node, P, "spPr")
                    ground = ("FFFFFF" if facts[key]["fill"] == "transparent" else
                              _one(_one(props, A, "solidFill"), A, "srgbClr")["attrs"]["val"].upper())
                    if ground == measures[key]["rgb"]:
                        _unknown("indistinguishable_slot_heading", object_id=key)
        else:
            _unknown("existing_connector_or_unsupported_shape", object_id=key)
        obstacles[key] = [v/EMU for v in facts[key]["bounds_emu"]]
    slot = _role_slot(op["slot"], {row["object_id"]: row for row in original}, facts, obstacles)
    return Page(part, size, slot, obstacles, overlay, spans, start, end, measures, protection)
