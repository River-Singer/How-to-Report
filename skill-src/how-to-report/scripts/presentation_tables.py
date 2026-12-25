"""Measured Classic tables; native table grammar and SVG share one geometry."""
from __future__ import annotations

import copy
from datetime import date
import json
import math
import re

from report_ppt import TemplateInputError
from presentation_document import resolve_text
from presentation_palette import classic_style, describe_palette, palette_style
from presentation_typography import resolve_text_style, measure_text_block

COMMON = {"id", "type", "component", "frame", "metadata", "source_ref", "content_ref", "relation_ref", "computed_layout_metrics"}
FIELDS = {"title", "columns", "rows", "column_weights", "column_constraints", "column_alignments", "font_size", "font_family",
          "line_height", "paragraph_gap", "padding", "row_min_height", "title_variant", "banded", "gantt", "compact",
          "table_style", "highlight_column"}
PARAGRAPH_ALIGNMENTS = {"left": "l", "center": "ctr", "right": "r"}


def _error(message):
    raise TemplateInputError("table: " + message)


def _number(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        _error(name + " must be finite and >= " + str(minimum))
    return float(value)


def _text(value, facts, name, empty=True):
    pending = [(value, 0)]
    count = 0
    while pending:
        part, depth = pending.pop()
        count += 1
        if depth > 32 or count > 1024:
            _error(name + " text expression is too deeply nested or large")
        if isinstance(part, dict):
            if set(part) in ({"ref"}, {"ref", "format"}):
                continue  # The shared resolver validates the exact fact/format.
            if set(part) == {"parts"} and isinstance(part["parts"], list):
                pending.append((part["parts"], depth + 1))
            elif set(part) == {"text"}:
                pending.append((part["text"], depth + 1))
            else:
                _error(name + " accepts plain text expressions only; styling or ambiguous fields are unsupported")
        elif isinstance(part, list):
            pending.extend((child, depth + 1) for child in part)
        elif isinstance(part, bool) or not isinstance(part, (str, int, float)) or (isinstance(part, float) and not math.isfinite(part)):
            _error(name + " must be text or an exact fact text expression")
    text = resolve_text(value, facts).replace("\r\n", "\n").replace("\r", "\n")
    if len(text) > 4000 or (not empty and not text.strip()):
        _error(name + " is empty or exceeds 4000 characters")
    return text


def _day(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        _error(name + " must be an ISO calendar date")
    try:
        return date.fromisoformat(value).toordinal()
    except ValueError as exc:
        _error(name + ": " + str(exc))


def table_catalog():
    return {"component_contract": "0.1", "purpose": "Measured editable native table with optional explicit date intervals",
            "required": ["columns", "rows"], "optional": sorted(FIELDS - {"columns", "rows"}),
            "capacity": {"columns": [1, 8], "rows": [1, 24]},
            "example": {"type": "component", "component": "table", "title": "Observation register",
                        "columns": ["Scope", "Observation"], "rows": [["Sample A", "Validation remains partial"], ["Sample B", "Review pending"]],
                        "column_weights": [1, 3]},
            "output": "native a:tbl; Gantt overlays are separate editable shapes, not an Excel chart",
            "measurement": "content measured auto columns, optional bounded/fixed columns or explicit weights; title/header/body share a single-line baseline and multiline rows grow; no font shrinking; SVG px to pt=0.75"}


def _resolved(item, facts):
    if not isinstance(item, dict) or set(item) - COMMON - FIELDS:
        _error("unsupported component fields")
    if item.get("component") != "table":
        _error("component must be table")
    if not isinstance(item.get("id"), str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", item["id"]):
        _error("stable SVG-compatible id is required")
    if not isinstance(item.get("metadata", {}), dict):
        _error("metadata must be an object")
    columns, rows = item.get("columns"), item.get("rows")
    if not isinstance(columns, list) or not 1 <= len(columns) <= 8:
        _error("columns must contain 1..8 labels")
    alignments = item.get("column_alignments", ["center"] * len(columns))
    if not isinstance(alignments, list) or len(alignments) != len(columns):
        _error("column_alignments must match the column count")
    if any(not isinstance(value, str) or value not in PARAGRAPH_ALIGNMENTS for value in alignments):
        _error("column_alignments accepts only left, center and right")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 24:
        _error("rows must contain 1..24 rows")
    columns = [_text(v, facts, "column", False) for v in columns]
    clean_rows = []
    for row in rows:
        if not isinstance(row, list) or len(row) != len(columns):
            _error("every row must match the column count")
        clean_rows.append([_text(v, facts, "cell") for v in row])
    if sum(len(v) for r in [columns, *clean_rows] for v in r) > 32000:
        _error("table text exceeds 32000 characters")
    for key in ("banded", "compact"):
        if key in item and type(item[key]) is not bool:
            _error(key + " must be boolean")
    variant = item.get("title_variant", "primary")
    if not isinstance(variant, str) or variant not in {"primary", "white", "blue"}:
        _error("title_variant must be primary, white or blue")
    if "table_style" in item:
        from presentation_ui_styles import TABLE_STYLE_VARIANTS
        ts = item["table_style"]
        if not isinstance(ts, str) or ts.strip().lower() not in TABLE_STYLE_VARIANTS:
            _error(f"table_style must be one of {sorted(TABLE_STYLE_VARIANTS)}")
    if "highlight_column" in item and item["highlight_column"] is not None:
        hc = item["highlight_column"]
        if type(hc) is not int or not 0 <= hc < len(columns):
            _error("highlight_column must be a valid zero-based column index")
    weights = item.get("column_weights", [1] * len(columns))
    if not isinstance(weights, list) or len(weights) != len(columns):
        _error("column_weights must match columns")
    weights = [_number(v, "column weight", .001) for v in weights]
    if any(w > 10000 for w in weights):
        _error("column weight exceeds 10000")
    gantt = item.get("gantt")
    if "gantt" in item and not isinstance(gantt, dict):
        _error("gantt must be an object")
    if item.get("compact") and gantt is None:
        _error("compact typography is restricted to an explicit Gantt table")
    if gantt is not None:
        if set(gantt) - {"column", "start", "end", "intervals", "milestones", "axis_unit"} or not {"column", "start", "end"} <= set(gantt):
            _error("gantt requires column/start/end and intervals or milestones")
        if not isinstance(gantt.get("axis_unit", "auto"), str) or gantt.get("axis_unit", "auto") not in {"auto", "day", "week", "month", "quarter"}:
            _error("gantt.axis_unit must be auto/day/week/month/quarter")
        col = gantt["column"]
        if type(col) is not int or not 0 <= col < len(columns):
            _error("gantt.column must address a real zero-based column")
        if any(row[col].strip() for row in clean_rows):
            _error("Gantt timeline cells must be empty; labels belong in another column")
        gantt = {**gantt, "start": _text(gantt["start"], facts, "gantt.start"), "end": _text(gantt["end"], facts, "gantt.end")}
        start, end = _day(gantt["start"], "gantt.start"), _day(gantt["end"], "gantt.end") + 1
        if start >= end:
            _error("Gantt end must not precede start")
        # The displayed calendar domain is derived from the same data as the
        # geometry; an authored heading cannot silently replace the real scale.
        columns[col] += "\n" + gantt["start"] + " — " + gantt["end"] + " (inclusive)"
        values = gantt.get("intervals", [])
        if not isinstance(values, list) or len(values) > 96:
            _error("gantt.intervals must contain at most 96 intervals")
        intervals = []
        palette_roles = describe_palette("classic")["roles"]
        for interval in values:
            if not isinstance(interval, dict) or set(interval) - {"id", "row", "start", "end", "stroke_dash", "start_marker", "end_marker", "color_role"}:
                _error("unsupported interval fields")
            if not {"id", "row", "start", "end"} <= set(interval):
                _error("interval needs id/row/start/end")
            if not isinstance(interval["id"], str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", interval["id"]):
                _error("interval id must be stable")
            row = interval["row"]
            if type(row) is not int or not 0 <= row < len(clean_rows):
                _error("interval.row must address a real body row")
            interval = {**interval, "start": _text(interval["start"], facts, "interval.start"), "end": _text(interval["end"], facts, "interval.end")}
            a, b = _day(interval["start"], "interval.start"), _day(interval["end"], "interval.end") + 1
            if not start <= a < b <= end:
                _error("interval must be ordered and inside the inclusive calendar domain")
            for key, allowed, default in (("stroke_dash", {"solid", "dash", "dot"}, "solid"),
                                           ("start_marker", {"none", "circle", "arrow"}, "circle"),
                                           ("end_marker", {"none", "circle", "arrow"}, "circle")):
                value = interval.get(key, default)
                if not isinstance(value, str) or value not in allowed:
                    _error("invalid interval " + key)
            role = interval.get("color_role", "primary")
            if not isinstance(role, str) or role not in palette_roles:
                _error("interval color_role must resolve in classic")
            intervals.append({**interval, "ordinal_start": a, "ordinal_end_exclusive": b})
        if len({v["id"] for v in intervals}) != len(intervals):
            _error("interval ids must be unique")
        for row in range(len(clean_rows)):
            ordered = sorted((v for v in intervals if v["row"] == row), key=lambda v: v["ordinal_start"])
            if any(a["ordinal_end_exclusive"] > b["ordinal_start"] for a, b in zip(ordered, ordered[1:])):
                _error("overlapping intervals need separate rows; implicit overlay tracks are unsupported")
        raw_milestones = gantt.get("milestones", [])
        if not isinstance(raw_milestones, list) or len(raw_milestones) > 96 or not (raw_milestones or intervals):
            _error("gantt needs intervals or milestones; at most 96 of each")
        milestones = []
        for value in raw_milestones:
            if not isinstance(value, dict) or set(value) - {"id", "row", "date", "color_role"} or not {"id", "row", "date"} <= set(value):
                _error("milestone accepts exactly id/row/date and optional color_role")
            if not isinstance(value["id"], str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*", value["id"]):
                _error("milestone id must be stable")
            if type(value["row"]) is not int or not 0 <= value["row"] < len(clean_rows):
                _error("milestone.row must address a real body row")
            day = _text(value["date"], facts, "milestone.date")
            ordinal = _day(day, "milestone.date")
            if not start <= ordinal < end:
                _error("milestone date must be inside the inclusive domain")
            role = value.get("color_role", "primary")
            if not isinstance(role, str) or role not in palette_roles:
                _error("milestone color_role must resolve in classic")
            milestones.append({**value, "date": day, "ordinal": ordinal})
        ids = [v["id"] for v in [*intervals, *milestones]]
        if len(set(ids)) != len(ids):
            _error("interval and milestone ids must be unique")
        gantt = {**gantt, "ordinal_start": start, "ordinal_end_exclusive": end, "intervals": intervals, "milestones": milestones}
    return columns, clean_rows, [PARAGRAPH_ALIGNMENTS[value] for value in alignments], gantt


def _column_geometry(item, rows, size, header_size, family, padding, width):
    """Measure preferences, then use the existing bounded flex allocator."""
    from text_measure import measure_text, _protected_units
    from presentation_layout import _distribute
    count = len(rows[0])
    constraints = item.get("column_constraints", [{} for _ in range(count)])
    if not isinstance(constraints, list) or len(constraints) != count:
        _error("column_constraints must contain one object per column")
    if "column_weights" in item and "column_constraints" in item:
        _error("column_weights and column_constraints are alternative width contracts")
    lows, preferred, highs, fixed, demands = [], [], [], [], []
    for col, constraint in enumerate(constraints):
        if not isinstance(constraint, dict) or set(constraint) - {"width", "min_width", "max_width"}:
            _error("column constraints accept width/min_width/max_width only")
        minimum, ideal = size * 2 + padding * 2, size * 2 + padding * 2
        for row_index, row in enumerate(rows):
            fs, weight = (header_size, "700") if row_index == 0 else (size, "400")
            for line in row[col].split("\n"):
                options = {"size": fs, "family": family, "weight": weight}
                ideal = max(ideal, measure_text(line, **options) + 2 * padding)
                # Consume the same protected units used by the shared wrapper.
                minimum = max(minimum, max((measure_text(unit, **options) for unit in _protected_units(line)), default=0) + 2 * padding)
        low = max(minimum, _number(constraint.get("min_width", 0), "min_width"))
        high = _number(constraint["max_width"], "max_width", .001) if "max_width" in constraint else math.inf
        is_fixed = "width" in constraint
        if is_fixed:
            chosen = _number(constraint["width"], "column width", .001)
            if chosen + .01 < low or chosen > high + .01:
                _error("fixed column width violates measured minimum or declared bounds")
            low = high = chosen
        if low > high + .01:
            _error("column max_width is below its measured or declared minimum")
        lows.append(low); highs.append(high); preferred.append(max(low, min(high, ideal))); fixed.append(is_fixed)
        demands.append({"measured_minimum": minimum, "unwrapped_preferred": ideal,
                        "minimum": low, "maximum": None if math.isinf(high) else high, "fixed": is_fixed})
    if "column_weights" in item:
        weights = item["column_weights"]
        minimum_width = max(low / weight for low, weight in zip(lows, weights)) * sum(weights)
        tot_low = sum(lows)
        available = max(minimum_width, 640) if width is None else _number(width, "width", .001)
        if available + .01 < tot_low:
            bottleneck_i = max(range(len(lows)), key=lambda idx: lows[idx] / weights[idx])
            _error(
                f"available width {available:g}px is below measured column minimum {tot_low:g}px "
                f"(bottleneck col[{bottleneck_i}] needs >={lows[bottleneck_i]:.0f}px; shorten cell text or widen split ratio)"
            )
        if available + .01 < minimum_width:
            # Auto-solve via exact water-filling projection onto {s_i >= low_i, sum(s_i) = available}
            # preserving author column_weights ratios on all non-bottleneck columns instead of crashing.
            pinned: dict[int, float] = {}
            free = list(range(len(lows)))
            rem = available
            while free:
                w_sum = sum(weights[i] for i in free) or 1.0
                newly_pinned = [i for i in free if rem * weights[i] / w_sum < lows[i] - 1e-6]
                if not newly_pinned:
                    break
                for i in newly_pinned:
                    pinned[i] = lows[i]
                    rem -= lows[i]
                free = [i for i in free if i not in pinned]
            w_sum = sum(weights[i] for i in free) or 1.0
            sizes = [pinned[i] if i in pinned else rem * weights[i] / w_sum for i in range(len(lows))]
            minimum_width = tot_low
            mode = "weights_waterfill"
        else:
            sizes = [available * weight / sum(weights) for weight in weights]
            mode = "weights"
    else:
        minimum_width = sum(lows)
        available = max(minimum_width, min(sum(preferred), 640)) if width is None else _number(width, "width", .001)
        if available + .01 < minimum_width:
            _error(f"available width {available:g}px is below measured column minimum {minimum_width:g}px")
        sizes = _distribute(preferred, lows, highs, [0 if f else p for f,p in zip(fixed,preferred)],
                            [0 if f else 1 for f in fixed], available, {"id": item["id"]}, "table.columns", "x")
        mode = "content"
    return sizes, minimum_width, {"mode": mode, "allocated_width": available, "columns": demands,
                                  "unused_width": max(0, available-sum(sizes))}


def _paragraphs(measured, line_height, gap, align="ctr"):
    starts = set(measured["paragraph_starts"])
    return [{"text": text, "align": align, "line_spacing_percent": line_height * 100,
             "space_before_px": 0, "space_after_px": gap if i+1 in starts else 0}
            for i, text in enumerate(measured["lines"])]


def _native_height(paragraphs, font_size):
    from svg_to_pptx.native_objects.table import _table_text_height_emu
    from svg_to_pptx.drawingml.utils import font_px_to_hpt, px_to_emu
    xml = "".join('<a:p><a:pPr><a:lnSpc><a:spcPct val="' + str(round(p["line_spacing_percent"]*1000)) +
                  '"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="' +
                  str(round(p["space_after_px"]*.75*100)) + '"/></a:spcAft></a:pPr><a:r><a:rPr sz="' +
                  str(font_px_to_hpt(font_size)) + '"/></a:r></a:p>' for p in paragraphs)
    return _table_text_height_emu(xml) / px_to_emu(1)


def measure_table(item, facts, tokens, width=None):
    from presentation_svg import runtime_helpers
    columns, body, alignments, gantt = _resolved(item, facts)
    values = palette_style(tokens, "table")
    minimum = values["dense_gantt_font_px"] if item.get("compact") else values["minimum_font_px"]
    size = _number(item.get("font_size", minimum), "font_size", minimum)
    if size > 96:
        _error("font_size exceeds 96px")
    family = item.get("font_family", tokens["font"]["families"]["body"])
    if not isinstance(family, str) or not family.strip() or len(family) > 256:
        _error("font_family must be a nonempty font-family string of at most 256 characters")
    line_height = _number(item.get("line_height", 1.2), "line_height", 1)
    gap = _number(item.get("paragraph_gap", 0), "paragraph_gap")
    pad = _number(item.get("padding", values["padding_px"]), "padding")
    row_min = _number(item.get("row_min_height", values["row_min_height_px"]), "row_min_height")
    if line_height > 4 or gap > 96 or pad > 128 or row_min > 1024:
        _error("line_height/paragraph_gap/padding/row_min_height exceeds supported bounds")
    helpers = runtime_helpers()
    widths, min_width, allocation = _column_geometry(item, [columns, *body], size, max(size,values["header_font_px"]), family, pad, width)
    width = sum(widths)
    axis = None
    if gantt:
        usable = widths[gantt["column"]] - 2 * pad
        domain = gantt["ordinal_end_exclusive"] - gantt["ordinal_start"]
        min_interval_width = classic_style("diagram")["line_width_px"]
        if any(usable * (v["ordinal_end_exclusive"] - v["ordinal_start"]) / domain < min_interval_width for v in gantt["intervals"]):
            _error("date interval is narrower than its stroke; narrow the date domain or widen the timeline")
    if gantt:
        from presentation_table_axis import measure_calendar_axis
        axis_style = resolve_text_style(tokens, "body", {"font_family": family, "font_size": max(size, values["header_font_px"]),
            "weight": 400, "line_height": line_height, "paragraph_gap": 0})
        try:
            axis = measure_calendar_axis(gantt["start"], gantt["end"], usable, axis_style, helpers,
                                         granularity=gantt.get("axis_unit", "auto"))
        except ValueError as exc:
            _error(str(exc))
    title = _text(item["title"], facts, "title", False) if "title" in item else None
    table_rows = ([[title] + [""] * (len(columns)-1)] if title else []) + [columns] + body
    from svg_to_pptx.drawingml.utils import px_to_emu
    # Native proportional row quantization can round a row down by one EMU.
    # Reserve two EMU before export so the padding limiter never trims it.
    native_rounding_room = 2 / px_to_emu(1)
    empty = {"lines":[""], "paragraph_starts":[0]}
    # One common single-line baseline: title/header/body share the largest
    # declared font, including compact Gantt with 12pt headings and 9pt body.
    base_size = max(size, values["header_font_px"], values["title_font_px"] if title else 0)
    base_height = max(row_min, base_size * line_height + 2 * pad, _native_height(_paragraphs(empty,line_height,gap),base_size) + 2 * pad + native_rounding_room)
    cells, heights = [], []
    for r, row in enumerate(table_rows):
        title_row = title is not None and r == 0
        header = r == (1 if title else 0)
        font_size = max(size, values["title_font_px"] if title_row else values["header_font_px"] if header else size)
        height = base_height * (values["title_body_height_ratio"] if title_row else 1)
        row_cells = []
        for c, text in enumerate(row):
            if title_row and c:
                continue
            cell_width = width if title_row else widths[c]
            style = resolve_text_style(tokens, "body", {"font_family": family, "font_size": font_size,
                  "weight": 700 if title_row or header else 400, "line_height": line_height, "paragraph_gap": gap})
            try:
                measured = measure_text_block(text, cell_width - 2 * pad, style, helpers)
            except ValueError as exc:
                _error(str(exc))
            align = "ctr" if title_row else alignments[c]
            paragraphs = _paragraphs(measured, line_height, gap, align)
            native_height = _native_height(paragraphs, font_size)
            height = max(height, measured["height"] + 2 * pad, native_height + 2 * pad + native_rounding_room)
            row_cells.append({"row": r, "column": c, "text": text, "width": cell_width, "font_size": font_size,
                              "bold": title_row or header, "measurement": measured, "paragraphs": paragraphs,
                              "native_minimum_text_height": native_height})
            if align != "ctr":
                row_cells[-1]["align"] = align
        if header and axis:
            height += axis["height"]
            row_cells[gantt["column"]]["vertical_anchor"] = "top"
        heights.append(height)
        cells.extend(row_cells)
    body_start = 2 if title else 1
    y = 0
    for r, height in enumerate(heights):
        for cell in (v for v in cells if v["row"] == r):
            c = cell["column"]
            cell["frame"] = [sum(widths[:c]), y, cell["width"], height]
        y += height
    return {"component": "table", "width": width, "natural_height": y, "minimum_height": y,
            "preferred_height": y, "maximum_height": None, "minimum_width": min_width,
            "preferred_width": max(min_width, min(sum(widths),640)), "measurement": "shared-renderer-formulas", "unit": "px",
            "metrics": {"column_widths": widths, "row_heights": heights, "body_start": body_start,
                        "base_row_height": base_height, "cells": cells, "gantt": gantt, "column_allocation": allocation,
                        "font_family": family, "padding": pad, "title": title, "font_size": size, "axis": axis,
                        "line_height": line_height, "paragraph_gap": gap, "row_min_height": row_min}}


def lower_table(item, facts, canvas, tokens):
    from presentation_svg import frame
    x, y, width, allocated_height = frame(item.get("frame"), item["id"], canvas)
    result = measure_table(item, facts, tokens, width)
    height, metrics, style = result["natural_height"], result["metrics"], palette_style(tokens, "table")
    width = result["width"]
    if height > allocated_height + .01:
        _error(f"requires {height:.3f}px height, available {allocated_height:.3f}px; no shrinking or truncation")
    palette = tokens.get("color", {}).get("palette") or describe_palette("classic")
    from presentation_ui_styles import resolve_table_cell_style
    from presentation_ui_diagrams import _tint
    table_style_name = str(item.get("table_style") or "default").strip().lower()
    hi_col = item.get("highlight_column")
    accent_hex = (palette.get("roles") or {}).get("secondary") or "#0077C8"
    accent_soft_hex = _tint(accent_hex, 0.90)
    total_rows = len(metrics["row_heights"])
    rows = [[""] * len(metrics["column_widths"]) for _ in metrics["row_heights"]]
    cells = copy.deepcopy(metrics["cells"])
    for cell in cells:
        r, c = cell["row"], cell["column"]
        is_title = metrics["title"] is not None and r == 0
        is_header = (r == metrics["body_start"] - 1) and not is_title
        variant = item.get("title_variant", "primary")
        fill, ink, borders = resolve_table_cell_style(
            table_style_name,
            row_idx=r,
            col_idx=c,
            total_rows=total_rows,
            body_start=metrics["body_start"],
            is_title=is_title,
            is_header=is_header,
            title_variant=variant,
            banded=item.get("banded", True),
            highlight_column=hi_col,
            base_style=style,
            accent_hex=accent_hex,
            accent_soft_hex=accent_soft_hex,
            custom_skin=tokens.get("_custom_skin") if isinstance(tokens, dict) else None,
        )
        raw = {"paragraphs": copy.deepcopy(cell["paragraphs"]),
               "font_size": cell["font_size"], "bold": cell["bold"], "align": cell.get("align", "ctr"), "valign": cell.get("vertical_anchor", "middle"),
               "fill": fill, "color": ink, "padding": metrics["padding"], "borders": borders}
        if is_title:
            raw["col_span"] = len(rows[0])
        rows[r][c] = raw
        cell.update(fill=fill, color=ink, borders=borders)
        cell["frame"][0] += x
        cell["frame"][1] += y
    payload = {"schema": "how-to-report.semantic-table.v2", "name": item["id"], "x": x, "y": y,
               "width": width, "height": height, "header_rows": 0, "strict_grid": True,
               "column_widths": metrics["column_widths"], "row_heights": metrics["row_heights"], "rows": rows,
               "style": {"font_family": metrics["font_family"], "font_size": metrics["font_size"], "border_width": 0,
                         "body_fill": style["body_fill"], "body_text": style["text_color"], "padding": metrics["padding"], "valign": "middle"}}
    overlays, milestones, axis_report = [], [], None
    gantt = metrics["gantt"]
    if gantt:
        diagram = palette_style(tokens, "diagram")
        col = gantt["column"]
        left = x + sum(metrics["column_widths"][:col]) + metrics["padding"]
        usable = metrics["column_widths"][col] - 2 * metrics["padding"]
        domain = gantt["ordinal_end_exclusive"] - gantt["ordinal_start"]
        for interval in gantt["intervals"]:
            r = metrics["body_start"] + interval["row"]
            center = y + sum(metrics["row_heights"][:r]) + metrics["row_heights"][r] / 2
            a = left + usable * (interval["ordinal_start"] - gantt["ordinal_start"]) / domain
            b = left + usable * (interval["ordinal_end_exclusive"] - gantt["ordinal_start"]) / domain
            overlays.append({"id": item["id"] + "-interval-" + interval["id"], "from": [a, center], "to": [b, center],
                             "stroke": palette["roles"][interval.get("color_role", "primary")], "stroke_width": diagram["line_width_px"],
                             "stroke_dash": interval.get("stroke_dash", "solid"), "start_marker": interval.get("start_marker", "circle"),
                             "end_marker": interval.get("end_marker", "circle"), "dates": {"start": interval["start"], "end": interval["end"]}})
        for milestone in gantt["milestones"]:
            r = metrics["body_start"] + milestone["row"]
            center = y + sum(metrics["row_heights"][:r]) + metrics["row_heights"][r] / 2
            point_x = left + usable * (milestone["ordinal"] + .5 - gantt["ordinal_start"]) / domain
            milestones.append({"id": item["id"]+"-milestone-"+milestone["id"], "point": [point_x, center],
                "radius": min(3,usable/4), "color": palette["roles"][milestone.get("color_role", "primary")],
                "date": milestone["date"], "date_precision": "day", "placement": "day-center"})
        header_row = metrics["body_start"]-1
        axis_report = {**copy.deepcopy(metrics["axis"]), "origin": [left,
            y+sum(metrics["row_heights"][:header_row+1])-metrics["axis"]["height"]-metrics["padding"]]}
    report = {"contract": "0.1", "frame": [x, y, width, height], "allocated_frame": list(item["frame"]),
              "column_widths": metrics["column_widths"], "row_heights": metrics["row_heights"], "cells": cells,
              "base_row_height": metrics["base_row_height"], "body_start": metrics["body_start"],
              "title_body_base_ratio": style["title_body_height_ratio"], "padding": metrics["padding"],
              "column_allocation": metrics["column_allocation"], "font_family": metrics["font_family"],
              "line_height": metrics["line_height"], "paragraph_gap": metrics["paragraph_gap"],
              "native_paragraphs": "measured physical lines; original text and paragraph starts retained per cell",
              "gantt_domain": {"start": gantt["start"], "end": gantt["end"], "end_inclusive": True} if gantt else None,
              "overlays": overlays, "milestones": milestones, "axis": axis_report, "quality": "not_assessed", "measurement": "shared DrawingML estimator; host rendering requires observation"}
    return {"id": item["id"], "type": "table", "frame": [x, y, width, height], "table_payload": payload,
            "metadata": {**copy.deepcopy(item.get("metadata", {})), "component": "table", "component_contract": "0.1",
                         "component_frame": list(item["frame"]), "table_report": report},
            **{key: copy.deepcopy(item[key]) for key in ("source_ref", "content_ref", "relation_ref") if key in item}}


def render_table(renderer, item):
    """Internal scene adapter; fallback and a:tbl consume the same measured cells."""
    from presentation_svg import svg_node
    payload, report = item["table_payload"], item["metadata"]["table_report"]
    # Runtime checks the same finite native grammar used by native export.
    from svg_to_pptx.native_objects.table import _validate_table_payload
    _validate_table_payload(copy.deepcopy(payload))
    root = svg_node("g", {**renderer.identity(item), "data-pptx-bounds": " ".join(str(v) for v in report["frame"])})
    marker = svg_node("g", {"id": item["id"] + "-native", "data-pptx-replace-with": "table",
                            "data-pptx-bounds": " ".join(str(v) for v in report["frame"])}, root)
    svg_node("metadata", {"type": "application/json"}, marker).text = json.dumps(payload, ensure_ascii=False)
    family = payload["style"]["font_family"]
    for cell in report["cells"]:
        x, y, width, height = cell["frame"]
        svg_node("rect", {"x": x, "y": y, "width": width, "height": height, "fill": cell["fill"]}, marker)
        border_segs = (
            ("top", x, y, x + width, y),
            ("bottom", x, y + height, x + width, y + height),
            ("left", x, y, x, y + height),
            ("right", x + width, y, x + width, y + height),
        )
        for side, x1, y1, x2, y2 in border_segs:
            b = cell["borders"].get(side) or {"style": "none"}
            if b.get("style") != "none":
                svg_node("line", {"x1": x1, "x2": x2, "y1": y1, "y2": y2,
                                  "stroke": b["color"], "stroke-width": b["width"]}, marker)
        measurement = cell["measurement"]
        anchor, text_x = {"l": ("start", x + report["padding"]),
                          "ctr": ("middle", x + width / 2),
                          "r": ("end", x + width - report["padding"])}[cell.get("align", "ctr")]
        for line, baseline in zip(measurement["lines"], measurement["baselines"]):
            if line:
                svg_node("text", {"x": text_x, "y": y+(report["padding"] if cell.get("vertical_anchor")=="top" else (height-measurement["height"])/2)+baseline,
                                   "font-family": family, "font-size": cell["font_size"], "font-weight": 700 if cell["bold"] else 400,
                                   "fill": cell["color"], "text-anchor": anchor}, marker).text = line
    from svg_to_pptx.native_objects.fallback_hash import stamp_native_fallback_baseline
    stamp_native_fallback_baseline(marker, document_root=root)
    renderer_tokens = getattr(renderer, "tokens", None)
    diagram = palette_style(renderer_tokens, "diagram")
    table_style = palette_style(renderer_tokens, "table")
    for overlay in report["overlays"]:
        a, b = overlay["from"], overlay["to"]
        attrs = {"id": overlay["id"], "x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1],
                 "stroke": overlay["stroke"], "stroke-width": overlay["stroke_width"]}
        dash = diagram["dash_patterns"][overlay["stroke_dash"]]
        if dash:
            attrs["stroke-dasharray"] = " ".join(map(str, dash))
        svg_node("line", attrs, root)
        for key, point, direction in (("start_marker", a, -1), ("end_marker", b, 1)):
            # A marker is real finite geometry, outside the native-table replacement.
            radius = min(3, (b[0]-a[0])/4)
            if overlay[key] == "circle":
                svg_node("circle", {"id": overlay["id"]+"-"+key, "cx": point[0], "cy": point[1], "r": radius, "fill": overlay["stroke"]}, root)
            elif overlay[key] == "arrow":
                points = [(point[0], point[1]), (point[0]-direction*radius*2, point[1]-radius), (point[0]-direction*radius*2, point[1]+radius)]
                svg_node("polygon", {"id": overlay["id"]+"-"+key, "points": " ".join(f"{x},{y}" for x,y in points), "fill": overlay["stroke"]}, root)
    for marker in report["milestones"]:
        mx, my = marker["point"]; radius = marker["radius"]
        svg_node("polygon", {"id": marker["id"], "points": " ".join(f"{a},{b}" for a,b in
                 [(mx,my-radius),(mx+radius,my),(mx,my+radius),(mx-radius,my)]), "fill": marker["color"]}, root)
    axis = report["axis"]
    if axis:
        ox, oy = axis["origin"]
        stroke = table_style["rule_color"]
        svg_node("line", {"id":item["id"]+"-axis", "x1":ox,"x2":ox+axis["width"],
                 "y1":oy+axis["height"],"y2":oy+axis["height"],"stroke":stroke,"stroke-width":1},root)
        for index,tick in enumerate(axis["ticks"]):
            svg_node("line", {"id":item["id"]+f"-tick-{index}","x1":ox+tick["x"],"x2":ox+tick["x"],
                     "y1":oy+tick["y1"],"y2":oy+tick["y2"],"stroke":stroke,"stroke-width":1},root)
        for index,segment in enumerate(axis["segments"]):
            lx,ly,lw,lh = segment["label_frame"]
            for line,baseline in zip(segment["measurement"]["lines"],segment["measurement"]["baselines"]):
                svg_node("text", {"id":item["id"]+f"-axis-label-{index}", "x":ox+lx+lw/2,"y":oy+ly+baseline,
                    "font-family":axis["style"]["font_family"],"font-size":axis["style"]["font_size"],
                    "font-weight":axis["style"]["weight"],"fill":table_style["text_color"],"text-anchor":"middle"},root).text=line
    return root
