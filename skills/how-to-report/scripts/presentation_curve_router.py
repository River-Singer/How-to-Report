"""Route one measured topology edge without moving nodes or changing modes.

The candidate space is finite. Passing proves a local static geometry check,
not continued attachment or obstacle avoidance after editing in a viewer.
"""
from __future__ import annotations

from collections import Counter
from itertools import islice
from math import isfinite

from presentation_curve_candidates import candidates, inverse_choices, port_pairs, port_point
from presentation_curve_geometry import (
    EMU, NORMALS, bounds, certified_radius, coordinate_margin, disjoint, encoded_span, hits_box, leaves_node, length,
    native_commands, native_radius, normals_ok, padded, path_conflict, segments, simple_path,
)
from presentation_curve_proximity import prior_gap, prior_proximity


DEFAULTS = {"mode": "native", "clearance": 4, "min_radius": 4, "candidate_cap": 256}


def _number(value, name):
    if type(value) in (int, float):
        try:
            if isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{name} must be a finite number")


def validate_routing(raw):
    if not isinstance(raw, dict) or set(raw) - DEFAULTS.keys():
        raise ValueError("routing must be an object with mode, clearance, min_radius or candidate_cap")
    config = {**DEFAULTS, **raw}
    if config["mode"] not in ("native", "precise"):
        raise ValueError("routing.mode must be native or precise")
    config["clearance"] = _number(config["clearance"], "routing.clearance")
    config["min_radius"] = _number(config["min_radius"], "routing.min_radius")
    if config["clearance"] < 0:
        raise ValueError("routing.clearance must be nonnegative")
    if config["min_radius"] <= 0:
        raise ValueError("routing.min_radius must be positive")
    if type(config["candidate_cap"]) is not int or not 1 <= config["candidate_cap"] <= 4096:
        raise ValueError("routing.candidate_cap must be an integer in 1..4096")
    return config


def _frame(value):
    if not isinstance(value, (tuple, list)) or len(value) != 4:
        raise ValueError("expected [x, y, width, height]")
    x, y, w, h = (_number(n, "coordinate") for n in value)
    if w <= 0 or h <= 0 or x+w <= x or y+h <= y:
        raise ValueError("node and component dimensions must be positive")
    if max(abs(x), abs(y), abs(x+w), abs(y+h), w, h) > 1e9:
        raise ValueError("frame exceeds the supported coordinate range")
    if not round(w*EMU) or not round(h*EMU):
        raise ValueError("frame dimensions collapse at DrawingML precision")
    return x, y, w, h


def _previous(prior):
    if not isinstance(prior, (list, tuple)) or len(prior) > 256:
        raise ValueError("prior must be a list of at most 256 routed edges")
    for item in prior:
        if (not isinstance(item, dict) or item.get("status") != "ROUTED"
                or not isinstance(item.get("edge_id"), str)):
            raise ValueError("prior must contain only routed edges")
        stroke = _number(item.get("stroke_width"), "prior.stroke_width")
        if stroke < .01:
            raise ValueError("prior.stroke_width must be at least .01")
        path = segments(item.get("commands"))
        yield item["edge_id"], path, padded(bounds(path)), stroke


def _arrow_bounds(end, port, stroke):
    # Terminal triangle, markerUnits=strokeWidth, view 3x3 and ref=(3,1.5).
    # Reserve a 4x4 box aligned to the outward target normal, behind the tip.
    nx, ny = NORMALS[port]
    return [end[0]+2*stroke*(nx-1), end[1]+2*stroke*(ny-1), 4*stroke, 4*stroke]


def _radii(path, preset, adjustments, rotation, required):
    if preset == "path":
        return [certified_radius(segment, required) for segment in path]
    if preset == "line":
        return [None]
    # Centre translation does not affect curvature. Check quantized extents
    # as well as the designed values, since rounding a short axis can matter.
    start, end = path[0][0], path[-1][-1]
    span = tuple(v/EMU for v in encoded_span(start, end))
    encoded = segments(native_commands((0, 0), span, preset, adjustments, rotation))
    return [min(native_radius(a), native_radius(b)) for a, b in zip(path, encoded)]


def _rejectable_tail(choice, required):
    """Cheap sufficient rejection. A feasible ordinary tail is never displaced.

    _radii takes the smaller of each design and encoded radius. A design
    failure therefore cannot be repaired by encoding. Do not test obstacle
    or marker geometry here. At most two ordinary choices reach this screen.
    """
    commands = choice[-1]
    if any(abs(v) > 1e9 for command in commands for v in command[1:]):
        return True
    return any(len(segment) == 4 and native_radius(segment) < required
               for segment in segments(commands))


def _geometry(choice, first, last, obstacles, area, config, stroke, arrow):
    source, target, start, end, preset, adj, rotation, commands = choice
    if any(abs(v) > 1e9 for command in commands for v in command[1:]):
        return "coordinate_range"
    path = segments(commands)
    if (any(abs(a-b) > 1/EMU for a, b in zip((*start, *end), (*path[0][0], *path[-1][-1])))
            or not normals_ok(path, source, target)):
        return "endpoint_or_tangent"
    error = coordinate_margin(area, adj)
    gap = config["clearance"] + stroke + error
    frame = bounds(path)
    ink = padded(frame, stroke/2)
    marker = _arrow_bounds(end, target, stroke) if arrow else None
    if marker:
        marker_box = padded(marker)
        ink = (min(ink[0], marker_box[0]), min(ink[1], marker_box[1]),
               max(ink[2], marker_box[2]), max(ink[3], marker_box[3]))
        if any(not disjoint(marker_box, padded(node, gap-stroke/2))
               for node in (first, *obstacles.values())):
            return "arrow_clearance"
    inner = padded(area, -error)
    if ink[0] < inner[0] or ink[1] < inner[1] or ink[2] > inner[2] or ink[3] > inner[3]:
        return "component_bounds"
    line_box = padded(frame)
    narrow = []
    for key, node in obstacles.items():
        box = padded(node, gap)
        if disjoint(line_box, box, stroke/2):
            continue
        if any(hits_box(s, box) for s in path):
            return "obstacle:" + key
        # An extra half stroke is a preference only. This separates solutions
        # that skim an obstacle from similarly short ones with more room.
        if any(hits_box(s, padded(node, gap+stroke/2)) for s in path):
            narrow.append(key)
    if not leaves_node(path, source, first, gap) or not leaves_node(
            [s[::-1] for s in reversed(path)], target, last, gap):
        return "endpoint_clearance"
    radii = _radii(path, preset, adj, rotation, config["min_radius"])
    smallest = min((r for r in radii if r is not None), default=None)
    if smallest is not None and (smallest < config["min_radius"] or not isfinite(smallest)):
        return "radius_unmet_or_unproved"
    if not simple_path(path):
        return "self_contact_or_reversal"
    return path, frame, radii, smallest, error, marker, ink, narrow


def _rank(choice, geometry, prior, stroke, config, direction, best_cost):
    source, target, start, end, preset, adj, rotation, commands = choice
    path, frame, radii, smallest, error, marker, ink, narrow = geometry
    flow = ("right", "left") if direction == "right" else ("bottom", "top")
    conflicts, intersections, shared = [], [], []
    line_box = padded(frame)
    for identifier, previous, box, width in prior:
        gap = prior_gap(config["clearance"], stroke, width, error)
        if disjoint(line_box, box, gap):
            continue
        if any(p in (previous[0][0], previous[-1][-1]) for p in (path[0][0], path[-1][-1])):
            shared.append(identifier)
        if not disjoint(line_box, box) and path_conflict(path, previous, 0, site_radius=2*gap):
            intersections.append(identifier)
            conflicts.append(identifier)
        elif path_conflict(path, previous, gap):
            conflicts.append(identifier)
        # Counts can only increase. Skip the rest of a dominated candidate.
        if best_cost and (len(intersections), len(conflicts), len(shared)) > best_cost[:3]:
            return None
    distance = length(path)
    turns = sum(len(s) == 4 for s in path)
    # The same length can hide very different radii. Penalise high curvature
    # even among admissible solutions. Preserve the source axis on ties.
    curvature = 0 if smallest is None else 16*(config["min_radius"]/smallest)
    score = (distance + 3*turns + curvature + 2*stroke*len(narrow)
             + 12*(source != flow[0]) + 6*(target != flow[1]))
    cost = len(intersections), len(conflicts), len(shared), round(score, 6)
    report = {
        "from_port": source, "to_port": target, "start": list(start), "end": list(end),
        "preset": preset, "adjustments": adj, "rotation": rotation, "commands": commands,
        "bounds": frame, "ink_bounds": [ink[0], ink[1], ink[2]-ink[0], ink[3]-ink[1]],
        "min_radius": smallest, "length": distance, "stroke_width": stroke,
        "native_endpoint_references": config["mode"] == "native",
        "checks": {
            "scope": "static component frames, including node labels",
            "obstacles": "closed padded rectangles, whole path including endpoints",
            "coordinate_margin": error, "node_margin": config["clearance"] + stroke + error,
            "within_extra_half_stroke": narrow,
            "normals": "outward departure, inward arrival, aligned positive tangents at joins",
            "endpoint_contact": "initial outward port strip only",
            "arrow_bounds": marker,
            "radius": ("straight, zero curvature" if smallest is None else
                       "integer EMU derivative hull lower bound" if preset == "path" else
                       "orthogonal cubic closed form, minimum over design and EMU extents"),
            "segment_min_radius": radii,
            "length": "chord and control polygon estimate",
            "intersections": "prior centreline proximity including unresolved overlaps, excluding shared site vicinity",
            "prior_intersections": intersections, "prior_conflicts": conflicts,
            "shared_site_intersections": [key for key in intersections if key in shared],
            "shared_site_edges": shared, "prior_count": len(prior),
            "score": cost[-1], "curvature_penalty": curvature,
            "optimality": "local candidates only", "after_edit": "not_measured",
        },
    }
    return cost, report


def _departure(path, source):
    """Initial transverse direction of a branch relative to its target.

    The first nonzero transverse Bernstein coefficient determines the
    sign immediately after leaving the site, including tangent controls.
    """
    cross = int(source in ("right", "left"))
    origin = path[0][0][cross]
    toward = path[-1][-1][cross]-origin
    if not toward:
        return "aligned"
    first = next(p[cross]-origin for segment in path for p in segment if p[cross] != origin)
    return "toward_target" if first*toward > 0 else "against_target"


def route_connection(*, boxes, edge, area, direction, routing, stroke_width, prior=(), branch_ports=()):
    """Select a single checked edge. Invalid input raises ValueError.

    Only a closed, fixed-site axial obstruction is reported as infeasible.
    An incomplete search must never be rendered as an unchecked straight line.
    """
    config = validate_routing(routing)
    if (not isinstance(branch_ports, tuple) or len(branch_ports) > 4
            or not all(isinstance(p, str) and p in NORMALS for p in branch_ports)):
        raise ValueError("branch_ports must be a tuple of up to four sibling source ports")
    if direction not in ("right", "down"):
        raise ValueError("direction must be right or down")
    if (not isinstance(boxes, dict) or not 2 <= len(boxes) <= 64
            or not all(isinstance(k, str) and k for k in boxes)):
        raise ValueError("boxes must be keyed by 2..64 nonempty node IDs")
    if (not isinstance(edge, dict) or set(edge) - {"id", "from", "to", "from_port", "to_port", "arrow"}
            or not all(isinstance(edge.get(k), str) and edge[k] for k in ("id", "from", "to"))
            or edge["from"] == edge["to"] or any(edge[k] not in boxes for k in ("from", "to"))):
        raise ValueError("edge must identify two distinct known nodes")
    for key in ("from_port", "to_port"):
        if key in edge and (not isinstance(edge[key], str) or edge[key] not in NORMALS):
            raise ValueError(f"invalid edge.{key}")
    arrow = edge.get("arrow", False)
    if type(arrow) is not bool or (arrow and config["mode"] == "precise"):
        raise ValueError("arrow must be boolean and requires native routing when true")
    stroke = _number(stroke_width, "stroke_width")
    if stroke < .01:
        raise ValueError("stroke_width must be at least .01")
    previous = list(_previous(prior))
    area = _frame(area)
    obstacles = {key: _frame(value) for key, value in boxes.items()}
    first, last = obstacles.pop(edge["from"]), obstacles.pop(edge["to"])
    pairs = port_pairs(edge, direction)
    if previous and config["mode"] == "native":
        occupied = {point for _, path, _, _ in previous for point in (path[0][0], path[-1][-1])}
        pairs.sort(key=lambda pair: (port_point(first, pair[0]) in occupied)
                   + (port_point(last, pair[1]) in occupied))
    cap = config["candidate_cap"]
    stream = candidates(first, last, pairs, area, list(obstacles.values()), config, stroke)
    count, best, best_cost, rejections = 0, None, None, Counter()
    reserve = 2 if config["mode"] == "native" and cap >= 3 else 0
    inverse = {"status": "not_needed" if reserve else "low_budget", "selected": False,
               "tail_screened": 0, "tail_replaced": 0,
               "pivot_iterations": 0, "k_trials": 0, "fit_calls": 0, "geometry_calls": 0}

    def proposals():
        # On success continue the ordinary sequence unchanged. Otherwise
        # reserve the last two slots only when empty or provably infeasible.
        yield from islice(stream, cap-reserve)
        if not reserve or best is not None:
            yield from stream
            return
        tail = list(islice(stream, reserve))
        for n, choice in enumerate(tail, 1):
            inverse["tail_screened"] = n
            if not _rejectable_tail(choice, config["min_radius"]):
                inverse["status"] = "ordinary_tail_retained"
                yield from tail
                return
        extra, work = inverse_choices(first, last, pairs, config["min_radius"])
        inverse.update(work)
        if not extra:
            yield from tail
            return
        inverse["tail_replaced"] = len(tail)
        for n, option in enumerate(extra, 1):
            inverse["geometry_calls"] = n
            yield option

    for choice in islice(proposals(), cap):
        count += 1
        geometry = _geometry(choice, first, last, obstacles, area, config, stroke, arrow)
        if isinstance(geometry, str):
            rejections[geometry] += 1
            continue
        ranked = _rank(choice, geometry, previous, stroke, config, direction, best_cost)
        if ranked is None:
            continue
        cost, report = ranked
        if config["mode"] == "native" and branch_ports:
            # A first branch has no earlier edge to warn it against
            # curling through the space where the next sibling must pass.
            # Prior whole-path crossings and conflicts still take precedence.
            departure = _departure(geometry[0], choice[0]) if choice[0] in branch_ports else "other_site"
            report["checks"]["branch_departure"] = departure
            cost = (*cost[:3], int(departure == "against_target"), cost[-1])
        if best_cost is None or cost < best_cost:
            best_cost, best = cost, report
        if not any(cost[:-1]) and count == 1 and len(choice[-1]) == 2:
            break  # Direct, conflict-free first choice.
    result = {"edge_id": edge["id"], "mode": config["mode"], "candidates": count,
              "candidate_cap": cap, "budget_reached": count == cap, "rejections": dict(rejections)}
    if config["mode"] == "native":
        if inverse["geometry_calls"]:
            inverse.update(status="selected" if best else "geometry_rejected", selected=bool(best))
        result["inverse"] = inverse
    if best:
        if config["mode"] == "native" and best["checks"]["prior_conflicts"]:
            best["checks"]["prior_proximity"] = prior_proximity(best, previous, config["clearance"], edge["id"])
        return {**result, "status": "ROUTED", **best}
    if config["mode"] == "native" and len(pairs) == 1:
        source, target = pairs[0]
        start, end = port_point(first, source), port_point(last, target)
        if (start[0] == end[0] or start[1] == end[1]) and any(
                hits_box((start, end), padded(node)) for node in obstacles.values()):
            # All guide ordinates on a zero-extent axis are identically zero.
            return {**result, "status": "INFEASIBLE", "reason": "fixed_axial_native_obstruction"}
    reason = "candidate_budget" if count == cap else "no_verified_candidate"
    return {**result, "status": "SEARCH_INCOMPLETE", "reason": reason}
