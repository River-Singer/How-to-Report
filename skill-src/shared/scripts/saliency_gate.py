#!/usr/bin/env python3
"""Visual Saliency & Scanpath Geometry Gate (`saliency_gate.py` · Wave 2).

Pure Python 3.10+ stdlib deterministic spatial-attention analyzer for compiled HTR slides.
Shared across `how-to-report` (`doctor`) and `report-audit` (`inspect-brief`).

Grounds slide visual quality in first-principles cognitive-attention physics:
  1. Bottom-Up Visual Saliency Weight S_b = sqrt(area_ratio) * (1 + contrast_pop) *
     typographic_mass * modality_pull (area, WCAG luminance contrast + accent-color pop,
     headline/bold typographic weight, and chart/k-Curve graphical pull).
  2. Top-Down Reading Gravity vs. Controlled Visual Intervention (`gaze_pattern`):
     predicts reader scanpath under natural Z/T/F reading gravity (zh holistic vs en left-rail)
     or controlled intervention (`radial_focus`, `convergent_arc`, `kappa_flow`, `spatial_metaphor`).
  3. Five deterministic geometry gates:
     - Focal Dominance Ratio (catches flat wall-of-boxes with no clear primary visual anchor)
     - Anti-Fragmentation Micro-Card Soup Detector (catches HTML/SaaS tiny-box clutter)
     - Bottom Dead-Void Balance Detector (catches squished top-half + empty bottom desert)
     - Intervention Pull Verification (verifies declared gaze intervention actually carries pull)
     - Scanpath <-> `deductive_hops` Monotonicity Check (catches inverted claim/proof geometry)
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
from typing import Any

SALIENCY_GATE_VERSION = "1.0"

SLIDE_W = 1280.0
SLIDE_H = 720.0
BODY_Y_TOP = 118.0
BODY_Y_BOT = 655.0
BODY_AREA = SLIDE_W * (BODY_Y_BOT - BODY_Y_TOP)

_HEX_RE = re.compile(r"#?([0-9a-fA-F]{6})\b")
_CURVE_CMD_RE = re.compile(r"[CcQqSsTtAa]")
_NON_CONTENT_ROLES = frozenset({"cover", "divider", "closing", "ending", "toc", "chapter"})


def _parse_hex_rgb(val: Any) -> tuple[int, int, int] | None:
    if not isinstance(val, str):
        return None
    m = _HEX_RE.search(val.strip())
    if not m:
        return None
    hx = m.group(1)
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def _rel_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _color_pop(rgb: tuple[int, int, int], bg_lum: float = 0.96) -> float:
    """Estimate bottom-up chromatic & luminance contrast pop in [0.0, 0.75]."""
    r, g, b = rgb
    lum = _rel_luminance(rgb)
    lum_diff = abs(bg_lum - lum)
    mx, mn = max(r, g, b), min(r, g, b)
    sat = (mx - mn) / max(1, mx)
    # High-saturation semantic accent (cobalt blue, crimson red, emerald) pops strongly
    chroma_bonus = 0.42 * sat if sat >= 0.45 else 0.14 * sat
    lum_bonus = 0.30 * lum_diff
    return min(0.75, round(chroma_bonus + lum_bonus, 4))


def _is_header_or_footer_id(root_id: str, y0: float, y1: float) -> str | None:
    low = root_id.lower()
    if low.endswith("-hdr") or low in {"slide_header", "header"} or "header" in low and y1 <= 155:
        return "header"
    if low.endswith("-foot") or low in {"source_footer", "footer"} or "footer" in low and y0 >= 640:
        return "footer"
    if y1 <= 122:
        return "header"
    if y0 >= 660:
        return "footer"
    return None


def _extract_element_font_info(el: dict[str, Any]) -> tuple[float, bool]:
    max_fs = 0.0
    is_bold = bool(el.get("bold") or el.get("font_weight") in {"bold", "700", 700})
    for key in ("font_size", "size", "fontSize"):
        v = el.get(key)
        if isinstance(v, (int, float)) and v > max_fs:
            max_fs = float(v)
    runs = el.get("runs")
    if isinstance(runs, list):
        for r in runs:
            if not isinstance(r, dict):
                continue
            for key in ("font_size", "size", "fontSize"):
                v = r.get(key)
                if isinstance(v, (int, float)) and v > max_fs:
                    max_fs = float(v)
            if r.get("bold") or r.get("font_weight") in {"bold", "700", 700}:
                is_bold = True
    return max_fs, is_bold


def _extract_element_colors(el: dict[str, Any]) -> list[tuple[int, int, int]]:
    colors: list[tuple[int, int, int]] = []
    for k in ("fill", "stroke", "color", "background", "accent", "border_color"):
        v = el.get(k)
        if isinstance(v, str):
            rgb = _parse_hex_rgb(v)
            if rgb is not None:
                colors.append(rgb)
        elif isinstance(v, dict):
            for sk in ("color", "hex", "start", "end"):
                rgb = _parse_hex_rgb(v.get(sk))
                if rgb is not None:
                    colors.append(rgb)
    runs = el.get("runs")
    if isinstance(runs, list):
        for r in runs:
            if isinstance(r, dict):
                rgb = _parse_hex_rgb(r.get("color"))
                if rgb is not None:
                    colors.append(rgb)
    return colors


def analyze_scene_saliency(
    scene: dict[str, Any],
    *,
    page_meta: dict[str, Any] | None = None,
    language: str = "zh",
) -> dict[str, Any]:
    """Compute deterministic visual saliency weights, predicted scanpath, and geometry gates for 1 slide."""
    scene_body = scene.get("scene") if isinstance(scene.get("scene"), dict) else scene
    elements = scene_body.get("elements") if isinstance(scene_body.get("elements"), list) else []
    meta = page_meta if isinstance(page_meta, dict) else {}
    page_role = str(meta.get("page_role") or meta.get("intent") or "").strip().lower()
    if page_role in _NON_CONTENT_ROLES:
        return {
            "schema_version": SALIENCY_GATE_VERSION,
            "skipped": True,
            "reason": f"non_content_role:{page_role}",
            "body_block_count": 0,
            "predicted_scanpath": [],
            "advisories": [],
        }

    # Estimate page background luminance
    bg_lum = 0.96
    bg_rgb = _parse_hex_rgb(scene_body.get("background"))
    if bg_rgb is not None:
        bg_lum = _rel_luminance(bg_rgb)

    grouped: dict[str, dict[str, Any]] = {}
    micro_cards: list[str] = []

    for el in elements:
        if not isinstance(el, dict):
            continue
        eid = str(el.get("id") or "")
        fr = el.get("frame")
        if not isinstance(fr, list) or len(fr) != 4:
            continue
        x0, y0, w, h = float(fr[0]), float(fr[1]), float(fr[2]), float(fr[3])
        if w <= 1 or h <= 1:
            continue
        root_id = eid.split("--", 1)[0] or eid
        if root_id in {"engine-background", "bg", "page"} or root_id.endswith("-page"):
            continue
        if w >= 1220 and h >= 680:
            continue

        zone_kind = _is_header_or_footer_id(root_id, y0, y0 + h)
        if zone_kind is not None:
            continue

        etype = str(el.get("type") or "").strip().lower()
        area = w * h

        # Track isolated micro-card shells inside body (HTML/SaaS pill/card soup detector)
        if etype in {"rect", "round_rect", "shape", "card", "box"} and 72 <= w <= 260 and 30 <= h <= 96 and area < 18500:
            has_shell = bool(el.get("fill") or el.get("stroke"))
            if has_shell and "--bar" not in eid and "--tick" not in eid and "--legend" not in eid and "--cell" not in eid:
                micro_cards.append(eid)

        g = grouped.get(root_id)
        if g is None:
            g = {
                "block_id": root_id,
                "x0": x0,
                "y0": y0,
                "x1": x0 + w,
                "y1": y0 + h,
                "max_font_px": 0.0,
                "has_bold": False,
                "max_contrast_pop": 0.0,
                "types": set(),
                "has_graphic_pull": False,
                "has_table": False,
                "element_count": 0,
            }
            grouped[root_id] = g
        else:
            g["x0"] = min(g["x0"], x0)
            g["y0"] = min(g["y0"], y0)
            g["x1"] = max(g["x1"], x0 + w)
            g["y1"] = max(g["y1"], y0 + h)

        g["element_count"] += 1
        g["types"].add(etype)
        fs, bold = _extract_element_font_info(el)
        if fs > g["max_font_px"]:
            g["max_font_px"] = fs
        if bold:
            g["has_bold"] = True

        for rgb in _extract_element_colors(el):
            pop = _color_pop(rgb, bg_lum=bg_lum)
            if pop > g["max_contrast_pop"]:
                g["max_contrast_pop"] = pop

        if etype in {"chart", "image", "svg"} or el.get("asset"):
            g["has_graphic_pull"] = True
        if etype == "path" and isinstance(el.get("d"), str) and _CURVE_CMD_RE.search(el["d"]):
            g["has_graphic_pull"] = True
        if etype == "table" or "table" in root_id.lower():
            g["has_table"] = True

    if not grouped:
        return {
            "schema_version": SALIENCY_GATE_VERSION,
            "skipped": True,
            "reason": "no_body_blocks",
            "body_block_count": 0,
            "predicted_scanpath": [],
            "advisories": [],
        }

    # Compute raw visual saliency per body block
    raw_items: list[dict[str, Any]] = []
    for g in grouped.values():
        bw = max(1.0, g["x1"] - g["x0"])
        bh = max(1.0, g["y1"] - g["y0"])
        area_ratio = min(1.0, (bw * bh) / BODY_AREA)
        fs = g["max_font_px"] if g["max_font_px"] > 0 else 14.0
        typo_mass = min(2.4, (fs / 14.0) * (1.22 if g["has_bold"] else 1.0))
        mod_pull = 1.35 if g["has_graphic_pull"] else (1.15 if g["has_table"] else 1.0)
        contrast_pop = g["max_contrast_pop"]
        raw_s = math.sqrt(max(area_ratio, 0.005)) * (1.0 + contrast_pop) * (0.55 + 0.45 * typo_mass) * mod_pull
        cx = (g["x0"] + g["x1"]) / 2.0
        cy = (g["y0"] + g["y1"]) / 2.0
        raw_items.append({
            "block_id": g["block_id"],
            "box": [round(g["x0"]), round(g["y0"]), round(bw), round(bh)],
            "center": [round(cx), round(cy)],
            "area_ratio": round(area_ratio, 4),
            "contrast_pop": round(contrast_pop, 4),
            "max_font_px": round(fs, 1),
            "graphic_pull": g["has_graphic_pull"],
            "raw_saliency": raw_s,
        })

    total_s = sum(it["raw_saliency"] for it in raw_items) or 1.0
    for it in raw_items:
        it["saliency_share"] = round(it["raw_saliency"] / total_s, 4)

    # Reading gravity vs controlled gaze intervention scanpath order
    gp = meta.get("gaze_pattern") if isinstance(meta.get("gaze_pattern"), dict) else {}
    gaze_mode = str(gp.get("mode") or "natural_gravity").strip().lower()
    entry_anchor = str(gp.get("entry_anchor") or ("center" if gaze_mode == "radial_focus" else "top_left")).strip().lower()
    is_en = str(language or "").strip().lower().startswith("en")

    def _scan_key(it: dict[str, Any]) -> tuple:
        x0, y0, _w, _h = it["box"]
        cx, cy = it["center"]
        if gaze_mode == "radial_focus" or entry_anchor == "center":
            dist = math.hypot(cx - 640.0, cy - 385.0)
            # Center block enters first, then clockwise from top-left
            angle = math.atan2(cy - 385.0, cx - 640.0)
            return (0 if dist < 170 else 1, round(angle, 2), dist)
        if gaze_mode == "convergent_arc" or entry_anchor == "left_edge":
            return (int(x0 // 120), int(y0 // 90), x0)
        if is_en:
            # English F-scan favors top band, then left-rail anchor before right rail
            row = int(max(0, y0 - BODY_Y_TOP) // 130)
            return (row, int(x0 // 160), -it["saliency_share"])
        # Chinese holistic reading gravity: top-left -> top-right -> bottom-left -> bottom-right
        row = int(max(0, y0 - BODY_Y_TOP) // 120)
        col = int(x0 // 180)
        return (row, col, -it["saliency_share"])

    ordered = sorted(raw_items, key=_scan_key)
    for rank, it in enumerate(ordered, start=1):
        it["scan_order"] = rank

    # Compute saliency rank (1 = highest visual weight)
    by_sal = sorted(raw_items, key=lambda x: (-x["saliency_share"], x["scan_order"]))
    for s_rank, it in enumerate(by_sal, start=1):
        it["saliency_rank"] = s_rank

    focal_block = by_sal[0]
    focal_dominance = focal_block["saliency_share"]
    top1_to_top2 = round(by_sal[0]["saliency_share"] / max(0.0001, by_sal[1]["saliency_share"]), 2) if len(by_sal) >= 2 else 9.99

    max_y1 = max(it["box"][1] + it["box"][3] for it in raw_items)
    bottom_void_ratio = round(max(0.0, (BODY_Y_BOT - max_y1) / (BODY_Y_BOT - BODY_Y_TOP)), 4)
    max_contrast_pop = max(it["contrast_pop"] for it in raw_items)
    any_graphic_pull = any(it["graphic_pull"] for it in raw_items)

    advisories: list[dict[str, Any]] = []

    # Gate 1: Flat Visual Hierarchy (wall of equal-weight blocks)
    if len(raw_items) >= 3 and focal_dominance < 0.34 and top1_to_top2 < 1.15:
        advisories.append({
            "code": "SAL_FLAT_VISUAL_HIERARCHY",
            "severity": "P1_WARN",
            "actual": {"focal_dominance": focal_dominance, "top1_to_top2": top1_to_top2, "blocks": len(raw_items)},
            "expected": "focal_dominance >= 0.34 or top1_to_top2 >= 1.15",
            "message": f"画面 {len(raw_items)} 个正文块视觉权重过于平均（主焦点占比 {focal_dominance:.0%}，前二比仅 {top1_to_top2}x），缺少明确视觉落点；建议放大主视觉至 60–70% 面积并用焦点色锚定主区。",
        })

    # Gate 2: Anti-Fragmentation Micro-Card Soup
    micro_card_count = len(micro_cards)
    if micro_card_count >= 10:
        advisories.append({
            "code": "SAL_MICRO_CARD_SOUP",
            "severity": "P1_WARN",
            "actual": micro_card_count,
            "expected": "< 10 isolated micro-card shells in body",
            "message": f"正文区检测到 {micro_card_count} 个孤立微卡片/胶囊边框（类 HTML/SaaS 碎块堆砌），会打散扫视路径；建议去框整合为结构化短句、原生表或单一主图表。",
        })

    # Gate 3: Bottom Dead-Void Imbalance
    if bottom_void_ratio > 0.38:
        advisories.append({
            "code": "SAL_BOTTOM_DEAD_VOID",
            "severity": "P1_WARN",
            "actual": {"bottom_void_ratio": bottom_void_ratio, "max_content_y1": round(max_y1)},
            "expected": "bottom_void_ratio <= 0.38",
            "message": f"正文底部留白高达 {bottom_void_ratio:.0%}（内容在 y={round(max_y1)}px 处即结束，下方形成大块死区）；建议拉高主图表/主拓扑或将底部时间轴/说明横向展开填平视觉重心。",
        })

    # Gate 4: Controlled Intervention Pull Verification
    if gaze_mode in {"radial_focus", "convergent_arc", "kappa_flow"} and str(gp.get("intervention_strength") or "strong") == "strong":
        if not any_graphic_pull and max_contrast_pop < 0.28:
            advisories.append({
                "code": "SAL_WEAK_INTERVENTION_PULL",
                "severity": "P2_INFO",
                "actual": {"mode": gaze_mode, "max_contrast_pop": max_contrast_pop, "graphic_pull": any_graphic_pull},
                "expected": "graphic_pull=True or contrast_pop >= 0.28",
                "message": f"页面声明了强视线干预 mode={gaze_mode!r}，但缺少曲线/图表引导或显著对比色差（max_pop={max_contrast_pop}），读者视线可能回退为普通 Z 字扫读。",
            })

    # Gate 5: Scanpath <-> deductive_hops Monotonicity Check
    scanpath_inversion: dict[str, Any] | None = None
    hops = meta.get("deductive_hops")
    if isinstance(hops, list) and len(hops) >= 2:
        scan_idx_by_id = {it["block_id"]: it["scan_order"] for it in ordered}
        matched_hops: list[tuple[int, str, int]] = []
        for h in hops:
            if not isinstance(h, dict):
                continue
            bid = str(h.get("block_id") or "").strip()
            hnum = h.get("hop")
            if bid in scan_idx_by_id and isinstance(hnum, int):
                matched_hops.append((hnum, bid, scan_idx_by_id[bid]))
        for (h1, b1, s1), (h2, b2, s2) in zip(matched_hops, matched_hops[1:]):
            if s2 < s1:
                scanpath_inversion = {
                    "earlier_hop": {"hop": h1, "block_id": b1, "scan_order": s1},
                    "later_hop": {"hop": h2, "block_id": b2, "scan_order": s2},
                }
                advisories.append({
                    "code": "SAL_SCANPATH_DEDUCTION_INVERSION",
                    "severity": "P1_WARN",
                    "actual": scanpath_inversion,
                    "expected": "spatial scan_order monotonically non-decreasing across deductive_hops",
                    "message": f"视线扫视路径与推导顺序逆转：Hop {h2}（{b2}，扫视序 #{s2}）在画面中先于 Hop {h1}（{b1}，扫视序 #{s1}）进入视野；请调整空间排布或用强焦点曲线导流。",
                })
                break

    return {
        "schema_version": SALIENCY_GATE_VERSION,
        "skipped": False,
        "gaze_mode": gaze_mode,
        "entry_anchor": entry_anchor,
        "body_block_count": len(raw_items),
        "focal_block_id": focal_block["block_id"],
        "focal_dominance_ratio": focal_dominance,
        "top1_to_top2_ratio": top1_to_top2,
        "micro_card_count": micro_card_count,
        "bottom_void_ratio": bottom_void_ratio,
        "scanpath_inversion": scanpath_inversion,
        "predicted_scanpath": [
            {
                "scan_order": it["scan_order"],
                "block_id": it["block_id"],
                "saliency_share": it["saliency_share"],
                "saliency_rank": it["saliency_rank"],
                "box": it["box"],
            }
            for it in ordered
        ],
        "advisories": advisories,
    }


def analyze_build_dir_saliency(
    build_dir: Path,
    *,
    author: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run visual saliency & scanpath geometry analysis across all compiled scenes in a build dir."""
    root = Path(build_dir).resolve()
    receipt_p = root / "engine-receipt.json"
    if not receipt_p.is_file():
        return {"schema_version": SALIENCY_GATE_VERSION, "pages": [], "advisory_count": 0}

    receipt = json.loads(receipt_p.read_text(encoding="utf-8-sig"))
    author_pages_by_id: dict[str, dict[str, Any]] = {}
    lang = "zh"
    if isinstance(author, dict):
        brief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
        lang = str(brief.get("language") or "zh")
        for ap in (author.get("pages") or []):
            if isinstance(ap, dict) and ap.get("id"):
                author_pages_by_id[str(ap["id"])] = ap

    pages_out: list[dict[str, Any]] = []
    total_adv = 0
    for idx, p_rec in enumerate(receipt.get("pages") or [], start=1):
        pid = str(p_rec.get("id") or f"slide-{idx}")
        scene_rel = p_rec.get("scene")
        scene_p = (root / scene_rel) if isinstance(scene_rel, str) else None
        if scene_p is None or not scene_p.is_file():
            cands = sorted((root / "layout").glob(f"{idx:02d}_*.scene.json")) if (root / "layout").is_dir() else []
            scene_p = cands[0] if cands else None
        if scene_p is None or not scene_p.is_file():
            continue
        sc = json.loads(scene_p.read_text(encoding="utf-8-sig"))
        res = analyze_scene_saliency(sc, page_meta=author_pages_by_id.get(pid), language=lang)
        res["page_id"] = pid
        total_adv += len(res.get("advisories") or [])
        pages_out.append(res)

    return {
        "schema_version": SALIENCY_GATE_VERSION,
        "pages": pages_out,
        "advisory_count": total_adv,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze compiled slide scenes for visual saliency & scanpath geometry.")
    ap.add_argument("--build-dir", required=True, help="Compiled build output directory (containing engine-receipt.json)")
    ap.add_argument("--author", default=None, help="Optional author.json to also verify gaze_pattern & deductive_hops")
    args = ap.parse_args(argv)
    author_doc = json.loads(Path(args.author).read_text(encoding="utf-8-sig")) if args.author else None
    out = analyze_build_dir_saliency(Path(args.build_dir), author=author_doc)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
