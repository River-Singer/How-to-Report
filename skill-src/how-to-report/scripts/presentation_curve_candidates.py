"""Bounded DrawingML handle proposals. Only the router can accept a result."""
from __future__ import annotations

from itertools import product

from presentation_curve_geometry import EMU, NORMALS, encoded_span, native_commands


def port_point(frame, port):
    x, y, w, h = frame
    nx, ny = NORMALS[port]
    return x + (1+nx)*w/2, y + (1+ny)*h/2


def port_pairs(edge, direction):
    # Keep the source following reading order if only one station must change.
    a, b, c, d = (("right", "left", "top", "bottom") if direction == "right"
                  else ("bottom", "top", "left", "right"))
    return sorted(product([edge["from_port"]] if "from_port" in edge else (a, c, d, b),
                          [edge["to_port"]] if "to_port" in edge else (b, c, d, a)),
                  key=lambda pair: (pair[0] != a) + (pair[1] != b))


def _distinct(values):
    return list(dict.fromkeys(values))[:12]


def _handles(start, end, source, target, area, obstacles, gap, radius):
    """Work in signed page offsets from the source, first along its axis.

    Adj1 and adj3 are longitudinal elbows. Adj2 selects a transverse lane.
    Try corridor centres, then bias towards the outer wall as curves cut
    inside their elbow skeleton. Interleave depths before using finer offsets.
    """
    i = int(source in ("top", "bottom"))
    j = 1-i
    x, y = end[i]-start[i], end[j]-start[j]
    sign = NORMALS[source][i]
    out = NORMALS[target]
    if not x or not y:
        if not y and sign*x > 0 and out[i] == -sign:
            yield "line", ()
        return
    if sign*x > 0 and out[j]*y < 0:
        yield "curvedConnector2", ()

    lo, hi = area[j]-start[j], area[j]+area[j+2]-start[j]
    boxes = [(b[i]-start[i], b[i]+b[i+2]-start[i], b[j]-start[j], b[j]+b[j+2]-start[j])
             for b in obstacles if b[i] <= max(start[i], end[i]) and b[i]+b[i+2] >= min(start[i], end[i])]
    blockers = [b for b in boxes if b[2] <= max(0, y)+gap and b[3] >= min(0, y)-gap]
    lanes, front, back = [], [], []
    if blockers:
        low, high = min(b[2] for b in blockers), max(b[3] for b in blockers)
        lanes.extend([(3*lo+low)/4, (3*hi+high)/4,
                      (min(0, y)+low)/2, (max(0, y)+high)/2, (lo+low)/2, (hi+high)/2,
                      low-gap-radius, high+gap+radius])
        front.extend(sorted((v/2 for b in blockers for v in b[:2] if v*sign > 0), key=abs)[:1])
        back.extend(sorted(((v+x)/2 for b in blockers for v in b[:2] if (v-x)*out[i] > 0),
                           key=lambda v: abs(v-x))[:1])
    lanes.extend([y/2, y/3, y*2/3, (lo+min(0, y))/2, (hi+max(0, y))/2,
                  min(0, y)-2*radius, max(0, y)+2*radius, lo+gap, hi-gap])
    lanes = _distinct(v for v in lanes if lo < v < hi and v and v != y
                      and (not out[j] or (v-y)*out[j] > 0))
    # Outward and same-side ports may have almost zero longitudinal span
    # while both ends have ample room to travel towards the component wall.
    # Use the actual free axis, not just multiples of a tiny endpoint delta.
    if sign*x < 0 or out[i]*x > 0:
        wall = area[i] + (area[i+2] if sign > 0 else 0)
        front.extend((wall-start[i])*f for f in (.5, 1/3, 2/3, .25))
        if out[i]:
            wall = area[i] + (area[i+2] if out[i] > 0 else 0)
            back.extend(x + (wall-end[i])*f for f in (.5, 1/3, 2/3, .25))
    for travel in (abs(x)/4, abs(x)/3, abs(x)/2, abs(x)/6, 2*radius, gap*1.5,
                   abs(y)/2, abs(x)*2/3, abs(x)*3/4):
        front.append(travel*sign)
        back.append(x+travel*out[i])
    # Re-use fixed fractions for a conventional symmetric S first.
    if out[i]:
        for a in _distinct([x/2, x/3, 2*x/3, *front, *back]):
            if a*sign > 0 and (a-x)*out[i] > 0:
                yield "curvedConnector3", (a,)
    front, back = _distinct(front), _distinct(back)
    pairs = [(u, None) for u in front] if out[j] else list(zip(front, back))
    if out[i]:
        pairs += [(a, c) for a, c in product(front[:4], back[:4]) if (a, c) not in pairs]
    # Diagonal traversal distributes a small candidate budget over both axes.
    for depth in range(len(lanes)+len(pairs)-1):
        for k, v in enumerate(lanes):
            if not 0 <= depth-k < len(pairs):
                continue
            u, w = pairs[depth-k]
            if w is None:
                yield "curvedConnector4", (u, v)
            elif u != w:
                yield "curvedConnector5", (u, v, w)


def _native(start, end, source, target, area, obstacles, gap, radius):
    i = int(source in ("top", "bottom"))
    spans = end[i]-start[i], end[1-i]-start[1-i]
    seen = set()
    for preset, handles in _handles(start, end, source, target, area, obstacles, gap, radius):
        rotation = 0 if preset == "line" else 90*i
        ratios = [value/spans[k%2] for k, value in enumerate(handles)]
        if any(not -21474.83647 <= v <= 21474.83647 for v in ratios):
            continue
        values = tuple(round(r*100000) for r in ratios)
        if (preset, values) in seen:
            continue
        seen.add((preset, values))
        adjustments = {f"adj{k+1}": n for k, n in enumerate(values)}
        yield preset, adjustments, rotation, native_commands(start, end, preset, adjustments, rotation)


def inverse_choices(first, last, pairs, radius):
    """One inverse solve per edge, at the first eligible opposing pair.

    The ordered pairs already reflect author locks, flow and site usage.
    The inverse solver uses unsigned encoded extents. native_commands
    restores both signs and the original orientation for verification.
    """
    from presentation_curve_inverse import detour_handles

    for source, target in pairs:
        axis = int(source in ("top", "bottom"))
        sign = NORMALS[source][axis]
        if NORMALS[target][axis] != -sign:
            continue
        start, end = port_point(first, source), port_point(last, target)
        span = encoded_span(start, end)
        x, y = sign*span[axis], abs(span[1-axis])
        if x <= 0 or not y:
            continue
        guides, work = detour_handles(x, y)
        work.update(from_port=source, to_port=target)
        if not work["optimum_at_scale"]:
            return (), {**work, "status": "inverse_search_incomplete"}
        if not guides:
            return (), {**work, "status": "below_radius_resolution"}
        num, den = radius.as_integer_ratio()
        if (work["radius_lower_units"]+1)*den <= num*work["radius_scale"]:
            return (), {**work, "status": "radius_below_minimum"}
        preset, rotation = "curvedConnector5", 90*axis
        return tuple((source, target, start, end, preset, adj, rotation,
                      native_commands(start, end, preset, adj, rotation))
                     for adj in guides), work
    return (), {"status": "no_opposing_nonaxial_pair"}


def _precise(start, end, source, target, area, obstacles, config, stroke):
    from presentation_curve_fallback import precise_candidates

    for commands in precise_candidates(start=start, end=end, from_port=source, to_port=target,
                                       area=area, obstacles=obstacles, clearance=config["clearance"],
                                       min_radius=config["min_radius"], stroke_width=stroke,
                                       limit=config["candidate_cap"]):
        # All controls are on the same EMU lattice. The converter's relative
        # coordinates therefore reproduce them even with a fractional origin.
        yield "path", {}, 0, [[op, *(round(v*EMU)/EMU for v in coords)] for op, *coords in commands]


def candidates(first, last, pairs, area, obstacles, config, stroke):
    """Round robin so an expensive family cannot starve alternative sites."""
    active = []
    for source, target in pairs:
        start, end = port_point(first, source), port_point(last, target)
        if config["mode"] == "native":
            stream = _native(start, end, source, target, area, obstacles,
                             config["clearance"]+stroke, config["min_radius"])
        else:
            stream = _precise(start, end, source, target, area, obstacles, config, stroke)
        active.append((source, target, start, end, stream))
    while active:
        pending = []
        for row in active:
            *sites, stream = row
            choice = next(stream, None)
            if choice is not None:
                yield (*sites, *choice)
                pending.append(row)
        active = pending
