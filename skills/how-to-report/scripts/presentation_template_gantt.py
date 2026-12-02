"""Measure the published Gantt design body at its actual parent width.

The design owns three columns and duration bars. Tokens own typography and paint;
the existing calendar helper owns date ticks. No geometry is cached in authors.
"""
from __future__ import annotations

import copy
from datetime import date
import math
import re

from presentation_document import resolve_value
from presentation_typography import measure_text_block, resolve_text_style
from presentation_table_axis import measure_calendar_axis
from report_ppt import TemplateInputError

CAPACITIES = {"annual-12": 6, "halfyear-6": 4}
FIELDS = {"start", "end", "tasks", "variant", "show_owner", "show_progress", "role"}
COMMON = {"id", "type", "component", "frame", "metadata", "source_ref", "content_ref",
          "relation_ref", "computed_layout_metrics"}


def gantt_catalog():
    example = {"type": "component", "component": "template-gantt",
               "variant": "halfyear-6", "start": "2026-01-01", "end": "2026-06-30", "tasks": [
                   {"name": "Synthetic task", "start": "2026-02-01", "end": "2026-04-30", "owner": "Team A", "progress": 25}]}
    return {"component_contract": "0.1", "component": "template-gantt",
            "required": ["variant", "start", "end", "tasks"], "optional": ["show_owner", "show_progress", "role"],
            "capacity": copy.deepcopy(CAPACITIES), "example": example,
            "layout_example": {"id": "schedule", "type": "leaf", "sizing": "intrinsic", "element": copy.deepcopy(example)},
            "intrinsic": "layout leaf sizing=intrinsic; measured at actual parent width",
            "typography": "role resolved from actual tokens; no component-level style or density overrides",
            "date_axis": "automatic day/ISO Monday week/month/quarter; all labels measured, no public axis_unit",
            "domain": "ISO start < end; inclusive task dates inside domain; same-day task is one-day duration",
            "owner_column": "retained with empty text when show_owner=false",
            "geometry": "published design.gantt three columns and solid bars; no native table or source PPT pixel replay",
            "failure_behavior": "reject unsupported fields, capacity, dates and measured overflow; no shrink or omitted labels"}


def _fail(message):
    raise TemplateInputError("template-gantt: " + message)


def _date(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        _fail(field + " must be an ISO calendar date")
    try:
        return date.fromisoformat(value).toordinal()
    except ValueError as exc:
        _fail(field + ": " + str(exc))


def _resolved(item, facts):
    if set(item) - COMMON - FIELDS:
        _fail("unsupported fields: " + str(sorted(set(item) - COMMON - FIELDS)))
    if not isinstance(item.get("metadata", {}), dict):
        _fail("metadata must be an object")
    content = resolve_value({k: v for k, v in item.items() if k in FIELDS}, facts)
    variant = content.get("variant")
    if not isinstance(variant, str) or variant not in CAPACITIES:
        _fail("variant must be annual-12 or halfyear-6")
    for key in ("show_owner", "show_progress"):
        if type(content.get(key, True)) is not bool:
            _fail(key + " must be boolean")
    start, end = _date(content.get("start"), "start"), _date(content.get("end"), "end")
    if start >= end:
        _fail("start must precede end (published template domain contract)")
    tasks = content.get("tasks")
    if not isinstance(tasks, list) or len(tasks) > CAPACITIES[variant]:
        _fail("tasks must be an array within variant capacity")
    for index, task in enumerate(tasks):
        if not isinstance(task, dict) or set(task) - {"name", "start", "end", "owner", "progress"}:
            _fail(f"tasks.{index} has unsupported fields")
        for key, limit in (("name", 24), ("owner", 16)):
            value = task.get(key, "")
            if not isinstance(value, str) or len(value) > limit or (key == "name" and not value.strip()):
                _fail(f"tasks.{index}.{key} must be text within {limit} characters")
        a, b = _date(task.get("start"), "task.start"), _date(task.get("end"), "task.end")
        if not start <= a <= b <= end:
            _fail("task dates must lie inside period")
        progress = task.get("progress")
        if progress is not None and (isinstance(progress, bool) or not isinstance(progress, (int, float))
                                     or not math.isfinite(progress) or not 0 <= progress <= 100):
            _fail("progress must be a finite percentage or null")
    return content, start, end + 1


def measure_gantt(item, facts, tokens, width=None):
    from presentation_svg import runtime_helpers
    content, first, after = _resolved(item, facts)
    role = content.get("role", "body")
    style = resolve_text_style(tokens, role)
    helpers = runtime_helpers()
    from text_measure import text_box
    gap, pad = tokens["spacing"]["md"], tokens["spacing"]["sm"]
    size = style["font_size"]
    preferred = size * 60 + 2 * gap
    width = preferred if width is None else width
    if isinstance(width, bool) or not isinstance(width, (int, float)) or not math.isfinite(width) or width <= 2*gap:
        _fail("parent width must be finite and contain column gaps")
    widths = [(width - 2*gap)*w/15 for w in (3, 10, 2)]
    plot_x, owner_x = widths[0]+gap, widths[0]+widths[1]+2*gap
    # All rows use this same plot frame, including the axis; no rail padding drift.
    axis = measure_calendar_axis(content["start"], content["end"], widths[1], style, helpers)

    def text_metrics(value, allocated):
        left, top, right, bottom = style["insets"]
        result = measure_text_block(value, allocated-left-right, style, helpers)
        envelope = text_box(x=0, baseline_y=top+result["baselines"][-1], size=size,
                            lines=1, dy=size*style["line_height"], width=max(result["widths"], default=0), anchor="start")
        return max(result["height"]+top+bottom, envelope["bottom"]+bottom)

    period = content["start"] + "\n" + content["end"]
    header_height = max(text_metrics(period, widths[0]), axis["height"]) + 2*pad
    rows, y = [], header_height
    bar_height = size * 1.2
    for index, task in enumerate(content["tasks"]):
        owner = task.get("owner", "") if content.get("show_owner", True) else ""
        progress = (f"{task['progress']:g}%" if content.get("show_progress", True) and task.get("progress") is not None else "")
        name_h = text_metrics(task["name"], widths[0])
        owner_h = text_metrics(owner, widths[2])
        progress_h = text_metrics(progress, widths[1]) if progress else 0
        lane_h = bar_height + (gap/2 + progress_h if progress else 0)
        height = max(name_h, owner_h, lane_h) + 2*pad
        a, b = _date(task["start"], "task.start"), _date(task["end"], "task.end") + 1
        bar_x = plot_x + widths[1]*(a-first)/(after-first)
        bar_width = widths[1]*(b-a)/(after-first)
        if bar_width < tokens["line"]["hairline"]:
            _fail("duration is narrower than a visible mark; widen the plot or narrow the date domain")
        bar_y = y + (height-lane_h)/2
        rows.append({"index": index, "start": task["start"], "end": task["end"],
                     "ordinal_start": a, "ordinal_end_exclusive": b, "y": y, "height": height,
                     "name": task["name"], "owner": owner, "progress": progress,
                     "name_frame": [0, y+(height-name_h)/2, widths[0], name_h],
                     "owner_frame": [owner_x, y+(height-owner_h)/2, widths[2], owner_h],
                     "bar_frame": [bar_x, bar_y, bar_width, bar_height],
                     "progress_frame": [plot_x, bar_y+bar_height+gap/2, widths[1], progress_h] if progress else None})
        y += height
    return {"component": "template-gantt", "width": width, "natural_height": y,
            "minimum_height": y, "preferred_height": y, "maximum_height": None,
            "minimum_width": 2*gap+size*3, "preferred_width": preferred,
            "measurement": "shared text metrics and real calendar axis at actual parent width", "unit": "px",
            "metrics": {"variant": content["variant"], "style": style, "role": role,
                        "column_widths": widths, "column_gap": gap, "row_padding": pad,
                        "header_height": header_height, "period": period, "axis": axis,
                        "axis_origin": [plot_x, pad], "plot_frame": [plot_x, 0, widths[1], y],
                        "task_rows": rows, "ordinal_start": first, "ordinal_end_exclusive": after,
                        "header_text_frame": [0, pad, widths[0], header_height-2*pad],
                        "owner_column_retained": True, "source_scope": "published 09 parameter-design structure; not source PPT pixel replay"}}


def lower_gantt(item, facts, canvas, tokens):
    from presentation_svg import frame
    x, y, width, height = frame(item.get("frame"), item["id"], canvas)
    result = measure_gantt(item, facts, tokens, width)
    if result["natural_height"] > height + .01:
        _fail(f"requires {result['natural_height']:.3f}px height, available {height:.3f}px")
    metrics, children = result["metrics"], []
    prefix = item["id"] + "--"
    slots, roles = tokens["theme"]["slots"], tokens["color"]["roles"]
    line = tokens["line"]["hairline"]

    def rect(suffix, bounds, color):
        a, b, w, h = bounds
        children.append({"id": prefix+suffix, "type": "shape", "shape": "rect", "role": "decoration",
                         "frame": [x+a, y+b, w, h], "fill": color, "stroke": "none"})

    def text(suffix, value, bounds, style=None):
        a, b, w, h = bounds
        children.append({"id": prefix+suffix, "type": "text", "role": metrics["role"], "text": value,
                         "frame": [x+a, y+b, w, h], "style": copy.deepcopy(style or metrics["style"])})

    text("period-range", metrics["period"], metrics["header_text_frame"])
    ax, ay = metrics["axis_origin"]
    axis = metrics["axis"]
    # Calendar label measurements describe ink; its text box has zero insets.
    axis_style = {**axis["style"], "insets": [0, 0, 0, 0], "align": "left", "vertical_anchor": "top"}
    for index, segment in enumerate(axis["segments"]):
        a, b, w, h = segment["label_frame"]
        text(f"axis-label-{index}", segment["label"], [ax+a, ay+b, w+.01, h], axis_style)
    for index, tick in enumerate(axis["ticks"]):
        # Keep boundary marks inside the same actual plot bounds.
        tx = max(0, min(tick["x"]-line/2, axis["width"]-line))
        rect(f"axis-tick-{index}", [ax+tx, ay+tick["y1"], line, tick["y2"]-tick["y1"]], slots[roles["border"]])
    for row in metrics["task_rows"]:
        i = row["index"]
        color = slots[f"accent{i % 6 + 1}"]
        text(f"tasks-{i}-name", row["name"], row["name_frame"])
        text(f"tasks-{i}-owner", row["owner"], row["owner_frame"])
        rect(f"tasks-{i}-duration", row["bar_frame"], color)
        if row["progress"]:
            text(f"tasks-{i}-progress", row["progress"], row["progress_frame"])
        rect(f"tasks-{i}-rule", [0, row["y"]+row["height"]-line, width, line], color)
    report = {**copy.deepcopy(metrics), "origin": [x, y], "frame": [x, y, width, result["natural_height"]],
              "allocated_frame": list(item["frame"]), "geometry_coordinates": "local to origin except frame",
              "quality": "not_assessed"}
    return {"id": item["id"], "type": "group", "children": children,
            "metadata": {**copy.deepcopy(item.get("metadata", {})), "component": "template-gantt", "component_contract": "0.1",
                         "component_frame": list(item["frame"]), "template_gantt_report": report},
            **{k: copy.deepcopy(item[k]) for k in ("source_ref", "content_ref", "relation_ref") if k in item}}
