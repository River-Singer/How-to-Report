"""Multi-entity relationship topologies & multi-dimensional comparison blocks (v0.33.0).

Three high-reuse executive consulting templates compiled to native htr-svg-editable-0.2:
  1. entity_topology_svg      - 多主体关系拓扑图 (2-8 entities + nested sub-units + color/dash-coded orthogonal connectors + auto legend; zero clunky whiteboard circles)
  2. dimension_compare_svg    - 多维多对象对比图 (2-5 entities x 3-7 dimensions with elevated header cards, 5-dot scores & semantic badges)
  3. relationship_matrix_svg  - 多事物关联/依赖矩阵 (2-6 x 2-6 pairwise link/RACI/interface matrix with semantic status pills & diagonal handling)
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _tint, text_width, wrap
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
        "font": FONT,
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

def dimension_compare_svg(spec, colors=None, where="dimension_compare"):
    """Multi-entity x multi-dimension visual comparison matrix with elevated entity headers, 5-dot scores, and badges."""
    p = _pal(colors)
    entities = spec.get("entities")
    dimensions = spec.get("dimensions") or spec.get("rows")
    if not isinstance(entities, list) or not 2 <= len(entities) <= 5:
        raise TemplateInputError(f"{where}: entities requires 2..5 items")
    if not isinstance(dimensions, list) or not 2 <= len(dimensions) <= 7:
        raise TemplateInputError(f"{where}: dimensions requires 2..7 items")

    n_ent = len(entities)
    W = max(620, min(1180, int(spec.get("canvas_width") or 1180)))
    dim_w = max(148.0, min(204.0, W * 0.18))
    col_gap = 12.0
    col_w = (W - dim_w - col_gap * n_ent) / n_ent
    hdr_h = 74.0

    # Measure row heights cleanly
    rows_parsed = []
    for r_idx, dim in enumerate(dimensions):
        dim_lbl = (dim.get("label") or dim.get("dimension") or "").strip() if isinstance(dim, dict) else ""
        if not dim_lbl:
            raise TemplateInputError(f"{where}: dimensions[{r_idx}].label is required")
        cells = dim.get("cells")
        if not isinstance(cells, list) or len(cells) != n_ent:
            raise TemplateInputError(f"{where}: dimensions[{r_idx}].cells must match entities length ({n_ent})")
        parsed_cells = []
        max_ch = 52.0 if len(dimensions) <= 5 else 44.0
        for c_idx, cell in enumerate(cells):
            obj = cell if isinstance(cell, dict) else {"text": str(cell)}
            tag = str(obj.get("tag") or "").strip()
            txt = str(obj.get("text") or "").strip()
            score = obj.get("score")
            has_score = isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= float(score) <= 5
            lines = wrap(txt, 13.0, max(76.0, col_w - 24.0), 2, f"{where}.dimensions[{r_idx}].cells[{c_idx}]") if txt else []
            need_h = 16.0 + (26.0 if (tag or has_score) else 0.0) + len(lines) * 18.0 + 10.0
            max_ch = max(max_ch, need_h)
            parsed_cells.append((obj, tag, has_score, float(score) if has_score else 0.0, lines))
        rows_parsed.append(({"label": dim_lbl, **dim}, parsed_cells, max_ch))

    body_h = sum(rh for _, _, rh in rows_parsed)
    H = int(round(hdr_h + 12.0 + body_h + 14.0))

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{_esc(p["font"])}">']

    # Corner label
    corner = str(spec.get("corner_label") or spec.get("dimension_header") or "对比维度")
    out.append(f'<rect x="0" y="12" width="{dim_w:.1f}" height="{hdr_h - 12:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>')
    out.append(f'<text x="{dim_w / 2:.1f}" y="{12 + (hdr_h - 12) / 2 + 5:.1f}" font-size="13.5" font-weight="700" fill="{p["dark"]}" text-anchor="middle">{_esc(_fit(corner, dim_w - 16, 13.5, True))}</text>')

    # Column backgrounds (subtle blue wash for focus entity) + Elevated Entity Header Cards
    ent_x = [dim_w + col_gap + i * (col_w + col_gap) for i in range(n_ent)]
    for i, ent in enumerate(entities):
        ent_name = (ent.get("name") or ent.get("label") or "").strip() if isinstance(ent, dict) else ""
        if not ent_name:
            raise TemplateInputError(f"{where}: entities[{i}].name is required")
        ex = ent_x[i]
        tone = str(ent.get("tone") or ent.get("header_tone") or "neutral").lower()
        tcol, tsoft, tmid = _tone_triplet(tone, p)
        if tone == "focus":
            out.append(f'<rect x="{ex:.1f}" y="{hdr_h + 8:.1f}" width="{col_w:.1f}" height="{body_h + 4:.1f}" rx="8" fill="{p["accent_soft"]}" fill-opacity="0.45" stroke="{p["accent_mid"]}" stroke-width="1"/>')
        out.append(f'<rect x="{ex + 2:.1f}" y="3" width="{col_w:.1f}" height="{hdr_h:.1f}" rx="9" fill="{p["shadow"]}"/>')
        out.append(f'<rect x="{ex:.1f}" y="0" width="{col_w:.1f}" height="{hdr_h:.1f}" rx="9" fill="{p["white"]}" stroke="{tcol if tone != "neutral" else p["border"]}" stroke-width="{"1.8" if tone != "neutral" else "1.1"}"/>')
        out.append(f'<rect x="{ex:.1f}" y="0" width="{col_w:.1f}" height="4.5" rx="2" fill="{tcol}"/>')
        if ent.get("icon"):
            out.append(_icon_tag(ent["icon"], ex + 24.0, 28.0, 15.0, tcol, badge_fill=tsoft))
            tx = ex + 44.0
        else:
            tx = ex + 14.0
        tag_str = str(ent.get("tag") or ent.get("badge") or "").strip()
        avail_name_w = col_w - (tx - ex) - (min(96.0, text_width(tag_str, 13.0, True) + 22.0) if tag_str else 14.0)
        out.append(f'<text x="{tx:.1f}" y="33" font-size="15" font-weight="700" fill="{tcol if tone == "focus" else p["ink"]}">{_esc(_fit(ent_name, max(60.0, avail_name_w), 15, True))}</text>')
        if tag_str:
            tw = min(98.0, text_width(tag_str, 13.0, True) + 18.0)
            out.append(_pill(ex + col_w - 10.0 - tw / 2.0, 27.0, tw, 22.0, _fit(tag_str, tw - 10.0, 13.0, True),
                             tcol if tone == "focus" else tsoft, p["white"] if tone == "focus" else tcol, fs=13.0))
        if ent.get("subtitle"):
            out.append(f'<text x="{ex + 14.0:.1f}" y="58" font-size="13" fill="{p["muted"]}">{_esc(_fit(ent["subtitle"], col_w - 28.0, 13.0))}</text>')

    # Dimension Rows
    y = hdr_h + 12.0
    for r_idx, (dim, parsed_cells, rh) in enumerate(rows_parsed):
        row_bg = p["white"] if r_idx % 2 == 0 else "#FAFBFD"
        # Left dimension label cell
        out.append(f'<rect x="0" y="{y:.1f}" width="{dim_w:.1f}" height="{rh - 4:.1f}" rx="6" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="0.9"/>')
        dim_lines = wrap(dim["label"], 13.5, dim_w - 22.0, 2, f"{where}.dimensions[{r_idx}].label", bold=True)
        dty = y + (rh - 4.0) / 2.0 - (len(dim_lines) - 1) * 9.0 + 4.0
        for dl in dim_lines:
            out.append(f'<text x="12" y="{dty:.1f}" font-size="13.5" font-weight="700" fill="{p["dark"]}">{_esc(dl)}</text>')
            dty += 18.0

        # Entity value cells
        for c_idx, (obj, tag, has_score, score_val, lines) in enumerate(parsed_cells):
            ex = ent_x[c_idx]
            ctone = str(obj.get("tone") or "neutral").lower()
            ccol, csoft, cmid = _tone_triplet(ctone, p)
            is_ent_focus = str(entities[c_idx].get("tone") or "").lower() == "focus"
            cell_fill = p["white"] if is_ent_focus else row_bg
            out.append(f'<rect x="{ex:.1f}" y="{y:.1f}" width="{col_w:.1f}" height="{rh - 4:.1f}" rx="6" fill="{cell_fill}" stroke="{cmid if ctone != "neutral" else p["border"]}" stroke-width="{"1.2" if ctone != "neutral" else "0.8"}"/>')

            cy = y + 14.0
            if tag or has_score:
                if tag:
                    pw = min(col_w - 24.0, text_width(tag, 13.0, True) + 18.0)
                    out.append(_pill(ex + 12.0 + pw / 2.0, cy + 5.0, pw, 22.0, _fit(tag, pw - 10.0, 13.0, True),
                                     csoft, ccol, stroke=cmid, sw=0.8, fs=13.0))
                if has_score:
                    filled = round(score_val)
                    dx0 = ex + col_w - 14.0 - 5 * 13.0
                    for d_i in range(5):
                        dc = (p["accent"] if (is_ent_focus or ctone == "focus") else (p["risk"] if ctone == "risk" else p["dark"])) if d_i < filled else "#DCE3EA"
                        out.append(f'<circle cx="{dx0 + d_i * 13.0 + 5.0:.1f}" cy="{cy + 5.0:.1f}" r="4.5" fill="{dc}"/>')
                cy += 24.0
            else:
                cy = y + (rh - 4.0) / 2.0 - (len(lines) - 1) * 9.0 + 4.0

            for ln in lines:
                out.append(f'<text x="{ex + 12.0:.1f}" y="{cy + 3.0:.1f}" font-size="13" fill="{p["ink"]}">{_esc(ln)}</text>')
                cy += 18.0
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


RELATION_TOPOLOGY_GENERATORS = {
    "entity_topology": entity_topology_svg,
    "dimension_compare": dimension_compare_svg,
    "relationship_matrix": relationship_matrix_svg,
}
