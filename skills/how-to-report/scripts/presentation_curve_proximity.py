"""Refine conservative prior-edge warnings for a selected native route only."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from math import inf, isfinite, lcm, nextafter

from presentation_curve_geometry import segments

# Bounded separately from candidate generation. Each qualifying pair has
# four monotone inversions, each bisecting a single line or cubic.
_PAIR_LIMIT = 16
_DEPTH = 48


def prior_gap(clearance, stroke, width, error):
    return clearance + (stroke+width)/2 + error


def _project(path, site, axis, forward, side):
    """Map one arm to +x and its absolute transverse spread to +y."""
    if path[0][0] != site:
        path = [s[::-1] for s in reversed(path)]
    other = 1-axis
    if path[0][1][other] != site[other] or path[0][1][axis] == site[axis]:
        return None
    ox, oy = Fraction(site[axis]), Fraction(site[other])
    arm = []
    last = (0, 0)
    for piece in path:
        controls = tuple((forward*(Fraction(p[axis])-ox), side*(Fraction(p[other])-oy)) for p in piece)
        if controls[0] != last or controls[-1][0] <= last[0] or any(
                q[0] < p[0] or q[1] < p[1] for p, q in zip(controls, controls[1:])):
            return None
        arm.append(controls)
        last = controls[-1]
    return arm if last[1] > 0 else None


def _spread(arm, x):
    """Outward interval for y(x) from monotone Bernstein controls."""
    curve = next(c for c in arm if c[-1][0] >= x)
    if curve[-1][0] == x:
        return curve[-1][1], curve[-1][1]
    if len(curve) == 2:
        (a, b), (c, d) = curve
        y = b+(d-b)*(x-a)/(c-a)
        return y, y

    # Lift x(t)-x to integers once. For t=m/n all four Bernstein terms
    # share n**3, so the entire bisection uses integer sign tests.
    shifted = [u-x for u, _ in curve]
    unit = lcm(*(u.denominator for u in shifted))
    xs = [u.numerator*(unit//u.denominator) for u in shifted]
    n = 1 << _DEPTH

    def numerator(controls, m):
        a, b, c, d = controls
        q = n-m
        return a*q**3 + 3*q*m*(b*q+c*m) + d*m**3

    lo, hi = 0, n
    for _ in range(_DEPTH):
        mid = (lo+hi)//2
        value = numerator(xs, mid)
        if value == 0:
            lo = hi = mid
            break
        if value > 0:
            hi = mid
        else:
            lo = mid
    ys = [y for _, y in curve]
    return numerator(ys, lo)/n**3, numerator(ys, hi)/n**3


def _bounds(a, b):
    # Serialize binary floats conservatively. A rounded equality cannot
    # certify a strict separation or a pair inside the clearance.
    lo, hi = a[0]+b[0], a[1]+b[1]
    return [nextafter(float(lo), -inf) if float(lo) > lo else float(lo),
            nextafter(float(hi), inf) if float(hi) < hi else float(hi)]


def _pair(path, previous, gap):
    """For square distance <= g outside the common site square, either
    branch has advanced past 2g and the other past g. Opposed monotone
    spreads add. Strictly less at the limit proves a near pair by continuity
    (advance both axes by a small amount, the second slightly more).
    """
    shared = [a for a in (path[0][0], path[-1][-1])
              for b in (previous[0][0], previous[-1][-1]) if a == b]
    if len(shared) != 1:
        return {"status": "unresolved", "reason": "no_unique_shared_site"}
    site = shared[0]
    first, nxt = path[0][:2] if path[0][0] == site else path[-1][::-1][:2]
    axis = int(first[0] == nxt[0])
    forward = 1 if nxt[axis] > first[axis] else -1
    end = path[-1][-1] if path[0][0] == site else path[0][0]
    side = 1 if end[1-axis] > site[1-axis] else -1
    a = _project(path, site, axis, forward, side)
    b = _project(previous, site, axis, forward, -side)
    if not a or not b:
        return {"status": "unresolved", "reason": "not_opposed_monotone_branches"}
    g = Fraction(gap)
    if min(a[-1][-1][0], b[-1][-1][0]) <= 2*g:
        return {"status": "unresolved", "reason": "insufficient_axial_span"}
    left = _bounds(_spread(a, 2*g), _spread(b, g))
    right = _bounds(_spread(b, 2*g), _spread(a, g))
    evidence = {"axis": "xy"[axis], "site": list(site), "gap_px": gap,
                "site_half_width_px": 2*gap,
                "transverse_sum_bounds_px": {"current_at_2g": left, "prior_at_2g": right}}
    if min(left[0], right[0]) > gap:
        return {**evidence, "status": "separated"}
    if min(left[1], right[1]) < gap:
        return {**evidence, "status": "too_close"}
    return {**evidence, "status": "unresolved", "reason": "threshold_or_precision"}


def prior_proximity(best, prior, clearance, edge_id):
    """Return one observation per raw warning. Never re-rank or hide it."""
    checks = best["checks"]
    path = segments(best["commands"])
    occurrences = Counter(item[0] for item in prior)
    edges = {key: (commands, width) for key, commands, _, width in prior}
    intersections = set(checks["prior_intersections"])
    rows = []
    budget = _PAIR_LIMIT
    for key in checks["prior_conflicts"]:
        previous, width = edges[key]
        gap = prior_gap(clearance, best["stroke_width"], width, checks["coordinate_margin"])
        if not key or key == edge_id or occurrences[key] != 1:
            reason = "ambiguous_edge"
        elif key in intersections:
            reason = "intersection_warning"
        elif not isfinite(gap) or gap <= 0:
            reason = "invalid_gap"
        elif not budget:
            reason = "proof_budget"
        else:
            budget -= 1
            rows.append({"edge_id": key, **_pair(path, previous, gap)})
            continue
        rows.append({"edge_id": key, "status": "unresolved", "reason": reason})
    return rows
