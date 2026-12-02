"""Bounded calendar axis measured with the same text metrics as table cells."""
from __future__ import annotations

import copy
from datetime import date
import math
import re

from presentation_typography import measure_text_block
from report_ppt import TemplateInputError


GRANULARITIES = ("day", "week", "month", "quarter")
MAX_SEGMENTS = 512
_AFTER_LAST_DAY = date.max.toordinal() + 1


def _fail(message):
    raise TemplateInputError("table calendar axis: " + message)


def _day(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        _fail(field + " must be an ISO calendar date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        _fail(field + ": " + str(exc))


def _number(value, field, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
        _fail(f"{field} must be finite in [{minimum}, {maximum}]")
    return float(value)


def _period_start(value, unit):
    if unit == "day":
        return value.toordinal()
    if unit == "week":
        return value.toordinal() - value.weekday()
    month = value.month if unit == "month" else ((value.month - 1) // 3) * 3 + 1
    return date(value.year, month, 1).toordinal()


def _next_period(start, unit):
    if unit in {"day", "week"}:
        return min(start + (1 if unit == "day" else 7), _AFTER_LAST_DAY)
    value = date.fromordinal(start)
    index = value.year * 12 + value.month - 1 + (1 if unit == "month" else 3)
    year, month = divmod(index, 12)
    return date(year, month + 1, 1).toordinal() if year <= date.max.year else _AFTER_LAST_DAY


def _label(start, unit):
    value = date.fromordinal(start)
    if unit == "day":
        return value.isoformat()
    if unit == "week":
        year, week, _ = value.isocalendar()
        return f"{year:04d}-W{week:02d}"
    if unit == "month":
        return f"{value.year:04d}-{value.month:02d}"
    return f"{value.year:04d} Q{(value.month - 1) // 3 + 1}"


def _periods(first, after, unit):
    cursor = _period_start(date.fromordinal(first), unit)
    result = []
    while cursor < after:
        if len(result) == MAX_SEGMENTS:
            return None
        following = _next_period(cursor, unit)
        result.append((cursor, following, max(first, cursor), min(after, following)))
        cursor = following
    return result


def measure_calendar_axis(start, end, width, style, helpers, *, granularity="auto"):
    """Measure complete period labels on a real inclusive calendar domain.

    Geometry is local to the usable timeline column. Each calendar period has
    a label and boundary ticks; partial edge periods are clipped to the domain.
    Only text ink is clamped inside the axis, never date coordinates. Auto tries
    day, ISO Monday week, month, then quarter. No period label is silently
    skipped, and an explicit unit that cannot fit fails instead of changing it.
    The caller positions this axis using the final measured header/cell frame.
    """
    first, last = _day(start, "start"), _day(end, "end")
    if last < first:
        _fail("end must not precede start")
    first, after = first.toordinal(), last.toordinal() + 1
    width = _number(width, "width", .001, 1000000)
    if not isinstance(granularity, str) or granularity not in ("auto", *GRANULARITIES):
        _fail("granularity must be auto, day, week, month or quarter")
    if not isinstance(style, dict):
        _fail("style must be a resolved text style")
    style = copy.deepcopy(style)
    size = _number(style.get("font_size"), "font_size", .001, 96)
    _number(style.get("line_height"), "line_height", 1, 10)
    _number(style.get("paragraph_gap"), "paragraph_gap", 0, 1000)
    family, weight = style.get("font_family"), style.get("weight")
    if not isinstance(family, str) or not family.strip() or type(weight) is not int or weight not in {400, 700}:
        _fail("style requires font_family and resolved weight 400 or 700")
    # Insets belong to the containing cell. Axis labels have their own measured
    # geometry and must not apply the cell padding twice.
    style.update(insets=[0, 0, 0, 0], align="center", vertical_anchor="top")
    from text_measure import measure_text

    gap, tick_length = max(4.0, size / 2), max(3.0, size / 4)
    measurements = {}
    attempts = []
    for unit in GRANULARITIES if granularity == "auto" else (granularity,):
        periods = _periods(first, after, unit)
        if periods is None:
            attempts.append({"granularity": unit, "fits": False, "reason": "period_budget", "maximum_periods": MAX_SEGMENTS})
            continue
        segments, previous_right, failure = [], None, None
        for natural_start, natural_after, left_day, right_day in periods:
            label = _label(natural_start, unit)
            if label not in measurements:
                text_width = measure_text(label, size=size, family=family, weight=str(weight))
                measurement = measure_text_block(label, max(text_width + .1, .1), style, helpers)
                if measurement["lines"] != [label]:
                    _fail("calendar label unexpectedly wrapped")
                measurements[label] = measurement
            measurement = measurements[label]
            text_width, text_height = measurement["widths"][0], measurement["height"]
            if not all(math.isfinite(v) and v >= 0 for v in (text_width, text_height)):
                _fail("text measurement is not finite")
            x1 = (left_day - first) / (after - first) * width
            x2 = (right_day - first) / (after - first) * width
            ink_left = max(0.0, min((x1 + x2 - text_width) / 2, width - text_width))
            if text_width > width + .01:
                failure = "label_exceeds_axis_width"
                break
            if previous_right is not None and ink_left < previous_right + gap - .01:
                failure = "labels_overlap_or_lack_gap"
                break
            previous_right = ink_left + text_width
            segments.append({"period_start": date.fromordinal(natural_start).isoformat(),
                             "period_end": date.fromordinal(natural_after - 1).isoformat(),
                             "visible_start": date.fromordinal(left_day).isoformat(),
                             "visible_end": date.fromordinal(right_day - 1).isoformat(),
                             "ordinal_start": left_day, "ordinal_end_exclusive": right_day,
                             "partial": left_day != natural_start or right_day != natural_after,
                             "x1": x1, "x2": x2, "label": label,
                             "label_frame": [ink_left, 0.0, text_width, text_height],
                             "measurement": copy.deepcopy(measurement)})
        attempts.append({"granularity": unit, "period_count": len(periods), "fits": failure is None,
                         "reason": failure or "all_labels_fit"})
        if failure:
            continue
        height = max(segment["label_frame"][3] for segment in segments) + gap + tick_length
        ticks = [{"ordinal": day, "x": (day - first) / (after - first) * width,
                  "y1": height - tick_length, "y2": height, "domain_boundary": day in {first, after}}
                 for day in [first, *(segment["ordinal_end_exclusive"] for segment in segments)]]
        return {"contract": "0.1", "start": start, "end": end, "end_inclusive": True,
                "ordinal_start": first, "ordinal_end_exclusive": after, "width": width,
                "height": height, "granularity": unit, "requested_granularity": granularity,
                "week_start": "Monday", "week_numbering": "ISO week year",
                "minimum_label_gap": gap, "tick_length": tick_length,
                "style": style, "segments": segments, "ticks": ticks, "attempts": attempts,
                "measurement": "shared text metrics; real calendar ordinal scale; no label skipping"}
    details = "; ".join(a["granularity"] + ": " + a["reason"] for a in attempts)
    _fail("no readable " + granularity + " axis fits; widen the timeline or narrow/split the date range (" + details + ")")
