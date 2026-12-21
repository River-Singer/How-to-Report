"""Computed topology intent, measured routes, SVG and real DrawingML geometry."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
SKILL = PROJECT / "skill-src/how-to-report"
sys.path[:0] = [str(SKILL / "scripts"), str(PROJECT / "skill-src/shared/scripts")]

from presentation_composition import expand_page
from presentation_compiler import build_project
from presentation_document import resolve_text, resolve_value
from presentation_preflight import preflight_document
from presentation_svg import SceneRenderer, runtime_helpers
from presentation_topology import TopologyError, lower_topology, topology_catalog
from report_ppt import TemplateInputError, load_template


EXAMPLE = SKILL / "assets/design-system/examples/curve-topology.json"
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
EMU = 9525


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def component(page=0):
    leaf = read(EXAMPLE)["pages"][page]["layout"]["children"][1]
    return {**leaf["element"], "id": leaf["id"], "frame": [56, 100, 1168, 500]}


def long_tree(vertical=False):
    item = component(1)
    del item["node_width"]
    item.update(node_height=44, layer_gap=69, node_padding=3, node_gap=20,
                direction="down" if vertical else "right", style={"stroke_width": 3, "font_size": 24},
                routing={"candidate_cap": 96, "clearance": 6, "min_radius": 8})
    item["nodes"][0].update(shape="rect", label="核实年度台账并按计划逐项补交材料")
    for node, word in zip(item["nodes"][1:], ("核", "查")):
        node["label"] = word
        if vertical:
            node["width"] = 44
    if not vertical:
        for edge in item["edges"]:
            edge.update(from_port="right", to_port="left")
    return item


def frame_of(shape):
    transform = shape.find("p:spPr/a:xfrm", NS)
    off, ext = transform.find("a:off", NS), transform.find("a:ext", NS)
    return [int(e.get(attr))/EMU for e, attr in ((off, "x"), (off, "y"), (ext, "cx"), (ext, "cy"))]


def native_geometry(shape):
    """Project the actual preset via OOXML rotation and flips, never the planned angles."""
    from pptx_shapes import get_preset_registry
    transform = shape.find("p:spPr/a:xfrm", NS)
    angle = math.radians(int(transform.get("rot", 0))/60000)
    sx, sy = (-1 if transform.get(k) == "1" else 1 for k in ("flipH", "flipV"))
    x, y, w, h = frame_of(shape)
    preset = shape.find("p:spPr/a:prstGeom", NS)
    guides = {g.get("name"): int(g.get("fmla").removeprefix("val ")) for g in preset.findall("a:avLst/a:gd", NS)}
    evaluated = get_preset_registry().evaluate(preset.get("prst"), w, h, adjustments=guides)
    result = []
    for command in evaluated.paths[0].commands:
        values = [{"moveTo": "M", "lnTo": "L", "cubicBezTo": "C"}[command.name]]
        for u, v in zip(command.parameters[0::2], command.parameters[1::2]):
            dx, dy = sx*(u-w/2), sy*(v-h/2)
            values.extend((x+w/2+dx*math.cos(angle)-dy*math.sin(angle),
                           y+h/2+dx*math.sin(angle)+dy*math.cos(angle)))
        result.append(values)
    return preset.get("prst"), guides, result


def custom_geometry(shape):
    x, y, w, h = frame_of(shape)
    path = shape.find("p:spPr/a:custGeom/a:pathLst/a:path", NS)
    result = []
    for command in path:
        values = [{"moveTo": "M", "lnTo": "L", "cubicBezTo": "C"}[command.tag.split("}")[-1]]]
        for point in command:
            values.extend((x+w*int(point.get("x"))/int(path.get("w")),
                           y+h*int(point.get("y"))/int(path.get("h"))))
        result.append(values)
    return result


class CurveTopologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_template()[2]
        runtime_helpers()

    def lower(self, item, facts=None):
        return lower_topology(item, facts or {}, [1280, 720], self.tokens)

    def render(self, group):
        scene = {"id": "page", "elements": [group]}
        svg, _, _ = SceneRenderer(scene, self.tokens, None, resolve_text, resolve_value, {}).render()
        return ET.fromstring(svg)

    def test_closed_routing_and_port_contract(self):
        catalog = topology_catalog(tokens=self.tokens)
        self.assertEqual(catalog["connectors"]["presets"], ["line"])
        self.assertEqual(SKILL / catalog["routing"]["example_ref"], EXAMPLE)
        self.assertEqual(catalog["routing"]["defaults_when_enabled"]["mode"], "native")
        for config in (None, True, [], {"mode": "auto"}, {"candidate_cap": True},
                       {"min_radius": 0}, {"clearance": -1}, {"waypoints": []}):
            with self.subTest(config=config), self.assertRaises(TopologyError) as raised:
                self.lower({**component(), "routing": config})
            self.assertEqual(raised.exception.diagnostic["path"], "routing")
        for update in ({"from_port": []}, {"to_port": "west"}, {"preset": "line"},
                       {"waypoints": [[0, 0]]}, {"adjustments": {}}, {"label": "hidden"}):
            item = component()
            item["edges"][0].update(update)
            with self.subTest(update=update), self.assertRaises(TopologyError):
                self.lower(item)
        for update in ({"layout": "cycle"}, {"layout": "arch"}, {"layout": "radial"},
                       {"style": {"stroke": "none"}}, {"style": {"stroke_width": 0}},
                       {"routing": {"mode": "precise"}}):
            with self.subTest(update=update), self.assertRaises(TopologyError):
                self.lower({**component(), **update})

    def test_invalid_routed_nodes_and_styles_have_input_diagnostics(self):
        for page in (0, 2):
            for update, node, path in (
                ({"direction": []}, {}, "direction"),
                ({"style": {"stroke_width": 10**1000}}, {}, "style.stroke_width"),
                ({"style": {"stroke": []}}, {}, "style"),
                ({}, {"shape": []}, "nodes[1].shape"),
                ({}, {"fill": {}}, "nodes[1].fill"),
                ({}, {"style": {"color": "none"}}, "nodes.style.color"),
                ({}, {"style": {"align": []}}, "nodes.style"),
                ({}, {"style": {"font_size": 10**1000}}, "nodes.style"),
                ({}, {"label": "", "fill": "none", "stroke": "none"}, "nodes.label"),
            ):
                item = component(page)
                item["nodes"][1].update(node)
                with self.subTest(page=page, path=path), self.assertRaises(TopologyError) as raised:
                    self.lower({**item, **update})
                diagnostic = raised.exception.diagnostic
                self.assertEqual((diagnostic["reason"], diagnostic["path"]), ("invalid_input", path))

    def test_fixed_obstruction_budget_and_legacy_are_distinct(self):
        item = component()
        item["nodes"][-1].pop("height", None)
        item["edges"][-1].update(from_port="right", to_port="left")
        with self.assertRaises(TopologyError) as raised:
            self.lower(item)
        failure = raised.exception.diagnostic
        self.assertEqual((failure["edge_id"], failure["status"]), ("ac", "INFEASIBLE"))
        self.assertEqual(failure["reason"], "fixed_axial_native_obstruction")
        del item["routing"]
        with self.assertRaises(TopologyError) as raised:
            self.lower(item)
        self.assertEqual(raised.exception.diagnostic["reason"], "unsupported_route")
        item = component()
        item["routing"]["candidate_cap"] = 1
        with self.assertRaises(TopologyError) as raised:
            self.lower(item)
        self.assertEqual(raised.exception.diagnostic["status"], "SEARCH_INCOMPLETE")
        self.assertEqual(raised.exception.diagnostic["candidates"], 1)
        del item["routing"]
        with self.assertRaises(TopologyError) as raised:
            self.lower(item)
        self.assertEqual(raised.exception.diagnostic["reason"], "edge_obstruction")

    def test_single_obstacle_trials_in_both_axes_preserve_graph_and_budget(self):
        for vertical in (False, True):
            item = component()
            if vertical:
                item.update(direction="down", frame=[56, 40, 1168, 640], layer_gap=100)
            original = copy.deepcopy(item)
            group = self.lower(item)
            routing = group["metadata"]["topology_report"]["routing"]
            shift = routing["placement"]
            self.assertEqual(item, original)
            self.assertEqual((shift["status"], shift["node_id"], shift["edge_id"]), ("shifted", "b", "ac"))
            self.assertEqual(shift["axis"], "x" if vertical else "y")
            span = item["layer_gap"] + (42 if vertical else 96)
            half = 96 if vertical else 42
            minimum = half + math.sqrt(4*routing["min_radius"]*span/3)
            self.assertAlmostEqual(shift["minimum_offset_px"], minimum, delta=1/EMU)
            trials = shift["trials"]
            self.assertEqual(len(trials), 5)
            self.assertTrue(all(t["status"] == "ROUTED" for t in trials))
            self.assertGreater(trials[0]["adjusted_edges"], 0)
            self.assertEqual(sum(t["candidate_cap"] for t in trials), routing["candidate_cap"])
            for i in (1, 3):
                self.assertAlmostEqual(trials[i]["delta_px"], -trials[i+1]["delta_px"])
                self.assertGreater(trials[i]["delta_px"], 0)
            selected = trials[shift["selected"]]
            self.assertEqual((selected["shared_sites"], selected["intersections"], selected["adjusted_edges"]),
                             (0, 0, 0))
            self.assertGreater(selected["placement_reserve_px"], 0)
            self.assertAlmostEqual(abs(selected["delta_px"]) - shift["minimum_offset_px"],
                                   selected["placement_reserve_px"], delta=1/EMU)
            cross = 0 if vertical else 1
            boxes = routing["node_frames"]
            self.assertAlmostEqual(boxes["b"][cross]-boxes["a"][cross], selected["delta_px"])
            self.assertEqual(boxes["a"][cross], boxes["c"][cross])
            shape, = [c for c in group["children"] if c["id"] == "native--node--b--shape"]
            self.assertEqual(shape["frame"], boxes["b"])
            edges = routing["edges"]
            self.assertEqual([e["preset"] for e in edges], ["curvedConnector2", "curvedConnector2", "line"])
            for i, edge in enumerate(edges):
                self.assertEqual(edge["checks"]["prior_count"], i)
                self.assertIsNone(edge["requested_from_port"])
                self.assertIsNone(edge["requested_to_port"])
                self.assertLessEqual(edge["candidates"], routing["candidate_cap"])
                self.assertEqual(edge["candidates"], sum(t["candidates_in_edge_order"][i] for t in trials))
                if i < 2:
                    self.assertGreater(edge["min_radius"], 2*routing["min_radius"])
            self.render(group)

    def test_partial_budget_fixed_sites_and_insufficient_room(self):
        def route(item):
            return self.lower(item)["metadata"]["topology_report"]["routing"]

        item = component()
        item["routing"]["candidate_cap"] = 2
        result = route(item)
        self.assertEqual(result["placement"]["status"], "shifted")
        self.assertEqual(result["placement"]["trials"][0]["status"], "SEARCH_INCOMPLETE")
        self.assertTrue(all(e["candidates"] == 2 for e in result["edges"]))
        item = component()
        item["frame"][-1] = 280
        narrow = route(item)
        self.assertEqual(narrow["placement"]["status"], "insufficient_space")
        self.assertEqual(narrow["node_frames"]["b"], narrow["placement"]["original_frame"])
        self.assertTrue(narrow["edges"][-1]["adjustments"])
        item = component()
        item["edges"][0]["from_port"] = "right"
        locked = route(item)
        self.assertEqual(locked["placement"]["status"], "fixed_ports")
        self.assertEqual(locked["edges"][0]["from_port"], "right")
        self.assertEqual(locked["node_frames"]["a"][1], locked["node_frames"]["b"][1])
        for unshifted in (component(1), component(2), {**component(), "coordinate_refiner": "pava"}):
            self.assertNotIn("placement", route(unshifted))

    def test_offset_checks_all_other_edges_before_replacing_the_original(self):
        item = component()
        a, b, c = item["nodes"]
        x, y = ({"id": node, "shape": "rect", "label": node, "height": 44} for node in ("x", "y"))
        item.update(node_padding=0, node_gap=6, nodes=[x, a, b, y, c])
        item["edges"].extend([{"id": "xb", "from": "x", "to": "b"},
                              {"id": "by", "from": "b", "to": "y"}])
        routing = self.lower(item)["metadata"]["topology_report"]["routing"]
        placement = routing["placement"]
        self.assertEqual(placement["status"], "original")
        self.assertEqual(routing["node_frames"]["b"], placement["original_frame"])
        self.assertTrue(any(t.get("edge_id") == "by" for t in placement["trials"]))
        self.assertTrue(all(edge["status"] == "ROUTED" for edge in routing["edges"]))

    def test_native_text_is_measured_with_shape_insets_and_empty_labels(self):
        item = component()
        del item["node_height"]
        node = {"id": "n", "label": "测试名称路径", "shape": "ellipse", "style": {"insets": [1, 2, 3, 4]}}
        item.update(node_padding=0, nodes=[node], edges=[])
        group = self.lower(item)
        report = group["metadata"]["topology_report"]
        shape, label = group["children"]
        pair, = report["routing"]["native_nodes"]
        self.assertEqual(pair, {"node_id": "n", "shape_id": shape["id"], "label_id": label["id"]})
        self.assertEqual(report["measurements"]["n"]["lines"], 2)
        self.assertEqual(label["style"]["insets"], [1, 2, 3, 4])
        for actual, size in zip(label["frame"][2:], shape["frame"][2:]):
            self.assertAlmostEqual(actual, size/math.sqrt(2))
        self.render(group)
        with self.assertRaises(TopologyError) as failure:
            self.lower({**item, "node_height": shape["frame"][3]-1})
        self.assertEqual(failure.exception.diagnostic["reason"], "text_overflow")
        with self.assertRaises(TopologyError) as failure:
            self.lower({**item, "node_width": 4})
        self.assertEqual(failure.exception.diagnostic["reason"], "capacity")
        node["label"] = ""
        empty = self.lower(item)
        self.assertEqual(empty["metadata"]["topology_report"]["measurements"]["n"]["text_width"], 0)
        self.render(empty)
        precise = self.lower(component(2))
        self.assertNotIn("native_nodes", precise["metadata"]["topology_report"]["routing"])

    def test_rank_height_applies_before_native_label_insets(self):
        item = component(1)
        del item["node_height"]
        item.update(node_padding=1)
        left, right = item["nodes"][1:]
        left.update(shape="ellipse", label="检查\n记录")
        right.update(shape="roundRect", label="核对")
        group = self.lower(item)
        _, _, _, _, shape_a, label_a, shape_b, label_b = group["children"]
        self.assertEqual(shape_a["frame"][3], shape_b["frame"][3])
        self.assertAlmostEqual(label_a["frame"][3], shape_a["frame"][3]/math.sqrt(2))
        for axis in (0, 1):
            self.assertAlmostEqual(label_b["frame"][axis]-shape_b["frame"][axis], 2.343, delta=.001)
        self.assertEqual(label_b["style"]["insets"], [0]*4)
        self.render(group)

    def test_routing_failure_is_identical_in_measure_and_build_and_never_publishes(self):
        author = read(EXAMPLE)
        author["pages"] = author["pages"][:1]
        graph = author["pages"][0]["layout"]["children"][1]["element"]
        graph["nodes"][-1].pop("height", None)
        graph["edges"][-1].update(from_port="right", to_port="left")
        measured = preflight_document(author, geometry_policy="computed")
        self.assertFalse(measured["valid"])
        diagnostic = measured["pages"][0]["diagnostic"]
        with tempfile.TemporaryDirectory(prefix="rejected-route-") as tmp:
            dest = Path(tmp)/"project"
            with self.assertRaises(TopologyError) as raised:
                build_project(author, dest, geometry_policy="computed")
            self.assertFalse(dest.exists())
        for key in ("path", "status", "reason", "edge_id", "candidates"):
            self.assertEqual(diagnostic[key], raised.exception.diagnostic[key])

    def test_reject_changed_layers_hidden_objects_and_lost_geometry(self):
        group = self.lower(component())
        for change in ("reordered", "hidden", "parent-hidden", "missing", "changed-site"):
            stale = copy.deepcopy(group)
            children = stale["children"]
            if change == "reordered":
                children.append(children.pop(0))
            elif change == "hidden":
                children[-1]["opacity"] = 0
            elif change == "parent-hidden":
                stale["opacity"] = 0
            elif change == "missing":
                children.pop(0)
            else:
                children[0]["to_port"] = "top"
            with self.subTest(change=change), self.assertRaises(TemplateInputError):
                self.render(stale)
        precise = self.lower(component(2))
        precise["children"][2]["d"] = "M 100 100 L 900 100"
        with self.assertRaisesRegex(TemplateInputError, "computed geometry"):
            self.render(precise)

    def test_checked_obstacles_and_paths_cannot_be_moved_or_hidden_after_routing(self):
        for page in (0, 2):
            group = self.lower(component(page))
            ancestor = {"id": "outer", "type": "group", "children": [group]}
            self.render(ancestor)
            with self.assertRaisesRegex(TemplateInputError, "ancestor visibility"):
                self.render({**ancestor, "opacity": 0})
            for change in ("stroke", "frame", "label", "rotation"):
                stale = copy.deepcopy(group)
                children = stale["children"]
                if change == "stroke":
                    children[-4]["stroke_width"] = 400
                elif change == "frame":
                    children[-4]["frame"][1] -= 50
                elif change == "label":
                    children[-3]["frame"][1] -= 50
                else:
                    children[2]["rotation"] = 90
                with self.subTest(page=page, change=change), self.assertRaises(TemplateInputError):
                    self.render(stale)

    def test_reflow_uses_real_sites_and_does_not_trust_author_metadata(self):
        item = component(1)
        item["metadata"] = {"topology_report": {"routing": {"edges": []}}}
        item["node_width"] = {"ref": "width"}
        source = copy.deepcopy(item)
        first = self.lower(item, {"width": 216})
        second = self.lower(item, {"width": 240})
        self.assertEqual(item, source)
        a, b = [group["metadata"]["topology_report"]["routing"] for group in (first, second)]
        self.assertNotEqual(a["edges"][0]["end"], b["edges"][0]["end"])
        self.assertTrue(all(e["rotation"] == 90 for e in a["edges"]))
        self.assertEqual(a["paint_order"], [child["id"] for child in first["children"]])
        self.assertEqual([e["shape_id"] for e in a["edges"]], a["paint_order"][:2])
        self.assertEqual([e["checks"]["prior_count"] for e in a["edges"]], [0, 1])
        self.assertEqual(first, self.lower(item, {"width": 216}))
        report = {}
        expand_page({"elements": [first]}, {}, [1280, 720], self.tokens, layout_report=report)
        self.assertNotIn("topology_routes", report)

    def test_native_preview_uses_verified_guides_and_transforms(self):
        from svg_to_pptx.drawingml.utils import parse_transform_matrix, transform_point
        for page in (0, 1):
            group = self.lower(component(page))
            svg = self.render(group)
            marker = svg.find(".//{*}marker")
            self.assertEqual([marker.get(k) for k in ("markerWidth", "markerHeight", "refX", "refY")],
                             ["3", "3", "3", "1.5"])
            for edge in group["metadata"]["topology_report"]["routing"]["edges"]:
                elem = svg.find(f".//*[@id='{edge['shape_id']}']")
                self.assertEqual(elem.get("data-pptx-prst"), edge["preset"])
                self.assertEqual(elem.get("marker-end"), f"url(#{marker.get('id')})")
                if edge["preset"] == "line":
                    continue
                matrix = parse_transform_matrix(elem.get("transform", ""))
                words = iter(elem.get("d").split())
                for op, *points in edge["commands"]:
                    self.assertEqual(next(words), op)
                    for px, py in zip(points[0::2], points[1::2]):
                        actual = transform_point(matrix, float(next(words)), float(next(words)))
                        self.assertLess(math.dist(actual, (px, py)), 1e-6)
                self.assertEqual(list(words), [])
        group["metadata"]["topology_report"]["routing"]["edges"][0]["commands"][1][1] += 1
        with self.assertRaisesRegex(TemplateInputError, "controls disagree"):
            self.render(group)

    def test_computed_cli_measure_and_build_match_final_drawingml(self):
        self.check_computed_cli(EXAMPLE)

    def test_width_reflow_and_inverse_survive_computed_cli_and_drawingml(self):
        doc = read(EXAMPLE)
        doc["pages"] = doc["pages"][:2]
        for i, page in enumerate(doc["pages"]):
            tree = long_tree(vertical=bool(i))
            leaf = page["layout"]["children"][1]
            leaf["element"] = {k: v for k, v in tree.items() if k not in ("id", "frame")}
        with tempfile.TemporaryDirectory() as root:
            source = Path(root)/"ranked.json"
            source.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            self.check_computed_cli(source, reflow=True)

    def test_reflow_uses_final_boxes_preserves_sizes_and_never_runs_for_legacy(self):
        for vertical in (False, True):
            item = long_tree(vertical)
            original = copy.deepcopy(item)
            group = self.lower(item)
            self.assertEqual(item, original)
            report = group["metadata"]["topology_report"]
            native = report["routing"]
            widths = native["width_reflow"]
            self.assertEqual(widths["initial_reason"], "text_overflow")
            self.assertEqual(widths["status"], "REFLOWED")
            self.assertLessEqual(widths["probes"], len(widths["widths_px"])*widths["max_probes_per_auto_node"])
            self.assertEqual(native["node_frames"], report["node_frames"])
            if vertical:
                self.assertEqual(report["node_frames"]["left"][2:], [44, 44])
                self.assertNotIn("left", widths["widths_px"])
            self.assertGreater(report["node_frames"]["parent"][2], 160)
            self.assertEqual(report["measurements"]["parent"]["lines"], 1)
            self.assertEqual(report["measurements"]["parent"]["font_size"], 24)
            self.assertTrue(all(edge["candidates"] <= 96 for edge in native["edges"]))
            self.assertEqual(native["post_edit"], "not_measured")
            self.assertEqual(native["external_layers"], "not_measured")
            self.render(group)
        short = long_tree()
        short["nodes"][0]["label"] = "复核"
        short_result = self.lower(short)["metadata"]["topology_report"]["routing"]
        self.assertNotIn("width_reflow", short_result)
        self.assertEqual(short_result["node_frames"]["parent"][2], 160)
        for mode in ("legacy", "precise", "fixed_width", "fixed_parent", "insufficient"):
            item = long_tree()
            if mode == "legacy":
                del item["routing"]
                for edge in item["edges"]:
                    del edge["from_port"], edge["to_port"]
            elif mode == "precise":
                item.update(arrow=False, routing={"mode": "precise"})
            elif mode == "fixed_width":
                item["node_width"] = 160
            elif mode == "fixed_parent":
                item["nodes"][0]["width"] = 160
            else:
                item["node_height"] = 12
            with self.subTest(mode=mode), self.assertRaises(TopologyError) as caught:
                self.lower(item)
            diag = caught.exception.diagnostic
            self.assertEqual(diag["reason"], "text_overflow")
            if mode == "insufficient":
                self.assertEqual(diag["width_reflow"]["status"], "SEARCH_INCOMPLETE")
            else:
                self.assertNotIn("width_reflow", diag)

    def test_rank_capacity_and_route_failure_after_reflow_are_distinct(self):
        item = long_tree()
        del item["node_height"]
        item.update(frame=[60, 50, 900, 120], coordinate_refiner="pava",
                    routing={"candidate_cap": 96, "min_radius": 4})
        result = self.lower(item)["metadata"]["topology_report"]
        self.assertIn("bounded-pava", result["algorithm"])
        self.assertEqual(result["routing"]["width_reflow"]["initial_reason"], "capacity")
        self.assertEqual(result["measurements"]["parent"]["lines"], 2)
        item = long_tree()
        item["routing"]["candidate_cap"] = 1
        with self.assertRaises(TopologyError) as caught:
            self.lower(item)
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic["status"], "SEARCH_INCOMPLETE")
        self.assertEqual(diagnostic["width_reflow"]["status"], "REFLOWED")
        self.assertEqual(diagnostic["candidates"], 1)

    def test_sub_emu_residual_does_not_turn_internal_width_probe_into_author_error(self):
        item = long_tree()
        budget = item["frame"][2] - 2*item.get("padding", 12) - item["layer_gap"]
        # A fixed column consumes all but a fractional EMU. None of the
        # remaining auto widths can be written as a native shape.
        item["nodes"][1]["width"] = budget - .05 / EMU
        with self.assertRaises(TopologyError) as caught:
            self.lower(item)
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic["reason"], "text_overflow")
        self.assertEqual(diagnostic["width_reflow"]["status"], "SEARCH_INCOMPLETE")
        self.assertEqual(diagnostic["width_reflow"]["probes"], 0)

    def test_siblings_stay_on_target_side_without_a_second_crossing(self):
        for vertical in (False, True):
            for reverse in (False, True):
                item = long_tree(vertical)
                if reverse:
                    item["edges"].reverse()
                report = self.lower(item)["metadata"]["topology_report"]["routing"]
                self.assertNotIn("branch_warnings", report)
                for edge in report["edges"]:
                    self.assertEqual(edge["checks"]["branch_departure"], "toward_target")
                    self.assertEqual(edge["checks"]["prior_intersections"], [])
                    self.assertEqual(edge["checks"]["prior_conflicts"], [])
                    self.assertEqual(edge["checks"]["shared_site_intersections"], [])
                    self.assertEqual(edge["candidates"], 96)
                    # Independently check the control hull is wholly on its
                    # target side, including the first turn out of the site.
                    cross = 0 if vertical else 1
                    start = edge["start"][cross]
                    sign = edge["end"][cross]-start
                    self.assertTrue(all(sign*(v-start) >= 0 for cmd in edge["commands"]
                                        for v in cmd[cross+1::2]))

        # Only the two inward turns fit this narrow slot. Retain the locks
        # and explicitly report the second crossing outside the shared site.
        narrow = {**long_tree(), "frame": [60, 50, 1150, 110], "padding": 0}
        report = self.lower(narrow)["metadata"]["topology_report"]["routing"]
        first, second = report["branch_warnings"]
        self.assertEqual(first["departure"], "against_target")
        self.assertEqual(second["shared_site_intersections"], [first["edge_id"]])
        self.assertIn("slot", second["suggestion"])
        for edge in report["edges"]:
            self.assertEqual((edge["from_port"], edge["to_port"]), ("right", "left"))
            self.assertLessEqual(edge["candidates"], 96)

    def check_computed_cli(self, source, reflow=False):
        with tempfile.TemporaryDirectory(prefix="curve-topology-") as tmp:
            folder, pptx = Path(tmp)/"compiled", Path(tmp)/"result.pptx"

            def invoke(command, *args):
                process = subprocess.run([sys.executable, "-B", str(SKILL/"scripts/report_engine.py"), command,
                                          "--input", str(source), "--geometry-policy", "computed", *args],
                                         cwd=tmp, capture_output=True, encoding="utf-8")
                self.assertEqual(process.returncode, 0, (process.stderr + process.stdout)[:3000])
                return json.loads(process.stdout)

            measured = invoke("measure")
            built = invoke("build", "--output", str(folder), "--pptx", str(pptx))
            self.assertTrue(measured["valid"])
            for result in (measured, built):
                self.assertEqual(result["copy_budget"]["visual_flagged_pages"], [])
                self.assertEqual(result["copy_budget"]["voice_flagged_pages"], [])
                self.assertEqual(result["copy_budget"]["exceeds_user_200_pages"], [])
            receipt = read(folder/"engine-receipt.json")
            self.assertEqual(read(folder/"inputs/presentation.project.json"), read(source))
            with ZipFile(pptx) as archive:
                for page_number, page in enumerate(receipt["pages"], 1):
                    report = read(folder/page["layout"]["report_ref"])["report"]
                    self.assertEqual(measured["pages"][page_number-1]["layout"]["topology_routes"],
                                     report["topology_routes"])
                    routing, = report["topology_routes"]
                    slide = ET.fromstring(archive.read(f"ppt/slides/slide{page_number}.xml"))
                    self.check_group(slide.find(".//p:grpSp", NS), routing)
                    if reflow:
                        self.assertEqual(routing["width_reflow"]["status"], "REFLOWED")
                        self.assertTrue(all(e["inverse"]["selected"] for e in routing["edges"]))
                        self.assertTrue(all(not e["checks"]["prior_intersections"] for e in routing["edges"]))
                        self.assertTrue(all(e["rotation"] == 90*(page_number-1) for e in routing["edges"]))
                        owner, = [s for s in slide.findall(".//p:sp", NS)
                                  for prop in s.findall("p:nvSpPr/p:cNvPr", NS)
                                  if prop.get("name", "").endswith("--parent--shape")]
                        runs = owner.findall("p:txBody/a:p/a:r", NS)
                        self.assertEqual("".join(r.findtext("a:t", "", NS) or "" for r in runs),
                                         long_tree()["nodes"][0]["label"])
                        self.assertEqual([p.get("sz") for r in runs for p in r.findall("a:rPr", NS)],
                                         ["1800"]*len(runs))

    def check_group(self, group, routing):
        shapes = {}
        for obj in group:
            props = obj.find("*/p:cNvPr", NS)
            if props is not None:
                shapes[props.get("name")] = (props.get("id"), obj)
        edges = routing["edges"]
        native = routing["mode"] == "native"
        self.assertEqual(list(shapes)[:len(edges)], [e["shape_id"] for e in edges])
        self.assertEqual(len(group.findall("p:cxnSp", NS)), len(edges) if native else 0)
        for edge in edges:
            obj = shapes[edge["shape_id"]][1]
            stroke = obj.find("p:spPr/a:ln", NS)
            self.assertEqual(int(stroke.get("w")), round(edge["stroke_width"]*EMU))
            if native:
                self.assertEqual(stroke.find("a:tailEnd", NS).attrib, {"type": "triangle", "w": "med", "len": "med"})
                preset, guides, commands = native_geometry(obj)
                self.assertEqual((preset, guides), (edge["preset"], edge["adjustments"]))
                for key, endpoint in (("from", "stCxn"), ("to", "endCxn")):
                    target_id, target = shapes[edge[key + "_shape"]]
                    target_type = target.find("p:spPr/a:prstGeom", NS).get("prst")
                    site = ["top", "left", "bottom", "right"].index(edge[key + "_port"])
                    if target_type == "ellipse":
                        site *= 2
                    ref, = obj.findall(f"p:nvCxnSpPr/p:cNvCxnSpPr/a:{endpoint}", NS)
                    self.assertEqual(ref.attrib, {"id": target_id, "idx": str(site)})
            else:
                self.assertFalse(edge["native_binding"])
                self.assertIsNone(obj.find(".//a:stCxn", NS))
                self.assertIsNone(obj.find(".//a:endCxn", NS))
                self.assertIsNotNone(obj.find("p:spPr/a:noFill", NS))
                commands = custom_geometry(obj)
            self.assertEqual(len(commands), len(edge["commands"]))
            for actual, expected in zip(commands, edge["commands"]):
                self.assertEqual((actual[0], len(actual)), (expected[0], len(expected)))
                for a, b in zip(actual[1:], expected[1:]):
                    self.assertAlmostEqual(a, b, delta=.001)


if __name__ == "__main__":
    unittest.main()
