"""Explain the actual computed layout and paint order, without another solver.

Geometry uses SVG pixels (1 px = 0.75 native pt). Text wrapping remains the
shared DrawingML estimate. Optional host HarfBuzz measurements are observations,
never an implicit replacement for the portable build contract.
"""
from __future__ import annotations

import copy
from bisect import bisect_right
from functools import lru_cache
import heapq
import hashlib
import json
import math
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from time import perf_counter

from report_ppt import DEFAULT_TEMPLATE
from presentation_content_diagnostics import rectangle_union_area, _clip, _intersection

VERSION = "0.1"
IDENTITY = (1., 0., 0., 1., 0., 0.)
INHERITED = {"font-family", "font-size", "font-weight", "font-style", "text-anchor",
             "letter-spacing", "fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "visibility"}


def _rounded(value):
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rounded(item) for item in value]
    return round(value, 6) if isinstance(value, float) else value


def _box_union(boxes):
    boxes = [box for box in boxes if box is not None]
    if not boxes:
        return [0., 0., 0., 0.]
    x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return [x, y, max(b[0]+b[2] for b in boxes)-x, max(b[1]+b[3] for b in boxes)-y]


def _mapped(box, matrix):
    from svg_to_pptx.drawingml.utils import transform_point
    x, y, w, h = box
    points = [transform_point(matrix, a, b) for a, b in ((x, y), (x+w, y), (x+w, y+h), (x, y+h))]
    left, top = min(p[0] for p in points), min(p[1] for p in points)
    return [left, top, max(p[0] for p in points)-left, max(p[1] for p in points)-top]


def _axis_aligned(matrix):
    a, b, c, d = matrix[:4]
    return abs(b)+abs(c) < 1e-9 or abs(a)+abs(d) < 1e-9


@lru_cache(maxsize=1)
def _host_font_index():
    """Read named installed fonts; no installation/download or guessed fallback."""
    entries = []
    if os.name == "nt":
        import winreg
        for hive, base in ((winreg.HKEY_LOCAL_MACHINE, Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts"),
                           (winreg.HKEY_CURRENT_USER, Path(os.environ.get("LOCALAPPDATA", ""))/"Microsoft/Windows/Fonts")):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                    for index in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, index)
                        if isinstance(value, str):
                            path = Path(value)
                            entries.append((name, path if path.is_absolute() else base/path))
            except OSError:
                continue
    return tuple(entries)


class _FontSession:
    """Optional real-font shaping, cached only inside one measurement request."""
    def __init__(self):
        self.faces, self.results = {}, {}
        try:
            import uharfbuzz as hb
            from fontTools.ttLib import TTFont
            self.hb, self.ttfont = hb, TTFont
            self.unavailable = None
        except ImportError:
            self.unavailable = "optional uharfbuzz/fontTools unavailable; no host shaping result"

    def face(self, family, weight):
        key = family.casefold(), int(weight) >= 600
        if key in self.faces:
            return self.faces[key]
        candidates = []
        for name, path in _host_font_index():
            # Registry names contain a list for TTCs, plus a format suffix.
            clean = re.sub(r"\s*\([^)]*\)", "", name).casefold()
            if not any(part.strip().startswith(key[0]) for part in clean.split("&")) or not path.is_file():
                continue
            bold, italic = "bold" in clean, "italic" in clean or "oblique" in clean
            candidates.append((int(bold != key[1]) + 2*int(italic), str(path).casefold(), path))
        result = None
        for penalty, _, path in sorted(candidates):
            if penalty:
                continue  # Do not label a substituted weight as an exact face.
            try:
                payload = path.read_bytes()
                font = self.ttfont(path, fontNumber=0, lazy=True)
                # Registry TTC entries list several families. Only certify the
                # actual face we open, never a different face in the collection.
                names = {record.toUnicode().casefold() for record in font["name"].names
                         if record.nameID in {1, 16}}
                weight_class = font["OS/2"].usWeightClass if "OS/2" in font else None
                italic_face = bool(font["head"].macStyle & 2) if "head" in font else True
                if key[0] not in names or weight_class is None or (weight_class >= 600) != key[1] or italic_face:
                    font.close()
                    continue
                cmap = font.getBestCmap() or {}
                face = self.hb.Face(payload, 0)
                hbfont = self.hb.Font(face)
                hbfont.scale = (face.upem, face.upem)
                self.hb.ot_font_set_funcs(hbfont)
                result = {"font": hbfont, "upem": face.upem, "cmap": set(cmap),
                          "provenance": {"requested_family": family, "path": str(path.resolve()),
                              "sha256": hashlib.sha256(payload).hexdigest(), "face_index": 0,
                              "weight": 700 if key[1] else 400}}
                font.close()
                break
            except (OSError, ValueError, KeyError):
                continue
        self.faces[key] = result
        return result

    def shape(self, text, family, size, weight=400, font_style="normal"):
        if font_style not in {"normal", ""}:
            return {"status": "unavailable", "reason": "italic/oblique host face resolution is not implemented"}
        key = text, family, size, weight
        if key in self.results:
            return copy.deepcopy(self.results[key])
        if self.unavailable:
            return {"status": "unavailable", "reason": self.unavailable}
        from svg_to_pptx.drawingml.utils import split_project_text_clusters
        faces = [self.face(name.strip().strip("'\""), weight) for name in family.split(",")]
        faces = [face for face in faces if face is not None]
        segments, missing = [], []
        for cluster in split_project_text_clusters(text):
            face = next((f for f in faces if all(ord(c) in f["cmap"] or c in "\u200c\u200d" for c in cluster)), None)
            if face is None:
                missing.append(cluster)
                continue
            if segments and segments[-1][0] is face:
                segments[-1][1] += cluster
            else:
                segments.append([face, cluster])
        if missing:
            return {"status": "unavailable", "reason": "requested installed font stack lacks resolved glyphs",
                    "missing_clusters": missing, "resolved_fonts": [f["provenance"] for f in faces]}
        advance, no_kern, glyphs, ink, provenance = 0., 0., [], [], []
        for face, value in segments:
            buffer = self.hb.Buffer()
            buffer.add_str(value)
            buffer.guess_segment_properties()
            self.hb.shape(face["font"], buffer, {"kern": True, "liga": True})
            scale, cursor = size/face["upem"], advance
            for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
                x, y = cursor+position.x_offset*scale, -position.y_offset*scale
                ext = face["font"].get_glyph_extents(info.codepoint)
                if ext:
                    ink.append([x+ext.x_bearing*scale, y-ext.y_bearing*scale,
                                ext.width*scale, -ext.height*scale])
                glyphs.append({"glyph_id": info.codepoint, "cluster": info.cluster,
                               "advance_px": position.x_advance*scale, "offset_px": [position.x_offset*scale, -position.y_offset*scale]})
                cursor += position.x_advance*scale
            advance = cursor
            comparison = self.hb.Buffer()
            comparison.add_str(value)
            comparison.guess_segment_properties()
            self.hb.shape(face["font"], comparison, {"kern": False, "liga": True})
            no_kern += sum(p.x_advance for p in comparison.glyph_positions)*scale
            provenance.append(face["provenance"])
        result = {"status": "measured", "engine": "HarfBuzz " + self.hb.__version__,
                  "advance_px": advance, "advance_without_kerning_px": no_kern,
                  "kerning_delta_px": advance-no_kern, "ink_bounds_relative_to_baseline": _box_union(ink),
                  "glyph_count": len(glyphs), "glyphs": glyphs[:512], "glyph_records_truncated": len(glyphs)>512,
                  "fonts": provenance, "used_for_layout": False,
                  "limits": "Requested installed font stack, TTC face 0; no paragraph BiDi, target-software fallback, hinting or raster pixel coverage guarantee."}
        self.results[key] = result
        return copy.deepcopy(result)


def _styles(node, inherited):
    style = {key: value for key, value in inherited.items() if key in INHERITED}
    style.update(node.attrib)
    for entry in node.get("style", "").split(";"):
        if ":" in entry:
            key, value = entry.split(":", 1)
            style[key.strip()] = value.strip()
    return style


def _line_advances(node, style, *, include_line=None):
    """Share saved lines and raw advances without measuring surplus frame width."""
    from svg_to_pptx.drawingml.elements import estimate_single_line_text_frame_width
    size = float(style.get("font-size", 16))
    y = float(node.get("y", 0))
    positioned = [child for child in node if child.tag.rsplit("}", 1)[-1] == "tspan" and
                  any(key in child.attrib for key in ("x", "y", "dy"))]
    line_nodes = [node]
    if positioned:
        # Source templates can put their first line directly in <text>, then
        # use positioned tspans for later lines. Preserve that first line and
        # all inline tails instead of counting only the positioned children.
        current_line = ET.Element("tspan", {"x": node.get("x", "0"), "y": node.get("y", "0")})
        current_line.text = node.text
        line_nodes = [current_line]
        for child in node:
            if child in positioned:
                current_line = copy.deepcopy(child)
                current_line.tail = None
                line_nodes.append(current_line)
                if child.tail:
                    tail = ET.SubElement(current_line, "tspan", {
                        "font-size": str(size), "font-family": style.get("font-family", "Arial"),
                        "font-weight": style.get("font-weight", "400"), "font-style": style.get("font-style", "normal")})
                    tail.text = child.tail
            else:
                current_line.append(copy.deepcopy(child))
    def collect(part, inherited, runs):
        local = _styles(part, inherited)

        def append_text(text):
            runs.append({"text": text, "font_size": float(local.get("font-size", size)),
                         "font_family": local.get("font-family", "Arial"),
                         "font_weight": local.get("font-weight", "400"),
                         "font_style": local.get("font-style", "normal")})

        if part.text:
            append_text(part.text)
        for nested in part:
            collect(nested, local, runs)
            if nested.tail:
                append_text(nested.tail)

    for child in line_nodes:
        current = _styles(child, style)
        x = float(child.get("x", node.get("x", 0)))
        if "y" in child.attrib:
            y = float(child.attrib["y"])
        else:
            y += float(child.get("dy", 0))
        runs = []
        collect(child, current, runs)
        value = "".join(run["text"] for run in runs)
        if not value.strip():
            continue
        anchor = current.get("text-anchor", "start")
        envelope_size = max(run["font_size"] for run in runs)
        if include_line is not None and not include_line(y, envelope_size):
            continue
        raw_width = estimate_single_line_text_frame_width(runs, include_headroom=False)
        yield {"text": value, "runs": runs, "baseline": [x, y], "font_size_px": envelope_size,
               "estimated_advance_px": raw_width}, anchor


def _text_lines(node, style):
    """Read the renderer's saved line breaks, including controlled group dy."""
    from svg_to_pptx.drawingml.elements import estimate_single_line_text_frame_width
    from text_measure import text_box
    lines = []
    for line, anchor in _line_advances(node, style):
        x, y = line["baseline"]
        envelope_size = line["font_size_px"]
        width = estimate_single_line_text_frame_width(line["runs"])
        envelope = text_box(x=x, baseline_y=y, size=envelope_size, lines=1, dy=envelope_size, width=width, anchor=anchor)
        lines.append({**line, "layout_advance_with_headroom_px": width,
                      "envelope": [envelope["x"], envelope["y"], envelope["width"], envelope["height"]]})
    return lines


def _paint_candidates(atoms, limit=100000):
    """AABB sweep broad phase with an explicit work budget for dense scenes."""
    ordered = sorted((atom["bounds"][0], atom["order"], atom["bounds"])
                     for atom in atoms if atom["bounds"] is not None)
    active, ending, pairs = {}, [], {}
    comparisons, intersections, truncated = 0, 0, False
    for left, index, box in ordered:
        while ending and ending[0][0] <= left:
            _, expired = heapq.heappop(ending)
            active.pop(expired, None)
        for previous, other in active.items():
            comparisons += 1
            if comparisons > limit:
                truncated = True
                break
            if box[1] < other[1]+other[3] and other[1] < box[1]+box[3]:
                below, above = sorted((index, previous))
                pairs.setdefault(below, []).append(above)
                intersections += 1
        if truncated:
            break
        active[index] = box
        heapq.heappush(ending, (box[0]+box[2], index))
    return pairs, {"algorithm": "x-axis sweep with y rejection", "broad_phase_comparisons": comparisons,
                   "intersecting_pairs": intersections, "comparison_limit": limit,
                   "truncated": truncated, "truncation_effect": "all uncovered visibility remains unknown" if truncated else None}


def measure_svg(svg, canvas, *, fonts=None):
    """Measure actual paint atoms. Unknown coverage is never treated as zero."""
    from presentation_svg import runtime_helpers
    runtime_helpers()
    from svg_to_pptx.drawingml.utils import matrix_multiply, parse_transform_matrix
    from svg_to_pptx.native_objects.marker_common import _element_local_bbox
    started = perf_counter()
    fonts = fonts or _FontSession()
    atoms, texts, unknown = [], [], []
    def visit(node, inherited, matrix, opacity, effects, owner):
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"defs", "metadata", "desc", "title", "clipPath", "mask", "filter", "style"}:
            return
        style = _styles(node, inherited)
        if style.get("display") == "none" or style.get("visibility") == "hidden":
            return
        if node.get("id") in {"engine-background", "page-background"} or node.get("data-pptx-layer") == "master":
            return
        opacity *= float(style.get("opacity", 1))
        matrix = matrix_multiply(matrix, parse_transform_matrix(node.get("transform", "")))
        effects = effects or any(style.get(key, "none") != "none" for key in ("clip-path", "mask", "filter"))
        owner = node.get("id", owner)
        if tag in {"svg", "g", "a"}:
            for child in node:
                visit(child, style, matrix, opacity, effects, owner)
            return
        if opacity == 0:
            return
        identifier = node.get("id") or f"{owner or 'anonymous'}--paint-{len(atoms)}"
        atom = {"id": identifier, "owner_id": owner, "order": len(atoms), "kind": tag, "opacity": opacity,
                "exact_opaque_rectangle": False, "bounds": None, "coverage": "unknown", "drawn_area_px2": None}
        if tag == "text":
            lines = _text_lines(node, style)
            for line in lines:
                line["envelope"] = _mapped(line["envelope"], matrix)
                line["shaping"] = [fonts.shape(run["text"], run["font_family"], run["font_size"],
                    700 if str(run.get("font_weight", "400")) in {"bold", "600", "700", "800", "900"} else 400,
                    run.get("font_style", "normal"))
                    for run in line["runs"]]
            atom.update(bounds=_box_union([line["envelope"] for line in lines]), coverage="estimated_text_envelope",
                        line_envelopes=[line["envelope"] for line in lines])
            texts.append({"id": identifier, "role": node.get("data-htr-text-role"), "lines": lines,
                          "line_count": len(lines), "resolved_style": json.loads(node.get("data-htr-resolved-style", "null")),
                          "measurement": "shared DrawingML glyph advance tables/cluster fallback plus safety headroom; no kerning in layout estimator"})
        else:
            local = _element_local_bbox(node)
            if local:
                atom["bounds"] = _mapped([local[0], local[1], local[2]-local[0], local[3]-local[1]], matrix)
            fill = style.get("fill", "black")
            solid = bool(re.fullmatch(r"#[0-9a-fA-F]{6}|black|white", fill))
            alpha = opacity*float(style.get("fill-opacity", 1))
            plain = tag == "rect" and not float(style.get("rx", 0)) and not float(style.get("ry", 0))
            if plain and solid and alpha == 1 and not effects and _axis_aligned(matrix):
                atom.update(exact_opaque_rectangle=True, coverage="exact_rectangle_fill")
                atom["drawn_area_px2"] = atom["bounds"][2]*atom["bounds"][3]
            elif tag in {"circle", "ellipse"} and solid and alpha == 1 and not effects:
                rx = float(style.get("r", style.get("rx", 0)))
                ry = float(style.get("r", style.get("ry", 0)))
                atom["drawn_area_px2"] = math.pi*rx*ry*abs(matrix[0]*matrix[3]-matrix[1]*matrix[2])
                atom["coverage"] = "analytic_ellipse_area; union/occlusion unknown"
            if atom["coverage"] == "unknown":
                atom["reason"] = "path/line/image coverage, rounded or rotated shape, alpha, unresolved fill or clipping/effect requires target rendering"
            if tag == "path":
                atom["bounds_method"] = "runtime command/control-point approximation; arcs may extend beyond it"
            stroke = style.get("stroke", "none")
            if stroke != "none" and float(style.get("stroke-width", 1)) > 0:
                atom["stroke_coverage"] = "unknown; fill area excludes stroke, joins, caps and markers"
        if effects or opacity < 1:
            atom["coverage"] = "unknown"
            atom["exact_opaque_rectangle"] = False
            atom["reason"] = "alpha/group compositing or clipping/effect; geometric envelope only"
        atoms.append(atom)
        if atom["coverage"] != "exact_rectangle_fill" or "stroke_coverage" in atom:
            unknown.append(identifier)
    visit(ET.fromstring(svg), {}, IDENTITY, 1., False, None)
    parsed = perf_counter()
    pairs, counters = _paint_candidates(atoms)
    searched = perf_counter()
    unbounded = [index for index, atom in enumerate(atoms)
                 if atom["bounds"] is None or atom["kind"] == "path" or "stroke_coverage" in atom]
    occlusion, overlaps = [], []
    for index, atom in enumerate(atoms):
        box = atom["bounds"]
        if box is None:
            atom["visible_area_px2"] = None
            continue
        opaque, uncertain = [], []
        first_unbounded = bisect_right(unbounded, index)
        unbounded_count = len(unbounded) - first_unbounded
        for other in sorted(pairs.get(index, [])):
            later = atoms[other]
            intersection = _intersection(box, later["bounds"])
            if later["exact_opaque_rectangle"]:
                opaque.append(intersection)
            else:
                uncertain.append(later["id"])
            if len(overlaps) < 1000:
                overlaps.append({"below": atom["id"], "above": later["id"], "intersection_bounds": intersection,
                                 "classification": "text_occlusion_candidate" if atom["kind"] == "text" else "paint_overlap",
                                 "intent": "not_inferred"})
        uncertain = list(dict.fromkeys(uncertain + [atoms[i]["id"]
            for i in unbounded[first_unbounded:first_unbounded+100]]))
        unresolved = bool(uncertain or unbounded_count or counters["truncated"])
        if atom["exact_opaque_rectangle"]:
            clipped = _clip(box, canvas)
            known_hidden = rectangle_union_area([_intersection(clipped, cover) for cover in opaque])
            upper = clipped[2]*clipped[3]-known_hidden
            atom["visible_area_px2"] = upper if not unresolved else None
            atom["visible_area_bounds_px2"] = [0., upper] if unresolved else [upper, upper]
        else:
            atom["visible_area_px2"] = None
        if atom["kind"] == "text":
            regions = [_clip(line, canvas) for line in atom["line_envelopes"]]
            area = rectangle_union_area(regions)
            hidden = rectangle_union_area([_intersection(line, cover) for line in regions for cover in opaque])
            # Only complete coverage of every conservative line envelope proves
            # hidden text. Partial envelope overlap does not prove glyph overlap.
            complete = area > 0 and hidden >= area-1e-6
            occlusion.append({"text_id": atom["id"], "status": "fully_occluded_by_known_opaque_rectangles" if complete else
                              "potential_partial_occlusion" if hidden else "unknown" if unresolved else "no_later_paint_overlap",
                              "line_envelope_area_px2": area, "known_cover_intersection_px2": hidden,
                              "uncertain_cover_ids": uncertain, "unbounded_later_objects": unbounded_count,
                              "candidate_search_truncated": counters["truncated"], "glyph_pixel_coverage": "not_measured"})
    exact = [_clip(a["bounds"], canvas) for a in atoms if a["exact_opaque_rectangle"]]
    envelopes = [_clip(a["bounds"], canvas) for a in atoms if a["bounds"] is not None]
    counters.update(paint_atoms=len(atoms), text_objects=len(texts), unknown_coverage_objects=len(unknown))
    return {"atoms": atoms, "text": texts, "counters": counters,
            "timings_ms": {"parse_geometry_text_shaping": (parsed-started)*1000,
                           "broad_phase": (searched-parsed)*1000, "coverage": (perf_counter()-searched)*1000,
                           "total": (perf_counter()-started)*1000}, "paint_footprint": {
                "exact_opaque_rectangle_union_px2": rectangle_union_area(exact),
                "estimated_envelope_union_px2": rectangle_union_area(envelopes),
                "all_drawn_area_px2": None if unknown else rectangle_union_area(exact),
                "unknown_coverage_ids": unknown, "bounds": _box_union(envelopes),
                "rule": "axis-aligned rectangle union, never sum of overlapping areas; envelope union is not ink area"},
            "text_occlusion": occlusion, "overlaps": overlaps, "overlap_records_limited_to": 1000,
            "limitations": ["Background/master canvas excluded from content occupancy.",
                "Text envelopes are shared runtime estimates, not glyph alpha masks; partial overlap is only a candidate.",
                "Arbitrary paths, strokes, images, alpha, masks and clipping do not have certified coverage.",
                "Paint order is actual SVG order; semantic intent/aesthetic quality is not inferred."]}


def _flow_report(page, layout_report, canvas):
    if not layout_report or "nodes" not in layout_report:
        return {"available": list(canvas), "required": None, "slack": None,
                "reason": "No persistent flow tree (template or saved recipe); paint geometry is still measured."}
    authored = {}
    def index(node):
        authored[node["id"]] = node
        for child in node.get("children", []):
            index(child)
    index(page["layout"])
    nodes = copy.deepcopy(layout_report["nodes"])
    for record in nodes:
        source = authored[record["id"]]
        children = [child for child in nodes if child.get("parent_id") == record["id"]]
        pad = record.get("effective_padding", [0, 0, 0, 0])
        gap = source.get("gap", 0)
        widths = [child["outer_frame"][2] for child in children]
        heights = [child["outer_frame"][3] for child in children]
        if record["type"] == "row":
            required_w, occupied_h = sum(widths)+gap*(len(children)-1)+pad[0]+pad[2], max(heights)+pad[1]+pad[3]
            equation = "width=sum(child outer widths)+gaps+horizontal padding; height=max(child outer heights)+vertical padding"
        elif record["type"] == "column":
            required_w, occupied_h = max(widths)+pad[0]+pad[2], sum(heights)+gap*(len(children)-1)+pad[1]+pad[3]
            equation = "width=max(child outer widths)+horizontal padding; height=sum(child outer heights)+gaps+vertical padding"
        elif record["type"] == "overlay":
            required_w, occupied_h = max(widths)+pad[0]+pad[2], max(heights)+pad[1]+pad[3]
            equation = "shared area: maximum child outer width and height plus padding"
        elif record["type"] == "grid":
            box = _box_union([child["outer_frame"] for child in children])
            required_w, occupied_h = box[2]+pad[0]+pad[2], box[3]+pad[1]+pad[3]
            equation = "track/span solver; union of placed child outer boxes plus padding, no double count of spanned tracks"
        else:
            required_w, occupied_h = record["frame"][2:]
            equation = "measured text/component envelope or declared shape aspect/dimension"
        required_h = occupied_h
        if record["type"] == "leaf" and ("measured_height" in record or "component_intrinsic" in record):
            required_h = record["minimum_height"]
        record.update(required=[required_w, required_h], available=record["frame"][2:],
                      slack=[record["frame"][2]-required_w, record["frame"][3]-required_h],
                      minimum_accepted_height=record["minimum_height"],
                      allocated_flow_footprint=[required_w, occupied_h], equation=equation)
    root_margin = nodes[0]["margin"]
    root_required = [nodes[0]["required"][0]+root_margin[0]+root_margin[2],
                     nodes[0]["required"][1]+root_margin[1]+root_margin[3]]
    return {"available": list(canvas), "nodes": nodes, "required": root_required,
            "slack": [canvas[i]-root_required[i] for i in range(2)],
            "measurement_scope": "flow footprint at solved child allocations; minimum_accepted_height is the solver lower bound; no global minimum-size search",
            "margin_contract": "nonnegative [left,top,right,bottom], outside content size; no collapsing; included in flow tracks and canvas bounds",
            "overlay_margin": "nonnegative margins inset each outer box inside the shared overlay area; paint order consumes no space"}


def measure_document(document, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                     page_ids=None, asset_root=None, geometry_policy="computed"):
    """Normal preflight + one observer over its successful solved/rendered page."""
    from presentation_preflight import preflight_document
    fonts = _FontSession()
    def observe(*, page, scene, svg, tokens, facts, layout_report, canvas):
        return _rounded({"units": "SVG px; area px²; native pt = px * 0.75",
                         "flow": _flow_report(page, layout_report, canvas),
                         "layers": measure_svg(svg, canvas, fonts=fonts)})
    report = preflight_document(document, template_root=template_root, tokens=tokens,
        page_ids=page_ids, asset_root=asset_root, geometry_policy=geometry_policy, page_observer=observe)
    report.update(measurement_version=VERSION,
                  scope="normal computed layout and render validation plus flow, actual SVG paint and optional host font measurements; no PPTX/Office export")
    return report
