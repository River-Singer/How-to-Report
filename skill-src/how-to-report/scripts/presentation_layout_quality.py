"""Auditable comparison of feasible, content-equivalent computed layouts.

This is a small geometric preference model, not an aesthetic score. Unknown
metrics remain unknown and are excluded from the shared comparison dimensions.
"""
from __future__ import annotations

import copy

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint
from presentation_measurement import measure_document
from presentation_content_diagnostics import rectangle_union_area

VERSION = "0.1"
METRICS = ("alignment_spread_px", "spacing_spread_px", "short_final_line_count",
           "text_line_count", "text_leaf_excess_height_px")
EDGES = {"left": lambda b: b[0], "right": lambda b: b[0]+b[2],
         "top": lambda b: b[1], "bottom": lambda b: b[1]+b[3],
         "center_x": lambda b: b[0]+b[2]/2, "center_y": lambda b: b[1]+b[3]/2}


class LayoutQualityError(TemplateInputError):
    def __init__(self, message, report):
        self.report = copy.deepcopy(report)
        super().__init__(message)


def layout_quality_contract():
    return {"layout_quality_version": VERSION, "required": ["candidates"],
        "candidates": "1..16 objects {id, author}; ordinary persistent-layout documents, 1..16 pages each",
        "equivalence": "same ordered page IDs, leaf IDs and complete element payloads, facts, sources, typography/palette brief, jobs and notes; only layout constraints/containers may differ",
        "expectations": {"alignments": "optional {node_ids:[at least 2], edge:left|right|top|bottom|center_x|center_y, page_id?:id}",
                         "spacing": "optional {node_ids:[at least 3 in declared order], axis:x|y, page_id?:id}"},
        "metrics": list(METRICS), "direction": "all comparison metrics minimized",
        "ranking": "feasibility first; common known dimensions only; nondominated Pareto fronts, then metric-order lexicographic values and stable candidate ID",
        "short_final_line": "a rendered multi-line text object's last estimated advance is below 25% of its widest line; diagnostic heuristic, not linguistic widow/orphan detection",
        "occupancy": "union of actual rendered text line envelopes only; no filled-container reward, no glyph-ink or chart/image coverage claim",
        "scope": "finite geometry/readability preferences; no aesthetic percentage, semantic verdict or global design optimum"}


def _keys(value, allowed, where):
    if not isinstance(value, dict) or set(value)-set(allowed):
        raise TemplateInputError(f"{where}: object with supported fields {sorted(allowed)} required")


def _content_signature(author):
    # Bound before recursion or copying. Normal preflight performs full schema
    # validation afterward; this comparison never silently drops a leaf payload.
    if not isinstance(author, dict) or not isinstance(author.get("pages"), list) or not 1 <= len(author["pages"]) <= 16:
        raise TemplateInputError("candidate author requires 1..16 pages")
    pages = []
    for page in author["pages"]:
        if not isinstance(page, dict) or page.get("kind") != "layout" or not isinstance(page.get("layout"), dict):
            raise TemplateInputError("quality comparison currently requires persistent layout pages")
        leaves, connections, stack, count = [], [], [(page["layout"], 0)], 0
        while stack:
            node, depth = stack.pop()
            count += 1
            if not isinstance(node, dict) or depth > 12 or count > 512:
                raise TemplateInputError("candidate tree exceeds depth 12 / 512 nodes or contains an invalid node")
            children = node.get("children", [])
            if not isinstance(children, list):
                raise TemplateInputError("layout children must be an array")
            if node.get("type") == "leaf":
                if children:
                    raise TemplateInputError("leaf cannot have children")
                leaves.append({key: node.get(key) for key in ("id", "element", "source_ref", "content_ref", "relation_ref")})
            if "connect" in node:
                connections.append(node)
            stack.extend((child, depth+1) for child in reversed(children))
        # Explicit sequence connectors carry meaning even when generated from a
        # container. Compare their ordered leaf groups, independent of container
        # IDs or row/column geometry, so a candidate cannot remove a relationship.
        def leaf_ids(root):
            result, pending = [], [root]
            while pending:
                node = pending.pop()
                if node.get("type") == "leaf":
                    result.append(node.get("id"))
                pending.extend(reversed(node.get("children", [])))
            return result
        relations = [{"connect": node["connect"], "groups": [leaf_ids(child) for child in node.get("children", [])],
                      "relation_ref": node.get("relation_ref")} for node in connections]
        pages.append({"id": page.get("id"), "job": page.get("job"), "notes": page.get("notes"),
                      "leaves": leaves, "relations": relations})
    if not isinstance(author.get("brief", {}), dict):
        raise TemplateInputError("candidate brief must be an object")
    return fingerprint({"pages": pages, "facts": author.get("facts", {}), "sources": author.get("sources", []),
                        "brief": {key: author.get("brief", {}).get(key) for key in ("design_profile", "palette_id")}})


def _prepare(request):
    stack, count = [(request, 0)], 0
    while stack:
        value, depth = stack.pop()
        count += 1
        if depth > 64 or count > 250000:
            raise TemplateInputError("quality input exceeds depth 64 / 250000 JSON values")
        if isinstance(value, dict):
            stack.extend((child, depth+1) for child in value.values())
        elif isinstance(value, list):
            stack.extend((child, depth+1) for child in value)
    _keys(request, {"layout_quality_version", "candidates", "expectations"}, "quality request")
    if request.get("layout_quality_version") != VERSION:
        raise TemplateInputError('layout_quality_version must be "0.1"')
    candidates = request.get("candidates")
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 16:
        raise TemplateInputError("candidates capacity is 1..16")
    signatures, ids = [], []
    for candidate in candidates:
        _keys(candidate, {"id", "author"}, "candidate")
        identifier = candidate.get("id")
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            raise TemplateInputError("candidate IDs must be nonempty unique strings")
        ids.append(identifier)
        signatures.append(_content_signature(candidate.get("author")))
    if len(set(signatures)) != 1:
        raise TemplateInputError("candidates must preserve the same complete ordered content, facts, sources and typography")
    expectations = request.get("expectations", {})
    _keys(expectations, {"alignments", "spacing"}, "expectations")
    for kind, option, allowed, minimum in (("alignments", "edge", EDGES, 2), ("spacing", "axis", {"x", "y"}, 3)):
        values = expectations.get(kind, [])
        if not isinstance(values, list) or len(values) > 64:
            raise TemplateInputError(f"{kind}: at most 64 declared groups")
        for value in values:
            _keys(value, {"node_ids", option, "page_id"}, kind)
            nodes = value.get("node_ids")
            if (not isinstance(nodes, list) or not minimum <= len(nodes) <= 128 or
                    any(not isinstance(n, str) or not n for n in nodes) or len(set(nodes)) != len(nodes)):
                raise TemplateInputError(f"{kind}: {minimum}..128 unique node IDs required")
            if value.get(option) not in allowed or "page_id" in value and not isinstance(value["page_id"], str):
                raise TemplateInputError(f"{kind}: invalid {option}/page_id")
    return candidates, expectations, signatures[0]


def _metric(value=None, reason=None, evidence=None):
    return {"status": "known" if value is not None else "unknown", "value": round(value, 6) if value is not None else None,
            "reason": reason, "evidence": evidence or []}


def _declared_metric(pages, declarations, kind):
    if not declarations:
        return _metric(reason="No relationship declared; alignment/spacing intent is not inferred"), []
    records = []
    violations = []
    for declaration in declarations:
        boxes = []
        for identifier in declaration["node_ids"]:
            matches = [node for page in pages if declaration.get("page_id", page["page_id"]) == page["page_id"]
                       for node in page["measurement"]["flow"].get("nodes", []) if node["id"] == identifier]
            if len(matches) != 1:
                return _metric(reason=f"Declared node {identifier!r} missing or ambiguous; use page_id", evidence=records), violations
            boxes.append(matches[0]["frame"])
        if kind == "alignments":
            values = [EDGES[declaration["edge"]](box) for box in boxes]
        else:
            axis = 0 if declaration["axis"] == "x" else 1
            values = [right[axis]-left[axis]-left[axis+2] for left, right in zip(boxes, boxes[1:])]
            if min(values) < -1e-6:
                violations.append({"code": "declared_sequence_overlap_or_reversal", "declaration": declaration, "gaps_px": values})
        records.append({"declaration": declaration, "values_px": values, "spread_px": max(values)-min(values)})
    return _metric(sum(record["spread_px"] for record in records), evidence=records), violations


def _measure_metrics(measured, expectations):
    pages = measured["pages"]
    metrics = {}
    violations = []
    for kind, name in (("alignments", "alignment_spread_px"), ("spacing", "spacing_spread_px")):
        metrics[name], invalid = _declared_metric(pages, expectations.get(kind, []), kind)
        violations.extend(invalid)
    texts = [text for page in pages for text in page["measurement"]["layers"]["text"]]
    short = []
    for text in texts:
        widths = [line["estimated_advance_px"] for line in text["lines"]]
        if len(widths) > 1 and max(widths) > 0 and widths[-1]/max(widths) < .25:
            short.append({"text_id": text["id"], "line_advances_px": widths, "last_to_widest_ratio": widths[-1]/max(widths)})
    metrics["short_final_line_count"] = _metric(len(short), evidence=short)
    metrics["text_line_count"] = _metric(sum(text["line_count"] for text in texts), evidence=[
        {"text_id": t["id"], "line_count": t["line_count"]} for t in texts])
    leaves = [node for page in pages for node in page["measurement"]["flow"].get("nodes", [])
              if node["type"] == "leaf" and "measured_height" in node]
    metrics["text_leaf_excess_height_px"] = (_metric(sum(max(0, node["frame"][3]-node["minimum_height"]) for node in leaves),
        evidence=[{"node_id": n["id"], "allocated_height": n["frame"][3], "minimum_measured_height": n["minimum_height"]} for n in leaves])
        if leaves else _metric(reason="No individually measured ordinary text leaves; component/image frames are not treated as text slack"))
    occupancy = []
    for page in pages:
        measurement = page["measurement"]
        rectangles = [line["envelope"] for text in measurement["layers"]["text"] for line in text["lines"]]
        width, height = measurement["flow"]["available"]
        area = round(rectangle_union_area(rectangles), 6)
        occupancy.append({"page_id": page["page_id"], "text_envelope_union_px2": area, "canvas_px2": width*height,
            "text_envelope_fraction": round(area/(width*height), 9), "all_content_ink_area": None,
            "all_content_ink_status": "unknown", "scope": "rendered text envelopes, not glyph ink; surfaces excluded; graphics coverage not certified"})
        violations.extend({"code": "fully_occluded_text", "evidence": item} for item in measurement["layers"]["text_occlusion"]
                          if item["status"] == "fully_occluded_by_known_opaque_rectangles")
    return metrics, occupancy, violations


def _without_timings(value):
    if isinstance(value, dict):
        return {key: _without_timings(item) for key, item in value.items() if key != "timings_ms"}
    if isinstance(value, list):
        return [_without_timings(item) for item in value]
    return value


def rank_layout_candidates(request, *, template_root=DEFAULT_TEMPLATE, tokens=None, asset_root=None):
    """Return candidate measurements and stable Pareto/lex ranks; no files written."""
    report = {"layout_quality_version": VERSION, "valid": False, "contract": layout_quality_contract(), "candidates": [],
              "scope": "declared finite geometry preferences; not aesthetic or semantic certification"}
    try:
        candidates, expectations, content_hash = _prepare(request)
        report.update(request_sha256=fingerprint(request), content_sha256=content_hash, expectations=copy.deepcopy(expectations))
        for candidate in candidates:
            record = {"id": candidate["id"], "feasible": False}
            report["candidates"].append(record)
            try:
                measured = measure_document(candidate["author"], template_root=template_root, tokens=tokens,
                                            asset_root=asset_root, geometry_policy="computed")
                record["measurement"] = _without_timings(measured)
                if not measured["valid"]:
                    record["exclusion"] = "normal computed preflight failed"
                    continue
                metrics, occupancy, violations = _measure_metrics(measured, expectations)
                record.update(metrics=metrics, occupancy=occupancy, violations=violations, feasible=not violations)
                if violations:
                    record["exclusion"] = "declared sequence or proven text visibility constraint failed"
            except (ValueError, TypeError, KeyError, OSError) as exc:
                record.update(exclusion="measurement failed", error=str(exc))
        feasible = [record for record in report["candidates"] if record["feasible"]]
        dimensions = [name for name in METRICS if feasible and all(c["metrics"][name]["status"] == "known" for c in feasible)]
        report["comparison_dimensions"] = dimensions
        report["excluded_dimensions"] = {name: "not known for every feasible candidate; never substituted with zero"
                                         for name in METRICS if name not in dimensions}
        # PLE-M02-E: O(d C^2) lexicographic dominance DP Pareto ranking (100% identical layers to O(d C^3) peeling)
        vector = lambda item: tuple(item["metrics"][name]["value"] for name in dimensions)
        items_sorted = sorted(feasible, key=lambda item: (vector(item), item["id"]))
        vecs = [vector(item) for item in items_sorted]
        n_feas = len(items_sorted)
        layer_idx = [0] * n_feas
        for j in range(n_feas):
            vj = vecs[j]
            best = 0
            for i in range(j):
                vi = vecs[i]
                if all(a <= b for a, b in zip(vi, vj)) and any(a < b for a, b in zip(vi, vj)):
                    if layer_idx[i] + 1 > best:
                        best = layer_idx[i] + 1
            layer_idx[j] = best
        max_layer = max(layer_idx, default=-1)
        fronts, ordered = [], []
        for f_idx in range(max_layer + 1):
            front = [items_sorted[i] for i in range(n_feas) if layer_idx[i] == f_idx]
            # Already sorted by (vector(item), item["id"])
            for item in front:
                item.update(pareto_front=f_idx, rank=len(ordered) + 1, comparison_vector=list(vector(item)))
                ordered.append(item["id"])
            fronts.append([item["id"] for item in front])
        report.update(valid=bool(feasible), status="ranked" if feasible else "no_feasible_candidates",
                      pareto_fronts=fronts, ranking=ordered, selected=ordered[0] if ordered else None,
                      feasible_count=len(feasible), excluded_count=len(candidates)-len(feasible))
        return report
    except (ValueError, TypeError, KeyError, OSError) as exc:
        report.update(status="invalid_request", error=str(exc))
        raise LayoutQualityError(str(exc), report) from exc
