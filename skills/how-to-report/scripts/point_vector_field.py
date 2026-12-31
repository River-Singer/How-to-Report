#!/usr/bin/env python3
"""Whole-Canvas Point-Vector Field & Dual-Graph Differential Audit Engine (`point_vector_field.py` · v1.0).

Pure Python 3.10+ stdlib module shared across `how-to-report` (`check-svg`, `doctor`)
and `report-audit` (`inspect-brief`, `saliency_gate`).

First-Principles Foundation:
  Every presentation slide is abstracted into a weighted cognitive vector field:
      F_actual = (Points P, Explicit Vectors V_exp ["明线"], Implicit Vectors V_imp ["暗线"])
  and audited across three orthogonal layers:
    1. Dual-Graph Intent vs Visual Gravity (`F_actual (-) F_intent`):
       `PV_INTENT_VISUAL_GRAVITY_MISMATCH` catches "head-heavy / buried-goal" slides where
       supporting examples hijack visual origin #1 while the core thesis/goal is starved at the bottom.
    2. Explicit vs Reading/Causal Direction:
       `PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT` catches backwards flow arrows fighting reading gravity;
       `PV_CAUSAL_VECTOR_INVERSION` catches explicit causal arrowheads pointing FROM action/goal nodes
       backward AT historical precedent/case evidence (Effect -> Cause inversion).
    3. Implicit Dark-Line & Structural Hygiene (6 Perceptual Dark-Line Generators):
       `contour_slope`, `radial_centroid`, `semantic_pointer`, `ordinal_chain` / `similarity_pair`
       (including 2x2 checkerboard diagonals with semantic-binding flip), `alignment_spine`,
       and `salience_gradient` — catching `PV_DARKLINE_X_CROSSING`, `PV_IMAGE_BEFORE_CONTEXT_INVERSION`,
       `PV_STATIC_HEXAGON_NO_FLOW`, `PV_ORPHAN_ISLAND_DISCONNECT`, and `PV_TEXT_WALL_STATIC`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from typing import Any
import xml.etree.ElementTree as ET

POINT_VECTOR_FIELD_VERSION = "2.0"

SLIDE_W = 1280.0
SLIDE_H = 720.0
BODY_AREA = SLIDE_W * (655.0 - 110.0)

_HEX_RE = re.compile(r"#?([0-9a-fA-F]{6})\b")
_ORDINAL_PATTERNS = (
    re.compile(r"^\s*0?([1-9])\b"),
    re.compile(r"^\s*([①②③④⑤⑥⑦⑧⑨])"),
    re.compile(r"^\s*([一二三四五六七八九])[、\.．]"),
    re.compile(r"第([一二三四五六七八九1-9])步"),
    re.compile(r"端([一二三四五六七八九1-9])"),
    re.compile(r"(?:案例|场景|办公场景|阶段)([一二三四五六七八九1-9])"),
)
_CN_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
    "①": 1, "②": 2, "③": 3, "④": 4, "⑤": 5, "⑥": 6, "⑦": 7, "⑧": 8, "⑨": 9,
}

# Semantic role heuristics for Dual-Graph Intent Alignment & Causal Direction Checking
_GOAL_THESIS_RE = re.compile(
    r"宣传目标|工作目标|核心目标|行动目标|目标|举措|行动方案|核心结论|总体定位|核心定位|应对策略|核心策略|决策建议|建议"
    r"|core\s+goal|objective|target\s+state|recommendation|action\s+plan|conclusion",
    re.IGNORECASE,
)
_EVIDENCE_CASE_RE = re.compile(
    r"案例|例证|实例|示例|实测|事故|入侵|失款|泄密|翻墙|罚没|通报|现状痛点|历史教训|标杆案例"
    r"|宝马|长城|博世|case\s+study|incident|example|benchmark|evidence",
    re.IGNORECASE,
)
_NON_CONTENT_ROLES = frozenset({"cover", "divider", "closing", "ending", "toc", "chapter"})


@dataclass
class PointNode:
    id: str
    label: str
    x0: float
    y0: float
    x1: float
    y1: float
    modality: str = "text"          # text | chart | image | table | hub | diagram_node | banner | chevron
    hue_family: str = "neutral"     # neutral | navy | blue_accent | red_alert | green_ok
    ordinal: int | None = None
    visual_mass: float = 1.0
    contrast_pop: float = 0.0
    source_layer: str = "layout"    # layout | svg | derived
    is_circle: bool = False
    radius: float = 0.0
    priority_rank: int = 0
    is_anchor: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def w(self) -> float:
        return max(1.0, self.x1 - self.x0)

    @property
    def h(self) -> float:
        return max(1.0, self.y1 - self.y0)

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def area(self) -> float:
        return self.w * self.h

    @property
    def reading_potential(self) -> float:
        """Top-Left reading gravity potential Phi in [0, 1]. Smaller = earlier default reading."""
        return 0.65 * (self.y0 / SLIDE_H) + 0.35 * (self.x0 / SLIDE_W)


@dataclass
class VectorEdge:
    src_id: str | None
    dst_id: str | None
    x1: float
    y1: float
    x2: float
    y2: float
    layer: str              # "explicit" | "implicit"
    kind: str
    label: str = ""
    strength: float = 1.0
    curved_mid: tuple[float, float] | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def dx(self) -> float:
        return self.x2 - self.x1

    @property
    def dy(self) -> float:
        return self.y2 - self.y1

    @property
    def length(self) -> float:
        return math.hypot(self.dx, self.dy)


# ---------------------------------------------------------------------------
# Color, Ordinal & Computational Geometry Utilities
# ---------------------------------------------------------------------------

def _parse_hex_rgb(val: Any) -> tuple[int, int, int] | None:
    if not isinstance(val, str):
        return None
    m = _HEX_RE.search(val.strip())
    if not m:
        return None
    hx = m.group(1)
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def _classify_hue(rgb: tuple[int, int, int] | None) -> tuple[str, float]:
    if rgb is None:
        return "neutral", 0.0
    r, g, b = rgb
    mx, mn = max(r, g, b), min(r, g, b)
    sat = (mx - mn) / max(1, mx)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    pop = min(0.75, (0.42 * sat if sat >= 0.40 else 0.14 * sat) + 0.30 * abs(0.96 - lum))
    if sat < 0.22:
        if lum < 0.35:
            return "navy", round(pop, 3)
        return "neutral", round(pop, 3)
    if r >= 150 and r > g * 1.45 and r > b * 1.45:
        return "red_alert", round(pop, 3)
    if b >= 120 and b > r * 1.25:
        return ("navy" if lum < 0.32 else "blue_accent"), round(pop, 3)
    if g >= 120 and g > r * 1.2 and g > b * 1.1:
        return "green_ok", round(pop, 3)
    return "neutral", round(pop, 3)


def _parse_ordinal(text: str) -> int | None:
    if not text:
        return None
    for pat in _ORDINAL_PATTERNS:
        m = pat.search(text)
        if m:
            tok = m.group(1)
            if tok in _CN_NUM:
                return _CN_NUM[tok]
            if tok.isascii() and tok.isdigit():
                return int(tok)
    return None


def _parse_float(raw: Any, default: float = 0.0) -> float:
    if raw is None:
        return default
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)", str(raw))
    return float(m.group(1)) if m else default


def _svg_local_tag(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1].lower()


def _segments_intersect(
    a1: tuple[float, float], a2: tuple[float, float],
    b1: tuple[float, float], b2: tuple[float, float],
    margin: float = 0.08,
) -> tuple[float, float] | None:
    """Return interior intersection point (x, y) of segments a1-a2 and b1-b2, or None."""
    x1, y1 = a1
    x2, y2 = a2
    x3, y3 = b1
    x4, y4 = b2
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-6:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    if margin < t < (1.0 - margin) and margin < u < (1.0 - margin):
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


def _point_in_box(px: float, py: float, x0: float, y0: float, x1: float, y1: float, pad: float = 8.0) -> bool:
    return (x0 - pad) <= px <= (x1 + pad) and (y0 - pad) <= py <= (y1 + pad)


def _nearest_node(px: float, py: float, nodes: list[PointNode], max_dist: float = 120.0) -> PointNode | None:
    best = None
    best_d = 1e9
    for n in nodes:
        dx = max(n.x0 - px, 0.0, px - n.x1)
        dy = max(n.y0 - py, 0.0, py - n.y1)
        d = math.hypot(dx, dy)
        if d < best_d and d <= max_dist:
            best_d = d
            best = n
    return best


def _clip_segment_to_boxes(p1: PointNode, p2: PointNode, pad: float = 6.0) -> tuple[float, float, float, float]:
    x1, y1 = p1.cx, p1.cy
    x2, y2 = p2.cx, p2.cy
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-3:
        return x1, y1, x2, y2
    ux, uy = dx / L, dy / L

    def _exit_dist(node: PointNode, vx: float, vy: float) -> float:
        if node.is_circle and node.radius > 0:
            return min(node.radius + pad, L * 0.35)
        hw = node.w / 2.0 + pad
        hh = node.h / 2.0 + pad
        tx = hw / abs(vx) if abs(vx) > 1e-6 else 1e9
        ty = hh / abs(vy) if abs(vy) > 1e-6 else 1e9
        return min(tx, ty, L * 0.38)

    d1 = _exit_dist(p1, ux, uy)
    d2 = _exit_dist(p2, -ux, -uy)
    if d1 + d2 >= L - 16.0:
        d1 = L * 0.18
        d2 = L * 0.18
    return x1 + ux * d1, y1 + uy * d1, x2 - ux * d2, y2 - uy * d2


def classify_svg_polygon(pts: list[tuple[float, float]]) -> dict[str, Any]:
    """First-principles computational geometry classifier for SVG polygons."""
    if len(pts) < 3:
        return {"kind": "unknown"}
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)

    # 1. Triangle arrowhead (exact isosceles equal-leg apex rule works for wide AND acute arrows)
    if len(pts) == 3:
        best_i = 0
        best_score = 1e18
        for i in range(3):
            p = pts[i]
            o1, o2 = pts[(i + 1) % 3], pts[(i + 2) % 3]
            d1 = math.hypot(p[0] - o1[0], p[1] - o1[1])
            d2 = math.hypot(p[0] - o2[0], p[1] - o2[1])
            base = math.hypot(o1[0] - o2[0], o1[1] - o2[1])
            score = abs(d1 - d2) * 100.0 + base * 0.01
            if score < best_score:
                best_score = score
                best_i = i
        apex = pts[best_i]
        o1, o2 = pts[(best_i + 1) % 3], pts[(best_i + 2) % 3]
        base_mid = ((o1[0] + o2[0]) / 2.0, (o1[1] + o2[1]) / 2.0)
        if max(w, h) <= 80.0:
            return {
                "kind": "triangle_arrow",
                "tail": base_mid,
                "tip": apex,
                "bbox": (x0, y0, x1, y1),
            }

    # Signed cross products for concavity detection
    n = len(pts)
    crosses: list[float] = []
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        crosses.append((p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0]))
    pos = [c for c in crosses if c > 1e-3]
    neg = [c for c in crosses if c < -1e-3]
    concave_count = min(len(pos), len(neg))
    majority_sign = 1.0 if len(pos) >= len(neg) else -1.0
    concave_idxs = [i for i, c in enumerate(crosses) if c * majority_sign < -1e-3]

    # 2. Block single arrow (7 vertices, 2 concave barb corners)
    if len(pts) == 7 and concave_count == 2:
        cx_mid, cy_mid = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        left_verts = [p for p in pts if abs(p[0] - x0) < 3.0]
        right_verts = [p for p in pts if abs(p[0] - x1) < 3.0]
        top_verts = [p for p in pts if abs(p[1] - y0) < 3.0]
        bot_verts = [p for p in pts if abs(p[1] - y1) < 3.0]
        if len(left_verts) == 1 and len(right_verts) == 2:
            return {"kind": "block_arrow", "tail": (x1, cy_mid), "tip": left_verts[0], "bbox": (x0, y0, x1, y1)}
        if len(right_verts) == 1 and len(left_verts) == 2:
            return {"kind": "block_arrow", "tail": (x0, cy_mid), "tip": right_verts[0], "bbox": (x0, y0, x1, y1)}
        if len(top_verts) == 1 and len(bot_verts) == 2:
            return {"kind": "block_arrow", "tail": (cx_mid, y1), "tip": top_verts[0], "bbox": (x0, y0, x1, y1)}
        if len(bot_verts) == 1 and len(top_verts) == 2:
            return {"kind": "block_arrow", "tail": (cx_mid, y0), "tip": bot_verts[0], "bbox": (x0, y0, x1, y1)}

    # 3. Double-headed wide arrow (>= 10 vertices, >= 4 concavities)
    if len(pts) >= 10 and concave_count >= 4 and w >= h * 2.5:
        cy_mid = (y0 + y1) / 2.0
        return {
            "kind": "double_arrow",
            "left_tip": (x0, cy_mid),
            "right_tip": (x1, cy_mid),
            "center": ((x0 + x1) / 2.0, cy_mid),
            "bbox": (x0, y0, x1, y1),
        }

    # 4. Directional chevron vs symmetric static hexagon (5-6 vertices)
    if len(pts) in (5, 6) and w >= 70 and h >= 24:
        left_verts = [p for p in pts if abs(p[0] - x0) < 3.0]
        right_verts = [p for p in pts if abs(p[0] - x1) < 3.0]
        if concave_count == 1:
            notch = pts[concave_idxs[0]]
            if notch[0] < (x0 + x1) / 2.0 and len(right_verts) == 1:
                return {"kind": "chevron_right", "tail": notch, "tip": right_verts[0], "bbox": (x0, y0, x1, y1)}
            if notch[0] > (x0 + x1) / 2.0 and len(left_verts) == 1:
                return {"kind": "chevron_left", "tail": notch, "tip": left_verts[0], "bbox": (x0, y0, x1, y1)}
        elif concave_count == 0 and len(left_verts) == 2 and len(right_verts) == 1:
            return {"kind": "chevron_right", "tail": (x0, (y0 + y1) / 2.0), "tip": right_verts[0], "bbox": (x0, y0, x1, y1)}
        elif concave_count == 0 and len(left_verts) == 1 and len(right_verts) == 1:
            return {"kind": "static_hexagon", "bbox": (x0, y0, x1, y1)}

    # 5. Trapezoid (pyramid / funnel tier)
    if len(pts) == 4 and concave_count == 0:
        top_pts = [p for p in pts if abs(p[1] - y0) < 5.0]
        bot_pts = [p for p in pts if abs(p[1] - y1) < 5.0]
        if len(top_pts) == 2 and len(bot_pts) == 2:
            tw = abs(top_pts[1][0] - top_pts[0][0])
            bw = abs(bot_pts[1][0] - bot_pts[0][0])
            if abs(tw - bw) > 12.0:
                return {"kind": "trapezoid", "top_w": tw, "bot_w": bw, "bbox": (x0, y0, x1, y1)}

    return {"kind": "polygon_node", "bbox": (x0, y0, x1, y1)}


# ---------------------------------------------------------------------------
# SVG Internal Point + Explicit Vector Extractor
# ---------------------------------------------------------------------------

def extract_svg_point_vector_primitives(
    svg_raw: str,
    frame: tuple[float, float, float, float] | None = None,
    prefix: str = "svg",
) -> tuple[list[PointNode], list[VectorEdge], list[dict[str, Any]]]:
    """Extract internal Points, Explicit Vectors (明线), and symmetry axis dividers from SVG XML."""
    if not isinstance(svg_raw, str) or "<" not in svg_raw:
        return [], [], []
    try:
        root = ET.fromstring(svg_raw)
    except ET.ParseError:
        return [], [], []

    vb = str(root.get("viewBox") or "").split()
    if len(vb) == 4:
        vx0, vy0, vw, vh = [_parse_float(v) for v in vb]
    else:
        vx0, vy0 = 0.0, 0.0
        vw = _parse_float(root.get("width"), 1180.0)
        vh = _parse_float(root.get("height"), 480.0)
    vw, vh = max(1.0, vw), max(1.0, vh)
    if frame is None:
        fx, fy, fw, fh = 0.0, 0.0, vw, vh
    else:
        fx, fy, fw, fh = frame
    sx, sy = fw / vw, fh / vh

    def _mx(x: float) -> float:
        return fx + (x - vx0) * sx

    def _my(y: float) -> float:
        return fy + (y - vy0) * sy

    raw_rects: list[dict[str, Any]] = []
    raw_circles: list[dict[str, Any]] = []
    raw_poly_nodes: list[dict[str, Any]] = []
    raw_texts: list[dict[str, Any]] = []
    raw_lines: list[dict[str, Any]] = []
    raw_arcs: list[dict[str, Any]] = []
    raw_tri_arrows: list[dict[str, Any]] = []
    explicit_vectors: list[VectorEdge] = []
    axis_dividers: list[dict[str, Any]] = []
    vb_area = vw * vh

    for el in root.iter():
        tag = _svg_local_tag(el)
        fill = str(el.get("fill") or "")
        stroke = str(el.get("stroke") or "")
        dash = str(el.get("stroke-dasharray") or "")

        if tag == "rect":
            x, y = _parse_float(el.get("x")), _parse_float(el.get("y"))
            w, h = _parse_float(el.get("width")), _parse_float(el.get("height"))
            if w <= 1 or h <= 1 or (w * h) >= vb_area * 0.88 or w < 18 or h < 18:
                continue
            raw_rects.append({
                "x0": _mx(x), "y0": _my(y), "x1": _mx(x + w), "y1": _my(y + h),
                "fill": fill, "stroke": stroke, "area": (w * sx) * (h * sy),
            })

        elif tag == "circle":
            cx, cy, r = _parse_float(el.get("cx")), _parse_float(el.get("cy")), _parse_float(el.get("r"))
            if r < 24 or not fill or fill.lower() == "none":
                continue
            rm = r * (sx + sy) / 2.0
            raw_circles.append({
                "cx": _mx(cx), "cy": _my(cy), "r": rm,
                "x0": _mx(cx - r), "y0": _my(cy - r), "x1": _mx(cx + r), "y1": _my(cy + r),
                "fill": fill, "stroke": stroke, "area": math.pi * rm * rm,
            })

        elif tag == "text":
            txt = " ".join("".join(el.itertext()).split()).strip()
            if not txt:
                continue
            x, y = _parse_float(el.get("x")), _parse_float(el.get("y"))
            fs = _parse_float(el.get("font-size"), 14.0) * sy
            raw_texts.append({"x": _mx(x), "y": _my(y), "fs": fs, "text": txt, "fill": fill})

        elif tag == "line":
            x1, y1 = _mx(_parse_float(el.get("x1"))), _my(_parse_float(el.get("y1")))
            x2, y2 = _mx(_parse_float(el.get("x2"))), _my(_parse_float(el.get("y2")))
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 8:
                continue
            if abs(x1 - x2) < 4 and L > fh * 0.45 and abs(x1 - (fx + fw / 2.0)) < 45 and bool(dash):
                axis_dividers.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "orientation": "vertical"})
                continue
            raw_lines.append({
                "x1": x1, "y1": y1, "x2": x2, "y2": y2, "stroke": stroke, "dash": dash,
                "marker_end": bool(el.get("marker-end") or el.get("data-htr-end-arrow")),
                "marker_start": bool(el.get("marker-start") or el.get("data-htr-start-arrow")),
            })

        elif tag == "polyline":
            nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", str(el.get("points") or ""))]
            if len(nums) >= 4:
                pts = [(_mx(nums[i]), _my(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
                raw_lines.append({
                    "x1": pts[0][0], "y1": pts[0][1], "x2": pts[-1][0], "y2": pts[-1][1],
                    "pts": pts, "stroke": stroke, "dash": dash,
                    "marker_end": bool(el.get("marker-end")), "marker_start": bool(el.get("marker-start")),
                    "is_polyline": True,
                })

        elif tag == "polygon":
            nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", str(el.get("points") or ""))]
            if len(nums) >= 6:
                pts = [(_mx(nums[i]), _my(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
                cls = classify_svg_polygon(pts)
                ck = cls["kind"]
                if ck == "triangle_arrow":
                    raw_tri_arrows.append({**cls, "fill": fill})
                elif ck == "block_arrow":
                    t, tip = cls["tail"], cls["tip"]
                    explicit_vectors.append(VectorEdge(
                        None, None, t[0], t[1], tip[0], tip[1],
                        "explicit", "bilateral_arrow", "block_arrow", meta={"fill": fill},
                    ))
                elif ck == "double_arrow":
                    c, lt, rt = cls["center"], cls["left_tip"], cls["right_tip"]
                    explicit_vectors.append(VectorEdge(None, None, c[0], c[1], lt[0], lt[1], "explicit", "bilateral_arrow", "bilateral_left"))
                    explicit_vectors.append(VectorEdge(None, None, c[0], c[1], rt[0], rt[1], "explicit", "bilateral_arrow", "bilateral_right"))
                elif ck in ("chevron_right", "chevron_left", "static_hexagon", "trapezoid", "polygon_node"):
                    bx0, by0, bx1, by1 = cls["bbox"]
                    raw_poly_nodes.append({
                        "x0": bx0, "y0": by0, "x1": bx1, "y1": by1,
                        "fill": fill, "stroke": stroke, "area": (bx1 - bx0) * (by1 - by0),
                        "poly_kind": ck, "cls": cls,
                    })

        elif tag == "path":
            d = str(el.get("d") or "").strip()
            m_arc = re.match(
                r"M\s*(-?\d+(?:\.\d+)?)[,\s]+(-?\d+(?:\.\d+)?)\s*A\s*(-?\d+(?:\.\d+)?)[,\s]+(-?\d+(?:\.\d+)?)\s+\d+\s+\d+[,\s]+(\d)\s+(-?\d+(?:\.\d+)?)[,\s]+(-?\d+(?:\.\d+)?)",
                d, re.IGNORECASE,
            )
            if m_arc:
                ax1, ay1 = _mx(float(m_arc.group(1))), _my(float(m_arc.group(2)))
                arx = float(m_arc.group(3)) * sx
                sweep = int(m_arc.group(5))
                ax2, ay2 = _mx(float(m_arc.group(6))), _my(float(m_arc.group(7)))
                raw_arcs.append({"x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2, "r": arx, "sweep": sweep, "stroke": stroke})
            elif d.upper().endswith("Z") and ("L" in d.upper()):
                nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
                if len(nums) >= 12:
                    pts = [(_mx(nums[i]), _my(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
                    cls = classify_svg_polygon(pts)
                    if cls["kind"] == "double_arrow":
                        c, lt, rt = cls["center"], cls["left_tip"], cls["right_tip"]
                        explicit_vectors.append(VectorEdge(None, None, c[0], c[1], lt[0], lt[1], "explicit", "bilateral_arrow", "bilateral_left"))
                        explicit_vectors.append(VectorEdge(None, None, c[0], c[1], rt[0], rt[1], "explicit", "bilateral_arrow", "bilateral_right"))
                    elif cls["kind"] == "block_arrow":
                        t, tip = cls["tail"], cls["tip"]
                        explicit_vectors.append(VectorEdge(None, None, t[0], t[1], tip[0], tip[1], "explicit", "bilateral_arrow", "path_arrow"))

    # Deduplicate nested rects -> top-level major container panels
    cand_rects = sorted(raw_rects, key=lambda r: -r["area"])
    major_rects: list[dict[str, Any]] = []
    for r in cand_rects:
        w, h = r["x1"] - r["x0"], r["y1"] - r["y0"]
        if w < 62 or h < 28:
            continue
        contained = any(
            r["x0"] >= p["x0"] - 4 and r["y0"] >= p["y0"] - 4 and r["x1"] <= p["x1"] + 4 and r["y1"] <= p["y1"] + 4
            and r["area"] < p["area"] * 0.85
            for p in major_rects
        )
        if not contained:
            major_rects.append(r)

    # Fuse composite arrows: a triangle_arrow touching a same-fill thin rect shaft
    consumed_rect_ids: set[int] = set()
    consumed_tri_ids: set[int] = set()
    for ti, tri in enumerate(raw_tri_arrows):
        tx, ty = tri["tail"]
        px, py = tri["tip"]
        tfill = tri["fill"].strip().lower()
        for ri, r in enumerate(major_rects):
            if ri in consumed_rect_ids:
                continue
            rfill = r["fill"].strip().lower()
            rw, rh = r["x1"] - r["x0"], r["y1"] - r["y0"]
            if not tfill or rfill != tfill or rh > 58 or rw < 120:
                continue
            rcy = (r["y0"] + r["y1"]) / 2.0
            if abs(ty - rcy) <= 18:
                if px < tx and abs(tx - r["x0"]) <= 18:
                    explicit_vectors.append(VectorEdge(None, None, r["x1"], rcy, px, py, "explicit", "bilateral_arrow", "bilateral_left", meta={"fill": tfill}))
                    consumed_rect_ids.add(ri)
                    consumed_tri_ids.add(ti)
                    break
                if px > tx and abs(tx - r["x1"]) <= 18:
                    explicit_vectors.append(VectorEdge(None, None, r["x0"], rcy, px, py, "explicit", "bilateral_arrow", "bilateral_right", meta={"fill": tfill}))
                    consumed_rect_ids.add(ri)
                    consumed_tri_ids.add(ti)
                    break
    major_rects = [r for ri, r in enumerate(major_rects) if ri not in consumed_rect_ids]
    raw_tri_arrows = [t for ti, t in enumerate(raw_tri_arrows) if ti not in consumed_tri_ids]

    # Build PointNodes
    nodes: list[PointNode] = []
    idx = 0
    for c in raw_circles:
        idx += 1
        hue, pop = _classify_hue(_parse_hex_rgb(c["fill"]) or _parse_hex_rgb(c["stroke"]))
        txts = sorted([t for t in raw_texts if math.hypot(t["x"] - c["cx"], t["y"] - c["cy"]) <= c["r"] + 8], key=lambda t: t["y"])
        label = " ".join(t["text"] for t in txts[:2])[:32] or f"Hub {idx}"
        nodes.append(PointNode(
            id=f"{prefix}:c{idx}", label=label,
            x0=c["x0"], y0=c["y0"], x1=c["x1"], y1=c["y1"],
            modality="hub", hue_family=hue, ordinal=_parse_ordinal(label),
            contrast_pop=pop, source_layer="svg", is_circle=True, radius=c["r"],
            meta={"full_text": " ".join(t["text"] for t in txts)},
        ))

    for p in raw_poly_nodes:
        idx += 1
        hue, pop = _classify_hue(_parse_hex_rgb(p["fill"]) or _parse_hex_rgb(p["stroke"]))
        txts = sorted([t for t in raw_texts if _point_in_box(t["x"], t["y"], p["x0"], p["y0"], p["x1"], p["y1"], pad=6)], key=lambda t: (t["y"], t["x"]))
        label = " ".join(t["text"] for t in txts[:2])[:32] or f"Poly {idx}"
        mod = "chevron" if p["poly_kind"].startswith("chevron") else "diagram_node"
        nodes.append(PointNode(
            id=f"{prefix}:p{idx}", label=label,
            x0=p["x0"], y0=p["y0"], x1=p["x1"], y1=p["y1"],
            modality=mod, hue_family=hue, ordinal=_parse_ordinal(label),
            contrast_pop=pop, source_layer="svg",
            meta={"poly_kind": p["poly_kind"], "cls": p["cls"], "full_text": " ".join(t["text"] for t in txts)},
        ))

    for r in major_rects:
        idx += 1
        hue, pop = _classify_hue(_parse_hex_rgb(r["fill"]) or _parse_hex_rgb(r["stroke"]))
        for sub_r in raw_rects:
            if sub_r is r:
                continue
            if sub_r["x0"] >= r["x0"] - 3 and sub_r["y0"] >= r["y0"] - 3 and sub_r["x1"] <= r["x1"] + 3 and sub_r["y1"] <= r["y1"] + 3:
                shue, spop = _classify_hue(_parse_hex_rgb(sub_r["fill"]))
                if spop > pop and shue != "neutral":
                    hue, pop = shue, spop
        txts = sorted([t for t in raw_texts if _point_in_box(t["x"], t["y"], r["x0"], r["y0"], r["x1"], r["y1"], pad=6)], key=lambda t: (int(t["y"] // 16), t["x"]))
        label = " ".join(t["text"] for t in txts[:2])[:34] or f"Panel {idx}"
        w, h = r["x1"] - r["x0"], r["y1"] - r["y0"]
        mod = "banner" if (w >= fw * 0.65 and h <= 78) else "diagram_node"
        if 55 <= w <= 220 and 38 <= h <= 95 and hue == "navy" and abs((r["x0"] + r["x1"]) / 2.0 - (fx + fw / 2.0)) < 75:
            mod = "hub"
        nodes.append(PointNode(
            id=f"{prefix}:r{idx}", label=label,
            x0=r["x0"], y0=r["y0"], x1=r["x1"], y1=r["y1"],
            modality=mod, hue_family=hue, ordinal=_parse_ordinal(label),
            contrast_pop=pop, source_layer="svg",
            meta={"full_text": " ".join(t["text"] for t in txts)},
        ))

    # Match circular arcs with arrowheads
    used_tris: set[int] = set()
    for arc in raw_arcs:
        for ti, tri in enumerate(raw_tri_arrows):
            if ti in used_tris:
                continue
            if math.hypot(tri["tip"][0] - arc["x2"], tri["tip"][1] - arc["y2"]) < 26 or math.hypot(tri["tail"][0] - arc["x2"], tri["tail"][1] - arc["y2"]) < 26:
                used_tris.add(ti)
                break
        explicit_vectors.append(VectorEdge(
            None, None, arc["x1"], arc["y1"], arc["x2"], arc["y2"],
            "explicit", "cycle_arc", "CW" if arc["sweep"] == 1 else "CCW",
            curved_mid=((arc["x1"] + arc["x2"]) / 2.0, (arc["y1"] + arc["y2"]) / 2.0),
            meta={"sweep": arc["sweep"]},
        ))

    # Detect 1 -> N Fan-out Bus
    horiz_rails = [ln for ln in raw_lines if not ln.get("is_polyline") and abs(ln["y1"] - ln["y2"]) < 4 and abs(ln["x2"] - ln["x1"]) > 200 and not ln["dash"]]
    bus_line_idxs: set[int] = set()
    for rail in horiz_rails:
        ry = (rail["y1"] + rail["y2"]) / 2.0
        rx_min, rx_max = min(rail["x1"], rail["x2"]), max(rail["x1"], rail["x2"])
        trunks = [(li, ln) for li, ln in enumerate(raw_lines) if abs(ln["x1"] - ln["x2"]) < 4 and rx_min - 8 <= ln["x1"] <= rx_max + 8 and abs(max(ln["y1"], ln["y2"]) - ry) < 10 and min(ln["y1"], ln["y2"]) < ry - 6]
        branches = [(li, ln) for li, ln in enumerate(raw_lines) if abs(ln["x1"] - ln["x2"]) < 4 and rx_min - 8 <= ln["x1"] <= rx_max + 8 and abs(min(ln["y1"], ln["y2"]) - ry) < 10 and max(ln["y1"], ln["y2"]) > ry + 6]
        if trunks and len(branches) >= 2:
            src_x, src_y = trunks[0][1]["x1"], min(trunks[0][1]["y1"], trunks[0][1]["y2"])
            src_node = _nearest_node(src_x, src_y, nodes, max_dist=45.0)
            bus_line_idxs.add(trunks[0][0])
            for bi, br in branches:
                bus_line_idxs.add(bi)
                bx, by_end = br["x1"], max(br["y1"], br["y2"])
                for ti, tri in enumerate(raw_tri_arrows):
                    if abs(tri["tip"][0] - bx) < 16 and abs(tri["tip"][1] - by_end) < 22:
                        used_tris.add(ti)
                        by_end = tri["tip"][1]
                        break
                dst_node = _nearest_node(bx, by_end + 14, nodes, max_dist=90.0)
                explicit_vectors.append(VectorEdge(src_node.id if src_node else None, dst_node.id if dst_node else None, src_x, src_y, bx, by_end, "explicit", "fanout", "fanout"))
            for li, ln in enumerate(raw_lines):
                if ln is rail:
                    bus_line_idxs.add(li)

    # Process remaining lines & polylines
    for li, ln in enumerate(raw_lines):
        if li in bus_line_idxs:
            continue
        x1, y1, x2, y2 = ln["x1"], ln["y1"], ln["x2"], ln["y2"]
        matched_tri = None
        flipped = False
        for ti, tri in enumerate(raw_tri_arrows):
            if ti in used_tris:
                continue
            d_end = min(math.hypot(tri["tail"][0] - x2, tri["tail"][1] - y2), math.hypot(tri["tip"][0] - x2, tri["tip"][1] - y2))
            d_start = min(math.hypot(tri["tail"][0] - x1, tri["tail"][1] - y1), math.hypot(tri["tip"][0] - x1, tri["tip"][1] - y1))
            if d_end < 28:
                matched_tri = (ti, tri)
                break
            if d_start < 28:
                matched_tri = (ti, tri)
                flipped = True
                break
        if matched_tri:
            ti, tri = matched_tri
            used_tris.add(ti)
            if flipped:
                x1, y1, x2, y2 = x2, y2, tri["tip"][0], tri["tip"][1]
            else:
                x2, y2 = tri["tip"][0], tri["tip"][1]
            src_n = _nearest_node(x1, y1, nodes, max_dist=65.0)
            dst_n = _nearest_node(x2, y2, nodes, max_dist=65.0)
            kind = "return_loop" if ln.get("is_polyline") else "arrow"
            mid = ln["pts"][len(ln["pts"]) // 2] if (ln.get("is_polyline") and len(ln.get("pts", [])) >= 3) else None
            explicit_vectors.append(VectorEdge(src_n.id if src_n else None, dst_n.id if dst_n else None, x1, y1, x2, y2, "explicit", kind, kind, curved_mid=mid))
        elif ln["marker_end"] or ln["marker_start"]:
            if ln["marker_start"] and not ln["marker_end"]:
                x1, y1, x2, y2 = x2, y2, x1, y1
            src_n = _nearest_node(x1, y1, nodes, max_dist=65.0)
            dst_n = _nearest_node(x2, y2, nodes, max_dist=65.0)
            explicit_vectors.append(VectorEdge(src_n.id if src_n else None, dst_n.id if dst_n else None, x1, y1, x2, y2, "explicit", "arrow"))
        elif ln["dash"] and math.hypot(x2 - x1, y2 - y1) >= 40:
            n1 = _nearest_node(x1, y1, nodes, max_dist=85.0)
            n2 = _nearest_node(x2, y2, nodes, max_dist=85.0)
            if n1 and n2 and n1.id != n2.id:
                if n2.modality == "hub" and n1.modality != "hub":
                    n1, n2 = n2, n1
                    x1, y1, x2, y2 = x2, y2, x1, y1
                explicit_vectors.append(VectorEdge(n1.id, n2.id, x1, y1, x2, y2, "explicit", "radial_spoke", "spoke", strength=0.8))

    # Remaining standalone triangles
    for ti, tri in enumerate(raw_tri_arrows):
        if ti in used_tris:
            continue
        tx, ty = tri["tail"]
        px, py = tri["tip"]
        vx, vy = px - tx, py - ty
        L = max(1.0, math.hypot(vx, vy))
        ux, uy = vx / L, vy / L
        src_n = _nearest_node(tx - ux * 20, ty - uy * 20, nodes, max_dist=95.0)
        dst_n = _nearest_node(px + ux * 20, py + uy * 20, nodes, max_dist=95.0)
        explicit_vectors.append(VectorEdge(src_n.id if src_n else None, dst_n.id if dst_n else None, tx - ux * 8, ty - uy * 8, px + ux * 8, py + uy * 8, "explicit", "arrow", "tri_arrow"))

    # Directional chevron sequence flow
    chevrons = sorted([n for n in nodes if n.modality == "chevron"], key=lambda n: n.cx)
    for a, b in zip(chevrons, chevrons[1:]):
        if abs(a.cy - b.cy) < 40:
            if a.meta.get("poly_kind", "chevron_right") == "chevron_right":
                explicit_vectors.append(VectorEdge(a.id, b.id, a.x1 - 4, a.cy, b.x0 + 4, b.cy, "explicit", "chevron_flow", "chevron"))
            else:
                explicit_vectors.append(VectorEdge(b.id, a.id, b.x0 + 4, b.cy, a.x1 - 4, a.cy, "explicit", "chevron_flow", "chevron"))

    return nodes, explicit_vectors, axis_dividers


# ---------------------------------------------------------------------------
# Whole-Canvas Point-Vector Field & Triple-Layer Audit Solver
# ---------------------------------------------------------------------------

def _node_semantic_role(node: PointNode) -> str:
    """Classify a node into 'goal_thesis' | 'evidence_case' | 'neutral' for Dual-Graph & Causal auditing."""
    txt = str(node.meta.get("full_text") or node.label)
    g_hits = len(_GOAL_THESIS_RE.findall(txt))
    e_hits = len(_EVIDENCE_CASE_RE.findall(txt))
    if g_hits > 0 and g_hits >= e_hits:
        return "goal_thesis"
    if e_hits > 0 and e_hits > g_hits:
        return "evidence_case"
    return "neutral"


# ---------------------------------------------------------------------------
# Point-Vector-Field v2 Engines: Field Physics, Gestalt 4-Law Grouping & Graph Isomorphism
# ---------------------------------------------------------------------------

def _bbox_edge_distance(a: PointNode, b: PointNode) -> float:
    dx = max(0.0, max(a.x0 - b.x1, b.x0 - a.x1))
    dy = max(0.0, max(a.y0 - b.y1, b.y0 - a.y1))
    return math.hypot(dx, dy)


def _compute_field_physics(nodes: list[PointNode], layout_style: str = "classic_grid") -> dict[str, Any]:
    """Upgrade 1 (v2.0): Whitespace / Negative-Space Field, Min Gap & Visual Center of Mass."""
    if not nodes:
        return {
            "whitespace_ratio": 1.0,
            "occupied_ratio": 0.0,
            "min_inter_node_gap_px": 999.0,
            "visual_center_of_mass": {"x": 640.0, "y": 382.5, "norm_x": 0.0, "norm_y": 0.0},
            "gravity_bias": "balanced",
            "containerization_ratio": 0.0,
            "breathing_grade": "editorial_airy",
            "layout_style": layout_style,
        }
    # Fast 64x36 union occupancy grid on body window [48..1232] x [110..655]
    bx0, by0, bx1, by1 = 48.0, 110.0, 1232.0, 655.0
    bw, bh = bx1 - bx0, by1 - by0
    gx, gy = 64, 36
    occ = [False] * (gx * gy)
    for n in nodes:
        ix0 = max(0, min(gx - 1, int((n.x0 - bx0) / bw * gx)))
        ix1 = max(0, min(gx - 1, int((n.x1 - bx0) / bw * gx)))
        iy0 = max(0, min(gy - 1, int((n.y0 - by0) / bh * gy)))
        iy1 = max(0, min(gy - 1, int((n.y1 - by0) / bh * gy)))
        if n.x1 <= bx0 or n.x0 >= bx1 or n.y1 <= by0 or n.y0 >= by1:
            continue
        for r in range(iy0, iy1 + 1):
            row_off = r * gx
            for c in range(ix0, ix1 + 1):
                occ[row_off + c] = True
    occ_ratio = round(sum(occ) / float(gx * gy), 3)
    ws_ratio = round(max(0.0, 1.0 - occ_ratio), 3)

    # Minimum inter-node clearance between non-overlapping siblings
    min_gap = 999.0
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = nodes[i], nodes[j]
            # Skip nested/containment pairs
            if (a.x0 <= b.x0 and a.y0 <= b.y0 and a.x1 >= b.x1 and a.y1 >= b.y1) or (
                b.x0 <= a.x0 and b.y0 <= a.y0 and b.x1 >= a.x1 and b.y1 >= a.y1
            ):
                continue
            d = _bbox_edge_distance(a, b)
            if d > 0.1:
                min_gap = min(min_gap, d)
    if min_gap >= 998.0:
        min_gap = 0.0 if len(nodes) > 1 else 120.0
    min_gap = round(min_gap, 1)

    # Visual Center of Mass (mass-weighted)
    tot_m = sum(max(0.001, n.visual_mass) for n in nodes)
    vcom_x = sum(max(0.001, n.visual_mass) * n.cx for n in nodes) / tot_m
    vcom_y = sum(max(0.001, n.visual_mass) * n.cy for n in nodes) / tot_m
    norm_x = round((vcom_x - 640.0) / 592.0, 3)
    norm_y = round((vcom_y - 382.5) / 272.5, 3)

    if norm_y <= -0.28:
        bias = "top_heavy"
    elif norm_y >= 0.28:
        bias = "bottom_heavy"
    elif norm_x <= -0.26:
        bias = "left_heavy"
    elif norm_x >= 0.26:
        bias = "right_heavy"
    else:
        bias = "balanced"

    # Containerization ratio (framed/enclosed boxes vs total node area)
    tot_a = sum(n.area for n in nodes) or 1.0
    framed_a = sum(
        n.area for n in nodes
        if n.modality in {"diagram_node", "banner", "table", "hub", "chevron"}
        or bool(n.meta.get("has_border", layout_style != "frameless_swiss"))
    )
    cont_ratio = round(min(1.0, framed_a / tot_a) * (0.15 if layout_style == "frameless_swiss" else 1.0), 3)

    if ws_ratio < 0.14 and min_gap < 6.0 and len(nodes) >= 4:
        grade = "suffocated"
    elif ws_ratio < 0.24:
        grade = "dense"
    elif ws_ratio >= 0.42:
        grade = "editorial_airy"
    else:
        grade = "balanced"

    return {
        "whitespace_ratio": ws_ratio,
        "occupied_ratio": occ_ratio,
        "min_inter_node_gap_px": min_gap,
        "visual_center_of_mass": {
            "x": round(vcom_x, 1),
            "y": round(vcom_y, 1),
            "norm_x": norm_x,
            "norm_y": norm_y,
        },
        "gravity_bias": bias,
        "containerization_ratio": cont_ratio,
        "breathing_grade": grade,
        "layout_style": layout_style,
    }


def _compute_gestalt_grouping(
    nodes: list[PointNode],
    exp_vecs: list[VectorEdge],
) -> tuple[list[dict[str, Any]], list[VectorEdge]]:
    """Upgrade 2 (v2.0): Quantitative Gestalt 4-Law Grouping (Proximity, Similarity, Continuity, Closure).

    Works identically across framed grids, borderless Bento tiles, heterogeneous polygons/curves,
    and frameless Swiss editorial typography.
    """
    n = len(nodes)
    if n < 2:
        return (
            [{"group_id": "G1", "node_ids": [nodes[0].id], "size": 1, "mean_affinity": 1.0, "primary_law": "singleton"}]
            if n == 1 else []
        ), []

    exp_pairs: set[tuple[str, str]] = set()
    for ev in exp_vecs:
        if ev.src_id and ev.dst_id:
            exp_pairs.add((ev.src_id, ev.dst_id))
            exp_pairs.add((ev.dst_id, ev.src_id))

    adj: dict[int, list[tuple[int, float, str]]] = {i: [] for i in range(n)}
    gestalt_vecs: list[VectorEdge] = []
    for i in range(n):
        for j in range(i + 1, n):
            a, b = nodes[i], nodes[j]
            d_edge = _bbox_edge_distance(a, b)
            g_prox = math.exp(-d_edge / 115.0)
            size_ratio = max(a.area, b.area) / max(1.0, min(a.area, b.area))
            g_sim = (
                (0.40 if a.modality == b.modality else 0.0)
                + (0.30 if a.hue_family == b.hue_family else 0.0)
                + (0.20 if size_ratio <= 1.38 else 0.0)
                + (0.10 if (a.ordinal is not None and b.ordinal is not None) else 0.0)
            )
            aligned_h = abs(a.cy - b.cy) < 22.0 or abs(a.y0 - b.y0) < 18.0
            aligned_v = abs(a.cx - b.cx) < 22.0 or abs(a.x0 - b.x0) < 18.0
            both_ring = a.is_circle and b.is_circle and abs(a.radius - b.radius) < 18.0
            g_cont = 1.0 if (aligned_h or aligned_v or both_ring) else 0.0
            same_pref = a.id.split("--", 1)[0] == b.id.split("--", 1)[0]
            g_clos = 1.0 if ((a.id, b.id) in exp_pairs or same_pref) else 0.0

            affinity = 0.38 * g_prox + 0.24 * g_sim + 0.24 * g_cont + 0.14 * g_clos
            if affinity >= 0.56:
                laws = [
                    ("proximity", 0.38 * g_prox),
                    ("similarity", 0.24 * g_sim),
                    ("continuity", 0.24 * g_cont),
                    ("closure", 0.14 * g_clos),
                ]
                primary_law = max(laws, key=lambda kv: kv[1])[0]
                adj[i].append((j, affinity, primary_law))
                adj[j].append((i, affinity, primary_law))
                if g_cont >= 0.99 and a.modality == b.modality and d_edge <= 180.0 and (a.id, b.id) not in exp_pairs:
                    src, dst = (a, b) if a.reading_potential <= b.reading_potential else (b, a)
                    x1, y1, x2, y2 = _clip_segment_to_boxes(src, dst)
                    gestalt_vecs.append(VectorEdge(
                        src.id, dst.id, x1, y1, x2, y2, "implicit", "gestalt_continuity",
                        f"格式塔·{primary_law}", round(affinity, 2),
                    ))

    visited: set[int] = set()
    groups: list[dict[str, Any]] = []
    for i in range(n):
        if i in visited:
            continue
        stack = [i]
        comp: list[int] = []
        affs: list[float] = []
        law_counts: dict[str, int] = {}
        while stack:
            u = stack.pop()
            if u in visited:
                continue
            visited.add(u)
            comp.append(u)
            for v, aff, law in adj[u]:
                affs.append(aff)
                law_counts[law] = law_counts.get(law, 0) + 1
                if v not in visited:
                    stack.append(v)
        comp.sort(key=lambda idx: nodes[idx].reading_potential)
        groups.append({
            "group_id": f"G{len(groups) + 1}",
            "node_ids": [nodes[idx].id for idx in comp],
            "size": len(comp),
            "mean_affinity": round(sum(affs) / max(1, len(affs)), 2) if affs else 1.0,
            "primary_law": max(law_counts, key=law_counts.get) if law_counts else "singleton",
        })
    return groups, gestalt_vecs


def _check_graph_isomorphism(
    nodes: list[PointNode],
    exp_vecs: list[VectorEdge],
    imp_vecs: list[VectorEdge],
    declared_logic_relation: str | None,
) -> dict[str, Any]:
    """Upgrade 3 (v2.0): Strict Semantic-vs-Visual Graph Isomorphism Check (G_sem vs G_vis)."""
    raw_rel = str(declared_logic_relation or "").strip().lower().replace("-", "_")
    if not raw_rel:
        return {"declared_relation": None, "status": "N/A", "observed_topology": "unconstrained", "mismatches": []}

    rel_map = {
        "parallel": "parallel", "parallel_compare": "parallel", "comparison": "parallel", "peers": "parallel",
        "causal": "causal", "cause_effect": "causal", "deductive": "causal",
        "sequential": "sequential", "process": "sequential", "steps": "sequential", "timeline": "sequential",
        "cycle": "cycle", "loop": "cycle", "flywheel": "cycle",
        "convergent": "convergent", "synthesis": "convergent", "funnel": "convergent",
        "contrast": "contrast", "bipolar": "contrast", "dual": "contrast",
        "hierarchy": "hierarchy", "pyramid": "hierarchy", "tree": "hierarchy",
    }
    rel = rel_map.get(raw_rel, raw_rel)
    node_by_id = {n.id: n for n in nodes}

    # Build directed adjacency of explicit edges
    out_adj: dict[str, set[str]] = {n.id: set() for n in nodes}
    in_deg: dict[str, int] = {n.id: 0 for n in nodes}
    flow_edges = [ev for ev in exp_vecs if ev.kind in ("arrow", "chevron_flow", "cycle_arc", "return_loop")]
    for ev in flow_edges:
        if ev.src_id in out_adj and ev.dst_id in out_adj and ev.src_id != ev.dst_id:
            out_adj[ev.src_id].add(ev.dst_id)
            in_deg[ev.dst_id] += 1

    # Detect directed cycle via 3-color DFS
    color: dict[str, int] = {n.id: 0 for n in nodes}
    has_directed_cycle = any(ev.kind in ("cycle_arc", "return_loop") for ev in exp_vecs)
    if not has_directed_cycle:
        def _dfs(u: str) -> bool:
            color[u] = 1
            for v in out_adj[u]:
                if color[v] == 1:
                    return True
                if color[v] == 0 and _dfs(v):
                    return True
            color[u] = 2
            return False
        for nid in out_adj:
            if color[nid] == 0 and _dfs(nid):
                has_directed_cycle = True
                break

    serial_arrows = [ev for ev in exp_vecs if ev.kind in ("arrow", "chevron_flow") and ev.src_id in node_by_id and ev.dst_id in node_by_id]
    has_bilateral = sum(1 for ev in exp_vecs if ev.kind == "bilateral_arrow") >= 2
    observed = (
        "cycle" if has_directed_cycle else (
            "bipolar_contrast" if has_bilateral else (
                "directed_chain" if len(serial_arrows) >= 2 else (
                    "static_parallel" if len(nodes) >= 2 else "single"
                )
            )
        )
    )

    mismatches: list[dict[str, str]] = []
    if rel == "parallel":
        # Parallel siblings should NOT be linked by a unidirectional serial causal arrow chain
        non_hub_serial = [
            ev for ev in serial_arrows
            if node_by_id[ev.src_id].modality != "hub" and node_by_id[ev.dst_id].modality != "hub"
        ]
        if len(non_hub_serial) >= 2 and not has_bilateral:
            mismatches.append({
                "subtype": "parallel_drawn_as_serial_chain",
                "detail": f"语义声明为并列关系({raw_rel})，但画布用 {len(non_hub_serial)} 条单向串行箭头将其画成了先后递进链，易误导听众产生虚假因果/时序。",
            })
        peers = [n for n in nodes if n.modality != "hub"]
        if len(peers) >= 2:
            masses = sorted(n.visual_mass for n in peers)
            if masses[-1] / max(0.001, masses[0]) > 2.65:
                mismatches.append({
                    "subtype": "parallel_mass_asymmetry",
                    "detail": f"并列关系({raw_rel})节点视觉质量极差达 {masses[-1]/max(0.001, masses[0]):.2f}x（>2.65x），破坏同级平权。",
                })
    elif rel in {"causal", "sequential"}:
        ord_count = sum(1 for n in nodes if n.ordinal is not None)
        if len(nodes) >= 3 and len(exp_vecs) == 0 and ord_count < 2:
            mismatches.append({
                "subtype": "causal_missing_vector_flow",
                "detail": f"语义声明为因果/递进关系({raw_rel})，但画布明线向量=0 且缺少序号递进，呈现为无方向静态罗列。",
            })
    elif rel == "cycle":
        if len(nodes) >= 3 and not has_directed_cycle:
            mismatches.append({
                "subtype": "cycle_open_broken_loop",
                "detail": f"语义声明为闭环/循环关系({raw_rel})，但显式向量图未闭合（无回环弧/折返箭），逻辑停在开环状态。",
            })
    elif rel == "convergent":
        # Goal/thesis node should receive incoming arrows, not fan outward to evidence nodes
        for n in nodes:
            if _node_semantic_role(n) == "goal_thesis":
                out_ev = [
                    dst for dst in out_adj[n.id]
                    if _node_semantic_role(node_by_id[dst]) == "evidence_case"
                ]
                if len(out_ev) >= 2 and in_deg[n.id] == 0:
                    mismatches.append({
                        "subtype": "convergent_inverted_to_divergent",
                        "detail": f"语义声明为汇聚关系({raw_rel})，但核心目标节点 '{n.label[:14]}' 反以 0 入度向 {len(out_ev)} 个论据发散出箭，收敛方向完全倒置。",
                    })

    return {
        "declared_relation": rel,
        "status": "MISMATCH" if mismatches else "ALIGNED",
        "observed_topology": observed,
        "mismatches": mismatches,
    }


def solve_point_vector_field(
    nodes: list[PointNode],
    explicit_vectors: list[VectorEdge],
    axis_dividers: list[dict[str, Any]] | None = None,
    *,
    intent_core_id: str | None = None,
    declared_gaze_pattern: dict[str, Any] | None = None,
    declared_deductive_hops: list[dict[str, Any]] | None = None,
    declared_logic_relation: str | None = None,
    layout_style: str = "classic_grid",
    check_intent_gravity: bool = True,
) -> dict[str, Any]:
    """Solve Visual Origin, 6 Dark-Line Generators, Gestalt Grouping, Field Physics, Graph Isomorphism, and Audit Diagnostics."""
    dividers = list(axis_dividers or [])
    exp_vecs = list(explicit_vectors)
    if not nodes:
        return {
            "schema_version": POINT_VECTOR_FIELD_VERSION,
            "node_count": 0,
            "anchor_id": None,
            "anchor_mode": None,
            "explicit_vectors": [],
            "implicit_vectors": [],
            "priority_chain": [],
            "aesthetic": {},
            "intent_alignment": {"status": "N/A"},
            "diagnostics": [],
        }

    # 1. Visual Mass per Point
    mod_pull = {
        "hub": 1.65, "banner": 1.38, "chart": 1.35, "image": 1.28,
        "chevron": 1.22, "diagram_node": 1.12, "table": 1.15, "text": 1.0,
    }
    for n in nodes:
        area_ratio = min(1.0, n.area / BODY_AREA)
        n.visual_mass = round(math.sqrt(max(area_ratio, 0.004)) * (1.0 + n.contrast_pop) * mod_pull.get(n.modality, 1.0), 4)

    # 2. Snap unbound explicit vectors to nearest nodes
    for v in exp_vecs:
        if v.src_id is None:
            sn = _nearest_node(v.x1, v.y1, nodes, max_dist=105.0)
            if sn:
                v.src_id = sn.id
        if v.dst_id is None:
            dn = _nearest_node(v.x2, v.y2, nodes, max_dist=105.0)
            if dn and dn.id != v.src_id:
                v.dst_id = dn.id

    # 3. Determine Visual Origin P_anchor (Hub > Focal Dominant >= 1.38x > Top-Left Default)
    by_mass = sorted(nodes, key=lambda n: (-n.visual_mass, n.reading_potential))
    hubs_center = [n for n in nodes if n.modality == "hub" and abs(n.cx - 640.0) < 200.0]
    has_bilateral_bar = sum(1 for v in exp_vecs if v.kind == "bilateral_arrow") >= 2
    anchor_mode = "top_left_default"
    if hubs_center:
        anchor = hubs_center[0]
        anchor_mode = "bipolar_hub" if has_bilateral_bar else "radial_hub"
    elif len(by_mass) >= 2 and by_mass[0].visual_mass >= by_mass[1].visual_mass * 1.38 and by_mass[0].cy < 480.0:
        anchor = by_mass[0]
        anchor_mode = "focal_dominant"
    else:
        anchor = min(nodes, key=lambda n: n.reading_potential)
        anchor_mode = "top_left_default"
    for n in nodes:
        n.is_anchor = (n.id == anchor.id)

    exp_pairs: set[tuple[str, str]] = set()
    for v in exp_vecs:
        if v.src_id and v.dst_id:
            exp_pairs.add((v.src_id, v.dst_id))
            exp_pairs.add((v.dst_id, v.src_id))

    imp_vecs: list[VectorEdge] = []
    imp_pairs: set[tuple[str, str]] = set()

    def _add_imp(v: VectorEdge) -> None:
        if v.src_id and v.dst_id:
            if (v.src_id, v.dst_id) in imp_pairs:
                return
            imp_pairs.add((v.src_id, v.dst_id))
            imp_pairs.add((v.dst_id, v.src_id))
        imp_vecs.append(v)

    # Generator 1: Geometric Contour Convergence (`contour_slope`)
    stacked_layers = sorted(
        [n for n in nodes if n.meta.get("poly_kind") in ("trapezoid", "pyramid_tier") or n.meta.get("is_pyramid_tier")],
        key=lambda n: n.cy,
    )
    if len(stacked_layers) >= 3:
        widths = [n.w for n in stacked_layers]
        is_pyramid = all(widths[i] < widths[i + 1] - 18 for i in range(len(widths) - 1))
        is_funnel = all(widths[i] > widths[i + 1] + 18 for i in range(len(widths) - 1))
        if is_pyramid:
            top_n, bot_n = stacked_layers[0], stacked_layers[-1]
            imp_vecs.append(VectorEdge(bot_n.id, top_n.id, bot_n.x0 + 6, bot_n.y1 - 8, top_n.cx - 8, top_n.y0 + 10, "implicit", "contour_slope", "腰线收敛↑", 0.95))
            imp_vecs.append(VectorEdge(bot_n.id, top_n.id, bot_n.x1 - 6, bot_n.y1 - 8, top_n.cx + 8, top_n.y0 + 10, "implicit", "contour_slope", "腰线收敛↑", 0.95))
            for lo, hi in zip(reversed(stacked_layers[1:]), reversed(stacked_layers[:-1])):
                _add_imp(VectorEdge(lo.id, hi.id, lo.cx, lo.y0 + 6, hi.cx, hi.y1 - 6, "implicit", "contour_slope", "层层聚合↑" if lo is bot_n else "", 0.98))
            for n in nodes:
                n.is_anchor = False
            top_n.is_anchor = True
            anchor = top_n
            anchor_mode = "pyramid_apex"
        elif is_funnel:
            top_n, bot_n = stacked_layers[0], stacked_layers[-1]
            imp_vecs.append(VectorEdge(top_n.id, bot_n.id, top_n.x0 + 6, top_n.y0 + 8, bot_n.cx - 8, bot_n.y1 - 10, "implicit", "contour_slope", "漏斗收敛↓", 0.95))
            imp_vecs.append(VectorEdge(top_n.id, bot_n.id, top_n.x1 - 6, top_n.y0 + 8, bot_n.cx + 8, bot_n.y1 - 10, "implicit", "contour_slope", "漏斗收敛↓", 0.95))
            for hi, lo in zip(stacked_layers[:-1], stacked_layers[1:]):
                _add_imp(VectorEdge(hi.id, lo.id, hi.cx, hi.y1 - 6, lo.cx, lo.y0 + 6, "implicit", "contour_slope", "逐层收束↓" if hi is top_n else "", 0.98))

    # Generator 2: Center-Centroid Radial Symmetry (`radial_centroid`)
    circles = [n for n in nodes if n.is_circle and n.radius >= 30]
    if len(circles) >= 3:
        intersecting = [
            c for c in circles
            if any(c is not o and math.hypot(c.cx - o.cx, c.cy - o.cy) < (c.radius + o.radius) * 0.96 for o in circles)
        ]
        if len(intersecting) >= 3:
            c0x = sum(c.cx for c in intersecting) / len(intersecting)
            c0y = sum(c.cy for c in intersecting) / len(intersecting)
            core_node = PointNode(
                id="core:intersection", label="交汇核(整体)",
                x0=c0x - 24, y0=c0y - 24, x1=c0x + 24, y1=c0y + 24,
                modality="hub", hue_family="navy", visual_mass=max(c.visual_mass for c in intersecting) * 1.45,
                is_circle=True, radius=24, is_anchor=True, source_layer="derived",
            )
            for n in nodes:
                n.is_anchor = False
            nodes.insert(0, core_node)
            anchor = core_node
            anchor_mode = "radial_intersection_core"
            for c in intersecting:
                dx, dy = c.cx - c0x, c.cy - c0y
                L = max(1.0, math.hypot(dx, dy))
                imp_vecs.append(VectorEdge(core_node.id, c.id, c0x + dx / L * 20, c0y + dy / L * 20, c.cx + dx / L * (c.radius * 0.35), c.cy + dy / L * (c.radius * 0.35), "implicit", "radial_centroid", "向外辐射", 0.95))

    # Generator 3: Semantic Cross-Reference & Metric Binding (`semantic_pointer`)
    activation_boost: dict[str, float] = {n.id: 0.0 for n in nodes}
    activation_boost[anchor.id] = -10.0
    for n in nodes:
        ft = str(n.meta.get("full_text") or n.label)
        deictic_targets: list[tuple[str, PointNode]] = []
        if re.search(r"左下|bottom[- ]?left", ft, re.I):
            cands = [o for o in nodes if o.id != n.id and o.cy > n.cy + 40 and o.cx <= n.cx + 120]
            if cands:
                deictic_targets.append(("语义指向(左下)", min(cands, key=lambda o: math.hypot(o.cx - n.cx, o.cy - n.cy))))
        elif re.search(r"右下|bottom[- ]?right", ft, re.I):
            cands = [o for o in nodes if o.id != n.id and o.cy > n.cy + 40 and o.cx > n.cx + 80]
            if cands:
                deictic_targets.append(("语义指向(右下)", min(cands, key=lambda o: math.hypot(o.cx - n.cx, o.cy - n.cy))))
        elif re.search(r"右图|见右|右侧|right chart", ft, re.I):
            cands = [o for o in nodes if o.id != n.id and o.cx > n.cx + 80 and abs(o.cy - n.cy) < 220]
            if cands:
                deictic_targets.append(("语义指向(右)", min(cands, key=lambda o: math.hypot(o.cx - n.cx, o.cy - n.cy))))
        elif re.search(r"左图|见左|左侧|left chart", ft, re.I):
            cands = [o for o in nodes if o.id != n.id and o.cx < n.cx - 80 and abs(o.cy - n.cy) < 220]
            if cands:
                deictic_targets.append(("语义指向(左)", min(cands, key=lambda o: math.hypot(o.cx - n.cx, o.cy - n.cy))))
        elif re.search(r"下图|如下|下表|below", ft, re.I):
            cands = [o for o in nodes if o.id != n.id and o.cy > n.cy + 50 and abs(o.cx - n.cx) < 260]
            if cands:
                deictic_targets.append(("语义指向(下)", min(cands, key=lambda o: math.hypot(o.cx - n.cx, o.cy - n.cy))))

        ref_id = n.meta.get("semantic_ref_to")
        if ref_id:
            tgt = next((o for o in nodes if o.id == ref_id), None)
            if tgt:
                deictic_targets.append((str(n.meta.get("semantic_ref_label") or "语义绑定"), tgt))

        for lbl, tgt in deictic_targets:
            if (n.id, tgt.id) not in exp_pairs:
                x1, y1, x2, y2 = _clip_segment_to_boxes(n, tgt)
                _add_imp(VectorEdge(n.id, tgt.id, x1, y1, x2, y2, "implicit", "semantic_pointer", lbl, 0.92))
                activation_boost[tgt.id] -= 5.0 if n.is_anchor else 2.5

    # Generator 4: Gestalt Similarity Pairing (`ordinal_chain` + `similarity_pair`)
    ord_nodes = [n for n in nodes if n.ordinal is not None]
    if len(ord_nodes) >= 2:
        ord_groups: dict[str, list[PointNode]] = {}
        for n in ord_nodes:
            ord_groups.setdefault(f"{n.source_layer}:{n.modality}", []).append(n)
        for grp in ord_groups.values():
            grp_sorted = sorted(grp, key=lambda n: (n.ordinal or 0, n.reading_potential))
            seen_o: list[PointNode] = []
            for n in grp_sorted:
                if not seen_o or (n.ordinal or 0) > (seen_o[-1].ordinal or 0):
                    seen_o.append(n)
            if len(seen_o) >= 2:
                for a, b in zip(seen_o, seen_o[1:]):
                    if (a.id, b.id) not in exp_pairs:
                        x1, y1, x2, y2 = _clip_segment_to_boxes(a, b)
                        _add_imp(VectorEdge(a.id, b.id, x1, y1, x2, y2, "implicit", "ordinal_chain", f"{a.ordinal}→{b.ordinal}", 0.88))

    ord_connected_ids = {v.src_id for v in imp_vecs if v.kind == "ordinal_chain"} | {v.dst_id for v in imp_vecs if v.kind == "ordinal_chain"}
    non_hub_nodes = [n for n in nodes if n.modality not in ("hub", "banner") and not n.meta.get("is_pyramid_tier")]
    by_mod: dict[str, list[PointNode]] = {}
    for n in non_hub_nodes:
        by_mod.setdefault(n.modality, []).append(n)
    for mod, grp in by_mod.items():
        if len(grp) < 2 or len(grp) > 4 or all(n.id in ord_connected_ids for n in grp):
            continue
        grp_ord = sorted(grp, key=lambda n: (activation_boost.get(n.id, 0.0), n.reading_potential))
        for a, b in zip(grp_ord, grp_ord[1:]):
            if (a.id, b.id) in exp_pairs or (a.id, b.id) in imp_pairs:
                continue
            if has_bilateral_bar or anchor_mode in ("radial_hub", "bipolar_hub", "radial_intersection_core"):
                split_x = anchor.cx if anchor_mode in ("radial_hub", "bipolar_hub", "radial_intersection_core") else 640.0
                if (a.cx < split_x and b.cx > split_x) or (a.cx > split_x and b.cx < split_x):
                    continue
            if abs(b.cx - a.cx) >= 140 and abs(b.cy - a.cy) >= 110:
                sx1 = a.cx + (b.cx - a.cx) * 0.24
                sy1 = a.cy + (b.cy - a.cy) * 0.24
                sx2 = b.cx - (b.cx - a.cx) * 0.24
                sy2 = b.cy - (b.cy - a.cy) * 0.24
                _add_imp(VectorEdge(a.id, b.id, sx1, sy1, sx2, sy2, "implicit", "similarity_pair", f"同构暗线({mod})", 0.86))

    # Generator 5: Collinear Alignment Spine (`alignment_spine`)
    if anchor_mode not in ("radial_intersection_core", "pyramid_apex") and not (len(stacked_layers) >= 3 and any(v.kind == "contour_slope" for v in imp_vecs)):
        non_hub = [n for n in nodes if n.modality != "hub"]
        has_fanout_tree = any(v.kind == "fanout" for v in exp_vecs)
        row_clusters: list[list[PointNode]] = []
        for n in sorted(non_hub, key=lambda x: x.cy):
            placed = False
            for rc in row_clusters:
                if abs(n.cy - rc[0].cy) <= 34.0 and abs(n.h - rc[0].h) <= max(rc[0].h, n.h) * 0.65:
                    rc.append(n)
                    placed = True
                    break
            if not placed:
                row_clusters.append([n])
        for rc in row_clusters:
            if len(rc) < 2:
                continue
            rc.sort(key=lambda x: x.cx)
            for a, b in zip(rc, rc[1:]):
                if (a.id, b.id) in exp_pairs or (a.id, b.id) in imp_pairs:
                    continue
                if any(a.cx < d["x1"] < b.cx for d in dividers) or (has_bilateral_bar and a.cx < 640 < b.cx):
                    continue
                if has_fanout_tree and a.modality == "image" and b.modality == "image":
                    continue
                if a.modality != b.modality and any(v.kind == "similarity_pair" for v in imp_vecs) and len(non_hub) == 4:
                    continue
                if -20 <= (b.x0 - a.x1) <= 180:
                    x1, y1, x2, y2 = _clip_segment_to_boxes(a, b)
                    _add_imp(VectorEdge(a.id, b.id, x1, y1, x2, y2, "implicit", "alignment_spine", "横向对齐", 0.68))

        for a in non_hub:
            below_cands = []
            for b in non_hub:
                if b.id == a.id or b.y0 < a.y1 - 22:
                    continue
                gap = b.y0 - a.y1
                if gap > 145:
                    continue
                ov = min(a.x1, b.x1) - max(a.x0, b.x0)
                min_w = max(1.0, min(a.w, b.w))
                if ov / min_w >= 0.55 or abs(a.cx - b.cx) <= 36:
                    if a.w > 820 and b.w < 600 and any(v.kind == "fanout" and v.src_id == a.id for v in exp_vecs):
                        continue
                    sort_key = (gap, b.x0 if a.w > 820 else abs(a.cx - b.cx))
                    below_cands.append((sort_key, b))
            if below_cands:
                below_cands.sort(key=lambda t: t[0])
                b = below_cands[0][1]
                if (a.id, b.id) not in exp_pairs and (a.id, b.id) not in imp_pairs:
                    if a.modality != b.modality and any(v.kind == "similarity_pair" and (v.src_id == a.id or v.dst_id == a.id) for v in imp_vecs) and len(non_hub) == 4:
                        continue
                    x1, y1, x2, y2 = _clip_segment_to_boxes(a, b)
                    _add_imp(VectorEdge(a.id, b.id, x1, y1, x2, y2, "implicit", "alignment_spine", "图→文倒置!" if (a.modality == "image" and b.modality == "text") else "纵向对齐", 0.70))

    # Generator 6: Salience-Gradient Pull (`salience_gradient`)
    if has_bilateral_bar and anchor.modality == "hub":
        left_above = [n for n in nodes if n.id != anchor.id and n.cx < 620 and n.y1 <= anchor.y0 + 25]
        right_above = [n for n in nodes if n.id != anchor.id and n.cx > 660 and n.y1 <= anchor.y0 + 25]
        if left_above:
            lb = max(left_above, key=lambda n: n.y1)
            x1, y1, x2, y2 = _clip_segment_to_boxes(lb, anchor)
            _add_imp(VectorEdge(lb.id, anchor.id, x1, y1, x2, y2, "implicit", "salience_gradient", "正极汇聚", 0.78))
        if right_above:
            rb = max(right_above, key=lambda n: n.y1)
            x1, y1, x2, y2 = _clip_segment_to_boxes(rb, anchor)
            _add_imp(VectorEdge(rb.id, anchor.id, x1, y1, x2, y2, "implicit", "salience_gradient", "反极汇聚", 0.78))
    elif anchor_mode == "focal_dominant":
        if not any(v.src_id == anchor.id for v in exp_vecs + imp_vecs):
            others = [n for n in nodes if n.id != anchor.id]
            if others:
                nxt = min(others, key=lambda o: math.hypot(o.cx - anchor.cx, o.cy - anchor.cy))
                x1, y1, x2, y2 = _clip_segment_to_boxes(anchor, nxt)
                _add_imp(VectorEdge(anchor.id, nxt.id, x1, y1, x2, y2, "implicit", "salience_gradient", "重心牵引", 0.72))

    # Generator 7 (v2.0): Gestalt 4-Law Grouping (`gestalt_groups` + `gestalt_continuity` dark lines)
    gestalt_groups, gestalt_vecs = _compute_gestalt_grouping(nodes, exp_vecs)
    for gv in gestalt_vecs:
        _add_imp(gv)

    # Priority Traversal from Visual Origin
    node_by_id = {n.id: n for n in nodes}
    adj: dict[str, list[tuple[float, str]]] = {n.id: [] for n in nodes}
    for v in exp_vecs:
        if v.src_id in adj and v.dst_id in adj:
            adj[v.src_id].append((0.0, v.dst_id))
    for v in imp_vecs:
        if v.src_id in adj and v.dst_id in adj:
            w_cost = 0.5 if v.kind in ("semantic_pointer", "ordinal_chain", "contour_slope", "radial_centroid") else 1.0
            adj[v.src_id].append((w_cost, v.dst_id))

    visited: list[str] = []
    seen: set[str] = set()
    queue: list[str] = [anchor.id]
    while len(visited) < len(nodes):
        if not queue:
            rem = sorted([n for n in nodes if n.id not in seen], key=lambda n: (activation_boost.get(n.id, 0.0), n.reading_potential))
            queue.append(rem[0].id)
        cur = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        visited.append(cur)
        nbrs = sorted(
            [dst for _, dst in adj.get(cur, []) if dst not in seen],
            key=lambda did: (
                activation_boost.get(did, 0.0),
                node_by_id[did].ordinal if node_by_id[did].ordinal is not None else 99,
                node_by_id[did].reading_potential,
            ),
        )
        for nb in nbrs:
            if nb not in queue:
                queue.append(nb)
    for rank, nid in enumerate(visited, start=1):
        node_by_id[nid].priority_rank = rank

    # ------------------------------------------------------------------
    # Triple-Layer Audit Diagnostics
    # ------------------------------------------------------------------
    diagnostics: list[dict[str, Any]] = []

    # Layer 1: Dual-Graph Intent vs Visual Gravity (`PV_INTENT_VISUAL_GRAVITY_MISMATCH`)
    # Unifies Gaze IR (`gaze_pattern` + `deductive_hops`) and lexical thesis/evidence roles into ONE F_intent graph!
    intent_alignment: dict[str, Any] = {"status": "N/A"}
    if check_intent_gravity and len(nodes) >= 2:
        gp = declared_gaze_pattern if isinstance(declared_gaze_pattern, dict) else {}
        g_mode = str(gp.get("mode") or "").strip().lower()
        g_anchor = str(gp.get("entry_anchor") or "").strip().lower()

        # 1a. Declared Gaze IR Anchor Check (e.g., author declared radial_focus/center, does F_actual truly center?)
        if g_mode == "radial_focus" or g_anchor == "center":
            is_centered = (
                anchor_mode in {"radial_hub", "bipolar_hub", "radial_intersection_core"}
                or (abs(anchor.cx - 640.0) <= 180.0 and abs(anchor.cy - 385.0) <= 165.0)
            )
            if not is_centered:
                diagnostics.append({
                    "code": "PV_INTENT_VISUAL_GRAVITY_MISMATCH",
                    "severity": "P0_WARN",
                    "detail": f"页面声明了中心辐射焦点(gaze_pattern={g_mode or g_anchor})，但画布实际视觉起点落在边缘({anchor.label[:14]} @ x={int(anchor.cx)}, y={int(anchor.cy)})，缺少高对比中心核锚定。",
                })
                intent_alignment = {
                    "status": "MISMATCH",
                    "intent_source": "gaze_pattern",
                    "intended_anchor": "center",
                    "actual_anchor": anchor.label[:24],
                    "actual_anchor_mode": anchor_mode,
                }
            else:
                intent_alignment = {
                    "status": "ALIGNED",
                    "intent_source": "gaze_pattern",
                    "intended_anchor": "center",
                    "actual_anchor": anchor.label[:24],
                    "actual_anchor_mode": anchor_mode,
                }

        # 1b. Declared deductive_hops Hop 1 or Lexical Core Thesis vs Evidence Case Gravity Check
        if intent_alignment["status"] == "N/A" and len(nodes) >= 3:
            hop1_id: str | None = None
            if isinstance(declared_deductive_hops, list):
                for h in declared_deductive_hops:
                    if isinstance(h, dict) and h.get("hop") == 1:
                        bid = str(h.get("block_id") or "").strip()
                        if bid in node_by_id:
                            hop1_id = bid
                        break
            core_node: PointNode | None = node_by_id.get(intent_core_id) if intent_core_id else (node_by_id.get(hop1_id) if hop1_id else None)
            roles = {n.id: _node_semantic_role(n) for n in nodes}
            evidence_nodes = [n for n in nodes if roles[n.id] == "evidence_case"]
            if core_node is None and len(evidence_nodes) >= 2:
                goal_cands = [n for n in nodes if roles[n.id] == "goal_thesis"]
                if goal_cands:
                    goal_cands.sort(key=lambda n: (-len(_GOAL_THESIS_RE.findall(str(n.meta.get("full_text") or n.label))), -len(str(n.meta.get("full_text") or n.label))))
                    core_node = goal_cands[0]
            if core_node is not None and (evidence_nodes or hop1_id):
                tot_area = sum(n.area for n in nodes) or 1.0
                core_share = core_node.area / tot_area
                ev_share = sum(n.area for n in evidence_nodes if n.id != core_node.id) / tot_area
                core_mass_rank = next(i for i, n in enumerate(by_mass, 1) if n.id == core_node.id)
                mismatches: list[str] = []
                if anchor.id != core_node.id and (anchor in evidence_nodes or (hop1_id and core_node.cy > 480)):
                    mismatches.append(f"视觉起点落在了论据/非首跳块({anchor.label[:12]})而非核心目标({core_node.label[:14]})")
                if core_node.cy > 500 and core_share < 0.25 and ev_share > 0.50:
                    mismatches.append(f"核心目标仅占 {core_share:.0%} 面积且沉底(y={int(core_node.cy)}px)，论据反占 {ev_share:.0%}，头重脚轻")
                if core_node.priority_rank > 2 and core_mass_rank > 2 and anchor in evidence_nodes:
                    mismatches.append(f"核心目标视觉排序滞后(扫视#{core_node.priority_rank}/质量#{core_mass_rank})")
                if mismatches:
                    diagnostics.append({
                        "code": "PV_INTENT_VISUAL_GRAVITY_MISMATCH",
                        "severity": "P0_WARN",
                        "detail": "；".join(mismatches),
                    })
                    intent_alignment = {
                        "status": "MISMATCH",
                        "intent_source": "deductive_hops" if hop1_id else "semantic_role",
                        "intended_core": core_node.label[:24],
                        "actual_anchor": anchor.label[:24],
                        "core_area_share": round(core_share, 2),
                        "evidence_area_share": round(ev_share, 2),
                        "core_scan_rank": core_node.priority_rank,
                    }
                else:
                    intent_alignment = {
                        "status": "ALIGNED",
                        "intent_source": "deductive_hops" if hop1_id else "semantic_role",
                        "intended_core": core_node.label[:24],
                        "actual_anchor": anchor.label[:24],
                        "core_area_share": round(core_share, 2),
                        "evidence_area_share": round(ev_share, 2),
                        "core_scan_rank": core_node.priority_rank,
                    }

    # Layer 2a: Explicit vs Reading-Gravity Direction Conflict (e.g., GLM S10 backwards blue arrows!)
    # A left-pointing horizontal arrow conflicts with L->R reading gravity UNLESS it sits strictly below
    # forward L->R arrows as the lower return leg of a clockwise serpentine / cyclic loop (e.g. ui.two_phase_loop).
    fwd_ys = [
        min(ev.y1, ev.y2)
        for ev in exp_vecs
        if ev.kind in ("arrow", "chevron_flow") and ev.dx > 15 and abs(ev.dy) < 28
    ]
    rev_arrows = []
    for ev in exp_vecs:
        if ev.kind not in ("arrow", "chevron_flow"):
            continue
        if ev.dx >= -15 or abs(ev.dy) >= 28:
            continue
        ev_y = (ev.y1 + ev.y2) / 2.0
        if any(fy < ev_y - 24.0 for fy in fwd_ys):
            continue
        if ev.src_id in node_by_id and ev.dst_id in node_by_id:
            sn, dn = node_by_id[ev.src_id], node_by_id[ev.dst_id]
            if sn.id != dn.id and abs(sn.cy - dn.cy) < 42 and sn.y0 < 400:
                rev_arrows.append((sn.label[:12], dn.label[:12]))
    if rev_arrows:
        diagnostics.append({
            "code": "PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT",
            "severity": "P0_WARN",
            "detail": f"检测到 {len(rev_arrows)} 处明线箭头朝左(←)，与左→右阅读重力暗线逆向打架（如 {rev_arrows[0][0]}→{rev_arrows[0][1]}）。",
        })

    # Layer 2b: Causal Vector Inversion (Action/Goal shooting explicit causal arrows AT Historical Precedent/Case Evidence!)
    causal_inversions = []
    for ev in exp_vecs:
        if ev.kind in ("radial_spoke", "cycle_arc", "return_loop"):
            continue
        if ev.src_id in node_by_id and ev.dst_id in node_by_id:
            sn, dn = node_by_id[ev.src_id], node_by_id[ev.dst_id]
            if _node_semantic_role(sn) == "goal_thesis" and _node_semantic_role(dn) == "evidence_case":
                causal_inversions.append((sn.label[:14], dn.label[:14]))
    if causal_inversions:
        diagnostics.append({
            "code": "PV_CAUSAL_VECTOR_INVERSION",
            "severity": "P1_WARN",
            "detail": f"检测到 {len(causal_inversions)} 处因果箭向倒置（目标/行动节点 '{causal_inversions[0][0]}' 用实心箭头指向历史案例/论据 '{causal_inversions[0][1]}'）；应改用“案例→目标”向心汇入箭，或改用无箭头连线表支撑关系。",
        })

    # Layer 3a: Dark-Line X-Crossing (e.g., 2x2 Checkerboard)
    sim_or_sem = [v for v in imp_vecs if v.kind in ("similarity_pair", "semantic_pointer", "ordinal_chain")]
    x_crossings = 0
    for i in range(len(sim_or_sem)):
        for j in range(i + 1, len(sim_or_sem)):
            v1, v2 = sim_or_sem[i], sim_or_sem[j]
            if v1.src_id in (v2.src_id, v2.dst_id) or v1.dst_id in (v2.src_id, v2.dst_id):
                continue
            if _segments_intersect((v1.x1, v1.y1), (v1.x2, v1.y2), (v2.x1, v2.y1), (v2.x2, v2.y2)) is not None:
                x_crossings += 1
    if x_crossings > 0:
        diagnostics.append({
            "code": "PV_DARKLINE_X_CROSSING",
            "severity": "P1_WARN",
            "detail": f"检测到 {x_crossings} 处暗线对角交叉（同模态/同构元素斜向错位），视线需反复折返解码。",
        })

    # Layer 3b: Image-Before-Context Inversion
    img_inv = [
        v for v in imp_vecs
        if v.kind == "alignment_spine" and v.src_id in node_by_id and v.dst_id in node_by_id
        and node_by_id[v.src_id].modality == "image" and node_by_id[v.dst_id].modality == "text"
    ]
    if img_inv:
        diagnostics.append({
            "code": "PV_IMAGE_BEFORE_CONTEXT_INVERSION",
            "severity": "P1_WARN",
            "detail": f"检测到 {len(img_inv)} 处“先图后文”逆序（暗线由截图指向说明卡）。",
        })

    # Layer 3c: Static Symmetric Hexagons with Zero Explicit Flow
    static_hexes = [n for n in nodes if n.meta.get("poly_kind") == "static_hexagon"]
    if len(static_hexes) >= 2 and len(exp_vecs) == 0:
        diagnostics.append({
            "code": "PV_STATIC_HEXAGON_NO_FLOW",
            "severity": "P1_WARN",
            "detail": f"检测到 {len(static_hexes)} 个无方向双尖六边形且明线=0，缺少流程指向与下层承接。",
        })

    # Layer 3d: Connected Components / Orphan Island Check
    undir: dict[str, set[str]] = {n.id: set() for n in nodes}
    for v in exp_vecs + imp_vecs:
        if v.src_id in undir and v.dst_id in undir:
            undir[v.src_id].add(v.dst_id)
            undir[v.dst_id].add(v.src_id)
    comp_seen: set[str] = set()
    components: list[list[str]] = []
    for n in nodes:
        if n.id in comp_seen:
            continue
        stack = [n.id]
        comp = []
        while stack:
            u = stack.pop()
            if u in comp_seen:
                continue
            comp_seen.add(u)
            comp.append(u)
            stack.extend(undir[u] - comp_seen)
        components.append(comp)
    main_comp = max(len(c) for c in components)
    if len(components) > 1 and (len(nodes) - main_comp) > 0:
        diagnostics.append({
            "code": "PV_ORPHAN_ISLAND_DISCONNECT",
            "severity": "P1_WARN",
            "detail": f"画布分裂为 {len(components)} 个断联孤岛（{len(nodes) - main_comp} 个信息点未接入主向量网络）。",
        })

    # Layer 3e: Pure Static Text Wall
    if len(exp_vecs) == 0 and len(nodes) >= 3 and all(n.modality == "text" for n in nodes):
        diagnostics.append({
            "code": "PV_TEXT_WALL_STATIC",
            "severity": "P1_WARN",
            "detail": f"全页 0 条明线且 {len(nodes)} 个块全为纯文字堆叠，缺少因果/拓扑骨架。",
        })

    # Layer 4 (v2.0): Field Physics (Whitespace / Negative-Space Gradient & Visual Center of Mass)
    field_physics = _compute_field_physics(nodes, layout_style=layout_style)
    if field_physics["breathing_grade"] == "suffocated":
        diagnostics.append({
            "code": "PV_FIELD_CROWDING_SUFFOCATION",
            "severity": "P1_WARN",
            "detail": f"画布有效留白率仅 {field_physics['whitespace_ratio']:.1%} 且最小块间距 {field_physics['min_inter_node_gap_px']}px（<6px），存在视觉窒息与拥挤感。",
        })

    # Layer 5 (v2.0): Semantic-vs-Visual Graph Isomorphism Check
    graph_isomorphism = _check_graph_isomorphism(nodes, exp_vecs, imp_vecs, declared_logic_relation)
    for iso_m in graph_isomorphism.get("mismatches") or []:
        diagnostics.append({
            "code": "PV_GRAPH_ISOMORPHISM_MISMATCH",
            "severity": "P1_WARN",
            "subtype": iso_m["subtype"],
            "detail": iso_m["detail"],
        })

    # Aesthetic Vector-Field Metrics ("有条理" / "有张力" / "有层次" / "稳重")
    backbone_cov = main_comp / max(1, len(nodes))
    orderliness = max(
        0.0,
        round(
            backbone_cov
            - 0.25 * x_crossings
            - (0.35 if rev_arrows else 0.0)
            - (0.20 if causal_inversions else 0.0)
            - (0.15 if img_inv else 0.0),
            2,
        ),
    )
    hub_out_deg = sum(1 for v in exp_vecs + imp_vecs if v.src_id == anchor.id or (v.dst_id == anchor.id and v.kind == "radial_spoke")) if anchor.modality == "hub" else 0
    has_cycle = sum(1 for v in exp_vecs if v.kind == "cycle_arc") >= 3
    if hub_out_deg >= 3 or anchor_mode == "radial_intersection_core":
        tension_label = "强张力·中心放射" + ("+旋转闭环" if has_cycle else "")
    elif has_bilateral_bar:
        tension_label = "强张力·双极对抗"
    elif x_crossings > 0:
        tension_label = "错位张力·暗线斜交"
    elif any(v.kind == "contour_slope" for v in imp_vecs):
        tension_label = "凝聚张力·轮廓收敛"
    else:
        tension_label = "平缓线性" if len(exp_vecs) > 0 else "零张力·静态"

    hierarchy_ratio = round(by_mass[0].visual_mass / max(0.001, by_mass[1].visual_mass), 2) if len(by_mass) >= 2 else 1.0
    left_m = sum(n.visual_mass for n in nodes if n.cx < 620)
    right_m = sum(n.visual_mass for n in nodes if n.cx > 660)
    lr_imbalance = round(abs(left_m - right_m) / max(0.01, left_m + right_m), 2)

    aes_tags: list[str] = []
    if orderliness >= 0.85 and not diagnostics:
        aes_tags.append("有条理")
    if tension_label.startswith("强张力") or tension_label.startswith("凝聚张力"):
        aes_tags.append(f"有张力({tension_label})")
    if hierarchy_ratio >= 1.40:
        aes_tags.append("有层次")
    if lr_imbalance <= 0.15 and x_crossings == 0:
        aes_tags.append("稳重")
    if field_physics["breathing_grade"] == "editorial_airy" and layout_style in {"frameless_swiss", "soft_capsule_bento"}:
        aes_tags.append("呼吸感强")

    return {
        "schema_version": POINT_VECTOR_FIELD_VERSION,
        "node_count": len(nodes),
        "anchor_id": anchor.id,
        "anchor_label": anchor.label[:28],
        "anchor_mode": anchor_mode,
        "explicit_count": len(exp_vecs),
        "implicit_count": len(imp_vecs),
        "implicit_kinds": sorted({v.kind for v in imp_vecs}),
        "priority_chain": [
            f"{n.priority_rank}:{n.id}({n.modality})"
            for n in sorted(nodes, key=lambda x: x.priority_rank)[:10]
        ],
        "aesthetic": {
            "orderliness": orderliness,
            "tension": tension_label,
            "hierarchy_ratio": hierarchy_ratio,
            "lr_imbalance": lr_imbalance,
            "components": len(components),
            "tags": aes_tags,
        },
        "field_physics": field_physics,
        "gestalt_groups": gestalt_groups,
        "graph_isomorphism": graph_isomorphism,
        "intent_alignment": intent_alignment,
        "diagnostics": diagnostics,
    }


# ---------------------------------------------------------------------------
# Entry Points: Scene Analyzer + Standalone SVG Pre-Build Sanity Checker
# ---------------------------------------------------------------------------

def _is_chrome_block(root_id: str, y0: float, y1: float) -> bool:
    low = root_id.lower()
    if low in {"engine-background", "bg", "page", "slide_header", "header", "source_footer", "footer", "slide-number"}:
        return True
    if low.endswith(("-hdr", "_hdr", "-header", "_header", "-h1", "-foot", "_foot", "-ft", "_ft", "-footer", "_footer", "-page")):
        return True
    if re.match(r"^(h|f)\d+$", low):
        return True
    return y1 <= 116.0 or (y0 >= 635.0 and y1 >= 655.0)


def _element_text(el: dict[str, Any]) -> str:
    if isinstance(el.get("text"), str):
        return el["text"].strip()
    runs = el.get("runs")
    if isinstance(runs, list):
        return "".join(str(r.get("text") or "") for r in runs if isinstance(r, dict)).strip()
    return ""


def analyze_scene_point_vector_field(
    scene: dict[str, Any],
    *,
    page_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Analyze a compiled HTR scene dict into a whole-canvas Point-Vector Field & Audit report."""
    scene_body = scene.get("scene") if isinstance(scene.get("scene"), dict) else scene
    meta = page_meta if isinstance(page_meta, dict) else {}
    page_role = str(meta.get("page_role") or meta.get("intent") or scene_body.get("page_role") or "").strip().lower()
    if page_role in _NON_CONTENT_ROLES:
        return {"schema_version": POINT_VECTOR_FIELD_VERSION, "skipped": True, "reason": f"non_content_role:{page_role}", "diagnostics": []}

    elements = scene_body.get("elements") if isinstance(scene_body.get("elements"), list) else []
    nodes: list[PointNode] = []
    explicit_vectors: list[VectorEdge] = []
    axis_dividers: list[dict[str, Any]] = []
    layout_groups: dict[str, dict[str, Any]] = {}

    for el in elements:
        if not isinstance(el, dict):
            continue
        eid = str(el.get("id") or "")
        fr = el.get("frame")
        if not isinstance(fr, list) or len(fr) != 4:
            continue
        x0, y0, w, h = [float(v) for v in fr]
        if w <= 1 or h <= 1 or (w >= 1220 and h >= 680):
            continue
        root_id = eid.split("--", 1)[0] or eid
        if _is_chrome_block(root_id, y0, y0 + h):
            continue
        etype = str(el.get("type") or "").lower()
        if etype == "canvas_svg" and isinstance(el.get("svg"), str):
            sn, sv, sd = extract_svg_point_vector_primitives(el["svg"], (x0, y0, w, h), root_id)
            nodes.extend(sn)
            explicit_vectors.extend(sv)
            axis_dividers.extend(sd)
            continue

        g = layout_groups.setdefault(root_id, {
            "id": root_id, "x0": x0, "y0": y0, "x1": x0 + w, "y1": y0 + h,
            "types": set(), "texts": [], "best_hue": "neutral", "best_pop": 0.0,
        })
        g["x0"] = min(g["x0"], x0)
        g["y0"] = min(g["y0"], y0)
        g["x1"] = max(g["x1"], x0 + w)
        g["y1"] = max(g["y1"], y0 + h)
        g["types"].add(etype)
        t = _element_text(el)
        if t:
            g["texts"].append((y0, x0, t))
        for k in ("fill", "stroke", "color", "accent"):
            rgb = _parse_hex_rgb(el.get(k))
            if rgb:
                hue, pop = _classify_hue(rgb)
                if pop > g["best_pop"]:
                    g["best_pop"] = pop
                    if hue != "neutral" or g["best_hue"] == "neutral":
                        g["best_hue"] = hue

    for g in layout_groups.values():
        g["texts"].sort()
        full_text = " ".join(t for _, _, t in g["texts"])
        label = " | ".join(t for _, _, t in g["texts"][:2])[:34] or g["id"]
        types = g["types"]
        mod = "chart" if "chart" in types else ("image" if "image" in types else ("table" if ("table" in types or "table" in g["id"].lower()) else "text"))
        nodes.append(PointNode(
            id=g["id"], label=label, x0=g["x0"], y0=g["y0"], x1=g["x1"], y1=g["y1"],
            modality=mod, hue_family=g["best_hue"], ordinal=_parse_ordinal(label),
            contrast_pop=g["best_pop"], source_layer="layout", meta={"full_text": full_text},
        ))

    res = solve_point_vector_field(
        nodes,
        explicit_vectors,
        axis_dividers,
        intent_core_id=meta.get("intent_core_id"),
        declared_gaze_pattern=meta.get("gaze_pattern"),
        declared_deductive_hops=meta.get("deductive_hops"),
        declared_logic_relation=meta.get("logic_relation") or meta.get("relation"),
        layout_style=str(meta.get("layout_style") or "classic_grid"),
        check_intent_gravity=True,
    )
    res["skipped"] = False
    return res


def inspect_svg_vector_sanity(svg_raw: str) -> dict[str, Any]:
    """Fast pre-build vector & causal direction check for standalone `custom_svg` (`check-svg` hook)."""
    nodes, exp_vecs, dividers = extract_svg_point_vector_primitives(svg_raw, frame=None, prefix="svg")
    if not nodes:
        return {"checked": False, "warnings": [], "errors": []}
    res = solve_point_vector_field(nodes, exp_vecs, dividers, check_intent_gravity=False)
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for d in res.get("diagnostics") or []:
        code = d.get("code")
        if code == "PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT":
            errors.append(d)
        elif code in {"PV_CAUSAL_VECTOR_INVERSION", "PV_STATIC_HEXAGON_NO_FLOW"}:
            warnings.append(d)
    return {
        "checked": True,
        "node_count": res["node_count"],
        "explicit_vectors": res["explicit_count"],
        "implicit_vectors": res["implicit_count"],
        "tension": (res.get("aesthetic") or {}).get("tension"),
        "orderliness": (res.get("aesthetic") or {}).get("orderliness"),
        "errors": errors,
        "warnings": warnings,
    }
