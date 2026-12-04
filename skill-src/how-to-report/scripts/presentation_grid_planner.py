"""Finite semantic grid patterns; every candidate uses the ordinary layout solver.

The result is a persistent layout author, never a cache of final frames. Groups
and their order are declared by the caller. This does not infer semantics, split
paragraphs/pages, shrink fonts, or claim optimal design outside the finite set.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
from pathlib import Path
import re

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint, load_template
from presentation_document import evaluate_facts, validate_document
from presentation_layout import ALGORITHM as LAYOUT_ALGORITHM, LIMITS as LAYOUT_LIMITS, lower_layout_page


VERSION = "0.1"
ALGORITHM = "declared-groups-bounded-grid-v2"
MAX_CANDIDATES = 96
PATTERNS = {
    "G01": ("通栏文档流", "ordered-flow", "1..12 ordered groups; no automatic continuation"),
    "G02": ("等宽双栏", "equal-columns", "exactly 2 peer groups; column-major reading"),
    "G03": ("主体与侧栏", "primary-sidebar", "primary then supporting; ratios 2:1 or 3:2"),
    "G04": ("引导与主体", "sidebar-primary", "supporting then primary; ratios 1:2 or 2:3"),
    "G06": ("四区矩阵", "matrix", "exactly 4 peer groups; 2 columns; row-major reading"),
    "G07": ("上总下分", "lead-support", "lead then 2..3 supporting groups; 1..3 support columns"),
    "G10": ("多层混合条带", "ordered-bands", "2..3 explicit consecutive bands, 1..4 groups per band"),
}
UNSUPPORTED = ["semantic inference or reordering", "automatic pagination", "automatic text splitting",
               "font shrinking", "row spans or subgrid", "global aesthetic optimization",
               "components without intrinsic sizing or an explicit aspect_ratio constraint"]


class GridPlanningError(TemplateInputError):
    """Failure with a serializable diagnostic report; no partial author is returned."""

    def __init__(self, message, report):
        self.report = copy.deepcopy(report)
        super().__init__(message)


def grid_pattern_catalog(identifier=None):
    """Library records and a concrete request example for each callable pattern."""
    records = []
    for key, (label, relation, capacity) in PATTERNS.items():
        records.append({"id": "grid." + key, "kind": "grid-pattern", "version": VERSION,
            "status": "high_level", "executable": True, "purpose": label + " / executable grid 栅格",
            "relations": [relation, "grid", "栅格"], "capacity": capacity,
            "compile_contract": "grid-compose request -> persistent layout tree -> build --geometry-policy computed",
            "compiler_ref": "scripts/presentation_grid_planner.py", "presentation_role": "computed-grid-pattern",
            "schema_scope": "inline-on-describe", "preview_refs": [],
            "example_ref": "assets/design-system/examples/grid-patterns.json",
            "unsupported": copy.deepcopy(UNSUPPORTED),
            "validation": {"scope": "finite measured geometry; target rendering requires separate verification",
                           "user_quality_acceptance": "not_established"},
            "status_scope": "callable author entry; not a quality or semantic correctness verdict"})
    if identifier is None:
        return records
    record = next((record for record in records if record["id"] == identifier), None)
    if record is None:
        raise TemplateInputError(f"unsupported grid pattern {identifier!r}; supported: {', '.join('grid.' + key for key in PATTERNS)}")
    record["contract"] = {
        "request": "grid_request_version=0.1, project_id, pages, optional revision/brief/sources/facts/profile",
        "page": "id,title,patterns:[grid.ID,...],groups; optional job,notes,intent,source,bands",
        "group": "id,role (flow|peer|primary|supporting|lead),blocks; optional metadata/source_ref/content_ref/relation_ref",
        "block": "id and exactly one of element or layout; element is a normal geometry-free payload; layout is a normal row/column/grid/overlay subtree without its root id; optional aspect_ratio for element blocks,metadata/source_ref/content_ref/relation_ref",
        "sizing": "text measured at actual width; explicit aspect_ratio takes precedence for non-text; registered intrinsic components otherwise measure content; remaining components/image/chart/shape require aspect_ratio",
        "registered_charts": "element type=chart, asset=chart.ID, data and options use the existing chart-assets contract unchanged; aspect_ratio allocates its box",
        "bands": "G10 only: list of consecutive arrays of group IDs; every group exactly once in original order",
        "selection": "minimum measured required page height, then measured text line count, then stable pattern ID and variant order",
        "output": "normal 0.1 author layout tree plus candidate reports; rerun grid-compose to reconsider pattern after changes",
        "score_scope": "capacity/compactness within explicit legal candidates, not occupancy, aesthetics or global fewest pages",
    }
    return record


def _keys(value, allowed, where):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise TemplateInputError(f"{where}: expected fields {sorted(allowed)}")


def _id(value, where):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", value):
        raise TemplateInputError(f"{where}: expected stable SVG-compatible ID")
    return value


REFERENCES = {"metadata", "source_ref", "content_ref", "relation_ref"}


def _size_leaf(node, *, nested=False):
    """Apply one size contract to both flat blocks and nested layout leaves."""
    bid, element = node.get("id"), node.get("element")
    if not isinstance(element, dict) or not isinstance(element.get("type"), str) or element["type"] not in {"text", "component", "image", "chart", "shape", "canvas_svg"}:
        raise TemplateInputError(f"{bid}: require normal text/component/image/chart/shape/canvas_svg element")
    if set(element) & {"id", "frame", "x", "y", "width", "height", "computed_layout_metrics"}:
        raise TemplateInputError(f"{bid}: geometry and computed metrics are engine-owned")
    if "aspect_ratio" in node:
        ratio = node["aspect_ratio"]
        try:
            valid_ratio = not isinstance(ratio, bool) and isinstance(ratio, (int, float)) and math.isfinite(ratio) and ratio > 0
        except OverflowError:
            valid_ratio = False
        if not valid_ratio:
            raise TemplateInputError(f"{bid}: aspect_ratio must be positive and finite")
        if element["type"] == "text":
            raise TemplateInputError(f"{bid}: text uses measured height, without aspect_ratio")
        if "sizing" in node:
            raise TemplateInputError(f"{bid}: declare aspect_ratio or intrinsic sizing, not both")
    elif element["type"] == "component":
        from presentation_composition import INTRINSIC_COMPONENTS
        if not isinstance(element.get("component"), str) or element["component"] not in INTRINSIC_COMPONENTS:
            raise TemplateInputError(f"{bid}: component {element.get('component')!r} has no intrinsic contract; declare its aspect_ratio")
        if "sizing" not in node:
            node["sizing"] = "intrinsic"
    elif element["type"] in {"image", "chart", "shape"}:
        if not nested or not (set(node) & {"width", "height"}):
            raise TemplateInputError(f"{bid}: this primitive has no intrinsic contract; declare its aspect_ratio")
        # A normal nested layout may declare a rule height or arrow width.
        # The existing layout solver validates and computes those constraints.


def _block_tree(block):
    """Use the existing layout vocabulary for bounded local mixed-content groups."""
    _keys(block, {"id", "element", "layout", "aspect_ratio", "max_width", "min_width", "min_height"} | REFERENCES, "block")
    bid = _id(block.get("id"), "block.id")
    if ("element" in block) == ("layout" in block):
        raise TemplateInputError(f"{bid}: block requires exactly one of element or layout")
    if {"max_width", "min_width", "min_height"} & block.keys() and ("element" not in block or not isinstance(block["element"], dict)
                                 or block["element"].get("type") not in ("chart", "component", "image", "canvas_svg")):
        raise TemplateInputError(f"{bid}: width/height limits on blocks require an image, chart, component or canvas_svg")
    if "element" in block:
        node = {**block, "type": "leaf"}
    else:
        subtree = block["layout"]
        if not isinstance(subtree, dict) or not isinstance(subtree.get("type"), str) or subtree["type"] not in {"row", "column", "grid", "overlay"}:
            raise TemplateInputError(f"{bid}: block.layout requires a row/column/grid/overlay subtree")
        if "id" in subtree or "aspect_ratio" in block:
            raise TemplateInputError(f"{bid}: block.layout root ID is assigned from the block; aspect_ratio belongs to leaves")
        node = {**subtree, "id": bid,
                **{key: block[key] for key in REFERENCES if key in block}}
    # Bound the caller's original tree before recursive copying or ID walking.
    # Otherwise a deeply nested JSON input raises RecursionError before the
    # declared layout depth limit can produce a normal input diagnostic.
    pending = [(node, 0)]
    count = 0
    while pending:
        child, depth = pending.pop()
        count += 1
        if not isinstance(child, dict) or depth > LAYOUT_LIMITS["depth"] or count > LAYOUT_LIMITS["nodes"]:
            raise TemplateInputError(f"{bid}: nested layout must have at most {LAYOUT_LIMITS['nodes']} nodes and depth {LAYOUT_LIMITS['depth']}")
        _id(child.get("id"), "layout.id")
        if child.get("type") == "leaf":
            if "children" in child:
                raise TemplateInputError(f"{bid}: nested leaf cannot have children")
        else:
            if not isinstance(child.get("type"), str) or child["type"] not in {"row", "column", "grid", "overlay"}:
                raise TemplateInputError(f"{bid}: nested layout requires row/column/grid/overlay/leaf nodes")
            children = child.get("children")
            if not isinstance(children, list):
                raise TemplateInputError(f"{bid}: nested container requires children")
            pending.extend((entry, depth+1) for entry in reversed(children))
    node = copy.deepcopy(node)
    pending = [node]
    while pending:
        child = pending.pop()
        if child["type"] == "leaf":
            _size_leaf(child, nested="layout" in block)
        else:
            pending.extend(child["children"])
    return node


def _node_ids(node):
    yield node["id"]
    for child in node.get("children", []):
        yield from _node_ids(child)


def _check_page(page):
    _keys(page, {"id", "title", "job", "notes", "intent", "source", "patterns", "groups", "bands"}, "grid page")
    if not isinstance(page.get("id"), str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", page["id"]):
        raise TemplateInputError("page.id must be a safe stable filename identifier")
    if "title" not in page:
        raise TemplateInputError("page.title is required")
    patterns = page.get("patterns")
    if not isinstance(patterns, list) or not 1 <= len(patterns) <= len(PATTERNS):
        raise TemplateInputError("page.patterns requires 1..7 explicit registered IDs")
    for pattern in patterns:
        grid_pattern_catalog(pattern)
    if len(set(patterns)) != len(patterns):
        raise TemplateInputError("page.patterns contains duplicate IDs")
    groups = page.get("groups")
    if not isinstance(groups, list) or not 1 <= len(groups) <= 12:
        raise TemplateInputError("page.groups requires 1..12 ordered semantic groups")
    seen = set()
    for group in groups:
        _keys(group, {"id", "role", "blocks"} | REFERENCES, "group")
        identifier = _id(group.get("id"), "group.id")
        if identifier in seen:
            raise TemplateInputError(f"duplicate group/block ID {identifier}")
        seen.add(identifier)
        if not isinstance(group.get("role"), str) or group["role"] not in {"flow", "peer", "primary", "supporting", "lead"}:
            raise TemplateInputError(f"{identifier}: group.role must declare flow/peer/primary/supporting/lead")
        blocks = group.get("blocks")
        if not isinstance(blocks, list) or not 1 <= len(blocks) <= 16:
            raise TemplateInputError(f"{identifier}: blocks capacity 1..16")
        for block in blocks:
            for bid in _node_ids(_block_tree(block)):
                if bid in seen:
                    raise TemplateInputError(f"duplicate group/block/nested ID {bid}")
                seen.add(bid)
    if "bands" in page:
        bands = page["bands"]
        if not isinstance(bands, list) or not 2 <= len(bands) <= 3 or any(not isinstance(band, list) or not 1 <= len(band) <= 4 for band in bands):
            raise TemplateInputError("G10 bands require 2..3 arrays of 1..4 group IDs")
        if [item for band in bands for item in band] != [group["id"] for group in groups]:
            raise TemplateInputError("bands must cover every group exactly once in original reading order")


def _variants(pattern, page):
    """Semantically legal finite topology variants; never reorder a group."""
    roles = [group["role"] for group in page["groups"]]
    count = len(roles)
    if pattern == "grid.G01":
        return [("flow", None)]
    if "bands" in page and pattern != "grid.G10":
        return []
    if pattern == "grid.G02" and roles == ["peer", "peer"]:
        return [("equal", [1, 1])]
    if pattern == "grid.G03" and roles == ["primary", "supporting"]:
        return [("2-1", [2, 1]), ("3-2", [3, 2])]
    if pattern == "grid.G04" and roles == ["supporting", "primary"]:
        return [("1-2", [1, 2]), ("2-3", [2, 3])]
    if pattern == "grid.G06" and roles == ["peer"] * 4:
        return [("2x2", [1, 1])]
    if pattern == "grid.G07" and 3 <= count <= 4 and roles == ["lead"] + ["supporting"] * (count - 1):
        return [(f"support-{columns}", columns) for columns in range(1, count)]
    if pattern == "grid.G10" and "bands" in page:
        return [("bands-" + "-".join(map(str, columns)), columns)
                for columns in itertools.product(*(range(1, len(band) + 1) for band in page["bands"]))]
    return []


def _tree(page, pattern, variant, values):
    gap, inner_gap = values["spacing"]["lg"], values["spacing"]["sm"]
    used = {group["id"] for group in page["groups"]}
    for group in page["groups"]:
        for block in group["blocks"]:
            used.update(_node_ids(_block_tree(block)))

    def fresh(suffix):
        # Page filenames may start with a digit; SVG/layout object IDs may not.
        prefix = page["id"] if not page["id"][0].isdigit() else "page-" + page["id"]
        value = prefix + "--grid-" + suffix
        while value in used:
            value += "-generated"
        used.add(value)
        return value

    def container(kind, children, suffix, **kwargs):
        return {"id": fresh(suffix), "type": kind, "gap": gap,
                "align": "stretch" if kind == "column" else "start", "children": children, **kwargs}

    def grid(children, ratios, suffix):
        # Pass each actual track width into the group before measuring ratio
        # leaves. Group contents retain column start justification; only their
        # outer container shares the row's height.
        return container("grid", children, suffix, align="stretch", columns=[{"fr": weight} for weight in ratios])

    nodes = []
    for group in page["groups"]:
        leaves = [_block_tree(block) for block in group["blocks"]]
        metadata = copy.deepcopy(group.get("metadata", {}))
        if not isinstance(metadata, dict):
            raise TemplateInputError("group.metadata must be an object")
        if "grid_semantic_role" in metadata and metadata["grid_semantic_role"] != group["role"]:
            raise TemplateInputError("group.metadata.grid_semantic_role conflicts with role")
        metadata["grid_semantic_role"] = group["role"]
        nodes.append({"id": group["id"], "type": "column", "gap": inner_gap, "children": leaves,
                      **{key: copy.deepcopy(group[key]) for key in REFERENCES - {"metadata"} if key in group},
                      "metadata": metadata})
    if pattern == "grid.G01":
        if "bands" in page:
            by_id = {node["id"]: node for node in nodes}
            nodes = [container("column", [by_id[gid] for gid in band], f"band-{index}")
                     for index, band in enumerate(page["bands"])]
        body = container("column", nodes, "body")
    elif pattern in {"grid.G02", "grid.G03", "grid.G04", "grid.G06"}:
        body = grid(nodes, variant, "body")
    elif pattern == "grid.G07":
        body = container("column", [nodes[0], grid(nodes[1:], [1] * variant, "support")], "body")
    else:
        by_id = {node["id"]: node for node in nodes}
        body = container("column", [grid([by_id[gid] for gid in band], [1] * columns, f"band-{index}")
            for index, (band, columns) in enumerate(zip(page["bands"], variant))], "body")
    # Outer layout uses theme margins, not fixed scene coordinates. All child
    # dimensions, including title/footer, are freshly measured by the solver.
    canvas = values["canvas"]
    bx, _, bw, _ = values["body"]["frame"]
    _, fy, _, fh = values["footer"]["textFrame"]
    children = [{"id": fresh("title"), "type": "leaf", "element": {
        "type": "text", "role": "title", "text": copy.deepcopy(page["title"])}}, body]
    body["grow"] = 1
    if "source" in page:
        children.append({"id": fresh("source"), "type": "leaf", "element": {
            "type": "text", "role": "caption", "text": copy.deepcopy(page["source"])}})
    root = container("column", children, "root", align="stretch",
        padding=[bx, values["header"]["titleFrame"][1], canvas["width"] - bx - bw, canvas["height"] - fy - fh])
    result = {"id": page["id"], "kind": "layout", "layout_version": "0.1",
        "job": copy.deepcopy(page.get("job", "Declared semantic grid")), "layout": root,
        "content_diagnostics": {"region_node_id": body["id"]}}
    for key in ("notes", "intent"):
        if key in page:
            result[key] = copy.deepcopy(page[key])
    return result


def plan_grid_document(request, *, template_root=DEFAULT_TEMPLATE, tokens=None, profile=None, asset_root=None):
    """Return (normal author, evidence report), or GridPlanningError with report.

    Each candidate performs width allocation, text/component remeasurement and
    hard bounds checks through lower_layout_page. Successful trees remain live:
    later fact edits are remeasured by normal computed build. Replanning is an
    explicit operation, so a fact patch cannot silently change semantic layout.
    """
    from presentation_library import profile_identity, profile_path
    from presentation_composition import expand_page
    from presentation_document import resolve_text, resolve_value
    from presentation_svg import SceneRenderer
    from presentation_text_profile import validate_profile_text_floor
    _keys(request, {"grid_request_version", "project_id", "revision", "brief", "sources", "facts", "pages", "profile"}, "grid request")
    if request.get("grid_request_version") != VERSION:
        raise TemplateInputError('grid_request_version must be "0.1"')
    pages = request.get("pages")
    if not isinstance(pages, list) or not 1 <= len(pages) <= 64:
        raise TemplateInputError("grid request pages capacity is 1..64")
    for page in pages:
        _check_page(page)
    selected_profile = profile or request.get("profile", "report-14pt")
    if profile and "profile" in request and profile != request["profile"]:
        raise TemplateInputError("profile argument conflicts with request")
    identity = profile_identity(selected_profile)
    path = profile_path(selected_profile)
    profile_snapshot = path.read_bytes()
    if hashlib.sha256(profile_snapshot).hexdigest() != identity["sha256"]:
        raise TemplateInputError("profile bytes changed after verification")
    if tokens is not None and hashlib.sha256(Path(tokens).read_bytes()).hexdigest() != identity["sha256"]:
        raise TemplateInputError("explicit tokens conflict with selected grid profile")
    _, _, values = load_template(template_root, tokens or path)
    if fingerprint(values) != fingerprint(json.loads(profile_snapshot.decode("utf-8"))):
        raise TemplateInputError("loaded tokens differ from declared profile snapshot")
    author = {"schema_version": "0.1", "project_id": request.get("project_id"), "revision": request.get("revision", 1),
              "brief": copy.deepcopy(request.get("brief", {})), "sources": copy.deepcopy(request.get("sources", [])),
              "facts": copy.deepcopy(request.get("facts", {})), "pages": []}
    if not isinstance(author["brief"], dict):
        raise TemplateInputError("brief must be an object")
    if "design_profile" in author["brief"] and author["brief"]["design_profile"] != identity:
        raise TemplateInputError("brief.design_profile conflicts with selected grid profile")
    author["brief"]["design_profile"] = identity
    if "palette_id" in author["brief"]:
        from presentation_palette import apply_palette
        values = apply_palette(values, author["brief"]["palette_id"])
    facts = evaluate_facts(author)
    report = {"grid_request_version": VERSION, "algorithm": ALGORITHM, "layout_algorithm": LAYOUT_ALGORITHM,
        "request_sha256": fingerprint(request), "planner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "tokens_sha256": fingerprint(values), "profile": identity, "status": "pass", "pages": [],
        "selection_objective": ["minimum required page height", "measured text lines", "pattern ID", "variant order"],
        "scope": "finite declared candidates; no occupancy reward, global pagination or aesthetic quality claim",
        "unsupported": copy.deepcopy(UNSUPPORTED)}
    for page in pages:
        page_report = {"page_id": page["id"], "status": "fail", "candidates": [],
            "group_order": [group["id"] for group in page["groups"]],
            "block_order": [block["id"] for group in page["groups"] for block in group["blocks"]]}
        report["pages"].append(page_report)
        feasible = []
        for pattern in sorted(page["patterns"]):
            variants = _variants(pattern, page)
            if not variants:
                page_report["candidates"].append({"pattern": pattern, "status": "ineligible", "diagnostic": {
                    "code": "grid_semantic_contract", "reason": grid_pattern_catalog(pattern)["capacity"]}})
            for index, (variant_id, variant) in enumerate(variants):
                if len(page_report["candidates"]) >= MAX_CANDIDATES:
                    raise GridPlanningError("grid candidate bound exceeded", report)
                layout = _tree(page, pattern, variant, values)
                candidate = {"pattern": pattern, "variant": variant_id, "tree": copy.deepcopy(layout["layout"])}
                page_report["candidates"].append(candidate)
                measured = None
                stage = "layout"
                try:
                    canvas = [values["canvas"]["width"], values["canvas"]["height"]]
                    scene, measured = lower_layout_page(layout, facts, canvas, values)
                    stage = "component_expansion"
                    expanded = expand_page(scene, facts, canvas, values)
                    stage = "render_validation"
                    svg, _, _ = SceneRenderer(expanded, values, asset_root, resolve_text, resolve_value, facts, literal_list_markers=True).render()
                    validate_profile_text_floor(author, layout, svg, "computed")
                except (ValueError, TypeError, KeyError, OSError) as exc:
                    diagnostic = copy.deepcopy(exc.diagnostic) if isinstance(getattr(exc, "diagnostic", None), dict) else {
                        "code": "grid_candidate_invalid", "node_id": page["id"], "reason": str(exc)}
                    diagnostic["stage"] = stage
                    candidate.update(status="fail", diagnostic=diagnostic,
                        required_height=measured["nodes"][0]["minimum_height"] if measured is not None else (
                            diagnostic.get("required") if diagnostic.get("axis") == "y" else None))
                    if measured is not None:
                        candidate["layout_report"] = measured
                    continue
                required = round(measured["nodes"][0]["minimum_height"], 6)
                line_count = sum(node.get("line_count", 0) for node in measured["nodes"])
                score = [required, line_count, pattern, index]
                candidate.update(status="pass", required_height=required, score=score, layout_report=measured)
                feasible.append((score, layout, candidate))
        if not feasible:
            report["status"] = "fail"
            continue
        _, chosen, winner = min(feasible, key=lambda item: item[0])
        page_report.update(status="pass", selected={key: copy.deepcopy(winner[key]) for key in ("pattern", "variant", "score")},
                           selected_tree=copy.deepcopy(chosen["layout"]))
        chosen["grid_source"] = {"page": copy.deepcopy(page), "pattern": winner["pattern"], "variant": winner["variant"]}
        author["pages"].append(chosen)
    if report["status"] == "fail":
        raise GridPlanningError("No feasible grid candidate for: " + ", ".join(page["page_id"] for page in report["pages"] if page["status"] == "fail"), report)
    author["brief"]["grid_usage"] = {"contract": VERSION, "algorithm": ALGORITHM, "request_sha256": report["request_sha256"],
        "planner_sha256": report["planner_sha256"], "selections": {page["page_id"]: page["selected"] for page in report["pages"]}}
    validate_document(author)
    if path.read_bytes() != profile_snapshot or (tokens is not None and Path(tokens).read_bytes() != profile_snapshot):
        raise TemplateInputError("profile bytes changed during grid planning")
    return author, report
