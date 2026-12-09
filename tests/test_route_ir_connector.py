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
                    # 2b. Reversed-direction native bentConnector3 (right-to-left horizontal port normals: left -> right)
                    {
                        "id": "c-bent3-rev", "type": "connector",
                        "from": "box-e", "to": "box-d",
                        "from_port": "left", "to_port": "right",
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

    def test_same_side_top_to_top_bent_connector_auto_promotes_to_port_normal_orthogonal(self):
        # Regression test for user-caught PowerPoint bug: box-e (top) -> box-d (top) requested as bentConnector3
        # MUST NOT emit a sideways horizontal bentConnector3 grazing box tops; it must auto-promote to a 3-segment
        # port-normal U-bridge (UP -> LEFT above both boxes -> straight DOWN into box-d top with downward arrowhead).
        for fp in ("top", "bottom", "left", "right"):
            for tp in ("top", "bottom", "left", "right"):
                wps = route_ir.route_port_normal_orthogonal(
                    (1005.0, 520.0), fp, (565.0, 465.0), tp,
                    from_frame=(910.0, 520.0, 190.0, 80.0),
                    to_frame=(470.0, 465.0, 190.0, 80.0),
                )
                rep = route_ir.validate_route_ir({
                    "schema_version": route_ir.ROUTE_IR_SCHEMA,
                    "id": f"pn-{fp}-{tp}",
                    "from_id": "e", "to_id": "d",
                    "from_port": fp, "to_port": tp,
                    "status": "ROUTED",
                    "waypoints": wps,
                    "strict_port_normals": True,
                })
                self.assertTrue(rep["valid"], f"port-normal failed for {fp}->{tp}: {rep}")

        author = {
            "schema_version": "0.1",
            "project_id": "port-normal-u-bridge-regression",
            "revision": 1,
            "brief": {"audience": "工程复核", "palette_id": "classic"},
            "sources": [],
            "facts": {},
            "pages": [{
                "id": "p1-u-bridge",
                "kind": "scene",
                "intent": "process",
                "job": "Verify top->top dashed return arrow exits UP and enters straight DOWN",
                "notes": "Port-normal regression test.",
                "elements": [
                    {"id": "box-d", "type": "shape", "shape": "roundRect", "frame": [470, 465, 190, 80], "fill": "#F8FAFC", "stroke": "#334155"},
                    {"id": "box-e", "type": "shape", "shape": "roundRect", "frame": [910, 520, 190, 80], "fill": "#FEFCE8", "stroke": "#B45309"},
                    {
                        "id": "c-red-return", "type": "connector",
                        "from": "box-e", "to": "box-d",
                        "from_port": "top", "to_port": "top",
                        "preset": "bentConnector3",
                        "arrow": True, "stroke": "#DC2626", "stroke_width": 2, "stroke_dash": "dash",
                    },
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            apath = tdir / "author.json"
            bdir = tdir / "build"
            pptx = tdir / "u-bridge.pptx"
            apath.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "legacy-replay", "--input", str(apath), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                root = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            # Must NOT emit horizontal bentConnector3
            self.assertEqual(len(root.findall(f".//{A_NS}prstGeom[@prst='bentConnector3']")), 0)
            # Must emit a 3-segment native group: seg-0 UP (flipV=1, cx=0), seg-1 LEFT (flipH=1, cy=0), seg-2 DOWN (no flipV, cx=0, tailEnd)
            grps = [g for g in root.findall(f".//{P_NS}grpSp") if len(g.findall(f"./{P_NS}cxnSp")) == 3]
            self.assertEqual(len(grps), 1)
            s0, s1, s2 = grps[0].findall(f"./{P_NS}cxnSp")
            # seg-0: vertical UP from box-e top
            x0 = s0.find(f".//{A_NS}xfrm")
            self.assertEqual(x0.get("flipV"), "1")
            self.assertEqual(x0.find(f"{A_NS}ext").get("cx"), "0")
            self.assertIsNotNone(s0.find(f".//{A_NS}stCxn"))
            # seg-1: horizontal LEFT cleanly above box-d top (y < 465*9525 = 4429125 EMU)
            x1 = s1.find(f".//{A_NS}xfrm")
            self.assertEqual(x1.get("flipH"), "1")
            self.assertEqual(x1.find(f"{A_NS}ext").get("cy"), "0")
            self.assertLess(int(x1.find(f"{A_NS}off").get("y")), 465 * 9525)
            # seg-2: vertical DOWN into box-d top with native downward arrowhead
            x2 = s2.find(f".//{A_NS}xfrm")
            self.assertNotEqual(x2.get("flipV"), "1")
            self.assertEqual(x2.find(f"{A_NS}ext").get("cx"), "0")
            self.assertIsNotNone(s2.find(f".//{A_NS}endCxn"))
            self.assertIsNotNone(s2.find(f".//{A_NS}tailEnd[@type='triangle']"))
            # Dashed stroke preserved on all 3 segments
            for seg in (s0, s1, s2):
                self.assertTrue(
                    seg.find(f".//{A_NS}custDash") is not None or seg.find(f".//{A_NS}prstDash") is not None
                )

    def test_astar_port_normal_stubs_prevent_border_scraping_on_blue_detour(self):
        # Regression test for user-caught Slide 2 PowerPoint bug: A* with from_port="right", to_port="left"
        # MUST exit horizontally EAST out of src-node and enter horizontally EAST into dst-node (no vertical border scraping).
        res = route_ir.route_grid_orthogonal(
            grid_max=(60, 31),
            start=(13, 13),
            end=(48, 13),
            blocked_rects_inclusive=[
                (5, 11, 13, 15),
                (20, 8, 31, 19),
                (33, 10, 43, 22),
                (48, 11, 56, 15),
            ],
            bend_penalty=2,
            from_port="right",
            to_port="left",
            port_stub_cells=2,
        )
        self.assertEqual(res["status"], "ROUTED")
        wps = [[x * 20, y * 20] for x, y in res["waypoints"]]
        rep = route_ir.validate_route_ir({
            "schema_version": route_ir.ROUTE_IR_SCHEMA,
            "id": "blue-astar-stubs",
            "from_id": "src", "to_id": "dst",
            "from_port": "right", "to_port": "left",
            "status": "ROUTED",
            "strict_port_normals": True,
            "waypoints": wps,
            "obstacles": [
                {"id": "o1", "frame": [420, 180, 180, 180]},
                {"id": "o2", "frame": [680, 220, 160, 200]},
            ],
        })
        self.assertTrue(rep["valid"], f"A* port-normal stub failed: {rep}")
        self.assertEqual(rep["first_direction"], "E")
        self.assertEqual(rep["terminal_direction"], "E")
        self.assertGreaterEqual(rep["segment_count"], 5)

    def test_curved_connectors_and_irregular_bezier_divider_and_attention_guide_export_natively(self):
        from presentation_ui_styles import render_bezier_curve_svg
        div_els = render_bezier_curve_svg(
            [(460, 10), (410, 120), (510, 220), (460, 340)],
            role="region_divider", stroke="#94A3B8", stroke_width=2.0, dashed=True,
        )
        guide_els = render_bezier_curve_svg(
            [(220, 240), (340, 260), (440, 110), (610, 125)],
            role="attention_guide", stroke="#0077C8", stroke_width=3.0,
        )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 350">'
            '<rect x="0" y="0" width="1120" height="350" fill="#FFFFFF"/>'
            + "".join(div_els + guide_els)
            + '<text x="30" y="40" font-size="14" font-weight="700" fill="#111827">非规则曲线区域分隔与注意力牵引</text>'
            + "</svg>"
        )
        author = {
            "schema_version": "0.1", "project_id": "curves-native-test", "revision": 1,
            "brief": {"audience": "曲线验证", "palette_id": "classic"}, "sources": [], "facts": {},
            "pages": [
                {
                    "id": "p1-curved", "kind": "scene", "intent": "process",
                    "job": "Verify native curvedConnector3", "notes": "Curved connector test.",
                    "elements": [
                        {"id": "n1", "type": "shape", "shape": "roundRect", "frame": [100, 180, 160, 80], "fill": "#EFF6FF", "stroke": "#1D4ED8"},
                        {"id": "n2", "type": "shape", "shape": "roundRect", "frame": [540, 320, 160, 80], "fill": "#ECFDF5", "stroke": "#059669"},
                        {"id": "cc3", "type": "connector", "from": "n1", "to": "n2", "from_port": "right", "to_port": "left", "preset": "curvedConnector3", "arrow": True, "stroke": "#1D4ED8", "stroke_width": 2.5},
                    ],
                },
                {
                    "id": "p2-bezier", "kind": "layout", "intent": "analysis",
                    "padding": [50, 26, 50, 22], "gap": 10,
                    "job": "Verify organic Bezier region divider and attention guide", "notes": "Bezier test.",
                    "blocks": [
                        {"id": "h2", "block": "slide_header", "kicker": "非规则曲线", "title": "区域分隔与视线牵引", "takeaway": "原生可编辑 custGeom 贝塞尔"},
                        {"id": "b2", "block": "custom_svg", "svg": svg},
                    ],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            apath = tdir / "author.json"
            bdir = tdir / "build"
            pptx = tdir / "curves.pptx"
            apath.write_text(json.dumps(author, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(HTR_SCRIPTS / "report_engine.py"), "build", "--geometry-policy", "legacy-replay", "--input", str(apath), "--output", str(bdir), "--pptx", str(pptx)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            with zipfile.ZipFile(pptx) as zf:
                s1 = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
                s2 = ET.fromstring(zf.read("ppt/slides/slide2.xml"))
            self.assertEqual(len(s1.findall(f".//{P_NS}pic")), 0)
            self.assertEqual(len(s1.findall(f".//{A_NS}prstGeom[@prst='curvedConnector3']")), 1)
            self.assertEqual(len(s2.findall(f".//{P_NS}pic")), 0)
            self.assertGreaterEqual(len(s2.findall(f".//{A_NS}cubicBezTo")), 2)

    def test_analytical_tangent_arrowhead_collinearity_and_base_orthogonality(self):
        import math
        import re
        from presentation_ui_styles import (
            elliptical_arc_terminal_tangent,
            render_bezier_curve_svg,
            render_elliptical_arc_svg,
            render_quadratic_spline_svg,
            render_tangent_arrowhead_svg,
        )
        # 1. Green top-half ellipse M 110 365 A 210 75 0 0 1 530 365 -> exact terminal tangent MUST be straight DOWN (0, +1)
        arc_els, arc_tan = render_elliptical_arc_svg((110, 365), (530, 365), 210, 75, sweep_flag=1, arrow_size=9.5)
        self.assertEqual(len(arc_els), 2)
        self.assertAlmostEqual(arc_tan[0], 0.0, places=5)
        self.assertGreater(arc_tan[1], 0.0)

        # 2. Red Q/T wave M 30 330 Q 190 245 350 325 T 670 315 T 1050 295 -> exact reflected C3 = (830, 225) => tangent (220, +70)
        q_els, q_tan = render_quadratic_spline_svg((30, 330), (190, 245), [(350, 325), (670, 315), (1050, 295)], dashed=True, arrow_size=9.5)
        self.assertEqual(len(q_els), 2)
        self.assertAlmostEqual(q_tan[0], 220.0, places=5)
        self.assertAlmostEqual(q_tan[1], 70.0, places=5)

        # 3. Cubic Bezier attention guide (Slide 3 geometry): exact de Casteljau trimming + exact tip landing at (548, 130)
        cub_els = render_bezier_curve_svg(
            [(344, 255), (435, 255), (445, 130), (548, 130)],
            role="attention_guide", stroke="#CB333B", arrow_size=10.5,
        )
        self.assertEqual(len(cub_els), 2)

        def _parse_poly(poly_svg: str) -> list[tuple[float, float]]:
            m = re.search(r'points="([^"]+)"', poly_svg)
            self.assertIsNotNone(m)
            return [tuple(map(float, pair.split(","))) for pair in m.group(1).split()]

        def _parse_path_end(path_svg: str) -> tuple[float, float]:
            m = re.search(r'd="([^"]+)"', path_svg)
            self.assertIsNotNone(m)
            nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", m.group(1))]
            return (nums[-2], nums[-1])

        # Verify de Casteljau / arc trimming invariants for ALL 3 curve families (cubic, quadratic, elliptical + scaled radii)
        scaled_arc_els, _ = render_elliptical_arc_svg((100, 300), (500, 300), 80, 40, sweep_flag=1, arrow_size=9.5)
        for label, els, target_end, asize in (
            ("cubic", cub_els, (548.0, 130.0), 10.5),
            ("quadratic", q_els, (1050.0, 295.0), 9.5),
            ("elliptical", arc_els, (530.0, 365.0), 9.5),
            ("elliptical_scaled", scaled_arc_els, (500.0, 300.0), 9.5),
        ):
            trimmed_end = _parse_path_end(els[0])
            tip, b1, b2 = _parse_poly(els[1])
            # Sharp apex lands at EXACT target endpoint (0px gap, 0px overshoot)
            self.assertAlmostEqual(tip[0], target_end[0], places=1, msg=f"{label} tip x")
            self.assertAlmostEqual(tip[1], target_end[1], places=1, msg=f"{label} tip y")
            # Stroke is trimmed back to ~L - 1.2px (never continues past base into triangle apex)
            expected_trim = asize * 1.28 - 1.2
            actual_trim = math.hypot(target_end[0] - trimmed_end[0], target_end[1] - trimmed_end[1])
            self.assertAlmostEqual(actual_trim, expected_trim, delta=0.25, msg=f"{label} trim dist")
            # Trimmed stroke end lies strictly collinear on symmetry axis right inside the perpendicular base
            bm = ((b1[0] + b2[0]) / 2.0, (b1[1] + b2[1]) / 2.0)
            axis = (tip[0] - bm[0], tip[1] - bm[1])
            anorm = math.hypot(*axis)
            ux, uy = axis[0] / anorm, axis[1] / anorm
            base_vec = (b1[0] - b2[0], b1[1] - b2[1])
            self.assertAlmostEqual((base_vec[0] * ux + base_vec[1] * uy) / math.hypot(*base_vec), 0.0, delta=0.002, msg=f"{label} base ortho")
            # Perpendicular offset of trimmed_end from symmetry axis must be ~0px
            off_x, off_y = trimmed_end[0] - bm[0], trimmed_end[1] - bm[1]
            perp_err = abs(off_x * (-uy) + off_y * ux)
            self.assertLess(perp_err, 0.05, f"{label} trimmed end off symmetry axis by {perp_err}")
            # Embed depth inside base must be ~1.2px
            embed_depth = off_x * ux + off_y * uy
            self.assertAlmostEqual(embed_depth, 1.2, delta=0.25, msg=f"{label} embed depth")

        # 4. Verify geometric invariants on every tangent (both anchor="base" and anchor="tip")
        for anchor in ("base", "tip"):
            for end_pt, tan in (((530, 365), arc_tan), ((1050, 295), q_tan), ((800, 200), elliptical_arc_terminal_tangent((100, 300), (800, 200), 400, 180, x_axis_rotation_deg=25, sweep_flag=1))):
                _, geo = render_tangent_arrowhead_svg(end_pt, tan, anchor=anchor)
                ux, uy = geo["unit_tangent"]
                tip, bm, b1, b2 = geo["tip"], geo["base_mid"], geo["b1"], geo["b2"]
                axis = (tip[0] - bm[0], tip[1] - bm[1])
                anorm = math.hypot(*axis)
                self.assertAlmostEqual((axis[0] * ux + axis[1] * uy) / anorm, 1.0, places=9)
                base_vec = (b1[0] - b2[0], b1[1] - b2[1])
                bnorm = math.hypot(*base_vec)
                self.assertAlmostEqual((base_vec[0] * ux + base_vec[1] * uy) / bnorm, 0.0, places=9)


if __name__ == "__main__":
    unittest.main()
