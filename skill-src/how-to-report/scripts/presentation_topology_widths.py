"""Bounded width reflow for measured tree and layered native nodes.

In a downward layout a row is a rank and every node is one column.
In a rightward layout all ranks share a row, each rank is a column of
stacked nodes. A column has one sampled width for its auto-sized members.
Explicit node dimensions and all gaps are fixed.
"""
from __future__ import annotations

from presentation_curve_geometry import EMU


_STEPS = 8
MAX_PROBES = 3*_STEPS+1


def _widths(minimum, preferred, share, maximum):
    # Sample more closely around the preferred width and the fair share,
    # keeping both exact boundaries even when a slot is fractional.
    anchors = sorted({minimum, min(maximum, max(minimum, preferred)), share, maximum})
    widths = set(anchors)
    for a, b in zip(anchors, anchors[1:]):
        widths.update(a+(b-a)*i/_STEPS for i in range(1, _STEPS))
    # Reject probes that collapse in DrawingML before node_size validates
    # the author fields. An exhausted row is a fit failure, not bad input.
    return sorted(w for w in widths if 0 < w <= maximum and round(w*EMU) > 0)


def _pack(profiles, budget, preferred, epsilon):
    """Minimize peak height over the measured discrete profiles.

    At fixed height each column may use its narrowest admissible width.
    Total required width is then nonincreasing as the height cap rises.
    No monotonicity assumption about actual text wrapping is needed.
    """
    heights = sorted({h for column in profiles for _, h in column})
    lo, hi = 0, len(heights)
    while lo < hi:
        mid = (lo+hi)//2
        needed = sum(next((w for w, h in column if h <= heights[mid]), float("inf"))
                     for column in profiles)
        if needed <= budget + epsilon:
            hi = mid
        else:
            lo = mid+1
    if lo == len(heights):
        return None
    eligible = [[w for w, h in column if h <= heights[lo]] for column in profiles]
    minimum = sum(widths[0] for widths in eligible)
    # Share remaining space towards the original width, snapping down
    # to a previously measured option. Do not synthesize an untested fit.
    shares = [max(0, preferred-widths[0]) for widths in eligible]
    scale = min(1., max(0., budget-minimum)/sum(shares)) if any(shares) else 0.
    chosen = [max(w for w in widths if w <= widths[0]+scale*extra)
              for widths, extra in zip(eligible, shares)]
    return chosen, heights[lo]


def fit_widths(*, layers, down, fixed, width, height, preferred, node_gap, layer_gap,
               measure, evidence, epsilon):
    """Return only auto widths. measure(node_id, width) gives height or None."""
    rows = [[(n,) for n in layer] for layer in layers] if down else [layers]
    result = {}
    row_heights = []
    evidence.update(method="measured column widths, minimum row height",
                    preferred_width_px=preferred, max_probes_per_auto_node=MAX_PROBES,
                    probes=0, status="SEARCH_INCOMPLETE")
    for row in rows:
        budget = width-(len(row)-1)*(node_gap if down else layer_gap)
        minima = [max((fixed[n][0] for n in col if n in fixed), default=0) for col in row]
        spare = budget-sum(minima)
        if spare < -epsilon:
            return None
        auto = [[n for n in col if n not in fixed] for col in row]
        share = max(0., spare)/max(1, sum(map(bool, auto)))
        profiles = []
        for members, floor, group in zip(row, minima, auto):
            fixed_height = sum(fixed[n][1] for n in members if n in fixed)+(len(members)-1)*node_gap
            options = []
            if group:
                for w in _widths(floor, preferred, floor+share, floor+max(0., spare)):
                    h = fixed_height
                    for n in group:
                        evidence["probes"] += 1
                        measured = measure(n, w)
                        if measured is None:
                            break
                        h += measured
                    else:
                        options.append((w, h))
            else:
                options.append((floor, fixed_height))
            if not options:
                return None
            profiles.append(options)
        selection = _pack(profiles, budget, preferred, epsilon)
        if selection is None:
            return None
        chosen, row_height = selection
        row_heights.append(row_height)
        for group, value in zip(auto, chosen):
            result.update(dict.fromkeys(group, value))
    if sum(row_heights)+(len(rows)-1)*layer_gap > height + epsilon:
        return None
    evidence.update(status="REFLOWED", widths_px=result, row_heights_px=row_heights)
    return result
