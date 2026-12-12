"""Shared Slide Visual Feature Extractor (Training & Production Single Source of Truth).

Pure Python 3.10+ stdlib (zero third-party dependencies, `python -I` portable).

Both offline training (`evaluation/tools/item2_visual_slide_modeling.py`) and live
production diagnostics (`presentation_content_diagnostics.py`) MUST call the same
feature-computation primitives here so SlideAudit clutter/hierarchy features never
diverge between training and inference (no hardcoded `overlap_pair_ratio = 0.0`,
no `alignment_edge_count = max(4, 2*n)`, no CJK-only char substitution, and no
ancestor-container inflation of `focal_dominance_ratio`).
"""
from __future__ import annotations

import math
import re
from typing import Any
from xml.etree import ElementTree as ET


_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)")


def rect_union_area_norm(rects: list[tuple[float, float, float, float]]) -> float:
    """Exact 2D sweep-line union area of rectangles clipped to [0, 1]^2."""
    clipped: list[tuple[float, float, float, float]] = []
    for x, y, w, h in rects:
        x1 = max(0.0, min(1.0, float(x)))
        y1 = max(0.0, min(1.0, float(y)))
        x2 = max(0.0, min(1.0, float(x) + float(w)))
        y2 = max(0.0, min(1.0, float(y) + float(h)))
        if x2 > x1 and y2 > y1:
            clipped.append((x1, y1, x2, y2))
    if not clipped:
        return 0.0
    xs = sorted({r[0] for r in clipped} | {r[2] for r in clipped})
    total = 0.0
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        dx = xb - xa
        if dx <= 1e-9:
            continue
        intervals = sorted((r[1], r[3]) for r in clipped if r[0] <= xa + 1e-9 and r[2] >= xb - 1e-9)
        if not intervals:
            continue
        cur_a, cur_b = intervals[0]
        covered_y = 0.0
        for a, b in intervals[1:]:
            if a <= cur_b:
                if b > cur_b:
                    cur_b = b
            else:
                covered_y += cur_b - cur_a
                cur_a, cur_b = a, b
        covered_y += cur_b - cur_a
        total += dx * covered_y
    return round(min(1.0, max(0.0, total)), 6)


def compute_normalized_visual_features(
    rects: list[tuple[float, float, float, float]],
    *,
    text_box_count: int,
    visual_box_count: int,
    total_chars: int,
    focal_dominance_override: float | None = None,
    measurement_gaps: list[str] | None = None,
) -> dict[str, Any]:
    """Compute exact SlideAudit-aligned feature vector from normalized [0, 1] leaf rectangles."""
    clean_rects: list[tuple[float, float, float, float]] = []
    areas: list[float] = []
    x_edges: set[int] = set()
    y_edges: set[int] = set()
    for x, y, w, h in rects:
        if w <= 0.0 or h <= 0.0:
            continue
        if w >= 0.96 and h >= 0.96:
            continue
        clean_rects.append((x, y, w, h))
        areas.append(min(1.0, max(0.0, w * h)))
        x_edges.add(int(round(x * 20)))
        x_edges.add(int(round((x + w) * 20)))
        y_edges.add(int(round(y * 12)))
        y_edges.add(int(round((y + h) * 12)))

    union_area = rect_union_area_norm(clean_rects)
    whitespace_ratio = round(max(0.0, 1.0 - union_area), 6)
    n_rects = len(clean_rects)

    overlap_pairs = 0
    total_pairs = max(1, n_rects * (n_rects - 1) // 2)
    for i in range(n_rects):
        x1, y1, w1, h1 = clean_rects[i]
        for j in range(i + 1, n_rects):
            x2, y2, w2, h2 = clean_rects[j]
            ix = min(x1 + w1, x2 + w2) - max(x1, x2)
            iy = min(y1 + h1, y2 + h2) - max(y1, y2)
            if ix > 0.01 and iy > 0.01:
                inter = ix * iy
                min_a = max(1e-6, min(w1 * h1, w2 * h2))
                if inter / min_a >= 0.10:
                    overlap_pairs += 1
    overlap_pair_ratio = round(overlap_pairs / total_pairs, 6) if n_rects >= 2 else 0.0

    if focal_dominance_override is not None:
        focal_dom = round(float(focal_dominance_override), 4)
    elif len(areas) >= 2:
        sa = sorted(areas)
        mid = len(sa) // 2
        med_a = sa[mid] if len(sa) % 2 == 1 else (sa[mid - 1] + sa[mid]) / 2.0
        focal_dom = round(min(25.0, max(sa) / max(0.005, med_a)), 4)
    elif len(areas) == 1:
        focal_dom = 2.0
    else:
        focal_dom = 1.0

    align_edges = len(x_edges) + len(y_edges)
    tb = max(0, int(text_box_count))
    vb = max(0, int(visual_box_count))
    tc = max(0, int(total_chars))
    gaps = list(measurement_gaps or [])

    return {
        "schema": "htr.visual-features.v1",
        "feature_completeness": "partial" if gaps else "complete",
        "measurement_gaps": gaps,
        "raw": {
            "element_count": n_rects,
            "text_box_count": tb,
            "visual_box_count": vb,
            "total_chars": tc,
            "union_occupied_ratio": union_area,
            "whitespace_ratio": whitespace_ratio,
            "focal_dominance_ratio": focal_dom,
            "overlap_pair_ratio": overlap_pair_ratio,
            "alignment_edge_count": align_edges,
        },
        "model_features": {
            "log_element_count": round(math.log1p(n_rects), 6),
            "text_box_ratio": round(tb / max(1.0, float(tb + vb)), 6),
            "visual_box_count": round(math.log1p(vb), 6),
            "log_total_chars": round(math.log1p(tc), 6),
            "union_occupied_ratio": union_area,
            "whitespace_ratio": whitespace_ratio,
            "focal_dominance_ratio": round(math.log1p(max(0.0, focal_dom)), 6),
            "overlap_pair_ratio": overlap_pair_ratio,
            "alignment_edge_count": round(math.log1p(align_edges), 6),
        },
    }


def _parse_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    m = _NUM_RE.search(str(val))
    return float(m.group(0)) if m else default


def _parse_translate(transform: str | None) -> tuple[float, float, float, float]:
    """Extract (tx, ty, sx, sy) from simple SVG translate/scale transforms."""
    if not transform:
        return 0.0, 0.0, 1.0, 1.0
    tx, ty, sx, sy = 0.0, 0.0, 1.0, 1.0
    m_tr = re.search(r"translate\(\s*([^)]+)\)", transform)
    if m_tr:
        nums = [float(x) for x in _NUM_RE.findall(m_tr.group(1))]
        if len(nums) >= 1:
            tx = nums[0]
        if len(nums) >= 2:
            ty = nums[1]
    m_sc = re.search(r"scale\(\s*([^)]+)\)", transform)
    if m_sc:
        nums = [float(x) for x in _NUM_RE.findall(m_sc.group(1))]
        if len(nums) == 1:
            sx = sy = nums[0]
        elif len(nums) >= 2:
            sx, sy = nums[0], nums[1]
    return tx, ty, sx, sy


def compute_sibling_focal_dominance(
    layout_report: dict[str, Any] | None,
    authored_page: dict[str, Any] | None,
    canvas: tuple[float, float] = (1280.0, 720.0),
) -> tuple[float | None, str]:
    """Compute focal dominance comparing same-level siblings (excluding ancestor containers).

    If authored blocks explicitly declare `focus_role: "focal"` and `"context"` siblings (e.g.
    inside a `split` container), directly compares focal slot area / context slot area so an
    undersized right-hand focal panel is NEVER falsely inflated by parent wrappers.
    """
    w_c, h_c = float(canvas[0] or 1280.0), float(canvas[1] or 720.0)
    c_area = max(1.0, w_c * h_c)
    if not isinstance(layout_report, dict):
        return None, "no_layout_report"
    nodes = [n for n in (layout_report.get("nodes") or []) if isinstance(n, dict)]
    if not nodes:
        return None, "no_layout_nodes"

    # Build node lookup and parent->children map
    by_id: dict[str, dict[str, Any]] = {}
    children_of: dict[str | None, list[dict[str, Any]]] = {}
    for nd in nodes:
        nid = str(nd.get("node_id") or nd.get("id") or "")
        if nid:
            by_id[nid] = nd
        children_of.setdefault(nd.get("parent_id"), []).append(nd)

    # 1) Check explicit focal vs context sibling slots declared in authored_page
    focal_ids: list[str] = []
    context_ids: list[str] = []

    def _scan_roles(obj: Any) -> None:
        if isinstance(obj, list):
            for x in obj:
                _scan_roles(x)
        elif isinstance(obj, dict):
            fr = str(obj.get("focus_role") or "").strip().lower()
            bid = str(obj.get("id") or "").strip()
            if bid and fr == "focal":
                focal_ids.append(bid)
            elif bid and fr == "context":
                context_ids.append(bid)
            for ck in ("blocks", "items", "children", "columns"):
                if ck in obj:
                    _scan_roles(obj[ck])

    if isinstance(authored_page, dict):
        _scan_roles(authored_page)

    def _find_frame_area(bid: str) -> float | None:
        for cand_id in (f"{bid}--focus-wrap", bid):
            nd = by_id.get(cand_id)
            if nd and isinstance(nd.get("frame"), list) and len(nd["frame"]) == 4:
                fw, fh = float(nd["frame"][2]), float(nd["frame"][3])
                if fw > 0 and fh > 0:
                    return (fw * fh) / c_area
        return None

    if focal_ids and context_ids:
        f_areas = [a for a in (_find_frame_area(bid) for bid in focal_ids) if a is not None]
        c_areas = [a for a in (_find_frame_area(bid) for bid in context_ids) if a is not None]
        if f_areas and c_areas:
            ratio = round(min(25.0, max(f_areas) / max(0.005, max(c_areas))), 4)
            return ratio, "declared_focal_vs_context_siblings"

    # 2) Otherwise compare true leaf nodes only (exclude ancestor containers with children!)
    leaf_areas: list[float] = []
    for nd in nodes:
        nid = nd.get("node_id") or nd.get("id")
        if children_of.get(nid):
            continue  # ancestor container — MUST NOT inflate focal dominance!
        fr = nd.get("frame")
        if isinstance(fr, list) and len(fr) == 4:
            fw, fh = float(fr[2]), float(fr[3])
            if fw > 0 and fh > 0 and not (fw >= 0.94 * w_c and fh >= 0.94 * h_c):
                # Exclude hairline rules (< 4px tall or wide)
                if fw >= 8.0 and fh >= 8.0:
                    leaf_areas.append(min(1.0, (fw * fh) / c_area))
    if len(leaf_areas) >= 2:
        sa = sorted(leaf_areas)
        mid = len(sa) // 2
        med_a = sa[mid] if len(sa) % 2 == 1 else (sa[mid - 1] + sa[mid]) / 2.0
        return round(min(25.0, max(sa) / max(0.005, med_a)), 4), "leaf_nodes_only"
    if len(leaf_areas) == 1:
        return 2.0, "single_leaf"
    return None, "no_leaf_frames"


def extract_visual_features_from_rendered_page(
    rendered_svg: str | None,
    layout_report: dict[str, Any] | None,
    *,
    canvas: tuple[float, float] = (1280.0, 720.0),
    authored_page: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract SlideAudit-identical visual features from rendered SVG + layout leaves."""
    w_c = max(1.0, float(canvas[0] or 1280.0))
    h_c = max(1.0, float(canvas[1] or 720.0))
    rects: list[tuple[float, float, float, float]] = []
    text_boxes = 0
    visual_boxes = 0
    total_chars = 0
    measurement_gaps: list[str] = []

    if isinstance(rendered_svg, str) and rendered_svg.strip():
        try:
            root = ET.fromstring(rendered_svg)
        except ET.ParseError:
            root = None
            measurement_gaps.append("rendered_svg_parse_error")
        if root is not None:
            def _walk_svg(el: ET.Element, ox: float, oy: float, sx: float, sy: float) -> None:
                nonlocal text_boxes, visual_boxes, total_chars
                if el.get("data-pptx-layer") in {"master", "layout"}:
                    return
                if el.get("opacity") == "0" or el.get("visibility") == "hidden":
                    return
                tx, ty, lsx, lsy = _parse_translate(el.get("transform"))
                nx = ox + tx * sx
                ny = oy + ty * sy
                nsx = sx * lsx
                nsy = sy * lsy
                tag = el.tag.rsplit("}", 1)[-1]
                if tag == "svg" and el is not root:
                    # Nested <svg x= y= width= height= viewBox=...>
                    ex = nx + _parse_float(el.get("x"), 0.0) * nsx
                    ey = ny + _parse_float(el.get("y"), 0.0) * nsy
                    ew = _parse_float(el.get("width"), 0.0) * nsx
                    eh = _parse_float(el.get("height"), 0.0) * nsy
                    vb = el.get("viewBox")
                    csx, csy = nsx, nsy
                    if vb and ew > 0 and eh > 0:
                        vnums = [float(v) for v in _NUM_RE.findall(vb)]
                        if len(vnums) == 4 and vnums[2] > 0 and vnums[3] > 0:
                            csx = ew / vnums[2]
                            csy = eh / vnums[3]
                            ex -= vnums[0] * csx
                            ey -= vnums[1] * csy
                    for ch in el:
                        _walk_svg(ch, ex, ey, csx, csy)
                    return
                if tag == "rect":
                    rw = _parse_float(el.get("width"), 0.0) * nsx
                    rh = _parse_float(el.get("height"), 0.0) * nsy
                    rx = nx + _parse_float(el.get("x"), 0.0) * nsx
                    ry = ny + _parse_float(el.get("y"), 0.0) * nsy
                    if rw >= 4.0 and rh >= 4.0:
                        nrw, nrh = rw / w_c, rh / h_c
                        if not (nrw >= 0.94 and nrh >= 0.94):
                            rects.append((rx / w_c, ry / h_c, nrw, nrh))
                            visual_boxes += 1
                elif tag == "circle":
                    r = _parse_float(el.get("r"), 0.0)
                    cx = nx + _parse_float(el.get("cx"), 0.0) * nsx
                    cy = ny + _parse_float(el.get("cy"), 0.0) * nsy
                    rw, rh = 2 * r * nsx, 2 * r * nsy
                    if rw >= 4.0 and rh >= 4.0:
                        rects.append(((cx - r * nsx) / w_c, (cy - r * nsy) / h_c, rw / w_c, rh / h_c))
                        visual_boxes += 1
                elif tag == "ellipse":
                    rx_v = _parse_float(el.get("rx"), 0.0) * nsx
                    ry_v = _parse_float(el.get("ry"), 0.0) * nsy
                    cx = nx + _parse_float(el.get("cx"), 0.0) * nsx
                    cy = ny + _parse_float(el.get("cy"), 0.0) * nsy
                    if rx_v * 2 >= 4.0 and ry_v * 2 >= 4.0:
                        rects.append(((cx - rx_v) / w_c, (cy - ry_v) / h_c, (2 * rx_v) / w_c, (2 * ry_v) / h_c))
                        visual_boxes += 1
                elif tag == "polygon":
                    pts = [float(v) for v in _NUM_RE.findall(el.get("points") or "")]
                    if len(pts) >= 6:
                        pxs = [nx + pts[i] * nsx for i in range(0, len(pts) - 1, 2)]
                        pys = [ny + pts[i + 1] * nsy for i in range(0, len(pts) - 1, 2)]
                        rw, rh = max(pxs) - min(pxs), max(pys) - min(pys)
                        if rw >= 4.0 and rh >= 4.0:
                            rects.append((min(pxs) / w_c, min(pys) / h_c, rw / w_c, rh / h_c))
                            visual_boxes += 1
                elif tag == "text":
                    txt = re.sub(r"\s+", "", "".join(el.itertext()))
                    if txt:
                        total_chars += len(txt)
                        text_boxes += 1
                        fs = max(9.0, _parse_float(el.get("font-size"), 14.0)) * nsy
                        # Estimate bounding box of rendered SVG text run
                        cjk_n = sum(1 for ch in txt if "\u4e00" <= ch <= "\u9fff")
                        other_n = len(txt) - cjk_n
                        est_w = max(fs, (cjk_n * 1.0 + other_n * 0.56) * fs)
                        est_h = fs * 1.25
                        tx_pos = nx + _parse_float(el.get("x"), 0.0) * nsx
                        ty_pos = ny + _parse_float(el.get("y"), 0.0) * nsy
                        anc = str(el.get("text-anchor") or "start").strip().lower()
                        if anc == "middle":
                            tx_pos -= est_w / 2.0
                        elif anc == "end":
                            tx_pos -= est_w
                        rects.append((tx_pos / w_c, (ty_pos - fs) / h_c, min(w_c, est_w) / w_c, est_h / h_c))
                elif tag == "image":
                    rw = _parse_float(el.get("width"), 0.0) * nsx
                    rh = _parse_float(el.get("height"), 0.0) * nsy
                    rx = nx + _parse_float(el.get("x"), 0.0) * nsx
                    ry = ny + _parse_float(el.get("y"), 0.0) * nsy
                    if rw >= 4.0 and rh >= 4.0 and not (rw / w_c >= 0.94 and rh / h_c >= 0.94):
                        rects.append((rx / w_c, ry / h_c, rw / w_c, rh / h_c))
                        visual_boxes += 1
                        measurement_gaps.append(f"opaque_raster_image:{el.get('id') or 'img'}")
                else:
                    for ch in el:
                        _walk_svg(ch, nx, ny, nsx, nsy)

            _walk_svg(root, 0.0, 0.0, 1.0, 1.0)
    else:
        measurement_gaps.append("rendered_svg_unavailable")

    # Fallback to leaf layout frames if rendered_svg was unavailable
    if not rects and isinstance(layout_report, dict):
        nodes = [n for n in (layout_report.get("nodes") or []) if isinstance(n, dict)]
        parent_ids = {n.get("parent_id") for n in nodes if n.get("parent_id") is not None}
        for nd in nodes:
            nid = nd.get("node_id") or nd.get("id")
            if nid in parent_ids:
                continue
            fr = nd.get("frame")
            if isinstance(fr, list) and len(fr) == 4:
                fw, fh = float(fr[2]), float(fr[3])
                if fw >= 4.0 and fh >= 4.0 and not (fw >= 0.94 * w_c and fh >= 0.94 * h_c):
                    rects.append((float(fr[0]) / w_c, float(fr[1]) / h_c, fw / w_c, fh / h_c))
                    visual_boxes += 1

    focal_override, focal_method = compute_sibling_focal_dominance(layout_report, authored_page, canvas)
    feats = compute_normalized_visual_features(
        rects,
        text_box_count=text_boxes,
        visual_box_count=visual_boxes,
        total_chars=total_chars,
        focal_dominance_override=focal_override,
        measurement_gaps=measurement_gaps,
    )
    feats["focal_dominance_method"] = focal_method
    return feats
