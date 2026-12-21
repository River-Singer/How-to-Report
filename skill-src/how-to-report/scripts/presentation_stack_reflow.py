"""Bounded redistribution of measured space between a diagram and a live FT chart.

The materialized stack carries the calculation inputs. Only lowering derives
the diagram's height budget. The renderer owns its marks and the usual page
preflight owns all geometry, text, editability and publication decisions.
"""
from __future__ import annotations

from fractions import Fraction
import math

from presentation_chart_context import FT_CHART_FLOOR_PX
from presentation_multi_visual import effective_quality_gates
from report_ppt import TemplateInputError, fingerprint


_CONTEXT = frozenset("""
    business_capability_map risk_heatmap workstream_roadmap service_blueprint
    tree_diagram org_chart decision_tree mind_map gantt_roadmap dimension_compare
    state_transition
""".split())
_ESTIMATED = {"fork_paths", "house_pillars"}
_SPLIT_CAPACITY = {"slot_capacity", "insufficient_space", "chart_label_capacity", "waterfall_capacity",
                   "tree_leaf_width", "field_too_long", "incomplete_copy"}
_SUPPORTED = _CONTEXT | _ESTIMATED | {"raci_matrix"}
_FIXED = {"focus_tag", "heading", "canvas_width", "canvas_height", "style_variant", "card_style",
          "orientation", "comparison_group_id", "series_consistency", "_joint_height", "joint_reflow"}
_MEASURES = {"total_height_px", "focal_width_px", "context_width_px", "diagram_shell_px"}
_SPACE_KEYS = ("grid", "scope", "model", "window_xywh", "shell", "unknown", "approximations", "limits")
_MODELS = ("geom3", "trained3", "trained10")


def _pair(items):
    from presentation_ui_blocks import automatic_chart_blocks, automatic_dimensions

    if (len(items) != 2 or any(not isinstance(b, dict) or _FIXED.intersection(b) or not automatic_dimensions(b)
                               for b in items)
            or {b.get("focus_role") for b in items} != {"focal", "context"}):
        return None
    for idx, diagram in enumerate(items):
        kind = str(diagram.get("block", "")).removeprefix("ui.")
        if kind not in _SUPPORTED or (diagram["focus_role"] == "focal") != (kind == "raci_matrix"):
            continue
        chart = items[1-idx]
        if chart.get("id") not in automatic_chart_blocks({"blocks": [chart]}):
            return None
        return idx, kind
    return None


def _height(budget):
    """Solve wf*hf / (wf*hf + wc*hc) = r with fixed hf+hc, then remove the shell."""
    r = Fraction(str(budget["min_focal_share"]))
    main = (1 - r) * Fraction(str(budget["focal_width_px"]))
    support = r * Fraction(str(budget["context_width_px"]))
    portion = support if budget["diagram_role"] == "focal" else main
    height = Fraction(str(budget["total_height_px"])) * portion / (main + support)
    net = height - Fraction(str(budget["diagram_shell_px"]))
    return math.ceil(net) if budget["diagram_role"] == "focal" else math.floor(net)


def replay_scope(page, index, tokens_sha256, asset_root=None):
    """Bind the measured surroundings, not the page's position in a deck.

    Changing a header, footer, sibling, pad or template can shrink a chart
    despite identical children. A note edit or combining independent pages
    does not affect their geometry. Fingerprint resolved values and asset
    bytes, without baking a machine-local directory into portable authors.
    """
    from presentation_preflight import _page_external_file_hashes

    frame = {k: page[k] for k in ("kind", "intent", "page_role", "background", "padding", "gap", "justify")
             if k in page}
    blocks = page["blocks"]
    siblings = [blocks[:index], blocks[index + 1:]]
    return fingerprint([frame, siblings, _page_external_file_hashes(siblings, asset_root)]), tokens_sha256


def _binding(node, budget, scope):
    return fingerprint([node["id"], node["items"], budget, scope])


def replay_height(node, slot_width, child_heights, scope):
    """Validate a materialized stack and derive one internal integer generator input."""
    message = "invalid or stale joint_reflow; repeat draft from the original auto_layout"
    try:
        marker = node["joint_reflow"]
        budget = marker["budget"]
        measured = budget["basis"] == "measured"
        pair = _pair(node["items"])
        keys = {"basis", "min_focal_share", "diagram_role"}
        # Standalone document validation has no theme tokens. Real measure
        # and build supply them and must match the values seen in draft.
        tokens = marker["tokens_sha256"]
        if (not pair or not scope or set(node) != {"id", "block", "items", "joint_reflow"} or node["block"] != "stack"
                or set(marker) != {"budget", "binding", "tokens_sha256"} or not isinstance(tokens, str)
                or len(tokens) != 64 or (scope[1] is not None and tokens != scope[1])
                or marker["binding"] != _binding(node, budget, (scope[0], tokens))
                or set(budget) != (keys | _MEASURES if measured else keys)
                or budget["basis"] not in {"measured", "slot_estimate"}
                or any(type(budget[k]) not in (int, float) or not math.isfinite(budget[k]) or budget[k] <= 0
                       for k in set(budget) - {"basis", "diagram_role"})
                or budget["min_focal_share"] >= 1 or budget["diagram_role"] != node["items"][pair[0]]["focus_role"]
                or not slot_width or not all(child_heights)):
            raise TemplateInputError(message)
        idx, kind = pair
        if measured:
            height = _height(budget)
        elif kind in _ESTIMATED:
            height = math.floor(min(child_heights[idx], sum(child_heights) * (1 - budget["min_focal_share"])))
        else:
            raise TemplateInputError(message)
        if not FT_CHART_FLOOR_PX <= height < sum(child_heights):
            raise TemplateInputError(message)
        return idx, height
    except (TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        raise TemplateInputError(message) from exc


def _budget(trial, diagram, kind, floor):
    result = dict(min_focal_share=floor, diagram_role=diagram["focus_role"])
    if (kind in _ESTIMATED and trial.get("code") == "slot_capacity"
            and trial.get("reason", "").endswith("container cannot contain its children")):
        return dict(result, basis="slot_estimate")
    if trial.get("code") != "focal_hierarchy_breach" or trial.get("additional_blockers"):
        return None
    metrics = trial["metrics"]
    gap = metrics.get("stack_height", {})
    if gap.get("status") != "measured" or gap["bottom"]["status"] != "measured":
        return None
    boxes, slots = metrics["inner_space"], metrics["slots"]
    focal, context = gap["focal_id"], gap["context_id"]
    if (set(boxes) != {focal, context} or gap["min_focal_share"] != floor
            or any(b.get("status") != "measured" or b.get("basis") != "child_to_wrapper_area"
                   for b in boxes.values())):
        return None
    total = slots[focal][3] + slots[context][3] + gap["bottom"]["slack_px"]
    shell = {bid: round(slots[bid][3] - box["wrapper_xywh"][3], 6) for bid, box in boxes.items()}
    budget = dict(result, basis="measured", total_height_px=round(total, 6),
                  focal_width_px=slots[focal][2], context_width_px=slots[context][2],
                  diagram_shell_px=shell[diagram["id"]])
    target = _height(budget)
    if min(shell.values()) <= 0 or min(target, total - target - sum(shell.values())) < FT_CHART_FLOOR_PX:
        return None
    return budget


def stack_refinements(variants, plan, group, scope):
    """After all ordinary trials fail, try one measured allocation.

    If an oversized diagram prevented measurement, two supported renderers
    may first expose a measurable row under a conservative slot estimate.
    """
    pair = _pair(group["items"])
    floor = (effective_quality_gates(group) or {}).get("min_focal_share")
    if not scope[1] or not pair or not floor or group.get("relation") in {None, "parallel_compare"}:
        return
    trials = plan["trials"]
    stack = [t for t in trials if t["candidate"].get("topology") == "stack"]
    if len(stack) != 1:
        return
    parent = stack[0]
    meta, draft, parsed, transforms, redundant = variants[parent["index"]]
    idx, kind = pair
    diagram = parsed["items"][idx]
    for _ in range(2):
        budget = _budget(parent, diagram, kind, floor)
        if budget is None:
            return
        if budget["basis"] == "slot_estimate":
            splits = [t for t in trials if t["candidate"].get("topology") == "split"]
            if not splits or any(issue.get("code") not in _SPLIT_CAPACITY
                                 for t in splits for issue in (t, *t.get("additional_blockers", ()))):
                return
        hint = dict(budget=budget, tokens_sha256=scope[1], binding=_binding(parsed, budget, scope))
        info = dict(kind="stack_reflow", from_indices=[parent["index"]], item_id=diagram["id"], **budget)
        choice = dict(meta, joint_reflow=budget["basis"])
        if budget["basis"] == "measured":
            info["target_height_px"] = _height(budget)
        yield (choice, dict(draft, joint_reflow=hint), dict(parsed, joint_reflow=hint), transforms, redundant), info
        parent = trials[-1]
        if (budget["basis"] == "measured" or parent.get("height_refinement") != info
                or parent.get("code") != "focal_hierarchy_breach"):
            return


def _compare_space(before, after, info):
    old, new = (m["page_space"] for m in (before, after))
    if (old["status"] != "measured" or new["status"] != "measured"
            or new["whitespace_ratio"] > old["whitespace_ratio"]):
        return "reflow could not preserve overall page occupancy"
    a, b = old["max_empty_rect"], new["max_empty_rect"]
    if a and b:
        # Both width and height are reported to four decimals. Compare the
        # smallest possible new rectangle with the largest possible old one.
        eps = .5e-4
        if max(0., b[2]-eps) * max(0., b[3]-eps) > (a[2]+eps) * (a[3]+eps):
            return "reflow enlarged the maximum empty page rectangle"
    old, new = (m["visual_space"] for m in (before, after))
    if (old.get("status") == new.get("status") == "estimated" and not old.get("unknown")
            and all(key in old and old[key] == new.get(key) for key in _SPACE_KEYS)
            and all("occupied_cells" in m.get(k, {}) for k in _MODELS for m in (old, new))):
        delta = {k: new[k]["occupied_cells"] - old[k]["occupied_cells"] for k in _MODELS}
        info["occupied_delta"] = delta
        if all(d < 0 for d in delta.values()):
            return "reflow reduced occupancy under every comparable fixed-window estimate"
    return None


def reflow_regression(trial, anchor, marks):
    """A new share cannot justify lost labels, smaller text or a less occupied page."""
    if not trial["valid"] or "metrics" not in anchor:
        return None
    after, before = trial["metrics"], anchor["metrics"]
    previous, current = marks.get(anchor["index"]), marks.get(trial["index"])
    if not previous or not current or any(len(v) > len(current.get(key, ())) for key, v in previous.items()):
        return "incomplete_copy", "visibility", "reflow lost previously visible text"
    # Match repeated labels at the largest unchanged sizes. Extra chart ticks
    # may be generated when more space becomes available.
    for key, sizes in previous.items():
        pairs = zip(sorted(sizes, reverse=True), sorted(current[key], reverse=True))
        if any(new + .001 < old for old, new in pairs):
            return "text_minimum", "readability", "reflow reduced a previously visible label's font size"
    for key in ("font_min_pt", "body_min_pt"):
        if before[key] is not None and (after[key] is None or after[key] + .001 < before[key]):
            return "text_minimum", "readability", "reflow reduced the minimum measured font size"
    if set(after["review_codes"]) - set(before["review_codes"]):
        return "reflow_warning", "readability", "reflow introduced a new review warning"
    space_issue = _compare_space(before, after, trial["height_refinement"])
    if space_issue:
        return "reflow_space", "capacity", space_issue
    return None
