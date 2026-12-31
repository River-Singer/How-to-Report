"""Zero-Pathfinding Introspection & Pre-Build SVG Validator (`presentation_zero_path.py` · v0.52.6).

Eliminates the two biggest multi-turn exploration sinks for AI agents:
1. `inspect_inputs(paths)`: 1-shot profiler for `.xlsx/.csv/.json/.geojson/.md/.txt/.pptx` in `inputs/`
   with automatic header-row detection (handles merged title banners), numeric totals, unique counts,
   top-5 categorical samples, GeoJSON bbox/district summary, and opaque-code candidates.
2. `check_svg(svg_path, slot_width, slot_height, min_pt)`: 1-shot deterministic SVG preflight before
   touching `author.json` — computes exact scale factor, closed-form `required_min_svg_font_px`,
   lists ALL too-small `<text>` elements, out-of-viewBox clips, and pairwise text overlaps.

Pure Python 3.10+ stdlib (uses `openpyxl` automatically when available for `.xlsx`).
"""
from __future__ import annotations

from collections import Counter
import colorsys
import csv
import json
import math
from pathlib import Path
import re
import warnings
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from typing import Any

_NUM_RE = re.compile(r"^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?:\s*\([次人笔元万个条]+\))?$")
_OPAQUE_CODE_RE = re.compile(r"^[A-Z]{2,6}\d+[A-Z0-9_-]*$|^[A-Za-z0-9_-]{1,3}$|[\u4e00-\u9fff]+[A-Za-z]$")
_YEAR_RE = re.compile(r"^(20\d{2})(?:[-/.]?\d{2}(?:[-/.]?\d{2})?)?$")


def _try_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return None if (math.isnan(val) or math.isinf(val)) else float(val)
    s = str(val).strip()
    if not s or not _NUM_RE.match(s):
        return None
    s = re.sub(r"\s*\([次人笔元万个条]+\)$", "", s).replace(",", "").rstrip("%")
    try:
        return float(s)
    except ValueError:
        return None


def _detect_header_row(rows: list[tuple[Any, ...]], max_scan: int = 10) -> int:
    """Return 0-based index of the most likely header row (handles merged banner titles on rows 0-2)."""
    best_idx = 0
    best_score = -1.0
    for idx, row in enumerate(rows[:max_scan]):
        non_empty = [c for c in row if c is not None and str(c).strip() != ""]
        if len(non_empty) < 2:
            continue
        str_cells = [str(c).strip() for c in non_empty if _try_float(c) is None and len(str(c).strip()) <= 40]
        uniq_ratio = len(set(str_cells)) / max(1, len(non_empty))
        score = len(str_cells) * 2.0 + uniq_ratio * 3.0 - idx * 0.15
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _is_id_col(header: Any) -> bool:
    """Return whether a column header denotes an identifier rather than an additive metric."""
    h = str(header or "")
    if not h:
        return False
    return bool(
        any(tok in h for tok in ("编号", "工号", "代码", "手机"))
        or re.search(r"(?:^|[\s_-])(?:id|code|phone)(?:$|[\s_-])", h.lower())
    )


def _summarize_table(headers: list[str], data_rows: list[list[Any]]) -> dict[str, Any]:
    n_rows = len(data_rows)
    cols_out: list[dict[str, Any]] = []
    opaque_candidates: list[str] = []
    year_col_idx: int | None = None
    numeric_col_indices: list[tuple[int, str]] = []

    for cidx, raw_h in enumerate(headers):
        h = str(raw_h or f"col_{cidx + 1}").strip()
        vals = [r[cidx] if cidx < len(r) else None for r in data_rows]
        non_null = [v for v in vals if v is not None and str(v).strip() != ""]
        # Detect YYYYMM / YYYY-MM-DD date columns before classifying as pure numeric
        str_non_null = [str(v).strip()[:10] for v in non_null]
        year_matches = [m.group(1) for s in str_non_null if (m := _YEAR_RE.match(s))]
        if year_col_idx is None and non_null and len(year_matches) >= max(1, int(len(non_null) * 0.7)):
            year_col_idx = cidx
            yr_cnt = Counter(year_matches)
            cols_out.append({
                "name": h,
                "kind": "date_period",
                "non_null": len(non_null),
                "min": min(str_non_null),
                "max": max(str_non_null),
                "years": dict(sorted(yr_cnt.items())),
            })
            continue
        nums = [f for v in non_null if (f := _try_float(v)) is not None]
        is_id_col = _is_id_col(h)
        if non_null and not is_id_col and len(nums) >= max(1, int(len(non_null) * 0.7)):
            numeric_col_indices.append((cidx, h))
            cols_out.append({
                "name": h,
                "kind": "numeric",
                "sum": round(sum(nums), 2),
                "min": round(min(nums), 2),
                "max": round(max(nums), 2),
            })
        else:
            str_vals = [str(v).strip() for v in non_null]
            cnt = Counter(str_vals)
            tot_c = len(str_vals) or 1
            top_n = 7 if len(cnt) > 10 else 5
            top_items = [[k[:28], v, round(100.0 * v / tot_c, 1)] for k, v in cnt.most_common(top_n)]
            cols_out.append({
                "name": h,
                "kind": "categorical",
                "unique": len(cnt),
                "top": top_items,
            })
            if 2 <= len(cnt) <= 15:
                for k, _ in cnt.most_common(6):
                    if _OPAQUE_CODE_RE.match(k) and k not in opaque_candidates:
                        opaque_candidates.append(f"{h}:{k}")

    by_year: dict[str, dict[str, Any]] = {}
    if year_col_idx is not None and numeric_col_indices:
        yr_buckets: dict[str, list[list[Any]]] = {}
        for r in data_rows:
            if year_col_idx < len(r) and r[year_col_idx] is not None:
                m = _YEAR_RE.match(str(r[year_col_idx]).strip()[:10])
                if m:
                    yr_buckets.setdefault(m.group(1), []).append(r)
        for yr in sorted(yr_buckets.keys(), reverse=True)[:2]:
            brows = yr_buckets[yr]
            sums: dict[str, float] = {}
            for ci, cname in numeric_col_indices[:8]:
                s_val = sum(f for r in brows if ci < len(r) and (f := _try_float(r[ci])) is not None)
                sums[cname] = round(s_val, 2)
            by_year[yr] = {"rows": len(brows), "sums": sums}

    sample_row = [("" if c is None else str(c).strip()[:24]) for c in data_rows[0][:len(headers)]] if data_rows else []
    return {
        "row_count": n_rows,
        "col_count": len(headers),
        "columns": cols_out[:20],
        **({"sample_row_1": sample_row} if sample_row else {}),
        **({"by_year": by_year} if by_year else {}),
        **({"opaque_enum_hints": opaque_candidates[:10]} if opaque_candidates else {}),
    }


def _inspect_xlsx(path: Path) -> dict[str, Any]:
    try:
        import openpyxl  # type: ignore
    except ImportError:
        return {"kind": "xlsx", "error": "openpyxl not installed"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    sheets = []
    try:
        for name in wb.sheetnames[:6]:
            ws = wb[name]
            # CRITICAL: BI Excel exports often write broken <dimension ref="A1"/> tags.
            # Resetting dimensions guarantees read_only=True scans every row & column!
            if hasattr(ws, "reset_dimensions"):
                ws.reset_dimensions()
            indexed_rows: list[tuple[int, tuple[Any, ...]]] = []
            for raw_rnum, r in enumerate(ws.iter_rows(values_only=True), start=1):
                if any(c is not None and str(c).strip() != "" for c in r):
                    indexed_rows.append((raw_rnum, r))
            if not indexed_rows:
                sheets.append({"sheet": name, "row_count": 0})
                continue
            all_rows = [r for _, r in indexed_rows]
            h_idx = _detect_header_row(all_rows)
            true_excel_row = indexed_rows[h_idx][0]
            headers = [str(c).strip() if c is not None else f"col_{i+1}" for i, c in enumerate(all_rows[h_idx])]
            data_rows = [list(r) for r in all_rows[h_idx + 1:]]
            summary = _summarize_table(headers, data_rows)
            sheets.append({"sheet": name, "header_row_1based": true_excel_row, "pandas_header": true_excel_row - 1, **summary})
    finally:
        wb.close()
    return {"kind": "xlsx", "sheets": sheets}


def _inspect_csv(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    text = None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    text = text or ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return {"kind": "csv", "row_count": 0}
    sample = "\n".join(lines[:10])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [tuple(r) for r in csv.reader(lines, dialect)]
    h_idx = _detect_header_row(rows)
    headers = [str(c).strip() for c in rows[h_idx]]
    return {"kind": "csv", "header_row_1based": h_idx + 1, **_summarize_table(headers, [list(r) for r in rows[h_idx + 1:]])}


def _inspect_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict) and data.get("type") == "FeatureCollection" and isinstance(data.get("features"), list):
        feats = data["features"]
        xs: list[float] = []
        ys: list[float] = []
        names: list[str] = []
        prop_keys: set[str] = set()
        def _walk_coords(obj: Any) -> None:
            if isinstance(obj, list) and len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
                xs.append(float(obj[0]))
                ys.append(float(obj[1]))
            elif isinstance(obj, list):
                for item in obj:
                    _walk_coords(item)
        for ft in feats:
            if isinstance(ft, dict):
                props = ft.get("properties") or {}
                if isinstance(props, dict):
                    prop_keys.update(props.keys())
                    nm = props.get("name") or props.get("NAME") or props.get("id")
                    if nm:
                        names.append(str(nm))
                _walk_coords((ft.get("geometry") or {}).get("coordinates"))
        return {
            "kind": "geojson",
            "feature_count": len(feats),
            "property_keys": sorted(prop_keys)[:12],
            "sample_names": names[:20],
            "bbox": [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)] if xs else None,
        }
    if isinstance(data, dict):
        preview = {k: (f"list[{len(v)}]" if isinstance(v, list) else (f"dict[{len(v)}]" if isinstance(v, dict) else str(v)[:80])) for k, v in list(data.items())[:18]}
        return {"kind": "json", "top_keys": list(data.keys())[:20], "preview": preview}
    if isinstance(data, list):
        return {"kind": "json_array", "length": len(data), "first_item_keys": list(data[0].keys())[:15] if data and isinstance(data[0], dict) else None}
    return {"kind": "json", "value": str(data)[:120]}


def _inspect_pptx(path: Path) -> dict[str, Any]:
    slides_out: list[dict[str, Any]] = []
    with ZipFile(path, "r") as zf:
        slide_names = sorted(
            (n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)),
            key=lambda s: int(re.search(r"(\d+)\.xml$", s).group(1)),
        )
        for idx, sn in enumerate(slide_names, 1):
            root = ET.fromstring(zf.read(sn))
            texts = [el.text.strip() for el in root.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
            slides_out.append({"slide": idx, "text_excerpt": " | ".join(texts)[:220]})
    return {"kind": "pptx", "slide_count": len(slides_out), "slides": slides_out[:20]}


def _inspect_text(path: Path) -> dict[str, Any]:
    txt = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = txt.splitlines()
    headings = [ln.strip() for ln in lines if ln.strip().startswith("#")][:10]
    return {"kind": "text", "lines": len(lines), "chars": len(txt), "headings": headings, "preview": txt[:320]}


def inspect_inputs(paths: list[Path]) -> dict[str, Any]:
    """Profile all input files/directories in a single O(1) call."""
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and not child.name.startswith("~$") and "__pycache__" not in child.parts:
                    files.append(child)
        elif p.is_file():
            files.append(p)
    entries: list[dict[str, Any]] = []
    for fp in files[:30]:
        suf = fp.suffix.lower()
        info: dict[str, Any] = {"file": fp.name, "path": str(fp), "bytes": fp.stat().st_size}
        try:
            if suf == ".xlsx":
                info.update(_inspect_xlsx(fp))
            elif suf == ".csv":
                info.update(_inspect_csv(fp))
            elif suf in {".json", ".geojson"}:
                info.update(_inspect_json(fp))
            elif suf == ".pptx":
                info.update(_inspect_pptx(fp))
            elif suf in {".md", ".txt", ".yaml", ".yml"}:
                info.update(_inspect_text(fp))
            else:
                info["kind"] = suf.lstrip(".") or "binary"
        except Exception as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
        entries.append(info)
    return {
        "valid": True,
        "file_count": len(entries),
        "files": entries,
        "next_step": "Build bd-brief.json using verified L1/L2 figures above and run `bd_cli.py compile --input bd-brief.json`.",
    }


def _parse_num_attr(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    m = re.search(r"[+-]?\d+(?:\.\d+)?", str(val))
    return float(m.group(0)) if m else default


def _parse_style_dict(el: ET.Element) -> dict[str, str]:
    out: dict[str, str] = {}
    style_s = el.get("style") or ""
    for part in style_s.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    for attr in ("font-size", "text-anchor", "font-family", "font-weight"):
        if el.get(attr) is not None:
            out[attr] = str(el.get(attr))
    return out


def is_card_radius_candidate_rect(el: ET.Element) -> tuple[bool, float, float, float, float]:
    """Classify whether an SVG <rect> is a card/container governed by tokens.shape.cardRadius.

    Skips thin accent rails (min(w, h) <= 6), already-square rects (rx/ry == 0),
    geometric circles (w == h with rx >= w/2), and compact dual-circle stadium pills
    (rx >= min(w, h)/2 - 0.5, min(w, h) <= 30, aspect <= 3.0 such as RACI A/R badges).
    """
    rw = _parse_num_attr(el.get("width"), 0.0)
    rh = _parse_num_attr(el.get("height"), 0.0)
    rrx = _parse_num_attr(el.get("rx"), 0.0)
    rry = _parse_num_attr(el.get("ry"), 0.0)
    eff_r = max(rrx, rry)
    short_edge = min(rw, rh)
    long_edge = max(rw, rh)
    if short_edge <= 6.0 or eff_r <= 1e-6:
        return False, rw, rh, rrx, rry
    half_short = short_edge / 2.0
    if eff_r >= half_short - 0.5:
        if abs(rw - rh) <= 1.0:
            return False, rw, rh, rrx, rry
        if short_edge <= 30.0 and (long_edge / max(short_edge, 1e-6)) <= 3.0:
            return False, rw, rh, rrx, rry
    return True, rw, rh, rrx, rry


def normalize_svg_card_radius(svg_text: str, card_radius: float) -> str:
    """Enforce tokens.shape.cardRadius across all non-defs card/container <rect> elements in an SVG.

    Single narrow-waist normalizer invoked once at diagram compilation so all 59 built-in
    diagram blocks obey active corporate/profile corner-radius tokens without per-block patches.
    """
    if not svg_text or "<svg" not in svg_text:
        return svg_text
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text
    cap = max(0.0, float(card_radius))
    modified = False

    def _walk_norm(el: ET.Element) -> None:
        nonlocal modified
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in {"defs", "clipPath", "symbol", "title", "desc"}:
            return
        if tag == "rect":
            is_cand, _, _, rrx, rry = is_card_radius_candidate_rect(el)
            if is_cand and max(rrx, rry) > cap + 1e-6:
                if cap <= 1e-6:
                    el.attrib.pop("rx", None)
                    el.attrib.pop("ry", None)
                else:
                    if "rx" in el.attrib and rrx > cap + 1e-6:
                        el.set("rx", f"{cap:g}")
                    if "ry" in el.attrib and rry > cap + 1e-6:
                        el.set("ry", f"{cap:g}")
                modified = True
        for child in el:
            _walk_norm(child)

    _walk_norm(root)
    if not modified:
        return svg_text
    if root.tag.startswith("{"):
        ns = root.tag[1:].split("}", 1)[0]
        try:
            return ET.tostring(root, encoding="unicode", default_namespace=ns)
        except ValueError:
            pass
    return ET.tostring(root, encoding="unicode")


_NARROW_ASCII = frozenset(" ilI1jtfr.,:;!|'`\"()[]{}/\\-")
_WIDE_ASCII = frozenset("MW@#%&")


def _measure_svg_text_px(txt: str, fs: float, weight: str) -> float:
    is_bold = str(weight or "").strip().lower() in {"bold", "600", "700", "800"}
    b_scale = 1.05 if is_bold else 1.0
    total = 0.0
    for ch in txt:
        oc = ord(ch)
        if oc > 127:
            # Full-width CJK / punctuation
            total += fs * (0.98 if is_bold else 0.94)
        elif ch in _NARROW_ASCII:
            total += fs * 0.30 * b_scale
        elif ch in _WIDE_ASCII:
            total += fs * 0.84 * b_scale
        elif "A" <= ch <= "Z":
            total += fs * 0.66 * b_scale
        else:
            total += fs * 0.54 * b_scale
    return total


_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_TRANSLATE_RE = re.compile(r"translate\(\s*([+-]?\d*\.?\d+)(?:[\s,]+([+-]?\d*\.?\d+))?\s*\)")


def _parse_svg_translate(transform: str | None) -> tuple[float, float]:
    if not transform:
        return 0.0, 0.0
    tx, ty = 0.0, 0.0
    for m in _TRANSLATE_RE.finditer(transform):
        tx += float(m.group(1))
        if m.group(2) is not None:
            ty += float(m.group(2))
    return tx, ty


def _svg_path_bbox(d: str) -> tuple[float, float, float, float] | None:
    """Compute conservative tight bounding box for an SVG path `d` attribute (exact on lines/rounded bubbles)."""
    tokens = _PATH_TOKEN_RE.findall(d or "")
    if not tokens:
        return None
    xs: list[float] = []
    ys: list[float] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    cmd = ""
    idx = 0

    def _is_cmd(tok: str) -> bool:
        return len(tok) == 1 and tok.isalpha()

    def _next_f() -> float | None:
        nonlocal idx
        if idx < len(tokens) and not _is_cmd(tokens[idx]):
            v = float(tokens[idx])
            idx += 1
            return v
        return None

    while idx < len(tokens):
        if _is_cmd(tokens[idx]):
            cmd = tokens[idx]
            idx += 1
            if cmd in {"Z", "z"}:
                cx, cy = sx, sy
                continue
        if not cmd:
            break
        rel = cmd.islower()
        uc = cmd.upper()
        if uc in {"M", "L", "T"}:
            x, y = _next_f(), _next_f()
            if x is None or y is None:
                break
            cx, cy = (cx + x, cy + y) if rel else (x, y)
            if uc == "M":
                sx, sy = cx, cy
                cmd = "l" if rel else "L"
            xs.append(cx)
            ys.append(cy)
        elif uc == "H":
            x = _next_f()
            if x is None:
                break
            cx = cx + x if rel else x
            xs.append(cx)
            ys.append(cy)
        elif uc == "V":
            y = _next_f()
            if y is None:
                break
            cy = cy + y if rel else y
            xs.append(cx)
            ys.append(cy)
        elif uc in {"Q", "S"}:
            x1, y1, x2, y2 = _next_f(), _next_f(), _next_f(), _next_f()
            if None in (x1, y1, x2, y2):
                break
            px1, py1 = (cx + x1, cy + y1) if rel else (x1, y1)
            px2, py2 = (cx + x2, cy + y2) if rel else (x2, y2)
            # Quadratic midpoint lies strictly inside convex hull; use endpoints + mild hull bound for exactness
            xs.extend([cx, px2, (cx + 2 * px1 + px2) / 4.0])
            ys.extend([cy, py2, (cy + 2 * py1 + py2) / 4.0])
            cx, cy = px2, py2
        elif uc == "C":
            vals = [_next_f() for _ in range(6)]
            if any(v is None for v in vals):
                break
            x1, y1, x2, y2, x3, y3 = vals  # type: ignore[misc]
            px1, py1 = (cx + x1, cy + y1) if rel else (x1, y1)
            px2, py2 = (cx + x2, cy + y2) if rel else (x2, y2)
            px3, py3 = (cx + x3, cy + y3) if rel else (x3, y3)
            # Sample t=0.5 cubic midpoint plus endpoints (avoids false positives on steep control handles)
            mx = (cx + 3 * px1 + 3 * px2 + px3) / 8.0
            my = (cy + 3 * py1 + 3 * py2 + py3) / 8.0
            xs.extend([cx, mx, px3])
            ys.extend([cy, my, py3])
            cx, cy = px3, py3
        elif uc == "A":
            vals = [_next_f() for _ in range(7)]
            if any(v is None for v in vals):
                break
            ex, ey = vals[5], vals[6]  # type: ignore[misc]
            nx, ny = (cx + ex, cy + ey) if rel else (ex, ey)
            xs.extend([cx, nx])
            ys.extend([cy, ny])
            cx, cy = nx, ny
        else:
            break
    if not xs or not ys:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _svg_shape_bbox(tag: str, el: ET.Element, tx: float = 0.0, ty: float = 0.0) -> tuple[float, float, float, float] | None:
    if tag == "rect":
        w = _parse_num_attr(el.get("width"), 0.0)
        h = _parse_num_attr(el.get("height"), 0.0)
        if w <= 0.0 or h <= 0.0:
            return None
        x = _parse_num_attr(el.get("x"), 0.0) + tx
        y = _parse_num_attr(el.get("y"), 0.0) + ty
        return x, y, x + w, y + h
    if tag == "circle":
        r = _parse_num_attr(el.get("r"), 0.0)
        if r <= 0.0:
            return None
        cx = _parse_num_attr(el.get("cx"), 0.0) + tx
        cy = _parse_num_attr(el.get("cy"), 0.0) + ty
        return cx - r, cy - r, cx + r, cy + r
    if tag == "ellipse":
        rx = _parse_num_attr(el.get("rx"), 0.0)
        ry = _parse_num_attr(el.get("ry"), 0.0)
        if rx <= 0.0 or ry <= 0.0:
            return None
        cx = _parse_num_attr(el.get("cx"), 0.0) + tx
        cy = _parse_num_attr(el.get("cy"), 0.0) + ty
        return cx - rx, cy - ry, cx + rx, cy + ry
    if tag in {"polygon", "polyline"}:
        nums = [float(n) for n in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)", el.get("points") or "")]
        if len(nums) < 4:
            return None
        xs = [nums[i] + tx for i in range(0, len(nums) - 1, 2)]
        ys = [nums[i + 1] + ty for i in range(0, len(nums) - 1, 2)]
        return min(xs), min(ys), max(xs), max(ys)
    if tag == "path":
        bb = _svg_path_bbox(el.get("d") or "")
        if bb is None:
            return None
        return bb[0] + tx, bb[1] + ty, bb[2] + tx, bb[3] + ty
    return None


def inspect_svg_governance(
    raw_svg: str,
    *,
    slot_width: float = 580.0,
    slot_height: float = 440.0,
    min_pt: float = 9.0,
    card_radius: float | None = None,
    svg_label: str = "<inline>",
    allow_gradient: bool = False,
) -> dict[str, Any]:
    """Single-Source-of-Truth SVG governance validator shared by check-svg CLI and doctor.

    Checks:
      1. Scaled font size >= min_pt (with exact required_min_svg_font_px budget)
      2. ViewBox text clipping
      3. Pairwise <text> / multi-line <tspan> bounding-box overlap
      4. Card/container <rect rx/ry> compliance with tokens.shape.cardRadius
      5. Non-text shape ViewBox clipping, child-shape container overflow, and sibling card collisions (v1.1)
    """
    root = ET.fromstring(raw_svg)
    vb_raw = (root.get("viewBox") or "").replace(",", " ").split()
    if len(vb_raw) == 4:
        vx, vy, vw, vh = (float(x) for x in vb_raw)
    else:
        vx, vy = 0.0, 0.0
        vw = _parse_num_attr(root.get("width"), slot_width)
        vh = _parse_num_attr(root.get("height"), slot_height)
    vw = max(1.0, vw)
    vh = max(1.0, vh)

    scale = min(float(slot_width) / vw, float(slot_height) / vh)
    req_font_px = round((float(min_pt) / 0.75) / max(scale, 1e-6), 1)

    too_small: list[dict[str, Any]] = []
    clipped: list[dict[str, Any]] = []
    rounded_rects: list[dict[str, Any]] = []
    shape_clipped: list[dict[str, Any]] = []
    container_overflows: list[dict[str, Any]] = []
    card_collisions: list[dict[str, Any]] = []
    text_boxes: list[tuple[str, float, float, float, float]] = []
    # Track shapes in document order for container-piercing & sibling-card collision checks
    drawn_shapes: list[dict[str, Any]] = []
    shape_count = 0

    def _record_line(txt: str, x: float, y: float, fs: float, weight: str, anchor: str) -> None:
        clean = txt.strip()
        if not clean:
            return
        eff_pt = round(fs * scale * 0.75, 2)
        if eff_pt < float(min_pt) - 1e-6:
            too_small.append({
                "text": clean[:48],
                "raw_font_px": fs,
                "effective_pt": eff_pt,
                "required_min_svg_font_px": req_font_px,
            })
        est_w = _measure_svg_text_px(clean, fs, weight)
        x0 = x - est_w / 2 if anchor == "middle" else (x - est_w if anchor == "end" else x)
        x1 = x0 + est_w
        y0 = y - fs * 0.78
        y1 = y + fs * 0.22
        if x0 < vx - 2.0 or x1 > vx + vw + 2.0 or y0 < vy - 2.0 or y1 > vy + vh + 2.0:
            ov = {
                "left": round(max(0.0, vx - x0), 1),
                "right": round(max(0.0, x1 - (vx + vw)), 1),
                "top": round(max(0.0, vy - y0), 1),
                "bottom": round(max(0.0, y1 - (vy + vh)), 1),
            }
            clipped.append({
                "text": clean[:48],
                "box": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                "viewBox": [vx, vy, vw, vh],
                "overflow_px": {k: v for k, v in ov.items() if v > 0.0},
            })
        text_boxes.append((clean[:36], x0, y0, x1, y1))

    def _walk(el: ET.Element, inherited: dict[str, str], *, in_clip: bool = False, tx: float = 0.0, ty: float = 0.0) -> None:
        nonlocal shape_count
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in {"defs", "symbol", "title", "desc", "clipPath"}:
            return
        if (el.get("display") or "").strip().lower() == "none" or (el.get("visibility") or "").strip().lower() == "hidden":
            return
        dtx, dty = _parse_svg_translate(el.get("transform"))
        ntx, nty = tx + dtx, ty + dty
        has_clip = in_clip or bool(el.get("clip-path"))
        st = dict(inherited)
        st.update(_parse_style_dict(el))
        if tag in {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}:
            shape_count += 1
            if not has_clip:
                bb = _svg_shape_bbox(tag, el, ntx, nty)
                if bb is not None:
                    sx0, sy0, sx1, sy1 = bb
                    sw_b, sh_b = sx1 - sx0, sy1 - sy0
                    fill_v = (el.get("fill") or st.get("fill") or "").strip().lower()
                    stroke_v = (el.get("stroke") or st.get("stroke") or "").strip().lower()
                    is_visible = not (fill_v in {"none", "transparent"} and stroke_v in {"", "none", "transparent"})
                    if is_visible and tag in {"rect", "path", "circle", "ellipse", "polygon"}:
                        if sx0 < vx - 2.0 or sx1 > vx + vw + 2.0 or sy0 < vy - 2.0 or sy1 > vy + vh + 2.0:
                            sov = {
                                "left": round(max(0.0, vx - sx0), 1),
                                "right": round(max(0.0, sx1 - (vx + vw)), 1),
                                "top": round(max(0.0, vy - sy0), 1),
                                "bottom": round(max(0.0, sy1 - (vy + vh)), 1),
                            }
                            shape_clipped.append({
                                "tag": tag,
                                "id": el.get("id") or "",
                                "box": [round(sx0, 1), round(sy0, 1), round(sx1, 1), round(sy1, 1)],
                                "viewBox": [vx, vy, vw, vh],
                                "overflow_px": {k: v for k, v in sov.items() if v > 0.0},
                            })
                        drawn_shapes.append({
                            "idx": len(drawn_shapes),
                            "tag": tag,
                            "id": el.get("id") or "",
                            "x0": sx0, "y0": sy0, "x1": sx1, "y1": sy1,
                            "w": sw_b, "h": sh_b,
                            "fill": fill_v, "stroke": stroke_v,
                            "closed_path": (tag == "path" and ("z" in (el.get("d") or "").lower())),
                        })
            if tag == "rect" and card_radius is not None and not has_clip:
                is_cand, rw, rh, rrx, rry = is_card_radius_candidate_rect(el)
                if is_cand and max(rrx, rry) > float(card_radius) + 1e-6:
                    rounded_rects.append({
                        "id": el.get("id") or "",
                        "rx": rrx,
                        "ry": rry,
                        "size": [round(rw, 1), round(rh, 1)],
                        "expected_max_radius": float(card_radius),
                    })
        elif tag == "text":
            base_x = _parse_num_attr(el.get("x"), 0.0) + ntx
            base_y = _parse_num_attr(el.get("y"), 0.0) + nty
            base_fs = _parse_num_attr(st.get("font-size"), 16.0)
            base_wt = str(st.get("font-weight") or "")
            base_anchor = (st.get("text-anchor") or "start").strip().lower()
            tspans = [ch for ch in el if ch.tag.rsplit("}", 1)[-1] == "tspan"]
            has_multiline_tspan = any(
                (ts.get("y") is not None and abs(_parse_num_attr(ts.get("y"), base_y - nty) + nty - base_y) > 1e-3)
                or (ts.get("dy") is not None and abs(_parse_num_attr(ts.get("dy"), 0.0)) > 1e-3)
                for ts in tspans
            )
            if not has_multiline_tspan:
                txt = "".join(el.itertext()).strip()
                if txt:
                    _record_line(txt, base_x, base_y, base_fs, base_wt, base_anchor)
            else:
                # Group inline <tspan> runs sharing the same baseline cur_y into one line box
                # while separating distinct dy/y lines so vertical collisions are caught accurately.
                cur_x, cur_y = base_x, base_y
                lines_acc: list[list[Any]] = []
                if el.text and el.text.strip():
                    lines_acc.append([cur_x, cur_y, base_fs, base_wt, base_anchor, el.text])
                for ts in tspans:
                    ts_st = dict(st)
                    ts_st.update(_parse_style_dict(ts))
                    ts_fs = _parse_num_attr(ts_st.get("font-size"), base_fs)
                    ts_wt = str(ts_st.get("font-weight") or base_wt)
                    ts_anchor = (ts_st.get("text-anchor") or base_anchor).strip().lower()
                    new_line = False
                    if ts.get("x") is not None:
                        cur_x = _parse_num_attr(ts.get("x"), cur_x - ntx) + ntx
                    elif ts.get("dx") is not None:
                        cur_x += _parse_num_attr(ts.get("dx"), 0.0)
                    if ts.get("y") is not None:
                        ny = _parse_num_attr(ts.get("y"), cur_y - nty) + nty
                        if abs(ny - cur_y) > 1e-3:
                            new_line = True
                        cur_y = ny
                    elif ts.get("dy") is not None:
                        dy = _parse_num_attr(ts.get("dy"), 0.0)
                        if abs(dy) > 1e-3:
                            new_line = True
                        cur_y += dy
                    seg = "".join(ts.itertext())
                    if seg.strip():
                        if lines_acc and not new_line and abs(lines_acc[-1][1] - cur_y) <= 1e-3:
                            lines_acc[-1][5] += seg
                            lines_acc[-1][2] = max(lines_acc[-1][2], ts_fs)
                        else:
                            lines_acc.append([cur_x, cur_y, ts_fs, ts_wt, ts_anchor, seg])
                    if ts.tail and ts.tail.strip() and lines_acc:
                        lines_acc[-1][5] += ts.tail
                for lx, ly, lfs, lwt, lanch, ltxt in lines_acc:
                    _record_line(ltxt, lx, ly, lfs, lwt, lanch)
            return
        for child in el:
            _walk(child, st, in_clip=has_clip, tx=ntx, ty=nty)

    _walk(root, {})

    # 5a. Container-piercing detection (e.g. speech bubble piercing bottom of chat panel grey frame)
    vb_area = vw * vh
    containers = [
        s for s in drawn_shapes
        if s["tag"] == "rect" and (s["w"] * s["h"]) >= 0.40 * vb_area and s["h"] >= 110.0 and s["stroke"] not in {"", "none"}
    ]
    for cont in containers:
        cx0, cy0, cx1, cy1 = cont["x0"], cont["y0"], cont["x1"], cont["y1"]
        for sh in drawn_shapes:
            if sh["idx"] <= cont["idx"]:
                continue
            if sh["tag"] not in {"rect", "path"}:
                continue
            if sh["tag"] == "path" and not sh["closed_path"]:
                continue
            if sh["w"] < 36.0 or sh["h"] < 18.0:
                continue
            # Must horizontally reside mostly inside container and start inside container vertically
            if sh["x0"] >= cx0 - 2.0 and sh["x1"] <= cx1 + 2.0 and cy0 + 2.0 <= sh["y0"] <= cy1 - 6.0:
                if sh["y1"] > cy1 + 2.0:
                    container_overflows.append({
                        "child_tag": sh["tag"],
                        "child_id": sh["id"],
                        "child_box": [round(sh["x0"], 1), round(sh["y0"], 1), round(sh["x1"], 1), round(sh["y1"], 1)],
                        "container_box": [round(cx0, 1), round(cy0, 1), round(cx1, 1), round(cy1, 1)],
                        "overflow_bottom_px": round(sh["y1"] - cy1, 1),
                    })

    # 5b. Unintentional sibling card collision detection (e.g. shifted Step 3 card colliding +4px into Step 4)
    card_rects = [
        s for s in drawn_shapes
        if s["tag"] == "rect" and s["w"] >= 56.0 and s["h"] >= 20.0
        and not (s["w"] >= vw * 0.85 and s["h"] >= vh * 0.45)
    ]
    seen_collision_pairs: set[tuple[int, int]] = set()
    for i in range(len(card_rects)):
        a = card_rects[i]
        for j in range(i + 1, len(card_rects)):
            b = card_rects[j]
            # Same row and same card height (sibling cards in a horizontal strip)
            if abs(a["y0"] - b["y0"]) > 2.0 or abs(a["h"] - b["h"]) > 2.0:
                continue
            # Skip full horizontal containment (e.g. left badge pill inside full-row bar, or identical stacked rect)
            if (a["x0"] >= b["x0"] - 1.0 and a["x1"] <= b["x1"] + 1.0) or (b["x0"] >= a["x0"] - 1.0 and b["x1"] <= a["x1"] + 1.0):
                continue
            ov_x = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
            if ov_x > 1.5:
                key = (round(a["y0"]), round(min(a["x0"], b["x0"])))
                if key in seen_collision_pairs:
                    continue
                seen_collision_pairs.add(key)
                card_collisions.append({
                    "a_box": [round(a["x0"], 1), round(a["y0"], 1), round(a["x1"], 1), round(a["y1"], 1)],
                    "b_box": [round(b["x0"], 1), round(b["y0"], 1), round(b["x1"], 1), round(b["y1"], 1)],
                    "overlap_x_px": round(ov_x, 1),
                    "shift_px": round(ov_x + 8.0, 1),
                })

    overlaps: list[dict[str, Any]] = []
    for i in range(len(text_boxes)):
        t1, ax0, ay0, ax1, ay1 = text_boxes[i]
        for j in range(i + 1, len(text_boxes)):
            t2, bx0, by0, bx1, by1 = text_boxes[j]
            if ax0 < bx1 - 1.0 and ax1 > bx0 + 1.0 and ay0 < by1 - 1.0 and ay1 > by0 + 1.0:
                overlaps.append({"a": t1, "b": t2})

    # Point-Vector Direction & Causal Sanity Check (v1.5): catches backwards flow arrows,
    # causal vector inversions, and static arrowless double-pointed hexagons before build.
    vector_errors: list[dict[str, Any]] = []
    vector_warnings: list[dict[str, Any]] = []
    vector_summary: dict[str, Any] = {}
    try:
        import point_vector_field as _pvf  # type: ignore
        vs = _pvf.inspect_svg_vector_sanity(raw_svg)
        if isinstance(vs, dict) and vs.get("checked"):
            vector_errors = list(vs.get("errors") or [])
            vector_warnings = list(vs.get("warnings") or [])
            vector_summary = {
                "node_count": vs.get("node_count"),
                "explicit_vectors": vs.get("explicit_vectors"),
                "implicit_vectors": vs.get("implicit_vectors"),
                "tension": vs.get("tension"),
                "orderliness": vs.get("orderliness"),
            }
    except Exception:
        pass

    # Body gradient gate (aligned with doctor DOC_BODY_GRADIENT_FORBIDDEN):
    # forbids <linearGradient>/<radialGradient> in body diagrams unless allow_gradient=True.
    gradient_tags = [
        el.tag.rsplit("}", 1)[-1]
        for el in root.iter()
        if isinstance(el.tag, str) and el.tag.rsplit("}", 1)[-1] in {"linearGradient", "radialGradient"}
    ]
    gradient_count = len(gradient_tags)
    gradient_blocked = (not allow_gradient) and (gradient_count > 0)

    valid = (
        (len(too_small) == 0)
        and (len(clipped) == 0)
        and (len(overlaps) == 0)
        and (len(rounded_rects) == 0)
        and (len(shape_clipped) == 0)
        and (len(container_overflows) == 0)
        and (len(card_collisions) == 0)
        and (len(vector_errors) == 0)
        and (not gradient_blocked)
    )
    hints: list[str] = []
    if gradient_blocked:
        hints.append(
            f"Body SVG contains {gradient_count} gradient definition(s) ({', '.join(sorted(set(gradient_tags)))}) "
            f"(DOC_BODY_GRADIENT_FORBIDDEN): replace fill='url(#...)' with solid flat hex fills "
            f"(#0077C8 / #CB333B / #1D4263 / #F8FAFC), or pass --allow-gradient ONLY for cover/hero_backdrop."
        )
    if vector_errors:
        hints.append(
            f"Vector direction conflict ({vector_errors[0].get('code')}): {vector_errors[0].get('detail')} "
            f"(for a right-pointing triangle arrow, place the tip vertex to the RIGHT of the two base vertices)."
        )
    for vw_item in vector_warnings[:3]:
        hints.append(f"Vector warning ({vw_item.get('code')}): {vw_item.get('detail')}")
    if too_small:
        hints.append(f"Raise {len(too_small)} SVG <text> font-size(s) to >= {req_font_px}px (at scale={scale:.3f}, {req_font_px}px yields >= {min_pt:g}pt).")
    if clipped:
        worst = clipped[0]
        ov_desc = ", ".join(f"{k}+{v}px" for k, v in (worst.get("overflow_px") or {}).items())
        hints.append(
            f"Move {len(clipped)} clipped label(s) inside viewBox [0..{vw:g}, 0..{vh:g}] "
            f"(e.g. '{worst['text']}' overflows {ov_desc or 'edge'}; shift inward by >= exact overflow + 8px)."
        )
    if overlaps:
        hints.append(f"Separate {len(overlaps)} overlapping text/tspan label pair(s) (increase line spacing or split into side-by-side mini-cards).")
    if rounded_rects:
        hints.append(
            f"Found {len(rounded_rects)} rounded <rect> shape(s) exceeding tokens.shape.cardRadius={float(card_radius):g}; "
            f"remove rx/ry or set rx='{int(round(float(card_radius)))}' to match active corner-radius tokens."
        )
    if shape_clipped:
        worst_s = shape_clipped[0]
        sov_desc = ", ".join(f"{k}+{v}px" for k, v in (worst_s.get("overflow_px") or {}).items())
        hints.append(
            f"Shrink or shift {len(shape_clipped)} SVG shape(s) protruding past viewBox [0..{vw:g}, 0..{vh:g}] "
            f"(e.g. <{worst_s['tag']}> overflows {sov_desc}; keep >=8px inner margin)."
        )
    if container_overflows:
        worst_c = container_overflows[0]
        hints.append(
            f"{len(container_overflows)} child shape(s) pierce enclosing container bottom by +{worst_c['overflow_bottom_px']}px "
            f"(reduce vertical gap/height or raise container height by >= {round(worst_c['overflow_bottom_px'] + 12.0, 1)}px)."
        )
    if card_collisions:
        worst_col = card_collisions[0]
        hints.append(
            f"{len(card_collisions)} sibling card pair(s) collide horizontally by {worst_col['overlap_x_px']}px "
            f"(e.g. {worst_col['a_box']} vs {worst_col['b_box']}; shift by >= {worst_col['shift_px']}px or narrow card width)."
        )

    return {
        "valid": valid,
        "svg": svg_label,
        "viewBox": [vx, vy, vw, vh],
        "aspect_ratio": round(vw / vh, 3),
        "slot": [slot_width, slot_height],
        "effective_scale": round(scale, 4),
        "required_min_svg_font_px": req_font_px,
        "shape_count": shape_count,
        "text_count": len(text_boxes),
        "too_small_count": len(too_small),
        "too_small_texts": too_small[:12],
        "clipped_count": len(clipped),
        "clipped_texts": clipped[:12],
        "overlap_count": len(overlaps),
        "overlapping_text_pairs": overlaps[:12],
        "rounded_rect_count": len(rounded_rects),
        "rounded_rects": rounded_rects[:12],
        "shape_clipped_count": len(shape_clipped),
        "shape_clipped": shape_clipped[:12],
        "container_overflow_count": len(container_overflows),
        "container_overflows": container_overflows[:12],
        "card_collision_count": len(card_collisions),
        "card_collisions": card_collisions[:12],
        "vector_error_count": len(vector_errors),
        "vector_errors": vector_errors[:6],
        "vector_warning_count": len(vector_warnings),
        "vector_warnings": vector_warnings[:6],
        "gradient_count": gradient_count,
        "gradient_blocked": gradient_blocked,
        **({"vector_summary": vector_summary} if vector_summary else {}),
        "fix_hints": hints,
    }


def _color_chroma_bucket(raw: Any) -> tuple[str, str]:
    """Classify a CSS hex or semantic token into ('neutral', 'neutral') vs ('chromatic', hue_bin)."""
    s = str(raw or "").strip().lower()
    if not s or s in {"none", "transparent"}:
        return "neutral", "neutral"
    if s in {"primary", "muted", "border", "text", "textmuted", "surface", "surfacemuted", "neutral", "dk1", "dk2", "lt1", "lt2", "accent1", "accent3"}:
        return "neutral", "neutral"
    if s in {"secondary", "accent", "accent2", "focus", "hlink"}:
        return "chromatic", "h7"
    if s in {"danger", "risk", "accent5"}:
        return "chromatic", "h0"
    if s in {"warning", "accent4"}:
        return "chromatic", "h1"
    if s in {"positive", "success", "accent6"}:
        return "chromatic", "h3"
    m = re.fullmatch(r"#([0-9a-f]{6})", s)
    if not m:
        return "neutral", "neutral"
    hv = m.group(1)
    r, g, b = int(hv[0:2], 16) / 255.0, int(hv[2:4], 16) / 255.0, int(hv[4:6], 16) / 255.0
    chroma = max(r, g, b) - min(r, g, b)
    h, sat, _ = colorsys.rgb_to_hsv(r, g, b)
    if chroma < 0.16 or sat < 0.32:
        return "neutral", "neutral"
    return "chromatic", f"h{int(round(h * 12.0)) % 12}"


_SEMANTIC_ASYMMETRY_HINTS = (
    "推荐", "首选", "主推", "建议方案", "推荐方案", "核心方案", "当前", "重点",
    "风险", "红线", "拦停", "告警", "警示", "双审", "终审", "严禁", "必选", "合集", "产出",
    "recommended", "preferred", "risk", "warning", "critical", "alert", "winner", "target", "selected",
)


def classify_peer_color_equity(
    colors: list[Any],
    *,
    has_semantic_asymmetry: bool = False,
) -> dict[str, Any]:
    """Evaluate Parallel-Peer Color Equity & Categorical Polychrome Duality Law (Bertin / Ware).

    For k >= 3 structurally parallel peers without explicit semantic asymmetry:
      - Equilibrium A ('monochrome_uniform'): all k peers share one uniform color (all neutral OR all same brand color).
      - Equilibrium B ('polychrome_categorical'): all k peers carry distinct chromatic hues (colorful = nominal equality!).
      - Violation ('minority_subset_bias'): 1 <= m < k peers carry chromatic accent while k - m remain neutral without
        recommendation/risk/outcome justification -> creates false preattentive pop-out hierarchy.
    """
    k = len(colors)
    if k < 3:
        return {"valid": True, "mode": "below_peer_threshold", "total": k}
    if has_semantic_asymmetry:
        return {"valid": True, "mode": "semantic_asymmetry_justified", "total": k}
    buckets = [_color_chroma_bucket(c) for c in colors]
    chromatic_bins = [b for kind, b in buckets if kind == "chromatic"]
    neutral_cnt = sum(1 for kind, _ in buckets if kind == "neutral")
    chromatic_cnt = len(chromatic_bins)
    distinct_chromatic = len(set(chromatic_bins))
    if chromatic_cnt == 0 or (neutral_cnt == 0 and distinct_chromatic == 1):
        return {"valid": True, "mode": "monochrome_uniform", "total": k}
    if chromatic_cnt == k and distinct_chromatic >= min(k, 3):
        return {"valid": True, "mode": "polychrome_categorical", "total": k, "distinct_hues": distinct_chromatic}
    if 1 <= chromatic_cnt < k and neutral_cnt >= 1:
        return {
            "valid": False,
            "mode": "minority_subset_bias",
            "total": k,
            "chromatic_count": chromatic_cnt,
            "neutral_count": neutral_cnt,
            "distinct_hues": distinct_chromatic,
        }
    return {"valid": True, "mode": "mixed_chromatic", "total": k, "distinct_hues": distinct_chromatic}


def inspect_svg_peer_color_equity(svg_text: str) -> list[dict[str, Any]]:
    """Detect unjustified minority-subset highlight bias across k >= 3 equal-sized card <rect> peers in a custom_svg."""
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return []
    rects: list[dict[str, Any]] = []
    texts: list[tuple[float, float, str]] = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "rect":
            x = _parse_num_attr(el.get("x"), 0.0)
            y = _parse_num_attr(el.get("y"), 0.0)
            w = _parse_num_attr(el.get("width"), 0.0)
            h = _parse_num_attr(el.get("height"), 0.0)
            if w > 0 and h > 0:
                rects.append({
                    "x": x, "y": y, "w": w, "h": h,
                    "fill": (el.get("fill") or "").strip(),
                    "stroke": (el.get("stroke") or "").strip(),
                })
        elif tag == "text":
            txt = "".join(el.itertext()).strip()
            if txt:
                texts.append((_parse_num_attr(el.get("x"), 0.0), _parse_num_attr(el.get("y"), 0.0), txt))

    cards = [r for r in rects if r["w"] >= 90.0 and r["h"] >= 55.0 and r["w"] <= 600.0]
    rails = [r for r in rects if min(r["w"], r["h"]) <= 8.0 and max(r["w"], r["h"]) >= 40.0]
    clusters: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for c in cards:
        # Exclude full-canvas backdrop rectangles
        if c["w"] >= 900.0 and c["h"] >= 260.0:
            continue
        key = (int(round(c["w"] / 18.0)), int(round(c["h"] / 18.0)))
        clusters.setdefault(key, []).append(c)

    violations: list[dict[str, Any]] = []
    for _, group in clusters.items():
        if len(group) < 3:
            continue
        peer_colors: list[str] = []
        chromatic_has_cue = False
        for c in group:
            cx0, cy0, cx1, cy1 = c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"]
            # Check stroke first, then overlapping top/left thin accent rail
            eff_col = c["stroke"]
            if _color_chroma_bucket(eff_col)[0] != "chromatic":
                for rl in rails:
                    rx0, ry0, rx1, ry1 = rl["x"], rl["y"], rl["x"] + rl["w"], rl["y"] + rl["h"]
                    if rx0 >= cx0 - 3.0 and rx1 <= cx1 + 3.0 and ry0 >= cy0 - 3.0 and ry1 <= cy1 + 3.0:
                        if _color_chroma_bucket(rl["fill"])[0] == "chromatic":
                            eff_col = rl["fill"]
                            break
            peer_colors.append(eff_col)
            if _color_chroma_bucket(eff_col)[0] == "chromatic":
                inside_txt = " ".join(
                    t for tx, ty, t in texts
                    if cx0 - 6.0 <= tx <= cx1 + 6.0 and cy0 - 6.0 <= ty <= cy1 + 14.0
                ).lower()
                if any(cue in inside_txt for cue in _SEMANTIC_ASYMMETRY_HINTS):
                    chromatic_has_cue = True
        verdict = classify_peer_color_equity(peer_colors, has_semantic_asymmetry=chromatic_has_cue)
        if not verdict["valid"]:
            violations.append(verdict)
    return violations


def check_svg(
    svg_path: Path,
    *,
    slot_width: float = 580.0,
    slot_height: float = 440.0,
    min_pt: float = 9.0,
    card_radius: float | None = None,
    allow_gradient: bool = False,
) -> dict[str, Any]:
    """Deterministic pre-build SVG validator: delegates to SSOT inspect_svg_governance."""
    raw = svg_path.read_text(encoding="utf-8-sig")
    return inspect_svg_governance(
        raw,
        slot_width=slot_width,
        slot_height=slot_height,
        min_pt=min_pt,
        card_radius=card_radius,
        svg_label=str(svg_path),
        allow_gradient=allow_gradient,
    )


def _dp_simplify(pts: list[tuple[float, float]], eps: float) -> list[tuple[float, float]]:
    """Douglas-Peucker polyline simplification (pure, monotonic in tolerance eps)."""
    if len(pts) <= 2 or eps <= 0:
        return list(pts)
    ax, ay = pts[0]
    bx, by = pts[-1]
    dx, dy = bx - ax, by - ay
    denom = math.hypot(dx, dy)
    max_d, idx = -1.0, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = math.hypot(px - ax, py - ay) if denom < 1e-12 else abs(dy * px - dx * py + bx * ay - by * ax) / denom
        if d > max_d:
            max_d, idx = d, i
    if max_d > eps:
        left = _dp_simplify(pts[: idx + 1], eps)
        right = _dp_simplify(pts[idx:], eps)
        return left[:-1] + right
    return [pts[0], pts[-1]]


_rdp = _dp_simplify


def _point_scale_radius(value: float | None, vmin: float, vspan: float, default_r: float) -> float:
    """Map a non-negative metric value to a perceptually proportional SVG bubble radius (3.0..10.5px)."""
    if value is None or not math.isfinite(value) or value < 0 or vspan <= 1e-9:
        return default_r
    norm = max(0.0, min(1.0, (value - vmin) / vspan))
    return round(3.0 + 7.5 * math.sqrt(norm), 2)


def _extract_geojson_rings(geom: dict[str, Any]) -> list[list[tuple[float, float]]]:
    """Handle Polygon, MultiPolygon, GeometryCollection without nesting errors."""
    rings: list[list[tuple[float, float]]] = []
    gtype = str(geom.get("type") or "")
    coords = geom.get("coordinates")
    if gtype == "Polygon" and isinstance(coords, list):
        for ring in coords:
            if isinstance(ring, list) and len(ring) >= 3:
                rings.append([(float(p[0]), float(p[1])) for p in ring if isinstance(p, list) and len(p) >= 2])
    elif gtype == "MultiPolygon" and isinstance(coords, list):
        for poly in coords:
            if isinstance(poly, list):
                for ring in poly:
                    if isinstance(ring, list) and len(ring) >= 3:
                        rings.append([(float(p[0]), float(p[1])) for p in ring if isinstance(p, list) and len(p) >= 2])
    elif gtype == "GeometryCollection":
        for sub in (geom.get("geometries") or []):
            if isinstance(sub, dict):
                rings.extend(_extract_geojson_rings(sub))
    return [r for r in rings if len(r) >= 3]


def _xml_esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;"))


def _fit_map_label(lbl: str, font_px: float, max_w: float) -> str:
    """Trim overlong map point labels conservatively (bold CJK=1.12x, Latin=0.68x) so they never overflow."""
    est = sum(font_px * (1.12 if ord(ch) > 127 else 0.68) for ch in lbl)
    if est <= max_w or len(lbl) <= 6:
        return lbl
    out, acc = [], font_px * 1.12
    for ch in lbl:
        w = font_px * (1.12 if ord(ch) > 127 else 0.68)
        if acc + w > max_w:
            break
        out.append(ch)
        acc += w
    return ("".join(out).rstrip(" /-·,（(") + "…") if out else lbl[:6]


def geojson_to_svg(
    geojson_path: Path,
    output_path: Path,
    *,
    points_spec: Path | str | None = None,
    width: float = 360.0,
    height: float = 260.0,
    padding: float = 12.0,
    rdp_tol: float = 0.004,
    title: str = "",
    legend: str = "",
    slot_width: float = 320.0,
    slot_height: float = 220.0,
    min_pt: float = 9.0,
) -> dict[str, Any]:
    """Generic GeoJSON + optional scatter-points -> clean Classic-token native SVG + pre-build check_svg."""
    data = json.loads(geojson_path.read_text(encoding="utf-8-sig"))
    feats = data.get("features") if isinstance(data, dict) else []
    if not isinstance(feats, list):
        raise ValueError("geojson_to_svg requires a FeatureCollection with features[]")

    all_rings: list[list[tuple[float, float]]] = []
    for ft in feats:
        if isinstance(ft, dict) and isinstance(ft.get("geometry"), dict):
            all_rings.extend(_extract_geojson_rings(ft["geometry"]))
    if not all_rings:
        raise ValueError(f"no Polygon/MultiPolygon rings found in {geojson_path}")

    points: list[dict[str, Any]] = []
    if points_spec is not None and str(points_spec).strip():
        raw_ps = str(points_spec).strip()
        if raw_ps.startswith("[") or raw_ps.startswith("{"):
            parsed = json.loads(raw_ps)
        else:
            parsed = json.loads(Path(raw_ps).read_text(encoding="utf-8-sig"))
        points = parsed if isinstance(parsed, list) else list(parsed.get("points") or [])

    def _pt_lon_lat(pt: dict[str, Any]) -> tuple[float, float] | None:
        lon_v = pt.get("lon", pt.get("lng", pt.get("longitude", pt.get("x"))))
        lat_v = pt.get("lat", pt.get("latitude", pt.get("y")))
        if lon_v is None or lat_v is None:
            return None
        try:
            return float(lon_v), float(lat_v)
        except (TypeError, ValueError):
            return None

    valid_points: list[tuple[dict[str, Any], float, float]] = []
    for pt in points:
        if isinstance(pt, dict):
            ll = _pt_lon_lat(pt)
            if ll is not None:
                valid_points.append((pt, ll[0], ll[1]))

    xs = [p[0] for r in all_rings for p in r] + [lon for _, lon, _ in valid_points]
    ys = [p[1] for r in all_rings for p in r] + [lat for _, _, lat in valid_points]
    lon0, lon1 = min(xs), max(xs)
    lat0, lat1 = min(ys), max(ys)
    mid_lat = math.radians((lat0 + lat1) / 2.0)
    cos_lat = max(0.2, math.cos(mid_lat))

    # Reserve exact vertical space for optional title/legend with guaranteed >= min_pt font
    eff_scale = min(float(slot_width) / max(1.0, width), float(slot_height) / max(1.0, height))
    safe_font_px = max(13.0, math.ceil(((float(min_pt) + 0.5) / 0.75) / max(eff_scale, 1e-6)))
    top_pad = padding + (safe_font_px * 1.55 if title else 0.0)
    bot_pad = padding + (safe_font_px * 1.55 if legend else 0.0)
    inner_w = max(40.0, width - 2 * padding)
    inner_h = max(40.0, height - top_pad - bot_pad)

    geo_w = max(1e-6, (lon1 - lon0) * cos_lat)
    geo_h = max(1e-6, lat1 - lat0)
    map_scale = min(inner_w / geo_w, inner_h / geo_h)
    off_x = padding + (inner_w - geo_w * map_scale) / 2.0
    off_y = top_pad + (inner_h - geo_h * map_scale) / 2.0

    def _proj(lon: float, lat: float) -> tuple[float, float]:
        return (
            off_x + (lon - lon0) * cos_lat * map_scale,
            off_y + (lat1 - lat) * map_scale,
        )

    svg_lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" font-family="Arial, Helvetica, sans-serif">',
        f'<rect x="0" y="0" width="{width:g}" height="{height:g}" fill="#FFFFFF"/>',
    ]
    if title:
        svg_lines.append(
            f'<text x="{padding:g}" y="{padding + safe_font_px * 0.9:.1f}" font-size="{safe_font_px:g}" '
            f'font-weight="700" fill="#1E293B">{_xml_esc(title)}</text>'
        )

    kept_rings = 0
    for ring in all_rings:
        simp = _rdp(ring, rdp_tol)
        if len(simp) < 3:
            continue
        pts_xy = [_proj(lon, lat) for lon, lat in simp]
        # Skip micro-islands (< 2.5px span)
        rxs = [p[0] for p in pts_xy]
        rys = [p[1] for p in pts_xy]
        if (max(rxs) - min(rxs)) < 2.5 and (max(rys) - min(rys)) < 2.5:
            continue
        d_str = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts_xy) + " Z"
        svg_lines.append(f'<path d="{d_str}" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1.0"/>')
        kept_rings += 1

    # Auto-scale bubble radii from numeric value/count/swipes/weight when r is omitted,
    # and auto-emphasize a clear dominant hub (>= 3x median) when no explicit emphasis is set.
    def _pt_num(pt: dict[str, Any]) -> float | None:
        for k in ("value", "count", "swipes", "weight", "size"):
            if k in pt:
                v = _try_float(pt.get(k))
                if v is not None and v >= 0:
                    return v
        return None

    num_vals = [v for pt, _, _ in valid_points if (v := _pt_num(pt)) is not None]
    vmin = min(num_vals) if num_vals else 0.0
    vmax = max(num_vals) if num_vals else 0.0
    vspan = vmax - vmin
    sorted_vals = sorted(num_vals)
    vmed = sorted_vals[len(sorted_vals) // 2] if sorted_vals else 0.0
    has_explicit_emp = any(bool(pt.get("emphasis")) for pt, _, _ in valid_points)
    auto_hub_idx: int | None = None
    if not has_explicit_emp and len(num_vals) >= 3 and vmax > 0 and vmax >= max(1.0, vmed * 3.0):
        auto_hub_idx = max(range(len(valid_points)), key=lambda i: _pt_num(valid_points[i][0]) or -1.0)

    def _eff_r(pt: dict[str, Any], default_r: float) -> float:
        if "r" in pt and _try_float(pt.get("r")) is not None:
            return float(_try_float(pt.get("r")))
        return _point_scale_radius(_pt_num(pt), vmin, vspan, default_r)

    # Draw regular points first, then emphasized points & non-overlapping clamped labels on top
    reg_pts: list[tuple[dict[str, Any], float, float]] = []
    emp_pts: list[tuple[dict[str, Any], float, float]] = []
    for idx_pt, tup in enumerate(valid_points):
        pt, lon, lat = tup
        if pt.get("emphasis") or idx_pt == auto_hub_idx:
            if idx_pt == auto_hub_idx and not pt.get("label"):
                # Provide concise auto-label for dominant hub if code or short ASCII name exists
                code_s = str(pt.get("code") or "").strip()
                name_s = str(pt.get("name") or "").strip()
                v_hub = _pt_num(pt)
                v_tag = f" ({int(round(v_hub)):,})" if v_hub is not None and v_hub >= 100 else ""
                auto_lbl = (f"{code_s}{v_tag}" if code_s else (name_s[:20] + v_tag if name_s else "")).strip()
                if auto_lbl:
                    pt = dict(pt, label=auto_lbl)
            emp_pts.append((pt, lon, lat))
        else:
            reg_pts.append((pt, lon, lat))

    for pt, lon, lat in reg_pts:
        cx, cy = _proj(lon, lat)
        r_px = _eff_r(pt, 3.6)
        col = str(pt.get("color") or "#0077C8")
        svg_lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}" fill="#FFFFFF" stroke="{col}" stroke-width="1.3"/>')

    placed_labels: list[tuple[float, float, float, float]] = []
    if title:
        t_w = sum(safe_font_px * (0.95 if ord(ch) > 127 else 0.62) for ch in title)
        placed_labels.append((padding, padding, padding + t_w, padding + safe_font_px * 1.2))
    if legend:
        l_w = sum(safe_font_px * (0.95 if ord(ch) > 127 else 0.60) for ch in legend)
        ly_leg_top = height - padding * 0.65 - safe_font_px * 0.9
        placed_labels.append((padding, ly_leg_top, padding + l_w, height))

    def _overlaps_any(bx0: float, by0: float, bx1: float, by1: float) -> bool:
        return any(bx0 < ox1 + 3.0 and bx1 > ox0 - 3.0 and by0 < oy1 + 2.5 and by1 > oy0 - 2.5 for ox0, oy0, ox1, oy1 in placed_labels)

    for pt, lon, lat in emp_pts:
        cx, cy = _proj(lon, lat)
        r_px = max(6.0, _eff_r(pt, 6.5))
        col = str(pt.get("color") or "#0077C8")
        svg_lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px + 4.5:.1f}" fill="{col}" opacity="0.16"/>')
        svg_lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_px:.1f}" fill="{col}" stroke="#FFFFFF" stroke-width="1.6"/>')
        lbl = str(pt.get("label") or "").strip()
        if lbl:
            lbl = _fit_map_label(lbl, safe_font_px, max(72.0, inner_w * 0.56))
            est_w = sum(safe_font_px * (1.12 if ord(ch) > 127 else 0.68) for ch in lbl)
            dx = float(pt.get("dx", 10.0))
            dy = float(pt.get("dy", -6.0))
            step_y = safe_font_px * 1.25
            # Try right/left/above/below candidate offsets until completely collision-free
            candidates = [
                (cx + dx, cy + dy),
                (cx - est_w - 10.0, cy + dy),
                (cx + dx, cy + step_y),
                (cx - est_w - 10.0, cy + step_y),
                (cx + dx, cy - step_y),
                (cx - est_w - 10.0, cy - step_y),
            ]
            for mult in range(2, 8):
                candidates.append((cx + dx, cy + mult * step_y))
                candidates.append((cx + dx, cy - mult * step_y))
                candidates.append((cx - est_w - 10.0, cy + mult * step_y))
            chosen = None
            for cand_x, cand_y in candidates:
                lx = max(padding, min(width - padding - est_w - 6.0, cand_x))
                ly = max(top_pad + safe_font_px, min(height - bot_pad - 4.0, cand_y))
                b = (lx, ly - safe_font_px * 0.85, lx + est_w, ly + safe_font_px * 0.25)
                if not _overlaps_any(*b):
                    chosen = (lx, ly, b)
                    break
            if chosen is not None:
                lx, ly, b = chosen
                placed_labels.append(b)
                svg_lines.append(
                    f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="{safe_font_px:g}" font-weight="700" '
                    f'fill="{col}">{_xml_esc(lbl)}</text>'
                )

    if legend:
        ly_leg = height - padding * 0.65
        svg_lines.append(
            f'<text x="{padding:g}" y="{ly_leg:.1f}" font-size="{safe_font_px:g}" fill="#475569">{_xml_esc(legend)}</text>'
        )

    svg_lines.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(svg_lines) + "\n", encoding="utf-8")
    chk = check_svg(output_path, slot_width=slot_width, slot_height=slot_height, min_pt=min_pt)
    return {
        "valid": chk["valid"],
        "output_svg": str(output_path),
        "rings_drawn": kept_rings,
        "points_drawn": len(valid_points),
        "points_skipped": len(points) - len(valid_points),
        "safe_font_px": safe_font_px,
        "check_svg": chk,
    }
