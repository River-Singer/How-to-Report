"""Layered native-polygon scene specification, Z-order occlusion DAG solver, and seam-bleed compiler.

Addresses the two core engineering problems of pure PowerPoint freeform-polygon artwork:
1. Layer & Polygon Decomposition Contract: explicit ordered semantic layers (`layers[]`)
   with clean non-degenerate polygons / Bezier paths and unique Selection Pane names.
2. Z-Order & Stacking Geometry: intra-layer containment DAG + topological painter's sort,
   hole-to-overlay separation (avoiding PowerPoint `evenodd` pitfalls), and acute-safe
   seam-sealing bleed expansion underneath abutting upper polygons.
"""
from __future__ import annotations

from collections import deque
import copy
import math
import re
from xml.sax.saxutils import escape as _xml_escape

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def polygon_signed_area(points: list[tuple[float, float]]) -> float:
    n = len(points)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return 0.5 * total


def polygon_area(points: list[tuple[float, float]]) -> float:
    return abs(polygon_signed_area(points))


def polygon_bbox(points: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def point_in_polygon(px: float, py: float, poly: list[tuple[float, float]]) -> bool:
    """Standard even-odd ray-casting test (boundary-inclusive tolerance)."""
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            x_int = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px <= x_int + 1e-9:
                inside = not inside
    return inside


def _sample_points_inside(poly: list[tuple[float, float]], grid_n: int = 5) -> list[tuple[float, float]]:
    """Sample polygon vertices, centroid, and interior bbox grid points for fast containment checks."""
    samples: list[tuple[float, float]] = []
    n = len(poly)
    if n < 3:
        return samples
    # Centroid
    cx = sum(p[0] for p in poly) / n
    cy = sum(p[1] for p in poly) / n
    if point_in_polygon(cx, cy, poly):
        samples.append((cx, cy))
    # Edge midpoints nudged slightly inward toward centroid
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        samples.append((mx + 0.02 * (cx - mx), my + 0.02 * (cy - my)))
    # Interior grid samples
    x0, y0, x1, y1 = polygon_bbox(poly)
    if x1 > x0 and y1 > y0:
        for gy in range(1, grid_n + 1):
            py = y0 + (y1 - y0) * gy / (grid_n + 1)
            for gx in range(1, grid_n + 1):
                px = x0 + (x1 - x0) * gx / (grid_n + 1)
                if point_in_polygon(px, py, poly):
                    samples.append((px, py))
    return samples


def containment_ratio(outer: list[tuple[float, float]], inner: list[tuple[float, float]]) -> float:
    """Fraction of `inner` sample points lying inside `outer` (fast bbox early-out)."""
    ox0, oy0, ox1, oy1 = polygon_bbox(outer)
    ix0, iy0, ix1, iy1 = polygon_bbox(inner)
    if ix1 < ox0 or ix0 > ox1 or iy1 < oy0 or iy0 > oy1:
        return 0.0
    samples = _sample_points_inside(inner)
    if not samples:
        return 0.0
    hits = sum(1 for px, py in samples if point_in_polygon(px, py, outer))
    return hits / len(samples)


def apply_seam_bleed(
    points: list[tuple[float, float]],
    bleed_px: float,
    *,
    clip_box: tuple[float, float, float, float] | None = None,
    miter_limit: float = 2.0,
) -> list[tuple[float, float]]:
    """Expand a closed polygon outward by `bleed_px` along vertex bisectors with sharp-corner miter cap.

    Used on lower backing layers underneath upper abutting facets to prevent PowerPoint
    Direct2D anti-aliasing hairline cracks without spiking acute tips (wingtips, tailfins).
    """
    if bleed_px <= 1e-6 or len(points) < 3:
        return list(points)
    # Remove consecutive duplicate points
    clean = [points[0]]
    for pt in points[1:]:
        if math.hypot(pt[0] - clean[-1][0], pt[1] - clean[-1][1]) > 1e-6:
            clean.append(pt)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-6:
        clean.pop()
    n = len(clean)
    if n < 3:
        return list(points)
    # In SVG screen coordinates (y downward), positive signed area is clockwise,
    # so outward normal for edge (dx, dy) is (dy, -dx) when area > 0, else (-dy, dx).
    area = polygon_signed_area(clean)
    if abs(area) < 1e-9:
        return list(points)
    sign = 1.0 if area > 0 else -1.0

    normals = []
    for i in range(n):
        x1, y1 = clean[i]
        x2, y2 = clean[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length <= 1e-9:
            normals.append((0.0, 0.0))
        else:
            normals.append((sign * dy / length, -sign * dx / length))

    out = []
    max_shift = bleed_px * max(1.0, miter_limit)
    for i in range(n):
        n_prev = normals[(i - 1) % n]
        n_curr = normals[i]
        bx, by = n_prev[0] + n_curr[0], n_prev[1] + n_curr[1]
        blen = math.hypot(bx, by)
        if blen <= 1e-6:
            sx, sy = n_curr[0] * bleed_px, n_curr[1] * bleed_px
        else:
            ux, uy = bx / blen, by / blen
            denom = max(0.25, ux * n_curr[0] + uy * n_curr[1])
            shift = min(max_shift, bleed_px / denom)
            sx, sy = ux * shift, uy * shift
        nx, ny = clean[i][0] + sx, clean[i][1] + sy
        if clip_box is not None:
            nx = max(clip_box[0], min(clip_box[2], nx))
            ny = max(clip_box[1], min(clip_box[3], ny))
        out.append((round(nx, 2), round(ny, 2)))
    return out


def validate_layered_scene(scene: dict, *, min_area: float = 0.05) -> dict:
    """Validate LayeredPolygonScene contract and return normalized copy."""
    if not isinstance(scene, dict):
        raise ValueError("layered scene must be a dict")
    vb = scene.get("viewBox")
    if not (isinstance(vb, (list, tuple)) and len(vb) == 4 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in vb)):
        raise ValueError("layered scene requires viewBox=[x, y, width, height]")
    if vb[2] <= 0 or vb[3] <= 0:
        raise ValueError("layered scene viewBox width and height must be positive")
    layers = scene.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ValueError("layered scene requires non-empty layers list")

    seen_layers = set()
    seen_shapes = set()
    norm_layers = []
    for li, layer in enumerate(layers):
        if not isinstance(layer, dict):
            raise ValueError(f"layers[{li}] must be a dict")
        lid = str(layer.get("id") or "").strip()
        lname = str(layer.get("name") or lid).strip()
        if not lid or lid in seen_layers:
            raise ValueError(f"layers[{li}].id must be non-empty and unique (got {lid!r})")
        seen_layers.add(lid)
        shapes = layer.get("shapes")
        if not isinstance(shapes, list):
            raise ValueError(f"layer {lid!r} requires a shapes list")
        norm_shapes = []
        for si, sh in enumerate(shapes):
            if not isinstance(sh, dict):
                raise ValueError(f"layer {lid!r} shapes[{si}] must be a dict")
            sid = str(sh.get("id") or f"{lid}_p{si:03d}").strip()
            sname = str(sh.get("name") or sid).strip()
            if sid in seen_shapes:
                raise ValueError(f"duplicate shape id {sid!r}")
            seen_shapes.add(sid)
            kind_default = "text" if "text" in sh else ("path" if "d" in sh else "polygon")
            kind = str(sh.get("kind") or kind_default).strip().lower()
            if kind not in {"polygon", "path", "text"}:
                raise ValueError(f"shape {sid!r}: unsupported kind {kind!r}")
            default_fill = "#111827" if kind == "text" else "none"
            fill = str(sh.get("fill") or default_fill).strip()
            if fill != "none" and not HEX_RE.match(fill):
                raise ValueError(f"shape {sid!r}: fill must be #RRGGBB or 'none' (got {fill!r})")
            stroke = str(sh.get("stroke") or "none").strip()
            if stroke != "none" and not HEX_RE.match(stroke):
                raise ValueError(f"shape {sid!r}: stroke must be #RRGGBB or 'none' (got {stroke!r})")
            opacity = float(sh.get("opacity", 1.0))
            if not (0.0 < opacity <= 1.0):
                raise ValueError(f"shape {sid!r}: opacity must be in (0, 1]")
            bleed = float(sh.get("bleed_px", 0.0))
            if bleed < 0.0:
                raise ValueError(f"shape {sid!r}: bleed_px must be non-negative")
            rec = {
                "id": sid,
                "name": sname,
                "kind": kind,
                "fill": fill.upper() if fill != "none" else "none",
                "stroke": stroke.upper() if stroke != "none" else "none",
                "stroke_width": float(sh.get("stroke_width", 0.0)),
                "opacity": opacity,
                "bleed_px": bleed,
                "curve_fit": copy.deepcopy(sh.get("curve_fit")) if sh.get("curve_fit") else False,
                "above": list(sh.get("above") or []),
                "below": list(sh.get("below") or []),
            }
            if kind == "polygon":
                raw_pts = sh.get("points")
                if not isinstance(raw_pts, list) or len(raw_pts) < 3:
                    raise ValueError(f"shape {sid!r}: polygon requires >=3 points")
                pts = [(float(p[0]), float(p[1])) for p in raw_pts]
                if any(not (math.isfinite(x) and math.isfinite(y)) for x, y in pts):
                    raise ValueError(f"shape {sid!r}: non-finite polygon coordinates")
                area = polygon_area(pts)
                if area < min_area and stroke == "none":
                    continue  # drop degenerate invisible zero-area slivers
                rec["points"] = pts
                rec["area"] = area
            elif kind == "text":
                txt = str(sh.get("text") or "")
                if not txt.strip():
                    raise ValueError(f"shape {sid!r}: text requires non-empty text")
                tx = float(sh.get("x", 0.0))
                ty = float(sh.get("y", 0.0))
                fsize = float(sh.get("font_size", 14.0))
                rot = float(sh.get("rotate_deg", 0.0))
                lspace = float(sh.get("letter_spacing", 0.0))
                if not all(math.isfinite(v) for v in (tx, ty, fsize, rot, lspace)) or fsize <= 0.0:
                    raise ValueError(f"shape {sid!r}: text requires finite x/y/rotate_deg/letter_spacing and font_size > 0")
                anchor = str(sh.get("text_anchor") or "middle").strip().lower()
                if anchor not in {"start", "middle", "end"}:
                    raise ValueError(f"shape {sid!r}: unsupported text_anchor {anchor!r}")
                rec["text"] = txt
                rec["x"] = tx
                rec["y"] = ty
                rec["font_size"] = fsize
                rec["font_family"] = str(sh.get("font_family") or "Arial").strip()
                rec["font_weight"] = str(sh.get("font_weight") or "bold").strip()
                rec["font_style"] = str(sh.get("font_style") or "normal").strip()
                rec["rotate_deg"] = rot
                rec["text_anchor"] = anchor
                rec["dominant_baseline"] = str(sh.get("dominant_baseline") or "").strip()
                rec["letter_spacing"] = lspace
                rec["area"] = 0.0  # unconstrained ties naturally render text above polygons in the same layer
            else:
                d_str = str(sh.get("d") or "").strip()
                if not d_str:
                    raise ValueError(f"shape {sid!r}: path requires non-empty d")
                rec["d"] = d_str
                if isinstance(sh.get("hull"), list) and len(sh["hull"]) >= 3:
                    rec["hull"] = [(float(p[0]), float(p[1])) for p in sh["hull"]]
                    rec["area"] = polygon_area(rec["hull"])
                else:
                    rec["area"] = float(sh.get("area", 1.0))
            norm_shapes.append(rec)
        norm_layers.append({
            "id": lid,
            "name": lname,
            "z_index": int(layer.get("z_index", li)),
            "shapes": norm_shapes,
        })
    norm_layers.sort(key=lambda l: (l["z_index"], l["id"]))
    return {
        "title": str(scene.get("title") or "Layered Polygon Scene"),
        "viewBox": [float(v) for v in vb],
        "layers": norm_layers,
    }


def solve_z_order_dag(scene: dict, *, containment_threshold: float = 0.80) -> tuple[dict, dict]:
    """Resolve deterministic painter's stacking order across and within semantic layers.

    Rules:
    - Inter-layer order strictly follows sorted `layer.z_index` (back to front).
    - Within each layer, build directed containment & explicit ordering DAG:
      - `P -> Q` (`P` renders strictly BELOW `Q`) if `Q` is contained in `P` with
        `area(P) > area(Q)` and `containment_ratio(P, Q) >= containment_threshold`,
        or if explicit `below`/`above` edges request it.
      - Topological sort breaks ties by descending area (larger backing shapes below
        smaller detail overlays) and original authoring index.
      - Any cyclic ordering constraint is explicitly broken & recorded in `cycle_breaks`.
    """
    norm = validate_layered_scene(scene)
    ordered_layers = []
    total_shapes = 0
    total_vertices = 0
    total_containment_edges = 0
    total_explicit_edges = 0
    cycle_breaks = []
    per_layer_stats = []

    for layer in norm["layers"]:
        shapes = layer["shapes"]
        n = len(shapes)
        id_to_idx = {sh["id"]: idx for idx, sh in enumerate(shapes)}
        adj: list[set[int]] = [set() for _ in range(n)]
        indeg = [0] * n
        layer_containment = 0
        layer_explicit = 0

        def add_edge(u: int, v: int, kind: str) -> None:
            nonlocal layer_containment, layer_explicit
            if u == v or v in adj[u]:
                return
            adj[u].add(v)
            indeg[v] += 1
            if kind == "containment":
                layer_containment += 1
            else:
                layer_explicit += 1

        # 1. Explicit intra-layer constraints
        for idx, sh in enumerate(shapes):
            for other_id in sh.get("above", ()):
                if other_id in id_to_idx:
                    add_edge(id_to_idx[other_id], idx, "explicit")
            for other_id in sh.get("below", ()):
                if other_id in id_to_idx:
                    add_edge(idx, id_to_idx[other_id], "explicit")

        # 2. Geometric containment constraints (larger outer polygon strictly below contained inner polygon)
        polys = [sh.get("points") or sh.get("hull") for sh in shapes]
        bboxes = [polygon_bbox(p) if p else None for p in polys]
        for i in range(n):
            pi, bi = polys[i], bboxes[i]
            if not pi or not bi:
                continue
            ai = shapes[i]["area"]
            for j in range(n):
                if i == j:
                    continue
                pj, bj = polys[j], bboxes[j]
                if not pj or not bj:
                    continue
                aj = shapes[j]["area"]
                if ai <= aj * 1.02:
                    continue
                # Fast bbox containment pre-check (allow tiny bleed margin)
                if bj[0] < bi[0] - 2.0 or bj[1] < bi[1] - 2.0 or bj[2] > bi[2] + 2.0 or bj[3] > bi[3] + 2.0:
                    continue
                if containment_ratio(pi, pj) >= containment_threshold:
                    add_edge(i, j, "containment")

        # 3. Deterministic topological sort (prefer larger area first when unconstrained)
        remaining = set(range(n))
        order: list[int] = []
        while remaining:
            ready = [idx for idx in remaining if indeg[idx] == 0]
            if not ready:
                # Cycle detected: break deterministically at largest-area remaining node
                pick = max(remaining, key=lambda idx: (shapes[idx]["area"], -idx))
                cycle_breaks.append({"layer_id": layer["id"], "shape_id": shapes[pick]["id"]})
            else:
                pick = max(ready, key=lambda idx: (shapes[idx]["area"], -idx))
            order.append(pick)
            remaining.remove(pick)
            for nxt in adj[pick]:
                indeg[nxt] -= 1

        ordered_shapes = [copy.deepcopy(shapes[idx]) for idx in order]
        v_count = sum(len(sh.get("points") or sh.get("hull") or ()) for sh in ordered_shapes)
        total_shapes += len(ordered_shapes)
        total_vertices += v_count
        total_containment_edges += layer_containment
        total_explicit_edges += layer_explicit
        per_layer_stats.append({
            "id": layer["id"],
            "name": layer["name"],
            "z_index": layer["z_index"],
            "shape_count": len(ordered_shapes),
            "vertex_count": v_count,
            "containment_edges": layer_containment,
            "explicit_edges": layer_explicit,
        })
        ordered_layers.append({**layer, "shapes": ordered_shapes})

    out_scene = {**norm, "layers": ordered_layers}
    report = {
        "layer_count": len(ordered_layers),
        "total_shapes": total_shapes,
        "total_vertices": total_vertices,
        "containment_edges": total_containment_edges,
        "explicit_edges": total_explicit_edges,
        "cycle_breaks": cycle_breaks,
        "layers": per_layer_stats,
    }
    return out_scene, report


def _fmt(v: float) -> str:
    r = round(float(v), 2)
    if r == 0:
        return "0"
    return f"{r:.2f}".rstrip("0").rstrip(".")


def compile_layered_svg(
    scene: dict,
    *,
    mode: str = "composite",
    max_layer_index: int | None = None,
    explode_dx: float = 0.0,
    explode_dy: float = 0.0,
    wireframe_stroke: str = "#1B365D",
    wireframe_fill_opacity: float = 0.14,
) -> str:
    """Compile a solved LayeredPolygonScene into layered SVG for native PowerPoint <p:grpSp> lowering.

    Modes:
    - `composite`: standard full-opacity stacked artwork with bleed applied.
    - `progressive`: render layers `0..max_layer_index` inclusive (step-by-step build-up proof).
    - `exploded`: shift layer `k` by `(k * explode_dx, k * explode_dy)` to prove layer separation.
    - `wireframe`: translucent fills + crisp polygon outlines (mirrors Eric Zhu's `DISSASSEMBLED` view).
    """
    if mode not in {"composite", "progressive", "exploded", "wireframe"}:
        raise ValueError(f"unsupported compile mode {mode!r}")
    norm = validate_layered_scene(scene)
    vx, vy, vw, vh = norm["viewBox"]
    clip_box = (vx, vy, vx + vw, vy + vh)
    layers = norm["layers"]
    if mode == "progressive" and max_layer_index is not None:
        layers = layers[: max_layer_index + 1]

    out_vx, out_vy, out_vw, out_vh = vx, vy, vw, vh
    if mode == "exploded" and len(layers) > 1 and (abs(explode_dx) > 1e-6 or abs(explode_dy) > 1e-6):
        max_dx = (len(layers) - 1) * explode_dx
        max_dy = (len(layers) - 1) * explode_dy
        min_x = min(vx, vx + max_dx)
        min_y = min(vy, vy + max_dy)
        max_x = max(vx + vw, vx + vw + max_dx)
        max_y = max(vy + vh, vy + vh + max_dy)
        out_vx, out_vy, out_vw, out_vh = min_x, min_y, max_x - min_x, max_y - min_y

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_fmt(out_vx)} {_fmt(out_vy)} {_fmt(out_vw)} {_fmt(out_vh)}" '
        f'width="{_fmt(out_vw)}" height="{_fmt(out_vh)}">'
    ]
    for li, layer in enumerate(layers):
        lid = _xml_escape(layer["id"])
        lname = _xml_escape(layer["name"])
        dx = li * explode_dx if mode == "exploded" else 0.0
        dy = li * explode_dy if mode == "exploded" else 0.0
        xf = f' transform="translate({_fmt(dx)} {_fmt(dy)})"' if (abs(dx) > 1e-6 or abs(dy) > 1e-6) else ""
        lines.append(
            f'  <g id="{lid}" data-htr-layer="{lid}" data-pptx-object="group" data-pptx-shape-name="{lname}"{xf}>'
        )
        for sh in layer["shapes"]:
            sid = _xml_escape(sh["id"])
            sname = _xml_escape(sh["name"])
            fill = sh["fill"]
            stroke = sh["stroke"]
            sw = sh["stroke_width"]
            op = sh["opacity"]
            if sh["kind"] == "text":
                t_parts = [
                    f'id="{sid}"',
                    f'data-pptx-shape-name="{sname}"',
                    f'x="{_fmt(sh["x"])}"',
                    f'y="{_fmt(sh["y"])}"',
                    f'font-family="{_xml_escape(sh["font_family"])}"',
                    f'font-size="{_fmt(sh["font_size"])}"',
                    f'font-weight="{_xml_escape(sh["font_weight"])}"',
                    f'fill="{wireframe_stroke if mode == "wireframe" else fill}"',
                    f'text-anchor="{_xml_escape(sh["text_anchor"])}"',
                ]
                if sh.get("font_style") in {"italic", "oblique"}:
                    t_parts.append('font-style="italic"')
                if sh.get("dominant_baseline"):
                    t_parts.append(f'dominant-baseline="{_xml_escape(sh["dominant_baseline"])}"')
                if abs(sh.get("letter_spacing", 0.0)) > 1e-4:
                    t_parts.append(f'letter-spacing="{_fmt(sh["letter_spacing"])}"')
                if op < 0.999 and mode != "wireframe":
                    t_parts.append(f'fill-opacity="{_fmt(op)}"')
                if abs(sh.get("rotate_deg", 0.0)) >= 1e-3:
                    t_parts.append(
                        f'transform="rotate({_fmt(sh["rotate_deg"])} {_fmt(sh["x"])} {_fmt(sh["y"])})"'
                    )
                t_body = _xml_escape(sh["text"])
                lines.append(f'    <text {" ".join(t_parts)}>{t_body}</text>')
                continue
            if mode == "wireframe":
                stroke = wireframe_stroke
                sw = max(sw, 0.85)
                op = min(op, wireframe_fill_opacity) if fill != "none" else 1.0
            style_parts = [f'id="{sid}"', f'data-pptx-shape-name="{sname}"', f'fill="{fill}"']
            if fill != "none" and op < 0.999:
                style_parts.append(f'fill-opacity="{_fmt(op)}"')
            if stroke != "none" and sw > 0:
                style_parts.append(f'stroke="{stroke}"')
                style_parts.append(f'stroke-width="{_fmt(sw)}"')
                style_parts.append('stroke-linecap="round"')
                style_parts.append('stroke-linejoin="round"')
            else:
                style_parts.append('stroke="none"')
            attrs = " ".join(style_parts)
            if sh["kind"] == "polygon":
                pts = sh["points"]
                if sh["bleed_px"] > 0 and mode != "wireframe":
                    pts = apply_seam_bleed(pts, sh["bleed_px"], clip_box=clip_box)
                cfit = sh.get("curve_fit")
                if cfit:
                    import presentation_curve_fit as pcf
                    cf_opts = cfit if isinstance(cfit, dict) else {}
                    fitted = pcf.fit_cubic_bezier_path(pts, closed=True, **cf_opts)
                    d_esc = _xml_escape(fitted["d"])
                    lines.append(f'    <path {attrs} d="{d_esc}"/>')
                else:
                    pts_str = " ".join(f"{_fmt(px)},{_fmt(py)}" for px, py in pts)
                    lines.append(f'    <polygon {attrs} points="{pts_str}"/>')
            else:
                d_esc = _xml_escape(sh["d"])
                lines.append(f'    <path {attrs} d="{d_esc}"/>')
        lines.append("  </g>")
    lines.append("</svg>")
    return "\n".join(lines)
