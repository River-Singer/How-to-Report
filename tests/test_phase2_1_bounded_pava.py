"""Phase 2.1 Tests: PLE-M05 Bounded Weighted PAVA Local Refiner & A/B/C Benchmark."""
from __future__ import annotations

import math
from pathlib import Path
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
EVAL_TOOLS = PROJECT / "evaluation" / "tools"
for p in (str(SCRIPTS), str(SHARED), str(EVAL_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import presentation_topology as ptopo  # noqa: E402
import presentation_topology_pava as pava  # noqa: E402
import run_pava_abc_benchmark as bench  # noqa: E402


class Phase21BoundedWeightedPAVATests(unittest.TestCase):
    def test_01_exact_constant_bounds_and_variable_bounds_kkt_feasibility(self):
        # 1) Shared-canvas constant bounds (fast path)
        res = pava.solve_bounded_weighted_pava(
            targets=[500.0, 480.0, 510.0],
            weights=[2.0, 1.0, 3.0],
            min_gaps=[100.0, 100.0],
            lower_bounds=[60.0, 60.0, 60.0],
            upper_bounds=[940.0, 940.0, 940.0],
        )
        self.assertEqual(res.status, "FEASIBLE")
        self.assertLessEqual(res.max_gap_violation, 1e-7)
        self.assertLessEqual(res.max_bound_violation, 1e-7)
        self.assertGreaterEqual(res.positions[1] - res.positions[0], 100.0 - 1e-7)
        self.assertGreaterEqual(res.positions[2] - res.positions[1], 100.0 - 1e-7)

        # 2) Non-uniform per-node custom box bounds (Dykstra alternating projection path)
        res_var = pava.solve_bounded_weighted_pava(
            targets=[300.0, 290.0, 600.0, 580.0],
            weights=[1.0, 4.0, 2.0, 1.0],
            min_gaps=[80.0, 90.0, 80.0],
            lower_bounds=[100.0, 220.0, 400.0, 520.0],
            upper_bounds=[250.0, 450.0, 550.0, 700.0],
        )
        self.assertEqual(res_var.status, "FEASIBLE")
        self.assertLessEqual(res_var.max_gap_violation, 1e-6)
        self.assertLessEqual(res_var.max_bound_violation, 1e-6)
        # Verify optimality locally: any feasible small perturbation cannot reduce objective
        for i in range(4):
            for delta in (-1e-3, 1e-3):
                cand = list(res_var.positions)
                cand[i] += delta
                gaps_ok = all(cand[j + 1] - cand[j] >= g - 1e-9 for j, g in enumerate([80.0, 90.0, 80.0]))
                bnds_ok = all(lb - 1e-9 <= cand[j] <= ub + 1e-9 for j, (lb, ub) in enumerate(zip([100.0, 220.0, 400.0, 520.0], [250.0, 450.0, 550.0, 700.0])))
                if gaps_ok and bnds_ok:
                    cand_obj = sum(w * (cand[j] - t) ** 2 for j, (w, t) in enumerate(zip([1.0, 4.0, 2.0, 1.0], [300.0, 290.0, 600.0, 580.0])))
                    self.assertGreaterEqual(cand_obj + 1e-6, res_var.objective)

        # 3) Explicit infeasibility detection
        res_inf = pava.solve_bounded_weighted_pava(
            targets=[100.0, 150.0],
            weights=[1.0, 1.0],
            min_gaps=[200.0],
            lower_bounds=[50.0, 50.0],
            upper_bounds=[150.0, 150.0],
        )
        self.assertEqual(res_inf.status, "INFEASIBLE")
        self.assertEqual(res_inf.positions, [])

    def test_02_opt_in_pava_integration_in_presentation_topology_keeps_default_unchanged(self):
        base_item = {
            "id": "topo_pava_test",
            "type": "component",
            "component": "topology",
            "layout": "layered",
            "direction": "down",
            "frame": [40, 100, 1200, 520],
            "nodes": [
                {"id": "a0", "label": "入口甲"},
                {"id": "a1", "label": "入口乙"},
                {"id": "a2", "label": "入口丙"},
                {"id": "a3", "label": "入口丁"},
                {"id": "b0", "label": "审核一"},
                {"id": "b1", "label": "审核二"},
                {"id": "c0", "label": "终批"},
            ],
            "edges": [
                {"id": "e0", "from": "a0", "to": "b0"},
                {"id": "e1", "from": "a1", "to": "b0"},
                {"id": "e2", "from": "a2", "to": "b1"},
                {"id": "e3", "from": "a3", "to": "b1"},
                {"id": "e4", "from": "b1", "to": "c0"},
            ],
        }
        g_def = ptopo.lower_topology(base_item, {}, (1280, 720))
        rep_def = g_def["metadata"]["topology_report"]
        self.assertEqual(rep_def["algorithm"], "kahn-longest-path+barycenter-4")

        pava_item = {**base_item, "coordinate_refiner": "pava"}
        g_pava = ptopo.lower_topology(pava_item, {}, (1280, 720))
        rep_pava = g_pava["metadata"]["topology_report"]
        self.assertEqual(rep_pava["algorithm"], "kahn-longest-path+barycenter-4+bounded-pava")
        # In right-skewed graph (a2/a3 -> b0/b1 -> c0), PAVA pulls c0 rightward closer to a2/a3
        c0_def = rep_def["occupied_frames"]["c0"][0][0]
        c0_pava = rep_pava["occupied_frames"]["c0"][0][0]
        self.assertGreater(c0_pava, c0_def + 40.0, f"Expected PAVA to pull right-skewed c0 rightward: def={c0_def}, pava={c0_pava}")

    def test_03_abc_benchmark_proves_zero_overlap_and_cross_skew_reduction(self):
        rep = bench.run_abc_benchmark()
        self.assertEqual(rep["case_count"], 24)
        self.assertEqual(rep["summary"]["A"]["total_overlaps"], 0)
        self.assertEqual(rep["summary"]["B"]["total_overlaps"], 0)
        self.assertEqual(rep["summary"]["C"]["total_overlaps"], 0)
        self.assertLessEqual(rep["summary"]["C"]["total_crossings"], rep["summary"]["A"]["total_crossings"])
        self.assertGreater(rep["deltas_vs_A"]["B_cross_skew_reduction_pct"], 18.0)
        self.assertGreater(rep["deltas_vs_A"]["C_cross_skew_reduction_pct"], 18.0)
        self.assertGreater(rep["deltas_vs_A"]["C_edge_length_reduction_pct"], 8.0)
        self.assertLess(rep["summary"]["C"]["mean_max_skew_px"], rep["summary"]["A"]["mean_max_skew_px"] * 0.78)


if __name__ == "__main__":
    unittest.main()
