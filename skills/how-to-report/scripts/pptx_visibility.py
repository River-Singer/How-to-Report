"""Proof of static text-frame coverage on one DrawingML slide.

Only a later solid rectangle can certify coverage.  XML presence, an overlap
fraction, or the absence of a proven obstruction never certifies legibility.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
import re
from xml.etree import ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_TRUE = {"1", "true", "on"}
_BOOL = _TRUE | {"0", "false", "off"}
_DRAWINGS = {P + tag for tag in ("spTree", "grpSp", "sp", "graphicFrame", "pic", "cxnSp", "contentPart")}
_FILLS = {A + tag for tag in ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill")}
Box = tuple[Fraction, Fraction, Fraction, Fraction]
_IDENTITY = (Fraction(0), Fraction(0), Fraction(1), Fraction(1))


def native_uint(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        n = int(value)
        if n <= 0xFFFFFFFF:
            return n
    return None


@dataclass(frozen=True)
class Layer:
    native_id: str
    parents: tuple[str, ...]
    box: Box | None
    mask: str
    text: bool = False
    text_issue: str = ""

    def ref(self) -> dict:
        return {"native_id": self.native_id, "parents": list(self.parents)}


def _transform_int(value, *, rotation=False):
    # int() also accepts Python separators, whitespace and non-ASCII digits.
    pattern = r"[+-]?[0-9]{1,10}" if rotation else r"[+-]?[0-9]{1,14}"
    if not re.fullmatch(pattern, value):
        raise ValueError("invalid transform integer")
    return int(value)


def _pair(xfrm, tag, keys):
    item = xfrm.find(A + tag)
    return tuple(_transform_int(item.attrib[key]) for key in keys)


def _transform(xfrm, world, *, group=False, root=False):
    """Map DrawingML chOff/chExt into the parent coordinate system in exact EMU."""
    if world is None:
        return None
    if xfrm is None:
        return world if root else None
    try:
        if (_transform_int(xfrm.get("rot", "0"), rotation=True) % 21600000
                or any(xfrm.get(k, "0") not in _BOOL for k in ("flipH", "flipV"))):
            return None
        x, y = _pair(xfrm, "off", ("x", "y"))
        w, h = _pair(xfrm, "ext", ("cx", "cy"))
        left, top, sx, sy = world
        if group:
            u, v = _pair(xfrm, "chOff", ("x", "y"))
            cw, ch = _pair(xfrm, "chExt", ("cx", "cy"))
            if root and not any((x, y, w, h, u, v, cw, ch)):
                return world  # Standard identity sentinel of the slide spTree.
            if min(w, h, cw, ch) <= 0:
                return None
            ax, ay = sx * Fraction(w, cw), sy * Fraction(h, ch)
            if xfrm.get("flipH") in _TRUE:
                x, ax = x + w, -ax
            if xfrm.get("flipV") in _TRUE:
                y, ay = y + h, -ay
            return left + sx * x - ax * u, top + sy * y - ay * v, ax, ay
        if min(w, h) <= 0:
            return None
        x1, x2 = sorted((left + sx * x, left + sx * (x + w)))
        y1, y2 = sorted((top + sy * y, top + sy * (y + h)))
        return x1, y1, x2, y2
    except (KeyError, ValueError, AttributeError):
        return None


def _paint_effects(props) -> bool:
    if props is None or props.get("bwMode") in {"hidden", "auto"}:
        return True
    return any(item.tag in {A + "scene3d", A + "sp3d", A + "effectDag"}
               or (item.tag == A + "effectLst" and len(item)) for item in props)


def _opaque_color(color, scheme: set[str]) -> bool:
    if color.tag == A + "schemeClr":
        ok = color.get("val") in scheme
    elif color.tag == A + "srgbClr":
        ok = bool(re.fullmatch("[a-fA-F0-9]{6}", color.get("val", "")))
    elif color.tag == A + "sysClr":
        ok = bool(color.get("val") and color.get("lastClr"))
    else:
        return False
    return ok and all(child.tag == A + "alpha" and child.get("val") == "100000" for child in color)


def opaque_theme_slots(themes: list[ET.Element]) -> set[str]:
    """Only direct scheme slots opaque in every available theme, never inferred aliases."""
    if not themes:
        return set()
    slots = []
    for theme in themes:
        scheme = theme.find(f"{A}themeElements/{A}clrScheme")
        if scheme is None:
            return set()
        slots.append({s.tag.removeprefix(A) for s in scheme
                      if len(s) == 1 and _opaque_color(s[0], set())})
    return set.intersection(*slots)


def _mask(shape, props, scheme):
    fills = [el for el in props if el.tag in _FILLS]
    if len(fills) != 1:
        return "undetermined_fill"
    fill = fills[0]
    if fill.tag == A + "noFill":
        return "none"
    if fill.tag != A + "solidFill" or len(fill) != 1:
        return "unsupported_fill"
    alpha = fill[0].find(A + "alpha")
    if alpha is not None and len(fill[0]) == 1 and alpha.get("val") == "0":
        return "none"
    if not _opaque_color(fill[0], scheme):
        return "nonopaque_or_unresolved_color"
    geom = props.find(A + "prstGeom")
    if geom is None or geom.get("prst") != "rect" or props.find(A + "custGeom") is not None:
        return "nonrectangular"
    if shape.get("useBgFill") in _TRUE or shape.find(f"{P}nvSpPr/{P}nvPr/{P}ph") is not None:
        return "inherited_paint"
    return "opaque"


def _text_issue(body, xfrm) -> str:
    """Reject uncertain text overhang; only the frame, not actual glyph ink, is measured.

    Require clipping or a bounded, plain, single line with room for the
    declared font and insets. Reject auto-grown text that may escape its box.
    """
    pr = body.find(A + "bodyPr")
    if (pr is None or pr.get("vert", "horz") != "horz" or pr.get("rot", "0") != "0"
            or pr.find(A + "prstTxWarp") is not None or _paint_effects(pr)
            or pr.get("numCol", "1") != "1"):
        return "unresolved_text_transform"
    for props in body.iter(A + "rPr"):
        if (props.find(A + "noFill") is not None
                or any(el.tag.startswith(A + "alpha") and not (
                    el.tag == A + "alpha" and el.get("val") == "100000") for el in props.iter())):
            return "unresolved_text_paint"
    if pr.get("horzOverflow") == "clip" and pr.get("vertOverflow") == "clip":
        return ""
    paras = body.findall(A + "p")
    if (len(paras) != 1 or paras[0].find(A + "br") is not None
            or paras[0].find(A + "fld") is not None):
        return "unbounded_text_extent"
    try:
        width, height = _pair(xfrm, "ext", ("cx", "cy"))
        for key in ("lIns", "rIns", "tIns", "bIns"):
            inset = int(pr.get(key, "91440" if key in {"lIns", "rIns"} else "45720"))
            if inset < 0:
                return "unbounded_text_inset"
            if key in {"lIns", "rIns"}:
                width -= inset
            else:
                height -= inset
        ppr = paras[0].find(A + "pPr")
        if ppr is not None and (any(int(ppr.get(k, "0")) for k in ("indent", "marL", "marR"))
                                or any(t.tag in {A + "buChar", A + "buAutoNum", A + "buBlip"} for t in ppr)):
            return "unbounded_text_margin"
        needed, tallest = 0, 0
        for run in paras[0].findall(A + "r"):
            rpr = run.find(A + "rPr")
            text = run.findtext(A + "t", "")
            if not text:
                continue
            if (rpr is None or any(rpr.get(k, "0") != "0" for k in ("spc", "baseline"))
                    or rpr.get("i") in _TRUE or _paint_effects(rpr)
                    or any(c in text for c in "\r\n\t")):
                return "unbounded_text_style"
            size = int(rpr.get("sz", "0")) * 127  # hundredth pt -> EMU
            if size <= 0:
                return "unknown_font_size"
            needed += size * len(text)
            tallest = max(tallest, size)
        if not tallest or needed * 105 > width * 100 or tallest * 14 > height * 10:
            return "possible_text_overflow"
    except (ValueError, KeyError, AttributeError):
        return "unbounded_text_extent"
    return ""


def _intersection(a: Box, b: Box) -> Box | None:
    lo_x, lo_y = max(a[0], b[0]), max(a[1], b[1])
    hi_x, hi_y = min(a[2], b[2]), min(a[3], b[3])
    return (lo_x, lo_y, hi_x, hi_y) if lo_x < hi_x and lo_y < hi_y else None


def _covers(target: Box, clips: list[Box]) -> bool:
    """Sweep exact x-strips and union y-intervals. Even a one-EMU slit survives."""
    if target in clips:
        return True
    ys = sorted(clips, key=lambda r: r[1])
    xs = {target[0], target[2]}
    for r in clips:
        xs.update((r[0], r[2]))
    for x0, x1 in pairwise(sorted(xs)):
        end = target[1]
        for lft, top, rgt, bottom in ys:
            if lft <= x0 and x1 <= rgt:
                if top > end:
                    return False
                end = max(end, bottom)
                if end == target[3]:
                    break
        if end < target[3]:
            return False
    return True


def coverage(layers: list[Layer], *, budget: int = 200_000) -> dict:
    """Bound work; blocked and unresolved targets are reported independently."""
    hits, unresolved = [], []
    masks: list[Layer] = []
    for target in reversed(layers):
        if target.text:
            status = target.text_issue
            clips, refs, partial = [], [], set()
            if target.box is None:
                status = "unresolved_transform"
            elif len(masks) > budget:
                status = "inspection_budget_exhausted"
            else:
                budget -= len(masks)
                for layer in masks:
                    if layer.box is None:
                        partial.add("unresolved_mask_transform")
                        continue
                    clip = _intersection(target.box, layer.box)
                    if not clip:
                        continue
                    if layer.mask == "opaque":
                        clips.append(clip)
                        refs.append(layer.ref())
                    else:
                        partial.add(layer.mask)
                if clips and target.box not in clips and len(clips) ** 2 > budget:
                    status = "inspection_budget_exhausted"
                elif clips:
                    if target.box not in clips:
                        budget -= len(clips) ** 2
                    if _covers(target.box, clips):
                        if not status:
                            hits.append({"target": target.ref(), "masks": refs,
                                         "basis": "opaque_union_covers_text_frame"})
                        else:
                            partial.add("covered_frame")
                    else:
                        partial.add("partial_frame_overlap")
            if partial or target.box is None or status == "inspection_budget_exhausted":
                if status:
                    partial.add(status)
                unresolved.append({"target": target.ref(), "reasons": sorted(partial)})
        if target.mask != "none":
            masks.append(target)
    return {"occlusions": hits[::-1], "unresolved": unresolved[::-1]}


def _identity(node):
    for nv in node:
        if nv.tag.startswith(P + "nv"):
            return nv.find(P + "cNvPr")
    return None


def visible_elements(slide: ET.Element, tag: str):
    """Skip directly hidden shapes and entire hidden groups in visual style checks."""
    pending = [slide]
    while pending:
        node = pending.pop()
        if node.tag in _DRAWINGS:
            identity = _identity(node)
            if identity is not None and identity.get("hidden") in _TRUE:
                continue
        if node.tag == tag:
            yield node
        pending.extend(reversed(node))


@dataclass(frozen=True)
class Paragraph:
    element: ET.Element
    native_id: str = ""
    box: Box | None = None
    footer: bool = False
    table: bool = False
    in_chart: bool = False


def _frame_issues(node, identity):
    """Do not accept XML first-match semantics as evidence of a unique frame."""
    if (len(node.findall(f"*/{P}cNvPr")) > 1 or
            identity is not None and identity.get("hidden", "0") not in _BOOL):
        yield "ambiguous_visibility"
    if identity is not None and identity.get("hidden") in _TRUE:
        return
    if node.tag == P + "sp":
        bodies = node.findall(P + "txBody")
        if not bodies:
            return
        all_text = sum(1 for _ in bodies[0].iter(A + "t"))
        paragraph_text = sum(1 for para in bodies[0].findall(A + "p") for _ in para.iter(A + "t"))
        if len(bodies) != 1 or all_text != paragraph_text:
            yield "ambiguous_text_body"
        props = node.findall(P + "spPr")
    elif node.tag in {P + "spTree", P + "grpSp"}:
        props = node.findall(P + "grpSpPr")
    else:
        return
    if len(props) > 1:
        yield "ambiguous_frame_transform"
    elif props:
        transforms = props[0].findall(A + "xfrm")
        if (len(transforms) > 1 or transforms and any(
                len(transforms[0].findall(A + k)) > 1 for k in ("off", "ext", "chOff", "chExt"))):
            yield "ambiguous_frame_transform"


def drawing_layers(slide: ET.Element, scheme: set[str], *, footer_ids=(),
                   strict_frames=False) -> tuple[dict, list[Paragraph]]:
    """Flatten the actual paint order, retaining group lineage and inherited hiding.

    The second return value contains visible paragraph candidates, including
    covered text. Neither occlusion nor unsupported effects reduce the budget.
    A strict frame-only probe records ambiguous transform and text ownership
    instead of silently taking the first occurrence. It returns no paint verdict.
    """
    tree = slide.find(f"{P}cSld/{P}spTree")
    layers: list[Layer] = []
    hidden: list[dict] = []
    paragraphs: list[Paragraph] = []
    unsupported: set[str] = set()
    ids = Counter(native_uint(el.get("id")) for el in slide.iter(P + "cNvPr"))
    names = Counter(el.get("name") for el in slide.iter(P + "cNvPr"))
    if tree is None:
        return ({"occlusions": [], "hidden": [], "unresolved": [], "unsupported": ["missing_shape_tree"]},
                [Paragraph(node) for node in slide.iter(A + "p")])
    if strict_frames and (len(slide.findall(P + "cSld")) != 1 or len(slide.findall(f"{P}cSld/{P}spTree")) != 1):
        unsupported.add("ambiguous_shape_tree")
    timed = slide.find(P + "timing") is not None
    if timed:
        unsupported.add("timed_slide")
    def visit_marker(node):
        if node.tag == P + "pic":
            unsupported.add("image_interior")
        if node.tag == P + "graphicFrame":
            data = node.find(f"{A}graphic/{A}graphicData")
            if data is None or data.find(A + "tbl") is None:
                uri = data.get("uri", "") if data is not None else ""
                unsupported.add("native_chart_labels" if uri.endswith("/chart") else "embedded_graphic")

    def visit(container, world, parents, hidden_by, root=False, in_chart=False):
        if len(parents) > 64:
            unsupported.add("nesting_limit")
            return
        grp = container.find(P + "grpSpPr")
        if grp is not None:
            world = _transform(grp.find(A + "xfrm"), world, group=True, root=root)
            if _paint_effects(grp):
                world = None
        elif not root:
            world = None
        for node in container:
            if node.tag == MC + "AlternateContent":
                unsupported.add("alternate_content")
                layers.append(Layer("", parents, None, "alternate_content"))
                continue
            if node.tag not in {P + "grpSp", P + "sp", P + "graphicFrame", P + "pic", P + "cxnSp", P + "contentPart"}:
                continue
            identity = _identity(node)
            if strict_frames and not hidden_by:
                unsupported.update(_frame_issues(node, identity))
            key = str(identity.get("id", "")) if identity is not None else ""
            node_name = str(identity.get("name", "")) if identity is not None else ""
            node_in_chart = in_chart or ("--chart" in node_name.lower())
            cause = hidden_by
            if identity is not None and identity.get("hidden") in _TRUE:
                cause += (key,)
            numeric_id = native_uint(key)
            known = numeric_id is not None and ids[numeric_id] == 1
            if not known:
                unsupported.add("ambiguous_shape_id")
            if cause:
                hidden.append({"native_id": key, "parents": list(parents), "hidden_by": list(cause)})
            if node.tag == P + "grpSp":
                visit(node, world if known else None, parents + (key,), cause, in_chart=node_in_chart)
                continue
            if cause:
                continue
            body = node.find(P + "txBody")
            if strict_frames and (node.tag != P + "sp" or body is None):
                continue
            visit_marker(node)
            if node.tag == P + "graphicFrame":
                paragraphs.extend(Paragraph(para, key, table=True)
                                  for para in node.findall(f".//{A}tc/{A}txBody/{A}p"))
            if node.tag == P + "cxnSp":
                continue
            props = node.find(P + "spPr")
            xfrm = node.find(f"{P}spPr/{A}xfrm")
            if node.tag == P + "graphicFrame":
                xfrm = node.find(P + "xfrm")
            box = _transform(xfrm, world if known and not timed else None)
            text = body is not None and any((el.text or "").strip() for el in body.iter(A + "t"))
            if node.tag != P + "sp":
                mask = "unsupported_graphic_or_image"
            elif _paint_effects(props):
                box, mask = None, "unsupported_paint"
            else:
                mask = _mask(node, props, scheme)
            if body is not None:
                ph = node.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                name = identity.get("name", "") if identity is not None else ""
                declared = (ph is not None and ph.get("type") == "ftr") or (known and name in footer_ids and names[name] == 1)
                paragraphs.extend(Paragraph(para, key, box, declared, in_chart=node_in_chart) for para in body.findall(A + "p"))
            if not strict_frames:
                issue = _text_issue(body, xfrm) if text and box is not None else ""
                layers.append(Layer(key, parents, box, mask, text, issue))

    root_id = _identity(tree)
    if strict_frames:
        unsupported.update(_frame_issues(tree, root_id))
    root_hidden = (root_id.get("id", ""),) if root_id is not None and root_id.get("hidden") in _TRUE else ()
    visit(tree, _IDENTITY, (), root_hidden, root=True)
    result = {} if strict_frames else coverage(layers)
    return {**result, "hidden": hidden, "unsupported": sorted(unsupported)}, paragraphs
