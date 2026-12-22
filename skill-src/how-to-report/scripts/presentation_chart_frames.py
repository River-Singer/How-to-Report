#!/usr/bin/env python3
"""Layer 2 — Decoupled Coordinate Frames for HTR Charts (CartesianFrame & FlowFrame).

Separates coordinate-frame geometry and label gutter allocation from statistical
transforms (Layer 1) and SVG drawing (Layer 3):
  1. `CartesianFrame`: independent X/Y axis bounds (`x_axis_min/max`, `y_axis_min/max`)
     and clean human-readable tick synthesis (eliminating X/Y collisions on histograms).
  2. `FlowFrame`: dedicated Sankey gutter & label frame decoupled from Cartesian XY
     margins, with smart 2-line Latin/English label wrapping and duplicate-number
     suppression so outer labels never crush into center ribbons.

Pure Python 3.10+ standard library only (imports `text_measure` for exact glyph widths).
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Callable, Sequence


_NICE_STEPS = (1.0, 2.0, 2.5, 5.0, 10.0)


@dataclass(frozen=True)
class CartesianFrame:
    """Explicit decoupled X and Y domain bounds for Cartesian charts."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float
    y_ticks: tuple[float, ...]


def nice_axis_bounds(
    low: float,
    high: float,
    *,
    tick_count: int = 5,
    integer: bool = False,
    explicit_min: float | None = None,
    explicit_max: float | None = None,
) -> tuple[float, float, tuple[float, ...]]:
    """Compute clean human-readable axis bounds and evenly spaced nice ticks."""
    lo = float(explicit_min) if explicit_min is not None else float(low)
    hi = float(explicit_max) if explicit_max is not None else float(high)
    if hi <= lo:
        hi = lo + (1.0 if integer else 1.0)
    target_intervals = max(2, min(8, int(tick_count) - 1))
    raw_step = (hi - lo) / target_intervals
    mag = 10.0 ** math.floor(math.log10(max(1e-12, raw_step)))
    step = mag
    for cand in _NICE_STEPS:
        if cand * mag >= raw_step - 1e-12:
            step = cand * mag
            break
    if integer and step < 1.0:
        step = 1.0
    nice_lo = lo if explicit_min is not None else math.floor(lo / step) * step
    nice_hi = hi if explicit_max is not None else math.ceil(hi / step) * step
    if nice_hi <= nice_lo:
        nice_hi = nice_lo + step
    ticks: list[float] = []
    cur = nice_lo
    guard = 0
    while cur <= nice_hi + step * 1e-6 and guard < 20:
        val = round(cur, 8)
        if integer:
            val = float(int(round(val)))
        if not ticks or abs(val - ticks[-1]) > 1e-9:
            ticks.append(val)
        cur += step
        guard += 1
    if explicit_max is not None and ticks and ticks[-1] < nice_hi - step * 0.25:
        ticks.append(round(nice_hi, 8))
    return nice_lo, nice_hi, tuple(ticks)


def build_cartesian_frame(
    x_low: float,
    x_high: float,
    y_low: float,
    y_high: float,
    options: dict | None = None,
    *,
    integer_y: bool = False,
) -> CartesianFrame:
    """Build decoupled X/Y bounds honoring `x_axis_min/max` & `y_axis_min/max` independently."""
    opts = options if isinstance(options, dict) else {}
    x_min = float(opts["x_axis_min"]) if "x_axis_min" in opts else float(x_low)
    x_max = float(opts["x_axis_max"]) if "x_axis_max" in opts else float(x_high)
    if x_max <= x_min:
        x_max = x_min + 1.0
    y_exp_min = float(opts["y_axis_min"]) if "y_axis_min" in opts else None
    y_exp_max = float(opts["y_axis_max"]) if "y_axis_max" in opts else None
    y_lo, y_hi, y_ticks = nice_axis_bounds(
        y_low, y_high, tick_count=5, integer=integer_y, explicit_min=y_exp_min, explicit_max=y_exp_max
    )
    return CartesianFrame(x_min=x_min, x_max=x_max, y_min=y_lo, y_max=y_hi, y_ticks=y_ticks)


@dataclass(frozen=True)
class FlowFrame:
    """Dedicated Sankey geometry frame decoupled from Cartesian XY margins."""

    plot_left: float
    plot_right: float
    plot_top: float
    plot_bottom: float
    left_gutter: float
    right_gutter: float
    outer_left: bool
    outer_right: bool
    font_size: float
    node_label_lines: dict[str, list[str]]

    @property
    def plot_width(self) -> float:
        return max(40.0, self.plot_right - self.plot_left)

    @property
    def plot_height(self) -> float:
        return max(40.0, self.plot_bottom - self.plot_top)


def _label_already_embeds_value(label: str, val: float) -> bool:
    """Detect if author already wrote the node's numeric quantity in its label (avoid 'Pro 7,200 / 7,200 席')."""
    if not label:
        return False
    nums = [m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", label)]
    for raw in nums:
        try:
            if abs(float(raw) - float(val)) <= max(1e-6, abs(float(val)) * 0.005):
                return True
        except ValueError:
            continue
    return False


def _wrap_compact_two_lines(label: str, max_w: float, measure_fn: Callable[[str], float]) -> list[str]:
    """Split a long English/Latin or bilingual node label cleanly into at most 2 balanced lines."""
    text = str(label or "").strip()
    if not text or measure_fn(text) <= max_w:
        return [text]
    words = text.split()
    if len(words) >= 2:
        best: tuple[float, list[str]] | None = None
        for idx in range(1, len(words)):
            l1 = " ".join(words[:idx])
            l2 = " ".join(words[idx:])
            w_max = max(measure_fn(l1), measure_fn(l2))
            if best is None or w_max < best[0]:
                best = (w_max, [l1, l2])
        if best is not None:
            return best[1]
    # Fallback midpoint split for long unspaced strings
    mid = max(1, len(text) // 2)
    return [text[:mid].strip(), text[mid:].strip()]


def compute_flow_frame(
    *,
    box_x: float,
    box_y: float,
    box_w: float,
    box_h: float,
    title_present: bool,
    has_stage_labels: bool,
    base_font_size: float,
    font_family: str,
    font_weight: str,
    nodes: Sequence[dict],
    node_values: dict[str, float],
    levels: dict[int, list[str]],
    n_cols: int,
    total_flow: float,
    show_values: bool,
    show_pct: bool,
    unit: str,
    fmt_value_fn: Callable[[float, str], str],
) -> FlowFrame:
    """Compute a decoupled Sankey FlowFrame with explicit outer gutters and smart 2-line wrapping.

    Reclaims wasted Cartesian left/bottom margins and adapts outer gutters & 2-line Latin
    wrapping before ever collapsing outer labels into the center ribbon corridor.
    """
    from text_measure import measure_text

    def _build_lines(two_line: bool, max_lbl_w: float | None, fs: float) -> dict[str, list[str]]:
        bold_kw = {"size": fs, "family": font_family, "weight": "700"}
        out: dict[str, list[str]] = {}
        for nd in nodes:
            nid = nd["id"]
            lbl = str(nd["label"])
            val = float(node_values[nid])
            already_has_num = _label_already_embeds_value(lbl, val)
            if show_values and not already_has_num:
                val_txt = fmt_value_fn(val, unit)
                if two_line:
                    if show_pct:
                        pct = (val / max(1e-9, total_flow)) * 100.0
                        pct_txt = f"{pct:.0f}%" if pct >= 9.95 else f"{pct:.1f}%"
                        sub_txt = f"{val_txt} · {pct_txt}"
                    else:
                        sub_txt = val_txt
                    out[nid] = [lbl, sub_txt]
                else:
                    out[nid] = [f"{lbl} ({val_txt})"]
            else:
                if max_lbl_w is not None and two_line:
                    out[nid] = _wrap_compact_two_lines(
                        lbl, max_lbl_w, lambda s: measure_text(s, **bold_kw)
                    )
                else:
                    out[nid] = [lbl]
        return out

    def _measure_map(lines_map: dict[str, list[str]], fs: float) -> tuple[float, float]:
        bold_kw = {"size": fs, "family": font_family, "weight": "700"}
        reg_kw = {"size": fs, "family": font_family, "weight": str(font_weight)}
        def _w(nid: str) -> float:
            lns = lines_map[nid]
            if len(lns) == 1:
                return measure_text(lns[0], **bold_kw)
            return max(measure_text(lns[0], **bold_kw), measure_text(lns[1], **reg_kw))
        left_w = max((_w(nid) for nid in levels.get(0, [])), default=0.0)
        right_w = max((_w(nid) for nid in levels.get(n_cols - 1, [])), default=0.0)
        return left_w, right_w

    eff_fs = max(12.0, float(base_font_size))
    max_outer_frac = 0.31 if n_cols == 2 else 0.25
    edge_pad = 10.0
    min_span = max(130.0, (n_cols - 1) * 95.0)

    # First try single-line unless unit/pct requested; auto-upgrade to 2-line when outer labels crowd
    use_two_line = bool(show_values and (unit or show_pct))
    lines_map = _build_lines(use_two_line, None, eff_fs)
    max_left_w, max_right_w = _measure_map(lines_map, eff_fs)

    if not use_two_line and ((max_left_w + 14.0) > box_w * 0.22 or (max_right_w + 14.0) > box_w * 0.22):
        use_two_line = True
        lines_map = _build_lines(True, box_w * max_outer_frac - 14.0, eff_fs)
        max_left_w, max_right_w = _measure_map(lines_map, eff_fs)

    # If English/Latin labels still slightly exceed outer gutter, step down modestly to 11.5px and wrap
    if ((max_left_w + 14.0) > box_w * max_outer_frac or (max_right_w + 14.0) > box_w * max_outer_frac) and eff_fs > 11.5:
        eff_fs = max(11.5, eff_fs - 1.5)
        lines_map = _build_lines(True, box_w * max_outer_frac - 14.0, eff_fs)
        max_left_w, max_right_w = _measure_map(lines_map, eff_fs)

    outer_left = (max_left_w + 14.0) <= box_w * max_outer_frac
    outer_right = (max_right_w + 14.0) <= box_w * max_outer_frac
    left_gutter = (max_left_w + 14.0) if outer_left else edge_pad
    right_gutter = (max_right_w + 14.0) if outer_right else edge_pad

    if (box_w - left_gutter - right_gutter) < min_span:
        outer_left = False
        outer_right = False
        left_gutter = edge_pad
        right_gutter = edge_pad

    plot_left = box_x + left_gutter
    plot_right = box_x + box_w - right_gutter
    # Decoupled vertical bounds: reclaim Cartesian bottom axis margin (3*size -> 0.8*size)
    top_margin = eff_fs * (2.6 if title_present else 0.7)
    plot_top = box_y + top_margin + (eff_fs * 2.0 if has_stage_labels else 0.0)
    plot_bottom = box_y + box_h - max(10.0, eff_fs * 0.85)

    return FlowFrame(
        plot_left=plot_left,
        plot_right=plot_right,
        plot_top=plot_top,
        plot_bottom=plot_bottom,
        left_gutter=left_gutter,
        right_gutter=right_gutter,
        outer_left=outer_left,
        outer_right=outer_right,
        font_size=eff_fs,
        node_label_lines=lines_map,
    )
