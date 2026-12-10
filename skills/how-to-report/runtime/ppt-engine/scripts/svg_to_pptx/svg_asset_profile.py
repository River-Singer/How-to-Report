"""Bounded static illustration SVG profile. No file/network reads or rendering.

This is a product subset, not full SVG support or a visual-quality verdict.
Bounds include conservative curve control hulls and stroke/miter padding.
"""
from __future__ import annotations

import hashlib
import math
import re
from xml.etree import ElementTree as ET

from .drawingml.paths import parse_svg_path, parse_svg_points, svg_path_to_absolute, normalize_path_commands
from .drawingml.utils import parse_transform_matrix, matrix_multiply, transform_point
from .use_expander import expand_local_use_references

PROFILE = "htr-svg-static-0.1"
ILLUSTRATION_PROFILE = "htr-svg-illustration-0.2"
SVG = "http://www.w3.org/2000/svg"
LIMITS = {"bytes": 262144, "elements": 512, "depth": 20, "commands": 4096,
          "attributes": 24, "number": 1000000, "preview_edge": 1024}
ILLUSTRATION_LIMITS = {
    "bytes": 524288,
    "elements": 1500,
    "depth": 24,
    "commands": 12000,
    "attributes": 40,
    "number": 1000000,
    "preview_edge": 2048,
}
ILLUSTRATION_ALLOWED_TAGS = frozenset({
    "svg", "g", "defs", "symbol", "use", "title", "desc",
    "rect", "circle", "ellipse", "line", "polygon", "polyline", "path",
    "text", "tspan",
    "linearGradient", "radialGradient", "stop",
    "clipPath", "mask", "pattern", "marker", "style",
    "filter", "feGaussianBlur", "feOffset", "feFlood", "feComposite",
    "feMerge", "feMergeNode", "feDropShadow", "feColorMatrix",
})
ILLUSTRATION_FORBIDDEN_TAGS = frozenset({
    "script", "foreignObject", "iframe", "object", "embed", "audio", "video",
    "animate", "animateMotion", "animateTransform", "set", "handler", "image",
})
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?\Z")
STYLE = {"fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
         "stroke-miterlimit", "fill-rule", "fill-opacity", "stroke-opacity", "opacity"}
COMMON = {"id", "transform"} | STYLE
FIELDS = {
    "svg": {"viewBox", "width", "height", "preserveAspectRatio"}, "g": set(), "defs": set(),
    "symbol": {"viewBox", "preserveAspectRatio"}, "use": {"href", "x", "y", "width", "height"},
    "title": set(), "desc": set(), "rect": {"x", "y", "width", "height", "rx", "ry"},
    "circle": {"cx", "cy", "r"}, "ellipse": {"cx", "cy", "rx", "ry"},
    "line": {"x1", "y1", "x2", "y2"}, "polygon": {"points"}, "polyline": {"points"}, "path": {"d"},
}


def _fail(message):
    raise ValueError(f"{PROFILE}: {message}")


def _number(value):
    if not isinstance(value, str) or not NUMBER.fullmatch(value):
        _fail(f"invalid finite unitless number {value!r}")
    result = float(value)
    if not math.isfinite(result) or abs(result) > LIMITS["number"]:
        _fail("number exceeds finite profile bounds")
    return result


def _viewbox(text):
    pairs = parse_svg_points(text or "", min_points=2)
    if len(pairs) != 2:
        _fail("viewBox requires four numbers")
    values = tuple(v for pair in pairs for v in pair)
    if any(not math.isfinite(v) or abs(v) > LIMITS["number"] for v in values):
        _fail("viewBox exceeds finite profile bounds")
    if min(values[2:]) <= 0:
        _fail("viewBox extent must be positive")
    return values


class _BoundedTree(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.depth = self.count = 0

    def start(self, tag, attrs):
        self.depth += 1
        self.count += 1
        if self.depth > LIMITS["depth"] or self.count > LIMITS["elements"] or len(attrs) > LIMITS["attributes"]:
            _fail("XML complexity budget exceeded")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)

    def doctype(self, *args):
        _fail("DOCTYPE and entities are unsupported")

    def pi(self, *args):
        _fail("processing instructions are unsupported")


def _tag(node):
    if not isinstance(node.tag, str) or not node.tag.startswith("{" + SVG + "}"):
        _fail("all elements must use the SVG namespace")
    tag = node.tag.split("}", 1)[1]
    if tag not in FIELDS:
        _fail(f"unsupported element {tag}")
    return tag


def _check_tree(root):
    ids, count, commands = {}, 0, 0
    def visit(node, depth):
        nonlocal count, commands
        count += 1
        if count > LIMITS["elements"] or depth > LIMITS["depth"]:
            _fail("expanded complexity budget exceeded")
        tag = _tag(node)
        if tag == "svg" and node is not root:
            _fail("nested svg viewport is unsupported")
        if tag == "svg" and "transform" in node.attrib:
            _fail("root transform is unsupported by the verified renderer; use a g transform")
        # A closed element whitelist alone does not constrain SVG content models.
        # svglib ignores graphic children under shape/use carriers; never certify
        # those children as rendered geometry merely because their tags are known.
        if tag not in {"svg", "g", "defs", "symbol"}:
            if any(_tag(child) not in {"title", "desc"} for child in node):
                _fail(f"graphic children are unsupported under {tag}")
        if set(node.attrib) - (COMMON | FIELDS[tag]):
            _fail(f"unsupported attributes on {tag}: {sorted(set(node.attrib) - (COMMON | FIELDS[tag]))}")
        if len(node.attrib) > LIMITS["attributes"]:
            _fail("attribute budget exceeded")
        if (node.text or "").strip() and tag not in {"title", "desc"} or (node.tail or "").strip():
            _fail("visible text must be an engine text leaf")
        if tag in {"title", "desc"} and len(node):
            _fail("metadata must be plain text")
        for key, value in node.attrib.items():
            if key == "id":
                if not re.fullmatch(r"[A-Za-z_][\w.-]*", value) or value in ids:
                    _fail("invalid or duplicate id")
                ids[value] = node
            elif key in {"fill", "stroke"}:
                if value != "none" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                    _fail("paint requires literal #RRGGBB or none")
            elif key == "transform":
                m = parse_transform_matrix(value)
                if any(not math.isfinite(v) or abs(v) > LIMITS["number"] for v in m):
                    _fail("transform exceeds finite profile bounds")
            elif key == "viewBox":
                _viewbox(value)
            elif key == "preserveAspectRatio":
                if value != "xMidYMid meet":
                    _fail("only xMidYMid meet is supported on asset viewports")
            elif key == "href":
                if not re.fullmatch(r"#[A-Za-z_][\w.-]*", value):
                    _fail("use requires same-document fragment")
            elif key == "d":
                parsed = parse_svg_path(value)
                if not parsed or any(c.cmd.upper() == "A" for c in parsed):
                    _fail("empty path or unsupported arc command")
                commands += len(parsed)
                if any(not math.isfinite(v) or abs(v) > LIMITS["number"] for c in parsed for v in c.args):
                    _fail("path number budget exceeded")
            elif key == "points":
                pts = parse_svg_points(value, min_points=3 if tag == "polygon" else 2)
                commands += len(pts)
                if any(abs(v) > LIMITS["number"] for p in pts for v in p):
                    _fail("points number budget exceeded")
            elif key in {"stroke-linecap", "stroke-linejoin", "fill-rule"}:
                choices = {"stroke-linecap": {"butt", "round", "square"}, "stroke-linejoin": {"miter", "round", "bevel"}, "fill-rule": {"nonzero", "evenodd"}}
                if value not in choices[key]:
                    _fail(f"invalid {key}")
            else:
                number = _number(value)
                if key in {"opacity", "fill-opacity", "stroke-opacity"} and not 0 <= number <= 1:
                    _fail("opacity must be between zero and one")
                if (key == "opacity" and number != 1) or (key in {"fill-opacity", "stroke-opacity"} and number not in {0, 1}):
                    _fail("partial/group opacity is unsupported by the verified renderer profile")
                if key in {"width", "height", "rx", "ry", "r", "stroke-width"} and number < 0:
                    _fail("negative extent")
                if key == "stroke-miterlimit" and not 1 <= number <= 20:
                    _fail("miterlimit outside profile")
        if commands > LIMITS["commands"]:
            _fail("path command budget exceeded")
        for child in node:
            visit(child, depth + 1)
    visit(root, 1)
    return ids, count, commands


def _expansion_budget(root, ids):
    # Bound the actual recursive copy cost before the existing expander allocates.
    def cost(node, stack, depth):
        if depth > LIMITS["depth"]:
            _fail("use expansion depth exceeded")
        if _tag(node) == "use":
            ref = node.get("href", "")[1:]
            if ref not in ids or ref in stack:
                _fail("missing or cyclic use target")
            return 1 + cost(ids[ref], stack + (ref,), depth + 1)
        total = 1
        for child in node:
            total += cost(child, stack, depth + 1)
            if total > LIMITS["elements"]:
                _fail("use expansion element budget exceeded")
        return total
    cost(root, (), 1)


def _geometry(root, viewbox):
    bounds = []
    def visit(node, parent_matrix, inherited):
        tag = _tag(node)
        if tag in {"defs", "symbol", "title", "desc"}:
            return
        matrix = matrix_multiply(parent_matrix, parse_transform_matrix(node.get("transform", "")))
        if any(not math.isfinite(v) or abs(v) > LIMITS["number"] for v in matrix):
            _fail("composed transform exceeds budget")
        style = {**inherited, **{k: v for k, v in node.attrib.items() if k in STYLE}}
        n = lambda key, default="0": _number(node.get(key, default))
        pts = []
        if tag == "rect":
            x, y, w, h = n("x"), n("y"), n("width"), n("height")
            if min(w, h) <= 0:
                _fail("empty rectangle")
            pts = [(x, y), (x+w, y+h)]
        elif tag in {"circle", "ellipse"}:
            rx = n("r") if tag == "circle" else n("rx")
            ry = rx if tag == "circle" else n("ry")
            if min(rx, ry) <= 0:
                _fail("empty ellipse")
            pts = [(n("cx")-rx, n("cy")-ry), (n("cx")+rx, n("cy")+ry)]
        elif tag == "line":
            pts = [(n("x1"), n("y1")), (n("x2"), n("y2"))]
        elif tag in {"polygon", "polyline"}:
            pts = parse_svg_points(node.get("points", ""), min_points=3 if tag == "polygon" else 2)
        elif tag == "path":
            cs = normalize_path_commands(svg_path_to_absolute(parse_svg_path(node.get("d", ""))))
            pts = [(c.args[i], c.args[i+1]) for c in cs for i in range(0, len(c.args), 2)]
            if not any(c.cmd in {"L", "C"} for c in cs):
                _fail("path has no drawable segments")
        if pts:
            pad = 0.0
            if style.get("stroke", "none") != "none":
                pad = _number(style.get("stroke-width", "1")) / 2
                if style.get("stroke-linejoin", "miter") == "miter":
                    pad *= _number(style.get("stroke-miterlimit", "4"))
                # square caps also fit this conservative circle/square padding.
                pad *= math.sqrt(2)
            left, right = min(p[0] for p in pts)-pad, max(p[0] for p in pts)+pad
            top, bottom = min(p[1] for p in pts)-pad, max(p[1] for p in pts)+pad
            transformed = [transform_point(matrix, x, y) for x, y in [(left,top),(right,top),(right,bottom),(left,bottom)]]
            b = (min(p[0] for p in transformed), min(p[1] for p in transformed), max(p[0] for p in transformed), max(p[1] for p in transformed))
            vx, vy, vw, vh = viewbox
            if not all(math.isfinite(v) for v in b) or b[0] < vx-1e-8 or b[1] < vy-1e-8 or b[2] > vx+vw+1e-8 or b[3] > vy+vh+1e-8:
                _fail("boundary_unproven: conservative geometry/stroke bounds exceed viewBox")
            bounds.append(b)
        for child in node:
            visit(child, matrix, style)
    visit(root, (1,0,0,1,0,0), {})
    if not bounds:
        _fail("asset has no visible geometry")
    return [min(b[0] for b in bounds), min(b[1] for b in bounds), max(b[2] for b in bounds), max(b[3] for b in bounds)]


class _BoundedIllustrationTree(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.depth = self.count = 0

    def start(self, tag, attrs):
        self.depth += 1
        self.count += 1
        if (
            self.depth > ILLUSTRATION_LIMITS["depth"]
            or self.count > ILLUSTRATION_LIMITS["elements"]
            or len(attrs) > ILLUSTRATION_LIMITS["attributes"]
        ):
            raise ValueError(f"{ILLUSTRATION_PROFILE}: XML complexity budget exceeded")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)

    def doctype(self, *args):
        raise ValueError(f"{ILLUSTRATION_PROFILE}: DOCTYPE and entities are unsupported")

    def pi(self, *args):
        raise ValueError(f"{ILLUSTRATION_PROFILE}: processing instructions are unsupported")


def _validate_illustration_svg_bytes(raw):
    """Validate and normalize rich AI illustration SVG for OOXML dual-stream svgBlip embedding."""
    def _ifail(msg):
        raise ValueError(f"{ILLUSTRATION_PROFILE}: {msg}")

    if not isinstance(raw, bytes) or not raw or len(raw) > ILLUSTRATION_LIMITS["bytes"]:
        _ifail("SVG byte budget exceeded or empty input")
    try:
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            _ifail("only UTF-8 SVG is supported")
        root = ET.fromstring(text, parser=ET.XMLParser(target=_BoundedIllustrationTree()))
    except ValueError:
        raise
    except (UnicodeError, ET.ParseError) as error:
        _ifail(f"invalid UTF-8/XML: {error}")

    def _local(node):
        if not isinstance(node.tag, str):
            _ifail("non-element XML node")
        if node.tag.startswith("{" + SVG + "}"):
            return node.tag.split("}", 1)[1]
        if "}" not in node.tag:
            return node.tag
        _ifail(f"unsupported namespace in {node.tag}")

    if _local(root) != "svg":
        _ifail("root must be svg")

    vb_raw = root.get("viewBox")
    if vb_raw:
        viewbox = _viewbox(vb_raw)
    else:
        w_raw = (root.get("width") or "").strip().removesuffix("px").strip()
        h_raw = (root.get("height") or "").strip().removesuffix("px").strip()
        if not w_raw or not h_raw:
            _ifail("requires viewBox or explicit width and height")
        vw, vh = _number(w_raw), _number(h_raw)
        if vw <= 0 or vh <= 0:
            _ifail("width and height must be positive")
        viewbox = (0.0, 0.0, vw, vh)
        root.set("viewBox", f"0 0 {vw:g} {vh:g}")

    count = 0
    commands = 0
    has_drawable = False
    features = {"gradients": False, "filters": False, "clip_or_mask": False, "text": False}
    drawable_tags = {"rect", "circle", "ellipse", "line", "polygon", "polyline", "path", "text", "use"}
    for elem in root.iter():
        count += 1
        if count > ILLUSTRATION_LIMITS["elements"]:
            _ifail("element budget exceeded")
        tag = _local(elem)
        if tag in ILLUSTRATION_FORBIDDEN_TAGS:
            _ifail(f"forbidden element <{tag}>")
        if tag not in ILLUSTRATION_ALLOWED_TAGS:
            _ifail(f"unsupported element <{tag}>")
        if tag in drawable_tags:
            has_drawable = True
        if tag in {"linearGradient", "radialGradient"}:
            features["gradients"] = True
        elif tag == "filter":
            features["filters"] = True
        elif tag in {"clipPath", "mask"}:
            features["clip_or_mask"] = True
        elif tag == "text":
            features["text"] = True
        if tag == "style":
            css = (elem.text or "")
            if "@import" in css.lower() or re.search(r"url\(\s*['\"]?\s*(?!#)", css, re.I) or "javascript:" in css.lower():
                _ifail("external URL or @import inside <style> is forbidden")
        for attr_k, attr_v in elem.attrib.items():
            lk = attr_k.split("}", 1)[-1]
            val = str(attr_v).strip()
            if lk.lower().startswith("on"):
                _ifail(f"event handler {lk!r} is forbidden")
            if "javascript:" in val.lower():
                _ifail("javascript: URI is forbidden")
            if lk == "href":
                if not re.fullmatch(r"#[A-Za-z_][\w.-]*", val):
                    _ifail(f"external or invalid href {val!r} is forbidden")
            if "url(" in val.lower():
                for m in re.finditer(r"url\(\s*['\"]?([^)'\"\s]+)['\"]?\s*\)", val, re.I):
                    if not m.group(1).startswith("#"):
                        _ifail(f"external url() reference {m.group(1)!r} is forbidden")
            if lk == "d" and tag == "path":
                parsed = parse_svg_path(val)
                commands += len(parsed)
                if commands > ILLUSTRATION_LIMITS["commands"]:
                    _ifail("path command budget exceeded")
            elif lk == "points" and tag in {"polygon", "polyline"}:
                pts = parse_svg_points(val, min_points=3 if tag == "polygon" else 2)
                commands += len(pts)
                if commands > ILLUSTRATION_LIMITS["commands"]:
                    _ifail("path command budget exceeded")
    if not has_drawable:
        _ifail("illustration has no visible drawable geometry")

    vw, vh = viewbox[2], viewbox[3]
    # Target crisp HiDPI preview PNG up to 2048px (upscaling small viewBoxes up to 2x)
    target_scale = min(2.0, ILLUSTRATION_LIMITS["preview_edge"] / max(vw, vh))
    dimensions = [
        max(1, min(ILLUSTRATION_LIMITS["preview_edge"], round(vw * target_scale))),
        max(1, min(ILLUSTRATION_LIMITS["preview_edge"], round(vh * target_scale))),
    ]
    root.set("width", f"{vw:g}")
    root.set("height", f"{vh:g}")
    for node in root.iter():
        if isinstance(node.tag, str) and "}" in node.tag:
            node.tag = node.tag.split("}", 1)[1]
    root.set("xmlns", SVG)
    normalized = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return normalized, {
        "profile": ILLUSTRATION_PROFILE,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "svg_sha256": hashlib.sha256(normalized).hexdigest(),
        "viewBox": list(viewbox),
        "preview_size": dimensions,
        "elements": count,
        "path_commands": commands,
        "features": features,
        "limits": dict(ILLUSTRATION_LIMITS),
        "semantic_quality": "not_assessed",
        "visual_quality": "not_assessed",
    }


def validate_svg_bytes(raw, profile=PROFILE):
    """Return normalized SVG bytes and deterministic observations; never render."""
    if profile == ILLUSTRATION_PROFILE:
        return _validate_illustration_svg_bytes(raw)
    if profile != PROFILE or not isinstance(profile, str):
        _fail("unsupported profile")
    if not isinstance(raw, bytes) or not raw or len(raw) > LIMITS["bytes"]:
        _fail("SVG byte budget exceeded or empty input")
    try:
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            _fail("only UTF-8 SVG is supported")
        root = ET.fromstring(text, parser=ET.XMLParser(target=_BoundedTree()))
    except (UnicodeError, ET.ParseError) as error:
        _fail(f"invalid UTF-8/XML: {error}")
    if _tag(root) != "svg":
        _fail("root must be svg")
    viewbox = _viewbox(root.get("viewBox"))
    ids, _, _ = _check_tree(root)
    if "width" in root.attrib or "height" in root.attrib:
        if not all(key in root.attrib for key in ("width", "height")):
            _fail("asset viewport must declare both width and height or neither")
        w, h = _number(root.get("width")), _number(root.get("height"))
        if min(w,h) <= 0 or abs(w/h - viewbox[2]/viewbox[3]) > .005 * viewbox[2]/viewbox[3]:
            _fail("viewport aspect ratio must match viewBox")
    _expansion_budget(root, ids)
    expanded = expand_local_use_references(root)
    for parent in root.iter():
        for child in list(parent):
            if _tag(child) in {"defs", "symbol"}:
                parent.remove(child)
    _, count, commands = _check_tree(root)
    bounds = _geometry(root, viewbox)
    # Explicit pixel viewport fixes renderer-dependent SVG unit defaults.
    width, height = viewbox[2:]
    scale = min(1.0, LIMITS["preview_edge"] / max(width, height))
    dimensions = [max(1, round(width * scale)), max(1, round(height * scale))]
    if abs(dimensions[0]/dimensions[1] - width/height) > .005 * width/height:
        _fail("viewBox ratio cannot be represented within preview pixel budget")
    root.set("width", str(dimensions[0])); root.set("height", str(dimensions[1]))
    # Do not depend on ElementTree's process-global namespace registrations.
    for node in root.iter():
        node.tag = node.tag.split("}", 1)[1]
    root.set("xmlns", SVG)
    normalized = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return normalized, {"profile": PROFILE, "source_sha256": hashlib.sha256(raw).hexdigest(),
        "svg_sha256": hashlib.sha256(normalized).hexdigest(), "viewBox": list(viewbox),
        "preview_size": dimensions, "elements": count, "path_commands": commands,
        "expanded_uses": expanded, "bounds": bounds, "bounds_method": "conservative-control-hull-and-stroke",
        "limits": dict(LIMITS), "semantic_quality": "not_assessed", "visual_quality": "not_assessed"}
