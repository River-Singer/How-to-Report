"""Bounded categorical annular extrusions, projected once into a computed frame.

Not a general 3D renderer. Common concentric sections and disjoint ordered z
intervals admit a finite painter order; see ppt-spatial-components.md.
"""
from __future__ import annotations

import copy
import math
import re

from presentation_document import resolve_text
from presentation_palette import palette_color
from presentation_svg import frame, number, runtime_helpers
from presentation_typography import measure_text_block, resolve_text_style
from report_ppt import TemplateInputError, load_template

VERSION = "0.1"
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
COMMON = {"id", "type", "component", "frame", "metadata", "source_ref", "content_ref", "relation_ref", "role"}
OPTIONS = {"encoding", "projection", "radius", "inner_radius", "thickness", "explosion_gap",
           "angular_gap_degrees", "layers", "style"}


class SpatialError(TemplateInputError):
    def __init__(self, message, reason="invalid_input", **details):
        super().__init__(message)
        self.diagnostic = {"component": "exploded-layers", "reason": reason, **details}


def project(point, scale=1., origin=(0., 0.)):
    x, y, z = point
    return (origin[0] + scale*(x-y), origin[1] + scale*(.5*x+.5*y-z))


def arc_bounds(radius, start, end, z=0):
    """Ideal projected circle bounds using endpoints and all derivative roots."""
    angles = [start, end]
    for seed in (-math.pi/4, math.pi/4):
        for k in range(math.floor((start-seed)/math.pi)-1, math.ceil((end-seed)/math.pi)+2):
            a = seed+k*math.pi
            if start < a < end:
                angles.append(a)
    return bounds([project((radius*math.cos(a), radius*math.sin(a), z)) for a in angles])


def bounds(points):
    xs, ys = zip(*points)
    return [min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)]


def arc(radius, start, end, z):
    """Circular cubic approximation, split at 45-degree global boundaries.

    Endpoints and tangents are exact; curves between them are not exact conics.
    Returned 3D controls are shared by tops and walls, so edges coincide.
    """
    lo, hi = sorted((start, end))
    knots = [lo] + [k*math.pi/4 for k in range(math.floor(lo/(math.pi/4))+1,
                    math.ceil(hi/(math.pi/4))) if lo < k*math.pi/4 < hi] + [hi]
    if end < start:
        knots.reverse()
    segments = []
    for a, b in zip(knots, knots[1:]):
        k = 4/3*math.tan((b-a)/4)
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        segments.append(((radius*ca, radius*sa, z), (radius*(ca-k*sa), radius*(sa+k*ca), z),
                         (radius*(cb+k*sb), radius*(sb-k*cb), z), (radius*cb, radius*sb, z)))
    return segments


def _arc_commands(radius, start, end, z):
    curves = arc(radius, start, end, z)
    return [("M", [curves[0][0]])] + [("C", list(c[1:])) for c in curves]


def _join(commands, other):
    return commands + [("L", other[0][1])] + other[1:]


def model_faces(radius, inner, thickness, gap, layers, angular_gap):
    """Finite opaque topology with exact role/source identities and painter keys."""
    result = []
    for li, layer in enumerate(layers):
        z = li*(thickness+gap)
        step = math.tau/len(layer["segments"])
        current = []
        for si, segment in enumerate(layer["segments"]):
            start, end = si*step+angular_gap/2, (si+1)*step-angular_gap/2
            base = {"layer_id": layer["id"], "segment_id": segment["id"], "segment_index": si,
                    "z_top": z, "start": start, "end": end}
            def add(role, commands, rank, depth=0, domain=None):
                current.append({**base, "surface_domain": domain or (start, end), "role": role,
                                "commands": commands+[("Z", [])], "order": (rank, depth)})
            top = _join(_arc_commands(radius, start, end, z), _arc_commands(inner, end, start, z))
            add("top", top, 4)
            # Only outward-facing walls; split before classifying, including silhouettes.
            cuts = [start]+[a for k in range(-1, 4) if start < (a := -math.pi/4+k*math.pi) < end]+[end]
            for wi, (a, b) in enumerate(zip(cuts, cuts[1:])):
                front = math.cos((a+b)/2)+math.sin((a+b)/2) > 0
                r, role, rank = (radius, "outer-wall", 3) if front else (inner, "inner-wall", 1)
                wall = _join(_arc_commands(r, a, b, z), _arc_commands(r, b, a, z-thickness))
                add(f"{role}-{wi}", wall, rank, domain=(a, b))
            for name, angle, sign in (("cap-start", start, -1), ("cap-end", end, 1)):
                a, b = math.cos(angle)-math.sin(angle), math.cos(angle)+math.sin(angle)
                if sign*a <= 1e-10:  # Edge-on caps have zero area in this view.
                    continue
                points = [(r*math.cos(angle), r*math.sin(angle), height)
                          for r, height in ((inner, z), (radius, z), (radius, z-thickness), (inner, z-thickness))]
                add(name, [("M", [points[0]])]+[("L", [p]) for p in points[1:]], 0 if b < 0 else 2, b/abs(a), (angle, angle))
        result.extend(sorted(current, key=lambda f: (f["order"], f["segment_index"], f["role"])))
    return result


def _cubic_bounds(commands):
    """Analytic extrema of the actual emitted cubic paths (not their hull)."""
    points, cursor = [], None
    for op, values in commands:
        if op in {"M", "L"}:
            cursor = values[0]
            points.append(cursor)
        elif op == "C":
            controls = [cursor, *values]
            times = {0., 1.}
            for axis in (0, 1):
                p, q, r, s = [v[axis] for v in controls]
                a, b, c = -p+3*q-3*r+s, 2*(p-2*q+r), q-p
                if abs(a) < 1e-12:
                    roots = [] if abs(b) < 1e-12 else [-c/b]
                else:
                    discriminant = b*b-4*a*c
                    roots = [] if discriminant < 0 else [(-b+math.sqrt(discriminant))/(2*a), (-b-math.sqrt(discriminant))/(2*a)]
                times.update(t for t in roots if 0 < t < 1)
            points.extend(tuple((1-t)**3*controls[0][j]+3*(1-t)**2*t*controls[1][j]
                                +3*(1-t)*t*t*controls[2][j]+t**3*controls[3][j] for j in (0, 1)) for t in times)
            cursor = values[-1]
    return bounds(points)


def _path(commands):
    return " ".join(op + (" " + " ".join(f"{coordinate:.8f}" for point in values for coordinate in point) if values else "")
                    for op, values in commands)


def _shade(color, factor):
    return "#" + "".join(f"{round(int(color[i:i+2], 16)*factor):02X}" for i in (1, 3, 5))


def ray_hits_sector(point, radius, inner, start, end, bottom, top):
    """Positive (1,1,1) ray against a closed annular-sector extrusion.

    Intersect linear wedge/z inequalities and quadratic radial intervals.
    Caller inflates the solid to enclose actual cubic geometry; tangencies
    conservatively count as obstruction, not proof of a visible anchor.
    """
    x, y, z = point
    lo, hi = max(1e-8, bottom-z), top-z
    if hi < lo:
        return False
    for constant, slope in ((-math.sin(start)*x+math.cos(start)*y, math.cos(start)-math.sin(start)),
                            (math.sin(end)*x-math.cos(end)*y, math.sin(end)-math.cos(end))):
        if abs(slope) < 1e-12:
            if constant < 0:
                return False
        elif slope > 0:
            lo = max(lo, -constant/slope)
        else:
            hi = min(hi, -constant/slope)
    def roots(r):
        # 2t²+2(x+y)t+x²+y²-r² = 0.
        discriminant = (x+y)**2-2*(x*x+y*y-r*r)
        if discriminant < 0:
            return None
        delta = math.sqrt(discriminant)
        return (-(x+y)-delta)/2, (-(x+y)+delta)/2
    outer = roots(radius)
    if outer is None:
        return False
    lo, hi = max(lo, outer[0]), min(hi, outer[1])
    if hi < lo:
        return False
    hole = roots(inner)
    return hole is None or lo <= hole[0] or hi >= hole[1]


def visible_anchor(radius, inner, thickness, gap, layers, li, si, angular):
    """Finite top-face candidates; conservative upper-layer occlusion proof."""
    step = math.tau/len(layers[li]["segments"])
    start, end = si*step+angular/2, (si+1)*step-angular/2
    z = li*(thickness+gap)
    k = 4/3*math.tan(math.pi/16)
    margin = radius*1e-6
    # Convex control hull encloses each <=45-degree cubic; its inner boundary
    # stays beyond the chord at r*cos(pi/8). Enclose its extruded material.
    outer_bound, inner_bound = radius*math.sqrt(1+k*k)+margin, inner*math.cos(math.pi/8)-margin
    inner_upper = inner*math.sqrt(1+k*k)+margin
    outer_lower = radius*math.cos(math.pi/8)-margin
    candidates = []
    for fraction in (.5, .1, .9, .25, .75):
        angle = start+(end-start)*fraction
        for part in (.5, .9, .2):
            rho = inner_upper+part*(outer_lower-inner_upper)
            point = (rho*math.cos(angle), rho*math.sin(angle), z)
            blocked = []
            for upper in range(li+1, len(layers)):
                uz = upper*(thickness+gap)
                us = math.tau/len(layers[upper]["segments"])
                for sj, segment in enumerate(layers[upper]["segments"]):
                    if ray_hits_sector(point, outer_bound, inner_bound, sj*us+angular/2,
                                       (sj+1)*us-angular/2, uz-thickness-margin, uz+margin):
                        blocked.append([layers[upper]["id"], segment["id"]])
            candidates.append({"point": list(point), "occluders": blocked,
                               "actual_top_radial_margin": min(rho-inner_upper, outer_lower-rho),
                               "angular_margin_radians": min(angle-start, end-angle)})
            if not blocked:
                return point, candidates
    raise SpatialError("no top-face label anchor is proven visible; increase explosion gap or revise sector count",
                       "anchor_occluded", layer_id=layers[li]["id"], segment_id=layers[li]["segments"][si]["id"], candidates=candidates)


def _color(value, tokens):
    if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value
    if isinstance(value, str):
        selected = palette_color(tokens, value)
        if selected:
            return selected
        selected = tokens["theme"]["slots"].get(tokens["color"]["roles"].get(value, value))
        if selected:
            return selected
    raise SpatialError("segment color must be an opaque hex color or existing palette role")


def spatial_example():
    return {"type": "component", "component": "exploded-layers", "encoding": "categorical",
            "projection": "dimetric-2to1", "radius": 40, "inner_radius": 20, "thickness": 8,
            "explosion_gap": 24, "angular_gap_degrees": 6,
            "layers": [{"id": name, "segments": [{"id": f"s{i}", "label": f"{name} {i+1}"} for i in range(3)]}
                       for name in ("base", "middle", "top")]}


def spatial_catalog():
    return {"spatial_contract": VERSION, "component": "exploded-layers", "fields": sorted(COMMON | OPTIONS),
            "required": sorted(OPTIONS-{"style"}), "layer_fields": ["id", "segments"],
            "segment_fields": ["id", "label", "color"], "capacity": {"layers": [2, 4], "segments_per_layer": [2, 6]},
            "projection": [[1, -1, 0], [.5, .5, -1]], "model_units": "radius/thickness/gap; not scene pixels",
            "domain": "hole 15..85% radius, thickness 2..40% radius, gap 0..4 times radius, angular gap 2..20 degrees",
            "encoding": "categorical only; equal angles and common radii do not encode numeric shares",
            "labels": "measured fixed-size screen text in two reserved columns; capacity rejects, never shrinks",
            "anchors": "finite actual-cubic top candidates; reject if upper-layer visibility cannot be proved",
            "leaders": "visual polylines drawn behind solids; may be occluded or visible through holes; no obstacle routing or automatic attachment",
            "bounds": "ideal circle extrema, actual cubic extrema and conservative control hull are separate",
            "report": "expanded layout scene metadata.spatial_report; layout report references that scene and hash",
            "scope": "native editable faces and text; no general 3D, arbitrary projection, transparent faces or quantitative sectors",
            "reference": "references/ppt-spatial-components.md", "example": spatial_example()}


def lower_spatial(item, facts, canvas, tokens=None):
    if tokens is None:
        _, _, tokens = load_template()
    if not isinstance(item, dict) or set(item)-COMMON-OPTIONS:
        raise SpatialError("unsupported exploded-layers fields")
    if set(OPTIONS-{"style"})-set(item):
        raise SpatialError("exploded-layers requires explicit categorical projection and model dimensions")
    cid = item.get("id")
    if not isinstance(cid, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", cid):
        raise SpatialError("component id must be a stable SVG identifier")
    if item.get("type") != "component" or item.get("component") != "exploded-layers" or item["encoding"] != "categorical" or item["projection"] != "dimetric-2to1":
        raise SpatialError("only categorical exploded-layers with dimetric-2to1 projection is supported")
    radius, inner, thickness, gap, angular = [number(item[key], key) for key in
        ("radius", "inner_radius", "thickness", "explosion_gap", "angular_gap_degrees")]
    if not (1 <= radius <= 10000 and .15*radius <= inner <= .85*radius and .02*radius <= thickness <= .4*radius
            and 0 <= gap <= 4*radius and 2 <= angular <= 20):
        raise SpatialError("model dimensions outside bounded radius/hole/thickness/gap domain")
    layers = item["layers"]
    if not isinstance(layers, list) or not 2 <= len(layers) <= 4:
        raise SpatialError("exploded-layers needs 2..4 layers", "capacity")
    ids, segment_data = set(), {}
    for layer in layers:
        if not isinstance(layer, dict) or set(layer) != {"id", "segments"} or not isinstance(layer["id"], str) or not ID.fullmatch(layer["id"]) or layer["id"] in ids:
            raise SpatialError("layer requires unique simple id and segments only")
        ids.add(layer["id"])
        segments = layer["segments"]
        if not isinstance(segments, list) or not 2 <= len(segments) <= 6:
            raise SpatialError("each layer needs 2..6 categorical segments", "capacity")
        seen = set()
        for index, segment in enumerate(segments):
            if (not isinstance(segment, dict) or set(segment)-{"id", "label", "color"} or not {"id", "label"} <= set(segment)
                    or not isinstance(segment["id"], str) or not ID.fullmatch(segment["id"]) or segment["id"] in seen):
                raise SpatialError("segment requires unique simple id, label and optional opaque color; values are unsupported")
            seen.add(segment["id"])
            label = resolve_text(segment["label"], facts)
            if not isinstance(label, str) or not label.strip():
                raise SpatialError("segment label must resolve to nonempty text")
            segment_data[(layer["id"], segment["id"])] = (segment, _color(segment.get("color", f"accent{index+1}"), tokens), label)
    area = frame(item.get("frame"), cid, canvas)
    x, y, w, h = area
    pad, clearance = 12., 12.
    column = w*.22
    geometry_area = [x+pad+column+clearance, y+pad, w-2*(pad+column+clearance), h-2*pad]
    if geometry_area[2] < 60 or geometry_area[3] < 60 or column <= 0:
        raise SpatialError("component too small for geometry and two protected label columns", "capacity")
    style = resolve_text_style(tokens, item.get("role", "body"), item.get("style"))
    helpers = runtime_helpers()
    faces = model_faces(radius, inner, thickness, gap, layers, math.radians(angular))
    hull = bounds([project(p) for face in faces for _, values in face["commands"] for p in values])
    scale = min(geometry_area[2]/hull[2], geometry_area[3]/hull[3])
    origin = (geometry_area[0]+(geometry_area[2]-hull[2]*scale)/2-hull[0]*scale,
              geometry_area[1]+(geometry_area[3]-hull[3]*scale)/2-hull[1]*scale)
    groups, report_faces, pending = [], [], []
    for li, layer in enumerate(layers):
        children = []
        z = li*(thickness+gap)
        for face in (face for face in faces if face["layer_id"] == layer["id"]):
            segment, color, _ = segment_data[(layer["id"], face["segment_id"])]
            role = face["role"]
            identifier = f"{cid}--layer-{layer['id']}--segment-{segment['id']}--{role}"
            commands = [(op, [project(p, scale, origin) for p in values]) for op, values in face["commands"]]
            hull_screen = bounds([p for _, values in commands for p in values])
            actual = _cubic_bounds(commands)
            children.append({"id": identifier, "type": "shape", "shape": "path", "frame": hull_screen,
                             "d": _path(commands), "fill": _shade(color, 1 if role == "top" else .7 if role.startswith("inner") else .83), "stroke": "none"})
            report_faces.append({"id": identifier, "layer_id": layer["id"], "segment_id": segment["id"], "role": role,
                                 "paint_index": len(report_faces), "control_hull": hull_screen, "cubic_bounds": actual,
                                 "z_interval": [z-thickness, z], "arc_domain": list(face["surface_domain"])})
        groups.append({"id": f"{cid}--layer-{layer['id']}", "type": "group", "children": children})
        for si, segment in enumerate(layer["segments"]):
            model_anchor, candidates = visible_anchor(radius, inner, thickness, gap, layers, li, si, math.radians(angular))
            anchor = project(model_anchor, scale, origin)
            resolved = segment_data[(layer["id"], segment["id"])][2]
            left, top, right, bottom = style["insets"]
            try:
                measured = measure_text_block(resolved, column-left-right, style, helpers)
            except ValueError as exc:
                raise SpatialError(str(exc), "text_overflow", layer_id=layer["id"], segment_id=segment["id"]) from exc
            height = max(measured["height"], len(measured["lines"])*style["font_size"])+top+bottom
            pending.append({"key": (layer["id"], segment["id"]), "anchor": anchor, "model_anchor": model_anchor, "candidates": candidates,
                            "side": "left" if anchor[0] < origin[0] else "right",
                            "height": height, "measure": measured})
    labels, leaders, label_report = [], [], []
    for side in ("left", "right"):
        entries = sorted((p for p in pending if p["side"] == side), key=lambda p: (p["anchor"][1], p["key"]))
        required = sum(p["height"] for p in entries)+8*max(0, len(entries)-1)
        if required > h-2*pad:
            raise SpatialError("measured labels exceed protected column height; enlarge component or revise labels", "text_overflow", side=side, required=required, available=h-2*pad)
        cursor = y+pad
        for entry in entries:
            entry["y"] = max(cursor, entry["anchor"][1]-entry["height"]/2)
            cursor = entry["y"]+entry["height"]+8
        cursor = y+h-pad
        for entry in reversed(entries):
            entry["y"] = min(entry["y"], cursor-entry["height"])
            cursor = entry["y"]-8
        for entry in entries:
            layer_id, sid = entry["key"]
            segment, color, _ = segment_data[entry["key"]]
            box = [x+pad if side == "left" else x+w-pad-column, entry["y"], column, entry["height"]]
            identifier = f"{cid}--layer-{layer_id}--segment-{sid}"
            endpoint = (box[0]+box[2] if side == "left" else box[0], box[1]+box[3]/2)
            border = geometry_area[0] if side == "left" else geometry_area[0]+geometry_area[2]
            points = [entry["anchor"], (border, entry["anchor"][1]), (endpoint[0]+(6 if side == "left" else -6), endpoint[1]), endpoint]
            commands = [("M", [points[0]])]+[("L", [p]) for p in points[1:]]
            lx, ly, lw, lh = bounds(points)
            stroke_extent = math.sqrt(2)*.625+1e-7  # turns are at most 90 degrees
            leaders.append({"id": identifier+"--leader", "type": "shape", "shape": "path", "frame": [lx-stroke_extent, ly-stroke_extent, lw+2*stroke_extent, lh+2*stroke_extent],
                            "d": _path(commands), "fill": "none", "stroke": color, "stroke_width": 1.25})
            labels.append({"id": identifier+"--label", "type": "text", "frame": box, "text": copy.deepcopy(segment["label"]), "style": style, "role": item.get("role", "body")})
            label_report.append({"layer_id": layer_id, "segment_id": sid, "frame": box, "anchor": list(entry["anchor"]),
                                 "model_anchor": list(entry["model_anchor"]), "anchor_visibility": "proven against enclosing upper-layer solids",
                                 "anchor_candidates": entry["candidates"], "leader_points": points,
                                 "lines": entry["measure"]["lines"], "font_size": style["font_size"]})
    # Check the complete text boxes, including another leader's stroke, not
    # only centreline separation. The owning leader intentionally ends at its
    # label edge. The reserved columns make this bounded check inexpensive.
    from presentation_topology import _segment_hits_box
    leader_padding = math.sqrt(2)*.625 + 1e-7
    for label in label_report:
        bx, by, bw, bh = label["frame"]
        protected = [bx-leader_padding, by-leader_padding, bw+2*leader_padding, bh+2*leader_padding]
        for other in label_report:
            if other is label:
                continue
            if any(_segment_hits_box(p, q, protected) for p, q in zip(other["leader_points"], other["leader_points"][1:])):
                raise SpatialError("another leader crosses a protected label box", "label_protection",
                                   layer_id=label["layer_id"], segment_id=label["segment_id"])
    report = {"contract": VERSION, "encoding": "categorical; equal angles are not shares", "projection": [[1,-1,0],[.5,.5,-1]],
              "scale": scale, "origin": list(origin), "model_dimensions": {k: item[k] for k in ("radius", "inner_radius", "thickness", "explosion_gap", "angular_gap_degrees")},
              "layer_z": [i*(thickness+gap) for i in range(len(layers))], "geometry_area": geometry_area, "model_control_hull": hull,
              "ideal_full_circle_bounds_at_z0": arc_bounds(radius, 0, math.tau), "faces": report_faces, "labels": label_report,
              "bounds_method": "circle endpoints/extrema are ideal; actual cubic derivative extrema and control hull recorded per face; native encoding may use hull",
              "curve_method": "circular cubic approximation split at <=45 degrees; exact endpoints/tangents, not exact conics",
              "curve_enclosure": {"numeric_margin_model_units": radius*1e-6,
                  "outer_cover_radius": radius*math.sqrt(1+(4/3*math.tan(math.pi/16))**2)+radius*1e-6,
                  "inner_exclusion_radius": inner*math.cos(math.pi/8)-radius*1e-6,
                  "anchor_inner_limit": inner*math.sqrt(1+(4/3*math.tan(math.pi/16))**2)+radius*1e-6,
                  "anchor_outer_limit": radius*math.cos(math.pi/8)-radius*1e-6},
              "paint_order": "ordered layer z intervals; rear caps by b/abs(a), inner back walls, front caps by b/abs(a), outer front walls, tops",
              "label_protection": {"full_text_boxes": "disjoint reserved columns with 8px inter-label gap",
                  "geometry_clearance": clearance, "other_leader_stroke_clearance": "checked with sqrt(2) times half-width (90-degree miter bound) plus 1e-7px"},
              "leader_scope": "editable visual polylines behind solids; no obstacle routing, attachment or independent-shape-move recomputation",
              "measurement": "shared DrawingML estimator; fixed screen font; not actual host font calibration"}
    metadata = copy.deepcopy(item.get("metadata", {}))
    if not isinstance(metadata, dict):
        raise SpatialError("metadata must be an object")
    metadata.update(component="exploded-layers", component_contract=VERSION, component_frame=list(area), spatial_report=report)
    return {"id": cid, "type": "group", "metadata": metadata, "children": leaders+groups+labels,
            **{k: copy.deepcopy(item[k]) for k in ("source_ref", "content_ref", "relation_ref") if k in item}}
