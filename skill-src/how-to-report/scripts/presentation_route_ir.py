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
) -> dict[str, Any]:
    """Direction-aware bounded A* over integer orthogonal grid (matches ROUTE-01..10 oracle contract).

    Returns explicit status `ROUTED`, `INFEASIBLE`, or `SEARCH_INCOMPLETE` (when `node_cap` is hit).
    When `from_port` and/or `to_port` are supplied, enforces outward/inward perpendicular port stubs
    (`port_stub_cells` grid steps) so routed connectors never scrape along source/target box borders
    and arrowheads always enter perpendicularly into the target port.
    """
    gx, gy = int(grid_max[0]), int(grid_max[1])
    orig_s = (int(start[0]), int(start[1]))
    orig_e = (int(end[0]), int(end[1]))
    rects = [tuple(int(v) for v in r) for r in (blocked_rects_inclusive or [])]
    stub_n = max(1, int(port_stub_cells))

    # Optional perpendicular port-normal exit/entry stubs
    dir_index_map = {"E": 0, "W": 1, "S": 2, "N": 3}
    init_dir_idx = -1
    req_end_dir_idx: int | None = None

    def _step_stub(pt: tuple[int, int], port: str) -> tuple[int, int]:
        nx_d, ny_d = PORT_OUTWARD_NORMAL[port]
        cand = (pt[0] + nx_d * stub_n, pt[1] + ny_d * stub_n)
        if 0 <= cand[0] <= gx and 0 <= cand[1] <= gy:
            return cand
        # Fall back to 1-cell stub if 2-cell stub hits canvas border
        cand1 = (pt[0] + nx_d, pt[1] + ny_d)
        if 0 <= cand1[0] <= gx and 0 <= cand1[1] <= gy:
            return cand1
        return pt

    sx, sy = orig_s
    ex, ey = orig_e
    if from_port in PORT_OUTWARD_NORMAL:
        sx, sy = _step_stub(orig_s, from_port)
        init_dir_idx = dir_index_map[PORT_EXIT_DIRECTION[from_port]]
    if to_port in PORT_OUTWARD_NORMAL:
        ex, ey = _step_stub(orig_e, to_port)
        req_end_dir_idx = dir_index_map[PORT_ENTRY_DIRECTION[to_port]]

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
        raw_pts: list[tuple[float, float]] = [(float(orig_s[0]), float(orig_s[1]))]
        if (sx, sy) != orig_s:
            raw_pts.append((float(sx), float(sy)))
        if orig_e != (sx, sy):
            raw_pts.append((float(orig_e[0]), float(orig_e[1])))
        if len(raw_pts) == 1:
            raw_pts.append(raw_pts[0])
            wps = raw_pts
        else:
            wps = compress_orthogonal_waypoints(raw_pts)
        bends_0 = max(0, len(wps) - 2)
        length_0 = int(sum(abs(wps[i + 1][0] - wps[i][0]) + abs(wps[i + 1][1] - wps[i][1]) for i in range(len(wps) - 1)))
        return {
            "status": "ROUTED",
            "objective": length_0 + bends_0 * bend_penalty,
            "length": length_0,
            "bends": bends_0,
            "waypoints": [[int(p[0]), int(p[1])] for p in wps],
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

    pq: list[tuple[int, int, int, int, int, int, int]] = []
    start_state = (sx, sy, init_dir_idx)
    best_g: dict[tuple[int, int, int], int] = {start_state: 0}
    parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {start_state: None}
    heapq.heappush(pq, (heuristic(sx, sy, init_dir_idx), 0, 0, 0, sx, sy, init_dir_idx))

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
            raw_pts = []
            cur: tuple[int, int, int] | None = state
            while cur is not None:
                raw_pts.append((float(cur[0]), float(cur[1])))
                cur = parent[cur]
            raw_pts.reverse()
            if orig_s != (sx, sy):
                raw_pts.insert(0, (float(orig_s[0]), float(orig_s[1])))
            if orig_e != (ex, ey):
                raw_pts.append((float(orig_e[0]), float(orig_e[1])))
            wps = compress_orthogonal_waypoints(raw_pts)
            tot_len = int(sum(abs(wps[i + 1][0] - wps[i][0]) + abs(wps[i + 1][1] - wps[i][1]) for i in range(len(wps) - 1)))
            tot_bends = max(0, len(wps) - 2)
            tot_obj = tot_len + tot_bends * bend_penalty
            return {
                "status": "ROUTED",
                "objective": tot_obj if (from_port or to_port) else g,
                "length": tot_len if (from_port or to_port) else length,
                "bends": tot_bends if (from_port or to_port) else bends,
                "waypoints": [[int(p[0]), int(p[1])] for p in wps],
                "expanded_states": expanded,
            }

        for nd, (dx, dy) in enumerate(dirs):
            # Disallow immediate 180-deg U-turn back into the source port stub
            if d_idx != -1 and dirs[d_idx][0] == -dx and dirs[d_idx][1] == -dy:
                continue
            nx, ny = x + dx, y + dy
            if is_blocked(nx, ny):
                continue
            add_bend = 1 if (d_idx != -1 and nd != d_idx) else 0
            # Add gentle terminal alignment cost when reaching e_stub from the opposite of entry dir
            extra = 0
            if req_end_dir_idx is not None and (nx, ny) == (ex, ey):
                if dirs[nd][0] == -dirs[req_end_dir_idx][0] and dirs[nd][1] == -dirs[req_end_dir_idx][1]:
                    continue
            ng = g + 1 + (bend_penalty if add_bend else 0) + extra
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
