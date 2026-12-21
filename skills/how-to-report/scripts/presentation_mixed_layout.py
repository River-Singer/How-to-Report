"""Bounded proposals after existing relation layouts have all failed."""
from __future__ import annotations

from fractions import Fraction
import math

from presentation_multi_visual import _build_nested, effective_quality_gates, proportional_columns
from presentation_ui_blocks import DIAGRAM_BLOCKS


def _share(row, index):
    weights = row["candidate"]["ratios"]
    return Fraction(weights[index], sum(weights))


def _same_shape(choice, trials):
    def key(c):
        ratios = c.get("ratios") or c.get("sub_ratios") or []
        return c["topology"], tuple(Fraction(x, sum(ratios)) for x in ratios)

    return any(key(t["candidate"]) == key(choice) for t in trials if not t["transforms"])


def _chart_diagnostic(trial, item):
    """The renderer reports the canonical asset ID even for a short author ID."""
    asset = item.get("asset")
    diag = trial.get("diagnostic", {})
    return (isinstance(asset, str) and trial.get("stage") == "render_validation"
            and diag.get("node_id") == item["id"] + "--inner"
            and diag.get("chart_asset") == "chart." + asset.removeprefix("chart."))


def _pair_boundary(group, rows, variants, gates, kinds, focal):
    """Bracket a measured hierarchy miss and a named context capacity failure."""
    floor = gates.get("min_focal_share")
    if not floor or len(rows) < 2:
        return
    bound = max(Fraction(str(floor)), Fraction(str(gates.get("min_item_share") or 0)))
    if gates.get("max_peer_share_ratio"):
        bound = max(bound, 1 / (1 + Fraction(str(gates["max_peer_share_ratio"]))))
    pos = 1 - focal
    item = group["items"][pos]
    ordered = sorted(rows, key=lambda t: _share(t, focal))
    for left, right in zip(ordered, ordered[1:]):
        low, high = _share(left, focal), _share(right, focal)
        if (not low < bound < high or left["code"] != "focal_hierarchy_breach"
                or left.get("additional_blockers") or right.get("additional_blockers")):
            continue
        m = left.get("metrics", {})
        if (not math.isclose(m.get("focal_share") or 0, float(low), abs_tol=1e-6)
                or not any(c["gate"] == "min_focal_share" and c["status"] == "rejected"
                           and c["item_ids"] == [group["items"][focal]["id"]]
                           for c in m.get("quality_checks", ()))):
            continue
        diag = right.get("diagnostic", {})
        if right["code"] not in {"tree_leaf_width", "insufficient_space", "chart_label_capacity", "waterfall_capacity"}:
            continue
        diagram = (right.get("stage") == "ui_block_expansion" and diag.get("node_id") == item["id"]
                   and diag.get("block") == kinds[pos] and kinds[pos] in DIAGRAM_BLOCKS)
        chart = kinds[pos] == "ft_chart" and _chart_diagnostic(right, item)
        if not (diagram or chart):
            continue
        parts = [1 - bound, 1 - bound]
        parts[focal] = bound
        _, draft, resolved, transforms, redundant = variants[left["index"]]
        choice = proportional_columns(group, draft, resolved, parts)
        if choice:
            yield (*choice, transforms, redundant), dict(
                kind="two_columns", step="hierarchy_boundary", item_id=item["id"],
                from_indices=[left["index"], right["index"]], lower=float(low), upper=float(high),
                min_focal_share=floor, target_focal_share=float(bound))
        return


def _cell_lines(node):
    detail = (node.get("component_intrinsic") or {}).get("metrics") or {}
    return [len(cell["measurement"]["lines"]) for cell in detail.get("cells", ())]


def verify_table_lines(proof, layout):
    """The actual solved grid can redistribute widths after a proposal."""
    by_id = {n["id"]: n for n in (layout or {}).get("nodes", ())}
    lines = _cell_lines(by_id.get(proof["table_node_id"], {}))
    proof["max_cell_lines"] = max(lines, default=None)
    if "heading_id" in proof:
        proof["heading_lines"] = by_id.get(proof["heading_id"], {}).get("line_count")
    multiline = set(proof.get("multiline_cells", ()))
    return (len(lines) == proof["source_cell_count"] and proof.get("heading_lines", 1) == 1
            and all(count == 1 or (count > 1 and i in multiline) for i, count in enumerate(lines)))


def _table_demand(table, source, paint, *, balance):
    """Preserve measured single lines even when balancing both visuals is impossible."""
    if not paint:
        return None
    m = source["metrics"]
    box = m["inner_space"][table["id"]]
    child = box["child_id"]
    report = paint["layout_report"]["nodes"]
    owned = [n for n in report if n["id"] == child or n.get("parent_id") == child]
    headings = [n for n in owned if "line_count" in n]
    if table.get("notes") and table.get("heading"):
        # A table and its notes sit inside the heading's body container.
        children = {n["id"] for n in owned if n["id"] != child}
        owned.extend(n for n in report if n.get("parent_id") in children)
    nodes = [n for n in owned if (n.get("component_intrinsic") or {}).get("component") == "table"]
    if len(nodes) != 1:
        return None
    lines = _cell_lines(nodes[0])
    expected = len(table["columns"]) * (len(table["rows"]) + 1) + int(bool(table.get("title")))
    if not lines or len(lines) != expected or min(lines) < 1:
        return None
    proof = dict(table_id=table["id"], table_node_id=nodes[0]["id"], source_cell_count=len(lines))
    if table.get("heading"):
        if len(headings) != 1 or not headings[0]["line_count"]:
            return None
        if headings[0]["line_count"] == 1:
            proof["heading_id"] = headings[0]["id"]
    if max(lines) > 1:
        proof["multiline_cells"] = [i for i, count in enumerate(lines) if count > 1]
        return proof
    if (not balance or table.get("notes") or table.get("focus_tag") or table.get("title")
            or not math.isclose(nodes[0]["frame"][2], box["child_xywh"][2], abs_tol=1e-6)):
        return proof
    detail = nodes[0]["component_intrinsic"]["metrics"]
    alloc = detail.get("column_allocation") or {}
    cols = alloc.get("columns")
    if (alloc.get("mode") != "content" or not cols or detail.get("gantt") or detail.get("title")
            or any(col["fixed"] or col["maximum"] is not None for col in cols)):
        return proof
    preferred = [max(c["minimum"], c["unwrapped_preferred"]) for c in cols]
    chrome = m["slots"][table["id"]][2] - box["child_xywh"][2]
    content = math.fsum(preferred)
    if table.get("heading"):
        # A separate heading shares this width but is not part of column
        # allocation. Reuse the actual style, runs, insets and font metrics.
        from presentation_layout import _Solver
        if "heading_id" not in proof:
            return proof
        heading = headings[0]
        element = next((el for el in paint["scene"]["elements"] if el["id"] == heading["id"]), None)
        if (not element or element.get("role") != "heading"
                or not math.isclose(heading["frame"][2], box["child_xywh"][2], abs_tol=1e-6)):
            return proof
        solver = _Solver(paint["facts"], paint["tokens"])
        intrinsic = solver.text({"id": heading["id"], "element": element}, heading["path"])
        content = max(content, intrinsic + 1)
        proof.update(heading_width_px=intrinsic, heading_reserve_px=1)
    width = math.ceil(chrome + content)
    if chrome < 0 or not 0 < width < m["slots"][table["id"]][2]:
        return proof
    return dict(proof, table_width_px=width, unwrapped_preferred=preferred, chrome_px=chrome)


def _widen_support(group, rows, items, gates, chart, table, focal, layout, chart_void_width):
    source = rows[-1]
    if chart == focal or (source.get("width_refinement") or {}).get("step") != "focal_minimum":
        return
    key = items[chart]["id"]
    proof = dict(item_id=key, from_indices=[source["index"]])
    floor = Fraction(str(gates["min_focal_share"]))
    measured = chart_void_width(source, items[chart], gates.get("max_unused_inner"))
    if measured:
        share, info = measured
        total = Fraction(str(info["total_slot_width_px"]))
        proof.update(step="support_measure", **info)
        # If both visuals have room to grow, reserve the table's measured
        # unwrapped width and balance the remaining slack proportionally.
        natural = _table_demand(items[table], source, layout, balance=share < floor) if table != focal else None
        if table != focal and not natural:
            return
        if natural and "table_width_px" in natural:
            free = 1 - natural["table_width_px"] / total
            wider = math.floor(total * free * share / (share + floor)) / total
            if wider > share and free - wider >= floor:
                yield free - wider, wider, dict(proof, step="table_intrinsic_balance", **natural)
        if natural:
            proof.update({k: natural[k] for k in ("table_node_id", "source_cell_count", "multiline_cells",
                                                  "heading_id") if k in natural})
        # Keep the focal track at least one logical pixel wider than the
        # growing support. This also preserves a wider table as a fallback.
        yield max(floor, share + 1 / total), share, proof
        return

    def chart_failure(t):
        return t["code"] == "insufficient_space" and _chart_diagnostic(t, items[chart])

    if chart_failure(source):
        anchor = max((t for t in rows if chart_failure(t)), key=lambda t: _share(t, chart))
        low, high = _share(anchor, chart), min(floor, 1 - floor)
        if low < high:
            if anchor is not source:
                proof["from_indices"].append(anchor["index"])
            yield floor, (low + high) / 2, dict(proof, step="support_closest_bound",
                                                lower=float(low), limit=float(high))


def _row(group, rows, variants, gates, chart, table, diagram, focal, layout, chart_void_width):
    source = rows[-1]
    _, draft, resolved, transforms, redundant = variants[source["index"]]
    items = resolved["items"]
    if focal is None:
        diag = source.get("diagnostic", {})
        item = items[diagram]
        if (source["code"] != "insufficient_space" or source.get("stage") != "ui_block_expansion"
                or diag.get("node_id") != item["id"] or diag.get("block") != item["block"].removeprefix("ui.")
                or len(set(source["candidate"]["ratios"])) != 1):
            return None
        # r/(1-r)*2 <= R and (1-r)/2 >= m bound the larger of three peers.
        ratio = Fraction(str(gates["max_peer_share_ratio"]))
        cap = min(1 - 2 * Fraction(str(gates["min_item_share"])), ratio / (ratio + 2))
        if cap <= Fraction(1, 3):
            return None
        share = (cap + Fraction(1, 3)) / 2
        parts = [(1 - share) / 2] * 3
        parts[diagram] = share
        row = proportional_columns(group, draft, resolved, parts)
        if row:
            yield (*row, transforms, redundant), dict(
                kind="three_columns", step="peer_midpoint",
                from_indices=[source["index"]], item_id=item["id"], limit=float(cap))
        return None

    for f, c, proof in _widen_support(group, rows, items, gates, chart, table, focal, layout, chart_void_width):
        rest = 1 - f - c
        if rest <= 0 or f <= max(c, rest):
            continue
        parts = [rest] * 3
        parts[focal], parts[chart] = f, c
        row = proportional_columns(group, draft, resolved, parts)
        if row:
            yield (*row, transforms, redundant), dict(kind="three_columns", **proof)


def _tree(group, source, last, chart, table, diagram, focal):
    """One order-preserving regrouping. Widths alone never prove area balance."""
    items = group["items"]
    # Verified slot failures retain the reason, but not stage or node_id.
    narrow = source["code"] == "slot_capacity" and source["reason"].startswith("canvas_width ")
    if focal == table and table != 1:
        # A support-chart correction may leave too little width for its
        # neighbouring labels. Stack those two instead of shrinking text.
        diag = last.get("diagnostic", {})
        if ((last.get("width_refinement") or {}).get("step") != "support_measure"
                or last.get("code") != "text_minimum" or diag.get("code") != "canvas_svg_text_too_small"
                or diag.get("node_id") != items[diagram]["id"] + "--inner" or _share(last, diagram) >= Fraction(1, 3)):
            return None
        step = "table_column"
        topology, widths = ("l_left", [1, 2]) if table == 2 else ("l_right", [2, 1])
    elif focal is None and narrow and chart != 1:
        step = "stack_peers"
        topology, widths = ("l_left", [2, 1]) if chart == 2 else ("l_right", [1, 2])
    elif focal == diagram and narrow and chart != 1:
        step = "wide_diagram"
        topology = "inverted_t" if chart == 2 else "t_layout"
        widths = [2, 1] if diagram < table else [1, 2]
    else:
        return None
    choice = dict(topology=topology, relation=group["relation"])
    if topology in {"inverted_t", "t_layout"}:
        choice.update(block="stack", sub_ratios=widths)
    else:
        choice.update(block="split", ratios=widths)
    refs = [source["index"]] if source is last else [source["index"], last["index"]]
    return choice, dict(kind="three_tree", step=step, from_indices=refs, item_id=items[diagram]["id"])


def mixed_refinements(group, variants, plan, row_layout, chart_void_width):
    """After existing probes: one pair boundary, or at most two triple retries."""
    trials = plan["trials"]
    if (plan["copy_floor"]["minimum_excess"] or not group.get("relation")
            or any(t["valid"] or t["layer"] != "capacity"
                   or any(b["layer"] != "capacity" for b in t.get("additional_blockers", ())) for t in trials)):
        return
    roles = [item.get("focus_role") for item in group["items"]]
    kinds = [item["block"].removeprefix("ui.") for item in group["items"]]
    gates = effective_quality_gates(group) or {}
    # Keep every intervening split so that two non-adjacent failures never
    # become a bracket just because another row had extra blockers.
    rows = sorted((t for t in trials if t["candidate"]["topology"] == "split" and not t["transforms"]),
                  key=lambda t: t["index"])
    if (not rows or (gates.get("min_item_share") or 0) > 1 / len(roles)
            or (gates.get("max_peer_share_ratio") or 1) < 1
            or any(t.get("adaptive_chart_height") or t.get("metrics", {}).get("adaptive_chart_height")
                   for t in rows)):
        return
    if group["relation"] == "parallel_compare":
        # The relation contract allows implicit peers. A null role, like an
        # omitted role or the equal sentinel, has no emphasis wrapper.
        if (len(roles) != 3 or any(role not in {None, "equal"} for role in roles)
                or not gates.get("min_item_share") or not gates.get("max_peer_share_ratio")
                or gates.get("min_focal_share")):
            return
        focal = None
    else:
        if (roles.count("focal") != 1 or roles.count("context") != len(roles) - 1
                or not gates.get("min_focal_share")):
            return
        focal = roles.index("focal")
        if len(roles) == 2:
            yield from _pair_boundary(group, rows, variants, gates, kinds, focal)
            return
    if (kinds.count("ft_chart") != 1 or kinds.count("evidence_table") != 1
            or rows[-1].get("additional_blockers")):
        return
    rows = [t for t in rows if not t.get("additional_blockers")]
    chart, table = kinds.index("ft_chart"), kinds.index("evidence_table")
    diagram = 3 - chart - table
    if kinds[diagram] not in DIAGRAM_BLOCKS:
        return
    source = rows[-1]
    last = source
    for variant, evidence in _row(group, rows, variants, gates, chart, table, diagram, focal,
                                  row_layout.get(source["index"]), chart_void_width):
        if _same_shape(variant[0], trials):
            continue
        fallback = last is not source
        if fallback:
            evidence["from_indices"] = [source["index"], last["index"]]
            evidence["fallback_after"] = last["code"]
        yield variant, evidence
        last = trials[-1]
        if (fallback or last["valid"] or last.get("additional_blockers")
                or last.get("width_refinement") != evidence or last["layer"] not in {"capacity", "readability"}):
            return
        if evidence["step"] != "table_intrinsic_balance":
            break
    tree = _tree(group, source, last, chart, table, diagram, focal)
    if tree and not _same_shape(tree[0], trials):
        choice, evidence = tree
        _, draft, resolved, transforms, redundant = variants[source["index"]]
        left, right = (_build_nested(node["id"], choice, node["items"]) for node in (draft, resolved))
        yield (choice, left, right, transforms, redundant), evidence
