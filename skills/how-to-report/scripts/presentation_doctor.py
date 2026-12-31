#!/usr/bin/env python3
"""Unified deterministic self-diagnosis & performance profiling engine (`report_engine.py doctor`).

Designed for silicon-native self-repair: instead of asking an LLM to memorize 250 KB of static
Markdown rules, `doctor` runs deterministic checks across `author.json`, build/measure artifacts,
real `.pptx` OOXML, and optional source files, emitting structured machine-actionable diagnostics:
  {code, severity, category, page_id, block_id, actual, expected, root_cause, fix_hint, verify_cmd}
alongside per-stage performance telemetry (`--profile`).

Zero black-box ML models, zero network calls, Python 3.10+ stdlib only.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, TYPE_CHECKING
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if TYPE_CHECKING:
    from presentation_curve_readback import RouteRadiusCheck
    from presentation_route_text import RouteTextCheck

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_ASVG_NS = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"

_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]{2,}")
_OPEN_KINSOKU_END_RE = re.compile(r"[（“「《【(\[{]\s*$")
_STATUS_INTENT_RE = re.compile(
    r"(?:进度|状态|风险|卡点|跟踪|延期|按期|滞后|完成率|待办|阻塞|里程碑状态|status|progress|risk|delay|tracker|milestone)",
    re.IGNORECASE,
)
_COMPLETION_CLAIM_RE = re.compile(
    r"(?:已完成|已定稿|已上报|已交付|已落地|已闭环|全部完成|按期完成|已提交|completed|finalized|submitted|delivered)",
    re.IGNORECASE,
)
_EXECUTION_PROOF_RE = re.compile(
    r"(?:执行记录|验收|签收|回执|会议纪要|发文字号|审批单号|日志|台账|实测|已核实|record|receipt|minutes|verified|approved)",
    re.IGNORECASE,
)
_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6})$")

_NON_CONTENT_INTENTS = frozenset({"cover", "toc", "chapter", "section", "ending", "closing", "divider", "demo"})
_HIGHLIGHT_TONE_BLOCKS = frozenset({
    "status_track", "step_sequence", "chevron_flow", "fork_paths", "interval_timeline",
    "process_flow", "option_cards", "milestone_wave", "triage_flow", "kanban_board",
})
_HIGHLIGHT_BOOL_BLOCKS = frozenset({
    "kpi_strip", "evidence_table", "decision_matrix", "dimension_compare", "card_grid",
    "spot_card_grid", "business_capability_map", "house_pillars", "pyramid_tiers",
})


def _import_shared(name: str):
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from report_ppt import use_shared_scripts
    use_shared_scripts()
    return __import__(name)


def _norm_hex(val: str | None) -> str | None:
    if not isinstance(val, str):
        return None
    m = _HEX_RE.match(val.strip())
    return ("#" + m.group(1).upper()) if m else None


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast_ratio(hex1: str, hex2: str) -> float:
    l1 = _relative_luminance(hex1)
    l2 = _relative_luminance(hex2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _is_neutral_hex(hex_color: str) -> bool:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (max(r, g, b) - min(r, g, b)) <= 22


def _hex_hue_and_chroma(hex_color: str) -> tuple[float, int]:
    """Return (hue_degrees_0_360, rgb_chroma_0_255) for palette hue-family verification."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    hi, lo = max(r, g, b), min(r, g, b)
    chroma = hi - lo
    if chroma == 0:
        return 0.0, 0
    if hi == r:
        hue = 60.0 * (((g - b) / chroma) % 6.0)
    elif hi == g:
        hue = 60.0 * (((b - r) / chroma) + 2.0)
    else:
        hue = 60.0 * (((r - g) / chroma) + 4.0)
    return hue % 360.0, chroma


def _is_palette_compliant_hex(hex_color: str, allowed_hexes: set[str], allowed_hues: list[float]) -> bool:
    """Allow exact palette tokens, cool/warm slate neutrals (chroma<=28), and same-hue tints/shades (±12°)."""
    if hex_color in allowed_hexes:
        return True
    hue, chroma = _hex_hue_and_chroma(hex_color)
    if chroma <= 28:
        return True
    return any(min(abs(hue - ah), 360.0 - abs(hue - ah)) <= 12.0 for ah in allowed_hues)


def _load_allowed_palette_hexes(author: dict | None) -> tuple[set[str], str]:
    """Load allowed hex palette from palettes.json + optional active Theme Pack."""
    allowed: set[str] = {"#FFFFFF", "#000000"}
    palette_name = "classic"
    assets_dir = Path(__file__).resolve().parent.parent / "assets" / "design-system"
    pal_path = assets_dir / "palettes.json"
    if isinstance(author, dict):
        brief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
        cand_pal = brief.get("palette_id") or brief.get("palette")
        if isinstance(cand_pal, str) and cand_pal.strip():
            palette_name = cand_pal.strip()
    if pal_path.is_file():
        try:
            pdoc = json.loads(pal_path.read_text(encoding="utf-8-sig"))
            pals = pdoc.get("palettes") if isinstance(pdoc, dict) else None
            chosen: Any = {}
            if isinstance(pals, dict):
                chosen = pals.get(palette_name) or pals.get("classic") or next(iter(pals.values()), {})
            elif isinstance(pals, list):
                by_id = {str(item.get("id") or "").strip().lower(): item for item in pals if isinstance(item, dict)}
                chosen = by_id.get(palette_name.lower()) or by_id.get("classic") or (pals[0] if pals else {})
            def _walk(obj: Any) -> None:
                if isinstance(obj, str):
                    nh = _norm_hex(obj)
                    if nh:
                        allowed.add(nh)
                elif isinstance(obj, dict):
                    for v in obj.values():
                        _walk(v)
                elif isinstance(obj, list):
                    for v in obj:
                        _walk(v)
            _walk(chosen)
        except Exception:
            pass
    # Also include active Theme Pack colors if declared
    if isinstance(author, dict):
        brief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
        tp = brief.get("theme_pack")
        if tp:
            try:
                from presentation_theme_pack import load_theme_pack
                pack, _ = load_theme_pack(str(tp))
                if isinstance(pack, dict):
                    def _walk_tp(obj: Any) -> None:
                        if isinstance(obj, str):
                            nh = _norm_hex(obj)
                            if nh:
                                allowed.add(nh)
                        elif isinstance(obj, dict):
                            for v in obj.values():
                                _walk_tp(v)
                        elif isinstance(obj, list):
                            for v in obj:
                                _walk_tp(v)
                    _walk_tp(pack.get("theme_slots"))
                    _walk_tp(pack.get("palette_override"))
            except Exception:
                pass
    return allowed, palette_name


def _walk_blocks(page: dict) -> list[dict]:
    out: list[dict] = []
    def _rec(node: Any) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("block"), str):
                out.append(node)
            for k in ("blocks", "items", "children", "left", "right", "columns"):
                v = node.get(k)
                if isinstance(v, list):
                    for item in v:
                        _rec(item)
                elif isinstance(v, dict):
                    _rec(v)
        elif isinstance(node, list):
            for item in node:
                _rec(item)
    _rec(page.get("blocks") or [])
    return out


_VISIBLE_TEXT_SKIP_KEYS = frozenset({
    "id", "block", "type", "kind", "intent", "svg", "svg_path", "icon", "icon_key",
    "tone", "variant", "style", "source_ref", "notes",
    "color", "accent_color", "body_color", "fill", "stroke", "border", "border_color",
    "bg", "background", "card_fill", "kicker_color", "title_color", "takeaway_color",
    "subtitle_color", "rule_color", "highlight_color", "takeaway_highlight_color", "takeaway_rail_color",
    "path", "image_path", "src", "asset", "asset_id", "chart", "chart_asset", "design", "palette_id",
    "role", "align", "fit", "width", "height", "gap", "column_gap", "row_gap", "header_gap",
    "padding", "ratios", "aspect_ratio", "image_ratio", "image_height", "columns",
    "font_size", "title_size", "kicker_size", "takeaway_size", "subtitle_size",
    "line_height", "paragraph_gap", "card_style", "style_variant", "header_style",
    "accent_kind", "accent_thickness", "orientation", "direction", "tag_tone", "quoted_ui_speech",
})


def _extract_svg_visible_text(svg_raw: str) -> str:
    """Extract visible <text>/<tspan> inner text from inline custom_svg so Gate F/guardrails scan SVG labels too."""
    if not isinstance(svg_raw, str) or "<" not in svg_raw:
        return ""
    texts: list[str] = []
    try:
        root = ET.fromstring(svg_raw)
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1].lower()
            if tag in {"text", "tspan"}:
                chunk = "".join(el.itertext()).strip()
                if tag == "text" and chunk:
                    texts.append(chunk)
        if texts:
            return " ".join(texts)
    except ET.ParseError:
        pass
    # Regex fallback for partial SVG fragments
    for m in re.finditer(r"<(?:text|tspan)\b[^>]*>(.*?)</(?:text|tspan)>", svg_raw, re.IGNORECASE | re.DOTALL):
        cleaned = re.sub(r"<[^>]+>", " ", m.group(1)).strip()
        if cleaned:
            texts.append(cleaned)
    return " ".join(texts)


def _collect_page_visible_text(page: dict) -> str:
    parts: list[str] = []
    for k in ("title", "subtitle", "takeaway", "kicker"):
        v = page.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())
    def _rec(obj: Any) -> None:
        if isinstance(obj, str):
            s = obj.strip()
            if s:
                parts.append(s)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k == "svg" and isinstance(v, str):
                    svg_txt = _extract_svg_visible_text(v)
                    if svg_txt:
                        parts.append(svg_txt)
                    continue
                if k == "svg_path" and isinstance(v, str) and v.strip():
                    sp = Path(v.strip())
                    if sp.is_file():
                        try:
                            svg_txt = _extract_svg_visible_text(sp.read_text(encoding="utf-8", errors="replace"))
                            if svg_txt:
                                parts.append(svg_txt)
                        except OSError:
                            pass
                    continue
                if k in _VISIBLE_TEXT_SKIP_KEYS:
                    continue
                _rec(v)
        elif isinstance(obj, list):
            for item in obj:
                _rec(item)
    _rec(page.get("blocks") or [])
    return " ".join(parts)


_NUM_CELL_RE = re.compile(r"(?:[¥$€£]\s*)?(-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-?\d+(?:\.\d+)?)\s*([kKmM万亿])?")
_PCT_RATIO_RE = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%")
_HIGHER_HINT_RE = re.compile(r"(?:higher|above|more|premium|over|高|贵|超|多|上浮|\+)", re.IGNORECASE)
_LOWER_HINT_RE = re.compile(r"(?:lower|below|less|discount|saving|cheaper|低|便宜|省|少|下降|-)", re.IGNORECASE)
_BASE_ROW_HINT_RE = re.compile(r"(?:base|baseline|selected|recommended|lowest|reference|基准|中选|最低|推荐|(?<!\d)0(?:\.0+)?%)", re.IGNORECASE)
_ID_COL_HEADER_RE = re.compile(r"(?:^|\b)(?:id|no\.?|code|sap|sku|sn|idx|rank|编号|代码|序号|单号|工号)(?:\b|$)|^\s*#\s*$", re.IGNORECASE)


def _is_id_header(col_name: Any) -> bool:
    return bool(_ID_COL_HEADER_RE.search(str(col_name or "")))


def _parse_numeric_cell(text: Any) -> float | None:
    """Parse a clean scalar numeric value from a table cell (ignoring % ratio cells)."""
    s = str(text or "").strip()
    if not s or "%" in s:
        return None
    m = _NUM_CELL_RE.search(s)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    mult = {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "万": 1e4, "亿": 1e8}.get(m.group(2) or "", 1.0)
    out = val * mult
    return out if math.isfinite(out) else None


def _col_values(rows: list[list[Any]], ci: int) -> list[Any]:
    return [r[ci] for r in rows if ci < len(r)]


def _is_numeric_col(cells: list[Any]) -> bool:
    return sum(1 for c in cells if (_parse_numeric_cell(c) or 0.0) > 0.0) >= 2


def _is_ratio_col(cells: list[Any]) -> bool:
    has_pct = any(_PCT_RATIO_RE.search(str(c)) for c in cells)
    has_dir = any(_HIGHER_HINT_RE.search(str(c)) or _LOWER_HINT_RE.search(str(c)) for c in cells)
    return has_pct and has_dir


def _find_ratio_columns(
    ncols: int, rows: list[list[Any]], columns: list[Any] | None = None,
) -> tuple[int | None, int | None]:
    """Identify the primary positive numeric column (excluding ID/SAP headers) and directional % column."""
    val_col: int | None = None
    ratio_col: int | None = None
    for ci in range(ncols):
        cells = _col_values(rows, ci)
        is_id = bool(columns and ci < len(columns) and _is_id_header(columns[ci]))
        if val_col is None and not is_id and _is_numeric_col(cells):
            val_col = ci
        if ratio_col is None and _is_ratio_col(cells):
            ratio_col = ci
    return val_col, ratio_col


def _row_is_baseline(row: list[Any], ratio_col: int) -> bool:
    cell_r = str(row[ratio_col])
    if _BASE_ROW_HINT_RE.search(cell_r):
        return True
    if _PCT_RATIO_RE.search(cell_r):
        return False
    return bool(_BASE_ROW_HINT_RE.search(" ".join(str(c) for c in row)))


def _find_baseline_row(rows: list[list[Any]], val_col: int, ratio_col: int) -> int | None:
    """Locate the baseline/selected row index whose numeric value anchors percentage comparisons."""
    need = max(val_col, ratio_col) + 1
    for ri, row in enumerate(rows):
        if len(row) < need:
            continue
        val = _parse_numeric_cell(row[val_col])
        if val is not None and val > 0 and _row_is_baseline(row, ratio_col):
            return ri
    return None


def _classify_ratio_error(
    base_val: float, cur_val: float, stated: float, says_hi: bool, says_lo: bool,
) -> tuple[str | None, float]:
    true_pct = abs(cur_val - base_val) / base_val * 100.0
    rev_pct = abs(cur_val - base_val) / cur_val * 100.0
    if cur_val > base_val and says_lo and not says_hi:
        return "direction_inverted_higher_labeled_lower", true_pct
    if cur_val < base_val and says_hi and not says_lo:
        return "direction_inverted_lower_labeled_higher", true_pct
    if cur_val > base_val and says_hi and abs(stated - rev_pct) <= 2.5 and abs(stated - true_pct) >= 8.0:
        return "reverse_denominator_vs_baseline", true_pct
    return None, true_pct


def _eval_ratio_mismatch(ri: int, base_val: float, cur_val: float, cell_r: str) -> dict[str, Any] | None:
    """Check one comparison row for inverted direction or reverse-denominator percentage error."""
    pm = _PCT_RATIO_RE.search(cell_r)
    if pm is None or abs(cur_val - base_val) < 1e-9:
        return None
    reason, true_pct = _classify_ratio_error(
        base_val, cur_val, abs(float(pm.group(1))),
        bool(_HIGHER_HINT_RE.search(cell_r)), bool(_LOWER_HINT_RE.search(cell_r)),
    )
    if reason is None:
        return None
    return {
        "row": ri, "stated": cell_r, "base": base_val, "value": cur_val,
        "expected_pct": round(true_pct, 1), "reason": reason,
    }


def _check_table_ratio_direction(columns: list[Any], rows: list[list[Any]]) -> list[dict[str, Any]]:
    """Detect reverse-denominator and inverted-direction percentage errors in comparison tables."""
    if not columns or len(rows) < 2:
        return []
    val_col, ratio_col = _find_ratio_columns(len(columns), rows, columns)
    if val_col is None or ratio_col is None or val_col == ratio_col:
        return []
    base_idx = _find_baseline_row(rows, val_col, ratio_col)
    if base_idx is None:
        return []
    base_val = _parse_numeric_cell(rows[base_idx][val_col])
    assert base_val is not None
    need = max(val_col, ratio_col) + 1
    issues: list[dict[str, Any]] = []
    for ri, row in enumerate(rows):
        if ri == base_idx or len(row) < need:
            continue
        cur_val = _parse_numeric_cell(row[val_col])
        if cur_val is not None and cur_val > 0:
            hit = _eval_ratio_mismatch(ri, base_val, cur_val, str(row[ratio_col]))
            if hit is not None:
                issues.append(hit)
    return issues


def _discover_targets(
    work_dir: Path | None,
    author_path: Path | None,
    pptx_path: Path | None,
    build_dir: Path | None,
    source_paths: list[Path] | None,
) -> dict[str, Any]:
    resolved_author = Path(author_path) if author_path else None
    resolved_pptx = Path(pptx_path) if pptx_path else None
    resolved_build = Path(build_dir) if build_dir else None
    resolved_sources: list[Path] = [Path(p) for p in (source_paths or []) if Path(p).exists()]
    measure_json: Path | None = None
    build_json: Path | None = None
    checklist_json: Path | None = None

    if work_dir and Path(work_dir).is_dir():
        wd = Path(work_dir)
        if resolved_author is None:
            for cand in [wd / "author.json", *sorted(wd.glob("*author*.json")), *sorted(wd.rglob("author.json"))]:
                if cand.is_file():
                    resolved_author = cand
                    break
        if resolved_pptx is None:
            pptxs = sorted(wd.glob("*.pptx")) or sorted(wd.rglob("*.pptx"))
            if pptxs:
                resolved_pptx = pptxs[0]
        if resolved_build is None:
            for cand in [wd / "built", wd / "build", wd / "presentation-build"]:
                if cand.is_dir():
                    resolved_build = cand
                    break
        for cand in [wd / "presentation-measure.json", *sorted(wd.rglob("presentation-measure.json"))]:
            if cand.is_file():
                measure_json = cand
                break
        if not resolved_sources:
            for cand in [wd / "sources", wd / "02_原始输入材料", wd / "01_源材料"]:
                if cand.is_dir():
                    resolved_sources.append(cand)
                    break

    if resolved_build and resolved_build.is_dir():
        for cand in [resolved_build / "validation" / "audit-checklist.json", resolved_build / "audit-checklist.json"]:
            if cand.is_file():
                checklist_json = cand
                break
        for cand in [resolved_build / "presentation-build.json", resolved_build / "build-receipt.json"]:
            if cand.is_file():
                build_json = cand
                break

    return {
        "author": resolved_author if resolved_author and resolved_author.is_file() else None,
        "pptx": resolved_pptx if resolved_pptx and resolved_pptx.is_file() else None,
        "build_dir": resolved_build if resolved_build and resolved_build.is_dir() else None,
        "measure_json": measure_json,
        "build_json": build_json,
        "checklist_json": checklist_json,
        "sources": resolved_sources,
    }


def _audience_findings(facts: dict, *, for_audience: bool, verify_cmd: str) -> list[dict]:
    """Use a single finding per page and violation from the most reliable stage."""
    findings = []
    for row in facts["blockers"]:
        if row["category"] == "connection_requirements_unmet":
            findings.append({
                "code": "DOC_CONNECTION_REQUIREMENTS_UNMET", "category": "layout_geometry",
                "severity": "P0_BLOCKER" if for_audience else "P1_WARN",
                "page_id": row["page_id"], "block_id": None, "actual": {"stage": facts["stage"], **row},
                "expected": "Both native endpoints meet the declared node and site constraints.",
                "root_cause": row["summary"], "fix_hint": "Resolve the reported target, site or endpoint mismatch.",
                "verify_cmd": verify_cmd,
            })
            continue
        is_copy = row["category"] == "copy_over_200"
        target = row.get("target")
        key = target.get("native_id") if isinstance(target, dict) else target
        findings.append({
            "code": "DOC_COPY_OVER_LIMIT" if is_copy else "DOC_TEXT_FRAME_OCCLUDED",
            "severity": "P0_BLOCKER" if for_audience else "P1_WARN",
            "category": "typography_richtext" if is_copy else "layout_geometry",
            "page_id": row["page_id"], "block_id": key,
            "actual": {"stage": facts["stage"], **row},
            "expected": ("At most 200 visible characters unless a verified verbatim form"
                         if is_copy else "No complete opaque overlay on a text frame"),
            "root_cause": row["summary"],
            "fix_hint": ("Remove repetition, use a diagram or split the material."
                         if is_copy else "Put the plate below the text or recompute layout. Check the actual slide image."),
            "verify_cmd": verify_cmd,
        })
    for row in facts.get("advisories", []):
        if row["category"] == "copy_over_words":
            findings.append({
                "code": "DOC_COPY_OVER_LIMIT", "category": "typography_richtext", "severity": "P1_WARN",
                "page_id": row["page_id"], "block_id": None, "actual": {"stage": facts["stage"], **row},
                "expected": f"At most {row['limit']} words on an English slide.",
                "root_cause": "English slide exceeds the upper word budget.",
                "fix_hint": "Shorten the copy or split it by claim.", "verify_cmd": verify_cmd,
            })
    return findings


def _inspect_pptx_ooxml(
    pptx_path: Path,
    allowed_hexes: set[str],
    *,
    expected_body_pt: float = 14.0,
    expected_lang: str = "zh",
    author_text_concat: str = "",
    has_theme_pack: bool = False,
    author: dict | None = None,
    for_audience: bool = True,
    radius_check: RouteRadiusCheck | None = None,
    text_check: RouteTextCheck | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Inspect real PPTX OOXML slides for typography, contrast, gradients, colors, kinsoku & editability."""
    findings: list[dict[str, Any]] = []
    stats: dict[str, Any] = {
        "slide_count": 0,
        "total_chars": 0,
        "chars_lt_9pt": 0,
        "chars_le_10_5pt": 0,
        "chars_14pt": 0,
        "distinct_font_sizes_pt": [],
        "latin_fonts": {},
        "ea_fonts": {},
        "rogue_hexes": [],
        "svg_blip_count": 0,
        "native_slidenum_count": 0,
        "wrap_none_multiline_shapes": 0,
    }

    def add(**kw: Any) -> None:
        findings.append(kw)

    size_set: set[float] = set()
    allowed_hues = [_hex_hue_and_chroma(hx)[0] for hx in allowed_hexes if _hex_hue_and_chroma(hx)[1] > 28]
    rogue_hex_pages: dict[str, list[str]] = {}
    low_contrast_hits: list[dict[str, Any]] = []
    gradient_pages: list[str] = []
    monochrome_pages: list[str] = []
    bold_wall_pages: list[str] = []
    italic_pages: list[str] = []
    kinsoku_hits: list[dict[str, Any]] = []
    ellipsis_hits: list[dict[str, Any]] = []
    wrong_lang_runs = 0
    total_lang_runs = 0
    total_cjk_chars = 0
    total_latin_words = 0

    try:
        zf = ZipFile(pptx_path, "r")
    except Exception as exc:
        add(
            code="DOC_PPTX_CORRUPT",
            severity="P0_BLOCKER",
            category="ooxml_editability",
            page_id=None,
            block_id=None,
            actual=str(exc),
            expected="Valid OOXML .pptx archive",
            root_cause="PPTX file could not be opened as a valid ZIP archive.",
            fix_hint="Re-run `report_engine.py build` to regenerate the .pptx file.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )
        return findings, stats

    with zf:
        mod = _import_shared("pptx_facts")
        verify = f'report_engine.py doctor --pptx "{pptx_path}"'
        try:
            facts = mod.inspect_pptx_facts(pptx_path, author=author, allow_legacy=True)
        except mod.PPTX_ERRORS as exc:
            add(code="DOC_PPTX_FACTS_UNREADABLE", severity="P0_BLOCKER", category="ooxml_editability",
                page_id=None, block_id=None, actual=str(exc), expected="Unambiguous slide order and readable slide XML",
                root_cause="The current package could not be inspected in presentation order.",
                fix_hint="Inspect presentation.xml, slide relationships and the referenced parts, then rebuild.",
                verify_cmd=verify)
            return findings, stats
        if facts["mapping"] != "presentation_order":
            add(code="DOC_PPTX_FACTS_UNREADABLE", severity="P0_BLOCKER", category="ooxml_editability",
                page_id=None, block_id=None, actual=facts["mapping"], expected="Verified slide order",
                root_cause="Loose slide XML can be linted but has no trustworthy presentation order.",
                fix_hint="Supply the complete presentation and slide relationships.", verify_cmd=verify)
        stats["audience_observations"] = facts
        findings.extend(_audience_findings(facts, for_audience=for_audience, verify_cmd=verify))
        if mod.invalid_author_binding(facts["author_binding"]):
            add(code="DOC_PPTX_BINDING_MISMATCH", severity="P0_BLOCKER", category="ooxml_editability",
                page_id=None, block_id=None, actual=facts["author_binding"],
                expected="Matching author and PPTX evidence", root_cause="Source-to-slide association is stale.",
                fix_hint="Supply matching inputs and regenerate the final binding before claiming an exemption.",
                verify_cmd=verify)
        visible_elements = _import_shared("pptx_visibility").visible_elements
        shown = [p for p in facts["pages"] if not p["slide_hidden"]]
        stats["slide_count"] = len(facts["pages"])
        stats["shown_slide_count"] = len(shown)

        for idx, page in enumerate(shown, 1):
            sname, pid = page["slide_part"], page["page_id"]
            is_cover_or_end = (idx == 1) or (idx == len(shown) and len(shown) >= 4)
            try:
                slide_bytes = zf.read(sname)
                root = ET.fromstring(slide_bytes)
            except Exception as exc:
                add(
                    code="DOC_SLIDE_XML_PARSE_ERROR",
                    severity="P0_BLOCKER",
                    category="ooxml_editability",
                    page_id=pid,
                    block_id=None,
                    actual=str(exc),
                    expected="Well-formed slide XML",
                    root_cause=f"Slide {sname} XML failed to parse.",
                    fix_hint="Rebuild PPTX and inspect failing slide elements.",
                    verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
                )
                continue

            if radius_check is not None:
                radius_check.observe(page, slide_bytes, root)
            if text_check is not None:
                text_check.observe(page, slide_bytes, root)

            # Count svgBlip illustrations
            stats["svg_blip_count"] += sum(1 for _ in visible_elements(root, f"{{{_ASVG_NS}}}svgBlip"))

            # Count native slide number fields
            for fld in visible_elements(root, f"{{{_A_NS}}}fld"):
                if str(fld.get("type") or "").lower() == "slidenum":
                    stats["native_slidenum_count"] += 1

            # Check body gradients (skip cover/closing when Theme Pack active)
            gradient = next(visible_elements(root, f"{{{_A_NS}}}gradFill"), None)
            if gradient is not None and not (has_theme_pack and is_cover_or_end):
                gradient_pages.append(pid)

            slide_chars = 0
            slide_bold_chars = 0
            slide_has_accent_color = False
            slide_has_italic_cjk = False
            slide_micro_lt9 = 0

            for sp in visible_elements(root, f"{{{_P_NS}}}sp"):
                spPr = sp.find(f"{{{_P_NS}}}spPr")
                txBody = sp.find(f"{{{_P_NS}}}txBody")
                shape_fill_hex: str | None = None
                if spPr is not None:
                    sf = spPr.find(f"{{{_A_NS}}}solidFill")
                    if sf is not None:
                        clr = sf.find(f"{{{_A_NS}}}srgbClr")
                        if clr is not None:
                            shape_fill_hex = _norm_hex(clr.get("val"))
                            if shape_fill_hex:
                                if not _is_neutral_hex(shape_fill_hex):
                                    slide_has_accent_color = True
                                if not _is_palette_compliant_hex(shape_fill_hex, allowed_hexes, allowed_hues):
                                    rogue_hex_pages.setdefault(shape_fill_hex, []).append(pid)
                    ln = spPr.find(f"{{{_A_NS}}}ln")
                    if ln is not None:
                        lsf = ln.find(f"{{{_A_NS}}}solidFill")
                        if lsf is not None:
                            lclr = lsf.find(f"{{{_A_NS}}}srgbClr")
                            lh = _norm_hex(lclr.get("val")) if lclr is not None else None
                            if lh:
                                if not _is_neutral_hex(lh):
                                    slide_has_accent_color = True
                                if not _is_palette_compliant_hex(lh, allowed_hexes, allowed_hues):
                                    rogue_hex_pages.setdefault(lh, []).append(pid)

                if txBody is None:
                    continue

                # Check wrap="none" + noAutofit on multi-character text boxes
                bodyPr = txBody.find(f"{{{_A_NS}}}bodyPr")
                shape_all_text = "".join(t.text or "" for t in txBody.findall(f".//{{{_A_NS}}}t")).strip()
                if bodyPr is not None and bodyPr.get("wrap") == "none" and len(shape_all_text) >= 12:
                    if bodyPr.find(f"{{{_A_NS}}}noAutofit") is not None:
                        stats["wrap_none_multiline_shapes"] += 1

                # Inspect paragraphs & runs
                for p_el in txBody.findall(f"{{{_A_NS}}}p"):
                    # Kinsoku check before explicit <a:br/>
                    children = list(p_el)
                    for ci, ch in enumerate(children):
                        tag = ch.tag.rsplit("}", 1)[-1]
                        if tag == "br" and ci > 0:
                            prev = children[ci - 1]
                            prev_txt = "".join(t.text or "" for t in prev.findall(f".//{{{_A_NS}}}t"))
                            if _OPEN_KINSOKU_END_RE.search(prev_txt):
                                kinsoku_hits.append({"page_id": pid, "line_end": prev_txt[-20:]})

                    p_text = "".join(t.text or "" for t in p_el.findall(f".//{{{_A_NS}}}t")).strip()
                    if p_text.endswith("…") and len(p_text) >= 4:
                        stem = p_text[:-1].strip()
                        if author_text_concat and p_text not in author_text_concat and stem in author_text_concat:
                            ellipsis_hits.append({"page_id": pid, "text": p_text[-40:]})

                    for r_el in p_el.findall(f"{{{_A_NS}}}r"):
                        r_txt = "".join(t.text or "" for t in r_el.findall(f"{{{_A_NS}}}t"))
                        n_ch = len(re.sub(r"\s+", "", r_txt))
                        if n_ch == 0:
                            continue
                        total_cjk_chars += len(_CJK_RE.findall(r_txt))
                        total_latin_words += len(_LATIN_WORD_RE.findall(r_txt))
                        slide_chars += n_ch
                        stats["total_chars"] += n_ch

                        rPr = r_el.find(f"{{{_A_NS}}}rPr")
                        if rPr is None:
                            continue
                        lang_attr = str(rPr.get("lang") or "").strip().lower()
                        if lang_attr:
                            total_lang_runs += 1
                            if expected_lang == "en" and lang_attr.startswith("zh"):
                                wrong_lang_runs += 1
                            elif expected_lang == "de" and lang_attr.startswith("zh"):
                                wrong_lang_runs += 1
                        sz_raw = rPr.get("sz")
                        if sz_raw and sz_raw.isdigit():
                            pt = round(int(sz_raw) / 100.0, 2)
                            size_set.add(pt)
                            if pt < 9.0:
                                stats["chars_lt_9pt"] += n_ch
                                slide_micro_lt9 += n_ch
                            if not is_cover_or_end and pt <= 10.5:
                                stats["chars_le_10_5pt"] += n_ch
                            if not is_cover_or_end and abs(pt - expected_body_pt) <= 0.5:
                                stats["chars_14pt"] += n_ch
                        if rPr.get("b") == "1" and not is_cover_or_end:
                            slide_bold_chars += n_ch
                        if rPr.get("i") == "1" and _CJK_RE.search(r_txt):
                            slide_has_italic_cjk = True
                        lat = rPr.find(f"{{{_A_NS}}}latin")
                        if lat is not None and lat.get("typeface"):
                            tf = lat.get("typeface")
                            stats["latin_fonts"][tf] = stats["latin_fonts"].get(tf, 0) + 1
                        ea = rPr.find(f"{{{_A_NS}}}ea")
                        if ea is not None and ea.get("typeface"):
                            tf = ea.get("typeface")
                            stats["ea_fonts"][tf] = stats["ea_fonts"].get(tf, 0) + 1
                        rsf = rPr.find(f"{{{_A_NS}}}solidFill")
                        if rsf is not None:
                            rclr = rsf.find(f"{{{_A_NS}}}srgbClr")
                            rh = _norm_hex(rclr.get("val")) if rclr is not None else None
                            if rh:
                                if not _is_neutral_hex(rh):
                                    slide_has_accent_color = True
                                if not _is_palette_compliant_hex(rh, allowed_hexes, allowed_hues):
                                    rogue_hex_pages.setdefault(rh, []).append(pid)
                                if shape_fill_hex:
                                    cr = _contrast_ratio(shape_fill_hex, rh)
                                    if cr < 4.5:
                                        low_contrast_hits.append({
                                            "page_id": pid,
                                            "bg": shape_fill_hex,
                                            "fg": rh,
                                            "contrast": round(cr, 2),
                                            "excerpt": r_txt.strip()[:40],
                                        })

            if slide_micro_lt9 > 0:
                add(
                    code="DOC_MICRO_FONT_LT_9PT",
                    severity="P0_BLOCKER",
                    category="typography_richtext",
                    page_id=pid,
                    block_id=None,
                    actual=f"{slide_micro_lt9} chars < 9.0pt",
                    expected="0 chars < 9.0pt (Hard readability floor)",
                    root_cause="Rendered PPTX contains text runs smaller than the 9pt readability floor.",
                    fix_hint="Shorten labels or split dense content so every text run renders >= 9.0pt.",
                    verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
                )
            if not is_cover_or_end and slide_chars >= 60:
                if not slide_has_accent_color:
                    monochrome_pages.append(pid)
                if (slide_bold_chars / max(1, slide_chars)) > 0.72:
                    bold_wall_pages.append(pid)
            if slide_has_italic_cjk:
                italic_pages.append(pid)

    stats["distinct_font_sizes_pt"] = sorted(size_set)
    stats["rogue_hexes"] = sorted(rogue_hex_pages.keys())

    # Emit consolidated PPTX findings
    if low_contrast_hits:
        severe = [h for h in low_contrast_hits if h["contrast"] < 2.5]
        sample = severe[0] if severe else low_contrast_hits[0]
        add(
            code="DOC_LOW_CONTRAST_WCAG",
            severity="P0_BLOCKER" if severe else "P1_WARN",
            category="color_skin",
            page_id=sample["page_id"],
            block_id=None,
            actual=f"{len(low_contrast_hits)} low-contrast run(s); worst {sample['fg']} on {sample['bg']} ({sample['contrast']}:1, '{sample['excerpt']}')",
            expected="WCAG AA contrast >= 4.5:1 (never dark-on-dark or light-on-light)",
            root_cause="Shape fill and text color have insufficient luminance contrast (e.g. dark_header_body black-on-black).",
            fix_hint="Use light text (#FFFFFF) on dark surfaces or light fill surfaces with dark text; avoid dark_header_body until fixed.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if gradient_pages:
        add(
            code="DOC_BODY_GRADIENT_FORBIDDEN",
            severity="P0_BLOCKER",
            category="color_skin",
            page_id=gradient_pages[0],
            block_id=None,
            actual=f"gradFill found on {gradient_pages[:6]}",
            expected="Solid fills only on body slides (no decorative gradients)",
            root_cause="Body slide contains OOXML <a:gradFill> violating solid-fill design discipline.",
            fix_hint="Replace <linearGradient>/<radialGradient> in canvas_svg or block skins with solid palette fills.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if rogue_hex_pages:
        top_rogues = sorted(rogue_hex_pages.keys())[:10]
        add(
            code="DOC_ROGUE_NON_PALETTE_COLOR",
            severity="P1_WARN",
            category="color_skin",
            page_id=rogue_hex_pages[top_rogues[0]][0],
            block_id=None,
            actual=f"{len(rogue_hex_pages)} non-palette hex(es): {', '.join(top_rogues)}",
            expected="All fills/strokes/text colors bound to active palette tokens or Theme Pack",
            root_cause="Hardcoded hex colors in UI blocks, skins, or canvas_svg bypass palettes.json.",
            fix_hint="Replace literal hex codes with semantic palette roles (text, muted, primary, accent, danger, surface).",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if monochrome_pages:
        add(
            code="DOC_SLIDE_ALL_MONOCHROME",
            severity="P1_WARN",
            category="color_skin",
            page_id=monochrome_pages[0],
            block_id=None,
            actual=f"{len(monochrome_pages)} content slide(s) with 0% accent color: {monochrome_pages[:6]}",
            expected="10–15% semantic accent focus on key conclusion/risk/current-node",
            root_cause="Content slide has zero semantic accent color (often caused by using highlight:true on a block that expects tone:'focus').",
            fix_hint="Check the block's highlight_key via `report_engine.py discover <block_id>` and highlight the single focal node/decision.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    content_chars = max(1, stats["total_chars"])
    small_ratio = stats["chars_le_10_5pt"] / content_chars
    if stats["slide_count"] >= 2 and small_ratio > 0.32:
        add(
            code="DOC_SMALL_FONT_SHARE_HIGH",
            severity="P1_WARN",
            category="typography_richtext",
            page_id=None,
            block_id=None,
            actual=f"{stats['chars_le_10_5pt']}/{stats['total_chars']} chars ({small_ratio:.1%}) <= 10.5pt; 14pt body chars={stats['chars_14pt']}",
            expected="Body copy centered on 14pt; <=10.5pt annotations < 32% of total text",
            root_cause="Diagram blocks or tables default to 9.75pt–10.5pt instead of report-14pt body sizing.",
            fix_hint="Reduce per-slide item count or widen diagram slots so body copy renders at 12–14pt rather than 9.75pt.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if len(size_set) > 16:
        add(
            code="DOC_FONT_SIZE_FRAGMENTATION",
            severity="P1_WARN",
            category="typography_richtext",
            page_id=None,
            block_id=None,
            actual=f"{len(size_set)} distinct font sizes ({min(size_set)}pt..{max(size_set)}pt)",
            expected="<= 16 clean typographic scale steps (allowing smooth diagram scaling)",
            root_cause="Independent viewBox downscaling produces arbitrary fractional font sizes across slides.",
            fix_hint="Standardize diagram density and split ratios across slides to keep a coherent typographic scale.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if bold_wall_pages:
        add(
            code="DOC_BOLD_WALL",
            severity="P1_WARN",
            category="typography_richtext",
            page_id=bold_wall_pages[0],
            block_id=None,
            actual=f">72% bold chars on {bold_wall_pages[:5]}",
            expected="Bold reserved for headers, KPIs, and single focal takeaway (<70% body)",
            root_cause="Excessive bold formatting flattens visual hierarchy.",
            fix_hint="Keep body bullets and explanatory descriptions regular weight; bold only headings and key figures.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if italic_pages:
        add(
            code="DOC_ITALIC_CJK_TEXT",
            severity="P1_WARN",
            category="typography_richtext",
            page_id=italic_pages[0],
            block_id=None,
            actual=f"Italic CJK runs on {italic_pages[:5]}",
            expected="No italic styling on Chinese body text",
            root_cause="Chinese glyphs distort under synthetic italic slant.",
            fix_hint="Remove font-style='italic' from Chinese text runs or canvas_svg labels.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if ellipsis_hits:
        add(
            code="DOC_SILENT_ELLIPSIS_TRUNCATION",
            severity="P0_BLOCKER",
            category="typography_richtext",
            page_id=ellipsis_hits[0]["page_id"],
            block_id=None,
            actual=f"{len(ellipsis_hits)} silently truncated text run(s), e.g. '{ellipsis_hits[0]['text']}'",
            expected="Zero silent '...' / '…' text truncation of authored content",
            root_cause="A UI block clipped authored copy with _fit() ellipsis instead of wrapping or signaling overflow.",
            fix_hint="Shorten the offending item text or split items across two slides so zero words are clipped.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if kinsoku_hits:
        add(
            code="DOC_CJK_KINSOKU_BREAK",
            severity="P1_WARN",
            category="layout_geometry",
            page_id=kinsoku_hits[0]["page_id"],
            block_id=None,
            actual=f"{len(kinsoku_hits)} opening-punctuation line break(s), e.g. '...{kinsoku_hits[0]['line_end']}'",
            expected="Opening CJK punctuation （“「《【( must never sit stranded at line end",
            root_cause="Line wrapper broke right after an opening bracket/quote.",
            fix_hint="Update text wrapping / shorten phrase so opening punctuation stays bound to its following word.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if stats["wrap_none_multiline_shapes"] > 0:
        add(
            code="DOC_TEXTBOX_WRAP_NONE",
            severity="P1_WARN",
            category="ooxml_editability",
            page_id=None,
            block_id=None,
            actual=f"{stats['wrap_none_multiline_shapes']} multi-char text boxes exported with wrap='none' + noAutofit",
            expected="Editable PowerPoint text boxes with wrap='square' for native reflow",
            root_cause="SVG-to-PPTX converter disables word wrap on exported text shapes, preventing reflow when edited in PowerPoint.",
            fix_hint="Enable native word wrapping (`wrap='square'`) in OOXML text export.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if stats["shown_slide_count"] >= 3 and stats["native_slidenum_count"] == 0:
        add(
            code="DOC_MISSING_NATIVE_SLIDENUM",
            severity="P1_WARN",
            category="ooxml_editability",
            page_id=None,
            block_id=None,
            actual="0 native <a:fld type='slidenum'> fields",
            expected="Native PowerPoint slide number field on content slides",
            root_cause="Slide numbers are either absent or baked as static text that won't update on slide reorder.",
            fix_hint="Emit native <a:fld type='slidenum'> in slide chrome/footer.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    if total_lang_runs > 0 and wrong_lang_runs / total_lang_runs > 0.3:
        add(
            code="DOC_WRONG_OOXML_LANG",
            severity="P1_WARN",
            category="ooxml_editability",
            page_id=None,
            block_id=None,
            actual=f"{wrong_lang_runs}/{total_lang_runs} runs tagged zh-* on {expected_lang} deck",
            expected=f"OOXML rPr lang matching deck language ({expected_lang})",
            root_cause="PPT runtime hardcoded primary_language='zh-CN' regardless of deck language.",
            fix_hint="Set brief.language / deck primary_language so PowerPoint spellcheck and line-break rules match the deck language.",
            verify_cmd=f"report_engine.py doctor --pptx \"{pptx_path}\"",
        )

    return findings, stats


def run_doctor(
    *,
    work_dir: Path | None = None,
    author_path: Path | None = None,
    pptx_path: Path | None = None,
    build_dir: Path | None = None,
    source_paths: list[Path] | None = None,
    prev_author_path: Path | None = None,
    for_audience: bool = True,
    run_preflight: bool = True,
    include_profile: bool = False,
    route_min_radius: float | None = None,
    route_text_clearance: float | None = None,
) -> dict[str, Any]:
    """Run all 7 deterministic diagnostic categories and return structured self-repair JSON."""
    t0 = time.perf_counter()
    stages_ms: dict[str, float] = {}
    radius_check = None
    if route_min_radius is not None:
        from presentation_curve_readback import RouteRadiusCheck
        radius_check = RouteRadiusCheck(route_min_radius)
    text_check = None
    if route_text_clearance is not None:
        from presentation_route_text import RouteTextCheck
        text_check = RouteTextCheck(route_text_clearance)

    t_disc = time.perf_counter()
    targets = _discover_targets(work_dir, author_path, pptx_path, build_dir, source_paths)
    stages_ms["discover_targets_ms"] = round((time.perf_counter() - t_disc) * 1000.0, 2)

    findings: list[dict[str, Any]] = []
    def add(
        *,
        code: str,
        severity: str,
        category: str,
        page_id: str | None,
        block_id: str | None,
        actual: Any,
        expected: Any,
        root_cause: str,
        fix_hint: str,
        verify_cmd: str,
    ) -> None:
        findings.append({
            "code": code,
            "severity": severity,
            "category": category,
            "page_id": page_id,
            "block_id": block_id,
            "actual": actual,
            "expected": expected,
            "root_cause": root_cause,
            "fix_hint": fix_hint,
            "verify_cmd": verify_cmd,
        })

    author: dict | None = None
    if targets["author"]:
        try:
            author = json.loads(targets["author"].read_text(encoding="utf-8-sig"))
        except Exception as exc:
            add(
                code="DOC_AUTHOR_JSON_INVALID",
                severity="P0_BLOCKER",
                category="layout_geometry",
                page_id=None,
                block_id=None,
                actual=str(exc),
                expected="Valid UTF-8 JSON author document",
                root_cause="author.json failed to parse.",
                fix_hint="Fix JSON syntax errors in author.json.",
                verify_cmd=f"report_engine.py doctor --author \"{targets['author']}\"",
            )

    if pptx_path is not None and targets["pptx"] is None:
        add(code="DOC_PPTX_FACTS_UNREADABLE", severity="P0_BLOCKER", category="ooxml_editability",
            page_id=None, block_id=None, actual=str(pptx_path), expected="The requested PPTX file exists",
            root_cause="No PPTX was available at the explicit path. Author estimates cannot verify that file.",
            fix_hint="Supply the actual exported file or omit --pptx for author-only diagnostics.",
            verify_cmd=f'report_engine.py doctor --pptx "{pptx_path}"')
    elif author is None and targets["pptx"] is None:
        add(
            code="DOC_NO_TARGETS_FOUND",
            severity="P0_BLOCKER",
            category="performance_profile",
            page_id=None,
            block_id=None,
            actual=str(work_dir or ""),
            expected="At least --author <author.json> or --pptx <report.pptx> (or --work-dir containing them)",
            root_cause="No author.json or .pptx artifact found in target paths.",
            fix_hint="Pass --author <path>, --pptx <path>, or --work-dir <dir>.",
            verify_cmd="report_engine.py doctor --work-dir <dir>",
        )

    allowed_hexes, palette_name = _load_allowed_palette_hexes(author)
    brief = (author.get("brief") if isinstance(author, dict) and isinstance(author.get("brief"), dict) else {})
    exclusions = [str(x).strip() for x in (brief.get("exclusions") or []) if str(x).strip()]
    deck_lang = str(brief.get("language") or "zh").strip().lower()[:2]
    has_theme_pack = bool(brief.get("theme_pack"))
    verify_target = f"--work-dir \"{work_dir}\"" if work_dir else (
        f"--author \"{targets['author']}\"" if targets["author"] else f"--pptx \"{targets['pptx']}\""
    )
    default_verify = f"report_engine.py doctor {verify_target}"

    author_texts: list[str] = []
    preflight_report: dict | None = None
    copy_report: dict | None = None

    # ── Stage 1 & 4 & 6: Author-level checks (visual semantics, exclusions, facts, copy_budget, preflight)
    if isinstance(author, dict) and isinstance(author.get("pages"), list):
        t_sem = time.perf_counter()
        asset_root = targets["author"].parent if targets["author"] else Path.cwd()

        # 1a. Per-page visual semantics, spot_svg text check, status_track misuse, exclusions, highlight key check
        for page in author.get("pages") or []:
            if not isinstance(page, dict):
                continue
            pid = str(page.get("id") or "")
            intent = str(page.get("intent") or "").strip().lower()
            page_text = _collect_page_visible_text(page)
            author_texts.append(page_text)
            blocks = _walk_blocks(page)

            # Exclusion check
            for ex in exclusions:
                if ex.lower() in page_text.lower():
                    add(
                        code="DOC_EXCLUSION_VIOLATION",
                        severity="P0_BLOCKER",
                        category="visual_semantics",
                        page_id=pid,
                        block_id=None,
                        actual=f"Found excluded term '{ex}' on {pid}",
                        expected=f"User-excluded topic '{ex}' must not appear on slides",
                        root_cause=f"Page {pid} includes content matching brief.exclusions='{ex}'.",
                        fix_hint=f"Remove '{ex}' from page {pid} or drop this slide if its core purpose is excluded.",
                        verify_cmd=default_verify,
                    )

            for blk in blocks:
                btype = str(blk.get("block") or "").strip()
                # Check status_track on non-status slide (collect both legacy page fields and page.blocks slide_header!)
                if btype == "status_track":
                    hdr_parts = [str(page.get(k) or "") for k in ("title", "subtitle", "takeaway", "intent", "job")]
                    for hblk in blocks:
                        if str(hblk.get("block") or "").strip() == "slide_header":
                            for hk in ("title", "subtitle", "takeaway", "eyebrow"):
                                if hblk.get(hk):
                                    hdr_parts.append(str(hblk.get(hk)))
                    if blk.get("focus_tag"):
                        hdr_parts.append(str(blk.get("focus_tag")))
                    header_ctx = " ".join(p for p in hdr_parts if p).strip()
                    display_title = (
                        str(page.get("title") or "")
                        or next(
                            (str(hblk.get("title") or "") for hblk in blocks if str(hblk.get("block") or "").strip() == "slide_header" and hblk.get("title")),
                            "",
                        )
                    )
                    if not _STATUS_INTENT_RE.search(header_ctx):
                        add(
                            code="DOC_STATUS_TRACK_MISUSE",
                            severity="P0_BLOCKER" if for_audience else "P1_WARN",
                            category="visual_semantics",
                            page_id=pid,
                            block_id="ui.status_track",
                            actual=f"ui.status_track used on non-status slide ('{display_title[:40]}')",
                            expected="ui.status_track is ONLY for progress/risk tracking (it hardcodes '已完成/推进中/风险 N 项')",
                            root_cause="ui.status_track injects hardcoded status badges that distort non-status content (e.g. culture pillars or historical timelines).",
                            fix_hint="Replace ui.status_track with ui.card_grid (for 2-4 parallel concepts/pillars) or ui.interval_timeline (for chronological timelines).",
                            verify_cmd=default_verify,
                        )

                # Check spot_card_grid / svg_path embedded <text> bypass
                if btype in {"spot_card_grid", "editorial_split", "annotated_illustration", "hero_backdrop"}:
                    svg_sources: list[tuple[str, str]] = []
                    for key in ("svg", "art_svg", "illustration_svg"):
                        if isinstance(blk.get(key), str) and "<svg" in blk[key]:
                            svg_sources.append((key, blk[key]))
                    for key in ("svg_path", "art_path", "illustration_path"):
                        if isinstance(blk.get(key), str) and blk[key].strip().lower().endswith(".svg"):
                            sp = (asset_root / blk[key]).resolve()
                            if sp.is_file():
                                svg_sources.append((blk[key], sp.read_text(encoding="utf-8-sig", errors="ignore")))
                    for item in (blk.get("items") or blk.get("cards") or []):
                        if isinstance(item, dict):
                            if isinstance(item.get("svg"), str) and "<svg" in item["svg"]:
                                svg_sources.append(("item.svg", item["svg"]))
                            if isinstance(item.get("svg_path"), str) and item["svg_path"].strip().lower().endswith(".svg"):
                                sp = (asset_root / item["svg_path"]).resolve()
                                if sp.is_file():
                                    svg_sources.append((item["svg_path"], sp.read_text(encoding="utf-8-sig", errors="ignore")))
                    for src_label, svg_txt in svg_sources:
                        if re.search(r"<text\b|<tspan\b", svg_txt, re.IGNORECASE):
                            add(
                                code="DOC_SPOT_SVG_EMBEDDED_TEXT",
                                severity="P0_BLOCKER" if for_audience else "P1_WARN",
                                category="visual_semantics",
                                page_id=pid,
                                block_id=f"ui.{btype}",
                                actual=f"Embedded <text>/<tspan> inside illustration SVG ({src_label})",
                                expected="Pure icon/illustration SVG with 0 embedded <text> (all text must live in native block slots)",
                                root_cause="Text embedded inside illustration svgBlip bypasses 9pt legibility, overflow measurement, and PowerPoint text editing.",
                                fix_hint="Remove all <text>/<tspan> nodes from the illustration SVG and put text in native card title/body/callout fields (or use ui.card_grid with built-in icons).",
                                verify_cmd=default_verify,
                            )

                # Check highlight key trap
                items_list = blk.get("items") or blk.get("steps") or blk.get("stages") or []
                if isinstance(items_list, list) and items_list:
                    if btype in _HIGHLIGHT_TONE_BLOCKS:
                        has_bool_hl = any(isinstance(it, dict) and it.get("highlight") is True and not it.get("tone") for it in items_list)
                        if has_bool_hl:
                            add(
                                code="DOC_HIGHLIGHT_KEY_MISMATCH",
                                severity="P1_WARN",
                                category="visual_semantics",
                                page_id=pid,
                                block_id=f"ui.{btype}",
                                actual="items[].highlight=true used without tone",
                                expected="items[].tone='focus'|'risk'|'recommend' for this block",
                                root_cause=f"ui.{btype} highlights via `tone`, so `highlight: true` is silently ignored and renders monochrome.",
                                fix_hint=f"Change `highlight: true` to `tone: \"focus\"` (or `\"risk\"`) on the focal item in ui.{btype}.",
                                verify_cmd=default_verify,
                            )
                    elif btype in _HIGHLIGHT_BOOL_BLOCKS:
                        has_tone_only = any(isinstance(it, dict) and it.get("tone") in {"focus", "recommend"} and "highlight" not in it for it in items_list)
                        if has_tone_only:
                            add(
                                code="DOC_HIGHLIGHT_KEY_MISMATCH",
                                severity="P1_WARN",
                                category="visual_semantics",
                                page_id=pid,
                                block_id=f"ui.{btype}",
                                actual="items[].tone='focus' used without highlight=true",
                                expected="items[].highlight=true (or block-supported tone) for this block",
                                root_cause=f"ui.{btype} primarily checks `highlight: true`; verify focus styling renders as intended.",
                                fix_hint=f"Run `report_engine.py discover ui.{btype}` to check its exact highlight_key and set it explicitly.",
                                verify_cmd=default_verify,
                            )

            # Unverified completion claims without execution proof
            if intent not in _NON_CONTENT_INTENTS:
                matched_claims = sorted({m.group(0) for m in _COMPLETION_CLAIM_RE.finditer(page_text)})
                if matched_claims and not _EXECUTION_PROOF_RE.search(page_text):
                    matched_str = " / ".join(matched_claims[:6])
                    add(
                        code="DOC_UNVERIFIED_COMPLETION_CLAIM",
                        severity="P1_WARN",
                        category="fact_evidence_fidelity",
                        page_id=pid,
                        block_id=None,
                        actual=f"Completion assertion without execution record marker on {pid} (matched: {matched_str})",
                        expected="Distinguish calendar phase end from verified completion (cite receipt/minutes/record or mark as '计划节点')",
                        root_cause=f"Matched phrase(s) [{matched_str}] assert completion without citing execution proof.",
                        fix_hint=f"If execution proof exists in sources, cite it explicitly; otherwise reword [{matched_str}] to '计划节点/待确认完成态/阶段目标'.",
                        verify_cmd=default_verify,
                    )

        # 1b. Fact binding coverage check
        declared_facts = author.get("facts")
        if isinstance(declared_facts, dict) and len(declared_facts) > 0:
            raw_author_str = json.dumps(author.get("pages") or [], ensure_ascii=False)
            bound_refs = set(re.findall(r"\{\{\s*fact:([A-Za-z0-9_.-]+)\s*\}\}", raw_author_str))
            policy = str(brief.get("fact_binding_policy") or "advisory").strip().lower()
            if len(bound_refs) == 0:
                add(
                    code="DOC_FACTS_UNBOUND",
                    severity="P0_BLOCKER" if for_audience else "P1_WARN",
                    category="fact_evidence_fidelity",
                    page_id=None,
                    block_id=None,
                    actual=f"0/{len(declared_facts)} declared facts bound in pages (fact_binding_policy={policy})",
                    expected="Bind key facts via {{fact:<id>}} and set brief.fact_binding_policy='strict' for audience decks",
                    root_cause="Facts table is disconnected from rendered slide text; updating facts will not update slides.",
                    fix_hint="Replace hardcoded duplicate figures on slides with {{fact:<key>}} references and set brief.fact_binding_policy='strict'.",
                    verify_cmd=default_verify,
                )

        # 1c. Copy budget + voice + layout heuristics
        try:
            from presentation_copy_budget import copy_budget
            copy_report = copy_budget(author, asset_root)
            for cover in copy_report.get("cover_inverted_pages") or []:
                add(code="DOC_COVER_HIERARCHY_INVERTED", severity="P0_BLOCKER", category="visual_semantics",
                    page_id=str(cover), block_id=None, actual="design.cover/split hierarchy inverted",
                    expected="Hero title has priority over the eyebrow",
                    root_cause="The long subtitle occupies the hero slot and the main title occupies the eyebrow.",
                    fix_hint="Use hero_title + eyebrow + topic, or swap the title and subtitle parameters.",
                    verify_cmd=default_verify)
            for p_acc in copy_report.get("accent_color_abuse_pages") or []:
                add(
                    code="DOC_ACCENT_COLOR_ABUSE",
                    severity="P0_BLOCKER",
                    category="color_skin",
                    page_id=str(p_acc),
                    block_id=None,
                    actual=f"Accent color body-text abuse on {p_acc}",
                    expected="Body text in neutral black/dark gray; accent <= 15% of slide",
                    root_cause="Body paragraphs or block text overused secondary/accent blue.",
                    fix_hint="Change body text color from 'secondary'/'#0077C8' to 'text'/'muted'.",
                    verify_cmd=default_verify,
                )
            for p_cr in copy_report.get("crowding_flagged_pages") or []:
                add(
                    code="DOC_PILL_TEXT_CROWDING",
                    severity="P0_BLOCKER",
                    category="layout_geometry",
                    page_id=str(p_cr),
                    block_id=None,
                    actual=f"Pill-to-text vertical clearance < 5px on {p_cr}",
                    expected=">= 8px vertical clearance between badge/pill and body text below",
                    root_cause="Badge/pill overlaps or crowds adjacent text.",
                    fix_hint="Shorten pill labels or increase vertical spacing / reduce rows.",
                    verify_cmd=default_verify,
                )
            for p_hl in copy_report.get("headline_flagged_pages") or []:
                h_list = next(
                    (p.get("headline_flags") or [] for p in (copy_report.get("pages") or []) if p.get("page_id") == p_hl),
                    [],
                )
                for hf in h_list:
                    add(
                        code="DOC_HEADLINE_TELEGRAPHIC_OR_LABEL",
                        severity="P1_WARN",
                        category="narrative_headline",
                        page_id=str(p_hl),
                        block_id="slide_header",
                        actual=f"{hf.get('category')}: {hf.get('term')}",
                        expected="Complete, audience-readable presenter headline summarizing the slide's business judgment (headline priority over body notes)",
                        root_cause=hf.get("summary", "Slide headline is telegraphic or dashboard-label-only."),
                        fix_hint=hf.get("advice", "Restore complete declarative Chinese statement in slide_header and trim duplicate body text instead."),
                        verify_cmd=default_verify,
                    )
            for p_cb in copy_report.get("pages") or []:
                pid_cb = str(p_cb.get("page_id") or "")
                for vf in p_cb.get("visual_flags") or []:
                    vcat = vf.get("category")
                    if vcat == "arrow_crammed_table":
                        add(
                            code="DOC_ARROW_CRAMMED_TABLE",
                            severity="P1_WARN",
                            category="visual_selection",
                            page_id=pid_cb,
                            block_id=vf.get("block_id"),
                            actual=vf.get("summary", "multi-column A→B arrow-crammed table"),
                            expected="Separate Current / Next / Change(%) columns or decomposed multi-step chart + structured table",
                            root_cause="Multi-period numeric dimensions crammed into arrow-spliced text cells hide change magnitudes and force mental arithmetic.",
                            fix_hint=vf.get("advice", "Split Current / Next / Change columns or pair with a decomposed chart."),
                            verify_cmd=default_verify,
                        )
                    elif vcat == "table_numeric_col_text_mix":
                        add(
                            code="DOC_TABLE_NUMERIC_COL_TEXT_MIX",
                            severity="P1_WARN",
                            category="visual_semantics",
                            page_id=pid_cb,
                            block_id=vf.get("block_id"),
                            actual=f"column {vf.get('column')!r} mixes numeric rows with text {vf.get('text_value')!r}",
                            expected="Homogeneous numeric column (use '—' for non-additive summary cells and move policy notes to subtitle/footer)",
                            root_cause="Policy text placed inside a numeric column breaks column homogeneity.",
                            fix_hint=vf.get("advice", "Use '—' in summary row and move policy text to subtitle/footer."),
                            verify_cmd=default_verify,
                        )
            for p_orth in copy_report.get("orthogonality_flagged_pages") or []:
                add(
                    code="DOC_MATRIX_ORTHOGONALITY",
                    severity="P0_BLOCKER",
                    category="layout_geometry",
                    page_id=str(p_orth),
                    block_id=None,
                    actual=f"2D matrix/swimlane axis orthogonality violation on {p_orth}",
                    expected="Strict single-axis purity (no pipe-packed compound rows or header-echoing triage rows)",
                    root_cause="Unrelated dimensions were merged into one row or IF-THEN rules were crammed into dimension_compare.",
                    fix_hint="Switch IF-THEN triage slides to ui.triage_flow or split compound rows into atomic axes.",
                    verify_cmd=default_verify,
                )
            for p_void in copy_report.get("void_flagged_pages") or []:
                add(
                    code="DOC_INTRA_CARD_VOID",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=str(p_void),
                    block_id=None,
                    actual=f"Intra-card horizontal void > 36% on {p_void}",
                    expected="Balanced card fill without >36% dead whitespace band",
                    root_cause="Card width is too wide for short left-aligned copy.",
                    fix_hint="Adjust column ratios or add structured right-hand metric/visual.",
                    verify_cmd=default_verify,
                )
            for p_arch in copy_report.get("archetype_flagged_pages") or []:
                add(
                    code="DOC_ARCHETYPE_MISMATCH",
                    severity="P1_WARN",
                    category="visual_semantics",
                    page_id=str(p_arch),
                    block_id=None,
                    actual=f"Archetype mismatch flag on {p_arch}",
                    expected="Visual archetype matches content density and relation",
                    root_cause="Sparse diagonal swimlane (<35% fill) or unsupported house_pillars foundation.",
                    fix_hint="Replace with a tighter archetype (e.g. process_flow, triage_flow, or card_grid).",
                    verify_cmd=default_verify,
                )
            for flag in copy_report.get("deck_visual_flags") or []:
                if flag.get("category") == "deck_pure_text_wall":
                    add(
                        code="DOC_TEXT_WALL",
                        severity="P0_BLOCKER",
                        category="visual_semantics",
                        page_id=None,
                        block_id=None,
                        actual=str(flag.get("summary") or "pure text wall"),
                        expected="Each content slide carries one primary visual diagram/chart",
                        root_cause=">=50% of content slides use raw text without diagrams.",
                        fix_hint="Run `report_engine.py route --intent ...` and upgrade text-only pages to page.blocks diagrams.",
                        verify_cmd=default_verify,
                    )
            for page_rec in copy_report.get("pages") or []:
                pid = str(page_rec.get("page_id") or "")
                for vf in (page_rec.get("voice_flags") or []) + (page_rec.get("notes_voice_flags") or []):
                    cat = str(vf.get("category") or "")
                    sev = "P0_BLOCKER" if cat in {"addresses_audience", "coaching_narration", "draft_placeholder", "internal_ref_leak"} else "P1_WARN"
                    term_s = vf.get("term") or vf.get("matches") or vf.get("match") or ""
                    ex_s = str(vf.get("example") or "").strip()[:48]
                    cnt_s = vf.get("count", 1)
                    actual_voice = (
                        f"{cat}: {term_s!r} (count={cnt_s}, excerpt={ex_s!r})"
                        if term_s else f"{cat}: {ex_s!r}"
                    )
                    add(
                        code=f"DOC_VOICE_{cat.upper() or 'FLAG'}",
                        severity=sev,
                        category="fact_evidence_fidelity",
                        page_id=pid,
                        block_id=None,
                        actual=actual_voice,
                        expected="Objective written register per references/report-standard.md",
                        root_cause=f"Voice/scaffolding rule `{cat}` triggered on {pid}.",
                        fix_hint=str(vf.get("advice") or "Rewrite in concise objective written register."),
                        verify_cmd=default_verify,
                    )
        except Exception as exc:
            add(
                code="DOC_COPY_BUDGET_ERROR",
                severity="P1_WARN",
                category="performance_profile",
                page_id=None,
                block_id=None,
                actual=str(exc),
                expected="copy_budget completes cleanly",
                root_cause="Exception during copy_budget inspection.",
                fix_hint="Inspect author.json schema validity via `report_engine.py validate`.",
                verify_cmd=default_verify,
            )

        # 1d. Check prose_lint internal ref / machine disclaimer leaks across author pages
        try:
            prose_mod = _import_shared("prose_lint")
            for page in author.get("pages") or []:
                if not isinstance(page, dict):
                    continue
                pid = str(page.get("id") or "")
                txt = _collect_page_visible_text(page)
                if not txt:
                    continue
                for code_name, pat, hint in (
                    ("DOC_INTERNAL_REF_LEAK", re.compile(r"\(\s*ref\s*\d+(?:\s*[-–—,，]\s*ref\s*\d+)*\s*\)|\bref\d+\b", re.I), "Remove internal ref tokens like (ref1-ref5) from audience slide text."),
                    ("DOC_MACHINE_DISCLAIMER_LEAK", re.compile(r"未随本次材料提供|待外部数据核验|源材料未披露，暂不展开"), "Replace robotic audit disclaimers with concise natural factual boundaries."),
                ):
                    m = pat.search(txt)
                    if m:
                        add(
                            code=code_name,
                            severity="P0_BLOCKER" if code_name == "DOC_INTERNAL_REF_LEAK" else "P1_WARN",
                            category="fact_evidence_fidelity",
                            page_id=pid,
                            block_id=None,
                            actual=m.group(0),
                            expected="Zero internal ref tokens or robotic audit disclaimers on audience slides",
                            root_cause=f"Leaked internal marker `{m.group(0)}` in visible slide text.",
                            fix_hint=hint,
                            verify_cmd=default_verify,
                        )
            _ = prose_mod
        except Exception:
            pass

        # 1d-ter. Living Mandate & Compliance Guardrails scan (v1.1: forbidden_terms + stale self-proof images)
        try:
            from pptx_copy_rules import resolve_compliance_guardrails as _resolve_guardrails
            g_rails = _resolve_guardrails(author, asset_root)
            f_terms = g_rails.get("forbidden_terms") or []
            ex_ctx = g_rails.get("exempt_contexts") or []
            case_sens = bool(g_rails.get("case_sensitive"))
            if f_terms:
                def _mask_exempt(txt_val: str) -> str:
                    out_s = txt_val
                    for ex in sorted(ex_ctx, key=len, reverse=True):
                        if not ex:
                            continue
                        if case_sens:
                            out_s = out_s.replace(ex, " " * len(ex))
                        else:
                            out_s = re.sub(re.escape(ex), " " * len(ex), out_s, flags=re.IGNORECASE)
                    return out_s

                for page in author.get("pages") or []:
                    if not isinstance(page, dict):
                        continue
                    pid = str(page.get("id") or "")
                    buckets = [("body", _collect_page_visible_text(page))]
                    if isinstance(page.get("notes"), str) and page["notes"].strip():
                        buckets.append(("notes", page["notes"]))
                    # Also scan inline or linked custom_svg text content
                    for blk in _walk_blocks(page):
                        if str(blk.get("block") or "").removeprefix("ui.") == "custom_svg":
                            raw_s = blk.get("svg") if isinstance(blk.get("svg"), str) else ""
                            if not raw_s and isinstance(blk.get("svg_path"), str) and asset_root is not None:
                                sp = Path(blk["svg_path"])
                                cand = sp if sp.is_absolute() else (Path(asset_root) / sp)
                                if cand.is_file():
                                    try:
                                        raw_s = cand.read_text(encoding="utf-8-sig")
                                    except OSError:
                                        raw_s = ""
                            if raw_s:
                                buckets.append(("svg", raw_s))
                    seen_hits: set[tuple[str, str]] = set()
                    for loc, raw_txt in buckets:
                        if not raw_txt:
                            continue
                        masked_txt = _mask_exempt(raw_txt)
                        cmp_txt = masked_txt if case_sens else masked_txt.lower()
                        for term in f_terms:
                            needle = term if case_sens else term.lower()
                            if needle and needle in cmp_txt and (loc, term) not in seen_hits:
                                seen_hits.add((loc, term))
                                add(
                                    code="DOC_COMPLIANCE_FORBIDDEN_TERM",
                                    severity="P0_BLOCKER",
                                    category="fact_evidence_fidelity",
                                    page_id=pid,
                                    block_id=None,
                                    actual=f"Forbidden term {term!r} found in {loc} on {pid}",
                                    expected="Zero occurrences of brief.compliance_guardrails.forbidden_terms / mandate.json forbidden_terms across body, SVG, and speaker notes",
                                    root_cause=f"Audience/organization compliance guardrail forbids term {term!r}.",
                                    fix_hint=f"Remove or replace {term!r} in {pid} ({loc}) per active compliance_guardrails / mandate.json.",
                                    verify_cmd=default_verify,
                                )
            # Stale self-proof embedded image check
            sp_imgs = g_rails.get("self_proof_images") or []
            if sp_imgs and asset_root is not None:
                author_mtime = author_path.stat().st_mtime if (author_path is not None and Path(author_path).is_file()) else None
                for page in author.get("pages") or []:
                    if not isinstance(page, dict):
                        continue
                    pid = str(page.get("id") or "")
                    for blk in _walk_blocks(page):
                        img_paths = []
                        if isinstance(blk.get("path"), str):
                            img_paths.append(blk["path"])
                        if isinstance(blk.get("items"), list):
                            for it in blk["items"]:
                                if isinstance(it, dict) and isinstance(it.get("path"), str):
                                    img_paths.append(it["path"])
                        for ip in img_paths:
                            if any(sp_pat in ip for sp_pat in sp_imgs):
                                full_ip = Path(ip) if Path(ip).is_absolute() else (Path(asset_root) / ip)
                                if full_ip.is_file() and author_mtime is not None and (author_mtime - full_ip.stat().st_mtime) > 3600:
                                    add(
                                        code="DOC_STALE_EMBEDDED_IMAGE",
                                        severity="P1_WARN",
                                        category="fact_evidence_fidelity",
                                        page_id=pid,
                                        block_id=str(blk.get("id") or "image"),
                                        actual=f"Self-proof image {ip!r} is >1h older than current author file",
                                        expected="Self-proof images refreshed from current revision renders to prevent stale-term leakage",
                                        root_cause="Reusing an older build PNG as a self-proof thumbnail can leak terms scrubbed in newer revisions.",
                                        fix_hint=f"Re-crop/regenerate {ip!r} from the current build output.",
                                        verify_cmd=default_verify,
                                    )
        except Exception:
            pass

        # 1d-bis. Tier-3 User-Intent Acceptance Spec + Dual-Axis Identical Units Advisory
        try:
            audit_mod = _import_shared("audit_checklist")
            acc_res = audit_mod.evaluate_acceptance_spec(author)
            if acc_res.get("configured"):
                for leak in acc_res.get("forbidden_leaks") or []:
                    add(
                        code="DOC_ACCEPTANCE_FORBIDDEN_LEAK",
                        severity="P0_BLOCKER",
                        category="fact_evidence_fidelity",
                        page_id=str(leak.get("page_id") or ""),
                        block_id=None,
                        actual=f"Excluded term {leak.get('term')!r} found on {leak.get('surface')}",
                        expected="Zero excluded/forbidden terms from brief.acceptance_spec.must_not_include / brief.exclusions",
                        root_cause="Deck content or speaker notes violated an explicit user exclusion constraint.",
                        fix_hint=f"Remove {leak.get('term')!r} from page {leak.get('page_id')} (and speaker notes).",
                        verify_cmd=default_verify,
                    )
                for miss in acc_res.get("missing_coverage") or []:
                    add(
                        code="DOC_ACCEPTANCE_MISSING_COVERAGE",
                        severity="P0_BLOCKER",
                        category="fact_evidence_fidelity",
                        page_id=None,
                        block_id=None,
                        actual=f"Missing required topic {miss.get('topic')!r} (expected any of {miss.get('expected_keywords')})",
                        expected="Every must_cover topic declared in brief.acceptance_spec appears in visible deck text",
                        root_cause="A user-requested core topic was dropped during drafting or summarization.",
                        fix_hint=f"Add clear coverage of {miss.get('topic')!r} on the relevant slide.",
                        verify_cmd=default_verify,
                    )
                for pbv in acc_res.get("page_budget_violations") or []:
                    sev = "P0_BLOCKER" if pbv.get("blocking") else "P1_WARN"
                    desc = (
                        f"Section {pbv.get('topic')!r} spans {pbv.get('actual_pages')} pages (limit {pbv.get('max_pages')}; {pbv.get('matched_pages')})"
                        if pbv.get("kind") == "section_page_limit"
                        else f"Deck has {pbv.get('actual_pages')} main pages (limit {pbv.get('max_pages')})"
                    )
                    add(
                        code="DOC_ACCEPTANCE_PAGE_BUDGET_EXCEEDED",
                        severity=sev,
                        category="layout_geometry",
                        page_id=None,
                        block_id=None,
                        actual=desc,
                        expected=f"<= {pbv.get('max_pages')} page(s) per brief.acceptance_spec",
                        root_cause="Scope expansion exceeded the user's declared page budget.",
                        fix_hint="Condense or merge matching slides to honor the declared page budget.",
                        verify_cmd=default_verify,
                    )
        except Exception:
            pass

        # Dual-axis identical units advisory on column-line charts
        for page in author.get("pages") or []:
            if not isinstance(page, dict):
                continue
            pid = str(page.get("id") or "")
            stack = list(page.get("blocks") or [])
            if isinstance(page.get("layout"), dict):
                stack.append(page["layout"])
            while stack:
                node = stack.pop()
                if not isinstance(node, dict):
                    continue
                asset = str(node.get("asset") or node.get("chart_asset") or "").strip().lower()
                if asset in {"chart.column-line", "column-line"}:
                    data_obj = node.get("data") if isinstance(node.get("data"), dict) else node
                    opts_obj = node.get("options") if isinstance(node.get("options"), dict) else {}
                    su = data_obj.get("series_units")
                    if (
                        isinstance(su, list) and len(su) == 2
                        and str(su[0]).strip().lower() == str(su[1]).strip().lower()
                        and opts_obj.get("single_axis") is False
                    ):
                        add(
                            code="DOC_DUAL_AXIS_IDENTICAL_UNITS",
                            severity="P1_WARN",
                            category="visual_semantics",
                            page_id=pid,
                            block_id=str(node.get("id") or ""),
                            actual=f"column-line dual axes share identical unit {su[0]!r}",
                            expected="Dual-axis column-line should encode two distinct units (e.g. amount vs %)",
                            root_cause="Using dual axes with identical units risks scale distortion when left/right scales differ.",
                            fix_hint="Use a single-axis chart (chart.paired-column or chart.line) when both series share one unit.",
                            verify_cmd=default_verify,
                        )
                for k in ("items", "children"):
                    if isinstance(node.get(k), list):
                        stack.extend(node[k])
                if isinstance(node.get("element"), dict):
                    stack.append(node["element"])

        # 1d-ter. Anti-Path-Dependency Gates: Deck Macro-Skeleton Diversity + Share-vs-Bar / Bar Dominance
        _SHARE_CLAIM_RE = re.compile(r"(?:占比|构成|份额|比例|%\s*of\b|\bshare\s+of\b|\baccount\s+for\b|\bhold\s+\d+(?:\.\d+)?%)", re.IGNORECASE)
        _PLAIN_BAR_ASSETS = {"bar", "column", "ordered-bar", "ordered-column", "chart.bar", "chart.column", "chart.ordered-bar", "chart.ordered-column"}
        _skeleton_pages: dict[str, list[str]] = {}
        _main_chart_assets: list[tuple[str, str]] = []
        _main_content_count = 0
        for page in author.get("pages") or []:
            if not isinstance(page, dict):
                continue
            intent_l = str(page.get("intent") or "").strip().lower()
            role_l = str(page.get("page_role") or "").strip().lower()
            sect_l = str(page.get("section") or "").strip().lower()
            if intent_l in _NON_CONTENT_INTENTS or role_l in {"cover", "closing", "backup", "appendix"} or sect_l == "backup":
                continue
            _main_content_count += 1
            pid = str(page.get("id") or "")
            body_blocks = [
                b for b in (page.get("blocks") or [])
                if isinstance(b, dict) and str(b.get("block") or "") not in {"slide_header", "source_footer"}
            ]
            def _sig(b: dict) -> str:
                bn = str(b.get("block") or b.get("type") or "")
                if bn == "split" and isinstance(b.get("items"), list):
                    return "split[" + "|".join(_sig(c) for c in b["items"] if isinstance(c, dict)) + "]"
                if bn == "stack" and isinstance(b.get("items"), list):
                    return "stack(" + "+".join(_sig(c) for c in b["items"] if isinstance(c, dict)) + ")"
                if bn in {"column", "row"} and isinstance(b.get("children"), list) and b["children"]:
                    # Recurse into layout containers so diverse two-column visual layouts
                    # (e.g., img+svg vs svg|2-photos+card+ribbon) do not collapse into identical 'split[column|column]'.
                    parts: list[str] = []
                    for ch in b["children"]:
                        if not isinstance(ch, dict):
                            continue
                        sub = _sig(ch)
                        if sub and (not parts or parts[-1] != sub):
                            parts.append(sub)
                    if not parts:
                        return bn
                    if len(parts) == 1:
                        return parts[0]
                    return f"{bn}(" + "+".join(parts[:4]) + ")"
                if bn == "leaf":
                    el = b.get("element") if isinstance(b.get("element"), dict) else {}
                    et = str(el.get("type") or "")
                    if et == "image":
                        return "img"
                    if et == "canvas_svg":
                        return "custom_svg"
                    if et == "chart":
                        return "chart"
                    return "text"
                return bn
            sig = "+".join(_sig(b) for b in body_blocks)
            if sig:
                _skeleton_pages.setdefault(sig, []).append(pid)

            hdr_text = " ".join(
                str(b.get(k) or "")
                for b in (page.get("blocks") or [])
                if isinstance(b, dict) and b.get("block") == "slide_header"
                for k in ("title", "takeaway")
            )
            for b in _walk_blocks(page):
                if b.get("block") == "ft_chart":
                    asset = str(b.get("asset") or "").strip().lower()
                    _main_chart_assets.append((pid, asset))
                    data_obj = b.get("data") if isinstance(b.get("data"), dict) else {}
                    cats = data_obj.get("categories") if isinstance(data_obj.get("categories"), list) else []
                    series = data_obj.get("series") if isinstance(data_obj.get("series"), list) else []
                    if (
                        asset in _PLAIN_BAR_ASSETS
                        and len(series) == 1
                        and 2 <= len(cats) <= 6
                        and _SHARE_CLAIM_RE.search(hdr_text)
                    ):
                        add(
                            code="DOC_BAR_PATH_DEPENDENCY",
                            severity="P1_WARN",
                            category="visual_semantics",
                            page_id=pid,
                            block_id=str(b.get("id") or ""),
                            actual=f"Share/composition claim paired with plain {asset} ({len(cats)} categories)",
                            expected="Part-to-whole share claims (<=6 categories, or Top 6 + exemplified Others) should prefer chart.doughnut / chart.pie / chart.treemap / chart.gridplot",
                            root_cause="Defaulting to plain bar/column for part-to-whole percentage claims forces mental addition and creates bar-chart path dependency.",
                            fix_hint="Switch to chart.doughnut (Top 6 + exemplified neutral-grey Others) or chart.treemap; fetch exact schema via `report_engine.py schema chart.doughnut`.",
                            verify_cmd=default_verify,
                        )

        skel_limit = 2 if _main_content_count <= 6 else 3
        for sig, pids in _skeleton_pages.items():
            if len(pids) >= skel_limit and ("split[" in sig or "kpi_strip" in sig):
                add(
                    code="DOC_DECK_SKELETON_REPETITION",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=pids[1],
                    block_id=None,
                    actual=f"{len(pids)} main slides reuse identical macro skeleton '{sig}': {pids}",
                    expected="Vary macro slide skeletons across main slides to avoid cookie-cutter path dependency",
                    root_cause="Repeating the same kpi_strip + split[chart|callout] template across slides flattens visual rhythm.",
                    fix_hint="Diversify one of the repeated pages using ui.interval_timeline, ui.house_pillars, ui.composition_bar, ui.triage_flow, or ui.decision_ask.",
                    verify_cmd=default_verify,
                )
        if len(_main_chart_assets) >= 3:
            bar_count = sum(1 for _, a in _main_chart_assets if a in _PLAIN_BAR_ASSETS)
            if (bar_count / len(_main_chart_assets)) > 0.60:
                add(
                    code="DOC_BAR_PATH_DEPENDENCY",
                    severity="P1_WARN",
                    category="visual_semantics",
                    page_id=None,
                    block_id=None,
                    actual=f"{bar_count}/{len(_main_chart_assets)} main charts ({bar_count/len(_main_chart_assets)*100:.0f}%) are plain bar/column",
                    expected="<= 60% plain bar/column charts across main slides when >= 3 charts are used",
                    root_cause="Over-reliance on plain bar/column charts across distinct analytical intents.",
                    fix_hint="Match chart family to intent: chart.doughnut/treemap (share), chart.lollipop/dot-plot (sparse compare), chart.area/column-line (trend/dual), chart.waterfall/sankey (bridge/flow).",
                    verify_cmd=default_verify,
                )

        # 1d-quater. Unified SSOT SVG Governance (`cardRadius` + multi-line `<tspan>` text overlap)
        # & Preattentive Highlight Saturation Guard (`kpi_strip` / `card_grid` all-highlighted).
        try:
            _doc_card_radius = None
            from presentation_library import profile_path as _doc_profile_path, resolve_profile_tokens as _resolve_doc_profile_tokens
            from report_ppt import DEFAULT_TEMPLATE as _DOC_DEFAULT_TPL, load_template as _load_doc_template
            _tok_src = _resolve_doc_profile_tokens(author, None) or _doc_profile_path("report-14pt")
            _, _, _toks = _load_doc_template(_DOC_DEFAULT_TPL, _tok_src)
            if isinstance(_toks, dict) and isinstance(_toks.get("shape"), dict):
                _cr_val = _toks["shape"].get("cardRadius")
                if isinstance(_cr_val, (int, float)) and not isinstance(_cr_val, bool):
                    _doc_card_radius = float(_cr_val)
        except Exception:
            _doc_card_radius = None

        from presentation_zero_path import (
            classify_peer_color_equity as _classify_peer_equity,
            inspect_svg_governance as _inspect_svg_gov,
            inspect_svg_peer_color_equity as _inspect_svg_peer_equity,
            _SEMANTIC_ASYMMETRY_HINTS as _ASYM_HINTS,
        )
        for page in author.get("pages") or []:
            if not isinstance(page, dict):
                continue
            pid = str(page.get("id") or "")
            p_intent = str(page.get("intent") or "").strip().lower()
            for blk in _walk_blocks(page):
                bname = str(blk.get("block") or "").removeprefix("ui.")
                # Parallel-Peer Color Equity & Polychrome Duality guard on equal-ratio split columns (k >= 3)
                if bname == "split" and p_intent != "decision":
                    sp_items = blk.get("items")
                    sp_ratios = blk.get("ratios")
                    if isinstance(sp_items, list) and len(sp_items) >= 3:
                        ratios_equal = True
                        if isinstance(sp_ratios, list) and len(sp_ratios) == len(sp_items) and all(isinstance(r, (int, float)) and r > 0 for r in sp_ratios):
                            ratios_equal = (max(sp_ratios) / min(sp_ratios)) <= 1.25
                        if ratios_equal:
                            def _extract_col_accent(node):
                                if not isinstance(node, dict):
                                    return ""
                                surf = node.get("surface")
                                if isinstance(surf, dict):
                                    acc = surf.get("accent")
                                    if isinstance(acc, dict) and acc.get("color"):
                                        return str(acc["color"])
                                for ch in (node.get("children") or []):
                                    got = _extract_col_accent(ch)
                                    if got:
                                        return got
                                return ""
                            col_colors = [_extract_col_accent(it) for it in sp_items]
                            if all(col_colors):
                                from presentation_zero_path import _color_chroma_bucket as _cbucket
                                asym = False
                                for it, ccol in zip(sp_items, col_colors):
                                    if _cbucket(ccol)[0] == "chromatic":
                                        it_txt = json.dumps(it, ensure_ascii=False).lower()
                                        if any(cue in it_txt for cue in _ASYM_HINTS):
                                            asym = True
                                            break
                                eq_res = _classify_peer_equity(col_colors, has_semantic_asymmetry=asym)
                                if not eq_res["valid"]:
                                    add(
                                        code="DOC_UNJUSTIFIED_PEER_HIGHLIGHT",
                                        severity="P1_WARN",
                                        category="color_skin",
                                        page_id=pid,
                                        block_id=str(blk.get("id") or "split"),
                                        actual=f"Equal-peer split has {eq_res['chromatic_count']}/{eq_res['total']} accented column(s) alongside {eq_res['neutral_count']} neutral column(s) without recommendation/risk cue",
                                        expected="Parallel peers must either share 1 uniform color (Monochrome Equity) or each use a distinct categorical hue when polychrome is requested (Polychrome Equity)",
                                        root_cause="Highlighting an arbitrary minority subset of semantically equal peers creates false preattentive hierarchy.",
                                        fix_hint="Unify all equal-peer columns to the same neutral accent color, assign distinct categorical hues to every peer if polychrome is intended, or state explicit recommendation/risk semantics.",
                                        verify_cmd=default_verify,
                                    )
                # Preattentive sparsity guard: highlighting every single peer card/KPI destroys pop-out contrast.
                if bname in {"kpi_strip", "card_grid"}:
                    seq = blk.get("items") if bname == "kpi_strip" else blk.get("cards")
                    if isinstance(seq, list) and len(seq) >= 3 and all(isinstance(it, dict) and it.get("highlight") is True for it in seq):
                        add(
                            code="DOC_DECORATIVE_HIGHLIGHT_SATURATION",
                            severity="P1_WARN",
                            category="color_skin",
                            page_id=pid,
                            block_id=str(blk.get("id") or bname),
                            actual=f"All {len(seq)} items in {bname} have highlight=true (zero contrast pop-out)",
                            expected="Reserve highlight=true strictly for the 1–2 genuine focal/recommended/risk items; leave co-equal peers unhighlighted",
                            root_cause="Highlighting every parallel peer violates Bertin/IBCS preattentive sparsity and flattens visual hierarchy.",
                            fix_hint="Remove highlight=true from co-equal peer cards or retain it only on the single focal/decision-critical item.",
                            verify_cmd=default_verify,
                        )
                if bname != "custom_svg":
                    continue
                role_s = str(blk.get("role") or "diagram").strip().lower()
                if role_s in {"illustration", "editorial_backdrop", "spot_accent"}:
                    continue
                raw_svg = blk.get("svg") if isinstance(blk.get("svg"), str) else ""
                svg_lbl = str(blk.get("svg_path") or blk.get("id") or "custom_svg")
                if not raw_svg and isinstance(blk.get("svg_path"), str) and asset_root is not None:
                    sp = Path(blk["svg_path"])
                    cand = sp if sp.is_absolute() else (Path(asset_root) / sp)
                    if cand.is_file():
                        try:
                            raw_svg = cand.read_text(encoding="utf-8-sig")
                        except OSError:
                            raw_svg = ""
                if not raw_svg or "<svg" not in raw_svg:
                    continue
                try:
                    gov = _inspect_svg_gov(
                        raw_svg,
                        card_radius=(_doc_card_radius if (_doc_card_radius is not None and _doc_card_radius == 0.0) else None),
                        svg_label=svg_lbl,
                    )
                except Exception:
                    continue
                if gov["rounded_rect_count"] > 0:
                    add(
                        code="DOC_SVG_RADIUS_MISMATCH",
                        severity="P1_WARN",
                        category="color_skin",
                        page_id=pid,
                        block_id=str(blk.get("id") or "custom_svg"),
                        actual=f"custom_svg has {gov['rounded_rect_count']} rounded <rect rx/ry> shape(s) while tokens.shape.cardRadius=0",
                        expected="Square corners (rx='0' or omit rx/ry) on custom_svg diagram cards to match tokens.shape.cardRadius=0",
                        root_cause="Hand-authored custom_svg used rounded rectangles while the active corporate/profile tokens enforce sharp 90-degree corners.",
                        fix_hint="Remove rx/ry attributes (or set rx='0') on card/container <rect> elements inside the SVG so all slides share uniform corners.",
                        verify_cmd=default_verify,
                    )
                if gov["overlap_count"] > 0:
                    sample_pair = gov["overlapping_text_pairs"][0]
                    add(
                        code="DOC_SVG_TEXT_OVERLAP",
                        severity="P1_WARN",
                        category="layout_geometry",
                        page_id=pid,
                        block_id=str(blk.get("id") or "custom_svg"),
                        actual=f"custom_svg has {gov['overlap_count']} overlapping text/tspan pair(s), e.g. {sample_pair['a']!r} vs {sample_pair['b']!r}",
                        expected="Zero overlapping text/tspan bounding boxes inside custom_svg",
                        root_cause="Wrapped multi-line <tspan> or adjacent <text> labels inside custom_svg collide vertically/horizontally.",
                        fix_hint="Increase vertical spacing, shorten copy, or refactor dense stacked paragraphs into airy side-by-side mini-cards; re-verify with `report_engine.py check-svg`.",
                        verify_cmd=default_verify,
                    )
                if gov.get("shape_clipped_count", 0) > 0 or gov.get("container_overflow_count", 0) > 0:
                    sc_n = int(gov.get("shape_clipped_count", 0))
                    co_n = int(gov.get("container_overflow_count", 0))
                    detail_s = (
                        f"{sc_n} shape(s) exceed viewBox" if sc_n else ""
                    ) + ("; " if sc_n and co_n else "") + (
                        f"{co_n} child shape(s) pierce outer container (+{gov['container_overflows'][0]['overflow_bottom_px']}px)" if co_n else ""
                    )
                    add(
                        code="DOC_SVG_SHAPE_OVERFLOW",
                        severity="P1_WARN",
                        category="layout_geometry",
                        page_id=pid,
                        block_id=str(blk.get("id") or "custom_svg"),
                        actual=f"custom_svg geometric overflow: {detail_s}",
                        expected="All SVG shapes stay inside viewBox and enclosing container bounds with breathing margin",
                        root_cause="A child card/bubble/path inside custom_svg extends outside its parent container or SVG viewBox.",
                        fix_hint=(gov.get("fix_hints") or ["Tighten vertical gaps or enlarge container height and re-verify with `report_engine.py check-svg`."])[-1],
                        verify_cmd=default_verify,
                    )
                if gov.get("card_collision_count", 0) > 0:
                    col0 = gov["card_collisions"][0]
                    add(
                        code="DOC_SVG_CARD_COLLISION",
                        severity="P1_WARN",
                        category="layout_geometry",
                        page_id=pid,
                        block_id=str(blk.get("id") or "custom_svg"),
                        actual=f"custom_svg has {gov['card_collision_count']} colliding sibling card pair(s), e.g. overlap {col0['overlap_x_px']}px ({col0['a_box']} vs {col0['b_box']})",
                        expected="Zero unintended horizontal overlap between sibling cards in custom_svg",
                        root_cause="Shifted or mis-sized sibling card <rect> elements collide horizontally.",
                        fix_hint=f"Shift colliding card by >= {col0['shift_px']}px or narrow card width, then re-verify with `report_engine.py check-svg`.",
                        verify_cmd=default_verify,
                    )
                if p_intent != "decision":
                    for p_vio in _inspect_svg_peer_equity(raw_svg):
                        add(
                            code="DOC_UNJUSTIFIED_PEER_HIGHLIGHT",
                            severity="P1_WARN",
                            category="color_skin",
                            page_id=pid,
                            block_id=str(blk.get("id") or "custom_svg"),
                            actual=f"custom_svg equal-sized peer cards have {p_vio['chromatic_count']}/{p_vio['total']} chromatic card(s) vs {p_vio['neutral_count']} neutral card(s) without semantic asymmetry cue",
                            expected="Equal peers in custom_svg must either share uniform neutral/brand styling or use distinct categorical hues on every peer when polychrome is intended",
                            root_cause="Painting an unjustified minority subset of parallel cards blue/accent violates the Parallel-Peer Color Equity & Polychrome Duality Law.",
                            fix_hint="Make all equal peer cards uniform color, give every peer its own categorical hue if polychrome is intended, or add explicit recommendation/risk semantics.",
                            verify_cmd=default_verify,
                        )

        # Enterprise Theme Pack 3-slide shell order check: Cover -> Main -> Closing -> Backup
        declared_tp = str((author.get("brief") or {}).get("theme_pack") or "").strip() if isinstance(author.get("brief"), dict) else ""
        _tp_pages = author.get("pages") if isinstance(author.get("pages"), list) else []
        if declared_tp and len(_tp_pages) >= 2:
            closing_indices = [
                idx for idx, p in enumerate(_tp_pages)
                if isinstance(p, dict) and str(p.get("page_role") or "").strip().lower() == "closing"
            ]
            backup_indices = [
                idx for idx, p in enumerate(_tp_pages)
                if isinstance(p, dict) and (
                    str(p.get("section") or "").strip().lower() == "backup"
                    or str(p.get("page_role") or "").strip().lower() == "backup"
                )
            ]
            if not closing_indices:
                add(
                    code="DOC_ENTERPRISE_CLOSING_SLIDE_ORDER",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=None,
                    block_id=None,
                    actual=f"theme_pack='{declared_tp}' active but no page_role='closing' brand closing slide declared",
                    expected="Enterprise 3-slide Theme Packs follow Cover -> Main -> Closing (page_role:'closing') -> Backup",
                    root_cause="Omitting the corporate brand closing slide drops the 3rd shell of the enterprise master.",
                    fix_hint="Insert a brand closing page (`page_role: 'closing', section: 'main'`) between the last Main slide and the first Backup slide.",
                    verify_cmd=default_verify,
                )
            elif backup_indices and closing_indices[0] > backup_indices[0]:
                add(
                    code="DOC_ENTERPRISE_CLOSING_SLIDE_ORDER",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=str(_tp_pages[closing_indices[0]].get("id") or ""),
                    block_id=None,
                    actual=f"Closing slide at index {closing_indices[0]} appears after first Backup slide at index {backup_indices[0]}",
                    expected="Cover -> Main -> Closing -> Backup (Closing slide separates Main presentation from Backup appendix)",
                    root_cause="Placing the closing slide after Backup breaks executive presentation flow when Backup slides are kept for Q&A.",
                    fix_hint="Move the `page_role: 'closing'` slide immediately after the last Main slide and before the first Backup slide.",
                    verify_cmd=default_verify,
                )

        stages_ms["author_semantics_ms"] = round((time.perf_counter() - t_sem) * 1000.0, 2)

        # 1e. Live preflight (layout overflow/overlap/body_underfill + per-page timing)
        if run_preflight:
            t_pf = time.perf_counter()
            try:
                from presentation_preflight import preflight_document
                try:
                    preflight_report = preflight_document(author, asset_root=asset_root, collect_all_errors=True)
                except Exception as tp_exc:
                    if "theme pack" in str(tp_exc).lower() and isinstance(author.get("brief"), dict) and author["brief"].get("theme_pack"):
                        import copy
                        add(
                            code="DOC_THEME_PACK_UNRESOLVED",
                            severity="P1_WARN",
                            category="color_skin",
                            page_id=None,
                            block_id=None,
                            actual=str(tp_exc),
                            expected="Declared brief.theme_pack resolvable in local enterprise-templates or file path",
                            root_cause="Declared corporate Theme Pack is not present in the local public runtime; falling back to default Classic layout preflight.",
                            fix_hint="Run inside the private corporate skill package or pass a local theme_pack.json path.",
                            verify_cmd=default_verify,
                        )
                        fallback_author = copy.deepcopy(author)
                        fallback_author["brief"].pop("theme_pack", None)
                        preflight_report = preflight_document(fallback_author, asset_root=asset_root, collect_all_errors=True)
                    else:
                        raise
                if not preflight_report.get("valid", True):
                    for err in preflight_report.get("errors") or []:
                        add(
                            code="DOC_LAYOUT_PREFLIGHT_ERROR",
                            severity="P0_BLOCKER",
                            category="layout_geometry",
                            page_id=str(err.get("page_id") or "") or None,
                            block_id=str(err.get("block") or err.get("block_id") or "") or None,
                            actual=str(err.get("error") or err.get("message") or err),
                            expected="Clean preflight with 0 overflow/overlap/schema errors",
                            root_cause="Deterministic layout preflight rejected page/block geometry or schema.",
                            fix_hint=str(err.get("fix_hint") or err.get("hint") or "Reduce text density, check block parameters via `discover`, and re-run `measure`."),
                            verify_cmd=default_verify,
                        )
                for pg in preflight_report.get("pages") or []:
                    pid = str(pg.get("page_id") or "")
                    if pg.get("valid") is False:
                        diag = pg.get("diagnostic") or {}
                        add(
                            code="DOC_PAGE_LAYOUT_INVALID",
                            severity="P0_BLOCKER",
                            category="layout_geometry",
                            page_id=pid,
                            block_id=None,
                            actual=str(diag.get("error") or diag.get("code") or "page preflight invalid"),
                            expected="Valid computed page layout without overflow/overlap",
                            root_cause="Page failed deterministic layout solver.",
                            fix_hint="Shorten items or split the slide into two pages.",
                            verify_cmd=default_verify,
                        )
                    for w in pg.get("warnings") or []:
                        wcode = str(w.get("code") or "") if isinstance(w, dict) else ""
                        if "underfill" in wcode or "void" in wcode or "crushed" in wcode:
                            # Tier 2 Advisory on crisp KPI+prose/single-visual slides; never coerce padding bloat
                            p_obj_w = next((p for p in (author.get("pages") or []) if str(p.get("id") or "") == pid), None)
                            p_blks_w = [
                                str(b.get("block") or "").removeprefix("ui.")
                                for b in ((p_obj_w or {}).get("blocks") or [])
                                if isinstance(b, dict) and str(b.get("block") or "").removeprefix("ui.") not in {"slide_header", "source_footer"}
                            ]
                            is_crisp_prose_or_single = (
                                set(p_blks_w).issubset({"kpi_strip", "callout_banner", "badge_row"})
                                or len(p_blks_w) <= 1
                            )
                            add(
                                code="DOC_BODY_UNDERFILL_OR_CRUSHED",
                                severity="P2_INFO" if is_crisp_prose_or_single else "P1_WARN",
                                category="layout_geometry",
                                page_id=pid,
                                block_id=None,
                                actual=wcode or str(w),
                                expected="Balanced vertical/horizontal body fill without top-crushed or void bands",
                                root_cause=str(w.get("message") or wcode) if isinstance(w, dict) else str(w),
                                fix_hint="Advisory: inspect visual rhythm; NEVER invent extra cards/steps just to fill whitespace.",
                                verify_cmd=default_verify,
                            )
                    # Batch 2 Void & Narrative Hierarchy Governance:
                    # 1. Flag excessive bottom empty void (tail >= 34%) on multi-block/split content slides.
                    # 2. Flag narrow small-data secondary context charts that should downgrade to compact evidence_table.
                    page_obj = next((p for p in (author.get("pages") or []) if str(p.get("id") or "") == pid), None)
                    p_intent = str((page_obj or {}).get("intent") or "").strip().lower()
                    p_role = str((page_obj or {}).get("page_role") or "").strip().lower()
                    p_blocks = (page_obj or {}).get("blocks") if isinstance(page_obj, dict) else None
                    if (isinstance(p_blocks, list) and p_intent not in {"cover", "ending", "closing", "divider"}
                            and p_role not in {"cover", "closing", "divider"}):
                        nodes_list = ((pg.get("layout") or {}).get("nodes") or [])
                        by_nid = {n.get("id"): n for n in nodes_list if isinstance(n, dict) and n.get("id")}
                        non_chrome = [
                            b for b in p_blocks
                            if isinstance(b, dict)
                            and str(b.get("block") or "").removeprefix("ui.") not in {"slide_header", "source_footer"}
                        ]
                        footer_blk = next(
                            (b for b in p_blocks if isinstance(b, dict)
                             and str(b.get("block") or "").removeprefix("ui.") == "source_footer"),
                            None,
                        )
                        if non_chrome and all(b.get("id") in by_nid for b in non_chrome):
                            body_top = min(float(by_nid[b["id"]]["frame"][1]) for b in non_chrome)
                            body_bottom = max(
                                float(by_nid[b["id"]]["frame"][1]) + float(by_nid[b["id"]]["frame"][3])
                                for b in non_chrome
                            )
                            footer_y = (
                                float(by_nid[footer_blk["id"]]["frame"][1])
                                if footer_blk and footer_blk.get("id") in by_nid else 692.0
                            )
                            avail_h = max(1.0, footer_y - body_top)
                            tail_ratio = max(0.0, footer_y - body_bottom) / avail_h
                            has_split = any(
                                b.get("block") == "split" or b.get("type") == "split" for b in non_chrome
                            )
                            wide_in_split = []
                            for b in non_chrome:
                                if b.get("block") == "split" or b.get("type") == "split":
                                    for ch in (b.get("items") or []):
                                        ck = str((ch or {}).get("block") or "").removeprefix("ui.") if isinstance(ch, dict) else ""
                                        if ck in {"interval_timeline", "status_track", "chevron_flow", "gantt_roadmap", "kpi_strip"}:
                                            wide_in_split.append(f"{ch.get('id') or ck}(ui.{ck})")
                            if tail_ratio >= 0.34 and (has_split or len(non_chrome) >= 2):
                                non_chrome_names = {str(b.get("block") or "").removeprefix("ui.") for b in non_chrome}
                                is_crisp_bg = (not has_split) and non_chrome_names.issubset({"kpi_strip", "callout_banner", "badge_row"})
                                hint = (
                                    f"Wide horizontal visual(s) {', '.join(wide_in_split)} sit inside a horizontal split leaving {tail_ratio*100:.0f}% bottom void; "
                                    "move them into a full-width top/bottom band (T or inverted-T via nested stack+split) to eliminate dead space. "
                                    "NEVER invent or pad extra steps/cards just to fill bottom whitespace."
                                    if wide_in_split else
                                    f"Slide body leaves {tail_ratio*100:.0f}% unused bottom void above footer; switch to stacked/T/inverted-T bands, rebalance ratios, or reconsider whether a table/chart fits better. "
                                    "NEVER invent or pad extra steps/cards just to fill bottom whitespace."
                                )
                                add(
                                    code="DOC_EXCESSIVE_BOTTOM_VOID",
                                    severity="P2_INFO" if is_crisp_bg else "P1_WARN",
                                    category="layout_geometry",
                                    page_id=pid,
                                    block_id=non_chrome[0].get("id"),
                                    actual=f"bottom_void_tail={tail_ratio:.2f} ({tail_ratio*100:.0f}% of body height)",
                                    expected="bottom_void_tail < 0.34 on multi-block/split slides",
                                    root_cause="Horizontal split or unbalanced component heights left a large dead bottom band.",
                                    fix_hint=hint,
                                    verify_cmd=default_verify,
                                )
                        # Check secondary small-data context charts trapped in narrow supporting slots
                        def _walk_ctx_charts(node_item):
                            if not isinstance(node_item, dict):
                                return
                            bk = str(node_item.get("block") or "").removeprefix("ui.")
                            if bk == "ft_chart" and node_item.get("focus_role") == "context":
                                cid = node_item.get("id")
                                cframe = (by_nid.get(cid) or {}).get("frame")
                                data = node_item.get("data") if isinstance(node_item.get("data"), dict) else {}
                                n_pts = None
                                for k_pts in ("categories", "items", "points", "rows", "steps"):
                                    if isinstance(data.get(k_pts), list) and data[k_pts]:
                                        n_pts = len(data[k_pts])
                                        break
                                if cframe and float(cframe[2]) <= 480.0 and n_pts is not None and n_pts <= 4:
                                    add(
                                        code="DOC_SECONDARY_CHART_DOWNGRADE_TABLE",
                                        severity="P1_WARN",
                                        category="visual_selection",
                                        page_id=pid,
                                        block_id=str(cid or ""),
                                        actual=f"context ft_chart in narrow {float(cframe[2]):.0f}px slot with only {n_pts} records",
                                        expected="Small supporting datasets (<=4 records) in narrow context slots use compact ui.evidence_table",
                                        root_cause="A small secondary dataset rendered as a narrow chart wastes plot chrome and shrinks the focal visual.",
                                        fix_hint="Downgrade this secondary context chart to a compact ui.evidence_table preserving all exact numbers and units.",
                                        verify_cmd=default_verify,
                                    )
                            for ch in (node_item.get("items") or []):
                                _walk_ctx_charts(ch)
                        for b in p_blocks:
                            _walk_ctx_charts(b)

                        # Check qualitative logic topologies stuffed with pure numeric/financial arithmetic
                        _NUM_TOPO_BLOCKS = {
                            "step_sequence", "as_is_to_be", "chevron_flow", "card_grid", "fork_paths", "pyramid_tiers",
                        }
                        _ARITH_RE = re.compile(
                            r"(?:[+\-−±×÷=→]|->)\s*\d|\d[\d,\.]*\s*(?:万|亿|千|元|%|pp|点|席位|人天|天/月|USD|RMB|¥|\$)",
                            re.IGNORECASE,
                        )
                        _LEDGER_OP_RE = re.compile(r"(?:[+\-−×÷=]\s*\d|摊算|测算表|拆算|拆账|单价|小计|合计|差额|净省|年费)")
                        _FIN_RE = re.compile(r"(?:摊算|拆算|拆账|净省|年费|单价|差额|合计|小计|报价)")

                        def _walk_num_topos(node_item):
                            if not isinstance(node_item, dict):
                                return
                            bk = str(node_item.get("block") or "").strip().removeprefix("ui.")
                            if bk in _NUM_TOPO_BLOCKS:
                                raw_entries = []
                                if bk in {"step_sequence", "chevron_flow"}:
                                    raw_entries = list(node_item.get("steps") or node_item.get("stages") or [])
                                elif bk == "card_grid":
                                    raw_entries = list(node_item.get("cards") or [])
                                elif bk == "pyramid_tiers":
                                    raw_entries = list(node_item.get("tiers") or [])
                                elif bk == "fork_paths":
                                    raw_entries = list(node_item.get("paths") or [])
                                elif bk == "as_is_to_be":
                                    for side_k in ("as_is", "to_be"):
                                        sv = node_item.get(side_k)
                                        if isinstance(sv, dict):
                                            raw_entries.append(sv)
                                    raw_entries.extend(list(node_item.get("rows") or node_item.get("dimensions") or node_item.get("steps") or []))
                                if len(raw_entries) >= 2:
                                    entry_texts = [json.dumps(e, ensure_ascii=False) for e in raw_entries]
                                    arith_hits = [len(_ARITH_RE.findall(t)) for t in entry_texts]
                                    ledger_hits = sum(len(_LEDGER_OP_RE.findall(t)) for t in entry_texts)
                                    heavy_items = sum(1 for c in arith_hits if c >= 3)
                                    total_hits = sum(arith_hits)
                                    full_txt = " ".join(entry_texts)
                                    has_fin = bool(_FIN_RE.search(full_txt))
                                    has_bridge = bool(re.search(r"(?:-\s*\d|−\s*\d|净省|差额|合计|小计)", full_txt))
                                    if (
                                        (bk in {"step_sequence", "chevron_flow", "card_grid"} and heavy_items >= 3 and (heavy_items / len(raw_entries)) >= 0.65 and ledger_hits >= 3)
                                        or (has_fin and has_bridge and ledger_hits >= 4 and total_hits >= 6)
                                    ):
                                        rec_carrier = (
                                            "ui.budget_bridge (waterfall) + ui.evidence_table"
                                            if has_bridge else "ui.kpi_strip + ui.evidence_table or ui.ft_chart"
                                        )
                                        add(
                                            code="DOC_NUMERIC_TOPOLOGY_MISUSE",
                                            severity="P1_WARN",
                                            category="visual_selection",
                                            page_id=pid,
                                            block_id=str(node_item.get("id") or bk),
                                            actual=f"ui.{bk} contains {total_hits} numeric/arithmetic expressions across {heavy_items}/{len(raw_entries)} nodes",
                                            expected="Diagrams carry logic/structure/flow; pure numeric calculations, fee bridges, and multi-column numbers use tables or charts (Anti-Diagram Test)",
                                            root_cause="A qualitative logic topology was used to wrap numeric arithmetic or tabular figures, reducing scannability versus a native table or waterfall/bar chart.",
                                            fix_hint=f"Apply the Anti-Diagram Test: replace ui.{bk} with {rec_carrier} so exact numbers align cleanly and deltas read at a glance.",
                                            verify_cmd=default_verify,
                                        )
                            for ch in (node_item.get("items") or []):
                                _walk_num_topos(ch)

                        for b in p_blocks:
                            _walk_num_topos(b)
            except Exception as exc:
                add(
                    code="DOC_PREFLIGHT_EXCEPTION",
                    severity="P0_BLOCKER",
                    category="performance_profile",
                    page_id=None,
                    block_id=None,
                    actual=f"{type(exc).__name__}: {exc}",
                    expected="Preflight completes without unhandled exceptions",
                    root_cause="Engine raised an exception during preflight.",
                    fix_hint="Inspect the reported message/page in author.json and fix malformed block/SVG parameters.",
                    verify_cmd=default_verify,
                )
            stages_ms["preflight_ms"] = round((time.perf_counter() - t_pf) * 1000.0, 2)

    # Avoid using a longer pathname in the author estimate as proof of excess slide text.
    if not targets["pptx"] and copy_report:
        measured = set()
        for pg in (preflight_report or {}).get("pages", []):
            observed = pg.get("audience_observations") or {}
            if observed.get("stage") == "rendered_svg":
                measured.add(pg["page_id"])
                findings.extend(_audience_findings(observed, for_audience=for_audience, verify_cmd=default_verify))
        for pg in copy_report["pages"]:
            if pg["page_id"] not in measured and (pg["exceeds_user_200_limit"] or pg["status"] == "over"):
                add(code="DOC_COPY_ESTIMATE_OVER_LIMIT", severity="P1_WARN", category="typography_richtext",
                    page_id=str(pg["page_id"]), block_id=None, actual=pg["author_estimated_chars"],
                    expected="Verify rendered copy against the active language budget",
                    root_cause="Only an author estimate is available.",
                    fix_hint="Run measure or inspect an actual PPTX before reducing copy.", verify_cmd=default_verify)

    # ── Stage 2, 3, 5: Real PPTX OOXML inspection
    ooxml_stats: dict[str, Any] | None = None
    if targets["pptx"]:
        t_ox = time.perf_counter()
        ox_findings, ooxml_stats = _inspect_pptx_ooxml(
            targets["pptx"],
            allowed_hexes,
            expected_body_pt=14.0,
            expected_lang=deck_lang,
            author_text_concat="\n".join(author_texts),
            has_theme_pack=has_theme_pack, author=author, for_audience=for_audience,
            radius_check=radius_check,
            text_check=text_check,
        )
        findings.extend(ox_findings)
        stages_ms["ooxml_scan_ms"] = round((time.perf_counter() - t_ox) * 1000.0, 2)
    for key, check in (("route_radius", radius_check), ("route_text_clearance", text_check)):
        if check is None:
            continue
        if ooxml_stats is None:
            ooxml_stats = {}
        result, issues = check.finish(targets["pptx"], ooxml_stats.get("audience_observations"))
        ooxml_stats[key] = result
        findings.extend(issues)

    # ── Stage 6b: Deterministic source grounding (when --sources available)
    grounding_summary: dict[str, Any] | None = None
    if targets["sources"] and author_texts:
        t_src = time.perf_counter()
        try:
            prose_mod = _import_shared("prose_lint")
            ef_mod = _import_shared("evidence_fidelity")
            src_texts = prose_mod._load_source_texts(targets["sources"])
            if src_texts:
                grounding_summary = ef_mod.check_source_grounding_deterministic(src_texts, "\n".join(author_texts))
                for cf in grounding_summary.get("cfqa_findings") or []:
                    add(
                        code=f"DOC_SOURCE_{str(cf.get('error_type') or 'MISMATCH').upper()}",
                        severity="P0_BLOCKER" if cf.get("severity") == "P0" else "P1_WARN",
                        category="fact_evidence_fidelity",
                        page_id=None,
                        block_id=None,
                        actual=cf.get("error_type"),
                        expected="All years, org scopes, and undisclosed boundaries match source materials",
                        root_cause=str(cf.get("summary") or ""),
                        fix_hint="Cross-check the cited year/scope against source files and correct or state explicit boundaries.",
                        verify_cmd=default_verify,
                    )
        except Exception as exc:
            add(
                code="DOC_SOURCE_CHECK_ERROR",
                severity="P1_WARN",
                category="performance_profile",
                page_id=None,
                block_id=None,
                actual=str(exc),
                expected="Deterministic source grounding runs cleanly",
                root_cause="Error while reading source files for grounding check.",
                fix_hint="Ensure source files are readable UTF-8 text/Markdown/JSON/CSV.",
                verify_cmd=default_verify,
            )
        stages_ms["source_grounding_ms"] = round((time.perf_counter() - t_src) * 1000.0, 2)

    # ── Stage 6B (M2): Typed SourceLedger L3 Unverified Guard, Revise Conservation Diff, Unknown Block Keys, Register Syntax
    register_syntax_summary: dict[str, Any] | None = None
    revise_diff_summary: dict[str, Any] | None = None
    if isinstance(author, dict):
        # 6B-1: Strict Block Schema unknown-key check (catch silent dropped keys)
        try:
            from presentation_ui_blocks import validate_block_unknown_keys
            def _walk_unknown_keys(node_it: Any, pid_k: str) -> None:
                if isinstance(node_it, dict):
                    for unk in validate_block_unknown_keys(node_it):
                        sug = f" Did you mean {unk['suggestion']!r}?" if unk.get("suggestion") else ""
                        add(
                            code="DOC_UNKNOWN_BLOCK_KEY",
                            severity="P1_WARN",
                            category="layout_geometry",
                            page_id=pid_k,
                            block_id=str(unk.get("block_id") or "") or None,
                            actual=f"{unk['block']}.{unk['key']}",
                            expected="Only declared schema keys on UI blocks (zero silent dropped parameters)",
                            root_cause=f"Key {unk['key']!r} is not recognized by {unk['block']} and would be silently ignored.{sug}",
                            fix_hint=f"Remove or rename {unk['key']!r} using `ui-blocks {unk['block'].removeprefix('ui.')}`.",
                            verify_cmd=default_verify,
                        )
                    for child_k in ("items", "children"):
                        if isinstance(node_it.get(child_k), list):
                            for ch in node_it[child_k]:
                                _walk_unknown_keys(ch, pid_k)
            for pg in author.get("pages") or []:
                if isinstance(pg, dict):
                    pid_k = str(pg.get("id") or "")
                    for blk in pg.get("blocks") or []:
                        _walk_unknown_keys(blk, pid_k)
        except Exception:
            pass

        # 6B-2: Typed SourceLedger (L1-L4) unverified L3 guard (both declared sources & L3 ASR input files)
        sources_list = author.get("sources") if isinstance(author.get("sources"), list) else []
        unverified_l3_ids = {
            str(s.get("id"))
            for s in sources_list
            if isinstance(s, dict)
            and str(s.get("trust_tier") or "").strip().upper() == "L3"
            and not bool(s.get("verified_by_user"))
        }
        if unverified_l3_ids:
            for fid, fobj in (author.get("facts") or {}).items():
                if not isinstance(fobj, dict):
                    continue
                sref = fobj.get("source_ref")
                sid = sref.get("id") if isinstance(sref, dict) else (str(sref).split("#", 1)[0] if isinstance(sref, str) else None)
                if sid in unverified_l3_ids:
                    add(
                        code="DOC_UNVERIFIED_L3_SOURCE_FACT",
                        severity="P0_BLOCKER",
                        category="fact_evidence_fidelity",
                        page_id=None,
                        block_id=f"facts.{fid}",
                        actual=f"facts.{fid} cites unverified L3 source {sid!r}",
                        expected="Only L1/L2 or explicitly user-verified sources may drive facts and slide metrics",
                        root_cause="Unverified L3 weak source (e.g. ASR transcript) cannot enter slide metrics or derived indicators.",
                        fix_hint=f"Re-ground facts.{fid} to an L1/L2 source, remove it, or record verified_by_user=true after explicit user confirmation.",
                        verify_cmd=default_verify,
                    )

        # Also scan targets['sources'] files for L3-only uncorroborated numbers leaked onto slides
        if targets["sources"]:
            try:
                _l3_file_re = re.compile(r"(?:^|[\\/])l3[_\-.]|asr|转写|妙记", re.IGNORECASE)
                _l3_marker_re = re.compile(r"trust_tier[\"'\s:]+L3|AI\s*(?:自动)?转写|AI\s*生成.*不准确|ASR", re.IGNORECASE)
                _sig_num_re = re.compile(r"(?<![A-Za-z0-9.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|\b\d{4,}(?:\.\d+)?\b")
                l12_nums: set[str] = set()
                l3_nums: set[str] = set()
                for sp in targets["sources"]:
                    try:
                        raw_txt = sp.read_text(encoding="utf-8-sig", errors="replace")
                    except OSError:
                        continue
                    is_l3 = bool(_l3_file_re.search(str(sp)) or _l3_marker_re.search(raw_txt[:1200]))
                    nums = {m.group(0).replace(",", "") for m in _sig_num_re.finditer(raw_txt)}
                    # Exclude 4-digit calendar years (1990-2040)
                    nums = {n for n in nums if not (n.isdigit() and 1990 <= int(n) <= 2040)}
                    if is_l3:
                        l3_nums |= nums
                    else:
                        l12_nums |= nums
                l3_only_nums = l3_nums - l12_nums
                if l3_only_nums:
                    visible_blob = "\n".join(author_texts)
                    visible_nums = {m.group(0).replace(",", "") for m in _sig_num_re.finditer(visible_blob)}
                    leaked_l3 = sorted(l3_only_nums & visible_nums)
                    if leaked_l3:
                        add(
                            code="DOC_UNVERIFIED_L3_SOURCE_FACT",
                            severity="P0_BLOCKER",
                            category="fact_evidence_fidelity",
                            page_id=None,
                            block_id=None,
                            actual=f"Unverified L3-only number(s) found on slides: {leaked_l3}",
                            expected="Zero uncorroborated L3/ASR-only numbers promoted onto audience slides",
                            root_cause="A numeric figure appearing ONLY in an L3 weak source (not in L1/L2) was promoted into slide copy.",
                            fix_hint=f"Remove unverified L3-only figure(s) {leaked_l3} and use L1/L2 authoritative counts instead.",
                            verify_cmd=default_verify,
                        )
            except Exception:
                pass

        # 6B-3: Incremental revise conservation diff (--prev-author or brief.prev_author)
        eff_prev = prev_author_path
        if eff_prev is None and isinstance(brief, dict) and isinstance(brief.get("prev_author"), str) and brief["prev_author"].strip():
            cand_prev = Path(brief["prev_author"].strip())
            if not cand_prev.is_absolute() and targets["author"]:
                cand_prev = (targets["author"].parent / cand_prev).resolve()
            if cand_prev.is_file():
                eff_prev = cand_prev
        if eff_prev is not None and Path(eff_prev).is_file():
            try:
                prev_doc = json.loads(Path(eff_prev).read_text(encoding="utf-8-sig"))
                prev_texts: list[str] = []
                for p_old in prev_doc.get("pages") or []:
                    if isinstance(p_old, dict):
                        prev_texts.append(_collect_page_visible_text(p_old))
                _cons_re = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?(?:\s*(?:%|pp|万|亿|元|点|人|席|台|家))?")
                _hex_color_re = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
                def _extract_sig_nums(chunks: list[str]) -> set[str]:
                    out_n: set[str] = set()
                    for ch in chunks:
                        cleaned_ch = _hex_color_re.sub(" ", ch)
                        for m in _cons_re.finditer(cleaned_ch):
                            raw_tok = re.sub(r"\s+", "", m.group(0))
                            num_part = re.match(r"[\d,\.]+", raw_tok).group(0).replace(",", "")
                            # Conserve formatted/multi-digit numbers (>=10) or any figure carrying a unit/percent
                            has_unit = len(raw_tok) > len(re.match(r"[\d,\.]+", raw_tok).group(0))
                            try:
                                fval = float(num_part)
                            except ValueError:
                                continue
                            if (fval.is_integer() and 1990 <= int(fval) <= 2040 and not has_unit):
                                continue
                            if has_unit or fval >= 100 or "." in num_part:
                                out_n.add(num_part)
                    return out_n
                old_nums = _extract_sig_nums(prev_texts)
                new_nums = _extract_sig_nums(author_texts)
                allowed_drops = {
                    str(x).replace(",", "").strip()
                    for x in (brief.get("allowed_drops") or [])
                    if isinstance(brief, dict) and str(x).strip()
                }
                dropped = sorted((old_nums - new_nums) - allowed_drops)
                revise_diff_summary = {
                    "prev_author": str(eff_prev),
                    "prev_fact_count": len(old_nums),
                    "conserved_count": len(old_nums - set(dropped)),
                    "dropped_figures": dropped,
                    "passed": len(dropped) == 0,
                }
                if dropped:
                    add(
                        code="DOC_REVISE_FACT_DROPPED",
                        severity="P0_BLOCKER",
                        category="fact_evidence_fidelity",
                        page_id=None,
                        block_id=None,
                        actual=f"Dropped {len(dropped)} confirmed numeric figure(s) from prev_author: {dropped[:12]}",
                        expected="100% conservation of confirmed quantitative facts during incremental revise",
                        root_cause="Incremental revision silently dropped previously confirmed figures instead of preserving them.",
                        fix_hint=f"Restore dropped confirmed figure(s) {dropped[:8]} or register intentional removals in brief.allowed_drops.",
                        verify_cmd=default_verify,
                    )
            except Exception as exc:
                revise_diff_summary = {"prev_author": str(eff_prev), "error": str(exc), "passed": False}

        # 6B-3b: Phase-0 BD Intake Gate (fresh multi-slide decks from raw sources should not bypass BD)
        all_pages = [p for p in (author.get("pages") or []) if isinstance(p, dict)]
        bd_bypass = str(brief.get("bd_bypass_reason") or "").strip() if isinstance(brief, dict) else ""
        if eff_prev is None and len(all_pages) >= 3 and targets.get("sources") and not bd_bypass:
            search_roots: list[Path] = []
            if work_dir and Path(work_dir).is_dir():
                search_roots.append(Path(work_dir))
            if targets.get("author"):
                ap_parent = Path(targets["author"]).resolve().parent
                search_roots.extend([ap_parent, ap_parent.parent])
            bd_artifact_found = False
            for root_dir in search_roots:
                if not root_dir.is_dir():
                    continue
                for fname in ("bd-brief.json", "storyline.json", "bd_brief.json"):
                    if (root_dir / fname).is_file() or (root_dir / "_htr" / fname).is_file():
                        bd_artifact_found = True
                        break
                if bd_artifact_found:
                    break
            if not bd_artifact_found:
                add(
                    code="DOC_BD_INTAKE_BYPASSED",
                    severity="P1_WARN",
                    category="fact_evidence_fidelity",
                    page_id=None,
                    block_id=None,
                    actual="No bd-brief.json or storyline.json found alongside fresh multi-slide deck",
                    expected="Fresh decks from raw sources pass through Phase-0 BD 6-axis intake (`bd_cli.py check -> to-storyline`) or declare brief.bd_bypass_reason",
                    root_cause="Author jumped directly from raw input files to author.json without running Phase-0 Business Discovery (jurisdiction, stasis/counterfactual, warrant-evidence diff, source independence, opaque-term repair).",
                    fix_hint="Run `bd_cli.py check --input bd-brief.json` and `to-storyline --plan-md 汇报方案.md` first (or set brief.bd_bypass_reason for pure translation/locked-outline tasks).",
                    verify_cmd=default_verify,
                )

        # 6B-3c: Deterministic Table Ratio Direction & Reverse-Denominator Gate
        for pg in all_pages:
            pid_tr = str(pg.get("id") or "")
            for blk in _walk_blocks(pg):
                bt_tr = str(blk.get("block") or "").removeprefix("ui.")
                if bt_tr not in {"evidence_table", "stage_table_with_rules", "decision_matrix"}:
                    continue
                t_cols = blk.get("columns") if isinstance(blk.get("columns"), list) else []
                t_rows = blk.get("rows") if isinstance(blk.get("rows"), list) else []
                for issue in _check_table_ratio_direction(t_cols, t_rows):
                    add(
                        code="DOC_TABLE_RATIO_DIRECTION_MISMATCH",
                        severity="P0_BLOCKER",
                        category="fact_evidence_fidelity",
                        page_id=pid_tr,
                        block_id=str(blk.get("id") or ""),
                        actual=f"Row {issue['row'] + 1} says '{issue['stated']}' for {issue['value']:g} vs baseline {issue['base']:g} ({issue['reason']})",
                        expected=f"Consistent denominator & direction vs baseline: {issue['expected_pct']:.1f}%",
                        root_cause="Table comparison percentage inverted its denominator (dividing by peer instead of baseline) or flipped higher/lower direction.",
                        fix_hint=f"Replace '{issue['stated']}' with '+{issue['expected_pct']:.1f}% vs baseline' (or state explicitly that baseline is X% lower than this peer).",
                        verify_cmd=default_verify,
                    )

        # 6B-3d: Five-Axis Semiotic Ink-Weight Guard (Tufte/Moody v3: forbid stacking heavy monumental blocks with boxed strips)
        _HEAVY_MONUMENTAL = {"house_pillars", "architecture_frame", "porter_value_chain", "executive_dashboard", "spatial_zone_canvas"}
        _BOXED_COMPANIONS = {"custom_svg", "step_sequence", "card_grid", "kpi_strip", "house_pillars", "architecture_frame"}
        for pg in all_pages:
            pid_hw = str(pg.get("id") or "")
            pblocks = _walk_blocks(pg)
            btypes = [str(b.get("block") or "").removeprefix("ui.") for b in pblocks]
            heavy_hits = [bt for bt in btypes if bt in _HEAVY_MONUMENTAL]
            if len(heavy_hits) >= 2:
                add(
                    code="DOC_HEAVY_DIAGRAM_STACKING",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=pid_hw,
                    block_id=None,
                    actual=f"Multiple heavy monumental blocks on one slide: {heavy_hits}",
                    expected="At most 1 heavy monumental diagram per slide (Tufte/Moody Ink Weight Budget v3)",
                    root_cause="Stacking multiple monumental blocks destroys Data-Ink Ratio and visual hierarchy.",
                    fix_hint="Split across slides or downgrade operational lists to ui.evidence_table / ui.business_capability_map.",
                    verify_cmd=default_verify,
                )
            elif len(heavy_hits) == 1:
                others = [bt for bt in btypes if bt != heavy_hits[0] and bt in _BOXED_COMPANIONS]
                if others:
                    add(
                        code="DOC_HEAVY_DIAGRAM_STACKING",
                        severity="P1_WARN",
                        category="layout_geometry",
                        page_id=pid_hw,
                        block_id=None,
                        actual=f"Heavy block '{heavy_hits[0]}' stacked with boxed companion(s) {others}",
                        expected="Heavy architectural block stands alone or pairs only with airy light tracks (e.g. dot-and-line ui.interval_timeline)",
                        root_cause="Boxes-on-boxes visual obesity: stacking boxed headers/strips over heavy architectural blocks overwhelms data-ink ratio.",
                        fix_hint="Replace boxed top progression with light dot-and-line ui.interval_timeline, and downgrade operational scope lists from house_pillars to ui.evidence_table or ui.business_capability_map.",
                        verify_cmd=default_verify,
                    )

        # 6B-3c (HTR v1.2): Eye-Tracking Hygiene Gates — Callout Misuse & Prompt-Echo Meta Parentheticals
        _ORDINAL_HDR_RE = re.compile(r"^\s*(?:[一二三四五六七八九十]+、|[0-9]+[\.、])")
        _META_PAREN_RE = re.compile(
            r"[（(]\s*(?:[^）)]{0,18}?(?:脱敏|实损金额|窃密规模|参照.{0,12}样式|即查即用|示例样表|内部样表|虚拟示范|AI\s*生成|未实拍)[^）)]{0,12}?)\s*[）)]"
            r"|^\s*脱敏样本\s*[·:：\-]",
            re.IGNORECASE,
        )
        for pg_et in all_pages:
            pid_et = str(pg_et.get("id") or "")
            if str(pg_et.get("page_role") or pg_et.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                continue
            def _walk_eye_tracking(node_et: Any) -> None:
                if isinstance(node_et, dict):
                    b_et = str(node_et.get("block") or "").strip().removeprefix("ui.")
                    bid_et = str(node_et.get("id") or "") or None
                    # Gate A: callout_banner misused for multi-bullet lists or sibling ordinal sections
                    if b_et == "callout_banner":
                        cb_lbl = str(node_et.get("label") or "").strip()
                        cb_txt = str(node_et.get("text") or "").strip()
                        if not cb_txt and isinstance(node_et.get("runs"), list):
                            cb_txt = "".join(str(r.get("text") or "") for r in node_et["runs"] if isinstance(r, dict))
                        nl_lines = [ln.strip() for ln in cb_txt.splitlines() if ln.strip()]
                        bullet_lines = [ln for ln in nl_lines if re.match(r"^(?:[•·\-\*]|0?[1-9][\.\s、）)])", ln)]
                        if _ORDINAL_HDR_RE.match(cb_lbl):
                            add(
                                code="DOC_CALLOUT_MISUSED_FOR_LIST",
                                severity="P1_WARN",
                                category="layout_geometry",
                                page_id=pid_et,
                                block_id=bid_et,
                                actual=f"callout_banner carries sibling ordinal heading {cb_lbl[:28]!r}",
                                expected="Sibling ordinal headings (一、/二、/三、) must share the same left spine via ui.section_band",
                                root_cause="Putting an ordinal section inside an indented callout_banner breaks F-pattern left-spine scanning so readers skip the emphasized item.",
                                fix_hint="Replace callout_banner with ui.section_band (title flush left, tinted band below title).",
                                verify_cmd=default_verify,
                            )
                        elif len(bullet_lines) >= 2 or len(nl_lines) >= 3:
                            add(
                                code="DOC_CALLOUT_MISUSED_FOR_LIST",
                                severity="P1_WARN",
                                category="layout_geometry",
                                page_id=pid_et,
                                block_id=bid_et,
                                actual=f"callout_banner holds {len(nl_lines)} lines ({len(bullet_lines)} list items)",
                                expected="callout_banner is limited to 1-2 sentence single takeaways; multi-item lists use ui.structured_list_card",
                                root_cause="Multi-bullet lists inside callout_banner flatten micro-hierarchy and waste left icon gutter.",
                                fix_hint="Switch to ui.structured_list_card with numbered badges, bold lead-ins, and hairline dividers.",
                                verify_cmd=default_verify,
                            )
                    # Gate B: prompt-echo / internal-meta parentheticals in visible executive headings
                    hdr_fields: list[tuple[str, str]] = []
                    if b_et == "slide_header":
                        hdr_fields.extend([("title", str(node_et.get("title") or "")), ("takeaway", str(node_et.get("takeaway") or ""))])
                    elif b_et in {"section_band", "structured_list_card", "card_grid", "image_card", "image_gallery", "paired_evidence_card"}:
                        hdr_fields.extend([("title", str(node_et.get("title") or "")), ("heading", str(node_et.get("heading") or ""))])
                        if b_et == "paired_evidence_card" and isinstance(node_et.get("items"), list):
                            for pi, pit in enumerate(node_et["items"]):
                                if isinstance(pit, dict):
                                    hdr_fields.append((f"items[{pi}].title", str(pit.get("title") or "")))
                    elif b_et == "callout_banner":
                        hdr_fields.append(("label", str(node_et.get("label") or "")))
                    for fk, fv in hdr_fields:
                        if not fv.strip():
                            continue
                        m_mp = _META_PAREN_RE.search(fv)
                        if m_mp:
                            add(
                                code="DOC_HEADING_META_PARENTHETICAL",
                                severity="P1_WARN",
                                category="typography_richtext",
                                page_id=pid_et,
                                block_id=bid_et,
                                actual=f"{fk} contains meta/prompt-echo annotation {m_mp.group(0)!r}",
                                expected="Clean executive headings without prompt-echo or desensitization meta-parentheticals (move caveats to source_footer)",
                                root_cause="Internal prompting notes or desensitization tags leaked into audience-facing headings.",
                                fix_hint=f"Strip {m_mp.group(0)!r} from {fk}; keep desensitization/source disclosures strictly in source_footer.",
                                verify_cmd=default_verify,
                            )
                    for ck in ("items", "children"):
                        if isinstance(node_et.get(ck), list):
                            for ch in node_et[ck]:
                                _walk_eye_tracking(ch)
            for blk_et in pg_et.get("blocks") or []:
                _walk_eye_tracking(blk_et)

        # Gate C: Anti-"Design-for-Design's-Sake" Decorative Callout Overuse
        # Flags subordinate note/boundary/source callouts dressed up with decorative icons or loud accent rails,
        # and flags decks stamping decorative accented/icon callout banners onto >= 3 slides.
        _SUBORD_NOTE_RE = re.compile(r"(?:边界|说明|口径|备注|来源|联动|延伸|路径|提示|分工|注意|附注)")
        _loud_callout_pages: list[str] = []
        for pg_co in all_pages:
            pid_co = str(pg_co.get("id") or "")
            if str(pg_co.get("page_role") or pg_co.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                continue
            page_has_loud = False
            for blk_co in _walk_blocks(pg_co):
                if str(blk_co.get("block") or "").removeprefix("ui.") != "callout_banner":
                    continue
                co_tone = str(blk_co.get("tone") or "").strip().lower()
                co_acc = str(blk_co.get("accent_color") or "").strip().lower()
                co_icon = str(blk_co.get("icon") or "").strip()
                co_lbl = str(blk_co.get("label") or "").strip()
                is_loud = (co_tone in {"accent", "focus", "highlight"} or co_acc in {"secondary", "#0077c8"}) or bool(co_icon)
                if is_loud:
                    page_has_loud = True
                    if co_icon and _SUBORD_NOTE_RE.search(co_lbl):
                        add(
                            code="DOC_DECORATIVE_CALLOUT_OVERUSE",
                            severity="P1_WARN",
                            category="color_skin",
                            page_id=pid_co,
                            block_id=str(blk_co.get("id") or "callout_banner"),
                            actual=f"Subordinate note/boundary callout {co_lbl!r} uses decorative icon={co_icon!r} / loud accent",
                            expected="Subordinate boundary, source, or explanatory strips should use restrained neutral callout_banner (no decorative checkmark icon, no loud accent rail)",
                            root_cause="Applying decorative icons or loud accent rails to ordinary explanatory notes creates 'design-for-design's-sake' visual noise.",
                            fix_hint="Remove `icon` and keep `tone: 'neutral'` (default calm slate border) for subordinate explanation/boundary boxes.",
                            verify_cmd=default_verify,
                        )
            if page_has_loud and pid_co:
                _loud_callout_pages.append(pid_co)
        if len(_loud_callout_pages) >= 3:
            add(
                code="DOC_DECORATIVE_CALLOUT_OVERUSE",
                severity="P1_WARN",
                category="color_skin",
                page_id=None,
                block_id=None,
                actual=f"{len(_loud_callout_pages)} slides use decorative icon or loud accented callout_banner: {_loud_callout_pages}",
                expected="Reserve loud accented/icon callout banners for <= 2 genuine focal verdicts; use calm neutral strips elsewhere",
                root_cause="Repeating accented/icon callout boxes across slides turns emphasis into visual clutter ('为设计而设计').",
                fix_hint="Strip decorative `icon` and loud accent styling from secondary notes so only genuine focal callouts stand out.",
                verify_cmd=default_verify,
            )

        # Gate D: High-Schooler Plain-Language Readability Gate (`DOC_AUDIENCE_JARGON_OPAQUE`)
        # For non-IT/general-leadership Chinese decks, flag opaque IT-governance/consulting jargon that
        # non-technical readers (or a high-schooler) cannot immediately understand without plain-Chinese translation.
        _aud_str = str(brief.get("audience") or "").strip() if isinstance(brief, dict) else ""
        _is_tech_audience = bool(re.search(r"(?:架构师|研发|工程|CTO|CIO|开发团队|运维|安全团队|算法|技术总监|技术委员会|IT\s*部|信息安全部)", _aud_str, re.IGNORECASE))
        _preserved_jargon = {str(x).strip().lower() for x in ((brief.get("preserved_terms") if isinstance(brief, dict) else None) or []) if str(x).strip()}
        if deck_lang == "zh" and _aud_str and not _is_tech_audience:
            _OPAQUE_JARGON_RULES: list[tuple[str, re.Pattern[str], str]] = [
                ("受控平台/受控域", re.compile(r"受控(?:平台|飞书域?|环境|统一入口|办公|治理)"), "改为「公司内部飞书 / 公司内网办公环境（数据不出公司内网）」"),
                ("范式", re.compile(r"(?:成熟|落地|交互|成功)?范式(?:复用)?"), "改为「成熟做法 / 成功模式」"),
                ("同源联动", re.compile(r"同源(?:联动|生成|推送)"), "改为「一处更新、两头同步」"),
                ("权威/制度信源", re.compile(r"(?:唯一|权威|制度|助手)信源|信源口径"), "改为「统一标准依据 / 资料来源说明」"),
                ("锚定", re.compile(r"锚定"), "改为「紧扣 / 以……为依据」"),
                ("脱敏", re.compile(r"脱敏(?:示例|实测|任务|设计|样本|处理)|界面已脱敏|规范脱敏"), "改为「模拟示例 / 模拟数据 / 已隐去真实姓名与支部名」"),
                ("HTML", re.compile(r"\bHTML\b", re.IGNORECASE), "改为「网页版」"),
                ("WBS", re.compile(r"\bWBS\b", re.IGNORECASE), "改为「任务进度明细」"),
                ("敏数", re.compile(r"敏数"), "改为「敏感数据」"),
                ("非密", re.compile(r"非密"), "改为「不涉密」"),
                ("信息治理边界", re.compile(r"(?:信息)?治理边界"), "改为「公司信息安全规定 / 职责范围」"),
            ]
            for pg_j in all_pages:
                pid_j = str(pg_j.get("id") or "")
                if str(pg_j.get("page_role") or pg_j.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                    continue
                vis_str = _collect_page_visible_text({
                    "blocks": [
                        blk_j for blk_j in (pg_j.get("blocks") or [])
                        if isinstance(blk_j, dict) and str(blk_j.get("block") or "").removeprefix("ui.") != "source_footer"
                    ]
                })
                hits_j: list[tuple[str, str]] = []
                for lbl_j, pat_j, hint_j in _OPAQUE_JARGON_RULES:
                    m_j = pat_j.search(vis_str)
                    if m_j and m_j.group(0).strip().lower() not in _preserved_jargon:
                        hits_j.append((m_j.group(0), hint_j))
                if hits_j:
                    hit_desc = "、".join(f"{w!r}" for w, _ in hits_j[:4])
                    hint_desc = "；".join(f"{w}→{h}" for w, h in hits_j[:3])
                    add(
                        code="DOC_AUDIENCE_JARGON_OPAQUE",
                        severity="P1_WARN",
                        category="typography_richtext",
                        page_id=pid_j,
                        block_id=None,
                        actual=f"Non-IT audience ({_aud_str}) slide contains opaque IT/consulting jargon: {hit_desc}",
                        expected="Plain-language Chinese readable by a high-schooler or non-IT leader without specialized IT/consulting vocabulary",
                        root_cause="Internal IT-governance or consulting terminology leaked onto audience-facing slides without plain-language translation.",
                        fix_hint=f"Translate opaque terms into everyday Chinese: {hint_desc} (or register genuine domain terms in brief.preserved_terms).",
                        verify_cmd=default_verify,
                    )

        # Gate E: Orphan Ordinal Enumeration Guard (`DOC_ORPHAN_ORDINAL_ENUMERATION`)
        # Catches dangling "维度一" without "维度二", "基础一" without "基础二", or deck-level "（上）" without "（下）"
        # typically left behind when an author deletes the second sibling item during revision.
        _SLIDE_ORDINAL_PAIRS: list[tuple[str, str]] = [
            ("维度一", "维度二"),
            ("基础一", "基础二"),
            ("方向一", "方向二"),
            ("路径一", "路径二"),
            ("层面一", "层面二"),
            ("阶段一", "阶段二"),
            ("模式一", "模式二"),
            ("方案一", "方案二"),
            ("步骤一", "步骤二"),
            ("要点一", "要点二"),
        ]
        _deck_vis_all: list[str] = []
        for pg_ord in all_pages:
            pid_ord = str(pg_ord.get("id") or "")
            if str(pg_ord.get("page_role") or pg_ord.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                continue
            vis_ord = _collect_page_visible_text({
                "blocks": [
                    b_o for b_o in (pg_ord.get("blocks") or [])
                    if isinstance(b_o, dict) and str(b_o.get("block") or "").removeprefix("ui.") != "source_footer"
                ]
            })
            _deck_vis_all.append(vis_ord)
            for first_tok, second_tok in _SLIDE_ORDINAL_PAIRS:
                if first_tok in vis_ord and second_tok not in vis_ord:
                    add(
                        code="DOC_ORPHAN_ORDINAL_ENUMERATION",
                        severity="P1_WARN",
                        category="typography_richtext",
                        page_id=pid_ord,
                        block_id=None,
                        actual=f"Slide shows orphan ordinal {first_tok!r} without matching {second_tok!r}",
                        expected=f"Remove {first_tok!r} prefix when only a single item remains, or include {second_tok!r}",
                        root_cause=f"Deleting {second_tok!r} left a dangling {first_tok!r} label that makes readers wonder where {second_tok!r} went.",
                        fix_hint=f"Strip the orphan {first_tok!r} prefix/badge from page {pid_ord} so the heading stands cleanly on its own.",
                        verify_cmd=default_verify,
                    )
        _joined_deck_vis = "\n".join(_deck_vis_all)
        for d_first, d_second in [("（上）", "（下）"), ("(上)", "(下)")]:
            if d_first in _joined_deck_vis and d_second not in _joined_deck_vis:
                add(
                    code="DOC_ORPHAN_ORDINAL_ENUMERATION",
                    severity="P1_WARN",
                    category="typography_richtext",
                    page_id=None,
                    block_id=None,
                    actual=f"Deck shows orphan part marker {d_first!r} without matching {d_second!r}",
                    expected=f"Remove {d_first!r} when no paired {d_second!r} slide exists",
                    root_cause=f"Leftover {d_first!r} marker without a companion {d_second!r} slide creates an unfinished sequence.",
                    fix_hint=f"Remove {d_first!r} from slide kickers/headings or restore its companion {d_second!r} slide.",
                    verify_cmd=default_verify,
                )

        # Gate F (HTR v1.3): 5-Dimension Cross-Slide Terminology Consistency (`DOC_TERM_DRIFT`)
        # 1) Enforces explicit brief.glossary ({canonical, forbidden[]} or {canonical: [forbidden...]})
        # 2) Auto-detects common cross-slide synonym drift clusters even when glossary is omitted.
        _raw_glossary = brief.get("glossary") if isinstance(brief, dict) else None
        _glossary_entries: list[tuple[str, list[str]]] = []
        if isinstance(_raw_glossary, list):
            for _ge in _raw_glossary:
                if isinstance(_ge, dict) and str(_ge.get("canonical") or "").strip():
                    _can = str(_ge["canonical"]).strip()
                    _forb = [str(x).strip() for x in (_ge.get("forbidden") or _ge.get("aliases") or []) if str(x).strip() and str(x).strip() != _can]
                    if _forb:
                        _glossary_entries.append((_can, _forb))
        elif isinstance(_raw_glossary, dict):
            for _can_k, _forb_v in _raw_glossary.items():
                _can = str(_can_k).strip()
                if _can and isinstance(_forb_v, list):
                    _forb = [str(x).strip() for x in _forb_v if str(x).strip() and str(x).strip() != _can]
                    if _forb:
                        _glossary_entries.append((_can, _forb))

        if _glossary_entries:
            for pg_gl in all_pages:
                pid_gl = str(pg_gl.get("id") or "")
                vis_gl = _collect_page_visible_text(pg_gl)
                notes_gl = str(pg_gl.get("notes") or "")
                combined_gl = f"{vis_gl}\n{notes_gl}"
                for _can, _forb_list in _glossary_entries:
                    # Mask canonical occurrences first so substring aliases (e.g. '空白表' inside '标准空白表') do not false-positive
                    _masked = re.sub(re.escape(_can), " ", combined_gl, flags=re.IGNORECASE if _can.isascii() else 0)
                    _bad_hits: list[str] = []
                    for _al in _forb_list:
                        _flags_al = re.IGNORECASE if _al.isascii() else 0
                        _pat_al = rf"\b{re.escape(_al)}\b" if (_al.isascii() and re.fullmatch(r"[A-Za-z0-9 _\-]+", _al)) else re.escape(_al)
                        if re.search(_pat_al, _masked, flags=_flags_al):
                            _bad_hits.append(_al)
                    if _bad_hits:
                        add(
                            code="DOC_TERM_DRIFT",
                            severity="P1_WARN",
                            category="typography_richtext",
                            page_id=pid_gl,
                            block_id=None,
                            actual=f"Non-canonical alias(es) {_bad_hits} used instead of canonical {_can!r}",
                            expected=f"Use single canonical term {_can!r} consistently across all slides, charts, tables, and notes",
                            root_cause="Lexical drift across slides forces readers to re-encode whether two labels refer to the same concept.",
                            fix_hint=f"Replace {_bad_hits} with canonical term {_can!r} on page {pid_gl}.",
                            verify_cmd=default_verify,
                        )

        # Auto-detect common cross-slide synonym drift clusters across visible deck text
        _AUTO_DRIFT_CLUSTERS: list[tuple[str, list[str]]] = [
            ("AI 技能名称", ["实用技能", "专用技能", "党务技能", "办公提效技能", "党务辅助技能"]),
            ("空白表格名称", ["空白表格", "标准空白表", "空白表库"]),
            ("知识库名称", ["党建业务知识库", "党建知识库"]),
            ("E3 Seat Cut label", ["Seat Cut", "Redundant E3 Cut", "E3 Seat Cut", "Idle Seat Cut"]),
        ]
        _all_content_vis = "\n".join(
            _collect_page_visible_text(p)
            for p in all_pages
            if str(p.get("page_role") or p.get("intent") or "").strip().lower() not in {"cover", "closing", "ending"}
        )
        _glossary_canonicals = {c.lower() for c, _ in _glossary_entries}
        for _cname, _variants in _AUTO_DRIFT_CLUSTERS:
            if any(v.lower() in _glossary_canonicals for v in _variants):
                continue
            # Sort longer variants first and mask matches to prevent substring double-counting (e.g. '党建业务知识库' vs '党建知识库')
            _found_v: list[str] = []
            _scan_txt = _all_content_vis
            for _v in sorted(_variants, key=len, reverse=True):
                if _v.lower() in _preserved_jargon:
                    continue
                _pat_v = rf"\b{re.escape(_v)}\b" if _v.isascii() else re.escape(_v)
                if re.search(_pat_v, _scan_txt, flags=re.IGNORECASE if _v.isascii() else 0):
                    _found_v.append(_v)
                    _scan_txt = re.sub(_pat_v, " ", _scan_txt, flags=re.IGNORECASE if _v.isascii() else 0)
            # Only flag true synonym ambiguity (>=2 variants; ignore distinct functional pair 办公提效技能 + 党务辅助技能 alone)
            if _cname == "AI 技能名称" and set(_found_v) <= {"办公提效技能", "党务辅助技能"}:
                continue
            if len(_found_v) >= 2:
                add(
                    code="DOC_TERM_DRIFT",
                    severity="P1_WARN",
                    category="typography_richtext",
                    page_id=None,
                    block_id=None,
                    actual=f"Deck mixes competing variants for {_cname}: {_found_v}",
                    expected=f"Lock one canonical term for {_cname} in brief.glossary and apply uniformly",
                    root_cause="Competing synonyms for the same concept degrade executive scannability and cause cognitive re-encoding.",
                    fix_hint=f"Pick one canonical term from {_found_v}, register the others under brief.glossary[].forbidden, and unify across slides.",
                    verify_cmd=default_verify,
                )

        # Gate G (HTR v1.3): Stale Cross-Slide References, Duplicate Kickers & Same-Slide Duplicate Ordinal Series
        _backup_pages = [
            p for p in all_pages
            if str(p.get("section") or "").strip().lower() == "backup"
            or str(p.get("page_role") or "").strip().lower() == "backup"
        ]
        _num_backups = len(_backup_pages)
        _BACKUP_REF_RE = re.compile(r"(?:Backup|Appendix|备查(?:页)?)\s*([0-9]{1,2})\b", re.IGNORECASE)
        _KICKER_NUM_RE = re.compile(r"^\s*(0?[1-9]|[1-9][0-9])\s*[·\.\-—、:\s]")
        _kicker_owners: dict[str, list[str]] = {}
        for pg_xr in all_pages:
            pid_xr = str(pg_xr.get("id") or "")
            is_bkp_xr = (
                str(pg_xr.get("section") or "").strip().lower() == "backup"
                or str(pg_xr.get("page_role") or "").strip().lower() == "backup"
            )
            vis_xr = _collect_page_visible_text(pg_xr)
            for _m_br in _BACKUP_REF_RE.finditer(vis_xr):
                _b_idx = int(_m_br.group(1))
                if _b_idx <= 0 or _b_idx > _num_backups:
                    add(
                        code="DOC_STALE_CROSSREF",
                        severity="P1_WARN",
                        category="typography_richtext",
                        page_id=pid_xr,
                        block_id=None,
                        actual=f"Cross-reference {_m_br.group(0)!r} points to backup #{_b_idx}, but deck has {_num_backups} backup slide(s)",
                        expected="Every Backup/备查 N reference must resolve to an existing backup slide index (1..N)",
                        root_cause="Slide reordering or deletion left a stale backup slide index.",
                        fix_hint=f"Update {_m_br.group(0)!r} on page {pid_xr} to match the actual backup slide numbering.",
                        verify_cmd=default_verify,
                    )
            if not is_bkp_xr:
                for blk_k in _walk_blocks(pg_xr):
                    if str(blk_k.get("block") or "").removeprefix("ui.") == "slide_header":
                        _kk = str(blk_k.get("kicker") or "").strip()
                        _mk = _KICKER_NUM_RE.match(_kk)
                        if _mk:
                            _kn = str(int(_mk.group(1)))
                            _kicker_owners.setdefault(_kn, []).append(pid_xr)
            # Same-slide duplicate ordinal series check (e.g., '案例 01/02' AND '01 .../02 ...' on one slide)
            _blocks_on_slide = _walk_blocks(pg_xr)
            _series_blocks: list[str] = []
            for blk_ord in _blocks_on_slide:
                _bkind_o = str(blk_ord.get("block") or "").removeprefix("ui.")
                if _bkind_o in {"slide_header", "source_footer", "split", "stack"}:
                    continue
                _btxt_o = _collect_page_visible_text({"blocks": [blk_ord]})
                _has_01 = bool(re.search(r"(?:^|[\s·：:])(?:案例\s*)?01(?:\s|$|[\u4e00-\u9fff])", _btxt_o))
                _has_02 = bool(re.search(r"(?:^|[\s·：:])(?:案例\s*)?02(?:\s|$|[\u4e00-\u9fff])", _btxt_o))
                if _has_01 and _has_02:
                    _series_blocks.append(str(blk_ord.get("id") or _bkind_o))
            if len(_series_blocks) >= 2:
                add(
                    code="DOC_DUPLICATE_ORDINAL_SERIES",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=pid_xr,
                    block_id=None,
                    actual=f"Slide contains {len(_series_blocks)} separate '01/02...' numbered series in blocks {_series_blocks}",
                    expected="Use distinct numbering systems on the same slide (e.g. 案例一/二/三 vs 举措①/②/③, or unnumbered headings) so two '01' tracks do not collide",
                    root_cause="Repeating identical 01/02/03 ordinal badges across top and bottom modules causes visual cross-referencing ambiguity.",
                    fix_hint=f"Differentiate numbering styles across blocks {_series_blocks} on page {pid_xr} (e.g. 案例一/二/三 + 要点①/②/③).",
                    verify_cmd=default_verify,
                )
        for _kn, _pids in _kicker_owners.items():
            if len(_pids) >= 2:
                add(
                    code="DOC_STALE_CROSSREF",
                    severity="P1_WARN",
                    category="typography_richtext",
                    page_id=_pids[1],
                    block_id=None,
                    actual=f"Duplicate main-slide kicker number '{int(_kn):02d}' used on pages {_pids}",
                    expected="Each main slide kicker ordinal must be unique and monotonically ordered",
                    root_cause="Copy-pasting or inserting slides left duplicate kicker numbers.",
                    fix_hint=f"Renumber slide kickers across {_pids} or switch to clean Chinese nominal headers without numeric kickers.",
                    verify_cmd=default_verify,
                )

        # Gate H (HTR v1.3): Chinese Institutional Title Register (`DOC_ZH_INSTITUTIONAL_TITLE_REGISTER`)
        _brief_dprof = str(brief.get("discourse_profile") or "").strip().lower() if isinstance(brief, dict) else ""
        _brief_hmode = str(brief.get("header_mode") or "").strip().lower() if isinstance(brief, dict) else ""
        _ZH_IMPERATIVE_TITLE_RE = re.compile(
            r"(?:必须|立即|务必|严禁|坚决|抓紧|尽快|建好|强化|打牢|守牢|全面推进|大力开展|落实.{1,16}(?:开展|推进))"
        )
        for pg_zh in all_pages:
            pid_zh = str(pg_zh.get("id") or "")
            if str(pg_zh.get("page_role") or pg_zh.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                continue
            for blk_zh in _walk_blocks(pg_zh):
                if str(blk_zh.get("block") or "").removeprefix("ui.") != "slide_header":
                    continue
                _eff_hm = str(blk_zh.get("header_mode") or _brief_hmode or ("zh_nominal_topic" if _brief_dprof == "zh_institutional" else "")).strip().lower()
                if _eff_hm != "zh_nominal_topic" and _brief_dprof != "zh_institutional":
                    continue
                _zh_title = str(blk_zh.get("title") or "").strip()
                _zh_tk = str(blk_zh.get("takeaway") or "").strip()
                _bid_zh = str(blk_zh.get("id") or "slide_header")
                _m_imp = _ZH_IMPERATIVE_TITLE_RE.search(_zh_title)
                if _m_imp:
                    add(
                        code="DOC_ZH_INSTITUTIONAL_TITLE_REGISTER",
                        severity="P1_WARN",
                        category="typography_richtext",
                        page_id=pid_zh,
                        block_id=_bid_zh,
                        actual=f"zh_institutional slide title {_zh_title!r} uses imperative/command verb {_m_imp.group(0)!r}",
                        expected="Concise nominal phrase (定语 + 中心名词, e.g. '背景与现实需求', '党建业务知识库建设方案') without upward-impolite command verbs",
                        root_cause="Western Action-Title imperative verbs sound like lecturing leadership in Chinese Party/SOE/JV upward reporting.",
                        fix_hint=f"Rewrite title on {pid_zh} as a concise nominal phrase (定语 + 中心名词) and move conditional/measure logic into body prose.",
                        verify_cmd=default_verify,
                    )
                _zh_cjk_len = len(re.findall(r"[\u4e00-\u9fff]", _zh_title))
                if _zh_cjk_len > 20 or any(p in _zh_title for p in ("，", ",", "。", "；", ";")):
                    add(
                        code="DOC_ZH_INSTITUTIONAL_TITLE_REGISTER",
                        severity="P1_WARN",
                        category="typography_richtext",
                        page_id=pid_zh,
                        block_id=_bid_zh,
                        actual=f"zh_institutional slide title {_zh_title!r} is a verbose clause ({_zh_cjk_len} CJK chars)",
                        expected="Single concise nominal title (<= 16-20 CJK chars, no comma/period clause breaks)",
                        root_cause="Multi-clause sentence headlines violate concise Chinese institutional slide conventions.",
                        fix_hint=f"Tighten title on {pid_zh} to a clean nominal phrase (e.g. 'XX方案' / 'XX成效分析').",
                        verify_cmd=default_verify,
                    )
                if _zh_tk and not bool(blk_zh.get("force_takeaway")):
                    add(
                        code="DOC_ZH_INSTITUTIONAL_TITLE_REGISTER",
                        severity="P2_INFO",
                        category="typography_richtext",
                        page_id=pid_zh,
                        block_id=_bid_zh,
                        actual=f"Redundant top 'takeaway' supplied under zh_nominal_topic (auto-suppressed at render): {_zh_tk[:28]!r}",
                        expected="Omit top takeaway under zh_institutional; place optional 1-line calm conclusion in bottom callout_banner(variant='verdict_strip')",
                        root_cause="Chinese institutional decks avoid top two-tier subtitle banners.",
                        fix_hint=f"Remove 'takeaway' from {_bid_zh} on {pid_zh} (or move to bottom verdict_strip).",
                        verify_cmd=default_verify,
                    )

        # Gate I (HTR v1.3.1): Anti-Topology-Degradation & Scanpath Information-Extraction Order
        # 1) DOC_SECTION_BAND_TEXT_WALL: catch slides stacking >=3 section_band text strips with no diagram/chart/image topology.
        # 2) DOC_SCREENSHOT_BEFORE_CONTEXT: catch vertical stacks putting an unexplained image_card/image_gallery ABOVE its naming/mechanism card.
        _REAL_VISUAL_BLOCKS = {
            "custom_svg", "ft_chart", "interval_timeline", "status_track", "fork_paths", "composition_bar",
            "process_flow", "swimlane_flow", "step_sequence", "sequence_diagram", "fishbone_cause",
            "gantt_roadmap", "workstream_roadmap", "chevron_flow", "porter_value_chain", "house_pillars",
            "architecture_frame", "business_capability_map", "entity_topology", "org_chart", "mind_map",
            "tree_diagram", "decision_tree", "pyramid_tiers", "onion_layers", "cycle_loop",
            "quadrant_matrix", "value_matrix", "dimension_compare", "relationship_matrix", "funnel_flow",
            "venn_overlap", "bridge_gap", "as_is_to_be", "decision_ask", "triage_flow", "budget_bridge",
            "hub_spoke", "chat_dialogue", "folder_anatomy", "two_phase_loop", "image_card", "image_gallery",
            "paired_evidence_card",
        }
        for pg_tp in all_pages:
            pid_tp = str(pg_tp.get("id") or "")
            if str(pg_tp.get("page_role") or pg_tp.get("intent") or "").strip().lower() in {"cover", "closing", "ending"}:
                continue
            pblks_tp = _walk_blocks(pg_tp)
            sb_entry_cnt = sum(
                1 for b in pblks_tp
                if str(b.get("block") or "").removeprefix("ui.") == "section_band"
                and isinstance(b.get("entries"), list) and bool(b.get("entries"))
            )
            has_real_vis = any(
                str(b.get("block") or "").removeprefix("ui.") in _REAL_VISUAL_BLOCKS
                for b in pblks_tp
            )
            if sb_entry_cnt >= 3 and not has_real_vis:
                add(
                    code="DOC_SECTION_BAND_TEXT_WALL",
                    severity="P1_WARN",
                    category="layout_geometry",
                    page_id=pid_tp,
                    block_id=None,
                    actual=f"Slide stacks {sb_entry_cnt} horizontal section_band text strips with 0 diagram/chart/image visuals",
                    expected="Pair at most 1-2 structured strips with a genuine visual topology (timeline, causal flow, hub-spoke, or chart) so visual hierarchy does not collapse into a text wall",
                    root_cause="Stacking >=3 identical text bands strips away visual topology and causes flat visual hierarchy.",
                    fix_hint=f"Replace at least one section_band on {pid_tp} with a genuine visual topology (e.g., ui.interval_timeline + left-to-right causal flow diagram).",
                    verify_cmd=default_verify,
                )
            for b_stk in pblks_tp:
                if str(b_stk.get("block") or b_stk.get("type") or "").removeprefix("ui.") == "stack":
                    stk_items = b_stk.get("items")
                    if isinstance(stk_items, list) and len(stk_items) >= 2:
                        first_b = str(stk_items[0].get("block") or "").removeprefix("ui.") if isinstance(stk_items[0], dict) else ""
                        second_b = str(stk_items[1].get("block") or "").removeprefix("ui.") if isinstance(stk_items[1], dict) else ""
                        if first_b in {"image_card", "image_gallery"} and second_b in {"structured_list_card", "section_band", "callout_banner"}:
                            add(
                                code="DOC_SCREENSHOT_BEFORE_CONTEXT",
                                severity="P1_WARN",
                                category="layout_geometry",
                                page_id=pid_tp,
                                block_id=str(b_stk.get("id") or "stack"),
                                actual=f"Vertical stack places {first_b} above {second_b} (unexplained screenshot before its title/mechanism card)",
                                expected="Place the capability title & 'what/how' explanation card ABOVE its screenshot proof (Label-Before-Screenshot scanpath order)",
                                root_cause="Showing a dense screenshot before naming and explaining what it demonstrates violates top-down human information-extraction order.",
                                fix_hint=f"Reverse the vertical order in stack '{b_stk.get('id')}' on {pid_tp}: put {second_b} (title + mechanism) first, then {first_b} proof below.",
                                verify_cmd=default_verify,
                            )
            # 3) DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS: catch parallel independent cards continuing a shared ordinal sequence (e.g. ①② -> ③④)
            _slc_cards = [
                b for b in pblks_tp
                if str(b.get("block") or "").removeprefix("ui.") == "structured_list_card"
                and b.get("numbered", True) is not False
                and isinstance(b.get("items"), list) and len(b["items"]) >= 2
            ]
            if len(_slc_cards) >= 2:
                _ORD_MAP = {"①": 1, "②": 2, "③": 3, "④": 4, "⑤": 5, "⑥": 6, "01": 1, "02": 2, "03": 3, "04": 4, "1": 1, "2": 2, "3": 3, "4": 4}
                _c0_nums = [_ORD_MAP.get(str(it.get("num") or "").strip()) for it in _slc_cards[0]["items"] if isinstance(it, dict)]
                _c1_nums = [_ORD_MAP.get(str(it.get("num") or "").strip()) for it in _slc_cards[1]["items"] if isinstance(it, dict)]
                if all(isinstance(x, int) for x in _c0_nums) and all(isinstance(x, int) for x in _c1_nums):
                    if _c0_nums and _c1_nums and _c1_nums[0] == _c0_nums[-1] + 1 and _slc_cards[0].get("title") != _slc_cards[1].get("title"):
                        add(
                            code="DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS",
                            severity="P1_WARN",
                            category="typography_richtext",
                            page_id=pid_tp,
                            block_id=str(_slc_cards[1].get("id") or "structured_list_card"),
                            actual=f"Independent sibling cards continue one ordinal sequence ({_c0_nums} -> {_c1_nums}) across separate topics ({_slc_cards[0].get('title')!r} vs {_slc_cards[1].get('title')!r})",
                            expected="Independent parallel scenario cards should use numbered=false (semantic attributes without continued sequential numbers)",
                            root_cause="Continuing ①② -> ③④ across two independent scenarios misleads readers into thinking Scenario 2 is a continuation of Scenario 1.",
                            fix_hint=f"Set numbered=false on both parallel structured_list_card blocks on {pid_tp} so each card describes its own independent attributes cleanly.",
                            verify_cmd=default_verify,
                        )

        # 6B-4: Constructive 11-Axis Register Syntax Advisory (Tier 2 P2_INFO)
        try:
            from presentation_register_syntax import analyze_register_syntax
            reg_lang = str(brief.get("language") or "zh-CN") if isinstance(brief, dict) else "zh-CN"
            reg_type = str(brief.get("report_type") or brief.get("deck_kind") or "operational_progress") if isinstance(brief, dict) else "operational_progress"
            preserved = brief.get("preserved_terms") if isinstance(brief, dict) else None
            reg_dprof = str(brief.get("discourse_profile") or "").strip() if isinstance(brief, dict) else ""
            register_syntax_summary = analyze_register_syntax(
                author_texts, report_type=reg_type, language=reg_lang, preserved_terms=preserved,
                discourse_profile=reg_dprof or None,
            )
            for adv in register_syntax_summary.get("advisories") or []:
                add(
                    code=str(adv.get("code") or "REG_SYNTAX_ADVISORY"),
                    severity="P2_INFO",
                    category="typography_richtext",
                    page_id=None,
                    block_id=None,
                    actual=adv.get("hits") or adv.get("measured_cv"),
                    expected=f"Register syntax axis '{adv.get('axis')}' clean",
                    root_cause=str(adv.get("advice") or ""),
                    fix_hint=str(adv.get("advice") or ""),
                    verify_cmd=default_verify,
                )
        except Exception:
            pass

    # 6B-5: Visual Saliency & Scanpath Geometry Gate (Wave 2 — P1_WARN / P2_INFO on compiled scenes)
    saliency_summary: dict[str, Any] | None = None
    if targets.get("build_dir") and Path(targets["build_dir"]).is_dir():
        try:
            from report_ppt import use_shared_scripts
            use_shared_scripts()
            import saliency_gate as _sg  # type: ignore
            saliency_summary = _sg.analyze_build_dir_saliency(Path(targets["build_dir"]), author=author)
            for pg_sal in saliency_summary.get("pages") or []:
                spid = pg_sal.get("page_id")
                for adv in pg_sal.get("advisories") or []:
                    add(
                        code=str(adv.get("code") or "SAL_ADVISORY"),
                        severity=str(adv.get("severity") or "P1_WARN"),
                        category="layout_geometry",
                        page_id=spid,
                        block_id=pg_sal.get("focal_block_id"),
                        actual=adv.get("actual"),
                        expected=adv.get("expected"),
                        root_cause=str(adv.get("message") or ""),
                        fix_hint=str(adv.get("message") or ""),
                        verify_cmd=default_verify,
                    )
        except Exception:
            saliency_summary = None

    # ── Stage 7: Performance telemetry & slow-stage hints
    build_timing: dict[str, Any] = {}
    slow_pages: list[dict[str, Any]] = []
    if targets["build_json"]:
        try:
            bdoc = json.loads(targets["build_json"].read_text(encoding="utf-8-sig"))
            if isinstance(bdoc.get("timings_ms"), dict):
                build_timing = bdoc["timings_ms"]
        except Exception:
            pass
    if isinstance(preflight_report, dict) and isinstance(preflight_report.get("timings_ms"), dict):
        build_timing.setdefault("preflight_internal_ms", preflight_report["timings_ms"])

    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    stages_ms["total_doctor_ms"] = total_ms
    if include_profile and stages_ms.get("preflight_ms", 0.0) > 4000.0:
        add(
            code="DOC_PERF_SLOW_PREFLIGHT",
            severity="P1_WARN",
            category="performance_profile",
            page_id=None,
            block_id=None,
            actual=f"preflight took {stages_ms['preflight_ms']} ms",
            expected="< 4000 ms for interactive agent self-repair loop",
            root_cause="High page count, uncached preflight, or heavy SVG/multi-visual candidate search.",
            fix_hint="Use `--cache-dir <dir>` during iterative `measure` loops and avoid multi-visual grid sweeps unless needed.",
            verify_cmd=default_verify + " --profile",
        )

    # Deduplicate exact (code, page_id, block_id, str(actual)) hits
    deduped: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str | None, str | None, str]] = set()
    for f in findings:
        k = (f["code"], f.get("page_id"), f.get("block_id"), str(f.get("actual")))
        if k not in seen_keys:
            seen_keys.add(k)
            deduped.append(f)

    blockers = [f for f in deduped if f["severity"] == "P0_BLOCKER"]
    warnings = [f for f in deduped if f["severity"] == "P1_WARN"]
    info = [f for f in deduped if f["severity"] not in {"P0_BLOCKER", "P1_WARN"}]

    by_cat: dict[str, int] = {}
    for f in deduped:
        c = f["category"]
        by_cat[c] = by_cat.get(c, 0) + 1

    top_actions = []
    for f in (blockers + warnings)[:6]:
        loc = f["page_id"] or "deck"
        top_actions.append(f"[{f['severity']} {f['code']} @ {loc}] {f['fix_hint']}")

    status = "blocked" if blockers else ("warn" if warnings else "pass")
    return {
        "tool": "doctor",
        "schema_version": "htr.doctor.v1",
        "valid": len(blockers) == 0,
        "status": status,
        "exit_code": 2 if blockers else 0,
        "targets": {
            "author": str(targets["author"]) if targets["author"] else None,
            "pptx": str(targets["pptx"]) if targets["pptx"] else None,
            "build_dir": str(targets["build_dir"]) if targets["build_dir"] else None,
            "sources_count": len(targets["sources"]),
            "palette": palette_name,
            "theme_pack": brief.get("theme_pack") if isinstance(brief, dict) else None,
        },
        "summary": {
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "info_count": len(info),
            "by_category": by_cat,
            "top_actions": top_actions,
        },
        "blockers": blockers,
        "warnings": warnings,
        "info": info,
        "ooxml_stats": ooxml_stats,
        "source_grounding": grounding_summary,
        "revise_conservation": revise_diff_summary,
        "register_syntax": register_syntax_summary,
        "saliency_scanpath": saliency_summary,
        "profile": {
            "stages_ms": stages_ms,
            "build_timing_ms": build_timing,
            "slow_pages": slow_pages,
        },
    }
