"""Tests for v0.37 P1-2 Route IR v0.1 & Native Editable Multi-Segment Connectors (20 obstacle fixtures + OOXML PPTX build)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTR_SCRIPTS = PROJECT_ROOT / "skill-src" / "how-to-report" / "scripts"
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
for p in (HTR_SCRIPTS, SHARED_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import presentation_route_ir as route_ir  # noqa: E402


P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


class RouteIRAndNativeConnectorTests(unittest.TestCase):
    def test_all_10_engineering_route_fixtures_match_exact_oracles(self):
        fixtures_path = PROJECT_ROOT / "evaluation" / "vcb" / "engineering-fixtures.jsonl"
        route_cases = [
            json.loads(line)
            for line in fixtures_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and json.loads(line).get("module") == "PLE-M05"
        ]
        self.assertEqual(len(route_cases), 10)
        for case in route_cases:
            inp = case["input"]
            oracle = case["oracle"]
            res = route_ir.route_grid_orthogonal(
                grid_max=tuple(inp["grid_max"]),
                start=tuple(inp["start"]),
                end=tuple(inp["end"]),
                blocked_rects_inclusive=[tuple(r) for r in inp["blocked_rects_inclusive"]],
                bend_penalty=int(inp["bend_penalty"]),
            )
            if oracle["status"] == "feasible":
                self.assertEqual(res["status"], "ROUTED", f"{case['id']} expected ROUTED, got {res}")
                self.assertEqual(res["objective"], oracle["min_objective"], f"{case['id']} objective mismatch")
            else:
                self.assertEqual(res["status"], "INFEASIBLE", f"{case['id']} expected INFEASIBLE, got {res}")

    def test_10_additional_synthetic_obstacle_and_budget_cutoff_cases(self):
        # 10 additional obstacle routing cases (total = 20 obstacle-routing tests!)
        extra_cases = [
            # (name, grid, start, end, rects, bend_pen, cap, expected_status)
            ("u_turn_around_center", (12, 10), (2, 5), (10, 5), [(5, 2, 7, 8)], 2, 20000, "ROUTED"),
            ("double_chicanes", (16, 10), (1, 5), (15, 5), [(4, 0, 5, 7), (10, 3, 11, 10)], 2, 20000, "ROUTED"),
            ("reverse_right_to_left", (12, 8), (11, 4), (1, 4), [(5, 3, 7, 5)], 2, 20000, "ROUTED"),
            ("bottom_to_top_detour", (10, 12), (5, 11), (5, 1), [(2, 5, 8, 7)], 2, 20000, "ROUTED"),
            ("s_corridor_tight", (14, 8), (1, 1), (13, 7), [(4, 0, 5, 6), (9, 2, 10, 8)], 2, 20000, "ROUTED"),
            ("box_enclosing_end", (10, 10), (1, 5), (8, 5), [(7, 4, 9, 4), (7, 6, 9, 6), (7, 4, 7, 6), (9, 4, 9, 6)], 2, 20000, "INFEASIBLE"),
            ("full_horizontal_barrier", (10, 10), (5, 1), (5, 9), [(0, 5, 10, 5)], 2, 20000, "INFEASIBLE"),
            ("tight_budget_cutoff_returns_search_incomplete", (20, 20), (1, 1), (19, 19), [(6, 0, 7, 17), (13, 3, 14, 20)], 2, 15, "SEARCH_INCOMPLETE"),
            ("zero_bend_penalty_shortcut", (10, 8), (1, 4), (9, 4), [(4, 3, 6, 5)], 0, 20000, "ROUTED"),
            ("start_to_top_corner_detour", (12, 10), (1, 9), (11, 1), [(3, 2, 9, 7)], 3, 20000, "ROUTED"),
        ]
        self.assertEqual(len(extra_cases), 10)
        for name, gmax, st, en, rects, bp, cap, expected in extra_cases:
            res = route_ir.route_grid_orthogonal(
                grid_max=gmax, start=st, end=en,
                blocked_rects_inclusive=rects, bend_penalty=bp, node_cap=cap,
            )
            self.assertEqual(res["status"], expected, f"{name}: got {res}")
            if expected == "ROUTED":
                self.assertEqual(res["waypoints"][0], list(st))
                self.assertEqual(res["waypoints"][-1], list(en))
                # Verify zero penetration of every obstacle box using Route IR validator
                spec = {
                    "schema_version": route_ir.ROUTE_IR_SCHEMA,
                    "id": f"rt-{name}",
                    "from_id": "n-start",
                    "to_id": "n-end",
                    "from_port": "right",
                    "to_port": "left",
                    "status": "ROUTED",
                    "waypoints": res["waypoints"],
                    "obstacles": [
                        {"id": f"obs-{i}", "frame": [r[0], r[1], r[2] - r[0], r[3] - r[1]]}
                        for i, r in enumerate(rects)
                    ],
                }
                vrep = route_ir.validate_route_ir(spec)
                self.assertTrue(vrep["valid"], f"{name} validator failed: {vrep['errors']}")

    def test_route_ir_rejects_obstacle_penetration_and_non_orthogonal_segments(self):
        pen = {
            "schema_version": route_ir.ROUTE_IR_SCHEMA,
            "id": "bad-pen",
            "from_id": "a",
            "to_id": "b",
            "from_port": "right",
            "to_port": "left",
            "status": "ROUTED",
            "waypoints": [[100, 200], [500, 200]],
            "obstacles": [{"id": "mid", "frame": [250, 150, 100, 100]}],
        }
        rep = route_ir.validate_route_ir(pen)
        self.assertFalse(rep["valid"])
        self.assertIn("mid", rep["obstacle_hits"])

        diag = {
            "schema_version": route_ir.ROUTE_IR_SCHEMA,
            "id": "bad-diag",
            "from_id": "a",
            "to_id": "b",
            "from_port": "right",
            "to_port": "left",
            "status": "ROUTED",
            "waypoints": [[100, 200], [300, 350]],
        }
        self.assertFalse(route_ir.validate_route_ir(diag)["valid"])

    def test_native_pptx_export_straight_bent_and_multi_segment_orthogonal_connectors(self):
        # Build a real slide containing:
        # 1. Existing straight connector (preset="line", arrow=True) -> zero regression
        # 2. Native bentConnector3 with adjustments={"adj1": 65000} and arrow=True -> single native <p:cxnSp>
        # 3. 5-segment obstacle-avoiding orthogonal Route IR connector with arrow=True -> native <p:grpSp> of <p:cxnSp>
        route_detour = {
            "schema_version": route_ir.ROUTE_IR_SCHEMA,
            "id": "c-ortho-detour",
            "from_id": "box-a",
            "to_id": "box-c",
            "from_port": "right",
            "to_port": "left",
            "status": "ROUTED",
            "start_marker": "none",
            "end_marker": "arrow",
            "waypoints": [
                [240, 220],
                [310, 220],
                [310, 120],
                [830, 120],
                [830, 220],
                [900, 220],
            ],
            "obstacles": [{"id": "box-obstacle", "frame": [460, 160, 220, 140]}],
        }
        ortho_elem = route_ir.lower_route_to_scene_connector(route_detour, stroke="#1D4ED8", stroke_width=2.5)

        author = {
            "schema_version": "0.1",
            "project_id": "route-ir-native-spike",
            "revision": 1,
            "brief": {"audience": "工程复核", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [{
                "id": "p1-connectors",
                "kind": "scene",
                "intent": "process",
                "job": "Verify straight, bentConnector3, and multi-segment orthogonal native connectors",
                "notes": "Native connector OOXML verification slide.",
                "elements": [
                    {"id": "box-a", "type": "shape", "shape": "roundRect", "frame": [80, 180, 160, 80], "fill": "#EFF6FF", "stroke": "#1D4ED8"},
                    {"id": "box-obstacle", "type": "shape", "shape": "rect", "frame": [460, 160, 220, 140], "fill": "#FEF2F2", "stroke": "#DC2626"},
                    {"id": "box-c", "type": "shape", "shape": "roundRect", "frame": [900, 180, 160, 80], "fill": "#ECFDF5", "stroke": "#059669"},
                    {"id": "box-d", "type": "shape", "shape": "roundRect", "frame": [500, 440, 160, 80], "fill": "#F8FAFC", "stroke": "#334155"},
                    {"id": "box-e", "type": "shape", "shape": "roundRect", "frame": [900, 520, 160, 80], "fill": "#F8FAFC", "stroke": "#334155"},
                    # 1. Straight connector (existing baseline)
                    {
                        "id": "c-straight", "type": "connector",
                        "from": "box-a", "to": "box-d",
                        "from_port": "bottom", "to_port": "left",
                        "preset": "line", "arrow": True, "stroke": "#334155", "stroke_width": 2,
                    },
                    # 2. Native bentConnector3 with arrow & adj1 adjustment
                    {
                        "id": "c-bent3", "type": "connector",
                        "from": "box-d", "to": "box-e",
                        "from_port": "right", "to_port": "left",
                        "preset": "bentConnector3", "adjustments": {"adj1": 65000},
                        "arrow": True, "stroke": "#059669", "stroke_width": 2,
                    },
                    # 2b. Reversed-direction native bentConnector3 (right-to-left & bottom-to-top return arrow)
                    {
                        "id": "c-bent3-rev", "type": "connector",
                        "from": "box-e", "to": "box-d",
                        "from_port": "top", "to_port": "right",
                        "preset": "bentConnector3",
                        "arrow": True, "stroke": "#D97706", "stroke_width": 2, "stroke_dash": "dash",
                    },
                    # 3. Multi-segment obstacle-avoiding Route IR connector
                    ortho_elem,
                ],
            }],
        }

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            author_path = tdir / "author.json"
            build_dir = tdir / "build"
            pptx_path = tdir / "connectors.pptx"
            author_path.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable, str(HTR_SCRIPTS / "report_engine.py"),
                    "build", "--input", str(author_path),
                    "--output", str(build_dir),
                    "--pptx", str(pptx_path),
                    "--geometry-policy", "legacy-replay",
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            self.assertTrue(pptx_path.is_file())

            with zipfile.ZipFile(pptx_path) as zf:
                slide_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
            root = ET.fromstring(slide_xml)

            # ZERO raster image fallback (<p:pic>) for any connector!
            pics = root.findall(f".//{P_NS}pic")
            self.assertEqual(len(pics), 0, "connectors must export as native OOXML vectors, not raster pictures")

            cxns = root.findall(f".//{P_NS}cxnSp")
            # 1 straight + 2 bentConnector3 (fwd + rev) + 5 orthogonal segments = 8 native <p:cxnSp>
            self.assertEqual(len(cxns), 8, f"expected 8 native p:cxnSp connectors, found {len(cxns)}")

            # Verify bentConnector3 presets, adj1, flipH/flipV on reversed arrow, connection bindings, and native tailEnd
            bent_nodes = [
                c for c in cxns
                if c.find(f".//{A_NS}prstGeom[@prst='bentConnector3']") is not None
            ]
            self.assertEqual(len(bent_nodes), 2)
            fwd_bent = next(b for b in bent_nodes if b.find(f".//{A_NS}avLst/{A_NS}gd[@name='adj1']") is not None)
            rev_bent = next(b for b in bent_nodes if b is not fwd_bent)
            self.assertEqual(fwd_bent.find(f".//{A_NS}avLst/{A_NS}gd[@name='adj1']").get("fmla"), "val 65000")
            for b in (fwd_bent, rev_bent):
                self.assertIsNotNone(b.find(f".//{A_NS}stCxn"))
                self.assertIsNotNone(b.find(f".//{A_NS}endCxn"))
                self.assertIsNotNone(b.find(f".//{A_NS}tailEnd[@type='triangle']"))
            rev_xfrm = rev_bent.find(f".//{A_NS}xfrm")
            is_180_reversed = (
                rev_xfrm.get("rot") == "10800000"
                or (rev_xfrm.get("flipH") == "1" and rev_xfrm.get("flipV") == "1")
            )
            self.assertTrue(is_180_reversed, f"expected 180-deg flip/rot on reversed bentConnector3, got {rev_xfrm.attrib}")
            self.assertTrue(
                rev_bent.find(f".//{A_NS}prstDash") is not None or rev_bent.find(f".//{A_NS}custDash") is not None,
                "dashed bentConnector3 must emit native DrawingML prstDash or custDash",
            )

            # Verify OOXML OPC internal relationships pass on generated PPTX
            engine_scripts = PROJECT_ROOT / "skill-src" / "how-to-report" / "runtime" / "ppt-engine" / "scripts"
            if str(engine_scripts) not in sys.path:
                sys.path.insert(0, str(engine_scripts))
            import pptx_opc_validation  # noqa: E402
            extract_dir = tdir / "extracted"
            with zipfile.ZipFile(pptx_path) as zf:
                zf.extractall(extract_dir)
            opc_issues = pptx_opc_validation.verify_internal_relationships(extract_dir)
            self.assertEqual(opc_issues, [], f"OPC validation issues: {opc_issues}")

            # Verify multi-segment orthogonal connector exported as a native group of 5 native connectors
            # with stCxn on first segment, endCxn + tailEnd on terminal segment
            grp_nodes = root.findall(f".//{P_NS}grpSp")
            ortho_groups = [
                g for g in grp_nodes
                if len(g.findall(f"./{P_NS}cxnSp")) == 5
            ]
            self.assertEqual(len(ortho_groups), 1)
            segs = ortho_groups[0].findall(f"./{P_NS}cxnSp")
            self.assertIsNotNone(segs[0].find(f".//{A_NS}stCxn"))
            self.assertIsNotNone(segs[-1].find(f".//{A_NS}endCxn"))
            self.assertIsNotNone(segs[-1].find(f".//{A_NS}tailEnd[@type='triangle']"))


if __name__ == "__main__":
    unittest.main()
