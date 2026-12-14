"""Estimate the spatial distribution of slide marks in a fixed observation window.

Read the current computed SVG only. This diagnostic neither measures semantic
content nor proves that marks are visible in PowerPoint. No master/layout paint,
occlusion test, author coordinates, or change to the solver objective.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import pairwise
from math import ceil, cos, floor, hypot, isfinite, log1p, pi, sin

from presentation_canvas_svg import LIMITS
from presentation_measurement import IDENTITY, _line_advances, _mapped, _styles

# The two light-shell calibration panels share this logical observation window.
# Do not stretch it to other canvases or use it for placement.
_LEFT, _TOP, _COLS, _ROWS, _SIZE = 50, 150, 59, 24, 20
_RIGHT, _BOTTOM = _LEFT + _COLS * _SIZE, _TOP + _ROWS * _SIZE
_COUNT = _COLS * _ROWS
_DARK, _LIGHT = 176, 210
_STEP = _SIZE // 4
_CIRCLE = tuple((cos(pi * i / 12), sin(pi * i / 12)) for i in range(24))
_PALETTE = {"white": "#ffffff", "black": "#000000", "none": None, "transparent": None}
_SKIP = {"defs", "metadata", "filter", "title", "desc", "symbol", "clipPath", "mask"}
_BOLD = {"bold", "600", "700", "800", "900"}

# Full fit, 613 legacy PowerPoint slides (499 unordered pairs, five group
# folds for validation). No development or alternative-layout targets in fit.
# 20261213/14-space/area/trained.json, result.{3,10}.coeff.-1.params
# SHA256 45a4ef6fb75a529dfbed4430bc1914cf0a0efe73a2323964aa54a79d4f4253ce
# Newton logistic regression on log1p(min(400, area)), ridge 1 except bias.
# Each class target is a fraction (3% or 10%) of pixels with min(R,G,B)<176.
# Coefficient order: intercept, fill, text, stroke, light, rule, bold, path.
_TRAINED3 = (-6.461921497388187, 2.925540253368132, 1.7533115390114655, 2.73694131344321,
             0.3007708622920833, 2.9368131922991303, 1.8657810226304172, 2.71509817350557)
_TRAINED10 = (-8.90912063088073, 2.647718068376173, 1.8138994780182258, 2.3183058498801064,
              0.17284487084561995, 0.7617469245829499, 1.9926086894180988, 2.44649265211367)


class _Unsupported(ValueError):
    """Fixed reason code, never include private data or an input path."""


@lru_cache(maxsize=128)
def _channel(color):
    color = _PALETTE.get(color, color)
    if color is None:
        return 255
    if not color.startswith("#") or len(color) not in (4, 7):
        raise _Unsupported("paint")
    if len(color) == 4:
        color = "#" + "".join(c * 2 for c in color[1:])
    return min(int(color[p:p+2], 16) for p in (1, 3, 5))


def _alpha(style, key):
    value = float(style.get(key, 1))
    if not 0 <= value <= 1:
        raise _Unsupported("alpha")
    return value


def _intersects_window(baseline, size):
    """Skip width measurement only when the entire line falls outside the window."""
    if not isfinite(baseline) or not isfinite(size) or size <= 0:
        raise _Unsupported("text_geometry")
    top = baseline - .80 * size
    return top < _BOTTOM and top + size > _TOP


def _summary(mask):
    """Largest all-empty rectangle on a *uniform* grid, O(rows*cols)."""
    heights = [0] * (_COLS + 1)
    best, box, tail = 0, [_LEFT, _TOP, 0, 0], 0
    for row in range(_ROWS):
        start = row * _COLS
        band = mask[start:start + _COLS]
        tail = 0 if any(band) else tail + 1
        for j, cell in enumerate(band):
            heights[j] = 0 if cell else heights[j] + 1
        stack = []
        for x, ht in enumerate(heights):
            left = x
            while stack and stack[-1][1] > ht:
                left, high = stack.pop()
                area = high * (x - left)
                if area > best:
                    best = area
                    box = [_LEFT + _SIZE * left, _TOP + _SIZE * (row + 1 - high),
                           _SIZE * (x - left), _SIZE * high]
            if not stack or stack[-1][1] < ht:
                stack.append((left, ht))
    occupied = sum(mask)
    return {"occupied_cells": occupied, "bottom_rows": tail, "blank_cells": best,
            "tiles": round(occupied / _COUNT, 4), "bottom_blank": round(tail / _ROWS, 4),
            "largest_blank": round(best / _COUNT, 4), "blank_xywh": box}


def _scores(cells):
    geom, trained, sensitive = (bytearray(_COUNT) for _ in range(3))
    # The two negative intercepts and the area cut leave untouched cells blank.
    for i, values in cells.items():
        fill, text, stroke, _light, rule, bold, path = values
        area = fill + .2 * text + stroke + rule + .25 * bold + path
        # 3% of a 20x20 tile. Only absorb arithmetic noise at the exact cut.
        geom[i] = area >= 12 - 1e-9
        a, b = _TRAINED3[0], _TRAINED10[0]
        for j, value in enumerate(values, 1):
            if value:
                feature = log1p(min(400., value))
                a += _TRAINED3[j] * feature
                b += _TRAINED10[j] * feature
        # sigmoid >= .5 iff the linear predictor is nonnegative.
        trained[i], sensitive[i] = a >= 0, b >= 0
    return {"geom3": _summary(geom), "trained3": _summary(trained), "trained10": _summary(sensitive)}


def _paths(node, tag):
    """Use the guarded renderer's parser, then sample curves in eight steps."""

    def value(key):
        return float(node.get(key, 0))

    if tag in ("polyline", "polygon"):
        from svg_to_pptx.drawingml.paths import parse_svg_points

        yield parse_svg_points(node.get("points", ""), min_points=2), tag == "polygon"
    elif tag in ("circle", "ellipse"):
        x, y = value("cx"), value("cy")
        a, b = (value("r"),) * 2 if tag == "circle" else (value("rx"), value("ry"))
        if a < 0 or b < 0:
            raise _Unsupported("ellipse")
        if not a or not b:
            return
        yield [(x + a * u, y + b * v) for u, v in _CIRCLE], True
    elif tag == "line":
        yield [(value("x1"), value("y1")), (value("x2"), value("y2"))], False
    elif tag == "rect":
        x, y, a, b = value("x"), value("y"), value("width"), value("height")
        if a < 0 or b < 0:
            raise _Unsupported("rect")
        if not a or not b:
            return  # a zero-count histogram bin paints nothing
        yield [(x, y), (x+a, y), (x+a, y+b), (x, y+b)], True
    elif tag == "path":
        from svg_to_pptx.drawingml.paths import (
            normalize_path_commands,
            parse_svg_path,
            svg_path_to_absolute,
        )

        points = []
        commands = svg_path_to_absolute(parse_svg_path(node.get("d", "")))
        for cmd in normalize_path_commands(commands):
            if cmd.cmd == "M":
                if points:
                    yield points, False
                points = [tuple(cmd.args)]
            elif cmd.cmd == "L" and points:
                points.append(tuple(cmd.args))
            elif cmd.cmd == "Z" and points:
                yield points, True
                points = []
            elif cmd.cmd == "C" and points:
                x, y = points[-1]
                u, v, p, q, a, b = cmd.args
                for i in range(1, 9):
                    t, s = i / 8, 1 - i / 8
                    points.append((s**3*x + 3*t*s*s*u + 3*t*t*s*p + t**3*a,
                                   s**3*y + 3*t*s*s*v + 3*t*t*s*q + t**3*b))
            else:
                raise _Unsupported("path")
        if points:
            yield points, False
    else:
        raise _Unsupported("element")


class _Grid:
    """Seven area features per tile. Feature sums intentionally include overlap."""

    def __init__(self):
        from svg_to_pptx.drawingml import utils

        self.transform = utils
        self.cells = defaultdict(lambda: [0.] * 7)
        self.unknown = Counter()
        self.approx = Counter()
        # Bounded independently of canvas input limits. Include scanline/edge
        # pairs, touched cells and contour steps even if mostly off screen.
        self.remaining = 250_000

    def spend(self, n):
        self.remaining -= n
        if self.remaining < 0:
            raise _Unsupported("work_budget")

    def box(self, k, x, y, x2, y2):
        x, y, x2, y2 = max(x, _LEFT), max(y, _TOP), min(x2, _RIGHT), min(y2, _BOTTOM)
        if x >= x2 or y >= y2:
            return
        left, right = floor((x-_LEFT)/_SIZE), ceil((x2-_LEFT)/_SIZE)
        top, bottom = floor((y-_TOP)/_SIZE), ceil((y2-_TOP)/_SIZE)
        self.spend((bottom-top) * (right-left))
        for row in range(top, bottom):
            offset = row * _COLS
            start = _TOP + _SIZE * row
            h = min(y2, start+_SIZE) - max(y, start)
            for col in range(left, right):
                start = _LEFT + _SIZE * col
                self.cells[offset+col][k] += h * (min(x2, start+_SIZE) - max(x, start))

    def stroke(self, k, width, x, y, a, b):
        if x == a or y == b:
            pad = width / 2
            self.box(4 if k == 2 and width <= 1.5 else k,
                     min(x, a)-pad, min(y, b)-pad, max(x, a)+pad, max(y, b)+pad)
            return
        length = hypot(a-x, b-y)
        steps = ceil(length/_STEP)
        self.spend(steps)
        for i in range(steps):
            t = (i+.5)/steps
            u, v = x + t*(a-x), y + t*(b-y)
            if _LEFT <= u < _RIGHT and _TOP <= v < _BOTTOM:
                index = int((v-_TOP)//_SIZE) * _COLS + int((u-_LEFT)//_SIZE)
                self.cells[index][k] += width * length / steps

    def surface(self, k, points):
        # Four clipped scan lines per tile. Holes in compound paths are not
        # subtracted from feature sums, matching the calibrated approximation.
        if len(points) < 3:
            return
        low = max(_TOP, min(p[1] for p in points))
        high = min(_BOTTOM, max(p[1] for p in points))
        if high <= low:
            return
        edges = [(x, y, a, b) for (x, y), (a, b) in zip(points, points[1:] + points[:1])
                 if abs(y-b) > .00001]
        start, stop = floor((low-_TOP)/_STEP), ceil((high-_TOP)/_STEP)
        self.spend((stop-start) * len(edges))
        for j in range(start, stop):
            lo, hi = max(low, _TOP+j*_STEP), min(high, _TOP+(j+1)*_STEP)
            v = (lo+hi) / 2
            xs = sorted(x + (a-x) * (v-y) / (b-y) for x, y, a, b in edges
                        if min(y, b) <= v < max(y, b))
            for x, a in zip(xs[::2], xs[1::2]):
                self.box(k, x, lo, a, hi)

    def text(self, node, style, matrix, fill, opacity):
        alpha = opacity * _alpha(style, "fill-opacity")
        if fill >= _DARK and not any(255 - (255 - _channel(c.get("fill", "white"))) * alpha < _DARK
                                     for c in node.iter() if c is not node):
            return
        include = _intersects_window if matrix == IDENTITY else None
        for line, anchor in _line_advances(node, style, include_line=include):
            x, y = line["baseline"]
            size = line["font_size_px"]
            w = line["estimated_advance_px"]
            x -= {"middle": .5, "end": 1}.get(anchor, 0) * w
            box = x, y-.80*size, w, size
            a, b, width, height = box if matrix == IDENTITY else _mapped(box, matrix)
            if not all(isfinite(value) for value in (a, b, width, height)) or size <= 0:
                raise _Unsupported("text_geometry")
            bold = any(str(run["font_weight"]) in _BOLD for run in line["runs"])
            self.box(5 if bold else 1, a, b, a+width, b+height)

    def visit(self, node, inherited, matrix, opacity):
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in _SKIP or node.get("data-pptx-layer") in ("master", "layout"):
            return
        s = _styles(node, inherited)
        if s.get("visibility") == "hidden" or s.get("display") == "none":
            return
        opacity *= _alpha(s, "opacity")
        if not opacity:
            return
        if any(s.get(key, "none") != "none" for key in ("clip-path", "mask", "filter")):
            self.unknown["effect"] += 1
            return
        if s.get("transform"):
            op = self.transform.parse_transform_matrix(s["transform"])
            matrix = self.transform.matrix_multiply(matrix, op)
            if not all(isfinite(x) for x in matrix) or matrix[0]*matrix[3] == matrix[1]*matrix[2]:
                raise _Unsupported("transform")
        if tag in ("svg", "g", "a"):
            if opacity < 1:
                self.approx["group_alpha"] += 1
            for child in node:
                self.visit(child, s, matrix, opacity)
            return
        if tag == "image":
            self.unknown["image"] += 1
            return
        if tag not in ("text", "path", "polyline", "polygon", "line", "rect", "circle", "ellipse"):
            self.unknown["element"] += 1
            return

        def level(key, default):
            alpha = opacity * _alpha(s, key + "-opacity")
            if 0 < alpha < 1:
                self.approx["alpha_on_white"] += 1
            return 255 - (255 - _channel(s.get(key, default))) * alpha

        fill, stroke = level("fill", "black"), level("stroke", "none")
        if tag == "text":
            if stroke < _LIGHT or s.get("dx") or s.get("dy"):
                self.unknown["text_style"] += 1
                return
            self.text(node, s, matrix, fill, opacity)
            return
        if min(fill, stroke) >= _LIGHT:
            return
        if s.get("stroke-dasharray"):
            self.approx["solid_for_dash"] += 1
        if any(s.get(key) for key in ("marker-start", "marker-end", "marker-mid")):
            self.approx["marker_omitted"] += 1
        width = float(s.get("stroke-width", 1)) * hypot(matrix[0], matrix[1])
        if not 0 <= width <= LIMITS["number"]:
            raise _Unsupported("stroke")
        if stroke < _LIGHT and abs(hypot(matrix[2], matrix[3])-hypot(matrix[0], matrix[1])) > 1e-9:
            self.approx["stroke_scale"] += 1
        self.spend(len(node.get("d", "")) + len(node.get("points", "")))
        for index, (points, closed) in enumerate(_paths(node, tag)):
            if not points:
                continue
            if matrix != IDENTITY:
                points = [self.transform.transform_point(matrix, x, y) for x, y in points]
            if not all(abs(x) <= LIMITS["number"] and abs(y) <= LIMITS["number"] for x, y in points):
                raise _Unsupported("coordinates")
            if fill < _LIGHT and tag != "line":
                if index == 1:
                    self.approx["compound_path"] += 1
                if tag == "rect" and matrix == IDENTITY:
                    self.box(0 if fill < _DARK else 3, *points[0], *points[2])
                else:
                    self.surface((0 if tag == "rect" else 6) if fill < _DARK else 3, points)
            if width > 0 and stroke < _LIGHT:
                if closed:
                    points.append(points[0])
                for a, b in pairwise(points):
                    self.stroke(2 if stroke < _DARK else 3, width, *a, *b)


def _check_scope(root, canvas):
    view = tuple(map(float, root.get("viewBox", "").replace(",", " ").split()))
    declared = float(root.get("width", 1280)), float(root.get("height", 720))
    if (root.tag.rsplit("}", 1)[-1] != "svg" or tuple(canvas) != (1280, 720)
            or view != (0, 0, 1280, 720) or declared != tuple(canvas)):
        raise _Unsupported("canvas")
    master = root.get("data-pptx-master", "")
    theme = master.startswith("theme-") and root.get("data-pptx-layout") == master + "-content"
    if master not in ("", "engine-white") and not theme:
        raise _Unsupported("master")
    stack = [(root, 0)]
    count = text_size = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if count + len(stack) + len(node) > 2 * LIMITS["elements"] or depth > LIMITS["depth"]:
            raise _Unsupported("tree_budget")
        tag = node.tag.rsplit("}", 1)[-1]
        if len(node.get("d", "")) + len(node.get("points", "")) > 2 * LIMITS["commands"]:
            raise _Unsupported("path_budget")
        if len(node.get("style", "")) + len(node.get("transform", "")) > 4096:
            raise _Unsupported("style_budget")
        if tag in ("text", "tspan"):
            text_size += len(node.text or "") + len(node.tail or "")
            if text_size > 4096 or len(node) > 256:
                raise _Unsupported("text_budget")
        if tag == "tspan" and any(node.get(k) for k in (
                "style", "opacity", "fill-opacity", "dx", "transform", "mask", "clip-path", "filter", "display", "visibility")):
            raise _Unsupported("text_run")
        if node.get("id") in ("engine-background", "page-background") and _channel(node.get("fill", "black")) < _LIGHT:
            raise _Unsupported("background")
        if node is not root and tag in ("style", "svg"):
            raise _Unsupported("nested_viewport_or_style")
        stack.extend((child, depth+1) for child in node)
    return "theme_content" if theme else "plain"


def estimate_visual_space(root, canvas):
    """Use only after the matching runtime was verified for this render."""
    report = {"scope": "light_shell_without_master_or_layout", "window_xywh": [_LEFT, _TOP, _RIGHT-_LEFT, _BOTTOM-_TOP],
              "grid": [_COLS, _ROWS], "model": "ink-20261213", "unknown": {}, "approximations": {},
              "limits": "fixed_window_text_envelopes_additive_marks_no_occlusion"}
    try:
        report["shell"] = _check_scope(root, canvas)
        grid = _Grid()
        grid.visit(root, {}, IDENTITY, 1.)
        report["unknown"] = dict(grid.unknown)
        report["approximations"] = dict(grid.approx)
        if grid.unknown:
            return dict(report, status="partial")
        return dict(report, status="estimated", **_scores(grid.cells))
    except _Unsupported as exc:
        return dict(report, status="not_assessable", reason=str(exc))
    except (ArithmeticError, AttributeError, ImportError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return dict(report, status="not_assessable", reason="unmeasured")
