"""Encode a supervised state pair and re-evaluate its actual DrawingML controls."""
from __future__ import annotations

import math
from xml.etree import ElementTree as ET

import presentation_native as native
from presentation_curve_geometry import EMU
from presentation_curve_router import _geometry
from presentation_native import A, P
from presentation_ops_common import OpsError
from presentation_ops_layers_geometry import _coords, _elements, _one, _orientation, connections, rectangle
from presentation_ops_objects import children
from presentation_ops_state_contract import FACE, NODES
from presentation_ops_state_layout import ROUTING, STROKE, dimensions, layout_issue
from presentation_svg import connection_site


_COLORS = {"from": ("E3EEF5", "173950"), "to": ("006EAD", "FFFFFF")}


def _require(valid, reason, **details):
    if not valid:
        raise OpsError("VALIDATION_FAILED", reason, stage="state_readback", **details)


def _shape(role, model):
    tag = "cxnSp" if role == "edge" else "sp"
    kind = "CxnSp" if role == "edge" else "Sp"
    node = ET.Element("p:" + tag, {"xmlns:p": P, "xmlns:a": A})
    nv = ET.SubElement(node, "p:nv" + kind + "Pr")
    ET.SubElement(nv, "p:cNvPr", id=model["native_ids"][role], name=model["names"][role])
    refs = ET.SubElement(nv, "p:cNv" + kind + "Pr")
    ET.SubElement(nv, "p:nvPr")
    return node, refs


def _props(shape, frame, preset, attrs, handles):
    props = ET.SubElement(shape, "p:spPr")
    transform = ET.SubElement(props, "a:xfrm", attrs)
    x, y, w, h = (str(round(v*EMU)) for v in frame)
    ET.SubElement(transform, "a:off", x=x, y=y)
    ET.SubElement(transform, "a:ext", cx=w, cy=h)
    adjust = ET.SubElement(ET.SubElement(props, "a:prstGeom", prst=preset), "a:avLst")
    for name, value in sorted(handles.items()):
        ET.SubElement(adjust, "a:gd", name=name, fmla=f"val {value}")
    return props


def _solid(parent, value):
    ET.SubElement(ET.SubElement(parent, "a:solidFill"), "a:srgbClr", val=value)


def _node(role, model):
    node, _ = _shape(role, model)
    props = _props(node, model["frames_px"][role], "rect", {}, {})
    fill, ink = _COLORS[role]
    _solid(props, fill)
    ET.SubElement(ET.SubElement(props, "a:ln"), "a:noFill")
    ET.SubElement(props, "a:effectLst")
    body = ET.SubElement(node, "p:txBody")
    body_props = ET.SubElement(body, "a:bodyPr", wrap="none", anchor="ctr", lIns="0", rIns="0", tIns="0", bIns="0")
    ET.SubElement(body_props, "a:noAutofit")
    ET.SubElement(body, "a:lstStyle")
    for text in model["lines"][role]:
        para = ET.SubElement(body, "a:p")
        fmt = ET.SubElement(para, "a:pPr", algn="ctr", marL="0", marR="0", indent="0")
        ET.SubElement(ET.SubElement(fmt, "a:lnSpc"), "a:spcPct", val="100000")
        for key in ("a:spcBef", "a:spcAft"):
            ET.SubElement(ET.SubElement(fmt, key), "a:spcPts", val="0")
        ET.SubElement(fmt, "a:buNone")
        run = ET.SubElement(para, "a:r")
        style = ET.SubElement(run, "a:rPr", lang="zh-CN", sz=str(round(model["font_pt"]*100)), b="1", i="0")
        _solid(style, ink)
        for key in ("latin", "ea", "cs"):
            ET.SubElement(style, "a:" + key, typeface=FACE)
        ET.SubElement(run, "a:t").text = text
    return ET.tostring(node, encoding="utf-8")


def _edge(model):
    route = model["route"]
    _require(route["status"] == "ROUTED" and route["mode"] == "native"
             and route["rotation"] in (0, 90), "unverified_state_route")
    edge, refs = _shape("edge", model)
    for role, tag, key in (("from", "stCxn", "start"), ("to", "endCxn", "end")):
        point, station = connection_site("rect", model["frames_px"][role], route[role + "_port"])
        _require(math.dist(point, route[key]) < 1e-8, "state_site_changed")
        ET.SubElement(refs, "a:" + tag, id=model["native_ids"][role], idx=str(station))
    x, y = route["start"]
    u, v = route["end"]
    dx, dy = u-x, v-y
    attrs = {}
    if route["rotation"] == 90:
        dx, dy = dy, -dx
        attrs["rot"] = "5400000"
    if dx < 0:
        attrs["flipH"] = "1"
    if dy < 0:
        attrs["flipV"] = "1"
    w, h = abs(dx), abs(dy)
    props = _props(edge, [(x+u-w)/2, (y+v-h)/2, w, h], route["preset"], attrs, route["adjustments"])
    line = ET.SubElement(props, "a:ln", w=str(STROKE*EMU), cap="flat")
    _solid(line, _COLORS["to"][0])
    ET.SubElement(line, "a:prstDash", val="solid")
    ET.SubElement(line, "a:headEnd", type="none")
    ET.SubElement(line, "a:tailEnd", type="triangle", w="med", len="med")
    ET.SubElement(props, "a:effectLst")
    return ET.tostring(edge, encoding="utf-8")


def serialize(model):
    return _edge(model) + b"".join(_node(role, model) for role in NODES)


def _controls(edge, route):
    """Decode the actual preset, handles and transform using the bundled registry."""
    from pptx_shapes import get_preset_registry
    props = _one(edge, P, "spPr")
    shape = _one(props, A, "prstGeom")
    preset = shape["attrs"]["prst"]
    handles = _elements(_one(shape, A, "avLst"))
    values = {h["attrs"]["name"]: int(h["attrs"]["fmla"].removeprefix("val ")) for h in handles}
    xf = _one(props, A, "xfrm")
    x, y, w, h = (v/EMU for v in _coords(xf))
    rotation, flip_x, flip_y = _orientation(xf)
    _require(len(values) == len(handles) and preset == route["preset"] and values == route["adjustments"]
             and 90*rotation == route["rotation"] and rotation in (0, 1), "state_preset_changed")
    line = _one(props, A, "ln")
    _require(line["attrs"].get("w") == str(STROKE*EMU)
             and _one(line, A, "tailEnd")["attrs"] == {"type": "triangle", "w": "med", "len": "med"}
             and _one(line, A, "headEnd")["attrs"] == {"type": "none"}
             and _one(_one(line, A, "solidFill"), A, "srgbClr")["attrs"]["val"] == _COLORS["to"][0],
             "state_arrow_changed")
    if preset == "line":
        local = [("M", (0., 0.)), ("L", (w, h))]
    else:
        path, = get_preset_registry().evaluate(preset, w, h, adjustments=values).paths
        local = [({"moveTo": "M", "cubicBezTo": "C"}[cmd.name], cmd.parameters) for cmd in path.commands]
    actual = []
    for op, points in local:
        command = [op]
        for u, v in zip(points[::2], points[1::2], strict=True):
            du, dv = (u-w/2)*(-1 if flip_x else 1), (v-h/2)*(-1 if flip_y else 1)
            if rotation:
                du, dv = -dv, du
            command.extend((x+w/2+du, y+h/2+dv))
        actual.append(command)
    _require([p[0] for p in actual] == [p[0] for p in route["commands"]], "state_path_changed")
    error = max(abs(a-b) for p, q in zip(actual, route["commands"])
                for a, b in zip(p[1:], q[1:], strict=True))
    _require(error < route["checks"]["coordinate_margin"], "state_curve_drift")
    return actual, error


def _check_text(node, row, role, label, model, font):
    body = _one(node, P, "txBody")
    props = _one(body, A, "bodyPr")
    lines = [run["text"] for run in row["runs"]]
    _require(1 <= len(lines) <= 2 and lines == model["lines"][role] and "".join(lines) == label
             and len(lines) == len(children(body, A, "p")) and row["editable"]
             and _elements(props) == [_one(props, A, "noAutofit")]
             and props["attrs"] == {"wrap": "none", "lIns": "0", "rIns": "0", "tIns": "0",
                                    "bIns": "0", "anchor": "ctr"}, "state_text_changed")
    records = []
    for text, para in zip(lines, children(body, A, "p")):
        style = _one(_one(para, A, "r"), A, "rPr")
        pt = int(style["attrs"]["sz"])/100
        _require(pt == model["font_pt"] and 12 <= pt <= 30 and style["attrs"].get("b") == "1"
                 and all(_one(style, A, kind)["attrs"]["typeface"] == FACE for kind in ("latin", "ea", "cs"))
                 and _one(_one(style, A, "solidFill"), A, "srgbClr")["attrs"]["val"] == _COLORS[role][1],
                 "state_font_changed")
        records.append(font.measure(text, pt))
    w, h = dimensions(records, model["font_pt"])
    frame = model["frames_px"][role]
    _require(w <= frame[2] and h <= frame[3], "state_text_overflow")
    return {"lines": records, "required_px": [w, h], "slack_px": [frame[2]-w, frame[3]-h]}


def inspect_overlay(snapshot, page, model, font):
    """Read both stations, stroke, arrow, actual glyph runs and the entire encoded path."""
    tree = snapshot.trees[page.part]
    rows = page.overlay
    frames, selected, text = {}, {}, {}
    for role, label in zip(NODES, model["labels"]):
        row = rows[role]
        node = native._node(tree, row["binding"])
        fact = rectangle(tree, row, page.size)
        selected[row["object_id"]] = fact
        frames[role] = [v/EMU for v in fact["frame_emu"]]
        props = _one(node, P, "spPr")
        _require(frames[role] == model["frames_px"][role] and fact["fill"] == "opaque"
                 and _one(_one(props, A, "solidFill"), A, "srgbClr")["attrs"]["val"] == _COLORS[role][0]
                 and _elements(_one(props, A, "ln")) == [_one(_one(props, A, "ln"), A, "noFill")],
                 "state_shape_changed")
        text[role] = _check_text(node, row, role, label, model, font)
    issue = layout_issue(frames, page.slot, page.obstacles, model["placement"], model["font_pt"])
    _require(not issue and model["slot_px"] == page.slot, "state_layout_changed", issue=issue)
    objects = {r["object_id"]: r for r in rows.values()}
    checked = connections(tree, objects, selected, {}, page.size)
    _require(len(checked) == 1, "state_connection_count")
    route = model["route"]
    for role, end in zip(NODES, checked[0]["ends"]):
        _, site = connection_site("rect", frames[role], route[role + "_port"])
        _require(end["object_id"] == rows[role]["object_id"] and end["site"] == site, "state_site_changed")
    edge = native._node(tree, rows["edge"]["binding"])
    commands, error = _controls(edge, route)
    choice = (route["from_port"], route["to_port"], commands[0][1:], commands[-1][-2:],
              route["preset"], route["adjustments"], route["rotation"], commands)
    encoded = _geometry(choice, frames["from"], frames["to"], page.obstacles, page.slot, ROUTING, STROKE, True)
    if isinstance(encoded, str):
        raise OpsError("VALIDATION_FAILED", "state_path_rejected", stage="state_readback", issue=encoded)
    # The managed fragment has a closed style vocabulary. This also detects
    # extra tags or inheritance overrides outside the geometry checks above.
    _require(snapshot.raw[page.part][page.start:page.stop] == serialize(model), "state_fragment_changed")
    return {"whole_path": "pass", "ends": checked[0]["ends"], "commands": commands,
            "control_error_px": error, "min_radius_px": encoded[3], "required_radius_px": ROUTING["min_radius"],
            "clearance_px": ROUTING["clearance"], "arrow_bounds_px": encoded[5], "measured_text": text,
            "scope": "static encoded geometry and local font measurements"}
