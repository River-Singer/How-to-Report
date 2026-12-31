"""Curated mid-level Storybook UI blocks DSL lowered to presentation_layout.py trees.

Use ui_block_catalog() for current UI blocks and groups. The `split` (horizontal)
and `stack` (vertical) composites arrange these blocks.
- The full visual asset registry lives in assets/design-system/visual-asset-registry.json.
- Every block compiles deterministically to pure geometry-free presentation_layout.py
  nodes, preserving full text measurement, automatic reflow, live fact references, and
  active Theme Pack / palette color inheritance while cutting typical single-slide JSON
  from ~550 lines down to ~35-55 lines.
"""
from __future__ import annotations

import copy
from pathlib import Path
import re
from typing import Callable, TypedDict

from presentation_chart_context import FT_CHART_FLOOR_PX, note_floor
from presentation_palette import label_ink
from report_ppt import TemplateInputError

VERSION = "0.1"
ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]*$")

CONTACT_SHEETS = {
    "skeleton": {
        "id": "sheet-01-skeleton",
        "title": "01 · 通用骨架、中层版面原语与 68 种 FT 图表直通（9 项）",
        "path": "assets/design-system/contact-sheets/01-skeleton-blocks.png",
        "blocks": ["slide_header", "source_footer", "callout_banner", "badge_row", "kpi_strip", "ft_chart", "section_band", "structured_list_card", "paired_evidence_card"],
    },
    "budget": {
        "id": "sheet-02-budget-proposal",
        "title": "02 · 立项、明细表与精选模板桥（6 项）",
        "path": "assets/design-system/contact-sheets/02-budget-proposal-blocks.png",
        "blocks": ["budget_bridge", "evidence_table", "decision_matrix", "risk_mitigation_rows", "stage_table_with_rules", "template_design"],
    },
    "activity": {
        "id": "sheet-03-activity-project",
        "title": "03 · 状态、时间轴、甘特路线图与价值链（6 项）",
        "path": "assets/design-system/contact-sheets/03-activity-project-blocks.png",
        "blocks": ["status_track", "interval_timeline", "gantt_roadmap", "workstream_roadmap", "chevron_flow", "porter_value_chain"],
    },
    "architecture": {
        "id": "sheet-04-architecture-review",
        "title": "04 · 系统架构、能力地图、实体拓扑、辐射、组织、导图与手画/编排 SVG（14 项）",
        "path": "assets/design-system/contact-sheets/04-architecture-review-blocks.png",
        "blocks": ["architecture_frame", "business_capability_map", "entity_topology", "hub_spoke", "input_platform_output", "anchor_feature_grid", "annotated_figure", "org_chart", "mind_map", "custom_svg", "editorial_split", "annotated_illustration", "hero_backdrop", "spot_card_grid"],
    },
    "diagram": {
        "id": "sheet-05-argument-diagrams",
        "title": "05 · 步序、时序、状态转换、流程、泳道、条件分流、公式推演与双极对抗图示（10 项）",
        "path": "assets/design-system/contact-sheets/05-argument-diagram-blocks.png",
        "blocks": ["step_sequence", "sequence_diagram", "state_transition", "process_flow", "swimlane_flow", "fork_paths", "triage_flow", "fishbone_cause", "equation_synthesis", "bipolar_watershed"],
    },
    "topology": {
        "id": "sheet-06-topology-architecture",
        "title": "06 · 战略屋、层级树、金字塔与圈层循环（6 项）",
        "path": "assets/design-system/contact-sheets/06-topology-architecture-blocks.png",
        "blocks": ["house_pillars", "tree_diagram", "decision_tree", "pyramid_tiers", "onion_layers", "cycle_loop"],
    },
    "roadmap": {
        "id": "sheet-07-roadmap-value",
        "title": "07 · 构成、漏斗、小倍图、多维对比、关联矩阵、假设辩论、分级决策与标准申请表（12 项）",
        "path": "assets/design-system/contact-sheets/07-roadmap-value-blocks.png",
        "blocks": ["composition_bar", "funnel_flow", "small_multiples", "quadrant_matrix", "value_matrix", "dimension_compare", "relationship_matrix", "venn_overlap", "bridge_gap", "as_is_to_be", "decision_ask", "form_template"],
    },
}

# 3 visual Contact Sheets covering ALL 68 Financial Times Visual Vocabulary executable charts (via ui.ft_chart)
FT_CHART_SHEETS = {
    "ft_compare": {
        "id": "sheet-08-ft-deviation-correlation-ranking-magnitude",
        "title": "08 · FT 图表库（一）：偏差 / 相关 / 排序 / 规模",
        "path": "assets/design-system/contact-sheets/08-ft-charts-compare-rank.png",
        "categories": ["deviation", "correlation", "ranking", "magnitude"],
    },
    "ft_time_dist": {
        "id": "sheet-09-ft-time-distribution",
        "title": "09 · FT 图表库（二）：趋势时序 / 分布离散",
        "path": "assets/design-system/contact-sheets/09-ft-charts-time-dist.png",
        "categories": ["change-over-time", "distribution"],
    },
    "ft_part_flow_spatial": {
        "id": "sheet-10-ft-part-flow-spatial",
        "title": "10 · FT 图表库（三）：构成占比 / 流量网络 / 空间地理",
        "path": "assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png",
        "categories": ["part-to-whole", "flow", "spatial"],
    },
}

ICON_CONTACT_SHEET = {
    "id": "sheet-11-semantic-icons",
    "title": "11 · 82 个常用语义矢量图标速查（8 大场景 · 含 IT 架构专用图标 · 原生可编辑路径）",
    "path": "assets/design-system/contact-sheets/11-semantic-icons-gallery.png",
}


def _safe_id(value, where):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise TemplateInputError(f"{where}: expected stable SVG-compatible ID, got {value!r}")
    return value


def _accent_colors(tokens):
    if isinstance(tokens, dict):
        cat = tokens.get("color", {}).get("palette", {}).get("categorical")
        if isinstance(cat, list) and cat:
            return list(cat)
        slots = tokens.get("theme", {}).get("slots", {})
        found = [slots.get(f"accent{i}") for i in range(1, 7) if slots.get(f"accent{i}")]
        if found:
            return found
    return ["#333F48", "#0077C8", "#A6BBC8", "#FFC72C", "#CB333B", "#84BD00"]


def _resolve_hex(color_token, tokens):
    if isinstance(color_token, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color_token):
        return color_token
    from presentation_palette import describe_palette, palette_color
    if isinstance(tokens, dict):
        c = palette_color(tokens, color_token)
        if c:
            return c
        role = tokens.get("color", {}).get("roles", {}).get(color_token, color_token)
        slot = tokens.get("theme", {}).get("slots", {}).get(role)
        if isinstance(slot, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", slot):
            return slot
    if isinstance(color_token, str):
        classic_roles = describe_palette("classic").get("roles", {})
        if color_token in classic_roles:
            return classic_roles[color_token]
    return "#333F48"


def normalize_rich_text(text_or_runs, *, highlight=None, highlights=None, highlight_color="secondary"):
    """Unified RichText normalizer: accepts string, runs list (supporting bold->weight), highlight, or highlights list."""
    if isinstance(text_or_runs, list) and text_or_runs and isinstance(text_or_runs[0], dict) and "text" in text_or_runs[0]:
        out_runs = []
        for r in text_or_runs:
            nr = copy.deepcopy(r)
            if nr.pop("bold", False) and "weight" not in nr:
                nr["weight"] = 700
            out_runs.append(nr)
        return ("runs", out_runs)
    if isinstance(text_or_runs, str):
        spans: list[tuple[str, str, int]] = []
        if isinstance(highlights, list) and highlights:
            for item in highlights:
                if isinstance(item, str) and item:
                    spans.append((item, highlight_color, 700))
                elif isinstance(item, dict) and item.get("text"):
                    spans.append((str(item["text"]), str(item.get("color") or highlight_color), int(item.get("weight") or 700)))
        elif isinstance(highlight, str) and highlight:
            spans.append((highlight, highlight_color, 700))
        if spans:
            segments: list[dict] = [{"text": text_or_runs}]
            for phrase, col, wt in spans:
                next_segs: list[dict] = []
                matched = False
                for seg in segments:
                    if matched or "color" in seg or "weight" in seg or phrase not in seg["text"]:
                        next_segs.append(seg)
                        continue
                    before, sep, after = seg["text"].partition(phrase)
                    if before:
                        next_segs.append({"text": before})
                    next_segs.append({"text": sep, "color": col, "weight": wt})
                    if after:
                        next_segs.append({"text": after})
                    matched = True
                segments = next_segs
            if len(segments) > 1 or any("color" in s or "weight" in s for s in segments):
                return ("runs", segments)
    return ("text", copy.deepcopy(text_or_runs))


def _text_leaf(node_id, text_or_runs, *, role="body", style=None, highlight=None, highlights=None, highlight_color="secondary", **extra):
    el = {"type": "text", "role": role}
    kind_rt, payload_rt = normalize_rich_text(
        text_or_runs, highlight=highlight, highlights=highlights, highlight_color=highlight_color
    )
    el[kind_rt] = payload_rt
    if style:
        el["style"] = copy.deepcopy(style)
    return {"id": node_id, "type": "leaf", "element": el, **extra}


def _col(node_id, children, *, gap=12, **extra):
    return {"id": node_id, "type": "column", "gap": gap, "children": children, **extra}


def _grid(node_id, children, weights, *, gap=20, column_gap=None, row_gap=None, **extra):
    node = {
        "id": node_id, "type": "grid",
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


def _rule_leaf(node_id, height=2, fill="primary"):
    return {"id": node_id, "type": "leaf", "height": height,
            "element": {"type": "shape", "shape": "rect", "fill": fill, "stroke": "none"}}


def _copy_refs(spec, target):
    for key in ("metadata", "source_ref", "content_ref", "relation_ref",
                "width", "height", "min_width", "max_width", "min_height", "max_height",
                "basis", "grow", "shrink", "align_self", "justify_self", "column_span", "margin"):
        if key in spec:
            target[key] = copy.deepcopy(spec[key])
    return target


# ============================================================================
# 19 Curated Block Compilers
# ============================================================================

def _page_on_dark(tokens):
    return isinstance(tokens, dict) and bool(tokens.get("_page_on_dark"))


def _label_role(tokens):
    # The base template has caption but no labelStrong. An unknown role is
    # otherwise lowered to body by the renderer, misclassifying small tags.
    font = (tokens or {}).get("font", {})
    known = set(font.get("sizes", {})) | set(font.get("textStyles", {}))
    return next((role for role in ("labelStrong", "label", "caption") if role in known), "labelStrong")


def _b_slide_header(bid, spec, tokens):
    on_dark = _page_on_dark(tokens)
    tok_hmode = str((tokens or {}).get("header_mode") or "").strip().lower() if isinstance(tokens, dict) else ""
    tok_dprof = str((tokens or {}).get("discourse_profile") or "").strip().lower() if isinstance(tokens, dict) else ""
    hmode = str(spec.get("header_mode") or tok_hmode or "").strip().lower()
    if not hmode:
        if tok_dprof == "zh_institutional":
            hmode = "zh_nominal_topic"
        elif tok_dprof in {"en_executive", "jv_bilingual_en"}:
            hmode = "en_kicker_action"
        else:
            hmode = "topic_plus_takeaway"
    suppress_takeaway = (hmode in {"zh_nominal_topic", "en_kicker_action"}) and not bool(spec.get("force_takeaway"))

    from presentation_layout_styles import active_layout_style_id
    ls_id = active_layout_style_id(tokens)
    top_children = []
    if spec.get("kicker"):
        kicker_color = spec.get("kicker_color", "#E2EEFF" if on_dark else ("secondary" if ls_id == "soft_capsule_bento" else "muted"))
        if ls_id == "soft_capsule_bento" and not on_dark:
            k_txt = str(spec["kicker"]).strip()
            top_children.append(_col(
                f"{bid}--kicker",
                [_text_leaf(f"{bid}--kicker-t", k_txt, role=_label_role(tokens),
                            style={"color": "secondary", "weight": 700, "font_size": spec.get("kicker_size", 13), "align": "center"})],
                gap=0, width=_pill_width(k_txt, font_size=13.0, pad_x=12.0, min_w=72.0), align_self="start",
                padding=[12, 3, 12, 3], surface={"fill": "#E6F0FA", "shape": "roundRect", "rx": 999},
            ))
        else:
            top_children.append(_text_leaf(
                f"{bid}--kicker", spec["kicker"], role=_label_role(tokens),
                style={"color": kicker_color, "weight": 700, "font_size": spec.get("kicker_size", 13)},
            ))
    title_style = {"weight": 700}
    if "font_size" in spec:
        title_style["font_size"] = spec["font_size"]
    elif hmode == "zh_nominal_topic":
        title_style["font_size"] = 28
    if "title_color" in spec:
        title_style["color"] = spec["title_color"]
    elif on_dark:
        title_style["color"] = "#FFFFFF"
    else:
        title_style["color"] = "primary"
    default_hi = "#FFE066" if on_dark else "secondary"
    top_children.append(_text_leaf(
        f"{bid}--title", spec["title"], role="title",
        style=title_style,
        highlight=spec.get("highlight"),
        highlight_color=spec.get("highlight_color", default_hi),
    ))
    logo_clear = 0
    if isinstance(tokens, dict) and isinstance(tokens.get("theme_pack"), dict):
        if tokens.get("_page_role", "content") not in {"cover", "closing"}:
            logo_clear = int(tokens["theme_pack"].get("chrome", {}).get("header_right_clearance") or 0)
    children = []
    if logo_clear > 0:
        children.append(_col(f"{bid}--top", top_children, gap=spec.get("gap", 6), padding=[0, 0, logo_clear, 0]))
    else:
        children.extend(top_children)
    body_px = float((tokens or {}).get("font", {}).get("sizes", {}).get("body") or 18.6667)
    default_takeaway_px = round(max(body_px, 18.67), 2) if body_px <= 19.5 else 16
    default_subtitle_px = round(max(body_px * 0.86, 16.0), 2) if body_px <= 19.5 else 16
    if spec.get("takeaway") and not suppress_takeaway:
        tk_color = spec.get("takeaway_color", "#FFFFFF" if on_dark else "primary")
        tk_leaf = _text_leaf(
            f"{bid}--takeaway", spec["takeaway"], role="body",
            style={"color": tk_color, "weight": 600, "font_size": spec.get("takeaway_size", default_takeaway_px)},
            highlight=spec.get("takeaway_highlight"),
            highlight_color=spec.get("takeaway_highlight_color", default_hi),
        )
        if spec.get("takeaway_rail", True) and not on_dark:
            children.append(_col(
                f"{bid}--takeaway-box", [tk_leaf], gap=0, padding=[12, 2, 0, 2],
                surface={"accent": {"kind": "rail", "color": spec.get("takeaway_rail_color", "secondary"), "thickness": 3, "gap": 10}},
            ))
        else:
            children.append(tk_leaf)
    if spec.get("subtitle") and not (hmode == "zh_nominal_topic" and not bool(spec.get("force_takeaway"))):
        sub_color = spec.get("subtitle_color", "#E6ECF5" if on_dark else "muted")
        children.append(_text_leaf(f"{bid}--subtitle", spec["subtitle"], role="body",
                                   style={"color": sub_color, "font_size": spec.get("subtitle_size", default_subtitle_px)}))
    if spec.get("rule", True):
        if ls_id == "soft_capsule_bento" and not on_dark:
            default_rule = "#DCE5F0"
            default_rule_h = 1.0
        elif ls_id == "frameless_swiss" and not on_dark:
            default_rule = "#1F2933"
            default_rule_h = 1.5
        else:
            default_rule = "#FFFFFF" if on_dark else "primary"
            default_rule_h = 1.5 if hmode == "zh_nominal_topic" else 2
        children.append(_rule_leaf(f"{bid}--rule", height=spec.get("rule_height", default_rule_h), fill=spec.get("rule_color", default_rule)))
    default_gap = 6 if hmode == "zh_nominal_topic" else 8
    return _col(bid, children, gap=spec.get("gap", default_gap))


def _b_source_footer(bid, spec, tokens):
    default_color = "#DCE6F5" if _page_on_dark(tokens) else "muted"
    left = _text_leaf(f"{bid}--text", spec["text"], role="caption", style={"color": spec.get("color", default_color)})
    if spec.get("right_text"):
        right = _text_leaf(f"{bid}--right", spec["right_text"], role="caption",
                           style={"color": spec.get("color", default_color), "align": "right"})
        return _grid(bid, [left, right], [4, 1], column_gap=16, row_gap=0)
    left["id"] = bid
    return left


def _icon_leaf(node_id, icon_name, tokens, *, size=22.0, color="secondary", badge_fill=None, badge_rx=6.0, badge_pad=5.0):
    from presentation_icons import render_icon_standalone_svg
    ic_hex = _resolve_hex(color, tokens)
    bf_hex = _resolve_hex(badge_fill, tokens) if badge_fill else None
    svg, w, h = render_icon_standalone_svg(
        icon_name, size=size, color=ic_hex, badge_fill=bf_hex, badge_rx=badge_rx, badge_pad=badge_pad,
    )
    return {
        "id": node_id, "type": "leaf", "width": w, "height": h,
        "element": {"type": "canvas_svg", "svg": svg, "fallback": "reject", "min_text_pt": 9.0, "alt": f"icon:{icon_name}"},
    }


def _kpi_micro_visual_leaf(node_id, item, accent_color, tokens):
    """Build a crisp native-editable micro-sparkline or target progress gauge inside a KPI card."""
    acc_hex = _resolve_hex(accent_color, tokens)
    muted_hex = _resolve_hex("muted", tokens)
    border_hex = _resolve_hex("border", tokens)
    from presentation_ui_diagrams import _tint
    soft_hex = _tint(acc_hex, 0.86)

    if isinstance(item.get("sparkline"), list) and len(item["sparkline"]) >= 3:
        vals = [float(v) for v in item["sparkline"][:12]]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) if hi > lo else 1.0
        w, h = 210.0, 34.0
        pad_x, pad_y = 6.0, 5.0
        step = (w - pad_x * 2) / (len(vals) - 1)
        pts = [(pad_x + i * step, h - pad_y - ((v - lo) / span) * (h - pad_y * 2)) for i, v in enumerate(vals)]
        line_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area_pts = f"{pts[0][0]:.1f},{h - pad_y:.1f} " + line_pts + f" {pts[-1][0]:.1f},{h - pad_y:.1f}"
        lx, ly = pts[-1]
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}">'
            f'<polygon points="{area_pts}" fill="{soft_hex}"/>'
            f'<polyline points="{line_pts}" fill="none" stroke="{acc_hex}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.6" fill="{acc_hex}"/>'
            f'</svg>'
        )
        return {
            "id": node_id, "type": "leaf", "height": 34.0,
            "element": {"type": "canvas_svg", "svg": svg, "fallback": "reject", "min_text_pt": 9.0, "alt": "kpi-sparkline"},
        }

    prog_raw = item.get("progress")
    if isinstance(prog_raw, (int, float)) and not isinstance(prog_raw, bool):
        frac = float(prog_raw) / 100.0 if float(prog_raw) > 1.0 else float(prog_raw)
        frac = max(0.0, min(1.0, frac))
        t_raw = item.get("target_mark")
        t_frac = None
        if isinstance(t_raw, (int, float)) and not isinstance(t_raw, bool):
            t_frac = max(0.0, min(1.0, float(t_raw) / 100.0 if float(t_raw) > 1.0 else float(t_raw)))
        w, h = 210.0, 26.0
        bar_w, bar_h, by = 154.0, 10.0, 8.0
        fill_w = max(2.0, bar_w * frac)
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}">',
            f'<rect x="0" y="{by:g}" width="{bar_w:g}" height="{bar_h:g}" rx="5" fill="{border_hex}"/>',
            f'<rect x="0" y="{by:g}" width="{fill_w:.1f}" height="{bar_h:g}" rx="5" fill="{acc_hex}"/>',
        ]
        if t_frac is not None:
            tx = bar_w * t_frac
            parts.append(f'<line x1="{tx:.1f}" y1="{by - 3:.1f}" x2="{tx:.1f}" y2="{by + bar_h + 3:.1f}" stroke="{muted_hex}" stroke-width="2"/>')
        pct_str = f"{frac * 100:.0f}%"
        parts.append(f'<text x="{bar_w + 8:.1f}" y="{by + bar_h - 0.5:.1f}" font-family="Arial, Microsoft YaHei" font-size="13" font-weight="700" fill="{acc_hex}">{pct_str}</text>')
        parts.append("</svg>")
        return {
            "id": node_id, "type": "leaf", "height": 26.0,
            "element": {"type": "canvas_svg", "svg": "".join(parts), "fallback": "reject", "min_text_pt": 9.0, "alt": "kpi-progress"},
        }
    return None


def _b_callout_banner(bid, spec, tokens):
    # Restrained executive default: neutral slate frame unless author explicitly requests accent/risk tone
    tone = str(spec.get("tone") or "").strip().lower()
    variant = str(spec.get("variant") or "").strip().lower()
    explicit_accent = spec.get("accent_color")
    if explicit_accent is not None:
        resolved_accent = explicit_accent
        default_fill = "accentSurface"
    elif tone in {"accent", "focus", "highlight"}:
        resolved_accent = "secondary"
        default_fill = "accentSurface"
    elif tone in {"risk", "danger", "warning"}:
        resolved_accent = "danger"
        default_fill = "accentSurface"
    else:
        # Calm neutral default: avoids decorative loud-blue rails ("为设计而设计") on ordinary notes/boundaries
        resolved_accent = "primary"
        default_fill = "surface"

    # Compact bottom conclusion strip (`variant: "verdict_strip"`) for left-branching Chinese institutional slides
    if variant == "verdict_strip":
        body_payload = spec.get("runs") if "runs" in spec else spec.get("text")
        if body_payload is None:
            raise TemplateInputError(f"{bid} (callout_banner/verdict_strip): requires 'text' or 'runs'")
        vs_fs = float(spec.get("font_size") or 15.0)
        vs_runs = []
        lbl_txt = str(spec.get("label") or "").strip()
        if lbl_txt:
            lbl_sep = "" if lbl_txt.endswith(("：", ":")) else "："
            vs_runs.append({"text": f"{lbl_txt}{lbl_sep}", "weight": 700, "color": resolved_accent})
        if isinstance(body_payload, list):
            vs_runs.extend(body_payload)
        else:
            vs_runs.append({"text": str(body_payload), "color": spec.get("body_color", "text")})
        vs_leaf = _text_leaf(
            f"{bid}--body",
            vs_runs,
            role="body",
            style={"font_size": vs_fs, "line_height": float(spec.get("line_height") or 1.32)},
        )
        from presentation_layout_styles import active_layout_style_id
        _vs_ls = active_layout_style_id(tokens)
        if _vs_ls == "soft_capsule_bento":
            vs_surface = {
                "fill": spec.get("fill", "#FFFFFF"),
                "shape": "roundRect", "rx": 14,
                "accent": {"kind": "rail", "color": resolved_accent, "thickness": 4, "gap": 12},
            }
        elif _vs_ls == "frameless_swiss":
            vs_surface = {
                "fill": spec.get("fill", "#FAF9F5"),
                "accent": {"kind": "rail", "color": resolved_accent, "thickness": 2, "gap": 12},
            }
        else:
            vs_surface = {
                "fill": spec.get("fill", "#F6F8FA"),
                "stroke": spec.get("border_color", "border"),
                "stroke_width": 1,
                "accent": {"kind": "rail", "color": resolved_accent, "thickness": 3, "gap": 10},
            }
        return _col(bid, [vs_leaf], gap=0, padding=spec.get("padding", [14, 8, 14, 8]), surface=vs_surface)

    children = []
    if spec.get("label"):
        lbl_style = {"color": resolved_accent, "weight": 700}
        if "label_size" in spec:
            lbl_style["font_size"] = spec["label_size"]
        children.append(_text_leaf(
            f"{bid}--label", spec["label"], role="bodyStrong",
            style=lbl_style,
        ))
    body_payload = spec.get("runs") if "runs" in spec else spec.get("text")
    if body_payload is None:
        raise TemplateInputError(f"{bid} (callout_banner): requires 'text' or 'runs'")
    body_style = {}
    for sk in ("paragraph_gap", "line_height", "font_size", "align"):
        if sk in spec:
            body_style[sk] = spec[sk]
    if "body_color" in spec:
        body_style["color"] = spec["body_color"]
    # Auto-add clean 6pt (8px) paragraph gap when logical multi-paragraph text ('\n') is used under report-14pt
    if "paragraph_gap" not in body_style:
        cb_body_px = float((tokens or {}).get("font", {}).get("sizes", {}).get("body") or 18.6667)
        has_nl = (
            (isinstance(body_payload, str) and "\n" in body_payload)
            or (isinstance(body_payload, list) and any(isinstance(r, dict) and "\n" in str(r.get("text") or "") for r in body_payload))
        )
        if has_nl and cb_body_px <= 19.5:
            body_style["paragraph_gap"] = 8
    if "line_height" not in body_style and isinstance(tokens, dict):
        lang_lo = tokens.get("language_layout")
        if isinstance(lang_lo, dict) and lang_lo.get("prose_line_height"):
            body_style["line_height"] = lang_lo["prose_line_height"]
    children.append(_text_leaf(
        f"{bid}--body", body_payload, role=spec.get("role", "body"),
        style=body_style or None,
        highlight=spec.get("highlight"),
        highlights=spec.get("highlights"),
        highlight_color=resolved_accent,
    ))
    if spec.get("card_style") or spec.get("style_variant"):
        from presentation_ui_styles import resolve_layout_card_surface
        surface = resolve_layout_card_surface(
            spec.get("card_style") or spec.get("style_variant"),
            accent_color=resolved_accent,
            is_focal=(tone in {"accent", "focus", "highlight", "risk", "danger"} or explicit_accent is not None),
            default_fill=spec.get("fill", default_fill),
        )
    else:
        surface = {
            "fill": spec.get("fill", default_fill),
            "accent": {
                "kind": spec.get("accent_kind", "rail"),
                "color": resolved_accent,
                "thickness": spec.get("accent_thickness", 4),
                "gap": 12,
            },
        }
        if resolved_accent == "primary" and not spec.get("borderless"):
            surface["stroke"] = spec.get("border_color", "border")
            surface["stroke_width"] = 1
    if spec.get("icon"):
        ic = _icon_leaf(f"{bid}--ic", spec["icon"], tokens, size=22.0,
                        color=resolved_accent, badge_fill="surface", badge_rx=14.0, badge_pad=5.0)
        text_col = _col(f"{bid}--txt", children, gap=4, grow=1, basis=0)
        return {"id": bid, "type": "row", "gap": 12, "align": "center",
                "padding": spec.get("padding", [18, 12, 18, 12]), "surface": surface, "children": [ic, text_col]}
    return _col(bid, children, gap=6, padding=spec.get("padding", [20, 14, 18, 14]), surface=surface)


def _b_badge_row(bid, spec, tokens):
    children = []
    if spec.get("heading"):
        children.append(_text_leaf(f"{bid}--heading", spec["heading"], role="heading"))
    if "groups" in spec:
        groups = spec["groups"]
        if isinstance(groups, dict):
            groups = [{"label": k, "items": v} if isinstance(v, list) else {"label": k, "text": str(v)}
                      for k, v in groups.items()]
        if not isinstance(groups, list) or not groups:
            raise TemplateInputError(f"{bid}: badge_row.groups must be a nonempty array or mapping")
        sep = spec.get("separator", "  ·  ")
        cells = []
        for idx, grp in enumerate(groups):
            label = grp.get("label", "")
            items_val = grp.get("items")
            body = sep.join(items_val) if isinstance(items_val, list) else grp.get("text", "")
            runs = []
            if label:
                runs.append({"text": f"{label}　", "weight": 700, "color": grp.get("color", "secondary")})
            if body:
                runs.append({"text": body})
            cells.append(_text_leaf(f"{bid}--g{idx+1}", runs or [{"text": ""}], role="body"))
        cols = spec.get("columns") or len(cells)
        children.append(_grid(f"{bid}--grid", cells, [1] * min(cols, len(cells)),
                              column_gap=spec.get("column_gap", 25), row_gap=10))
    elif "badges" in spec:
        badges = spec["badges"]
        if not isinstance(badges, list) or not badges:
            raise TemplateInputError(f"{bid}: badge_row.badges must be a nonempty array")
        cells = []
        for idx, badge in enumerate(badges):
            text = badge["text"] if isinstance(badge, dict) else str(badge)
            fill = badge.get("fill", "accentSurface") if isinstance(badge, dict) else "accentSurface"
            fg = label_ink(_resolve_hex(fill, tokens))
            cells.append(_col(
                f"{bid}--b{idx+1}",
                [_text_leaf(f"{bid}--b{idx+1}-t", text, role="labelStrong", style={"color": fg, "align": "center"})],
                padding=[12, 8, 12, 8],
                surface={"fill": fill, "stroke": "border", "stroke_width": 1},
            ))
        cols = spec.get("columns") or min(len(cells), 4)
        children.append(_grid(f"{bid}--grid", cells, [1] * cols, column_gap=14, row_gap=10))
    else:
        raise TemplateInputError(f"{bid}: badge_row requires 'groups' or 'badges'")
    extra = {}
    if spec.get("top_rule", True):
        extra["padding"] = spec.get("padding", [0, 14, 0, 0])
        extra["surface"] = {"accent": {"kind": "rule", "color": "border", "thickness": 1, "gap": 10}}
    return _col(bid, children, gap=spec.get("gap", 10), **extra)


_KPI_TONE_COLOR = {
    "risk": "danger",
    "danger": "danger",
    "negative": "danger",
    "alert": "danger",
    "warn": "warning",
    "warning": "warning",
    "positive": "positive",
    "ok": "positive",
    "success": "positive",
    "good": "positive",
    "accent": "secondary",
    "focus": "secondary",
    "focal": "secondary",
    "neutral": "primary",
    "muted": "muted",
}
_KPI_EMPHASIS_TONES = frozenset({"danger", "warning", "positive", "secondary"})


def _b_kpi_strip(bid, spec, tokens):
    items = spec.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 6:
        raise TemplateInputError(f"{bid}: kpi_strip.items requires 1..6 metric cards")
    from presentation_palette import contrast_ratio
    card_fill = spec.get("card_fill", "accentSurface")
    card_bg_hex = _resolve_hex(card_fill, tokens)
    resolved_tones = []
    for item in items:
        raw_tone = str(item.get("tone") or "").strip().lower()
        resolved_tones.append(_KPI_TONE_COLOR.get(raw_tone) if raw_tone else None)
    any_explicit_hi = any(
        item.get("highlight") or item.get("accent") or (t in _KPI_EMPHASIS_TONES)
        for item, t in zip(items, resolved_tones)
    )
    cards = []
    for idx, (item, tone_color) in enumerate(zip(items, resolved_tones)):
        # Black/gray/white structural primary; accent/semantic tone restrained to explicitly emphasized or first focal card.
        has_sem_tone = tone_color in _KPI_EMPHASIS_TONES
        is_focal = bool(item.get("highlight")) or has_sem_tone or (not any_explicit_hi and idx == 0)
        rule_color = item.get("accent") or tone_color or ("secondary" if is_focal else "primary")
        val_candidate = item.get("accent") or tone_color or ("secondary" if item.get("highlight") else "primary")
        val_hex = _resolve_hex(val_candidate, tokens)
        val_color = val_candidate if contrast_ratio(val_hex, card_bg_hex) >= 4.2 else "primary"
        val = item["value"]
        unit = item.get("unit", "")
        val_size = spec.get("value_size", 30 if len(items) == 6 else 32)
        if isinstance(val, dict) and "ref" in val:
            display = [val, unit] if unit else val
            val_leaf = _text_leaf(
                f"{bid}--k{idx+1}-val", display, role=spec.get("value_role", "metricCompact"),
                style={"color": val_color, "weight": 700, "font_size": val_size},
            )
        elif isinstance(unit, str) and unit.strip() and unit.strip() not in {"%", "‰", "°"} and (len(unit.strip()) >= 3 or unit.strip()[0].isascii()):
            import ppt_runtime
            ppt_runtime._engine_modules()
            from text_measure import measure_text
            u_clean = unit.strip()
            u_size = max(14, int(round(val_size * 0.48)))
            u_color = "muted" if contrast_ratio(_resolve_hex("muted", tokens), card_bg_hex) >= 4.0 else val_color
            val_str = str(val)
            ff = ((tokens.get("font") or {}).get("families") or {}).get("heading", "Arial") if isinstance(tokens, dict) else "Arial"
            num_w = round(measure_text(val_str, size=float(val_size), family=ff, weight="700") + 10.0, 1)
            val_num_leaf = {
                **_text_leaf(
                    f"{bid}--k{idx+1}-val", val_str, role=spec.get("value_role", "metricCompact"),
                    style={"color": val_color, "weight": 700, "font_size": val_size},
                ),
                "basis": num_w,
                "shrink": 0,
            }
            unit_leaf = _text_leaf(
                f"{bid}--k{idx+1}-unit", u_clean, role="labelStrong",
                style={"color": u_color, "weight": 600, "font_size": u_size},
            )
            val_leaf = {
                "id": f"{bid}--k{idx+1}-valrow",
                "type": "row",
                "gap": 4,
                "align": "end",
                "children": [val_num_leaf, {**unit_leaf, "grow": 1, "basis": 0}],
            }
        else:
            display = f"{val}{unit}"
            val_leaf = _text_leaf(
                f"{bid}--k{idx+1}-val", display, role=spec.get("value_role", "metricCompact"),
                style={"color": val_color, "weight": 700, "font_size": val_size},
            )
        lbl_leaf = _text_leaf(f"{bid}--k{idx+1}-label", item["label"], role="labelStrong", style={"color": "muted"})
        if item.get("icon"):
            ic_leaf = _icon_leaf(f"{bid}--k{idx+1}-ic", item["icon"], tokens, size=18.0,
                                 color=rule_color, badge_fill="surface", badge_rx=6.0, badge_pad=4.0)
            hdr_node = {"id": f"{bid}--k{idx+1}-hdr", "type": "row", "gap": 8, "align": "center",
                        "children": [ic_leaf, {**lbl_leaf, "grow": 1, "basis": 0}]}
        else:
            hdr_node = lbl_leaf
        parts = [
            hdr_node,
            val_leaf,
        ]
        micro = _kpi_micro_visual_leaf(f"{bid}--k{idx+1}-vis", item, rule_color, tokens)
        if micro is not None:
            parts.append(micro)
        if item.get("delta"):
            delta_color = item.get("delta_color") or (
                tone_color if has_sem_tone else ("secondary" if is_focal else "muted")
            )
            d_hex = _resolve_hex(delta_color, tokens)
            if contrast_ratio(d_hex, card_bg_hex) < 4.2:
                delta_color = "primary"
            parts.append(_text_leaf(f"{bid}--k{idx+1}-delta", item["delta"], role="labelStrong",
                                    style={"color": delta_color}))
        if item.get("note") or item.get("note_runs"):
            note_payload = item.get("note_runs") if "note_runs" in item else item.get("note")
            parts.append(_text_leaf(
                f"{bid}--k{idx+1}-note", note_payload, role="caption",
                style={"color": "muted"},
                highlight=item.get("note_highlight"),
                highlight_color=rule_color,
            ))
        if spec.get("card_style") or spec.get("style_variant") or (isinstance(tokens, dict) and tokens.get("_custom_skin")):
            from presentation_ui_styles import resolve_layout_card_surface
            card_surface = resolve_layout_card_surface(
                spec.get("card_style") or spec.get("style_variant"),
                accent_color=rule_color,
                is_focal=is_focal,
                default_fill=card_fill,
                custom_skin=tokens.get("_custom_skin") if isinstance(tokens, dict) else None,
            )
        else:
            card_surface = {
                "fill": card_fill,
                "accent": {"kind": "rule", "color": rule_color, "thickness": 3 if not is_focal else 4, "gap": 10},
            }
        cards.append(_col(
            f"{bid}--k{idx+1}", parts, gap=6,
            padding=[14, 14, 14, 12],
            surface=card_surface,
        ))
    cols = 3 if len(cards) == 6 else len(cards)
    grid = _grid(f"{bid}--cards", cards, [1] * cols, column_gap=spec.get("column_gap", 18), row_gap=14)
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), grid], gap=12)
    grid["id"] = bid
    return grid


def _b_budget_bridge(bid, spec, tokens):
    steps = spec.get("steps")
    if not isinstance(steps, list) or len(steps) < 2:
        raise TemplateInputError(f"{bid}: budget_bridge.steps requires at least 2 waterfall steps")
    chart_data = {"steps": copy.deepcopy(steps)}
    if spec.get("unit"):
        chart_data["unit"] = spec["unit"]
    if spec.get("period"):
        chart_data["period"] = spec["period"]
    if spec.get("comparison"):
        chart_data["comparison"] = copy.deepcopy(spec["comparison"])
    if spec.get("comparisons"):
        chart_data["comparisons"] = copy.deepcopy(spec["comparisons"])
    if spec.get("brackets"):
        chart_data["brackets"] = copy.deepcopy(spec["brackets"])
    chart_el = {"type": "chart", "asset": "chart.waterfall", "data": chart_data}
    raw_opts = spec.get("chart_options") if isinstance(spec.get("chart_options"), dict) else (spec.get("options") if isinstance(spec.get("options"), dict) else {})
    chart_opts = copy.deepcopy(raw_opts)
    for opt_k in ("favorable_direction", "chart_style", "scenario", "decimals", "number_format", "show_values", "show_totals"):
        if opt_k in spec and opt_k not in chart_opts:
            chart_opts[opt_k] = copy.deepcopy(spec[opt_k])
    if chart_opts:
        chart_el["options"] = chart_opts
    mode = spec.get("layout_mode", "side")
    takeaways = spec.get("takeaways", [])
    note_nodes = []
    if spec.get("takeaways_heading"):
        note_nodes.append(_text_leaf(f"{bid}--notes-h", spec["takeaways_heading"], role="heading"))
    for idx, item in enumerate(takeaways):
        if isinstance(item, dict):
            runs = []
            if item.get("label"):
                runs.append({"text": f"{item['label']}　", "weight": 700, "color": "secondary"})
            runs.append({"text": item.get("text", "")})
            note_nodes.append(_text_leaf(f"{bid}--t{idx+1}", runs, role="body"))
        else:
            note_nodes.append(_text_leaf(f"{bid}--t{idx+1}", str(item), role="body"))
    heading_txt = spec.get("heading") or spec.get("title")
    default_ar = 1.85 if (mode == "side" and note_nodes) else 2.45
    slot_w = spec.get("_slot_width")
    slot_h = spec.get("_slot_height")
    if "aspect_ratio" not in spec and isinstance(slot_w, (int, float)) and isinstance(slot_h, (int, float)):
        eff_w = float(slot_w) * (1.7 / 2.7 if (mode == "side" and note_nodes) else 1.0)
        avail_h = max(160.0, float(slot_h) - (36.0 if heading_txt else 0.0))
        default_ar = max(default_ar, round(eff_w / avail_h, 3))
    chart_leaf = {"id": f"{bid}--chart", "type": "leaf",
                  "aspect_ratio": spec.get("aspect_ratio", default_ar),
                  "element": chart_el}
    if note_nodes:
        notes_col = _col(f"{bid}--notes", note_nodes, gap=10, padding=[16, 14, 14, 14],
                         surface={"fill": "accentSurface", "accent": {"kind": "rail", "color": "secondary", "thickness": 4, "gap": 12}})
        body = (_grid(f"{bid}--body", [chart_leaf, notes_col], spec.get("ratios", [1.7, 1]), column_gap=24, row_gap=12)
                if mode == "side" else _col(f"{bid}--body", [chart_leaf, notes_col], gap=16))
    else:
        body = chart_leaf
    if heading_txt:
        return _col(bid, [_text_leaf(f"{bid}--heading", heading_txt, role="heading"), body], gap=12)
    body["id"] = bid
    return body


def _narrow_slot_needs_below(spec, slot_w: float, cols: int, rows: int, note_chars: int) -> bool:
    """Return whether a narrow (<640px) evidence_table slot would crush side notes."""
    if slot_w < 620.0 and cols >= 4:
        return True
    ratios = spec.get("ratios", [1.6, 1])
    valid_r = isinstance(ratios, list) and len(ratios) == 2 and sum(ratios) > 0
    r_right = float(ratios[1]) / float(sum(ratios)) if valid_r else (1.0 / 2.6)
    panel_inner_w = max(40.0, (slot_w - 24.0) * r_right - 30.0)
    est_lines = note_chars / max(4.0, panel_inner_w / 15.0)
    return est_lines >= 2.2 or (panel_inner_w < 145.0 and rows <= 5 and note_chars >= 10)


def _notes_total_chars(notes) -> int:
    total = 0
    for n in notes:
        total += len(f"{n.get('label', '')} {n.get('text', '')}") if isinstance(n, dict) else len(str(n))
    return total


def _wide_single_short_note(spec, notes, rows: int, note_chars: int, slot_w=None) -> bool:
    is_wide = isinstance(slot_w, (int, float)) and float(slot_w) >= 960.0
    return is_wide and len(notes) == 1 and note_chars < 120 and rows >= 4 and not spec.get("notes_heading")


def _choose_evidence_table_notes_mode(spec, notes, slot_w) -> str:
    """Select side-by-side vs stacked-below placement for evidence_table notes."""
    if "layout_mode" in spec:
        return str(spec["layout_mode"])
    cols = len(spec.get("columns") or [])
    rows = len(spec.get("rows") or [])
    note_chars = _notes_total_chars(notes)
    if isinstance(slot_w, (int, float)) and float(slot_w) < 640.0:
        if _narrow_slot_needs_below(spec, float(slot_w), cols, rows, note_chars):
            return "below"
    return "below" if _wide_single_short_note(spec, notes, rows, note_chars, slot_w) else "side"


def _b_evidence_table(bid, spec, tokens):
    table_el = {
        "type": "component", "component": "table",
        "columns": copy.deepcopy(spec["columns"]),
        "rows": copy.deepcopy(spec["rows"]),
    }
    for opt in ("column_weights", "column_alignments", "column_constraints", "title", "title_variant", "banded",
                "compact", "font_size", "row_min_height", "table_style", "highlight_column"):
        if opt in spec:
            table_el[opt] = copy.deepcopy(spec[opt])
    if "style_variant" in spec and "table_style" not in table_el:
        table_el["table_style"] = spec["style_variant"]
    if "table_style" not in table_el:
        from presentation_layout_styles import active_layout_style
        _tbl_def = active_layout_style(tokens).get("table_skin_default")
        if _tbl_def:
            table_el["table_style"] = _tbl_def
    table_leaf = {"id": f"{bid}--table", "type": "leaf", "sizing": "intrinsic", "element": table_el}
    notes = spec.get("notes", [])
    if notes:
        note_nodes = []
        if spec.get("notes_heading"):
            note_nodes.append(_text_leaf(f"{bid}--notes-h", spec["notes_heading"], role="heading"))
        for idx, n in enumerate(notes):
            if isinstance(n, dict):
                runs = [{"text": f"{n['label']}　", "weight": 700, "color": "secondary"}, {"text": n.get("text", "")}]
                note_nodes.append(_text_leaf(f"{bid}--n{idx+1}", runs, role="body"))
            else:
                note_nodes.append(_text_leaf(f"{bid}--n{idx+1}", str(n), role="body"))
        if spec.get("card_style") or spec.get("style_variant") or (isinstance(tokens, dict) and tokens.get("_custom_skin")):
            from presentation_ui_styles import resolve_layout_card_surface
            panel_surface = resolve_layout_card_surface(
                spec.get("card_style") or spec.get("style_variant"),
                accent_color="primary",
                is_focal=False,
                default_fill="accentSurface",
                custom_skin=tokens.get("_custom_skin") if isinstance(tokens, dict) else None,
            )
        else:
            panel_surface = {"fill": "accentSurface", "accent": {"kind": "rail", "color": "primary", "thickness": 3, "gap": 10}}
        panel = _col(f"{bid}--panel", note_nodes, gap=10, padding=[16, 14, 14, 14], surface=panel_surface)
        slot_w = spec.get("_slot_width")
        mode = _choose_evidence_table_notes_mode(spec, notes, slot_w)
        body = (_grid(f"{bid}--body", [table_leaf, panel], spec.get("ratios", [1.6, 1]), column_gap=24, row_gap=12)
                if mode == "side" else _col(f"{bid}--body", [table_leaf, panel], gap=12))
    else:
        body = table_leaf
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), body], gap=12)
    body["id"] = bid
    return body


def _b_decision_matrix(bid, spec, tokens):
    columns = spec.get("columns")
    rows = spec.get("rows")
    if not isinstance(columns, list) or not columns or not isinstance(rows, list) or not rows:
        raise TemplateInputError(f"{bid}: decision_matrix requires nonempty columns and rows")
    palette = _accent_colors(tokens)
    weights = [1.2] + [1.0] * len(columns)
    header_cells = [_text_leaf(f"{bid}--corner", spec.get("row_header", "维度"), role="labelStrong", style={"color": "primary"})]
    header_cells += [_text_leaf(f"{bid}--col-{i}", col, role="labelStrong", style={"color": "primary"}) for i, col in enumerate(columns)]
    out_rows = [_grid(f"{bid}--header", header_cells, weights, column_gap=14, row_gap=8,
                      padding=[14, 10, 14, 10], surface={"fill": "accentSurface"})]
    for r_idx, row in enumerate(rows):
        cells = [_text_leaf(f"{bid}--r{r_idx}-lbl", row["label"], role="bodyStrong", style={"color": "primary"})]
        for c_idx, val in enumerate(row["cells"]):
            cells.append(_text_leaf(f"{bid}--r{r_idx}-c{c_idx}", val, role="body"))
        if spec.get("card_style") or spec.get("style_variant"):
            from presentation_ui_styles import resolve_layout_card_surface
            row_surface = resolve_layout_card_surface(
                spec.get("card_style") or spec.get("style_variant"),
                accent_color=palette[r_idx % len(palette)],
                is_focal=(r_idx == 0),
                default_fill="surface",
            )
        else:
            row_surface = {"fill": "surface", "accent": {"kind": "rule", "color": palette[r_idx % len(palette)], "thickness": 2, "gap": 8}}
        out_rows.append(_grid(
            f"{bid}--r{r_idx}", cells, weights, column_gap=14, row_gap=8,
            padding=[14, 10, 14, 10],
            surface=row_surface,
        ))
    children = ([_text_leaf(f"{bid}--heading", spec["heading"], role="heading")] if spec.get("heading") else []) + out_rows
    return _col(bid, children, gap=spec.get("gap", 8))


def _b_risk_mitigation_rows(bid, spec, tokens):
    rows = spec.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4:
        raise TemplateInputError(f"{bid}: risk_mitigation_rows.rows requires 1..4 items")
    headers = spec.get("headers", ["风险 / 证据", "影响 / 判断", "应对动作与验证"])
    mapped_rows = []
    for idx, row in enumerate(rows):
        mapped_rows.append({
            "id": row.get("id") or f"r{idx+1}",
            "evidence": row.get("risk", row.get("evidence", "")),
            "meaning": row.get("impact", row.get("meaning", "")),
            "action": row.get("action", row.get("mitigation", "")),
        })
    ev_leaf = {
        "id": f"{bid}--map", "type": "leaf", "sizing": "intrinsic",
        "element": {"type": "component", "component": "evidence-map", "columns": headers, "rows": mapped_rows},
    }
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), ev_leaf], gap=12)
    ev_leaf["id"] = bid
    return ev_leaf


def _b_stage_table_with_rules(bid, spec, tokens):
    table_el = {
        "type": "component", "component": "table",
        "columns": copy.deepcopy(spec["columns"]),
        "rows": copy.deepcopy(spec["rows"]),
    }
    for opt in ("column_weights", "column_alignments", "banded", "compact", "title_variant", "font_size", "table_style", "highlight_column"):
        if opt in spec:
            table_el[opt] = copy.deepcopy(spec[opt])
    left_children = []
    if spec.get("table_heading"):
        left_children.append(_text_leaf(f"{bid}--tbl-h", spec["table_heading"], role="heading"))
    left_children.append({"id": f"{bid}--tbl", "type": "leaf", "sizing": "intrinsic", "element": table_el})
    left = _col(f"{bid}--left", left_children, gap=10)
    right = _rules_list_col(f"{bid}--right", {
        "heading": spec.get("rules_heading", "执行口径与规则"),
        "items": spec["rules"],
        "shaded": True,
        "card_style": spec.get("card_style") or spec.get("style_variant"),
    }, tokens)
    return _grid(bid, [left, right], spec.get("ratios", [1.45, 1.0]), column_gap=spec.get("column_gap", 28), row_gap=10)


def _rules_list_col(bid, spec, tokens):
    items = spec.get("items")
    if not isinstance(items, list) or not items:
        raise TemplateInputError(f"{bid}: rules must be a nonempty array")
    children = []
    if spec.get("heading"):
        children.append(_text_leaf(f"{bid}--heading", spec["heading"], role="heading"))
    for idx, raw_item in enumerate(items, 1):
        if isinstance(raw_item, str):
            parts_str = [p.strip() for p in raw_item.split("|")]
            if len(parts_str) >= 3:
                item = {"tag": parts_str[0], "title": parts_str[1], "detail": parts_str[2]}
            elif len(parts_str) == 2:
                item = {"title": parts_str[0], "detail": parts_str[1]}
            else:
                item = {"title": parts_str[0]}
        elif isinstance(raw_item, list) and len(raw_item) >= 2:
            item = ({"tag": raw_item[0], "title": raw_item[1], "detail": raw_item[2]}
                    if len(raw_item) >= 3 else {"title": raw_item[0], "detail": raw_item[1]})
        else:
            item = raw_item
        num = item.get("number", f"{idx:02d}")
        num_leaf = _text_leaf(f"{bid}--n{idx}", num, role="body",
                              style={"color": item.get("color", "secondary"), "weight": 700})
        text_parts = []
        if item.get("tag"):
            runs = [{"text": f"{item['tag']}　", "weight": 700, "color": item.get("color", "secondary")},
                    {"text": item["title"], "weight": 700}]
            text_parts.append(_text_leaf(f"{bid}--t{idx}", runs, role="body"))
        else:
            text_parts.append(_text_leaf(f"{bid}--t{idx}", item["title"], role="bodyStrong"))
        if item.get("detail"):
            text_parts.append(_text_leaf(f"{bid}--d{idx}", item["detail"], role="body", style={"color": "muted"}))
        body_col = _col(f"{bid}--b{idx}", text_parts, gap=3)
        row = _grid(f"{bid}--row{idx}", [num_leaf, body_col], [0.75, 7.7], column_gap=12, row_gap=10)
        children.append(row)
    extra = {}
    if spec.get("card_style"):
        from presentation_ui_styles import resolve_layout_card_surface
        extra["surface"] = resolve_layout_card_surface(spec["card_style"], accent_color="primary", default_fill=spec.get("fill", "accentSurface"))
        extra["padding"] = spec.get("padding", [20, 18, 20, 20])
    elif spec.get("shaded"):
        extra["surface"] = {"fill": spec.get("fill", "accentSurface")}
        extra["padding"] = spec.get("padding", [20, 18, 20, 20])
    return _col(bid, children, gap=spec.get("gap", 15), **extra)


def _b_hub_spoke(bid, spec, tokens):
    hub = spec.get("hub")
    spokes = spec.get("spokes")
    if not isinstance(hub, dict) or not isinstance(spokes, list) or not 2 <= len(spokes) <= 6:
        raise TemplateInputError(f"{bid}: hub_spoke requires hub object and 2..6 spokes")
    variant = str(spec.get("variant") or "").strip().lower()
    if variant in {"radial", "orbital_burst", "asymmetric_spotlight"} and 3 <= len(spokes) <= 6:
        rf_spec = {
            **{k: v for k, v in spec.items() if k not in {"hub", "spokes", "hub_color", "variant"}},
            "variant": "orbital_burst" if variant == "radial" else variant,
            "center": {
                "title": hub.get("title", ""),
                "metric": hub.get("metric") or hub.get("detail") or "",
            },
            "branches": [
                {
                    "name": sp.get("title", ""),
                    "note": sp.get("detail") or sp.get("note") or "",
                    "share": sp.get("share") or sp.get("badge") or "",
                    "metric": sp.get("metric") or "",
                    "highlight": bool(sp.get("highlight")),
                    "tone": sp.get("tone"),
                }
                for sp in spokes
            ],
        }
        return _diagram_block("radial_focus_map")(bid, rf_spec, tokens)
    palette = _accent_colors(tokens)
    hub_bg = spec.get("hub_color") or palette[0]
    hub_fg = label_ink(_resolve_hex(hub_bg, tokens))
    hub_parts = [_text_leaf(f"{bid}--hub-t", hub["title"], role="heading", style={"color": hub_fg, "align": "center"})]
    if hub.get("detail"):
        hub_parts.append(_text_leaf(f"{bid}--hub-d", hub["detail"], role="body", style={"color": hub_fg, "align": "center"}))
    hub_box = _col(f"{bid}--hub", hub_parts, gap=6, padding=[24, 16, 24, 16], surface={"fill": hub_bg})
    stem = _col(f"{bid}--stem-wrap", [
        {"id": f"{bid}--stem", "type": "leaf", "width": 4, "height": 20,
         "element": {"type": "shape", "shape": "rect", "fill": hub_bg, "stroke": "none"}}
    ], align="center", gap=0)
    spoke_cards = []
    for idx, sp in enumerate(spokes, 1):
        accent = palette[idx % len(palette)]
        t_leaf = _text_leaf(f"{bid}--sp{idx}-t", sp["title"], role="bodyStrong", style={"color": "primary"})
        if sp.get("icon"):
            ic = _icon_leaf(f"{bid}--sp{idx}-ic", sp["icon"], tokens, size=18.0, color=accent, badge_fill="accentSurface", badge_rx=6.0, badge_pad=4.0)
            hdr = {"id": f"{bid}--sp{idx}-hdr", "type": "row", "gap": 8, "align": "center", "children": [ic, {**t_leaf, "grow": 1, "basis": 0}]}
        else:
            hdr = t_leaf
        parts = [hdr]
        if sp.get("detail"):
            parts.append(_text_leaf(f"{bid}--sp{idx}-d", sp["detail"], role="body", style={"color": "muted"}))
        if spec.get("card_style") or spec.get("style_variant"):
            from presentation_ui_styles import resolve_layout_card_surface
            sp_surface = resolve_layout_card_surface(
                spec.get("card_style") or spec.get("style_variant"),
                accent_color=accent,
                is_focal=(idx == 1),
                default_fill="surface",
            )
        else:
            sp_surface = {"fill": "surface", "accent": {"kind": "rule", "color": accent, "thickness": 3, "gap": 8}}
        spoke_cards.append(_col(
            f"{bid}--sp{idx}", parts, gap=6, padding=[14, 14, 14, 14],
            surface=sp_surface,
        ))
    cols = len(spoke_cards) if len(spoke_cards) <= 3 else (2 if len(spoke_cards) == 4 else 3)
    spoke_panel = _grid(f"{bid}--spokes", spoke_cards, [1] * cols, column_gap=18, row_gap=14,
                        padding=[16, 16, 16, 16], surface={"fill": "accentSurface"})
    children = ([_text_leaf(f"{bid}--heading", spec["heading"], role="heading")] if spec.get("heading") else []) + [hub_box, stem, spoke_panel]
    return _col(bid, children, gap=0)


def _b_input_platform_output(bid, spec, tokens):
    # v1.6.0 Executive Rich Pipeline upgrade: auto-route to native canvas_svg 3-column numbered
    # executive pipeline when structured dicts, arrow_labels, timeline, or footer_box are passed.
    _inp = spec.get("inputs") if isinstance(spec.get("inputs"), dict) else {}
    _plat = spec.get("platform") if isinstance(spec.get("platform"), dict) else {}
    _out = spec.get("outputs") if isinstance(spec.get("outputs"), dict) else {}
    _raw_var = str(spec.get("variant") or "").strip().lower()
    _rich_ipo = (
        _raw_var in {"executive", "rich", "numbered"}
        or bool(spec.get("arrow_labels"))
        or bool(_inp.get("timeline"))
        or isinstance(_out.get("footer_box"), dict)
        or any(isinstance(x, dict) for x in (_inp.get("items") or []))
        or any(isinstance(x, dict) for x in (_plat.get("modules") or _plat.get("rules") or []))
        or any(isinstance(x, dict) for x in (_out.get("items") or []))
    )
    if _rich_ipo:
        from presentation_ui_executive_diagrams import render_rich_ipo_pipeline
        dcolors = _diagram_colors_for(tokens)
        gen_spec = dict(spec)
        if "canvas_width" not in gen_spec and isinstance(spec.get("_slot_width"), (int, float)):
            gen_spec["canvas_width"] = max(860, min(1180, int(round(spec["_slot_width"]))))
        pub_max_h = spec.get("max_height")
        if isinstance(pub_max_h, (int, float)) and float(pub_max_h) > 0:
            gen_spec["_slot_height"] = max(290.0, float(pub_max_h) - (36.0 if spec.get("heading") else 0.0))
        markup, width, height = render_rich_ipo_pipeline(gen_spec, dcolors, where=f"{bid} (input_platform_output)")
        _waist_cr = (tokens.get("shape") or {}).get("cardRadius") if isinstance(tokens, dict) else None
        if isinstance(_waist_cr, (int, float)) and not isinstance(_waist_cr, bool):
            from presentation_zero_path import normalize_svg_card_radius
            markup = normalize_svg_card_radius(markup, float(_waist_cr))
        ratio = round(width / height, 4)
        leaf = {
            "id": f"{bid}--art", "type": "leaf", "aspect_ratio": ratio,
            "element": {"type": "canvas_svg", "svg": markup, "fallback": "reject", "min_text_pt": 9.0,
                        "strict_shape_bounds": True, "alt": spec.get("alt") or spec.get("heading") or "input_platform_output"},
        }
        if spec.get("heading"):
            return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), leaf], gap=10)
        leaf["id"] = bid
        return leaf

    palette = _accent_colors(tokens)
    max_h = float(spec.get("max_height") or spec.get("_slot_height") or 0.0)
    compact = bool(spec.get("compact")) or (0.0 < max_h <= 245.0)
    head_pad = [10, 7, 10, 7] if compact else [12, 10, 12, 10]
    item_pad = [10, 5, 10, 5] if compact else [12, 8, 12, 8]
    col_pad = [10, 9, 10, 9] if compact else [12, 12, 12, 12]
    col_gap = 6 if compact else 10
    mod_pad = [8, 7, 8, 7] if compact else [10, 10, 10, 10]
    mod_gap = 7 if compact else 10
    center_pad = [12, 11, 12, 11] if compact else [16, 16, 16, 16]
    center_gap = 8 if compact else 12

    def _side_col(cid, data, accent):
        fg = label_ink(_resolve_hex(accent, tokens))
        parts = [
            _col(f"{cid}-head", [_text_leaf(f"{cid}-ht", data["title"], role="bodyStrong", style={"color": fg, "align": "center"})],
                 padding=head_pad, surface={"fill": accent}),
        ]
        for idx, item in enumerate(data.get("items", []), 1):
            if spec.get("card_style") or spec.get("style_variant"):
                from presentation_ui_styles import resolve_layout_card_surface
                item_surface = resolve_layout_card_surface(
                    spec.get("card_style") or spec.get("style_variant"),
                    accent_color=accent,
                    default_fill="surface",
                )
            else:
                item_surface = {"fill": "surface", "stroke": "border", "stroke_width": 1}
            parts.append(_col(
                f"{cid}-i{idx}", [_text_leaf(f"{cid}-i{idx}-t", item, role="label")],
                padding=item_pad, surface=item_surface,
            ))
        return _col(cid, parts, gap=col_gap, padding=col_pad, grow=1, basis=0, surface={"fill": "accentSurface"})

    left = _side_col(f"{bid}--in", spec["inputs"], palette[2] if len(palette) > 2 else "tertiary")
    plat = spec["platform"]
    p_accent = palette[0]
    p_fg = label_ink(_resolve_hex(p_accent, tokens))
    p_parts = [_text_leaf(f"{bid}--plat-t", plat["title"], role="heading", style={"color": p_fg, "align": "center"})]
    if plat.get("subtitle"):
        p_parts.append(_text_leaf(f"{bid}--plat-sub", plat["subtitle"], role="caption", style={"color": p_fg, "align": "center"}))
    mod_nodes = [
        _col(f"{bid}--pm{i}", [_text_leaf(f"{bid}--pm{i}-t", m, role="labelStrong", style={"color": "primary", "align": "center"})],
             padding=mod_pad, surface={"fill": "surface"})
        for i, m in enumerate(plat.get("modules", []), 1)
    ]
    if mod_nodes:
        # Balanced grid: when module count is odd >= 3 (e.g. 3 or 5), place even pairs in a 2-col
        # grid and span the final module cleanly across full width so no dark quadrant hole remains.
        if len(mod_nodes) >= 3 and len(mod_nodes) % 2 == 1:
            p_parts.append(_grid(f"{bid}--pmods", mod_nodes[:-1], [1, 1], column_gap=mod_gap, row_gap=mod_gap))
            p_parts.append(mod_nodes[-1])
        else:
            p_parts.append(_grid(f"{bid}--pmods", mod_nodes, [1] * min(len(mod_nodes), 2), column_gap=mod_gap, row_gap=mod_gap))
    center = _col(f"{bid}--plat", p_parts, gap=center_gap, padding=center_pad, grow=1.5, basis=0, surface={"fill": p_accent})
    right = _side_col(f"{bid}--out", spec["outputs"], palette[1] if len(palette) > 1 else "secondary")
    flow = {"id": f"{bid}--flow", "type": "row", "gap": 24, "align": "stretch", "connect": "sequence", "children": [left, center, right]}
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), flow], gap=10 if compact else 14)
    flow["id"] = bid
    return flow


def _b_annotated_figure(bid, spec, tokens):
    fig = copy.deepcopy(spec["figure"])
    fig_leaf = {"id": f"{bid}--fig", "type": "leaf", "element": fig}
    if "aspect_ratio" in spec:
        fig_leaf["aspect_ratio"] = spec["aspect_ratio"]
    elif fig.get("type") in {"chart", "image"}:
        fig_leaf["aspect_ratio"] = 1.8
    ann_nodes = []
    if spec.get("annotations_heading"):
        ann_nodes.append(_text_leaf(f"{bid}--ann-h", spec["annotations_heading"], role="heading"))
    for idx, item in enumerate(spec.get("annotations", []), 1):
        if isinstance(item, dict):
            runs = []
            if item.get("label"):
                runs.append({"text": f"{item['label']}　", "weight": 700, "color": "secondary"})
            runs.append({"text": item.get("text", "")})
            ann_nodes.append(_text_leaf(f"{bid}--a{idx}", runs, role="body"))
        else:
            ann_nodes.append(_text_leaf(f"{bid}--a{idx}", str(item), role="body"))
    ann_panel = _col(
        f"{bid}--ann", ann_nodes or [_text_leaf(f"{bid}--ann-empty", "", role="body")], gap=10,
        padding=[18, 16, 16, 16],
        surface={"fill": "accentSurface", "accent": {"kind": "rail", "color": "secondary", "thickness": 4, "gap": 12}},
    )
    body = _grid(f"{bid}--body", [fig_leaf, ann_panel], spec.get("ratios", [1.5, 1.0]), column_gap=spec.get("column_gap", 26), row_gap=12)
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), body], gap=12)
    body["id"] = bid
    return body


# ============================================================================
# Argument diagram blocks (parameterized canvas_svg main visuals)
# ============================================================================

def _diagram_colors_for(tokens):
    from presentation_ui_diagrams import diagram_colors
    risk = ink = muted = rule = surface = line = font = accent_light = None
    if isinstance(tokens, dict):
        from presentation_palette import palette_color
        risk = palette_color(tokens, "danger")
        ink = palette_color(tokens, "text")
        muted = palette_color(tokens, "muted")
        rule = palette_color(tokens, "neutral")
        surface = palette_color(tokens, "accentSurface")
        line = palette_color(tokens, "border")
        accent_light = palette_color(tokens, "accent")
        font = (tokens.get("font") or {}).get("families", {}).get("body")
    card_radius = (tokens.get("shape") or {}).get("cardRadius") if isinstance(tokens, dict) else None
    dcolors = diagram_colors(
        dark=_resolve_hex("primary", tokens),
        accent=_resolve_hex("secondary", tokens),
        risk=risk,
        ink=ink,
        muted=muted,
        rule=rule,
        surface=surface,
        line=line,
        font=font,
        card_radius=card_radius,
    )
    if accent_light:
        dcolors["accent_light"] = accent_light
    if isinstance(tokens, dict) and isinstance(tokens.get("_custom_skin"), dict):
        geom = tokens["_custom_skin"].get("geometry")
        if isinstance(geom, dict):
            dcolors["_skin_geometry"] = copy.deepcopy(geom)
    from presentation_layout_styles import active_layout_style
    _ls_prof = active_layout_style(tokens)
    dcolors["layout_style"] = _ls_prof["id"]
    dcolors["layout_style_cfg"] = _ls_prof
    return dcolors


def _draws_own_surface(kind, gen, spec, skin):
    """Mirror only the branches that render their own cards or table borders."""
    if kind == "business_capability_map":
        from presentation_ui_vsc_blocks import business_capability_map_svg
        return gen is business_capability_map_svg and str(spec.get("layout", "columns")).strip().lower() == "columns"
    if kind == "dimension_compare":
        from presentation_ui_relations import DIMENSION_TABLE_STYLES, dimension_compare_svg
        return gen is dimension_compare_svg and skin in DIMENSION_TABLE_STYLES
    return False


def _prism_morphological_variant(kind, spec, tokens):
    """[DORMANT] Prism Glacier morphological dispatch disabled per user request (do not expose to AI)."""
    return None
    # Preserved dispatch table for future re-enablement:
    # raw_var = str(spec.get("variant") or "").strip().lower()
    # explicit_map = {
    #     ("house_pillars", "prism_glacial_peak"): "prism_glacial_peak",
    #     ("step_sequence", "prism_refracted_beam"): "prism_refracted_beam",
    #     ("chevron_flow", "prism_refracted_beam"): "prism_refracted_beam",
    #     ("fork_paths", "prism_optical_dispersion"): "prism_optical_dispersion",
    #     ("onion_layers", "prism_hex_crystal"): "prism_hex_crystal",
    #     ("value_matrix", "prism_diamond_matrix"): "prism_diamond_matrix",
    # }
    # ... (presentation_ui_prism.py preserved intact for future opt-in)


def _diagram_block(kind):
    def compile_block(bid, spec, tokens):
        from presentation_ui_diagrams import GENERATORS
        from presentation_ui_topologies import TOPOLOGY_GENERATORS
        from presentation_ui_topologies_ext import EXT_TOPOLOGY_GENERATORS
        from presentation_ui_vsc_blocks import VSC_TOPOLOGY_GENERATORS
        from presentation_ui_v037_blocks import V037_ARCHETYPE_GENERATORS
        from presentation_ui_v037_batch import V037_BATCH_GENERATORS
        from presentation_ui_gaze import GAZE_TOPOLOGY_GENERATORS
        from presentation_ui_playbook import PLAYBOOK_GENERATORS
        from presentation_ui_executive_diagrams import EXECUTIVE_DIAGRAM_GENERATORS
        prism_var = _prism_morphological_variant(kind, spec, tokens)
        if prism_var:
            from presentation_ui_prism import (
                prism_diamond_matrix_svg,
                prism_fork_paths_svg,
                prism_glacial_house_svg,
                prism_onion_layers_svg,
                prism_refracted_stages_svg,
            )
            gen = {
                "prism_glacial_peak": prism_glacial_house_svg,
                "prism_refracted_beam": prism_refracted_stages_svg,
                "prism_optical_dispersion": prism_fork_paths_svg,
                "prism_hex_crystal": prism_onion_layers_svg,
                "prism_diamond_matrix": prism_diamond_matrix_svg,
            }[prism_var]
        else:
            gen = (GENERATORS.get(kind) or TOPOLOGY_GENERATORS.get(kind)
                   or EXT_TOPOLOGY_GENERATORS.get(kind) or VSC_TOPOLOGY_GENERATORS.get(kind)
                   or V037_ARCHETYPE_GENERATORS.get(kind) or GAZE_TOPOLOGY_GENERATORS.get(kind)
                   or PLAYBOOK_GENERATORS.get(kind) or EXECUTIVE_DIAGRAM_GENERATORS.get(kind))
        if gen is None:
            raise TemplateInputError(f"{bid}: unknown diagram generator {kind!r}")
        gen_spec = dict(spec)
        if "canvas_width" not in gen_spec and isinstance(spec.get("_slot_width"), (int, float)):
            gen_spec["canvas_width"] = max(320, min(1180, int(round(spec["_slot_width"]))))
        pub_max_h = spec.get("max_height")
        if isinstance(pub_max_h, (int, float)) and float(pub_max_h) > 0:
            eff_h = max(120.0, float(pub_max_h) - (36.0 if spec.get("heading") else 0.0))
            gen_spec["_slot_height"] = eff_h
            gen_spec["_max_height"] = eff_h
        elif isinstance(spec.get("_slot_height"), (int, float)):
            gen_spec["_max_height"] = max(140.0, float(spec["_slot_height"]) - (36.0 if spec.get("heading") else 0.0))
        gen_spec["_prefix"] = bid.replace(".", "-").replace(":", "-")
        if isinstance(tokens, dict):
            lang_lo = tokens.get("language_layout") if isinstance(tokens.get("language_layout"), dict) else {}
            lang_val = tokens.get("language") or lang_lo.get("language") or ""
            if lang_val:
                gen_spec["_language"] = str(lang_val)
        dcolors = _diagram_colors_for(tokens)
        # Keep automatic focal enlargement internal. The original canvas
        # constraint is no longer distinguishable after slot injection.
        options = {}
        if (kind == "raci_matrix" and spec.get("focus_role") == "focal"
                and not {"canvas_width", "canvas_height", "_joint_height"}.intersection(spec)
                and all(type(spec.get(k)) in (int, float) and spec[k] > 0
                        for k in ("_slot_width", "_slot_height"))
                and automatic_dimensions(set(spec) - {"_slot_width", "_slot_height"})):
            options["fit_focal"] = True
        markup, width, height = gen(gen_spec, dcolors, where=f"{bid} ({kind})", **options)
        from presentation_ui_styles import SKIN_FAMILY_BY_BLOCK, SKIN_PARAM_BY_FAMILY, apply_svg_surface_skin
        skin_fam = SKIN_FAMILY_BY_BLOCK.get(kind)
        # These generators draw the requested card/step style themselves, including
        # header ink and offsets. A second geometric pass would decorate the same
        # cards twice and could mistake a summary band for another card.
        if skin_fam and gen is not V037_BATCH_GENERATORS.get(kind):
            skin_param = SKIN_PARAM_BY_FAMILY.get(skin_fam, "card_style")
            skin_val = str(spec.get(skin_param) or spec.get("style_variant") or "").strip().lower()
            if skin_val and skin_val != "default" and not _draws_own_surface(kind, gen, spec, skin_val):
                markup = apply_svg_surface_skin(
                    markup,
                    family=skin_fam,
                    skin_name=skin_val,
                    accent_hex=dcolors["accent"],
                    dark_hex=dcolors["dark"],
                    border_hex=dcolors["rule"],
                    soft_fill=dcolors["surface"],
                )
        # Single narrow-waist token geometry governance: normalize card/container <rect rx/ry>
        # across ALL 59 built-in diagram blocks to honor active tokens.shape.cardRadius.
        _waist_cr = (tokens.get("shape") or {}).get("cardRadius") if isinstance(tokens, dict) else None
        if isinstance(_waist_cr, (int, float)) and not isinstance(_waist_cr, bool):
            from presentation_zero_path import normalize_svg_card_radius
            markup = normalize_svg_card_radius(markup, float(_waist_cr))
        ratio = round(width / height, 4)
        leaf = {
            "id": f"{bid}--art", "type": "leaf", "aspect_ratio": ratio,
            "element": {"type": "canvas_svg", "svg": markup, "fallback": "reject", "min_text_pt": 9.0,
                        "strict_shape_bounds": True, "alt": spec.get("alt") or spec.get("heading") or kind},
        }
        slot_w = spec.get("_slot_width")
        slot_h = spec.get("_slot_height")
        if ("width" not in spec and "height" not in spec and "_joint_height" not in spec
                and isinstance(slot_w, (int, float)) and isinstance(slot_h, (int, float))):
            avail_h = max(140.0, float(slot_h) - (36.0 if spec.get("heading") else 0.0))
            if (float(slot_w) / ratio) > avail_h + 2.0:
                fit_w = round(min(float(slot_w), avail_h * ratio), 1)
                if fit_w >= 240.0 and (fit_w / max(float(width), 1.0)) >= 0.88:
                    leaf["width"] = fit_w
                    leaf["align_self"] = "center"
        if spec.get("heading"):
            return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), leaf], gap=12)
        leaf["id"] = bid
        return leaf
    compile_block.__name__ = f"_b_{kind}"
    return compile_block


def _has_fact_ref(val):
    if isinstance(val, dict):
        if set(val) <= {"ref", "format"} and "ref" in val:
            return True
        return any(_has_fact_ref(v) for v in val.values())
    if isinstance(val, list):
        return any(_has_fact_ref(v) for v in val)
    return False


def automatic_dimensions(block):
    """Explicit constraints survive even when their values match a default."""
    fixed = {"aspect_ratio", "width", "height", "min_width", "max_width", "min_height", "max_height", "basis",
             "shrink", "grow", "margin", "_slot_height", "_slot_width"}
    return not fixed.intersection(block)


def automatic_chart_blocks(page):
    """IDs of auto-sized FT blocks with only stack ancestors in a resolved author page.

    Positions and metadata on a lowered layout cannot prove which dimensions
    the author locked. In particular, explicit ratios can equal a default.
    """
    if not isinstance(page, dict) or "layout" in page or not isinstance(page.get("blocks"), list):
        return set()
    pending, seen, automatic = list(page["blocks"]), set(), set()
    while pending:
        block = pending.pop()
        if (not isinstance(block, dict) or block.get("type") not in (None, "ui_block", "stack")
                or block.get("block") == "split" or not automatic_dimensions(block)):
            continue
        bid = block.get("id")
        if not isinstance(bid, str) or bid in seen:
            return set()
        seen.add(bid)
        if block.get("block") == "stack" or block.get("type") == "stack":
            if isinstance(block.get("items"), list):
                pending.extend(block["items"])
        elif block.get("block") in ("ft_chart", "ui.ft_chart"):
            automatic.add(bid)
    return automatic


def _b_ft_chart(bid, spec, tokens):
    """Bridge all 68 FT Visual Vocabulary charts + think-cell legends/labels/formulas/annotations straight into page.blocks."""
    from presentation_chart_assets import describe_chart_asset, instantiate_chart_asset
    asset = spec.get("asset")
    data = spec.get("data")
    options = copy.deepcopy(spec.get("options") or {})
    if not isinstance(asset, str) or not isinstance(data, dict):
        raise TemplateInputError(f"{bid} (ft_chart): requires string 'asset' (e.g. 'chart.marimekko') and object 'data'")
    if _has_fact_ref(data) or (isinstance(options, dict) and _has_fact_ref(options.get("note"))):
        rec = describe_chart_asset(asset)
        if not rec.get("executable"):
            raise TemplateInputError(f"{bid} (ft_chart): chart asset {asset!r} is not executable")
        element = {"type": "chart", "asset": rec["id"], "data": copy.deepcopy(data)}
        if options:
            element["options"] = options
    else:
        element = instantiate_chart_asset(asset, copy.deepcopy(data), options)
    slot_w = spec.get("_slot_width")
    slot_h = spec.get("_slot_height")
    default_ratio = 2.55 if (not isinstance(slot_w, (int, float)) or slot_w >= 860) else 1.75
    eff_ratio = float(spec.get("aspect_ratio", default_ratio))
    if (("aspect_ratio" not in spec or eff_ratio < 2.5) and "height" not in spec
            and isinstance(slot_w, (int, float)) and isinstance(slot_h, (int, float))):
        avail_h = max(FT_CHART_FLOOR_PX, float(slot_h) - (34.0 if spec.get("heading") else 0.0))
        fit_ratio = float(slot_w) / avail_h
        if fit_ratio > eff_ratio:
            eff_ratio = round(fit_ratio, 3)
    if ("aspect_ratio" not in spec and "height" not in spec and isinstance(slot_w, (int, float))
            and isinstance(tokens, dict) and "font" in tokens):
        # The slot estimate may differ from final grid width. A failed
        # estimate cannot suppress a sibling page or substitute for measuring
        # the real chart. Rendering validates and rejects any unfit note.
        try:
            plan = note_floor(element, round(float(slot_w), 6), tokens)
        except TemplateInputError:
            plan = None
        if plan:
            eff_ratio = min(eff_ratio, float(slot_w) / plan["minimum_px"])
    leaf = {
        "id": f"{bid}--chart",
        "type": "leaf",
        "aspect_ratio": eff_ratio,
        "element": element,
    }
    if isinstance(spec.get("height"), (int, float)):
        leaf.pop("aspect_ratio", None)
        leaf["height"] = float(spec["height"])
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), leaf], gap=10)
    leaf["id"] = bid
    return leaf


def _b_custom_svg(bid, spec, tokens):
    """First-class hand-drawn SVG block (native shapes + gradients, or dual-stream svgBlip artwork)."""
    has_inline = isinstance(spec.get("svg"), str) and bool(spec["svg"].strip())
    has_path = isinstance(spec.get("svg_path"), str) and bool(spec["svg_path"].strip())
    if has_inline == has_path:
        raise TemplateInputError(f"{bid} (custom_svg): provide exactly one of 'svg' (inline SVG) or 'svg_path'")
    role = str(spec.get("role") or "diagram").strip().lower()
    default_fb = "allow" if role in {"illustration", "editorial_backdrop", "spot_accent"} or spec.get("render_mode") == "vector_picture" else "reject"
    svg_el = {
        "type": "canvas_svg",
        "role": role,
        "fallback": str(spec.get("fallback", default_fb)),
        "min_text_pt": float(spec.get("min_text_pt", 9.0)),
        "strict_shape_bounds": bool(spec.get("strict_shape_bounds", False)),
        "alt": spec.get("alt") or spec.get("heading") or "custom_svg",
    }
    for opt_k in ("fit", "align", "render_mode", "clip_rx", "opacity", "preserve_layer_groups", "ungroup_root"):
        if opt_k in spec and spec[opt_k] is not None:
            svg_el[opt_k] = spec[opt_k]
    if has_inline:
        svg_el["svg"] = spec["svg"]
    else:
        svg_el["svg_path"] = spec["svg_path"]

    leaf = {"id": f"{bid}--art", "type": "leaf", "element": svg_el}
    if isinstance(spec.get("height"), (int, float)):
        leaf["height"] = float(spec["height"])
    elif isinstance(spec.get("aspect_ratio"), (int, float)):
        leaf["aspect_ratio"] = float(spec["aspect_ratio"])
    elif has_inline:
        from presentation_canvas_svg import inspect_canvas_svg
        info = inspect_canvas_svg(svg_el)
        leaf["aspect_ratio"] = round(float(info["aspect_ratio"]), 4)
    else:
        leaf["aspect_ratio"] = 2.4

    slot_w = spec.get("_slot_width")
    slot_h = spec.get("_slot_height")
    if ("width" not in spec and "height" not in spec and "aspect_ratio" in leaf
            and isinstance(slot_w, (int, float)) and isinstance(slot_h, (int, float))):
        avail_h = max(140.0, float(slot_h) - (34.0 if spec.get("heading") else 0.0) - (26.0 if spec.get("caption") else 0.0))
        ar = float(leaf["aspect_ratio"])
        if (float(slot_w) / ar) > avail_h + 2.0:
            fit_w = round(min(float(slot_w), avail_h * ar), 1)
            if fit_w >= 240.0:
                leaf["width"] = fit_w
                leaf["align_self"] = "center"

    children = []
    if spec.get("heading"):
        children.append(_text_leaf(f"{bid}--heading", spec["heading"], role="heading"))
    children.append(leaf)
    if spec.get("caption"):
        children.append(_text_leaf(f"{bid}--caption", spec["caption"], role="caption", style={"color": "muted"}))
    if len(children) == 1:
        leaf["id"] = bid
        return leaf
    return _col(bid, children, gap=10)


def _b_image_card(bid, spec, tokens):
    """First-class framed raster image / product UI / press photo / logo card block."""
    raw_path = spec.get("path") or spec.get("image_path") or spec.get("src")
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise TemplateInputError(f"{bid} (image_card): requires non-empty string 'path' (e.g. 'inputs/assets/photo.jpg')")
    path_str = raw_path.strip()
    fit_val = str(spec.get("fit") or "contain").strip().lower()
    if fit_val not in {"contain", "cover"}:
        raise TemplateInputError(f"{bid} (image_card): fit must be 'contain' or 'cover', got {fit_val!r}")
    caption = str(spec.get("caption") or "").strip()
    heading = str(spec.get("heading") or "").strip()
    alt_val = str(spec.get("alt") or caption or heading or Path(path_str).stem).strip()
    bordered = bool(spec.get("bordered", True))

    img_leaf = {
        "id": f"{bid}--img",
        "type": "leaf",
        "element": {"type": "image", "path": path_str, "fit": fit_val, "alt": alt_val},
    }
    if isinstance(spec.get("_align_target_height"), (int, float)) and float(spec["_align_target_height"]) > 60.0:
        slot_w = float(spec.get("_slot_width") or 260.0)
        est_cap_lines = max(1, int((len(caption) * 11.5) / max(120.0, slot_w - 16.0)) + 1) if caption else 0
        overhead = (28.0 if heading else 0.0) + ((est_cap_lines * 17.0 + 8.0) if caption else 0.0) + (16.0 if bordered else 0.0)
        img_leaf["height"] = round(max(52.0, float(spec["_align_target_height"]) - overhead), 1)
    elif isinstance(spec.get("height"), (int, float)) and float(spec["height"]) > 0:
        img_leaf["height"] = float(spec["height"])
    elif isinstance(spec.get("aspect_ratio"), (int, float)) and float(spec["aspect_ratio"]) > 0:
        img_leaf["aspect_ratio"] = float(spec["aspect_ratio"])
    else:
        slot_w = spec.get("_slot_width")
        slot_h = spec.get("_slot_height")
        if isinstance(slot_w, (int, float)) and isinstance(slot_h, (int, float)) and float(slot_h) > 60.0:
            est_cap_lines = max(1, int((len(caption) * 11.5) / max(120.0, float(slot_w) - 16.0)) + 1) if caption else 0
            overhead = (28.0 if heading else 0.0) + ((est_cap_lines * 17.0 + 8.0) if caption else 0.0) + (14.0 if bordered else 0.0)
            img_leaf["height"] = round(max(64.0, float(slot_h) - overhead), 1)
        else:
            img_leaf["aspect_ratio"] = 1.65

    children = []
    if heading:
        children.append(_text_leaf(f"{bid}--heading", heading, role="heading"))
    children.append(img_leaf)
    if caption:
        children.append(_text_leaf(f"{bid}--caption", caption, role="caption", style={"color": "muted"}))

    if not bordered and len(children) == 1:
        img_leaf["id"] = bid
        return img_leaf

    pad = spec.get("padding")
    if pad is None:
        pad = [6, 6, 6, 6] if bordered else [0, 0, 0, 0]
    extra_col = {"surface": {"fill": "surface", "stroke": "border", "stroke_width": 1}} if bordered else {}
    return _col(bid, children, gap=5, padding=pad, **extra_col)


def _b_image_gallery(bid, spec, tokens):
    """First-class 2..6 real-image strip or grid (press photos, AIGC stills, UI screenshots, logos)."""
    raw_items = spec.get("items") if isinstance(spec.get("items"), list) else spec.get("images")
    if not isinstance(raw_items, list) or not 2 <= len(raw_items) <= 6:
        raise TemplateInputError(f"{bid} (image_gallery): requires 'items' (or 'images') list with 2..6 image entries")
    n = len(raw_items)
    cols_raw = spec.get("columns")
    if cols_raw is not None:
        cols = int(cols_raw)
        if not 1 <= cols <= 6:
            raise TemplateInputError(f"{bid} (image_gallery): columns must be 1..6")
    else:
        cols = n if n <= 6 else 3
    default_h = float(spec["height"]) if isinstance(spec.get("height"), (int, float)) and float(spec["height"]) > 0 else (110.0 if cols >= 3 else 150.0)
    default_fit = str(spec.get("fit") or "cover").strip().lower()
    if default_fit not in {"contain", "cover"}:
        raise TemplateInputError(f"{bid} (image_gallery): fit must be 'contain' or 'cover', got {default_fit!r}")
    bordered = bool(spec.get("bordered", True))
    gap = float(spec.get("gap", 12.0))

    tiles = []
    for idx, entry in enumerate(raw_items):
        if isinstance(entry, str):
            item_spec = {"path": entry}
        elif isinstance(entry, dict):
            item_spec = dict(entry)
        else:
            raise TemplateInputError(f"{bid} (image_gallery): items[{idx}] must be an object or image path string")
        item_spec.setdefault("height", default_h)
        item_spec.setdefault("fit", default_fit)
        item_spec.setdefault("bordered", bordered)
        tiles.append(_b_image_card(f"{bid}--img{idx}", item_spec, tokens))

    rows = []
    for r_idx in range(0, len(tiles), cols):
        chunk = tiles[r_idx : r_idx + cols]
        rows.append(_grid(f"{bid}--row{r_idx // cols}", chunk, [1] * len(chunk), column_gap=gap, row_gap=gap))

    children = []
    if spec.get("heading"):
        children.append(_text_leaf(f"{bid}--heading", spec["heading"], role="heading"))
    children.extend(rows)
    if len(children) == 1:
        rows[0]["id"] = bid
        return rows[0]
    return _col(bid, children, gap=gap)


def _b_template_design(bid, spec, tokens):
    """Bridge any of the 19 immutable prototypes + 6 v0.37 executive body page templates into page.blocks."""
    from presentation_executive_templates import EXECUTIVE_PAGE_TEMPLATES, compile_executive_template_block
    from presentation_template_designs import instantiate_template_design_block
    from presentation_icons import resolve_icon_key
    design_id = spec.get("design")
    content = copy.deepcopy(spec.get("content"))
    if not isinstance(design_id, str) or not isinstance(content, dict):
        raise TemplateInputError(f"{bid} (template_design): requires string 'design' and object 'content'")
    # Intuitive alias normalization for design.cover/split:
    # In design.cover/split, the 36pt visual hero slot is `subtitle` and the 18pt top eyebrow is `title`.
    # Allow authors to supply explicit `hero_title` / `eyebrow` aliases so cover hierarchy is never inverted.
    if design_id == "design.cover/split":
        if "hero_title" in content or "eyebrow" in content:
            hero = content.pop("hero_title", None)
            eyebrow = content.pop("eyebrow", None)
            if hero is not None and not content.get("subtitle"):
                content["subtitle"] = hero
            elif hero is not None:
                if not content.get("topic") and content.get("subtitle"):
                    content["topic"] = content["subtitle"]
                content["subtitle"] = hero
            if eyebrow is not None:
                content["title"] = eyebrow
    if design_id in EXECUTIVE_PAGE_TEMPLATES:
        subtree = compile_executive_template_block(bid, design_id, content, tokens)
        if spec.get("heading"):
            subtree["id"] = f"{bid}--body"
            return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), subtree], gap=12)
        return subtree
    # Auto-translate semantic `icon` -> `icon_key` and enable show_icons when caller supplied icons!
    has_any_icon = False
    for list_key in ("items", "nodes", "steps", "cards", "pillars", "stages", "left_items", "right_items"):
        arr = content.get(list_key)
        if isinstance(arr, list):
            for entry in arr:
                if isinstance(entry, dict):
                    if entry.get("icon") and not entry.get("icon_key"):
                        _, src_key, _ = resolve_icon_key(str(entry.pop("icon")), strict=True)
                        entry["icon_key"] = src_key
                    if entry.get("icon_key"):
                        has_any_icon = True
    from report_ppt import load_template as _load_tpl
    _, _tpl_cat, _ = _load_tpl()
    _fam = design_id.removeprefix("design.").split("/", 1)[0]
    _allowed_cfg = set(_tpl_cat.get("families", {}).get(_fam, {}).get("config_fields", []))
    cfg = copy.deepcopy(spec.get("config") or {})
    if "show_page_number" in _allowed_cfg:
        cfg.setdefault("show_page_number", False)
    if "show_icons" in _allowed_cfg:
        cfg.setdefault("show_icons", has_any_icon)
    req = {
        "design_block_version": "0.1",
        "id": bid,
        "design": design_id,
        "content": content,
        "config": cfg,
        "include_heading": bool(spec.get("include_heading", _fam in {"cover", "ending", "chapter"})),
    }
    if isinstance(tokens, dict) and isinstance(tokens.get("color", {}).get("palette"), dict):
        pal = tokens["color"]["palette"]
        if isinstance(pal.get("categorical"), list) and pal["categorical"]:
            req["palette_categorical"] = list(pal["categorical"])
        elif pal.get("id") == "classic":
            req["brief"] = {"palette_id": "classic"}
    block, _ = instantiate_template_design_block(req)
    subtree = block["layout"]
    subtree["id"] = bid
    if spec.get("heading"):
        subtree["id"] = f"{bid}--body"
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), subtree], gap=12)
    return subtree


def _b_card_grid(bid, spec, tokens):
    """Native 2..6 parallel concept/pillar/culture cards with optional built-in semantic icons (zero hand-drawn SVG)."""
    raw_items = spec.get("items") if isinstance(spec.get("items"), list) else spec.get("cards")
    if not isinstance(raw_items, list) or not 2 <= len(raw_items) <= 6:
        raise TemplateInputError(f"{bid} (card_grid): requires 'items' (or 'cards') list with 2..6 entries")
    # [DORMANT] Prism Glacier 4-shard radial card_grid morphology disabled per user request.
    # (presentation_ui_prism.prism_card_grid_svg preserved intact for future opt-in.)
    n = len(raw_items)
    lang_lo = tokens.get("language_layout") if isinstance(tokens, dict) and isinstance(tokens.get("language_layout"), dict) else {}
    max_row_cards = int(lang_lo.get("max_cards_per_row") or 4)
    cols_raw = spec.get("columns")
    if cols_raw is not None:
        cols = int(cols_raw)
        if not 1 <= cols <= 4:
            raise TemplateInputError(f"{bid} (card_grid): columns must be 1..4")
    else:
        cols = min(n, max_row_cards) if n <= 4 else (3 if n in {5, 6} else 2)

    accent_hex = _resolve_hex("secondary", tokens)
    risk_hex = _resolve_hex("danger", tokens)
    primary_hex = _resolve_hex("primary", tokens)
    border_hex = _resolve_hex("border", tokens)
    surface_hex = _resolve_hex("surface", tokens)
    soft_surface = _resolve_hex("accentSurface", tokens)

    from presentation_icons import render_icon_svg_fragment

    card_nodes = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict) or not str(item.get("title") or "").strip():
            raise TemplateInputError(f"{bid} (card_grid): items[{idx}] requires non-empty 'title'")
        tone = str(item.get("tone") or "").strip().lower()
        is_risk = tone in {"risk", "danger", "negative"}
        is_focus = bool(item.get("highlight")) or tone in {"focus", "accent", "recommend", "primary"}
        bar_col = risk_hex if is_risk else (accent_hex if is_focus else primary_hex)
        stroke_col = risk_hex if is_risk else (accent_hex if is_focus else border_hex)
        bg_col = soft_surface if (is_focus or is_risk) else surface_hex

        from presentation_layout_styles import active_layout_style_id
        _cg_ls_inner = active_layout_style_id(tokens)
        inner = []
        # Top accent stripe + optional icon/badge header (omitted on borderless Bento tiles)
        if _cg_ls_inner != "soft_capsule_bento":
            inner.append(_rule_leaf(f"{bid}--c{idx}-bar", height=4 if (is_focus or is_risk) else 2, fill=bar_col))
        badge_txt = str(item.get("badge") or item.get("tag") or "").strip()
        icon_key = str(item.get("icon") or "").strip()
        metric_txt = str(item.get("metric") or "").strip()

        if icon_key:
            try:
                _cg_cr = (tokens.get("shape") or {}).get("cardRadius") if isinstance(tokens, dict) else None
                _ic_rx = 0 if (isinstance(_cg_cr, (int, float)) and not isinstance(_cg_cr, bool) and float(_cg_cr) <= 0.0) else 8
                frag = render_icon_svg_fragment(icon_key, cx=16, cy=16, size=18, color=bar_col)
                _rx_attr = f' rx="{_ic_rx}"' if _ic_rx > 0 else ""
                icon_svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect x="1" y="1" width="30" height="30"{_rx_attr} fill="{soft_surface}" stroke="{stroke_col}" stroke-width="1"/>{frag}</svg>'
                icon_leaf = {
                    "id": f"{bid}--c{idx}-icon",
                    "type": "leaf",
                    "width": 32,
                    "height": 32,
                    "element": {"type": "canvas_svg", "role": "diagram", "fallback": "reject", "svg": icon_svg, "alt": icon_key},
                }
                if badge_txt or metric_txt:
                    meta = " · ".join(x for x in (badge_txt, metric_txt) if x)
                    inner.append({
                        "id": f"{bid}--c{idx}-top",
                        "type": "row",
                        "gap": 10,
                        "align": "center",
                        "children": [
                            icon_leaf,
                            _text_leaf(f"{bid}--c{idx}-meta", meta, role="caption", grow=1, style={"color": bar_col if (is_focus or is_risk) else "muted", "weight": 700, "font_size": 12}),
                        ],
                    })
                else:
                    inner.append(icon_leaf)
            except Exception:
                if badge_txt or metric_txt:
                    meta = " · ".join(x for x in (badge_txt, metric_txt) if x)
                    inner.append(_text_leaf(f"{bid}--c{idx}-meta", meta, role="caption", style={"color": bar_col if (is_focus or is_risk) else "muted", "weight": 700, "font_size": 12}))
        elif badge_txt or metric_txt:
            meta = " · ".join(x for x in (badge_txt, metric_txt) if x)
            inner.append(_text_leaf(f"{bid}--c{idx}-meta", meta, role="caption", style={"color": bar_col if (is_focus or is_risk) else "muted", "weight": 700, "font_size": 12}))

        inner.append(_text_leaf(
            f"{bid}--c{idx}-title",
            str(item["title"]).strip(),
            role="heading",
            style={"color": bar_col if (is_focus or is_risk) else "primary", "weight": 700, "font_size": 16, "line_height": 1.25},
        ))

        body_payload = item.get("runs") if "runs" in item else str(item.get("detail") or item.get("body") or "").strip()
        if body_payload:
            inner.append(_text_leaf(
                f"{bid}--c{idx}-body",
                body_payload,
                role="body",
                style={"color": "text", "font_size": 14, "line_height": float(lang_lo.get("prose_line_height") or 1.38)},
                highlight=item.get("highlight_phrase"),
                highlights=item.get("highlights"),
                highlight_color="secondary",
            ))
        pts = item.get("points")
        if isinstance(pts, list) and pts:
            bullet_txt = "\n".join(f"• {str(pt).strip()}" for pt in pts if str(pt).strip())
            if bullet_txt:
                inner.append(_text_leaf(
                    f"{bid}--c{idx}-pts",
                    bullet_txt,
                    role="body",
                    style={"color": "text", "font_size": 13.5, "line_height": 1.38},
                ))
        foot_txt = str(item.get("footer") or item.get("owner") or "").strip()
        if foot_txt:
            inner.append(_text_leaf(
                f"{bid}--c{idx}-foot",
                foot_txt,
                role="caption",
                style={"color": "muted", "font_size": 12},
            ))

        from presentation_layout_styles import active_layout_style_id
        _cg_ls = active_layout_style_id(tokens)
        if _cg_ls == "soft_capsule_bento":
            card_surf = {"fill": "#FFFFFF", "shape": "roundRect", "rx": 18}
        elif _cg_ls == "frameless_swiss":
            card_surf = {"fill": "#FAF9F5"}
        else:
            card_surf = {
                "fill": bg_col,
                "stroke": stroke_col,
                "stroke_width": 2.0 if (is_focus or is_risk) else 1.0,
                **_card_shape_props(tokens, default_rx=8),
            }
        card_nodes.append(_col(
            f"{bid}--c{idx}",
            inner,
            gap=8,
            padding=[16, 14, 16, 14] if _cg_ls != "frameless_swiss" else [6, 10, 6, 10],
            surface=card_surf,
        ))

    cg_gap = int(spec.get("column_gap") or lang_lo.get("card_gap") or 18)
    grid_node = _grid(f"{bid}--grid", card_nodes, [1] * cols, column_gap=cg_gap, row_gap=16)
    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), grid_node], gap=12)
    grid_node["id"] = bid
    return grid_node


def _card_shape_props(tokens, *, default_rx: int = 0) -> dict:
    """Honor active tokens.shape.cardRadius (0 -> sharp rectangle, >0 -> rounded card)."""
    cr = (tokens.get("shape") or {}).get("cardRadius") if isinstance(tokens, dict) else None
    if isinstance(cr, (int, float)) and not isinstance(cr, bool):
        r = int(round(float(cr)))
        return {"shape": "roundRect", "rx": r} if r > 0 else {}
    return {"shape": "roundRect", "rx": default_rx} if default_rx > 0 else {}


def _pill_width(text: str, font_size: float = 14.0, pad_x: float = 10.0, *, min_w: float = 36.0) -> float:
    """Compute crisp single-line width (px) for CJK/ASCII pill badges & right-aligned tags."""
    s = str(text or "").strip()
    units = sum(1.06 if ord(ch) > 127 else 0.62 for ch in s)
    return round(max(min_w, units * float(font_size) + 2.0 * float(pad_x) + 12.0), 1)


def _tone_palette(tone: str, tokens) -> tuple[str, str, str]:
    """Resolve (bar_hex, soft_bg_hex, stroke_hex) for neutral / focus / risk tones."""
    t = str(tone or "neutral").strip().lower()
    primary_hex = _resolve_hex("primary", tokens)
    accent_hex = _resolve_hex("secondary", tokens)
    risk_hex = _resolve_hex("danger", tokens)
    border_hex = _resolve_hex("border", tokens)
    soft_surface = _resolve_hex("accentSurface", tokens)
    if t in {"risk", "danger", "negative"}:
        return risk_hex, "#FDF2F2", risk_hex
    if t in {"focus", "accent", "recommend", "secondary"}:
        return accent_hex, "#EDF5FC", accent_hex
    if t == "navy":
        return "#1D4263", soft_surface, border_hex
    return primary_hex, "#FFFFFF", border_hex


def _b_section_band(bid, spec, tokens):
    """Sibling-Spine-Aligned Section Band (`ui.section_band` · HTR v1.2).

    Locks sibling section titles (`一、/二、/三、`) onto an identical left x-anchor and
    standardized heading-to-body vertical gap (default 10px), preventing indented callout
    banners from breaking F-pattern left-spine scanning or causing cross-column offset drift.
    """
    title = str(spec.get("title") or "").strip()
    if not title:
        raise TemplateInputError(f"{bid} (section_band): requires non-empty 'title'")
    title_size = float(spec.get("title_size") or 22.0)
    header_gap = int(spec.get("header_gap") if spec.get("header_gap") is not None else 10)
    shape_props = _card_shape_props(tokens, default_rx=0)

    tag_txt = str(spec.get("tag") or "").strip()
    if tag_txt:
        title_leaf = _text_leaf(
            f"{bid}--title",
            title,
            role="heading",
            grow=1,
            basis=0,
            style={"color": "primary", "weight": 700, "font_size": title_size, "line_height": 1.2},
        )
        tag_tone = str(spec.get("tag_tone") or "focus").strip().lower()
        bar_col, soft_bg, stroke_col = _tone_palette(tag_tone, tokens)
        if tag_tone == "plain":
            tag_node = _text_leaf(
                f"{bid}--tag",
                tag_txt,
                role="caption",
                width=_pill_width(tag_txt, font_size=14.0, pad_x=2.0, min_w=64.0),
                shrink=0,
                style={"color": "primary", "weight": 700, "font_size": 14, "align": "right"},
            )
        else:
            tag_node = _col(
                f"{bid}--tag",
                [_text_leaf(
                    f"{bid}--tag-txt",
                    tag_txt,
                    role="caption",
                    style={"color": bar_col, "weight": 700, "font_size": 14, "align": "center"},
                )],
                gap=0,
                width=_pill_width(tag_txt, font_size=14.0, pad_x=10.0, min_w=72.0),
                shrink=0,
                padding=[10, 4, 10, 4],
                surface={"fill": soft_bg, "stroke": stroke_col, "stroke_width": 1.0, **shape_props},
            )
        header_node = {
            "id": f"{bid}--hdr",
            "type": "row",
            "gap": 12,
            "align": "center",
            "children": [title_leaf, tag_node],
        }
    else:
        header_node = _text_leaf(
            f"{bid}--title",
            title,
            role="heading",
            style={"color": "primary", "weight": 700, "font_size": title_size, "line_height": 1.2},
        )

    children = [header_node]
    if spec.get("divider"):
        children.append(_rule_leaf(f"{bid}--rule", height=1, fill="border"))

    slot_w = spec.get("_slot_width")
    slot_h = spec.get("_slot_height")
    inner_h = max(80.0, float(slot_h) - (36.0 + header_gap)) if isinstance(slot_h, (int, float)) else None

    entries = spec.get("entries")
    items = spec.get("items")
    if isinstance(entries, list) and entries:
        if not 1 <= len(entries) <= 4:
            raise TemplateInputError(f"{bid} (section_band): entries must have 1..4 items")
        accent_tok = str(spec.get("accent_color") or "secondary")
        accent_hex = _resolve_hex(accent_tok, tokens)
        navy_hex = "#1D4263"
        cols_opt = spec.get("columns")
        eff_cols = int(cols_opt) if isinstance(cols_opt, int) and 1 <= cols_opt < len(entries) else len(entries)
        entry_nodes = []
        for idx, ent in enumerate(entries):
            if not isinstance(ent, dict):
                raise TemplateInputError(f"{bid} (section_band): entries[{idx}] must be an object")
            et_label = str(ent.get("label") or ent.get("badge") or ent.get("title") or "").strip()
            et_text = str(ent.get("text") or ent.get("detail") or "").strip()
            if not (et_label or et_text):
                raise TemplateInputError(f"{bid} (section_band): entries[{idx}] requires 'label'/'title' or 'text'")
            et_tone = str(ent.get("tone") or "navy").strip().lower()
            b_fill = _resolve_hex("danger", tokens) if et_tone in {"risk", "danger"} else (
                accent_hex if et_tone in {"focus", "accent"} else navy_hex
            )
            e_kids = []
            if et_label:
                e_kids.append(_col(
                    f"{bid}--e{idx}-lbl",
                    [_text_leaf(
                        f"{bid}--e{idx}-lbl-t",
                        et_label,
                        role="caption",
                        style={"color": "#FFFFFF", "weight": 700, "font_size": 14, "align": "center"},
                    )],
                    gap=0,
                    width=_pill_width(et_label, font_size=14.0, pad_x=10.0, min_w=72.0),
                    align_self="start",
                    padding=[10, 4, 10, 4],
                    surface={"fill": b_fill, **shape_props},
                ))
            if et_text:
                e_kids.append(_text_leaf(
                    f"{bid}--e{idx}-txt",
                    et_text,
                    role="body",
                    style={"color": "text", "font_size": 15.5, "line_height": 1.35},
                ))
            is_row_start = (idx % eff_cols == 0)
            e_extra = {"surface": {"accent": {"kind": "rail", "color": "border", "thickness": 1, "gap": 12}}} if not is_row_start else {}
            entry_nodes.append(_col(
                f"{bid}--e{idx}",
                e_kids,
                gap=6,
                padding=[14 if not is_row_start else 0, 2, 4, 2],
                **e_extra,
            ))
        band_grid = _grid(f"{bid}--entries", entry_nodes, [1] * eff_cols, column_gap=int(spec.get("column_gap") or 12), row_gap=10)
        from presentation_layout_styles import active_layout_style_id
        _sb_ls = active_layout_style_id(tokens)
        fill_tok = spec.get("fill") or ("#FFFFFF" if _sb_ls == "soft_capsule_bento" else ("#FAF9F5" if _sb_ls == "frameless_swiss" else "#EDF5FC"))
        border_tok = spec.get("border_color") or accent_hex
        if _sb_ls == "soft_capsule_bento":
            band_surface = {"fill": fill_tok, "shape": "roundRect", "rx": 18}
        elif _sb_ls == "frameless_swiss":
            band_surface = {"fill": fill_tok, "accent": {"kind": "rail", "color": accent_tok, "thickness": 2, "gap": 12}}
        else:
            band_surface = {
                "fill": fill_tok,
                "stroke": border_tok,
                "stroke_width": 1.2,
                "accent": {"kind": "rail", "color": accent_tok, "thickness": 5, "gap": 0},
                **shape_props,
            }
        pad = spec.get("padding") if isinstance(spec.get("padding"), list) else [18, 12, 16, 12]
        children.append(_col(f"{bid}--band", [band_grid], gap=0, padding=pad, surface=band_surface))
    elif isinstance(items, list) and items:
        if not 1 <= len(items) <= 4:
            raise TemplateInputError(f"{bid} (section_band): items must have 1..4 child blocks")
        ratios = spec.get("ratios")
        cols_opt = spec.get("columns")
        if (isinstance(ratios, list) and len(ratios) == len(items)) or (isinstance(cols_opt, int) and cols_opt >= 2):
            eff_ratios = [float(r) for r in ratios] if (isinstance(ratios, list) and len(ratios) == len(items)) else [1.0] * len(items)
            cgap = int(spec.get("column_gap") or spec.get("gap") or 16)
            avail_w = float(slot_w) if isinstance(slot_w, (int, float)) else 1180.0
            usable_w = max(240.0, avail_w - cgap * max(0, len(items) - 1))
            tot_r = max(1.0, sum(eff_ratios))
            lowered = []
            for ch, r in zip(items, eff_ratios):
                cw = max(180.0, usable_w * (r / tot_r))
                lowered.append(lower_ui_node(ch, tokens=tokens, slot_width=cw, slot_height=inner_h))
            body_node = _grid(f"{bid}--body", lowered, eff_ratios, column_gap=cgap, row_gap=10)
            if spec.get("align_heights"):
                body_node["align"] = "stretch"
            children.append(body_node)
        else:
            vgap = int(spec.get("gap") if spec.get("gap") is not None else 10)
            lowered = [lower_ui_node(ch, tokens=tokens, slot_width=slot_w, slot_height=inner_h) for ch in items]
            if len(lowered) == 1:
                children.append(lowered[0])
            else:
                children.append(_col(f"{bid}--body", lowered, gap=vgap))

    if len(children) == 1:
        header_node["id"] = bid
        return header_node
    return _col(bid, children, gap=header_gap)


def _b_structured_list_card(bid, spec, tokens):
    """Macro-Container + Micro-Hierarchy Duality Card (`ui.structured_list_card` · HTR v1.2).

    Replaces flat multi-bullet `callout_banner` blocks with a disciplined executive card:
    top accent bar or dark banner header + numbered square badges (`01/02/03`) +
    bold lead-in + muted detail + hairline dividers (zero dead icon gutters).
    """
    title = str(spec.get("title") or "").strip()
    if not title:
        raise TemplateInputError(f"{bid} (structured_list_card): requires non-empty 'title'")
    raw_items = spec.get("items")
    if not isinstance(raw_items, list) or not 2 <= len(raw_items) <= 6:
        raise TemplateInputError(f"{bid} (structured_list_card): requires 'items' list with 2..6 entries")

    tone = str(spec.get("tone") or "neutral").strip().lower()
    bar_col, soft_bg, stroke_col = _tone_palette(tone, tokens)
    navy_hex = "#1D4263"
    primary_hex = _resolve_hex("primary", tokens)
    border_hex = _resolve_hex("border", tokens)
    header_style = str(spec.get("header_style") or "bar").strip().lower()
    if header_style not in {"bar", "dark_banner", "tinted_bar"}:
        raise TemplateInputError(f"{bid} (structured_list_card): header_style must be 'bar', 'dark_banner', or 'tinted_bar'")
    shape_props = _card_shape_props(tokens, default_rx=0)
    badge_txt = str(spec.get("badge") or "").strip()

    outer_kids = []
    if header_style == "dark_banner":
        hdr_bg = bar_col if tone in {"risk", "danger", "focus", "accent"} else primary_hex
        hdr_row_kids = []
        if badge_txt:
            hdr_row_kids.append(_col(
                f"{bid}--hbadge",
                [_text_leaf(f"{bid}--hbadge-t", badge_txt, role="caption", style={"color": "#FFFFFF", "weight": 700, "font_size": 14, "align": "center"})],
                gap=0,
                width=_pill_width(badge_txt, font_size=14.0, pad_x=10.0, min_w=64.0),
                shrink=0,
                padding=[10, 4, 10, 4],
                surface={"fill": navy_hex if hdr_bg != navy_hex else "#0F2942", **shape_props},
            ))
        hdr_row_kids.append(_text_leaf(
            f"{bid}--htitle",
            title,
            role="heading",
            grow=1,
            basis=0,
            style={"color": "#FFFFFF", "weight": 700, "font_size": 17, "line_height": 1.2},
        ))
        outer_kids.append({
            "id": f"{bid}--hdr",
            "type": "row",
            "gap": 10,
            "align": "center",
            "padding": [14, 9, 14, 9],
            "surface": {"fill": hdr_bg, **shape_props},
            "children": hdr_row_kids,
        })
    elif header_style == "tinted_bar":
        outer_kids.append(_rule_leaf(f"{bid}--top-bar", height=3, fill=bar_col))
        outer_kids.append(_col(
            f"{bid}--hdr",
            [_text_leaf(
                f"{bid}--htitle",
                f"{badge_txt} · {title}" if badge_txt else title,
                role="heading",
                style={"color": bar_col if tone in {"risk", "danger", "focus", "accent"} else "primary", "weight": 700, "font_size": 17, "line_height": 1.25},
            )],
            gap=0,
            padding=[14, 8, 14, 8],
            surface={"fill": soft_bg},
        ))
    else:
        outer_kids.append(_rule_leaf(f"{bid}--top-bar", height=4, fill=bar_col if tone != "neutral" else navy_hex))
        hdr_kids = []
        if badge_txt:
            hdr_kids.append(_col(
                f"{bid}--hbadge",
                [_text_leaf(f"{bid}--hbadge-t", badge_txt, role="caption", style={"color": "#FFFFFF", "weight": 700, "font_size": 13.5, "align": "center"})],
                gap=0,
                width=_pill_width(badge_txt, font_size=13.5, pad_x=8.0, min_w=60.0),
                shrink=0,
                padding=[8, 3, 8, 3],
                surface={"fill": bar_col if tone != "neutral" else navy_hex, **shape_props},
            ))
        hdr_kids.append(_text_leaf(
            f"{bid}--htitle",
            title,
            role="heading",
            grow=1,
            basis=0,
            style={"color": "primary", "weight": 700, "font_size": 17.5, "line_height": 1.25},
        ))
        outer_kids.append({
            "id": f"{bid}--hdr",
            "type": "row",
            "gap": 10,
            "align": "center",
            "padding": [14, 10, 14, 6],
            "children": hdr_kids,
        })
        outer_kids.append(_rule_leaf(f"{bid}--hrule", height=1, fill="border"))

    cols = int(spec.get("columns") or 1)
    if not 1 <= cols <= 3:
        raise TemplateInputError(f"{bid} (structured_list_card): columns must be 1..3")

    # Issue #6: Adapt typography and vertical rhythm on spacious standalone cards (<=4 items)
    # so body/detail text renders at 12..14pt in PPTX XML (16..18.5px) instead of 10.9pt with >30% bottom void.
    # Require wide slot (>=760px) and generous height (>=400px) so nested split/band cards never overflow.
    slot_w = spec.get("_slot_width")
    slot_h = spec.get("_slot_height")
    n_items = len(raw_items)
    wide_slot = (slot_w is None or (isinstance(slot_w, (int, float)) and float(slot_w) >= 760.0))
    tall_slot = (slot_h is None or (isinstance(slot_h, (int, float)) and float(slot_h) >= 400.0))
    spacious_1col = (cols == 1 and n_items <= 4 and wide_slot and tall_slot)
    spacious_mcol = (cols > 1 and n_items <= 4 and wide_slot and isinstance(slot_h, (int, float)) and float(slot_h) >= 400.0)
    if spacious_1col:
        lead_fs, detail_fs, num_fs, tag_fs = 18.0, 17.0, 15.0, 14.5
        entry_gap = 6
        item_vpad = [0, 8, 0, 8] if (slot_h is None or float(slot_h) >= 420.0) else [0, 4, 0, 4]
        default_body_pad = [20, 16, 20, 18]
        default_item_gap = 14 if (slot_h is None or float(slot_h) >= 420.0) else 10
    elif spacious_mcol:
        lead_fs, detail_fs, num_fs, tag_fs = 17.0, 16.0, 14.5, 14.0
        entry_gap = 6
        item_vpad = None
        default_body_pad = [16, 14, 16, 14]
        default_item_gap = 10
    else:
        lead_fs, detail_fs, num_fs, tag_fs = 15.5, 14.5, 13.5, 13.0
        entry_gap = 4
        item_vpad = None
        default_body_pad = [14, 10, 14, 12]
        default_item_gap = 8

    numbered = spec.get("numbered", True)
    item_nodes = []
    for idx, it in enumerate(raw_items):
        if not isinstance(it, dict):
            raise TemplateInputError(f"{bid} (structured_list_card): items[{idx}] must be an object")
        lead = str(it.get("lead") or it.get("title") or "").strip()
        detail = str(it.get("detail") or it.get("text") or "").strip()
        if not lead:
            raise TemplateInputError(f"{bid} (structured_list_card): items[{idx}] requires non-empty 'lead' (or 'title')")
        raw_num = it.get("num")
        show_num = bool(numbered) and (raw_num is None or str(raw_num).strip() != "")
        num_txt = str(raw_num if raw_num is not None else f"{idx + 1:02d}").strip()
        it_tone = str(it.get("tone") or tone).strip().lower()
        it_bar, _, _ = _tone_palette(it_tone, tokens)
        num_bg = it_bar if it_tone in {"risk", "danger", "focus", "accent"} else navy_hex

        lead_leaf = _text_leaf(
            f"{bid}--i{idx}-lead",
            lead,
            role="bodyStrong",
            grow=1,
            basis=0,
            style={"color": "primary", "weight": 700, "font_size": lead_fs, "line_height": 1.25},
        )
        if show_num:
            num_badge = _col(
                f"{bid}--i{idx}-num",
                [_text_leaf(f"{bid}--i{idx}-num-t", num_txt, role="caption", style={"color": "#FFFFFF", "weight": 700, "font_size": num_fs, "align": "center"})],
                gap=0,
                width=36 if spacious_1col else 32,
                shrink=0,
                padding=[4, 4, 4, 4] if spacious_1col else [4, 3, 4, 3],
                surface={"fill": num_bg, **shape_props},
            )
            top_row = {
                "id": f"{bid}--i{idx}-top",
                "type": "row",
                "gap": 10 if spacious_1col else 8,
                "align": "center",
                "children": [num_badge, lead_leaf],
            }
        else:
            # Semantic pill tag (when `tag` is set) or crisp slim vertical accent marker (zero fake sequential numbering)
            tag_lbl = str(it.get("tag") or "").strip()
            if tag_lbl:
                tag_badge = _col(
                    f"{bid}--i{idx}-tag",
                    [_text_leaf(f"{bid}--i{idx}-tag-t", tag_lbl, role="caption", style={"color": "#FFFFFF", "weight": 700, "font_size": tag_fs, "align": "center"})],
                    gap=0,
                    width=_pill_width(tag_lbl, font_size=tag_fs, pad_x=6.0, min_w=44.0),
                    shrink=0,
                    padding=[6, 3, 6, 3],
                    surface={"fill": num_bg, **shape_props},
                )
                top_row = {
                    "id": f"{bid}--i{idx}-top",
                    "type": "row",
                    "gap": 10 if spacious_1col else 8,
                    "align": "center",
                    "children": [tag_badge, lead_leaf],
                }
            else:
                marker = _col(
                    f"{bid}--i{idx}-bar",
                    [],
                    gap=0,
                    width=4,
                    height=18 if spacious_1col else 16,
                    shrink=0,
                    surface={"fill": num_bg},
                )
                top_row = {
                    "id": f"{bid}--i{idx}-top",
                    "type": "row",
                    "gap": 10 if spacious_1col else 8,
                    "align": "center",
                    "children": [marker, lead_leaf],
                }
        entry_kids = [top_row]
        if detail:
            entry_kids.append(_text_leaf(
                f"{bid}--i{idx}-det",
                detail,
                role="body",
                style={"color": "muted", "font_size": detail_fs, "line_height": 1.4},
            ))
        if cols > 1:
            it_extra = {"surface": {"accent": {"kind": "rail", "color": "border", "thickness": 1, "gap": 10}}} if idx % cols > 0 else {}
            item_nodes.append(_col(
                f"{bid}--i{idx}",
                entry_kids,
                gap=6,
                padding=[12 if idx % cols > 0 else 2, 4, 4, 4],
                **it_extra,
            ))
        else:
            if idx > 0:
                item_nodes.append(_rule_leaf(f"{bid}--i{idx}-div", height=1, fill="border"))
            item_kwargs = {"padding": item_vpad} if item_vpad else {}
            item_nodes.append(_col(f"{bid}--i{idx}", entry_kids, gap=entry_gap, **item_kwargs))

    body_pad = spec.get("padding") if isinstance(spec.get("padding"), list) else default_body_pad
    if cols > 1:
        body_inner = _grid(f"{bid}--grid", item_nodes, [1] * cols, column_gap=14, row_gap=10)
        outer_kids.append(_col(f"{bid}--body", [body_inner], gap=0, padding=body_pad))
    else:
        outer_kids.append(_col(f"{bid}--body", item_nodes, gap=int(spec.get("gap") or default_item_gap), padding=body_pad))

    from presentation_layout_styles import active_layout_style_id
    _slc_ls = active_layout_style_id(tokens)
    card_fill = spec.get("fill") or ("#FAF9F5" if _slc_ls == "frameless_swiss" else "#FFFFFF")
    card_stroke = spec.get("border_color") or (stroke_col if tone in {"risk", "danger", "focus", "accent"} else border_hex)
    if _slc_ls == "soft_capsule_bento":
        slc_surface = {"fill": card_fill, "shape": "roundRect", "rx": 18}
    elif _slc_ls == "frameless_swiss":
        slc_surface = {"fill": card_fill}
    else:
        slc_surface = {"fill": card_fill, "stroke": card_stroke, "stroke_width": 1.2, **shape_props}
    return _col(
        bid,
        outer_kids,
        gap=0,
        padding=[0, 0, 0, 0],
        surface=slc_surface,
    )


def _b_paired_evidence_card(bid, spec, tokens):
    """1-to-1 Evidence Pairing & Sibling-Isomorphism Card (`ui.paired_evidence_card` · HTR v1.2).

    Binds every real screenshot / photo (`path`) 1-to-1 with an isomorphic structured caption
    card (uniform 4px top bar + solid badge + bold title + hairline rule + muted detail),
    eliminating abstract L-shaped cross-item summaries and sibling style drift.
    """
    raw_items = spec.get("items")
    if not isinstance(raw_items, list) or not 1 <= len(raw_items) <= 4:
        raise TemplateInputError(f"{bid} (paired_evidence_card): requires 'items' list with 1..4 entries")

    _ORIENT_ALIASES = {"top_caption": "context_top", "text_above": "context_top", "caption_top": "context_top"}
    _explicit_orient = str(spec.get("orientation") or "").strip().lower()
    if _explicit_orient:
        default_orient = _ORIENT_ALIASES.get(_explicit_orient, _explicit_orient)
    else:
        # Smart default (v1.6.0): multi-column screenshot comparisons auto-use 'context_top'
        # (context card on top + full-width clear screenshot below) instead of crushing images side-by-side.
        default_orient = "context_top" if int(spec.get("columns") or 1) >= 2 else "horizontal"
    if default_orient not in {"horizontal", "vertical", "context_top"}:
        raise TemplateInputError(f"{bid} (paired_evidence_card): orientation must be 'horizontal', 'vertical', or 'context_top'")
    compact_mode = bool(spec.get("compact"))
    default_fit = str(spec.get("fit") or "contain").strip().lower()
    if default_fit not in {"contain", "cover"}:
        raise TemplateInputError(f"{bid} (paired_evidence_card): fit must be 'contain' or 'cover'")
    img_ratio = int(spec.get("image_ratio") or 42)
    img_ratio = max(25, min(70, img_ratio))
    tone = str(spec.get("tone") or "navy").strip().lower()
    bar_col, _, _ = _tone_palette(tone, tokens)
    navy_hex = "#1D4263"
    badge_bg = bar_col if tone in {"risk", "danger", "focus", "accent"} else navy_hex
    border_hex = _resolve_hex("border", tokens)
    shape_props = _card_shape_props(tokens, default_rx=0)
    bordered = bool(spec.get("bordered", True))

    pair_nodes = []
    for idx, it in enumerate(raw_items):
        if not isinstance(it, dict):
            raise TemplateInputError(f"{bid} (paired_evidence_card): items[{idx}] must be an object")
        raw_path = str(it.get("path") or it.get("image_path") or it.get("src") or "").strip()
        title = str(it.get("title") or "").strip()
        if not raw_path or not title:
            raise TemplateInputError(f"{bid} (paired_evidence_card): items[{idx}] requires non-empty 'path' and 'title'")
        orient = str(it.get("orientation") or default_orient).strip().lower()
        orient = _ORIENT_ALIASES.get(orient, orient)
        if orient not in {"horizontal", "vertical", "context_top"}:
            orient = default_orient
        fit_val = str(it.get("fit") or default_fit).strip().lower()
        badge_txt = str(it.get("badge") or f"图证 {idx + 1:02d}").strip()
        detail = str(it.get("detail") or it.get("text") or "").strip()
        alt_val = str(it.get("alt") or title or Path(raw_path).stem).strip()

        img_h = it.get("height") if isinstance(it.get("height"), (int, float)) else spec.get("image_height")
        img_leaf = {
            "id": f"{bid}--p{idx}-img",
            "type": "leaf",
            "element": {"type": "image", "path": raw_path, "fit": fit_val, "alt": alt_val},
        }
        if isinstance(img_h, (int, float)) and float(img_h) > 0:
            img_leaf["height"] = float(img_h)
        elif orient == "context_top":
            img_leaf["height"] = 148.0 if compact_mode else 188.0
        else:
            img_leaf["height"] = 132.0 if compact_mode else (148.0 if orient == "vertical" else 160.0)

        img_frame_extra = {"surface": {"fill": "#FFFFFF", "stroke": border_hex, "stroke_width": 1.0, **shape_props}} if bordered else {}
        img_frame = _col(
            f"{bid}--p{idx}-imgbox",
            [img_leaf],
            gap=0,
            padding=[6, 6, 6, 6] if bordered else [0, 0, 0, 0],
            **img_frame_extra,
        )

        # Isomorphic caption card shared strictly across all sibling items
        cap_kids = [_rule_leaf(f"{bid}--p{idx}-bar", height=4, fill=badge_bg)]
        badge_node = _col(
            f"{bid}--p{idx}-badge",
            [_text_leaf(f"{bid}--p{idx}-badge-t", badge_txt, role="caption", style={"color": "#FFFFFF", "weight": 700, "font_size": 13.5, "align": "center"})],
            gap=0,
            width=_pill_width(badge_txt, font_size=13.5, pad_x=10.0, min_w=72.0),
            shrink=0,
            align_self="start",
            padding=[10, 3, 10, 3],
            surface={"fill": badge_bg, **shape_props},
        )
        title_leaf = _text_leaf(
            f"{bid}--p{idx}-title",
            title,
            role="heading",
            style={"color": "primary", "weight": 700, "font_size": 15.5 if (orient == "context_top" or compact_mode) else 16.5, "line_height": 1.22},
        )
        inner_pad_kids = []
        if orient in {"vertical", "context_top"}:
            inner_pad_kids.append({
                "id": f"{bid}--p{idx}-hdr",
                "type": "row",
                "gap": 10,
                "align": "center",
                "children": [badge_node, {**title_leaf, "grow": 1}],
            })
        else:
            inner_pad_kids.append(badge_node)
            inner_pad_kids.append(title_leaf)
        if detail:
            if not compact_mode:
                inner_pad_kids.append(_rule_leaf(f"{bid}--p{idx}-div", height=1, fill="border"))
            inner_pad_kids.append(_text_leaf(
                f"{bid}--p{idx}-det",
                detail,
                role="body",
                style={"color": "muted", "font_size": 13.8 if (orient == "context_top" or compact_mode) else 14.5, "line_height": 1.32},
            ))
        cap_kids.append(_col(f"{bid}--p{idx}-cap-in", inner_pad_kids, gap=5 if compact_mode else 6, padding=[10, 8, 10, 8] if (orient == "context_top" or compact_mode) else [12, 10, 12, 10]))
        from presentation_layout_styles import active_layout_style_id
        _pec_ls = active_layout_style_id(tokens)
        if _pec_ls == "soft_capsule_bento":
            cap_surface = {"fill": "#FFFFFF", "shape": "roundRect", "rx": 16}
        elif _pec_ls == "frameless_swiss":
            cap_surface = {"fill": "#FAF9F5"}
        else:
            cap_surface = {"fill": "#FFFFFF", "stroke": border_hex, "stroke_width": 1.0, **shape_props}
        cap_card = _col(
            f"{bid}--p{idx}-cap",
            cap_kids,
            gap=0,
            padding=[0, 0, 0, 0],
            surface=cap_surface,
        )

        if orient == "horizontal":
            pair_node = _grid(
                f"{bid}--p{idx}",
                [img_frame, cap_card],
                [img_ratio, 100 - img_ratio],
                column_gap=10,
                row_gap=0,
                align="stretch",
            )
        elif orient == "context_top":
            pair_node = _col(f"{bid}--p{idx}", [cap_card, img_frame], gap=6)
        else:
            pair_node = _col(f"{bid}--p{idx}", [img_frame, cap_card], gap=6)
        pair_nodes.append(pair_node)

    cols = int(spec.get("columns") or 1)
    gap_v = int(spec.get("gap") if spec.get("gap") is not None else 12)
    if cols >= 2 and len(pair_nodes) >= 2:
        body = _grid(f"{bid}--grid", pair_nodes, [1] * min(cols, len(pair_nodes)), column_gap=16, row_gap=gap_v)
    elif len(pair_nodes) == 1:
        body = pair_nodes[0]
    else:
        body = _col(f"{bid}--list", pair_nodes, gap=gap_v)

    if spec.get("heading"):
        return _col(bid, [_text_leaf(f"{bid}--heading", spec["heading"], role="heading"), body], gap=10)
    body["id"] = bid
    return body


def _editorial_svg_block(name):
    def _compile(bid, spec, tokens):
        from presentation_ui_svg_editorial import EDITORIAL_SVG_COMPILERS
        return EDITORIAL_SVG_COMPILERS[name](bid, spec, tokens)
    return _compile


# ============================================================================
# Registry & Discovery Catalog
# ============================================================================

class _UIBlock(TypedDict):
    group: str
    label: str
    purpose: str
    relations: list[str]
    required: list[str]
    optional: list[str]
    example: dict
    compiler: Callable[[str, dict, dict | None], dict]


UI_BLOCKS: dict[str, _UIBlock] = {
    "slide_header": {
        "group": "skeleton", "label": "页眉骨架 · 导航标 + 主标题 + 判断副标题/口径",
        "purpose": "支持双层页眉（概括主标题 + takeaway 核心判断副标题）或高层观点主标题 + 口径副标题",
        "relations": ["identity", "header", "skeleton"],
        "required": ["title"],
        "optional": ["kicker", "kicker_size", "highlight", "highlight_color", "takeaway", "takeaway_highlight", "takeaway_highlight_color", "takeaway_rail", "subtitle", "font_size", "rule", "rule_color", "header_mode", "force_takeaway"],
        "compiler": _b_slide_header,
        "example": {"id": "hdr", "block": "slide_header", "kicker": "02 现状诊断", "title": "端到端准入转化率", "takeaway": "有效开票主体 2,860 家中 1,180 家卡在重名核验（流失 41.3%），为当前最大折损环节", "takeaway_highlight": "流失 41.3%", "takeaway_highlight_color": "danger", "font_size": 30},
    },
    "source_footer": {
        "group": "skeleton", "label": "来源脚注栏",
        "purpose": "页底低调标注数据/政策出处与可选右对齐页签",
        "relations": ["citation", "footer", "skeleton"],
        "required": ["text"], "optional": ["right_text", "color"],
        "compiler": _b_source_footer,
        "example": {"id": "src", "block": "source_footer", "text": "来源：财务核算台账与 IT 运维主合同（2026 年 11 月复核口径）。", "right_text": "内部评审稿"},
    },
    "callout_banner": {
        "group": "skeleton", "label": "行动 / 底线高亮框（仅限 1–2 句单结论条）",
        "purpose": "突出全页 1–2 句核心结论、审批声明或风控底线（多要点列表请用 ui.structured_list_card；同级一/二/三序号分节请用 ui.section_band）",
        "relations": ["takeaway", "callout", "skeleton"],
        "required": [], "optional": ["text", "runs", "label", "label_size", "icon", "highlight", "accent_color", "fill", "accent_kind", "border_color", "borderless", "body_color", "paragraph_gap", "line_height", "font_size", "align", "variant"],
        "compiler": _b_callout_banner,
        "example": {"id": "ban", "block": "callout_banner", "icon": "gavel", "label": "建议拍板口径", "text": "先按存量刚性基盘审批明年主预算，在线充值待老平台复用与开户核实后再决定是否单列变更。", "highlight": "先按存量刚性基盘审批"},
    },
    "section_band": {
        "group": "skeleton", "label": "同级脊线对齐分节原语（锁定一/二/三左锚点与跨栏间距）",
        "purpose": "确保同一页内“一、/二、/三、”同级分节共享完全一致的左锚点、16.8pt 标题字号与固定 10px 标题到正文间距，支持内嵌子积木或底部高亮多栏色带（不缩进标题）",
        "relations": ["section-spine", "hierarchy", "layout-band", "skeleton"],
        "required": ["title"],
        "optional": ["tag", "tag_tone", "items", "entries", "columns", "ratios", "header_gap", "gap", "column_gap", "divider", "title_size", "align_heights", "fill", "accent_color", "border_color", "padding"],
        "compiler": _b_section_band,
        "example": {
            "id": "sb1", "block": "section_band",
            "title": "二、公司主要受控平台能力", "tag": "全司受控主平台",
            "entries": [
                {"label": "安全可控", "text": "数据留存企业内网，严守隐私与合规边界"},
                {"label": "原生联通", "text": "直连文档、知识库、多维表格与消息提醒"},
                {"label": "零门槛用", "text": "依托现有账号，群聊单聊即时调用"},
            ],
        },
    },
    "structured_list_card": {
        "group": "skeleton", "label": "双层结构化要点卡（顶条/横眉 + 编号徽标 + 粗体导语 + 分隔线）",
        "purpose": "以宏观外框承载 2–6 条微观编号要点，每条内置方徽标（01/02/03）、粗体导语、浅灰详述与细分隔线，支持单列纵排或 2–3 列横排，彻底取代多要点扁平 callout_banner",
        "relations": ["structured-list", "macro-micro-card", "executive-card", "skeleton"],
        "required": ["title", "items"],
        "optional": ["badge", "tone", "header_style", "columns", "gap", "padding", "fill", "border_color", "numbered"],
        "compiler": _b_structured_list_card,
        "example": {
            "id": "slc1", "block": "structured_list_card",
            "title": "查缺漏 · 自动生成整改清单", "badge": "维度一", "tone": "risk", "header_style": "tinted_bar",
            "items": [
                {"lead": "月度与频次缺口", "detail": "标出未归档月份及低频次组织生活记录"},
                {"lead": "过程记录质量预警", "detail": "识别敷衍填报与缺图占位，直推支部整改"},
            ],
        },
    },
    "paired_evidence_card": {
        "group": "skeleton", "label": "1 对 1 图证配对同构卡（实图 + 同构说明卡原子绑定）",
        "purpose": "将 1–4 张实拍/界面截图与各自说明卡严格 1 对 1 绑定；多列并排截图强烈推荐 orientation='context_top'（上文卡 + 下全宽大图，遵循先文后图且截图清晰 3 倍），亦支持 horizontal/vertical",
        "relations": ["image-evidence", "paired-card", "sibling-isomorphism", "skeleton"],
        "required": ["items"],
        "optional": ["heading", "orientation", "image_ratio", "columns", "gap", "image_height", "compact", "fit", "tone", "bordered"],
        "compiler": _b_paired_evidence_card,
        "example": {
            "id": "pec1", "block": "paired_evidence_card",
            "orientation": "horizontal", "image_ratio": 42,
            "items": [
                {"path": "inputs/assets/demo_ui.png", "badge": "基线证照 · 权威指南", "title": "实务操作指南 2024 版", "detail": "全面界定基层工作标准流程，覆盖七大核心规范。"},
            ],
        },
    },
    "badge_row": {
        "group": "skeleton", "label": "要点 / 填写口径条",
        "purpose": "横向排列分组要点或标签胶囊，带可选细顶线分隔",
        "relations": ["checklist", "badges", "skeleton"],
        "required": [], "optional": ["heading", "groups", "badges", "top_rule", "separator", "columns"],
        "compiler": _b_badge_row,
        "example": {"id": "chk", "block": "badge_row", "heading": "提交时写全六项", "groups": [{"label": "现场记录", "items": ["具体场景", "发生环节", "发生频次"]}, {"label": "影响与建议", "items": ["影响范围", "涉及部门", "初步建议"]}]},
    },
    "kpi_strip": {
        "group": "skeleton", "label": "可视化指标卡（1–6 卡 · 图标 + 迷你趋势/进度条）",
        "purpose": "并列呈现核心数值、语义图标、sparkline 走势与 progress 达标条（6 卡自动 3×2）",
        "relations": ["independent-metrics", "kpi", "skeleton"],
        "required": ["items"], "optional": ["heading", "value_size", "card_fill"],
        "compiler": _b_kpi_strip,
        "example": {"id": "kpis", "block": "kpi_strip", "items": [{"label": "年度运维主盘", "icon": "coin", "value": "320", "unit": "万元", "sparkline": [285, 292, 304, 310, 318, 320], "delta": "同比持平", "note": "含 18 套核心系统"}, {"label": "首期割接进度", "icon": "cloud-up", "value": "78", "unit": "%", "progress": 0.78, "target_mark": 0.85, "delta": "距目标差 7pp", "note": "华东重名项待批"}, {"label": "SLA 达标率", "icon": "shield", "value": "99.4", "unit": "%", "progress": 0.994, "delta": "+0.6pp", "note": "近 12 个月均值"}]},
    },
    "ft_chart": {
        "group": "skeleton", "label": "68 种 FT 数据图表 + think-cell 增强引擎",
        "purpose": "在 page.blocks 直调全量 68 种 FT Visual Vocabulary 图表，原生支持 think-cell 图例、数据标识、差异/CAGR/括弧、参考线与公式条",
        "relations": ["data-chart", "chart-asset", "think-cell", "ft-vocabulary"],
        "required": ["asset", "data"], "optional": ["options", "heading", "aspect_ratio", "height"],
        "compiler": _b_ft_chart,
        "example": {"id": "ftc", "block": "ft_chart", "asset": "chart.stacked-column-bar", "data": {"unit": "万元", "categories": ["2023", "2024", "2025", "2026E"], "series": [{"name": "存量基盘", "values": [240, 260, 285, 300]}, {"name": "新增业务", "values": [60, 85, 115, 160]}], "annotations": [{"type": "cagr", "from": "2023", "to": "2026E", "periods": 3, "label": "3Y CAGR"}], "formulas": [{"label": "26E 合计", "op": "max", "series": "total"}, {"label": "首尾增幅", "op": "change_pct", "from": "2023", "to": "2026E", "series": "total"}]}, "options": {"show_totals": True, "show_values": True, "legend_position": "top"}},
    },
    "budget_bridge": {
        "group": "budget", "label": "预算 / 成本瀑布桥 + 要点栏",
        "purpose": "用瀑布图拆解存量基盘到目标预算的增减构成，侧栏同步写清口径",
        "relations": ["deviation", "part-to-whole", "budget", "waterfall"],
        "required": ["steps"], "optional": ["heading", "title", "unit", "period", "comparison", "comparisons", "brackets", "takeaways", "takeaways_heading", "layout_mode", "aspect_ratio", "chart_options", "options", "favorable_direction", "chart_style", "scenario", "decimals", "number_format", "ratios"],
        "compiler": _b_budget_bridge,
        "example": {"id": "bridge", "block": "budget_bridge", "heading": "明年 IT 运维预算构成拆解（万元）", "unit": "万元", "steps": [{"id": "base", "label": "上年基盘", "kind": "start", "value": 300}, {"id": "expired", "label": "过保转维", "kind": "delta", "value": 35}, {"id": "opt", "label": "合并降本", "kind": "delta", "value": -15}, {"id": "target", "label": "存量合计", "kind": "total"}], "comparison": {"from": "base", "to": "target"}, "takeaways_heading": "审核要点", "takeaways": [{"label": "刚性增量", "text": "3 套系统今年 Q4 过保转维，对应 +35 万元"}, {"label": "充值剥离", "text": "新子公司充值不混入基盘，待复用核查后单议"}]},
    },
    "evidence_table": {
        "group": "budget", "label": "可查明细表 + 结论侧栏",
        "purpose": "输出原生可编辑 PowerPoint 明细表，并在右侧/下方配口径解读",
        "relations": ["row-column-lookup", "table", "budget"],
        "required": ["columns", "rows"], "optional": ["heading", "column_weights", "column_alignments", "notes", "notes_heading", "layout_mode", "banded"],
        "compiler": _b_evidence_table,
        "example": {"id": "evtbl", "block": "evidence_table", "heading": "返修记录逐单复核对比", "columns": ["月份", "月报条数", "已核重复", "余下待核"], "rows": [["10 月", "12", "未核", "12"], ["11 月", "21", "8", "13"]], "column_alignments": ["left", "right", "right", "right"], "notes_heading": "证据边界", "notes": [{"label": "暴增证伪", "text": "11 月 8 条确系夜早班重复记录"}, {"label": "严禁反推", "text": "10 月未核且余 13 条未证复发，暂不下持平定论"}]},
    },
    "decision_matrix": {
        "group": "budget", "label": "评估矩阵（多维打分 / 准入表）",
        "purpose": "多方案多维度对齐评判标准，支撑管理层拍板",
        "relations": ["row-column-lookup", "matrix", "budget"],
        "required": ["columns", "rows"], "optional": ["heading", "row_header"],
        "compiler": _b_decision_matrix,
        "example": {"id": "dmat", "block": "decision_matrix", "heading": "驻点排障前置准入评估", "row_header": "准入闸门", "columns": ["当前核实状态", "是否过关"], "rows": [{"label": "1. 同口径真实故障上升", "cells": ["11 月已剔除 8 条重复，余 13 条与 10 月未核完", "未过关（待核）"]}, {"label": "2. 超出现行维保责任表", "cells": ["现行合同边界与停机时长台账尚未比对", "未过关（待核）"]}]},
    },
    "risk_mitigation_rows": {
        "group": "budget", "label": "风险 / 证据 → 影响 → 应对行",
        "purpose": "三列结构化把未决风险、业务影响与取证/缓解动作一一绑定",
        "relations": ["evidence-action", "risk", "budget"],
        "required": ["rows"], "optional": ["heading", "headers"],
        "compiler": _b_risk_mitigation_rows,
        "example": {"id": "risks", "block": "risk_mitigation_rows", "heading": "会前未决项与条件化处置", "rows": [{"risk": "老充值平台能否多主体复用未核", "impact": "决定是否需要新增定制开发预算", "action": "找 IT 架构查多商户配置手册；可复用则开发费归零"}, {"risk": "新子公司独立收款账户未开立", "impact": "无账户则线上功能无法闭环投产", "action": "找财务资金确认开户时点与母公司代收合规性"}]},
    },
    "stage_table_with_rules": {
        "group": "budget", "label": "阶段交付表 + 右侧口径卡",
        "purpose": "左侧原生阶段交付表，右侧配浅底编号口径/验收规则卡",
        "relations": ["ordered-sequence-or-cycle", "table", "activity"],
        "required": ["columns", "rows", "rules"], "optional": ["table_heading", "rules_heading", "column_weights", "ratios"],
        "compiler": _b_stage_table_with_rules,
        "example": {"id": "stbl", "block": "stage_table_with_rules", "table_heading": "四阶段推进安排", "columns": ["阶段", "时间", "核心交付"], "rows": [["动员征集", "11/20–11/30", "问题收集表"], ["核查分流", "12/01–12/10", "三类清单"], ["整改闭环", "12/11–01/15", "整改台账"]], "rules_heading": "三条硬规则", "rules": [{"tag": "全员覆盖", "title": "每名党员至少提交 1 条具体线索"}, {"tag": "限时反馈", "title": "支部 7 个工作日内给出受理或转办意见"}]},
    },
    "hub_spoke": {
        "group": "architecture", "label": "中心核心 + 外围能力图",
        "purpose": "突出共享平台/核心中枢与其支撑的 2–6 项外围业务能力",
        "relations": ["center-spokes", "hub", "architecture"],
        "required": ["hub", "spokes"], "optional": ["heading", "hub_color", "variant"],
        "compiler": _b_hub_spoke,
        "example": {"id": "hspoke", "block": "hub_spoke", "hub": {"title": "共享数据与规则底座", "detail": "统一口径 · 单一事实源 · 版本追溯"}, "spokes": [{"title": "业务发现 BD", "detail": "主矛盾假说与分岔收束"}, {"title": "双轨成稿 HTR", "detail": "积木测排 + 原生图示"}, {"title": "盲读验收 Audit", "detail": "目标一致 + 视觉复核"}]},
    },
    "input_platform_output": {
        "group": "architecture", "label": "输入 → 共享平台/核查机制 → 输出三段式管线（支持编号规则与状态标）",
        "purpose": "端到端呈现来源输入、核心处理平台/编号核查规则（01..05）与状态标示产出（含把关边界框与带标注连线箭头）；传入结构化 dict 项或 arrow_labels/footer_box 自动升阶为原生高管三栏管线图",
        "relations": ["ordered-sequence-or-cycle", "flow", "architecture"],
        "required": ["inputs", "platform", "outputs"], "optional": ["heading", "arrow_labels", "variant", "compact", "max_height", "canvas_width", "alt"],
        "compiler": _b_input_platform_output,
        "example": {
            "id": "ipo", "block": "input_platform_output",
            "arrow_labels": ["全量读取", "输出清单"],
            "inputs": {"title": "① 输入材料", "items": [{"title": "业务规范口径", "detail": "制度与节点"}, {"title": "填报电子表", "detail": "标准附件"}]},
            "platform": {"title": "② 核查硬口径", "tone": "focus", "modules": [{"badge": "01", "title": "覆盖与时限", "detail": "核对签收与截止"}, {"badge": "02", "title": "内容完整性", "detail": "查必填项与根因"}, {"badge": "03", "title": "条数上限", "detail": "超限自动标红"}]},
            "outputs": {"title": "③ 输出实样", "items": [{"badge": "合规", "title": "甲组通过", "detail": "要件齐备", "tone": "focus"}, {"badge": "整改", "title": "乙组缺根因", "detail": "已定位缺项", "tone": "risk"}], "footer_box": {"title": "把关边界", "detail": "初查提醒，终审仍由人工把关"}},
        },
    },
    "image_card": {
        "group": "architecture", "label": "真实图片 / 界面截图 / 架构图证卡（单图带图注）",
        "purpose": "以一等积木形式嵌入单张真实摄影、产品实机界面、官方架构图或 Logo（.jpg/.png/.webp），自动继承 tokens.shape.cardRadius 边框与精确测高，避免手写底层 layout AST",
        "relations": ["image-evidence", "screenshot", "photo", "diagram", "visual-proof"],
        "required": ["path"], "optional": ["heading", "caption", "height", "aspect_ratio", "fit", "alt", "bordered", "padding"],
        "compiler": _b_image_card,
        "example": {"id": "img1", "block": "image_card", "path": "inputs/assets/demo_ui.png", "height": 220, "fit": "contain", "caption": "官方实机界面图证（L2）"},
    },
    "image_gallery": {
        "group": "architecture", "label": "真实图证拼版 / 实拍照片条（2–6 图自动分栏）",
        "purpose": "横向并排或网格排布 2–6 张真实产线实拍、AIGC 商业成片帧、软件界面截图或官方 Logo 徽章，支持与下方 custom_svg / 表格安全上下堆叠且绝不挤压下栏高度",
        "relations": ["image-gallery", "photo-strip", "case-evidence", "visual-proof"],
        "required": ["items"], "optional": ["heading", "columns", "height", "gap", "fit", "bordered", "images"],
        "compiler": _b_image_gallery,
        "example": {"id": "gal1", "block": "image_gallery", "height": 110, "fit": "cover", "items": [{"path": "inputs/assets/case_a.jpg", "caption": "外部标杆甲官方产线实拍"}, {"path": "inputs/assets/case_b.jpg", "caption": "外部标杆乙智能质检实拍"}]},
    },
    "annotated_figure": {
        "group": "architecture", "label": "主图 / 示意图 + 侧栏标注",
        "purpose": "左侧承载 canvas_svg / 68 种 chart.* / 图片，右侧结构化解读关键结论",
        "relations": ["image-and-explanation", "annotated-figure", "architecture"],
        "required": ["figure"], "optional": ["heading", "aspect_ratio", "annotations_heading", "annotations", "ratios"],
        "compiler": _b_annotated_figure,
        "example": {"id": "afig", "block": "annotated_figure", "heading": "核心流程与瓶颈定位", "figure": {"type": "canvas_svg", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 220'><rect x='16' y='60' width='120' height='80' rx='10' fill='#333F48'/><icon name='clock' cx='76' cy='82' size='18' color='#FFFFFF'/><text x='76' y='112' font-size='16' font-weight='700' fill='#FFFFFF' text-anchor='middle' dominant-baseline='middle'>夜班处置</text><path d='M 144 100 H 192 M 184 93 L 192 100 L 184 107' fill='none' stroke='#A6BBC8' stroke-width='3'/><rect x='200' y='60' width='120' height='80' rx='10' fill='#CB333B'/><icon name='warning' cx='260' cy='82' size='18' color='#FFFFFF'/><text x='260' y='112' font-size='16' font-weight='700' fill='#FFFFFF' text-anchor='middle' dominant-baseline='middle'>记录断层</text><path d='M 328 100 H 376 M 368 93 L 376 100 L 368 107' fill='none' stroke='#A6BBC8' stroke-width='3'/><rect x='384' y='60' width='80' height='80' rx='10' fill='#0077C8'/><icon name='sync' cx='424' cy='82' size='18' color='#FFFFFF'/><text x='424' y='112' font-size='16' font-weight='700' fill='#FFFFFF' text-anchor='middle' dominant-baseline='middle'>重录</text></svg>"}, "annotations_heading": "关键洞察", "annotations": [{"label": "断点", "text": "夜班临时恢复下班前补录，白班接手不可见"}, {"label": "动作", "text": "先零成本打通跨班记录，再核真实复发"}]},
    },
    "custom_svg": {
        "group": "architecture", "label": "手画原生可编辑 SVG / 双流无损插画（支持渐变与 <icon/> 宏）",
        "purpose": "物理设备拓扑、空间隐喻、概念原画或定制混合图示直写 SVG：diagram 轨转 PowerPoint 原生可编辑形状组（含原生渐变），illustration 轨走双流 svgBlip 无损矢量",
        "relations": ["custom-diagram", "spatial-metaphor", "physical-schematic", "illustration", "architecture", "diagram"],
        "required": [], "optional": ["svg", "svg_path", "role", "fit", "align", "render_mode", "clip_rx", "opacity", "heading", "caption", "aspect_ratio", "height", "min_text_pt", "fallback", "strict_shape_bounds", "alt"],
        "compiler": _b_custom_svg,
        "example": {"id": "csvg", "block": "custom_svg", "heading": "旧 PLC 物理旁路网关验证拓扑（不中断主产线）", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 960 250'><rect x='20' y='52' width='220' height='126' rx='8' fill='#F4F6F8' stroke='#333F48' stroke-width='1.5'/><icon name='router' cx='130' cy='86' size='24' color='#333F48' badge-fill='#FFFFFF' badge-pad='6'/><text x='130' y='132' font-size='16' font-weight='700' fill='#333F48' text-anchor='middle'>旧产线 PLC 集群</text><text x='130' y='156' font-size='13' fill='#5A6772' text-anchor='middle'>2 台协议封闭 · 严禁停机</text><line x1='240' y1='115' x2='364' y2='115' stroke='#0077C8' stroke-width='2.5'/><polygon points='372,115 362,109 362,121' fill='#0077C8'/><text x='306' y='100' font-size='13' font-weight='700' fill='#0077C8' text-anchor='middle'>只读串口镜像</text><rect x='374' y='34' width='230' height='162' rx='8' fill='#EBF5FC' stroke='#0077C8' stroke-width='2'/><icon name='shield' cx='489' cy='74' size='26' color='#0077C8' badge-fill='#FFFFFF' badge-pad='7'/><text x='489' y='124' font-size='16' font-weight='700' fill='#0077C8' text-anchor='middle'>旁路验证网关（25 万）</text><text x='489' y='150' font-size='13' fill='#333F48' text-anchor='middle'>单向解析 · 零反控风险</text><text x='489' y='174' font-size='13' font-weight='700' fill='#0077C8' text-anchor='middle'>10 日内完成 40 点位采验</text><line x1='604' y1='115' x2='718' y2='115' stroke='#333F48' stroke-width='2.5'/><polygon points='726,115 716,109 716,121' fill='#333F48'/><rect x='728' y='52' width='212' height='126' rx='8' fill='#333F48'/><icon name='server' cx='834' cy='86' size='24' color='#FFFFFF'/><text x='834' y='132' font-size='16' font-weight='700' fill='#FFFFFF' text-anchor='middle'>集团数据中台</text><text x='834' y='156' font-size='13' fill='#D5E0E8' text-anchor='middle'>过关后放行 120 万整线</text></svg>", "caption": "注：采用 htr-svg-editable-0.2 原生矢量形状组与 <icon/> 宏，导出 PPTX 后每个框线、文字与图标均可独立编辑。"},
    },
    "status_track": {
        "group": "activity", "label": "状态轨道（论证主图示）",
        "purpose": "按顺序排布 3–10 个事项的完成、推进与风险状态，自动分组计数，可挂风险标注与汇总数字。计划节点用 group_labels 明示计划口径",
        "relations": ["status-distribution", "progress", "diagram"],
        "required": ["items"], "optional": ["heading", "unit", "group_labels", "callout", "summary", "canvas_width", "alt"],
        "compiler": _diagram_block("status_track"),
        "example": {"id": "track", "block": "status_track", "items": [{"label": "编码规范冻结", "status": "done"}, {"label": "主库建模", "status": "done"}, {"label": "华北清洗", "status": "done"}, {"label": "华中数据核对", "status": "active", "note": "80%"}, {"label": "接口联调准备", "status": "active"}, {"label": "华东客户去重", "status": "risk"}], "callout": {"title": "华东客户去重滞后 9 天", "lines": ["原因：合并口径未确认", "影响：下周三 ERP 割接"]}, "summary": {"value": "5 / 6", "label": "事项处于受控状态"}},
    },
    "fork_paths": {
        "group": "diagram", "label": "因果分岔图（论证主图示）",
        "purpose": "现状 → 症结 → 2–3 条处理路径 → 各自结果，用于“若不处理会怎样、建议怎么办”的论证",
        "relations": ["cause-effect", "alternatives", "diagram"],
        "required": ["source", "paths"], "optional": ["heading", "cause", "headers", "variant", "pivot_title", "canvas_width", "alt"],
        "compiler": _diagram_block("fork_paths"),
        "example": {"id": "fork", "block": "fork_paths", "headers": ["现状", "症结", "处理路径", "结果"], "source": {"label": "华东区重复客户记录", "value": 1840, "unit": "条", "detail": ["同一集团多开票主体", "与历史改名主体混存"]}, "cause": {"title": "合并口径未确认", "note": "已滞后 9 天"}, "paths": [{"title": "路径 A｜维持现状", "tone": "risk", "points": ["等待销售确认口径", "重复记录原样入库"], "outcome": "开票、应收账龄统计失真"}, {"title": "路径 B｜执行默认规则", "tone": "recommend", "tag": "建议", "points": ["近 12 个月开票主体并表", "休眠主体只读归档", "例外客户走白名单"], "outcome": "不阻塞下周三 ERP 割接"}]},
    },
    "interval_timeline": {
        "group": "activity", "label": "真实间隔时间轴（论证主图示）",
        "purpose": "按真实日期或天数偏移排布 2–8 个节点，间距反映实际时间长短，标注时点、动作与责任方",
        "relations": ["ordered-time-baseline", "timeline", "diagram"],
        "required": ["events"], "optional": ["heading", "spacing", "orientation", "canvas_width", "alt"],
        "compiler": _diagram_block("interval_timeline"),
        "example": {"id": "tline", "block": "interval_timeline", "events": [{"offset": 0, "label": "本周四 17:00 前", "action": "确定默认合并规则", "owner": "项目赞助人", "emphasis": True}, {"offset": 1, "label": "周五上午前", "action": "提交例外清单", "owner": "销售大区"}, {"offset": 6, "label": "下周三", "action": "执行 ERP 割接", "owner": "项目组"}]},
    },
    "composition_bar": {
        "group": "roadmap", "label": "构成条（论证主图示）",
        "purpose": "一个整体的 2–6 个组成部分及数值与占比，部分之和严格校验等于合计",
        "relations": ["part-to-whole", "composition", "diagram"],
        "required": ["parts"], "optional": ["heading", "total", "unit", "total_label", "show_total", "canvas_width", "alt"],
        "compiler": _diagram_block("composition_bar"),
        "example": {"id": "comp", "block": "composition_bar", "unit": " 万元", "total": 480, "parts": [{"label": "边缘网关", "value": 160}, {"label": "协议改造", "value": 145}, {"label": "实施联调", "value": 110}, {"label": "备用金", "value": 65, "tone": "focus"}]},
    },
    "process_flow": {
        "group": "diagram", "label": "流程图（含判断菱形与分支）",
        "purpose": "以标准起止节点、处理步骤、条件判断菱形与主干/异常分支箭头表达端到端业务或审批流程",
        "relations": ["ordered-sequence-or-cycle", "flowchart", "diagram"],
        "required": ["nodes"], "optional": ["heading", "edges", "canvas_width", "alt"],
        "compiler": _diagram_block("process_flow"),
        "example": {"id": "pflow", "block": "process_flow", "nodes": [{"id": "s", "kind": "start", "label": "单据接入"}, {"id": "d1", "kind": "step", "label": "去重哈希", "note": "拦截重复推送"}, {"id": "chk", "kind": "decision", "label": "双口径一致？", "tone": "focus"}, {"id": "ok", "kind": "end", "label": "自动放款"}, {"id": "frz", "kind": "step", "lane": 1, "col": 2, "label": "冻结转财务复核", "tone": "risk", "note": "留白名单特批痕"}], "edges": [{"from": "s", "to": "d1"}, {"from": "d1", "to": "chk"}, {"from": "chk", "to": "ok", "label": "通过", "tone": "focus"}, {"from": "chk", "to": "frz", "label": "异常", "tone": "risk"}]},
    },
    "swimlane_flow": {
        "group": "diagram", "label": "弹性跨部门泳道图（2–8 阶段 × 2–7 泳道 · 横/纵变式）",
        "purpose": "2–8 阶段 × 2–7 泳道（含 6×5）弹性排布，支持横/纵双变式与泳道节点图标",
        "relations": ["swimlane", "cross-functional", "diagram"],
        "required": ["stages", "lanes", "nodes"], "optional": ["heading", "edges", "corner_label", "group_header", "lane_header", "system_strip", "orientation", "auto_icons", "canvas_width", "alt"],
        "compiler": _diagram_block("swimlane_flow"),
        "example": {"id": "swlane", "block": "swimlane_flow", "stages": ["需求确认", "开发联调", "割接上线"], "lanes": [{"id": "biz", "label": "业务部门", "icon": "briefcase"}, {"id": "pm", "label": "项目组", "icon": "target"}, {"id": "it", "label": "IT 架构", "icon": "server"}], "nodes": [{"id": "n1", "lane": "biz", "stage": 0, "label": "确认合并口径", "tone": "risk", "icon": "warning"}, {"id": "n2", "lane": "pm", "stage": 0, "label": "冻结规则方案", "tone": "focus", "icon": "gavel"}, {"id": "n3", "lane": "it", "stage": 1, "label": "清洗脚本压测", "icon": "cpu"}, {"id": "n4", "lane": "pm", "stage": 2, "label": "按期执行 ERP 割接", "tone": "focus", "icon": "cloud-up"}], "edges": [{"from": "n1", "to": "n2", "label": "输入"}, {"from": "n2", "to": "n3"}, {"from": "n3", "to": "n4", "label": "验通"}], "system_strip": {"title": "承载系统", "subtitle": "IT 载体", "items": [{"title": "ERP / MDM 主库", "start_stage": 0, "end_stage": 2}]}},
    },
    "step_sequence": {
        "group": "diagram", "label": "弹性步序图（2–10 步 · 自动单行/S 形双行 + 图标）",
        "purpose": "支持 2–10 编号执行卡（6–10 步自动切换 S 形双行变式）、语义图标（常用合法 icon: check, book, lock, server, shield, clock, users, cpu, bulb, target, database, warning, cloud-up）、交付要点与责任闸门底条",
        "relations": ["ordered-sequence-or-cycle", "steps", "playbook", "diagram"],
        "required": ["steps"], "optional": ["heading", "variant", "canvas_width", "compact", "max_height", "alt"],
        "compiler": _diagram_block("step_sequence"),
        "example": {"id": "sseq", "block": "step_sequence", "steps": [{"title": "口径冻结", "icon": "lock", "items": ["锁定近12月开票主体", "休眠壳转只读归档"], "owner": "项目赞助人", "gate": "周四 17:00"}, {"title": "白名单报备", "icon": "warning", "tone": "risk", "items": ["例外多主体上限 ≤15%", "大区提交签字清单"], "owner": "销售大区", "gate": "周五 12:00"}, {"title": "脚本全量压测", "icon": "cpu", "tone": "focus", "items": ["沙箱模拟 4,200 户并表", "校验应收账龄零偏差"], "owner": "IT 架构组", "gate": "下周一"}, {"title": "ERP 正式割接", "icon": "cloud-up", "items": ["切入前置校验规则", "双轨审计日志留痕"], "owner": "项目组", "gate": "下周三"}]},
    },
    "sequence_diagram": {
        "group": "diagram", "label": "弹性时序图（2–7 生命线 × 2–14 消息 + 图标）",
        "purpose": "2–7 条生命线 + 参与者图标、同步实线请求与虚线异步回调呈现跨系统交互时序",
        "relations": ["sequence", "interaction", "uml", "diagram"],
        "required": ["participants", "messages"], "optional": ["phases", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("sequence_diagram"),
        "example": {"id": "seqd", "block": "sequence_diagram", "participants": [{"id": "erp", "label": "业务系统", "role": "发起方", "icon": "device-pc"}, {"id": "rule", "label": "前置规则引擎", "role": "校验核", "tone": "focus", "icon": "shield"}, {"id": "mdm", "label": "客户主库", "role": "权威源", "icon": "server"}, {"id": "fin", "label": "财务复核台", "role": "异常兜底", "icon": "receipt"}], "messages": [{"from": "erp", "to": "rule", "label": "推送结算单与开票抬头"}, {"from": "rule", "to": "mdm", "label": "查询一码通与近12月主体"}, {"from": "mdm", "to": "rule", "label": "返回匹配结果/重名标记", "kind": "return"}, {"from": "rule", "to": "rule", "label": "哈希去重 + 规则判定", "kind": "self", "tone": "focus"}, {"from": "rule", "to": "fin", "label": "异常单自动冻结转复核", "tone": "risk"}, {"from": "fin", "to": "erp", "label": "白名单特批回执放行", "kind": "return"}]},
    },
    "fishbone_cause": {
        "group": "diagram", "label": "鱼骨根因分析图（Ishikawa 多维归因）",
        "purpose": "以 4–6 根主骨分类与细分子因汇向右侧核心问题鱼头，突出首要根因主骨",
        "relations": ["root-cause", "fishbone", "ishikawa", "diagram"],
        "required": ["effect", "bones"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("fishbone_cause"),
        "example": {"id": "fish", "block": "fishbone_cause", "effect": {"label": "首批割接覆盖率低", "metric": "仅 36.2%", "tone": "risk"}, "bones": [{"category": "口径与规则", "tone": "risk", "causes": ["缺默认并表规则", "例外边界未设上限", "休眠壳未剥离"]}, {"category": "组织与协同", "causes": ["大区逐户发函慢", "缺截止死线约束"]}, {"category": "主数据质量", "causes": ["历史改名未归并", "同集团多开票抬头"]}, {"category": "系统与工具", "causes": ["无批量预检工具", "人工复核缺留痕"]}]},
    },
    "gantt_roadmap": {
        "group": "activity", "label": "进阶甘特路线图（基线/延期/里程碑/今日线）",
        "purpose": "双层真实日历刻度甘特图，支持任务分组、进度条、基线延期红段、钻石里程碑、基准日竖线与依赖箭头",
        "relations": ["inclusive-date-duration", "schedule-gantt", "diagram"],
        "required": ["start", "end", "tasks"], "optional": ["heading", "status_date", "status_label", "milestones", "dependencies", "task_header", "owner_header", "milestone_header", "canvas_width", "alt"],
        "compiler": _diagram_block("gantt_roadmap"),
        "example": {"id": "groad", "block": "gantt_roadmap", "start": "2026-01-01", "end": "2026-06-30", "status_date": "2026-03-20", "tasks": [{"id": "t1", "group": "一期：基础治理", "name": "编码规范与主库建模", "start": "2026-01-05", "end": "2026-02-20", "progress": 100, "owner": "架构组"}, {"id": "t2", "group": "一期：基础治理", "name": "华东历史客户去重", "start": "2026-02-15", "end": "2026-04-05", "baseline_end": "2026-03-20", "owner": "销售大区"}, {"id": "t3", "group": "二期：割接上线", "name": "全量接口联调压测", "start": "2026-04-06", "end": "2026-05-20", "progress": 30, "owner": "IT 组", "tone": "focus"}, {"id": "t4", "group": "二期：割接上线", "name": "ERP 正式割接上线", "milestone": True, "date": "2026-06-05", "owner": "项目组"}], "milestones": [{"date": "2026-02-20", "label": "规范冻结"}, {"date": "2026-04-05", "label": "华东口径收口", "tone": "risk"}, {"date": "2026-06-05", "label": "ERP 割接"}], "dependencies": [{"from": "t2", "to": "t3"}, {"from": "t3", "to": "t4"}]},
    },
    "template_design": {
        "group": "budget", "label": "精选页面模板桥（19 套非重叠版式）",
        "purpose": "原地调用封面、目录、章节页、图文、多列等 19 套非重叠页面模板（自动测排并继承当前配色）",
        "relations": ["template-design", "bridge", "architecture"],
        "required": ["design", "content"], "optional": ["heading", "config", "include_heading"],
        "compiler": _b_template_design,
        "example": {"id": "tdbr", "block": "template_design", "design": "design.parallel/columns-3", "include_heading": False, "content": {"title": "三项收口保障", "items": [{"title": "口径治理", "body": "近 12 个月开票主体并表，休眠主体只读归档"}, {"title": "系统联调", "body": "清洗脚本压测已收口，接口联调按期推进"}, {"title": "例外兜底", "body": "销售大区周五上午前提交清单走白名单"}]}},
    },
    "house_pillars": {
        "group": "topology", "label": "弹性战略屋（屋顶 + 2–6 支柱 + 地基 + 侧栏 + 图标）",
        "purpose": "呈现总目标（屋顶）、核心支柱（2–6 列 + 语义图标）、共享地基与可选跨层侧栏",
        "relations": ["mission-pillars-foundation", "strategy", "topology"],
        "required": ["roof", "pillars", "foundation"], "optional": ["variant", "heading", "beam", "side_rail", "canvas_width", "alt"],
        "compiler": _diagram_block("house_pillars"),
        "example": {"id": "house", "block": "house_pillars", "roof": {"title": "三年供应链降本增效总目标", "subtitle": "履约准时率 ≥ 98% · 错扣率归零"}, "beam": {"title": "统一数据标准 · 规则前置拦截 · 异常分级处置"}, "pillars": [{"title": "主数据统一", "icon": "server", "items": ["客户/供应商一码通", "历史重名自动归并"]}, {"title": "风控前置校验", "icon": "shield", "highlight": True, "items": ["去重哈希拦重推", "双口径比对自动冻结"]}, {"title": "结算敏捷处置", "icon": "card", "items": ["异常单定向路由财务", "特批白名单全留痕"]}], "foundation": {"title": "基础设施与系统支撑", "items": ["统一主库", "规则引擎", "审计日志", "权限体系"]}, "side_rail": {"title": "跨层治理", "items": ["数据口径委员会", "季度内审抽查", "SLA 考核机制"]}},
    },
    "architecture_frame": {
        "group": "architecture", "label": "弹性分层架构框架图（2–7 层 + 贯穿竖栏 + 图标）",
        "purpose": "2–7 层技术/业务框架，支持层内子域分组、语义图标、层间箭头与左右贯穿竖栏",
        "relations": ["ordered-layers", "framework", "topology"],
        "required": ["layers"], "optional": ["heading", "left_rail", "right_rail", "flow_arrows", "arrow_direction", "canvas_width", "alt"],
        "compiler": _diagram_block("architecture_frame"),
        "example": {"id": "aframe", "block": "architecture_frame", "left_rail": {"title": "安全合规", "items": ["权限隔离", "审计留痕", "脱敏传输"]}, "right_rail": {"title": "监控运维", "items": ["实时告警", "链路追踪", "容灾切换"]}, "layers": [{"name": "接入与展示层", "icon": "device-pc", "modules": ["业务审批门户", "区域财务复核台", "高管看板"]}, {"name": "核心引擎层", "icon": "cpu", "tone": "focus", "groups": [{"title": "实时校验域", "modules": ["去重哈希", "规则比对"]}, {"title": "风控处置域", "modules": ["自动冻结", "白名单路由"]}]}, {"name": "基础数据层", "icon": "server", "modules": ["客户主数据", "合同基准库", "ERP 结算明细"]}]},
    },
    "org_chart": {
        "group": "architecture", "label": "弹性组织架构图（2–6 执行组 + 虚线协同 + 图标）",
        "purpose": "呈现顶层决策主体、左右虚线监督/审计顾问与 2–6 个执行工作组的权责汇报边界",
        "relations": ["org-chart", "governance", "hierarchy", "topology"],
        "required": ["root", "groups"], "optional": ["advisors", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("org_chart"),
        "example": {"id": "orgc", "block": "org_chart", "root": {"title": "ERP 割接专项指挥部", "role": "决策层", "owner": "项目赞助人"}, "advisors": [{"title": "财务内审与风控", "role": "虚线合规把关", "side": "right"}], "groups": [{"title": "主数据口径组", "icon": "id-card", "owner": "业务总监", "headcount": "6人", "tone": "focus", "items": ["锁定默认并表规则", "审定白名单上限"]}, {"title": "IT 架构与压测组", "icon": "server", "owner": "系统架构师", "headcount": "8人", "items": ["规则引擎前置部署", "沙箱全量接口压测"]}, {"title": "大区推广落地组", "icon": "globe", "owner": "华东/华南负责人", "headcount": "5人", "items": ["报备 15% 例外清单", "割接首周驻点核对"]}]},
    },
    "mind_map": {
        "group": "architecture", "label": "弹性思维导图（3–8 枝 · 双翼/右展双变式 + 图标）",
        "purpose": "支持 3–8 条主干枝、双翼平衡（balanced）与单侧右展（right）两种形态及节点图标",
        "relations": ["mind-map", "radial", "issue-tree", "topology"],
        "required": ["center", "branches"], "optional": ["variant", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("mind_map"),
        "example": {"id": "mmap", "block": "mind_map", "center": {"title": "割接零挂账治理", "subtitle": "四项举措", "icon": "target"}, "branches": [{"label": "口径收敛", "icon": "merge", "side": "left", "tone": "focus", "items": ["近12月主体默认并表", "例外白名单上限 15%", "休眠壳自动归档"]}, {"label": "风控拦截", "icon": "shield", "side": "left", "items": ["去重哈希拦重推", "双口径差异冻结"]}, {"label": "系统压测", "icon": "cpu", "side": "right", "items": ["4,200 户沙箱演练", "账龄零偏差验收"]}, {"label": "组织兜底", "icon": "team", "side": "right", "tone": "risk", "items": ["周四锁定拍板", "华东大区驻点复核"]}]},
    },
    "tree_diagram": {
        "group": "topology", "label": "树状图（组织治理树 / MECE 拆解树）",
        "purpose": "支持自上而下（top_down）与左到右（left_right）组织/MECE 拆解树",
        "relations": ["rooted-tree", "hierarchy", "topology"],
        "required": ["root"], "optional": ["heading", "direction", "canvas_width", "alt"],
        "compiler": _diagram_block("tree_diagram"),
        "example": {"id": "tree", "block": "tree_diagram", "direction": "top_down", "root": {"label": "年省停机损失 215 万元", "subtitle": "仅按 6 条主力产线测算", "children": [{"label": "排查耗时压缩", "children": [{"label": "采集自动化"}, {"label": "告警精准定位"}]}, {"label": "备件响应提速", "children": [{"label": "关键件前置备库"}, {"label": "维修派单联动"}]}, {"label": "旧设备风险隔离", "tone": "risk", "children": [{"label": "2 台旧 PLC 抓包"}, {"label": "25 万旁路兜底"}]}]}},
    },
    "decision_tree": {
        "group": "topology", "label": "二叉树 / 是非条件决策树",
        "purpose": "二元判断节点配明确“是/否”分支与结论叶节点，用于准入与条件立项",
        "relations": ["binary-decision", "decision-tree", "topology"],
        "required": ["root"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("decision_tree"),
        "example": {"id": "btree", "block": "decision_tree", "root": {"question": "旧 PLC 能否直接抓包解析？", "yes": {"question": "停机测试是否零误报？", "yes": {"outcome": "按直连方案放行 450 万", "detail": "65 万备用金全额保留", "tone": "recommend"}, "no": {"outcome": "限期 5 日调参复测", "detail": "未过关前暂锁 450 万"}}, "no": {"question": "25 万硬件旁路是否验证通过？", "yes": {"outcome": "启用旁路并放行 450 万", "detail": "65 万备用金兜底后余 40 万", "tone": "recommend"}, "no": {"outcome": "暂停二期大额放款", "detail": "仅核销首期 30 万验证费", "tone": "risk"}}}},
    },
    "pyramid_tiers": {
        "group": "topology", "label": "金字塔层级图（3–5 层支撑与分级模型）",
        "purpose": "左侧分层金字塔梯形 + 右侧引线指标/动作卡，表达客户分层、能力成熟度或目标支撑层次",
        "relations": ["pyramid", "hierarchy", "tiers", "topology"],
        "required": ["tiers"], "optional": ["direction", "order", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("pyramid_tiers"),
        "example": {"id": "pyrm", "block": "pyramid_tiers", "tiers": [{"label": "战略直营大客户", "metric": "180 家 · 占营收 42%", "detail": "专属客户经理 + 独立白名单兜底", "tone": "focus"}, {"label": "主力活跃开票户", "metric": "2,680 家 · 占营收 51%", "detail": "全面启用近 12 月默认并表与自动拦截"}, {"label": "长尾代理及散户", "metric": "1,340 家 · 占营收 7%", "detail": "休眠壳只读归档，降低核验维护成本"}]},
    },
    "onion_layers": {
        "group": "topology", "label": "同心圆 / 洋葱圈层图（核心→外延渗透）",
        "purpose": "以 3–4 层嵌套同心圆与右侧引线卡表达 TAM/SAM/SOM 或核心护城河",
        "relations": ["concentric", "onion", "tam-sam-som", "topology"],
        "required": ["layers"], "optional": ["heading", "variant", "canvas_width", "alt"],
        "compiler": _diagram_block("onion_layers"),
        "example": {"id": "onio", "block": "onion_layers", "layers": [{"label": "外圈 · 全部存量客盘", "metric": "4,200 家", "detail": "含 3 个直营与 2 个代理大区全量历史记录"}, {"label": "中圈 · 有效开票主体", "metric": "2,860 家", "detail": "剥离 1,340 家休眠壳后需纳入主库治理"}, {"label": "一期核心盘", "metric": "3,100+ 家", "detail": "默认并表先行落地，确保下周三准时割接", "tone": "focus"}]},
    },
    "cycle_loop": {
        "group": "topology", "label": "循环飞轮图（3–8 阶段顺时针环 / 四角高管卡片飞轮）",
        "purpose": "中心主题配顺时针圆环箭头与外挂说明卡；四阶段高管举措强烈推荐 variant='executive_cards'（四角深色顶栏编号卡 + 右上角胶囊标签 + 短虚线辐条 + 中心深色核与顺时针蓝弧轨道）",
        "relations": ["ordered-sequence-or-cycle", "cycle", "topology"],
        "required": ["center", "stages"], "optional": ["heading", "variant", "canvas_width", "compact", "max_height", "alt"],
        "compiler": _diagram_block("cycle_loop"),
        "example": {"id": "cycle", "block": "cycle_loop", "variant": "executive_cards", "center": {"title": "数据质量治理", "subtitle": "持续演进机制"}, "stages": [{"badge": "01", "title": "标准冻结", "tag": "立规矩", "detail": "明确主数据编码与字段口径", "tone": "focus"}, {"badge": "02", "title": "清洗入库", "tag": "清存量", "detail": "消除历史重名与冗余主体"}, {"badge": "03", "title": "规则拦截", "tag": "控增量", "detail": "放款与开票前自动比对异常"}, {"badge": "04", "title": "审计复核", "tag": "固实效", "detail": "定期抽查并回灌新规则"}]},
    },
    "quadrant_matrix": {
        "group": "roadmap", "label": "2×2 决策象限图（连续双轴坐标定位）",
        "purpose": "带箭头 X/Y 双轴与四象限标示，按真实 0–100 坐标定位优先级与风险分布",
        "relations": ["quadrant", "matrix", "topology"],
        "required": ["x_axis", "y_axis", "items"], "optional": ["heading", "quadrants", "focus_quadrant", "canvas_width", "alt"],
        "compiler": _diagram_block("quadrant_matrix"),
        "example": {"id": "quad", "block": "quadrant_matrix", "x_axis": {"label": "实施可行性", "low": "改造复杂", "high": "4 周可落地"}, "y_axis": {"label": "降损价值", "low": "影响较小", "high": "覆盖高发挂账"}, "quadrants": {"top_left": "二期攻关", "top_right": "一期优先落地", "bottom_left": "暂缓观察", "bottom_right": "顺手优化"}, "focus_quadrant": "top_right", "items": [{"label": "3 个直营大区校验", "x": 82, "y": 86, "tone": "focus", "size": "lg"}, {"label": "去重哈希拦截", "x": 88, "y": 64, "tone": "focus"}, {"label": "2 个代理商 ERP 改造", "x": 28, "y": 72}, {"label": "线下阴阳合同抽查", "x": 22, "y": 38, "tone": "risk"}, {"label": "历史单据归档", "x": 74, "y": 26}]},
    },
    "value_matrix": {
        "group": "roadmap", "label": "弹性战略方格矩阵（2×2 至 5×5 任意网格）",
        "purpose": "支持 2×2 SWOT、3×3 九宫格、4×4/5×5 风险热力与能力矩阵（单元格可带语义图标）",
        "relations": ["swot", "nine-box", "matrix", "topology"],
        "required": ["rows", "cols", "cells"], "optional": ["x_axis", "y_axis", "heading", "variant", "core_title", "core_subtitle", "canvas_width", "alt"],
        "compiler": _diagram_block("value_matrix"),
        "example": {"id": "vmat", "block": "value_matrix", "x_axis": "执行紧迫度 / 影响面", "y_axis": "业务优先级", "rows": ["高价值", "常规价值"], "cols": ["即时可控", "需跨部协调"], "cells": [{"row": 0, "col": 0, "title": "速赢主攻区", "icon": "bolt", "tone": "focus", "items": ["近12月默认并表", "休眠壳只读归档"]}, {"row": 0, "col": 1, "title": "关键攻坚区", "icon": "flame", "tone": "risk", "items": ["华东多主体白名单", "旧 PLC 旁路先验"]}, {"row": 1, "col": 0, "title": "顺手标准化", "icon": "gear", "items": ["审计日志字段对齐", "周报自动出表"]}, {"row": 1, "col": 1, "title": "二期排期观察", "icon": "calendar", "items": ["代理商 ERP 直连", "历史单据归档"]}]},
    },
    "workstream_roadmap": {
        "group": "activity", "label": "工作流季度/阶段路线图（条线 × 周期跨列）",
        "purpose": "以工作流条线 × 季度/阶段跨列条、当前期高亮带与阶段闸门表达中长期路线图",
        "relations": ["schedule-gantt", "roadmap", "workstream", "diagram"],
        "required": ["periods", "workstreams"], "optional": ["heading", "current_period", "gates", "stream_header", "gate_header", "canvas_width", "alt"],
        "compiler": _diagram_block("workstream_roadmap"),
        "example": {"id": "wroad", "block": "workstream_roadmap", "periods": ["2026 Q1", "2026 Q2", "2026 Q3", "2026 Q4"], "current_period": 1, "workstreams": [{"name": "主数据治理", "owner": "架构组", "items": [{"label": "编码规范冻结", "start_col": 0, "span": 1}, {"label": "华东客户去重", "start_col": 1, "span": 1, "tone": "risk"}, {"label": "全区常态稽核", "start_col": 2, "span": 2}]}, {"name": "核心引擎改造", "owner": "IT 组", "items": [{"label": "规则引擎开发", "start_col": 0.4, "span": 1.1}, {"label": "全量联调压测", "start_col": 1.5, "span": 1.0, "tone": "focus"}, {"label": "直营大区割接", "start_col": 2.5, "span": 1.5}]}, {"name": "业务推广验收", "owner": "销售大区", "items": [{"label": "例外白名单收敛", "start_col": 1, "span": 1}, {"label": "代理商分批接入", "start_col": 2.2, "span": 1.8}]}], "gates": [{"col": 1, "label": "规范冻结"}, {"col": 2, "label": "华东压测过关", "tone": "risk"}, {"col": 3, "label": "直营全量上线", "tone": "focus"}]},
    },
    "chevron_flow": {
        "group": "activity", "label": "价值链大箭头图（3–6 阶段咬合递进）",
        "purpose": "以首尾咬合水平大箭头呈现端到端价值链或阶段演进，下挂自适应高度的交付卡与指标（支持 compact:true / max_height 紧凑控高）",
        "relations": ["ordered-sequence-or-cycle", "value-chain", "chevron", "diagram"],
        "required": ["stages"], "optional": ["heading", "variant", "canvas_width", "compact", "max_height", "alt"],
        "compiler": _diagram_block("chevron_flow"),
        "example": {"id": "chev", "block": "chevron_flow", "stages": [{"title": "线索受理", "items": ["统一客户一码通", "历史重名自动拦截"], "metric": "准入耗时 ≤ 10m"}, {"title": "规则前置校验", "tone": "focus", "items": ["去重哈希拦重推", "双口径比对自动冻结"], "metric": "错单拦截 ≥ 98%"}, {"title": "财务异常复核", "items": ["异常单定向路由", "白名单特批全留痕"], "metric": "复核时效 ≤ 4h"}, {"title": "自动结算归档", "items": ["ERP 账套直连入账", "凭证与审计日志对齐"], "metric": "月结零挂账"}]},
    },
    "porter_value_chain": {
        "group": "activity", "label": "波特价值链图（支撑活动 + 主链 + 产出）",
        "purpose": "顶横支撑活动 + 底咬合主链 + 右总产出大箭头，剖析价值链降本点",
        "relations": ["porter-value-chain", "value-chain", "strategy", "topology"],
        "required": ["support_activities", "primary_activities"], "optional": ["outcome", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("porter_value_chain"),
        "example": {"id": "pvc", "block": "porter_value_chain", "support_activities": [{"label": "主数据与合规治理", "tone": "focus", "detail": "一码通编码规范 · 白名单特批全留痕"}, {"label": "IT 规则引擎与运维", "detail": "哈希去重前置校验 · 7×24 异常监控"}], "primary_activities": [{"label": "客户准入", "items": ["开票主体核验", "休眠壳剥离"], "metric": "准入≤10m"}, {"label": "订单校验", "tone": "focus", "items": ["双口径自动比对", "错单前置冻结"], "metric": "拦截≥98%"}, {"label": "财务复核", "items": ["异常单定向路由", "4h 限时办结"], "metric": "错账归零"}, {"label": "ERP 结算", "items": ["账套直连入账", "凭证自动对齐"], "metric": "月结零挂账"}], "outcome": {"label": "年化降损", "metric": "215万+", "detail": "月结零挂账", "tone": "focus"}},
    },
    "funnel_flow": {
        "group": "roadmap", "label": "漏斗转化图（比例梯形 + 自动转化率）",
        "purpose": "按数值比例绘制递减漏斗梯形，自动计算步进转化率与总转化，标出最大流失卡点",
        "relations": ["conversion-funnel", "part-to-whole", "diagram"],
        "required": ["stages"], "optional": ["heading", "unit", "show_rates", "overall_label", "canvas_width", "alt"],
        "compiler": _diagram_block("funnel_flow"),
        "example": {"id": "funl", "block": "funnel_flow", "unit": " 家", "overall_label": "端到端准入转化", "stages": [{"label": "存量客户总盘", "value": 4200, "note": "含 3 个直营与 2 个代理大区"}, {"label": "有效开票主体", "value": 2860, "note": "剥离 1,340 家休眠壳主体"}, {"label": "完成一码通核验", "value": 1680, "tone": "risk", "note": "华东重名主体卡住核验"}, {"label": "进入首批 ERP 割接", "value": 1520, "tone": "focus", "note": "其余 160 家走白名单兜底"}]},
    },
    "venn_overlap": {
        "group": "roadmap", "label": "交集维恩图（2–3 集合重叠定位）",
        "purpose": "以 2–3 个半透明叠合圆直观呈现多维约束交集、能力重合区与核心落脚点",
        "relations": ["set-intersection", "venn", "topology"],
        "required": ["sets", "intersection"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("venn_overlap"),
        "example": {"id": "venn", "block": "venn_overlap", "sets": [{"label": "高发挂账区域", "items": ["华东 / 华南直营", "占错单总量 78%"]}, {"label": "系统接口已就绪", "items": ["ERP 主库直连", "4 周内可割接"]}, {"label": "业务规则已冻结", "tone": "focus", "items": ["默认并表口径确认", "白名单兜底清晰"]}], "intersection": {"label": "一期优先落地盘", "detail": "3 个直营大区率先切入", "tone": "focus"}},
    },
    "bridge_gap": {
        "group": "roadmap", "label": "差距弥合桥图（现状 → 鸿沟与举措 → 目标）",
        "purpose": "左现状基线、右目标态、中下方标红核心鸿沟、中上方架设 2–4 项破局举措跨越断层",
        "relations": ["gap-analysis", "bridge", "strategy", "topology"],
        "required": ["current", "target", "levers"], "optional": ["gap", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("bridge_gap"),
        "example": {"id": "bgap", "block": "bridge_gap", "current": {"title": "当前现状", "metric": "36.2%", "metric_label": "首批覆盖 1,520 家", "points": ["华东重名卡核验", "逐户发函超 3 周"]}, "gap": {"label": "核心断层：覆盖率缺口 ~40 pct", "detail": "缺乏默认并表口径与例外上限，单靠人力逐户确认无法在割接前收口"}, "levers": [{"title": "默认并表", "detail": "近12月开票主体先并", "owner": "赞助人", "tone": "focus"}, {"title": "白名单兜底", "detail": "15% 例外转人工复核", "owner": "销售大区"}, {"title": "沙箱压测", "detail": "4,200 户全量验账龄", "owner": "IT 组"}], "target": {"title": "割接目标", "metric": "74%–80%", "metric_label": "测算 3,100+ 家", "points": ["核验缩至 5 工作日", "如期下周三割接"]}},
    },
    "as_is_to_be": {
        "group": "roadmap", "label": "As-Is / To-Be 现状与目标对比演进图（5 变式）",
        "purpose": "呈现现状基线、关键干预动作、前提假设与测算目标；支持 bridge_3col / compact_stack(窄栏可与 decision_ask 同页) / metric_delta_split / dimension_rows / step_bridge 五套变式，可选中性前提边界条（默认不渲染反方栏）",
        "relations": ["as-is-to-be", "hypothesis", "comparison", "diagram"],
        "required": ["as_is", "to_be", "assumptions"], "optional": ["variant", "boundary_strip", "rebuttal", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("as_is_to_be"),
        "example": {"id": "astb", "block": "as_is_to_be", "as_is": {"title": "现状覆盖率", "metric": "36.2%", "metric_label": "1,520 / 4,200 家", "points": ["重名卡核验 1,180 家", "逐户确认超 3 周"]}, "assumptions": {"bridge_label": "方案", "actions_title": "措施", "premises_title": "假设", "actions": ["近12月开票主体并表", "休眠壳只读归档"], "premises": ["85% 默认并表", "例外 ≤15% 周五报备"]}, "to_be": {"title": "目标覆盖率", "tag": "测算", "metric": "74%–80%", "delta": "+38~44 pct", "metric_label": "3,100–3,350 家", "points": ["核验率升至约 88%", "缩至 5 工作日内", "下周三割接"]}, "boundary_strip": {"premise": "并表错账边界", "guardrail": "抽样 85% 改名或休眠，15% 例外白名单复核，不误割接。"}},
    },
    "decision_ask": {
        "group": "roadmap", "label": "分级焦点决策与资源请示卡（P0 主拍板 → P1 配套授权 → 底部协调条）",
        "purpose": "去平权表格化，按重要性分级呈现 P0 首要拍板主焦点卡（含红框不决后果）、P1 配套授权次卡与底部轻量协调条",
        "relations": ["decision-ask", "escalation", "next-steps", "diagram"],
        "required": ["decisions"], "optional": ["supports", "variant", "decision_header", "support_header", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("decision_ask"),
        "example": {"id": "dask", "block": "decision_ask", "decisions": [{"priority": "P0", "category": "口径", "topic": "华东客户并表", "options": ["A 逐户确认延 2 周", "B 默认并表"], "recommendation": "建议 B，例外≤15%", "resource": "大区 2 日内报白名单", "impact": "4/6 压测割接受阻，整体延 2 周", "owner": "项目赞助人", "deadline": "周四 17:00"}, {"priority": "P1", "category": "预算", "topic": "旧 PLC 旁路验证", "recommendation": "先批 25 万，合格再批二期 450 万", "impact": "直接改造有停机风险", "owner": "预算评审会", "deadline": "周五 12:00"}], "supports": [{"blocker": "PLC 缺协议文档延 5 天", "ask": "厂商开放 4h 只读采集", "owner": "采购设备部", "deadline": "周五前"}]},
    },
    "entity_topology": {
        "group": "architecture", "label": "多主体关系拓扑图（2–8 实体 + 嵌套子单元 + 颜色/线型正交连线）",
        "purpose": "以现代投影卡片与颜色+虚实线正交连线呈现跨主体协同、母子公司拆分、系统集成与 AS-IS/TO-BE 关联边界（严禁照搬白板红蓝手绘大圈）",
        "relations": ["entity-network", "relationship", "topology", "architecture"],
        "required": ["nodes"], "optional": ["edges", "title", "status_badge", "header_tone", "legend", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("entity_topology"),
        "example": {"id": "etop", "block": "entity_topology", "title": "跨主体协同拓扑 · 目标态", "status_badge": "双主体分离", "header_tone": "focus", "nodes": [{"id": "hq", "label": "母公司主机厂", "tone": "host", "icon": "building", "col": 1, "row": 0, "children": [{"label": "研发线", "sublabel": "E-line"}, {"label": "成本控", "sublabel": "CE"}]}, {"id": "sub", "label": "独立子公司", "tone": "focus", "subtitle": "独立法人主体 2", "detail": "完成流程与系统解耦", "col": 0, "row": 1}, {"id": "p1", "label": "研发合作方 A", "icon": "briefcase", "subtitle": "联合车型平台", "col": 1, "row": 2}, {"id": "p2", "label": "技术中心 B", "icon": "globe", "subtitle": "全球架构输入", "col": 2, "row": 0}, {"id": "p3", "label": "兄弟合资方 C", "icon": "users", "tone": "muted", "subtitle": "潜在共享范围", "col": 2, "row": 2}], "edges": [{"from": "hq", "to": "p2", "label": "已连通", "tone": "neutral", "style": "solid"}, {"from": "hq", "to": "p1", "label": "已连通", "tone": "neutral", "style": "solid"}, {"from": "hq", "to": "p3", "label": "潜在未连", "tone": "muted", "style": "dashed"}, {"from": "hq", "to": "sub", "label": "确认待建", "tone": "focus", "style": "dashed", "route": "elbow_v"}, {"from": "sub", "to": "p1", "label": "确认待建", "tone": "focus", "style": "dashed", "route": "elbow_v"}]},
    },
    "dimension_compare": {
        "group": "roadmap", "label": "多维多对象对比矩阵（2–5 对象 × 2–7 维度 · 5 点评分与状态胶囊）",
        "purpose": "横向并列多个产品线、主体、运营模式或供应商，按统一维度叠加 5 点视觉评分与语义徽标，一目了然揭示结构差异",
        "relations": ["multi-dimension", "comparison", "benchmark", "matrix"],
        "required": ["entities", "dimensions"], "optional": ["corner_label", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("dimension_compare"),
        "example": {"id": "dcmp", "block": "dimension_compare", "corner_label": "对比维度", "entities": [{"name": "车型线 A", "tag": "合资共创", "subtitle": "本地供应链主导", "icon": "briefcase"}, {"name": "车型线 B", "tag": "全球平台", "subtitle": "集团标准架构", "icon": "globe"}, {"name": "车型线 C", "tag": "独立协同", "subtitle": "跨双主体协同", "icon": "building", "tone": "focus"}], "dimensions": [{"label": "主要合作方", "cells": [{"text": "主机厂研发 + 合作方 A"}, {"text": "主机厂研发 + 技术中心"}, {"tag": "三方协同", "tone": "focus", "text": "主机厂 + 子公司 + 合作方 A"}]}, {"label": "本地化自由度", "cells": [{"score": 5, "text": "完全本地定义"}, {"score": 3, "text": "受全球平台约束"}, {"score": 4, "text": "架构共享、体验定制"}]}, {"label": "双主体拆分影响", "cells": [{"tag": "无直接影响", "tone": "success", "text": "沿用既有单主体通道"}, {"tag": "无影响", "tone": "success", "text": "子公司不参与该平台"}, {"tag": "须建关联接口", "tone": "focus", "text": "全面转关联方协同"}]}]},
    },
    "relationship_matrix": {
        "group": "roadmap", "label": "多事物两两关联 / 依赖映射矩阵（2–6 行 × 2–6 列 · 语义状态胶囊）",
        "purpose": "以行列矩阵清晰标注多主体、多系统或多项目之间的两两关联性质（已连通 / 待建关联 / 内部协作 / 潜在未连），支持对称方阵自反降噪",
        "relations": ["association-matrix", "dependency", "raci", "matrix"],
        "required": ["rows", "columns", "cells"], "optional": ["corner_label", "legend", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("relationship_matrix"),
        "example": {"id": "rmat", "block": "relationship_matrix", "corner_label": "主体 \\ 关联方", "rows": [{"label": "母公司"}, {"label": "子公司", "tone": "focus"}, {"label": "合作方 A"}, {"label": "技术中心 B"}], "columns": ["母公司", "子公司", "合作方 A", "技术中心 B"], "cells": [[{"tone": "self"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"label": "已连通", "tone": "success"}, {"label": "已连通", "tone": "success"}], [{"label": "确认待建", "tone": "focus", "style": "dashed"}, {"tone": "self"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"label": "暂不参与", "tone": "muted", "style": "dashed"}], [{"label": "已连通", "tone": "success"}, {"label": "确认待建", "tone": "focus", "style": "dashed"}, {"tone": "self"}, {"label": "—", "tone": "muted"}], [{"label": "已连通", "tone": "success"}, {"label": "暂不参与", "tone": "muted", "style": "dashed"}, {"label": "—", "tone": "muted"}, {"tone": "self"}]], "legend": [{"label": "已连通", "tone": "success"}, {"label": "确认待建关联", "tone": "focus"}, {"label": "未关联/不参与", "tone": "muted"}]},
    },
    "form_template": {
        "group": "roadmap", "label": "标准申请表 / 审批单模板（原样照搬 · 真实单据样式）",
        "purpose": "以企业审批单/申请表真实单据形态原样承载需直接落地的表单模板（支持双栏/单栏、输入框、复选框、选项条+红标勘误、文本域与审批签核表），严禁把可落地表单硬拆成抽象概念图",
        "relations": ["verbatim-artifact", "application-form", "approval-form", "checklist", "form"],
        "required": ["form_title", "sections"], "optional": ["badge", "icon", "columns", "left_ratio", "footer_note", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("form_template"),
        "example": {"id": "frm", "block": "form_template", "form_title": "AI 点数限额调整申请单", "badge": "可直接配置为飞书审批", "columns": 2, "sections": [{"title": "一、基本信息", "column": "left", "items": [{"kind": "fields", "fields": [{"label": "申请人：", "value": "姓名 / 工号 / 部门", "weight": 1.4}, {"label": "申请日期：", "value": "YYYY-MM-DD", "weight": 1.0}]}, {"kind": "checkboxes", "label": "紧急程度：", "options": [{"label": "普通（3个工作日）"}, {"label": "紧急（24h，须R1审批）", "tone": "risk"}]}]}, {"title": "二、申请类型（单选）", "column": "left", "items": [{"kind": "checkboxes", "options": [{"label": "个人限额提升（豆包工作 / 豆包工作伙伴）"}]}, {"kind": "checkboxes", "options": [{"label": "多维表格 AI 限额提升"}, {"label": "新增 AI 员工"}]}, {"kind": "option_bar", "label": "临时增额：", "options": [{"label": "3,000"}, {"label": "5,000"}, {"label": "10,000点"}], "note": "当月有效次月回收", "note_tone": "focus"}]}, {"title": "三、申请理由（必填）", "column": "right", "items": [{"kind": "textarea", "label": "（1）具体业务场景", "placeholder": "如：客服工单自动分类、销售拜访纪要批量生成", "height": 46}, {"kind": "textarea", "label": "（2）预期收益 / 必要性", "placeholder": "说明带来的效率或业务价值", "height": 46}]}, {"title": "四、审批流程", "column": "right", "items": [{"kind": "table", "headers": ["审批节点", "审批意见"], "col_weights": [0.46, 0.54], "rows": [[{"text": "部门经理 R2", "sub": "紧急须 R1 审批"}, {"checkboxes": [{"label": "同意"}, {"label": "拒绝"}]}], [{"text": "AI 治理组", "bold": True}, {"checkboxes": [{"label": "同意"}, {"label": "调整为__点"}, {"label": "拒绝"}]}]]}]}]},
    },
    "triage_flow": {
        "group": "diagram", "label": "条件分级分流图（2–6 条互斥规则轨：触发情形 → 处置与边界 → 审批收口聚合）",
        "purpose": "以左→右因果箭头直观呈现多类互斥情形的差异化处置与时效边界，并自动将同类审批归口竖向合并收束，一眼区分常规内审与跨部门红线升级（严禁把条件分流硬塞进横评矩阵 dimension_compare）",
        "relations": ["triage", "routing", "classification-rules", "escalation", "if-then"],
        "required": ["tracks"], "optional": ["trigger_header", "action_header", "approver_header", "merge_approvers", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("triage_flow"),
        "example": {"id": "trgf", "block": "triage_flow", "trigger_header": "触发", "action_header": "配额与时效", "approver_header": "审批", "tracks": [{"code": "A", "trigger": "单次活动", "condition": "专项等短期突发需求", "action": "3K / 5K / 10K 加量包", "boundary": "当月有效，次月自动回收", "approver": "AI 治理组", "approver_note": "常规内部审批", "tone": "focus"}, {"code": "B", "trigger": "持续业务增长", "condition": "连续 2 个月用量超 80%", "action": "永久调高个人月配额", "boundary": "待补定期复核", "approver": "AI 治理组"}, {"code": "C", "trigger": "新增 AI 员工", "condition": "新设岗位级自动化代理", "action": "5,000 点/个", "boundary": "须附业务 ROI 说明", "approver": "AI 治理组"}, {"code": "D", "trigger": "企业额度池不足", "condition": "总量触顶需扩容", "action": "采购豆包企业用量套餐", "boundary": "联系客户经理发起采购", "approver": "IT + 财务 + 采购", "approver_note": "三方联审", "tone": "risk"}]},
    },
    "business_capability_map": {
        "group": "architecture", "label": "无屋顶业务能力地图（2–5 能力域 × 嵌套子能力卡 + 可选共享支撑带）",
        "purpose": "以无假屋顶的分组能力容器清晰盘点企业/部门业务能力版图、成熟度短板与本期攻坚焦点，彻底消除无真实地基/屋顶时滥用战略屋 house_pillars 的问题",
        "relations": ["capability-map", "grouping", "containment", "architecture"],
        "required": ["domains"], "optional": ["layout", "shared_enablers", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("business_capability_map"),
        "example": {"id": "bcm", "block": "business_capability_map", "domains": [{"name": "需求与研产协同", "icon": "layers", "capabilities": [{"name": "需求池分级", "detail": "月度价值排序", "status": "已上线"}, {"name": "跨系统排产", "detail": "缺实时反馈", "status": "瓶颈", "tone": "risk"}]}, {"name": "AI 算力与配额治理", "icon": "shield", "tone": "focus", "capabilities": [{"name": "分级限额策略", "detail": "1K/5K/不限量", "status": "已定稿", "tone": "focus"}, {"name": "用量预警审计", "detail": "连2月超80%识别", "status": "建设中"}]}, {"name": "运营与合规审计", "icon": "gavel", "capabilities": [{"name": "审批流统一入口", "detail": "ITSM/飞书二选一", "status": "待拍板"}, {"name": "季末复核回收", "detail": "防永久占池", "status": "规划中"}]}], "shared_enablers": {"title": "共享支撑", "items": [{"name": "统一身份 SSO"}, {"name": "用量审计日志", "tone": "focus"}, {"name": "飞书管理后台"}]}},
    },
    "state_transition": {
        "group": "diagram", "label": "有限状态转换图（3–8 状态节点 · 初始/常规/异常/终态 + 触发/守卫边与回退）",
        "purpose": "精确呈现工单、审批、订单或资产在有限状态机中的流转触发条件、守卫门禁、异常挂起、打回重审与终态收口",
        "relations": ["state-machine", "lifecycle", "transition", "rollback"],
        "required": ["states", "transitions"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("state_transition"),
        "example": {"id": "fsm", "block": "state_transition", "states": [{"id": "draft", "label": "草稿自助核验", "detail": "附用量截图", "kind": "initial"}, {"id": "review", "label": "部门 R2/R1 审", "detail": "3日/24h急件"}, {"id": "gov", "label": "治理组分级审", "detail": "A-D 核定", "tone": "focus"}, {"id": "active", "label": "配置生效", "detail": "次月回收或复核", "kind": "terminal"}], "transitions": [{"from": "draft", "to": "review", "trigger": "提交申请"}, {"from": "review", "to": "gov", "trigger": "核验通过", "tone": "focus"}, {"from": "gov", "to": "active", "trigger": "核发额度", "tone": "focus"}, {"from": "gov", "to": "draft", "trigger": "补充ROI/驳回", "tone": "risk", "style": "dashed"}]},
    },
    "small_multiples": {
        "group": "roadmap", "label": "小倍图同尺度多面板对比（2–6 同刻度微图 · 柱/折线/正负偏差 + IBCS 情景极性）",
        "purpose": "在完全一致的共享 Y 轴尺度与参考基线下并列对比 2–6 个部门/产线/产品走势或正负偏差，避免一图塞爆或跨页割裂，原生支持 IBCS 情景与下降为优极性",
        "relations": ["small-multiples", "uniform-scale-comparison", "deviation", "change-over-time"],
        "required": ["panels"], "optional": ["categories", "kind", "unit", "baseline", "baseline_label", "scenario", "favorable_direction", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("small_multiples"),
        "example": {"id": "smul", "block": "small_multiples", "kind": "bar", "unit": "千点", "categories": ["Q1", "Q2", "Q3", "Q4"], "baseline": 80, "baseline_label": "80%警戒线", "scenario": "actual", "panels": [{"title": "研发中心", "summary": "94%", "tone": "focus", "values": [58, 72, 86, 94]}, {"title": "营销体系", "summary": "68%", "values": [42, 51, 60, 68]}, {"title": "供应链", "summary": "82%", "values": [50, 63, 74, 82]}, {"title": "职能保障", "summary": "45%", "values": [32, 36, 41, 45]}]},
    },
    "raci_matrix": {
        "group": "budget", "label": "RACI 权责分工矩阵（2–6 角色 × 2–8 活动 · 语义色标 + 多表格皮肤）",
        "purpose": "以 R/A/C/I 语义色标圆徽章明确跨部门每项交付物的执行、唯一终责、协同与知会归属，支持全框白底/底线白底/三线表/深头全框等多种表格样式",
        "relations": ["raci", "responsibility-matrix", "governance", "table"],
        "required": ["roles", "tasks"], "optional": ["task_header", "table_style", "style_variant", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("raci_matrix"),
        "example": {"id": "raci", "block": "raci_matrix", "table_style": "full_grid_white", "roles": ["业务部", "IT", "财务", "采购"], "tasks": [{"name": "预算申报与立项", "assignments": ["R", "C", "A", "I"]}, {"name": "技术方案与安全评审", "assignments": ["C", "A", "I", "I"]}, {"name": "供应商比价与签约", "assignments": ["I", "C", "C", "A"]}]},
    },
    "swot_grid": {
        "group": "architecture", "label": "SWOT 战略四宫格（S/W/O/T 语义象限 + 7 种卡片皮肤）",
        "purpose": "将内部优势/短板与外部机会/威胁清晰落入四象限，支持黑框白底、黑底线白底、顶色条白底、浅底去框等多种视觉样式",
        "relations": ["swot", "strategic-assessment", "matrix"],
        "required": ["strengths", "weaknesses", "opportunities", "threats"], "optional": ["style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("swot_grid"),
        "example": {"id": "swot", "block": "swot_grid", "style_variant": "solid_outline_white", "strengths": ["统一平台架构成熟", "核心团队经验足"], "weaknesses": ["跨系统接口割裂", "审批入口不统一"], "opportunities": ["AI提效需求爆发", "企业池统一议价"], "threats": ["算力费用超预算", "敏感数据外泄风险"]},
    },
    "risk_heatmap": {
        "group": "budget", "label": "风险概率×影响热力矩阵（3×3 / 5×5 分级网格 + 气泡落点 + 缓解清单）",
        "purpose": "用二维概率×影响真实坐标热力网格标定高危风险落点，并联动右侧编号缓解措施清单",
        "relations": ["risk-matrix", "heatmap", "governance", "prioritization"],
        "required": ["risks"], "optional": ["grid_size", "x_label", "y_label", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("risk_heatmap"),
        "example": {"id": "rhmap", "block": "risk_heatmap", "grid_size": 5, "risks": [{"id": "R1", "title": "接口延期", "likelihood": 4, "impact": 5, "mitigation": "提前锁定沙盒联调"}, {"id": "R2", "title": "配额超支", "likelihood": 4, "impact": 4, "mitigation": "80%阈值自动告警"}, {"id": "R3", "title": "表单口径漂移", "likelihood": 2, "impact": 3, "mitigation": "统一飞书审批模板"}]},
    },
    "maturity_ladder": {
        "group": "roadmap", "label": "能力成熟度阶梯 L1–L5（3–5 级抬升台阶 + 当前/目标水位标）",
        "purpose": "可视化组织或系统能力从 L1 初始态逐级演进到 L5 优化态的台阶跨度，明确标出当前所处水位与目标水位",
        "relations": ["maturity", "progression", "ladder", "roadmap"],
        "required": ["levels"], "optional": ["style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("maturity_ladder"),
        "example": {"id": "mlad", "block": "maturity_ladder", "style_variant": "top_accent_white", "levels": [{"level": "L1", "title": "手工散点", "detail": "各自申报无口径"}, {"level": "L2", "title": "规范建账", "detail": "分级限额与表单统一", "marker": "current"}, {"level": "L3", "title": "自动预警", "detail": "80%阈值与次月回收", "marker": "target"}, {"level": "L4", "title": "智能调优", "detail": "按ROI动态配额"}]},
    },
    "okr_cascade": {
        "group": "architecture", "label": "OKR / 战略指标拆解树（Objective → 2–4 KR 进度条 → 关键举措）",
        "purpose": "将顶层战略目标垂直拆解为带量化达成进度条的 Key Results 及对应落地举措，清晰呈现目标-指标-动作对齐关系",
        "relations": ["okr", "goal-cascade", "hierarchy", "kpi"],
        "required": ["objective", "key_results"], "optional": ["style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("okr_cascade"),
        "example": {"id": "okr", "block": "okr_cascade", "objective": "Q3 完成企业 AI 配额可控治理并稳定支撑业务提效", "key_results": [{"title": "高算力超额率降至 5% 以内", "progress": 78, "initiatives": ["上线1000点月封顶", "月度用量预警"]}, {"title": "审批平均时长压缩至 2 工作日", "progress": 45, "tone": "risk", "initiatives": ["统一飞书审批入口", "明确R1加急24h通道"]}, {"title": "重点部门 ROI 核验覆盖 100%", "progress": 90, "initiatives": ["新增AI员工附ROI说明", "季末复核回收"]}]},
    },
    "service_blueprint": {
        "group": "topology", "label": "服务蓝图（客户动作 / 互动线 / 前台 / 可见线 / 后台 / 支撑系统）",
        "purpose": "以虚线互动线与可见线清晰切分客户体验旅程、前台触点、后台处置与底层支撑系统，暴露跨层断点",
        "relations": ["service-blueprint", "customer-journey", "process", "cross-layer"],
        "required": ["stages", "layers"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("service_blueprint"),
        "example": {"id": "sbp", "block": "service_blueprint", "stages": ["需求发现", "提交申请", "分级审批", "配置生效"], "layers": {"customer_actions": ["用量触顶自查", "填写申请表单", "等待审批通知", "继续业务调用"], "frontstage": ["自助用量看板", "统一审批门户", "进度消息推送", "额度到账提醒"], "backstage": ["规则口径核验", "部门与治理复核", "IT后台调额", "次月自动回收"], "support_systems": ["飞书用量日志", "审批流引擎", "资产配额控制台", "财务台账系统"]}},
    },
    "vsm_flow": {
        "group": "topology", "label": "精益价值流图 VSM（信息控制流 + 工序箱 + 库存三角 + 锯齿周期线）",
        "purpose": "端到端量化展示信息排程流、各工序加工周期（C/T）、工序间等待库存（I）与底部锯齿形 Lead Time vs Value-Add Time",
        "relations": ["value-stream-map", "lean", "bottleneck", "process"],
        "required": ["steps"], "optional": ["control_hub", "summary", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("vsm_flow"),
        "example": {"id": "vsm", "block": "vsm_flow", "control_hub": "AI 治理与排程控制中心", "summary": "总周期 6.5d | 增值时间 1.2d (VA=18.5%)", "steps": [{"name": "自助核验", "cycle_time": "0.2d", "wait_time": "0.5d", "utilization": "40%"}, {"name": "部门审批", "cycle_time": "0.3d", "wait_time": "2.8d", "utilization": "92%", "bottleneck": True}, {"name": "治理复核", "cycle_time": "0.5d", "wait_time": "1.5d", "utilization": "70%"}, {"name": "后台配置", "cycle_time": "0.2d", "wait_time": "0.5d", "utilization": "35%"}]},
    },
    "kanban_board": {
        "group": "activity", "label": "看板状态列墙（2–5 状态列 · WIP 上限徽章 + 卡片负责人/风险标）",
        "purpose": "以看板状态列直观呈现事项在待办、推进、阻塞、完成间的分布与在制品（WIP）瓶颈，支持多种卡片描边皮肤",
        "relations": ["kanban", "status-board", "wip", "tracking"],
        "required": ["columns"], "optional": ["style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("kanban_board"),
        "example": {"id": "kbn", "block": "kanban_board", "style_variant": "left_accent_white", "columns": [{"title": "待启动", "wip_limit": 4, "cards": [{"title": "制定季末复核细则", "owner": "治理组"}]}, {"title": "进行中", "tone": "focus", "wip_limit": 3, "cards": [{"title": "飞书审批表单配置", "owner": "IT/运维"}, {"title": "用量预警脚本联调", "owner": "数据组"}]}, {"title": "阻塞风险", "tone": "risk", "wip_limit": 2, "cards": [{"title": "统一入口二选一待拍板", "owner": "PMO", "tone": "risk"}]}, {"title": "已完成", "tone": "success", "cards": [{"title": "四类分级限额规则定稿", "owner": "治理组"}]}]},
    },
    "option_cards": {
        "group": "budget", "label": "多方案/档位精选对比卡（2–4 列 · 核心大数 + 勾选特性 + 推荐高亮）",
        "purpose": "将 2–4 套候选方案、采购套餐或预算档位以视觉主次分明的并列对比卡呈现，突出推荐项与关键取舍边界",
        "relations": ["options-compare", "pricing-tiers", "decision", "comparison"],
        "required": ["options"], "optional": ["style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("option_cards"),
        "example": {"id": "opts", "block": "option_cards", "style_variant": "solid_outline_white", "options": [{"title": "方案 A · 现状延用", "headline_value": "300 万/3年", "subtitle": "零改造投入", "features": [{"text": "无需迁移窗口", "included": True}, {"text": "无法解决扩展瓶颈", "included": False}], "verdict": "仅作保底基线"}, {"title": "方案 B · 增量扩容", "headline_value": "290 万/3年", "subtitle": "TCO 最低", "recommended": True, "badge": "推荐方案", "features": [{"text": "兼容现有接口", "included": True}, {"text": "3个月内可上线", "included": True}], "verdict": "综合经济性最优"}, {"title": "方案 C · 推倒重建", "headline_value": "365 万/3年", "subtitle": "需额外收益>25万/年", "features": [{"text": "架构最彻底", "included": True}, {"text": "收益证据尚待核实", "included": False}], "verdict": "待收益实证后再议"}]},
    },
    "pros_cons_balance": {
        "group": "diagram", "label": "利弊权衡 / 收益风险双栏天平（左正向 + 右负向 + 底部决策建议条）",
        "purpose": "将单一重大决策的正向收益/优势与成本约束/风险对称并置权衡，并以底部结论条收口判断",
        "relations": ["pros-cons", "tradeoff", "balance", "decision"],
        "required": ["pros", "cons"], "optional": ["pros_title", "cons_title", "verdict", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("pros_cons_balance"),
        "example": {"id": "pcbal", "block": "pros_cons_balance", "style_variant": "bottom_rule_white", "pros": ["普通员工 1,000 点月封顶立即遏制无序占池", "四类分级清晰，常规审批下沉至部门与治理组"], "cons": ["临时包与永久提额缺乏统一入口（ITSM vs 飞书待定）", "永久提额缺乏定期复核回收机制，存在长期占池隐患"], "verdict": "建议立即启用分级限额，同步拍板统一审批入口并补齐季末复核周期"},
    },
    "organic_split_focus": {
        "group": "diagram", "label": "有机 S 曲线双区聚焦图（左盘面症结 + S 曲线分隔 + 贝塞尔视线牵引直指唯一破局动作）",
        "purpose": "以有机 S 曲线区隔“全局盘面/瓶颈源头”与“唯一破局动作”，用解析切线贝塞尔弧将听众视线强牵引至核心决策落点",
        "relations": ["focus-attention", "organic-divider", "problem-to-action", "curve-narrative"],
        "required": ["context_cards", "action_cards"], "optional": ["context_title", "action_title", "divider_label", "bridge_label", "source_mode", "converge_all", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("organic_split_focus"),
        "example": {"id": "osf", "block": "organic_split_focus", "context_title": "额度使用情况", "action_title": "限额方案", "divider_label": "超额处置", "bridge_label": "优先处理", "context_cards": [{"tag": "常规功能整体受控", "headline": "5 / 6 项按期推进"}, {"tag": "主要瓶颈", "headline": "高算力超额 3.2×", "detail": "无月封顶挤占企业池 68% 额度", "tone": "risk", "focal": True}], "action_cards": [{"title": "每人每月封顶 1,000 点", "bullets": ["临时包（3K/5K/10K）当月有效，次月自动收回", "超额申请按四类分级处理"]}, {"title": "飞书统一审批，季末复核回收周期", "detail": "预计两周内无序消耗下降 45% 以上"}]},
    },
    "milestone_wave": {
        "group": "activity", "label": "波浪形里程碑 / S-Curve 演进图（光滑贝塞尔波浪或 S 曲线 + 上下错位里程碑卡）",
        "purpose": "用光滑波浪或 S-Curve 增长曲线承载 3–6 个演进阶段与里程碑，直观传达爬坡拐点与阶段节奏",
        "relations": ["milestone-wave", "s-curve", "evolution", "roadmap"],
        "required": ["milestones"], "optional": ["variant", "summary", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("milestone_wave"),
        "example": {"id": "msw", "block": "milestone_wave", "variant": "wave", "summary": "Q2 拐点后进入规模化复制，Q4 实现单点成本下降 38%", "milestones": [{"phase": "Q1 筑基", "title": "限额规则上线", "metric": "覆盖 100% 账号"}, {"phase": "Q2 拐点", "title": "飞书审批贯通", "metric": "审批耗时 -60%", "highlight": True}, {"phase": "Q3 扩张", "title": "部门池自治", "metric": "自驱回收率 85%"}, {"phase": "Q4 稳态", "title": "算力精细化经营", "metric": "ROI 达标 2.4×"}]},
    },
    "issue_tree": {
        "group": "diagram", "label": "麦肯锡 MECE 横向议题树（核心主要矛盾 → 2–4 一级拆解 → 右对齐证据/破局动作）",
        "purpose": "严格按 MECE 原则把顶层主要矛盾横向拆解为 2–4 个互斥穷尽分支，并在最右列对齐展示子假设、证据缺口或责任动作",
        "relations": ["mece", "issue-tree", "decomposition", "root-cause"],
        "required": ["root", "branches"], "optional": ["root_col_title", "branch_col_title", "right_col_title", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("issue_tree"),
        "example": {"id": "itree", "block": "issue_tree", "root": {"title": "企业池额度过快耗尽", "subtitle": "单月消耗达基线 3.2×"}, "branches": [{"title": "需求侧 · 无封顶占池", "subtitle": "主矛盾（占 68%）", "highlight": True, "leaves": [{"text": "普通员工高算力缺少月度封顶", "metric": "立即设 1K 上限", "tone": "risk"}, {"text": "临时活动额度未自动回收", "metric": "次月自动清零", "tone": "accent"}]}, {"title": "流程侧 · 入口分裂", "subtitle": "次矛盾（占 22%）", "leaves": [{"text": "ITSM 与飞书审批双轨并存", "metric": "待拍板唯一入口", "tone": "warn"}]}, {"title": "供给侧 · 扩容滞后", "subtitle": "兜底边界（占 10%）", "leaves": [{"text": "企业池触顶需三方联合采购", "metric": "IT+财+采共审"}]}]},
    },
    "bpmn_gateway_flow": {
        "group": "activity", "label": "带菱形网关与 A* 避障回退环的规范 BPMN 流程图（Start/End + XOR/AND 网关 + 回退虚线）",
        "purpose": "以标准 BPMN 符号与实时 A* 避障正交连线呈现带条件网关、跨泳道例外与打回返工闭环的规范业务流程",
        "relations": ["bpmn", "gateway", "process-loop", "routing"],
        "required": ["nodes", "edges"], "optional": ["lane_labels", "flow_style", "style_variant", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("bpmn_gateway_flow"),
        "example": {"id": "bpmn1", "block": "bpmn_gateway_flow", "nodes": [{"id": "s", "kind": "start", "label": "发起申请"}, {"id": "t1", "kind": "task", "label": "自助核验用量", "owner": "申请人"}, {"id": "g1", "kind": "gateway_xor", "label": "材料齐备?"}, {"id": "t2", "kind": "task", "label": "治理组审批", "owner": "AI治理组", "highlight": True}, {"id": "t3", "kind": "task", "label": "三方扩容共审", "owner": "IT+财+采", "lane": 1}, {"id": "e", "kind": "end", "label": "配置生效"}], "edges": [{"from": "s", "to": "t1"}, {"from": "t1", "to": "g1"}, {"from": "g1", "to": "t2", "label": "A/B/C 类"}, {"from": "g1", "to": "t3", "label": "D 类扩容"}, {"from": "t2", "to": "t1", "label": "退回补证", "style": "return"}, {"from": "t2", "to": "e"}, {"from": "t3", "to": "e"}]},
    },
    "causal_loop": {
        "group": "diagram", "label": "带正负极性 +/- 与 R+/B- 核心的系统因果回路图（系统反馈飞轮 / 恶性循环）",
        "purpose": "以弧线解析切线箭头与正负极性（+/−/延迟 //）揭示增长飞轮（R+）或调节/恶化反馈回路（B-）",
        "relations": ["causal-loop", "system-dynamics", "feedback-flywheel"],
        "required": ["nodes"], "optional": ["links", "loop_type", "loop_title", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("causal_loop"),
        "example": {"id": "cloop", "block": "causal_loop", "loop_type": "R+", "loop_title": "失控占池回路", "nodes": [{"label": "高算力无月封顶", "detail": "单人调用无硬上限", "highlight": True, "tone": "risk"}, {"label": "企业池急剧消耗", "detail": "单月被挤占 68%"}, {"label": "审批被动加码", "detail": "线下邮件与 ITSM 并存"}, {"label": "员工提前囤积额度", "detail": "长期占池不释放"}], "links": [{"polarity": "+"}, {"polarity": "+"}, {"polarity": "delay"}, {"polarity": "+"}]},
    },
    "executive_dashboard": {
        "group": "activity", "label": "一页纸高管 RAG 信号灯驾驶舱（顶 KPI + 红黄绿状态灯表 + 底升级阻塞栏）",
        "purpose": "专为周报/月报/执委会打造的一页盘面驾驶舱：顶部量化 KPI、中部红黄绿信号灯逐模块核对、底部唯一升级阻塞诉求",
        "relations": ["rag-dashboard", "executive-status", "health-tracking"],
        "required": ["kpis", "tracks"], "optional": ["escalation", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("executive_dashboard"),
        "example": {"id": "edash", "block": "executive_dashboard", "kpis": [{"label": "整体按期率", "value": "83%", "delta": "+6pp", "highlight": True}, {"label": "企业池余量", "value": "32%", "delta": "预警", "tone": "risk"}, {"label": "待决事项", "value": "1 项", "delta": "本周决策"}], "tracks": [{"domain": "限额规则", "status": "green", "metric": "100%", "summary": "四类分级口径已统一", "owner": "治理组"}, {"domain": "飞书审批表单", "status": "amber", "metric": "75%", "summary": "是否替代 ITSM 待定", "owner": "IT/运维"}, {"domain": "普通员工高算力", "status": "red", "metric": "超额 3.2×", "summary": "无月上限导致单月占池 68%", "owner": "PMO"}], "escalation": {"title": "拟统一飞书审批并立即封顶 1,000 点", "owner": "AI 治理委员会", "deadline": "周五 17:00"}},
    },
    "governance_escalation": {
        "group": "diagram", "label": "分级授权与升级路径图（L1–L4 阶梯授权 + 额度阈值 + SLA 时限）",
        "purpose": "以逐级抬升的阶梯卡片清晰呈现 L1 到 L4 的审批权责、金额/额度阈值、响应 SLA 与复核闭环",
        "relations": ["escalation-ladder", "authority-matrix", "governance"],
        "required": ["levels"], "optional": ["review_loop", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("governance_escalation"),
        "example": {"id": "gesc", "block": "governance_escalation", "review_loop": "临时包次月自动回收；永久提额每季末复核回收闲置额度", "levels": [{"tier": "L1", "role": "自助限额基线", "threshold": "≤ 1,000 点/人/月", "sla": "即时生效", "scope": "普通员工标准高算力基线"}, {"tier": "L2", "role": "部门经理（R2/R1）", "threshold": "常规/紧急初审", "sla": "3 工作日 / 24h", "scope": "核验业务真实性与用量截图"}, {"tier": "L3", "role": "AI 治理组", "threshold": "A/B/C 类提额核发", "sla": "2 工作日", "scope": "临时包、永久提额与 AI 员工准入", "highlight": True}, {"tier": "L4", "role": "IT + 财务 + 采购联审", "threshold": "D 类企业池扩容", "sla": "按预算审批流", "scope": "涉及增购企业套餐现金支出"}]},
    },
    "data_lineage_flow": {
        "group": "architecture", "label": "端到端数据/系统血缘流向图（3–4 架构层 + 多对多 S 曲线解析血缘连线）",
        "purpose": "清晰刻画上游数据源、中台治理/模型层到下游业务消费端的多对多血缘流向，高亮关键链路与断链风险",
        "relations": ["data-lineage", "system-flow", "end-to-end-architecture"],
        "required": ["layers"], "optional": ["links", "style_variant", "card_style", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("data_lineage_flow"),
        "example": {"id": "dlin", "block": "data_lineage_flow", "layers": [{"title": "上游源系统", "nodes": [{"id": "s1", "label": "飞书用量日志", "sub": "日度明细"}, {"id": "s2", "label": "HR 组织架构", "sub": "R1/R2 关系"}, {"id": "s3", "label": "财务预算台账", "sub": "企业池总额"}]}, {"title": "治理与计算中枢", "tone": "accent", "nodes": [{"id": "m1", "label": "配额监控与预警引擎", "sub": "80% 阈值触发", "highlight": True}, {"id": "m2", "label": "飞书审批流中枢", "sub": "A/B/C/D 分流"}]}, {"title": "下游消费与执行", "nodes": [{"id": "d1", "label": "资产管理后台", "sub": "自动下发限额"}, {"id": "d2", "label": "季末复核看板", "sub": "闲置回收"}]}], "links": [{"from": "s1", "to": "m1", "style": "focus"}, {"from": "s2", "to": "m2"}, {"from": "s3", "to": "m1"}, {"from": "m1", "to": "d1", "style": "focus"}, {"from": "m2", "to": "d1"}, {"from": "m1", "to": "d2"}]},
    },
    "editorial_split": {
        "group": "architecture", "label": "杂志级图文分栏插画页（结构化论点卡 + 双流无损 SVG 原画）",
        "purpose": "以非对称双栏将 1–5 条结构化业务论点与一幅 AI 手画概念插画/机制图并置，支持圆角满幅裁切（cover）与比例适配（contain）",
        "relations": ["editorial-illustration", "concept-visual", "split-narrative", "architecture"],
        "required": ["items"], "optional": ["svg", "svg_path", "side", "ratio", "role", "fit", "align", "render_mode", "clip_rx", "opacity", "eyebrow", "takeaway", "art_title", "art_caption", "heading", "height", "column_gap", "alt"],
        "compiler": _editorial_svg_block("editorial_split"),
        "example": {"id": "esplit", "block": "editorial_split", "side": "right", "ratio": "52:48", "eyebrow": "架构升级主线", "items": [{"badge": "01", "title": "矢量原生与无损双轨并行", "detail": "结构框图导原生可编辑形状组，高阶原画走 svgBlip 无损内嵌", "tone": "focus"}, {"badge": "02", "title": "版面几何全由引擎自动测算", "detail": "图文分栏、留白比例与防溢出严格受 layout 约束"}], "takeaway": "让 AI 专注高价值视觉隐喻，引擎兜底版式秩序与可读性", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 440'><defs><linearGradient id='eg' x1='0' y1='0' x2='1' y2='1'><stop offset='0%' stop-color='#0F172A'/><stop offset='100%' stop-color='#0077C8'/></linearGradient></defs><rect width='600' height='440' fill='url(#eg)'/><circle cx='300' cy='220' r='128' fill='#38BDF8' opacity='0.22'/><circle cx='300' cy='220' r='74' fill='#FFFFFF' opacity='0.92'/></svg>"},
    },
    "annotated_illustration": {
        "group": "architecture", "label": "原画带精确引线批注图（无字插画 + 引擎自动排序原生批注卡 + 矢量引线）",
        "purpose": "让 AI 绘制干净无拥挤文字的概念剖面图/机制原画，引擎按归一化锚点 [ax,ay] 自动纵排原生 PowerPoint 批注卡并连出零交叉矢量引线与目标靶点",
        "relations": ["annotated-illustration", "cutaway-diagram", "callout-leaders", "architecture"],
        "required": ["callouts"], "optional": ["svg", "svg_path", "layout_mode", "role", "fit", "align", "render_mode", "clip_rx", "heading", "caption", "height", "alt"],
        "compiler": _editorial_svg_block("annotated_illustration"),
        "example": {"id": "aill", "block": "annotated_illustration", "layout_mode": "both", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 520 420'><defs><linearGradient id='ag' x1='0' y1='0' x2='0' y2='1'><stop offset='0%' stop-color='#E0F2FE'/><stop offset='100%' stop-color='#F8FAFC'/></linearGradient></defs><rect x='20' y='20' width='480' height='380' rx='24' fill='url(#ag)' stroke='#CBD5E1' stroke-width='2'/><circle cx='260' cy='210' r='110' fill='#0077C8' opacity='0.18'/><circle cx='260' cy='210' r='62' fill='#0077C8'/></svg>", "callouts": [{"label": "边缘感知层", "detail": "采集端侧状态并前置清洗", "anchor": [0.28, 0.32], "side": "left"}, {"label": "核心决策核", "detail": "集中完成策略路由与门控校验", "anchor": [0.50, 0.50], "side": "right", "tone": "focus"}, {"label": "执行回执层", "detail": "异步回写台账与审计日志", "anchor": [0.72, 0.72], "side": "right"}]},
    },
    "hero_backdrop": {
        "group": "architecture", "label": "大气原画底图 + WCAG 高对比半透明遮罩英雄页",
        "purpose": "用于封面、章节愿景或关键转型锚点页：底层满幅无损 SVG 氛围原画 + 引擎自动校验 WCAG AA ≥4.5:1 的半透明遮罩面板 + 原生大字主标题/核心指标",
        "relations": ["hero-backdrop", "cover-artwork", "chapter-vision", "architecture"],
        "required": ["headline"], "optional": ["svg", "svg_path", "backdrop_preset", "ddg_lowpoly", "facets", "quad_palette", "eyebrow", "subtitle", "metrics", "takeaway", "scrim_side", "scrim_tone", "scrim_opacity", "scrim_ratio", "clip_rx", "headline_size", "height", "align", "alt"],
        "compiler": _editorial_svg_block("hero_backdrop"),
        "example": {"id": "hbg", "block": "hero_backdrop", "scrim_side": "left", "scrim_tone": "dark", "eyebrow": "2027 架构演进蓝图", "headline": "构建原生可编辑的下一代智能汇报体系", "subtitle": "用双流矢量原画提升视觉理解力，用确定性排版守住交付底线", "metrics": [{"value": "75", "label": "中层积木"}, {"value": "2048px", "label": "高分预览"}], "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 540'><defs><linearGradient id='hg' x1='0' y1='0' x2='1' y2='1'><stop offset='0%' stop-color='#0B192C'/><stop offset='55%' stop-color='#1E3A5F'/><stop offset='100%' stop-color='#0077C8'/></linearGradient></defs><rect width='1200' height='540' fill='url(#hg)'/><circle cx='920' cy='250' r='190' fill='#38BDF8' opacity='0.22'/><circle cx='920' cy='250' r='105' fill='#7DD3FC' opacity='0.28'/></svg>"},
    },
    "spot_card_grid": {
        "group": "architecture", "label": "定制微插画概念卡片网格（2–4 列统一高度微原画 + 原生论点）",
        "purpose": "以 2–4 列等高网格承载风格一致的 AI 手画概念微插画（spot_accent），配原生 PowerPoint 标题、徽标与精炼论点，替代单调纯文字三列卡",
        "relations": ["spot-illustrations", "concept-cards", "editorial-grid", "architecture"],
        "required": ["cards"], "optional": ["columns", "art_position", "art_height", "heading", "alt"],
        "compiler": _editorial_svg_block("spot_card_grid"),
        "example": {"id": "scg", "block": "spot_card_grid", "cards": [{"badge": "01", "title": "机制可视化", "detail": "把抽象系统机制转化为具象空间隐喻", "tone": "focus", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 140'><circle cx='120' cy='70' r='44' fill='#0077C8' opacity='0.2'/><circle cx='120' cy='70' r='22' fill='#0077C8'/></svg>"}, {"badge": "02", "title": "版式强秩序", "detail": "统一图槽高度与原生文字换行，零错位", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 140'><rect x='60' y='30' width='120' height='80' rx='14' fill='#333F48' opacity='0.15'/><rect x='84' y='48' width='72' height='44' rx='8' fill='#333F48'/></svg>"}, {"badge": "03", "title": "高保真交付", "detail": "PowerPoint 任意缩放无锯齿且文本全可改", "svg": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 140'><polygon points='120,24 176,112 64,112' fill='#0077C8' opacity='0.25'/><circle cx='120' cy='82' r='16' fill='#0077C8'/></svg>"}]},
    },
    "card_grid": {
        "group": "architecture", "label": "并列图标卡片网格（2–6 张原生卡片 · 内置语义图标 · 14pt 正文）",
        "purpose": "以 2–6 张纯色扁平原生卡片并列呈现文化理念、核心维度、行动要点或主题解读，内置矢量图标且无需手画 SVG",
        "relations": ["parallel-pillars", "card-grid", "concept-dimensions", "overview"],
        "required": ["items"], "optional": ["heading", "columns", "cards", "variant", "core_title", "core_subtitle"],
        "compiler": _b_card_grid,
        "example": {"id": "cg", "block": "card_grid", "items": [{"badge": "01", "icon": "flag", "title": "先锋攻坚", "detail": "聚焦核心痛点立项揭榜，明确责任人与节点交付", "highlight": True}, {"badge": "02", "icon": "users", "title": "跨部协同", "detail": "打通研发、制造与职能部门横向联动边界"}, {"badge": "03", "icon": "shield", "title": "合规底线", "detail": "坚守数据安全、质量红线与审计留痕口径"}, {"badge": "04", "icon": "target", "title": "务实见效", "detail": "以可核查业务指标检验成果，不搞空泛口号"}]},
    },
    "kappa_flow_track": {
        "group": "diagram", "label": "κ-Curve 曲线导流路径（3–6 阶段 S 形/弧形非矩形视线牵引 · 原生可编辑）",
        "purpose": "用 G1/G2 光滑 κ-Curve 曲线替代僵硬方框步序，沿曲线交替排布阶段指标与说明卡并高亮核心卡点，通过完形连续性自然引导听众视线推进",
        "relations": ["gaze-flow", "kappa-curve", "user-journey", "stage-evolution", "bottleneck"],
        "required": ["stages"], "optional": ["variant", "title", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("kappa_flow_track"),
        "example": {"id": "kf", "block": "kappa_flow_track", "variant": "s_curve", "stages": [{"step": "01", "title": "线索触达", "metric": "120 万", "detail": "全渠道统一入池"}, {"step": "02", "title": "到店试驾", "metric": "14.4 万", "rate": "12%", "detail": "24h 智能排班"}, {"step": "03", "title": "首单成交", "metric": "2.88 万", "rate": "20% 卡点", "detail": "低于标杆 8pp", "highlight": True, "tone": "risk"}, {"step": "04", "title": "复购裂变", "metric": "1.01 万", "rate": "35%", "detail": "会员权益反哺"}]},
    },
    "radial_focus_map": {
        "group": "topology", "label": "中心锚定辐射导流图（中心核心核 + κ-Curve 放射弧 + 3–6 引擎卡）",
        "purpose": "以高视觉重心圆形中心核锁定第一落眼点（Hop 1），通过平滑 κ-Curve 放射弧将视线由中心引导至 3–6 个战略引擎或生态分支并单点高亮主攻引擎",
        "relations": ["gaze-radial", "center-margin", "growth-engines", "ecosystem-hub"],
        "required": ["center", "branches"], "optional": ["variant", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("radial_focus_map"),
        "example": {"id": "rf", "block": "radial_focus_map", "center": {"title": "全域获客中枢", "metric": "目标 120 万线索"}, "branches": [{"name": "内容私域矩阵", "share": "42%", "metric": "50.4 万", "note": "核心攻坚主引擎", "highlight": True}, {"name": "直营体验店", "share": "26%", "metric": "31.2 万", "note": "覆盖 85 城商圈"}, {"name": "老客推荐裂变", "share": "19%", "metric": "22.8 万", "note": "低成本高信任"}, {"name": "生态联名获客", "share": "13%", "metric": "15.6 万", "note": "充换电联合导流"}]},
    },
    "convergent_funnel_arc": {
        "group": "diagram", "label": "多源汇聚 κ-Curve 破题图（2–5 上游痛点 → 曲线汇聚核心平台 → 1–3 量化结果）",
        "purpose": "将左侧分散痛点或输入经平滑 κ-Curve 汇聚至中枢方案支柱，再向右平滑发散输出 1–3 项量化业务成果，天然编码“多因汇聚→统一破题→量化收益”视线流",
        "relations": ["gaze-convergent", "pain-to-solution", "synthesis-flow", "cause-effect"],
        "required": ["inputs", "hub", "outcomes"], "optional": ["heading", "canvas_width", "alt"],
        "compiler": _diagram_block("convergent_funnel_arc"),
        "example": {"id": "cf", "block": "convergent_funnel_arc", "inputs": [{"title": "线索割裂", "detail": "4 套库口径不一"}, {"title": "跟进滞后", "detail": "首访超 52 小时"}, {"title": "权益割裂", "detail": "老客推荐率低"}], "hub": {"title": "一体化客户运营平台", "detail": "统一 ID + 24h SLA + 通兑积分"}, "outcomes": [{"title": "试驾转化率", "metric": "20% → 26%", "detail": "年增 8,600 台", "highlight": True}, {"title": "单客获客成本", "metric": "−18%", "detail": "压降撞单损耗"}]},
    },
    "spatial_zone_canvas": {
        "group": "topology", "label": "非矩形空间隐喻分区图（分层原生多边形 · 战略屋/园区蓝图）",
        "purpose": "以非矩形切角多边形与建筑空间隐喻（house 战略屋顶+切角柱+地基 / campus_zones 园区蓝图）替代普通矩形网格，零缝隙原生分层可编辑",
        "relations": ["gaze-spatial", "spatial-metaphor", "architectural-zones", "house-blueprint"],
        "required": ["zones"], "optional": ["metaphor", "crown", "foundation", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("spatial_zone_canvas"),
        "example": {"id": "sz", "block": "spatial_zone_canvas", "metaphor": "house", "crown": {"title": "2027 全渠道增长愿景", "subtitle": "转化提效与获客降本并重"}, "zones": [{"title": "线索聚合区", "metric": "120 万", "detail": "全渠道去重归因", "highlight": True}, {"title": "试驾转化区", "metric": "26%", "detail": "24h 节点跟进"}, {"title": "会员裂变区", "metric": "35%", "detail": "通兑积分反哺"}], "foundation": {"title": "统一数据与合规基础", "detail": "主数据治理 · 隐私合规 · 实时看板"}},
    },
    "digital_tree": {
        "group": "topology", "label": "非对称数字能力世界树（4 股曲线弧枝 + 多尺度图标圆 + 数字树根）",
        "purpose": "以 4 股平行主干自然分叉的连续植物弧线、大小错落的统一品牌蓝图标圆与底部连续数字树根，呈现 4–8 项并列核心能力/业务枝干及其底层 2–4 项根基支撑，零僵硬 90° 管线且严格遵守并列平权同色律",
        "relations": ["capability-tree", "ecosystem-tree", "roots-to-branches", "organic-hierarchy"],
        "required": ["branches"], "optional": ["roots", "color_mode", "heading", "canvas_width", "alt"],
        "compiler": _diagram_block("digital_tree"),
        "example": {
            "id": "dt", "block": "digital_tree",
            "branches": [
                {"title": "对话编程", "desc": "自然语言直出原型", "proof": "周期：月→天级", "icon": "code"},
                {"title": "内容创作", "desc": "文图直出海报视频", "proof": "降本约 90%", "icon": "video"},
                {"title": "工程仿真", "desc": "脚本自动迭代方案", "proof": "初算提速 2.8×", "icon": "science"},
                {"title": "流程代办", "desc": "跨表对账按章执行", "proof": "对账提效 15×", "icon": "agent"},
                {"title": "工业质检", "desc": "视觉全检柔性排产", "proof": "毫秒级拦截", "icon": "factory"},
                {"title": "专业推理", "desc": "精读制度合同溯源", "proof": "分钟级核查", "icon": "reasoning"},
            ],
            "roots": [
                {"title": "通用模型", "subtitle": "语言 · 视觉 · 推理"},
                {"title": "工具接口", "subtitle": "标准协议 · 内网"},
                {"title": "行业知识", "subtitle": "工法 · 制度 · 约束"},
            ],
        },
    },
    "chat_dialogue": {
        "group": "diagram", "label": "真实气泡对话窗（支持右侧编号虚线箭头能力映射栏）",
        "purpose": "以真实聊天气泡还原人机多轮交互与主动预警；传入 mapping_panel 时自动生成左对话窗 + ①..④ 水平虚线箭头 + 右侧对应能力映射卡（零孤岛断链），支持 window_badge 与 compact",
        "relations": ["dialogue-replay", "prompt-demo", "human-ai-chat", "playbook-manual"],
        "required": ["turns"], "optional": ["title", "heading", "window_badge", "ai_label", "mapping_panel", "compact", "max_height", "canvas_width", "alt"],
        "compiler": _diagram_block("chat_dialogue"),
        "example": {
            "id": "cd1", "block": "chat_dialogue",
            "title": "群内交互演示", "window_badge": "内网受控",
            "turns": [
                {"user": "核查本周三份提报材料缺漏。", "ai": "已逐份比对：甲组全合规，乙组缺根因。"},
                {"title": "定时巡检预警", "alert_badge": "主动提醒", "tone": "risk", "ai": "距截止余 2 天，2 项待补交，已通知责任人。"},
            ],
            "mapping_panel": {
                "title": "依托能力映射",
                "items": [
                    {"badge": "①", "title": "材料初审查漏", "tag": "技能模块", "detail": "按规程自动核对必填口径"},
                    {"badge": "②", "title": "进度定时巡检", "tag": "主动规则", "tone": "risk", "detail": "读取台账识别临期并督办"},
                ],
            },
        },
    },
    "folder_anatomy": {
        "group": "architecture", "label": "目录与 Skill 文件夹解剖图（自动算宽 · 防裁切）",
        "purpose": "以左侧根目录主块 + 正交连线 + 自动测宽的文件名胶囊与说明行，直观拆解项目分层目录（doc / project / Harness）或轻量 Skill 文件夹结构（SKILL.md / references / context-log）",
        "relations": ["directory-tree", "skill-anatomy", "file-structure", "playbook-manual"],
        "required": ["items"], "optional": ["title", "heading", "root", "show_root", "canvas_width", "alt"],
        "compiler": _diagram_block("folder_anatomy"),
        "example": {
            "id": "fa1", "block": "folder_anatomy",
            "title": "岗位 Skill 最小目录结构",
            "root": {"name": "Skill 文件夹", "subtitle": "打包分享复用"},
            "items": [
                {"name": "SKILL.md", "desc": "触发词、负面清单、步骤与样例", "icon": "doc"},
                {"name": "references/", "desc": "长范本单放此处，严守单层深度", "icon": "folder"},
                {"name": "context-log.md", "desc": "跨轮记录进度，防 AI 失忆", "icon": "steps"},
            ],
        },
    },
    "two_phase_loop": {
        "group": "diagram", "label": "两阶段小步对抗验证工作流（含折返修订与重验环）",
        "purpose": "上区呈现需求对齐与方案对抗审查（带折返修订虚线），下区呈现拆小步、AI 自检、跨窗口对抗复查与人工确认循环（内置标签白底遮罩防虚线穿字），专用于高质人机协作或工程门禁手册",
        "relations": ["two-phase-workflow", "adversarial-review-loop", "iterative-verification", "playbook-manual"],
        "required": ["phase1", "phase2"], "optional": ["title", "heading", "footer_title", "footer_note", "canvas_width", "alt"],
        "compiler": _diagram_block("two_phase_loop"),
        "example": {
            "id": "tp1", "block": "two_phase_loop",
            "title": "先对齐验收标准，再小步对抗验证",
            "phase1": {
                "title": "阶段 ① · 需求对齐",
                "revision_label": "修订方案",
                "steps": [
                    {"title": "零散输入", "note": "纪要资料", "icon": "folder"},
                    {"title": "追问澄清", "note": "问清取舍", "icon": "doc"},
                    {"title": "方案草案", "note": "AI 出稿", "icon": "target"},
                    {"title": "对抗审查", "note": "专挑反例", "icon": "eye"},
                    {"title": "落盘标准", "note": "定验收线", "icon": "check"},
                ],
            },
            "phase2": {
                "title": "阶段 ② · 可验收小步循环",
                "retry_label": "发现问题 → 修复重验",
                "steps": [
                    {"title": "1 拆小步", "note": "小块交付", "icon": "steps"},
                    {"title": "2 执行自检", "note": "先跑校验", "icon": "doc"},
                    {"title": "3 跨窗复查", "note": "干净挑刺", "icon": "shield"},
                    {"title": "4 核验实证", "note": "对标契约", "icon": "eye"},
                    {"title": "5 人工把关", "note": "核高风险", "icon": "user", "highlight": True},
                    {"title": "6 确认入库", "note": "沉淀下轮", "icon": "check"},
                ],
            },
        },
    },
    "anchor_feature_grid": {
        "group": "architecture", "label": "左锚点里程碑卡 → 标注箭头 → 右 2×2 编号特性卡",
        "purpose": "左侧呈现平台定位、上线时间里程碑与核心前提，经带文字标注的有向箭头引出右侧 2–4 张带左色条编号特性/功能卡片（可与顶部演进时间线组合）",
        "relations": ["anchor-to-features", "platform-capabilities", "milestone-features", "architecture"],
        "required": ["anchor", "features"], "optional": ["heading", "arrow_label", "compact", "max_height", "canvas_width", "alt"],
        "compiler": _diagram_block("anchor_feature_grid"),
        "example": {
            "id": "afg1", "block": "anchor_feature_grid",
            "arrow_label": "四大能力",
            "anchor": {"header": "平台定位与节点", "highlight": "Q1 末正式开放", "title": "内网协作环境", "body": "依托既有权限与隔离机制，面向全员提供受控工具。"},
            "features": [
                {"badge": "01", "title": "统一入口", "detail": "工作台内直接触发任务", "tone": "focus"},
                {"badge": "02", "title": "规程复用", "detail": "成熟步骤固化一键调用"},
                {"badge": "03", "title": "问答有据", "detail": "回答自带制度出处标号"},
                {"badge": "04", "title": "数据内网", "detail": "全流程受控守合规底线"},
            ],
        },
    },
    "equation_synthesis": {
        "group": "diagram", "label": "构成公式推演（A + B → C）+ 可选 1→N 正交分支工作路线",
        "purpose": "上区以「基础条件 (+) 核心构建模块 (→) 目标产物」直观阐明能力/系统构成公式；可选下区承接「依托基础 → 核心工作目标 → 1→N 正交总线分支」，一页闭合机制拆解与落地抓手",
        "relations": ["formula-synthesis", "composition-equation", "goal-branching", "diagram"],
        "required": ["base", "focus", "outcome"], "optional": ["heading", "roadmap", "compact", "canvas_width", "alt"],
        "compiler": _diagram_block("equation_synthesis"),
        "example": {
            "id": "eq1", "block": "equation_synthesis",
            "base": {"title": "平台既有基础", "items": [{"title": "通用模型", "detail": "读写归纳"}, {"title": "权限隔离", "detail": "内网控权"}]},
            "focus": {"title": "重点培养两项能力", "columns": [{"title": "技能（Skill）", "subtitle": "按规办事", "detail": "固化审查步骤"}, {"title": "知识库", "subtitle": "查准说话", "detail": "导入标准制度"}]},
            "outcome": {"badge": "目标", "title": "数字助手", "bullets": ["懂规范", "可复用"]},
            "roadmap": {
                "heading": "核心建设路线",
                "arrow_label": "定目标",
                "stage1": {"title": "① 依托基础", "items": [{"title": "内网平台"}, {"title": "制度台账"}]},
                "stage2": {"title": "② 培养目标", "goal_title": "培育岗位能力包", "goal_detail": "聚焦高频痛点", "sub_title": "技能+知识", "sub_detail": "安全先行"},
                "branches": [
                    {"badge": "一", "title": "实操技能", "detail": "核对巡检自动跑", "tone": "focus"},
                    {"badge": "二", "title": "业务知识库", "detail": "统一表库口径"},
                ],
            },
        },
    },
    "bipolar_watershed": {
        "group": "roadmap", "label": "双极对抗分水岭图（左正例 / 右警示 → 居中双向箭 → 收敛目标框）",
        "purpose": "以左正（蓝标KPI正例卡）与右反（红标KPI风险警示卡）对称展开双面论证，经居中纯色扁平双向对抗分水岭箭与向下收敛因果箭头，直指底部深色目标行动承诺框（零渐变、因果顺向）",
        "relations": ["double-edged", "bipolar-tradeoff", "positive-vs-risk", "convergent-target", "diagram"],
        "required": ["left_cases", "right_cases"], "optional": ["heading", "watershed", "target", "canvas_width", "alt"],
        "compiler": _diagram_block("bipolar_watershed"),
        "example": {
            "id": "bpw1", "block": "bipolar_watershed",
            "left_cases": [
                {"badge": "质检 · 甲例", "headline": "提效 40%+ · 人工终审", "detail": "嵌入质检初筛，专家聚焦复核。"},
                {"badge": "客服 · 乙例", "headline": "满意度 95%+", "detail": "标准咨询自动答，疑难带摘要热转。"},
            ],
            "right_cases": [
                {"badge": "网安 · 入侵", "headline": "损失千万 · 波及多企", "detail": "借漏洞渗入系统篡改付款指令。"},
                {"badge": "信安 · 泄密", "headline": "源码外泄被追责", "detail": "向境外公网工具上传未公开资料。"},
            ],
            "watershed": {"center_label": "双刃剑", "left_label": "正面 · 提效协同", "right_label": "反面 · 安全红线"},
            "target": {
                "title": "双轨宣贯目标",
                "items": [
                    {"badge": "正向", "headline": "推广内网工具", "detail": "宣贯减负实效", "tone": "focus"},
                    {"badge": "警示", "headline": "常敲安全警钟", "detail": "严禁外传涉密件", "tone": "risk"},
                ],
            },
        },
    },
}

DIAGRAM_BLOCKS = frozenset({
    "status_track", "fork_paths", "interval_timeline", "composition_bar",
    "process_flow", "swimlane_flow", "step_sequence", "sequence_diagram", "fishbone_cause",
    "gantt_roadmap", "workstream_roadmap", "chevron_flow", "porter_value_chain",
    "house_pillars", "architecture_frame", "business_capability_map", "entity_topology", "org_chart", "mind_map",
    "tree_diagram", "decision_tree", "pyramid_tiers", "onion_layers", "cycle_loop",
    "quadrant_matrix", "value_matrix", "dimension_compare", "relationship_matrix",
    "funnel_flow", "venn_overlap", "bridge_gap", "as_is_to_be", "decision_ask",
    "form_template", "triage_flow", "state_transition", "small_multiples",
    "raci_matrix", "swot_grid", "risk_heatmap", "maturity_ladder", "okr_cascade",
    "service_blueprint", "vsm_flow", "kanban_board", "option_cards", "pros_cons_balance",
    "organic_split_focus", "milestone_wave", "issue_tree", "bpmn_gateway_flow",
    "causal_loop", "executive_dashboard", "governance_escalation", "data_lineage_flow",
    "kappa_flow_track", "radial_focus_map", "convergent_funnel_arc", "spatial_zone_canvas", "digital_tree",
    "chat_dialogue", "folder_anatomy", "two_phase_loop",
    "anchor_feature_grid", "equation_synthesis", "bipolar_watershed",
})

# Explicit elastic capacity & variant knobs exposed directly in `discover` so AI never truncates dimensions.
ELASTIC_VARIANTS = {
    "kpi_strip": "1..6 卡（1–5 卡单行，6 卡自动 3×2）；每卡支持 icon + sparkline 走势或 progress/target_mark 达标条",
    "ft_chart": "68 种 FT 图表，按图种查询 thinkcell_features 和 data_schema。图例、重点色等样式写入 options。公式条写入 data.formulas，参考线写入 data.reference_lines，仅支持该图列出的 reference_line_kinds。split/stack 按可用空间试排，完整标注放不下时返回容量错误",
    "custom_svg": "任意几何/物理拓扑/概念原画；diagram 轨原生支持 <a:gradFill> 渐变与 <icon name='...'/> 矢量图标宏并转原生可编辑形状组；illustration/editorial_backdrop 轨走 OOXML 双流 <asvg:svgBlip> 无损矢量 + 2048px 兼容图，支持 fit=cover/contain、9 锚点 align 与圆角裁切 clip_rx",
    "editorial_split": "1..5 条结构化论点卡 + 左/右任意侧（side=left|right、ratio=52:48 等）AI 手画概念插画或机制图；支持 cover 圆角裁切与 contain 完整留白，原生文字与矢量图无缝对齐",
    "annotated_illustration": "1 幅干净无拥挤字的 AI 概念原画/系统剖面图 + 1..6 条引擎按 anchor[ax,ay] 自动纵排的原生 PowerPoint 批注卡（layout_mode=auto|both|left|right）+ 零交叉原生矢量引线与目标靶点",
    "hero_backdrop": "满幅 cover 圆角氛围/概念 SVG 底图 + 引擎自动保底 WCAG AA ≥4.5:1 的半透明遮罩面板（scrim_side=left|right|bottom|full、scrim_tone=light|dark）+ 原生大标题/指标/结论",
    "spot_card_grid": "2..4 列等高概念卡网格，每卡等高内置 1 枚风格统一的 AI 手画微插画（art_position=top|left、art_height 自适应）配原生标题/指标/说明",
    "image_card": "单张真实照片/软件实机界面/官方架构图/Logo（.jpg/.png/.webp）；支持 fit=contain|cover、显式 height、图注 caption 与 bordered 边框自动继承 tokens.shape.cardRadius",
    "image_gallery": "2–6 张实景照片/AIGC 广告帧/界面截图横向条或网格拼版；自动按 height 计算精确行高，上下搭配 custom_svg / evidence_table 零挤压",
    "card_grid": "2..6 张并列原生纯色卡片网格（2–4 列自适应，支持内置语义 icon、badge、14pt 原生正文与 highlight/tone 双兼容焦点高亮），替代普通并列盘点中的手画简笔画",
    "section_band": "同级分节原语（锁定一/二/三左锚点与 10px 标题到正文间距）；支持 entries（2–4 栏高亮横带）或 items（递归嵌套任意积木 + align_heights 跨栏对齐）",
    "structured_list_card": "宏观+微观双层要点卡（2–6 条，支持 header_style='bar'|'dark_banner'|'tinted_bar'、columns=1..3、方徽标 01/02 + 粗体导语 + 浅灰详述 + 分隔线），替代多要点 callout_banner",
    "paired_evidence_card": "1..4 项 1 对 1 图证配对同构卡（orientation='horizontal'|'vertical'、可单项覆盖），同组强锁同一顶条与徽标样式，彻底杜绝跨卡样式分裂",
    "template_design": "25 套精选非重叠结构页模板（19 套基础原型 cover/toc/chapter/kpi/parallel/comparison/image/ending/matrix + 6 套 v0.37 高管非对称正文模板 split/chart-left-insight-right、split/asymmetric-1-plus-3、table/annotated-focus、summary/exec-one-pager、case/before-after-metric、timeline/roadmap-banded）",
    "swimlane_flow": "2..8 阶段 × 2..7 泳道（最多 42 节点，支持 6×5）；支持 lanes[].group 两级嵌套主体竖向合并列（主体 | 部门/角色）、底部独立 system_strip 系统载体栏、orientation='horizontal'|'vertical'|'auto' 及图标",
    "step_sequence": "2..10 步：2–5 步单行展开，6–10 步自动（或 variant='serpentine'）切 S 形双行带折返箭头；支持每步 icon",
    "sequence_diagram": "2..7 生命线 × 2..14 消息（sync 实线 / return 虚线 / self 自环）+ phases 背景阶段带 + participants.icon",
    "process_flow": "2..16 节点、1..28 连线、主干(lane 0) + 异常分支(lane 1)、最多 8 列；菱形判断与回环自动避让",
    "chevron_flow": "2..8 咬合大箭头阶段（7–8 阶段自动拆双行）+ 阶段 icon + KPI 底条",
    "porter_value_chain": "1..5 条横向支撑活动 + 3..7 个咬合主活动 + 右侧总产出/利润大箭头",
    "fishbone_cause": "3..8 根上下主骨（人机料法环等）+ 细分子因汇流向右鱼头问题",
    "gantt_roadmap": "2..18 任务（自动压行高保 ≥9pt）+ 分组 + progress + baseline_end 延期红段 + status_date 今日线 + milestones + dependencies",
    "workstream_roadmap": "2..8 条工作流 × 2..8 周期列 + current_period 当前期高亮带 + 阶段 gates",
    "interval_timeline": "2..8 节点时间轴：默认 proportional 按真实日期/offset 拉距；支持 spacing='equal' 等距历史沿革/里程碑模式（无需强制 date 即可均匀排布）；窄栏（≤560px）自动切竖向紧凑时间轴",
    "status_track": "3..10 事项自动分组计数；窄栏（≤560px）自动切竖向全局盘面锚点，适配 split 左辅",
    "composition_bar": "2..6 构成项严格加总校验；窄栏（≤560px）自动切竖向全局占比锚点，适配 split 左辅",
    "house_pillars": "2..6 支柱 + 可选 beam 横梁 + side_rail 跨层治理栏 + 支柱 icon",
    "architecture_frame": "2..7 层 + 层内子域 groups + left_rail/right_rail 左右贯穿竖栏 + flow_arrows + 层头 icon",
    "org_chart": "1 顶层主体 + 0..2 左右虚线顾问 + 2..6 执行工作组卡片（含人数/负责人/icon）",
    "mind_map": "3..8 主干枝 + 二级节点；支持 variant='balanced'（居中双翼）与 variant='right'（单侧右展逻辑树）+ icon",
    "tree_diagram": "支持 direction='top_down'（组织/目标树）与 direction='left_right'（横向 MECE 议题树）",
    "decision_tree": "2..4 层二元是非判断闸门 + 放行/熔断叶节点（支持窄辅栏自适应）",
    "pyramid_tiers": "3..6 层金字塔梯形（direction='up'|'down'；默认 tiers[0] 为塔尖，可设 order='bottom_up' 按底层→塔尖顺序传入）+ 右侧引线指标说明卡",
    "onion_layers": "2..5 层同心圆/洋葱圈层（TAM/SAM/SOM）+ 右侧引线说明卡",
    "cycle_loop": "3..8 阶段顺时针飞轮 + 中心核 + 外挂说明",
    "value_matrix": "2×2 至 5×5 任意 M×N 离散网格（SWOT/九宫格/4×4/5×5 风险热力），支持单元格 tone 与 icon",
    "quadrant_matrix": "连续 0–100 双轴坐标打点 + 气泡 size + focus_quadrant 主攻象限高亮",
    "funnel_flow": "3..8 层比例梯形漏斗 + 自动计算步进转化率与总转化率",
    "venn_overlap": "2 集合或 3 集合半透明重叠 + 中心交集标牌",
    "bridge_gap": "左现状 + 中下红框鸿沟 + 中上 2..6 破局杠杆 + 右目标态",
    "fork_paths": "现状 + 可选症结 + 2..3 条路径对比与差异结果 + 语义 icon",
    "as_is_to_be": "As-Is 基线 + 干预动作与虚线假设前提 + To-Be 测算目标；支持 5 变式（bridge_3col / compact_stack / metric_delta_split / dimension_rows / step_bridge），默认不含反方质疑条",
    "decision_ask": "默认 variant='tiered' 重要性分级布局（1 项 P0 首要拍板主焦点卡 + 0..3 项 P1/P2 配套授权次卡 + 0..2 项底部轻量协调条；窄栏 <640px 或 variant='compact' 自动切单列紧凑排布，可与 as_is_to_be compact_stack 同页并排）；决策请示场景禁用平权表格",
    "entity_topology": "2..8 个组织/系统主体（支持宿主内嵌 1..4 个子单元 children）+ 0..16 条颜色/虚实线语义正交连线（自动直连/90°圆角折线 + 居中状态胶囊 + 底部图例），严禁照搬白板红蓝大圈",
    "dimension_compare": "2..5 个对比对象 × 2..7 个维度；顶部对象投影卡片支持 icon/tag/focus 整列高亮，单元格支持 5 点评分（score 1..5）与语义状态胶囊",
    "relationship_matrix": "2..6 行 × 2..6 列两两关联/依赖/RACI 矩阵；支持对称方阵对角线自反（tone='self'）、实/虚线语义状态胶囊与底部图例",
    "form_template": "单栏或双栏企业审批单/申请表（1..10 分区），原生支持输入框 fields、复选框 checkboxes、选项条+红标勘误 option_bar、文本域 textarea、内嵌复选签核表 table 与底部校对条 footer_note。正文仅含原样表单时自动适用 verbatim_exempt 字数豁免，可保留页眉和来源页脚",
    "triage_flow": "2..6 条互斥条件分流规则轨（触发情形 → 处置方案与时效边界 → 审批/结果收口），相邻同审批方自动竖向合并收口，内置 _max_height 自适应可与顶部 kpi_strip 组合",
    "business_capability_map": "2..5 个无屋顶业务能力域（支持 columns 竖列或 rows 横排）× 每域 1..6 张子能力卡（带状态胶囊与焦点高亮）+ 可选底部横贯 shared_enablers 共享支撑带",
    "state_transition": "3..8 个有限状态节点（initial 初始态 / normal 常规态 / risk 异常态 / terminal 双框终态，6..8 态自动 S 形双行）+ 2..16 条带触发/守卫标签的正向、回退与自环边",
    "small_multiples": "2..6 个同尺度微图面板共享统一 Y 轴刻度与参考基线，支持 kind='bar'|'line'|'diverging' 及 IBCS scenario (actual|plan|forecast|prior_actual) 与 favorable_direction (higher|lower|unknown)",
    "raci_matrix": "2..6 角色 × 2..8 活动，支持 table_style='full_grid_white'|'bottom_rule_white'|'booktabs_academic'|'header_solid_grid'|'header_tinted_zebra'",
    "swot_grid": "4 战略象限，支持 7 种 card_style/style_variant（solid_outline_white 黑框白底 / bottom_rule_white 黑底线白底 / top_accent_white / left_accent_white / soft_tinted_flat / dark_header_body / minimal_outline）",
    "risk_heatmap": "3×3 或 5×5 真实坐标风险热力矩阵 + 1..12 编号气泡 + 右侧缓解清单，支持 7 种卡片皮肤",
    "maturity_ladder": "3..5 级阶梯抬升 + current/target 水位胶囊，支持 7 种卡片皮肤",
    "okr_cascade": "1 Objective + 2..4 KR（含量化进度条与风险标）+ 举措清单，支持 7 种卡片皮肤",
    "service_blueprint": "2..6 旅程阶段 × 2..4 蓝图层级（客户/前台/后台/支撑）+ 虚线互动线与可见线",
    "vsm_flow": "2..6 工序箱 + 顶部控制中心 + 工序间库存三角 I + 底部锯齿形 Lead Time / VA 时间线",
    "kanban_board": "2..5 状态列 + WIP 上限徽章 + 每列 1..5 张任务卡，支持 7 种卡片皮肤",
    "option_cards": "2..4 候选方案/档位精选卡 + 大号核心数 + 勾选/叉号特性 + 推荐高亮，支持 7 种卡片皮肤",
    "pros_cons_balance": "左正向收益 + 右成本风险双栏天平 + 底部决策建议条，支持 7 种卡片皮肤",
    "organic_split_focus": "左 1..3 现状/瓶颈卡 + 有机 S 曲线区域分隔 + de Casteljau 精确切线贝塞尔视线牵引弧直指右 1..3 破局动作卡，支持 7 种卡片皮肤",
    "milestone_wave": "3..6 里程碑；支持 variant='wave'（光滑交替波浪）与 's_curve'（S 型增长爬坡曲线）+ 精确切线终箭与 7 种卡片皮肤",
    "issue_tree": "1 核心议题根卡 + 2..4 个 MECE 一级分支 + 每支 1..3 条右对齐证据/行动叶节点，支持 7 种卡片皮肤与正交总线连接",
    "bpmn_gateway_flow": "3..8 BPMN 节点（start/task/gateway_xor/gateway_and/end，支持 1–2 轨）+ 2..14 连线，内置实时 A* 避障正交布线与回退虚线环，支持 5 种流程皮肤",
    "causal_loop": "3..6 因果变量节点 + R+/B- 系统极性核心 + 带 +/-/延迟(//) 徽章的 de Casteljau 解析切线反馈弧（全稿曲线页限 1–2 页）",
    "executive_dashboard": "顶 2..4 KPI + 中 2..6 条红黄绿 RAG 状态灯行 + 底部唯一升级阻塞与求助栏，支持 7 种卡片皮肤",
    "governance_escalation": "3..4 级阶梯式授权升级路径（L1–L4 角色/额度阈值/SLA/范围）+ 阶梯升级箭头与底部复核闭环说明",
    "data_lineage_flow": "3..4 架构层 × 每层 1..5 节点 + 多对多 S 曲线解析切线血缘连线（支持 focus/risk 高亮链路与 7 种卡片皮肤）",
    "evidence_table": "原生可编辑 PowerPoint 表格，支持 8 种正交 table_style（default / full_grid_white 黑色四周描边+白底 / bottom_rule_white 黑色底部描边+白底 / booktabs_academic 三线表 / header_solid_grid / header_tinted_zebra / borderless_clean / highlight_col）",
    "budget_bridge": "2..30 步瀑布桥（含 stacked segments 堆叠构成 + brackets 括弧 + comparisons 净差额）+ layout_mode='side'|'stack'",
    "hub_spoke": "1 中心核 + 2..6 辐射能力卡（自适应列数）+ 语义 icon",
    "kappa_flow_track": "3..6 阶段沿真实 G1/G2 κ-Curve（variant='s_curve'|'arc_sweep'）交替排布 + 精确切线终箭 + 单点焦点/风险高亮，曲线与文字零压盖",
    "radial_focus_map": "1 高视觉重心中心锚核 + κ-Curve 光滑放射弧 + 3..6 左右引擎分支卡（份额徽章 + 主攻高亮），精准锁定中心→外环阅读流",
    "convergent_funnel_arc": "2..5 上游分散输入经 κ-Curve 汇聚至中枢核心平台支柱，再平滑发散输出 1..3 项大数结果卡，天然闭合多因→破题→收益视线路径",
    "spatial_zone_canvas": "2..6 非矩形切角原生多边形分区（metaphor='house'|'campus_zones'）+ 可选屋顶 crown 与地基 foundation，seam-bleed 零缝隙分层",
    "digital_tree": "4..8 项非对称曲线枝干能力全景树（4 股主干连续弧线分叉 + 大小错落图标圆 + 浅蓝卫星气泡群 + 可选 2..4 项底部连续数字树根）；支持 color_mode='monochrome'（默认统一主色平权）或 'polychrome'（多彩分类平权）",
    "chat_dialogue": "2..8 条气泡消息（支持 turns=[{user, ai}]、主动预警卡片与右侧 mapping_panel 编号虚线箭头能力映射栏）；自动算高防破框",
    "folder_anatomy": "根目录卡 + 2..5 条正交分支文件行；按最长文件名自动测算胶囊列宽，杜绝截断与拥挤",
    "two_phase_loop": "阶段 ①（3..5 步对齐 + 修订折返）+ 阶段 ②（4..6 步小步验证循环 + 红虚线重验带遮罩），零线穿字",
    "anchor_feature_grid": "左锚点/里程碑主卡 → 带文字标注有向箭 → 右侧 2×2 编号特性卡（奇数末项自动跨全宽），支持 compact/max_height 与顶部时间线组合",
    "equation_synthesis": "上区 A (+) B (→) C 能力构成公式 + 可选下区 阶段①→阶段②→1→N 正交总线分支路线图，原生可编辑零溢框",
    "bipolar_watershed": "左 1..4 正面 KPI 案例卡 + 右 1..4 风险 KPI 警示卡 → 居中纯色扁平双向对抗分水岭箭（零渐变）→ 向下收敛因果箭 → 底部深色行动目标框",
}

# Structured logic-relationship semantics and Whole-vs-Part focus guidance for all 45 curated blocks.
BLOCK_SEMANTICS = {
    "slide_header": {
        "logic_relation": "双层页眉锚定（概括主标题定主题 + takeaway 判断副标题，或观点主标题 + 口径副标题）",
        "when_to_use": ["常规运营/项目页用 4–10 字概括主标题 + takeaway 核心判断副标题", "高层单页决策用 12–22 字观点主标题 + subtitle 交代周期口径"],
        "when_not_to_use": ["不在 kicker 放组件 ID/图表名，不把未在本页展开的假设塞进大标题"],
        "pair_with": ["所有主图示与图表"],
        "focus_cue": "仅高亮 1 处核心判断短语或关键数字（≤8 字），其余保持纯黑/深灰",
    },
    "source_footer": {
        "logic_relation": "来源归属与口径边界脚注",
        "when_to_use": ["页面底部标明数据来源、统计口径、样本范围与页码"],
        "when_not_to_use": ["不用免责脚注藏匿会翻转结论的核心限定条件（须写进正文或标题）"],
        "pair_with": ["所有页面底部"],
        "focus_cue": "保持弱灰小字，不抢正文视觉权重",
    },
    "callout_banner": {
        "logic_relation": "单条核心结论、前提限定或行动提示",
        "when_to_use": ["图表上方或下方补一句关键前提、触发条件或收口结论"],
        "when_not_to_use": ["不连续堆叠多条横幅代替图示论证"],
        "pair_with": ["ui.evidence_table", "ui.budget_bridge", "ui.gantt_roadmap"],
        "focus_cue": "整页最多 1 条横幅，文字控制在 25–45 字",
    },
    "badge_row": {
        "logic_relation": "并行要件清单或约束标签集合",
        "when_to_use": ["底部收口 3–6 项并列填报要件、验收前提或范围标签"],
        "when_not_to_use": ["存在因果、先后或层级隶属关系时改用流程/树状图"],
        "pair_with": ["ui.step_sequence", "ui.architecture_frame"],
        "focus_cue": "作背景约束条退居底部，不与主图争色",
    },
    "kpi_strip": {
        "logic_relation": "独立核心指标快照（2–5 个无共同分母或跨维度关键数）",
        "when_to_use": ["呈现 2–4 个独立关键规模/率值与同比变化", "作上总下分页面的顶部全局指标锚"],
        "when_not_to_use": ["存在完整构成拆解或跨期增减路径时改用 ui.composition_bar 或 ui.budget_bridge"],
        "pair_with": ["ui.gantt_roadmap", "ui.fork_paths", "ui.evidence_table"],
        "focus_cue": "仅第 1 张或 highlight=true 的 1 张核心卡片用强调蓝，其余黑灰白",
    },
    "ft_chart": {
        "logic_relation": "全量 68 种 FT Visual Vocabulary 量化数据图表（偏差/相关/排序/分布/时序/规模/构成/地理/流向）+ think-cell 标注公式",
        "when_to_use": ["需要定量图表呈现趋势、构成、排名、分布、相关回归、马赛克占比或桑基流向", "需要 think-cell 差异箭头/CAGR/括弧/参考线/OLS 趋势线与自动公式条"],
        "when_not_to_use": ["纯逻辑/结构/流程/权责关系优先用对应拓扑图示，勿硬套柱图"],
        "pair_with": ["ui.slide_header", "ui.callout_banner", "右辅 ui.evidence_table"],
        "focus_cue": "用 options.highlight_categories 仅亮 1–2 个主攻分类，其余分类退为灰阶；优先 legend_position=top/direct",
    },
    "budget_bridge": {
        "logic_relation": "增量归因与首尾构成桥（期初 → 增减变动 → 阶段小计 → 期末 + 差额/括号）",
        "when_to_use": ["立项/年度预算变动拆解", "利润/成本从期初到期末的多项贡献归因", "需外部 Excel 刷新并联动重算总额与构成"],
        "when_not_to_use": ["仅有单期静态构成比例无增减变动时改用 ui.composition_bar"],
        "pair_with": ["ui.decision_tree（右辅放款闸门）", "ui.interval_timeline（右辅执行时点）", "ui.evidence_table"],
        "focus_cue": "用 brackets 合并同类细项、用 comparisons 标出决定全局的唯一净差额，避免每两根柱都挂箭头",
    },
    "evidence_table": {
        "logic_relation": "多维度精确查阅、逐项核算与对象属性对照",
        "when_to_use": ["听众需逐行核对单价、人天、责任方、明细清单或交叉口径", "与主图互补提供可复算账目"],
        "when_not_to_use": ["需一眼看清趋势、占比、瓶颈或因果链时，必须由主图承担解释，表只作备查或精简列"],
        "pair_with": ["ui.budget_bridge", "ui.composition_bar", "ui.quadrant_matrix"],
        "focus_cue": "列宽按主次分配，不逐格填重色，仅在关键汇总行或异常值做轻量强调",
    },
    "decision_matrix": {
        "logic_relation": "多方案 × 多硬性准则的结构化评估与否决项对照",
        "when_to_use": ["技术选型、供应商比选、立项方案在成本/工期/风险多准则下逐项核验"],
        "when_not_to_use": ["方案仅有是/否两步级联条件时改用 ui.decision_tree；只需二维离散格网定位时改用 ui.value_matrix"],
        "pair_with": ["ui.quadrant_matrix", "ui.callout_banner"],
        "focus_cue": "只高亮胜出方案行或决定否决的那 1 列红灯，不铺满彩色徽章",
    },
    "risk_mitigation_rows": {
        "logic_relation": "风险点 → 触发影响 → 兜底缓释动作的清单映射",
        "when_to_use": ["汇报尾部集中交代 2–4 条明确风险及对应预案与责任人"],
        "when_not_to_use": ["需要论证“不处理会怎样 vs 推荐路径怎么走”时改用 ui.fork_paths"],
        "pair_with": ["ui.status_track", "ui.gantt_roadmap"],
        "focus_cue": "按影响从大到小排序，仅首条主要风险用红标提示",
    },
    "stage_table_with_rules": {
        "logic_relation": "分阶段推进安排 + 硬性执行规则/红线清单",
        "when_to_use": ["活动或专项工作按 3–5 阶段展开，且每阶段附带刚性执行口径"],
        "when_not_to_use": ["任务存在跨月并行、基线延期与前后置依赖时改用 ui.gantt_roadmap"],
        "pair_with": ["ui.interval_timeline", "ui.badge_row"],
        "focus_cue": "表头与阶段号克制灰黑，只高亮当前所处阶段或硬红线",
    },
    "gantt_roadmap": {
        "logic_relation": "复杂多组进度排期、基线偏差延期、基准日快照、里程碑与前后置依赖",
        "when_to_use": ["中大型项目/跨季度路线图汇报", "直观揭示某条任务相对基线延期 +N 天如何拖慢下游里程碑"],
        "when_not_to_use": ["只有 2–5 个单点日期而无持续跨度时改用 ui.interval_timeline"],
        "pair_with": ["左辅 ui.status_track（全局盘面定位唯一滞后项）", "上辅 ui.kpi_strip"],
        "focus_cue": "已完成/常规任务统一黑灰，仅延期红段（baseline_end）与当前推进关键路径（tone=focus）着色",
    },
    "hub_spoke": {
        "logic_relation": "单中心核心主体向四周 3–6 个外围模块辐射/协同",
        "when_to_use": ["展示单一主数据中心/中台对多个周边业务系统的放射式支撑"],
        "when_not_to_use": ["模块间存在严格先后顺序或循环演进时改用 ui.process_flow 或 ui.cycle_loop"],
        "pair_with": ["ui.evidence_table", "ui.callout_banner"],
        "focus_cue": "中心核稳重深色，外围仅对本期重点接入的 1–2 个辐射端标蓝/红",
    },
    "input_platform_output": {
        "logic_relation": "左输入 → 中处理平台 → 右输出成果的端到端转换机制",
        "when_to_use": ["解释数据采集/规则引擎/产出回执等三段式系统价值转换"],
        "when_not_to_use": ["存在条件判断分支或跨部门往返交接时改用 ui.process_flow 或 ui.swimlane_flow"],
        "pair_with": ["ui.kpi_strip", "ui.badge_row"],
        "focus_cue": "中间处理平台作为核心承载深色，输入/输出退为浅灰容器",
    },
    "image_card": {
        "logic_relation": "单张真实世界一手图证（产品软件实机界面、官方架构图、工厂实拍或 Logo）+ 精炼图注",
        "when_to_use": ["咨询建言与行业资讯页需要展示真实软件界面、官方架构图、产线实拍或单图实证时首选"],
        "when_not_to_use": ["2–6 张横向实拍/界面拼版改用 ui.image_gallery；严禁用抽象 AI 概念图冒充一手实证"],
        "pair_with": ["ui.custom_svg", "ui.callout_banner", "ui.evidence_table"],
        "focus_cue": "UI 截图与官方架构图默认 fit='contain' 保留全貌，实拍照片可用 fit='cover'，边框自动继承 cardRadius",
    },
    "image_gallery": {
        "logic_relation": "2–6 张并列真实图证拼版（多企官方实拍、AIGC 成片静帧或双实机界面并列对照）",
        "when_to_use": ["顶部三企产线实拍条配下方对比矩阵，或右栏双实景案例图配下方四步工作流色带"],
        "when_not_to_use": ["单张需放大细看的大图改用 ui.image_card；单页图片超过 6 张会造成视觉过载"],
        "pair_with": ["ui.custom_svg", "ui.evidence_table", "ui.step_sequence"],
        "focus_cue": "统一 height 锁定水平齐平，图注精炼在 1 行内并标明主体名称与来源",
    },
    "section_band": {
        "logic_relation": "同级分节标题脊线（一/二/三左锚点共线）+ 统一下距的正文内容带/子积木区",
        "when_to_use": ["单页含 2–3 个并列大节（一、/二、/三、）或左右跨栏需严格齐平分节标题与卡片顶距时首选"],
        "when_not_to_use": ["单句全页总结底栏用 ui.callout_banner；跨页独立章节用 template_design"],
        "pair_with": ["ui.structured_list_card", "ui.paired_evidence_card", "ui.card_grid", "ui.interval_timeline"],
        "focus_cue": "绝不把同级序号塞进内缩异形框；突出某节仅在标题下方正文区施加浅色高亮带",
    },
    "structured_list_card": {
        "logic_relation": "宏观分块容器（顶条/深色横眉）+ 微观编号要点层（01/02/03 + 粗体导语 + 详述 + 细分隔线）",
        "when_to_use": ["单块需承载 2–6 条结构化举措、审查维度或宣贯职责时首选，直接替代易变灰平文本墙的多要点 callout_banner"],
        "when_not_to_use": ["仅有 1 句简短底线声明用 ui.callout_banner；含定量对比用 ui.ft_chart 或 ui.evidence_table"],
        "pair_with": ["ui.section_band", "ui.ft_chart", "ui.chat_dialogue", "ui.split"],
        "focus_cue": "每条用粗体短导语建立 3 秒扫读锚点，详述退居浅灰，彻底告别无层次长段与死图标空槽",
    },
    "paired_evidence_card": {
        "logic_relation": "1–4 组真实图证与说明卡 1 对 1 原子绑定（同组所有项严格同构）",
        "when_to_use": ["左侧或多列展示书籍封面、系统界面、项目看板等真实截图，并需紧邻配对标题与说明时首选"],
        "when_not_to_use": ["纯照片拼贴无分项说明改用 ui.image_gallery；整页大图配多点引线批注用 ui.annotated_illustration"],
        "pair_with": ["ui.section_band", "ui.structured_list_card", "ui.split"],
        "focus_cue": "每张图只配自身说明卡（禁抽象 L 型跨项概括），同组徽标与顶条样式零分裂",
    },
    "annotated_figure": {
        "logic_relation": "主图形（图表/原图/SVG）与右侧结构化解读批注的左右主辅配合",
        "when_to_use": ["已有单张图表或系统截图，需在右侧用 2–3 条精炼批注点破关键结论"],
        "when_not_to_use": ["两侧皆为复杂拓扑时改用 split 搭配 focus_role=focal/context"],
        "pair_with": ["ui.slide_header", "ui.source_footer"],
        "focus_cue": "左图占 60% 以上，右侧批注只写图中看不出的因果解释，不复述读数",
    },
    "custom_svg": {
        "logic_relation": "手画原生可编辑定制图示（物理硬件拓扑 / 跨主体泳道 / 空间隐喻 / 混合架构图，支持 <icon name='...'/> 矢量图标宏）",
        "when_to_use": ["当 33 种标准拓扑和 68 种 FT 图表都无法不失真地表达真实物理链路、设备架构、复杂多分支泳道或空间隐喻时主动激活", "严禁为迁就模板把真实结构阉割成三框文字"],
        "when_not_to_use": ["标准泳道/时序/甘特/瀑布/漏斗/矩阵/思维导图直接调用参数化弹性积木即可"],
        "pair_with": ["ui.slide_header", "ui.callout_banner", "左/右辅 ui.composition_bar 或 ui.interval_timeline"],
        "focus_cue": "用 <icon name='...'/> 嵌入真实矢量图标替代纯文字框；字号 ≥12.5px（导出 PPTX 严格 ≥9pt）且框内留 ≥24px 横向余量防 PowerPoint 字体裁切；绘制二维泳道/矩阵时严守纵横正交（主体|部门两级列、阶段列、IT 工具下沉底栏）",
    },
    "template_design": {
        "logic_relation": "19 套精选非重叠页面版式直通（封面、目录、章节、KPI、并列、对比、图文、结尾、矩阵）",
        "when_to_use": ["需要封面/目录/章节/图文/结尾等结构页或固定多列/对比版式时原地嵌入 page.blocks"],
        "when_not_to_use": ["29 个参数化弹性主图示与 68 种 FT 图表已覆盖所有逻辑拓扑与定量图表，优先使用弹性图示避免被固定槽位限制"],
        "pair_with": ["ui.slide_header", "ui.source_footer", "ui.callout_banner"],
        "focus_cue": "先用 discover --templates 核实容量；design.cover/split 优先用直观键名 eyebrow（顶部眉标）→ hero_title（主标题）→ topic（副主题），兼容旧 title/subtitle 但勿填反主次",
    },
    "status_track": {
        "logic_relation": "总体状态分布与瓶颈定位。风险组仅含 delayed 或 lagging 时标滞后，仅含 blocked 时标阻塞，其余标风险。显式 group_labels 优先",
        "when_to_use": ["项目例会首图交代“总体受控、风险仅集中在哪 1 项”", "作为左辅 33% 竖向全局锚点定位右侧甘特或排障焦点"],
        "when_not_to_use": ["需要展示各任务真实起止日期与持续条长时改用 ui.gantt_roadmap"],
        "pair_with": ["右主 ui.gantt_roadmap（局部深挖滞后路径）", "右主 ui.fork_paths（拆解唯一风险的处理路径）"],
        "focus_cue": "受控项全部黑灰退居背景，只把 1–2 个真实阻塞项标为 risk 红并挂 callout",
    },
    "fork_paths": {
        "logic_relation": "现状 → 核心症结 → 2–3 条互斥处理路径对比 → 差异化结果的因果分岔论证",
        "when_to_use": ["决策汇报核心页：论证“维持现状会出什么问题 vs 执行推荐方案如何化险”", "右主 65% 解剖左侧全局占比中的主要矛盾"],
        "when_not_to_use": ["需要多级是/否级联准入判断时改用 ui.decision_tree；纯步骤流转用 ui.process_flow；严禁硬改 4 列 headers 把它扭成“内外并行双线汇合图”（固定物理列为 起点→症结→路径→结果，并行双线汇合改用 ui.swimlane_flow 或 ui.custom_svg）"],
        "pair_with": ["左辅 ui.composition_bar（标出问题项在全局的比重）", "左辅 ui.status_track（标出问题项在全盘的位置）"],
        "focus_cue": "仅 1 条推荐路径标 tone=recommend + tag='建议'，1 条反面路径标 tone=risk，其余中性；headers 须严格对应 4 列物理结构，防栏头与下方卡片错位",
    },
    "interval_timeline": {
        "logic_relation": "按真实日期/天数间隔排布的关键时点、动作与责任方（间距即紧迫度）",
        "when_to_use": ["汇报收口页交代未来 1–4 周下一步安排", "作为右辅 34% 纵向时间轴承接左侧战略/架构的落地节奏"],
        "when_not_to_use": ["任务存在长周期并行条长与基线对比时改用 ui.gantt_roadmap"],
        "pair_with": ["左主 ui.house_pillars", "左主 ui.architecture_frame", "左主 ui.budget_bridge"],
        "focus_cue": "只给最紧迫的第 1 个决定性死线设置 emphasis=true（强调蓝），其余保持深灰",
    },
    "composition_bar": {
        "logic_relation": "整体与局部的比例构成（严格校验各部分之和等于总额，零虚构占比）",
        "when_to_use": ["预算/成本/收入/工时构成占比", "作为左辅 33% 竖向整体定位条，标出右侧局部解剖对象在全局的分量"],
        "when_not_to_use": ["需要展示从期初到期末的增减变动过程时改用 ui.budget_bridge"],
        "pair_with": ["右主 ui.fork_paths", "右主 ui.decision_tree", "右主 ui.process_flow"],
        "focus_cue": "仅把作为主要矛盾的 1 个分项标 tone=focus 或 risk，其余构成块退居灰阶梯度",
    },
    "process_flow": {
        "logic_relation": "端到端业务/审批流转（起止节点 + 处理步骤 + 菱形条件判断 + 异常分支）",
        "when_to_use": ["解释订单审核、风控拦截、变更审批或系统主链路及异常处理分支"],
        "when_not_to_use": ["重点在明确跨部门责任边界交接时改用 ui.swimlane_flow；仅关心二元决策结论树用 ui.decision_tree"],
        "pair_with": ["左辅 ui.composition_bar（标明异常流占比）", "左主 ui.architecture_frame（总览后局部展开链路）"],
        "focus_cue": "主干常规步骤保持白底黑框，仅把关键判断菱形标 focus、异常阻断分支标 risk",
    },
    "swimlane_flow": {
        "logic_relation": "纯组织纵轴（单级部门或两级嵌套「主体 | 部门/角色」）× 纯流程阶段横轴（列）的严格正交跨部门交接矩阵（IT 工具下沉至独立 system_strip 底栏）",
        "when_to_use": ["多主体/多部门协同割接、跨团队审批权责切分、定位卡在哪个主体/部门的哪一阶段", "同时出现多个法人主体与下属部门时，启用 lanes[].group 自动竖向合并主体列，并将飞书/ERP/Excel 等载体下沉至 system_strip"],
        "when_not_to_use": ["单一团队内部流程无跨角色交接时改用 ui.process_flow；严禁把法人主体、内部部门、阶段动词（发起/实施/决策）与 IT 工具混塞在同一行标题列"],
        "pair_with": ["上辅 ui.status_track", "右辅 ui.interval_timeline"],
        "focus_cue": "纵横轴维度严格正交不混排；常规交接节点灰白处理，仅把卡点责任节点标 risk、关键增量/放行节点标 focus",
    },
    "house_pillars": {
        "logic_relation": "战略屋 / 房型顶层设计（屋顶总目标 + 横梁原则 + 2–4 核心支柱 + 共享地基 + 跨层治理侧栏）",
        "when_to_use": ["年度规划、组织治理蓝图、平台建设顶层方法论总览"],
        "when_not_to_use": ["表达技术调用层级与子域拆分时改用 ui.architecture_frame；表达因果分岔用 ui.fork_paths"],
        "pair_with": ["右辅 ui.interval_timeline（蓝图配落地时点）", "右辅 ui.kpi_strip"],
        "focus_cue": "屋顶与地基沉稳深灰，只给本期最关键的 1 根支柱设 highlight=true，禁止所有支柱全亮",
    },
    "architecture_frame": {
        "logic_relation": "2–5 层技术/业务系统架构（层内子域分组 + 层间调用流 + 左右贯穿安全/运维竖栏）",
        "when_to_use": ["IT 系统架构评审、中台分层能力边界、说明本期改造切在架构哪一层"],
        "when_not_to_use": ["纯商业战略愿景与支柱模型用 ui.house_pillars；单条业务流转用 ui.process_flow"],
        "pair_with": ["右辅 ui.decision_tree（改造层准入条件）", "右辅 ui.process_flow（局部链路放大）"],
        "focus_cue": "非改造层统一黑灰白，仅把本期核心改造层标 tone=focus（强调蓝）或风险层标 risk",
    },
    "tree_diagram": {
        "logic_relation": "层级隶属与 MECE 拆解（top_down 组织/目标树，left_right 议题/指标因子拆解树）",
        "when_to_use": ["利润/降本目标逐层 MECE 拆解", "项目治理组织架构与汇报线", "故障根因多叉展开"],
        "when_not_to_use": ["分支代表严格“是/否”条件判断闸门时改用 ui.decision_tree"],
        "pair_with": ["左辅 ui.composition_bar", "右辅 ui.interval_timeline"],
        "focus_cue": "根节点深色定调，仅对决定主要贡献或唯一风险的 1 条枝干标 focus/risk，其余枝叶保持浅灰",
    },
    "decision_tree": {
        "logic_relation": "二元条件判断闸门（问题节点 → 明确是/否分支 → 差异化放行/拦截结论）",
        "when_to_use": ["分阶段放款闸门、故障分级排障分流、灰度发布准入标准"],
        "when_not_to_use": ["多维并列因素拆解（非是非判断）用 ui.tree_diagram；单一症结的两方案权衡用 ui.fork_paths"],
        "pair_with": ["左主 ui.architecture_frame", "左主 ui.budget_bridge（预算桥配放款闸门）"],
        "focus_cue": "推荐放行叶节点标 recommend，终止/熔断叶节点标 risk，中间条件保持白底黑框",
    },
    "cycle_loop": {
        "logic_relation": "3–6 阶段顺时针持续演进与正反馈循环（中心核 + 环路阶段 + 对称外挂说明）",
        "when_to_use": ["PDCA 持续质量改进、数据治理演进机制、增长/运营复用飞轮"],
        "when_not_to_use": ["一次性有明确起止终点的线性项目用 ui.process_flow 或 ui.gantt_roadmap"],
        "pair_with": ["右辅 ui.kpi_strip", "下辅 ui.callout_banner"],
        "focus_cue": "仅把当前阶段或最薄弱的 1 个环节标 tone=focus/risk，避免整个圆环五颜六色",
    },
    "quadrant_matrix": {
        "logic_relation": "二维正交坐标定位与优先级四象限分层（真实 0–100 坐标 + 象限行动策略）",
        "when_to_use": ["需求/项目按价值×可行性排优先级", "风险按概率×影响定位", "客户/区域分层经营"],
        "when_not_to_use": ["无法给出两项清晰连续坐标维度时，不要伪造坐标，改用 ui.decision_matrix"],
        "pair_with": ["右辅 ui.interval_timeline（高优象限的落地排期）", "ui.evidence_table"],
        "focus_cue": "只对 1 个主攻象限设 focus_quadrant，优先落地项标 focus、红线项标 risk，常规项灰黑",
    },
    "workstream_roadmap": {
        "logic_relation": "多条线并行季度/阶段路线图（工作流 × 周期跨列交付条 + 当前期高亮 + 阶段闸门）",
        "when_to_use": ["年度/三年多条线战略与研发路线图（无须精确到日）", "跨季度呈现 3–5 条工作流的协同节奏与阶段门槛"],
        "when_not_to_use": ["需要精确到日期的基线延期天数（+N天）、进度百分比与任务依赖箭头时改用 ui.gantt_roadmap"],
        "pair_with": ["上辅 ui.kpi_strip", "左辅 ui.status_track"],
        "focus_cue": "仅高亮 current_period 当前所处周期，并把 1–2 个阻塞交付条标 risk 或当期主攻条标 focus",
    },
    "chevron_flow": {
        "logic_relation": "端到端价值链 / 阶段递进大箭头（3–6 咬合阶段 + 下挂关键动作与指标）",
        "when_to_use": ["核心业务价值链总览（如获客→校验→复核→结算）", "产品/项目分阶段演进及各阶段核心指标"],
        "when_not_to_use": ["含条件判断分支或异常回流时改用 ui.process_flow；跨部门交接用 ui.swimlane_flow"],
        "pair_with": ["上辅 ui.composition_bar", "下辅 ui.callout_banner"],
        "focus_cue": "常规阶段统一深灰递进，只把本期核心改造或瓶颈所在的 1 个大箭头标 focus/risk",
    },
    "funnel_flow": {
        "logic_relation": "多阶段递减漏斗转化（比例梯形 + 自动步进转化率 + 总转化 + 流失瓶颈定位）",
        "when_to_use": ["销售线索/用户激活/审批筛选/数据清洗的逐层转化与流失归因", "作左辅定位最大流失层，右主拆解改进方案"],
        "when_not_to_use": ["各阶段数值非单调递减或属于并行独立构成占比时改用 ui.composition_bar 或柱图"],
        "pair_with": ["右主 ui.fork_paths（针对最大流失层做方案对比）", "右主 ui.process_flow"],
        "focus_cue": "常规漏斗层采用单色深浅灰阶，仅对流失最陡的 1 层标 risk、最终目标层标 focus",
    },
    "venn_overlap": {
        "logic_relation": "2–3 集合重叠与核心交集定位（各自独立边界 + 交集落脚点）",
        "when_to_use": ["明确同时满足 2–3 项约束条件的一期优先落脚点", "产品能力/组织职责的重合区定位"],
        "when_not_to_use": ["集合间需要精确面积比例或超过 3 个维度时改用 ui.quadrant_matrix 或 ui.decision_matrix"],
        "pair_with": ["右辅 ui.interval_timeline（核心交集区的落地时点）", "右辅 ui.evidence_table"],
        "focus_cue": "外围圆保持柔和低饱和度灰/蓝细边，把视觉重心集中在中间实色 intersection 交集标牌",
    },
    "as_is_to_be": {
        "logic_relation": "假设性推演的显式对比论证（As-Is 现状基线 → 干预动作与前提假设 → To-Be 测算目标态）",
        "when_to_use": ["凡涉及‘采取方案后预期提升至 XX%’的假设性论证页", "运营优化测算、流程改造前后收益对比"],
        "when_not_to_use": ["仅汇报已发生现状而无明确干预与假设前提时，改用漏斗/构成/状态图，绝不虚构 To-Be"],
        "pair_with": ["前页 ui.funnel_flow 或 ui.status_track（先证现状，再做 As-Is/To-Be 推演）", "后页 ui.decision_ask"],
        "focus_cue": "As-Is 沉稳深灰+红点卡点，中间前提假设必须虚线标明边界，To-Be 蓝顶加‘测算’标",
    },
    "decision_ask": {
        "logic_relation": "重要性分级决策与资源请示（P0 首要拍板主焦点卡 → P1 配套授权次卡 → 底部轻量协调条，天然打破平权表格错觉）",
        "when_to_use": ["需领导拍板、审批预算/人力/跨部门资源的汇报核心页或末页，突出最重要的一项 P0 决策及其不决后果"],
        "when_not_to_use": ["纯同步汇报无任何拍板或资源诉求时不硬凑决策页；需领导拍板/要资源时严禁用平权 evidence_table 或 variant='table'"],
        "pair_with": ["前页 ui.as_is_to_be 或 ui.fork_paths"],
        "focus_cue": "P0 首要拍板占顶部主焦点（62:38 决策建议 + 红框不决后果）；P1 次级授权退居下方灰底次卡；协调支持压缩在页底细条",
    },
    "step_sequence": {
        "logic_relation": "编号线性/S形执行步序（01–06 步骤 + 顺次箭头 + 交付要点 + 责任与时点闸门）",
        "when_to_use": ["项目割接实施步序、标准作业 SOP、4–6 步清晰落地动作及每步门槛"],
        "when_not_to_use": ["存在条件判断分叉与异常回流时改用 ui.process_flow；跨部门并行交接改用 ui.swimlane_flow"],
        "pair_with": ["ui.badge_row", "ui.decision_ask"],
        "focus_cue": "常规步骤黑白灰，只给当前最紧迫卡点步标 risk 或主攻步标 focus",
    },
    "sequence_diagram": {
        "logic_relation": "UML 参与者生命线与跨系统/跨角色调用时序（同步请求、内部判定与异步回执）",
        "when_to_use": ["系统接口调用时序、风控前置拦截与异常冻结回执链路、跨角色审批流转顺序"],
        "when_not_to_use": ["仅展示日期进度跨度时改用 ui.interval_timeline 或 ui.gantt_roadmap"],
        "pair_with": ["ui.architecture_frame", "ui.swimlane_flow"],
        "focus_cue": "常规调用黑灰线，仅把核心校验/异常拦截消息箭头标 focus 或 risk",
    },
    "fishbone_cause": {
        "logic_relation": "鱼骨多维根因归因（4–6 根因果主骨与细分子因汇流向右侧唯一核心问题）",
        "when_to_use": ["故障复盘根因剖析、转化率偏低/成本超支的人机料法环多维归因"],
        "when_not_to_use": ["已锁定唯一症结并需对比方案后果时改用 ui.fork_paths"],
        "pair_with": ["前页 ui.funnel_flow 或 ui.ft_chart", "后页 ui.bridge_gap"],
        "focus_cue": "非主要根因主骨保持深灰，只把决定 60%+ 问题的主要矛盾主骨标红 risk",
    },
    "porter_value_chain": {
        "logic_relation": "波特价值链（顶部横贯支撑活动 + 底部咬合基本价值活动 + 右侧总产出/利润箭头）",
        "when_to_use": ["端到端业务价值链降本增效剖析、识别支撑体系与一线核心链路的改造切入点"],
        "when_not_to_use": ["无需区分支撑活动与基本活动、仅需单排阶段大箭头时改用 ui.chevron_flow"],
        "pair_with": ["ui.budget_bridge", "ui.house_pillars"],
        "focus_cue": "仅高亮本期重点改造的 1 条支撑活动与 1 个基本环节，其余保持中性灰黑",
    },
    "org_chart": {
        "logic_relation": "治理组织架构（单顶层决策机构 + 虚线监督/顾问 + 实线执行工作组权责与编制）",
        "when_to_use": ["重大项目指挥体系、跨部门割接治理权责切分、组织重组汇报线"],
        "when_not_to_use": ["非组织汇报而是业务因子/成本 MECE 拆解时改用 ui.tree_diagram"],
        "pair_with": ["ui.swimlane_flow", "ui.workstream_roadmap"],
        "focus_cue": "顶层与常规组沉稳深灰，只把本期关键瓶颈/主攻工作组标蓝 focus",
    },
    "mind_map": {
        "logic_relation": "双翼放射思维导图（核心议题居中向左右 4–6 条主干枝与二级子节点发散）",
        "when_to_use": ["顶层专题能力全景发散、项目多维治理抓手一页概览、专题议题框架展开"],
        "when_not_to_use": ["需要严格因果先后或条件判断时改用 ui.process_flow 或 ui.decision_tree"],
        "pair_with": ["ui.kpi_strip", "ui.decision_ask"],
        "focus_cue": "仅对 1–2 个关键主攻/风险分支标 focus/risk，其余保持中性灰框",
    },
    "pyramid_tiers": {
        "logic_relation": "3–5 层金字塔分层支撑模型（左侧梯形层级 + 右侧引线指标与动作卡）",
        "when_to_use": ["客户金字塔分层运营、能力成熟度分级、目标—策略—底座自底向上支撑"],
        "when_not_to_use": ["各层存在递减转化率流失计算时改用 ui.funnel_flow"],
        "pair_with": ["ui.ft_chart", "ui.interval_timeline"],
        "focus_cue": "常规层使用渐变深灰阶，仅主攻层设 tone=focus 或 risk",
    },
    "onion_layers": {
        "logic_relation": "3–4 层嵌套同心圆 / 洋葱圈层（外圈大盘 → 中圈过滤 → 最内核心落脚点）",
        "when_to_use": ["TAM/SAM/SOM 市场空间圈层、安全纵深防御边界、核心能力向生态外延"],
        "when_not_to_use": ["表达多条件独立重叠交集时改用 ui.venn_overlap"],
        "pair_with": ["ui.funnel_flow", "ui.decision_ask"],
        "focus_cue": "外圈浅灰递增，视觉焦点牢牢锁定在最内层实色核心圈",
    },
    "value_matrix": {
        "logic_relation": "2×2（SWOT/BCG）或 3×3（GE 麦肯锡九宫格/风险热力）离散战略方格矩阵",
        "when_to_use": ["SWOT 态势梳理、业务组合九宫格、风险概率×影响离散 9 格定位"],
        "when_not_to_use": ["实体带有精确 0–100 连续二维坐标时改用 ui.quadrant_matrix"],
        "pair_with": ["ui.interval_timeline", "ui.decision_ask"],
        "focus_cue": "只对 1–2 个核心行动格（速赢/攻坚）施以浅底强调条，其余方格留白退后",
    },
    "bridge_gap": {
        "logic_relation": "差距弥合桥（左当前现状 → 中下红框核心断层 + 中上 2–4 项破局举措 → 右目标态）",
        "when_to_use": ["经营目标差距分析（Gap Analysis）、转型跨越能力断层的行动蓝图"],
        "when_not_to_use": ["需要显式列明假设前提边界与反方拆驳辩论时改用 ui.as_is_to_be"],
        "pair_with": ["前页 ui.fishbone_cause", "后页 ui.gantt_roadmap"],
        "focus_cue": "左现状深灰、中下断层虚线红框、中上仅高亮最核心 1 项破局举措、右目标强调蓝",
    },
    "entity_topology": {
        "logic_relation": "多主体/多系统网状关系拓扑（宿主内嵌子单元 + 颜色/线型语义正交连线 + 居中状态胶囊，彻底取代白板红蓝手绘大圈）",
        "when_to_use": ["跨主体/母子公司/合资伙伴间的单主体 vs 双主体联络拓扑", "多系统集成与边界演进（已连通 / 确认待建 / 潜在未连）"],
        "when_not_to_use": ["只有单中心一对多辐射时用 ui.hub_spoke；按固定先后流程阶段交接时用 ui.swimlane_flow"],
        "pair_with": ["右辅 ui.dimension_compare", "后页 ui.relationship_matrix", "ui.as_is_to_be"],
        "focus_cue": "用箭头颜色编码归属/范围（红=特定机制范围，蓝=新增待建，深灰=常规活跃）、用线型编码状态（实线=已连，虚线=潜在或待建），严禁在图上叠画粗笨大圆圈",
    },
    "dimension_compare": {
        "logic_relation": "多对象 × 多维度结构化横向对比（顶部投影对象卡 + 5 点评分 + 语义状态胶囊 + 焦点列高亮）",
        "when_to_use": ["横向对比 2–5 条产品线、车型平台、运营模式、组织架构或供应商在 3–7 个维度上的差异", "比纯文字明细表更直观地揭示多维优劣与治理差异"],
        "when_not_to_use": ["严禁用于「IF 触发情形 → THEN 处置与时效 → 审批归属」条件分级分流规则（必须改用 ui.triage_flow）", "严禁在行内用管道符 | 拼凑多轴复合假维度（如把时效+前提+审批方塞进同一行）或让首行复述列标题；纯核算账目用 ui.evidence_table"],
        "pair_with": ["左主 ui.entity_topology", "后页 ui.decision_ask"],
        "focus_cue": "每行/每列必须是单一纯粹维度（格即交汇）；仅对目标/推荐的 1 列主体设 tone='focus' 施以浅蓝底洗色，其余对象保持中性白灰",
    },
    "relationship_matrix": {
        "logic_relation": "多事物两两关联 / 依赖 / 协作边界映射矩阵（支持 N×N 对称实体矩阵与 M×N 交叉依赖表）",
        "when_to_use": ["清晰盘点 3–6 个主体/系统之间两两属于内部协作、关联方协作、确认待建还是暂不参与", "跨主体 RACI 与接口边界总览"],
        "when_not_to_use": ["需要空间方位与内嵌隶属感时优先用 ui.entity_topology；连续坐标定位用 ui.quadrant_matrix"],
        "pair_with": ["前页 ui.entity_topology（左图看拓扑，后页或右辅看全量两两矩阵）", "ui.decision_ask"],
        "focus_cue": "对称方阵对角线设 tone='self' 退灰，仅突出需要新建或存在断层的关联格（focus 蓝 / risk 红）",
    },
    "form_template": {
        "logic_relation": "原生载体保真照搬（将可直接落地的审批表单、申请单模板、签核清单元素按真实企业单据样式原样呈现）",
        "when_to_use": ["原资料包含明确可落地使用的申请表单/审批单模板（如飞书审批单、ITSM 提单、准入检查单）且听众需要按此核验字段或直接照单实施", "需要完整保留原字段、选项、填报说明与签核项，并原地标红草稿笔误/待定口径"],
        "when_not_to_use": ["纯制度说明、限额分级、跨角色流程交接、利弊权衡或定量对比必须转为直观图示（如 dimension_compare/swimlane_flow/fork_paths），严禁滥用表单或表格照搬政策正文"],
        "pair_with": ["前页 ui.swimlane_flow（先用正交泳道讲清谁在何时审批，再原样展示填报表单）", "ui.slide_header", "ui.source_footer"],
        "focus_cue": "深灰顶栏定单据边界，全部常规字段保持黑灰白可读单据样式，仅对紧急升级选项或原稿笔误/待定项用 10% 以内风险红标出",
    },
    "triage_flow": {
        "logic_relation": "多分支条件分级分流（IF 触发情形 → THEN 处置动作与时效边界 → 审批/归口聚合）",
        "when_to_use": ["按 A/B/C/D 等互斥申请情形、故障等级、客户分层或例外场景执行差异化处置与分级审批", "需要直观区分“哪些情形留在常规内审收口、哪类情形触发红线升级审批”"],
        "when_not_to_use": ["评估平行竞品/方案/产品线的多维优劣横评用 ui.dimension_compare；仅有二元是/否级联判断用 ui.decision_tree；多角色跨阶段交接流程用 ui.swimlane_flow"],
        "pair_with": ["上辅 ui.kpi_strip（顶部给基准限额/规模快照，下方展开超限四类分级分流）", "后页 ui.swimlane_flow"],
        "focus_cue": "常规内审规则轨保持黑灰白，右栏自动合并共享审批方；仅高亮 1 条最常见/推荐通道（focus 蓝）与 1 条红线升级通道（risk 红）",
    },
    "business_capability_map": {
        "logic_relation": "无屋顶业务能力域分组与子能力成熟度映射（消除无真屋顶/地基时强套战略屋 house_pillars）",
        "when_to_use": ["盘点 2–5 个业务能力域下的子能力版图、现状成熟度与本期重点建设卡点", "存在共享底层支撑但不具备“顶层战略屋顶→支柱因果支撑”隐喻的框架总览"],
        "when_not_to_use": ["纯 IT 技术分层用 ui.architecture_frame；具备真实因果屋顶与地基的战略宣贯用 ui.house_pillars；存在先后流转关系用 ui.step_sequence"],
        "pair_with": ["ui.slide_header", "后页 ui.workstream_roadmap", "ui.decision_ask"],
        "focus_cue": "80% 常规能力保持中性灰白，仅对本期主攻能力标蓝（focus）、唯一短板瓶颈标红（risk）",
    },
    "state_transition": {
        "logic_relation": "有限状态机生命周期流转（初始态 → 常规/风险态 → 终态，含触发事件、守卫条件、回退与自环）",
        "when_to_use": ["说明单一核心业务对象（工单、审批单、订单、配额、缺陷）在不同状态间因何触发切换及如何驳回重开", "需要明确区分终态与可回退中间态"],
        "when_not_to_use": ["强调多部门并行分工与交接用 ui.swimlane_flow；纯线性步骤手册用 ui.step_sequence；强调闭环持续增长飞轮用 ui.cycle_loop"],
        "pair_with": ["ui.triage_flow", "ui.form_template", "ui.kpi_strip"],
        "focus_cue": "初始态用实心起始圆点、终态用双边框，主推进路径深灰/焦点蓝，驳回/异常回退边用虚线红",
    },
    "small_multiples": {
        "logic_relation": "同尺度小倍图多面板并列对比（共享统一纵轴刻度 + 参考基线 + IBCS 情景与极性语义）",
        "when_to_use": ["同口径对比 2–6 个部门、区域、产线或产品线的趋势、分布或正负偏差（杜绝多条折线缠绕成意大利面）", "需要在单页内一眼对齐跨主体高低差异与警戒基线"],
        "when_not_to_use": ["仅有单个主体构成拆解用 ui.composition_bar；跨期增减归因用 ui.budget_bridge；多主体量纲不同严禁强行共用刻度"],
        "pair_with": ["ui.kpi_strip", "ui.callout_banner", "ui.evidence_table"],
        "focus_cue": "全页面板强制共享同一 Y 轴尺度与基线，仅高亮 1–2 个标杆或告警面板，其余保持深灰基准色",
    },
    "raci_matrix": {
        "logic_relation": "跨角色×活动 RACI 权责唯一问责矩阵",
        "when_to_use": ["明确跨部门多项交付物的执行(R)、唯一终责(A)、协同(C)、知会(I)分工", "配合 table_style 切换黑框全描边白底或黑底线白底等出版风格"],
        "when_not_to_use": ["需要呈现先后时间顺序与流转瓶颈时改用 ui.swimlane_flow"],
        "pair_with": ["ui.swimlane_flow", "ui.decision_ask"],
        "focus_cue": "仅用语义圆徽章区分 R/A/C/I，突出唯一终责 A（风险红）与执行 R（主蓝），其余保持极简黑白表框",
    },
    "swot_grid": {
        "logic_relation": "内部优劣 × 外部机威四象限战略诊断",
        "when_to_use": ["战略立项、竞品盘点或业务复盘中系统呈现 S/W/O/T 四维判断"],
        "when_not_to_use": ["需要连续坐标打点排序时改用 ui.quadrant_matrix"],
        "pair_with": ["ui.decision_ask", "ui.okr_cascade"],
        "focus_cue": "用统一卡片皮肤（如 solid_outline_white 或 bottom_rule_white）保持整洁，仅突出关键短板与机会",
    },
    "risk_heatmap": {
        "logic_relation": "概率 × 影响二维风险热力定位与缓解联动",
        "when_to_use": ["治理/立项/审计评审中定位高概率高影响红区风险并挂接缓解措施"],
        "when_not_to_use": ["仅有 1–3 条风险无概率/影响评分时改用 ui.risk_mitigation_rows"],
        "pair_with": ["ui.decision_ask", "ui.callout_banner"],
        "focus_cue": "高危红区气泡醒目标号，右侧清单只写可验证缓解动作",
    },
    "maturity_ladder": {
        "logic_relation": "L1–L5 阶梯式能力成熟度演进与水位定位",
        "when_to_use": ["交代组织/平台/治理体系的当前成熟度水位与目标跨越路径"],
        "when_not_to_use": ["纯项目具体日期排期改用 ui.gantt_roadmap 或 ui.workstream_roadmap"],
        "pair_with": ["ui.business_capability_map", "ui.workstream_roadmap"],
        "focus_cue": "常规台阶退居灰白，仅高亮当前水位与目标水位胶囊",
    },
    "okr_cascade": {
        "logic_relation": "顶层目标 → 量化 KR 进度 → 关键举措的垂直穿透",
        "when_to_use": ["季度/年度目标拆解、经营复盘与关键结果达成跟踪"],
        "when_not_to_use": ["组织汇报架构用 ui.org_chart；多方案对比用 ui.option_cards"],
        "pair_with": ["ui.kpi_strip", "ui.kanban_board"],
        "focus_cue": "滞后 KR 标红预警，其余 KR 用中性主色显示进度条",
    },
    "service_blueprint": {
        "logic_relation": "客户旅程 × 前台/后台/支撑系统分层服务蓝图（含互动线与可见线）",
        "when_to_use": ["服务体验优化、跨端业务交付或 IT 支撑与前台体验联动分析"],
        "when_not_to_use": ["单纯部门审批交接改用 ui.swimlane_flow；系统接口报文调用改用 ui.sequence_diagram"],
        "pair_with": ["ui.swimlane_flow", "ui.vsm_flow"],
        "focus_cue": "两条虚线（互动线/可见线）构成结构主轴，凸显前后台脱节处",
    },
    "vsm_flow": {
        "logic_relation": "精益价值流（信息控制 + 工序加工 + 等待库存 + 锯齿周期时间线）",
        "when_to_use": ["制造、供应链或研发交付瓶颈诊断，需对比增值时间（VA）与等待浪费（Lead Time）"],
        "when_not_to_use": ["无周期/等待量化数据时改用 ui.chevron_flow 或 ui.step_sequence"],
        "pair_with": ["ui.kpi_strip", "ui.as_is_to_be"],
        "focus_cue": "仅高亮唯一瓶颈工序（bottleneck=true 标红）与底部增值占比总览",
    },
    "kanban_board": {
        "logic_relation": "状态列分布与在制品（WIP）瓶颈墙",
        "when_to_use": ["项目例会、迭代推进与阻塞项跟踪"],
        "when_not_to_use": ["需要严格时间跨度与前置依赖时改用 ui.gantt_roadmap"],
        "pair_with": ["ui.kpi_strip", "ui.okr_cascade"],
        "focus_cue": "常规列中性灰白，阻塞列与风险卡片以语义红突出",
    },
    "option_cards": {
        "logic_relation": "2–4 套候选方案/档位的非平权对比与推荐聚焦",
        "when_to_use": ["立项方案比选、供应商/套餐档位对比、预算版本取舍"],
        "when_not_to_use": ["超过 5 个维度精细核对改用 ui.dimension_compare 或 ui.evidence_table"],
        "pair_with": ["ui.decision_ask", "ui.pros_cons_balance"],
        "focus_cue": "仅推荐方案列亮主色边框与推荐徽章，其余候选退居灰白",
    },
    "pros_cons_balance": {
        "logic_relation": "单一决策的正负两面收益/风险双栏权衡与底条收口",
        "when_to_use": ["重大决策前的利弊对比、风险收益权衡与边界交代"],
        "when_not_to_use": ["3 套以上多方案并列比选改用 ui.option_cards"],
        "pair_with": ["ui.decision_ask", "ui.option_cards"],
        "focus_cue": "左绿右红克制点缀符号，底条给出唯一收口结论",
    },
    "organic_split_focus": {
        "logic_relation": "全局盘面/唯一症结 → 非线性视线牵引 → 唯一破局动作（有机 S 曲线双区聚焦）",
        "when_to_use": ["需要打破刻板多栏卡片、用视觉动线将高层注意力从唯一症结直引至唯一核心破局动作的汇报页"],
        "when_not_to_use": ["多方案平权对比改用 ui.option_cards 或 ui.dimension_compare"],
        "pair_with": ["ui.kpi_strip", "ui.decision_ask"],
        "focus_cue": "左区仅症结卡标红、中间 S 曲线柔和分隔、红色贝塞尔牵引弧直指右区主动作卡",
    },
    "milestone_wave": {
        "logic_relation": "阶段演进波浪 / S-Curve 爬坡拐点与里程碑节奏",
        "when_to_use": ["战略三阶段/四阶段演进、技术成熟度 S 曲线、年度里程碑爬坡汇报"],
        "when_not_to_use": ["需要严格按日历天数比例排期或展示前置依赖时改用 ui.interval_timeline 或 ui.gantt_roadmap"],
        "pair_with": ["ui.kpi_strip", "ui.okr_cascade"],
        "focus_cue": "光滑曲线承载演进势能，仅高亮唯一关键拐点阶段（highlight=true）",
    },
    "issue_tree": {
        "logic_relation": "MECE 横向议题拆解树（主要矛盾 → 互斥穷尽分支 → 右对齐证据/动作列）",
        "when_to_use": ["麦肯锡式根因拆解、BD 主要矛盾与子假设展开、成本/收入驱动因子分解"],
        "when_not_to_use": ["发散型头脑风暴用 ui.mind_map；严格二元是非决策门用 ui.decision_tree"],
        "pair_with": ["ui.evidence_table", "ui.decision_ask"],
        "focus_cue": "仅高亮主矛盾分支（highlight=true），其余分支保持中性灰白以凸显主次",
    },
    "bpmn_gateway_flow": {
        "logic_relation": "规范 BPMN 流程（起止事件 + XOR/AND 菱形网关 + A* 避障回退环）",
        "when_to_use": ["含明确条件分支网关、跨轨升级支路与打回返工闭环的审批或业务流程"],
        "when_not_to_use": ["无网关的简单线性步骤用 ui.step_sequence；超过 3 个角色协同泳道用 ui.swimlane_flow"],
        "pair_with": ["ui.triage_flow", "ui.raci_matrix"],
        "focus_cue": "主流程中性黑框、关键审批卡亮主色、打回返工环用红色避障虚线标明",
    },
    "causal_loop": {
        "logic_relation": "系统动力学正负反馈因果回路（R+ 增强飞轮 / B- 调节抑制回路）",
        "when_to_use": ["剖析非线性增长飞轮、恶性占池循环或延迟反馈系统根因（全稿曲线限 1–2 页）"],
        "when_not_to_use": ["无因果极性的普通顺序循环用 ui.cycle_loop；单向流程用 ui.step_sequence"],
        "pair_with": ["ui.issue_tree", "ui.organic_split_focus"],
        "focus_cue": "中心极性徽章点明回路性质，仅 1 处源头症结节点标红高亮",
    },
    "executive_dashboard": {
        "logic_relation": "一页纸高管 RAG 信号灯全盘追踪（KPI + 红黄绿状态 + 唯一升级项）",
        "when_to_use": ["周报、月报、项目群执委会一页汇总全盘健康度与升级阻塞"],
        "when_not_to_use": ["无红黄绿分级且仅展示 3–5 项单值指标时直接用 ui.kpi_strip"],
        "pair_with": ["ui.decision_ask", "ui.gantt_roadmap"],
        "focus_cue": "仅红色阻塞行浅红底高亮，与底部唯一升级求助栏形成视觉呼应",
    },
    "governance_escalation": {
        "logic_relation": "L1–L4 分级授权阶梯与逐级升级路径",
        "when_to_use": ["明确不同额度/风险级别的审批权限、SLA 响应时限与升级边界"],
        "when_not_to_use": ["矩阵式跨角色逐活动权责分配用 ui.raci_matrix；互斥条件分流用 ui.triage_flow"],
        "pair_with": ["ui.triage_flow", "ui.raci_matrix"],
        "focus_cue": "阶梯逐级升高体现权责递增，常规核心层级亮主色、最高联审层以风险红压轴",
    },
    "data_lineage_flow": {
        "logic_relation": "端到端 3–4 层多对多数据/系统血缘流向",
        "when_to_use": ["IT 架构、数据中台、监控指标溯源与系统集成链路汇报"],
        "when_not_to_use": ["纯静态能力模块清点用 ui.business_capability_map；单线三步转换用 ui.input_platform_output"],
        "pair_with": ["ui.architecture_frame", "ui.executive_dashboard"],
        "focus_cue": "常规血缘中性灰线，主链路或断裂风险链路以主色/红色实虚线突出",
    },
    "editorial_split": {
        "logic_relation": "结构化业务论点 × AI 手画概念原画/机制插图的双栏图文共鸣",
        "when_to_use": ["抽象产品机制、业务场景转型、空间隐喻或方法论阐释，需要高质量概念插画辅助理解与提振视觉质感"],
        "when_not_to_use": ["严禁用插画替代量化数据图表（用 ui.ft_chart）、严禁替代精细核算表/审批单（用 ui.evidence_table/ui.form_template）"],
        "pair_with": ["ui.slide_header", "ui.source_footer"],
        "focus_cue": "文字侧仅 1 张核心论点卡标 focus/risk，插画配色与全稿主辅色统一",
    },
    "annotated_illustration": {
        "logic_relation": "干净概念原画/物理剖面图 + 引擎精确引线与原生 PowerPoint 批注拆解",
        "when_to_use": ["复杂物理设备、硬件/软硬协同架构、业务现场剖面或机制图需拆解 2–6 个关键部件/机制点"],
        "when_not_to_use": ["禁止把所有长文字塞进 SVG 内部导致缩放不可读；标准组织/流程拓扑优先用参数化弹性积木"],
        "pair_with": ["ui.slide_header", "ui.callout_banner"],
        "focus_cue": "原画本身少字或无字，全部核心解读交由两侧原生批注卡与靶点引线承担，仅 1–2 个关键靶点用强调色",
    },
    "hero_backdrop": {
        "logic_relation": "氛围原画底图 + 高对比度半透明遮罩承载封面、章节过渡或战略愿景锚点",
        "when_to_use": ["报告封面、核心章节开篇、重大转型/战略愿景定调页（全稿克制使用 1–2 页）"],
        "when_not_to_use": ["企业母版 Theme Pack 已锁定封面/背景装饰时严禁覆盖冲突；常规分析论证页不用满幅背景图"],
        "pair_with": ["ui.source_footer"],
        "focus_cue": "遮罩只占一侧（scrim_side=left/right/bottom）留出原画视觉呼吸窗，引擎自动校验文字对比度 ≥4.5:1",
    },
    "spot_card_grid": {
        "logic_relation": "2–4 项并列核心支柱/场景/原则，每项配一枚风格统一的定制微插画",
        "when_to_use": ["确有具象空间隐喻或产品机制画面需要轻量矢量微插画辅助理解的 2–4 项核心支柱页"],
        "when_not_to_use": ["普通行政/党建/文档清单或纯文字并列要点严禁用 spot_card_grid 硬画深底几何简笔画（改用 ui.card_grid / ui.option_cards / ui.evidence_table + 内置语义 icon）；存在先后步骤用 ui.step_sequence；量化对比用 ui.ft_chart"],
        "pair_with": ["ui.slide_header", "ui.callout_banner"],
        "focus_cue": "微插画内禁塞 <text> 标签（全部文字放原生 badge/metric/title/detail），禁手画粗糙深灰块配简单旗帜/山峰/重复文档框；仅唯一主攻卡标 focus 高亮",
    },
    "card_grid": {
        "logic_relation": "2–6 项并列概念、文化维度、主题原则或核心要点（原生纯色卡片 + 内置语义图标，14pt 正文，零手画 SVG）",
        "when_to_use": ["解读四大文化、三大主题、核心理念、工作抓手或 2–6 个平级维度要点", "替代不需要手画定制插画的普通并列卡片页（绝不用 status_track 或 spot_card_grid 凑数）"],
        "when_not_to_use": ["存在严格先后步骤用 ui.step_sequence；进度/风险追踪用 ui.status_track；多维度精细量化横评用 ui.dimension_compare"],
        "pair_with": ["ui.slide_header", "ui.callout_banner", "ui.source_footer"],
        "focus_cue": "仅高亮 1 张核心聚焦卡（highlight=true 或 tone='focus'），其余保持白底中性边框与 14pt 清晰正文",
    },
    "kappa_flow_track": {
        "logic_relation": "基于完形连续性的 κ-Curve S 形/弧形视线导流路径（阶段跃迁 + 卡点聚焦）",
        "when_to_use": ["3–6 阶段用户跃迁、转化漏斗演进、战略推进路径，需要打破呆板矩形框并凸显唯一瓶颈或拐点阶段"],
        "when_not_to_use": ["需严格按日历日期比例排期用 ui.gantt_roadmap 或 ui.interval_timeline；纯费用加减核算用 ui.budget_bridge"],
        "pair_with": ["ui.slide_header", "ui.source_footer", "gaze_pattern(mode='kappa_flow')"],
        "focus_cue": "光滑 κ-Curve 承载阅读势能，仅 1 处核心卡点或主攻阶段亮强调蓝/风险红，卡片与曲线零压盖",
    },
    "radial_focus_map": {
        "logic_relation": "中心高视觉重心锚定 + κ-Curve 放射弧展开 3–6 个核心引擎/生态分支",
        "when_to_use": ["战略中枢带动四大增长引擎、平台辐射生态、核心主张支撑多维支柱等“中心→外环”发散结构"],
        "when_not_to_use": ["存在严格先后时间顺序用 ui.kappa_flow_track；纯 IT 技术分层调用用 ui.architecture_frame"],
        "pair_with": ["ui.slide_header", "ui.source_footer", "gaze_pattern(mode='radial_focus', entry_anchor='center')"],
        "focus_cue": "深色圆核锁死第一落眼点（Hop 1），仅主攻引擎亮强调色与高权重放射弧",
    },
    "convergent_funnel_arc": {
        "logic_relation": "多源分散痛点/输入 → κ-Curve 汇聚中枢平台 → 1–3 项量化核心产出",
        "when_to_use": ["将 2–5 个分散业务痛点或输入经统一平台/机制破题并收敛为 1–3 个清晰量化成果的因果汇聚页"],
        "when_not_to_use": ["纯数字加减费用桥用 ui.budget_bridge；静态并行横评用 ui.dimension_compare"],
        "pair_with": ["ui.slide_header", "ui.source_footer", "gaze_pattern(mode='convergent_arc', entry_anchor='left_edge')"],
        "focus_cue": "左淡灰输入、中深色中枢、右高亮量化成果，三段视觉重心清晰递进",
    },
    "spatial_zone_canvas": {
        "logic_relation": "非矩形分层原生多边形空间隐喻（战略屋切角柱 / 园区蓝图分区）",
        "when_to_use": ["战略屋架构、园区/平台空间分区隐喻、需要超越普通矩形格子且保持 100% 原生可编辑的顶层结构图"],
        "when_not_to_use": ["定量数据对比用 ui.ft_chart；精确逐格核算用 ui.evidence_table"],
        "pair_with": ["ui.slide_header", "ui.source_footer", "gaze_pattern(mode='spatial_metaphor')"],
        "focus_cue": "仅高亮 1 个主攻空间分区，其余保持冷静建筑灰白层级与零缝隙分层多边形",
    },
    "digital_tree": {
        "logic_relation": "底层 2–4 项共享根基（数字树根）向上生长出 4–8 项并列业务/技术能力枝干（非对称曲线弧枝 + 多尺度节点）",
        "when_to_use": ["展示能力全景树、生态演进图谱、平台根基支撑多维应用场景，希望兼具建筑科技感与自然舒展视觉呼吸感"],
        "when_not_to_use": ["存在严格先后步骤或因果条件分支改用 ui.step_sequence / ui.fork_paths；精细定量对比改用 ui.ft_chart"],
        "pair_with": ["ui.slide_header", "ui.source_footer"],
        "focus_cue": "默认全员统一主色遵守并列平权同色律（或设 color_mode='polychrome' 多彩平权），靠圆点尺度与弧枝错落建立非对称视觉节奏",
    },
    "chat_dialogue": {
        "logic_relation": "人机多轮对话还原（用户输入 → AI 产出 → 看图纠偏 → 复验闭环）",
        "when_to_use": ["实操手册、提示词示范、需求沟通案例复盘，需要直观还原真实多轮气泡聊天过程"],
        "when_not_to_use": ["常规流程用 ui.step_sequence；纯制度对照用 ui.evidence_table"],
        "pair_with": ["ui.image_card", "ui.folder_anatomy", "ui.split"],
        "focus_cue": "用户气泡淡蓝右对齐、AI 回复白底左对齐，自动测算总高并保留底部净距，严防破框",
    },
    "folder_anatomy": {
        "logic_relation": "根目录与分层文件/子目录职责映射（整体目录 → 2–5 个核心子项）",
        "when_to_use": ["拆解岗位 Skill 文件夹结构（SKILL.md / references/ / context-log.md）或项目三层目录（doc/ / project/ / Harness）"],
        "when_not_to_use": ["多层复杂组织用 ui.org_chart；能力全景用 ui.digital_tree"],
        "pair_with": ["ui.chat_dialogue", "ui.image_card", "ui.stack"],
        "focus_cue": "按最长文件名自动测宽，严守纯色简洁层次，零嵌套套娃",
    },
    "two_phase_loop": {
        "logic_relation": "两阶段人机协作闭环（阶段 ① 前置对齐与对抗审查 → 阶段 ② 可验收小步循环与失败重验）",
        "when_to_use": ["呈现研发/业务 AI 协作工作流、小步增量交付与跨窗口对抗复查机制"],
        "when_not_to_use": ["单线线性步骤用 ui.step_sequence；简单四步循环用 ui.cycle_loop"],
        "pair_with": ["ui.slide_header", "ui.split", "ui.source_footer"],
        "focus_cue": "仅高亮人工把关关键节点，红虚线重验带白底遮罩防线穿字",
    },
    "anchor_feature_grid": {
        "logic_relation": "左侧单一平台定位/里程碑锚点 → 带标注方向箭 → 右侧 2–4 项核心能力特性网格",
        "when_to_use": ["介绍新上线工具/平台的定位、开放节点与四大核心功能特点，或与顶部演进时间线构成上下两段总览页"],
        "when_not_to_use": ["严格先后执行步骤改用 ui.step_sequence；纯多对象对比用 ui.dimension_compare"],
        "pair_with": ["ui.interval_timeline", "ui.slide_header", "ui.source_footer"],
        "focus_cue": "左锚点深蓝顶栏与时间高亮块锁死 Hop 1，右 2×2 卡片左色条建立编号扫读节奏",
    },
    "equation_synthesis": {
        "logic_relation": "能力构成公式（基础底座 + 团队共创能力 → 最终目标形态）+ 可选 1→N 正交分支工作抓手路线",
        "when_to_use": ["解释新概念/新平台由哪几大部件构成，并顺势引出后续 2–4 条具体工作抓手或能力建设路径"],
        "when_not_to_use": ["纯金额增减计算桥改用 ui.budget_bridge；多级上下级隶属用 ui.tree_diagram"],
        "pair_with": ["ui.slide_header", "ui.source_footer"],
        "focus_cue": "中区团队重点构建部分淡蓝高亮 + 右区深蓝结果锚定，下区正交总线收束 1→N 分支",
    },
    "bipolar_watershed": {
        "logic_relation": "左正面价值案例 vs 右反面风险警示 → 居中双向对抗分水岭箭 → 向下收敛至底部双轨行动目标",
        "when_to_use": ["双刃剑议题、正反案例对照、机遇与安全并重、推广与合规红线并重的收口宣贯页"],
        "when_not_to_use": ["三套及以上多方案比选用 ui.option_cards；纯文字利弊短条用 ui.pros_cons_balance"],
        "pair_with": ["ui.slide_header", "ui.source_footer"],
        "focus_cue": "左蓝正例、右红警示、中间纯色扁平双向箭（严禁渐变）承上启下，向下箭头因果直指底部深色目标框",
    },
}


_BLOCK_HIGHLIGHT_KEYS: dict[str, str] = {
    "status_track": "items[].status ('done'|'active'|'risk')",
    "interval_timeline": "events[].emphasis (bool)",
    "fork_paths": "paths[].tone ('recommend'|'risk'|'neutral')",
    "composition_bar": "parts[].tone ('focus'|'risk'|'neutral')",
    "step_sequence": "steps[].tone ('focus'|'risk'|'neutral')",
    "chevron_flow": "stages[].tone ('focus'|'risk'|'neutral')",
    "process_flow": "nodes[].tone ('focus'|'risk'|'neutral')",
    "swimlane_flow": "nodes[].tone ('focus'|'risk'|'neutral')",
    "option_cards": "options[].recommended (bool) / tone",
    "triage_flow": "tracks[].tone ('focus'|'risk'|'neutral')",
    "dimension_compare": "objects[].tone ('focus'|'risk'|'neutral')",
    "house_pillars": "pillars[].highlight (bool)",
    "kpi_strip": "items[].highlight (bool) / items[].tone ('risk'|'positive'|'warning'|'accent'|'neutral')",
    "card_grid": "items[].highlight (bool) or items[].tone ('focus'|'risk')",
    "spot_card_grid": "cards[].tone ('focus'|'risk')",
    "kappa_flow_track": "stages[].highlight (bool) or stages[].tone ('focus'|'risk')",
    "radial_focus_map": "branches[].highlight (bool) or branches[].tone ('focus'|'risk')",
    "convergent_funnel_arc": "outcomes[].highlight (bool) or outcomes[].tone ('focus'|'risk')",
    "spatial_zone_canvas": "zones[].highlight (bool) or zones[].tone ('focus'|'risk')",
    "digital_tree": "color_mode ('monochrome'|'polychrome') or branches[].tone ('focus'|'risk'|'neutral')",
    "chat_dialogue": "turns[].speaker ('user'|'ai')",
    "folder_anatomy": "items[].icon ('folder'|'doc'|'shield'|'steps')",
    "two_phase_loop": "phase2.steps[].highlight (bool)",
    "section_band": "tag_tone ('focus'|'risk'|'plain') / entries[].tone",
    "structured_list_card": "tone ('neutral'|'focus'|'risk') / items[].tone",
    "paired_evidence_card": "tone ('navy'|'focus'|'risk') — locked uniformly across all sibling items",
    "anchor_feature_grid": "features[].tone ('focus'|'risk'|'slate')",
    "equation_synthesis": "roadmap.branches[].tone ('focus'|'risk'|'navy')",
    "bipolar_watershed": "target.items[].tone ('focus'|'risk'|'navy')",
}

_BLOCK_HARDCODED_COPY: dict[str, str] = {
    "status_track": "自动硬编码分组标题「已完成 / 推进中 / 风险 N 项」（可用 group_labels 改写）；非进度/状态/风险追踪页严禁使用！",
    "gantt_roadmap": "默认内置中文列头/今日线标签，外语汇报请显式传入自定义标签。",
    "as_is_to_be": "默认内置「现状 As-Is / 干预前提 / 目标态 To-Be」三区锚标。",
    "pros_cons_balance": "默认内置正反收益/风险双栏锚标。",
}


def ui_block_catalog(identifier=None):
    """Return discoverable single-source-of-truth metadata and live examples for curated UI blocks."""
    try:
        from presentation_semantic_compiler import load_asset_registry
        reg_by_id = (load_asset_registry() or {}).get("by_id") or {}
    except Exception:
        reg_by_id = {}
    try:
        from presentation_capacity import _ARCHETYPE_DEFAULTS, _BLOCK_ARCHETYPE, _BLOCK_OVERRIDES
    except Exception:
        _ARCHETYPE_DEFAULTS, _BLOCK_ARCHETYPE, _BLOCK_OVERRIDES = {}, {}, {}

    records = []
    for key, spec in UI_BLOCKS.items():
        sheet = CONTACT_SHEETS[spec["group"]]
        sem = BLOCK_SEMANTICS[key]
        reg_entry = reg_by_id.get(f"ui.{key}") or {}
        arch_name = _BLOCK_ARCHETYPE.get(key)
        arch_cfg = dict(_ARCHETYPE_DEFAULTS.get(arch_name, {}))
        arch_cfg.update(_BLOCK_OVERRIDES.get(key, {}))
        record = {
            "id": f"ui.{key}",
            "block_id": key,
            "kind": "ui-block",
            "version": VERSION,
            "tier": reg_entry.get("tier", 2),
            "status": "high_level",
            "executable": True,
            "group": spec["group"],
            "label": spec["label"],
            "purpose": spec["purpose"],
            "logic_relation": sem["logic_relation"],
            "elastic_variants": ELASTIC_VARIANTS.get(key),
            "when_to_use": list(sem["when_to_use"]),
            "when_not_to_use": list(sem["when_not_to_use"]),
            "pair_with": list(sem["pair_with"]),
            "focus_cue": sem["focus_cue"],
            "highlight_key": _BLOCK_HIGHLIGHT_KEYS.get(key, "tone ('focus'|'risk') or highlight (bool)"),
            "hardcoded_copy": _BLOCK_HARDCODED_COPY.get(key),
            "max_items": arch_cfg.get("max_items_cap"),
            "relations": list(spec["relations"]),
            "asset_layer": "component",
            "presentation_role": "curated-ui-block",
            "compiler_ref": "scripts/presentation_ui_blocks.py",
            "compile_contract": "Inline in page.blocks or layout node {type:'ui_block', block:'...'} -> presentation_layout.py -> computed build",
            "contact_sheet": sheet["path"],
            "preview_refs": [{"ref": sheet["path"], "scope": "package", "format": "png"}],
            "required_fields": list(spec["required"]),
            "optional_fields": list(spec["optional"]) + ["focus_role", "focus_tag"],
            "example": copy.deepcopy(spec["example"]),
        }
        records.append(record)
    if identifier is None:
        return records
    clean = identifier.removeprefix("ui.")
    for rec in records:
        if rec["block_id"] == clean:
            return rec
    raise TemplateInputError(f"unknown ui-block {identifier!r}; available: {', '.join(sorted(UI_BLOCKS))}")


_FOCUS_PADDING = {"context": (14, 12, 14, 12), "focal": (10, 10, 10, 10)}


def _content_width(spec, outer):
    """Treat every incoming slot as an outer width. Each wrapper owns its own inset."""
    pad = _FOCUS_PADDING.get(spec.get("focus_role")) if isinstance(spec, dict) else None
    if pad and isinstance(outer, (int, float)):
        return max(240.0, float(outer) - pad[0] - pad[2])
    return outer


def _focus_ids(bid, node):
    """Leave existing descendants intact, disambiguating generated wrappers only."""
    taken = set()
    pending = list(node.get("children", []))
    while pending:
        child = pending.pop()
        taken.add(child.get("id"))
        pending.extend(child.get("children", []))

    def available(suffix):
        base = name = f"{bid}--{suffix}"
        index = 0
        while name in taken:
            index += 1
            name = f"{base}--focus{index}"
        return name

    return available("inner"), available("body"), available("ftag")


def _apply_focus_role(bid, spec, node, tokens):
    role = spec.get("focus_role")
    if not role:
        return node
    if role not in {"focal", "context"}:
        raise TemplateInputError(f"{bid}: focus_role must be 'focal' or 'context' (got {role!r})")
    inner_id, body_id, tag_id = _focus_ids(bid, node)
    inner = copy.deepcopy(node)
    inner["id"] = inner_id
    children = []
    tag = spec.get("focus_tag")
    if isinstance(tag, str) and tag.strip():
        if role == "focal":
            children.append(_text_leaf(tag_id, tag.strip(), role=_label_role(tokens),
                                       style={"color": "secondary", "font_size": 14, "weight": 700}))
        else:
            children.append(_text_leaf(tag_id, tag.strip(), role=_label_role(tokens),
                                       style={"color": "muted", "font_size": 13, "weight": 700}))
    body_justify = spec.get("justify") or "start"
    if body_justify not in {"start", "center", "end"}:
        raise TemplateInputError(f"{bid}: justify must be 'start', 'center', or 'end' (got {body_justify!r})")
    children.append(_col(body_id, [inner], gap=0, grow=1, justify=body_justify))
    if role == "context":
        return _col(
            bid, children, gap=8, padding=list(_FOCUS_PADDING[role]),
            surface={"fill": "accentSurface", "stroke": "border", "stroke_width": 1},
        )
    # Suppress duplicate top accent bar when a single standalone visual sits directly beneath slide_header's rule
    if spec.get("_standalone_focal") and not (isinstance(tag, str) and tag.strip()):
        return _col(bid, children, gap=8, padding=[0, 4, 0, 4])
    return _col(
        bid, children, gap=8, padding=list(_FOCUS_PADDING[role]),
        surface={"fill": "surface", "accent": {"kind": "rule", "color": "secondary", "thickness": 3, "gap": 8}},
    )


def _estimate_block_height(node, slot_width=None):
    """Conservative height estimate (px) for skeleton/compact blocks so remaining vertical budget fits visual slots."""
    if not isinstance(node, dict):
        return 80.0
    b = str(node.get("block", "")).removeprefix("ui.")
    if b == "slide_header":
        eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
        hmode_est = str(node.get("header_mode") or "").strip().lower()
        suppress_tk_est = hmode_est in {"zh_nominal_topic", "en_kicker_action"} and not bool(node.get("force_takeaway"))
        title_txt = str(node.get("title") or "")
        title_sz = float(node.get("font_size") or (28.0 if hmode_est == "zh_nominal_topic" else 30.0))
        title_lines = 1
        if title_txt:
            try:
                import ppt_runtime
                ppt_runtime._engine_modules()
                from text_measure import wrap_text
                wrapped_t, _, _ = wrap_text(title_txt, max_width=max(420.0, eff_w - 8.0), size=title_sz, family="Arial", weight="700")
                title_lines = max(1, len(wrapped_t))
            except Exception:
                title_lines = 2 if len(title_txt) > 58 else 1
        h = (52.0 if hmode_est == "zh_nominal_topic" else 62.0) + max(0, title_lines - 1) * (title_sz * 1.28)
        if node.get("kicker"):
            h += 22.0
        if node.get("takeaway") and not suppress_tk_est:
            tw_txt = str(node.get("takeaway") or "")
            tw_sz = float(node.get("takeaway_size") or 18.67)
            tw_lines = 1
            if tw_txt:
                try:
                    import ppt_runtime
                    ppt_runtime._engine_modules()
                    from text_measure import wrap_text
                    wrapped_tw, _, _ = wrap_text(tw_txt, max_width=max(420.0, eff_w - 28.0), size=tw_sz, family="Arial", weight="600")
                    tw_lines = max(1, len(wrapped_tw))
                except Exception:
                    tw_lines = 2 if len(tw_txt) > 76 else 1
            h += 42.0 + max(0, tw_lines - 1) * (tw_sz * 1.38)
        if node.get("subtitle") and not (hmode_est == "zh_nominal_topic" and not bool(node.get("force_takeaway"))):
            h += 28.0
        return h
    if b == "source_footer":
        return 28.0
    if b == "callout_banner":
        if str(node.get("variant") or "").strip().lower() == "verdict_strip":
            text_len = len(str(node.get("label", ""))) + len(str(node.get("text", "")))
            eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
            chars_per_line = max(24.0, (eff_w - 48.0) / 15.0)
            lines = max(1, int((text_len + chars_per_line - 1) // chars_per_line))
            return 22.0 + lines * 22.0
        text_len = len(str(node.get("text", "")))
        eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
        chars_per_line = max(12.0, (eff_w - 90.0) / 16.0)
        lines = max(1, int((text_len + chars_per_line - 1) // chars_per_line))
        return 38.0 + (24.0 if node.get("label") else 0.0) + lines * 24.0
    if b == "badge_row":
        return 72.0
    if b == "section_band":
        hdr_h = 34.0 + float(node.get("header_gap") if node.get("header_gap") is not None else 10.0)
        entries = node.get("entries")
        if isinstance(entries, list) and entries:
            return hdr_h + 96.0
        sb_items = node.get("items")
        if isinstance(sb_items, list) and sb_items:
            hs = [_estimate_block_height(ch, slot_width) for ch in sb_items]
            if all(h is not None for h in hs):
                if node.get("ratios") or (isinstance(node.get("columns"), int) and node["columns"] >= 2):
                    return hdr_h + max(hs)
                return hdr_h + sum(hs) + float(node.get("gap") or 10.0) * max(0, len(hs) - 1)
        return None
    if b == "structured_list_card":
        raw_it = node.get("items") or []
        cols = max(1, int(node.get("columns") or 1))
        rows_cnt = (len(raw_it) + cols - 1) // cols if raw_it else 2
        hdr_h = 46.0 if str(node.get("header_style") or "bar") != "bar" else 42.0
        return hdr_h + rows_cnt * 58.0 + 22.0
    if b == "paired_evidence_card":
        raw_it = node.get("items") or []
        if not raw_it:
            return None
        cols = max(1, int(node.get("columns") or 1))
        default_or = str(node.get("orientation") or "horizontal")
        default_ih = float(node.get("image_height") or (148.0 if default_or == "vertical" else 160.0))
        item_hs = []
        for it in raw_it:
            if not isinstance(it, dict):
                continue
            ori = str(it.get("orientation") or default_or)
            ih = float(it.get("height") or default_ih)
            item_hs.append((ih + 12.0 + 96.0) if ori == "vertical" else max(ih + 12.0, 140.0))
        if not item_hs:
            return None
        gap_v = float(node.get("gap") if node.get("gap") is not None else 12.0)
        hd_h = 32.0 if node.get("heading") else 0.0
        if cols >= 2:
            return hd_h + max(item_hs)
        return hd_h + sum(item_hs) + gap_v * max(0, len(item_hs) - 1)
    if b == "kpi_strip":
        items = node.get("items") or []
        has_micro = any(isinstance(it, dict) and (it.get("sparkline") or it.get("progress") is not None) for it in items)
        rows = 2 if len(items) == 6 else 1
        return rows * (148.0 if has_micro else 122.0) + (34.0 if node.get("heading") else 0.0)
    if b == "image_card":
        if isinstance(node.get("height"), (int, float)) and float(node["height"]) > 0:
            bordered = bool(node.get("bordered", True))
            cap_txt = str(node.get("caption") or "").strip()
            eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 420.0
            cap_h = (max(1, int((len(cap_txt) * 12.0 + eff_w - 1) // max(80.0, eff_w))) * 16.5 + 5.0) if cap_txt else 0.0
            hd_h = 30.0 if node.get("heading") else 0.0
            pad_v = 12.0 if bordered else 0.0
            return float(node["height"]) + cap_h + hd_h + pad_v
        return None
    if b == "image_gallery":
        raw_items = node.get("items") if isinstance(node.get("items"), list) else node.get("images")
        if isinstance(raw_items, list) and raw_items:
            n = len(raw_items)
            cols = int(node["columns"]) if node.get("columns") is not None else (n if n <= 4 else 3)
            cols = max(1, min(4, cols))
            n_rows = (n + cols - 1) // cols
            tile_h = float(node["height"]) if isinstance(node.get("height"), (int, float)) and float(node["height"]) > 0 else (110.0 if cols >= 3 else 150.0)
            bordered = bool(node.get("bordered", True))
            gap = float(node.get("gap", 12.0))
            eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
            tile_w = max(120.0, (eff_w - gap * max(0, cols - 1)) / cols)
            max_cap_h = 0.0
            for it in raw_items:
                ct = str(it.get("caption") or "").strip() if isinstance(it, dict) else ""
                if ct:
                    lines = max(1, int((len(ct) * 12.0 + tile_w - 1) // max(80.0, tile_w)))
                    max_cap_h = max(max_cap_h, lines * 16.5 + 5.0)
            row_h = tile_h + max_cap_h + (12.0 if bordered else 0.0)
            hd_h = 32.0 if node.get("heading") else 0.0
            return n_rows * row_h + gap * max(0, n_rows - 1) + hd_h
        return None
    # Complete recursive AST height estimation over layout container nodes
    # (leaf, column, row, split, stack) so fixed-height photo/caption strips above
    # sibling custom_svg or diagram blocks never fall back to a blind 50/50 split.
    ntype = str(node.get("type") or "")
    if ntype == "leaf":
        if isinstance(node.get("height"), (int, float)) and float(node["height"]) > 0:
            return float(node["height"])
        if isinstance(node.get("width"), (int, float)) and isinstance(node.get("aspect_ratio"), (int, float)):
            w_val, ar_val = float(node["width"]), float(node["aspect_ratio"])
            if w_val > 0 and ar_val > 0:
                return w_val / ar_val
        el = node.get("element")
        if isinstance(el, dict) and el.get("type") == "text":
            role = str(el.get("role") or "")
            if role in {"caption", "captionStrong", "dataCaption"}:
                txt = str(el.get("text") or "")
                eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 360.0
                lines = max(1, int((len(txt) * 12.0 + eff_w - 1) // max(80.0, eff_w)))
                return lines * 16.5
        return None
    if (ntype == "column" or b == "stack" or ntype == "stack") and isinstance(node.get("children" if ntype == "column" else "items"), list):
        kids = node.get("children") if ntype == "column" else node.get("items")
        if kids:
            c_heights = [_estimate_block_height(ch, slot_width) for ch in kids]
            if all(ch_h is not None for ch_h in c_heights):
                pad = node.get("padding") or 0
                if isinstance(pad, list) and len(pad) >= 4:
                    pad_v = float(pad[1]) + float(pad[3])
                elif isinstance(pad, (int, float)):
                    pad_v = 2.0 * float(pad)
                else:
                    pad_v = 0.0
                cgap = float(node.get("gap") or 0.0)
                return sum(c_heights) + pad_v + cgap * max(0, len(c_heights) - 1)
        return None
    if (b == "split" or ntype in {"split", "row"}) and isinstance(node.get("children" if ntype == "row" else "items"), list):
        items = node.get("children") if ntype == "row" else node.get("items")
        if items:
            ratios = node.get("ratios") if isinstance(node.get("ratios"), list) and len(node["ratios"]) == len(items) else [1] * len(items)
            tot_r = float(sum(ratios)) or float(len(items))
            eff_w = float(slot_width) if isinstance(slot_width, (int, float)) else 1180.0
            sgap = float(node.get("column_gap", node.get("gap", 16)))
            usable_w = max(200.0, eff_w - sgap * max(0, len(items) - 1))
            i_heights = [
                _estimate_block_height(it, usable_w * (float(r) / tot_r))
                for it, r in zip(items, ratios)
            ]
            if all(ih is not None for ih in i_heights):
                return max(i_heights)
        return None
    return None


def _joint_scope(page, index, tokens, asset_root):
    """Only the original top-level slot can replay a joint stack."""
    block = page["blocks"][index]
    if not isinstance(block, dict) or "joint_reflow" not in block:
        return None
    from presentation_stack_reflow import replay_scope
    from report_ppt import fingerprint

    return replay_scope(page, index, fingerprint(tokens) if tokens is not None else None, asset_root)


def _stack_slots(node, slot_width, slot_height, scope):
    """Use one budget calculation for normal lowering and error collection."""
    items = node["items"]
    gap = node.get("gap", 12)
    frole = node.get("focus_role")
    child_w = max(240.0, float(slot_width)) if isinstance(slot_width, (int, float)) else None
    child_heights = [None] * len(items)
    if isinstance(slot_height, (int, float)):
        v_pad = (24.0 if frole == "context" else 20.0) if frole else 0.0
        tag_h = 28.0 if (frole and node.get("focus_tag")) else 0.0
        usable_h = max(160.0, float(slot_height) - v_pad - tag_h - float(gap) * (len(items) - 1))
        fixed_est = [_estimate_block_height(it, _content_width(it, child_w)) for it in items]
        fixed_sum = sum(h for h in fixed_est if h is not None)
        flex_indices = [i for i, h in enumerate(fixed_est) if h is None]
        if flex_indices:
            per_flex = max(140.0, (usable_h - fixed_sum) / len(flex_indices))
            for i in flex_indices:
                child_heights[i] = per_flex
    slots = [dict(slot_width=child_w, slot_height=h) for h in child_heights]
    if "joint_reflow" in node:
        from presentation_stack_reflow import replay_height
        idx, target = replay_height(node, child_w, child_heights, scope)
        slots[idx].update(slot_height=target, _joint_height=target)
    return slots


def _mark_joint_chart(chart_node, target):
    """Signal a verified joint pass without setting a height on the automatic chart."""
    leaf = chart_node
    while leaf.get("type") == "column" and len(leaf.get("children", [])) == 1:
        leaf = leaf["children"][0]
    element = leaf.get("element", {})
    if element.get("type") != "chart":
        raise TemplateInputError("joint_reflow requires a single automatic chart leaf")
    metadata = element.get("metadata", leaf.get("metadata")) or {}
    element["metadata"] = {**metadata, "joint_height_px": target}


def _mark_diagram_art(node):
    """Identify only generated artwork, even inside heading and focus wrappers."""
    element = node.get("element", {})
    if element.get("type") == "canvas_svg":
        # An explicit element metadata object shadows the leaf's in layout.
        leaf_meta, art_meta = node.get("metadata"), element.get("metadata")
        if any(meta is not None and not isinstance(meta, dict) for meta in (leaf_meta, art_meta)):
            raise TemplateInputError(f"{node['id']}: diagram metadata must be an object")
        element["metadata"] = {**(leaf_meta or {}), **(art_meta or {}), "_htr_generated_diagram": True}
    for child in node.get("children", []):
        _mark_diagram_art(child)


def _reserved_height(node):
    meta = node.get("metadata")
    return "joint_height_px" in node or (isinstance(meta, dict) and "joint_height_px" in meta)


def _resolve_split_ratios(spec: dict, items: list) -> list:
    """Resolve split column ratios, honoring `left_ratio` shorthand on 2-column splits."""
    ratios = spec.get("ratios")
    if ratios is not None:
        return ratios
    lr = spec.get("left_ratio")
    if (len(items) == 2 and isinstance(lr, (int, float))
            and not isinstance(lr, bool) and 0.1 <= float(lr) <= 0.9):
        left = round(float(lr), 4)
        return [left, round(1.0 - left, 4)]
    return [1] * len(items)


_UNIVERSAL_BLOCK_KEYS = frozenset({
    "id", "block", "type", "focus_role", "focus_tag", "justify", "align_self", "justify_self",
    "width", "height", "min_width", "max_width", "min_height", "max_height",
    "basis", "grow", "shrink", "column_span", "margin", "padding", "gap",
    "metadata", "source_ref", "content_ref", "relation_ref", "fact_ref",
    "alt", "title", "subtitle", "heading", "note", "caption", "tone", "highlight",
    "style", "style_variant", "table_style", "card_style", "flow_style", "chart_style",
    "canvas_width", "orientation", "variant", "direction", "auto_icons",
    "takeaway_size", "subtitle_size", "kicker_size", "rule_height", "takeaway_rail",
    "takeaway_highlight", "takeaway_highlight_color", "takeaway_rail_color",
    "kicker_color", "title_color", "takeaway_color", "subtitle_color", "rule_color",
    "header_mode", "force_takeaway", "borderless", "label_size", "body_color", "border_color", "numbered",
    "options", "font_size", "aspect_ratio", "paragraph_gap", "line_height", "runs", "highlights",
    "_slot_width", "_slot_height", "_asset_root", "_joint_height", "_joint_scope",
    "_standalone_focal", "_prefix", "_max_height",
})

_KNOWN_TYPO_SUGGESTIONS = {
    "col_ratios": "ratios",
    "column_ratios": "ratios",
    "chart_type": "asset",
    "focus": "focus_role",
    "skin": "table_style / card_style / flow_style / chart_style",
    "sub_title": "subtitle or takeaway",
    "rows_data": "rows",
    "cols": "columns",
    "items_list": "items",
    "stages_list": "stages",
}


def validate_block_unknown_keys(spec: dict) -> list[dict]:
    """Return unrecognized/misspelled top-level keys on a curated UI block spec."""
    if not isinstance(spec, dict):
        return []
    bname = str(spec.get("block") or "").strip().removeprefix("ui.")
    if bname in {"", "split", "stack", "auto_layout"} or bname not in UI_BLOCKS:
        return []
    entry = UI_BLOCKS[bname]
    allowed = (
        set(_UNIVERSAL_BLOCK_KEYS)
        | set(entry.get("required") or ())
        | set(entry.get("optional") or ())
    )
    example = entry.get("example")
    if isinstance(example, dict):
        allowed |= set(example.keys())
    unknown = []
    for k in spec:
        if k.startswith("_") or k in allowed:
            continue
        suggestion = _KNOWN_TYPO_SUGGESTIONS.get(k)
        unknown.append({
            "block_id": spec.get("id"),
            "block": f"ui.{bname}",
            "key": k,
            "suggestion": suggestion,
        })
    return unknown


def lower_ui_block(spec, tokens=None, *, slot_width=None, slot_height=None, _joint_height=None, _scope=None):
    """Lower a single ui_block, split (horizontal), or stack (vertical) into a geometry-free layout node."""
    if not isinstance(spec, dict):
        raise TemplateInputError("ui_block specification must be a JSON object")
    bid = _safe_id(spec.get("id"), "ui_block.id")
    block_name = spec.get("block")
    if (_reserved_height(spec) or "_joint_height" in spec or "_joint_scope" in spec
            or ("joint_reflow" in spec and (block_name != "stack" or "type" in spec))):
        raise TemplateInputError(f"{bid}: internal stack sizing belongs to computed lowering")
    slot_width = _content_width(spec, slot_width)
    if block_name == "split" or spec.get("type") == "split":
        items = spec.get("items")
        if not isinstance(items, list) or not 2 <= len(items) <= 4:
            raise TemplateInputError(f"{bid}: split requires 2..4 items")
        ratios = _resolve_split_ratios(spec, items)
        if len(ratios) != len(items):
            raise TemplateInputError(f"{bid}: split.ratios length must match items length")
        lang_lo_sp = tokens.get("language_layout") if isinstance(tokens, dict) and isinstance(tokens.get("language_layout"), dict) else {}
        col_gap = spec.get("column_gap", spec.get("gap", int(lang_lo_sp.get("split_gap") or 28)))
        avail_w = float(slot_width) if slot_width else 1180.0
        total_ratio = float(sum(ratios))
        usable_w = max(320.0, avail_w - col_gap * (len(items) - 1))
        split_inner_h = slot_height
        split_frole = spec.get("focus_role")
        if isinstance(split_inner_h, (int, float)) and split_frole:
            sv_pad = 24.0 if split_frole == "context" else 20.0
            stag_h = 28.0 if spec.get("focus_tag") else 0.0
            split_inner_h = max(140.0, float(split_inner_h) - sv_pad - stag_h)
        align_h_target = None
        if spec.get("align_heights"):
            explicit_hs = []
            for ch, r in zip(items, ratios):
                if isinstance(ch, dict):
                    cw_est = max(240.0, usable_w * (float(r) / total_ratio))
                    if isinstance(ch.get("height"), (int, float)) and float(ch["height"]) > 0:
                        b_ch = str(ch.get("block") or "").removeprefix("ui.")
                        if b_ch == "custom_svg":
                            explicit_hs.append(float(ch["height"]))
                        else:
                            eh = _estimate_block_height(ch, cw_est)
                            if isinstance(eh, (int, float)) and eh > 0:
                                explicit_hs.append(float(eh))
                    else:
                        eh = _estimate_block_height(ch, cw_est)
                        if isinstance(eh, (int, float)) and eh > 0:
                            explicit_hs.append(float(eh))
            if explicit_hs:
                align_h_target = round(max(explicit_hs), 1)
                if isinstance(split_inner_h, (int, float)):
                    align_h_target = min(align_h_target, float(split_inner_h))
        lowered_items = []
        for child, r in zip(items, ratios):
            col_w = usable_w * (float(r) / total_ratio)
            child_h = align_h_target if align_h_target is not None else split_inner_h
            child_in = child
            if isinstance(child, dict):
                child_is_container = child.get("block") in {"split", "stack"} or child.get("type") in {"split", "stack"}
                frole = child.get("focus_role")
                child_w = max(240.0, col_w)
                # Container children (nested split/stack) deduct their own focus_role padding;
                # only leaf blocks need split to pre-deduct focus padding so we never subtract twice.
                if isinstance(child_h, (int, float)) and frole and not child_is_container:
                    v_pad = 24.0 if frole == "context" else 20.0
                    tag_h = 28.0 if child.get("focus_tag") else 0.0
                    child_h = max(140.0, float(child_h) - v_pad - tag_h)
                if align_h_target is not None and str(child.get("block") or "").removeprefix("ui.") == "image_card":
                    child_in = {**child, "_align_target_height": child_h}
            else:
                child_w = col_w
            lowered_items.append(lower_ui_node(child_in, tokens=tokens, slot_width=child_w, slot_height=child_h))
        node = _grid(bid, lowered_items, ratios,
                     column_gap=col_gap,
                     row_gap=spec.get("row_gap", 10))
        if spec.get("align_heights"):
            node["align"] = "stretch"
        node = _apply_focus_role(bid, spec, node, tokens)
        return _copy_refs(spec, node)

    if block_name == "stack" or spec.get("type") == "stack":
        items = spec.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 4:
            raise TemplateInputError(f"{bid}: stack requires 1..4 items")
        if len(items) == 1:
            child = lower_ui_node(items[0], tokens=tokens, slot_width=slot_width, slot_height=slot_height, _scope=_scope)
            child = _apply_focus_role(bid, spec, child, tokens)
            return _copy_refs(spec, child)
        gap = spec.get("gap", 12)
        slots = _stack_slots(spec, slot_width, slot_height, _scope)
        lowered_items = [lower_ui_node(ch, tokens=tokens, **slot) for ch, slot in zip(items, slots)]
        node = _col(bid, lowered_items, gap=gap)
        if "joint_reflow" in spec:
            (idx, target), = [(i, s["_joint_height"]) for i, s in enumerate(slots) if "_joint_height" in s]
            _mark_joint_chart(lowered_items[1-idx], target)
            node["metadata"] = {"joint_height_px": target}
        node = _apply_focus_role(bid, spec, node, tokens)
        return _copy_refs(spec, node)

    if not isinstance(block_name, str):
        raise TemplateInputError(f"{bid}: ui_block requires string 'block' name")
    clean = block_name.removeprefix("ui.")
    entry = UI_BLOCKS.get(clean)
    if entry is None:
        raise TemplateInputError(f"{bid}: unknown ui_block {block_name!r}; available: {', '.join(sorted(UI_BLOCKS))}")
    for req in entry["required"]:
        if req not in spec:
            raise TemplateInputError(f"{bid} ({clean}): missing required field {req!r}")
    for typo_k, fix_k in _KNOWN_TYPO_SUGGESTIONS.items():
        if typo_k in spec and typo_k not in set(entry.get("required") or ()) and typo_k not in set(entry.get("optional") or ()):
            ex = entry.get("example")
            if not (isinstance(ex, dict) and typo_k in ex):
                raise TemplateInputError(
                    f"{bid} ({clean}): unsupported key {typo_k!r} (silently ignored keys are forbidden; did you mean {fix_k!r}?)"
                )
    compile_spec = dict(spec)
    if _joint_height is not None:
        if type(_joint_height) is not int or _joint_height <= 0:
            raise TemplateInputError(f"{bid}: invalid joint height")
        compile_spec["_joint_height"] = _joint_height
    if slot_width is not None and "_slot_width" not in compile_spec:
        compile_spec["_slot_width"] = slot_width
    if slot_height is not None and "_slot_height" not in compile_spec:
        compile_spec["_slot_height"] = slot_height
    if isinstance(tokens, dict) and tokens.get("_asset_root") is not None and "_asset_root" not in compile_spec:
        compile_spec["_asset_root"] = tokens.get("_asset_root")
    # Inherit deck-scoped researched custom_skin defaults without overriding explicit per-block locks
    cskin = tokens.get("_custom_skin") if isinstance(tokens, dict) else None
    if isinstance(cskin, dict):
        from presentation_ui_styles import SKIN_FAMILY_BY_BLOCK, SKIN_PARAM_BY_FAMILY
        skin_arch = (cskin.get("geometry") or {}).get("style_archetype") if isinstance(cskin.get("geometry"), dict) else None
        morph_var = _prism_morphological_variant(clean, compile_spec, tokens)
        if morph_var and not any(k in compile_spec for k in ("variant", "card_style", "flow_style", "style_variant")):
            compile_spec["variant"] = morph_var
        else:
            fam = SKIN_FAMILY_BY_BLOCK.get(clean)
            if fam and isinstance(cskin.get(fam), dict):
                param = SKIN_PARAM_BY_FAMILY.get(fam)
                bv = cskin[fam].get("base_variant")
                if param and bv and param not in compile_spec and "style_variant" not in compile_spec:
                    compile_spec[param] = bv
        if clean == "milestone_wave" and "curve_mode" not in compile_spec:
            cm = (cskin.get("flow") or {}).get("curve_mode")
            if cm:
                compile_spec["curve_mode"] = cm
        if clean == "ft_chart" and isinstance(cskin.get("chart"), dict):
            ch_ov = cskin["chart"]
            opts = copy.deepcopy(compile_spec.get("options") or {}) if isinstance(compile_spec.get("options"), dict) else {}
            if ch_ov.get("base_variant") and "chart_style" not in opts:
                opts["chart_style"] = ch_ov["base_variant"]
            for bk in ("show_gridlines", "show_values", "show_totals"):
                if bk in ch_ov and bk not in opts:
                    opts[bk] = ch_ov[bk]
            if opts:
                compile_spec["options"] = opts
    node = entry["compiler"](bid, compile_spec, tokens)
    if isinstance(node, dict):
        meta = dict(node.get("metadata") or {}) if isinstance(node.get("metadata"), dict) else {}
        meta.setdefault("ui_block_id", clean)
        meta.setdefault("ui_block_instance_id", bid)
        if clean == "template_design" and spec.get("design"):
            meta.setdefault("template_design_id", str(spec["design"]))
        node["metadata"] = meta
    node = _apply_focus_role(bid, spec, node, tokens)
    _ref_spec = spec
    if isinstance(node, dict) and node.get("type") != "leaf":
        def _has_descendant_sizing(n):
            for ch in (n.get("children") or []):
                if isinstance(ch, dict):
                    if "height" in ch or "aspect_ratio" in ch or _has_descendant_sizing(ch):
                        return True
            return False
        if _has_descendant_sizing(node):
            _ref_spec = {k: v for k, v in spec.items() if k not in {"height", "aspect_ratio"}}
    _copy_refs(_ref_spec, node)
    if clean in DIAGRAM_BLOCKS:
        _mark_diagram_art(node)
    return node


def lower_ui_node(node, tokens=None, *, slot_width=None, slot_height=None, _joint_height=None, _scope=None):
    """Recursively expand any ui_block, split, or stack nodes inside a layout tree."""
    if not isinstance(node, dict):
        return node
    if node.get("type") in {"ui_block", "split", "stack"} or ("block" in node and node.get("type") not in {"column", "row", "grid", "overlay", "leaf"}):
        extra = {"_joint_height": _joint_height} if _joint_height is not None else {}
        if _scope is not None:
            extra["_scope"] = _scope
        return lower_ui_block(node, tokens=tokens, slot_width=slot_width, slot_height=slot_height, **extra)
    if _reserved_height(node) or (isinstance(node.get("element"), dict) and _reserved_height(node["element"])):
        raise TemplateInputError("internal stack sizing belongs to computed lowering")
    if "children" in node and isinstance(node["children"], list):
        copied = copy.deepcopy(node)
        copied["children"] = [lower_ui_node(child, tokens=tokens, slot_width=slot_width, slot_height=slot_height) for child in copied["children"]]
        return copied
    return copy.deepcopy(node)


def page_has_ui_blocks(page):
    if not isinstance(page, dict):
        return False
    if "blocks" in page:
        return True
    # Raw layout and scene leaves bypass lower_ui_block. Neither may supply
    # the private chart signal, even in a document with no UI blocks.
    stack = [page]
    found = False
    while stack:
        cur = stack.pop()
        if not isinstance(cur, dict):
            continue
        if _reserved_height(cur):
            raise TemplateInputError("internal stack sizing belongs to computed lowering")
        if cur.get("type") in {"ui_block", "split", "stack"} or ("block" in cur and cur.get("type") not in {"column", "row", "grid", "overlay", "leaf"}):
            found = True
        for key in ("children", "elements", "components"):
            if isinstance(cur.get(key), list):
                stack.extend(cur[key])
        stack.extend(cur[k] for k in ("layout", "element", "interior") if isinstance(cur.get(k), dict))
    return found


def _effective_page_tokens(page, tokens):
    if not isinstance(tokens, dict):
        return tokens
    bg_hex = None
    raw_role = str(page.get("page_role") or "").strip().lower()
    intent = page.get("intent")
    if raw_role == "backup":
        role = "content"
    elif raw_role:
        role = raw_role
    else:
        role = "cover" if intent == "cover" else "closing" if intent in {"ending", "closing"} else "content"
    if isinstance(page.get("background"), str):
        bg_hex = _resolve_hex(page["background"], tokens)
    elif isinstance(tokens.get("theme_pack"), dict):
        role_bgs = tokens["theme_pack"].get("role_backgrounds", {})
        role_bg = role_bgs.get(role) or (role_bgs.get("content") if role == "divider" else {}) or {}
        raw = role_bg.get("color") or role_bg.get("fallback_color") or tokens.get("canvas", {}).get("background", "#FFFFFF")
        bg_hex = _resolve_hex(raw, tokens)
    scoped = dict(tokens)
    scoped["_page_role"] = role
    if bg_hex:
        from presentation_palette import contrast_ratio
        on_dark = contrast_ratio("#FFFFFF", bg_hex) > contrast_ratio("#000000", bg_hex)
        if on_dark:
            scoped["_page_on_dark"] = True
            scoped["_page_bg_hex"] = bg_hex
    return scoped


def expand_ui_blocks_in_page(page, tokens=None, *, asset_root=None):
    """Return a standard layout page with all ui_blocks lowered (no mutation of input)."""
    if not page_has_ui_blocks(page):
        return page, []
    result = copy.deepcopy(page)
    used_blocks = []
    page_tokens = _effective_page_tokens(result, tokens)
    if asset_root is not None:
        if isinstance(page_tokens, dict):
            page_tokens = dict(page_tokens)
            page_tokens["_asset_root"] = asset_root
        else:
            page_tokens = {"_asset_root": asset_root}

    def _track(node):
        if not isinstance(node, dict):
            return
        b = node.get("block")
        if isinstance(b, str) and b not in {"split", "stack"}:
            used_blocks.append(f"ui.{b.removeprefix('ui.')}")
        for child in node.get("items", []):
            _track(child)
        for child in node.get("children", []):
            _track(child)

    if "blocks" in result:
        if "layout" in result:
            raise TemplateInputError(f"{result.get('id', 'page')}: declare either 'blocks' or 'layout', not both")
        blocks = result.pop("blocks")
        if not isinstance(blocks, list) or not blocks:
            raise TemplateInputError(f"{result.get('id', 'page')}: page.blocks must be a nonempty array")
        for b in blocks:
            _track(b)
        default_pad = [50, 34, 50, 28]
        is_fullbleed_hero = (
            len(blocks) == 1
            and isinstance(blocks[0], dict)
            and str(blocks[0].get("block", "")).removeprefix("ui.") == "hero_backdrop"
            and str(result.get("page_role") or result.get("intent") or "").strip().lower() in {"cover", "divider", "ending"}
            and not (isinstance(page_tokens, dict) and page_tokens.get("theme_pack"))
        )
        if is_fullbleed_hero:
            default_pad = [0, 0, 0, 0]
        elif (isinstance(page_tokens, dict) and isinstance(page_tokens.get("theme_pack"), dict)
                and page_tokens.get("_page_role", "content") not in {"cover", "closing"}):
            sp = page_tokens["theme_pack"].get("chrome", {}).get("safe_padding")
            if isinstance(sp, list) and len(sp) == 4:
                default_pad = list(sp)
        padding = result.pop("padding", default_pad)
        _ll_gap = int((page_tokens.get("language_layout") or {}).get("page_gap") or 16) if isinstance(page_tokens, dict) else 16
        gap = result.pop("gap", _ll_gap)
        justify = result.pop("justify", None)
        pad_l = padding[0] if isinstance(padding, list) and len(padding) >= 1 else (padding if isinstance(padding, (int, float)) else 50)
        pad_t = padding[1] if isinstance(padding, list) and len(padding) >= 2 else pad_l
        pad_r = padding[2] if isinstance(padding, list) and len(padding) >= 3 else pad_l
        pad_b = padding[3] if isinstance(padding, list) and len(padding) >= 4 else pad_t
        page_inner_w = max(640.0, 1280.0 - float(pad_l) - float(pad_r))
        page_inner_h = max(420.0, 720.0 - float(pad_t) - float(pad_b))
        est_heights = [_estimate_block_height(b, page_inner_w) for b in blocks]
        fixed_h = sum(h for h in est_heights if h is not None)
        flex_cnt = sum(1 for h in est_heights if h is None)
        # Propagate remaining vertical budget whenever vertical space is shared across multiple blocks
        # OR inside composite split/stack layouts so nested charts/timelines fit cleanly without overflow.
        has_extra_sibling = any(
            isinstance(b, dict) and str(b.get("block", "")).removeprefix("ui.") not in {"slide_header", "source_footer"}
            for b, h in zip(blocks, est_heights) if h is not None
        ) or flex_cnt >= 2 or any(
            isinstance(b, dict) and (b.get("block") in {"split", "stack"} or b.get("type") in {"split", "stack"})
            for b in blocks
        )
        tight_vertical = (float(pad_t) + float(pad_b)) > 68.0
        per_flex_h = (
            max(180.0, (page_inner_h - fixed_h - float(gap) * max(0, len(blocks) - 1) - 12.0) / max(1, flex_cnt))
            if ((has_extra_sibling or tight_vertical) and flex_cnt >= 1) else None
        )
        non_chrome_visuals = [
            b for b in blocks
            if isinstance(b, dict)
            and str(b.get("block", "")).removeprefix("ui.") not in {"slide_header", "source_footer", "callout_banner", "badge_row"}
        ]
        is_single_standalone = (
            len(non_chrome_visuals) == 1
            and str(non_chrome_visuals[0].get("block", "")).removeprefix("ui.") not in {"split", "stack"}
        )
        children = [
            lower_ui_node(
                ({**b, "_standalone_focal": True} if (is_single_standalone and isinstance(b, dict) and b is non_chrome_visuals[0] and b.get("focus_role") == "focal") else b),
                tokens=page_tokens, slot_width=page_inner_w,
                slot_height=(page_inner_h if is_fullbleed_hero else (per_flex_h if h is None else None)),
                _scope=_joint_scope(page, index, tokens, asset_root),
            )
            for index, (b, h) in enumerate(zip(blocks, est_heights))
        ]
        result["kind"] = "layout"
        result["layout_version"] = "0.1"
        has_footer = (
            len(blocks) >= 2
            and isinstance(blocks[-1], dict)
            and str(blocks[-1].get("block", "")).removeprefix("ui.") == "source_footer"
        )
        if justify is None and has_footer:
            # Top-anchored rhythm for both single-topology (top-centered: 16px under rule + horizontally centered)
            # and multi-block / dual-topology slides, with footer pinned cleanly at the bottom.
            main_col = _col(f"{result['id']}--main", children[:-1], gap=gap)
            result["layout"] = _col(f"{result['id']}--page", [main_col, children[-1]], gap=12, padding=padding, justify="space-between")
        else:
            extra = {"justify": justify} if justify else {}
            result["layout"] = _col(f"{result['id']}--page", children, gap=gap, padding=padding, **extra)
    else:
        _track(result["layout"])
        result["layout"] = lower_ui_node(result["layout"], tokens=page_tokens)
    return result, used_blocks


def _collect_block_errors(node, tokens, *, slot_width=None, slot_height=None, path="blocks", errors=None,
                          _joint_height=None, _scope=None):
    """Attempt lowering every block independently so all UI-block errors on a page surface in one pass."""
    if errors is None:
        errors = []
    if not isinstance(node, dict):
        return node, errors
    block_name = node.get("block")
    node_type = node.get("type")
    if block_name == "split" or node_type == "split":
        bid = str(node.get("id") or path)
        items = node.get("items")
        if not isinstance(items, list) or not 2 <= len(items) <= 4:
            errors.append({
                "stage": "ui_block_expansion", "block_id": bid, "block": "split", "path": path,
                "slot_width": slot_width, "slot_height": slot_height,
                "error": f"{bid}: split requires 2..4 items",
                "diagnostic": {"code": "ui_block_invalid", "node_id": bid, "path": path, "reason": f"{bid}: split requires 2..4 items"},
            })
            return None, errors
        ratios = _resolve_split_ratios(node, items)
        if len(ratios) != len(items):
            errors.append({
                "stage": "ui_block_expansion", "block_id": bid, "block": "split", "path": path,
                "slot_width": slot_width, "slot_height": slot_height,
                "error": f"{bid}: split.ratios length must match items length",
                "diagnostic": {"code": "ui_block_invalid", "node_id": bid, "path": path, "reason": f"{bid}: split.ratios length must match items length"},
            })
            return None, errors
        _ll_sgap = int((tokens.get("language_layout") or {}).get("split_gap") or 28) if isinstance(tokens, dict) else 28
        col_gap = node.get("column_gap", node.get("gap", _ll_sgap))
        avail_w = float(_content_width(node, slot_width) or 1180.0)
        total_ratio = float(sum(ratios))
        usable_w = max(320.0, avail_w - col_gap * (len(items) - 1))
        split_inner_h = slot_height
        split_frole = node.get("focus_role")
        if isinstance(split_inner_h, (int, float)) and split_frole:
            sv_pad = 24.0 if split_frole == "context" else 20.0
            stag_h = 28.0 if node.get("focus_tag") else 0.0
            split_inner_h = max(140.0, float(split_inner_h) - sv_pad - stag_h)
        child_ok = True
        for idx, (child, r) in enumerate(zip(items, ratios)):
            col_w = usable_w * (float(r) / total_ratio)
            child_h = split_inner_h
            if isinstance(child, dict):
                child_is_container = child.get("block") in {"split", "stack"} or child.get("type") in {"split", "stack"}
                frole = child.get("focus_role")
                child_w = max(240.0, col_w)
                if isinstance(split_inner_h, (int, float)) and frole and not child_is_container:
                    v_pad = 24.0 if frole == "context" else 20.0
                    tag_h = 28.0 if child.get("focus_tag") else 0.0
                    child_h = max(140.0, float(split_inner_h) - v_pad - tag_h)
            else:
                child_w = col_w
            before_n = len(errors)
            _collect_block_errors(child, tokens, slot_width=child_w, slot_height=child_h, path=f"{path}.items[{idx}]", errors=errors)
            if len(errors) > before_n:
                child_ok = False
        if not child_ok:
            return None, errors
        try:
            return lower_ui_block(node, tokens=tokens, slot_width=slot_width, slot_height=slot_height), errors
        except (TemplateInputError, ValueError, KeyError, TypeError, OSError) as exc:
            errors.append({
                "stage": "ui_block_expansion", "block_id": bid, "block": "split", "path": path,
                "slot_width": slot_width, "slot_height": slot_height,
                "error": str(exc),
                "diagnostic": copy.deepcopy(getattr(exc, "diagnostic", None) or {"code": "ui_block_expansion_failed", "node_id": bid, "path": path, "reason": str(exc)}),
            })
            return None, errors

    if block_name == "stack" or node_type == "stack":
        bid = str(node.get("id") or path)
        items = node.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 4:
            errors.append({
                "stage": "ui_block_expansion", "block_id": bid, "block": "stack", "path": path,
                "slot_width": slot_width, "slot_height": slot_height,
                "error": f"{bid}: stack requires 1..4 items",
                "diagnostic": {"code": "ui_block_invalid", "node_id": bid, "path": path, "reason": f"{bid}: stack requires 1..4 items"},
            })
            return None, errors
        if len(items) == 1:
            return _collect_block_errors(
                items[0], tokens, path=f"{path}.items[0]", errors=errors,
                slot_width=slot_width, slot_height=slot_height, _scope=_scope,
            )
        try:
            slots = _stack_slots(node, _content_width(node, slot_width), slot_height, _scope)
            before_n = len(errors)
            for idx, (ch, slot) in enumerate(zip(items, slots)):
                _collect_block_errors(ch, tokens, path=f"{path}.items[{idx}]", errors=errors, **slot)
            if len(errors) > before_n:
                return None, errors
            return lower_ui_block(node, tokens=tokens, slot_width=slot_width, slot_height=slot_height, _scope=_scope), errors
        except (TemplateInputError, ValueError, KeyError, TypeError, OSError) as exc:
            errors.append({
                "stage": "ui_block_expansion", "block_id": bid, "block": "stack", "path": path,
                "slot_width": slot_width, "slot_height": slot_height,
                "error": str(exc),
                "diagnostic": copy.deepcopy(getattr(exc, "diagnostic", None) or {"code": "ui_block_expansion_failed", "node_id": bid, "path": path, "reason": str(exc)}),
            })
            return None, errors

    try:
        return lower_ui_node(node, tokens=tokens, slot_width=slot_width, slot_height=slot_height,
                             _joint_height=_joint_height), errors
    except (TemplateInputError, ValueError, KeyError, TypeError, OSError) as exc:
        bid = str(node.get("id") or path)
        bkind = str(block_name or node_type or "unknown").removeprefix("ui.")
        errors.append({
            "stage": "ui_block_expansion",
            "block_id": bid,
            "block": bkind,
            "path": path,
            "slot_width": round(float(slot_width), 1) if isinstance(slot_width, (int, float)) else None,
            "slot_height": round(float(slot_height), 1) if isinstance(slot_height, (int, float)) else None,
            "error": str(exc),
            "diagnostic": copy.deepcopy(getattr(exc, "diagnostic", None) or {
                "code": "ui_block_expansion_failed",
                "node_id": bid,
                "block": bkind,
                "path": path,
                "reason": str(exc),
            }),
        })
        return None, errors


def expand_ui_blocks_in_page_collect(page, tokens=None, *, asset_root=None):
    """Expand a page's UI blocks while collecting ALL failing blocks instead of stopping at the first."""
    if not page_has_ui_blocks(page):
        return page, [], []
    if not isinstance(page, dict) or "blocks" not in page:
        try:
            expanded, used = expand_ui_blocks_in_page(page, tokens=tokens, asset_root=asset_root)
            return expanded, used, []
        except (TemplateInputError, ValueError, KeyError, TypeError, OSError) as exc:
            pid = str(page.get("id", "page")) if isinstance(page, dict) else "page"
            return None, [], [{
                "stage": "ui_block_expansion", "block_id": pid, "block": "layout", "path": "layout",
                "slot_width": None, "slot_height": None, "error": str(exc),
                "diagnostic": copy.deepcopy(getattr(exc, "diagnostic", None) or {"code": "ui_block_expansion_failed", "node_id": pid, "reason": str(exc)}),
            }]

    result = copy.deepcopy(page)
    pid = str(result.get("id", "page"))
    if "layout" in result:
        msg = f"{pid}: declare either 'blocks' or 'layout', not both"
        return None, [], [{"stage": "ui_block_expansion", "block_id": pid, "block": "page", "path": "blocks",
                           "slot_width": None, "slot_height": None, "error": msg,
                           "diagnostic": {"code": "ui_block_invalid", "node_id": pid, "reason": msg}}]
    blocks = result.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        msg = f"{pid}: page.blocks must be a nonempty array"
        return None, [], [{"stage": "ui_block_expansion", "block_id": pid, "block": "page", "path": "blocks",
                           "slot_width": None, "slot_height": None, "error": msg,
                           "diagnostic": {"code": "ui_block_invalid", "node_id": pid, "reason": msg}}]

    page_tokens = _effective_page_tokens(result, tokens)
    if asset_root is not None:
        page_tokens = dict(page_tokens) if isinstance(page_tokens, dict) else {}
        page_tokens["_asset_root"] = asset_root

    default_pad = [50, 34, 50, 28]
    is_fullbleed_hero = (
        len(blocks) == 1
        and isinstance(blocks[0], dict)
        and str(blocks[0].get("block", "")).removeprefix("ui.") == "hero_backdrop"
        and str(result.get("page_role") or result.get("intent") or "").strip().lower() in {"cover", "divider", "ending"}
        and not (isinstance(page_tokens, dict) and page_tokens.get("theme_pack"))
    )
    if is_fullbleed_hero:
        default_pad = [0, 0, 0, 0]
    elif (isinstance(page_tokens, dict) and isinstance(page_tokens.get("theme_pack"), dict)
            and page_tokens.get("_page_role", "content") not in {"cover", "closing"}):
        sp = page_tokens["theme_pack"].get("chrome", {}).get("safe_padding")
        if isinstance(sp, list) and len(sp) == 4:
            default_pad = list(sp)
    padding = result.get("padding", default_pad)
    _ll_gap = int((page_tokens.get("language_layout") or {}).get("page_gap") or 16) if isinstance(page_tokens, dict) else 16
    gap = result.get("gap", _ll_gap)
    pad_l = padding[0] if isinstance(padding, list) and len(padding) >= 1 else (padding if isinstance(padding, (int, float)) else 50)
    pad_t = padding[1] if isinstance(padding, list) and len(padding) >= 2 else pad_l
    pad_r = padding[2] if isinstance(padding, list) and len(padding) >= 3 else pad_l
    pad_b = padding[3] if isinstance(padding, list) and len(padding) >= 4 else pad_t
    page_inner_w = max(640.0, 1280.0 - float(pad_l) - float(pad_r))
    page_inner_h = max(420.0, 720.0 - float(pad_t) - float(pad_b))
    est_heights = [_estimate_block_height(b, page_inner_w) for b in blocks]
    fixed_h = sum(h for h in est_heights if h is not None)
    flex_cnt = sum(1 for h in est_heights if h is None)
    has_extra_sibling = any(
        isinstance(b, dict) and str(b.get("block", "")).removeprefix("ui.") not in {"slide_header", "source_footer"}
        for b, h in zip(blocks, est_heights) if h is not None
    ) or flex_cnt >= 2 or any(
        isinstance(b, dict) and (b.get("block") in {"split", "stack"} or b.get("type") in {"split", "stack"})
        for b in blocks
    )
    tight_vertical = (float(pad_t) + float(pad_b)) > 68.0
    per_flex_h = (
        max(180.0, (page_inner_h - fixed_h - float(gap) * max(0, len(blocks) - 1) - 12.0) / max(1, flex_cnt))
        if ((has_extra_sibling or tight_vertical) and flex_cnt >= 1) else None
    )

    errors = []
    for idx, (b, h) in enumerate(zip(blocks, est_heights)):
        _collect_block_errors(
            b, page_tokens,
            slot_width=page_inner_w,
            slot_height=(page_inner_h if is_fullbleed_hero else (per_flex_h if h is None else None)),
            path=f"blocks[{idx}]",
            errors=errors,
            _scope=_joint_scope(page, idx, tokens, asset_root),
        )
    if errors:
        return None, [], errors
    expanded, used = expand_ui_blocks_in_page(page, tokens=tokens, asset_root=asset_root)
    return expanded, used, []


def expand_ui_blocks_in_document(document, tokens=None, *, asset_root=None):
    """Lower ui_blocks across all pages of an author document (returning a copy and usage map)."""
    if not isinstance(document, dict) or not isinstance(document.get("pages"), list):
        return document, {}
    if not any(page_has_ui_blocks(p) for p in document["pages"]):
        return document, {}
    out = copy.deepcopy(document)
    eff_tokens = tokens
    brief_doc = out.get("brief") if isinstance(out.get("brief"), dict) else {}
    raw_dprof = str(brief_doc.get("discourse_profile") or "").strip().lower()
    raw_hmode = str(brief_doc.get("header_mode") or "").strip().lower()
    if (raw_dprof or raw_hmode) and not (isinstance(eff_tokens, dict) and eff_tokens.get("header_mode")):
        eff_tokens = dict(eff_tokens) if isinstance(eff_tokens, dict) else {}
        if raw_dprof:
            eff_tokens.setdefault("discourse_profile", raw_dprof)
        if raw_hmode:
            eff_tokens["header_mode"] = raw_hmode
        elif raw_dprof == "zh_institutional":
            eff_tokens["header_mode"] = "zh_nominal_topic"
        elif raw_dprof in {"en_executive", "jv_bilingual_en"}:
            eff_tokens["header_mode"] = "en_kicker_action"
    raw_cskin = brief_doc.get("custom_skin")
    if raw_cskin is not None and not (isinstance(eff_tokens, dict) and "_custom_skin" in eff_tokens):
        from presentation_ui_styles import normalize_custom_skin
        has_tp = bool(
            (isinstance(eff_tokens, dict) and eff_tokens.get("theme_pack"))
            or (isinstance(out.get("brief"), dict) and out["brief"].get("theme_pack"))
        )
        eff_tokens = dict(eff_tokens) if isinstance(eff_tokens, dict) else {}
        eff_tokens["_custom_skin"] = normalize_custom_skin(raw_cskin, has_locked_theme_pack=has_tp)
    usage = {}
    new_pages = []
    for page in out["pages"]:
        expanded, used = expand_ui_blocks_in_page(page, tokens=eff_tokens, asset_root=asset_root)
        new_pages.append(expanded)
        if used:
            usage[expanded["id"]] = used
    out["pages"] = new_pages
    return out, usage
