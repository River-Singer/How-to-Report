#!/usr/bin/env python3
"""Visual Saliency, XY-Cut Reading Order & SVG Cognitive Structure Gate (`saliency_gate.py` · v2.0).

Pure Python 3.10+ stdlib deterministic spatial-attention and visual-structure analyzer
for compiled HTR slides. Shared across `how-to-report` (`doctor`) and `report-audit`
(`inspect-brief`).

Grounds slide visual quality & reading-order ingestion in first-principles visual cognition:
  1. Recursive XY-Cut Reading-Order Segmentation (`order_blocks_xy_cut`):
     Separates full-width horizontal bands before splitting side-by-side columns
     (preventing zig-zag left/right column scrambling on 2-column slides and keeping
     top mechanism bars ahead of bottom evidence galleries).
  2. Internal `custom_svg` Cognitive Structure Parser (`parse_svg_cognitive_structure`):
     Extracts numbered sub-blocks, directional arrows/connectors, flow topology type,
     left/right bilateral contrast balance, and tight (<4px) label-to-border crowding
     so custom SVGs are never opaque black holes to Audit or Saliency.
  3. Bottom-Up Visual Saliency Weight S_b = sqrt(area_ratio) * (1 + contrast_pop) *
     typographic_mass * modality_pull.
  4. Eight deterministic geometry & visual-degradation gates:
     - Focal Dominance Ratio (suppressing false positives on valid top-anchor + bottom-gallery slides)
     - Anti-Fragmentation Micro-Card Soup Detector
     - Bottom Dead-Void Balance Detector
     - Intervention Pull Verification
     - Scanpath <-> `deductive_hops` Monotonicity Check
     - Text-Wall Degradation Detector (`SAL_TEXT_WALL_DEGRADATION`: >=3 stacked text bands, 0 topology/arrows)
     - Image-Before-Context Detector (`SAL_IMAGE_BEFORE_CONTEXT`: raw screenshot placed above its explanation)
     - Custom SVG Label Crowding Detector (`SAL_SVG_LABEL_CROWDING`: <4px label-to-border clearance)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

SALIENCY_GATE_VERSION = "3.0"

SLIDE_W = 1280.0
SLIDE_H = 720.0
BODY_Y_TOP = 118.0
BODY_Y_BOT = 655.0
BODY_AREA = SLIDE_W * (BODY_Y_BOT - BODY_Y_TOP)

_HEX_RE = re.compile(r"#?([0-9a-fA-F]{6})\b")
_CURVE_CMD_RE = re.compile(r"[CcQqSsTtAa]")
_NON_CONTENT_ROLES = frozenset({"cover", "divider", "closing", "ending", "toc", "chapter"})


import point_vector_field as _pvf_shared  # type: ignore

_parse_hex_rgb = _pvf_shared._parse_hex_rgb
_parse_float = _pvf_shared._parse_float
_svg_local_tag = _pvf_shared._svg_local_tag


def _rel_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _color_pop(rgb: tuple[int, int, int], bg_lum: float = 0.96) -> float:
    """Estimate bottom-up chromatic & luminance contrast pop in [0.0, 0.75]."""
    r, g, b = rgb
    lum = _rel_luminance(rgb)
    lum_diff = abs(bg_lum - lum)
    mx, mn = max(r, g, b), min(r, g, b)
    sat = (mx - mn) / max(1, mx)
    chroma_bonus = 0.42 * sat if sat >= 0.45 else 0.14 * sat
    lum_bonus = 0.30 * lum_diff
    return min(0.75, round(chroma_bonus + lum_bonus, 4))


def _is_header_or_footer_id(root_id: str, y0: float, y1: float) -> str | None:
    low = root_id.lower()
    if low.endswith(("-hdr", "_hdr", "-header", "_header")) or low in {"slide_header", "header"} or ("header" in low and y1 <= 155):
        return "header"
    if low.endswith(("-foot", "_foot", "-ft", "_ft", "-footer", "_footer")) or low in {"source_footer", "footer", "slide-number"} or ("footer" in low and y0 >= 630):
        return "footer"
    if y1 <= 122:
        return "header"
    if y0 >= 635 and y1 >= 655:
        return "footer"
    return None


def _box_coords(item: dict[str, Any]) -> tuple[float, float, float, float]:
    """Extract (x0, y0, x1, y1) from either {'x0','y0','x1','y1'} or {'box':[x,y,w,h]}."""
    if "x0" in item and "y0" in item and "x1" in item and "y1" in item:
        return float(item["x0"]), float(item["y0"]), float(item["x1"]), float(item["y1"])
    bx = item.get("box") or [0.0, 0.0, 0.0, 0.0]
    x0, y0, w, h = float(bx[0]), float(bx[1]), float(bx[2]), float(bx[3])
    return x0, y0, x0 + w, y0 + h


def order_blocks_xy_cut(
    blocks: list[dict[str, Any]],
    *,
    y_tol: float = 12.0,
    x_tol: float = 16.0,
    _depth: int = 0,
) -> list[dict[str, Any]]:
    """Order spatial blocks in human reading order using recursive XY-Cut segmentation.

    1. Horizontal cut (Y-band): if the set splits cleanly into top vs bottom bands
       (max(top.y1) <= min(bot.y0) + y_tol), recursively order Top Band -> Bottom Band.
       Keeps full-width top mechanism strips ahead of multi-column bottom evidence.
    2. Vertical cut (X-column): if no horizontal cut exists (e.g. a 2-column split),
       split along the widest clean X-gap (max(left.x1) <= min(right.x0) + x_tol) and
       recursively order Left Column top-to-bottom -> Right Column top-to-bottom.
    3. Base case: fall back to row-quantized top-left sort.
    """
    if len(blocks) <= 1 or _depth >= 12:
        return list(blocks)

    # Step 1: Check for a clean full-height vertical (X) column gutter BEFORE horizontal cuts
    # when NO single block spans wide across the gutter (e.g., 2-column split where left & right
    # column headings happen to share the same Y band, or bilateral left-vs-right comparison panels).
    # If a full-width top/bottom band spans across columns, no full-height X cut exists so Step 2
    # cleanly peels off the spanning horizontal band first!
    by_x = sorted(blocks, key=lambda b: (_box_coords(b)[0], _box_coords(b)[1]))
    best_x_split: tuple[float, int] | None = None
    prefix_max_x1 = -1e9
    suffix_min_x0 = [0.0] * len(by_x)
    cur_min_x = 1e9
    for idx in range(len(by_x) - 1, -1, -1):
        cur_min_x = min(cur_min_x, _box_coords(by_x[idx])[0])
        suffix_min_x0[idx] = cur_min_x
    for k in range(1, len(by_x)):
        prefix_max_x1 = max(prefix_max_x1, _box_coords(by_x[k - 1])[2])
        gap = suffix_min_x0[k] - prefix_max_x1
        if gap >= -x_tol:
            score = gap if gap >= 0 else gap - 5.0
            if best_x_split is None or score > best_x_split[0] + 4.0:
                best_x_split = (score, k)

    # Check if there is a clean horizontal (Y) cut separating top vs bottom bands
    by_y = sorted(blocks, key=lambda b: (_box_coords(b)[1], _box_coords(b)[0]))
    best_y_split: tuple[float, int] | None = None
    prefix_max_y1 = -1e9
    suffix_min_y0 = [0.0] * len(by_y)
    cur_min = 1e9
    for idx in range(len(by_y) - 1, -1, -1):
        cur_min = min(cur_min, _box_coords(by_y[idx])[1])
        suffix_min_y0[idx] = cur_min
    for k in range(1, len(by_y)):
        prefix_max_y1 = max(prefix_max_y1, _box_coords(by_y[k - 1])[3])
        gap = suffix_min_y0[k] - prefix_max_y1
        if gap >= -y_tol:
            score = gap if gap >= 0 else gap - 5.0
            if best_y_split is None or score > best_y_split[0] + 4.0:
                best_y_split = (score, k)

    # Decide cut precedence:
    # - If a clean full-height vertical column gutter exists AND at least one side stacks >=2 vertical items
    #   (genuine multi-row columns like Slide 7 left/right or bilateral positive/risk stacks), split vertically
    #   so readers finish Left Column top-to-bottom before Right Column (never zig-zagging!).
    # - Otherwise prefer horizontal cut first (peels off spanning top/bottom bands and single-row strips).
    if best_x_split is not None:
        kx = best_x_split[1]
        left_part, right_part = by_x[:kx], by_x[kx:]
        has_multi_row_col = (len(left_part) >= 2 and (max(_box_coords(b)[3] for b in left_part) - min(_box_coords(b)[1] for b in left_part)) > 120) or (
            len(right_part) >= 2 and (max(_box_coords(b)[3] for b in right_part) - min(_box_coords(b)[1] for b in right_part)) > 120
        )
        if best_y_split is None or has_multi_row_col:
            return (
                order_blocks_xy_cut(left_part, y_tol=y_tol, x_tol=x_tol, _depth=_depth + 1)
                + order_blocks_xy_cut(right_part, y_tol=y_tol, x_tol=x_tol, _depth=_depth + 1)
            )

    if best_y_split is not None:
        ky = best_y_split[1]
        return (
            order_blocks_xy_cut(by_y[:ky], y_tol=y_tol, x_tol=x_tol, _depth=_depth + 1)
            + order_blocks_xy_cut(by_y[ky:], y_tol=y_tol, x_tol=x_tol, _depth=_depth + 1)
        )

    # Step 3: Base case for overlapping/interlocked elements
    return sorted(blocks, key=lambda b: (int(_box_coords(b)[1] // 48), int(_box_coords(b)[0])))


def _estimate_svg_text_width(text: str, fs: float) -> float:
    w = 0.0
    for ch in text:
        if ord(ch) > 127:
            w += fs * 1.02
        elif ch.isupper():
            w += fs * 0.68
        elif ch.isspace():
            w += fs * 0.30
        else:
            w += fs * 0.56
    return w


def parse_svg_cognitive_structure(svg_raw: str) -> dict[str, Any]:
    """Parse an inline custom_svg into XY-Cut sub-blocks, directional arrows, bilateral balance, and crowding flags."""
    empty = {
        "viewbox": [0.0, 0.0],
        "major_panels_count": 0,
        "text_nodes_count": 0,
        "arrows_count": 0,
        "flow_type": "static_no_arrows",
        "bilateral_balance": None,
        "sub_blocks": [],
        "preview": "",
        "crowded_labels": [],
    }
    if not isinstance(svg_raw, str) or "<" not in svg_raw:
        return empty
    try:
        root = ET.fromstring(svg_raw)
    except ET.ParseError:
        # Minimal text fallback so malformed snippets still expose readable copy
        raw_txts = [
            re.sub(r"<[^>]+>", " ", m.group(1)).strip()
            for m in re.finditer(r"<text\b[^>]*>(.*?)</text>", svg_raw, re.IGNORECASE | re.DOTALL)
        ]
        raw_txts = [t for t in raw_txts if t]
        return {**empty, "text_nodes_count": len(raw_txts), "preview": " | ".join(raw_txts[:6])[:160]}

    vb = str(root.get("viewBox") or "").split()
    if len(vb) == 4:
        vb_w, vb_h = _parse_float(vb[2], 1180.0), _parse_float(vb[3], 480.0)
    else:
        vb_w = _parse_float(root.get("width"), 1180.0)
        vb_h = _parse_float(root.get("height"), 480.0)
    vb_w = max(1.0, vb_w)
    vb_h = max(1.0, vb_h)
    vb_area = vb_w * vb_h

    rects: list[dict[str, Any]] = []
    texts: list[dict[str, Any]] = []
    arrows_count = 0
    horiz_arrows = 0
    vert_arrows = 0
    curved_arrows = 0
    double_headed_span = False
    stroke_borders: list[tuple[float, float, float, float]] = []

    for el in root.iter():
        tag = _svg_local_tag(el)
        if tag == "rect":
            x = _parse_float(el.get("x"))
            y = _parse_float(el.get("y"))
            w = _parse_float(el.get("width"))
            h = _parse_float(el.get("height"))
            if w <= 1 or h <= 1:
                continue
            area = w * h
            stroke = str(el.get("stroke") or "").strip().lower()
            if stroke and stroke != "none" and w >= 24 and h >= 18:
                stroke_borders.append((x, y, x + w, y + h))
            # Filter out full-canvas outer backdrop rects (>= 90% of viewBox)
            if area < vb_area * 0.90 and w >= 72 and h >= 28:
                rects.append({
                    "x0": x, "y0": y, "x1": x + w, "y1": y + h,
                    "w": w, "h": h, "area": area,
                    "fill": str(el.get("fill") or ""),
                    "stroke": stroke,
                })
        elif tag == "text":
            txt = " ".join("".join(el.itertext()).split()).strip()
            if not txt:
                continue
            x = _parse_float(el.get("x"))
            y = _parse_float(el.get("y"))
            fs = _parse_float(el.get("font-size"), 14.0)
            anchor = str(el.get("text-anchor") or "start").strip().lower()
            tw = _estimate_svg_text_width(txt, fs)
            if anchor == "middle":
                tx0, tx1 = x - tw / 2.0, x + tw / 2.0
            elif anchor == "end":
                tx0, tx1 = x - tw, x
            else:
                tx0, tx1 = x, x + tw
            ty0, ty1 = y - fs * 0.88, y + fs * 0.22
            texts.append({
                "x0": tx0, "y0": ty0, "x1": tx1, "y1": ty1,
                "cx": (tx0 + tx1) / 2.0, "cy": (ty0 + ty1) / 2.0,
                "fs": fs, "bold": str(el.get("font-weight") or "").lower() in {"bold", "700", "600"},
                "text": txt,
            })
        elif tag == "line":
            x1 = _parse_float(el.get("x1"))
            y1 = _parse_float(el.get("y1"))
            x2 = _parse_float(el.get("x2"))
            y2 = _parse_float(el.get("y2"))
            has_end = bool(el.get("marker-end") or el.get("data-htr-end-arrow"))
            has_start = bool(el.get("marker-start") or el.get("data-htr-start-arrow"))
            if has_end or has_start:
                arrows_count += 1
                dx, dy = abs(x2 - x1), abs(y2 - y1)
                if dx >= dy:
                    horiz_arrows += 1
                else:
                    vert_arrows += 1
                if has_end and has_start and dx >= vb_w * 0.5:
                    double_headed_span = True
        elif tag == "polygon":
            pts_raw = re.findall(r"-?\d+(?:\.\d+)?", str(el.get("points") or ""))
            if len(pts_raw) >= 6:
                xs = [float(pts_raw[i]) for i in range(0, len(pts_raw) - 1, 2)]
                ys = [float(pts_raw[i + 1]) for i in range(0, len(pts_raw) - 1, 2)]
                pw = max(xs) - min(xs)
                ph = max(ys) - min(ys)
                # Arrowheads (small triangles) or wide directional chevron/double-arrow polygons
                if len(pts_raw) <= 8 and max(pw, ph) <= 44 and min(pw, ph) >= 4:
                    arrows_count += 1
                    if pw >= ph:
                        horiz_arrows += 1
                    else:
                        vert_arrows += 1
                elif pw >= vb_w * 0.55 and ph <= 64 and len(pts_raw) >= 12:
                    arrows_count += 2
                    horiz_arrows += 2
                    double_headed_span = True
        elif tag == "path":
            d = str(el.get("d") or "")
            if el.get("marker-end") or el.get("marker-start") or el.get("data-htr-end-arrow"):
                arrows_count += 1
                if _CURVE_CMD_RE.search(d):
                    curved_arrows += 1
                else:
                    horiz_arrows += 1
            elif len(d) >= 16 and d.strip().upper().endswith("Z") and ("L" in d.upper()):
                nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
                if len(nums) >= 12:
                    xs = nums[0::2]
                    ys = nums[1::2]
                    if (max(xs) - min(xs)) >= vb_w * 0.55 and (max(ys) - min(ys)) <= 70:
                        arrows_count += 2
                        horiz_arrows += 2
                        double_headed_span = True

    # Unify SVG vector & polygon parsing with SSOT `point_vector_field` so `svg_flow` in
    # `spatial_reading_order` never contradicts `saliency.point_vector_field` (e.g., 7-vertex
    # block arrows, composite shaft+tip arrows, directional chevrons, and static hexagons).
    pv_nodes_count = 0
    pv_arrows_count = 0
    pv_has_bilateral = False
    pv_has_cycle = False
    pv_has_fanout = False
    pv_has_horiz = False
    pv_has_vert = False
    try:
        import point_vector_field as _pvf  # type: ignore
        pvn, pvv, _ = _pvf.extract_svg_point_vector_primitives(svg_raw, frame=(0.0, 0.0, vb_w, vb_h), prefix="svg")
        pv_nodes_count = len(pvn)
        pv_arrows_count = len(pvv)
        pv_has_bilateral = sum(1 for v in pvv if v.kind == "bilateral_arrow") >= 2
        pv_has_cycle = sum(1 for v in pvv if v.kind == "cycle_arc") >= 3
        pv_has_fanout = sum(1 for v in pvv if v.kind == "fanout") >= 2
        pv_has_horiz = any(abs(v.dx) >= abs(v.dy) for v in pvv if v.kind in ("arrow", "chevron_flow", "bilateral_arrow"))
        pv_has_vert = any(abs(v.dy) > abs(v.dx) for v in pvv if v.kind in ("arrow", "fanout"))
        # Include polygon/circle nodes from SSOT parser when rect-only scan saw 0 panels (e.g., hexagons/hubs)
        for pn in pvn:
            if not any(
                abs(pn.x0 - r["x0"]) < 10 and abs(pn.y0 - r["y0"]) < 10 and abs(pn.x1 - r["x1"]) < 10 and abs(pn.y1 - r["y1"]) < 10
                for r in rects
            ):
                if pn.area < vb_area * 0.90 and pn.w >= 62 and pn.h >= 28:
                    rects.append({
                        "x0": pn.x0, "y0": pn.y0, "x1": pn.x1, "y1": pn.y1,
                        "w": pn.w, "h": pn.h, "area": pn.area,
                        "fill": "", "stroke": "",
                    })
    except Exception:
        pass
    arrows_count = max(arrows_count, pv_arrows_count)
    if pv_has_bilateral:
        double_headed_span = True
    if pv_has_cycle:
        curved_arrows = max(curved_arrows, 3)
    if pv_has_horiz:
        horiz_arrows = max(horiz_arrows, pv_arrows_count)
    if pv_has_vert:
        vert_arrows = max(vert_arrows, 1)

    # Filter major visual panels: keep non-nested top-level container rects (preferring cards/columns)
    cand_panels = [r for r in rects if r["area"] >= max(6000.0, vb_area * 0.015)]
    cand_panels.sort(key=lambda r: -r["area"])
    major_panels: list[dict[str, Any]] = []
    for r in cand_panels:
        # Skip inner header bars or small sub-rects fully inside a larger major panel unless they are sibling panels
        contained_in = next(
            (p for p in major_panels if r["x0"] >= p["x0"] - 4 and r["y0"] >= p["y0"] - 4
             and r["x1"] <= p["x1"] + 4 and r["y1"] <= p["y1"] + 4 and r["area"] < p["area"] * 0.85),
            None,
        )
        if contained_in is None:
            major_panels.append(r)

    # Assign texts to enclosing major_panels; any unassigned texts form synthetic bands
    panel_texts: list[list[dict[str, Any]]] = [[] for _ in major_panels]
    orphan_texts: list[dict[str, Any]] = []
    for t in texts:
        owner = None
        for idx, p in enumerate(major_panels):
            if p["x0"] - 8 <= t["cx"] <= p["x1"] + 8 and p["y0"] - 8 <= t["cy"] <= p["y1"] + 8:
                owner = idx
                break
        if owner is not None:
            panel_texts[owner].append(t)
        else:
            orphan_texts.append(t)

    sub_nodes: list[dict[str, Any]] = []
    for p, ptxts in zip(major_panels, panel_texts):
        if not ptxts:
            continue
        ptxts_ord = order_blocks_xy_cut(ptxts, y_tol=6.0, x_tol=10.0)
        snip = " | ".join(t["text"] for t in ptxts_ord[:4])[:90]
        sub_nodes.append({
            "x0": p["x0"], "y0": p["y0"], "x1": p["x1"], "y1": p["y1"],
            "preview": snip,
            "char_count": sum(len(t["text"]) for t in ptxts_ord),
        })
    # Group orphan header/title texts by vertical strip (40px bands)
    if orphan_texts:
        bands: dict[int, list[dict[str, Any]]] = {}
        for t in orphan_texts:
            bands.setdefault(int(t["y0"] // 40), []).append(t)
        for _, btxts in sorted(bands.items()):
            btxts_ord = sorted(btxts, key=lambda t: t["x0"])
            sub_nodes.append({
                "x0": min(t["x0"] for t in btxts_ord),
                "y0": min(t["y0"] for t in btxts_ord),
                "x1": max(t["x1"] for t in btxts_ord),
                "y1": max(t["y1"] for t in btxts_ord),
                "preview": " | ".join(t["text"] for t in btxts_ord[:4])[:90],
                "char_count": sum(len(t["text"]) for t in btxts_ord),
            })

    ordered_subs = order_blocks_xy_cut(sub_nodes, y_tol=10.0, x_tol=12.0)
    sub_blocks_out = []
    for idx, sb in enumerate(ordered_subs[:8], start=1):
        cx = (sb["x0"] + sb["x1"]) / 2.0
        cy = (sb["y0"] + sb["y1"]) / 2.0
        rb = "top" if cy < vb_h * 0.34 else ("mid" if cy < vb_h * 0.68 else "bottom")
        cb = "full" if (sb["x1"] - sb["x0"]) >= vb_w * 0.68 else ("left" if cx < vb_w * 0.45 else ("right" if cx > vb_w * 0.55 else "center"))
        sub_blocks_out.append({
            "sub_seq": idx,
            "pos": f"{rb}/{cb}",
            "preview": sb["preview"],
        })

    # Bilateral balance (left half vs right half of viewBox)
    mid_x = vb_w / 2.0
    left_nodes = [sb for sb in ordered_subs if (sb["x1"] - sb["x0"]) < vb_w * 0.68 and (sb["x0"] + sb["x1"]) / 2.0 < mid_x - 20]
    right_nodes = [sb for sb in ordered_subs if (sb["x1"] - sb["x0"]) < vb_w * 0.68 and (sb["x0"] + sb["x1"]) / 2.0 > mid_x + 20]
    bilateral_balance = None
    if left_nodes or right_nodes:
        l_chars = sum(sb["char_count"] for sb in left_nodes)
        r_chars = sum(sb["char_count"] for sb in right_nodes)
        tot_lr = max(1, l_chars + r_chars)
        bilateral_balance = {
            "left_panels": len(left_nodes),
            "right_panels": len(right_nodes),
            "left_chars": l_chars,
            "right_chars": r_chars,
            "left_share": round(l_chars / tot_lr, 2),
        }

    # Flow type classification (aligned with SSOT point_vector_field)
    has_top_full = any((sb["x1"] - sb["x0"]) >= vb_w * 0.68 and sb["y0"] < vb_h * 0.35 for sb in ordered_subs)
    if double_headed_span or pv_has_bilateral:
        flow_type = "bilateral_symmetric"
    elif curved_arrows >= 3 or pv_has_cycle:
        flow_type = "cycle"
    elif pv_has_fanout or (has_top_full and (len(left_nodes) + len(right_nodes)) >= 2 and arrows_count >= 2):
        flow_type = "fanout_top_down"
    elif arrows_count >= 1 and horiz_arrows >= vert_arrows:
        flow_type = "horizontal_flow"
    elif arrows_count >= 1:
        flow_type = "vertical_flow"
    else:
        flow_type = "static_no_arrows"

    # Lightweight SVG text-to-enclosing-border crowding check (< 3.5px horizontal or vertical clearance)
    crowded_labels: list[dict[str, Any]] = []
    for t in texts:
        if len(t["text"]) < 2 or t["fs"] < 10:
            continue
        # Find tightest enclosing bordered rect
        enclosing = [
            b for b in stroke_borders
            if b[0] - 2 <= t["cx"] <= b[2] + 2 and b[1] - 2 <= t["cy"] <= b[3] + 2
        ]
        if not enclosing:
            continue
        enclosing.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        bx0, by0, bx1, by1 = enclosing[0]
        # Flag if text extends outside its own enclosing bordered pill/box by > 2px
        if t["x0"] < bx0 - 2.5 or t["x1"] > bx1 + 2.5:
            crowded_labels.append({
                "text": t["text"][:32],
                "issue": "horizontal_border_clip",
                "overflow_px": round(max(bx0 - t["x0"], t["x1"] - bx1), 1),
            })
            if len(crowded_labels) >= 5:
                break

    top_preview = " | ".join(sb["preview"] for sb in sub_blocks_out[:3])[:160]
    return {
        "viewbox": [round(vb_w), round(vb_h)],
        "major_panels_count": len(major_panels),
        "text_nodes_count": len(texts),
        "arrows_count": arrows_count,
        "flow_type": flow_type,
        "bilateral_balance": bilateral_balance,
        "sub_blocks": sub_blocks_out,
        "preview": top_preview,
        "crowded_labels": crowded_labels,
    }


def _extract_element_font_info(el: dict[str, Any]) -> tuple[float, bool]:
    max_fs = 0.0
    is_bold = bool(el.get("bold") or el.get("font_weight") in {"bold", "700", 700})
    for key in ("font_size", "size", "fontSize"):
        v = el.get(key)
        if isinstance(v, (int, float)) and v > max_fs:
            max_fs = float(v)
    runs = el.get("runs")
    if isinstance(runs, list):
        for r in runs:
            if not isinstance(r, dict):
                continue
            for key in ("font_size", "size", "fontSize"):
                v = r.get(key)
                if isinstance(v, (int, float)) and v > max_fs:
                    max_fs = float(v)
            if r.get("bold") or r.get("font_weight") in {"bold", "700", 700}:
                is_bold = True
    return max_fs, is_bold


def _extract_element_colors(el: dict[str, Any]) -> list[tuple[int, int, int]]:
    colors: list[tuple[int, int, int]] = []
    for k in ("fill", "stroke", "color", "background", "accent", "border_color"):
        v = el.get(k)
        if isinstance(v, str):
            rgb = _parse_hex_rgb(v)
            if rgb is not None:
                colors.append(rgb)
        elif isinstance(v, dict):
            for sk in ("color", "hex", "start", "end"):
                rgb = _parse_hex_rgb(v.get(sk))
                if rgb is not None:
                    colors.append(rgb)
    runs = el.get("runs")
    if isinstance(runs, list):
        for r in runs:
            if isinstance(r, dict):
                rgb = _parse_hex_rgb(r.get("color"))
                if rgb is not None:
                    colors.append(rgb)
    return colors


def analyze_scene_saliency(
    scene: dict[str, Any],
    *,
    page_meta: dict[str, Any] | None = None,
    language: str = "zh",
) -> dict[str, Any]:
    """Compute deterministic visual saliency weights, XY-Cut scanpath, SVG internals, and geometry gates for 1 slide."""
    scene_body = scene.get("scene") if isinstance(scene.get("scene"), dict) else scene
    elements = scene_body.get("elements") if isinstance(scene_body.get("elements"), list) else []
    meta = page_meta if isinstance(page_meta, dict) else {}
    page_role = str(meta.get("page_role") or meta.get("intent") or "").strip().lower()
    if page_role in _NON_CONTENT_ROLES:
        return {
            "schema_version": SALIENCY_GATE_VERSION,
            "skipped": True,
            "reason": f"non_content_role:{page_role}",
            "body_block_count": 0,
            "predicted_scanpath": [],
            "advisories": [],
        }

    bg_lum = 0.96
    bg_rgb = _parse_hex_rgb(scene_body.get("background"))
    if bg_rgb is not None:
        bg_lum = _rel_luminance(bg_rgb)

    grouped: dict[str, dict[str, Any]] = {}
    micro_cards: list[str] = []
    svg_structures: dict[str, dict[str, Any]] = {}

    for el in elements:
        if not isinstance(el, dict):
            continue
        eid = str(el.get("id") or "")
        fr = el.get("frame")
        if not isinstance(fr, list) or len(fr) != 4:
            continue
        x0, y0, w, h = float(fr[0]), float(fr[1]), float(fr[2]), float(fr[3])
        if w <= 1 or h <= 1:
            continue
        root_id = eid.split("--", 1)[0] or eid
        if root_id in {"engine-background", "bg", "page"} or root_id.endswith("-page"):
            continue
        if w >= 1220 and h >= 680:
            continue

        zone_kind = _is_header_or_footer_id(root_id, y0, y0 + h)
        if zone_kind is not None:
            continue

        etype = str(el.get("type") or "").strip().lower()
        area = w * h

        if etype in {"rect", "round_rect", "shape", "card", "box"} and 72 <= w <= 260 and 30 <= h <= 96 and area < 18500:
            has_shell = bool(el.get("fill") or el.get("stroke"))
            if has_shell and "--bar" not in eid and "--tick" not in eid and "--legend" not in eid and "--cell" not in eid:
                micro_cards.append(eid)

        g = grouped.get(root_id)
        if g is None:
            g = {
                "block_id": root_id,
                "x0": x0,
                "y0": y0,
                "x1": x0 + w,
                "y1": y0 + h,
                "max_font_px": 0.0,
                "has_bold": False,
                "max_contrast_pop": 0.0,
                "types": set(),
                "has_graphic_pull": False,
                "has_image": False,
                "has_table": False,
                "has_canvas_svg": False,
                "svg_arrows": 0,
                "text_count": 0,
                "element_count": 0,
            }
            grouped[root_id] = g
        else:
            g["x0"] = min(g["x0"], x0)
            g["y0"] = min(g["y0"], y0)
            g["x1"] = max(g["x1"], x0 + w)
            g["y1"] = max(g["y1"], y0 + h)

        g["element_count"] += 1
        g["types"].add(etype)
        if etype == "text":
            g["text_count"] += 1
        fs, bold = _extract_element_font_info(el)
        if fs > g["max_font_px"]:
            g["max_font_px"] = fs
        if bold:
            g["has_bold"] = True

        for rgb in _extract_element_colors(el):
            pop = _color_pop(rgb, bg_lum=bg_lum)
            if pop > g["max_contrast_pop"]:
                g["max_contrast_pop"] = pop

        if etype in {"chart", "image", "svg", "canvas_svg"} or el.get("asset"):
            g["has_graphic_pull"] = True
        if etype == "image":
            g["has_image"] = True
        if etype == "canvas_svg":
            g["has_canvas_svg"] = True
            svg_raw = el.get("svg")
            if isinstance(svg_raw, str) and "<" in svg_raw:
                parsed_svg = parse_svg_cognitive_structure(svg_raw)
                g["svg_arrows"] += int(parsed_svg.get("arrows_count") or 0)
                svg_structures[root_id] = parsed_svg
        if etype == "path" and isinstance(el.get("d"), str) and _CURVE_CMD_RE.search(el["d"]):
            g["has_graphic_pull"] = True
        if etype == "table" or "table" in root_id.lower():
            g["has_table"] = True

    if not grouped:
        return {
            "schema_version": SALIENCY_GATE_VERSION,
            "skipped": True,
            "reason": "no_body_blocks",
            "body_block_count": 0,
            "predicted_scanpath": [],
            "advisories": [],
        }

    # Compute raw visual saliency per body block
    raw_items: list[dict[str, Any]] = []
    for g in grouped.values():
        bw = max(1.0, g["x1"] - g["x0"])
        bh = max(1.0, g["y1"] - g["y0"])
        area_ratio = min(1.0, (bw * bh) / BODY_AREA)
        fs = g["max_font_px"] if g["max_font_px"] > 0 else 14.0
        typo_mass = min(2.4, (fs / 14.0) * (1.22 if g["has_bold"] else 1.0))
        mod_pull = 1.35 if g["has_graphic_pull"] else (1.15 if g["has_table"] else 1.0)
        contrast_pop = g["max_contrast_pop"]
        raw_s = math.sqrt(max(area_ratio, 0.005)) * (1.0 + contrast_pop) * (0.55 + 0.45 * typo_mass) * mod_pull
        cx = (g["x0"] + g["x1"]) / 2.0
        cy = (g["y0"] + g["y1"]) / 2.0
        raw_items.append({
            "block_id": g["block_id"],
            "x0": g["x0"],
            "y0": g["y0"],
            "x1": g["x1"],
            "y1": g["y1"],
            "box": [round(g["x0"]), round(g["y0"]), round(bw), round(bh)],
            "center": [round(cx), round(cy)],
            "area_ratio": round(area_ratio, 4),
            "contrast_pop": round(contrast_pop, 4),
            "max_font_px": round(fs, 1),
            "graphic_pull": g["has_graphic_pull"],
            "has_image": g["has_image"],
            "has_table": g["has_table"],
            "has_canvas_svg": g["has_canvas_svg"],
            "svg_arrows": g["svg_arrows"],
            "text_count": g["text_count"],
            "raw_saliency": raw_s,
        })

    total_s = sum(it["raw_saliency"] for it in raw_items) or 1.0
    for it in raw_items:
        it["saliency_share"] = round(it["raw_saliency"] / total_s, 4)

    # Reading gravity (XY-Cut) vs controlled gaze intervention scanpath order
    gp = meta.get("gaze_pattern") if isinstance(meta.get("gaze_pattern"), dict) else {}
    gaze_mode = str(gp.get("mode") or "natural_gravity").strip().lower()
    entry_anchor = str(gp.get("entry_anchor") or ("center" if gaze_mode == "radial_focus" else "top_left")).strip().lower()

    if gaze_mode == "radial_focus" or entry_anchor == "center":
        def _radial_key(it: dict[str, Any]) -> tuple:
            cx, cy = it["center"]
            dist = math.hypot(cx - 640.0, cy - 385.0)
            angle = math.atan2(cy - 385.0, cx - 640.0)
            return (0 if dist < 170 else 1, round(angle, 2), dist)
        ordered = sorted(raw_items, key=_radial_key)
    elif gaze_mode == "convergent_arc" or entry_anchor == "left_edge":
        ordered = sorted(raw_items, key=lambda it: (int(it["box"][0] // 120), int(it["box"][1] // 90), it["box"][0]))
    else:
        # XY-Cut reading gravity: preserves full-width top mechanism bands above bottom galleries
        # and keeps 2-column splits reading Left Column -> Right Column instead of zig-zag!
        ordered = order_blocks_xy_cut(raw_items, y_tol=12.0, x_tol=16.0)

    for rank, it in enumerate(ordered, start=1):
        it["scan_order"] = rank

    # Compute saliency rank (1 = highest visual weight)
    by_sal = sorted(raw_items, key=lambda x: (-x["saliency_share"], x["scan_order"]))
    for s_rank, it in enumerate(by_sal, start=1):
        it["saliency_rank"] = s_rank

    focal_block = by_sal[0]
    focal_dominance = focal_block["saliency_share"]
    top1_to_top2 = round(by_sal[0]["saliency_share"] / max(0.0001, by_sal[1]["saliency_share"]), 2) if len(by_sal) >= 2 else 9.99

    max_y1 = max(it["box"][1] + it["box"][3] for it in raw_items)
    bottom_void_ratio = round(max(0.0, (BODY_Y_BOT - max_y1) / (BODY_Y_BOT - BODY_Y_TOP)), 4)
    max_contrast_pop = max(it["contrast_pop"] for it in raw_items)
    any_graphic_pull = any(it["graphic_pull"] for it in raw_items)

    advisories: list[dict[str, Any]] = []

    # Check if slide uses a valid Top-Anchor Mechanism/Header Band + Bottom Aligned Evidence/Screenshot Gallery
    wide_top_anchors = [
        it for it in raw_items
        if it["y0"] < 260.0 and it["box"][2] >= 860 and (it["svg_arrows"] >= 1 or it["has_canvas_svg"])
    ]
    below_top_anchors = (
        [it for it in raw_items if it not in wide_top_anchors and it["y0"] >= max(a["y1"] for a in wide_top_anchors) - 16.0]
        if wide_top_anchors
        else []
    )
    img_items = [it for it in raw_items if it["has_image"]]
    non_img_above_imgs = [
        it for it in raw_items
        if (not it["has_image"]) and img_items and it["y1"] <= min(im["y0"] for im in img_items) + 28.0
    ]
    has_paired_card_and_image_grid = (len(non_img_above_imgs) >= 2 and len(img_items) >= 2)
    is_top_anchor_gallery = (
        (bool(wide_top_anchors) and len(below_top_anchors) >= 2 and sum(1 for it in below_top_anchors if it["has_image"] or it["graphic_pull"]) >= 2)
        or has_paired_card_and_image_grid
    )

    # Gate 1: Flat Visual Hierarchy (wall of equal-weight boxes; exempt valid top-anchor + bottom-gallery slides)
    if len(raw_items) >= 3 and focal_dominance < 0.34 and top1_to_top2 < 1.15 and not is_top_anchor_gallery:
        advisories.append({
            "code": "SAL_FLAT_VISUAL_HIERARCHY",
            "severity": "P1_WARN",
            "actual": {"focal_dominance": focal_dominance, "top1_to_top2": top1_to_top2, "blocks": len(raw_items)},
            "expected": "focal_dominance >= 0.34 or top1_to_top2 >= 1.15",
            "message": f"画面 {len(raw_items)} 个正文块视觉权重过于平均（主焦点占比 {focal_dominance:.0%}，前二比仅 {top1_to_top2}x），缺少明确视觉落点；建议放大主视觉至 60–70% 面积并用焦点色锚定主区。",
        })

    # Gate 2: Anti-Fragmentation Micro-Card Soup
    micro_card_count = len(micro_cards)
    if micro_card_count >= 10:
        advisories.append({
            "code": "SAL_MICRO_CARD_SOUP",
            "severity": "P1_WARN",
            "actual": micro_card_count,
            "expected": "< 10 isolated micro-card shells in body",
            "message": f"正文区检测到 {micro_card_count} 个孤立微卡片/胶囊边框（类 HTML/SaaS 碎块堆砌），会打散扫视路径；建议去框整合为结构化短句、原生表或单一主图表。",
        })

    # Gate 3: Bottom Dead-Void Imbalance
    if bottom_void_ratio > 0.38:
        advisories.append({
            "code": "SAL_BOTTOM_DEAD_VOID",
            "severity": "P1_WARN",
            "actual": {"bottom_void_ratio": bottom_void_ratio, "max_content_y1": round(max_y1)},
            "expected": "bottom_void_ratio <= 0.38",
            "message": f"正文底部留白高达 {bottom_void_ratio:.0%}（内容在 y={round(max_y1)}px 处即结束，下方形成大块死区）；建议拉高主图表/主拓扑或将底部时间轴/说明横向展开填平视觉重心。",
        })

    # Gate 4: Controlled Intervention Pull Verification
    if gaze_mode in {"radial_focus", "convergent_arc", "kappa_flow"} and str(gp.get("intervention_strength") or "strong") == "strong":
        if not any_graphic_pull and max_contrast_pop < 0.28:
            advisories.append({
                "code": "SAL_WEAK_INTERVENTION_PULL",
                "severity": "P2_INFO",
                "actual": {"mode": gaze_mode, "max_contrast_pop": max_contrast_pop, "graphic_pull": any_graphic_pull},
                "expected": "graphic_pull=True or contrast_pop >= 0.28",
                "message": f"页面声明了强视线干预 mode={gaze_mode!r}，但缺少曲线/图表引导或显著对比色差（max_pop={max_contrast_pop}），读者视线可能回退为普通 Z 字扫读。",
            })

    # Gate 5: Scanpath <-> deductive_hops Monotonicity Check
    scanpath_inversion: dict[str, Any] | None = None
    hops = meta.get("deductive_hops")
    if isinstance(hops, list) and len(hops) >= 2:
        scan_idx_by_id = {it["block_id"]: it["scan_order"] for it in ordered}
        matched_hops: list[tuple[int, str, int]] = []
        for h in hops:
            if not isinstance(h, dict):
                continue
            bid = str(h.get("block_id") or "").strip()
            hnum = h.get("hop")
            if bid in scan_idx_by_id and isinstance(hnum, int):
                matched_hops.append((hnum, bid, scan_idx_by_id[bid]))
        for (h1, b1, s1), (h2, b2, s2) in zip(matched_hops, matched_hops[1:]):
            if s2 < s1:
                scanpath_inversion = {
                    "earlier_hop": {"hop": h1, "block_id": b1, "scan_order": s1},
                    "later_hop": {"hop": h2, "block_id": b2, "scan_order": s2},
                }
                advisories.append({
                    "code": "SAL_SCANPATH_DEDUCTION_INVERSION",
                    "severity": "P1_WARN",
                    "actual": scanpath_inversion,
                    "expected": "spatial scan_order monotonically non-decreasing across deductive_hops",
                    "message": f"视线扫视路径与推导顺序逆转：Hop {h2}（{b2}，扫视序 #{s2}）在画面中先于 Hop {h1}（{b1}，扫视序 #{s1}）进入视野；请调整空间排布或用强焦点曲线导流。",
                })
                break

    # Gate 6 (v2.0): Text-Wall Degradation Detector (>=3 full-width stacked text bands with zero topology/chart/image)
    stacked_text_bands = [
        it for it in raw_items
        if it["box"][2] >= 840 and not it["graphic_pull"] and not it["has_table"] and it["svg_arrows"] == 0 and it["text_count"] >= 2
    ]
    if len(stacked_text_bands) >= 3 and not any_graphic_pull:
        advisories.append({
            "code": "SAL_TEXT_WALL_DEGRADATION",
            "severity": "P1_WARN",
            "actual": {"stacked_text_bands": [b["block_id"] for b in stacked_text_bands]},
            "expected": "Use visual topology (timeline/flow/architecture) rather than >=3 stacked full-width text bands",
            "message": f"检测到 {len(stacked_text_bands)} 条全宽纯文字带纵向堆叠（{[b['block_id'] for b in stacked_text_bands]}），缺少图示拓扑或图表锚定；抽象标题下方须改用时间轴、流程图或分流架构图展开。",
        })

    # Gate 7 (v2.0): Image-Before-Context Inversion Detector (raw screenshot placed directly above its own text explanation card)
    img_blocks = [it for it in raw_items if it["has_image"] and it["box"][2] < 850]
    card_blocks = [it for it in raw_items if not it["has_image"] and not it["has_canvas_svg"] and it["box"][2] < 850 and it["text_count"] >= 2]
    inverted_img_pairs: list[tuple[str, str]] = []
    for imb in img_blocks:
        ix0, iy0, ix1, iy1 = imb["x0"], imb["y0"], imb["x1"], imb["y1"]
        for cb in card_blocks:
            cx0, cy0, cx1, cy1 = cb["x0"], cb["y0"], cb["x1"], cb["y1"]
            horiz_ov = min(ix1, cx1) - max(ix0, cx0)
            min_w = max(1.0, min(ix1 - ix0, cx1 - cx0))
            if horiz_ov / min_w >= 0.55 and iy1 <= cy0 + 36.0:
                # Confirm there isn't already another text card in the same column ABOVE this image
                has_context_above = any(
                    (min(ix1, other["x1"]) - max(ix0, other["x0"])) / min_w >= 0.55 and other["y1"] <= iy0 + 36.0
                    for other in card_blocks
                )
                if not has_context_above:
                    inverted_img_pairs.append((imb["block_id"], cb["block_id"]))
                    break
    if inverted_img_pairs:
        advisories.append({
            "code": "SAL_IMAGE_BEFORE_CONTEXT",
            "severity": "P1_WARN",
            "actual": [{"image": a, "explanation_below": b} for a, b in inverted_img_pairs],
            "expected": "Place capability name / mechanism explanation ABOVE or LEFT of its evidence screenshot",
            "message": f"检测到“先截图后解释”倒置（{inverted_img_pairs}）：截图排在对应文字说明卡上方，听众未先读懂做什么就看到高密界面；请将能力说明卡置于截图上方或左侧。",
        })

    # Gate 8 (v2.0): Custom SVG Internal Label Crowding Detector
    svg_crowding_hits: list[dict[str, Any]] = []
    for sbid, sinfo in svg_structures.items():
        for cl in (sinfo.get("crowded_labels") or []):
            svg_crowding_hits.append({"block_id": sbid, **cl})
    if svg_crowding_hits:
        advisories.append({
            "code": "SAL_SVG_LABEL_CROWDING",
            "severity": "P2_INFO",
            "actual": svg_crowding_hits[:5],
            "expected": "SVG text labels stay cleanly inside enclosing pills/boxes with >=4px clearance",
            "message": f"自定义 SVG 内部检测到 {len(svg_crowding_hits)} 处文字逼近/超出外框边界（如 {svg_crowding_hits[0]['text']!r}）；建议加宽标签胶囊或缩减字数。",
        })

    svg_summary = {
        bid: {
            "major_panels": s["major_panels_count"],
            "arrows": s["arrows_count"],
            "flow_type": s["flow_type"],
            "bilateral_balance": s["bilateral_balance"],
        }
        for bid, s in svg_structures.items()
    }

    # Whole-Canvas Point-Vector Field & Dual-Graph Differential Audit (v3.0)
    pv_summary: dict[str, Any] | None = None
    try:
        import point_vector_field as _pvf  # type: ignore
        pv_res = _pvf.analyze_scene_point_vector_field(scene, page_meta=meta)
        if isinstance(pv_res, dict) and not pv_res.get("skipped"):
            pv_summary = {
                "anchor_id": pv_res.get("anchor_id"),
                "anchor_mode": pv_res.get("anchor_mode"),
                "node_count": pv_res.get("node_count"),
                "explicit_count": pv_res.get("explicit_count"),
                "implicit_count": pv_res.get("implicit_count"),
                "implicit_kinds": pv_res.get("implicit_kinds") or [],
                "priority_chain": (pv_res.get("priority_chain") or [])[:8],
                "aesthetic": pv_res.get("aesthetic") or {},
                "intent_alignment": pv_res.get("intent_alignment") or {"status": "N/A"},
                "diagnostics": [d.get("code") for d in (pv_res.get("diagnostics") or [])],
            }
            existing_codes = {a.get("code") for a in advisories}
            for pd_item in (pv_res.get("diagnostics") or []):
                pcode = str(pd_item.get("code") or "")
                # Propagate high-signal Point-Vector & Dual-Graph diagnostics without duplicating v2.0 text-wall/image-before-context
                if pcode in {
                    "PV_INTENT_VISUAL_GRAVITY_MISMATCH",
                    "PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT",
                    "PV_CAUSAL_VECTOR_INVERSION",
                    "PV_DARKLINE_X_CROSSING",
                    "PV_STATIC_HEXAGON_NO_FLOW",
                } and pcode not in existing_codes:
                    advisories.append({
                        "code": pcode,
                        "severity": str(pd_item.get("severity") or "P1_WARN"),
                        "actual": pv_summary.get("intent_alignment") if pcode == "PV_INTENT_VISUAL_GRAVITY_MISMATCH" else pv_summary.get("aesthetic"),
                        "expected": "Point-Vector field aligned with reporting intent, reading gravity, and causal direction",
                        "message": str(pd_item.get("detail") or pcode),
                    })
                    existing_codes.add(pcode)
    except Exception:
        pv_summary = None

    return {
        "schema_version": SALIENCY_GATE_VERSION,
        "skipped": False,
        "gaze_mode": gaze_mode,
        "entry_anchor": entry_anchor,
        "body_block_count": len(raw_items),
        "focal_block_id": focal_block["block_id"],
        "focal_dominance_ratio": focal_dominance,
        "top1_to_top2_ratio": top1_to_top2,
        "micro_card_count": micro_card_count,
        "bottom_void_ratio": bottom_void_ratio,
        "scanpath_inversion": scanpath_inversion,
        "svg_structure": svg_summary or None,
        "point_vector_field": pv_summary,
        "predicted_scanpath": [
            {
                "scan_order": it["scan_order"],
                "block_id": it["block_id"],
                "saliency_share": it["saliency_share"],
                "saliency_rank": it["saliency_rank"],
                "box": it["box"],
            }
            for it in ordered
        ],
        "advisories": advisories,
    }


def analyze_build_dir_saliency(
    build_dir: Path,
    *,
    author: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run visual saliency & scanpath geometry analysis across all compiled scenes in a build dir."""
    root = Path(build_dir).resolve()
    receipt_p = root / "engine-receipt.json"
    if not receipt_p.is_file():
        return {"schema_version": SALIENCY_GATE_VERSION, "pages": [], "advisory_count": 0}

    receipt = json.loads(receipt_p.read_text(encoding="utf-8-sig"))
    author_pages_by_id: dict[str, dict[str, Any]] = {}
    lang = "zh"
    if isinstance(author, dict):
        brief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
        lang = str(brief.get("language") or "zh")
        for ap in (author.get("pages") or []):
            if isinstance(ap, dict) and ap.get("id"):
                author_pages_by_id[str(ap["id"])] = ap

    pages_out: list[dict[str, Any]] = []
    total_adv = 0
    for idx, p_rec in enumerate(receipt.get("pages") or [], start=1):
        pid = str(p_rec.get("id") or f"slide-{idx}")
        scene_rel = p_rec.get("scene")
        scene_p = (root / scene_rel) if isinstance(scene_rel, str) else None
        if scene_p is None or not scene_p.is_file():
            cands = sorted((root / "layout").glob(f"{idx:02d}_*.scene.json")) if (root / "layout").is_dir() else []
            scene_p = cands[0] if cands else None
        if scene_p is None or not scene_p.is_file():
            continue
        sc = json.loads(scene_p.read_text(encoding="utf-8-sig"))
        res = analyze_scene_saliency(sc, page_meta=author_pages_by_id.get(pid), language=lang)
        res["page_id"] = pid
        total_adv += len(res.get("advisories") or [])
        pages_out.append(res)

    return {
        "schema_version": SALIENCY_GATE_VERSION,
        "pages": pages_out,
        "advisory_count": total_adv,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze compiled slide scenes for visual saliency & scanpath geometry.")
    ap.add_argument("--build-dir", required=True, help="Compiled build output directory (containing engine-receipt.json)")
    ap.add_argument("--author", default=None, help="Optional author.json to also verify gaze_pattern & deductive_hops")
    args = ap.parse_args(argv)
    author_doc = json.loads(Path(args.author).read_text(encoding="utf-8-sig")) if args.author else None
    out = analyze_build_dir_saliency(Path(args.build_dir), author=author_doc)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
