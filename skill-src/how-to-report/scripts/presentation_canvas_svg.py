"""Unlocked local canvas_svg (htr-svg-editable-0.2) lowered to native PowerPoint shape groups.

Authoring ergonomics:
- No manual sha256, no manual aspect_ratio, no 11-field request ceremony.
- Outer layout computes slot width/height; canvas_svg scales uniformly by viewBox
  and bakes coordinates into native editable PowerPoint shapes (<g data-pptx-object="group">).
- Uses runtime/ppt-engine text_measure to enforce scaled <text> >= 9pt and slot
  bounding-box safety without rewriting internal SVG topology.
- Gracefully falls back to vector_picture (PNG + sanitized SVG) only when an SVG
  uses effects unsupported by native DrawingML shapes, recording the fallback in
  the build receipt.
"""
from __future__ import annotations

import copy
import hashlib
import math
from pathlib import Path, PureWindowsPath
import re
from xml.etree import ElementTree as ET

from report_ppt import SVG_NS, TemplateInputError, use_shared_scripts

PROFILE = "htr-svg-editable-0.2"
ILLUSTRATION_PROFILE = "htr-svg-illustration-0.2"
LIMITS = {
    "bytes": 524288,
    "elements": 1500,
    "depth": 24,
    "commands": 12000,
    "attributes": 40,
    "number": 1_000_000,
    "preview_edge": 2048,
}
NATIVE_ILLUSTRATION_LIMITS = {
    "bytes": 2_097_152,
    "elements": 3500,
    "depth": 24,
    "commands": 60000,
    "attributes": 40,
    "number": 1_000_000,
    "preview_edge": 2048,
}


def _limits_for(role, render_mode):
    if role == "illustration" and render_mode == "native":
        return NATIVE_ILLUSTRATION_LIMITS
    return LIMITS
VALID_ROLES = frozenset({"diagram", "illustration", "editorial_backdrop", "spot_accent"})
VALID_RENDER_MODES = frozenset({"auto", "native", "vector_picture"})
VALID_FITS = frozenset({"contain", "cover"})
ALIGN_SPECS = {
    "center": ("xMidYMid", 0.5, 0.5),
    "top-left": ("xMinYMin", 0.0, 0.0),
    "top": ("xMidYMin", 0.5, 0.0),
    "top-right": ("xMaxYMin", 1.0, 0.0),
    "left": ("xMinYMid", 0.0, 0.5),
    "right": ("xMaxYMid", 1.0, 0.5),
    "bottom-left": ("xMinYMax", 0.0, 1.0),
    "bottom": ("xMidYMax", 0.5, 1.0),
    "bottom-right": ("xMaxYMax", 1.0, 1.0),
}
URL_REF_RE = re.compile(r"^url\(\s*['\"]?#([A-Za-z_][\w.-]*)['\"]?\s*\)$", re.I)

NATIVE_TAGS = {
    "svg", "g", "defs", "symbol", "use", "title", "desc",
    "rect", "circle", "ellipse", "line", "polygon", "polyline", "path",
    "text", "tspan",
    "linearGradient", "radialGradient", "stop",
}
FALLBACK_SAFE_TAGS = NATIVE_TAGS | {
    "linearGradient", "radialGradient", "stop", "clipPath", "mask", "pattern",
    "filter", "feGaussianBlur", "feOffset", "feFlood", "feComposite", "feMerge",
    "feMergeNode", "feDropShadow", "feColorMatrix", "marker", "style",
}
FORBIDDEN_TAGS = {
    "script", "foreignObject", "iframe", "object", "embed", "audio", "video",
    "animate", "animateMotion", "animateTransform", "set", "handler",
}
NUMBER_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")
HEX3_RE = re.compile(r"^#([0-9A-Fa-f])([0-9A-Fa-f])([0-9A-Fa-f])$")
HEX6_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
RGB_RE = re.compile(r"^rgba?\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)(?:\s*,\s*([0-9.]+))?\s*\)$", re.I)
NAMED_COLORS = {
    "black": "#000000", "white": "#FFFFFF", "red": "#FF0000", "green": "#008000",
    "blue": "#0000FF", "gray": "#808080", "grey": "#808080", "silver": "#C0C0C0",
    "navy": "#000080", "teal": "#008080", "orange": "#FFA500", "yellow": "#FFFF00",
    "purple": "#800080", "maroon": "#800000", "olive": "#808000", "cyan": "#00FFFF",
    "transparent": "none", "none": "none",
}
INHERITED_STYLE_KEYS = {
    "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
    "stroke-miterlimit", "stroke-dasharray", "fill-opacity", "stroke-opacity",
    "opacity", "font-family", "font-size", "font-weight", "font-style",
    "text-anchor", "dominant-baseline", "letter-spacing", "fill-rule", "visibility", "display",
}
GENERIC_FAMILIES = {"sans-serif", "serif", "monospace", "system-ui", "-apple-system", "ui-sans-serif", "arial, sans-serif"}


class CanvasSvgError(TemplateInputError):
    """Structured diagnostic error for canvas_svg validation or scaled text safety."""

    def __init__(self, message, diagnostic=None):
        self.diagnostic = (
            copy.deepcopy(diagnostic)
            if isinstance(diagnostic, dict)
            else {"code": "canvas_svg_error", "reason": str(message)}
        )
        super().__init__(message)


class _BoundedTree(ET.TreeBuilder):
    def __init__(self, limits=None):
        super().__init__()
        self.limits = limits or LIMITS
        self.depth = 0
        self.count = 0

    def start(self, tag, attrs):
        self.depth += 1
        self.count += 1
        if self.depth > self.limits["depth"] or self.count > self.limits["elements"] or len(attrs) > self.limits["attributes"]:
            raise CanvasSvgError(f"{PROFILE}: XML complexity budget exceeded")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)

    def doctype(self, *args):
        raise CanvasSvgError(f"{PROFILE}: DOCTYPE and XML entities are forbidden")

    def pi(self, *args):
        raise CanvasSvgError(f"{PROFILE}: processing instructions are forbidden")


def _engine_helpers():
    import ppt_runtime
    ppt_runtime._engine_modules()
    from svg_to_pptx.drawingml.paths import (
        PathCommand, normalize_path_commands, parse_svg_path, parse_svg_points,
        svg_path_to_absolute, transform_path_commands,
    )
    from svg_to_pptx.drawingml.utils import (
        matrix_multiply, parse_inline_style, parse_transform_matrix, transform_point,
    )
    from svg_to_pptx.use_expander import expand_local_use_references
    from text_measure import measure_text, text_box
    return {
        "PathCommand": PathCommand,
        "parse_svg_path": parse_svg_path,
        "parse_svg_points": parse_svg_points,
        "svg_path_to_absolute": svg_path_to_absolute,
        "normalize_path_commands": normalize_path_commands,
        "transform_path_commands": transform_path_commands,
        "matrix_multiply": matrix_multiply,
        "parse_inline_style": parse_inline_style,
        "parse_transform_matrix": parse_transform_matrix,
        "transform_point": transform_point,
        "expand_use": expand_local_use_references,
        "measure_text": measure_text,
        "text_box": text_box,
    }


def _local_tag(node):
    if not isinstance(node.tag, str):
        raise CanvasSvgError(f"{PROFILE}: non-element XML node encountered")
    if node.tag.startswith("{" + SVG_NS + "}"):
        return node.tag.split("}", 1)[1]
    if "}" not in node.tag:
        return node.tag
    raise CanvasSvgError(f"{PROFILE}: unsupported XML namespace in {node.tag}")


def _parse_number(raw, default=0.0):
    if raw is None:
        return float(default)
    text = str(raw).strip()
    if not text:
        return float(default)
    if text.endswith("px"):
        text = text[:-2].strip()
    elif text.endswith("pt"):
        text = text[:-2].strip()
        val = float(text) * (4.0 / 3.0)
        if not math.isfinite(val) or abs(val) > LIMITS["number"]:
            raise CanvasSvgError(f"{PROFILE}: numeric value out of bounds: {raw!r}")
        return val
    try:
        val = float(text)
    except ValueError as exc:
        raise CanvasSvgError(f"{PROFILE}: invalid numeric value {raw!r}") from exc
    if not math.isfinite(val) or abs(val) > LIMITS["number"]:
        raise CanvasSvgError(f"{PROFILE}: numeric value out of bounds: {raw!r}")
    return val


def _normalize_color(value, tokens=None):
    """Normalize hex/rgb/named/token colors to canonical #RRGGBB or 'none'."""
    if value is None:
        return None, None
    raw = str(value).strip()
    if not raw:
        return None, None
    low = raw.lower()
    if low in NAMED_COLORS:
        return NAMED_COLORS[low], None
    if HEX6_RE.match(raw):
        return raw.upper(), None
    m3 = HEX3_RE.match(raw)
    if m3:
        return ("#" + "".join(c * 2 for c in m3.groups())).upper(), None
    mrgb = RGB_RE.match(raw)
    if mrgb:
        r, g, b = [max(0, min(255, round(float(v)))) for v in mrgb.groups()[:3]]
        alpha = float(mrgb.group(4)) if mrgb.group(4) is not None else None
        return f"#{r:02X}{g:02X}{b:02X}", alpha
    if tokens is not None:
        from presentation_palette import palette_color
        resolved = palette_color(tokens, raw)
        if resolved is not None:
            return resolved.upper(), None
        role = tokens.get("color", {}).get("roles", {}).get(raw, raw)
        slot = tokens.get("theme", {}).get("slots", {}).get(role)
        if isinstance(slot, str) and HEX6_RE.match(slot):
            return slot.upper(), None
    return raw, None


def _fmt(val):
    rounded = round(float(val), 4)
    if rounded == 0:
        return "0"
    text = f"{rounded:.4f}".rstrip("0").rstrip(".")
    return text


def _safe_relative_svg(svg_path, asset_root, limits=None):
    lim = limits or LIMITS
    if not isinstance(svg_path, str) or not svg_path.strip():
        raise CanvasSvgError("canvas_svg.svg_path must be a nonempty relative path")
    p = Path(svg_path)
    if (p.is_absolute() or PureWindowsPath(svg_path).drive
            or any(ch in svg_path for ch in (":", "\x00", "\\"))
            or ".." in p.parts or svg_path.startswith("/")):
        raise CanvasSvgError("canvas_svg.svg_path must be a relative path without traversal")
    if p.suffix.lower() != ".svg":
        raise CanvasSvgError("canvas_svg.svg_path must reference a .svg file")
    if asset_root is None:
        raise CanvasSvgError("canvas_svg.svg_path requires an explicit asset_root")
    from run_store import no_links
    root_raw = Path(asset_root).absolute()
    no_links(root_raw)
    root = root_raw.resolve(strict=True)
    raw_file = root_raw / p
    no_links(raw_file)
    resolved = raw_file.resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise CanvasSvgError("canvas_svg.svg_path must point to a regular file under asset_root")
    with resolved.open("rb") as stream:
        data = stream.read(lim["bytes"] + 1)
    if len(data) > lim["bytes"]:
        raise CanvasSvgError(f"{PROFILE}: SVG file exceeds {lim['bytes']} byte budget")
    return data, resolved


_CJK_SAFE_FONT_STACK = "Microsoft YaHei, PingFang SC, Noto Sans CJK SC, WenQuanYi Micro Hei, DejaVu Sans, sans-serif"
_SVG_OPEN_TAG_RE = re.compile(rb"<svg\b([^>]*)>", re.IGNORECASE)


def _inject_cjk_fallback_font(raw: bytes, tokens=None) -> bytes:
    """Inject a CJK-safe font-family on root <svg> when <text>/<tspan> exists without font-family.

    Propagates tokens['font']['families']['body'] (e.g. corporate Theme Pack font) first
    when available, preventing Linux CairoSVG tofu boxes while preserving brand typography.
    """
    if b"<text" not in raw and b"<tspan" not in raw:
        return raw
    m = _SVG_OPEN_TAG_RE.search(raw)
    if not m or b"font-family" in m.group(1).lower():
        return raw
    stack = _CJK_SAFE_FONT_STACK
    if isinstance(tokens, dict):
        body_fam = str(tokens.get("font", {}).get("families", {}).get("body") or "").strip()
        if body_fam and body_fam.lower() not in _CJK_SAFE_FONT_STACK.lower():
            stack = f"{body_fam}, {_CJK_SAFE_FONT_STACK}"
    injected = f' font-family="{stack}"'.encode("utf-8")
    pos = m.end(1)
    return raw[:pos] + injected + raw[pos:]


def _read_canvas_bytes(item, asset_root=None, tokens=None, limits=None):
    lim = limits or LIMITS
    has_inline = "svg" in item and item["svg"] is not None
    has_path = "svg_path" in item and item["svg_path"] is not None
    if has_inline == has_path:
        raise CanvasSvgError("canvas_svg requires exactly one of 'svg' (inline markup) or 'svg_path'")
    if has_inline:
        if not isinstance(item["svg"], str) or not item["svg"].strip():
            raise CanvasSvgError("canvas_svg.svg must be nonempty SVG text")
        raw = _inject_cjk_fallback_font(item["svg"].encode("utf-8"), tokens=tokens)
        if len(raw) > lim["bytes"]:
            raise CanvasSvgError(f"{PROFILE}: inline SVG exceeds {lim['bytes']} byte budget")
        return raw, None
    raw, resolved = _safe_relative_svg(item["svg_path"], asset_root, limits=lim)
    return _inject_cjk_fallback_font(raw, tokens=tokens), resolved


def _expand_icon_macros(root):
    """Expand semantic `<icon name="..." cx/cy or x/y size="..." color="..."/>` macros into native vector `<g><path/></g>`."""
    has_icon = any(_local_tag(el) == "icon" for el in root.iter())
    if not has_icon:
        return
    from presentation_icons import render_icon_svg_fragment

    def _walk(parent):
        idx = 0
        while idx < len(parent):
            child = parent[idx]
            if _local_tag(child) == "icon":
                name = child.get("name") or child.get("icon") or child.get("key")
                if not name:
                    raise CanvasSvgError(f"{PROFILE}: <icon> requires 'name' attribute (e.g. name='shield' or '风控')")
                cx_raw, cy_raw = child.get("cx"), child.get("cy")
                x_raw, y_raw = child.get("x"), child.get("y")
                anchor = (child.get("anchor") or "center").strip().lower()
                # Bugfix (v0.33.0): center-anchor <icon/> by default even when authors write x/y
                # (e.g. matching a backing <circle cx/cy>), unless anchor="top-left" is explicitly requested.
                if anchor in {"top-left", "topleft", "tl", "start"}:
                    eff_cx = _parse_number(cx_raw) if cx_raw is not None else None
                    eff_cy = _parse_number(cy_raw) if cy_raw is not None else None
                    eff_x = _parse_number(x_raw) if x_raw is not None else None
                    eff_y = _parse_number(y_raw) if y_raw is not None else None
                else:
                    eff_cx = _parse_number(cx_raw if cx_raw is not None else x_raw) if (cx_raw is not None or x_raw is not None) else None
                    eff_cy = _parse_number(cy_raw if cy_raw is not None else y_raw) if (cy_raw is not None or y_raw is not None) else None
                    eff_x = None
                    eff_y = None
                size = _parse_number(child.get("size"), 24.0)
                color = child.get("color") or child.get("fill") or "secondary"
                opacity_raw = child.get("opacity") or child.get("fill-opacity")
                opacity = _parse_number(opacity_raw, 1.0) if opacity_raw is not None else None
                badge_fill = child.get("badge-fill") or child.get("badge_fill")
                badge_stroke = child.get("badge-stroke") or child.get("badge_stroke")
                badge_rx_raw = child.get("badge-rx") or child.get("badge_rx")
                badge_rx = _parse_number(badge_rx_raw, 6.0) if badge_rx_raw is not None else None
                badge_pad = _parse_number(child.get("badge-pad") or child.get("badge_pad"), 6.0)
                try:
                    frag = render_icon_svg_fragment(
                        name,
                        cx=eff_cx,
                        cy=eff_cy,
                        x=eff_x,
                        y=eff_y,
                        size=size,
                        color=color,
                        opacity=opacity,
                        badge_fill=badge_fill,
                        badge_stroke=badge_stroke,
                        badge_rx=badge_rx,
                        badge_pad=badge_pad,
                        strict=True,
                    )
                except TemplateInputError as exc:
                    raise CanvasSvgError(f"{PROFILE}: {exc}") from exc
                replacement = ET.fromstring(frag)
                for node in replacement.iter():
                    if "}" not in node.tag:
                        node.tag = f"{{{SVG_NS}}}{node.tag}"
                if child.get("id"):
                    replacement.set("id", child.get("id"))
                if child.get("transform"):
                    replacement.set("transform", child.get("transform"))
                parent.remove(child)
                parent.insert(idx, replacement)
                idx += 1
            else:
                _walk(child)
                idx += 1

    _walk(root)


def _parse_svg_root(raw, limits=None):
    if not isinstance(raw, bytes) or not raw:
        raise CanvasSvgError(f"{PROFILE}: empty SVG payload")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise CanvasSvgError(f"{PROFILE}: SVG must be UTF-8") from exc
    if "\x00" in text:
        raise CanvasSvgError(f"{PROFILE}: NUL bytes forbidden in SVG")
    try:
        root = ET.fromstring(text, parser=ET.XMLParser(target=_BoundedTree(limits=limits)))
    except ET.ParseError as exc:
        raise CanvasSvgError(f"{PROFILE}: invalid SVG XML: {exc}") from exc
    if _local_tag(root) != "svg":
        raise CanvasSvgError(f"{PROFILE}: root element must be <svg>")
    # Ensure SVG namespace on all elements so downstream svg_to_pptx helpers work uniformly.
    for elem in root.iter():
        if "}" not in elem.tag:
            elem.tag = f"{{{SVG_NS}}}{elem.tag}"
    _expand_icon_macros(root)
    return root


def _extract_viewbox(root, helpers):
    vb_raw = root.get("viewBox")
    if vb_raw:
        pts = helpers["parse_svg_points"](vb_raw, min_points=2)
        if len(pts) != 2:
            raise CanvasSvgError(f"{PROFILE}: viewBox must contain four numbers")
        vx, vy = pts[0]
        vw, vh = pts[1]
    else:
        vx, vy = 0.0, 0.0
        w_raw, h_raw = root.get("width"), root.get("height")
        if not w_raw or not h_raw:
            raise CanvasSvgError(f"{PROFILE}: <svg> requires viewBox or explicit width and height")
        vw, vh = _parse_number(w_raw), _parse_number(h_raw)
    if vw <= 0 or vh <= 0 or not all(math.isfinite(v) for v in (vx, vy, vw, vh)):
        raise CanvasSvgError(f"{PROFILE}: viewBox width and height must be positive finite numbers")
    return (float(vx), float(vy), float(vw), float(vh))


def _parse_ratio_01(raw, default=0.0):
    if raw is None:
        return float(default)
    s = str(raw).strip()
    if not s:
        return float(default)
    if s.endswith("%"):
        val = float(s[:-1].strip()) / 100.0
    else:
        val = float(s)
    if not math.isfinite(val):
        raise ValueError(f"non-finite ratio {raw!r}")
    return val


def _collect_native_gradients(root):
    """Identify <linearGradient>/<radialGradient> nodes convertible directly to DrawingML <a:gradFill>."""
    eligible = {}
    ineligible = {}
    for elem in root.iter():
        tag = _local_tag(elem)
        if tag not in {"linearGradient", "radialGradient"}:
            continue
        gid = (elem.get("id") or "").strip()
        if not gid:
            continue
        reasons = []
        gunits = (elem.get("gradientUnits") or "objectBoundingBox").strip()
        if gunits != "objectBoundingBox":
            reasons.append(f"gradient #{gid} gradientUnits={gunits!r}")
        if elem.get("gradientTransform"):
            reasons.append(f"gradient #{gid} uses gradientTransform")
        spread = (elem.get("spreadMethod") or "pad").strip()
        if spread != "pad":
            reasons.append(f"gradient #{gid} spreadMethod={spread!r}")
        if any(k.split("}", 1)[-1] == "href" for k in elem.attrib):
            reasons.append(f"gradient #{gid} uses href inheritance")
        stops = [ch for ch in elem if _local_tag(ch) == "stop"]
        if len(stops) < 2:
            reasons.append(f"gradient #{gid} requires at least 2 stops")
        else:
            for st in stops:
                off = st.get("offset")
                if off is None:
                    reasons.append(f"gradient #{gid} stop missing offset")
                    break
                try:
                    v = _parse_ratio_01(off)
                    if not (0.0 <= v <= 1.0):
                        reasons.append(f"gradient #{gid} stop offset out of [0,1]")
                        break
                except ValueError:
                    reasons.append(f"gradient #{gid} invalid stop offset {off!r}")
                    break
        if tag == "radialGradient" and not reasons:
            try:
                fx = _parse_ratio_01(elem.get("fx", elem.get("cx", "0.5")), 0.5)
                fy = _parse_ratio_01(elem.get("fy", elem.get("cy", "0.5")), 0.5)
                if math.hypot(fx - 0.5, fy - 0.5) > 0.5 + 1e-6:
                    reasons.append(f"radialGradient #{gid} focus ({fx},{fy}) outside canonical circle")
            except ValueError:
                reasons.append(f"radialGradient #{gid} invalid focus coordinates")
        if reasons:
            ineligible[gid] = reasons[0]
        else:
            eligible[gid] = elem
    return eligible, ineligible


def _security_and_capability_scan(root, helpers, limits=None):
    """Reject dangerous XML/links and detect whether native shapes or dual-stream svgBlip applies."""
    lim = limits or LIMITS
    fallback_reasons = []
    has_use = False
    command_count = 0
    eligible_grads, ineligible_grads = _collect_native_gradients(root)
    referenced_native_grads = set()

    def _check_paint_url(prop_name, val_str):
        m = URL_REF_RE.match(val_str)
        if not m:
            fallback_reasons.append(f"{prop_name}={val_str} paint server requires vector_picture fallback")
            return
        gid = m.group(1)
        if prop_name == "fill" and gid in eligible_grads:
            referenced_native_grads.add(gid)
        elif gid in ineligible_grads:
            fallback_reasons.append(f"{ineligible_grads[gid]} requires vector_picture fallback")
        else:
            fallback_reasons.append(f"{prop_name}={val_str} paint server requires vector_picture fallback")

    for elem in root.iter():
        tag = _local_tag(elem)
        if tag in FORBIDDEN_TAGS:
            raise CanvasSvgError(f"{PROFILE}: forbidden SVG element <{tag}>")
        if tag not in FALLBACK_SAFE_TAGS:
            raise CanvasSvgError(f"{PROFILE}: unsupported SVG element <{tag}>")
        if tag not in NATIVE_TAGS:
            fallback_reasons.append(f"element <{tag}> requires vector_picture fallback")
        if tag == "use":
            has_use = True
        if tag == "svg" and elem is not root:
            fallback_reasons.append("nested <svg> requires vector_picture fallback")
        if tag == "style":
            css = (elem.text or "")
            if "@import" in css.lower() or re.search(r"url\(\s*['\"]?\s*(?!#)", css, re.I) or "javascript:" in css.lower():
                raise CanvasSvgError(f"{PROFILE}: external URL or @import inside <style> is forbidden")
        for attr_key, attr_val in elem.attrib.items():
            local_attr = attr_key.split("}", 1)[-1]
            if local_attr.lower().startswith("on"):
                raise CanvasSvgError(f"{PROFILE}: event handler attribute {local_attr!r} is forbidden")
            val_str = str(attr_val).strip()
            if "javascript:" in val_str.lower():
                raise CanvasSvgError(f"{PROFILE}: javascript: URI is forbidden")
            if local_attr in {"href"}:
                if not re.fullmatch(r"#[A-Za-z_][\w.-]*", val_str):
                    raise CanvasSvgError(f"{PROFILE}: external or invalid href {val_str!r} is forbidden")
            if "url(" in val_str.lower():
                for um in re.finditer(r"url\(\s*['\"]?([^)'\"\s]+)['\"]?\s*\)", val_str, re.I):
                    if not um.group(1).startswith("#"):
                        raise CanvasSvgError(f"{PROFILE}: external url() reference {um.group(1)!r} is forbidden")
            if local_attr in {"filter", "mask", "clip-path"} and val_str and val_str != "none":
                fallback_reasons.append(f"attribute {local_attr} requires vector_picture fallback")
            if local_attr in {"fill", "stroke"} and "url(" in val_str.lower():
                _check_paint_url(local_attr, val_str)
            if local_attr == "fill-rule" and val_str == "evenodd":
                fallback_reasons.append("fill-rule=evenodd requires vector_picture fallback")
            if local_attr == "transform" and val_str:
                if re.search(r"\bskew[XY]\b", val_str, re.I):
                    fallback_reasons.append("skew transform requires vector_picture fallback")
                else:
                    m = helpers["parse_transform_matrix"](val_str)
                    if any(not math.isfinite(v) or abs(v) > LIMITS["number"] for v in m):
                        raise CanvasSvgError(f"{PROFILE}: transform exceeds numeric bounds")
            if local_attr == "style" and val_str:
                parsed = helpers["parse_inline_style"](val_str)
                for sk, sv in parsed.items():
                    if sk in {"filter", "mask", "clip-path"} and sv != "none":
                        fallback_reasons.append(f"style {sk} requires vector_picture fallback")
                    if sk in {"fill", "stroke"} and "url(" in sv.lower():
                        _check_paint_url(sk, sv)
            if local_attr == "d" and tag == "path":
                parsed_cmds = helpers["parse_svg_path"](val_str)
                command_count += len(parsed_cmds)
                if command_count > lim["commands"]:
                    raise CanvasSvgError(f"{PROFILE}: path command budget ({lim['commands']}) exceeded")
    dedup_reasons = list(dict.fromkeys(fallback_reasons))
    return has_use, dedup_reasons, sorted(referenced_native_grads)


def _normalize_options(item):
    role = str(item.get("role") or "diagram").strip().lower()
    if role not in VALID_ROLES:
        raise CanvasSvgError(f"{PROFILE}: unsupported role {role!r}; expected one of {sorted(VALID_ROLES)}")
    _RM_ALIAS = {"editable": "native", "vector": "native", "shapes": "native", "drawingml": "native"}
    raw_rm = str(item.get("render_mode") or "auto").strip().lower()
    render_mode = _RM_ALIAS.get(raw_rm, raw_rm)
    if render_mode not in VALID_RENDER_MODES:
        raise CanvasSvgError(f"{PROFILE}: unsupported render_mode {render_mode!r}; expected one of {sorted(VALID_RENDER_MODES)}")
    fit = str(item.get("fit") or "contain").strip().lower()
    if fit not in VALID_FITS:
        raise CanvasSvgError(f"{PROFILE}: unsupported fit {fit!r}; expected one of {sorted(VALID_FITS)}")
    align = str(item.get("align") or "center").strip().lower()
    if align not in ALIGN_SPECS:
        raise CanvasSvgError(f"{PROFILE}: unsupported align {align!r}; expected one of {sorted(ALIGN_SPECS)}")
    clip_rx_raw = item.get("clip_rx", 0.0)
    clip_rx = _parse_number(clip_rx_raw, 0.0) if clip_rx_raw is not None else 0.0
    if clip_rx < 0:
        raise CanvasSvgError(f"{PROFILE}: clip_rx must be non-negative")
    return role, render_mode, fit, align, clip_rx


def inspect_canvas_svg(item, asset_root=None, tokens=None):
    """Auto-compute sha256, viewBox, aspect_ratio, role, fit/align and dual-track editability."""
    role, render_mode, fit, align, clip_rx = _normalize_options(item)
    lim = _limits_for(role, render_mode)
    raw, resolved_path = _read_canvas_bytes(item, asset_root=asset_root, tokens=tokens, limits=lim)
    helpers = _engine_helpers()
    root = _parse_svg_root(raw, limits=lim)
    vx, vy, vw, vh = _extract_viewbox(root, helpers)
    has_use, fallback_reasons, native_grad_ids = _security_and_capability_scan(root, helpers, limits=lim)

    intentional_vector_picture = (
        render_mode == "vector_picture"
        or (render_mode == "auto" and role in {"illustration", "editorial_backdrop", "spot_accent"})
        or fit == "cover"
        or clip_rx > 0.0
    )
    if render_mode == "native":
        if fallback_reasons:
            raise CanvasSvgError(
                f"{PROFILE}: render_mode='native' requested but SVG uses unsupported features: {fallback_reasons[0]}",
                {"code": "canvas_svg_native_unsupported", "reasons": fallback_reasons},
            )
        if fit == "cover" or clip_rx > 0.0:
            raise CanvasSvgError(
                f"{PROFILE}: render_mode='native' cannot combine with fit='cover' or clip_rx; use render_mode='auto' or 'vector_picture'"
            )
        editability = "native_shapes"
    elif fallback_reasons and not intentional_vector_picture:
        if item.get("fallback") == "reject":
            raise CanvasSvgError(
                f"{PROFILE}: native shapes requested (fallback='reject') but SVG uses unsupported features: {fallback_reasons[0]}",
                {"code": "canvas_svg_native_unsupported", "reasons": fallback_reasons},
            )
        editability = "vector_picture_fallback"
    elif intentional_vector_picture:
        editability = "vector_picture_svgblip"
    else:
        editability = "native_shapes"

    for node in root.iter():
        if "data-htr-require-snap" not in node.attrib:
            continue
        if (_local_tag(node) != "line" or node.get("data-htr-require-snap") != "both"
                or (node.get("data-htr-connector") or "").strip().lower() not in {"1", "true", "yes"}):
            raise CanvasSvgError("data-htr-require-snap='both' belongs on a declared <line> connector")
        if editability != "native_shapes":
            raise CanvasSvgError("Required SVG connections need editable native shapes, not a picture")

    return {
        "profile": ILLUSTRATION_PROFILE if editability != "native_shapes" else PROFILE,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "raw": raw,
        "resolved_path": str(resolved_path) if resolved_path else None,
        "viewBox": [vx, vy, vw, vh],
        "aspect_ratio": vw / vh,
        "has_use": has_use,
        "role": role,
        "render_mode": render_mode,
        "fit": fit,
        "align": align,
        "clip_rx": clip_rx,
        "native_gradient_ids": native_grad_ids,
        "editability": editability,
        "fallback_reasons": fallback_reasons,
    }


def _commands_to_d(commands):
    parts = []
    for cmd in commands:
        if cmd.cmd == "Z":
            parts.append("Z")
        else:
            parts.append(cmd.cmd + " " + " ".join(_fmt(a) for a in cmd.args))
    return " ".join(parts)


def _rect_to_path_commands(x, y, w, h, rx, ry, PathCommand):
    rx = min(max(0.0, rx), w / 2.0)
    ry = min(max(0.0, ry), h / 2.0)
    if rx <= 1e-6 or ry <= 1e-6:
        return [
            PathCommand("M", [x, y]),
            PathCommand("L", [x + w, y]),
            PathCommand("L", [x + w, y + h]),
            PathCommand("L", [x, y + h]),
            PathCommand("Z", []),
        ]
    k = 0.5522847498307936
    kx, ky = rx * k, ry * k
    return [
        PathCommand("M", [x + rx, y]),
        PathCommand("L", [x + w - rx, y]),
        PathCommand("C", [x + w - rx + kx, y, x + w, y + ry - ky, x + w, y + ry]),
        PathCommand("L", [x + w, y + h - ry]),
        PathCommand("C", [x + w, y + h - ry + ky, x + w - rx + kx, y + h, x + w - rx, y + h]),
        PathCommand("L", [x + rx, y + h]),
        PathCommand("C", [x + rx - kx, y + h, x, y + h - ry + ky, x, y + h - ry]),
        PathCommand("L", [x, y + ry]),
        PathCommand("C", [x, y + ry - ky, x + rx - kx, y, x + rx, y]),
        PathCommand("Z", []),
    ]


def _ellipse_to_path_commands(cx, cy, rx, ry, PathCommand):
    k = 0.5522847498307936
    kx, ky = rx * k, ry * k
    return [
        PathCommand("M", [cx + rx, cy]),
        PathCommand("C", [cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry]),
        PathCommand("C", [cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy]),
        PathCommand("C", [cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry]),
        PathCommand("C", [cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy]),
        PathCommand("Z", []),
    ]


def _merged_style(elem, inherited, helpers):
    style = dict(inherited)
    for k in INHERITED_STYLE_KEYS:
        if k in elem.attrib:
            style[k] = elem.attrib[k]
    inline = elem.get("style")
    if inline:
        for k, v in helpers["parse_inline_style"](inline).items():
            if k in INHERITED_STYLE_KEYS:
                style[k] = v
    return style


def _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, *, is_line=False, gradient_id_map=None):
    local_opacity = _parse_number(style.get("opacity"), 1.0)
    eff_opacity = max(0.0, min(1.0, parent_opacity * local_opacity))

    fill_raw = style.get("fill", "none" if is_line else "#000000")
    m_grad = URL_REF_RE.match(str(fill_raw).strip()) if fill_raw is not None else None
    if not is_line and m_grad and gradient_id_map and m_grad.group(1) in gradient_id_map:
        attrs["fill"] = f"url(#{gradient_id_map[m_grad.group(1)]})"
        fill_rgb_alpha = None
    else:
        fill_color, fill_rgb_alpha = _normalize_color(fill_raw, tokens)
        attrs["fill"] = "none" if is_line else (fill_color or "#000000")

    fill_op = _parse_number(style.get("fill-opacity"), 1.0)
    if fill_rgb_alpha is not None:
        fill_op *= fill_rgb_alpha
    final_fill_op = max(0.0, min(1.0, fill_op * eff_opacity))
    if attrs["fill"] != "none" and final_fill_op < 0.999:
        attrs["fill-opacity"] = _fmt(final_fill_op)

    stroke_raw = style.get("stroke", "none")
    stroke_color, stroke_rgb_alpha = _normalize_color(stroke_raw, tokens)
    if stroke_color and stroke_color != "none":
        attrs["stroke"] = stroke_color
        sw = _parse_number(style.get("stroke-width"), 1.0) * avg_scale
        attrs["stroke-width"] = _fmt(max(0.25, sw))
        stroke_op = _parse_number(style.get("stroke-opacity"), 1.0)
        if stroke_rgb_alpha is not None:
            stroke_op *= stroke_rgb_alpha
        final_stroke_op = max(0.0, min(1.0, stroke_op * eff_opacity))
        if final_stroke_op < 0.999:
            attrs["stroke-opacity"] = _fmt(final_stroke_op)
        if style.get("stroke-linecap") in {"butt", "round", "square"}:
            attrs["stroke-linecap"] = style["stroke-linecap"]
        if style.get("stroke-linejoin") in {"miter", "round", "bevel"}:
            attrs["stroke-linejoin"] = style["stroke-linejoin"]
        dash = style.get("stroke-dasharray")
        if dash and dash.strip().lower() != "none":
            nums = [float(x) * avg_scale for x in NUMBER_RE.findall(dash)]
            if nums:
                attrs["stroke-dasharray"] = " ".join(_fmt(n) for n in nums)
    else:
        attrs["stroke"] = "none"
    return eff_opacity


def _resolve_family(raw_family, tokens):
    default_family = tokens.get("font", {}).get("families", {}).get("body", "Microsoft YaHei")
    if not raw_family:
        return default_family
    cleaned = raw_family.strip().strip("'\"")
    if not cleaned or cleaned.lower() in GENERIC_FAMILIES:
        return default_family
    # Strip generic fallback tail when a concrete family is first
    first = cleaned.split(",")[0].strip().strip("'\"")
    if first.lower() in GENERIC_FAMILIES:
        return default_family
    return first


def _normalize_weight(raw_weight):
    if raw_weight is None:
        return "400"
    w = str(raw_weight).strip().lower()
    if w in {"bold", "bolder"}:
        return "700"
    if w in {"normal", "lighter"}:
        return "400"
    try:
        return "700" if float(w) >= 600 else "400"
    except ValueError:
        return "400"


def _extract_text_lines(text_elem, x_default, y_default, scaled_size, sy):
    """Extract logical lines and per-run text from <text> and child <tspan>s."""
    spans = [child for child in text_elem if _local_tag(child) == "tspan"]
    if not spans:
        content = (text_elem.text or "")
        return [{"text": content, "x": x_default, "y": y_default, "runs": [{"text": content, "elem": text_elem}]}]
    lines = []
    cur_x, cur_y = x_default, y_default
    if (text_elem.text or "").strip():
        lines.append({"text": text_elem.text, "x": cur_x, "y": cur_y, "runs": [{"text": text_elem.text, "elem": text_elem}]})
    for span in spans:
        has_new_line = ("dy" in span.attrib) or ("y" in span.attrib) or (not lines)
        if "x" in span.attrib:
            cur_x = _parse_number(span.attrib["x"])
        if "y" in span.attrib:
            cur_y = _parse_number(span.attrib["y"])
        elif "dy" in span.attrib:
            dy_raw = str(span.attrib["dy"]).strip()
            if dy_raw.endswith("em"):
                cur_y += float(dy_raw[:-2]) * (scaled_size / sy)
            else:
                cur_y += _parse_number(dy_raw)
        span_text = "".join(span.itertext())
        if has_new_line:
            lines.append({"text": span_text, "x": cur_x, "y": cur_y, "runs": [{"text": span_text, "elem": span}]})
        else:
            lines[-1]["text"] += span_text
            lines[-1]["runs"].append({"text": span_text, "elem": span})
        if span.tail and span.tail.strip():
            lines[-1]["text"] += span.tail
            lines[-1]["runs"].append({"text": span.tail, "elem": text_elem})
    return lines or [{"text": "", "x": x_default, "y": y_default, "runs": []}]


def _hoist_native_gradients(root, item_id, defs_container, tokens, helpers):
    """Clone native-eligible linear/radial gradients into slide <defs> with collision-free scoped IDs."""
    eligible, _ = _collect_native_gradients(root)
    if not eligible or defs_container is None:
        return {}
    id_map = {}
    for orig_id, grad in eligible.items():
        tag = _local_tag(grad)
        safe_orig = re.sub(r"[^A-Za-z0-9_.-]+", "-", orig_id)
        scoped_id = f"{item_id}--grad-{safe_orig}"
        id_map[orig_id] = scoped_id
        g_attrs = {"id": scoped_id}
        if tag == "linearGradient":
            for k in ("x1", "y1", "x2", "y2"):
                if k in grad.attrib:
                    g_attrs[k] = str(grad.attrib[k]).strip()
        else:
            for k in ("cx", "cy", "r", "fx", "fy"):
                if k in grad.attrib:
                    g_attrs[k] = str(grad.attrib[k]).strip()
        out_grad = ET.SubElement(defs_container, f"{{{SVG_NS}}}{tag}", g_attrs)
        for ch in grad:
            if _local_tag(ch) != "stop":
                continue
            st_style = helpers["parse_inline_style"](ch.get("style", ""))
            raw_col = ch.get("stop-color") or st_style.get("stop-color") or "#000000"
            col_hex, col_alpha = _normalize_color(raw_col, tokens)
            raw_op = ch.get("stop-opacity") if "stop-opacity" in ch.attrib else st_style.get("stop-opacity")
            op_val = _parse_number(raw_op, 1.0) if raw_op is not None else 1.0
            if col_alpha is not None:
                op_val *= col_alpha
            st_attrs = {"offset": str(ch.get("offset", "0")).strip(), "stop-color": col_hex or "#000000"}
            if op_val < 0.999:
                st_attrs["stop-opacity"] = _fmt(max(0.0, min(1.0, op_val)))
            ET.SubElement(out_grad, f"{{{SVG_NS}}}stop", st_attrs)
    return id_map


def _canvas_snaps(group, root, pending, scope):
    """Resolve forward references only to drawn leaves. A plain SVG id never binds."""
    use_shared_scripts()
    import pptx_connections as snap
    from svg_to_pptx.drawingml.utils import EMU_PER_PX

    def emu(node, *fields):
        return tuple(float(node.attrib[key]) * EMU_PER_PX for key in fields)

    owner = group.attrib["id"]
    group_names = {(n.get("data-htr-snap-node") or "").strip() for n in root.iter()
                   if _local_tag(n) in {"g", "svg"}}
    ordinary_ids = {n.get("id") for n in root.iter()}
    targets = {}
    for node in group:
        name = node.get("data-pptx-shape-name")
        shape_id = node.get("data-pptx-shape-id")
        if not name or not shape_id or _local_tag(node) == "g":
            continue
        preset, box = _local_tag(node), None
        if preset == "rect":
            box = emu(node, "x", "y", "width", "height")
            if "rx" in node.attrib:
                preset = "roundRect"
        elif preset in {"circle", "ellipse"}:
            x, y = emu(node, "cx", "cy")
            rx, ry = emu(node, "r", "r") if preset == "circle" else emu(node, "rx", "ry")
            box = (x-rx, y-ry, rx*2, ry*2)
            preset = "ellipse"
        targets[name] = snap.canvas_target(shape_id, name, owner, preset, box)

    rows, required = [], []
    for line, original in pending:
        edge = snap.canvas_edge(line.attrib["id"], owner, line.get("data-pptx-prst"),
                                emu(line, "x1", "y1"), emu(line, "x2", "y2"))
        strict = "data-htr-require-snap" in original.attrib
        ends = []
        for i, (side, alias) in enumerate((("start", "from"), ("end", "to"))):
            node = (original.get(f"data-htr-{side}-node") or "").strip()
            old = (original.get(f"data-{alias}-node") or "").strip()
            name = node or old
            raw = (original.get(f"data-htr-{side}-site") or "").strip()
            site = int(raw) if re.fullmatch(r"[0-9]{1,10}", raw) else None
            target = targets.get(name)
            reason = None
            if node and old and node != old:
                reason = "conflicting_aliases"
            elif not name:
                reason = "missing_node" if raw else "unbound"
            elif not raw:
                reason = "missing_site"
            elif site is None or site > 0xFFFFFFFF:
                reason = "invalid_site"
            elif name in group_names:
                reason = "ambiguous_target" if target else "unsupported_group"
            elif not target:
                reason = "element_id_not_snap_node" if name in ordinary_ids else "missing_target"
            if reason:
                target = None
            sid = target.native_id if target else None
            end = snap.endpoint(edge, i, target, sid, site, reason)
            if end["reason"] in ("invalid_site", "conflicting_aliases", "ambiguous_target"):
                raise CanvasSvgError(
                    f"{owner}/{edge.name} {side}: {end['reason']} for node {name!r}, site {raw!r}",
                    {"code": "canvas_svg_invalid_snap", "node_id": owner, "connector": edge.name,
                     "end": side, "target": name, "site": raw, "reason": end["reason"]},
                )
            end["requested_name"] = name or None
            if end["bound"]:
                line.set(f"data-pptx-{side}-shape-id", str(sid))
                line.set(f"data-pptx-{side}-shape-scope", scope)
                line.set(f"data-pptx-{side}-site", str(site))
            ends.append(end)
            if strict:
                if end["contact"] is not True:
                    raise CanvasSvgError(
                        f"{owner}/{edge.name} {side}: required station {name!r}/{raw} is not verified "
                        f"({end['reason']}). Bind a unique leaf and place the endpoint on its declared site.",
                        {"code": "canvas_svg_required_snap", "node_id": owner, "connector": edge.name,
                         "end": side, **end},
                    )
                end["intent"] = "match"
        rows.append(snap.connection(edge, *ends))
        if strict:
            required.append({"name": edge.name, "parent": owner, **{
                side: {"name": end["target_name"], "site": end["site"], "parent": owner}
                for side, end in zip(("start", "end"), ends)
            }})
    declared = {node for node in root.iter() if "data-htr-require-snap" in node.attrib}
    if declared.difference(node for _, node in pending):
        raise CanvasSvgError(f"{owner}: required SVG connector is not a drawable line")
    return snap.summarize(rows, stage="canvas_svg", required=required or None,
                          matched=len(required) if required else None)


def lower_canvas_svg(item, frame_box, tokens, *, asset_root=None, source_shape_id=100, page_id="page", defs_container=None):
    """Lower a canvas_svg leaf into a native <g data-pptx-object='group'> or OOXML dual-stream svgBlip <image>.

    Returns (svg_element, extra_assets_dict, receipt_dict).
    """
    fx, fy, fw, fh = [float(v) for v in frame_box]
    info = inspect_canvas_svg(item, asset_root=asset_root, tokens=tokens)
    helpers = _engine_helpers()
    vx, vy, vw, vh = info["viewBox"]
    par_align, ax, ay = ALIGN_SPECS[info["align"]]
    scale = max(fw / vw, fh / vh) if info["fit"] == "cover" else min(fw / vw, fh / vh)
    ox = fx + (fw - vw * scale) * ax - vx * scale
    oy = fy + (fh - vh * scale) * ay - vy * scale
    fit_matrix = (scale, 0.0, 0.0, scale, ox, oy)

    min_text_pt = float(item.get("min_text_pt", 9.0))
    if min_text_pt < 9.0:
        min_text_pt = 9.0
    strict_shape_bounds = bool(item.get("strict_shape_bounds", False))

    # Dual-stream OOXML <asvg:svgBlip> + HiDPI PNG path (for illustrations, backdrops, cover-crop, clip_rx, or effect fallback)
    if info["editability"] in {"vector_picture_fallback", "vector_picture_svgblip"}:
        from svg_to_pptx.svg_asset_profile import validate_svg_bytes
        root_expanded = _parse_svg_root(info["raw"])
        for node in root_expanded.iter():
            if isinstance(node.tag, str) and "}" in node.tag:
                node.tag = node.tag.split("}", 1)[1]
        # Close ILLUSTRATION_PROFILE <text> bypass: always count embedded text and enforce forbid_embedded_text
        embedded_texts = [
            "".join(el.itertext()).strip()
            for el in root_expanded.iter()
            if el.tag == "text" and "".join(el.itertext()).strip()
        ]
        embedded_text_chars = sum(len(re.sub(r"\s+", "", t)) for t in embedded_texts)
        if embedded_texts and bool(item.get("forbid_embedded_text", False)):
            raise CanvasSvgError(
                f"{item['id']}: embedded <text> inside illustration/spot SVG is forbidden ({embedded_texts[0][:30]!r}); "
                "move all labels to native card title/detail/badge slots or use ui.card_grid with built-in icons",
                diagnostic={
                    "code": "illustration_embedded_text_forbidden",
                    "node_id": item["id"],
                    "page_id": page_id,
                    "embedded_text_count": len(embedded_texts),
                    "embedded_text_chars": embedded_text_chars,
                    "sample": embedded_texts[:3],
                    "fix_hint": "Remove all <text>/<tspan> tags from spot_card_grid SVG and put text in native card title/detail/badge fields (or switch to ui.card_grid).",
                },
            )
        root_expanded.set("xmlns", SVG_NS)
        expanded_bytes = ET.tostring(root_expanded, encoding="utf-8", xml_declaration=True)
        norm_svg_bytes, val_obs = validate_svg_bytes(expanded_bytes, ILLUSTRATION_PROFILE)
        svg_rel = f"images/canvas-{val_obs['svg_sha256'][:24]}.svg"
        par_mode = "slice" if info["fit"] == "cover" else "meet"
        img_attrs = {
            "id": item["id"],
            "data-pptx-shape-id": str(source_shape_id),
            "data-pptx-shape-scope": "slide",
            "data-pptx-shape-name": item["id"],
            "data-pptx-svg-profile": ILLUSTRATION_PROFILE,
            "x": _fmt(fx), "y": _fmt(fy), "width": _fmt(fw), "height": _fmt(fh),
            "href": "../" + svg_rel,
            "preserveAspectRatio": f"{par_align} {par_mode}",
        }
        if info["clip_rx"] > 0.0 and defs_container is not None:
            clip_id = f"{item['id']}--clip"
            cp = ET.SubElement(defs_container, f"{{{SVG_NS}}}clipPath", {"id": clip_id})
            ET.SubElement(cp, f"{{{SVG_NS}}}rect", {
                "x": _fmt(fx), "y": _fmt(fy), "width": _fmt(fw), "height": _fmt(fh),
                "rx": _fmt(info["clip_rx"]), "ry": _fmt(info["clip_rx"]),
            })
            img_attrs["clip-path"] = f"url(#{clip_id})"
        img_elem = ET.Element(f"{{{SVG_NS}}}image", img_attrs)
        if item.get("alt"):
            desc = ET.SubElement(img_elem, f"{{{SVG_NS}}}desc")
            desc.text = str(item["alt"])
        ill_warnings = []
        if embedded_texts:
            ill_warnings.append(
                f"illustration svgBlip embeds {len(embedded_texts)} <text> node(s) ({embedded_text_chars} chars) which cannot be edited natively in PowerPoint"
            )
        receipt = {
            "node_id": item["id"],
            "page_id": page_id,
            "profile": ILLUSTRATION_PROFILE,
            "svg_profile": ILLUSTRATION_PROFILE,
            "dual_stream_svg": True,
            "role": info["role"],
            "render_mode": info["render_mode"],
            "fit": info["fit"],
            "align": info["align"],
            "clip_rx": info["clip_rx"],
            "sha256": info["sha256"],
            "viewBox": info["viewBox"],
            "aspect_ratio": round(info["aspect_ratio"], 6),
            "scale": round(scale, 6),
            "editability": info["editability"],
            "fallback_reasons": info["fallback_reasons"],
            "shape_count": val_obs["elements"],
            "text_count": len(embedded_texts),
            "embedded_text_chars": embedded_text_chars,
            "text_box_warnings": ill_warnings,
            "validation": val_obs,
            "slot_frame": [round(fx, 1), round(fy, 1), round(fw, 1), round(fh, 1)],
        }
        return img_elem, {svg_rel: norm_svg_bytes}, receipt

    # Native editable PowerPoint shape group path (now supporting native <a:gradFill> and semantic layer groups!)
    lim = _limits_for(info["role"], info["render_mode"])
    root = _parse_svg_root(info["raw"], limits=lim)
    if info["has_use"]:
        helpers["expand_use"](root)
    gradient_id_map = _hoist_native_gradients(root, item["id"], defs_container, tokens, helpers)
    preserve_layer_groups = bool(item.get("preserve_layer_groups", False))
    ungroup_root = bool(item.get("ungroup_root", False))
    emitted_layer_groups = []

    root_g_attrs = {
        "id": item["id"],
        "data-pptx-shape-id": str(source_shape_id),
        "data-pptx-shape-scope": "slide",
        "data-pptx-shape-name": item["id"],
        "data-pptx-bounds": f"{_fmt(fx)} {_fmt(fy)} {_fmt(fw)} {_fmt(fh)}",
    }
    if ungroup_root:
        root_g_attrs["data-htr-ungroup-root"] = "true"
    else:
        root_g_attrs["data-pptx-object"] = "group"
    group = ET.Element(f"{{{SVG_NS}}}g", root_g_attrs)

    shape_counter = [0]
    layer_counter = [0]
    text_counter = [0]
    text_warnings = []
    too_small_texts: list[dict] = []
    overflow_texts: list[dict] = []
    # Keep preferred IDs for existing drawings. Separate source scopes let the
    # native converter resolve hash-bucket collisions and drawings over 100 nodes.
    snap_scope = f"canvas-{source_shape_id}"
    snap_base = 700000 + (int(hashlib.sha256(f"{page_id}:{item['id']}".encode("utf-8")).hexdigest()[:4], 16) % 1000) * 100
    snap_seq = [snap_base]
    snap_shape_ids: dict[str, int] = {}
    pending_snap_connectors: list[tuple[ET.Element, ET.Element]] = []

    def _register_snap_node(raw_node: ET.Element, out_attrs: dict[str, str]) -> None:
        sname = (raw_node.get("data-htr-snap-node") or "").strip()
        if not sname:
            return
        if sname in snap_shape_ids:
            raise CanvasSvgError(
                f"{page_id}/{item['id']}: duplicate data-htr-snap-node {sname!r}",
                {"code": "canvas_svg_duplicate_snap_node", "node_id": item["id"], "target": sname},
            )
        snap_seq[0] += 1
        snap_shape_ids[sname] = snap_seq[0]
        out_attrs["data-pptx-shape-id"] = str(snap_seq[0])
        out_attrs["data-pptx-shape-scope"] = snap_scope
        out_attrs["data-pptx-shape-name"] = sname
    # Track visual ink bounding box inside slot (ignoring full-canvas backgrounds & thin full-width dividers)
    ink = [float("inf"), float("inf"), float("-inf"), float("-inf")]

    def record_ink(x1, y1, x2, y2, *, is_rect=False, is_line=False):
        lx1, lx2 = (x1, x2) if x1 <= x2 else (x2, x1)
        ly1, ly2 = (y1, y2) if y1 <= y2 else (y2, y1)
        if is_rect and (lx2 - lx1) >= fw * 0.90 and (ly2 - ly1) >= fh * 0.90:
            return
        if is_line and (ly2 - ly1) <= 2.5 and (lx2 - lx1) >= fw * 0.85:
            return
        if lx1 < ink[0]:
            ink[0] = lx1
        if ly1 < ink[1]:
            ink[1] = ly1
        if lx2 > ink[2]:
            ink[2] = lx2
        if ly2 > ink[3]:
            ink[3] = ly2

    def record_path_ink(cmds):
        for cmd in cmds:
            args = cmd.args
            for idx_a in range(0, len(args) - 1, 2):
                px, py = args[idx_a], args[idx_a + 1]
                record_ink(px, py, px, py)

    # Track recent enclosing box shapes & rounded pill badges in each group scope
    slot_tolerance = 2.5
    pill_min_vgap = 5.0

    def next_child_id(tag_name, orig_id=None):
        shape_counter[0] += 1
        suffix = re.sub(r"[^A-Za-z0-9_.-]+", "-", orig_id) if orig_id else f"{tag_name}-{shape_counter[0]}"
        return f"{item['id']}--{suffix}-{shape_counter[0]}"

    def _apply_layer_shape_name(raw_node: ET.Element, out_attrs: dict[str, str]) -> None:
        if "data-pptx-shape-name" in out_attrs:
            return
        explicit_name = (raw_node.get("data-pptx-shape-name") or "").strip()
        if explicit_name:
            out_attrs["data-pptx-shape-name"] = explicit_name
        elif preserve_layer_groups and (raw_node.get("id") or "").strip():
            out_attrs["data-pptx-shape-name"] = raw_node.get("id").strip()

    def visit(node, parent_matrix, inherited, parent_opacity, sibling_boxes, pill_boxes, target_group=group):
        tag = _local_tag(node)
        if tag in {"defs", "symbol", "title", "desc", "linearGradient", "radialGradient", "stop"}:
            return
        local_m = helpers["parse_transform_matrix"](node.get("transform", "")) if tag != "svg" else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        m = helpers["matrix_multiply"](parent_matrix, local_m)
        style = _merged_style(node, inherited, helpers)
        # A hidden subtree must not reappear as visible DrawingML or supply a
        # snap target. Descendants may override visibility, but not display:none.
        if style.pop("display", "").strip().lower() == "none":
            return
        if _parse_number(style.get("opacity"), 1.0) <= 0:
            return

        if tag in {"svg", "g"}:
            local_op = _parse_number(style.get("opacity"), 1.0)
            child_opacity = max(0.0, min(1.0, parent_opacity * local_op))
            # Avoid double-applying group opacity on children
            child_style = {k: v for k, v in style.items() if k != "opacity"}
            local_boxes = []
            local_pills = []
            child_target = target_group
            explicit_no_layers = item.get("preserve_layer_groups") is False
            wants_layer_group = (
                tag == "g"
                and not explicit_no_layers
                and (
                    (preserve_layer_groups and bool((node.get("data-pptx-shape-name") or node.get("data-htr-layer") or node.get("id") or "").strip()))
                    or bool((node.get("data-htr-layer") or "").strip())
                    or node.get("data-pptx-object") == "group"
                )
            )
            layer_sub = None
            layer_name = ""
            before_shapes = shape_counter[0]
            if wants_layer_group:
                layer_name = (node.get("data-pptx-shape-name") or node.get("data-htr-layer") or node.get("id") or "").strip()
                layer_counter[0] += 1
                suffix = re.sub(r"[^A-Za-z0-9_.-]+", "-", node.get("id") or layer_name) or f"layer-{layer_counter[0]}"
                sub_id = f"{item['id']}--{suffix}"
                sub_attrs = {
                    "id": sub_id,
                    "data-pptx-object": "group",
                    "data-pptx-shape-name": layer_name or sub_id,
                }
                if ungroup_root and target_group is group:
                    sub_attrs["data-pptx-bounds"] = f"{_fmt(fx)} {_fmt(fy)} {_fmt(fw)} {_fmt(fh)}"
                layer_sub = ET.Element(f"{{{SVG_NS}}}g", sub_attrs)
                child_target = layer_sub
            for child in node:
                visit(child, m, child_style, child_opacity, local_boxes, local_pills, child_target)
            if layer_sub is not None and len(layer_sub) > 0:
                target_group.append(layer_sub)
                emitted_layer_groups.append({
                    "id": layer_sub.get("id"),
                    "name": layer_sub.get("data-pptx-shape-name"),
                    "shape_count": shape_counter[0] - before_shapes,
                })
            return
        if style.get("visibility", "").strip().lower() in {"hidden", "collapse"}:
            return

        a, b, c, d, e, f = m
        sx = math.hypot(a, b)
        sy = math.hypot(c, d)
        avg_scale = math.sqrt(sx * sy)
        axis_aligned = abs(b) < 1e-6 and abs(c) < 1e-6 and a > 0 and d > 0
        cid = next_child_id(tag, node.get("id"))

        if tag == "rect":
            x = _parse_number(node.get("x"), 0.0)
            y = _parse_number(node.get("y"), 0.0)
            w = _parse_number(node.get("width"), 0.0)
            h = _parse_number(node.get("height"), 0.0)
            if w <= 0 or h <= 0:
                return
            rx = _parse_number(node.get("rx"), 0.0)
            ry = _parse_number(node.get("ry"), rx)
            if "rx" not in node.attrib and "ry" in node.attrib:
                rx = ry
            attrs = {"id": cid}
            _register_snap_node(node, attrs)
            _apply_layer_shape_name(node, attrs)
            _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, gradient_id_map=gradient_id_map)
            if axis_aligned:
                nx, ny, nw, nh = a * x + e, d * y + f, a * w, d * h
                attrs.update({"x": _fmt(nx), "y": _fmt(ny), "width": _fmt(nw), "height": _fmt(nh)})
                if rx > 0 or ry > 0:
                    attrs["rx"] = _fmt(a * rx)
                    if abs(a * rx - d * ry) > 1e-4:
                        attrs["ry"] = _fmt(d * ry)
                ET.SubElement(target_group, f"{{{SVG_NS}}}rect", attrs)
                box_id = node.get("id") or cid
                sibling_boxes.append((nx, ny, nx + nw, ny + nh, box_id))
                # Track rounded pill/badge shapes (raw 14..34px or scaled 14..52px tall, rx>=3, pill-like aspect)
                scaled_rx = a * rx
                is_pill_h = (14.0 <= nh <= 52.0) and (12.0 <= h <= 38.0)
                if is_pill_h and scaled_rx >= 3.0 and nw < fw * 0.65 and nw >= max(24.0, nh * 1.15):
                    pill_boxes.append((nx, ny, nx + nw, ny + nh, box_id))
                record_ink(nx, ny, nx + nw, ny + nh, is_rect=True)
            else:
                cmds = _rect_to_path_commands(x, y, w, h, rx, ry, helpers["PathCommand"])
                transformed = helpers["transform_path_commands"](cmds, m)
                attrs["d"] = _commands_to_d(transformed)
                ET.SubElement(target_group, f"{{{SVG_NS}}}path", attrs)
                record_path_ink(transformed)
            return

        if tag in {"circle", "ellipse"}:
            cx = _parse_number(node.get("cx"), 0.0)
            cy = _parse_number(node.get("cy"), 0.0)
            rx = _parse_number(node.get("r"), 0.0) if tag == "circle" else _parse_number(node.get("rx"), 0.0)
            ry = rx if tag == "circle" else _parse_number(node.get("ry"), 0.0)
            if rx <= 0 or ry <= 0:
                return
            attrs = {"id": cid}
            _register_snap_node(node, attrs)
            _apply_layer_shape_name(node, attrs)
            _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, gradient_id_map=gradient_id_map)
            if axis_aligned and abs(a - d) < 1e-5:
                ncx, ncy, nrx, nry = a * cx + e, d * cy + f, a * rx, d * ry
                if tag == "circle":
                    attrs.update({"cx": _fmt(ncx), "cy": _fmt(ncy), "r": _fmt(nrx)})
                    ET.SubElement(target_group, f"{{{SVG_NS}}}circle", attrs)
                else:
                    attrs.update({"cx": _fmt(ncx), "cy": _fmt(ncy), "rx": _fmt(nrx), "ry": _fmt(nry)})
                    ET.SubElement(target_group, f"{{{SVG_NS}}}ellipse", attrs)
                sibling_boxes.append((ncx - nrx, ncy - nry, ncx + nrx, ncy + nry, node.get("id") or cid))
                record_ink(ncx - nrx, ncy - nry, ncx + nrx, ncy + nry)
            else:
                cmds = _ellipse_to_path_commands(cx, cy, rx, ry, helpers["PathCommand"])
                transformed = helpers["transform_path_commands"](cmds, m)
                attrs["d"] = _commands_to_d(transformed)
                ET.SubElement(target_group, f"{{{SVG_NS}}}path", attrs)
                record_path_ink(transformed)
            return

        if tag == "line":
            x1, y1 = helpers["transform_point"](m, _parse_number(node.get("x1"), 0.0), _parse_number(node.get("y1"), 0.0))
            x2, y2 = helpers["transform_point"](m, _parse_number(node.get("x2"), 0.0), _parse_number(node.get("y2"), 0.0))
            attrs = {"id": cid, "x1": _fmt(x1), "y1": _fmt(y1), "x2": _fmt(x2), "y2": _fmt(y2)}
            _apply_layer_shape_name(node, attrs)
            _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, is_line=True)
            is_snap_conn = str(node.get("data-htr-connector") or "").strip().lower() in {"1", "true", "yes"}
            if is_snap_conn:
                raw_prst = str(node.get("data-htr-prst") or "").strip()
                if not raw_prst:
                    # Avoid stiff diagonal straight lines between offset nodes: default to smooth native curvedConnector3
                    raw_prst = "curvedConnector3" if (abs(x2 - x1) > 2.0 and abs(y2 - y1) > 2.0) else "line"
                prst = raw_prst
                sx_c, sy_c = min(x1, x2), min(y1, y2)
                sw_c, sh_c = abs(x2 - x1), abs(y2 - y1)
                attrs["data-pptx-object"] = "connector"
                attrs["data-pptx-prst"] = prst
                attrs["data-pptx-frame"] = f"{_fmt(sx_c)} {_fmt(sy_c)} {_fmt(sw_c)} {_fmt(sh_c)}"
                attrs["data-pptx-shape-scope"] = "slide"
                end_mk = str(node.get("data-htr-end-arrow") or node.get("data-end-marker") or "").strip().lower()
                if end_mk in {"arrow", "triangle", "stealth"} and defs_container is not None:
                    stroke_col = attrs.get("stroke") or "#0077C8"
                    mk_id = f"csvg-arrow-end-{stroke_col.lstrip('#')}"
                    if not any(ch.get("id") == mk_id for ch in defs_container):
                        mk = ET.SubElement(defs_container, f"{{{SVG_NS}}}marker", {
                            "id": mk_id, "markerWidth": "8", "markerHeight": "8",
                            "refX": "7", "refY": "4", "orient": "auto", "markerUnits": "strokeWidth",
                        })
                        ET.SubElement(mk, f"{{{SVG_NS}}}path", {"d": "M0 0 L8 4 L0 8 Z", "fill": stroke_col})
                    attrs["marker-end"] = f"url(#{mk_id})"
            line_el = ET.SubElement(target_group, f"{{{SVG_NS}}}line", attrs)
            if is_snap_conn:
                pending_snap_connectors.append((line_el, node))
            record_ink(x1, y1, x2, y2, is_line=True)
            return

        if tag in {"polyline", "polygon"}:
            raw_pts = helpers["parse_svg_points"](node.get("points", ""), min_points=3 if tag == "polygon" else 2)
            tpts = [helpers["transform_point"](m, px, py) for px, py in raw_pts]
            attrs = {"id": cid, "points": " ".join(f"{_fmt(px)},{_fmt(py)}" for px, py in tpts)}
            _apply_layer_shape_name(node, attrs)
            _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, is_line=(tag == "polyline"), gradient_id_map=gradient_id_map)
            ET.SubElement(target_group, f"{{{SVG_NS}}}{tag}", attrs)
            for px, py in tpts:
                record_ink(px, py, px, py)
            return

        if tag == "path":
            d_raw = node.get("d", "")
            parsed = helpers["parse_svg_path"](d_raw)
            if not parsed:
                return
            abs_cmds = helpers["svg_path_to_absolute"](parsed)
            norm_cmds = helpers["normalize_path_commands"](abs_cmds)
            transformed = helpers["transform_path_commands"](norm_cmds, m)
            attrs = {"id": cid, "d": _commands_to_d(transformed)}
            _apply_layer_shape_name(node, attrs)
            _apply_paint_attrs(attrs, style, avg_scale, parent_opacity, tokens, gradient_id_map=gradient_id_map)
            ET.SubElement(target_group, f"{{{SVG_NS}}}path", attrs)
            record_path_ink(transformed)
            return

        if tag == "text":
            raw_size = _parse_number(style.get("font-size"), 16.0)
            scaled_size = raw_size * sy
            effective_pt = scaled_size * 0.75
            full_text = "".join(node.itertext()).strip()
            if not full_text:
                return
            text_counter[0] += 1
            if effective_pt < min_text_pt - 1e-6:
                req_svg_px = round((min_text_pt / 0.75) / max(sy, 1e-6), 1)
                too_small_texts.append({
                    "svg_text_id": node.get("id") or cid,
                    "text_excerpt": full_text[:40],
                    "raw_font_px": raw_size,
                    "scale": round(sy, 4),
                    "effective_pt": round(effective_pt, 2),
                    "minimum_pt": min_text_pt,
                    "required_min_svg_font_px": req_svg_px,
                })
                return
            family = _resolve_family(style.get("font-family"), tokens)
            weight = _normalize_weight(style.get("font-weight"))
            anchor = style.get("text-anchor", "start")
            if anchor not in {"start", "middle", "end"}:
                anchor = "start"
            dom_base = (style.get("dominant-baseline") or "").strip().lower()
            baseline_shift_px = 0.0
            if dom_base in {"middle", "central"}:
                baseline_shift_px = 0.35 * scaled_size
            elif dom_base in {"hanging", "text-before-edge"}:
                baseline_shift_px = 0.85 * scaled_size

            raw_x = _parse_number(node.get("x"), 0.0)
            raw_y = _parse_number(node.get("y"), 0.0)
            lines = _extract_text_lines(node, raw_x, raw_y, scaled_size, sy)

            # Check rotation angle (support pure rotation cleanly without scale/matrix on text!)
            rot_deg = math.degrees(math.atan2(b, a))
            rot_rad = math.radians(rot_deg)
            shift_dx = -math.sin(rot_rad) * baseline_shift_px if abs(rot_deg) >= 1e-3 else 0.0
            shift_dy = math.cos(rot_rad) * baseline_shift_px if abs(rot_deg) >= 1e-3 else baseline_shift_px
            first_tx, first_ty = helpers["transform_point"](m, lines[0]["x"], lines[0]["y"])
            first_tx += shift_dx
            first_ty += shift_dy

            raw_ls = _parse_number(style.get("letter-spacing"), 0.0)
            scaled_ls = raw_ls * scale

            # Measure every line and check bounding box against slot and enclosing sibling shape.
            measured_widths = []
            line_coords = []
            for line_info in lines:
                ltx, lty = helpers["transform_point"](m, line_info["x"], line_info["y"])
                ltx += shift_dx
                lty += shift_dy
                line_coords.append((ltx, lty))
                w_px = helpers["measure_text"](
                    line_info["text"],
                    size=scaled_size,
                    family=family,
                    weight=weight,
                    letter_spacing=scaled_ls,
                ) if line_info["text"] else 0.0
                measured_widths.append(w_px)

            max_w = max(measured_widths, default=0.0)
            dy_px = (line_coords[1][1] - line_coords[0][1]) if len(line_coords) > 1 else scaled_size * 1.25
            tbox = helpers["text_box"](
                x=first_tx, baseline_y=first_ty, size=scaled_size,
                lines=len(lines), dy=dy_px, width=max_w, anchor=anchor,
            )
            record_ink(tbox["x"], tbox["top"], tbox["x"] + tbox["width"], tbox["bottom"])

            # Slot overflow check (axis-aligned text)
            if abs(rot_deg) < 1e-3:
                overflow_left = max(0.0, fx - tbox["x"])
                overflow_right = max(0.0, (tbox["x"] + tbox["width"]) - (fx + fw))
                overflow_top = max(0.0, fy - tbox["top"])
                overflow_bottom = max(0.0, tbox["bottom"] - (fy + fh))
                max_overflow = max(overflow_left, overflow_right, overflow_top, overflow_bottom)
                if max_overflow > slot_tolerance:
                    edge = max(
                        (("left", overflow_left), ("right", overflow_right), ("top", overflow_top), ("bottom", overflow_bottom)),
                        key=lambda kv: kv[1],
                    )[0]
                    overflow_texts.append({
                        "svg_text_id": node.get("id") or cid,
                        "text_excerpt": full_text[:40],
                        "edge": edge,
                        "overflow_px": round(max_overflow, 2),
                        "shift_svg_px": round(max_overflow / max(scale, 1e-6), 1),
                        "text_box": {k: round(v, 2) for k, v in tbox.items()},
                    })

                # Check nearest enclosing sibling shape box (non-destructive warning, or error if strict)
                for bx1, by1, bx2, by2, box_id in reversed(sibling_boxes):
                    if bx1 <= first_tx <= bx2 and by1 <= (first_ty - 0.35 * scaled_size) <= by2:
                        box_ov = max(
                            0.0,
                            bx1 - tbox["x"],
                            (tbox["x"] + tbox["width"]) - bx2,
                            by1 - tbox["top"],
                            tbox["bottom"] - by2,
                        )
                        if box_ov > slot_tolerance:
                            warn = {
                                "code": "canvas_svg_shape_text_overflow",
                                "svg_text_id": node.get("id") or cid,
                                "enclosing_shape_id": box_id,
                                "text_excerpt": full_text[:40],
                                "overflow_px": round(box_ov, 2),
                            }
                            text_warnings.append(warn)
                            if strict_shape_bounds:
                                raise CanvasSvgError(
                                    f"{page_id}/{item['id']}: <text> {full_text!r} overflows enclosing shape {box_id!r} by {box_ov:.1f}px",
                                    warn,
                                )
                        break

                # Detect pill/badge bottom edge touching or crowding horizontally overlapping <text> directly below it
                t_x1, t_x2 = tbox["x"], tbox["x"] + tbox["width"]
                t_top, t_bot = tbox["top"], tbox["bottom"]
                t_mid_y = (t_top + t_bot) / 2.0
                for px1, py1, px2, py2, pill_id in reversed(pill_boxes):
                    # Text sits below the pill (not inside the pill itself) and overlaps horizontally
                    if t_mid_y > py2 and (min(px2, t_x2) - max(px1, t_x1)) > 4.0:
                        v_gap = t_top - py2
                        eff_min_gap = pill_min_vgap * max(1.0, scale)
                        if -max(8.0, 6.0 * scale) <= v_gap < eff_min_gap:
                            text_warnings.append({
                                "code": "canvas_svg_pill_text_crowding",
                                "pill_shape_id": pill_id,
                                "svg_text_id": node.get("id") or cid,
                                "text_excerpt": full_text[:40],
                                "gap_px": round(v_gap, 2),
                                "min_recommended_gap_px": 8.0,
                            })
                            break

            # Emit clean native <text> element (no scale/matrix transform!)
            fill_color, fill_rgb_alpha = _normalize_color(style.get("fill", "#000000"), tokens)
            local_op = _parse_number(style.get("opacity"), 1.0)
            fill_op = _parse_number(style.get("fill-opacity"), 1.0)
            if fill_rgb_alpha is not None:
                fill_op *= fill_rgb_alpha
            eff_text_op = max(0.0, min(1.0, parent_opacity * local_op * fill_op))
            text_attrs = {
                "id": cid,
                "x": _fmt(first_tx),
                "y": _fmt(first_ty),
                "font-family": family,
                "font-size": _fmt(scaled_size),
                "font-weight": weight,
                "fill": fill_color or "#000000",
                "text-anchor": anchor,
            }
            if style.get("font-style") in {"italic", "oblique"}:
                text_attrs["font-style"] = "italic"
            if abs(scaled_ls) > 1e-4:
                text_attrs["letter-spacing"] = _fmt(scaled_ls)
            if eff_text_op < 0.999:
                text_attrs["fill-opacity"] = _fmt(eff_text_op)
            if abs(rot_deg) >= 1e-3:
                text_attrs["transform"] = f"rotate({_fmt(rot_deg)} {_fmt(first_tx)} {_fmt(first_ty)})"
            _apply_layer_shape_name(node, text_attrs)

            text_out = ET.SubElement(target_group, f"{{{SVG_NS}}}text", text_attrs)
            if len(lines) == 1 and len(lines[0]["runs"]) <= 1:
                text_out.text = lines[0]["text"]
            else:
                prev_y = first_ty
                for idx, (line_info, (ltx, lty)) in enumerate(zip(lines, line_coords)):
                    dy_val = 0.0 if idx == 0 else (lty - prev_y)
                    prev_y = lty
                    span_attrs = {"x": _fmt(ltx), "dy": _fmt(dy_val)}
                    if len(line_info["runs"]) == 1:
                        run_elem = line_info["runs"][0]["elem"]
                        run_style = _merged_style(run_elem, style, helpers)
                        rfill, _ = _normalize_color(run_style.get("fill", fill_color), tokens)
                        if rfill and rfill != text_attrs["fill"]:
                            span_attrs["fill"] = rfill
                        rw = _normalize_weight(run_style.get("font-weight", weight))
                        if rw != weight:
                            span_attrs["font-weight"] = rw
                        sp = ET.SubElement(text_out, f"{{{SVG_NS}}}tspan", span_attrs)
                        sp.text = line_info["text"]
                    else:
                        line_sp = ET.SubElement(text_out, f"{{{SVG_NS}}}tspan", span_attrs)
                        for run in line_info["runs"]:
                            run_style = _merged_style(run["elem"], style, helpers)
                            r_attrs = {}
                            rfill, _ = _normalize_color(run_style.get("fill", fill_color), tokens)
                            if rfill and rfill != text_attrs["fill"]:
                                r_attrs["fill"] = rfill
                            rw = _normalize_weight(run_style.get("font-weight", weight))
                            if rw != weight:
                                r_attrs["font-weight"] = rw
                            sub = ET.SubElement(line_sp, f"{{{SVG_NS}}}tspan", r_attrs)
                            sub.text = run["text"]

    visit(root, fit_matrix, {}, 1.0, [], [])
    if too_small_texts:
        worst = min(too_small_texts, key=lambda x: x["effective_pt"])
        max_req_px = max(x["required_min_svg_font_px"] for x in too_small_texts)
        raise CanvasSvgError(
            f"{page_id}/{item['id']}: {len(too_small_texts)} <text> element(s) scale below {min_text_pt:g}pt floor "
            f"(worst {worst['svg_text_id']!r} {worst['text_excerpt']!r} is {worst['effective_pt']:.2f}pt; "
            f"raw={worst['raw_font_px']:g}px, scale={worst['scale']:.3f}). "
            f"Set SVG font-size >= {max_req_px:g}px (or shrink viewBox / enlarge slot).",
            {
                "code": "canvas_svg_text_too_small",
                "page_id": page_id,
                "node_id": item["id"],
                "svg_text_id": worst["svg_text_id"],
                "text_excerpt": worst["text_excerpt"],
                "raw_font_px": worst["raw_font_px"],
                "scale": worst["scale"],
                "effective_pt": worst["effective_pt"],
                "minimum_pt": min_text_pt,
                "required_min_svg_font_px": max_req_px,
                "too_small_count": len(too_small_texts),
                "offending_texts": too_small_texts[:12],
            },
        )
    if overflow_texts:
        worst_ov = max(overflow_texts, key=lambda x: x["overflow_px"])
        raise CanvasSvgError(
            f"{page_id}/{item['id']}: {len(overflow_texts)} <text> element(s) overflow slot frame "
            f"(worst {worst_ov['svg_text_id']!r} {worst_ov['text_excerpt']!r} overflows {worst_ov['edge']} edge by "
            f"{worst_ov['overflow_px']:.1f}px / ~{worst_ov['shift_svg_px']:.1f} viewBox units). "
            "Move inward, shorten label, or reduce font-size (>= required_min_svg_font_px).",
            {
                "code": "canvas_svg_text_overflow",
                "page_id": page_id,
                "node_id": item["id"],
                "svg_text_id": worst_ov["svg_text_id"],
                "text_excerpt": worst_ov["text_excerpt"],
                "edge": worst_ov["edge"],
                "shift_svg_px": worst_ov["shift_svg_px"],
                "text_box": worst_ov["text_box"],
                "slot_frame": [round(fx, 2), round(fy, 2), round(fw, 2), round(fh, 2)],
                "overflow_px": worst_ov["overflow_px"],
                "overflow_count": len(overflow_texts),
                "offending_texts": [{k: v for k, v in o.items() if k != "text_box"} for o in overflow_texts[:12]],
            },
        )
    # Detect trailing single-character widow lines (e.g. lone "倍"/"单"/"50%" wrapped to its own last line)
    _emitted_texts = []
    for _el in group.iter():
        if _el.tag == f"{{{SVG_NS}}}text":
            _txt = "".join(_el.itertext()).strip()
            if not _txt:
                continue
            try:
                _tx = float(_el.get("x") or "0")
                _ty = float(_el.get("y") or "0")
                _tfs = float(_el.get("font-size") or "12")
            except ValueError:
                continue
            _emitted_texts.append((_tx, _ty, _tfs, _el.get("text-anchor") or "start", _txt, _el.get("id") or ""))
    _emitted_texts.sort(key=lambda r: (round(r[0], 1), r[1]))
    for _idx in range(1, len(_emitted_texts)):
        px, py, pfs, pan, ptxt, _ = _emitted_texts[_idx - 1]
        cx, cy, cfs, can, ctxt, cid_w = _emitted_texts[_idx]
        if (abs(cx - px) <= 1.5 and pan == can and abs(cfs - pfs) <= 0.6
                and (pfs * 0.9) <= (cy - py) <= (pfs * 1.9)
                and len(ptxt) >= 5 and ptxt[-1] not in "。！？；：.,!?;:)）】"
                and (len(ctxt) == 1 and "\u4e00" <= ctxt <= "\u9fff"
                     or re.fullmatch(r"(?:\d{1,3}%|[倍单天元万亿项个次页])", ctxt))):
            text_warnings.append({
                "code": "canvas_svg_trailing_widow",
                "svg_text_id": cid_w,
                "prev_excerpt": ptxt[-16:],
                "widow_text": ctxt,
                "text_excerpt": f"{ptxt[-10:]} / {ctxt}",
            })
    snap_diagnostics = _canvas_snaps(group, root, pending_snap_connectors, snap_scope)
    if len(group) == 0:
        raise CanvasSvgError(f"{page_id}/{item['id']}: canvas_svg produced no drawable native shapes")

    icon_count = sum(1 for el in root.iter() if el.get("data-htr-icon"))
    receipt = {
        "node_id": item["id"],
        "page_id": page_id,
        "profile": PROFILE,
        "dual_stream_svg": False,
        "role": info["role"],
        "render_mode": info["render_mode"],
        "fit": info["fit"],
        "align": info["align"],
        "clip_rx": info["clip_rx"],
        "native_gradients": sorted(gradient_id_map.values()),
        "sha256": info["sha256"],
        "viewBox": info["viewBox"],
        "aspect_ratio": round(info["aspect_ratio"], 6),
        "scale": round(scale, 6),
        "editability": "native_shapes",
        "fallback_reasons": [],
        "shape_count": shape_counter[0],
        "text_count": text_counter[0],
        "icon_count": icon_count,
        "dynamic_snap_connectors": snap_diagnostics["any_bound"],
        "snap_diagnostics": snap_diagnostics,
        "text_box_warnings": text_warnings,
        "slot_frame": [round(fx, 1), round(fy, 1), round(fw, 1), round(fh, 1)],
    }
    if emitted_layer_groups:
        receipt["layer_groups"] = emitted_layer_groups
    if ink[2] > ink[0] and fw > 0 and fh > 0:
        clamped_x1 = max(fx, min(fx + fw, ink[0]))
        clamped_x2 = max(fx, min(fx + fw, ink[2]))
        clamped_y1 = max(fy, min(fy + fh, ink[1]))
        clamped_y2 = max(fy, min(fy + fh, ink[3]))
        ink_w = max(0.0, clamped_x2 - clamped_x1)
        ink_h = max(0.0, clamped_y2 - clamped_y1)
        left_void = max(0.0, clamped_x1 - fx)
        right_void = max(0.0, (fx + fw) - clamped_x2)
        receipt["ink_bounds"] = [round(clamped_x1, 1), round(clamped_y1, 1), round(clamped_x2, 1), round(clamped_y2, 1)]
        receipt["ink_width_ratio"] = round(ink_w / fw, 3)
        receipt["ink_height_ratio"] = round(ink_h / fh, 3)
        receipt["max_side_void_ratio"] = round(max(left_void, right_void) / fw, 3)
    return group, {}, receipt
