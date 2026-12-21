"""Measured native network geometry, preserving node and link emission order."""
from functools import lru_cache
from itertools import combinations, pairwise
import math

from report_ppt import TemplateInputError


_RADIUS = 9


@lru_cache(maxsize=128)
def _orders(n, pairs):
    """Rank a bounded set of circular embeddings by chord intersections."""
    original = tuple(range(n))
    neighbors = [set() for _ in original]
    for i, j in pairs:
        neighbors[i].add(j)
        neighbors[j].add(i)

    def score(order):
        rank = {node: i for i, node in enumerate(order)}
        chords = [sorted((rank[i], rank[j])) for i, j in pairs]
        crossings = sum(a < c < b < d or c < a < d < b for (a, b), (c, d) in combinations(chords, 2))
        # On ties prefer shorter paths around the circumference and then
        # the original order. No node, edge, or category array is reordered.
        return crossings, sum(min(b - a, n - b + a) for a, b in chords), order

    seeds = {original}
    for root in original:
        seen = set()
        order = []

        def visit(i):
            if i not in seen:
                seen.add(i)
                order.append(i)
                for j in sorted(neighbors[i]):
                    visit(j)

        visit(root)
        for i in original:
            visit(i)
        k = order.index(0)
        ring = tuple(order[k:] + order[:k])
        seeds.add(min(ring, ring[:1] + ring[:0:-1]))
    ranked = sorted(map(score, seeds))
    # Adjacent swaps can reduce crossings even when no traversal is planar.
    # Try at most two rounds, each with fewer than n swaps.
    for _ in range(2):
        if not ranked[0][0]:
            break
        ring = ranked[0][-1]
        swaps = [ring[:i] + (ring[i + 1], ring[i]) + ring[i + 2:] for i in range(1, n - 1)]
        improved = min(map(score, swaps))
        if improved >= ranked[0]:
            break
        ranked.insert(0, improved)
    return tuple(dict.fromkeys([r[-1] for r in ranked[:2]] + [original]))


def _lanes(nodes, links):
    """Separate repeated undirected pairs inside the unchanged marker disks."""
    index = {node["id"]: i for i, node in enumerate(nodes)}
    maximum = max(edge["value"] for edge in links)
    lanes = []
    groups = {}
    for i, edge in enumerate(links):
        source, target = index[edge["source"]], index[edge["target"]]
        groups.setdefault(tuple(sorted((source, target))), []).append(i)
        lanes.append((source, target, 1 + 8 * (edge["value"] / maximum), 0.))
    for (a, b), group in groups.items():
        if len(group) == 1:
            continue
        # Keep half a pixel beneath the marker at both outer ports.
        ink = sum(lanes[i][2] for i in group)
        gap = min(2., (2 * _RADIUS - 1 - ink) / (len(group) - 1))
        if gap < 1.5:
            raise TemplateInputError(
                f"network links {nodes[a]['id']!r} and {nodes[b]['id']!r}: parallel strokes exceed the node diameter")
        span = ink + gap * (len(group) - 1)
        offset = -span / 2
        for i in group:
            u, v, width, _ = lanes[i]
            # Reverse links use the same physical normal as forward links.
            lanes[i] = u, v, width, (offset + width / 2) * (1 if u < v else -1)
            offset += width + gap
    return tuple(sorted(groups)), lanes


def _positions(order, cx, cy, rx, ry, phase):
    n = len(order)
    if n == 2:
        unit = [(-1., 0.), (1., 0.)] if phase == 0 else [(0., -1.), (0., 1.)]
    else:
        angles = [math.pi + math.tau * (i + phase) / n for i in range(n)]
        unit = [(math.cos(a), math.sin(a)) for a in angles]
    positions = [(cx, cy)] * n
    for i, (x, y) in zip(order, unit, strict=True):
        positions[i] = cx + rx * x, cy + ry * y
    return positions


def _segments(points, lanes, gap):
    if any(math.dist(a, b) < 2 * _RADIUS + gap for a, b in combinations(points, 2)):
        return None
    result = []
    for i, j, width, offset in lanes:
        x, y = points[i]
        u, v = points[j]
        length = math.hypot(u - x, v - y)
        dx, dy = (u - x) / length, (v - y) / length
        x, y = x - offset * dy, y + offset * dx
        u, v = u - offset * dy, v + offset * dx
        for index, (a, b) in enumerate(points):
            if index in (i, j):
                continue
            t = max(0., min(length, (a - x) * dx + (b - y) * dy))
            if math.hypot(a - x - t * dx, b - y - t * dy) < _RADIUS + width / 2 + gap:
                return None
        result.append(((x, y), (u, v), width))
    return result


def _labels(points, lines, spans, bounds, size, gap, cells, center):
    """A padded label box must lie entirely in its own nearest-node cell."""
    left, top, right, bottom = bounds
    cx, cy = (left + right) / 2, (top + bottom) / 2
    cells_by_node = cells({"bounds": bounds, "sites": [{"point": p} for p in points]})
    marks = [([(a, b)], width / 2) for a, b, width in lines]
    disks = [(x, y, _RADIUS) for x, y in points]
    labels = []
    for i, (x, y) in enumerate(points):
        before, after = spans[i]
        hw, hh = (before + after) / 2 + gap, .65 * size + gap
        # Prefer the outside, immediately next to the node. Limit displacement
        # even when this is a sparse graph with a large Voronoi cell.
        dx, dy = (x - cx) / (right - left), (y - cy) / (bottom - top)
        if not (dx or dy):
            # A near-zero ellipse radius can round a node onto the center
            # after translating the frame. Try the next phase or scale.
            return None
        reach = min((half + _RADIUS + .5) / abs(v) for half, v in ((hw, dx), (hh, dy)) if v)
        target = x + dx * reach, y + dy * reach
        mx, my = 2 * hw + _RADIUS + size, 2 * hh + _RADIUS + size
        frame = max(left, x - mx), max(top, y - my), min(right, x + mx), min(bottom, y + my)
        poly = cells_by_node[i]
        region = {i: list(pairwise(poly + poly[:1]))}
        result = center(target, frame, hw, hh, i, region, marks, disks)
        if result is None:
            return None
        labels.append((result[0] - (after - before) / 2, result[1] + .35 * size))
    return labels


def draw_network(c, nodes, links, label_span, cells, center):
    """Try at most three orders, two ellipse scales and three phase angles."""
    size = c.size
    pad, gap = .5 * size, max(3., .2 * size)
    # The note strip was reserved by the caller. Cartesian tick/legend
    # margins are irrelevant here, but explicit chrome still owns its rows.
    top = c.y + (2 * size if c.title or c.scenario else pad)
    if c.options.get("y_label"):
        top = max(top, c.top)
    bottom = c.bottom if c.options.get("x_label") else c.y + c.h - pad
    bounds = c.x + pad, top, c.x + c.w - pad, bottom
    cx, cy = c.x + c.w / 2, (top + bottom) / 2
    if any(len(node["label"].splitlines()) > 1 for node in nodes):
        raise TemplateInputError("network labels require one complete line per node")
    spans = [label_span(c, node["label"]) for node in nodes]
    pairs, lanes = _lanes(nodes, links)
    # Prefer enough room for an outward label on each side. In tighter
    # frames allow tangential placement and let the clearance test decide.
    scales = [(max(map(sum, spans)) + 2 * gap + 1, 1.3 * size + 2 * gap + 1), (gap, gap)]
    for order in _orders(len(nodes), pairs):
        for mx, my in scales:
            rx, ry = c.w / 2 - pad - _RADIUS - mx, (bottom - top) / 2 - _RADIUS - my
            if min(rx, ry) <= math.ulp(max(c.w, c.h)):
                continue
            phases = (0., .25, .5) if len(nodes) > 2 else ((0., .5) if rx >= ry else (.5, 0.))
            for phase in phases:
                points = _positions(order, cx, cy, rx, ry, phase)
                lines = _segments(points, lanes, gap)
                if lines is None:
                    continue
                labels = _labels(points, lines, spans, bounds, size, gap, cells, center)
                if labels is None:
                    continue
                for a, b, width in lines:
                    c.line(*a, *b, c.colors[3], width)
                for i, (x, y) in enumerate(points):
                    c.circle(x, y, _RADIUS, c.colors[i % 6])
                for node, (x, y) in zip(nodes, labels, strict=True):
                    c.text(node["label"], x, y, "middle")
                return
    raise TemplateInputError("network: no clear placement for all nodes, labels and links; enlarge the chart")
