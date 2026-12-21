"""Measured, native point values for line, slope and competition-rank charts."""
from itertools import pairwise
import math

from presentation_chart_thinkcell import _label_boxes
from presentation_palette import contrast_ratio, interpolate_scale
from presentation_topology_pava import solve_bounded_weighted_pava
from report_ppt import TemplateInputError


def _obstacles(c):
    """Read finished native marks, including direct leaders and rule halos."""
    boxes = list(_label_boxes(c))
    segments, disks = [], []
    for node in c.node:
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "text":
            continue
        r = float(node.get("stroke-width", 0)) / 2
        if tag == "line":
            a, b = [(float(node.get("x" + i)), float(node.get("y" + i))) for i in ("1", "2")]
            segments.append((a, b, r))
        elif tag == "circle":
            disks.append((float(node.get("cx")), float(node.get("cy")), float(node.get("r")) + r))
        elif tag == "rect":
            x, y, w, h = (float(node.get(k)) for k in ("x", "y", "width", "height"))
            boxes.append((x - r, y - r, x + w + r, y + h + r))
        elif tag == "path":
            # The three chart types emit only open M/L paths. A future
            # curve or filled path needs its own envelope before acceptance.
            tokens = node.get("d", "").split()
            if (len(tokens) % 3 or tokens[:1] != ["M"] or any(op != "L" for op in tokens[3::3])
                    or node.get("fill", "none") != "none"):
                raise TemplateInputError("chart point labels: unsupported path geometry")
            points = [(float(x), float(y)) for x, y in zip(tokens[1::3], tokens[2::3], strict=True)]
            segments.extend((a, b, r) for a, b in pairwise(points))
        else:
            raise TemplateInputError(f"chart point labels: unsupported obstacle {tag}")
    return boxes, segments, disks


def _blocked(left, right, hh, gap, obstacles, band):
    """Forbidden center heights at a fixed horizontal text interval."""
    boxes, segments, disks = obstacles
    for x, y, u, v in boxes:
        if x - gap < right and u + gap > left:
            yield y - hh - gap, v + hh + gap
    mid, hw = (left + right) / 2, (right - left) / 2
    for (x, y), (u, v), radius in segments:
        # Transpose the chart strip clipper. Inflate each segment by its
        # actual stroke, including the endpoints and reference-line halos.
        pad = radius + gap
        span = band(y, x - mid, v, u - mid, hw + pad)
        if span is not None:
            yield span[0] - hh - pad, span[1] + hh + pad
    for x, y, radius in disks:
        dx = max(left - x, x - right, 0.)
        if dx < radius + gap:
            dy = math.sqrt((radius + gap) ** 2 - dx ** 2)
            yield y - hh - dy, y + hh + dy


def _ownership(x, px, py, low, high, disks):
    """Intersect the vertical line with the source marker's Voronoi cell."""
    for u, v, _ in disks:
        dx, dy = u - px, v - py
        limit = (dx * dx + dy * dy) / 2 - dx * (x - px)
        if dy > 0:
            high = min(high, py + limit / dy)
        elif dy < 0:
            low = max(low, py + limit / dy)
        elif limit < 0:
            return math.inf, -math.inf
    return low, high


def _options(c, point, target, bounds, gap, obstacles, band):
    i, px, py, _, _, (before, after) = point
    top, bottom, hh = bounds
    disks = obstacles[2]
    radius = max((r for x, y, r in disks if x == px and y == py), default=None)
    if radius is None:
        raise TemplateInputError("chart point labels require a matching native marker")
    # Keep end values on the clear outside flank. Interior points prefer
    # their own horizontal coordinate, then either side or a small diagonal.
    first, last = i == 0, i + 1 == len(c.data["categories"])
    delta = radius + gap + .5
    left, right = px - after - delta, px + before + delta
    anchors = [px, left, right, px + (before - after) / 2, px - after / 2, px + before / 2]
    if first:
        anchors.insert(0, max(left, c.left + gap + c.policy["line_width_px"] / 2 + before))
    elif last:
        anchors.insert(0, min(right, c.right - gap - after))
    # A sharp trough at the bottom axis can put both immediate flanks
    # inside the incoming or outgoing stroke. Test one further text row
    # on each side, still within the marker's own cell.
    anchors.extend((left - 2 * hh - gap, right + 2 * hh + gap))
    choices = []
    for priority, x in enumerate(dict.fromkeys(anchors)):
        lo, hi = x - before, x + after
        if lo < c.left + gap - 1e-7 or hi > c.right - gap + 1e-7:
            continue
        # Keep the nominal and the asymmetrically padded center local to
        # the same observation. No free-floating values or inferred leaders.
        low, high = max(top, py - 3 * c.size), min(bottom, py + 3 * c.size)
        for center in (x, (lo + hi) / 2):
            low, high = _ownership(center, px, py, low, high, disks)
        if low > high:
            continue
        blocked = sorted(_blocked(lo, hi, hh, gap, obstacles, band))
        for start, stop in blocked + [(high, math.inf)]:
            if start >= low:
                y = min(max(low, target), start, high)
                choices.append(((priority, abs(y - target), y), x, y, (lo, y - hh, hi, y + hh)))
            low = max(low, stop)
            if low > high:
                break
    return sorted(choices)


def _place(options, gap):
    """Forward-check the most constrained point first, with a fixed search cap."""
    remaining = 2048
    result = {}

    def solve(pending):
        nonlocal remaining
        if not pending:
            return True
        index = min(pending, key=lambda k: (len(pending[k]), k))
        for _, x, y, (a, b, u, v) in pending[index]:
            if not remaining:
                return False
            remaining -= 1

            def clear(candidate):
                left, top, right, bottom = candidate[-1]
                return max(a - right, left - u, b - bottom, top - v) >= gap - 1e-7

            rest = {k: [choice for choice in group if clear(choice)]
                    for k, group in pending.items() if k != index}
            if all(rest.values()) and solve(rest):
                result[index] = (x, y)
                return True
        return False

    if not solve(options):
        reason = "bounded search exhausted" if not remaining else "no clear position near the data point"
        raise TemplateInputError(f"chart point labels exceed chart capacity ({reason}); enlarge the container")
    return result


def _ink(color):
    """Retain the series hue while restoring small-text contrast on white."""
    if contrast_ratio(color, "#FFFFFF") >= 4.5:
        return color
    for i in range(1, 17):
        ink = interpolate_scale([color, "#000000"], i, 0, 16)
        if contrast_ratio(ink, "#FFFFFF") >= 4.5:
            return ink
    return "#000000"


def draw_point_values(c, points, band):
    """Assign all labels or reject the chart, keeping values and marks intact."""
    obstacles = _obstacles(c)
    hh = .65 * c.size
    gap = max(3., .2 * c.size)
    top = c.y + hh + gap
    bottom = c.bottom - hh - gap - c.policy["line_width_px"] / 2
    if top > bottom:
        raise TemplateInputError("chart point labels exceed chart capacity; enlarge the container")
    groups = {}
    for index, point in enumerate(points):
        groups.setdefault(point[0], []).append(index)
    options = {}
    for group in groups.values():
        # A common target spacing keeps labels ordered at close endpoints.
        group.sort(key=lambda j: points[j][2])
        ys = [points[j][2] for j in group]
        n = len(ys)
        fit = solve_bounded_weighted_pava(ys, [1.] * n, [2 * hh + gap] * (n - 1), [top] * n, [bottom] * n)
        targets = fit.positions if fit.status == "FEASIBLE" else ys
        for j, target in zip(group, targets, strict=True):
            options[j] = _options(c, points[j], target, (top, bottom, hh), gap, obstacles, band)
    positions = _place(options, gap)
    for index, (_, _, _, value, color, _) in enumerate(points):
        x, y = positions[index]
        c.text(value, x, y + .35 * c.size, "middle", _ink(color))
