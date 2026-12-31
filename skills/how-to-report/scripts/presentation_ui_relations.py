"""Multi-entity relationship topologies, multi-dimensional comparison, triage routing & verbatim form blocks (v0.35.0).

Five high-reuse executive consulting templates compiled to native htr-svg-editable-0.2:
  1. entity_topology_svg      - 多主体关系拓扑图 (2-8 entities + nested sub-units + color/dash-coded orthogonal connectors + auto legend; zero clunky whiteboard circles)
  2. dimension_compare_svg    - 多维多对象对比图 (2-5 entities x 2-7 dimensions with elevated header cards, 5-dot scores & semantic badges; >=9px pill-to-text clearance)
  3. relationship_matrix_svg  - 多事物关联/依赖矩阵 (2-6 x 2-6 pairwise link/RACI/interface matrix with semantic status pills & diagonal handling)
  4. form_template_svg        - 原生可编辑申请表/审批单模板 (dual/single-column realistic enterprise approval form with checkboxes, input fields, textareas, nested tables & red calibration tags)
  5. triage_flow_svg          - 条件分级分流图 (2-6 mutually exclusive IF Trigger -> THEN Action & Boundary -> Approval Convergence tracks with automatic contiguous approver merging)
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _fit_bands, _tint, _width, joint_height, text_width, wrap
from presentation_ui_v037_blocks import _cell_label, _panel_measure, _panel_text
from report_ppt import TemplateInputError


def _esc(text) -> str:
    return _xml_escape(str(text or ""))


def _fit(text, max_w: float, size: float, bold: bool = False) -> str:
    s = str(text or "").strip()
    if text_width(s, size, bold) <= max_w:
        return s
    ell = "…"
    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(s[:mid] + ell, size, bold) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return (s[:lo] + ell) if lo > 0 else ell


def _pal(colors) -> dict:
    c = colors if isinstance(colors, dict) else {}
    dark = c.get("dark", "#333F48")
    accent = c.get("accent", "#0077C8")
    risk = c.get("risk", "#CB333B")
    success = "#1F7A4C"
    return {
        "dark": dark,
        "header": "#24303B",
        "ink": "#111827",
        "muted": c.get("muted", "#5A6672"),
        "light_muted": "#8A97A4",
        "border": c.get("border", "#D4DEE7"),
        "shadow": "#E2E9F0",
        "surface": c.get("surface", "#F6F8FA"),
        "white": c.get("white", "#FFFFFF"),
        "accent": accent,
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "accent_mid": _tint(accent, 0.52),
        "risk": risk,
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "risk_mid": _tint(risk, 0.55),
        "success": success,
        "success_soft": "#EAF6EF",
        "success_mid": "#9CD3B5",
        "font": str(c.get("font") or FONT).strip() or FONT,
        "card_radius": c.get("card_radius"),
    }


def _tone_triplet(tone: str, p: dict) -> tuple[str, str, str]:
    """Return (fg/stroke, soft_fill, mid_border) for semantic tone."""
    t = str(tone or "neutral").strip().lower()
    if t in {"focus", "recommend", "accent", "blue"}:
        return p["accent"], p["accent_soft"], p["accent_mid"]
    if t in {"risk", "warn", "danger", "red"}:
        return p["risk"], p["risk_soft"], p["risk_mid"]
    if t in {"success", "ok", "green"}:
        return p["success"], p["success_soft"], p["success_mid"]
    if t in {"muted", "inactive", "potential"}:
        return p["light_muted"], p["surface"], p["border"]
    return p["dark"], p["surface"], p["border"]


def _arrow_poly(x: float, y: float, direction: str, color: str, size: float = 7.4) -> str:
    L = size * 1.25
    W = size * 0.60
    if direction == "right":
        pts = f"{x:.1f},{y:.1f} {x - L:.1f},{y - W:.1f} {x - L:.1f},{y + W:.1f}"
    elif direction == "left":
        pts = f"{x:.1f},{y:.1f} {x + L:.1f},{y - W:.1f} {x + L:.1f},{y + W:.1f}"
    elif direction == "down":
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y - L:.1f} {x + W:.1f},{y - L:.1f}"
    else:
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y + L:.1f} {x + W:.1f},{y + L:.1f}"
    return f'<polygon points="{pts}" fill="{color}"/>'


def _pill(cx: float, cy: float, w: float, h: float, label: str, bg: str, fg: str, *,
          stroke: str = "none", sw: float = 1.0, dashed: bool = False, fs: float = 13.0, bold: bool = True) -> str:
    dash = ' stroke-dasharray="4 3"' if dashed else ""
    fw = ' font-weight="700"' if bold else ""
    return (
        f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="{h / 2:.1f}" fill="{bg}" stroke="{stroke}" stroke-width="{sw}"{dash}/>'
        f'<text x="{cx:.1f}" y="{cy + fs * 0.34:.1f}" font-size="{fs}"{fw} fill="{fg}" text-anchor="middle">{_esc(label)}</text>'
    )


def _icon_tag(name: str, cx: float, cy: float, size: float, color: str, *, badge_fill: str | None = None) -> str:
    if not name:
        return ""
    extra = f' badge-fill="{_esc(badge_fill)}" badge-pad="5.0"' if badge_fill else ""
    return f'<icon name="{_esc(name)}" cx="{cx:.1f}" cy="{cy:.1f}" size="{size:.1f}" color="{_esc(color)}"{extra}/>'


# ============================================================================
# 1. entity_topology (多主体关系拓扑图: 嵌套子单元 + 颜色/线型语义正交连线 + 自动图例)
# ============================================================================

def _auto_grid_positions(nodes: list[dict]) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Assign (col, row) grid cells for 2..8 entities if explicit col/row are omitted."""
    n = len(nodes)
    explicit = all(isinstance(nd.get("col"), int) and isinstance(nd.get("row"), int) for nd in nodes)
    pos: dict[str, tuple[int, int]] = {}
    if explicit:
        for nd in nodes:
            pos[nd["id"]] = (int(nd["col"]), int(nd["row"]))
        n_cols = max(c for c, _ in pos.values()) + 1
        n_rows = max(r for _, r in pos.values()) + 1
        return pos, max(2, min(4, n_cols)), max(1, min(3, n_rows))

    # Smart executive presets matching real organizational topologies
    presets = {
        2: [(0, 0), (1, 0)],
        3: [(0, 0), (1, 0), (0, 1)],
        4: [(0, 0), (1, 0), (0, 1), (1, 1)],
        5: [(1, 0), (0, 1), (1, 2), (2, 0), (2, 2)],  # Classic 2-entity triangle left + 2 external right!
        6: [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)],
        7: [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (1, 2)],
        8: [(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1)],
    }
    coords = presets[n]
    for nd, (c, r) in zip(nodes, coords):
        pos[nd["id"]] = (c, r)
    n_cols = max(c for c, _ in coords) + 1
    n_rows = max(r for _, r in coords) + 1
    return pos, n_cols, n_rows


def entity_topology_svg(spec, colors=None, where="entity_topology"):
    """Multi-entity relationship topology with nested sub-units and color/dash-coded orthogonal connectors."""
    p = _pal(colors)
    raw_nodes = spec.get("nodes")
    if not isinstance(raw_nodes, list) or not 2 <= len(raw_nodes) <= 8:
        raise TemplateInputError(f"{where}: nodes requires 2..8 items")
    raw_edges = spec.get("edges") or []
    if not isinstance(raw_edges, list) or len(raw_edges) > 16:
        raise TemplateInputError(f"{where}: edges allows 0..16 items")

    nodes: list[dict] = []
    seen: set[str] = set()
    for i, nd in enumerate(raw_nodes):
        if not isinstance(nd, dict) or not nd.get("label"):
            raise TemplateInputError(f"{where}: nodes[{i}].label is required")
        nid = str(nd.get("id") or f"e{i + 1}")
        if nid in seen:
            raise TemplateInputError(f"{where}: duplicate node id {nid!r}")
        seen.add(nid)
        nodes.append({**nd, "id": nid})

    for j, e in enumerate(raw_edges):
        if not isinstance(e, dict) or e.get("from") not in seen or e.get("to") not in seen:
            raise TemplateInputError(f"{where}: edges[{j}] must reference valid node IDs")

    W = max(560, min(1180, int(spec.get("canvas_width") or 1180)))
    has_title = bool(str(spec.get("title") or "").strip())
    hdr_h = 38.0 if has_title else 0.0

    pos, n_cols, n_rows = _auto_grid_positions(nodes)
    # Check if any node has nested children -> slightly taller node box
    has_children = any(isinstance(nd.get("children"), list) and nd["children"] for nd in nodes)

    pad_x = 22.0
    pad_top = hdr_h + (14.0 if n_rows >= 3 else 22.0)
    gap_x = max(76.0, min(176.0, (W - pad_x * 2) * (0.24 if n_cols == 2 else 0.14)))
    cell_w = (W - pad_x * 2 - gap_x * (n_cols - 1)) / n_cols
    card_w = min(296.0, max(160.0, cell_w))
    gap_y = 64.0 if n_rows <= 2 else 36.0
    base_h = 136.0 if (has_children and n_rows <= 2) else (106.0 if n_rows <= 2 else 82.0)

    # Measure custom height per row
    row_h: list[float] = []
    for r in range(n_rows):
        row_nodes = [nd for nd in nodes if pos[nd["id"]][1] == r]
        needs_kids = any(isinstance(nd.get("children"), list) and nd["children"] for nd in row_nodes)
        if n_rows >= 3:
            row_h.append(112.0 if needs_kids else 82.0)
        else:
            row_h.append(max(base_h, 134.0 if needs_kids else 94.0))

    legend_items = spec.get("legend")
    if not isinstance(legend_items, list) or not legend_items:
        # Auto-derive crisp legend from unique (tone, style) combinations in edges
        auto_seen = []
        default_labels = {
            ("neutral", "solid"): "已连通 / 活跃关联",
            ("neutral", "dashed"): "潜在关联（未连通）",
            ("focus", "solid"): "核心新增 / 推荐关联",
            ("focus", "dashed"): "确认待建关联",
            ("risk", "solid"): "重点范围 / 风险活跃链路",
            ("risk", "dashed"): "重点范围潜在链路",
            ("muted", "dashed"): "潜在关联（未连通）",
            ("success", "solid"): "已验证受控链路",
        }
        legend_items = []
        for e in raw_edges:
            key = (str(e.get("tone") or "neutral").lower(), str(e.get("style") or "solid").lower())
            if key not in auto_seen:
                auto_seen.append(key)
                legend_items.append({"tone": key[0], "style": key[1], "label": default_labels.get(key, f"{key[0]} ({key[1]})")})

    leg_h = (38.0 if n_rows >= 3 else 44.0) if legend_items else 14.0
    body_h = sum(row_h) + gap_y * max(0, n_rows - 1)
    H = int(round(pad_top + body_h + (14.0 if n_rows >= 3 else 22.0) + leg_h))

    # Compute node rectangles
    row_y: list[float] = []
    cy_cur = pad_top
    for rh in row_h:
        row_y.append(cy_cur)
        cy_cur += rh + gap_y

    col_step = (W - pad_x * 2 - card_w) / max(1, n_cols - 1) if n_cols > 1 else 0.0
    boxes: dict[str, tuple[float, float, float, float, int, int]] = {}
    for nd in nodes:
        c, r = pos[nd["id"]]
        nx = pad_x + c * col_step
        ny = row_y[r]
        nh = row_h[r]
        boxes[nd["id"]] = (nx, ny, card_w, nh, c, r)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']

    # Outer modern elevated frame
    htone = str(spec.get("header_tone") or "neutral").lower()
    hcol, hsoft, hmid = _tone_triplet(htone, p)
    out.append(f'<rect x="2.5" y="3.5" width="{W - 4}" height="{H - 5}" rx="10" fill="{p["shadow"]}"/>')
    out.append(f'<rect x="0" y="0" width="{W - 4}" height="{H - 5}" rx="10" fill="{p["white"]}" stroke="{hmid if htone != "neutral" else p["border"]}" stroke-width="1.2"/>')
    if has_title:
        out.append(f'<rect x="0" y="0" width="{W - 4}" height="{hdr_h}" rx="10" fill="{hsoft}"/>')
        out.append(f'<rect x="0" y="{hdr_h - 10}" width="{W - 4}" height="10" fill="{hsoft}"/>')
        out.append(f'<line x1="0" y1="{hdr_h}" x2="{W - 4}" y2="{hdr_h}" stroke="{hmid if htone != "neutral" else p["border"]}" stroke-width="1"/>')
        out.append(f'<rect x="0" y="0" width="{W - 4}" height="3.5" rx="2" fill="{hcol}"/>')
        out.append(f'<text x="18" y="24" font-size="13.5" font-weight="700" fill="{hcol}">{_esc(_fit(spec["title"], W - 190, 13.5, True))}</text>')
        if spec.get("status_badge"):
            sb = str(spec["status_badge"]).strip()
            sbw = max(88.0, text_width(sb, 13.0, True) + 24.0)
            out.append(_pill(W - 18 - sbw / 2.0, hdr_h / 2.0, sbw, 24.0, sb, hcol, p["white"], fs=13.0))

    # 1. Draw connectors FIRST (clean color-coded + dash-coded orthogonal/straight edges with pill badges!)
    edge_labels_layer: list[str] = []
    for e in raw_edges:
        ax, ay, aw, ah, ac, ar = boxes[e["from"]]
        bx, by, bw, bh, bc, br = boxes[e["to"]]
        ecol, esoft, emid = _tone_triplet(e.get("tone", "neutral"), p)
        style = str(e.get("style") or "solid").lower()
        dash = ' stroke-dasharray="7 5"' if style == "dashed" else (' stroke-dasharray="2 4"' if style == "dotted" else "")
        bidir = bool(e.get("bidirectional", True))
        sw = 2.6 if style == "solid" else 2.3
        route = str(e.get("route") or "auto").lower()

        acx, acy = ax + aw / 2.0, ay + ah / 2.0
        bcx, bcy = bx + bw / 2.0, by + bh / 2.0

        if ar == br:
            # Same row -> crisp horizontal connector
            left_to_right = bc > ac
            x1 = (ax + aw + 2.0) if left_to_right else (ax - 2.0)
            x2 = (bx - 2.0) if left_to_right else (bx + bw + 2.0)
            y_mid = (acy + bcy) / 2.0
            sx1 = x1 + (7.5 if left_to_right else -7.5) if bidir else x1
            sx2 = x2 + (-7.5 if left_to_right else 7.5)
            out.append(f'<line x1="{sx1:.1f}" y1="{y_mid:.1f}" x2="{sx2:.1f}" y2="{y_mid:.1f}" stroke="{ecol}" stroke-width="{sw}"{dash}/>')
            out.append(_arrow_poly(x2, y_mid, "right" if left_to_right else "left", ecol))
            if bidir:
                out.append(_arrow_poly(x1, y_mid, "left" if left_to_right else "right", ecol))
            lx, ly = (x1 + x2) / 2.0, y_mid - 20.0
        elif ac == bc:
            # Same col -> crisp vertical connector
            top_to_bot = br > ar
            y1 = (ay + ah + 2.0) if top_to_bot else (ay - 2.0)
            y2 = (by - 2.0) if top_to_bot else (by + bh + 2.0)
            x_mid = (acx + bcx) / 2.0
            sy1 = y1 + (7.5 if top_to_bot else -7.5) if bidir else y1
            sy2 = y2 + (-7.5 if top_to_bot else 7.5)
            out.append(f'<line x1="{x_mid:.1f}" y1="{sy1:.1f}" x2="{x_mid:.1f}" y2="{sy2:.1f}" stroke="{ecol}" stroke-width="{sw}"{dash}/>')
            out.append(_arrow_poly(x_mid, y2, "down" if top_to_bot else "up", ecol))
            if bidir:
                out.append(_arrow_poly(x_mid, y1, "up" if top_to_bot else "down", ecol))
            lx, ly = x_mid, (y1 + y2) / 2.0
        else:
            # Cross-row & cross-col -> clean rounded 90-degree orthogonal elbow!
            left_to_right = bc > ac
            top_to_bot = br > ar
            if route == "elbow_v":
                # Exit side of A -> vertical into top/bottom of B
                x1 = (ax + aw + 2.0) if left_to_right else (ax - 2.0)
                y1 = acy
                x2 = bcx
                y2 = (by - 2.0) if top_to_bot else (by + bh + 2.0)
                r_c = min(14.0, abs(x2 - x1) / 2.0, abs(y2 - y1) / 2.0)
                dx_s = 1.0 if x2 > x1 else -1.0
                dy_s = 1.0 if y2 > y1 else -1.0
                sx1 = x1 + dx_s * 7.5 if bidir else x1
                sy2 = y2 - dy_s * 7.5
                d_str = f"M {sx1:.1f} {y1:.1f} L {x2 - dx_s * r_c:.1f} {y1:.1f} Q {x2:.1f} {y1:.1f} {x2:.1f} {y1 + dy_s * r_c:.1f} L {x2:.1f} {sy2:.1f}"
                out.append(f'<path d="{d_str}" fill="none" stroke="{ecol}" stroke-width="{sw}"{dash}/>')
                out.append(_arrow_poly(x2, y2, "down" if top_to_bot else "up", ecol))
                if bidir:
                    out.append(_arrow_poly(x1, y1, "left" if left_to_right else "right", ecol))
                lx, ly = x2, (y1 + y2) / 2.0
            else:
                # Standard Z-elbow: exit side of A -> mid X -> side of B
                x1 = (ax + aw + 2.0) if left_to_right else (ax - 2.0)
                y1 = acy + (ah * 0.22 if top_to_bot else -ah * 0.22)
                x2 = (bx - 2.0) if left_to_right else (bx + bw + 2.0)
                y2 = bcy
                xm = (x1 + x2) / 2.0
                r_c = min(12.0, abs(xm - x1) / 2.0, abs(y2 - y1) / 2.0)
                dx_s = 1.0 if x2 > x1 else -1.0
                dy_s = 1.0 if y2 > y1 else -1.0
                sx1 = x1 + dx_s * 7.5 if bidir else x1
                sx2 = x2 - dx_s * 7.5
                d_str = (
                    f"M {sx1:.1f} {y1:.1f} L {xm - dx_s * r_c:.1f} {y1:.1f} "
                    f"Q {xm:.1f} {y1:.1f} {xm:.1f} {y1 + dy_s * r_c:.1f} "
                    f"L {xm:.1f} {y2 - dy_s * r_c:.1f} "
                    f"Q {xm:.1f} {y2:.1f} {xm + dx_s * r_c:.1f} {y2:.1f} "
                    f"L {sx2:.1f} {y2:.1f}"
                )
                out.append(f'<path d="{d_str}" fill="none" stroke="{ecol}" stroke-width="{sw}"{dash}/>')
                out.append(_arrow_poly(x2, y2, "right" if left_to_right else "left", ecol))
                if bidir:
                    out.append(_arrow_poly(x1, y1, "left" if left_to_right else "right", ecol))
                lx, ly = xm, (y1 + y2) / 2.0

        lbl = str(e.get("label") or "").strip()
        if lbl:
            lw = max(88.0, min(204.0, text_width(lbl, 13.0, True) + 24.0))
            fill_p = esoft if style == "solid" and str(e.get("tone") or "neutral") != "neutral" else p["white"]
            fg_p = ecol if str(e.get("tone") or "neutral") != "neutral" else p["dark"]
            if str(e.get("tone") or "").lower() == "focus" and style == "dashed":
                fill_p, fg_p = p["accent"], p["white"]
            edge_labels_layer.append(_pill(lx, ly, lw, 24.0, _fit(lbl, lw - 14.0, 13.0, True), fill_p, fg_p,
                                           stroke=ecol, sw=1.1, dashed=(style == "dashed" and fill_p == p["white"]), fs=13.0))

    out.extend(edge_labels_layer)

    # 2. Draw modern elevated Entity Cards ON TOP of connectors
    for nd in nodes:
        nx, ny, nw, nh, _, _ = boxes[nd["id"]]
        tone = str(nd.get("tone") or "neutral").lower()
        is_dashed = bool(nd.get("dashed")) or tone == "muted"
        kids = nd.get("children") if isinstance(nd.get("children"), list) else []
        tcol, tsoft, tmid = _tone_triplet(tone, p)

        if tone == "focus":
            out.append(f'<rect x="{nx - 4:.1f}" y="{ny - 4:.1f}" width="{nw + 8:.1f}" height="{nh + 8:.1f}" rx="15" fill="{p["accent_soft"]}"/>')
            out.append(f'<rect x="{nx + 2.5:.1f}" y="{ny + 3.5:.1f}" width="{nw:.1f}" height="{nh:.1f}" rx="12" fill="{p["accent_mid"]}" fill-opacity="0.35"/>')
        elif not is_dashed:
            out.append(f'<rect x="{nx + 2.5:.1f}" y="{ny + 3.5:.1f}" width="{nw:.1f}" height="{nh:.1f}" rx="12" fill="{p["shadow"]}"/>')

        bg_card = p["surface"] if is_dashed else p["white"]
        bd_card = p["accent"] if tone == "focus" else (p["dark"] if tone == "host" else (tmid if is_dashed else p["border"]))
        sw_card = 2.2 if tone == "focus" else (1.8 if tone == "host" else 1.3)
        dash_c = ' stroke-dasharray="6 4"' if is_dashed else ""
        out.append(f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{nw:.1f}" height="{nh:.1f}" rx="12" fill="{bg_card}" stroke="{bd_card}" stroke-width="{sw_card}"{dash_c}/>')

        if tone in {"host", "focus"} or kids:
            hdr_fill = p["accent"] if tone == "focus" else p["header"]
            out.append(f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{nw:.1f}" height="32" rx="11" fill="{hdr_fill}"/>')
            out.append(f'<rect x="{nx:.1f}" y="{ny + 20:.1f}" width="{nw:.1f}" height="12" fill="{hdr_fill}"/>')
            tx_start = nx + 14.0
            if nd.get("icon"):
                out.append(_icon_tag(nd["icon"], nx + 22.0, ny + 16.0, 15.0, p["white"]))
                tx_start = nx + 36.0
            out.append(f'<text x="{tx_start:.1f}" y="{ny + 21.5:.1f}" font-size="15" font-weight="700" fill="{p["white"]}">{_esc(_fit(nd["label"], nw - 32.0, 15, True))}</text>')
            if nd.get("tag"):
                out.append(f'<text x="{nx + nw - 12.0:.1f}" y="{ny + 21.0:.1f}" font-size="13" fill="#DCE8F5" text-anchor="end">{_esc(_fit(nd["tag"], 108.0, 13))}</text>')

            if kids:
                k_list = kids[:4]
                k_gap = 8.0
                kw = (nw - 24.0 - k_gap * (len(k_list) - 1)) / len(k_list)
                ky = ny + (38.0 if nh <= 116.0 else 42.0)
                kh = (44.0 if nh <= 116.0 else 48.0) if nd.get("subtitle") else min(62.0, nh - (46.0 if nh <= 116.0 else 52.0))
                for ki, kobj in enumerate(k_list):
                    if isinstance(kobj, str):
                        kobj = {"label": kobj}
                    kx = nx + 12.0 + ki * (kw + k_gap)
                    kc, ksoft, kmid = _tone_triplet(kobj.get("tone", "neutral"), p)
                    kdash = ' stroke-dasharray="4 3"' if kobj.get("dashed") else ""
                    kfill = ksoft if str(kobj.get("tone") or "neutral") != "neutral" else p["surface"]
                    out.append(f'<rect x="{kx:.1f}" y="{ky:.1f}" width="{kw:.1f}" height="{kh:.1f}" rx="7" fill="{kfill}" stroke="{kc if kobj.get("dashed") else kmid}" stroke-width="1.3"{kdash}/>')
                    klbl = _fit(kobj.get("label", ""), kw - 10.0, 13.0, True)
                    if kobj.get("sublabel"):
                        out.append(f'<text x="{kx + kw / 2:.1f}" y="{ky + kh * 0.42:.1f}" font-size="13" font-weight="700" fill="{kc if str(kobj.get("tone") or "neutral") != "neutral" else p["ink"]}" text-anchor="middle">{_esc(klbl)}</text>')
                        out.append(f'<text x="{kx + kw / 2:.1f}" y="{ky + kh * 0.78:.1f}" font-size="13" fill="{p["muted"]}" text-anchor="middle">{_esc(_fit(kobj["sublabel"], kw - 8.0, 13))}</text>')
                    else:
                        out.append(f'<text x="{kx + kw / 2:.1f}" y="{ky + kh / 2 + 4.5:.1f}" font-size="13" font-weight="700" fill="{p["ink"]}" text-anchor="middle">{_esc(klbl)}</text>')
                if nd.get("subtitle"):
                    out.append(f'<text x="{nx + nw / 2:.1f}" y="{ny + nh - 12.0:.1f}" font-size="13" fill="{p["muted"]}" text-anchor="middle">{_esc(_fit(nd["subtitle"], nw - 20.0, 13))}</text>')
            else:
                if nd.get("subtitle"):
                    out.append(f'<text x="{nx + nw / 2:.1f}" y="{ny + 56.0:.1f}" font-size="13.5" font-weight="700" fill="{p["accent"] if tone == "focus" else p["ink"]}" text-anchor="middle">{_esc(_fit(nd["subtitle"], nw - 20.0, 13.5, True))}</text>')
                if nd.get("detail"):
                    out.append(f'<text x="{nx + nw / 2:.1f}" y="{ny + 76.0:.1f}" font-size="13" fill="{p["muted"]}" text-anchor="middle">{_esc(_fit(nd["detail"], nw - 20.0, 13))}</text>')
        else:
            # Standard clean elevated partner card with thin top accent bar + icon circle badge
            if not is_dashed:
                out.append(f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{nw:.1f}" height="4" rx="2" fill="{tcol}"/>')
            ty_hdr = ny + 32.0
            if nd.get("icon"):
                out.append(_icon_tag(nd["icon"], nx + 26.0, ty_hdr - 4.0, 15.0, tcol, badge_fill=tsoft))
                out.append(f'<text x="{nx + 48.0:.1f}" y="{ty_hdr + 2.0:.1f}" font-size="15.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(nd["label"], nw - 60.0, 15.5, True))}</text>')
            else:
                out.append(f'<text x="{nx + 16.0:.1f}" y="{ty_hdr + 2.0:.1f}" font-size="15.5" font-weight="700" fill="{p["ink"]}">{_esc(_fit(nd["label"], nw - 32.0, 15.5, True))}</text>')
            if nd.get("subtitle"):
                out.append(f'<text x="{nx + 16.0:.1f}" y="{ny + 62.0:.1f}" font-size="13" fill="{p["muted"]}">{_esc(_fit(nd["subtitle"], nw - 32.0, 13.0))}</text>')
            if nd.get("detail"):
                out.append(f'<text x="{nx + 16.0:.1f}" y="{ny + 81.0:.1f}" font-size="13" fill="{p["light_muted"]}">{_esc(_fit(nd["detail"], nw - 32.0, 13.0))}</text>')

    # 3. Clean Bottom Legend Strip
    if legend_items:
        ly_line = H - leg_h - 3.0
        ly_mid = ly_line + 21.0
        out.append(f'<line x1="18" y1="{ly_line:.1f}" x2="{W - 22}" y2="{ly_line:.1f}" stroke="{p["border"]}" stroke-width="1"/>')
        lx = 24.0
        for item in legend_items[:4]:
            lc, _, _ = _tone_triplet(item.get("tone", "neutral"), p)
            st = str(item.get("style") or "solid").lower()
            ldash = ' stroke-dasharray="5 3"' if st == "dashed" else (' stroke-dasharray="2 3"' if st == "dotted" else "")
            out.append(f'<line x1="{lx:.1f}" y1="{ly_mid:.1f}" x2="{lx + 30.0:.1f}" y2="{ly_mid:.1f}" stroke="{lc}" stroke-width="2.4"{ldash}/>')
            out.append(_arrow_poly(lx + 36.0, ly_mid, "right", lc, size=5.8))
            lbl = str(item.get("label") or "")
            out.append(f'<text x="{lx + 44.0:.1f}" y="{ly_mid + 4.0:.1f}" font-size="13" font-weight="{"700" if str(item.get("tone") or "") in {"focus", "risk"} else "400"}" fill="{lc if str(item.get("tone") or "") in {"focus", "risk"} else p["dark"]}">{_esc(lbl)}</text>')
            lx += 58.0 + text_width(lbl, 13.0, True)
            if lx > W - 120:
                break

    out.append("</svg>")
    return "\n".join(out), W, H


# ============================================================================
# 2. dimension_compare (多维多对象对比图: 顶部对象卡片 + 维度行 + 5点评分/状态徽标)
# ============================================================================

DIMENSION_TABLE_STYLES = frozenset({"full_grid_white", "bottom_rule_white", "booktabs_academic", "borderless_clean"})


def dimension_compare_svg(spec, colors=None, where="dimension_compare"):
    """Multi-entity x multi-dimension visual comparison matrix with elevated entity headers, 5-dot scores, and badges."""
    from presentation_ui_topologies_ext import _diagram_breaker

    p = _pal(colors)
    target = joint_height(spec, where)
    measure = _panel_measure()
    lines_for = _diagram_breaker(measure, reflow=True)
    entities = spec.get("entities")
    dimensions = spec.get("dimensions") or spec.get("rows")
    if not isinstance(entities, list) or not 2 <= len(entities) <= 5:
        raise TemplateInputError(f"{where}: entities requires 2..5 items")
    if not isinstance(dimensions, list) or not 2 <= len(dimensions) <= 7:
        raise TemplateInputError(f"{where}: dimensions requires 2..7 items")

    n_ent = len(entities)
    n_dims = len(dimensions)
    W = _width(spec, min_w=320)
    avail_h = float(spec.get("_max_height") or 0.0)
    dim_w = max(148.0, min(204.0, W * 0.18))
    col_gap = 12.0
    col_w = (W - dim_w - col_gap * n_ent) / n_ent

    # Issue #6: On standalone spacious slides (<=5 entities x <=4 dims under report-14pt),
    # adapt typography up to 16..18px (= 12..13.5pt in PPTX XML after 0.75x scaling) and fill
    # vertical rhythm cleanly instead of leaving >30% empty bottom void with 9.7pt text.
    in_slide_slot = ("_slot_width" in spec) or ("_max_height" in spec) or bool(spec.get("_standalone_focal"))
    spacious_eligible = (
        target is None
        and in_slide_slot
        and n_ent <= 5
        and n_dims <= 4
        and (avail_h >= 340.0 or (avail_h == 0.0 and W >= 960.0))
    )
    scale_candidates = (
        [
            # (cell_fs, dim_fs, title_fs, sub_fs, tag_fs, max_cell_lines, base_hdr_h, base_row_h)
            (16.0 if col_w < 200 else 16.5, 16.0 if col_w < 200 else 16.5, 17.5 if col_w < 200 else 18.0, 14.0 if col_w < 200 else 14.5, 14.0 if col_w < 200 else 14.5, 3, 84.0, 74.0),
            (15.0, 15.0, 16.5, 13.5, 13.5, 3, 80.0, 64.0),
            (13.0, 13.5, 15.0, 13.0, 13.0, 2, 74.0, 52.0),
        ]
        if spacious_eligible
        else [(13.0, 13.5, 15.0, 13.0, 13.0, 2, 74.0, 52.0 if n_dims <= 5 else 44.0)]
    )

    chosen_layout = None
    last_err = None
    for cand in scale_candidates:
        cell_fs, dim_fs, title_fs, sub_fs, tag_fs, max_cell_lines, base_hdr_h, base_row_h = cand
        line_step = 18.0 if cell_fs <= 13.0 else round(cell_fs * 1.38, 1)
        dim_step = 18.0 if dim_fs <= 13.5 else round(dim_fs * 1.35, 1)
        title_step = 22.0 if title_fs <= 15.0 else round(title_fs * 1.35, 1)
        # Keep status pills at canonical 22px height (rx=11) so pill-to-text vertical clearance & visual proportions stay consistent
        pill_h = 22.0
        tag_fs = min(tag_fs, 13.5)
        try:
            headers = []
            header_min = 0.0
            for i, ent in enumerate(entities):
                name = (ent.get("name") or ent.get("label") or "").strip() if isinstance(ent, dict) else ""
                if not name:
                    raise TemplateInputError(f"{where}: entities[{i}].name is required")
                field = f"{where}.entities[{i}]"
                tag = str(ent.get("tag") or ent.get("badge") or "").strip()
                tw = max(min(104.0, text_width(tag, tag_fs, True) + 18.0), measure(tag, tag_fs, True) + 10.0) if tag else 0.0
                if tag:
                    _cell_label(tag, tw - 10.0, tag_fs, True, measure, field + ".tag")
                avail = col_w - (44 if ent.get("icon") else 14) - (tw + 22 if tag else 14)
                title = lines_for(name, title_fs, avail, 2, field + ".name", True)
                sub = _cell_label(ent.get("subtitle"), col_w - 28, sub_fs, False, measure, field + ".subtitle")
                title_y = (35 if len(title) == 1 else 28) if title_fs >= 16.5 else (33 if len(title) == 1 else 26)
                sub_y = max((64 if title_fs >= 16.5 else (60 if target else 58)), title_y + (len(title) - 1) * title_step + max(24, int(round(title_fs * 1.5))))
                header_min = max(header_min, sub_y + (10 if title_fs >= 16.5 else 8) if sub else title_y + (len(title) - 1) * title_step + 14)
                headers.append((title, title_y, tag, tw, sub, sub_y))
            hdr_h_cand = max(base_hdr_h, header_min)

            # Target row floor expands gently when spacious standalone vertical slot exists
            row_floor = base_row_h
            if spacious_eligible and avail_h >= 340.0 and cell_fs >= 15.0:
                target_row_h = (avail_h - hdr_h_cand - 34.0) / max(1, n_dims)
                row_floor = max(base_row_h, min(110.0, round(target_row_h, 1)))

            rows_parsed = []
            bands = [(1, hdr_h_cand, header_min)]
            for r_idx, dim in enumerate(dimensions):
                dim_lbl = (dim.get("label") or dim.get("dimension") or "").strip() if isinstance(dim, dict) else ""
                if not dim_lbl:
                    raise TemplateInputError(f"{where}: dimensions[{r_idx}].label is required")
                cells = dim.get("cells")
                if not isinstance(cells, list) or len(cells) != n_ent:
                    raise TemplateInputError(f"{where}: dimensions[{r_idx}].cells must match entities length ({n_ent})")
                parsed_cells = []
                field = f"{where}.dimensions[{r_idx}]"
                dim_lines = lines_for(dim_lbl, dim_fs, dim_w - 22.0, 2, field + ".label", True)
                content_floor = math.ceil(1.4 * dim_fs) * len(dim_lines)
                max_ch = row_floor
                for c_idx, cell in enumerate(cells):
                    obj = cell if isinstance(cell, dict) else {"text": cell}
                    tag = _panel_text(obj.get("tag"))
                    txt = _panel_text(obj.get("text"))
                    score = obj.get("score")
                    has_score = (isinstance(score, (int, float)) and not isinstance(score, bool)
                                 and 0 <= score <= 5 and int(score) == score)
                    cell_field = f"{field}.cells[{c_idx}]"
                    if score is not None and not has_score:
                        raise TemplateInputError(f"{cell_field}.score must be a whole number from 0 to 5 for a five-dot scale")
                    pw = 0.0
                    if tag:
                        pw = min(col_w - 24.0, max(text_width(tag, tag_fs, True) + 18.0, measure(tag, tag_fs, True) + 10.0))
                        _cell_label(tag, pw - 10.0, tag_fs, True, measure, cell_field + ".tag")
                    if has_score and col_w < 14 + 5 * 13 + 12 + (pw + 12 if tag else 0):
                        raise TemplateInputError(f"{cell_field}: cannot fit score and tag")
                    lines = lines_for(txt, cell_fs, col_w - 24.0, max_cell_lines, cell_field) if txt else []
                    marker_h = pill_h if tag else (10.0 if has_score else 0.0)
                    # Reserve >= 10px clean vertical gap between pill bottom and first text line top
                    gap_after_marker = (11.0 if cell_fs >= 15.0 else 10.0) if (marker_h and lines) else 0.0
                    glyphs = marker_h + gap_after_marker + len(lines) * line_step
                    content_floor = max(content_floor, glyphs)
                    need_h = 16.0 + ((marker_h + 14.0 if cell_fs >= 15.0 else 36.0) if (tag or has_score) else 0.0) + len(lines) * line_step + (12.0 if cell_fs >= 15.0 else 10.0)
                    max_ch = max(max_ch, need_h)
                    parsed_cells.append((obj, tag, pw, has_score, float(score) if has_score else 0.0, lines, marker_h, glyphs))
                rows_parsed.append((dim_lines, parsed_cells))
                bands.append((1, max_ch, content_floor + 12.0))

            tot_h_est = hdr_h_cand + 12.0 + sum(b[1] for b in bands[1:]) + 14.0
            if spacious_eligible and avail_h >= 340.0 and tot_h_est > avail_h + 8.0 and cand != scale_candidates[-1]:
                continue
            chosen_layout = (cell_fs, dim_fs, title_fs, sub_fs, tag_fs, line_step, dim_step, title_step, pill_h, headers, rows_parsed, bands)
            break
        except TemplateInputError as exc:
            last_err = exc
            if cand == scale_candidates[-1]:
                raise
    if chosen_layout is None:
        raise last_err or TemplateInputError(f"{where}: unable to fit dimension_compare")

    cell_fs, dim_fs, title_fs, sub_fs, tag_fs, line_step, dim_step, title_step, pill_h, headers, rows_parsed, bands = chosen_layout
    hdr_h, *heights = (_fit_bands(bands, target - 12 - 14, where) if target
                       else [natural for _, natural, _ in bands])
    body_h = sum(heights)
    H = int(round(hdr_h + 12.0 + body_h + 14.0))

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']

    # Corner label
    corner = str(spec.get("corner_label") or spec.get("dimension_header") or "对比维度")
    corner = _cell_label(corner, dim_w - 16, dim_fs, True, measure, f"{where}.corner_label")
    out.append(f'<rect x="0" y="12" width="{dim_w:.1f}" height="{hdr_h - 12:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>')
    out.append(f'<text x="{dim_w / 2:.1f}" y="{12 + (hdr_h - 12) / 2 + dim_fs * 0.36:.1f}" font-size="{dim_fs:g}" font-weight="700" fill="{p["dark"]}" text-anchor="middle">{_esc(corner)}</text>')

    # Column backgrounds (subtle blue wash for focus entity) + Elevated Entity Header Cards
    ent_x = [dim_w + col_gap + i * (col_w + col_gap) for i in range(n_ent)]
    for i, ent in enumerate(entities):
        title, title_y, tag_str, tw, subtitle, sub_y = headers[i]
        ex = ent_x[i]
        tone = str(ent.get("tone") or ent.get("header_tone") or "neutral").lower()
        tcol, tsoft, tmid = _tone_triplet(tone, p)
        if tone == "focus":
            # Align focus column frame tightly with rendered body cells (y=hdr_h+8 .. hdr_h+12+body_h-2) to avoid double bottom borders
            out.append(f'<rect x="{ex:.1f}" y="{hdr_h + 8:.1f}" width="{col_w:.1f}" height="{body_h + 2:.1f}" rx="8" fill="{p["accent_soft"]}" fill-opacity="0.45" stroke="{p["accent_mid"]}" stroke-width="1.2"/>')
        shadow_w = min(col_w, W - ex - 2)
        out.append(f'<rect x="{ex + 2:.1f}" y="3" width="{shadow_w:.1f}" height="{hdr_h:.1f}" rx="9" fill="{p["shadow"]}"/>')
        out.append(f'<rect x="{ex:.1f}" y="0" width="{col_w:.1f}" height="{hdr_h:.1f}" rx="9" fill="{p["white"]}" stroke="{tcol if tone != "neutral" else p["border"]}" stroke-width="{"1.8" if tone != "neutral" else "1.1"}"/>')
        out.append(f'<rect x="{ex:.1f}" y="0" width="{col_w:.1f}" height="4.5" rx="2" fill="{tcol}"/>')
        if ent.get("icon"):
            out.append(_icon_tag(ent["icon"], ex + 24.0, 28.0, 15.0, tcol, badge_fill=tsoft))
            tx = ex + 44.0
        else:
            tx = ex + 14.0
        for k, line in enumerate(title):
            out.append(f'<text x="{tx:.1f}" y="{title_y + k * title_step:.1f}" font-size="{title_fs:g}" font-weight="700" fill="{tcol if tone == "focus" else p["ink"]}">{_esc(line)}</text>')
        if tag_str:
            out.append(_pill(ex + col_w - 10.0 - tw / 2.0, 27.0, tw, pill_h, tag_str,
                             tcol if tone == "focus" else tsoft, p["white"] if tone == "focus" else tcol, fs=tag_fs))
        if subtitle:
            out.append(f'<text x="{ex + 14.0:.1f}" y="{sub_y:.1f}" font-size="{sub_fs:g}" fill="{p["muted"]}">{_esc(subtitle)}</text>')

    # Dimension Rows
    y = hdr_h + 12.0
    for r_idx, (dim_lines, parsed_cells) in enumerate(rows_parsed):
        rh = heights[r_idx]
        row_bg = p["white"] if r_idx % 2 == 0 else "#FAFBFD"
        # Left dimension label cell
        out.append(f'<rect x="0" y="{y:.1f}" width="{dim_w:.1f}" height="{rh - 4:.1f}" rx="6" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="0.9"/>')
        dty = y + (rh - 4.0) / 2.0 - (len(dim_lines) - 1) * (dim_step / 2.0) + dim_fs * 0.34
        for dl in dim_lines:
            out.append(f'<text x="12" y="{dty:.1f}" font-size="{dim_fs:g}" font-weight="700" fill="{p["dark"]}">{_esc(dl)}</text>')
            dty += dim_step

        # Entity value cells
        tstyle = str(spec.get("table_style") or spec.get("style_variant") or "").strip().lower()
        is_last_row = (r_idx == len(rows_parsed) - 1)
        for c_idx, (obj, tag, pw, has_score, score_val, lines, marker_h, glyphs) in enumerate(parsed_cells):
            ex = ent_x[c_idx]
            ctone = str(obj.get("tone") or "neutral").lower()
            ccol, csoft, cmid = _tone_triplet(ctone, p)
            is_ent_focus = str(entities[c_idx].get("tone") or "").lower() == "focus"
            cell_fill = p["white"] if (is_ent_focus or tstyle in DIMENSION_TABLE_STYLES) else row_bg
            if tstyle == "full_grid_white":
                out.append(f'<rect x="{ex:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{rh - 4:.1f}" fill="{cell_fill}" stroke="{p["ink"]}" stroke-width="1.1"/>')
            elif tstyle in {"bottom_rule_white", "booktabs_academic"}:
                if is_ent_focus:
                    out.append(f'<rect x="{ex + 2.0:.1f}" y="{y:.1f}" width="{col_w - 4.0:.1f}" height="{rh - 4:.1f}" fill="{cell_fill}"/>')
                else:
                    out.append(f'<rect x="{ex:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{rh - 4:.1f}" fill="{cell_fill}"/>')
                # Issue #6: Suppress dark bottom rule on last row inside a blue focus column so it never double-stacks on the focus frame
                if not (is_ent_focus and is_last_row):
                    bw = 1.6 if (tstyle == "booktabs_academic" and is_last_row) else 1.0
                    rx0 = ex + 2.0 if is_ent_focus else ex
                    rx1 = ex + col_w - 2.0 if is_ent_focus else ex + col_w
                    out.append(f'<line x1="{rx0:.1f}" y1="{y + rh - 4:.1f}" x2="{rx1:.1f}" y2="{y + rh - 4:.1f}" stroke="{p["ink"]}" stroke-width="{bw}"/>')
            elif tstyle == "borderless_clean":
                out.append(f'<rect x="{ex + (2.0 if is_ent_focus else 0.0):.1f}" y="{y:.1f}" width="{col_w - (4.0 if is_ent_focus else 0.0):.1f}" height="{rh - 4:.1f}" fill="{cell_fill}"/>')
            else:
                if is_ent_focus:
                    # Inset slightly inside focus frame and avoid double bottom stroke on last row
                    stroke_c = cmid if ctone != "neutral" else ("none" if is_last_row else p["border"])
                    out.append(f'<rect x="{ex + 2.5:.1f}" y="{y:.1f}" width="{col_w - 5.0:.1f}" height="{rh - 5:.1f}" rx="5" fill="{cell_fill}" stroke="{stroke_c}" stroke-width="{"1.1" if stroke_c != "none" else "0"}"/>')
                else:
                    out.append(f'<rect x="{ex:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{rh - 4:.1f}" rx="6" fill="{cell_fill}" stroke="{cmid if ctone != "neutral" else p["border"]}" stroke-width="{"1.2" if ctone != "neutral" else "0.8"}"/>')

            cy = y + 14.0
            content_top = y + (rh - 4.0 - glyphs) / 2.0
            if tag or has_score:
                if target or cell_fs >= 15.0:
                    cy = content_top + marker_h / 2.0 - 5.0
                if tag:
                    out.append(_pill(ex + 12.0 + pw / 2.0, cy + 5.0, pw, pill_h, tag,
                                     csoft, ccol, stroke=cmid, sw=0.8, fs=tag_fs))
                if has_score:
                    filled = int(score_val)
                    dx0 = ex + col_w - 14.0 - 5 * 13.0
                    for d_i in range(5):
                        dc = (p["accent"] if (is_ent_focus or ctone == "focus") else (p["risk"] if ctone == "risk" else p["dark"])) if d_i < filled else "#DCE3EA"
                        out.append(f'<circle cx="{dx0 + d_i * 13.0 + 5.0:.1f}" cy="{cy + 5.0:.1f}" r="4.5" fill="{dc}"/>')
                # Reserve >=10px clean vertical clearance between pill bottom and text top
                cy += pill_h + 12.0 + (cell_fs - 13.0) * 0.75
            else:
                cy = y + (rh - 4.0) / 2.0 - (len(lines) - 1) * (line_step / 2.0) + cell_fs * 0.28
            if target:
                cy = content_top + (marker_h + 11.0 if marker_h else 0.0) + cell_fs * 0.92 - 3.0

            for ln in lines:
                out.append(f'<text x="{ex + 12.0:.1f}" y="{cy + 3.0:.1f}" font-size="{cell_fs:g}" fill="{p["ink"]}">{_esc(ln)}</text>')
                cy += line_step
        y += rh

    out.append("</svg>")
    return "\n".join(out), W, H


# ============================================================================
# 3. relationship_matrix (多事物两两关联/依赖矩阵: 行×列语义状态胶囊 + 对角线自反处理 + 图例)
# ============================================================================

def relationship_matrix_svg(spec, colors=None, where="relationship_matrix"):
    """Cross-entity association / dependency / RACI matrix (2-6 rows x 2-6 columns) with semantic status pills."""
    p = _pal(colors)
    rows = spec.get("rows")
    cols = spec.get("columns")
    cells = spec.get("cells")
    if not isinstance(rows, list) or not 2 <= len(rows) <= 6:
        raise TemplateInputError(f"{where}: rows requires 2..6 items")
    if not isinstance(cols, list) or not 2 <= len(cols) <= 6:
        raise TemplateInputError(f"{where}: columns requires 2..6 items")
    if not isinstance(cells, list) or len(cells) != len(rows):
        raise TemplateInputError(f"{where}: cells must have {len(rows)} rows")

    n_r, n_c = len(rows), len(cols)
    W = max(560, min(1180, int(spec.get("canvas_width") or 1180)))
    row_hdr_w = max(144.0, min(210.0, W * 0.19))
    col_w = (W - row_hdr_w - 4.0) / n_c
    hdr_h = 48.0
    row_h = 56.0 if n_r <= 5 else 48.0
    legend = spec.get("legend") if isinstance(spec.get("legend"), list) else []
    leg_h = 40.0 if legend else 10.0
    H = int(round(hdr_h + n_r * row_h + leg_h + 10.0))

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']
    out.append(f'<rect x="2" y="3" width="{W - 4}" height="{H - 6}" rx="10" fill="{p["shadow"]}"/>')
    out.append(f'<rect x="0" y="0" width="{W - 4}" height="{H - 6}" rx="10" fill="{p["white"]}" stroke="{p["border"]}" stroke-width="1.2"/>')

    # Top Header Bar
    corner = str(spec.get("corner_label") or "主体 / 关联对象")
    out.append(f'<rect x="0" y="0" width="{row_hdr_w:.1f}" height="{hdr_h:.1f}" rx="8" fill="{p["header"]}"/>')
    out.append(f'<rect x="{row_hdr_w - 8:.1f}" y="0" width="8" height="{hdr_h:.1f}" fill="{p["header"]}"/>')
    out.append(f'<rect x="0" y="{hdr_h - 8:.1f}" width="{row_hdr_w:.1f}" height="8" fill="{p["header"]}"/>')
    out.append(f'<text x="{row_hdr_w / 2:.1f}" y="{hdr_h / 2 + 5:.1f}" font-size="13.5" font-weight="700" fill="{p["white"]}" text-anchor="middle">{_esc(_fit(corner, row_hdr_w - 16, 13.5, True))}</text>')

    for ci, col in enumerate(cols):
        cobj = col if isinstance(col, dict) else {"label": str(col)}
        cx0 = row_hdr_w + ci * col_w
        ctone = str(cobj.get("tone") or "neutral").lower()
        cbg = p["accent"] if ctone == "focus" else (p["header"] if ci % 2 == 0 else "#33414E")
        out.append(f'<rect x="{cx0 + 1:.1f}" y="0" width="{col_w - 1:.1f}" height="{hdr_h:.1f}" fill="{cbg}"/>')
        clbl = _fit(cobj.get("label", ""), col_w - 16.0, 14.0, True)
        if cobj.get("sublabel"):
            out.append(f'<text x="{cx0 + col_w / 2:.1f}" y="20" font-size="13.5" font-weight="700" fill="{p["white"]}" text-anchor="middle">{_esc(clbl)}</text>')
            out.append(f'<text x="{cx0 + col_w / 2:.1f}" y="38" font-size="13" fill="#CBD5E1" text-anchor="middle">{_esc(_fit(cobj["sublabel"], col_w - 14.0, 13.0))}</text>')
        else:
            out.append(f'<text x="{cx0 + col_w / 2:.1f}" y="{hdr_h / 2 + 5:.1f}" font-size="14" font-weight="700" fill="{p["white"]}" text-anchor="middle">{_esc(clbl)}</text>')

    # Matrix Rows & Cells
    for ri, row in enumerate(rows):
        if not isinstance(cells[ri], list) or len(cells[ri]) != n_c:
            raise TemplateInputError(f"{where}: cells[{ri}] must have {n_c} items")
        robj = row if isinstance(row, dict) else {"label": str(row)}
        ry = hdr_h + ri * row_h
        rtone = str(robj.get("tone") or "neutral").lower()
        rcol, rsoft, _ = _tone_triplet(rtone, p)

        # Row Header
        out.append(f'<rect x="0" y="{ry:.1f}" width="{row_hdr_w:.1f}" height="{row_h:.1f}" fill="{rsoft if rtone != "neutral" else p["surface"]}" stroke="{p["border"]}" stroke-width="0.8"/>')
        out.append(f'<rect x="0" y="{ry:.1f}" width="4.5" height="{row_h:.1f}" fill="{rcol}"/>')
        rlbl = _fit(robj.get("label", ""), row_hdr_w - 22.0, 14.0, True)
        if robj.get("sublabel"):
            out.append(f'<text x="14" y="{ry + row_h * 0.42:.1f}" font-size="13.5" font-weight="700" fill="{rcol if rtone != "neutral" else p["ink"]}">{_esc(rlbl)}</text>')
            out.append(f'<text x="14" y="{ry + row_h * 0.76:.1f}" font-size="13" fill="{p["muted"]}">{_esc(_fit(robj["sublabel"], row_hdr_w - 22.0, 13.0))}</text>')
        else:
            out.append(f'<text x="14" y="{ry + row_h / 2 + 5:.1f}" font-size="14" font-weight="700" fill="{rcol if rtone != "neutral" else p["ink"]}">{_esc(rlbl)}</text>')

        # Cells
        for ci, cell in enumerate(cells[ri]):
            cx0 = row_hdr_w + ci * col_w
            cobj = cell if isinstance(cell, dict) else {"label": str(cell)}
            ctone = str(cobj.get("tone") or "neutral").lower()
            cstyle = str(cobj.get("style") or "solid").lower()
            clbl = str(cobj.get("label") or "—").strip()

            cell_bg = "#F1F5F9" if ctone == "self" else (p["white"] if ri % 2 == 0 else "#FAFBFD")
            out.append(f'<rect x="{cx0:.1f}" y="{ry:.1f}" width="{col_w:.1f}" height="{row_h:.1f}" fill="{cell_bg}" stroke="{p["border"]}" stroke-width="0.8"/>')

            if ctone == "self" or clbl in {"—", "-", ""}:
                out.append(f'<text x="{cx0 + col_w / 2:.1f}" y="{ry + row_h / 2 + 4.5:.1f}" font-size="14" fill="{p["light_muted"]}" text-anchor="middle">—</text>')
            else:
                fg, soft, mid = _tone_triplet(ctone, p)
                pw = min(col_w - 16.0, max(66.0, text_width(clbl, 13.0, True) + 22.0))
                fill_p = p["white"] if cstyle == "dashed" else soft
                out.append(_pill(cx0 + col_w / 2.0, ry + row_h / 2.0, pw, 26.0, _fit(clbl, pw - 12.0, 13.0, True),
                                 fill_p, fg, stroke=fg if ctone in {"focus", "risk", "success"} else mid,
                                 sw=1.1, dashed=(cstyle == "dashed"), fs=13.0))

    if legend:
        ly_mid = hdr_h + n_r * row_h + 22.0
        lx = 18.0
        for item in legend[:5]:
            fg, soft, mid = _tone_triplet(item.get("tone", "neutral"), p)
            lbl = str(item.get("label") or "")
            out.append(f'<rect x="{lx:.1f}" y="{ly_mid - 7:.1f}" width="18" height="14" rx="4" fill="{soft}" stroke="{fg if str(item.get("tone") or "") != "neutral" else mid}" stroke-width="1"/>')
            out.append(f'<text x="{lx + 24.0:.1f}" y="{ly_mid + 4.0:.1f}" font-size="13" fill="{p["dark"]}">{_esc(lbl)}</text>')
            lx += 42.0 + text_width(lbl, 13.0)
            if lx > W - 100:
                break

    out.append("</svg>")
    return "\n".join(out), W, H


# ============================================================================
# 4. form_template (原生可编辑申请表 / 审批单模板: 真实单据样式照搬)
# ============================================================================

def _form_checkbox(x: float, y: float, size: float, stroke: str, sw: float = 1.3) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="1.5" fill="#FFFFFF" stroke="{stroke}" stroke-width="{sw:.1f}"/>'


def form_template_svg(spec, colors=None, where="form_template"):
    """Render an authentic enterprise application / approval form card in native htr-svg-editable-0.2 SVG.

    Designed for verbatim executable artifacts (Feishu Approval / ITSM forms, sign-off sheets, checklists)
    that must preserve exact fields, checkboxes, embedded tables, and calibration callouts rather than
    being over-abstracted into generic conceptual diagrams.
    """
    p = _pal(colors)
    title = str(spec.get("form_title") or spec.get("title") or "").strip()
    if not title:
        raise TemplateInputError(f"{where}: form_title is required")
    sections = spec.get("sections")
    if not isinstance(sections, list) or not 1 <= len(sections) <= 10:
        raise TemplateInputError(f"{where}: sections requires 1..10 items")

    W = max(720, min(1180, int(spec.get("canvas_width") or 1180)))
    columns = int(spec.get("columns") or 2)
    if columns not in (1, 2):
        raise TemplateInputError(f"{where}: columns must be 1 or 2")
    badge = str(spec.get("badge") or "").strip()
    icon = str(spec.get("icon") or "document").strip()
    pad_x = 16.0
    col_gap = 24.0
    fs_body = 13.5
    fs_small = 13.0

    # Split sections across columns
    left_secs, right_secs = [], []
    if columns == 1:
        left_secs = list(sections)
    else:
        for idx_s, sec in enumerate(sections):
            if not isinstance(sec, dict):
                raise TemplateInputError(f"{where}.sections[{idx_s}]: must be an object")
            col_hint = str(sec.get("column") or "").strip().lower()
            if col_hint == "right":
                right_secs.append(sec)
            elif col_hint == "left":
                left_secs.append(sec)
            elif idx_s < (len(sections) + 1) // 2:
                left_secs.append(sec)
            else:
                right_secs.append(sec)
        if not left_secs or not right_secs:
            mid = max(1, (len(sections) + 1) // 2)
            left_secs, right_secs = list(sections[:mid]), list(sections[mid:])

    left_ratio = float(spec.get("left_ratio") or 0.515)
    left_ratio = max(0.38, min(0.62, left_ratio))
    if columns == 1:
        col_specs = [(pad_x, W - 2 * pad_x, left_secs)]
        div_x = None
    else:
        usable = W - 2 * pad_x - col_gap
        lw = round(usable * left_ratio, 1)
        rw = round(usable - lw, 1)
        col_specs = [(pad_x, lw, left_secs), (pad_x + lw + col_gap, rw, right_secs)]
        div_x = pad_x + lw + col_gap / 2.0

    footer_note = str(spec.get("footer_note") or "").strip()

    def _layout_metrics(compact: bool) -> dict:
        if compact:
            return {
                "hdr_h": 38.0, "top_pad": 8.0, "sec_hdr_h": 23.0, "sec_gap": 6.0,
                "sec_after": 4.0, "item_gap": 4.0, "field_h": 28.0, "cb_box_h": 28.0,
                "cb_plain_h": 22.0, "opt_h": 31.0, "ta_lbl_h": 20.0, "ta_cap": 38.0,
                "tbl_hdr_h": 26.0, "tbl_row_h": 30.0, "tbl_sub_h": 39.0,
                "foot_h": 28.0, "bot_pad": 10.0,
            }
        return {
            "hdr_h": 44.0, "top_pad": 12.0, "sec_hdr_h": 26.0, "sec_gap": 10.0,
            "sec_after": 6.0, "item_gap": 6.0, "field_h": 32.0, "cb_box_h": 34.0,
            "cb_plain_h": 26.0, "opt_h": 36.0, "ta_lbl_h": 24.0, "ta_cap": 999.0,
            "tbl_hdr_h": 30.0, "tbl_row_h": 36.0, "tbl_sub_h": 44.0,
            "foot_h": 34.0, "bot_pad": 16.0,
        }

    def _estimate_item_h(it: dict, m: dict) -> float:
        kind = str(it.get("kind") or "checkboxes").strip().lower()
        if kind == "fields":
            return m["field_h"]
        if kind == "checkboxes":
            return m["cb_box_h"] if it.get("boxed") or it.get("label") else m["cb_plain_h"]
        if kind == "option_bar":
            return m["opt_h"]
        if kind == "textarea":
            return m["ta_lbl_h"] + min(float(it.get("height") or 50.0), m["ta_cap"])
        if kind == "table":
            rows = it.get("rows") or []
            rh = m["tbl_hdr_h"]
            for row in rows:
                has_sub = any(isinstance(c, dict) and c.get("sub") for c in (row if isinstance(row, list) else []))
                rh += m["tbl_sub_h"] if has_sub else m["tbl_row_h"]
            return rh
        return m["cb_plain_h"]

    def _measure_total_h(m: dict) -> int:
        def _mcol(secs: list[dict]) -> float:
            y = m["hdr_h"] + m["top_pad"]
            for s_i, sec in enumerate(secs):
                if s_i > 0:
                    y += m["sec_gap"]
                y += m["sec_hdr_h"] + m["sec_after"]
                items = sec.get("items") or []
                for it_i, it in enumerate(items):
                    if it_i > 0:
                        y += m["item_gap"]
                    y += _estimate_item_h(it, m)
            return y
        h_val = int(round(max(_mcol(secs) for _, _, secs in col_specs) + m["bot_pad"]))
        if footer_note:
            h_val += int(m["foot_h"])
        return h_val

    m = _layout_metrics(compact=False)
    H = _measure_total_h(m)
    max_h = spec.get("_max_height")
    target_max_h = float(max_h) if isinstance(max_h, (int, float)) else 476.0
    if H > target_max_h + 4.0:
        m = _layout_metrics(compact=True)
        H = _measure_total_h(m)

    hdr_h = m["hdr_h"]
    sec_hdr_h = m["sec_hdr_h"]

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']
    # Outer card
    out.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="6" fill="{p["white"]}" stroke="{p["dark"]}" stroke-width="1.5"/>')
    # Top bar
    out.append(f'<rect x="1" y="1" width="{W - 2}" height="{hdr_h:.1f}" rx="5" fill="{p["dark"]}"/>')
    out.append(f'<rect x="1" y="{hdr_h - 7:.1f}" width="{W - 2}" height="8" fill="{p["dark"]}"/>')
    tx_hdr = 20.0
    if icon:
        out.append(_icon_tag(icon, 26.0, hdr_h / 2.0 + 1.0, 18.0, p["white"]))
        tx_hdr = 46.0
    bw = 0.0
    if badge:
        bw = min(260.0, max(120.0, text_width(badge, 13.5, True) + 32.0))
        bx = W - 16.0 - bw
        by_badge = (hdr_h - 24.0) / 2.0
        out.append(f'<rect x="{bx:.1f}" y="{by_badge:.1f}" width="{bw:.1f}" height="24" rx="4" fill="{p["accent"]}"/>')
        out.append(f'<text x="{bx + bw / 2.0:.1f}" y="{by_badge + 16.5:.1f}" font-size="13.5" font-weight="700" fill="{p["white"]}" text-anchor="middle">{_esc(_fit(badge, bw - 16.0, 13.5, True))}</text>')
    title_max_w = W - tx_hdr - (bw + 32.0 if bw else 24.0)
    out.append(f'<text x="{tx_hdr:.1f}" y="{hdr_h / 2.0 + 6.0:.1f}" font-size="16" font-weight="700" fill="{p["white"]}">{_esc(_fit(title, max(120.0, title_max_w), 16.0, True))}</text>')

    body_bottom_y = H - (int(m["foot_h"]) + 8 if footer_note else 10)
    if div_x is not None:
        out.append(f'<line x1="{div_x:.1f}" y1="{hdr_h + 8:.1f}" x2="{div_x:.1f}" y2="{body_bottom_y:.1f}" stroke="{p["border"]}" stroke-width="1"/>')

    # Render each column
    for cx0, cw, secs in col_specs:
        y = hdr_h + m["top_pad"]
        for s_i, sec in enumerate(secs):
            if s_i > 0:
                y += m["sec_gap"]
            stitle = str(sec.get("title") or "").strip()
            stone = str(sec.get("tone") or "neutral").lower()
            scol, ssoft, _ = _tone_triplet(stone, p)
            bar_bg = ssoft if stone != "neutral" else "#F2F2F2"
            bar_fg = scol if stone != "neutral" else p["dark"]
            out.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{sec_hdr_h:.1f}" rx="2" fill="{bar_bg}"/>')
            out.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="4" height="{sec_hdr_h:.1f}" fill="{bar_fg}"/>')
            out.append(f'<text x="{cx0 + 12.0:.1f}" y="{y + sec_hdr_h * 0.69:.1f}" font-size="14" font-weight="700" fill="{bar_fg}">{_esc(_fit(stitle, cw - 24.0, 14.0, True))}</text>')
            y += sec_hdr_h + m["sec_after"]

            items = sec.get("items") or []
            for it_i, it in enumerate(items):
                if it_i > 0:
                    y += m["item_gap"]
                kind = str(it.get("kind") or "checkboxes").strip().lower()

                if kind == "fields":
                    fields = it.get("fields") or []
                    if not fields:
                        continue
                    fh = m["field_h"]
                    weights = [max(0.4, float((f.get("weight") if isinstance(f, dict) else 1.0) or 1.0)) for f in fields]
                    fgap = 6.0
                    tot_w = sum(weights)
                    fx = cx0
                    for f_obj, fw_rel in zip(fields, weights):
                        flbl = str(f_obj.get("label") if isinstance(f_obj, dict) else f_obj)
                        fval = str(f_obj.get("value") or "") if isinstance(f_obj, dict) else ""
                        fw_px = (cw - fgap * (len(fields) - 1)) * (fw_rel / tot_w)
                        out.append(f'<rect x="{fx:.1f}" y="{y:.1f}" width="{fw_px:.1f}" height="{fh:.1f}" rx="2" fill="{p["white"]}" stroke="{p["border"]}" stroke-width="1"/>')
                        disp = f"{flbl} {fval}".strip() if fval else flbl
                        out.append(f'<text x="{fx + 8.0:.1f}" y="{y + fh / 2.0 + 4.5:.1f}" font-size="{fs_small}" fill="{p["muted"]}">{_esc(_fit(disp, fw_px - 16.0, fs_small))}</text>')
                        fx += fw_px + fgap
                    y += fh

                elif kind == "checkboxes":
                    opts = it.get("options") or []
                    row_lbl = str(it.get("label") or "").strip()
                    boxed = bool(it.get("boxed") or row_lbl)
                    rh = m["cb_box_h"] if boxed else m["cb_plain_h"]
                    if boxed:
                        out.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{rh:.1f}" rx="2" fill="#FAFAFA" stroke="{p["border"]}" stroke-width="1"/>')
                    ox = cx0 + 8.0
                    ty_base = y + rh / 2.0 + 4.5
                    cb_y = ty_base - 11.0
                    if row_lbl:
                        out.append(f'<text x="{ox:.1f}" y="{ty_base:.1f}" font-size="{fs_small}" font-weight="700" fill="{p["dark"]}">{_esc(row_lbl)}</text>')
                        ox += text_width(row_lbl, fs_small, True) + 10.0
                    rem_w = max(80.0, cx0 + cw - ox - 8.0)
                    per_opt_max = rem_w / max(1, len(opts))
                    for o_idx, opt in enumerate(opts):
                        o_obj = opt if isinstance(opt, dict) else {"label": str(opt)}
                        olbl = str(o_obj.get("label") or "")
                        otone = str(o_obj.get("tone") or "neutral").lower()
                        ocol, _, _ = _tone_triplet(otone, p)
                        cb_stroke = ocol if otone != "neutral" else p["dark"]
                        out.append(_form_checkbox(ox, cb_y, 11.5, cb_stroke, 1.4 if otone != "neutral" else 1.2))
                        is_last = (o_idx == len(opts) - 1)
                        max_lbl_w = max(48.0, (cx0 + cw - (ox + 18.0) - 8.0) if is_last else (per_opt_max - 20.0))
                        fitted = _fit(olbl, max_lbl_w, fs_body)
                        txt_fill = ocol if otone == "risk" else p["ink"]
                        out.append(f'<text x="{ox + 18.0:.1f}" y="{ty_base:.1f}" font-size="{fs_body}" fill="{txt_fill}">{_esc(fitted)}</text>')
                        nat_step = text_width(fitted, fs_body) + 30.0
                        step_w = max(nat_step, per_opt_max) if (len(opts) == 2 and not row_lbl and not is_last) else nat_step
                        ox += step_w
                    y += rh

                elif kind == "option_bar":
                    rh = m["opt_h"]
                    out.append(f'<rect x="{cx0 + 4.0:.1f}" y="{y:.1f}" width="{cw - 8.0:.1f}" height="{rh:.1f}" rx="3" fill="#F8FAFC" stroke="{p["border"]}" stroke-width="1" stroke-dasharray="4 3"/>')
                    ox = cx0 + 12.0
                    ty_base = y + rh / 2.0 + 4.5
                    cb_y = ty_base - 11.0
                    bar_lbl = str(it.get("label") or "").strip()
                    if bar_lbl:
                        out.append(f'<text x="{ox:.1f}" y="{ty_base:.1f}" font-size="{fs_small}" font-weight="700" fill="{p["dark"]}">{_esc(bar_lbl)}</text>')
                        ox += text_width(bar_lbl, fs_small, True) * 1.12 + 14.0
                    note_txt = str(it.get("note") or "").strip()
                    note_w = 0.0
                    if note_txt:
                        ntone = str(it.get("note_tone") or "risk").lower()
                        ncol, nsoft, _ = _tone_triplet(ntone, p)
                        note_w = min(cw * 0.40, max(120.0, text_width(note_txt, fs_small, False) + 34.0))
                        nx = cx0 + cw - 12.0 - note_w
                        nbh = min(24.0, rh - 8.0)
                        nby = y + (rh - nbh) / 2.0
                        out.append(f'<rect x="{nx:.1f}" y="{nby:.1f}" width="{note_w:.1f}" height="{nbh:.1f}" rx="3" fill="{nsoft}" stroke="{ncol}" stroke-width="1"/>')
                        out.append(f'<text x="{nx + note_w / 2.0:.1f}" y="{nby + nbh / 2.0 + 4.5:.1f}" font-size="{fs_small}" fill="{ncol}" text-anchor="middle">{_esc(_fit(note_txt, note_w - 16.0, fs_small))}</text>')
                    opts = it.get("options") or []
                    opt_limit_x = cx0 + cw - 14.0 - (note_w + 8.0 if note_w else 0.0)
                    opt_pad = 22.0 if len(opts) >= 4 else 28.0
                    for opt in opts:
                        o_obj = opt if isinstance(opt, dict) else {"label": str(opt)}
                        olbl = str(o_obj.get("label") or "")
                        otone = str(o_obj.get("tone") or "neutral").lower()
                        ocol, _, _ = _tone_triplet(otone, p)
                        if ox + 30.0 > opt_limit_x:
                            break
                        out.append(_form_checkbox(ox, cb_y, 11.0, ocol if otone != "neutral" else p["dark"], 1.3))
                        fw_o = max(30.0, opt_limit_x - (ox + 15.0))
                        fitted = _fit(olbl, fw_o, fs_small, otone == "risk")
                        fw_attr = ' font-weight="700"' if otone == "risk" else ""
                        out.append(f'<text x="{ox + 15.0:.1f}" y="{ty_base:.1f}" font-size="{fs_small}"{fw_attr} fill="{ocol if otone == "risk" else p["ink"]}">{_esc(fitted)}</text>')
                        ox += text_width(fitted, fs_small, otone == "risk") * 1.06 + opt_pad
                    y += rh

                elif kind == "textarea":
                    lbl = str(it.get("label") or "").strip()
                    ph = str(it.get("placeholder") or "").strip()
                    th = min(float(it.get("height") or 50.0), m["ta_cap"])
                    ta_lh = m["ta_lbl_h"]
                    out.append(f'<text x="{cx0:.1f}" y="{y + ta_lh - 6.0:.1f}" font-size="{fs_body}" font-weight="700" fill="{p["dark"]}">{_esc(_fit(lbl, cw - 8.0, fs_body, True))}</text>')
                    by = y + ta_lh
                    out.append(f'<rect x="{cx0:.1f}" y="{by:.1f}" width="{cw:.1f}" height="{th:.1f}" rx="3" fill="#FAFAFA" stroke="{p["border"]}" stroke-width="1"/>')
                    if ph:
                        ph_fill = p["muted"] if not it.get("muted", False) else p["light_muted"]
                        max_lns = max(2, int((th - 8.0) // 17.0))
                        ph_lines = wrap(ph, fs_small, cw - 24.0, max_lns, f"{where}.textarea.placeholder")
                        py_t = by + (th / 2.0 + 4.5 if len(ph_lines) == 1 else 16.5)
                        for pl in ph_lines:
                            out.append(f'<text x="{cx0 + 12.0:.1f}" y="{py_t:.1f}" font-size="{fs_small}" fill="{ph_fill}">{_esc(pl)}</text>')
                            py_t += 16.5
                    y += ta_lh + th

                elif kind == "table":
                    headers = it.get("headers") or []
                    rows = it.get("rows") or []
                    n_c = max(len(headers), max((len(r) for r in rows if isinstance(r, list)), default=0))
                    if n_c == 0:
                        continue
                    cweights = it.get("col_weights") or [1.0] * n_c
                    if len(cweights) != n_c:
                        cweights = [1.0] * n_c
                    wsum = sum(max(0.2, float(w)) for w in cweights)
                    col_ws = [cw * (max(0.2, float(w)) / wsum) for w in cweights]
                    col_xs = [cx0]
                    for w_c in col_ws[:-1]:
                        col_xs.append(col_xs[-1] + w_c)
                    ty0 = y
                    thdr = m["tbl_hdr_h"]
                    # Header
                    out.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{thdr:.1f}" fill="{p["dark"]}"/>')
                    for ci, htxt in enumerate(headers[:n_c]):
                        out.append(f'<text x="{col_xs[ci] + 10.0:.1f}" y="{y + thdr / 2.0 + 4.5:.1f}" font-size="{fs_small}" font-weight="700" fill="{p["white"]}">{_esc(_fit(htxt, col_ws[ci] - 18.0, fs_small, True))}</text>')
                    y += thdr
                    for ri, row in enumerate(rows):
                        r_cells = row if isinstance(row, list) else []
                        has_sub = any(isinstance(c, dict) and c.get("sub") for c in r_cells)
                        rh = m["tbl_sub_h"] if has_sub else m["tbl_row_h"]
                        rbg = p["white"] if ri % 2 == 0 else "#F8F9FA"
                        out.append(f'<rect x="{cx0:.1f}" y="{y:.1f}" width="{cw:.1f}" height="{rh:.1f}" fill="{rbg}" stroke="{p["border"]}" stroke-width="1"/>')
                        for ci in range(min(n_c, len(r_cells))):
                            cell = r_cells[ci]
                            cell_x = col_xs[ci]
                            cell_w = col_ws[ci]
                            if isinstance(cell, dict) and isinstance(cell.get("checkboxes"), list):
                                cbs = cell["checkboxes"]
                                ox = cell_x + 10.0
                                ty_c = y + rh / 2.0 + 4.5
                                cb_pad = 26.0 if len(cbs) >= 3 else 30.0
                                for copt in cbs:
                                    co = copt if isinstance(copt, dict) else {"label": str(copt)}
                                    clbl = str(co.get("label") or "")
                                    ctone = str(co.get("tone") or "neutral").lower()
                                    ccol, _, _ = _tone_triplet(ctone, p)
                                    if ox + 22.0 > cell_x + cell_w - 6.0:
                                        break
                                    out.append(_form_checkbox(ox, ty_c - 10.5, 10.5, ccol if ctone != "neutral" else p["dark"], 1.3))
                                    avail_c = max(24.0, (cell_x + cell_w - 8.0) - (ox + 15.0))
                                    fit_c = _fit(clbl, avail_c, fs_small)
                                    out.append(f'<text x="{ox + 15.0:.1f}" y="{ty_c:.1f}" font-size="{fs_small}" fill="{p["ink"]}">{_esc(fit_c)}</text>')
                                    ox += text_width(fit_c, fs_small) * 1.12 + cb_pad
                            elif isinstance(cell, dict):
                                ctxt = str(cell.get("text") or "")
                                csub = str(cell.get("sub") or "")
                                ctone = str(cell.get("tone") or "neutral").lower()
                                ccol_t, _, _ = _tone_triplet(ctone, p)
                                cfill = ccol_t if ctone in {"risk", "focus"} else (p["light_muted"] if cell.get("muted") else p["ink"])
                                fweight = ' font-weight="700"' if (cell.get("bold") or csub or ctone == "risk") else ""
                                if csub:
                                    out.append(f'<text x="{cell_x + 10.0:.1f}" y="{y + rh * 0.41:.1f}" font-size="{fs_small}"{fweight} fill="{cfill}">{_esc(_fit(ctxt, cell_w - 18.0, fs_small, True))}</text>')
                                    out.append(f'<text x="{cell_x + 10.0:.1f}" y="{y + rh * 0.82:.1f}" font-size="{fs_small}" fill="{p["muted"]}">{_esc(_fit(csub, cell_w - 18.0, fs_small))}</text>')
                                else:
                                    out.append(f'<text x="{cell_x + 10.0:.1f}" y="{y + rh / 2.0 + 4.5:.1f}" font-size="{fs_small}"{fweight} fill="{cfill}">{_esc(_fit(ctxt, cell_w - 18.0, fs_small, bool(fweight)))}</text>')
                            else:
                                ctxt = str(cell or "")
                                if ctxt:
                                    out.append(f'<text x="{cell_x + 10.0:.1f}" y="{y + rh / 2.0 + 4.5:.1f}" font-size="{fs_small}" fill="{p["ink"]}">{_esc(_fit(ctxt, cell_w - 18.0, fs_small))}</text>')
                        y += rh
                    for cx_div in col_xs[1:]:
                        out.append(f'<line x1="{cx_div:.1f}" y1="{ty0:.1f}" x2="{cx_div:.1f}" y2="{y:.1f}" stroke="{p["border"]}" stroke-width="1"/>')

    if footer_note:
        fh_bar = min(26.0, m["foot_h"] - 4.0)
        fy_bar = H - fh_bar - 8.0
        out.append(f'<rect x="{pad_x:.1f}" y="{fy_bar:.1f}" width="{W - 2 * pad_x:.1f}" height="{fh_bar:.1f}" rx="3" fill="#F2F2F2" stroke="{p["border"]}" stroke-width="1"/>')
        out.append(_icon_tag("warning", pad_x + 16.0, fy_bar + fh_bar / 2.0, 14.0, p["risk"]))
        out.append(f'<text x="{pad_x + 30.0:.1f}" y="{fy_bar + fh_bar / 2.0 + 4.5:.1f}" font-size="{fs_small}" fill="{p["dark"]}">{_esc(_fit(footer_note, W - 2 * pad_x - 42.0, fs_small))}</text>')

    out.append("</svg>")
    return "\n".join(out), W, H


# ============================================================================
# 5. triage_flow (条件分级分流图: IF 触发情形 -> THEN 处置方案与边界 -> 审批收口聚合)
# ============================================================================

def _triage_arrow(x1: float, y: float, x2: float, color: str, sw: float = 1.8) -> str:
    tip = x2 - 1.0
    base = tip - 7.5
    return (
        f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{base:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
        f'<polygon points="{tip:.1f},{y:.1f} {base:.1f},{y - 4.2:.1f} {base:.1f},{y + 4.2:.1f}" fill="{color}"/>'
    )


def _triage_label(text, width, size, bold, field):
    if text_width(text, size, bold) > width or "\n" in text:
        raise TemplateInputError(
            f"{field}: {text!r} needs more than 1 line(s) at {size}px within {int(width)}px"
        )
    return _esc(text)


def _approval_lines(group, tracks, available, where):
    owner = wrap(group.owner, 15.0, available, 2, f"{where}.tracks[{group.first}].approver", bold=True)
    note = wrap(group.note, 13.0, available, 2, f"{where}.tracks[{group.note_row}].approver_note")
    codes = []
    from presentation_triage import approval_codes
    labels = approval_codes(group, tracks)
    if labels:
        joined = " · ".join(labels)
        if text_width(joined, 13.0, True) > available:
            joined = "·".join(labels)
        codes = wrap(joined, 13.0, available, 2, f"{where}.tracks[{group.first}].code", bold=True)
    height = len(owner) * 20.0 + (len(note) * 18.0 + 6.0 if note else 0.0) + 22.0 * len(codes)
    return owner, note, codes, height


def triage_flow_svg(spec, colors=None, where="triage_flow"):
    """Multi-branch conditional triage / routing flow (2-6 tracks: Trigger -> Action & Boundary -> Approver).

    Use for mutually exclusive IF-THEN policy/governance/escalation routing rules (never shoehorn these into
    multi-object benchmark matrices like dimension_compare). Contiguous tracks with compatible approval
    details converge into one right-side approval block. A single approval note is
    shared by the run. Set merge_approvers=false to keep it exclusive to its row.
    """
    p = _pal(colors)
    tracks = spec.get("tracks")
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 6:
        raise TemplateInputError(f"{where}: tracks requires 2..6 items")

    if not isinstance(spec.get("merge_approvers", True), bool):
        raise TemplateInputError(f"{where}: merge_approvers must be true or false")
    n = len(tracks)
    req_w = int(spec.get("canvas_width") or 1180)
    trig_hdr = str(spec.get("trigger_header") or "触发情形").strip()
    act_hdr = str(spec.get("action_header") or "处置方案与边界").strip()
    app_hdr = str(spec.get("approver_header") or "审批收口").strip()

    # Responsive 1:1 stacked-card triage mode for narrow split rails (<680px) so text stays >=12.5px without downscaling!
    if req_w < 680:
        from presentation_triage import field_text
        W = max(360, req_w)
        hdr_h = 30.0
        top_gap = 10.0
        row_gap = 10.0
        row_h = 84.0 if n <= 3 else (74.0 if n == 4 else 66.0)
        max_h = spec.get("_max_height")
        H = int(round(hdr_h + top_gap + n * row_h + (n - 1) * row_gap + 4.0))
        if isinstance(max_h, (int, float)) and H > float(max_h) + 2.0:
            avail_rows = float(max_h) - hdr_h - top_gap - row_gap * (n - 1) - 4.0
            row_h = max(62.0, min(row_h, avail_rows / n))
            H = int(round(hdr_h + top_gap + n * row_h + (n - 1) * row_gap + 4.0))
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']
        hdr_lbl = f"{trig_hdr} → {act_hdr} · {app_hdr}"
        out.append(f'<rect x="0" y="0" width="{W:.1f}" height="{hdr_h:.1f}" rx="5" fill="{p["dark"]}"/>')
        out.append(f'<text id="triage-compact-hdr-0" x="12.0" y="{hdr_h / 2.0 + 4.5:.1f}" font-size="13.5" font-weight="700" fill="{p["white"]}">{_triage_label(hdr_lbl, W - 24.0, 13.5, True, where + ".header")}</text>')
        for idx, tr in enumerate(tracks):
            if not isinstance(tr, dict):
                raise TemplateInputError(f"{where}.tracks[{idx}]: must be an object")
            path = f"{where}.tracks[{idx}]"
            trigger = field_text(tr, "trigger")
            action = field_text(tr, "action")
            approver = field_text(tr, "approver")
            if not trigger or not action or not approver:
                raise TemplateInputError(f"{where}.tracks[{idx}]: trigger, action, and approver are required")
            boundary = field_text(tr, "boundary")
            code = field_text(tr, "code")
            tone = str(tr.get("tone") or "neutral").lower()
            tcol, tsoft, tmid = _tone_triplet(tone, p)
            ry = hdr_h + top_gap + idx * (row_h + row_gap)
            card_bg = tsoft if tone in {"focus", "risk"} else p["white"]
            card_stroke = tmid if tone in {"focus", "risk"} else p["border"]
            out.append(f'<rect x="0" y="{ry:.1f}" width="{W:.1f}" height="{row_h:.1f}" rx="6" fill="{card_bg}" stroke="{card_stroke}" stroke-width="{"1.4" if tone in {"focus", "risk"} else "1.0"}"/>')
            out.append(f'<rect x="0" y="{ry:.1f}" width="4.5" height="{row_h:.1f}" rx="2" fill="{tcol}"/>')
            # Row 1 inside card: [Code] Trigger   [Approver pill]
            tx = 14.0
            y1 = ry + row_h * 0.36
            if code:
                bsz = 22.0
                b_fill = tcol if tone in {"focus", "risk"} else p["surface"]
                b_ink = p["white"] if tone in {"focus", "risk"} else p["dark"]
                out.append(f'<rect x="{tx:.1f}" y="{y1 - 15.0:.1f}" width="{bsz:.1f}" height="{bsz:.1f}" rx="4" fill="{b_fill}" stroke="{tcol if tone in {"focus", "risk"} else p["border"]}" stroke-width="1"/>')
                out.append(f'<text id="triage-row-{idx}-code-0" x="{tx + bsz / 2.0:.1f}" y="{y1 + 0.5:.1f}" font-size="13" font-weight="700" fill="{b_ink}" text-anchor="middle">{_triage_label(code, bsz - 4.0, 13.0, True, path + ".code")}</text>')
                tx += bsz + 8.0
            app_pill_w = min(W * 0.40, max(78.0, len(approver) * 13.5 + 20.0))
            pill_x = W - app_pill_w - 10.0
            pill_h = 22.0
            pill_bg = p["surface"] if tone != "risk" else "#FEE2E2"
            pill_ink = tcol if tone == "risk" else p["dark"]
            out.append(f'<rect x="{pill_x:.1f}" y="{y1 - 15.0:.1f}" width="{app_pill_w:.1f}" height="{pill_h:.1f}" rx="4" fill="{pill_bg}" stroke="{card_stroke}" stroke-width="0.9"/>')
            out.append(f'<text id="triage-row-{idx}-approver-0" x="{pill_x + app_pill_w / 2.0:.1f}" y="{y1 + 0.5:.1f}" font-size="12.5" font-weight="700" fill="{pill_ink}" text-anchor="middle">{_triage_label(approver, app_pill_w - 10.0, 12.5, True, path + ".approver")}</text>')
            trig_avail = max(90.0, pill_x - tx - 8.0)
            out.append(f'<text id="triage-row-{idx}-trigger-0" x="{tx:.1f}" y="{y1 + 0.5:.1f}" font-size="14" font-weight="700" fill="{tcol if tone in {"focus", "risk"} else p["ink"]}">{_triage_label(trigger, trig_avail, 14.0, True, path + ".trigger")}</text>')
            # Row 2 inside card: -> Action · Boundary
            y2 = ry + row_h * 0.77
            act_line = f"→ {action}" + (f" · {boundary}" if boundary else "")
            out.append(f'<text id="triage-row-{idx}-action-0" x="14.0" y="{y2:.1f}" font-size="13" font-weight="600" fill="{p["ink"]}">{_triage_label(act_line, W - 26.0, 13.0, False, path + ".action")}</text>')
        out.append("</svg>")
        return "\n".join(out), W, H

    W = max(720, min(1180, req_w))

    gap_a = 42.0
    usable = W - 2.0 * gap_a
    w_trig = round(usable * 0.31, 1)
    w_act = round(usable * 0.43, 1)
    w_app = round(usable - w_trig - w_act, 1)
    x_trig = 0.0
    x_act = w_trig + gap_a
    x_app = x_act + w_act + gap_a

    cr_raw = p.get("card_radius")
    cr_cap = float(cr_raw) if isinstance(cr_raw, (int, float)) and not isinstance(cr_raw, bool) and float(cr_raw) >= 0 else None
    def _rx(default_rx: float) -> str:
        val = min(default_rx, cr_cap) if cr_cap is not None else default_rx
        return f' rx="{val:g}"' if val > 0 else ""

    hdr_h = 34.0
    top_gap = 10.0
    row_gap = 10.0
    has_two_line_rows = any(
        bool(str(tr.get("condition") or "").strip() or str(tr.get("boundary") or "").strip())
        for tr in tracks if isinstance(tr, dict)
    )
    row_h = (76.0 if has_two_line_rows else 72.0) if n <= 4 else (66.0 if n == 5 else 60.0)
    H = int(round(hdr_h + top_gap + n * row_h + (n - 1) * row_gap + 4.0))

    max_h = spec.get("_max_height")
    if isinstance(max_h, (int, float)) and H > float(max_h) + 2.0:
        hdr_h = 30.0
        top_gap = 8.0
        row_gap = 8.0
        avail_rows = float(max_h) - hdr_h - top_gap - row_gap * (n - 1) - 4.0
        row_h = max(54.0, min(row_h, avail_rows / n))
        H = int(round(hdr_h + top_gap + n * row_h + (n - 1) * row_gap + 4.0))

    from presentation_triage import approvals, field_text
    for idx, track in enumerate(tracks):
        if not isinstance(track, dict):
            raise TemplateInputError(f"{where}.tracks[{idx}]: must be an object")
    columns = []
    for group in approvals(spec):
        lines = _approval_lines(group, tracks, w_app - 28.0, where)
        columns.append((group, lines))
        nrows = group.last - group.first + 1
        # One header rail and two clear edges. A taller label also expands its adjacent row.
        required_height = (lines[-1] + 10.0 - row_gap * (nrows - 1)) / nrows
        if required_height > row_h:
            row_h = required_height
            H = math.ceil(hdr_h + top_gap + n * row_h + (n - 1) * row_gap + 4.0)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']

    # Column header strip (strictly 3 pure orthogonal causal stages)
    hdr_defs = [
        (x_trig, w_trig, trig_hdr, p["dark"]),
        (x_act, w_act, act_hdr, p["dark"]),
        (x_app, w_app, app_hdr, p["header"]),
    ]
    header_keys = ("trigger_header", "action_header", "approver_header")
    for field, (hx, hw, htxt, hfill) in zip(header_keys, hdr_defs):
        out.append(f'<rect x="{hx:.1f}" y="0" width="{hw:.1f}" height="{hdr_h:.1f}"{_rx(5.0)} fill="{hfill}"/>')
        out.append(f'<text id="triage-{field}-0" x="{hx + 14.0:.1f}" y="{hdr_h / 2.0 + 5.0:.1f}" font-size="14" font-weight="700" fill="{p["white"]}">{_triage_label(htxt, hw - 24.0, 14.0, True, where + "." + field)}</text>')
    # Subtle stage-progression arrows between column headers
    out.append(_triage_arrow(x_trig + w_trig + 7.0, hdr_h / 2.0, x_act - 7.0, p["muted"], 1.5))
    out.append(_triage_arrow(x_act + w_act + 7.0, hdr_h / 2.0, x_app - 7.0, p["muted"], 1.5))

    row_ys = [hdr_h + top_gap + i * (row_h + row_gap) for i in range(n)]

    # Render Trigger -> Arrow -> Action -> Arrow for each track
    for idx, tr in enumerate(tracks):
        path = f"{where}.tracks[{idx}]"
        trigger = field_text(tr, "trigger")
        action = field_text(tr, "action")
        approver = field_text(tr, "approver")
        if not trigger or not action or not approver:
            raise TemplateInputError(f"{where}.tracks[{idx}]: trigger, action, and approver are required")
        condition = field_text(tr, "condition")
        boundary = field_text(tr, "boundary")
        code = field_text(tr, "code")
        icon = str(tr.get("icon") or "").strip()
        tone = str(tr.get("tone") or "neutral").lower()
        tcol, tsoft, tmid = _tone_triplet(tone, p)
        ry = row_ys[idx]
        ymid = ry + row_h / 2.0

        # 1. Trigger card
        fstyle = str(spec.get("flow_style") or spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
        card_bg = tsoft if tone in {"focus", "risk"} else p["white"]
        card_stroke = tmid if tone in {"focus", "risk"} else p["border"]
        if fstyle:
            from presentation_ui_styles import CARD_STYLE_VARIANTS, render_styled_card_svg, render_styled_flow_node_svg
            if fstyle in CARD_STYLE_VARIANTS:
                out.extend(render_styled_card_svg(x_trig, ry, w_trig, row_h, style_variant=fstyle, accent_color=tcol, soft_fill=card_bg, border_color=p["border"], dark_color=p["ink"], rx=6.0, is_focal=(tone in {"focus", "risk"})))
            else:
                t_els, _ = render_styled_flow_node_svg(x_trig, ry, w_trig, row_h, flow_style=fstyle, accent_color=tcol, soft_fill=card_bg, border_color=p["border"], dark_color=p["ink"], rx=6.0, is_focal=(tone in {"focus", "risk"}))
                out.extend(t_els)
        else:
            out.append(f'<rect x="{x_trig:.1f}" y="{ry:.1f}" width="{w_trig:.1f}" height="{row_h:.1f}"{_rx(6.0)} fill="{card_bg}" stroke="{card_stroke}" stroke-width="{"1.4" if tone in {"focus", "risk"} else "1.0"}"/>')
            out.append(f'<rect x="{x_trig:.1f}" y="{ry:.1f}" width="4.5" height="{row_h:.1f}"{_rx(2.0)} fill="{tcol}"/>')

        tx = x_trig + 14.0
        if code:
            bsz = 26.0
            bx = x_trig + 12.0
            by = ymid - bsz / 2.0
            b_fill = tcol if tone in {"focus", "risk"} else p["surface"]
            b_ink = p["white"] if tone in {"focus", "risk"} else p["dark"]
            b_stroke = tcol if tone in {"focus", "risk"} else p["border"]
            out.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bsz:.1f}" height="{bsz:.1f}"{_rx(5.0)} fill="{b_fill}" stroke="{b_stroke}" stroke-width="1"/>')
            out.append(f'<text id="triage-row-{idx}-code-0" x="{bx + bsz / 2.0:.1f}" y="{ymid + 5.0:.1f}" font-size="13.5" font-weight="700" fill="{b_ink}" text-anchor="middle">{_triage_label(code, bsz - 4.0, 13.5, True, path + ".code")}</text>')
            tx = bx + bsz + 10.0
        elif icon:
            out.append(_icon_tag(icon, x_trig + 26.0, ymid, 16.0, tcol, badge_fill=tsoft if tone != "neutral" else p["surface"]))
            tx = x_trig + 48.0

        trig_avail = max(80.0, x_trig + w_trig - tx - 12.0)
        if condition:
            y_top = ry + row_h * 0.37
            y_bot = ry + row_h * 0.76
            out.append(f'<text id="triage-row-{idx}-trigger-0" x="{tx:.1f}" y="{y_top:.1f}" font-size="14.5" font-weight="700" fill="{tcol if tone in {"focus", "risk"} else p["ink"]}">{_triage_label(trigger, trig_avail, 14.5, True, path + ".trigger")}</text>')
            out.append(f'<text id="triage-row-{idx}-condition-0" x="{tx:.1f}" y="{y_bot:.1f}" font-size="13" fill="{p["muted"]}">{_triage_label(condition, trig_avail, 13.0, False, path + ".condition")}</text>')
        else:
            out.append(f'<text id="triage-row-{idx}-trigger-0" x="{tx:.1f}" y="{ymid + 5.0:.1f}" font-size="14.5" font-weight="700" fill="{tcol if tone in {"focus", "risk"} else p["ink"]}">{_triage_label(trigger, trig_avail, 14.5, True, path + ".trigger")}</text>')

        # Arrow 1: Trigger -> Action
        arr_col = tcol if tone in {"focus", "risk"} else "#7B8794"
        out.append(_triage_arrow(x_trig + w_trig + 3.0, ymid, x_act - 3.0, arr_col, 1.8))

        # 2. Action & Boundary card
        act_bg = p["white"] if tone != "risk" else "#FFF8F8"
        out.append(f'<rect x="{x_act:.1f}" y="{ry:.1f}" width="{w_act:.1f}" height="{row_h:.1f}"{_rx(6.0)} fill="{act_bg}" stroke="{card_stroke}" stroke-width="{"1.4" if tone in {"focus", "risk"} else "1.0"}"/>')
        ax = x_act + 14.0
        act_avail = max(100.0, w_act - 28.0)
        if boundary:
            y_top = ry + row_h * 0.37
            y_bot = ry + row_h * 0.76
            out.append(f'<text id="triage-row-{idx}-action-0" x="{ax:.1f}" y="{y_top:.1f}" font-size="14.5" font-weight="700" fill="{tcol if tone == "risk" else p["ink"]}">{_triage_label(action, act_avail, 14.5, True, path + ".action")}</text>')
            out.append(f'<text id="triage-row-{idx}-boundary-0" x="{ax:.1f}" y="{y_bot:.1f}" font-size="13" fill="{p["muted"]}">{_triage_label(boundary, act_avail, 13.0, False, path + ".boundary")}</text>')
        else:
            out.append(f'<text id="triage-row-{idx}-action-0" x="{ax:.1f}" y="{ymid + 5.0:.1f}" font-size="14.5" font-weight="700" fill="{tcol if tone == "risk" else p["ink"]}">{_triage_label(action, act_avail, 14.5, True, path + ".action")}</text>')

        # Arrow 2: Action -> Approver convergence block
        out.append(_triage_arrow(x_act + w_act + 3.0, ymid, x_app - 3.0, arr_col, 1.8))

    # 3. Each approval block covers a contiguous run with one shared condition.
    for group, (app_lines, note_lines, codes, block_h) in columns:
        s0, s1 = group.first, group.last
        span_tracks = tracks[s0:s1 + 1]
        has_risk = any(str(t.get("tone") or "").lower() == "risk" for t in span_tracks)
        span_tone = "risk" if has_risk else "neutral"
        scol, ssoft, smid = _tone_triplet(span_tone, p)

        sy0 = row_ys[s0]
        sy1 = row_ys[s1] + row_h
        sh = sy1 - sy0
        symid = sy0 + sh / 2.0

        sp_bg = ssoft if has_risk else p["surface"]
        sp_stroke = smid if has_risk else p["border"]
        out.append(f'<rect x="{x_app:.1f}" y="{sy0:.1f}" width="{w_app:.1f}" height="{sh:.1f}"{_rx(7.0)} fill="{sp_bg}" stroke="{sp_stroke}" stroke-width="{"1.5" if has_risk else "1.1"}"/>')
        out.append(f'<rect x="{x_app:.1f}" y="{sy0:.1f}" width="{w_app:.1f}" height="4"{_rx(2.0)} fill="{scol}"/>')

        cur_y = symid - block_h / 2.0 + 14.0
        cx_app = x_app + w_app / 2.0
        for ncode, code in enumerate(codes):
            out.append(f'<text id="triage-{group.key}-codes-{ncode}" x="{cx_app:.1f}" y="{cur_y:.1f}" font-size="13" font-weight="700" fill="{p["muted"]}" text-anchor="middle">{_esc(code)}</text>')
            cur_y += 22.0
        for ai, al in enumerate(app_lines):
            out.append(f'<text id="triage-{group.key}-owner-{ai}" x="{cx_app:.1f}" y="{cur_y:.1f}" font-size="15" font-weight="700" fill="{scol if has_risk else p["dark"]}" text-anchor="middle">{_esc(al)}</text>')
            cur_y += 20.0
        if note_lines:
            cur_y += 4.0
            for ni, nl in enumerate(note_lines):
                out.append(f'<text id="triage-{group.key}-note-{ni}" x="{cx_app:.1f}" y="{cur_y:.1f}" font-size="13" fill="{p["muted"]}" text-anchor="middle">{_esc(nl)}</text>')
                cur_y += 18.0

    out.append("</svg>")
    return "\n".join(out), W, H


RELATION_TOPOLOGY_GENERATORS = {
    "entity_topology": entity_topology_svg,
    "dimension_compare": dimension_compare_svg,
    "relationship_matrix": relationship_matrix_svg,
    "form_template": form_template_svg,
    "triage_flow": triage_flow_svg,
}
