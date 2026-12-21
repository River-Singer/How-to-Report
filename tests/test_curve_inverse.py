"""Independent integer oracle, budget accounting and failure paths for native detours."""
from __future__ import annotations

from fractions import Fraction
from itertools import product
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skill-src/how-to-report/scripts"))

import presentation_curve_inverse as inverse
import presentation_curve_router as router
from presentation_curve_geometry import EMU, normals_ok, segments


def radius(x, y, d, a, k, b):
    """Exact worst radius of all four arms in logical pixels."""
    h = (2*a, b-a, b-a, 2*(d-b))
    v = (k, k, k+d, k+d)
    return min(Fraction(3*min(x*i, y*j)**2, 8*d*EMU*max(x*i, y*j)) for i, j in zip(h, v))


def route(x=69, y=32, *, cap=96, lock=True, extra=None, minimum=8, **overrides):
    boxes = {"src": [32, 146, 80, 64], "dst": [112+x, 146+y, 100, 64], **(extra or {})}
    edge = {"id": "check", "from": "src", "to": "dst", "arrow": True}
    if lock:
        edge.update(from_port="right", to_port="left")
    params = dict(boxes=boxes, edge=edge, area=[0, 0, 410, 370], direction="right",
                  routing={"candidate_cap": cap, "min_radius": minimum, "clearance": 6}, stroke_width=3)
    return router.route_connection(**{**params, **overrides})


class IntegerInverseTests(unittest.TestCase):
    def test_finite_integer_family_agrees_with_exhaustive_oracle(self):
        d, upper = 8, 12
        with patch.multiple(inverse, D=d, U=2*d, MAX_K=upper):
            for x, y in product((EMU, 5*EMU, 43*EMU+21), (EMU, 4*EMU+2, 90*EMU)):
                optimum = max(radius(x, y, d, a, k, b)
                              for k in range(1, upper+1) for a in range(1, d) for b in range(a+1, d))
                (above, below), work = inverse.detour_handles(x, y)
                self.assertTrue(work["optimum_at_scale"])
                self.assertEqual(work["radius_lower_units"], int(optimum*inverse.SCALE))
                actual = radius(x, y, d, above["adj1"], -above["adj2"], above["adj3"])
                self.assertEqual(int(actual*inverse.SCALE), work["radius_lower_units"])
                self.assertEqual(below, {"adj1": d-above["adj3"], "adj2": d-above["adj2"],
                                         "adj3": d-above["adj1"]})
                self.assertLessEqual(work["fit_calls"], work["fit_upper_bound"])

    def test_incomplete_search_never_exposes_uncertified_guides(self):
        guides, work = inverse.detour_handles(69*EMU, 32*EMU, limit=1)
        self.assertFalse(guides)
        self.assertEqual(work["k_trials"], 1)
        self.assertFalse(work["optimum_at_scale"])
        for x, y, limit in ((1, 0, 2), (2, -1, 4), (True, 1, 1), (1, 1, 97), (1, 1, False)):
            with self.assertRaises(ValueError):
                inverse.detour_handles(x, y, limit=limit)


class InverseRouteTests(unittest.TestCase):
    def test_same_cap_geometry_rank_and_low_budget(self):
        for cap in (1, 2, 3, 12, 96):
            with patch.object(router, "_geometry", wraps=router._geometry) as check, \
                    patch.object(router, "_rank", wraps=router._rank) as rank:
                edge = route(cap=cap)
            self.assertEqual(check.call_count, edge["candidates"])
            self.assertEqual(edge["candidates"], cap)
            work = edge["inverse"]
            if cap < 3:
                self.assertEqual(edge["status"], "SEARCH_INCOMPLETE")
                self.assertEqual((work["k_trials"], work["geometry_calls"]), (0, 0))
                continue
            self.assertEqual((edge["status"], edge["preset"]), ("ROUTED", "curvedConnector5"))
            self.assertEqual((work["tail_screened"], work["tail_replaced"]), (2, 2))
            self.assertTrue(work["selected"])
            self.assertEqual((work["geometry_calls"], rank.call_count), (2, 2))
            self.assertLessEqual(work["pivot_iterations"], 31)
            self.assertLessEqual(work["k_trials"], 96)
            self.assertLessEqual(work["fit_calls"], work["fit_upper_bound"])
            self.assertEqual(edge, route(cap=cap))

    def test_never_displace_an_ordinary_candidate_in_either_last_slot(self):
        for x, y, first_hit in ((80, 2, 19), (90, 10, 20)):
            with patch.object(router, "inverse_choices", return_value=((), {})):
                miss = route(x, y, cap=first_hit-1, minimum=4)
                ordinary = route(x, y, cap=20, minimum=4)
            self.assertEqual(miss["status"], "SEARCH_INCOMPLETE")
            self.assertEqual(ordinary["status"], "ROUTED")
            actual = route(x, y, cap=20, minimum=4)
            self.assertEqual(actual["commands"], ordinary["commands"])
            self.assertEqual(actual["inverse"]["status"], "ordinary_tail_retained")
            self.assertEqual(actual["inverse"]["tail_replaced"], 0)

    def test_automatic_ports_can_use_inverse_and_fixed_sites_stay_fixed(self):
        free = route(lock=False, boxes={"src": [0, 0, 80, 218], "dst": [139, 15, 80, 218]},
                     area=[0, 0, 219, 233])
        self.assertTrue(free["inverse"]["selected"])
        self.assertEqual((free["from_port"], free["to_port"]), ("right", "left"))
        for sx, sy, vertical in product((1, -1), (1, -1), (True, False)):
            # Reflect about the centre of the slot, then exchange coordinates.
            boxes = {"src": [32, 146, 80, 64], "dst": [181.125, 178.875, 100, 64]}
            for key, (x, y, w, h) in boxes.items():
                x = x if sx > 0 else 410-x-w
                y = y if sy > 0 else 370-y-h
                boxes[key] = [y, x, h, w] if vertical else [x, y, w, h]
            ports = ("bottom", "top") if vertical else ("right", "left")
            source, target = ports[::sx]
            request = dict(id="pair", arrow=True, from_port=source, to_port=target,
                           **{"from": "src", "to": "dst"})
            edge = route(boxes=boxes, edge=request, direction="down" if vertical else "right",
                         area=[0, 0, 370, 410] if vertical else [0, 0, 410, 370])
            self.assertTrue(edge["inverse"]["selected"])
            self.assertEqual((edge["from_port"], edge["to_port"]), (source, target))
            self.assertEqual(edge["rotation"], 90 if vertical else 0)
            self.assertTrue(normals_ok(segments(edge["commands"]), source, target))
            self.assertTrue(edge["native_endpoint_references"])
            self.assertGreaterEqual(edge["min_radius"], 8)

    def test_whole_geometry_still_controls_obstacles_marker_stroke_and_radius(self):
        upper = {"u": [142, 142, 8, 8]}
        self.assertLess(route()["adjustments"]["adj2"], 0)
        self.assertGreater(route(extra=upper)["adjustments"]["adj2"], 100_000)
        for options, reason in (({"extra": {**upper, "d": [142, 234, 8, 8]}}, "obstacle:d"),
                                ({"extra": {"wing": [158, 217, 8, 4]}}, "arrow_clearance"),
                                ({"stroke_width": 7}, "endpoint_clearance")):
            failed = route(**options)
            self.assertEqual(failed["status"], "SEARCH_INCOMPLETE")
            self.assertEqual(failed["inverse"]["status"], "geometry_rejected")
            self.assertIn(reason, failed["rejections"])
            self.assertEqual(sum(failed["rejections"].values()), failed["candidates"])
            self.assertNotIn("commands", failed)
        self.assertEqual(route(minimum=8.563089)["status"], "ROUTED")
        above = route(minimum=8.563090)
        self.assertEqual(above["status"], "SEARCH_INCOMPLETE")
        self.assertEqual(above["inverse"]["status"], "radius_below_minimum")
        self.assertEqual(above["inverse"]["geometry_calls"], 0)


if __name__ == "__main__":
    unittest.main()
