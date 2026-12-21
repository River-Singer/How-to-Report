"""Route IR v0.1 contract, obstacle non-penetration validator, and bounded orthogonal router.

Pure Python 3.10+ stdlib.
Separates three explicit routing outcomes so budget exhaustion is NEVER misreported
as geometric infeasibility:
- `ROUTED`
- `INFEASIBLE`
- `SEARCH_INCOMPLETE`
"""
from __future__ import annotations

import heapq
import math
from typing import Any


ROUTE_IR_SCHEMA = "htr.route-ir.v1"
ROUTE_STATUSES = frozenset({"ROUTED", "INFEASIBLE", "SEARCH_INCOMPLETE"})
VALID_PORTS = frozenset({"top", "right", "bottom", "left"})
PORT_OUTWARD_NORMAL: dict[str, tuple[int, int]] = {
    "top": (0, -1),
    "bottom": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}
PORT_EXIT_DIRECTION: dict[str, str] = {"top": "N", "bottom": "S", "left": "W", "right": "E"}
PORT_ENTRY_DIRECTION: dict[str, str] = {"top": "S", "bottom": "N", "left": "E", "right": "W"}
VALID_MARKERS = frozenset({"none", "arrow", "circle"})
EPS = 1e-6


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def segment_direction(p1: tuple[float, float], p2: tuple[float, float]) -> str:
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    if abs(dx) <= EPS and abs(dy) <= EPS:
        raise ValueError(f"degenerate zero-length route segment at {p1}")
    if abs(dy) <= EPS:
        return "E" if dx > 0 else "W"
    if abs(dx) <= EPS:
        return "S" if dy > 0 else "N"
    raise ValueError(f"non-orthogonal segment from {p1} to {p2}")


def compress_orthogonal_waypoints(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Remove redundant collinear intermediate points from an orthogonal waypoint chain."""
    if len(points) < 2:
        raise ValueError("route requires at least 2 waypoints")
    cleaned: list[tuple[float, float]] = [tuple(points[0])]
    for pt in points[1:]:
        p = (float(pt[0]), float(pt[1]))
        if abs(p[0] - cleaned[-1][0]) <= EPS and abs(p[1] - cleaned[-1][1]) <= EPS:
            continue
        cleaned.append(p)
    if len(cleaned) < 2:
        raise ValueError("all waypoints collapse to a single point")

    out: list[tuple[float, float]] = [cleaned[0]]
    for idx in range(1, len(cleaned) - 1):
        prev_d = segment_direction(out[-1], cleaned[idx])
        next_d = segment_direction(cleaned[idx], cleaned[idx + 1])
        if prev_d != next_d:
            out.append(cleaned[idx])
    out.append(cleaned[-1])
    return out


def orthogonal_segment_intersects_box(
    p1: tuple[float, float],
    p2: tuple[float, float],
    box: tuple[float, float, float, float],
    *,
    clearance: float = 0.0,
) -> bool:
    """Return True iff axis-aligned segment p1->p2 penetrates the open interior of box [x, y, w, h]."""
    bx, by, bw, bh = box
    x_min = bx - clearance
    y_min = by - clearance
    x_max = bx + bw + clearance
    y_max = by + bh + clearance

    if abs(p1[1] - p2[1]) <= EPS:
        # Horizontal segment
        y = p1[1]
        if not (y_min + EPS < y < y_max - EPS):
            return False
        sx0, sx1 = min(p1[0], p2[0]), max(p1[0], p2[0])
        return sx1 > x_min + EPS and sx0 < x_max - EPS
    if abs(p1[0] - p2[0]) <= EPS:
        # Vertical segment
        x = p1[0]
        if not (x_min + EPS < x < x_max - EPS):
            return False
        sy0, sy1 = min(p1[1], p2[1]), max(p1[1], p2[1])
        return sy1 > y_min + EPS and sy0 < y_max - EPS
    raise ValueError(f"segment {p1}->{p2} is not orthogonal")


def validate_route_ir(route: dict[str, Any]) -> dict[str, Any]:
    """Validate a `htr.route-ir.v1` object and verify obstacle non-penetration."""
    errors: list[str] = []
    if not isinstance(route, dict):
        return {"valid": False, "errors": ["route must be a JSON object"]}
    if route.get("schema_version") != ROUTE_IR_SCHEMA:
        errors.append(f"schema_version must be {ROUTE_IR_SCHEMA!r}")
    for req in ("id", "from_id", "to_id", "from_port", "to_port", "status"):
        if not isinstance(route.get(req), str) or not route[req].strip():
            errors.append(f"missing or invalid {req!r}")
    if route.get("from_port") not in VALID_PORTS:
        errors.append(f"invalid from_port {route.get('from_port')!r}")
    if route.get("to_port") not in VALID_PORTS:
        errors.append(f"invalid to_port {route.get('to_port')!r}")
    status = route.get("status")
    if status not in ROUTE_STATUSES:
        errors.append(f"invalid status {status!r}")
    start_m = route.get("start_marker", "none")
    end_m = route.get("end_marker", "arrow")
    if start_m not in VALID_MARKERS or end_m not in VALID_MARKERS:
        errors.append(f"invalid marker pair ({start_m!r}, {end_m!r})")

    obstacles = route.get("obstacles") or []
    if not isinstance(obstacles, list):
        errors.append("obstacles must be a list")
        obstacles = []
    endpoint_ids = {route.get("from_id"), route.get("to_id")}

    directions: list[str] = []
    bends = 0
    length = 0.0
    hits: list[str] = []

    if status == "ROUTED":
        wps = route.get("waypoints")
        if not isinstance(wps, list) or len(wps) < 2:
            errors.append("ROUTED status requires at least 2 waypoints")
        else:
            parsed: list[tuple[float, float]] = []
            for idx, pt in enumerate(wps):
                if not isinstance(pt, (list, tuple)) or len(pt) != 2 or not (_is_num(pt[0]) and _is_num(pt[1])):
                    errors.append(f"waypoints[{idx}] must be [x, y] finite numbers")
                else:
                    parsed.append((float(pt[0]), float(pt[1])))
            if len(parsed) == len(wps):
                for idx in range(len(parsed) - 1):
                    p1, p2 = parsed[idx], parsed[idx + 1]
                    try:
                        d = segment_direction(p1, p2)
                        directions.append(d)
                    except ValueError as exc:
                        errors.append(str(exc))
                        continue
                    length += abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])
                    if len(directions) >= 2 and directions[-1] != directions[-2]:
                        bends += 1
                    for obs in obstacles:
                        if not isinstance(obs, dict):
                            continue
                        oid = obs.get("id")
                        if oid in endpoint_ids:
                            continue
                        fr = obs.get("frame")
                        if isinstance(fr, (list, tuple)) and len(fr) == 4 and all(_is_num(v) for v in fr):
                            if orthogonal_segment_intersects_box(p1, p2, (float(fr[0]), float(fr[1]), float(fr[2]), float(fr[3]))):
                                hits.append(str(oid or "obstacle"))
                if hits:
                    errors.append(f"route penetrates non-endpoint obstacle(s): {sorted(set(hits))}")

    from_port = route.get("from_port")
    to_port = route.get("to_port")
    port_exit_ok = True
    port_entry_ok = True
    if status == "ROUTED" and directions:
        if from_port in PORT_EXIT_DIRECTION:
            port_exit_ok = directions[0] == PORT_EXIT_DIRECTION[from_port]
        if to_port in PORT_ENTRY_DIRECTION:
            port_entry_ok = directions[-1] == PORT_ENTRY_DIRECTION[to_port]
        if route.get("strict_port_normals"):
            if not port_exit_ok:
                errors.append(
                    f"first segment direction {directions[0]!r} violates from_port={from_port!r} outward normal ({PORT_EXIT_DIRECTION[from_port]!r})"
                )
            if not port_entry_ok:
                errors.append(
                    f"terminal segment direction {directions[-1]!r} violates to_port={to_port!r} inward normal ({PORT_ENTRY_DIRECTION[to_port]!r})"
                )

    return {
        "valid": not errors,
        "status": status,
        "segment_count": len(directions),
        "bend_count": bends,
        "manhattan_length": round(length, 4),
        "directions": directions,
        "first_direction": directions[0] if directions else None,
        "terminal_direction": directions[-1] if directions else None,
        "port_normal_exit_ok": port_exit_ok,
        "port_normal_entry_ok": port_entry_ok,
        "port_normal_aligned": bool(port_exit_ok and port_entry_ok),
        "obstacle_hits": sorted(set(hits)),
        "errors": errors,
    }


def bent_preset_matches_port_normals(
    preset: str,
    from_port: str,
    to_port: str,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    min_clearance: float = 16.0,
) -> bool:
    """Return True iff OOXML `bentConnector*` horizontal Z-geometry genuinely matches port normals.

    OOXML default `bentConnector3` exits horizontally and enters horizontally.
    Same-side ports (e.g. `top -> top`), vertical ports (`top <-> bottom`), perpendicular ports
    (`top -> right`), or back-facing horizontal ports (`right -> left` with `end_x <= start_x`)
    MUST NOT use raw `bentConnector3`, otherwise PowerPoint grazes shape borders and points the
    arrowhead sideways into the port.
    """
    if not str(preset or "").startswith("bentConnector"):
        return True
    sx, _sy = float(start[0]), float(start[1])
    ex, _ey = float(end[0]), float(end[1])
    if from_port == "right" and to_port == "left":
        return ex >= sx + min_clearance
    if from_port == "left" and to_port == "right":
        return ex <= sx - min_clearance
    return False


def route_port_normal_orthogonal(
    start: tuple[float, float],
    from_port: str,
    end: tuple[float, float],
    to_port: str,
    *,
    from_frame: tuple[float, float, float, float] | None = None,
    to_frame: tuple[float, float, float, float] | None = None,
    stub: float = 36.0,
    canvas: tuple[float, float] = (1280.0, 720.0),
) -> list[list[float]]:
    """Compute a clean orthogonal waypoint path honoring both `from_port` outward and `to_port` inward normals."""
    if from_port not in VALID_PORTS or to_port not in VALID_PORTS:
        raise ValueError(f"invalid port pair ({from_port!r}, {to_port!r})")

    cw, ch = float(canvas[0]), float(canvas[1])
    margin = 12.0

    def cx(v: float) -> float:
        return round(max(margin, min(cw - margin, float(v))), 2)

    def cy(v: float) -> float:
        return round(max(margin, min(ch - margin, float(v))), 2)

    sx, sy = round(float(start[0]), 2), round(float(start[1]), 2)
    ex, ey = round(float(end[0]), 2), round(float(end[1]), 2)
    st = max(16.0, float(stub))

    frames = [f for f in (from_frame, to_frame) if f is not None]
    if frames:
        min_fx = min(float(f[0]) for f in frames)
        min_fy = min(float(f[1]) for f in frames)
        max_fx = max(float(f[0]) + float(f[2]) for f in frames)
        max_fy = max(float(f[1]) + float(f[3]) for f in frames)
    else:
        min_fx, max_fx = min(sx, ex), max(sx, ex)
        min_fy, max_fy = min(sy, ey), max(sy, ey)

    raw: list[tuple[float, float]]
    if from_port == to_port:
        if from_port == "top":
            by = cy(min(sy, ey, min_fy) - st)
            raw = [(sx, sy), (sx, by), (ex, by), (ex, ey)]
        elif from_port == "bottom":
            by = cy(max(sy, ey, max_fy) + st)
            raw = [(sx, sy), (sx, by), (ex, by), (ex, ey)]
        elif from_port == "left":
            bx = cx(min(sx, ex, min_fx) - st)
            raw = [(sx, sy), (bx, sy), (bx, ey), (ex, ey)]
        else:
            bx = cx(max(sx, ex, max_fx) + st)
            raw = [(sx, sy), (bx, sy), (bx, ey), (ex, ey)]
    elif {from_port, to_port} == {"top", "bottom"}:
        if from_port == "bottom" and ey >= sy + 12.0:
            my = cy((sy + ey) / 2.0)
            raw = [(sx, sy), (sx, my), (ex, my), (ex, ey)]
        elif from_port == "top" and sy >= ey + 12.0:
            my = cy((sy + ey) / 2.0)
            raw = [(sx, sy), (sx, my), (ex, my), (ex, ey)]
        else:
            nsy = PORT_OUTWARD_NORMAL[from_port][1]
            nty = PORT_OUTWARD_NORMAL[to_port][1]
            p1y = cy(sy + nsy * st)
            p4y = cy(ey + nty * st)
            bx = cx(max_fx + st) if max_fx + st <= cw - margin else cx(min_fx - st)
            if from_frame and to_frame:
                f_l, f_r = float(from_frame[0]), float(from_frame[0]) + float(from_frame[2])
                t_l, t_r = float(to_frame[0]), float(to_frame[0]) + float(to_frame[2])
                if f_r + 24.0 <= t_l:
                    bx = cx((f_r + t_l) / 2.0)
                elif t_r + 24.0 <= f_l:
                    bx = cx((t_r + f_l) / 2.0)
            raw = [(sx, sy), (sx, p1y), (bx, p1y), (bx, p4y), (ex, p4y), (ex, ey)]
    elif {from_port, to_port} == {"left", "right"}:
        if from_port == "right" and ex >= sx + 12.0:
            mx = cx((sx + ex) / 2.0)
            raw = [(sx, sy), (mx, sy), (mx, ey), (ex, ey)]
        elif from_port == "left" and sx >= ex + 12.0:
            mx = cx((sx + ex) / 2.0)
            raw = [(sx, sy), (mx, sy), (mx, ey), (ex, ey)]
        else:
            nsx = PORT_OUTWARD_NORMAL[from_port][0]
            ntx = PORT_OUTWARD_NORMAL[to_port][0]
            p1x = cx(sx + nsx * st)
            p4x = cx(ex + ntx * st)
            by = cy(min_fy - st) if min_fy - st >= margin else cy(max_fy + st)
            if from_frame and to_frame:
                f_t, f_b = float(from_frame[1]), float(from_frame[1]) + float(from_frame[3])
                t_t, t_b = float(to_frame[1]), float(to_frame[1]) + float(to_frame[3])
                if f_b + 24.0 <= t_t:
                    by = cy((f_b + t_t) / 2.0)
                elif t_b + 24.0 <= f_t:
                    by = cy((t_b + f_t) / 2.0)
            raw = [(sx, sy), (p1x, sy), (p1x, by), (p4x, by), (p4x, ey), (ex, ey)]
    else:
        nsx, nsy = PORT_OUTWARD_NORMAL[from_port]
        ntx, nty = PORT_OUTWARD_NORMAL[to_port]
        if nsy != 0:
            if (ey - sy) * nsy >= 12.0 and (sx - ex) * ntx >= 12.0:
                raw = [(sx, sy), (sx, ey), (ex, ey)]
            else:
                p1y = cy(sy + nsy * st)
                p_ex = cx(ex + ntx * st)
                if (p_ex - sx) * ntx > 0 and ((ey - p1y) * nsy < 0):
                    p_ex = cx(max_fx + st) if ntx > 0 else cx(min_fx - st)
                raw = [(sx, sy), (sx, p1y), (p_ex, p1y), (p_ex, ey), (ex, ey)]
        else:
            if (ex - sx) * nsx >= 12.0 and (sy - ey) * nty >= 12.0:
                raw = [(sx, sy), (ex, sy), (ex, ey)]
            else:
                p1x = cx(sx + nsx * st)
                p_ey = cy(ey + nty * st)
                raw = [(sx, sy), (p1x, sy), (p1x, p_ey), (ex, p_ey), (ex, ey)]

    compressed = compress_orthogonal_waypoints(raw)
    return [[round(p[0], 2), round(p[1], 2)] for p in compressed]


def _grid_integers(values, size, name):
    if (not isinstance(values, (tuple, list)) or len(values) != size
            or any(type(value) is not int for value in values)):
        raise ValueError(f"{name} must contain {size} integers")
    return tuple(values)


def route_grid_orthogonal(
    *,
    grid_max: tuple[int, int],
    start: tuple[int, int],
    end: tuple[int, int],
    blocked_rects_inclusive: list[tuple[int, int, int, int]] | None = None,
    bend_penalty: int = 2,
    node_cap: int = 50_000,
    from_port: str | None = None,
    to_port: str | None = None,
    port_stub_cells: int = 2,
    port_owners: tuple[int | None, int | None] | None = None,
) -> dict[str, Any]:
    """Minimize length + bend_penalty * bends on a closed integer grid.

    A prescribed port requires its full outward stub (inward on arrival).
    port_owners identifies the two optional node rectangles by obstacle index.
    Only the corresponding normal stub may cross its own node's padding.
    Legacy callers with both nodes in the obstacle list can omit the indices
    for unpadded face midpoints. Pass (None, None) for plain closed obstacles.

    Invalid inputs raise ValueError. INFEASIBLE applies to this discrete
    model only. Exhausting node_cap returns SEARCH_INCOMPLETE.
    """
    gx, gy = _grid_integers(grid_max, 2, "grid_max")
    orig_s = _grid_integers(start, 2, "start")
    orig_e = _grid_integers(end, 2, "end")
    if min(gx, gy) < 0:
        raise ValueError("grid_max must be nonnegative")
    for value, name, minimum in ((bend_penalty, "bend_penalty", 0), (node_cap, "node_cap", 1),
                                 (port_stub_cells, "port_stub_cells", 1)):
        if type(value) is not int or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
    if blocked_rects_inclusive is None:
        blocked_rects_inclusive = []
    if not isinstance(blocked_rects_inclusive, (list, tuple)):
        raise ValueError("blocked_rects_inclusive must be a sequence of rectangles")
    rects = [_grid_integers(r, 4, f"blocked_rects_inclusive[{i}]")
             for i, r in enumerate(blocked_rects_inclusive)]
    if any(l > r or t > b for l, t, r, b in rects):
        raise ValueError("closed obstacle bounds must be ordered")

    def inside(x, y):
        return 0 <= x <= gx and 0 <= y <= gy

    def blocked(x, y):
        return any(l <= x <= r and t <= y <= b for l, t, r, b in rects)

    endpoints = ((orig_s, from_port), (orig_e, to_port))
    for pt, port in endpoints:
        if not inside(*pt):
            raise ValueError("start and end must be on the grid")
        if port is not None and (not isinstance(port, str) or port not in VALID_PORTS):
            raise ValueError(f"invalid port {port!r}")

    def owner_matches(index, point, port, *, padded=False):
        if port is None:
            return False
        x, y = point
        l, t, r, b = rects[index]
        if not (l <= x <= r and t <= y <= b and l < r and t < b):
            return False
        # Grid projection may round a half-cell midpoint down.
        nx, ny = PORT_OUTWARD_NORMAL[port]
        if nx:
            centered = t < y < b and y == (t + b) // 2
            depth, span = (r - x if nx > 0 else x - l), r - l
        else:
            centered = l < x < r and x == (l + r) // 2
            depth, span = (b - y if ny > 0 else y - t), b - t
        return centered and (2 * depth < span if padded else depth == 0)

    if port_owners is None:
        # Compatibility with unlabelled node pairs. A lone box or an ambiguous
        # match cannot establish ownership and is treated as a closed obstacle.
        matches = [[i for i in range(len(rects)) if owner_matches(i, pt, port)]
                   for pt, port in endpoints]
        port_owners = (None, None)
        if len(matches[0]) == len(matches[1]) == 1 and matches[0] != matches[1]:
            port_owners = (matches[0][0], matches[1][0])
    elif not isinstance(port_owners, (list, tuple)) or len(port_owners) != 2:
        raise ValueError("port_owners must contain two indices or nulls")
    for owner, (pt, port) in zip(port_owners, endpoints):
        if owner is not None and (type(owner) is not int or not 0 <= owner < len(rects)
                                  or not owner_matches(owner, pt, port, padded=True)):
            raise ValueError("port owner must identify the node at its port")

    def no_route(reason, expanded=0):
        return {"status": "INFEASIBLE", "stop_reason": reason,
                "expanded_states": expanded, "waypoints": []}

    # Precheck both complete segments in O(obstacles), even if the two
    # outer tips meet. The tips themselves must be free in the search graph.
    tips = []
    for owner, ((x, y), port) in zip(port_owners, endpoints):
        nx, ny = PORT_OUTWARD_NORMAL.get(port, (0, 0))
        u, v = x + nx * port_stub_cells, y + ny * port_stub_cells
        if not inside(u, v):
            return no_route("stub_outside_grid")
        if blocked(u, v) or any(
            i != owner and min(x, u) <= r and max(x, u) >= l and min(y, v) <= b and max(y, v) >= t
            for i, (l, t, r, b) in enumerate(rects)
        ):
            return no_route("stub_blocked" if port else "endpoint_blocked")
        tips.append((u, v))

    if orig_s == orig_e:
        if from_port or to_port:
            return no_route("coincident_ports")
        # Preserve the zero-cost, unported ROUTE-07 distance query.
        return {"status": "ROUTED", "objective": 0, "length": 0, "bends": 0,
                "waypoints": [list(orig_s), list(orig_e)], "expanded_states": 0}

    (sx, sy), (ex, ey) = tips
    # Opposite headings are adjacent pairs, so index ^ 1 reverses direction.
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
    initial = dirs.index(PORT_OUTWARD_NORMAL[from_port]) if from_port else -1
    terminal = dirs.index(PORT_OUTWARD_NORMAL[to_port]) ^ 1 if to_port else -1
    prefix = port_stub_cells if from_port else 0
    suffix = port_stub_cells if to_port else 0

    def remaining(x, y, heading):
        # At the outer goal use the *exact* terminal arc cost before heap
        # insertion. This is equivalent to contracting a virtual sink edge.
        if (x, y) == (ex, ey):
            turn = heading >= 0 and terminal >= 0 and heading != terminal
            return suffix + bend_penalty * turn
        dx, dy = ex - x, ey - y
        if heading < 0:
            turn = dx != 0 and dy != 0
        else:
            a, b = dirs[heading]
            turn = a * dx + b * dy != abs(dx) + abs(dy)
        return abs(dx) + abs(dy) + suffix + bend_penalty * turn

    source = (sx, sy, initial)
    best = {source: prefix}
    parent = {}
    queue = [(prefix + remaining(*source), prefix, prefix, source)]
    expanded = 0
    while queue:
        estimate, cost, length, state = heapq.heappop(queue)
        if cost != best[state]:
            continue
        if expanded >= node_cap:
            return {"status": "SEARCH_INCOMPLETE", "stop_reason": "node_cap",
                    "expanded_states": expanded, "waypoints": []}
        expanded += 1
        x, y, heading = state
        if (x, y) == (ex, ey):
            if terminal >= 0 and heading == (terminal ^ 1):
                continue  # The final step would immediately reverse.
            # Backtrack turns directly in integer coordinates.
            points = [list(orig_e)]
            following = terminal
            while True:
                if following >= 0 and state[2] >= 0 and state[2] != following:
                    points.append([state[0], state[1]])
                if state == source:
                    break
                following = state[2]
                state = parent[state]
            points.append(list(orig_s))
            return {"status": "ROUTED", "objective": estimate, "length": length + suffix,
                    "bends": len(points) - 2, "waypoints": points[::-1], "expanded_states": expanded}

        for direction, (dx, dy) in enumerate(dirs):
            if heading >= 0 and direction == (heading ^ 1):
                continue
            u, v = x + dx, y + dy
            if not inside(u, v) or blocked(u, v):
                continue
            new_cost = cost + 1 + bend_penalty * (heading >= 0 and heading != direction)
            neighbor = (u, v, direction)
            if new_cost < best.get(neighbor, math.inf):
                best[neighbor] = new_cost
                parent[neighbor] = state
                heapq.heappush(queue, (new_cost + remaining(*neighbor), new_cost, length + 1, neighbor))

    return no_route("disconnected", expanded)


def lower_route_to_scene_connector(
    route: dict[str, Any],
    *,
    stroke: str = "primary",
    stroke_width: float = 2.0,
    stroke_dash: str = "solid",
) -> dict[str, Any]:
    """Lower a validated `ROUTED` Route IR object into a `SceneRenderer` connector element."""
    report = validate_route_ir(route)
    if not report["valid"]:
        raise ValueError("cannot lower invalid Route IR: " + "; ".join(report["errors"]))
    if route["status"] != "ROUTED":
        raise ValueError(f"cannot lower non-ROUTED Route IR (status={route['status']!r})")

    wps = [[float(p[0]), float(p[1])] for p in compress_orthogonal_waypoints(route["waypoints"])]
    elem: dict[str, Any] = {
        "id": route["id"],
        "type": "connector",
        "from": route["from_id"],
        "to": route["to_id"],
        "from_port": route["from_port"],
        "to_port": route["to_port"],
        "stroke": stroke,
        "stroke_width": stroke_width,
        "stroke_dash": stroke_dash,
        "start_marker": route.get("start_marker", "none"),
        "end_marker": route.get("end_marker", "arrow"),
    }
    if len(wps) == 2:
        elem["preset"] = "line"
    else:
        elem["preset"] = "orthogonal"
        elem["waypoints"] = wps
    return elem
