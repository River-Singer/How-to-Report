"""Measured, editable chart notes and literal evidence for optional metadata.

An explicit options.note belongs on the chart. The data's unit, period and
scope can be private or already be covered by a page caption. Never promote
them to audience-facing copy on the strength of this lexical check.
"""
from __future__ import annotations

import re
from math import ceil

from presentation_palette import palette_style
from presentation_typography import measure_text_block, resolve_text_style
from report_ppt import TemplateInputError

FT_CHART_FLOOR_PX = 140.0
CONTEXT_KEYS = ("unit", "period", "scope")


def chart_label_style(tokens, role, policy):
    if role == "dataCaption" and "dataCaption" not in tokens.get("font", {}).get("textStyles", {}):
        role = "caption"
    style = resolve_text_style(tokens, role)
    style["font_size"] = max(style["font_size"], policy["minimum_font_px"])
    return style


def _measure_note(note, width, style, helpers):
    # Match the plotted label style and the native line baselines. Reserve
    # one half-em above the first line and space for the last descender.
    size = style["font_size"]
    inset = size * .25
    try:
        block = measure_text_block(note, width - 2 * inset, style, helpers)
    except ValueError as exc:
        raise TemplateInputError("chart options.note exceeds its allocated container; enlarge the chart") from exc
    top = size * .5 + max(0., size - block["baselines"][0])
    space = ceil(top + block["height"] + size * .15)
    return {"lines": block["lines"], "baselines": block["baselines"], "top": top, "inset": inset,
            "reserved_px": space, "minimum_px": max(FT_CHART_FLOOR_PX, 8 * size) + space}


def note_floor(element, width, tokens, helpers=None):
    """Reserve only the note installed in the embedded element, if any."""
    opts = element.get("options") or {}
    note = opts.get("note") if isinstance(opts, dict) else None
    if not isinstance(note, str) or not note.strip() or len(note) > 60:
        return None  # Invalid notes must still fail the chart's schema validation.
    if helpers is None:
        from presentation_svg import runtime_helpers
        helpers = runtime_helpers()
    style = chart_label_style(tokens, element.get("role", "dataCaption"), palette_style(tokens, "chart"))
    return _measure_note(note, width, style, helpers)


def reserve_note(c, note, helpers):
    plan = _measure_note(note, c.w, c.style, helpers)
    if c.h + 1e-6 < plan["minimum_px"]:
        raise TemplateInputError(
            f"chart options.note exceeds its allocated container; need {plan['minimum_px']:g}px "
            f"including {plan['reserved_px']:g}px for the note, have {c.h:g}px")
    # Original group bounds continue to enclose the chart AND the note.
    c.h -= plan["reserved_px"]
    c.bottom -= plan["reserved_px"]
    c.height = c.bottom - c.top
    plan["origin"] = (c.x + plan["inset"], c.y + c.h + plan["top"])
    return plan


def draw_note(c, plan):
    x, top = plan["origin"]
    for line, baseline in zip(plan["lines"], plan["baselines"]):
        if line.strip():
            node = c.add("text", {"x": x, "y": top + baseline, "font-size": c.size,
                                  "font-family": c.style["font_family"], "font-weight": c.style["weight"],
                                  "fill": c.style["color"], "data-htr-chart-part": "note"})
            if line.strip() != line or "  " in line:
                node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            node.text = line


def _compact(value):
    return "".join(value.split())


def _mentioned(needle, labels, key):
    for label in labels:
        if needle not in label:
            continue
        if key != "unit":
            return True
        # In particular, do not mistake 万元, 美元 or 人次 for 元 or 人.
        for hit in re.finditer(re.escape(needle), label):
            left = label[hit.start() - 1:hit.start()] if hit.start() else ""
            right = label[hit.end():hit.end() + 1]
            if not left.isalpha() and not right.isalpha():
                return True
    return False


def context_locations(root, items):
    """Locate literal metadata tokens in each chart and page captions only.

    Other charts, notes in the presenter view and master elements are not
    evidence for this chart. Do not return any of the raw metadata values.
    """
    from presentation_measurement import _styles

    labels = {key: [] for key in items}
    notes = {key: [] for key in items}
    captions = []

    def hidden(style):
        if style.get("display") == "none" or style.get("visibility") in {"hidden", "collapse"}:
            return True
        try:
            return any(float(style.get(k, "1").rstrip("%")) <= 0 for k in ("opacity", "fill-opacity"))
        except ValueError:
            return True  # Unknown opacity is not affirmative evidence.

    def text_parts(node, style):
        if node.text and style.get("fill") not in {"none", "transparent"}:
            yield node.text
        for child in node:
            sub = _styles(child, style)
            if child.tag.rsplit("}", 1)[-1] == "tspan" and not hidden(sub):
                yield from text_parts(child, sub)
            if child.tail:
                yield child.tail

    def walk(node, inherited, owner=None):
        tag = node.tag.rsplit("}", 1)[-1]
        style = _styles(node, inherited)
        if (tag in {"defs", "metadata", "clipPath", "mask", "symbol"}
                or node.get("data-pptx-layer") in {"master", "layout"}
                or hidden(style)):
            return
        if node.get("id") in labels:
            owner = node.get("id")
        if tag == "text":
            text = _compact("".join(text_parts(node, style)))
            if owner is not None:
                (notes if node.get("data-htr-chart-part") == "note" else labels)[owner].append(text)
            elif node.get("data-htr-text-role") in {"caption", "title", "subtitle"}:
                captions.append(text)
            return
        for child in node:
            walk(child, style, owner)

    if root is not None:
        walk(root, {})
    result = {}
    for name, fields in items.items():
        rows = labels[name] + ["".join(notes[name])]
        observed = result[name] = {}
        for key, val in fields.items():
            needle = _compact(val)
            if root is None:
                location = "not_measured"
            elif _mentioned(needle, rows, key):
                location = "chart"
            elif _mentioned(needle, captions, key):
                location = "page_caption"
            else:
                location = "not_found"
            observed[f"data.{key}"] = location
    return result
