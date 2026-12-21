"""Measured spacing of two native branches sharing a fixed station."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(SKILL / "scripts"), str(PROJECT / "skill-src/shared/scripts")]

from presentation_compiler import build_project
from presentation_curve_geometry import EMU
from presentation_preflight import preflight_document
from presentation_topology import TopologyError, lower_topology
from presentation_topology_offsets import fork_gap, route_connection
from report_ppt import TemplateInputError, load_template


def branch(offset=91, *, down=False, radius=8, **options):
    source, target = ("bottom", "top") if down else ("right", "left")
    cross = 2*offset-20
    return {
        "id": "fork", "type": "component", "component": "topology", "layout": "tree",
        "direction": "down" if down else "right", "frame": [60, 35, 680, 640],
        "node_width": cross if down else 96, "node_height": 96 if down else cross,
        "node_padding": 2, "arrow": True, "style": {"stroke_width": 3},
        "routing": {"clearance": 6, "min_radius": radius, "candidate_cap": 1},
        "nodes": [{"id": key, "label": key, "shape": "rect"} for key in "PQR"],
        "edges": [{"id": "e"+key, "from": "P", "to": key, "from_port": source, "to_port": target}
                  for key in "QR"], **options,
    }


def routing(group):
    return group["metadata"]["topology_report"]["routing"]


class ForkGapTests(unittest.TestCase):
    def lower(self, graph):
        before = copy.deepcopy(graph)
        try:
            return lower_topology(graph, {}, [1280, 720], load_template()[2])
        finally:
            self.assertEqual(graph, before)

    def rejected(self, graph):
        with self.assertRaises(TopologyError) as failure:
            self.lower(graph)
        result = failure.exception.diagnostic
        self.assertEqual(result["status"], "SEARCH_INCOMPLETE")
        self.assertEqual(result["candidates"], 1)
        return result

    def test_measured_default_matches_explicit_control_in_both_directions(self):
        cases = [(60, 36), (61, 37), (62, 37), (66, 38), (74, 40), (82, 42),
                 (91, 45), (102, 47), (122, 52), (140, 55)]
        for down in (False, True):
            for offset, gap in cases:
                with self.subTest(down=down, offset=offset):
                    graph = branch(offset, down=down, layout="layered" if down else "tree")
                    with patch("presentation_topology_offsets.route_connection", wraps=route_connection) as solve:
                        actual = self.lower(graph)
                    self.assertEqual(solve.call_count, 2)
                    control = self.lower({**graph, "layer_gap": gap})
                    self.assertEqual(actual["children"], control["children"])
                    self.assertNotIn("layer_gap_reflow", routing(control))
                    detail = routing(actual)["layer_gap_reflow"]
                    self.assertEqual(detail["selected_gap_px"], gap)
                    self.assertEqual(detail["initial_gap_px"], 36)
                    self.assertEqual(detail["status"], "unchanged" if gap == 36 else "expanded")
                    self.assertEqual(detail["spare_px"], detail["available_gap_px"]-gap)
                    for edge in routing(actual)["edges"]:
                        self.assertEqual(edge["candidates"], 1)
                        self.assertEqual(edge["preset"], "curvedConnector3")
                        self.assertTrue(edge["native_binding"] and edge["arrow"])
                        self.assertGreaterEqual(edge["min_radius"], 8)
                        self.assertAlmostEqual(edge["min_radius"], 3*gap**2/(8*offset))
                        self.assertEqual(edge["checks"]["prior_intersections"], [])

    def test_unequal_children_use_both_spans_in_layout_order(self):
        for down in (False, True):
            graph = branch(down=down)
            graph["edges"].reverse()
            size = "width" if down else "height"
            graph["nodes"][1][size] = 100
            graph["nodes"][2][size] = 200
            detail = routing(self.lower(graph))["layer_gap_reflow"]
            self.assertEqual(detail["cross_spans_px"], {"Q": 110, "R": 60})
            self.assertEqual(detail["selected_gap_px"], 49)
            self.assertEqual(detail["gap_bounds_px"], [math.sqrt(64*110/3), 3*60**2/64])
            graph["nodes"][1][size] = 40
            failed = self.rejected(graph)["layer_gap_reflow"]
            self.assertEqual(failed["reason"], "disjoint_radius_intervals")
            self.assertEqual(failed["selected_gap_px"], 36)

    def test_emu_rounding_tight_slots_and_no_space(self):
        # 60.75 would just meet radius 8 in design space. It rounds up in EMU.
        self.rejected(branch(60.75, layer_gap=36))
        detail = routing(self.lower(branch(60.75)))["layer_gap_reflow"]
        self.assertGreater(detail["gap_bounds_px"][0], 36)
        tight = routing(self.lower(branch(frame=[60, 35, 260.1, 640])))["layer_gap_reflow"]
        self.assertGreater(tight["selected_gap_px"], math.sqrt(64*91/3))
        self.assertLessEqual(tight["selected_gap_px"], 44.1)
        self.assertAlmostEqual(tight["selected_gap_px"]*EMU, round(tight["selected_gap_px"]*EMU))
        failed = self.rejected(branch(frame=[60, 35, 252, 640]))
        detail = failed["layer_gap_reflow"]
        self.assertEqual(detail["reason"], "insufficient_space")
        self.assertEqual((detail["selected_gap_px"], detail["suggested_gap_px"]), (36, 45))
        self.assertIn(detail["suggestion"], failed["suggestions"])

    def test_closed_limits_require_both_design_and_emu_radii(self):
        for down in (False, True):
            for offset, radius, gap in ((96, 9, 48), (40, 15, 40), (48, 18, 48)):
                with self.subTest(down=down, offset=offset):
                    graph = branch(offset, down=down, radius=radius)
                    if offset == 96:
                        graph["frame"][2+int(down)] = 264
                    actual = self.lower(graph)
                    self.assertEqual(actual["children"], self.lower({**graph, "layer_gap": gap})["children"])
                    result = routing(actual)
                    detail = result["layer_gap_reflow"]
                    self.assertTrue(detail["closed_bound"])
                    self.assertEqual(detail["selected_gap_px"], gap)
                    self.assertEqual(detail["gap_bounds_px"], [gap, 384 if offset == 96 else gap])
                    self.assertEqual([e["min_radius"] for e in result["edges"]], [radius, radius])
        less = self.rejected(branch(96, radius=9, frame=[60, 35, math.nextafter(264, 0), 640]))
        self.assertEqual(less["layer_gap_reflow"]["reason"], "insufficient_space")
        self.assertEqual(less["layer_gap_reflow"]["suggested_gap_px"], 48)
        more = routing(self.lower(branch(96, radius=9, frame=[60, 35, 264+2/EMU, 640])))
        self.assertGreater(more["layer_gap_reflow"]["selected_gap_px"], 48)
        self.assertNotIn("closed_bound", more["layer_gap_reflow"])
        high = self.rejected(branch(96, radius=math.nextafter(9, 10), frame=[60, 35, 264, 640]))
        self.assertEqual(high["layer_gap_reflow"]["selected_gap_px"], 36)
        low = routing(self.lower(branch(96, radius=math.nextafter(9, 0), frame=[60, 35, 264, 640])))
        self.assertEqual(low["layer_gap_reflow"]["selected_gap_px"], 48)
        # The continuous overlap is strictly between two adjacent EMUs.
        slot = self.rejected(branch(40+.31/EMU, radius=15-.375*.15/EMU))["layer_gap_reflow"]
        self.assertEqual(slot["reason"], "no_verified_emu_gap")
        lo, hi = slot["gap_bounds_px"]
        self.assertTrue(40 < lo < hi < 40+1/EMU)
        blocked = branch(40, radius=15)
        blocked["routing"]["clearance"] = 40
        self.assertEqual(self.rejected(blocked)["rejections"], {"arrow_clearance": 1})

    def test_node_clearance_also_applies_between_ranks(self):
        for down in (False, True):
            for span, gap, radius in ((90, 40, 8), (150, 50, 8), (90, 40, 6)):
                graph = branch(down=down, node_gap=gap, radius=radius)
                graph["node_width" if down else "node_height"] = span
                graph["frame"][2+int(down)] = 216+gap
                actual = self.lower(graph)
                self.assertEqual(actual["children"], self.lower({**graph, "layer_gap": gap})["children"])
                detail = routing(actual)["layer_gap_reflow"]
                self.assertEqual(detail["reason"], "default_below_node_gap")
                self.assertLess(detail["gap_bounds_px"][0], gap)
                for key in ("node_gap_px", "required_gap_px", "selected_gap_px"):
                    self.assertEqual(detail[key], gap)
                graph["frame"][2+int(down)] -= 1
                with self.assertRaises(TopologyError) as failed:
                    self.lower(graph)
                diagnostic = failed.exception.diagnostic
                self.assertEqual(diagnostic["reason"], "node_overlap")
                self.assertEqual(diagnostic["layer_gap_reflow"]["reason"], "insufficient_space")
                self.assertEqual(diagnostic["layer_gap_reflow"]["selected_gap_px"], 36)
                self.assertNotIn("candidates", diagnostic)
        with self.assertRaises(TopologyError) as conflict:
            self.lower(branch(node_height=40, node_gap=50, radius=16))
        detail = conflict.exception.diagnostic["layer_gap_reflow"]
        self.assertEqual(detail["reason"], "node_gap_above_radius_bound")
        self.assertEqual(detail["selected_gap_px"], 36)

    def test_author_locks_and_out_of_scope_modes(self):
        for opts in ({"layer_gap": 36}, {"coordinate_refiner": "pava"},
                     {"coordinate_refiner": None}, {"coordinate_refiner": ""}):
            self.assertNotIn("layer_gap_reflow", self.rejected(branch(**opts)))
        with self.assertRaisesRegex(TemplateInputError, "layer_gap"):
            self.lower(branch(layer_gap=None))
        graph = branch(60)
        del graph["edges"][1]["to_port"]
        self.assertNotIn("layer_gap_reflow", routing(self.lower(graph)))
        graph = branch(60, arrow=False)
        graph["routing"]["mode"] = "precise"
        self.assertNotIn("layer_gap_reflow", routing(self.lower(graph)))

    def test_extremes_do_not_publish_infinite_bounds_or_shrink_the_gap(self):
        tiny = routing(self.lower(branch(radius=1e-310)))["layer_gap_reflow"]
        huge = self.rejected(branch(radius=1e308))["layer_gap_reflow"]
        short = self.rejected(branch(30, radius=10))["layer_gap_reflow"]
        collapsed = fork_gap(layers=[["P"], ["Q", "R"]], edges=branch()["edges"], down=False,
                             sizes={"Q": [96, .5/EMU], "R": [96, 100]}, node_gap=0,
                             initial=36, available=200, radius=1e-310)
        self.assertIsNotNone(collapsed)
        for result in (tiny, huge, short, collapsed):
            self.assertIsNotNone(result)
            self.assertEqual(result["selected_gap_px"], 36)
            json.dumps(result, allow_nan=False)
        self.assertEqual(short["reason"], "default_above_range")
        self.assertEqual(huge["reason"], "short_cross_span")

    def test_whole_path_checks_and_prior_proximity_are_retained(self):
        for clearance, cause in ((15, "endpoint_clearance"), (25, "obstacle:R")):
            graph = branch()
            graph["routing"]["clearance"] = clearance
            failed = self.rejected(graph)
            self.assertEqual(failed["layer_gap_reflow"]["status"], "expanded")
            self.assertEqual(failed["rejections"], {cause: 1})
        graph = branch(80, style={"stroke_width": 1.5})
        graph["routing"]["clearance"] = 2
        checks = routing(self.lower(graph))["edges"][1]["checks"]
        self.assertEqual(checks["prior_intersections"], [])
        self.assertEqual(checks["prior_conflicts"], ["eQ"])

    def test_computed_measure_and_build_share_routes(self):
        sample = SKILL/"assets/design-system/examples/curve-topology.json"
        author = json.loads(sample.read_text(encoding="utf-8"))
        author["pages"] = author["pages"][1:2]
        graph = branch(down=True)
        del graph["id"], graph["frame"]
        author["pages"][0]["layout"]["children"][1]["element"] = graph
        measured = preflight_document(author, geometry_policy="computed")
        self.assertTrue(measured["valid"])
        with tempfile.TemporaryDirectory(prefix="measured-fork-") as temp:
            dest = Path(temp)/"built"
            built = build_project(author, dest, geometry_policy="computed")
            path = dest/built["pages"][0]["layout"]["report_ref"]
            routes = json.loads(path.read_text(encoding="utf-8"))["report"]["topology_routes"]
        self.assertEqual(routes, measured["pages"][0]["layout"]["topology_routes"])
        self.assertEqual(routes[0]["layer_gap_reflow"]["selected_gap_px"], 45)


if __name__ == "__main__":
    unittest.main()
