#!/usr/bin/env python3
"""Discrete Differential Geometry (DDG) Mesh & Native PowerPoint gradFill Facet Engine.

Implements topology-preserving, curvature-adaptive triangulation and exact affine
DrawingML `<a:gradFill>` shading in pure Python stdlib (with automatic NumPy speedup
when installed) for two complementary HTR use cases:
1. Ultra-fine native PowerPoint vector artwork / key visuals (stress-testing PPTX
   rendering fidelity on complex faces, eyes, specular highlights, and lighting).
2. Sleek low-poly geometric executive slide backdrops & custom theme skins.

Core Mathematical Operators:
- 1st & 2nd Fundamental Form image fields: RGB Sobel gradient magnitude `||∇I||`
  and discrete Hessian Frobenius curvature `||∇²I||_F` (`compute_differential_fields`).
- Robust Bowyer-Watson Delaunay triangulation with guaranteed star-shaped cavity
  trimming (`triangulate_delaunay`) and combinatorial 2-manifold verifier checking
  Euler characteristic `chi = V - E + F = 1` (`verify_manifold_topology`).
- Garland-Heckbert (1995) error-driven greedy insertion using exact per-triangle
  affine `<a:gradFill>` reconstruction error (`refine_mesh_greedy_error`).
- Dyn-Levin-Rippa (1990) Data-Dependent Triangulation (DDT) interior edge flipping
  to snap triangle edges along ink contours and shading creases (`flip_edges_ddt`).
- Feature-preserving tangential Laplacian smoothing (`smooth_mesh_tangential`).
- Garland-Heckbert (1997) 5D Space-Color Quadric Error Metric (QEM) edge-collapse
  mesh simplification with link-condition topology lock (`simplify_mesh_qem`).
- Exact PowerPoint OOXML `<a:lin ang="..." scaled="0"/>` bounding-box stop solver
  and native PPTX / SVG exporters (`fit_facet_gradfill`, `export_mesh_to_pptx`,
  `export_mesh_to_svg`).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import heapq
import json
import math
from pathlib import Path
from typing import Any, Sequence
import zipfile
from xml.sax.saxutils import escape as _xml_escape

try:
    import numpy as _np  # type: ignore
except Exception:
    _np = None

try:
    from PIL import Image as _PILImage  # type: ignore
except Exception:
    _PILImage = None

EMU_PER_INCH = 914400
Point = tuple[float, float]
Tri = tuple[int, int, int]


# ---------------------------------------------------------------------------
# Basic geometric predicates (screen coords: +x right, +y down; positive = CW)
# ---------------------------------------------------------------------------

def orient2d(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def tri_area(a: Point, b: Point, c: Point) -> float:
    return 0.5 * abs(orient2d(a, b, c))


def incircle(a: Point, b: Point, c: Point, d: Point) -> float:
    """Positive iff `d` lies strictly inside circumcircle of positive-oriented `(a, b, c)`."""
    adx, ady = a[0] - d[0], a[1] - d[1]
    bdx, bdy = b[0] - d[0], b[1] - d[1]
    cdx, cdy = c[0] - d[0], c[1] - d[1]
    alift = adx * adx + ady * ady
    blift = bdx * bdx + bdy * bdy
    clift = cdx * cdx + cdy * cdy
    return (
        adx * (bdy * clift - blift * cdy)
        - ady * (bdx * clift - blift * cdx)
        + alift * (bdx * cdy - bdy * cdx)
    )


def tri_min_angle_deg(a: Point, b: Point, c: Point) -> float:
    ab = math.hypot(b[0] - a[0], b[1] - a[1])
    bc = math.hypot(c[0] - b[0], c[1] - b[1])
    ca = math.hypot(a[0] - c[0], a[1] - c[1])
    if ab <= 1e-12 or bc <= 1e-12 or ca <= 1e-12:
        return 0.0

    def _ang(s1: float, s2: float, opp: float) -> float:
        cos_v = max(-1.0, min(1.0, (s1 * s1 + s2 * s2 - opp * opp) / (2.0 * s1 * s2)))
        return math.degrees(math.acos(cos_v))

    return min(_ang(ab, ca, bc), _ang(ab, bc, ca), _ang(bc, ca, ab))


def _clamp_u8(v: float) -> int:
    return 0 if v <= 0.0 else (255 if v >= 255.0 else int(round(v)))


def _rgb_to_hex(rgb: Sequence[float]) -> str:
    return f"{_clamp_u8(rgb[0]):02X}{_clamp_u8(rgb[1]):02X}{_clamp_u8(rgb[2]):02X}"


# ---------------------------------------------------------------------------
# RGB Grid Helpers (works on pure-Python list[list[tuple]] or numpy ndarray)
# ---------------------------------------------------------------------------

def _as_rgb_array(rgb_grid: Any) -> tuple[Any, int, int, bool]:
    """Normalize input RGB image into (arr, width, height, is_numpy)."""
    if _np is not None:
        if isinstance(rgb_grid, _np.ndarray):
            arr = rgb_grid.astype(_np.float32, copy=False)
        else:
            arr = _np.asarray(rgb_grid, dtype=_np.float32)
        if arr.ndim != 3 or arr.shape[2] < 3:
            raise ValueError("rgb_grid must have shape (H, W, 3)")
        arr = arr[:, :, :3]
        h, w = int(arr.shape[0]), int(arr.shape[1])
        return arr, w, h, True
    h = len(rgb_grid)
    if h == 0:
        raise ValueError("rgb_grid cannot be empty")
    w = len(rgb_grid[0])
    if w == 0:
        raise ValueError("rgb_grid rows cannot be empty")
    return rgb_grid, w, h, False


def load_image_rgb(path: str | Path, *, max_dim: int | None = None) -> Any:
    """Load an image file as an RGB float32 array (H, W, 3) via Pillow."""
    if _PILImage is None:
        raise RuntimeError("Pillow is required to load image files from disk")
    im = _PILImage.open(path).convert("RGB")
    if max_dim is not None and max(im.size) > max_dim:
        scale = max_dim / float(max(im.size))
        nw = max(2, int(round(im.size[0] * scale)))
        nh = max(2, int(round(im.size[1] * scale)))
        im = im.resize((nw, nh), _PILImage.Resampling.LANCZOS)
    if _np is not None:
        return _np.asarray(im, dtype=_np.float32)
    w, h = im.size
    raw = list(im.getdata())
    return [[tuple(float(c) for c in raw[y * w + x]) for x in range(w)] for y in range(h)]


def _sample_rgb_bilinear(arr: Any, w: int, h: int, is_np: bool, x: float, y: float) -> tuple[float, float, float]:
    fx = max(0.0, min(float(w - 1), x))
    fy = max(0.0, min(float(h - 1), y))
    x0 = int(math.floor(fx))
    y0 = int(math.floor(fy))
    x1 = min(w - 1, x0 + 1)
    y1 = min(h - 1, y0 + 1)
    tx = fx - x0
    ty = fy - y0
    if is_np:
        c00 = arr[y0, x0]
        c10 = arr[y0, x1]
        c01 = arr[y1, x0]
        c11 = arr[y1, x1]
        c = (
            c00 * ((1.0 - tx) * (1.0 - ty))
            + c10 * (tx * (1.0 - ty))
            + c01 * ((1.0 - tx) * ty)
            + c11 * (tx * ty)
        )
        return (float(c[0]), float(c[1]), float(c[2]))
    c00 = arr[y0][x0]
    c10 = arr[y0][x1]
    c01 = arr[y1][x0]
    c11 = arr[y1][x1]
    w00 = (1.0 - tx) * (1.0 - ty)
    w10 = tx * (1.0 - ty)
    w01 = (1.0 - tx) * ty
    w11 = tx * ty
    return (
        c00[0] * w00 + c10[0] * w10 + c01[0] * w01 + c11[0] * w11,
        c00[1] * w00 + c10[1] * w10 + c01[1] * w01 + c11[1] * w11,
        c00[2] * w00 + c10[2] * w10 + c01[2] * w01 + c11[2] * w11,
    )


# ---------------------------------------------------------------------------
# 1. Differential Geometry Fields (1st & 2nd Fundamental Forms)
# ---------------------------------------------------------------------------

def compute_differential_fields(
    rgb_grid: Any,
    *,
    roi_boxes: Sequence[tuple[float, float, float, float, float]] | None = None,
) -> dict[str, Any]:
    """Compute First & Second Fundamental Form fields of the image surface.

    Returns:
      - `width`, `height`
      - `grad_dx`, `grad_dy`, `grad_mag`: Sobel 1st-order directional derivatives & norm
      - `hessian_norm`: Frobenius norm `sqrt(I_xx^2 + 2*I_xy^2 + I_yy^2)`
      - `importance`: normalized `[1.0, ...]` spatial weight map combining edge
        energy, Hessian curvature, and optional `roi_boxes=[(x0,y0,x1,y1,boost), ...]`.
        ROI coords in `[0, 1]` are treated as normalized fractions of `(width, height)`.
    """
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    if is_np:
        # Perceptual luminance
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        pad = _np.pad(arr, ((1, 1), (1, 1), (0, 0)), mode="edge")
        gx_rgb = (
            (pad[0:h, 2:w + 2] + 2.0 * pad[1:h + 1, 2:w + 2] + pad[2:h + 2, 2:w + 2])
            - (pad[0:h, 0:w] + 2.0 * pad[1:h + 1, 0:w] + pad[2:h + 2, 0:w])
        ) * 0.125
        gy_rgb = (
            (pad[2:h + 2, 0:w] + 2.0 * pad[2:h + 2, 1:w + 1] + pad[2:h + 2, 2:w + 2])
            - (pad[0:h, 0:w] + 2.0 * pad[0:h, 1:w + 1] + pad[0:h, 2:w + 2])
        ) * 0.125
        grad_mag = _np.sqrt(_np.sum(gx_rgb * gx_rgb + gy_rgb * gy_rgb, axis=2))

        pl = _np.pad(lum, ((1, 1), (1, 1)), mode="edge")
        grad_dx = (
            (pl[0:h, 2:w + 2] + 2.0 * pl[1:h + 1, 2:w + 2] + pl[2:h + 2, 2:w + 2])
            - (pl[0:h, 0:w] + 2.0 * pl[1:h + 1, 0:w] + pl[2:h + 2, 0:w])
        ) * 0.125
        grad_dy = (
            (pl[2:h + 2, 0:w] + 2.0 * pl[2:h + 2, 1:w + 1] + pl[2:h + 2, 2:w + 2])
            - (pl[0:h, 0:w] + 2.0 * pl[0:h, 1:w + 1] + pl[0:h, 2:w + 2])
        ) * 0.125
        ixx = pl[1:h + 1, 2:w + 2] - 2.0 * pl[1:h + 1, 1:w + 1] + pl[1:h + 1, 0:w]
        iyy = pl[2:h + 2, 1:w + 1] - 2.0 * pl[1:h + 1, 1:w + 1] + pl[0:h, 1:w + 1]
        ixy = 0.25 * (pl[2:h + 2, 2:w + 2] - pl[2:h + 2, 0:w] - pl[0:h, 2:w + 2] + pl[0:h, 0:w])
        hessian_norm = _np.sqrt(ixx * ixx + 2.0 * ixy * ixy + iyy * iyy)

        g_scale = float(_np.percentile(grad_mag, 95)) + 1e-5
        h_scale = float(_np.percentile(hessian_norm, 95)) + 1e-5
        imp = 1.0 + 1.8 * _np.clip(grad_mag / g_scale, 0.0, 4.0) + 1.4 * _np.clip(hessian_norm / h_scale, 0.0, 4.0)
        if roi_boxes:
            for box in roi_boxes:
                x0, y0, x1, y1, boost = box
                if x1 <= 1.01 and y1 <= 1.01:
                    ix0, iy0 = int(round(x0 * w)), int(round(y0 * h))
                    ix1, iy1 = int(round(x1 * w)), int(round(y1 * h))
                else:
                    ix0, iy0, ix1, iy1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
                ix0, ix1 = max(0, ix0), min(w, ix1)
                iy0, iy1 = max(0, iy0), min(h, iy1)
                if ix1 > ix0 and iy1 > iy0:
                    imp[iy0:iy1, ix0:ix1] *= float(boost)
        return {
            "width": w,
            "height": h,
            "grad_dx": grad_dx,
            "grad_dy": grad_dy,
            "grad_mag": grad_mag,
            "hessian_norm": hessian_norm,
            "importance": imp.astype(_np.float32),
            "is_numpy": True,
        }

    # Pure-Python fallback
    lum = [[0.299 * arr[y][x][0] + 0.587 * arr[y][x][1] + 0.114 * arr[y][x][2] for x in range(w)] for y in range(h)]

    def _l(yy: int, xx: int) -> float:
        return lum[max(0, min(h - 1, yy))][max(0, min(w - 1, xx))]

    grad_dx = [[0.0] * w for _ in range(h)]
    grad_dy = [[0.0] * w for _ in range(h)]
    grad_mag = [[0.0] * w for _ in range(h)]
    hess = [[0.0] * w for _ in range(h)]
    imp = [[1.0] * w for _ in range(h)]
    g_max = 1e-5
    h_max = 1e-5
    for y in range(h):
        for x in range(w):
            dx = ((_l(y - 1, x + 1) + 2.0 * _l(y, x + 1) + _l(y + 1, x + 1)) - (_l(y - 1, x - 1) + 2.0 * _l(y, x - 1) + _l(y + 1, x - 1))) * 0.125
            dy = ((_l(y + 1, x - 1) + 2.0 * _l(y + 1, x) + _l(y + 1, x + 1)) - (_l(y - 1, x - 1) + 2.0 * _l(y - 1, x) + _l(y - 1, x + 1))) * 0.125
            gm = math.hypot(dx, dy)
            ixx = _l(y, x + 1) - 2.0 * _l(y, x) + _l(y, x - 1)
            iyy = _l(y + 1, x) - 2.0 * _l(y, x) + _l(y - 1, x)
            ixy = 0.25 * (_l(y + 1, x + 1) - _l(y + 1, x - 1) - _l(y - 1, x + 1) + _l(y - 1, x - 1))
            hn = math.sqrt(ixx * ixx + 2.0 * ixy * ixy + iyy * iyy)
            grad_dx[y][x] = dx
            grad_dy[y][x] = dy
            grad_mag[y][x] = gm
            hess[y][x] = hn
            if gm > g_max:
                g_max = gm
            if hn > h_max:
                h_max = hn
    for y in range(h):
        for x in range(w):
            v = 1.0 + 1.8 * (grad_mag[y][x] / g_max) + 1.4 * (hess[y][x] / h_max)
            if roi_boxes:
                for x0, y0, x1, y1, boost in roi_boxes:
                    rx0, ry0, rx1, ry1 = (x0 * w, y0 * h, x1 * w, y1 * h) if (x1 <= 1.01 and y1 <= 1.01) else (x0, y0, x1, y1)
                    if rx0 <= x < rx1 and ry0 <= y < ry1:
                        v *= float(boost)
            imp[y][x] = v
    return {
        "width": w,
        "height": h,
        "grad_dx": grad_dx,
        "grad_dy": grad_dy,
        "grad_mag": grad_mag,
        "hessian_norm": hess,
        "importance": imp,
        "is_numpy": False,
    }


# ---------------------------------------------------------------------------
# 2. 2-Manifold Topology Verification (Euler Characteristic chi = V - E + F)
# ---------------------------------------------------------------------------

def verify_manifold_topology(vertices: Sequence[Point], triangles: Sequence[Tri]) -> dict[str, Any]:
    """Verify strict combinatorial 2-manifold simplicial complex invariants."""
    issues: list[str] = []
    used_verts: set[int] = set()
    directed_edges: dict[tuple[int, int], int] = {}
    undirected_counts: dict[tuple[int, int], int] = {}
    min_ang = 180.0
    degenerate = 0

    for ti, (a, b, c) in enumerate(triangles):
        if a == b or b == c or c == a:
            degenerate += 1
            issues.append(f"triangle {ti} has duplicate vertex indices")
            continue
        pa, pb, pc = vertices[a], vertices[b], vertices[c]
        o = orient2d(pa, pb, pc)
        if o <= 1e-9:
            degenerate += 1
            issues.append(f"triangle {ti} is degenerate or inverted (orient2d={o:.4g})")
            continue
        ang = tri_min_angle_deg(pa, pb, pc)
        if ang < min_ang:
            min_ang = ang
        used_verts.update((a, b, c))
        for u, v in ((a, b), (b, c), (c, a)):
            if (u, v) in directed_edges:
                issues.append(f"duplicate directed half-edge ({u},{v}) at triangle {ti}")
            directed_edges[(u, v)] = ti
            ue = (u, v) if u < v else (v, u)
            undirected_counts[ue] = undirected_counts.get(ue, 0) + 1

    non_manifold_edges = [e for e, cnt in undirected_counts.items() if cnt > 2]
    if non_manifold_edges:
        issues.append(f"{len(non_manifold_edges)} non-manifold edges shared by >2 faces")

    boundary_edges = sum(1 for cnt in undirected_counts.values() if cnt == 1)
    interior_edges = sum(1 for cnt in undirected_counts.values() if cnt == 2)
    v_cnt = len(used_verts)
    e_cnt = len(undirected_counts)
    f_cnt = len(triangles)
    chi = v_cnt - e_cnt + f_cnt
    if f_cnt > 0 and chi != 1:
        issues.append(f"Euler characteristic chi={chi} != 1 (expected simply connected disk)")

    return {
        "valid": len(issues) == 0 and f_cnt > 0,
        "vertex_count": v_cnt,
        "edge_count": e_cnt,
        "face_count": f_cnt,
        "boundary_edges": boundary_edges,
        "interior_edges": interior_edges,
        "euler_characteristic": chi,
        "degenerate_triangles": degenerate,
        "min_angle_deg": round(min_ang if f_cnt > 0 else 0.0, 3),
        "issues": issues[:20],
    }


# ---------------------------------------------------------------------------
# 3. Dynamic Local-Cavity Bowyer-Watson Delaunay Triangulation
# ---------------------------------------------------------------------------

class _DynamicDelaunay:
    """Topology-locked incremental Bowyer-Watson Delaunay triangulation with O(1) local cavity updates."""

    def __init__(self, width: float, height: float) -> None:
        self.width = float(width)
        self.height = float(height)
        self.vertices: list[Point] = [
            (0.0, 0.0),
            (self.width, 0.0),
            (self.width, self.height),
            (0.0, self.height),
        ]
        self.pinned: set[int] = {0, 1, 2, 3}
        # Two initial positive-oriented triangles covering [0, W] x [0, H]
        # orient2d((0,0),(W,0),(W,H)) = W*H > 0
        self.tris: dict[int, Tri] = {
            0: (0, 1, 2),
            1: (0, 2, 3),
        }
        self._edge_to_tri: dict[tuple[int, int], int] = {}
        self._next_tid = 2
        for tid, t in self.tris.items():
            self._register_tri_edges(tid, t)

    def _register_tri_edges(self, tid: int, t: Tri) -> None:
        a, b, c = t
        self._edge_to_tri[(a, b)] = tid
        self._edge_to_tri[(b, c)] = tid
        self._edge_to_tri[(c, a)] = tid

    def _unregister_tri_edges(self, tid: int, t: Tri) -> None:
        a, b, c = t
        for e in ((a, b), (b, c), (c, a)):
            if self._edge_to_tri.get(e) == tid:
                del self._edge_to_tri[e]

    def _neighbor(self, u: int, v: int) -> int | None:
        return self._edge_to_tri.get((v, u))

    def locate_triangle(self, p: Point, start_tid: int | None = None) -> int | None:
        """Visibility walk from `start_tid` to the triangle containing `p`."""
        if not self.tris:
            return None
        tid = start_tid if (start_tid is not None and start_tid in self.tris) else next(iter(self.tris))
        visited: set[int] = set()
        for _ in range(min(len(self.tris) + 5, 2000)):
            if tid in visited or tid not in self.tris:
                break
            visited.add(tid)
            a, b, c = self.tris[tid]
            va, vb, vc = self.vertices[a], self.vertices[b], self.vertices[c]
            o0 = orient2d(va, vb, p)
            o1 = orient2d(vb, vc, p)
            o2 = orient2d(vc, va, p)
            if o0 >= -1e-9 and o1 >= -1e-9 and o2 >= -1e-9:
                return tid
            # Walk across the most negative edge
            best_o = 0.0
            next_tid = None
            for o_val, u, v in ((o0, a, b), (o1, b, c), (o2, c, a)):
                if o_val < best_o:
                    nb = self._neighbor(u, v)
                    if nb is not None:
                        best_o = o_val
                        next_tid = nb
            if next_tid is None:
                break
            tid = next_tid
        # Guaranteed linear fallback
        for cid, (a, b, c) in self.tris.items():
            va, vb, vc = self.vertices[a], self.vertices[b], self.vertices[c]
            if orient2d(va, vb, p) >= -1e-9 and orient2d(vb, vc, p) >= -1e-9 and orient2d(vc, va, p) >= -1e-9:
                return cid
        return None

    def insert_point(self, p: Point, *, hint_tid: int | None = None, pin: bool = False) -> tuple[int | None, list[int], list[int]]:
        """Insert a point strictly inside domain; returns `(vid, removed_tids, added_tids)`."""
        px = max(0.0, min(self.width, float(p[0])))
        py = max(0.0, min(self.height, float(p[1])))
        pt = (px, py)

        seed = self.locate_triangle(pt, start_tid=hint_tid)
        if seed is None:
            return None, [], []

        a, b, c = self.tris[seed]
        va, vb, vc = self.vertices[a], self.vertices[b], self.vertices[c]
        # Skip duplicate vertices
        for v_pt in (va, vb, vc):
            if math.hypot(pt[0] - v_pt[0], pt[1] - v_pt[1]) < 1e-4:
                return None, [], []

        # If point lies nearly on an interior/boundary edge, handle cleanly
        on_boundary_edge = None
        for u, v in ((a, b), (b, c), (c, a)):
            pu, pv = self.vertices[u], self.vertices[v]
            elen = math.hypot(pv[0] - pu[0], pv[1] - pu[1])
            if elen <= 1e-9:
                continue
            dist_edge = abs(orient2d(pu, pv, pt)) / elen
            if dist_edge < 1e-4:
                if self._neighbor(u, v) is None:
                    on_boundary_edge = (u, v)
                else:
                    # Nudge infinitesimally toward triangle centroid so cavity is strictly interior
                    cx = (va[0] + vb[0] + vc[0]) / 3.0
                    cy = (va[1] + vb[1] + vc[1]) / 3.0
                    pt = (pt[0] + 1e-3 * (cx - pt[0]), pt[1] + 1e-3 * (cy - pt[1]))
                break

        # BFS Bowyer-Watson Delaunay cavity around `seed`
        cavity: set[int] = {seed}
        queue = [seed]
        while queue:
            cur = queue.pop()
            ca, cb, cc = self.tris[cur]
            for u, v in ((ca, cb), (cb, cc), (cc, ca)):
                nb = self._neighbor(u, v)
                if nb is None or nb in cavity:
                    continue
                na, nbv, nc = self.tris[nb]
                if incircle(self.vertices[na], self.vertices[nbv], self.vertices[nc], pt) > 1e-9:
                    cavity.add(nb)
                    queue.append(nb)

        # Star-shapedness safety trim: ensure every cavity boundary edge sees `pt` with positive area
        while True:
            bad_edge_tri: int | None = None
            for tid in cavity:
                ca, cb, cc = self.tris[tid]
                for u, v in ((ca, cb), (cb, cc), (cc, ca)):
                    nb = self._neighbor(u, v)
                    if nb is not None and nb in cavity:
                        continue
                    if on_boundary_edge is not None and (u, v) == on_boundary_edge:
                        continue
                    if orient2d(self.vertices[u], self.vertices[v], pt) <= 1e-7:
                        if tid != seed:
                            bad_edge_tri = tid
                            break
                if bad_edge_tri is not None:
                    break
            if bad_edge_tri is None:
                break
            cavity.remove(bad_edge_tri)

        # Collect ordered boundary edges of cavity
        boundary: list[tuple[int, int]] = []
        for tid in cavity:
            ca, cb, cc = self.tris[tid]
            for u, v in ((ca, cb), (cb, cc), (cc, ca)):
                nb = self._neighbor(u, v)
                if nb is not None and nb in cavity:
                    continue
                if on_boundary_edge is not None and (u, v) == on_boundary_edge:
                    continue
                if orient2d(self.vertices[u], self.vertices[v], pt) <= 1e-9:
                    return None, [], []
                boundary.append((u, v))

        if len(boundary) < (2 if on_boundary_edge is not None else 3):
            return None, [], []

        vid = len(self.vertices)
        self.vertices.append(pt)
        if pin or on_boundary_edge is not None or px <= 1e-6 or px >= self.width - 1e-6 or py <= 1e-6 or py >= self.height - 1e-6:
            self.pinned.add(vid)

        removed = sorted(cavity)
        for tid in removed:
            self._unregister_tri_edges(tid, self.tris[tid])
            del self.tris[tid]

        added: list[int] = []
        for u, v in boundary:
            ntid = self._next_tid
            self._next_tid += 1
            t = (u, v, vid)
            self.tris[ntid] = t
            self._register_tri_edges(ntid, t)
            added.append(ntid)
        return vid, removed, added


def triangulate_delaunay(points: Sequence[Point], width: float, height: float) -> tuple[list[Point], list[Tri], set[int]]:
    """Construct a manifold Bowyer-Watson Delaunay triangulation tiling `[0, width] x [0, height]`."""
    dt = _DynamicDelaunay(width, height)
    for pt in points:
        dt.insert_point(pt)
    return dt.vertices, [dt.tris[k] for k in sorted(dt.tris)], dt.pinned


# ---------------------------------------------------------------------------
# 4. Exact Affine Color Plane & PowerPoint `<a:gradFill>` Facet Shader
# ---------------------------------------------------------------------------

def _eval_triangle_affine(
    v0: Point,
    v1: Point,
    v2: Point,
    arr: Any,
    w: int,
    h: int,
    is_np: bool,
    imp: Any = None,
    *,
    flat_threshold: float = 7.0,
) -> dict[str, Any]:
    """Fit weighted least-squares affine RGB plane inside triangle & derive exact OOXML gradFill.

    Returns dict with `mean_rgb`, `is_gradient`, `grad_angle_deg`, `grad_stops`,
    `sse`, `weighted_sse`, `mse`, `area`, `worst_point`, `pixel_count`.
    """
    area = tri_area(v0, v1, v2)
    x_min = max(0, int(math.floor(min(v0[0], v1[0], v2[0]))))
    x_max = min(w - 1, int(math.ceil(max(v0[0], v1[0], v2[0]))))
    y_min = max(0, int(math.floor(min(v0[1], v1[1], v2[1]))))
    y_max = min(h - 1, int(math.ceil(max(v0[1], v1[1], v2[1]))))

    cx = (v0[0] + v1[0] + v2[0]) / 3.0
    cy = (v0[1] + v1[1] + v2[1]) / 3.0

    # Sample interior pixels (fast NumPy vectorized path when available)
    xs_f: Any = None
    ys_f: Any = None
    rgbs_f: Any = None
    wts_f: Any = None
    n_pix = 0

    if is_np and x_max >= x_min and y_max >= y_min:
        # Subsample giant early triangles cleanly (> 8000 bbox pixels) for O(1) speed
        bw = x_max - x_min + 1
        bh = y_max - y_min + 1
        stride = 1
        if bw * bh > 6400:
            stride = max(2, int(math.sqrt((bw * bh) / 3600.0)))
        gx = _np.arange(x_min, x_max + 1, stride, dtype=_np.float32) + 0.5
        gy = _np.arange(y_min, y_max + 1, stride, dtype=_np.float32) + 0.5
        xx, yy = _np.meshgrid(gx, gy)
        e0 = (v1[0] - v0[0]) * (yy - v0[1]) - (v1[1] - v0[1]) * (xx - v0[0])
        e1 = (v2[0] - v1[0]) * (yy - v1[1]) - (v2[1] - v1[1]) * (xx - v1[0])
        e2 = (v0[0] - v2[0]) * (yy - v2[1]) - (v0[1] - v2[1]) * (xx - v2[0])
        mask = (e0 >= -1e-4) & (e1 >= -1e-4) & (e2 >= -1e-4)
        n_pix = int(_np.count_nonzero(mask))
        if n_pix >= 3:
            xs_f = xx[mask]
            ys_f = yy[mask]
            ix = _np.clip((xs_f - 0.5).astype(_np.int32), 0, w - 1)
            iy = _np.clip((ys_f - 0.5).astype(_np.int32), 0, h - 1)
            rgbs_f = arr[iy, ix]  # (N, 3)
            if imp is not None:
                wts_f = imp[iy, ix]
            else:
                wts_f = _np.ones(n_pix, dtype=_np.float32)
            area_scale = float(stride * stride)
        else:
            area_scale = 1.0
    else:
        area_scale = 1.0

    # Fallback / micro-triangle sampling (barycentric 7-point quadrature)
    if n_pix < 3:
        sample_pts = [
            v0,
            v1,
            v2,
            (cx, cy),
            ((v0[0] + v1[0]) * 0.5, (v0[1] + v1[1]) * 0.5),
            ((v1[0] + v2[0]) * 0.5, (v1[1] + v2[1]) * 0.5),
            ((v2[0] + v0[0]) * 0.5, (v2[1] + v0[1]) * 0.5),
        ]
        s_rgb = [_sample_rgb_bilinear(arr, w, h, is_np, px, py) for px, py in sample_pts]
        mr = sum(c[0] for c in s_rgb) / len(s_rgb)
        mg = sum(c[1] for c in s_rgb) / len(s_rgb)
        mb = sum(c[2] for c in s_rgb) / len(s_rgb)
        if is_np:
            xs_f = _np.asarray([p[0] for p in sample_pts], dtype=_np.float32)
            ys_f = _np.asarray([p[1] for p in sample_pts], dtype=_np.float32)
            rgbs_f = _np.asarray(s_rgb, dtype=_np.float32)
            wts_f = _np.ones(len(sample_pts), dtype=_np.float32)
            n_pix = len(sample_pts)
        else:
            # Pure-Python pixel gather for non-numpy mode
            pts_list: list[tuple[float, float, float, float, float, float]] = []
            for py in range(y_min, y_max + 1):
                fy = py + 0.5
                for px in range(x_min, x_max + 1):
                    fx = px + 0.5
                    if (
                        orient2d(v0, v1, (fx, fy)) >= -1e-4
                        and orient2d(v1, v2, (fx, fy)) >= -1e-4
                        and orient2d(v2, v0, (fx, fy)) >= -1e-4
                    ):
                        c = arr[py][px]
                        wt = imp[py][px] if imp is not None else 1.0
                        pts_list.append((fx, fy, float(c[0]), float(c[1]), float(c[2]), float(wt)))
            if len(pts_list) < 3:
                pts_list = [(p[0], p[1], c[0], c[1], c[2], 1.0) for p, c in zip(sample_pts, s_rgb)]
            return _fit_plane_pure_python(v0, v1, v2, pts_list, area, flat_threshold)

    # Fast NumPy exact least-squares linear plane fit: C(x, y) ≈ C_mean + g_x*(x - mx) + g_y*(y - my)
    mx = float(_np.mean(xs_f))
    my = float(_np.mean(ys_f))
    dx = xs_f - mx
    dy = ys_f - my
    mean_rgb = _np.mean(rgbs_f, axis=0)  # (3,)
    dc = rgbs_f - mean_rgb  # (N, 3)

    sxx = float(_np.dot(dx, dx))
    syy = float(_np.dot(dy, dy))
    sxy = float(_np.dot(dx, dy))
    det = sxx * syy - sxy * sxy
    if det > 1e-6:
        inv_det = 1.0 / det
        rx = _np.dot(dx, dc)  # (3,)
        ry = _np.dot(dy, dc)  # (3,)
        gx = (syy * rx - sxy * ry) * inv_det  # (3,)
        gy = (-sxy * rx + sxx * ry) * inv_det  # (3,)
    else:
        gx = _np.zeros(3, dtype=_np.float32)
        gy = _np.zeros(3, dtype=_np.float32)

    # Dominant 1D gradient direction u = (ux, uy) from 2x2 structure matrix M = J^T J
    mxx = float(_np.dot(gx, gx))
    myy = float(_np.dot(gy, gy))
    mxy = float(_np.dot(gx, gy))
    theta = 0.5 * math.atan2(2.0 * mxy, mxx - myy)
    ux, uy = math.cos(theta), math.sin(theta)

    # Project pixels onto 1D gradient direction u so PowerPoint's 1D linear gradFill error is EXACT!
    s_pix = dx * ux + dy * uy
    s_var = float(_np.dot(s_pix, s_pix))
    if s_var > 1e-6:
        slope_rgb = _np.dot(s_pix, dc) / s_var  # (3,)
    else:
        slope_rgb = _np.zeros(3, dtype=_np.float32)

    # Orient u so luminance increases (or dominant channel moves positively)
    if float(slope_rgb[0] * 0.299 + slope_rgb[1] * 0.587 + slope_rgb[2] * 0.114) < 0.0:
        ux, uy = -ux, -uy
        s_pix = -s_pix
        slope_rgb = -slope_rgb

    # Exact 1D linear gradFill prediction & residual error per pixel
    pred = mean_rgb[None, :] + s_pix[:, None] * slope_rgb[None, :]
    _np.clip(pred, 0.0, 255.0, out=pred)
    err_sq = _np.sum((rgbs_f - pred) ** 2, axis=1)  # per-pixel RGB squared error
    sse = float(_np.sum(err_sq)) * area_scale
    weighted_sse = float(_np.sum(err_sq * wts_f)) * area_scale
    mse = float(_np.mean(err_sq))

    # Argmax-error interior pixel (nudged strictly inside triangle for safe greedy insertion)
    worst_idx = int(_np.argmax(err_sq * wts_f))
    wx, wy = float(xs_f[worst_idx]), float(ys_f[worst_idx])
    wx = wx + 0.06 * (cx - wx)
    wy = wy + 0.06 * (cy - wy)

    return _pack_facet_gradfill(
        v0,
        v1,
        v2,
        mx,
        my,
        (float(mean_rgb[0]), float(mean_rgb[1]), float(mean_rgb[2])),
        (ux, uy),
        (float(slope_rgb[0]), float(slope_rgb[1]), float(slope_rgb[2])),
        area=area,
        sse=sse,
        weighted_sse=weighted_sse,
        mse=mse,
        worst_point=(wx, wy),
        pixel_count=int(n_pix * area_scale),
        flat_threshold=flat_threshold,
    )


def _fit_plane_pure_python(
    v0: Point,
    v1: Point,
    v2: Point,
    pts: list[tuple[float, float, float, float, float, float]],
    area: float,
    flat_threshold: float,
) -> dict[str, Any]:
    n = len(pts)
    cx = (v0[0] + v1[0] + v2[0]) / 3.0
    cy = (v0[1] + v1[1] + v2[1]) / 3.0
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    mr = sum(p[2] for p in pts) / n
    mg = sum(p[3] for p in pts) / n
    mb = sum(p[4] for p in pts) / n

    sxx = syy = sxy = 0.0
    rx = [0.0, 0.0, 0.0]
    ry = [0.0, 0.0, 0.0]
    for x, y, r, g, b, _ in pts:
        dx, dy = x - mx, y - my
        sxx += dx * dx
        syy += dy * dy
        sxy += dx * dy
        dr, dg, db = r - mr, g - mg, b - mb
        rx[0] += dx * dr; rx[1] += dx * dg; rx[2] += dx * db
        ry[0] += dy * dr; ry[1] += dy * dg; ry[2] += dy * db

    det = sxx * syy - sxy * sxy
    if det > 1e-6:
        inv = 1.0 / det
        gx = [(syy * rx[c] - sxy * ry[c]) * inv for c in range(3)]
        gy = [(-sxy * rx[c] + sxx * ry[c]) * inv for c in range(3)]
    else:
        gx = [0.0, 0.0, 0.0]
        gy = [0.0, 0.0, 0.0]

    mxx = sum(v * v for v in gx)
    myy = sum(v * v for v in gy)
    mxy = sum(gx[c] * gy[c] for c in range(3))
    theta = 0.5 * math.atan2(2.0 * mxy, mxx - myy)
    ux, uy = math.cos(theta), math.sin(theta)

    s_var = 0.0
    num = [0.0, 0.0, 0.0]
    for x, y, r, g, b, _ in pts:
        sp = (x - mx) * ux + (y - my) * uy
        s_var += sp * sp
        num[0] += sp * (r - mr)
        num[1] += sp * (g - mg)
        num[2] += sp * (b - mb)
    slope = [num[c] / s_var if s_var > 1e-6 else 0.0 for c in range(3)]
    if slope[0] * 0.299 + slope[1] * 0.587 + slope[2] * 0.114 < 0.0:
        ux, uy = -ux, -uy
        slope = [-v for v in slope]

    sse = 0.0
    wsse = 0.0
    best_e = -1.0
    wx, wy = cx, cy
    for x, y, r, g, b, wt in pts:
        sp = (x - mx) * ux + (y - my) * uy
        pr = max(0.0, min(255.0, mr + sp * slope[0]))
        pg = max(0.0, min(255.0, mg + sp * slope[1]))
        pb = max(0.0, min(255.0, mb + sp * slope[2]))
        e = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        sse += e
        we = e * wt
        wsse += we
        if we > best_e:
            best_e = we
            wx, wy = x, y

    wx = wx + 0.06 * (cx - wx)
    wy = wy + 0.06 * (cy - wy)
    return _pack_facet_gradfill(
        v0,
        v1,
        v2,
        mx,
        my,
        (mr, mg, mb),
        (ux, uy),
        (slope[0], slope[1], slope[2]),
        area=area,
        sse=sse,
        weighted_sse=wsse,
        mse=sse / max(1, n),
        worst_point=(wx, wy),
        pixel_count=n,
        flat_threshold=flat_threshold,
    )


def _pack_facet_gradfill(
    v0: Point,
    v1: Point,
    v2: Point,
    mx: float,
    my: float,
    mean_rgb: tuple[float, float, float],
    u_dir: tuple[float, float],
    slope_rgb: tuple[float, float, float],
    *,
    area: float,
    sse: float,
    weighted_sse: float,
    mse: float,
    worst_point: Point,
    pixel_count: int,
    flat_threshold: float,
) -> dict[str, Any]:
    """Compute exact PowerPoint OOXML `<a:lin ang="..." scaled="0"/>` stops on the triangle bbox."""
    ux, uy = u_dir
    bx0 = min(v0[0], v1[0], v2[0])
    bx1 = max(v0[0], v1[0], v2[0])
    by0 = min(v0[1], v1[1], v2[1])
    by1 = max(v0[1], v1[1], v2[1])
    bbox_corners = ((bx0, by0), (bx1, by0), (bx0, by1), (bx1, by1))
    b_projs = [(c[0] - mx) * ux + (c[1] - my) * uy for c in bbox_corners]
    s_bmin = min(b_projs)
    s_bmax = max(b_projs)
    b_span = s_bmax - s_bmin

    v_projs = [(v[0] - mx) * ux + (v[1] - my) * uy for v in (v0, v1, v2)]
    s_vmin = min(v_projs)
    s_vmax = max(v_projs)
    v_span = s_vmax - s_vmin

    c_start = tuple(max(0.0, min(255.0, mean_rgb[i] + s_vmin * slope_rgb[i])) for i in range(3))
    c_end = tuple(max(0.0, min(255.0, mean_rgb[i] + s_vmax * slope_rgb[i])) for i in range(3))
    color_delta = math.sqrt(sum((c_end[i] - c_start[i]) ** 2 for i in range(3)))

    is_gradient = color_delta >= flat_threshold and b_span > 1e-4 and v_span > 1e-4
    angle_deg = math.degrees(math.atan2(uy, ux)) % 360.0
    if is_gradient:
        # Place stops directly at the triangle's true min/max projection inside its bbox
        # so clamping outside the triangle never distorts the interior linear slope!
        pos0 = max(0, min(100000, int(round(100000.0 * (s_vmin - s_bmin) / b_span))))
        pos1 = max(0, min(100000, int(round(100000.0 * (s_vmax - s_bmin) / b_span))))
        if pos1 <= pos0:
            is_gradient = False
            grad_stops = [(0, _rgb_to_hex(mean_rgb)), (100000, _rgb_to_hex(mean_rgb))]
        else:
            grad_stops = [(pos0, _rgb_to_hex(c_start)), (pos1, _rgb_to_hex(c_end))]
    else:
        grad_stops = [(0, _rgb_to_hex(mean_rgb)), (100000, _rgb_to_hex(mean_rgb))]

    return {
        "mean_rgb": (round(mean_rgb[0], 2), round(mean_rgb[1], 2), round(mean_rgb[2], 2)),
        "mean_hex": _rgb_to_hex(mean_rgb),
        "is_gradient": is_gradient,
        "grad_angle_deg": round(angle_deg, 3),
        "grad_angle_ooxml": int(round(angle_deg * 60000.0)) % 21600000,
        "grad_stops": grad_stops,
        "area": round(area, 3),
        "sse": sse,
        "weighted_sse": weighted_sse,
        "mse": mse,
        "worst_point": worst_point,
        "pixel_count": pixel_count,
    }


def fit_facet_gradfill(
    v0: Point,
    v1: Point,
    v2: Point,
    rgb_grid: Any,
    *,
    flat_threshold: float = 7.0,
) -> dict[str, Any]:
    """Public wrapper to fit exact OOXML `<a:gradFill>` parameters for a single triangle."""
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    if orient2d(v0, v1, v2) < 0:
        v1, v2 = v2, v1
    return _eval_triangle_affine(v0, v1, v2, arr, w, h, is_np, flat_threshold=flat_threshold)


# ---------------------------------------------------------------------------
# 5. Garland-Heckbert Greedy Error-Driven Adaptive Triangulation
# ---------------------------------------------------------------------------

def refine_mesh_greedy_error(
    rgb_grid: Any,
    *,
    target_facets: int = 2000,
    initial_grid: tuple[int, int] = (12, 7),
    roi_boxes: Sequence[tuple[float, float, float, float, float]] | None = None,
    min_tri_area: float = 5.0,
    flat_threshold: float = 7.0,
) -> tuple[list[Point], list[Tri], set[int], dict[str, Any]]:
    """Curvature & error-driven adaptive triangulation via Garland-Heckbert Greedy Insertion.

    Repeatedly inserts the highest-weighted-error interior pixel of the worst triangle
    into a topology-locked Bowyer-Watson Delaunay mesh, allocating dense micro-facets
    automatically to faces, eyes, specular highlights, and sharp ink creases.
    """
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    fields = compute_differential_fields(arr, roi_boxes=roi_boxes)
    imp = fields["importance"]

    dt = _DynamicDelaunay(w, h)
    # Seed perimeter + light regular grid so early triangulation is balanced
    nx, ny = max(2, int(initial_grid[0])), max(2, int(initial_grid[1]))
    for ix in range(1, nx):
        x = w * ix / nx
        dt.insert_point((x, 0.0), pin=True)
        dt.insert_point((x, float(h)), pin=True)
    for iy in range(1, ny):
        y = h * iy / ny
        dt.insert_point((0.0, y), pin=True)
        dt.insert_point((float(w), y), pin=True)
    for iy in range(1, ny):
        y = h * iy / ny
        for ix in range(1, nx):
            x = w * ix / nx
            dt.insert_point((x, y))

    # Max-heap of (-priority, tid) + live facet cache
    cache: dict[int, dict[str, Any]] = {}
    heap: list[tuple[float, int]] = []

    def _score_and_push(tid: int) -> None:
        a, b, c = dt.tris[tid]
        info = _eval_triangle_affine(
            dt.vertices[a], dt.vertices[b], dt.vertices[c], arr, w, h, is_np, imp, flat_threshold=flat_threshold
        )
        cache[tid] = info
        if info["area"] >= min_tri_area and info["weighted_sse"] > 1.0:
            heapq.heappush(heap, (-info["weighted_sse"], tid))

    for tid in list(dt.tris.keys()):
        _score_and_push(tid)

    stalled = 0
    max_iters = max(target_facets * 2, 100)
    for _ in range(max_iters):
        if len(dt.tris) >= target_facets or not heap:
            break
        neg_err, tid = heapq.heappop(heap)
        if tid not in dt.tris:
            continue
        info = cache.get(tid)
        if info is None:
            continue
        if info["area"] < min_tri_area:
            continue
        wp = info["worst_point"]
        vid, removed, added = dt.insert_point(wp, hint_tid=tid)
        if vid is None:
            # Try exact centroid fallback once if argmax fell too close to a vertex
            a, b, c = dt.tris[tid]
            va, vb, vc = dt.vertices[a], dt.vertices[b], dt.vertices[c]
            cent = ((va[0] + vb[0] + vc[0]) / 3.0, (va[1] + vb[1] + vc[1]) / 3.0)
            vid, removed, added = dt.insert_point(cent, hint_tid=tid)
        if vid is None:
            stalled += 1
            if stalled > 64:
                break
            continue
        stalled = 0
        for rtid in removed:
            cache.pop(rtid, None)
        for atid in added:
            _score_and_push(atid)

    ordered_tids = sorted(dt.tris.keys())
    triangles = [dt.tris[k] for k in ordered_tids]
    return dt.vertices, triangles, dt.pinned, fields


# ---------------------------------------------------------------------------
# 6. Dyn-Levin-Rippa (1990) Data-Dependent Triangulation (DDT) Edge Flipping
# ---------------------------------------------------------------------------

def flip_edges_ddt(
    vertices: Sequence[Point],
    triangles: Sequence[Tri],
    rgb_grid: Any,
    *,
    max_passes: int = 2,
    min_angle_deg: float = 8.0,
    min_rel_gain: float = 0.03,
    flat_threshold: float = 7.0,
) -> tuple[list[Tri], int]:
    """Flip interior diagonals of convex quads whenever linear-gradient SSE drops.

    Snaps triangle edges cleanly onto curved ink boundaries, eyelashes, and specular creases.
    Strictly preserves 2-manifold topology and `chi = 1`.
    """
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    tris = list(triangles)
    edge_map: dict[tuple[int, int], int] = {}
    for ti, (a, b, c) in enumerate(tris):
        edge_map[(a, b)] = ti
        edge_map[(b, c)] = ti
        edge_map[(c, a)] = ti

    sse_cache: dict[int, float] = {}

    def _tri_sse(ti: int) -> float:
        if ti not in sse_cache:
            a, b, c = tris[ti]
            sse_cache[ti] = _eval_triangle_affine(
                vertices[a], vertices[b], vertices[c], arr, w, h, is_np, flat_threshold=flat_threshold
            )["sse"]
        return sse_cache[ti]

    total_flips = 0
    for _ in range(max(0, max_passes)):
        pass_flips = 0
        seen_edges: set[tuple[int, int]] = set()
        for t1 in range(len(tris)):
            tri1 = tris[t1]
            for idx in range(3):
                u = tri1[idx]
                v = tri1[(idx + 1) % 3]
                c_opp = tri1[(idx + 2) % 3]
                ue = (u, v) if u < v else (v, u)
                if ue in seen_edges:
                    continue
                seen_edges.add(ue)
                t2 = edge_map.get((v, u))
                if t2 is None or t2 == t1:
                    continue
                # Find opposite vertex d in t2
                tri2 = tris[t2]
                d_opp = None
                for k in range(3):
                    if tri2[k] == v and tri2[(k + 1) % 3] == u:
                        d_opp = tri2[(k + 2) % 3]
                        break
                if d_opp is None or d_opp == c_opp:
                    continue
                # Prevent duplicate edge (c_opp, d_opp) already existing in mesh!
                if (c_opp, d_opp) in edge_map or (d_opp, c_opp) in edge_map:
                    continue

                pu, pv, pc, pd = vertices[u], vertices[v], vertices[c_opp], vertices[d_opp]
                # Strict convexity check: both new triangles (u, d_opp, c_opp) and (v, c_opp, d_opp) > 0
                if orient2d(pu, pd, pc) <= 1e-6 or orient2d(pv, pc, pd) <= 1e-6:
                    continue
                if (
                    tri_min_angle_deg(pu, pd, pc) < min_angle_deg
                    or tri_min_angle_deg(pv, pc, pd) < min_angle_deg
                ):
                    continue

                old_sse = _tri_sse(t1) + _tri_sse(t2)
                if old_sse <= 1e-3:
                    continue
                new1 = _eval_triangle_affine(pu, pd, pc, arr, w, h, is_np, flat_threshold=flat_threshold)["sse"]
                new2 = _eval_triangle_affine(pv, pc, pd, arr, w, h, is_np, flat_threshold=flat_threshold)["sse"]
                if new1 + new2 < old_sse * (1.0 - min_rel_gain):
                    # Commit topological flip cleanly
                    for e in ((tri1[0], tri1[1]), (tri1[1], tri1[2]), (tri1[2], tri1[0])):
                        if edge_map.get(e) == t1:
                            del edge_map[e]
                    for e in ((tri2[0], tri2[1]), (tri2[1], tri2[2]), (tri2[2], tri2[0])):
                        if edge_map.get(e) == t2:
                            del edge_map[e]
                    nt1 = (u, d_opp, c_opp)
                    nt2 = (v, c_opp, d_opp)
                    tris[t1] = nt1
                    tris[t2] = nt2
                    for ti_n, tn in ((t1, nt1), (t2, nt2)):
                        edge_map[(tn[0], tn[1])] = ti_n
                        edge_map[(tn[1], tn[2])] = ti_n
                        edge_map[(tn[2], tn[0])] = ti_n
                    sse_cache[t1] = new1
                    sse_cache[t2] = new2
                    pass_flips += 1
                    total_flips += 1
                    break  # Refresh tri1 after modification
        if pass_flips == 0:
            break
    return tris, total_flips


# ---------------------------------------------------------------------------
# 7. Feature-Preserving Tangential Laplacian Smoothing
# ---------------------------------------------------------------------------

def smooth_mesh_tangential(
    vertices: Sequence[Point],
    triangles: Sequence[Tri],
    fields: dict[str, Any],
    *,
    pinned: set[int] | None = None,
    iters: int = 2,
    step: float = 0.22,
) -> list[Point]:
    """Anisotropic tangential smoothing: improves triangle angles without blurring sharp edges."""
    verts = list(vertices)
    pin = set(pinned or ())
    w = int(fields["width"])
    h = int(fields["height"])
    gmag = fields["grad_mag"]
    gdx = fields["grad_dx"]
    gdy = fields["grad_dy"]
    is_np = bool(fields.get("is_numpy", False))

    # Build 1-ring vertex adjacency + incident triangles
    nbrs: dict[int, set[int]] = {i: set() for i in range(len(verts))}
    inc_tris: dict[int, list[int]] = {i: [] for i in range(len(verts))}
    for ti, (a, b, c) in enumerate(triangles):
        nbrs[a].update((b, c))
        nbrs[b].update((a, c))
        nbrs[c].update((a, b))
        inc_tris[a].append(ti)
        inc_tris[b].append(ti)
        inc_tris[c].append(ti)

    # Compute high-gradient scale for crease locking
    if is_np:
        g_ref = float(_np.percentile(gmag, 85)) + 1e-5
    else:
        flat_g = [v for row in gmag for v in row]
        g_ref = (max(flat_g) * 0.4 if flat_g else 1.0) + 1e-5

    for _ in range(max(0, iters)):
        for vi in range(len(verts)):
            if vi in pin or not nbrs[vi]:
                continue
            vx, vy = verts[vi]
            if vx <= 1e-5 or vx >= w - 1e-5 or vy <= 1e-5 or vy >= h - 1e-5:
                continue
            ns = nbrs[vi]
            cx = sum(verts[j][0] for j in ns) / len(ns)
            cy = sum(verts[j][1] for j in ns) / len(ns)
            sx = (cx - vx) * step
            sy = (cy - vy) * step

            # Sample local image gradient normal; suppress motion perpendicular to ink creases!
            ix = max(0, min(w - 1, int(round(vx))))
            iy = max(0, min(h - 1, int(round(vy))))
            gm = float(gmag[iy, ix] if is_np else gmag[iy][ix])
            if gm > 1e-4:
                nx_ = float(gdx[iy, ix] if is_np else gdx[iy][ix])
                ny_ = float(gdy[iy, ix] if is_np else gdy[iy][ix])
                nlen = math.hypot(nx_, ny_)
                if nlen > 1e-6:
                    nx_ /= nlen
                    ny_ /= nlen
                    lock = min(1.0, gm / g_ref)
                    dot_n = sx * nx_ + sy * ny_
                    sx -= lock * dot_n * nx_
                    sy -= lock * dot_n * ny_

            cand = (max(0.0, min(float(w), vx + sx)), max(0.0, min(float(h), vy + sy)))
            # Strict fold-free check across all incident triangles
            ok = True
            for ti in inc_tris[vi]:
                a, b, c = triangles[ti]
                pa = cand if a == vi else verts[a]
                pb = cand if b == vi else verts[b]
                pc = cand if c == vi else verts[c]
                if orient2d(pa, pb, pc) <= 1e-5:
                    ok = False
                    break
            if ok:
                verts[vi] = cand
    return verts


# ---------------------------------------------------------------------------
# 8. Garland-Heckbert (1997) 5D Space-Color QEM Edge-Collapse Simplification
# ---------------------------------------------------------------------------

def _mat_add(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    n = len(a)
    return [[a[i][j] + b[i][j] for j in range(n)] for i in range(n)]


def _quad_eval(q: list[list[float]], vec: Sequence[float]) -> float:
    total = 0.0
    n = len(vec)
    for i in range(n):
        row = q[i]
        vi = vec[i]
        for j in range(n):
            total += vi * row[j] * vec[j]
    return max(0.0, total)


def simplify_mesh_qem(
    vertices: Sequence[Point],
    triangles: Sequence[Tri],
    rgb_grid: Any,
    *,
    target_facets: int,
    pinned: set[int] | None = None,
    color_weight: float = 0.65,
) -> tuple[list[Point], list[Tri], set[int], int]:
    """Garland-Heckbert 5D Space-Color QEM edge-collapse simplification with link condition.

    Collapses redundant interior edges in flat/linear regions while locking canvas boundary
    vertices and preserving strict 2-manifold topology (`chi = V - E + F = 1`).
    """
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    verts = list(vertices)
    pin = set(pinned or ())
    tris: dict[int, Tri] = {i: t for i, t in enumerate(triangles)}
    if len(tris) <= max(2, target_facets):
        return verts, list(triangles), pin, 0

    # Mark all boundary vertices as pinned so outer rectangle never shrinks
    edge_cnt: dict[tuple[int, int], int] = {}
    for a, b, c in tris.values():
        for u, v in ((a, b), (b, c), (c, a)):
            ue = (u, v) if u < v else (v, u)
            edge_cnt[ue] = edge_cnt.get(ue, 0) + 1
    for (u, v), cnt in edge_cnt.items():
        if cnt == 1:
            pin.add(u)
            pin.add(v)

    # Normalized 5D feature vectors p_v = (x/W, y/H, w_c*R/255, w_c*G/255, w_c*B/255, 1.0)
    inv_w = 1.0 / max(1.0, float(w))
    inv_h = 1.0 / max(1.0, float(h))
    cw = float(color_weight) / 255.0

    def _feat5(pt: Point) -> list[float]:
        r, g, b = _sample_rgb_bilinear(arr, w, h, is_np, pt[0], pt[1])
        return [pt[0] * inv_w, pt[1] * inv_h, r * cw, g * cw, b * cw, 1.0]

    v_feat = [_feat5(pt) for pt in verts]

    # Per-vertex 6x6 quadric matrix Q_v summed over incident triangles' 5D affine subspaces
    Q: list[list[list[float]]] = [[[0.0] * 6 for _ in range(6)] for _ in range(len(verts))]
    v_tris: dict[int, set[int]] = {i: set() for i in range(len(verts))}

    def _accumulate_tri_quadric(ti: int, tri: Tri) -> None:
        a, b, c = tri
        pa, pb, pc = v_feat[a], v_feat[b], v_feat[c]
        # Two tangent basis vectors in R^5: e1 = pb - pa, e2 = pc - pa -> Gram-Schmidt orthonormal
        e1 = [pb[k] - pa[k] for k in range(5)]
        n1 = math.sqrt(sum(v * v for v in e1))
        if n1 <= 1e-12:
            return
        u1 = [v / n1 for v in e1]
        e2 = [pc[k] - pa[k] for k in range(5)]
        dot12 = sum(e2[k] * u1[k] for k in range(5))
        e2o = [e2[k] - dot12 * u1[k] for k in range(5)]
        n2 = math.sqrt(sum(v * v for v in e2o))
        if n2 <= 1e-12:
            return
        u2 = [v / n2 for v in e2o]
        # Fundamental 5D distance-to-plane quadric:
        # d^2(p) = ||(p - pa) - ((p-pa)·u1)u1 - ((p-pa)·u2)u2||^2
        # A = I - u1 u1^T - u2 u2^T, b = -A pa, c_val = pa^T A pa
        area_w = max(1e-6, tri_area(verts[a], verts[b], verts[c]) * inv_w * inv_h)
        A = [[(1.0 if i == j else 0.0) - u1[i] * u1[j] - u2[i] * u2[j] for j in range(5)] for i in range(5)]
        b_vec = [-sum(A[i][j] * pa[j] for j in range(5)) for i in range(5)]
        c_val = sum(pa[i] * (-b_vec[i]) for i in range(5))
        for vid in tri:
            qv = Q[vid]
            for i in range(5):
                for j in range(5):
                    qv[i][j] += area_w * A[i][j]
                qv[i][5] += area_w * b_vec[i]
                qv[5][i] += area_w * b_vec[i]
            qv[5][5] += area_w * c_val

    for ti, tri in tris.items():
        _accumulate_tri_quadric(ti, tri)
        for vid in tri:
            v_tris[vid].add(ti)

    def _edge_cost(u: int, v: int) -> tuple[float, Point]:
        qsum = _mat_add(Q[u], Q[v])
        cands: list[Point] = []
        if u in pin and v not in pin:
            cands = [verts[u]]
        elif v in pin and u not in pin:
            cands = [verts[v]]
        elif u in pin and v in pin:
            return float("inf"), verts[u]
        else:
            mid = (0.5 * (verts[u][0] + verts[v][0]), 0.5 * (verts[u][1] + verts[v][1]))
            cands = [mid, verts[u], verts[v]]
        best_cost = float("inf")
        best_pt = cands[0]
        for pt in cands:
            cost = _quad_eval(qsum, _feat5(pt))
            if cost < best_cost:
                best_cost = cost
                best_pt = pt
        return best_cost, best_pt

    heap: list[tuple[float, int, int, int]] = []
    ver_stamp = [0] * len(verts)
    alive_v = [True] * len(verts)

    def _push_edge(u: int, v: int) -> None:
        if u == v or not alive_v[u] or not alive_v[v]:
            return
        if u in pin and v in pin:
            return
        cost, _ = _edge_cost(u, v)
        if math.isfinite(cost):
            a, b = (u, v) if u < v else (v, u)
            heapq.heappush(heap, (cost, a, b, ver_stamp[a] + ver_stamp[b]))

    pushed: set[tuple[int, int]] = set()
    for a, b, c in tris.values():
        for u, v in ((a, b), (b, c), (c, a)):
            ue = (u, v) if u < v else (v, u)
            if ue not in pushed:
                pushed.add(ue)
                _push_edge(ue[0], ue[1])

    collapses = 0
    while len(tris) > target_facets and heap:
        _, u, v, stamp = heapq.heappop(heap)
        if not alive_v[u] or not alive_v[v] or (ver_stamp[u] + ver_stamp[v]) != stamp:
            continue
        if u in pin and v in pin:
            continue
        # Ensure (u, v) still shares exactly 2 interior triangles
        shared = v_tris[u] & v_tris[v]
        if len(shared) != 2:
            continue
        # Topology Link Condition: common neighbors of u and v must equal ONLY the 2 opposite vertices
        def _nbrs(vid: int) -> set[int]:
            out: set[int] = set()
            for ti in v_tris[vid]:
                for x in tris[ti]:
                    if x != vid:
                        out.add(x)
            return out

        common_nbrs = _nbrs(u) & _nbrs(v)
        opp_verts: set[int] = set()
        for ti in shared:
            for x in tris[ti]:
                if x != u and x != v:
                    opp_verts.add(x)
        if common_nbrs != opp_verts:
            continue

        _, target_pt = _edge_cost(u, v)
        keep, drop = (u, v) if (u in pin or v not in pin) else (v, u)

        # Verify zero triangle inversions after collapse
        affected = (v_tris[u] | v_tris[v]) - shared
        fold = False
        for ti in affected:
            a, b, c = tris[ti]
            pa = target_pt if a in (u, v) else verts[a]
            pb = target_pt if b in (u, v) else verts[b]
            pc = target_pt if c in (u, v) else verts[c]
            if orient2d(pa, pb, pc) <= 1e-5:
                fold = True
                break
        if fold:
            continue

        # Execute collapse: remove shared faces, retarget drop -> keep
        for ti in shared:
            for x in tris[ti]:
                v_tris[x].discard(ti)
            del tris[ti]
        verts[keep] = target_pt
        v_feat[keep] = _feat5(target_pt)
        Q[keep] = _mat_add(Q[keep], Q[drop])
        alive_v[drop] = False
        ver_stamp[keep] += 1

        for ti in list(v_tris[drop]):
            if ti not in tris:
                continue
            a, b, c = tris[ti]
            na = keep if a == drop else a
            nb = keep if b == drop else b
            nc = keep if c == drop else c
            tris[ti] = (na, nb, nc)
            v_tris[keep].add(ti)
        v_tris[drop].clear()
        collapses += 1

        # Re-push updated incident edges
        for nb in _nbrs(keep):
            _push_edge(keep, nb)

    # Compact vertex indices cleanly
    used = sorted({x for t in tris.values() for x in t})
    remap = {old: new for new, old in enumerate(used)}
    new_verts = [verts[old] for old in used]
    new_tris = [(remap[a], remap[b], remap[c]) for a, b, c in (tris[k] for k in sorted(tris))]
    new_pin = {remap[p] for p in pin if p in remap}
    return new_verts, new_tris, new_pin, collapses


# ---------------------------------------------------------------------------
# 9. End-to-End DDG Mesh Pipeline + Quantitative Fidelity Metrics
# ---------------------------------------------------------------------------

@dataclass
class DDGMeshResult:
    width: float
    height: float
    vertices: list[Point]
    triangles: list[Tri]
    pinned: set[int]
    facets: list[dict[str, Any]]
    topology: dict[str, Any]
    metrics: dict[str, Any] = field(default_factory=dict)


def build_ddg_mesh_from_rgb(
    rgb_grid: Any,
    *,
    target_facets: int = 2400,
    oversample_ratio: float = 1.0,
    initial_grid: tuple[int, int] = (14, 8),
    roi_boxes: Sequence[tuple[float, float, float, float, float]] | None = None,
    ddt_passes: int = 2,
    smooth_iters: int = 2,
    min_tri_area: float = 4.0,
    flat_threshold: float = 7.0,
) -> DDGMeshResult:
    """Full Wave 4 DDG pipeline: Greedy Error Insertion -> Optional QEM Collapse -> DDT Flips -> Tangential Smoothing -> Exact gradFill."""
    arr, w, h, is_np = _as_rgb_array(rgb_grid)
    refine_target = max(target_facets, int(round(target_facets * max(1.0, oversample_ratio))))

    verts, tris, pinned, fields = refine_mesh_greedy_error(
        arr,
        target_facets=refine_target,
        initial_grid=initial_grid,
        roi_boxes=roi_boxes,
        min_tri_area=min_tri_area,
        flat_threshold=flat_threshold,
    )

    qem_collapses = 0
    if len(tris) > target_facets:
        verts, tris, pinned, qem_collapses = simplify_mesh_qem(
            verts, tris, arr, target_facets=target_facets, pinned=pinned
        )

    ddt_flips = 0
    if ddt_passes > 0:
        tris, ddt_flips = flip_edges_ddt(
            verts, tris, arr, max_passes=ddt_passes, flat_threshold=flat_threshold
        )

    if smooth_iters > 0:
        verts = smooth_mesh_tangential(verts, tris, fields, pinned=pinned, iters=smooth_iters)

    facets: list[dict[str, Any]] = []
    total_sse = 0.0
    total_pix = 0
    grad_count = 0
    for ti, (a, b, c) in enumerate(tris):
        info = _eval_triangle_affine(
            verts[a], verts[b], verts[c], arr, w, h, is_np, flat_threshold=flat_threshold
        )
        info["tri_index"] = ti
        info["vertices"] = (a, b, c)
        facets.append(info)
        total_sse += info["sse"]
        total_pix += max(1, info["pixel_count"])
        if info["is_gradient"]:
            grad_count += 1

    # Assign semantic area-tier layers (for clean PowerPoint Selection Pane hierarchy)
    areas = sorted(f["area"] for f in facets)
    q1 = areas[int(len(areas) * 0.25)] if areas else 10.0
    q2 = areas[int(len(areas) * 0.60)] if areas else 50.0
    q3 = areas[int(len(areas) * 0.85)] if areas else 200.0
    for f in facets:
        ar = f["area"]
        if ar >= q3:
            f["layer"] = "DDG_01_Coarse_Backdrop"
        elif ar >= q2:
            f["layer"] = "DDG_02_Mid_Shading"
        elif ar >= q1:
            f["layer"] = "DDG_03_Fine_Contours"
        else:
            f["layer"] = "DDG_04_Micro_Details"

    topo = verify_manifold_topology(verts, tris)
    mse_ch = total_sse / max(1.0, float(total_pix) * 3.0)
    psnr = 99.0 if mse_ch <= 1e-6 else 10.0 * math.log10((255.0 * 255.0) / mse_ch)
    metrics = {
        "facet_count": len(facets),
        "vertex_count": len(verts),
        "gradient_facets": grad_count,
        "solid_facets": len(facets) - grad_count,
        "gradient_ratio": round(grad_count / max(1, len(facets)), 4),
        "qem_collapses": qem_collapses,
        "ddt_flips": ddt_flips,
        "estimated_psnr_db": round(psnr, 2),
        "estimated_rmse_rgb": round(math.sqrt(mse_ch), 2),
        "euler_characteristic": topo["euler_characteristic"],
        "min_angle_deg": topo["min_angle_deg"],
    }
    return DDGMeshResult(
        width=float(w),
        height=float(h),
        vertices=verts,
        triangles=tris,
        pinned=pinned,
        facets=facets,
        topology=topo,
        metrics=metrics,
    )


# ---------------------------------------------------------------------------
# 10. Native PowerPoint DrawingML PPTX Exporter & SVG Exporter
# ---------------------------------------------------------------------------

def _facet_shape_xml(
    sp_id: int,
    name: str,
    p0: Point,
    p1: Point,
    p2: Point,
    facet: dict[str, Any],
    *,
    scale_x: float,
    scale_y: float,
    off_x: int,
    off_y: int,
    seam_stroke_emu: int,
    wireframe: bool = False,
) -> str:
    xs = (p0[0] * scale_x, p1[0] * scale_x, p2[0] * scale_x)
    ys = (p0[1] * scale_y, p1[1] * scale_y, p2[1] * scale_y)
    min_x = int(round(min(xs)))
    min_y = int(round(min(ys)))
    max_x = int(round(max(xs)))
    max_y = int(round(max(ys)))
    cx = max(1, max_x - min_x)
    cy = max(1, max_y - min_y)

    lx = [max(0, min(cx, int(round(x)) - min_x)) for x in xs]
    ly = [max(0, min(cy, int(round(y)) - min_y)) for y in ys]

    if wireframe:
        area = facet.get("area", 100.0)
        wire_hex = "38BDF8" if area < 120.0 else ("94A3B8" if area < 600.0 else "475569")
        fill_xml = f'<a:solidFill><a:srgbClr val="{facet["mean_hex"]}"><a:alpha val="45000"/></a:srgbClr></a:solidFill>'
        ln_xml = f'<a:ln w="4500"><a:solidFill><a:srgbClr val="{wire_hex}"/></a:solidFill></a:ln>'
    else:
        if facet["is_gradient"]:
            stops_xml = "".join(
                f'<a:gs pos="{pos}"><a:srgbClr val="{hx}"/></a:gs>'
                for pos, hx in facet["grad_stops"]
            )
            fill_xml = (
                f'<a:gradFill flip="none" rotWithShape="1">'
                f"<a:gsLst>{stops_xml}</a:gsLst>"
                f'<a:lin ang="{facet["grad_angle_ooxml"]}" scaled="0"/>'
                f"</a:gradFill>"
            )
        else:
            fill_xml = f'<a:solidFill><a:srgbClr val="{facet["mean_hex"]}"/></a:solidFill>'
        if seam_stroke_emu > 0:
            # Scale seam-sealing stroke down on tiny micro-facets so stroke never overwhelms
            # sub-5px facial triangles, and match exact triangle gradFill for seamless shading.
            eff_w = min(seam_stroke_emu, max(1270, int(round(math.sqrt(max(1.0, float(facet.get("area", 10.0)))) * 650.0))))
            ln_xml = f'<a:ln w="{eff_w}" cap="rnd">{fill_xml}<a:round/></a:ln>'
        else:
            ln_xml = "<a:ln><a:noFill/></a:ln>"

    return (
        "<p:sp>"
        "<p:nvSpPr>"
        f'<p:cNvPr id="{sp_id}" name="{_xml_escape(name)}"/>'
        "<p:cNvSpPr/>"
        "<p:nvPr/>"
        "</p:nvSpPr>"
        "<p:spPr>"
        f'<a:xfrm><a:off x="{off_x + min_x}" y="{off_y + min_y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
        '<a:rect l="l" t="t" r="r" b="b"/>'
        f'<a:pathLst><a:path w="{cx}" h="{cy}">'
        f'<a:moveTo><a:pt x="{lx[0]}" y="{ly[0]}"/></a:moveTo>'
        f'<a:lnTo><a:pt x="{lx[1]}" y="{ly[1]}"/></a:lnTo>'
        f'<a:lnTo><a:pt x="{lx[2]}" y="{ly[2]}"/></a:lnTo>'
        "<a:close/>"
        "</a:path></a:pathLst></a:custGeom>"
        f"{fill_xml}{ln_xml}"
        "</p:spPr>"
        "</p:sp>"
    )


def _build_slide_xml(
    mesh: DDGMeshResult,
    *,
    slide_w_emu: int,
    slide_h_emu: int,
    seam_stroke_emu: int,
    wireframe: bool = False,
    bg_hex: str = "0B1020",
) -> str:
    # Fit mesh preserving aspect ratio (centered full-bleed)
    scale = min(slide_w_emu / mesh.width, slide_h_emu / mesh.height)
    drawn_w = int(round(mesh.width * scale))
    drawn_h = int(round(mesh.height * scale))
    off_x = (slide_w_emu - drawn_w) // 2
    off_y = (slide_h_emu - drawn_h) // 2

    layer_order = [
        "DDG_01_Coarse_Backdrop",
        "DDG_02_Mid_Shading",
        "DDG_03_Fine_Contours",
        "DDG_04_Micro_Details",
    ]
    by_layer: dict[str, list[dict[str, Any]]] = {k: [] for k in layer_order}
    for f in mesh.facets:
        by_layer.setdefault(f.get("layer", "DDG_02_Mid_Shading"), []).append(f)

    next_id = 10
    groups_xml: list[str] = []
    for lname in layer_order:
        items = by_layer.get(lname, [])
        if not items:
            continue
        gid = next_id
        next_id += 1
        sp_chunks: list[str] = []
        for idx, f in enumerate(items):
            a, b, c = f["vertices"]
            sp_chunks.append(
                _facet_shape_xml(
                    next_id,
                    f"{lname}_F{idx:04d}",
                    mesh.vertices[a],
                    mesh.vertices[b],
                    mesh.vertices[c],
                    f,
                    scale_x=scale,
                    scale_y=scale,
                    off_x=off_x,
                    off_y=off_y,
                    seam_stroke_emu=seam_stroke_emu,
                    wireframe=wireframe,
                )
            )
            next_id += 1
        groups_xml.append(
            "<p:grpSp>"
            "<p:nvGrpSpPr>"
            f'<p:cNvPr id="{gid}" name="{_xml_escape(lname)}"/>'
            "<p:cNvGrpSpPr/><p:nvPr/>"
            "</p:nvGrpSpPr>"
            "<p:grpSpPr>"
            f'<a:xfrm><a:off x="{off_x}" y="{off_y}"/><a:ext cx="{drawn_w}" cy="{drawn_h}"/>'
            f'<a:chOff x="{off_x}" y="{off_y}"/><a:chExt cx="{drawn_w}" cy="{drawn_h}"/></a:xfrm>'
            "</p:grpSpPr>"
            + "".join(sp_chunks)
            + "</p:grpSp>"
        )

    bg_xml = f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f"<p:cSld>{bg_xml}<p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "".join(groups_xml)
        + "</p:spTree></p:cSld>"
        '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
        "</p:sld>"
    )


def export_mesh_to_pptx(
    mesh: DDGMeshResult,
    output_pptx: str | Path,
    *,
    slide_width_in: float = 13.333333,
    slide_height_in: float = 7.5,
    seam_stroke_pt: float = 0.45,
    include_wireframe_slide: bool = True,
) -> Path:
    """Write a standalone, zero-dependency, 100% native DrawingML `.pptx` package."""
    out = Path(output_pptx)
    out.parent.mkdir(parents=True, exist_ok=True)
    sw = int(round(slide_width_in * EMU_PER_INCH))
    sh = int(round(slide_height_in * EMU_PER_INCH))
    seam_emu = max(0, int(round(seam_stroke_pt * 12700.0)))

    slides_xml = [
        _build_slide_xml(mesh, slide_w_emu=sw, slide_h_emu=sh, seam_stroke_emu=seam_emu, wireframe=False),
    ]
    if include_wireframe_slide:
        slides_xml.append(
            _build_slide_xml(mesh, slide_w_emu=sw, slide_h_emu=sh, seam_stroke_emu=0, wireframe=True, bg_hex="090E1A")
        )

    slide_overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, len(slides_xml) + 1)
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        f"{slide_overrides}"
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )
    sld_id_lst = "".join(
        f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, len(slides_xml) + 1)
    )
    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f"<p:sldIdLst>{sld_id_lst}</p:sldIdLst>"
        f'<p:sldSz cx="{sw}" cy="{sh}"/>'
        f'<p:notesSz cx="{sh}" cy="{sw}"/>'
        "</p:presentation>"
    )
    pres_rels_items = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
    ] + [
        f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, len(slides_xml) + 1)
    ]
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(pres_rels_items)
        + "</Relationships>"
    )
    slide_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        "</Relationships>"
    )
    master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld>"
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        "</p:sldMaster>"
    )
    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        "</Relationships>"
    )
    layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">'
        '<p:cSld name="Blank"><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>"
    )
    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        "</Relationships>"
    )
    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="DDGTheme">'
        '<a:themeElements>'
        '<a:clrScheme name="DDG">'
        '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        '<a:dk2><a:srgbClr val="334155"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        '<a:accent1><a:srgbClr val="0284C7"/></a:accent1><a:accent2><a:srgbClr val="059669"/></a:accent2>'
        '<a:accent3><a:srgbClr val="DC2626"/></a:accent3><a:accent4><a:srgbClr val="7C3AED"/></a:accent4>'
        '<a:accent5><a:srgbClr val="EA580C"/></a:accent5><a:accent6><a:srgbClr val="64748B"/></a:accent6>'
        '<a:hlink><a:srgbClr val="0284C7"/></a:hlink><a:folHlink><a:srgbClr val="6D28D9"/></a:folHlink>'
        "</a:clrScheme>"
        '<a:fontScheme name="DDG"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface=""/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Calibri"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
        '<a:fmtScheme name="DDG"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>'
        "</a:themeElements></a:theme>"
    )

    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        for idx, sxml in enumerate(slides_xml, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", sxml)
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels)
    return out


def mesh_to_svg_markup(
    mesh: DDGMeshResult,
    *,
    id_prefix: str = "ddg",
    width_px: float | None = None,
    height_px: float | None = None,
    ridge_highlight: bool = False,
    ridge_color: str = "#E6F4FD",
    ridge_opacity: float = 0.34,
) -> str:
    """Serialize a DDG facet mesh directly to clean in-memory SVG markup with `<linearGradient>` fills.

    When `ridge_highlight=True`, overlays crisp translucent specular prism ridge lines along unique mesh
    edges so multi-faceted crystal geometry catches light cleanly inside native PowerPoint DrawingML.
    """
    vw = float(width_px or mesh.width)
    vh = float(height_px or mesh.height)
    sx = vw / max(1e-6, mesh.width)
    sy = vh / max(1e-6, mesh.height)
    defs: list[str] = []
    polys: list[str] = []
    unique_edges: set[tuple[int, int]] = set()
    for idx, f in enumerate(mesh.facets):
        a, b, c = f["vertices"]
        if ridge_highlight:
            unique_edges.add((a, b) if a < b else (b, a))
            unique_edges.add((b, c) if b < c else (c, b))
            unique_edges.add((c, a) if c < a else (a, c))
        p0, p1, p2 = mesh.vertices[a], mesh.vertices[b], mesh.vertices[c]
        pts_str = (
            f"{p0[0] * sx:.2f},{p0[1] * sy:.2f} "
            f"{p1[0] * sx:.2f},{p1[1] * sy:.2f} "
            f"{p2[0] * sx:.2f},{p2[1] * sy:.2f}"
        )
        if f["is_gradient"]:
            gid = f"{id_prefix}g{idx}"
            ang = math.radians(f["grad_angle_deg"])
            x1 = 0.5 - 0.5 * math.cos(ang)
            y1 = 0.5 - 0.5 * math.sin(ang)
            x2 = 0.5 + 0.5 * math.cos(ang)
            y2 = 0.5 + 0.5 * math.sin(ang)
            stops = "".join(
                f'<stop offset="{pos / 1000.0:.2f}%" stop-color="#{hx}"/>'
                for pos, hx in f["grad_stops"]
            )
            defs.append(
                f'<linearGradient id="{gid}" x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}">{stops}</linearGradient>'
            )
            fill = f"url(#{gid})"
            stroke = f'#{f["mean_hex"]}'
        else:
            fill = f'#{f["mean_hex"]}'
            stroke = f'#{f["mean_hex"]}'
        polys.append(
            f'<polygon points="{pts_str}" fill="{fill}" stroke="{stroke}" stroke-width="0.65" stroke-linejoin="round"/>'
        )
    ridges: list[str] = []
    if ridge_highlight and unique_edges:
        for u, v in sorted(unique_edges):
            pu, pv = mesh.vertices[u], mesh.vertices[v]
            ridges.append(
                f'<line x1="{pu[0] * sx:.2f}" y1="{pu[1] * sy:.2f}" x2="{pv[0] * sx:.2f}" y2="{pv[1] * sy:.2f}" '
                f'stroke="{ridge_color}" stroke-width="0.65" stroke-opacity="{ridge_opacity:.2f}"/>'
            )
    ridge_group = f"<g>{''.join(ridges)}</g>" if ridges else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw:.2f} {vh:.2f}" '
        f'width="{int(round(vw))}" height="{int(round(vh))}">'
        f"<defs>{''.join(defs)}</defs>"
        f"<g>{''.join(polys)}</g>{ridge_group}"
        "</svg>"
    )


def export_mesh_to_svg(mesh: DDGMeshResult, output_svg: str | Path) -> Path:
    """Export the DDG facet mesh to a clean standalone SVG with matching `<linearGradient>` fills."""
    out = Path(output_svg)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(mesh_to_svg_markup(mesh), encoding="utf-8")
    return out


def _hex_to_rgb_tuple(hx: str) -> tuple[int, int, int]:
    h = hx.strip().lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def build_ddg_backdrop_svg(
    quad_palette: Sequence[str | tuple[int, int, int]] = ("#0C1834", "#123E76", "#3898D6", "#F0F8FF"),
    *,
    facets: int = 140,
    width_px: int = 1280,
    height_px: int = 720,
    id_prefix: str = "pg",
    ridge_highlight: bool = True,
    ridge_color: str = "#D8EEFF",
    ridge_opacity: float = 0.24,
) -> str:
    """Synthesize a crisp in-memory low-poly DDG geometric backdrop SVG with native prism ridge edges."""
    rgb_quad = tuple(
        _hex_to_rgb_tuple(c) if isinstance(c, str) else (int(c[0]), int(c[1]), int(c[2]))
        for c in quad_palette[:4]
    )
    if len(rgb_quad) < 4:
        rgb_quad = ((12, 24, 52), (18, 62, 118), (56, 152, 214), (240, 248, 255))
    mesh = generate_lowpoly_theme_backdrop(width=320, height=180, palette=rgb_quad, target_facets=max(40, min(260, int(facets))))
    return mesh_to_svg_markup(
        mesh,
        id_prefix=id_prefix,
        width_px=float(width_px),
        height_px=float(height_px),
        ridge_highlight=ridge_highlight,
        ridge_color=ridge_color,
        ridge_opacity=ridge_opacity,
    )


def _flip_edges_toward_focus(
    verts: list[Point],
    tris: list[Tri],
    focus: Point,
    *,
    max_passes: int = 5,
    min_area: float = 14.0,
    min_angle_deg: float = 11.0,
) -> tuple[list[Tri], int]:
    """Perform strictly convex quadrilateral edge flips so crystal ridges and acute corners point toward `focus`."""
    fx, fy = focus
    cur = [tuple(t) for t in tris]
    total_flips = 0

    def _edge_align(u: int, v: int) -> float:
        ux, uy = verts[u]
        vx, vy = verts[v]
        ex, ey = vx - ux, vy - uy
        elen = math.hypot(ex, ey)
        if elen <= 1e-6:
            return 0.0
        mx, my = 0.5 * (ux + vx), 0.5 * (uy + vy)
        rx, ry = fx - mx, fy - my
        rlen = math.hypot(rx, ry)
        if rlen <= 1e-6:
            return 1.0
        return abs((ex * rx + ey * ry) / (elen * rlen))

    def _tri_min_angle(p0: Point, p1: Point, p2: Point) -> float:
        a2 = (p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2
        b2 = (p2[0] - p0[0]) ** 2 + (p2[1] - p0[1]) ** 2
        c2 = (p0[0] - p1[0]) ** 2 + (p0[1] - p1[1]) ** 2
        a, b, c = math.sqrt(max(1e-12, a2)), math.sqrt(max(1e-12, b2)), math.sqrt(max(1e-12, c2))
        ang = []
        for num, den in ((b2 + c2 - a2, 2.0 * b * c), (a2 + c2 - b2, 2.0 * a * c), (a2 + b2 - c2, 2.0 * a * b)):
            cosv = max(-1.0, min(1.0, num / max(1e-12, den)))
            ang.append(math.degrees(math.acos(cosv)))
        return min(ang)

    for _ in range(max_passes):
        edge_map: dict[tuple[int, int], tuple[int, int]] = {}
        for ti, (a, b, c) in enumerate(cur):
            edge_map[(a, b)] = (ti, c)
            edge_map[(b, c)] = (ti, a)
            edge_map[(c, a)] = (ti, b)

        flipped_tris: set[int] = set()
        pass_flips = 0
        for (u, v), (t1, a) in list(edge_map.items()):
            if u > v or t1 in flipped_tris:
                continue
            opp = edge_map.get((v, u))
            if opp is None:
                continue
            t2, b = opp
            if t2 in flipped_tris or a == b:
                continue
            # Check strict convexity of quad (u, b, v, a) and positive orientation of new tris (a, u, b) and (b, v, a)
            # In original CCW tris: (u, v, a) and (v, u, b) => new CCW tris: (a, u, b) and (b, v, a)
            va, vb, vu, vv = verts[a], verts[b], verts[u], verts[v]
            o1 = orient2d(va, vu, vb)
            o2 = orient2d(vb, vv, va)
            if o1 <= 2.0 * min_area or o2 <= 2.0 * min_area:
                continue
            if _tri_min_angle(va, vu, vb) < min_angle_deg or _tri_min_angle(vb, vv, va) < min_angle_deg:
                continue
            cur_align = _edge_align(u, v)
            new_align = _edge_align(a, b)
            if new_align > cur_align + 0.06:
                cur[t1] = (a, u, b)
                cur[t2] = (b, v, a)
                flipped_tris.add(t1)
                flipped_tris.add(t2)
                pass_flips += 1
        total_flips += pass_flips
        if pass_flips == 0:
            break
    return cur, total_flips


def generate_lowpoly_theme_backdrop(
    width: int = 320,
    height: int = 180,
    *,
    palette: Sequence[tuple[int, int, int]] = ((12, 24, 52), (18, 62, 118), (56, 152, 214), (240, 248, 255)),
    target_facets: int = 120,
    focus_norm: tuple[float, float] = (1.07, 1.10),
    seed: int = 20261223,
) -> DDGMeshResult:
    """Synthesize an organic irregular low-poly glacier backdrop whose faceted shards sweep toward bottom-right glow."""
    import random

    c0, c1, c2, c3 = palette[:4]
    w, h = int(width), int(height)
    fw, fh = float(w), float(h)
    fx, fy = fw * float(focus_norm[0]), fh * float(focus_norm[1])

    # Smooth 4-corner radiance field (deep midnight top-left -> radiant white frost bottom-right)
    grid: list[list[tuple[float, float, float]]] = []
    for y in range(h):
        ty = y / max(1.0, fh - 1.0)
        row: list[tuple[float, float, float]] = []
        for x in range(w):
            tx = x / max(1.0, fw - 1.0)
            wave = 0.5 + 0.5 * math.sin(tx * math.pi * 1.25 + ty * 1.15)
            r = (1 - tx) * (1 - ty) * c0[0] + tx * (1 - ty) * c1[0] + (1 - tx) * ty * c2[0] + tx * ty * c3[0]
            g = (1 - tx) * (1 - ty) * c0[1] + tx * (1 - ty) * c1[1] + (1 - tx) * ty * c2[1] + tx * ty * c3[1]
            b = (1 - tx) * (1 - ty) * c0[2] + tx * (1 - ty) * c1[2] + (1 - tx) * ty * c2[2] + tx * ty * c3[2]
            r = max(0.0, min(255.0, r + 12.0 * (wave - 0.5)))
            g = max(0.0, min(255.0, g + 14.0 * (wave - 0.5)))
            b = max(0.0, min(255.0, b + 16.0 * (wave - 0.5)))
            row.append((r, g, b))
        grid.append(row)

    rng = random.Random(int(seed) + int(target_facets) * 31)
    tf = max(40, min(260, int(target_facets)))

    # Choose boundary & interior counts so 2*V_int + V_bnd - 2 ≈ target_facets
    n_top = max(4, min(11, int(round(math.sqrt(tf) * 0.55))))
    n_bot = max(4, min(11, int(round(math.sqrt(tf) * 0.62))))
    n_left = max(3, min(8, int(round(math.sqrt(tf) * 0.36))))
    n_right = max(3, min(8, int(round(math.sqrt(tf) * 0.42))))

    def _irregular_edge_stops(count: int, bias_high: bool = False) -> list[float]:
        # Strictly irregular non-uniform stops along (0.07, 0.93)
        weights = [rng.uniform(0.55, 1.65) * (0.75 + 0.5 * (i / max(1, count)) if bias_high else 1.0) for i in range(count + 1)]
        total = sum(weights)
        acc = 0.0
        stops = []
        for wt in weights[:-1]:
            acc += wt / total
            stops.append(max(0.06, min(0.94, acc)))
        return stops

    pts: list[Point] = []
    for t in _irregular_edge_stops(n_top, bias_high=False):
        pts.append((t * fw, 0.0))
    for t in _irregular_edge_stops(n_bot, bias_high=True):
        pts.append((t * fw, fh))
    for t in _irregular_edge_stops(n_left, bias_high=False):
        pts.append((0.0, t * fh))
    for t in _irregular_edge_stops(n_right, bias_high=True):
        pts.append((fw, t * fh))

    v_bnd = 4 + len(pts)
    v_int_target = max(16, int(round((tf + 2 - v_bnd) * 0.5)))

    # Irregular radial-ray interior sampling centered on the bottom-right bright focus (fx, fy)
    # Every ray fans irregularly across the domain with staggered phase & jitter -> zero grid rows!
    ang_min = math.atan2(0.0 - fy, fw - fx) + 0.04
    ang_max = math.atan2(fh - fy, 0.0 - fx) - 0.04
    n_rays = max(8, min(18, int(round(math.sqrt(v_int_target) * 1.65))))
    ray_weights = [rng.uniform(0.62, 1.55) for _ in range(n_rays)]
    rw_sum = sum(ray_weights)
    ray_angles = []
    acc = 0.0
    for rw in ray_weights:
        acc += rw / rw_sum
        ray_angles.append(ang_min + (ang_max - ang_min) * (acc - 0.5 * rw / rw_sum))

    min_sep = math.sqrt((fw * fh) / max(24.0, float(v_int_target) * 2.4)) * 0.58
    existing: list[Point] = [(0.0, 0.0), (fw, 0.0), (fw, fh), (0.0, fh), *pts]
    int_pts: list[Point] = []

    def _ray_max_r(ang: float) -> float:
        dx, dy = math.cos(ang), math.sin(ang)
        t_vals = []
        if dx < -1e-6:
            t_vals.append((0.0 - fx) / dx)
        if dy < -1e-6:
            t_vals.append((0.0 - fy) / dy)
        return min(t_vals) if t_vals else math.hypot(fw, fh)

    def _ray_min_r(ang: float) -> float:
        dx, dy = math.cos(ang), math.sin(ang)
        t_vals = []
        if dx < -1e-6:
            t_vals.append((fw - fx) / dx)
        if dy < -1e-6:
            t_vals.append((fh - fy) / dy)
        return max(0.0, max(t_vals) if t_vals else 0.0)

    def _far_enough(px: float, py: float, sep: float) -> bool:
        s2 = sep * sep
        for ex, ey in existing:
            if (px - ex) ** 2 + (py - ey) ** 2 < s2:
                return False
        return True

    margin_x, margin_y = fw * 0.045, fh * 0.055
    for r_idx, base_ang in enumerate(ray_angles):
        r0 = _ray_min_r(base_ang)
        r1 = _ray_max_r(base_ang)
        span = max(10.0, r1 - r0)
        pts_on_ray = max(2, int(round(v_int_target / max(1, n_rays) * rng.uniform(0.75, 1.30))))
        phase = 0.28 if (r_idx % 2 == 0) else 0.62
        for j in range(pts_on_ray):
            # Power-law radial spacing (slightly tighter shards closer to bottom-right glow, sweeping shards far out)
            u = (j + phase + rng.uniform(-0.24, 0.24)) / (pts_on_ray + 0.35)
            u = max(0.07, min(0.93, u))
            dist = r0 + span * (u ** 1.18)
            ang = base_ang + rng.uniform(-0.045, 0.045)
            px = fx + math.cos(ang) * dist
            py = fy + math.sin(ang) * dist
            if margin_x <= px <= fw - margin_x and margin_y <= py <= fh - margin_y:
                if _far_enough(px, py, min_sep):
                    int_pts.append((px, py))
                    existing.append((px, py))

    # Top up or trim cleanly to match v_int_target without ever forming grid rows
    attempts = 0
    while len(int_pts) < v_int_target and attempts < 400:
        attempts += 1
        ang = rng.uniform(ang_min, ang_max)
        r0, r1 = _ray_min_r(ang), _ray_max_r(ang)
        u = rng.random() ** 1.15
        dist = r0 + max(8.0, r1 - r0) * (0.08 + 0.84 * u)
        px = fx + math.cos(ang) * dist
        py = fy + math.sin(ang) * dist
        if margin_x <= px <= fw - margin_x and margin_y <= py <= fh - margin_y:
            if _far_enough(px, py, min_sep * 0.78):
                int_pts.append((px, py))
                existing.append((px, py))
    if len(int_pts) > v_int_target:
        int_pts = int_pts[:v_int_target]

    verts, tris, pinned = triangulate_delaunay(pts + int_pts, fw, fh)
    tris, radial_flips = _flip_edges_toward_focus(verts, tris, (fx, fy), max_passes=5, min_area=14.0, min_angle_deg=11.0)

    arr, w_arr, h_arr, is_np = _as_rgb_array(grid)
    facets: list[dict[str, Any]] = []
    total_sse = 0.0
    total_pix = 0
    grad_count = 0
    for ti, (a, b, c) in enumerate(tris):
        va, vb, vc = verts[a], verts[b], verts[c]
        info = _eval_triangle_affine(va, vb, vc, arr, w_arr, h_arr, is_np, flat_threshold=3.5)
        # Subtle deterministic crystal-angle light catch based on facet orientation toward bottom-right glow
        cx_t = (va[0] + vb[0] + vc[0]) / 3.0
        cy_t = (va[1] + vb[1] + vc[1]) / 3.0
        facet_ang = math.atan2(vc[1] - va[1], vc[0] - va[0])
        ray_ang = math.atan2(fy - cy_t, fx - cx_t)
        shimmer = 6.5 * math.sin(2.0 * (facet_ang - ray_ang))
        if info["is_gradient"] and info.get("grad_stops"):
            shifted_stops = []
            for pos, hx in info["grad_stops"]:
                sr, sg, sb = _hex_to_rgb_tuple(hx)
                nr = max(0, min(255, int(round(sr + shimmer * 0.85))))
                ng = max(0, min(255, int(round(sg + shimmer * 0.95))))
                nb = max(0, min(255, int(round(sb + shimmer))))
                shifted_stops.append((pos, f"{nr:02X}{ng:02X}{nb:02X}"))
            info["grad_stops"] = shifted_stops
        mr, mg, mb = _hex_to_rgb_tuple(info["mean_hex"])
        info["mean_hex"] = (
            f"{max(0, min(255, int(round(mr + shimmer * 0.85)))):02X}"
            f"{max(0, min(255, int(round(mg + shimmer * 0.95)))):02X}"
            f"{max(0, min(255, int(round(mb + shimmer)))):02X}"
        )
        info["tri_index"] = ti
        info["vertices"] = (a, b, c)
        info["layer"] = "DDG_01_Coarse_Backdrop"
        facets.append(info)
        total_sse += info["sse"]
        total_pix += max(1, info["pixel_count"])
        if info["is_gradient"]:
            grad_count += 1

    topo = verify_manifold_topology(verts, tris)
    mse_ch = total_sse / max(1.0, float(total_pix) * 3.0)
    psnr = 99.0 if mse_ch <= 1e-6 else 10.0 * math.log10((255.0 * 255.0) / mse_ch)
    metrics = {
        "facet_count": len(facets),
        "vertex_count": len(verts),
        "gradient_facets": grad_count,
        "solid_facets": len(facets) - grad_count,
        "gradient_ratio": round(grad_count / max(1, len(facets)), 4),
        "qem_collapses": 0,
        "ddt_flips": radial_flips,
        "radial_focus_norm": list(focus_norm),
        "estimated_psnr_db": round(psnr, 2),
        "estimated_rmse_rgb": round(math.sqrt(mse_ch), 2),
        "euler_characteristic": topo["euler_characteristic"],
        "min_angle_deg": topo["min_angle_deg"],
    }
    return DDGMeshResult(
        width=fw,
        height=fh,
        vertices=verts,
        triangles=tris,
        pinned=pinned,
        facets=facets,
        topology=topo,
        metrics=metrics,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wave 4 DDG Mesh & Native PowerPoint gradFill Facet Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_art = sub.add_parser("build-art", help="Convert an image into a native DrawingML gradFill DDG mesh PPTX")
    p_art.add_argument("--input", required=True)
    p_art.add_argument("--output-pptx", required=True)
    p_art.add_argument("--output-svg", default="")
    p_art.add_argument("--facets", type=int, default=4500)
    p_art.add_argument("--oversample", type=float, default=1.0)
    p_art.add_argument("--max-dim", type=int, default=1280)
    p_art.add_argument("--ddt-passes", type=int, default=2)
    p_art.add_argument("--smooth-iters", type=int, default=2)
    p_art.add_argument("--min-tri-area", type=float, default=3.0)
    p_art.add_argument("--roi", action="append", default=[], help="Optional ROI x0,y0,x1,y1,boost (normalized 0..1)")
    p_art.add_argument("--no-wireframe", action="store_true")

    p_bg = sub.add_parser("build-backdrop", help="Generate a sleek executive low-poly geometric backdrop PPTX")
    p_bg.add_argument("--output-pptx", required=True)
    p_bg.add_argument("--facets", type=int, default=140)

    args = parser.parse_args(argv)
    if args.cmd == "build-art":
        roi_boxes = []
        for spec in args.roi:
            parts = [float(x) for x in spec.split(",")]
            if len(parts) != 5:
                raise ValueError(f"Invalid --roi spec (expected x0,y0,x1,y1,boost): {spec}")
            roi_boxes.append(tuple(parts))
        rgb = load_image_rgb(args.input, max_dim=args.max_dim)
        mesh = build_ddg_mesh_from_rgb(
            rgb,
            target_facets=args.facets,
            oversample_ratio=args.oversample,
            roi_boxes=roi_boxes or None,
            ddt_passes=args.ddt_passes,
            smooth_iters=args.smooth_iters,
            min_tri_area=args.min_tri_area,
        )
        export_mesh_to_pptx(mesh, args.output_pptx, include_wireframe_slide=not args.no_wireframe)
        if args.output_svg:
            export_mesh_to_svg(mesh, args.output_svg)
        print(json.dumps({"ok": True, "output_pptx": str(args.output_pptx), "topology": mesh.topology, "metrics": mesh.metrics}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "build-backdrop":
        mesh = generate_lowpoly_theme_backdrop(target_facets=args.facets)
        export_mesh_to_pptx(mesh, args.output_pptx, include_wireframe_slide=True)
        print(json.dumps({"ok": True, "output_pptx": str(args.output_pptx), "topology": mesh.topology, "metrics": mesh.metrics}, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
