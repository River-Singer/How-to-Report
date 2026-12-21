"""Static shared-site L-infinity evidence must not alter native route selection."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPT))

import presentation_curve_proximity as proof
import presentation_curve_router as router
from presentation_curve_geometry import segments


def arm(y):
    # x=3t, transverse spread=|y|t^3.
    return segments([["M", 0, 0], ["C", 1, 0, 2, 0, 3, y]])


def request(y, dx, radius, cap=1):
    boxes = {"a": [40, 240, 60, 20], "b": [100+dx, 240-y, 60, 20], "c": [100+dx, 240+y, 60, 20]}

    def edge(target):
        return {"from": "a", "to": target, "id": target, "from_port": "right",
                "to_port": "left", "arrow": True}

    args = dict(boxes=boxes, area=[0, 0, 500, 500], direction="right", stroke_width=2,
                routing=dict(mode="native", clearance=2, min_radius=radius, candidate_cap=cap))
    first = router.route_connection(**args, edge=edge("b"))
    return dict(**args, edge=edge("c"), prior=[first])


class ProximityTests(unittest.TestCase):
    def test_only_selected_native_warning_is_refined_with_budget_unchanged(self):
        for y, dx, radius, expected in [(107, 54, 10, "too_close"), (59.125, 36, 8, "separated")]:
            args = request(y, dx, radius, cap=12)
            before = deepcopy(args)
            self.assertNotIn("prior_proximity", args["prior"][0]["checks"])
            with patch.object(router, "prior_proximity", wraps=proof.prior_proximity) as call:
                route = router.route_connection(**args)
            self.assertEqual(args, before)
            call.assert_called_once()
            checks = route["checks"]
            self.assertEqual(checks["prior_conflicts"], ["b"])
            self.assertEqual(checks["prior_intersections"], [])
            row, = checks.pop("prior_proximity")
            self.assertEqual(row["status"], expected)
            self.assertEqual(row["gap_px"], 4+checks["coordinate_margin"])
            self.assertEqual(row["site_half_width_px"], 2*row["gap_px"])
            with patch.object(router, "prior_proximity", return_value=[]):
                original = router.route_connection(**args)
            original["checks"].pop("prior_proximity")
            self.assertEqual(route, original)

    def test_independent_parameters_mirrors_vertical_axes_and_reversed_sites(self):
        for vertical, direction, reverse_a, reverse_b in product([False, True], [-1, 1], [True, False], [True, False]):
            def transform(y, reverse):
                points = [(40+direction*x, 90-v) for x, v in arm(y)[0]]
                if vertical:
                    points = [p[::-1] for p in points]
                return [points[::-1] if reverse else points]
            r = proof._pair(transform(8, reverse_a), transform(-4, reverse_b), 0.75)
            self.assertEqual(r["axis"], "y" if vertical else "x")
            self.assertEqual(r["status"], "too_close")
            self.assertEqual(r["transverse_sum_bounds_px"], {"current_at_2g": [1.0625]*2,
                                                            "prior_at_2g": [0.625]*2})

    def test_exact_equality_is_unresolved_one_ulp_on_both_sides(self):
        for height, verdict in [(math.nextafter(5, 0), "too_close"), (5, "unresolved"),
                                (math.nextafter(5, math.inf), "separated")]:
            r = proof._pair(arm(8), arm(-height), 0.75)
            self.assertEqual(r["status"], verdict)
            if height == 5:
                self.assertEqual(r["reason"], "threshold_or_precision")

    def test_non_dyadic_inverse_retains_outward_bounds_or_unresolved(self):
        r = proof._pair(arm(8), arm(-6), 1)
        self.assertEqual(r["status"], "separated")
        for key, numerator in (("current_at_2g", 70), ("prior_at_2g", 56)):
            lo, hi = r["transverse_sum_bounds_px"][key]
            self.assertLessEqual(lo, Fraction(numerator, 27))
            self.assertGreaterEqual(hi, Fraction(numerator, 27))
        with patch.object(proof, "_DEPTH", 0):
            self.assertEqual(proof._pair(arm(8), arm(-6), 1)["status"], "unresolved")

    def test_non_monotonic_far_tails_short_spans_and_degenerate_sites(self):
        bad = [arm(7), arm(0), arm(8), [((0, 0), (0, -2))],
               [((1, 0), (2, 0), (4, -1), (6, -2))],
               [*arm(-6), ((3, -6), (9, -2))], [*arm(-6), ((3, -6), (1, -7))],
               [*arm(-6), ((3, -6), (3, -7))], [*arm(-6), ((4, -6), (5, -7))],
               [*arm(-6), ((3, -6), (0, 0))]]
        for prior in bad:
            self.assertEqual(proof._pair(arm(8), prior, 0.75)["status"], "unresolved", prior)
        self.assertEqual(proof._pair(arm(8), arm(-4), 1.5)["reason"], "insufficient_axial_span")

    def test_threshold_at_join_and_rational_linear_tail(self):
        paths = [segments([["M", 0, 0], ["L", 1, 0], ["L", 7, end]]) for end in (3, -4)]
        result = proof._pair(*paths, gap=1)
        self.assertEqual(result["status"], "too_close")
        sums = result["transverse_sum_bounds_px"]
        self.assertEqual(sums["current_at_2g"], [0.5, 0.5])
        low, high = sums["prior_at_2g"]
        self.assertLess(low, Fraction(2, 3))
        self.assertGreater(high, Fraction(2, 3))

    def test_ambiguous_ids_real_crossings_and_exhaustion_do_not_hide_warnings(self):
        args = request(107, 54, 10)
        prev, = args["prior"]
        duplicate = dict(prev, edge_id="dup")
        crossing = dict(prev, edge_id="cut", commands=[["M", 127, 10], ["L", 127, 490]])
        args["prior"] = [duplicate, duplicate, crossing, prev, dict(prev, edge_id="next")]
        with patch.object(proof, "_PAIR_LIMIT", 1):
            checks = router.route_connection(**args)["checks"]
        self.assertEqual(checks["prior_intersections"], ["cut"])
        rows = checks["prior_proximity"]
        self.assertEqual([r["edge_id"] for r in rows], checks["prior_conflicts"])
        self.assertEqual([r.get("reason", r["status"]) for r in rows],
                         ["ambiguous_edge", "ambiguous_edge", "intersection_warning", "too_close", "proof_budget"])
        self.assertEqual(sum(r["status"] == "unresolved" for r in rows), 4)
        json.dumps(checks, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
