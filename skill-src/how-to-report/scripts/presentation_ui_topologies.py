"""Parameterized flow, schedule/Gantt, and structural topology diagrams compiled to native canvas_svg.

Expands presentation_ui_diagrams.py with 9 high-reuse visual structures derived from
consulting templates and topology patterns, all obeying black/gray/white structural primary
+ 10-15% semantic accents, balanced wrapping, zero truncation, and native PowerPoint shapes:

Flow & Schedule (group: diagram):
- process_flow: flowchart with start/step/decision diamond/end nodes and labeled branches
- swimlane_flow: cross-functional lanes x stages grid with orthogonal dependency arrows
- gantt_roadmap: calendar Gantt with groups, progress, baseline slippage, diamonds, status line, dependencies

Structure & Topology (group: topology):
- house_pillars: strategic house (pitched roof + optional beam + 2-4 pillars + foundation + optional side rail)
- architecture_frame: layered architecture frame with grouped modules + optional left/right rails
- tree_diagram: top-down or left-right multi-branch hierarchy / MECE breakdown tree
- decision_tree: binary decision tree (question -> yes/no labeled branches -> outcome leaves)
- cycle_loop: 3-6 stage clockwise flywheel with central core and aligned callouts
- quadrant_matrix: 2x2 strategic quadrant chart with directional axes and plotted items
"""
from __future__ import annotations

from datetime import date, timedelta
import math
from xml.sax.saxutils import escape

from presentation_ui_diagrams import (
    DEFAULT_WIDTH,
    FONT,
    _Svg,
    _ink,
    _items,
    _tint,
    _width,
    text_width,
    wrap,
)
from report_ppt import TemplateInputError


def _poly(svg: _Svg, points, fill, *, stroke=None, sw=1.5, tag="pg"):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    extra = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    svg.parts.append(f'<polygon id="{svg._id(tag)}" points="{pts}" fill="{fill}"{extra}/>')
    for _, y in points:
        svg._grow(y)


def _arrow_tip(svg: _Svg, x, y, direction, color, *, size=8, tag="ah"):
    if direction == "right":
        pts = [(x - size * 1.4, y - size * 0.75), (x, y), (x - size * 1.4, y + size * 0.75)]
    elif direction == "left":
        pts = [(x + size * 1.4, y - size * 0.75), (x, y), (x + size * 1.4, y + size * 0.75)]
    elif direction == "down":
        pts = [(x - size * 0.75, y - size * 1.4), (x, y), (x + size * 0.75, y - size * 1.4)]
    else:
        pts = [(x - size * 0.75, y + size * 1.4), (x, y), (x + size * 0.75, y + size * 1.4)]
    _poly(svg, pts, color, tag=tag)


def _tone_style(tone, colors):
    if tone == "focus" or tone == "recommend":
        return colors["dark"], colors["white"], colors["dark"]
    if tone == "accent":
        return colors["accent"], _ink(colors["accent"]), colors["accent"]
    if tone == "risk":
        return colors["risk_soft"], colors["risk"], colors["risk"]
    return colors["white"], colors["dark"], colors["dark"]


def _with_prefix(prefix: str, text, alt_prefixes: tuple[str, ...] = ()) -> str:
    """Attach a built-in Chinese label prefix idempotently (never renders '建议：建议 A：')."""
    s = str(text or "").strip()
    if not s:
        return prefix
    checks = (prefix, prefix.replace("：", ":"), *alt_prefixes)
    for chk in checks:
        if chk and s.startswith(chk):
            return s
    return f"{prefix}{s}"


def _badge_pill(svg: _Svg, cx, cy, label, bg, fg, *, size=13, stroke=None, tag="pill"):
    tw = text_width(label, size, True)
    pw = tw + 16
    ph = size + 8
    svg.rect(cx - pw / 2, cy - ph / 2, pw, ph, bg, stroke=stroke, sw=1 if stroke else 0, rx=4, tag=tag)
    svg.text(cx, cy + 0.5, label, size, fg, bold=True, anchor="middle", tag=tag + "t")


# ============================================================================
# 1. process_flow (流程图: 支持步骤、判断菱形、主干+分支)
# ============================================================================

def process_flow_svg(spec, colors, where="process_flow"):
    nodes = _items(spec, "nodes", 2, 16, where)
    W = _width(spec)
    by_id = {}
    for i, n in enumerate(nodes):
        nid = str(n.get("id") or f"n{i + 1}")
        if nid in by_id:
            raise TemplateInputError(f"{where}: duplicate node id {nid!r}")
        if not n.get("label"):
            raise TemplateInputError(f"{where}: nodes[{i}].label is required")
        kind = n.get("kind", "step")
        if kind not in {"start", "step", "decision", "end"}:
            raise TemplateInputError(f"{where}: nodes[{i}].kind must be start/step/decision/end")
        lane = int(n.get("lane", 0))
        if lane not in (0, 1):
            raise TemplateInputError(f"{where}: nodes[{i}].lane must be 0 (main) or 1 (branch)")
        by_id[nid] = {**n, "id": nid, "kind": kind, "lane": lane, "order": i}

    raw_edges = spec.get("edges")
    if raw_edges is None:
        ids = [n["id"] for n in by_id.values()]
        edges = [{"from": a, "to": b} for a, b in zip(ids, ids[1:])]
    else:
        edges = _items(spec, "edges", 1, 28, where)
        for j, e in enumerate(edges):
            if e.get("from") not in by_id or e.get("to") not in by_id:
                raise TemplateInputError(f"{where}: edges[{j}] references unknown node ID")
        if not spec.get("allow_orphan"):
            in_deg = {nid: 0 for nid in by_id}
            out_deg = {nid: 0 for nid in by_id}
            for e in edges:
                out_deg[e["from"]] += 1
                in_deg[e["to"]] += 1
            orphans = [nid for nid in by_id if in_deg[nid] == 0 and out_deg[nid] == 0]
            if orphans:
                raise TemplateInputError(f"{where}: disconnected orphan node(s) {orphans} have no edges (add edges or set allow_orphan=true)")
            bad_end = [nid for nid, n in by_id.items() if n["kind"] == "end" and in_deg[nid] == 0]
            if bad_end:
                raise TemplateInputError(f"{where}: end node(s) {bad_end} have no incoming edge (broken flow link)")
            bad_start = [nid for nid, n in by_id.items() if n["kind"] == "start" and out_deg[nid] == 0]
            if bad_start:
                raise TemplateInputError(f"{where}: start node(s) {bad_start} have no outgoing edge (broken flow link)")

    # Assign horizontal column slot: lane 0 flows sequentially; lane 1 aligns under its source (or explicit col).
    main_nodes = [n for n in by_id.values() if n["lane"] == 0]
    branch_nodes = [n for n in by_id.values() if n["lane"] == 1]
    if not main_nodes:
        raise TemplateInputError(f"{where}: requires at least one node on lane 0")
    col_of = {}
    for idx, n in enumerate(main_nodes):
        col_of[n["id"]] = int(n["col"]) if "col" in n else idx
    used_bcols = set()
    for n in branch_nodes:
        if "col" in n:
            c = int(n["col"])
        else:
            inc = next((col_of[e["from"]] for e in edges if e["to"] == n["id"] and e["from"] in col_of), 0)
            c = inc
            while c in used_bcols:
                c += 1
        used_bcols.add(c)
        col_of[n["id"]] = c

    ncols = max(col_of.values()) + 1
    gap_x = max(32.0, min(68.0, W * (0.036 if ncols >= 7 else 0.055)))
    slot_w = (W - gap_x * max(0, ncols - 1)) / ncols
    if slot_w < 98:
        raise TemplateInputError(f"{where}: too many columns ({ncols}) for canvas width {W}; limit main chain to <=8 steps")

    svg = _Svg(W, spec.get("_prefix", "pf"))
    has_branch = bool(branch_nodes)
    # Detect wide horizontal edge labels so we reserve top headroom and lift pills cleanly above boxes (zero text collision).
    has_wide_horiz_lbl = False
    for e in edges:
        a, b = by_id[e["from"]], by_id[e["to"]]
        lbl = str(e.get("label") or "").strip()
        if lbl and a["lane"] == b["lane"] and col_of[b["id"]] == col_of[a["id"]] + 1:
            pill_w_est = text_width(lbl, 14, True) + 20.0
            if pill_w_est > gap_x - 8.0:
                has_wide_horiz_lbl = True
                break
    row_h = 124.0 if (not has_branch and ncols <= 5) else 112.0
    y_main = 64.0 if has_wide_horiz_lbl else (56.0 if not has_branch else 38.0)
    y_branch = y_main + row_h + 74.0
    boxes = {}

    for n in by_id.values():
        col = col_of[n["id"]]
        cx = col * (slot_w + gap_x) + slot_w / 2
        cy = (y_main if n["lane"] == 0 else y_branch) + row_h / 2
        kind = n["kind"]
        tone = n.get("tone", "neutral")
        if kind == "decision":
            dw = min(slot_w * 0.96, 184.0)
            dh = 104.0
            pts = [(cx, cy - dh / 2), (cx + dw / 2, cy), (cx, cy + dh / 2), (cx - dw / 2, cy)]
            stroke = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
            fill = colors["risk_soft"] if tone == "risk" else colors["white"]
            _poly(svg, pts, fill, stroke=stroke, sw=2.0, tag="dia")
            lines = wrap(n["label"], 15, dw * 0.62, 2, f"{where}.{n['id']}.label", bold=True)
            ty = cy - (len(lines) - 1) * 10
            for ln in lines:
                svg.text(cx, ty, ln, 15, colors["ink"], bold=True, anchor="middle", tag="dt")
                ty += 20
            boxes[n["id"]] = (cx - dw / 2, cy - dh / 2, dw, dh, cx, cy)
        else:
            bh = 104.0 if (not has_branch and ncols <= 5) else 88.0
            rx = 24 if kind in {"start", "end"} else 6
            if kind in {"start", "end"} and tone == "neutral":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            else:
                fill, fg, stroke = _tone_style(tone, colors)
            x0, y0 = cx - slot_w / 2, cy - bh / 2
            fstyle = str(spec.get("flow_style") or spec.get("style_variant") or "").strip().lower()
            if fstyle and kind == "step":
                if fstyle == "bottom_rule_white":
                    svg.rect(x0, y0, slot_w, bh, colors["white"], stroke="none", sw=0, rx=0, tag="st")
                    svg.line(x0, y0 + bh, x0 + slot_w, y0 + bh, stroke, sw=2.2, tag="bot")
                elif fstyle == "boxed_outline_white":
                    svg.rect(x0, y0, slot_w, bh, colors["white"], stroke=stroke, sw=1.8 if tone != "neutral" else 1.4, rx=rx, tag="st")
                elif fstyle == "soft_flat":
                    svg.rect(x0, y0, slot_w, bh, colors["surface"] if tone == "neutral" else fill, stroke="none", sw=0, rx=rx, tag="st")
                elif fstyle == "minimal_numbered":
                    svg.rect(x0, y0, slot_w, bh, colors["white"], stroke="none", sw=0, rx=0, tag="st")
                    svg.line(x0, y0, x0 + slot_w, y0, stroke, sw=2.0, tag="top")
                else:  # dark_header_step
                    svg.rect(x0, y0, slot_w, bh, colors["white"], stroke=stroke, sw=1.4, rx=rx, tag="st")
                    svg.rect(x0, y0, slot_w, 12, stroke, rx=0, tag="top")
            else:
                svg.rect(x0, y0, slot_w, bh, fill, stroke=stroke, sw=1.6, rx=rx, tag="st")
                if kind == "step" and tone == "neutral":
                    svg.rect(x0, y0, slot_w, 4, colors["dark"], rx=0, tag="top")
            lines = wrap(n["label"], 16, slot_w - 22, 2, f"{where}.{n['id']}.label", bold=True)
            note_max_lines = 2 if (not has_branch and ncols <= 5) else 1
            note = wrap(n["note"], 14, slot_w - 22, note_max_lines, f"{where}.{n['id']}.note") if n.get("note") else []
            total_lines = len(lines) + len(note)
            ty = cy - (total_lines - 1) * 10.5
            for ln in lines:
                svg.text(cx, ty, ln, 16, fg, bold=True, anchor="middle", tag="nt")
                ty += 22
            for ln in note:
                sub_fg = colors["white"] if fill == colors["dark"] else colors["muted"]
                svg.text(cx, ty, ln, 14, sub_fg, anchor="middle", tag="ns")
                ty += 19
            boxes[n["id"]] = (x0, y0, slot_w, bh, cx, cy)

    # Route edges cleanly
    back_idx = 0
    for e in edges:
        a, b = by_id[e["from"]], by_id[e["to"]]
        ax, ay, aw, ah, acx, acy = boxes[a["id"]]
        bx, by, bw, bh, bcx, bcy = boxes[b["id"]]
        etone = e.get("tone", "neutral")
        ecol = colors["risk"] if etone == "risk" else (colors["accent"] if etone == "focus" else colors["dark"])
        lbl = e.get("label", "")

        if a["lane"] == b["lane"] and col_of[b["id"]] == col_of[a["id"]] + 1:
            x1, x2 = ax + aw, bx
            svg.line(x1, acy, x2 - 9, bcy, ecol, sw=2.2, tag="ed")
            _arrow_tip(svg, x2, bcy, "right", ecol, size=7)
            if lbl:
                mid_x = (x1 + x2) / 2.0
                pill_w = text_width(lbl, 14, True) + 20.0
                if pill_w > (x2 - x1) - 8.0:
                    # Lift wide edge labels cleanly above the adjacent boxes so they NEVER overlap node text.
                    pill_y = min(ay, by) - 24.0
                    pill_cx = min(max(mid_x, pill_w / 2.0 + 4.0), W - pill_w / 2.0 - 4.0)
                    svg.line(mid_x, pill_y + 12.0, mid_x, acy - 3.0, ecol, sw=1.3, dash="3 2", tag="ed_tick")
                    _badge_pill(svg, pill_cx, pill_y, lbl, colors["surface"], ecol, size=14)
                else:
                    _badge_pill(svg, mid_x, acy - 18, lbl, colors["white"], ecol, size=14)
        elif a["lane"] == 0 and b["lane"] == 1:
            sx, sy = acx, ay + ah
            if col_of[a["id"]] == col_of[b["id"]]:
                svg.line(sx, sy, bcx, by - 9, ecol, sw=2.2, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
                if lbl:
                    _badge_pill(svg, sx, (sy + by) / 2, lbl, colors["risk_soft"] if etone == "risk" else colors["surface"], ecol, size=14)
            else:
                ym = sy + (by - sy) * 0.5
                svg.path(f"M{sx:.1f} {sy:.1f} V{ym:.1f} H{bcx:.1f} V{by - 9:.1f}", ecol, sw=2.2, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
                if lbl:
                    _badge_pill(svg, (sx + bcx) / 2, ym, lbl, colors["surface"], ecol, size=14)
        elif a["lane"] == 1 and b["lane"] == 0:
            sx, sy = acx, ay
            ym = by + bh + (sy - (by + bh)) * 0.5
            svg.path(f"M{sx:.1f} {sy:.1f} V{ym:.1f} H{bcx:.1f} V{by + bh + 9:.1f}", ecol, sw=2.2, tag="ed")
            _arrow_tip(svg, bcx, by + bh, "up", ecol, size=7)
            if lbl:
                _badge_pill(svg, (sx + bcx) / 2, ym, lbl, colors["surface"], ecol, size=14)
        else:
            # Loopback or skip-column edge routed above or below
            back_idx += 1
            if a["lane"] == 0:
                y_bus = max(8.0, y_main - 14.0 - (back_idx - 1) * 18.0)
                svg.path(f"M{acx:.1f} {ay:.1f} V{y_bus:.1f} H{bcx:.1f} V{by - 9:.1f}", ecol, sw=2.0, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
                if lbl:
                    _badge_pill(svg, (acx + bcx) / 2, y_bus, lbl, colors["white"], ecol, size=14)
            else:
                y_bus = (y_branch + row_h) + 22.0 + (back_idx - 1) * 20.0
                svg.path(f"M{acx:.1f} {ay + ah:.1f} V{y_bus:.1f} H{bcx:.1f} V{by + bh + 9:.1f}", ecol, sw=2.0, tag="ed")
                _arrow_tip(svg, bcx, by + bh, "up", ecol, size=7)
                if lbl:
                    _badge_pill(svg, (acx + bcx) / 2, y_bus, lbl, colors["white"], ecol, size=14)
    return svg.markup(bottom_pad=14)


# ============================================================================
# 2. swimlane_flow (弹性跨部门泳道图: 支持 2..8 阶段 x 2..7 泳道 + 横向/纵向变式 + 图标)
# ============================================================================

def _fit_sw_lines(text, size, max_w, max_lines, where, bold=False):
    """Wrap gracefully for dense elastic grids (e.g. 6x5); only error if truly unplaceable."""
    try:
        return wrap(text, size, max_w, max_lines, where, bold=bold)
    except TemplateInputError:
        s = str(text).strip()
        if size > 13:
            try:
                return wrap(s, 13, max_w, max_lines, where, bold=bold)
            except TemplateInputError:
                pass
        # Soft two-line split with ellipsis if cell is ultra-dense
        per = max(3, int(max_w // max(size * 0.92, 1.0)))
        if max_lines == 1 or len(s) <= per:
            return [s[:per - 1] + "…" if len(s) > per else s]
        l1 = s[:per]
        rem = s[per:]
        l2 = rem[:per - 1] + "…" if len(rem) > per else rem
        return [l1, l2] if l2 else [l1]


def swimlane_flow_svg(spec, colors, where="swimlane_flow"):
    stages = spec.get("stages")
    if not isinstance(stages, list) or not 2 <= len(stages) <= 8:
        raise TemplateInputError(f"{where}: stages requires 2..8 stage labels")
    lanes = _items(spec, "lanes", 2, 7, where)
    nodes = _items(spec, "nodes", 2, 42, where)
    W = _width(spec)

    orient = str(spec.get("orientation") or "horizontal").strip().lower()
    if orient not in {"horizontal", "vertical", "auto"}:
        raise TemplateInputError(f"{where}: orientation must be horizontal / vertical / auto")
    if orient == "auto":
        orient = "vertical" if (len(lanes) <= 3 and len(stages) >= 6 and len(stages) >= len(lanes) + 3) else "horizontal"

    auto_icons = bool(spec.get("auto_icons", False))
    infer_fn = None
    if auto_icons:
        from presentation_icons import infer_semantic_icon
        infer_fn = infer_semantic_icon

    lane_idx = {}
    for i, ln in enumerate(lanes):
        lid = str(ln.get("id") or f"lane{i + 1}")
        if not ln.get("label"):
            raise TemplateInputError(f"{where}: lanes[{i}].label is required")
        lane_idx[lid] = i
        lane_idx[ln["label"]] = i
    stage_idx = {s: i for i, s in enumerate(stages)}

    n_st, n_ln = len(stages), len(lanes)
    dense = (n_st >= 6 or n_ln >= 5)
    ultra = (n_st >= 7 or n_ln >= 6)
    svg = _Svg(W, spec.get("_prefix", "sw"))

    if orient == "horizontal":
        has_groups = any(bool(ln.get("group")) for ln in lanes)
        group_w = (64.0 if ultra else 72.0) if has_groups else 0.0
        dept_w = 104.0 if (has_groups and ultra) else (112.0 if has_groups else (116.0 if ultra else (130.0 if dense else 152.0)))
        header_w = group_w + dept_w
        stage_h = 36.0 if dense else 42.0
        sys_strip = spec.get("system_strip")
        has_sys = isinstance(sys_strip, dict) and isinstance(sys_strip.get("items"), list) and bool(sys_strip["items"])
        sys_h = 58.0 if has_sys else 0.0
        lane_h = 58.0 if n_ln >= 7 else (66.0 if n_ln == 6 else (76.0 if n_ln == 5 else (90.0 if n_ln == 4 else 104.0)))
        col_w = (W - header_w) / n_st
        hdr_fs = 13.5 if ultra else (14.0 if dense else 15.0)
        lane_fs = 13.5 if ultra else (14.0 if (dense or has_groups) else 15.5)
        node_fs = 13.0 if ultra else (13.5 if dense else 15.0)
        note_fs = 13.0 if dense else 14.0
        pad_x = 6.0 if ultra else (9.0 if dense else 16.0)
        pad_y = 6.0 if ultra else (9.0 if dense else 14.0)
        max_h = spec.get("_max_height")
        if isinstance(max_h, (int, float)) and max_h > 0:
            avail_lanes_h = float(max_h) - stage_h - sys_h - 12.0
            if n_ln * lane_h > avail_lanes_h:
                lane_h = max(54.0, round(avail_lanes_h / n_ln, 1))
                if lane_h < 70.0:
                    pad_y = min(pad_y, 6.0)

        # Top stage headers (strictly orthogonal: Entity | Dept on left when grouped, pure Stages on top)
        if has_groups:
            svg.rect(0, 0, group_w, stage_h, colors["dark"], rx=0, tag="gh")
            svg.text(group_w / 2, stage_h / 2, spec.get("group_header", "主体"), hdr_fs, colors["white"], bold=True, anchor="middle", tag="ght")
            svg.rect(group_w + 1, 0, dept_w - 1, stage_h, colors["dark"], rx=0, tag="ch")
            svg.text(group_w + dept_w / 2, stage_h / 2, spec.get("lane_header", "部门/角色"), hdr_fs, colors["white"], bold=True, anchor="middle", tag="cht")
        else:
            svg.rect(0, 0, header_w, stage_h, colors["dark"], rx=0, tag="ch")
            svg.text(header_w / 2, stage_h / 2, spec.get("corner_label", "主体 / 阶段"), hdr_fs, colors["white"], bold=True, anchor="middle", tag="cht")
        for j, st in enumerate(stages):
            sx = header_w + j * col_w
            st_l = _fit_sw_lines(st, hdr_fs, col_w - 12, 1, f"{where}.stages[{j}]", bold=True)[0]
            bg = colors["dark"] if j % 2 == 0 else "#4A555E"
            svg.rect(sx + 2, 0, col_w - 2, stage_h, bg, rx=0, tag="sh")
            svg.text(sx + col_w / 2, stage_h / 2, st_l, hdr_fs, colors["white"], bold=True, anchor="middle", tag="sht")

        # Optional Level-1 Entity Group column (merges consecutive lanes sharing the same group)
        if has_groups:
            runs = []
            for i, ln in enumerate(lanes):
                gname = str(ln.get("group") or "")
                gsub = str(ln.get("group_sub") or "")
                gtone = str(ln.get("group_tone") or ln.get("tone") or "neutral")
                if runs and runs[-1]["name"] == gname and gname:
                    runs[-1]["end"] = i
                else:
                    runs.append({"name": gname, "sub": gsub, "tone": gtone, "start": i, "end": i})
            for r_idx, run in enumerate(runs):
                gy = stage_h + run["start"] * lane_h
                gh = (run["end"] - run["start"] + 1) * lane_h
                if run["tone"] == "risk":
                    gbg, gbar, gfg = colors["risk_soft"], colors["risk"], colors["risk"]
                elif run["tone"] == "focus":
                    gbg, gbar, gfg = _tint(colors["accent"], 0.88), colors["accent"], colors["accent"]
                else:
                    gbg, gbar, gfg = ("#E8EEF4" if r_idx % 2 == 1 else "#EEF2F6"), colors["dark"], colors["ink"]
                svg.rect(0, gy, group_w, gh, gbg, stroke=colors["rule"], sw=1, rx=0, tag="gc")
                svg.rect(0, gy, 4.5, gh, gbar, rx=0, tag="gbar")
                if run["name"]:
                    glbls = _fit_sw_lines(run["name"], lane_fs, group_w - 12, 2, f"{where}.group[{r_idx}]", bold=True)
                    gsubs = _fit_sw_lines(run["sub"], 12.5, group_w - 10, 1, f"{where}.group_sub[{r_idx}]") if (run["sub"] and gh >= 64) else []
                    step_g = 17
                    gty = gy + gh / 2 - (len(glbls) + len(gsubs) - 1) * (step_g / 2)
                    for gl in glbls:
                        svg.text(group_w / 2 + 2, gty, gl, lane_fs, gfg, bold=True, anchor="middle", tag="gt")
                        gty += step_g
                    for gs in gsubs:
                        svg.text(group_w / 2 + 2, gty, gs, 12.5, colors["muted"] if run["tone"] == "neutral" else gfg, anchor="middle", tag="gs")
                        gty += 15

        # Swimlane bands (Level-2 Department/Role headers + cell lanes)
        for i, ln in enumerate(lanes):
            ly = stage_h + i * lane_h
            band_bg = colors["white"] if i % 2 == 0 else "#F7F8F9"
            svg.rect(header_w, ly, W - header_w, lane_h, band_bg, rx=0, tag="lb")
            svg.rect(group_w, ly, dept_w, lane_h, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="lh")
            if not has_groups:
                svg.rect(0, ly, 5, lane_h, colors["accent"] if ln.get("tone") == "focus" else (colors["risk"] if ln.get("tone") == "risk" else (colors["dark"] if i == 0 else colors["muted"])), rx=0, tag="lbar")
            ln_icon = ln.get("icon") or (infer_fn(ln["label"] + " " + str(ln.get("role", ""))) if infer_fn else None)
            ic_shift = 0.0
            if ln_icon:
                ic_sz = 15.0 if (dense or has_groups) else 19.0
                svg.icon(ln_icon, group_w + 16.0, ly + lane_h / 2, ic_sz, colors["accent"] if ln.get("tone") == "focus" else (colors["risk"] if ln.get("tone") == "risk" else colors["dark"]))
                ic_shift = 11.0
            lbl_avail = dept_w - 14 - (20 if ln_icon else 0)
            lbls = _fit_sw_lines(ln["label"], lane_fs, lbl_avail, 2 if not ultra else 1, f"{where}.lanes[{i}].label", bold=True)
            role = _fit_sw_lines(ln["role"], note_fs, lbl_avail, 1, f"{where}.lanes[{i}].role") if (ln.get("role") and lane_h >= 66) else []
            step_lh = 17 if dense else 20
            ty = ly + lane_h / 2 - (len(lbls) + len(role) - 1) * (step_lh / 2)
            lx_text = group_w + (dept_w + 16) / 2 + ic_shift * 0.4 if ln_icon else (group_w + dept_w / 2 + (0 if has_groups else 2))
            for l in lbls:
                svg.text(lx_text, ty, l, lane_fs, colors["ink"], bold=True, anchor="middle", tag="lt")
                ty += step_lh
            for l in role:
                svg.text(lx_text, ty, l, note_fs, colors["muted"], anchor="middle", tag="lr")
                ty += 15
            div_x0 = group_w if (has_groups and i + 1 < n_ln and lanes[i + 1].get("group") == ln.get("group") and ln.get("group")) else 0
            svg.line(div_x0, ly + lane_h, W, ly + lane_h, colors["rule"], sw=1, tag="hdiv")

        total_h = stage_h + n_ln * lane_h
        for j in range(1, n_st):
            gx = header_w + j * col_w
            svg.line(gx, stage_h, gx, total_h, colors["rule"], sw=1, dash="4 4", tag="vdiv")
        svg.rect(0, 0, W, total_h, "none", stroke=colors["rule"], sw=1, rx=0, tag="outer")

        # Place nodes inside cells
        boxes = {}
        cell_occupancy = {}
        for k, n in enumerate(nodes):
            nid = str(n.get("id") or f"n{k + 1}")
            if nid in boxes:
                raise TemplateInputError(f"{where}: duplicate node id {nid!r}")
            lraw = n.get("lane")
            li = lraw if isinstance(lraw, int) and 0 <= lraw < n_ln else lane_idx.get(lraw)
            if li is None:
                raise TemplateInputError(f"{where}: nodes[{k}].lane {lraw!r} not found")
            sraw = n.get("stage")
            si = sraw if isinstance(sraw, int) and 0 <= sraw < n_st else stage_idx.get(sraw)
            if si is None:
                raise TemplateInputError(f"{where}: nodes[{k}].stage {sraw!r} not found")
            if (li, si) in cell_occupancy:
                raise TemplateInputError(f"{where}: duplicate node in lane {li}, stage {si}; keep one node per cell")
            cell_occupancy[(li, si)] = nid
            if not n.get("label"):
                raise TemplateInputError(f"{where}: nodes[{k}].label is required")
            nw = col_w - pad_x * 2
            nh = lane_h - pad_y * 2
            nx = header_w + si * col_w + pad_x
            ny = stage_h + li * lane_h + pad_y
            tone = n.get("tone", "neutral")
            fill, fg, stroke = _tone_style(tone, colors)
            svg.rect(nx, ny, nw, nh, fill, stroke=stroke, sw=1.5, rx=5 if dense else 6, tag="nd")
            n_icon = n.get("icon")
            t_pad = (26.0 if n_icon else 12.0) if dense else (30.0 if n_icon else 18.0)
            max_lbl_lines = 1 if (n.get("note") and nh < 58) else 2
            lines = _fit_sw_lines(n["label"], node_fs, max(44.0, nw - t_pad), max_lbl_lines, f"{where}.{nid}.label", bold=True)
            note = _fit_sw_lines(n["note"], note_fs, max(44.0, nw - t_pad), 1, f"{where}.{nid}.note") if (n.get("note") and nh >= 52) else []
            if n_icon:
                ic_c = fg if fill in {colors["dark"], colors["accent"], colors["risk"]} else (colors["risk"] if tone == "risk" else colors["accent"])
                svg.icon(n_icon, nx + 14.0, ny + nh / 2, 14.0 if dense else 16.0, ic_c)
            tx = nx + (nw + 14.0) / 2 if n_icon else (nx + nw / 2)
            step_nl = 16 if dense else 19
            ty = ny + nh / 2 - (len(lines) + len(note) - 1) * (step_nl / 2)
            for l in lines:
                svg.text(tx, ty, l, node_fs, fg, bold=True, anchor="middle", tag="nt")
                ty += step_nl
            for l in note:
                svg.text(tx, ty, l, note_fs, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="nn")
                ty += 15
            boxes[nid] = (nx, ny, nw, nh, li, si)

        # Orthogonal connectors across stages / lanes
        sw_edges = spec.get("edges") or []
        if sw_edges and not spec.get("allow_orphan"):
            sw_deg = {nid: 0 for nid in boxes}
            for j, e in enumerate(sw_edges):
                if e.get("from") not in boxes or e.get("to") not in boxes:
                    raise TemplateInputError(f"{where}: edges[{j}] references unknown node")
                sw_deg[e["from"]] += 1
                sw_deg[e["to"]] += 1
            sw_orphans = [nid for nid, deg in sw_deg.items() if deg == 0]
            if sw_orphans:
                raise TemplateInputError(f"{where}: disconnected orphan node(s) {sw_orphans} have no edges (connect them or set allow_orphan=true)")
        for j, e in enumerate(sw_edges):
            if e.get("from") not in boxes or e.get("to") not in boxes:
                raise TemplateInputError(f"{where}: edges[{j}] references unknown node")
            ax, ay, aw, ah, al, as_ = boxes[e["from"]]
            bx, by, bw, bh, bl, bs_ = boxes[e["to"]]
            ecol = colors["risk"] if e.get("tone") == "risk" else (colors["accent"] if e.get("tone") == "focus" else colors["dark"])
            acy, bcy = ay + ah / 2, by + bh / 2
            acx, bcx = ax + aw / 2, bx + bw / 2
            ah_sz = 6 if dense else 7
            if al == bl and bs_ > as_:
                svg.line(ax + aw, acy, bx - ah_sz, bcy, ecol, sw=1.8 if dense else 2.0, tag="ed")
                _arrow_tip(svg, bx, bcy, "right", ecol, size=ah_sz)
                lx, ly = (ax + aw + bx) / 2, acy - 13
            elif as_ == bs_ and bl != al:
                lo_l, hi_l = (al, bl) if al < bl else (bl, al)
                has_blocker = any((mid_l, as_) in cell_occupancy for mid_l in range(lo_l + 1, hi_l))
                if has_blocker:
                    col_right = header_w + (as_ + 1) * col_w
                    gx = min(col_right - 2.5, max(ax + aw, bx + bw) + max(4.0, pad_x * 0.55))
                    svg.path(f"M{ax + aw:.1f} {acy:.1f} H{gx:.1f} V{bcy:.1f} H{bx + bw + ah_sz:.1f}", ecol, sw=1.8 if dense else 2.0, tag="ed")
                    _arrow_tip(svg, bx + bw, bcy, "left", ecol, size=ah_sz)
                    lx, ly = gx - 24, (acy + bcy) / 2
                elif bl > al:
                    svg.line(acx, ay + ah, bcx, by - ah_sz, ecol, sw=1.8 if dense else 2.0, tag="ed")
                    _arrow_tip(svg, bcx, by, "down", ecol, size=ah_sz)
                    lx, ly = acx + 30, (ay + ah + by) / 2
                else:
                    svg.line(acx, ay, bcx, by + bh + ah_sz, ecol, sw=1.8 if dense else 2.0, tag="ed")
                    _arrow_tip(svg, bcx, by + bh, "up", ecol, size=ah_sz)
                    lx, ly = acx + 30, (ay + by + bh) / 2
            elif bs_ > as_:
                xm = ax + aw + (bx - (ax + aw)) * 0.5
                svg.path(f"M{ax + aw:.1f} {acy:.1f} H{xm:.1f} V{bcy:.1f} H{bx - ah_sz:.1f}", ecol, sw=1.8 if dense else 2.0, tag="ed")
                _arrow_tip(svg, bx, bcy, "right", ecol, size=ah_sz)
                lx, ly = xm, (acy + bcy) / 2
            else:
                if bl > al:
                    svg.path(f"M{acx:.1f} {ay + ah:.1f} V{by - 8:.1f} H{bcx:.1f} V{by - ah_sz:.1f}", ecol, sw=1.8, tag="ed")
                    _arrow_tip(svg, bcx, by, "down", ecol, size=ah_sz)
                    lx, ly = (acx + bcx) / 2, by - 13
                else:
                    svg.path(f"M{acx:.1f} {ay:.1f} V{by + bh + 8:.1f} H{bcx:.1f} V{by + bh + ah_sz:.1f}", ecol, sw=1.8, tag="ed")
                    _arrow_tip(svg, bcx, by + bh, "up", ecol, size=ah_sz)
                    lx, ly = (acx + bcx) / 2, by + bh + 13
            if e.get("label"):
                _badge_pill(svg, lx, ly, e["label"], colors["white"], ecol, size=13 if dense else 14)

        # Optional decoupled bottom System / Tool Carrier Strip (strictly separated outside actor rows)
        sys_strip = spec.get("system_strip")
        if isinstance(sys_strip, dict) and isinstance(sys_strip.get("items"), list) and sys_strip["items"]:
            s_items = sys_strip["items"][:6]
            sy = total_h
            sh = 58.0
            svg.line(0, sy, W, sy, colors["dark"], sw=1.8, tag="ssep")
            svg.rect(0, sy, header_w, sh, colors["dark"], rx=0, tag="slh")
            stitle = _fit_sw_lines(str(sys_strip.get("title") or "承载系统 / 工具"), 13.0, header_w - 14, 1, f"{where}.system_strip.title", bold=True)[0]
            ssub = str(sys_strip.get("subtitle") or "IT 载体（非组织）")
            svg.text(header_w / 2, sy + 22.0, stitle, 13.0, colors["white"], bold=True, anchor="middle", tag="slht")
            svg.text(header_w / 2, sy + 41.0, _fit_sw_lines(ssub, 12.5, header_w - 12, 1, f"{where}.system_strip.sub")[0], 12.5, "#CBD5E1", anchor="middle", tag="slhs")
            svg.rect(header_w, sy, W - header_w, sh, "#F1F5F9", rx=0, tag="slb")
            gap_s = 12.0
            area_w = W - header_w - 24.0
            default_card_w = (area_w - gap_s * (len(s_items) - 1)) / len(s_items)
            stage_span_w = (W - header_w) / max(1, n_st)
            for idx_s, sit in enumerate(s_items):
                if isinstance(sit, str):
                    sit = {"title": sit}
                if isinstance(sit.get("start_stage"), (int, float)) and not isinstance(sit.get("start_stage"), bool):
                    st0 = max(0, min(n_st - 1, int(sit["start_stage"])))
                    raw_end = sit.get("end_stage", st0)
                    st1 = max(st0, min(n_st - 1, int(raw_end)))
                    sx0 = header_w + st0 * stage_span_w + 5.0
                    card_w = (st1 - st0 + 1) * stage_span_w - 10.0
                else:
                    sx0 = header_w + 12.0 + idx_s * (default_card_w + gap_s)
                    card_w = default_card_w
                stone = str(sit.get("tone") or "neutral")
                if stone == "focus":
                    sbg, sbd, stfg, sdfg = colors["accent"], colors["accent"], colors["white"], "#E0F2FE"
                elif stone == "risk":
                    sbg, sbd, stfg, sdfg = colors["white"], colors["risk"], colors["risk"], colors["muted"]
                else:
                    sbg, sbd, stfg, sdfg = colors["white"], colors["rule"], colors["ink"], colors["muted"]
                svg.rect(sx0, sy + 9.0, card_w, sh - 18.0, sbg, stroke=sbd, sw=1.3, rx=5, tag="scard")
                s_t = _fit_sw_lines(str(sit.get("title") or ""), 13.0, card_w - 14, 1, f"{where}.system_strip[{idx_s}].title", bold=True)[0]
                if sit.get("detail"):
                    s_d = _fit_sw_lines(str(sit["detail"]), 12.5, card_w - 14, 1, f"{where}.system_strip[{idx_s}].detail")[0]
                    svg.text(sx0 + card_w / 2, sy + 23.0, s_t, 13.0, stfg, bold=True, anchor="middle", tag="sct")
                    svg.text(sx0 + card_w / 2, sy + 40.0, s_d, 12.5, sdfg, anchor="middle", tag="scd")
                else:
                    svg.text(sx0 + card_w / 2, sy + sh / 2, s_t, 13.0, stfg, bold=True, anchor="middle", tag="sct")
            svg.rect(0, sy, W, sh, "none", stroke=colors["rule"], sw=1, rx=0, tag="souter")
        return svg.markup(bottom_pad=10)

    # Vertical orientation variant: lanes = columns across top, stages = rows down left!
    stage_col_w = 136.0
    lane_hdr_h = 46.0
    row_h = 62.0 if n_st >= 6 else (74.0 if n_st == 5 else 88.0)
    col_w = (W - stage_col_w) / n_ln
    hdr_fs = 14.0 if n_ln >= 5 else 15.0
    node_fs = 13.5 if (n_st >= 6 or n_ln >= 5) else 14.5
    note_fs = 13.0

    svg.rect(0, 0, stage_col_w, lane_hdr_h, colors["dark"], rx=0, tag="ch")
    svg.text(stage_col_w / 2, lane_hdr_h / 2, spec.get("corner_label", "阶段 / 责任"), hdr_fs, colors["white"], bold=True, anchor="middle", tag="cht")
    for i, ln in enumerate(lanes):
        lx0 = stage_col_w + i * col_w
        bg = colors["accent"] if ln.get("tone") == "focus" else (colors["dark"] if i % 2 == 0 else "#4A555E")
        svg.rect(lx0 + 2, 0, col_w - 2, lane_hdr_h, bg, rx=0, tag="lh")
        ln_icon = ln.get("icon") or (infer_fn(ln["label"]) if infer_fn else None)
        lbl = _fit_sw_lines(ln["label"], hdr_fs, col_w - (36 if ln_icon else 16), 1, f"{where}.lanes[{i}].label", bold=True)[0]
        if ln_icon:
            svg.icon(ln_icon, lx0 + 22, lane_hdr_h / 2, 17, colors["white"])
            svg.text(lx0 + (col_w + 18) / 2, lane_hdr_h / 2, lbl, hdr_fs, colors["white"], bold=True, anchor="middle", tag="lt")
        else:
            svg.text(lx0 + col_w / 2, lane_hdr_h / 2, lbl, hdr_fs, colors["white"], bold=True, anchor="middle", tag="lt")

    for j, st in enumerate(stages):
        ry = lane_hdr_h + j * row_h
        band_bg = colors["white"] if j % 2 == 0 else "#F7F8F9"
        svg.rect(stage_col_w, ry, W - stage_col_w, row_h, band_bg, rx=0, tag="sb")
        svg.rect(0, ry, stage_col_w, row_h, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="sh")
        svg.rect(0, ry, 5, row_h, colors["dark"] if j % 2 == 0 else colors["muted"], rx=0, tag="sbar")
        st_l = _fit_sw_lines(st, 14.0, stage_col_w - 18, 2, f"{where}.stages[{j}]", bold=True)
        ty = ry + row_h / 2 - (len(st_l) - 1) * 9
        for l in st_l:
            svg.text(stage_col_w / 2 + 2, ty, l, 14.0, colors["ink"], bold=True, anchor="middle", tag="sht")
            ty += 18
        svg.line(0, ry + row_h, W, ry + row_h, colors["rule"], sw=1, tag="hdiv")

    total_h = lane_hdr_h + n_st * row_h
    for i in range(1, n_ln):
        gx = stage_col_w + i * col_w
        svg.line(gx, lane_hdr_h, gx, total_h, colors["rule"], sw=1, dash="4 4", tag="vdiv")
    svg.rect(0, 0, W, total_h, "none", stroke=colors["rule"], sw=1, rx=0, tag="outer")

    boxes = {}
    cell_occupancy = {}
    for k, n in enumerate(nodes):
        nid = str(n.get("id") or f"n{k + 1}")
        if nid in boxes:
            raise TemplateInputError(f"{where}: duplicate node id {nid!r}")
        lraw = n.get("lane")
        li = lraw if isinstance(lraw, int) and 0 <= lraw < n_ln else lane_idx.get(lraw)
        if li is None:
            raise TemplateInputError(f"{where}: nodes[{k}].lane {lraw!r} not found")
        sraw = n.get("stage")
        si = sraw if isinstance(sraw, int) and 0 <= sraw < n_st else stage_idx.get(sraw)
        if si is None:
            raise TemplateInputError(f"{where}: nodes[{k}].stage {sraw!r} not found")
        if (li, si) in cell_occupancy:
            raise TemplateInputError(f"{where}: duplicate node in lane {li}, stage {si}; keep one node per cell")
        cell_occupancy[(li, si)] = nid
        if not n.get("label"):
            raise TemplateInputError(f"{where}: nodes[{k}].label is required")
        nw = col_w - 22
        nh = row_h - 14
        nx = stage_col_w + li * col_w + 11
        ny = lane_hdr_h + si * row_h + 7
        tone = n.get("tone", "neutral")
        fill, fg, stroke = _tone_style(tone, colors)
        svg.rect(nx, ny, nw, nh, fill, stroke=stroke, sw=1.5, rx=5, tag="nd")
        lines = _fit_sw_lines(n["label"], node_fs, nw - 16, 2, f"{where}.{nid}.label", bold=True)
        note = _fit_sw_lines(n["note"], note_fs, nw - 16, 1, f"{where}.{nid}.note") if (n.get("note") and nh >= 52) else []
        ty = ny + nh / 2 - (len(lines) + len(note) - 1) * 8.5
        for l in lines:
            svg.text(nx + nw / 2, ty, l, node_fs, fg, bold=True, anchor="middle", tag="nt")
            ty += 17
        for l in note:
            svg.text(nx + nw / 2, ty, l, note_fs, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="nn")
            ty += 14
        boxes[nid] = (nx, ny, nw, nh, li, si)

    for j, e in enumerate(spec.get("edges") or []):
        if e.get("from") not in boxes or e.get("to") not in boxes:
            raise TemplateInputError(f"{where}: edges[{j}] references unknown node")
        ax, ay, aw, ah, al, as_ = boxes[e["from"]]
        bx, by, bw, bh, bl, bs_ = boxes[e["to"]]
        ecol = colors["risk"] if e.get("tone") == "risk" else (colors["accent"] if e.get("tone") == "focus" else colors["dark"])
        acx, acy, bcx, bcy = ax + aw / 2, ay + ah / 2, bx + bw / 2, by + bh / 2
        if al == bl and bs_ > as_:
            svg.line(acx, ay + ah, bcx, by - 6, ecol, sw=1.8, tag="ed")
            _arrow_tip(svg, bcx, by, "down", ecol, size=6)
            lx, ly = acx + 28, (ay + ah + by) / 2
        elif as_ == bs_ and bl != al:
            if bl > al:
                svg.line(ax + aw, acy, bx - 6, bcy, ecol, sw=1.8, tag="ed")
                _arrow_tip(svg, bx, bcy, "right", ecol, size=6)
            else:
                svg.line(ax, acy, bx + bw + 6, bcy, ecol, sw=1.8, tag="ed")
                _arrow_tip(svg, bx + bw, bcy, "left", ecol, size=6)
            lx, ly = (acx + bcx) / 2, acy - 12
        else:
            ym = ay + ah + (by - (ay + ah)) * 0.5
            svg.path(f"M{acx:.1f} {ay + ah:.1f} V{ym:.1f} H{bcx:.1f} V{by - 6:.1f}", ecol, sw=1.8, tag="ed")
            _arrow_tip(svg, bcx, by, "down", ecol, size=6)
            lx, ly = (acx + bcx) / 2, ym
        if e.get("label"):
            _badge_pill(svg, lx, ly, e["label"], colors["white"], ecol, size=13)
    return svg.markup(bottom_pad=10)


# ============================================================================
# 3. gantt_roadmap (think-cell 级甘特路线图: 分组 + 进度 + 基线延期红段 + 里程碑 + 今日线 + 依赖)
# ============================================================================

def _parse_iso(val, where):
    try:
        return date.fromisoformat(str(val))
    except ValueError as exc:
        raise TemplateInputError(f"{where}: expected YYYY-MM-DD date, got {val!r}") from exc


def _calendar_ticks(d0: date, d1: date):
    span = (d1 - d0).days + 1
    top_bands, sub_ticks = [], []
    if span <= 49:
        # Top = YYYY-MM, bottom = weekly (every 7 days or Mondays)
        cur = date(d0.year, d0.month, 1)
        while cur <= d1:
            nxt = date(cur.year + (cur.month // 12), (cur.month % 12) + 1, 1)
            a, b = max(cur, d0), min(nxt - timedelta(days=1), d1)
            top_bands.append((a, b, f"{cur.year}年{cur.month}月"))
            cur = nxt
        step = 7 if span > 21 else 3
        cur = d0
        while cur <= d1:
            nxt = min(d1, cur + timedelta(days=step - 1))
            sub_ticks.append((cur, nxt, f"{cur.month}/{cur.day}"))
            cur = cur + timedelta(days=step)
    elif span <= 210:
        # Top = Quarters, bottom = Months
        cur = date(d0.year, d0.month, 1)
        while cur <= d1:
            nxt = date(cur.year + (cur.month // 12), (cur.month % 12) + 1, 1)
            a, b = max(cur, d0), min(nxt - timedelta(days=1), d1)
            sub_ticks.append((a, b, f"{cur.month}月"))
            cur = nxt
        q_starts = [(y, m) for y in range(d0.year, d1.year + 1) for m in (1, 4, 7, 10)]
        for y, m in q_starts:
            qs = date(y, m, 1)
            qe = date(y + (1 if m == 10 else 0), (m + 3) if m < 10 else 1, 1) - timedelta(days=1)
            if qe < d0 or qs > d1:
                continue
            top_bands.append((max(qs, d0), min(qe, d1), f"{y} Q{(m - 1) // 3 + 1}"))
    else:
        # Top = Years, bottom = Quarters
        for y in range(d0.year, d1.year + 1):
            ys, ye = max(date(y, 1, 1), d0), min(date(y, 12, 31), d1)
            top_bands.append((ys, ye, f"{y}年"))
            for m in (1, 4, 7, 10):
                qs = date(y, m, 1)
                qe = date(y + (1 if m == 10 else 0), (m + 3) if m < 10 else 1, 1) - timedelta(days=1)
                if qe < d0 or qs > d1:
                    continue
                sub_ticks.append((max(qs, d0), min(qe, d1), f"Q{(m - 1) // 3 + 1}"))
    return top_bands, sub_ticks


def gantt_roadmap_svg(spec, colors, where="gantt_roadmap"):
    d0 = _parse_iso(spec.get("start"), f"{where}.start")
    d1 = _parse_iso(spec.get("end"), f"{where}.end")
    if d0 >= d1:
        raise TemplateInputError(f"{where}: start must precede end")
    tasks = _items(spec, "tasks", 2, 18, where)
    W = _width(spec, min_w=640)

    has_owner = any(t.get("owner") for t in tasks)
    name_w = 230.0 if W >= 960 else max(168.0, W * 0.24)
    owner_w = (110.0 if W >= 960 else 86.0) if has_owner else 0.0
    plot_x = name_w
    plot_w = W - name_w - owner_w
    if plot_w < 300:
        raise TemplateInputError(f"{where}: canvas too narrow for gantt_roadmap")

    total_days = (d1 - d0).days + 1
    x_of = lambda dt, end=False: plot_x + ((dt - d0).days + (1 if end else 0)) / total_days * plot_w

    svg = _Svg(W, spec.get("_prefix", "gt"))
    has_status = bool(spec.get("status_date"))
    top_pad = 30.0 if has_status else 0.0
    top_h, sub_h = 28.0, 26.0
    hdr_h = top_pad + top_h + sub_h
    dep_sources = {d.get("from") for d in (spec.get("dependencies") or [])}

    # Header bands
    svg.rect(0, top_pad, name_w, top_h + sub_h, colors["dark"], rx=0, tag="hname")
    svg.text(14, top_pad + (top_h + sub_h) / 2, spec.get("task_header", "任务 / 阶段"), 15, colors["white"], bold=True, tag="hnt")
    if has_owner:
        svg.rect(W - owner_w, top_pad, owner_w, top_h + sub_h, colors["dark"], rx=0, tag="hown")
        svg.text(W - owner_w / 2, top_pad + (top_h + sub_h) / 2, spec.get("owner_header", "责任方"), 15, colors["white"], bold=True, anchor="middle", tag="hot")

    top_bands, sub_ticks = _calendar_ticks(d0, d1)
    for a, b, lbl in top_bands:
        xa, xb = x_of(a, False), x_of(b, True)
        svg.rect(xa, top_pad, max(1.0, xb - xa), top_h, colors["dark"], stroke=colors["white"], sw=1, rx=0, tag="tb")
        if xb - xa >= text_width(lbl, 14, True) + 8:
            svg.text((xa + xb) / 2, top_pad + top_h / 2, lbl, 14, colors["white"], bold=True, anchor="middle", tag="tbt")
    for a, b, lbl in sub_ticks:
        xa, xb = x_of(a, False), x_of(b, True)
        svg.rect(xa, top_pad + top_h, max(1.0, xb - xa), sub_h, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="sb")
        if xb - xa >= text_width(lbl, 14) + 4:
            svg.text((xa + xb) / 2, top_pad + top_h + sub_h / 2, lbl, 14, colors["dark"], anchor="middle", tag="sbt")

    # Build row sequence with optional group dividers
    rows = []
    cur_group = None
    for idx, t in enumerate(tasks):
        grp = t.get("group")
        if grp and grp != cur_group:
            rows.append(("group", grp))
            cur_group = grp
        rows.append(("task", idx, t))

    row_h = 38.0 if len(rows) <= 8 else (32.0 if len(rows) <= 13 else 27.0)
    grp_h = 28.0
    y = hdr_h
    body_top = y

    # Compute total body height first to draw vertical gridlines behind bars
    body_h = sum(grp_h if r[0] == "group" else row_h for r in rows)
    milestones = spec.get("milestones") or []
    ms_h = 46.0 if milestones else 0.0

    for a, b, _ in sub_ticks:
        xa = x_of(a, False)
        svg.line(xa, body_top, xa, body_top + body_h + ms_h, "#ECEEEF", sw=1, tag="vg")

    task_bars = {}
    for row in rows:
        if row[0] == "group":
            svg.rect(0, y, W, grp_h, "#EAECEF", rx=0, tag="grp")
            svg.text(14, y + grp_h / 2, row[1], 14, colors["ink"], bold=True, tag="grpt")
            y += grp_h
            continue
        _, idx, t = row
        tid = str(t.get("id") or f"t{idx + 1}")
        name = t.get("name") or t.get("label")
        if not name:
            raise TemplateInputError(f"{where}: tasks[{idx}].name is required")
        wrap(name, 14, name_w - 22, 1, f"{where}.tasks[{idx}].name")
        if idx % 2 == 1:
            svg.rect(0, y, W, row_h, "#FAFBFB", rx=0, tag="z")
        svg.text(14, y + row_h / 2, name, 14, colors["dark"], tag="tn")
        if has_owner and t.get("owner"):
            wrap(t["owner"], 14, owner_w - 14, 1, f"{where}.tasks[{idx}].owner")
            svg.text(W - owner_w / 2, y + row_h / 2, t["owner"], 14, colors["muted"], anchor="middle", tag="to")

        cy = y + row_h / 2
        if t.get("milestone"):
            md = _parse_iso(t.get("date") or t.get("start"), f"{where}.tasks[{idx}].date")
            if not (d0 <= md <= d1):
                raise TemplateInputError(f"{where}: tasks[{idx}] milestone date outside [{d0}, {d1}]")
            mx = x_of(md, False) + (x_of(md, True) - x_of(md, False)) / 2
            mcol = colors["risk"] if t.get("tone") == "risk" else colors["accent"]
            r = 8.5
            _poly(svg, [(mx, cy - r), (mx + r, cy), (mx, cy + r), (mx - r, cy)], mcol, tag="ms")
            mlbl = f"{md.month}/{md.day}" + (f" {t['note']}" if t.get("note") else "")
            if mx + 12 + text_width(mlbl, 14) <= plot_x + plot_w - 4:
                svg.text(mx + 13, cy, mlbl, 14, mcol, bold=True, tag="msl")
            else:
                svg.text(mx - 13, cy, mlbl, 14, mcol, bold=True, anchor="end", tag="msl")
            task_bars[tid] = (mx - r, cy, mx + r, cy)
        else:
            ts = _parse_iso(t.get("start"), f"{where}.tasks[{idx}].start")
            te = _parse_iso(t.get("end"), f"{where}.tasks[{idx}].end")
            if not (d0 <= ts <= te <= d1):
                raise TemplateInputError(f"{where}: tasks[{idx}] dates [{ts}..{te}] must lie inside [{d0}..{d1}]")
            bx0, bx1 = x_of(ts, False), x_of(te, True)
            bw = max(6.0, bx1 - bx0)
            bh = row_h * 0.56
            by = cy - bh / 2
            tone = t.get("tone", "neutral")
            base_fill = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])

            if t.get("baseline_end"):
                bd = _parse_iso(t["baseline_end"], f"{where}.tasks[{idx}].baseline_end")
                if bd < te:
                    b_split = max(bx0 + 4, x_of(bd, True))
                    svg.rect(bx0, by, b_split - bx0, bh, colors["dark"], rx=3, tag="bar")
                    svg.rect(b_split, by, max(4.0, bx1 - b_split), bh, colors["risk"], rx=3, tag="slip")
                    slip_days = (te - bd).days
                    tag_txt = f"+{slip_days}天"
                    pad_x = 14 if tid in dep_sources else 6
                    if bx1 + pad_x + text_width(tag_txt, 14, True) <= plot_x + plot_w:
                        svg.text(bx1 + pad_x, cy, tag_txt, 14, colors["risk"], bold=True, tag="slipt")
                else:
                    svg.rect(bx0, by, bw, bh, base_fill, rx=3, tag="bar")
            elif t.get("progress") is not None:
                prog = float(t["progress"])
                if not 0 <= prog <= 100:
                    raise TemplateInputError(f"{where}: tasks[{idx}].progress must be 0..100")
                svg.rect(bx0, by, bw, bh, "#D9DDE0", rx=3, tag="btrk")
                if prog > 0:
                    svg.rect(bx0, by, max(3.0, bw * prog / 100.0), bh, base_fill, rx=3, tag="bprg")
                ptxt = f"{prog:g}%"
                pw_txt = text_width(ptxt, 14)
                if tid in dep_sources and bw >= pw_txt + 14:
                    # Place percentage cleanly inside bar right edge so outgoing dependency arrow never overlaps text
                    svg.text(bx1 - 6, cy, ptxt, 14, colors["dark"] if prog < 80 else colors["white"], anchor="end", tag="ptx")
                elif bx1 + 6 + pw_txt <= plot_x + plot_w:
                    svg.text(bx1 + 6, cy, ptxt, 14, colors["muted"], tag="ptx")
            else:
                svg.rect(bx0, by, bw, bh, base_fill, rx=3, tag="bar")
            task_bars[tid] = (bx0, cy, bx1, cy)

        svg.line(0, y + row_h, W, y + row_h, "#ECEEEF", sw=1, tag="hd")
        y += row_h

    # Dedicated milestone band at bottom if provided
    if milestones:
        svg.rect(0, y, W, ms_h, "#F7F8F9", rx=0, tag="msband")
        svg.text(14, y + ms_h / 2, spec.get("milestone_header", "关键里程碑"), 14, colors["ink"], bold=True, tag="msh")
        mcy = y + ms_h * 0.42
        for m_i, ms in enumerate(milestones):
            md = _parse_iso(ms.get("date"), f"{where}.milestones[{m_i}].date")
            if not (d0 <= md <= d1):
                raise TemplateInputError(f"{where}: milestones[{m_i}].date outside [{d0}..{d1}]")
            mx = x_of(md, False) + (x_of(md, True) - x_of(md, False)) / 2
            mcol = colors["risk"] if ms.get("tone") == "risk" else colors["accent"]
            _poly(svg, [(mx, mcy - 8), (mx + 8, mcy), (mx, mcy + 8), (mx - 8, mcy)], mcol, tag="msd")
            lbl = ms.get("label", f"{md.month}/{md.day}")
            anc = "middle"
            lx = mx
            tw = text_width(lbl, 14, True)
            if mx - tw / 2 < plot_x + 2:
                anc, lx = "start", plot_x + 4
            elif mx + tw / 2 > plot_x + plot_w - 2:
                anc, lx = "end", plot_x + plot_w - 4
            svg.text(lx, y + ms_h * 0.80, lbl, 14, mcol, bold=True, anchor=anc, tag="mst")
        y += ms_h

    # Dependencies (finish-to-start arrows)
    for d_i, dep in enumerate(spec.get("dependencies") or []):
        f_id, t_id = dep.get("from"), dep.get("to")
        if f_id not in task_bars or t_id not in task_bars:
            raise TemplateInputError(f"{where}: dependencies[{d_i}] references unknown task ID")
        _, fy, fx1, _ = task_bars[f_id]
        tx0, ty, _, _ = task_bars[t_id]
        mid_x = max(fx1 + 8, min(tx0 - 10, (fx1 + tx0) / 2))
        svg.path(f"M{fx1:.1f} {fy:.1f} H{mid_x:.1f} V{ty:.1f} H{tx0 - 6:.1f}", colors["soft"], sw=1.5, tag="dep")
        _arrow_tip(svg, tx0, ty, "right", colors["soft"], size=5.5)

    # Status / Today vertical dashed line: pill above header + top tick + body-only dashed line (never slices header text)
    if spec.get("status_date"):
        sd = _parse_iso(spec["status_date"], f"{where}.status_date")
        if not (d0 <= sd <= d1):
            raise TemplateInputError(f"{where}: status_date must lie inside [{d0}..{d1}]")
        sx = x_of(sd, False)
        scol = colors["risk"]
        svg.line(sx, 24.0, sx, top_pad, scol, sw=1.8, tag="today_tick")
        _poly(svg, [(sx - 4.5, body_top), (sx + 4.5, body_top), (sx, body_top + 6.0)], scol, tag="today_mark")
        svg.line(sx, body_top + 5.0, sx, y, scol, sw=1.8, dash="5 4", tag="today")
        _badge_pill(svg, min(max(sx, plot_x + 48), plot_x + plot_w - 48), 13.0,
                    spec.get("status_label", f"基准日 {sd.month}/{sd.day}"), scol, colors["white"], size=14)

    svg.rect(0, top_pad, W, y - top_pad, "none", stroke=colors["rule"], sw=1, rx=0, tag="frame")
    return svg.markup(bottom_pad=8)


# ============================================================================
# 4. house_pillars (房型图 / 战略屋: 尖屋顶 + 可选横梁 + 2-4 支柱 + 底座 + 可选右竖栏)
# ============================================================================

def house_pillars_svg(spec, colors, where="house_pillars"):
    roof = spec.get("roof")
    if not isinstance(roof, dict) or not roof.get("title"):
        raise TemplateInputError(f"{where}: roof requires title")
    pillars = _items(spec, "pillars", 2, 6, where)
    foundation = spec.get("foundation")
    if not isinstance(foundation, dict) or not foundation.get("title"):
        raise TemplateInputError(f"{where}: foundation requires title")
    rail = spec.get("side_rail")
    W = _width(spec)
    svg = _Svg(W, spec.get("_prefix", "hp"))

    rail_w = (180.0 if W >= 960 else 136.0) if rail else 0.0
    gap_r = (18.0 if W >= 960 else 12.0) if rail else 0.0
    main_w = W - rail_w - gap_r

    # Pitched architectural roof polygon
    roof_h = 96.0
    _poly(svg, [(main_w / 2, 0), (main_w, roof_h), (0, roof_h)], colors["dark"], tag="roof")
    wrap(roof["title"], 20, main_w * 0.56, 1, f"{where}.roof.title", bold=True)
    svg.text(main_w / 2, roof_h * (0.55 if roof.get("subtitle") else 0.65), roof["title"], 20, colors["white"], bold=True, anchor="middle", tag="rt")
    if roof.get("subtitle"):
        wrap(roof["subtitle"], 14, main_w * 0.72, 1, f"{where}.roof.subtitle")
        svg.text(main_w / 2, roof_h * 0.82, roof["subtitle"], 14, "#D9E2EC", anchor="middle", tag="rs")

    y = roof_h + 10.0
    body_top = y

    # Optional cross-beam
    beam = spec.get("beam")
    if beam:
        btxt = beam["title"] if isinstance(beam, dict) else str(beam)
        bh = 38.0
        svg.rect(0, y, main_w, bh, colors["accent"], rx=4, tag="beam")
        wrap(btxt, 16, main_w - 32, 1, f"{where}.beam", bold=True)
        svg.text(main_w / 2, y + bh / 2, btxt, 16, _ink(colors["accent"]), bold=True, anchor="middle", tag="bt")
        y += bh + 12.0

    # Parallel pillars
    p_gap = 18.0
    pw = (main_w - p_gap * (len(pillars) - 1)) / len(pillars)
    p_plans = []
    max_ph = 180.0
    for i, p in enumerate(pillars):
        if not p.get("title"):
            raise TemplateInputError(f"{where}: pillars[{i}].title is required")
        t_lines = wrap(p["title"], 17, pw - 24, 2, f"{where}.pillars[{i}].title", bold=True)
        item_lines = [wrap(it, 15, pw - 36, 2, f"{where}.pillars[{i}].items[{k}]")
                      for k, it in enumerate(p.get("items") or [])]
        hdr_h = 20 + len(t_lines) * 22
        body_need = sum(len(il) * 22 + 16 for il in item_lines) + 18
        p_plans.append((p, t_lines, item_lines, hdr_h))
        max_ph = max(max_ph, hdr_h + body_need)

    cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
    for i, (p, t_lines, item_lines, hdr_h) in enumerate(p_plans):
        px = i * (pw + p_gap)
        hi = bool(p.get("highlight"))
        cap_bg = colors["accent"] if hi else colors["dark"]
        border = colors["accent"] if hi else colors["rule"]
        if cstyle == "bottom_rule_white":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke="none", sw=0, rx=0, tag="pil")
            svg.line(px, y + max_ph, px + pw, y + max_ph, colors["accent"] if hi else colors["dark"], sw=2.2 if hi else 1.5, tag="pilb")
        elif cstyle == "solid_outline_white":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke=colors["accent"] if hi else colors["dark"], sw=1.8 if hi else 1.3, rx=6, tag="pil")
        elif cstyle == "top_accent_white":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke=border, sw=1.0, rx=6, tag="pil")
            svg.rect(px, y, pw, 4.5, colors["accent"] if hi else colors["dark"], rx=2, tag="pilt")
        elif cstyle == "left_accent_white":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke=border, sw=1.0, rx=6, tag="pil")
            svg.rect(px, y, 4.5, max_ph, colors["accent"] if hi else colors["dark"], rx=2, tag="pill")
        elif cstyle == "soft_tinted_flat":
            svg.rect(px, y, pw, max_ph, colors["surface"], stroke="none", sw=0, rx=6, tag="pil")
        elif cstyle == "dark_header_body":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke=colors["dark"], sw=1.4, rx=6, tag="pil")
        elif cstyle == "minimal_outline":
            svg.rect(px, y, pw, max_ph, colors["white"], stroke=colors["rule"], sw=0.9, rx=6, tag="pil")
        else:
            svg.rect(px, y, pw, max_ph, colors["surface"], stroke=border, sw=1.5 if hi else 1, rx=6, tag="pil")
        if cstyle in {"minimal_outline", "top_accent_white", "left_accent_white", "bottom_rule_white"}:
            cap_fill = colors["white"]
            cap_ink = colors["accent"] if hi else colors["dark"]
            if cstyle != "bottom_rule_white":
                svg.line(px + 10, y + hdr_h, px + pw - 10, y + hdr_h, colors["rule"], sw=1.0, tag="pcdiv")
        else:
            cap_fill = cap_bg
            cap_ink = _ink(cap_bg)
            svg.rect(px, y, pw, hdr_h, cap_fill, rx=6, tag="pcap")
            svg.rect(px, y + hdr_h - 8, pw, 8, cap_fill, rx=0, tag="pcaps")
        p_icon = p.get("icon")
        if p_icon:
            svg.icon(p_icon, px + 22, y + hdr_h / 2, 18, cap_ink)
        ty = y + hdr_h / 2 - (len(t_lines) - 1) * 11
        tx_p = px + (pw + 18) / 2 if p_icon else (px + pw / 2)
        for ln in t_lines:
            svg.text(tx_p, ty, ln, 16 if len(pillars) >= 5 else 17, cap_ink, bold=True, anchor="middle", tag="pt")
            ty += 22
        iy = y + hdr_h + 14
        for il in item_lines:
            ih = len(il) * 22 + 10
            svg.rect(px + 10, iy, pw - 20, ih, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="pi")
            lty = iy + ih / 2 - (len(il) - 1) * 11
            for ln in il:
                svg.text(px + pw / 2, lty, ln, 15, colors["dark"], anchor="middle", tag="pit")
                lty += 22
            iy += ih + 8

    y += max_ph + 12.0

    # Foundation base
    f_items = foundation.get("items") or []
    fh = 74.0 if f_items else 52.0
    svg.rect(0, y, main_w, fh, colors["dark"], rx=6, tag="fnd")
    wrap(foundation["title"], 17, main_w - 32, 1, f"{where}.foundation.title", bold=True)
    svg.text(main_w / 2, y + (22 if f_items else fh / 2), foundation["title"], 17, colors["white"], bold=True, anchor="middle", tag="ft")
    if f_items:
        fw = (main_w - 24 - 12 * (len(f_items) - 1)) / len(f_items)
        for k, fi in enumerate(f_items):
            fx = 12 + k * (fw + 12)
            wrap(fi, 14, fw - 12, 1, f"{where}.foundation.items[{k}]")
            svg.rect(fx, y + 38, fw, 26, "#4A5660", rx=4, tag="fi")
            svg.text(fx + fw / 2, y + 51, fi, 14, colors["white"], anchor="middle", tag="fit")

    total_bottom = y + fh

    # Optional cross-cutting right side rail
    if rail:
        rx0 = main_w + gap_r
        rh = total_bottom - body_top
        svg.rect(rx0, body_top, rail_w, rh, colors["surface"], stroke=colors["dark"], sw=1.5, rx=6, tag="rail")
        svg.rect(rx0, body_top, rail_w, 42, colors["dark"], rx=6, tag="rh")
        svg.rect(rx0, body_top + 34, rail_w, 8, colors["dark"], rx=0, tag="rhs")
        wrap(rail["title"], 16, rail_w - 16, 1, f"{where}.side_rail.title", bold=True)
        svg.text(rx0 + rail_w / 2, body_top + 21, rail["title"], 16, colors["white"], bold=True, anchor="middle", tag="rht")
        ritems = rail.get("items") or []
        if ritems:
            avail = rh - 60
            step_y = avail / len(ritems)
            for k, ri in enumerate(ritems):
                il = wrap(ri, 14, rail_w - 28, 2, f"{where}.side_rail.items[{k}]")
                ry = body_top + 52 + k * step_y
                bh = min(step_y - 10, max(36.0, len(il) * 20 + 14))
                svg.rect(rx0 + 10, ry, rail_w - 20, bh, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="ri")
                lty = ry + bh / 2 - (len(il) - 1) * 10
                for ln in il:
                    svg.text(rx0 + rail_w / 2, lty, ln, 14, colors["dark"], anchor="middle", tag="rit")
                    lty += 20
    markup, w_out, h_out = svg.markup(bottom_pad=8)
    if cstyle:
        markup = markup.replace("<svg ", f'<svg data-htr-skin-family="card" data-htr-skin="{cstyle}" data-htr-skin-applied="1" ', 1)
    return markup, w_out, h_out

def architecture_frame_svg(spec, colors, where="architecture_frame"):
    layers = _items(spec, "layers", 2, 7, where)
    W = _width(spec, min_w=540)
    left_rail = spec.get("left_rail")
    right_rail = spec.get("right_rail")
    l_w = (136.0 if W >= 960 else 108.0) if left_rail else 0.0
    r_w = (136.0 if W >= 960 else 108.0) if right_rail else 0.0
    gap_side = 14.0 if W >= 960 else 10.0
    mid_x = l_w + (gap_side if left_rail else 0.0)
    mid_w = W - l_w - r_w - (gap_side if left_rail else 0.0) - (gap_side if right_rail else 0.0)
    if mid_w < 420:
        raise TemplateInputError(f"{where}: insufficient width for architecture_frame")

    svg = _Svg(W, spec.get("_prefix", "af"))
    label_w = 156.0 if mid_w >= 620 else 124.0
    raw_flow = spec.get("flow_arrows", True)
    arrow_dir = str(spec.get("arrow_direction") or ("down" if raw_flow else "none")).strip().lower()
    if arrow_dir not in {"down", "up", "none"}:
        raise TemplateInputError(f"{where}: arrow_direction must be 'down', 'up', or 'none'")
    flow_arrows = bool(raw_flow) and arrow_dir != "none"
    layer_gap = 22.0 if flow_arrows else 12.0
    y = 0.0

    for i, layer in enumerate(layers):
        if not layer.get("name"):
            raise TemplateInputError(f"{where}: layers[{i}].name is required")
        tone = layer.get("tone", "neutral")
        mods = layer.get("modules") or []
        groups = layer.get("groups") or []
        if not mods and not groups:
            raise TemplateInputError(f"{where}: layers[{i}] requires modules or groups")

        lh = 92.0 if groups else (82.0 if len(layers) <= 4 else (68.0 if len(layers) == 5 else 58.0))
        # Left layer label block
        l_bg = colors["accent"] if tone == "focus" else (colors["dark"] if tone in {"dark", "neutral"} else colors["muted"])
        svg.rect(mid_x, y, label_w, lh, l_bg, rx=6, tag="ll")
        l_icon = layer.get("icon")
        l_avail = label_w - (44 if l_icon else 24)
        nlines = _fit_sw_lines(layer["name"], 15 if len(layers) >= 6 else 16, l_avail, 2 if len(layers) <= 5 else 1, f"{where}.layers[{i}].name", bold=True)
        sub = _fit_sw_lines(layer["subtitle"], 13.5, l_avail, 1, f"{where}.layers[{i}].subtitle") if (layer.get("subtitle") and lh >= 64) else []
        if l_icon:
            svg.icon(l_icon, mid_x + 20, y + lh / 2, 18, _ink(l_bg))
        lx_txt = mid_x + (label_w + 22) / 2 if l_icon else (mid_x + label_w / 2)
        ty = y + lh / 2 - (len(nlines) + len(sub) - 1) * 9.5
        for ln in nlines:
            svg.text(lx_txt, ty, ln, 15 if len(layers) >= 6 else 16, _ink(l_bg), bold=True, anchor="middle", tag="lnt")
            ty += 19
        for ln in sub:
            svg.text(lx_txt, ty, ln, 13.5, "#D9E2EC", anchor="middle", tag="lns")
            ty += 15

        # Right module container
        bx = mid_x + label_w + 10
        bw = mid_w - label_w - 10
        box_bg = "#EEF5FC" if tone == "focus" else colors["surface"]
        box_stroke = colors["accent"] if tone == "focus" else colors["rule"]
        svg.rect(bx, y, bw, lh, box_bg, stroke=box_stroke, sw=1.2, rx=6, tag="lc")

        if groups:
            gw = (bw - 20 - 12 * (len(groups) - 1)) / len(groups)
            for g_i, g in enumerate(groups):
                gx = bx + 10 + g_i * (gw + 12)
                svg.rect(gx, y + 8, gw, lh - 16, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="lg")
                wrap(g["title"], 14, gw - 12, 1, f"{where}.layers[{i}].groups[{g_i}].title", bold=True)
                svg.text(gx + gw / 2, y + 23, g["title"], 14, colors["ink"], bold=True, anchor="middle", tag="lgt")
                gmods = g.get("modules") or []
                if gmods:
                    mw = (gw - 16 - 8 * (len(gmods) - 1)) / len(gmods)
                    for m_i, m in enumerate(gmods):
                        mx = gx + 8 + m_i * (mw + 8)
                        ml = m["title"] if isinstance(m, dict) else str(m)
                        wrap(ml, 14, mw - 8, 1, f"{where}.layers[{i}].groups[{g_i}].modules[{m_i}]")
                        svg.rect(mx, y + 40, mw, lh - 56, colors["surface"], rx=3, tag="gm")
                        svg.text(mx + mw / 2, y + 40 + (lh - 56) / 2, ml, 14, colors["dark"], anchor="middle", tag="gmt")
        else:
            seq_mods = bool(layer.get("sequential_modules")) and len(mods) >= 2
            mod_gap = 22.0 if seq_mods else 10.0
            mw = (bw - 20 - mod_gap * (len(mods) - 1)) / len(mods)
            for m_i, m in enumerate(mods):
                mx = bx + 10 + m_i * (mw + mod_gap)
                mtitle = m["title"] if isinstance(m, dict) else str(m)
                mdet = m.get("detail") if isinstance(m, dict) else None
                mtone = m.get("tone", "neutral") if isinstance(m, dict) else "neutral"
                mfill, mfg, mstr = _tone_style(mtone, colors)
                svg.rect(mx, y + 10, mw, lh - 20, mfill, stroke=colors["rule"] if mtone == "neutral" else mstr, sw=1.2, rx=4, tag="mod")
                mlines = wrap(mtitle, 15, mw - 14, 2, f"{where}.layers[{i}].modules[{m_i}]", bold=True)
                dlines = wrap(mdet, 14, mw - 14, 1, f"{where}.layers[{i}].modules[{m_i}].detail") if mdet else []
                mty = y + lh / 2 - (len(mlines) + len(dlines) - 1) * 9.5
                for ln in mlines:
                    svg.text(mx + mw / 2, mty, ln, 15, mfg, bold=True, anchor="middle", tag="mt")
                    mty += 19
                for ln in dlines:
                    svg.text(mx + mw / 2, mty, ln, 14, colors["white"] if mfill == colors["dark"] else colors["muted"], anchor="middle", tag="md")
                    mty += 16
                if seq_mods and m_i + 1 < len(mods):
                    ax1 = mx + mw + 2.0
                    ax2 = mx + mw + mod_gap - 3.0
                    svg.line(ax1, y + lh / 2, ax2 - 4.0, y + lh / 2, colors["accent"] if tone == "focus" else colors["soft"], sw=1.8, tag="ma")
                    _arrow_tip(svg, ax2, y + lh / 2, "right", colors["accent"] if tone == "focus" else colors["soft"], size=5.0, tag="mah")

        if flow_arrows and i + 1 < len(layers):
            acx = bx + bw / 2
            if arrow_dir == "up":
                svg.line(acx, y + lh + layer_gap - 2, acx, y + lh + 6, colors["soft"], sw=2, tag="fa")
                _arrow_tip(svg, acx, y + lh + 1, "up", colors["soft"], size=5.5)
            else:
                svg.line(acx, y + lh + 2, acx, y + lh + layer_gap - 6, colors["soft"], sw=2, tag="fa")
                _arrow_tip(svg, acx, y + lh + layer_gap - 1, "down", colors["soft"], size=5.5)
        y += lh + (layer_gap if i + 1 < len(layers) else 0)

    total_h = y

    def _draw_rail(rx0, rw, rail_spec, rname):
        svg.rect(rx0, 0, rw, total_h, colors["surface"], stroke=colors["dark"], sw=1.4, rx=6, tag="sr")
        svg.rect(rx0, 0, rw, 40, colors["dark"], rx=6, tag="srh")
        svg.rect(rx0, 32, rw, 8, colors["dark"], rx=0, tag="srhs")
        wrap(rail_spec["title"], 15, rw - 14, 1, f"{where}.{rname}.title", bold=True)
        svg.text(rx0 + rw / 2, 20, rail_spec["title"], 15, colors["white"], bold=True, anchor="middle", tag="srht")
        ritems = rail_spec.get("items") or []
        if ritems:
            avail = total_h - 54
            sy = avail / len(ritems)
            for k, ri in enumerate(ritems):
                il = wrap(ri, 14, rw - 20, 2, f"{where}.{rname}.items[{k}]")
                ry = 48 + k * sy
                bh = min(sy - 8, max(32.0, len(il) * 18 + 12))
                svg.rect(rx0 + 8, ry, rw - 16, bh, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="sri")
                lty = ry + bh / 2 - (len(il) - 1) * 9
                for ln in il:
                    svg.text(rx0 + rw / 2, lty, ln, 14, colors["dark"], anchor="middle", tag="srit")
                    lty += 18

    if left_rail:
        _draw_rail(0.0, l_w, left_rail, "left_rail")
    if right_rail:
        _draw_rail(W - r_w, r_w, right_rail, "right_rail")
    return svg.markup(bottom_pad=8)


# ============================================================================
# 6. tree_diagram (树状图: 自上而下组织/治理树 或 左到右 MECE 拆解树)
# ============================================================================

def _validate_tree(node, depth, where, stats):
    if not isinstance(node, dict) or not node.get("label"):
        raise TemplateInputError(f"{where}: tree node requires label")
    if depth > 3:
        raise TemplateInputError(f"{where}: tree_diagram supports depth up to 3 levels (root + 2 levels)")
    children = node.get("children") or []
    if not isinstance(children, list) or len(children) > 6:
        raise TemplateInputError(f"{where}: node may have at most 6 direct children")
    stats["max_depth"] = max(stats["max_depth"], depth)
    if not children:
        stats["leaves"] += 1
        return 1
    return sum(_validate_tree(c, depth + 1, f"{where}.children[{i}]", stats) for i, c in enumerate(children))


def tree_diagram_svg(spec, colors, where="tree_diagram"):
    root = spec.get("root")
    direction = spec.get("direction", "top_down")
    if direction not in {"top_down", "left_right"}:
        raise TemplateInputError(f"{where}: direction must be 'top_down' or 'left_right'")
    stats = {"max_depth": 1, "leaves": 0}
    total_leaves = _validate_tree(root, 1, f"{where}.root", stats)
    if stats["max_depth"] < 2 or total_leaves > 14:
        raise TemplateInputError(f"{where}: requires 2..3 levels and <=14 leaves (got depth={stats['max_depth']}, leaves={total_leaves})")
    W = _width(spec)
    svg = _Svg(W, spec.get("_prefix", "tr"))

    if direction == "top_down":
        leaf_gap = 12.0
        leaf_w = (W - leaf_gap * (total_leaves - 1)) / total_leaves
        if leaf_w < 84:
            raise TemplateInputError(f"{where}: too many leaves ({total_leaves}) for top_down; switch direction='left_right'")
        level_h = 74.0 if stats["max_depth"] == 3 else 84.0
        v_gap = 46.0

        def draw_td(node, depth, leaf_start):
            children = node.get("children") or []
            if not children:
                cx = leaf_start * (leaf_w + leaf_gap) + leaf_w / 2
                bw = min(leaf_w, 220.0)
                span = 1
            else:
                child_pos = []
                cur = leaf_start
                for ch in children:
                    ccx, cspan = draw_td(ch, depth + 1, cur)
                    child_pos.append(ccx)
                    cur += cspan
                span = cur - leaf_start
                cx = (child_pos[0] + child_pos[-1]) / 2
                bw = min(240.0 if depth == 1 else max(leaf_w, (child_pos[-1] - child_pos[0]) * 0.65), 280.0)
                # Orthogonal bus connector from parent bottom to children tops
                py_bot = (depth - 1) * (level_h + v_gap) + level_h
                cy_top = depth * (level_h + v_gap)
                ym = (py_bot + cy_top) / 2
                svg.line(cx, py_bot, cx, ym, colors["line"], sw=1.8, tag="el")
                svg.line(child_pos[0], ym, child_pos[-1], ym, colors["line"], sw=1.8, tag="eb")
                for ccx in child_pos:
                    svg.line(ccx, ym, ccx, cy_top, colors["line"], sw=1.8, tag="ec")

            y0 = (depth - 1) * (level_h + v_gap)
            tone = node.get("tone", "focus" if depth == 1 else "neutral")
            if depth == 1 and tone == "focus":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            elif depth == stats["max_depth"] and tone == "neutral":
                fill, fg, stroke = colors["surface"], colors["dark"], colors["rule"]
            else:
                fill, fg, stroke = _tone_style(tone, colors)
            svg.rect(cx - bw / 2, y0, bw, level_h, fill, stroke=stroke, sw=1.5, rx=6, tag="nd")
            if depth == 2 and tone == "neutral":
                svg.rect(cx - bw / 2, y0, bw, 4, colors["accent"], rx=0, tag="bar")
            fsize = 17 if depth == 1 else (15 if depth == 2 else 14)
            lines = wrap(node["label"], fsize, bw - 18, 2, f"{where}.{node['label']}", bold=(depth < 3))
            sub = wrap(node["subtitle"], 14, bw - 18, 1, f"{where}.{node['label']}.sub") if node.get("subtitle") else []
            ty = y0 + level_h / 2 - (len(lines) + len(sub) - 1) * (fsize * 0.62)
            for ln in lines:
                svg.text(cx, ty, ln, fsize, fg, bold=(depth < 3), anchor="middle", tag="nt")
                ty += fsize * 1.25
            for ln in sub:
                svg.text(cx, ty, ln, 14, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="ns")
                ty += 16
            return cx, span

        draw_td(root, 1, 0)
    else:
        # Left-to-right MECE breakdown tree
        depth_count = stats["max_depth"]
        col_gap = 62.0
        col_w = (W - col_gap * (depth_count - 1)) / depth_count
        leaf_h = 46.0 if total_leaves <= 8 else 36.0
        leaf_gap = 12.0

        def draw_lr(node, depth, leaf_start):
            children = node.get("children") or []
            x0 = (depth - 1) * (col_w + col_gap)
            if not children:
                cy = leaf_start * (leaf_h + leaf_gap) + leaf_h / 2
                bh = leaf_h
                span = 1
            else:
                child_ys = []
                cur = leaf_start
                for ch in children:
                    ccy, cspan = draw_lr(ch, depth + 1, cur)
                    child_ys.append(ccy)
                    cur += cspan
                span = cur - leaf_start
                cy = (child_ys[0] + child_ys[-1]) / 2
                bh = min(68.0, max(leaf_h, 54.0))
                xm = x0 + col_w + col_gap / 2
                cx_next = depth * (col_w + col_gap)
                svg.line(x0 + col_w, cy, xm, cy, colors["line"], sw=1.8, tag="el")
                svg.line(xm, child_ys[0], xm, child_ys[-1], colors["line"], sw=1.8, tag="eb")
                for ccy in child_ys:
                    svg.line(xm, ccy, cx_next, ccy, colors["line"], sw=1.8, tag="ec")

            y0 = cy - bh / 2
            tone = node.get("tone", "focus" if depth == 1 else "neutral")
            if depth == 1 and tone == "focus":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            elif depth == depth_count and tone == "neutral":
                fill, fg, stroke = colors["surface"], colors["dark"], colors["rule"]
            else:
                fill, fg, stroke = _tone_style(tone, colors)
            svg.rect(x0, y0, col_w, bh, fill, stroke=stroke, sw=1.5, rx=6, tag="nd")
            if depth == 2 and tone == "neutral":
                svg.rect(x0, y0, 4, bh, colors["accent"], rx=0, tag="bar")
            fsize = 16 if depth == 1 else 14
            lines = wrap(node["label"], fsize, col_w - 24, 2, f"{where}.{node['label']}", bold=(depth < depth_count))
            ty = cy - (len(lines) - 1) * (fsize * 0.6)
            for ln in lines:
                svg.text(x0 + col_w / 2, ty, ln, fsize, fg, bold=(depth < depth_count), anchor="middle", tag="nt")
                ty += fsize * 1.25
            return cy, span

        draw_lr(root, 1, 0)
    return svg.markup(bottom_pad=10)


# ============================================================================
# 7. decision_tree (二叉树 / 是非条件决策树: 问题节点 -> 是/否双分支 -> 结论叶节点)
# ============================================================================

def _validate_binary(node, depth, where):
    if not isinstance(node, dict):
        raise TemplateInputError(f"{where}: binary tree node must be an object")
    if depth > 4:
        raise TemplateInputError(f"{where}: decision_tree supports up to 4 levels")
    if "question" in node:
        if "yes" not in node or "no" not in node:
            raise TemplateInputError(f"{where}: question node requires both 'yes' and 'no' branches")
        ly, dy = _validate_binary(node["yes"], depth + 1, f"{where}.yes")
        ln, dn = _validate_binary(node["no"], depth + 1, f"{where}.no")
        return ly + ln, max(dy, dn)
    if "outcome" in node:
        return 1, depth
    raise TemplateInputError(f"{where}: node requires either 'question' (branch) or 'outcome' (leaf)")


def decision_tree_svg(spec, colors, where="decision_tree"):
    root = spec.get("root")
    total_leaves, max_depth = _validate_binary(root, 1, f"{where}.root")
    if max_depth < 2 or total_leaves > 8:
        raise TemplateInputError(f"{where}: requires 2..4 levels and <=8 outcomes (got depth={max_depth}, leaves={total_leaves})")
    W = _width(spec, min_w=380)
    svg = _Svg(W, spec.get("_prefix", "dt"))

    col_gap = 78.0 if W >= 660 else (54.0 if W >= 520 else 44.0)
    col_w = (W - col_gap * (max_depth - 1)) / max_depth
    if col_w < 105:
        raise TemplateInputError(f"{where}: canvas width {W}px too narrow for {max_depth}-level decision_tree")
    leaf_h = 66.0 if total_leaves <= 4 else (52.0 if total_leaves <= 6 else 44.0)
    leaf_gap = 18.0 if total_leaves <= 4 else 12.0

    def draw(node, depth, leaf_start):
        x0 = (depth - 1) * (col_w + col_gap)
        if "outcome" in node:
            cy = leaf_start * (leaf_h + leaf_gap) + leaf_h / 2
            y0 = cy - leaf_h / 2
            tone = node.get("tone", "neutral")
            if tone == "recommend":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            elif tone == "risk":
                fill, fg, stroke = colors["risk_soft"], colors["risk"], colors["risk"]
            else:
                fill, fg, stroke = colors["surface"], colors["dark"], colors["rule"]
            svg.rect(x0, y0, col_w, leaf_h, fill, stroke=stroke, sw=1.5, rx=6, tag="lf")
            lines = wrap(node["outcome"], 15, col_w - 22, 2, f"{where}.{node['outcome']}", bold=True)
            det = wrap(node["detail"], 14, col_w - 22, 1, f"{where}.{node['outcome']}.detail") if node.get("detail") else []
            ty = cy - (len(lines) + len(det) - 1) * 9.5
            for l in lines:
                svg.text(x0 + col_w / 2, ty, l, 15, fg, bold=True, anchor="middle", tag="lt")
                ty += 19
            for l in det:
                svg.text(x0 + col_w / 2, ty, l, 14, "#D9E2EC" if fill == colors["dark"] else colors["muted"], anchor="middle", tag="ld")
                ty += 16
            return cy, 1

        y_cy, y_span = draw(node["yes"], depth + 1, leaf_start)
        n_cy, n_span = draw(node["no"], depth + 1, leaf_start + y_span)
        cy = (y_cy + n_cy) / 2
        bh = max(62.0, leaf_h)
        y0 = cy - bh / 2

        # Draw binary question card with subtle diamond indicator
        svg.rect(x0, y0, col_w, bh, colors["white"], stroke=colors["dark"], sw=1.8, rx=6, tag="qn")
        svg.rect(x0, y0, 5, bh, colors["accent"] if depth == 1 else colors["dark"], rx=0, tag="qbar")
        qlines = wrap(node["question"], 15, col_w - 26, 2, f"{where}.{node['question']}", bold=True)
        ty = cy - (len(qlines) - 1) * 10
        for l in qlines:
            svg.text(x0 + col_w / 2 + 2, ty, l, 15, colors["ink"], bold=True, anchor="middle", tag="qt")
            ty += 20

        # Branch connectors with explicit yes/no pill labels
        nx = depth * (col_w + col_gap)
        xm = x0 + col_w + (26.0 if W >= 660 else (14.0 if W >= 520 else 10.0))
        yes_lbl = node.get("yes_label", "是")
        no_lbl = node.get("no_label", "否")
        # Yes (upper) branch
        svg.path(f"M{x0 + col_w:.1f} {cy:.1f} H{xm:.1f} V{y_cy:.1f} H{nx - 8:.1f}", colors["accent"], sw=2.0, tag="by")
        _arrow_tip(svg, nx, y_cy, "right", colors["accent"], size=6.5)
        _badge_pill(svg, (xm + nx - 8) / 2, y_cy, yes_lbl, colors["accent"], _ink(colors["accent"]), size=14)
        # No (lower) branch
        svg.path(f"M{x0 + col_w:.1f} {cy:.1f} H{xm:.1f} V{n_cy:.1f} H{nx - 8:.1f}", colors["muted"], sw=2.0, tag="bn")
        _arrow_tip(svg, nx, n_cy, "right", colors["muted"], size=6.5)
        _badge_pill(svg, (xm + nx - 8) / 2, n_cy, no_lbl, colors["white"], colors["dark"], size=14, stroke=colors["rule"])
        return cy, y_span + n_span

    draw(root, 1, 0)
    return svg.markup(bottom_pad=10)


# ============================================================================
# 8. cycle_loop (闭环飞轮图: 中心核 + 3-6 阶段顺时针环 + 左右对称外挂说明)
# ============================================================================

def cycle_loop_svg(spec, colors, where="cycle_loop"):
    center = spec.get("center")
    if not isinstance(center, dict) or not center.get("title"):
        raise TemplateInputError(f"{where}: center requires title")
    stages = _items(spec, "stages", 3, 8, where)
    W = _width(spec)
    H = 440.0
    svg = _Svg(W, spec.get("_prefix", "cy"))

    cx, cy = W / 2, H / 2
    ring_r = 150.0
    node_r = 50.0
    hub_r = 70.0
    n = len(stages)

    # Ring guide arcs between adjacent nodes (polygonal segments for 100% native editability)
    angles = [-math.pi / 2 + i * (2 * math.pi / n) for i in range(n)]
    ang_gap = math.asin(min(0.85, (node_r + 12) / ring_r))
    for i in range(n):
        a0 = angles[i] + ang_gap
        a1 = angles[(i + 1) % n] - ang_gap
        if a1 < a0:
            a1 += 2 * math.pi
        steps = 10
        pts = [(cx + ring_r * math.cos(a0 + (a1 - a0) * k / steps),
                cy + ring_r * math.sin(a0 + (a1 - a0) * k / steps)) for k in range(steps + 1)]
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        svg.path(d, colors["line"], sw=3.0, tag="arc")
        # Tangent arrowhead at end of arc
        ex, ey = pts[-1]
        px, py = pts[-2]
        ang = math.atan2(ey - py, ex - px)
        ah = 9.0
        _poly(svg, [
            (ex, ey),
            (ex - ah * math.cos(ang - 0.55), ey - ah * math.sin(ang - 0.55)),
            (ex - ah * math.cos(ang + 0.55), ey - ah * math.sin(ang + 0.55)),
        ], colors["dark"], tag="aah")

    # Central hub circle
    svg.circle(cx, cy, hub_r, colors["dark"], tag="hub")
    clines = wrap(center["title"], 16, hub_r * 1.72, 2, f"{where}.center.title", bold=True)
    csub = wrap(center["subtitle"], 14, hub_r * 1.65, 1, f"{where}.center.subtitle") if center.get("subtitle") else []
    ty = cy - (len(clines) + len(csub) - 1) * 10.5
    for l in clines:
        svg.text(cx, ty, l, 16, colors["white"], bold=True, anchor="middle", tag="ht")
        ty += 21
    for l in csub:
        svg.text(cx, ty, l, 14, "#D9E2EC", anchor="middle", tag="hs")
        ty += 18

    # Stage nodes + symmetric external callouts (strictly 2+2 for 4 stages, 3+3 for 6 stages)
    card_w = 290.0
    side_cards = {"left": [], "right": []}
    for i, st in enumerate(stages):
        if not st.get("title"):
            raise TemplateInputError(f"{where}: stages[{i}].title is required")
        ang = angles[i]
        nx = cx + ring_r * math.cos(ang)
        ny = cy + ring_r * math.sin(ang)
        tone = st.get("tone", "neutral")
        fill = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["white"])
        stroke = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
        fg = _ink(fill)
        svg.circle(nx, ny, node_r, fill, stroke=stroke, sw=2.5, tag="sn")
        badge = st.get("badge", f"0{i + 1}")
        svg.text(nx, ny - 15, badge, 14, fg if fill != colors["white"] else colors["accent"], bold=True, anchor="middle", tag="sb")
        tlines = wrap(st["title"], 14, node_r * 1.72, 2, f"{where}.stages[{i}].title", bold=True)
        tty = ny + (8 if len(tlines) == 1 else 2)
        for l in tlines:
            svg.text(nx, tty, l, 14, fg, bold=True, anchor="middle", tag="st")
            tty += 17

        if st.get("detail"):
            dlines = wrap(st["detail"], 14, card_w - 42, 2, f"{where}.stages[{i}].detail")
            ch = len(dlines) * 20 + 22
            # Right half + top (12 o'clock) on right; left half + bottom (6 o'clock) on left for exact symmetry
            on_right = (math.cos(ang) > 0.05) or (abs(math.cos(ang)) <= 0.05 and math.sin(ang) < 0)
            desired_y = min(max(12.0, ny - ch / 2), H - ch - 12.0)
            side_cards["right" if on_right else "left"].append({
                "nx": nx, "ny": ny, "ch": ch, "y": desired_y, "on_right": on_right,
                "stroke": stroke, "dlines": dlines,
            })

    for side_list in side_cards.values():
        if not side_list:
            continue
        side_list.sort(key=lambda c: c["y"])
        gap_c = 10.0
        for idx_c in range(1, len(side_list)):
            prev = side_list[idx_c - 1]
            cur = side_list[idx_c]
            cur["y"] = max(cur["y"], prev["y"] + prev["ch"] + gap_c)
        if side_list[-1]["y"] + side_list[-1]["ch"] > H - 10.0:
            side_list[-1]["y"] = H - 10.0 - side_list[-1]["ch"]
            for idx_c in range(len(side_list) - 2, -1, -1):
                nxt = side_list[idx_c + 1]
                side_list[idx_c]["y"] = min(side_list[idx_c]["y"], nxt["y"] - side_list[idx_c]["ch"] - gap_c)
        for c in side_list:
            on_right = c["on_right"]
            card_x = W - card_w if on_right else 0.0
            card_y = c["y"]
            ch = c["ch"]
            svg.rect(card_x, card_y, card_w, ch, colors["surface"], stroke=colors["rule"], sw=1, rx=6, tag="sc")
            bar_x = card_x if on_right else card_x + card_w - 4
            svg.rect(bar_x, card_y, 4, ch, c["stroke"], rx=0, tag="scb")
            lx1 = c["nx"] + (node_r + 2 if on_right else -(node_r + 2))
            lx2 = card_x if on_right else card_x + card_w
            svg.line(lx1, c["ny"], lx2, card_y + ch / 2, colors["line"], sw=1.4, dash="3 3", tag="sl")
            dty = card_y + ch / 2 - (len(c["dlines"]) - 1) * 10
            for l in c["dlines"]:
                svg.text(card_x + 14, dty, l, 14, colors["dark"], tag="sdt")
                dty += 20
    svg._grow(H)
    return svg.markup(bottom_pad=6)


# ============================================================================
# 9. quadrant_matrix (2x2 决策象限图: 双轴 + 4 象限 + 坐标定位点与防碰撞标注)
# ============================================================================

def quadrant_matrix_svg(spec, colors, where="quadrant_matrix"):
    xa = spec.get("x_axis") or {}
    ya = spec.get("y_axis") or {}
    if not xa.get("label") or not ya.get("label"):
        raise TemplateInputError(f"{where}: x_axis.label and y_axis.label are required")
    quads = spec.get("quadrants") or {}
    items = _items(spec, "items", 2, 14, where)
    W = _width(spec)
    svg = _Svg(W, spec.get("_prefix", "qm"))

    px, py = 120.0, 28.0
    pw, ph = W - 180.0, 380.0
    mx, my = px + pw / 2, py + ph / 2
    focus_q = spec.get("focus_quadrant", "top_right")

    # 4 quadrant backgrounds
    q_rects = {
        "top_left": (px, py, pw / 2, ph / 2, px + 14, py + 22, "start"),
        "top_right": (mx, py, pw / 2, ph / 2, px + pw - 14, py + 22, "end"),
        "bottom_left": (px, my, pw / 2, ph / 2, px + 14, py + ph - 16, "start"),
        "bottom_right": (mx, my, pw / 2, ph / 2, px + pw - 14, py + ph - 16, "end"),
    }
    for qk, (qx, qy, qw, qh, lx, ly, anc) in q_rects.items():
        bg = "#EEF5FC" if qk == focus_q else ("#FAFBFB" if qk in {"top_left", "bottom_right"} else colors["white"])
        svg.rect(qx, qy, qw, qh, bg, stroke=colors["rule"], sw=1, rx=0, tag="qb")
        if quads.get(qk):
            wrap(quads[qk], 14, qw - 24, 1, f"{where}.quadrants.{qk}", bold=True)
            svg.text(lx, ly, quads[qk], 14, colors["accent"] if qk == focus_q else colors["soft"], bold=True, anchor=anc, tag="ql")

    # Axes with arrowheads
    svg.line(px, my, px + pw, my, colors["line"], sw=1.5, dash="5 4", tag="mx")
    svg.line(mx, py, mx, py + ph, colors["line"], sw=1.5, dash="5 4", tag="my")
    svg.line(px, py + ph, px + pw + 18, py + ph, colors["dark"], sw=2.2, tag="ax")
    _arrow_tip(svg, px + pw + 22, py + ph, "right", colors["dark"], size=7)
    svg.line(px, py + ph, px, py - 14, colors["dark"], sw=2.2, tag="ay")
    _arrow_tip(svg, px, py - 18, "up", colors["dark"], size=7)

    # Axis labels
    svg.text(mx, py + ph + 34, xa["label"], 16, colors["ink"], bold=True, anchor="middle", tag="xl")
    if xa.get("low"):
        svg.text(px + 8, py + ph + 24, xa["low"], 14, colors["muted"], tag="xlo")
    if xa.get("high"):
        svg.text(px + pw - 8, py + ph + 24, xa["high"], 14, colors["muted"], anchor="end", tag="xhi")
    yls = wrap(ya["label"], 16, 100, 2, f"{where}.y_axis.label", bold=True)
    yty = my - (len(yls) - 1) * 10
    for l in yls:
        svg.text(px - 18, yty, l, 16, colors["ink"], bold=True, anchor="end", tag="yl")
        yty += 20
    if ya.get("high"):
        svg.text(px - 14, py + 12, ya["high"], 14, colors["muted"], anchor="end", tag="yhi")
    if ya.get("low"):
        svg.text(px - 14, py + ph - 12, ya["low"], 14, colors["muted"], anchor="end", tag="ylo")

    # Plotted points with simple greedy collision-avoidance label offsets
    placed = []
    size_map = {"sm": 8, "md": 11, "lg": 14}
    for i, it in enumerate(items):
        if not it.get("label"):
            raise TemplateInputError(f"{where}: items[{i}].label is required")
        xv, yv = it.get("x"), it.get("y")
        if not isinstance(xv, (int, float)) or not isinstance(yv, (int, float)) or not (0 <= xv <= 100 and 0 <= yv <= 100):
            raise TemplateInputError(f"{where}: items[{i}] requires numeric x, y in [0, 100]")
        ix = px + 24 + (xv / 100.0) * (pw - 48)
        iy = py + ph - 24 - (yv / 100.0) * (ph - 48)
        r = size_map.get(it.get("size", "md"), 11)
        tone = it.get("tone", "neutral")
        col = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
        svg.circle(ix, iy, r, col, stroke=colors["white"], sw=2, tag="pt")

        lbl = it["label"]
        wrap(lbl, 14, 180, 1, f"{where}.items[{i}].label", bold=(tone != "neutral"))
        lw = text_width(lbl, 14, tone != "neutral")
        lh = 20.0
        candidates = [
            (ix + r + 8, iy, "start", ix + r + 8, ix + r + 8 + lw, iy - 10, iy + 10),
            (ix - r - 8, iy, "end", ix - r - 8 - lw, ix - r - 8, iy - 10, iy + 10),
            (ix, iy - r - 12, "middle", ix - lw / 2, ix + lw / 2, iy - r - 22, iy - r - 2),
            (ix, iy + r + 14, "middle", ix - lw / 2, ix + lw / 2, iy + r + 4, iy + r + 24),
        ]
        chosen = candidates[0]
        for cand in candidates:
            _, _, _, l0, l1, t0, t1 = cand
            if l0 < px + 2 or l1 > px + pw - 2 or t0 < py + 2 or t1 > py + ph - 2:
                continue
            if all(l1 < ox0 or l0 > ox1 or t1 < oy0 or t0 > oy1 for ox0, ox1, oy0, oy1 in placed):
                chosen = cand
                break
        lx, ly, anc, l0, l1, t0, t1 = chosen
        placed.append((l0, l1, t0, t1))
        svg.text(lx, ly, lbl, 14, col if tone != "neutral" else colors["ink"], bold=(tone != "neutral"), anchor=anc, tag="pl")
    return svg.markup(bottom_pad=12)


# ============================================================================
# 10. workstream_roadmap (工作流季度/阶段路线图: 条线 × 季度/阶段跨列条 + 闸门 + 当前期高亮)
# ============================================================================

def workstream_roadmap_svg(spec, colors, where="workstream_roadmap"):
    periods = spec.get("periods")
    if not isinstance(periods, list) or not 2 <= len(periods) <= 8:
        raise TemplateInputError(f"{where}: periods requires 2..8 period labels")
    workstreams = _items(spec, "workstreams", 2, 8, where)
    W = _width(spec, min_w=640)
    n_p = len(periods)
    cur_p = spec.get("current_period")
    if cur_p is not None:
        if type(cur_p) is not int or not 0 <= cur_p < n_p:
            raise TemplateInputError(f"{where}: current_period must be an integer 0..{n_p - 1}")

    stream_w = 186.0 if W >= 960 else 152.0
    plot_x = stream_w
    plot_w = W - stream_w
    col_w = plot_w / n_p
    if col_w < 78:
        raise TemplateInputError(f"{where}: canvas too narrow for {n_p} periods")

    svg = _Svg(W, spec.get("_prefix", "wr"))
    hdr_h = 44.0

    # Parse and lane-pack items in each workstream
    lanes_layout = []
    bar_h = 34.0
    bar_gap = 8.0
    lane_pad = 12.0
    for wi, ws in enumerate(workstreams):
        if not ws.get("name"):
            raise TemplateInputError(f"{where}: workstreams[{wi}].name is required")
        w_items = ws.get("items") or []
        if not isinstance(w_items, list) or not w_items:
            raise TemplateInputError(f"{where}: workstreams[{wi}].items requires at least 1 deliverable")
        tracks: list[list[tuple[float, float, dict]]] = []
        for ii, it in enumerate(w_items):
            if not isinstance(it, dict) or not it.get("label"):
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}].label is required")
            sc = it.get("start_col")
            sp = it.get("span", 1)
            if not isinstance(sc, (int, float)) or not isinstance(sp, (int, float)) or sp <= 0:
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}] requires valid start_col and positive span")
            sc_f, sp_f = float(sc), float(sp)
            if sc_f < 0 or sc_f + sp_f > n_p + 1e-6:
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}] span [{sc_f}, {sc_f + sp_f}] exceeds 0..{n_p}")
            placed = False
            for tr in tracks:
                if all(sc_f >= e - 1e-6 or sc_f + sp_f <= s + 1e-6 for s, e, _ in tr):
                    tr.append((sc_f, sc_f + sp_f, it))
                    placed = True
                    break
            if not placed:
                tracks.append([(sc_f, sc_f + sp_f, it)])
        n_lines = wrap(ws["name"], 15, stream_w - 24, 2, f"{where}.workstreams[{wi}].name", bold=True)
        owner = str(ws.get("owner", "")).strip()
        min_text_h = len(n_lines) * 20 + (20 if owner else 0) + 20
        lane_h = max(min_text_h, lane_pad * 2 + len(tracks) * bar_h + max(0, len(tracks) - 1) * bar_gap)
        lanes_layout.append((ws, n_lines, owner, tracks, lane_h))

    gates = spec.get("gates") or []
    gate_h = 54.0 if gates else 0.0
    total_body_h = sum(l[4] for l in lanes_layout)

    # Current-period subtle background wash
    if cur_p is not None:
        svg.rect(plot_x + cur_p * col_w, hdr_h, col_w, total_body_h + gate_h, _tint(colors["accent"], 0.91), rx=0, tag="cwash")

    # Header bar
    svg.rect(0, 0, stream_w, hdr_h, colors["dark"], rx=0, tag="hs")
    svg.text(14, hdr_h / 2, spec.get("stream_header", "工作流 / 条线"), 15, colors["white"], bold=True, tag="hst")
    for ci, plbl in enumerate(periods):
        px = plot_x + ci * col_w
        bg = colors["accent"] if ci == cur_p else colors["dark"]
        svg.rect(px, 0, col_w, hdr_h, bg, stroke=colors["white"], sw=1, rx=0, tag="hp")
        wrap(str(plbl), 15, col_w - 12, 1, f"{where}.periods[{ci}]", bold=True)
        svg.text(px + col_w / 2, hdr_h / 2, str(plbl), 15, _ink(bg), bold=True, anchor="middle", tag="hpt")

    # Draw workstream lanes and bars
    y = hdr_h
    for wi, (ws, n_lines, owner, tracks, lane_h) in enumerate(lanes_layout):
        row_bg = colors["white"] if wi % 2 == 0 else "#F8F9FA"
        svg.rect(0, y, stream_w, lane_h, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="lbg")
        svg.rect(plot_x, y, plot_w, lane_h, row_bg if cur_p is None else "none", stroke=colors["rule"], sw=1, rx=0, tag="pbg")
        # Vertical period dividers
        for ci in range(1, n_p):
            svg.line(plot_x + ci * col_w, y, plot_x + ci * col_w, y + lane_h, colors["rule"], sw=1, tag="vg")
        # Stream name & owner
        ty = y + lane_h / 2 - ((len(n_lines) * 20 + (18 if owner else 0)) / 2) + 10
        for ln in n_lines:
            svg.text(14, ty, ln, 15, colors["ink"], bold=True, tag="sn")
            ty += 20
        if owner:
            svg.text(14, ty + 2, owner, 14, colors["muted"], tag="so")

        # Deliverable bars
        for ti, tr in enumerate(tracks):
            by = y + lane_pad + ti * (bar_h + bar_gap)
            for sc_f, ec_f, it in tr:
                bx = plot_x + sc_f * col_w + 6
                bw = max(36.0, (ec_f - sc_f) * col_w - 12)
                tone = it.get("tone", "neutral")
                if tone == "focus":
                    fill, fg, stroke = colors["accent"], _ink(colors["accent"]), colors["accent"]
                elif tone == "risk":
                    fill, fg, stroke = colors["risk_soft"], colors["risk"], colors["risk"]
                elif tone == "dark":
                    fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
                else:
                    fill, fg, stroke = colors["white"], colors["dark"], colors["dark"]
                svg.rect(bx, by, bw, bar_h, fill, stroke=stroke, sw=1.5, rx=5, tag="bar")
                if tone == "neutral":
                    svg.rect(bx, by, 5, bar_h, colors["dark"], rx=0, tag="bcap")
                lbl_lines = wrap(it["label"], 14, bw - 18, 1, f"{where}.{it['label']}", bold=(tone != "neutral"))
                svg.text(bx + bw / 2 + (2 if tone == "neutral" else 0), by + bar_h / 2, lbl_lines[0], 14, fg,
                         bold=(tone != "neutral"), anchor="middle", tag="bt")
        y += lane_h

    # Optional milestone gate row at bottom
    if gates:
        svg.rect(0, y, W, gate_h, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="gbg")
        svg.text(14, y + gate_h / 2, spec.get("gate_header", "阶段闸门"), 14, colors["dark"], bold=True, tag="gl")
        for gi, g in enumerate(gates):
            if not isinstance(g, dict) or not g.get("label"):
                raise TemplateInputError(f"{where}: gates[{gi}] requires col and label")
            gc = float(g.get("col", 0))
            if gc < 0 or gc > n_p:
                raise TemplateInputError(f"{where}: gates[{gi}].col must be within 0..{n_p}")
            gx = min(max(plot_x + 48.0, plot_x + gc * col_w), W - 48.0)
            gtone = g.get("tone", "focus")
            gcol = colors["risk"] if gtone == "risk" else (colors["accent"] if gtone == "focus" else colors["dark"])
            dy = y + 16.0
            _poly(svg, [(gx, dy - 8), (gx + 8, dy), (gx, dy + 8), (gx - 8, dy)], gcol, tag="gd")
            wrap(g["label"], 14, col_w * 0.95, 1, f"{where}.gates[{gi}].label", bold=True)
            svg.text(gx, y + 38.0, g["label"], 14, gcol, bold=True, anchor="middle", tag="gt")
    return svg.markup(bottom_pad=8)


# ============================================================================
# 11. chevron_flow (价值链 / 端到端阶段大箭头图: 咬合大箭头 + 下挂交付卡)
# ============================================================================

def chevron_flow_svg(spec, colors, where="chevron_flow"):
    stages = _items(spec, "stages", 2, 8, where)
    W = _width(spec, min_w=640)
    n = len(stages)
    gap = 8.0
    tip = 18.0 if n >= 7 else 20.0
    two_rows = n >= 7
    row_splits = [stages[: (n + 1) // 2], stages[(n + 1) // 2 :]] if two_rows else [stages]
    max_cols = max(len(r) for r in row_splits)
    seg_w = (W - gap * (max_cols - 1)) / max_cols
    if seg_w < 130:
        raise TemplateInputError(f"{where}: canvas width {W}px too narrow for {n} chevron stages")

    svg = _Svg(W, spec.get("_prefix", "ch"))
    chev_h = 66.0 if two_rows else 74.0
    has_cards = any(st.get("items") or st.get("metric") for st in stages)
    y_cursor = 0.0
    global_idx = 0

    for r_idx, row_stages in enumerate(row_splits):
        rn = len(row_stages)
        r_seg_w = (W - gap * (rn - 1)) / rn
        card_plans = []
        max_card_h = 116.0 if two_rows else 160.0
        for st in row_stages:
            i = global_idx
            global_idx += 1
            if not st.get("title"):
                raise TemplateInputError(f"{where}: stages[{i}].title is required")
            t_avail = r_seg_w - tip * 1.4 - (38 if st.get("icon") else 16)
            t_lines = _fit_sw_lines(st["title"], 15 if two_rows else 16, max(72.0, t_avail), 2, f"{where}.stages[{i}].title", bold=True)
            sub = _fit_sw_lines(st["subtitle"], 13.5, max(72.0, t_avail), 1, f"{where}.stages[{i}].subtitle") if st.get("subtitle") else []
            raw_items = st.get("items") or []
            if len(raw_items) > 4:
                raise TemplateInputError(f"{where}: stages[{i}].items supports at most 4 bullets")
            items = [_fit_sw_lines(it, 13.5 if two_rows else 14, r_seg_w - 26, 2, f"{where}.stages[{i}].items[{k}]") for k, it in enumerate(raw_items)]
            metric = str(st.get("metric", "")).strip()
            if metric:
                metric = _fit_sw_lines(metric, 13.5 if two_rows else 14, r_seg_w - 22, 1, f"{where}.stages[{i}].metric", bold=True)[0]
            need_h = 14 + sum(len(il) * 19 + 12 for il in items) + (34 if metric else 0) + 8
            max_card_h = max(max_card_h, need_h)
            card_plans.append((i, st, t_lines, sub, items, metric))

        for loc_i, (i, st, t_lines, sub, items, metric) in enumerate(card_plans):
            x0 = loc_i * (r_seg_w + gap)
            x1 = x0 + r_seg_w
            tone = st.get("tone", "neutral")
            if tone in {"focus", "recommend"}:
                fill, fg, stroke = colors["accent"], _ink(colors["accent"]), colors["accent"]
            elif tone == "risk":
                fill, fg, stroke = colors["risk"], colors["white"], colors["risk"]
            else:
                fill = colors["dark"] if i % 2 == 0 else "#4A5660"
                fg, stroke = colors["white"], colors["rule"]

            if loc_i == 0 and r_idx == 0:
                pts = [(x0, y_cursor), (x1 - tip, y_cursor), (x1, y_cursor + chev_h / 2), (x1 - tip, y_cursor + chev_h), (x0, y_cursor + chev_h)]
                cx = x0 + (r_seg_w - tip * 0.6) / 2
            else:
                pts = [(x0, y_cursor), (x1 - tip, y_cursor), (x1, y_cursor + chev_h / 2), (x1 - tip, y_cursor + chev_h), (x0, y_cursor + chev_h), (x0 + tip, y_cursor + chev_h / 2)]
                cx = x0 + (r_seg_w + tip * 0.2) / 2
            _poly(svg, pts, fill, tag="chv")

            st_icon = st.get("icon")
            if st_icon:
                ic_x = x0 + (22 if (loc_i == 0 and r_idx == 0) else (tip + 18))
                svg.icon(st_icon, ic_x, y_cursor + chev_h / 2, 18, fg)
                cx += 10

            badge = st.get("badge") or f"0{i + 1}"
            total_lines = len(t_lines) + len(sub)
            ty = y_cursor + chev_h / 2 - (total_lines - 1) * 10
            if badge and len(t_lines) == 1 and not sub:
                svg.text(cx, y_cursor + chev_h * 0.30, str(badge), 13.5, "#D9E2EC" if fg == colors["white"] else colors["muted"], bold=True, anchor="middle", tag="cb")
                svg.text(cx, y_cursor + chev_h * 0.66, t_lines[0], 15 if two_rows else 16, fg, bold=True, anchor="middle", tag="ct")
            else:
                for ln in t_lines:
                    svg.text(cx, ty, ln, 15 if two_rows else 16, fg, bold=True, anchor="middle", tag="ct")
                    ty += 20
                for ln in sub:
                    svg.text(cx, ty, ln, 13.5, "#D9E2EC" if fg == colors["white"] else colors["muted"], anchor="middle", tag="cs")
                    ty += 17

            if has_cards:
                cy0 = y_cursor + chev_h + 12.0
                card_bg = colors["white"] if tone in {"focus", "recommend", "risk"} else colors["surface"]
                svg.rect(x0, cy0, r_seg_w, max_card_h, card_bg, stroke=stroke, sw=1.5 if tone != "neutral" else 1, rx=6, tag="cd")
                iy = cy0 + 12.0
                for il in items:
                    bh = len(il) * 19 + 10
                    svg.rect(x0 + 8, iy, r_seg_w - 16, bh, colors["surface"] if card_bg == colors["white"] else colors["white"],
                             stroke=colors["rule"], sw=1, rx=4, tag="ci")
                    lty = iy + bh / 2 - (len(il) - 1) * 9.5
                    for ln in il:
                        svg.text(x0 + r_seg_w / 2, lty, ln, 13.5 if two_rows else 14, colors["dark"], anchor="middle", tag="cit")
                        lty += 19
                    iy += bh + 7
                if metric:
                    my = cy0 + max_card_h - 30.0
                    mbg = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk_soft"] if tone == "risk" else colors["dark"])
                    mfg = _ink(mbg) if tone != "risk" else colors["risk"]
                    svg.rect(x0 + 8, my, r_seg_w - 16, 24, mbg, rx=4, tag="cm")
                    svg.text(x0 + r_seg_w / 2, my + 12, metric, 13.5 if two_rows else 14, mfg, bold=True, anchor="middle", tag="cmt")
        y_cursor += chev_h + (max_card_h + 26.0 if has_cards else 20.0)
    return svg.markup(bottom_pad=8)


# ============================================================================
# 12. funnel_flow (漏斗转化图: 比例梯形 + 自动步进转化率 + 最大流失标注)
# ============================================================================

def funnel_flow_svg(spec, colors, where="funnel_flow"):
    stages = _items(spec, "stages", 3, 8, where)
    W = _width(spec, min_w=380)
    unit = spec.get("unit", "")
    vals = []
    for i, st in enumerate(stages):
        if not st.get("label"):
            raise TemplateInputError(f"{where}: stages[{i}].label is required")
        v = st.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
            raise TemplateInputError(f"{where}: stages[{i}].value must be a positive number")
        vals.append(float(v))
    if any(b > a for a, b in zip(vals, vals[1:])):
        raise TemplateInputError(f"{where}: funnel stage values must be non-increasing from top to bottom")

    compact = W < 620
    svg = _Svg(W, spec.get("_prefix", "fn"))
    show_rates = bool(spec.get("show_rates", True))

    # Measure right-side annotations so the entire (funnel + connector + notes) composition centers cleanly in W
    conn_gap = 28.0 if not compact else 14.0
    max_r_text = 0.0
    for i, (st, v) in enumerate(zip(stages, vals)):
        if show_rates and i > 0:
            step_rate = v / vals[i - 1] * 100.0
            max_r_text = max(max_r_text, text_width(f"转化 {step_rate:.1f}%", 15, True))
        note_str = str(st.get("note", "")).strip()
        if note_str and not compact:
            max_r_text = max(max_r_text, text_width(note_str, 14))
    notes_w = min(W * (0.34 if not compact else 0.34), max_r_text + 16.0) if max_r_text > 0 else 0.0
    if notes_w > 0:
        funnel_w = min(W * (0.56 if not compact else 0.60), W - notes_w - conn_gap)
        content_w = funnel_w + conn_gap + notes_w
    else:
        funnel_w = min(W * 0.68, W)
        content_w = funnel_w
    ox = max(0.0, (W - content_w) / 2.0)
    fcx = ox + funnel_w / 2.0
    right_x = ox + funnel_w + conn_gap
    right_w = max(100.0, notes_w)

    # Top overall conversion badge centered cleanly over funnel
    overall_pct = vals[-1] / vals[0] * 100.0
    ov_txt = f"{spec.get('overall_label', '端到端总转化')}：{overall_pct:.1f}%"
    svg.text(fcx, 16, ov_txt, 15, colors["dark"], bold=True, anchor="middle", tag="ov")

    top_y = 42.0
    n = len(stages)
    stage_h = 56.0 if n <= 5 else 48.0
    gap_y = 8.0
    v0 = vals[0]
    min_ratio = 0.34 if not compact else 0.42
    widths = [funnel_w * (min_ratio + (1.0 - min_ratio) * (v / v0)) for v in vals]

    def _fmt_v(v, su):
        s = f"{int(v):,}" if float(v).is_integer() else f"{v:,.1f}"
        return f"{s}{su}"

    for i, (st, v) in enumerate(zip(stages, vals)):
        y0 = top_y + i * (stage_h + gap_y)
        y1 = y0 + stage_h
        tw = widths[i]
        bw = widths[i + 1] if i + 1 < n else max(funnel_w * 0.28, tw * 0.84)
        tone = st.get("tone", "neutral")
        if tone in {"focus", "recommend"}:
            fill = colors["accent"]
        elif tone == "risk":
            fill = colors["risk"]
        else:
            # Progressive monochrome slate ramp from dark charcoal to soft gray
            shades = [colors["dark"], "#495661", "#64727E", "#8794A0", "#ABB5BE", "#CBD3DA"]
            fill = shades[min(i, len(shades) - 1)]
        fg = _ink(fill)
        pts = [(fcx - tw / 2, y0), (fcx + tw / 2, y0), (fcx + bw / 2, y1), (fcx - bw / 2, y1)]
        _poly(svg, pts, fill, tag="trp")

        su = st.get("unit", unit)
        val_txt = _fmt_v(v, su)
        lbl_txt = st["label"]
        inside_w = min(tw, bw) - 18
        if text_width(f"{lbl_txt}  {val_txt}", 15, True) <= inside_w:
            svg.text(fcx, (y0 + y1) / 2, f"{lbl_txt}  {val_txt}", 15, fg, bold=True, anchor="middle", tag="st")
        else:
            wrap(lbl_txt, 14, max(72.0, inside_w), 1, f"{where}.stages[{i}].label", bold=True)
            svg.text(fcx, y0 + stage_h * 0.35, lbl_txt, 14, fg, bold=True, anchor="middle", tag="st")
            svg.text(fcx, y0 + stage_h * 0.70, val_txt, 14, fg, anchor="middle", tag="sv")

        # Right-hand conversion rate & optional bottleneck note
        if show_rates and i > 0:
            step_rate = v / vals[i - 1] * 100.0
            ym = (y0 + y1) / 2
            edge_x = fcx + (tw + bw) / 4
            rcol = colors["risk"] if tone == "risk" else (colors["accent"] if tone in {"focus", "recommend"} else colors["dark"])
            svg.line(edge_x + 4, ym, right_x - 6, ym, rcol if tone != "neutral" else colors["line"], sw=1.5, tag="rl")
            svg.circle(right_x - 6, ym, 3, rcol, tag="rd")
            rate_str = f"转化 {step_rate:.1f}%"
            note_str = str(st.get("note", "")).strip()
            if note_str and not compact:
                svg.text(right_x + 2, ym - 9, rate_str, 15, rcol, bold=True, tag="rr")
                n_lines = wrap(note_str, 14, max(100.0, right_w - 4), 1, f"{where}.stages[{i}].note")
                svg.text(right_x + 2, ym + 11, n_lines[0], 14, colors["muted"], tag="rn")
            else:
                svg.text(right_x + 2, ym, rate_str, 15, rcol, bold=True, tag="rr")
        elif i == 0 and st.get("note") and not compact:
            ym = (y0 + y1) / 2
            n_lines = wrap(st["note"], 14, max(100.0, right_w - 4), 1, f"{where}.stages[0].note")
            svg.text(right_x + 2, ym, n_lines[0], 14, colors["muted"], tag="rn")
    return svg.markup(bottom_pad=8)


# ============================================================================
# 13. venn_overlap (2-3 圈交集定位图: 半透明叠合圆 + 独立区与核心交集标注)
# ============================================================================

def venn_overlap_svg(spec, colors, where="venn_overlap"):
    sets = _items(spec, "sets", 2, 3, where)
    inter = spec.get("intersection")
    if not isinstance(inter, dict) or not inter.get("label"):
        raise TemplateInputError(f"{where}: intersection requires label")
    W = _width(spec, min_w=560)
    n = len(sets)
    svg = _Svg(W, spec.get("_prefix", "vn"))

    cx = W / 2
    if n == 2:
        r = min(155.0, W * 0.16)
        dx = r * 0.66
        cy = r + 18.0
        centers = [(cx - dx, cy), (cx + dx, cy)]
        inter_pt = (cx, cy)
        text_pts = [(cx - dx - r * 0.30, cy), (cx + dx + r * 0.30, cy)]
    else:
        r = min(134.0, W * 0.14)
        dx = r * 0.68
        top_y = r + 16.0
        bot_y = top_y + r * 1.02
        centers = [(cx, top_y), (cx - dx, bot_y), (cx + dx, bot_y)]
        inter_pt = (cx, top_y + r * 0.66)
        text_pts = [(cx, top_y - r * 0.30), (cx - dx - r * 0.28, bot_y + r * 0.22), (cx + dx + r * 0.28, bot_y + r * 0.22)]

    # Draw semi-transparent overlapping circles (native DrawingML alpha supported!)
    default_fills = [colors["dark"], "#707E8A", colors["accent"]]
    for i, (st, (x, y)) in enumerate(zip(sets, centers)):
        if not st.get("label"):
            raise TemplateInputError(f"{where}: sets[{i}].label is required")
        tone = st.get("tone", "neutral")
        col = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk"] if tone == "risk" else default_fills[i % len(default_fills)])
        svg.parts.append(
            f'<circle id="{svg._id("vc")}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
            f'fill="{col}" fill-opacity="0.14" stroke="{col}" stroke-width="2.2"/>'
        )
        svg._grow(y + r + 8)

    # Outer labels & optional concise bullets in each circle's non-overlapping lobe
    lobe_w = max(110.0, r * 1.05)
    for i, (st, (tx, ty)) in enumerate(zip(sets, text_pts)):
        tone = st.get("tone", "neutral")
        col = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk"] if tone == "risk" else colors["ink"])
        lbl = wrap(st["label"], 16, lobe_w, 2, f"{where}.sets[{i}].label", bold=True)
        items = [wrap(it, 14, lobe_w, 1, f"{where}.sets[{i}].items[{k}]") for k, it in enumerate((st.get("items") or [])[:2])]
        total_h = len(lbl) * 21 + len(items) * 19
        cur_y = ty - total_h / 2 + 10
        for ln in lbl:
            svg.text(tx, cur_y, ln, 16, col, bold=True, anchor="middle", tag="vl")
            cur_y += 21
        for il in items:
            svg.text(tx, cur_y, il[0], 14, colors["muted"], anchor="middle", tag="vi")
            cur_y += 19

    # Highlighted intersection center pill so overlap conclusion stands out crisply
    ix, iy = inter_pt
    it_tone = inter.get("tone", "focus")
    ibg = colors["accent"] if it_tone in {"focus", "recommend"} else (colors["risk"] if it_tone == "risk" else colors["dark"])
    ifg = _ink(ibg)
    ilbl = wrap(inter["label"], 15, max(150.0, r * 1.24), 2, f"{where}.intersection.label", bold=True)
    idet = wrap(inter["detail"], 14, max(150.0, r * 1.24), 2, f"{where}.intersection.detail") if inter.get("detail") else []
    pw = max(max(text_width(l, 15, True) for l in ilbl), max((text_width(l, 14) for l in idet), default=0.0)) + 26
    ph = len(ilbl) * 20 + len(idet) * 18 + 18
    svg.rect(ix - pw / 2, iy - ph / 2, pw, ph, ibg, rx=8, tag="ib")
    cur_y = iy - (len(ilbl) * 20 + len(idet) * 18) / 2 + 10
    for ln in ilbl:
        svg.text(ix, cur_y, ln, 15, ifg, bold=True, anchor="middle", tag="il")
        cur_y += 20
    for ln in idet:
        svg.text(ix, cur_y, ln, 14, "#D9E2EC" if ifg == colors["white"] else colors["muted"], anchor="middle", tag="id")
        cur_y += 18
    return svg.markup(bottom_pad=12)


# ============================================================================
# 14. as_is_to_be (As-Is 现状基线 -> 干预动作与假设前提 -> To-Be 测算目标对比论证)
# ============================================================================

def as_is_to_be_svg(spec, colors, where="as_is_to_be"):
    as_is = spec.get("as_is")
    to_be = spec.get("to_be")
    assump = spec.get("assumptions")
    if not isinstance(as_is, dict) or not isinstance(as_is.get("points"), list) or not 1 <= len(as_is["points"]) <= 4:
        raise TemplateInputError(f"{where}: as_is requires points (1..4 items)")
    if not isinstance(to_be, dict) or not isinstance(to_be.get("points"), list) or not 1 <= len(to_be["points"]) <= 4:
        raise TemplateInputError(f"{where}: to_be requires points (1..4 items)")
    if not isinstance(assump, dict):
        raise TemplateInputError(f"{where}: assumptions object (actions + premises) is required")
    actions = assump.get("actions") or []
    premises = assump.get("premises") or []
    if not isinstance(actions, list) or not 1 <= len(actions) <= 3:
        raise TemplateInputError(f"{where}: assumptions.actions requires 1..3 items")
    if not isinstance(premises, list) or not 1 <= len(premises) <= 3:
        raise TemplateInputError(f"{where}: assumptions.premises requires 1..3 items")

    W = _width(spec, min_w=720)
    svg = _Svg(W, spec.get("_prefix", "ab"))
    gap_x = 26.0
    col_w = (W - gap_x * 2) * 0.34
    mid_w = W - gap_x * 2 - col_w * 2
    x_left = 0.0
    x_mid = col_w + gap_x
    x_right = x_mid + mid_w + gap_x

    # Pre-wrap side cards
    def _wrap_side(side, prefix):
        hdr = str(side.get("title") or prefix)
        metric = str(side.get("metric", "")).strip()
        mlabel = str(side.get("metric_label", "")).strip()
        delta = str(side.get("delta", "")).strip()
        pts = [wrap(p, 15, col_w - 42, 2, f"{where}.{prefix}.points[{i}]") for i, p in enumerate(side["points"])]
        body_h = 46 + (74 if metric else 14) + sum(len(pl) * 22 + 18 for pl in pts) + 16
        return hdr, metric, mlabel, delta, pts, body_h

    l_hdr, l_met, l_mlbl, _, l_pts, l_h = _wrap_side(as_is, "As-Is · 现状基线")
    r_hdr, r_met, r_mlbl, r_delta, r_pts, r_h = _wrap_side(to_be, "To-Be · 测算目标")

    # Pre-wrap center transformation & explicit assumptions boxes
    act_lines = [wrap(a, 14, mid_w - 34, 2, f"{where}.assumptions.actions[{i}]") for i, a in enumerate(actions)]
    prm_lines = [wrap(p, 14, mid_w - 34, 2, f"{where}.assumptions.premises[{i}]") for i, p in enumerate(premises)]
    act_h = 34 + sum(len(pl) * 20 + 10 for pl in act_lines) + 8
    prm_h = 34 + sum(len(pl) * 20 + 10 for pl in prm_lines) + 8
    mid_h = 44 + act_h + 16 + prm_h + 12

    card_h = max(l_h, r_h, mid_h, 290.0)

    # Left card: As-Is (calm dark slate + subtle risk tint on metric)
    svg.rect(x_left, 0, col_w, card_h, colors["surface"], stroke=colors["rule"], sw=1.2, rx=6, tag="lb")
    svg.rect(x_left, 0, col_w, 44, colors["dark"], rx=6, tag="lh")
    svg.rect(x_left, 36, col_w, 8, colors["dark"], rx=0, tag="lhs")
    wrap(l_hdr, 16, col_w - 24, 1, f"{where}.as_is.title", bold=True)
    svg.text(x_left + 16, 22, l_hdr, 16, colors["white"], bold=True, tag="lht")
    y = 58.0
    if l_met:
        svg.rect(x_left + 12, y, col_w - 24, 62, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="lm")
        svg.text(x_left + 24, y + 24, l_met, 24, colors["ink"], bold=True, tag="lmv")
        if l_mlbl:
            svg.text(x_left + 24, y + 48, l_mlbl, 14, colors["muted"], tag="lml")
        y += 76.0
    for pl in l_pts:
        bh = len(pl) * 22 + 12
        svg.rect(x_left + 12, y, col_w - 24, bh, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="lp")
        svg.rect(x_left + 12, y, 4, bh, colors["risk"], rx=0, tag="lpb")
        ty = y + bh / 2 - (len(pl) - 1) * 11
        for ln in pl:
            svg.text(x_left + 26, ty, ln, 15, colors["dark"], tag="lpt")
            ty += 22
        y += bh + 8

    # Center bridge: directional transformation arrow + actions + dashed premise assumptions box
    ay = 22.0
    _poly(svg, [(x_mid, ay - 14), (x_mid + mid_w - 22, ay - 14), (x_mid + mid_w, ay),
                (x_mid + mid_w - 22, ay + 14), (x_mid, ay + 14)], colors["accent"], tag="arw")
    arw_txt = str(assump.get("bridge_label") or "干预机制与假设前提")
    wrap(arw_txt, 14, mid_w - 30, 1, f"{where}.assumptions.bridge_label", bold=True)
    svg.text(x_mid + (mid_w - 14) / 2, ay, arw_txt, 14, _ink(colors["accent"]), bold=True, anchor="middle", tag="arwt")

    # Connector arrows from left to center and center to right
    my = card_h / 2
    svg.line(x_left + col_w, my, x_mid - 8, my, colors["dark"], sw=2, tag="cl")
    _arrow_tip(svg, x_mid, my, "right", colors["dark"], size=6)
    svg.line(x_mid + mid_w, my, x_right - 8, my, colors["accent"], sw=2, tag="cr")
    _arrow_tip(svg, x_right, my, "right", colors["accent"], size=6)

    # Actions solid box
    cy = 48.0
    svg.rect(x_mid, cy, mid_w, act_h, colors["white"], stroke=colors["dark"], sw=1.4, rx=5, tag="ab")
    svg.text(x_mid + 12, cy + 18, str(assump.get("actions_title") or "关键干预动作"), 14, colors["ink"], bold=True, tag="at")
    ty = cy + 38.0
    for pl in act_lines:
        svg.circle(x_mid + 16, ty, 3, colors["dark"], tag="ad")
        for ln in pl:
            svg.text(x_mid + 26, ty, ln, 14, colors["dark"], tag="al")
            ty += 20
        ty += 8

    # Explicit Premises dashed box (strictly separates assumptions from verified facts)
    cy = cy + act_h + 14.0
    svg.rect(x_mid, cy, mid_w, prm_h, _tint(colors["accent"], 0.93), stroke=colors["accent"], sw=1.4, dash="6 4", rx=5, tag="pb")
    svg.text(x_mid + 12, cy + 18, str(assump.get("premises_title") or "前提假设与边界"), 14, colors["accent"], bold=True, tag="pt")
    ty = cy + 38.0
    for pl in prm_lines:
        svg.circle(x_mid + 16, ty, 3, colors["accent"], tag="pd")
        for ln in pl:
            svg.text(x_mid + 26, ty, ln, 14, colors["dark"], tag="pl")
            ty += 20
        ty += 8

    # Right card: To-Be (accent blue header + explicit "测算" badge)
    svg.rect(x_right, 0, col_w, card_h, colors["white"], stroke=colors["accent"], sw=1.6, rx=6, tag="rb")
    svg.rect(x_right, 0, col_w, 44, colors["accent"], rx=6, tag="rh")
    svg.rect(x_right, 36, col_w, 8, colors["accent"], rx=0, tag="rhs")
    tag_txt = str(to_be.get("tag") or "测算")
    tag_w = text_width(tag_txt, 14, True) + 16
    wrap(r_hdr, 16, col_w - 30 - tag_w, 1, f"{where}.to_be.title", bold=True)
    svg.text(x_right + 16, 22, r_hdr, 16, _ink(colors["accent"]), bold=True, tag="rht")
    svg.rect(x_right + col_w - tag_w - 10, 10, tag_w, 24, colors["white"], rx=4, tag="rtg")
    svg.text(x_right + col_w - tag_w / 2 - 10, 22, tag_txt, 14, colors["accent"], bold=True, anchor="middle", tag="rtgt")
    y = 58.0
    if r_met:
        svg.rect(x_right + 12, y, col_w - 24, 62, _tint(colors["accent"], 0.92), stroke=colors["accent"], sw=1, rx=4, tag="rm")
        svg.text(x_right + 24, y + 24, r_met, 24, colors["accent"], bold=True, tag="rmv")
        if r_delta:
            _badge_pill(svg, x_right + col_w - 24 - text_width(r_delta, 14, True) / 2 - 8, y + 24, r_delta, colors["accent"], _ink(colors["accent"]), size=14)
        if r_mlbl:
            svg.text(x_right + 24, y + 48, r_mlbl, 14, colors["dark"], tag="rml")
        y += 76.0
    for pl in r_pts:
        bh = len(pl) * 22 + 12
        svg.rect(x_right + 12, y, col_w - 24, bh, colors["surface"], stroke=colors["rule"], sw=1, rx=4, tag="rp")
        svg.rect(x_right + 12, y, 4, bh, colors["accent"], rx=0, tag="rpb")
        ty = y + bh / 2 - (len(pl) - 1) * 11
        for ln in pl:
            svg.text(x_right + 26, ty, ln, 15, colors["dark"], tag="rpt")
            ty += 22
        y += bh + 8

    # Optional bottom dialectical rebuttal / guardrail strip (直面反方质疑 + 事实拆驳与兜底)
    reb = spec.get("rebuttal")
    if isinstance(reb, dict) and reb.get("concern") and reb.get("response"):
        ry = card_h + 16.0
        c_txt = _with_prefix("反方质疑：", reb["concern"], ("质疑：", "质疑:"))
        r_txt = _with_prefix("事实拆驳与兜底：", reb["response"], ("拆驳：", "拆驳:", "回应：", "回应:"))
        half_w = W * 0.42
        c_lines = wrap(c_txt, 14, half_w - 28, 2, f"{where}.rebuttal.concern", bold=True)
        r_lines = wrap(r_txt, 14, W - half_w - 34, 2, f"{where}.rebuttal.response")
        rh = max(len(c_lines), len(r_lines)) * 20 + 20
        svg.rect(0, ry, W, rh, colors["surface"], stroke=colors["rule"], sw=1, rx=5, tag="rbg")
        svg.rect(0, ry, 5, rh, colors["dark"], rx=0, tag="rbar")
        svg.line(half_w, ry + 8, half_w, ry + rh - 8, colors["rule"], sw=1, tag="rdiv")
        cy = ry + rh / 2 - (len(c_lines) - 1) * 10
        for ln in c_lines:
            svg.text(18, cy, ln, 14, colors["ink"], bold=True, tag="rc")
            cy += 20
        cy = ry + rh / 2 - (len(r_lines) - 1) * 10
        for ln in r_lines:
            svg.text(half_w + 16, cy, ln, 14, colors["dark"], tag="rr")
            cy += 20
    return svg.markup(bottom_pad=8)


# ============================================================================
# 15. decision_ask (重要性分级决策与资源请示结构: P0 首要拍板主焦点 -> P1 配套授权次卡 -> 底部协调条)
# ============================================================================

def _decision_ask_table_svg(spec, colors, decisions, supports, W, where):
    """Legacy flat table variant (opt-in via variant='table' only)."""
    svg = _Svg(W, spec.get("_prefix", "da"))
    c1_w = W * 0.50
    c2_w = W * 0.27
    c3_w = W - c1_w - c2_w

    hdr_h = 38.0
    svg.rect(0, 0, W, hdr_h, colors["dark"], rx=0, tag="dh")
    svg.text(16, hdr_h / 2, spec.get("decision_header", "需决策事项（选项与推荐）"), 15, colors["white"], bold=True, tag="dh1")
    svg.text(c1_w + 14, hdr_h / 2, "不决影响", 15, colors["white"], bold=True, tag="dh2")
    svg.text(c1_w + c2_w + 14, hdr_h / 2, "决策方与截止时点", 15, colors["white"], bold=True, tag="dh3")

    y = hdr_h
    for i, d in enumerate(decisions):
        t_lines = wrap(d["topic"], 16, c1_w - 36, 2, f"{where}.decisions[{i}].topic", bold=True)
        opt_lines = [wrap(o, 14, c1_w - 42, 2, f"{where}.decisions[{i}].options[{k}]") for k, o in enumerate((d.get("options") or [])[:2])]
        rec_txt = _with_prefix("建议：", d["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
        rec_lines = wrap(rec_txt, 14, c1_w - 38, 2, f"{where}.decisions[{i}].recommendation", bold=True)
        imp_lines = wrap(d["impact"], 14, c2_w - 28, 3, f"{where}.decisions[{i}].impact")
        own_lines = wrap(d["owner"], 15, c3_w - 28, 1, f"{where}.decisions[{i}].owner", bold=True)
        ddl_lines = wrap(d["deadline"], 14, c3_w - 28, 1, f"{where}.decisions[{i}].deadline", bold=True)

        left_h = 16 + len(t_lines) * 22 + sum(len(ol) * 20 + 4 for ol in opt_lines) + len(rec_lines) * 20 + 18
        mid_h = 20 + len(imp_lines) * 22 + 14
        right_h = 68.0
        row_h = max(left_h, mid_h, right_h, 92.0)

        bg = colors["white"] if i % 2 == 0 else "#FAFBFC"
        svg.rect(0, y, W, row_h, bg, stroke=colors["rule"], sw=1, rx=0, tag="dr")
        svg.rect(0, y, 5, row_h, colors["accent"], rx=0, tag="dbar")
        svg.line(c1_w, y, c1_w, y + row_h, colors["rule"], sw=1, tag="dv1")
        svg.line(c1_w + c2_w, y, c1_w + c2_w, y + row_h, colors["rule"], sw=1, tag="dv2")

        ty = y + 20.0
        for ln in t_lines:
            svg.text(18, ty, ln, 16, colors["ink"], bold=True, tag="dt")
            ty += 22
        for ol in opt_lines:
            for ln in ol:
                svg.text(22, ty, ln, 14, colors["muted"], tag="do")
                ty += 20
            ty += 4
        ty += 2
        for ln in rec_lines:
            svg.text(18, ty, ln, 14, colors["accent"], bold=True, tag="drc")
            ty += 20

        iy = y + row_h / 2 - (len(imp_lines) - 1) * 11
        for ln in imp_lines:
            svg.text(c1_w + 14, iy, ln, 14, colors["risk"], tag="di")
            iy += 22

        rx = c1_w + c2_w + 14
        svg.text(rx, y + row_h / 2 - 14, own_lines[0], 15, colors["ink"], bold=True, tag="dow")
        pw = min(c3_w - 28, text_width(ddl_lines[0], 14, True) + 20)
        svg.rect(rx, y + row_h / 2 + 2, pw, 26, _tint(colors["accent"], 0.88), rx=4, tag="ddlb")
        svg.text(rx + pw / 2, y + row_h / 2 + 15, ddl_lines[0], 14, colors["accent"], bold=True, anchor="middle", tag="ddl")
        y += row_h

    if supports:
        y += 18.0
        svg.rect(0, y, W, 34, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="sh")
        svg.text(16, y + 17, spec.get("support_header", "需协调支持 / 升级事项"), 14, colors["dark"], bold=True, tag="sht")
        y += 34.0
        for j, s in enumerate(supports):
            blk = wrap(_with_prefix("阻塞：", s["blocker"], ("卡点：", "卡点:")), 14, c1_w - 28, 2, f"{where}.supports[{j}].blocker")
            ask = wrap(_with_prefix("需协助：", s["ask"], ("协助：", "协助:")), 14, c2_w - 24, 2, f"{where}.supports[{j}].ask", bold=True)
            rh = max(len(blk) * 20, len(ask) * 20, 44.0) + 22
            svg.rect(0, y, W, rh, colors["white"], stroke=colors["rule"], sw=1, rx=0, tag="sr")
            svg.rect(0, y, 5, rh, colors["muted"], rx=0, tag="sbar")
            svg.line(c1_w, y, c1_w, y + rh, colors["rule"], sw=1, tag="sv1")
            svg.line(c1_w + c2_w, y, c1_w + c2_w, y + rh, colors["rule"], sw=1, tag="sv2")
            by = y + rh / 2 - (len(blk) - 1) * 10
            for ln in blk:
                svg.text(18, by, ln, 14, colors["dark"], tag="sb")
                by += 20
            ay = y + rh / 2 - (len(ask) - 1) * 10
            for ln in ask:
                svg.text(c1_w + 14, ay, ln, 14, colors["ink"], bold=True, tag="sa")
                ay += 20
            rx = c1_w + c2_w + 14
            svg.text(rx, y + rh / 2 - 10, str(s["owner"]), 14, colors["dark"], bold=True, tag="so")
            svg.text(rx, y + rh / 2 + 12, str(s["deadline"]), 14, colors["muted"], tag="sd")
            y += rh
    return svg.markup(bottom_pad=8)


def _priority_badge_label(item: dict, idx: int) -> str:
    prio = str(item.get("priority") or ("P0" if idx == 0 else f"P{min(idx, 2)}")).strip().upper()
    cat = str(item.get("category") or ("首要拍板" if idx == 0 else "配套授权")).strip()
    return f"{prio} · {cat}" if cat else prio


def decision_ask_svg(spec, colors, where="decision_ask"):
    decisions = _items(spec, "decisions", 1, 4, where)
    supports = spec.get("supports") or []
    if supports and (not isinstance(supports, list) or len(supports) > 2):
        raise TemplateInputError(f"{where}: supports allows at most 2 items")
    for i, d in enumerate(decisions):
        for req in ("topic", "recommendation", "impact", "owner", "deadline"):
            if not d.get(req):
                raise TemplateInputError(f"{where}: decisions[{i}].{req} is required")
    for j, s in enumerate(supports):
        for req in ("blocker", "ask", "owner", "deadline"):
            if not s.get(req):
                raise TemplateInputError(f"{where}: supports[{j}].{req} is required")

    W = _width(spec, min_w=680)
    variant = str(spec.get("variant") or "tiered").strip().lower()
    if variant not in {"tiered", "table"}:
        raise TemplateInputError(f"{where}: variant must be 'tiered' or 'table' (got {variant!r})")
    if variant == "table":
        return _decision_ask_table_svg(spec, colors, decisions, supports, W, where)

    # Default: Tiered visual hierarchy (P0 Hero Spotlight -> P1 Subordinate Cards -> Quiet Coordination Strip)
    svg = _Svg(W, spec.get("_prefix", "da"))
    secondary = decisions[1:]
    compact = bool(secondary and supports) or (len(secondary) >= 2)
    y = 0.0

    # --- TIER 1: P0 Hero Decision Spotlight (55-65% visual dominance) ---
    hero = decisions[0]
    hero_badge = _priority_badge_label(hero, 0)
    hero_hdr_h = 38.0 if compact else 42.0
    left_w = W * 0.62
    right_w = W - left_w - 34.0  # inner padding + middle gap
    lx0 = 22.0
    rx0 = left_w + 14.0

    h_topic_fs = 17.5 if compact else 18.5
    h_opt_fs = 13.5
    h_rec_fs = 14.5
    h_imp_fs = 14.0

    h_topic = wrap(hero["topic"], h_topic_fs, left_w - 34.0, 2, f"{where}.decisions[0].topic", bold=True)
    h_opts = [wrap(o, h_opt_fs, left_w - 46.0, 2, f"{where}.decisions[0].options[{k}]") for k, o in enumerate((hero.get("options") or [])[:2])]
    h_rec_txt = _with_prefix("建议：", hero["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
    h_rec = wrap(h_rec_txt, h_rec_fs, left_w - 50.0, 2, f"{where}.decisions[0].recommendation", bold=True)
    h_res = wrap(_with_prefix("资源需求：", hero["resource"], ("资源：", "资源:")), 13.5, left_w - 42.0, 1, f"{where}.decisions[0].resource", bold=True) if hero.get("resource") else []
    h_imp = wrap(hero["impact"], h_imp_fs, right_w - 34.0, 4, f"{where}.decisions[0].impact", bold=True)

    rec_box_h = len(h_rec) * 20.0 + 16.0
    opt_block_h = sum(len(ol) * 18.5 + 4.0 for ol in h_opts) + (4.0 if h_opts else 0.0)
    res_block_h = 24.0 if h_res else 0.0
    hero_left_body_h = 14.0 + len(h_topic) * 23.0 + 6.0 + opt_block_h + rec_box_h + res_block_h + 14.0
    hero_right_body_h = 14.0 + 26.0 + len(h_imp) * 21.0 + 22.0
    hero_body_h = max(hero_left_body_h, hero_right_body_h, 132.0 if compact else 156.0)
    hero_h = hero_hdr_h + hero_body_h

    # Hero card shell styled orthogonally by card_style (7 variants + default backward-compat)
    cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
    hdr_own_ink = colors["ink"]
    ddl_bg = colors["dark"]
    if cstyle == "dark_header_body":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["dark"], sw=1.5, rx=7, tag="hcard")
        svg.rect(0, y, W, hero_hdr_h, colors["dark"], rx=7, tag="hhdr")
        svg.rect(0, y + hero_hdr_h - 8, W, 8, colors["dark"], rx=0, tag="hhdrs")
        hdr_own_ink = colors["white"]
        ddl_bg = colors["accent"]
    elif cstyle == "minimal_outline":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=1.0, rx=7, tag="hcard")
        svg.line(14, y + hero_hdr_h, W - 14, y + hero_hdr_h, colors["rule"], sw=1.0, tag="hdiv")
    elif cstyle == "solid_outline_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["dark"], sw=1.6, rx=7, tag="hcard")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["dark"], sw=1.0, tag="hdiv")
    elif cstyle == "bottom_rule_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke="none", sw=0, rx=0, tag="hcard")
        svg.line(0, y + hero_h, W, y + hero_h, colors["dark"], sw=2.4, tag="hbot")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=1.0, tag="hdiv")
    elif cstyle == "top_accent_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=1.0, rx=7, tag="hcard")
        svg.rect(0, y, W, 5.0, colors["accent"], rx=2, tag="htop")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=1.0, tag="hdiv")
    elif cstyle == "left_accent_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=1.0, rx=7, tag="hcard")
        svg.rect(0, y, 6.0, hero_h, colors["accent"], rx=2, tag="hbar")
        svg.line(6, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=1.0, tag="hdiv")
    elif cstyle == "soft_tinted_flat":
        svg.rect(0, y, W, hero_h, colors["surface"], stroke="none", sw=0, rx=7, tag="hcard")
        svg.line(14, y + hero_hdr_h, W - 14, y + hero_hdr_h, colors["rule"], sw=0.9, tag="hdiv")
    else:
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["accent"], sw=1.8, rx=7, tag="hcard")
        svg.rect(0, y, W, hero_hdr_h, _tint(colors["accent"], 0.91), rx=7, tag="hhdr")
        svg.rect(0, y + hero_hdr_h - 8, W, 8, _tint(colors["accent"], 0.91), rx=0, tag="hhdrs")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, _tint(colors["accent"], 0.72), sw=1, tag="hdiv")
        svg.rect(0, y, 7, hero_h, colors["accent"], rx=3, tag="hbar")

    # Hero Header: Left P0 Badge + Right Owner & Deadline Pill
    hb_w = text_width(hero_badge, 13.5, True) + 22.0
    svg.rect(18, y + (hero_hdr_h - 24) / 2, hb_w, 24, colors["accent"], rx=4, tag="hbg")
    svg.text(18 + hb_w / 2, y + hero_hdr_h / 2, hero_badge, 13.5, _ink(colors["accent"]), bold=True, anchor="middle", tag="hbgt")

    h_ddl = str(hero["deadline"]).strip()
    h_own = str(hero["owner"]).strip()
    ddl_w = min(220.0, text_width(h_ddl, 13.0, True) + 22.0)
    ddl_x = W - ddl_w - 16.0
    svg.rect(ddl_x, y + (hero_hdr_h - 24) / 2, ddl_w, 24, ddl_bg, rx=4, tag="hddlb")
    svg.text(ddl_x + ddl_w / 2, y + hero_hdr_h / 2, h_ddl, 13.0, colors["white"], bold=True, anchor="middle", tag="hddl")
    own_label = f"拍板方：{h_own}"
    svg.text(ddl_x - 14.0, y + hero_hdr_h / 2, own_label, 13.5, hdr_own_ink, bold=True, anchor="end", tag="hown")

    # Hero Left Body: Topic -> Options -> Highlighted Recommendation Box -> Optional Resource Tag
    ty = y + hero_hdr_h + 22.0
    for ln in h_topic:
        svg.text(lx0, ty, ln, h_topic_fs, colors["ink"], bold=True, tag="ht")
        ty += 23.0
    if h_opts:
        ty += 2.0
        for ol in h_opts:
            svg.circle(lx0 + 6.0, ty, 2.8, colors["muted"], tag="hod")
            for ln in ol:
                svg.text(lx0 + 16.0, ty, ln, h_opt_fs, colors["muted"], tag="ho")
                ty += 18.5
            ty += 3.0
    ty += 2.0
    rec_y = ty - 9.0
    svg.rect(lx0, rec_y, left_w - 30.0, rec_box_h, _tint(colors["accent"], 0.92), stroke=_tint(colors["accent"], 0.65), sw=1, rx=5, tag="hrecb")
    svg.rect(lx0, rec_y, 4, rec_box_h, colors["accent"], rx=2, tag="hrecr")
    rty = rec_y + rec_box_h / 2 - (len(h_rec) - 1) * 10.0
    for ln in h_rec:
        svg.text(lx0 + 14.0, rty, ln, h_rec_fs, colors["accent"], bold=True, tag="hrec")
        rty += 20.0
    if h_res:
        svg.text(lx0 + 2.0, rec_y + rec_box_h + 15.0, h_res[0], 13.5, colors["dark"], bold=True, tag="hres")

    # Hero Right Body: Soft-Red Consequence Alert Card (makes urgency unmistakable)
    imp_card_y = y + hero_hdr_h + 12.0
    imp_card_h = hero_body_h - 24.0
    svg.rect(rx0, imp_card_y, right_w, imp_card_h, colors["risk_soft"], stroke=colors["risk"], sw=1.2, rx=6, tag="himpb")
    svg.rect(rx0, imp_card_y, 4.5, imp_card_h, colors["risk"], rx=2, tag="himpr")
    svg.icon("alert", rx0 + 20.0, imp_card_y + 20.0, 15.0, colors["risk"])
    svg.text(rx0 + 34.0, imp_card_y + 20.0, "不决后果 / 阻塞影响", 13.0, colors["risk"], bold=True, tag="himph")
    svg.line(rx0 + 14.0, imp_card_y + 34.0, rx0 + right_w - 14.0, imp_card_y + 34.0, _tint(colors["risk"], 0.65), sw=0.8, tag="himpd")
    imp_top = imp_card_y + 36.0 + max(16.0, (imp_card_h - 42.0 - len(h_imp) * 21.0) / 2.0 + 8.0)
    for ln in h_imp:
        svg.text(rx0 + 16.0, imp_top, ln, h_imp_fs, colors["risk"], bold=True, tag="himp")
        imp_top += 21.0

    y += hero_h

    # --- TIER 2: P1/P2 Secondary Subordinate Decisions (calm, smaller, lighter side-by-side cards) ---
    if secondary:
        y += 14.0 if compact else 16.0
        n_sec = len(secondary)
        gap_x = 14.0
        card_w = (W - gap_x * (n_sec - 1)) / n_sec
        sec_fs_t = 14.5 if n_sec >= 3 else 15.0
        sec_fs_b = 13.0 if n_sec >= 3 else 13.5

        measured = []
        max_sec_h = 122.0 if compact else 136.0
        for idx_s, d in enumerate(secondary, 1):
            badge = _priority_badge_label(d, idx_s)
            t_lines = wrap(d["topic"], sec_fs_t, card_w - 28.0, 2, f"{where}.decisions[{idx_s}].topic", bold=True)
            o_lines = [wrap(o, 13.0, card_w - 34.0, 1, f"{where}.decisions[{idx_s}].options[{k}]") for k, o in enumerate((d.get("options") or [])[:2])]
            r_txt = _with_prefix("建议：", d["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
            r_lines = wrap(r_txt, sec_fs_b, card_w - 28.0, 2, f"{where}.decisions[{idx_s}].recommendation", bold=True)
            res_lines = wrap(_with_prefix("资源：", d["resource"], ("资源需求：",)), 13.0, card_w - 28.0, 1, f"{where}.decisions[{idx_s}].resource") if d.get("resource") else []
            i_txt = _with_prefix("不决影响：", d["impact"], ("影响：", "影响:"))
            i_lines = wrap(i_txt, sec_fs_b, card_w - 28.0, 2, f"{where}.decisions[{idx_s}].impact")
            meta_txt = f"{d['owner']} · {d['deadline']}"
            ch = (34.0 + len(t_lines) * 20.0 + sum(len(ol) * 17.0 for ol in o_lines)
                  + len(r_lines) * 18.5 + (18.0 if res_lines else 0.0) + 12.0 + len(i_lines) * 18.0 + 16.0)
            max_sec_h = max(max_sec_h, ch)
            measured.append((badge, meta_txt, t_lines, o_lines, r_lines, res_lines, i_lines))

        for k, (badge, meta_txt, t_lines, o_lines, r_lines, res_lines, i_lines) in enumerate(measured):
            cx0 = k * (card_w + gap_x)
            if cstyle == "dark_header_body":
                svg.rect(cx0, y, card_w, max_sec_h, colors["white"], stroke=colors["dark"], sw=1.3, rx=6, tag="scard")
                svg.rect(cx0, y, card_w, 6.0, colors["dark"], rx=2, tag="stop")
            elif cstyle == "minimal_outline":
                svg.rect(cx0, y, card_w, max_sec_h, colors["white"], stroke=colors["rule"], sw=0.9, rx=6, tag="scard")
            elif cstyle == "solid_outline_white":
                svg.rect(cx0, y, card_w, max_sec_h, colors["white"], stroke=colors["dark"], sw=1.4, rx=6, tag="scard")
            elif cstyle == "bottom_rule_white":
                svg.rect(cx0, y, card_w, max_sec_h, colors["white"], stroke="none", sw=0, rx=0, tag="scard")
                svg.line(cx0, y + max_sec_h, cx0 + card_w, y + max_sec_h, colors["dark"], sw=2.0, tag="sbot")
            elif cstyle == "left_accent_white":
                svg.rect(cx0, y, card_w, max_sec_h, colors["white"], stroke=colors["rule"], sw=1.0, rx=6, tag="scard")
                svg.rect(cx0, y, 4.5, max_sec_h, colors["accent"], rx=2, tag="srail")
            elif cstyle == "soft_tinted_flat":
                svg.rect(cx0, y, card_w, max_sec_h, colors["surface"], stroke="none", sw=0, rx=6, tag="scard")
            else:
                svg.rect(cx0, y, card_w, max_sec_h, colors["surface"], stroke=colors["rule"], sw=1.1, rx=6, tag="scard")
                svg.rect(cx0, y, card_w, 3.5, colors["dark"], rx=2, tag="stop")

            # Subordinate badge (dark slate, NOT loud accent blue, preserving visual hierarchy!)
            bw = text_width(badge, 12.5, True) + 16.0
            svg.rect(cx0 + 14.0, y + 11.0, bw, 20.0, colors["dark"], rx=3, tag="sbg")
            svg.text(cx0 + 14.0 + bw / 2.0, y + 21.0, badge, 12.5, colors["white"], bold=True, anchor="middle", tag="sbgt")
            meta_avail = max(60.0, card_w - bw - 34.0)
            meta_fit = wrap(meta_txt, 12.5, meta_avail, 1, f"{where}.decisions[{k + 1}].meta")[0]
            svg.text(cx0 + card_w - 14.0, y + 21.0, meta_fit, 12.5, colors["muted"], anchor="end", tag="smeta")

            cy = y + 44.0
            for ln in t_lines:
                svg.text(cx0 + 14.0, cy, ln, sec_fs_t, colors["ink"], bold=True, tag="st")
                cy += 20.0
            for ol in o_lines:
                svg.text(cx0 + 16.0, cy, ol[0], 13.0, colors["muted"], tag="so")
                cy += 17.0
            cy += 2.0
            for ln in r_lines:
                svg.text(cx0 + 14.0, cy, ln, sec_fs_b, colors["accent"], bold=True, tag="srec")
                cy += 18.5
            if res_lines:
                svg.text(cx0 + 14.0, cy, res_lines[0], 13.0, colors["dark"], tag="sres")
                cy += 18.0

            # Bottom subtle divider + red impact line anchored toward card base
            imp_h = len(i_lines) * 18.0
            iy_div = max(cy + 2.0, y + max_sec_h - imp_h - 14.0)
            svg.line(cx0 + 14.0, iy_div, cx0 + card_w - 14.0, iy_div, colors["rule"], sw=0.8, tag="sdiv")
            iy = iy_div + 14.0
            for ln in i_lines:
                svg.text(cx0 + 14.0, iy, ln, sec_fs_b, colors["risk"], tag="simp")
                iy += 18.0
        y += max_sec_h

    # --- TIER 3: Quiet Bottom Coordination / Resource Support Strip ---
    if supports:
        y += 12.0 if compact else 14.0
        hdr_w = 136.0
        n_sup = len(supports)
        cell_w = (W - hdr_w - 20.0 - (12.0 if n_sup == 2 else 0.0)) / n_sup
        sup_measured = []
        strip_h = 54.0
        for j, s in enumerate(supports):
            meta = f"{s['owner']} · {s['deadline']}"
            meta_w = min(cell_w * 0.34, text_width(meta, 12.5, True) + 14.0)
            txt_w = max(140.0, cell_w - meta_w - 16.0)
            blk = wrap(_with_prefix("阻塞：", s["blocker"], ("卡点：", "卡点:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].blocker")
            ask = wrap(_with_prefix("需协助：", s["ask"], ("协助：", "协助:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].ask", bold=True)
            meta_fit = wrap(meta, 12.5, meta_w, 1, f"{where}.supports[{j}].meta", bold=True)[0]
            need_h = 14.0 + len(blk) * 17.5 + len(ask) * 17.5 + 16.0
            strip_h = max(strip_h, need_h)
            sup_measured.append((blk, ask, meta_fit))

        svg.rect(0, y, W, strip_h, colors["white"], stroke=colors["rule"], sw=1, rx=5, tag="supbox")
        svg.rect(0, y, hdr_w, strip_h, colors["surface"], stroke=colors["rule"], sw=1, rx=5, tag="suphdr")
        svg.rect(0, y, 4.5, strip_h, colors["muted"], rx=2, tag="supbar")
        sup_title = str(spec.get("support_header") or "配套协调支持")
        sup_t_lines = wrap(sup_title, 13.0, hdr_w - 22.0, 2, f"{where}.support_header", bold=True)
        sty = y + strip_h / 2 - (len(sup_t_lines) - 1) * 9.0
        for ln in sup_t_lines:
            svg.text(hdr_w / 2 + 2.0, sty, ln, 13.0, colors["dark"], bold=True, anchor="middle", tag="supht")
            sty += 18.0

        for j, (blk, ask, meta_fit) in enumerate(sup_measured):
            sx0 = hdr_w + 12.0 + j * (cell_w + 12.0)
            if j > 0:
                svg.line(sx0 - 6.0, y + 8.0, sx0 - 6.0, y + strip_h - 8.0, colors["rule"], sw=1, tag="supsep")
            sy_cur = y + 17.0
            for ln in blk:
                svg.text(sx0 + 4.0, sy_cur, ln, 13.0, colors["muted"], tag="supb")
                sy_cur += 17.5
            for ln in ask:
                svg.text(sx0 + 4.0, sy_cur, ln, 13.0, colors["ink"], bold=True, tag="supa")
                sy_cur += 17.5
            svg.text(sx0 + cell_w - 8.0, y + strip_h / 2, meta_fit, 12.5, colors["muted"], bold=True, anchor="end", tag="supm")
        y += strip_h

    markup, w_out, h_out = svg.markup(bottom_pad=8)
    if cstyle:
        markup = markup.replace("<svg ", f'<svg data-htr-skin-family="card" data-htr-skin="{cstyle}" data-htr-skin-applied="1" ', 1)
    return markup, w_out, h_out


TOPOLOGY_GENERATORS = {
    "process_flow": process_flow_svg,
    "swimlane_flow": swimlane_flow_svg,
    "gantt_roadmap": gantt_roadmap_svg,
    "house_pillars": house_pillars_svg,
    "architecture_frame": architecture_frame_svg,
    "tree_diagram": tree_diagram_svg,
    "decision_tree": decision_tree_svg,
    "cycle_loop": cycle_loop_svg,
    "quadrant_matrix": quadrant_matrix_svg,
    "workstream_roadmap": workstream_roadmap_svg,
    "chevron_flow": chevron_flow_svg,
    "funnel_flow": funnel_flow_svg,
    "venn_overlap": venn_overlap_svg,
    "as_is_to_be": as_is_to_be_svg,
    "decision_ask": decision_ask_svg,
}
