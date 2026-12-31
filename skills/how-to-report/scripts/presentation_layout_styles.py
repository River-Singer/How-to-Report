"""Orthogonal 4-Style Layout Eigenvalues Engine (`brief.layout_style`, HTR v1.7.0).

Decouples presentation layout aesthetic from slide content and Point-Vector (`L1`) topology
across 5 orthogonal Layout Style Eigenvalues (`E1..E5`):
  - E1 Canvas & Figure-Ground : pure white vs mist-blue `#F3F6FA` vs archival paper `#FAF9F5`
  - E2 Curvature & Shape Grammar: sharp 90deg rect vs soft capsule `rx=18`/pill vs chamfered poly/κ-curve
  - E3 Containerization Ratio  : framed boxes (~0.95) vs borderless Bento (~0.75) vs frameless Swiss (~0.10)
  - E4 Spatial Grid & Gravity  : Cartesian grid vs Bento mosaic vs polar/orbital curve vs editorial columns
  - E5 Typographic Contrast    : balanced executive (`1.5x`) vs monumental Swiss numerals (`3.5x`)

Governance boundary:
  - Default is `classic_grid` (100% backward-compatible with corporate/JV Classic decks).
  - NEVER overrides a locked enterprise `theme_pack` (private corporate packs remain locked).
"""
from __future__ import annotations

import copy
from typing import Any

from report_ppt import TemplateInputError


LAYOUT_STYLE_ALIASES: dict[str, str] = {
    "classic": "classic_grid",
    "classic_grid": "classic_grid",
    "default": "classic_grid",
    "grid": "classic_grid",
    "soft_capsule_bento": "soft_capsule_bento",
    "bento": "soft_capsule_bento",
    "capsule": "soft_capsule_bento",
    "soft_bento": "soft_capsule_bento",
    "rounded": "soft_capsule_bento",
    "style_a": "soft_capsule_bento",
    "heterogeneous_topology": "heterogeneous_topology",
    "heterogeneous": "heterogeneous_topology",
    "topology": "heterogeneous_topology",
    "organic": "heterogeneous_topology",
    "style_b": "heterogeneous_topology",
    "frameless_swiss": "frameless_swiss",
    "swiss": "frameless_swiss",
    "frameless": "frameless_swiss",
    "editorial": "frameless_swiss",
    "style_c": "frameless_swiss",
}


LAYOUT_STYLE_PROFILES: dict[str, dict[str, Any]] = {
    "classic_grid": {
        "id": "classic_grid",
        "label_zh": "经典商务网格",
        "label_en": "Classic Grid",
        "summary": "纯白画布、全直角框线与清晰左色条，端庄克制；默认适用企业内审、党政汇报与外方董事会。",
        "when_to_use": "企业内部正式汇报、合资/外方管理层评审、党政/国企上行材料（默认轨）。",
        "canvas_bg": "#FFFFFF",
        "allowed_backgrounds": ["#FFFFFF"],
        "card_radius": 0,
        "pill_radius": 0,
        "container_mode": "framed_card",
        "shape_grammar": "sharp_rect",
        "numeral_scale": 1.0,
        "hairline_weight": 1.2,
        "table_skin_default": None,
        "card_fill": "#FFFFFF",
        "muted_bg": "#F8FAFC",
        "accent_soft": "#EBF5FC",
        "risk_soft": "#FDF2F2",
        "rule_color": "#CBD5E1",
        "eigenvalues": {
            "E1_canvas_figure_ground": "white_canvas_framed_contrast",
            "E2_curvature_shape": "sharp_rect_rx0",
            "E3_containerization_ratio": 0.92,
            "E4_spatial_gravity": "cartesian_grid",
            "E5_typographic_contrast": 1.5,
        },
    },
    "soft_capsule_bento": {
        "id": "soft_capsule_bento",
        "label_zh": "柔焦圆角便当盒",
        "label_en": "Soft Capsule Bento",
        "summary": "雾灰画布 (#F3F6FA) 托浮无边框纯白大圆角卡片 (rx=18) 与胶囊标签，用图底反差取代硬边框，兼具现代科技亲和力与清晰分区。",
        "when_to_use": "产品发布、数字化/AI 场景宣讲、内部创新推介、对外客户方案演示。",
        "canvas_bg": "#F3F6FA",
        "allowed_backgrounds": ["#F3F6FA", "#FFFFFF"],
        "card_radius": 18,
        "pill_radius": 999,
        "container_mode": "borderless_bento",
        "shape_grammar": "soft_capsule",
        "numeral_scale": 1.15,
        "hairline_weight": 1.0,
        "table_skin_default": "borderless_clean",
        "card_fill": "#FFFFFF",
        "muted_bg": "#EAF0F7",
        "accent_soft": "#E8F2FC",
        "risk_soft": "#FDECEC",
        "rule_color": "#D5DFEA",
        "eigenvalues": {
            "E1_canvas_figure_ground": "mist_canvas_floating_white_tiles",
            "E2_curvature_shape": "multi_tier_rounded_rx18_pill",
            "E3_containerization_ratio": 0.72,
            "E4_spatial_gravity": "asymmetric_bento_mosaic",
            "E5_typographic_contrast": 1.8,
        },
    },
    "heterogeneous_topology": {
        "id": "heterogeneous_topology",
        "label_zh": "异构几何拓扑",
        "label_en": "Heterogeneous Topology",
        "summary": "打破千篇一律的矩形网格，用切角八边形/六边形、同心圆环、κ-Curve 贝塞尔弧线与菱形双刃分水岭直接表达点—线拓扑张力。",
        "when_to_use": "架构演进、机制推演、战略双刃剑剖析、生态闭环与工作流方法论展示。",
        "canvas_bg": "#FFFFFF",
        "allowed_backgrounds": ["#FFFFFF", "#F8FAFC"],
        "card_radius": 8,
        "pill_radius": 12,
        "container_mode": "faceted_open",
        "shape_grammar": "polygon_curve",
        "numeral_scale": 1.2,
        "hairline_weight": 1.3,
        "table_skin_default": "bottom_rule_white",
        "card_fill": "#FFFFFF",
        "muted_bg": "#F4F7FB",
        "accent_soft": "#E9F4FC",
        "risk_soft": "#FDF0F1",
        "rule_color": "#C5D2E0",
        "eigenvalues": {
            "E1_canvas_figure_ground": "crisp_white_faceted_nodes",
            "E2_curvature_shape": "chamfer_polygon_concentric_kappa",
            "E3_containerization_ratio": 0.58,
            "E4_spatial_gravity": "polar_orbital_curve_flow",
            "E5_typographic_contrast": 1.9,
        },
    },
    "frameless_swiss": {
        "id": "frameless_swiss",
        "label_zh": "无框瑞士编辑风",
        "label_en": "Frameless Swiss Editorial",
        "summary": "暖白宣纸画布 (#FAF9F5) 上去掉 90% 封闭框线，凭极细墨色发丝线、巨型序号锚点与 Booktabs 学术表建立极高呼吸感与杂志秩序。",
        "when_to_use": "高管研报留档、咨询方法论、思想分享、深度分析与极简印刷质感材料。",
        "canvas_bg": "#FAF9F5",
        "allowed_backgrounds": ["#FAF9F5", "#FFFFFF"],
        "card_radius": 0,
        "pill_radius": 0,
        "container_mode": "frameless_editorial",
        "shape_grammar": "swiss_hairline",
        "numeral_scale": 2.4,
        "hairline_weight": 1.25,
        "table_skin_default": "booktabs_academic",
        "card_fill": "#FAF9F5",
        "muted_bg": "#F2EFE8",
        "accent_soft": "#EAEFF4",
        "risk_soft": "#F7ECEC",
        "rule_color": "#2C353D",
        "eigenvalues": {
            "E1_canvas_figure_ground": "archival_paper_ink_contrast",
            "E2_curvature_shape": "swiss_hairline_zero_box",
            "E3_containerization_ratio": 0.12,
            "E4_spatial_gravity": "editorial_baseline_columns",
            "E5_typographic_contrast": 3.5,
        },
    },
}


def resolve_layout_style(spec: Any) -> dict[str, Any]:
    """Validate and normalize `brief.layout_style` string or dict into a canonical profile dict."""
    if spec is None:
        return copy.deepcopy(LAYOUT_STYLE_PROFILES["classic_grid"])
    raw = spec.get("id") if isinstance(spec, dict) else spec
    if not isinstance(raw, str) or not raw.strip():
        raise TemplateInputError(
            "brief.layout_style: expected one of 'classic_grid', 'soft_capsule_bento', "
            "'heterogeneous_topology', 'frameless_swiss'"
        )
    key = LAYOUT_STYLE_ALIASES.get(raw.strip().lower().replace("-", "_"))
    if not key or key not in LAYOUT_STYLE_PROFILES:
        valid = ", ".join(LAYOUT_STYLE_PROFILES.keys())
        raise TemplateInputError(f"brief.layout_style: unknown {raw!r}; expected one of: {valid}")
    return copy.deepcopy(LAYOUT_STYLE_PROFILES[key])


def active_layout_style(tokens: dict[str, Any] | None) -> dict[str, Any]:
    """Return active layout_style profile from resolved tokens (defaults to classic_grid)."""
    if isinstance(tokens, dict):
        ls = tokens.get("layout_style")
        if isinstance(ls, dict) and ls.get("id") in LAYOUT_STYLE_PROFILES:
            return ls
        if isinstance(ls, str) and ls in LAYOUT_STYLE_PROFILES:
            return LAYOUT_STYLE_PROFILES[ls]
    return LAYOUT_STYLE_PROFILES["classic_grid"]


def active_layout_style_id(tokens: dict[str, Any] | None) -> str:
    return str(active_layout_style(tokens).get("id") or "classic_grid")


def apply_layout_style(tokens: dict[str, Any], style_spec: Any) -> dict[str, Any]:
    """Apply an orthogonal Layout Style Eigenvalues profile onto resolved tokens.

    Strictly a no-op when a locked corporate `theme_pack` is active, preserving private
    enterprise master governance.
    """
    if not isinstance(tokens, dict):
        return tokens
    if isinstance(tokens.get("theme_pack"), dict):
        # Locked enterprise Theme Packs govern canvas, corners & master shell exclusively.
        return tokens
    profile = resolve_layout_style(style_spec)
    out = copy.deepcopy(tokens)
    out["layout_style"] = profile
    if profile["id"] == "classic_grid":
        return out

    # E1: Canvas & surface tokens
    out.setdefault("canvas", {})["background"] = profile["canvas_bg"]
    pal_roles = out.setdefault("color", {}).setdefault("palette", {}).setdefault("roles", {})
    pal_roles["canvas"] = profile["canvas_bg"]
    pal_roles["surface"] = profile["card_fill"]
    pal_roles["accentSurface"] = profile["muted_bg"]
    pal_roles["border"] = profile["rule_color"]
    if profile["id"] == "frameless_swiss":
        pal_roles["neutral"] = "#8E8B82"

    # E2: Shape curvature token
    out.setdefault("shape", {})["cardRadius"] = int(profile["card_radius"])
    return out


def layout_style_catalog() -> dict[str, Any]:
    """Return structured catalog of all 4 Layout Style Eigenvalue systems for CLI discovery."""
    items = []
    for key, prof in LAYOUT_STYLE_PROFILES.items():
        items.append({
            "id": key,
            "label_zh": prof["label_zh"],
            "label_en": prof["label_en"],
            "summary": prof["summary"],
            "when_to_use": prof["when_to_use"],
            "canvas_bg": prof["canvas_bg"],
            "card_radius": prof["card_radius"],
            "container_mode": prof["container_mode"],
            "shape_grammar": prof["shape_grammar"],
            "eigenvalues": prof["eigenvalues"],
        })
    return {
        "count": len(items),
        "default": "classic_grid",
        "brief_field": "brief.layout_style",
        "enterprise_theme_pack_rule": "When brief.theme_pack is active, layout_style stays locked to the enterprise master.",
        "styles": items,
    }


# ---------------------------------------------------------------------------
# Shared SVG Shape-Grammar Primitives for Style B (Heterogeneous) & Style C (Swiss)
# ---------------------------------------------------------------------------

def chamfer_polygon_points(x: float, y: float, w: float, h: float, cut: float = 12.0) -> str:
    """Return SVG `<polygon points=...>` string for a crisp chamfered octagon."""
    c = max(4.0, min(float(cut), w * 0.22, h * 0.28))
    pts = [
        (x + c, y),
        (x + w - c, y),
        (x + w, y + c),
        (x + w, y + h - c),
        (x + w - c, y + h),
        (x + c, y + h),
        (x, y + h - c),
        (x, y + c),
    ]
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)


def top_chamfer_points(x: float, y: float, w: float, h: float, cut: float = 12.0) -> str:
    """Chamfered top corners only (for header bands inside chamfered octagon cards)."""
    c = max(4.0, min(float(cut), w * 0.22, h * 0.45))
    pts = [
        (x + c, y),
        (x + w - c, y),
        (x + w, y + c),
        (x + w, y + h),
        (x, y + h),
        (x, y + c),
    ]
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)


def hex_badge_points(cx: float, cy: float, r: float) -> str:
    """Flat-top regular hexagon centered at (cx, cy) with radius r."""
    import math
    pts = [
        (cx + r * math.cos(math.radians(60 * k)), cy + r * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)


def diamond_points(cx: float, cy: float, rx: float, ry: float) -> str:
    """Symmetric diamond centered at (cx, cy)."""
    return f"{cx:.1f},{cy - ry:.1f} {cx + rx:.1f},{cy:.1f} {cx:.1f},{cy + ry:.1f} {cx - rx:.1f},{cy:.1f}"
