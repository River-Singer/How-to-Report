"""Inverse construction of outward, monotone DrawingML curvedConnector5s.

Optimize the *encoded* minimum radius for an opposing pair of ports. This
only proposes handles. The router must also verify the actual design, all
obstacles, endpoint strips, marker and page bounds in the original axes.
"""
from __future__ import annotations

from math import isqrt, sqrt

from presentation_curve_geometry import EMU


D = 100_000  # DrawingML adjustment denominator
U = 2 * D
SCALE = 1_000_000  # radius units / logical pixel
MAX_K = 2_147_483_647 - D  # both -k and D+k must fit a signed 32-bit guide
K_LIMIT = 96


def _intervals(x, y, k, r):
    """Ranges of P,Q,S summing to D for handles (P,-k,P+Q).

    Along the source axis the four cubic arms have lengths
    (2P,Q,Q,2S)*x/U EMU. Transverse arms are (k,k,k+D,k+D)*y/U.
    Each obeys R = 3*min(h,v)^2/(4*max(h,v)). Requiring R >= r/SCALE
    gives integer lower and upper limits on each horizontal arm. The
    shared Q must satisfy the larger lower and the smaller upper bound.
    """
    factor = 4 * r * U * EMU

    def low(v):
        return 1 + isqrt((factor*y*v-1) // (3*SCALE*x*x))

    def high(v):
        return 3*SCALE*(y*v)**2 // (factor*x)

    a, b, c, e = low(k), low(k+D), high(k), high(k+D)
    return ((a+1)//2, b, (b+1)//2), (c//2, c, e//2)


def _fit(x, y, k, r):
    lower, upper = _intervals(x, y, k, r)
    if sum(lower) > D or sum(upper) < D or any(a > b for a, b in zip(lower, upper)):
        return None
    # Spend any slack in a stable order, keeping the smallest first handle.
    p, q, s = lower
    s = min(upper[2], D-p-q)
    q = min(upper[1], D-p-s)
    return D-q-s, D-s


def _pivot(x, y):
    """Start close to where the continuous Q and total-width bounds meet.

    The seed is approximate. Only the integer tests below justify a result.
    """
    lo, hi, iterations = 1, MAX_K, 0
    while lo < hi:
        k = (lo+hi)//2
        iterations += 1
        if y**6 * k**4 * (sqrt(k)+3*sqrt(k+D))**6 < (x*U)**6 * (k+D):
            lo = k+1
        else:
            hi = k
    return lo, iterations


def _exclude(x, y, first, last, r):
    """Can all untested k on each side be excluded at radius r?"""
    k = first-1
    # The necessary continuous Q interval is empty on the left when its
    # lower bound exceeds its upper bound. (k+D)/k^4 decreases with k.
    left = k == 0 or (4*r*U*EMU)**3 * (k+D) > (3*SCALE*y)**3 * k**4
    # On the right, all three lower bounds are nondecreasing.
    right = last == MAX_K or sum(_intervals(x, y, last+1, r)[0]) > D
    return left, right


def detour_handles(x, y, *, limit=K_LIMIT):
    """Return two mirrored sets of guides or none, and actual search work.

    x and y are positive integer EMU magnitudes, first along the source
    normal. A certificate excludes the next radius unit in this family only.
    """
    if (any(type(n) is not int or not 1 <= n <= 2_000_000_000*EMU for n in (x, y))
            or type(limit) is not int or not 1 <= limit <= K_LIMIT):
        raise ValueError("invalid inverse spans or search limit")
    k, iterations = _pivot(x, y)
    first = last = k
    max_units = SCALE*x//EMU  # each horizontal arm is shorter than x
    units, calls, pair = 0, 0, None
    while True:
        # Only refine k values that strictly improve the best integer radius.
        trial = _fit(x, y, k, units+1)
        calls += 1
        if trial is not None:
            units += 1
            pair = trial[0], k, trial[1]
            hi = max_units+1
            while hi-units > 1:
                mid = (units+hi)//2
                trial = _fit(x, y, k, mid)
                calls += 1
                if trial is None:
                    hi = mid
                else:
                    units = mid
                    pair = trial[0], k, trial[1]
        left, right = _exclude(x, y, first, last, units+1)
        trials = last-first+1
        if (left and right) or trials == limit:
            break
        if right or (not left and trials % 2):
            first -= 1
            k = first
        else:
            last += 1
            k = last
    work = {
        "encoded_spans_emu": [x, y], "pivot_iterations": iterations,
        "k_trials": trials, "k_limit": limit, "range_k": [first, last],
        "fit_calls": calls, "fit_upper_bound": trials*(1+max_units.bit_length()),
        "optimum_at_scale": left and right,
        "radius_lower_units": units, "radius_scale": SCALE,
    }
    if not pair or not (left and right):
        return (), work
    a, k, b = pair
    return ({"adj1": a, "adj2": -k, "adj3": b},
            {"adj1": D-b, "adj2": D+k, "adj3": D-a}), work
