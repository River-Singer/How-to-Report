"""Bounded height improvements for an already feasible, fixed-width split.

The original decision stays available. Only the ordinary chart renderer may
redistribute its marks. No SVG, scene or user-supplied geometry is rewritten.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
from xml.etree import ElementTree as ET

from presentation_layout import TOLERANCE
from presentation_ui_blocks import automatic_chart_blocks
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


def _targets(page, items):
    if any(o.get("comparison_group_id") or o.get("series_consistency") for o in (page, *items)):
        return set()
    automatic = automatic_chart_blocks({"blocks": items})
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
    # Keep the exact ordered text (including tspans), sizes, inherited styles,
    # transforms, IDs, paints and element types. All chart data including
    # unlabeled series, domains, units and options must also be identical.
    tree = [(n.tag, n.text, n.tail, {k: v for k, v in n.items() if k not in _POSITION
             and not (n in cells and k in {"x", "width"})}) for n in svg.iter()]
    payload = [{k: v for k, v in c.items() if k != "frame"} for c in charts.values()]
    canvases = [(c["node_id"], c["sha256"], c["scale"], c["editability"]) for c in paint["canvases"]]
    warnings = Counter((w["code"], w["severity"], tuple(w["object_ids"])) for w in paint["warnings"])
    return dict(frames=frames, inner=inner, plots=plots, signature=fingerprint([tree, payload, canvases]),
                warnings=warnings)


def _proposals(page, i, before, metrics, note):
    blocks, frames = page["blocks"], before["frames"]
    grid = frames[blocks[i]["id"]]
    previous = frames[blocks[i - 1]["id"]] if i else grid
    reserve = max(2 * _LINE, grid[1] - previous[1] - previous[3])
    pinned = i == len(blocks) - 2 and blocks[-1]["block"].removeprefix("ui.") == "source_footer"
    slack = max(0., metrics["available_height_px"] - grid[3] - reserve) if pinned else 0.
    note.update(spare_px=round(slack, 6), reserve_px=round(reserve, 6), charts={
        bid: dict(width_px=p["frame"][2], height_px=p["frame"][3], inner_spare_px=round(p["gap"], 6))
        for bid, p in before["plots"].items()})
    seen = set()
    for fraction in (0., .5, 1.):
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


def _compare(old, new, before, after, attempt):
    if before["signature"] != after["signature"] or any(old.get(k) != new.get(k) for k in (
            "font_min_pt", "body_min_pt", "rendered_svg_chars", "note_wrap", "focal_share", "available_height_px")):
        return "changed_content_or_style"
    if after["warnings"] - before["warnings"] or set(new["review_codes"]) - set(old["review_codes"]):
        return "new_warning"
    for bid, slot in old["slots"].items():
        box = new["slots"][bid]
        prior, inner = before["inner"][bid], after["inner"][bid]
        if (box[:3] != slot[:3] or box[3] < slot[3] or inner[2] != prior[2] or inner[3] < prior[3]):
            return "slot_regression"
    for bid in attempt["aspect_ratios"]:
        a, b = before["plots"][bid], after["plots"][bid]
        if (a["frame"][2] != b["frame"][2] or b["frame"][3] < a["frame"][3] + _LINE - TOLERANCE
                or b["span"] <= a["span"] + 1 or len(b["sizes"]) != len(a["sizes"])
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
    if not targets:
        note["skipped"] = "unsupported_or_locked"
        return None
    if old["visual_space"]["status"] != "estimated" or old["visual_space"]["unknown"]:
        note["skipped"] = "incomparable_space"
        return None
    before = _snapshot(paint, group, targets)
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
