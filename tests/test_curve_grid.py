"""Closed-grid routing, exact turn costs and the legacy node-port exception."""
from __future__ import annotations

from itertools import pairwise
from pathlib import Path
import sys
from typing import Any
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from presentation_route_ir import route_grid_orthogonal


PORTS = ("right", "bottom", "left", "top")
STEP = dict(zip(PORTS, ((1, 0), (0, 1), (-1, 0), (0, -1))))


def _route(**values):
    # Several tests intentionally override a single field with an invalid type.
    problem: dict[str, Any] = dict(grid_max=(100, 60), start=(20, 30), end=(80, 30),
                                   from_port="right", to_port="left", port_stub_cells=2,
                                   bend_penalty=2, blocked_rects_inclusive=[(40, 20, 60, 40)])
    return route_grid_orthogonal(**{**problem, **values})


class ClosedGridTests(unittest.TestCase):
    def test_t5_central_box_budget_and_wall(self):
        route = _route()
        self.assertEqual(route["status"], "ROUTED")
        self.assertEqual((route["length"], route["bends"], route["objective"]), (82, 4, 90))
        cut = _route(node_cap=10)
        self.assertEqual((cut["status"], cut["expanded_states"], cut["waypoints"]),
                         ("SEARCH_INCOMPLETE", 10, []))
        wall = _route(blocked_rects_inclusive=[(50, 0, 52, 60)])
        self.assertEqual((wall["status"], wall["waypoints"]), ("INFEASIBLE", []))

    def test_paid_last_bend_changes_the_optimum(self):
        result = _route(grid_max=(14, 10), start=(1, 4), end=(13, 7),
                        blocked_rects_inclusive=[(4, 3, 6, 5), (11, 0, 12, 2), (8, 6, 9, 9)])
        self.assertEqual((result["objective"], result["length"], result["bends"]), (27, 19, 4))
        self.assertEqual(result["waypoints"][-2][1], 7)

    def test_stubs_are_closed_including_both_tips_and_the_actual_ports(self):
        for x in (20, 21, 22, 78, 79, 80):
            with self.subTest(x=x):
                result = _route(blocked_rects_inclusive=[(x, 30, x, 30)], node_cap=1)
                self.assertEqual((result["status"], result["stop_reason"], result["expanded_states"]),
                                 ("INFEASIBLE", "stub_blocked", 0))
        for port in ("from_port", "to_port"):
            x = 20 if port == "from_port" else 80
            result = _route(**{port: None}, blocked_rects_inclusive=[(x, 30, x, 30)])
            self.assertEqual(result["status"], "INFEASIBLE")

    def test_no_shortening_on_the_grid_edge_or_bypass_at_meeting_tips(self):
        for patch in (dict(start=(99, 30)), dict(end=(1, 30))):
            self.assertEqual(_route(**patch)["stop_reason"], "stub_outside_grid")
        p = dict(start=(3, 3), end=(5, 5), to_port="top", blocked_rects_inclusive=[])
        turn = _route(**p)
        self.assertEqual((turn["waypoints"], turn["objective"]), ([[3, 3], [5, 3], [5, 5]], 6))
        p["blocked_rects_inclusive"] = [(5, 3, 5, 3)]
        self.assertEqual(_route(**p)["status"], "INFEASIBLE")
        self.assertEqual(_route(start=(3, 3), end=(3, 3), to_port="right")["status"], "INFEASIBLE")

    def test_all_port_pairs_match_an_independent_directional_dijkstra(self):
        # Rows and columns run clockwise from east. The expected values are
        # from the independent phase-A unit-cell reference, with cost L + 5B.
        costs = ((36, 29, 22, 33), (31, 24, 17, 34), (38, 31, 24, 35), (35, 36, 29, 28))
        rects = [(4, 3, 5, 6), (7, 1, 8, 4)]
        for fp, row in zip(PORTS, costs):
            for tp, expected in zip(PORTS, row):
                with self.subTest(fp=fp, tp=tp):
                    route = _route(grid_max=(12, 10), start=(2, 3), end=(10, 7),
                                   blocked_rects_inclusive=rects, from_port=fp, to_port=tp,
                                   port_stub_cells=1, bend_penalty=5)
                    self.assertEqual(route["objective"], expected)
                    points = route["waypoints"]
                    runs = []
                    length = 0
                    for (x, y), (u, v) in pairwise(points):
                        self.assertNotEqual(x == u, y == v)
                        self.assertFalse(any(min(x, u) <= r and max(x, u) >= l and
                                             min(y, v) <= b and max(y, v) >= t for l, t, r, b in rects))
                        length += abs(x - u) + abs(y - v)
                        runs.append(((u > x) - (u < x), (v > y) - (v < y)))
                    self.assertEqual(runs[0], STEP[fp])
                    self.assertEqual(runs[-1], tuple(-z for z in STEP[tp]))
                    self.assertTrue(all(a * c + b * d == 0 for (a, b), (c, d) in pairwise(runs)))
                    self.assertEqual(length + 5 * (len(runs) - 1), expected)

    def test_single_prescribed_port_and_large_integer_coordinates(self):
        offset = 10**18
        for fp, tp in ((None, "left"), ("right", None)):
            result = _route(start=(offset, 1), end=(offset + 10, 1), grid_max=(offset + 10, 2),
                            from_port=fp, to_port=tp, blocked_rects_inclusive=[])
            self.assertEqual(result["waypoints"], [[offset, 1], [offset + 10, 1]])
            self.assertEqual(result["objective"], 10)

    def test_explicit_port_padding_excepts_only_one_node_and_only_on_the_normal(self):
        p = dict(grid_max=(22, 14), start=(4, 7), end=(18, 7), port_stub_cells=3)
        nodes = [(0, 4, 5, 10), (17, 4, 22, 10)]
        self.assertEqual(_route(**p, blocked_rects_inclusive=nodes)["status"], "INFEASIBLE")
        p["port_owners"] = (0, 1)
        self.assertEqual(_route(**p, blocked_rects_inclusive=nodes)["objective"], 14)
        for x in (4, 5, 6, 7, 15, 16, 17, 18):
            extra = (x, 6, x, 8)
            self.assertEqual(_route(**p, blocked_rects_inclusive=[*nodes, extra])["status"], "INFEASIBLE")
        p["port_stub_cells"] = 1
        self.assertEqual(_route(**p, blocked_rects_inclusive=nodes)["status"], "INFEASIBLE")
        p["port_owners"] = (1, 0)
        with self.assertRaises(ValueError):
            _route(**p, blocked_rects_inclusive=nodes)

    def test_legacy_unpadded_pair_can_be_overridden_and_does_not_unlock_the_nodes(self):
        nodes = [(6, 4, 12, 10), (2, 4, 4, 10)]
        p = dict(start=(12, 7), end=(2, 7), grid_max=(18, 14), blocked_rects_inclusive=nodes)
        route = _route(**p)
        self.assertEqual(route["status"], "ROUTED")
        self.assertTrue(any(y < 4 or y > 10 for _, y in route["waypoints"]))
        self.assertEqual(_route(**p, port_owners=(None, None))["status"], "INFEASIBLE")
        p["blocked_rects_inclusive"] = [nodes[0]]
        self.assertEqual(_route(**p)["status"], "INFEASIBLE")

    def test_bad_inputs_are_never_reported_as_failed_searches(self):
        for field, bad in (("grid_max", (100, -1)), ("start", (20.1, 30)), ("end", (101, 30)),
                           ("start", (20, False)), ("end", (0, float("nan"))), ("from_port", []),
                           ("to_port", "west"), ("port_stub_cells", 0), ("node_cap", 0),
                           ("bend_penalty", -1), ("bend_penalty", True), ("node_cap", 2.5),
                           ("blocked_rects_inclusive", [(1, 2, 1)]), ("blocked_rects_inclusive", False),
                           ("blocked_rects_inclusive", [(1, 2, 0, 3)]), ("port_owners", (False, None))):
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                _route(**{field: bad})
