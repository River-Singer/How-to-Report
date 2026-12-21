"""Explicit, repeatable external Excel (.xlsx) and CSV data refresh for author documents.

Pure Python standard library (zipfile + ElementTree + csv):
- Reads cell references (e.g. 'C5') or rectangular ranges (e.g. 'A1:D8') from .xlsx or .csv.
- Refuses missing files, missing sheets, out-of-bounds references, or uncached formula cells.
- Produces a new author revision plus a SHA-256 receipt listing every changed value.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import math
from pathlib import Path, PureWindowsPath
import re
from xml.etree import ElementTree as ET
import zipfile

from report_ppt import TemplateInputError

SCHEMA = "how-to-report.data-link-refresh.v1"
_CELL_RE = re.compile(r"^([A-Za-z]{1,3})(\d+)$")
_RANGE_RE = re.compile(r"^([A-Za-z]{1,3})(\d+):([A-Za-z]{1,3})(\d+)$")
_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


class DataLinkError(TemplateInputError):
    """Raised when an external Excel/CSV data link cannot be resolved cleanly."""


def _col_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def parse_cell_ref(ref: str) -> tuple[int, int]:
    m = _CELL_RE.match(str(ref).strip())
    if not m:
        raise DataLinkError(f"invalid cell reference {ref!r}; expected A1 notation")
    return int(m.group(2)) - 1, _col_to_index(m.group(1))


def parse_range_ref(ref: str) -> tuple[int, int, int, int]:
    m = _RANGE_RE.match(str(ref).strip())
    if not m:
        raise DataLinkError(f"invalid range reference {ref!r}; expected A1:D8 notation")
    r1, c1 = int(m.group(2)) - 1, _col_to_index(m.group(1))
    r2, c2 = int(m.group(4)) - 1, _col_to_index(m.group(3))
    if r1 > r2 or c1 > c2:
        raise DataLinkError(f"range {ref!r} must have top-left <= bottom-right")
    return r1, c1, r2, c2


def _coerce_value(raw: str):
    text = raw.strip()
    if text == "":
        return ""
    cleaned = text.replace(",", "")
    try:
        iv = int(cleaned)
        if str(iv) == cleaned or (cleaned.startswith("+") and str(iv) == cleaned[1:]):
            return iv
    except ValueError:
        pass
    try:
        fv = float(cleaned)
        if math.isfinite(fv):
            return int(fv) if fv.is_integer() and "." not in cleaned else fv
    except ValueError:
        pass
    return text


def _read_csv_grid(path: Path) -> dict[tuple[int, int], object]:
    grid = {}
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for r_idx, row in enumerate(csv.reader(fh)):
            for c_idx, cell in enumerate(row):
                grid[(r_idx, c_idx)] = _coerce_value(cell)
    return grid


def _read_xlsx_sheet(path: Path, sheet_name: str | None) -> tuple[str, dict[tuple[int, int], object]]:
    try:
        zf = zipfile.ZipFile(path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise DataLinkError(f"cannot open Excel workbook {path.name}: {exc}") from exc
    with zf:
        try:
            wb = ET.fromstring(zf.read("xl/workbook.xml"))
            rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        except (KeyError, ET.ParseError) as exc:
            raise DataLinkError(f"invalid .xlsx workbook structure in {path.name}: {exc}") from exc

        rel_map = {}
        for rel in rels.findall(f"{{{_NS_PKG_REL}}}Relationship"):
            rel_map[rel.get("Id")] = rel.get("Target", "")

        sheets = []
        for sh in wb.findall(f".//{{{_NS_MAIN}}}sheet"):
            name = sh.get("name", "")
            rid = sh.get(f"{{{_NS_REL}}}id")
            target = rel_map.get(rid, "").replace("\\", "/")
            clean_target = target.lstrip("/")
            if clean_target and not clean_target.startswith("xl/"):
                clean_target = "xl/" + clean_target
            sheets.append((name, clean_target))
        if not sheets:
            raise DataLinkError(f"workbook {path.name} has no worksheets")

        if sheet_name is None:
            chosen_name, chosen_target = sheets[0]
        else:
            match = next(((n, t) for n, t in sheets if n == sheet_name), None)
            if match is None:
                avail = ", ".join(n for n, _ in sheets)
                raise DataLinkError(f"worksheet {sheet_name!r} not found in {path.name}; available: {avail}")
            chosen_name, chosen_target = match

        shared_strings = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst.findall(f"{{{_NS_MAIN}}}si"):
                shared_strings.append("".join(t.text or "" for t in si.iter(f"{{{_NS_MAIN}}}t")))

        try:
            ws = ET.fromstring(zf.read(chosen_target))
        except (KeyError, ET.ParseError) as exc:
            raise DataLinkError(f"cannot read worksheet XML {chosen_target}: {exc}") from exc

        grid = {}
        for cell in ws.findall(f".//{{{_NS_MAIN}}}c"):
            ref = cell.get("r")
            if not ref:
                continue
            r_idx, c_idx = parse_cell_ref(ref)
            ctype = cell.get("t", "")
            formula = cell.find(f"{{{_NS_MAIN}}}f")
            val_node = cell.find(f"{{{_NS_MAIN}}}v")
            if ctype == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(f"{{{_NS_MAIN}}}t"))
                grid[(r_idx, c_idx)] = _coerce_value(text)
            elif ctype == "s":
                if val_node is None or val_node.text is None:
                    grid[(r_idx, c_idx)] = ""
                else:
                    idx = int(val_node.text)
                    grid[(r_idx, c_idx)] = shared_strings[idx] if 0 <= idx < len(shared_strings) else ""
            elif ctype == "b":
                grid[(r_idx, c_idx)] = (val_node is not None and val_node.text == "1")
            elif ctype == "str":
                grid[(r_idx, c_idx)] = val_node.text if val_node is not None and val_node.text is not None else ""
            elif ctype == "e":
                err = val_node.text if val_node is not None else "#ERR"
                raise DataLinkError(f"{path.name}!{chosen_name}!{ref}: Excel error cell {err}")
            else:
                if formula is not None and (val_node is None or val_node.text is None):
                    raise DataLinkError(
                        f"{path.name}!{chosen_name}!{ref}: formula cell has no cached value; save workbook in Excel first"
                    )
                if val_node is not None and val_node.text is not None:
                    grid[(r_idx, c_idx)] = _coerce_value(val_node.text)
    return chosen_name, grid


def read_table_source(path: Path, sheet: str | None = None) -> tuple[str, dict[tuple[int, int], object]]:
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        return _read_xlsx_sheet(path, sheet)
    if suffix == ".csv":
        if sheet:
            raise DataLinkError(f"{path.name}: CSV files do not have named sheets (remove 'sheet')")
        return "csv", _read_csv_grid(path)
    raise DataLinkError(f"unsupported data_link source format {suffix!r}; expected .xlsx or .csv")


def _resolve_source(rel_path: str, base_dir: Path) -> Path:
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise DataLinkError("data_link.source must be a nonempty path")
    p = Path(rel_path)
    if (p.is_absolute() or PureWindowsPath(rel_path).drive
            or any(ch in rel_path for ch in ("\x00", "\\"))
            or ".." in p.parts or rel_path.startswith("/")):
        raise DataLinkError(f"data_link.source must be a relative path inside base_dir without traversal: {rel_path!r}")
    try:
        from run_store import no_links
    except ModuleNotFoundError:
        import sys
        _shared = Path(__file__).resolve().parents[2] / "shared" / "scripts"
        if _shared.is_dir() and str(_shared) not in sys.path:
            sys.path.insert(0, str(_shared))
        from run_store import no_links
    root_raw = Path(base_dir).absolute()
    no_links(root_raw)
    root = root_raw.resolve(strict=True)
    cand_raw = root_raw / p
    no_links(cand_raw)
    resolved = cand_raw.resolve()
    if not resolved.is_relative_to(root):
        raise DataLinkError(f"data_link.source escapes base_dir: {rel_path!r}")
    if not resolved.is_file():
        raise DataLinkError(f"data_link source file not found: {resolved}")
    return resolved


def _find_chart_node(doc: dict, page_id: str, block_id: str) -> dict:
    page = next((p for p in doc.get("pages", []) if isinstance(p, dict) and p.get("id") == page_id), None)
    if page is None:
        raise DataLinkError(f"chart_table target page {page_id!r} not found")
    stack = list(page.get("blocks", [])) + ([page["layout"]] if isinstance(page.get("layout"), dict) else [])
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        if node.get("id") == block_id:
            return node
        for k in ("items", "children"):
            if isinstance(node.get(k), list):
                stack.extend(node[k])
    raise DataLinkError(f"chart_table target block {block_id!r} not found on page {page_id!r}")


def refresh_document_links(document: dict, base_dir: Path) -> tuple[dict, dict]:
    """Read all declared data_links from external .xlsx/.csv files and return (updated_doc, receipt)."""
    links = document.get("data_links")
    if not isinstance(links, list) or not links:
        raise DataLinkError("document has no data_links array to refresh")
    updated = copy.deepcopy(document)
    facts = updated.setdefault("facts", {})
    source_meta = {}
    changes = []
    unchanged = 0
    cache: dict[tuple[Path, str | None], tuple[str, dict]] = {}

    for idx, link in enumerate(links):
        where = f"data_links[{idx}]"
        if not isinstance(link, dict):
            raise DataLinkError(f"{where}: expected object")
        lid = str(link.get("id") or f"link-{idx + 1}")
        src_path = _resolve_source(link.get("source"), base_dir)
        rel_key = link["source"]
        if rel_key not in source_meta:
            raw = src_path.read_bytes()
            source_meta[rel_key] = {
                "resolved": str(src_path),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
            }
        sheet = link.get("sheet")
        ck = (src_path, sheet)
        if ck not in cache:
            cache[ck] = read_table_source(src_path, sheet)
        resolved_sheet, grid = cache[ck]

        kind = link.get("kind") or ("fact_cell" if "cell" in link else ("chart_table" if "target" in link else "fact_pairs"))
        if kind == "fact_cell":
            fact_id = link.get("fact")
            if not isinstance(fact_id, str) or fact_id not in facts:
                raise DataLinkError(f"{where}: target fact {fact_id!r} does not exist in document.facts")
            if "derived" in facts[fact_id]:
                raise DataLinkError(f"{where}: cannot overwrite derived fact {fact_id!r}")
            r, c = parse_cell_ref(link.get("cell", ""))
            if (r, c) not in grid:
                raise DataLinkError(f"{where}: cell {link['cell']!r} is empty in {src_path.name}!{resolved_sheet}")
            new_val = grid[(r, c)]
            old_val = facts[fact_id].get("value")
            if new_val != old_val:
                facts[fact_id]["value"] = new_val
                changes.append({"link_id": lid, "kind": kind, "source": rel_key, "sheet": resolved_sheet,
                                "ref": link["cell"], "target": f"facts.{fact_id}", "before": old_val, "after": new_val})
            else:
                unchanged += 1
        elif kind == "fact_pairs":
            r1, c1, r2, c2 = parse_range_ref(link.get("range", ""))
            if c2 - c1 < 1:
                raise DataLinkError(f"{where}: fact_pairs range requires at least 2 columns (fact_id, value)")
            for r in range(r1, r2 + 1):
                key = str(grid.get((r, c1), "")).strip()
                if not key:
                    continue
                if key not in facts:
                    raise DataLinkError(f"{where}: row {r + 1} fact ID {key!r} not found in document.facts")
                if "derived" in facts[key]:
                    raise DataLinkError(f"{where}: cannot overwrite derived fact {key!r}")
                if (r, c1 + 1) not in grid:
                    raise DataLinkError(f"{where}: row {r + 1} value cell is empty for fact {key!r}")
                new_val = grid[(r, c1 + 1)]
                old_val = facts[key].get("value")
                if new_val != old_val:
                    facts[key]["value"] = new_val
                    changes.append({"link_id": lid, "kind": kind, "source": rel_key, "sheet": resolved_sheet,
                                    "ref": f"row {r + 1}", "target": f"facts.{key}", "before": old_val, "after": new_val})
                else:
                    unchanged += 1
        elif kind == "chart_table":
            target = link.get("target")
            if not isinstance(target, dict) or not target.get("page_id") or not target.get("block_id"):
                raise DataLinkError(f"{where}: chart_table requires target {{page_id, block_id}}")
            r1, c1, r2, c2 = parse_range_ref(link.get("range", ""))
            if r2 - r1 < 1 or c2 - c1 < 1:
                raise DataLinkError(f"{where}: chart_table range requires header row + >=1 data row and >=2 columns")
            node = _find_chart_node(updated, target["page_id"], target["block_id"])
            chart_data = node.get("element", {}).get("data") if isinstance(node.get("element"), dict) else node.get("data")
            if not isinstance(chart_data, dict):
                raise DataLinkError(f"{where}: target block {target['block_id']!r} has no chart data object")
            series_names = [str(grid.get((r1, c), "")).strip() for c in range(c1 + 1, c2 + 1)]
            if any(not n for n in series_names):
                raise DataLinkError(f"{where}: chart_table header row contains blank series name")
            categories = []
            series_vals = [[] for _ in series_names]
            for r in range(r1 + 1, r2 + 1):
                cat = str(grid.get((r, c1), "")).strip()
                if not cat:
                    continue
                categories.append(cat)
                for s_i, c in enumerate(range(c1 + 1, c2 + 1)):
                    val = grid.get((r, c))
                    if not isinstance(val, (int, float)) or isinstance(val, bool):
                        raise DataLinkError(f"{where}: non-numeric chart value {val!r} at row {r + 1}, col {c + 1}")
                    series_vals[s_i].append(val)
            new_series = [{"name": n, "values": vals} for n, vals in zip(series_names, series_vals)]
            before = {"categories": chart_data.get("categories"), "series": chart_data.get("series")}
            after = {"categories": categories, "series": new_series}
            if before != after:
                chart_data["categories"] = categories
                chart_data["series"] = new_series
                changes.append({"link_id": lid, "kind": kind, "source": rel_key, "sheet": resolved_sheet,
                                "ref": link["range"], "target": f"{target['page_id']}/{target['block_id']}",
                                "before": before, "after": after})
            else:
                unchanged += 1
        else:
            raise DataLinkError(f"{where}: unsupported data_link kind {kind!r}")

    updated["revision"] = int(updated.get("revision", 1)) + 1
    receipt = {
        "schema": SCHEMA,
        "project_id": updated.get("project_id"),
        "previous_revision": document.get("revision"),
        "new_revision": updated["revision"],
        "sources": source_meta,
        "changed_count": len(changes),
        "unchanged_count": unchanged,
        "changes": changes,
    }
    return updated, receipt
