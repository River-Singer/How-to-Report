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

    return {
        "valid": not errors,
        "status": status,
        "segment_count": len(directions),
        "bend_count": bends,
        "manhattan_length": round(length, 4),
        "directions": directions,
        "terminal_direction": directions[-1] if directions else None,
        "obstacle_hits": sorted(set(hits)),
        "errors": errors,
    }


def route_grid_orthogonal(
    *,
    grid_max: tuple[int, int],
    start: tuple[int, int],
    end: tuple[int, int],
    blocked_rects_inclusive: list[tuple[int, int, int, int]] | None = None,
    bend_penalty: int = 2,
    node_cap: int = 50_000,
) -> dict[str, Any]:
    """Direction-aware bounded A* over integer orthogonal grid (matches ROUTE-01..10 oracle contract).

    Returns explicit status `ROUTED`, `INFEASIBLE`, or `SEARCH_INCOMPLETE` (when `node_cap` is hit).
    """
    gx, gy = int(grid_max[0]), int(grid_max[1])
    sx, sy = int(start[0]), int(start[1])
    ex, ey = int(end[0]), int(end[1])
    rects = [tuple(int(v) for v in r) for r in (blocked_rects_inclusive or [])]

    def is_blocked(x: int, y: int) -> bool:
        if x < 0 or y < 0 or x > gx or y > gy:
            return True
        if (x, y) == (sx, sy) or (x, y) == (ex, ey):
            return False
        for x0, y0, x1, y1 in rects:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return True
        return False

    if (sx, sy) == (ex, ey):
        return {
            "status": "ROUTED",
            "objective": 0,
            "length": 0,
            "bends": 0,
            "waypoints": [[sx, sy], [ex, ey]],
            "expanded_states": 0,
        }

    # State: (x, y, dir_idx) where dir_idx in {0:E, 1:W, 2:S, 3:N, -1:start}
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def heuristic(x: int, y: int, d_idx: int) -> int:
        manh = abs(ex - x) + abs(ey - y)
        if manh == 0:
            return 0
        # Admissible bend lower bound: if not aligned with goal on current direction, at least 1 bend needed
        if d_idx == -1:
            return manh + (bend_penalty if (x != ex and y != ey) else 0)
        dx, dy = dirs[d_idx]
        aligned = (
            (dx > 0 and ex > x and ey == y)
            or (dx < 0 and ex < x and ey == y)
            or (dy > 0 and ey > y and ex == x)
            or (dy < 0 and ey < y and ex == x)
        )
        return manh + (0 if aligned else bend_penalty)

    pq: list[tuple[int, int, int, int, int, int]] = []
    # (f, g, length, bends, x, y, d_idx) -> pack cleanly
    start_state = (sx, sy, -1)
    best_g: dict[tuple[int, int, int], int] = {start_state: 0}
    parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {start_state: None}
    heapq.heappush(pq, (heuristic(sx, sy, -1), 0, 0, 0, sx, sy, -1))

    expanded = 0
    while pq:
        if expanded >= node_cap:
            return {
                "status": "SEARCH_INCOMPLETE",
                "stop_reason": "node_cap",
                "expanded_states": expanded,
                "waypoints": [],
            }
        _f, g, length, bends, x, y, d_idx = heapq.heappop(pq)
        state = (x, y, d_idx)
        if g > best_g.get(state, 10**18):
            continue
        expanded += 1
        if (x, y) == (ex, ey):
            raw_pts: list[tuple[float, float]] = []
            cur: tuple[int, int, int] | None = state
            while cur is not None:
                raw_pts.append((float(cur[0]), float(cur[1])))
                cur = parent[cur]
            raw_pts.reverse()
            wps = compress_orthogonal_waypoints(raw_pts)
            return {
                "status": "ROUTED",
                "objective": g,
                "length": length,
                "bends": bends,
                "waypoints": [[int(p[0]), int(p[1])] for p in wps],
                "expanded_states": expanded,
            }

        for nd, (dx, dy) in enumerate(dirs):
            nx, ny = x + dx, y + dy
            if is_blocked(nx, ny):
                continue
            add_bend = 1 if (d_idx != -1 and nd != d_idx) else 0
            ng = g + 1 + (bend_penalty if add_bend else 0)
            nstate = (nx, ny, nd)
            if ng < best_g.get(nstate, 10**18):
                best_g[nstate] = ng
                parent[nstate] = state
                nf = ng + heuristic(nx, ny, nd)
                heapq.heappush(pq, (nf, ng, length + 1, bends + add_bend, nx, ny, nd))

    return {
        "status": "INFEASIBLE",
        "expanded_states": expanded,
        "waypoints": [],
    }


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
