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

from collections import Counter
from decimal import Decimal, InvalidOperation
import math
from xml.sax.saxutils import escape as _xml_escape

from presentation_ui_diagrams import FONT, _tint, joint_height, text_width
from presentation_ui_styles import render_styled_card_svg
from presentation_ui_v037_batch import (
    V037_BATCH_GENERATORS, _card_field, _panel_breaker, _panel_ink, _panel_label, _panel_lines, _panel_measure, _panel_text,
)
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


def _cell_label(value, room, size, bold, measure, field):
    """Both the first measurement and a joint retry need a complete label."""
    text = _panel_text(value)
    if len(text.splitlines()) > 1 or measure(text, size, bold) > room:
        raise TemplateInputError(f"{field}: cannot fit the complete label")
    return text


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

_COMPOUND_AR = {"A/R", "R/A", "A+R", "R+A", "AR", "RA"}


def _raci_token(token) -> str:
    return str(token or "").strip().upper().replace(" ", "")


def _is_accountable_raci_token(token: str) -> bool:
    t = _raci_token(token)
    return t == "A" or t in _COMPOUND_AR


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


def _raci_legend(width, inset, compound, target, where):
    """Retain a safe legend, otherwise balance complete keys across rows."""
    items = [("R", "执行 Responsible"), ("A", "终责 Accountable" if compound else "终责 Accountable (唯一)")]
    if compound:
        items.append(("A/R", "执行并终责"))
    items.extend([("C", "协同 Consulted"), ("I", "知会 Informed")])
    space = width - 2 * inset
    n = len(items)
    measure = _panel_measure()
    widths = [measure(text, 13, False) + (50 if code == "A/R" else 27) for code, text in items]
    step = space / n if compound else 245.
    if not target and max(widths[:-1]) <= step and inset + (n - 1) * step + widths[-1] <= width:
        return [(code, text, inset + i * step, 0) for i, (code, text) in enumerate(items)], 1, measure
    if target:
        # A height-constrained focal enlargement cannot grow a second strip.
        remaining = space - sum(widths)
        if remaining < (n - 1) * 12:
            raise TemplateInputError(f"{where}: insufficient width for the full RACI legend")
        return [(code, text, inset + sum(widths[:i]) + i * remaining / (n - 1), 0)
                for i, (code, text) in enumerate(items)], 1, measure

    # Size aligned columns by the widest badge and description. Use the
    # fewest complete rows, keeping row-major order and no orphan fourth key.
    cell = max(widths)
    for rows in range(1, n + 1):
        cols = math.ceil(n / rows)
        spare = space - cell * cols
        if spare >= 12 * (cols - 1):
            gap = max(12., spare / (cols + 1))
            left = inset + (spare - gap * (cols - 1)) / 2
            return [(code, text, left + (i % cols) * (cell + gap), i // cols)
                    for i, (code, text) in enumerate(items)], rows, measure
    raise TemplateInputError(f"{where}: insufficient width for the full RACI legend")


def _raci_min_width(spec, pad, measure, legend, rows):
    """Intrinsic width of the current column and legend arrangement."""
    labels = [measure(_panel_text(spec.get("task_header", "关键活动 / 交付物")), 13.5, True)]
    labels.extend(measure(_panel_text(row["name"])) for row in spec["tasks"])
    role = max(32, max(measure(_panel_text(name)) for name in spec["roles"]) + 12)
    for row in spec["tasks"]:
        for value in row["assignments"]:
            code = _raci_token(value)
            role = max(role, 56 if code in _COMPOUND_AR else measure(code) + 10)
    cols = math.ceil(len(legend) / rows)
    key = max(measure(text, 13, False) + (50 if code == "A/R" else 27) for code, text, *_ in legend)
    # Account for the one-decimal task column rounding in both directions.
    return max((max(labels) + 20.05) / .34, (role * len(spec["roles"]) + 2 * pad + .05) / .66,
               2 * (pad + 6) + key * cols + 12 * (cols - 1))


def raci_matrix_svg(spec: dict, colors: dict, *, where: str = "raci_matrix",
                    fit_focal: bool = False) -> tuple[str, float, float]:
    roles = spec.get("roles")
    tasks = spec.get("tasks")
    if not isinstance(roles, list) or not 2 <= len(roles) <= 6:
        raise TemplateInputError(f"{where}: roles requires 2..6 role columns")
    if not isinstance(tasks, list) or not 2 <= len(tasks) <= 8:
        raise TemplateInputError(f"{where}: tasks requires 2..8 task rows")
    raci_warnings = validate_raci_accountability(roles, tasks)
    if bool(spec.get("strict_raci")) and raci_warnings:
        raise TemplateInputError(f"{where}: {raci_warnings[0]['message']}")
    has_compound_ar = False
    for ri, row in enumerate(tasks):
        if not isinstance(row, dict) or not str(row.get("name") or "").strip():
            raise TemplateInputError(f"{where}: tasks[{ri}] requires 'name'")
        vals = row.get("assignments") or []
        if not isinstance(vals, list) or len(vals) != len(roles):
            raise TemplateInputError(f"{where}: tasks[{ri}].assignments must match roles count")
        if any(_raci_token(code) in _COMPOUND_AR for code in vals):
            has_compound_ar = True
    p = _pal(colors)
    tstyle = str(spec.get("table_style") or spec.get("style_variant") or "bottom_rule_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    pad = 8.0
    hdr_h = 40.0
    legend_h = 30.0

    def table_height(rows):
        fixed = pad * 2 + hdr_h + 10 + legend_h * rows
        row_h = min(46.0, max(34.0, (float(spec.get("_max_height") or 430.0) - fixed) / len(tasks)))
        return row_h, round(fixed + len(tasks) * row_h, 1)

    row_h, H = table_height(1)
    target = joint_height(spec, where)
    if target:
        # At fixed slot width, reducing the viewBox width to w*h/target
        # enlarges every glyph and ownership mark uniformly. Recompute
        # cells and legend against that narrower native coordinate system.
        if target < H:
            raise TemplateInputError(f"{where}: insufficient height to enlarge the focal matrix")
        W = math.floor(W * H / target)

    legend, rows, measure = _raci_legend(W, pad + 6, has_compound_ar, target, where)
    if rows > 1:
        row_h, H = table_height(rows)
        if fit_focal:
            slot_w, slot_h = spec["_slot_width"], spec["_max_height"]
            # Keep all labels at their original native sizes. A narrower
            # viewBox scales the whole drawing at its given physical width.
            # Cap displayed body type at 18px and budget for viewBox rounding.
            fitted = math.ceil(max(_raci_min_width(spec, pad, measure, legend, rows),
                                   slot_w * 13 / 18, slot_w * H / (slot_h - 1)))
            if fitted < W:
                W = fitted
                legend, rows, measure = _raci_legend(W, pad + 6, has_compound_ar, target, where)
                # Allow at most one badge diameter of whitespace per row.
                available = (slot_h - 1) * W / slot_w - 2 * pad - 10
                pitch = min(56 / row_h, available / (hdr_h + len(tasks) * row_h + rows * legend_h))
                hdr_h, row_h, legend_h = hdr_h * pitch, row_h * pitch, legend_h * pitch
                H = round(2 * pad + 10 + hdr_h + len(tasks) * row_h + rows * legend_h, 1)
    task_w = round(W * 0.34, 1)
    role_w = (W - pad * 2 - task_w) / len(roles)
    if role_w < 2 * min(14, row_h * .36) + 4:
        raise TemplateInputError(f"{where}: insufficient width for role badges")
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
    task_label = _cell_label(spec.get("task_header", "关键活动 / 交付物"), task_w - 20, 13.5, True,
                             measure, f"{where}.task_header")
    els.append(f'<text x="{hx + 12:.1f}" y="{hy + hdr_h / 2 + 5:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_fg}">{_esc(task_label)}</text>')
    for ci, rname in enumerate(roles):
        cx = hx + task_w + ci * role_w + role_w / 2
        role_label = _cell_label(rname, role_w - 12, 13, True, measure, f"{where}.roles[{ci}]")
        els.append(f'<text x="{cx:.1f}" y="{hy + hdr_h / 2 + 5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{hdr_fg}">{_esc(role_label)}</text>')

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

    for ri, row in enumerate(tasks):
        ry = hy + hdr_h + ri * row_h
        row_bg = "#F8FAFC" if (tstyle == "header_tinted_zebra" and ri % 2 == 1) else "#FFFFFF"
        els.append(f'<rect x="{hx:.1f}" y="{ry:.1f}" width="{W - pad * 2:.1f}" height="{row_h:.1f}" fill="{row_bg}"/>')
        bw = 1.8 if (tstyle == "booktabs_academic" and ri == len(tasks) - 1) else (1.0 if tstyle in {"full_grid_white", "bottom_rule_white"} else 0.8)
        els.append(f'<line x1="{hx:.1f}" y1="{ry + row_h:.1f}" x2="{W - pad:.1f}" y2="{ry + row_h:.1f}" stroke="{line_col}" stroke-width="{bw}"/>')
        name = _cell_label(row["name"], task_w - 20, 13, True, measure, f"{where}.tasks[{ri}].name")
        els.append(f'<text x="{hx + 12:.1f}" y="{ry + row_h / 2 + 5:.1f}" font-family="{p["font"]}" font-size="13" font-weight="600" fill="{p["ink"]}">{_esc(name)}</text>')
        for ci, code in enumerate(row["assignments"]):
            token = _raci_token(code)
            cx = hx + task_w + ci * role_w + role_w / 2
            cy = ry + row_h / 2
            if token in badge_map:
                fg, bg = badge_map[token]
                rad = min(14.0, row_h * 0.36)
                els.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="{bg}" stroke="{fg}" stroke-width="1.4"/>')
                els.append(f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{fg}">{_esc(token)}</text>')
            elif token in _COMPOUND_AR:
                if role_w < 2 * (12 + min(11, row_h * .28) + 3) + 4:
                    raise TemplateInputError(f"{where}.roles[{ci}]: insufficient width for a compound badge")
                pair = ("A", "R") if token.startswith("A") else ("R", "A")
                els.extend(_draw_compound_ar_badge(cx, cy, pair, compact=False))
            elif token and token != "-":
                label = _cell_label(token, role_w - 10, 13, True, measure,
                                    f"{where}.tasks[{ri}].assignments[{ci}]")
                els.append(f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="600" fill="{p["ink"]}">{_esc(label)}</text>')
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
    for code, desc, lx, index in legend:
        ly = hy + hdr_h + len(tasks) * row_h + 18 + (legend_h - 30) / 2 + index * legend_h
        if code == "A/R":
            els.extend(_draw_compound_ar_badge(lx + 22.0, ly, ("A", "R"), compact=True))
            els.append(f'<text x="{lx + 50:.1f}" y="{ly + 4.5:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{desc}</text>')
        else:
            fg, bg = badge_map[code]
            els.append(f'<circle cx="{lx + 11:.1f}" cy="{ly:.1f}" r="10.5" fill="{bg}" stroke="{fg}" stroke-width="1.2"/>')
            els.append(f'<text x="{lx + 11:.1f}" y="{ly + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{fg}">{code}</text>')
            els.append(f'<text x="{lx + 27:.1f}" y="{ly + 4.5:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{desc}</text>')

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

def _card_rows(items, field, fit, room, first, last, preferred, *, size=13):
    """Measure every body line, preserving the original pitch where it fits."""
    if not isinstance(items, list):
        raise TemplateInputError(f"{field}: expected a list")
    if not items:
        return []
    line_pitch = math.ceil(size * 1.45)
    limit = math.floor((last - first) / line_pitch) + 1
    if len(items) > limit:
        raise TemplateInputError(f"{field}: complete list exceeds card capacity")
    bands = []
    for i, item in enumerate(items):
        path = f"{field}[{i}]"
        if isinstance(item, dict):
            path += ".text"
            item = item.get("text")
        text = _card_field(item, path, required=True)
        lines = _panel_lines(fit, text, size, room, path, limit=limit - (len(items) - i - 1))
        limit -= len(lines)
        bands.append(lines)
    extra = sum(len(lines) - 1 for lines in bands)
    pitch = min(preferred, (last - first - extra * line_pitch) / max(1, len(items) - 1))
    rows = []
    y = first
    for i, lines in enumerate(bands):
        for j, text in enumerate(lines):
            if j:
                y += line_pitch
            rows.append((i, j, text, y))
        y += pitch
    return rows


def swot_grid_svg(spec: dict, colors: dict, *, where: str = "swot_grid") -> tuple[str, float, float]:
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "top_accent_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    max_h = float(spec.get("_max_height") or 440.0)
    H = round(max(280.0, min(430.0, max_h)), 1)
    pad, gap = 10.0, 14.0
    cw = (W - pad * 2 - gap) / 2
    ch = (H - pad * 2 - gap) / 2
    fit = _panel_breaker(_panel_measure())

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
        path = f"{where}.{key}"
        title = raw.get("title", default_title) if isinstance(raw, dict) else default_title
        items = raw.get("items", []) if isinstance(raw, dict) else raw
        if not isinstance(items, list) or not items:
            raise TemplateInputError(f"{path}.items: requires a non-empty list")
        title = _card_field(title, f"{path}.title", required=True)
        headers = _panel_lines(fit, title, 14, cw - 28, f"{path}.title", bold=True,
                               limit=1 if style_v == "dark_header_body" else max(1, int((ch - 43) / 21)))
        x = pad + gx * (cw + gap)
        y = pad + gy * (ch + gap)
        els.extend(render_styled_card_svg(x, y, cw, ch, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], is_focal=(key in {"strengths", "weaknesses"})))
        band = col if key in {"strengths", "weaknesses"} else p["ink"]
        bg = soft if style_v == "soft_tinted_flat" else p["white"]
        hdr_ink = _panel_ink("#FFFFFF", band) if style_v == "dark_header_body" else _panel_ink(col, bg)
        ty = y + (19.0 if style_v == "dark_header_body" else 28.0)
        for j, line in enumerate(headers):
            els.append(f'<text x="{x + 14:.1f}" y="{ty + j * 21:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(line)}</text>')
        first = y + (48.0 if style_v == "dark_header_body" else 54.0) + (len(headers) - 1) * 21
        step = min(30.0, max(20.0, (ch - (first - y) - 10) / len(items)))
        for _, j, text, iy in _card_rows(items, f"{path}.items", fit, cw - 40, first, y + ch - 10, step):
            if not j:
                els.append(f'<circle cx="{x + 18:.1f}" cy="{iy - 4:.1f}" r="2.8" fill="{col}"/>')
            els.append(f'<text x="{x + 28:.1f}" y="{iy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(text)}</text>')
    return _svg_wrap(W, H, els)


# ============================================================================
# 3. ui.risk_heatmap (风险概率×影响热力矩阵 3x3 / 5x5)
# ============================================================================

def _risk_labels(risk, idx):
    rid = _panel_text(risk.get("id")) or f"R{idx + 1}"
    name = f"{rid} · {_panel_text(risk.get('title'))}"
    return rid, name, _panel_text(risk.get("mitigation"))


def _risk_columns(risks, width, height):
    """Fit each risk and action together across a shallow register."""
    if len(risks) < 2 or width < 2 * height:
        return None
    pairs = []
    for i, risk in enumerate(risks):
        _, name, action = _risk_labels(risk, i)
        if not action or len(name.splitlines()) > 1 or len(action.splitlines()) > 1:
            return None
        pairs.append((name, f"— {action}"))
    measure = _panel_measure()
    # Preserve native line identity across the initial and joint passes.
    # No item is allowed to wrap into a neighbouring column.
    for size in range(16, 12, -1):
        gutter = 1.5 * size
        pitch = 2 * size
        body = height - 36 - 10
        if body < pitch + 2 * size:
            continue
        widths = [size + max(measure(name, size, True), measure(action, size, False))
                  for name, action in pairs]
        spare = width - 28 - sum(widths) - gutter * (len(pairs) - 1)
        if spare < 0:
            continue
        extra = spare / len(pairs)
        x = 14 + extra / 2 + size
        slots = []
        for (name, action), w in zip(pairs, widths, strict=True):
            slots.append((x, name, action))
            x += w + gutter + extra
        return size, 36 + (body - pitch) / 2, pitch, slots
    return None


def _risk_grid_side(risks, available, preferred, height, measure):
    """Use the spare height of a narrow panel without splitting a risk or its action."""
    required = measure("风险清单与缓解动作", 13.5, True) + 28
    wrapped = False
    for i, risk in enumerate(risks):
        _, name, action = _risk_labels(risk, i)
        parts = [name, f"— {action}"] if action else [name]
        wrapped |= text_width(" ".join(parts), 13, False) > available - preferred - 38
        required = max(required, 38 + max(measure(part, 13, False) for part in parts))
    if not wrapped:
        return preferred, height
    # Only expand a grid when both complete lines still fit the register.
    # A narrower register will use the full measured wrapping plan below.
    side = max(preferred, min(height - 64, available - required))
    return side, min(height, math.ceil(side + 64))


def _heatmap_plan(spec, risks, size, side, register_w, where, measure):
    """Fit complete risk IDs inside their own cell and all actions in the register."""
    fit = _panel_breaker(measure)
    for axis, fallback in (("x_label", "影响程度（低 → 高）"), ("y_label", "发生概率（低 → 高）")):
        _cell_label(spec.get(axis, fallback), side, 13, True, measure, f"{where}.{axis}")
    _cell_label("风险清单与缓解动作", register_w - 28, 13.5, True, measure, where)
    ids = set()
    entries = []
    for i, risk in enumerate(risks):
        owner = f"{where}.risks[{i}]"
        rid, name, action = _risk_labels(risk, i)
        if rid in ids or len(rid.splitlines()) > 1:
            raise TemplateInputError(f"{owner}.id: expected unique single-line risk IDs")
        ids.add(rid)
        values = []
        for key in ("impact", "likelihood"):
            raw = risk.get(key, 3)
            if isinstance(raw, str) and raw.strip() in {str(v) for v in range(1, size + 1)}:
                raw = int(raw)
            if type(raw) not in (int, float) or raw not in range(1, size + 1):
                raise TemplateInputError(f"{owner}.{key}: expected an integer in 1..{size}")
            values.append(int(raw))
        label = f"{name} — {action}" if action else name
        # Text starts at +28. Retain a safe single line with 10px of
        # nominal padding and at least 4px beyond the measured ink box.
        if (len(label.splitlines()) == 1 and text_width(label, 13, False) <= register_w - 38
                and measure(label, 13, False) <= register_w - 32):
            lines = [label]
        elif (action and len(label.splitlines()) == 1
              and max(measure(name, 13, False), measure(f"— {action}", 13, False)) <= register_w - 38):
            lines = [name, f"— {action}"]
        else:
            lines = _panel_lines(fit, label, 13, register_w - 38, owner)
        # Reserve the half-diagonal of the ID, its ink margin and the white stroke.
        radius = max(14, math.ceil(math.hypot(measure(rid) / 2, 6.5) + 1.5))
        entries.append((rid, tuple(values), radius, lines))
    extra = sum((len(lines) - 1) * 19 for _, _, _, lines in entries)
    if 54 + extra + 22 * (len(risks) - 1) > side:
        raise TemplateInputError(f"{where}: insufficient height for all risk actions")
    step = min(38.0, max(22.0, (side - 54 - extra) / len(risks)))
    counts = Counter(cell for _, cell, _, _ in entries)
    seen = Counter()
    slots = []
    for rid, cell, radius, lines in entries:
        n = counts[cell]
        cols = math.ceil(math.sqrt(n))
        rows = math.ceil(n / cols)
        pitch = side / size / cols
        if pitch < 2 * radius + 4:
            raise TemplateInputError(f"{where}: insufficient cell area for {rid}")
        row, col = divmod(seen[cell], cols)
        seen[cell] += 1
        dx = (col - (min(cols, n - row * cols) - 1) / 2) * pitch
        dy = (row - (rows - 1) / 2) * pitch
        slots.append((rid, cell, radius, dx, dy, lines))
    return slots, step


def risk_heatmap_svg(spec: dict, colors: dict, *, where: str = "risk_heatmap") -> tuple[str, float, float]:
    risks = spec.get("risks")
    if not isinstance(risks, list) or not 1 <= len(risks) <= 12:
        raise TemplateInputError(f"{where}: risks requires 1..12 items")
    if any(not isinstance(risk, dict) for risk in risks):
        raise TemplateInputError(f"{where}: risks must be objects")
    grid = spec.get("grid_size", 5)
    if grid not in (3, 5, "3", "5"):
        raise TemplateInputError(f"{where}: grid_size must be 3 or 5")
    size = int(grid)
    p = _pal(colors)
    style_v = str(spec.get("style_variant") or spec.get("card_style") or "solid_outline_white").strip().lower()
    W = float(spec.get("canvas_width", 1120))
    H = round(max(300.0, min(430.0, float(spec.get("_max_height") or 420.0))), 1)
    target = joint_height(spec, where)
    if target:
        H = min(H, target)
    pad = 12.0
    grid_side = min(H - 64.0, W * 0.44)
    gx0, gy0 = pad + 42.0, pad + 14.0
    compressed = target or H > float(spec.get("_max_height") or H)
    measure = _panel_measure()
    if not compressed:
        grid_side, H = _risk_grid_side(risks, W - gx0 - 28 - pad, grid_side, H, measure)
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
    slots, row_step = _heatmap_plan(spec, risks, size, grid_side, rw, where, measure)
    # A stack can offer less than the normal diagram floor. Both its first
    # measurement and any shorter joint retry use the same structured pairs.
    columns = _risk_columns(risks, rw, grid_side) if compressed else None
    els.extend(render_styled_card_svg(rx0, gy0, rw, grid_side, style_variant=style_v, accent_color=p["risk"], soft_fill=p["surface"], border_color=p["border"], dark_color=p["ink"]))
    title_y = gy0 + (18 if style_v == "dark_header_body" else 24)
    title_size = columns[0] + 1 if columns else 13.5
    els.append(f'<text x="{rx0 + 14:.1f}" y="{title_y:.1f}" font-family="{p["font"]}" font-size="{title_size}" font-weight="700" fill="{"#FFFFFF" if style_v == "dark_header_body" else p["ink"]}">风险清单与缓解动作</text>')
    ry = gy0 + 46.0
    for idx, (rid, (imp, lik), radius, dx, dy, lines) in enumerate(slots):
        bx = gx0 + (imp - 0.5) * cell + dx
        by = gy0 + (size - lik + 0.5) * cell + dy
        sev_col = p["risk"] if (imp * lik) / (size * size) >= 0.45 else (p["warn"] if (imp * lik) / (size * size) >= 0.25 else p["accent"])
        ink = _panel_ink("#FFFFFF", sev_col)
        els.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{radius}" fill="{sev_col}" stroke="#FFFFFF" stroke-width="1.5"/>')
        els.append(f'<text x="{bx:.1f}" y="{by + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{ink}">{_esc(rid)}</text>')
        if columns:
            font, top, pitch, positions = columns
            offset, name, action = positions[idx]
            x, y = rx0 + offset, gy0 + top
            els.append(f'<circle cx="{x - .7 * font:.1f}" cy="{y:.1f}" r="{.33 * font:.1f}" fill="{sev_col}"/>')
            _panel_label(els, [name], x, y, p["ink"], font, anchor="start")
            _panel_label(els, [action], x, y + pitch, p["ink"], font, bold=False, anchor="start")
            continue
        els.append(f'<circle cx="{rx0 + 18:.1f}" cy="{ry - 4:.1f}" r="4.5" fill="{sev_col}"/>')
        for j, line in enumerate(lines):
            els.append(f'<text x="{rx0 + 28:.1f}" y="{ry + j * 19:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(line)}</text>')
        ry += row_step + (len(lines) - 1) * 19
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
    H = round(min(420.0, float(spec.get("_max_height", 400.0))), 1)
    pad, gap = 12.0, 12.0
    n = len(levels)
    col_w = (W - pad * 2 - gap * (n - 1)) / n
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    base_y = H - pad - 12.0
    min_h = 135.0
    max_step_h = H - pad * 2 - 42.0
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    previous = 0.0
    dark = style_v == "dark_header_body"
    for idx, lv in enumerate(levels):
        frac = idx / max(1, n - 1)
        owner = f"{where}.levels[{idx}]"
        if not isinstance(lv, dict):
            raise TemplateInputError(f"{owner}: expected a stage object")
        code = _panel_text(lv.get("level")) or f"L{idx + 1}"
        title = _panel_text(lv.get("title"))
        # Test the field boundary before the generic line breaker. A wide
        # Latin code can fit by itself even if a balanced wrap overhangs.
        combined = f"{code} {title}"
        if (not dark and len(code.splitlines()) == len(title.splitlines()) == 1
                and measure(combined, 13.5, True) > col_w - 22
                and max(measure(code, 13.5, True), measure(title, 13.5, True)) <= col_w - 22):
            header = [code, title]
        else:
            header = _panel_lines(fit, combined, 13.5, col_w - 22, f"{owner}.title",
                                  bold=True, limit=1 if dark else 2)
        desc = _panel_text(lv.get("detail")) or _panel_text(lv.get("description"))
        # Preserve a complete single line when its original advance fits
        # the nominal band and its larger measured text frame still clears
        # the trailing rule by 6px after the 12px leading inset.
        if (len(desc.splitlines()) == 1 and text_width(desc, 13, False) <= col_w - 22
                and measure(desc, 13, False) <= col_w - 18):
            detail = [desc]
        else:
            detail = _panel_lines(fit, desc, 13, col_w - 22, f"{owner}.detail")
        traits = lv.get("traits") or []
        if not isinstance(traits, list) or len(traits) > 3:
            raise TemplateInputError(f"{owner}.traits: expected up to 3 labels")
        bullets = [_panel_lines(fit, value, 13, col_w - 24 - measure("· ", 13, False),
                                f"{owner}.traits[{j}]") for j, value in enumerate(traits)]
        desc_y = 52 + (len(header) - 1) * 20
        bullet_y = desc_y + 22 + max(0, len(detail) - 1) * 19
        # Keep the old profile where it fits. A taller early step also
        # raises later steps, rather than reversing their rank.
        end_y = bullet_y + sum(len(lines) * 19 + 3 for lines in bullets) - 22
        sh = max(min_h + frac * (max_step_h - min_h), end_y + 14, previous + 16)
        if sh > max_step_h + 1e-6:
            raise TemplateInputError(f"{owner}: insufficient height for the complete ladder step")
        previous = sh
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
            badge_w = min(84, int(col_w) - 16)
            if badge_w < measure(pill) + 12:
                raise TemplateInputError(f"{owner}.marker: cannot fit the complete marker")
            els.append(f'<rect x="{x + 8:.1f}" y="{y - 26:.1f}" width="{badge_w}" height="22" rx="11" fill="{col}"/>')
            els.append(f'<text x="{x + 8 + badge_w / 2:.1f}" y="{y - 10.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{_panel_ink("#FFFFFF", col)}">{pill}</text>')
        hdr_ink = _panel_ink("#FFFFFF", col if is_cur or is_tgt else p["ink"]) if dark else col
        for j, line in enumerate(header):
            els.append(f'<text x="{x + 12:.1f}" y="{y + (19 if dark else 26) + j * 20:.1f}" font-family="{p["font"]}" font-size="13.5" font-weight="700" fill="{hdr_ink}">{_esc(line)}</text>')
        for j, line in enumerate(detail):
            els.append(f'<text x="{x + 12:.1f}" y="{y + desc_y + j * 19:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(line)}</text>')
        by = y + bullet_y
        for lines in bullets:
            for j, line in enumerate(lines):
                bx = x + 12 + (measure("· ", 13, False) if j else 0)
                els.append(f'<text x="{bx:.1f}" y="{by:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{"" if j else "· "}{_esc(line)}</text>')
                by += 19
            by += 3
    return _svg_wrap(W, H, els)


# ============================================================================
# 5. ui.okr_cascade (OKR / 战略指标拆解树)
# ============================================================================

def _kr_progress(value, field):
    """Validate before conversion to plotting units. Never clamp or round a reading."""
    raw = _card_field(value, field, required=True)
    try:
        pct = Decimal(raw)
    except InvalidOperation as exc:
        raise TemplateInputError(f"{field}: expected a percentage in 0..100") from exc
    if not pct.is_finite() or not 0 <= pct <= 100:
        raise TemplateInputError(f"{field}: expected a percentage in 0..100")
    if pct and not float(pct):
        raise TemplateInputError(f"{field}: progress bar below drawing precision")
    label = str(int(pct)) if pct == int(pct) else str(pct)
    return label, float(pct)


def okr_cascade_svg(spec: dict, colors: dict, *, where: str = "okr_cascade") -> tuple[str, float, float]:
    obj = _card_field(spec.get("objective"), f"{where}.objective")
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
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    _cell_label("OBJECTIVE · 核心目标", ow - 32, 13, True, measure, f"{where}.objective")
    objective = _panel_lines(fit, obj, 15, ow - 32, f"{where}.objective", bold=True,
                             limit=max(1, math.floor((H - 174) / 22)))
    oh += (len(objective) - 1) * 22
    ox, oy = (W - ow) / 2, pad
    els.append(f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{ow:.1f}" height="{oh:.1f}" rx="8" fill="{p["header"]}"/>')
    els.append(f'<text x="{ox + 16:.1f}" y="{oy + 22:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#93C5FD">OBJECTIVE · 核心目标</text>')
    for j, line in enumerate(objective):
        els.append(f'<text x="{ox + 16:.1f}" y="{oy + 45 + j * 22:.1f}" font-family="{p["font"]}" font-size="15" font-weight="700" fill="#FFFFFF">{_esc(line)}</text>')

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
        path = f"{where}.key_results[{idx}]"
        if not isinstance(kr, dict):
            raise TemplateInputError(f"{path}: expected a key result")
        header = f"KR{idx + 1}"
        pct = None
        if "progress" in kr:
            reading, pct = _kr_progress(kr["progress"], f"{path}.progress")
            header += f" · {reading}%"
        _cell_label(header, cw - 24, 13, True, measure, f"{path}.progress")
        title = _card_field(kr.get("title"), f"{path}.title")
        titles = _panel_lines(fit, title, 13, cw - 24, f"{path}.title", bold=True,
                              limit=max(1, int((kr_h - 40) / 19)))
        is_risk = str(kr.get("tone") or "").lower() == "risk"
        col = p["risk"] if is_risk else p["accent"]
        els.extend(render_styled_card_svg(x, kr_y, cw, kr_h, style_variant=style_v, accent_color=col, soft_fill=p["surface"], border_color=p["border"], dark_color=p["ink"], is_focal=is_risk))
        bg = p["surface"] if style_v == "soft_tinted_flat" else p["white"]
        hdr_ink = (_panel_ink("#FFFFFF", col if is_risk else p["ink"])
                   if style_v == "dark_header_body" else _panel_ink(col, bg))
        els.append(f'<text x="{x + 12:.1f}" y="{kr_y + (19 if style_v == "dark_header_body" else 24):.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{hdr_ink}">{_esc(header)}</text>')
        for j, line in enumerate(titles):
            els.append(f'<text x="{x + 12:.1f}" y="{kr_y + 46 + j * 19:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(line)}</text>')
        # A missing reading has no percentage or progress bar. An explicit
        # zero retains both its value and the unfilled track.
        bar_y = kr_y + 58 + (len(titles) - 1) * 19
        if bar_y + (18 if pct is not None else 0) > kr_y + kr_h:
            raise TemplateInputError(f"{path}.title: complete title exceeds card capacity")
        if pct is not None:
            bar_w = cw - 24.0
            els.append(f'<rect x="{x + 12:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="8" rx="4" fill="#E5E7EB"/>')
            if pct > 0:
                filled = bar_w * pct / 100
                if round(filled, 1) == 0:
                    raise TemplateInputError(f"{path}.progress: progress bar below drawing precision")
                els.append(f'<rect x="{x + 12:.1f}" y="{bar_y:.1f}" width="{filled:.1f}" height="8" rx="4" fill="{col}"/>')
        first = bar_y + (30 if pct is not None else 12)
        indent = measure("▸ ", 13, False)
        for _, j, text, iy in _card_rows(kr.get("initiatives", []), f"{path}.initiatives", fit,
                                         cw - 24 - indent, first, kr_y + kr_h - 12, 24):
            tx = x + 12 + (indent if j else 0)
            value = text if j else "▸ " + text
            els.append(f'<text x="{tx:.1f}" y="{iy:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(value)}</text>')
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
    target = joint_height(spec, where)
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    if target:
        H = min(H, target)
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
    # Both boundary badges straddle two lanes. A dedicated right gutter
    # keeps their full ink and margin away from the last stage above/below.
    badge_w, gutter = 60, 0
    if len(layers) != len(active_layers):
        raise TemplateInputError(f"{where}: cannot drop unknown service layers")
    for key, _, boundary, _ in active_layers:
        if not isinstance(layers[key], list) or len(layers[key]) > len(stages):
            raise TemplateInputError(f"{where}.layers.{key}: cells must align with stages")
        if boundary:
            badge_w = max(badge_w, measure("互动线" if key == "frontstage" else "可见线") + 16)
            gutter = badge_w + 10
    if row_h < 20 + 19 + 8:
        raise TemplateInputError(f"{where}: insufficient height for the service lanes")
    col_w = (W - pad * 2 - lbl_w - gutter) / len(stages)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    # Stage headers
    els.append(f'<rect x="{pad:.1f}" y="{pad:.1f}" width="{W - pad * 2:.1f}" height="{hdr_h:.1f}" fill="{p["header"]}"/>')
    els.append(f'<text x="{pad + lbl_w / 2:.1f}" y="{pad + hdr_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">服务蓝图层级</text>')
    for si, st in enumerate(stages):
        sx = pad + lbl_w + si * col_w
        stage = _cell_label(st, col_w - 10, 13, True, measure, f"{where}.stages[{si}]")
        els.append(f'<text x="{sx + col_w / 2:.1f}" y="{pad + hdr_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="#FFFFFF">{_esc(stage)}</text>')

    for li, (key, label, is_boundary_above, bg) in enumerate(active_layers):
        ry = pad + hdr_h + li * row_h
        els.append(f'<rect x="{pad:.1f}" y="{ry:.1f}" width="{W - pad * 2:.1f}" height="{row_h:.1f}" fill="{bg}"/>')
        els.append(f'<rect x="{pad:.1f}" y="{ry:.1f}" width="{lbl_w:.1f}" height="{row_h:.1f}" fill="#F1F5F9" stroke="{p["border"]}" stroke-width="0.8"/>')
        els.append(f'<text x="{pad + lbl_w / 2:.1f}" y="{ry + row_h / 2 + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{label}</text>')
        if is_boundary_above:
            b_col = p["accent"] if key == "frontstage" else p["risk"]
            b_lbl = "互动线" if key == "frontstage" else "可见线"
            els.append(f'<line x1="{pad:.1f}" y1="{ry:.1f}" x2="{W - pad:.1f}" y2="{ry:.1f}" stroke="{b_col}" stroke-width="1.8" stroke-dasharray="6 4"/>')
            badge_x = W - pad - 4 - badge_w
            ink = _panel_ink("#FFFFFF", b_col)
            els.append(f'<rect x="{badge_x:.1f}" y="{ry - 10:.1f}" width="{badge_w}" height="20" rx="4" fill="{b_col}"/>')
            els.append(f'<text x="{badge_x + badge_w / 2:.1f}" y="{ry + 4.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{ink}">{b_lbl}</text>')
        else:
            els.append(f'<line x1="{pad:.1f}" y1="{ry:.1f}" x2="{W - pad:.1f}" y2="{ry:.1f}" stroke="{p["border"]}" stroke-width="0.8"/>')

        cells = layers.get(key) or []
        for si in range(len(stages)):
            txt = _panel_text(cells[si]) if si < len(cells) else ""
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
            field = f"{where}.layers.{key}[{si}]"
            lines = _panel_lines(fit, txt, 13, bw - 12, field)
            cy, ink = by + bh / 2, p["ink"]
            if fstyle == "dark_header_step":
                if len(lines) > 1:
                    raise TemplateInputError(f"{field}: cannot fit a dark flow header")
                cy = by + min(38, max(26, bh * .28)) / 2
                ink = _panel_ink("#FFFFFF", p["accent"] if key == "frontstage" else p["ink"])
            if 19 * len(lines) + 8 > bh:
                raise TemplateInputError(f"{field}: insufficient height for the complete label")
            _panel_label(els, lines, bx + bw / 2, cy, ink, bold=False)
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

def _kanban_headers(columns, measure, fit, cw, where):
    """Keep the WIP count intact and align the start of every column."""
    headings = []
    for i, column in enumerate(columns):
        field = f"{where}.columns[{i}]"
        if not isinstance(column, dict):
            raise TemplateInputError(f"{field}: expected a column object")
        cards = column.get("cards", [])
        if not isinstance(cards, list):
            raise TemplateInputError(f"{field}.cards: expected a list")
        wip = _panel_text(column.get("wip_limit"))
        count = f"({len(cards)}/{wip})" if wip else f"({len(cards)})"
        title = _panel_text(column.get("title"))
        heading = f"{title} {count}".strip()
        if measure(heading) <= cw - 20 and len(heading.splitlines()) == 1:
            headings.append([heading])
        else:
            lines = _panel_lines(fit, title, 13, cw - 20, field, bold=True, limit=2)
            headings.append([*lines, _cell_label(count, cw - 20, 13, True, measure, field)])
    return headings, 34 + 19 * (max(map(len, headings)) - 1)


def _kanban_column(cards, fit, width, available, dark, where):
    """Equalize unconstrained cards, reserving each measured minimum first."""
    if not cards:
        return []
    budget = available - 8 * (len(cards) - 1)
    if budget < 44 * len(cards):
        raise TemplateInputError(f"{where}: insufficient height for all {len(cards)} cards")
    rows, minimum = [], []
    for i, card in enumerate(cards):
        field = f"{where}.cards[{i}]"
        item = card if isinstance(card, dict) else {"title": card}
        title = _panel_lines(fit, item.get("title"), 13, width, f"{field}.title", bold=True)
        if not title:
            raise TemplateInputError(f"{field}: expected a visible card title")
        owner = _panel_lines(fit, item.get("owner"), 13, width, f"{field}.owner")
        # Baselines are 21px from the top and 10px from the bottom.
        # Allow a 21px separation, or an 8px clearance below a dark band.
        body = (59 if dark else 52) + 19 * (len(owner) - 1) if owner else (34 if not dark else 38)
        minimum.append(max(44, body + 19 * (len(title) - 1)))
        rows.append((title, owner, str(item.get("tone") or "").lower()))
    if sum(minimum) > budget:
        raise TemplateInputError(f"{where}: insufficient height for complete titles and owners")
    remaining = budget
    for i, required in enumerate(sorted(minimum, reverse=True)):
        common = min(74.0, remaining / (len(minimum) - i))
        if required <= common:
            break
        remaining -= required
    return [(*row, max(h, common)) for row, h in zip(rows, minimum)]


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
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    headings, header_h = _kanban_headers(columns, measure, fit, cw, where)
    dark = style_v == "dark_header_body"
    room = H - pad * 2 - header_h - 18
    if room < 0:
        raise TemplateInputError(f"{where}: insufficient height for status headings")
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    for ci, col in enumerate(columns):
        x = pad + ci * (cw + gap)
        tone = str(col.get("tone") or "neutral").lower()
        ccol = p["risk"] if tone == "risk" else (p["accent"] if tone == "focus" else (p["success"] if tone == "success" else p["dark"]))
        rows = _kanban_column(col.get("cards", []), fit, cw - 36, room, dark, f"{where}.columns[{ci}]")
        els.append(f'<rect x="{x:.1f}" y="{pad:.1f}" width="{cw:.1f}" height="{H - pad * 2:.1f}" rx="8" fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>')
        els.append(f'<rect x="{x:.1f}" y="{pad:.1f}" width="{cw:.1f}" height="{header_h}" rx="8" fill="{ccol}"/>')
        els.append(f'<rect x="{x:.1f}" y="{pad + header_h - 8:.1f}" width="{cw:.1f}" height="8" fill="{ccol}"/>')
        for j, line in enumerate(headings[ci]):
            baseline = pad + header_h / 2 + 5 + (j - (len(headings[ci]) - 1) / 2) * 19
            els.append(f'<text x="{x + 12:.1f}" y="{baseline:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{_panel_ink("#FFFFFF", ccol)}">{_esc(line)}</text>')

        cy = pad + header_h + 10.0
        for title, owner, ctone, ch in rows:
            kcol = p["risk"] if ctone == "risk" else ccol
            els.extend(render_styled_card_svg(x + 8, cy, cw - 16, ch, style_variant=style_v, accent_color=kcol, soft_fill="#FFFFFF", border_color=p["border"], dark_color=p["ink"], rx=5, is_focal=(ctone == "risk")))
            fill = kcol if ctone == "risk" else p["ink"]
            ink = _panel_ink("#FFFFFF", fill) if dark else p["ink"]
            if dark and len(title) > 1:
                els.append(f'<rect x="{x + 8:.1f}" y="{cy + 28:.1f}" width="{cw - 16:.1f}" height="{19 * (len(title)-1)}" fill="{fill}"/>')
            for j, line in enumerate(title):
                baseline = cy + (18 if dark else 21) + j * 19
                els.append(f'<text x="{x + 20:.1f}" y="{baseline:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{ink}">{_esc(line)}</text>')
            for j, line in enumerate(owner):
                baseline = cy + ch - 10 - (len(owner) - 1 - j) * 19
                els.append(f'<text x="{x + 20:.1f}" y="{baseline:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["muted"]}">{_esc(line)}</text>')
            cy += ch + 8.0
    return _svg_wrap(W, H, els)


# ============================================================================
# 9. ui.option_cards (多方案/档位精选对比卡)
# ============================================================================

def _option_bands(options, cw, height, pad, dark, where, *, size=13, first_index=0, compact=False) -> dict:
    """Measure the whole comparison before choosing a shared badge and value row."""
    measure = _panel_measure()
    fit = _panel_breaker(measure)
    line_pitch = math.ceil(size * 1.45)
    line_limit = math.floor((height - 2 * pad) / line_pitch)
    title_size = max(14, size)
    title_pitch = math.ceil(title_size * 1.45)
    feature_x = max(34, 16 + max(measure(symbol, size, True) for symbol in ("✓", "✕")) + 4) if size > 13 else 34
    cards: list[dict] = []
    separate = False
    for idx, opt in enumerate(options, first_index):
        path = f"{where}.options[{idx}]"
        if not isinstance(opt, dict):
            raise TemplateInputError(f"{path}: expected an option card")
        is_rec = opt.get("recommended", False)
        if not isinstance(is_rec, bool):
            raise TemplateInputError(f"{path}.recommended: expected a boolean")
        title = _card_field(opt.get("title", f"方案 {idx + 1}"), f"{path}.title", required=True)
        headers = _panel_lines(fit, title, title_size, cw - 28, f"{path}.title", bold=True,
                               limit=1 if dark else line_limit)
        badge = _card_field(opt.get("badge"), f"{path}.badge") or ("推荐方案" if is_rec else "")
        badge_w = 0
        if badge:
            _cell_label(badge, cw - 32, 13, True, measure, f"{path}.badge")
            badge_w = max(min(82, math.floor(cw - 20)), measure(badge, 13, True) + 12)
            # Keep a 12px horizontal gutter. Do not narrow every line to
            # accommodate a badge that occupies only one row.
            if max(measure(line, title_size, True) for line in headers[:2]) + 14 + 12 + badge_w + 10 > cw:
                separate = True
        hero = _card_field(opt.get("headline_value"), f"{path}.headline_value")
        heroes = _panel_lines(fit, hero, 24, cw - 28, f"{path}.headline_value", bold=True, limit=line_limit)
        subtitles = []
        for key in ("subtitle", "summary", "text"):
            sub = _card_field(opt.get(key), f"{path}.{key}")
            subtitles.extend(_panel_lines(fit, sub, size, cw - 28, f"{path}.{key}", limit=line_limit))
        foot = _card_field(opt.get("verdict"), f"{path}.verdict")
        footer = _panel_lines(fit, foot, size, cw - 28, f"{path}.verdict", bold=True, limit=line_limit)
        fy = height - pad - max(14, size) - max(0, len(footer) - 1) * line_pitch
        cards.append(dict(path=path, recommended=is_rec, badge=badge, badge_w=badge_w, headers=headers,
                          heroes=heroes, subtitles=subtitles, footer=footer, fy=fy,
                          last=fy - (line_pitch + 3 if footer else 0),
                          features=opt.get("features", [])))

    def extra(key, pitch):
        return max(0, max(len(card[key]) for card in cards) - 1) * pitch

    # A dark skin already has a fixed 28px title stripe. Put the badge
    # below it, otherwise reserve the upper row for the badge. The next
    # text starts at least 8px below its lower edge, in every column.
    badge_y = pad + (34 if dark and separate else 7)
    shift = 12 + title_size if separate else 0
    ty = pad + (19 if dark else 26 + shift)
    hero_y = pad + 64 + shift + extra("headers", title_pitch)
    if compact and separate and not dark:
        # The badge still clears the title. In a tight column, reserve the
        # title descender, 4px clearance and the full 24px value ascender.
        hero_y = ty + extra("headers", title_pitch) + math.ceil(.3 * title_size + 4 + 24)
    sub_y = hero_y + max(22, math.ceil(1.65 * size)) + extra("heroes", 35)
    rule_y = sub_y + math.ceil(.9 * size) + extra("subtitles", line_pitch)
    first = rule_y + max(24, size * 1.75)
    pitch = max(28, 2 * size)
    for card in cards:
        path = card["path"]
        if rule_y > card["last"]:
            raise TemplateInputError(f"{path}.title / headline_value / subtitle / verdict: complete content exceeds card capacity")
        card["rows"] = _card_rows(card["features"], f"{path}.features", fit,
                                  cw - feature_x - 12, first, card["last"], pitch, size=size)
    # Align subsequent features across cards as well if the union of their
    # wrapped lines fits. Independent lists still share the first baseline.
    offsets = {}
    for card in cards:
        for i, j, _, _ in card["rows"]:
            offsets[i] = max(offsets.get(i, 0), j)
    extra_lines = [0]
    for i in range(len(offsets)):
        extra_lines.append(extra_lines[-1] + offsets[i])
    for card in cards:
        if card["rows"]:
            i, j, _, _ = card["rows"][-1]
            if i:
                pitch = min(pitch, (card["last"] - first - (extra_lines[i] + j) * line_pitch) / i)
    if pitch >= line_pitch:
        for card in cards:
            card["rows"] = [(i, j, text, first + i * pitch + (extra_lines[i] + j) * line_pitch)
                            for i, j, text, _ in card["rows"]]
    return dict(cards=cards, badge_y=badge_y, ty=ty, hero_y=hero_y, sub_y=sub_y, rule_y=rule_y,
                separate=separate, size=size, line_pitch=line_pitch, title_size=title_size,
                title_pitch=title_pitch, feature_x=feature_x)


def _option_plans(options, cw, height, pad, dark, where):
    try:
        plan = _option_bands(options, cw, height, pad, dark, where)
    except TemplateInputError:
        # A long subtitle or a separate badge must not consume the space
        # another column needs for its own list. Recheck every complete
        # card at the original type size, preserving indices and errors.
        return [_option_bands([opt], cw, height, pad, dark, where, first_index=i, compact=True)
                for i, opt in enumerate(options)]
    # In tall, narrow columns retry at body size only when every list has
    # at least two body rows to spare. Do not wrap a previously fitted
    # title or grow the canvas just to obtain larger text.
    spare = [card["last"] - card["rows"][-1][-1] for card in plan["cards"] if card["rows"]]
    if plan["separate"] and 2 * cw < height and spare and min(spare) >= 2 * 32:
        try:
            larger = _option_bands(options, cw, height, pad, dark, where, size=16)
        except TemplateInputError:
            pass
        else:
            if all(len(new["headers"]) <= len(old["headers"]) and len(new["footer"]) <= len(old["footer"])
                   for old, new in zip(plan["cards"], larger["cards"], strict=True)):
                plan = larger
    return [plan]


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
    plans = _option_plans(options, cw, H, pad, style_v == "dark_header_body", where)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']
    pairs = ((plan, card) for plan in plans for card in plan["cards"])
    for idx, (plan, card) in enumerate(pairs):
        badge_y, ty, hero_y, sub_y, rule_y = (plan[key] for key in ("badge_y", "ty", "hero_y", "sub_y", "rule_y"))
        size, line_pitch = plan["size"], plan["line_pitch"]
        title_size, title_pitch, feature_x = plan["title_size"], plan["title_pitch"], plan["feature_x"]
        x = pad + idx * (cw + gap)
        is_rec = card["recommended"]
        col = p["accent"] if is_rec else p["dark"]
        soft = p["accent_soft"] if is_rec else p["surface"]
        els.extend(render_styled_card_svg(x, pad, cw, H - pad * 2, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=is_rec))
        badge, badge_w = card["badge"], card["badge_w"]
        if badge:
            els.append(f'<rect x="{x + cw - 10 - badge_w:.1f}" y="{badge_y:.1f}" width="{badge_w}" height="22" rx="11" fill="{p["accent"]}"/>')
            els.append(f'<text x="{x + cw - 10 - badge_w / 2:.1f}" y="{badge_y + 15.5:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{_panel_ink("#FFFFFF", p["accent"])}">{_esc(badge)}</text>')
        bg = soft if style_v == "soft_tinted_flat" else p["white"]
        body_ink = _panel_ink(col, bg)
        hdr_ink = (_panel_ink("#FFFFFF", col if is_rec else p["ink"])
                   if style_v == "dark_header_body" else _panel_ink(p["ink"], bg))
        for j, text in enumerate(card["headers"]):
            els.append(f'<text x="{x + 14:.1f}" y="{ty + title_pitch * j:.1f}" font-family="{p["font"]}" font-size="{title_size}" font-weight="700" fill="{hdr_ink}">{_esc(text)}</text>')
        for j, text in enumerate(card["heroes"]):
            els.append(f'<text x="{x + 14:.1f}" y="{hero_y + j * 35:.1f}" font-family="{p["font"]}" font-size="24" font-weight="700" fill="{body_ink}">{_esc(text)}</text>')
        for j, text in enumerate(card["subtitles"]):
            els.append(f'<text x="{x + 14:.1f}" y="{sub_y + line_pitch * j:.1f}" font-family="{p["font"]}" font-size="{size}" fill="{p["muted"]}">{_esc(text)}</text>')
        els.append(f'<line x1="{x + 14:.1f}" y1="{rule_y:.1f}" x2="{x + cw - 14:.1f}" y2="{rule_y:.1f}" stroke="{p["border"]}" stroke-width="1"/>')
        feats = card["features"]
        for i, j, text, y in card["rows"]:
            if not j:
                ok = feats[i].get("included", True) if isinstance(feats[i], dict) else True
                if not isinstance(ok, bool):
                    raise TemplateInputError(f"{card['path']}.features[{i}].included: expected a boolean")
                sym, scol = ("✓", p["success"]) if ok else ("✕", p["risk"])
                els.append(f'<text x="{x + 16:.1f}" y="{y:.1f}" font-family="{p["font"]}" font-size="{size}" font-weight="700" fill="{scol}">{sym}</text>')
            els.append(f'<text x="{x + feature_x:.1f}" y="{y:.1f}" font-family="{p["font"]}" font-size="{size}" fill="{p["ink"]}">{_esc(text)}</text>')
        for j, text in enumerate(card["footer"]):
            els.append(f'<text x="{x + 14:.1f}" y="{card["fy"] + j * line_pitch:.1f}" font-family="{p["font"]}" font-size="{size}" font-weight="700" fill="{body_ink}">{_esc(text)}</text>')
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
    fit = _panel_breaker(_panel_measure())
    verdict = _panel_lines(fit, spec.get("verdict"), 13, W - 56, f"{where}.verdict", bold=True)
    verdict_h = 46.0 + 19 * (len(verdict) - 1) if verdict else 0.0
    H = round(min(420.0, float(spec.get("_max_height", 400.0))), 1)
    pad, gap = 12.0, 20.0
    cw = (W - pad * 2 - gap) / 2
    bh = H - pad * 2 - (verdict_h + 12.0 if verdict else 0.0)
    els = [f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#FFFFFF"/>']

    sides = (
        (spec.get("pros_title", "正向收益与优势 (+)"), pros, p["success"], p["success_soft"], "+", pad),
        (spec.get("cons_title", "成本约束与风险 (−)"), cons, p["risk"], p["risk_soft"], "−", pad + cw + gap),
    )
    for title, items, col, soft, sym, sx in sides:
        owner = f"{where}.{'pros' if sym == '+' else 'cons'}"
        if len(items) > 5:
            raise TemplateInputError(f"{owner}: expected up to 5 items")
        dark = style_v == "dark_header_body"
        heading = _panel_lines(fit, title, 14, cw - 30, f"{owner}_title", bold=True, limit=1 if dark else 2)
        rows = [_panel_lines(fit, item.get("text") if isinstance(item, dict) else item,
                             13, cw - 52, f"{owner}[{i}]") for i, item in enumerate(items)]
        if any(not lines for lines in rows):
            raise TemplateInputError(f"{owner}: each item requires visible text")
        extra = max(0, len(heading) - 1) * 21
        step = min(44.0, max(26.0, (bh - 66.0) / len(items)))
        reflow = extra or any(len(row) > 1 for row in rows) or 66 + step * (len(items) - 1) > bh
        room = bh - 46 - extra - sum(len(row) * 19 for row in rows)
        spacing = room / (len(items) + 1)
        if reflow and spacing < 8:
            raise TemplateInputError(f"{owner}: insufficient height for all item rows")
        els.extend(render_styled_card_svg(sx, pad, cw, bh, style_variant=style_v, accent_color=col, soft_fill=soft, border_color=p["border"], dark_color=p["ink"], rx=8, is_focal=True))
        hdr_ink = _panel_ink("#FFFFFF", col) if dark else col
        for j, line in enumerate(heading):
            els.append(f'<text x="{sx + 16:.1f}" y="{pad + (19 if dark else 28) + j * 21:.1f}" font-family="{p["font"]}" font-size="14" font-weight="700" fill="{hdr_ink}">{_esc(line)}</text>')
        # The sign stays level with the first line, even on multi-line items.
        iy = pad + (42 + extra + spacing + 13.5 if reflow else 56.0)
        for lines in rows:
            els.append(f'<circle cx="{sx + 24:.1f}" cy="{iy - 4:.1f}" r="9" fill="{soft}" stroke="{col}" stroke-width="1.2"/>')
            els.append(f'<text x="{sx + 24:.1f}" y="{iy:.1f}" text-anchor="middle" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{col}">{sym}</text>')
            for j, line in enumerate(lines):
                els.append(f'<text x="{sx + 40:.1f}" y="{iy + j * 19:.1f}" font-family="{p["font"]}" font-size="13" fill="{p["ink"]}">{_esc(line)}</text>')
            iy += len(lines) * 19 + spacing if reflow else step

    if verdict:
        vy = pad + bh + 12.0
        els.append(f'<rect x="{pad:.1f}" y="{vy:.1f}" width="{W - pad * 2:.1f}" height="{verdict_h:.1f}" rx="6" fill="{p["accent_soft"]}" stroke="{p["accent"]}" stroke-width="1.3"/>')
        for j, line in enumerate(verdict):
            els.append(f'<text x="{pad + 16:.1f}" y="{vy + 28 + j * 19:.1f}" font-family="{p["font"]}" font-size="13" font-weight="700" fill="{p["ink"]}">{_esc(line)}</text>')
    return _svg_wrap(W, H, els)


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
