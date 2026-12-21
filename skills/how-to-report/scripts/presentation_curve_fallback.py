"""Finite candidates for explicit, non-snapping freeform connections.

These are proposals in page px. The router must certify the actual curves,
including the two endpoint nodes, before emitting any of them.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from itertools import pairwise
import math

from presentation_curve_geometry import coordinate_margin, delta, disjoint, dot, padded
from presentation_route_ir import PORT_OUTWARD_NORMAL, compress_orthogonal_waypoints, route_grid_orthogonal


_QUARTER_HANDLE = 4 * (math.sqrt(2) - 1) / 3


def _shift(point, direction, amount):
    return point[0] + direction[0] * amount, point[1] + direction[1] * amount


def _clear_run(a, b, obstacles):
    """Closed intersection for one orthogonal run and expanded rectangles."""
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    return all(disjoint((x0, y0, x1, y1), box) for box in obstacles)


def _rounded(points, radius, stub, first, last, obstacles):
    """Trim each right angle and join the runs by tangent cubic arcs."""
    if len(points) < 3:
        return None
    directions = []
    for i, (a, b) in enumerate(pairwise(points)):
        trim = (stub if i == 0 else radius) + (stub if i == len(points) - 2 else radius)
        if math.dist(a, b) + 1e-8 < trim or not _clear_run(a, b, obstacles):
            return None
        directions.append(((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1])))
    if directions[0] != first or directions[-1] != last:
        return None

    previous = points[0]
    commands = [["M", *previous]]
    handle = radius * _QUARTER_HANDLE
    for corner, (u, v) in zip(points[1:-1], pairwise(directions)):
        if dot(u, v) != 0:
            return None  # no reversal
        entry = _shift(corner, u, -radius)
        if math.dist(previous, entry) > 1e-8:
            commands.append(["L", *entry])
        previous = _shift(corner, v, radius)
        commands.append(["C", *_shift(corner, u, handle - radius),
                         *_shift(corner, v, radius - handle), *previous])
    commands.append(["L", *points[-1]])
    return commands


def _spines(a, b, bounds, obstacles, radius):
    """Try direct elbows, then channels beside obstacles and canvas edges."""
    yield ((a[0], b[1]),)
    yield ((b[0], a[1]),)
    for axis in (0, 1):
        across = 1 - axis
        low, high = sorted((a[axis], b[axis]))
        lanes = {(low + high) / 2, low - 2 * radius, high + 2 * radius}
        # Prefer enough room for the entire turn. Also try tight lanes where
        # the control hull may overlap a box but the cubic itself clears it.
        tight = {bounds[axis], bounds[axis + 2], (bounds[axis] + low) / 2,
                 (bounds[axis + 2] + high) / 2}
        for box in obstacles:
            lanes.update((box[axis] - radius - .1, box[axis + 2] + radius + .1))
            tight.update((box[axis] - .1, box[axis + 2] + .1))
        for candidates in (lanes, tight - lanes):
            for pos in sorted(candidates, key=lambda x: (abs(low - x) + abs(high - x), x)):
                if not bounds[axis] <= pos <= bounds[axis + 2]:
                    continue
                if axis == 0:
                    yield (pos, a[across]), (pos, b[across])
                else:
                    yield (a[across], pos), (b[across], pos)


def _grid_detour(start, end, source, target, u, v, bounds, obstacles, radius):
    """One nonuniform-grid proposal for alternating barriers.

    Include a track through each obstacle so an edge cannot jump a thin
    wall. The grid optimizes index distances, never physical curve length.
    At most 30 tracks per axis and four incoming headings per cell.
    """
    axes = []
    for i in (0, 1):
        positions = {bounds[i], bounds[i + 2], start[i], u[i], v[i], end[i]}
        for box in obstacles:
            low, high = box[i], box[i + 2]
            positions.update((low - radius - .1, (low + high) / 2, high + radius + .1))
        axes.append(sorted(p for p in positions if bounds[i] <= p <= bounds[i + 2]))
    xs, ys = axes
    blocked = []
    for l, t, r, b in obstacles:
        blocked.append((bisect_left(xs, l), bisect_left(ys, t),
                        bisect_right(xs, r) - 1, bisect_right(ys, b) - 1))

    def anchor(tip, port):
        # One compressed cell reserves the specified direction at each tip.
        dx, dy = PORT_OUTWARD_NORMAL[port]
        return xs.index(tip[0]) - dx, ys.index(tip[1]) - dy

    route = route_grid_orthogonal(
        grid_max=(len(xs) - 1, len(ys) - 1), start=anchor(u, source), end=anchor(v, target),
        blocked_rects_inclusive=blocked, from_port=source, to_port=target, port_stub_cells=1,
        port_owners=(None, None), node_cap=4096,
    )
    if route["status"] != "ROUTED":
        return []
    # Restore the full physical port runs before trimming or testing them.
    return [start, *((xs[i], ys[j]) for i, j in route["waypoints"][1:-1]), end]


def _proposals(start, end, source, target, bounds, obstacles, stub, min_radius):
    def inside(pt):
        return bounds[0] <= pt[0] <= bounds[2] and bounds[1] <= pt[1] <= bounds[3]

    if start == end or not inside(start) or not inside(end):
        return
    first = PORT_OUTWARD_NORMAL[source]
    nx, ny = PORT_OUTWARD_NORMAL[target]
    last = (-nx, -ny)
    has_spine = False
    dx, dy = end[0] - start[0], end[1] - start[1]
    aligned = dx * first[1] == dy * first[0] and dx * last[1] == dy * last[0]
    if aligned and first == last and dx * first[0] + dy * first[1] > 0 and _clear_run(start, end, obstacles):
        has_spine = True
        yield [["M", *start], ["L", *end]]

    a, b = _shift(start, first, stub), _shift(end, last, -stub)
    if not (inside(a) and inside(b) and _clear_run(start, a, obstacles) and _clear_run(b, end, obstacles)):
        return

    # The port runs are straight even for a single central cubic. A collinear
    # port pair would yield only a straight line or a cusp in this family.
    if not aligned and a != b and dot(first, last) >= 0:
        for fraction in (1/3, 1/2, 2/3):
            handle = math.dist(a, b) * fraction
            p, q = _shift(a, first, handle), _shift(b, last, -handle)
            # Keep the middle derivative in both tangent half-planes, as
            # required by the router's adjacent-piece monotonicity check.
            if inside(p) and inside(q) and min(dot(delta(q, p), d) for d in (first, last)) >= 0:
                yield [["M", *start], ["L", *a], ["C", *p, *q, *b], ["L", *end]]

    # A cubic quarter-circle's minimum curvature radius is about 0.992
    # times its trim distance. Allow extra room for the router's certificate.
    for factor in (1.15, 1.6, 2.0, 1.03):
        radius = max(.1, min_radius * factor)
        u, v = _shift(a, first, radius), _shift(b, last, -radius)
        if not inside(u) or not inside(v):
            continue
        for middle in _spines(u, v, bounds, obstacles, radius):
            points = compress_orthogonal_waypoints([start, u, *middle, v, end])
            commands = _rounded(points, radius, stub, first, last, obstacles)
            if commands:
                has_spine = True
                yield commands

    if not has_spine and 2 <= len(obstacles) <= 8:
        radius = max(.1, min_radius * 1.15)
        u, v = _shift(a, first, radius), _shift(b, last, -radius)
        if inside(u) and inside(v):
            points = _grid_detour(start, end, source, target, u, v, bounds, obstacles, radius)
            commands = _rounded(points, radius, stub, first, last, obstacles)
            if commands:
                yield commands


def precise_candidates(*, start, end, from_port, to_port, area, obstacles, clearance,
                       min_radius, stroke_width, limit):
    """Yield at most limit distinct absolute M/L/C command lists, lazily.

    Inputs are validated by the router. Obstacles exclude the two endpoint
    nodes and use [x, y, width, height]. Nodes and wires have equal stroke
    width. Exhaustion of these finite families is not a proof of no route.
    """
    if limit <= 0:
        return
    x, y, w, h = area
    error = coordinate_margin(area)
    margin = stroke_width / 2 + error
    bounds = (x + margin, y + margin, x + w - margin, y + h - margin)
    gap = clearance + stroke_width
    rects = [padded(box, gap + error) for box in obstacles]
    rects = [r for r in rects if not disjoint(bounds, r)]
    seen = set()
    for commands in _proposals(tuple(start), tuple(end), from_port, to_port, bounds, rects,
                               max(2, gap + .1), min_radius):
        key = tuple(tuple(command) for command in commands)
        if key in seen:
            continue
        seen.add(key)
        yield commands
        if len(seen) >= limit:
            return
