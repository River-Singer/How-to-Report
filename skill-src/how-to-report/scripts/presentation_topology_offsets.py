"""Measured spacing for native forks and bounded placement for skip edges."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import math

from presentation_curve_geometry import EMU, NORMALS, coordinate_margin, encoded_span
from presentation_curve_router import route_connection


def _closed_gap(first_units, spans, encoded, radius, node_gap):
    """Check the two EMU grid points straddling the lower bound without epsilon.

    With no interior point available, only a boundary may remain. Compare
    squared lengths as exact rationals for both the design floats and EMUs.
    """
    threshold = 8*Fraction(radius)

    def fits(g, y):
        return 3*min(g, y)**2 >= threshold*max(g, y)

    for units in (first_units-1, first_units):
        design = Fraction(units/EMU)
        saved = Fraction(units, EMU)
        if (min(design, saved) >= node_gap and all(fits(design, Fraction(y)) for y in spans)
                and all(fits(saved, Fraction(y, EMU)) for y in encoded)):
            return units/EMU
    return None


def fork_gap(*, layers, edges, sizes, down, node_gap, initial, available, radius):
    """Propose one default gap before routing a centered two-child fork.

    A symmetric curvedConnector3 has two perpendicular arms of lengths
    g/2 and y/2 on each half. Rmin = 3 min(g,y)^2 / (8 max(g,y)).
    Intersect both children's intervals in design and DrawingML units.
    This is a spacing proposal only. The router still checks the full ink.
    """
    if len(layers) != 2 or len(layers[0]) != 1 or len(layers[1]) != 2 or len(edges) != 2:
        return None
    ports = ("bottom", "top") if down else ("right", "left")
    if (any(e["from"] != layers[0][0] or (e.get("from_port"), e.get("to_port")) != ports for e in edges)
            or {e["to"] for e in edges} != set(layers[1])):
        return None

    # Each child is offset from the rank centre by half the *other*
    # child's cross dimension plus half the node gap.
    cross = 0 if down else 1
    a, b = layers[1]
    spans = {a: (sizes[b][cross]+node_gap)/2, b: (sizes[a][cross]+node_gap)/2}
    if not all(0 < v <= 1e9 for v in (*spans.values(), available)):
        return None
    encoded = encoded_span((0, 0), tuple(spans.values()))
    offsets = [*spans.values(), *(value/EMU for value in encoded)]
    small, large = min(offsets), max(offsets)
    detail = {
        "scope": "symmetric curvedConnector3 radius and node spacing", "cross_spans_px": spans,
        "initial_gap_px": initial, "selected_gap_px": initial, "suggested_gap_px": None,
        "available_gap_px": available, "spare_px": available-initial, "min_radius_px": radius,
        "node_gap_px": node_gap, "required_gap_px": None,
        "status": "unchanged", "gap_bounds_px": None,
    }
    if radius > .375*small:
        return {**detail, "reason": "short_cross_span",
                "suggestion": "review node_gap or branch sizes before increasing layer_gap"}
    lower = math.sqrt((8*radius/3)*large)
    upper = .375*small**2/radius
    detail["gap_bounds_px"] = [lower, upper if math.isfinite(upper) else None]
    # The centred parent lies over a child or within the gap between them.
    # At least one child therefore needs the full node gap on the main axis.
    detail["required_gap_px"] = max(lower, node_gap)
    if lower > upper:
        return {**detail, "reason": "disjoint_radius_intervals",
                "suggestion": "review unequal cross spans or allow automatic ports"}
    if node_gap > upper:
        return {**detail, "reason": "node_gap_above_radius_bound",
                "suggestion": "review the cross spans or allow automatic ports while retaining node_gap"}
    if initial > upper:
        return {**detail, "reason": "default_above_range",
                "suggestion": "review the cross spans or specify a smaller layer_gap within the radius bounds"}
    if max(lower, node_gap) <= initial:
        return {**detail, "reason": "default_in_range"}

    # Round inward. Prefer a whole pixel, but retain narrow, subpixel slots.
    first_units = max(math.floor(lower*EMU)+1, math.ceil(node_gap*EMU))
    first = first_units/EMU
    preferred = math.ceil(first)
    suggested = preferred if preferred < upper else first
    selected = min(suggested, math.floor(available*EMU)/EMU)
    if first >= upper or selected < first or selected > available:
        boundary = _closed_gap(first_units, spans.values(), encoded, radius, node_gap)
        if boundary is None and first >= upper:
            return {**detail, "reason": "no_verified_emu_gap",
                    "suggestion": "review the cross spans or allow automatic ports"}
        if boundary is None or boundary > available:
            if boundary is not None and (first >= upper or boundary < first):
                suggested = boundary
            return {**detail, "reason": "insufficient_space", "suggested_gap_px": suggested,
                    "suggestion": "enlarge the slot along the flow to accommodate the suggested layer gap"}
        selected = boundary
        detail["closed_bound"] = True
    reason = "default_below_node_gap" if node_gap > lower else "default_below_radius_bound"
    return {**detail, "status": "expanded", "reason": reason,
            "suggested_gap_px": selected, "selected_gap_px": selected, "spare_px": available-selected}


def _arm_interval(span, radius, margin):
    """Bound the variable arm u of a perpendicular curvedConnector2.

    For fixed v, Rmin = .75*min(u,v)²/max(u,v). At either end the axial
    motion arm*F(t) must exit the port strip before lateral motion
    other_arm*G(t) leaves its sides. Both functions are monotone.
    The full verifier still checks the actual unrounded and encoded paths.
    """
    if span <= margin or radius > .75*span:
        return None

    def axial(t):
        return t*(3-t*t)/2

    def lateral(t):
        return t*t*(3-t)/2

    def crossing(motion):
        lo, hi = 0., 1.
        for _ in range(48):
            t = (lo + hi)/2
            if span*motion(t) < margin:
                lo = t
            else:
                hi = t
        return lo, hi

    lower = margin/axial(crossing(lateral)[0])
    upper = margin/lateral(crossing(axial)[1])
    encoded_span = round(round(span, 8)*EMU)/EMU
    return [max(math.sqrt(4*radius*max(span, encoded_span)/3), lower),
            min(.75*min(span, encoded_span)**2/radius, upper)]


def _alternatives(boxes, edges, layers, direction, area, inner, routing, stroke, node_gap):
    """Try the first eligible A→B→C plus A→C, moving only singleton B.

    The main axis is unchanged. The other axis is shared by the direct
    connection and initially intersects B. Both signs are independent.
    """
    if not layers or routing["mode"] != "native":
        return [], None
    if any("from_port" in e or "to_port" in e for e in edges):
        return [], {"status": "fixed_ports"}
    if routing["candidate_cap"] == 1:
        return [], {"status": "single_candidate_budget"}

    axis = int(direction == "down")
    cross = 1-axis
    forward, back = ("bottom", "top") if axis else ("right", "left")
    sides = ("right", "left") if axis else ("bottom", "top")
    ranks = {node: i for i, layer in enumerate(layers) for node in layer}
    pairs = {(edge["from"], edge["to"]): edge for edge in edges}
    margin = routing["clearance"] + stroke + coordinate_margin(area)
    for (a, c), skip in pairs.items():
        if ranks[c] != ranks[a]+2 or len(layers[ranks[a]+1]) != 1:
            continue
        b, = layers[ranks[a]+1]
        if (a, b) not in pairs or (b, c) not in pairs:
            continue
        first, middle, last = boxes[a], boxes[b], boxes[c]
        line = first[cross]+first[cross+2]/2
        if line != last[cross]+last[cross+2]/2 or not middle[cross] <= line <= middle[cross]+middle[cross+2]:
            continue
        before = middle[axis]-first[axis]-first[axis+2]/2
        after = last[axis]+last[axis+2]/2-middle[axis]-middle[axis+2]
        arms = [_arm_interval(span, routing["min_radius"], margin) for span in (before, after)]
        if None in arms:
            continue
        half = middle[cross+2]/2
        minimum = max(half+margin, first[cross+2]/2+arms[0][0], last[cross+2]/2+arms[1][0])
        maximum = min(first[cross+2]/2+arms[0][1], last[cross+2]/2+arms[1][1])
        # Quantize inward. The midpoint maximizes the smaller of the
        # two margins. Keep the minimum as a separate, checked proposal.
        lo = math.floor(minimum*EMU)+1
        options = []
        for sign, side in zip((1, -1), sides):
            room = inner[cross]+inner[cross+2]-line if sign > 0 else line-inner[cross]
            hi = math.floor(min(room-half, maximum)*EMU)
            if hi < lo:
                continue
            # Reserve the direct sites. Only this trial fixes these stations.
            ports = {(a, b): (side, back), (b, c): (forward, side), (a, c): (forward, back)}
            for distance in dict.fromkeys(((lo+hi)//2, lo)):
                moved = list(middle)
                moved[cross] = line+sign*distance/EMU-half
                if any(key != b and all(moved[i] < other[i]+other[i+2]+node_gap
                                        and other[i] < moved[i]+moved[i+2]+node_gap for i in (0, 1))
                       for key, other in boxes.items()):
                    continue
                reserve = min(distance-lo, hi-distance)/EMU
                options.append((moved[cross]-middle[cross], {**boxes, b: moved}, ports, reserve))
        options.sort(key=lambda option: (-option[3], round(abs(option[0]), 8)))
        detail = {"status": "trial" if options else "insufficient_space",
                  "method": "single obstructed rank, direct line and two unadjusted cubic turns",
                  "edge_id": skip["id"], "node_id": b, "axis": "xy"[cross],
                  "original_frame": middle, "minimum_offset_px": lo/EMU,
                  "arm_intervals_px": arms, "obstacle_margin_px": margin}
        return options[:routing["candidate_cap"]-1], detail
    return [], None


def solve_edges(*, boxes, edges, layers, direction, area, inner, routing, stroke, node_gap):
    """Validate every edge again for each placement, sharing one cap per edge."""
    alternatives, evidence = _alternatives(boxes, edges, layers, direction, area, inner,
                                           routing, stroke, node_gap)
    cap = routing["candidate_cap"]
    used = {e["id"]: 0 for e in edges}
    # The first sibling cannot yet see subsequent paths. Distinguish
    # possibly shared source sites from unrelated, independently locked ports.
    starts = Counter((e["from"], port) for e in edges for port in NORMALS
                     if e.get("from_port", port) == port)
    trials, best = [], None
    for i, (delta, frames, ports, reserve) in enumerate([(0, boxes, {}, 0), *alternatives]):
        # Each side tests one specific no-handle path per edge. Preserve
        # the rest of the candidate budget for the original node positions.
        limit = 1 if i else cap-len(alternatives)
        config = {**routing, "candidate_cap": limit}
        routes = []
        inverse_by_edge = {}
        trial = {"delta_px": delta, "candidate_cap": limit, "placement_reserve_px": reserve,
                 "candidates_in_edge_order": []}
        trials.append(trial)
        for edge in edges:
            pair = ports.get((edge["from"], edge["to"]))
            request = {**edge, "from_port": pair[0], "to_port": pair[1]} if pair else edge
            branch_ports = tuple(p for p in NORMALS if starts[edge["from"], p] > 1)
            route = route_connection(boxes=frames, edge=request, area=area, direction=direction,
                                     routing=config, stroke_width=stroke, prior=routes, branch_ports=branch_ports)
            routes.append(route)
            used[edge["id"]] += route["candidates"]
            trial["candidates_in_edge_order"].append(route["candidates"])
            if route.get("inverse", {}).get("tail_screened") or route.get("inverse", {}).get("k_trials"):
                # Preserve work spent on the original placement even if
                # an alternative with a single candidate wins this trial.
                inverse_by_edge[edge["id"]] = route["inverse"]
                trial["inverse_by_edge"] = inverse_by_edge
            if route["status"] != "ROUTED":
                trial.update(status=route["status"], reason=route["reason"], edge_id=edge["id"])
                break
        if not alternatives:
            return boxes, routes, evidence
        if not i:
            original = routes
        if "reason" in trial:
            continue
        counts = [sum(len(r["checks"][field]) for r in routes)
                  for field in ("prior_intersections", "prior_conflicts", "shared_site_edges")]
        adjusted = sum(bool(r["adjustments"]) for r in routes)
        score = (*counts, adjusted, -reserve, round(abs(delta), 8))
        trial.update(status="ROUTED", intersections=counts[0], conflicts=counts[1],
                     shared_sites=counts[2], adjusted_edges=adjusted)
        if best is None or score < best[0]:
            best = score, i, frames, routes
    _, selected, frames, routes = best or (None, 0, boxes, original)
    evidence.update(status="shifted" if selected else "original", trials=trials,
                    selected=selected, candidates_by_edge=used)
    for route in routes:
        total = used[route["edge_id"]]
        route.update(trial_candidates=route["candidates"], candidates=total,
                     candidate_cap=cap, budget_reached=total == cap)
    return frames, routes, evidence
