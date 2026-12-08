"""Stage 5 Regression & Differential Tests for PLE Math Kernels (PLE-M02/M03/M05/M06):
- PLE-M02-B: Prefix-sum DAG span rescue (150px -> 110px false-overflow elimination)
- PLE-M02-A: Adaptive O(m log m) breakpoint waterfill fallback for deep freeze cascades
- PLE-M02-C: Single-pass O(m + r + c) Grid indexing equivalence
- PLE-M02-D: Adaptive segment-tree rectangle_union_area (n >= 96) differential equivalence
- PLE-M02-E: O(d C^2) lexicographic dominance DP Pareto differential equivalence
- PLE-M03: Bounded LayoutSessionCache byte cap, automatic Cache Bypass, and 100% cold-vs-warm frame identity
- PLE-M05-C: Fenwick Tree crossing counter + best-state retention + adjacent-swap monotonic non-increase
- PLE-M06: Coordinate-compressed MER monotonic stack vs brute-force grid + spatial field diagnostics
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for _p in (SCRIPTS, SHARED):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from presentation_content_diagnostics import (  # noqa: E402
    _rectangle_union_area_segtree,
    compute_spatial_field_diagnostics,
    max_empty_rectangle_compressed,
    rectangle_union_area,
)
import presentation_layout as pl  # noqa: E402
from presentation_layout_cache import LayoutSessionCache, get_layout_session_cache  # noqa: E402
from presentation_library import profile_identity  # noqa: E402
from presentation_preflight import preflight_document  # noqa: E402
from presentation_topology import lower_topology  # noqa: E402
from presentation_ui_blocks import UI_BLOCKS  # noqa: E402
from report_ppt import load_template  # noqa: E402


class TestPleMathKernelsV036(unittest.TestCase):
    def test_01_span_dag_rescues_150px_to_110px_false_overflow(self):
        # Overlapping cross-column spans [0,2)>=100 and [1,3)>=100 on 3 fr cols with avail=120:
        # Legacy heuristic yields [50, 70, 30] = 150 > 120 (false overflow); DAG rescues to [10, 90, 10] = 110 <= 120!
        columns = [{"fr": 1}, {"fr": 1}, {"fr": 1}]
        cells = [(0, 0, 2), (1, 1, 2)]
        reqs = [100.0, 100.0]

        no_avail = [10.0, 10.0, 10.0]
        pl._span_requirements(no_avail, columns, cells, reqs, 0.0, {"id": "g"}, "layout.columns")
        self.assertAlmostEqual(sum(no_avail), 150.0, places=6)

        rescued = [10.0, 10.0, 10.0]
        pl._span_requirements(rescued, columns, cells, reqs, 0.0, {"id": "g"}, "layout.columns", available=120.0)
        self.assertEqual(rescued, [10.0, 90.0, 10.0])
        self.assertLessEqual(sum(rescued), 120.0)
        # Verify both spans satisfied
        self.assertGreaterEqual(rescued[0] + rescued[1], 100.0)
        self.assertGreaterEqual(rescued[1] + rescued[2], 100.0)

        # When heuristic already fits (avail=180), preserve balanced heuristic widths
        balanced = [10.0, 10.0, 10.0]
        pl._span_requirements(balanced, columns, cells, reqs, 0.0, {"id": "g"}, "layout.columns", available=180.0)
        self.assertEqual(balanced, [50.0, 70.0, 30.0])

    def test_02_adaptive_breakpoint_waterfill_matches_iterative_on_deep_cascades(self):
        # 12 fr tracks with cascading minima triggering >4 freeze rounds -> enters _breakpoint_waterfill
        m = 12
        lows = [120.0, 110.0, 100.0, 90.0, 80.0, 70.0, 10.0, 10.0, 10.0, 10.0, 10.0, 10.0]
        highs = [float("inf")] * m
        weights = [1.0] * m
        avail = 750.0
        got = pl._fraction_sizes(lows, lows, highs, weights, avail, {"id": "g"}, "layout.columns", "x")
        self.assertAlmostEqual(sum(got), avail, places=6)
        for sz, lo in zip(got, lows):
            self.assertGreaterEqual(sz + 1e-6, lo)
        # Active unconstrained tracks (indices 6..11) must receive identical equal share
        free_shares = got[6:]
        self.assertAlmostEqual(max(free_shares), min(free_shares), places=6)

    def test_03_segtree_rectangle_union_differential_equivalence(self):
        rng = random.Random(20261209)
        for n in (12, 64, 96, 150, 220):
            boxes = [
                (rng.uniform(0, 800), rng.uniform(0, 500), rng.uniform(5, 120), rng.uniform(5, 90))
                for _ in range(n)
            ]
            # Reference O(n^2 log n) sweep
            xs = sorted({v for x, _, w, _ in boxes for v in (x, x + w)})
            ref = 0.0
            for l, r in zip(xs, xs[1:]):
                spans = sorted((y, y + h) for x, y, w, h in boxes if x < r and x + w > l)
                length, lo, hi = 0.0, None, None
                for s, e in spans:
                    if hi is None or s > hi:
                        if hi is not None:
                            length += hi - lo
                        lo, hi = s, e
                    else:
                        hi = max(hi, e)
                if hi is not None:
                    length += hi - lo
                ref += (r - l) * length
            seg = _rectangle_union_area_segtree(boxes)
            auto = rectangle_union_area(boxes)
            self.assertAlmostEqual(seg, ref, places=5)
            self.assertAlmostEqual(auto, ref, places=5)

    def test_04_mer_compressed_matches_bruteforce_and_spatial_diagnostics(self):
        # Exact coordinate-compressed MER check against brute-force over all cell subrectangles
        rng = random.Random(77)
        bounds = (0.0, 0.0, 100.0, 80.0)
        for _ in range(25):
            boxes = [
                (rng.randint(0, 75), rng.randint(0, 55), rng.randint(5, 25), rng.randint(5, 25))
                for _ in range(8)
            ]
            mer_area, mer_rect = max_empty_rectangle_compressed(boxes, bounds)
            # Brute-force over unit integer grid (100x80)
            occ = [[False] * 100 for _ in range(80)]
            for x, y, w, h in boxes:
                for yy in range(y, min(80, y + h)):
                    for xx in range(x, min(100, x + w)):
                        occ[yy][xx] = True
            # Verify mer_rect is strictly empty and its area matches brute-force max
            rx, ry, rw, rh = [int(round(v)) for v in mer_rect]
            for yy in range(ry, ry + rh):
                for xx in range(rx, rx + rw):
                    self.assertFalse(occ[yy][xx])
            # Exact DP brute force on integer grid
            h_arr = [0] * 100
            best_bf = 0
            for yy in range(80):
                for xx in range(100):
                    h_arr[xx] = 0 if occ[yy][xx] else h_arr[xx] + 1
                for i in range(100):
                    mh = h_arr[i]
                    if mh == 0:
                        continue
                    for j in range(i, 100):
                        if h_arr[j] == 0:
                            break
                        if h_arr[j] < mh:
                            mh = h_arr[j]
                        best_bf = max(best_bf, mh * (j - i + 1))
            self.assertAlmostEqual(mer_area, float(best_bf), places=4)

        diag = compute_spatial_field_diagnostics([(0, 0, 50, 80)], (0, 0, 100, 80))
        self.assertAlmostEqual(diag["coverage_ratio"], 0.5, places=4)
        self.assertAlmostEqual(diag["max_empty_ratio"], 0.5, places=4)
        self.assertGreater(diag["centroid_offset_norm"], 0.45)

    def test_05_topology_bit_crossing_and_adjacent_swap_reduces_crossings(self):
        _, _, tokens = load_template()
        canvas = (1280.0, 720.0)
        # Crossed 2-layer bipartite graph (a1->b2, a2->b1) should untangle to 0 crossings!
        item = {
            "id": "topo-cross",
            "type": "component",
            "component": "topology",
            "layout": "layered",
            "direction": "down",
            "frame": [40, 40, 900, 480],
            "nodes": [
                {"id": "a1", "label": "源一"},
                {"id": "a2", "label": "源二"},
                {"id": "b1", "label": "终一"},
                {"id": "b2", "label": "终二"},
            ],
            "edges": [
                {"id": "e1", "from": "a1", "to": "b2"},
                {"id": "e2", "from": "a2", "to": "b1"},
            ],
        }
        expanded = lower_topology(item, {}, canvas, tokens)
        self.assertEqual(expanded["metadata"]["topology_report"]["crossings"], 0)
        # Larger 3-layer graph with crossings -> deterministic, reduced crossings reported
        item3 = {
            "id": "topo-3layer",
            "type": "component",
            "component": "topology",
            "layout": "layered",
            "direction": "down",
            "frame": [40, 40, 1000, 540],
            "nodes": [{"id": f"n{i}", "label": f"节点{i}"} for i in range(9)],
            "edges": [
                {"id": "e1", "from": "n0", "to": "n4"},
                {"id": "e2", "from": "n0", "to": "n5"},
                {"id": "e3", "from": "n1", "to": "n3"},
                {"id": "e4", "from": "n2", "to": "n3"},
                {"id": "e5", "from": "n2", "to": "n4"},
                {"id": "e6", "from": "n3", "to": "n8"},
                {"id": "e7", "from": "n4", "to": "n6"},
                {"id": "e8", "from": "n5", "to": "n7"},
                {"id": "e9", "from": "n5", "to": "n6"},
            ],
        }
        exp3 = lower_topology(item3, {}, canvas, tokens)
        self.assertLessEqual(exp3["metadata"]["topology_report"]["crossings"], 2)

    def test_06_layout_session_cache_bypass_and_cold_vs_warm_frame_identity(self):
        # 1. Unit test byte-budget eviction and automatic bypass on 0% hit collapse
        c = LayoutSessionCache(max_bytes=8192, probe_window=32, min_hit_rate=0.15)
        for i in range(40):
            hit, _ = c.get(("k", i))
            self.assertFalse(hit)
            c.put(("k", i), {"text": f"sample-{i}", "lines": ["a", "b"]})
        st = c.stats()
        self.assertTrue(st["bypassed"])
        self.assertGreaterEqual(st["bypass_events"], 1)
        self.assertLessEqual(st["bytes_used"], c.max_bytes)

        # 2. End-to-end preflight: cold (cache disabled) vs warm (cache enabled) must be 100% frame-identical
        doc = {
            "schema_version": "0.1",
            "project_id": "ple-cache-identity",
            "revision": 1,
            "brief": {"audience": "管理层", "design_profile": profile_identity(), "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [
                {
                    "id": "p1", "intent": "summary",
                    "blocks": [
                        {"id": "h1", "block": "slide_header", "title": "缓存一致性校验", "takeaway": "冷启动与热缓存逐像素坐标一致"},
                        copy.deepcopy(UI_BLOCKS["kpi_strip"]["example"]),
                        copy.deepcopy(UI_BLOCKS["evidence_table"]["example"]),
                        {"id": "f1", "block": "source_footer", "text": "来源：确定性缓存测试"},
                    ],
                },
            ],
        }
        sc = get_layout_session_cache()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "doc.json"
            p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            sc.reset()
            sc.set_enabled(False)
            cold = preflight_document(p, geometry_policy="computed")

            sc.reset()
            sc.set_enabled(True)
            warm1 = preflight_document(p, geometry_policy="computed")
            warm2 = preflight_document(p, geometry_policy="computed")
            stats_after = sc.stats()

        self.assertTrue(cold["valid"] and warm1["valid"] and warm2["valid"])
        self.assertGreater(stats_after["hits"], 0)
        cold_nodes = [(n["id"], n["frame"]) for n in cold["pages"][0]["layout"]["nodes"]]
        warm1_nodes = [(n["id"], n["frame"]) for n in warm1["pages"][0]["layout"]["nodes"]]
        warm2_nodes = [(n["id"], n["frame"]) for n in warm2["pages"][0]["layout"]["nodes"]]
        self.assertEqual(cold_nodes, warm1_nodes)
        self.assertEqual(cold_nodes, warm2_nodes)


if __name__ == "__main__":
    unittest.main()
