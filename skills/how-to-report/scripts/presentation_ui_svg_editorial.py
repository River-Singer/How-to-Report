"""Editorial SVG Composition Blocks (Phase B — Dual-Track Illustration Layout).

Four mid-level Storybook UI blocks that compose AI-drawn SVG artwork/illustrations
with engine-measured native PowerPoint typography, leader callouts, and WCAG-verified
scrim panels:
  1. ui.editorial_split         — Magazine split: structured argument cards + cover/contain SVG artwork
  2. ui.annotated_illustration  — Illustration + auto-sorted native PowerPoint callouts + exact vector leader lines
  3. ui.hero_backdrop           — Full-bleed cover SVG backdrop + WCAG AA translucent scrim + hero typography
  4. ui.spot_card_grid          — 2–4 column editorial cards with uniform-height bespoke spot SVG illustrations

All four compile strictly to pure `presentation_layout.py` trees (zero bypassed frame hacks).
"""
from __future__ import annotations

import copy
import math
import re

from presentation_canvas_svg import ALIGN_SPECS, inspect_canvas_svg
from presentation_content_diagnostics import (
    ensure_safe_scrim_opacity,
    worst_case_scrim_contrast,
)
from presentation_ui_diagrams import _tint
from report_ppt import TemplateInputError


def _resolve_hex(color_token, tokens):
    if isinstance(color_token, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color_token):
        return color_token
    if isinstance(tokens, dict):
        from presentation_palette import palette_color
        c = palette_color(tokens, color_token)
        if c:
            return c
        role = tokens.get("color", {}).get("roles", {}).get(color_token, color_token)
        slot = tokens.get("theme", {}).get("slots", {}).get(role)
        if isinstance(slot, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", slot):
            return slot
    return "#333F48"


def _text_leaf(node_id, text_or_runs, *, role="body", style=None, highlight=None, highlight_color="secondary", **extra):
    el = {"type": "text", "role": role}
    if isinstance(text_or_runs, list) and text_or_runs and isinstance(text_or_runs[0], dict) and "text" in text_or_runs[0]:
        el["runs"] = copy.deepcopy(text_or_runs)
    elif highlight and isinstance(text_or_runs, str) and highlight in text_or_runs:
        before, sep, after = text_or_runs.partition(highlight)
        runs = []
        if before:
            runs.append({"text": before})
        runs.append({"text": sep, "color": highlight_color, "weight": 700})
        if after:
            runs.append({"text": after})
        el["runs"] = runs
    else:
        el["text"] = copy.deepcopy(text_or_runs)
    if style:
        el["style"] = copy.deepcopy(style)
    return {"id": node_id, "type": "leaf", "element": el, **extra}


def _col(node_id, children, *, gap=12, **extra):
    return {"id": node_id, "type": "column", "gap": gap, "children": children, **extra}


def _grid(node_id, children, weights, *, gap=20, column_gap=None, row_gap=None, **extra):
    node = {
        "id": node_id,
        "type": "grid",
        "columns": [{"fr": float(w)} if not isinstance(w, dict) else copy.deepcopy(w) for w in weights],
        "children": children,
        **extra,
    }
    if column_gap is not None or row_gap is not None:
        if column_gap is not None:
            node["column_gap"] = column_gap
        if row_gap is not None:
            node["row_gap"] = row_gap
    else:
        node["gap"] = gap
    return node


def _build_svg_element(
    spec: dict,
    *,
    where: str,
    default_role: str = "illustration",
    default_fit: str = "contain",
    default_clip_rx: float = 0.0,
    default_render_mode: str = "auto",
    default_alt: str = "illustration",
) -> dict:
    has_inline = isinstance(spec.get("svg"), str) and bool(spec["svg"].strip())
    has_path = isinstance(spec.get("svg_path"), str) and bool(spec["svg_path"].strip())
    if has_inline == has_path:
        raise TemplateInputError(f"{where}: provide exactly one of 'svg' (inline SVG) or 'svg_path'")
    role = str(spec.get("role") or default_role).strip().lower()
    fit = str(spec.get("fit") or default_fit).strip().lower()
    render_mode = str(spec.get("render_mode") or default_render_mode).strip().lower()
    default_fb = (
        "allow"
        if (role in {"illustration", "editorial_backdrop", "spot_accent"} or render_mode == "vector_picture" or fit == "cover")
        else "reject"
    )
    el: dict = {
        "type": "canvas_svg",
        "role": role,
        "fit": fit,
        "align": str(spec.get("align") or "center"),
        "render_mode": render_mode,
        "fallback": str(spec.get("fallback", default_fb)),
        "min_text_pt": float(spec.get("min_text_pt", 9.0)),
        "strict_shape_bounds": bool(spec.get("strict_shape_bounds", False)),
        "alt": str(spec.get("alt") or default_alt),
    }
    clip_rx = spec.get("clip_rx", default_clip_rx)
    if clip_rx is not None and float(clip_rx) > 0:
        el["clip_rx"] = float(clip_rx)
    if spec.get("opacity") is not None:
        el["opacity"] = float(spec["opacity"])
    if has_inline:
        el["svg"] = spec["svg"]
    else:
        el["svg_path"] = spec["svg_path"]
    return el


def _parse_ratio(ratio_spec, default=(52.0, 48.0)):
    if ratio_spec is None:
        return default
    if isinstance(ratio_spec, (list, tuple)) and len(ratio_spec) == 2:
        a, b = float(ratio_spec[0]), float(ratio_spec[1])
        if a > 0 and b > 0:
            return (a, b)
    if isinstance(ratio_spec, str) and ":" in ratio_spec:
        parts = ratio_spec.split(":", 1)
        try:
            a, b = float(parts[0].strip()), float(parts[1].strip())
            if a > 0 and b > 0:
                return (a, b)
        except ValueError:
            pass
    raise TemplateInputError(f"ratio must be 'A:B' (e.g. '55:45') or [A, B], got {ratio_spec!r}")


def _tone_accent(tone: str | None, tokens) -> tuple[str, str, str]:
    """Return (accent_hex, card_fill_hex, border_hex) for focus / risk / success / neutral."""
    t = str(tone or "neutral").strip().lower()
    if t in {"focus", "accent", "recommend", "primary"}:
        acc = _resolve_hex("secondary", tokens)
        return acc, _tint(acc, 0.93), acc
    if t in {"risk", "danger", "negative", "warn"}:
        acc = _resolve_hex("danger", tokens)
        return acc, _tint(acc, 0.93), acc
    if t in {"success", "positive"}:
        acc = _resolve_hex("positive", tokens)
        return acc, _tint(acc, 0.93), acc
    return _resolve_hex("primary", tokens), "#FFFFFF", _resolve_hex("border", tokens)


# ============================================================================
# 1. ui.editorial_split
# ============================================================================

def compile_editorial_split(bid, spec, tokens):
    """Magazine editorial split: structured narrative cards paired with bespoke SVG artwork."""
    items = spec.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 5:
        raise TemplateInputError(f"{bid} (editorial_split): items must be a list of 1..5 entries")

    side = str(spec.get("side") or "right").strip().lower()
    if side not in {"left", "right"}:
        raise TemplateInputError(f"{bid} (editorial_split): side must be 'left' or 'right', got {side!r}")

    w_text, w_art = _parse_ratio(spec.get("ratio"), default=(52.0, 48.0))
    role = str(spec.get("role") or "illustration").strip().lower()
    default_fit = "contain" if role == "diagram" else "cover"
    fit = str(spec.get("fit") or default_fit).strip().lower()
    default_rx = 14.0 if fit == "cover" else 0.0

    svg_el = _build_svg_element(
        spec,
        where=f"{bid} (editorial_split)",
        default_role=role,
        default_fit=fit,
        default_clip_rx=default_rx,
        default_alt=str(spec.get("art_title") or spec.get("heading") or "editorial illustration"),
    )

    slot_w = float(spec.get("_slot_width") or 1180.0)
    slot_h = float(spec.get("_slot_height") or 445.0)
    col_gap = float(spec.get("column_gap", 28.0))
    usable_w = max(400.0, slot_w - col_gap)
    art_col_w = usable_w * (w_art / (w_text + w_art))

    # Build narrative column
    nar_children = []
    if spec.get("eyebrow"):
        nar_children.append(_text_leaf(
            f"{bid}--eyebrow", str(spec["eyebrow"]), role="labelStrong",
            style={"color": "secondary", "font_size": 12.5, "weight": 700},
        ))

    compact = len(items) >= 4 or slot_h < 420
    item_gap = 10 if compact else 14
    card_pad = [14, 10, 14, 10] if compact else [16, 12, 16, 12]
    title_sz = 14.5 if compact else 15.5
    detail_sz = 12.5 if compact else 13.5

    for idx, raw_item in enumerate(items):
        if isinstance(raw_item, str):
            raw_item = {"title": raw_item}
        if not isinstance(raw_item, dict) or not raw_item.get("title"):
            raise TemplateInputError(f"{bid} (editorial_split): items[{idx}] requires 'title'")
        tone = raw_item.get("tone")
        acc_hex, fill_hex, border_hex = _tone_accent(tone, tokens)
        is_emph = str(tone or "").strip().lower() in {"focus", "accent", "recommend", "risk", "danger", "success"}
        card_children = []

        # Top row: optional badge/metric alongside title
        badge = raw_item.get("badge")
        metric = raw_item.get("metric")
        if badge and not metric:
            card_children.append(_text_leaf(
                f"{bid}--it{idx}-badge", str(badge), role="caption",
                style={"color": acc_hex if is_emph else "muted", "font_size": 12.0, "weight": 700},
            ))
        if metric:
            title_leaf = _text_leaf(
                f"{bid}--it{idx}-title", str(raw_item["title"]), role="heading",
                style={"color": acc_hex if is_emph else "primary", "font_size": title_sz, "weight": 700},
            )
            metric_leaf = _text_leaf(
                f"{bid}--it{idx}-metric", str(metric), role="labelStrong",
                style={"color": acc_hex, "font_size": title_sz + 0.5, "weight": 700, "align": "right"},
            )
            card_children.append(_grid(f"{bid}--it{idx}-hdr", [title_leaf, metric_leaf], [3.2, 1.2], column_gap=10, row_gap=0))
            if badge:
                card_children.append(_text_leaf(
                    f"{bid}--it{idx}-badge", str(badge), role="caption",
                    style={"color": "muted", "font_size": 12.0, "weight": 600},
                ))
        else:
            card_children.append(_text_leaf(
                f"{bid}--it{idx}-title", str(raw_item["title"]), role="heading",
                style={"color": acc_hex if is_emph else "primary", "font_size": title_sz, "weight": 700},
            ))

        if raw_item.get("detail"):
            card_children.append(_text_leaf(
                f"{bid}--it{idx}-detail", str(raw_item["detail"]), role="body",
                style={"color": "text", "font_size": detail_sz, "line_height": 1.32},
            ))

        surface: dict = {
            "fill": fill_hex,
            "stroke": border_hex,
            "stroke_width": 2.0 if is_emph else 1.0,
            "shape": "roundRect",
            "rx": 10,
        }
        nar_children.append(_col(f"{bid}--it{idx}", card_children, gap=5, padding=card_pad, surface=surface))

    if spec.get("takeaway"):
        nar_children.append(_col(
            f"{bid}--takeaway",
            [_text_leaf(
                f"{bid}--takeaway-txt", str(spec["takeaway"]), role="body",
                style={"color": "primary", "font_size": 13.0, "weight": 600, "line_height": 1.3},
            )],
            gap=0,
            padding=[12, 8, 12, 8],
            surface={
                "fill": "accentSurface",
                "stroke": "none",
                "shape": "roundRect",
                "rx": 8,
                "accent": {"kind": "rail", "color": "secondary", "thickness": 3, "gap": 10},
            },
        ))

    narrative_col = _col(f"{bid}--narrative", nar_children, gap=item_gap, justify="center")

    # Build artwork column/leaf
    has_art_chrome = bool(spec.get("art_title") or spec.get("art_caption"))
    target_art_h = spec.get("height")
    if target_art_h is None and (has_art_chrome or fit == "contain"):
        chrome_h = (28.0 if spec.get("art_title") else 0.0) + (24.0 if spec.get("art_caption") else 0.0)
        avail_h = max(210.0, min(465.0, slot_h - (36.0 if spec.get("heading") else 0.0) - chrome_h - 10.0))
        if fit == "contain" and "svg" in svg_el:
            info = inspect_canvas_svg(svg_el)
            nat_h = art_col_w / float(info["aspect_ratio"])
            target_art_h = round(min(avail_h, max(200.0, nat_h)), 1)
        else:
            target_art_h = round(avail_h, 1)

    art_leaf: dict = {"id": f"{bid}--art", "type": "leaf", "element": svg_el}
    if target_art_h is not None:
        art_leaf["height"] = float(target_art_h)
    elif fit == "cover":
        # Stretches cleanly to match sibling narrative column height in grid!
        art_leaf["min_height"] = 240.0
    else:
        art_leaf["aspect_ratio"] = "auto"

    if has_art_chrome:
        art_children = []
        if spec.get("art_title"):
            art_children.append(_text_leaf(
                f"{bid}--art-title", str(spec["art_title"]), role="labelStrong",
                style={"color": "primary", "font_size": 13.5, "weight": 700},
            ))
        art_children.append(art_leaf)
        if spec.get("art_caption"):
            art_children.append(_text_leaf(
                f"{bid}--art-caption", str(spec["art_caption"]), role="caption",
                style={"color": "muted", "font_size": 12.0, "align": "center"},
            ))
        art_node = _col(f"{bid}--art-wrap", art_children, gap=8, justify="center")
    else:
        art_node = art_leaf

    if side == "right":
        split_grid = _grid(f"{bid}--split", [narrative_col, art_node], [w_text, w_art], column_gap=col_gap, row_gap=0)
    else:
        split_grid = _grid(f"{bid}--split", [art_node, narrative_col], [w_art, w_text], column_gap=col_gap, row_gap=0)

    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", str(spec["heading"]), role="heading"), split_grid], gap=10)
    split_grid["id"] = bid
    return split_grid


# ============================================================================
# 2. ui.annotated_illustration
# ============================================================================

def compile_annotated_illustration(bid, spec, tokens):
    """Illustration with auto-sorted native PowerPoint callout cards and exact vector leader lines."""
    callouts = spec.get("callouts")
    if not isinstance(callouts, list) or not 1 <= len(callouts) <= 6:
        raise TemplateInputError(f"{bid} (annotated_illustration): callouts must be a list of 1..6 items")

    fit = str(spec.get("fit") or "contain").strip().lower()
    if fit not in {"contain", "cover"}:
        raise TemplateInputError(f"{bid} (annotated_illustration): fit must be 'contain' or 'cover'")
    role = str(spec.get("role") or "illustration").strip().lower()

    svg_el = _build_svg_element(
        spec,
        where=f"{bid} (annotated_illustration)",
        default_role=role,
        default_fit=fit,
        default_clip_rx=float(spec.get("clip_rx", 12.0 if fit == "cover" else 0.0)),
        default_alt=str(spec.get("heading") or "annotated illustration"),
    )

    layout_mode = str(spec.get("layout_mode") or "auto").strip().lower()
    if layout_mode not in {"auto", "both", "right", "left"}:
        raise TemplateInputError(f"{bid} (annotated_illustration): layout_mode must be auto|both|right|left")

    # Normalize & validate callouts
    norm = []
    for idx, c in enumerate(callouts):
        if not isinstance(c, dict) or not c.get("label"):
            raise TemplateInputError(f"{bid} (annotated_illustration): callouts[{idx}] requires 'label'")
        anc = c.get("anchor")
        if not isinstance(anc, (list, tuple)) or len(anc) != 2:
            raise TemplateInputError(f"{bid} (annotated_illustration): callouts[{idx}].anchor must be [ax, ay] in [0, 1]")
        ax, ay = float(anc[0]), float(anc[1])
        if not (0.0 <= ax <= 1.0 and 0.0 <= ay <= 1.0):
            raise TemplateInputError(f"{bid} (annotated_illustration): callouts[{idx}].anchor values must be within [0, 1]")
        c_side = str(c.get("side") or "").strip().lower()
        if c_side not in {"", "left", "right"}:
            raise TemplateInputError(f"{bid} (annotated_illustration): callouts[{idx}].side must be 'left' or 'right'")
        if not c_side:
            if layout_mode == "right":
                c_side = "right"
            elif layout_mode == "left":
                c_side = "left"
            elif layout_mode == "both":
                c_side = "left" if ax < 0.5 else "right"
            else:
                # auto: split when >= 4 callouts spanning both halves, else place all cleanly on right
                c_side = "left" if (len(callouts) >= 4 and ax < 0.45) else "right"
        norm.append({
            "idx": idx,
            "label": str(c["label"]),
            "detail": str(c.get("detail") or ""),
            "badge": str(c.get("badge") or ""),
            "tone": c.get("tone"),
            "ax": ax,
            "ay": ay,
            "side": c_side,
        })

    left_items = sorted([c for c in norm if c["side"] == "left"], key=lambda r: (r["ay"], r["idx"]))
    right_items = sorted([c for c in norm if c["side"] == "right"], key=lambda r: (r["ay"], r["idx"]))

    slot_w = float(spec.get("_slot_width") or 1180.0)
    heading_h = 36.0 if spec.get("heading") else 0.0
    caption_h = 24.0 if spec.get("caption") else 0.0
    raw_h = spec.get("height")
    if raw_h is not None:
        total_h = float(raw_h)
    else:
        avail = float(spec.get("_slot_height") or 452.0) - heading_h - caption_h
        max_side_n = max(len(left_items), len(right_items), 1)
        min_needed = max_side_n * 76.0 + max(0, max_side_n - 1) * 12.0
        total_h = round(max(min_needed, min(445.0, avail - 4.0)), 1)

    row_gap = 12.0

    # Compute exact column widths in px so leader lines align with mathematical precision!
    if left_items and right_items:
        left_w = round(slot_w * 0.265, 2)
        right_w = round(slot_w * 0.265, 2)
        col_gap = round(slot_w * 0.025, 2)
        art_w = round(slot_w - left_w - right_w - 2.0 * col_gap, 2)
        art_x = left_w + col_gap
        grid_tracks = [left_w, art_w, right_w]
    elif right_items:
        col_gap = round(slot_w * 0.032, 2)
        art_w = round((slot_w - col_gap) * 0.58, 2)
        right_w = round(slot_w - col_gap - art_w, 2)
        left_w = 0.0
        art_x = 0.0
        grid_tracks = [art_w, right_w]
    else:
        col_gap = round(slot_w * 0.032, 2)
        left_w = round((slot_w - col_gap) * 0.38, 2)
        art_w = round(slot_w - col_gap - left_w, 2)
        right_w = 0.0
        art_x = left_w + col_gap
        grid_tracks = [left_w, art_w]

    # Resolve exact fitted artwork transform matching presentation_canvas_svg.lower_canvas_svg()
    # across both inline `svg` AND external `svg_path`, honoring `fit` (contain|cover) and `align`!
    asset_root = spec.get("_asset_root")
    align_key = str(svg_el.get("align") or "center").strip().lower()
    if align_key not in ALIGN_SPECS:
        align_key = "center"
    _, align_x, align_y = ALIGN_SPECS[align_key]
    vw, vh = float(art_w), float(max(1.0, total_h))
    try:
        svg_info = inspect_canvas_svg(svg_el, asset_root=asset_root)
        _, _, vw, vh = [float(v) for v in svg_info["viewBox"]]
    except Exception:
        pass
    scale = max(art_w / max(1e-6, vw), total_h / max(1e-6, vh)) if fit == "cover" else min(art_w / max(1e-6, vw), total_h / max(1e-6, vh))
    fw = vw * scale
    fh = vh * scale
    fx = art_x + (art_w - fw) * align_x
    fy = 0.0 + (total_h - fh) * align_y

    def _col_vertical_metrics(n: int) -> tuple[float, float]:
        """Keep 1-3 card columns visually tight instead of stretching into tall empty boxes."""
        if n <= 0:
            return 0.0, total_h
        max_card_h = 132.0 if n <= 2 else 128.0
        target_stack = n * max_card_h + max(0, n - 1) * row_gap
        vpad = max(0.0, round((total_h - target_stack) * 0.5, 2))
        inner_h = max(60.0, total_h - 2.0 * vpad)
        row_h = (inner_h - row_gap * max(0, n - 1)) / n
        return vpad, row_h

    def _build_callout_col(col_id: str, items_list: list[dict], side_name: str):
        n = len(items_list)
        card_nodes = []
        vpad, row_h = _col_vertical_metrics(n)
        compact_card = row_h < 102.0
        for pos, item in enumerate(items_list):
            acc_hex, fill_hex, border_hex = _tone_accent(item["tone"], tokens)
            is_emph = str(item["tone"] or "").strip().lower() in {"focus", "accent", "recommend", "risk", "danger", "success"}
            num_badge = item["badge"] or f"{pos + 1:02d}"
            title_runs = [
                {"text": f"{num_badge}  ", "color": acc_hex, "weight": 700},
                {"text": item["label"], "color": acc_hex if is_emph else "primary", "weight": 700},
            ]
            inner = [
                _text_leaf(
                    f"{col_id}-c{pos}-lbl", title_runs, role="labelStrong",
                    style={"font_size": 12.5 if compact_card else 13.5, "line_height": 1.25},
                )
            ]
            if item["detail"]:
                inner.append(_text_leaf(
                    f"{col_id}-c{pos}-dtl", item["detail"], role="body",
                    style={"color": "muted", "font_size": 12.0 if compact_card else 12.5, "line_height": 1.3},
                ))
            surf: dict = {
                "fill": fill_hex,
                "stroke": border_hex,
                "stroke_width": 2.0 if is_emph else 1.0,
                "shape": "roundRect",
                "rx": 10,
            }
            card_nodes.append(_col(
                f"{col_id}-c{pos}", inner,
                gap=4 if compact_card else 6,
                padding=[12, 8, 12, 8] if compact_card else [15, 11, 15, 11],
                justify="center",
                surface=surf,
            ))
        return {
            "id": col_id,
            "type": "grid",
            "columns": [{"fr": 1}],
            "rows": [{"fr": 1}] * n,
            "padding": [0, vpad, 0, vpad],
            "row_gap": row_gap,
            "column_gap": 0,
            "height": total_h,
            "children": card_nodes,
        }

    # Build crisp native vector leader lines + target dots SVG
    leader_parts = []
    cropped_anchors: list[dict] = []
    anchor_targets: list[dict] = []
    stub_len = max(12.0, min(22.0, col_gap * 0.62))

    def _emit_leaders(items_list: list[dict], side_name: str):
        n = len(items_list)
        if not n:
            return
        vpad, row_h = _col_vertical_metrics(n)
        edge_x = left_w if side_name == "left" else (slot_w - right_w)
        direction = 1.0 if side_name == "left" else -1.0
        for pos, item in enumerate(items_list):
            cy = vpad + pos * (row_h + row_gap) + row_h * 0.5
            px_raw = fx + item["ax"] * fw
            py_raw = fy + item["ay"] * fh
            in_bounds = (art_x - 0.5 <= px_raw <= art_x + art_w + 0.5) and (-0.5 <= py_raw <= total_h + 0.5)
            px = max(art_x, min(art_x + art_w, px_raw))
            py = max(0.0, min(total_h, py_raw))
            anchor_targets.append({
                "label": item["label"],
                "anchor": [item["ax"], item["ay"]],
                "rendered_px": [round(px_raw, 2), round(py_raw, 2)],
                "clamped_px": [round(px, 2), round(py, 2)],
                "cropped_out_of_frame": not in_bounds,
            })
            if not in_bounds:
                cropped_anchors.append({
                    "label": item["label"],
                    "anchor": [item["ax"], item["ay"]],
                    "computed_px": [round(px_raw, 2), round(py_raw, 2)],
                    "artwork_slot_px": [round(art_x, 2), 0.0, round(art_w, 2), round(total_h, 2)],
                })
            acc_hex, _, _ = _tone_accent(item["tone"], tokens)
            is_emph = str(item["tone"] or "").strip().lower() in {"focus", "accent", "recommend", "risk", "danger", "success"}
            line_col = acc_hex if is_emph else _resolve_hex("secondary", tokens)
            elbow_x = edge_x + direction * stub_len
            # Clean two-segment leader: card edge -> horizontal stub -> straight to target dot
            pts = f"{edge_x:.1f},{cy:.1f} {elbow_x:.1f},{cy:.1f} {px:.1f},{py:.1f}"
            # Subtle white casing under line for readability over rich artwork
            leader_parts.append(
                f'<polyline points="{pts}" fill="none" stroke="#FFFFFF" stroke-width="3.6" '
                f'stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>'
            )
            leader_parts.append(
                f'<polyline points="{pts}" fill="none" stroke="{line_col}" stroke-width="1.8" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )
            # Card-edge anchor dot + artwork target dot with crisp white halo
            leader_parts.append(f'<circle cx="{edge_x:.1f}" cy="{cy:.1f}" r="3.0" fill="{line_col}"/>')
            leader_parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6.8" fill="#FFFFFF" stroke="{line_col}" stroke-width="2.0"/>'
            )
            leader_parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.1" fill="{line_col}"/>')

    _emit_leaders(left_items, "left")
    _emit_leaders(right_items, "right")

    leader_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {slot_w:g} {total_h:g}" '
        f'width="{slot_w:g}" height="{total_h:g}">'
        + "".join(leader_parts)
        + "</svg>"
    )

    art_leaf = {
        "id": f"{bid}--art",
        "type": "leaf",
        "height": total_h,
        "element": svg_el,
    }

    grid_children = []
    if left_items:
        grid_children.append(_build_callout_col(f"{bid}--left", left_items, "left"))
    grid_children.append(art_leaf)
    if right_items:
        grid_children.append(_build_callout_col(f"{bid}--right", right_items, "right"))

    base_grid = {
        "id": f"{bid}--grid",
        "type": "grid",
        "columns": [{"fr": float(w)} for w in grid_tracks],
        "column_gap": col_gap,
        "row_gap": 0,
        "height": total_h,
        "children": grid_children,
    }

    leader_leaf = {
        "id": f"{bid}--leaders",
        "type": "leaf",
        "height": total_h,
        "element": {
            "type": "canvas_svg",
            "role": "diagram",
            "svg": leader_svg,
            "fallback": "reject",
            "min_text_pt": 9.0,
            "alt": "callout leader lines",
        },
    }

    stage = {
        "id": f"{bid}--stage",
        "type": "overlay",
        "height": total_h,
        "paint_order": [f"{bid}--grid", f"{bid}--leaders"],
        "children": [base_grid, leader_leaf],
        "metadata": {
            "annotated_illustration_diagnostics": {
                "fit": fit,
                "align": align_key,
                "artwork_slot_px": [round(art_x, 2), 0.0, round(art_w, 2), round(total_h, 2)],
                "artwork_fitted_px": [round(fx, 2), round(fy, 2), round(fw, 2), round(fh, 2)],
                "viewBox_size": [round(vw, 2), round(vh, 2)],
                "anchor_targets": anchor_targets,
                "cropped_anchors": cropped_anchors,
            }
        },
    }

    children = []
    if spec.get("heading"):
        children.append(_text_leaf(f"{bid}--heading", str(spec["heading"]), role="heading"))
    children.append(stage)
    if spec.get("caption"):
        children.append(_text_leaf(f"{bid}--caption", str(spec["caption"]), role="caption", style={"color": "muted", "align": "center"}))

    if len(children) == 1:
        stage["id"] = bid
        return stage
    return _col(bid, children, gap=8)


# ============================================================================
# 3. ui.hero_backdrop
# ============================================================================

def compile_hero_backdrop(bid, spec, tokens):
    """Full-bleed AI SVG backdrop + WCAG AA verified translucent scrim + native hero typography."""
    headline = spec.get("headline")
    if not isinstance(headline, str) or not headline.strip():
        raise TemplateInputError(f"{bid} (hero_backdrop): requires nonempty 'headline'")

    scrim_side = str(spec.get("scrim_side") or "left").strip().lower()
    if scrim_side not in {"left", "right", "bottom", "full"}:
        raise TemplateInputError(f"{bid} (hero_backdrop): scrim_side must be left|right|bottom|full")

    scrim_tone = str(spec.get("scrim_tone") or "").strip().lower()
    slot_w = float(spec.get("_slot_width") or 1180.0)
    slot_h = float(spec.get("_slot_height") or 450.0)
    total_h = float(spec.get("height") or max(320.0, min(720.0, slot_h)))

    # Auto-synthesize native 140-facet DDG low-poly geometric backdrop when requested
    # explicitly (`backdrop_preset="prism_glacier"` / `ddg_lowpoly=True`) or inherited from `brief.custom_skin`!
    eff_spec = dict(spec)
    ddg_meta: dict[str, object] | None = None
    skin_bg: dict | None = None
    if not eff_spec.get("svg") and not eff_spec.get("svg_path"):
        preset_key = str(eff_spec.get("backdrop_preset") or "").strip().lower()
        if preset_key:
            from presentation_ui_styles import CUSTOM_SKIN_STARTERS
            starter = CUSTOM_SKIN_STARTERS.get(preset_key)
            if isinstance(starter, dict) and isinstance(starter.get("backdrop"), dict):
                skin_bg = starter["backdrop"]
        if skin_bg is None and isinstance(tokens, dict):
            cskin = tokens.get("_custom_skin")
            if isinstance(cskin, dict) and isinstance(cskin.get("backdrop"), dict):
                skin_bg = cskin["backdrop"]
        if skin_bg is not None or eff_spec.get("ddg_lowpoly"):
            from presentation_ddg_mesh import build_ddg_backdrop_svg
            quad = eff_spec.get("quad_palette") or (skin_bg or {}).get("quad_palette") or ["#2F5B85", "#58789E", "#53A3D8", "#E6F2FA"]
            facets_n = int(eff_spec.get("facets") or (skin_bg or {}).get("facets") or 140)
            ridge_hl = bool(eff_spec.get("ridge_highlight", (skin_bg or {}).get("ridge_highlight", True)))
            ridge_col = str(eff_spec.get("ridge_color") or (skin_bg or {}).get("ridge_color") or "#E6F4FD")
            ridge_op = float(eff_spec.get("ridge_opacity", (skin_bg or {}).get("ridge_opacity", 0.36)))
            eff_spec["svg"] = build_ddg_backdrop_svg(
                quad,
                facets=facets_n,
                width_px=max(640, int(round(slot_w))),
                height_px=max(320, int(round(total_h))),
                id_prefix=f"ddg{abs(hash(bid)) % 997}",
                ridge_highlight=ridge_hl,
                ridge_color=ridge_col,
                ridge_opacity=ridge_op,
            )
            explicit_clip = eff_spec.get("clip_rx")
            wants_clip_or_cover = (
                (explicit_clip is not None and float(explicit_clip) > 0.0)
                or str(eff_spec.get("fit") or "").strip().lower() == "cover"
            )
            if not wants_clip_or_cover and str(eff_spec.get("render_mode") or "").strip().lower() != "vector_picture":
                eff_spec.setdefault("fit", "contain")
                eff_spec["clip_rx"] = 0.0
                eff_spec.setdefault("render_mode", "native")
            else:
                eff_spec.setdefault("render_mode", "vector_picture")
            ddg_meta = {
                "kind": "ddg_lowpoly",
                "facets": facets_n,
                "quad_palette": list(quad),
                "ridge_highlight": ridge_hl,
                "preset": preset_key or ((tokens or {}).get("_custom_skin") or {}).get("name", "prism_glacier"),
                "native_gradfill": eff_spec.get("render_mode") == "native",
            }
            if not scrim_tone:
                scrim_tone = str((skin_bg or {}).get("default_scrim_tone") or "dark").strip().lower()

    if not scrim_tone:
        scrim_tone = "light"
    if scrim_tone not in {"light", "dark"}:
        raise TemplateInputError(f"{bid} (hero_backdrop): scrim_tone must be 'light' or 'dark'")

    clip_rx = float(eff_spec.get("clip_rx", 0.0 if ddg_meta else 16.0))
    svg_el = _build_svg_element(
        eff_spec,
        where=f"{bid} (hero_backdrop)",
        default_role="editorial_backdrop",
        default_fit="contain" if (ddg_meta and clip_rx <= 0.0) else "cover",
        default_clip_rx=clip_rx,
        default_render_mode="native" if (ddg_meta and clip_rx <= 0.0) else "vector_picture",
        default_alt=str(eff_spec.get("alt") or headline),
    )

    # For known engine-synthesized DDG glacier backdrops, compute the true regional RGB luminance bounds
    # beneath the scrim so multiply-feel translucent glass (~54% opacity) lets faceted ridges gleam through
    # while STILL certifying WCAG AA/AAA contrast over every pixel beneath the card!
    bg_range: tuple[str, str] = ("#000000", "#FFFFFF")
    if ddg_meta and isinstance(ddg_meta.get("quad_palette"), list) and len(ddg_meta["quad_palette"]) >= 4:
        q0, q1, q2, q3 = [str(c) for c in ddg_meta["quad_palette"][:4]]
        if scrim_side == "left":
            # Left half spans top-left (q0) & bottom-left (q2) blended slightly toward center
            bg_range = (q0, _tint(q2, 0.22))
        elif scrim_side == "right":
            bg_range = (q1, q3)
        elif scrim_side == "bottom":
            bg_range = (q2, q3)
        else:
            bg_range = (q0, q3)

    if scrim_tone == "dark":
        ddg_scrim_fill = (skin_bg or {}).get("scrim_fill") if isinstance(skin_bg, dict) else None
        ddg_dark = ddg_scrim_fill or ((ddg_meta or {}).get("quad_palette", ["#102A48"])[0] if ddg_meta else "#0F172A")
        ddg_acc = (skin_bg or {}).get("hero_accent") if isinstance(skin_bg, dict) else None
        ddg_sub = (skin_bg or {}).get("hero_sub_ink") if isinstance(skin_bg, dict) else None
        ddg_def_op = float((skin_bg or {}).get("scrim_opacity", 0.56)) if isinstance(skin_bg, dict) else 0.56
        scrim_hex = str(ddg_dark) if isinstance(ddg_dark, str) and ddg_dark.startswith("#") else "#0F172A"
        fg_title = "#FFFFFF"
        fg_sub = str(ddg_sub) if isinstance(ddg_sub, str) and ddg_sub.startswith("#") else "#E2E8F0"
        fg_eyebrow = str(ddg_acc) if isinstance(ddg_acc, str) and ddg_acc.startswith("#") else "#9ED8FF"
        border_hex = "#A8D7F8" if ddg_meta else "#334155"
        req_opacity = float(spec.get("scrim_opacity", ddg_def_op if ddg_meta else 0.86))
        safe_fallback_title = "#FFFFFF"
        safe_fallback_sub = "#E6F4FD"
        safe_fallback_eyebrow = "#B8E4FF"
    else:
        scrim_hex = "#FFFFFF"
        fg_title = _resolve_hex("primary", tokens)
        fg_sub = "#475569"
        fg_eyebrow = _resolve_hex("secondary", tokens)
        border_hex = _resolve_hex("border", tokens)
        req_opacity = float(spec.get("scrim_opacity", 0.86 if ddg_meta else 0.90))
        safe_fallback_title = "#0F172A"
        safe_fallback_sub = "#334155"
        safe_fallback_eyebrow = "#0369A1"

    # Verify ALL rendered foreground roles (title, subtitle, eyebrow/accent metric) against the scrim!
    contrast_overrides: dict[str, dict[str, str]] = {}
    if worst_case_scrim_contrast(fg_title, scrim_hex, 1.0, bg_range=bg_range) < 4.5:
        contrast_overrides["title"] = {"requested": fg_title, "resolved": safe_fallback_title}
        fg_title = safe_fallback_title
    if worst_case_scrim_contrast(fg_sub, scrim_hex, 1.0, bg_range=bg_range) < 4.5:
        contrast_overrides["subtitle"] = {"requested": fg_sub, "resolved": safe_fallback_sub}
        fg_sub = safe_fallback_sub
    if (spec.get("eyebrow") or spec.get("metrics") or spec.get("takeaway")) and worst_case_scrim_contrast(fg_eyebrow, scrim_hex, 1.0, bg_range=bg_range) < 4.5:
        contrast_overrides["eyebrow"] = {"requested": fg_eyebrow, "resolved": safe_fallback_eyebrow}
        fg_eyebrow = safe_fallback_eyebrow

    active_fgs = [fg_title, fg_sub]
    if spec.get("eyebrow") or spec.get("metrics") or spec.get("takeaway"):
        active_fgs.append(fg_eyebrow)
    safe_opacity = max(
        ensure_safe_scrim_opacity(fg, scrim_hex, req_opacity, min_contrast=4.5, bg_range=bg_range)
        for fg in active_fgs
    )
    verified_title_contrast = worst_case_scrim_contrast(fg_title, scrim_hex, safe_opacity, bg_range=bg_range)
    verified_sub_contrast = worst_case_scrim_contrast(fg_sub, scrim_hex, safe_opacity, bg_range=bg_range)
    verified_eyebrow_contrast = worst_case_scrim_contrast(fg_eyebrow, scrim_hex, safe_opacity, bg_range=bg_range)

    card_children = []
    if spec.get("eyebrow"):
        card_children.append(_text_leaf(
            f"{bid}--eyebrow", str(spec["eyebrow"]), role="labelStrong",
            style={"color": fg_eyebrow, "font_size": 13.0, "weight": 700},
        ))
    card_children.append(_text_leaf(
        f"{bid}--headline", headline.strip(), role="title",
        style={"color": fg_title, "font_size": float(spec.get("headline_size", 30.0 if scrim_side != "bottom" else 24.0)), "weight": 700, "line_height": 1.18},
    ))
    if spec.get("subtitle"):
        card_children.append(_text_leaf(
            f"{bid}--subtitle", str(spec["subtitle"]), role="body",
            style={"color": fg_sub, "font_size": 15.0 if scrim_side != "bottom" else 13.5, "line_height": 1.35},
        ))

    metrics = spec.get("metrics")
    if isinstance(metrics, list) and metrics:
        if len(metrics) > 3:
            raise TemplateInputError(f"{bid} (hero_backdrop): metrics supports at most 3 items")
        m_nodes = []
        for idx, m in enumerate(metrics):
            if not isinstance(m, dict) or not m.get("value"):
                raise TemplateInputError(f"{bid} (hero_backdrop): metrics[{idx}] requires 'value'")
            m_inner = [
                _text_leaf(
                    f"{bid}--m{idx}-val", str(m["value"]), role="heading",
                    style={"color": fg_eyebrow if idx == 0 else fg_title, "font_size": 20.0, "weight": 700},
                )
            ]
            if m.get("label"):
                m_inner.append(_text_leaf(
                    f"{bid}--m{idx}-lbl", str(m["label"]), role="caption",
                    style={"color": fg_sub, "font_size": 12.0},
                ))
            m_nodes.append(_col(f"{bid}--m{idx}", m_inner, gap=2))
        card_children.append(_grid(f"{bid}--metrics", m_nodes, [1] * len(m_nodes), column_gap=14, row_gap=0))

    if spec.get("takeaway"):
        card_children.append(_text_leaf(
            f"{bid}--takeaway", str(spec["takeaway"]), role="body",
            style={"color": fg_eyebrow, "font_size": 13.5, "weight": 600, "line_height": 1.3},
        ))

    scrim_surface = {
        "fill": scrim_hex,
        "stroke": border_hex,
        "stroke_width": 1.0,
        "shape": "roundRect",
        "rx": 14,
        "opacity": safe_opacity,
    }
    scrim_card = _col(
        f"{bid}--scrim", card_children,
        gap=12 if scrim_side != "bottom" else 8,
        padding=[28, 24, 28, 24] if scrim_side != "bottom" else [24, 16, 24, 16],
        justify="center",
        surface=scrim_surface,
        metadata={
            "backdrop_scrim": True,
            "scrim_tone": scrim_tone,
            "effective_scrim_opacity": safe_opacity,
            "wcag_title_contrast": round(verified_title_contrast, 4),
            "wcag_sub_contrast": round(verified_sub_contrast, 4),
            "wcag_eyebrow_contrast": round(verified_eyebrow_contrast, 4),
            "contrast_overrides": contrast_overrides,
            "contrast_guarantee_scope": "arbitrary_underlying_artwork_worst_case_luminance_interval",
        },
    )

    spacer = {
        "id": f"{bid}--open-window",
        "type": "leaf",
        "height": 20,
        "element": {"type": "shape", "shape": "rect", "fill": "none", "stroke": "none", "opacity": 0},
    }

    scrim_ratio = float(spec.get("scrim_ratio", 0.54))
    scrim_ratio = max(0.32, min(0.85, scrim_ratio))
    open_ratio = round(1.0 - scrim_ratio, 4)

    if scrim_side == "left":
        fg_box = _col(
            f"{bid}--fg",
            [_grid(f"{bid}--fg-grid", [scrim_card, spacer], [scrim_ratio, open_ratio], column_gap=16, row_gap=0)],
            gap=0, padding=[28, 28, 28, 28], justify="center", height=total_h,
        )
    elif scrim_side == "right":
        fg_box = _col(
            f"{bid}--fg",
            [_grid(f"{bid}--fg-grid", [spacer, scrim_card], [open_ratio, scrim_ratio], column_gap=16, row_gap=0)],
            gap=0, padding=[28, 28, 28, 28], justify="center", height=total_h,
        )
    elif scrim_side == "bottom":
        fg_box = _col(
            f"{bid}--fg",
            [scrim_card],
            gap=0, padding=[28, 24, 28, 24], justify="end", height=total_h,
        )
    else:
        fg_box = _col(
            f"{bid}--fg",
            [scrim_card],
            gap=0, padding=[36, 32, 36, 32], justify="center", height=total_h,
        )

    backdrop_leaf = {
        "id": f"{bid}--backdrop",
        "type": "leaf",
        "height": total_h,
        "element": svg_el,
        "metadata": {"editorial_backdrop": True},
    }

    return {
        "id": bid,
        "type": "overlay",
        "height": total_h,
        "paint_order": [f"{bid}--backdrop", f"{bid}--fg"],
        "children": [backdrop_leaf, fg_box],
        "metadata": {
            "editorial_block": "ui.hero_backdrop",
            "effective_scrim_opacity": safe_opacity,
            "wcag_title_contrast": verified_title_contrast,
            "wcag_sub_contrast": verified_sub_contrast,
            **({"ddg_backdrop": ddg_meta} if ddg_meta else {}),
        },
    }


# ============================================================================
# 4. ui.spot_card_grid
# ============================================================================

_SPOT_BODY, _SPOT_TITLE = 16.0, 18.0  # SVG px, 12 and 13.5 pt
_SPOT_PAD, _SPOT_TOP_PAD, _SPOT_SIDE_PAD = 16, 10, 8
_SPOT_COL_GAP, _SPOT_ROW_GAP, _SPOT_SIDE_GAP = 18, 16, 14


def _native_spot_fits(info):
    """Certify a conservative subset of centered, solid inline artwork.

    For contain + center the inscribed ellipse of the scaled viewBox lies
    inside the slot ellipse, hence inside *any* rounded slot. Insisting that
    every primitive's box fits the first ellipse proves that removing the
    implicit clip cannot expose hidden artwork, at any computed slot size.
    """
    from presentation_canvas_svg import HEX6_RE, LIMITS, NUMBER_RE, _parse_svg_root

    if info["fallback_reasons"]:
        return False
    from svg_to_pptx.native_objects.marker_common import _element_local_bbox

    root = _parse_svg_root(info["raw"])
    if not len(root) or root.attrib.keys() - {"viewBox", "id"}:
        return False
    x, y, w, h = info["viewBox"]
    shapes = {
        "rect": {"x", "y", "width", "height", "rx", "ry"},
        "circle": {"cx", "cy", "r"},
        "ellipse": {"cx", "cy", "rx", "ry"},
        "polygon": {"points"},
    }
    for node in root:
        tag = node.tag.rsplit("}", 1)[-1]
        if tag not in shapes or len(node) or node.attrib.keys() - shapes[tag] - {"id", "fill", "opacity", "fill-opacity"}:
            return False
        if not HEX6_RE.fullmatch(node.get("fill", "#000000")):
            return False
        for key in node.attrib.keys() - {"id", "fill", "points"}:
            value = node.get(key, "").strip()
            if not NUMBER_RE.fullmatch(value) or abs(float(value)) > LIMITS["number"]:
                return False
            if key in {"rx", "ry"} and float(value) < 0:
                return False
            if key in {"opacity", "fill-opacity"} and not 0 < float(value) <= 1:
                return False
        try:
            box = _element_local_bbox(node)
        except RuntimeError:
            return False
        if not box or not (box[0] < box[2] and box[1] < box[3]):
            return False
        dx = max(abs(2 * ((u - x) / w) - 1) for u in box[::2])
        dy = max(abs(2 * ((v - y) / h) - 1) for v in box[1::2])
        if not math.hypot(dx, dy) < 1:
            return False
    return True


def _spot_art(card, where):
    from presentation_canvas_svg import _parse_number

    rx = _parse_number(card.get("clip_rx"))
    if rx < 0:
        raise TemplateInputError(f"{where}: clip_rx must be non-negative")
    el = _build_svg_element(card, where=where, default_role="spot_accent", default_clip_rx=10.0,
                            default_alt=str(card["title"]))
    el["forbid_embedded_text"] = True
    automatic = el["render_mode"] == "auto" and (not card.get("role") or el["role"] == "diagram")
    if ("svg" in el and not rx and el["fit"] == "contain" and el["align"] == "center"
            and (el["render_mode"] == "native" or automatic)):
        # Run the standard security scanner before measuring. Only this probe
        # is in auto mode; an explicit request for native shapes remains binding.
        info = inspect_canvas_svg(dict(el, render_mode="auto"))
        if _native_spot_fits(info):
            el.pop("clip_rx", None)
            el.update(render_mode="native", fallback="reject")
            return el, info["aspect_ratio"]
    return el, None


def _spot_side_candidate(bid, spec, tokens, art, available, slot_h, top_width):
    """Try one column only if it can grow the artwork and still fit all text."""
    from presentation_layout import LayoutError, lower_layout_page
    from presentation_ui_diagrams import text_width

    cards = spec["cards"]
    ratios = [ratio for _, ratio in art]
    pad = 2 * (_SPOT_PAD + _SPOT_SIDE_PAD)
    h = slot_h - _SPOT_ROW_GAP * (len(cards) - 1) - (36 if spec.get("heading") else 0)
    room = available - pad - _SPOT_SIDE_GAP
    title = max(text_width(str(c["title"]), _SPOT_TITLE, True) for c in cards)
    detail = max(text_width(str(c.get("detail") or ""), _SPOT_BODY) for c in cards)
    # Aim for a single title and at most two detail lines. At least six
    # body ems for text, four for art. These are proposals, not fit proofs.
    side_h = min(96, h / len(cards) - pad)
    side_w = min(side_h * max(ratios), room - max(title, 6 * _SPOT_BODY, detail / 2 + _SPOT_BODY))
    if side_h < 4 * _SPOT_BODY or side_w <= max(top_width, 4 * _SPOT_BODY):
        return None
    if available > slot_h and detail <= room - side_w:
        side_h = 4 * _SPOT_BODY
        side_w = min(side_w, side_h * max(ratios))
    # Round the common dimensions inward before handing fractional
    # tracks to the outer solver. The art itself still scales uniformly.
    side_w = math.floor(side_w)
    side_h = math.floor(min(side_h, side_w / min(ratios)))
    if side_h <= 0:
        return None
    side = _spot_cards(bid, spec, tokens, art, "left", 1, side_w, side_h)
    trial = {"id": bid, "kind": "layout", "layout_version": "0.1", "intent": "analysis", "layout": side}
    try:
        lower_layout_page(trial, {}, (available, slot_h), tokens)
    except LayoutError as exc:
        if exc.diagnostic["code"] not in {"layout_overflow", "layout_measurement"}:
            raise
        return None  # The original top layout still goes through normal preflight.
    return side


def compile_spot_card_grid(bid, spec, tokens):
    """2–4 column editorial cards pairing uniform-height bespoke spot SVG illustrations with native copy."""
    cards = spec.get("cards")
    if not isinstance(cards, list) or not 2 <= len(cards) <= 4:
        raise TemplateInputError(f"{bid} (spot_card_grid): cards must be a list of 2..4 items")

    art_position = str(spec.get("art_position") or "top").strip().lower()
    if art_position not in {"top", "left"}:
        raise TemplateInputError(f"{bid} (spot_card_grid): art_position must be 'top' or 'left'")

    cols = int(spec.get("columns") or (len(cards) if art_position == "top" else min(2, len(cards))))
    if not 1 <= cols <= 4:
        raise TemplateInputError(f"{bid} (spot_card_grid): columns must be 1..4")

    slot_h = float(spec.get("_slot_height") or 460.0)
    default_art_h = 176.0 if art_position == "top" else 96.0
    if slot_h < 380 and art_position == "top":
        default_art_h = 112.0
    art_h = float(spec.get("art_height", default_art_h))
    art_w = art_h

    art = []
    for idx, card in enumerate(cards):
        if not isinstance(card, dict) or not card.get("title"):
            raise TemplateInputError(f"{bid} (spot_card_grid): cards[{idx}] requires 'title'")
        art.append(_spot_art(card, f"{bid} (spot_card_grid).cards[{idx}]"))

    if "art_height" not in spec and all(ratio for _, ratio in art):
        available = float(spec.get("_slot_width") or 1180.0)
        box_width = (available - _SPOT_COL_GAP * (cols - 1)) / cols - 2 * (_SPOT_PAD + _SPOT_TOP_PAD)
        if art_position == "top" and box_width > 0:
            art_h = min(art_h, max(box_width / ratio for _, ratio in art))
        if spec.get("_slot_height") and tokens and not {"columns", "art_position"}.intersection(spec):
            side = _spot_side_candidate(bid, spec, tokens, art, available, slot_h, box_width)
            if side is not None:
                return side
    return _spot_cards(bid, spec, tokens, art, art_position, cols, art_w, art_h)


def _spot_cards(bid, spec, tokens, art, art_position, cols, art_w, art_h):
    card_nodes = []
    for idx, card in enumerate(spec["cards"]):
        tone = card.get("tone")
        acc_hex, fill_hex, border_hex = _tone_accent(tone, tokens)
        is_emph = str(tone or "").strip().lower() in {"focus", "accent", "recommend", "risk", "danger", "success"}

        svg_el = art[idx][0]

        # Text block inside card
        txt_children = []
        has_badge = card.get("badge") not in ("", None)
        has_metric = card.get("metric") not in ("", None)
        if has_badge or has_metric:
            meta_parts = []
            if has_badge:
                meta_parts.append({"text": str(card["badge"]), "color": acc_hex if is_emph else "muted", "weight": 700})
            if has_badge and has_metric:
                meta_parts.append({"text": "  ·  ", "color": "muted", "weight": 400})
            if has_metric:
                meta_parts.append({"text": str(card["metric"]), "color": acc_hex, "weight": 700})
            txt_children.append(_text_leaf(
                f"{bid}--c{idx}-meta", meta_parts, role="caption",
                style={"font_size": 12.0},
            ))
        txt_children.append(_text_leaf(
            f"{bid}--c{idx}-title", str(card["title"]), role="heading",
            style={"color": acc_hex if is_emph else "primary", "font_size": _SPOT_TITLE, "weight": 700, "line_height": 1.24},
        ))
        if card.get("detail") not in ("", None):
            txt_children.append(_text_leaf(
                f"{bid}--c{idx}-detail", str(card["detail"]), role="body",
                style={"color": "text", "font_size": _SPOT_BODY, "line_height": 1.34},
            ))

        art_well_fill = _tint(acc_hex, 0.94) if is_emph else _resolve_hex("accentSurface", tokens)
        if art_position == "top":
            art_leaf = {"id": f"{bid}--c{idx}-art", "type": "leaf", "height": art_h, "element": svg_el}
            art_well = _col(
                f"{bid}--c{idx}-well", [art_leaf],
                gap=0, padding=[_SPOT_TOP_PAD] * 4,
                surface={"fill": art_well_fill, "stroke": "none", "shape": "roundRect", "rx": 10},
            )
            card_inner = [art_well, _col(f"{bid}--c{idx}-txt", txt_children, gap=6)]
            card_gap = 12
        else:
            art_leaf = {"id": f"{bid}--c{idx}-art", "type": "leaf", "width": art_w, "height": art_h, "element": svg_el}
            art_well = _col(
                f"{bid}--c{idx}-well", [art_leaf],
                gap=0, padding=[_SPOT_SIDE_PAD] * 4,
                surface={"fill": art_well_fill, "stroke": "none", "shape": "roundRect", "rx": 10},
                align="center", justify="center",
            )
            text = _col(f"{bid}--c{idx}-txt", txt_children, gap=5, justify="center")
            # _grid converts numeric weights to fractions. Here only text is flexible.
            card_inner = [{"id": f"{bid}--c{idx}-row", "type": "grid", "children": [art_well, text],
                           "columns": [art_w + 2 * _SPOT_SIDE_PAD, {"fr": 1}],
                           "column_gap": _SPOT_SIDE_GAP, "row_gap": 0}]
            card_gap = 0

        card_surface: dict = {
            "fill": fill_hex,
            "stroke": border_hex,
            "stroke_width": 2.0 if is_emph else 1.0,
            "shape": "roundRect",
            "rx": 12,
        }

        card_nodes.append(_col(
            f"{bid}--c{idx}", card_inner,
            gap=card_gap,
            padding=[_SPOT_PAD] * 4,
            surface=card_surface,
        ))

    grid_node = _grid(f"{bid}--grid", card_nodes, [1] * cols, column_gap=_SPOT_COL_GAP, row_gap=_SPOT_ROW_GAP)
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", str(spec["heading"]), role="heading"), grid_node], gap=10)
    grid_node["id"] = bid
    return grid_node


EDITORIAL_SVG_COMPILERS = {
    "editorial_split": compile_editorial_split,
    "annotated_illustration": compile_annotated_illustration,
    "hero_backdrop": compile_hero_backdrop,
    "spot_card_grid": compile_spot_card_grid,
}
