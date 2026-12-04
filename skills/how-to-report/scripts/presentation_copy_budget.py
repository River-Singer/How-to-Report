"""Count visible slide copy so each page keeps one claim, one main visual and little text.

The budget is advisory: it never blocks a build. It counts non-whitespace characters an
audience actually reads on the slide (titles, labels, table cells, block text and canvas_svg
<text>), excluding source footers, speaker notes and author-only fields.
"""
from __future__ import annotations

from pathlib import Path
import re
from xml.etree import ElementTree

RECOMMENDED_MAX = 200
LIMIT = 260

# Author-only, structural or duplicated fields that never add new visible copy.
SKIP_KEYS = frozenset({
    "id", "block", "type", "kind", "intent", "job", "notes", "svg_path", "svg", "alt",
    "accent", "accent_color", "highlight", "highlight_color", "fallback", "layout_version",
    "source_ref", "content_ref", "relation_ref", "ref", "role", "sizing", "align", "justify",
    "align_self", "justify_self", "surface", "fill", "stroke", "connector_style", "paint_order",
    "metadata", "icon", "variant", "style", "tone", "preset", "chart_asset", "asset", "asset_id",
    "format", "column_alignments", "design_brief", "message_contract", "audience_handoff",
})
PAGE_SKIP_KEYS = frozenset({"id", "kind", "intent", "job", "notes", "padding", "gap", "design_brief"})
FOOTER_BLOCKS = frozenset({"source_footer"})


def _count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _svg_markup(element: dict, base: Path | None) -> str | None:
    if isinstance(element.get("svg"), str):
        return element["svg"]
    rel = element.get("svg_path")
    if isinstance(rel, str) and base is not None:
        path = (base / rel)
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return None


def _svg_chars(element: dict, base: Path | None) -> int:
    markup = _svg_markup(element, base)
    if not markup:
        return 0
    try:
        root = ElementTree.fromstring(markup)
    except ElementTree.ParseError:
        return 0
    total = 0
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "text":
            total += _count("".join(node.itertext()))
    return total


def _walk(node, base: Path | None, acc: dict) -> None:
    if isinstance(node, dict):
        if node.get("block") in FOOTER_BLOCKS:
            return
        if node.get("type") == "canvas_svg":
            acc["svg"] += _svg_chars(node, base)
            return
        for key, value in node.items():
            if key in SKIP_KEYS:
                continue
            if isinstance(value, str):
                acc["text"] += _count(value)
            else:
                _walk(value, base, acc)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, str):
                acc["text"] += _count(item)
            else:
                _walk(item, base, acc)


def page_copy(page: dict, base: Path | None = None) -> dict:
    acc = {"text": 0, "svg": 0}
    for key, value in page.items():
        if key in PAGE_SKIP_KEYS:
            continue
        if isinstance(value, str):
            if key not in SKIP_KEYS:
                acc["text"] += _count(value)
        else:
            _walk(value, base, acc)
    total = acc["text"] + acc["svg"]
    status = "ok" if total <= RECOMMENDED_MAX else ("dense" if total <= LIMIT else "over")
    return {"page_id": page.get("id"), "visible_chars": total, "svg_chars": acc["svg"], "status": status}


def copy_budget(document: dict, base: Path | None = None) -> dict:
    pages = [page_copy(p, base) for p in document.get("pages", []) if isinstance(p, dict)]
    over = [p["page_id"] for p in pages if p["status"] == "over"]
    return {
        "recommended_max": RECOMMENDED_MAX,
        "limit": LIMIT,
        "scope": "visible slide copy excluding source footers and speaker notes; advisory, never blocks build",
        "pages": pages,
        "over_limit_pages": over,
        "advice": ("split the page or move the argument into a canvas_svg diagram with short labels"
                   if over else None),
    }
