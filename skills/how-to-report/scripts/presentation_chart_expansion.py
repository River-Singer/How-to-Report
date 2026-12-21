"""Bounded height improvements for a feasible split or final two-item stack.

The original decision stays available. Only the ordinary chart renderer may
redistribute its marks. No SVG, scene or user-supplied geometry is rewritten.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
import math
from xml.etree import ElementTree as ET

from presentation_layout import TOLERANCE
from presentation_ui_blocks import automatic_chart_blocks, automatic_dimensions
from report_ppt import fingerprint


# Ordinal bands, histograms and discrete cells. Curves, map projections, slope
# encodings, and unknown renderers have no such invariance contract.
_ASSETS = frozenset("""
    bar ordered-bar paired-bar column ordered-column paired-column
    diverging-stacked-bar stacked-column-bar proportional-stacked-bar bullet
    population-pyramid histogram lollipop calendar-heatmap xy-heatmap spine
    marimekko gridplot
""".split())
_MODELS = ("geom3", "trained3", "trained10")
_LINE = 9 / .75  # One minimum annotation em in logical px.
_POSITION = {"y", "cy", "y1", "y2", "height", "data-pptx-frame", "data-pptx-bounds", "d", "points"}
_TILE = "equalised-cartogram"


def _simple_tiles(chart):
    # A label must identify a single region in both renders. Additional
    # layers, options and annotations are outside this comparison.
    data = chart.get("data")
    if (not isinstance(data, dict) or set(data) != {"coordinates", "regions"}
            or data["coordinates"] not in {"planar", "lonlat"} or chart.get("options")
            or chart.get("heading") or chart.get("focus_tag")):
        return False
    regions = data["regions"]
    if not isinstance(regions, list) or not 2 <= len(regions) <= 30:
        return False
    if any(not isinstance(r, dict) or set(r) != {"id", "label", "value", "boundary"} for r in regions):
        return False
    labels = [r["label"] for r in regions]
    return (all(isinstance(label, str) and label.strip() for label in labels)
            and len(set(labels)) == len(regions))


def _targets(page, items):
    if any(o.get("comparison_group_id") or o.get("series_consistency") for o in (page, *items)):
        return set()
    automatic = automatic_chart_blocks({"blocks": items})
    charts = [c for c in items if str(c.get("block", "")).removeprefix("ui.") == "ft_chart"]
    if (len(items) == 2 and len(charts) == 1 and charts[0]["id"] in automatic
            and charts[0]["asset"].removeprefix("chart.") == _TILE and _simple_tiles(charts[0])):
        return {charts[0]["id"]}
    return {c["id"] for c in items if c["id"] in automatic
            and c["asset"].removeprefix("chart.") in _ASSETS and isinstance(c.get("data"), dict)
            and not any(r.get("kind") == "linear_trend" for r in c["data"].get("reference_lines", []))
            and not any(a.get("type") == "cagr" for a in c["data"].get("annotations", []))}


def _marks(group):
    """Measure only filled FT marks inside this chart, excluding slot surfaces."""
    extents = []
    for obj in group:
        tag = obj.tag.rsplit("}", 1)[-1]
        if (tag not in {"rect", "circle"} or obj.get("fill") in (None, "none", "transparent")
                or min(float(obj.get(k, 1)) for k in ("opacity", "fill-opacity")) <= 0):
            continue
        if tag == "rect":
            y, w, h = (float(obj.get(k)) for k in ("y", "width", "height"))
        else:
            r = float(obj.get("r"))
            y, w, h = float(obj.get("cy")) - r, r * 2, r * 2
        if w > 0 and h > 0:
            extents.append((y, y + h, w, h))
    if not extents:
        return 0., []
    return max(e[1] for e in extents) - min(e[0] for e in extents), [e[2:] for e in extents]


def _tile_grid(node, chart):
    """Recover a labeled square lattice, allowing only translation and a common pitch change."""
    if (not _simple_tiles(chart) or len(node) != 2 * len(chart["data"]["regions"])
            or set(node.attrib) - {"id", "data-pptx-bounds", "data-pptx-shape-name"}):
        return None
    left, top, width, height = chart["frame"]
    tiles = []
    epsilon = 1e-6
    for box, label in zip(node[::2], node[1::2]):
        if (not box.tag.endswith("}rect") or not label.tag.endswith("}text") or len(box) or len(label)
                or set(box.attrib) != {"x", "y", "width", "height", "fill"}
                or set(label.attrib) != {"x", "y", "text-anchor", "font-size", "font-family", "fill"}
                or label.get("text-anchor") != "middle" or not label.text
                or any(mark.get("fill") in ("", "none", "transparent") for mark in (box, label))):
            return None
        try:
            x, y, w, h = (float(box.attrib[k]) for k in ("x", "y", "width", "height"))
            dx, dy = float(label.attrib["x"]) - x, float(label.attrib["y"]) - y
        except (TypeError, ValueError):
            return None
        if (not all(map(math.isfinite, (x, y, w, h, dx, dy))) or abs(w-h) > epsilon
                or abs(dx-dy) > epsilon or not 0 < dx < w < 2*dx
                or x < left-epsilon or x+w > left+width+epsilon
                or y < top-epsilon or y+h > top+height+epsilon):
            return None
        tiles.append((x, y, w, 2*dx, label.text, box.get("fill"), label.get("fill")))
    if {t[4] for t in tiles} != {r["label"] for r in chart["data"]["regions"]}:
        return None
    x0, y0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
    side, pitch = tiles[0][2:4]
    cells = []
    for x, y, w, step, text, fill, ink in tiles:
        col, row = round((x-x0)/pitch), round((y-y0)/pitch)
        if (abs(w-side) > epsilon or abs(step-pitch) > epsilon
                or abs(x-x0-col*pitch) > epsilon or abs(y-y0-row*pitch) > epsilon):
            return None
        cells.append((col, row, text, fill, ink))
    if len({c[:2] for c in cells}) != len(cells):
        return None
    return dict(count=len(tiles), side_px=round(side, 6), pitch_px=round(pitch, 6),
                grid_sha256=fingerprint([cells, round(pitch-side, 6)]))


def _snapshot(paint, group, targets):
    children = defaultdict(list)
    frames = {}
    for node in paint["layout"]["nodes"]:
        children[node.get("parent_id")].append(node)
        frames[node["id"]] = node["frame"]
    svg = ET.fromstring(paint["svg"])
    charts = {c["id"]: c for c in paint["scene"]["elements"] if c["type"] == "chart"}
    inner, plots, cells = {}, {}, set()
    for item in group["items"]:
        bid = item["id"]
        wrapper, = (c for c in children[bid] if c["type"] == "column")
        content, = children[wrapper["id"]]
        inner[bid] = content["frame"]
        if bid not in targets:
            continue
        # Headings and tags consume measured room. A sibling may have a
        # prefix of this ID, so do not infer ownership from SVG names.
        leaves = children[content["id"]] if item.get("heading") else [content]
        leaf, = (n for n in leaves if n["type"] == "leaf" and n["id"] in charts)
        chart = charts[leaf["id"]]
        if (chart["asset"].removeprefix("chart.") != item["asset"].removeprefix("chart.")
                or chart["frame"] != leaf["frame"]):
            raise ValueError("unexpected chart binding")
        node, = (n for n in svg.iter() if n.get("id") == leaf["id"])
        if chart["asset"].removeprefix("chart.") == "gridplot":
            cells.update(n for n in node if n.tag.endswith("}rect"))
        span, sizes = _marks(node)
        plots[bid] = dict(frame=leaf["frame"], span=span, sizes=sizes,
                          gap=max(0., wrapper["frame"][3] - content["frame"][3]))
        if chart["asset"].removeprefix("chart.") == _TILE:
            plots[bid]["tiles"] = _tile_grid(node, chart)
            if plots[bid]["tiles"]:
                # Only the separately verified lattice permits x movement.
                cells.update(node)
    # Keep the exact ordered text (including tspans), sizes, inherited styles,
    # transforms, IDs, paints and element types. All chart data including
    # unlabeled series, domains, units and options must also be identical.
    tree = [(n.tag, n.text, n.tail, {k: v for k, v in n.items() if k not in _POSITION
             and not (n in cells and k in {"x", "width"})}) for n in svg.iter()]
    payload = [{k: v for k, v in c.items() if k != "frame"} for c in charts.values()]
    canvases = [(c["node_id"], c["sha256"], c["scale"], c["editability"]) for c in paint["canvases"]]
    warnings = Counter((w["code"], w["severity"], tuple(w["object_ids"])) for w in paint["warnings"])
    grids = {bid: p["tiles"]["grid_sha256"] for bid, p in plots.items() if p.get("tiles")}
    stack = group["block"] == "stack"
    if stack:
        # Bind the diagram source and actual editable group to the measured
        # sibling. Its digest and scale are part of the existing signature.
        peer, = (k for k in inner if k not in plots)
        canvas, = paint["canvases"]
        art, = (c for c in paint["scene"]["elements"] if c["type"] == "canvas_svg")
        if (not canvas["sha256"] or canvas["node_id"] != art["id"] or canvas["editability"] != "native_shapes"
                or not art["metadata"].get("_htr_generated_diagram") or art["metadata"]["ui_block_instance_id"] != peer
                or art["frame"] != inner[peer] or canvas["slot_frame"] != [round(v, 1) for v in inner[peer]]):
            raise ValueError("unverified stack diagram")
        # The generic signature ignores vertical coordinates to allow chart
        # growth. Outside this stack, even the header's baselines stay fixed.
        fixed = set()
        for n in paint["layout"]["nodes"]:
            if n["id"] == group["id"]:
                break
            fixed.add(n["id"])
        payload.append({"header": [ET.tostring(n, encoding="unicode") for n in svg
                                   if n.get("data-pptx-shape-name") in fixed]})
    return dict(frames=frames, inner=inner, plots=plots, stack=stack, signature=fingerprint([tree, payload, canvases, grids]),
                warnings=warnings, layout=paint["layout"])


def _end_budget(page, i, before, metrics, reserve):
    """Bound the last group by both the page's minimum height and its actual bottom edge."""
    blocks = page["blocks"]
    if (not i or i != len(blocks)-1 or len(before["plots"]) != 1
            or blocks[0]["block"].removeprefix("ui.") != "slide_header"
            or any(b["block"].removeprefix("ui.") == "source_footer" for b in blocks)
            or page.get("justify") not in (None, "start") or metrics.get("page_space", {}).get("status") != "measured"):
        return None
    try:
        layout = before["layout"]
        nodes = {n["id"]: n for n in layout["nodes"]}
        root, = (n for n in nodes.values() if n["parent_id"] is None)
        direct = [n["id"] for n in nodes.values() if n["parent_id"] == root["id"]]
        grid = nodes[blocks[i]["id"]]
        slots = metrics["slots"]
        stack = before.get("stack", False)
        axis = 0 if stack else 1  # shared x/width, or shared y/height
        if (len(nodes) != len(layout["nodes"]) or root["type"] != "column"
                or grid["type"] != ("column" if stack else "grid")
                or root["frame"] != layout["bounds"] or grid["outer_frame"] != grid["frame"]
                or direct != [b["id"] for b in blocks] or any(grid["effective_padding"])
                or len(slots) != 2 or any(nodes[k]["parent_id"] != grid["id"] or nodes[k]["frame"] != f
                                          or f[axis::2] != grid["frame"][axis::2] for k, f in slots.items())):
            return None
        _, top, _, height = root["frame"]
        _, y, _, h = grid["frame"]
        bottom = root["effective_padding"][3]
        available = metrics["available_height_px"]
        remaining = available - h
        epsilon = 3e-6  # Page height, assigned frame and minimum are independently rounded.
        if (not all(map(math.isfinite, (top, height, y, h, bottom, available, root["minimum_height"],
                                        metrics["tail"], metrics["page_space"]["whitespace_ratio"])))
                or not 0 <= bottom <= remaining + epsilon or not 0 < h <= available
                or abs(remaining / available - metrics["tail"]) > 1e-6
                or abs(y + available - top - height) > epsilon
                or abs(remaining - bottom - (height - root["minimum_height"])) > epsilon):
            return None
        # Keep at least the normal 28px bottom margin and an annotation em.
        reserve = max(reserve, 28 + _LINE, bottom + _LINE if stack else bottom)
        if remaining + epsilon < reserve:
            return None
        spare = max(0., remaining - reserve)
        chart, = before["plots"]
        peer, = (k for k in slots if k != chart)
        box, other = (metrics["inner_space"][k] for k in (chart, peer))
        if any(b["status"] != "measured" or b["basis"] != "child_to_wrapper_area" for b in (box, other)):
            return None
        a, b = box["wrapper_xywh"], box["child_xywh"]
        peer_h = other["wrapper_xywh"][3]
        if (b != before["plots"][chart]["frame"] or a[2] != b[2]
                or not 0 < b[3] <= a[3] < available or not 0 < peer_h < available):
            return None
        if stack:
            # The measured column already includes the inter-item gap. The
            # companion keeps its natural size and can move only as a unit.
            first, second = (slots[item["id"]] for item in blocks[i]["items"])
            if (a != b or b != before["inner"][chart] or other["child_xywh"] != before["inner"][peer]
                    or first[1] != y or first[1] + first[3] > second[1]
                    or abs(second[1] + second[3] - y - h) > epsilon):
                return None
            return dict(chart_id=chart, reserve_px=reserve, spare_px=spare, growth_limit_px=spare,
                        available_height_px=available, peer_height_px=peer_h, topology="stack")
        # Filling the chart's own gap removes loss u. Growing the row by d
        # adds at most d/peer_h to its sibling's void and removes d/available
        # from the page tail. This tangent bound only proposes a measurement.
        unused = (a[3] - b[3]) / a[3]
        limit = min(spare, unused / (1/peer_h - 1/available))
        return dict(chart_id=chart, reserve_px=reserve, spare_px=spare, peer_height_px=peer_h,
                    available_height_px=available, unused_fraction=unused, growth_limit_px=limit)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _proposals(page, i, before, metrics, note):
    blocks, frames = page["blocks"], before["frames"]
    grid = frames[blocks[i]["id"]]
    previous = frames[blocks[i - 1]["id"]] if i else grid
    reserve = max(2 * _LINE, grid[1] - previous[1] - previous[3])
    pinned = i == len(blocks) - 2 and blocks[-1]["block"].removeprefix("ui.") == "source_footer"
    slack = max(0., metrics["available_height_px"] - grid[3] - reserve) if pinned else 0.
    fractions = (0., .5, 1.)
    end = _end_budget(page, i, before, metrics, reserve)
    if before.get("stack") and not end:
        return
    if end:
        note["terminal_budget"] = end
        slack, reserve = end["spare_px"], end["reserve_px"]
        if before.get("stack"):
            fractions = (1.,)
        else:
            fractions = (0., end["growth_limit_px"] / slack) if slack else (0.,)
    note.update(spare_px=round(slack, 6), reserve_px=round(reserve, 6), charts={
        bid: dict(width_px=p["frame"][2], height_px=p["frame"][3], inner_spare_px=round(p["gap"], 6))
        for bid, p in before["plots"].items()})
    seen = set()
    for fraction in fractions:
        if end and fraction and any(a["outcome"] == "improved" for a in note.get("attempts", [])):
            # Once an aligned winner removes u, there is no further positive
            # allowance. Never replace that winner using the weaker baseline.
            end["skipped"] = "preserve_aligned_winner"
            return
        ratios = {}
        for bid, plot in before["plots"].items():
            w, h = plot["frame"][2:]
            target = min(.75 * w, h + plot["gap"] + fraction * slack) - TOLERANCE
            if target >= h + _LINE and plot["span"] > 0:
                ratios[bid] = round(w / target, 8)
        key = tuple(ratios.items())
        if ratios and key not in seen:
            seen.add(key)
            yield dict(tail_fraction=fraction, aspect_ratios=ratios)


def _losses(m):
    slots = list(m["slots"].values())
    area = (max(x+w for x, y, w, h in slots) - min(s[0] for s in slots)) * m["available_height_px"]
    waste = [m["tail"], *(s[2]*s[3]*u/area for s, u in zip(slots, m["unused_inner"], strict=True))]
    return (*m["loss"][:2], m["tail"], max(waste), sum(waste))


def _stack_grew(old, new, before, after):
    """Only the chart may grow. Its successor, if any, translates by that exact height."""
    chart, = before["plots"]
    if (new.get("adaptive_chart_height") or new["focal_share"] <= old["focal_share"]
            or new["item_shares"][chart] != new["focal_share"] or old["item_shares"][chart] != old["focal_share"]):
        return False
    gain = new["slots"][chart][3] - old["slots"][chart][3]
    if gain < _LINE - TOLERANCE:
        return False

    def moved(first, last, dy, dh):
        return (first[::2] == last[::2] and abs(last[1]-first[1]-dy) <= 3e-6
                and abs(last[3]-first[3]-dh) <= 3e-6)

    def order(snapshot):
        return [(n["id"], n["parent_id"], n["type"]) for n in snapshot["layout"]["nodes"]]

    nodes = order(before)
    if nodes != order(after):
        return False
    container = next(parent for key, parent, _ in nodes if key == chart)
    motion = {container: (0., gain)}
    for bid, slot in old["slots"].items():
        dy = gain if slot[1] > old["slots"][chart][1] else 0.
        dh = gain if bid == chart else 0.
        motion[bid] = (dy, dh)
        for first, last in ((slot, new["slots"][bid]), (before["inner"][bid], after["inner"][bid])):
            if not moved(first, last, dy, dh):
                return False
    # Layout records are emitted parent first. Wrappers follow their owner,
    # and the root, header and all their preceding children remain stationary.
    for key, parent, _ in nodes:
        motion.setdefault(key, motion.get(parent, (0., 0.)))
        if not moved(before["frames"][key], after["frames"][key], *motion[key]):
            return False
    return True


def _compare(old, new, before, after, attempt):
    if (before["signature"] != after["signature"] or before.get("stack") != after.get("stack")
            or (not before.get("stack") and old.get("focal_share") != new.get("focal_share"))
            or any(old.get(k) != new.get(k) for k in (
                "font_min_pt", "body_min_pt", "rendered_svg_chars", "note_wrap", "available_height_px"))):
        return "changed_content_or_style"
    if after["warnings"] - before["warnings"] or set(new["review_codes"]) - set(old["review_codes"]):
        return "new_warning"
    if before.get("stack"):
        if not _stack_grew(old, new, before, after):
            return "slot_regression"
    else:
        for bid, slot in old["slots"].items():
            box = new["slots"][bid]
            prior, inner = before["inner"][bid], after["inner"][bid]
            if (box[:3] != slot[:3] or box[3] < slot[3] or inner[2] != prior[2] or inner[3] < prior[3]):
                return "slot_regression"
    for bid in attempt["aspect_ratios"]:
        a, b = before["plots"][bid], after["plots"][bid]
        if "tiles" in a:
            prior_grid, grid = a["tiles"], b.get("tiles")
            if not prior_grid or not grid or prior_grid["grid_sha256"] != grid["grid_sha256"]:
                return "changed_tile_grid"
            if grid["side_px"] <= prior_grid["side_px"] or grid["pitch_px"] <= prior_grid["pitch_px"]:
                return "no_mark_growth"
            attempt["tile_growth"] = dict(chart_id=bid, count=grid["count"], grid_sha256=grid["grid_sha256"],
                                          side_before_px=prior_grid["side_px"], side_after_px=grid["side_px"],
                                          pitch_before_px=prior_grid["pitch_px"], pitch_after_px=grid["pitch_px"])
        if (a["frame"][2] != b["frame"][2] or b["frame"][3] < a["frame"][3] + _LINE - TOLERANCE
                or b["span"] <= a["span"] + 1 or len(b["sizes"]) != len(a["sizes"])
                or (before.get("stack") and sum(w*h for w,h in b["sizes"]) <= sum(w*h for w,h in a["sizes"]))
                or any(x + TOLERANCE < y for u, v in zip(b["sizes"], a["sizes"]) for x, y in zip(u, v))):
            return "no_mark_growth"
        attempt.setdefault("mark_span_gain_px", {})[bid] = round(b["span"] - a["span"], 6)
    if any(x > y + 1e-6 for x, y in zip(_losses(new), _losses(old))):
        return "geometry_regression"
    a, b = old["visual_space"], new["visual_space"]
    if b["status"] != "estimated" or b["unknown"] or any(a[k] != b[k] for k in (
            "grid", "scope", "model", "window_xywh", "shell", "unknown", "approximations", "limits")):
        return "incomparable_space"
    delta = {m: b[m]["occupied_cells"] - a[m]["occupied_cells"] for m in _MODELS}
    attempt["occupied_delta"] = delta
    if min(delta.values()) < 0 or any(b[m][k] > a[m][k] for m in _MODELS for k in ("blank_cells", "bottom_rows")):
        return "space_regression"
    if not all(v > 0 for v in delta.values()):
        return "no_visible_gain"
    return "improved"


def expand_chart_height(page, i, group, old, paint, measure, note):
    """Return only a strictly improved group and its measured metrics, else None."""
    targets = _targets(page, page["blocks"][i]["items"])
    if group["block"] == "stack":
        # Restrict terminal expansion to an unadorned, automatic band chart
        # and a single measured companion. No resizing of geographic grids.
        items = page["blocks"][i]["items"]
        if (len(targets) != 1 or len(items) != 2 or old.get("adaptive_chart_height")
                or old["visual_space"].get("shell") != "plain" or not automatic_dimensions(group)
                or any(not automatic_dimensions(c) or c.get("focus_tag") or c.get("heading") for c in items)
                or not any(c["id"] in targets and c.get("focus_role") == "focal" and not c.get("options")
                           and c["asset"].removeprefix("chart.") in _ASSETS - {"gridplot"} for c in items)):
            note["skipped"] = "unsupported_stack"
            return None
    if not targets:
        note["skipped"] = "unsupported_or_locked"
        return None
    if old["visual_space"]["status"] != "estimated" or old["visual_space"]["unknown"]:
        note["skipped"] = "incomparable_space"
        return None
    before = _snapshot(paint, group, targets)
    if any("tiles" in p and not p["tiles"] for p in before["plots"].values()):
        note["skipped"] = "unverified_tile_grid"
        return None
    choices = []
    for attempt in _proposals(page, i, before, old, note):
        candidate = deepcopy(group)
        for child in candidate["items"]:
            if child["id"] in attempt["aspect_ratios"]:
                child["aspect_ratio"] = attempt["aspect_ratios"][child["id"]]
        note["attempts"].append(attempt)
        note["preflights"] += 1
        trial, paint = measure(candidate)
        if not trial["valid"]:
            attempt.update(outcome="rejected", code=trial["code"], reason=trial["reason"])
            continue
        new = trial["metrics"]
        after = _snapshot(paint, candidate, targets)
        attempt.update(svg_sha256=new["svg_sha256"], loss=new["loss"])
        if "terminal_budget" in note and attempt["tail_fraction"]:
            budget = note["terminal_budget"]
            end = _end_budget(page, i, after, new, budget["reserve_px"])
            if (not end or end["reserve_px"] != budget["reserve_px"]
                    or end["spare_px"] + budget["growth_limit_px"] + TOLERANCE < budget["spare_px"]
                    or new["tail"] >= old["tail"] or new["loss"][1] >= old["loss"][1]
                    or any(m["page_space"]["status"] != "measured" for m in (old, new))
                    or new["page_space"]["whitespace_ratio"] >= old["page_space"]["whitespace_ratio"]):
                attempt["outcome"] = "unverified_terminal_gain"
                continue
            attempt["row_gain_px"] = round(budget["spare_px"] - end["spare_px"], 6)
        attempt["outcome"] = _compare(old, new, before, after, attempt)
        if attempt["outcome"] == "improved":
            choices.append((new["loss"][:2], len(note["attempts"]) - 1, candidate, new))
    if choices:
        _, index, candidate, new = min(choices)
        note.update(selected=index, recompute_from_intent_on_change=True)
        return candidate, new
    if not note["preflights"]:
        note["skipped"] = "insufficient_room_or_marks"
    return None
