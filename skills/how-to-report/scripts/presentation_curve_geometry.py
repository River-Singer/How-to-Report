"""Geometry for computed topology edges. Rectangles here use closed (l,t,r,b).

Everything is in page pixels except the integer certificate for freeform cubics.
Only M/L/C paths with a single subpath are used. A segment holds its 2 or 4
points, including the initial point. No sampling decisions are used for safety.
"""
from __future__ import annotations

from math import copysign, dist, inf, isfinite, nextafter, sqrt, ulp

from presentation_route_ir import PORT_OUTWARD_NORMAL as NORMALS

EMU = 9525


def coordinate_margin(area, adjustments=None):
    """Reserve preview rounding, normal EMU rounding and handle amplification."""
    # Round outward. Otherwise an exact decimal contact such as 36.02 - 6.02
    # can spuriously clear a line at y=30.
    ratio = max(map(abs, (adjustments or {}).values()), default=0)/100000
    return .02 + 16*ulp(max(map(abs, area))) + ratio/EMU


def delta(a, b):
    return a[0] - b[0], a[1] - b[1]


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1]


def cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def _mid(a, b):
    return (a[0]+b[0])/2, (a[1]+b[1])/2


def encoded_span(start, end):
    """Signed connector extents after SVG formatting and EMU quantization."""
    return tuple(round(round(b-a, 8)*EMU) for a, b in zip(start, end))


def native_commands(start, end, preset, adjustments, rotation=0):
    """Evaluate curvedConnector2..5 after integer adjustments and axis flips.

    In page coordinates, a 90 degree clockwise turn exchanges the two axes
    with local delta (dy,-dx). Using signed spans applies both reflections,
    so adjusted corners outside the endpoint rectangle retain their sign.
    """
    commands = [["M", *start]]
    if preset == "line":
        return [*commands, ["L", *end]]
    if rotation not in (0, 90) or preset not in (
            "curvedConnector2", "curvedConnector3", "curvedConnector4", "curvedConnector5"):
        raise ValueError("unsupported native curve or rotation")
    axis = int(rotation == 90)
    a, b = start[axis], start[1-axis]
    x, y = end[axis], end[1-axis]
    count = int(preset[-1])
    def point(u, v):
        return (v, u) if axis else (u, v)

    u = a + (x-a)*adjustments.get("adj1", 50000)/100000 if count > 2 else x
    v = b + (y-b)*adjustments.get("adj2", 50000)/100000 if count > 3 else y
    w = a + (x-a)*adjustments.get("adj3", 50000)/100000 if count > 4 else x
    corners = [point(u, b), point(u, v), point(w, v), point(w, y)][:count-1]
    p = start
    for i, corner in enumerate(corners):
        q = _mid(corner, corners[i+1]) if i+1 < len(corners) else end
        commands.append(["C", *_mid(p, corner), *_mid(corner, q), *q])
        p = q
    return commands


def segments(commands):
    """Return the connected segments of a bounded single open path."""
    if not isinstance(commands, (list, tuple)) or not 2 <= len(commands) <= 257:
        raise ValueError("expected an open M/L/C path with 1..256 segments")
    result = []
    last = None
    for i, command in enumerate(commands):
        expected = (("L", 3), ("C", 7)) if i else (("M", 3),)
        if (not isinstance(command, (list, tuple)) or not command
                or (command[0], len(command)) not in expected
                or any(type(n) not in (float, int) or not -1e9 <= n <= 1e9 for n in command[1:])):
            raise ValueError("invalid open path or coordinate")
        points = tuple(zip(command[1::2], command[2::2]))
        if last is not None:
            result.append((last, *points))
        last = points[-1]
    return result


def normals_ok(path, from_port, to_port):
    """Strictly positive velocity at endpoints, G1 and no reversal at joins."""
    previous = NORMALS[from_port]
    for segment in path:
        first = delta(segment[1], segment[0])
        if cross(previous, first) or dot(previous, first) <= 0:
            return False
        previous = delta(segment[-1], segment[-2])
    target = NORMALS[to_port]
    return not cross(previous, target) and dot(previous, target) < 0


def native_radius(segment):
    """Exact minimum for the orthogonal midpoint construction above.

    After sign changes, the two arm lengths are u,v. The squared speed
    divided by 9/4 is u²(1-t²)² + v²(2t-t²)² >= min(u,v)². The curvature
    numerator is proportional to 1-t+t² <= 1. Both bounds are attained
    at the endpoint with the shorter arm. Zero arms are nonregular.
    """
    if len(segment) == 2:
        return None
    u, v = sorted(map(abs, delta(segment[-1], segment[0])))
    return (3*u*u)/(4*v) if u else 0.


def certified_radius(segment, required):
    """Prove a radius lower bound for an EMU-rounded general cubic.

    The derivative belongs to the hull of the three D vectors, its derivative
    to the hull of the two E vectors. Distance to the D box lower bounds speed.
    max |Di x Ej| bounds the curvature numerator. A subdivision multiplies
    the integer denominator by 8, keeping all comparisons exact. Zero means
    unproved or failed, None means a regular straight segment.
    """
    if len(segment) == 2:
        return None
    controls = tuple((round(x*EMU), round(y*EMU)) for x, y in segment)
    num, den = required.as_integer_ratio()
    limit = inf
    stack = [(controls, EMU, 0)]
    visited = 0
    while stack:
        points, unit, depth = stack.pop()
        visited += 1
        d = [(3*(q[0]-p[0]), 3*(q[1]-p[1])) for p, q in zip(points, points[1:])]
        e = [(2*(q[0]-p[0]), 2*(q[1]-p[1])) for p, q in zip(d, d[1:])]
        speed2 = sum(max(0, min(values), -max(values))**2 for values in zip(*d))
        numerator = max(abs(cross(a, b)) for a in d for b in e)
        if speed2 and speed2**3 * den**2 >= (num*numerator*unit)**2:
            if numerator:
                value = sqrt(speed2**3) / (numerator*unit)
                limit = min(limit, max(required, nextafter(value, 0)))
            continue
        # An endpoint witness can disprove the requirement immediately.
        if (depth >= 14 or visited >= 4096 or any(
                not dot(d[i], d[i]) or dot(d[i], d[i])**3 * den**2
                < (num*cross(d[i], e[i])*unit)**2 for i in (0, -1))):
            return 0.
        left, right = [], []
        for a, b, c, f in zip(*points):
            mid = a+3*b+3*c+f
            left.append((8*a, 4*(a+b), 2*(a+2*b+c), mid))
            right.append((mid, 2*(b+2*c+f), 4*(c+f), 8*f))
        stack.extend([(tuple(zip(*left)), unit*8, depth+1),
                      (tuple(zip(*right)), unit*8, depth+1)])
    return limit if isfinite(limit) else None


def split(segment):
    if len(segment) == 2:
        m = _mid(*segment)
        return (segment[0], m), (m, segment[-1])
    a, b, c, d = segment
    e, f, g = _mid(a, b), _mid(b, c), _mid(c, d)
    h, i = _mid(e, f), _mid(f, g)
    m = _mid(h, i)
    return (a, e, h, m), (m, i, g, d)


def _extrema(a, b, c, d):
    # Stable quadratic formula for roots of the derivative divided by 3.
    lo, hi = min(a, d), max(a, d)
    if lo <= b <= hi and lo <= c <= hi:
        return lo, hi
    u, v, w = b-a, c-b, d-c
    k, h = u-2*v+w, v-u
    disc = h*h-k*u
    if disc >= 0:
        q = -h - copysign(sqrt(disc), h)
        for t in (q/k if k else 0, u/q if q else 0):
            if 0 < t < 1:
                s = 1-t
                x = s**3*a + 3*s*t*(s*b+t*c) + t**3*d
                lo, hi = min(lo, x), max(hi, x)
    return lo, hi


def bounds(path):
    """Tight centreline bounds as [x,y,width,height], including inner extrema."""
    axes = []
    for axis in (0, 1):
        lo = hi = path[0][0][axis]
        for segment in path:
            if len(segment) == 4:
                a, b = _extrema(*(p[axis] for p in segment))
            else:
                a = b = segment[-1][axis]
            lo, hi = min(lo, a), max(hi, b)
        axes.append((lo, hi-lo))
    return [axes[0][0], axes[1][0], axes[0][1], axes[1][1]]


def length(path):
    """Deterministic arc-length estimate used only for ranking."""
    total = 0.
    for segment in path:
        stack = [(segment, 0)]
        while stack:
            part, depth = stack.pop()
            chord = dist(part[0], part[-1])
            hull = sum(dist(p, q) for p, q in zip(part, part[1:]))
            if hull-chord <= .04 or depth == 6:
                total += (chord+hull)/2
            else:
                stack.extend((piece, depth+1) for piece in split(part))
    return total


def padded(frame, margin=0):
    x, y, w, h = frame
    return x-margin, y-margin, x+w+margin, y+h+margin


def disjoint(a, b, gap=0):
    return (a[2]+gap < b[0] or b[2]+gap < a[0]
            or a[3]+gap < b[1] or b[3]+gap < a[1])


def _box(points):
    x, y = zip(*points)
    return min(x), min(y), max(x), max(y)


def _line_hits(a, b, box):
    lo, hi = 0., 1.
    for i in (0, 1):
        step = b[i]-a[i]
        if step:
            u, v = (box[i]-a[i])/step, (box[i+2]-a[i])/step
            lo, hi = max(lo, min(u, v)), min(hi, max(u, v))
            if lo > hi:
                return False
        elif not box[i] <= a[i] <= box[i+2]:
            return False
    return True


def hits_box(segment, box):
    """Convex-hull subdivision against a closed box. Uncertainty blocks."""
    return box_contact(segment, box) is not False


def box_contact(segment, box) -> bool | None:
    """Keep an exhausted intersection test separate from a witnessed contact."""
    if len(segment) == 2:
        return _line_hits(*segment, box)
    stack = [(segment, 0)]
    visited = 0
    while stack:
        part, depth = stack.pop()
        if disjoint(_box(part), box):
            continue
        visited += 1
        if any(box[0] <= x <= box[2] and box[1] <= y <= box[3]
               for x, y in (part[0], part[-1])):
            return True
        if depth >= 22 or visited >= 256:
            return None
        stack.extend((piece, depth+1) for piece in split(part))
    return False


def leaves_node(path, port, node, margin):
    """Exempt only the first contact in the outward port strip.

    The initial tangent is checked separately. While inside the strip require
    monotone outward travel, no lateral drift beyond its half width, and a
    proven exit through the outer face. All remaining pieces avoid this node.
    """
    axis = int(port in ("top", "bottom"))
    sign = NORMALS[port][axis]
    origin = path[0][0]
    box = padded(node, margin)
    outer = box[axis+2 if sign > 0 else axis]
    stack = [(s, 0) for s in reversed(path)]
    while stack:
        segment, depth = stack.pop()
        if sign*(segment[0][axis]-outer) > 0:
            return not hits_box(segment, box) and not any(hits_box(s, box) for s, _ in stack)
        if all(sign*(p[axis]-q[axis]) >= 0 for q, p in zip(segment, segment[1:])):
            if all(abs(p[1-axis]-origin[1-axis]) <= margin for p in segment):
                if sign*(segment[-1][axis]-outer) > 0:
                    return not any(hits_box(s, box) for s, _ in stack)
                continue
        if depth >= 18 or abs(segment[0][1-axis]-origin[1-axis]) > margin:
            return False
        a, b = split(segment)
        stack.extend(((b, depth+1), (a, depth+1)))
    return False


def _contact(a, b, gap, shared, budget, site_radius=0):
    """Pair independent curve parameters. Unresolved near contacts count."""
    # Axis-aligned lines are common in deep graphs. Their square expansion
    # is exactly one closed rectangle, with no pair subdivision needed.
    if not shared:
        for line, other in ((a, b), (b, a)):
            if len(line) != 2:
                continue
            (x, y), (u, v) = line
            if x != u and y != v:
                continue
            box = (min(x, u)-gap, min(y, v)-gap, max(x, u)+gap, max(y, v)+gap)
            if disjoint(_box(other), box):
                return False
            # A full-height or full-width barrier requires only bracketing.
            i = int(x == u)
            if all(box[i] <= p[i] <= box[i+2] for p in other):
                lo, hi = sorted((other[0][1-i], other[-1][1-i]))
                if lo <= box[3-i] and hi >= box[1-i]:
                    return True
            return hits_box(other, box)
    stack = [(a, b, 0)]
    while stack:
        u, v, depth = stack.pop()
        box, other = _box(u), _box(v)
        if disjoint(box, other, gap):
            continue
        if shared and any(all(max(abs(x-p[0]), abs(y-p[1])) <= site_radius
                              for x, y in (*u, *v)) for p in shared):
            continue
        budget[0] -= 1
        if budget[0] < 0 or depth >= 26:
            return True
        size = max(box[2]-box[0], box[3]-box[1])
        other_size = max(other[2]-other[0], other[3]-other[1])
        if max(size, other_size) <= max(.025, gap/3):
            return True
        if other_size > size:
            u, v = v, u
        stack.extend((piece, v, depth+1) for piece in split(u))
    return False


def path_conflict(path, previous, gap, *, site_radius=None):
    """Conservative proximity, counting once per earlier edge.

    Ignore only small boxes about an exactly shared site. Pairs outside them
    are checked even when the edges share both endpoints.
    """
    shared = tuple(p for p in (path[0][0], path[-1][-1])
                   if p in (previous[0][0], previous[-1][-1]))
    if path == previous:
        return True
    budget = [512]
    for a in path:
        for b in previous:
            if _contact(a, b, gap, shared, budget, 2*gap if site_radius is None else site_radius):
                return True
    return False


def simple_path(path):
    """Reject loops. Each piece and adjacent pair must have a monotone axis.

    For a cubic this test uses its derivative control hull, rejecting even
    ambiguous local reversals. Disjoint non-neighbours are verified separately.
    """
    for i, a in enumerate(path):
        if len(a) == 4 and not any(
                all(k >= 0 for k in values) and any(values)
                or all(k <= 0 for k in values) and any(values)
                for values in zip(*(delta(q, p) for p, q in zip(a, a[1:])))):
            return False
        if i:
            tangent = delta(a[1], a[0])
            if any(dot(delta(q, p), tangent) < 0 for part in (path[i-1], a)
                   for p, q in zip(part, part[1:])):
                return False
        for j in range(i-1):
            if _contact(a, path[j], 0, (), [128]):
                return False
    return True
