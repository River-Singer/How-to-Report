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
from typing import NamedTuple

from presentation_topology_pava import solve_bounded_weighted_pava
from presentation_ui_diagrams import (
    _Svg,
    _fit_bands,
    _frame_pack,
    _ink,
    _items,
    _tint,
    _width,
    joint_height,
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


def _badge_width(label, size):
    return text_width(label, size, True) + 16


def _badge_pill(svg: _Svg, cx, cy, label, bg, fg, *, size=13, stroke=None, tag="pill"):
    pw = _badge_width(label, size)
    ph = size + 8
    svg.rect(cx - pw / 2, cy - ph / 2, pw, ph, bg, stroke=stroke, sw=1 if stroke else 0, rx=4, tag=tag)
    svg.text(cx, cy + 0.5, label, size, fg, bold=True, anchor="middle", tag=tag + "t")


# ============================================================================
# 1. process_flow (流程图: 支持步骤、判断菱形、主干+分支)
# ============================================================================

def _flow_slot(value, where):
    try:
        slot = int(value)
    except (TypeError, ValueError, OverflowError):
        slot = -1
    if isinstance(value, bool) or slot < 0 or (isinstance(value, float) and value != slot):
        raise TemplateInputError(f"{where}: expected a nonnegative integer")
    return slot


def _flow_columns(main_nodes, branch_nodes, edges, where):
    """Reserve explicit cells before aligning automatic branches with their sources."""
    col_of = {}
    for lane, nodes in enumerate((main_nodes, branch_nodes)):
        occupied = {}
        for n in nodes:
            if "col" not in n:
                continue
            col = _flow_slot(n["col"], f"{where}.nodes[{n['order']}].col")
            if col in occupied:
                raise TemplateInputError(
                    f"{where}: duplicate cell lane={lane}, col={col} for {occupied[col]!r} and {n['id']!r}; "
                    "remove one explicit col to enable automatic placement"
                )
            col_of[n["id"]] = col
            occupied[col] = n["id"]
        for idx, n in enumerate(nodes):
            if n["id"] in col_of:
                continue
            col = idx if lane == 0 else next(
                (col_of[e["from"]] for e in edges if e["to"] == n["id"] and e["from"] in col_of), 0,
            )
            while col in occupied:
                col += 1
            occupied[col] = n["id"]
            col_of[n["id"]] = col
    return col_of


class _FlowLabel(NamedTuple):
    edge: int
    cx: float
    cy: float
    text: str
    bg: str
    fg: str
    fixed: bool = False


def _draw_flow_labels(svg, labels, where):
    """Project colliding labels together without detaching them from their edge anchors."""
    def tenths(value):
        return round(float(f"{value:.1f}") * 10)

    size = 14
    tracks = []
    for label in sorted(labels, key=lambda item: item.cy):
        if not tracks or label.cy - tracks[-1][-1].cy >= size + 8:
            tracks.append([])
        tracks[-1].append(label)

    for track in tracks:
        track.sort(key=lambda item: item.cx)
        # SVG rounds x and width independently to 0.1px. Optimize left edges
        # on that same grid so integer separation survives serialization.
        widths = [tenths(_badge_width(item.text, size)) for item in track]
        targets, lower, upper = [], [], []
        for item, width in zip(track, widths):
            anchor = item.cx * 10
            target = anchor - width / 2
            # Keep a 4px canvas margin and at least 4px of badge either side
            # of its own leader. Small in-gap labels must stay between nodes.
            left = max(40, math.ceil(anchor + 40 - width))
            right = min(math.floor(svg.w * 10) - width - 40, math.floor(anchor - 40))
            if item.fixed:
                left, right = max(left, round(target)), min(right, round(target))
            targets.append(target)
            lower.append(left)
            upper.append(right)
        solution = solve_bounded_weighted_pava(
            targets, [1.0] * len(track), [w + 80 for w in widths[:-1]], lower, upper,
        )
        if solution.optimality_status != "OPTIMAL":
            ids = [item.edge for item in track]
            raise TemplateInputError(
                f"{where}: edge labels {ids} cannot fit their track with 8px gaps and attached anchors; "
                "widen the diagram or shorten the labels"
            )
        for label, position in zip(track, solution.positions):
            left = math.floor(position + 0.5 + 1e-8)
            half = _badge_width(label.text, size) / 2
            cx = label.cx if tenths(label.cx - half) == left else left / 10 + half
            _badge_pill(svg, cx, label.cy, label.text, label.bg, label.fg, size=size)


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
        lane = _flow_slot(n.get("lane", 0), f"{where}.nodes[{i}].lane")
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
    col_of = _flow_columns(main_nodes, branch_nodes, edges, where)

    ncols = max(col_of.values()) + 1
    if ncols * 98 > W:
        raise TemplateInputError(f"{where}: too many columns ({ncols}) for canvas width {W}")
    gap_x = max(32.0, min(68.0, W * (0.036 if ncols >= 7 else 0.055)))
    slot_w = (W - gap_x * max(0, ncols - 1)) / ncols
    if slot_w < 98:
        raise TemplateInputError(f"{where}: too many columns ({ncols}) for canvas width {W}; limit main chain to <=8 steps")

    svg = _Svg(W, spec.get("_prefix", "pf"))
    has_branch = bool(branch_nodes)
    # Detect wide horizontal edge labels so we reserve top headroom and lift pills cleanly above boxes (zero text collision).
    has_wide_horiz_lbl = False
    main_buses = 0
    for e in edges:
        a, b = by_id[e["from"]], by_id[e["to"]]
        lbl = str(e["label"]).strip() if e.get("label") is not None else ""
        if a["lane"] == b["lane"] and col_of[b["id"]] == col_of[a["id"]] + 1:
            if lbl and _badge_width(lbl, 14) + 4.0 > gap_x - 8.0:
                has_wide_horiz_lbl = True
        elif a["lane"] == b["lane"] == 0:
            main_buses += 1
    row_h = 124.0 if (not has_branch and ncols <= 5) else 112.0
    y_main = 64.0 if has_wide_horiz_lbl else (56.0 if not has_branch else 38.0)
    bus_offset = 46.0 if has_wide_horiz_lbl else 14.0
    if main_buses:
        y_main = max(y_main, 15.0 + bus_offset + (main_buses - 1) * 26.0)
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
    back_idx = [0, 0]
    labels = []
    for edge_index, e in enumerate(edges):
        a, b = by_id[e["from"]], by_id[e["to"]]
        ax, ay, aw, ah, acx, acy = boxes[a["id"]]
        bx, by, bw, bh, bcx, bcy = boxes[b["id"]]
        etone = e.get("tone", "neutral")
        ecol = colors["risk"] if etone == "risk" else (colors["accent"] if etone == "focus" else colors["dark"])
        lbl = str(e["label"]).strip() if e.get("label") is not None else ""
        if "\n" in lbl or "\r" in lbl:
            raise TemplateInputError(f"{where}.edges[{edge_index}].label requires a single line")

        if a["lane"] == b["lane"] and col_of[b["id"]] == col_of[a["id"]] + 1:
            x1, x2 = ax + aw, bx
            svg.line(x1, acy, x2 - 9, bcy, ecol, sw=2.2, tag="ed")
            _arrow_tip(svg, x2, bcy, "right", ecol, size=7)
            if lbl:
                mid_x = (x1 + x2) / 2.0
                pill_w = _badge_width(lbl, 14) + 4.0
                if pill_w > (x2 - x1) - 8.0:
                    # Lift wide edge labels cleanly above the adjacent boxes so they NEVER overlap node text.
                    pill_y = min(ay, by) - 24.0
                    svg.line(mid_x, pill_y + 12.0, mid_x, acy - 3.0, ecol, sw=1.3, dash="3 2", tag="ed_tick")
                    labels.append(_FlowLabel(edge_index, mid_x, pill_y, lbl, colors["surface"], ecol))
                else:
                    labels.append(_FlowLabel(edge_index, mid_x, acy - 18, lbl, colors["white"], ecol, fixed=True))
        elif a["lane"] == 0 and b["lane"] == 1:
            sx, sy = acx, ay + ah
            if col_of[a["id"]] == col_of[b["id"]]:
                svg.line(sx, sy, bcx, by - 9, ecol, sw=2.2, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
                if lbl:
                    bg = colors["risk_soft"] if etone == "risk" else colors["surface"]
                    labels.append(_FlowLabel(edge_index, sx, (sy + by) / 2, lbl, bg, ecol))
            else:
                ym = sy + (by - sy) * 0.5
                svg.path(f"M{sx:.1f} {sy:.1f} V{ym:.1f} H{bcx:.1f} V{by - 9:.1f}", ecol, sw=2.2, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
                if lbl:
                    labels.append(_FlowLabel(edge_index, (sx + bcx) / 2, ym, lbl, colors["surface"], ecol))
        elif a["lane"] == 1 and b["lane"] == 0:
            sx, sy = acx, ay
            ym = by + bh + (sy - (by + bh)) * 0.5
            svg.path(f"M{sx:.1f} {sy:.1f} V{ym:.1f} H{bcx:.1f} V{by + bh + 9:.1f}", ecol, sw=2.2, tag="ed")
            _arrow_tip(svg, bcx, by + bh, "up", ecol, size=7)
            if lbl:
                labels.append(_FlowLabel(edge_index, (sx + bcx) / 2, ym, lbl, colors["surface"], ecol))
        else:
            # Loopback or skip-column edge routed above or below
            if a["lane"] == 0:
                y_bus = y_main - bus_offset - back_idx[0] * 26.0
                svg.path(f"M{acx:.1f} {ay:.1f} V{y_bus:.1f} H{bcx:.1f} V{by - 9:.1f}", ecol, sw=2.0, tag="ed")
                _arrow_tip(svg, bcx, by, "down", ecol, size=7)
            else:
                y_bus = (y_branch + row_h) + 22.0 + back_idx[1] * 26.0
                svg.path(f"M{acx:.1f} {ay + ah:.1f} V{y_bus:.1f} H{bcx:.1f} V{by + bh + 9:.1f}", ecol, sw=2.0, tag="ed")
                _arrow_tip(svg, bcx, by + bh, "up", ecol, size=7)
            back_idx[a["lane"]] += 1
            if lbl:
                labels.append(_FlowLabel(edge_index, (acx + bcx) / 2, y_bus, lbl, colors["white"], ecol))
    _draw_flow_labels(svg, labels, where)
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


def _swimlane_node_text(node, node_fs, note_fs, width, height, leading, where):
    """Measure both fields at their rendered sizes. Never omit or abbreviate a bound note."""
    lines = wrap(node["label"], node_fs, width, 2, f"{where}.label", bold=True)
    raw = node.get("note")
    note = wrap(raw, note_fs, width, 2, f"{where}.note") if raw is not None else []
    for field, texts, size, bold in (("label", lines, node_fs, True), ("note", note, note_fs, False)):
        if any(text_width(line, size, bold) > width for line in texts):
            raise TemplateInputError(f"{where}.{field}: text exceeds {width:.1f}px; widen the cell or use fewer columns")
    # Reserve 2px at either end. On dense grids tighten the line spacing, never the type.
    count = len(lines) + len(note)
    size = max(node_fs, note_fs if note else 0)
    if count > 1:
        leading = min(leading, (height - size - 4) / (count - 1))
    if height < size + 4 or leading < size + 1:
        raise TemplateInputError(
            f"{where}.label{'+note' if note else ''}: {count} lines cannot fit in {height:.1f}px; "
            "increase cell height, change orientation or split the grid"
        )
    return lines, note, leading


def _normalize_system_strip(raw, where):
    """Normalize swimlane_flow.system_strip from dict, list[str|dict], or str; raise on invalid non-empty types."""
    if raw is None:
        return None
    if isinstance(raw, str):
        s = raw.strip()
        return {"items": [{"title": s}]} if s else None
    if isinstance(raw, list):
        items = []
        for idx, it in enumerate(raw):
            if isinstance(it, str):
                if it.strip():
                    items.append({"title": it.strip()})
            elif isinstance(it, dict) and str(it.get("title") or "").strip():
                items.append(it)
            else:
                raise TemplateInputError(
                    f"{where}.system_strip[{idx}]: expected non-empty string or object with 'title'"
                )
        return {"items": items} if items else None
    if isinstance(raw, dict):
        raw_items = raw.get("items")
        if not isinstance(raw_items, list) or not raw_items:
            raise TemplateInputError(
                f"{where}.system_strip: dict requires non-empty 'items' list "
                "({title, subtitle, items: [{title, start_stage, end_stage, tone}]})"
            )
        norm_items = []
        for idx, it in enumerate(raw_items):
            if isinstance(it, str) and it.strip():
                norm_items.append({"title": it.strip()})
            elif isinstance(it, dict) and str(it.get("title") or "").strip():
                norm_items.append(it)
            else:
                raise TemplateInputError(
                    f"{where}.system_strip.items[{idx}]: expected non-empty string or object with 'title'"
                )
        return {**raw, "items": norm_items}
    raise TemplateInputError(
        f"{where}.system_strip: expected object {{title, subtitle, items: [...]}} or list[str], got {type(raw).__name__}"
    )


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
        sys_strip = _normalize_system_strip(spec.get("system_strip"), where)
        has_sys = sys_strip is not None
        sys_h = 58.0 if has_sys else 0.0
        lane_h = 58.0 if n_ln >= 7 else (66.0 if n_ln == 6 else (76.0 if n_ln == 5 else (90.0 if n_ln == 4 else 104.0)))
        col_w = (W - header_w) / n_st
        hdr_fs = 13.5 if ultra else (14.0 if dense else 15.0)
        lane_fs = 13.5 if ultra else (14.0 if (dense or has_groups) else 15.5)
        node_fs = 13.0 if ultra else (13.5 if dense else 15.0)
        note_fs = 13.0 if dense else 14.0
        pad_x = 6.0 if ultra else (9.0 if dense else 16.0)
        # Expand horizontal inter-box gutter when labeled forward edges exist and column width allows,
        # preventing badge pills from clipping adjacent node boxes or sharing cramped fan-in trunks.
        raw_edges_pre = spec.get("edges") or []
        if not ultra and raw_edges_pre:
            labeled_edge_pws = [
                _badge_width(str(e["label"]), 12.5 if dense else 13.0)
                for e in raw_edges_pre
                if isinstance(e, dict) and str(e.get("label") or "").strip()
            ]
            if labeled_edge_pws:
                max_epw = max(labeled_edge_pws)
                target_pad_x = min(30.0 if not dense else 20.0, (max_epw + 14.0) / 2.0)
                if col_w - 2.0 * target_pad_x >= (112.0 if dense else 148.0):
                    pad_x = max(pad_x, round(target_pad_x, 1))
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
            icon_space = 20.0 if n_icon else 0.0
            lines, note, step_nl = _swimlane_node_text(
                n, node_fs, note_fs, nw - (12 if dense else 18) - icon_space, nh,
                16 if dense else 19, f"{where}.{nid}",
            )
            if n_icon:
                ic_c = fg if fill in {colors["dark"], colors["accent"], colors["risk"]} else (colors["risk"] if tone == "risk" else colors["accent"])
                svg.icon(n_icon, nx + 14.0, ny + nh / 2, 14.0 if dense else 16.0, ic_c)
            tx = nx + (nw + icon_space) / 2
            ty = ny + nh / 2 - (len(lines) + len(note) - 1) * (step_nl / 2)
            for l in lines:
                svg.text(tx, ty, l, node_fs, fg, bold=True, anchor="middle", tag="nt")
                ty += step_nl
            for l in note:
                svg.text(tx, ty, l, note_fs, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="nn")
                ty += step_nl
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
        # Pre-group cross-lane forward edges sharing the same stage boundary so fan-in/fan-out
        # gutters stagger cleanly without vertical trunks slicing through sibling badge pills.
        cross_fwd_groups = {}
        for j, e in enumerate(sw_edges):
            if e.get("from") not in boxes or e.get("to") not in boxes:
                raise TemplateInputError(f"{where}: edges[{j}] references unknown node")
            _, _, _, _, al, as_ = boxes[e["from"]]
            _, _, _, _, bl, bs_ = boxes[e["to"]]
            if bs_ > as_ and al != bl:
                cross_fwd_groups.setdefault((as_, bs_), []).append(j)
        cross_fwd_meta = {}
        for _, idxs in cross_fwd_groups.items():
            # Closer lanes (smaller |al - bl|) take inner gutter (closer to source) and turn earlier,
            # while farther lanes take outer gutter (closer to target) so orthogonal lines never cross.
            ordered = sorted(
                idxs,
                key=lambda idx: (
                    abs(boxes[sw_edges[idx]["from"]][4] - boxes[sw_edges[idx]["to"]][4]),
                    boxes[sw_edges[idx]["from"]][4],
                    idx,
                ),
            )
            n_g = len(ordered)
            for rank, idx in enumerate(ordered):
                cross_fwd_meta[idx] = (rank, n_g)

        pending_pills = []
        for j, e in enumerate(sw_edges):
            ax, ay, aw, ah, al, as_ = boxes[e["from"]]
            bx, by, bw, bh, bl, bs_ = boxes[e["to"]]
            ecol = colors["risk"] if e.get("tone") == "risk" else (colors["accent"] if e.get("tone") == "focus" else colors["dark"])
            acy, bcy = ay + ah / 2, by + bh / 2
            acx, bcx = ax + aw / 2, bx + bw / 2
            ah_sz = 6 if dense else 7
            lbl_text = str(e.get("label") or "").strip()
            pill_fs = 12.5 if dense else 13.0
            pill_pw = _badge_width(lbl_text, pill_fs) if lbl_text else 0.0
            pill_ph = pill_fs + 8.0
            if al == bl and bs_ > as_:
                svg.line(ax + aw, acy, bx - ah_sz, bcy, ecol, sw=1.8 if dense else 2.0, tag="ed")
                _arrow_tip(svg, bx, bcy, "right", ecol, size=ah_sz)
                gap_x = bx - (ax + aw)
                lx = (ax + aw + bx) / 2
                if lbl_text and pill_pw + 4.0 <= gap_x:
                    ly = acy - 14.0
                elif lbl_text:
                    # Tight gap: lift pill cleanly above the adjacent node boxes so it never clips borders
                    above_y = min(ay, by) - pill_ph / 2.0 - 2.0
                    if above_y - pill_ph / 2.0 >= stage_h + 1.0:
                        ly = above_y
                    else:
                        pill_fs = 11.5
                        ly = acy - 13.0
                else:
                    ly = acy - 13.0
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
                rank, n_g = cross_fwd_meta.get(j, (0, 1))
                gap_x = bx - (ax + aw)
                if n_g == 1:
                    xm = ax + aw + gap_x * 0.5
                    entry_y = bcy
                    lx, ly = xm, (acy + bcy) / 2
                else:
                    # Stagger vertical gutters across [ax+aw+10 .. bx-ah_sz-5] so trunks never overlap
                    g_left = ax + aw + min(12.0, gap_x * 0.22)
                    g_right = bx - ah_sz - min(5.0, gap_x * 0.12)
                    if g_right <= g_left + 4.0:
                        xm = ax + aw + gap_x * ((rank + 1) / (n_g + 1))
                    else:
                        xm = g_left + (g_right - g_left) * (rank / max(1, n_g - 1))
                    # Fan-in entry port vertical offset on target box left edge
                    same_dir = -1.0 if al < bl else 1.0
                    port_step = min(14.0, (bh * 0.48) / max(1, n_g))
                    entry_y = bcy + same_dir * ((rank - (n_g - 1) / 2.0) * port_step)
                    # Place each fan-in pill cleanly on its own unobstructed lane-exit zone:
                    # inner edge (rank 0) sits near (acy -> entry_y) left of outer trunk;
                    # outer edge (rank > 0) sits above/below intermediate lanes near its own source lane.
                    step_dir = 1.0 if entry_y > acy else -1.0
                    if rank == 0:
                        lx = max(ax + aw + pill_pw / 2.0 + 2.0, min(xm, bx - pill_pw / 2.0 - 2.0))
                        # If next outer trunk xm_next is close, bias lx left of it when room exists
                        next_xm = g_left + (g_right - g_left) * (1.0 / max(1, n_g - 1)) if g_right > g_left + 4.0 else bx
                        if lx + pill_pw / 2.0 > next_xm - 3.0 and (next_xm - 3.0 - pill_pw) >= ax + aw + 2.0:
                            lx = next_xm - 3.0 - pill_pw / 2.0
                        ly = acy + step_dir * min(abs(entry_y - acy) * 0.5, lane_h * 0.46)
                    else:
                        # Place on the source-lane gap strictly BEFORE entering intermediate lanes
                        lx = max(ax + aw + pill_pw / 2.0 + 2.0, min(xm, bx - pill_pw / 2.0 - 2.0))
                        ly = acy + step_dir * min(lane_h * 0.46, abs(entry_y - acy) * 0.25)
                svg.path(f"M{ax + aw:.1f} {acy:.1f} H{xm:.1f} V{entry_y:.1f} H{bx - ah_sz:.1f}", ecol, sw=1.8 if dense else 2.0, tag="ed")
                _arrow_tip(svg, bx, entry_y, "right", ecol, size=ah_sz)
            else:
                if bl > al:
                    svg.path(f"M{acx:.1f} {ay + ah:.1f} V{by - 8:.1f} H{bcx:.1f} V{by - ah_sz:.1f}", ecol, sw=1.8, tag="ed")
                    _arrow_tip(svg, bcx, by, "down", ecol, size=ah_sz)
                    lx, ly = (acx + bcx) / 2, by - 13
                else:
                    svg.path(f"M{acx:.1f} {ay:.1f} V{by + bh + 8:.1f} H{bcx:.1f} V{by + bh + ah_sz:.1f}", ecol, sw=1.8, tag="ed")
                    _arrow_tip(svg, bcx, by + bh, "up", ecol, size=ah_sz)
                    lx, ly = (acx + bcx) / 2, by + bh + 13
            if lbl_text:
                pending_pills.append((lx, ly, lbl_text, ecol, pill_fs))

        # Draw edge pills in a clean top layer after all connectors so no sibling edge crosses above a pill
        for lx, ly, lbl_text, ecol, pill_fs in pending_pills:
            _badge_pill(svg, lx, ly, lbl_text, colors["white"], ecol, size=pill_fs, stroke=ecol)

        # Optional decoupled bottom System / Tool Carrier Strip (strictly separated outside actor rows)
        if has_sys:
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
        lines, note, step_nl = _swimlane_node_text(
            n, node_fs, note_fs, nw - 16, nh, 17, f"{where}.{nid}",
        )
        ty = ny + nh / 2 - (len(lines) + len(note) - 1) * step_nl / 2
        for l in lines:
            svg.text(nx + nw / 2, ty, l, node_fs, fg, bold=True, anchor="middle", tag="nt")
            ty += step_nl
        for l in note:
            svg.text(nx + nw / 2, ty, l, note_fs, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="nn")
            ty += step_nl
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


class _GanttMark(NamedTuple):
    index: int
    mx: float
    label: str
    color: str
    lx: float
    anchor: str
    # Discrete bounds in tenths of a pixel, matching SVG serialization.
    x: int
    half: int
    lo: int
    hi: int


def _milestone_tracks(marks):
    """Minimum number of ordered tracks with fixed diamonds and movable labels.

    On each track the leftmost feasible placement dominates later placements for
    all remaining dates. Its next available label edge and diamond centre suffice
    to test feasibility. The final visual positions are solved separately.
    """
    diameter, gap = 160, 40
    # Lower bounds from the peak diamond overlap and the maximum number of
    # labels that fit one track. ends[i][k] is the earliest free left edge
    # after selecting k of the first i dates. Taking the next date can only
    # extend prefixes whose last diamond already clears this one.
    first, lower = 0, 1
    ends = [[0]]
    for i, mark in enumerate(marks):
        while marks[first].x + diameter <= mark.x:
            first += 1
        best = ends[i].copy()
        for count, edge in enumerate(ends[first], 1):
            cx = max(mark.lo, edge + mark.half)
            if cx > mark.hi:
                break
            finish = cx + mark.half + gap
            if count == len(best):
                best.append(finish)
            else:
                best[count] = min(best[count], finish)
        ends.append(best)
        lower = max(lower, i - first + 1, math.ceil((i + 1) / (len(best) - 1)))

    for limit in range(lower, len(marks) + 1):
        pending = [((), ())]
        seen = set()
        while pending:
            fronts, assignment = pending.pop()
            i = len(assignment)
            if i == len(marks):
                tracks = [[] for _ in fronts]
                for mark, row in zip(marks, assignment):
                    tracks[row].append(mark)
                return tracks
            # Row permutations have identical remaining feasibility.
            state = i, tuple(sorted(fronts))
            if state in seen:
                continue
            seen.add(state)
            mark = marks[i]
            candidates = fronts + ((0, 0),) if len(fronts) < limit else fronts
            for row in reversed(range(len(candidates))):
                next_x, edge = candidates[row]
                cx = max(mark.lo, edge + mark.half)
                if mark.x < next_x or cx > mark.hi:
                    continue
                frontier = (mark.x + diameter, cx + mark.half + gap)
                updated = fronts[:row] + (frontier,) + fronts[row + 1:]
                pending.append((updated, assignment + (row,)))
    raise TemplateInputError("milestones: no feasible track assignment")


def _plan_gantt_marks(milestones, d0, d1, x_of, plot_x, plot_w, colors, where):
    if not milestones:
        return [], 0
    if not isinstance(milestones, list):
        raise TemplateInputError(f"{where}.milestones: expected a list")
    marks = []
    for i, item in enumerate(milestones):
        path = f"{where}.milestones[{i}]"
        if not isinstance(item, dict):
            raise TemplateInputError(f"{path}: expected a milestone")
        day = _parse_iso(item.get("date"), f"{path}.date")
        if not d0 <= day <= d1:
            raise TemplateInputError(f"{path}.date outside [{d0}..{d1}]")
        # Dates denote whole calendar days. Only the label can move horizontally.
        mx = x_of(day, False) + (x_of(day, True) - x_of(day, False)) / 2
        color = colors["risk"] if item.get("tone") == "risk" else colors["accent"]
        label = str(item.get("label", f"{day.month}/{day.day}"))
        tw = text_width(label, 14, True)
        half = math.ceil(tw * 5)
        x = round(float(f"{mx:.1f}") * 10)
        # Each label must cover its date or lie within the diamond's inner 4px.
        lo = max(math.ceil((plot_x + 2) * 10) + half, x - half - 40)
        hi = min(math.floor((plot_x + plot_w - 2) * 10) - half, x + half + 40)
        if lo > hi or "\n" in label or "\r" in label or not label.strip():
            raise TemplateInputError(f"{path}.label: expected one nonempty line fitting {plot_w - 4:.1f}px")
        anchor, lx = "middle", mx
        if mx - tw / 2 < plot_x + 2:
            anchor, lx = "start", plot_x + 4
        elif mx + tw / 2 > plot_x + plot_w - 2:
            anchor, lx = "end", plot_x + plot_w - 4
        marks.append(_GanttMark(i, mx, label, color, lx, anchor, x, half, lo, hi))

    ordered = sorted(marks, key=lambda mark: (mark.mx, mark.label, mark.color))
    # Retain the original SVG, including order and edge alignment, if already clear.
    previous_x, right = -160, plot_x
    for mark in ordered:
        width = text_width(mark.label, 14, True)
        left = float(f"{mark.lx:.1f}") - {"start": 0, "middle": 0.5, "end": 1}[mark.anchor] * width
        if mark.x - previous_x < 160 or left < right or left + width > plot_x + plot_w:
            break
        previous_x, right = mark.x, left + width
    else:
        return [(mark, 0) for mark in marks], 1

    tracks = _milestone_tracks(ordered)
    placed = {}
    for row, track in enumerate(tracks):
        solution = solve_bounded_weighted_pava(
            [m.x for m in track], [1.0] * len(track),
            [a.half + b.half + 40 for a, b in zip(track, track[1:])],
            [m.lo for m in track], [m.hi for m in track],
        )
        if solution.optimality_status != "OPTIMAL":
            raise TemplateInputError(f"{where}.milestones: no certified label projection on track {row + 1}")
        for mark, cx in zip(track, solution.positions):
            lx = math.floor(cx + 0.5 + 1e-8) / 10
            placed[mark.index] = mark._replace(lx=lx, anchor="middle"), row
    return [placed[i] for i in range(len(marks))], len(tracks)


def _inline_gantt_marks(marks, plot_x, plot_w):
    """Use one text line per track without moving or reordering any dates.

    Visit right to left. Putting the text to the right leaves the largest
    possible free prefix for earlier dates. Thus a left placement is only
    necessary when the right placement would hit a neighbour or the edge.
    """
    measure = _shape_measure()
    edges = {}
    choices = {}
    for mark, track in sorted(marks, key=lambda item: item[0].mx, reverse=True):
        mx = mark.mx
        width = measure(mark.label, 14, True)
        limit = edges.get(track, plot_x + plot_w - 2)
        # Keep 6px between each 8px-radius diamond and its own label.
        for anchor, lx, left, right in (
            ("start", mx + 14, mx - 8, mx + 14 + width),
            ("end", mx - 14, mx - 14 - width, mx + 8),
        ):
            if left >= plot_x + 2 and right <= limit:
                choices[mark.index] = mark._replace(lx=lx, anchor=anchor)
                edges[track] = left - 4
                break
        else:
            return None
    return [(choices[m.index], row) for m, row in marks]


def _gantt_dependency(fx, fy, tx, ty, pitch, left, right, obstacles, where):
    """Find a clear vertical channel between rows, including backtracking edges.

    Cross a bar's horizontal span only in the gutter between two rows. The
    final leg always enters the next task from the left, even for overlapping
    dates. Label and bar footprints are in the same calendar coordinates.
    """
    if fy == ty or fx + 8 > right or tx - 10 < left:
        raise TemplateInputError(f"{where}: no free exit or entry for this dependency")
    direction = 1 if fy < ty else -1
    start, end = fy + direction * pitch / 2, ty - direction * pitch / 2
    lo, hi = sorted((start, end))
    blocked = [(x0 - 2, x1 + 2) for x0, x1, y0, y1 in obstacles if y0 - 2 < hi and y1 + 2 > lo]
    exit_x, entry_x = fx + 8, tx - 10
    # Start with the two short legs. Besides these, a free interval must
    # have a boundary at the plot edge or the edge of a blocked interval.
    candidates = {exit_x, entry_x, left, right, *(x for pair in blocked for x in pair)}
    for x in sorted(candidates, key=lambda x: (abs(x - exit_x) + abs(x - entry_x), abs(x - exit_x), x)):
        if not left <= x <= right or any(a < x < b for a, b in blocked):
            continue
        path = f"M{fx:.1f} {fy:.1f} H{exit_x:.1f}"
        if exit_x != x:
            path += f" V{start:.1f} H{x:.1f}"
        if x != entry_x:
            path += f" V{end:.1f} H{entry_x:.1f}"
        return path + f" V{ty:.1f} H{tx - 6:.1f}"
    raise TemplateInputError(f"{where}: no vertical channel clear of bars and labels")


def _gantt_progress(raw, field):
    """Keep the reported precision separate from the floating-point bar geometry."""
    from decimal import Decimal, InvalidOperation

    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise TemplateInputError(f"{field} must be 0..100") from exc
    if not value.is_finite() or not 0 <= value <= 100:
        raise TemplateInputError(f"{field} must be 0..100")
    displayed = str(int(value)) if value == int(value) else str(value)
    return float(value), displayed + "%"


def _gantt_diamond(svg, mx, cy, radius, right, color, tag, field):
    """Keep the date at the diamond centre even for the very last calendar day."""
    half = min(radius, right - mx)
    if half < .1:
        raise TemplateInputError(f"{field}: milestone is narrower than the calendar resolution")
    _poly(svg, [(mx, cy - radius), (mx + half, cy), (mx, cy + radius), (mx - half, cy)], color, tag=tag)
    return half


def _gantt_annotations(left, split, right, plot_start, plot_end, incoming, outgoing,
                       delay, percent, fill, colors, measure, field):
    """Pack two independent labels without crossing a fill boundary or an arrow.

    The two outer intervals reserve the dependency entry and exit. Inside the
    bar each interval has one background. On a delayed task the split encodes
    the calendar baseline, never the percentage. Try at most 4 × 4 assignments.
    """
    first_fill = colors["dark"] if delay else fill
    track_ink = colors["dark"] if _ink(colors["dark"]) == "#FFFFFF" else "#000000"
    # (left edge, right edge, place from the right, ink for in-bar labels)
    slots = {
        "after": (right + (14 if outgoing else 6), plot_end, False, None),
        "before": (plot_start + 2, left - (16 if incoming else 6), True, None),
        "first": (left + 6, split - 6, True, _ink(first_fill)),
        "last": (split + 6, right - 6, not delay, _ink(colors["risk"]) if delay else track_ink),
    }
    # Preserve a clear, existing single-label placement. Keep progress away
    # from the red extension whenever a neutral background is available.
    delay_order = ("after", "before", "last", "first") if delay else (None,)
    if not percent:
        percent_order = (None,)
    elif delay:
        percent_order = ("first", "after", "before", "last")
    elif outgoing:
        percent_order = ("last", "first", "after", "before")
    else:
        percent_order = ("after", "last", "first", "before")
    delay_w = measure(delay, 14, True) if delay else 0
    percent_w = measure(percent, 14) if percent else 0
    for sd in delay_order:
        for sp in percent_order:
            placed = []
            for slot, label, width, tag, ink in ((sd, delay, delay_w, "slipt", colors["risk"]),
                                                 (sp, percent, percent_w, "ptx", colors["muted"])):
                if slot is None:
                    continue
                lo, hi, from_right, inside = slots[slot]
                if slot == "after" and tag == "ptx":
                    hi -= 2
                # If both labels need the same interval, keep the delay near
                # its red boundary and separate the two independent values.
                if placed and sd == sp:
                    if from_right:
                        hi -= delay_w + 12
                    else:
                        lo += delay_w + 12
                if hi - lo < width:
                    break
                x = hi - width if from_right else lo
                placed.append((tag, label, x, width, inside or ink, from_right))
            else:
                return placed
    fields = [f"{field}.{key}" for key, value in (("baseline_end", delay), ("progress", percent)) if value]
    raise TemplateInputError(f"{' and '.join(fields)}: no room for complete labels clear of bars and dependencies")


def gantt_roadmap_svg(spec, colors, where="gantt_roadmap"):
    target = joint_height(spec, where)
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
    dependencies = spec.get("dependencies") or []
    if not isinstance(dependencies, list) or any(not isinstance(d, dict) for d in dependencies):
        raise TemplateInputError(f"{where}.dependencies: expected a list of task links")
    dep_sources = {str(d.get("from", "")) for d in dependencies}
    dep_targets = {str(d.get("to", "")) for d in dependencies}
    measure = _shape_measure()

    # Count every divider and every independently packed milestone track
    # before sizing the header. Date columns and label fonts stay fixed.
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
    marks, track_count = _plan_gantt_marks(spec.get("milestones"), d0, d1, x_of, plot_x, plot_w, colors, where)
    track_h = 46.0
    inline = False
    if target:
        line_h = math.ceil(1.4 * 14)
        # Room for header rules, the task text and its dependency gutter,
        # and a diamond (16px) plus its own label on each milestone track.
        bands = [(1, top_h, line_h + 3), (1, sub_h, line_h + 2),
                 (len(rows) - len(tasks), grp_h, line_h + 2),
                 (len(tasks), row_h, line_h + 5), (track_count, track_h, 16 + line_h + 8)]
        room = target - top_pad - 8
        if marks and sum(n * floor for n, _, floor in bands) > room:
            compact = _inline_gantt_marks(marks, plot_x, plot_w)
            if compact:
                marks = compact
                inline = True
                bands[-1] = (track_count, line_h + 12, line_h + 6)
        top_h, sub_h, grp_h, row_h, track_h = _fit_bands(bands, room, where)
    wrap(spec.get("task_header", "任务 / 阶段"), 15, name_w - 22, 1, f"{where}.task_header", bold=True)
    if has_owner:
        wrap(spec.get("owner_header", "责任方"), 15, owner_w - 14, 1, f"{where}.owner_header", bold=True)
    if marks:
        wrap(spec.get("milestone_header", "关键里程碑"), 14, name_w - 22, 1, f"{where}.milestone_header", bold=True)
    hdr_h = top_pad + top_h + sub_h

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

    y = hdr_h
    body_top = y

    # Compute total body height first to draw vertical gridlines behind bars
    body_h = sum(grp_h if r[0] == "group" else row_h for r in rows)
    ms_h = track_h * track_count
    status_obstacles = []
    bar_obstacles = []

    for a, b, _ in sub_ticks:
        xa = x_of(a, False)
        svg.line(xa, body_top, xa, body_top + body_h + ms_h, "#ECEEEF", sw=1, tag="vg")

    task_bars = {}
    for row in rows:
        if row[0] == "group":
            wrap(row[1], 14, name_w - 22, 1, f"{where}.tasks.group", bold=True)
            svg.rect(0, y, W, grp_h, "#EAECEF", rx=0, tag="grp")
            svg.text(14, y + grp_h / 2, row[1], 14, colors["ink"], bold=True, tag="grpt")
            y += grp_h
            continue
        _, idx, t = row
        tid = str(t.get("id", f"t{idx + 1}"))
        if not tid.strip() or tid in task_bars:
            raise TemplateInputError(f"{where}: tasks[{idx}].id must be unique")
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
            annotations = [key for key in ("progress", "baseline_end") if t.get(key) is not None]
            if annotations:
                raise TemplateInputError(f"{where}: tasks[{idx}].{', '.join(annotations)} require a task interval; "
                                         "a milestone displays a date and optional note")
            md = _parse_iso(t.get("date") or t.get("start"), f"{where}.tasks[{idx}].date")
            if not (d0 <= md <= d1):
                raise TemplateInputError(f"{where}: tasks[{idx}] milestone date outside [{d0}, {d1}]")
            mx = x_of(md, False) + (x_of(md, True) - x_of(md, False)) / 2
            mcol = colors["risk"] if t.get("tone") == "risk" else colors["accent"]
            r = 8.5
            half = _gantt_diamond(svg, mx, cy, r, plot_x + plot_w, mcol, "ms", f"{where}.tasks[{idx}]")
            note = str(t["note"]).strip() if t.get("note") is not None else ""
            mlbl = f"{md.month}/{md.day}" + (f" {note}" if note else "")
            width = measure(mlbl, 14, True)
            mx_label = mx + (23 if tid in dep_sources else 13)
            if "\n" in mlbl or "\r" in mlbl:
                raise TemplateInputError(f"{where}: tasks[{idx}].note requires a single line")
            if mx_label + width <= plot_x + plot_w - 2:
                svg.text(mx_label, cy, mlbl, 14, mcol, bold=True, tag="msl")
                ml = mx_label
            else:
                mx_label = mx - (23 if tid in dep_targets else 13)
                ml = mx_label - width
                if ml < plot_x + 2:
                    raise TemplateInputError(f"{where}: tasks[{idx}].note cannot fit on either side of its milestone")
                svg.text(mx_label, cy, mlbl, 14, mcol, bold=True, anchor="end", tag="msl")
            status_obstacles.extend([(mx - half, mx + half, cy - r, cy + r),
                                     (ml, ml + width, cy - 9.8, cy + 9.8)])
            task_bars[tid] = (mx - half, cy, mx + half, cy)
        else:
            ts = _parse_iso(t.get("start"), f"{where}.tasks[{idx}].start")
            te = _parse_iso(t.get("end"), f"{where}.tasks[{idx}].end")
            if not (d0 <= ts <= te <= d1):
                raise TemplateInputError(f"{where}: tasks[{idx}] dates [{ts}..{te}] must lie inside [{d0}..{d1}]")
            bx0, bx1 = x_of(ts, False), x_of(te, True)
            bw = bx1 - bx0
            if bw < .1:
                raise TemplateInputError(f"{where}: tasks[{idx}] is narrower than the calendar resolution")
            bh = row_h * 0.56
            if target or t.get("progress") is not None:
                bh = max(18.0, bh)
            by = cy - bh / 2
            tone = t.get("tone", "neutral")
            base_fill = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])

            field = f"{where}: tasks[{idx}]"
            bd = _parse_iso(t["baseline_end"], field + ".baseline_end") if t.get("baseline_end") is not None else te
            delay = f"+{(te - bd).days}天" if bd < te else None
            progress, percent = _gantt_progress(t["progress"], field + ".progress") if t.get("progress") is not None else (0, None)
            if delay:
                split = max(bx0, x_of(bd, True))
                if split > bx0:
                    svg.rect(bx0, by, split - bx0, bh, colors["dark"], rx=3, tag="bar")
                svg.rect(split, by, bx1 - split, bh, colors["risk"], rx=3, tag="slip")
            elif percent:
                filled = bw * progress / 100
                split = bx0 + filled
                svg.rect(bx0, by, bw, bh, "#D9DDE0", rx=3, tag="btrk")
                if round(filled, 1) > 0:
                    svg.rect(bx0, by, filled, bh, base_fill, rx=3, tag="bprg")
            else:
                split = bx1
                svg.rect(bx0, by, bw, bh, base_fill, rx=3, tag="bar")
            if delay or percent:
                placements = _gantt_annotations(
                    bx0, split, bx1, plot_x, plot_x + plot_w, tid in dep_targets, tid in dep_sources,
                    delay, percent, base_fill, colors, measure, field)
                for tag, label, x, width, ink, from_right in placements:
                    svg.text(x + width if from_right else x, cy, label, 14, ink, bold=tag == "slipt",
                             anchor="end" if from_right else "start", tag=tag)
                    status_obstacles.append((x, x + width, cy - 9.8, cy + 9.8))
            bar_obstacles.append((bx0, bx1, by, by + bh))
            task_bars[tid] = (bx0, cy, bx1, cy)

        svg.line(0, y + row_h, W, y + row_h, "#ECEEEF", sw=1, tag="hd")
        y += row_h

    # Dedicated milestone band at bottom if provided
    if marks:
        svg.rect(0, y, W, ms_h, "#F7F8F9", rx=0, tag="msband")
        svg.text(14, y + ms_h / 2, spec.get("milestone_header", "关键里程碑"), 14, colors["ink"], bold=True, tag="msh")
        for mark, track in marks:
            mx = mark.mx
            mcy = y + track * track_h + track_h * 0.42
            ty = y + track * track_h + track_h * 0.80
            if inline:
                mcy = ty = y + (track + .5) * track_h
            elif target:
                # Center a diamond, a 3px gap and one 14px label on each track.
                mcy = y + track * track_h + (track_h - 16 - 3 - 1.4 * 14) / 2 + 8
                ty = mcy + 8 + 3 + 0.7 * 14
            half = _gantt_diamond(svg, mx, mcy, 8, plot_x + plot_w, mark.color, "msd",
                                  f"{where}.milestones[{mark.index}]")
            svg.text(mark.lx, ty, mark.label, 14, mark.color, bold=True, anchor=mark.anchor, tag="mst")
            tw = measure(mark.label, 14, True)
            left = mark.lx - {"start": 0, "middle": 0.5, "end": 1}[mark.anchor] * tw
            status_obstacles.extend([(mx - half, mx + half, mcy - 8, mcy + 8),
                                     (left, left + tw, ty - 9.8, ty + 9.8)])
        y += ms_h

    # Dependencies (finish-to-start arrows)
    for d_i, dep in enumerate(dependencies):
        f_id, t_id = str(dep.get("from", "")), str(dep.get("to", ""))
        if f_id not in task_bars or t_id not in task_bars:
            raise TemplateInputError(f"{where}: dependencies[{d_i}] references unknown task ID")
        _, fy, fx1, _ = task_bars[f_id]
        tx0, ty, _, _ = task_bars[t_id]
        path = _gantt_dependency(fx1, fy, tx0, ty, row_h, plot_x + 2, plot_x + plot_w - 2,
                                 bar_obstacles + status_obstacles, f"{where}.dependencies[{d_i}]")
        svg.path(path, colors["soft"], sw=1.5, tag="dep")
        _arrow_tip(svg, tx0, ty, "right", colors["soft"], size=5.5)

    # Status / Today vertical dashed line: pill above header + top tick + body-only dashed line (never slices header text)
    if spec.get("status_date"):
        sd = _parse_iso(spec["status_date"], f"{where}.status_date")
        if not (d0 <= sd <= d1):
            raise TemplateInputError(f"{where}: status_date must lie inside [{d0}..{d1}]")
        sx = x_of(sd, False)
        scol = colors["risk"]
        svg.line(sx, 24.0, sx, top_pad, scol, sw=1.8, tag="today_tick")
        # A short first row can put a label under the triangle, even when
        # every dashed segment clears it. Use the 6px tick above the calendar
        # in that case, preserving the date and the same marker size.
        at_tick = any(left - 6.5 <= sx <= right + 6.5 and top < body_top + 8
                      for left, right, top, _ in status_obstacles)
        mark_y = top_pad - 6 if at_tick else body_top
        mark_half = min(4.5, W - sx)
        _poly(svg, [(sx - mark_half, mark_y), (sx + mark_half, mark_y), (sx, mark_y + 6.0)], scol, tag="today_mark")
        # Subtract occupied vertical intervals from the true date line. Do not
        # move the date or paint over the line with a background rectangle.
        cursor = body_top if at_tick else body_top + 5.0
        blocked = sorted((top - 2, bottom + 2) for left, right, top, bottom in status_obstacles
                         if left - 2 <= sx <= right + 2)
        for start, end in blocked + [(y, y)]:
            if start - cursor >= 2:
                svg.line(sx, cursor, sx, start, scol, sw=1.8, dash="5 4", tag="today")
            cursor = max(cursor, end)
        label = spec.get("status_label", f"基准日 {sd.month}/{sd.day}")
        inset = max(48.0, _badge_width(label, 14) / 2)
        if 2 * inset > plot_w:
            raise TemplateInputError(f"{where}: status_label is wider than the calendar")
        _badge_pill(svg, min(max(sx, plot_x + inset), plot_x + plot_w - inset), 13.0,
                    label, scol, colors["white"], size=14)

    svg.rect(0, top_pad, W, y - top_pad, "none", stroke=colors["rule"], sw=1, rx=0, tag="frame")
    return svg.markup(bottom_pad=8)


# ============================================================================
# 4. house_pillars (房型图 / 战略屋: 尖屋顶 + 可选横梁 + 2-4 支柱 + 底座 + 可选右竖栏)
# ============================================================================

def _house_roof(width, height, title_width, subtitle_width):
    """Fit the upper two corners of each native text box under both slopes.

    At the top of a centered label of width B, the roof's full width W and
    pitch height P require y >= P * B/W. First move the stack down while
    preserving baseline separation. Shorten the slope and add vertical eaves
    only when a triangle cannot contain the stack at the given total height.
    """
    has_sub = bool(subtitle_width)
    half, sub_half = .7 * 20, .7 * 14
    edge, spacing = 4.0, half + sub_half + 2.0
    title_y = height * (.55 if has_sub else .65)
    sub_y = height * .82
    last_sub = height - sub_half - edge
    last_title = last_sub - spacing if has_sub else height - half - edge
    pitch = min(height, (last_title - half - edge) * width / (title_width + 12))
    if has_sub:
        pitch = min(pitch, (last_sub - sub_half - edge) * width / (subtitle_width + 12))
    title_y = max(min(title_y, last_title), pitch * (title_width + 12) / width + half + edge)
    if has_sub:
        sub_y = max(min(sub_y, last_sub), title_y + spacing, pitch * (subtitle_width + 12) / width + sub_half + edge)
    points = [(width / 2, 0), (width, pitch)]
    if pitch < height - .1:
        points.extend([(width, height), (0, height)])
    points.append((0, pitch))
    return points, title_y, sub_y


def house_pillars_svg(spec, colors, where="house_pillars"):
    target = joint_height(spec, where)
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

    measure = _shape_measure()
    wrap(roof["title"], 20, main_w * 0.56, 1, f"{where}.roof.title", bold=True)
    title_w = measure(str(roof["title"]), 20, True)
    subtitle_w = 0.0
    if roof.get("subtitle"):
        wrap(roof["subtitle"], 14, main_w * 0.72, 1, f"{where}.roof.subtitle")
        subtitle_w = measure(str(roof["subtitle"]), 14)
    if max(title_w, subtitle_w) + 12 > main_w:
        raise TemplateInputError(f"{where}.roof: insufficient width for title or subtitle")
    roof_h, roof_gap = 96.0, 10.0
    beam = spec.get("beam")
    beam_h, beam_gap, base_gap = 38.0, 12.0, 12.0
    cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
    raw_var = str(spec.get("variant") or "").strip().lower()
    # [DORMANT] Prism Glacier / prism_architectural faceted styling is shelved per user instruction;
    # always fall back cleanly to standard executive house_pillars so AI never renders prism skins.
    prism_mode = False
    accent_crest = colors["accent"]

    # Measure all three stacks before drawing. A pillar with an icon first
    # uses any free space at the right, then wraps the title if needed.
    p_gap = 18.0
    pw = (main_w - p_gap * (len(pillars) - 1)) / len(pillars)
    p_plans = []
    max_ph = 180.0
    min_ph = 0.0
    for i, p in enumerate(pillars):
        if not str(p.get("title") or "").strip():
            raise TemplateInputError(f"{where}: pillars[{i}].title is required")
        icon_x = 22.0
        title_x = (pw + 18) / 2 if p.get("icon") else pw / 2
        field = f"{where}.pillars[{i}].title"
        t_lines = wrap(p["title"], 17, pw - 24, 2, field, bold=True)
        if p.get("icon"):
            title_span = max(measure(line, 17, True) for line in t_lines)
            if title_x - title_span / 2 < icon_x + 13 or title_x + title_span / 2 > pw - 6:
                icon_x = 18.0
                room = pw - (icon_x + 13) - 6
                if title_span > room:
                    t_lines = wrap(p["title"], 17, room, 2, field, bold=True)
                if any(measure(line, 17, True) > room for line in t_lines):
                    raise TemplateInputError(f"{field}: insufficient room beside icon")
                title_x = icon_x + 13 + room / 2
        item_lines = [wrap(it, 15, pw - 36, 2, f"{where}.pillars[{i}].items[{k}]")
                      for k, it in enumerate(p.get("items") or [])]
        hdr_h = 20 + len(t_lines) * 22
        body_need = sum(len(il) * 22 + 16 for il in item_lines) + 18
        min_header = math.ceil(1.4 * 17) + 6 + 22 * (len(t_lines) - 1)
        if cstyle == "top_accent_white":
            min_header += 4
        bands = [(1, hdr_h, min_header), (1, 14, 4), (max(0, len(item_lines) - 1), 8, 4), (1, 8, 4)]
        bands.extend((1, len(il) * 22 + 10, len(il) * 22 + 2) for il in item_lines)
        min_ph = max(min_ph, sum(n * low for n, _, low in bands))
        p_plans.append((p, t_lines, item_lines, bands, icon_x, title_x))
        max_ph = max(max_ph, hdr_h + body_need)

    f_items = foundation.get("items") or []
    fh = 74.0 if f_items else 52.0
    wrap(foundation["title"], 17, main_w - 32, 1, f"{where}.foundation.title", bold=True)
    f_offset = 0.0
    r_lines = []
    rail_bands = []
    if rail:
        wrap(rail["title"], 16, rail_w - 16, 1, f"{where}.side_rail.title", bold=True)
        r_lines = [wrap(ri, 14, rail_w - 28, 2, f"{where}.side_rail.items[{k}]")
                   for k, ri in enumerate(rail.get("items") or [])]
        rail_bands = [(1, 42, math.ceil(1.4 * 16) + 8), (len(r_lines) + 1, 10, 4)]
        rail_bands.extend((1, max(36, len(il) * 20 + 14), len(il) * 20 + 6) for il in r_lines)
    if target:
        # Inline foundations need a full title plus one distinct cell per
        # measured item. If this fails retain the two-row arrangement.
        if f_items:
            offset = math.ceil(measure(str(foundation["title"]), 17, True) + 32)
            cell_w = (main_w - offset - 24 - 12 * (len(f_items) - 1)) / len(f_items)
            if all(measure(str(item), 14) + 12 <= cell_w for item in f_items):
                f_offset = offset
        base_min = 26 + 14 if f_offset or not f_items else math.ceil(1.4 * 17) + 26 + 12
        body_bands = [(int(bool(beam)), beam_h, math.ceil(1.4 * 16) + 6),
                      (int(bool(beam)), beam_gap, 5), (1, max_ph, min_ph),
                      (1, base_gap, 5), (1, fh, base_min)]
        main_min = sum(n * low for n, _, low in body_bands)
        rail_min = sum(n * low for n, _, low in rail_bands)
        preferred = sum(n * high for n, high, _ in body_bands)
        # Leave 0.6em of crest above the padded text stack.
        roof_min = math.ceil(.6 * 20 + 8 + 1.4 * 20 + (1.4 * 14 + 2 if subtitle_w else 0))
        roof_h, roof_gap, body_h = _fit_bands([(1, roof_h, roof_min), (1, roof_gap, 5),
                                              (1, preferred, max(main_min, rail_min))], target - 8, where)
        beam_h, beam_gap, max_ph, base_gap, fh = _fit_bands(body_bands, body_h, where)
        max_ph += max(0., body_h - (beam_h + beam_gap if beam else 0) - max_ph - base_gap - fh)

    roof_points, rt, rs = _house_roof(main_w, roof_h, title_w, subtitle_w)
    _poly(svg, roof_points, colors["dark"], tag="roof")
    if prism_mode and len(roof_points) >= 3:
        apex = roof_points[0]
        right_eave = roof_points[1]
        right_foot = (main_w, roof_h)
        mid_foot = (main_w * 0.56, roof_h)
        _poly(svg, [apex, right_eave, right_foot, mid_foot], _tint(colors["dark"], 0.14), tag="rfacet")
        svg.line(0, roof_h - 1.5, main_w, roof_h - 1.5, accent_crest, sw=3.0, tag="rcrest")
    svg.text(main_w / 2, rt, roof["title"], 20, colors["white"], bold=True, anchor="middle", tag="rt")
    if roof.get("subtitle"):
        svg.text(main_w / 2, rs, roof["subtitle"], 14, "#CBE9FF" if prism_mode else "#D9E2EC", anchor="middle", tag="rs")
    y = body_top = roof_h + roof_gap
    if beam:
        btxt = beam["title"] if isinstance(beam, dict) else str(beam)
        if prism_mode:
            svg.rect(0, y, main_w, beam_h, _tint(colors["accent"], 0.90), stroke=colors["accent"], sw=1.2, rx=3, tag="beam")
            svg.rect(0, y, 5.0, beam_h, colors["accent"], rx=1, tag="beaml")
            wrap(btxt, 16, main_w - 32, 1, f"{where}.beam", bold=True)
            svg.text(main_w / 2, y + beam_h / 2, btxt, 16, colors["dark"], bold=True, anchor="middle", tag="bt")
        else:
            svg.rect(0, y, main_w, beam_h, colors["accent"], rx=4, tag="beam")
            wrap(btxt, 16, main_w - 32, 1, f"{where}.beam", bold=True)
            svg.text(main_w / 2, y + beam_h / 2, btxt, 16, _ink(colors["accent"]), bold=True, anchor="middle", tag="bt")
        y += beam_h + beam_gap

    for i, (p, t_lines, item_lines, bands, icon_x, title_x) in enumerate(p_plans):
        heights = _fit_bands(bands, max_ph, where) if target else [b[1] for b in bands]
        hdr_h, first_gap, item_gap, _, *item_heights = heights
        px = i * (pw + p_gap)
        hi = bool(p.get("highlight"))
        cap_bg = colors["accent"] if hi else colors["dark"]
        border = colors["accent"] if hi else colors["rule"]
        if prism_mode:
            col_bg = _tint(colors["accent"], 0.94) if hi else colors["white"]
            col_stroke = colors["accent"] if hi else (colors.get("line") or colors["rule"])
            cham = min(12.0, pw * 0.08, hdr_h * 0.35)
            col_pts = [(px, y), (px + pw - cham, y), (px + pw, y + cham), (px + pw, y + max_ph), (px, y + max_ph)]
            _poly(svg, col_pts, col_bg, stroke=col_stroke, sw=1.8 if hi else 1.0, tag="pil")
            crown_pts = [(px, y), (px + pw - cham, y), (px + pw, y + cham), (px + pw, y + hdr_h), (px, y + hdr_h)]
            if hi:
                _poly(svg, crown_pts, colors["accent"], tag="pcap")
                cap_ink = _ink(colors["accent"])
            else:
                svg.rect(px, y, pw - cham, 4.0, colors["dark"], rx=0, tag="pilt")
                svg.line(px + 12, y + hdr_h, px + pw - 12, y + hdr_h, colors.get("line") or colors["rule"], sw=1.0, tag="pcdiv")
                cap_ink = colors["dark"]
        elif cstyle == "bottom_rule_white":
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
        if not prism_mode:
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
            svg.icon(p_icon, px + icon_x, y + hdr_h / 2, 18, cap_ink)
        ty = y + hdr_h / 2 - (len(t_lines) - 1) * 11
        tx_p = px + title_x
        for ln in t_lines:
            svg.text(tx_p, ty, ln, 16 if len(pillars) >= 5 else 17, cap_ink, bold=True, anchor="middle", tag="pt")
            ty += 22
        iy = y + hdr_h + first_gap
        for idx_it, (il, ih) in enumerate(zip(item_lines, item_heights)):
            if prism_mode:
                if idx_it > 0:
                    sep_y = iy - item_gap * 0.5
                    svg.line(px + 14, sep_y, px + pw - 14, sep_y, colors.get("line") or colors["rule"], sw=0.8, tag="pisep")
                dot_c = colors["accent"] if hi else accent_crest
                svg.rect(px + 14, iy + ih / 2 - 6.0, 3.0, 12.0, dot_c, rx=1.0, tag="pitick")
                lty = iy + ih / 2 - (len(il) - 1) * 11
                for ln in il:
                    svg.text(px + 25, lty, ln, 15, colors["dark"], anchor="start", tag="pit")
                    lty += 22
            else:
                svg.rect(px + 10, iy, pw - 20, ih, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="pi")
                lty = iy + ih / 2 - (len(il) - 1) * 11
                for ln in il:
                    svg.text(px + pw / 2, lty, ln, 15, colors["dark"], anchor="middle", tag="pit")
                    lty += 22
            iy += ih + item_gap

    y += max_ph + base_gap

    # Foundation base
    if prism_mode:
        cham_f = min(12.0, fh * 0.25)
        f_pts = [(0, y), (main_w, y), (main_w, y + fh - cham_f), (main_w - cham_f, y + fh), (cham_f, y + fh), (0, y + fh - cham_f)]
        _poly(svg, f_pts, colors["dark"], tag="fnd")
        svg.line(0, y + 1.5, main_w, y + 1.5, accent_crest, sw=2.5, tag="fcrest")
    else:
        svg.rect(0, y, main_w, fh, colors["dark"], rx=6, tag="fnd")
    stacked = f_items and not f_offset
    f_title_y = (fh - 30) / 2 if stacked else fh / 2
    svg.text((f_offset or main_w) / 2, y + f_title_y, foundation["title"], 17,
             colors["white"], bold=True, anchor="middle", tag="ft")
    if f_items:
        fw = (main_w - f_offset - 24 - 12 * (len(f_items) - 1)) / len(f_items)
        fy = y + (f_title_y + 16 if stacked else fh / 2 - 13)
        pill_fill = _tint(colors["dark"], 0.20) if prism_mode else "#4A5660"
        for k, fi in enumerate(f_items):
            fx = 12 + f_offset + k * (fw + 12)
            wrap(fi, 14, fw - 12, 1, f"{where}.foundation.items[{k}]")
            svg.rect(fx, fy, fw, 26, pill_fill, stroke=accent_crest if prism_mode else "none", sw=0.8 if prism_mode else 0, rx=3 if prism_mode else 4, tag="fi")
            svg.text(fx + fw / 2, fy + 13, fi, 14, colors["white"], anchor="middle", tag="fit")

    total_bottom = y + fh

    # Optional cross-cutting right side rail
    if rail:
        rx0 = main_w + gap_r
        rh = total_bottom - body_top
        rail_header = 42.0
        if target:
            rail_header, _, *rail_heights = _fit_bands(rail_bands, rh, where)
            rail_gap = (rh - rail_header - sum(rail_heights)) / (len(r_lines) + 1)
            rail_y = body_top + rail_header + rail_gap
            rail_cells = []
            for height in rail_heights:
                rail_cells.append((rail_y, height))
                rail_y += height + rail_gap
        else:
            step_y = (rh - 60) / max(1, len(r_lines))
            rail_cells = [(body_top + 52 + k * step_y, min(step_y - 10, max(36.0, len(il) * 20 + 14)))
                          for k, il in enumerate(r_lines)]
        if prism_mode:
            svg.rect(rx0, body_top, rail_w, rh, colors["white"], stroke=colors.get("line") or colors["rule"], sw=1.0, rx=4, tag="rail")
            svg.rect(rx0, body_top, rail_w, rail_header, colors["dark"], rx=4, tag="rh")
            svg.rect(rx0, body_top + rail_header - 6, rail_w, 6, colors["dark"], rx=0, tag="rhs")
            svg.line(rx0, body_top + rail_header, rx0 + rail_w, body_top + rail_header, accent_crest, sw=2.0, tag="rhl")
            svg.text(rx0 + rail_w / 2, body_top + rail_header / 2, rail["title"], 16, colors["white"], bold=True, anchor="middle", tag="rht")
            for idx_r, (il, (ry, bh)) in enumerate(zip(r_lines, rail_cells)):
                if idx_r > 0:
                    svg.line(rx0 + 12, ry - 4.0, rx0 + rail_w - 12, ry - 4.0, colors.get("line") or colors["rule"], sw=0.8, tag="risep")
                lty = ry + bh / 2 - (len(il) - 1) * 10
                for ln in il:
                    svg.text(rx0 + rail_w / 2, lty, ln, 14, colors["dark"], anchor="middle", tag="rit")
                    lty += 20
        else:
            svg.rect(rx0, body_top, rail_w, rh, colors["surface"], stroke=colors["dark"], sw=1.5, rx=6, tag="rail")
            svg.rect(rx0, body_top, rail_w, rail_header, colors["dark"], rx=6, tag="rh")
            svg.rect(rx0, body_top + rail_header - 8, rail_w, 8, colors["dark"], rx=0, tag="rhs")
            svg.text(rx0 + rail_w / 2, body_top + rail_header / 2, rail["title"], 16, colors["white"], bold=True, anchor="middle", tag="rht")
            for il, (ry, bh) in zip(r_lines, rail_cells):
                svg.rect(rx0 + 10, ry, rail_w - 20, bh, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="ri")
                lty = ry + bh / 2 - (len(il) - 1) * 10
                for ln in il:
                    svg.text(rx0 + rail_w / 2, lty, ln, 14, colors["dark"], anchor="middle", tag="rit")
                    lty += 20
    markup, w_out, h_out = svg.markup(bottom_pad=8)
    if prism_mode:
        markup = markup.replace("<svg ", '<svg data-htr-house-variant="prism_architectural" ', 1)
    if cstyle:
        markup = markup.replace("<svg ", f'<svg data-htr-skin-family="card" data-htr-skin="{cstyle}" data-htr-skin-applied="1" ', 1)
    return markup, w_out, h_out


def _frame_variants(value, size, bold, canvas, measure, path):
    """Full, phrase-aware and narrowest non-orphan breaks, in that order."""
    options = _shape_rows(value, size, canvas, measure, path, bold, alternatives=True, all_breaks=True)
    widths = [(max(measure(s, size, bold) for s in line), line) for line in options]
    pairs = [(span, line) for span, line in widths if len(line) == 2]
    if not pairs:
        return widths * 3
    raw = str(value).strip()

    def cost(pair):
        width, (left, right) = pair
        # Prefer a supplied word boundary or punctuation. In unsegmented
        # Chinese, favour pairs within one glyph of the most balanced split.
        boundary = raw[len(left)].isspace() or left[-1] in "，。；：、与及和或"
        odd = len(left) % 2 and all("\u3400" <= c <= "\u9fff" for c in left + right)
        return min(len(left), len(right)) == 1, not boundary, width + (1.25 * size if odd else 0), -len(left)

    compact = min(pairs, key=cost)
    full = widths[0] if len(widths[0][1]) == 1 else compact
    return [full, compact, pairs[0]]


class _FrameField(NamedTuple):
    variants: list[tuple[float, tuple[str, ...]]]
    size: float
    bold: bool
    color: str
    tag: str


def _frame_rows(fields, available):
    return [(text, field) for field in fields
            for text in next(lines for width, lines in field.variants if width <= available + 1e-6)]


def _frame_height(rows):
    # PowerPoint's single-line text envelope is 1.2em here. Allocate a true
    # 2px inter-line gap, including at a title/detail change of size.
    return sum(1.2 * field.size for _, field in rows) + 2 * (len(rows) - 1)


def _frame_text(svg, rows, cx, cy):
    top = cy - _frame_height(rows) / 2
    for text, field in rows:
        svg.text(cx, top + .6 * field.size, text, field.size, field.color,
                 bold=field.bold, anchor="middle", tag=field.tag)
        top += 1.2 * field.size + 2


def _frame_widths(available, demand, where, bases=None):
    """Allocate the widest complete tier that fits at this nesting level."""
    from presentation_layout import _distribute

    pref, compact, lo = zip(*demand)
    if sum(lo) > available + 1e-6:
        raise TemplateInputError(f"{where}: insufficient width for architecture_frame "
                                 f"({available:.1f}px available, {sum(lo):.1f}px required)")
    lows = pref if sum(pref) <= available else (compact if sum(compact) <= available else lo)
    count = len(demand)
    bases = bases or [available / count] * count
    return _distribute(bases, lows, [available] * count, [1.] * count, [1.] * count,
                       available, {}, where, "x")


class _FrameTile(NamedTuple):
    fields: list[_FrameField]
    members: list[_FrameTile]
    fill: str
    stroke: str | None
    tag: str

    def demand(self, k) -> float:
        own = max(f.variants[k][0] for f in self.fields) + 16
        if not self.members:
            return own
        return max(own, 16 + _frame_row_width(self.members, 8, k))


def _frame_row_width(tiles, gap, k) -> float:
    return sum(tile.demand(k) for tile in tiles) + gap * (len(tiles) - 1)


class _FramePosition(NamedTuple):
    tile: _FrameTile
    width: float
    rows: list[tuple[str, _FrameField]]
    children: list[_FramePosition]


def _frame_positions(tiles, room, gap, where):
    sizes = _frame_widths(room - gap * (len(tiles) - 1),
                          [[t.demand(k) for k in range(3)] for t in tiles], where)
    placements = []
    for tile, width in zip(tiles, sizes):
        children = _frame_positions(tile.members, width - 16, 8, where) if tile.members else []
        placements.append(_FramePosition(tile, width, _frame_rows(tile.fields, width - 16), children))
    return placements


def _frame_member_rows(cards, height):
    """Use a vertical list only when all peer grids fit without wrapping."""
    count = len(cards[0].children)
    if count < 2:
        return 1
    cell_h = (height - 6 * (count - 1)) / count
    for card in cards:
        if len(card.children) != count:
            return 1
        for child in card.children:
            if len(child.rows) < 2 or len(child.tile.fields) != 1:
                return 1
            rows = _frame_rows(child.tile.fields, card.width - 32)
            if len(rows) != 1 or _frame_height(rows) + 8 > cell_h:
                return 1
    return count


def architecture_frame_svg(spec, colors, where="architecture_frame"):
    layers = _items(spec, "layers", 2, 7, where)
    W = _width(spec, min_w=540)
    raw_flow = spec.get("flow_arrows", True)
    arrow_dir = str(spec.get("arrow_direction") or ("down" if raw_flow else "none")).strip().lower()
    if arrow_dir not in {"down", "up", "none"}:
        raise TemplateInputError(f"{where}: arrow_direction must be 'down', 'up', or 'none'")
    flow_arrows = bool(raw_flow) and arrow_dir != "none"
    layer_gap = 22.0 if flow_arrows else 12.0
    measure = _shape_measure()

    def field(value, size, bold, color, tag, path):
        widths = _frame_variants(value, size, bold, W, measure, path)
        return _FrameField(widths, size, bold, color, tag)

    def sequence(value, path):
        if value is None:
            return []
        if not isinstance(value, list):
            raise TemplateInputError(f"{path}: expected an array")
        return value

    def module(item, path, inside=False):
        data = item if isinstance(item, dict) else {"title": item}
        tone = data.get("tone", "neutral")
        fill, ink, edge = _tone_style(tone, colors)
        if inside and tone == "neutral":
            fill = colors["surface"]
        stroke = (None if inside else colors["rule"]) if tone == "neutral" else edge
        texts = [field(data.get("title"), 14 if inside else 15, not inside, ink,
                       "gmt" if inside else "mt", path + ".title")]
        if data.get("detail") is not None and str(data["detail"]).strip():
            detail_color = _ink(fill) if tone != "neutral" else colors["muted"]
            texts.append(field(data["detail"], 14, False, detail_color, "md", path + ".detail"))
        return _FrameTile(texts, [], fill, stroke, "gm" if inside else "mod")

    def group(item, path):
        if not isinstance(item, dict):
            raise TemplateInputError(f"{path}: expected a group object")
        title = field(item.get("title"), 14, True, colors["ink"], "lgt", path + ".title")
        items = sequence(item.get("modules"), path + ".modules")
        members = [module(m, f"{path}.modules[{i}]", True) for i, m in enumerate(items)]
        return _FrameTile([title], members, colors["white"], colors["rule"], "lg")

    # All layers share a label column. A layer icon has its own 18px extent,
    # and six pixels separate its right edge from the text region.
    header_size = 15 if len(layers) >= 6 else 16
    bands = []
    for i, layer in enumerate(layers):
        path = f"{where}.layers[{i}]"
        groups = sequence(layer.get("groups"), path + ".groups")
        modules = sequence(layer.get("modules"), path + ".modules")
        if bool(groups) == bool(modules):
            raise TemplateInputError(f"{path} requires modules or groups, not both")
        tone = layer.get("tone", "neutral")
        bg = colors["accent"] if tone == "focus" else (colors["dark"] if tone in {"dark", "neutral"} else colors["muted"])
        headers = [field(layer.get("name"), header_size, True, _ink(bg), "lnt", path + ".name")]
        if layer.get("subtitle") is not None and str(layer["subtitle"]).strip():
            headers.append(field(layer["subtitle"], 13.5, False, _ink(bg), "lns", path + ".subtitle"))
        if groups:
            tiles = [group(g, f"{path}.groups[{j}]") for j, g in enumerate(groups)]
            gap = 12.
        else:
            tiles = [module(m, f"{path}.modules[{j}]") for j, m in enumerate(modules)]
            gap = 22. if layer.get("sequential_modules") and len(tiles) > 1 else 10.
        bands.append((headers, 35. if layer.get("icon") else 9., bg, tiles, gap))

    rails = {}
    for name in ("left_rail", "right_rail"):
        rail = spec.get(name)
        if rail is not None:
            path = f"{where}.{name}"
            if not isinstance(rail, dict):
                raise TemplateInputError(f"{path}: expected a rail object")
            title = field(rail.get("title"), 15, True, colors["white"], "srht", path + ".title")
            items = [field(s, 14, False, colors["dark"], "srit", f"{path}.items[{j}]")
                     for j, s in enumerate(sequence(rail.get("items"), path + ".items"))]
            rails[name] = title, items

    # Compute minima from whole labels and valid breakpoints, then distribute
    # slack. Keep side rails and module centres aligned across all layers.
    side, side_gap = (136., 14.) if W >= 960 else (108., 10.)
    usable = W - 10 - len(rails) * side_gap
    middle = usable - len(rails) * side
    ideal = 156. if middle + 10 >= 620 else 124.
    demands = [
        [max(pad + 9 + f.variants[k][0] for fields, pad, *_ in bands for f in fields) for k in range(3)],
        [max(20 + _frame_row_width(tiles, gap, k) for _, _, _, tiles, gap in bands) for k in range(3)],
    ]
    for title, items in rails.values():
        demands.append([max([title.variants[k][0] + 16, *(v.variants[k][0] + 32 for v in items)]) for k in range(3)])
    label_w, bw, *rail_sizes = _frame_widths(usable, demands, where, [ideal, middle - ideal] + [side] * len(rails))
    rail_widths = dict(zip(rails, rail_sizes))
    mid_x = rail_widths["left_rail"] + side_gap if "left_rail" in rails else 0.
    bx = mid_x + label_w + 10

    heights, floors, plans = [], [], []
    for i, (fields, pad, _, tiles, gap) in enumerate(bands):
        lines = _frame_rows(fields, label_w - pad - 9)
        cards = _frame_positions(tiles, bw - 20, gap, f"{where}.layers[{i}]")
        groups = tiles[0].tag == "lg"
        natural = 92. if groups else (82. if len(layers) <= 4 else (68. if len(layers) == 5 else 58.))
        head_h = max(_frame_height(card.rows) for card in cards)
        child_h = max((_frame_height(m.rows) for card in cards for m in card.children), default=0.)
        body_h = (head_h + child_h + 56) if child_h else head_h + 28
        heights.append(max(natural, _frame_height(lines) + 12, body_h))
        tight_body = (head_h + child_h + 42) if child_h else head_h + 20
        floors.append(max(40., _frame_height(lines) + 10, tight_body))
        plans.append((lines, cards, head_h))

    # Reclaim only decorative space under slot pressure. If even the floor
    # will not fit, report the full required extent to the outer solver.
    limit = float(spec["_max_height"]) - 8 if spec.get("_max_height") is not None else math.inf
    gap_min = 14. if flow_arrows else 8.
    gaps = len(bands) - 1
    *heights, gap_total = _frame_pack([*heights, layer_gap * gaps], [*floors, gap_min * gaps], limit)
    layer_gap = gap_total / gaps

    total_h = sum(heights) + layer_gap * (len(bands) - 1)
    rail_plans = {}
    for name, (title, items) in rails.items():
        rw = rail_widths[name]
        heading = _frame_rows([title], rw - 16)
        labels = [_frame_rows([s], rw - 32) for s in items]
        h = max(40., _frame_height(heading) + 12)
        strip = [max(32., _frame_height(row) + 12) for row in labels]
        rail_min = [max(32., _frame_height(heading) + 8), *(_frame_height(row) + 8 for row in labels)]
        h, *strip = _frame_pack([h, *strip], rail_min, limit - 14 - 8 * len(labels))
        total_h = max(total_h, h + 14 + sum(size + 8 for size in strip))
        rail_plans[name] = heading, h, labels, strip
    extra = (total_h - sum(heights) - layer_gap * (len(bands) - 1)) / len(bands)

    svg = _Svg(W, spec.get("_prefix", "af"))
    y = 0.
    for i, (layer, band, plan, height) in enumerate(zip(layers, bands, plans, heights)):
        _, pad, bg, _, gap = band
        lines, cards, head_h = plan
        lh = height + extra
        focus = layer.get("tone") == "focus"
        svg.rect(mid_x, y, label_w, lh, bg, rx=6, tag="ll")
        if layer.get("icon"):
            svg.icon(layer["icon"], mid_x + 20, y + lh / 2, 18, _ink(bg))
        _frame_text(svg, lines, mid_x + (label_w + pad - 9) / 2, y + lh / 2)
        svg.rect(bx, y, bw, lh, "#EEF5FC" if focus else colors["surface"],
                 stroke=colors["accent"] if focus else colors["rule"], sw=1.2, rx=6, tag="lc")
        mx = bx + 10
        child_h = lh - 32 - head_h
        member_rows = _frame_member_rows(cards, child_h)
        stack = member_rows > 1
        cell_h = (child_h - 6 * (member_rows - 1)) / member_rows
        for j, card in enumerate(cards):
            tile, mw, rows, members = card
            inset = 8 if tile.tag == "lg" else min(10., (lh - head_h - 8) / 2)
            svg.rect(mx, y + inset, mw, lh - inset * 2, tile.fill,
                     stroke=tile.stroke, sw=1.2, rx=4, tag=tile.tag)
            if members:
                _frame_text(svg, rows, mx + mw / 2, y + 13 + head_h / 2)
                child_y, child_x = y + 19 + head_h, mx + 8
                for child in members:
                    cell_w = mw - 16 if stack else child.width
                    cell_rows = _frame_rows(child.tile.fields, cell_w - 16) if stack else child.rows
                    svg.rect(child_x, child_y, cell_w, cell_h, child.tile.fill,
                             stroke=child.tile.stroke, sw=1, rx=3, tag=child.tile.tag)
                    _frame_text(svg, cell_rows, child_x + cell_w / 2, child_y + cell_h / 2)
                    if stack:
                        child_y += cell_h + 6
                    else:
                        child_x += cell_w + 8
            else:
                _frame_text(svg, rows, mx + mw / 2, y + lh / 2)
            if tile.tag == "mod" and layer.get("sequential_modules") and j + 1 < len(cards):
                ax1, ax2 = mx + mw + 2., mx + mw + gap - 3.
                color = colors["accent"] if focus else colors["soft"]
                svg.line(ax1, y + lh / 2, ax2 - 4., y + lh / 2, color, sw=1.8, tag="ma")
                _arrow_tip(svg, ax2, y + lh / 2, "right", color, size=5., tag="mah")
            mx += mw + gap
        if flow_arrows and i + 1 < len(layers):
            acx = bx + bw / 2
            if arrow_dir == "up":
                svg.line(acx, y + lh + layer_gap - 2, acx, y + lh + 6, colors["soft"], sw=2, tag="fa")
                _arrow_tip(svg, acx, y + lh + 1, "up", colors["soft"], size=5.5)
            else:
                svg.line(acx, y + lh + 2, acx, y + lh + layer_gap - 6, colors["soft"], sw=2, tag="fa")
                _arrow_tip(svg, acx, y + lh + layer_gap - 1, "down", colors["soft"], size=5.5)
        y += lh + layer_gap

    for name, (heading, h, labels, strip) in rail_plans.items():
        rw = rail_widths[name]
        rx0 = 0. if name == "left_rail" else W - rw
        svg.rect(rx0, 0, rw, total_h, colors["surface"], stroke=colors["dark"], sw=1.4, rx=6, tag="sr")
        svg.rect(rx0, 0, rw, h, colors["dark"], rx=6, tag="srh")
        svg.rect(rx0, h - 8, rw, 8, colors["dark"], rx=0, tag="srhs")
        _frame_text(svg, heading, rx0 + rw / 2, h / 2)
        spare = total_h - h - 14 - sum(strip) - 8 * len(strip)
        ry = h + 8
        for rows, bh in zip(labels, strip):
            svg.rect(rx0 + 8, ry, rw - 16, bh, colors["white"], stroke=colors["rule"], sw=1, rx=4, tag="sri")
            _frame_text(svg, rows, rx0 + rw / 2, ry + bh / 2)
            ry += bh + 8 + spare / len(strip)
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
    target = joint_height(spec, where)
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
        depth_count = stats["max_depth"]
        levels = [74.0 if depth_count == 3 else 84.0] * depth_count
        v_gap = 46.0
        floors = [0.0] * depth_count
        layout = []
        measure = _shape_measure()

        def fit_label(value, size, bold, width, limit, field, max_width):
            # Preserve an existing wrap that clears the card. A single
            # unbreakable word can exceed the actual card even when the
            # fast estimator accepts it with punctuation overhang.
            try:
                lines = wrap(value, size, width - 18, limit, field, bold=bold)
            except TemplateInputError:
                lines = []
            if lines and all(measure(line, size, bold) <= width - 8 for line in lines):
                return lines, width
            rows = _shape_rows(value, size, max_width - 18, measure, field, bold)[0]
            if len(rows) > limit:
                raise TemplateInputError(f"{field}: cannot fit in {limit} line(s)")
            needed = max(measure(line, size, bold) for line in rows) + 18
            return list(rows), max(width, min(max_width, math.ceil(needed)))

        def measure_td(node, depth, leaf_start):
            children = node.get("children") or []
            child_pos = []
            if not children:
                cx = leaf_start * (leaf_w + leaf_gap) + leaf_w / 2
                bw = min(leaf_w, 220.0)
                span = 1
            else:
                cur = leaf_start
                for ch in children:
                    ccx, cspan = measure_td(ch, depth + 1, cur)
                    child_pos.append(ccx)
                    cur += cspan
                span = cur - leaf_start
                cx = (child_pos[0] + child_pos[-1]) / 2
                bw = min(240.0 if depth == 1 else max(leaf_w, (child_pos[-1] - child_pos[0]) * 0.65), 280.0)
            tone = node.get("tone", "focus" if depth == 1 else "neutral")
            fsize = 17 if depth == 1 else (15 if depth == 2 else 14)
            # A skewed tree need not be centered in its leaves' interval.
            # Keep one pixel either side for the half stroke and rounding.
            left = leaf_start * (leaf_w + leaf_gap)
            right = (leaf_start + span) * (leaf_w + leaf_gap) - leaf_gap
            max_width = max(bw, 2 * min(cx - left, right - cx) - 2) if child_pos else bw
            field = f"{where}.{node['label']}"
            lines, bw = fit_label(node["label"], fsize, depth < 3, bw, 2, field, max_width)
            sub = []
            if node.get("subtitle") is not None and str(node["subtitle"]).strip():
                sub, bw = fit_label(node["subtitle"], 14, False, bw, 1, field + ".sub", max_width)
            # The longest baseline offset is 0.63 em per additional line.
            # Leave the accent strip and padding on both sides of the text.
            padding = 8 if depth == 2 and tone == "neutral" else 6
            extent = fsize * (0.7 + 0.63 * (len(lines) + len(sub) - 1))
            floors[depth - 1] = max(floors[depth - 1], math.ceil(2 * (extent + padding)))
            # Keep the original vertical fit and connector ports.
            if child_pos and len(lines) == 2 and len(str(node["label"]).splitlines()) == 1:
                label = str(node["label"]).strip()
                required = math.ceil(max(measure(label, fsize, True), measure(sub[0], 14) if sub else 0)) + 18
                if required <= max_width:
                    bw, lines = max(bw, required), [label]
            layout.append((depth, cx, bw, child_pos, tone, fsize, lines, sub))
            return cx, span

        measure_td(root, 1, 0)
        if target:
            # Spend the slack in the bus before changing the card heights.
            # Preserve equally sized rows wherever the tallest text permits.
            stems = depth_count - 1
            preferred = sum(max(high, low) for high, low in zip(levels, floors))
            v_gap = max(24.0, min(v_gap, (target - 10 - preferred) / stems))
            room = target - 10 - stems * v_gap
            if room >= max(floors) * depth_count:
                floors = [max(floors)] * depth_count
            levels = _fit_bands([(1, high, low) for high, low in zip(levels, floors)], room, where)
        else:
            levels = [max(high, low) for high, low in zip(levels, floors)]
        for depth, cx, bw, child_pos, tone, fsize, lines, sub in layout:
            y0 = sum(levels[:depth - 1]) + (depth - 1) * v_gap
            level_h = levels[depth - 1]
            if child_pos:
                # Orthogonal bus connector from parent bottom to children tops
                py_bot = y0 + level_h
                cy_top = py_bot + v_gap
                ym = (py_bot + cy_top) / 2
                svg.line(cx, py_bot, cx, ym, colors["line"], sw=1.8, tag="el")
                svg.line(child_pos[0], ym, child_pos[-1], ym, colors["line"], sw=1.8, tag="eb")
                for ccx in child_pos:
                    svg.line(ccx, ym, ccx, cy_top, colors["line"], sw=1.8, tag="ec")

            if depth == 1 and tone == "focus":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            elif depth == stats["max_depth"] and tone == "neutral":
                fill, fg, stroke = colors["surface"], colors["dark"], colors["rule"]
            else:
                fill, fg, stroke = _tone_style(tone, colors)
            svg.rect(cx - bw / 2, y0, bw, level_h, fill, stroke=stroke, sw=1.5, rx=6, tag="nd")
            if depth == 2 and tone == "neutral":
                svg.rect(cx - bw / 2, y0, bw, 4, colors["accent"], rx=0, tag="bar")
            ty = y0 + level_h / 2 - (len(lines) + len(sub) - 1) * (fsize * 0.62)
            for ln in lines:
                svg.text(cx, ty, ln, fsize, fg, bold=(depth < 3), anchor="middle", tag="nt")
                ty += fsize * 1.25
            for ln in sub:
                svg.text(cx, ty, ln, 14, colors["white"] if fill == colors["dark"] else colors["muted"], anchor="middle", tag="ns")
                ty += 16
    else:
        # Left-to-right MECE breakdown tree
        depth_count = stats["max_depth"]
        col_gap = 62.0
        col_w = (W - col_gap * (depth_count - 1)) / depth_count
        leaf_h = 46.0 if total_leaves <= 8 else 36.0
        leaf_gap = 12.0

        def measure_lr(node, depth):
            fsize = 16 if depth == 1 else 14
            lines = wrap(node["label"], fsize, col_w - 24, 2, f"{where}.{node['label']}", bold=(depth < depth_count))
            sub = wrap(node["subtitle"], 14, col_w - 24, 1, f"{where}.{node['label']}.subtitle") if node.get("subtitle") else []
            height = math.ceil(fsize * (1.4 + 1.3 * (len(lines) + len(sub) - 1))) + 8
            children = [measure_lr(ch, depth + 1) for ch in node.get("children") or []]
            return fsize, lines, sub, height, children

        labels = measure_lr(root, 1)

        def lr_floor(fields):
            _, _, _, height, children = fields
            # A unary branch has only one leaf to contain the whole parent.
            minimum = height if len(children) < 2 else 0
            return max([minimum] + [lr_floor(c) for c in children])

        if target:
            leaf_h, leaf_gap = _fit_bands([(total_leaves, leaf_h, lr_floor(labels)),
                                          (total_leaves - 1, leaf_gap, 8.0)], target - 10, where)
        else:
            leaf_h = max(leaf_h, lr_floor(labels))

        def draw_lr(node, depth, leaf_start, fields):
            fsize, lines, sub, text_h, child_fields = fields
            children = node.get("children") or []
            x0 = (depth - 1) * (col_w + col_gap)
            if not children:
                cy = leaf_start * (leaf_h + leaf_gap) + leaf_h / 2
                bh = leaf_h
                span = 1
            else:
                child_ys = []
                cur = leaf_start
                for ch, child in zip(children, child_fields):
                    ccy, cspan = draw_lr(ch, depth + 1, cur, child)
                    child_ys.append(ccy)
                    cur += cspan
                span = cur - leaf_start
                cy = (child_ys[0] + child_ys[-1]) / 2
                bh = min(68.0, max(leaf_h, 54.0))
                bh = max(text_h, leaf_h) if len(children) == 1 else max(text_h, min(bh, 2 * leaf_h))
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
            ty = cy - (len(lines) + len(sub) - 1) * (fsize * 0.6)
            for ln in lines:
                svg.text(x0 + col_w / 2, ty, ln, fsize, fg, bold=(depth < depth_count), anchor="middle", tag="nt")
                ty += fsize * 1.25
            for ln in sub:
                svg.text(x0 + col_w / 2, ty, ln, 14, fg, anchor="middle", tag="ns")
            return cy, span

        draw_lr(root, 1, 0, labels)
    return svg.markup(bottom_pad=10)


# ============================================================================
# 7. decision_tree (二叉树 / 是非条件决策树: 问题节点 -> 是/否双分支 -> 结论叶节点)
# ============================================================================

def _validate_binary(node, depth, where):
    if not isinstance(node, dict):
        raise TemplateInputError(f"{where}: binary tree node must be an object")
    if depth > 4:
        raise TemplateInputError(f"{where}: decision_tree supports up to 4 levels")
    if "outcome" in node and any(k in node for k in ("question", "yes", "no")):
        raise TemplateInputError(f"{where}: a node cannot contain both a branch and an outcome")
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
    target = joint_height(spec, where)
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
    outcomes = []

    def measure(node):
        if "outcome" in node:
            lines = wrap(node["outcome"], 15, col_w - 22, 2, f"{where}.{node['outcome']}", bold=True)
            det = wrap(node["detail"], 14, col_w - 22, 1, f"{where}.{node['outcome']}.detail") if node.get("detail") else []
            outcomes.append((lines, det))
        else:
            measure(node["yes"])
            measure(node["no"])

    measure(root)
    # Each leaf gets its own outcome/detail stack. A third line only
    # increases the height of that leaf, not every leaf in the column.
    bands = [(1, leaf_h, 19 * (len(lines) + len(det) - 1) + 1.4 * 15 + 12) for lines, det in outcomes]
    if target:
        *heights, leaf_gap = _fit_bands([*bands, (total_leaves - 1, leaf_gap, 12.0)], target - 10, where)
    else:
        heights = [max(high, low) for _, high, low in bands]

    def draw(node, depth, leaf_start):
        x0 = (depth - 1) * (col_w + col_gap)
        if "outcome" in node:
            height = heights[leaf_start]
            y0 = sum(heights[:leaf_start]) + leaf_start * leaf_gap
            cy = y0 + height / 2
            tone = node.get("tone", "neutral")
            if tone == "recommend":
                fill, fg, stroke = colors["dark"], colors["white"], colors["dark"]
            elif tone == "risk":
                fill, fg, stroke = colors["risk_soft"], colors["risk"], colors["risk"]
            else:
                fill, fg, stroke = colors["surface"], colors["dark"], colors["rule"]
            svg.rect(x0, y0, col_w, height, fill, stroke=stroke, sw=1.5, rx=6, tag="lf")
            lines, det = outcomes[leaf_start]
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
        # Leave the arrowhead and the split elbow outside both pills.
        widest = max(_badge_width(yes_lbl, 14), _badge_width(no_lbl, 14))
        xm = min(xm, nx - widest - 12)
        if xm < x0 + col_w + 1:
            raise TemplateInputError(f"{where}: yes_label/no_label too wide for branch connectors")
        pill_x = min((xm + nx - 8) / 2, nx - 10 - widest / 2)
        # Yes (upper) branch
        svg.path(f"M{x0 + col_w:.1f} {cy:.1f} H{xm:.1f} V{y_cy:.1f} H{nx - 8:.1f}", colors["accent"], sw=2.0, tag="by")
        _arrow_tip(svg, nx, y_cy, "right", colors["accent"], size=6.5)
        _badge_pill(svg, pill_x, y_cy, yes_lbl, colors["accent"], _ink(colors["accent"]), size=14)
        # No (lower) branch
        svg.path(f"M{x0 + col_w:.1f} {cy:.1f} H{xm:.1f} V{n_cy:.1f} H{nx - 8:.1f}", colors["muted"], sw=2.0, tag="bn")
        _arrow_tip(svg, nx, n_cy, "right", colors["muted"], size=6.5)
        _badge_pill(svg, pill_x, n_cy, no_lbl, colors["white"], colors["dark"], size=14, stroke=colors["rule"])
        return cy, y_span + n_span

    draw(root, 1, 0)
    return svg.markup(bottom_pad=10)


# ============================================================================
# 8. cycle_loop (闭环飞轮图: 中心核 + 3-8 阶段顺时针环 + 自适应说明)
# ============================================================================

def cycle_loop_svg(spec, colors, where="cycle_loop"):
    raw_var = str(spec.get("variant") or "").strip().lower()
    raw_stages = spec.get("stages")
    if raw_var in {"executive_cards", "executive_quad"} or (
        isinstance(raw_stages, list)
        and len(raw_stages) == 4
        and any(isinstance(st, dict) and str(st.get("tag") or "").strip() for st in raw_stages)
    ):
        from presentation_ui_executive_diagrams import render_cycle_executive_quad
        return render_cycle_executive_quad(spec, colors, where=where)
    center = spec.get("center")
    if not isinstance(center, dict) or not center.get("title"):
        raise TemplateInputError(f"{where}: center requires title")
    stages = _items(spec, "stages", 3, 8, where)
    W = _width(spec)
    svg = _Svg(W, spec.get("_prefix", "cy"), font=colors.get("font"), card_radius=colors.get("card_radius"))
    from presentation_ui_diagrams import _track_measure
    measure = _track_measure()
    n = len(stages)
    angles = [-math.pi / 2 + i * (2 * math.pi / n) for i in range(n)]
    edge, clearance = 6., 12.

    def radius(lines, leading):
        # The farthest corner of every measured line must clear the circle stroke.
        return math.ceil(max(math.hypot(measure(text, size, bold) / 2,
                                        abs(i - (len(lines) - 1) / 2) * leading + .65 * size)
                             for i, (text, size, bold, _) in enumerate(lines)) + 4)

    hub = [(line, 16, True, "ht") for line in wrap(center["title"], 16, 120, 2, f"{where}.center.title", bold=True)]
    if center.get("subtitle"):
        hub.extend((line, 14, False, "hs") for line in wrap(center["subtitle"], 14, 115, 1, f"{where}.center.subtitle"))
    if not hub:
        raise TemplateInputError(f"{where}.center.title is required")
    nodes, details = [], []
    for i, st in enumerate(stages):
        field = f"{where}.stages[{i}]"
        title = wrap(st.get("title") or "", 14, 86, 2, f"{field}.title", bold=True)
        if not title:
            raise TemplateInputError(f"{field}.title is required")
        nodes.append([(st.get("badge", f"0{i + 1}"), 14, True, "sb")] +
                     [(line, 14, True, "st") for line in title])
        details.append(st.get("detail") or "")

    slot_h = float(spec.get("max_height") or spec.get("_slot_height") or 0.0)
    compact_slot = bool(spec.get("compact")) or (0.0 < slot_h < 420.0)

    def fit(rows, preferred, external):
        hub_r = max(70 if preferred else 0, radius(hub, 21))
        node_r = max(50 if preferred else 0, max(radius(lines, 20) for lines in rows))
        # Reserve a chord for the arrowhead as well as the gap around the hub.
        ring_r = max(150 if preferred else 0, hub_r + node_r + clearance,
                     (node_r + 9) / math.sin(math.pi / n))
        if external:
            # Horizontal leaders from the poles must also clear the next disk.
            ring_r = max(ring_r, (node_r + 4) / (1 - math.cos(math.tau / n)))
        side = W / 2 - max(ring_r, node_r + ring_r * max(abs(math.cos(a)) for a in angles))
        if side < edge:
            return None
        natural_h = math.ceil(2 * (ring_r + node_r + edge))
        height = max(440 if preferred else 0, natural_h)
        if not preferred and compact_slot and (slot_h <= 0.0 or natural_h <= slot_h):
            height = natural_h
        cards = [[] for _ in stages]
        card_w = 0
        if external:
            text_card_w = max(measure(t, 14) for t in details) + 36
            target_card_w = max(236.0, text_card_w) if side >= 276.0 else text_card_w
            card_w = min(side - clearance - 10.0, target_card_w) if side > clearance + 48.0 else min(side - clearance, text_card_w)
            if card_w <= 32:
                return None
            try:
                for i, detail in enumerate(details):
                    cards[i] = wrap(detail, 14, card_w - 32, 4, f"{where}.stages[{i}].detail")
                    if any(measure(line, 14) > card_w - 32 for line in cards[i]):
                        return None
            except TemplateInputError:
                return None
            for right in (False, True):
                heights = [len(lines) * 20 + 22 for i, lines in enumerate(cards) if lines and (2 * i < n) == right]
                if sum(heights) + 10 * (len(heights) + 1) > height:
                    return None
        return hub_r, node_r, ring_r, height, rows, cards, card_w

    plan = (fit(nodes, False, any(details)) if compact_slot else None) or fit(nodes, True, any(details)) or fit(nodes, False, any(details))
    if plan is None:
        # Narrow split: move the same details inside their own nodes. Search
        # line widths by glyph, minimizing the enclosing disk without shrinking type.
        candidates = []
        for width in range(4 * 14, 10 * 14 + 1, 14):
            try:
                rows = [lines + [(line, 14, False, "sdt") for line in
                        wrap(details[i], 14, width, 4, f"{where}.stages[{i}].detail")]
                        for i, lines in enumerate(nodes)]
            except TemplateInputError:
                continue
            option = fit(rows, False, False)
            if option:
                candidates.append(option)
        if not candidates:
            raise TemplateInputError(f"{where}: measured cycle nodes and details cannot fit {W}px without overlap")
        plan = min(candidates, key=lambda p: (sum(map(len, p[4])), p[1]))
    hub_r, node_r, ring_r, H, nodes, cards, card_w = plan
    cx, cy = W / 2, H / 2
    # Angular offsets use the chord to the node, not the tangent. Unwrapped
    # angles prevent a short segment from becoming a full turn at high n.
    ang_gap = 2 * math.asin((node_r + 4) / (2 * ring_r))
    for i in range(n):
        a0 = angles[i] + ang_gap
        a1 = angles[i] + math.tau / n - ang_gap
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
    for j, (line, size, bold, tag) in enumerate(hub):
        svg.text(cx, cy + (j - (len(hub) - 1) / 2) * 21, line, size,
                 colors["white"] if bold else "#D9E2EC", bold=bold, anchor="middle", tag=tag)

    # Stage nodes + symmetric external callouts (strictly 2+2 for 4 stages, 3+3 for 6 stages)
    side_cards = {"left": [], "right": []}
    for i, st in enumerate(stages):
        ang = angles[i]
        nx = cx + ring_r * math.cos(ang)
        ny = cy + ring_r * math.sin(ang)
        tone = st.get("tone", "neutral")
        fill = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["white"])
        stroke = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
        fg = _ink(fill)
        svg.circle(nx, ny, node_r, fill, stroke=stroke, sw=2.5, tag="sn")
        for j, (line, size, bold, tag) in enumerate(nodes[i]):
            ink = colors["accent"] if tag == "sb" and fill == colors["white"] else fg
            svg.text(nx, ny + (j - (len(nodes[i]) - 1) / 2) * 20, line, size, ink, bold=bold, anchor="middle", tag=tag)

        if cards[i]:
            dlines = cards[i]
            ch = len(dlines) * 20 + 22
            # Right half + top (12 o'clock) on right; left half + bottom (6 o'clock) on left for exact symmetry
            on_right = 2 * i < n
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
        ring_reach = max(ring_r, node_r + ring_r * max(abs(math.cos(a)) for a in angles))
        side_avail = W / 2 - ring_reach
        # Anchor external callout cards comfortably near the ring (compact radial leader instead of 260px stretched hairlines)
        inset_pad = max(0.0, min(side_avail - card_w - 28.0, (side_avail - card_w) * 0.55)) if side_avail > card_w + 34.0 else 0.0
        for c in side_list:
            on_right = c["on_right"]
            card_x = (W - card_w - inset_pad) if on_right else inset_pad
            card_y = c["y"]
            ch = c["ch"]
            card_rx = 0 if colors.get("card_radius") == 0 else min(6, int(colors.get("card_radius") or 6))
            svg.rect(card_x, card_y, card_w, ch, colors["white"], stroke=colors["rule"], sw=1.2, rx=card_rx, tag="sc")
            bar_x = card_x if on_right else card_x + card_w - 4
            svg.rect(bar_x, card_y, 4, ch, c["stroke"], rx=0, tag="scb")
            lx1 = c["nx"] + (node_r + 2 if on_right else -(node_r + 2))
            lx2 = card_x if on_right else card_x + card_w
            # Defer any vertical shift until outside the ring envelope.
            endpoint = card_y + ch / 2
            if abs(endpoint - c["ny"]) > .1:
                turn = lx2 + (-clearance / 2 if on_right else clearance / 2)
                svg.line(lx1, c["ny"], turn, c["ny"], colors["line"], sw=1.5, dash="4,3", tag="sl")
                lx1 = turn
            svg.line(lx1, c["ny"], lx2, endpoint, colors["line"], sw=1.5, dash="4,3", tag="sl")
            dty = card_y + ch / 2 - (len(c["dlines"]) - 1) * 10
            text_ink = colors.get("ink") or colors["dark"]
            for l in c["dlines"]:
                svg.text(card_x + 14, dty, l, 14, text_ink, tag="sdt")
                dty += 20
    svg._grow(H)
    return svg.markup(bottom_pad=6)


# ============================================================================
# 9. quadrant_matrix (2x2 决策象限图: 双轴 + 4 象限 + 坐标定位点与防碰撞标注)
# ============================================================================

def _shape_measure():
    """A short-lived cache of the larger of the SVG and DrawingML text estimates."""
    from functools import lru_cache
    from presentation_ui_diagrams import _track_measure

    native = _track_measure()

    @lru_cache(maxsize=512)
    def span(text, size, bold=False):
        return max(text_width(text, size, bold), native(text, size, bold)) if text else 0.0

    return span


def _shape_rows(value, size, room, measure, where, bold=False, *, alternatives=False, all_breaks=False):
    """One or two whole lines. Keep the original characters and explicit breaks.

    When fitting a point label the shorter two-row box can avoid a neighbouring
    disk even if a single line fits across the entire quadrant.
    """
    from presentation_ui_diagrams import _FORK_QUANTITY
    from text_measure import _protected_units

    s = str(value).strip() if value is not None else ""
    if not s:
        raise TemplateInputError(f"{where}: nonempty text is required")
    parts = tuple(line.strip() for line in s.splitlines() if line.strip())
    choices = []
    if len(parts) <= 2 and all(measure(line, size, bold) <= room for line in parts):
        choices.append(parts)
        if not alternatives or len(parts) > 1:
            return choices
    if len(parts) == 1 and text_width("".join(s.split()), size, bold) <= 2 * room:
        # Map normalized units back to the source, without rewriting spaces
        # inside a numeric expression or at a retained word boundary.
        offsets = [i for i, ch in enumerate(s) if not ch.isspace()]
        protected = [m.span() for m in _FORK_QUANTITY.finditer(s)]
        valid = []
        pos = 0
        for unit in _protected_units(s)[:-1]:
            pos += len("".join(unit.split()))
            cut = offsets[pos]
            if any(a < cut < b for a, b in protected):
                continue
            pair = s[:cut].rstrip(), s[cut:]
            widest = max(measure(line, size, bold) for line in pair)
            if widest <= room:
                valid.append((min(pos, len(offsets) - pos) == 1, widest, cut, pair))
        if valid:
            if all_breaks:
                return choices + [pair for *_, pair in sorted(valid)]
            choices.append(min(valid)[-1])
    if not choices:
        raise TemplateInputError(f"{where}: {s!r} needs more than 2 line(s) at {size}px within {int(room)}px")
    return choices


class _QuadrantLabel(NamedTuple):
    x: float
    y: float
    anchor: str
    lines: tuple[str, ...]
    box: tuple[float, float, float, float]


def _quadrant_labels(rect, title, indices, points, measure, where):
    """Place labels in their own quadrant while treating every disk as a fixed obstacle."""
    qx, qy, qw, qh, tx, ty, anchor = rect
    left, right, top, bottom = qx + 3, qx + qw - 3, qy + 3, qy + qh - 3
    options = {}

    def offer(i, x, y, anc, lines, span):
        lo = x - span * {"start": 0, "middle": .5, "end": 1}[anc]
        hi = lo + span
        # The SVG writer centers 14px text at y. The converter puts the
        # baseline 0.35em below y, then reserves [-0.85, +0.35] em around it.
        up, down = y - 7, y + 9.8 + (len(lines) - 1) * 20
        if lo < left - 1e-6 or hi > right + 1e-6 or up < top or down > bottom:
            return
        for px, py, radius in points:
            gap = math.hypot(max(0, lo - px, px - hi), max(0, up - py, py - down))
            if gap < radius + 3:
                return
        options[i].append(_QuadrantLabel(x, y, anc, lines, (lo, up, hi, down)))

    if title:
        text = str(title).strip()
        span = measure(text, 14, True)
        if "\n" in text or span > right - left:
            raise TemplateInputError(f"{where}: quadrant title cannot fit {qw:.1f}px")
        options[-1] = []
        for x, anc in ((tx, anchor), ((left + right) / 2, "middle"), (left + 4, "start"), (right - 4, "end")):
            offer(-1, x, ty, anc, (text,), span)
    for i, item in indices:
        x, y, r = points[i]
        bold = item.get("tone", "neutral") != "neutral"
        options[i] = []
        for rows in _shape_rows(item["label"], 14, right - left, measure, f"{where}.items[{i}].label",
                                bold, alternatives=True):
            span = max(measure(line, 14, bold) for line in rows)
            extra = 20 * (len(rows) - 1)
            mid_y = min(bottom - 9.8 - extra, max(top + 7, y - extra / 2))
            offer(i, x + r + 8, mid_y, "start", rows, span)
            offer(i, x - r - 8, mid_y, "end", rows, span)
            # Keep the point under/above its label even when close to the edge.
            cx = min(right - span / 2, max(left + span / 2, x))
            offer(i, cx, y - r - 15 - extra, "middle", rows, span)
            offer(i, cx, y + r + 14, "middle", rows, span)

    # Four independent small constraint problems. Forward checking prevents
    # early labels from taking the only location available to a later label.
    remaining = 4096

    def fit(pending, placed):
        nonlocal remaining
        if not pending:
            return placed
        if not remaining or not all(pending.values()):
            return None
        remaining -= 1
        i = min(pending, key=lambda k: (len(pending[k]), k))
        for candidate in pending[i]:
            x0, y0, x1, y1 = candidate.box

            def clear(other):
                a, b, c, d = other.box
                return max(a - x1, x0 - c, b - y1, y0 - d) >= 3

            rest = {k: [t for t in v if clear(t)] for k, v in pending.items() if k != i}
            result = fit(rest, {**placed, i: candidate})
            if result is not None:
                return result
        return None

    chosen = fit(options, {})
    if chosen is None:
        why = "bounded label search exhausted" if not remaining else "fixed markers or other labels in the way"
        raise TemplateInputError(f"{where}: labels cannot fit inside their quadrant ({why})")
    return chosen


def quadrant_matrix_svg(spec, colors, where="quadrant_matrix"):
    xa = spec.get("x_axis") or {}
    ya = spec.get("y_axis") or {}
    if not isinstance(xa, dict) or not isinstance(ya, dict) or not xa.get("label") or not ya.get("label"):
        raise TemplateInputError(f"{where}: x_axis.label and y_axis.label are required")
    quads = spec.get("quadrants") or {}
    items = _items(spec, "items", 2, 14, where)
    W = _width(spec)
    svg = _Svg(W, spec.get("_prefix", "qm"))
    measure = _shape_measure()

    # Preserve the original plot where it fits. In a narrow slot the two x
    # extremes need their own baseline, and both axis titles retain their type.
    yls = _shape_rows(ya["label"], 16, 100, measure, f"{where}.y_axis.label", True)[0]
    left_req = max(*(measure(str(ya.get(k) or ""), 14) + 18 for k in ("low", "high")),
                   *(measure(s, 16, True) + 22 for s in yls))
    px = max(120, left_req)
    py = 28.0
    pw = W - px - 60
    xlo, xhi = (measure(str(xa.get(k) or ""), 14) for k in ("low", "high"))
    xspan = measure(str(xa["label"]), 16, True)
    title_w = max((measure(str(t), 14, True) for t in quads.values() if t), default=0)
    if pw < max(xlo + xhi + 22, xspan + 6, 2 * (title_w + 28)):
        # The x arrow extends 22px beyond the plot. Keep an 8px outer margin.
        px, pw = left_req, W - left_req - 30
    separate = max(xlo, xhi) + xspan / 2 + 14 > pw / 2
    xgap = 49 if separate else 34
    room = float(spec.get("_max_height", 466))
    ph = min(380.0, math.floor(room - py - xgap - 23))
    if pw < max(xlo + xhi + 22, xspan + 6, 64) or ph < 96:
        raise TemplateInputError(f"{where}: insufficient space for the two axes and their labels")
    mx, my = px + pw / 2, py + ph / 2
    focus_q = spec.get("focus_quadrant", "top_right")
    q_rects = {
        "top_left": (px, py, pw / 2, ph / 2, px + 14, py + 22, "start"),
        "top_right": (mx, py, pw / 2, ph / 2, px + pw - 14, py + 22, "end"),
        "bottom_left": (px, my, pw / 2, ph / 2, px + 14, py + ph - 16, "start"),
        "bottom_right": (mx, my, pw / 2, ph / 2, px + pw - 14, py + ph - 16, "end"),
    }

    points = []
    by_quadrant = {key: [] for key in q_rects}
    for i, it in enumerate(items):
        if not it.get("label"):
            raise TemplateInputError(f"{where}: items[{i}].label is required")
        xv, yv = it.get("x"), it.get("y")
        if not all(type(v) in (int, float) and 0 <= v <= 100 for v in (xv, yv)):
            raise TemplateInputError(f"{where}: items[{i}] requires numeric x, y in [0, 100]")
        ix = px + 24 + (xv / 100.0) * (pw - 48)
        iy = py + ph - 24 - (yv / 100.0) * (ph - 48)
        radius = {"sm": 8, "md": 11, "lg": 14}.get(it.get("size", "md"), 11)
        for j, (x, y, r) in enumerate(points):
            if math.hypot(x - ix, y - iy) < r + radius + 3:
                raise TemplateInputError(f"{where}: markers for items[{i}] and items[{j}] cannot fit without overlap")
        points.append((ix, iy, radius))
        key = ("top_" if yv >= 50 else "bottom_") + ("right" if xv >= 50 else "left")
        by_quadrant[key].append((i, it))

    labels = {}
    for qk, rect in q_rects.items():
        qx, qy, qw, qh = rect[:4]
        selected = _quadrant_labels(rect, quads.get(qk), by_quadrant[qk], points, measure, f"{where}.{qk}")
        bg = "#EEF5FC" if qk == focus_q else ("#FAFBFB" if qk in {"top_left", "bottom_right"} else colors["white"])
        svg.rect(qx, qy, qw, qh, bg, stroke=colors["rule"], sw=1, rx=0, tag="qb")
        if -1 in selected:
            title = selected.pop(-1)
            svg.text(title.x, title.y, title.lines[0], 14, colors["accent"] if qk == focus_q else colors["soft"],
                     bold=True, anchor=title.anchor, tag="ql")
        labels.update(selected)

    # Axes with arrowheads
    svg.line(px, my, px + pw, my, colors["line"], sw=1.5, dash="5 4", tag="mx")
    svg.line(mx, py, mx, py + ph, colors["line"], sw=1.5, dash="5 4", tag="my")
    svg.line(px, py + ph, px + pw + 18, py + ph, colors["dark"], sw=2.2, tag="ax")
    _arrow_tip(svg, px + pw + 22, py + ph, "right", colors["dark"], size=7)
    svg.line(px, py + ph, px, py - 14, colors["dark"], sw=2.2, tag="ay")
    _arrow_tip(svg, px, py - 18, "up", colors["dark"], size=7)

    # Axis labels
    svg.text(mx, py + ph + xgap, xa["label"], 16, colors["ink"], bold=True, anchor="middle", tag="xl")
    if xa.get("low"):
        svg.text(px + 8, py + ph + 24, xa["low"], 14, colors["muted"], tag="xlo")
    if xa.get("high"):
        svg.text(px + pw - 8, py + ph + 24, xa["high"], 14, colors["muted"], anchor="end", tag="xhi")
    yty = my - (len(yls) - 1) * 11
    for line in yls:
        svg.text(px - 18, yty, line, 16, colors["ink"], bold=True, anchor="end", tag="yl")
        yty += 22
    if ya.get("high"):
        svg.text(px - 14, py + 12, ya["high"], 14, colors["muted"], anchor="end", tag="yhi")
    if ya.get("low"):
        svg.text(px - 14, py + ph - 12, ya["low"], 14, colors["muted"], anchor="end", tag="ylo")

    for i, it in enumerate(items):
        ix, iy, radius = points[i]
        tone = it.get("tone", "neutral")
        col = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
        svg.circle(ix, iy, radius, col, stroke=colors["white"], sw=2, tag="pt")
        label = labels[i]
        for row, line in enumerate(label.lines):
            svg.text(label.x, label.y + 20 * row, line, 14, col if tone != "neutral" else colors["ink"],
                     bold=(tone != "neutral"), anchor=label.anchor, tag="pl")
    return svg.markup(bottom_pad=12)


# ============================================================================
# 10. workstream_roadmap (工作流季度/阶段路线图: 条线 × 季度/阶段跨列条 + 闸门 + 当前期高亮)
# ============================================================================

def workstream_roadmap_svg(spec, colors, where="workstream_roadmap"):
    target = joint_height(spec, where)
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
            if type(sc) not in (int, float) or type(sp) not in (int, float) or sp <= 0:
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}] requires valid start_col and positive span")
            sc_f, sp_f = float(sc), float(sp)
            if not math.isfinite(sc_f + sp_f) or sc_f < 0 or sc_f + sp_f > n_p + 1e-6:
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}] span [{sc_f}, {sc_f + sp_f}] exceeds 0..{n_p}")
            if sp_f * col_w < 48:
                raise TemplateInputError(f"{where}: workstreams[{wi}].items[{ii}].span is too narrow for its bar")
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
        if owner:
            wrap(owner, 14, stream_w - 24, 1, f"{where}.workstreams[{wi}].owner")
        min_text_h = len(n_lines) * 20 + (20 if owner else 0) + 20
        lane_h = max(min_text_h, lane_pad * 2 + len(tracks) * bar_h + max(0, len(tracks) - 1) * bar_gap)
        lanes_layout.append((ws, n_lines, owner, tracks, lane_h))

    gates = spec.get("gates") or []
    gate_h = 54.0 if gates else 0.0
    wrap(spec.get("stream_header", "工作流 / 条线"), 15, stream_w - 24, 1, f"{where}.stream_header", bold=True)
    if gates:
        wrap(spec.get("gate_header", "阶段闸门"), 14, stream_w - 24, 1, f"{where}.gate_header", bold=True)
    if target:
        # 20px baselines and 5px edge padding for the name/owner stack.
        # Parallel deliveries retain the full bar height and inter-track gap.
        bands = [(1, hdr_h, math.ceil(1.4 * 15) + 10),
                 (int(bool(gates)), gate_h, math.ceil(38 + 0.7 * 14) + 2)]
        for _, n_lines, owner, tracks, lane_h in lanes_layout:
            text_h = 20 * (len(n_lines) + bool(owner)) + 10
            tracks_h = len(tracks) * (bar_h + bar_gap) - bar_gap + 14
            bands.append((1, lane_h, max(text_h, tracks_h)))
        hdr_h, gate_h, *heights = _fit_bands(bands, target - 8, where)
        lanes_layout = [(ws, names, owner, tracks, height)
                        for (ws, names, owner, tracks, _), height in zip(lanes_layout, heights)]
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
        top_inset = lane_pad
        if target:
            top_inset = min(lane_pad, (lane_h - len(tracks) * (bar_h + bar_gap) + bar_gap) / 2)
        for ti, tr in enumerate(tracks):
            by = y + top_inset + ti * (bar_h + bar_gap)
            for sc_f, ec_f, it in tr:
                bx = plot_x + sc_f * col_w + 6
                bw = (ec_f - sc_f) * col_w - 12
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
        gate_spans = []
        for gi, g in enumerate(gates):
            if not isinstance(g, dict) or not g.get("label"):
                raise TemplateInputError(f"{where}: gates[{gi}] requires col and label")
            gc = g.get("col")
            if type(gc) not in (int, float) or not 0 <= gc <= n_p:
                raise TemplateInputError(f"{where}: gates[{gi}].col must be within 0..{n_p}")
            gx = min(max(plot_x + 48.0, plot_x + gc * col_w), W - 48.0)
            gtone = g.get("tone", "focus")
            gcol = colors["risk"] if gtone == "risk" else (colors["accent"] if gtone == "focus" else colors["dark"])
            dy = y + 16.0
            _poly(svg, [(gx, dy - 8), (gx + 8, dy), (gx, dy + 8), (gx - 8, dy)], gcol, tag="gd")
            wrap(g["label"], 14, col_w * 0.95, 1, f"{where}.gates[{gi}].label", bold=True)
            half = max(8, text_width(g["label"], 14, True) / 2) + 2
            if (gx - half < plot_x or gx + half > W or
                    any(left < gx + half and right > gx - half for left, right in gate_spans)):
                raise TemplateInputError(f"{where}: gates[{gi}].label needs more horizontal room")
            gate_spans.append((gx - half, gx + half))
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
    slot_h = float(spec.get("max_height") or spec.get("_slot_height") or 0.0)
    compact_slot = bool(spec.get("compact")) or ((not two_rows) and 0.0 < slot_h < 250.0)
    chev_h = 66.0 if two_rows else (54.0 if (compact_slot and (slot_h == 0.0 or slot_h < 210.0)) else (62.0 if compact_slot else 72.0))
    has_cards = any(st.get("items") or st.get("metric") for st in stages)
    y_cursor = 0.0
    global_idx = 0

    for r_idx, row_stages in enumerate(row_splits):
        rn = len(row_stages)
        r_seg_w = (W - gap * (rn - 1)) / rn
        card_plans = []
        # Content-driven detail card floor (eliminates 70% empty gray box waste on 1-line stages!)
        max_card_h = 56.0 if two_rows else (46.0 if compact_slot else 58.0)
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
            pad_v = 8 if compact_slot else 12
            row_step = 18 if compact_slot else 19
            box_pad = 8 if compact_slot else 10
            box_gap = 5 if compact_slot else 7
            need_h = pad_v + sum(len(il) * row_step + box_pad + box_gap for il in items) + (32 if metric else 0) + (pad_v - box_gap if items else 6)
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
                cy0 = y_cursor + chev_h + (8.0 if compact_slot else 10.0)
                card_bg = colors["white"] if tone in {"focus", "recommend", "risk"} else colors["surface"]
                svg.rect(x0, cy0, r_seg_w, max_card_h, card_bg, stroke=stroke, sw=1.5 if tone != "neutral" else 1, rx=6, tag="cd")
                iy = cy0 + (8.0 if compact_slot else 12.0)
                row_step = 18 if compact_slot else 19
                box_pad = 8 if compact_slot else 10
                box_gap = 5 if compact_slot else 7
                for il in items:
                    bh = len(il) * row_step + box_pad
                    svg.rect(x0 + 8, iy, r_seg_w - 16, bh, colors["surface"] if card_bg == colors["white"] else colors["white"],
                             stroke=colors["rule"], sw=1, rx=4, tag="ci")
                    lty = iy + bh / 2 - (len(il) - 1) * (row_step / 2.0)
                    for ln in il:
                        svg.text(x0 + r_seg_w / 2, lty, ln, 13.5 if two_rows else 14, colors["dark"], anchor="middle", tag="cit")
                        lty += row_step
                    iy += bh + box_gap
                if metric:
                    my = cy0 + max_card_h - 30.0
                    mbg = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk_soft"] if tone == "risk" else colors["dark"])
                    mfg = _ink(mbg) if tone != "risk" else colors["risk"]
                    svg.rect(x0 + 8, my, r_seg_w - 16, 24, mbg, rx=4, tag="cm")
                    svg.text(x0 + r_seg_w / 2, my + 12, metric, 13.5 if two_rows else 14, mfg, bold=True, anchor="middle", tag="cmt")
        y_cursor += chev_h + (max_card_h + (16.0 if compact_slot else 22.0) if has_cards else 16.0)
    return svg.markup(bottom_pad=8)


# ============================================================================
# 12. funnel_flow (漏斗转化图: 比例梯形 + 自动步进转化率 + 最大流失标注)
# ============================================================================

def funnel_flow_svg(spec, colors, where="funnel_flow"):
    """Solve stage and annotation widths together before emitting any SVG."""
    from functools import lru_cache
    from presentation_ui_diagrams import _track_measure

    stages = _items(spec, "stages", 3, 8, where)
    W = _width(spec, min_w=380)
    vals, labels, values, notes = [], [], [], []
    for i, st in enumerate(stages):
        label = str(st.get("label") or "").strip()
        if not label:
            raise TemplateInputError(f"{where}: stages[{i}].label is required")
        v = st.get("value")
        if (not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0
                or (isinstance(v, float) and not math.isfinite(v))):
            raise TemplateInputError(f"{where}: stages[{i}].value must be a positive finite number")
        vals.append(v)
        labels.append(label)
        amount = f"{int(v):,}" if isinstance(v, int) or v.is_integer() else f"{v:,}"
        values.append(amount + str(st.get("unit", spec.get("unit", ""))))
        notes.append(str(st["note"]).strip() if st.get("note") is not None else "")
    if any(b > a for a, b in zip(vals, vals[1:])):
        raise TemplateInputError(f"{where}: funnel stage values must be non-increasing from top to bottom")

    measure = _track_measure()
    n = len(stages)
    limit = math.floor(spec["_max_height"]) if spec.get("_max_height") is not None else math.inf
    line_h = 22.0
    gap_y = 6.0
    compact = W < 620
    rates = [""] + [f"转化 {b / a * 100:.1f}%" if spec.get("show_rates", True) else ""
                    for a, b in zip(vals, vals[1:])]
    overall = f"{spec.get('overall_label', '端到端总转化')}：{vals[-1] / vals[0] * 100:.1f}%"

    @lru_cache(maxsize=512)
    def width(text, size, bold=False):
        # Use the larger of the line breaker's estimate and native text advance.
        return max(text_width(text, size, bold), measure(text, size, bold)) if text else 0.0

    @lru_cache(maxsize=512)
    def lines(text, size, room, field, bold=False):
        if not text:
            return []
        if "\n" not in text and width(text, size, bold) <= room:
            return [text]
        # wrap() allows punctuation overhang. Trapezoid edges and the canvas
        # boundary do not, so verify every final line against the real room.
        result = wrap(text, size, room, len(text), field, bold=bold)
        if any(width(line, size, bold) > room for line in result):
            raise TemplateInputError(f"{field}: text exceeds available funnel width")
        return result

    header = lines(overall, 15, W - 12, f"{where}.overall_label", True)
    top_y = 36.0 + (len(header) - 1) * line_h
    available_h = limit - top_y - gap_y * (n - 1) - 8
    min_ratio = .42 if compact else .34
    ratios = [min_ratio + (1 - min_ratio) * (v / vals[0]) for v in vals]
    bases = ratios[1:] + [max(.28, ratios[-1] * .84)]
    # Values are indivisible. Reserve the true lower base, even on the last
    # narrow stage. Outside annotations never reduce this minimum.
    min_funnel = max((width(v, 14) + 12) / base for v, base in zip(values, bases))
    min_side = max(width(rate, 15, True) for rate in rates)
    want_side = max(min_side, max(width(note, 14) for note in notes))
    connector = (16.0 if compact else 28.0) if want_side else 0.0
    usable = W - connector - 12
    preferred = W * ((.60 if compact else .56) if want_side else .68)
    max_side = min(want_side, usable - min_funnel)
    # Search at half a 14px glyph pitch, also retaining both exact boundaries.
    # Rank by required height, line count, then departure from the usual silhouette.
    sides = {min_side, max_side}
    if max_side > min_side:
        sides.update(range(math.ceil(min_side), math.ceil(max_side), 7))
    best = None
    failed = f"{where}: insufficient funnel width for stage values and notes"
    min_height = math.inf
    for side in sorted(sides):
        if side < min_side or side <= 0 < want_side or side > max_side:
            continue
        for funnel_w in sorted({min(preferred, usable - side), usable - side}):
            if funnel_w < min_funnel:
                continue
            plan = []
            try:
                for i, (label, value, note, base) in enumerate(zip(labels, values, notes, bases)):
                    field = f"{where}.stages[{i}]"
                    inside = funnel_w * base - 12
                    joined = f"{label}  {value}"
                    if "\n" not in joined and width(joined, 15, True) <= inside:
                        main = [(joined, 15, True, "st")]
                    else:
                        main = [(s, 14, True, "st") for s in lines(label, 14, inside, field + ".label", True)]
                        main.append((value, 14, False, "sv"))
                    annotation = lines(note, 14, side, field + ".note")
                    rows = max(len(main), len(annotation) + bool(rates[i]))
                    plan.append((main, annotation, rows))
            except TemplateInputError as exc:
                failed = str(exc)
                continue
            # At 20px leading even adjacent 15px text boxes have 2px
            # separation. Tighten only the gaps, never the font or content.
            needed = 20 * sum(row[2] for row in plan) + n * 6
            min_height = min(min_height, needed)
            if needed > available_h:
                continue
            score = (needed, sum(len(a) + len(b) for a, b, _ in plan),
                     abs(funnel_w - preferred), side)
            if best is None or score < best[0]:
                best = (score, plan, funnel_w, side)
    if best is None:
        if min_height != math.inf:
            raise TemplateInputError(f"{where}: insufficient space for funnel stages and notes, need at least "
                                     f"{min_height + top_y + gap_y * (n - 1) + 8:g}px height, got {limit:g}px")
        raise TemplateInputError(failed)

    _, plan, funnel_w, side = best
    line_h = min(line_h, (available_h - n * 6) / sum(row[2] for row in plan))
    plan = [(a, b, rows * line_h + 6) for a, b, rows in plan]
    needed = sum(row[2] for row in plan)
    # Spread remaining space only up to the natural stage height.
    natural = 56.0 if n <= 5 else 48.0
    extra = sum(max(0, natural - height) for _, _, height in plan)
    stretch = max(0, min(1, (available_h - needed) / extra)) if extra else 0
    fcx = (W - connector - side) / 2
    right_x = fcx + funnel_w / 2 + connector
    svg = _Svg(W, spec.get("_prefix", "fn"))
    header_half = max(width(s, 15, True) for s in header) / 2 + 6
    header_x = min(W - header_half, max(header_half, fcx))
    for j, line in enumerate(header):
        svg.text(header_x, 16 + j * line_h, line, 15, colors["dark"], bold=True, anchor="middle", tag="ov")

    y0 = top_y
    for i, (main, annotation, height) in enumerate(plan):
        y1 = y0 + height + max(0, natural - height) * stretch
        ym = (y0 + y1) / 2
        tw, bw = funnel_w * ratios[i], funnel_w * bases[i]
        tone = stages[i].get("tone", "neutral")
        if tone in {"focus", "recommend"}:
            fill = colors["accent"]
        elif tone == "risk":
            fill = colors["risk"]
        else:
            shades = [colors["dark"], "#495661", "#64727E", "#8794A0", "#ABB5BE", "#CBD3DA"]
            fill = shades[min(i, len(shades) - 1)]
        pts = [(fcx - tw / 2, y0), (fcx + tw / 2, y0), (fcx + bw / 2, y1), (fcx - bw / 2, y1)]
        _poly(svg, pts, fill, tag="trp")
        for j, (line, size, bold, tag) in enumerate(main):
            y = ym + (j - (len(main) - 1) / 2) * line_h
            svg.text(fcx, y, line, size, _ink(fill), bold=bold, anchor="middle", tag=tag)
        if annotation or rates[i]:
            color = fill if tone in {"focus", "recommend", "risk"} else colors["dark"]
            edge_x = fcx + (tw + bw) / 4
            svg.line(edge_x + 4, ym, right_x - 8, ym, color if tone != "neutral" else colors["line"], sw=1.5, tag="rl")
            svg.circle(right_x - 8, ym, 3, color, tag="rd")
            y = ym - (len(annotation) + bool(rates[i]) - 1) * line_h / 2
            if rates[i]:
                svg.text(right_x, y, rates[i], 15, color, bold=True, tag="rr")
                y += line_h
            for line in annotation:
                svg.text(right_x, y, line, 14, colors["muted"], tag="rn")
                y += line_h
        y0 = y1 + gap_y
    return svg.markup(bottom_pad=8)


# ============================================================================
# 13. venn_overlap (2-3 圈交集定位图: 半透明叠合圆 + 独立区与核心交集标注)
# ============================================================================

def _venn_lobe(rows, desired, center, circles, radius, badge):
    """Intersect legal center intervals for all four corners of every text line.

    The farthest vertical edge constrains containment in the parent disk.
    The closest vertical edge constrains exclusion from each other disk.
    Work in the original lobe so labels cannot silently switch sets.
    """
    px, py = center
    tx, ty = desired
    bx, by, bw, bh = badge
    best = None
    # Search vertical translations in order of increasing displacement. Each
    # trial solves the horizontal displacement in closed form, without scaling.
    for offset in range(math.ceil(2 * radius) + 1):
        if best and offset * offset >= best[0]:
            break
        for y in ((ty,) if not offset else (ty - offset, ty + offset)):
            lo, hi = px - radius, px + radius
            for _, size, _, dy, width in rows:
                a, b = y + dy - .5 * size, y + dy + .7 * size
                sq = (radius - 3) ** 2 - max(abs(a - py), abs(b - py)) ** 2
                if sq <= 0:
                    break
                reach = math.sqrt(sq) - width / 2
                lo, hi = max(lo, px - reach), min(hi, px + reach)
                for cx, cy in circles:
                    if cx == px:
                        continue
                    sq = (radius + 3) ** 2 - max(0, a - cy, cy - b) ** 2
                    if sq > 0:
                        avoid = math.sqrt(sq) + width / 2
                        if cx < px:
                            lo = max(lo, cx + avoid)
                        else:
                            hi = min(hi, cx - avoid)
                if a < by + bh / 2 + 4 and b > by - bh / 2 - 4:
                    if px == bx:
                        break
                    avoid = (bw + width) / 2 + 4
                    if px < bx:
                        hi = min(hi, bx - avoid)
                    else:
                        lo = max(lo, bx + avoid)
                if lo > hi:
                    break
            else:
                x = min(hi, max(lo, tx))
                option = (x - tx) ** 2 + offset ** 2, x, y
                if best is None or option < best:
                    best = option
    return best


def venn_overlap_svg(spec, colors, where="venn_overlap"):
    from itertools import product

    sets = _items(spec, "sets", 2, 3, where)
    inter = spec.get("intersection")
    if not isinstance(inter, dict) or not inter.get("label"):
        raise TemplateInputError(f"{where}: intersection requires label")
    W = _width(spec)
    n = len(sets)
    svg = _Svg(W, spec.get("_prefix", "vn"))
    measure = _shape_measure()
    cx = W / 2
    limit = float(spec.get("_max_height", 480))
    # Preserve the original centers and circle ratios. Only use a larger disk
    # when a text group actually needs more room in its own exclusive lobe.
    if n == 2:
        natural = min(155.0, W * .16)
        cap = min((W - 6) / 3.32, (limit - 38) / 2)
    else:
        natural = min(134.0, W * .14)
        cap = min((W - 6) / 3.36, (limit - 36) / 3.02)
    if cap < 20:
        raise TemplateInputError(f"{where}: insufficient space to label the sets")

    def fields(s, size, bold, key):
        return _shape_rows(s, size, 2 * cap - 6, measure, f"{where}.{key}", bold, alternatives=True)

    def groups(i, st):
        items = st.get("items") if st.get("items") is not None else []
        if not isinstance(items, list) or len(items) > 2:
            raise TemplateInputError(f"{where}.sets[{i}].items: cannot fit more than two item labels per set")
        head = fields(st.get("label"), 16, True, f"sets[{i}].label")
        others = [fields(text, 14, False, f"sets[{i}].items[{j}]") for j, text in enumerate(items)]
        layouts = []
        for title, *details in product(head, *others):
            height = len(title) * 21 + sum(len(part) * 19 for part in details)
            y = 10 - height / 2
            lines = []
            for j, part in enumerate([title, *details]):
                size, tag = (14, "vi") if j else (16, "vl")
                for line in part:
                    lines.append((line, size, tag, y, measure(line, size, not j)))
                    y += 19 if j else 21
            layouts.append(lines)
        return sorted(layouts, key=len)

    alternatives = [groups(i, st) for i, st in enumerate(sets)]
    heads = fields(inter["label"], 15, True, "intersection.label")
    details = fields(inter["detail"], 14, False, "intersection.detail") if inter.get("detail") else [()]
    best = None
    for r in sorted({min(natural, cap), cap}):
        if n == 2:
            dx, cy = r * .66, r + 18
            centers = [(cx - dx, cy), (cx + dx, cy)]
            target = [(cx - dx - r * .30, cy), (cx + dx + r * .30, cy)]
            iy = cy
        else:
            dx, top = r * .68, r + 16
            bot = top + r * 1.02
            centers = [(cx, top), (cx - dx, bot), (cx + dx, bot)]
            target = [(cx, top - r * .30), (cx - dx - r * .28, bot + r * .22),
                      (cx + dx + r * .28, bot + r * .22)]
            iy = top + r * .66
        for ilbl, idet in product(heads, details):
            pw = max(max(measure(t, 15, True) for t in ilbl), max((measure(t, 14) for t in idet), default=0)) + 26
            ph = len(ilbl) * 20 + len(idet) * 18 + 18 + max(0, len(idet) - 1)
            if pw > W - 8 or ph > 2 * r:
                continue
            layout = []
            moves = []
            for center, pos, choices in zip(centers, target, alternatives):
                for lines in choices:
                    place = _venn_lobe(lines, pos, center, centers, r, (cx, iy, pw, ph))
                    if place:
                        moves.append(place[0])
                        layout.append((place[1], place[2], lines))
                        break
                else:
                    break
            else:
                count = sum(len(rows) for x, y, rows in layout) + len(ilbl) + len(idet)
                key = count, abs(r - natural), sum(moves)
                if best is None or key < best[0]:
                    best = key, r, centers, layout, iy, pw, ph, ilbl, idet
    if best is None:
        raise TemplateInputError(f"{where}: set labels cannot fit in their exclusive lobes without touching the intersection")
    _, r, centers, layout, iy, pw, ph, ilbl, idet = best
    default_fills = [colors["dark"], "#707E8A", colors["accent"]]
    for i, (st, (x, y)) in enumerate(zip(sets, centers)):
        tone = st.get("tone", "neutral")
        col = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk"] if tone == "risk" else default_fills[i])
        svg.parts.append(
            f'<circle id="{svg._id("vc")}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
            f'fill="{col}" fill-opacity="0.14" stroke="{col}" stroke-width="2.2"/>'
        )
        svg._grow(y + r + 8)
    for st, (tx, ty, rows) in zip(sets, layout):
        tone = st.get("tone", "neutral")
        col = colors["accent"] if tone in {"focus", "recommend"} else (colors["risk"] if tone == "risk" else colors["ink"])
        for line, size, tag, dy, _ in rows:
            svg.text(tx, ty + dy, line, size, col if tag == "vl" else colors["muted"],
                     bold=tag == "vl", anchor="middle", tag=tag)
    it_tone = inter.get("tone", "focus")
    ibg = colors["accent"] if it_tone in {"focus", "recommend"} else (colors["risk"] if it_tone == "risk" else colors["dark"])
    ifg = _ink(ibg)
    svg.rect(cx - pw / 2, iy - ph / 2, pw, ph, ibg, rx=8, tag="ib")
    cur_y = iy - (ph - 18) / 2 + 10
    for ln in ilbl:
        svg.text(cx, cur_y, ln, 15, ifg, bold=True, anchor="middle", tag="il")
        cur_y += 20
    for ln in idet:
        svg.text(cx, cur_y, ln, 14, ifg, anchor="middle", tag="id")
        cur_y += 19
    return svg.markup(bottom_pad=12)


# ============================================================================
# 14. as_is_to_be (As-Is 现状基线 -> 干预动作与假设前提 -> To-Be 测算目标对比论证)
# ============================================================================

def _resolve_as_is_boundary_strip(spec, where):
    """Resolve optional neutral boundary/guardrail bottom strip (default off).

    Per 2026-12-22 user policy, adversarial counterargument/rebuttal wording is
    no longer hardcoded on audience slides. Authors may supply neutral
    `boundary_strip` (premise + guardrail) or legacy `rebuttal` (mode='none'
    suppresses it; default labels are neutral '关键边界：' / '兜底安排：').
    """
    reb = spec.get("rebuttal")
    if reb is not None:
        if not isinstance(reb, dict):
            raise TemplateInputError(f"{where}.rebuttal: expected mapping")
        if str(reb.get("mode") or "").strip().lower() == "none":
            return None
        if not reb.get("concern") or not reb.get("response"):
            raise TemplateInputError(f"{where}.rebuttal: concern and response must both be present")
        labels = reb.get("labels")
        l1 = str(labels[0]).strip() if isinstance(labels, (list, tuple)) and len(labels) >= 1 and str(labels[0]).strip() else "关键边界："
        l2 = str(labels[1]).strip() if isinstance(labels, (list, tuple)) and len(labels) >= 2 and str(labels[1]).strip() else "兜底安排："
        c_txt = _with_prefix(l1, reb["concern"], ("反方质疑：", "反方质疑:", "质疑：", "质疑:", "关键边界：", "边界："))
        r_txt = _with_prefix(l2, reb["response"], ("事实拆驳与兜底：", "事实拆驳：", "拆驳：", "拆驳:", "回应：", "回应:", "兜底安排：", "兜底："))
        return c_txt, r_txt
    bstrip = spec.get("boundary_strip")
    if isinstance(bstrip, dict):
        if str(bstrip.get("mode") or "").strip().lower() == "none":
            return None
        labels = bstrip.get("labels")
        l1 = str(labels[0]).strip() if isinstance(labels, (list, tuple)) and len(labels) >= 1 and str(labels[0]).strip() else "关键边界："
        l2 = str(labels[1]).strip() if isinstance(labels, (list, tuple)) and len(labels) >= 2 and str(labels[1]).strip() else "兜底安排："
        left_raw = str(bstrip.get("premise") or bstrip.get("concern") or bstrip.get("title") or "").strip()
        right_raw = str(bstrip.get("guardrail") or bstrip.get("response") or bstrip.get("text") or "").strip()
        if not left_raw or not right_raw:
            raise TemplateInputError(f"{where}.boundary_strip: premise/title and guardrail/text must both be present")
        c_txt = _with_prefix(l1, left_raw, ("关键边界：", "关键边界:", "前提边界：", "前提边界:", "边界：", "边界:"))
        r_txt = _with_prefix(l2, right_raw, ("兜底安排：", "兜底安排:", "兜底措施：", "兜底措施:", "兜底：", "兜底:"))
        return c_txt, r_txt
    return None


def _draw_as_is_boundary_strip(svg, W, ry, strip_h, half_w, c_lines, r_lines, colors, body, pitch):
    svg.rect(0, ry, W, strip_h, colors["surface"], stroke=colors["rule"], sw=1, rx=5, tag="rbg")
    svg.rect(0, ry, 5, strip_h, colors["dark"], rx=0, tag="rbar")
    if half_w is not None:
        svg.line(half_w, ry + 8, half_w, ry + strip_h - 8, colors["rule"], sw=1, tag="rdiv")
        for x, text, tag in ((18, c_lines, "rc"), (half_w + 16, r_lines, "rr")):
            for j, line in enumerate(text):
                y = ry + strip_h / 2 + (j - (len(text) - 1) / 2) * pitch
                svg.text(x, y, line, body, colors["ink"] if tag == "rc" else colors["dark"], bold=tag == "rc", tag=tag)
    else:
        y = ry + 14.0
        for line in c_lines:
            svg.text(16, y, line, body, colors["ink"], bold=True, tag="rc")
            y += pitch
        y += 2.0
        for line in r_lines:
            svg.text(16, y, line, body, colors["dark"], tag="rr")
            y += pitch


def _as_is_compact_stack_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair):
    """Vertical compact stacked variant (min_w=360px) so as_is_to_be co-places cleanly with decision_ask/charts."""
    svg = _Svg(W, spec.get("_prefix", "ab"))
    fs = 13.5 if W < 440 else 14.5
    pitch = 19.0 if W < 440 else 20.5
    l_title = str(as_is.get("title") or "As-Is · 现状基线").strip()
    r_title = str(to_be.get("title") or "To-Be · 测算目标").strip()
    tag_txt = str(to_be.get("tag") or "测算").strip()
    l_metric = str(as_is.get("metric") or "").strip()
    r_metric = str(to_be.get("metric") or "").strip()
    r_delta = str(to_be.get("delta") or "").strip()
    act_title = str(assump.get("actions_title") or "关键动作").strip()
    prm_title = str(assump.get("premises_title") or "前提边界").strip()

    y = 0.0
    # 1. Top As-Is Card
    l_pts = [wrap(p, fs, W - 38.0, 2, f"{where}.as_is.points[{i}]") for i, p in enumerate(as_is["points"])]
    l_hdr_h = 34.0
    l_body_h = 10.0 + sum(len(pl) * pitch + 6.0 for pl in l_pts) + 6.0
    l_h = l_hdr_h + l_body_h
    svg.rect(0, y, W, l_h, colors["surface"], stroke=colors["rule"], sw=1.2, rx=6, tag="lb")
    svg.rect(0, y, W, l_hdr_h, colors["dark"], rx=6, tag="lh")
    svg.rect(0, y + l_hdr_h - 6, W, 6, colors["dark"], rx=0, tag="lhs")
    svg.text(14, y + l_hdr_h / 2, l_title, fs + 0.5, _ink(colors["dark"]), bold=True, tag="lht")
    if l_metric:
        svg.text(W - 14, y + l_hdr_h / 2, l_metric, fs + 1.5, _ink(colors["dark"]), bold=True, anchor="end", tag="lmv")
    cy = y + l_hdr_h + 15.0
    for pl in l_pts:
        svg.circle(16, cy, 3.0, colors["risk"], tag="lpb")
        for ln in pl:
            svg.text(26, cy, ln, fs, colors["dark"], tag="lpt")
            cy += pitch
        cy += 6.0
    y += l_h

    # 2. Middle Transition Arrow + Compact Actions / Premises Strip
    y += 6.0
    mid_x = W / 2.0
    svg.line(mid_x, y, mid_x, y + 10.0, colors["accent"], sw=2.0, tag="cl")
    _arrow_tip(svg, mid_x, y + 14.0, "down", colors["accent"], size=5.5)
    y += 18.0

    act_text = f"{act_title}：{' · '.join(str(a).strip() for a in assump['actions'])}"
    prm_text = f"{prm_title}：{' · '.join(str(p).strip() for p in assump['premises'])}"
    a_lines = wrap(act_text, fs - 0.5, W - 28.0, 2, f"{where}.assumptions.actions")
    p_lines = wrap(prm_text, fs - 0.5, W - 28.0, 2, f"{where}.assumptions.premises")
    ah = len(a_lines) * (pitch - 1.5) + 12.0
    ph = len(p_lines) * (pitch - 1.5) + 12.0
    svg.rect(0, y, W, ah, colors["white"], stroke=colors["dark"], sw=1.2, rx=4, tag="ab")
    ty = y + 14.0
    for ln in a_lines:
        svg.text(12, ty, ln, fs - 0.5, colors["ink"], bold=True, tag="al")
        ty += pitch - 1.5
    y += ah + 6.0
    svg.rect(0, y, W, ph, _tint(colors["accent"], 0.93), stroke=colors["accent"], sw=1.2, dash="5 3", rx=4, tag="pb")
    ty = y + 14.0
    for ln in p_lines:
        svg.text(12, ty, ln, fs - 0.5, colors["accent"], tag="pl")
        ty += pitch - 1.5
    y += ph + 4.0
    svg.line(mid_x, y, mid_x, y + 10.0, colors["accent"], sw=2.0, tag="cr")
    _arrow_tip(svg, mid_x, y + 14.0, "down", colors["accent"], size=5.5)
    y += 18.0

    # 3. Bottom To-Be Card
    r_pts = [wrap(p, fs, W - 38.0, 2, f"{where}.to_be.points[{i}]") for i, p in enumerate(to_be["points"])]
    r_hdr_h = 34.0
    r_body_h = 10.0 + sum(len(pl) * pitch + 6.0 for pl in r_pts) + 6.0
    r_h = r_hdr_h + r_body_h
    svg.rect(0, y, W, r_h, colors["white"], stroke=colors["accent"], sw=1.6, rx=6, tag="rb")
    svg.rect(0, y, W, r_hdr_h, colors["accent"], rx=6, tag="rh")
    svg.rect(0, y + r_hdr_h - 6, W, 6, colors["accent"], rx=0, tag="rhs")
    svg.text(14, y + r_hdr_h / 2, r_title, fs + 0.5, _ink(colors["accent"]), bold=True, tag="rht")
    right_cursor = W - 12.0
    if r_delta:
        dw = text_width(r_delta, 12.5, True) + 14.0
        svg.rect(right_cursor - dw, y + 6.0, dw, 22.0, colors["white"], rx=4, tag="pill")
        svg.text(right_cursor - dw / 2.0, y + 17.0, r_delta, 12.5, colors["accent"], bold=True, anchor="middle", tag="pillt")
        right_cursor -= dw + 8.0
    elif tag_txt:
        tw = text_width(tag_txt, 12.0, True) + 12.0
        svg.rect(right_cursor - tw, y + 6.0, tw, 22.0, colors["white"], rx=4, tag="rtg")
        svg.text(right_cursor - tw / 2.0, y + 17.0, tag_txt, 12.0, colors["accent"], bold=True, anchor="middle", tag="rtgt")
        right_cursor -= tw + 8.0
    if r_metric:
        svg.text(right_cursor, y + r_hdr_h / 2, r_metric, fs + 1.5, _ink(colors["accent"]), bold=True, anchor="end", tag="rmv")
    cy = y + r_hdr_h + 15.0
    for pl in r_pts:
        svg.circle(16, cy, 3.0, colors["accent"], tag="rpb")
        for ln in pl:
            svg.text(26, cy, ln, fs, colors["dark"], tag="rpt")
            cy += pitch
        cy += 6.0
    y += r_h

    if bstrip_pair:
        c_txt, r_txt = bstrip_pair
        c_lines = wrap(c_txt, fs - 0.5, W - 28.0, 2, f"{where}.boundary.premise", bold=True)
        r_lines = wrap(r_txt, fs - 0.5, W - 28.0, 2, f"{where}.boundary.guardrail")
        strip_h = (len(c_lines) + len(r_lines)) * (pitch - 1.0) + 16.0
        _draw_as_is_boundary_strip(svg, W, y + 10.0, strip_h, None, c_lines, r_lines, colors, fs - 0.5, pitch - 1.0)
        y += 10.0 + strip_h
    return svg.markup(bottom_pad=8)


def _as_is_metric_delta_split_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair):
    """Executive KPI jump banner on top + 2-col As-Is/To-Be comparison + solid/dashed action/premise footer."""
    svg = _Svg(W, spec.get("_prefix", "ab"))
    fs, pitch = 15.0, 21.0
    l_title = str(as_is.get("title") or "As-Is · 现状基线").strip()
    r_title = str(to_be.get("title") or "To-Be · 测算目标").strip()
    tag_txt = str(to_be.get("tag") or "测算").strip()
    l_metric = str(as_is.get("metric") or "现状基线").strip()
    r_metric = str(to_be.get("metric") or "目标状态").strip()
    l_label = str(as_is.get("metric_label") or "").strip()
    r_label = str(to_be.get("metric_label") or "").strip()
    r_delta = str(to_be.get("delta") or "").strip()
    bridge_lbl = str(assump.get("bridge_label") or "预期跃迁").strip()
    act_title = str(assump.get("actions_title") or "关键干预动作").strip()
    prm_title = str(assump.get("premises_title") or "前提假设与边界").strip()

    # 1. Top Hero KPI Jump Banner
    hero_h = 92.0
    mid_w = min(210.0, max(130.0, W * 0.22))
    side_w = (W - mid_w - 24.0) / 2.0
    rx0 = side_w + mid_w + 24.0

    # Left As-Is Hero
    svg.rect(0, 0, side_w, hero_h, colors["surface"], stroke=colors["rule"], sw=1.2, rx=6, tag="lm")
    svg.rect(0, 0, side_w, 4.0, colors["dark"], rx=2, tag="lbar")
    svg.text(18, 22, l_title, 13.5, colors["muted"], bold=True, tag="lht")
    svg.text(18, 52, l_metric, 26.0, colors["ink"], bold=True, tag="lmv")
    if l_label:
        svg.text(18, 76, l_label, 13.0, colors["muted"], tag="lml")

    # Center Delta Chevron
    mx = side_w + 12.0
    _poly(svg, [(mx, 22), (mx + mid_w - 22, 22), (mx + mid_w, 46), (mx + mid_w - 22, 70), (mx, 70)], colors["accent"], tag="arw")
    center_main = r_delta or bridge_lbl
    svg.text(mx + (mid_w - 18) / 2.0, 46, center_main, 16.5, _ink(colors["accent"]), bold=True, anchor="middle", tag="pillt")
    if r_delta and bridge_lbl:
        svg.text(mx + mid_w / 2.0, 84, bridge_lbl, 12.5, colors["muted"], bold=True, anchor="middle", tag="arwt")

    # Right To-Be Hero
    svg.rect(rx0, 0, side_w, hero_h, _tint(colors["accent"], 0.93), stroke=colors["accent"], sw=1.6, rx=6, tag="rm")
    svg.rect(rx0, 0, side_w, 4.0, colors["accent"], rx=2, tag="rbar")
    svg.text(rx0 + 18, 22, r_title, 13.5, colors["accent"], bold=True, tag="rht")
    tw = text_width(tag_txt, 12.5, True) + 14.0
    svg.rect(rx0 + side_w - tw - 12, 11, tw, 21, colors["accent"], rx=4, tag="rtg")
    svg.text(rx0 + side_w - tw / 2 - 12, 21.5, tag_txt, 12.5, _ink(colors["accent"]), bold=True, anchor="middle", tag="rtgt")
    svg.text(rx0 + 18, 52, r_metric, 26.0, colors["accent"], bold=True, tag="rmv")
    if r_label:
        svg.text(rx0 + 18, 76, r_label, 13.0, colors["dark"], tag="rml")

    # 2. Middle 2-Column Points Comparison
    y = hero_h + 14.0
    col_gap = 18.0
    col_w = (W - col_gap) / 2.0
    l_pts = [wrap(p, fs, col_w - 42.0, 2, f"{where}.as_is.points[{i}]") for i, p in enumerate(as_is["points"])]
    r_pts = [wrap(p, fs, col_w - 42.0, 2, f"{where}.to_be.points[{i}]") for i, p in enumerate(to_be["points"])]
    l_ph = 14.0 + sum(len(pl) * pitch + 14.0 for pl in l_pts) + 6.0
    r_ph = 14.0 + sum(len(pl) * pitch + 14.0 for pl in r_pts) + 6.0
    mid_h = max(l_ph, r_ph, 92.0)

    for col_idx, (x0, pts, accent_c, bg_c, border_c, tag_p) in enumerate((
        (0.0, l_pts, colors["risk"], colors["surface"], colors["rule"], "l"),
        (col_w + col_gap, r_pts, colors["accent"], colors["white"], colors["accent"], "r"),
    )):
        svg.rect(x0, y, col_w, mid_h, bg_c, stroke=border_c, sw=1.1 if col_idx == 0 else 1.4, rx=6, tag=tag_p + "b")
        cy = y + 14.0
        for pl in pts:
            bh = len(pl) * pitch + 10.0
            svg.rect(x0 + 12, cy, col_w - 24, bh, colors["white"] if col_idx == 0 else colors["surface"], stroke=colors["rule"], sw=0.8, rx=4, tag=tag_p + "p")
            svg.rect(x0 + 12, cy, 4, bh, accent_c, rx=0, tag=tag_p + "pb")
            for j, ln in enumerate(pl):
                svg.text(x0 + 26, cy + 5 + pitch * (j + 0.5), ln, fs, colors["dark"], tag=tag_p + "pt")
            cy += bh + 8.0
    y += mid_h + 14.0

    # 3. Bottom Solid Actions | Dashed Premises Dual Band
    act_lines = [wrap(a, fs - 1.0, col_w - 36.0, 2, f"{where}.assumptions.actions[{i}]") for i, a in enumerate(assump["actions"])]
    prm_lines = [wrap(p, fs - 1.0, col_w - 36.0, 2, f"{where}.assumptions.premises[{i}]") for i, p in enumerate(assump["premises"])]
    ah = 34.0 + sum(len(pl) * (pitch - 1.5) + 6.0 for pl in act_lines) + 8.0
    ph = 34.0 + sum(len(pl) * (pitch - 1.5) + 6.0 for pl in prm_lines) + 8.0
    band_h = max(ah, ph, 74.0)

    for x0, title, lines_grp, is_act, tag_c in (
        (0.0, act_title, act_lines, True, "a"),
        (col_w + col_gap, prm_title, prm_lines, False, "p"),
    ):
        ink = colors["dark"] if is_act else colors["accent"]
        svg.rect(x0, y, col_w, band_h, colors["white"] if is_act else _tint(ink, 0.93),
                 stroke=ink, sw=1.3, dash=None if is_act else "6 4", rx=5, tag=tag_c + "b")
        svg.text(x0 + 14, y + 18, title, fs - 0.5, colors["ink"] if is_act else ink, bold=True, tag=tag_c + "t")
        ty = y + 40.0
        for grp in lines_grp:
            svg.circle(x0 + 18, ty, 2.8, ink, tag=tag_c + "d")
            for ln in grp:
                svg.text(x0 + 28, ty, ln, fs - 1.0, colors["dark"], tag=tag_c + "l")
                ty += pitch - 1.5
            ty += 5.0
    y += band_h

    if bstrip_pair:
        c_txt, r_txt = bstrip_pair
        c_lines = wrap(c_txt, fs - 1.0, W * 0.40 - 24.0, 2, f"{where}.boundary.premise", bold=True)
        r_lines = wrap(r_txt, fs - 1.0, W * 0.60 - 30.0, 2, f"{where}.boundary.guardrail")
        strip_h = max(len(c_lines), len(r_lines)) * (pitch - 1.0) + 18.0
        _draw_as_is_boundary_strip(svg, W, y + 12.0, strip_h, W * 0.40, c_lines, r_lines, colors, fs - 1.0, pitch - 1.0)
        y += 12.0 + strip_h
    return svg.markup(bottom_pad=8)


def _as_is_dimension_rows_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair):
    """Row-by-row aligned horizontal transformation matrix: As-Is(i) -> Action(i) -> To-Be(i) + Premises footer."""
    svg = _Svg(W, spec.get("_prefix", "ab"))
    fs, pitch = 14.5, 20.5
    l_title = str(as_is.get("title") or "As-Is · 现状基线").strip()
    r_title = str(to_be.get("title") or "To-Be · 测算目标").strip()
    m_title = str(assump.get("actions_title") or assump.get("bridge_label") or "关键干预动作").strip()
    prm_title = str(assump.get("premises_title") or "前提假设与边界").strip()
    l_metric = str(as_is.get("metric") or "").strip()
    r_metric = str(to_be.get("metric") or "").strip()
    r_delta = str(to_be.get("delta") or "").strip()

    y = 0.0
    if l_metric or r_metric:
        bar_h = 42.0
        svg.rect(0, y, W, bar_h, colors["surface"], stroke=colors["rule"], sw=1.0, rx=5, tag="mbar")
        svg.text(18, y + bar_h / 2, f"{l_title}：{l_metric or '—'}", 15.0, colors["ink"], bold=True, tag="lmv")
        mid_cx = W / 2.0
        if r_delta:
            dw = text_width(r_delta, 14.0, True) + 22.0
            svg.rect(mid_cx - dw / 2.0, y + 9, dw, 24, colors["accent"], rx=12, tag="pill")
            svg.text(mid_cx, y + bar_h / 2, r_delta, 14.0, _ink(colors["accent"]), bold=True, anchor="middle", tag="pillt")
        svg.text(W - 18, y + bar_h / 2, f"{r_title}：{r_metric or '—'}", 15.0, colors["accent"], bold=True, anchor="end", tag="rmv")
        y += bar_h + 12.0

    gap = 22.0
    col1_w = (W - 2 * gap) * 0.35
    col2_w = (W - 2 * gap) * 0.30
    col3_w = W - 2 * gap - col1_w - col2_w
    x2 = col1_w + gap
    x3 = x2 + col2_w + gap

    hdr_h = 34.0
    svg.rect(0, y, col1_w, hdr_h, colors["dark"], rx=5, tag="lh")
    svg.text(14, y + hdr_h / 2, l_title, 14.5, _ink(colors["dark"]), bold=True, tag="lht")
    svg.rect(x2, y, col2_w, hdr_h, colors["surface"], stroke=colors["dark"], sw=1.1, rx=5, tag="ah")
    svg.text(x2 + col2_w / 2, y + hdr_h / 2, m_title, 14.5, colors["ink"], bold=True, anchor="middle", tag="at")
    svg.rect(x3, y, col3_w, hdr_h, colors["accent"], rx=5, tag="rh")
    svg.text(x3 + 14, y + hdr_h / 2, r_title, 14.5, _ink(colors["accent"]), bold=True, tag="rht")
    y += hdr_h + 10.0

    l_pts = list(as_is["points"])
    r_pts = list(to_be["points"])
    acts = list(assump["actions"])
    n_rows = max(len(l_pts), len(r_pts), len(acts))
    for i in range(n_rows):
        lt = l_pts[i] if i < len(l_pts) else "—"
        at = acts[i] if i < len(acts) else (acts[-1] if acts else "—")
        rt = r_pts[i] if i < len(r_pts) else "—"
        ll = wrap(lt, fs, col1_w - 28.0, 2, f"{where}.as_is.points[{i}]")
        al = wrap(at, fs - 0.5, col2_w - 24.0, 2, f"{where}.assumptions.actions[{min(i, len(acts) - 1)}]")
        rl = wrap(rt, fs, col3_w - 28.0, 2, f"{where}.to_be.points[{i}]")
        rh = max(len(ll), len(al), len(rl)) * pitch + 20.0

        svg.rect(0, y, col1_w, rh, colors["surface"], stroke=colors["rule"], sw=1.0, rx=5, tag="lp")
        svg.rect(0, y, 4, rh, colors["risk"], rx=0, tag="lpb")
        for j, ln in enumerate(ll):
            svg.text(14, y + rh / 2 + (j - (len(ll) - 1) / 2) * pitch, ln, fs, colors["dark"], tag="lpt")

        my = y + rh / 2
        svg.line(col1_w + 2, my, x2 - 6, my, colors["dark"], sw=1.6, tag="cl")
        _arrow_tip(svg, x2 - 1, my, "right", colors["dark"], size=5.0)

        svg.rect(x2, y, col2_w, rh, colors["white"], stroke=colors["dark"], sw=1.1, rx=5, tag="ab")
        for j, ln in enumerate(al):
            svg.text(x2 + 12, y + rh / 2 + (j - (len(al) - 1) / 2) * pitch, ln, fs - 0.5, colors["ink"], bold=(i < len(acts)), tag="al")

        svg.line(x2 + col2_w + 2, my, x3 - 6, my, colors["accent"], sw=1.8, tag="cr")
        _arrow_tip(svg, x3 - 1, my, "right", colors["accent"], size=5.0)

        svg.rect(x3, y, col3_w, rh, _tint(colors["accent"], 0.94), stroke=colors["accent"], sw=1.3, rx=5, tag="rp")
        svg.rect(x3, y, 4, rh, colors["accent"], rx=0, tag="rpb")
        for j, ln in enumerate(rl):
            svg.text(x3 + 14, y + rh / 2 + (j - (len(rl) - 1) / 2) * pitch, ln, fs, colors["ink"], bold=True, tag="rpt")
        y += rh + 8.0

    # Dashed premises footer
    prm_full = f"{prm_title}：{' · '.join(str(p).strip() for p in assump['premises'])}"
    pl_lines = wrap(prm_full, fs - 0.5, W - 28.0, 2, f"{where}.assumptions.premises")
    ph = len(pl_lines) * (pitch - 1.0) + 16.0
    svg.rect(0, y + 4, W, ph, _tint(colors["accent"], 0.93), stroke=colors["accent"], sw=1.2, dash="6 4", rx=5, tag="pb")
    for j, ln in enumerate(pl_lines):
        svg.text(14, y + 4 + ph / 2 + (j - (len(pl_lines) - 1) / 2) * (pitch - 1.0), ln, fs - 0.5, colors["accent"], bold=(j == 0), tag="pl")
    y += 4 + ph

    if bstrip_pair:
        c_txt, r_txt = bstrip_pair
        c_lines = wrap(c_txt, fs - 0.5, W * 0.40 - 24.0, 2, f"{where}.boundary.premise", bold=True)
        r_lines = wrap(r_txt, fs - 0.5, W * 0.60 - 30.0, 2, f"{where}.boundary.guardrail")
        strip_h = max(len(c_lines), len(r_lines)) * (pitch - 1.0) + 18.0
        _draw_as_is_boundary_strip(svg, W, y + 10.0, strip_h, W * 0.40, c_lines, r_lines, colors, fs - 0.5, pitch - 1.0)
        y += 10.0 + strip_h
    return svg.markup(bottom_pad=8)


def _as_is_step_bridge_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair):
    """Progressive numbered step ladder bridging As-Is anchor (left) to To-Be outcome (right)."""
    svg = _Svg(W, spec.get("_prefix", "ab"))
    fs, pitch = 14.5, 20.5
    gap = 20.0
    side_w = (W - 2 * gap) * 0.28
    mid_w = W - 2 * gap - 2 * side_w
    x_mid = side_w + gap
    x_right = x_mid + mid_w + gap

    l_title = str(as_is.get("title") or "As-Is · 现状").strip()
    r_title = str(to_be.get("title") or "To-Be · 目标").strip()
    l_metric = str(as_is.get("metric") or "").strip()
    r_metric = str(to_be.get("metric") or "").strip()
    r_delta = str(to_be.get("delta") or "").strip()
    act_title = str(assump.get("actions_title") or "分步演进路径").strip()
    prm_title = str(assump.get("premises_title") or "前提与边界").strip()

    l_pts = [wrap(p, fs, side_w - 30.0, 2, f"{where}.as_is.points[{i}]") for i, p in enumerate(as_is["points"])]
    r_pts = [wrap(p, fs, side_w - 30.0, 2, f"{where}.to_be.points[{i}]") for i, p in enumerate(to_be["points"])]
    step_lines = [wrap(a, fs, mid_w - 62.0, 2, f"{where}.assumptions.actions[{i}]") for i, a in enumerate(assump["actions"])]
    prm_full = f"{prm_title}：{' · '.join(str(p).strip() for p in assump['premises'])}"
    prm_lines = wrap(prm_full, fs - 1.0, mid_w - 24.0, 2, f"{where}.assumptions.premises")

    l_need = 46.0 + (48.0 if l_metric else 0.0) + sum(len(p) * pitch + 14.0 for p in l_pts) + 12.0
    r_need = 46.0 + (54.0 if r_metric else 0.0) + sum(len(p) * pitch + 14.0 for p in r_pts) + 12.0
    steps_h = 34.0 + sum(len(sl) * pitch + 24.0 for sl in step_lines) + len(prm_lines) * (pitch - 1.0) + 28.0
    card_h = max(l_need, r_need, steps_h, 240.0)

    # Left As-Is Anchor
    svg.rect(0, 0, side_w, card_h, colors["surface"], stroke=colors["rule"], sw=1.2, rx=6, tag="lb")
    svg.rect(0, 0, side_w, 38, colors["dark"], rx=6, tag="lh")
    svg.rect(0, 30, side_w, 8, colors["dark"], rx=0, tag="lhs")
    svg.text(14, 19, l_title, fs, _ink(colors["dark"]), bold=True, tag="lht")
    cy = 50.0
    if l_metric:
        svg.text(14, cy + 12, l_metric, 22.0, colors["ink"], bold=True, tag="lmv")
        cy += 42.0
    for pl in l_pts:
        bh = len(pl) * pitch + 8.0
        svg.rect(10, cy, side_w - 20, bh, colors["white"], stroke=colors["rule"], sw=0.8, rx=4, tag="lp")
        svg.rect(10, cy, 3.5, bh, colors["risk"], rx=0, tag="lpb")
        for j, ln in enumerate(pl):
            svg.text(20, cy + 4 + pitch * (j + 0.5), ln, fs - 0.5, colors["dark"], tag="lpt")
        cy += bh + 8.0

    # Center Progressive Steps
    svg.text(x_mid, 16, act_title, fs, colors["ink"], bold=True, tag="at")
    sy = 34.0
    for idx, sl in enumerate(step_lines):
        sh = len(sl) * pitch + 14.0
        svg.rect(x_mid, sy, mid_w, sh, colors["white"], stroke=colors["dark"], sw=1.2, rx=5, tag="ab")
        svg.rect(x_mid + 8, sy + (sh - 24) / 2, 28, 24, colors["accent"] if idx == len(step_lines) - 1 else colors["dark"], rx=4, tag="snum")
        svg.text(x_mid + 22, sy + sh / 2, f"0{idx + 1}", 12.5, colors["white"], bold=True, anchor="middle", tag="snumt")
        for j, ln in enumerate(sl):
            svg.text(x_mid + 46, sy + sh / 2 + (j - (len(sl) - 1) / 2) * pitch, ln, fs, colors["ink"], bold=(idx == 0), tag="al")
        sy += sh
        if idx < len(step_lines) - 1:
            svg.line(x_mid + mid_w / 2, sy, x_mid + mid_w / 2, sy + 8, colors["accent"], sw=1.6, tag="scon")
            _arrow_tip(svg, x_mid + mid_w / 2, sy + 11, "down", colors["accent"], size=4.5)
            sy += 12.0
        else:
            sy += 12.0
    ph = len(prm_lines) * (pitch - 1.0) + 16.0
    svg.rect(x_mid, card_h - ph, mid_w, ph, _tint(colors["accent"], 0.93), stroke=colors["accent"], sw=1.2, dash="6 4", rx=5, tag="pb")
    for j, ln in enumerate(prm_lines):
        svg.text(x_mid + 12, card_h - ph + ph / 2 + (j - (len(prm_lines) - 1) / 2) * (pitch - 1.0), ln, fs - 1.0, colors["accent"], tag="pl")

    # Right To-Be Outcome
    svg.rect(x_right, 0, side_w, card_h, colors["white"], stroke=colors["accent"], sw=1.6, rx=6, tag="rb")
    svg.rect(x_right, 0, side_w, 38, colors["accent"], rx=6, tag="rh")
    svg.rect(x_right, 30, side_w, 8, colors["accent"], rx=0, tag="rhs")
    svg.text(x_right + 14, 19, r_title, fs, _ink(colors["accent"]), bold=True, tag="rht")
    cy = 50.0
    if r_metric:
        svg.text(x_right + 14, cy + 12, r_metric, 22.0, colors["accent"], bold=True, tag="rmv")
        if r_delta:
            dw = text_width(r_delta, 12.0, True) + 12.0
            svg.rect(x_right + side_w - dw - 10, cy + 1, dw, 20, colors["accent"], rx=4, tag="pill")
            svg.text(x_right + side_w - dw / 2 - 10, cy + 11, r_delta, 12.0, _ink(colors["accent"]), bold=True, anchor="middle", tag="pillt")
        cy += 44.0
    for pl in r_pts:
        bh = len(pl) * pitch + 8.0
        svg.rect(x_right + 10, cy, side_w - 20, bh, colors["surface"], stroke=colors["rule"], sw=0.8, rx=4, tag="rp")
        svg.rect(x_right + 10, cy, 3.5, bh, colors["accent"], rx=0, tag="rpb")
        for j, ln in enumerate(pl):
            svg.text(x_right + 20, cy + 4 + pitch * (j + 0.5), ln, fs - 0.5, colors["dark"], tag="rpt")
        cy += bh + 8.0

    # Horizontal bridging arrows
    my = card_h / 2.0
    svg.line(side_w + 2, my, x_mid - 7, my, colors["dark"], sw=2.0, tag="cl")
    _arrow_tip(svg, x_mid - 1, my, "right", colors["dark"], size=5.5)
    svg.line(x_mid + mid_w + 2, my, x_right - 7, my, colors["accent"], sw=2.0, tag="cr")
    _arrow_tip(svg, x_right - 1, my, "right", colors["accent"], size=5.5)

    y = card_h
    if bstrip_pair:
        c_txt, r_txt = bstrip_pair
        c_lines = wrap(c_txt, fs - 0.5, W * 0.40 - 24.0, 2, f"{where}.boundary.premise", bold=True)
        r_lines = wrap(r_txt, fs - 0.5, W * 0.60 - 30.0, 2, f"{where}.boundary.guardrail")
        strip_h = max(len(c_lines), len(r_lines)) * (pitch - 1.0) + 18.0
        _draw_as_is_boundary_strip(svg, W, y + 12.0, strip_h, W * 0.40, c_lines, r_lines, colors, fs - 0.5, pitch - 1.0)
        y += 12.0 + strip_h
    return svg.markup(bottom_pad=8)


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

    variant = str(spec.get("variant") or "bridge_3col").strip().lower()
    valid_variants = {"bridge_3col", "compact_stack", "metric_delta_split", "dimension_rows", "step_bridge", "auto"}
    if variant not in valid_variants:
        raise TemplateInputError(f"{where}: variant must be one of {sorted(valid_variants)} (got {variant!r})")

    W = _width(spec, min_w=360)
    bstrip_pair = _resolve_as_is_boundary_strip(spec, where)

    # Auto-adapt narrow slots (<580px) to compact_stack so as_is_to_be co-places cleanly beside decision_ask/charts
    if variant == "compact_stack" or (variant == "auto" and W < 580) or (variant == "bridge_3col" and W < 560):
        return _as_is_compact_stack_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
    if variant == "metric_delta_split":
        if W < 520:
            return _as_is_compact_stack_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
        return _as_is_metric_delta_split_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
    if variant == "dimension_rows":
        if W < 540:
            return _as_is_compact_stack_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
        return _as_is_dimension_rows_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
    if variant == "step_bridge":
        if W < 620:
            return _as_is_compact_stack_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)
        return _as_is_step_bridge_svg(spec, colors, as_is, to_be, assump, W, where, bstrip_pair)

    svg = _Svg(W, spec.get("_prefix", "ab"))
    measure = _shape_measure()
    body, pitch = 16.5, 23
    tag_txt = str(to_be.get("tag") or "测算")
    tag_w = measure(tag_txt, 14, True) + 16
    arw_txt = str(assump.get("bridge_label") or "干预机制与假设前提")
    act_title = str(assump.get("actions_title") or "关键干预动作")
    prm_title = str(assump.get("premises_title") or "前提假设与边界")

    def field(value, key, *, bold=False):
        lines = _shape_rows(value, body, W, measure, f"{where}.{key}", bold, alternatives=True)
        return [(max(measure(row, body, bold) for row in rows), rows) for rows in lines]

    def side(panel, key):
        left = key == "as_is"
        title = str(panel.get("title") or ("As-Is · 现状基线" if left else "To-Be · 测算目标"))
        metric, label, delta = (str(panel[k]).strip() if panel.get(k) is not None else ""
                                for k in ("metric", "metric_label", "delta"))
        if not metric and (label or delta):
            raise TemplateInputError(f"{where}.{key}: metric_label or delta requires a metric")
        if any("\n" in s for s in (title, metric, label, delta, tag_txt)):
            raise TemplateInputError(f"{where}.{key}: a title, metric, caption or badge must use one line")
        pts = [field(p, f"{key}.points[{i}]") for i, p in enumerate(panel["points"])]
        badge = measure(delta, 14, True) + 16 if delta else 0
        number = measure(metric, 24, True)
        need = max(measure(title, body, True) + (28 if left else 36 + tag_w),
                   48 + max(number, badge, measure(label, 14)))
        inline = 48 + number + (badge + 8 if badge else 0)
        return title, metric, label, delta, pts, badge, need, inline

    l_data, r_data = side(as_is, "as_is"), side(to_be, "to_be")
    act = [field(s, f"assumptions.actions[{i}]") for i, s in enumerate(actions)]
    prm = [field(s, f"assumptions.premises[{i}]") for i, s in enumerate(premises)]
    center_need = max(measure(arw_txt, 14, True) + 38, measure(act_title, body, True) + 24,
                      measure(prm_title, body, True) + 24)

    def thresholds(fields, padding, fixed, inline=0.0):
        """Widths at which a label loses a row or the badge fits next to the number."""
        smallest = max(fixed, max(min(w for w, _ in choices) for choices in fields) + padding)
        return sorted({smallest, max(smallest, inline),
                       *(max(smallest, choices[0][0] + padding) for choices in fields)})

    def rows(fields, space):
        return [next(seq for need, seq in options if need <= space + 1e-6) for options in fields]

    def panels(data):
        result = []
        for width in thresholds(data[4], 42, data[6], data[7]):
            pts = rows(data[4], width - 42)
            stacked = width < data[7]
            mh = (68 if data[2] else 52) + 36 * stacked if data[1] else 0
            need = 60 + (mh + 12 if mh else 0) + sum(len(p) * pitch + 20 for p in pts)
            result.append((width, need, pts, mh, stacked))
        return result

    def middles():
        result = []
        for width in thresholds(act + prm, 36, center_need):
            ac, pr = rows(act, width - 36), rows(prm, width - 36)
            ah, ph = (34 + sum(len(p) * pitch + 8 for p in lines) for lines in (ac, pr))
            result.append((width, 74 + ah + ph, ac, pr, ah, ph))
        return result

    # Reserve an 8.4px arrowhead plus clearance on each side of the bridge.
    # Compare only distinct wrapping states, then project the three widths
    # onto their lower bounds while favouring the established 34:32:34 split.
    left, middle, right = panels(l_data), middles(), panels(r_data)
    min_width = left[0][0] + middle[0][0] + right[0][0] + 24
    if min_width > W:
        raise TemplateInputError(f"{where}: three columns cannot fit in {W}px; need at least {math.ceil(min_width)}px")
    best = None
    for l in left:
        for m in middle:
            for r in right:
                minima = [l[0], m[0], r[0]]
                gap = min(26.0, (W - sum(minima)) / 2)
                if gap < 12:
                    continue
                usable = W - 2 * gap
                target = [usable * fraction for fraction in (.34, .32, .34)]
                widths = target.copy()
                free = {0, 1, 2}
                while free:
                    shift = (usable - sum(widths)) / len(free)
                    for i in free:
                        widths[i] += shift
                    constrained = {i for i in free if widths[i] < minima[i]}
                    if not constrained:
                        break
                    for i in constrained:
                        widths[i] = minima[i]
                    free -= constrained
                key = (max(l[1], m[1], r[1]), l[1] + m[1] + r[1], -gap,
                       sum((a - b) ** 2 for a, b in zip(target, widths)))
                if best is None or key < best[0]:
                    best = key, gap, widths, l, m, r
    if best is None:
        raise TemplateInputError(f"{where}: insufficient space between the three panels")
    key, gap_x, (left_w, mid_w, right_w), l_plan, mid_plan, r_plan = best
    _, _, act_lines, prm_lines, act_h, prm_h = mid_plan
    x_mid = left_w + gap_x
    x_right = W - right_w

    strip_h = 0
    if bstrip_pair:
        c_txt, r_txt = bstrip_pair
        concerns, responses = field(c_txt, "rebuttal.concern", bold=True), field(r_txt, "rebuttal.response")
        fits = []
        for wc, c in concerns:
            for wr, resp in responses:
                lo, hi = wc + 28, W - wr - 34
                if lo <= hi:
                    split = min(hi, max(lo, W * .42))
                    fits.append((max(len(c), len(resp)), len(c) + len(resp), abs(split - W * .42), split, c, resp))
        if not fits:
            raise TemplateInputError(f"{where}.boundary_strip: premise and guardrail cannot fit in two lines")
        height, _, _, half_w, c_lines, r_lines = min(fits)
        strip_h = height * pitch + 20

    lower = key[0]
    available = float(spec.get("_max_height", math.inf)) - 8 - (strip_h + 16 if strip_h else 0)
    card_h = max(lower, min(290.0, math.floor(available) if math.isfinite(available) else 290.0))
    if card_h > available:
        raise TemplateInputError(f"{where}: insufficient space for the three panels, need {card_h - available:.1f}px more")

    def draw_side(x, width, data, plan, lhs):
        title, metric, label, delta, _, badge, _, _ = data
        _, _, points, metric_h, stacked = plan
        tag = "l" if lhs else "r"
        # v0.45.0 Executive Editorial Flat Style (eliminates fragmented HTML nested bullet sub-cards & heavy header blocks)
        bg, ink = (colors["surface"], colors["dark"]) if lhs else (colors["white"], colors["accent"])
        stroke = colors["rule"] if lhs else _tint(colors["accent"], 0.45)
        svg.rect(x, 0, width, card_h, bg, stroke=stroke, sw=0.9 if lhs else 1.2, rx=2, tag=tag+"b")
        svg.rect(x, 0, width, 3.5, ink, rx=0, tag=tag+"h")
        svg.line(x + 14, 42, x + width - 14, 42, colors["rule"], sw=0.8, tag=tag+"hs")
        svg.text(x + 16, 23, title, body, colors["ink"] if lhs else ink, bold=True, tag=tag+"ht")
        if not lhs:
            svg.text(x + width - 16, 23, f"[{tag_txt}]", 14, ink, bold=True, anchor="end", tag="rtgt")
        y = 54
        if metric:
            svg.text(x + 18, y + 22, metric, 24, colors["ink"] if lhs else ink, bold=True, tag=tag+"mv")
            if delta:
                cy = y + (58 if stacked else 22)
                cx = (x + 18 + badge / 2) if stacked else (x + width - 16 - badge / 2)
                svg.rect(cx - badge / 2, cy - 11, badge, 22, _tint(ink, 0.90), stroke=_tint(ink, 0.55), sw=0.8, rx=3, tag="pill")
                svg.text(cx, cy + .5, delta, 14, ink, bold=True, anchor="middle", tag="pillt")
            if label:
                # Keep at least 12px below either the inline or stacked badge.
                svg.text(x + 18, y + (88 if stacked else 52), label, 14,
                         colors["muted"] if lhs else colors["dark"], tag=tag+"ml")
            svg.line(x + 16, y + metric_h + 2, x + width - 16, y + metric_h + 2, colors["rule"], sw=0.7, tag=tag+"m")
            y += metric_h + 12
        for idx_p, point in enumerate(points):
            bh = len(point) * pitch + 10
            svg.circle(x + 20, y + 6 + pitch * 0.5, 2.8, colors["risk"] if lhs else ink, tag=tag+"pb")
            for j, line in enumerate(point):
                svg.text(x + 30, y + 6 + pitch * (j + .5), line, body, colors["dark"], tag=tag+"pt")
            if idx_p < len(points) - 1:
                svg.line(x + 18, y + bh + 3, x + width - 18, y + bh + 3, _tint(colors["rule"], 0.45), sw=0.6, tag=tag+"p")
            y += bh + 8

    draw_side(0, left_w, l_data, l_plan, True)
    # Facts and assumptions stay in distinct solid and dashed boxes.
    _poly(svg, [(x_mid, 8), (x_mid + mid_w - 22, 8), (x_mid + mid_w, 22),
                (x_mid + mid_w - 22, 36), (x_mid, 36)], colors["accent"], tag="arw")
    svg.text(x_mid + (mid_w - 22) / 2, 22, arw_txt, 14, _ink(colors["accent"]), bold=True, anchor="middle", tag="arwt")
    my = card_h / 2
    for x, color, tag in ((x_mid, colors["dark"], "cl"), (x_right, colors["accent"], "cr")):
        svg.line(x - gap_x, my, x - 8, my, color, sw=2, tag=tag)
        _arrow_tip(svg, x, my, "right", color, size=6)
    cy = 48
    for title, lines, height, tag in ((act_title, act_lines, act_h, "a"), (prm_title, prm_lines, prm_h, "p")):
        is_action = tag == "a"
        ink = colors["dark"] if is_action else colors["accent"]
        svg.rect(x_mid, cy, mid_w, height, colors["white"] if is_action else _tint(ink, .93), stroke=ink,
                 sw=1.4, dash=None if is_action else "6 4", rx=5, tag=tag+"b")
        svg.text(x_mid + 12, cy + 18, title, body, colors["ink"] if is_action else ink, bold=True, tag=tag+"t")
        ty = cy + 42
        for group in lines:
            svg.circle(x_mid + 16, ty, 3, ink, tag=tag+"d")
            for line in group:
                svg.text(x_mid + 26, ty, line, body, colors["dark"], tag=tag+"l")
                ty += pitch
            ty += 8
        cy += height + 14
    draw_side(x_right, right_w, r_data, r_plan, False)

    if strip_h:
        ry = card_h + 16
        svg.rect(0, ry, W, strip_h, colors["surface"], stroke=colors["rule"], sw=1, rx=5, tag="rbg")
        svg.rect(0, ry, 5, strip_h, colors["dark"], rx=0, tag="rbar")
        svg.line(half_w, ry + 8, half_w, ry + strip_h - 8, colors["rule"], sw=1, tag="rdiv")
        for x, text, tag in ((18, c_lines, "rc"), (half_w + 16, r_lines, "rr")):
            for j, line in enumerate(text):
                y = ry + strip_h / 2 + (j - (len(text) - 1) / 2) * pitch
                svg.text(x, y, line, body, colors["ink"] if tag == "rc" else colors["dark"], bold=tag == "rc", tag=tag)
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
        is_en = _is_en_decision(spec, decisions)
        y += 18.0
        svg.rect(0, y, W, 34, colors["surface"], stroke=colors["rule"], sw=1, rx=0, tag="sh")
        default_sup_hdr = "Coordination & Escalations" if is_en else "需协调支持 / 升级事项"
        svg.text(16, y + 17, spec.get("support_header", default_sup_hdr), 14, colors["dark"], bold=True, tag="sht")
        y += 34.0
        for j, s in enumerate(supports):
            blk_pref = ("Blocker: ", ("Blocker:", "Issue:", "Gap:")) if is_en else ("阻塞：", ("卡点：", "卡点:"))
            ask_pref = ("Action: ", ("Action:", "Ask:", "Support:")) if is_en else ("需协助：", ("协助：", "协助:"))
            blk = wrap(_with_prefix(blk_pref[0], s["blocker"], blk_pref[1]), 14, c1_w - 28, 2, f"{where}.supports[{j}].blocker")
            ask = wrap(_with_prefix(ask_pref[0], s["ask"], ask_pref[1]), 14, c2_w - 24, 2, f"{where}.supports[{j}].ask", bold=True)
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


def _is_en_decision(spec: dict, decisions: list[dict]) -> bool:
    lang = str(spec.get("_language") or spec.get("language") or "").strip().lower()
    if lang.startswith("en"):
        return True
    if lang.startswith("zh"):
        return False
    # Auto-detect Latin-dominant decision text when language hint is omitted
    sample = " ".join(str(d.get("topic") or "") + " " + str(d.get("recommendation") or "") for d in (decisions or []))
    cjk = sum(1 for ch in sample if "\u4e00" <= ch <= "\u9fff")
    latin = sum(1 for ch in sample if "A" <= ch <= "Z" or "a" <= ch <= "z")
    return latin >= 10 and cjk == 0


def _priority_badge_label(item: dict, idx: int, *, is_en: bool = False) -> str:
    prio = str(item.get("priority") or ("P0" if idx == 0 else f"P{min(idx, 2)}")).strip().upper()
    default_cat = ("Primary Decision" if idx == 0 else "Supporting") if is_en else ("首要拍板" if idx == 0 else "配套授权")
    cat = str(item.get("category") or default_cat).strip()
    return f"{prio} · {cat}" if cat else prio


def _decision_ask_compact_svg(spec, colors, decisions, supports, W, where):
    """Narrow-column stacked variant (360..639px) so decision_ask co-places cleanly with as_is_to_be or charts."""
    svg = _Svg(W, spec.get("_prefix", "da"))
    is_en = _is_en_decision(spec, decisions)
    cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
    y = 0.0
    for idx, d in enumerate(decisions):
        is_hero = idx == 0
        badge = _priority_badge_label(d, idx, is_en=is_en)
        hdr_h = 34.0
        fs_t = 15.5 if is_hero else 14.0
        fs_b = 13.5 if is_hero else 13.0
        pitch_t = 21.0 if is_hero else 19.0
        pitch_b = 18.5
        inner_w = W - 28.0

        t_lines = wrap(d["topic"], fs_t, inner_w, 2, f"{where}.decisions[{idx}].topic", bold=True)
        opts = [wrap(o, 12.5, inner_w - 14.0, 2, f"{where}.decisions[{idx}].options[{k}]") for k, o in enumerate((d.get("options") or [])[:2])]
        if is_en:
            rec_txt = _with_prefix("Recommend: ", d["recommendation"], ("Recommend:", "Approve:", "Ask:", "Option "))
            imp_txt = _with_prefix("Risk: ", d["impact"], ("Risk:", "Impact:", "If deferred:"))
        else:
            rec_txt = _with_prefix("建议：", d["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
            imp_txt = _with_prefix("不决后果：", d["impact"], ("影响：", "影响:", "不决影响："))
        rec_lines = wrap(rec_txt, fs_b, inner_w - 18.0, 2, f"{where}.decisions[{idx}].recommendation", bold=True)
        imp_lines = wrap(imp_txt, fs_b - 0.5, inner_w - 18.0, 3, f"{where}.decisions[{idx}].impact", bold=is_hero)
        meta_txt = f"{d['owner']} · {d['deadline']}"

        rec_h = len(rec_lines) * pitch_b + 12.0
        imp_h = len(imp_lines) * (pitch_b - 0.5) + 12.0
        opt_h = sum(len(ol) * 17.0 + 3.0 for ol in opts)
        body_h = 12.0 + len(t_lines) * pitch_t + opt_h + 4.0 + rec_h + 8.0 + imp_h + 12.0
        card_h = hdr_h + body_h

        stroke_c = colors["accent"] if is_hero else colors["rule"]
        bg_c = colors["white"] if is_hero else colors["surface"]
        svg.rect(0, y, W, card_h, bg_c, stroke=stroke_c, sw=1.6 if is_hero else 1.1, rx=6, tag="hcard" if is_hero else "scard")
        if is_hero:
            svg.rect(0, y, W, hdr_h, _tint(colors["accent"], 0.91), rx=6, tag="hhdr")
            svg.rect(0, y + hdr_h - 6, W, 6, _tint(colors["accent"], 0.91), rx=0, tag="hhdrs")
            svg.rect(0, y, 5.5, card_h, colors["accent"], rx=2, tag="hbar")
        else:
            svg.rect(0, y, W, 3.0, colors["dark"], rx=2, tag="stop")

        bw = text_width(badge, 14.0, True) + 16.0
        b_col = colors["accent"] if is_hero else colors["dark"]
        svg.rect(14.0, y + 6.0, bw, 22.0, b_col, rx=4, tag="hbg" if is_hero else "sbg")
        svg.text(14.0 + bw / 2.0, y + 17.0, badge, 14.0, _ink(b_col), bold=True, anchor="middle", tag="hbgt" if is_hero else "sbgt")
        meta_avail = max(80.0, W - bw - 34.0)
        meta_fit = wrap(meta_txt, 14.0, meta_avail, 1, f"{where}.decisions[{idx}].meta", bold=True)[0]
        svg.text(W - 12.0, y + 17.0, meta_fit, 14.0, colors["dark"] if is_hero else colors["muted"], bold=True, anchor="end", tag="hown" if is_hero else "smeta")

        cy = y + hdr_h + 16.0
        for ln in t_lines:
            svg.text(14.0, cy, ln, fs_t, colors["ink"], bold=True, tag="ht" if is_hero else "st")
            cy += pitch_t
        for ol in opts:
            svg.circle(18.0, cy, 2.5, colors["muted"], tag="hod")
            for ln in ol:
                svg.text(26.0, cy, ln, 14.0, colors["muted"], tag="ho" if is_hero else "so")
                cy += 18.0
            cy += 3.0
        rec_y = cy - 6.0
        svg.rect(14.0, rec_y, inner_w, rec_h, _tint(colors["accent"], 0.92), stroke=_tint(colors["accent"], 0.65), sw=1.0, rx=4, tag="hrecb")
        svg.rect(14.0, rec_y, 3.5, rec_h, colors["accent"], rx=2, tag="hrecr")
        rty = rec_y + rec_h / 2.0 - (len(rec_lines) - 1) * (pitch_b / 2.0)
        for ln in rec_lines:
            svg.text(24.0, rty, ln, fs_b, colors["accent"], bold=True, tag="hrec" if is_hero else "srec")
            rty += pitch_b

        imp_y = rec_y + rec_h + 8.0
        svg.rect(14.0, imp_y, inner_w, imp_h, colors["risk_soft"], stroke=colors["risk"], sw=1.0, rx=4, tag="himpb")
        svg.rect(14.0, imp_y, 3.5, imp_h, colors["risk"], rx=2, tag="himpr")
        ity = imp_y + imp_h / 2.0 - (len(imp_lines) - 1) * ((pitch_b - 0.5) / 2.0)
        for ln in imp_lines:
            svg.text(24.0, ity, ln, fs_b - 0.5, colors["risk"], bold=is_hero, tag="himp" if is_hero else "simp")
            ity += pitch_b - 0.5
        y += card_h + 10.0

    if supports:
        for j, s in enumerate(supports):
            stxt = f"Follow-up: {s['ask']} ({s['owner']} · {s['deadline']})" if is_en else f"需协助：{s['ask']}（{s['owner']} · {s['deadline']}）"
            slines = wrap(stxt, 14.0, W - 26.0, 2, f"{where}.supports[{j}].ask")
            sh = len(slines) * 18.0 + 14.0
            svg.rect(0, y, W, sh, colors["surface"], stroke=colors["rule"], sw=1.0, rx=4, tag="supbox")
            svg.rect(0, y, 4.0, sh, colors["muted"], rx=2, tag="supbar")
            for k_ln, ln in enumerate(slines):
                svg.text(12.0, y + sh / 2.0 + (k_ln - (len(slines) - 1) / 2.0) * 18.0, ln, 14.0, colors["dark"], tag="supa")
            y += sh + 6.0

    markup, w_out, h_out = svg.markup(bottom_pad=8)
    if cstyle:
        markup = markup.replace("<svg ", f'<svg data-htr-skin-family="card" data-htr-skin="{cstyle}" data-htr-skin-applied="1" ', 1)
    return markup, w_out, h_out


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

    W = _width(spec, min_w=360)
    variant = str(spec.get("variant") or "tiered").strip().lower()
    if variant not in {"tiered", "compact", "table"}:
        raise TemplateInputError(f"{where}: variant must be 'tiered', 'compact', or 'table' (got {variant!r})")
    if variant == "compact" or (variant == "tiered" and W < 640):
        return _decision_ask_compact_svg(spec, colors, decisions, supports, W, where)
    if variant == "table":
        return _decision_ask_table_svg(spec, colors, decisions, supports, W, where)

    # Default: Tiered visual hierarchy (P0 Hero Spotlight -> P1 Subordinate Cards -> Quiet Coordination Strip)
    svg = _Svg(W, spec.get("_prefix", "da"))
    is_en = _is_en_decision(spec, decisions)
    secondary = decisions[1:]
    compact = bool(secondary and supports) or (len(secondary) >= 2)
    y = 0.0

    # --- TIER 1: P0 Hero Decision Spotlight (55-65% visual dominance) ---
    hero = decisions[0]
    hero_badge = _priority_badge_label(hero, 0, is_en=is_en)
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
    if is_en:
        h_rec_txt = _with_prefix("Recommend: ", hero["recommendation"], ("Recommend:", "Approve:", "Ask:", "Option "))
        h_res_txt = _with_prefix("Resource: ", hero["resource"], ("Resource:", "Budget:", "Scope:")) if hero.get("resource") else ""
    else:
        h_rec_txt = _with_prefix("建议：", hero["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
        h_res_txt = _with_prefix("资源需求：", hero["resource"], ("资源：", "资源:")) if hero.get("resource") else ""
    h_rec = wrap(h_rec_txt, h_rec_fs, left_w - 50.0, 2, f"{where}.decisions[0].recommendation", bold=True)
    h_res = wrap(h_res_txt, 13.5, left_w - 42.0, 1, f"{where}.decisions[0].resource", bold=True) if h_res_txt else []
    h_imp = wrap(hero["impact"], h_imp_fs, right_w - 34.0, 4, f"{where}.decisions[0].impact", bold=True)

    rec_box_h = len(h_rec) * 20.0 + 16.0
    opt_block_h = sum(len(ol) * 18.5 + 4.0 for ol in h_opts) + (4.0 if h_opts else 0.0)
    res_block_h = 24.0 if h_res else 0.0
    hero_left_body_h = 14.0 + len(h_topic) * 23.0 + 6.0 + opt_block_h + rec_box_h + res_block_h + 14.0
    hero_right_body_h = 14.0 + 26.0 + len(h_imp) * 21.0 + 22.0
    hero_body_h = max(hero_left_body_h, hero_right_body_h, 132.0 if compact else 156.0)
    hero_h = hero_hdr_h + hero_body_h

    # Hero card shell styled orthogonally by card_style (7 variants + v0.45.0 calm executive editorial default)
    cstyle = str(spec.get("card_style") or spec.get("style_variant") or "").strip().lower()
    hdr_own_ink = colors["dark"]
    if cstyle == "dark_header_body":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["dark"], sw=1.4, rx=2, tag="hcard")
        svg.rect(0, y, W, hero_hdr_h, colors["dark"], rx=0, tag="hhdr")
        hdr_own_ink = colors["white"]
    elif cstyle == "minimal_outline":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=0.9, rx=2, tag="hcard")
        svg.line(16, y + hero_hdr_h, W - 16, y + hero_hdr_h, colors["rule"], sw=0.9, tag="hdiv")
    elif cstyle == "solid_outline_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["dark"], sw=1.5, rx=2, tag="hcard")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["dark"], sw=0.9, tag="hdiv")
    elif cstyle == "bottom_rule_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke="none", sw=0, rx=0, tag="hcard")
        svg.line(0, y + hero_h, W, y + hero_h, colors["dark"], sw=2.2, tag="hbot")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=0.9, tag="hdiv")
    elif cstyle == "top_accent_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=0.9, rx=2, tag="hcard")
        svg.rect(0, y, W, 4.0, colors["accent"], rx=0, tag="htop")
        svg.line(0, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=0.9, tag="hdiv")
    elif cstyle == "left_accent_white":
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=0.9, rx=2, tag="hcard")
        svg.rect(0, y, 5.0, hero_h, colors["accent"], rx=0, tag="hbar")
        svg.line(6, y + hero_hdr_h, W, y + hero_hdr_h, colors["rule"], sw=0.9, tag="hdiv")
    elif cstyle == "soft_tinted_flat":
        svg.rect(0, y, W, hero_h, colors["surface"], stroke="none", sw=0, rx=2, tag="hcard")
        svg.line(16, y + hero_hdr_h, W - 16, y + hero_hdr_h, colors["rule"], sw=0.8, tag="hdiv")
    else:
        # v0.45.0 Editorial Executive Default: clean flat top accent rule + hairline divider (NO nested SaaS rounded boxes or pills)
        svg.rect(0, y, W, hero_h, colors["white"], stroke=colors["rule"], sw=0.8, rx=2, tag="hcard")
        svg.rect(0, y, W, 3.5, colors["accent"], rx=0, tag="htop")
        svg.line(16, y + hero_hdr_h, W - 16, y + hero_hdr_h, colors["rule"], sw=0.8, tag="hdiv")

    # Hero Header: Clean typographic priority label on left + calm owner & deadline metadata on right (NO pill chrome)
    badge_ink = colors["white"] if cstyle == "dark_header_body" else colors["accent"]
    svg.text(20, y + hero_hdr_h / 2, hero_badge, 14.0, badge_ink, bold=True, tag="hbgt")

    h_ddl = str(hero["deadline"]).strip()
    h_own = str(hero["owner"]).strip()
    meta_right = f"Approver: {h_own}  |  {h_ddl}" if is_en else f"拍板方：{h_own}  |  {h_ddl}"
    svg.text(W - 18.0, y + hero_hdr_h / 2, meta_right, 13.5, hdr_own_ink, bold=True, anchor="end", tag="hown")

    # Hero Left Body: Topic -> Options -> Quiet left-bar recommendation line (NO nested rounded inner card) -> Optional Resource
    ty = y + hero_hdr_h + 22.0
    for ln in h_topic:
        svg.text(lx0, ty, ln, h_topic_fs, colors["ink"], bold=True, tag="ht")
        ty += 23.0
    if h_opts:
        ty += 2.0
        for ol in h_opts:
            svg.circle(lx0 + 6.0, ty, 2.5, colors["muted"], tag="hod")
            for ln in ol:
                svg.text(lx0 + 16.0, ty, ln, h_opt_fs, colors["dark"], tag="ho")
                ty += 18.5
            ty += 3.0
    ty += 4.0
    rec_y = ty - 8.0
    svg.rect(lx0, rec_y, 3.5, rec_box_h - 4.0, colors["accent"], rx=0, tag="hrecr")
    rty = rec_y + (rec_box_h - 4.0) / 2 - (len(h_rec) - 1) * 10.0
    for ln in h_rec:
        svg.text(lx0 + 12.0, rty, ln, h_rec_fs, colors["accent"], bold=True, tag="hrec")
        rty += 20.0
    if h_res:
        svg.text(lx0 + 2.0, rec_y + rec_box_h + 12.0, h_res[0], 13.5, colors["dark"], bold=True, tag="hres")

    # Hero Right Body: Clean vertical hairline + calm risk column (NO nested rounded red box, NO alert triangle icon)
    imp_card_y = y + hero_hdr_h + 14.0
    imp_card_h = hero_body_h - 28.0
    svg.line(rx0 - 6.0, imp_card_y, rx0 - 6.0, imp_card_y + imp_card_h, colors["rule"], sw=0.8, tag="himpd")
    svg.rect(rx0 + 4.0, imp_card_y, 3.5, imp_card_h, colors["risk"], rx=0, tag="himpr")
    svg.text(rx0 + 16.0, imp_card_y + 12.0, "Risk if Deferred" if is_en else "不决后果 / 阻塞影响", 13.5, colors["risk"], bold=True, tag="himph")
    imp_top = imp_card_y + 38.0
    for ln in h_imp:
        svg.text(rx0 + 16.0, imp_top, ln, h_imp_fs, colors["dark"], bold=False, tag="himp")
        imp_top += 21.0

    y += hero_h

    # --- TIER 2: P1/P2 Secondary Subordinate Decisions (calm, smaller, lighter side-by-side cards) ---
    if secondary:
        y += 14.0 if compact else 16.0
        n_sec = len(secondary)
        gap_x = 14.0
        card_w = (W - gap_x * (n_sec - 1)) / n_sec
        sec_fs_t = 14.5 if n_sec >= 3 else 15.0
        sec_fs_b = 14.0

        measured = []
        max_sec_h = 126.0 if compact else 140.0
        for idx_s, d in enumerate(secondary, 1):
            badge = _priority_badge_label(d, idx_s, is_en=is_en)
            t_lines = wrap(d["topic"], sec_fs_t, card_w - 28.0, 2, f"{where}.decisions[{idx_s}].topic", bold=True)
            o_lines = [wrap(o, 14.0, card_w - 34.0, 1, f"{where}.decisions[{idx_s}].options[{k}]") for k, o in enumerate((d.get("options") or [])[:2])]
            if is_en:
                r_txt = _with_prefix("Recommend: ", d["recommendation"], ("Recommend:", "Approve:", "Ask:"))
                res_txt = _with_prefix("Resource: ", d["resource"], ("Resource:", "Budget:")) if d.get("resource") else ""
                i_txt = _with_prefix("Risk: ", d["impact"], ("Risk:", "Impact:"))
            else:
                r_txt = _with_prefix("建议：", d["recommendation"], ("建议 ", "建议A", "建议B", "建议C", "推荐：", "推荐:"))
                res_txt = _with_prefix("资源：", d["resource"], ("资源需求：",)) if d.get("resource") else ""
                i_txt = _with_prefix("不决影响：", d["impact"], ("影响：", "影响:"))
            r_lines = wrap(r_txt, sec_fs_b, card_w - 28.0, 2, f"{where}.decisions[{idx_s}].recommendation", bold=True)
            res_lines = wrap(res_txt, 14.0, card_w - 28.0, 1, f"{where}.decisions[{idx_s}].resource") if res_txt else []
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

            # Subordinate header: crisp typographic label (no dark pill chrome)
            svg.text(cx0 + 14.0, y + 21.0, badge, 14.0, colors["dark"], bold=True, tag="sbgt")
            meta_avail = max(60.0, card_w - text_width(badge, 14.0, True) - 34.0)
            meta_fit = wrap(meta_txt, 14.0, meta_avail, 1, f"{where}.decisions[{k + 1}].meta")[0]
            svg.text(cx0 + card_w - 14.0, y + 21.0, meta_fit, 14.0, colors["muted"], anchor="end", tag="smeta")

            cy = y + 44.0
            for ln in t_lines:
                svg.text(cx0 + 14.0, cy, ln, sec_fs_t, colors["ink"], bold=True, tag="st")
                cy += 20.0
            for ol in o_lines:
                svg.text(cx0 + 16.0, cy, ol[0], 14.0, colors["muted"], tag="so")
                cy += 18.0
            cy += 2.0
            for ln in r_lines:
                svg.text(cx0 + 14.0, cy, ln, sec_fs_b, colors["accent"], bold=True, tag="srec")
                cy += 18.5
            if res_lines:
                svg.text(cx0 + 14.0, cy, res_lines[0], 14.0, colors["dark"], tag="sres")
                cy += 18.5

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
            if is_en:
                blk = wrap(_with_prefix("Blocker: ", s["blocker"], ("Blocker:", "Note:", "Scope:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].blocker")
                ask = wrap(_with_prefix("Action: ", s["ask"], ("Action:", "Ask:", "Next:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].ask", bold=True)
            else:
                blk = wrap(_with_prefix("阻塞：", s["blocker"], ("卡点：", "卡点:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].blocker")
                ask = wrap(_with_prefix("需协助：", s["ask"], ("协助：", "协助:")), 13.0, txt_w, 1 if n_sup == 2 else 2, f"{where}.supports[{j}].ask", bold=True)
            meta_fit = wrap(meta, 12.5, meta_w, 1, f"{where}.supports[{j}].meta", bold=True)[0]
            need_h = 14.0 + len(blk) * 17.5 + len(ask) * 17.5 + 16.0
            strip_h = max(strip_h, need_h)
            sup_measured.append((blk, ask, meta_fit))

        svg.rect(0, y, W, strip_h, colors["white"], stroke=colors["rule"], sw=1, rx=5, tag="supbox")
        svg.rect(0, y, hdr_w, strip_h, colors["surface"], stroke=colors["rule"], sw=1, rx=5, tag="suphdr")
        svg.rect(0, y, 4.5, strip_h, colors["muted"], rx=2, tag="supbar")
        sup_title = str(spec.get("support_header") or ("Post-Approval / Follow-Up" if is_en else "配套协调支持"))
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
