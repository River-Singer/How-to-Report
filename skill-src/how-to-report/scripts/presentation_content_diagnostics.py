"""Observable page-content diagnostics; never a semantic or aesthetic score.

These observations are for the author/reviewer. They do not add slide text,
change geometry, infer business evidence, or certify the quality of a page.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET


VERSION = "0.4"
INTENTS = {"cover", "section", "summary", "analysis", "comparison", "process",
           "architecture", "decision", "appendix", "demo"}
SPARSE_REVIEW_INTENTS = {"analysis", "comparison", "decision"}
LOW_CONTENT_EXEMPT = {"cover", "section", "demo"}
HEURISTICS = {"large_topology_canvas_fraction": .30, "few_topology_nodes": 3,
              "few_topology_edges": 2, "few_body_text_blocks": 1}
OCCUPANCY_THRESHOLDS = {"low_content_fraction": .30, "large_chart_region_fraction": .16,
                        "few_chart_records": 4}


class _MeasurementSession:
    """Resolve trusted helpers lazily, once for one synchronous page analysis.

    Never retain this session across analyze_page calls: each new analysis must
    recheck module origins and required helpers through runtime_helpers().
    """

    def __init__(self):
        self._helpers = None
        self._measure_text = None

    @property
    def helpers(self):
        if self._helpers is None:
            from presentation_svg import runtime_helpers
            helpers = runtime_helpers()
            from text_measure import measure_text
            self._helpers, self._measure_text = helpers, measure_text
        return self._helpers

    @property
    def measure_text(self):
        self.helpers
        return self._measure_text


def validate_page_intent(page):
    """Optional for existing documents; no page role is guessed from its text."""
    if "intent" in page and (not isinstance(page["intent"], str) or page["intent"] not in INTENTS):
        raise ValueError(f"page {page.get('id')}: intent must be one of {sorted(INTENTS)}")
    config = page.get("content_diagnostics", {})
    if not isinstance(config, dict) or set(config) - {"region_node_id", "thresholds"}:
        raise ValueError("content_diagnostics accepts region_node_id and thresholds")
    if "region_node_id" in config and (not isinstance(config["region_node_id"], str) or not config["region_node_id"].strip()):
        raise ValueError("content_diagnostics.region_node_id must be a nonempty layout node ID")
    thresholds = config.get("thresholds", {})
    if not isinstance(thresholds, dict) or set(thresholds) - set(OCCUPANCY_THRESHOLDS):
        raise ValueError("content_diagnostics.thresholds contains unsupported fields")
    for key, value in thresholds.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"content_diagnostics.thresholds.{key} must be finite")
        if key == "few_chart_records":
            if type(value) is not int or not 1 <= value <= 1000:
                raise ValueError("few_chart_records must be an integer from 1 to 1000")
        elif not 0 <= value <= 1:
            raise ValueError(f"content_diagnostics.thresholds.{key} must be between zero and one")


def _rectangle_union_area_segtree(boxes):
    """PLE-M02-D: Exact O(n log n) sweep-line + coordinate-compressed coverage segment tree."""
    ys = sorted({v for _, y, _, h in boxes for v in (y, y + h)})
    if len(ys) < 2:
        return 0.0
    y_idx = {v: i for i, v in enumerate(ys)}
    m = len(ys) - 1
    count = [0] * (4 * m)
    covered = [0.0] * (4 * m)

    def update(node, l, r, ql, qr, delta):
        if ql >= r or qr <= l:
            return
        if ql <= l and r <= qr:
            count[node] += delta
        else:
            mid = (l + r) // 2
            update(node * 2, l, mid, ql, qr, delta)
            update(node * 2 + 1, mid, r, ql, qr, delta)
        if count[node] > 0:
            covered[node] = ys[r] - ys[l]
        elif r - l == 1:
            covered[node] = 0.0
        else:
            covered[node] = covered[node * 2] + covered[node * 2 + 1]

    events = []
    for x, y, w, h in boxes:
        yl, yr = y_idx[y], y_idx[y + h]
        events.append((x, 1, yl, yr))
        events.append((x + w, -1, yl, yr))
    events.sort(key=lambda e: e[0])
    area = 0.0
    prev_x = events[0][0]
    for x, delta, yl, yr in events:
        if x > prev_x:
            area += (x - prev_x) * covered[1]
            prev_x = x
        update(1, 0, m, yl, yr, delta)
    return area


def rectangle_union_area(rectangles):
    """Exact union of axis-aligned rectangles, avoiding overlap double counting.

    PLE-M02-D adaptive gate: uses O(n log n) segment-tree sweep when len(boxes) >= 96
    and lightweight sweep below 96 (respecting microbenchmark crossover).
    """
    boxes = [r for r in rectangles if r[2] > 0 and r[3] > 0]
    if not boxes:
        return 0.0
    if len(boxes) >= 96:
        return _rectangle_union_area_segtree(boxes)
    xs = sorted({v for x, _, w, _ in boxes for v in (x, x + w)})
    area = 0.
    for left, right in zip(xs, xs[1:]):
        spans = sorted((y, y + h) for x, y, w, h in boxes if x < right and x + w > left)
        length = 0.
        lower = upper = None
        for start, end in spans:
            if upper is None or start > upper:
                if upper is not None:
                    length += upper - lower
                lower, upper = start, end
            else:
                upper = max(upper, end)
        if upper is not None:
            length += upper - lower
        area += (right - left) * length
    return area


def max_empty_rectangle_compressed(rectangles, bounds):
    """PLE-M06: Exact Maximum Empty Rectangle (MER) on coordinate-compressed grid via monotonic stack O(PQ).

    Args:
        rectangles: iterable of (x, y, w, h) occupied boxes.
        bounds: (bx, by, bw, bh) enclosing region.
    Returns:
        (area, [rx, ry, rw, rh]) of the largest axis-aligned empty rectangle inside bounds.
    """
    bx, by, bw, bh = [float(v) for v in bounds]
    if bw <= 0 or bh <= 0:
        return 0.0, [bx, by, 0.0, 0.0]
    bx2, by2 = bx + bw, by + bh
    clipped = []
    xs_set = {bx, bx2}
    ys_set = {by, by2}
    for x, y, w, h in rectangles:
        if w <= 0 or h <= 0:
            continue
        x1, y1 = max(bx, float(x)), max(by, float(y))
        x2, y2 = min(bx2, float(x) + float(w)), min(by2, float(y) + float(h))
        if x2 > x1 and y2 > y1:
            clipped.append((x1, y1, x2, y2))
            xs_set.add(x1); xs_set.add(x2)
            ys_set.add(y1); ys_set.add(y2)
    xs = sorted(xs_set)
    ys = sorted(ys_set)
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx <= 0 or ny <= 0:
        return 0.0, [bx, by, 0.0, 0.0]
    x_idx = {v: i for i, v in enumerate(xs)}
    y_idx = {v: i for i, v in enumerate(ys)}
    # Direct slicing (no 2D difference array, honoring PLE-M06 negative finding!)
    occ = [[False] * nx for _ in range(ny)]
    for x1, y1, x2, y2 in clipped:
        c1, c2 = x_idx[x1], x_idx[x2]
        r1, r2 = y_idx[y1], y_idx[y2]
        for r in range(r1, r2):
            row = occ[r]
            for c in range(c1, c2):
                row[c] = True

    heights = [0.0] * nx
    best_area = 0.0
    best_rect = [bx, by, 0.0, 0.0]
    for r in range(ny):
        dy = ys[r + 1] - ys[r]
        row = occ[r]
        for c in range(nx):
            heights[c] = 0.0 if row[c] else (heights[c] + dy)
        # Monotonic increasing stack over pixel-weighted widths
        stack = []  # (start_col, height)
        for c in range(nx + 1):
            cur_h = heights[c] if c < nx else 0.0
            start_c = c
            while stack and stack[-1][1] > cur_h:
                prev_c, prev_h = stack.pop()
                w_px = xs[c] - xs[prev_c]
                cand_area = w_px * prev_h
                if cand_area > best_area:
                    best_area = cand_area
                    best_rect = [xs[prev_c], ys[r + 1] - prev_h, w_px, prev_h]
                start_c = prev_c
            if cur_h > 0.0:
                stack.append((start_c, cur_h))
    return round(best_area, 4), [round(v, 4) for v in best_rect]


# Empirical 6x4 spatial visual-density prior calibrated from REIP (23,072 curated PowerPoint slides;
# 18,455 train / 4,617 val split with zero slide leakage, train-vs-val JSD = 0.00036).
REIP_TARGET_VISUAL_PRIOR_6X4 = (
    0.0080, 0.0181, 0.0350, 0.0774, 0.0061, 0.0019,
    0.0167, 0.0674, 0.0506, 0.0790, 0.0615, 0.0135,
    0.0214, 0.1222, 0.0890, 0.1115, 0.0996, 0.0210,
    0.0073, 0.0200, 0.0166, 0.0299, 0.0192, 0.0072,
)
REIP_WHITESPACE_P25 = 0.2857
REIP_WHITESPACE_P50 = 0.3958
REIP_WHITESPACE_P75 = 0.5000


def _normalize_hex(color: str) -> str:
    raw = str(color or "").strip().lstrip("#")
    if len(raw) == 3 and all(ch in "0123456789abcdefABCDEF" for ch in raw):
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6 or not all(ch in "0123456789abcdefABCDEF" for ch in raw):
        raise ValueError(f"expected #RRGGBB hex color, got {color!r}")
    return "#" + raw.upper()


def _relative_luminance(hex_color: str) -> float:
    """WCAG 2.1 relative luminance in [0.0, 1.0] for an #RRGGBB color."""
    c = _normalize_hex(hex_color)
    vals = []
    for i in (1, 3, 5):
        s = int(c[i : i + 2], 16) / 255.0
        vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def wcag_contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Return WCAG 2.1 contrast ratio in [1.0, 21.0] between two hex colors."""
    from presentation_palette import contrast_ratio
    return round(float(contrast_ratio(_normalize_hex(fg_hex), _normalize_hex(bg_hex))), 4)


def composite_hex_over_bg(fg_hex: str, alpha: float, bg_hex: str) -> str:
    """Alpha-composite fg_hex at opacity alpha in [0,1] over opaque bg_hex."""
    a = max(0.0, min(1.0, float(alpha)))
    f = _normalize_hex(fg_hex)
    b = _normalize_hex(bg_hex)
    fr, fg, fb = int(f[1:3], 16), int(f[3:5], 16), int(f[5:7], 16)
    br, bg, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    r = round(a * fr + (1.0 - a) * br)
    g = round(a * fg + (1.0 - a) * bg)
    bl = round(a * fb + (1.0 - a) * bb)
    return f"#{r:02X}{g:02X}{bl:02X}"


def worst_case_scrim_contrast(
    text_hex: str,
    scrim_hex: str,
    scrim_opacity: float,
    *,
    bg_range: tuple[str, str] = ("#000000", "#FFFFFF"),
) -> float:
    """Worst-case WCAG contrast for text over a semi-opaque scrim above artwork in `bg_range`.

    Defaults to arbitrary opaque artwork (`#000000`..`#FFFFFF`). When exact underlying artwork
    bounds are known (e.g. engine-synthesized DDG glacier backdrop facets under the scrim),
    callers may pass `bg_range=(darkest_bg_hex, lightest_bg_hex)` so translucent multiply-feel
    glass scrims can remain richly see-through while still mathematically certifying WCAG AA/AAA.
    """
    t = _normalize_hex(text_hex)
    s = _normalize_hex(scrim_hex)
    bg_dark = _normalize_hex(bg_range[0])
    bg_light = _normalize_hex(bg_range[1])
    over_dark = composite_hex_over_bg(s, scrim_opacity, bg_dark)
    over_light = composite_hex_over_bg(s, scrim_opacity, bg_light)
    lt = _relative_luminance(t)
    l_lo = _relative_luminance(over_dark)
    l_hi = _relative_luminance(over_light)
    if min(l_lo, l_hi) - 1e-12 <= lt <= max(l_lo, l_hi) + 1e-12:
        return 1.0
    return min(wcag_contrast_ratio(t, over_dark), wcag_contrast_ratio(t, over_light))


def ensure_safe_scrim_opacity(
    text_hex: str,
    scrim_hex: str,
    requested_opacity: float = 0.88,
    *,
    min_contrast: float = 4.5,
    bg_range: tuple[str, str] = ("#000000", "#FFFFFF"),
) -> float:
    """Lift scrim_opacity when needed so worst-case contrast over `bg_range` meets `min_contrast`."""
    op = max(0.0, min(1.0, float(requested_opacity)))
    if worst_case_scrim_contrast(text_hex, scrim_hex, op, bg_range=bg_range) >= min_contrast:
        return round(op, 3)
    lo, hi = op, 1.0
    if worst_case_scrim_contrast(text_hex, scrim_hex, hi, bg_range=bg_range) < min_contrast:
        return 1.0
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        if worst_case_scrim_contrast(text_hex, scrim_hex, mid, bg_range=bg_range) >= min_contrast:
            hi = mid
        else:
            lo = mid
    return round(min(1.0, hi + 0.01), 3)


def _jsd_24(obs_bins, ref_bins):
    os_sum = sum(obs_bins)
    if os_sum <= 1e-12:
        return None
    rs_sum = sum(ref_bins) or 1.0
    div = 0.0
    for o, r in zip(obs_bins, ref_bins):
        p = o / os_sum
        q = r / rs_sum
        m = 0.5 * (p + q)
        if p > 1e-12 and m > 1e-12:
            div += 0.5 * p * math.log2(p / m)
        if q > 1e-12 and m > 1e-12:
            div += 0.5 * q * math.log2(q / m)
    return round(div, 4)


def compute_spatial_field_diagnostics(rectangles, bounds, *, template_id=None, block_ids=(), block_instances=None):
    """Advisory PLE-M06 spatial geometry telemetry: exact union coverage, MER empty ratio,
    centroid balance, REIP (23,072-slide) calibrated whitespace & 6x4 JSD prior, plus
    template-aware target_visual / per-instance reserved_negative_space / EDT Advisory."""
    bx, by, bw, bh = [float(v) for v in bounds]
    total_area = max(1e-9, bw * bh)
    union_area = rectangle_union_area(rectangles)
    mer_area, mer_rect = max_empty_rectangle_compressed(rectangles, bounds)
    # Area-weighted visual centroid & 6x4 spatial distribution of occupied boxes
    mass = 0.0
    cx_sum = 0.0
    cy_sum = 0.0
    bins_24 = [0.0] * 24
    for x, y, w, h in rectangles:
        if w <= 0 or h <= 0:
            continue
        x1, y1 = max(bx, float(x)), max(by, float(y))
        x2, y2 = min(bx + bw, float(x) + float(w)), min(by + bh, float(y) + float(h))
        if x2 > x1 and y2 > y1:
            a = (x2 - x1) * (y2 - y1)
            mass += a
            mx = (x1 + x2) * 0.5
            my = (y1 + y2) * 0.5
            cx_sum += a * mx
            cy_sum += a * my
            gx = min(5, max(0, int(((mx - bx) / max(1e-9, bw)) * 6)))
            gy = min(3, max(0, int(((my - by) / max(1e-9, bh)) * 4)))
            bins_24[gy * 6 + gx] += a
    if mass > 0:
        cx, cy = cx_sum / mass, cy_sum / mass
        dx = (cx - (bx + bw * 0.5)) / max(1e-9, bw * 0.5)
        dy = (cy - (by + bh * 0.5)) / max(1e-9, bh * 0.5)
        offset_norm = math.hypot(dx, dy)
    else:
        cx, cy, offset_norm = bx + bw * 0.5, by + bh * 0.5, 0.0
    cov_ratio = round(union_area / total_area, 4)
    ws_ratio = round(max(0.0, 1.0 - cov_ratio), 4)
    if ws_ratio < REIP_WHITESPACE_P25:
        band = "crowded_top_quartile"
    elif ws_ratio > 0.65:
        band = "sparse"
    else:
        band = "balanced"
    from presentation_visual_fields import compute_template_visual_field_advisory
    tpl_advisory = compute_template_visual_field_advisory(
        rectangles,
        bounds,
        bins_24,
        template_id=template_id,
        block_ids=block_ids,
        block_instances=block_instances,
    )
    return {
        "union_area_px2": round(union_area, 4),
        "coverage_ratio": cov_ratio,
        "whitespace_ratio": ws_ratio,
        "reip_crowding_band": band,
        "reip_spatial_jsd": _jsd_24(bins_24, REIP_TARGET_VISUAL_PRIOR_6X4),
        "max_empty_area_px2": mer_area,
        "max_empty_rect": mer_rect,
        "max_empty_ratio": round(mer_area / total_area, 4),
        "visual_centroid": [round(cx, 2), round(cy, 2)],
        "centroid_offset_norm": round(offset_norm, 4),
        "visual_field_advisory": tpl_advisory,
    }


def extract_page_visual_field(page, scene, canvas, *, layout_report=None):
    """Extract content leaf rectangles, template ID, and per-instance block frames from normal build/measure."""
    bounds = [0.0, 0.0, float(canvas[0]), float(canvas[1])]
    rectangles = []
    if isinstance(scene, dict):
        def _collect_rects(items):
            for it in items:
                if not isinstance(it, dict):
                    continue
                if it.get("opacity") == 0:
                    continue
                meta = it.get("metadata") if isinstance(it.get("metadata"), dict) else {}
                if meta.get("decorative") is True or it.get("role") == "editorial_backdrop" or meta.get("backdrop_scrim") is True:
                    continue
                kind = it.get("type")
                if kind == "group":
                    _collect_rects(it.get("children") or [])
                elif "frame" in it and isinstance(it["frame"], (list, tuple)) and len(it["frame"]) == 4:
                    # Exclude full-canvas background fills and invisible spacers
                    if kind == "shape" and it.get("role") == "decoration":
                        fx, fy, fw, fh = [float(v) for v in it["frame"]]
                        if fw >= canvas[0] * 0.96 and fh >= canvas[1] * 0.96:
                            continue
                        if str(it.get("fill") or "").lower() == "none" and str(it.get("stroke") or "").lower() == "none":
                            continue
                    box = _clip([float(v) for v in it["frame"]], canvas)
                    if box[2] > 0 and box[3] > 0:
                        rectangles.append(box)
        _collect_rects(scene.get("elements") or [])

    template_id = None
    tpl_obj = page.get("template") if isinstance(page, dict) else None
    if isinstance(tpl_obj, dict) and tpl_obj.get("family") and tpl_obj.get("variant"):
        template_id = f"design.{tpl_obj['family']}/{tpl_obj['variant']}"
    elif isinstance(page, dict) and isinstance(page.get("template_id"), str) and page["template_id"].strip():
        template_id = page["template_id"].strip()
    elif isinstance(page, dict) and isinstance(page.get("design"), str) and page["design"].strip():
        template_id = page["design"].strip()

    block_instances = []
    block_ids = []
    for node in ((layout_report or {}).get("nodes") or []):
        if not isinstance(node, dict):
            continue
        meta = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
        if template_id is None and isinstance(meta.get("template_design_id"), str) and meta["template_design_id"].strip():
            template_id = meta["template_design_id"].strip()
        bid = meta.get("ui_block_id")
        if isinstance(bid, str) and bid.strip():
            block_ids.append(bid.strip())
            frame = node.get("frame")
            if isinstance(frame, (list, tuple)) and len(frame) == 4:
                block_instances.append({
                    "instance_id": str(meta.get("ui_block_instance_id") or node.get("id") or bid),
                    "block_id": bid.strip(),
                    "frame": [float(v) for v in frame],
                })
    if not block_ids and isinstance(page, dict) and isinstance(page.get("blocks"), list):
        for blk in page["blocks"]:
            if isinstance(blk, dict) and isinstance(blk.get("block"), str):
                bname = blk["block"].removeprefix("ui.").strip()
                if bname not in {"split", "stack"}:
                    block_ids.append(bname)
                if template_id is None and bname == "template_design" and isinstance(blk.get("design"), str):
                    template_id = blk["design"].strip()

    return compute_spatial_field_diagnostics(
        rectangles,
        bounds,
        template_id=template_id,
        block_ids=block_ids,
        block_instances=block_instances or None,
    )


def _clip(rect, canvas):
    x, y, w, h = rect
    x2, y2 = min(canvas[0], x + w), min(canvas[1], y + h)
    x, y = max(0., x), max(0., y)
    return [x, y, max(0., x2 - x), max(0., y2 - y)]


def _rotated_bounds(rect, angle, center):
    if not angle:
        return rect
    x, y, w, h = rect
    radians = math.radians(angle)
    c, s = math.cos(radians), math.sin(radians)
    cx, cy = center
    points = [(cx + (px-cx)*c - (py-cy)*s, cy + (px-cx)*s + (py-cy)*c)
              for px, py in ((x, y), (x+w, y), (x+w, y+h), (x, y+h))]
    left, right = min(p[0] for p in points), max(p[0] for p in points)
    top, bottom = min(p[1] for p in points), max(p[1] for p in points)
    return [left, top, right-left, bottom-top]


def _text_region(item, facts, tokens, measurements=None):
    # The same role resolver and DrawingML estimator as SceneRenderer.text.
    from presentation_document import resolve_text
    from presentation_typography import measure_text_block, resolve_text_style
    role = item.get("role", "body")
    known = {*tokens["font"]["sizes"], *tokens["font"].get("textStyles", {})}
    resolved_role = role if role in known else "body"
    style = resolve_text_style(tokens, resolved_role, item.get("style"))
    runs = item.get("runs", [{"text": item.get("text", "")}])
    text = "".join(resolve_text(run["text"], facts) for run in runs)
    if not text.strip():
        return None
    style["weight"] = max(resolve_text_style(tokens, resolved_role,
                          {"weight": run.get("weight", style["weight"])})["weight"] for run in runs)
    x, y, w, h = item["frame"]
    left, top, right, bottom = style["insets"]
    measurements = measurements if measurements is not None else _MeasurementSession()
    measurement = measure_text_block(text, w-left-right, style, measurements.helpers)
    width, height = max(measurement["widths"], default=0), measurement["height"]
    dx = {"left": 0, "center": (w-left-right-width)/2, "right": w-left-right-width}[style["align"]]
    dy = {"top": 0, "middle": (h-top-bottom-height)/2, "bottom": h-top-bottom-height}[style["vertical_anchor"]]
    rectangle = _rotated_bounds([x+left+dx, y+top+dy, width, height], item.get("rotation", 0), (x+w/2, y+h/2))
    line_rectangles = []
    for line, line_width, baseline in zip(measurement["lines"], measurement["widths"], measurement["baselines"]):
        if not line.strip():
            continue
        offset = {"left": 0, "center": (w-left-right-line_width)/2,
                  "right": w-left-right-line_width}[style["align"]]
        line_rectangles.append(_rotated_bounds(
            [x+left+offset, y+top+dy+baseline-style["font_size"]*.8, line_width, style["font_size"]*1.05],
            item.get("rotation", 0), (x+w/2, y+h/2)))
    return {"id": item["id"], "role": role, "resolved_role": resolved_role, "role_fallback": role not in known,
            "text": text, "line_count": len(measurement["lines"]),
            "font_size_px": round(float(style["font_size"]), 2),
            "line_height": round(float(style["line_height"]), 3),
            "paragraph_gap_px": round(float(style.get("paragraph_gap", 0)), 2),
            "rectangle": [round(v, 4) for v in rectangle],
            "line_rectangles": [[round(v, 4) for v in r] for r in line_rectangles]}


def _intersection(rect, region):
    x, y = max(rect[0], region[0]), max(rect[1], region[1])
    return [x, y, max(0., min(rect[0]+rect[2], region[0]+region[2])-x),
            max(0., min(rect[1]+rect[3], region[1]+region[3])-y)]


def _region(page, canvas, layout_report):
    identifier = page.get("content_diagnostics", {}).get("region_node_id")
    if identifier is None:
        return [0., 0., *canvas], "canvas"
    nodes = (layout_report or {}).get("nodes", [])
    matches = [node for node in nodes if node.get("id") == identifier]
    if len(matches) != 1:
        raise ValueError(f"content_diagnostics.region_node_id: no unique solved node {identifier!r}")
    region = _clip(matches[0]["frame"], canvas)
    if region[2] * region[3] <= 0:
        raise ValueError("content_diagnostics region has no visible area")
    return region, "layout_node:" + identifier


def _ring_rectangles(plot, hole):
    """Midpoint strip approximation; no chart-frame or hole counted as marks."""
    radius = min(plot["width"], plot["height"])/2
    cx, cy = plot["x"]+plot["width"]/2, plot["y"]+plot["height"]/2
    inner = radius * hole/100
    count = 128
    step = 2*radius/count
    rectangles = []
    for index in range(count):
        y = cy-radius+index*step
        dy = y+step/2-cy
        outer_x = math.sqrt(max(0., radius*radius-dy*dy))
        inner_x = math.sqrt(max(0., inner*inner-dy*dy))
        if inner_x:
            rectangles.extend([[cx-outer_x, y, outer_x-inner_x, step], [cx+inner_x, y, outer_x-inner_x, step]])
        else:
            rectangles.append([cx-outer_x, y, 2*outer_x, step])
    return rectangles


def _rendered_line_box(node, measurements):
    text = "".join(node.itertext())
    if not text.strip():
        return None
    size = float(node.get("font-size", 12))
    width = measurements.measure_text(text, size=size, family=node.get("font-family", "Arial"),
                                      weight=node.get("font-weight", "400"))
    x, y = float(node.get("x", 0)), float(node.get("y", 0))
    x -= {"middle": width/2, "end": width}.get(node.get("text-anchor"), 0)
    return [x, y-size*.8, width, size*1.05]


def _chart_content(item, svg_index, measurements=None):
    """Read this build's actual classic Chart fallback, not a second chart layout."""
    node = svg_index.get(item["id"])
    if node is None or node.get("transform"):
        return None
    metadata = next((child for child in node if child.tag.rsplit("}", 1)[-1] == "metadata"), None)
    if metadata is None:
        # The registered basic bar/column assets emit direct SVG marks, without
        # the native Chart JSON payload. Other asset geometries stay unknown.
        kind = str(item.get("asset", "")).removeprefix("chart.")
        if kind not in {"bar", "column"}:
            return None
        payload = dict(zip(("x", "y", "width", "height"), item["frame"]))
        plot = None
    else:
        payload = json.loads(metadata.text)
        kind, plot = payload.get("type"), payload.get("plot_area")
        if kind not in {"pie", "doughnut", "bar", "column"} or not isinstance(plot, dict):
            return None
    rectangles = []
    if kind in {"pie", "doughnut"}:
        rectangles.extend(_ring_rectangles(plot, payload.get("hole_size", 0)))
    measurements = measurements if measurements is not None else _MeasurementSession()
    for child in node:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "rect":
            rect = [float(child.get(key, 0)) for key in ("x", "y", "width", "height")]
            # Only the rendered chart/plot surfaces are excluded; marks and legend keys remain.
            surfaces = [[payload[key] for key in ("x", "y", "width", "height")]]
            if plot is not None:
                surfaces.append([plot[key] for key in ("x", "y", "width", "height")])
            if any(all(abs(a-b) < .01 for a, b in zip(rect, surface)) for surface in surfaces):
                continue
            if child.get("fill", "none") != "none":
                rectangles.append(rect)
        elif tag == "text":
            box = _rendered_line_box(child, measurements)
            if box is not None:
                rectangles.append(box)
    return rectangles


def _table_content(item, svg_index, measurements):
    # render_table positions the lines used by the native cells. The parent
    # also contains any separate calendar labels and interval/milestone marks.
    root = svg_index.get(item["id"])
    if root is None or root.find("./{*}g[@data-pptx-replace-with='table']") is None:
        return [], "rendered native table cells unavailable"
    rectangles = []
    for line in root.iterfind(".//{*}text"):
        box = _rendered_line_box(line, measurements)
        if box is not None:
            rectangles.append(box)
    if not rectangles:
        return [], "rendered native table text unavailable"
    if item.get("metadata", {}).get("table_report", {}).get("gantt_domain"):
        return rectangles, "Gantt interval and milestone geometry is not measured"
    return rectangles, None


def _occupancy(page, scene, texts, canvas, layout_report, rendered_svg, measurements=None):
    region, source = _region(page, canvas, layout_report)
    area = region[2]*region[3]
    thresholds = {**OCCUPANCY_THRESHOLDS, **page.get("content_diagnostics", {}).get("thresholds", {})}
    result = {"region": region, "region_source": source, "region_area": area,
              "thresholds": thresholds, "semantic_quality": "not_assessed",
              "method": "union of estimated text-line rectangles including direct canvas labels, native table cell lines, rendered classic-chart marks and topology node envelopes; circle marks use 128 midpoint strips",
              "limits": "Not pixel ink or information value. Text uses shared font estimates; rotated text and topology use enclosing rectangles. Backgrounds, decoration, chart grids and unclassified shape paths are excluded."}
    if scene is None:
        return {**result, "status": "not_assessable", "allocated_fraction": None,
                "estimated_content_fraction": None, "estimated_blank_fraction": None,
                "unknown_visual_ids": [page["id"]]}
    measurements = measurements if measurements is not None else _MeasurementSession()
    svg_root = ET.fromstring(rendered_svg) if isinstance(rendered_svg, (str, bytes)) else rendered_svg
    svg_index = {node.get("id"): node for node in svg_root.iter() if node.get("id")} if svg_root is not None else {}
    allocated, content, unknown, chart_observations = [], [], [], []
    chart_contexts = {}
    allocations, text_rectangles, chart_rectangles, topology_rectangles = [], [], [], []
    table_rectangles, canvas_text_rectangles = [], []
    text_index = {text["id"]: text for text in texts}

    def allocate(identifier, kind, rectangle):
        allocated.append(rectangle)
        visible = _intersection(rectangle, region)
        if visible[2]*visible[3] > 0:
            allocations.append({"id": identifier, "kind": kind, "rectangle": rectangle,
                                "region_fraction": round(visible[2]*visible[3]/area, 6)})

    def visit(items, component_frame=None):
        for item in items:
            meta = item.get("metadata", {})
            meta = meta if isinstance(meta, dict) else {}
            if item.get("opacity") == 0 or meta.get("decorative") is True:
                continue
            kind = item.get("type")
            box = item.get("frame")
            visible_box = (_rotated_bounds(box, item.get("rotation", 0),
                           (box[0]+box[2]/2, box[1]+box[3]/2)) if box else None)
            current_component = meta.get("component_frame", component_frame)
            if "component_frame" in meta:
                allocate(item["id"], "component", meta["component_frame"])
                if meta.get("component") in {"partition", "comparison"}:
                    # These data components lower to ordinary shapes, not chart
                    # objects. Their text remains measurable below, but excluding
                    # their marks must not certify a complete content estimate.
                    unknown.append({"id": item["id"], "frame": meta["component_frame"],
                        "reason": "shape-based data component marks not supported by occupancy estimator"})
            if kind in {"text", "chart", "image", "table", "canvas_svg"} and box:
                allocate(item["id"], kind, visible_box)
            topology = meta.get("topology_report")
            if isinstance(topology, dict):
                topology_rectangles.extend(r for boxes in topology.get("occupied_frames", {}).values() for r in boxes)
            if kind == "text" and item["id"] in text_index:
                text_rectangles.extend(text_index[item["id"]]["line_rectangles"])
            elif kind == "canvas_svg" and box:
                # Only flat labels emitted in slide coordinates are measurable
                # here. Paths and other unclassified marks may occupy the rest
                # of the slot. Neither a blank slot nor a full slot is assumed.
                group = svg_index.get(item["id"])
                if group is not None and not group.get("transform") and not item.get("rotation"):
                    for line in group:
                        if (line.tag.rsplit("}", 1)[-1] != "text" or line.get("transform") or len(line)
                                or line.get("opacity") == "0" or line.get("visibility") == "hidden"
                                or not all(line.get(k) for k in ("x", "y", "font-size"))):
                            continue
                        try:
                            rect = _rendered_line_box(line, measurements)
                        except ValueError:  # e.g. SVG lengths with units or per-character positions
                            continue
                        if rect:
                            canvas_text_rectangles.append(_intersection(rect, visible_box))
                unknown.append({"id": item["id"], "frame": visible_box,
                                "reason": "canvas SVG marks beyond direct text labels are not interpreted"})
            elif kind == "table":
                lines, reason = _table_content(item, svg_index, measurements)
                table_rectangles.extend(lines)
                if reason:
                    unknown.append({"id": item["id"], "frame": visible_box, "reason": reason})
            elif kind == "chart":
                if item.get("asset") and isinstance(item.get("data"), dict):
                    from presentation_chart_context import CONTEXT_KEYS
                    fields = {k: item["data"][k] for k in CONTEXT_KEYS if isinstance(item["data"].get(k), str)}
                    if fields:
                        chart_contexts[item["id"]] = fields
                marks = _chart_content(item, svg_index, measurements)
                if marks is None:
                    unknown.append({"id": item["id"], "frame": visible_box, "reason": "chart marks not supported by occupancy estimator"})
                else:
                    chart_rectangles.extend(marks)
                outer = current_component or box
                clipped = _intersection(outer, region)
                chart_observations.append({"id": item["id"], "supplied_record_count": _records(item),
                    "allocation_region_fraction": round(clipped[2]*clipped[3]/area, 6),
                    "allocation_source": "component_frame" if current_component else "chart_frame",
                    "mark_estimate": "available" if marks is not None else "unknown"})
            elif kind == "image":
                unknown.append({"id": item["id"], "frame": visible_box, "reason": "image interior is not interpreted"})
            if kind == "group":
                visit(item.get("children", []), current_component)

    visit(scene.get("elements", []))
    if chart_contexts:
        from presentation_chart_context import context_locations
        locations = context_locations(svg_root, chart_contexts)
        for chart in chart_observations:
            if chart["id"] in locations:
                chart["context_text"] = locations[chart["id"]]
    content = text_rectangles + table_rectangles + chart_rectangles + topology_rectangles + canvas_text_rectangles
    def fraction(rectangles):
        return min(1., rectangle_union_area([_intersection(r, region) for r in rectangles])/area)
    known = fraction(content)
    unknown = [record for record in unknown if math.prod(_intersection(record["frame"], region)[2:]) > 0]
    upper = fraction(content+[record["frame"] for record in unknown])
    complete = not unknown
    result.update(status="complete_estimate" if complete else "partial", allocated_fraction=round(fraction(allocated), 6),
                  estimated_content_fraction=round(known, 6) if complete else None,
                  estimated_blank_fraction=round(1-known, 6) if complete else None,
                  known_content_fraction=round(known, 6), content_fraction_bounds=[round(known, 6), round(upper, 6)],
                  unknown_visual_ids=[record["id"] for record in unknown], unknown_visuals=unknown,
                  allocation_regions=allocations, estimated_text_line_fraction=round(fraction(text_rectangles), 6),
                  known_table_text_fraction=round(fraction(table_rectangles), 6),
                  known_canvas_svg_text_fraction=round(fraction(canvas_text_rectangles), 6),
                  known_chart_footprint_fraction=round(fraction(chart_rectangles), 6),
                  topology_node_envelope_fraction=round(fraction(topology_rectangles), 6),
                  charts=chart_observations)
    return result


def _records(chart):
    """Count supplied observations, not their inferred business importance."""
    data = chart.get("data", chart)
    series = data.get("series")
    if isinstance(series, list):
        return sum(len(s.get("values", s.get("points", []))) for s in series if isinstance(s, dict))
    for key in ("points", "ranges", "rows", "regions", "sites", "links", "paths"):
        if isinstance(data.get(key), list):
            return len(data[key])
    if isinstance(data.get("values"), list):
        return sum(len(row) if isinstance(row, list) else 1 for row in data["values"])
    return 0


def _svg_complexity(root):
    """Summarize emitted marks and text runs without expanding media or remeasuring fonts."""
    from presentation_measurement import _styles

    marks, commands, colors, sizes, weights, roles = (Counter() for _ in range(6))
    lines = []
    max_depth = connectors = media = effect_nodes = bold_runs = 0
    paint_tags = {"rect", "circle", "ellipse", "path", "line", "polyline", "polygon", "text", "image", "use"}

    def transparent(value):
        value = str(value).strip()
        return value.lower() in {"none", "transparent"} or bool(re.fullmatch(r"[+-]?(?:0+(?:\.0*)?|\.0+)%?", value))

    def style_for(node, inherited):
        style = _styles(node, inherited)
        if style.get("display") == "none" or style.get("visibility") in {"hidden", "collapse"} or transparent(style.get("opacity", 1)):
            return None
        return style

    def paint(style, field, default):
        value = style.get(field, default)
        if transparent(style.get(field + "-opacity", 1)) or transparent(value):
            return None
        return value.lower()

    def text_run(value, style):
        nonlocal bold_runs
        if value and value.strip() and paint(style, "fill", "black"):
            lines[-1] += len(value)
            colors[paint(style, "fill", "black")] += 1
            sizes[style.get("font-size", "16")] += 1
            weight = style.get("font-weight", "400")
            weights[weight] += 1
            if weight in {"bold", "bolder"} or weight.isdigit() and int(weight) >= 600:
                bold_runs += 1

    def spans(node, style):
        text_run(node.text, style)
        for child in node:
            if child.tag.rsplit("}", 1)[-1] == "tspan":
                child_style = style_for(child, style)
                if child_style is not None:
                    if any(key in child.attrib for key in ("y", "dy")):
                        lines.append(0)
                    spans(child, child_style)
            text_run(child.tail, style)

    def visit(node, inherited, depth):
        nonlocal max_depth, connectors, media, effect_nodes
        tag = node.tag.rsplit("}", 1)[-1]
        if node.get("data-pptx-layer") == "master" or node.get("id") in {"engine-background", "page-background"}:
            return
        style = style_for(node, inherited)
        if style is None:
            return
        if any(style.get(k, "none") != "none" for k in ("filter", "mask", "clip-path")):
            effect_nodes += 1
        if tag in {"svg", "g", "a"}:
            depth += tag == "g"
            max_depth = max(depth, max_depth)
            for child in node:
                visit(child, style, depth)
            return
        if tag not in paint_tags:
            return
        if tag == "text":
            start = len(lines)
            lines.append(0)
            spans(node, style)
            if not any(lines[start:]):
                return
            role = node.get("data-htr-text-role")
            if role:
                roles[role] += 1
        elif tag in {"image", "use"}:
            media += 1
        else:
            fill = None if tag == "line" else paint(style, "fill", "black")
            stroke = paint(style, "stroke", "none")
            if transparent(style.get("stroke-width", "1")):
                stroke = None
            if not fill and not stroke:
                return
            colors.update(color for color in (fill, stroke) if color)
            if tag == "path":
                commands.update(re.findall("[MLHVCSQTAZ]", node.get("d", "").upper()))
        marks[tag] += 1
        connectors += node.get("data-pptx-object") == "connector"

    visit(root, {}, 0)
    lengths = [n for n in lines if n]
    return {"marks": dict(marks), "path_commands": dict(commands), "max_group_depth": max_depth,
            "connector_marks": connectors, "opaque_interiors": media, "effect_nodes": effect_nodes,
            "text_lines": len(lengths), "text_characters": sum(lengths),
            "max_line_characters": max(lengths, default=0), "line_length_histogram": dict(sorted(Counter(lengths).items())),
            "text_role_counts": dict(roles), "paint_use_counts": dict(colors), "font_size_run_counts": dict(sizes),
            "font_weight_run_counts": dict(weights), "emphasized_weight_runs": bold_runs}


def _complexity_profile(page, scene, svg, layout_report, observations, occupancy, canvas):
    """Keep the seven observations separate and identify the evidence surface of each."""
    from presentation_measurement import _paint_candidates

    svg_metrics = _svg_complexity(svg) if svg is not None else {}
    scene_kinds = Counter()
    atoms = []
    def frames(items):
        for item in items:
            if item.get("opacity") == 0:
                continue
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            if (item.get("role") == "editorial_backdrop"
                    or meta.get("backdrop_scrim") is True
                    or (item.get("role") == "decoration" and str(item.get("id", "")).endswith("--scrim--surface"))):
                continue
            kind = item["type"]
            scene_kinds[kind] += 1
            if kind == "group":
                frames(item.get("children", []))
            elif "frame" in item:
                x, y, w, h = item["frame"]
                box = _clip(_rotated_bounds(item["frame"], item.get("rotation", 0), (x+w/2, y+h/2)), canvas)
                if box[2] and box[3]:
                    atoms.append({"id": item["id"], "order": len(atoms), "bounds": box})
    frame_overlap = None
    if scene is not None:
        frames(scene.get("elements", []))
        pairs, stats = _paint_candidates(atoms)
        samples = []
        for below, above_list in pairs.items():
            for above in above_list[:16-len(samples)]:
                samples.append({"below": atoms[below]["id"], "above": atoms[above]["id"]})
            if len(samples) == 16:
                break
        frame_overlap = {"measured_leaf_frames": len(atoms), **stats, "examples": samples,
                         "scope": "Clipped expanded leaf frame intersections in paint order. A frame can contain blank space; pixel visibility is unmeasured."}
    nodes = (layout_report or {}).get("nodes")
    wireframe = (layout_report or {}).get("wireframe") or {}
    db = page.get("design_brief") or {}
    svg_status = "observed_svg" if svg is not None else "unavailable"
    line_centres = Counter()
    for text in observations.get("text_regions", []):
        for line_box in text["line_rectangles"]:
            x, y, w, h = _clip(line_box, canvas)
            if w and h:
                row = "top" if y + h / 2 < canvas[1] / 2 else "bottom"
                col = "left" if x + w / 2 < canvas[0] / 2 else "right"
                line_centres[f"{row}_{col}"] += 1
    return {
        "version": "0.1",
        "element_count": {"status": svg_status, "expanded_scene_types": dict(scene_kinds) if scene is not None else None,
            "svg_marks_by_tag": svg_metrics.get("marks"), "explicit_path_command_letters": svg_metrics.get("path_commands"),
            "unexpanded_images_or_uses": svg_metrics.get("opaque_interiors"), "effect_nodes": svg_metrics.get("effect_nodes"),
            "scope": "Emitted slide marks before clipping and compositing; source geometry/command counts describe editing structure. Media interiors and implicit path operations are unmeasured."},
        "relation_complexity": {"status": "observed" if scene is not None or svg is not None else "unavailable",
            "rendered_connector_marks": svg_metrics.get("connector_marks"),
            "topologies": [{k: topo[k] for k in ("id", "node_count", "edge_count")} for topo in observations.get("topologies", [])] if scene is not None else None,
            "wireframe_declared_relations": len(wireframe["relationships"]) if "relationships" in wireframe else None},
        "text_density": {"status": svg_status, **{k: svg_metrics.get(k) for k in
            ("text_lines", "text_characters", "max_line_characters", "line_length_histogram", "text_role_counts")},
            "scene_text_line_region_fraction": occupancy.get("estimated_text_line_fraction"),
            "scene_line_centres_by_canvas_quadrant": dict(line_centres) if scene is not None else None,
            "scope": "SVG nonblank lines (positioned tspan baselines), Unicode code points and author text roles. Media interiors excluded. Region coverage uses measured scene text only."},
        "contrast_structure": {"status": svg_status, **{k: svg_metrics.get(k) for k in
            ("paint_use_counts", "font_size_run_counts", "font_weight_run_counts", "emphasized_weight_runs")},
            "scope": "Fill/stroke occurrences and text run styles in rendered markup. Frequency does not establish perceived emphasis, pixel contrast or reader attention."},
        "spatial_depth": {"status": "observed" if scene is not None or svg is not None else "unavailable",
            "svg_group_depth": svg_metrics.get("max_group_depth"), "frame_overlap": frame_overlap,
            "paint_scopes": [{"node_id": n["node_id"], "type": n["type"], "child_order": n["child_order"], "paint_order": n["paint_order"]}
                             for n in nodes if "paint_order" in n] if nodes is not None else None},
        "motion_complexity": {"status": "not_assessed", "reason": "Static build diagnostics do not inspect PowerPoint timing or transitions."},
        "semantic_complexity": {"status": "not_assessed", "declared_job": page.get("job"),
            "declared_message_count": len(db["messages"]) if "messages" in db else None,
            "declared_relationship_ids": db.get("relationship_ids"),
            "reason": "Declared tasks and relationships do not measure audience comprehension or cognitive load."}}


def analyze_page(page, scene, tokens, facts=None, *, layout_report=None, rendered_svg=None, authored_page=None, copy_profile=None):
    """Inspect an already expanded, successfully rendered scene without edits."""
    from presentation_copy_budget import measure_body_geometry
    from presentation_audience_svg import svg_observations
    semantic_page = authored_page if isinstance(authored_page, dict) else page
    validate_page_intent(page)
    svg_root = ET.fromstring(rendered_svg) if rendered_svg else None
    facts = facts or {}
    canvas = (tokens["canvas"]["width"], tokens["canvas"]["height"])
    area = canvas[0] * canvas[1]
    intent = page.get("intent")
    result: dict = {"version": VERSION, "page_id": page["id"], "intent": intent,
              "job": page.get("job"), "semantic_quality": "not_assessed",
              "scope": "measured text rectangles and declared visual data/graph structure; not pixel ink density or information value",
              "heuristics": dict(HEURISTICS), "observations": {}, "warnings": []}
    result["audience_observations"] = (svg_observations(svg_root, semantic_page, copy_profile=copy_profile)
                                       if svg_root is not None else {"stage": "unmeasured", "blockers": []})
    result["rendered_svg_chars"] = result["audience_observations"].get("rendered_svg_chars")

    def record_layout_diagnostics():
        result["body_geometry"] = measure_body_geometry(
            semantic_page, layout_report, observations=result["observations"],
            occupancy=result["occupancy"], canvas=canvas,
        )
        result["visual_field"] = extract_page_visual_field(page, scene, canvas, layout_report=layout_report)
        result["attention_contract"] = compute_attention_contract(
            page, scene, result["observations"], result["occupancy"], canvas,
            layout_report=layout_report, authored_page=semantic_page, rendered_svg=rendered_svg,
        )

    def warn(code, ids, observation, question):
        result["warnings"].append({"code": code, "severity": "review", "object_ids": ids,
                                   "observation": observation, "review_question": question})

    if intent is None:
        warn("intent_not_declared", [page["id"]], "No page.intent was declared; page type was not inferred.",
             "Declare this page's purpose and review it against page.job before judging whether its whitespace is useful.")
    if scene is None:
        result.update(status="not_assessable", review_required=True)
        result["observations"] = {"reason": "This page has no expanded scene available; source/template interiors are not estimated from a container."}
        result["occupancy"] = _occupancy(page, scene, [], canvas, layout_report, svg_root)
        result["visual_complexity_profile"] = _complexity_profile(page, scene, svg_root, layout_report, result["observations"], result["occupancy"], canvas)
        record_layout_diagnostics()
        return result

    from presentation_document import resolve_value
    scene = resolve_value(scene, facts)
    measurements = _MeasurementSession()

    texts, charts, images, topologies, skipped = [], [], [], [], []

    def visit(items):
        for item in items:
            metadata = item.get("metadata", {})
            if item.get("opacity") == 0 or isinstance(metadata, dict) and metadata.get("decorative") is True:
                skipped.append(item["id"])
                continue
            topology = metadata.get("topology_report") if isinstance(metadata, dict) else None
            if isinstance(topology, dict):
                labels = [m["label"].strip() for m in topology.get("measurements", {}).values() if m.get("label", "").strip()]
                counts = Counter(labels)
                box = topology["bounds"]
                occupied = [r for rectangles in topology.get("occupied_frames", {}).values() for r in rectangles]
                topologies.append({"id": item["id"], "layout": topology["layout"],
                    "node_count": topology["node_count"], "edge_count": topology["edge_count"],
                    "allocated_rectangle": box, "allocated_canvas_fraction": round(box[2]*box[3]/area, 6),
                    "node_rectangle_union_canvas_fraction": round(rectangle_union_area([_clip(r, canvas) for r in occupied])/area, 6),
                    "repeated_labels": {label: count for label, count in counts.items() if count > 1},
                    "has_interior": "interior_bounds" in topology})
            kind = item.get("type")
            if kind == "text":
                region = _text_region(item, facts, tokens, measurements)
                if region is not None:
                    texts.append(region)
            elif kind == "chart":
                charts.append({"id": item["id"], "asset": item.get("asset", item.get("chart_type")),
                               "supplied_record_count": _records(item)})
            elif kind == "image":
                images.append({"id": item["id"], "content": "not_interpreted"})
            if kind == "group":
                visit(item.get("children", []))

    visit(scene.get("elements", []))
    body = [t for t in texts if t["role"] not in {"title", "hero", "chapter", "heading", "caption", "dataCaption"}]
    text_area = rectangle_union_area([_clip(t["rectangle"], canvas) for t in texts])
    result["observations"] = {"text_block_count": len(texts), "body_text_block_count": len(body),
        "text_rectangle_union_area": round(text_area, 4), "canvas_area": area,
        "text_rectangle_union_canvas_fraction": round(text_area/area, 6), "text_regions": texts,
        "data_visualizations": charts, "supplied_data_record_count": sum(c["supplied_record_count"] for c in charts),
        "images": images, "topologies": topologies, "excluded_invisible_or_declared_decorative": skipped,
        "excluded_geometry": "unlabelled shapes, connector paths, container backgrounds and chart frames are not counted as text content"}
    occupancy = _occupancy(page, scene, texts, canvas, layout_report, svg_root, measurements)
    result["occupancy"] = occupancy
    result["visual_complexity_profile"] = _complexity_profile(page, scene, svg_root, layout_report, result["observations"], occupancy, canvas)
    record_layout_diagnostics()
    if result["body_geometry"]["underfilled"]:
        warn("body_underfill", [page["id"]], result["body_geometry"],
             "Compare alternative layouts for the same evidence. A pinned source footer does not fill the body region. Keep intentional whitespace when it supports the message.")
    for chart in occupancy["charts"]:
        unresolved = [key for key, location in chart.get("context_text", {}).items()
                      if location in {"not_found", "not_measured"}]
        if unresolved:
            warn("chart_context_unconfirmed", [chart["id"]], {"fields": unresolved},
                 "Check the chart's unit, period and scope against the intended audience. "
                 "Use options.note for essential, disclosable context absent from the chart or caption.")
    # Surface any cropped annotated_illustration callout anchors recorded during editorial block lowering
    cropped_anchor_issues: list[dict] = []
    for node in ((layout_report or {}).get("nodes") or []):
        meta = node.get("metadata") if isinstance(node, dict) else None
        if isinstance(meta, dict) and isinstance(meta.get("annotated_illustration_diagnostics"), dict):
            diag_ai = meta["annotated_illustration_diagnostics"]
            if diag_ai.get("cropped_anchors"):
                cropped_anchor_issues.append({
                    "node_id": node.get("id"),
                    "fit": diag_ai.get("fit"),
                    "align": diag_ai.get("align"),
                    "cropped_anchors": diag_ai["cropped_anchors"],
                })
    if cropped_anchor_issues:
        result["observations"]["cropped_illustration_anchors"] = cropped_anchor_issues
        warn("cropped_illustration_anchor", [c["node_id"] or page["id"] for c in cropped_anchor_issues],
             f"{len(cropped_anchor_issues)} annotated_illustration block(s) contain callout anchor(s) cropped outside the visible artwork frame.",
             "Adjust fit ('contain'), align, or anchor coordinates so every leader target stays inside the visible illustration frame.")
    if occupancy["status"] == "partial":
        warn("measurement_incomplete", occupancy["unknown_visual_ids"],
             "Some visible chart, table, canvas SVG or image content is not supported by the footprint estimator; total content/blank fractions remain unknown.",
             "Inspect these objects in the rendered page. Do not read the known-only footprint or its estimated bounds as a complete blank-area measurement.")
    if intent not in LOW_CONTENT_EXEMPT:
        if occupancy["content_fraction_bounds"][1] < occupancy["thresholds"]["low_content_fraction"]:
            if occupancy["status"] == "partial":
                observation = (f"Even including all unresolved slots, the estimated footprint covers at most "
                               f"{occupancy['content_fraction_bounds'][1]:.1%} of {occupancy['region_source']}.")
            else:
                observation = (f"Estimated content occupies {occupancy['estimated_content_fraction']:.1%} of {occupancy['region_source']}; "
                               f"estimated blank area is {occupancy['estimated_blank_fraction']:.1%}.")
            warn("low_content_occupancy", [page["id"]],
                 observation,
                 "Review the page's agreed topic and required evidence. Could related information fit here or should this page be combined? Do not enlarge marks, add decoration or invent facts to meet a percentage.")
        for chart in occupancy["charts"]:
            if chart["allocation_region_fraction"] >= occupancy["thresholds"]["large_chart_region_fraction"] and chart["supplied_record_count"] <= occupancy["thresholds"]["few_chart_records"]:
                warn("large_chart_few_records", [chart["id"]], chart,
                     "This large chart/component presents few supplied values. Would a compact chart leave useful space for the rest of this page's topic? Record count is not information value.")
    if intent in SPARSE_REVIEW_INTENTS and len(body) <= HEURISTICS["few_body_text_blocks"] and not charts and not images and not any(t["edge_count"] for t in topologies):
        warn("limited_analysis_support", [t["id"] for t in texts],
             "Declared analytical/decision page has at most one body text block, no data chart/image and no graph edge.",
             "Does this page show the evidence, comparison or reasoning needed for its task? A single supported conclusion can be intentional; do not add filler.")
    if intent not in LOW_CONTENT_EXEMPT:
        for topology in topologies:
            if (topology["allocated_canvas_fraction"] >= HEURISTICS["large_topology_canvas_fraction"]
                and topology["node_count"] <= HEURISTICS["few_topology_nodes"]
                and topology["edge_count"] <= HEURISTICS["few_topology_edges"] and not topology["has_interior"]):
                warn("large_frame_few_graph_items", [topology["id"]],
                     f"Topology uses {topology['allocated_canvas_fraction']:.1%} of canvas for {topology['node_count']} nodes and {topology['edge_count']} edges.",
                     "Is this a useful main visual, or should a smaller intrinsic layout leave room for explanation? Frame occupancy does not establish information value.")
            if topology["repeated_labels"]:
                warn("repeated_topology_labels", [topology["id"]], topology["repeated_labels"],
                     "Do repeated labels denote distinct entities or repeat the same content? Confirm their meaning rather than automatically deleting them.")
    # SlideAudit (2,400 slides) calibrated typography gap checks:
    # 1) Typography::Poor Text Hierarchy (209 hits / 19 strong) — collapsed heading-to-body font ratio
    heading_blocks = [t for t in texts if t["role"] in {"title", "sectionTitle", "heading", "cardTitle"} and t.get("font_size_px")]
    body_blocks = [t for t in texts if t["role"] in {"body", "small", "bullet"} and t.get("font_size_px")]
    if intent not in LOW_CONTENT_EXEMPT and heading_blocks and body_blocks:
        max_h_px = max(t["font_size_px"] for t in heading_blocks)
        max_b_px = max(t["font_size_px"] for t in body_blocks)
        if max_b_px > 0 and (max_h_px / max_b_px) < 1.12:
            warn("typography_hierarchy_collapse", [t["id"] for t in heading_blocks],
                 f"Heading size ({max_h_px:.1f}px) is less than 1.12x body size ({max_b_px:.1f}px), flattening text hierarchy.",
                 "Increase title/heading scale or reduce body size so readers can scan section headings at a glance.")
    # 2) Typography::Improper Line/Character Spacing (95 hits / 7 strong) — cramped multi-line body line_height < 1.12
    cramped = [t for t in texts if t["line_count"] >= 2 and float(t.get("line_height", 1.3)) < 1.12]
    if cramped:
        warn("cramped_line_spacing", [t["id"] for t in cramped],
             f"{len(cramped)} multi-line text block(s) use cramped line_height < 1.12 (min={min(t['line_height'] for t in cramped):.2f}).",
             "Raise multi-line line_height to at least 1.20–1.35 to prevent vertical line crowding.")
    # 2b) Typography Guardrails (v0.45.0): catch silent role fallback (e.g. bodyStrong -> unbolded body),
    #     legacy 18pt body drift off report-14pt, and takeaway-smaller-than-body inversion.
    fallbacks = [t for t in texts if t.get("role_fallback")]
    if fallbacks:
        warn("silent_role_fallback", [t["id"] for t in fallbacks],
             f"{len(fallbacks)} text block(s) requested undefined roles ({sorted({t['role'] for t in fallbacks})}) and fell back to plain 'body'.",
             "Ensure brief.design_profile='report-14pt' (or tokens.font.textStyles) is loaded so bodyStrong/labelStrong keep exact size and bold weight.")
    body_only = [t for t in texts if t.get("role") == "body" and "--takeaway" not in str(t.get("id", "")) and t.get("font_size_px")]
    oversized_body = [t for t in body_only if float(t["font_size_px"]) > 21.5]
    if intent not in LOW_CONTENT_EXEMPT and oversized_body:
        warn("body_font_size_off_spec", [t["id"] for t in oversized_body],
             f"Body text renders at {max(t['font_size_px'] for t in oversized_body)*0.75:.1f}pt ({max(t['font_size_px'] for t in oversized_body):.1f}px), exceeding report-14pt (14pt / 18.67px).",
             "Use brief.design_profile='report-14pt' (auto-default on --for-audience/theme_pack) so body stays at crisp 14pt.")
    takeaways = [t for t in texts if "--takeaway" in str(t.get("id", "")) and t.get("font_size_px")]
    if takeaways and body_only:
        min_tk = min(float(t["font_size_px"]) for t in takeaways)
        max_bd = max(float(t["font_size_px"]) for t in body_only)
        if min_tk < max_bd - 4.0:
            warn("takeaway_smaller_than_body", [t["id"] for t in takeaways],
                 f"Slide header takeaway ({min_tk*0.75:.1f}pt) is far smaller than body copy ({max_bd*0.75:.1f}pt), inverting visual hierarchy.",
                 "Ensure report-14pt tokens are active so body stays 14pt and takeaway sits cleanly in hierarchy.")
    # 3) RACI Accountability Uniqueness check (Phase 0 v0.37.2): each activity row must have exactly one A (including A/R)
    raci_issues: list[dict] = []
    raci_ids: list[str] = []
    for blk in (semantic_page.get("blocks") or []):
        if isinstance(blk, dict) and str(blk.get("block") or "") in {"ui.raci_matrix", "raci_matrix"}:
            from presentation_ui_v037_blocks import validate_raci_accountability
            b_warns = validate_raci_accountability(blk.get("roles") or [], blk.get("tasks") or [])
            if b_warns:
                raci_issues.extend(b_warns)
                raci_ids.append(str(blk.get("id") or page["id"]))
    if not raci_issues:
        # Also inspect compiled canvas_svg payloads if built directly via layout/scene
        def _scan_raci_svg(items):
            for it in items:
                if not isinstance(it, dict):
                    continue
                if it.get("type") == "canvas_svg":
                    raw_svg = str(it.get("svg") or "")
                    m_cnt = re.search(r'data-raci-warnings="(\d+)"', raw_svg)
                    if m_cnt and int(m_cnt.group(1)) > 0:
                        m_codes = re.search(r'data-raci-warning-codes="([^"]*)"', raw_svg)
                        raci_issues.append({
                            "object_id": it.get("id"),
                            "count": int(m_cnt.group(1)),
                            "codes": (m_codes.group(1).split(",") if m_codes and m_codes.group(1) else []),
                        })
                        raci_ids.append(str(it.get("id") or page["id"]))
                if it.get("type") == "group":
                    _scan_raci_svg(it.get("children") or [])
        _scan_raci_svg(scene.get("elements", []))
    if raci_issues:
        result["observations"]["raci_accountability_warnings"] = raci_issues
        warn("raci_accountability_violation", raci_ids or [page["id"]],
             f"{len(raci_issues)} RACI row(s) violate single Accountable (A) ownership.",
             "Ensure every RACI activity row assigns exactly one Accountable owner (A or A/R); split shared activities or clarify final sign-off.")
    result.update(status="review_required" if result["warnings"] else "observed", review_required=bool(result["warnings"]))
    return result


ITEM2_PRIORS_SCHEMA = "htr.item2-visual-calibration-priors.v1"


def load_verified_item2_priors(priors_path: Path | None = None) -> tuple[dict | None, dict]:
    """Load and SHA-256 verify optional Item 2 priors when explicitly provided; defaults to deterministic Level-1."""
    if priors_path is None:
        return None, {"priors_loaded": False, "mode": "level1_deterministic", "reason": "offline_ml_priors_archived"}
    chosen = Path(priors_path)
    if not chosen.is_file():
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "prior_file_not_found"}
    try:
        doc = json.loads(chosen.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": f"json_error:{exc}"}
    if not isinstance(doc, dict) or doc.get("schema_version") != ITEM2_PRIORS_SCHEMA or not isinstance(doc.get("payload"), dict):
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "invalid_schema"}
    expected_sha = str(doc.get("payload_sha256") or "")
    canonical = json.dumps(doc["payload"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    actual_sha = hashlib.sha256(canonical).hexdigest()
    if actual_sha != expected_sha:
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "payload_sha256_mismatch_tampered"}
    return doc["payload"], {"priors_loaded": True, "mode": "verified_signed_priors", "path": str(chosen), "payload_sha256": actual_sha}


def compute_attention_contract(
    page: dict,
    scene: dict | None,
    observations: dict | None,
    occupancy: dict | None,
    canvas: tuple[float, float],
    *,
    layout_report: dict | None = None,
    delivery_mode: str = "hybrid",
    priors_path: Path | None = None,
    authored_page: dict | None = None,
    rendered_svg: str | None = None,
) -> dict:
    """Compute advisory Attention Contract, SlideAudit-calibrated clutter index, segmentation & cross-modal fidelity."""
    from presentation_modality import allocate_modality
    from presentation_segmentation import plan_cognitive_segmentation
    from presentation_visual_features import extract_visual_features_from_rendered_page
    from presentation_vrc import audit_cross_modal_fidelity

    semantic_page = authored_page if isinstance(authored_page, dict) else page

    payload, p_status = load_verified_item2_priors(priors_path=priors_path)
    thresholds = (payload or {}).get("attention_contract_thresholds") or {}
    focal_min = float(thresholds.get("focal_dominance_min_advisory", 1.75))
    clutter_med = float(thresholds.get("clutter_index_medium_advisory", 0.45))
    clutter_high = float(thresholds.get("clutter_index_high_advisory", 0.65))
    max_elems = int(thresholds.get("max_elements_clean_advisory", 12))
    entity_ceil = int(thresholds.get("cognitive_chunk_entity_ceiling", 7))
    edge_ceil = int(thresholds.get("cognitive_chunk_edge_ceiling", 9))

    # Shared SlideAudit-identical feature extractor (eliminates training/production feature skew!)
    vf_bundle = extract_visual_features_from_rendered_page(
        rendered_svg, layout_report, canvas=canvas, authored_page=semantic_page,
    )
    raw_vf = vf_bundle["raw"]
    model_vf = vf_bundle["model_features"]

    focal_dom = round(float(raw_vf["focal_dominance_ratio"]), 3)
    elem_n = int(raw_vf["element_count"]) or len(semantic_page.get("blocks") or [])
    seg = plan_cognitive_segmentation(semantic_page, entity_ceiling=entity_ceil, edge_ceiling=edge_ceil)
    total_chars = int(raw_vf["total_chars"]) or int(seg["metrics"]["visible_cjk_chars"])
    occ_frac = float(raw_vf["union_occupied_ratio"])
    if occ_frac <= 0.0 and isinstance(occupancy, dict) and occupancy.get("estimated_content_fraction") is not None:
        occ_frac = float(occupancy["estimated_content_fraction"])
    ws_frac = max(0.0, min(1.0, 1.0 - occ_frac))

    clutter_score_source = "level1_hard_formula"
    clutter_index = min(
        1.0,
        max(
            0.0,
            0.35 * min(1.0, elem_n / max(1.0, float(max_elems)))
            + 0.35 * min(1.0, total_chars / 220.0)
            + 0.30 * max(0.0, 1.0 - ws_frac / 0.45),
        ),
    )
    sa_cal = (payload or {}).get("slideaudit_visual_calibration") if isinstance(payload, dict) else None
    if isinstance(sa_cal, dict) and isinstance(sa_cal.get("defect_models"), dict) and "cluttered_layout" in sa_cal["defect_models"]:
        try:
            cm = sa_cal["defect_models"]["cluttered_layout"]
            f_order = sa_cal["feature_order"]
            mu = sa_cal["scaler_mean"]
            sd = sa_cal["scaler_std"]
            w_map = cm["weights"]
            bias = float(cm["bias"])
            raw_feats = dict(model_vf)
            if raw_vf["total_chars"] == 0 and total_chars > 0:
                raw_feats["log_total_chars"] = math.log1p(total_chars)
            if raw_vf["union_occupied_ratio"] == 0.0 and occ_frac > 0.0:
                raw_feats["union_occupied_ratio"] = occ_frac
                raw_feats["whitespace_ratio"] = ws_frac
            z = bias
            for idx, fn in enumerate(f_order):
                val = (float(raw_feats.get(fn, 0.0)) - float(mu[idx])) / max(1e-6, float(sd[idx]))
                z += val * float(w_map.get(fn, 0.0))
            z = max(-25.0, min(25.0, z))
            clutter_index = 1.0 / (1.0 + math.exp(-z))
            clutter_score_source = "slideaudit_calibrated_logistic_v1"
        except Exception:
            clutter_score_source = "level1_hard_formula_fallback"

    clutter_index = round(float(clutter_index), 4)
    if clutter_index >= clutter_high:
        clutter_risk = "high"
    elif clutter_index >= clutter_med:
        clutter_risk = "medium"
    else:
        clutter_risk = "low"

    cross_modal = audit_cross_modal_fidelity(semantic_page)
    modality = allocate_modality(semantic_page, delivery_mode=delivery_mode)
    intent_low = str(semantic_page.get("intent") or "").strip().lower()
    focal_ok = True if intent_low in LOW_CONTENT_EXEMPT else (focal_dom >= focal_min)

    return {
        "advisory_only": True,
        "hard_gate": False,
        "item2_priors_status": p_status,
        "clutter_score_source": clutter_score_source,
        "focal_dominance_ratio": focal_dom,
        "focal_dominance_method": vf_bundle["focal_dominance_method"],
        "focal_dominance_min_advisory": focal_min,
        "focal_hierarchy_ok": focal_ok,
        "clutter_index": clutter_index,
        "clutter_risk_level": clutter_risk,
        "visual_features": vf_bundle,
        "split_attention_risk": seg["split_attention_risk"],
        "progressive_disclosure_recommended": seg["progressive_disclosure"]["recommended"],
        "cognitive_segmentation": seg,
        "cross_modal_fidelity": cross_modal,
        "modality_allocation": modality,
    }
