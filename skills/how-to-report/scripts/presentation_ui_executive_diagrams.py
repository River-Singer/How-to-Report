"""Executive-Grade Native SVG Diagram Archetypes (HTR v1.6.0 · Plan A Craft Upgrade).

Six 100% domain-agnostic, geometry-verified executive diagram generators that elevate built-in
Plan A `ui.*` components to bespoke consulting-grade visual craft without requiring models to
hand-code raw SVG coordinates:

  1. `ui.anchor_feature_grid`    — Left featured anchor/milestone card -> labeled arrow -> Right 2x2 numbered feature cards
  2. `ui.equation_synthesis`     — `A (+) B (->) C` horizontal synthesis formula + optional 1->N orthogonal branching roadmap
  3. `ui.bipolar_watershed`      — Left/Right semantic KPI cards -> centered flat-solid opposing bilateral arrow -> convergent target box
  4. `render_rich_ipo_pipeline`  — Executive 3-column Input -> Numbered-Rule Center -> Status-Badged Output (+ boundary card) pipeline
  5. `render_chat_with_mapping`  — Authentic chat dialogue window + numbered ①..④ dashed arrows -> aligned Right capability mapping panel
  6. `render_cycle_executive_quad` — 4-corner dark-header numbered cards + short radial dashed spokes + center hub & clockwise arc orbit

All outputs compile cleanly to native PowerPoint DrawingML `<p:grpSp>` via `canvas_svg`
(`fallback="reject"`, `min_text_pt=9.0`, ZERO `<linearGradient>`/`<radialGradient>`), honor active
palette/font tokens and `cardRadius`, and pass `inspect_svg_governance` + `point_vector_field`.
"""
from __future__ import annotations

import html
import math
from typing import Any

from presentation_layout_styles import (
    chamfer_polygon_points,
    diamond_points,
    hex_badge_points,
    top_chamfer_points,
)
from presentation_ui_diagrams import _tint, diagram_colors, text_width, wrap
from report_ppt import TemplateInputError


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _exec_colors(colors: dict | None) -> dict[str, Any]:
    c = colors if isinstance(colors, dict) else diagram_colors()
    ls = str(c.get("layout_style") or "classic_grid").strip().lower()
    base = diagram_colors(
        dark=c.get("dark"),
        accent=c.get("accent"),
        risk=c.get("risk"),
        ink=c.get("ink"),
        muted=c.get("muted"),
        rule=c.get("rule"),
        surface=c.get("surface"),
        line=c.get("line"),
        font=c.get("font"),
        card_radius=c.get("card_radius"),
    )
    muted_map = {
        "soft_capsule_bento": "#EAF0F7",
        "heterogeneous_topology": "#F4F7FB",
        "frameless_swiss": "#F2EFE8",
    }
    canvas_map = {
        "soft_capsule_bento": "#F3F6FA",
        "heterogeneous_topology": "#FFFFFF",
        "frameless_swiss": "#FAF9F5",
    }
    return {
        **base,
        "layout_style": ls,
        "canvas_bg": canvas_map.get(ls, "#FFFFFF"),
        "navy": "#1D4263",
        "slate": "#2C3E50" if ls != "frameless_swiss" else "#1E252B",
        "accent_soft": "#E8F2FC" if ls == "soft_capsule_bento" else ("#EAEFF4" if ls == "frameless_swiss" else _tint(base["accent"], 0.92)),
        "risk_soft": "#FDECEC" if ls == "soft_capsule_bento" else ("#F7ECEC" if ls == "frameless_swiss" else _tint(base["risk"], 0.94)),
        "muted_bg": muted_map.get(ls, "#F8FAFC"),
    }


def _safe_wrap(text: str, fs: float, max_w: float, max_lines: int, where: str, *, bold: bool = False) -> list[str]:
    s = str(text or "").strip()
    if not s:
        return []
    # 14% GDI/DirectWrite CJK glyph safety margin so strict_shape_bounds never clips by a few px
    eff_w = max(44.0, float(max_w) * 0.86)
    try:
        return wrap(s, fs, eff_w, max_lines, where, bold=bold)
    except TemplateInputError:
        # Graceful deterministic line break without clipping so long author phrasing never crashes build
        out: list[str] = []
        cur = ""
        for ch in s:
            if cur and text_width(cur + ch, fs, bold) > eff_w:
                out.append(cur)
                cur = ch
                if len(out) >= max_lines:
                    break
            else:
                cur += ch
        if cur and len(out) < max_lines:
            out.append(cur)
        return out or [s[:16]]


def _svg_open(w: float, h: float) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.1f} {h:.1f}" width="{w:.1f}" height="{h:.1f}">'


def _rx_attr(colors: dict) -> str:
    ls = str(colors.get("layout_style") or "classic_grid")
    if ls == "soft_capsule_bento":
        return ' rx="18"'
    if ls == "frameless_swiss":
        return ""
    cr = colors.get("card_radius")
    if cr == 0 or cr == 0.0:
        return ""
    if isinstance(cr, (int, float)) and cr > 0:
        cap = 18.0 if ls == "soft_capsule_bento" else (8.0 if ls == "heterogeneous_topology" else 6.0)
        return f' rx="{min(cap, float(cr)):g}"'
    return ""


def _card_box(
    ls: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = "#FFFFFF",
    stroke: str = "",
    sw: float = 1.2,
    rx: str = "",
    rail_color: str = "",
    top_rule_color: str = "",
    cut: float = 12.0,
) -> list[str]:
    """Render a style-morphing card container across all 4 Layout Style Eigenvalues."""
    if ls == "soft_capsule_bento":
        b_fill = "#FFFFFF" if fill in {"#FFFFFF", "#F8FAFC", "#EAF0F7", "#F3F6FA"} else fill
        out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{b_fill}" stroke="none" rx="18"/>']
        if rail_color:
            out.append(f'<rect x="{x + 12:.1f}" y="{y + 10:.1f}" width="32" height="4" fill="{rail_color}" rx="2"/>')
        return out
    if ls == "heterogeneous_topology":
        pts = chamfer_polygon_points(x, y, w, h, cut=cut)
        st = stroke or "#C5D2E0"
        out = [f'<polygon points="{pts}" fill="{fill}" stroke="{st}" stroke-width="{sw:g}"/>']
        if rail_color:
            out.append(f'<line x1="{x + cut:.1f}" y1="{y + 1.5:.1f}" x2="{x + w - cut:.1f}" y2="{y + 1.5:.1f}" stroke="{rail_color}" stroke-width="3.2"/>')
        return out
    if ls == "frameless_swiss":
        rc = top_rule_color or rail_color or stroke or "#1E252B"
        return [
            f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + w:.1f}" y2="{y:.1f}" stroke="{rc}" stroke-width="1.6"/>',
            f'<line x1="{x:.1f}" y1="{y + h:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>',
        ]
    # classic_grid (exact original sharp-rect + optional left rail)
    st_attr = f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke else ""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"{st_attr}{rx}/>']
    if rail_color:
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="4.5" height="{h:.1f}" fill="{rail_color}"/>')
    return out


def _hdr_bar(
    ls: str,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str,
    text: str,
    font: str,
    fs: float,
    *,
    cut: float = 12.0,
) -> list[str]:
    """Render style-morphing header bar (solid bar / floating pill inset / chamfered / Swiss hairline)."""
    if ls == "soft_capsule_bento":
        ph = max(26.0, h - 4.0)
        py = y + 4.0
        return [
            f'<rect x="{x + 10:.1f}" y="{py:.1f}" width="{max(60.0, w - 20.0):.1f}" height="{ph:.1f}" fill="{fill}" rx="{min(12.0, ph / 2.0):.1f}"/>',
            f'<text x="{x + 22:.1f}" y="{py + ph * 0.67:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="#FFFFFF">{_esc(text)}</text>',
        ]
    if ls == "heterogeneous_topology":
        pts = top_chamfer_points(x, y, w, h, cut=cut)
        return [
            f'<polygon points="{pts}" fill="{fill}"/>',
            f'<text x="{x + cut + 6:.1f}" y="{y + h * 0.66:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="#FFFFFF">{_esc(text)}</text>',
        ]
    if ls == "frameless_swiss":
        return [
            f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + w:.1f}" y2="{y:.1f}" stroke="{fill}" stroke-width="2.2"/>',
            f'<text x="{x + 4:.1f}" y="{y + h * 0.72:.1f}" font-family="{font}" font-size="{fs + 0.5:.1f}" font-weight="700" fill="{fill}">{_esc(text)}</text>',
            f'<line x1="{x:.1f}" y1="{y + h + 2:.1f}" x2="{x + w:.1f}" y2="{y + h + 2:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>',
        ]
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"/>',
        f'<text x="{x + 14:.1f}" y="{y + h * 0.66:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="#FFFFFF">{_esc(text)}</text>',
    ]


def _pill_badge(
    ls: str,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str,
    text: str,
    fg: str,
    font: str,
    fs: float,
) -> list[str]:
    """Render style-morphing badge (sharp / full capsule / chamfered hex / Swiss typographic tag)."""
    if ls == "soft_capsule_bento":
        r = h / 2.0
        return [
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" rx="{r:.1f}"/>',
            f'<text x="{x + w / 2:.1f}" y="{y + h * 0.72:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="{fg}" text-anchor="middle">{_esc(text)}</text>',
        ]
    if ls == "heterogeneous_topology":
        pts = chamfer_polygon_points(x, y, w, h, cut=min(6.0, h * 0.35))
        return [
            f'<polygon points="{pts}" fill="{fill}"/>',
            f'<text x="{x + w / 2:.1f}" y="{y + h * 0.72:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="{fg}" text-anchor="middle">{_esc(text)}</text>',
        ]
    if ls == "frameless_swiss":
        # Pure typographic editorial badge with hairline underline (zero heavy colored pill!)
        # When fill is a pale tint (e.g. accent_soft/risk_soft), honor colored fg ink instead of faint fill.
        fg_u = fg.strip().upper()
        fill_u = fill.strip().upper()
        if fg_u not in {"#FFFFFF", "#FFF", "WHITE"}:
            ink_col = fg
        elif fill_u not in {"#FFFFFF", "#FFF", "#E2E8F0", "#EAF3FB", "#FDF2F3", "#F4F6F8", "#EFF3F8", "#F8FAFC"}:
            ink_col = fill
        else:
            ink_col = "#1E252B"
        return [
            f'<text x="{x + 2:.1f}" y="{y + h * 0.74:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="{ink_col}">{_esc(text)}</text>',
            f'<line x1="{x + 2:.1f}" y1="{y + h:.1f}" x2="{x + w - 4:.1f}" y2="{y + h:.1f}" stroke="{ink_col}" stroke-width="1.4"/>',
        ]
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"/>',
        f'<text x="{x + w / 2:.1f}" y="{y + h * 0.72:.1f}" font-family="{font}" font-size="{fs:.1f}" font-weight="700" fill="{fg}" text-anchor="middle">{_esc(text)}</text>',
    ]


def _arrow_vec(
    ls: str,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    *,
    label: str = "",
    font: str = "Microsoft YaHei",
    dashed: bool = False,
    curve_dy: float = 0.0,
) -> list[str]:
    """Render style-morphing directed vector (crisp / soft pill / sweeping κ-curve / fine Swiss hairline)."""
    out: list[str] = []
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    dash_attr = ' stroke-dasharray="4,3"' if dashed else ""
    if label:
        if ls == "soft_capsule_bento":
            lw = max(56.0, text_width(label, 14.0, bold=True) + 20.0)
            out.append(f'<rect x="{mx - lw / 2:.1f}" y="{my - 30:.1f}" width="{lw:.1f}" height="24" fill="#E8F2FC" rx="12"/>')
            out.append(f'<text x="{mx:.1f}" y="{my - 13:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{color}" text-anchor="middle">{_esc(label)}</text>')
        else:
            out.append(f'<text x="{mx:.1f}" y="{my - 12:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{color}" text-anchor="middle">{_esc(label)}</text>')

    if ls == "heterogeneous_topology":
        dy = curve_dy if abs(curve_dy) > 1.0 else (-14.0 if not dashed else 0.0)
        cx1, cy1 = x1 + (x2 - x1) * 0.35, y1 + dy
        cx2, cy2 = x1 + (x2 - x1) * 0.65, y2 - dy * 0.4
        out.append(f'<path d="M {x1:.1f} {y1:.1f} C {cx1:.1f} {cy1:.1f}, {cx2:.1f} {cy2:.1f}, {x2 - 8:.1f} {y2:.1f}" fill="none" stroke="{color}" stroke-width="2.2"{dash_attr}/>')
        out.append(f'<polygon points="{x2 - 11:.1f},{y2 - 5.5:.1f} {x2:.1f},{y2:.1f} {x2 - 11:.1f},{y2 + 5.5:.1f} {x2 - 8:.1f},{y2:.1f}" fill="{color}"/>')
        return out
    if ls == "frameless_swiss":
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2 - 8:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="1.4"{dash_attr}/>')
        out.append(f'<polygon points="{x2 - 9:.1f},{y2 - 4.5:.1f} {x2:.1f},{y2:.1f} {x2 - 9:.1f},{y2 + 4.5:.1f}" fill="{color}"/>')
        return out
    sw = "2.6" if not dashed else "1.8"
    cap = ' stroke-linecap="round"' if ls == "soft_capsule_bento" else ""
    out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2 - 10:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{sw}"{dash_attr}{cap}/>')
    out.append(f'<polygon points="{x2 - 12:.1f},{y2 - 6:.1f} {x2:.1f},{y2:.1f} {x2 - 12:.1f},{y2 + 6:.1f}" fill="{color}"/>')
    return out


def _tone_hex(tone: str, col: dict[str, str], default_key: str = "navy") -> str:
    t = str(tone or "").strip().lower()
    if t in {"focus", "accent", "blue", "positive", "good"}:
        return col["accent"]
    if t in {"risk", "danger", "red", "warn", "warning"}:
        return col["risk"]
    if t in {"dark", "slate", "neutral"}:
        return col["slate"]
    return col.get(default_key, col["navy"])


# ---------------------------------------------------------------------------
# 1. ui.anchor_feature_grid — Left Anchor Card -> Labeled Arrow -> Right 2x2 Cards
# ---------------------------------------------------------------------------
def render_anchor_feature_grid(spec: dict, colors: dict | None = None, *, where: str = "anchor_feature_grid", **_kw) -> tuple[str, float, float]:
    anchor = spec.get("anchor")
    features = spec.get("features")
    if not isinstance(anchor, dict) or not str(anchor.get("header") or anchor.get("title") or "").strip():
        raise TemplateInputError(f"{where}: anchor requires 'header' or 'title'")
    if not isinstance(features, list) or not 2 <= len(features) <= 4:
        raise TemplateInputError(f"{where}: features requires 2..4 items")

    col = _exec_colors(colors)
    W = max(760.0, float(spec.get("canvas_width") or 1180.0))
    compact = bool(spec.get("compact")) or (0.0 < float(spec.get("max_height") or spec.get("_slot_height") or 0.0) <= 270.0)
    rx = _rx_attr(col)
    font = col["font"]

    arr_lbl = str(spec.get("arrow_label") or "").strip()
    left_w = round(W * 0.305, 1)
    arrow_gap = max(68.0, round(text_width(arr_lbl, 14.0, bold=True) + 24.0, 1)) if arr_lbl else 66.0
    right_x = left_w + arrow_gap
    right_w = W - right_x
    col_gap = 16.0
    row_gap = 12.0 if compact else 14.0
    card_w = (right_w - col_gap) / 2.0
    rows_n = (len(features) + 1) // 2

    # Measure right cards (all text >= 14.0px for 14% downscale headroom above 9pt floor)
    f_plans = []
    max_card_h = 108.0 if compact else 128.0
    fs_t = 15.0 if compact else 15.8
    fs_d = 14.0 if compact else 14.2
    for idx, feat in enumerate(features):
        fd = feat if isinstance(feat, dict) else {"title": str(feat)}
        badge = str(fd.get("badge") or f"{idx + 1:02d}").strip()
        ftitle = str(fd.get("title") or "").strip()
        fdet = str(fd.get("detail") or fd.get("text") or "").strip()
        tone = _tone_hex(fd.get("tone"), col, "slate")
        t_lines = _safe_wrap(f"{badge} · {ftitle}" if badge and not ftitle.startswith(badge) else ftitle, fs_t, card_w - 30.0, 2, f"{where}.features[{idx}].title", bold=True)
        d_lines = _safe_wrap(fdet, fs_d, card_w - 30.0, 3, f"{where}.features[{idx}].detail")
        need = 16.0 + len(t_lines) * (fs_t + 6.0) + 6.0 + len(d_lines) * (fs_d + 6.0) + 14.0
        max_card_h = max(max_card_h, need)
        f_plans.append((t_lines, d_lines, tone))

    # Measure left anchor card
    a_hdr = str(anchor.get("header") or anchor.get("title") or "").strip()
    a_hi = str(anchor.get("highlight") or anchor.get("milestone") or "").strip()
    a_sub = str(anchor.get("title") if anchor.get("header") else (anchor.get("subtitle") or "")).strip()
    a_body = str(anchor.get("body") or anchor.get("detail") or "").strip()
    hi_lines = _safe_wrap(a_hi, 15.0, left_w - 40.0, 2, f"{where}.anchor.highlight", bold=True) if a_hi else []
    sub_lines = _safe_wrap(a_sub, 14.8, left_w - 36.0, 2, f"{where}.anchor.title", bold=True) if a_sub else []
    body_lines = _safe_wrap(a_body, fs_d, left_w - 36.0, 4, f"{where}.anchor.body")
    hdr_h = 36.0 if compact else 38.0
    hi_h = (len(hi_lines) * 21.0 + 18.0) if hi_lines else 0.0
    left_need = hdr_h + 14.0 + (hi_h + 12.0 if hi_h else 0.0) + (len(sub_lines) * 21.0 + 8.0 if sub_lines else 0.0) + len(body_lines) * (fs_d + 6.5) + 24.0

    right_total_h = rows_n * max_card_h + max(0, rows_n - 1) * row_gap
    H = round(max(right_total_h, left_need, 228.0 if compact else 264.0), 1)
    if H > right_total_h and rows_n > 0:
        max_card_h = (H - max(0, rows_n - 1) * row_gap) / rows_n

    ls = col["layout_style"]
    parts = [_svg_open(W, H)]
    # Left anchor card (style-morphed across classic / bento / heterogeneous / swiss)
    parts.extend(_card_box(ls, 0.0, 0.0, left_w, H, fill=col["accent_soft"] if ls == "classic_grid" else "#FFFFFF", stroke=col["accent"], sw=1.5, rx=rx, top_rule_color=col["accent"], cut=14.0))
    ah_fs = 15.0 if text_width(a_hdr, 15.0, bold=True) <= left_w - 28.0 else 14.0
    parts.extend(_hdr_bar(ls, 0.0, 0.0, left_w, hdr_h, col["accent"], a_hdr, font, ah_fs, cut=14.0))

    ly = hdr_h + 12.0
    if hi_lines:
        if ls == "soft_capsule_bento":
            parts.append(f'<rect x="12" y="{ly:.1f}" width="{left_w - 24:.1f}" height="{hi_h:.1f}" fill="{col["navy"]}" rx="{min(16.0, hi_h / 2):.1f}"/>')
        elif ls == "heterogeneous_topology":
            parts.append(f'<polygon points="{chamfer_polygon_points(12.0, ly, left_w - 24.0, hi_h, cut=8.0)}" fill="{col["navy"]}"/>')
        elif ls == "frameless_swiss":
            parts.append(f'<rect x="4" y="{ly:.1f}" width="{left_w - 8:.1f}" height="{hi_h:.1f}" fill="{col["muted_bg"]}"/>')
            parts.append(f'<line x1="4" y1="{ly:.1f}" x2="4" y2="{ly + hi_h:.1f}" stroke="{col["navy"]}" stroke-width="3.0"/>')
        else:
            parts.append(f'<rect x="12" y="{ly:.1f}" width="{left_w - 24:.1f}" height="{hi_h:.1f}" fill="{col["navy"]}"/>')
        hy = ly + hi_h / 2.0 - (len(hi_lines) - 1) * 10.5 + 5.0
        hi_fg = col["navy"] if ls == "frameless_swiss" else "#FFFFFF"
        for ln in hi_lines:
            parts.append(f'<text x="{left_w / 2.0:.1f}" y="{hy:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{hi_fg}" text-anchor="middle">{_esc(ln)}</text>')
            hy += 21.0
        ly += hi_h + 10.0

    inner_h = max(62.0, H - ly - 12.0)
    if ls == "classic_grid":
        parts.append(f'<rect x="12" y="{ly:.1f}" width="{left_w - 24:.1f}" height="{inner_h:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
    elif ls == "soft_capsule_bento":
        parts.append(f'<rect x="12" y="{ly:.1f}" width="{left_w - 24:.1f}" height="{inner_h:.1f}" fill="{col["accent_soft"]}" stroke="none" rx="14"/>')
    elif ls == "heterogeneous_topology":
        parts.append(f'<polygon points="{chamfer_polygon_points(12.0, ly, left_w - 24.0, inner_h, cut=8.0)}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="0.9"/>')
    ty = ly + 23.0
    for ln in sub_lines:
        parts.append(f'<text x="{10 if ls == "frameless_swiss" else 22}" y="{ty:.1f}" font-family="{font}" font-size="14.8" font-weight="700" fill="{col["navy"]}">{_esc(ln)}</text>')
        ty += 21.0
    if sub_lines:
        ty += 4.0
    for ln in body_lines:
        parts.append(f'<text x="{10 if ls == "frameless_swiss" else 22}" y="{ty:.1f}" font-family="{font}" font-size="{fs_d:.1f}" fill="{col["ink"]}">{_esc(ln)}</text>')
        ty += fs_d + 6.5

    # Connecting labeled right arrow
    ay = H / 2.0
    parts.extend(_arrow_vec(ls, left_w + 8.0, ay, right_x - 6.0, ay, col["accent"], label=arr_lbl, font=font))

    # Right 2x2 feature cards
    for idx, (t_lines, d_lines, tone) in enumerate(f_plans):
        r, c = divmod(idx, 2)
        cx = right_x + c * (card_w + col_gap)
        cy = r * (max_card_h + row_gap)
        cw = right_w if (idx == len(f_plans) - 1 and len(f_plans) % 2 == 1) else card_w
        parts.extend(_card_box(ls, cx, cy, cw, max_card_h, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, rail_color=tone, top_rule_color=tone, cut=11.0))
        ty = cy + (29.0 if ls == "soft_capsule_bento" else (26.0 if ls == "frameless_swiss" else 25.0))
        tx_in = cx + (6.0 if ls == "frameless_swiss" else 16.0)
        for ln in t_lines:
            parts.append(f'<text x="{tx_in:.1f}" y="{ty:.1f}" font-family="{font}" font-size="{fs_t:.1f}" font-weight="700" fill="{col["slate"]}">{_esc(ln)}</text>')
            ty += fs_t + 6.0
        ty += 4.0
        for ln in d_lines:
            parts.append(f'<text x="{tx_in:.1f}" y="{ty:.1f}" font-family="{font}" font-size="{fs_d:.1f}" fill="{col["ink"]}">{_esc(ln)}</text>')
            ty += fs_d + 6.5

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 2. ui.equation_synthesis — `A (+) B (->) C` Formula + Optional 1->N Branch Roadmap
# ---------------------------------------------------------------------------
def render_equation_synthesis(spec: dict, colors: dict | None = None, *, where: str = "equation_synthesis", **_kw) -> tuple[str, float, float]:
    base_d = spec.get("base")
    focus_d = spec.get("focus")
    out_d = spec.get("outcome")
    if not isinstance(base_d, dict) or not isinstance(focus_d, dict) or not isinstance(out_d, dict):
        raise TemplateInputError(f"{where}: requires 'base', 'focus', and 'outcome' objects")

    col = _exec_colors(colors)
    W = max(840.0, float(spec.get("canvas_width") or 1180.0))
    compact = bool(spec.get("compact"))
    rx = _rx_attr(col)
    font = col["font"]

    # Top Formula Geometry: base (28%) + plus (44px) + focus (45%) + arrow (44px) + outcome (remaining ~19%)
    plus_gap = 42.0
    arr_gap = 42.0
    avail_w = W - plus_gap - arr_gap
    base_w = round(avail_w * 0.30, 1)
    focus_w = round(avail_w * 0.48, 1)
    out_w = round(avail_w - base_w - focus_w, 1)
    focus_x = base_w + plus_gap
    out_x = focus_x + focus_w + arr_gap

    hdr_h = 34.0
    base_items = base_d.get("items") or []
    focus_cols = focus_d.get("columns") or focus_d.get("items") or []
    out_bullets = out_d.get("bullets") or out_d.get("items") or []

    # Measure top band height (all text >= 14.0px for 14% downscale headroom above 9pt floor)
    fs_t = 14.5
    fs_d = 14.0
    b_item_h = 62.0 if compact else 68.0
    base_h = hdr_h + 14.0 + max(1, len(base_items)) * b_item_h + max(0, len(base_items) - 1) * 10.0 + 12.0
    top_h = round(max(192.0 if compact else 214.0, base_h), 1)

    roadmap = spec.get("roadmap") if isinstance(spec.get("roadmap"), dict) else None
    sec_gap = 24.0 if roadmap else 0.0
    rm_title = str((roadmap or {}).get("heading") or "").strip()
    rm_hdr_offset = 30.0 if rm_title else 0.0
    rm_h = 0.0
    if roadmap:
        branches = roadmap.get("branches") or []
        rm_goal = roadmap.get("goal") or roadmap.get("stage3")
        n_right = len(branches) if branches else (1 if isinstance(rm_goal, dict) else 0)
        rm_h = max(196.0 if compact else 218.0, n_right * (66.0 if compact else 72.0) + max(0, n_right - 1) * 10.0)

    ls = col["layout_style"]
    H = round(top_h + (sec_gap + rm_hdr_offset + rm_h if roadmap else 0.0) + 4.0, 1)
    parts = [_svg_open(W, H)]

    # --- Top Band: Base (A) ---
    parts.extend(_card_box(ls, 0.0, 0.0, base_w, top_h, fill=col["muted_bg"] if ls == "classic_grid" else "#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["slate"], cut=13.0))
    parts.extend(_hdr_bar(ls, 0.0, 0.0, base_w, hdr_h, col["slate"], base_d.get("title") or "基础条件", font, 14.5, cut=13.0))
    if base_items:
        ih = (top_h - hdr_h - 24.0 - max(0, len(base_items) - 1) * 10.0) / len(base_items)
        for i, it in enumerate(base_items):
            id_d = it if isinstance(it, dict) else {"title": str(it)}
            iy = hdr_h + 12.0 + i * (ih + 10.0)
            if ls == "soft_capsule_bento":
                parts.append(f'<rect x="12" y="{iy:.1f}" width="{base_w - 24:.1f}" height="{ih:.1f}" fill="{col["muted_bg"]}" stroke="none" rx="12"/>')
            elif ls == "heterogeneous_topology":
                parts.append(f'<polygon points="{chamfer_polygon_points(12.0, iy, base_w - 24.0, ih, cut=7.0)}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="0.9"/>')
            elif ls == "frameless_swiss":
                if i > 0:
                    parts.append(f'<line x1="6" y1="{iy - 5:.1f}" x2="{base_w - 6:.1f}" y2="{iy - 5:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>')
            else:
                parts.append(f'<rect x="12" y="{iy:.1f}" width="{base_w - 24:.1f}" height="{ih:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
                parts.append(f'<rect x="12" y="{iy:.1f}" width="4" height="{ih:.1f}" fill="{col["slate"]}"/>')
            tx_b = 8.0 if ls == "frameless_swiss" else 24.0
            parts.append(f'<text x="{tx_b:.1f}" y="{iy + 24:.1f}" font-family="{font}" font-size="{fs_t}" font-weight="700" fill="{col["slate"]}">{_esc(id_d.get("title") or "")}</text>')
            dl = _safe_wrap(id_d.get("detail") or id_d.get("text") or "", fs_d, base_w - 42.0, 2, f"{where}.base[{i}]")
            dy = iy + 46.0
            for ln in dl:
                if dy < iy + ih - 3.0:
                    parts.append(f'<text x="{tx_b:.1f}" y="{dy:.1f}" font-family="{font}" font-size="{fs_d}" fill="{col["muted"]}">{_esc(ln)}</text>')
                    dy += 18.5

    # Circle / Hex / Hairline `+` badge
    pcx, pcy = base_w + plus_gap / 2.0, top_h / 2.0
    if ls == "heterogeneous_topology":
        parts.append(f'<polygon points="{hex_badge_points(pcx, pcy, 15.0)}" fill="{col["accent_soft"]}" stroke="{col["accent"]}" stroke-width="1.8"/>')
    elif ls == "frameless_swiss":
        parts.append(f'<circle cx="{pcx:.1f}" cy="{pcy:.1f}" r="14" fill="none" stroke="{col["slate"]}" stroke-width="1.2"/>')
    else:
        parts.append(f'<circle cx="{pcx:.1f}" cy="{pcy:.1f}" r="14" fill="#FFFFFF" stroke="{col["accent"]}" stroke-width="1.8"/>')
    plus_col = col["slate"] if ls == "frameless_swiss" else col["accent"]
    parts.append(f'<line x1="{pcx - 6:.1f}" y1="{pcy:.1f}" x2="{pcx + 6:.1f}" y2="{pcy:.1f}" stroke="{plus_col}" stroke-width="2.2"/>')
    parts.append(f'<line x1="{pcx:.1f}" y1="{pcy - 6:.1f}" x2="{pcx:.1f}" y2="{pcy + 6:.1f}" stroke="{plus_col}" stroke-width="2.2"/>')

    # --- Top Band: Focus (B) ---
    parts.extend(_card_box(ls, focus_x, 0.0, focus_w, top_h, fill=col["accent_soft"] if ls == "classic_grid" else "#FFFFFF", stroke=col["accent"], sw=1.6, rx=rx, top_rule_color=col["accent"], cut=13.0))
    parts.extend(_hdr_bar(ls, focus_x, 0.0, focus_w, hdr_h, col["accent"], focus_d.get("title") or "核心构建能力", font, 14.5, cut=13.0))
    if focus_cols:
        nc = len(focus_cols)
        fc_gap = 12.0
        fc_w = (focus_w - 24.0 - fc_gap * (nc - 1)) / nc
        fc_h = top_h - hdr_h - 24.0
        for i, fc in enumerate(focus_cols):
            fcd = fc if isinstance(fc, dict) else {"title": str(fc)}
            fx = focus_x + 12.0 + i * (fc_w + fc_gap)
            fy = hdr_h + 12.0
            if ls == "soft_capsule_bento":
                parts.append(f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fc_w:.1f}" height="{fc_h:.1f}" fill="{col["accent_soft"]}" stroke="none" rx="14"/>')
                parts.append(f'<rect x="{fx + 8:.1f}" y="{fy + 8:.1f}" width="{fc_w - 16:.1f}" height="28" fill="{col["slate"]}" rx="10"/>')
                parts.append(f'<text x="{fx + 18:.1f}" y="{fy + 27:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF">{_esc(fcd.get("title") or "")}</text>')
            elif ls == "heterogeneous_topology":
                parts.append(f'<polygon points="{chamfer_polygon_points(fx, fy, fc_w, fc_h, cut=9.0)}" fill="{col["accent_soft"]}" stroke="{col["accent"]}" stroke-width="1.1"/>')
                parts.append(f'<polygon points="{top_chamfer_points(fx, fy, fc_w, 30.0, cut=9.0)}" fill="{col["slate"]}"/>')
                parts.append(f'<text x="{fx + 14:.1f}" y="{fy + 20:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF">{_esc(fcd.get("title") or "")}</text>')
            elif ls == "frameless_swiss":
                if i > 0:
                    parts.append(f'<line x1="{fx - fc_gap / 2:.1f}" y1="{fy + 4:.1f}" x2="{fx - fc_gap / 2:.1f}" y2="{fy + fc_h - 4:.1f}" stroke="#D8D4C9" stroke-width="0.9"/>')
                parts.append(f'<text x="{fx + 4:.1f}" y="{fy + 22:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{col["accent"]}">{_esc(fcd.get("title") or "")}</text>')
            else:
                parts.append(f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fc_w:.1f}" height="{fc_h:.1f}" fill="#FFFFFF" stroke="{col["accent"]}" stroke-width="1.1"{rx}/>')
                parts.append(f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{fc_w:.1f}" height="30" fill="{col["slate"]}"/>')
                parts.append(f'<text x="{fx + 10:.1f}" y="{fy + 20:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF">{_esc(fcd.get("title") or "")}</text>')
            ty = fy + (52.0 if ls == "soft_capsule_bento" else (46.0 if ls == "frameless_swiss" else 50.0))
            tx_fc = fx + (4.0 if ls == "frameless_swiss" else 12.0)
            sub = str(fcd.get("subtitle") or "").strip()
            if sub:
                for ln in _safe_wrap(sub, 14.2, fc_w - 20.0, 2, f"{where}.focus[{i}].sub", bold=True):
                    parts.append(f'<text x="{tx_fc:.1f}" y="{ty:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["navy"]}">{_esc(ln)}</text>')
                    ty += 20.0
                ty += 4.0
            for ln in _safe_wrap(fcd.get("detail") or fcd.get("text") or "", fs_d, fc_w - 20.0, 4, f"{where}.focus[{i}].det"):
                if ty < fy + fc_h - 4.0:
                    parts.append(f'<text x="{tx_fc:.1f}" y="{ty:.1f}" font-family="{font}" font-size="{fs_d}" fill="{col["ink"]}">{_esc(ln)}</text>')
                    ty += 19.5

    # Right arrow -> Outcome
    parts.extend(_arrow_vec(ls, focus_x + focus_w + 6.0, pcy, out_x - 4.0, pcy, col["accent"]))

    # --- Top Band: Outcome (C) ---
    if ls == "soft_capsule_bento":
        parts.append(f'<rect x="{out_x:.1f}" y="0" width="{out_w:.1f}" height="{top_h:.1f}" fill="{col["navy"]}" rx="18"/>')
    elif ls == "heterogeneous_topology":
        parts.append(f'<polygon points="{chamfer_polygon_points(out_x, 0.0, out_w, top_h, cut=16.0)}" fill="{col["navy"]}"/>')
    elif ls == "frameless_swiss":
        parts.append(f'<rect x="{out_x:.1f}" y="0" width="{out_w:.1f}" height="{top_h:.1f}" fill="{col["muted_bg"]}"/>')
        parts.append(f'<line x1="{out_x:.1f}" y1="0" x2="{out_x + out_w:.1f}" y2="0" stroke="{col["navy"]}" stroke-width="2.5"/>')
    else:
        parts.append(f'<rect x="{out_x:.1f}" y="0" width="{out_w:.1f}" height="{top_h:.1f}" fill="{col["navy"]}"{rx}/>')
    out_fg = col["navy"] if ls == "frameless_swiss" else "#FFFFFF"
    out_sub = col["muted"] if ls == "frameless_swiss" else "#CBD5E1"
    out_bul = col["ink"] if ls == "frameless_swiss" else "#E2E8F0"
    oy = top_h * 0.23
    obadge = str(out_d.get("badge") or "").strip()
    if obadge:
        parts.append(f'<text x="{out_x + out_w / 2:.1f}" y="{oy:.1f}" font-family="{font}" font-size="14" fill="{out_sub}" text-anchor="middle">{_esc(obadge)}</text>')
        oy += 28.0
    for ln in _safe_wrap(out_d.get("title") or "", 17.5, out_w - 24.0, 2, f"{where}.outcome.title", bold=True):
        parts.append(f'<text x="{out_x + out_w / 2:.1f}" y="{oy:.1f}" font-family="{font}" font-size="17.5" font-weight="700" fill="{out_fg}" text-anchor="middle">{_esc(ln)}</text>')
        oy += 25.0
    parts.append(f'<line x1="{out_x + 28:.1f}" y1="{oy - 4:.1f}" x2="{out_x + out_w - 28:.1f}" y2="{oy - 4:.1f}" stroke="{"#C9C4B8" if ls == "frameless_swiss" else "#4A6B8A"}" stroke-width="1.0"/>')
    oy += 19.0
    for btxt in out_bullets[:3]:
        for ln in _safe_wrap(str(btxt), 14.0, out_w - 24.0, 2, f"{where}.outcome.bullet"):
            if oy < top_h - 6.0:
                parts.append(f'<text x="{out_x + out_w / 2:.1f}" y="{oy:.1f}" font-family="{font}" font-size="14" fill="{out_bul}" text-anchor="middle">{_esc(ln)}</text>')
                oy += 20.0

    # --- Optional Bottom Band: Stage 1 -> Stage 2 -> 1-to-N Orthogonal Branches (or Stage 3 / Goal Card) ---
    if roadmap:
        ry0 = top_h + sec_gap
        if rm_title:
            parts.append(f'<text x="0" y="{ry0 + 18:.1f}" font-family="{font}" font-size="16" font-weight="700" fill="{col["slate"]}">{_esc(rm_title)}</text>')
            ry0 += rm_hdr_offset

        st1 = roadmap.get("stage1") or {}
        st2 = roadmap.get("stage2") or {}
        branches = roadmap.get("branches") or []
        rm_goal = roadmap.get("goal") or roadmap.get("stage3")
        albl = str(roadmap.get("arrow_label") or "").strip()
        s1_w = round(W * 0.28, 1)
        g12 = max(66.0, round(text_width(albl, 14.0, bold=True) + 24.0, 1)) if albl else 64.0
        s2_x = s1_w + g12
        s2_w = round(W * 0.30, 1)
        g23 = 56.0
        b_x = s2_x + s2_w + g23
        b_w = W - b_x

        # Stage 1 box (style-morphed)
        parts.extend(_card_box(ls, 0.0, ry0, s1_w, rm_h, fill=col["muted_bg"] if ls == "classic_grid" else "#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["slate"], cut=12.0))
        parts.extend(_hdr_bar(ls, 0.0, ry0, s1_w, 34.0, col["slate"], st1.get("title") or "① 依托基础", font, 14.5, cut=12.0))
        s1_items = st1.get("items") or []
        if s1_items:
            ih1 = (rm_h - 34.0 - 22.0 - max(0, len(s1_items) - 1) * 8.0) / len(s1_items)
            for i, it in enumerate(s1_items):
                id_d = it if isinstance(it, dict) else {"title": str(it)}
                iy = ry0 + 44.0 + i * (ih1 + 8.0)
                if ls == "soft_capsule_bento":
                    parts.append(f'<rect x="12" y="{iy:.1f}" width="{s1_w - 24:.1f}" height="{ih1:.1f}" fill="{col["muted_bg"]}" stroke="none" rx="12"/>')
                elif ls == "heterogeneous_topology":
                    parts.append(f'<polygon points="{chamfer_polygon_points(12.0, iy, s1_w - 24.0, ih1, cut=7.0)}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="0.9"/>')
                elif ls == "frameless_swiss":
                    if i > 0:
                        parts.append(f'<line x1="6" y1="{iy - 4:.1f}" x2="{s1_w - 6:.1f}" y2="{iy - 4:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>')
                else:
                    parts.append(f'<rect x="12" y="{iy:.1f}" width="{s1_w - 24:.1f}" height="{ih1:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
                tx1 = 6.0 if ls == "frameless_swiss" else 22.0
                t1_ln = _safe_wrap(id_d.get("title") or "", 14.2, s1_w - 40.0, 2, f"{where}.rm.s1[{i}].t", bold=True)
                ty1 = iy + 23.0
                for tln in t1_ln:
                    if ty1 < iy + ih1 - 4.0:
                        parts.append(f'<text x="{tx1:.1f}" y="{ty1:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["slate"]}">{_esc(tln)}</text>')
                        ty1 += 20.0
                if id_d.get("detail"):
                    d1_lns = _safe_wrap(id_d.get("detail"), 14.0, s1_w - 40.0, 2, f"{where}.rm.s1[{i}].d")
                    dy1 = ty1 + 4.0
                    for ln in d1_lns:
                        if dy1 < iy + ih1 - 3.0:
                            parts.append(f'<text x="{tx1:.1f}" y="{dy1:.1f}" font-family="{font}" font-size="14" fill="{col["muted"]}">{_esc(ln)}</text>')
                            dy1 += 19.0

        # Arrow 1 -> 2
        rm_cy = ry0 + rm_h / 2.0
        parts.extend(_arrow_vec(ls, s1_w + 8.0, rm_cy, s2_x - 4.0, rm_cy, col["accent"], label=albl, font=font))

        # Stage 2 focal box (supports BOTH goal_title/sub_title AND structured items[] schema!)
        parts.extend(_card_box(ls, s2_x, ry0, s2_w, rm_h, fill=col["accent_soft"] if ls == "classic_grid" else "#FFFFFF", stroke=col["accent"], sw=1.6, rx=rx, top_rule_color=col["accent"], cut=12.0))
        parts.extend(_hdr_bar(ls, s2_x, ry0, s2_w, 34.0, col["accent"], st2.get("title") or "② 核心工作目标", font, 14.5, cut=12.0))
        s2_items = st2.get("items") or []
        has_s2_dual = bool(str(st2.get("goal_title") or "").strip() or str(st2.get("sub_title") or "").strip())
        if s2_items and not has_s2_dual:
            ih2 = (rm_h - 34.0 - 22.0 - max(0, len(s2_items) - 1) * 8.0) / len(s2_items)
            for i, it in enumerate(s2_items):
                id_d = it if isinstance(it, dict) else {"title": str(it)}
                iy = ry0 + 44.0 + i * (ih2 + 8.0)
                if ls == "soft_capsule_bento":
                    parts.append(f'<rect x="{s2_x + 12:.1f}" y="{iy:.1f}" width="{s2_w - 24:.1f}" height="{ih2:.1f}" fill="{col["accent_soft"]}" stroke="none" rx="12"/>')
                elif ls == "heterogeneous_topology":
                    parts.append(f'<polygon points="{chamfer_polygon_points(s2_x + 12.0, iy, s2_w - 24.0, ih2, cut=7.0)}" fill="{col["accent_soft"]}" stroke="{col["accent"]}" stroke-width="1.0"/>')
                elif ls != "frameless_swiss":
                    parts.append(f'<rect x="{s2_x + 12:.1f}" y="{iy:.1f}" width="{s2_w - 24:.1f}" height="{ih2:.1f}" fill="#FFFFFF" stroke="{col["accent"]}" stroke-width="1.1"{rx}/>')
                    parts.append(f'<rect x="{s2_x + 12:.1f}" y="{iy:.1f}" width="4" height="{ih2:.1f}" fill="{col["accent"]}"/>')
                tx2 = s2_x + (6.0 if ls == "frameless_swiss" else 24.0)
                t2_ln = _safe_wrap(id_d.get("title") or "", 14.2, s2_w - 42.0, 2, f"{where}.rm.s2[{i}].t", bold=True)
                ty2 = iy + 23.0
                for tln in t2_ln:
                    if ty2 < iy + ih2 - 4.0:
                        parts.append(f'<text x="{tx2:.1f}" y="{ty2:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["navy"]}">{_esc(tln)}</text>')
                        ty2 += 20.0
                if id_d.get("detail") or id_d.get("text"):
                    d2_lns = _safe_wrap(id_d.get("detail") or id_d.get("text"), 14.0, s2_w - 42.0, 2, f"{where}.rm.s2[{i}].d")
                    dy2 = ty2 + 4.0
                    for ln in d2_lns:
                        if dy2 < iy + ih2 - 3.0:
                            parts.append(f'<text x="{tx2:.1f}" y="{dy2:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                            dy2 += 19.0
        else:
            top_box_h = (rm_h - 34.0 - 30.0) * 0.48
            bot_box_h = (rm_h - 34.0 - 30.0) * 0.52
            if ls == "soft_capsule_bento":
                parts.append(f'<rect x="{s2_x + 12:.1f}" y="{ry0 + 44:.1f}" width="{s2_w - 24:.1f}" height="{top_box_h:.1f}" fill="{col["accent_soft"]}" stroke="none" rx="12"/>')
            elif ls == "heterogeneous_topology":
                parts.append(f'<polygon points="{chamfer_polygon_points(s2_x + 12.0, ry0 + 44.0, s2_w - 24.0, top_box_h, cut=7.0)}" fill="{col["accent_soft"]}" stroke="{col["accent"]}" stroke-width="1.0"/>')
            elif ls != "frameless_swiss":
                parts.append(f'<rect x="{s2_x + 12:.1f}" y="{ry0 + 44:.1f}" width="{s2_w - 24:.1f}" height="{top_box_h:.1f}" fill="#FFFFFF" stroke="{col["accent"]}" stroke-width="1.1"{rx}/>')
            gt_lns = _safe_wrap(st2.get("goal_title") or "", 14.2, s2_w - 42.0, 1, f"{where}.rm.s2.gt", bold=True)
            gd_lns = _safe_wrap(st2.get("goal_detail") or "", 14.0, s2_w - 42.0, 2, f"{where}.rm.s2.gd")
            tx2a = s2_x + (6.0 if ls == "frameless_swiss" else 22.0)
            parts.append(f'<text x="{tx2a:.1f}" y="{ry0 + 66:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["accent"]}">{_esc(gt_lns[0] if gt_lns else "")}</text>')
            gdy = ry0 + 88.0
            for ln in gd_lns:
                if gdy < ry0 + 44.0 + top_box_h - 3.0:
                    parts.append(f'<text x="{tx2a:.1f}" y="{gdy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                    gdy += 18.5
            by_sub = ry0 + 44.0 + top_box_h + 10.0
            if ls == "soft_capsule_bento":
                parts.append(f'<rect x="{s2_x + 12:.1f}" y="{by_sub:.1f}" width="{s2_w - 24:.1f}" height="{bot_box_h:.1f}" fill="{col["navy"]}" rx="12"/>')
            elif ls == "heterogeneous_topology":
                parts.append(f'<polygon points="{chamfer_polygon_points(s2_x + 12.0, by_sub, s2_w - 24.0, bot_box_h, cut=8.0)}" fill="{col["navy"]}"/>')
            elif ls == "frameless_swiss":
                parts.append(f'<rect x="{s2_x + 4:.1f}" y="{by_sub:.1f}" width="{s2_w - 8:.1f}" height="{bot_box_h:.1f}" fill="{col["muted_bg"]}"/>')
                parts.append(f'<line x1="{s2_x + 4:.1f}" y1="{by_sub:.1f}" x2="{s2_x + 4:.1f}" y2="{by_sub + bot_box_h:.1f}" stroke="{col["navy"]}" stroke-width="2.5"/>')
            else:
                parts.append(f'<rect x="{s2_x + 12:.1f}" y="{by_sub:.1f}" width="{s2_w - 24:.1f}" height="{bot_box_h:.1f}" fill="{col["navy"]}"{rx}/>')
            st_lns = _safe_wrap(st2.get("sub_title") or "", 14.5, s2_w - 40.0, 1, f"{where}.rm.s2.st", bold=True)
            sd_lns = _safe_wrap(st2.get("sub_detail") or "", 14.0, s2_w - 40.0, 2, f"{where}.rm.s2.sd")
            sub_fg = col["navy"] if ls == "frameless_swiss" else "#FFFFFF"
            sub_det_fg = col["ink"] if ls == "frameless_swiss" else "#CBD5E1"
            parts.append(f'<text x="{s2_x + s2_w / 2:.1f}" y="{by_sub + bot_box_h * 0.40:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="{sub_fg}" text-anchor="middle">{_esc(st_lns[0] if st_lns else "")}</text>')
            sdy = by_sub + bot_box_h * 0.70
            for ln in sd_lns:
                if sdy < by_sub + bot_box_h - 4.0:
                    parts.append(f'<text x="{s2_x + s2_w / 2:.1f}" y="{sdy:.1f}" font-family="{font}" font-size="14" fill="{sub_det_fg}" text-anchor="middle">{_esc(ln)}</text>')
                    sdy += 18.5

        # Orthogonal or curved 1->N fanout bus + branch cards
        if branches:
            bh_each = (rm_h - max(0, len(branches) - 1) * 10.0) / len(branches)
            bus_x = s2_x + s2_w + g23 * 0.48
            ys = [ry0 + i * (bh_each + 10.0) + bh_each / 2.0 for i in range(len(branches))]
            if ls != "heterogeneous_topology":
                sw_bus = "1.4" if ls == "frameless_swiss" else "2.0"
                parts.append(f'<line x1="{s2_x + s2_w:.1f}" y1="{rm_cy:.1f}" x2="{bus_x:.1f}" y2="{rm_cy:.1f}" stroke="{col["accent"]}" stroke-width="{sw_bus}"/>')
                parts.append(f'<line x1="{bus_x:.1f}" y1="{ys[0]:.1f}" x2="{bus_x:.1f}" y2="{ys[-1]:.1f}" stroke="{col["accent"]}" stroke-width="{sw_bus}"/>')
            for i, br in enumerate(branches):
                brd = br if isinstance(br, dict) else {"title": str(br)}
                by_i = ry0 + i * (bh_each + 10.0)
                cy_i = ys[i]
                if ls == "heterogeneous_topology":
                    parts.append(f'<path d="M {s2_x + s2_w:.1f} {rm_cy:.1f} C {bus_x:.1f} {rm_cy:.1f}, {bus_x:.1f} {cy_i:.1f}, {b_x - 10:.1f} {cy_i:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="2.0"/>')
                else:
                    parts.append(f'<line x1="{bus_x:.1f}" y1="{cy_i:.1f}" x2="{b_x - 10:.1f}" y2="{cy_i:.1f}" stroke="{col["accent"]}" stroke-width="{"1.4" if ls == "frameless_swiss" else "2.0"}"/>')
                parts.append(f'<polygon points="{b_x - 12:.1f},{cy_i - 5:.1f} {b_x - 2:.1f},{cy_i:.1f} {b_x - 12:.1f},{cy_i + 5:.1f}" fill="{col["accent"]}"/>')
                btone = _tone_hex(brd.get("tone"), col, "navy")
                parts.extend(_card_box(ls, b_x, by_i, b_w, bh_each, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, rail_color=btone if ls == "classic_grid" else "", top_rule_color=btone, cut=9.0))
                bt_txt = f"{brd.get('badge')} {brd.get('title')}" if brd.get("badge") else str(brd.get("title") or "")
                bt_lns = _safe_wrap(bt_txt, 14.2, b_w - 26.0, 1, f"{where}.rm.br[{i}].t", bold=True)
                tx_b = b_x + (4.0 if ls == "frameless_swiss" else 16.0)
                parts.append(f'<text x="{tx_b:.1f}" y="{by_i + 24:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["slate"]}">{_esc(bt_lns[0] if bt_lns else bt_txt)}</text>')
                if brd.get("detail"):
                    bd_lns = _safe_wrap(brd.get("detail"), 14.0, b_w - 26.0, 2, f"{where}.rm.br[{i}].d")
                    bdy = by_i + 46.0
                    for ln in bd_lns:
                        if bdy < by_i + bh_each - 3.0:
                            parts.append(f'<text x="{tx_b:.1f}" y="{bdy:.1f}" font-family="{font}" font-size="14" fill="{col["muted"]}">{_esc(ln)}</text>')
                            bdy += 18.5
        elif isinstance(rm_goal, dict):
            # Single stage3 / goal destination card connected via straight focal arrow
            parts.append(f'<line x1="{s2_x + s2_w + 6:.1f}" y1="{rm_cy:.1f}" x2="{b_x - 12:.1f}" y2="{rm_cy:.1f}" stroke="{col["accent"]}" stroke-width="2.4"/>')
            parts.append(f'<polygon points="{b_x - 14:.1f},{rm_cy - 6:.1f} {b_x - 2:.1f},{rm_cy:.1f} {b_x - 14:.1f},{rm_cy + 6:.1f}" fill="{col["accent"]}"/>')
            parts.append(f'<rect x="{b_x:.1f}" y="{ry0:.1f}" width="{b_w:.1f}" height="{rm_h:.1f}" fill="{col["muted_bg"]}" stroke="{col["navy"]}" stroke-width="1.4"{rx}/>')
            parts.append(f'<rect x="{b_x:.1f}" y="{ry0:.1f}" width="{b_w:.1f}" height="34" fill="{col["navy"]}"/>')
            parts.append(f'<text x="{b_x + 14:.1f}" y="{ry0 + 22:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="#FFFFFF">{_esc(rm_goal.get("title") or "③ 落地保障")}</text>')
            g_items = rm_goal.get("items") or []
            if g_items:
                ihg = (rm_h - 34.0 - 22.0 - max(0, len(g_items) - 1) * 8.0) / len(g_items)
                for i, gi in enumerate(g_items):
                    gd = gi if isinstance(gi, dict) else {"title": str(gi)}
                    iy = ry0 + 44.0 + i * (ihg + 8.0)
                    parts.append(f'<rect x="{b_x + 12:.1f}" y="{iy:.1f}" width="{b_w - 24:.1f}" height="{ihg:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
                    gt_l = _safe_wrap(gd.get("title") or "", 14.2, b_w - 40.0, 2, f"{where}.rm.goal[{i}].t", bold=True)
                    parts.append(f'<text x="{b_x + 22:.1f}" y="{iy + 24:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["slate"]}">{_esc(gt_l[0] if gt_l else "")}</text>')
                    if gd.get("detail"):
                        gd_l = _safe_wrap(gd.get("detail"), 14.0, b_w - 40.0, 2, f"{where}.rm.goal[{i}].d")
                        parts.append(f'<text x="{b_x + 22:.1f}" y="{iy + 46:.1f}" font-family="{font}" font-size="14" fill="{col["muted"]}">{_esc(gd_l[0] if gd_l else "")}</text>')
            else:
                parts.append(f'<rect x="{b_x + 12:.1f}" y="{ry0 + 46:.1f}" width="{b_w - 24:.1f}" height="{rm_h - 58:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
                parts.append(f'<rect x="{b_x + 12:.1f}" y="{ry0 + 46:.1f}" width="4.5" height="{rm_h - 58:.1f}" fill="{col["navy"]}"/>')
                g_det = str(rm_goal.get("detail") or rm_goal.get("text") or "").strip()
                glns = _safe_wrap(g_det, 14.2, b_w - 46.0, 4, f"{where}.rm.goal.d")
                gy = ry0 + 46.0 + (rm_h - 58.0) / 2.0 - (len(glns) - 1) * 11.0 + 5.0
                for ln in glns:
                    parts.append(f'<text x="{b_x + 26:.1f}" y="{gy:.1f}" font-family="{font}" font-size="14.2" fill="{col["ink"]}">{_esc(ln)}</text>')
                    gy += 22.0

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 3. ui.bipolar_watershed — Dual-Pole Cases -> Flat Bilateral Arrow -> Convergent Target
# ---------------------------------------------------------------------------
def render_bipolar_watershed(spec: dict, colors: dict | None = None, *, where: str = "bipolar_watershed", **_kw) -> tuple[str, float, float]:
    left_cases = spec.get("left_cases") or spec.get("pros") or []
    right_cases = spec.get("right_cases") or spec.get("cons") or []
    ws = spec.get("watershed") or {}
    target = spec.get("target") or {}
    if not isinstance(left_cases, list) or not 1 <= len(left_cases) <= 4:
        raise TemplateInputError(f"{where}: left_cases requires 1..4 items")
    if not isinstance(right_cases, list) or not 1 <= len(right_cases) <= 4:
        raise TemplateInputError(f"{where}: right_cases requires 1..4 items")

    col = _exec_colors(colors)
    W = max(840.0, float(spec.get("canvas_width") or 1180.0))
    rx = _rx_attr(col)
    font = col["font"]

    gap_mid = 36.0
    col_w = (W - gap_mid) / 2.0
    rx0 = col_w + gap_mid
    n_rows = max(len(left_cases), len(right_cases))
    row_gap = 12.0

    # Measure case card height (all text >= 14.0px for 14% downscale headroom above 9pt floor)
    def _prep_case(item: Any, idx: int, side: str) -> tuple[str, str, list[str]]:
        d = item if isinstance(item, dict) else {"headline": str(item)}
        badge = str(d.get("badge") or d.get("tag") or f"{'正面' if side == 'L' else '警示'} {idx + 1}").strip()
        head = str(d.get("headline") or d.get("title") or "").strip()
        det = str(d.get("detail") or d.get("text") or "").strip()
        dlines = _safe_wrap(det, 14.0, col_w - 28.0, 2, f"{where}.{side}[{idx}]")
        return badge, head, dlines

    l_prepped = [_prep_case(x, i, "L") for i, x in enumerate(left_cases)]
    r_prepped = [_prep_case(x, i, "R") for i, x in enumerate(right_cases)]
    max_lines = max([len(x[2]) for x in l_prepped + r_prepped] or [1])
    card_h = 86.0 if max_lines <= 1 else 98.0
    cases_h = n_rows * card_h + max(0, n_rows - 1) * row_gap

    # Watershed bilateral bar
    ws_y = cases_h + 14.0
    ws_h = 46.0
    ws_cy = ws_y + ws_h / 2.0

    # Bottom convergent target box
    t_items = target.get("items") or []
    has_target = bool(target.get("title") or t_items)
    tgt_y = ws_y + ws_h + 22.0
    tgt_h = 104.0 if has_target else 0.0
    H = round((tgt_y + tgt_h + 4.0) if has_target else (ws_y + ws_h + 8.0), 1)

    ls = col["layout_style"]
    parts = [_svg_open(W, H)]
    # Subtle center divider between left and right case columns
    parts.append(f'<line x1="{W / 2.0:.1f}" y1="0" x2="{W / 2.0:.1f}" y2="{cases_h:.1f}" stroke="{"#C9C4B8" if ls == "frameless_swiss" else col["rule"]}" stroke-width="1.1" stroke-dasharray="{"none" if ls == "frameless_swiss" else "4,4"}"/>')

    for side_idx, (items, sx, accent_hex) in enumerate([(l_prepped, 0.0, col["accent"]), (r_prepped, rx0, col["risk"])]):
        for idx, (badge, head, dlines) in enumerate(items):
            y = idx * (card_h + row_gap)
            parts.extend(_card_box(ls, sx, y, col_w, card_h, fill="#FFFFFF", stroke=accent_hex, sw=1.2, rx=rx, rail_color=accent_hex if ls == "classic_grid" else "", top_rule_color=accent_hex, cut=10.0))
            bw = min(186.0, max(112.0, text_width(badge, 14.0, bold=True) + 24.0))
            bx = sx + (2.0 if ls == "frameless_swiss" else 14.0)
            parts.extend(_pill_badge(ls, bx, y + 10.0, bw, 25.0, accent_hex if ls == "frameless_swiss" else col["slate"], badge, "#FFFFFF", font, 14.0))
            h_avail = col_w - bw - 34.0
            h_txt = _safe_wrap(head, 15.0, h_avail, 1, f"{where}.head", bold=True)
            parts.append(f'<text x="{bx + bw + 12:.1f}" y="{y + 28:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{accent_hex}">{_esc(h_txt[0] if h_txt else head)}</text>')
            dy = y + 56.0
            for ln in dlines:
                parts.append(f'<text x="{bx:.1f}" y="{dy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                dy += 20.0

    # Style-morphed Opposing Bilateral Watershed (ZERO linearGradient!)
    hub_lbl = str(ws.get("center_label") or "双极平衡")
    left_lbl = str(ws.get("left_label") or "正向价值与实效")
    right_lbl = str(ws.get("right_label") or "风险警示与底线")
    hub_w = min(228.0, max(152.0, text_width(hub_lbl, 16.0, bold=True) + 34.0))
    hub_x0 = (W - hub_w) / 2.0
    hub_x1 = hub_x0 + hub_w
    tip_w = 42.0
    bar_half = 14.0

    if ls == "soft_capsule_bento":
        # Rounded opposing pill-bar + floating pill center hub
        parts.append(f'<rect x="6" y="{ws_y + 3:.1f}" width="{hub_x0 - 12:.1f}" height="{ws_h - 6:.1f}" fill="{col["accent"]}" rx="18"/>')
        parts.append(f'<rect x="{hub_x1 + 6:.1f}" y="{ws_y + 3:.1f}" width="{W - hub_x1 - 12:.1f}" height="{ws_h - 6:.1f}" fill="{col["risk"]}" rx="18"/>')
        parts.append(f'<rect x="{hub_x0 - 4:.1f}" y="{ws_y:.1f}" width="{hub_w + 8:.1f}" height="{ws_h:.1f}" fill="{col["slate"]}" rx="18"/>')
        parts.append(f'<text x="{W / 2:.1f}" y="{ws_cy + 5.5:.1f}" font-family="{font}" font-size="16" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(hub_lbl)}</text>')
        parts.append(f'<text x="{(hub_x0) / 2:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">← {_esc(left_lbl)}</text>')
        parts.append(f'<text x="{(hub_x1 + W) / 2:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(right_lbl)} →</text>')
    elif ls == "heterogeneous_topology":
        # Twin-blade diamond-hub opposing watershed (Style B signature centerpiece!)
        dia_rx = max(96.0, hub_w * 0.68)
        dia_ry = ws_h * 0.62
        parts.append(f'<polygon points="0,{ws_cy:.1f} {tip_w + 8:.1f},{ws_y + 2:.1f} {W / 2 - dia_rx + 18:.1f},{ws_cy - 13:.1f} {W / 2 - dia_rx + 18:.1f},{ws_cy + 13:.1f} {tip_w + 8:.1f},{ws_y + ws_h - 2:.1f}" fill="{col["accent"]}"/>')
        parts.append(f'<polygon points="{W:.1f},{ws_cy:.1f} {W - tip_w - 8:.1f},{ws_y + 2:.1f} {W / 2 + dia_rx - 18:.1f},{ws_cy - 13:.1f} {W / 2 + dia_rx - 18:.1f},{ws_cy + 13:.1f} {W - tip_w - 8:.1f},{ws_y + ws_h - 2:.1f}" fill="{col["risk"]}"/>')
        parts.append(f'<polygon points="{diamond_points(W / 2.0, ws_cy, dia_rx, dia_ry)}" fill="{col["slate"]}" stroke="#FFFFFF" stroke-width="2.0"/>')
        parts.append(f'<text x="{W / 2:.1f}" y="{ws_cy + 5.5:.1f}" font-family="{font}" font-size="15.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(hub_lbl)}</text>')
        parts.append(f'<text x="{(tip_w + W / 2 - dia_rx) / 2 + 12:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(left_lbl)}</text>')
        parts.append(f'<text x="{(W / 2 + dia_rx + W - tip_w) / 2 - 12:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(right_lbl)}</text>')
    elif ls == "frameless_swiss":
        # Crisp editorial opposing ink hairlines with bare typography
        parts.append(f'<line x1="12" y1="{ws_cy:.1f}" x2="{hub_x0 - 12:.1f}" y2="{ws_cy:.1f}" stroke="{col["accent"]}" stroke-width="2.0"/>')
        parts.append(f'<polygon points="0,{ws_cy:.1f} 14,{ws_cy - 5.5:.1f} 14,{ws_cy + 5.5:.1f}" fill="{col["accent"]}"/>')
        parts.append(f'<line x1="{hub_x1 + 12:.1f}" y1="{ws_cy:.1f}" x2="{W - 12:.1f}" y2="{ws_cy:.1f}" stroke="{col["risk"]}" stroke-width="2.0"/>')
        parts.append(f'<polygon points="{W:.1f},{ws_cy:.1f} {W - 14:.1f},{ws_cy - 5.5:.1f} {W - 14:.1f},{ws_cy + 5.5:.1f}" fill="{col["risk"]}"/>')
        parts.append(f'<rect x="{hub_x0:.1f}" y="{ws_y + 6:.1f}" width="{hub_w:.1f}" height="{ws_h - 12:.1f}" fill="{col["canvas_bg"]}" stroke="{col["slate"]}" stroke-width="1.5"/>')
        parts.append(f'<text x="{W / 2:.1f}" y="{ws_cy + 5.5:.1f}" font-family="{font}" font-size="15.5" font-weight="700" fill="{col["slate"]}" text-anchor="middle">{_esc(hub_lbl)}</text>')
        parts.append(f'<text x="{(hub_x0) / 2:.1f}" y="{ws_cy - 9.0:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{col["accent"]}" text-anchor="middle">{_esc(left_lbl)}</text>')
        parts.append(f'<text x="{(hub_x1 + W) / 2:.1f}" y="{ws_cy - 9.0:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{col["risk"]}" text-anchor="middle">{_esc(right_lbl)}</text>')
    else:
        parts.append(
            f'<polygon points="0,{ws_cy:.1f} {tip_w:.1f},{ws_y:.1f} {tip_w:.1f},{ws_cy - bar_half:.1f} '
            f'{hub_x0:.1f},{ws_cy - bar_half:.1f} {hub_x0:.1f},{ws_cy + bar_half:.1f} '
            f'{tip_w:.1f},{ws_cy + bar_half:.1f} {tip_w:.1f},{ws_y + ws_h:.1f}" fill="{col["accent"]}"/>'
        )
        parts.append(
            f'<polygon points="{W:.1f},{ws_cy:.1f} {W - tip_w:.1f},{ws_y:.1f} {W - tip_w:.1f},{ws_cy - bar_half:.1f} '
            f'{hub_x1:.1f},{ws_cy - bar_half:.1f} {hub_x1:.1f},{ws_cy + bar_half:.1f} '
            f'{W - tip_w:.1f},{ws_cy + bar_half:.1f} {W - tip_w:.1f},{ws_y + ws_h:.1f}" fill="{col["risk"]}"/>'
        )
        parts.append(f'<rect x="{hub_x0:.1f}" y="{ws_y + 3:.1f}" width="{hub_w:.1f}" height="{ws_h - 6:.1f}" fill="{col["slate"]}"/>')
        parts.append(f'<text x="{W / 2:.1f}" y="{ws_cy + 5.5:.1f}" font-family="{font}" font-size="16" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(hub_lbl)}</text>')
        parts.append(f'<text x="{(tip_w + hub_x0) / 2:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(left_lbl)}</text>')
        parts.append(f'<text x="{(hub_x1 + W - tip_w) / 2:.1f}" y="{ws_cy + 5.0:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(right_lbl)}</text>')

    # Convergent downward causal pointer -> Bottom target commitment box
    if has_target:
        cx_m = W / 2.0
        parts.append(f'<line x1="{cx_m:.1f}" y1="{ws_y + ws_h - 2:.1f}" x2="{cx_m:.1f}" y2="{tgt_y - 9:.1f}" stroke="{col["navy"]}" stroke-width="{"1.6" if ls == "frameless_swiss" else "2.2"}"/>')
        parts.append(f'<polygon points="{cx_m - 6.5:.1f},{tgt_y - 11:.1f} {cx_m:.1f},{tgt_y - 1:.1f} {cx_m + 6.5:.1f},{tgt_y - 11:.1f}" fill="{col["navy"]}"/>')
        parts.extend(_card_box(ls, 0.0, tgt_y, W, tgt_h, fill=col["accent_soft"] if ls == "classic_grid" else ("#FFFFFF" if ls == "soft_capsule_bento" else col["muted_bg"]), stroke=col["navy"], sw=1.5, rx=rx, top_rule_color=col["navy"], cut=13.0))
        parts.extend(_hdr_bar(ls, 0.0, tgt_y, W, 30.0, col["navy"], target.get("title") or "落地行动目标", font, 15.0, cut=13.0))
        if t_items:
            nt = min(3, len(t_items))
            tw = (W - 28.0) / nt
            for idx, ti in enumerate(t_items[:nt]):
                td = ti if isinstance(ti, dict) else {"headline": str(ti)}
                tx = 14.0 + idx * tw
                if idx > 0:
                    parts.append(f'<line x1="{tx - 6:.1f}" y1="{tgt_y + 40:.1f}" x2="{tx - 6:.1f}" y2="{tgt_y + tgt_h - 12:.1f}" stroke="{"#D8D4C9" if ls == "frameless_swiss" else col["rule"]}" stroke-width="1.0"/>')
                tb = str(td.get("badge") or "").strip()
                tcol = _tone_hex(td.get("tone"), col, "accent" if idx == 0 else ("risk" if idx == 1 else "navy"))
                hx = tx + 6.0
                if tb:
                    tbw = min(116.0, max(80.0, text_width(tb, 14.0, bold=True) + 20.0))
                    parts.extend(_pill_badge(ls, tx + 4.0, tgt_y + 41.0, tbw, 24.0, tcol, tb, "#FFFFFF", font, 14.0))
                    hx = tx + tbw + 14.0
                head_s = str(td.get("headline") or td.get("title") or "").strip()
                det_s = str(td.get("detail") or td.get("text") or "").strip()
                h_avail_t = max(80.0, tx + tw - 16.0 - hx)
                hl_t = _safe_wrap(head_s, 14.5, h_avail_t, 1, f"{where}.target[{idx}].h", bold=True)
                parts.append(f'<text x="{hx:.1f}" y="{tgt_y + 58.5:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="{tcol if not tb else col["slate"]}">{_esc(hl_t[0] if hl_t else head_s)}</text>')
                if det_s:
                    dl_t = _safe_wrap(det_s, 14.0, tw - 20.0, 2, f"{where}.target[{idx}].d")
                    dy_t = tgt_y + 85.0
                    for ln in dl_t[:1]:
                        parts.append(f'<text x="{tx + 4:.1f}" y="{dy_t:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 4. Rich 3-Column Executive Input -> Numbered-Rules Center -> Status Output Pipeline
# ---------------------------------------------------------------------------
def render_rich_ipo_pipeline(spec: dict, colors: dict | None = None, *, where: str = "input_platform_output", **_kw) -> tuple[str, float, float]:
    col = _exec_colors(colors)
    W = max(860.0, float(spec.get("canvas_width") or 1180.0))
    compact = bool(spec.get("compact"))
    rx = _rx_attr(col)
    font = col["font"]

    inp = spec.get("inputs") or {}
    plat = spec.get("platform") or {}
    out = spec.get("outputs") or {}
    arrow_labels = spec.get("arrow_labels") if isinstance(spec.get("arrow_labels"), list) else []
    cskin = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()

    arr_gap = max(50.0, max((round(text_width(str(a), 14.0, bold=True) + 22.0, 1) for a in arrow_labels if str(a).strip()), default=50.0))
    usable_w = W - 2.0 * arr_gap
    w_l = round(usable_w * 0.27, 1)
    w_c = round(usable_w * 0.44, 1)
    w_r = round(usable_w - w_l - w_c, 1)
    x_c = w_l + arr_gap
    x_r = x_c + w_c + arr_gap
    hdr_h = 36.0

    # Measure center numbered rows (all text >= 14.0px for 14% downscale headroom above 9pt floor)
    raw_mods = plat.get("modules") or plat.get("rules") or []
    c_rows = []
    for idx, m in enumerate(raw_mods, 1):
        md = m if isinstance(m, dict) else {"title": str(m)}
        badge = str(md.get("badge") or f"{idx:02d}").strip()
        title = str(md.get("title") or "").strip()
        det = str(md.get("detail") or md.get("text") or "").strip()
        dlines = _safe_wrap(det, 14.0, w_c - 42.0, 2, f"{where}.platform[{idx}]") if det else []
        rh = (38.0 + len(dlines) * 19.0 + 10.0) if dlines else 44.0
        c_rows.append((badge, title, dlines, rh))

    # Measure left items + optional timeline
    l_items = [it if isinstance(it, dict) else {"title": str(it)} for it in (inp.get("items") or [])]
    l_tl = inp.get("timeline") if isinstance(inp.get("timeline"), list) else []
    l_need = hdr_h + 14.0 + sum(64.0 if it.get("detail") else 44.0 for it in l_items) + max(0, len(l_items) - 1) * 10.0 + (28.0 + len(l_tl) * 25.0 if l_tl else 0.0) + 14.0

    # Measure right items + optional bottom boundary box
    r_items = [it if isinstance(it, dict) else {"title": str(it)} for it in (out.get("items") or [])]
    r_foot = out.get("footer_box") if isinstance(out.get("footer_box"), dict) else None
    r_need = hdr_h + 14.0 + sum(76.0 if it.get("detail") else 46.0 for it in r_items) + max(0, len(r_items) - 1) * 10.0 + (96.0 if r_foot else 0.0) + 14.0

    c_need = hdr_h + 14.0 + sum(r[3] for r in c_rows) + max(0, len(c_rows) - 1) * 9.0 + 14.0
    H = round(max(264.0 if compact else 290.0, l_need, c_need, r_need), 1)
    max_h = float(spec.get("max_height") or spec.get("_slot_height") or 0.0)
    if 0.0 < max_h < H:
        H = max(296.0, max_h)

    center_tone = _tone_hex(plat.get("tone"), col, "risk" if len(c_rows) >= 4 else "accent")
    center_bg = col["risk_soft"] if center_tone == col["risk"] else col["accent_soft"]

    ls = col["layout_style"]
    # When layout_style is non-classic and no explicit card_style was passed, apply layout_style geometry
    def _skin_rect(x: float, y: float, w: float, h: float, accent_hex: str, default_fill: str = "#FFFFFF", default_stroke: str = "") -> list[str]:
        if not cskin and ls != "classic_grid":
            if ls == "soft_capsule_bento":
                return [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{col["muted_bg"]}" stroke="none" rx="12"/>']
            if ls == "heterogeneous_topology":
                return [f'<polygon points="{chamfer_polygon_points(x, y, w, h, cut=8.0)}" fill="#FFFFFF" stroke="{default_stroke or col["rule"]}" stroke-width="1.0"/>']
            if ls == "frameless_swiss":
                return [f'<line x1="{x:.1f}" y1="{y + h:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>']
        ds = default_stroke or col["rule"]
        if cskin == "solid_outline_white":
            return [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="{col["slate"]}" stroke-width="1.6"{rx}/>']
        if cskin == "bottom_rule_white":
            return [
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="none"{rx}/>',
                f'<line x1="{x:.1f}" y1="{y + h:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="{col["slate"]}" stroke-width="2.0"/>',
            ]
        if cskin == "top_accent_white":
            return [
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="0.9"{rx}/>',
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="3.5" fill="{accent_hex}"/>',
            ]
        if cskin == "left_accent_white":
            return [
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="0.9"{rx}/>',
                f'<rect x="{x:.1f}" y="{y:.1f}" width="4.5" height="{h:.1f}" fill="{accent_hex}"/>',
            ]
        if cskin == "soft_tinted_flat":
            return [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{col["accent_soft"]}" stroke="none"{rx}/>']
        if cskin == "dark_header_body":
            return [
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="{col["slate"]}" stroke-width="1.1"{rx}/>',
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="6" fill="{col["navy"]}"/>',
            ]
        if cskin == "minimal_outline":
            return [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF" stroke="{col["rule"]}" stroke-width="0.75"{rx}/>']
        return [
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{default_fill}" stroke="{ds}" stroke-width="1.1"{rx}/>',
            f'<rect x="{x:.1f}" y="{y:.1f}" width="4" height="{h:.1f}" fill="{accent_hex}"/>',
        ]

    col_bg = "#FFFFFF" if cskin in {"solid_outline_white", "bottom_rule_white", "minimal_outline"} else ("#FFFFFF" if ls == "soft_capsule_bento" else col["muted_bg"])
    col_sw = "1.6" if cskin == "solid_outline_white" else ("0.75" if cskin == "minimal_outline" else "1.2")
    col_stroke = col["slate"] if cskin == "solid_outline_white" else ("none" if cskin == "soft_tinted_flat" else col["rule"])
    parts = [_svg_open(W, H)]

    # --- Left Column ---
    if not cskin and ls != "classic_grid":
        parts.extend(_card_box(ls, 0.0, 0.0, w_l, H, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["navy"], cut=13.0))
        parts.extend(_hdr_bar(ls, 0.0, 0.0, w_l, hdr_h, col["navy"], inp.get("title") or "① 输入", font, 15.0, cut=13.0))
    else:
        parts.append(f'<rect x="0" y="0" width="{w_l:.1f}" height="{H:.1f}" fill="{col_bg}" stroke="{col_stroke}" stroke-width="{col_sw}"{rx}/>')
        parts.append(f'<rect x="0" y="0" width="{w_l:.1f}" height="{hdr_h:.1f}" fill="{col["navy"]}"/>')
        parts.append(f'<text x="14" y="{hdr_h * 0.65:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(inp.get("title") or "① 输入")}</text>')
    ly = hdr_h + 12.0
    for idx, it in enumerate(l_items):
        it_tone = _tone_hex(it.get("tone"), col, "slate")
        ih = 58.0 if it.get("detail") else 40.0
        parts.extend(_skin_rect(12.0, ly, w_l - 24.0, ih, it_tone, "#FFFFFF", it_tone if it.get("tone") else col["rule"]))
        parts.append(f'<text x="24" y="{ly + 24:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{col["slate"]}">{_esc(it.get("title") or "")}</text>')
        if it.get("detail"):
            parts.append(f'<text x="24" y="{ly + 46:.1f}" font-family="{font}" font-size="14" fill="{col["muted"]}">{_esc(it.get("detail"))}</text>')
        ly += ih + 10.0
    if l_tl:
        ly += 4.0
        tl_title = str(inp.get("timeline_title") or "阶段节点").strip()
        parts.append(f'<text x="14" y="{ly + 14:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{col["navy"]}">{_esc(tl_title)}</text>')
        ly += 28.0
        parts.append(f'<line x1="22" y1="{ly:.1f}" x2="22" y2="{ly + (len(l_tl) - 1) * 24:.1f}" stroke="{col["rule"]}" stroke-width="1.5"/>')
        for idx, tnode in enumerate(l_tl[:4]):
            tnd = tnode if isinstance(tnode, dict) else {"label": str(tnode)}
            tc = _tone_hex(tnd.get("tone"), col, "slate")
            ny = ly + idx * 24.0
            parts.append(f'<circle cx="22" cy="{ny:.1f}" r="4.2" fill="{tc}"/>')
            parts.append(f'<text x="34" y="{ny + 5.0:.1f}" font-family="{font}" font-size="14" font-weight="{"700" if tnd.get("tone") else "400"}" fill="{tc if tnd.get("tone") else col["ink"]}">{_esc(tnd.get("label") or "")}</text>')

    # --- Center Focal Column ---
    if not cskin and ls != "classic_grid":
        parts.extend(_card_box(ls, x_c, 0.0, w_c, H, fill="#FFFFFF", stroke=center_tone, sw=1.6, rx=rx, top_rule_color=center_tone, cut=13.0))
        parts.extend(_hdr_bar(ls, x_c, 0.0, w_c, hdr_h, center_tone, plat.get("title") or "② 核心核查机制", font, 15.0, cut=13.0))
    else:
        parts.append(f'<rect x="{x_c:.1f}" y="0" width="{w_c:.1f}" height="{H:.1f}" fill="#FFFFFF" stroke="{center_tone}" stroke-width="1.6"{rx}/>')
        parts.append(f'<rect x="{x_c:.1f}" y="0" width="{w_c:.1f}" height="{hdr_h:.1f}" fill="{center_tone}"/>')
        parts.append(f'<text x="{x_c + 14:.1f}" y="{hdr_h * 0.65:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(plat.get("title") or "② 核心核查机制")}</text>')
    if c_rows:
        tot_r = sum(r[3] for r in c_rows)
        avail_c = H - hdr_h - 24.0 - max(0, len(c_rows) - 1) * 8.0
        scale_r = min(1.15, avail_c / max(1.0, tot_r))
        cy = hdr_h + 12.0
        for badge, title, dlines, rh in c_rows:
            eh = max(40.0, rh * scale_r)
            if not cskin and ls == "soft_capsule_bento":
                parts.append(f'<rect x="{x_c + 12:.1f}" y="{cy:.1f}" width="{w_c - 24:.1f}" height="{eh:.1f}" fill="{center_bg}" stroke="none" rx="12"/>')
            elif not cskin and ls == "heterogeneous_topology":
                parts.append(f'<polygon points="{chamfer_polygon_points(x_c + 12.0, cy, w_c - 24.0, eh, cut=7.0)}" fill="{center_bg}" stroke="{col["rule"]}" stroke-width="0.9"/>')
            elif not cskin and ls == "frameless_swiss":
                parts.append(f'<line x1="{x_c + 8:.1f}" y1="{cy + eh:.1f}" x2="{x_c + w_c - 8:.1f}" y2="{cy + eh:.1f}" stroke="#D8D4C9" stroke-width="0.75"/>')
            else:
                parts.append(f'<rect x="{x_c + 12:.1f}" y="{cy:.1f}" width="{w_c - 24:.1f}" height="{eh:.1f}" fill="{center_bg}" stroke="{col["rule"]}" stroke-width="0.9"{rx}/>')
            bw = max(34.0, text_width(badge, 14.0, bold=True) + 16.0)
            parts.extend(_pill_badge(ls if not cskin else "classic_grid", x_c + 20.0, cy + 9.0, bw, 23.0, center_tone, badge, "#FFFFFF", font, 14.0))
            parts.append(f'<text x="{x_c + 28 + bw:.1f}" y="{cy + 26:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="{col["slate"]}">{_esc(title)}</text>')
            dy = cy + 50.0
            for ln in dlines:
                if dy < cy + eh - 4.0:
                    parts.append(f'<text x="{x_c + 20:.1f}" y="{dy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                    dy += 19.0
            cy += eh + 8.0

    # --- Right Column ---
    if not cskin and ls != "classic_grid":
        parts.extend(_card_box(ls, x_r, 0.0, w_r, H, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["navy"], cut=13.0))
        parts.extend(_hdr_bar(ls, x_r, 0.0, w_r, hdr_h, col["navy"], out.get("title") or "③ 产出实样", font, 15.0, cut=13.0))
    else:
        parts.append(f'<rect x="{x_r:.1f}" y="0" width="{w_r:.1f}" height="{H:.1f}" fill="{col_bg}" stroke="{col_stroke}" stroke-width="{col_sw}"{rx}/>')
        parts.append(f'<rect x="{x_r:.1f}" y="0" width="{w_r:.1f}" height="{hdr_h:.1f}" fill="{col["navy"]}"/>')
        parts.append(f'<text x="{x_r + 14:.1f}" y="{hdr_h * 0.65:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(out.get("title") or "③ 产出实样")}</text>')
    ry = hdr_h + 12.0
    for idx, it in enumerate(r_items):
        it_tone = _tone_hex(it.get("tone"), col, "slate")
        badge = str(it.get("badge") or "").strip()
        dlines = _safe_wrap(it.get("detail") or it.get("text") or "", 14.0, w_r - 40.0, 2, f"{where}.out[{idx}]")
        ih = (40.0 + len(dlines) * 19.0 + 10.0) if dlines else 44.0
        parts.extend(_skin_rect(x_r + 12.0, ry, w_r - 24.0, ih, it_tone, "#FFFFFF", it_tone if it.get("tone") else col["rule"]))
        tx = x_r + 22.0
        if badge:
            bw = max(52.0, text_width(badge, 14.0, bold=True) + 16.0)
            bfill = it_tone if it.get("tone") else "#E2E8F0"
            bfg = "#FFFFFF" if it.get("tone") else col["slate"]
            parts.append(f'<rect x="{x_r + 20:.1f}" y="{ry + 9:.1f}" width="{bw:.1f}" height="23" fill="{bfill}"/>')
            parts.append(f'<text x="{x_r + 20 + bw / 2:.1f}" y="{ry + 25.5:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{bfg}" text-anchor="middle">{_esc(badge)}</text>')
            tx = x_r + 28.0 + bw
        parts.append(f'<text x="{tx:.1f}" y="{ry + 26:.1f}" font-family="{font}" font-size="14.2" font-weight="700" fill="{it_tone if it.get("tone") else col["slate"]}">{_esc(it.get("title") or "")}</text>')
        dy = ry + 50.0
        for ln in dlines:
            if dy < ry + ih - 3.0:
                parts.append(f'<text x="{x_r + 20:.1f}" y="{dy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                dy += 19.0
        ry += ih + 9.0
    if r_foot:
        fh = max(74.0, H - ry - 12.0)
        parts.append(f'<rect x="{x_r + 12:.1f}" y="{ry:.1f}" width="{w_r - 24:.1f}" height="{fh:.1f}" fill="#FFFFFF" stroke="{col["navy"]}" stroke-width="1.2"{rx}/>')
        parts.append(f'<rect x="{x_r + 12:.1f}" y="{ry:.1f}" width="{w_r - 24:.1f}" height="28" fill="{col["navy"]}"/>')
        parts.append(f'<text x="{x_r + 22:.1f}" y="{ry + 19:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(r_foot.get("title") or "把关边界")}</text>')
        flines = _safe_wrap(r_foot.get("detail") or r_foot.get("text") or "", 14.0, w_r - 44.0, 3, f"{where}.out.footer")
        fy = ry + 48.0
        for ln in flines:
            if fy < ry + fh - 3.0:
                parts.append(f'<text x="{x_r + 22:.1f}" y="{fy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                fy += 19.0

    # --- Labeled Transition Arrows (1->2 and 2->3) ---
    my = H / 2.0
    for idx_a, (x0_a, x1_a) in enumerate([(w_l, x_c), (x_c + w_c, x_r)]):
        al = str(arrow_labels[idx_a]).strip() if idx_a < len(arrow_labels) else ""
        parts.extend(_arrow_vec(ls if not cskin else "classic_grid", x0_a + 6.0, my, x1_a - 4.0, my, col["accent"], label=al, font=font))

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 5. Executive 4-Corner Card Cycle Flywheel (v10.3 S11 Craft)
# ---------------------------------------------------------------------------
def render_cycle_executive_quad(spec: dict, colors: dict | None = None, *, where: str = "cycle_loop", **_kw) -> tuple[str, float, float]:
    center = spec.get("center") or {}
    stages = spec.get("stages") or []
    if len(stages) != 4:
        raise TemplateInputError(f"{where}: executive_cards variant requires exactly 4 stages")

    col = _exec_colors(colors)
    W = max(860.0, float(spec.get("canvas_width") or 1180.0))
    compact = bool(spec.get("compact")) or (0.0 < float(spec.get("max_height") or spec.get("_slot_height") or 0.0) <= 300.0)
    rx = _rx_attr(col)
    font = col["font"]

    card_w = round(W * 0.355, 1)
    card_h = 104.0 if compact else 128.0
    row_gap = 14.0 if compact else 24.0
    H = round(card_h * 2.0 + row_gap + 6.0, 1)
    cx, cy = W / 2.0, H / 2.0 - 1.0
    hub_r = 56.0 if compact else 68.0
    orbit_r = 82.0 if compact else 98.0

    # Order 4 corners clockwise: 0=TL, 1=TR, 2=BR, 3=BL
    coords = [
        (0.0, 0.0, True),
        (W - card_w, 0.0, False),
        (W - card_w, card_h + row_gap, False),
        (0.0, card_h + row_gap, True),
    ]

    ls = col["layout_style"]
    parts = [_svg_open(W, H)]
    # Outer orbit ring (elliptical halo in heterogeneous_topology, soft tinted halo in bento, fine Swiss circle)
    if ls == "heterogeneous_topology":
        parts.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{orbit_r + 14:.1f}" ry="{orbit_r - 4:.1f}" fill="none" stroke="{col["rule"]}" stroke-width="1.4" stroke-dasharray="5,4"/>')
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{hub_r + 10:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="1.4" stroke-dasharray="3,3"/>')
    elif ls == "soft_capsule_bento":
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{orbit_r:.1f}" fill="{col["accent_soft"]}" stroke="none"/>')
    else:
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{orbit_r:.1f}" fill="none" stroke="{"#C9C4B8" if ls == "frameless_swiss" else col["rule"]}" stroke-width="{"1.0" if ls == "frameless_swiss" else "1.4"}" stroke-dasharray="4,4"/>')

    # 4 smooth clockwise blue arc segments around orbit_r
    arc_angles = [(-112, -68), (-22, 22), (68, 112), (158, 202)]
    for a0_d, a1_d in arc_angles:
        a0, a1 = math.radians(a0_d), math.radians(a1_d)
        x0, y0 = cx + orbit_r * math.cos(a0), cy + orbit_r * math.sin(a0)
        x1, y1 = cx + orbit_r * math.cos(a1), cy + orbit_r * math.sin(a1)
        parts.append(f'<path d="M {x0:.1f} {y0:.1f} A {orbit_r:.1f} {orbit_r:.1f} 0 0 1 {x1:.1f} {y1:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="{"1.6" if ls == "frameless_swiss" else "2.4"}"/>')
        tx, ty = -math.sin(a1), math.cos(a1)
        nx, ny = math.cos(a1), math.sin(a1)
        p_tip = (x1 + tx * 4.0, y1 + ty * 4.0)
        p_l = (x1 - tx * 6.5 + nx * 4.5, y1 - ty * 6.5 + ny * 4.5)
        p_r = (x1 - tx * 6.5 - nx * 4.5, y1 - ty * 6.5 - ny * 4.5)
        parts.append(f'<polygon points="{p_tip[0]:.1f},{p_tip[1]:.1f} {p_l[0]:.1f},{p_l[1]:.1f} {p_r[0]:.1f},{p_r[1]:.1f}" fill="{col["accent"]}"/>')

    # Center hub (octagon in heterogeneous, archival outlined circle in swiss, solid slate in classic/bento)
    if ls == "heterogeneous_topology":
        parts.append(f'<polygon points="{hex_badge_points(cx, cy, hub_r + 2.0)}" fill="{col["slate"]}"/>')
    elif ls == "frameless_swiss":
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{hub_r:.1f}" fill="{col["canvas_bg"]}" stroke="{col["slate"]}" stroke-width="1.8"/>')
    else:
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{hub_r:.1f}" fill="{col["slate"]}"/>')
    ht_lines = _safe_wrap(center.get("title") or "", 15.5, hub_r * 1.75, 2, f"{where}.center.title", bold=True)
    hs_lines = _safe_wrap(center.get("subtitle") or "", 14.0, hub_r * 1.75, 2, f"{where}.center.subtitle") if center.get("subtitle") else []
    h_fg = col["slate"] if ls == "frameless_swiss" else "#FFFFFF"
    h_sub = col["muted"] if ls == "frameless_swiss" else "#CBD5E1"
    all_h = [(ln, 15.5, True, h_fg) for ln in ht_lines] + [(ln, 14.0, False, h_sub) for ln in hs_lines]
    hy = cy - (len(all_h) - 1) * 10.5 + 5.0
    for ln, fs_i, b_i, fill_i in all_h:
        parts.append(f'<text x="{cx:.1f}" y="{hy:.1f}" font-family="{font}" font-size="{fs_i}" font-weight="{"700" if b_i else "400"}" fill="{fill_i}" text-anchor="middle">{_esc(ln)}</text>')
        hy += 21.0

    # 4 corner executive cards + short radial spokes
    hdr_h = 34.0
    for idx, st in enumerate(stages):
        x, y, is_left = coords[idx]
        badge = str(st.get("badge") or f"{idx + 1:02d}").strip()
        title = str(st.get("title") or "").strip()
        tag = str(st.get("tag") or "").strip()
        detail = str(st.get("detail") or st.get("text") or "").strip()
        b_accent = _tone_hex(st.get("tone"), col, "risk")

        sx1 = x + card_w if is_left else x
        sy1 = y + card_h * 0.52
        ang = math.atan2(sy1 - cy, sx1 - cx)
        sx2 = cx + (orbit_r + 6.0) * math.cos(ang)
        sy2 = cy + (orbit_r + 6.0) * math.sin(ang)
        if ls == "heterogeneous_topology":
            mx_s, my_s = (sx1 + sx2) / 2.0, (sy1 + sy2) / 2.0 - (14.0 if y < cy else -14.0)
            parts.append(f'<path d="M {sx1:.1f} {sy1:.1f} Q {mx_s:.1f} {my_s:.1f}, {sx2:.1f} {sy2:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="1.5" stroke-dasharray="4,3"/>')
        else:
            parts.append(f'<line x1="{sx1:.1f}" y1="{sy1:.1f}" x2="{sx2:.1f}" y2="{sy2:.1f}" stroke="{col["line"]}" stroke-width="1.2" stroke-dasharray="4,3"/>')

        parts.extend(_card_box(ls, x, y, card_w, card_h, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=b_accent, cut=12.0))
        tw = min(124.0, max(78.0, text_width(tag, 14.0, bold=True) + 20.0)) if tag else 0.0
        t_avail_c = card_w - 60.0 - (tw + 14.0 if tag else 0.0)
        t_fs_c = 15.0 if text_width(title, 15.0, bold=True) <= t_avail_c else 14.0
        t_ln_c = _safe_wrap(title, t_fs_c, t_avail_c, 1, f"{where}.stages[{idx}].t", bold=True)

        if ls == "soft_capsule_bento":
            parts.extend(_pill_badge(ls, x + 12.0, y + 10.0, 40.0, 26.0, b_accent, badge, "#FFFFFF", font, 14.0))
            parts.append(f'<text x="{x + 60:.1f}" y="{y + 28:.1f}" font-family="{font}" font-size="{t_fs_c:.1f}" font-weight="700" fill="{col["slate"]}">{_esc(t_ln_c[0] if t_ln_c else title)}</text>')
            if tag:
                parts.extend(_pill_badge(ls, x + card_w - tw - 10.0, y + 10.0, tw, 24.0, col["accent_soft"], tag, b_accent, font, 14.0))
        elif ls == "frameless_swiss":
            parts.append(f'<text x="{x + 4:.1f}" y="{y + 28:.1f}" font-family="{font}" font-size="22" font-weight="700" fill="{b_accent}">{_esc(badge)}</text>')
            parts.append(f'<text x="{x + 44:.1f}" y="{y + 27:.1f}" font-family="{font}" font-size="{t_fs_c:.1f}" font-weight="700" fill="{col["slate"]}">{_esc(t_ln_c[0] if t_ln_c else title)}</text>')
            if tag:
                parts.append(f'<text x="{x + card_w - 4:.1f}" y="{y + 26:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{b_accent}" text-anchor="end">{_esc(tag)}</text>')
        elif ls == "heterogeneous_topology":
            parts.append(f'<polygon points="{top_chamfer_points(x, y, card_w, hdr_h, cut=12.0)}" fill="{col["slate"]}"/>')
            parts.append(f'<polygon points="{top_chamfer_points(x, y, 42.0, hdr_h, cut=12.0)}" fill="{b_accent}"/>')
            parts.append(f'<text x="{x + 22:.1f}" y="{y + 22.5:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(badge)}</text>')
            parts.append(f'<text x="{x + 50:.1f}" y="{y + 22.5:.1f}" font-family="{font}" font-size="{t_fs_c:.1f}" font-weight="700" fill="#FFFFFF">{_esc(t_ln_c[0] if t_ln_c else title)}</text>')
            if tag:
                parts.extend(_pill_badge(ls, x + card_w - tw - 10.0, y + 5.0, tw, 24.0, "#FFFFFF", tag, b_accent, font, 14.0))
        else:
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{card_w:.1f}" height="{hdr_h:.1f}" fill="{col["slate"]}"/>')
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="38" height="{hdr_h:.1f}" fill="{b_accent}"/>')
            parts.append(f'<text x="{x + 19:.1f}" y="{y + 22.5:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(badge)}</text>')
            parts.append(f'<text x="{x + 48:.1f}" y="{y + 22.5:.1f}" font-family="{font}" font-size="{t_fs_c:.1f}" font-weight="700" fill="#FFFFFF">{_esc(t_ln_c[0] if t_ln_c else title)}</text>')
            if tag:
                parts.append(f'<rect x="{x + card_w - tw - 8:.1f}" y="{y + 5:.1f}" width="{tw:.1f}" height="24" fill="#FFFFFF"/>')
                parts.append(f'<text x="{x + card_w - tw / 2 - 8:.1f}" y="{y + 22:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="{b_accent}" text-anchor="middle">{_esc(tag)}</text>')

        dlines = _safe_wrap(detail, 14.0, card_w - 28.0, 2 if compact else 3, f"{where}.stages[{idx}].detail")
        dy = y + hdr_h + (25.0 if compact else 27.0)
        dx_c = x + (4.0 if ls == "frameless_swiss" else 14.0)
        for ln in dlines:
            if dy < y + card_h - 4.0:
                parts.append(f'<text x="{dx_c:.1f}" y="{dy:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                dy += 20.5

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 6. Chat Dialogue + Numbered ①..④ Dashed Connector Mapping Panel (v10.3 S04 Craft)
# ---------------------------------------------------------------------------
def render_chat_with_mapping(spec: dict, colors: dict | None = None, *, where: str = "chat_dialogue", **_kw) -> tuple[str, float, float]:
    col = _exec_colors(colors)
    W = max(900.0, float(spec.get("canvas_width") or spec.get("_slot_width") or 980.0))
    rx = _rx_attr(col)
    font = col["font"]

    turns = spec.get("turns") or []
    mp = spec.get("mapping_panel") or {}
    m_items = mp.get("items") or []
    if not turns or not m_items:
        raise TemplateInputError(f"{where}: mapping_panel requires non-empty turns and mapping_panel.items")

    gap_mid = 54.0
    left_w = round((W - gap_mid) * 0.60, 1)
    right_x = left_w + gap_mid
    right_w = W - right_x
    hdr_h = 36.0
    n_rows = max(len(turns), len(m_items))
    row_h = 92.0 if n_rows <= 4 else 78.0
    H = round(hdr_h + 14.0 + n_rows * row_h + max(0, n_rows - 1) * 10.0 + 14.0, 1)
    max_h = float(spec.get("max_height") or spec.get("_slot_height") or 0.0)
    if 0.0 < max_h < H:
        H = max(340.0, max_h)
        row_h = (H - hdr_h - 28.0 - max(0, n_rows - 1) * 10.0) / n_rows

    ls = col["layout_style"]
    parts = [_svg_open(W, H)]
    # Left chat window container
    parts.extend(_card_box(ls, 0.0, 0.0, left_w, H, fill="#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["slate"], cut=13.0))
    win_title = str(spec.get("title") or spec.get("heading") or "对话窗口").strip()
    if ls == "frameless_swiss":
        parts.append(f'<line x1="0" y1="{hdr_h:.1f}" x2="{left_w:.1f}" y2="{hdr_h:.1f}" stroke="#D8D4C9" stroke-width="0.9"/>')
        parts.append(f'<text x="4" y="{hdr_h * 0.66:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{col["slate"]}">{_esc(win_title)}</text>')
    elif ls == "soft_capsule_bento":
        parts.append(f'<text x="18" y="{hdr_h * 0.68:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{col["slate"]}">{_esc(win_title)}</text>')
    elif ls == "heterogeneous_topology":
        parts.append(f'<polygon points="{top_chamfer_points(0.0, 0.0, left_w, hdr_h, cut=13.0)}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="1.0"/>')
        parts.append(f'<text x="18" y="{hdr_h * 0.66:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{col["slate"]}">{_esc(win_title)}</text>')
    else:
        parts.append(f'<rect x="0" y="0" width="{left_w:.1f}" height="{hdr_h:.1f}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="1.0"/>')
        parts.append(f'<text x="14" y="{hdr_h * 0.66:.1f}" font-family="{font}" font-size="15" font-weight="700" fill="{col["slate"]}">{_esc(win_title)}</text>')
    wbadge = str(spec.get("window_badge") or "").strip()
    if wbadge:
        bx = 24.0 + text_width(win_title, 15.0, bold=True)
        bw = min(200.0, text_width(wbadge, 14.0, bold=True) + 22.0)
        parts.extend(_pill_badge(ls, bx, 6.0, bw, 24.0, col["accent_soft"], wbadge, col["accent"], font, 14.0))

    # Right mapping container
    parts.extend(_card_box(ls, right_x, 0.0, right_w, H, fill=col["muted_bg"] if ls == "classic_grid" else "#FFFFFF", stroke=col["rule"], sw=1.2, rx=rx, top_rule_color=col["accent"], cut=13.0))
    parts.extend(_hdr_bar(ls, right_x, 0.0, right_w, hdr_h, col["slate"], mp.get("title") or "场景与依托能力映射", font, 15.0, cut=13.0))

    ai_glyph = str(spec.get("ai_label") or "AI").strip()[:2]
    circled = ["①", "②", "③", "④", "⑤", "⑥"]
    for idx in range(n_rows):
        ry = hdr_h + 12.0 + idx * (row_h + 10.0)
        mid_y = ry + row_h / 2.0
        t_item = turns[idx] if idx < len(turns) else {}
        m_item = m_items[idx] if idx < len(m_items) else {}
        is_alert = str(t_item.get("tone") or m_item.get("tone") or "").strip().lower() in {"risk", "danger", "alert"}
        row_accent = col["risk"] if is_alert else col["accent"]

        # Left side: either proactive alert box OR user-prompt + AI-reply pair (all text >= 14.0px)
        if is_alert and not t_item.get("user"):
            parts.append(f'<rect x="14" y="{ry + 4:.1f}" width="{left_w - 28:.1f}" height="{row_h - 8:.1f}" fill="{col["risk_soft"]}" stroke="{col["risk"]}" stroke-width="1.3"{rx}/>')
            ab = str(t_item.get("alert_badge") or "主动提醒").strip()
            abw = max(88.0, text_width(ab, 14.0, bold=True) + 20.0)
            parts.append(f'<rect x="24" y="{ry + 13:.1f}" width="{abw:.1f}" height="24" fill="{col["risk"]}"/>')
            parts.append(f'<text x="{24 + abw / 2:.1f}" y="{ry + 30:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(ab)}</text>')
            parts.append(f'<text x="{34 + abw:.1f}" y="{ry + 30.5:.1f}" font-family="{font}" font-size="14.5" font-weight="700" fill="{col["risk"]}">{_esc(t_item.get("title") or "")}</text>')
            al_lns = _safe_wrap(t_item.get("ai") or t_item.get("text") or "", 14.0, left_w - 56.0, 2, f"{where}.turns[{idx}].alert")
            aly = ry + 56.0
            for ln in al_lns:
                if aly < ry + row_h - 5.0:
                    parts.append(f'<text x="24" y="{aly:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                    aly += 19.0
        else:
            u_txt = str(t_item.get("user") or "").strip()
            a_txt = str(t_item.get("ai") or "").strip()
            if u_txt:
                u_lns = _safe_wrap(u_txt, 14.0, left_w - 134.0, 1, f"{where}.turns[{idx}].user")
                u_show = u_lns[0] if u_lns else u_txt
                uw = min(left_w - 108.0, max(168.0, text_width(u_show, 14.0) + 28.0))
                ux = left_w - 48.0 - uw
                parts.append(f'<rect x="{ux:.1f}" y="{ry:.1f}" width="{uw:.1f}" height="29" fill="{col["accent_soft"]}" stroke="{col["accent"]}" stroke-width="0.9"{rx}/>')
                parts.append(f'<text x="{ux + 12:.1f}" y="{ry + 19.5:.1f}" font-family="{font}" font-size="14" fill="{col["navy"]}">{_esc(u_show)}</text>')
            # Circled index pill on far right inside chat window
            parts.append(f'<circle cx="{left_w - 22:.1f}" cy="{ry + 14.5:.1f}" r="12" fill="{row_accent}"/>')
            parts.append(f'<text x="{left_w - 22:.1f}" y="{ry + 19.5:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="#FFFFFF" text-anchor="middle">{idx + 1}</text>')
            # AI reply box
            ay = ry + 34.0
            ah = max(48.0, row_h - 35.0)
            parts.append(f'<circle cx="24" cy="{ay + 17:.1f}" r="13.5" fill="{col["risk"] if is_alert else col["navy"]}"/>')
            parts.append(f'<text x="24" y="{ay + 22:.1f}" font-family="{font}" font-size="14" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(ai_glyph)}</text>')
            parts.append(f'<rect x="44" y="{ay:.1f}" width="{left_w - 60:.1f}" height="{ah:.1f}" fill="{col["muted_bg"]}" stroke="{col["rule"]}" stroke-width="1.0"{rx}/>')
            alines = _safe_wrap(a_txt, 14.0, left_w - 86.0, 2, f"{where}.turns[{idx}].ai")
            ty = ay + 22.0
            for ln in alines:
                if ty < ay + ah - 3.0:
                    parts.append(f'<text x="54" y="{ty:.1f}" font-family="{font}" font-size="14" fill="{col["ink"]}">{_esc(ln)}</text>')
                    ty += 19.5

        # Style-morphed connector arrow from Left Chat Row -> Right Mapping Card!
        parts.extend(_arrow_vec(ls, left_w + 4.0, mid_y, right_x - 3.0, mid_y, row_accent, dashed=(ls != "heterogeneous_topology"), curve_dy=(10.0 if idx % 2 == 0 else -10.0)))

        # Right mapping card
        if m_item:
            parts.extend(_card_box(ls, right_x + 12.0, ry, right_w - 24.0, row_h, fill="#FFFFFF" if ls != "soft_capsule_bento" else col["muted_bg"], stroke=col["risk"] if is_alert else col["rule"], sw=1.2, rx=rx, rail_color=row_accent if is_alert else col["slate"], top_rule_color=row_accent if is_alert else col["slate"], cut=9.0))
            mbadge = str(m_item.get("badge") or (circled[idx] if idx < len(circled) else f"{idx + 1}")).strip()
            mtitle = str(m_item.get("title") or "").strip()
            mtag = str(m_item.get("tag") or "").strip()
            mdet = str(m_item.get("detail") or m_item.get("text") or "").strip()
            tw = min(146.0, max(82.0, text_width(mtag, 14.0, bold=True) + 20.0)) if mtag else 0.0
            mt_avail = right_w - 48.0 - (tw + 12.0 if mtag else 0.0)
            mt_str = f"{mbadge} {mtitle}"
            mt_fs = 14.5 if text_width(mt_str, 14.5, bold=True) <= mt_avail else 14.0
            mt_lns = _safe_wrap(mt_str, mt_fs, mt_avail, 1, f"{where}.mapping[{idx}].t", bold=True)
            tx_m = right_x + (16.0 if ls == "frameless_swiss" else 26.0)
            parts.append(f'<text x="{tx_m:.1f}" y="{ry + 28:.1f}" font-family="{font}" font-size="{mt_fs:.1f}" font-weight="700" fill="{col["risk"] if is_alert else col["slate"]}">{_esc(mt_lns[0] if mt_lns else mt_str)}</text>')
            if mtag:
                parts.extend(_pill_badge(ls, right_x + right_w - 20.0 - tw, ry + 10.0, tw, 24.0, col["risk_soft"] if is_alert else col["accent_soft"], mtag, row_accent, font, 14.0))
            dlines = _safe_wrap(mdet, 14.0, right_w - 50.0, 2, f"{where}.mapping[{idx}]")
            dy = ry + 56.0
            for ln in dlines:
                if dy < ry + row_h - 4.0:
                    parts.append(f'<text x="{tx_m:.1f}" y="{dy:.1f}" font-family="{font}" font-size="14" fill="{col["muted"]}">{_esc(ln)}</text>')
                    dy += 19.5

    parts.append("</svg>")
    return "\n".join(parts), W, H


EXECUTIVE_DIAGRAM_GENERATORS = {
    "anchor_feature_grid": render_anchor_feature_grid,
    "equation_synthesis": render_equation_synthesis,
    "bipolar_watershed": render_bipolar_watershed,
}
