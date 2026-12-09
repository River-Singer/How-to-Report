"""Ten v0.37 High-ROI Visual Archetypes with Orthogonal Multi-Style Skin Support (Native Editable SVG->PPTX).

Expands HTR curated UI blocks from 53 -> 63 with zero overlap:
  1. raci_matrix       - RACI 权责分工矩阵 (supporting table_style: full_grid_white / bottom_rule_white / header_solid_grid)
  2. swot_grid         - SWOT 战略四宫格 (supporting style_variant card skins)
  3. risk_heatmap      - 风险概率×影响热力矩阵 (3x3 / 5x5 grid + risk bubbles + mitigation list)
  4. maturity_ladder   - 能力成熟度阶梯 L1-L5 (ascending steps + current/target markers)
  5. okr_cascade       - OKR / 战略指标拆解树 (Objective -> Key Results with progress -> Initiatives)
  6. service_blueprint - 服务蓝图 (5-layer swimlane with line of interaction & line of visibility)
  7. vsm_flow          - 精益价值流图 VSM (info control + process boxes + inventory triangles + sawtooth lead-time line)
  8. kanban_board      - 看板状态列墙 (2-5 status columns + WIP caps + owner/priority cards)
  9. option_cards      - 多方案/档位精选对比卡 (2-4 columns + hero figure + check/cross features + recommended highlight)
 10. pros_cons_balance - 利弊权衡 / 收益风险双栏天平 (weighted dual sides + bottom verdict banner)
"""
from __future__ import annotations

from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _tint, text_width
from presentation_ui_styles import render_styled_card_svg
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
    dark = c.get("dark", "#111827")
    accent = c.get("accent", "#0077C8")
    risk = c.get("risk", "#CB333B")
    return {
        "dark": dark,
        "header": "#24303B",
        "ink": "#111827",
        "muted": c.get("muted", "#5A6672"),
        "border": c.get("border", "#D4DEE7"),
        "surface": c.get("surface", "#F6F8FA"),
        "white": "#FFFFFF",
        "accent": accent,
        "accent_soft": c.get("accent_soft", _tint(accent, 0.90)),
        "risk": risk,
        "risk_soft": c.get("risk_soft", _tint(risk, 0.92)),
        "warn": "#B45309",
        "warn_soft": "#FEF3C7",
        "success": "#1F7A4C",
        "success_soft": "#EAF6EF",
        "font": FONT,
    }


def _svg_wrap(W: float, H: float, els: list[str]) -> tuple[str, float, float]:
    body = "\n".join(els)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
        f'viewBox="0 0 {W:.0f} {H:.0f}">\n{body}\n</svg>'
    )
    return svg, W, H


def _arrow(x: float, y: float, direction: str, color: str, size: float = 6.5) -> str:
    L, W = size * 1.25, size * 0.58
    if direction == "right":
        pts = f"{x:.1f},{y:.1f} {x - L:.1f},{y - W:.1f} {x - L:.1f},{y + W:.1f}"
    elif direction == "left":
        pts = f"{x:.1f},{y:.1f} {x + L:.1f},{y - W:.1f} {x + L:.1f},{y + W:.1f}"
    elif direction == "down":
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y - L:.1f} {x + W:.1f},{y - L:.1f}"
    else:
        pts = f"{x:.1f},{y:.1f} {x - W:.1f},{y + L:.1f} {x + W:.1f},{y + L:.1f}"
    return f'<polygon points="{pts}" fill="{color}"/>'


# ============================================================================
# 1. ui.raci_matrix (RACI 权责分工矩阵)
# ============================================================================

def _is_accountable_raci_token(token: str) -> bool:
    t = str(token or "").strip().upper().replace(" ", "")
    return t in {"A", "A/R", "R/A", "A+R", "R+A", "AR", "RA"}


def validate_raci_accountability(roles: list, tasks: list) -> list[dict]:
    """Validate RACI Accountability uniqueness: every activity row should have exactly one A (including A/R)."""
    warnings: list[dict] = []
    if not isinstance(roles, list) or not isinstance(tasks, list):
        return warnings
    for ri, row in enumerate(tasks):
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or f"row-{ri + 1}").strip()
        vals = row.get("assignments") or []
        if not isinstance(vals, list):
            continue
        acc_roles = [
            str(roles[ci]) if ci < len(roles) else f"col-{ci + 1}"
            for ci, code in enumerate(vals)
            if _is_accountable_raci_token(code)
        ]
        if len(acc_roles) == 0:
            warnings.append({
                "row_index": ri,
                "task": name,
                "code": "raci_missing_accountable",
                "accountable_count": 0,
                "roles": [],
                "message": f"RACI row {ri + 1} ({name}) has 0 Accountable (A) assignments; every activity requires exactly one A.",
            })
        elif len(acc_roles) > 1:
            warnings.append({
                "row_index": ri,
                "task": name,
                "code": "raci_multiple_accountable",
                "accountable_count": len(acc_roles),
                "roles": acc_roles,
                "message": f"RACI row {ri + 1} ({name}) has {len(acc_roles)} Accountable (A) assignments ({', '.join(acc_roles)}); RACI requires a single Accountable owner.",
            })
    return warnings


def raci_matrix_svg(spec: dict, colors: dict, *, where: str = "raci_matrix") -> tuple[str, float, float]:
    roles = spec.get("roles")
    tasks = spec.get("tasks")
    if not isinstance(roles, list) or not 2 <= len(roles) <= 6:
        raise TemplateInputError(f"{where}: roles requires 2..6 role columns")
    if not isinstance(tasks, list) or not 2 <= len(tasks) <= 8:
        raise TemplateInputError(f"{where}: tasks requires 2..8 task rows")
    raci_warnings = validate_raci_accountability(roles, tasks)
    if bool(spec.get("strict_raci")) and raci_warnings:
        raise TemplateInputError(f"{where}: {raci_warnings[0]['message']}")
    p = _pal(colors)
    tstyle = str(spec.get("table_style") or spec.get("style_variant") or "bottom_rule_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    pad = 8.0
    hdr_h = 40.0
    legend_h = 30.0
    row_h = min(46.0, max(34.0, (float(spec.get("_max_height") or 430.0) - hdr_h - legend_h - pad * 2 - 10) / len(tasks)))
    H = round(pad * 2 + hdr_h + len(tasks) * row_h + 10 + legend_h, 1)

    task_w = round(W * 0.34, 1)
    role_w = (W - pad * 2 - task_w) / len(roles)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    is_full_grid = tstyle in {"full_grid_white", "header_solid_grid"}
    is_dark_hdr = tstyle == "header_solid_grid"
    line_col = p["ink"] if tstyle in {"full_grid_white", "bottom_rule_white", "booktabs_academic"} else p["border"]

    # Header row
    hx, hy = pad, pad
    hdr_bg = p["header"] if is_dark_hdr else ("#F1F5F9" if tstyle == "header_tinted_zebra" else "#FFFFFF")
    hdr_fg = "#FFFFFF" if is_dark_hdr else p["ink"]
    els.append(f'<rect x="{hx:.1f}" y="{hy:.1f}" width="{W - pad * 2:.1f}" height="{hdr_h:.1f}" fill="{hdr_bg}"/>')
    if tstyle == "booktabs_academic":
        els.append(f'<line x1="{hx:.1f}" y1="{hy:.1f}" x2="{W - pad:.1f}" y2="{hy:.1f}" stroke="{p["ink"]}" stroke-width="1.8"/>')
    els.append(f'<line x1="{hx:.1f}" y1="{hy + hdr_h:.1f}" x2="{W - pad:.1f}" y2="{hy + hdr_h:.1f}" stroke="{line_col}" stroke-width="1.8"/>')
    els.append(f'<text x="{hx + 12:.1f}" y="{hy + hdr_h / 2 + 5:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_fg}">{_esc(_fit(spec.get("task_header", "关键活动 / 交付物"), task_w - 20, 13.5, True))}</text>')
    for ci, rname in enumerate(roles):
        cx = hx + task_w + ci * role_w + role_w / 2
        els.append(f'<text x="{cx:.1f}" y="{hy + hdr_h / 2 + 5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{hdr_fg}">{_esc(_fit(rname, role_w - 12, 13, True))}</text>')

    badge_map = {
        "A": (p["risk"], p["risk_soft"]),
        "R": (p["accent"], p["accent_soft"]),
        "C": (p["warn"], p["warn_soft"]),
        "I": (p["muted"], p["surface"]),
    }

    def _draw_compound_ar_badge(cx_b: float, cy_b: float, pair: tuple[str, str], *, compact: bool = False) -> list[str]:
        """Render dual-coded stadium capsule badge for compound A/R or R/A ownership (zero clipPath, native shapes)."""
        r_c = 9.5 if compact else min(11.0, row_h * 0.28)
        sep = 10.5 if compact else 12.0
        pill_w = (sep + r_c + 3.0) * 2.0
        pill_h = (r_c + 2.5) * 2.0
        out_b = [
            f'<rect x="{cx_b - pill_w * 0.5:.1f}" y="{cy_b - pill_h * 0.5:.1f}" width="{pill_w:.1f}" height="{pill_h:.1f}" rx="{pill_h * 0.5:.1f}" fill="#FFFFFF" stroke="{p["dark"]}" stroke-width="1.3"/>'
        ]
        for idx_c, ltr in enumerate(pair):
            fg_c, bg_c = badge_map[ltr]
            ox = cx_b - sep if idx_c == 0 else cx_b + sep
            out_b.append(f'<circle cx="{ox:.1f}" cy="{cy_b:.1f}" r="{r_c:.1f}" fill="{bg_c}" stroke="{fg_c}" stroke-width="1.3"/>')
            out_b.append(f'<text x="{ox:.1f}" y="{cy_b + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{fg_c}">{ltr}</text>')
        return out_b

    has_compound_ar = False
    for ri, row in enumerate(tasks):
        if not isinstance(row, dict) or not str(row.get("name") or "").strip():
            raise TemplateInputError(f"{where}: tasks[{ri}] requires 'name'")
        vals = row.get("assignments") or []
        if not isinstance(vals, list) or len(vals) != len(roles):
            raise TemplateInputError(f"{where}: tasks[{ri}].assignments must match roles count")
        ry = hy + hdr_h + ri * row_h
        row_bg = "#F8FAFC" if (tstyle == "header_tinted_zebra" and ri % 2 == 1) else "#FFFFFF"
        els.append(f'<rect x="{hx:.1f}" y="{ry:.1f}" width="{W - pad * 2:.1f}" height="{row_h:.1f}" fill="{row_bg}"/>')
        bw = 1.8 if (tstyle == "booktabs_academic" and ri == len(tasks) - 1) else (1.0 if tstyle in {"full_grid_white", "bottom_rule_white"} else 0.8)
        els.append(f'<line x1="{hx:.1f}" y1="{ry + row_h:.1f}" x2="{W - pad:.1f}" y2="{ry + row_h:.1f}" stroke="{line_col}" stroke-width="{bw}"/>')
        els.append(f'<text x="{hx + 12:.1f}" y="{ry + row_h / 2 + 5:.1f}" font-family="{p["font"]}" font-size="13" font-weight="600" fill="{p["ink"]}">{_esc(_fit(row["name"], task_w - 20, 13, True))}</text>')
        for ci, code in enumerate(vals):
            token = str(code or "").strip().upper().replace(" ", "")
            cx = hx + task_w + ci * role_w + role_w / 2
            cy = ry + row_h / 2
            if token in badge_map:
                fg, bg = badge_map[token]
                rad = min(14.0, row_h * 0.36)
                els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="{bg}" stroke="{fg}" stroke-width="1.4"/>')
                els.append(f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{fg}">{_esc(token)}</text>')
            elif token in {"A/R", "R/A", "A+R", "R+A", "AR", "RA"}:
                has_compound_ar = True
                pair = ("A", "R") if token.startswith("A") else ("R", "A")
                els.extend(_draw_compound_ar_badge(cx, cy, pair, compact=False))
            elif token and token != "-":
                els.append(f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="600" fill="{p["ink"]}">{_esc(_fit(token, role_w - 10, 13))}</text>')
            else:
                els.append(f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="#94A3B8">—</text>')

    if is_full_grid:
        total_h = hdr_h + len(tasks) * row_h
        els.append(f'<rect x="{hx:.1f}" y="{hy:.1f}" width="{W - pad * 2:.1f}" height="{total_h:.1f}" fill="none" stroke="{line_col}" stroke-width="1.2"/>')
        vx = hx + task_w
        els.append(f'<line x1="{vx:.1f}" y1="{hy:.1f}" x2="{vx:.1f}" y2="{hy + total_h:.1f}" stroke="{line_col}" stroke-width="1.0"/>')
        for ci in range(1, len(roles)):
            vx = hx + task_w + ci * role_w
            els.append(f'<line x1="{vx:.1f}" y1="{hy:.1f}" x2="{vx:.1f}" y2="{hy + total_h:.1f}" stroke="{line_col}" stroke-width="1.0"/>')

    # Legend strip (dynamically includes dual-coded A/R badge whenever compound ownership appears)
    ly = hy + hdr_h + len(tasks) * row_h + 18
    lx = hx + 6
    if has_compound_ar:
        legend_items = (
            ("R", "执行 Responsible"),
            ("A", "终责 Accountable"),
            ("A/R", "执行并终责"),
            ("C", "协同 Consulted"),
            ("I", "知会 Informed"),
        )
        lx_step = (W - pad * 2 - 12.0) / len(legend_items)
    else:
        legend_items = (
            ("R", "执行 Responsible"),
            ("A", "终责 Accountable (唯一)"),
            ("C", "协同 Consulted"),
            ("I", "知会 Informed"),
        )
        lx_step = 245.0
    for code, desc in legend_items:
        if code == "A/R":
            els.extend(_draw_compound_ar_badge(lx + 22.0, ly, ("A", "R"), compact=True))
            els.append(f'<text x="{lx + 50:.1f}" y="{ly + 4.5:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{desc}</text>')
        else:
            fg, bg = badge_map[code]
            els.append(f'<circle cx="{lx + 11:.1f}" cy="{ly:.1f}" r="10.5" fill="{bg}" stroke="{fg}" stroke-width="1.2"/>')
            els.append(f'<text x="{lx + 11:.1f}" y="{ly + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{fg}">{code}</text>')
            els.append(f'<text x="{lx + 27:.1f}" y="{ly + 4.5:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{desc}</text>')
        lx += lx_step

    svg, out_w, out_h = _svg_wrap(W, H, els)
    codes = ",".join(sorted({w["code"] for w in raci_warnings}))
    attrs = f' data-raci-warnings="{len(raci_warnings)}"'
    if codes:
        attrs += f' data-raci-warning-codes="{_esc(codes)}"'
    svg = svg.replace("<svg ", f"<svg{attrs} ", 1)
    return svg, out_w, out_h


# ============================================================================
# 2. ui.swot_grid (SWOT 战略四宫格)
# ============================================================================

def swot_grid_svg(spec: dict, colors: dict, *, where: str = "swot_grid") -> tuple[str, float, float]:
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    max_h = float(spec.get("_max_height") or 440.0)
    H = round(max(280.0, min(430.0, max_h)), 1)
    pad, gap = 10.0, 14.0
    cw = (W - pad * 2 - gap) / 2
    ch = (H - pad * 2 - gap) / 2

    quads = (
        ("strengths", "S · 内部优势", p["accent"], p["accent_soft"], 0, 0),
        ("weaknesses", "W · 内部短板", p["risk"], p["risk_soft"], 1, 0),
        ("opportunities", "O · 外部机会", p["success"], p["success_soft"], 0, 1),
        ("threats", "T · 外部威胁", p["warn"], p["warn_soft"], 1, 1),
    )
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']
    for key, default_title, col, soft, gx, gy in quads:
        raw = spec.get(key)
        if not isinstance(raw, (list, dict)) or not raw:
            raise TemplateInputError(f"{where}: requires non-empty '{key}'")
        title = raw.get("title", default_title) if isinstance(raw, dict) else default_title
        items = raw.get("items", []) if isinstance(raw, dict) else raw
        x = pad + gx * (cw + gap)
        y = pad + gy * (ch + gap)
        els.extend(render_styled_card_svg(x, y, cw, ch, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], is_focal=(key in {"strengths", "weaknesses"})))
        hdr_ink = "#FFFFFF" if style_v == "dark_header_body" else col
        ty = y + (19.0 if style_v == "dark_header_body" else 28.0)
        els.append(f'<text x="{x + 14:.1f}" y="{ty:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(_fit(title, cw - 28, 14, True))}</text>')
        iy = y + (48.0 if style_v == "dark_header_body" else 54.0)
        step = min(30.0, max(20.0, (ch - (iy - y) - 10) / max(1, len(items[:5]))))
        for item in items[:5]:
            txt = item.get("text", str(item)) if isinstance(item, dict) else str(item)
            els.append(f'<circle cx="{x + 18:.1f}" cy="{iy - 4:.1f}" r="2.8" fill="{col}"/>')
            els.append(f'<text x="{x + 28:.1f}" y="{iy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(txt, cw - 40, 13))}</text>')
            iy += step
    return _svg_wrap(W, H, els)


# ============================================================================
# 3. ui.risk_heatmap (风险概率×影响热力矩阵 3x3 / 5x5)
# ============================================================================

def risk_heatmap_svg(spec: dict, colors: dict, *, where: str = "risk_heatmap") -> tuple[str, float, float]:
    risks = spec.get("risks")
    if not isinstance(risks, list) or not 1 <= len(risks) <= 12:
        raise TemplateInputError(f"{where}: risks requires 1..12 items")
    size = int(spec.get("grid_size", 5))
    if size not in (3, 5):
        raise TemplateInputError(f"{where}: grid_size must be 3 or 5")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(300.0, min(430.0, float(spec.get("_max_height") or 420.0))), 1)
    pad = 12.0
    grid_side = min(H - 64.0, W * 0.44)
    gx0, gy0 = pad + 42.0, pad + 14.0
    cell = grid_side / size

    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']
    # Grid cells (row 0 = top high likelihood, col 0 = low impact)
    for r in range(size):
        lik = size - r
        for c in range(size):
            imp = c + 1
            score = lik * imp
            ratio = score / (size * size)
            if ratio >= 0.60:
                bg = "#FEE2E2"
            elif ratio >= 0.36:
                bg = "#FEF3C7"
            elif ratio >= 0.20:
                bg = "#ECFDF5"
            else:
                bg = "#F8FAFC"
            cx, cy = gx0 + c * cell, gy0 + r * cell
            els.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" fill="{bg}" stroke="#FFFFFF" stroke-width="2"/>')
    els.append(f'<rect x="{gx0:.1f}" y="{gy0:.1f}" width="{grid_side:.1f}" height="{grid_side:.1f}" fill="none" stroke="{p["ink"]}" stroke-width="1.3"/>')
    # Axis labels
    els.append(f'<text x="{gx0 + grid_side / 2:.1f}" y="{gy0 + grid_side + 24:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(spec.get("x_label", "影响程度（低 → 高）"))}</text>')
    els.append(f'<text x="{gx0 - 14:.1f}" y="{gy0 + grid_side / 2:.1f}" text-anchor="middle" transform="rotate(-90 {gx0 - 14:.1f} {gy0 + grid_side / 2:.1f})" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(spec.get("y_label", "发生概率（低 → 高）"))}</text>')

    # Plot bubbles and right-hand register
    rx0 = gx0 + grid_side + 28.0
    rw = W - rx0 - pad
    els.extend(render_styled_card_svg(rx0, gy0, rw, grid_side, style_variant=style_v, accent_color=p["risk"], soft_fill=p["surface"], border_color=p["border"], dark_color=p["ink"]))
    els.append(f'<text x="{rx0 + 14:.1f}" y="{gy0 + 24:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{"#FFFFFF" if style_v == "dark_header_body" else p["ink"]}">风险清单与缓解动作</text>')
    ry = gy0 + 46.0
    row_step = min(38.0, max(22.0, (grid_side - 54.0) / max(1, len(risks))))
    cell_counts: dict[tuple[int, int], int] = {}
    for idx, rk in enumerate(risks):
        rid = str(rk.get("id") or f"R{idx + 1}")
        imp = max(1, min(size, int(rk.get("impact", 3))))
        lik = max(1, min(size, int(rk.get("likelihood", 3))))
        key = (lik, imp)
        dup = cell_counts.get(key, 0)
        cell_counts[key] = dup + 1
        bx = gx0 + (imp - 0.5) * cell + ((dup % 2) * 14 - (7 if dup else 0))
        by = gy0 + (size - lik + 0.5) * cell
        sev_col = p["risk"] if (imp * lik) / (size * size) >= 0.45 else (p["warn"] if (imp * lik) / (size * size) >= 0.25 else p["accent"])
        els.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="14" fill="{sev_col}" stroke="#FFFFFF" stroke-width="1.5"/>')
        els.append(f'<text x="{bx:.1f}" y="{by + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(rid)}</text>')
        label = f"{rid} · {rk.get('title', '')}"
        mit = str(rk.get("mitigation") or "").strip()
        full = f"{label} — {mit}" if mit else label
        els.append(f'<circle cx="{rx0 + 18:.1f}" cy="{ry - 4:.1f}" r="4.5" fill="{sev_col}"/>')
        els.append(f'<text x="{rx0 + 28:.1f}" y="{ry:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(full, rw - 38, 13))}</text>')
        ry += row_step
    return _svg_wrap(W, H, els)


# ============================================================================
# 4. ui.maturity_ladder (能力成熟度阶梯 L1-L5)
# ============================================================================

def maturity_ladder_svg(spec: dict, colors: dict, *, where: str = "maturity_ladder") -> tuple[str, float, float]:
    levels = spec.get("levels")
    if not isinstance(levels, list) or not 3 <= len(levels) <= 5:
        raise TemplateInputError(f"{where}: levels requires 3..5 maturity stages")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(290.0, min(420.0, float(spec.get("_max_height") or 400.0))), 1)
    pad, gap = 12.0, 12.0
    n = len(levels)
    col_w = (W - pad * 2 - gap * (n - 1)) / n
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    base_y = H - pad - 12.0
    min_h = 135.0
    max_step_h = H - pad * 2 - 42.0
    for idx, lv in enumerate(levels):
        frac = idx / max(1, n - 1)
        sh = min_h + frac * (max_step_h - min_h)
        x = pad + idx * (col_w + gap)
        y = base_y - sh
        tag = str(lv.get("marker") or "").strip().lower()
        is_cur = tag in {"current", "as_is", "当前"}
        is_tgt = tag in {"target", "to_be", "目标"}
        col = p["accent"] if is_tgt else (p["risk"] if is_cur else p["dark"])
        soft = p["accent_soft"] if is_tgt else (p["risk_soft"] if is_cur else p["surface"])
        els.extend(render_styled_card_svg(x, y, col_w, sh, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], is_focal=(is_cur or is_tgt)))
        if is_cur or is_tgt:
            pill = "当前水位" if is_cur else "目标水位"
            els.append(f'<rect x="{x + 8:.1f}" y="{y - 26:.1f}" width="84" height="22" rx="11" fill="{col}"/>')
            els.append(f'<text x="{x + 50:.1f}" y="{y - 10.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{pill}</text>')
        code = str(lv.get("level") or f"L{idx + 1}")
        title = str(lv.get("title") or "")
        hdr_ink = "#FFFFFF" if style_v == "dark_header_body" else col
        els.append(f'<text x="{x + 12:.1f}" y="{y + (19 if style_v == "dark_header_body" else 26):.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_ink}">{_esc(_fit(f"{code} {title}", col_w - 22, 13.5, True))}</text>')
        desc = str(lv.get("detail") or lv.get("description") or "").strip()
        if desc:
            els.append(f'<text x="{x + 12:.1f}" y="{y + 52:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(desc, col_w - 22, 13))}</text>')
        bullets = lv.get("traits") or []
        by = y + 74.0
        for b in bullets[:3]:
            if by < base_y - 10:
                els.append(f'<text x="{x + 12:.1f}" y="{by:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">· {_esc(_fit(b, col_w - 24, 13))}</text>')
                by += 22.0
    return _svg_wrap(W, H, els)


# ============================================================================
# 5. ui.okr_cascade (OKR / 战略指标拆解树)
# ============================================================================

def okr_cascade_svg(spec: dict, colors: dict, *, where: str = "okr_cascade") -> tuple[str, float, float]:
    obj = str(spec.get("objective") or "").strip()
    krs = spec.get("key_results")
    if not obj or not isinstance(krs, list) or not 2 <= len(krs) <= 4:
        raise TemplateInputError(f"{where}: requires 'objective' and 2..4 'key_results'")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(300.0, min(420.0, float(spec.get("_max_height") or 400.0))), 1)
    pad, gap = 12.0, 16.0

    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']
    # Top Objective Banner
    ow, oh = min(720.0, W - pad * 2), 62.0
    ox, oy = (W - ow) / 2, pad
    els.append(f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{ow:.1f}" height="{oh:.1f}" rx="8" fill="{p["header"]}"/>')
    els.append(f'<text x="{ox + 16:.1f}" y="{oy + 22:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#93C5FD">OBJECTIVE · 核心目标</text>')
    els.append(f'<text x="{ox + 16:.1f}" y="{oy + 45:.1f}" font-family="{p["font"]}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(_fit(obj, ow - 32, 15, True))}</text>')

    # Trunk connector
    n = len(krs)
    cw = (W - pad * 2 - gap * (n - 1)) / n
    kr_y = oy + oh + 36.0
    kr_h = H - kr_y - pad
    mid_y = oy + oh + 18.0
    els.append(f'<line x1="{W / 2:.1f}" y1="{oy + oh:.1f}" x2="{W / 2:.1f}" y2="{mid_y:.1f}" stroke="{p["dark"]}" stroke-width="1.6"/>')
    first_cx = pad + cw / 2
    last_cx = pad + (n - 1) * (cw + gap) + cw / 2
    els.append(f'<line x1="{first_cx:.1f}" y1="{mid_y:.1f}" x2="{last_cx:.1f}" y2="{mid_y:.1f}" stroke="{p["dark"]}" stroke-width="1.6"/>')

    for idx, kr in enumerate(krs):
        x = pad + idx * (cw + gap)
        cx = x + cw / 2
        els.append(f'<line x1="{cx:.1f}" y1="{mid_y:.1f}" x2="{cx:.1f}" y2="{kr_y:.1f}" stroke="{p["dark"]}" stroke-width="1.6"/>')
        els.append(_arrow(cx, kr_y, "down", p["dark"], 5.5))
        pct = max(0.0, min(100.0, float(kr.get("progress", 0))))
        is_risk = str(kr.get("tone") or "").lower() == "risk"
        col = p["risk"] if is_risk else p["accent"]
        els.extend(render_styled_card_svg(x, kr_y, cw, kr_h, style_variant=style_v, accent_color=col, soft_fill=p["surface"], border_color=p["border"], dark_color=p["ink"], is_focal=is_risk))
        els.append(f'<text x="{x + 12:.1f}" y="{kr_y + (19 if style_v == "dark_header_body" else 24):.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{"#FFFFFF" if style_v == "dark_header_body" else col}">KR{idx + 1} · {pct:.0f}%</text>')
        els.append(f'<text x="{x + 12:.1f}" y="{kr_y + 46:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(kr.get("title", ""), cw - 24, 13, True))}</text>')
        # Progress bar
        bar_w = cw - 24.0
        els.append(f'<rect x="{x + 12:.1f}" y="{kr_y + 58:.1f}" width="{bar_w:.1f}" height="8" rx="4" fill="#E5E7EB"/>')
        if pct > 0:
            els.append(f'<rect x="{x + 12:.1f}" y="{kr_y + 58:.1f}" width="{bar_w * pct / 100.0:.1f}" height="8" rx="4" fill="{col}"/>')
        inits = kr.get("initiatives") or []
        iy = kr_y + 88.0
        for ini in inits[:4]:
            if iy < kr_y + kr_h - 12:
                els.append(f'<text x="{x + 12:.1f}" y="{iy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">▸ {_esc(_fit(ini, cw - 24, 13))}</text>')
                iy += 24.0
    return _svg_wrap(W, H, els)


# ============================================================================
# 6. ui.service_blueprint (服务蓝图 5 层泳道 + 互动线/可见线)
# ============================================================================

def service_blueprint_svg(spec: dict, colors: dict, *, where: str = "service_blueprint") -> tuple[str, float, float]:
    stages = spec.get("stages")
    layers = spec.get("layers")
    if not isinstance(stages, list) or not 2 <= len(stages) <= 6:
        raise TemplateInputError(f"{where}: stages requires 2..6 journey columns")
    if not isinstance(layers, dict) or not layers:
        raise TemplateInputError(f"{where}: layers mapping required")
    p = _pal(colors)
    W = float(spec.get("canvas_width", 1120))
    H = round(max(330.0, min(440.0, float(spec.get("_max_height") or 430.0))), 1)
    pad = 8.0
    lbl_w = 132.0
    hdr_h = 34.0
    layer_order = (
        ("customer_actions", "客户动作", False, p["accent_soft"]),
        ("frontstage", "前台触点", True, "#FFFFFF"),
        ("backstage", "后台动作", True, "#FFFFFF"),
        ("support_systems", "支撑系统", False, p["surface"]),
    )
    active_layers = [entry for entry in layer_order if entry[0] in layers]
    if len(active_layers) < 2:
        raise TemplateInputError(f"{where}: layers must contain at least 2 of customer_actions/frontstage/backstage/support_systems")

    row_h = (H - pad * 2 - hdr_h) / len(active_layers)
    col_w = (W - pad * 2 - lbl_w) / len(stages)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    # Stage headers
    els.append(f'<rect x="{pad:.1f}" y="{pad:.1f}" width="{W - pad * 2:.1f}" height="{hdr_h:.1f}" fill="{p["header"]}"/>')
    els.append(f'<text x="{pad + lbl_w / 2:.1f}" y="{pad + hdr_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">服务蓝图层级</text>')
    for si, st in enumerate(stages):
        sx = pad + lbl_w + si * col_w
        els.append(f'<text x="{sx + col_w / 2:.1f}" y="{pad + hdr_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(st, col_w - 10, 13, True))}</text>')

    for li, (key, label, is_boundary_above, bg) in enumerate(active_layers):
        ry = pad + hdr_h + li * row_h
        els.append(f'<rect x="{pad:.1f}" y="{ry:.1f}" width="{W - pad * 2:.1f}" height="{row_h:.1f}" fill="{bg}"/>')
        els.append(f'<rect x="{pad:.1f}" y="{ry:.1f}" width="{lbl_w:.1f}" height="{row_h:.1f}" fill="#F1F5F9" stroke="{p["border"]}" stroke-width="0.8"/>')
        els.append(f'<text x="{pad + lbl_w / 2:.1f}" y="{ry + row_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{label}</text>')
        if is_boundary_above:
            b_col = p["accent"] if key == "frontstage" else p["risk"]
            b_lbl = "互动线" if key == "frontstage" else "可见线"
            els.append(f'<line x1="{pad:.1f}" y1="{ry:.1f}" x2="{W - pad:.1f}" y2="{ry:.1f}" stroke="{b_col}" stroke-width="1.8" stroke-dasharray="6 4"/>')
            els.append(f'<rect x="{W - pad - 64:.1f}" y="{ry - 10:.1f}" width="60" height="20" rx="4" fill="{b_col}"/>')
            els.append(f'<text x="{W - pad - 34:.1f}" y="{ry + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{b_lbl}</text>')
        else:
            els.append(f'<line x1="{pad:.1f}" y1="{ry:.1f}" x2="{W - pad:.1f}" y2="{ry:.1f}" stroke="{p["border"]}" stroke-width="0.8"/>')

        cells = layers.get(key) or []
        for si in range(len(stages)):
            txt = str(cells[si]) if si < len(cells) and cells[si] else ""
            if not txt:
                continue
            bx = pad + lbl_w + si * col_w + 8.0
            by = ry + 10.0
            bw = col_w - 16.0
            bh = row_h - 20.0
            fstyle = str(spec.get("flow_style") or spec.get("style_variant") or "").strip().lower()
            if fstyle:
                from presentation_ui_styles import render_styled_flow_node_svg
                n_els, _ = render_styled_flow_node_svg(
                    bx, by, bw, bh, flow_style=fstyle,
                    accent_color=p["accent"] if key == "frontstage" else p["dark"],
                    soft_fill=p["surface"], border_color=p["border"], dark_color=p["ink"], rx=5.0,
                    is_focal=(key == "frontstage"),
                )
                els.extend(n_els)
            else:
                els.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="5" fill="#FFFFFF" stroke="{p["ink"] if key == "frontstage" else p["border"]}" stroke-width="1.1"/>')
            els.append(f'<text x="{bx + bw / 2:.1f}" y="{by + bh / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(txt, bw - 12, 13))}</text>')
    return _svg_wrap(W, H, els)


# ============================================================================
# 7. ui.vsm_flow (精益价值流图 VSM)
# ============================================================================

def vsm_flow_svg(spec: dict, colors: dict, *, where: str = "vsm_flow") -> tuple[str, float, float]:
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 2 <= len(steps) <= 6:
        raise TemplateInputError(f"{where}: steps requires 2..6 process boxes")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(310.0, min(420.0, float(spec.get("_max_height") or 400.0))), 1)
    pad = 14.0
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    # Top Information Control Box
    ctrl = str(spec.get("control_hub") or "计划与排程控制中心").strip()
    cw_ctrl = 260.0
    cx_ctrl = (W - cw_ctrl) / 2
    els.append(f'<rect x="{cx_ctrl:.1f}" y="{pad:.1f}" width="{cw_ctrl:.1f}" height="40" rx="5" fill="{p["header"]}"/>')
    els.append(f'<text x="{W / 2:.1f}" y="{pad + 24.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(ctrl, cw_ctrl - 16, 13, True))}</text>')

    # Process boxes + inventory triangles
    n = len(steps)
    gap = 46.0
    bw = (W - pad * 2 - gap * (n - 1)) / n
    by = 104.0
    bh = 132.0
    tl_y_high = by + bh + 34.0
    tl_y_low = tl_y_high + 34.0
    saw_pts: list[tuple[float, float]] = []

    for idx, st in enumerate(steps):
        x = pad + idx * (bw + gap)
        cx = x + bw / 2
        # Dashed info signal from control hub
        els.append(f'<line x1="{W / 2:.1f}" y1="{pad + 40:.1f}" x2="{cx:.1f}" y2="{by:.1f}" stroke="{p["muted"]}" stroke-width="1.1" stroke-dasharray="4 3"/>')
        is_bn = bool(st.get("bottleneck"))
        col = p["risk"] if is_bn else p["dark"]
        els.extend(render_styled_card_svg(x, by, bw, bh, style_variant=style_v, accent_color=col, soft_fill=p["risk_soft"] if is_bn else p["surface"], border_color=p["border"], dark_color=p["ink"], is_focal=is_bn))
        els.append(f'<text x="{cx:.1f}" y="{by + (19 if style_v == "dark_header_body" else 24):.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{"#FFFFFF" if style_v == "dark_header_body" else col}">{_esc(_fit(st.get("name", f"工序{idx + 1}"), bw - 14, 13, True))}</text>')
        ct = str(st.get("cycle_time") or "-")
        wt = str(st.get("wait_time") or "-")
        util = str(st.get("utilization") or "")
        els.append(f'<text x="{x + 10:.1f}" y="{by + 58:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">C/T: {_esc(ct)}</text>')
        els.append(f'<text x="{x + 10:.1f}" y="{by + 82:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">等待: {_esc(wt)}</text>')
        if util:
            els.append(f'<text x="{x + 10:.1f}" y="{by + 106:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">负荷: {_esc(util)}</text>')

        # Sawtooth Value-Add trough under process box
        saw_pts.extend([(x, tl_y_low), (x + bw, tl_y_low)])
        els.append(f'<text x="{cx:.1f}" y="{tl_y_low + 20:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["accent"]}">VA {_esc(ct)}</text>')

        if idx < n - 1:
            ax1 = x + bw + 4
            ax2 = x + bw + gap - 4
            ay = by + bh / 2
            els.append(f'<line x1="{ax1:.1f}" y1="{ay:.1f}" x2="{ax2:.1f}" y2="{ay:.1f}" stroke="{p["dark"]}" stroke-width="1.8"/>')
            els.append(_arrow(ax2, ay, "right", p["dark"], 6.0))
            # Inventory triangle I
            mx = (ax1 + ax2) / 2
            els.append(f'<polygon points="{mx:.1f},{ay - 33:.1f} {mx - 14:.1f},{ay - 8:.1f} {mx + 14:.1f},{ay - 8:.1f}" fill="{p["warn_soft"]}" stroke="{p["warn"]}" stroke-width="1.3"/>')
            els.append(f'<text x="{mx:.1f}" y="{ay - 11:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["warn"]}">I</text>')
            saw_pts.extend([(x + bw, tl_y_high), (x + bw + gap, tl_y_high)])
            els.append(f'<text x="{mx:.1f}" y="{tl_y_high - 6:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" fill="{p["warn"]}">{_esc(wt)}</text>')

    pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in saw_pts)
    els.append(f'<polyline points="{pts_str}" fill="none" stroke="{p["ink"]}" stroke-width="1.6"/>')
    summary = str(spec.get("summary") or "Lead Time vs Value-Add Time").strip()
    els.append(f'<text x="{W - pad:.1f}" y="{H - 12:.1f}" text-anchor="end" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(summary, W - pad * 2, 13, True))}</text>')
    return _svg_wrap(W, H, els)


# ============================================================================
# 8. ui.kanban_board (看板状态列墙)
# ============================================================================

def kanban_board_svg(spec: dict, colors: dict, *, where: str = "kanban_board") -> tuple[str, float, float]:
    columns = spec.get("columns")
    if not isinstance(columns, list) or not 2 <= len(columns) <= 5:
        raise TemplateInputError(f"{where}: columns requires 2..5 kanban columns")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "left_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(300.0, min(430.0, float(spec.get("_max_height") or 420.0))), 1)
    pad, gap = 10.0, 12.0
    n = len(columns)
    cw = (W - pad * 2 - gap * (n - 1)) / n
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    for ci, col in enumerate(columns):
        x = pad + ci * (cw + gap)
        tone = str(col.get("tone") or "neutral").lower()
        ccol = p["risk"] if tone == "risk" else (p["accent"] if tone == "focus" else (p["success"] if tone == "success" else p["dark"]))
        cards = col.get("cards") or []
        els.append(f'<rect x="{x:.1f}" y="{pad:.1f}" width="{cw:.1f}" height="{H - pad * 2:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>')
        els.append(f'<rect x="{x:.1f}" y="{pad:.1f}" width="{cw:.1f}" height="34" rx="8" fill="{ccol}"/>')
        els.append(f'<rect x="{x:.1f}" y="{pad + 26:.1f}" width="{cw:.1f}" height="8" fill="{ccol}"/>')
        wip = col.get("wip_limit")
        hdr_txt = f"{col.get('title', '')} ({len(cards)}/{wip})" if wip else f"{col.get('title', '')} ({len(cards)})"
        els.append(f'<text x="{x + 12:.1f}" y="{pad + 22:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(hdr_txt, cw - 20, 13, True))}</text>')

        cy = pad + 44.0
        max_cards = min(len(cards), 5)
        avail = H - pad * 2 - 52.0
        ch = min(74.0, max(44.0, (avail - 8.0 * max(0, max_cards - 1)) / max(1, max_cards)))
        for card in cards[:5]:
            ctitle = card.get("title", str(card)) if isinstance(card, dict) else str(card)
            owner = card.get("owner", "") if isinstance(card, dict) else ""
            ctone = str(card.get("tone") or "").lower() if isinstance(card, dict) else ""
            kcol = p["risk"] if ctone == "risk" else ccol
            els.extend(render_styled_card_svg(x + 8, cy, cw - 16, ch, style_variant=style_v, accent_color=kcol, soft_fill="#FFFFFF", border_color=p["border"], dark_color=p["ink"], rx=5, is_focal=(ctone == "risk")))
            els.append(f'<text x="{x + 20:.1f}" y="{cy + 21:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(ctitle, cw - 36, 13, True))}</text>')
            if owner:
                els.append(f'<text x="{x + 20:.1f}" y="{cy + ch - 10:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(owner, cw - 36, 13))}</text>')
            cy += ch + 8.0
    return _svg_wrap(W, H, els)


# ============================================================================
# 9. ui.option_cards (多方案/档位精选对比卡)
# ============================================================================

def option_cards_svg(spec: dict, colors: dict, *, where: str = "option_cards") -> tuple[str, float, float]:
    options = spec.get("options")
    if not isinstance(options, list) or not 2 <= len(options) <= 4:
        raise TemplateInputError(f"{where}: options requires 2..4 option columns")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(310.0, min(430.0, float(spec.get("_max_height") or 420.0))), 1)
    pad, gap = 12.0, 16.0
    n = len(options)
    cw = (W - pad * 2 - gap * (n - 1)) / n
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    for idx, opt in enumerate(options):
        x = pad + idx * (cw + gap)
        is_rec = bool(opt.get("recommended"))
        col = p["accent"] if is_rec else p["dark"]
        soft = p["accent_soft"] if is_rec else p["surface"]
        els.extend(render_styled_card_svg(x, pad, cw, H - pad * 2, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=is_rec))
        if is_rec:
            badge = str(opt.get("badge") or "推荐方案")
            els.append(f'<rect x="{x + cw - 92:.1f}" y="{pad + 7:.1f}" width="82" height="22" rx="11" fill="{p["accent"]}"/>')
            els.append(f'<text x="{x + cw - 51:.1f}" y="{pad + 22.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(_fit(badge, 74, 13, True))}</text>')
        hdr_ink = "#FFFFFF" if style_v == "dark_header_body" else p["ink"]
        els.append(f'<text x="{x + 14:.1f}" y="{pad + (19 if style_v == "dark_header_body" else 26):.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(_fit(opt.get("title", f"方案 {idx + 1}"), cw - 104, 14, True))}</text>')
        hero = str(opt.get("headline_value") or "").strip()
        if hero:
            els.append(f'<text x="{x + 14:.1f}" y="{pad + 64:.1f}" font-family="{p["font"]}" font-size="24" font-weight="700" fill="{col}">{_esc(_fit(hero, cw - 28, 24, True))}</text>')
        sub = str(opt.get("subtitle") or "").strip()
        if sub:
            els.append(f'<text x="{x + 14:.1f}" y="{pad + 86:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(_fit(sub, cw - 28, 13))}</text>')
        els.append(f'<line x1="{x + 14:.1f}" y1="{pad + 98:.1f}" x2="{x + cw - 14:.1f}" y2="{pad + 98:.1f}" stroke="{p["border"]}" stroke-width="1"/>')

        feats = opt.get("features") or []
        fy = pad + 122.0
        for f in feats[:6]:
            if isinstance(f, dict):
                ok = f.get("included", True)
                ftxt = str(f.get("text") or "")
            else:
                ok = True
                ftxt = str(f)
            sym, scol = ("✓", p["success"]) if ok else ("✕", p["risk"])
            els.append(f'<text x="{x + 16:.1f}" y="{fy:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{scol}">{sym}</text>')
            els.append(f'<text x="{x + 34:.1f}" y="{fy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(ftxt, cw - 46, 13))}</text>')
            fy += 28.0
        foot = str(opt.get("verdict") or "").strip()
        if foot:
            els.append(f'<text x="{x + 14:.1f}" y="{H - pad - 14:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{_esc(_fit(foot, cw - 28, 13, True))}</text>')
    return _svg_wrap(W, H, els)


# ============================================================================
# 10. ui.pros_cons_balance (利弊权衡 / 收益风险双栏天平)
# ============================================================================

def pros_cons_balance_svg(spec: dict, colors: dict, *, where: str = "pros_cons_balance") -> tuple[str, float, float]:
    pros = spec.get("pros")
    cons = spec.get("cons")
    if not isinstance(pros, list) or not pros or not isinstance(cons, list) or not cons:
        raise TemplateInputError(f"{where}: requires non-empty 'pros' and 'cons'")
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "left_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    verdict = str(spec.get("verdict") or "").strip()
    verdict_h = 46.0 if verdict else 0.0
    H = round(max(290.0, min(420.0, float(spec.get("_max_height") or 400.0))), 1)
    pad, gap = 12.0, 20.0
    cw = (W - pad * 2 - gap) / 2
    bh = H - pad * 2 - (verdict_h + 12.0 if verdict else 0.0)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    sides = (
        (spec.get("pros_title", "正向收益与优势 (+)"), pros, p["success"], p["success_soft"], "+", pad),
        (spec.get("cons_title", "成本约束与风险 (−)"), cons, p["risk"], p["risk_soft"], "−", pad + cw + gap),
    )
    for title, items, col, soft, sym, sx in sides:
        els.extend(render_styled_card_svg(sx, pad, cw, bh, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=True))
        hdr_ink = "#FFFFFF" if style_v == "dark_header_body" else col
        els.append(f'<text x="{sx + 16:.1f}" y="{pad + (19 if style_v == "dark_header_body" else 28):.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(_fit(title, cw - 30, 14, True))}</text>')
        iy = pad + 56.0
        step = min(44.0, max(26.0, (bh - 66.0) / max(1, len(items[:5]))))
        for it in items[:5]:
            txt = it.get("text", str(it)) if isinstance(it, dict) else str(it)
            els.append(f'<circle cx="{sx + 24:.1f}" cy="{iy - 4:.1f}" r="9" fill="{soft}" stroke="{col}" stroke-width="1.2"/>')
            els.append(f'<text x="{sx + 24:.1f}" y="{iy:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{sym}</text>')
            els.append(f'<text x="{sx + 40:.1f}" y="{iy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(_fit(txt, cw - 52, 13))}</text>')
            iy += step

    if verdict:
        vy = pad + bh + 12.0
        els.append(f'<rect x="{pad:.1f}" y="{vy:.1f}" width="{W - pad * 2:.1f}" height="{verdict_h:.1f}" rx="6" fill="{p["accent_soft"]}" stroke="{p["accent"]}" stroke-width="1.3"/>')
        els.append(f'<text x="{pad + 16:.1f}" y="{vy + 28:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(_fit(verdict, W - pad * 2 - 32, 13, True))}</text>')
    return _svg_wrap(W, H, els)


from presentation_ui_v037_batch import V037_BATCH_GENERATORS

V037_ARCHETYPE_GENERATORS = {
    "raci_matrix": raci_matrix_svg,
    "swot_grid": swot_grid_svg,
    "risk_heatmap": risk_heatmap_svg,
    "maturity_ladder": maturity_ladder_svg,
    "okr_cascade": okr_cascade_svg,
    "service_blueprint": service_blueprint_svg,
    "vsm_flow": vsm_flow_svg,
    "kanban_board": kanban_board_svg,
    "option_cards": option_cards_svg,
    "pros_cons_balance": pros_cons_balance_svg,
    **V037_BATCH_GENERATORS,
}
