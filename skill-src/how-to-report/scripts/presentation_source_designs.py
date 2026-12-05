"""Derive editable, solid-colour designs from the retained imported diagrams.

The source paths and topology remain fixed. This is affine source anchoring and
measured typography, not semantic reflow. Retained variants are copied unchanged;
user-withdrawn definitions and assets are removed from the installed library.
Raster replacement decisions must be supplied explicitly by digest.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from report_ppt import (DEFAULT_TEMPLATE, ENGINE_SCRIPTS, TemplateInputError,
                        SKILL_ROOT, copy_template, load_template, render_page, write_json)
from presentation_library import profile_identity, profile_path
from presentation_palette import apply_palette, contrast_ratio, describe_palette
from presentation_typography import measure_text_block, resolve_text_style

VERSION = "0.1"
ALGORITHM = "source-anchor-solid-measured-v1"
SOURCE_FAMILIES = ("source-house", "source-architecture", "source-spatial", "source-circular")
SVG = "http://www.w3.org/2000/svg"
POLICY = SKILL_ROOT / "assets/design-system/source-designs.json"


def _default_replacements():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    replacements = copy.deepcopy(policy["raster_replacements"])
    for decision in replacements.values():
        if decision.get("action") == "reviewed-vector":
            decision["path"] = str(SKILL_ROOT / decision["path"])
    return replacements


def withdrawn_source_designs():
    return copy.deepcopy(json.loads(POLICY.read_text(encoding="utf-8")).get("withdrawn", []))


def _require_active(identifier):
    if any(record["id"] == identifier for record in withdrawn_source_designs()):
        raise TemplateInputError(f"{identifier}: withdrawn by user request and removed from the installed template library; choose an active design")


def _tag(node):
    return node.tag.rsplit("}", 1)[-1]


def source_design_catalog(*, template_root=DEFAULT_TEMPLATE):
    _, catalog, _ = load_template(template_root)
    withdrawn={record["id"] for record in withdrawn_source_designs()}
    return [{"id": f"design.{fid}/{vid}", "family": fid, "variant": vid,
             "source_id": f"template.{fid}/{vid}", "source_page_id": variant["source_id"], "label": variant["label"],
             "derivation_method": "source-anchor",
             "description": variant["description"], "preservation": variant["preservation"],
             "fields": len(variant["fields"]), "geometry": "fixed source topology; measured affine anchors",
             "block_capability": {"supported": True, "renderer": "source-region", "native_editable": True,
                                  "fixed": ["source topology", "field count", "connections"],
                                  "minimum_font_pt": 9, "body_font_pt": 14,
                                  "minimum_size": "content-dependent; exact envelope and overlap checks at allocated parent frame",
                                  "reference_body_px": [1184,528]},
             "limits": "Fixed node count, relationships and source field capacities; no automatic pagination/reflow."}
            for fid in SOURCE_FAMILIES if fid in catalog["families"]
            for vid, variant in catalog["families"][fid]["variants"].items()
            if not variant.get("derived_source_design") and f"design.{fid}/{vid}" not in withdrawn]


def _hex(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", value):
        return None
    value = value[1:]
    return "#" + ("".join(ch * 2 for ch in value) if len(value) == 3 else value).upper()


def _rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def _nearest_slot(color, original):
    rgb = _rgb(color)
    return min(original, key=lambda slot: sum((a - b) ** 2 for a, b in zip(rgb, _rgb(original[slot]))))


def _inline_style(root):
    classes = {}
    for node in root.iter():
        if _tag(node) == "style":
            for name, body in re.findall(r"\.([\w-]+)\s*\{([^}]+)\}", node.text or ""):
                classes[name] = dict(re.findall(r"([\w-]+)\s*:\s*([^;]+)", body))
    for node in root.iter():
        for cls in node.get("class", "").split():
            for key, value in classes.get(cls, {}).items():
                node.set(key, value.strip())
        for key, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", node.get("style", "")):
            node.set(key, value.strip())
        node.attrib.pop("class", None)
        node.attrib.pop("style", None)
    for parent in root.iter():
        for child in list(parent):
            if _tag(child) == "style":
                parent.remove(child)


def _solid_geometry(root, old_slots, tokens, counts):
    """Resolve theme slots, then replace each gradient by one registered slot."""
    _inline_style(root)
    slots = tokens["theme"]["slots"]
    gradients = {}
    for node in root.iter():
        if _tag(node) in {"linearGradient", "radialGradient"}:
            candidates = [stop.get("data-htr-stop-color") or
                          _nearest_slot(_hex(stop.get("stop-color")) or old_slots["accent2"], old_slots)
                          for stop in node if _tag(stop) == "stop"]
            # Keep one actual theme colour; no synthetic interpolation or fade.
            gradients[node.get("id")] = candidates[len(candidates) // 2] if candidates else "accent2"
    counts["gradient_definitions_replaced"] += len(gradients)
    for node in root.iter():
        gradient_face = False
        for attribute in ("fill", "stroke", "stop-color"):
            value = node.get(attribute)
            slot = node.get("data-htr-" + attribute)
            match = re.fullmatch(r"url\(#([^)]+)\)", value or "")
            if match and match[1] in gradients:
                slot = gradients[match[1]]
                counts["gradient_references_replaced"] += 1
                gradient_face = gradient_face or attribute == "fill"
            elif not slot and _hex(value):
                slot = _nearest_slot(_hex(value), old_slots)
            if slot:
                node.set(attribute, slots[slot])
                node.set("data-htr-" + attribute, slot)
        if gradient_face and node.get("stroke") in (None, "none") and (
                _tag(node) in {"rect", "circle", "ellipse", "polygon"} or
                _tag(node) == "path" and node.get("d", "").strip().upper().endswith("Z")):
            # A gradient used to distinguish adjacent source faces. After
            # replacing it with solid theme ink, preserve that boundary with
            # the registered hairline instead of letting equal fills merge.
            node.set("stroke", slots["accent4"])
            node.set("data-htr-stroke", "accent4")
            node.set("stroke-width", str(tokens["line"]["hairline"]))
            counts["solid_face_boundaries"] += 1
        if node.get("stroke") not in (None, "none"):
            width = float(node.get("stroke-width", "1"))
            if width > 0:
                node.set("stroke-width", str(tokens["line"]["hairline"] if width <= 1.5 else
                                              tokens["line"]["divider"] if width <= 3 else tokens["line"]["connector"]))
                node.set("stroke-linejoin", "round")
                counts["strokes_normalized"] += 1
        # Opacity is retained for actual overlapping planes; gradient fades and
        # raster glows are removed separately, without destroying geometry.
    for parent in root.iter():
        for child in list(parent):
            if _tag(child) in {"linearGradient", "radialGradient"}:
                parent.remove(child)


def _place_vector(image, vector):
    """Inline a source SVG image as native paths using its exact viewport map."""
    view = [float(v) for v in re.split(r"[ ,]+", vector.get("viewBox", "").strip()) if v]
    if len(view) != 4:
        view = [0, 0, float(vector.get("width", "1")), float(vector.get("height", "1"))]
    x, y = float(image.get("x", "0")), float(image.get("y", "0"))
    width, height = float(image.get("width", "1")), float(image.get("height", "1"))
    sx, sy = width / view[2], height / view[3]
    attrs = {key: value for key, value in image.attrib.items()
             if key not in {"href", "{http://www.w3.org/1999/xlink}href", "x", "y", "width", "height", "preserveAspectRatio"}}
    attrs["transform"] = (image.get("transform", "") +
                          f" matrix({sx} 0 0 {sy} {x - view[0] * sx} {y - view[1] * sy})").strip()
    group = ET.Element(f"{{{SVG}}}g", attrs)
    for key in ("fill", "stroke", "stroke-width"):
        if vector.get(key) is not None:
            group.set(key, vector.get(key))
    group.extend(copy.deepcopy(list(vector)))
    return group


def _replace_images(root, template_root, replacements, old_slots, tokens, counts):
    decisions = []
    for parent in list(root.iter()):
        for index, child in enumerate(list(parent)):
            if _tag(child) != "image":
                continue
            href = child.get("href", child.get("{http://www.w3.org/1999/xlink}href", ""))
            if not href.startswith("data:image/") or ";base64," not in href:
                raise TemplateInputError("Source design images must be embedded and explicitly traceable")
            raw = base64.b64decode(href.split(",", 1)[1], validate=True)
            digest = hashlib.sha256(raw).hexdigest()
            record = {"source_ref": child.get("data-htr-source-ref"), "sha256": digest}
            if href.startswith("data:image/svg+xml;"):
                vector = ET.fromstring(raw)
                _solid_geometry(vector, old_slots, tokens, counts)
                replacement = _place_vector(child, vector)
                record.update(action="inline-native-vector", reason="Preserve source vector geometry; apply registered tokens and remove gradients")
                counts["embedded_vectors_inlined"] += 1
            else:
                decision = replacements.get(digest)
                if not isinstance(decision, dict) or not decision.get("reason"):
                    raise TemplateInputError(f"Raster source {digest}: provide reviewed replacement and reason; no hidden image gradients may remain")
                record.update(copy.deepcopy(decision))
                kind = decision.get("action")
                if kind == "remove-decoration":
                    replacement = None
                elif kind == "solid-panel":
                    replacement = ET.Element(f"{{{SVG}}}rect", {key: child.get(key, "0") for key in ("x", "y", "width", "height")})
                    replacement.set("fill", tokens["theme"]["slots"]["accent2"])
                    replacement.set("data-htr-fill", "accent2")
                    if child.get("transform"):
                        replacement.set("transform", child.get("transform"))
                elif kind == "registered-icon":
                    icons = json.loads((template_root / "icons/catalog.json").read_text(encoding="utf-8"))
                    key = decision.get("icon")
                    if key not in icons:
                        raise TemplateInputError(f"Unknown source replacement icon {key!r}")
                    vector = ET.parse(template_root / "icons" / icons[key]["file"]).getroot()
                    for node in vector.iter():
                        for attr in ("fill", "stroke"):
                            if node.get(attr) not in (None, "none"):
                                node.set(attr, tokens["theme"]["slots"]["accent2"])
                                node.set("data-htr-" + attr, "accent2")
                    replacement = _place_vector(child, vector)
                elif kind == "reviewed-vector":
                    # A separately reviewed local SVG is data, not arbitrary code.
                    path = Path(decision.get("path", "")).resolve()
                    vector = ET.parse(path).getroot()
                    _solid_geometry(vector, old_slots, tokens, counts)
                    replacement = _place_vector(child, vector)
                    record["replacement_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                else:
                    raise TemplateInputError(f"Unsupported raster replacement action {kind!r}")
                counts["raster_replacements"] += 1
            position = list(parent).index(child)
            parent.remove(child)
            if replacement is not None:
                parent.insert(position, replacement)
            decisions.append(record)
    return decisions


def _semantic_role(field, override=None):
    """Keep long source prose as body; diagram labels remain separate roles."""
    if override is not None:
        if override not in {"body", "heading", "compactBody", "label", "labelStrong", "dataCaption", "diagramMicro"}:
            raise TemplateInputError(f"Unsupported source design field role: {override!r}")
        return override, "explicit reviewed semantic role"
    source = field["source_text"].strip()
    prose = len(source) >= 24 or len(source) >= 14 and bool(re.search(r"[。；，！？：]", source))
    if prose:
        return "body", "source field contains explanatory prose; 14pt body floor"
    role = {"heading": "heading", "body": "body", "compactBody": "compactBody", "caption": "label",
            "diagramCompact": "label", "diagramMicro": "diagramMicro", "metric": "heading"}[field["font_role"]]
    if field["color_role"] == "surface" and role == "label":
        role = "labelStrong"
    return role, "short source node/table/axis label; preserve hierarchy from source role"


def _paint_regions(root, transform):
    """Flatten source paths for background sampling, using runtime SVG parsing.

    This affects ink selection only; the actual editable curves are untouched.
    Cubics use 16 subdivisions and circles 64 samples. Paint order and opacity
    are preserved; clipping/effects are recorded as a review limitation.
    """
    from svg_to_pptx.drawingml.paths import parse_svg_path, svg_path_to_absolute, normalize_path_commands
    from svg_to_pptx.drawingml.utils import matrix_multiply, parse_transform_matrix, transform_point
    regions = []
    def visit(node, matrix, fill="none", opacity=1):
        if _tag(node) in {"defs", "clipPath", "mask", "style"}:
            return
        matrix = matrix_multiply(matrix, parse_transform_matrix(node.get("transform", "")))
        fill = node.get("fill", fill)
        opacity *= float(node.get("opacity", 1))
        alpha = opacity * float(node.get("fill-opacity", 1))
        tag, contours = _tag(node), []
        if _hex(fill) and alpha > 0:
            if tag == "path":
                commands = normalize_path_commands(svg_path_to_absolute(parse_svg_path(node.get("d", ""))))
                current, start = (0, 0), (0, 0)
                for command in commands:
                    values = command.args
                    if command.cmd == "M":
                        current = start = tuple(values)
                        contours.append([current])
                    elif command.cmd == "L":
                        current = tuple(values)
                        contours[-1].append(current)
                    elif command.cmd == "C":
                        p0, p1, p2, p3 = current, values[:2], values[2:4], values[4:]
                        for step in range(1, 17):
                            t = step / 16
                            contours[-1].append(tuple((1-t)**3*p0[k]+3*(1-t)**2*t*p1[k]+3*(1-t)*t*t*p2[k]+t**3*p3[k] for k in (0,1)))
                        current = tuple(p3)
                    elif command.cmd == "Z":
                        contours[-1].append(start)
                        current = start
            elif tag == "rect":
                x,y,w,h = (float(node.get(k,0)) for k in ("x","y","width","height"))
                contours = [[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]]
            elif tag in {"circle", "ellipse"}:
                x,y = float(node.get("cx",0)),float(node.get("cy",0))
                rx,ry = float(node.get("rx",node.get("r",0))),float(node.get("ry",node.get("r",0)))
                contours = [[(x+rx*math.cos(t*math.tau/64), y+ry*math.sin(t*math.tau/64)) for t in range(64)]]
            elif tag in {"polygon", "polyline"}:
                values = [float(v) for v in re.split(r"[ ,]+",node.get("points", "").strip()) if v]
                contours = [list(zip(values[::2],values[1::2]))]
            if contours:
                contours = [[transform_point(matrix,*point) for point in contour] for contour in contours]
                points = [p for contour in contours for p in contour]
                regions.append((min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points),
                                contours,_hex(fill),alpha,node.get("fill-rule","nonzero")))
        for child in node:
            visit(child, matrix, fill, opacity)
    visit(root, tuple(transform))
    return regions


def _background_at(regions, x, y):
    rgb = (255,255,255)
    for left,top,right,bottom,contours,color,alpha,rule in regions:
        if not left <= x <= right or not top <= y <= bottom:
            continue
        winding = crossings = 0
        for contour in contours:
            for first,second in zip(contour,contour[1:]+contour[:1]):
                ax,ay = first; bx,by = second
                if (ay > y) != (by > y) and x < ax + (y-ay)*(bx-ax)/(by-ay):
                    crossings += 1
                    winding += 1 if by > ay else -1
        if (crossings % 2 if rule == "evenodd" else winding != 0):
            rgb = tuple(round(a*(1-alpha)+b*alpha) for a,b in zip(rgb,_rgb(color)))
    return "#"+"".join(f"{v:02X}" for v in rgb)


def _resolve_ink(variant, records, content, tokens, tree):
    from text_measure import wrap_text
    from svg_to_pptx.drawingml.text_baseline import drawingml_text_baseline_offset
    regions = _paint_regions(tree.getroot(),variant["source_transform"])
    slots = tokens["theme"]["slots"]
    for record in records:
        field=variant["fields"][record["field"]]
        if field.get("source_visibility") == "hidden-duplicate":
            # Imported masters can contain white-on-white duplicate carriers.
            # Preserve that explicit source decision instead of reviving a second label.
            record["ink"]={"role":field["color_role"],"method":"preserved explicit invisible source duplicate",
                           "visible_source_ref":field.get("visible_source_ref")}
            continue
        style=resolve_text_style(tokens,field["font_role"])
        x,y,w,h=field["frame"]
        measured=measure_text_block(content["nodes"][record["field"]],w,style,(wrap_text,drawingml_text_baseline_offset))
        offset=(h-measured["height"])/2 if field["vertical_anchor"]=="ctr" else 0
        width=measured["widths"][0]
        px=x+width/2 if field["align"]=="start" else x+w-width/2 if field["align"]=="end" else x+w/2
        py=y+offset+measured["baselines"][0]-style["font_size"]*.35
        background=_background_at(regions,px,py)
        original=field["color_role"]
        original_color=slots[tokens["color"]["roles"].get(original,original)]
        role=original if contrast_ratio(original_color,background)>=4.5 else max(("text","surface"),key=lambda r: contrast_ratio(slots[tokens["color"]["roles"][r]],background))
        field["color_role"]=role
        record["ink"]={"role":role,"background_sample":background,"contrast":round(contrast_ratio(slots[tokens["color"]["roles"].get(role,role)],background),3),
                        "method":"first-line centre against ordered source fills; flattened curves for ink sampling only"}


def _design_fields(variant, content, tokens, overrides, padding, target_frame=None):
    if str(ENGINE_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(ENGINE_SCRIPTS))
    from text_measure import measure_text, text_box, wrap_text
    from svg_to_pptx.drawingml.text_baseline import drawingml_text_baseline_offset
    sx, sy, sw, sh = tokens["body"]["frame"]
    bx, by, bw, bh = target_frame or tokens["body"]["frame"]
    # Re-anchor the complete existing normalized diagram, including source field
    # corrections. One affine map preserves every relationship and shared edge.
    scale = min((bw - 2 * padding) / sw, (bh - 2 * padding) / sh)
    if scale <= 0:
        raise TemplateInputError("Source region frame is smaller than its required inset")
    tx, ty = bx + (bw - sw * scale) / 2 - sx * scale, by + (bh - sh * scale) / 2 - sy * scale
    old = variant["source_transform"]
    variant["source_transform"] = [old[0] * scale, old[1] * scale, old[2] * scale, old[3] * scale,
                                   old[4] * scale + tx, old[5] * scale + ty]
    def frame_map(frame):
        x, y, w, h = frame
        return [x * scale + tx, y * scale + ty, w * scale, h * scale]
    for slots in (variant.get("image_slots", {}), variant.get("chart_slots", {})):
        for slot in slots.values():
            slot["frame"] = frame_map(slot["frame"])
    records = []
    for key, field in variant["fields"].items():
        original = copy.deepcopy(field)
        role, reason = _semantic_role(field, overrides.get(key))
        field["font_role"] = role
        x, y, width, height = frame_map(field["frame"])
        style = resolve_text_style(tokens, role)
        units = re.findall(r"[A-Za-z0-9_@./-]+|[^\s]", content["nodes"][key])
        minimum_width = max((measure_text(unit, size=style["font_size"], family=style["font_family"], weight=str(style["weight"])) for unit in units), default=0) + .1
        if minimum_width > width:
            # Expand the source carrier symmetrically; never solve a narrow
            # label by shrinking the declared role's type size.
            x -= (minimum_width - width) / 2
            width = minimum_width
            x = max(bx, min(x, bx + bw - width))
        try:
            layout = measure_text_block(content["nodes"][key], width, style, (wrap_text, drawingml_text_baseline_offset))
        except ValueError as exc:
            raise TemplateInputError(f"{variant['source_id']}/{key}: {role} text cannot fit source width {width:.3f}px: {content['nodes'][key]!r}: {exc}") from exc
        envelope = text_box(x=0, baseline_y=layout["baselines"][-1], size=style["font_size"], lines=1,
                            dy=style["font_size"] * style["line_height"], width=max(layout["widths"]), anchor="start")
        descent = max(0, envelope["bottom"] - layout["height"])
        anchor = field.get("vertical_anchor", "t")
        if anchor == "b":
            anchor = "ctr"  # A bottom anchor cannot absorb visible descent without a bottom inset.
        required = layout["height"] + descent * (2 if anchor == "ctr" else 1)
        new_height = max(height, required + .05)
        if width > bw or new_height > bh:
            error = TemplateInputError(f"{variant['source_id']}/{key}: source region cannot contain {role} text at its declared font size")
            error.diagnostic = {"code": "source_region_text_capacity", "field": key, "required": [width, new_height], "available": [bw,bh]}
            raise error
        # Reserve envelope symmetrically around the original slot center.
        y -= (new_height - height) / 2
        y = max(by, min(y, by + bh - new_height))
        field.update(frame=[round(v, 6) for v in (x, y, width, new_height)], vertical_anchor=anchor)
        if field["color_role"] not in {"surface", "primary", "secondary", "tertiary"}:
            field["color_role"] = "text"
        field["design_semantics"] = {"role": role, "reason": reason, "minimum_pt": 14 if role == "body" else 9}
        records.append({"field": key, "source_ref": field["source_ref"], "role": role, "reason": reason,
                        "font_pt": style["font_size"] * .75, "original_frame": original["frame"],
                        "frame": field["frame"], "required_envelope_height": required,
                        "original_font_role": original["font_role"], "source_character_count": len(original["source_text"]),
                        "prototype_character_count": len(content["nodes"][key]), "source_max_length": field["max_length"],
                        "capacity_scope": "prototype measured; replacement content is remeasured and may fail"})
    return records, {"scale": scale, "translate": [tx, ty], "inset_px": padding}


def instantiate_source_design_block(request, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                                    profile="report-14pt", asset_root=None):
    """Return a normal grid block; the parent frame is measured at build time."""
    if not isinstance(request, dict) or request.get("design_block_version") != VERSION:
        raise TemplateInputError("design_block_version must be '0.1'")
    identifier = request.get("design")
    _require_active(identifier)
    record = next((record for record in source_design_catalog(template_root=template_root) if record["id"] == identifier),None)
    if record is None:
        raise TemplateInputError(f"Unknown source design {identifier!r}")
    block_id = request.get("id", record["source_page_id"])
    if not isinstance(block_id,str) or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.:-]*",block_id):
        raise TemplateInputError("Source design block requires a stable id")
    _, catalog, _ = load_template(template_root)
    variant=catalog["families"][record["family"]]["variants"][record["variant"]]
    content=copy.deepcopy(request.get("content",variant["prototype_content"]))
    provenance={"design_id":identifier,"method":"source-anchor","algorithm":ALGORITHM}
    element={"type":"component","component":"source-region","design":identifier,"content":content,
             "field_roles":copy.deepcopy(request.get("field_roles",{})),
             "metadata":{"template_design_source":provenance}}
    ratio=request.get("aspect_ratio",1184/528)
    if isinstance(ratio,bool) or not isinstance(ratio,(int,float)) or not math.isfinite(ratio) or ratio<=0:
        raise TemplateInputError("Source design block aspect_ratio must be finite and positive")
    if request.get("include_heading",True):
        block={"id":block_id,"layout":{"type":"column","align":"stretch","gap":12,"children":[
            {"id":block_id+"-title","type":"leaf","element":{"type":"text","text":content["title"],"role":"heading"}},
            {"id":block_id+"-source","type":"leaf","aspect_ratio":ratio,"element":element}]}}
        block["layout"]["metadata"]={"template_design_source":provenance}
        element.pop("metadata")
    else:
        block={"id":block_id,"aspect_ratio":ratio,"element":element}
    return block,{"algorithm":ALGORITHM,"design":identifier,"block_id":block_id,"frame_assignment":"parent computed layout",
                  "typography":"unchanged role sizes; no bitmap/whole-page scaling","capacity":"actual field envelopes and overlaps checked after parent frame assignment",
                  "minimum_font_pt":9,"body_font_pt":14,"fixed_topology":True}


def render_source_region(renderer, item):
    """Render native source atoms into an allocated region, retaining font sizes."""
    from report_ppt import Canvas, validate_document
    from report_ppt_source import render as render_source
    from presentation_svg import frame
    target=list(frame(item.get("frame"),item["id"],renderer.canvas))
    identifier=item.get("design")
    _require_active(identifier)
    record=next((record for record in source_design_catalog() if record["id"]==identifier),None)
    if record is None:
        raise TemplateInputError(f"{item['id']}: unknown source design {identifier!r}")
    root,catalog,old_tokens=load_template()
    family=catalog["families"][record["family"]]
    variant=copy.deepcopy(family["variants"][record["variant"]])
    content=copy.deepcopy(item.get("content",variant["prototype_content"]))
    parameters={"schema_version":1,"template_id":"business-blue-v1","pages":[{"id":"source-region","family":record["family"],"variant":record["variant"],"content":content}]}
    page=validate_document(parameters,catalog,root)["pages"][0]
    fields,affine=_design_fields(variant,content,renderer.tokens,item.get("field_roles",{}),0,target)
    tree=ET.parse(root/variant["geometry"])
    counts=Counter()
    _replace_images(tree.getroot(),root,_default_replacements(),old_tokens["theme"]["slots"],renderer.tokens,counts)
    _solid_geometry(tree.getroot(),old_tokens["theme"]["slots"],renderer.tokens,counts)
    _resolve_ink(variant,fields,content,renderer.tokens,tree)
    # Feed the existing source renderer a parsed in-memory tree through a tiny
    # canvas adapter; only its geometry input is substituted. Source rendering,
    # native text carriers and chart/image slots keep the existing code path.
    local_tokens=copy.deepcopy(renderer.tokens)
    local_tokens["body"]["frame"]=target
    canvas=Canvas(page,family,variant,local_tokens,root,1,renderer.asset_root)
    fixed_start,slot_start=len(canvas.fixed),len(canvas.slots)
    # source renderer reads variant.geometry with ET.parse; use the same public
    # renderer through a file-like input instead of writing a temporary asset.
    import io
    class GeometryRoot:
        def __truediv__(self, value):
            if value==variant["geometry"]:
                return io.BytesIO(ET.tostring(tree.getroot(),encoding="utf-8"))
            return root/value
    canvas.template_root=GeometryRoot()
    render_source(canvas)
    # Reject actual text collisions at this smaller allocation. Fixed source
    # topology cannot resolve them by silently reducing type or dropping fields.
    text_rectangles=[]
    from text_measure import text_box
    for binding in canvas.bindings[slot_start:]:
        field = variant["fields"].get(binding["field"].removeprefix("nodes."), {})
        if field.get("source_visibility") == "hidden-duplicate":
            continue
        style=binding["resolved_style"]
        x,y,w,h=binding["frame"]
        measured=measure_text_block(binding["text"],w,style,renderer.helpers)
        offset=(h-measured["height"])/2 if style["vertical_anchor"]=="middle" else 0
        for line_index,(width,baseline) in enumerate(zip(measured["widths"],measured["baselines"])):
            tx=x if style["align"]=="left" else x+w-width if style["align"]=="right" else x+(w-width)/2
            envelope=text_box(x=tx,baseline_y=y+offset+baseline,size=style["font_size"],lines=1,dy=style["font_size"]*style["line_height"],width=width,anchor="start")
            text_rectangles.append((binding["field"],envelope["x"],envelope["top"],envelope["x"]+envelope["width"],envelope["bottom"]))
    for index,first in enumerate(text_rectangles):
        for second in text_rectangles[index+1:]:
            if first[0]==second[0]:
                continue
            dx=min(first[3],second[3])-max(first[1],second[1]);dy=min(first[4],second[4])-max(first[2],second[2])
            if dx>1 and dy>1:
                error=TemplateInputError(f"{item['id']}: source region too small; {first[0]} and {second[0]} text envelopes overlap at fixed font sizes")
                error.diagnostic={"code":"source_region_text_overlap","object_id":item["id"],"fields":[first[0],second[0]],"overlap_px":[dx,dy],"frame":target,"resolution":"provide a larger region or choose a less dense source design"}
                raise error
    group=ET.Element(f"{{{SVG}}}g",{key:str(value) for key,value in renderer.identity(item).items()})
    group.extend(canvas.fixed[fixed_start:]+canvas.dynamic+canvas.slots[slot_start:])
    id_map={node.get("id"):item["id"]+"-"+node.get("id") for node in group.iter() if node.get("id") and node is not group}
    for node in group.iter():
        # A region is a normal page group, not a second slide Master/Layout.
        # Keep native carrier geometry but remove page-root structure metadata.
        node.attrib.pop("data-pptx-layer",None)
        for attribute in ("data-pptx-placeholder","data-pptx-idx","data-pptx-bounds"):
            node.attrib.pop(attribute,None)
        if _tag(node)=="text" and node.get("data-pptx-carrier"):
            node.attrib.pop("data-pptx-carrier")
            previous=None
            for span in node:
                baseline=float(span.attrib.pop("y"))
                span.set("dy","0" if previous is None else str(baseline-previous))
                previous=baseline
        if node.get("id") in id_map:
            node.set("id",id_map[node.get("id")])
        for key,value in list(node.attrib.items()):
            for old,new in id_map.items():
                value=value.replace(f"url(#{old})",f"url(#{new})")
                if value=="#"+old:
                    value="#"+new
            node.set(key,value)
    for binding in canvas.bindings[slot_start:]:
        renderer.mapping.append({"author_id":item["id"],"page_id":renderer.page["id"],"svg_id":id_map.get(binding["selector"],binding["selector"]),
                                 "kind":"source-region-text","frame":binding["frame"],"field":binding["field"],"source_ref":binding.get("source_ref"),
                                 "font_role":binding["font_role"],"source_design":identifier})
    group.set("data-pptx-bounds"," ".join(f"{value:g}" for value in target))
    renderer.assets.update(canvas.assets)
    return group


def derive_source_designs(request, *, output_template, template_root=DEFAULT_TEMPLATE):
    """Create an independent template copy, normal author and full derivation report.

    request.pages optionally selects records {family, variant, content?, field_roles?}.
    With no pages, all active source designs are selected. Geometry is computed from source anchors;
    content changes require rerunning this derivation, followed by normal build.
    """
    if not isinstance(request, dict) or request.get("source_design_version") != VERSION:
        raise TemplateInputError("source_design_version must be '0.1'")
    root, catalog, old_tokens = load_template(template_root)
    _, _, tokens = load_template(root, profile_path("report-14pt"))
    tokens = apply_palette(tokens, request.get("palette_id", "classic"))
    palette = describe_palette(request.get("palette_id", "classic"))
    pages = request.get("pages") or [{"family": r["family"], "variant": r["variant"]} for r in source_design_catalog(template_root=root)]
    replacements = {**_default_replacements(), **request.get("raster_replacements", {})}
    output = Path(output_template).resolve()
    copy_template(root, output)
    geometry_dir = output / "templates/source-design-geometry"
    geometry_dir.mkdir()
    report = {"algorithm": ALGORITHM, "version": VERSION, "profile": profile_identity(), "palette_id": palette["id"],
              "capability": "affine source anchors, fixed topology and cardinality; measured text with explicit role floors",
              "limitations": ["No arbitrary topology reflow or automatic pagination", "Prototype content does not certify maximum-length content",
                              "Native export and visual review remain required after normal computed build"], "pages": []}
    author = {"schema_version": "0.1", "project_id": request.get("project_id", "source128-designed"), "revision": 1,
              "brief": {"synthetic": True, "design_profile": profile_identity(), "palette_id": palette["id"],
                        "source_design": {"algorithm": ALGORITHM, "template_copy": str(output)}},
              "sources": [], "facts": {}, "pages": []}
    used_ids = set()
    for page_request in pages:
        fid, vid = page_request["family"], page_request["variant"]
        _require_active(f"design.{fid}/{vid}")
        if fid not in SOURCE_FAMILIES or vid not in catalog["families"][fid]["variants"]:
            raise TemplateInputError(f"Unknown source design {fid}/{vid}")
        original = catalog["families"][fid]["variants"][vid]
        variant = copy.deepcopy(original)
        source_id = original["source_id"]
        page_id = page_request.get("id", source_id)
        if not isinstance(page_id, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", page_id) or page_id in used_ids:
            raise TemplateInputError(f"Invalid or duplicate source design page id {page_id!r}")
        used_ids.add(page_id)
        suffix = hashlib.sha256(page_id.encode("utf-8")).hexdigest()[:8]
        content = copy.deepcopy(page_request.get("content", original["prototype_content"]))
        fields, affine = _design_fields(variant, content, tokens, page_request.get("field_roles", {}), 8)
        tree = ET.parse(root / original["geometry"])
        counts = Counter()
        images = _replace_images(tree.getroot(), root, replacements, old_tokens["theme"]["slots"], tokens, counts)
        _solid_geometry(tree.getroot(), old_tokens["theme"]["slots"], tokens, counts)
        _resolve_ink(variant, fields, content, tokens, tree)
        residue = Counter(_tag(node) for node in tree.getroot().iter())
        if any(residue[k] for k in ("linearGradient", "radialGradient", "image")):
            raise TemplateInputError(f"{source_id}: unresolved gradient or image after derivation")
        geometry = geometry_dir / (source_id + "-" + suffix + ".svg")
        tree.write(geometry, encoding="utf-8", xml_declaration=True)
        derived_id = vid + "-designed-" + suffix
        variant.update(id=derived_id, geometry=str(geometry.relative_to(output)).replace("\\", "/"),
                       prototype="source-design-" + source_id + "-" + suffix + ".svg", layout_key="source-design-" + source_id + "-" + suffix,
                       prototype_content=content, label=original["label"] + " · 统一纯色版",
                       derived_source_design={"source_variant": vid, "algorithm": ALGORITHM, "affine": affine})
        catalog["families"][fid]["variants"][derived_id] = variant
        author["pages"].append({"id": page_id, "kind": "template", "job": page_request.get("job", original["description"]),
                                "template": {"family": fid, "variant": derived_id, "content": content},
                                "notes": original["preservation"] + "；固定源拓扑；字段文字按当前内容重测。"})
        report["pages"].append({"id": page_id, "source_page_id": source_id, "source": f"{fid}/{vid}", "derived": f"{fid}/{derived_id}",
                                "source_page": original["source_page"], "source_geometry_sha256": hashlib.sha256((root / original["geometry"]).read_bytes()).hexdigest(),
                                "geometry_sha256": hashlib.sha256(geometry.read_bytes()).hexdigest(),
                                "keep_reason": original["preservation"], "description": original["description"],
                                "outer_layout_candidates": ["full-content-source-anchor", "source-anchor-with-inset"],
                                "selected_outer_layout": "source-anchor-with-inset", "affine": affine,
                                "internal_topology": "source paths, shape order and connections retained; no variable node count",
                                "changes": dict(counts), "image_decisions": images, "fields": fields,
                                "gradient_count": 0, "embedded_image_count": 0, "status": "derived; pending build and visual review"})
    write_json(output / "templates/page-catalog.json", catalog)
    # Real prototypes of only the new variants; retained assets are not refreshed.
    from report_ppt import validate_document
    for index, page in enumerate(author["pages"], 1):
        parameters = {"schema_version": 1, "template_id": "business-blue-v1", "pages": [{"id": page["id"], **page["template"]}]}
        normalized = validate_document(parameters, catalog, output)
        svg, bindings, assets = render_page(normalized["pages"][0], catalog, tokens, output, index)
        variant = catalog["families"][page["template"]["family"]]["variants"][page["template"]["variant"]]
        (output / "templates/prototypes" / variant["prototype"]).write_text(svg, encoding="utf-8")
    report["totals"] = {"pages": len(report["pages"]), "fields": sum(len(p["fields"]) for p in report["pages"]),
                        "changes": dict(sum((Counter(p["changes"]) for p in report["pages"]), Counter()))}
    write_json(output / "source-design-report.json", report)
    return author, report
