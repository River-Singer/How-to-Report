"""Deterministic, measured topology lowering to editable native scene groups.

By default straight edges avoid non-endpoint node interiors. Tree and layered
graphs can opt into checked, port-normal routes within their allocated slot.
"""
from __future__ import annotations

import copy
import math
import re

from presentation_document import resolve_text, resolve_value
from presentation_svg import connection_site, frame, number, route_path_data, runtime_helpers
from presentation_typography import STYLE_FIELDS, measure_text_block, resolve_text_style
from report_ppt import TemplateInputError, load_template


VERSION = "0.1"
LAYOUTS = ("tree", "layered", "radial", "cycle", "arch")
MAX_NODES = 64
MAX_EDGES = 256
COMMON = {"id", "type", "component", "frame", "metadata", "source_ref", "content_ref", "relation_ref", "role"}
OPTIONS = {"layout", "nodes", "edges", "style", "node_width", "node_height", "node_padding", "node_gap",
           "layer_gap", "padding", "direction", "root_id", "center_id", "arrow", "marker_size", "label_gap",
           "band", "interior", "variant", "coordinate_refiner", "routing"}
NODE_FIELDS = {"id", "label", "width", "height", "shape", "fill", "stroke", "style", "role", "marker"}
EDGE_FIELDS = {"id", "from", "to", "arrow", "preset", "label", "from_port", "to_port"}
PAINT_FIELDS = {"fill", "stroke", "stroke_width", "marker_fill", "marker_color"}
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.:-]*\Z")
EPS = .01
DEFAULT_RANK_WIDTH = 160
_SIZE_FAILURES = {"capacity", "text_measurement", "text_overflow"}


class TopologyError(TemplateInputError):
    """A measurable topology failure with machine-readable location and remedy."""

    def __init__(self, message, diagnostic):
        super().__init__(message)
        self.diagnostic = diagnostic


def topology_label_id(component_id, node_id):
    """Stable author/SVG identity of a native topology node's label."""
    return f"{component_id}--node--{node_id}--label"


def topology_shape_id(component_id, node_id):
    return f"{component_id}--node--{node_id}--shape"


def native_label_frame(preset, bounds):
    """The preset's actual DrawingML text rectangle in page coordinates."""
    from pptx_shapes import get_preset_registry
    x, y, w, h = bounds
    adjustments = {}
    if preset == "roundRect":
        short = min(w, h)
        adjustments["adj"] = round(min(8, short/2)/short*100000)
    rect = get_preset_registry().evaluate(preset, w, h, adjustments=adjustments).text_rectangle
    if rect is None:
        raise TemplateInputError(f"{preset}: missing native text rectangle")
    return [x+rect.left, y+rect.top, rect.right-rect.left, rect.bottom-rect.top]


def topology_catalog(name=None, tokens=None):
    """Return the actual supported schema, algorithms, examples and limitations."""
    from presentation_curve_router import validate_routing
    if name is not None and name not in LAYOUTS:
        raise TemplateInputError(f"unknown topology layout {name!r}")
    if tokens is None:
        _, _, tokens = load_template()
    definitions = {
        "tree": {"purpose": "A rooted directed tree.", "algorithm": "Kahn longest-path ranks; four bounded barycenter sweeps",
                 "constraints": ["one root", "exactly one parent per other node", "connected", "acyclic"]},
        "layered": {"purpose": "A directed acyclic dependency graph.", "algorithm": "Kahn longest-path ranks; four bounded barycenter sweeps",
                    "constraints": ["acyclic", "no isolated nodes unless it is the only node", "long edges may be rejected for node obstruction"]},
        "radial": {"purpose": "A center and variable spokes.", "algorithm": "center plus evenly spaced ellipse angles",
                   "constraints": ["all edges join the center and a spoke", "every spoke connected"]},
        "cycle": {"purpose": "An ordered directed cycle.", "algorithm": "default: evenly spaced ellipse nodes; arrow-ring: measured thick annular arrow segments",
                  "variants": ["default", "arrow-ring"],
                  "constraints": ["at least three nodes (arrow-ring: 3..6)", "explicit edges must follow node order or its reverse"]},
        "arch": {"purpose": "External nodes on an upper elliptical arch with an optional interior layout tree.",
                 "algorithm": "ellipse angles; external labels; maximum-area inner rectangle with clearance",
                 "constraints": ["node markers are ellipses", "optional solid annular band is an editable custom shape, not a connector",
                                 "interior recursively forbids topology", "interior must fit the computed safe rectangle"]},
    }
    examples = {}
    for kind in LAYOUTS:
        nodes = [{"id": "a", "label": "Node A"}, {"id": "b", "label": "Node B"}, {"id": "c", "label": "Node C"}]
        example = {"id": "structure", "type": "component", "component": "topology", "frame": [60, 150, 1160, 510],
                   "layout": kind, "nodes": nodes}
        if kind in {"tree", "layered"}:
            example["edges"] = [{"id": "ab", "from": "a", "to": "b"}, {"id": "ac", "from": "a", "to": "c"}]
        if kind == "arch":
            example["interior"] = {"id": "inside", "type": "column", "gap": 16, "children": [
                {"id": "capability", "type": "leaf", "element": {"type": "text", "role": "heading", "text": "Shared capabilities"}},
                {"id": "foundation", "type": "leaf", "element": {"type": "text", "text": "Common foundation"}}]}
        examples[kind] = example
    selected = [name] if name else list(LAYOUTS)
    return copy.deepcopy({
        "topology_contract": VERSION, "component": "topology", "scene_type": "component",
        "common_required": ["id", "type=component", "component=topology", "frame", "layout", "nodes"],
        "fields": sorted(COMMON | OPTIONS), "node_fields": sorted(NODE_FIELDS), "edge_fields": sorted(EDGE_FIELDS),
        "capacity": {"nodes": [1, MAX_NODES], "edges": [0, MAX_EDGES]},
        "definitions": {key: definitions[key] for key in selected},
        "defaults": {"direction": "down", "node_width": "initially up to 160px, native ranks may reflow (arch: natural label width capped at 120px)",
                     "node_height": "measured; never shrink font", "node_padding": 12, "node_gap": 20,
                     "layer_gap": 36, "padding": 12, "marker_size": 40, "label_gap": 10, "band": True, "arrow": False},
        "style_fields": sorted(STYLE_FIELDS | PAINT_FIELDS), "text_style": resolve_text_style(tokens, "body"),
        "node_semantics": "width/height are positive explicit sizes; label supports normal fact text bindings; marker is optional short editable text, arch only",
        "message_targets": "On persistent layout pages, tree, layered and default cycle node labels bind as <leaf-id>--node--<node-id>--label.",
        "direction": ["down", "right"], "padding": "nonnegative number, applied to all four sides",
        "band_fields": ["thickness", "fill", "stroke", "stroke_width"],
        "band_semantics": "arch only; boolean or object; 14px thickness by default; solid theme fill/stroke; no gradient or shadow",
        "variant": {"scope": "cycle only", "default": "default", "arrow-ring": {
            "purpose": "Qualitative closed process; equal angle stages do not encode numeric shares.",
            "capacity": [3, 6], "geometry": "thick solid annular arrows with widened heads; circle fits the allocated frame",
            "labels": "horizontal native text; measured safe rectangle inside each arc body; no font shrinking",
            "colors": "palette categorical order; optional node.fill; automatic contrasting label ink unless explicitly styled",
            "limits": "node_width/node_height, node width/height/shape/stroke and paint style reject; arrows cannot be disabled; no badges or interior",
            "example": {"id": "cycle", "type": "component", "component": "topology", "layout": "cycle", "variant": "arrow-ring",
                        "frame": [100, 140, 600, 510], "nodes": [{"id": "discover", "label": "Discover"}, {"id": "design", "label": "Design"},
                                                               {"id": "verify", "label": "Verify"}, {"id": "improve", "label": "Improve"}]}}},
        "automatic_edges": "radial: first node (or center_id) to every spoke; cycle: node input order closed; tree/layered: explicit edges; arch: none",
        "interior": "arch only: normal row/column/grid/leaf layout root; node IDs are prefixed by topology ID; nested topology is rejected",
        "connectors": {"presets": ["line"], "arrow": "boolean, native connectors only", "labels": "not supported; explicit labels reject",
                       "scope": "default without routing: all endpoints and connectors in the same native group",
                       "routing_check": "straight segments against non-endpoint occupied rectangles; crossings between edges are not removed",
                       "limits": "without routing there are no detours or automatic crossing minimization guarantees"},
        "routing": {
            "layouts": ["tree", "layered"], "defaults_when_enabled": validate_routing({}),
            "modes": {"native": "one line or curvedConnector2..5 with both connection sites",
                      "precise": "one open editable path per edge, no attachment or arrows"},
            "edge_fields": {"from_port": "top/right/bottom/left", "to_port": "top/right/bottom/left"},
            "placement": "native layered automatic ports may shift one obstructing singleton rank to clear a direct edge",
            "native_labels": "measured in the preset text rectangle, preserving the node's minimum padding",
            "width_reflow": "if ordinary native ranks cannot contain text, try measured automatic widths before routing",
            "layer_gap_reflow": "native two-child forks with fixed facing ports may expand the default gap before routing unless coordinate_refiner is set",
            "inverse": "native opposing sites, two provably unusable or empty candidate slots, checked curvedConnector5",
            "constraints": ["omitted ports are selected automatically, supplied ports are fixed",
                            "clearance >= 0 px, min_radius > 0 px, candidate_cap integer 1..4096",
                            "positive visible stroke_width >= 0.01 px, no authored preset, guides or waypoints"],
            "scope": "component frame and all its node and label boxes; no cross-component or post-drag rerouting",
            "report": "topology_routes in the measured layout and saved layout report",
            "example_ref": "assets/design-system/examples/curve-topology.json",
        },
        "measurement": "shared DrawingML text estimator; actual PowerPoint rendering remains a separate check",
        "output": "editable native group with topology_report metadata and stable node/edge IDs",
        "examples": {key: examples[key] for key in selected},
    })


def _overlap(a, b, gap=0):
    return (a[0] < b[0] + b[2] + gap - EPS and b[0] < a[0] + a[2] + gap - EPS
            and a[1] < b[1] + b[3] + gap - EPS and b[1] < a[1] + a[3] + gap - EPS)


def _segment_hits_box(start, end, box):
    """Liang-Barsky clipping, excluding tangencies to the rectangle boundary."""
    x, y, width, height = box
    lo, hi = 0., 1.
    dx, dy = end[0] - start[0], end[1] - start[1]
    for origin, delta, minimum, maximum in ((start[0], dx, x + EPS, x + width - EPS),
                                             (start[1], dy, y + EPS, y + height - EPS)):
        if abs(delta) < 1e-12:
            if not minimum < origin < maximum:
                return False
        else:
            first, last = sorted(((minimum - origin) / delta, (maximum - origin) / delta))
            lo, hi = max(lo, first), min(hi, last)
            if lo >= hi:
                return False
    return hi > 0 and lo < 1


class _Topology:
    def __init__(self, item, facts, canvas, tokens):
        self.facts, self.canvas = facts, canvas
        if tokens is None:
            _, _, tokens = load_template()
        self.tokens = tokens
        if not isinstance(item, dict):
            raise TemplateInputError("topology must be an object")
        self.item = resolve_value(copy.deepcopy(item), facts)
        self.identifier = self.item.get("id", "")
        if not isinstance(self.identifier, str) or not ID.fullmatch(self.identifier):
            raise TemplateInputError("topology id must be a stable SVG-compatible identifier")
        self.kind = self.item.get("layout")
        if self.kind not in LAYOUTS:
            self.fail("unknown topology layout", path="layout", reason="unsupported_layout")
        self.variant = self.item.get("variant", "default")
        if self.variant not in ("default", "arrow-ring") or ("variant" in self.item and self.kind != "cycle"):
            self.fail("variant supports default/arrow-ring on cycle only", path="variant", reason="unsupported_variant")
        if self.item.get("type") != "component" or self.item.get("component") != "topology":
            self.fail("requires type=component and component=topology", reason="invalid_component")
        unknown = set(self.item) - COMMON - OPTIONS
        if unknown:
            self.fail(f"unsupported topology fields {sorted(unknown)}", reason="unsupported_fields")
        self.bounds = list(frame(self.item.get("frame"), self.identifier, canvas))
        if not isinstance(self.item.get("metadata", {}), dict):
            self.fail("metadata must be an object", path="metadata")
        self.pad = self.num("padding", 12)
        self.gap = self.num("node_gap", 20)
        self.layer_gap = self.num("layer_gap", 36)
        self.node_pad = self.num("node_padding", 12)
        x, y, width, height = self.bounds
        self.area = [x + self.pad, y + self.pad, width - self.pad * 2, height - self.pad * 2]
        if min(self.area[2:]) <= 0:
            self.fail("padding leaves no topology area", reason="capacity", available=self.bounds[2:])
        self.direction = self.item.get("direction", "down")
        if self.direction not in ("down", "right"):
            self.fail("direction must be down or right", path="direction")
        for key in ("arrow",):
            if key in self.item and type(self.item[key]) is not bool:
                self.fail(f"{key} must be a boolean", path=key)
        if self.kind != "arch" and set(self.item) & {"interior", "band", "marker_size", "label_gap"}:
            self.fail("interior/band/marker_size/label_gap apply to arch only", reason="unsupported_fields")
        if self.kind not in {"tree", "layered"} and "direction" in self.item:
            self.fail("direction applies to tree/layered only", path="direction")
        if self.kind != "radial" and "center_id" in self.item:
            self.fail("center_id applies to radial only", path="center_id")
        if self.kind not in {"tree", "layered"} and "root_id" in self.item:
            self.fail("root_id applies to tree/layered only", path="root_id")
        self.supplied_style = self.item.get("style", {})
        if not isinstance(self.supplied_style, dict) or set(self.supplied_style) - STYLE_FIELDS - PAINT_FIELDS:
            self.fail("unsupported topology style fields", path="style")
        self.paint = {"fill": "surfaceMuted", "stroke": "primary", "stroke_width": 2,
                      "marker_fill": "primary", "marker_color": "#FFFFFF", **{k: v for k, v in self.supplied_style.items() if k in PAINT_FIELDS}}
        try:
            number(self.paint["stroke_width"], self.identifier + ".style.stroke_width", 0)
        except TemplateInputError as exc:
            self.fail(str(exc), path="style.stroke_width")
        self.routing = None
        if "routing" in self.item:
            from presentation_curve_router import validate_routing
            if self.kind not in {"tree", "layered"}:
                self.fail("routing applies to tree/layered only", path="routing", reason="unsupported_route")
            try:
                self.routing = validate_routing(self.item["routing"])
            except ValueError as exc:
                self.fail(str(exc), path="routing")
            if (self.paint["stroke_width"] < .01 or not isinstance(self.paint["stroke"], str)
                    or not self.paint["stroke"].strip() or self.paint["stroke"] == "none"):
                self.fail("routed edges require a visible stroke at least 0.01px wide", path="style")
        self.native_nodes = self.routing is not None and self.routing["mode"] == "native"
        self.helpers = runtime_helpers()
        self.children, self.boxes, self.occupied, self.measurements = [], {}, {}, {}
        self.read_graph()

    def fail(self, message, **details):
        details.setdefault("reason", "invalid_input")
        details.setdefault("suggestions", ["enlarge the frame, reduce node count, or simplify the structure; retain the authored font size"])
        diagnostic = {"node_id": details.pop("node_id", self.identifier), "path": details.pop("path", "topology"), **details}
        raise TopologyError(f"{self.identifier}: {message}", diagnostic)

    def num(self, key, default, minimum=0):
        return number(self.item.get(key, default), self.identifier + "." + key, minimum)

    def cid(self, suffix):
        return self.identifier + "--" + suffix

    def shape_id(self, node_id):
        return topology_shape_id(self.identifier, node_id)

    def read_graph(self):
        self.nodes = self.item.get("nodes")
        if not isinstance(self.nodes, list) or not 1 <= len(self.nodes) <= MAX_NODES:
            self.fail(f"nodes capacity is 1..{MAX_NODES}", path="nodes")
        self.by_id = {}
        for index, node in enumerate(self.nodes):
            path = f"nodes[{index}]"
            if not isinstance(node, dict) or set(node) - NODE_FIELDS or not {"id", "label"} <= set(node):
                self.fail("each node requires id/label and supported node fields", path=path)
            identifier = node["id"]
            if not isinstance(identifier, str) or not ID.fullmatch(identifier) or identifier in self.by_id:
                self.fail("node IDs must be unique stable SVG-compatible identifiers", path=path + ".id")
            if self.kind != "arch" and "marker" in node:
                self.fail("marker applies to arch only", path=path + ".marker")
            if self.kind == "arch" and set(node) & {"height", "shape"}:
                self.fail("arch uses measured external labels and ellipse markers; height/shape are unsupported", path=path)
            if node.get("shape", "roundRect") not in ("rect", "roundRect", "ellipse"):
                self.fail("node shape must be rect, roundRect or ellipse", path=path + ".shape")
            if self.routing:
                for field in ("fill", "stroke"):
                    value = node.get(field, self.paint[field])
                    if not isinstance(value, str) or not value.strip():
                        self.fail("expected a color or role", node_id=identifier, path=path + "." + field)
            self.by_id[identifier] = node
        self.center = self.item.get("center_id", self.nodes[0]["id"])
        if self.kind == "radial" and (not isinstance(self.center,str) or self.center not in self.by_id):
            self.fail("center_id must name a node", path="center_id")
        edges = self.item.get("edges")
        if edges is None:
            if self.kind == "radial":
                edges = [{"id": "spoke-" + n["id"], "from": self.center, "to": n["id"]} for n in self.nodes if n["id"] != self.center]
            elif self.kind == "cycle":
                edges = [{"id": "cycle-" + n["id"], "from": n["id"], "to": self.nodes[(i + 1) % len(self.nodes)]["id"]} for i, n in enumerate(self.nodes)]
            else:
                edges = []
        if not isinstance(edges, list) or len(edges) > MAX_EDGES:
            self.fail(f"edges capacity is 0..{MAX_EDGES}", path="edges")
        self.edges, seen, pairs = [], set(), set()
        self.parents = {n: [] for n in self.by_id}
        self.successors = {n: [] for n in self.by_id}
        for index, edge in enumerate(edges):
            path = f"edges[{index}]"
            if not isinstance(edge, dict) or set(edge) - EDGE_FIELDS or not {"id", "from", "to"} <= set(edge):
                self.fail("each edge requires id/from/to and supported edge fields", path=path)
            identifier = edge["id"]
            if not isinstance(identifier, str) or not ID.fullmatch(identifier) or identifier in seen:
                self.fail("edge IDs must be unique stable SVG-compatible identifiers", path=path + ".id")
            if not all(isinstance(edge[k],str) and edge[k] in self.by_id for k in ("from","to")):
                self.fail("edge names an unknown endpoint", path=path, reason="unknown_endpoint")
            pair = edge["from"], edge["to"]
            if pair[0] == pair[1] or pair in pairs:
                self.fail("self edges and duplicate directed edges are unsupported", path=path)
            if "arrow" in edge and type(edge["arrow"]) is not bool:
                self.fail("edge arrow must be a boolean", path=path + ".arrow")
            if self.routing is None:
                if edge.get("preset", "line") != "line" or set(edge) & {"label", "from_port", "to_port"}:
                    self.fail("only straight native connectors without edge labels or explicit ports are supported without routing",
                              path=path, reason="unsupported_route")
            else:
                if set(edge) & {"preset", "label"}:
                    self.fail("routing does not accept explicit presets or labels", path=path, reason="unsupported_route")
                for field in ("from_port", "to_port"):
                    if field in edge and edge[field] not in ("top", "right", "bottom", "left"):
                        self.fail("port must be top, right, bottom or left", path=path + "." + field)
                if self.routing["mode"] == "precise" and edge.get("arrow", self.item.get("arrow", False)):
                    self.fail("precise paths do not support arrows; use native routing or omit the arrow",
                              path=path + ".arrow", reason="unsupported_route")
            seen.add(identifier)
            pairs.add(pair)
            self.edges.append(edge)
            self.parents[pair[1]].append(pair[0])
            self.successors[pair[0]].append(pair[1])
        if self.kind in {"tree", "layered", "radial"} and len(self.nodes) > 1:
            orphans = [n for n in self.by_id if not self.parents[n] and not self.successors[n]]
            if orphans:
                self.fail(f"isolated nodes have no edges: {orphans}", reason="orphan_nodes", node_id=orphans[0])
        if self.kind == "radial" and any(self.center not in (e["from"], e["to"]) for e in self.edges):
            self.fail("radial edges must join the center and a spoke", reason="invalid_radial_edge")
        if self.kind == "cycle":
            if len(self.nodes) < 3:
                self.fail("cycle requires at least three nodes", path="nodes")
            order = [n["id"] for n in self.nodes]
            forward = {(n, order[(i + 1) % len(order)]) for i, n in enumerate(order)}
            reverse = {(b, a) for a, b in forward}
            if pairs not in (forward, reverse):
                self.fail("cycle edges must form the closed input node order or its reverse", reason="invalid_cycle")

    def node_style(self, node):
        explicit = node.get("style", {})
        if not isinstance(explicit, dict) or set(explicit) - STYLE_FIELDS:
            self.fail("unsupported node text style", node_id=node["id"], path="nodes.style")
        overrides = {"align": "center", "vertical_anchor": "middle", **{k: v for k, v in self.supplied_style.items() if k in STYLE_FIELDS}, **explicit}
        try:
            return resolve_text_style(self.tokens, node.get("role", self.item.get("role", "body")), overrides)
        except (TypeError, ValueError, OverflowError) as exc:
            self.fail(str(exc), node_id=node["id"], path="nodes.style")

    def measure(self, node, width, padding=None, *, known_height=None):
        padding = self.node_pad if padding is None else padding
        style = self.node_style(node)
        left, top, right, bottom = style["insets"]
        inset_x = inset_y = padding
        preset = node.get("shape", "roundRect")
        if self.native_nodes:
            # A roundRect's 8px corner radius saturates at a short side of
            # 16px. Ellipse horizontal insets depend only on the width.
            dx, dy, _, _ = native_label_frame(preset, [0, 0, width, known_height or 16])
            inset_x = max(padding, dx)
            if preset != "ellipse":
                inset_y = max(padding, dy)
        content_width = width - inset_x * 2 - left - right
        if content_width <= 0:
            self.fail("node padding leaves no text width", node_id=node["id"], reason="capacity", available=width)
        try:
            measured = measure_text_block(resolve_text(node["label"], self.facts), content_width, style, self.helpers)
        except ValueError as exc:
            self.fail(str(exc), node_id=node["id"], path="nodes.label", reason="text_measurement", available=content_width)
        if self.routing:
            if measured["text"].strip() and style["color"] == "none":
                self.fail("routed node text requires a visible color", node_id=node["id"], path="nodes.style.color")
            if not measured["text"].strip() and all(node.get(k, self.paint[k]) == "none" for k in ("fill", "stroke")):
                self.fail("routed node has no visible shape or label", node_id=node["id"], path="nodes.label")
        text_height = measured["height"] + top + bottom
        height = text_height + inset_y * 2
        if self.native_nodes and preset == "ellipse":
            # The text rectangle occupies 1/sqrt(2) of the bounding height.
            height = max(height, text_height*math.sqrt(2))
        self.measurements[node["id"]] = {"label": measured["text"], "lines": len(measured["lines"]),
            "text_width": max(measured["widths"]), "required_height": height, "font_size": style["font_size"]}
        return height

    def node_size(self, node, default_width):
        width = number(node.get("width", self.item.get("node_width", default_width)), "node width", .000001)
        known = node.get("height", self.item.get("node_height"))
        if known is not None:
            known = number(known, "node height", .000001)
        required = self.measure(node, width, known_height=known)
        height = number(node.get("height", self.item.get("node_height", required)), "node height", .000001)
        if height + EPS < required:
            self.fail("node height cannot contain measured text", node_id=node["id"], reason="text_overflow",
                      available=height, required=required, overflow_px=required-height, axis="y")
        return [width, height]

    def dimensions(self, width_limit=None):
        width_limit = self.area[2] if width_limit is None else width_limit
        if width_limit <= 0:
            self.fail("nodes and gaps exceed available width", reason="capacity", available=self.area[2], axis="x")
        return {n["id"]: self.node_size(n, min(DEFAULT_RANK_WIDTH, width_limit)) for n in self.nodes}

    def reflow_sizes(self, layers, width_limit, failure):
        """Recover text capacity before any edge budget has been consumed."""
        from presentation_topology_widths import fit_widths

        preferred = min(DEFAULT_RANK_WIDTH, width_limit)
        fixed = {n["id"]: self.node_size(n, preferred) for n in self.nodes if "width" in n}

        def measure(identifier, width):
            try:
                return self.node_size(self.by_id[identifier], width)[1]
            except TopologyError as exc:
                if exc.diagnostic["reason"] not in _SIZE_FAILURES:
                    raise
                return None

        evidence = {"initial_reason": failure.diagnostic["reason"]}
        widths = fit_widths(layers=layers, down=self.direction == "down", fixed=fixed,
                            width=self.area[2], height=self.area[3], preferred=preferred,
                            node_gap=self.gap, layer_gap=self.layer_gap, measure=measure,
                            evidence=evidence, epsilon=EPS)
        if widths is None:
            failure.diagnostic["width_reflow"] = evidence
            raise failure
        # Restore only final measurements, never the last sampled width.
        sizes = {n["id"]: self.node_size(n, widths.get(n["id"], preferred)) for n in self.nodes}
        evidence["line_counts"] = {n: self.measurements[n]["lines"] for n in widths}
        self.report["width_reflow"] = evidence
        return sizes

    def add_node(self, node, bounds):
        identifier = node["id"]
        self.boxes[identifier] = list(bounds)
        self.occupied[identifier] = [list(bounds)]
        self.children.append({"id": self.shape_id(identifier), "type": "shape", "shape": node.get("shape", "roundRect"), "frame": list(bounds),
            "fill": node.get("fill", self.paint["fill"]), "stroke": node.get("stroke", self.paint["stroke"]), "stroke_width": self.paint["stroke_width"]})
        x, y, width, height = bounds
        label = [x+self.node_pad, y+self.node_pad, width-2*self.node_pad, height-2*self.node_pad]
        style = self.node_style(node)
        if self.native_nodes:
            preset = node.get("shape", "roundRect")
            label = native_label_frame(preset, bounds)
            # Subtract the preset inset once. User-supplied style insets
            # apply on top of the larger of node_padding and preset inset.
            dx, dy = label[0]-x, label[1]-y
            style["insets"] = [extra + max(0, self.node_pad-inset)
                               for extra, inset in zip(style["insets"], (dx, dy, dx, dy))]
            if preset == "roundRect" and self.node_pad < 3:
                # A shared rank height can change the rounded corner's guide.
                required = self.measure(node, width, known_height=height)
                if height + EPS < required:
                    self.fail("native node text does not fit the preset", node_id=identifier,
                              reason="text_overflow", available=height, required=required, axis="y")
        self.children.append({"id": topology_label_id(self.identifier, identifier), "type": "text", "text": node["label"],
            "frame": label, "role": node.get("role", self.item.get("role", "body")), "style": style})

    def ranked(self):
        degree = {n: len(p) for n, p in self.parents.items()}
        roots = [n for n in self.by_id if degree[n] == 0]
        ranks = {n: 0 for n in self.by_id}
        pending, visited = list(roots), []
        while pending:
            current = pending.pop(0)
            visited.append(current)
            for child in self.successors[current]:
                ranks[child] = max(ranks[child], ranks[current] + 1)
                degree[child] -= 1
                if degree[child] == 0:
                    pending.append(child)
        if len(visited) != len(self.nodes):
            self.fail("directed cycle in tree/layered topology", reason="directed_cycle", node_id=next(n for n in self.by_id if degree[n]))
        if self.kind == "tree" and (len(roots) != 1 or any(len(p) != 1 for n, p in self.parents.items() if n not in roots)):
            self.fail("tree requires one root and exactly one parent per other node", reason="invalid_tree")
        if "root_id" in self.item and (self.item["root_id"] not in roots or (self.kind == "tree" and roots != [self.item["root_id"]])):
            self.fail("root_id must name a graph root", path="root_id")
        layers = [[n for n in self.by_id if ranks[n] == r] for r in range(max(ranks.values()) + 1)]

        def _bilayer_crossings_bit(upper_layer, lower_layer):
            """PLE-M05-C: Barth-Mutzel-Juenger O(e log v + v) Fenwick Tree crossing counter."""
            if len(upper_layer) <= 1 or len(lower_layer) <= 1:
                return 0
            lower_pos = {n: idx for idx, n in enumerate(lower_layer)}
            edges_idx = []
            for u_idx, u in enumerate(upper_layer):
                targets = sorted(lower_pos[v] for v in self.successors[u] if v in lower_pos)
                for v_idx in targets:
                    edges_idx.append((u_idx, v_idx))
            if len(edges_idx) <= 1:
                return 0
            m = len(lower_layer)
            bit = [0] * (m + 1)
            crossings = 0
            seen_edges = 0
            for _, v_idx in edges_idx:
                # Query count of previous edges with target <= v_idx
                i = v_idx + 1
                leq = 0
                while i > 0:
                    leq += bit[i]
                    i -= i & -i
                crossings += seen_edges - leq
                seen_edges += 1
                # Increment BIT at v_idx + 1
                i = v_idx + 1
                while i <= m:
                    bit[i] += 1
                    i += i & -i
            return crossings

        def _total_crossings(cur_layers):
            return sum(
                _bilayer_crossings_bit(cur_layers[r], cur_layers[r + 1])
                for r in range(len(cur_layers) - 1)
            )

        # PLE-M05-C: Barycenter sweeps with best-state retention + bounded adjacent-swap local search
        best_layers = [list(layer) for layer in layers]
        best_crossings = _total_crossings(best_layers)
        for sweep in range(4):
            sequence = range(1, len(layers)) if sweep % 2 == 0 else range(len(layers) - 2, -1, -1)
            for rank in sequence:
                neighbor_rank = rank - 1 if sweep % 2 == 0 else rank + 1
                positions = {n: i for i, n in enumerate(layers[neighbor_rank])}
                neighbors = self.parents if sweep % 2 == 0 else self.successors
                old = {n: i for i, n in enumerate(layers[rank])}
                def barycenter(n):
                    values = [positions[p] for p in neighbors[n] if p in positions]
                    return sum(values) / len(values) if values else old[n]
                layers[rank].sort(key=barycenter)
            cur_c = _total_crossings(layers)
            if cur_c < best_crossings:
                best_crossings = cur_c
                best_layers = [list(layer) for layer in layers]

        layers = best_layers
        # Bounded adjacent-swap local search (strict monotonic non-increase)
        if best_crossings > 0:
            for _pass in range(2):
                improved = False
                for r_idx, layer in enumerate(layers):
                    if len(layer) < 2:
                        continue
                    for pos in range(len(layer) - 1):
                        before = (
                            (_bilayer_crossings_bit(layers[r_idx - 1], layer) if r_idx > 0 else 0)
                            + (_bilayer_crossings_bit(layer, layers[r_idx + 1]) if r_idx + 1 < len(layers) else 0)
                        )
                        layer[pos], layer[pos + 1] = layer[pos + 1], layer[pos]
                        after = (
                            (_bilayer_crossings_bit(layers[r_idx - 1], layer) if r_idx > 0 else 0)
                            + (_bilayer_crossings_bit(layer, layers[r_idx + 1]) if r_idx + 1 < len(layers) else 0)
                        )
                        if after < before:
                            best_crossings -= (before - after)
                            improved = True
                        else:
                            layer[pos], layer[pos + 1] = layer[pos + 1], layer[pos]
                if not improved or best_crossings == 0:
                    break
        x, y, width, height = self.area
        down = self.direction == "down"
        cross_available, main_available = (width, height) if down else (height, width)
        max_count = max(map(len, layers))
        # For left-to-right, each rank gets an independent measured width and packed heights.
        width_limit = (width-(max_count-1)*self.gap)/max_count if down else (width-(len(layers)-1)*self.layer_gap)/len(layers)
        try:
            sizes = self.dimensions(width_limit)
            cross_sizes, main_sizes, required = self.rank_spans(layers, sizes, down)
        except TopologyError as failure:
            if (not self.native_nodes or "node_width" in self.item or width_limit <= 0
                    or all("width" in n for n in self.nodes)
                    or failure.diagnostic["reason"] not in _SIZE_FAILURES):
                raise
            sizes = self.reflow_sizes(layers, width_limit, failure)
            cross_sizes, main_sizes, required = self.rank_spans(layers, sizes, down)
        layer_gap = self.layer_gap
        if (self.routing is not None and self.native_nodes and "layer_gap" not in self.item
                and "coordinate_refiner" not in self.item):
            from presentation_topology_offsets import fork_gap
            spacing = fork_gap(layers=layers, edges=self.edges, sizes=sizes, down=down, node_gap=self.gap,
                               initial=layer_gap, available=main_available-sum(main_sizes),
                               radius=self.routing["min_radius"])
            if spacing is not None:
                self.report["layer_gap_reflow"] = spacing
                layer_gap = spacing["selected_gap_px"]
                required = sum(main_sizes)+layer_gap
        cursor = (y if down else x)+(main_available-required)/2
        use_pava = str(self.item.get("coordinate_refiner") or "").strip().lower() == "pava"
        pava_across: dict[str, float] | None = None
        if use_pava:
            from presentation_topology_pava import refine_layered_cross_positions
            pava_across = refine_layered_cross_positions(
                layers,
                [(e["from"], e["to"]) for e in self.edges],
                sizes,
                cross_start=(x if down else y),
                cross_available=cross_available,
                gap=self.gap,
                down=down,
            )
        for index, layer in enumerate(layers):
            across = (x if down else y)+(cross_available-cross_sizes[index])/2
            for n in layer:
                w, h = sizes[n]
                pos_across = pava_across[n] if (pava_across is not None and n in pava_across) else across
                box = [pos_across,cursor,w,h] if down else [cursor,pos_across,w,h]
                self.add_node(self.by_id[n], box)
                across += (w if down else h)+self.gap
            cursor += main_sizes[index]+layer_gap
        self.report["layers"] = layers
        self.report["crossings"] = best_crossings
        self.report["algorithm"] = "kahn-longest-path+barycenter-4+bounded-pava" if use_pava else "kahn-longest-path+barycenter-4"

    def rank_spans(self, layers, sizes, down):
        width, height = self.area[2:]
        cross_available, main_available = (width, height) if down else (height, width)
        # Automatic heights may share a rank's measured maximum, keeping adjacent-rank
        # fan-out above the next row. Explicit authored heights remain exact.
        if down:
            for layer in layers:
                rank_height=max(sizes[n][1] for n in layer)
                for n in layer:
                    if "height" not in self.by_id[n] and "node_height" not in self.item:
                        sizes[n][1]=rank_height
        cross_sizes = [sum(sizes[n][0 if down else 1] for n in layer)+(len(layer)-1)*self.gap for layer in layers]
        main_sizes = [max(sizes[n][1 if down else 0] for n in layer) for layer in layers]
        required = sum(main_sizes)+(len(layers)-1)*self.layer_gap
        if max(cross_sizes) > cross_available + EPS or required > main_available + EPS:
            self.fail("ranked nodes do not fit the available frame", reason="capacity", available=[width,height],
                      required=[max(cross_sizes),required] if down else [required,max(cross_sizes)])
        return cross_sizes, main_sizes, required

    def circular(self):
        sizes = self.dimensions(min(160, self.area[2]/3))
        x, y, width, height = self.area
        maxw, maxh = max(s[0] for s in sizes.values()), max(s[1] for s in sizes.values())
        rx, ry = (width-maxw)/2, (height-maxh)/2
        if min(rx, ry) <= 0:
            self.fail("circular nodes exceed the frame", reason="capacity")
        center = x+width/2, y+height/2
        ring = [n for n in self.nodes if self.kind != "radial" or n["id"] != self.center]
        if self.kind == "radial":
            w, h = sizes[self.center]
            self.add_node(self.by_id[self.center], [center[0]-w/2,center[1]-h/2,w,h])
        for i, node in enumerate(ring):
            angle = -math.pi/2 + math.tau*i/len(ring)
            w, h = sizes[node["id"]]
            self.add_node(node, [center[0]+rx*math.cos(angle)-w/2,center[1]+ry*math.sin(angle)-h/2,w,h])
        self.report.update(algorithm="ellipse-uniform-angle", ellipse={"center": list(center), "radii": [rx,ry]})

    def arch(self):
        x, y, width, height = self.area
        size, label_gap = self.num("marker_size", 40, .000001), self.num("label_gap", 10)
        if "node_height" in self.item:
            self.fail("arch labels are measured; node_height is unsupported", path="node_height")
        labels = {}
        from text_measure import measure_text
        for node in self.nodes:
            style=self.node_style(node)
            value=resolve_text(node["label"],self.facts)
            natural=max(measure_text(line,size=style["font_size"],family=style["font_family"],weight=str(style["weight"])) for line in value.split("\n"))
            natural+=style["insets"][0]+style["insets"][2]+1
            w = number(node.get("width", self.item.get("node_width", min(120,width/5,max(40,natural)))), "arch label width", .000001)
            h = self.measure(node,w,0)
            labels[node["id"]] = w,h
        maxw, maxh = max(v[0] for v in labels.values()), max(v[1] for v in labels.values())
        side = size/2+label_gap+maxw
        top, bottom = size/2+label_gap+maxh, max(size/2,maxh/2)
        cx, cy = x+width/2,y+height-bottom
        rx, ry = width/2-side, height-top-bottom
        if min(rx,ry) <= 0:
            self.fail("arch labels and markers leave no ellipse", reason="capacity", available=[width,height])
        band = self.item.get("band", True)
        if type(band) is not bool and not isinstance(band,dict):
            self.fail("band must be boolean or an object", path="band")
        band_options = band if isinstance(band,dict) else {}
        if set(band_options)-{"thickness","fill","stroke","stroke_width"}:
            self.fail("unsupported band fields", path="band")
        thickness = number(band_options.get("thickness",14),"band.thickness",.000001) if band is not False else 0
        if thickness >= min(rx,ry):
            self.fail("band thickness exceeds ellipse radii", path="band.thickness",reason="capacity")
        if band is not False:
            innerx, innery = rx-thickness,ry-thickness
            path = (f"M {cx-rx:g} {cy:g} A {rx:g} {ry:g} 0 0 1 {cx+rx:g} {cy:g} "
                    f"L {cx+innerx:g} {cy:g} A {innerx:g} {innery:g} 0 0 0 {cx-innerx:g} {cy:g} Z")
            self.children.append({"id":self.cid("arch-band"),"type":"shape","shape":"path","frame":[cx-rx,cy-ry,rx*2,ry],"d":path,
                "fill":band_options.get("fill",self.paint["fill"]),"stroke":band_options.get("stroke",self.paint["stroke"]),
                "stroke_width":number(band_options.get("stroke_width",self.paint["stroke_width"]),"band.stroke_width",0)})
        for i,node in enumerate(self.nodes):
            angle = math.pi/2 if len(self.nodes)==1 else math.pi-math.pi*i/(len(self.nodes)-1)
            cosine,sine = math.cos(angle),math.sin(angle)
            mx,my = cx+rx*cosine,cy-ry*sine
            w,h = labels[node["id"]]
            if cosine < -.55:
                label = [mx-size/2-label_gap-w,my-h/2,w,h]
            elif cosine > .55:
                label = [mx+size/2+label_gap,my-h/2,w,h]
            else:
                label = [mx-w/2,my-size/2-label_gap-h,w,h]
            marker = [mx-size/2,my-size/2,size,size]
            self.boxes[node["id"]] = marker
            self.occupied[node["id"]] = [marker,label]
            self.children.append({"id":self.shape_id(node["id"]),"type":"shape","shape":"ellipse","frame":marker,
                "fill":node.get("fill",self.paint["marker_fill"]),"stroke":node.get("stroke",self.paint["stroke"]),"stroke_width":self.paint["stroke_width"]})
            self.children.append({"id":self.cid("node--"+node["id"]+"--label"),"type":"text","frame":label,
                "text":node["label"],"role":node.get("role",self.item.get("role","body")),"style":self.node_style(node)})
            if "marker" in node:
                marker_style = {**self.node_style(node),"insets":[0,0,0,0],"align":"center","vertical_anchor":"middle","color":self.paint["marker_color"]}
                try:
                    measured=measure_text_block(resolve_text(node["marker"],self.facts),size-8,marker_style,self.helpers)
                except ValueError as exc:
                    self.fail(str(exc),node_id=node["id"],path="nodes.marker",reason="text_measurement")
                if measured["height"] > size-8+EPS:
                    self.fail("marker text exceeds marker",node_id=node["id"],path="nodes.marker",reason="text_overflow")
                self.children.append({"id":self.cid("node--"+node["id"]+"--marker"),"type":"text","text":node["marker"],
                    "frame":[mx-size/2+4,my-size/2+4,size-8,size-8],"style":marker_style})
        # sqrt(2) turns a radial clearance into a conservative axis-aligned box
        # clearance at the 45-degree corner of the inscribed rectangle.
        clearance=max(thickness,math.sqrt(2)*(size/2+self.gap))
        innerx,innery=rx-clearance,ry-clearance
        self.report.update(algorithm="ellipse-arch+maximum-area-inner-rectangle",ellipse={"center":[cx,cy],"radii":[rx,ry]},band_thickness=thickness)
        if "interior" in self.item:
            if min(innerx,innery)<=0:
                self.fail("markers and clearance leave no interior area",path="interior",reason="capacity")
            halfw,tall=innerx/math.sqrt(2),innery/math.sqrt(2)
            bounds=[cx-halfw,cy-tall,halfw*2,tall]
            interior=copy.deepcopy(self.item["interior"])
            self.prepare_interior(interior)
            from presentation_layout import lower_layout_page
            page,report=lower_layout_page({"id":self.cid("interior-page"),"kind":"layout","layout_version":VERSION,"layout":interior},
                self.facts,self.canvas,self.tokens,bounds=bounds)
            self.children.extend(page["elements"])
            self.report.update(interior_bounds=bounds,interior_ellipse_radii=[innerx,innery],interior_report=report)

    def prepare_interior(self, node):
        def visit(value):
            if isinstance(value,dict):
                if value.get("component")=="topology":
                    self.fail("recursive topology inside arch interior is unsupported",path="interior",reason="recursive_topology")
                for child in value.values():
                    visit(child)
            elif isinstance(value,list):
                for child in value:
                    visit(child)
        visit(node)
        # Layout node identity is local to this topology, but the lowered scene is page-global.
        def prefix(current):
            if not isinstance(current,dict):
                return
            if isinstance(current.get("id"),str):
                current["id"]=self.cid("interior--"+current["id"])
            if isinstance(current.get("paint_order"), list):
                current["paint_order"] = [self.cid("interior--"+key) if isinstance(key, str) else key
                                          for key in current["paint_order"]]
            for child in current.get("children",[]):
                prefix(child)
        prefix(node)

    def validate_boxes(self):
        x,y,width,height=self.area
        for identifier,boxes in self.occupied.items():
            for box in boxes:
                bx,by,bw,bh=box
                if bx<x-EPS or by<y-EPS or bx+bw>x+width+EPS or by+bh>y+height+EPS:
                    self.fail("generated node or label exceeds the topology area",node_id=identifier,reason="out_of_bounds",available=self.area,required=box)
        identifiers=list(self.occupied)
        for i,a in enumerate(identifiers):
            for b in identifiers[i+1:]:
                if any(_overlap(first,last,self.gap) for first in self.occupied[a] for last in self.occupied[b]):
                    self.fail(f"nodes or labels {a!r} and {b!r} violate node_gap", node_id=a,
                              reason="node_overlap", other_node_id=b, required_gap=self.gap,
                              **self.reflow_evidence())

    @staticmethod
    def port(box, target):
        x,y,w,h=box
        dx,dy=target[0]-(x+w/2),target[1]-(y+h/2)
        if abs(dx)/w>=abs(dy)/h:
            return ("right",(x+w,y+h/2)) if dx>=0 else ("left",(x,y+h/2))
        return ("bottom",(x+w/2,y+h)) if dy>=0 else ("top",(x+w/2,y))

    def reflow_evidence(self):
        return {key: self.report[key] for key in ("width_reflow", "layer_gap_reflow") if key in self.report}

    def routed_edge(self, edge, index, route):
        path = f"edges[{index}]"
        arrow = edge["arrow"]
        if route["status"] != "ROUTED":
            suggestions = ["allow automatic ports or change the node layout"]
            if route["status"] == "SEARCH_INCOMPLETE":
                spacing = self.report.get("layer_gap_reflow")
                advice = spacing.get("suggestion") if isinstance(spacing, dict) else None
                suggestions.append(advice or "enlarge the slot or increase the layer gap")
                if route["budget_reached"] and route["candidate_cap"] < 4096:
                    suggestions.append("increase routing.candidate_cap up to 4096")
            self.fail(f"edge {edge['id']!r}: {route['status']} ({route['reason']})",
                      path=path, code="topology_route_failed", **route, suggestions=suggestions,
                      **self.reflow_evidence())

        if self.routing is None:
            raise TemplateInputError(f"{self.identifier}: computed edge requires routing")
        native = self.routing["mode"] == "native"
        if (route["mode"] != self.routing["mode"] or route["native_endpoint_references"] != native
                or (route["preset"] == "path") == native):
            self.fail("solver changed the requested connection type", path=path,
                      reason="unsupported_route", edge_id=edge["id"])
        shape_id = self.cid("edge--" + edge["id"])
        route.update(shape_id=shape_id, arrow=arrow, native_binding=native)
        for key, point in (("from", "start"), ("to", "end")):
            node_id = edge[key]
            port = route[key + "_port"]
            site_point, site = connection_site(self.by_id[node_id].get("shape", "roundRect"),
                                               self.boxes[node_id], port)
            if math.dist(site_point, route[point]) > 1e-7:
                self.fail("route endpoint does not coincide with its preset site", path=path,
                          reason="connection_site_mismatch", edge_id=edge["id"])
            route[key] = node_id
            route[key + "_shape"] = self.shape_id(node_id)
            route[key + "_site"] = site if native else None
            route["requested_" + key + "_port"] = edge.get(key + "_port")

        common = {"id": shape_id, "stroke": self.paint["stroke"], "stroke_width": route["stroke_width"]}
        if native:
            return {**common, "type": "connector", "from": route["from_shape"], "to": route["to_shape"],
                    "from_port": route["from_port"], "to_port": route["to_port"], "arrow": arrow,
                    "preset": route["preset"], "adjustments": route["adjustments"]}

        # The scene frame is the converter's control-point envelope. Straight
        # horizontal/vertical paths still require positive encoding dimensions.
        commands = route["commands"]
        xs = [x for cmd in commands for x in cmd[1::2]]
        ys = [y for cmd in commands for y in cmd[2::2]]
        encoding_frame = [min(xs), min(ys), max(max(xs)-min(xs), 1), max(max(ys)-min(ys), 1)]
        return {**common, "type": "shape", "shape": "path", "fill": "none",
                "frame": encoding_frame, "d": route_path_data(commands)}

    def add_edges(self):
        if self.routing is not None:
            from presentation_topology_offsets import solve_edges
            requests = [{"arrow": self.item.get("arrow", False), **edge} for edge in self.edges]
            movable = self.kind == "layered" and "coordinate_refiner" not in self.item
            try:
                boxes, routes, placement = solve_edges(
                    boxes=self.boxes, edges=requests, layers=self.report["layers"] if movable else None,
                    direction=self.direction, area=self.bounds, inner=self.area, routing=self.routing,
                    stroke=self.paint["stroke_width"], node_gap=self.gap)
            except ValueError as exc:
                self.fail(str(exc), path="routing")
            if boxes is not self.boxes:
                self.children = []
                for identifier, box in boxes.items():
                    self.add_node(self.by_id[identifier], box)
                self.validate_boxes()
            connectors = [self.routed_edge(requests[index], index, route) for index, route in enumerate(routes)]
            self.children[0:0] = connectors
            self.report["routing"] = {
                "routing_version": "0.1", **self.routing, "component_id": self.identifier,
                "direction": self.direction, "area": list(self.bounds), "node_frames": copy.deepcopy(self.boxes),
                "edges": routes, "paint_order": [child["id"] for child in self.children],
                "scope": "all node and label frames in this topology group, edges painted first",
                "visibility": "all node boxes protected regardless of fill, no hidden node exemptions",
                "external_layers": "not_measured", "post_edit": "not_measured",
                **({"placement": placement} if placement is not None else {}),
                **self.reflow_evidence(),
            }
            if self.native_nodes:
                self.report["routing"]["native_nodes"] = [
                    {"node_id": node, "shape_id": self.shape_id(node), "label_id": topology_label_id(self.identifier, node)}
                    for node in self.boxes]
                warnings = []
                for route in routes:
                    checks = route["checks"]
                    if checks.get("branch_departure") == "against_target" or checks["shared_site_intersections"]:
                        warnings.append({
                            "edge_id": route["edge_id"], "from": route["from"], "to": route["to"],
                            "departure": checks.get("branch_departure"),
                            "shared_site_intersections": checks["shared_site_intersections"],
                            "suggestion": "expand the slot across the flow, review layer_gap and node_gap, "
                                          "or confirm changes to port locks",
                        })
                if warnings:
                    self.report["routing"]["branch_warnings"] = warnings
            return
        connectors=[]
        for edge in self.edges:
            a,b=self.boxes[edge["from"]],self.boxes[edge["to"]]
            ca,cb=(a[0]+a[2]/2,a[1]+a[3]/2),(b[0]+b[2]/2,b[1]+b[3]/2)
            if self.kind in {"tree","layered"}:
                if self.direction=="down":
                    from_port,start="bottom",(a[0]+a[2]/2,a[1]+a[3])
                    to_port,end="top",(b[0]+b[2]/2,b[1])
                else:
                    from_port,start="right",(a[0]+a[2],a[1]+a[3]/2)
                    to_port,end="left",(b[0],b[1]+b[3]/2)
            else:
                from_port,start=self.port(a,cb)
                to_port,end=self.port(b,ca)
            for n,boxes in self.occupied.items():
                if n not in {edge["from"],edge["to"]} and any(_segment_hits_box(start,end,box) for box in boxes):
                    self.fail(f"straight edge {edge['id']!r} intersects non-endpoint node {n!r}; obstacle routing is unavailable",
                        node_id=n,path="edges."+edge["id"],reason="edge_obstruction",edge_id=edge["id"],
                        suggestions=["use adjacent ranks, enable routing for tree/layered, or split the structure"])
            if "interior_bounds" in self.report and _segment_hits_box(start,end,self.report["interior_bounds"]):
                self.fail(f"straight edge {edge['id']!r} crosses the reserved interior; obstacle routing is unavailable",
                          path="edges."+edge["id"],reason="edge_obstruction",edge_id=edge["id"])
            connectors.append({"id":self.cid("edge--"+edge["id"]),"type":"connector","from":self.shape_id(edge["from"]),
                "to":self.shape_id(edge["to"]),"from_port":from_port,"to_port":to_port,"preset":"line",
                "arrow":edge.get("arrow",self.item.get("arrow",False)),"stroke":self.paint["stroke"],"stroke_width":max(.01,self.paint["stroke_width"])})
        # Behind the nodes, while keeping endpoint shapes and connectors in one scope.
        self.children[0:0]=connectors

    def render(self):
        self.report={"topology_version":VERSION,"layout":self.kind,"node_count":len(self.nodes),"edge_count":len(self.edges),
                     "bounds":self.bounds,"routing":"straight segments; non-endpoint occupied rectangles checked; edge crossings not optimized"}
        if self.variant == "arrow-ring":
            from presentation_cycle_arrows import lower_arrow_ring
            lower_arrow_ring(self)
        elif self.kind in {"tree","layered"}:
            self.ranked()
        elif self.kind in {"radial","cycle"}:
            self.circular()
        else:
            self.arch()
        self.validate_boxes()
        if "interior_bounds" in self.report:
            for identifier,boxes in self.occupied.items():
                if any(_overlap(box,self.report["interior_bounds"],self.gap) for box in boxes):
                    self.fail("interior safe rectangle violates external node clearance",node_id=identifier,path="interior",reason="node_overlap")
        if self.variant != "arrow-ring":
            self.add_edges()
        self.report.update(node_frames=copy.deepcopy(self.boxes),occupied_frames=copy.deepcopy(self.occupied),measurements=self.measurements,
                           checks=["text measurement","component containment","pairwise node and label gap",
                                   "whole route, stroke, ports and curvature" if self.routing else "straight edge obstruction"])
        if self.variant == "arrow-ring":
            self.report["checks"] = ["text measurement", "component containment", "label rectangle inside annular body",
                                     "pairwise label gap", "disjoint directed angular sectors", "palette contrasting label ink"]
        metadata={**self.item.get("metadata",{}),"component":"topology","component_contract":VERSION,"component_frame":self.bounds,"topology_report":self.report}
        result={k:copy.deepcopy(v) for k,v in self.item.items() if k in COMMON-{"type","component","frame","metadata"}}
        return {**result,"type":"group","children":self.children,"metadata":metadata}


def lower_topology(item, facts, canvas, tokens=None):
    """Lower a source topology on every build; never mutate the author graph/tree."""
    return _Topology(item,facts,canvas,tokens).render()
