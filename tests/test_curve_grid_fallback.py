"""Candidate generation for explicitly selected, non-snapping curves."""
from __future__ import annotations

from copy import deepcopy
from itertools import product
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src" / "how-to-report" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from presentation_curve_fallback import precise_candidates
from presentation_curve_geometry import certified_radius, hits_box, leaves_node, normals_ok, padded, segments, simple_path


NORMALS = {"top": (0, -1), "bottom": (0, 1), "right": (1, 0), "left": (-1, 0)}
T5_OBSTACLES = [[40, 20, 20, 20]]
T5 = dict(start=[20, 30], end=[80, 30], from_port="right", to_port="left", area=[0, 0, 100, 60],
          obstacles=T5_OBSTACLES, clearance=4, min_radius=4, stroke_width=2, limit=256)
CHICANE_OBSTACLES = [[80, 0, 40, 130], [180, 70, 40, 150]]
CHICANE = dict(start=[20, 110], end=[280, 110], from_port="right", to_port="left", area=[0, 0, 300, 220],
               obstacles=CHICANE_OBSTACLES)


def _candidates(**patch):
    return precise_candidates(**{**T5, **patch})


def _port(box, side):
    x, y, w, h = box
    dx, dy = NORMALS[side]
    return x + (1 + dx) * w / 2, y + (1 + dy) * h / 2


class PreciseCandidatesTests(unittest.TestCase):
    def test_same_height_first_detour_has_four_tangent_corners_and_strict_clearance(self):
        command_list, = _candidates(limit=1)
        path = segments(command_list)
        self.assertTrue(normals_ok(path, "right", "left"))
        self.assertTrue(simple_path(path))
        self.assertEqual(sum(cmd[0] == "C" for cmd in command_list), 4)
        for segment in path:
            # Here even whole control boxes miss the T5 obstacle expanded
            # by the clearance plus the two half widths and rounding room.
            xs, ys = zip(*segment)
            self.assertTrue(max(xs) < 33.98 or min(xs) > 66.02 or max(ys) < 13.98 or min(ys) > 46.02)
            if len(segment) == 4:
                a, b, c, d = segment
                radius = abs(d[0] - a[0])
                self.assertAlmostEqual(abs(d[1] - a[1]), radius)
                handle = 4 * (math.sqrt(2) - 1) * radius / 3
                self.assertAlmostEqual(math.dist(a, b), handle)
                self.assertAlmostEqual(math.dist(c, d), handle)
                self.assertGreaterEqual(certified_radius(segment, 4), 4)

    def test_clear_axis_is_straight_but_closed_stubs_and_wall_do_not_get_a_shortcut(self):
        self.assertEqual(next(_candidates(obstacles=[])), [["M", 20, 30], ["L", 80, 30]])
        for obstacle in ([21, 28, 1, 4], [78, 28, 1, 4], [50, 0, 2, 60]):
            with self.subTest(obstacle=obstacle):
                self.assertEqual(list(_candidates(obstacles=[obstacle])), [])
        self.assertEqual(list(_candidates(start=[20, 30], end=[20, 30])), [])

    def test_alternating_barriers_need_a_six_corner_detour_in_either_orientation(self):
        vertical = dict(start=[110, 20], end=[110, 280], from_port="bottom", to_port="top",
                        area=[0, 0, 220, 300], obstacles=[[0, 80, 130, 40], [70, 180, 150, 40]])
        for problem in (CHICANE, vertical):
            with self.subTest(source=problem["from_port"]):
                commands = next(_candidates(**problem))
                path = segments(commands)
                self.assertEqual(sum(cmd[0] == "C" for cmd in commands), 6)
                self.assertTrue(normals_ok(path, problem["from_port"], problem["to_port"]))
                self.assertTrue(simple_path(path))
                for seg in path:
                    self.assertNotEqual(certified_radius(seg, 4), 0)
                    self.assertFalse(any(hits_box(seg, padded(b, 6.02)) for b in problem["obstacles"]))

    def test_no_grid_work_for_a_simple_spine_and_no_emission_after_failed_search(self):
        with patch("presentation_curve_fallback.route_grid_orthogonal") as search:
            self.assertTrue(list(_candidates(obstacles=[*T5_OBSTACLES, [45, 27, 1, 1]])))
            search.assert_not_called()
            search.return_value = {"status": "SEARCH_INCOMPLETE"}
            self.assertEqual(list(_candidates(**CHICANE)), [])
            search.assert_called_once()
            self.assertLessEqual(search.call_args.kwargs["node_cap"], 4096)
        # A thin wall between the two staggered blocks must not disappear
        # when the physical coordinates are mapped to channel indices.
        wall = [150, 0, .001, 220]
        self.assertEqual(list(_candidates(**{**CHICANE, "obstacles": [*CHICANE_OBSTACLES, wall]})), [])

    def test_direct_run_changes_at_the_closed_clearance_boundary(self):
        # The obstacle and the wire each contribute half of their 2px stroke.
        for delta, expected in ((-1/9525, False), (0, False), (1/9525, True)):
            obstacle = [40, 36.02 + delta, 20, 4]
            first = next(_candidates(obstacles=[obstacle]))
            self.assertEqual(len(first) == 2, expected)

    def test_port_pairs_have_a_verified_proposal_for_diagonal_horizontal_and_vertical_boxes(self):
        src = [100, 100, 60, 40]
        for dst in ([320, 220, 60, 40], [320, 100, 60, 40], [100, 220, 60, 40]):
            for fp, tp in product(NORMALS, repeat=2):
                with self.subTest(dst=dst, fp=fp, tp=tp):
                    proposals = _candidates(start=_port(src, fp), end=_port(dst, tp), from_port=fp,
                                            to_port=tp, area=[0, 0, 500, 360], obstacles=[])
                    for cmds in proposals:
                        path = segments(cmds)
                        self.assertEqual(path[0][0], _port(src, fp))
                        self.assertEqual(path[-1][-1], _port(dst, tp))
                        self.assertTrue(normals_ok(path, fp, tp))
                        backwards = [tuple(reversed(seg)) for seg in reversed(path)]
                        if (simple_path(path) and leaves_node(path, fp, src, 6.02)
                                and leaves_node(backwards, tp, dst, 6.02)
                                and all(certified_radius(seg, 4) != 0 for seg in path)):
                            break
                    else:
                        self.fail("no candidate verified for a spacious pair of nodes")

    def test_repeated_calls_preserve_the_input_and_limit_proposals(self):
        data = deepcopy(T5)
        data["limit"] = 3
        original = deepcopy(data)
        gen = precise_candidates(**data)
        self.assertIs(iter(gen), gen)
        first = list(gen)
        self.assertEqual(len(first), 3)
        self.assertEqual(len({repr(c) for c in first}), 3)
        self.assertEqual(first, list(precise_candidates(**data)))
        self.assertEqual(data, original)
        self.assertEqual(list(_candidates(limit=0)), [])
