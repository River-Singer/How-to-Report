"""Stage 4 VSC Semantic Diagram Blocks compiled to native htr-svg-editable-0.2 (v0.36.0).

Three high-ROI consulting & governance diagrams addressing chronic template misuse:
  1. business_capability_map_svg - 无屋顶业务能力地图 (2-5 domains x 1-6 nested capabilities + optional shared enablers; eliminates fake-roof house_pillars)
  2. state_transition_svg        - 有限状态转换图 (3-8 states with initial/normal/risk/terminal grammar + labeled trigger/guard forward, rollback & self-loop edges)
  3. small_multiples_svg         - 小倍图同尺度多面板对比 (2-6 uniform-scale panels with shared Y-axis, baseline, bar/line/diverging micro-charts & IBCS scenario/polarity)
"""
from __future__ import annotations

import math
from typing import NamedTuple
from xml.sax.saxutils import escape as _xml_escape

from presentation_route_ir import orthogonal_segment_intersects_box
from presentation_ui_diagrams import FONT, _fit_bands, _tint, joint_height, text_width
from presentation_ui_v037_blocks import _cell_label, _panel_measure
from report_ppt import TemplateInputError


def _esc(text) -> str:
    return _xml_escape(str(text or ""))


def _pal(colors) -> dict:
    c = colors if isinstance(colors, dict) else {}
    dark = c.get("dark", "#333F48")
    accent = c.get("accent", "#0077C8")
    risk = c.get("risk", "#CB333B")
    return {
        "dark": dark,
        "header": "#24303B",
        "ink": "#111827",
        "muted": c.get("muted", "#5A6672"),
        "light_muted": "#8A97A4",
        "border": c.get("border", "#D4DEE7"),
        "surface": c.get("surface", "#F6F8FA"),
        "white": c.get("white", "#FFFFFF"),
        "accent": accent,
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "accent_mid": _tint(accent, 0.52),
        "risk": risk,
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "risk_mid": _tint(risk, 0.55),
        "success": "#1F7A4C",
        "success_soft": "#EAF6EF",
        "success_mid": "#9CD3B5",
        "font": FONT,
    }


def _tone_triplet(tone: str, p: dict) -> tuple[str, str, str]:
    t = str(tone or "neutral").strip().lower()
    if t in {"focus", "recommend", "accent", "blue"}:
        return p["accent"], p["accent_soft"], p["accent_mid"]
    if t in {"risk", "warn", "danger", "red"}:
        return p["risk"], p["risk_soft"], p["risk_mid"]
    if t in {"success", "ok", "green"}:
        return p["success"], p["success_soft"], p["success_mid"]
    if t in {"muted", "inactive"}:
        return p["light_muted"], p["surface"], p["border"]
    return p["dark"], p["surface"], p["border"]


def _arrow_poly(x: float, y: float, direction: str, color: str, size: float = 6.8) -> str:
    L = size * 1.25
    W = size * 0.58
    if direction == "right":
        pts = f"{x:.1f},{y:.1f} {x - L:.1f},{y - W:.1f} {x - L:.1f},{y + W:.1f}"
    elif direction == "left":
        pts = f"{x:.1f},{y:.1f} {x + L:.1f},{y - W:.1f} {x + L:.1f},{y + W:.1f}"
    elif direction == "down":
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y - L:.1f} {x + W:.1f},{y - L:.1f}"
    else:
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y + L:.1f} {x + W:.1f},{y + L:.1f}"
    return f'<polygon points="{pts}" fill="{color}"/>'


def _icon_tag(name: str, cx: float, cy: float, size: float, color: str) -> str:
    if not name:
        return ""
    return f'<icon name="{_esc(name)}" cx="{cx:.1f}" cy="{cy:.1f}" size="{size:.1f}" color="{_esc(color)}"/>'


# ============================================================================
# 1. ui.business_capability_map (无屋顶业务能力地图)
# ============================================================================

def _named_items(values, where):
    result = []
    for i, item in enumerate(values):
        entry = {"name": item} if isinstance(item, str) else item
        if not isinstance(entry, dict) or not str(entry.get("name") or "").strip():
            raise TemplateInputError(f"{where}[{i}] requires nonempty 'name'")
        result.append(entry)
    return result


def _sub_grid(count, inner_w):
    columns = 2 if count >= 5 and inner_w >= 290.0 else 1
    return columns, math.ceil(count / columns)


def _capability_heights(groups, mode, width, pad, gap, shared, target, where):
    """Reserve all child rows and the shared strip before releasing padding."""
    # Single-line name plus optional status, then detail. The badge is
    # 22px tall. Its bottom must clear the first detail glyph by 9px.
    min_name = math.ceil(1.4 * 14)
    detail_min = 5 + 22 + 9 + math.ceil(1.4 * 12.8)
    header_min = math.ceil(1.4 * 14.5) + 10
    count = len(groups)
    floors = []
    for caps in groups:
        has_detail = any(c.get("detail") is not None and str(c["detail"]).strip() for c in caps)
        need = detail_min if has_detail else max(min_name + 12, 22 + 10)
        if mode == "columns":
            inner_w = (width - 2 * pad - gap * (count - 1)) / count - 20
            _, rows = _sub_grid(len(caps), inner_w)
            floors.append(20 + rows * need + 8 * (rows - 1))
        else:
            floors.append(16 + need)
    header, content, shared_gap, strip = _fit_bands([
        (int(mode == "columns"), 40, header_min),
        (1, 180 if mode == "columns" else 220,
         max(floors) if mode == "columns" else count * max(floors) + (count - 1) * gap),
        (int(shared), 14, 8),
        (int(shared), 68, 20 + math.ceil(1.4 * 13.5) + 6),
    ], target - 2 * pad, where)
    return header, content + (header if mode == "columns" else 0), shared_gap if shared else 0, strip if shared else 0


def _capability_text(els, cap, rect, p, cfg, is_hi, border, style, measure, field, *, row, joint):
    """Place the same complete name, status and detail on both map orientations."""
    cx, cy, w, h = rect
    status = str(cap["status"]).strip() if cap.get("status") is not None else ""
    detail = str(cap["detail"]).strip() if cap.get("detail") is not None else ""
    icon = str(cap.get("icon") or "").strip()
    if h < 32 or (detail and h < (54 if joint or status else 52)):
        raise TemplateInputError(f"{field}: cannot fit capability name, status and detail in {h:g}px")
    pill_w, pill_fs = 0., 12.8
    # Dense maps reclaim outer padding while leaving the type scale fixed.
    upper = 5. if joint or (status and h < 60) else 10.
    if status:
        pill_w = min(w * .42, max(44., text_width(status, pill_fs, True) + 14))
        px = cx + w - pill_w - 8
        py = cy + (upper if detail else (h - 22) / 2)
        bg, fg = (cfg, p["white"]) if is_hi else (p["surface"], p["muted"])
        label = _cell_label(status, pill_w - 10, pill_fs, True, measure, field + ".status")
        els.append(
            f'<rect x="{px:.1f}" y="{py:.1f}" width="{pill_w:.1f}" height="22.0" '
            f'rx="11.0" fill="{bg}" stroke="{border}" stroke-width="0.8"/>'
        )
        els.append(
            f'<text x="{px + pill_w / 2:.1f}" y="{py + 15:.1f}" font-size="{pill_fs}" '
            f'font-weight="700" fill="{fg}" text-anchor="middle">{_esc(label)}</text>'
        )
    tx = cx + (12. if is_hi and not row else 10.)
    dark = style == "dark_header_body"
    if icon:
        icon_y = cy + ((upper + 10) if detail or dark else h / 2)
        icon_ink = p["white"] if dark else (cfg if is_hi else p["dark"])
        els.append(_icon_tag(icon, tx + 7., icon_y, 13., icon_ink))
        tx += 19.
    size = 13.5 if row else (14. if joint or h >= 54 else 13.)
    room = w - (tx - cx) - (pill_w + 20 if status else 10)
    name = _cell_label(cap["name"], room, size, True, measure, field + ".name")
    ink = p["white"] if dark else p["ink"]
    align = ""
    if detail:
        ty = cy + (19 if dark else (upper + 13 if row else upper + 14))
    else:
        ty = cy + (19 if dark else h / 2 + 4.5)
        if row and not status and not icon:
            tx = cx + w / 2
            align = ' text-anchor="middle"'
    els.append(
        f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="{size}" font-weight="700" '
        f'fill="{ink}"{align}>{_esc(name)}</text>'
    )
    if detail:
        label = _cell_label(detail, w - (tx - cx) - 10, 12.8, False, measure, field + ".detail")
        dy = cy + (44 if row else 46)
        if status and (joint or tx + measure(label, 12.8, False) + 4 > cx + w - pill_w - 8):
            dy = cy + upper + 22 + 9 + 12
        if dy + 6 > cy + h + 1e-8:
            raise TemplateInputError(f"{field}: cannot fit detail below status")
        els.append(
            f'<text x="{tx:.1f}" y="{dy:.1f}" font-size="12.8" '
            f'fill="{p["muted"]}">{_esc(label)}</text>'
        )


def business_capability_map_svg(spec: dict, colors: dict, *, where: str = "business_capability_map") -> tuple[str, float, float]:
    domains = spec.get("domains")
    if not isinstance(domains, list) or not 2 <= len(domains) <= 5:
        raise TemplateInputError(f"{where}: domains requires 2..5 capability domains")
    p = _pal(colors)
    W = float(spec.get("canvas_width", 1120))
    max_h = float(spec.get("_max_height") or 460.0)
    layout_mode = str(spec.get("layout", "columns")).strip().lower()
    if layout_mode not in {"columns", "rows"}:
        raise TemplateInputError(f"{where}: layout must be 'columns' or 'rows'")
    enablers = spec.get("shared_enablers")
    has_enablers = isinstance(enablers, dict) and isinstance(enablers.get("items"), list) and bool(enablers["items"])
    if enablers is not None and (not has_enablers or len(enablers["items"]) > 6):
        raise TemplateInputError(f"{where}: shared_enablers.items requires 1..6 items")
    groups = []
    for di, dom in enumerate(domains):
        if not isinstance(dom, dict) or not str(dom.get("name") or "").strip():
            raise TemplateInputError(f"{where}: domains[{di}] requires nonempty 'name'")
        caps = dom.get("capabilities")
        if not isinstance(caps, list) or not 1 <= len(caps) <= 6:
            raise TemplateInputError(f"{where}: domains[{di}].capabilities requires 1..6 items")
        groups.append(_named_items(caps, f"{where}.domains[{di}].capabilities"))
    target = joint_height(spec, where)
    measure = _panel_measure()

    pad = 8.0
    gap = 14.0
    enabler_h = 68.0 if has_enablers else 0.0
    enabler_gap = 14.0 if has_enablers else 0.0
    body_h = max(220.0, min(420.0, max_h - enabler_h - enabler_gap - pad * 2))
    hdr_h = 40.0
    if target:
        hdr_h, body_h, enabler_gap, enabler_h = _capability_heights(
            groups, layout_mode, W, pad, gap, has_enablers, target, where)
    H = round(pad * 2 + body_h + enabler_gap + enabler_h, 1)

    els: list[str] = [
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="{p["white"]}"/>',
    ]

    if layout_mode == "columns":
        n = len(domains)
        col_w = (W - pad * 2 - gap * (n - 1)) / n
        for di, dom in enumerate(domains):
            caps = groups[di]
            x = pad + di * (col_w + gap)
            y = pad
            fg, soft, mid = _tone_triplet(dom.get("tone", "neutral"), p)
            dom_focused = str(dom.get("tone", "")).strip().lower() in {"focus", "recommend", "risk", "accent"}
            hdr_fill = fg if dom_focused else p["header"]
            border_col = mid if dom_focused else p["border"]
            sw = 1.6 if dom_focused else 1.2

            # Outer roofless domain container
            els.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{body_h:.1f}" '
                f'rx="8" fill="{p["surface"]}" stroke="{border_col}" stroke-width="{sw}"/>'
            )
            # Flat top domain header band (no triangle roof!)
            els.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{hdr_h:.1f}" '
                f'rx="8" fill="{hdr_fill}"/>'
            )
            els.append(
                f'<rect x="{x:.1f}" y="{y + hdr_h - 8:.1f}" width="{col_w:.1f}" height="8" fill="{hdr_fill}"/>'
            )
            d_icon = str(dom.get("icon") or "").strip()
            tx = x + 12.0
            if d_icon:
                els.append(_icon_tag(d_icon, x + 22.0, y + hdr_h / 2, 16.0, p["white"]))
                tx = x + 36.0
            d_title = _cell_label(dom["name"], col_w - (tx - x) - 10.0, 14.5, True, measure, f"{where}.domains[{di}].name")
            els.append(
                f'<text x="{tx:.1f}" y="{y + hdr_h / 2 + 5.0:.1f}" font-size="14.5" font-weight="700" '
                f'fill="{p["white"]}">{_esc(d_title)}</text>'
            )

            # Nested capability sub-cards
            inner_x = x + 10.0
            inner_y = y + hdr_h + 10.0
            inner_w = col_w - 20.0
            inner_h = body_h - hdr_h - 20.0
            c_gap = 8.0
            c_count = len(caps)
            # Use 2 columns inside wide domains if 5-6 capabilities
            sub_cols, sub_rows = _sub_grid(c_count, inner_w)
            card_w = (inner_w - c_gap * (sub_cols - 1)) / sub_cols
            card_h = (inner_h - c_gap * (sub_rows - 1)) / sub_rows
            if card_h < 32:
                raise TemplateInputError(f"{where}.domains[{di}]: cannot fit all capability cards")

            for ci, cap in enumerate(caps):
                r_idx, c_idx = divmod(ci, sub_cols)
                cx = inner_x + c_idx * (card_w + c_gap)
                cy = inner_y + r_idx * (card_h + c_gap)
                cfg, csoft, cmid = _tone_triplet(cap.get("tone", "neutral"), p)
                is_hi = str(cap.get("tone", "")).strip().lower() in {"focus", "recommend", "risk", "accent", "success"}
                c_fill = csoft if is_hi else p["white"]
                c_stroke = cmid if is_hi else p["border"]
                c_sw = 1.5 if is_hi else 1.0
                cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
                if cstyle:
                    from presentation_ui_styles import render_styled_card_svg
                    els.extend(render_styled_card_svg(
                        cx, cy, card_w, card_h, style_variant=cstyle,
                        accent_color=cfg if is_hi else p["dark"], soft_fill=c_fill,
                        border_color=p["border"], dark_color=p["ink"], rx=6.0, is_focal=is_hi,
                    ))
                else:
                    els.append(
                        f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" '
                        f'rx="6" fill="{c_fill}" stroke="{c_stroke}" stroke-width="{c_sw}"/>'
                    )
                    if is_hi:
                        els.append(
                            f'<rect x="{cx:.1f}" y="{cy + 4:.1f}" width="4" height="{card_h - 8:.1f}" rx="2" fill="{cfg}"/>'
                        )
                _capability_text(els, cap, (cx, cy, card_w, card_h), p, cfg, is_hi, c_stroke, cstyle,
                                 measure, f"{where}.domains[{di}].capabilities[{ci}]", row=False, joint=bool(target))
    else:
        # Horizontal domain rows layout (roofless)
        n = len(domains)
        row_h = (body_h - gap * (n - 1)) / n
        hdr_w = min(210.0, W * 0.20)
        for di, dom in enumerate(domains):
            caps = groups[di]
            y = pad + di * (row_h + gap)
            fg, soft, mid = _tone_triplet(dom.get("tone", "neutral"), p)
            dom_focused = str(dom.get("tone", "")).strip().lower() in {"focus", "recommend", "risk", "accent"}
            hdr_fill = fg if dom_focused else p["header"]
            els.append(
                f'<rect x="{pad:.1f}" y="{y:.1f}" width="{W - pad * 2:.1f}" height="{row_h:.1f}" '
                f'rx="8" fill="{p["surface"]}" stroke="{mid if dom_focused else p["border"]}" stroke-width="1.2"/>'
            )
            els.append(
                f'<rect x="{pad:.1f}" y="{y:.1f}" width="{hdr_w:.1f}" height="{row_h:.1f}" rx="8" fill="{hdr_fill}"/>'
            )
            els.append(
                f'<rect x="{pad + hdr_w - 8:.1f}" y="{y:.1f}" width="8" height="{row_h:.1f}" fill="{hdr_fill}"/>'
            )
            d_offset = 12 if dom.get("icon") else 0
            if d_offset:
                els.append(_icon_tag(dom["icon"], pad + 18, y + row_h / 2, 16, p["white"]))
            d_title = _cell_label(dom["name"], hdr_w - 24 - 2*d_offset, 14.0, True, measure, f"{where}.domains[{di}].name")
            els.append(
                f'<text x="{pad + hdr_w / 2 + d_offset:.1f}" y="{y + row_h / 2 + 5.0:.1f}" font-size="14" font-weight="700" '
                f'fill="{p["white"]}" text-anchor="middle">{_esc(d_title)}</text>'
            )
            cx0 = pad + hdr_w + 10.0
            avail_w = W - pad * 2 - hdr_w - 20.0
            c_gap = 8.0
            cw = (avail_w - c_gap * (len(caps) - 1)) / len(caps)
            ch = row_h - 16.0
            for ci, cap in enumerate(caps):
                cx = cx0 + ci * (cw + c_gap)
                cy = y + 8.0
                cfg, csoft, cmid = _tone_triplet(cap.get("tone", "neutral"), p)
                is_hi = str(cap.get("tone", "")).strip().lower() in {"focus", "recommend", "risk", "accent", "success"}
                els.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="{ch:.1f}" '
                    f'rx="6" fill="{csoft if is_hi else p["white"]}" stroke="{cmid if is_hi else p["border"]}" stroke-width="1.2"/>'
                )
                _capability_text(els, cap, (cx, cy, cw, ch), p, cfg, is_hi, cmid if is_hi else p["border"], "",
                                 measure, f"{where}.domains[{di}].capabilities[{ci}]", row=True, joint=bool(target))

    if has_enablers:
        ey = pad + body_h + enabler_gap
        els.append(
            f'<rect x="{pad:.1f}" y="{ey:.1f}" width="{W - pad * 2:.1f}" height="{enabler_h:.1f}" '
            f'rx="8" fill="{p["white"]}" stroke="{p["dark"]}" stroke-width="1.3" stroke-dasharray="6 4"/>'
        )
        en_title = str(enablers.get("title") or "共享支撑能力").strip()
        lbl_w = min(170.0, max(110.0, text_width(en_title, 13.5, True) + 24.0))
        en_label = _cell_label(en_title, lbl_w - 12.0, 13.5, True, measure, f"{where}.shared_enablers.title")
        els.append(
            f'<rect x="{pad + 8:.1f}" y="{ey + 10:.1f}" width="{lbl_w:.1f}" height="{enabler_h - 20:.1f}" '
            f'rx="6" fill="{p["dark"]}"/>'
        )
        els.append(
            f'<text x="{pad + 8 + lbl_w / 2:.1f}" y="{ey + enabler_h / 2 + 4.5:.1f}" font-size="13.5" '
            f'font-weight="700" fill="{p["white"]}" text-anchor="middle">{_esc(en_label)}</text>'
        )
        items = _named_items(enablers["items"], f"{where}.shared_enablers.items")
        ix0 = pad + lbl_w + 18.0
        igap = 10.0
        iw = (W - pad - ix0 - 8.0 - igap * (len(items) - 1)) / len(items)
        for ii, it in enumerate(items):
            ix = ix0 + ii * (iw + igap)
            ifg, isoft, imid = _tone_triplet(it.get("tone", "neutral"), p)
            is_hi = str(it.get("tone", "")).strip().lower() in {"focus", "risk", "accent"}
            els.append(
                f'<rect x="{ix:.1f}" y="{ey + 10:.1f}" width="{iw:.1f}" height="{enabler_h - 20:.1f}" '
                f'rx="6" fill="{isoft if is_hi else p["surface"]}" stroke="{imid if is_hi else p["border"]}" stroke-width="1.1"/>'
            )
            lbl = _cell_label(it["name"], iw - 14.0, 13.0, True, measure, f"{where}.shared_enablers.items[{ii}].name")
            els.append(
                f'<text x="{ix + iw / 2:.1f}" y="{ey + enabler_h / 2 + 4.5:.1f}" font-size="13" '
                f'font-weight="700" fill="{ifg if is_hi else p["ink"]}" text-anchor="middle">{_esc(lbl)}</text>'
            )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" '
        f'width="{W:.1f}" height="{H:.1f}" font-family="{_esc(p["font"])}">'
        + "".join(els)
        + "</svg>"
    )
    return svg, W, H


# ============================================================================
# 2. ui.state_transition (有限状态转换图)
# ============================================================================

class _Transition(NamedTuple):
    start: str
    end: str
    lane: str
    track: int
    caption: str
    width: float


def _state_tracks(transitions, indices, cols, measure, where):
    """Loops occupy the lane above their own row. Cross-row edges stay between rows."""
    edges: list[_Transition] = []
    counts = {"top": 0, "middle": 0, "bottom": 0}
    loops = {}
    adjacent = set()
    for i, tr in enumerate(transitions):
        field = f"{where}.transitions[{i}]"
        if not isinstance(tr, dict):
            raise TemplateInputError(f"{field} must be an object")
        u = str(tr.get("from") or "").strip()
        v = str(tr.get("to") or "").strip()
        if u not in indices or v not in indices:
            raise TemplateInputError(f"{field} references unknown state ({u!r} -> {v!r})")
        trig = str(tr["trigger"]).strip() if tr.get("trigger") is not None else ""
        guard = str(tr["guard"]).strip() if tr.get("guard") is not None else ""
        text = f"{trig} [{guard}]" if (trig and guard) else (trig or guard)
        width = 0.
        if text:
            # Preserve the previous 6px design inset and check the wider
            # DrawingML estimate with at least 5px on each side, as in cells.
            width = min(215., max(58., text_width(text, 12.8, True) + 18., measure(text, 12.8, True) + 10))
            if text_width(text, 12.8, True) > width - 12:
                raise TemplateInputError(f"{field}: cannot fit transition label")
            _cell_label(text, width - 10, 12.8, True, measure, field + ".label")
        a, b = indices[u], indices[v]
        if a == b:
            if u in loops:
                raise TemplateInputError(f"{field}: cannot fit two self-loops on the same ports")
            loops[u] = width
            lane = "loop"
        elif a // cols != b // cols:
            lane = "middle"
        elif b == a + 1 and (a, b) not in adjacent:
            adjacent.add((a, b))
            lane = "step"
        elif b < a:
            lane = "middle" if len(indices) > cols and a < cols else "bottom"
        else:
            lane = "top" if a < cols else "middle"
        edges.append(_Transition(u, v, lane, counts.get(lane, 0), text, width))
        if lane in counts:
            counts[lane] += 1
    return edges, counts, loops


def _state_geometry(indices, cols, counts, loops, available, where):
    """A 24px label and 8px gutter determine the lane pitch without clamping routes."""
    rows = 2 if len(indices) > cols else 1
    has_top_loop = any(indices[k] < cols for k in loops)
    has_lower_loop = any(indices[k] >= cols for k in loops)
    top_start = 44 + 32 if has_top_loop else 28
    top_min = (top_start + 32 * (counts["top"] - 1) if counts["top"] else (44 if has_top_loop else 0)) + 18
    mid_min = (28 + 32 * (counts["middle"] - 1) if counts["middle"] else 0) + (44 + 32 if has_lower_loop else 28)
    bottom_min = (28 + 32 * (counts["bottom"] - 1) if counts["bottom"] else 0) + 18
    if rows == 1 and top_min <= 84 and 84 + 78 + bottom_min <= available and bottom_min <= 92:
        return 84., 78., 0., min(92., available - 84 - 78), top_start
    bands = [(1, 84., top_min), (rows, 78. if rows == 1 else 68., 62.),
             (rows - 1, 94., mid_min), (1, 92., bottom_min)]
    top, node, middle, bottom = _fit_bands(bands, available, where)
    return top, node, middle if rows == 2 else 0., bottom, top_start


def _reserve_port(slots, used, preferred, x, width, where):
    """Keep a separate stem for each arrow and stay outside self-loop badges."""
    low, high = x + 10., x + width - 10.
    blocked = [interval for key in slots for interval in used.get(key, ())]
    choices = {low, preferred, high, *(v for interval in blocked for v in interval)}
    for v in sorted(choices, key=lambda c: (abs(c - preferred), c)):
        if low <= v <= high and not any(a < v < b for a, b in blocked):
            for key in slots:
                used.setdefault(key, []).append((v - 12, v + 12))
            return v
    raise TemplateInputError(f"{where}: cannot fit independent transition ports")


def _caption_center(index, center, y, width, bounds, segments, boxes, where):
    """Slide a badge along its own segment only. Other stems and labels are obstacles."""
    lo, hi = bounds
    margin = width / 2 + 4.
    others = [segment for i, chain in enumerate(segments) if i != index for segment in chain]
    options = {center, lo, hi}
    for a, b in others:
        if a[0] == b[0]:
            options.update((a[0] - margin, a[0] + margin))
    for cx in sorted(options, key=lambda v: (abs(v - center), v)):
        if not lo <= cx <= hi:
            continue
        box = (cx - width / 2, y - 12, width, 24)
        if any(orthogonal_segment_intersects_box(a, b, box, clearance=3) for a, b in others):
            continue
        if any(x - margin < cx < x + w + margin and by - 15 < y < by + h + 15 for x, by, w, h in boxes):
            continue
        boxes.append(box)
        return cx
    raise TemplateInputError(f"{where}: cannot fit transition label clear of other connectors and nodes")


def state_transition_svg(spec: dict, colors: dict, *, where: str = "state_transition") -> tuple[str, float, float]:
    states = spec.get("states")
    transitions = spec.get("transitions")
    if not isinstance(states, list) or not 3 <= len(states) <= 8:
        raise TemplateInputError(f"{where}: states requires 3..8 state nodes")
    if not isinstance(transitions, list) or not 2 <= len(transitions) <= 16:
        raise TemplateInputError(f"{where}: transitions requires 2..16 directed transitions")
    p = _pal(colors)
    W = float(spec.get("canvas_width", 1120))
    max_h = joint_height(spec, where) or float(spec.get("_max_height") or 440.0)
    measure = _panel_measure()
    n = len(states)

    # Validate state IDs
    state_idx: dict[str, int] = {}
    for i, st in enumerate(states):
        if not isinstance(st, dict) or not str(st.get("id") or "").strip() or not str(st.get("label") or "").strip():
            raise TemplateInputError(f"{where}: states[{i}] requires nonempty 'id' and 'label'")
        sid = str(st["id"]).strip()
        if sid in state_idx:
            raise TemplateInputError(f"{where}: duplicate state id {sid!r}")
        state_idx[sid] = i

    # Arrange in 1 row for 3..5 states, 2 rows for 6..8 states
    cols = n if n <= 5 else math.ceil(n / 2)
    rows = 1 if n <= 5 else 2
    pad_x = 36.0
    edges, counts, loops = _state_tracks(transitions, state_idx, cols, measure, where)
    top_lane, node_h, row_gap, bot_lane, top_start = _state_geometry(state_idx, cols, counts, loops, max_h, where)
    H = round(top_lane + rows * node_h + row_gap + bot_lane, 1)

    gap_x = max(56.0, min(92.0, (W - pad_x * 2) * 0.08))
    gap_x = max(gap_x, max((edge.width + 8 for edge in edges if edge.lane == "step"), default=0.))
    node_w = min(190.0, (W - pad_x * 2 - gap_x * (cols - 1)) / cols)
    if node_w < 60:
        raise TemplateInputError(f"{where}: cannot fit state nodes and transition labels")
    total_row_w = cols * node_w + (cols - 1) * gap_x
    x0 = (W - total_row_w) / 2.0

    pos: dict[str, tuple[float, float, int, int]] = {}
    for i, st in enumerate(states):
        r, c = divmod(i, cols)
        # Serpentine right-to-left on row 2 for crisp transitions
        if r == 1:
            c_eff = (cols - 1) - c
            nx = x0 + c_eff * (node_w + gap_x)
        else:
            c_eff = c
            nx = x0 + c_eff * (node_w + gap_x)
        ny = top_lane + r * (node_h + row_gap)
        pos[str(st["id"]).strip()] = (nx, ny, r, c_eff)

    els: list[str] = [
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="{p["white"]}"/>',
    ]

    # Node frames and every other connector are known before placing labels.
    boxes = [(x, y, node_w, node_h) for x, y, _, _ in pos.values()]
    used = {}
    for sid, width in loops.items():
        cx = pos[sid][0] + node_w / 2
        blocked = max(20 + 12, width / 2 + 8)
        used[(sid, -1)] = [(cx - blocked, cx + blocked)]
    segments = []
    captions = []
    for ti, edge in enumerate(edges):
        tr = transitions[ti]
        u, v = edge.start, edge.end
        field = f"{where}.transitions[{ti}]"
        efg, _, _ = _tone_triplet(tr.get("tone", "neutral"), p)
        stroke_col = efg if str(tr.get("tone", "")).strip().lower() in {"focus", "risk", "accent", "success"} else p["dark"]
        dash = ' stroke-dasharray="5 3"' if str(tr.get("style", "")).strip().lower() == "dashed" else ""
        ux, uy, ur, uc = pos[u]
        vx, vy, vr, vc = pos[v]
        half = edge.width / 2
        if edge.lane == "step":
            right = vc > uc
            sx, ex = (ux + node_w, vx) if right else (ux, vx + node_w)
            sy = uy + node_h / 2
            tip = ex + (-6 if right else 6)
            els.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tip:.1f}" y2="{sy:.1f}" stroke="{stroke_col}" stroke-width="2.0"{dash}/>')
            els.append(_arrow_poly(ex, sy, "right" if right else "left", stroke_col))
            points = [(sx, sy), (ex, sy)]
            lx, ly = (sx + ex) / 2, sy - 16
            bounds = lx, lx
        else:
            if edge.lane == "loop":
                lx, ly = ux + node_w / 2, uy - 44
                sx, ex = lx - 20, lx + 20
                sy, ey, dest_side = uy, uy, -1
                bounds = lx, lx
            else:
                if edge.lane == "top":
                    src_side = dest_side = -1
                    ly = top_lane - top_start - 32 * edge.track
                elif edge.lane == "bottom":
                    src_side = dest_side = 1
                    ly = top_lane + rows * node_h + row_gap + 28 + 32 * edge.track
                else:
                    src_side, dest_side = 1 - 2 * ur, 1 - 2 * vr
                    ly = top_lane + node_h + 28 + 32 * edge.track
                sy = uy + (node_h if src_side > 0 else 0.)
                ey = vy + (node_h if dest_side > 0 else 0.)
                if uc == vc:
                    # A same-column return runs beside the outbound turn, never
                    # through a state in the other row.
                    sx = ex = _reserve_port([(u, src_side), (v, dest_side)], used, ux + node_w / 2,
                                             ux, node_w, field)
                    bounds = sx - half + 8, sx + half - 8
                else:
                    sx = _reserve_port([(u, src_side)], used, ux + node_w * .55, ux, node_w, field)
                    ex = _reserve_port([(v, dest_side)], used, vx + node_w * .45, vx, node_w, field)
                    bounds = min(sx, ex) + half + 4, max(sx, ex) - half - 4
                lx = (sx + ex) / 2
            tip_y = ey + dest_side
            points = [(sx, sy), (sx, ly), (ex, ly), (ex, tip_y)]
            els.append(
                f'<path d="M {sx:.1f} {sy:.1f} L {sx:.1f} {ly:.1f} '
                f'L {ex:.1f} {ly:.1f} L {ex:.1f} {ey + 6 * dest_side:.1f}" '
                f'fill="none" stroke="{stroke_col}" stroke-width="1.8"{dash}/>'
            )
            els.append(_arrow_poly(ex, tip_y, "down" if dest_side < 0 else "up", stroke_col))
        segments.append([(a, b) for a, b in zip(points, points[1:]) if a != b])
        if edge.caption:
            captions.append((ti, lx, ly, bounds, stroke_col))
    edge_labels = []
    for ti, lx, ly, bounds, stroke_col in captions:
        edge = edges[ti]
        w = edge.width
        limits = max(w / 2 + 3, bounds[0]), min(W - w / 2 - 3, bounds[1])
        lx = _caption_center(ti, lx, ly, w, limits, segments, boxes, f"{where}.transitions[{ti}]")
        edge_labels.append(
            f'<rect x="{lx - w / 2:.1f}" y="{ly - 12:.1f}" width="{w:.1f}" height="24.0" '
            f'rx="12" fill="{p["white"]}" stroke="{stroke_col}" stroke-width="1.0"/>'
            f'<text x="{lx:.1f}" y="{ly + 4.4:.1f}" font-size="12.8" font-weight="700" '
            f'fill="{stroke_col}" text-anchor="middle">{_esc(edge.caption)}</text>'
        )

    # Render state nodes
    for i, st in enumerate(states):
        sid = str(st["id"]).strip()
        nx, ny, _, _ = pos[sid]
        kind = str(st.get("kind", "normal")).strip().lower()
        tone = str(st.get("tone") or ("risk" if kind == "risk" else ("focus" if kind == "initial" else "neutral"))).strip().lower()
        fg, soft, mid = _tone_triplet(tone, p)
        is_hi = tone in {"focus", "recommend", "risk", "accent", "success"}
        fill = soft if is_hi else p["surface"]
        stroke = fg if (kind in {"initial", "terminal"} or is_hi) else p["dark"]
        sw = 2.2 if kind == "initial" else (1.8 if is_hi else 1.4)

        els.append(
            f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{node_w:.1f}" height="{node_h:.1f}" '
            f'rx="12" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )
        if kind == "terminal":
            # Classic UML double-border terminal state
            els.append(
                f'<rect x="{nx + 5:.1f}" y="{ny + 5:.1f}" width="{node_w - 10:.1f}" height="{node_h - 10:.1f}" '
                f'rx="8" fill="none" stroke="{stroke}" stroke-width="1.2"/>'
            )
        if kind == "initial":
            els.append(f'<circle cx="{nx + 16:.1f}" cy="{ny + 18:.1f}" r="5.5" fill="{fg}"/>')

        lbl = _cell_label(st["label"], node_w - (48 if kind == "initial" else 28), 14.5,
                          True, measure, f"{where}.states[{i}].label")
        detail = str(st["detail"]).strip() if st.get("detail") is not None else ""
        cx = nx + node_w / 2.0
        if detail:
            els.append(
                f'<text x="{cx:.1f}" y="{ny + node_h * 0.42:.1f}" font-size="14.5" font-weight="700" '
                f'fill="{p["ink"]}" text-anchor="middle">{_esc(lbl)}</text>'
            )
            dlbl = _cell_label(detail, node_w - 22., 12.8, False, measure, f"{where}.states[{i}].detail")
            els.append(
                f'<text x="{cx:.1f}" y="{ny + node_h * 0.74:.1f}" font-size="12.8" '
                f'fill="{p["muted"]}" text-anchor="middle">{_esc(dlbl)}</text>'
            )
        else:
            els.append(
                f'<text x="{cx:.1f}" y="{ny + node_h / 2 + 5.0:.1f}" font-size="14.5" font-weight="700" '
                f'fill="{p["ink"]}" text-anchor="middle">{_esc(lbl)}</text>'
            )

    els.extend(edge_labels)

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" '
        f'width="{W:.1f}" height="{H:.1f}" font-family="{_esc(p["font"])}">'
        + "".join(els)
        + "</svg>"
    )
    return svg, W, H


# ============================================================================
# 3. ui.small_multiples (小倍图同尺度多面板对比 + IBCS 情景/极性支持)
# ============================================================================

_IBCS_SCENARIO_LABELS = {
    "actual": "AC 实际",
    "plan": "PL 计划",
    "forecast": "FC 预测",
    "prior_actual": "PY 同期",
}


def _facet_number(value: float, signed: bool = False) -> str:
    """Use compact notation only when it round-trips to the given value."""
    text = format(value, "+g" if signed else "g")
    if float(text) == value:
        return text
    return f"{value:+}" if signed else str(value)


def _facet_coordinate(value, field: str) -> float:
    """The scale and the printed observation must describe the same number."""
    if type(value) not in (int, float):
        raise TemplateInputError(f"{field}: finite number required")
    try:
        coordinate = float(value)
    except OverflowError as exc:
        raise TemplateInputError(f"{field}: outside the supported numeric range") from exc
    if not math.isfinite(coordinate):
        raise TemplateInputError(f"{field}: finite number required")
    if coordinate != value:
        raise TemplateInputError(f"{field}: integer cannot be represented exactly on the shared scale")
    return coordinate


def _facet_labels(labels, field: str) -> list[str]:
    if not isinstance(labels, list):
        raise TemplateInputError(f"{field}: expected a list of category labels")
    for i, label in enumerate(labels):
        # IDs and years are captions, not projected coordinates.
        if type(label) not in (str, int, float) or (isinstance(label, float) and not math.isfinite(label)):
            raise TemplateInputError(f"{field}[{i}]: expected text or a finite numeric label")
    return [str(label) for label in labels]


def _facet_grid(n, width, height, meta_h, min_w, min_h, where):
    """Choose a common scale only after reserving separate text and mark lanes."""
    preferred = n if n <= 3 else (2 if n == 4 else 3)
    pad, gap = 8.0, 14.0
    candidates = []
    for cols in range(1, n + 1):
        rows = math.ceil(n / cols)
        edge = meta_h + 2 * pad + (rows - 1) * gap
        h = math.floor(min(height, edge + rows * (300.0 if rows == 1 else 186.0)) * 10) / 10
        cell_w = (width - 2 * pad - gap * (cols - 1)) / cols
        cell_h = (h - edge) / rows
        if cell_w >= min_w and cell_h >= min_h:
            rank = (cols != preferred, rows * cols - n, abs(cols - preferred), -cell_h)
            candidates.append((rank, cols, cell_w, cell_h, h))
    if not candidates:
        raise TemplateInputError(
            f"{where}: cannot fit {n} panels of at least {min_w:.1f}×{min_h:.1f}px "
            f"plus {meta_h:.1f}px metadata and gutters in {width:.1f}×{height:.1f}px"
        )
    _, cols, cell_w, cell_h, h = min(candidates)
    return cols, cell_w, cell_h, h, pad, gap


def small_multiples_svg(spec: dict, colors: dict, *, where: str = "small_multiples") -> tuple[str, float, float]:
    panels = spec.get("panels")
    if not isinstance(panels, list) or not 2 <= len(panels) <= 6:
        raise TemplateInputError(f"{where}: panels requires 2..6 small-multiple panels")
    kind = str(spec.get("kind", "bar")).strip().lower()
    if kind not in {"bar", "line", "diverging"}:
        raise TemplateInputError(f"{where}: kind must be 'bar', 'line', or 'diverging'")
    scenario = str(spec.get("scenario") or "").strip().lower() or None
    if scenario and scenario not in _IBCS_SCENARIO_LABELS:
        raise TemplateInputError(f"{where}: scenario must be one of {sorted(_IBCS_SCENARIO_LABELS)}")
    fav_dir = str(spec.get("favorable_direction") or "higher").strip().lower()
    if fav_dir not in {"higher", "lower", "target_band", "unknown"}:
        raise TemplateInputError(f"{where}: favorable_direction must be higher/lower/target_band/unknown")

    p = _pal(colors)
    W = float(spec.get("canvas_width", 1120))
    max_h = float(spec.get("_max_height", 460.0))
    shared_cats = (_facet_labels(spec["categories"], f"{where}.categories")
                   if spec.get("categories") is not None else [])
    unit = str(spec.get("unit") or "").strip()
    baseline = spec.get("baseline")
    base_label = str(spec["baseline_label"]).strip() if spec.get("baseline_label") is not None else ""
    if baseline is not None:
        baseline = _facet_coordinate(baseline, f"{where}.baseline")
        base_label = base_label or f"基线 {_facet_number(baseline)}"
    elif base_label:
        raise TemplateInputError(f"{where}: baseline_label requires a numeric baseline")

    # In every panel, center values and categories in the same equal-width
    # columns as their marks. Measure full strings before selecting the grid.
    all_vals: list[float] = []
    min_w = 88.0
    has_labels = False
    value_rows: list[list[str]] = []
    cat_rows: list[list[str]] = []
    headers: list[tuple[str, str]] = []
    for i, pnl in enumerate(panels):
        if not isinstance(pnl, dict) or not str(pnl.get("title") or "").strip():
            raise TemplateInputError(f"{where}: panels[{i}] requires nonempty 'title'")
        vals = pnl.get("values")
        if not isinstance(vals, list) or not 2 <= len(vals) <= 10:
            raise TemplateInputError(f"{where}: panels[{i}].values requires 2..10 finite numbers")
        for j, v in enumerate(vals):
            all_vals.append(_facet_coordinate(v, f"{where}.panels[{i}].values[{j}]"))
        title = str(pnl["title"]).strip()
        summary = str(pnl["summary"]).strip() if pnl.get("summary") is not None else ""
        headers.append((title, summary))
        header_w = text_width(title, 13.5, True)
        if summary:
            header_w += 12 + text_width(summary, 13.5, True)
        labels = (_facet_labels(pnl["labels"], f"{where}.panels[{i}].labels")
                  if pnl.get("labels") is not None else shared_cats)
        if labels and len(labels) != len(vals):
            raise TemplateInputError(f"{where}: panels[{i}] requires one category label per value")
        has_labels |= bool(labels)
        cat_rows.append(labels)
        value_rows.append([_facet_number(v, kind == "diverging") for v in vals])
        step = max(14.0, *(text_width(s, 12.8, True) + 6.0 for s in value_rows[-1]),
                   *(text_width(s, 12.8) + 6.0 for s in cat_rows[-1]))
        min_w = max(min_w, header_w + 24.0, 28.0 + len(vals) * step)
    if baseline is not None:
        all_vals.append(baseline)
    if kind in {"bar", "diverging"}:
        all_vals.append(0.0)

    y_min = min(all_vals)
    y_max = max(all_vals)
    span = y_max - y_min
    if not math.isfinite(span):
        raise TemplateInputError(f"{where}: panel scale exceeds the supported numeric range")

    # IBCS polarity colors for diverging charts
    if fav_dir == "lower":
        pos_col, neg_col = p["risk"], p["accent"]
    elif fav_dir == "unknown":
        pos_col, neg_col = p["dark"], p["dark"]
    else:
        pos_col, neg_col = p["accent"], p["risk"]

    # Top shared-scale & IBCS metadata strip
    meta_parts = [f"统一纵轴刻度：{_facet_number(y_min)} ~ {_facet_number(y_max)}" + (f" ({unit})" if unit else "")]
    if baseline is not None:
        meta_parts.append(f"虚线：{base_label}")
    if scenario:
        meta_parts.append(f"口径：[{_IBCS_SCENARIO_LABELS[scenario]}]")
    if kind == "diverging" and fav_dir == "lower":
        meta_parts.append("极性：下降为优")
    meta_lines: list[str] = []
    for part in meta_parts:
        if text_width(part, 13.0, True) > W - 24:
            raise TemplateInputError(f"{where}: metadata cannot fit within {W - 24:.1f}px")
        joined = "   ｜   ".join([meta_lines[-1], part]) if meta_lines else part
        if meta_lines and text_width(joined, 13.0, True) <= W - 24:
            meta_lines[-1] = joined
        else:
            meta_lines.append(part)
    top_bar_h = 28.0 + (len(meta_lines) - 1) * 21.0
    # The title baseline is at 23 px, the largest marker reaches 4.6 px
    # beyond its center. A separate value row avoids collisions with slopes,
    # negative bars and reference lines, even at the extremes of the scale.
    header_h = 38.0
    category_h = 21.0 if has_labels else 0.0
    footer_h = 32.0 + category_h
    cols, cell_w, cell_h, H, pad, gap = _facet_grid(
        len(panels), W, max_h, top_bar_h, min_w, header_h + 48.0 + footer_h, where
    )
    els: list[str] = [
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="{p["white"]}"/>',
    ]
    for li, meta_line in enumerate(meta_lines):
        els.append(
            f'<text x="{pad + 4:.1f}" y="{pad + 17 + li * 21:.1f}" font-size="13" font-weight="700" '
            f'fill="{p["muted"]}">{_esc(meta_line)}</text>'
        )

    for idx, pnl in enumerate(panels):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + gap)
        y = pad + top_bar_h + r * (cell_h + gap)
        fg, soft, mid = _tone_triplet(pnl.get("tone", "neutral"), p)
        is_hi = str(pnl.get("tone", "")).strip().lower() in {"focus", "recommend", "risk", "accent"}

        els.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_w:.1f}" height="{cell_h:.1f}" '
            f'rx="8" fill="{soft if is_hi else p["surface"]}" stroke="{mid if is_hi else p["border"]}" '
            f'stroke-width="{1.6 if is_hi else 1.1}"/>'
        )
        # Panel header: title left, optional summary right
        t_lbl, summary = headers[idx]
        els.append(
            f'<text x="{x + 12:.1f}" y="{y + 23:.1f}" font-size="13.5" font-weight="700" '
            f'fill="{p["ink"]}">{_esc(t_lbl)}</text>'
        )
        if summary:
            els.append(
                f'<text x="{x + cell_w - 12:.1f}" y="{y + 23:.1f}" font-size="13.5" font-weight="700" '
                f'fill="{fg if is_hi else p["dark"]}" text-anchor="end">{_esc(summary)}</text>'
            )

        # Plot area inside panel
        px0 = x + 14.0
        px1 = x + cell_w - 14.0
        py0 = y + header_h
        py1 = y + cell_h - footer_h
        pw = px1 - px0
        ph = py1 - py0

        def map_y(val: float) -> float:
            return py1 - ((val - y_min) / span if span else 0.5) * ph

        # Subtle zero / bottom axis line
        zero_y = map_y(0.0) if y_min <= 0.0 <= y_max else py1
        els.append(f'<line x1="{px0:.1f}" y1="{zero_y:.1f}" x2="{px1:.1f}" y2="{zero_y:.1f}" stroke="{p["border"]}" stroke-width="1.2"/>')

        if baseline is not None:
            by = map_y(baseline)
            els.append(
                f'<line x1="{px0:.1f}" y1="{by:.1f}" x2="{px1:.1f}" y2="{by:.1f}" '
                f'stroke="{p["muted"]}" stroke-width="1.2" stroke-dasharray="4 3"/>'
            )

        vals = [float(v) for v in pnl["values"]]
        labels = cat_rows[idx]
        m = len(vals)
        step = pw / m
        series_col = fg if is_hi else p["dark"]
        plan_hollow = scenario == "plan"
        fc_dashed = scenario == "forecast"

        if kind in {"bar", "diverging"}:
            bw = max(10.0, min(42.0, step * 0.56))
            for vi, val in enumerate(vals):
                bx = px0 + vi * step + (step - bw) / 2.0
                vy = map_y(val)
                top_y = min(vy, zero_y)
                bh = abs(zero_y - vy)
                if val == 0.0:
                    continue  # Preserve the zero label, never draw a nonzero bar.
                if round(bh, 1) == 0.0:
                    raise TemplateInputError(f"{where}: insufficient resolution for panel {idx} bar {vi}")
                b_col = (pos_col if val >= 0 else neg_col) if kind == "diverging" else series_col
                fill_attr = p["white"] if plan_hollow else b_col
                stroke_attr = f' stroke="{b_col}" stroke-width="1.8"' if plan_hollow else (f' stroke="{p["dark"]}" stroke-width="1.4" stroke-dasharray="3 2"' if fc_dashed else "")
                els.append(f'<rect x="{bx:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{fill_attr}"{stroke_attr}/>')
        else:
            # Uniform-scale line micro-chart
            pts = []
            for vi, val in enumerate(vals):
                lx = px0 + (vi + 0.5) * step
                ly = map_y(val)
                pts.append((lx, ly, val))
            d_str = " ".join(("M" if vi == 0 else "L") + f" {lx:.1f} {ly:.1f}" for vi, (lx, ly, _) in enumerate(pts))
            dash_attr = ' stroke-dasharray="5 3"' if (plan_hollow or fc_dashed) else ""
            els.append(f'<path d="{d_str}" fill="none" stroke="{series_col}" stroke-width="2.4"{dash_attr}/>')
            for lx, ly, _ in pts:
                els.append(
                    f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.8" fill="{p["white"] if plan_hollow else series_col}" '
                    f'stroke="{series_col}" stroke-width="1.6"/>'
                )
        for vi, value in enumerate(value_rows[idx]):
            center = px0 + (vi + 0.5) * step
            els.append(
                f'<text x="{center:.1f}" y="{y + cell_h - 7 - category_h:.1f}" font-size="12.8" '
                f'font-weight="700" fill="{p["ink"]}" text-anchor="middle">{_esc(value)}</text>'
            )
            if vi < len(labels):
                els.append(
                    f'<text x="{center:.1f}" y="{y + cell_h - 7:.1f}" font-size="12.8" '
                    f'fill="{p["muted"]}" text-anchor="middle">{_esc(labels[vi])}</text>'
                )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" '
        f'width="{W:.1f}" height="{H:.1f}" font-family="{_esc(p["font"])}">'
        + "".join(els)
        + "</svg>"
    )
    return svg, W, H


VSC_TOPOLOGY_GENERATORS = {
    "business_capability_map": business_capability_map_svg,
    "state_transition": state_transition_svg,
    "small_multiples": small_multiples_svg,
}
