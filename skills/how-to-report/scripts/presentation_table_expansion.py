"""Use measured spare space in a feasible three-item layout for larger native table text."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import math
from xml.etree import ElementTree as ET

from presentation_layout import TOLERANCE
from presentation_tables import measure_table
from presentation_ui_blocks import automatic_dimensions
from report_ppt import fingerprint


_BODY_PX = 14 / .75
_MODELS = ("geom3", "trained3", "trained10")
_FIXED = {
    "comparison_group_id", "series_consistency", "compact", "title", "notes", "layout_mode",
    "column_weights", "column_constraints", "focus_tag", "font_family", "font_size", "row_min_height",
    "line_height", "paragraph_gap", "padding", "style_variant", "table_style", "card_style",
}
_TABLE_STYLING = {"column_alignments", "title_variant", "banded", "highlight_column"}


def _eligible(page, i, group, old, paint):
    items = group["items"]
    if (group["block"] != "split" or paint["tokens"].get("theme_pack")
            or any(k != i and b["block"].removeprefix("ui.") not in {"slide_header", "source_footer"}
                   for k, b in enumerate(page["blocks"]))
            or {"comparison_group_id", "series_consistency"}.intersection(page)
            or old["page_space"]["status"] != "measured" or old["visual_space"]["status"] != "estimated"
            or old["visual_space"]["unknown"]):
        return False
    fixed = paint.get("fixed_table")
    if fixed:
        # Only this table changes. Existing diagram skins and chart options
        # must match exactly on the next render, including nested siblings.
        table = next(b for b in items if b["id"] == fixed)
        members = [*items, *(child for b in items if b["block"] == "stack" for child in b["items"])]
        box = old["inner_space"][fixed]
        return (not (_FIXED | _TABLE_STYLING).intersection(table)
                and all(automatic_dimensions(b) and not {"comparison_group_id", "series_consistency"}.intersection(b)
                        for b in (group, *members))
                and all(b["status"] == "measured" for b in old["inner_space"].values())
                and box["basis"] in {"child_to_wrapper_area", "grid_row_height"} and box["unused_fraction"] > 0)
    if (len(items) != 3 or old["page_space"]["whitespace_ratio"] < .40 or old["tail"] < .25
            or any(_FIXED.intersection(b) or not automatic_dimensions(b) for b in (group, *items))):
        return False
    tables = 0
    for item in items:
        kind = item["block"].removeprefix("ui.")
        if kind == "evidence_table":
            tables += 1
        elif (kind != "ft_chart" or item.get("heading") or item.get("options")
              or item["asset"].removeprefix("chart.") not in {"ordered-bar", "ordered-column", "bar", "column", "pie"}
              or set(item["data"]) != {"categories", "series"} or len(item["data"]["series"]) != 1):
            return False
    return tables >= 2


def _walk(node):
    yield node
    for child in node.get("children", ()):
        yield from _walk(child)


def _mark_areas(chart, node):
    """Measure real bars or polygonal pie sectors, excluding keys and card surfaces."""
    if chart["asset"].removeprefix("chart.") != "pie":
        return [float(n.attrib["width"]) * float(n.attrib["height"]) for n in node
                if n.tag.endswith("}rect") and n.get("fill") not in (None, "none", "transparent")]
    areas = []
    for path in node.findall("{*}path"):
        words = path.attrib["d"].split()
        if (len(words) < 10 or len(words) % 3 != 1 or words[0] != "M" or words[-1] != "Z"
                or any(c != "L" for c in words[3:-1:3])):
            return []
        points = [(float(x), float(y)) for x, y in zip(words[1::3], words[2::3], strict=True)]
        areas.append(abs(sum(x*v - y*u for (x, y), (u, v) in zip(points, points[1:] + points[:1]))) / 2)
    return areas


def _fixed_context(paint, item, child, leaf, svg, node):
    """Sign every other scene element and SVG mark, including paint order.

    In a centred table card the heading follows the table vertically. Only
    that translation may vary. Its text, frame width and line breaks stay fixed.
    """
    headings = [n["id"] for n in _walk(child) if n["type"] == "leaf" and n is not leaf]
    if len(headings) != int(bool(item.get("heading"))) or node not in svg:
        return None
    heading = headings[0] if headings else None
    scene, marks, lines = [], [], 0
    table_top = heading_bottom = None
    for el in paint["scene"]["elements"]:
        if el["id"] == leaf["id"]:
            table = el["table_payload"]
            scene.append((el["id"], table["name"], table["x"], table["width"]))
            table_top = table["y"]
        elif el["id"] == heading:
            if el.get("type") != "text" or el.get("role") != "heading":
                return None
            x, y, w, h = el["frame"]
            heading_bottom = y + h
            scene.append(dict(el, frame=[x, w, h]))
        else:
            scene.append(el)
    for part in svg:
        if part is node:
            marks.append(leaf["id"])
            continue
        if heading and any(n.get("id") == heading for n in part):
            if len(part) != 1 or part[0].get("data-htr-text-role") != "heading":
                return None
            measured = next(n for n in paint["layout"]["nodes"] if n["id"] == heading)
            lines = measured["line_count"]
            if lines != 1:
                return None
            part = deepcopy(part)
            for n in part.iter():
                n.attrib.pop("y", None)
                for name in ("data-pptx-frame", "data-pptx-bounds"):
                    if name in n.attrib:
                        x, _, w, h = n.attrib[name].split()
                        n.set(name, " ".join((x, w, h)))
        marks.append(ET.tostring(part, encoding="unicode"))
    if heading and (not lines or table_top is None or heading_bottom is None):
        return None
    gap = None if heading_bottom is None or table_top is None else round(table_top - heading_bottom, 4)
    if gap is not None and gap < 0:
        return None
    return dict(other_elements_sha256=fingerprint([scene, svg.attrib, marks, gap]), heading_lines=lines)


def _snapshot(paint, group, size):
    """Bind table and chart leaves by parentage. Measure both SVG and native cells."""
    grid, = (n for n in _walk(paint["page"]["layout"]) if n["id"] == group["id"])
    elements = {e["id"]: e for e in paint["scene"]["elements"]}
    svg = ET.fromstring(paint["svg"])
    nodes = {n.get("id"): n for n in svg.iter() if n.get("id")}
    tables, cells, table_text, payloads, areas = {}, 0, set(), [], []
    fixed = paint.get("fixed_table")
    context = {}
    for item, child in zip(group["items"], grid["children"], strict=True):
        if child["id"] != item["id"]:
            return None
        if fixed and item["id"] != fixed:
            continue
        leaf, = (n for n in _walk(child) if n.get("type") == "leaf"
                 and elements[n["id"]]["type"] in {"table", "chart"})
        element, node = elements[leaf["id"]], nodes[leaf["id"]]
        if element["type"] == "chart":
            payloads.append({k: v for k, v in element.items() if k != "frame"})
            geometry = {"x", "x1", "x2", "y", "y1", "y2", "width", "height", "d", "data-pptx-bounds"}
            payloads.append([(n.tag, {k: v for k, v in n.items() if k not in geometry}) for n in node.iter()])
            areas = _mark_areas(element, node)
            if (len(areas) != len(element["data"]["categories"]) or not areas
                    or any(not math.isfinite(a) or a <= 0 for a in areas)):
                return None
            continue
        table = element["table_payload"]
        if fixed:
            context = _fixed_context(paint, item, child, leaf, svg, node)
            if not context:
                return None
            payloads.append(context)
        rows = table["rows"]
        marks = list(node.iterfind(".//{*}text"))
        native = [cell for row in rows for cell in row]
        if (not table["strict_grid"] or table["style"]["font_size"] != size or len(rows) < 2
                or sum(n.get("data-pptx-replace-with") == "table" for n in node.iter()) != 1
                or len(marks) != len(native) or not native
                or any(c["font_size"] != size or len(c["paragraphs"]) != 1
                       or c["paragraphs"][0]["text"] != m.text or float(m.attrib["font-size"]) != size
                       for c, m in zip(native, marks, strict=True))):
            return None
        cells += len(native)
        table_text.update(marks)
        payloads.append((leaf["id"], table["schema"], table["header_rows"],
                         {k: v for k, v in table["style"].items() if k != "font_size"},
                         [[{k: v for k, v in c.items() if k != "font_size"} for c in row] for row in rows]))
        tables[item["id"]] = (dict(leaf["element"], id=leaf["id"]), table["width"], table["height"])
    text = [(n.text, {k: v for k, v in n.items() if k not in {"x", "y"}
                      and not (n in table_text and k == "font-size")})
            for n in svg.iter() if n.tag.endswith(("}text", "}tspan")) and (not fixed or n in table_text)]
    warnings = Counter((w["code"], w["severity"], tuple(w["object_ids"])) for w in paint["warnings"])
    return dict(tables=tables, cells=cells, areas=areas, signature=fingerprint([payloads, text]),
                warnings=warnings, **context)


def _proposal(group, old, paint, before, params):
    """Predict the new row from the same native text measurement used in lowering."""
    required = []
    for bid, (element, width, height) in before["tables"].items():
        measured = measure_table({**element, **params}, paint["facts"], paint["tokens"], width)
        if any(len(c["paragraphs"]) != 1 for c in measured["metrics"]["cells"]):
            return None
        box = old["inner_space"][bid]
        slot = old["slots"][bid]
        child = box["child_xywh"]
        if box["basis"] == "child_to_wrapper_area":
            occupied = slot[3] - box["wrapper_xywh"][3] + child[3]
        elif box["basis"] == "grid_row_height":
            occupied = child[1] + child[3] - slot[1]
        else:
            return None
        required.append(occupied + measured["natural_height"] - height)
        if paint.get("fixed_table"):
            if (measured["natural_height"] <= height or required[-1] > slot[3] + TOLERANCE
                    or any(len(c["measurement"]["lines"]) != 1 for c in measured["metrics"]["cells"])):
                return None
            candidate = deepcopy(group)
            next(item for item in candidate["items"] if item["id"] == bid).update(params)
            return candidate, dict(fields={bid: params}, predicted_table_px=round(measured["natural_height"], 6),
                                   predicted_content_px=round(required[-1], 6), slot_height_px=slot[3])
    target = max(required)
    growth = target - max(s[3] for s in old["slots"].values())
    # Retain at least half the previous tail. The final renderer still owns
    # the footer, safe area and all individual row heights.
    if not 0 < growth <= .5 * old["tail"] * old["available_height_px"]:
        return None
    candidate = deepcopy(group)
    changes = {}
    for item in candidate["items"]:
        bid = item["id"]
        if bid in before["tables"]:
            update = params
        else:
            box = old["inner_space"][bid]
            if box["basis"] == "grid_row_height":
                continue  # The peer's unwrapped chart already fills the grid row.
            w, h = box["child_xywh"][2:]
            shell = old["slots"][bid][3] - box["wrapper_xywh"][3]
            projected = min(w, target - shell) - TOLERANCE
            if not h < projected or w != box["wrapper_xywh"][2]:
                return None
            update = dict(aspect_ratio=round(w / projected, 8))
        changes[bid] = update
        item.update(update)
    return candidate, dict(fields=changes, predicted_row_px=round(target, 6))


def _compare(old, new, before, after, attempt):
    if not after or before["signature"] != after["signature"]:
        return "changed_content_or_style"
    if after["warnings"] - before["warnings"] or set(new["review_codes"]) - set(old["review_codes"]):
        attempt["added_review_codes"] = sorted(set(new["review_codes"]) - set(old["review_codes"]))
        return "new_warning"
    if (any(old[k] != new[k] for k in ("rendered_svg_chars", "item_shares", "focal_share", "available_height_px"))
            or any((new[k] or 0) < (old[k] or 0) for k in ("font_min_pt", "body_min_pt"))):
        return "layout_or_font_regression"
    fixed = "other_elements_sha256" in before
    if fixed:
        key, = before["tables"]
        if (old["slots"] != new["slots"] or new["tail"] != old["tail"]
                or any(new["inner_space"][k] != v for k, v in old["inner_space"].items() if k != key)):
            return "slot_regression"
        old_void, new_void = (m["inner_space"][key]["unused_fraction"] for m in (old, new))
        if (new_void is None or new_void >= old_void
                or after["tables"][key][2] <= before["tables"][key][2]):
            return "no_inner_gain"
        attempt.update(slots_unchanged=True, old_unused=old_void, new_unused=new_void,
                       other_elements_sha256=after["other_elements_sha256"], heading_lines=after["heading_lines"])
    for k, slot in old["slots"].items():
        if new["slots"][k][:3] != slot[:3] or new["slots"][k][3] < slot[3]:
            return "slot_regression"
        a, b = old["inner_space"][k], new["inner_space"][k]
        # A one-pixel tolerance is relative to each individual measured wrapper.
        height = b["wrapper_xywh"][3] if "wrapper_xywh" in b else b["reference_height_px"]
        if (a["basis"] != b["basis"] or b["status"] != "measured"
                or (b["unused_fraction"] - a["unused_fraction"]) * height > 1):
            return "inner_space_regression"
    left, right = before["areas"], after["areas"]
    if left:
        original, enlarged = sum(left), sum(right)
        # Pie vertices are quantized to .001px in the renderer. Each mark
        # must retain its share of painted area as well as its data value.
        if (len(left) != len(right) or enlarged <= original
                or any(y < x or abs(x/original - y/enlarged) > 1e-4 for x, y in zip(left, right))):
            return "chart_mark_regression"
        attempt["chart_area_gain_px2"] = round(enlarged - original, 4)
    a, b = old["page_space"], new["page_space"]
    if (b["status"] != "measured" or b["whitespace_ratio"] > a["whitespace_ratio"]
            or not a.get("max_empty_rect") or not b.get("max_empty_rect")
            or math.prod(b["max_empty_rect"][2:]) > math.prod(a["max_empty_rect"][2:])
            or (not fixed and (b["whitespace_ratio"] == a["whitespace_ratio"] or new["tail"] >= old["tail"]))
            or new["tail"] + 1e-6 < .5 * old["tail"]
            or any(n > o for n, o in zip(new["loss"], old["loss"]))):
        return "page_space_regression"
    a, b = old["visual_space"], new["visual_space"]
    if (b["status"] != "estimated" or b["unknown"]
            or any(a[k] != b[k] for k in ("grid", "scope", "model", "window_xywh", "shell",
                                         "unknown", "approximations", "limits"))):
        return "incomparable_space"
    delta = {m: b[m]["occupied_cells"] - a[m]["occupied_cells"] for m in _MODELS}
    attempt["occupied_delta"] = delta
    if min(delta.values()) <= 0 or any(b[m][k] > a[m][k] for m in _MODELS for k in ("blank_cells", "bottom_rows")):
        return "no_visible_gain"
    return "improved"


def expand_table_text(page, i, group, old, paint, measure, note):
    """Keep the original winner unless one of two bounded candidates passes every check."""
    if not _eligible(page, i, group, old, paint):
        note["skipped"] = "unsupported_locked_or_insufficient_space"
        return None
    before = _snapshot(paint, group, 12 / .75)
    if not before:
        note["skipped"] = "unverified_native_content"
        return None
    note.update(table_ids=list(before["tables"]), cell_count=before["cells"], original_font_pt=12,
                content_sha256=before["signature"])
    if paint.get("fixed_table"):
        note.update(mode="fixed_slot", other_elements_sha256=before["other_elements_sha256"],
                    heading_lines=before["heading_lines"])
    # Size always increases. The first variant caps row rhythm at three em,
    # the second uses the native renderer's actual minimum at the same 14pt.
    for params in (dict(font_size=_BODY_PX, row_min_height=3 * _BODY_PX), dict(font_size=_BODY_PX)):
        proposal = _proposal(group, old, paint, before, params)
        if not proposal:
            continue
        candidate, attempt = proposal
        note["attempts"].append(attempt)
        note["preflights"] += 1
        trial, observed = measure(candidate)
        if not trial["valid"]:
            attempt.update(outcome="rejected", code=trial["code"], reason=trial["reason"])
            continue
        new = trial["metrics"]
        after = _snapshot(observed, candidate, _BODY_PX)
        attempt.update(svg_sha256=new["svg_sha256"], loss=new["loss"], tail=new["tail"],
                       whitespace_ratio=new["page_space"]["whitespace_ratio"], max_unused=max(new["unused_inner"]))
        attempt["outcome"] = _compare(old, new, before, after, attempt)
        if attempt["outcome"] == "improved":
            attempt.update(content_sha256=after["signature"], cell_count=after["cells"])
            note.update(selected=len(note["attempts"]) - 1, font_pt=14, recompute_from_intent_on_change=True)
            return candidate, new
    if not note["preflights"]:
        note["skipped"] = "no_single_line_fit_within_budget"
    return None
