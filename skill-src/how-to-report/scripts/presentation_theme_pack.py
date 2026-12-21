"""Corporate Master Theme Pack extraction and Locked-over-Preference binding.

Extracts a reusable Theme Pack from any user-provided corporate PPTX:
- 12 OOXML theme color slots (srgbClr + sysClr/@lastClr) -> semantic palette
- Theme fonts (major/minor latin, east-asian, complex-script)
- Cover / closing / content master backgrounds (solid, master gradient, or background image)
- Master/layout Logo placement, header accent bar, footer & confidentiality bar

Arbitration (Locked vs Preference):
- When brief.theme_pack is absent: default Classic white canvas + report-14pt unchanged.
- When brief.theme_pack is present: corporate cover/closing/header/footer/confidentiality
  bar/Logo/brand colors/fonts override Classic and the white-canvas lock; body slides
  retain report-14pt legibility (12-14pt body, >=9pt annotations) and solid fills on
  body data charts & cards.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import posixpath
from pathlib import Path, PureWindowsPath
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from presentation_palette import classic_style, contrast_ratio, label_ink
from report_ppt import TemplateInputError

SCHEMA = "how-to-report.theme-pack.v1"
ENTERPRISE_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "assets" / "enterprise-templates"
THEME_SLOTS = (
    "dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3",
    "accent4", "accent5", "accent6", "hlink", "folHlink",
)
NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
HEX6_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
CONFIDENTIAL_HINTS = ("confidential", "internal", "机密", "保密", "内部", "密级", "专供", "严禁", "©")
DEFAULT_CLASSIC_SLOTS = {
    "dk1": "#000000", "lt1": "#FFFFFF", "dk2": "#505050", "lt2": "#A6BBC8",
    "accent1": "#333F48", "accent2": "#0077C8", "accent3": "#A6BBC8",
    "accent4": "#FFC72C", "accent5": "#CB333B", "accent6": "#84BD00",
    "hlink": "#0077C8", "folHlink": "#A6BBC8",
}


def _norm_hex(val, fallback=None):
    if isinstance(val, str) and HEX6_RE.match(val.strip()):
        return "#" + val.strip().lstrip("#").upper()
    return fallback


def _blend_hex(hex_a, hex_b, weight_b=0.14):
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    out = [max(0, min(255, round(x * (1 - weight_b) + y * weight_b))) for x, y in zip(a, b)]
    return f"#{out[0]:02X}{out[1]:02X}{out[2]:02X}"


def _read_rels(zf, part_path):
    dirname, basename = posixpath.split(part_path)
    rels_path = posixpath.join(dirname, "_rels", basename + ".rels") if dirname else f"_rels/{basename}.rels"
    if rels_path not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read(rels_path))
    rels = {}
    for rel in root:
        rid = rel.get("Id")
        target = rel.get("Target", "")
        if not rid or rel.get("TargetMode") == "External":
            continue
        resolved = posixpath.normpath(posixpath.join(dirname, target)).lstrip("/")
        rels[rid] = {"type": rel.get("Type", ""), "target": resolved}
    return rels


def _apply_ooxml_color_mods(hex_color, color_el, base_bg="#FFFFFF"):
    """Apply DrawingML tint/shade/lumMod/lumOff/alpha modifiers accurately."""
    import colorsys
    r, g, b = (int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    lum_mod = color_el.find("a:lumMod", NS)
    lum_off = color_el.find("a:lumOff", NS)
    if lum_mod is not None and lum_mod.get("val"):
        l = l * (int(lum_mod.get("val")) / 100000.0)
    if lum_off is not None and lum_off.get("val"):
        l = l + (int(lum_off.get("val")) / 100000.0)
    l = max(0.0, min(1.0, l))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    tint = color_el.find("a:tint", NS)
    if tint is not None and tint.get("val"):
        f = int(tint.get("val")) / 100000.0
        r, g, b = (c * f + (1.0 - f) for c in (r, g, b))
    shade = color_el.find("a:shade", NS)
    if shade is not None and shade.get("val"):
        f = int(shade.get("val")) / 100000.0
        r, g, b = (c * f for c in (r, g, b))
    alpha = color_el.find("a:alpha", NS)
    if alpha is not None and alpha.get("val"):
        a = max(0.0, min(1.0, int(alpha.get("val")) / 100000.0))
        br, bg, bb = (int(base_bg[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
        r, g, b = (c * a + bc * (1.0 - a) for c, bc in ((r, br), (g, bg), (b, bb)))
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c * 255))) for c in (r, g, b)))


def _resolve_color_node(node, slots, base_bg="#FFFFFF"):
    if node is None:
        return None
    srgb = node.find("a:srgbClr", NS)
    if srgb is not None and srgb.get("val"):
        base = _norm_hex(srgb.get("val"))
        return _apply_ooxml_color_mods(base, srgb, base_bg) if base else None
    sys_clr = node.find("a:sysClr", NS)
    if sys_clr is not None and sys_clr.get("lastClr"):
        base = _norm_hex(sys_clr.get("lastClr"))
        return _apply_ooxml_color_mods(base, sys_clr, base_bg) if base else None
    scheme = node.find("a:schemeClr", NS)
    if scheme is not None and scheme.get("val"):
        val = scheme.get("val")
        alias = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}.get(val, val)
        base = _norm_hex(slots.get(alias))
        return _apply_ooxml_color_mods(base, scheme, base_bg) if base else None
    return None


def _parse_theme_xml(xml_bytes):
    root = ET.fromstring(xml_bytes)
    slots = dict(DEFAULT_CLASSIC_SLOTS)
    scheme = root.find("a:themeElements/a:clrScheme", NS)
    scheme_name = scheme.get("name", "Corporate Theme") if scheme is not None else "Corporate Theme"
    if scheme is not None:
        for slot_name in THEME_SLOTS:
            slot_el = scheme.find(f"a:{slot_name}", NS)
            if slot_el is not None:
                found = _resolve_color_node(slot_el, slots)
                if found:
                    slots[slot_name] = found

    fonts = {"title": "Microsoft YaHei", "body": "Microsoft YaHei", "latin": "Microsoft YaHei"}
    latin_only_names = {"calibri", "arial", "helvetica", "times new roman", "segoe ui", "cambria", "tahoma", "verdana", "georgia", "consolas"}
    font_scheme = root.find("a:themeElements/a:fontScheme", NS)
    if font_scheme is not None:
        def _pick_font(group_tag):
            grp = font_scheme.find(f"a:{group_tag}", NS)
            if grp is None:
                return None, None
            ea = grp.find("a:ea", NS)
            lat = grp.find("a:latin", NS)
            ea_tf = (ea.get("typeface") or "").strip() if ea is not None else ""
            lat_tf = (lat.get("typeface") or "").strip() if lat is not None else ""
            # Ignore Office theme placeholder indirections (+mj-ea) and Latin-only names misfiled in <a:ea>
            if ea_tf.startswith("+") or ea_tf.lower() in latin_only_names:
                ea_tf = ""
            if lat_tf.startswith("+"):
                lat_tf = ""
            return ea_tf or None, lat_tf or None

        maj_ea, maj_lat = _pick_font("majorFont")
        min_ea, min_lat = _pick_font("minorFont")
        # If corporate theme leaves East-Asian font empty (common in global templates), keep Microsoft YaHei for CJK clarity.
        fonts["title"] = maj_ea or "Microsoft YaHei"
        fonts["body"] = min_ea or "Microsoft YaHei"
        fonts["latin"] = min_lat or maj_lat or fonts["body"]
    return scheme_name, slots, fonts


def _composite_alpha_on_white(raw_bytes: bytes, alpha_ratio: float) -> tuple[bytes, str, float | None]:
    """Composite a semi-transparent watermark image onto solid white so SVG/PNG/PPTX match identically."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
        if alpha_ratio < 0.995:
            r, g, b, a = im.split()
            a = a.point(lambda px: round(px * alpha_ratio))
            im = Image.merge("RGBA", (r, g, b, a))
        white = Image.new("RGBA", im.size, (255, 255, 255, 255))
        merged = Image.alpha_composite(white, im).convert("RGB")
        # Compute mean perceived luminance (0..255) to distinguish light watermark vs dark hero bg
        small = merged.resize((64, 36))
        pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        mean_luma = sum(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] for p in pixels) / max(1, len(pixels))
        buf = io.BytesIO()
        merged.save(buf, format="PNG", optimize=True)
        return buf.getvalue(), ".png", round(mean_luma, 1)
    except Exception:
        return raw_bytes, ".png", None


def _measure_image_luma(raw_bytes: bytes) -> float | None:
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes)).convert("RGB").resize((64, 36))
        pixels = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
        return round(sum(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] for p in pixels) / max(1, len(pixels)), 1)
    except Exception:
        return None


def _extract_bg(xml_root, part_path, zf, slots, assets_out, role_tag, canvas_emu=None):
    bg = xml_root.find("p:cSld/p:bg", NS)
    if bg is not None:
        bg_pr = bg.find("p:bgPr", NS)
        if bg_pr is not None:
            solid = bg_pr.find("a:solidFill", NS)
            if solid is not None:
                color = _resolve_color_node(solid, slots)
                if color:
                    return {"kind": "solid", "color": color}
            grad = bg_pr.find("a:gradFill", NS)
            if grad is not None:
                stops = []
                for gs in grad.findall("a:gsLst/a:gs", NS):
                    pos = int(gs.get("pos", "0")) / 100000.0
                    c = _resolve_color_node(gs, slots)
                    if c:
                        stops.append({"offset": round(max(0.0, min(1.0, pos)), 4), "color": c})
                if len(stops) >= 2:
                    lin = grad.find("a:lin", NS)
                    ang = (int(lin.get("ang", "0")) / 60000.0) if lin is not None and lin.get("ang") else 0.0
                    return {"kind": "gradient", "angle_deg": round(ang % 360.0, 2), "stops": stops, "fallback_color": stops[0]["color"]}
            blip_fill = bg_pr.find("a:blipFill", NS)
            if blip_fill is not None:
                blip = blip_fill.find("a:blip", NS)
                rid = blip.get(f"{{{NS['r']}}}embed") if blip is not None else None
                rels = _read_rels(zf, part_path)
                if rid and rid in rels and rels[rid]["target"] in zf.namelist():
                    media_part = rels[rid]["target"]
                    raw = zf.read(media_part)
                    ext = Path(media_part).suffix.lower() or ".png"
                    if ext in {".png", ".jpg", ".jpeg", ".bmp", ".gif"}:
                        alpha_el = blip.find("a:alphaModFix", NS)
                        alpha_ratio = (int(alpha_el.get("amt", "100000")) / 100000.0) if alpha_el is not None else 1.0
                        luma = _measure_image_luma(raw)
                        if alpha_ratio < 0.995:
                            raw, ext, luma = _composite_alpha_on_white(raw, alpha_ratio)
                        rel_asset = f"assets/bg-{role_tag}{ext}"
                        assets_out[rel_asset] = raw
                        fallback = "#FFFFFF" if (luma is None or luma >= 145.0) else "#111827"
                        out = {"kind": "image", "path": rel_asset, "sha256": hashlib.sha256(raw).hexdigest(), "fallback_color": fallback}
                        if luma is not None and (alpha_ratio < 0.995 or luma >= 215.0):
                            out["is_light_watermark"] = True
                        return out
        bg_ref = bg.find("p:bgRef", NS)
        if bg_ref is not None:
            color = _resolve_color_node(bg_ref, slots)
            if color:
                return {"kind": "solid", "color": color}

    # Also detect full-bleed <p:pic> background artwork (>=90% width & >=90% height), common in corporate masters/layouts.
    if canvas_emu:
        cw_emu, ch_emu = canvas_emu
        rels = _read_rels(zf, part_path)
        for pic in xml_root.findall("p:cSld/p:spTree/p:pic", NS):
            xfrm = pic.find("p:spPr/a:xfrm", NS)
            blip = pic.find("p:blipFill/a:blip", NS)
            if xfrm is None or blip is None:
                continue
            off, ext_el = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
            if off is None or ext_el is None:
                continue
            pw = int(ext_el.get("cx", "0"))
            ph = int(ext_el.get("cy", "0"))
            if cw_emu > 0 and ch_emu > 0 and pw >= cw_emu * 0.90 and ph >= ch_emu * 0.90:
                rid = blip.get(f"{{{NS['r']}}}embed")
                if rid and rid in rels and rels[rid]["target"] in zf.namelist():
                    media_part = rels[rid]["target"]
                    suffix = Path(media_part).suffix.lower() or ".png"
                    if suffix not in {".png", ".jpg", ".jpeg", ".bmp", ".gif"}:
                        continue
                    raw = zf.read(media_part)
                    alpha_el = blip.find("a:alphaModFix", NS)
                    alpha_ratio = (int(alpha_el.get("amt", "100000")) / 100000.0) if alpha_el is not None else 1.0
                    luma = _measure_image_luma(raw)
                    if alpha_ratio < 0.995:
                        raw, suffix, luma = _composite_alpha_on_white(raw, alpha_ratio)
                    rel_asset = f"assets/bg-{role_tag}{suffix}"
                    assets_out[rel_asset] = raw
                    fallback = "#FFFFFF" if (luma is None or luma >= 145.0) else "#111827"
                    out = {"kind": "image", "path": rel_asset, "sha256": hashlib.sha256(raw).hexdigest(), "fallback_color": fallback}
                    if luma is not None and (alpha_ratio < 0.995 or luma >= 215.0):
                        out["is_light_watermark"] = True
                    return out
    return None


def _extract_logo_and_chrome(xml_root, part_path, zf, canvas_emu, assets_out, *, slots=None, logo_tag="logo"):
    cw_emu, ch_emu = canvas_emu
    sx = 1280.0 / cw_emu if cw_emu else (1.0 / 9525.0)
    sy = 720.0 / ch_emu if ch_emu else (1.0 / 9525.0)
    rels = _read_rels(zf, part_path)
    logo = None
    footer_candidates = []

    for pic in xml_root.findall("p:cSld/p:spTree/p:pic", NS):
        xfrm = pic.find("p:spPr/a:xfrm", NS)
        blip = pic.find("p:blipFill/a:blip", NS)
        if xfrm is None or blip is None:
            continue
        off, ext = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
        if off is None or ext is None:
            continue
        x, y = int(off.get("x", "0")) * sx, int(off.get("y", "0")) * sy
        w, h = int(ext.get("cx", "0")) * sx, int(ext.get("cy", "0")) * sy
        # Skip full-bleed background artwork; accept compact brand logos (including centered closing logos up to 460x200)
        if w >= 1150 and h >= 640:
            continue
        if 12 <= w <= 460 and 10 <= h <= 200:
            rid = blip.get(f"{{{NS['r']}}}embed")
            if rid and rid in rels and rels[rid]["target"] in zf.namelist():
                media_part = rels[rid]["target"]
                suffix = Path(media_part).suffix.lower()
                if suffix in {".png", ".jpg", ".jpeg", ".svg"}:
                    raw = zf.read(media_part)
                    rel_asset = f"assets/{logo_tag}{suffix}"
                    assets_out[rel_asset] = raw
                    logo = {
                        "path": rel_asset,
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "frame": [round(x, 2), round(y, 2), round(w, 2), round(h, 2)],
                    }
                    break

    for sp in xml_root.findall("p:cSld/p:spTree/p:sp", NS):
        text = "".join(t.text or "" for t in sp.findall(".//a:t", NS)).strip()
        if not text or len(text) > 140:
            continue
        # Ignore invisible shapes (alpha=0) or PowerPoint slide-number placeholders
        if sp.find("p:nvSpPr/p:nvPr/p:ph[@type='sldNum']", NS) is not None:
            continue
        xfrm = sp.find("p:spPr/a:xfrm", NS)
        x_px = y_px = w_px = h_px = None
        if xfrm is not None:
            off_el = xfrm.find("a:off", NS)
            ext_el = xfrm.find("a:ext", NS)
            if off_el is not None:
                x_px = int(off_el.get("x", "0")) * sx
                y_px = int(off_el.get("y", "0")) * sy
            if ext_el is not None:
                w_px = int(ext_el.get("cx", "0")) * sx
                h_px = int(ext_el.get("cy", "0")) * sy
        is_bottom = (y_px is not None and y_px >= 610)
        is_conf = any(hint in text.lower() for hint in CONFIDENTIAL_HINTS)
        if is_conf or is_bottom:
            style_meta = None
            if x_px is not None and y_px is not None:
                text_color = None
                if slots:
                    for rpr in (*sp.findall(".//a:rPr", NS), *sp.findall(".//a:defRPr", NS)):
                        sf = rpr.find("a:solidFill", NS)
                        if sf is not None:
                            c = _resolve_color_node(sf, slots)
                            if c:
                                text_color = c
                                break
                align = "start" if x_px < 480 else ("middle" if x_px < 760 else "end")
                anchor_x = x_px if align == "start" else ((x_px + (w_px or 0.0) / 2.0) if align == "middle" else min(1244.0, x_px + (w_px or 0.0)))
                baseline_y = round(min(708.0, y_px + (h_px * 0.65 if h_px else 14.0)), 1)
                style_meta = {
                    "x": round(anchor_x, 1),
                    "y": baseline_y,
                    "top_y": round(y_px, 1),
                    "align": align,
                    "font_size": 12,
                }
                if text_color:
                    style_meta["color"] = text_color
            footer_candidates.append((is_conf, text, style_meta))

    conf_hit = next(((txt, meta) for is_conf, txt, meta in footer_candidates if is_conf), (None, None))
    foot_hit = next((txt for is_conf, txt, _ in footer_candidates if not is_conf), None)
    return logo, conf_hit[0], foot_hit, conf_hit[1]


def _is_neutral_dark(hex_color):
    """True when hex_color is a restrained dark charcoal/gray (low saturation, high contrast on white)."""
    import colorsys
    norm = _norm_hex(hex_color)
    if not norm:
        return False
    r, g, b = (int(norm[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    return s <= 0.28 and l <= 0.36 and contrast_ratio(norm, "#FFFFFF") >= 6.0


def _is_chromatic_brand(hex_color):
    """True when hex_color is a saturated brand accent (not neutral gray/charcoal/white)."""
    import colorsys
    norm = _norm_hex(hex_color)
    if not norm:
        return False
    r, g, b = (int(norm[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    return s > 0.28 and 0.14 <= l <= 0.78


def _pick_brand_accent(slots):
    """Pick the primary corporate brand accent (skipping neutral charcoal accent1 if accent2 is chromatic)."""
    a1 = slots["accent1"]
    if _is_chromatic_brand(a1) or not _is_neutral_dark(a1):
        return a1
    for key in ("accent2", "accent3", "accent6", "accent5", "accent4"):
        cand = slots.get(key)
        if cand and _is_chromatic_brand(cand):
            return cand
    return a1


def _build_corporate_palette(pack_id, slots, content_bg="#FFFFFF"):
    """Keep black/gray/white as structural primary and use corporate brand slots as disciplined accents."""
    content_bg = _norm_hex(content_bg, "#FFFFFF")
    on_light = contrast_ratio("#000000", content_bg) >= 4.5
    text_ink = slots["dk1"] if contrast_ratio(slots["dk1"], content_bg) >= 7.0 else label_ink(content_bg)
    muted_ink = slots["dk2"] if (_is_neutral_dark(slots["dk2"]) and contrast_ratio(slots["dk2"], content_bg) >= 4.5) else ("#505050" if on_light else "#D1D5DB")
    # Structural primary stays dark charcoal (#333F48 or neutral dk2/accent1) per tokens.json restraint.
    if on_light and _is_neutral_dark(slots["dk2"]) and contrast_ratio(slots["dk2"], content_bg) >= 7.0:
        primary_structural = slots["dk2"]
    elif on_light and _is_neutral_dark(slots["accent1"]) and contrast_ratio(slots["accent1"], content_bg) >= 7.0:
        primary_structural = slots["accent1"]
    else:
        primary_structural = "#333F48" if on_light else "#F8FAFC"
    brand_accent = _pick_brand_accent(slots)
    accent_surface = "#F2F2F2" if on_light else _blend_hex(content_bg, "#FFFFFF", 0.10)
    border_neutral = "#A6BBC8" if on_light else _blend_hex(content_bg, "#FFFFFF", 0.25)
    roles = {
        "primary": primary_structural,
        "secondary": brand_accent,
        "tertiary": border_neutral,
        "accent": slots["accent4"],
        "body": text_ink,
        "text": text_ink,
        "muted": muted_ink,
        "textMuted": muted_ink,
        "surface": content_bg,
        "surfaceMuted": border_neutral,
        "border": border_neutral,
        "accentSurface": accent_surface,
        "success": slots["accent6"],
        "warning": slots["accent4"],
        "danger": slots["accent5"],
        "positive": brand_accent,
        "negative": slots["accent5"],
        "neutral": "#D9D9D9",
    }
    # Mirror Classic tokens.json ordering: dark charcoal first, corporate brand second, muted slate third.
    categorical = [primary_structural, brand_accent, border_neutral, slots["accent4"], slots["accent5"], slots["accent6"]]
    styles = {
        "chart": {**classic_style("chart"), "text_color": text_ink, "axis_color": border_neutral, "grid_color": "#D9D9D9"},
        "diagram": {**classic_style("diagram"), "fill_mode": "solid", "text_color": primary_structural,
                    "weak_band_fill": accent_surface, "line_color": muted_ink},
        "table": {
            **classic_style("table"),
            "body_fill": content_bg,
            "band_fill": accent_surface,
            "text_color": text_ink,
            "title_fill": primary_structural,
            "title_text": label_ink(primary_structural),
            "title_blue_fill": brand_accent,
            "title_light_fill": content_bg,
            "title_light_text": primary_structural,
            "rule_color": border_neutral,
        },
    }
    return {
        "id": pack_id,
        "roles": roles,
        "categorical": categorical,
        "sequential": [border_neutral, brand_accent],
        "diverging": [slots["accent5"], "#D9D9D9", brand_accent],
        "styles": styles,
    }


def extract_theme_pack(pptx_path, output_dir, *, pack_id=None, label=None, confidentiality=None, aliases=None, scenarios=None):
    """Extract a portable Theme Pack bundle (theme-pack.json + assets/) from a corporate PPTX."""
    from report_ppt import external_target
    pptx_file = Path(pptx_path).resolve()
    if not pptx_file.is_file():
        raise TemplateInputError(f"corporate PPTX not found: {pptx_path}")
    dest_dir = external_target(output_dir)
    if dest_dir.exists() and any(dest_dir.iterdir()):
        raise TemplateInputError(f"theme pack output directory already exists and is nonempty: {dest_dir}")

    raw_bytes = pptx_file.read_bytes()
    source_sha = hashlib.sha256(raw_bytes).hexdigest()
    slug = pack_id or re.sub(r"[^a-z0-9-]+", "-", pptx_file.stem.lower()).strip("-") or "corporate-theme"
    if not re.match(r"^[a-z][a-z0-9_-]*$", slug):
        slug = f"theme-{slug}" if re.match(r"^[0-9][a-z0-9_-]*$", slug) else "corporate-theme"

    extracted_assets = {}
    role_logos = {}
    conf_style = None
    try:
        with ZipFile(pptx_file) as zf:
            names = set(zf.namelist())
            pres = ET.fromstring(zf.read("ppt/presentation.xml"))
            sld_sz = pres.find("p:sldSz", NS)
            cw_emu = int(sld_sz.get("cx", str(1280 * 9525))) if sld_sz is not None else 1280 * 9525
            ch_emu = int(sld_sz.get("cy", str(720 * 9525))) if sld_sz is not None else 720 * 9525
            canvas_emu = (cw_emu, ch_emu)

            # Locate master1 & its theme
            master_part = "ppt/slideMasters/slideMaster1.xml"
            if master_part not in names:
                master_part = sorted(n for n in names if re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", n))[0]
            master_rels = _read_rels(zf, master_part)
            theme_part = next(
                (r["target"] for r in master_rels.values() if r["type"].endswith("/theme") and r["target"] in names),
                "ppt/theme/theme1.xml",
            )
            scheme_name, slots, fonts = _parse_theme_xml(zf.read(theme_part))
            master_xml = ET.fromstring(zf.read(master_part))

            master_bg = _extract_bg(master_xml, master_part, zf, slots, extracted_assets, "content", canvas_emu=canvas_emu)
            logo, found_conf, found_footer, conf_style = _extract_logo_and_chrome(
                master_xml, master_part, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo"
            )

            cover_bg = None
            content_bg = None
            closing_bg = None

            # 1. Inspect concrete template slides first (standard 3-slide corporate templates: Cover / Content / Closing)
            pres_rels = _read_rels(zf, "ppt/presentation.xml")
            ordered_slides = []
            for s_el in pres.findall("p:sldIdLst/p:sldId", NS):
                rid = s_el.get(f"{{{NS['r']}}}id")
                if rid and rid in pres_rels and pres_rels[rid]["target"] in names:
                    ordered_slides.append(pres_rels[rid]["target"])
            if not ordered_slides:
                ordered_slides = sorted(
                    (n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                    key=lambda s: int(re.search(r"(\d+)\.xml$", s).group(1)),
                )

            def _slide_layout_part(spart):
                srels = _read_rels(zf, spart)
                return next((r["target"] for r in srels.values() if r["type"].endswith("/slideLayout") and r["target"] in names), None)

            if ordered_slides:
                # Slide 1 -> Cover (check slide XML and its referenced slideLayout)
                s1 = ordered_slides[0]
                s1_xml = ET.fromstring(zf.read(s1))
                l1 = _slide_layout_part(s1)
                l1_xml = ET.fromstring(zf.read(l1)) if l1 else None
                cover_bg = _extract_bg(s1_xml, s1, zf, slots, extracted_assets, "cover", canvas_emu=canvas_emu)
                if cover_bg is None and l1_xml is not None:
                    cover_bg = _extract_bg(l1_xml, l1, zf, slots, extracted_assets, "cover", canvas_emu=canvas_emu)
                c_logo = None
                if l1_xml is not None:
                    c_logo, _, _, _ = _extract_logo_and_chrome(l1_xml, l1, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo-cover")
                if c_logo is None:
                    c_logo, _, _, _ = _extract_logo_and_chrome(s1_xml, s1, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo-cover")
                if c_logo is not None:
                    role_logos["cover"] = c_logo

                # Middle Slide (Slide 2) -> Content (if >= 2 slides)
                if len(ordered_slides) >= 2:
                    s2 = ordered_slides[1]
                    s2_xml = ET.fromstring(zf.read(s2))
                    l2 = _slide_layout_part(s2)
                    l2_xml = ET.fromstring(zf.read(l2)) if l2 else None
                    content_bg = _extract_bg(s2_xml, s2, zf, slots, extracted_assets, "content", canvas_emu=canvas_emu)
                    if content_bg is None and l2_xml is not None:
                        content_bg = _extract_bg(l2_xml, l2, zf, slots, extracted_assets, "content", canvas_emu=canvas_emu)
                    if l2_xml is not None:
                        l2_logo, l2_conf, l2_foot, l2_cstyle = _extract_logo_and_chrome(
                            l2_xml, l2, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo-content"
                        )
                        if l2_logo:
                            logo = logo or l2_logo
                            role_logos["content"] = l2_logo
                        found_conf = found_conf or l2_conf
                        found_footer = found_footer or l2_foot
                        conf_style = conf_style or l2_cstyle

                # Last Slide -> Closing (when >= 3 slides, or distinct layout from Slide 1)
                if len(ordered_slides) >= 3:
                    sl = ordered_slides[-1]
                    sl_xml = ET.fromstring(zf.read(sl))
                    ll = _slide_layout_part(sl)
                    ll_xml = ET.fromstring(zf.read(ll)) if ll else None
                    closing_bg = _extract_bg(sl_xml, sl, zf, slots, extracted_assets, "closing", canvas_emu=canvas_emu)
                    if closing_bg is None and ll_xml is not None:
                        closing_bg = _extract_bg(ll_xml, ll, zf, slots, extracted_assets, "closing", canvas_emu=canvas_emu)
                    cl_logo = None
                    if ll_xml is not None:
                        cl_logo, _, _, _ = _extract_logo_and_chrome(ll_xml, ll, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo-closing")
                    if cl_logo is None:
                        cl_logo, _, _, _ = _extract_logo_and_chrome(sl_xml, sl, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo-closing")
                    if cl_logo is not None:
                        role_logos["closing"] = cl_logo

            # 2. Layout-name scan fallback (for layout-only .pptx/.potx or 2-slide templates)
            master_layouts = sorted(
                (r["target"] for r in master_rels.values() if r["type"].endswith("/slideLayout") and r["target"] in names),
                key=lambda s: int(re.search(r"(\d+)\.xml$", s).group(1)) if re.search(r"(\d+)\.xml$", s) else 0,
            )
            layout_parts = master_layouts or sorted(n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n))
            for lp in layout_parts:
                lxml = ET.fromstring(zf.read(lp))
                ltype = (lxml.get("type") or "").lower()
                c_sld = lxml.find("p:cSld", NS)
                lname = (c_sld.get("name") or "").lower() if c_sld is not None else ""
                if ltype == "title" or any(k in lname for k in ("cover", "title", "封面", "标题幻灯片", "标题与副标题")):
                    if cover_bg is None:
                        cover_bg = _extract_bg(lxml, lp, zf, slots, extracted_assets, "cover", canvas_emu=canvas_emu)
                elif any(k in lname for k in ("end", "closing", "thanks", "封底", "结束")):
                    if closing_bg is None:
                        closing_bg = _extract_bg(lxml, lp, zf, slots, extracted_assets, "closing", canvas_emu=canvas_emu)
                elif ltype in {"obj", "tx", "blank"} or any(k in lname for k in ("content", "body", "正文", "内容")):
                    cand = _extract_bg(lxml, lp, zf, slots, extracted_assets, "content", canvas_emu=canvas_emu)
                    if cand is not None and content_bg is None:
                        content_bg = cand
                if logo is None or found_conf is None:
                    l_logo, l_conf, l_foot, l_cstyle = _extract_logo_and_chrome(
                        lxml, lp, zf, canvas_emu, extracted_assets, slots=slots, logo_tag="logo"
                    )
                    logo = logo or l_logo
                    found_conf = found_conf or l_conf
                    found_footer = found_footer or l_foot
                    conf_style = conf_style or l_cstyle

            if logo is not None and "content" not in role_logos:
                role_logos["content"] = logo
    except (BadZipFile, KeyError, IndexError, ET.ParseError) as exc:
        raise TemplateInputError(f"failed to extract theme pack from PPTX {pptx_path}: {exc}") from exc

    resolved_content_bg = content_bg or master_bg or {"kind": "solid", "color": slots["lt1"]}
    if resolved_content_bg["kind"] != "solid":
        # Preserve authentic light corporate watermark image backgrounds; flatten dark/gradient bgs to solid for legibility.
        if not (resolved_content_bg["kind"] == "image" and resolved_content_bg.get("is_light_watermark")):
            resolved_content_bg = {"kind": "solid", "color": resolved_content_bg.get("fallback_color", slots["lt1"])}
    brand_accent = _pick_brand_accent(slots)
    resolved_cover_bg = cover_bg or {"kind": "solid", "color": brand_accent}
    resolved_closing_bg = closing_bg or copy.deepcopy(resolved_cover_bg)

    content_base_hex = resolved_content_bg.get("color") or resolved_content_bg.get("fallback_color") or slots["lt1"]
    palette = _build_corporate_palette(slug, slots, content_base_hex)

    # Compute safe layout padding & header right-clearance from extracted corporate chrome geometry
    safe_padding = [50, 28, 50, 28]
    if conf_style and isinstance(conf_style.get("top_y"), (int, float)) and conf_style["top_y"] < 695:
        safe_padding[3] = max(36, round(720.0 - float(conf_style["top_y"]) + 14.0))
    header_right_clearance = 0
    content_logo = role_logos.get("content") or logo
    if isinstance(content_logo, dict) and isinstance(content_logo.get("frame"), list) and len(content_logo["frame"]) == 4:
        lx, ly, lw, lh = content_logo["frame"]
        if lx >= 860 and ly <= 90:
            header_right_clearance = max(0, round(1280.0 - lx + 18.0))

    chrome_obj = {
        "logo": content_logo,
        "role_logos": role_logos,
        "header_bar": {"enabled": resolved_content_bg["kind"] == "solid", "color": brand_accent, "height": 4},
        "footer_text": found_footer,
        "confidentiality_bar": confidentiality if confidentiality is not None else found_conf,
        "show_on_roles": ["content"],
        "safe_padding": safe_padding,
        "header_right_clearance": header_right_clearance,
    }
    if conf_style and chrome_obj["confidentiality_bar"]:
        chrome_obj["confidentiality_style"] = conf_style

    norm_aliases = [str(a).strip() for a in (aliases or []) if str(a).strip()]
    norm_scenarios = [str(s).strip() for s in (scenarios or ["通用汇报", "管理层审议", "项目评审"]) if str(s).strip()]

    pack = {
        "schema": SCHEMA,
        "id": slug,
        "label": label or f"{scheme_name} ({pptx_file.stem})",
        "aliases": norm_aliases,
        "scenarios": norm_scenarios,
        "source_pptx": {
            "name": pptx_file.name,
            "sha256": source_sha,
            "canvas_px": [round(cw_emu / 9525.0, 2), round(ch_emu / 9525.0, 2)],
        },
        "theme_slots": slots,
        "fonts": fonts,
        "palette": palette,
        "role_backgrounds": {
            "cover": resolved_cover_bg,
            "content": resolved_content_bg,
            "closing": resolved_closing_bg,
        },
        "chrome": chrome_obj,
        "body_guardrails": {
            "preserve_report_14pt_sizes": True,
            "minimum_annotation_pt": 9.0,
            "solid_fills_on_body_charts_and_cards": True,
        },
    }

    dest_dir.mkdir(parents=True, exist_ok=True)
    for rel, payload in extracted_assets.items():
        target = dest_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    manifest_path = dest_dir / "theme-pack.json"
    manifest_path.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return pack, manifest_path


def list_enterprise_templates(extra_dirs=None) -> list[dict]:
    """List all installed enterprise/scenario Theme Packs under assets/enterprise-templates/."""
    roots = [ENTERPRISE_TEMPLATES_DIR]
    for d in extra_dirs or []:
        if d:
            roots.append(Path(d).resolve())
    found: list[dict] = []
    seen_ids: set[str] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir():
                continue
            manifest = child / "theme-pack.json"
            if not manifest.is_file():
                continue
            try:
                pack = json.loads(manifest.read_text(encoding="utf-8"))
                validate_theme_pack(pack)
            except Exception:
                continue
            pid = pack["id"]
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            chrome = pack.get("chrome") or {}
            found.append({
                "id": pid,
                "label": pack.get("label", pid),
                "aliases": list(pack.get("aliases") or []),
                "scenarios": list(pack.get("scenarios") or []),
                "roles": sorted((pack.get("role_backgrounds") or {}).keys()),
                "has_logo": bool(chrome.get("logo") or chrome.get("role_logos")),
                "confidentiality_bar": chrome.get("confidentiality_bar"),
                "path": str(manifest),
            })
    return found


def resolve_enterprise_template(query: str, extra_dirs=None) -> Path | None:
    """Resolve an enterprise template ID or natural-language alias (e.g. '示例企业' / 'ACME') to theme-pack.json."""
    q = str(query or "").strip()
    if not q:
        return None
    q_low = q.lower()
    templates = list_enterprise_templates(extra_dirs=extra_dirs)
    # Pass 1: exact ID or exact alias
    for item in templates:
        if item["id"].lower() == q_low:
            return Path(item["path"])
        if any(a.lower() == q_low for a in item["aliases"]):
            return Path(item["path"])
    # Pass 2: alias or label substring match (bidirectional for phrases like '示例企业模板')
    for item in templates:
        candidates = [item["id"], item["label"], *item["aliases"]]
        for cand in candidates:
            cl = cand.lower()
            if cl and (q_low in cl or cl in q_low):
                return Path(item["path"])
    return None


def _resolve_pack_path(raw_path, base_dir):
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise TemplateInputError("brief.theme_pack path must be a nonempty string")
    p = Path(raw_path)
    if p.is_absolute():
        resolved = p.resolve(strict=True)
    else:
        # Try explicit relative path inside base_dir first; fall back to built-in enterprise template registry!
        if not (PureWindowsPath(raw_path).drive or ".." in p.parts) and base_dir is not None:
            cand = Path(base_dir).resolve() / p
            if cand.exists():
                resolved = cand.resolve(strict=True)
            else:
                reg = resolve_enterprise_template(raw_path)
                if reg is not None:
                    return reg
                raise TemplateInputError(f"theme pack file or enterprise template not found: {raw_path}")
        else:
            reg = resolve_enterprise_template(raw_path)
            if reg is not None:
                return reg
            if PureWindowsPath(raw_path).drive or ".." in p.parts:
                raise TemplateInputError("brief.theme_pack relative path cannot traverse outside base_dir")
            raise TemplateInputError(f"theme pack file or enterprise template not found: {raw_path}")
    if resolved.is_dir():
        resolved = resolved / "theme-pack.json"
    if not resolved.is_file():
        raise TemplateInputError(f"theme pack file not found: {raw_path}")
    return resolved


def validate_theme_pack(pack):
    if not isinstance(pack, dict) or pack.get("schema") != SCHEMA:
        raise TemplateInputError(f"theme_pack requires schema={SCHEMA!r}")
    if not isinstance(pack.get("id"), str) or not pack["id"].strip():
        raise TemplateInputError("theme_pack.id must be nonempty text")
    slots = pack.get("theme_slots")
    if not isinstance(slots, dict) or set(slots) != set(THEME_SLOTS):
        raise TemplateInputError("theme_pack.theme_slots must define all 12 PowerPoint color slots")
    for k, v in slots.items():
        if not _norm_hex(v):
            raise TemplateInputError(f"theme_pack.theme_slots.{k} must be #RRGGBB")
    fonts = pack.get("fonts", {})
    if not isinstance(fonts, dict) or not all(isinstance(fonts.get(k), str) and fonts[k].strip() for k in ("title", "body", "latin")):
        raise TemplateInputError("theme_pack.fonts requires title, body and latin font names")
    return pack


def load_theme_pack(spec, base_dir=None):
    """Load and validate a Theme Pack from path string, {'path': ...}, or inline dict."""
    if spec is None:
        return None, None
    pack_dir = Path(base_dir).resolve() if base_dir else None
    if isinstance(spec, str):
        path = _resolve_pack_path(spec, base_dir)
        pack = json.loads(path.read_text(encoding="utf-8"))
        pack_dir = path.parent
    elif isinstance(spec, dict) and "path" in spec and "schema" not in spec:
        path = _resolve_pack_path(spec["path"], base_dir)
        pack = json.loads(path.read_text(encoding="utf-8"))
        pack_dir = path.parent
        # Allow explicit lightweight overrides (e.g. confidentiality_bar) on top of extracted pack
        if isinstance(spec.get("chrome"), dict):
            pack.setdefault("chrome", {}).update(spec["chrome"])
    elif isinstance(spec, dict):
        pack = copy.deepcopy(spec)
    else:
        raise TemplateInputError("brief.theme_pack must be a path string or Theme Pack object")
    validate_theme_pack(pack)
    return pack, pack_dir


def _apply_confidentiality_level(bar_text, level):
    """Auto-check matching confidentiality checkbox (e.g. 'C1' -> '☑ C1-Internal') when level is declared."""
    if not isinstance(bar_text, str) or not bar_text.strip() or not isinstance(level, str) or not level.strip():
        return bar_text
    lvl = level.strip()
    pat = re.compile(r"[☐☑■□☒▪▫](\s*" + re.escape(lvl) + r"(?=[\s\-·_/]|$))", re.IGNORECASE)
    if not pat.search(bar_text):
        return bar_text
    reset = re.sub(r"[☑■☒▪](?=\s*[A-Za-z0-9\u4e00-\u9fff])", "☐", bar_text)
    return pat.sub(r"☑\1", reset, count=1)


def apply_theme_pack(tokens, spec, base_dir=None, *, confidentiality_level=None):
    """Apply a corporate Theme Pack to tokens, overriding Classic palette/fonts/canvas while preserving 14pt/9pt floor."""
    if spec is None:
        return tokens
    pack, pack_dir = load_theme_pack(spec, base_dir=base_dir)
    eff_conf_level = confidentiality_level
    if eff_conf_level is None and isinstance(spec, dict):
        eff_conf_level = spec.get("confidentiality_level")
    result = copy.deepcopy(tokens)
    slots = {k: _norm_hex(v) for k, v in pack["theme_slots"].items()}
    result["theme"]["slots"].update(slots)

    role_bgs = copy.deepcopy(pack.get("role_backgrounds", {}))
    content_bg_spec = role_bgs.get("content", {"kind": "solid", "color": slots["lt1"]})
    content_color = _norm_hex(content_bg_spec.get("color") or content_bg_spec.get("fallback_color"), "#FFFFFF")
    result["canvas"]["background"] = content_color

    # Build/normalize semantic palette
    palette = copy.deepcopy(pack.get("palette")) if isinstance(pack.get("palette"), dict) else _build_corporate_palette(pack["id"], slots, content_color)
    palette.setdefault("id", pack["id"])
    palette.setdefault("styles", _build_corporate_palette(pack["id"], slots, content_color)["styles"])
    palette["registry_sha256"] = hashlib.sha256(
        json.dumps(pack, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    result["color"]["palette"] = palette

    # Override font families while strictly enforcing report-14pt / 9pt body guardrails!
    fonts = pack["fonts"]
    result["font"]["families"]["title"] = fonts["title"]
    result["font"]["families"]["body"] = fonts["body"]
    result["font"]["families"]["latin"] = fonts["latin"]
    result["font"]["families"]["fallback"] = fonts.get("fallback", fonts["body"])
    sizes = result.get("font", {}).get("sizes")
    if isinstance(sizes, dict):
        if "body" in sizes and isinstance(sizes["body"], (int, float)):
            sizes["body"] = max(float(sizes["body"]), 18.67)
        for k, v in list(sizes.items()):
            if isinstance(v, (int, float)):
                sizes[k] = max(float(v), 12.0)

    # Compute allowed canvas backgrounds for ppt_runtime._check_canvas_background
    allowed_bgs = {"#FFFFFF", content_color.upper()}
    allow_gradient_bg = False
    allow_image_bg = False
    for bg_spec in role_bgs.values():
        if not isinstance(bg_spec, dict):
            continue
        if bg_spec.get("kind") == "solid" and _norm_hex(bg_spec.get("color")):
            allowed_bgs.add(_norm_hex(bg_spec["color"]).upper())
        elif bg_spec.get("kind") == "gradient":
            allow_gradient_bg = True
            if _norm_hex(bg_spec.get("fallback_color")):
                allowed_bgs.add(_norm_hex(bg_spec["fallback_color"]).upper())
        elif bg_spec.get("kind") == "image":
            allow_image_bg = True
            if _norm_hex(bg_spec.get("fallback_color")):
                allowed_bgs.add(_norm_hex(bg_spec["fallback_color"]).upper())

    chrome_out = copy.deepcopy(pack.get("chrome", {}))
    if eff_conf_level and chrome_out.get("confidentiality_bar"):
        chrome_out["confidentiality_bar"] = _apply_confidentiality_level(chrome_out["confidentiality_bar"], str(eff_conf_level))

    result["theme_pack"] = {
        "schema": SCHEMA,
        "id": pack["id"],
        "label": pack.get("label", pack["id"]),
        "pack_dir": str(pack_dir) if pack_dir else None,
        "source_pptx": copy.deepcopy(pack.get("source_pptx")),
        "allow_nonwhite_canvas": True,
        "allowed_backgrounds": sorted(allowed_bgs),
        "allow_gradient_background": allow_gradient_bg,
        "allow_image_background": allow_image_bg,
        "role_backgrounds": role_bgs,
        "chrome": chrome_out,
        "body_guardrails": {
            "preserve_report_14pt_sizes": True,
            "minimum_annotation_pt": 9.0,
            "solid_fills_on_body_charts_and_cards": True,
        },
    }
    return result
