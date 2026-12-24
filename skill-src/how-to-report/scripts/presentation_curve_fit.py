"""Pure-Python stdlib mathematical curve-fitting & sub-pixel vectorization engine.

Provides zero-dependency geometry algorithms for PowerPoint native DrawingML
(`<a:lnTo>` + `<a:cubicBezTo>`):
1. Sub-pixel Marching Squares iso-contour extraction (`extract_subpixel_isocontours`)
   with asymptotic-decider saddle disambiguation.
2. Non-shrinking Taubin lambda|mu curve fairing (`taubin_smooth`) preserving
   enclosed area and thin calligraphic strokes without Laplacian shrinkage.
3. Multi-scale arc-length curvature corner detection (`detect_corners_multiscale`)
   immune to 1-2px raster/JPEG staircase jitter.
4. Exact collinear straight-line collapsing + Philip Schneider (1990) least-squares
   Cubic Bezier fitting with Newton-Raphson reparameterization and G1-continuous
   recursive splitting (`fit_cubic_bezier_path`).
5. Exact closed-contour containment hierarchy (`build_contour_nesting_tree`) for
   PowerPoint hole-to-overlay decomposition without SVG `evenodd`.
6. Pure-Python Zhang-Suen morphological thinning (`thin_binary_grid`) + skeleton
   graph open-curve decomposition (`decompose_skeleton_strokes`) for transparent
   `<a:noFill/>` line-art curve collections.
7. Variable-width calligraphic tapered ribbons (`build_tapered_ribbon_path`) and
   analytical parametric curve sampling (`fit_parametric_curve`).
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

Point = tuple[float, float]


def _dist(a: Point, b: Point) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _add(a: Point, b: Point) -> Point:
    return (a[0] + b[0], a[1] + b[1])


def _scale(v: Point, s: float) -> Point:
    return (v[0] * s, v[1] * s)


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _unit(v: Point) -> Point:
    n = math.hypot(v[0], v[1])
    if n <= 1e-12:
        return (0.0, 0.0)
    return (v[0] / n, v[1] / n)


def _fmt(v: float) -> str:
    r = round(float(v), 2)
    if r == 0.0:
        return "0"
    return f"{r:.2f}".rstrip("0").rstrip(".")


def deduplicate_points(
    points: Sequence[Point],
    *,
    closed: bool = True,
    min_step: float = 0.25,
) -> list[Point]:
    """Remove near-duplicate consecutive points while preserving curve topology."""
    if not points:
        return []
    out: list[Point] = [(float(points[0][0]), float(points[0][1]))]
    for p in points[1:]:
        pt = (float(p[0]), float(p[1]))
        if _dist(out[-1], pt) >= min_step:
            out.append(pt)
    if closed and len(out) > 1 and _dist(out[0], out[-1]) < min_step:
        out.pop()
    return out


def resample_polyline(
    points: Sequence[Point],
    *,
    step: float = 1.0,
    closed: bool = True,
) -> list[Point]:
    """Resample an open or closed polyline to approximately uniform arc-length spacing."""
    pts = deduplicate_points(points, closed=closed, min_step=1e-4)
    n = len(pts)
    if n < 2 or step <= 1e-6:
        return pts
    seg_count = n if closed else n - 1
    cum = [0.0]
    for i in range(seg_count):
        cum.append(cum[-1] + _dist(pts[i], pts[(i + 1) % n]))
    total = cum[-1]
    if total <= step * 1.5:
        return pts
    m = max(3 if closed else 2, int(round(total / step)))
    actual_step = total / m
    out: list[Point] = []
    seg_idx = 0
    count = m if closed else m + 1
    for k in range(count):
        target = min(total, k * actual_step)
        while seg_idx < seg_count - 1 and cum[seg_idx + 1] < target:
            seg_idx += 1
        s0, s1 = cum[seg_idx], cum[seg_idx + 1]
        p0 = pts[seg_idx]
        p1 = pts[(seg_idx + 1) % n]
        t = 0.0 if (s1 - s0) <= 1e-12 else (target - s0) / (s1 - s0)
        out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
    return out


def taubin_smooth(
    points: Sequence[Point],
    *,
    closed: bool = True,
    lambd: float = 0.33,
    mu: float = -0.34,
    iters: int = 4,
    pinned: set[int] | None = None,
) -> list[Point]:
    """Non-shrinking Taubin lambda|mu fairing (removes raster/JPEG staircase without inward shrinkage).

    Uses inverse-chord-length Laplacian weights so uneven sample spacing does not
    cause tangential vertex drift.
    """
    pts = [(float(p[0]), float(p[1])) for p in points]
    n = len(pts)
    if n < (3 if closed else 3) or iters <= 0:
        return pts
    pin = set(pinned or ())
    if not closed:
        pin.add(0)
        pin.add(n - 1)

    def _step(cur: list[Point], weight: float) -> list[Point]:
        nxt = list(cur)
        for i in range(n):
            if i in pin:
                continue
            p_prev = cur[(i - 1) % n]
            p_curr = cur[i]
            p_next = cur[(i + 1) % n]
            d1 = _dist(p_prev, p_curr)
            d2 = _dist(p_curr, p_next)
            denom = d1 + d2
            if denom <= 1e-12:
                continue
            # Inverse chord weighting keeps vertices evenly anchored in arc length
            w_prev = d2 / denom
            w_next = d1 / denom
            lx = (w_prev * p_prev[0] + w_next * p_next[0]) - p_curr[0]
            ly = (w_prev * p_prev[1] + w_next * p_next[1]) - p_curr[1]
            nxt[i] = (p_curr[0] + weight * lx, p_curr[1] + weight * ly)
        return nxt

    for _ in range(iters):
        pts = _step(pts, lambd)
        pts = _step(pts, mu)
    return pts


def _cumulative_arclen(pts: Sequence[Point], closed: bool) -> list[float]:
    n = len(pts)
    s = [0.0] * (n + (1 if closed else 0))
    for i in range(1, n):
        s[i] = s[i - 1] + _dist(pts[i - 1], pts[i])
    if closed and n >= 2:
        s[n] = s[n - 1] + _dist(pts[-1], pts[0])
    return s


def _point_at_arclen(pts: Sequence[Point], cum: Sequence[float], target_s: float, closed: bool) -> Point:
    n = len(pts)
    total = cum[-1]
    if total <= 1e-12:
        return pts[0]
    if closed:
        target_s = target_s % total
    else:
        target_s = max(0.0, min(total, target_s))
    # Binary search
    lo, hi = 0, (n if closed else n - 1)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if cum[mid] <= target_s:
            lo = mid
        else:
            hi = mid
    s0, s1 = cum[lo], cum[lo + 1] if (lo + 1) < len(cum) else cum[lo]
    p0 = pts[lo % n]
    p1 = pts[(lo + 1) % n]
    t = 0.0 if (s1 - s0) <= 1e-12 else (target_s - s0) / (s1 - s0)
    return (p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1]))


def detect_corners_multiscale(
    points: Sequence[Point],
    *,
    closed: bool = True,
    angle_deg: float = 38.0,
    scales: tuple[float, ...] = (4.5, 9.0),
    min_corner_sep: float = 4.0,
) -> list[int]:
    """Detect true geometric corners using multi-scale arc-length chords + non-maximum suppression.

    A vertex is promoted to a corner only when it exhibits sharp turning across ALL
    effective physical scales (filtering out 1-2px JPEG/raster staircase bumps while
    preserving genuine wingtips, needle hair tips, and polygonal creases).
    """
    n = len(points)
    if n < 4:
        return [0, n - 1] if (not closed and n >= 2) else ([] if n == 0 else [0])
    cum = _cumulative_arclen(points, closed)
    total = cum[-1]
    if total <= 1e-6:
        return [0] if closed else [0, n - 1]

    # Adapt scales gracefully for tiny glyphs/details so small strokes never lose corners
    eff_scales = []
    max_s = total / 6.0 if closed else total / 3.0
    for sc in scales:
        v = min(sc, max_s)
        if v >= 1.2:
            eff_scales.append(v)
    if not eff_scales:
        eff_scales = [max(0.8, max_s)]

    scores = [0.0] * n
    start_i = 0 if closed else 1
    end_i = n if closed else n - 1
    for i in range(start_i, end_i):
        si = cum[i]
        pi = points[i]
        turn_min = 180.0
        for sc in eff_scales:
            if not closed and (si < sc * 0.5 or (total - si) < sc * 0.5):
                # Near open endpoints, shorten chord symmetrically
                eff = min(sc, si, total - si)
                if eff < 0.6:
                    turn_min = 0.0
                    break
            else:
                eff = sc
            p_back = _point_at_arclen(points, cum, si - eff, closed)
            p_fwd = _point_at_arclen(points, cum, si + eff, closed)
            u_in = _unit(_sub(pi, p_back))
            u_out = _unit(_sub(p_fwd, pi))
            if u_in == (0.0, 0.0) or u_out == (0.0, 0.0):
                turn_min = 0.0
                break
            c = max(-1.0, min(1.0, _dot(u_in, u_out)))
            deg = math.degrees(math.acos(c))
            if deg < turn_min:
                turn_min = deg
        scores[i] = turn_min

    # Local non-maximum suppression over arc-length window
    nms_radius = min(min_corner_sep, max(1.2, eff_scales[0] * 0.85))
    corners: list[int] = []
    for i in range(start_i, end_i):
        sc_i = scores[i]
        if sc_i < angle_deg:
            continue
        si = cum[i]
        is_peak = True
        # Walk neighbors within nms_radius
        for step_dir in (-1, 1):
            j = (i + step_dir) % n if closed else i + step_dir
            steps = 0
            while steps < n // 2:
                if not closed and not (0 <= j < n):
                    break
                if closed:
                    ds = abs(cum[j] - si)
                    ds = min(ds, total - ds)
                else:
                    ds = abs(cum[j] - si)
                if ds > nms_radius:
                    break
                if scores[j] > sc_i or (scores[j] == sc_i and j < i):
                    is_peak = False
                    break
                j = (j + step_dir) % n if closed else j + step_dir
                steps += 1
            if not is_peak:
                break
        if is_peak:
            corners.append(i)

    if not closed:
        out = [0] + [c for c in corners if 0 < c < n - 1] + [n - 1]
        return out
    return corners


# ---------------------------------------------------------------------------
# Philip Schneider (1990) Least-Squares Cubic Bezier Curve Fitting
# ---------------------------------------------------------------------------

def _eval_bezier(q: tuple[Point, Point, Point, Point], t: float) -> Point:
    mt = 1.0 - t
    b0 = mt * mt * mt
    b1 = 3.0 * mt * mt * t
    b2 = 3.0 * mt * t * t
    b3 = t * t * t
    return (
        b0 * q[0][0] + b1 * q[1][0] + b2 * q[2][0] + b3 * q[3][0],
        b0 * q[0][1] + b1 * q[1][1] + b2 * q[2][1] + b3 * q[3][1],
    )


def _eval_bezier_d1(q: tuple[Point, Point, Point, Point], t: float) -> Point:
    mt = 1.0 - t
    c0 = 3.0 * mt * mt
    c1 = 6.0 * mt * t
    c2 = 3.0 * t * t
    return (
        c0 * (q[1][0] - q[0][0]) + c1 * (q[2][0] - q[1][0]) + c2 * (q[3][0] - q[2][0]),
        c0 * (q[1][1] - q[0][1]) + c1 * (q[2][1] - q[1][1]) + c2 * (q[3][1] - q[2][1]),
    )


def _eval_bezier_d2(q: tuple[Point, Point, Point, Point], t: float) -> Point:
    mt = 1.0 - t
    return (
        6.0 * mt * (q[2][0] - 2.0 * q[1][0] + q[0][0]) + 6.0 * t * (q[3][0] - 2.0 * q[2][0] + q[1][0]),
        6.0 * mt * (q[2][1] - 2.0 * q[1][1] + q[0][1]) + 6.0 * t * (q[3][1] - 2.0 * q[2][1] + q[1][1]),
    )


def _chord_length_params(pts: Sequence[Point]) -> list[float]:
    u = [0.0]
    for i in range(1, len(pts)):
        u.append(u[-1] + _dist(pts[i - 1], pts[i]))
    total = u[-1]
    if total <= 1e-12:
        return [i / max(1, len(pts) - 1) for i in range(len(pts))]
    return [v / total for v in u]


def _generate_bezier(
    pts: Sequence[Point],
    u: Sequence[float],
    t_hat1: Point,
    t_hat2: Point,
) -> tuple[Point, Point, Point, Point]:
    p0 = pts[0]
    p3 = pts[-1]
    c00 = c01 = c11 = 0.0
    x0 = x1 = 0.0

    for pt, t in zip(pts, u):
        mt = 1.0 - t
        b0 = mt * mt * mt
        b1 = 3.0 * mt * mt * t
        b2 = 3.0 * mt * t * t
        b3 = t * t * t
        a0x, a0y = t_hat1[0] * b1, t_hat1[1] * b1
        a1x, a1y = t_hat2[0] * b2, t_hat2[1] * b2
        c00 += a0x * a0x + a0y * a0y
        c01 += a0x * a1x + a0y * a1y
        c11 += a1x * a1x + a1y * a1y

        # Residual from endpoints
        rx = pt[0] - ((b0 + b1) * p0[0] + (b2 + b3) * p3[0])
        ry = pt[1] - ((b0 + b1) * p0[1] + (b2 + b3) * p3[1])
        x0 += a0x * rx + a0y * ry
        x1 += a1x * rx + a1y * ry

    det = c00 * c11 - c01 * c01
    alpha_l = (x0 * c11 - x1 * c01) / det if abs(det) > 1e-10 else 0.0
    alpha_r = (c00 * x1 - c01 * x0) / det if abs(det) > 1e-10 else 0.0

    seg_len = _dist(p0, p3)
    arc_len = sum(_dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    eps = 1e-6 * max(1.0, seg_len)
    # Tight overshoot cap prevents spiky handles on gently curved or nearly-straight segments
    is_looping = arc_len > seg_len * 1.35
    max_alpha = (arc_len * 0.65) if is_looping else (seg_len * 0.62)
    if alpha_l < eps or alpha_r < eps or alpha_l > max_alpha or alpha_r > max_alpha:
        # Wu/Schneider safe heuristic bounded by chord/3
        safe_a = min(max_alpha, max(seg_len / 3.0, 1e-4))
        alpha_l = alpha_r = safe_a

    p1 = (p0[0] + t_hat1[0] * alpha_l, p0[1] + t_hat1[1] * alpha_l)
    p2 = (p3[0] + t_hat2[0] * alpha_r, p3[1] + t_hat2[1] * alpha_r)

    # Bounding-box overshoot guard: control points must never shoot wildly outside the point chain
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = max(2.0, 0.25 * max(max(xs) - min(xs), max(ys) - min(ys)))
    if not (
        min(xs) - pad <= p1[0] <= max(xs) + pad
        and min(ys) - pad <= p1[1] <= max(ys) + pad
        and min(xs) - pad <= p2[0] <= max(xs) + pad
        and min(ys) - pad <= p2[1] <= max(ys) + pad
    ):
        safe_a = seg_len / 3.0
        chord_u = _unit(_sub(p3, p0))
        p1 = (p0[0] + chord_u[0] * safe_a, p0[1] + chord_u[1] * safe_a)
        p2 = (p3[0] - chord_u[0] * safe_a, p3[1] - chord_u[1] * safe_a)
    return (p0, p1, p2, p3)


def _reparameterize(pts: Sequence[Point], u: Sequence[float], bez: tuple[Point, Point, Point, Point]) -> list[float]:
    u_prime = [0.0] * len(u)
    u_prime[-1] = 1.0
    for i in range(1, len(u) - 1):
        t = u[i]
        q_t = _eval_bezier(bez, t)
        d1 = _eval_bezier_d1(bez, t)
        d2 = _eval_bezier_d2(bez, t)
        dx = q_t[0] - pts[i][0]
        dy = q_t[1] - pts[i][1]
        num = dx * d1[0] + dy * d1[1]
        den = d1[0] * d1[0] + d1[1] * d1[1] + dx * d2[0] + dy * d2[1]
        if abs(den) > 1e-10:
            t_new = t - num / den
            u_prime[i] = max(0.0, min(1.0, t_new))
        else:
            u_prime[i] = t
    return u_prime


def _max_fit_error(pts: Sequence[Point], bez: tuple[Point, Point, Point, Point], u: Sequence[float]) -> tuple[float, int]:
    max_sq = 0.0
    split_i = len(pts) // 2
    for i in range(1, len(pts) - 1):
        p = _eval_bezier(bez, u[i])
        dx = p[0] - pts[i][0]
        dy = p[1] - pts[i][1]
        sq = dx * dx + dy * dy
        if sq >= max_sq:
            max_sq = sq
            split_i = i
    return max_sq, split_i


def _is_collinear_chain(pts: Sequence[Point], line_tol: float) -> bool:
    """True when every point lies within `line_tol` of chord p0->p_end with monotonic projection."""
    if len(pts) <= 2:
        return True
    p0, p1 = pts[0], pts[-1]
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(vx, vy)
    if L <= 1e-9:
        return all(_dist(p0, p) <= line_tol for p in pts[1:-1])
    ux, uy = vx / L, vy / L
    prev_proj = 0.0
    for p in pts[1:-1]:
        rx, ry = p[0] - p0[0], p[1] - p0[1]
        perp = abs(rx * uy - ry * ux)
        if perp > line_tol:
            return False
        proj = rx * ux + ry * uy
        if proj < prev_proj - line_tol * 2.0 or proj < -line_tol or proj > L + line_tol:
            return False
        prev_proj = max(prev_proj, proj)
    return True


def _left_tangent(pts: Sequence[Point], span_px: float = 6.0) -> Point:
    """Noise-resistant forward endpoint tangent via distance-weighted chord averaging."""
    p0 = pts[0]
    chord = _sub(pts[-1], p0)
    arc = sum(_dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    eff_span = min(span_px, max(1.5, arc * 0.25))
    sx = sy = 0.0
    cum = 0.0
    for i in range(1, len(pts)):
        cum += _dist(pts[i - 1], pts[i])
        dx, dy = pts[i][0] - p0[0], pts[i][1] - p0[1]
        d = math.hypot(dx, dy)
        if d > 1e-6:
            w = 1.0 / (1.0 + cum)
            sx += (dx / d) * w
            sy += (dy / d) * w
        if cum >= eff_span:
            break
    t = _unit((sx, sy))
    if t == (0.0, 0.0):
        t = _unit(_sub(pts[1], p0))
    # Prevent tangent pointing backward on gentle non-looping arcs
    if arc < _dist(p0, pts[-1]) * 1.25 and _dot(t, chord) < 0.0:
        t = _unit(chord)
    return t


def _right_tangent(pts: Sequence[Point], span_px: float = 6.0) -> Point:
    """Noise-resistant backward endpoint tangent via distance-weighted chord averaging."""
    pe = pts[-1]
    chord = _sub(pts[0], pe)
    arc = sum(_dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    eff_span = min(span_px, max(1.5, arc * 0.25))
    sx = sy = 0.0
    cum = 0.0
    for i in range(len(pts) - 2, -1, -1):
        cum += _dist(pts[i + 1], pts[i])
        dx, dy = pts[i][0] - pe[0], pts[i][1] - pe[1]
        d = math.hypot(dx, dy)
        if d > 1e-6:
            w = 1.0 / (1.0 + cum)
            sx += (dx / d) * w
            sy += (dy / d) * w
        if cum >= eff_span:
            break
    t = _unit((sx, sy))
    if t == (0.0, 0.0):
        t = _unit(_sub(pts[-2], pe))
    if arc < _dist(pts[0], pe) * 1.25 and _dot(t, chord) < 0.0:
        t = _unit(chord)
    return t


def _center_tangent(pts: Sequence[Point], idx: int) -> Point:
    v1 = _sub(pts[idx - 1], pts[idx])
    v2 = _sub(pts[idx], pts[idx + 1])
    tx = 0.5 * (v1[0] + v2[0])
    ty = 0.5 * (v1[1] + v2[1])
    u = _unit((tx, ty))
    if u == (0.0, 0.0):
        return _unit(_sub(pts[idx - 1], pts[idx + 1]))
    return u


def _fit_cubic_recursive(
    pts: Sequence[Point],
    t_hat1: Point,
    t_hat2: Point,
    error_tol: float,
    line_tol: float,
    depth: int = 0,
) -> list[tuple]:
    """Fit straight line or G1-continuous Cubic Bezier chain to an open smooth sub-chain."""
    n = len(pts)
    if n < 2:
        return []
    if n == 2 or _is_collinear_chain(pts, line_tol):
        return [("L", pts[-1])]
    if depth >= 14:
        return [("L", pts[-1])]

    err_sq_tol = error_tol * error_tol
    iter_sq_tol = err_sq_tol * 16.0
    u = _chord_length_params(pts)
    bez = _generate_bezier(pts, u, t_hat1, t_hat2)
    max_sq, split_i = _max_fit_error(pts, bez, u)

    if max_sq <= err_sq_tol:
        return [("C", bez[1], bez[2], bez[3])]

    if max_sq < iter_sq_tol:
        for _ in range(4):
            u_next = _reparameterize(pts, u, bez)
            bez_next = _generate_bezier(pts, u_next, t_hat1, t_hat2)
            sq_next, sp_next = _max_fit_error(pts, bez_next, u_next)
            if sq_next < max_sq:
                u, bez, max_sq, split_i = u_next, bez_next, sq_next, sp_next
            if max_sq <= err_sq_tol:
                return [("C", bez[1], bez[2], bez[3])]

    # Guard split index strictly inside (0, n-1)
    split_i = max(1, min(n - 2, split_i))
    t_c = _center_tangent(pts, split_i)
    left_segs = _fit_cubic_recursive(pts[: split_i + 1], t_hat1, t_c, error_tol, line_tol, depth + 1)
    right_segs = _fit_cubic_recursive(pts[split_i:], (-t_c[0], -t_c[1]), t_hat2, error_tol, line_tol, depth + 1)
    return left_segs + right_segs


def segments_to_svg_d(start: Point, segments: Sequence[tuple], *, closed: bool = True) -> str:
    """Serialize `(start, [('L', p) | ('C', c1, c2, p), ...])` to compact SVG path `d`."""
    parts = [f"M {_fmt(start[0])} {_fmt(start[1])}"]
    for seg in segments:
        if seg[0] == "L":
            p = seg[1]
            parts.append(f"L {_fmt(p[0])} {_fmt(p[1])}")
        elif seg[0] == "C":
            c1, c2, p = seg[1], seg[2], seg[3]
            parts.append(
                f"C {_fmt(c1[0])} {_fmt(c1[1])} {_fmt(c2[0])} {_fmt(c2[1])} {_fmt(p[0])} {_fmt(p[1])}"
            )
    if closed:
        parts.append("Z")
    return " ".join(parts)


def fit_cubic_bezier_path(
    points: Sequence[Point],
    *,
    closed: bool = True,
    error_tol: float = 0.75,
    line_tol: float = 0.45,
    corner_angle_deg: float = 38.0,
    corner_scales: tuple[float, ...] = (4.5, 9.0),
    taubin_iters: int = 4,
    resample_step: float = 0.0,
) -> dict:
    """Full mathematical curve-fitting pipeline:
    dedup -> optional uniform resample -> multi-scale corner detection ->
    corner-pinned Taubin non-shrinking fairing -> collinear line collapsing +
    Philip Schneider least-squares Cubic Bezier fitting.

    Returns dict with: `start`, `segments`, `d`, `closed`, `corners`,
    `line_count`, `cubic_count`, `hull` (sampled polygon for fast DAG containment).
    """
    pts = deduplicate_points(points, closed=closed, min_step=0.20)
    if len(pts) < (3 if closed else 2):
        raise ValueError(f"fit_cubic_bezier_path requires >= {3 if closed else 2} distinct points")
    if resample_step > 0.0:
        pts = resample_polyline(pts, step=resample_step, closed=closed)

    corners = detect_corners_multiscale(
        pts,
        closed=closed,
        angle_deg=corner_angle_deg,
        scales=corner_scales,
        min_corner_sep=max(2.5, corner_scales[0] * 0.8),
    )

    if taubin_iters > 0 and len(pts) >= 5:
        pts = taubin_smooth(
            pts,
            closed=closed,
            lambd=0.33,
            mu=-0.34,
            iters=taubin_iters,
            pinned=set(corners),
        )

    n = len(pts)
    all_segs: list[tuple] = []
    if closed:
        if not corners:
            # Smooth closed loop (e.g. ellipse/circle/smooth radome): split at 2 opposite points with continuous G1 tangents
            half = n // 2
            c_list = [0, half]
            chains = [pts[0 : half + 1], pts[half:] + [pts[0]]]
            for idx_ch, ch in enumerate(chains):
                # Compute smooth wrap-around tangents at split nodes 0 and half
                s_idx = c_list[idx_ch]
                e_idx = c_list[(idx_ch + 1) % 2]
                t1 = _unit(_sub(pts[(s_idx + 1) % n], pts[(s_idx - 1) % n]))
                t2 = _unit(_sub(pts[(e_idx - 1) % n], pts[(e_idx + 1) % n]))
                all_segs.extend(_fit_cubic_recursive(ch, t1, t2, error_tol, line_tol))
            start_pt = pts[0]
        else:
            start_pt = pts[corners[0]]
            for k in range(len(corners)):
                a = corners[k]
                b = corners[(k + 1) % len(corners)]
                if b > a:
                    ch = pts[a : b + 1]
                else:
                    ch = pts[a:] + pts[: b + 1]
                if len(ch) < 2:
                    continue
                t1 = _left_tangent(ch)
                t2 = _right_tangent(ch)
                all_segs.extend(_fit_cubic_recursive(ch, t1, t2, error_tol, line_tol))
    else:
        start_pt = pts[0]
        if len(corners) < 2:
            corners = [0, n - 1]
        for k in range(len(corners) - 1):
            a, b = corners[k], corners[k + 1]
            ch = pts[a : b + 1]
            if len(ch) < 2:
                continue
            t1 = _left_tangent(ch)
            t2 = _right_tangent(ch)
            all_segs.extend(_fit_cubic_recursive(ch, t1, t2, error_tol, line_tol))

    line_cnt = sum(1 for s in all_segs if s[0] == "L")
    cubic_cnt = sum(1 for s in all_segs if s[0] == "C")
    d_str = segments_to_svg_d(start_pt, all_segs, closed=closed)

    # Compact sampled hull for downstream DAG containment queries
    hull: list[Point] = [start_pt]
    cur = start_pt
    for seg in all_segs:
        if seg[0] == "L":
            hull.append(seg[1])
            cur = seg[1]
        else:
            q = (cur, seg[1], seg[2], seg[3])
            for t in (0.33, 0.67, 1.0):
                hull.append(_eval_bezier(q, t))
            cur = seg[3]
    if closed and len(hull) > 3 and _dist(hull[0], hull[-1]) < 1e-3:
        hull.pop()

    return {
        "start": start_pt,
        "segments": all_segs,
        "d": d_str,
        "closed": closed,
        "corner_count": len(corners),
        "line_count": line_cnt,
        "cubic_count": cubic_cnt,
        "hull": [(round(x, 2), round(y, 2)) for x, y in hull],
    }


# ---------------------------------------------------------------------------
# Sub-Pixel Continuous Marching Squares Iso-Contour Extraction (Pure Python)
# ---------------------------------------------------------------------------

def extract_subpixel_isocontours(
    grid: Sequence[Sequence[float]],
    level: float,
    *,
    inside_below: bool = True,
    pad_outside: bool = True,
) -> list[list[Point]]:
    """Extract sub-pixel closed iso-contours from a 2D scalar field via Marching Squares.

    Linearly interpolates every cell edge crossing (`t = (level - v0)/(v1 - v0)`),
    resolves saddle cells (cases 5 and 10) via asymptotic center-value decider,
    and chains oriented segments into closed loops with ~0.05px sub-pixel precision.
    """
    h = len(grid)
    if h < 2:
        return []
    w = len(grid[0])
    if w < 2:
        return []

    # Optional 1-pixel exterior padding ensures contours touching image border close cleanly
    if pad_outside:
        pad_val = (level + 100.0) if inside_below else (level - 100.0)
        g = [[pad_val] * (w + 2)]
        for row in grid:
            g.append([pad_val] + [float(v) for v in row] + [pad_val])
        g.append([pad_val] * (w + 2))
        ox, oy = -1.0, -1.0
        gh, gw = h + 2, w + 2
    else:
        g = [[float(v) for v in row] for row in grid]
        ox, oy = 0.0, 0.0
        gh, gw = h, w

    def _interp(v0: float, v1: float) -> float:
        d = v1 - v0
        if abs(d) < 1e-12:
            return 0.5
        return max(0.001, min(0.999, (level - v0) / d))

    # Edge keys: (kind, x, y) where kind=0 horizontal edge (x,y)->(x+1,y), kind=1 vertical edge (x,y)->(x,y+1)
    # Oriented so "inside" lies to the right of directed segment (consistent CW/CCW winding!)
    adj: dict[tuple[int, int, int], list[tuple[tuple[int, int, int], Point]]] = {}
    edge_pos: dict[tuple[int, int, int], Point] = {}

    def _pt_h(x: int, y: int) -> tuple[tuple[int, int, int], Point]:
        key = (0, x, y)
        if key not in edge_pos:
            t = _interp(g[y][x], g[y][x + 1])
            edge_pos[key] = (x + ox + t, y + oy)
        return key, edge_pos[key]

    def _pt_v(x: int, y: int) -> tuple[tuple[int, int, int], Point]:
        key = (1, x, y)
        if key not in edge_pos:
            t = _interp(g[y][x], g[y + 1][x])
            edge_pos[key] = (x + ox, y + oy + t)
        return key, edge_pos[key]

    def _add_seg(k1: tuple[int, int, int], k2: tuple[int, int, int], p2: Point) -> None:
        adj.setdefault(k1, []).append((k2, p2))

    # Standard bit layout for cell (x, y):
    # bit0=TL(x,y), bit1=TR(x+1,y), bit2=BR(x+1,y+1), bit3=BL(x,y+1)
    # Edges: T=h(x,y), R=v(x+1,y), B=h(x,y+1), L=v(x,y)
    # Consistent orientation: inside on LEFT in screen coords (y down) -> CW outer / CCW holes
    for y in range(gh - 1):
        r0 = g[y]
        r1 = g[y + 1]
        for x in range(gw - 1):
            v0, v1, v2, v3 = r0[x], r0[x + 1], r1[x + 1], r1[x]
            if inside_below:
                b0 = 1 if v0 <= level else 0
                b1 = 2 if v1 <= level else 0
                b2 = 4 if v2 <= level else 0
                b3 = 8 if v3 <= level else 0
            else:
                b0 = 1 if v0 >= level else 0
                b1 = 2 if v1 >= level else 0
                b2 = 4 if v2 >= level else 0
                b3 = 8 if v3 >= level else 0
            idx = b0 | b1 | b2 | b3
            if idx == 0 or idx == 15:
                continue

            # Resolve cell edges lazily
            def _e(side: int):
                if side == 0:
                    return _pt_h(x, y)       # Top
                if side == 1:
                    return _pt_v(x + 1, y)   # Right
                if side == 2:
                    return _pt_h(x, y + 1)   # Bottom
                return _pt_v(x, y)           # Left

            if idx == 1:
                pairs = ((3, 0),)
            elif idx == 2:
                pairs = ((0, 1),)
            elif idx == 3:
                pairs = ((3, 1),)
            elif idx == 4:
                pairs = ((1, 2),)
            elif idx == 5:
                avg = 0.25 * (v0 + v1 + v2 + v3)
                center_in = (avg <= level) if inside_below else (avg >= level)
                pairs = ((3, 2), (1, 0)) if center_in else ((3, 0), (1, 2))
            elif idx == 6:
                pairs = ((0, 2),)
            elif idx == 7:
                pairs = ((3, 2),)
            elif idx == 8:
                pairs = ((2, 3),)
            elif idx == 9:
                pairs = ((2, 0),)
            elif idx == 10:
                avg = 0.25 * (v0 + v1 + v2 + v3)
                center_in = (avg <= level) if inside_below else (avg >= level)
                pairs = ((0, 3), (2, 1)) if center_in else ((0, 1), (2, 3))
            elif idx == 11:
                pairs = ((2, 1),)
            elif idx == 12:
                pairs = ((1, 3),)
            elif idx == 13:
                pairs = ((1, 0),)
            else:  # 14
                pairs = ((0, 3),)

            for s_from, s_to in pairs:
                k1, _ = _e(s_from)
                k2, p2 = _e(s_to)
                _add_seg(k1, k2, p2)

    # Trace closed loops in O(E)
    loops: list[list[Point]] = []
    for start_k in list(adj.keys()):
        while adj.get(start_k):
            nxt_k, nxt_p = adj[start_k].pop()
            loop = [edge_pos[start_k], nxt_p]
            cur_k = nxt_k
            guard = 0
            while cur_k != start_k and adj.get(cur_k) and guard < 200000:
                nxt_k, nxt_p = adj[cur_k].pop()
                loop.append(nxt_p)
                cur_k = nxt_k
                guard += 1
            if len(loop) >= 4:
                if _dist(loop[0], loop[-1]) < 1e-6:
                    loop.pop()
                if len(loop) >= 3:
                    loops.append(loop)
    return loops


# ---------------------------------------------------------------------------
# Variable-Width Calligraphic Tapered Ribbon & Parametric Curve Helpers
# ---------------------------------------------------------------------------

def build_tapered_ribbon_path(
    centerline: Sequence[tuple[float, float, float]],
    *,
    error_tol: float = 0.45,
    line_tol: float = 0.25,
    taubin_iters: int = 2,
) -> dict:
    """Convert an open variable-width stroke `[(x, y, half_width), ...]` into a smooth
    closed Cubic Bezier calligraphic ribbon path (ideal for tapered hair tips & brush ink)."""
    if len(centerline) < 2:
        raise ValueError("centerline requires >= 2 (x, y, half_width) tuples")
    pts = [(float(p[0]), float(p[1])) for p in centerline]
    rads = [max(0.05, float(p[2])) for p in centerline]
    n = len(pts)
    left_side: list[Point] = []
    right_side: list[Point] = []
    for i in range(n):
        if i == 0:
            t = _unit(_sub(pts[1], pts[0]))
        elif i == n - 1:
            t = _unit(_sub(pts[-1], pts[-2]))
        else:
            t = _unit(_sub(pts[i + 1], pts[i - 1]))
            if t == (0.0, 0.0):
                t = _unit(_sub(pts[i], pts[i - 1]))
        nx, ny = -t[1], t[0]
        r = rads[i]
        left_side.append((pts[i][0] + nx * r, pts[i][1] + ny * r))
        right_side.append((pts[i][0] - nx * r, pts[i][1] - ny * r))
    boundary = left_side + list(reversed(right_side))
    return fit_cubic_bezier_path(
        boundary,
        closed=True,
        error_tol=error_tol,
        line_tol=line_tol,
        corner_angle_deg=55.0,
        corner_scales=(3.0, 6.0),
        taubin_iters=taubin_iters,
    )


def fit_parametric_curve(
    fn: Callable[[float], Point],
    t0: float,
    t1: float,
    *,
    samples: int = 128,
    closed: bool = False,
    error_tol: float = 0.35,
    line_tol: float = 0.20,
) -> dict:
    """Sample an analytical/polynomial/Taylor parametric curve `fn(t) -> (x, y)` and
    compile it into minimal native PowerPoint Cubic Bezier segments (`<a:cubicBezTo>`)."""
    if samples < 4:
        samples = 4
    pts = [fn(t0 + (t1 - t0) * i / (samples - 1)) for i in range(samples)]
    return fit_cubic_bezier_path(
        pts,
        closed=closed,
        error_tol=error_tol,
        line_tol=line_tol,
        corner_angle_deg=45.0,
        taubin_iters=0,
    )


# ---------------------------------------------------------------------------
# Skeleton Graph Decomposition into Flowing Open Curves (True Line-Art Strokes)
# ---------------------------------------------------------------------------

def decompose_skeleton_strokes(
    skel_pixels: Sequence[tuple[int, int]] | set[tuple[int, int]],
    *,
    spur_max_len: int = 4,
    max_join_angle_deg: float = 40.0,
    min_stroke_pts: int = 3,
) -> list[tuple[list[Point], bool]]:
    """Decompose a 1-pixel-thin skeleton pixel set into individual flowing open/closed strokes.

    1. Builds minimal 8-connected graph (omitting redundant diagonal edges across 4-connected
       L-corners so diagonal stairs do not spawn false degree-3 junctions).
    2. Extracts elementary curve branches between endpoints/junctions + closed loops.
    3. Prunes short junction spurs (`<= spur_max_len` px).
    4. Chains smooth-continuing branches across X/T crossings when turning angle
       `<= max_join_angle_deg`, turning tangled sketches into natural long hair/fold curves.

    Returns list of `(points, is_closed)`.
    """
    pix = set((int(x), int(y)) for x, y in skel_pixels)
    if not pix:
        return []

    adj: dict[tuple[int, int], set[tuple[int, int]]] = {p: set() for p in pix}
    # 1. Add 4-connected edges first
    for x, y in pix:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q in pix:
                adj[(x, y)].add(q)
    # 2. Add diagonal edges ONLY when endpoints do not share a 4-connected neighbor (kills L-corner triangles)
    for x, y in pix:
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            q = (x + dx, y + dy)
            if q in pix:
                if (x + dx, y) not in pix and (x, y + dy) not in pix:
                    adj[(x, y)].add(q)

    # 3. Extract elementary edges (chains between nodes with deg != 2) + pure closed loops
    visited_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    key_nodes = {p for p, ns in adj.items() if len(ns) != 2}
    # Branch record: {"pts": [(x,y)...], "closed": bool, "alive": bool}
    branches: list[dict] = []

    def _edge_key(a: tuple[int, int], b: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
        return (a, b) if a <= b else (b, a)

    for u in key_nodes:
        for nxt in list(adj[u]):
            ek = _edge_key(u, nxt)
            if ek in visited_edges:
                continue
            chain = [u, nxt]
            visited_edges.add(ek)
            prev, cur = u, nxt
            while cur not in key_nodes:
                cands = [w for w in adj[cur] if w != prev]
                if not cands:
                    break
                w = cands[0]
                ek2 = _edge_key(cur, w)
                if ek2 in visited_edges:
                    break
                visited_edges.add(ek2)
                chain.append(w)
                prev, cur = cur, w
            is_loop = (len(chain) >= 4 and chain[0] == chain[-1])
            branches.append({"pts": chain, "closed": is_loop, "alive": True})

    # Remaining unvisited degree-2 cycles (pure closed loops with no junctions)
    for u in pix:
        for nxt in list(adj[u]):
            ek = _edge_key(u, nxt)
            if ek in visited_edges:
                continue
            chain = [u, nxt]
            visited_edges.add(ek)
            prev, cur = u, nxt
            while True:
                cands = [w for w in adj[cur] if w != prev]
                if not cands:
                    break
                w = cands[0]
                ek2 = _edge_key(cur, w)
                if ek2 in visited_edges:
                    if w == chain[0]:
                        chain.append(w)
                    break
                visited_edges.add(ek2)
                chain.append(w)
                prev, cur = cur, w
            is_loop = (len(chain) >= 4 and chain[0] == chain[-1])
            if is_loop:
                chain.pop()
            branches.append({"pts": chain, "closed": is_loop, "alive": True})

    # 4. Prune short dangling spurs touching a junction
    node_inc: dict[tuple[int, int], set[int]] = {}
    for bi, br in enumerate(branches):
        if br["closed"]:
            continue
        node_inc.setdefault(br["pts"][0], set()).add(bi)
        node_inc.setdefault(br["pts"][-1], set()).add(bi)

    for _ in range(2):
        pruned_any = False
        for bi, br in enumerate(branches):
            if not br["alive"] or br["closed"] or len(br["pts"]) > spur_max_len + 1:
                continue
            p0, p1 = br["pts"][0], br["pts"][-1]
            d0 = len(node_inc.get(p0, ()))
            d1 = len(node_inc.get(p1, ()))
            if (d0 == 1 and d1 >= 3) or (d1 == 1 and d0 >= 3):
                br["alive"] = False
                node_inc.get(p0, set()).discard(bi)
                node_inc.get(p1, set()).discard(bi)
                pruned_any = True
        if not pruned_any:
            break

    # 5. Smooth-continuation chaining across junctions (degree >= 2)
    # Build incident endpoint list: (branch_idx, end_flag: 0=start, 1=end)
    def _outgoing_dir(br_pts: list[tuple[int, int]], at_end: int) -> Point:
        k = min(8, len(br_pts) - 1)
        if at_end == 0:
            return _unit((float(br_pts[k][0] - br_pts[0][0]), float(br_pts[k][1] - br_pts[0][1])))
        return _unit((float(br_pts[-1 - k][0] - br_pts[-1][0]), float(br_pts[-1 - k][1] - br_pts[-1][1])))

    # Map each open branch end to its merge partner
    # Union-merge iteratively at every shared node!
    active_open = [br["pts"] for br in branches if br["alive"] and not br["closed"] and len(br["pts"]) >= 2]
    closed_loops = [br["pts"] for br in branches if br["alive"] and br["closed"] and len(br["pts"]) >= 4]

    # Node -> list of (curve_idx, end_flag)
    for _pass in range(3):
        node_ends: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for ci, pts in enumerate(active_open):
            if pts is None:
                continue
            node_ends.setdefault(pts[0], []).append((ci, 0))
            node_ends.setdefault(pts[-1], []).append((ci, 1))

        merged_any = False
        for node, ends in node_ends.items():
            if len(ends) < 2:
                continue
            # Filter still-valid ends
            valid = [(ci, ef) for ci, ef in ends if active_open[ci] is not None and (active_open[ci][0 if ef == 0 else -1] == node)]
            if len(valid) < 2:
                continue
            # Score every distinct curve pair by smooth continuation angle (0 deg = straight through!)
            pairs = []
            for a_i in range(len(valid)):
                ci_a, ef_a = valid[a_i]
                da = _outgoing_dir(active_open[ci_a], ef_a)
                if da == (0.0, 0.0):
                    continue
                for b_i in range(a_i + 1, len(valid)):
                    ci_b, ef_b = valid[b_i]
                    if ci_a == ci_b:
                        continue
                    db = _outgoing_dir(active_open[ci_b], ef_b)
                    if db == (0.0, 0.0):
                        continue
                    # Straight-through means da and db point in OPPOSITE directions (dot == -1.0 -> turn = 0 deg)
                    c = max(-1.0, min(1.0, -_dot(da, db)))
                    turn_deg = math.degrees(math.acos(c))
                    if turn_deg <= max_join_angle_deg:
                        pairs.append((turn_deg, ci_a, ef_a, ci_b, ef_b))
            pairs.sort(key=lambda t: t[0])
            used = set()
            for _, ci_a, ef_a, ci_b, ef_b in pairs:
                if (ci_a, ef_a) in used or (ci_b, ef_b) in used:
                    continue
                pa = active_open[ci_a]
                pb = active_open[ci_b]
                if pa is None or pb is None or ci_a == ci_b:
                    continue
                # Orient so pa ends at node and pb starts at node
                if ef_a == 0:
                    pa = list(reversed(pa))
                if ef_b == 1:
                    pb = list(reversed(pb))
                merged = pa + pb[1:]
                active_open[ci_a] = merged
                active_open[ci_b] = None
                used.add((ci_a, ef_a))
                used.add((ci_b, ef_b))
                merged_any = True
        if not merged_any:
            break

    result: list[tuple[list[Point], bool]] = []
    for pts in active_open:
        if pts is None or len(pts) < min_stroke_pts:
            continue
        is_c = (len(pts) >= 5 and _dist((float(pts[0][0]), float(pts[0][1])), (float(pts[-1][0]), float(pts[-1][1]))) <= 1.5)
        fpts = [(float(x), float(y)) for x, y in (pts[:-1] if is_c else pts)]
        result.append((fpts, is_c))
    for pts in closed_loops:
        if len(pts) >= max(4, min_stroke_pts):
            result.append(([(float(x), float(y)) for x, y in pts], True))
    return result


# ---------------------------------------------------------------------------
# Pure-Python Closed-Contour Nesting Tree & Zhang-Suen Morphological Thinning
# ---------------------------------------------------------------------------

def _poly_area_abs(pts: Sequence[Point]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return abs(0.5 * total)


def _poly_bbox(pts: Sequence[Point]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _pt_in_poly(px: float, py: float, poly: Sequence[Point]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            x_int = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px <= x_int + 1e-9:
                inside = not inside
    return inside


def build_contour_nesting_tree(
    loops: Sequence[Sequence[Point]],
) -> dict:
    """Compute exact containment hierarchy (`parents`, `depths`, `areas`, `bboxes`) for closed loops.

    Pairs directly with `extract_subpixel_isocontours()`: even `depth` (0, 2, ...) are outer
    foreground solids and odd `depth` (1, 3, ...) are interior holes converted to upper positive
    overlays so PowerPoint renders cutouts accurately without SVG `fill-rule="evenodd"`.
    """
    n = len(loops)
    areas = [_poly_area_abs(pts) for pts in loops]
    bboxes = [_poly_bbox(pts) if pts else (0.0, 0.0, 0.0, 0.0) for pts in loops]
    order = sorted(range(n), key=lambda i: -areas[i])
    parents = [-1] * n
    depths = [0] * n

    for pos, ci in enumerate(order):
        if len(loops[ci]) < 3:
            continue
        bi = bboxes[ci]
        px, py = loops[ci][0]
        for ppos in range(pos - 1, -1, -1):
            pi = order[ppos]
            if areas[pi] <= areas[ci] * 1.005:
                continue
            bp = bboxes[pi]
            if bi[0] < bp[0] - 0.5 or bi[1] < bp[1] - 0.5 or bi[2] > bp[2] + 0.5 or bi[3] > bp[3] + 0.5:
                continue
            if _pt_in_poly(px, py, loops[pi]):
                parents[ci] = pi
                depths[ci] = depths[pi] + 1
                break

    return {
        "parents": parents,
        "depths": depths,
        "areas": areas,
        "bboxes": bboxes,
        "order": sorted(range(n), key=lambda i: (depths[i], -areas[i])),
    }


def thin_binary_grid(
    grid: Sequence[Sequence[int | float | bool]],
    *,
    max_iters: int = 40,
) -> list[tuple[int, int]]:
    """Pure-Python Zhang-Suen morphological thinning returning 1px skeleton pixels `(x, y)`.

    Output feeds directly into `decompose_skeleton_strokes()` for zero-dependency
    open-curve line-art extraction without requiring OpenCV or NumPy.
    """
    h = len(grid)
    if h == 0:
        return []
    w = len(grid[0])
    if w == 0:
        return []

    # Active foreground pixel set (1-based inside padded bounds to avoid border checks)
    active: set[tuple[int, int]] = set()
    for y in range(h):
        row = grid[y]
        for x in range(w):
            if row[x]:
                active.add((x, y))
    if not active:
        return []

    for _ in range(max_iters):
        changed = False
        for step in (1, 2):
            to_remove: list[tuple[int, int]] = []
            for x, y in active:
                p2 = 1 if (x, y - 1) in active else 0
                p3 = 1 if (x + 1, y - 1) in active else 0
                p4 = 1 if (x + 1, y) in active else 0
                p5 = 1 if (x + 1, y + 1) in active else 0
                p6 = 1 if (x, y + 1) in active else 0
                p7 = 1 if (x - 1, y + 1) in active else 0
                p8 = 1 if (x - 1, y) in active else 0
                p9 = 1 if (x - 1, y - 1) in active else 0
                b_cnt = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
                if b_cnt < 2 or b_cnt > 6:
                    continue
                if step == 1:
                    if (p2 & p4 & p6) or (p4 & p6 & p8):
                        continue
                else:
                    if (p2 & p4 & p8) or (p2 & p6 & p8):
                        continue
                a_cnt = (
                    (p2 == 0 and p3 == 1)
                    + (p3 == 0 and p4 == 1)
                    + (p4 == 0 and p5 == 1)
                    + (p5 == 0 and p6 == 1)
                    + (p6 == 0 and p7 == 1)
                    + (p7 == 0 and p8 == 1)
                    + (p8 == 0 and p9 == 1)
                    + (p9 == 0 and p2 == 1)
                )
                if a_cnt == 1:
                    to_remove.append((x, y))
            if to_remove:
                active.difference_update(to_remove)
                changed = True
        if not changed:
            break

    return sorted(active, key=lambda pt: (pt[1], pt[0]))


def fill_small_holes_grid(
    grid: Sequence[Sequence[int | float | bool]],
    *,
    max_hole_pixels: int = 12,
) -> list[list[int]]:
    """Fill tiny enclosed background cavities (<= `max_hole_pixels`) inside foreground strokes.

    Eliminates JPEG/brush-texture pinholes that otherwise cause Zhang-Suen thinning to emit
    beaded `o-o-o` railroad-track micro-loops along thick ink strokes, without merging
    adjacent open hair strands or eyelashes.
    """
    h = len(grid)
    if h == 0:
        return []
    w = len(grid[0])
    if w == 0:
        return []
    out = [[1 if grid[y][x] else 0 for x in range(w)] for y in range(h)]
    if max_hole_pixels <= 0:
        return out

    visited = [[False] * w for _ in range(h)]
    for y0 in range(h):
        row0 = out[y0]
        vrow0 = visited[y0]
        for x0 in range(w):
            if row0[x0] or vrow0[x0]:
                continue
            # 4-connected BFS over background component
            stack = [(x0, y0)]
            vrow0[x0] = True
            comp: list[tuple[int, int]] = []
            touches_border = False
            too_big = False
            while stack:
                cx, cy = stack.pop()
                if cx == 0 or cy == 0 or cx == w - 1 or cy == h - 1:
                    touches_border = True
                if not too_big:
                    comp.append((cx, cy))
                    if len(comp) > max_hole_pixels:
                        too_big = True
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not out[ny][nx] and not visited[ny][nx]:
                        visited[ny][nx] = True
                        stack.append((nx, ny))
            if not touches_border and not too_big:
                for fx, fy in comp:
                    out[fy][fx] = 1
    return out


def trace_lineart_grid(
    grid: Sequence[Sequence[int | float | bool]],
    *,
    max_hole_pixels: int = 12,
    spur_max_len: int = 4,
    max_join_angle_deg: float = 48.0,
    min_stroke_pts: int = 4,
    error_tol: float = 0.85,
    line_tol: float = 0.45,
    taubin_iters: int = 3,
    stroke_color: str = "#1F1F1F",
    stroke_width: float = 1.8,
    max_paths: int = 2400,
) -> dict:
    """One-call pure-stdlib line-art vectorization pipeline:
    pinhole fill -> Zhang-Suen thinning -> smooth stroke chaining across crossings ->
    Philip Schneider Cubic Bezier fitting -> transparent `<path fill="none"/>` SVG.

    Returns dict with `svg`, `paths` (list of `{d, closed, cubic_count, line_count, point_count}`),
    `width`, `height`, `stroke_count`, `cubic_count`, `line_count`, `command_count`,
    and `one_seg_stub_ratio`.
    """
    h = len(grid)
    w = len(grid[0]) if h else 0
    if w == 0 or h == 0:
        raise ValueError("trace_lineart_grid requires a non-empty 2D grid")
    cleaned = fill_small_holes_grid(grid, max_hole_pixels=max_hole_pixels)
    skel = thin_binary_grid(cleaned, max_iters=40)
    raw_strokes = decompose_skeleton_strokes(
        skel,
        spur_max_len=spur_max_len,
        max_join_angle_deg=max_join_angle_deg,
        min_stroke_pts=min_stroke_pts,
    )
    # Keep longest strokes first if caller caps path count
    raw_strokes.sort(key=lambda item: len(item[0]), reverse=True)
    if max_paths > 0 and len(raw_strokes) > max_paths:
        raw_strokes = raw_strokes[:max_paths]

    fitted_paths: list[dict] = []
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
    ]
    total_cubics = 0
    total_lines = 0
    one_seg_stubs = 0
    sw_fmt = _fmt(stroke_width)

    for pts, is_closed in raw_strokes:
        if len(pts) < (3 if is_closed else 2):
            continue
        fit = fit_cubic_bezier_path(
            pts,
            closed=is_closed,
            error_tol=error_tol,
            line_tol=line_tol,
            taubin_iters=taubin_iters,
        )
        c_cnt = int(fit["cubic_count"])
        l_cnt = int(fit["line_count"])
        total_cubics += c_cnt
        total_lines += l_cnt
        if c_cnt == 0 and l_cnt == 1:
            one_seg_stubs += 1
        fitted_paths.append({
            "d": fit["d"],
            "closed": is_closed,
            "cubic_count": c_cnt,
            "line_count": l_cnt,
            "point_count": len(pts),
        })
        svg_parts.append(
            f'<path d="{fit["d"]}" fill="none" stroke="{stroke_color}" '
            f'stroke-width="{sw_fmt}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    svg_parts.append("</svg>")
    svg_text = "\n".join(svg_parts)
    stroke_cnt = len(fitted_paths)
    return {
        "svg": svg_text,
        "paths": fitted_paths,
        "width": w,
        "height": h,
        "skeleton_pixels": len(skel),
        "stroke_count": stroke_cnt,
        "cubic_count": total_cubics,
        "line_count": total_lines,
        "command_count": stroke_cnt + total_cubics + total_lines,
        "one_seg_stub_ratio": round(one_seg_stubs / max(1, stroke_cnt), 4),
    }


# ---------------------------------------------------------------------------
# κ-Curves (Yan, Schiller, Schaefer — ACM TOG / SIGGRAPH 2017):
# Piecewise Quadratic Bezier Interpolation at Local Maximum Curvature (G2)
# Losslessly degree-elevated to PowerPoint native Cubic Bezier `<a:cubicBezTo>`
# ---------------------------------------------------------------------------

def _solve_tridiagonal(a: list[float], b: list[float], c: list[float], rhs: list[float]) -> list[float]:
    """Pure-Python Thomas algorithm for diagonally dominant tridiagonal system."""
    n = len(rhs)
    if n == 0:
        return []
    if n == 1:
        return [rhs[0] / (b[0] if abs(b[0]) > 1e-12 else 1.0)]
    cp = [0.0] * n
    dp = [0.0] * n
    denom0 = b[0] if abs(b[0]) > 1e-12 else 1e-12
    cp[0] = c[0] / denom0
    dp[0] = rhs[0] / denom0
    for i in range(1, n):
        denom = b[i] - a[i] * cp[i - 1]
        if abs(denom) < 1e-12:
            denom = 1e-12
        cp[i] = (c[i] / denom) if i < n - 1 else 0.0
        dp[i] = (rhs[i] - a[i] * dp[i - 1]) / denom
    x = [0.0] * n
    x[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


def _solve_cyclic_tridiagonal(a: list[float], b: list[float], c: list[float], rhs: list[float]) -> list[float]:
    """Pure-Python Sherman-Morrison solver for cyclic tridiagonal systems (closed κ-Curves)."""
    n = len(rhs)
    if n <= 2:
        return _solve_tridiagonal(a, b, c, rhs)
    gamma = -b[0] if abs(b[0]) > 1e-9 else -1.0
    bb = list(b)
    bb[0] -= gamma
    bb[-1] -= (a[0] * c[-1]) / gamma
    aa = [0.0] + a[1:]
    cc = c[:-1] + [0.0]
    y = _solve_tridiagonal(aa, bb, cc, rhs)
    u = [0.0] * n
    u[0] = gamma
    u[-1] = c[-1]
    z = _solve_tridiagonal(aa, bb, cc, u)
    denom = 1.0 + z[0] + (a[0] / gamma) * z[-1]
    if abs(denom) < 1e-12:
        return y
    fact = (y[0] + (a[0] / gamma) * y[-1]) / denom
    return [y[i] - fact * z[i] for i in range(n)]


def _tri_area2(a: Point, b: Point, c: Point) -> float:
    """Twice the signed triangle area `(b - a) x (c - a)`."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _quad_max_curvature_t(c0: Point, c1: Point, c2: Point, *, min_t: float = 0.05) -> float:
    """Exact parameter `t* in [min_t, 1-min_t]` maximizing curvature of quadratic Bezier `(c0, c1, c2)`.

    Because B''(t) = 2(v - u) is constant for any quadratic Bezier, |B'(t) x B''(t)| is constant
    and curvature kappa(t) = |B' x B''| / ||B'||^3 attains its unique maximum precisely where
    squared speed ||B'(t)||^2 = 4 ||u + t(v - u)||^2 is minimized.
    """
    u = (c1[0] - c0[0], c1[1] - c0[1])
    v = (c2[0] - c1[0], c2[1] - c1[1])
    d = (v[0] - u[0], v[1] - u[1])
    dd = d[0] * d[0] + d[1] * d[1]
    if dd <= 1e-12:
        return 0.5
    t_star = -(u[0] * d[0] + u[1] * d[1]) / dd
    return max(min_t, min(1.0 - min_t, t_star))


def _eval_quad(c0: Point, c1: Point, c2: Point, t: float) -> Point:
    u = 1.0 - t
    return (
        u * u * c0[0] + 2.0 * u * t * c1[0] + t * t * c2[0],
        u * u * c0[1] + 2.0 * u * t * c1[1] + t * t * c2[1],
    )


def _elevate_quad_to_cubic(c0: Point, c1: Point, c2: Point) -> tuple[Point, Point, Point, Point]:
    """Lossless exact degree elevation from quadratic Bezier `(c0, c1, c2)` to cubic `(p0, k1, k2, p3)`."""
    k1 = (c0[0] + (2.0 / 3.0) * (c1[0] - c0[0]), c0[1] + (2.0 / 3.0) * (c1[1] - c0[1]))
    k2 = (c2[0] + (2.0 / 3.0) * (c1[0] - c2[0]), c2[1] + (2.0 / 3.0) * (c1[1] - c2[1]))
    return c0, k1, k2, c2


def fit_kappa_curve_path(
    points: Sequence[Point],
    *,
    closed: bool = False,
    iterations: int = 14,
    min_t: float = 0.05,
) -> dict:
    """Fit a G2 curvature-extremum interpolating κ-Curve (Yan et al., SIGGRAPH 2017) in pure Python stdlib.

    Unlike cubic Bezier fitting (which approximates dense contours within an error tolerance),
    a κ-Curve takes sparse designer waypoints `p_0..p_{n-1}` and interpolates EVERY interior
    waypoint at the exact local maximum curvature of its quadratic Bezier piece, with automatic
    G2 curvature continuity across inflection-free joins (zero hand-tuned control handles!).

    Every quadratic piece is losslessly degree-elevated to an exact cubic Bezier segment (`C`)
    for direct native PowerPoint `<a:cubicBezTo>` rendering (`0` geometric elevation error).
    """
    pts = deduplicate_points(points, closed=closed, min_step=1e-3)
    n = len(pts)
    if n < 2:
        raise ValueError("fit_kappa_curve_path requires at least 2 distinct points")
    if n == 2:
        p0, p1 = pts[0], pts[1]
        mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
        _, k1, k2, _ = _elevate_quad_to_cubic(p0, mid, p1)
        d = f"M {_fmt(p0[0])} {_fmt(p0[1])} C {_fmt(k1[0])} {_fmt(k1[1])} {_fmt(k2[0])} {_fmt(k2[1])} {_fmt(p1[0])} {_fmt(p1[1])}"
        return {
            "d": d,
            "quad_d": f"M {_fmt(p0[0])} {_fmt(p0[1])} Q {_fmt(mid[0])} {_fmt(mid[1])} {_fmt(p1[0])} {_fmt(p1[1])}",
            "quadratic_segments": [(p0, mid, p1)],
            "cubic_segments": [(p0, k1, k2, p1)],
            "waypoints": pts,
            "curvature_extrema_t": [0.5],
            "max_interpolation_error": 0.0,
            "cubic_count": 1,
            "hull": [p0, p1],
        }

    if closed:
        # Closed κ-Curve: n quadratic pieces, piece i interpolates pts[i] at local max curvature t[i].
        ctrl = list(pts)
        t_vals = [0.5] * n
        lam = [0.5] * n  # c_{i,2} = c_{i+1,0} = (1 - lam[i]) * ctrl[i] + lam[i] * ctrl[i+1]

        def _joins(c_pts: list[Point], l_vals: list[float]) -> list[Point]:
            return [
                (
                    (1.0 - l_vals[i]) * c_pts[i][0] + l_vals[i] * c_pts[(i + 1) % n][0],
                    (1.0 - l_vals[i]) * c_pts[i][1] + l_vals[i] * c_pts[(i + 1) % n][1],
                )
                for i in range(n)
            ]

        for _ in range(max(4, iterations)):
            # Solve cyclic tridiagonal system for ctrl[0..n-1]
            a_col, b_col, c_col = [], [], []
            for i in range(n):
                ti = t_vals[i]
                ui = 1.0 - ti
                l_prev = lam[(i - 1) % n]
                l_cur = lam[i]
                a_col.append(ui * ui * (1.0 - l_prev))
                b_col.append(ui * ui * l_prev + 2.0 * ui * ti + ti * ti * (1.0 - l_cur))
                c_col.append(ti * ti * l_cur)
            xs = _solve_cyclic_tridiagonal(a_col, b_col, c_col, [p[0] for p in pts])
            ys = _solve_cyclic_tridiagonal(a_col, b_col, c_col, [p[1] for p in pts])
            ctrl = [(xs[i], ys[i]) for i in range(n)]
            joins = _joins(ctrl, lam)
            # Update exact max-curvature parameter t_i* per piece
            for i in range(n):
                c0 = joins[(i - 1) % n]
                c2 = joins[i]
                t_vals[i] = _quad_max_curvature_t(c0, ctrl[i], c2, min_t=min_t)
            # Update G2 area-ratio lambda_i at inflection-free joins (Yan et al. Eq. 4)
            new_lam = list(lam)
            for i in range(n):
                c0 = joins[(i - 1) % n]
                c1 = ctrl[i]
                n1 = ctrl[(i + 1) % n]
                n2 = joins[(i + 1) % n]
                a1 = _tri_area2(c0, c1, n1)
                a2 = _tri_area2(c1, n1, n2)
                if a1 * a2 > 1e-9:
                    s1, s2 = math.sqrt(abs(a1)), math.sqrt(abs(a2))
                    new_lam[i] = max(0.15, min(0.85, s1 / (s1 + s2)))
                else:
                    new_lam[i] = 0.5
            lam = new_lam

        # Final exact interpolation pass at converged (t_vals, lam)
        a_col, b_col, c_col = [], [], []
        for i in range(n):
            ti = t_vals[i]
            ui = 1.0 - ti
            l_prev = lam[(i - 1) % n]
            l_cur = lam[i]
            a_col.append(ui * ui * (1.0 - l_prev))
            b_col.append(ui * ui * l_prev + 2.0 * ui * ti + ti * ti * (1.0 - l_cur))
            c_col.append(ti * ti * l_cur)
        xs = _solve_cyclic_tridiagonal(a_col, b_col, c_col, [p[0] for p in pts])
        ys = _solve_cyclic_tridiagonal(a_col, b_col, c_col, [p[1] for p in pts])
        ctrl = [(xs[i], ys[i]) for i in range(n)]
        joins = _joins(ctrl, lam)
        quad_segs = [(joins[(i - 1) % n], ctrl[i], joins[i]) for i in range(n)]
        max_err = max(_dist(_eval_quad(*quad_segs[i], t_vals[i]), pts[i]) for i in range(n))
    else:
        # Open κ-Curve: n-2 quadratic pieces interpolating pts[0] (start), every interior pts[1..n-2]
        # at its exact local maximum curvature t_i*, and pts[n-1] (end).
        m = n - 2  # number of quadratic pieces
        ctrl = list(pts[1:-1])
        t_vals = [0.5] * m
        lam = [0.5] * max(0, m - 1)

        def _open_segs(c_pts: list[Point], l_vals: list[float]) -> list[tuple[Point, Point, Point]]:
            if m == 1:
                return [(pts[0], c_pts[0], pts[-1])]
            joins_in = [
                (
                    (1.0 - l_vals[i]) * c_pts[i][0] + l_vals[i] * c_pts[i + 1][0],
                    (1.0 - l_vals[i]) * c_pts[i][1] + l_vals[i] * c_pts[i + 1][1],
                )
                for i in range(m - 1)
            ]
            out_s: list[tuple[Point, Point, Point]] = []
            for i in range(m):
                c0 = pts[0] if i == 0 else joins_in[i - 1]
                c2 = pts[-1] if i == m - 1 else joins_in[i]
                out_s.append((c0, c_pts[i], c2))
            return out_s

        def _solve_open_ctrl(t_cur: list[float], l_cur: list[float]) -> list[Point]:
            if m == 1:
                t0 = t_cur[0]
                u0 = 1.0 - t0
                denom = max(1e-9, 2.0 * u0 * t0)
                return [(
                    (pts[1][0] - u0 * u0 * pts[0][0] - t0 * t0 * pts[2][0]) / denom,
                    (pts[1][1] - u0 * u0 * pts[0][1] - t0 * t0 * pts[2][1]) / denom,
                )]
            a_col = [0.0] * m
            b_col = [0.0] * m
            c_col = [0.0] * m
            rx = [0.0] * m
            ry = [0.0] * m
            for i in range(m):
                ti = t_cur[i]
                ui = 1.0 - ti
                px, py = pts[i + 1]
                if i == 0:
                    li = l_cur[0]
                    b_col[0] = 2.0 * ui * ti + ti * ti * (1.0 - li)
                    c_col[0] = ti * ti * li
                    rx[0] = px - ui * ui * pts[0][0]
                    ry[0] = py - ui * ui * pts[0][1]
                elif i == m - 1:
                    lp = l_cur[m - 2]
                    a_col[i] = ui * ui * (1.0 - lp)
                    b_col[i] = ui * ui * lp + 2.0 * ui * ti
                    rx[i] = px - ti * ti * pts[-1][0]
                    ry[i] = py - ti * ti * pts[-1][1]
                else:
                    lp = l_cur[i - 1]
                    li = l_cur[i]
                    a_col[i] = ui * ui * (1.0 - lp)
                    b_col[i] = ui * ui * lp + 2.0 * ui * ti + ti * ti * (1.0 - li)
                    c_col[i] = ti * ti * li
                    rx[i] = px
                    ry[i] = py
            xs = _solve_tridiagonal(a_col, b_col, c_col, rx)
            ys = _solve_tridiagonal(a_col, b_col, c_col, ry)
            return [(xs[i], ys[i]) for i in range(m)]

        for _ in range(max(4, iterations)):
            ctrl = _solve_open_ctrl(t_vals, lam)
            segs = _open_segs(ctrl, lam)
            for i in range(m):
                t_vals[i] = _quad_max_curvature_t(*segs[i], min_t=min_t)
            if m > 1:
                new_lam = list(lam)
                for i in range(m - 1):
                    c0 = segs[i][0]
                    c1 = ctrl[i]
                    n1 = ctrl[i + 1]
                    n2 = segs[i + 1][2]
                    a1 = _tri_area2(c0, c1, n1)
                    a2 = _tri_area2(c1, n1, n2)
                    if a1 * a2 > 1e-9:
                        s1, s2 = math.sqrt(abs(a1)), math.sqrt(abs(a2))
                        new_lam[i] = max(0.15, min(0.85, s1 / (s1 + s2)))
                    else:
                        new_lam[i] = 0.5
                lam = new_lam

        ctrl = _solve_open_ctrl(t_vals, lam)
        quad_segs = _open_segs(ctrl, lam)
        max_err = max(_dist(_eval_quad(*quad_segs[i], t_vals[i]), pts[i + 1]) for i in range(m))

    cubic_segs = [_elevate_quad_to_cubic(*seg) for seg in quad_segs]
    start_p = cubic_segs[0][0]
    c_parts = [f"M {_fmt(start_p[0])} {_fmt(start_p[1])}"]
    q_parts = [f"M {_fmt(start_p[0])} {_fmt(start_p[1])}"]
    hull: list[Point] = [start_p]
    for (q0, q1, q2), (_, k1, k2, p3) in zip(quad_segs, cubic_segs):
        c_parts.append(f"C {_fmt(k1[0])} {_fmt(k1[1])} {_fmt(k2[0])} {_fmt(k2[1])} {_fmt(p3[0])} {_fmt(p3[1])}")
        q_parts.append(f"Q {_fmt(q1[0])} {_fmt(q1[1])} {_fmt(q2[0])} {_fmt(q2[1])}")
        # Dense hull sample for tight bounding-box & occlusion math
        for s_t in (0.25, 0.5, 0.75, 1.0):
            hull.append(_eval_quad(q0, q1, q2, s_t))
    if closed:
        c_parts.append("Z")
        q_parts.append("Z")
    return {
        "d": " ".join(c_parts),
        "quad_d": " ".join(q_parts),
        "quadratic_segments": quad_segs,
        "cubic_segments": cubic_segs,
        "waypoints": pts,
        "curvature_extrema_t": [round(t, 4) for t in t_vals],
        "max_interpolation_error": round(max_err, 6),
        "cubic_count": len(cubic_segs),
        "hull": hull,
    }
