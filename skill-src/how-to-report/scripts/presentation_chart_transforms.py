#!/usr/bin/env python3
"""Layer 1 — Pure Statistical & Conservation Transforms for HTR Charts (Zero SVG).

Separates mathematical transforms from coordinate-frame layout and SVG rendering:
  1. Fritsch–Carlson monotone cubic Hermite spline (PCHIP) bin-coordinate mapping
     `v(u)` and its continuous positive Jacobian `dv/du > 0` for non-uniform
     histogram `bin_edges`, eliminating discontinuous step sawtooth cliffs in
     `normal` / `lognormal` / `kde` density overlays.
  2. Exact flow-conservation diagnostics for Sankey / balance charts.

Pure Python 3.10+ standard library only.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import statistics
from typing import Sequence


@dataclass(frozen=True)
class PchipBinMapping:
    """Monotone C^1 cubic spline mapping uniform bin coordinate u in [0, m] -> value v."""

    edges: tuple[float, ...]
    slopes: tuple[float, ...]

    @property
    def n_bins(self) -> int:
        return len(self.edges) - 1

    def value_at(self, u: float) -> float:
        m = self.n_bins
        if u <= 0.0:
            return self.edges[0]
        if u >= float(m):
            return self.edges[-1]
        k = min(m - 1, max(0, int(math.floor(u))))
        t = u - k
        t2 = t * t
        t3 = t2 * t
        h00 = 2.0 * t3 - 3.0 * t2 + 1.0
        h10 = t3 - 2.0 * t2 + t
        h01 = -2.0 * t3 + 3.0 * t2
        h11 = t3 - t2
        return (
            h00 * self.edges[k]
            + h10 * self.slopes[k]
            + h01 * self.edges[k + 1]
            + h11 * self.slopes[k + 1]
        )

    def jacobian_at(self, u: float) -> float:
        """Continuous strictly positive derivative dv/du across all bin boundaries."""
        m = self.n_bins
        uc = min(float(m), max(0.0, float(u)))
        k = min(m - 1, max(0, int(math.floor(uc))))
        t = uc - k
        t2 = t * t
        dh00 = 6.0 * t2 - 6.0 * t
        dh10 = 3.0 * t2 - 4.0 * t + 1.0
        dh01 = -6.0 * t2 + 6.0 * t
        dh11 = 3.0 * t2 - 2.0 * t
        dv = (
            dh00 * self.edges[k]
            + dh10 * self.slopes[k]
            + dh01 * self.edges[k + 1]
            + dh11 * self.slopes[k + 1]
        )
        return max(1e-9, dv)

    def u_of(self, v: float) -> float:
        """Exact monotone inverse u(v) in [0, m] via bracketed bisection."""
        fv = float(v)
        if fv <= self.edges[0]:
            return 0.0
        if fv >= self.edges[-1]:
            return float(self.n_bins)
        lo_idx = 0
        hi_idx = self.n_bins - 1
        for k in range(self.n_bins):
            if self.edges[k] <= fv <= self.edges[k + 1]:
                lo_idx = k
                hi_idx = k
                break
        a = float(lo_idx)
        b = float(hi_idx + 1)
        for _ in range(32):
            mid = 0.5 * (a + b)
            if self.value_at(mid) < fv:
                a = mid
            else:
                b = mid
        return 0.5 * (a + b)


def build_pchip_bin_mapping(edges: Sequence[float]) -> PchipBinMapping:
    """Construct a Fritsch–Carlson monotone cubic spline over strictly increasing bin edges."""
    pts = tuple(float(e) for e in edges)
    m = len(pts) - 1
    if m < 1:
        raise ValueError("build_pchip_bin_mapping requires at least 2 bin edges")
    deltas = [pts[k + 1] - pts[k] for k in range(m)]
    if any(d <= 0.0 for d in deltas):
        raise ValueError("bin_edges must be strictly increasing")
    if m == 1:
        return PchipBinMapping(edges=pts, slopes=(deltas[0], deltas[0]))

    # Harmonic mean interior tangents (strictly positive & shape-preserving on uniform u step = 1)
    d = [0.0] * (m + 1)
    for k in range(1, m):
        d[k] = (2.0 * deltas[k - 1] * deltas[k]) / (deltas[k - 1] + deltas[k])

    # One-sided clamped endpoint slopes
    d0 = 1.5 * deltas[0] - 0.5 * d[1]
    d[0] = max(0.25 * deltas[0], min(3.0 * deltas[0], d0))
    dm = 1.5 * deltas[m - 1] - 0.5 * d[m - 1]
    d[m] = max(0.25 * deltas[m - 1], min(3.0 * deltas[m - 1], dm))

    # Enforce Fritsch–Carlson monotonicity radius alpha^2 + beta^2 <= 9
    for k in range(m):
        alpha = d[k] / deltas[k]
        beta = d[k + 1] / deltas[k]
        r2 = alpha * alpha + beta * beta
        if r2 > 9.0:
            tau = 3.0 / math.sqrt(r2)
            d[k] = tau * alpha * deltas[k]
            d[k + 1] = tau * beta * deltas[k]

    return PchipBinMapping(edges=pts, slopes=tuple(d))


def is_non_uniform_edges(edges: Sequence[float], *, rtol: float = 0.05) -> bool:
    if len(edges) < 3:
        return False
    widths = [float(edges[i + 1]) - float(edges[i]) for i in range(len(edges) - 1)]
    lo_w = min(widths)
    hi_w = max(widths)
    return hi_w > max(1e-9, lo_w) * (1.0 + rtol)


def compute_histogram_density_curve(
    samples: Sequence[float],
    edges: Sequence[float],
    *,
    kind: str = "kde",
    bandwidth: float | None = None,
    grid_n: int = 48,
) -> dict:
    """Compute smooth normalized density points `[(u_norm, dens_norm), ...]` over uniform or non-uniform bins.

    For non-uniform `bin_edges`, uses PCHIP C^1 change-of-variables `p_U(u) = p_V(v(u)) * dv/du`
    so the curve has zero discontinuous sawtooth steps across bin boundaries.
    """
    vals = [float(v) for v in samples]
    n = len(vals)
    if n < 2:
        return {"points": [], "non_uniform": False, "jacobian_mode": "none", "max_step_jump_ratio": 0.0}
    edge_f = [float(e) for e in edges]
    m = len(edge_f) - 1
    non_uniform = is_non_uniform_edges(edge_f)
    mapping = build_pchip_bin_mapping(edge_f) if non_uniform else None
    kind_clean = str(kind or "kde").strip().lower()
    raw: list[tuple[float, float]] = []

    if kind_clean == "kde":
        if non_uniform and mapping is not None:
            us = [mapping.u_of(v) for v in vals]
            sd = statistics.stdev(us) if len(set(us)) > 1 else 0.5
            bw = float(bandwidth) if bandwidth is not None else max(0.35, sd * 1.06 * (n ** -0.2))
            for i in range(grid_n + 1):
                u = (i / grid_n) * m
                dens = sum(math.exp(-0.5 * ((u - ui) / bw) ** 2) for ui in us)
                raw.append((u / m, dens))
        else:
            span = max(1e-9, edge_f[-1] - edge_f[0])
            sd = statistics.stdev(vals) if len(set(vals)) > 1 else span * 0.1
            bw = float(bandwidth) if bandwidth is not None else max(sd * 1.06 * (n ** -0.2), span * 0.02)
            for i in range(grid_n + 1):
                u_norm = i / grid_n
                v = edge_f[0] + u_norm * span
                dens = sum(math.exp(-0.5 * ((v - xi) / bw) ** 2) for xi in vals)
                raw.append((u_norm, dens))
    elif kind_clean == "normal":
        mu = sum(vals) / n
        span = max(1e-9, edge_f[-1] - edge_f[0])
        sd = statistics.stdev(vals) if len(set(vals)) > 1 else span * 0.1
        for i in range(grid_n + 1):
            u_norm = i / grid_n
            if non_uniform and mapping is not None:
                u = u_norm * m
                v = mapping.value_at(u)
                jac = mapping.jacobian_at(u)
            else:
                v = edge_f[0] + u_norm * span
                jac = 1.0
            dens = math.exp(-0.5 * ((v - mu) / sd) ** 2) * jac
            raw.append((u_norm, dens))
    elif kind_clean == "lognormal":
        pos = [v for v in vals if v > 0.0]
        if len(pos) < 2:
            raise ValueError("density_overlay kind='lognormal' requires at least 2 positive observations")
        lns = [math.log(v) for v in pos]
        mu_l = sum(lns) / len(lns)
        sd_l = statistics.stdev(lns) if len(set(lns)) > 1 else 0.5
        span = max(1e-9, edge_f[-1] - edge_f[0])
        for i in range(grid_n + 1):
            u_norm = i / grid_n
            if non_uniform and mapping is not None:
                u = u_norm * m
                v = mapping.value_at(u)
                jac = mapping.jacobian_at(u)
            else:
                v = edge_f[0] + u_norm * span
                jac = 1.0
            if v <= 1e-9:
                dens = 0.0
            else:
                pdf_v = math.exp(-0.5 * ((math.log(v) - mu_l) / sd_l) ** 2) / (v * sd_l * math.sqrt(2.0 * math.pi))
                dens = pdf_v * jac
            raw.append((u_norm, dens))
    else:
        raise ValueError(f"unsupported density_overlay kind: {kind!r}")

    peak = max((d for _, d in raw), default=0.0)
    if peak <= 0.0:
        return {"points": [], "non_uniform": non_uniform, "jacobian_mode": "pchip_c1" if non_uniform else "linear", "max_step_jump_ratio": 0.0}

    norm_pts = [(u_n, d / peak) for u_n, d in raw]
    jumps = [abs(norm_pts[i + 1][1] - norm_pts[i][1]) for i in range(len(norm_pts) - 1)]
    return {
        "points": norm_pts,
        "non_uniform": non_uniform,
        "jacobian_mode": "pchip_c1" if non_uniform else "linear",
        "max_step_jump_ratio": round(max(jumps, default=0.0), 4),
    }


def verify_flow_conservation(nodes: Sequence[dict], links: Sequence[dict]) -> dict:
    """Compute exact per-node inflow/outflow conservation metrics for Sankey flows."""
    inflow = {str(nd["id"]): 0.0 for nd in nodes}
    outflow = {str(nd["id"]): 0.0 for nd in nodes}
    for e in links:
        val = float(e["value"])
        outflow[str(e["source"])] = outflow.get(str(e["source"]), 0.0) + val
        inflow[str(e["target"])] = inflow.get(str(e["target"]), 0.0) + val
    sources_total = sum(outflow[nid] for nid in inflow if inflow[nid] == 0.0)
    sinks_total = sum(inflow[nid] for nid in outflow if outflow[nid] == 0.0)
    internal_imbalances = [
        {"node_id": nid, "inflow": round(inflow[nid], 4), "outflow": round(outflow[nid], 4),
         "delta": round(inflow[nid] - outflow[nid], 4)}
        for nid in inflow
        if inflow[nid] > 0.0 and outflow[nid] > 0.0 and abs(inflow[nid] - outflow[nid]) > 1e-6
    ]
    return {
        "sources_total": round(sources_total, 4),
        "sinks_total": round(sinks_total, 4),
        "conserved": abs(sources_total - sinks_total) <= 1e-6 and not internal_imbalances,
        "internal_imbalances": internal_imbalances,
    }
