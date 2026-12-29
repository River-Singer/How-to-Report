"""Lower a two- or three-visual intent to computed page.blocks, preserving copy.

All candidates run through the regular validator, layout engine and SVG renderer.
A report is a draft measurement, not a publishing or factual approval.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import date
from fractions import Fraction
import hashlib
import hmac
from inspect import unwrap
from itertools import product
import math
from pathlib import Path
import platform
import re
import secrets
from xml.etree import ElementTree as ET

from presentation_copy_budget import RECOMMENDED_MAX, _detect_language_profile, verbatim_reason
from pptx_copy_rules import BACKUP_RECOMMENDED_MAX, is_backup_page, profile_char_limit, resolve_copy_profile, split_narrative_and_chrome
from presentation_document import evaluate_facts, resolve_document_fact_bindings
from presentation_preflight import _engine_scripts_sha256, _page_external_file_hashes, preflight_document
from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS
from presentation_ui_diagrams import text_width
from presentation_ui_topologies import _calendar_ticks
from report_ppt import DEFAULT_TEMPLATE, fingerprint


_SCHEMA = "how-to-report.auto-layout.v1"
_BODY_MIN_PT = 12
_CHOICES = ({"block": "stack"}, *(
    {"block": "split", "ratios": list(ratio)}
    for ratio in ((1, 1), (4, 3), (3, 4), (3, 2), (2, 3), (2, 1), (1, 2))
))
_GEOMETRY = frozenset("""
    x y x1 y1 x2 y2 w h width height frame bounds position
    ratios ratio column_gap row_gap gap padding margin align_self justify orientation
    canvas_width canvas_height _slot_width _slot_height _asset_root _prefix
    layout scene elements children element svg svg_path font_size min_text_pt aspect_ratio
    row_span column_span row_height row_min_height column_width column_widths column_weights
    font_size_pt kicker_size title_size takeaway_size subtitle_size rule_height
    value_size headline_size art_height _max_height _joint_height _joint_scope joint_reflow joint_height_px
""".split())
_NOT_VISUAL = {"slide_header", "source_footer", "template_design"}
_ERRORS = (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, OverflowError)
# No persisted trust anchor. A pasted report can influence order, never feasibility.
_SESSION = secrets.token_bytes(32)
_ACTION = {
    "evidence": "verify_source_or_fact_binding",
    "contract": "correct_semantic_input",
    "capacity": "reflow_or_split_at_semantic_boundary",
    "readability": "give_labels_space_without_reducing_font",
    "visibility": "restore_missing_fields_or_change_representation",
    "copy": "remove_repetition_and_preserve_qualifiers",
    "runtime": "inspect_renderer_or_resource",
    "editability": "use_native_editable_components",
}
_BY_CODE = {
    "text_frame_occluded": "restore_layer_order_and_recheck_visibility",
    "inner_void_excess": "rebalance_inner_space_preserving_copy",
    "focal_hierarchy_breach": "rebalance_slot_shares_preserving_relation",
    "parallel_balance_breach": "rebalance_slot_shares_preserving_relation",
    "bottom_void_excess": "rebalance_vertical_bands_or_move_wide_visual_full_width",
}


class AutoLayoutError(ValueError):
    def __init__(self, message, report):
        super().__init__(message)
        self.report = report


def _kind(block):
    return str(block.get("block", "")).removeprefix("ui.")


def _no_geometry(obj, where):
    fields = set(_GEOMETRY.intersection(obj))
    if isinstance(obj.get("metadata"), dict) and "joint_height_px" in obj["metadata"]:
        fields.add("metadata.joint_height_px")
    fields.update(k for k in ("left", "right", "top", "bottom") if type(obj.get(k)) in (int, float))
    if _kind(obj) == "bridge_gap" and isinstance(obj.get("gap"), dict):
        fields.discard("gap")  # A named performance gap, not a layout gutter.
    if fields:
        raise ValueError(f"{where}: computed geometry forbids {sorted(fields)}")


def _plans(document):
    if not isinstance(document, dict) or not isinstance(document.get("pages"), list):
        raise ValueError("expected an author document with pages")
    plans = []
    for p, page in enumerate(document["pages"]):
        blocks = page.get("blocks", [])
        positions = [i for i, b in enumerate(blocks) if _kind(b) == "auto_layout"]
        if not positions:
            continue
        where = f"pages[{p}]"
        if len(positions) != 1:
            raise ValueError(f"{where}: only one focal/context combination per page")
        _no_geometry(page, where)
        i = positions[0]
        for j, block in enumerate(blocks):
            _no_geometry(block, f"{where}.blocks[{j}]")
        group = blocks[i]
        where += f".blocks[{i}]"
        allowed_keys = {"id", "block", "items", "relation", "quality_gates"}
        if not {"id", "block", "items"} <= set(group) or set(group) - allowed_keys:
            raise ValueError(f"{where}: auto_layout requires id, block and items (optional relation, quality_gates)")
        has_relation_mode = "relation" in group or "quality_gates" in group
        if has_relation_mode:
            from presentation_multi_visual import validate_relation_group
            validate_relation_group(group, where)
        items = group["items"]
        if not has_relation_mode:
            if not isinstance(items, list) or len(items) != 2:
                raise ValueError(f"{where}: expected two semantic items")
        else:
            if not isinstance(items, list) or not 2 <= len(items) <= 3:
                raise ValueError(f"{where}: expected two or three semantic items")
        for j, child in enumerate(items):
            path = f"{where}.items[{j}]"
            kind = _kind(child)
            if kind not in UI_BLOCKS or kind in _NOT_VISUAL or "type" in child:
                raise ValueError(f"{path}: expected a semantic UI block, got {kind!r}")
            _no_geometry({k: v for k, v in child.items() if not (kind == "custom_svg" and k in {"svg", "svg_path"})}, path)
            # Do not interpret data fields (e.g. scatter points) as page coordinates.
            if kind == "process_flow" and any({"lane", "col"} & node.keys() for node in child["nodes"]):
                raise ValueError(f"{path}: describe dependencies, omit lane and col")
        if not has_relation_mode and sorted(str(c.get("focus_role")) for c in items) != ["context", "focal"]:
            raise ValueError(f"{where}: require one context and one focal")
        ids = [b.get("id") for b in [page, group, *items]]
        if len(items) == 3 and isinstance(group.get("id"), str):
            sub_id = f"{group['id']}--sub"
            if sub_id in ids:
                raise ValueError(f"{where}: reserved nested container ID {sub_id!r} collides with item/page ID")
        if not all(isinstance(k, str) and k.strip() for k in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"{where}: page, combination and all items need distinct stable IDs")
        plans.append((p, i))
    if not plans:
        raise ValueError("expected at least one page.blocks auto_layout. Edit the original semantic intent and "
                         "rerun draft --auto-layout. Materialized split/stack authors are for measure and build.")
    return plans


def _plain(value):
    return "".join(str(value).split())


def _chart_visibility(chart):
    """Whether category text and series names are drawn, per chart renderer."""
    if "asset" not in chart:  # Native chart, e.g. inside annotated_figure.
        legend = bool(chart.get("show_legend")) and chart.get("legend_position") != "none"
        if chart.get("chart_type") in {"pie", "doughnut"}:
            return legend, False
        return chart.get("axes", {}).get("category", {}).get("visible", True), legend
    asset = chart["asset"].removeprefix("chart.")
    options = chart.get("options") or {}
    # _Canvas.legend hides singleton series and respects the skin's default.
    # Box/violin names are axis labels. _combo draws both keys independently.
    skin = str(options.get("chart_style", "")).strip().lower()
    legend = options.get("legend_position", "none" if skin == "exec_highlight" else "bottom")
    direct = asset in {"boxplot", "violin-plot", "column-line"}
    return True, direct or (len(chart["data"].get("series", [])) > 1 and legend != "none")


def _required(block):
    """Extract visible labels and notes only. IDs, dates encoded as bars and alt text are not prose."""
    from presentation_literal_fields import (
        displays,
        has_body_options,
        is_prose,
        literal,
    )

    kind = _kind(block)
    fields = {"label", "title", "subtitle", "heading", "focus_tag", "note", "name",
              "detail", "action", "risk", "impact", "owner", "text", "status_label",
              "task_header", "owner_header", "milestone_header"}
    sequences = {"lines", "items", "columns", "rows", "cells", "bullets"}
    if kind == "evidence_table" and block.get("notes"):
        fields.add("notes_heading")
        sequences.add("notes")
    if kind == "annotated_figure":
        fields.add("annotations_heading")
        sequences.add("annotations")
    if kind == "risk_heatmap":
        fields.add("mitigation")

    def visit(data, path, key="", chart=None, *, listed=False, summary=False):
        if isinstance(data, dict):
            if _kind(data) == "ft_chart" or data.get("type") == "chart":
                chart = data
                opts = chart.get("options") or {}
                for field in ("title", "note", "x_label", "y_label", "center_label"):
                    if field == "center_label" and opts.get(field) == "auto":
                        continue  # the renderer substitutes the computed total
                    if opts.get(field):
                        yield f"{path}.options.{field}", _plain(opts[field])
            if chart is not None and data is chart.get("data", chart):
                categories, names = _chart_visibility(chart)
            else:
                categories = names = None
            for field, value in data.items():
                if field in {"group_labels", "metadata", "source_ref", "style", "alt", "config"}:
                    continue
                if field == "options" and (chart is not None or not has_body_options(kind, value)):
                    continue
                if kind == "triage_flow" and field in {"tracks", "trigger_header", "action_header", "approver_header"}:
                    continue
                if kind == "risk_heatmap" and field == "impact" and key == "risks":
                    continue  # x coordinate, unlike the impact text in risk_mitigation_rows
                if field == "series" and names is False:
                    continue  # chart series records contain only a name and numeric values/points
                if categories is not None and field in {"categories", "x_labels", "y_labels", "series_units"}:
                    if categories or field != "categories":
                        for idx, label in enumerate(value):
                            yield f"{path}.{field}[{idx}]", _plain(label)
                    continue
                yield from visit(value, f"{path}.{field}", field, chart, summary=key == "summary")
        elif isinstance(data, list):
            for idx, item in enumerate(data):
                yield from visit(item, f"{path}[{idx}]", key, chart, listed=True)
        elif (key in fields or (listed and key in sequences) or (key == "value" and summary)
              or (chart is None and is_prose(kind, key, listed))):
            if data is not None and _plain(data):
                yield path, _plain(literal(data, kind, key))

    yield from visit(block, block["id"])
    for name, value in displays(block, kind):
        if value is not None and _plain(value):
            yield name, _plain(value)
    if kind == "gantt_roadmap":
        if "task_header" not in block:
            yield "task_header", "任务/阶段"
        if "owner_header" not in block and any(t.get("owner") for t in block["tasks"]):
            yield "owner_header", "责任方"
        if "milestone_header" not in block and block.get("milestones"):
            yield "milestone_header", "关键里程碑"
        if "status_label" not in block and block.get("status_date"):
            sd = date.fromisoformat(block["status_date"])
            yield "status_label", f"基准日{sd.month}/{sd.day}"
        for idx, ms in enumerate(block.get("milestones") or []):
            if "label" not in ms:
                md = date.fromisoformat(ms["date"])
                yield f"milestones[{idx}].label", f"{md.month}/{md.day}"
        group = None
        for idx, task in enumerate(block["tasks"]):
            if task.get("group") and task["group"] != group:
                group = task["group"]
                yield f"tasks[{idx}].group", _plain(group)
        calendars = _calendar_ticks(date.fromisoformat(block["start"]), date.fromisoformat(block["end"]))
        for name, ticks in zip(("bands", "ticks"), calendars):
            for idx, (_, _, label) in enumerate(ticks):
                yield f"calendar.{name}[{idx}]", _plain(label)


def _missing(block, lines):
    from presentation_literal_checks import Reading, scoped_gaps

    # Consume disjoint matches. Equal notes on different records need separate
    # occurrences, and a heading in the other component can never satisfy them.
    if not lines:
        return [block["id"]]
    # Calendar bands have their own generated text IDs. A task named "6月"
    # must not stand in for a suppressed 6月 scale tick.
    protected = set()
    gaps = []
    if _kind(block) == "triage_flow":
        from presentation_triage import verify_bindings
        lines, protected, gaps = verify_bindings(block, lines)
    calendar = Counter()
    remaining = []
    for name, line in lines:
        tick = re.search(r"-(sbt|tbt)\d+-\d+$", name) if _kind(block) == "gantt_roadmap" else None
        if tick:
            calendar["bands" if tick[1] == "tbt" else "ticks", line] += 1
        else:
            remaining.append(line)
    text = Reading(remaining)
    required = list(_required(block))
    for name, label in sorted(required, key=lambda pair: -len(pair[1])):
        if name in protected:
            continue
        # A user block may itself be named "calendar". Its task labels and
        # owners are ordinary content, unlike the generated calendar scale.
        scale = re.fullmatch(r"calendar\.(bands|ticks)\[\d+\]", name)
        if scale and _kind(block) == "gantt_roadmap":
            key = (scale[1], label)
            calendar[key] -= 1
            if calendar[key] < 0:
                gaps.append(name)
        elif not text.consume(label):
            gaps.append(name)
    gaps.extend(scoped_gaps(block, _kind(block), lines, dict(required)))
    return list(dict.fromkeys(gaps))


def _read_marks(root, ids: list[str], *, stack_marks=None):
    """Track generated text by its nearest component ID, including table descendants."""
    from presentation_measurement import IDENTITY, _styles
    from presentation_svg import runtime_helpers
    runtime_helpers()
    from svg_to_pptx.drawingml.utils import matrix_multiply, parse_transform_matrix, transform_point
    from text_measure import measure_text

    ids = sorted(ids, key=len, reverse=True)
    lines = {key: [] for key in ids}
    boxes = {}
    sizes, body, lost = [], [], []

    def walk(node, owner, inherited, matrix, role=None, native=None):
        tag = node.tag.rsplit("}", 1)[-1]
        if (tag in {"defs", "metadata", "clipPath", "mask", "symbol"}
                or node.get("data-pptx-layer") in {"master", "layout"}):
            return
        style = _styles(node, inherited)
        if (style.get("display") == "none" or style.get("visibility") == "hidden"
                or float(style.get("opacity", 1)) == 0):
            return
        name = node.get("id", "")
        owner = next((k for k in ids if name == k or name.startswith(k + "--")), owner)
        if node.get("transform"):
            matrix = matrix_multiply(matrix, parse_transform_matrix(node.get("transform")))
        role = node.get("data-htr-text-role", role)
        native = node.get("data-pptx-replace-with", native)
        if tag in {"text", "tspan"} and (text := "".join(node.itertext()).strip()):
            font = float(style["font-size"])
            size = font * math.hypot(matrix[2], matrix[3])
            if not math.isfinite(size) or size <= 0:
                raise ValueError(f"{name}: invalid rendered font size")
            sizes.append(size * .75)
            if role in {"body", "bodyStrong"}:
                body.append(size * .75)
            if tag == "text":
                if "…" in text or "..." in text:
                    lost.append(name or owner or "text")
                if owner:
                    mark = name or f"{owner}#text-{len(lines[owner]) + 1}"
                    lines[owner].append((mark, _plain(text)))
                    if stack_marks is not None:
                        stack_marks.setdefault((owner, _plain(text)), []).append(size * .75)
                    # FT labels (including legend text) are anonymous children of
                    # the chart group. A native table fallback is not a chart.
                    if not len(node) and not role and native != "table":
                        weight = style.get("font-weight", "400")
                        if name and native != "chart":
                            w = text_width(text, font, weight in {"700", "bold"})
                        else:
                            # Compare glyph advances, not frame safety margins.
                            w = measure_text(text, size=font, family=style.get("font-family", "Arial"),
                                             weight=weight, include_headroom=False)
                        anchor = {"middle": .5, "end": 1}.get(style.get("text-anchor"), 0)
                        x = float(node.get("x", 0)) + float(node.get("dx", 0)) - anchor * w
                        y = float(node.get("y", 0)) + float(node.get("dy", 0))
                        px, py = transform_point(matrix, x, y)
                        # Project onto the actual baseline. Parallel transformed
                        # labels share a row test even across sibling groups.
                        advance = math.hypot(matrix[0], matrix[1])
                        if not advance:
                            raise ValueError(f"{mark}: zero rendered text width scale")
                        a, b = matrix[0] / advance, matrix[1] / advance
                        group = owner, round(a, 8), round(b, 8)
                        start, baseline = px * a + py * b, py * a - px * b
                        boxes.setdefault(group, []).append((mark, start, start + w * advance, baseline, size))
        for child in node:
            walk(child, owner, style, matrix, role, native)

    walk(root, None, {}, IDENTITY)
    # Cross-row and non-parallel occlusion remain a target-software review.
    conflicts = []
    for marks in boxes.values():
        for j, (a, x0, x1, y, size) in enumerate(marks):
            for b, u0, u1, v, fs in marks[:j]:
                overlap = min(x1, u1) - max(x0, u0)
                if abs(y-v) < min(size, fs) / 2 and overlap > 0:
                    conflicts.append(dict(ids=[a, b], overlap_px=round(overlap, 3)))
    return lines, min(sizes), min(body) if body else None, lost, conflicts


def _can_move_notes(item):
    return _kind(item) == "evidence_table" and bool(item.get("notes")) and "layout_mode" not in item


def _height_measurement(layout):
    detail = (layout or {}).get("adaptive_chart_height")
    if detail and any(c["assigned_height_px"] < c["preferred_height_px"] for c in detail["charts"]):
        return {"adaptive_chart_height": deepcopy(detail)}
    return {}


def _compressed(trial):
    # A later expansion or render failure can leave a layout report but no SVG.
    return bool(trial.get("adaptive_chart_height") or trial.get("metrics", {}).get("adaptive_chart_height"))


def _observe(authored, group, *, svg, layout_report, canvas, scene=None, stack_marks=None, focal_record=None, **_):
    items = group["items"]
    ids = sorted((child["id"] for child in items), key=len, reverse=True)
    root = ET.fromstring(svg)
    lines, font, body, lost, conflicts = _read_marks(root, ids, stack_marks=stack_marks)
    gaps = [key for child in items for key in _missing(child, lines[child["id"]])]
    nodes = layout_report["nodes"]
    by_id = {node["id"]: node for node in nodes}
    frames = {key: node["frame"] for key, node in by_id.items()}
    footer = next((frames[b["id"]][1] for b in authored["blocks"] if _kind(b) == "source_footer"), canvas[1])
    start = frames[group["id"]][1]
    losses, areas_by_id, areas_by_role, slots, inner_space = [], {}, {}, {}, {}
    children_by_parent = {}
    for node in nodes:
        pid = node.get("parent_id")
        if pid is not None:
            children_by_parent.setdefault(pid, []).append(node)
    for item in items:
        key = item["id"]
        x, y, w, h = frames[key]
        role = item.get("focus_role")
        if role in {"focal", "context"}:
            # The component may itself own "--body". Identify the focus wrapper
            # by its parent and its single child, never by a generated suffix.
            wrapper, = (n for n in nodes if n.get("parent_id") == key and n["type"] == "column")
            inner, = (n for n in nodes if n.get("parent_id") == wrapper["id"])
            bx, by, bw, bh = wrapper["frame"]
            ix, iy, iw, ih = inner["frame"]
            if min(w, h, bw, bh, iw, ih) <= 0:
                raise ValueError(f"{key}: missing positive slot extent")
            losses.append(max(0., 1 - (iw * ih) / (bw * bh)))
            inner_space[key] = dict(
                status="measured", basis="child_to_wrapper_area",
                wrapper_id=wrapper["id"], wrapper_xywh=wrapper["frame"],
                child_id=inner["id"], child_xywh=inner["frame"],
                unused_fraction=round(losses[-1], 6),
                gaps_px=dict(left=round(ix - bx, 6), top=round(iy - by, 6),
                             right=round(bx + bw - ix - iw, 6), bottom=round(by + bh - iy - ih, 6)),
            )
            areas_by_role[role] = areas_by_role.get(role, 0.0) + w * h
        else:
            if min(w, h) <= 0:
                raise ValueError(f"{key}: missing positive slot extent")
            # Measure unwrapped void inside stretched grid slots or against taller same-row siblings.
            direct = children_by_parent.get(key, [])
            bottom_child = max(direct, key=lambda c: c["frame"][1] + c["frame"][3], default=None)
            content_h = (bottom_child["frame"][1] + bottom_child["frame"][3] - y
                         if bottom_child is not None else h)
            reference_h, basis = h, "child_bottom" if direct else None
            parent_id = by_id[key].get("parent_id")
            parent_node = by_id.get(parent_id)
            if parent_node and parent_node.get("type") == "grid":
                sibs = children_by_parent.get(parent_id, [])
                same_row = [s for s in sibs if abs(s["frame"][1] - y) <= 4.0]
                if len(same_row) > 1:
                    reference_h = max(s["frame"][3] for s in same_row)
                    basis = "grid_row_height"
            used_h = min(h, max(0., content_h))
            inner_loss = max(0., 1 - used_h / reference_h)
            losses.append(inner_loss)
            if basis:
                inner_space[key] = dict(
                    status="measured", basis=basis, reference_height_px=reference_h,
                    child_id=bottom_child["id"] if bottom_child else key,
                    child_xywh=bottom_child["frame"] if bottom_child else frames[key],
                    unused_fraction=round(inner_loss, 6), gaps_px=dict(bottom=round(reference_h - used_h, 6)),
                )
            else:
                inner_space[key] = dict(status="not_assessable", unused_fraction=None,
                                        reason="no_child_or_row_reference")
        areas_by_id[key] = w * h
        slots[key] = [x, y, w, h]
    if focal_record is not None:
        rows = [value for _, value in lines[focal_record["item_id"]] if value]
        if rows:
            focal_record.update(text_sha256=fingerprint("".join(rows)), lines=len(rows))
        # Visible chart labels do not describe every plotted number. Check
        # the actual chart leaf against the resolved data and options too.
        key = focal_record["chart_id"]
        labels = [value for _, value in lines[key] if value]
        chart = next(it for it in items if it["id"] == key)
        leaf = inner_space[key].get("child_id")
        matches = [e for e in (scene or {}).get("elements", [])
                   if e.get("id") == leaf and e.get("type") == "chart"]
        if labels and len(matches) == 1 and chart.get("data") and chart.get("asset"):
            payload = [chart["asset"], chart["data"], chart.get("options") or {}]
            element = matches[0]
            if [element.get("asset"), element.get("data"), element.get("options") or {}] == payload:
                focal_record.update(chart_data_sha256=fingerprint(payload), chart_labels_sha256=fingerprint(labels))
    bottom = max(y + h for _, y, _, h in slots.values())
    available = max(1., footer - start)
    tail = max(0., footer - bottom) / available
    # Minimize the worst normalised deficit, then their sum. Decoration cannot
    # improve the intrinsic content-to-body area. No fixed focal width target.
    deficits = [tail, *losses, max(0., 1 - font / 12)]
    # Only automatically placed table notes can move between the adjacent
    # column and the full width below. Measure their extra lines in the same
    # height units as tail, excluding deliberate author line breaks.
    note_wrap = {}
    for item in items:
        if not _can_move_notes(item):
            continue
        counts, extra = [], 0.0
        for index, note in enumerate(item["notes"], 1):
            node = by_id[f"{item['id']}--n{index}"]
            lines = node["line_count"]
            text = f"{note['label']}　{note.get('text', '')}" if isinstance(note, dict) else str(note)
            intended = max(1, len(text.splitlines()))
            extra += node["frame"][3] * max(0, lines - intended) / max(1, lines)
            counts.append(lines)
        note_wrap[item["id"]] = dict(line_counts=counts, extra_height_px=round(extra, 6),
                                      deficit=round(extra / available, 6))
        deficits.append(extra / available)
    total_area = max(1., sum(areas_by_id.values()))
    item_shares = {k: round(v / total_area, 6) for k, v in areas_by_id.items()}
    if "focal" in areas_by_role:
        share = areas_by_role["focal"] / total_area
        tie_term = -share
    else:
        share = min(item_shares.values())
        tie_term = max(item_shares.values()) - min(item_shares.values())
    loss = [round(v, 6) for v in (max(deficits), sum(deficits), tie_term)]
    # _read_marks has already verified this render's bundled helpers. An
    # optional diagnostic must not reject the trial or clear a review flag.
    try:
        from presentation_visual_space import estimate_visual_space
        space = estimate_visual_space(root, canvas)
    except Exception as exc:
        if isinstance(exc, MemoryError):
            raise
        space = {"status": "not_assessable", "reason": "diagnostic_error", "error": type(exc).__name__}
    return dict(slots=slots, font_min_pt=round(font, 5), body_min_pt=body, ellipsis=lost,
                visual_space=space, inner_space=inner_space,
                missing_fields=gaps, conflicts=conflicts, tail=round(tail, 6),
                unused_inner=[round(n, 6) for n in losses], focal_share=round(share, 6),
                item_shares=item_shares,
                available_height_px=available, loss=loss, svg_sha256=hashlib.sha256(svg.encode()).hexdigest(),
                **({"note_wrap": note_wrap} if note_wrap else {}), **_height_measurement(layout_report))


def _select_trial(eligible):
    """Break subpixel ties without letting the order of trial evaluation affect the winner."""
    fallback = {}
    if any(_compressed(t) for t in eligible):
        # Choose the least invasive feasible stage before comparing visual losses.
        groups = {"base": [], "width_refinement": [], "adaptive_chart_height": []}
        for t in eligible:
            if _compressed(t):
                groups["adaptive_chart_height"].append(t)
            elif "width_refinement" in t:
                groups["width_refinement"].append(t)
            else:
                groups["base"].append(t)
        chosen = next(k for k, rows in groups.items() if rows)
        eligible = groups[chosen]
        fallback["height_fallback"] = {
            "priority": list(groups), "selected": chosen,
            "eligible_indices": {k: sorted(t["index"] for t in rows) for k, rows in groups.items()},
        }
    fewest = min(t["redundant_cards"] for t in eligible)
    pool = [t for t in eligible if t["redundant_cards"] == fewest]
    # Loss components are fractional, not distances. Normalize a one-logical-
    # pixel tolerance by usable body height, conservatively taking the tallest
    # if layouts differ. Anchor each band to the minimum, never to a neighbor:
    # a chain of pairwise near-ties must not accumulate a material disadvantage.
    tolerance = 1.0 / max(t["metrics"]["available_height_px"] for t in pool)
    for component in (0, 1):
        low = min(t["metrics"]["loss"][component] for t in pool)
        pool = [t for t in pool if t["metrics"]["loss"][component] <= low + tolerance]
    best = min(pool, key=lambda t: (t["metrics"]["loss"][2], t["index"]))
    return best, {"loss_tolerance": tolerance, "equivalent_indices": sorted(t["index"] for t in pool), **fallback}


def _same_focal_content(first, other):
    """Fewer lines cannot compensate for changed or unobserved accompanying data."""
    keys = ("item_id", "chart_id", "text_sha256", "chart_data_sha256", "chart_labels_sha256")
    return all(first.get(k) and first[k] == other.get(k) for k in keys)


def _prefer_focal_stack(eligible, best, selection, snapshots, stack_records):
    """An already measured automatic stack may strictly dominate a wrapped split."""
    stage = selection.get("height_fallback", {})
    relation = best["candidate"].get("relation")
    if (stage.get("selected") != "base" or relation in {None, "parallel_compare"}
            or best["candidate"].get("topology") != "split" or len(stack_records) != 1):
        return best, selection
    stack, = stack_records
    trial = next((t for t in eligible if t["index"] == stack), None)
    if (not trial or trial["candidate"].get("topology") != "stack"
            or trial["candidate"].get("relation") != relation or trial["transforms"] != best["transforms"]
            or trial["redundant_cards"] != best["redundant_cards"]):
        return best, selection
    ref = snapshots.get(best["index"], {}).get("focal_record", {})
    revised = stack_records[stack]
    if not _same_focal_content(ref, revised):
        return best, selection
    # Keep the original stage whenever any ordinary split can match this
    # line count. Missing observations cannot prove a strict advantage.
    lines = {}
    for index in stage["eligible_indices"]["base"]:
        row = snapshots.get(index, {}).get("focal_record", {})
        if (not row.get("lines") or row.get("item_id") != ref["item_id"]
                or row.get("text_sha256") != ref["text_sha256"]):
            return best, selection
        lines[index] = row["lines"]
    if not lines or not 0 < revised.get("lines", 0) < min(lines.values()):
        return best, selection
    old, new = best["metrics"], trial["metrics"]
    sizing = new.get("adaptive_chart_height", {})
    charts = sizing.get("charts") or []
    inner = new.get("inner_space", {}).get(ref["chart_id"], {})
    if (sizing.get("algorithm") != "ft-minimax-height-v1" or len(charts) != 1
            or charts[0].get("block_id") != ref["chart_id"] or charts[0].get("id") != inner.get("child_id")
            or inner.get("status") != "measured" or not inner.get("child_xywh")):
        return best, selection
    chart = charts[0]
    assigned = chart.get("assigned_height_px")
    if (not assigned or not 0 < sizing.get("floor_px", 0) <= assigned < chart.get("preferred_height_px", 0)
            or not math.isclose(assigned, inner["child_xywh"][3], abs_tol=1e-6)):
        return best, selection
    for m in (old, new):
        if (len(m.get("unused_inner", ())) != 2 or not m.get("loss") or "review_codes" not in m
                or any(type(v) not in (float, int) or not math.isfinite(v)
                       for v in (m.get("font_min_pt"), m.get("body_min_pt"), m.get("tail"),
                                 m.get("focal_share"), m["loss"][0], *m["unused_inner"]))):
            return best, selection
    if (set(new["review_codes"]) - set(old["review_codes"])
            or any(round(new[k], 3) != round(old[k], 3) for k in ("font_min_pt", "body_min_pt"))
            or new["focal_share"] <= old["focal_share"] or new["tail"] >= old["tail"]
            or max(new["unused_inner"]) >= max(old["unused_inner"]) or new["loss"][0] >= old["loss"][0]):
        return best, selection
    proof = dict(item_id=ref["item_id"], chart_id=ref["chart_id"], ordered_text_sha256=ref["text_sha256"],
                 chart_data_sha256=ref["chart_data_sha256"], chart_labels_sha256=ref["chart_labels_sha256"],
                 original_index=best["index"], selected_index=stack,
                 lines_before=ref["lines"], lines_after=revised["lines"], fewest_split_lines=min(lines.values()),
                 original_equivalent_indices=selection["equivalent_indices"])
    return trial, {**selection, "equivalent_indices": [stack], "focal_stack": proof,
                   "height_fallback": {**stage, "initial_selected": stage["selected"],
                                       "selected": "adaptive_chart_height"}}


def _prefer_focal_wrap(eligible, best, selection, snapshots):
    """Use less wrapping only with identical ordered text and a strictly safer review."""
    warning = "large_chart_few_records"
    old = best["metrics"]
    ref = snapshots.get(best["index"], {}).get("focal_record")
    relation = best["candidate"].get("relation")
    if (relation in {None, "parallel_compare"} or not ref or not ref.get("lines")
            or not ref.get("text_sha256") or warning not in old["review_codes"]):
        return best, selection
    alternatives = []
    for trial in eligible:
        evidence = snapshots.get(trial["index"], {}).get("focal_record")
        m = trial["metrics"]
        if (evidence and _same_focal_content(ref, evidence) and 0 < evidence.get("lines", 0) < ref["lines"]
                and trial["transforms"] == best["transforms"]
                and trial["candidate"].get("relation") == relation
                and trial["candidate"].get("topology") == best["candidate"].get("topology") == "split"
                and m["focal_share"] > old["focal_share"] and m["tail"] <= old["tail"]
                and m["font_min_pt"] >= old["font_min_pt"]
                and (old["body_min_pt"] is None or (m["body_min_pt"] or 0) >= old["body_min_pt"])
                and warning not in m["review_codes"] and set(m["review_codes"]) < set(old["review_codes"])):
            alternatives.append(trial)
    if not alternatives:
        return best, selection
    chosen, decision = _select_trial(alternatives)
    revised = snapshots[chosen["index"]]["focal_record"]
    proof = dict(item_id=ref["item_id"], ordered_text_sha256=ref["text_sha256"], removed_warning=warning,
                 chart_id=ref["chart_id"], chart_data_sha256=ref["chart_data_sha256"],
                 chart_labels_sha256=ref["chart_labels_sha256"],
                 original_index=best["index"], selected_index=chosen["index"],
                 lines_before=ref["lines"], lines_after=revised["lines"],
                 eligible_indices=sorted(t["index"] for t in alternatives),
                 original_equivalent_indices=selection["equivalent_indices"])
    return chosen, {**selection, **decision, "focal_wrap": proof}


def _reject(trial, code, layer, reason):
    trial.update(valid=False, code=code, layer=layer, action=_BY_CODE.get(code, _ACTION[layer]), reason=reason)


def _failure(trial, reason, stage, *, diagnostic_code=None):
    msg = reason.lower()
    overlong = re.search(r"needs more than (\d+) line\(s\) at ([\d.]+)px within (-?\d+)px", reason)
    if (re.match(r"chart reference_lines\[[0-9]+\]: unsupported reference line\b", reason)
            or reason in {
                "chart reference_lines: unsupported reference line on this chart; select a value axis",
                "chart reference_lines: unsupported reference line on cumulative waterfall steps; select a series-based chart",
                "chart options.formulas: unsupported placement; submit formulas in chart data",
                "chart options.reference_lines: unsupported placement; submit reference_lines in chart data",
                "chart formulas: unsupported for cumulative waterfall steps; select a series-based chart",
            }):
        _reject(trial, "invalid_contract", "contract", reason)
    elif overlong:
        lines, size, width = overlong.groups()
        if int(width) <= 0:  # Even an empty phrase has no room in this lane.
            _reject(trial, "insufficient_space", "capacity", reason)
        else:
            _reject(trial, "field_too_long", "copy", reason)
        trial["field_capacity"] = dict(field=reason.split(": ", 1)[0], max_lines=int(lines),
                                       font_px=float(size), available_width_px=int(width))
    elif "canvas_width must be" in msg or "container cannot contain its children" in msg:
        _reject(trial, "slot_capacity", "capacity", reason)
    elif stage != "input" and msg.startswith("symbol charts need integer counts per symbol_unit"):
        _reject(trial, "symbol_count_domain", "contract", reason)
    elif msg in {"chart axis exceeds the supported numeric range",
                 "violin bandwidth exceeds the supported numeric range",
                 "violin bandwidth cannot resolve the sampling grid"}:
        _reject(trial, "chart_numeric_domain", "contract", reason)
    elif stage != "input" and "too many leaves (" in msg and "for top_down" in msg:
        _reject(trial, "tree_leaf_width", "capacity", reason)
    elif stage != "input" and msg.startswith("waterfall ") and any(s in msg for s in (
            "exceeds its column", "exceeds the plot width", "plot is too short")):
        _reject(trial, "waterfall_capacity", "capacity", reason)
    elif stage != "input" and msg.startswith(("chart ", "pie ", "category label ")) and any(s in msg for s in (
            "exceeds its allocated container", "exceeds its container", "exceeds plot width",
            "legend exceeds", "label count exceeds chart capacity", "title and legend consume",
            "plot too short after allocating annotations")):
        _reject(trial, "chart_label_capacity", "capacity", reason)
    elif stage != "input" and any(s in msg for s in (
            "label collides with neighbours", "part labels collide", "outer numeric ticks overlap")):
        # Expansion can detect label conflicts before there is SVG to inspect.
        _reject(trial, "label_fit", "readability", reason)
    elif diagnostic_code == "layout_overflow" or any(s in msg for s in (
            "too narrow", "overflow", "insufficient", "too small", "cannot fit", "too many columns",
            "overlaps the callout", "exceeds available", "exceed available capacity",
            "beeswarm requires a larger plot", "labels exceed available callout height",
            "too many nodes at one level for the available height", "unbreakable text unit exceeds its frame",
            "preserved whitespace exceeds its frame")):
        _reject(trial, "insufficient_space", "capacity", reason)
    elif any(s in msg for s in ("font", "minimum is 9pt", "min_text_pt")):
        _reject(trial, "text_minimum", "readability", reason)
    elif any(s in msg for s in ("source", "fact", "unverified", "binding")):
        _reject(trial, "source_or_fact", "evidence", reason)
    elif stage in {"input", "expand"}:
        _reject(trial, "invalid_contract", "contract", reason)
    else:
        _reject(trial, "unmeasured", "runtime", reason)
    trial["stage"] = stage


def _assess(trial, page, group=None, *, stack_root=None):
    if not page["valid"]:
        _failure(trial, page["error"], page["diagnostic"]["stage"],
                 diagnostic_code=page["diagnostic"].get("code"))
        trial["diagnostic"] = page["diagnostic"]
        trial.update(_height_measurement(page.get("layout")))
        return
    m = page["measurement"]
    trial["metrics"] = m
    count = m["rendered_svg_chars"] = page["rendered_svg_chars"]
    field = page.get("visual_field") or {}
    m["page_space"] = dict(
        basis="page_rectangle_union", advisory_only=True,
        status="measured" if field.get("whitespace_ratio") is not None else "not_assessable",
        whitespace_ratio=field.get("whitespace_ratio"), union_area_px2=field.get("union_area_px2"),
        max_empty_rect=field.get("max_empty_rect"),
    )
    observed = page.get("audience_observations") or {}
    if observed:
        m["audience_observations"] = observed
    canvases = page.get("canvas_svgs", [])
    m["text_box_warnings"] = [w for item in canvases for w in item.get("text_box_warnings", [])]
    m["review_codes"] = sorted({w["code"] for w in page["warnings"]})
    # Preserve the first failing gate for existing consumers. Only a completed
    # observation supplies evidence for the other independent gates.
    issues = []
    _intentional_svgblip_roles = frozenset({"illustration", "editorial_backdrop", "spot_accent"})
    modes = sorted({
        item.get("editability") or "unknown"
        for item in canvases
        if item.get("editability") != "native_shapes"
        and not (
            item.get("editability") == "vector_picture_svgblip"
            and (
                item.get("role") in _intentional_svgblip_roles
                or item.get("render_mode") == "vector_picture"
            )
        )
    })
    if modes:
        trial["non_native_editability"] = modes
        issues.append(("non_native", "editability", "native_shapes not confirmed for " + ", ".join(modes)))
    if m["missing_fields"] or m["ellipsis"]:
        issues.append(("incomplete_copy", "visibility", "missing or truncated diagram text"))
    occluded = observed.get("occlusions") or [
        row for row in observed.get("blockers", ()) if row.get("category") == "text_frame_occluded"
    ]
    if occluded:
        if not observed.get("occlusions"):
            m["audience_observations"] = {**observed, "occlusions": occluded}
        first = occluded[0]
        issues.append(("text_frame_occluded", "visibility",
                       f"SVG preview found {len(occluded)} covered label frame(s), "
                       f"including {first['target']} behind {', '.join(map(str, first['masks']))}"))
    if m["conflicts"] or m["text_box_warnings"]:
        issues.append(("label_fit", "readability", "overlapping labels or SVG text box warnings"))
    if m["font_min_pt"] < 9 or (m["body_min_pt"] is not None and m["body_min_pt"] < _BODY_MIN_PT):
        issues.append(("text_minimum", "readability", "9pt label or 12pt body floor breached"))
    if observed.get("exceeds_user_200_limit", count > RECOMMENDED_MAX):
        lim = int(observed.get("char_limit") or RECOMMENDED_MAX)
        issues.append(("copy_budget", "copy", f"rendered {count} > {lim}"))
    if group is not None and (group.get("relation") is not None or group.get("quality_gates")):
        from presentation_multi_visual import evaluate_quality_gates
        m["quality_checks"] = []
        issues.extend(evaluate_quality_gates(group, m, checks=m["quality_checks"]))
    if not issues:
        trial["valid"] = True
        return
    _reject(trial, *issues[0])
    if len(issues) > 1:
        trial["additional_blockers"] = [
            dict(code=code, layer=layer, action=_BY_CODE.get(code, _ACTION[layer]), reason=reason)
            for code, layer, reason in issues[1:]
        ]
    if (group and trial.get("candidate", {}).get("block") == "stack"
            and len(group["items"]) == 2 and {i.get("focus_role") for i in group["items"]} == {"focal", "context"}
            and any(code == "focal_hierarchy_breach" for code, _, _ in issues)):
        # Explain a measured failure only. Never change a verdict or add a candidate.
        try:
            from presentation_layout_diagnosis import stack_height_gap
            m["stack_height"] = stack_height_gap(group, m, stack_root, page.get("layout"))
        except (ImportError, *_ERRORS) as exc:
            m["stack_height"] = dict(status="not_assessable", advisory_only=True, error=type(exc).__name__)


def _next_actions(trials, copy_floor):
    # Keep the original action list as a prefix, including any copy lower bound.
    actions = sorted({t["action"] for t in trials})
    if copy_floor["minimum_excess"] and _ACTION["copy"] not in actions:
        actions.insert(0, _ACTION["copy"])
    extra = {b["action"] for t in trials for b in t.get("additional_blockers", ())}
    return actions + sorted(extra.difference(actions))


def _runtime(options):
    # Preflight memoizes the digest across pages. Each new solve must also
    # invalidate old failure receipts after an in-process runtime update.
    digest = unwrap(_engine_scripts_sha256)()
    return fingerprint([_SCHEMA, platform.platform(), platform.python_version(), digest,
                        {k: str(Path(v).resolve()) if v is not None else None for k, v in options.items()}])


def _seal(scope, index, reason):
    key = fingerprint([scope, index, "slot_capacity", reason])
    return hmac.digest(_SESSION, key.encode(), "sha256").hex()


def _prior_trials(prior, pid, scope):
    if not isinstance(prior, dict) or prior.get("schema") != _SCHEMA or not scope:
        return {}
    pages = prior.get("pages")
    if not isinstance(pages, list):
        return {}
    for page in pages:
        if not isinstance(page, dict) or page.get("page_id") != pid or page.get("scope") != scope:
            continue
        if not isinstance(page.get("trials"), list):
            break
        return {t["index"]: t for t in page["trials"] if isinstance(t, dict)
                and type(t.get("index")) is int and t.get("valid") is False
                and t.get("code") == "slot_capacity" and isinstance(t.get("reason"), str)}
    return {}


def _projection(author, plans, active):
    """Isolate expansion faults without shifting pages or dropping strict bindings.

    Ordinary preflight expands *all* pages before filtering by page_ids. Use
    text-only stand-ins for other unresolved pairs in this in-memory pass. Keep
    their original data for the document-wide binding walker, but never lower
    or render their visual items. The final whole-deck preflight rechecks all
    endpoints and demands identical SVGs. No projection can be returned.
    """
    if len(plans) == 1:
        return author
    trial = dict(author, pages=list(author["pages"]), relations=[])
    for p, i in plans:
        if p != active:
            other = author["pages"][p]
            blocks = list(other["blocks"])
            group = blocks[i]
            blocks[i] = {"id": group["id"], "block": "slide_header",
                         "title": other["id"], "metadata": {"binding_inputs": group["items"]}}
            trial["pages"][p] = dict(other, blocks=blocks)
    return trial


def _copy_floor(page, group):
    # Non-discretionary labels only. Extra generated headings, counters, dates
    # and punctuation may increase the real count. Never interpret a low floor
    # as independent proof of compliance or as permission to cut material.
    by_block, labels, chrome_total = {}, [], 0
    for block in page["blocks"]:
        if _kind(block) == "slide_header":
            parts = [_plain(block[k]) for k in ("kicker", "title", "subtitle", "takeaway")
                     if isinstance(block.get(k), str)]
            labels.extend(parts)
            by_block[block["id"]] = sum(map(len, parts))
    for item in group["items"]:
        try:
            parts = [text for _, text in _required(item)]
            # Option A telemetry: track numeric/axis/table-cell data chrome alongside raw required floor
            in_data = _kind(item) in {"evidence_table", "decision_matrix", "risk_mitigation_rows", "stage_table_with_rules", "ft_chart", "budget_bridge"}
            part_res = split_narrative_and_chrome([(t, in_data) for t in parts])
            labels.extend(parts)
            by_block[item["id"]] = sum(map(len, parts))
            chrome_total += part_res["data_chrome_chars"]
        except _ERRORS:
            # Let the canonical expander report invalid dates/rows/labels in
            # the appropriate trial, not abort a sibling page's diagnostics.
            by_block[item["id"]] = 0
    total = sum(by_block.values())
    lang = _detect_language_profile(labels)
    exemption = verbatim_reason(page)
    char_limit = profile_char_limit(
        resolve_copy_profile(page),
        section="backup" if is_backup_page(page) else "main",
        language=lang,
    )
    return dict(required_label_chars=total, data_chrome_chars=chrome_total, by_block=by_block, limit=char_limit,
                language_profile=lang, verbatim_reason=exemption, rendered=False,
                minimum_excess=0 if exemption or lang == "en" else max(0, total - char_limit))


def _can_fold(block):
    """One plain item per stage is also expressible as a subtitle."""
    rows = block.get("stages")
    return (_kind(block) == "chevron_flow" and isinstance(rows, list) and bool(rows)
            and all(isinstance(row, dict) and not {"subtitle", "metric", "badge", "icon"}.intersection(row)
                    and isinstance(row.get("items"), list) and len(row["items"]) == 1
                    and isinstance(row["items"][0], str) and row["items"][0].strip()
                    for row in rows))


def _calendar_focus(block):
    """An inclusive calendar window is not progress, execution or forecast."""
    if _kind(block) != "gantt_roadmap" or not block.get("status_date"):
        return None
    covered = []
    try:
        day = date.fromisoformat(block["status_date"])
        for index, task in enumerate(block["tasks"]):
            if {"tone", "progress", "baseline", "baseline_start", "baseline_end"}.intersection(task):
                return None
            if task.get("milestone"):
                if date.fromisoformat(task.get("date") or task["start"]) == day:
                    return None
                continue
            if date.fromisoformat(task["start"]) <= day <= date.fromisoformat(task["end"]):
                covered.append(index)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None  # Canonical expansion owns invalid-date diagnostics.
    return covered[0] if len(covered) == 1 else None


def _representations(original, resolved):
    """At most two equivalent representations per child.

    Move the original value rather than copying in a fact's current display value.
    The observer still checks the text demand of the original representation.
    """
    eligible = [j for j, (raw, parsed) in enumerate(zip(original["items"], resolved["items"]))
                if (_can_fold(raw) and _can_fold(parsed)) or (_can_move_notes(raw) and _can_move_notes(parsed))]
    for mask in product((False, True), repeat=len(eligible)):
        draft, parsed = deepcopy(original), deepcopy(resolved)
        transforms = []
        redundant = 0
        for raw, row in zip(draft["items"], parsed["items"]):
            index = _calendar_focus(row)
            if index is not None:
                raw["tasks"][index]["tone"] = row["tasks"][index]["tone"] = "focus"
                transforms.append({"kind": "calendar_window_only", "block_id": raw["id"],
                                   "target": f"tasks[{index}].tone", "status_date": row["status_date"],
                                   "execution_inferred": False, "recompute_from_intent_on_change": True})
        for j, apply in zip(eligible, mask):
            block = draft["items"][j]
            if _can_move_notes(block):
                if apply:
                    block["layout_mode"] = parsed["items"][j]["layout_mode"] = "below"
                    transforms.append({"kind": "table_notes_below", "block_id": block["id"],
                                       "from": "side", "to": "below"})
                continue
            if not apply:
                redundant += len(block["stages"])
                continue
            paths = []
            for n, (raw, row) in enumerate(zip(block["stages"], parsed["items"][j]["stages"])):
                raw["subtitle"] = raw.pop("items")[0]
                row["subtitle"] = row.pop("items")[0]
                paths.append({"from": f"stages[{n}].items[0]", "to": f"stages[{n}].subtitle"})
            transforms.append({"kind": "single_item_to_subtitle", "block_id": block["id"], "moves": paths})
        yield draft, parsed, transforms, redundant


def _alternatives(original, resolved):
    for draft, parsed, transforms, redundant in _representations(original, resolved):
        if original.get("relation") is not None:
            from presentation_multi_visual import generate_relation_candidates
            for choice, draft_node, parsed_node in generate_relation_candidates(draft, parsed):
                yield choice, draft_node, parsed_node, transforms, redundant
        else:
            base_draft = {k: v for k, v in draft.items() if k not in {"relation", "quality_gates"}}
            base_parsed = {k: v for k, v in parsed.items() if k not in {"relation", "quality_gates"}}
            for choice in _CHOICES:
                yield choice, {**base_draft, **choice}, {**base_parsed, **choice}, transforms, redundant


def _chart_roles(items, *, waterfall=False):
    """Only a stepped waterfall uses the bridge renderer's capacity checks."""
    roles = set()
    for item in items:
        kind = _kind(item)
        if kind == "budget_bridge":
            roles.add(item["focus_role"])
            continue
        chart = item if kind == "ft_chart" else item.get("figure") if kind == "annotated_figure" else None
        if not isinstance(chart, dict) or (kind == "annotated_figure" and chart.get("type") != "chart"):
            continue
        if not waterfall or (chart.get("asset") in ("chart.waterfall", "waterfall")
                             and isinstance(chart.get("data"), dict) and "steps" in chart["data"]):
            roles.add(item["focus_role"])
    return roles


def _width_pressure(trial, items):
    """Name the affected role only when saved diagnostics identify one child."""
    # A warm slot-capacity hit keeps its reason, but not the renderer's node ID.
    # Use identical evidence on cold runs so the extra proposals can be replayed.
    if trial["code"] == "slot_capacity":
        return None
    metrics = trial.get("metrics", {})
    refs = [trial.get("diagnostic", {}).get("node_id"), trial.get("field_capacity", {}).get("field")]
    refs.extend(metrics.get("missing_fields", ()))
    refs.extend(metrics.get("ellipsis", ()))
    for collision in metrics.get("conflicts", ()):
        if isinstance(collision, dict):
            refs.extend(collision.get("ids", ()))
    roles = set()
    # Account for names such as 'chart' and 'chart--detail' on the same page.
    order = sorted(items, key=lambda b: len(b["id"]), reverse=True)
    for ref in refs:
        if not isinstance(ref, str):
            continue
        for child in order:
            name = child["id"]
            if ref == name or ref.startswith((name + ".", name + "--", name + " (", name + "#")):
                roles.add(child["focus_role"])
                break
    if (not roles and "chart_asset" not in trial.get("diagnostic", {})
            and trial["code"] in {"chart_label_capacity", "waterfall_capacity"}):
        roles.update(_chart_roles(items, waterfall=trial["code"] == "waterfall_capacity"))
    if len(roles) == 1:
        return roles.pop()
    return "ambiguous" if roles else None


def _width_blocked(trial):
    blocked = {"copy_budget", "non_native", "unmeasured", "text_frame_occluded"}
    return trial["code"] in blocked or any(
        b["code"] in blocked for b in trial.get("additional_blockers", ()))


def _chart_canvas_bracket(left, right, items):
    """The chart and its sibling can both fail before measured marks are available."""
    roles = _chart_roles(items)
    if len(roles) != 1:
        return False
    chart, diagram = (left, right) if "focal" in roles else (right, left)
    # Only the diagram receives the generated canvas_width argument. The
    # field name survives the compact signed cache record of slot failures.
    return (diagram["code"] == "slot_capacity" and diagram.get("reason", "").partition(" ")[0] == "canvas_width"
            and chart["code"] == "insufficient_space" and chart.get("stage") == "render_validation"
            and chart.get("reason", "").partition(" ")[0] == "chart")


def _width_bounds(trials, items):
    pos = next(i for i, b in enumerate(items) if b["focus_role"] == "focal")
    splits = []
    for trial in trials:
        weights = trial["candidate"].get("ratios")
        if weights:
            splits.append((Fraction(weights[pos], sum(weights)), _width_pressure(trial, items), trial))
    splits.sort(key=lambda row: row[0])
    return pos, splits


def _split_choice(share, pos):
    weights = [share.numerator, share.denominator - share.numerator]
    return {"block": "split", "ratios": weights if pos == 0 else weights[::-1]}


def _width_steps(trials, items):
    """Probe actual failure transitions. Width feasibility need not be monotone."""
    pos, splits = _width_bounds(trials, items)
    if len(splits) < 2:
        return
    centers, interiors, partial = [], [], []
    for (lo, a, left), (hi, b, right) in zip(splits, splits[1:]):
        if _width_blocked(left) or _width_blocked(right):
            continue
        origin = dict(kind="bracket", from_indices=[left["index"], right["index"]])
        mid = (lo + hi) / 2
        if a in (None, "focal") and b in (None, "context") and _chart_canvas_bracket(left, right, items):
            a, b = "focal", "context"
            origin["kind"] = "capacity_bracket"
        if a == "focal" and b == "context":
            # Four interior points minimize the largest unsampled gap between
            # failed bounds. Probe near the middle first if several gaps compete.
            delta = (hi - lo) / 5
            centers.append((lo + 2 * delta, origin))
            interiors.extend((lo + n * delta, origin) for n in (3, 1, 4))
        elif left["code"] != right["code"] and (
                (a == "focal" and b is None) or (a is None and b == "context")):
            partial.append((mid, dict(origin, kind="transition")))
    # Extend the upper edge only if the widest focal track still fails on its
    # own fields. Keep at least 30% for context and never shrink focal below 1/3.
    previous, _, anchor = splits[-2]
    end, side, last = splits[-1]
    if side == "focal" and not (_width_blocked(anchor) or _width_blocked(last)):
        origin = dict(kind="focal_edge", from_indices=[anchor["index"], last["index"]])
        centers.extend((end + step * (end - previous), origin) for step in (.25, .5))
    seen = set()
    for share, evidence in centers + interiors + partial:
        step = round(100 * share)
        if step in seen or not 1 / 3 <= step / 100 <= .70 or any(math.isclose(step / 100, x) for x, _, _ in splits):
            continue
        seen.add(step)
        yield _split_choice(Fraction(step, 100), pos), evidence
        if len(seen) == 4:
            break


def _width_refinements(variants, plan):
    """Try at most four additional splits per unsolved equivalent representation."""
    def blocked(trials):
        if any(t["layer"] in {"contract", "evidence", "editability"} for t in trials):
            return True
        measured = [t for t in trials if "metrics" in t]
        return bool(measured) and all(_width_blocked(t) for t in measured)

    # Height fallback can make the stack pass or expose later copy failures.
    # Preserve the width evidence of the uncompressed proposals in either case.
    ordinary = [t for t in plan["trials"] if not _compressed(t)]
    if any(t["valid"] for t in ordinary) or plan["copy_floor"]["minimum_excess"] or blocked(ordinary):
        return
    stride = len(_CHOICES)
    for start in range(0, len(variants), stride):
        trials = [t for t in ordinary if start <= t["index"] < start + stride]
        if len(variants) > stride and blocked(trials):
            continue
        _, draft, resolved, transforms, redundant = variants[start]
        for choice, origin in _width_steps(trials, resolved["items"]):
            yield (choice, {**draft, **choice}, {**resolved, **choice}, transforms, redundant), origin


def _height_demand(trial, item):
    """An expansion failure can report a measured height without producing SVG."""
    if trial.get("stage") == "expand" and trial["code"] == "insufficient_space":
        prefix = f"{item['id']} ({_kind(item)}): insufficient space for "
        reason = trial["reason"]
        if reason.startswith(prefix):
            match = re.fullmatch(r"[^,]+, need ([0-9]+)px height", reason[len(prefix):])
            if match:
                return int(match[1])
    return 0


def _gutter_step(trials, items):
    """Use an exact midpoint only after interior trials confirm both pressures."""
    pos, bounds = _width_bounds([t for t in trials if "width_refinement" not in t], items)
    if len(bounds) != len(_CHOICES) - 1:
        return
    for (lo, a, left), (hi, b, right) in zip(bounds, bounds[1:]):
        if (a, b) != ("focal", "context"):
            continue
        refs = [left["index"], right["index"]]
        interior = [t for t in trials if t.get("width_refinement", {}).get("from_indices") == refs]
        if {"focal", "context"} <= {_width_pressure(t, items) for t in interior}:
            # Releasing the gap changes both widths. Retain the original
            # bracket, not a rounded interior point measured at a different gap.
            return _split_choice((lo + hi) / 2, pos), dict(
                kind="gutter_bracket", from_indices=refs, witness_indices=sorted(t["index"] for t in interior))
    for role, side in (("focal", bounds[::-1]), ("context", bounds)):
        share, owner, edge = side[0]
        _, nearby, previous = side[1]
        old, new = previous.get("metrics", {}), edge.get("metrics", {})
        # At the widest regular track the same child still truncates, but
        # widening it restored characters without losing another field.
        if (owner == nearby == role and edge["code"] == previous["code"] == "incomplete_copy"
                and new.get("ellipsis") and not edge.get("additional_blockers")
                and set(new["missing_fields"]) <= set(old["missing_fields"])
                and old["rendered_svg_chars"] < new["rendered_svg_chars"]):
            return _split_choice(share, pos), dict(
                kind="gutter_copy", from_indices=[previous["index"], edge["index"]], role=role)
        # A fixed height error alone does not imply sensitivity to width.
        item = items[pos if role == "focal" else 1 - pos]
        need = _height_demand(edge, item)
        if need:
            for _, _, narrower in side[1:]:
                if _height_demand(narrower, item) > need:
                    return _split_choice(share, pos), dict(
                        kind="gutter_height", from_indices=[narrower["index"], edge["index"]], role=role)


def _gutter_refinements(variants, plan):
    """After every ordinary and height fallback has failed, try at most one split per page."""
    if plan["copy_floor"]["minimum_excess"] or any(
            t["valid"] or t["layer"] in {"contract", "evidence", "editability"} or _width_blocked(t)
            for t in plan["trials"]):
        return
    stride = len(_CHOICES)
    for start in range(0, len(variants), stride):
        trials = [t for t in plan["trials"] if not _compressed(t)
                  and start <= t.get("width_refinement", {}).get("from_indices", [t["index"]])[0] < start + stride]
        _, draft, resolved, transforms, redundant = variants[start]
        proposed = _gutter_step(trials, resolved["items"])
        if proposed:
            choice, origin = proposed
            # One minimum body em remains between slots (0.75 pt per logical pixel).
            choice["column_gap"] = math.ceil(_BODY_MIN_PT / .75)
            yield (choice, {**draft, **choice}, {**resolved, **choice}, transforms, redundant), origin
            return


def _inner_refinements(variants, plan, group):
    """Only extend a measured two-column trend toward an explicit hierarchy floor.

    A slope is a proposal, never proof of fit. Try the midpoint first, then
    the boundary only if remeasurement still shows the same shrinking gap.
    """
    from presentation_multi_visual import effective_quality_gates

    items = group["items"]
    roles = [item.get("focus_role") for item in items]
    if (not group.get("relation") or group["relation"] == "parallel_compare"
            or len(roles) != 2 or set(roles) != {"context", "focal"}):
        return
    gates = effective_quality_gates(group) or {}
    floor = gates.get("min_focal_share")
    if not floor or not gates.get("max_unused_inner"):
        return
    lower = max(Fraction(str(floor)), Fraction(str(gates.get("min_item_share") or 0)))
    if gates.get("max_peer_share_ratio"):
        lower = max(lower, 1 / (1 + Fraction(str(gates["max_peer_share_ratio"]))))
    half = Fraction(1, 2)
    if lower >= half or plan["copy_floor"]["minimum_excess"]:
        return
    trials = plan["trials"]
    if any(t["valid"] or _width_blocked(t) or t["layer"] in {"contract", "evidence"} for t in trials):
        return
    pos = roles.index("focal")
    key = items[1 - pos]["id"]

    def gap(t):
        if (t.get("code") != "inner_void_excess" or t.get("additional_blockers") or _compressed(t)
                or t["candidate"]["block"] != "split"):
            return None
        metrics = t["metrics"]
        if any(check["gate"] == "max_unused_inner" and check["status"] == "rejected"
               and check["item_ids"] == [key] for check in metrics["quality_checks"]):
            return metrics["inner_space"][key]["unused_fraction"]
        return None

    splits = []
    for t in trials:
        loss = gap(t)
        if loss is not None:
            ratios = t["candidate"]["ratios"]
            splits.append((Fraction(ratios[pos], sum(ratios)), loss, t))
    # Never combine different note placements or subtitle transformations.
    for share, loss, anchor in sorted(splits, key=lambda s: (s[1], s[2]["index"])):
        if share != half:
            continue
        wider = [(w, v, t) for w, v, t in splits if w > share and t["transforms"] == anchor["transforms"]]
        if not wider:
            continue
        _, larger, witness = min(wider, key=lambda s: s[0])
        if larger <= loss:
            continue
        meta, draft, resolved, transforms, redundant = variants[anchor["index"]]
        for step, target in (("midpoint", (share + lower) / 2), ("minimum", lower)):
            weights = _split_choice(target, pos)
            refs = [witness["index"], anchor["index"]]
            if step == "minimum":
                refs.append(trials[-1]["index"])
            evidence = dict(kind="inner_space", step=step, item_id=key, min_focal_share=float(lower),
                            from_indices=refs)
            yield ({**meta, **weights}, {**draft, **weights}, {**resolved, **weights}, transforms, redundant), evidence
            observed = gap(trials[-1])
            if observed is None or observed >= loss:
                return
            loss = observed
        return


def _chart_void_width(trial, item, limit):
    """Estimate the width needed by a single, full-width chart in a tall row."""
    from presentation_ui_blocks import automatic_chart_blocks

    key = item["id"]
    if (trial.get("code") != "inner_void_excess" or trial.get("additional_blockers") or not limit
            or key not in automatic_chart_blocks({"blocks": [item]})
            or item.get("heading") or item.get("focus_tag")
            or (item.get("options") or {}).get("note") or (item.get("data") or {}).get("annotations")):
        return None
    metrics = trial["metrics"]
    boxes = metrics["inner_space"]
    slots = metrics["slots"]
    if (len(slots) != 3 or set(boxes) != set(slots)
            or any(box["status"] != "measured" or (bid != key and box["unused_fraction"] > limit)
                   for bid, box in boxes.items())
            or not any(c["gate"] == "max_unused_inner" and c["status"] == "rejected" and c["item_ids"] == [key]
                       for c in metrics["quality_checks"])):
        return None
    # W and w are outer and child widths. At a constant chart aspect ratio
    # w/h, reaching (1-limit) * H requires that height times w/h, plus W-w.
    box = boxes[key]
    width, height = box["child_xywh"][2:]
    wrap_width, wrap_height = box["wrapper_xywh"][2:]
    outer = slots[key][2]
    if (not 0 < height < wrap_height or not 0 < width <= outer
            or not math.isclose(width, wrap_width, abs_tol=1e-6)):
        return None
    target = outer - width + (1 - limit) * wrap_height * width / height
    total = sum(Fraction(str(slot[2])) for slot in slots.values())
    if not outer < math.ceil(target) < total:
        return None
    return (Fraction(math.ceil(target)) / total,
            dict(max_unused_inner=limit, estimated_width_px=round(target, 6),
                 target_width_px=math.ceil(target), total_slot_width_px=float(total)))


def _nested_item_lock_failures(contracts, author, page_index, block_index):
    """A nested alternative can move a locked item away from its JSON Pointer."""
    if not author or not author.get("locks"):
        return False
    from presentation_document import _locks
    root = f"/pages/{page_index}/blocks/{block_index}"
    paths = set()
    for path, _ in _locks(author):
        if path == root + "/items" or path.startswith(root + "/items/"):
            paths.add(path)
        elif (root + "/ratios/").startswith(path + "/") or path.startswith(root + "/ratios/"):
            return False
    errors = {prefix + path for path in paths
              for prefix in ("missing JSON Pointer ", "lock does not match current value at ")}
    return all(t["candidate"]["topology"] in {"l_left", "l_right", "t_layout", "inverted_t"}
               and t["code"] == "invalid_contract" and t.get("stage") == "expand"
               and t.get("reason") in errors and not t.get("additional_blockers") for t in contracts)


def _three_width_refinements(group, resolved, plan, *, author=None, page_index=None, block_index=None):
    """Exhausted three-item search: one hierarchy row and at most one measured correction."""
    from presentation_multi_visual import effective_quality_gates, focused_columns

    roles = [item.get("focus_role") for item in group["items"]]
    gates = effective_quality_gates(group) or {}
    floor = gates.get("min_focal_share")
    trials = plan["trials"]
    if (group.get("relation") in {None, "parallel_compare"} or roles.count("focal") != 1
            or roles.count("context") != 2 or not floor or floor <= 1 / 3
            or plan["copy_floor"]["minimum_excess"]
            or any(t["valid"] or _width_blocked(t) or t["layer"] == "evidence" for t in trials)):
        return
    # Pick a single representation with capacity evidence. Prefer measured
    # columns to nested layouts, independent of cache or evaluation order.
    capacity = [t for t in trials if t["layer"] == "capacity"
                and all(b["layer"] == "capacity" for b in t.get("additional_blockers", ()))]
    contracts = [t for t in trials if t["layer"] == "contract"]
    if contracts:
        # Only the unchanged flat row proved that all locks and content pass.
        # The next candidate changes ratios alone and must pass preflight again.
        order = [item["id"] for item in group["items"]]
        capacity = [t for t in capacity if t["candidate"]["topology"] == "split"
                    and not t["transforms"] and not t.get("additional_blockers")
                    and t["code"] == "focal_hierarchy_breach"
                    and list(t.get("metrics", {}).get("slots", {})) == order]
        if not capacity or not _nested_item_lock_failures(contracts, author, page_index, block_index):
            return
    if not capacity:
        return
    anchor = min(capacity, key=lambda t: ("metrics" not in t, t["candidate"]["topology"] != "split",
                                          t["redundant_cards"], len(t["transforms"]), t["index"]))
    for draft, parsed, transforms, redundant in _representations(group, resolved):
        if transforms != anchor["transforms"]:
            continue
        share = Fraction(str(floor))
        row = focused_columns(draft, parsed, share)
        if row is None:
            return
        item = parsed["items"][roles.index("focal")]
        first = dict(kind="three_columns", step="focal_minimum", item_id=item["id"],
                     from_indices=[anchor["index"]], min_focal_share=floor)
        yield (*row, transforms, redundant), first
        measured = trials[-1]
        if measured.get("width_refinement") != first:
            return
        proposal = _chart_void_width(measured, item, gates.get("max_unused_inner"))
        if proposal and proposal[0] > share:
            row = focused_columns(draft, parsed, proposal[0])
            if row:
                yield (*row, transforms, redundant), {
                    **first, "step": "measured_chart", "from_indices": [measured["index"]], **proposal[1]}
        return


def _solve_page(author, resolved, plans, p, i, options, identity, prior, raw_group=None):
    page = author["pages"][p]
    before_solve = page["blocks"][i]
    original = raw_group if raw_group is not None else before_solve
    pid = page["id"]
    is_legacy_pair = (
        original.get("relation") is None
        and not original.get("quality_gates")
        and len(original["items"]) == 2
        and sorted(str(c.get("focus_role")) for c in original["items"]) == ["context", "focal"]
    )
    counts = dict(measured=0, cache_hits=0, deprioritized=0)
    plan: dict = {"page_id": pid, "choice": None, "trials": [], "first_feasible_at": None, **counts}
    if original.get("relation") is not None:
        plan["relation"] = original["relation"]
    probe = _projection(author, plans, p)
    plan["copy_floor"] = _copy_floor(resolved, resolved["blocks"][i])
    variants = list(_alternatives(original, resolved["blocks"][i]))
    # Deterministic relation topology order (legacy offline logistic scorer archived).
    scores = [None] * len(variants)
    base_count = len(variants)
    order = list(range(base_count))
    ranks = [score for score in scores if score is not None]
    if len(ranks) == base_count:
        order.sort(key=lambda j: -ranks[j])
    base = fingerprint([identity, pid, author])
    scope = None
    measured_tokens = None
    past = {}
    row_layout = {}

    def queue():
        # Keep all original trials, even those ranked behind the first success.
        while order:
            j = order.pop(0)
            yield j, scores[j], None
        if not is_legacy_pair:
            # The same preflight validates every JSON Pointer lock. Unrelated
            # locks (e.g. the audience) impose no restriction on slot widths.
            refinements = (_three_width_refinements(original, resolved["blocks"][i], plan,
                                                     author=author, page_index=p, block_index=i)
                           if len(original["items"]) == 3 else _inner_refinements(variants, plan, original))
            for variant, evidence in refinements:
                variants.append(variant)
                yield len(variants) - 1, None, evidence
            if (len(original["items"]) == 2 and not plan["copy_floor"]["minimum_excess"]
                    and not any(t["valid"] or _width_blocked(t) or t["layer"] in {"contract", "evidence"}
                                for t in plan["trials"])):
                from presentation_stack_reflow import replay_scope, stack_refinements
                frame = replay_scope(resolved, i, measured_tokens, options.get("asset_root"))
                for variant, evidence in stack_refinements(variants, plan, original, frame):
                    variants.append(variant)
                    yield len(variants) - 1, None, evidence
            if not any(t["valid"] for t in plan["trials"]):
                from presentation_mixed_layout import mixed_refinements
                for variant, evidence in mixed_refinements(original, variants, plan, row_layout, _chart_void_width):
                    variants.append(variant)
                    yield len(variants) - 1, None, evidence
            return
        for refine in (_width_refinements, _gutter_refinements):
            start = len(variants)
            added = list(refine(variants[:base_count], plan))
            variants.extend(v for v, _ in added)
            order.extend(range(start, len(variants)))
            order.sort(key=lambda j: j in past)
            while order:
                j = order.pop(0)
                # Refined widths have no learned ordering prior.
                yield j, None, added[j - start][1]

    def proof_for(j, reason):
        # Different relations and refinements can put different widths at
        # the same index. Bind every negative result to its lowered candidate.
        bound = fingerprint([scope, variants[j][1]])
        return _seal(bound, j, reason)

    # Keep the actual selected render available for bounded post-selection
    # refinements. Neither refinement adds a width candidate or cache proof.
    charts = len(original["items"]) == 2 and any(_kind(item) == "ft_chart" for item in original["items"])
    kinds = [_kind(c) for c in original["items"]]
    # Keep a natural terminal stack only when a single automatic chart leads
    # the argument. The fixed template, item order and binding scope stay live.
    brief = author.get("brief", {})
    stack_chart = (charts and i == 1 and len(page["blocks"]) == 2 and _kind(page["blocks"][0]) == "slide_header"
                   and original.get("relation") not in {None, "parallel_compare"} and not author.get("locks")
                   and options.get("template_root", DEFAULT_TEMPLATE) in (DEFAULT_TEMPLATE, str(DEFAULT_TEMPLATE))
                   and options.get("tokens") is None and isinstance(brief, dict)
                   and brief.get("design_profile") is None and brief.get("theme_pack") is None
                   and any(_kind(c) == "ft_chart" and c.get("focus_role") == "focal" for c in original["items"])
                   and any(_kind(c) in DIAGRAM_BLOCKS and c.get("focus_role") == "context"
                           for c in original["items"]))
    fixed_table = (len(kinds) == 3 and "evidence_table" in kinds and "ft_chart" in kinds
                   and any(k in DIAGRAM_BLOCKS for k in kinds))
    tables = fixed_table or (len(kinds) == 3 and kinds.count("evidence_table") >= 2)
    snapshots = {}
    stack_marks = {}
    stack_records = {}
    focal_diagram = None
    if (charts and original.get("relation") not in {None, "parallel_compare"}
            and any(_kind(it) == "ft_chart" and it.get("focus_role") == "context" for it in original["items"])):
        focal = next((it["id"] for it in original["items"]
                      if _kind(it) in DIAGRAM_BLOCKS and it.get("focus_role") == "focal"), None)
        if focal:
            focal_diagram = dict(item_id=focal, chart_id=next(it["id"] for it in original["items"]
                                                              if _kind(it) == "ft_chart"))

    def render(candidate, *, capture_row=False):
        nonlocal measured_tokens
        paint = {}
        stack_root = None

        def observe(**kw):
            nonlocal stack_root
            if capture_row:
                paint["row"] = {k: kw[k] for k in ("layout_report", "scene", "tokens", "facts")}
            if candidate["block"] == "stack":
                # The lowered page retains the pinned footer's minimum gap.
                stack_root = (kw.get("page") or {}).get("layout")
                if charts and not is_legacy_pair:
                    paint["stack_marks"] = {}
                # Optional observations may be unavailable. Keep the measured
                # candidate in that case, and skip only the post-selection step.
                values = kw.get("tokens")
                if (stack_chart and "joint_reflow" not in candidate and isinstance(values, dict)
                        and values.get("canvas") and values.get("theme_pack") is None
                        and isinstance(kw.get("scene"), dict)):
                    paint.update(svg=kw["svg"], layout=kw["layout_report"], scene=kw["scene"])
            # A single native table can also be the independent column of
            # an L layout. Never reach inside a stacked pair to enlarge it.
            if ((charts or tables) and candidate["block"] == "split"
                    and (len(candidate["items"]) == len(original["items"])
                         or (fixed_table and any(_kind(c) == "evidence_table" for c in candidate["items"])))):
                paint.update(svg=kw.get("svg"), layout=kw.get("layout_report"), scene=kw.get("scene"))
                if tables:
                    paint.update(page=kw["page"], tokens=kw["tokens"], facts=kw["facts"])
                    if fixed_table:
                        paint["fixed_table"] = next(c["id"] for c in candidate["items"] if _kind(c) == "evidence_table")
            if focal_diagram:
                paint["focal_record"] = dict(focal_diagram)
            return _observe(resolved, resolved["blocks"][i], stack_marks=paint.get("stack_marks"),
                            focal_record=paint.get("focal_record"), **kw)

        page["blocks"][i] = candidate
        result = preflight_document(probe, page_ids=[pid], **{**options, "collect_all_errors": True}, page_observer=observe)
        measured_tokens = result["tokens_sha256"]
        data = result["pages"][0]
        if "svg" in paint:
            paint.update(warnings=data.get("warnings"), canvases=data.get("canvas_svgs", []))
        return fingerprint([base, result["tokens_sha256"], result["source_bindings"]]), data, paint, stack_root

    for index, score, evidence in queue():
        choice, candidate, _, transforms, redundant = variants[index]
        trial: dict = {"index": index, "candidate": deepcopy(choice), "predicted_fit": score,
                       "transforms": transforms, "redundant_cards": redundant}
        if evidence:
            trial["height_refinement" if evidence["kind"] == "stack_reflow" else "width_refinement"] = evidence
        plan["trials"].append(trial)
        old = past.get(index)
        if old:
            proof = proof_for(index, old["reason"])
            if old.get("proof") == proof:
                _reject(trial, "slot_capacity", "capacity", old["reason"])
                trial.update(cache="verified_failure", proof=proof)
                counts["cache_hits"] += 1
                continue
            trial["cache"] = "order_hint_only"
            counts["deprioritized"] += 1
        counts["measured"] += 1
        try:
            observed, data, paint, stack_root = render(candidate, capture_row=(evidence or {}).get("step") == "focal_minimum")
        except _ERRORS as exc:
            _failure(trial, str(exc), "expand")
            continue
        if scope is None:
            # Require a fresh render-path observation. New processes only use
            # matching failures as queue hints, never skip from untrusted JSON.
            scope = plan["scope"] = observed
            past = _prior_trials(prior, pid, scope)
            order.sort(key=lambda j: j in past)
        elif observed != scope:
            raise ValueError("source or rendering tokens changed during composition")
        _assess(trial, data, group=original, stack_root=stack_root)
        if "row" in paint and trial.get("code") == "inner_void_excess":
            # Keep this observation local. A different row or a pasted report
            # cannot supply the intrinsic column measurements for this page.
            row_layout[index] = paint["row"]
        if trial["valid"] and evidence and "table_node_id" in evidence:
            from presentation_mixed_layout import verify_table_lines
            if not verify_table_lines(evidence, data.get("layout")):
                _reject(trial, "insufficient_space", "capacity", "table heading or cells no longer fit one line")
        if "stack_marks" in paint:
            stack_marks[index] = paint.pop("stack_marks")
        if "height_refinement" in trial:
            from presentation_stack_reflow import reflow_regression
            info = trial["height_refinement"]
            for node in (data.get("layout") or {}).get("nodes", ()):
                if node["id"] == original["id"] and "joint_height_px" in node.get("metadata", {}):
                    info["target_height_px"] = node["metadata"]["joint_height_px"]
            source_index, = info["from_indices"]
            anchor = next(t for t in plan["trials"] if t["index"] == source_index)
            issue = reflow_regression(trial, anchor, stack_marks)
            if issue:
                _reject(trial, *issue)
        if trial["valid"] and (not evidence or tables):
            if ("svg" in paint and not _compressed(trial)
                    and (candidate["block"] != "stack" or not transforms)):
                snapshots[index] = paint
            elif candidate["block"] == "stack" and "focal_record" in paint and _compressed(trial):
                stack_records[index] = paint["focal_record"]
        if trial["valid"] and plan["first_feasible_at"] is None:
            plan["first_feasible_at"] = counts["measured"]
    plan.update(counts)
    if scope:
        for trial in plan["trials"]:
            if trial.get("code") == "slot_capacity" and not _compressed(trial):
                trial["proof"] = proof_for(trial["index"], trial["reason"])
    eligible = [t for t in plan["trials"] if t["valid"]]
    plan["feasible_count"] = len(eligible)
    if eligible:
        best, decision = _select_trial(eligible)
        best, decision = _prefer_focal_stack(eligible, best, decision, snapshots, stack_records)
        best, plan["selection"] = _prefer_focal_wrap(eligible, best, decision, snapshots)
        plan["choice"] = best["candidate"]
        plan["transforms"] = best["transforms"]
        plan["redundant_cards"] = best["redundant_cards"]
        plan["metrics"] = best["metrics"]
        group = deepcopy(variants[best["index"]][1])
        if "focal_wrap" in plan["selection"]:
            # An oversized auxiliary chart was the reason for switching rows.
            plan["chart_expansion"] = dict(base_trial_index=best["index"], attempts=[], selected=None,
                                           preflights=0, skipped="preserve_focal_wrap")
        elif best["index"] in snapshots:
            note: dict = {
                "base_trial_index": best["index"], "attempts": [], "selected": None, "preflights": 0,
            }
            plan["table_expansion" if tables else "chart_expansion"] = note

            def remeasure(candidate):
                nonlocal observed
                observed, data, paint, _ = render(candidate)
                if observed != scope:
                    raise ValueError("source or rendering tokens changed during composition")
                trial = {}
                _assess(trial, data, group=original)
                return trial, paint

            try:
                if tables:
                    from presentation_table_expansion import expand_table_text as expand
                    if fixed_table and author.get("locks"):
                        note["skipped"] = "locked_component"
                    elif author.get("locks"):
                        from presentation_document import _locks
                        members = [f"/pages/{p}/blocks/{i}/items/{k}/" for k in range(len(group["items"]))]
                        if any(m.startswith(path + "/") for path, _ in _locks(author) for m in members):
                            note["skipped"] = "locked_component"
                else:
                    from presentation_chart_expansion import expand_chart_height as expand
                improved = None if "skipped" in note else expand(
                    resolved, i, group, best["metrics"], snapshots[best["index"]], remeasure, note)
                if improved:
                    group, plan["metrics"] = improved
            except Exception as exc:
                if observed != scope or isinstance(exc, MemoryError):
                    raise
                note.update(selected=None, error=type(exc).__name__)
                if note["attempts"]:
                    note["attempts"][-1].setdefault("outcome", "unmeasured")
        page["blocks"][i] = group
    else:
        page["blocks"][i] = before_solve
        plan["failures"] = dict(Counter(t["code"] for t in plan["trials"]))
        plan["next_actions"] = _next_actions(plan["trials"], plan["copy_floor"])
        from presentation_multi_visual import build_recovery_plan
        plan["recovery_plan"] = build_recovery_plan(
            original, plan["trials"], plan["copy_floor"], resolved["blocks"][i]["items"],
        )
    return plan


def _diagnose_failures(pending, report, document, resolved, plans, options):
    """The optional controls cannot replace a search error or authorize output."""
    report["diagnostic_preflights"] = 0
    for p, i, plan, base in pending:
        note: dict = {"stage": "after_candidate_search", "outcome": "unresolved",
                      "preflights": 0, "controls": [], "scope_check": "unobserved"}
        try:
            from presentation_layout_diagnosis import diagnose_failure
            diagnose_failure(document, resolved, plans, p, i, plan, base, options, note)
        except Exception as exc:
            # Retain partial observations and their cost. An auxiliary failure,
            # including a missing module, must not hide a sibling page's errors.
            if isinstance(exc, MemoryError):
                raise
            note.update(outcome="unresolved", error={"kind": type(exc).__name__, "reason": str(exc)},
                        first_step={"code": "diagnostic_error", "action": "inspect_renderer_or_resource"})
        plan["diagnosis"] = note
        report["diagnostic_preflights"] += note["preflights"]


def solve_auto_layout(document, *, template_root=DEFAULT_TEMPLATE, tokens=None, asset_root=None,
                      source_root=None, prior=None):
    """Return a normal computed author and trial report. No writing, no input mutation."""
    report = {"schema": _SCHEMA, "valid": False, "pages": [], "measured": 0,
              "cache_hits": 0, "deprioritized": 0, "semantic_quality": "not_assessed",
              "scope": "finite two- or three-block SVG search. Final PPTX visibility and facts require review."}
    options = dict(template_root=template_root, tokens=tokens, asset_root=asset_root, source_root=source_root)
    stage = "input"
    try:
        plans = _plans(document)
        author = deepcopy(document)
        raw_groups = {}
        # No auto_layout survives into either the validator or the returned author.
        # Keep all pages and fact references live for strict cross-page bindings.
        for p, i in plans:
            raw_groups[(p, i)] = deepcopy(author["pages"][p]["blocks"][i])
            grp = author["pages"][p]["blocks"][i]
            grp["block"] = "stack"
            grp.pop("relation", None)
            grp.pop("quality_gates", None)
            for item in grp.get("items", ()):
                if isinstance(item, dict) and item.get("focus_role") == "equal":
                    item.pop("focus_role", None)
        resolved, _ = resolve_document_fact_bindings(author, evaluate_facts(author), enforce_strict=True)
        for p, _ in plans:
            for header in resolved["pages"][p]["blocks"]:
                if _kind(header) != "slide_header":
                    continue
                claim, highlight = header.get("takeaway"), header.get("takeaway_highlight")
                if (isinstance(claim, str) and isinstance(highlight, str)
                        and highlight.strip() and highlight not in claim):
                    reason = (f"{header['id']}: takeaway_highlight must be a contiguous substring "
                              "of takeaway after resolving facts")
                    _reject(report, "unmatched_takeaway_highlight", "contract", reason)
                    report.update(stage=stage, page_id=resolved["pages"][p]["id"], block_id=header["id"])
                    raise AutoLayoutError(reason, report)
        version = report["runtime_sha256"] = _runtime(options)
        report["intent_sha256"] = fingerprint(document)
        # The normalized stack no longer contains the relation, gate settings
        # or equal roles. Keep them and the actual local asset bytes in scope.
        version = fingerprint([version, report["intent_sha256"], _page_external_file_hashes(document, asset_root)])
        stage = "search"
        pending = []
        for p, i in plans:
            plan = _solve_page(author, resolved["pages"][p], plans, p, i, options, version, prior, raw_group=raw_groups[(p, i)])
            report["pages"].append(plan)
            for key in ("chart_expansion", "table_expansion"):
                if key in plan:
                    report["expansion_preflights"] = report.get("expansion_preflights", 0) + plan[key]["preflights"]
            for key in ("measured", "cache_hits", "deprioritized"):
                report[key] += plan[key]
            if not plan["choice"]:
                # _solve_page restored its input. Keep the same scope base
                # before a later page materializes another choice.
                pending.append((p, i, plan, fingerprint([version, plan["page_id"], author])))
        failed = [page["page_id"] for page in report["pages"] if not page["choice"]]
        if failed:
            _diagnose_failures(pending, report, document, resolved, plans, options)
            raise AutoLayoutError(f"no eligible auto_layout candidate on pages {failed}", report)
        stage = "verify"
        final = preflight_document(author, **options, page_observer=lambda svg, **_: hashlib.sha256(svg.encode()).hexdigest())
        by_id = {p["page_id"]: p for p in final["pages"]}
        for page in final["pages"]:
            if not page["valid"]:
                raise ValueError(f"{page['page_id']}: {page['error']}")
        for page in report["pages"]:
            if by_id[page["page_id"]]["measurement"] != page["metrics"]["svg_sha256"]:
                raise ValueError(f"{page['page_id']}: rendered content changed during composition")
        report.update(valid=True, author_sha256=final["input_sha256"], tokens_sha256=final["tokens_sha256"])
        return author, report
    except AutoLayoutError:
        raise
    except _ERRORS as exc:
        _failure(report, str(exc), stage)
        raise AutoLayoutError(str(exc), report) from exc
