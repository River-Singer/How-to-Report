"""Audience observations for computed SVG. The exported slide is checked afresh."""
from __future__ import annotations

from fractions import Fraction
import re
from xml.etree import ElementTree as ET

from pptx_copy_rules import (
    EN_LIMIT_WORDS, RECOMMENDED_MAX, classify_copy, count, count_words,
    detect_language_profile, is_backup_page, source_exclusion, source_footer_ids, verbatim_reason,
)
from pptx_visibility import Layer, coverage


def _number(value: str) -> Fraction:
    if not re.fullmatch(r"[-+]?\d{1,10}(?:\.\d{1,12})?(?:px)?", value):
        raise ValueError("unsupported SVG coordinate")
    return Fraction(value.removesuffix("px"))


def _layer(node, tag, idx):
    key = node.get("id") or f"element-{idx}"
    try:
        x, y = _number(node.get("x", "0")), _number(node.get("y", "0"))
        if tag == "rect":
            width, height = _number(node.get("width", "0")), _number(node.get("height", "0"))
            if (min(width, height) > 0 and _number(node.get("rx", "0")) == _number(node.get("ry", "0")) == 0
                    and re.fullmatch("#[a-fA-F0-9]{6}", node.get("fill", ""))):
                return Layer(key, (), (x, y, x + width, y + height), "opaque")
        elif (tag == "text" and not len(node) and node.text and node.text.strip()
              and node.get("fill") != "none" and not any(k in node.attrib for k in
                  ("dx", "dy", "rotate", "letter-spacing", "textLength", "writing-mode", "dominant-baseline"))):
            em = _number(node.get("font-size", "0"))
            if em > 0:
                # Only a candidate: broad bounds for a simple one-line label.
                width = em * len(node.text) * Fraction(5, 4)
                shift = {"start": 0, "middle": width / 2, "end": width}[node.get("text-anchor", "start")]
                left = x - shift
                return Layer(key, (), (left - em / 4, y - em * 3 / 2,
                                        left + width + em / 4, y + em / 2), "none", True)
    except (ValueError, KeyError):
        pass
    return None


def _collect(root: ET.Element, *, check_frames: bool, page=None):
    chunks: list[str] = []
    footers = source_footer_ids(page or {})
    try:
        height = _number(root.get("viewBox", "").split()[3])
    except (IndexError, ValueError):
        height = None
    layers: list[Layer] = []

    def visit(node, supported):
        tag = node.tag.rsplit("}", 1)[-1]
        if (tag in {"defs", "metadata", "clipPath", "mask", "symbol"}
                or node.get("data-pptx-layer") in {"master", "layout"}
                or node.get("data-pptx-shape-scope") in {"master", "layout"}
                or node.get("display") == "none" or node.get("visibility") == "hidden"
                or node.get("opacity") == "0"):
            return
        supported = (supported and not any(
            k in node.attrib for k in ("transform", "filter", "style", "class", "clip-path", "mask"))
            and all(node.get(k, "1") in {"1", "1.0"} for k in ("opacity", "fill-opacity")))
        if tag == "text":
            line = "".join(node.itertext()).strip()
            try:
                top = _number(node.get("y", "")) if supported else None
            except ValueError:
                top = None
            if not source_exclusion(line, footer=node.get("id") in footers, top=top, bottom=top, height=height):
                chunks.append(line)
        if check_frames and supported and tag in {"text", "rect"}:
            layer = _layer(node, tag, len(layers))
            if layer is not None:
                layers.append(layer)
        if tag != "text":
            for child in node:
                visit(child, supported)

    visit(root, True)
    return chunks, layers


def count_rendered_svg_chars(root: ET.Element) -> int:
    """Count rendered text runs without claiming pixel visibility."""
    chunks, _ = _collect(root, check_frames=False)
    return sum(map(count, chunks))


def svg_observations(root: ET.Element, page: dict) -> dict:
    chunks, layers = _collect(root, check_frames=True, page=page)
    chars = sum(map(count, chunks))
    words = sum(map(count_words, chunks))
    language = detect_language_profile(chunks)
    exemption = verbatim_reason(page)
    page_section = "backup" if is_backup_page(page) else "main"
    measured = classify_copy(chars, words, language, bool(exemption), section=page_section)
    frames = coverage(layers)
    predicted = [{"target": row["target"]["native_id"],
                  "masks": [ref["native_id"] for ref in row["masks"]]} for row in frames["occlusions"]]
    advisories, blockers = [], []
    if language == "en" and measured["copy_level"] == "over":
        advisories.append({"page_id": page["id"], "category": "copy_over_words",
                           "words": words, "limit": EN_LIMIT_WORDS})
    if measured["exceeds_user_200_limit"]:
        lim = int(measured.get("char_limit") or RECOMMENDED_MAX)
        blockers.append({"category": "copy_over_200", "page_id": page["id"],
                         "rendered_svg_chars": chars, "limit": lim,
                         "summary": f"试排正文 {chars} 字，超过 {lim} 字，请去重、转图或拆页。"})
    for row in predicted:
        blockers.append({"category": "text_frame_occluded", "page_id": page["id"], **row,
                         "summary": f"试排标签 {row['target']} 疑似被后绘矩形覆盖。先检查层序，再复核导出文件。"})
    return {"stage": "rendered_svg", "rendered_svg_chars": chars, "rendered_svg_words": words,
            "language_profile": language, "verbatim_reason": exemption, **measured,
            "occlusions": predicted, "blockers": blockers, "advisories": advisories,
            "inspection_budget_exhausted": any(
                "inspection_budget_exhausted" in row["reasons"] for row in frames["unresolved"]),
            "scope": "Simple SVG label and rectangle estimates. Final PPTX not measured."}
