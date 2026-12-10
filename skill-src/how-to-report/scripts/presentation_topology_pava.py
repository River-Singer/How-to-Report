"""PLE-M05 Bounded Weighted PAVA — Independent Local Coordinate Refiner.

Solves the exact bounded separation-constrained weighted quadratic program:
    min_x  sum_i  a_i * (x_i - t_i)^2
    s.t.   x_{i+1} - x_i >= g_i      for i = 0 .. k-2
           L_i <= x_i <= U_i         for i = 0 .. k-1

Design boundaries (per architecture review):
- Pure Python stdlib, deterministic, O(k) exact PAVA fast-path when transformed
  monotonic bounds are constant (standard shared-canvas layers), and exact
  Dykstra alternating projection onto the isotonic cone & box for general
  per-node custom bounds.
- Strictly an opt-in local coordinate refiner; NEVER replaces Kahn / Barycenter /
  Fenwick / Bounded Adjacent Swap ordering.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

EPS = 1e-9


@dataclass(frozen=True)
class PAVAResult:
    status: str  # "FEASIBLE" | "INFEASIBLE"
    positions: list[float]
    objective: float
    max_gap_violation: float
    max_bound_violation: float
    iterations: int
    reason: str = ""
    optimality_status: str = "OPTIMAL"  # "OPTIMAL" | "FEASIBLE_NOT_CERTIFIED" | "INFEASIBLE"
    kkt_residual: float = 0.0


def _unconstrained_weighted_pava(targets: Sequence[float], weights: Sequence[float]) -> list[float]:
    """Exact O(k) weighted Pool-Adjacent-Violators for non-decreasing z_0 <= ... <= z_{k-1}."""
    # Each block: [start_idx, end_idx, sum_w, sum_wt, value]
    blocks: list[list[float | int]] = []
    for i, (t, w) in enumerate(zip(targets, weights)):
        wf = float(w)
        tf = float(t)
        blocks.append([i, i, wf, wf * tf, tf])
        while len(blocks) >= 2 and float(blocks[-2][4]) > float(blocks[-1][4]) + 1e-15:
            b_right = blocks.pop()
            b_left = blocks[-1]
            sw = float(b_left[2]) + float(b_right[2])
            swt = float(b_left[3]) + float(b_right[3])
            b_left[1] = b_right[1]
            b_left[2] = sw
            b_left[3] = swt
            b_left[4] = swt / sw
    out = [0.0] * len(targets)
    for b in blocks:
        val = float(b[4])
        for idx in range(int(b[0]), int(b[1]) + 1):
            out[idx] = val
    return out


def _clipped_block_pava(
    z_targets: Sequence[float],
    weights: Sequence[float],
    l_mono: Sequence[float],
    u_mono: Sequence[float],
) -> list[float]:
    """Exact O(k) clipped-block PAVA for monotonic box bounds l_0<=...<=l_{k-1}, u_0<=...<=u_{k-1}."""
    # Each block: [start_idx, end_idx, sum_w, sum_wt, clipped_val]
    blocks: list[list[float | int]] = []
    for i, (t, w) in enumerate(zip(z_targets, weights)):
        wf = float(w)
        tf = float(t)
        val = min(float(u_mono[i]), max(float(l_mono[i]), tf))
        blocks.append([i, i, wf, wf * tf, val])
        while len(blocks) >= 2 and float(blocks[-2][4]) > float(blocks[-1][4]) + 1e-15:
            a = int(blocks[-2][0])
            b = int(blocks[-1][1])
            # Adjacent blocks can only merge if their shared constant interval [l_b, u_a] is non-empty
            if float(l_mono[b]) > float(u_mono[a]) + 1e-12:
                break
            b_right = blocks.pop()
            b_left = blocks[-1]
            sw = float(b_left[2]) + float(b_right[2])
            swt = float(b_left[3]) + float(b_right[3])
            raw_mean = swt / sw
            clipped = min(float(u_mono[a]), max(float(l_mono[b]), raw_mean))
            b_left[1] = b_right[1]
            b_left[2] = sw
            b_left[3] = swt
            b_left[4] = clipped
    out = [0.0] * len(z_targets)
    for blk in blocks:
        val = float(blk[4])
        for idx in range(int(blk[0]), int(blk[1]) + 1):
            out[idx] = val
    return out


def _kkt_residual_bounded_isotonic(
    z: Sequence[float],
    z_targets: Sequence[float],
    weights: Sequence[float],
    l_mono: Sequence[float],
    u_mono: Sequence[float],
    *,
    active_tol: float = 1e-7,
) -> float:
    """Exact O(k) necessary-and-sufficient KKT optimality residual for bounded weighted isotonic QP.

    Checks primal feasibility (monotonicity + box bounds) and dual feasibility on every
    maximal constant block [a..b] via exact interval propagation for multipliers mu_r >= 0,
    alpha_i >= 0 (active iff z_i == l_i), beta_i >= 0 (active iff z_i == u_i).
    Returns 0.0 iff z is the exact global optimum.
    """
    k = len(z)
    if k == 0:
        return 0.0
    max_viol = 0.0
    for i in range(k):
        max_viol = max(max_viol, float(l_mono[i]) - float(z[i]), float(z[i]) - float(u_mono[i]))
    for i in range(k - 1):
        max_viol = max(max_viol, float(z[i]) - float(z[i + 1]))

    # Partition into maximal constant blocks (within active_tol)
    i = 0
    while i < k:
        j = i
        while j + 1 < k and abs(float(z[j + 1]) - float(z[i])) <= active_tol:
            j += 1
        # Propagate feasible interval [mu_lo, mu_hi] for prefix dual sum mu_r across r in [i..j]
        mu_lo = 0.0
        mu_hi = 0.0
        for r in range(i, j + 1):
            g_r = float(weights[r]) * (float(z[r]) - float(z_targets[r]))
            mu_lo -= g_r
            mu_hi -= g_r
            if float(z[r]) <= float(l_mono[r]) + active_tol:
                mu_hi = math.inf
            if float(z[r]) >= float(u_mono[r]) - active_tol:
                mu_lo = -math.inf
            if r < j:
                if mu_hi < 0.0:
                    max_viol = max(max_viol, -mu_hi)
                    mu_hi = 0.0
                if mu_lo < 0.0:
                    mu_lo = 0.0
        # End of block requires mu_j == 0 in [mu_lo, mu_hi]
        if mu_lo > 0.0:
            max_viol = max(max_viol, mu_lo)
        if mu_hi < 0.0:
            max_viol = max(max_viol, -mu_hi)
        i = j + 1
    return float(max_viol)


def solve_bounded_weighted_pava(
    targets: Sequence[float],
    weights: Sequence[float],
    min_gaps: Sequence[float],
    lower_bounds: Sequence[float],
    upper_bounds: Sequence[float],
    *,
    max_dykstra_iters: int = 500,
    tol: float = 1e-9,
) -> PAVAResult:
    """Solve min sum_i a_i (x_i - t_i)^2 s.t. x_{i+1}-x_i >= g_i and L_i <= x_i <= U_i."""
    k = len(targets)
    if k == 0:
        return PAVAResult("FEASIBLE", [], 0.0, 0.0, 0.0, 0, optimality_status="OPTIMAL", kkt_residual=0.0)
    if len(weights) != k or len(lower_bounds) != k or len(upper_bounds) != k or len(min_gaps) != max(0, k - 1):
        raise ValueError("Input sequence lengths mismatch for bounded weighted PAVA")
    if any(float(w) <= 0.0 or not math.isfinite(float(w)) for w in weights):
        raise ValueError("All PAVA weights must be finite and strictly positive")

    # 1. Shift coordinates: z_i = x_i - s_i so separation becomes z_0 <= z_1 <= ... <= z_{k-1}
    offsets = [0.0] * k
    for i in range(1, k):
        offsets[i] = offsets[i - 1] + float(min_gaps[i - 1])

    z_targets = [float(targets[i]) - offsets[i] for i in range(k)]
    raw_l = [float(lower_bounds[i]) - offsets[i] for i in range(k)]
    raw_u = [float(upper_bounds[i]) - offsets[i] for i in range(k)]

    # Tighten bounds monotonically: l'_i = max_{j<=i} l_j, u'_i = min_{j>=i} u_j
    l_mono = [0.0] * k
    cur_l = -math.inf
    for i in range(k):
        cur_l = max(cur_l, raw_l[i])
        l_mono[i] = cur_l

    u_mono = [0.0] * k
    cur_u = math.inf
    for i in range(k - 1, -1, -1):
        cur_u = min(cur_u, raw_u[i])
        u_mono[i] = cur_u

    for i in range(k):
        if l_mono[i] > u_mono[i] + 1e-7:
            return PAVAResult(
                status="INFEASIBLE",
                positions=[],
                objective=math.inf,
                max_gap_violation=math.inf,
                max_bound_violation=l_mono[i] - u_mono[i],
                iterations=0,
                reason=f"Empty feasible interval at node {i}: l={l_mono[i]:.3f} > u={u_mono[i]:.3f}",
                optimality_status="INFEASIBLE",
                kkt_residual=math.inf,
            )
        if l_mono[i] > u_mono[i]:
            mid = 0.5 * (l_mono[i] + u_mono[i])
            l_mono[i] = u_mono[i] = mid

    # 2. Fast exact path: constant bounds OR clipped-block PAVA certified by exact O(k) KKT check!
    const_bounds = (
        max(l_mono) - min(l_mono) <= 1e-11
        and max(u_mono) - min(u_mono) <= 1e-11
    )
    if const_bounds or k == 1:
        z_unc = _unconstrained_weighted_pava(z_targets, weights)
        z_sol = [min(u_mono[i], max(l_mono[i], z_unc[i])) for i in range(k)]
        iters = 1
        kkt_res = _kkt_residual_bounded_isotonic(z_sol, z_targets, weights, l_mono, u_mono)
    else:
        z_cand = _clipped_block_pava(z_targets, weights, l_mono, u_mono)
        kkt_cand = _kkt_residual_bounded_isotonic(z_cand, z_targets, weights, l_mono, u_mono)
        if kkt_cand <= max(tol * 10.0, 1e-8):
            z_sol = z_cand
            iters = 1
            kkt_res = kkt_cand
        else:
            # General fallback: Dykstra alternating projections with Birgin-Raydan primal+dual
            # AND exact KKT stopping criterion (NEVER stops prematurely while dual increments move!)
            z_sol = list(z_targets)
            p_iso = [0.0] * k
            p_box = [0.0] * k
            best_z = list(z_cand)
            best_kkt = kkt_cand
            iters = 0
            for it in range(1, max_dykstra_iters + 1):
                iters = it
                y_in = [z_sol[i] + p_iso[i] for i in range(k)]
                y_proj = _unconstrained_weighted_pava(y_in, weights)
                new_p_iso = [y_in[i] - y_proj[i] for i in range(k)]

                z_in = [y_proj[i] + p_box[i] for i in range(k)]
                z_new = [min(u_mono[i], max(l_mono[i], z_in[i])) for i in range(k)]
                new_p_box = [z_in[i] - z_new[i] for i in range(k)]

                primal_diff = max(abs(z_new[i] - z_sol[i]) for i in range(k))
                dual_diff = max(
                    max(abs(new_p_iso[i] - p_iso[i]) for i in range(k)),
                    max(abs(new_p_box[i] - p_box[i]) for i in range(k)),
                )
                z_sol, p_iso, p_box = z_new, new_p_iso, new_p_box

                cur_kkt = _kkt_residual_bounded_isotonic(z_sol, z_targets, weights, l_mono, u_mono)
                if cur_kkt < best_kkt:
                    best_kkt = cur_kkt
                    best_z = list(z_sol)
                if cur_kkt <= max(tol * 10.0, 1e-7) or (primal_diff <= tol and dual_diff <= tol):
                    break
            z_sol = best_z
            kkt_res = best_kkt

    x_sol = [z_sol[i] + offsets[i] for i in range(k)]
    obj = sum(float(weights[i]) * (x_sol[i] - float(targets[i])) ** 2 for i in range(k))
    max_gap_viol = max(
        (max(0.0, float(min_gaps[i]) - (x_sol[i + 1] - x_sol[i])) for i in range(k - 1)),
        default=0.0,
    )
    max_bnd_viol = max(
        (max(0.0, float(lower_bounds[i]) - x_sol[i], x_sol[i] - float(upper_bounds[i])) for i in range(k)),
        default=0.0,
    )
    opt_status = "OPTIMAL" if (kkt_res <= 1e-6 and max_gap_viol <= 1e-6 and max_bnd_viol <= 1e-6) else "FEASIBLE_NOT_CERTIFIED"
    return PAVAResult(
        status="FEASIBLE",
        positions=x_sol,
        objective=round(obj, 9),
        max_gap_violation=max_gap_viol,
        max_bound_violation=max_bnd_viol,
        iterations=iters,
        optimality_status=opt_status,
        kkt_residual=round(kkt_res, 12),
    )


def refine_layered_cross_positions(
    layers: Sequence[Sequence[str]],
    edges: Sequence[tuple[str, str]],
    sizes: dict[str, tuple[float, float] | list[float]],
    *,
    cross_start: float,
    cross_available: float,
    gap: float,
    down: bool = True,
    sweeps: int = 4,
    anchor_weight: float = 0.01,
) -> dict[str, float]:
    """Refine per-layer cross-axis node start coordinates (x if down else y) via Bounded Weighted PAVA.

    Initializes with center-packed coordinates, then performs alternating downward and
    upward sweeps pulling each node's center toward connected neighbors' barycenter while
    strictly enforcing zero overlap (gap) and canvas bounds [cross_start, cross_start + cross_available].
    """
    node_span = {n: float(sizes[n][0] if down else sizes[n][1]) for layer in layers for n in layer}
    # Build adjacency between adjacent/other layers
    preds: dict[str, list[str]] = {n: [] for layer in layers for n in layer}
    succs: dict[str, list[str]] = {n: [] for layer in layers for n in layer}
    for u, v in edges:
        if u in succs and v in preds:
            succs[u].append(v)
            preds[v].append(u)

    # Initial center-packed node centers
    centers: dict[str, float] = {}
    init_centers: dict[str, float] = {}
    for layer in layers:
        total_w = sum(node_span[n] for n in layer) + max(0, len(layer) - 1) * gap
        cur = cross_start + (cross_available - total_w) / 2.0
        for n in layer:
            c = cur + node_span[n] / 2.0
            centers[n] = c
            init_centers[n] = c
            cur += node_span[n] + gap

    def _refine_one_layer(layer: Sequence[str], neighbor_map: dict[str, list[str]], both: bool = False) -> None:
        if not layer:
            return
        targets: list[float] = []
        weights: list[float] = []
        min_gaps: list[float] = []
        lowers: list[float] = []
        uppers: list[float] = []
        for idx, n in enumerate(layer):
            nbs = list(preds[n]) + list(succs[n]) if both else list(neighbor_map[n])
            deg = len(nbs)
            if deg > 0:
                nb_avg = sum(centers[nb] for nb in nbs) / deg
                # Small anchor pull keeps isolated/symmetric clusters balanced near initial center
                t_val = (deg * nb_avg + anchor_weight * init_centers[n]) / (deg + anchor_weight)
                w_val = float(deg) + anchor_weight
            else:
                t_val = init_centers[n]
                w_val = max(0.5, anchor_weight)
            targets.append(t_val)
            weights.append(w_val)
            half_w = node_span[n] / 2.0
            lowers.append(cross_start + half_w)
            uppers.append(cross_start + cross_available - half_w)
            if idx > 0:
                min_gaps.append(0.5 * (node_span[layer[idx - 1]] + node_span[n]) + gap)
        res = solve_bounded_weighted_pava(targets, weights, min_gaps, lowers, uppers)
        if res.status == "FEASIBLE":
            for n, c_new in zip(layer, res.positions):
                centers[n] = c_new

    for s_idx in range(sweeps):
        # Downward pass: align layer r to parents in earlier layers
        for r in range(1, len(layers)):
            _refine_one_layer(layers[r], preds, both=(s_idx >= sweeps - 1))
        # Upward pass: align layer r to children in later layers
        for r in range(len(layers) - 2, -1, -1):
            _refine_one_layer(layers[r], succs, both=(s_idx >= sweeps - 1))

    # Convert center back to box top-left cross coordinate
    return {n: centers[n] - node_span[n] / 2.0 for n in centers}
