"""Computed curve routing, analytic certificates and adversarial contacts."""
from __future__ import annotations

from copy import deepcopy
from itertools import product
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HTR = Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report"
if str(HTR / "scripts") not in sys.path:
    sys.path.insert(0, str(HTR / "scripts"))

from presentation_curve_geometry import (
    EMU, bounds, certified_radius, hits_box, leaves_node, native_commands, native_radius,
    normals_ok, padded, path_conflict, segments, simple_path, split,
)
from presentation_curve_router import route_connection, validate_routing


PORTS = {"right": (1, 0), "top": (0, -1), "left": (-1, 0), "bottom": (0, 1)}
T5 = {"a": [10, 25, 10, 10], "b": [80, 25, 10, 10], "box": [40, 20, 20, 20]}
EDGE = {"id": "ab", "from": "a", "to": "b", "arrow": False}
LOCKED = {**EDGE, "from_port": "right", "to_port": "left"}


def route(**values):
    args = dict(boxes=T5, area=[0, 0, 100, 60], direction="right", edge=EDGE, stroke_width=2, routing={})
    return route_connection(**{**args, **values})


class CurveGeometryTests(unittest.TestCase):
    def test_actual_preset_equations_include_flips_and_vertical_rotation(self):
        # Independent, bundled XML evaluator. Transform the local rectangle
        # around its centre, including the y reflection before a clockwise turn.
        with patch.object(sys, "path", [str(HTR / "runtime" / "ppt-engine" / "scripts"), *sys.path]):
            from pptx_shapes import get_preset_registry
            registry = get_preset_registry()
        start = (100.25, 81.75)
        for n, sx, sy, rotation in product(range(2, 6), (-1, 1), (-1, 1), (0, 90)):
            with self.subTest(n=n, sx=sx, sy=sy, rotation=rotation):
                name = f"curvedConnector{n}"
                adj = dict(list({"adj1": -13179, "adj2": 234569, "adj3": 117502}.items())[:n-2])
                dx, dy = sx*196.125, sy*83.75
                end = (start[0]+dx, start[1]+dy)
                uv = (dy, -dx) if rotation else (dx, dy)
                w, h = map(abs, uv)
                source = registry.evaluate(name, w, h, adjustments=adj).paths[0].commands
                actual = native_commands(start, end, name, adj, rotation)
                self.assertEqual(len(actual), len(source))
                for ref, (op, *coords) in zip(source, actual):
                    self.assertEqual(ref.name, {"M": "moveTo", "C": "cubicBezTo"}[op])
                    self.assertEqual(len(ref.parameters), len(coords))
                    for i in range(0, len(coords), 2):
                        x, y = ref.parameters[i]-w/2, ref.parameters[i+1]-h/2
                        x, y = (-x if uv[0] < 0 else x), (-y if uv[1] < 0 else y)
                        if rotation:
                            x, y = -y, x
                        self.assertAlmostEqual(coords[i], start[0]+dx/2+x)
                        self.assertAlmostEqual(coords[i+1], start[1]+dy/2+y)

    def test_closed_form_fifth_preset_and_interior_hit_missed_by_elbows(self):
        path = segments(native_commands((0, 0), (200, 40), "curvedConnector5",
                                        {"adj1": 20000, "adj2": -200000, "adj3": 80000}))
        self.assertEqual([native_radius(s) for s in path], [30, 20, 45, 20])
        self.assertEqual(bounds(path), [0, -80, 200, 120])
        self.assertEqual(split(path[1])[0][-1], (58.75, -67.5))
        self.assertFalse(any(hits_box(s, (70, -10, 130, 30)) for s in path))
        self.assertTrue(hits_box(path[1], (58.749, -67.501, 58.751, -67.499)))
        # A non-dyadic interior point and a very shallow near miss.
        t = .183574
        x = 40+30*(3*t*t-t**3)
        y = -40-20*(3*t-t**3)
        self.assertTrue(hits_box(path[1], (x-1e-6, y-1e-6, x+1e-6, y+1e-6)))
        self.assertFalse(hits_box(path[1], (x, y+.1, x+.001, y+.101)))

    def test_general_cubic_derivative_extrema_and_radius_proof(self):
        curve = ((0, 0), (0, 40), (20, 40), (20, 0))
        self.assertEqual(bounds([curve]), [0, 0, 20, 30])
        self.assertTrue(hits_box(curve, (10, 30, 10, 31)))
        self.assertFalse(hits_box(curve, (10, 30.01, 10, 31)))
        handle = 40*(math.sqrt(2)-1)/3
        quarter = ((0, 0), (handle, 0), (10, 10-handle), (10, 10))
        # The radius is above 10 at both ends, but dips below 10 inside.
        self.assertEqual(certified_radius(quarter, 10), 0)
        lower = certified_radius(quarter, 9.9)
        self.assertGreaterEqual(lower, 9.9)
        self.assertLess(lower, 9.921)
        self.assertIsNone(certified_radius(((0, 0), (1, 0), (3, 0), (6, 0)), 50))

    def test_cusps_zero_velocity_reversals_and_reentry_are_rejected(self):
        cusp = ((0, 0), (10, 0), (0, 0), (10, 0))
        self.assertEqual(certified_radius(cusp, 1), 0)
        almost = ((0, 0), (.2/EMU, 0), (10, 5), (10, 10))
        self.assertEqual(certified_radius(almost, .001), 0)
        degenerate = segments(native_commands((20, 30), (50, 40), "curvedConnector5", {}))
        self.assertFalse(normals_ok(degenerate, "right", "left"))
        self.assertIn(0, map(native_radius, degenerate))
        self.assertFalse(normals_ok([((0, 0), (1, 0)), ((1, 0), (-2, 0))], "right", "right"))
        reentry = [((20, 30), (40, 30)), ((40, 30), (18, 30))]
        self.assertFalse(leaves_node(reentry, "right", T5["a"], 4))
        self.assertFalse(simple_path(reentry))
        self.assertFalse(leaves_node([((20, 30), (20, 38))], "right", T5["a"], 4))

    def test_pairwise_contact_uses_independent_parameters_and_limits_shared_site(self):
        horizontal = [((0, 0), (100, 0))]
        self.assertTrue(path_conflict(horizontal, [((30, -80), (30, 20))], 1))
        self.assertTrue(path_conflict(horizontal, [((0, 0), (70, 0))], 1))
        self.assertFalse(path_conflict(horizontal, [((0, 0), (0, 100))], 1))
        self.assertFalse(path_conflict(horizontal, [((0, 4), (90, 4))], 1))
        self.assertTrue(path_conflict(horizontal, [((0, 0), (0, 70), (40, -60), (90, -60))], 1))


class CurveRouterTests(unittest.TestCase):
    def test_t5_native_auto_locked_and_budget_are_distinct(self):
        before = deepcopy((EDGE, T5))
        result = route()
        self.assertEqual(result, route())
        self.assertEqual(before, (EDGE, T5))
        self.assertEqual(result["status"], "ROUTED")
        self.assertEqual((result["from_port"], result["to_port"]), ("right", "top"))
        self.assertEqual(result["preset"], "curvedConnector4")
        self.assertEqual(result["adjustments"], {"adj1": 15385, "adj2": 500000})
        self.assertEqual(result["bounds"], [20, 5, 65, 25])
        self.assertAlmostEqual(result["min_radius"], 4.261383006286393)
        self.assertTrue(result["native_endpoint_references"])
        json.dumps(result, allow_nan=False)
        fixed = route(edge=LOCKED)
        self.assertEqual((fixed["status"], fixed["reason"]), ("INFEASIBLE", "fixed_axial_native_obstruction"))
        self.assertNotIn("commands", fixed)
        cut = route(routing={"candidate_cap": 1})
        self.assertEqual((cut["status"], cut["candidates"]), ("SEARCH_INCOMPLETE", 1))
        self.assertTrue(cut["budget_reached"])
        self.assertNotIn("commands", cut)

    def test_radius_changes_the_admissible_handle_and_cannot_be_relaxed(self):
        other = route(routing={"min_radius": 4.3})
        self.assertEqual(other["status"], "ROUTED")
        self.assertEqual(other["adjustments"]["adj1"], 16667)
        self.assertGreaterEqual(other["min_radius"], 4.3)
        self.assertGreater(other["checks"]["curvature_penalty"], 0)
        failed = route(routing={"min_radius": 1000})
        self.assertEqual(failed["status"], "SEARCH_INCOMPLETE")
        self.assertIn("radius_unmet_or_unproved", failed["rejections"])

    def test_precise_fallback_is_explicit_and_certifies_encoded_commands(self):
        custom = route(edge=LOCKED, routing={"mode": "precise"})
        self.assertEqual((custom["status"], custom["preset"]), ("ROUTED", "path"))
        self.assertFalse(custom["native_endpoint_references"])
        self.assertGreaterEqual(custom["min_radius"], 4)
        self.assertEqual(sum(c[0] == "C" for c in custom["commands"]), 4)
        for op, *coords in custom["commands"]:
            for v in coords:
                self.assertAlmostEqual(round(v*EMU), v*EMU)
        for segment in segments(custom["commands"]):
            self.assertFalse(hits_box(segment, padded(T5["box"], 6)))
        for obstacle in ([21, 29, 1, 1], [78, 29, 1, 1], [49, 0, 2, 60]):
            bad = route(boxes={**T5, "box": obstacle}, edge=LOCKED, routing={"mode": "precise"})
            self.assertEqual(bad["status"], "SEARCH_INCOMPLETE")
            self.assertNotIn("commands", bad)
        with self.assertRaises(ValueError):
            route(edge={**LOCKED, "arrow": True}, routing={"mode": "precise"})

    def test_line_width_marker_wing_and_emu_boundary(self):
        for offset in (-1, 0, 1):
            boxes = {**T5, "box": [40, 36.02+offset/EMU, 20, 10]}
            result = route(boxes=boxes, edge=LOCKED)
            self.assertEqual(result["status"] == "ROUTED", offset > 0)
        self.assertIsNone(result["min_radius"])
        self.assertEqual(result["length"], 60)
        self.assertEqual(result["ink_bounds"], [19, 29, 62, 2])
        self.assertNotEqual(route(boxes=boxes, edge=LOCKED, stroke_width=3)["status"], "ROUTED")
        boxes = {**T5, "box": [74, 34, 2, 1]}
        plain = route(boxes=boxes, edge=LOCKED, routing={"clearance": 0})
        arrow = route(boxes=boxes, edge={**LOCKED, "arrow": True}, routing={"clearance": 0})
        self.assertEqual(plain["preset"], "line")
        self.assertIn("arrow_clearance", arrow["rejections"])
        self.assertNotEqual(arrow["status"], "ROUTED")
        outside = route(boxes={**T5, "box": [40, 50, 1, 1]}, edge=LOCKED, area=[0, 29, 100, 30])
        self.assertIn("component_bounds", outside["rejections"])

    def test_crossing_prior_changes_the_deterministic_solution_but_never_forced_ports(self):
        prior = [{"edge_id": "other", "status": "ROUTED", "stroke_width": 2,
                  "commands": [["M", 50, 1], ["L", 50, 20]]}]
        free = route(prior=prior)
        self.assertEqual(free["to_port"], "bottom")
        self.assertEqual(free["checks"]["prior_conflicts"], [])
        fixed = route(prior=prior, edge={**LOCKED, "to_port": "top"})
        self.assertEqual(fixed["to_port"], "top")
        self.assertEqual(fixed["checks"]["prior_conflicts"], ["other"])
        self.assertEqual(fixed["checks"]["prior_intersections"], ["other"])

    def test_cross_rank_edge_uses_free_axis_space_and_unoccupied_sites(self):
        # Same centreline, different heights. The 12px difference between
        # top sites is far too small to parametrize a bend by fractions alone.
        boxes = {"a": [126, 208, 192, 84], "b": [488, 208, 192, 84], "c": [850, 196, 192, 108]}
        args = dict(boxes=boxes, area=[0, 0, 1168, 500], routing={"min_radius": 8, "clearance": 8})
        prior = [route(**args, edge={"id": a+b, "from": a, "to": b, "arrow": True})
                 for a, b in (("a", "b"), ("b", "c"))]
        edge = {"id": "ac", "from": "a", "to": "c", "arrow": True}
        chosen = route(**args, edge=edge, prior=prior)
        self.assertEqual((chosen["from_port"], chosen["to_port"]), ("top", "top"))
        self.assertEqual(chosen["preset"], "curvedConnector3")
        self.assertGreater(chosen["adjustments"]["adj1"], 100000)
        self.assertGreaterEqual(chosen["min_radius"], 8)
        self.assertEqual(chosen["checks"]["shared_site_edges"], [])
        self.assertEqual(chosen["checks"]["prior_conflicts"], [])
        equal = {**args, "boxes": {**boxes, "c": [850, 208, 192, 84]}}
        locked = route(**equal, edge={**edge, "from_port": "top", "to_port": "left"}, prior=prior)
        self.assertEqual(locked["preset"], "curvedConnector4")
        self.assertEqual(locked["checks"]["shared_site_edges"], ["bc"])
        self.assertEqual(locked["checks"]["prior_intersections"], [])

    def test_emu_collapse_and_extreme_constraints_never_become_fake_curves(self):
        boxes = {"a": T5["a"], "b": [80, 25+.2/EMU, 10, 10]}
        tiny = route(boxes=boxes, edge=LOCKED, routing={"min_radius": 1e-20})
        self.assertEqual(tiny["status"], "SEARCH_INCOMPLETE")
        self.assertNotIn("commands", tiny)
        with self.assertRaisesRegex(ValueError, "precision"):
            route(boxes={**boxes, "a": [10, 25, .2/EMU, 10]})
        # A regular freeform can round to a straight path at this scale.
        # It has zero curvature and must not report a fabricated finite radius.
        custom = route(boxes=boxes, edge=LOCKED, routing={"mode": "precise", "min_radius": 1e308})
        self.assertIsNone(custom["min_radius"])
        self.assertEqual(custom["bounds"][3], 0)
        boxes = {**boxes, "b": [80, 26, 10, 10]}
        for mode in ("native", "precise"):
            for key in ("clearance", "min_radius"):
                result = route(boxes=boxes, routing={"mode": mode, key: 1e308})
                self.assertEqual(result["status"], "SEARCH_INCOMPLETE")
                json.dumps(result, allow_nan=False)

    def test_many_forced_crossings_are_retained_in_the_selected_result(self):
        prior = [{"edge_id": f"wire-{i}", "status": "ROUTED", "stroke_width": 2,
                  "commands": [["M", 25+i, 1], ["L", 25+i, 59]]} for i in range(48)]
        chosen = route(boxes={"a": T5["a"], "b": T5["b"]}, edge=LOCKED, prior=prior)
        self.assertEqual(chosen["status"], "ROUTED")
        self.assertEqual(chosen["checks"]["prior_intersections"], [e["edge_id"] for e in prior])
        self.assertEqual(chosen["checks"]["prior_count"], len(prior))

    def test_all_port_pairs_keep_both_normal_directions(self):
        boxes = {"a": [190, 190, 20, 20], "b": [390, 330, 20, 20]}
        for a, b in product(PORTS, repeat=2):
            with self.subTest(source=a, target=b):
                result = route(boxes=boxes, edge={**EDGE, "from_port": a, "to_port": b},
                               area=[0, 0, 600, 520])
                self.assertEqual(result["status"], "ROUTED")
                self.assertEqual((result["from_port"], result["to_port"]), (a, b))
                self.assertEqual(result["rotation"], 90 if a in ("top", "bottom") else 0)
                cmd = result["commands"]
                for port, tip, ctrl in ((a, cmd[0][1:], cmd[1][1:3]), (b, cmd[-1][-2:], cmd[-1][-4:-2])):
                    dx, dy = ctrl[0]-tip[0], ctrl[1]-tip[1]
                    size = math.hypot(dx, dy)
                    self.assertEqual((dx/size, dy/size), PORTS[port])

    def test_invalid_inputs_cannot_inject_a_path_or_disable_geometry(self):
        expected = {"mode": "native", "min_radius": 4, "clearance": 4, "candidate_cap": 256}
        self.assertEqual(validate_routing({}), expected)
        for invalid in (None, [], False, {"mode": []}, {"max_radius": 4}, {"min_radius": 0},
                        {"min_radius": 10**1000}, {"clearance": -1}, {"clearance": float("nan")},
                        {"min_radius": math.inf}, {"min_radius": True}, {"candidate_cap": 0},
                        {"candidate_cap": True}, {"candidate_cap": 1.5}, {"candidate_cap": 4097}):
            with self.assertRaises(ValueError):
                validate_routing(invalid)
        for changes in ({"from": []}, {"from": "b"}, {"to": "unknown"}, {"from_port": "auto"},
                        {"arrow": 1}, {"preset": "line"}, {"waypoints": []}, {"adjustments": {}}):
            with self.assertRaises(ValueError):
                route(edge={**EDGE, **changes})
        for args in ({"direction": None}, {"stroke_width": False}, {"stroke_width": 0},
                     {"area": [0, 0, math.inf, 20]}, {"boxes": {**T5, "a": [0, 0, 0, 10]}},
                     {"prior": [{"status": "INFEASIBLE"}]}):
            with self.assertRaises(ValueError):
                route(**args)


if __name__ == "__main__":
    unittest.main()
