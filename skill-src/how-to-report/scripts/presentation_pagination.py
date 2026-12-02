"""Measured interval feasibility and bounded ordered pagination by dynamic programming.

Semantic permission comes from explicit merge regions and protected boundaries.
The optimizer retains every indivisible input group and tries only registered
grid patterns. It proves an optimum only after its finite declared search is
complete; a budget-limited feasible path is never labelled optimal.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import sys

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint
from presentation_document import validate_document
from presentation_grid_planner import (GridPlanningError, _block_tree,
    _check_page, _node_ids, _variants, grid_pattern_catalog, plan_grid_document)

VERSION = "0.1"
ALGORITHM = "ordered-measured-interval-dp-v1"
MAX_GROUPS = 64
MAX_PAGE_GROUPS = 12
DEFAULT_BUDGET = {"max_interval_pattern_evaluations": 256, "max_layout_candidates": 512}
REQUEST_FIELDS = {"pagination_request_version", "project_id", "revision", "brief", "facts", "sources",
                  "title", "source", "job", "notes", "groups", "patterns", "bands", "constraints", "budget", "profile", "baseline_pages"}


class PaginationError(TemplateInputError):
    def __init__(self, message, report):
        self.report = copy.deepcopy(report)
        super().__init__(message)


def pagination_contract():
    return {"pagination_request_version": VERSION, "algorithm": ALGORITHM,
        "required": ["project_id", "title", "groups", "patterns", "constraints.merge_regions"],
        "groups": "1..64 ordered normal grid groups; each group and block is indivisible and retained",
        "merge_regions": "ordered arrays of consecutive group IDs, covering every group once; caller explicitly permits same-page sharing inside each region only",
        "keep_together": "optional arrays of consecutive IDs; no selected page boundary may split them",
        "break_before": "optional group IDs that require a page break before that group",
        "baseline_pages": "optional ordered group-ID arrays from the prior page boundaries; omitted baseline page count is unknown",
        "merge_reviews": "constraints.merge_reviews records contiguous group_ids, decision accept/pending/reject, basis topic/claim/narrative and a concrete reason; supersets inherit pending/rejection",
        "nonadjacent_reviews": "constraints.nonadjacent_reviews records review of nonconsecutive ordered groups; reordering requires a revised request",
        "compact_widths": "constraints.compact_widths may cap declared chart, image or component block widths (px) together as an alternate measured candidate; all content and typography remain",
        "must_keep": "optional declared ID subset; all input groups are retained regardless",
        "bands": "required for G10: explicit ordered band arrays covering all groups; page intervals use their intersections in the same order",
        "budget": copy.deepcopy(DEFAULT_BUDGET), "budget_unit": "interval-pattern calls and actual finite layout variants; final selected-author verification is separate",
        "objective": ["page count", "sum of required page heights", "sum of measured text lines", "stable interval/pattern/variant identity"],
        "search": "all legal continuous i..j intervals and declared grid patterns; O(n^2 K) interval-pattern choices plus real layout/render measurements",
        "scope": "optimum only within declared semantic regions, protected boundaries, supported patterns, typography and complete finite search; no global semantic or aesthetic claim",
        "examples": ["assets/design-system/examples/pagination-ordered.json", "assets/design-system/examples/pagination-composition.json", "assets/design-system/examples/pagination-resize.json"]}


def _keys(value, allowed, where):
    if not isinstance(value, dict):
        raise TemplateInputError(f"{where}: expected an object")
    extra = set(value) - allowed
    if extra:
        raise TemplateInputError(f"{where}: unsupported fields {sorted(extra)}")


def _id_list(value, positions, where, *, consecutive=False, nonempty=False):
    if not isinstance(value, list) or nonempty and not value:
        raise TemplateInputError(f"{where}: expected {'nonempty ' if nonempty else ''}group ID array")
    if any(not isinstance(identifier, str) or identifier not in positions for identifier in value):
        raise TemplateInputError(f"{where}: unknown group ID")
    if len(set(value)) != len(value):
        raise TemplateInputError(f"{where}: duplicate group ID")
    indices = [positions[identifier] for identifier in value]
    if consecutive and indices != list(range(indices[0], indices[0] + len(indices))):
        raise TemplateInputError(f"{where}: IDs must be consecutive in the original order")
    return indices


def _validate_reviews(constraints, positions):
    for field in ("merge_reviews", "nonadjacent_reviews"):
        reviews = constraints.get(field, [])
        if not isinstance(reviews, list) or len(reviews) > 256:
            raise TemplateInputError(f"{field} must contain at most 256 review records")
        for review in reviews:
            _keys(review, {"group_ids", "decision", "basis", "reason"}, field)
            indices = _id_list(review.get("group_ids"), positions, field, nonempty=True)
            contiguous = indices == list(range(indices[0], indices[-1] + 1))
            if len(indices) < 2 or indices != sorted(indices) or contiguous != (field == "merge_reviews"):
                raise TemplateInputError(f"{field}: supply at least two exact ordered IDs with the correct adjacency")
            if review.get("decision") not in ("accept", "pending", "reject") or review.get("basis") not in ("topic", "claim", "narrative"):
                raise TemplateInputError(f"{field}: invalid decision or basis")
            if not isinstance(review.get("reason"), str) or not review["reason"].strip():
                raise TemplateInputError(f"{field}: give the concrete review reason")


def _size_candidates(groups, caps):
    yield "original", groups
    if any(b["id"] in caps for g in groups for b in g["blocks"]):
        compact = copy.deepcopy(groups)
        for group in compact:
            for block in group["blocks"]:
                if block["id"] in caps:
                    cap = caps[block["id"]]
                    limits = cap if isinstance(cap, dict) else {"max_width": cap}
                    for key, value in limits.items():
                        combine = min if key == "max_width" else max
                        block[key] = combine(value, block.get(key, value))
                    if "aspect_ratio" in block and "min_height" in block:
                        block["min_width"] = max(block.get("min_width", 0), block["min_height"] * block["aspect_ratio"])
        yield "compact", compact


def _prepare(request):
    _keys(request, REQUEST_FIELDS, "pagination request")
    if request.get("pagination_request_version") != VERSION:
        raise TemplateInputError('pagination_request_version must be "0.1"')
    if "title" not in request:
        raise TemplateInputError("title is required and is preserved as the declared page heading")
    groups = request.get("groups")
    if not isinstance(groups, list) or not 1 <= len(groups) <= MAX_GROUPS:
        raise TemplateInputError(f"groups capacity is 1..{MAX_GROUPS}")
    patterns = request.get("patterns")
    if not isinstance(patterns, list) or not patterns or len(patterns) > 7:
        raise TemplateInputError("patterns requires 1..7 explicit registered grid IDs")
    for pattern in patterns:
        grid_pattern_catalog(pattern)
    if len(set(patterns)) != len(patterns):
        raise TemplateInputError("patterns must be unique")
    # Use the grid input contract before copying recursively. This also bounds
    # every nested body subtree before it can enter the interval enumeration.
    seen = set()
    for index, group in enumerate(groups):
        _check_page({"id": f"group-check-{index}", "title": request["title"], "patterns": ["grid.G01"], "groups": [group]})
        identifiers = [group["id"]]
        for block in group["blocks"]:
            identifiers.extend(_node_ids(_block_tree(block)))
        for identifier in identifiers:
            if identifier in seen:
                raise TemplateInputError(f"duplicate global group/block/nested ID: {identifier}")
            seen.add(identifier)
    ids = [group["id"] for group in groups]
    positions = {identifier: index for index, identifier in enumerate(ids)}
    constraints = request.get("constraints")
    _keys(constraints, {"merge_regions", "keep_together", "break_before", "must_keep", "merge_reviews", "nonadjacent_reviews", "compact_widths"}, "constraints")
    if "baseline_pages" in request:
        baseline = request["baseline_pages"]
        if not isinstance(baseline, list) or not baseline:
            raise TemplateInputError("baseline_pages must list the ordered source page group arrays")
        for part in baseline:
            _id_list(part, positions, "baseline_pages", consecutive=True, nonempty=True)
        if [gid for part in baseline for gid in part] != ids:
            raise TemplateInputError("baseline_pages must cover all groups in order")
    _validate_reviews(constraints, positions)
    caps = constraints.get("compact_widths", {})
    eligible = {b["id"] for g in groups for b in g["blocks"] if b.get("element", {}).get("type") in ("chart", "image", "component")}
    if not isinstance(caps, dict) or set(caps) - eligible:
        raise TemplateInputError("compact_widths requires valid chart/image/component block IDs")
    for bid, cap in caps.items():
        values = cap if isinstance(cap, dict) else {"max_width": cap}
        _keys(values, {"min_width", "max_width", "min_height"}, f"compact_widths.{bid}")
        if ("max_width" not in values or any(type(v) not in (float, int) or not 0 < v <= 100000 for v in values.values())
                or values.get("min_width", 0) > values["max_width"]):
            raise TemplateInputError(f"compact_widths.{bid}: require positive finite max_width and consistent optional minima")
    regions = constraints.get("merge_regions")
    if not isinstance(regions, list) or not regions:
        raise TemplateInputError("constraints.merge_regions must explicitly declare the ordered semantic merge regions")
    region_of = {}
    flattened = []
    for index, region in enumerate(regions):
        _id_list(region, positions, f"constraints.merge_regions[{index}]", consecutive=True, nonempty=True)
        flattened.extend(region)
        for identifier in region:
            region_of[identifier] = index
    if flattened != ids:
        raise TemplateInputError("merge_regions must cover every group exactly once in original order")
    forced = set(_id_list(constraints.get("break_before", []), positions, "constraints.break_before"))
    forced.discard(0)
    _id_list(constraints.get("must_keep", []), positions, "constraints.must_keep")
    together = constraints.get("keep_together", [])
    if not isinstance(together, list):
        raise TemplateInputError("constraints.keep_together: expected array of consecutive group ID arrays")
    protected = set()
    for index, group_ids in enumerate(together):
        indices = _id_list(group_ids, positions, f"constraints.keep_together[{index}]", consecutive=True, nonempty=True)
        if len({region_of[identifier] for identifier in group_ids}) > 1:
            raise TemplateInputError("keep_together conflicts with a declared semantic merge-region boundary")
        protected.update(range(indices[0] + 1, indices[-1] + 1))
    if protected & forced:
        raise TemplateInputError("keep_together conflicts with break_before at " + ", ".join(ids[i] for i in sorted(protected & forced)))
    bands = request.get("bands")
    if "grid.G10" in patterns and bands is None:
        raise TemplateInputError("grid.G10 pagination requires explicit bands; no band grouping is inferred")
    if bands is not None:
        if not isinstance(bands, list) or not bands:
            raise TemplateInputError("bands must be a nonempty array of consecutive group arrays")
        for index, band in enumerate(bands):
            _id_list(band, positions, f"bands[{index}]", consecutive=True, nonempty=True)
            if len(band) > 4:
                raise TemplateInputError("each declared band has at most 4 groups")
        if [identifier for band in bands for identifier in band] != ids:
            raise TemplateInputError("bands must cover every group once in original order")
    _keys(request.get("budget", {}), set(DEFAULT_BUDGET), "budget")
    budget = {**DEFAULT_BUDGET, **request.get("budget", {})}
    for key, value in budget.items():
        ceiling = 4096 if key == "max_interval_pattern_evaluations" else 16384
        if type(value) is not int or not 0 <= value <= ceiling:
            raise TemplateInputError(f"budget.{key}: integer from 0 to {ceiling} required")
    header = {"schema_version": "0.1", "project_id": request.get("project_id"), "revision": request.get("revision", 1),
              "brief": copy.deepcopy(request.get("brief", {})), "facts": copy.deepcopy(request.get("facts", {})),
              "sources": copy.deepcopy(request.get("sources", [])), "pages": []}
    validate_document(header)
    return copy.deepcopy(groups), ids, positions, region_of, forced, protected, copy.deepcopy(bands), budget, header


def _illegal_interval(start, end, ids, region_of, forced, protected):
    reasons = []
    if region_of[ids[start]] != region_of[ids[end-1]]:
        reasons.append({"code": "semantic_region_boundary", "reason": "caller did not authorize sharing a page across these regions"})
    if any(start < boundary < end for boundary in forced):
        reasons.append({"code": "forced_page_break", "reason": "interval crosses a declared break_before"})
    if start in protected or end in protected:
        reasons.append({"code": "keep_together", "reason": "interval boundary would split a protected consecutive group"})
    if end-start > MAX_PAGE_GROUPS:
        reasons.append({"code": "grid_group_capacity", "reason": f"registered grid page accepts at most {MAX_PAGE_GROUPS} indivisible groups"})
    return reasons


def _best_path(count, edges):
    # Required height is already rounded to 1e-6 by the grid planner. Integer
    # micro-pixels avoid platform-sensitive floating-point addition tie breaks.
    states = [None] * (count+1)
    states[0] = ((0, 0, 0, ()), [])
    for end in range(1, count+1):
        options = []
        for edge in edges:
            if edge["end"] != end or states[edge["start"]] is None:
                continue
            cost, path = states[edge["start"]]
            selected = edge["selected"]
            identity = (edge["group_ids"][0], edge["group_ids"][-1], selected["pattern"], selected["variant"])
            score = selected["score"]
            combined = (cost[0]+1, cost[1]+round(score[0]*1_000_000), cost[2]+score[1], cost[3]+(identity,))
            options.append((combined, path+[edge]))
        if options:
            states[end] = min(options, key=lambda item: item[0])
    return states[-1]


def paginate_document(request, *, template_root=DEFAULT_TEMPLATE, tokens=None, profile=None, asset_root=None, source_root=None):
    """Return a normal author and auditable search report, or PaginationError.

    ``optimal_within_declared_constraints`` is false on any skipped budget
    candidate, even when a complete feasible author was found and is returned.
    """
    report = {"pagination_request_version": VERSION, "algorithm": ALGORITHM, "status": "invalid_input", "valid": False,
        "optimal_within_declared_constraints": False, "intervals": [], "adjacent_merge_evidence": [],
        "objective": ["minimum page count", "sum required height", "sum measured grid text lines", "stable interval/pattern/variant identity"],
        "cost_scope": "finite capacity/compactness objective, not aesthetic quality or occupancy",
        "semantic_scope": "caller-declared merge regions, protected groups and page breaks; no semantic inference or reorder",
        "narrative_review": "required after page boundary changes; geometry does not establish communication quality"}
    try:
        groups, ids, positions, region_of, forced, protected, bands, budget, header = _prepare(request)
        # Source checkout support; installed packages already colocate helpers.
        shared = Path(__file__).resolve().parents[2] / "shared/scripts"
        if shared.is_dir() and str(shared) not in sys.path:
            sys.path.insert(0, str(shared))
        report.update(request_sha256=fingerprint(request), planner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            group_order=ids, constraints=copy.deepcopy(request["constraints"]), budget={**budget,
                "interval_pattern_evaluations": 0, "layout_candidates": 0, "skipped_interval_patterns": 0,
                "unit": "actual grid calls and their finite candidate layouts; final selected-author verification excluded"})
        patterns = sorted(request["patterns"])
        report["search_bounds"] = {"input_groups": len(groups), "continuous_intervals": len(groups)*(len(groups)+1)//2,
            "declared_patterns": len(patterns), "interval_pattern_upper_bound": len(groups)*(len(groups)+1)//2*len(patterns)*(2 if request["constraints"].get("compact_widths") else 1),
            "registered_page_group_limit": MAX_PAGE_GROUPS, "final_preflight_pages": 0}
        intervals, edges, candidate_authors, candidate_requests = {}, [], {}, {}
        # Short intervals first produce an auditable fallback before longer
        # consolidation attempts; this is enumeration order, not a greedy choice.
        for length in range(1, len(groups)+1):
            for start in range(len(groups)-length+1):
                end = start+length
                item = {"id": f"interval-{start+1:02d}-{end:02d}", "start": start, "end": end,
                    "group_ids": ids[start:end], "status": "ineligible", "candidates": []}
                report["intervals"].append(item)
                intervals[start, end] = item
                reasons = _illegal_interval(start, end, ids, region_of, forced, protected)
                if reasons:
                    item["diagnostics"] = reasons
                    continue
                reviews = [r for field in ("merge_reviews", "nonadjacent_reviews")
                           for r in request["constraints"].get(field, [])
                           if (r["group_ids"] == ids[start:end] if r["decision"] == "accept"
                               else all(start <= positions[gid] < end for gid in r["group_ids"]))]
                decisions = [r["decision"] for r in reviews]
                review_state = ("rejected" if "reject" in decisions else "pending" if "pending" in decisions
                                else "accepted_as_declared" if decisions else "no_review_record")
                item.update(status="fail", review_state=review_state, merge_reviews=copy.deepcopy(reviews))
                page_id = "page-" + fingerprint([ids[start], ids[end-1]])[:16]
                sizes = list(_size_candidates(groups[start:end], request["constraints"].get("compact_widths", {})))
                for pattern, size, interval_groups in ((p, k, gs) for p in patterns for k, gs in sizes):
                    suffix = "" if size == "original" else "/" + size
                    candidate = {"id": item["id"]+"/"+pattern+suffix, "pattern": pattern, "size_policy": size, "status": "ineligible"}
                    item["candidates"].append(candidate)
                    page = {"id": page_id, "title": copy.deepcopy(request["title"]), "patterns": [pattern], "groups": interval_groups}
                    for key in ("source", "job", "notes"):
                        if key in request:
                            page[key] = copy.deepcopy(request[key])
                    if pattern == "grid.G10":
                        members = set(ids[start:end])
                        selected_bands = [[identifier for identifier in band if identifier in members] for band in bands]
                        selected_bands = [band for band in selected_bands if band]
                        if not 2 <= len(selected_bands) <= 3:
                            candidate["diagnostic"] = {"code": "grid_band_contract", "reason": "G10 requires 2..3 explicitly declared bands in this interval"}
                            continue
                        page["bands"] = selected_bands
                    variants = _variants(pattern, page)
                    if not variants:
                        candidate["diagnostic"] = {"code": "grid_semantic_contract", "reason": grid_pattern_catalog(pattern)["capacity"]}
                        continue
                    counters = report["budget"]
                    if counters["interval_pattern_evaluations"] >= budget["max_interval_pattern_evaluations"] or counters["layout_candidates"] + len(variants) > budget["max_layout_candidates"]:
                        candidate.update(status="not_evaluated_budget", diagnostic={"code": "pagination_budget_exhausted",
                            "reason": "candidate left unmeasured; neither feasibility nor optimality is inferred", "layout_variants_needed": len(variants)})
                        counters["skipped_interval_patterns"] += 1
                        continue
                    counters["interval_pattern_evaluations"] += 1
                    counters["layout_candidates"] += len(variants)
                    trial = {"grid_request_version": VERSION, "project_id": header["project_id"], "revision": header["revision"],
                        "brief": header["brief"], "facts": header["facts"], "sources": header["sources"], "pages": [page]}
                    if "profile" in request:
                        trial["profile"] = request["profile"]
                    try:
                        author, grid_report = plan_grid_document(trial, template_root=template_root, tokens=tokens, profile=profile, asset_root=asset_root)
                    except GridPlanningError as exc:
                        candidate.update(status="fail", grid_report=copy.deepcopy(exc.report))
                        continue
                    selected = copy.deepcopy(grid_report["pages"][0]["selected"])
                    candidate.update(status="pass", selected=selected, grid_report=grid_report,
                        required_height=selected["score"][0], measured_line_count=selected["score"][1])
                    item["status"] = "pass"
                    edge = {"candidate_id": candidate["id"], "interval_id": item["id"], "start": start, "end": end,
                            "group_ids": ids[start:end], "selected": selected}
                    edge["size_policy"] = size
                    if review_state in ("rejected", "pending"):
                        candidate["selection_eligibility"] = review_state
                        continue
                    edges.append(edge)
                    candidate_authors[candidate["id"]] = author
                    candidate_requests[candidate["id"]] = copy.deepcopy(page)
                if item["status"] != "pass" and any(c["status"] == "not_evaluated_budget" for c in item["candidates"]):
                    item["status"] = "unknown_budget"
                item["physical_status"] = item["status"]
                if item["status"] == "pass" and review_state in ("rejected", "pending"):
                    item["status"] = "semantic_" + review_state
        pending = any(item["status"] == "semantic_pending" for item in report["intervals"])
        report["independent_review"] = "not_verified"
        report["nonadjacent_reviews"] = copy.deepcopy(request["constraints"].get("nonadjacent_reviews", []))
        report["baseline_pages"] = copy.deepcopy(request.get("baseline_pages"))
        report["before_page_count"] = len(request["baseline_pages"]) if "baseline_pages" in request else None
        complete_search = report["budget"]["skipped_interval_patterns"] == 0
        report["search_complete"] = complete_search
        report["baseline_scope"] = "page grouping supplied by caller; physical status records only actually tested intervals"
        report["baseline_measurements"] = [
            {"group_ids": part, "interval_id": item["id"], "physical_status": item.get("physical_status", "not_measured")}
            for part in request.get("baseline_pages", [])
            for item in [intervals[positions[part[0]], positions[part[-1]]+1]]]
        optimal = complete_search and not pending
        report["feasible_edges"] = copy.deepcopy(edges)
        result = _best_path(len(groups), edges)
        if result is None:
            report["status"] = "infeasible" if complete_search else "budget_exhausted_no_complete_path"
            if pending and complete_search:
                report["status"] = "awaiting_semantic_review"
            report["infeasibility_proven_within_declared_constraints"] = optimal
            raise PaginationError("No complete pagination path within the declared constraints" if complete_search else "Budget exhausted before a complete feasible path was found", report)
        cost, path = result
        author = copy.deepcopy(candidate_authors[path[0]["candidate_id"]])
        author["pages"] = [copy.deepcopy(candidate_authors[edge["candidate_id"]]["pages"][0]) for edge in path]
        author["brief"]["grid_usage"]["selections"] = {page["id"]: edge["selected"] for page, edge in zip(author["pages"], path)}
        selected_grid_request = {"grid_request_version": VERSION, "project_id": header["project_id"], "revision": header["revision"],
            "brief": copy.deepcopy(header["brief"]), "facts": copy.deepcopy(header["facts"]), "sources": copy.deepcopy(header["sources"]),
            "pages": [candidate_requests[edge["candidate_id"]] for edge in path]}
        selected_grid_request["profile"] = author["brief"]["design_profile"]["id"]
        author["brief"]["grid_usage"]["request_sha256"] = fingerprint(selected_grid_request)
        report["selected_grid_request"] = selected_grid_request
        author["brief"]["pagination_usage"] = {"contract": VERSION, "algorithm": ALGORITHM, "request_sha256": report["request_sha256"],
            "planner_sha256": report["planner_sha256"], "search_complete": complete_search, "replay_required": True,
            "optimal_within_declared_constraints": optimal,
            "pages": [{"page_id": page["id"], "group_ids": edge["group_ids"], "pattern": edge["selected"]["pattern"],
                       "variant": edge["selected"]["variant"]} for page, edge in zip(author["pages"], path)]}
        author["pagination_source"] = {"request": copy.deepcopy(request), "profile": author["brief"]["design_profile"]["id"]}
        validate_document(author)
        from presentation_preflight import preflight_document
        verified = preflight_document(author, template_root=template_root, tokens=tokens, asset_root=asset_root, source_root=source_root)
        report["final_preflight"] = {"valid": verified["valid"], "pages": [{key: copy.deepcopy(page[key]) for key in
            ("page_id", "valid", "error", "diagnostic") if key in page} for page in verified["pages"]]}
        if not verified["valid"]:
            report["status"] = "selected_author_failed_preflight"
            raise PaginationError("Selected author failed the ordinary full-document preflight", report)
        report.update(valid=True, status="optimal_within_declared_constraints" if optimal else
                      "feasible_pending_review" if complete_search else "budget_exhausted_feasible",
            optimal_within_declared_constraints=optimal, selected_path=copy.deepcopy(path),
            page_count=cost[0], objective_cost={"page_count": cost[0], "total_required_height": cost[1]/1_000_000,
                "measured_text_lines": cost[2], "stable_tie_break": [list(item) for item in cost[3]]},
            content_preservation={"input_group_order": ids, "output_group_order": [identifier for edge in path for identifier in edge["group_ids"]],
                "all_groups_retained_once": True, "blocks_split": False, "fonts_reduced": False, "paragraph_settings_modified": False,
                "size_policy_by_page": [{"group_ids": edge["group_ids"], "policy": edge["size_policy"]} for edge in path],
                "facts_exact": author["facts"] == request.get("facts", {}), "sources_exact": author["sources"] == request.get("sources", [])})
        report["search_bounds"] = {"input_groups": len(groups), "continuous_intervals": len(report["intervals"]),
            "declared_patterns": len(patterns), "interval_pattern_upper_bound": len(groups)*(len(groups)+1)//2*len(patterns)*(2 if request["constraints"].get("compact_widths") else 1),
            "registered_page_group_limit": MAX_PAGE_GROUPS, "final_preflight_pages": len(author["pages"])}
        for left, right in zip(path, path[1:]):
            union = intervals[left["start"], right["end"]]
            if union["status"] == "pass":
                reason = "feasible_merge_exists_in_evaluated_graph"
            elif union["status"] in ("semantic_rejected", "semantic_pending"):
                reason = "physically_feasible_but_" + union["status"]
            elif union["status"] == "ineligible":
                reason = "declared_boundary_or_capacity"
            elif union["status"] == "unknown_budget":
                reason = "unknown_budget_not_a_no_merge_proof"
            else:
                reason = "all_declared_patterns_failed_or_were_semantically_ineligible"
            report["adjacent_merge_evidence"].append({"left_interval": left["interval_id"], "right_interval": right["interval_id"],
                "combined_interval": union["id"], "status": union["status"], "reason": reason,
                "merge_reviews": copy.deepcopy(union.get("merge_reviews", [])),
                "diagnostics": copy.deepcopy(union.get("diagnostics", [])), "candidate_ids": [c["id"] for c in union["candidates"]],
                "cannot_merge_proven": union["status"] in {"ineligible", "fail"}})
        return author, report
    except PaginationError:
        raise
    except (ValueError, TypeError, KeyError, OSError) as exc:
        report["error"] = str(exc)
        raise PaginationError(str(exc), report) from exc


def prepare_build_input(data, *, template_root, tokens, asset_root, source_root, geometry_policy):
    """Recompute under the build's own template, sources, assets and font profile."""
    direct = isinstance(data, dict) and "pagination_request_version" in data
    if direct:
        if geometry_policy != "computed":
            raise TemplateInputError("pagination request build requires geometry_policy=computed")
        author, report = paginate_document(data, template_root=template_root, tokens=tokens, asset_root=asset_root,
                                           source_root=source_root)
        return author, report, "request_planned_at_build"
    if not isinstance(data, dict):
        return data, None, "fixed_pages"
    source = data.get("pagination_source")
    usage = data.get("brief", {}).get("pagination_usage") if isinstance(data.get("brief"), dict) else None
    if "pagination_source" not in data:
        if isinstance(usage, dict) and "replay_required" in usage:
            raise TemplateInputError("saved pagination source is missing; build the current pagination request")
        return data, None, "historical_selection_without_replay" if usage is not None else "fixed_pages"
    validate_document(data)
    if (geometry_policy != "computed" or not isinstance(source, dict) or set(source) != {"request", "profile"}
            or not isinstance(source["request"], dict) or not isinstance(usage, dict)
            or fingerprint(source["request"]) != usage.get("request_sha256")):
        raise TemplateInputError("saved pagination request or build policy no longer matches its selection; "
                                 "build the current pagination request with computed geometry")
    author, report = paginate_document(source["request"], template_root=template_root, tokens=tokens,
                                       profile=source["profile"], asset_root=asset_root, source_root=source_root)
    comparison = copy.deepcopy(data)
    for page in comparison["pages"]:
        page.pop("registration", None)  # verified separately by the ordinary build
    if comparison != author:
        raise TemplateInputError("replayed pagination selection differs from saved author; "
                                 "apply edits to the current pagination request and build it again")
    return data, report, "saved_selection_replayed_at_build"


def review_built_pages(author, planning, mode, page_receipts, diagnostics):
    """Describe only geometries the current compiler actually rendered."""
    pages = []
    for receipt, diagnostic in zip(page_receipts, diagnostics):
        occupancy = diagnostic.get("occupancy", {})
        pages.append({"id": receipt["id"], "svg_sha256": receipt["svg_sha256"],
                      "layout_report_sha256": receipt.get("layout", {}).get("report_sha256"),
                      "object_count": len(receipt["objects"]), "job": diagnostic.get("job"),
                      "body_region": occupancy.get("region"), "region_source": occupancy.get("region_source"),
                      "estimated_blank_fraction": occupancy.get("estimated_blank_fraction"),
                      "warning_codes": [w.get("code") for w in diagnostic["warnings"]],
                      "visual_complexity_ref": (f"content-diagnostics.json#/pages/{len(pages)}/visual_complexity_profile"
                                                if "visual_complexity_profile" in diagnostic else None)})
    result = {"review_version": VERSION, "input_mode": mode, "author_sha256": fingerprint(author),
              "actual_page_count": len(pages), "pages": pages, "independent_review": "not_verified",
              "nonadjacent_search": "not_performed; revise ordered groups and their merge regions to measure a regrouping",
              "scope": "reported page regions are rendered observations; geometry cannot establish that two claims belong together"}
    if planning is None:
        status = "historical_selection_without_replay" if mode == "historical_selection_without_replay" else (
            "declared_boundaries_needed" if len(pages) > 1 else "one_page")
        result.update(status=status, before_page_count=len(pages),
                      search_performed=False, semantic_review="not_performed",
                      adjacent_pairs=[{"left": a["id"], "right": b["id"], "status": "awaiting_group_and_semantic_boundaries"}
                                      for a, b in zip(pages, pages[1:])])
        return result
    result.update(status=planning["status"], search_performed=True, before_page_count=planning["before_page_count"],
                  selected_page_count=planning["page_count"], semantic_review="caller_declarations_only",
                  adjacent_pairs=planning["adjacent_merge_evidence"], search=planning)
    return result
