"""Orthogonal Visual Style Skin System for HTR UI Blocks & Native Tables (v0.37).

Decouples *structural archetype* (63 UI blocks) from *visual surface skin*
("一类下的多种样式"), so a single archetype like `evidence_table`, `kpi_strip`,
`option_cards`, `swot_grid`, or `raci_matrix` cleanly switches between black
full-grid white-fill, black bottom-rule white-fill, booktabs, solid dark header,
zebra-banded, left-rail, or flat minimal styling without combinatorial block bloat.
"""
from __future__ import annotations

import math
import re
from typing import Any

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

CUSTOM_SKIN_STARTERS: dict[str, dict[str, Any]] = {
    "finance_research": {
        "name": "finance_research",
        "domain": "财经 / 投研 / 财报与经营财务分析",
        "description": "借鉴主流券商研报、投行财报与 FT 数据新闻排版：极细 0.5pt 表格框线、纯白数据格、高对比突出图表与克制底线指标卡。",
        "table": {
            "base_variant": "booktabs_academic",
            "header_rule_color": "#0F2942",
            "rule_color": "#CBD5E1",
            "outer_rule_width": 1.5,
            "inner_rule_width": 0.5,
            "header_fill": "#FFFFFF",
            "header_ink": "#0F2942",
            "body_fill": "#FFFFFF",
            "zebra_fill": "#F8FAFC",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "bottom_rule_white",
            "fill": "#FFFFFF",
            "border_color": "#CBD5E1",
            "border_width": 0.75,
            "accent_color": "#0F4C81",
            "accent_thickness": 2.0,
        },
        "flow": {
            "base_variant": "minimal_numbered",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "finance_audit",
            "show_gridlines": True,
            "show_values": True,
        },
    },
    "executive_minimal": {
        "name": "executive_minimal",
        "domain": "董事会 / 高管决策汇报 / 咨询战略",
        "description": "极低墨水比高管扫读风：无竖线黑底线表、去网格末端直标图表、简洁左轨或底线结论卡。",
        "table": {
            "base_variant": "bottom_rule_white",
            "header_rule_color": "#111827",
            "rule_color": "#D1D5DB",
            "outer_rule_width": 1.5,
            "inner_rule_width": 0.65,
            "header_fill": "#FFFFFF",
            "header_ink": "#111827",
            "body_fill": "#FFFFFF",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "left_accent_white",
            "fill": "#FFFFFF",
            "border_color": "#E2E8F0",
            "border_width": 0.85,
            "accent_color": "#0077C8",
            "accent_thickness": 3.0,
        },
        "flow": {
            "base_variant": "bottom_rule_white",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "consulting_minimal",
            "show_gridlines": False,
            "show_values": True,
        },
    },
    "industrial_engineering": {
        "name": "industrial_engineering",
        "domain": "制造 / 质量工程 / IT 架构与审计核对",
        "description": "强单元格边界、防跨列串行的工程台账与技术评审风格：清晰细框白底表、结构化实框节点与清晰对比指标。",
        "table": {
            "base_variant": "full_grid_white",
            "header_rule_color": "#1E293B",
            "rule_color": "#475569",
            "outer_rule_width": 1.4,
            "inner_rule_width": 0.75,
            "header_fill": "#F1F5F9",
            "header_ink": "#0F172A",
            "body_fill": "#FFFFFF",
            "vertical_rules": True,
        },
        "card": {
            "base_variant": "top_accent_white",
            "fill": "#FFFFFF",
            "border_color": "#94A3B8",
            "border_width": 1.0,
            "accent_color": "#0077C8",
            "accent_thickness": 3.0,
        },
        "flow": {
            "base_variant": "boxed_outline_white",
            "curve_mode": "bezier",
        },
        "chart": {
            "base_variant": "finance_audit",
            "show_gridlines": True,
            "show_values": True,
        },
    },
    "client_keynote": {
        "name": "client_keynote",
        "domain": "外部客户演示 / 试点展示 / 商业路演",
        "description": "高留白视觉聚焦风：无框留白摘要表、柔和纯色卡、去网格高突出数据图与流畅 κ-Curve 引导线。",
        "table": {
            "base_variant": "borderless_clean",
            "header_rule_color": "#1E293B",
            "rule_color": "#E2E8F0",
            "outer_rule_width": 1.2,
            "inner_rule_width": 0.5,
            "header_fill": "#FFFFFF",
            "header_ink": "#1E293B",
            "body_fill": "#FFFFFF",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "soft_tinted_flat",
            "fill": "#F8FAFC",
            "border_color": "#E2E8F0",
            "border_width": 0.75,
            "accent_color": "#0077C8",
            "accent_thickness": 3.0,
        },
        "flow": {
            "base_variant": "soft_flat",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "exec_highlight",
            "show_gridlines": False,
            "show_values": True,
        },
    },
}

# [DORMANT] Prism Glacier family temporarily shelved per user request so AI will not
# discover or invoke it via `discover --styles` or `brief.custom_skin`. Preserved here
# (and in `presentation_ui_prism.py`) for future re-enablement when ready.
_DORMANT_PRISM_SKINS: dict[str, dict[str, Any]] = {
    "prism_glacier": {
        "name": "prism_glacier",
        "label": "棱镜冰川 · Prism Glacier",
        "domain": "科技战略 / 数字化转型 / 产品发布 / 咨询级高管汇报",
        "description": "HTR 标志性几何形态皮肤（深海锚点 × 6 阶慢速蓝冰光谱）：封面/章节页采用 140 面 DDG 原生放射收敛低多边形底图配 54% 透感深蓝玻璃；正文表/图保持白底 0.6pt 冰蓝细表线与 κ-Curve 导流，6 大核心图示自动激活「棱镜冰川形态重构」（放射四棱片 / 冰川折光带 / 冰山棱冠战略屋 / 非对称斜切晶棱 / 正六棱晶层 / 45° 旋正菱晶矩阵），以深海宝蓝（#0B1F42）锚定唯一信息重点、经 6 阶连续冷光谱（#0B1F42→#143E78→#2268AD→#3E97D3→#7AC5EC→#DCF3FC）自然过渡至日光冰原。",
        "palette_overrides": {
            "primary": "#0C1834",
            "secondary": "#125EA8",
            "accent": "#3898D6",
            "positive": "#0D9488",
            "danger": "#DC2626",
            "muted": "#627D98",
            "surface": "#FFFFFF",
            "accentSurface": "#F2F7FC",
            "border": "#C9D8E6",
        },
        "backdrop": {
            "kind": "ddg_lowpoly",
            "facets": 140,
            "quad_palette": ["#0C1834", "#123E76", "#3898D6", "#F0F8FF"],
            "hero_ink": "#FFFFFF",
            "hero_sub_ink": "#E2F1FD",
            "hero_accent": "#7DD3FC",
            "scrim_fill": "#0B1E3D",
            "scrim_opacity": 0.54,
            "scrim_blend": "multiply_translucent",
            "default_scrim_tone": "dark",
            "ridge_highlight": True,
            "ridge_color": "#D8EEFF",
            "ridge_opacity": 0.24,
            "scope": "cover_and_divider",
        },
        "geometry": {
            "chamfer_px": 12,
            "corner_radius_px": 6,
            "accent_rail_px": 3.0,
            "style_archetype": "faceted_architectural",
            "morphology": "prism_blue_ice",
            "facet_stops": ["#0B1F42", "#143E78", "#2268AD", "#3E97D3", "#7AC5EC", "#DCF3FC"],
            "ridge_color": "#EDF8FF",
        },
        "table": {
            "base_variant": "booktabs_academic",
            "header_rule_color": "#0C1834",
            "rule_color": "#C9D8E6",
            "outer_rule_width": 1.4,
            "inner_rule_width": 0.6,
            "header_fill": "#FFFFFF",
            "header_ink": "#0B172A",
            "body_fill": "#FFFFFF",
            "body_ink": "#0B172A",
            "zebra_fill": "#F5F9FD",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "left_accent_white",
            "fill": "#FFFFFF",
            "border_color": "#C9D8E6",
            "border_width": 0.75,
            "accent_color": "#125EA8",
            "accent_thickness": 3.0,
        },
        "flow": {
            "base_variant": "minimal_numbered",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "consulting_minimal",
            "accent_color": "#125EA8",
            "show_gridlines": False,
            "show_values": True,
        },
    },
    "prism_obsidian": {
        "name": "prism_obsidian",
        "label": "棱镜曜石 · Prism Obsidian",
        "domain": "投融资路演 / 财经峰会 / 高端品牌发布",
        "description": "棱镜几何骨架衍生黑金皮肤：封面采用 140 面曜石炭黑→琥珀金低多边形渐变，正文保持白底深墨与细金线克制点缀。",
        "palette_overrides": {
            "primary": "#141821",
            "secondary": "#B47B2B",
            "accent": "#D49B38",
            "positive": "#0F766E",
            "danger": "#C83232",
            "muted": "#5E6878",
            "surface": "#FFFFFF",
            "accentSurface": "#FAF8F4",
            "border": "#DDD6C8",
        },
        "backdrop": {
            "kind": "ddg_lowpoly",
            "facets": 140,
            "quad_palette": ["#0F131A", "#252B37", "#7A5B2B", "#F6EFE2"],
            "hero_ink": "#FFFFFF",
            "hero_sub_ink": "#F3DFC1",
            "hero_accent": "#E5B454",
            "scope": "cover_and_divider",
        },
        "geometry": {
            "chamfer_px": 12,
            "corner_radius_px": 5,
            "accent_rail_px": 3.0,
            "style_archetype": "faceted_architectural",
        },
        "table": {
            "base_variant": "booktabs_academic",
            "header_rule_color": "#141821",
            "rule_color": "#DDD6C8",
            "outer_rule_width": 1.4,
            "inner_rule_width": 0.6,
            "header_fill": "#FFFFFF",
            "header_ink": "#141821",
            "body_fill": "#FFFFFF",
            "zebra_fill": "#FAF8F4",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "bottom_rule_white",
            "fill": "#FFFFFF",
            "border_color": "#DDD6C8",
            "border_width": 0.75,
            "accent_color": "#B47B2B",
            "accent_thickness": 2.5,
        },
        "flow": {
            "base_variant": "minimal_numbered",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "consulting_minimal",
            "accent_color": "#B47B2B",
            "show_gridlines": False,
            "show_values": True,
        },
    },
    "prism_emerald": {
        "name": "prism_emerald",
        "label": "棱镜苍翠 · Prism Emerald",
        "domain": "新能源 / 双碳 ESG / 绿色制造与供应链战略",
        "description": "棱镜几何骨架衍生苍翠皮肤：封面采用 140 面深松绿→翡翠青→雾白低多边形渐变，正文保持清透白底与低噪青灰细线。",
        "palette_overrides": {
            "primary": "#0C2924",
            "secondary": "#0F766E",
            "accent": "#14B8A6",
            "positive": "#059669",
            "danger": "#DC2626",
            "muted": "#52706B",
            "surface": "#FFFFFF",
            "accentSurface": "#F0FAF8",
            "border": "#C5DFDA",
        },
        "backdrop": {
            "kind": "ddg_lowpoly",
            "facets": 140,
            "quad_palette": ["#0A2420", "#115E59", "#2DD4BF", "#F0FDFA"],
            "hero_ink": "#FFFFFF",
            "hero_sub_ink": "#CCFBF1",
            "hero_accent": "#2DD4BF",
            "scope": "cover_and_divider",
        },
        "geometry": {
            "chamfer_px": 12,
            "corner_radius_px": 6,
            "accent_rail_px": 3.0,
            "style_archetype": "faceted_architectural",
        },
        "table": {
            "base_variant": "booktabs_academic",
            "header_rule_color": "#0C2924",
            "rule_color": "#C5DFDA",
            "outer_rule_width": 1.4,
            "inner_rule_width": 0.6,
            "header_fill": "#FFFFFF",
            "header_ink": "#0C2924",
            "body_fill": "#FFFFFF",
            "zebra_fill": "#F2FAF8",
            "vertical_rules": False,
        },
        "card": {
            "base_variant": "left_accent_white",
            "fill": "#FFFFFF",
            "border_color": "#C5DFDA",
            "border_width": 0.75,
            "accent_color": "#0F766E",
            "accent_thickness": 3.0,
        },
        "flow": {
            "base_variant": "minimal_numbered",
            "curve_mode": "kappa",
        },
        "chart": {
            "base_variant": "consulting_minimal",
            "accent_color": "#0F766E",
            "show_gridlines": False,
            "show_values": True,
        },
    },
}


def _safe_hex(val: Any, where: str) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str) or not _HEX_RE.fullmatch(val.strip()):
        raise ValueError(f"{where}: expected #RRGGBB hex color, got {val!r}")
    return val.strip().upper()


def _clamp_width(val: Any, where: str, lo: float = 0.4, hi: float = 2.5) -> float | None:
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        raise ValueError(f"{where}: expected finite numeric width, got {val!r}")
    return round(max(lo, min(hi, float(val))), 2)


def _ensure_wcag_ink(ink_hex: str, bg_hex: str, min_ratio: float = 4.5) -> str:
    """Guarantee >=4.5:1 WCAG contrast on custom skin text-on-fill pairs."""
    from presentation_palette import contrast_ratio
    if contrast_ratio(ink_hex, bg_hex) >= min_ratio:
        return ink_hex
    return "#111827" if contrast_ratio("#111827", bg_hex) >= contrast_ratio("#FFFFFF", bg_hex) else "#FFFFFF"


def normalize_custom_skin(raw: Any, *, has_locked_theme_pack: bool = False) -> dict[str, Any]:
    """Validate and normalize a deck-scoped `brief.custom_skin` specification.

    Enforces:
    - Strict #RRGGBB hex validation (no CSS gradients or arbitrary expressions on body surfaces).
    - Safe stroke/rule width clamping to [0.4, 2.5] px so thin 0.5pt financial rules work cleanly.
    - Automatic WCAG >=4.5:1 contrast correction for header/body ink on fill.
    - Corporate Theme Pack supremacy: when a locked enterprise master is active, brand palette
      overrides are suppressed while compatible hairline table/card refinements remain intact.
    """
    if isinstance(raw, str):
        key = raw.strip().lower()
        if key not in CUSTOM_SKIN_STARTERS:
            raise ValueError(f"brief.custom_skin: unknown starter {raw!r}; valid: {', '.join(sorted(CUSTOM_SKIN_STARTERS))}")
        spec = dict(CUSTOM_SKIN_STARTERS[key])
    elif isinstance(raw, dict):
        preset = raw.get("extends") or raw.get("preset")
        if isinstance(preset, str) and preset.strip().lower() in CUSTOM_SKIN_STARTERS:
            base = CUSTOM_SKIN_STARTERS[preset.strip().lower()]
            spec = {
                **base,
                **{k: v for k, v in raw.items() if k not in {"table", "card", "flow", "chart", "backdrop", "geometry", "palette_overrides"}},
                "palette_overrides": {**(base.get("palette_overrides") or {}), **(raw.get("palette_overrides") or {})} if isinstance(raw.get("palette_overrides"), dict) else dict(base.get("palette_overrides") or {}),
                "backdrop": {**(base.get("backdrop") or {}), **(raw.get("backdrop") or {})} if isinstance(raw.get("backdrop"), dict) else dict(base.get("backdrop") or {}),
                "geometry": {**(base.get("geometry") or {}), **(raw.get("geometry") or {})} if isinstance(raw.get("geometry"), dict) else dict(base.get("geometry") or {}),
                "table": {**(base.get("table") or {}), **(raw.get("table") or {})} if isinstance(raw.get("table"), dict) else dict(base.get("table") or {}),
                "card": {**(base.get("card") or {}), **(raw.get("card") or {})} if isinstance(raw.get("card"), dict) else dict(base.get("card") or {}),
                "flow": {**(base.get("flow") or {}), **(raw.get("flow") or {})} if isinstance(raw.get("flow"), dict) else dict(base.get("flow") or {}),
                "chart": {**(base.get("chart") or {}), **(raw.get("chart") or {})} if isinstance(raw.get("chart"), dict) else dict(base.get("chart") or {}),
            }
        else:
            spec = dict(raw)
    else:
        raise ValueError("brief.custom_skin must be a preset string or JSON object")

    out: dict[str, Any] = {
        "name": str(spec.get("name") or "custom_scene_skin").strip() or "custom_scene_skin",
        "domain": str(spec.get("domain") or "").strip(),
        "research_sources": [str(s).strip() for s in (spec.get("research_sources") or []) if str(s).strip()],
        "theme_pack_locked": bool(has_locked_theme_pack),
    }

    # Optional palette overrides (suppressed when locked corporate Theme Pack is active)
    pal_in = spec.get("palette_overrides")
    if isinstance(pal_in, dict) and not has_locked_theme_pack:
        pal_out: dict[str, str] = {}
        for rk in ("primary", "secondary", "accent", "danger", "positive", "muted", "surface", "accentSurface", "border"):
            if rk in pal_in and pal_in[rk] is not None:
                hx = _safe_hex(pal_in[rk], f"brief.custom_skin.palette_overrides.{rk}")
                if hx:
                    pal_out[rk] = hx
        if pal_out:
            out["palette_overrides"] = pal_out

    # Optional DDG low-poly geometric cover/divider backdrop tokens (suppressed under locked enterprise Theme Pack)
    bg_in = spec.get("backdrop")
    if isinstance(bg_in, dict) and not has_locked_theme_pack:
        kind = str(bg_in.get("kind") or "ddg_lowpoly").strip().lower()
        if kind == "ddg_lowpoly":
            quad_raw = bg_in.get("quad_palette") or ["#0C1834", "#123E76", "#3898D6", "#F0F8FF"]
            if not isinstance(quad_raw, (list, tuple)) or len(quad_raw) < 4:
                raise ValueError("brief.custom_skin.backdrop.quad_palette requires 4 #RRGGBB hex colors")
            quad_norm = [_safe_hex(c, f"brief.custom_skin.backdrop.quad_palette[{i}]") for i, c in enumerate(quad_raw[:4])]
            facets_raw = bg_in.get("facets", 140)
            facets_n = max(40, min(260, int(facets_raw)))
            out["backdrop"] = {
                "kind": "ddg_lowpoly",
                "facets": facets_n,
                "quad_palette": quad_norm,
                "hero_ink": _safe_hex(bg_in.get("hero_ink") or "#FFFFFF", "brief.custom_skin.backdrop.hero_ink") or "#FFFFFF",
                "hero_sub_ink": _safe_hex(bg_in.get("hero_sub_ink") or "#E6F4FD", "brief.custom_skin.backdrop.hero_sub_ink") or "#E6F4FD",
                "hero_accent": _safe_hex(bg_in.get("hero_accent") or "#9ED8FF", "brief.custom_skin.backdrop.hero_accent") or "#9ED8FF",
                "scrim_fill": _safe_hex(bg_in.get("scrim_fill") or "#102A48", "brief.custom_skin.backdrop.scrim_fill") or "#102A48",
                "scrim_opacity": round(max(0.35, min(0.95, float(bg_in.get("scrim_opacity", 0.56)))), 2),
                "scrim_blend": str(bg_in.get("scrim_blend") or "multiply_translucent").strip().lower(),
                "default_scrim_tone": str(bg_in.get("default_scrim_tone") or "dark").strip().lower(),
                "ridge_highlight": bool(bg_in.get("ridge_highlight", True)),
                "ridge_color": _safe_hex(bg_in.get("ridge_color") or "#E6F4FD", "brief.custom_skin.backdrop.ridge_color") or "#E6F4FD",
                "ridge_opacity": round(max(0.0, min(0.85, float(bg_in.get("ridge_opacity", 0.38)))), 2),
                "scope": str(bg_in.get("scope") or "cover_and_divider").strip().lower(),
            }

    # Optional architectural geometry tokens (chamfer / radius / rail thickness)
    geo_in = spec.get("geometry")
    if isinstance(geo_in, dict):
        geo_out: dict[str, Any] = {}
        if geo_in.get("chamfer_px") is not None:
            geo_out["chamfer_px"] = round(max(0.0, min(24.0, float(geo_in["chamfer_px"]))), 1)
        if geo_in.get("corner_radius_px") is not None:
            geo_out["corner_radius_px"] = round(max(0.0, min(16.0, float(geo_in["corner_radius_px"]))), 1)
        if geo_in.get("accent_rail_px") is not None:
            geo_out["accent_rail_px"] = _clamp_width(geo_in["accent_rail_px"], "brief.custom_skin.geometry.accent_rail_px", 1.0, 6.0)
        if geo_in.get("style_archetype"):
            geo_out["style_archetype"] = str(geo_in["style_archetype"]).strip().lower()
        if geo_in.get("morphology") and not has_locked_theme_pack:
            geo_out["morphology"] = str(geo_in["morphology"]).strip().lower()
        if geo_in.get("ridge_color"):
            rc = _safe_hex(geo_in["ridge_color"], "brief.custom_skin.geometry.ridge_color")
            if rc:
                geo_out["ridge_color"] = rc
        if isinstance(geo_in.get("facet_stops"), (list, tuple)) and len(geo_in["facet_stops"]) >= 3:
            geo_out["facet_stops"] = [
                _safe_hex(c, f"brief.custom_skin.geometry.facet_stops[{i}]")
                for i, c in enumerate(geo_in["facet_stops"][:6])
            ]
        if geo_out:
            out["geometry"] = geo_out

    # Table skin tokens
    tbl_in = spec.get("table")
    if isinstance(tbl_in, dict):
        tbl_out: dict[str, Any] = {}
        bv = tbl_in.get("base_variant")
        if bv is not None:
            bv_s = str(bv).strip().lower()
            if bv_s not in TABLE_STYLE_VARIANTS:
                raise ValueError(f"brief.custom_skin.table.base_variant: unknown {bv!r}")
            tbl_out["base_variant"] = bv_s
        for ck in ("rule_color", "header_rule_color", "header_fill", "header_ink", "body_fill", "body_ink", "zebra_fill"):
            if ck in tbl_in and tbl_in[ck] is not None:
                tbl_out[ck] = _safe_hex(tbl_in[ck], f"brief.custom_skin.table.{ck}")
        for wk in ("outer_rule_width", "inner_rule_width"):
            if wk in tbl_in and tbl_in[wk] is not None:
                tbl_out[wk] = _clamp_width(tbl_in[wk], f"brief.custom_skin.table.{wk}", 0.4, 2.5)
        if "vertical_rules" in tbl_in and tbl_in["vertical_rules"] is not None:
            tbl_out["vertical_rules"] = bool(tbl_in["vertical_rules"])
        # WCAG safeguard on header/body ink
        if "header_ink" in tbl_out or "header_fill" in tbl_out:
            hf = tbl_out.get("header_fill", "#FFFFFF")
            hi = tbl_out.get("header_ink", "#111827")
            tbl_out["header_ink"] = _ensure_wcag_ink(hi, hf)
        if "body_ink" in tbl_out or "body_fill" in tbl_out:
            bf = tbl_out.get("body_fill", "#FFFFFF")
            bi = tbl_out.get("body_ink", "#111827")
            tbl_out["body_ink"] = _ensure_wcag_ink(bi, bf)
        if tbl_out:
            out["table"] = tbl_out

    # Card skin tokens
    card_in = spec.get("card")
    if isinstance(card_in, dict):
        card_out: dict[str, Any] = {}
        bv = card_in.get("base_variant")
        if bv is not None:
            bv_s = str(bv).strip().lower()
            if bv_s not in CARD_STYLE_VARIANTS:
                raise ValueError(f"brief.custom_skin.card.base_variant: unknown {bv!r}")
            card_out["base_variant"] = bv_s
        for ck in ("fill", "border_color", "accent_color"):
            if ck in card_in and card_in[ck] is not None:
                if ck == "accent_color" and has_locked_theme_pack:
                    continue
                card_out[ck] = _safe_hex(card_in[ck], f"brief.custom_skin.card.{ck}")
        for wk, hi_lim in (("border_width", 2.5), ("accent_thickness", 5.0)):
            if wk in card_in and card_in[wk] is not None:
                card_out[wk] = _clamp_width(card_in[wk], f"brief.custom_skin.card.{wk}", 0.4, hi_lim)
        if card_out:
            out["card"] = card_out

    # Flow skin tokens
    flow_in = spec.get("flow")
    if isinstance(flow_in, dict):
        flow_out: dict[str, Any] = {}
        bv = flow_in.get("base_variant")
        if bv is not None:
            bv_s = str(bv).strip().lower()
            if bv_s not in FLOW_STYLE_VARIANTS:
                raise ValueError(f"brief.custom_skin.flow.base_variant: unknown {bv!r}")
            flow_out["base_variant"] = bv_s
        cm = flow_in.get("curve_mode")
        if cm is not None:
            cm_s = str(cm).strip().lower()
            if cm_s not in {"bezier", "kappa"}:
                raise ValueError(f"brief.custom_skin.flow.curve_mode: expected 'bezier' or 'kappa', got {cm!r}")
            flow_out["curve_mode"] = cm_s
        if flow_out:
            out["flow"] = flow_out

    # Chart skin tokens
    chart_in = spec.get("chart")
    if isinstance(chart_in, dict):
        chart_out: dict[str, Any] = {}
        bv = chart_in.get("base_variant")
        if bv is not None:
            bv_s = str(bv).strip().lower()
            if bv_s not in CHART_STYLE_VARIANTS:
                raise ValueError(f"brief.custom_skin.chart.base_variant: unknown {bv!r}")
            chart_out["base_variant"] = bv_s
        for bk in ("show_gridlines", "show_values", "show_totals"):
            if bk in chart_in and chart_in[bk] is not None:
                chart_out[bk] = bool(chart_in[bk])
        if "accent_color" in chart_in and chart_in["accent_color"] is not None and not has_locked_theme_pack:
            chart_out["accent_color"] = _safe_hex(chart_in["accent_color"], "brief.custom_skin.chart.accent_color")
        if chart_out:
            out["chart"] = chart_out

    return out


TABLE_STYLE_VARIANTS: dict[str, dict[str, str]] = {
    "default": {
        "label": "经典默认表（浅灰隔行底 + 细灰底线）",
        "en": "Classic Default (subtle zebra band + light bottom rule)",
        "when_to_use": "日常汇报常规明细表，向后兼容默认外观。",
    },
    "full_grid_white": {
        "label": "黑框全描边白底表（黑色四周描边 + 纯白填充）",
        "en": "Full Grid White (black/charcoal 4-side borders + pure white fill)",
        "when_to_use": "需要强单元格边界核对的财务明细、台账、审批规格与合规矩阵。",
    },
    "bottom_rule_white": {
        "label": "黑底线极简白底表（黑色底部描边 + 纯白填充）",
        "en": "Bottom Rule White (black/charcoal bottom border only + pure white fill)",
        "when_to_use": "高管审阅与咨询风现代清单，消除竖线干扰、保持清晰行序。",
    },
    "booktabs_academic": {
        "label": "经典三线表（顶底粗黑线 + 表头细线 + 纯白底）",
        "en": "Booktabs Three-Rule (thick top/bottom rules + header divider + white fill)",
        "when_to_use": "财务报表、研究对比、董事会摘要表等高克制出版级表格。",
    },
    "header_solid_grid": {
        "label": "深色实心表头全框表（深炭表头白字 + 四周细框白底）",
        "en": "Solid Dark Header Grid (dark header white text + full 4-side grid white body)",
        "when_to_use": "强调表头字段结构的正式评审表、方案规格对比表。",
    },
    "header_tinted_zebra": {
        "label": "浅灰表头斑马表（浅灰表头 + 隔行微底色 + 细底线）",
        "en": "Tinted Header Zebra (light gray header + alternating soft rows + bottom rules)",
        "when_to_use": "6行以上宽表，辅助横向扫读防串行。",
    },
    "borderless_clean": {
        "label": "无边框纯白留白表（仅表头细底线 + 对齐留白）",
        "en": "Borderless Clean (header rule only + generous whitespace)",
        "when_to_use": "2-4行轻量化指标摘要表或副栏注释表。",
    },
    "highlight_col": {
        "label": "推荐列高亮表（指定 highlight_column 语义描边与浅底）",
        "en": "Highlighted Column (accent outline & soft tint on highlight_column)",
        "when_to_use": "多方案并列对比中突出推荐方案列（配合 highlight_column 索引）。",
    },
}

CARD_STYLE_VARIANTS: dict[str, dict[str, str]] = {
    "solid_outline_white": {
        "label": "黑框四周描边白底卡（深黑/炭色全框 + 纯白填充）",
        "en": "Solid Outline White (dark 4-side border + pure white fill)",
        "when_to_use": "高清晰度结构卡片、表单字段、SWOT/看板/方案卡。",
    },
    "bottom_rule_white": {
        "label": "黑底线白底卡（仅底部粗描边 + 纯白填充）",
        "en": "Bottom Rule White (dark bottom stroke only + pure white fill)",
        "when_to_use": "去框化高管极简页面，仅用底部锚定线分隔区域。",
    },
    "top_accent_white": {
        "label": "顶色条白底卡（顶部语义强调条 + 细灰框白底）",
        "en": "Top Accent White (top semantic rule + hairline frame + white fill)",
        "when_to_use": "KPI 指标卡、多列方案对比、成熟度台阶。",
    },
    "left_accent_white": {
        "label": "左色轨白底卡（左侧竖向强调轨 + 细灰框白底）",
        "en": "Left Accent White (left vertical semantic rail + hairline frame + white fill)",
        "when_to_use": "结论横幅、利弊条目、风险应对、看板任务卡。",
    },
    "soft_tinted_flat": {
        "label": "浅纯色去框卡（浅灰/浅语义纯色底 + 无硬外框）",
        "en": "Soft Tinted Flat (subtle tinted fill + borderless)",
        "when_to_use": "现代低噪声卡片组，降低边框视觉杂波。",
    },
    "dark_header_body": {
        "label": "深色标头白底卡（顶部深炭标题栏 + 纯白正文框）",
        "en": "Dark Header Body (solid dark header band + white outlined body)",
        "when_to_use": "强层级模块、方案推荐卡、RACI/能力域标题卡。",
    },
    "minimal_outline": {
        "label": "细灰极简描边卡（浅灰细框 + 纯白填充）",
        "en": "Minimal Outline (light gray hairline + white fill)",
        "when_to_use": "高密度辅栏或背景退居灰阶的非焦点卡片。",
    },
}

FLOW_STYLE_VARIANTS: dict[str, dict[str, str]] = {
    "boxed_outline_white": {
        "label": "黑框白底节点流（四周描边白底工序/节点）",
        "en": "Boxed Outline White (dark outlined white nodes)",
    },
    "bottom_rule_white": {
        "label": "黑底线白底节点流（仅底部描边白底节点）",
        "en": "Bottom Rule White (bottom-ruled white nodes)",
    },
    "dark_header_step": {
        "label": "深头白身步骤卡（深色标头 + 白底内容）",
        "en": "Dark Header Step (solid dark step bar + white body)",
    },
    "minimal_numbered": {
        "label": "极简无框编号流（大号编号 + 细连接线）",
        "en": "Minimal Numbered (open numbered nodes + thin connectors)",
    },
    "soft_flat": {
        "label": "浅底扁平节点流（浅灰/语义纯色块无硬框）",
        "en": "Soft Flat (borderless subtle-filled nodes)",
    },
}

CHART_STYLE_VARIANTS: dict[str, dict[str, Any]] = {
    "consulting_minimal": {
        "label": "咨询极简风（去网格 + 末端直标 + 灰衬托单强调色）",
        "en": "Consulting Minimal (no gridlines, direct labels, muted grays + focal accent)",
        "defaults": {"legend_position": "direct", "show_gridlines": False, "show_values": True},
    },
    "finance_audit": {
        "label": "财务审计核对风（细水平参考网 + 顶部图例 + 精确总计标）",
        "en": "Finance Audit (fine horizontal gridlines, top legend, explicit values & totals)",
        "defaults": {"legend_position": "top", "show_gridlines": True, "show_values": True, "show_totals": True},
    },
    "exec_highlight": {
        "label": "高管 10 秒聚焦风（隐图例 + 去网格 + 仅突出核心极值与高亮项）",
        "en": "Executive Highlight (clean canvas, no legend/grid, direct focal values)",
        "defaults": {"legend_position": "none", "show_gridlines": False, "show_values": True},
    },
    "corporate_theme": {
        "label": "企业母版协调风（自动继承 Theme Pack 品牌主辅色与顶部图例）",
        "en": "Corporate Theme (harmonizes with Theme Pack brand palette & top legend)",
        "defaults": {"legend_position": "top", "show_gridlines": False, "show_values": True},
    },
}


def style_variants_catalog() -> dict[str, Any]:
    """Structured catalog for `report_engine.py discover --styles`."""
    return {
        "schema_version": "htr.style-variants.v1",
        "table_styles_count": len(TABLE_STYLE_VARIANTS),
        "card_styles_count": len(CARD_STYLE_VARIANTS),
        "flow_styles_count": len(FLOW_STYLE_VARIANTS),
        "chart_styles_count": len(CHART_STYLE_VARIANTS),
        "usage": (
            "Pass `table_style` on evidence_table / stage_table_with_rules / raci_matrix, "
            "`card_style` or `style_variant` on card/diagram blocks, `flow_style` on process/step/bpmn blocks, "
            "`options.chart_style` on any of the 68 FT charts, or declare a researched deck-scoped `brief.custom_skin` "
            "(thin table rules, prominent charts, kappa curves, etc.) when no corporate Theme Pack is locked."
        ),
        "table_styles": TABLE_STYLE_VARIANTS,
        "card_styles": CARD_STYLE_VARIANTS,
        "flow_styles": FLOW_STYLE_VARIANTS,
        "chart_styles": CHART_STYLE_VARIANTS,
        "custom_skin_starters": CUSTOM_SKIN_STARTERS,
        "scene_style_research_workflow": (
            "When no enterprise PPTX master is locked and the presentation targets a distinct domain "
            "(e.g., finance/equity research, industrial ops, healthcare, client keynote), first research "
            "mainstream authoritative deck conventions for that domain, then synthesize concrete tokens "
            "into `brief.custom_skin` (recording `research_sources`)."
        ),
    }


def resolve_table_cell_style(
    table_style_name: str,
    *,
    row_idx: int,
    col_idx: int,
    total_rows: int,
    body_start: int,
    is_title: bool,
    is_header: bool,
    title_variant: str,
    banded: bool,
    highlight_column: int | None,
    base_style: dict[str, Any],
    accent_hex: str = "#0077C8",
    accent_soft_hex: str = "#EAF3FB",
    custom_skin: dict[str, Any] | None = None,
) -> tuple[str, str, dict[str, dict[str, Any]]]:
    """Compute exact (fill_hex, ink_hex, 4-side borders) for one native PowerPoint table cell."""
    tbl_ov = (custom_skin or {}).get("table") if isinstance(custom_skin, dict) else None
    raw_name = (table_style_name or "").strip().lower()
    if (not raw_name or raw_name == "default") and isinstance(tbl_ov, dict) and tbl_ov.get("base_variant"):
        sname = str(tbl_ov["base_variant"]).strip().lower()
    else:
        sname = raw_name or "default"
    if sname not in TABLE_STYLE_VARIANTS:
        raise ValueError(f"unknown table_style {sname!r}; valid: {', '.join(sorted(TABLE_STYLE_VARIANTS))}")

    none_b = {"style": "none"}
    borders = {"left": none_b, "right": none_b, "top": none_b, "bottom": none_b}
    dark_ink = "#111827"
    white = "#FFFFFF"
    light_rule = base_style.get("rule_color", "#CBD5E1")
    dark_hdr = "#24303B"
    soft_hdr = "#F1F5F9"
    zebra_bg = base_style.get("band_fill", "#F8FAFC")

    def _apply_custom_table_overrides(
        c_fill: str, c_ink: str, c_borders: dict[str, dict[str, Any]]
    ) -> tuple[str, str, dict[str, dict[str, Any]]]:
        if not isinstance(tbl_ov, dict) or not tbl_ov or is_title:
            return c_fill, c_ink, c_borders
        out_fill, out_ink = c_fill, c_ink
        out_b = {k: dict(v) for k, v in c_borders.items()}
        hdr_rule_col = tbl_ov.get("header_rule_color") or tbl_ov.get("rule_color")
        inner_col = tbl_ov.get("rule_color")
        outer_w = tbl_ov.get("outer_rule_width")
        inner_w = tbl_ov.get("inner_rule_width")
        if is_header:
            if tbl_ov.get("header_fill"):
                out_fill = tbl_ov["header_fill"]
            if tbl_ov.get("header_ink"):
                out_ink = _ensure_wcag_ink(tbl_ov["header_ink"], out_fill)
            for side in ("top", "bottom"):
                if out_b[side].get("style") != "none":
                    if hdr_rule_col:
                        out_b[side]["color"] = hdr_rule_col
                    if outer_w is not None:
                        out_b[side]["width"] = outer_w if side == "top" else round(max(0.5, outer_w * 0.8), 2)
        else:
            is_alt = banded and row_idx >= body_start and (row_idx - body_start) % 2 == 1
            if is_alt and tbl_ov.get("zebra_fill") and sname in {"default", "header_tinted_zebra", "booktabs_academic"}:
                out_fill = tbl_ov["zebra_fill"]
            elif tbl_ov.get("body_fill") and sname != "highlight_col":
                out_fill = tbl_ov["body_fill"]
            if tbl_ov.get("body_ink"):
                out_ink = _ensure_wcag_ink(tbl_ov["body_ink"], out_fill)
            is_last = row_idx == total_rows - 1
            if out_b["bottom"].get("style") != "none":
                if is_last and outer_w is not None:
                    out_b["bottom"]["width"] = outer_w
                    if hdr_rule_col:
                        out_b["bottom"]["color"] = hdr_rule_col
                else:
                    if inner_w is not None:
                        out_b["bottom"]["width"] = inner_w
                    if inner_col:
                        out_b["bottom"]["color"] = inner_col
        if "vertical_rules" in tbl_ov:
            if tbl_ov["vertical_rules"]:
                vc = inner_col or light_rule
                vw = inner_w if inner_w is not None else 0.65
                out_b["left"] = {"style": "solid", "color": vc, "width": vw}
                out_b["right"] = {"style": "solid", "color": vc, "width": vw}
            else:
                out_b["left"] = {"style": "none"}
                out_b["right"] = {"style": "none"}
        else:
            for side in ("left", "right"):
                if out_b[side].get("style") != "none":
                    if inner_col:
                        out_b[side]["color"] = inner_col
                    if inner_w is not None:
                        out_b[side]["width"] = inner_w
        out_ink = _ensure_wcag_ink(out_ink, out_fill)
        return out_fill, out_ink, out_b

    if is_title:
        fill = base_style[{"white": "title_light_fill", "blue": "title_blue_fill", "primary": "title_fill"}[title_variant]]
        ink = base_style["title_light_text"] if title_variant == "white" else base_style["title_text"]
        if sname in {"full_grid_white", "header_solid_grid"}:
            b = {"style": "solid", "color": dark_ink, "width": 1.0}
            borders = {"left": b, "right": b, "top": b, "bottom": b}
        elif sname in {"bottom_rule_white", "booktabs_academic"}:
            borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.5}
        return fill, ink, borders

    if sname == "default":
        is_band = banded and row_idx >= body_start and (row_idx - body_start) % 2 == 0
        fill = base_style["band_fill"] if is_band else base_style["body_fill"]
        ink = base_style["text_color"]
        borders["bottom"] = {"style": "solid", "color": light_rule, "width": base_style.get("rule_width_px", 0.75)}
        return _apply_custom_table_overrides(fill, ink, borders)

    if sname == "full_grid_white":
        # User-requested style: black 4-side border + pure white fill
        fill = white
        ink = dark_ink
        thin = {"style": "solid", "color": dark_ink, "width": 1.0}
        thick_b = {"style": "solid", "color": dark_ink, "width": 1.75}
        borders = {"left": thin, "right": thin, "top": thin, "bottom": thick_b if is_header else thin}
        return _apply_custom_table_overrides(fill, ink, borders)

    if sname == "bottom_rule_white":
        # User-requested style: black bottom border only + pure white fill
        fill = white
        ink = dark_ink
        borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.75 if is_header else 1.0}
        return _apply_custom_table_overrides(fill, ink, borders)

    if sname == "booktabs_academic":
        fill = white
        ink = dark_ink
        if is_header:
            borders["top"] = {"style": "solid", "color": dark_ink, "width": 1.75}
            borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.1}
        elif row_idx == total_rows - 1:
            borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.75}
        else:
            borders["bottom"] = {"style": "solid", "color": "#E5E7EB", "width": 0.5}
        return _apply_custom_table_overrides(fill, ink, borders)

    if sname == "header_solid_grid":
        thin = {"style": "solid", "color": "#334155", "width": 0.85}
        if is_header:
            return _apply_custom_table_overrides(dark_hdr, white, {"left": thin, "right": thin, "top": thin, "bottom": thin})
        return _apply_custom_table_overrides(white, dark_ink, {"left": thin, "right": thin, "top": thin, "bottom": thin})

    if sname == "header_tinted_zebra":
        if is_header:
            borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.25}
            return _apply_custom_table_overrides(soft_hdr, dark_ink, borders)
        is_alt = (row_idx - body_start) % 2 == 1
        borders["bottom"] = {"style": "solid", "color": "#E2E8F0", "width": 0.75}
        return _apply_custom_table_overrides((zebra_bg if is_alt else white), dark_ink, borders)

    if sname == "borderless_clean":
        if is_header:
            borders["bottom"] = {"style": "solid", "color": dark_ink, "width": 1.0}
        return _apply_custom_table_overrides(white, dark_ink, borders)

    # highlight_col
    is_hi = highlight_column is not None and col_idx == highlight_column
    fill = accent_soft_hex if is_hi else (soft_hdr if is_header else white)
    ink = accent_hex if (is_hi and is_header) else dark_ink
    borders["bottom"] = {"style": "solid", "color": accent_hex if is_hi else light_rule, "width": 1.5 if is_header else 0.9}
    if is_hi:
        side_b = {"style": "solid", "color": accent_hex, "width": 1.4}
        borders["left"] = side_b
        borders["right"] = side_b
        if is_header:
            borders["top"] = {"style": "solid", "color": accent_hex, "width": 2.0}
        if row_idx == total_rows - 1:
            borders["bottom"] = {"style": "solid", "color": accent_hex, "width": 2.0}
    return _apply_custom_table_overrides(fill, ink, borders)


def resolve_layout_card_surface(
    card_style: str | None,
    *,
    accent_color: str = "primary",
    is_focal: bool = False,
    default_fill: str = "accentSurface",
    custom_skin: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a presentation_layout surface dict from a named orthogonal `card_style` + optional `custom_skin`."""
    card_ov = (custom_skin or {}).get("card") if isinstance(custom_skin, dict) else None
    sname = (card_style or "").strip().lower()
    if not sname and isinstance(card_ov, dict) and card_ov.get("base_variant"):
        sname = str(card_ov["base_variant"]).strip().lower()

    def _apply_card_ov(surf: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(card_ov, dict) or not card_ov:
            return surf
        out_s = dict(surf)
        if card_ov.get("fill") and out_s.get("fill") in {"surface", "accentSurface"}:
            out_s["fill"] = card_ov["fill"]
        if "stroke" in out_s:
            if card_ov.get("border_color") and not is_focal:
                out_s["stroke"] = card_ov["border_color"]
            if card_ov.get("border_width") is not None:
                out_s["stroke_width"] = card_ov["border_width"]
        if isinstance(out_s.get("accent"), dict):
            acc = dict(out_s["accent"])
            if card_ov.get("accent_color") and is_focal and acc.get("color") in {"secondary", "primary"}:
                acc["color"] = card_ov["accent_color"]
            if card_ov.get("accent_thickness") is not None:
                acc["thickness"] = card_ov["accent_thickness"]
            out_s["accent"] = acc
        return out_s

    if not sname:
        return _apply_card_ov({
            "fill": default_fill,
            "accent": {"kind": "rule", "color": accent_color, "thickness": 4 if is_focal else 3, "gap": 10},
        })
    if sname not in CARD_STYLE_VARIANTS:
        raise ValueError(f"unknown card_style {sname!r}; valid: {', '.join(sorted(CARD_STYLE_VARIANTS))}")

    if sname == "solid_outline_white":
        return _apply_card_ov({"fill": "surface", "stroke": accent_color if is_focal else "primary", "stroke_width": 1.6 if is_focal else 1.2})
    if sname == "bottom_rule_white":
        return _apply_card_ov({
            "fill": "surface",
            "accent": {"kind": "bottom_rule", "color": accent_color if is_focal else "primary", "thickness": 2.5 if is_focal else 1.5, "gap": 8},
        })
    if sname == "top_accent_white":
        return _apply_card_ov({
            "fill": "surface",
            "stroke": "border",
            "stroke_width": 1.0,
            "accent": {"kind": "rule", "color": accent_color, "thickness": 3.5 if is_focal else 2.5, "gap": 10},
        })
    if sname == "left_accent_white":
        return _apply_card_ov({
            "fill": "surface",
            "stroke": "border",
            "stroke_width": 1.0,
            "accent": {"kind": "rail", "color": accent_color, "thickness": 4 if is_focal else 3, "gap": 12},
        })
    if sname == "soft_tinted_flat":
        return _apply_card_ov({"fill": "accentSurface"})
    if sname == "dark_header_body":
        return _apply_card_ov({
            "fill": "surface",
            "stroke": "primary",
            "stroke_width": 1.2,
            "accent": {"kind": "rule", "color": "primary", "thickness": 6, "gap": 10},
        })
    # minimal_outline
    return _apply_card_ov({"fill": "surface", "stroke": "border", "stroke_width": 1.0})


def render_styled_card_svg(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    style_variant: str = "solid_outline_white",
    accent_color: str = "#111827",
    soft_fill: str = "#F6F8FA",
    border_color: str = "#D4DEE7",
    dark_color: str = "#111827",
    rx: float = 6.0,
    is_focal: bool = False,
) -> list[str]:
    """Emit crisp native-editable SVG primitives for a card box under any of the 7 `CARD_STYLE_VARIANTS`."""
    sname = (style_variant or "solid_outline_white").strip().lower()
    if sname not in CARD_STYLE_VARIANTS:
        sname = "solid_outline_white"
    stroke_col = accent_color if is_focal else dark_color
    els: list[str] = []

    if sname == "solid_outline_white":
        sw = 2.0 if is_focal else 1.3
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{stroke_col}" stroke-width="{sw}"/>')
    elif sname == "bottom_rule_white":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF"/>')
        sw = 2.6 if is_focal else 1.6
        els.append(f'<line x1="{x:.1f}" y1="{y + h:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="{stroke_col}" stroke-width="{sw}"/>')
    elif sname == "top_accent_white":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{accent_color if is_focal else border_color}" stroke-width="{1.5 if is_focal else 1.0}"/>')
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="4.5" rx="2" fill="{accent_color if is_focal else dark_color}"/>')
    elif sname == "left_accent_white":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{border_color}" stroke-width="1.0"/>')
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="4.5" height="{h:.1f}" rx="2" fill="{accent_color if is_focal else dark_color}"/>')
    elif sname == "soft_tinted_flat":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="{soft_fill}"/>')
        if is_focal:
            els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="none" stroke="{accent_color}" stroke-width="1.5"/>')
    elif sname == "dark_header_body":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{stroke_col}" stroke-width="1.2"/>')
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="28.0" rx="{rx:.1f}" fill="{accent_color if is_focal else dark_color}"/>')
        els.append(f'<rect x="{x:.1f}" y="{y + 20.0:.1f}" width="{w:.1f}" height="8.0" fill="{accent_color if is_focal else dark_color}"/>')
    else:  # minimal_outline
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{accent_color if is_focal else border_color}" stroke-width="{1.5 if is_focal else 1.0}"/>')
    return els


def render_styled_flow_node_svg(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    flow_style: str = "boxed_outline_white",
    accent_color: str = "#111827",
    soft_fill: str = "#F6F8FA",
    border_color: str = "#D4DEE7",
    dark_color: str = "#111827",
    rx: float = 6.0,
    is_focal: bool = False,
) -> tuple[list[str], str]:
    """Emit native-editable SVG primitives for a flow/process/step node under any of the 5 `FLOW_STYLE_VARIANTS`.

    Returns `(svg_elements, recommended_header_ink_hex)`.
    """
    sname = (flow_style or "boxed_outline_white").strip().lower()
    if sname not in FLOW_STYLE_VARIANTS:
        sname = "boxed_outline_white"
    stroke_col = accent_color if is_focal else dark_color
    els: list[str] = []
    hdr_ink = accent_color if is_focal else dark_color

    if sname == "boxed_outline_white":
        sw = 2.0 if is_focal else 1.3
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{stroke_col}" stroke-width="{sw}"/>')
    elif sname == "bottom_rule_white":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF"/>')
        sw = 2.6 if is_focal else 1.6
        els.append(f'<line x1="{x:.1f}" y1="{y + h:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="{stroke_col}" stroke-width="{sw}"/>')
    elif sname == "dark_header_step":
        hdr_h = min(38.0, max(26.0, h * 0.28))
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="#FFFFFF" stroke="{stroke_col}" stroke-width="1.2"/>')
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{hdr_h:.1f}" rx="{rx:.1f}" fill="{stroke_col}"/>')
        els.append(f'<rect x="{x:.1f}" y="{y + hdr_h - 8:.1f}" width="{w:.1f}" height="8.0" fill="{stroke_col}"/>')
        hdr_ink = "#FFFFFF"
    elif sname == "minimal_numbered":
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FFFFFF"/>')
        els.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + w:.1f}" y2="{y:.1f}" stroke="{accent_color if is_focal else border_color}" stroke-width="{2.5 if is_focal else 1.2}"/>')
    else:  # soft_flat
        els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="{soft_fill}"/>')
        if is_focal:
            els.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="none" stroke="{accent_color}" stroke-width="1.6"/>')
    return els, hdr_ink


# ============================================================================
# 4-Layer Algorithmic Joint (Archetype, Skin) Router + Whole-Deck Skin Lock
# ============================================================================

SKIN_FAMILY_BY_BLOCK: dict[str, str] = {
    # Table family (8 table_style variants)
    "evidence_table": "table",
    "stage_table_with_rules": "table",
    "raci_matrix": "table",
    "dimension_compare": "table",
    "relationship_matrix": "table",
    "value_matrix": "table",
    # Card family (7 card_style variants)
    "kpi_strip": "card",
    "callout_banner": "card",
    "decision_matrix": "card",
    "hub_spoke": "card",
    "input_platform_output": "card",
    "house_pillars": "card",
    "architecture_frame": "card",
    "business_capability_map": "card",
    "decision_ask": "card",
    "swot_grid": "card",
    "risk_heatmap": "card",
    "maturity_ladder": "card",
    "okr_cascade": "card",
    "kanban_board": "card",
    "option_cards": "card",
    "pros_cons_balance": "card",
    "as_is_to_be": "card",
    "bridge_gap": "card",
    "fork_paths": "card",
    "org_chart": "card",
    "organic_split_focus": "card",
    "milestone_wave": "card",
    "issue_tree": "card",
    "causal_loop": "card",
    "executive_dashboard": "card",
    "governance_escalation": "card",
    "data_lineage_flow": "card",
    # Flow family (5 flow_style variants)
    "step_sequence": "flow",
    "process_flow": "flow",
    "swimlane_flow": "flow",
    "triage_flow": "flow",
    "state_transition": "flow",
    "chevron_flow": "flow",
    "porter_value_chain": "flow",
    "service_blueprint": "flow",
    "vsm_flow": "flow",
    "sequence_diagram": "flow",
    "cycle_loop": "flow",
    "bpmn_gateway_flow": "flow",
}

SKIN_PARAM_BY_FAMILY: dict[str, str] = {
    "table": "table_style",
    "card": "card_style",
    "flow": "flow_style",
}

SKIN_INK_WEIGHT: dict[str, dict[str, float]] = {
    "table": {
        "borderless_clean": 0.15,
        "bottom_rule_white": 0.30,
        "booktabs_academic": 0.35,
        "default": 0.45,
        "header_tinted_zebra": 0.50,
        "highlight_col": 0.55,
        "full_grid_white": 0.78,
        "header_solid_grid": 0.90,
    },
    "card": {
        "minimal_outline": 0.25,
        "bottom_rule_white": 0.30,
        "soft_tinted_flat": 0.35,
        "top_accent_white": 0.45,
        "left_accent_white": 0.45,
        "solid_outline_white": 0.68,
        "dark_header_body": 0.88,
    },
    "flow": {
        "minimal_numbered": 0.22,
        "bottom_rule_white": 0.30,
        "soft_flat": 0.38,
        "boxed_outline_white": 0.68,
        "dark_header_step": 0.88,
    },
}

_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "finance_audit": (
        "财务", "审计", "合规", "预算", "核算", "台账", "明细", "对账", "成本", "税", "采购",
        "raci", "审批", "风控", "finance", "audit", "compliance", "ledger", "reconcil", "budget",
    ),
    "executive_briefing": (
        "高管", "董事会", "总裁", "执委会", "excom", "战略", "拍板", "结论前置", "10分钟", "一页纸",
        "汇报", "总览", "executive", "board", "ceo", "cfo", "strategy", "decision", "summary",
    ),
    "product_engineering": (
        "研发", "架构", "产品", "系统", "技术", "接口", "看板", "迭代", "蓝图", "价值流", "vsm",
        "流程", "泳道", "状态机", "engineering", "product", "architecture", "kanban", "sprint", "blueprint",
    ),
    "external_client_demo": (
        "客户", "对外演示", "产品发布", "发布会", "路演", "客户汇报", "商业演示", "售前", "试点展示",
        "品牌发布", "对外展示", "client", "customer", "external demo", "pitch", "showcase", "prospect", "marketing",
    ),
    "external_advisory_review": (
        "受托审阅", "外部审计", "独立审阅", "尽职调查", "咨询审阅", "口径核查", "合规核验", "外部专家",
        "方法复核", "审阅方", "advisory review", "external audit", "due diligence", "independent review", "verification",
    ),
}

_DOMAIN_SKIN_PRIORS: dict[str, dict[str, dict[str, float]]] = {
    "finance_audit": {
        "table": {"full_grid_white": 2.9, "booktabs_academic": 2.3, "header_solid_grid": 1.9, "bottom_rule_white": 1.0, "header_tinted_zebra": 1.2},
        "card": {"solid_outline_white": 2.6, "top_accent_white": 1.9, "left_accent_white": 1.3, "bottom_rule_white": 0.8},
        "flow": {"boxed_outline_white": 2.6, "dark_header_step": 1.6, "bottom_rule_white": 1.0},
    },
    "executive_briefing": {
        "table": {"bottom_rule_white": 3.0, "booktabs_academic": 2.5, "borderless_clean": 1.5, "highlight_col": 1.6, "default": 0.8},
        "card": {"bottom_rule_white": 2.7, "top_accent_white": 2.4, "left_accent_white": 2.0, "minimal_outline": 1.4},
        "flow": {"minimal_numbered": 2.6, "bottom_rule_white": 2.3, "boxed_outline_white": 1.2},
    },
    "product_engineering": {
        "table": {"header_tinted_zebra": 2.3, "bottom_rule_white": 2.1, "full_grid_white": 1.5, "header_solid_grid": 1.6},
        "card": {"left_accent_white": 2.5, "soft_tinted_flat": 2.2, "dark_header_body": 1.9, "solid_outline_white": 1.6},
        "flow": {"soft_flat": 2.5, "dark_header_step": 2.2, "boxed_outline_white": 1.8},
    },
    "external_client_demo": {
        "table": {"bottom_rule_white": 3.0, "borderless_clean": 2.6, "highlight_col": 2.1, "booktabs_academic": 1.5, "full_grid_white": 0.7},
        "card": {"top_accent_white": 2.9, "soft_tinted_flat": 2.6, "bottom_rule_white": 2.4, "minimal_outline": 1.8, "solid_outline_white": 0.9},
        "flow": {"minimal_numbered": 2.9, "soft_flat": 2.6, "bottom_rule_white": 2.1, "boxed_outline_white": 1.0},
    },
    "external_advisory_review": {
        "table": {"full_grid_white": 3.0, "booktabs_academic": 2.7, "header_solid_grid": 2.4, "bottom_rule_white": 1.1},
        "card": {"solid_outline_white": 2.9, "dark_header_body": 2.4, "top_accent_white": 1.8, "minimal_outline": 1.3},
        "flow": {"boxed_outline_white": 2.9, "dark_header_step": 2.4, "bottom_rule_white": 1.2},
    },
}


def parse_deck_skin_lock(raw: Any) -> dict[str, str]:
    """Normalize a deck-level skin lock (dict or single skin name) into `{table_style, card_style, flow_style}`."""
    if not raw:
        return {}
    out: dict[str, str] = {}
    if isinstance(raw, str):
        tok = raw.strip().lower()
        if tok in TABLE_STYLE_VARIANTS:
            out["table_style"] = tok
        if tok in CARD_STYLE_VARIANTS:
            out["card_style"] = tok
        if tok in FLOW_STYLE_VARIANTS:
            out["flow_style"] = tok
        return out
    if isinstance(raw, dict):
        for key, valid_map in (
            ("table_style", TABLE_STYLE_VARIANTS),
            ("card_style", CARD_STYLE_VARIANTS),
            ("flow_style", FLOW_STYLE_VARIANTS),
        ):
            val = raw.get(key) or raw.get(key.split("_")[0])
            if isinstance(val, str) and val.strip().lower() in valid_map:
                out[key] = val.strip().lower()
    return out


def _infer_density(density: str, features: dict[str, Any], intent_low: str) -> str:
    d = str(density or "auto").strip().lower()
    if d in {"low", "medium", "high"}:
        return d
    cols = int(features.get("cols") or features.get("columns") or 0)
    rows = int(features.get("rows") or features.get("item_count") or features.get("step_count") or 0)
    if cols >= 6 or rows >= 7 or any(k in intent_low for k in ("宽表", "高密", "明细台账", "全量清单", "8步", "6x5")):
        return "high"
    if (0 < cols <= 4 and 0 < rows <= 4) or any(k in intent_low for k in ("精简", "三项", "核心指标", "高管一页", "摘要")):
        return "low"
    return "medium"


def _extract_context_blob(intent: str, audience_context: dict[str, Any] | None, audience_profile: dict[str, Any] | None) -> str:
    parts = [str(intent or "")]
    if isinstance(audience_context, dict):
        parts.append(str(audience_context.get("raw_description") or ""))
        ct = audience_context.get("current_task") or {}
        if isinstance(ct, dict):
            parts.append(str(ct.get("objective") or ""))
            parts.append(str(ct.get("scene_type") or ""))
        sb = audience_context.get("scene_brief") or {}
        if isinstance(sb, dict):
            for sk in ("scene_id", "audience_relation", "decision_task", "medium", "prior_knowledge"):
                if sb.get(sk):
                    parts.append(str(sb[sk]))
        for field in ("active_preferences", "mandatory_obligations"):
            vals = audience_context.get(field) or []
            if isinstance(vals, list):
                parts.extend(str(v) for v in vals)
        # Also pull normalized context if caller passed normalize_audience_context() output
        norm = audience_context.get("normalized") if isinstance(audience_context.get("normalized"), dict) else {}
        if norm:
            parts.append(str(norm.get("raw_description") or ""))
            nct = norm.get("current_task") or {}
            if isinstance(nct, dict):
                parts.append(str(nct.get("objective") or ""))
            for field in ("active_preferences", "mandatory_obligations"):
                parts.extend(str(v) for v in (norm.get(field) or []))
    if isinstance(audience_profile, dict):
        parts.append(str(audience_profile.get("preset") or audience_profile.get("name") or ""))
    return " ".join(parts).casefold()


def recommend_visual_skin(
    target_archetype: str,
    intent: str = "",
    *,
    features: dict[str, Any] | None = None,
    audience_context: dict[str, Any] | None = None,
    audience_profile: dict[str, Any] | None = None,
    density: str = "auto",
    has_theme_pack: bool = False,
    theme_dark_canvas: bool = False,
    deck_skin_lock: dict[str, str] | str | None = None,
) -> dict[str, Any]:
    """4-layer algorithmic `(Archetype, Skin)` recommender with hard gates & whole-deck skin coherence.

    Layers:
      1. Kleene 3-valued hard gates (theme contrast, exact reconciliation / wide tables, sparse exec tables,
         focal column gating for `highlight_col`, high-density heavy-chrome blocking).
      2. Information density & ink-ratio adaptation.
      3. Audience Context x business domain soft utility.
      4. Whole-deck `deck_skin_lock` coherence bonus (+4.5) with explicit Layer-1 exception logging.
    """
    clean_block = str(target_archetype or "").strip().removeprefix("ui.")
    active_family = SKIN_FAMILY_BY_BLOCK.get(clean_block, "none")
    feats = features if isinstance(features, dict) else {}
    ctx_blob = _extract_context_blob(intent, audience_context, audience_profile)
    eff_density = _infer_density(density, feats, ctx_blob)
    lock_map = parse_deck_skin_lock(deck_skin_lock)

    # Detect active business/audience domain weights
    domain_hits: dict[str, int] = {}
    for dom, kws in _DOMAIN_SIGNALS.items():
        hits = sum(1 for kw in kws if kw in ctx_blob)
        if hits > 0:
            domain_hits[dom] = hits
    if not domain_hits:
        domain_hits = {"executive_briefing": 1}

    cols = int(feats.get("cols") or feats.get("columns") or 0)
    rows = int(feats.get("rows") or feats.get("item_count") or 0)
    exact_recon = bool(feats.get("exact_reconciliation") or feats.get("printable_form")) or any(
        k in ctx_blob for k in ("逐格", "核对", "核算台账", "审计底稿", "打印", "财务明细", "全框", "四周描边", "full_grid")
    )
    wants_bottom_rule = any(k in ctx_blob for k in ("底部描边", "黑底线", "无竖线", "三线表", "bottom_rule", "booktabs"))
    has_focal_col = bool(feats.get("has_focal_column") or feats.get("highlight_column") is not None) or any(
        k in ctx_blob for k in ("高亮推荐列", "推荐列", "高亮某列", "对比最优列", "highlight_col")
    )
    is_sparse_exec = (
        not exact_recon
        and (
            (0 < cols <= 4 and 0 < rows <= 5)
            or (eff_density == "low" and "executive_briefing" in domain_hits and "finance_audit" not in domain_hits)
        )
    )

    family_results: dict[str, dict[str, Any]] = {}
    all_gates: list[dict[str, Any]] = []

    for fam, variants_dict in (
        ("table", TABLE_STYLE_VARIANTS),
        ("card", CARD_STYLE_VARIANTS),
        ("flow", FLOW_STYLE_VARIANTS),
    ):
        param_key = SKIN_PARAM_BY_FAMILY[fam]
        locked_skin = lock_map.get(param_key)
        blocked: dict[str, str] = {}
        boosted: dict[str, tuple[float, str]] = {}

        # --- Layer 1: Hard Gates ---
        if fam == "table":
            if not has_focal_col:
                blocked["highlight_col"] = "未声明焦点推荐列（has_focal_column/highlight_column），禁用 highlight_col 防无意义染色"
            else:
                boosted["highlight_col"] = (4.2, "存在明确推荐/对比焦点列，解锁并提升 highlight_col")
            if exact_recon or cols >= 6:
                blocked["borderless_clean"] = "精确核算/宽表（cols>=6）禁用无边框样式以防跨列串行"
                boosted["full_grid_white"] = (3.2, "精确逐格核对/台账触发强边界硬优先：full_grid_white")
                if rows >= 7:
                    boosted["header_tinted_zebra"] = (2.6, "宽长表（rows>=7）提升浅斑马底线防横向串行")
            elif is_sparse_exec and not has_focal_col:
                blocked["full_grid_white"] = "精简高管摘要表（≤4列×≤5行）禁用重网格框噪声，保持低墨水比"
                blocked["header_solid_grid"] = "精简高管摘要表禁用深色实头全框重装饰"
                boosted["bottom_rule_white"] = (2.2, "高管极简扫读优先黑底线白底表 bottom_rule_white")
            if wants_bottom_rule and not exact_recon:
                boosted["bottom_rule_white"] = (max(boosted.get("bottom_rule_white", (0.0, ""))[0], 3.2), "显式底线/极简规则信号")
        elif fam == "card":
            if theme_dark_canvas:
                blocked["bottom_rule_white"] = "深色母版底布禁用纯白底线卡以防对比度失衡"
                boosted["solid_outline_white"] = (2.0, "深色母版需明确四边边界锚定")
            if eff_density == "high":
                blocked["dark_header_body"] = "高密度页面禁用深色粗标题条卡片以防挤压正文高度"
            if exact_recon:
                boosted["solid_outline_white"] = (2.6, "强边界核对场景提升四边实框白底卡")
            if wants_bottom_rule and not theme_dark_canvas:
                boosted["bottom_rule_white"] = (3.0, "显式极简底线风格信号")
        else:  # flow
            if eff_density == "high":
                blocked["dark_header_step"] = "高密多节点流程禁用粗深标头节点以保 ≥9pt 字号与可读性"
            if exact_recon:
                boosted["boxed_outline_white"] = (2.2, "正式审批/合规流程优先清晰四边黑框白底节点")
            if wants_bottom_rule:
                boosted["bottom_rule_white"] = (2.8, "显式极简底线风格信号")

        for b_skin, b_reason in blocked.items():
            if fam == active_family:
                all_gates.append({"layer": "L1_hard_gate", "family": fam, "skin": b_skin, "status": "BLOCKED", "reason": b_reason})

        # --- Layers 2, 3, 4: Score Feasible Skins ---
        candidates: list[dict[str, Any]] = []
        lock_exception = False
        lock_exception_reason = None
        if locked_skin and locked_skin in blocked:
            lock_exception = True
            lock_exception_reason = (
                f"全稿锁定皮肤 `{locked_skin}` 在本页被 L1 硬门禁豁免拦截（{blocked[locked_skin]}），"
                f"本页临时切换特例皮肤，其余正文页继续保持 `{locked_skin}`。"
            )

        for sname in variants_dict:
            if sname in blocked:
                continue
            ink = SKIN_INK_WEIGHT[fam].get(sname, 0.5)
            # Layer 2: Density & Ink-Ratio adaptation
            if eff_density == "high":
                density_score = (0.50 - ink) * 3.0
            elif eff_density == "low":
                density_score = (ink - 0.30) * 1.2 if fam != "table" else (0.45 - ink) * 1.4
            else:
                density_score = (0.52 - abs(ink - 0.45)) * 1.0

            # Layer 3: Audience Context x Domain soft utility
            dom_num = 0.0
            dom_den = sum(domain_hits.values())
            for dom, hcnt in domain_hits.items():
                dom_num += hcnt * _DOMAIN_SKIN_PRIORS.get(dom, {}).get(fam, {}).get(sname, 0.5)
            domain_score = dom_num / max(1, dom_den)

            # Layer 1 positive boosts
            gate_boost, gate_note = boosted.get(sname, (0.0, ""))

            # Layer 4: Whole-deck coherence lock
            lock_bonus = 4.5 if (locked_skin and sname == locked_skin) else 0.0

            # Gentle corporate theme pack neutrality bonus (pure white / clean rules harmonize with any brand accent)
            theme_bonus = 0.6 if (has_theme_pack and sname in {"bottom_rule_white", "full_grid_white", "top_accent_white", "left_accent_white", "boxed_outline_white"}) else 0.0

            total = round(domain_score + density_score + gate_boost + lock_bonus + theme_bonus, 3)
            reasons = []
            if lock_bonus > 0:
                reasons.append(f"L4 全稿皮肤锁定 (+{lock_bonus:.1f})：与前页保持视觉一致")
            if gate_note:
                reasons.append(f"L1 规则触发：{gate_note}")
            reasons.append(f"L2 密度={eff_density} (ink={ink:.2f}, Δ={density_score:+.2f})")
            reasons.append(f"L3 听众/域匹配 ({', '.join(sorted(domain_hits))}, +{domain_score:.2f})")
            if theme_bonus > 0:
                reasons.append("企业母版协调加成 (+0.6)")

            candidates.append({
                "skin": sname,
                "label": variants_dict[sname]["label"],
                "score": total,
                "ink_weight": ink,
                "reasons": reasons,
            })

        candidates.sort(key=lambda c: (-c["score"], c["skin"]))
        winner = candidates[0] if candidates else {"skin": next(iter(variants_dict)), "label": "", "score": 0.0, "reasons": ["fallback"]}
        family_results[fam] = {
            "recommended": winner["skin"],
            "label": winner["label"],
            "score": winner["score"],
            "reasons": winner["reasons"],
            "blocked": blocked,
            "lock_applied": bool(locked_skin and winner["skin"] == locked_skin),
            "lock_exception": lock_exception,
            "lock_exception_reason": lock_exception_reason,
            "top_candidates": candidates[:3],
        }

    # Recommendations for unused families are counterfactuals, not a deck choice.
    # Preserve an existing lock even when this slide needed a hard-gate exception.
    deck_skin_lock_next = dict(lock_map)
    active_res = family_results.get(active_family)
    if active_res:
        deck_skin_lock_next.setdefault(SKIN_PARAM_BY_FAMILY[active_family], active_res["recommended"])
    if has_theme_pack:
        rec_chart_style = "corporate_theme"
    elif "finance_audit" in domain_hits and exact_recon:
        rec_chart_style = "finance_audit"
    elif "executive_briefing" in domain_hits and eff_density == "low":
        rec_chart_style = "exec_highlight"
    else:
        rec_chart_style = "consulting_minimal"
    return {
        "schema_version": "htr.skin-recommendation.v1",
        "target_archetype": target_archetype,
        "active_skin_family": active_family,
        "skin_param": SKIN_PARAM_BY_FAMILY.get(active_family),
        "recommended_skin": active_res["recommended"] if active_res else (rec_chart_style if str(target_archetype).startswith(("ui.ft_chart", "chart.")) else None),
        "recommended_table_style": family_results["table"]["recommended"],
        "recommended_card_style": family_results["card"]["recommended"],
        "recommended_flow_style": family_results["flow"]["recommended"],
        "recommended_chart_style": rec_chart_style,
        "inferred_density": eff_density,
        "detected_domains": sorted(domain_hits),
        "hard_gates_applied": all_gates,
        "lock_applied": active_res["lock_applied"] if active_res else False,
        "lock_exception": active_res["lock_exception"] if active_res else False,
        "lock_exception_reason": active_res["lock_exception_reason"] if active_res else None,
        "reasons": active_res["reasons"] if active_res else ["本图示为独立图表/非皮肤族，沿用全稿主色与字阶"],
        "candidates": active_res["top_candidates"] if active_res else [],
        "deck_skin_lock_next": deck_skin_lock_next,
        "all_families": {
            fam: {
                "recommended": res["recommended"],
                "lock_applied": res["lock_applied"],
                "lock_exception": res["lock_exception"],
                "blocked": res["blocked"],
            }
            for fam, res in family_results.items()
        },
    }


def _lerp_pt(a: tuple[float, float], b: tuple[float, float], t: float) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _trim_cubic_for_arrow(
    p0: tuple[float, float],
    c1: tuple[float, float],
    c2: tuple[float, float],
    p3: tuple[float, float],
    trim_dist: float,
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Exact de Casteljau left-subdivision returning truncated cubic `(p0, q0, r0, b_pt)` whose end `b_pt`
    lies `trim_dist` back along the curve from `p3` so the curve terminates cleanly inside the arrowhead base."""
    def _eval(t: float) -> tuple[float, float]:
        u = 1.0 - t
        return (
            u**3 * p0[0] + 3 * u**2 * t * c1[0] + 3 * u * t**2 * c2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u**2 * t * c1[1] + 3 * u * t**2 * c2[1] + t**3 * p3[1],
        )

    if math.hypot(p3[0] - p0[0], p3[1] - p0[1]) <= trim_dist * 1.15:
        return p0, c1, c2, p3
    lo, hi = 0.02, 1.0
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        pt = _eval(mid)
        if math.hypot(p3[0] - pt[0], p3[1] - pt[1]) > trim_dist:
            lo = mid
        else:
            hi = mid
    t = 0.5 * (lo + hi)
    q0 = _lerp_pt(p0, c1, t)
    q1 = _lerp_pt(c1, c2, t)
    q2 = _lerp_pt(c2, p3, t)
    r0 = _lerp_pt(q0, q1, t)
    r1 = _lerp_pt(q1, q2, t)
    b_pt = _lerp_pt(r0, r1, t)
    return p0, q0, r0, b_pt


def _trim_quadratic_for_arrow(
    p0: tuple[float, float],
    ctrl: tuple[float, float],
    p2: tuple[float, float],
    trim_dist: float,
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Exact quadratic de Casteljau subdivision stopping `trim_dist` before `p2`."""
    def _eval(t: float) -> tuple[float, float]:
        u = 1.0 - t
        return (
            u * u * p0[0] + 2.0 * u * t * ctrl[0] + t * t * p2[0],
            u * u * p0[1] + 2.0 * u * t * ctrl[1] + t * t * p2[1],
        )

    if math.hypot(p2[0] - p0[0], p2[1] - p0[1]) <= trim_dist * 1.15:
        return p0, ctrl, p2
    lo, hi = 0.02, 1.0
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        pt = _eval(mid)
        if math.hypot(p2[0] - pt[0], p2[1] - pt[1]) > trim_dist:
            lo = mid
        else:
            hi = mid
    t = 0.5 * (lo + hi)
    q0 = _lerp_pt(p0, ctrl, t)
    q1 = _lerp_pt(ctrl, p2, t)
    b_pt = _lerp_pt(q0, q1, t)
    return p0, q0, b_pt


def render_tangent_arrowhead_svg(
    end_pt: tuple[float, float],
    tangent: tuple[float, float],
    *,
    color: str = "#0077C8",
    arrow_size: float = 9.0,
    embed_px: float = 1.0,
    anchor: str = "base",
) -> tuple[str, dict[str, Any]]:
    """Emit an exact isosceles triangle arrowhead whose symmetry axis is collinear with `tangent`
    and whose base edge is strictly 90-degree perpendicular to `tangent` (dot(base, tangent) == 0).

    - `anchor="base"`: base midpoint sits at `end_pt` (minus `embed_px` overlap), tip extends forward by `L`.
    - `anchor="tip"`: sharp apex lands at exact `end_pt`, base midpoint sits `L` behind `end_pt` along `-tangent`.
    """
    ex, ey = float(end_pt[0]), float(end_pt[1])
    dx, dy = float(tangent[0]), float(tangent[1])
    norm = math.hypot(dx, dy)
    if norm < 1e-9:
        raise ValueError("tangent vector must be non-zero")
    ux, uy = dx / norm, dy / norm
    px, py = -uy, ux

    L = float(arrow_size) * 1.28
    W = float(arrow_size) * 0.56
    if anchor == "tip":
        tip = (ex, ey)
        bx, by = ex - ux * L, ey - uy * L
    else:
        bx, by = ex - ux * float(embed_px), ey - uy * float(embed_px)
        tip = (bx + ux * L, by + uy * L)
    b1 = (bx + px * W, by + py * W)
    b2 = (bx - px * W, by - py * W)
    poly = (
        f'<polygon points="{tip[0]:.2f},{tip[1]:.2f} {b1[0]:.2f},{b1[1]:.2f} {b2[0]:.2f},{b2[1]:.2f}" '
        f'fill="{color}"/>'
    )
    return poly, {
        "base_mid": (bx, by),
        "tip": tip,
        "b1": b1,
        "b2": b2,
        "unit_tangent": (ux, uy),
        "length": L,
    }


def render_bezier_curve_svg(
    points: list[tuple[float, float]],
    *,
    role: str = "attention_guide",
    stroke: str = "#0077C8",
    stroke_width: float = 2.6,
    dashed: bool = False,
    arrow_end: bool | None = None,
    arrow_size: float = 9.0,
    fill_side: str | None = None,
    fill_opacity: float = 0.08,
) -> list[str]:
    """Emit native-editable cubic Bezier SVG primitives for organic `region_divider` or `attention_guide` curves.

    Uses exact de Casteljau subdivision when `arrow_end` is enabled so the rendered stroke terminates
    cleanly at the midpoint of the arrowhead base (`b_pt`) while the sharp apex lands at exact `points[-1]`,
    aligning the symmetry axis along the exact arrival chord/tangent with zero stroke bleed or notch.
    """
    if len(points) < 4 or (len(points) - 1) % 3 != 0:
        raise ValueError("render_bezier_curve_svg requires 3k + 1 points (4, 7, 10, ...)")
    pts = [(float(p[0]), float(p[1])) for p in points]
    want_arrow = (role == "attention_guide") if arrow_end is None else bool(arrow_end)
    arrow_len = float(arrow_size) * 1.28

    draw_pts = list(pts)
    arrow_tip = pts[-1]
    arrow_tan = (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1])
    if math.hypot(*arrow_tan) < 1e-6:
        arrow_tan = (pts[-1][0] - pts[-3][0], pts[-1][1] - pts[-3][1])

    if want_arrow:
        # Trim final cubic segment via exact de Casteljau subdivision so stroke stops cleanly at arrowhead base
        seg_p0, seg_c1, seg_c2, seg_p3 = draw_pts[-4], draw_pts[-3], draw_pts[-2], draw_pts[-1]
        _, q0, r0, b_pt = _trim_cubic_for_arrow(seg_p0, seg_c1, seg_c2, seg_p3, max(2.0, arrow_len - 1.2))
        if math.hypot(seg_p3[0] - b_pt[0], seg_p3[1] - b_pt[1]) > 1e-3:
            draw_pts[-3], draw_pts[-2], draw_pts[-1] = q0, r0, b_pt
            # Chord b_pt -> seg_p3 guarantees exact apex landing AND seamless arrival alignment with zero kink
            arrow_tan = (seg_p3[0] - b_pt[0], seg_p3[1] - b_pt[1])

    d_parts = [f"M {draw_pts[0][0]:.2f} {draw_pts[0][1]:.2f}"]
    for i in range(1, len(draw_pts), 3):
        c1, c2, end = draw_pts[i], draw_pts[i + 1], draw_pts[i + 2]
        d_parts.append(f"C {c1[0]:.2f} {c1[1]:.2f}, {c2[0]:.2f} {c2[1]:.2f}, {end[0]:.2f} {end[1]:.2f}")
    d_str = " ".join(d_parts)

    els: list[str] = []
    if role == "region_divider" and fill_side:
        p0, pn = pts[0], pts[-1]
        close_d = f"{d_str} L {pn[0]:.2f} {p0[1]:.2f} Z"
        els.append(f'<path d="{close_d}" fill="{fill_side}" fill-opacity="{fill_opacity:.2f}" stroke="none"/>')

    dash_attr = ' stroke-dasharray="7 5"' if dashed else ""
    els.append(
        f'<path d="{d_str}" fill="none" stroke="{stroke}" stroke-width="{stroke_width:.1f}" '
        f'stroke-linecap="butt"{dash_attr}/>'
    )

    if want_arrow:
        poly, _ = render_tangent_arrowhead_svg(arrow_tip, arrow_tan, color=stroke, arrow_size=arrow_size, anchor="tip")
        els.append(poly)
    return els


def render_kappa_curve_svg(
    waypoints: list[tuple[float, float]],
    *,
    role: str = "attention_guide",
    stroke: str = "#0077C8",
    stroke_width: float = 2.6,
    dashed: bool = False,
    arrow_end: bool | None = None,
    arrow_size: float = 9.0,
    closed: bool = False,
    fill: str = "none",
    fill_opacity: float = 1.0,
) -> list[str]:
    """Emit native-editable G2 κ-Curve SVG primitives (Yan et al., SIGGRAPH 2017) through sparse waypoints.

    Every interior waypoint is interpolated at exact local maximum curvature and losslessly elevated
    to cubic Bezier (`C`) so PowerPoint compiles it directly to `<a:cubicBezTo>` with zero bitmaps.
    """
    from presentation_curve_fit import fit_kappa_curve_path
    fitted = fit_kappa_curve_path(waypoints, closed=closed)
    cubic_segs = list(fitted["cubic_segments"])
    want_arrow = (False if closed else ((role == "attention_guide") if arrow_end is None else bool(arrow_end)))
    arrow_len = float(arrow_size) * 1.28

    arrow_tip = cubic_segs[-1][3]
    arrow_tan = (cubic_segs[-1][3][0] - cubic_segs[-1][2][0], cubic_segs[-1][3][1] - cubic_segs[-1][2][1])
    if math.hypot(*arrow_tan) < 1e-6:
        arrow_tan = (cubic_segs[-1][3][0] - cubic_segs[-1][0][0], cubic_segs[-1][3][1] - cubic_segs[-1][0][1])

    if want_arrow and cubic_segs:
        p0, c1, c2, p3 = cubic_segs[-1]
        _, q0, r0, b_pt = _trim_cubic_for_arrow(p0, c1, c2, p3, max(2.0, arrow_len - 1.2))
        if math.hypot(p3[0] - b_pt[0], p3[1] - b_pt[1]) > 1e-3:
            cubic_segs[-1] = (p0, q0, r0, b_pt)
            arrow_tan = (p3[0] - b_pt[0], p3[1] - b_pt[1])

    d_parts = [f"M {cubic_segs[0][0][0]:.2f} {cubic_segs[0][0][1]:.2f}"]
    for _, c1, c2, p3 in cubic_segs:
        d_parts.append(f"C {c1[0]:.2f} {c1[1]:.2f}, {c2[0]:.2f} {c2[1]:.2f}, {p3[0]:.2f} {p3[1]:.2f}")
    if closed:
        d_parts.append("Z")
    d_str = " ".join(d_parts)
    dash_attr = ' stroke-dasharray="7 5"' if dashed else ""
    fo_attr = f' fill-opacity="{fill_opacity:.2f}"' if fill != "none" and fill_opacity < 0.999 else ""
    els = [
        f'<path d="{d_str}" fill="{fill}"{fo_attr} stroke="{stroke}" stroke-width="{stroke_width:.1f}" '
        f'stroke-linecap="round" stroke-linejoin="round"{dash_attr}/>'
    ]
    if want_arrow:
        poly, _ = render_tangent_arrowhead_svg(arrow_tip, arrow_tan, color=stroke, arrow_size=arrow_size, anchor="tip")
        els.append(poly)
    return els


def render_quadratic_spline_svg(
    start: tuple[float, float],
    first_ctrl: tuple[float, float],
    waypoints: list[tuple[float, float]],
    *,
    stroke: str = "#CB333B",
    stroke_width: float = 2.6,
    dashed: bool = False,
    arrow_end: bool = True,
    arrow_size: float = 9.0,
) -> tuple[list[str], tuple[float, float]]:
    """Emit a smooth SVG quadratic Bezier chain (`M start Q ctrl wp0 ...`) with exact de Casteljau trimming
    and analytical terminal tangent `(P_end - C_last)`."""
    if not waypoints:
        raise ValueError("render_quadratic_spline_svg requires at least 1 waypoint")
    p0 = (float(start[0]), float(start[1]))
    ctrl = (float(first_ctrl[0]), float(first_ctrl[1]))
    wps = [(float(p[0]), float(p[1])) for p in waypoints]

    # Expand all implicit SVG `T` reflections into explicit quadratic segments (seg_start, seg_ctrl, seg_end)
    segs: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = []
    cur_start = p0
    cur_ctrl = ctrl
    for idx, wp in enumerate(wps):
        if idx > 0:
            cur_ctrl = (2.0 * cur_start[0] - cur_ctrl[0], 2.0 * cur_start[1] - cur_ctrl[1])
        segs.append((cur_start, cur_ctrl, wp))
        cur_start = wp

    last_s, last_c, last_e = segs[-1]
    exact_tangent = (last_e[0] - last_c[0], last_e[1] - last_c[1])
    draw_segs = list(segs)
    arrow_tan = exact_tangent
    if arrow_end:
        arrow_len = float(arrow_size) * 1.28
        _, q0, b_pt = _trim_quadratic_for_arrow(last_s, last_c, last_e, max(2.0, arrow_len - 1.2))
        if math.hypot(last_e[0] - b_pt[0], last_e[1] - b_pt[1]) > 1e-3:
            draw_segs[-1] = (last_s, q0, b_pt)
            arrow_tan = (last_e[0] - b_pt[0], last_e[1] - b_pt[1])

    d_parts = [f"M {draw_segs[0][0][0]:.2f} {draw_segs[0][0][1]:.2f}"]
    for _s, c, e in draw_segs:
        d_parts.append(f"Q {c[0]:.2f} {c[1]:.2f} {e[0]:.2f} {e[1]:.2f}")

    dash_attr = ' stroke-dasharray="8 5"' if dashed else ""
    els = [
        f'<path d="{" ".join(d_parts)}" fill="none" stroke="{stroke}" stroke-width="{stroke_width:.1f}" '
        f'stroke-linecap="butt"{dash_attr}/>'
    ]
    if arrow_end:
        poly, _ = render_tangent_arrowhead_svg(last_e, arrow_tan, color=stroke, arrow_size=arrow_size, anchor="tip")
        els.append(poly)
    return els, exact_tangent


def _elliptical_arc_center_params(
    start: tuple[float, float],
    end: tuple[float, float],
    rx: float,
    ry: float,
    *,
    x_axis_rotation_deg: float = 0.0,
    large_arc_flag: int = 0,
    sweep_flag: int = 1,
) -> dict[str, float] | None:
    """Exact W3C SVG F.6.5 endpoint-to-center parameterization."""
    x1, y1 = float(start[0]), float(start[1])
    x2, y2 = float(end[0]), float(end[1])
    rx_v, ry_v = abs(float(rx)), abs(float(ry))
    if rx_v < 1e-9 or ry_v < 1e-9 or (abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9):
        return None
    phi = math.radians(float(x_axis_rotation_deg))
    cphi, sphi = math.cos(phi), math.sin(phi)
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cphi * dx2 + sphi * dy2
    y1p = -sphi * dx2 + cphi * dy2

    lam = (x1p * x1p) / (rx_v * rx_v) + (y1p * y1p) / (ry_v * ry_v)
    if lam > 1.0:
        scale = math.sqrt(lam)
        rx_v *= scale
        ry_v *= scale

    num = max(0.0, rx_v * rx_v * ry_v * ry_v - rx_v * rx_v * y1p * y1p - ry_v * ry_v * x1p * x1p)
    den = max(1e-12, rx_v * rx_v * y1p * y1p + ry_v * ry_v * x1p * x1p)
    sign = -1.0 if int(large_arc_flag) == int(sweep_flag) else 1.0
    coef = sign * math.sqrt(num / den)
    cxp = coef * (rx_v * y1p / ry_v)
    cyp = coef * (-ry_v * x1p / rx_v)

    cx = cphi * cxp - sphi * cyp + (x1 + x2) / 2.0
    cy = sphi * cxp + cphi * cyp + (y1 + y2) / 2.0

    def _vec_angle(ux: float, uy: float, vx: float, vy: float) -> float:
        dot = max(-1.0, min(1.0, (ux * vx + uy * vy) / max(1e-12, math.hypot(ux, uy) * math.hypot(vx, vy))))
        ang = math.acos(dot)
        return -ang if (ux * vy - uy * vx) < 0 else ang

    vx1, vy1 = (x1p - cxp) / rx_v, (y1p - cyp) / ry_v
    vx2, vy2 = (-x1p - cxp) / rx_v, (-y1p - cyp) / ry_v
    theta1 = _vec_angle(1.0, 0.0, vx1, vy1)
    dtheta = _vec_angle(vx1, vy1, vx2, vy2)
    if int(sweep_flag) == 0 and dtheta > 0:
        dtheta -= 2.0 * math.pi
    elif int(sweep_flag) == 1 and dtheta < 0:
        dtheta += 2.0 * math.pi
    return {"cx": cx, "cy": cy, "rx": rx_v, "ry": ry_v, "phi": phi, "theta1": theta1, "dtheta": dtheta}


def elliptical_arc_terminal_tangent(
    start: tuple[float, float],
    end: tuple[float, float],
    rx: float,
    ry: float,
    *,
    x_axis_rotation_deg: float = 0.0,
    large_arc_flag: int = 0,
    sweep_flag: int = 1,
) -> tuple[float, float]:
    """Compute exact W3C SVG F.6.5 analytical terminal tangent vector of an SVG elliptical arc `A`."""
    cp = _elliptical_arc_center_params(
        start, end, rx, ry,
        x_axis_rotation_deg=x_axis_rotation_deg,
        large_arc_flag=large_arc_flag,
        sweep_flag=sweep_flag,
    )
    if cp is None:
        return (float(end[0]) - float(start[0]), float(end[1]) - float(start[1]))
    theta2 = cp["theta1"] + cp["dtheta"]
    dir_sign = 1.0 if cp["dtheta"] >= 0 else -1.0
    txp = dir_sign * (-cp["rx"] * math.sin(theta2))
    typ = dir_sign * (cp["ry"] * math.cos(theta2))
    cphi, sphi = math.cos(cp["phi"]), math.sin(cp["phi"])
    return (cphi * txp - sphi * typ, sphi * txp + cphi * typ)


def render_elliptical_arc_svg(
    start: tuple[float, float],
    end: tuple[float, float],
    rx: float,
    ry: float,
    *,
    x_axis_rotation_deg: float = 0.0,
    large_arc_flag: int = 0,
    sweep_flag: int = 1,
    stroke: str = "#1F7A4C",
    stroke_width: float = 3.0,
    dashed: bool = False,
    arrow_end: bool = True,
    arrow_size: float = 9.0,
) -> tuple[list[str], tuple[float, float]]:
    """Emit an SVG elliptical arc (`M x1 y1 A ... x2 y2`) trimmed cleanly to the arrowhead base
    so the sharp apex lands at exact `end` with zero base overhang or stroke bleed."""
    x1, y1 = float(start[0]), float(start[1])
    x2, y2 = float(end[0]), float(end[1])
    exact_tangent = elliptical_arc_terminal_tangent(
        (x1, y1), (x2, y2), rx, ry,
        x_axis_rotation_deg=x_axis_rotation_deg,
        large_arc_flag=large_arc_flag,
        sweep_flag=sweep_flag,
    )
    draw_end = (x2, y2)
    draw_large = int(large_arc_flag)
    out_rx, out_ry = abs(float(rx)), abs(float(ry))
    arrow_tan = exact_tangent

    if arrow_end:
        cp = _elliptical_arc_center_params(
            (x1, y1), (x2, y2), rx, ry,
            x_axis_rotation_deg=x_axis_rotation_deg,
            large_arc_flag=large_arc_flag,
            sweep_flag=sweep_flag,
        )
        if cp is not None:
            out_rx, out_ry = cp["rx"], cp["ry"]
            trim_dist = max(2.0, float(arrow_size) * 1.28 - 1.2)
            cphi, sphi = math.cos(cp["phi"]), math.sin(cp["phi"])

            def _arc_pt(frac: float) -> tuple[float, float]:
                th = cp["theta1"] + frac * cp["dtheta"]
                ex_p = cp["rx"] * math.cos(th)
                ey_p = cp["ry"] * math.sin(th)
                return (cp["cx"] + cphi * ex_p - sphi * ey_p, cp["cy"] + sphi * ex_p + cphi * ey_p)

            lo, hi = 0.02, 1.0
            for _ in range(26):
                mid = 0.5 * (lo + hi)
                pt = _arc_pt(mid)
                if math.hypot(x2 - pt[0], y2 - pt[1]) > trim_dist:
                    lo = mid
                else:
                    hi = mid
            frac = 0.5 * (lo + hi)
            b_pt = _arc_pt(frac)
            if math.hypot(x2 - b_pt[0], y2 - b_pt[1]) > 1e-3:
                draw_end = b_pt
                draw_large = 1 if abs(frac * cp["dtheta"]) > math.pi else 0
                arrow_tan = (x2 - b_pt[0], y2 - b_pt[1])

    d_str = (
        f"M {x1:.2f} {y1:.2f} A {out_rx:.2f} {out_ry:.2f} "
        f"{float(x_axis_rotation_deg):.2f} {draw_large} {int(sweep_flag)} {draw_end[0]:.2f} {draw_end[1]:.2f}"
    )
    dash_attr = ' stroke-dasharray="8 5"' if dashed else ""
    els = [
        f'<path d="{d_str}" fill="none" stroke="{stroke}" stroke-width="{stroke_width:.1f}" '
        f'stroke-linecap="butt"{dash_attr}/>'
    ]
    if arrow_end:
        poly, _ = render_tangent_arrowhead_svg((x2, y2), arrow_tan, color=stroke, arrow_size=arrow_size, anchor="tip")
        els.append(poly)
    return els, exact_tangent


# ============================================================================
# Deterministic SVG Surface Skin Transformer (guarantees 100% skin parity)
# ============================================================================

_SVG_NS = "http://www.w3.org/2000/svg"
_LIGHT_SURFACE_HEX_HINTS = frozenset({
    "#ffffff", "#fff", "#f8fafc", "#f6f8fa", "#f1f5f9", "#f4f6f9", "#f9fafb",
    "#fafcff", "#f2f5f8", "#fafbfd", "#f7f9fb", "#eff3f7", "#f5f7fa", "#f8f9fa",
    "#fcfcfd", "#fbfcfd", "#f3f6f9", "#edf2f7", "#eef2f6", "#e2e8f0",
})


def _is_light_neutral_fill(fill: str) -> bool:
    f = (fill or "").strip().lower()
    if not f or f == "none":
        return False
    if f in _LIGHT_SURFACE_HEX_HINTS:
        return True
    if f.startswith("#") and len(f) == 7:
        try:
            r, g, b = int(f[1:3], 16), int(f[3:5], 16), int(f[5:7], 16)
            # High luminance and low chroma -> light neutral card/cell background
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            chroma = max(r, g, b) - min(r, g, b)
            return lum >= 224 and chroma <= 28
        except ValueError:
            return False
    return False


def _fnum(raw: str | None, default: float = 0.0) -> float:
    if raw is None:
        return default
    try:
        return float(str(raw).replace("px", "").strip())
    except ValueError:
        return default


def apply_svg_surface_skin(
    markup: str,
    *,
    family: str,
    skin_name: str,
    accent_hex: str = "#0077C8",
    dark_hex: str = "#1E293B",
    border_hex: str = "#CBD5E1",
    soft_fill: str = "#F1F5F9",
) -> str:
    """Apply an orthogonal surface skin (`card` / `flow` / `table`) to native SVG diagrams.

    Guarantees:
    - Zero modification to `<text>` content, font-size, coordinates, data values, or order.
    - No-op if the generator already declared `data-htr-skin-applied="1"`.
    - Inserts accent rails/bars/rules immediately after target surface shapes (below text z-order).
    - Keeps 100% WCAG contrast (never paints dark fills behind dark text).
    """
    fam = (family or "").strip().lower()
    sname = (skin_name or "").strip().lower()
    if not markup or not fam or not sname:
        return markup
    if fam == "card" and sname not in CARD_STYLE_VARIANTS:
        return markup
    if fam == "flow" and sname not in FLOW_STYLE_VARIANTS:
        return markup
    if fam == "table" and sname not in TABLE_STYLE_VARIANTS:
        return markup
    if fam == "table" and sname == "default":
        return markup

    import xml.etree.ElementTree as ET

    ET.register_namespace("", _SVG_NS)
    try:
        root = ET.fromstring(markup)
    except ET.ParseError:
        return markup
    if root.get("data-htr-skin-applied") == "1":
        return markup

    vb = (root.get("viewBox") or "").split()
    vb_w = _fnum(vb[2], 1000.0) if len(vb) == 4 else _fnum(root.get("width"), 1000.0)
    vb_h = _fnum(vb[3], 500.0) if len(vb) == 4 else _fnum(root.get("height"), 500.0)

    def _tag(local: str) -> str:
        return f"{{{_SVG_NS}}}{local}" if root.tag.startswith("{") else local

    def _local(tag: str) -> str:
        return tag.split("}", 1)[1] if "}" in tag else tag

    # Build parent map to support exact in-place overlay insertion below subsequent <text> nodes
    parent_map: dict[Any, Any] = {}
    for par in root.iter():
        for ch in list(par):
            parent_map[ch] = par

    def _insert_after(el: Any, new_els: list[Any]) -> None:
        par = parent_map.get(el)
        if par is None or not new_els:
            return
        idx = list(par).index(el)
        for offset, ne in enumerate(new_els, 1):
            par.insert(idx + offset, ne)
            parent_map[ne] = par

    # Identify structural surface rects (cards / flow nodes / matrix cells)
    rects = [el for el in root.iter() if _local(el.tag) == "rect"]
    cand_rects = []
    for r in rects:
        rw = _fnum(r.get("width"))
        rh = _fnum(r.get("height"))
        rx = _fnum(r.get("x"))
        ry = _fnum(r.get("y"))
        fill = r.get("fill") or ""
        # Skip full-canvas backdrop, tiny accent strips/dots, and solid dark badges
        if rw >= vb_w * 0.98 and rh >= vb_h * 0.96:
            continue
        if rw < 28.0 or rh < 20.0:
            continue
        if _is_light_neutral_fill(fill):
            cand_rects.append((r, rx, ry, rw, rh))

    # Fallback for flow diagrams built mostly from polygons / colored chevron paths (e.g. chevron_flow, cycle_loop)
    cand_polys = []
    if fam == "flow" and not cand_rects:
        for el in root.iter():
            loc = _local(el.tag)
            if loc in {"polygon", "path"}:
                fill = (el.get("fill") or "").strip().lower()
                if fill and fill != "none" and not el.get("data-htr-arrow"):
                    cand_polys.append(el)

    dark_ink = "#111827"
    styled_count = 0

    if fam == "card":
        for r, rx, ry, rw, rh in cand_rects:
            if rw < 52.0 or rh < 28.0:
                continue
            overlays: list[Any] = []
            if sname == "solid_outline_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", dark_ink)
                r.set("stroke-width", "1.6")
            elif sname == "bottom_rule_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", "none")
                r.set("stroke-width", "0")
                overlays.append(ET.Element(_tag("line"), {
                    "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                    "stroke": dark_ink, "stroke-width": "2.2",
                }))
            elif sname == "top_accent_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", border_hex)
                r.set("stroke-width", "1.0")
                overlays.append(ET.Element(_tag("rect"), {
                    "x": f"{rx:.1f}", "y": f"{ry:.1f}", "width": f"{rw:.1f}", "height": "4.5",
                    "rx": "2", "fill": accent_hex,
                }))
            elif sname == "left_accent_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", border_hex)
                r.set("stroke-width", "1.0")
                overlays.append(ET.Element(_tag("rect"), {
                    "x": f"{rx:.1f}", "y": f"{ry:.1f}", "width": "4.5", "height": f"{rh:.1f}",
                    "rx": "2", "fill": accent_hex,
                }))
            elif sname == "soft_tinted_flat":
                r.set("fill", soft_fill)
                r.set("stroke", "none")
                r.set("stroke-width", "0")
            elif sname == "dark_header_body":
                r.set("fill", "#FFFFFF")
                r.set("stroke", dark_hex)
                r.set("stroke-width", "1.4")
                overlays.append(ET.Element(_tag("rect"), {
                    "x": f"{rx:.1f}", "y": f"{ry:.1f}", "width": f"{rw:.1f}", "height": "6.5",
                    "rx": "2", "fill": dark_hex,
                }))
            else:  # minimal_outline
                r.set("fill", "#FFFFFF")
                r.set("stroke", border_hex)
                r.set("stroke-width", "0.9")
            _insert_after(r, overlays)
            styled_count += 1

    elif fam == "flow":
        for r, rx, ry, rw, rh in cand_rects:
            if rw < 48.0 or rh < 24.0:
                continue
            overlays = []
            if sname == "boxed_outline_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", dark_ink)
                r.set("stroke-width", "1.6")
            elif sname == "bottom_rule_white":
                r.set("fill", "#FFFFFF")
                r.set("stroke", "none")
                r.set("stroke-width", "0")
                overlays.append(ET.Element(_tag("line"), {
                    "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                    "stroke": dark_ink, "stroke-width": "2.2",
                }))
            elif sname == "dark_header_step":
                r.set("fill", "#FFFFFF")
                r.set("stroke", dark_hex)
                r.set("stroke-width", "1.3")
                overlays.append(ET.Element(_tag("rect"), {
                    "x": f"{rx:.1f}", "y": f"{ry:.1f}", "width": f"{rw:.1f}", "height": "6.5",
                    "rx": "2", "fill": dark_hex,
                }))
            elif sname == "minimal_numbered":
                r.set("fill", "#FFFFFF")
                r.set("stroke", "none")
                r.set("stroke-width", "0")
                overlays.append(ET.Element(_tag("line"), {
                    "x1": f"{rx:.1f}", "y1": f"{ry:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry:.1f}",
                    "stroke": accent_hex, "stroke-width": "2.0",
                }))
            else:  # soft_flat
                r.set("fill", soft_fill)
                r.set("stroke", "none")
                r.set("stroke-width", "0")
            _insert_after(r, overlays)
            styled_count += 1

        for poly in cand_polys:
            if sname == "boxed_outline_white":
                poly.set("stroke", dark_ink)
                poly.set("stroke-width", "1.8")
            elif sname == "bottom_rule_white":
                poly.set("stroke", accent_hex)
                poly.set("stroke-width", "1.4")
                poly.set("fill-opacity", "0.85")
            elif sname == "dark_header_step":
                poly.set("stroke", dark_hex)
                poly.set("stroke-width", "2.2")
            elif sname == "minimal_numbered":
                poly.set("stroke", border_hex)
                poly.set("stroke-width", "1.0")
                poly.set("fill-opacity", "0.78")
            else:  # soft_flat
                poly.set("stroke", "none")
                poly.set("stroke-width", "0")
                poly.set("fill-opacity", "0.92")
            styled_count += 1

    elif fam == "table":
        # Group matrix/table cells by rounded y-row & x-column for clean row/column skinning
        if cand_rects:
            ys_sorted = sorted({round(ry / 6.0) * 6.0 for _, _, ry, _, _ in cand_rects})
            xs_sorted = sorted({round(rx / 6.0) * 6.0 for _, rx, _, _, _ in cand_rects})
            y_idx = {yv: i for i, yv in enumerate(ys_sorted)}
            x_idx = {xv: i for i, xv in enumerate(xs_sorted)}
            last_row_i = max(0, len(ys_sorted) - 1)
            hi_col_i = min(1, len(xs_sorted) - 1)
            for r, rx, ry, rw, rh in cand_rects:
                ri = y_idx[round(ry / 6.0) * 6.0]
                ci = x_idx[round(rx / 6.0) * 6.0]
                overlays = []
                if sname == "full_grid_white":
                    r.set("fill", "#FFFFFF")
                    r.set("stroke", dark_ink)
                    r.set("stroke-width", "1.2")
                elif sname == "bottom_rule_white":
                    r.set("fill", "#FFFFFF")
                    r.set("stroke", "none")
                    r.set("stroke-width", "0")
                    overlays.append(ET.Element(_tag("line"), {
                        "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                        "stroke": dark_ink, "stroke-width": "1.6" if ri == 0 else "1.0",
                    }))
                elif sname == "booktabs_academic":
                    r.set("fill", "#FFFFFF")
                    r.set("stroke", "none")
                    r.set("stroke-width", "0")
                    if ri == 0:
                        overlays.append(ET.Element(_tag("line"), {
                            "x1": f"{rx:.1f}", "y1": f"{ry:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry:.1f}",
                            "stroke": dark_ink, "stroke-width": "2.0",
                        }))
                        overlays.append(ET.Element(_tag("line"), {
                            "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                            "stroke": dark_ink, "stroke-width": "1.1",
                        }))
                    elif ri == last_row_i:
                        overlays.append(ET.Element(_tag("line"), {
                            "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                            "stroke": dark_ink, "stroke-width": "2.0",
                        }))
                    else:
                        overlays.append(ET.Element(_tag("line"), {
                            "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                            "stroke": "#E5E7EB", "stroke-width": "0.6",
                        }))
                elif sname == "header_solid_grid":
                    r.set("fill", "#E2E8F0" if ri == 0 else "#FFFFFF")
                    r.set("stroke", "#334155")
                    r.set("stroke-width", "1.0")
                    if ri == 0:
                        overlays.append(ET.Element(_tag("rect"), {
                            "x": f"{rx:.1f}", "y": f"{ry:.1f}", "width": f"{rw:.1f}", "height": "4.0",
                            "fill": dark_hex,
                        }))
                elif sname == "header_tinted_zebra":
                    r.set("fill", "#EEF2F6" if ri == 0 else ("#F8FAFC" if ri % 2 == 1 else "#FFFFFF"))
                    r.set("stroke", "none")
                    r.set("stroke-width", "0")
                    overlays.append(ET.Element(_tag("line"), {
                        "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                        "stroke": "#CBD5E1", "stroke-width": "0.8",
                    }))
                elif sname == "borderless_clean":
                    r.set("fill", "#FFFFFF")
                    r.set("stroke", "none")
                    r.set("stroke-width", "0")
                    if ri == 0:
                        overlays.append(ET.Element(_tag("line"), {
                            "x1": f"{rx:.1f}", "y1": f"{ry + rh:.1f}", "x2": f"{rx + rw:.1f}", "y2": f"{ry + rh:.1f}",
                            "stroke": dark_ink, "stroke-width": "1.1",
                        }))
                else:  # highlight_col
                    is_hi = ci == hi_col_i
                    r.set("fill", (soft_fill or "#F2F2F2") if is_hi else "#FFFFFF")
                    r.set("stroke", accent_hex if is_hi else border_hex)
                    r.set("stroke-width", "1.5" if is_hi else "0.75")
                _insert_after(r, overlays)
                styled_count += 1

    root.set("data-htr-skin-family", fam)
    root.set("data-htr-skin", sname)
    root.set("data-htr-skin-applied", "1")
    root.set("data-htr-skin-targets", str(styled_count))
    return ET.tostring(root, encoding="unicode")
