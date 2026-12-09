#!/usr/bin/env python3
"""Controlled A / B / C Benchmark for PLE-M05 Bounded Weighted PAVA.

Implements the exact 3-arm comparison specified in doc/20261209/more modification.md §4.1:
  - Arm A: Kahn Longest-Path + 4-Sweep Barycenter + Fenwick Crossings (center-packed)
  - Arm B: Arm A + Bounded Weighted PAVA coordinate refinement
  - Arm C: Arm A + Bounded Adjacent Swap + Bounded Weighted PAVA coordinate refinement

Evaluates all 5 metrics across 24 complex layered flow topologies:
  1. Node displacement (mean & max cross-axis shift vs Arm A baseline)
  2. Node overlap count (strictly 0 required)
  3. Total edge length (Euclidean & cross-axis skew)
  4. Exact bilayer path crossings (Fenwick tree)
  5. Overall readability (straight-edge ratio < 15px skew, max cross-skew)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from presentation_topology_pava import refine_layered_cross_positions  # noqa: E402


def _bilayer_crossings_bit(upper: list[str], lower: list[str], adj: dict[str, list[str]]) -> int:
    pos = {n: i for i, n in enumerate(lower)}
    m = len(lower)
    if m <= 1:
        return 0
    bit = [0] * (m + 1)

    def add(idx: int) -> None:
        idx += 1
        while idx <= m:
            bit[idx] += 1
            idx += idx & -idx

    def query(idx: int) -> int:
        s = 0
        idx += 1
        while idx > 0:
            s += bit[idx]
            idx -= idx & -idx
        return s

    crossings = 0
    total = 0
    for u in upper:
        targets = sorted(pos[v] for v in adj.get(u, ()) if v in pos)
        for t in targets:
            crossings += total - query(t)
            add(t)
            total += 1
    return crossings


def _total_crossings(layers: list[list[str]], adj: dict[str, list[str]]) -> int:
    return sum(_bilayer_crossings_bit(layers[i], layers[i + 1], adj) for i in range(len(layers) - 1))


def _kahn_layers(nodes: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    indeg = {n: 0 for n in nodes}
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for u, v in edges:
        adj[u].append(v)
        indeg[v] += 1
    rank = {n: 0 for n in nodes}
    queue = [n for n in nodes if indeg[n] == 0]
    while queue:
        u = queue.pop(0)
        for v in adj[u]:
            rank[v] = max(rank[v], rank[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    max_r = max(rank.values(), default=0)
    layers = [[] for _ in range(max_r + 1)]
    for n in nodes:
        layers[rank[n]].append(n)
    return [ly for ly in layers if ly]


def _order_barycenter(layers: list[list[str]], edges: list[tuple[str, str]], *, adj_swap: bool) -> tuple[list[list[str]], int]:
    adj: dict[str, list[str]] = {}
    rev: dict[str, list[str]] = {}
    for u, v in edges:
        adj.setdefault(u, []).append(v)
        rev.setdefault(v, []).append(u)
    cur = [list(ly) for ly in layers]
    best = [list(ly) for ly in cur]
    best_c = _total_crossings(cur, adj)

    for sweep in range(4):
        rng = range(1, len(cur)) if sweep % 2 == 0 else range(len(cur) - 2, -1, -1)
        ref_offset = -1 if sweep % 2 == 0 else 1
        nb_map = rev if sweep % 2 == 0 else adj
        for r in rng:
            ref_pos = {n: i for i, n in enumerate(cur[r + ref_offset])}
            old_pos = {n: i for i, n in enumerate(cur[r])}
            def _key(n: str) -> tuple[float, int]:
                nbs = [ref_pos[x] for x in nb_map.get(n, ()) if x in ref_pos]
                return (sum(nbs) / len(nbs) if nbs else float(old_pos[n]), old_pos[n])
            cur[r].sort(key=_key)
        c = _total_crossings(cur, adj)
        if c < best_c:
            best_c = c
            best = [list(ly) for ly in cur]
    cur = [list(ly) for ly in best]

    if adj_swap and best_c > 0:
        for _ in range(2):
            improved = False
            for r in range(len(cur)):
                ly = cur[r]
                for i in range(len(ly) - 1):
                    before = (
                        (_bilayer_crossings_bit(cur[r - 1], ly, adj) if r > 0 else 0)
                        + (_bilayer_crossings_bit(ly, cur[r + 1], adj) if r + 1 < len(cur) else 0)
                    )
                    ly[i], ly[i + 1] = ly[i + 1], ly[i]
                    after = (
                        (_bilayer_crossings_bit(cur[r - 1], ly, adj) if r > 0 else 0)
                        + (_bilayer_crossings_bit(ly, cur[r + 1], adj) if r + 1 < len(cur) else 0)
                    )
                    if after < before:
                        best_c -= (before - after)
                        improved = True
                    else:
                        ly[i], ly[i + 1] = ly[i + 1], ly[i]
            if not improved or best_c == 0:
                break
    return cur, best_c


def _center_pack(layers: list[list[str]], sizes: dict[str, tuple[float, float]], cross_start: float, cross_avail: float, gap: float) -> dict[str, float]:
    pos: dict[str, float] = {}
    for ly in layers:
        tot = sum(sizes[n][0] for n in ly) + max(0, len(ly) - 1) * gap
        cur = cross_start + (cross_avail - tot) / 2.0
        for n in ly:
            pos[n] = cur
            cur += sizes[n][0] + gap
    return pos


def _measure_layout(
    layers: list[list[str]],
    edges: list[tuple[str, str]],
    sizes: dict[str, tuple[float, float]],
    x_pos: dict[str, float],
    baseline_x: dict[str, float],
    layer_y: list[float],
    crossings: int,
    gap: float,
) -> dict[str, Any]:
    y_map = {n: layer_y[r] for r, ly in enumerate(layers) for n in ly}
    centers = {n: (x_pos[n] + sizes[n][0] / 2.0, y_map[n] + sizes[n][1] / 2.0) for n in x_pos}
    base_centers = {n: baseline_x[n] + sizes[n][0] / 2.0 for n in baseline_x}

    # 1. Displacement vs Arm A
    disps = [abs(centers[n][0] - base_centers[n]) for n in centers]
    mean_disp = sum(disps) / max(1, len(disps))
    max_disp = max(disps, default=0.0)

    # 2. Overlap count (violating gap - 1e-4)
    overlaps = 0
    for ly in layers:
        for i in range(len(ly) - 1):
            a, b = ly[i], ly[i + 1]
            if x_pos[a] + sizes[a][0] + gap > x_pos[b] + 1e-3:
                overlaps += 1

    # 3. Edge length & cross-axis skew
    eucl_sum = 0.0
    skew_sum = 0.0
    max_skew = 0.0
    straight_edges = 0
    for u, v in edges:
        dx = abs(centers[u][0] - centers[v][0])
        dy = abs(centers[u][1] - centers[v][1])
        eucl_sum += math.hypot(dx, dy)
        skew_sum += dx
        max_skew = max(max_skew, dx)
        if dx <= 15.0:
            straight_edges += 1

    straight_ratio = straight_edges / max(1, len(edges))
    return {
        "mean_displacement_px": round(mean_disp, 2),
        "max_displacement_px": round(max_disp, 2),
        "overlap_count": overlaps,
        "total_edge_length_px": round(eucl_sum, 2),
        "total_cross_skew_px": round(skew_sum, 2),
        "max_cross_skew_px": round(max_skew, 2),
        "crossings": crossings,
        "straight_edge_ratio": round(straight_ratio, 4),
    }


def generate_complex_flow_suite() -> list[dict[str, Any]]:
    """Generate 24 deterministic complex layered topologies (skewed trees, fan-in/out, multi-track DAGs)."""
    suite: list[dict[str, Any]] = []
    # 1-6: Classic skewed approval/governance flowcharts
    suite.append({
        "id": "skew_right_branch",
        "nodes": ["A0", "A1", "A2", "A3", "B0", "B1", "C0"],
        "edges": [("A2", "B0"), ("A3", "B0"), ("A3", "B1"), ("B0", "C0"), ("B1", "C0")],
    })
    suite.append({
        "id": "skew_left_branch",
        "nodes": ["A0", "A1", "A2", "A3", "B0", "B1", "C0"],
        "edges": [("A0", "B0"), ("A0", "B1"), ("A1", "B1"), ("B0", "C0"), ("B1", "C0")],
    })
    suite.append({
        "id": "split_wings_parallel",
        "nodes": ["L0", "M0", "M1", "R0", "L1", "R1", "L2", "R2"],
        "edges": [("L0", "L1"), ("L1", "L2"), ("R0", "R1"), ("R1", "R2")],
    })
    suite.append({
        "id": "crossed_diamond_4x4",
        "nodes": ["n0", "n1", "n2", "n3", "m0", "m1", "m2", "m3", "k0", "k1"],
        "edges": [("n0", "m2"), ("n1", "m3"), ("n2", "m0"), ("n3", "m1"), ("m0", "k0"), ("m1", "k0"), ("m2", "k1"), ("m3", "k1")],
    })
    suite.append({
        "id": "asymmetric_etl_lineage",
        "nodes": ["s1", "s2", "s3", "s4", "s5", "t1", "t2", "d1", "d2", "d3"],
        "edges": [("s1", "t1"), ("s2", "t1"), ("s4", "t2"), ("s5", "t2"), ("t1", "d1"), ("t1", "d2"), ("t2", "d3")],
    })
    suite.append({
        "id": "bpmn_multi_gateway",
        "nodes": ["st", "g1", "t1", "t2", "t3", "g2", "t4", "end"],
        "edges": [("st", "g1"), ("g1", "t1"), ("g1", "t2"), ("g1", "t3"), ("t2", "g2"), ("t3", "g2"), ("g2", "t4"), ("t4", "end")],
    })
    # 7-24: 18 deterministic seeded multi-layer random sparse/asymmetric DAGs
    rng = random.Random(20261209)
    for idx in range(7, 25):
        n_layers = rng.choice([3, 4, 5])
        layer_counts = [rng.randint(2, 5) for _ in range(n_layers)]
        # Make at least one layer sparse (1-2 nodes) and one dense (4-5 nodes) to test real skew
        layer_counts[0] = rng.choice([4, 5])
        layer_counts[-1] = rng.choice([1, 2])
        nodes = []
        by_r = []
        for r, cnt in enumerate(layer_counts):
            ly = [f"L{r}_{j}" for j in range(cnt)]
            by_r.append(ly)
            nodes.extend(ly)
        edges = []
        for r in range(n_layers - 1):
            # Biased side connectivity to emulate real modular enterprise sub-workflows
            bias_right = (idx % 2 == 0)
            for v_i, v in enumerate(by_r[r + 1]):
                pool = by_r[r][len(by_r[r]) // 2 :] if (bias_right and v_i >= len(by_r[r + 1]) // 2) else by_r[r]
                k_in = min(len(pool), rng.randint(1, 2))
                for u in rng.sample(pool, k_in):
                    edges.append((u, v))
        suite.append({"id": f"complex_dag_{idx:02d}", "nodes": nodes, "edges": edges})
    return suite


def run_abc_benchmark() -> dict[str, Any]:
    suite = generate_complex_flow_suite()
    cross_start, cross_avail, gap, layer_gap = 40.0, 1120.0, 24.0, 90.0
    per_case: list[dict[str, Any]] = []

    for case in suite:
        nodes, edges = case["nodes"], case["edges"]
        layers0 = _kahn_layers(nodes, edges)
        sizes = {n: (130.0, 46.0) for n in nodes}
        layer_y = [60.0 + r * (46.0 + layer_gap) for r in range(len(layers0))]

        # Arm A: Barycenter + Fenwick (no adjacent swap, center-packed)
        ly_a, cr_a = _order_barycenter(layers0, edges, adj_swap=False)
        x_a = _center_pack(ly_a, sizes, cross_start, cross_avail, gap)
        m_a = _measure_layout(ly_a, edges, sizes, x_a, x_a, layer_y, cr_a, gap)

        # Arm B: Arm A + Bounded Weighted PAVA
        x_b = refine_layered_cross_positions(
            ly_a, edges, sizes, cross_start=cross_start, cross_available=cross_avail, gap=gap, down=True
        )
        m_b = _measure_layout(ly_a, edges, sizes, x_b, x_a, layer_y, cr_a, gap)

        # Arm C: Arm A + Bounded Adjacent Swap + Bounded Weighted PAVA
        ly_c, cr_c = _order_barycenter(layers0, edges, adj_swap=True)
        x_c = refine_layered_cross_positions(
            ly_c, edges, sizes, cross_start=cross_start, cross_available=cross_avail, gap=gap, down=True
        )
        m_c = _measure_layout(ly_c, edges, sizes, x_c, x_a, layer_y, cr_c, gap)

        per_case.append({"id": case["id"], "nodes": len(nodes), "edges": len(edges), "A": m_a, "B": m_b, "C": m_c})

    def _agg_arm(arm: str) -> dict[str, Any]:
        n = len(per_case)
        return {
            "total_overlaps": sum(c[arm]["overlap_count"] for c in per_case),
            "total_crossings": sum(c[arm]["crossings"] for c in per_case),
            "mean_edge_length_px": round(sum(c[arm]["total_edge_length_px"] for c in per_case) / n, 2),
            "mean_cross_skew_px": round(sum(c[arm]["total_cross_skew_px"] for c in per_case) / n, 2),
            "mean_max_skew_px": round(sum(c[arm]["max_cross_skew_px"] for c in per_case) / n, 2),
            "mean_straight_edge_ratio": round(sum(c[arm]["straight_edge_ratio"] for c in per_case) / n, 4),
            "mean_displacement_vs_A_px": round(sum(c[arm]["mean_displacement_px"] for c in per_case) / n, 2),
        }

    summary = {"A": _agg_arm("A"), "B": _agg_arm("B"), "C": _agg_arm("C")}
    skew_red_b = round((1.0 - summary["B"]["mean_cross_skew_px"] / max(1e-6, summary["A"]["mean_cross_skew_px"])) * 100.0, 2)
    skew_red_c = round((1.0 - summary["C"]["mean_cross_skew_px"] / max(1e-6, summary["A"]["mean_cross_skew_px"])) * 100.0, 2)
    len_red_c = round((1.0 - summary["C"]["mean_edge_length_px"] / max(1e-6, summary["A"]["mean_edge_length_px"])) * 100.0, 2)

    return {
        "schema_version": "htr.pava-abc-benchmark.v1",
        "case_count": len(per_case),
        "summary": summary,
        "deltas_vs_A": {
            "B_cross_skew_reduction_pct": skew_red_b,
            "C_cross_skew_reduction_pct": skew_red_c,
            "C_edge_length_reduction_pct": len_red_c,
            "C_straight_edge_ratio_gain": round(summary["C"]["mean_straight_edge_ratio"] - summary["A"]["mean_straight_edge_ratio"], 4),
        },
        "cases": per_case,
    }


if __name__ == "__main__":
    rep = run_abc_benchmark()
    print(json.dumps({"case_count": rep["case_count"], "summary": rep["summary"], "deltas_vs_A": rep["deltas_vs_A"]}, ensure_ascii=False, indent=2))
