"""Shared copy units and thresholds for HTR authoring and independent audits."""
from __future__ import annotations

import re

RECOMMENDED_MAX = 200  # Retained name. This is the audience hard line for Main slides.
BACKUP_RECOMMENDED_MAX = 260  # User-approved (2026-12-22) relaxed limit for section='backup' reference slides.
LIMIT = 260           # Historical severity band (dense vs over).
EN_RECOMMENDED_MAX_WORDS = 95
BACKUP_EN_RECOMMENDED_MAX_WORDS = 125
EN_LIMIT_WORDS = 125
SOURCE_LINE_RE = re.compile(r"^\s*(?:来源|数据来源|资料来源|Source|Sources)\s*[:：]", re.IGNORECASE)
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*|[\u4e00-\u9fff\u3400-\u4dbf]")
# Option A (2026-12-22): Pure chart data chrome (axis ticks, bar/line numbers, percentages, bin ranges, short units)
# and pure numeric/short-header table cells are counted in `data_chrome_chars`, separate from `narrative_chars`.
_UNIT_SUFFIX = r"(?:\s*(?:%|‰|pp|pts?|k|K|M|B|万|亿|千|元|点|人|席|个|天|日|月|年|倍|次|项|条|单|台|辆|户))?(?:/(?:人|月|年|天|日|次|点|席|户|单))*"
_PURE_DATA_VALUE_RE = re.compile(
    rf"^[\(（]?[<>≤≥≈~+\-−±]?\s*\d[\d,\.]*{_UNIT_SUFFIX}"
    rf"(?:\s*[-–—~至/]\s*[<>≤≥≈~+\-−±]?\s*\d[\d,\.]*{_UNIT_SUFFIX})?[\)）]?$",
    re.IGNORECASE,
)
_SHORT_AXIS_UNIT_OR_LEGEND_RE = re.compile(
    r"^(?:—|-|–|N/A|NA|%|‰|人|点|万|万元|元|席|个|天|月|年|占比|累计|人数|金额|单价|合计|小计|总计|本年|明年|"
    r"点/月|元/年|元/月|元/点|人/月|万点|亿元|RMB|USD|E1|E3|E5|P0|P1|P2|Q[1-4]|FY\d{2,4}|\d{2,4}/\d{1,2}(?:[-–—]\d{2,4}/\d{1,2})?)$",
    re.IGNORECASE,
)
_SENTENCE_PUNCT_RE = re.compile(r"[，。；！？：:;,!?]")


def is_data_chrome_token(text: str, *, in_table: bool = False) -> bool:
    """Return True if a rendered text run is pure chart/table numeric chrome rather than narrative prose.

    Preserves strict anti-text-wall enforcement: any prose sentence, >8-char descriptive table cell,
    or text containing sentence punctuation always counts toward `narrative_chars`.
    """
    s = (text or "").strip()
    if not s:
        return False
    compact = re.sub(r"\s+", "", s)
    if not compact:
        return False
    if _PURE_DATA_VALUE_RE.match(compact) or _SHORT_AXIS_UNIT_OR_LEGEND_RE.match(compact):
        return True
    if in_table:
        # Short pure table headers or atomic chart/table label cells (<=10 non-ws chars, no sentence punctuation)
        if len(compact) <= 10 and not _SENTENCE_PUNCT_RE.search(compact):
            return True
    return False


def split_narrative_and_chrome(items: list[tuple[str, bool]]) -> dict:
    """Partition visible text segments `(text, in_table)` into narrative prose vs pure data chrome."""
    narr_chunks: list[str] = []
    chrome_chunks: list[str] = []
    for txt, in_tbl in items:
        if not isinstance(txt, str) or not txt.strip():
            continue
        if is_data_chrome_token(txt, in_table=in_tbl):
            chrome_chunks.append(txt)
        else:
            narr_chunks.append(txt)
    all_chunks = narr_chunks + chrome_chunks
    total_chars = sum(count(t) for t in all_chunks)
    total_words = sum(count_words(t) for t in all_chunks)
    narrative_chars = sum(count(t) for t in narr_chunks)
    narrative_words = sum(count_words(t) for t in narr_chunks)
    data_chrome_chars = sum(count(t) for t in chrome_chunks)
    return {
        "total_chars": total_chars,
        "total_words": total_words,
        "narrative_chars": narrative_chars,
        "narrative_words": narrative_words,
        "data_chrome_chars": data_chrome_chars,
        "all_chunks": all_chunks,
        "narrative_chunks": narr_chunks,
    }


def count(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def count_words(text: str) -> int:
    return len(_WORD_TOKEN_RE.findall(text or ""))


def detect_language_profile(texts: list[str]) -> str:
    joined = " ".join(t for t in texts if isinstance(t, str))
    cjk = len(CJK_RE.findall(joined))
    latin = len(_LATIN_CHAR_RE.findall(joined))
    return "en" if latin >= 20 and (cjk / max(1, cjk + latin)) < 0.20 else "zh"


def _authored_blocks(page: dict):
    """Follow lower_ui_node branches. A raw layout leaf is independent body content."""
    roots = page.get("blocks", [page.get("layout")])
    queue = list(roots) if isinstance(roots, list) else []
    while queue:
        node = queue.pop()
        if not isinstance(node, dict):
            continue
        kind, block = node.get("type"), node.get("block")
        if kind in ("column", "row", "grid", "overlay"):
            children = node.get("children")
        elif kind == "leaf":
            yield None, node
            continue
        elif kind in ("split", "stack") or block in ("split", "stack"):
            children = node.get("items")
        else:
            yield block.removeprefix("ui.") if isinstance(block, str) else None, node
            continue
        if isinstance(children, list):
            queue.extend(children)


def form_only_body(page: dict) -> bool:
    """A form may retain its page header and footer, never an unrelated body block."""
    body = {block for block, _ in _authored_blocks(page) if block not in ("slide_header", "source_footer")}
    return body == {"form_template"}


def verbatim_reason(page: dict) -> str | None:
    """An explicit page declaration takes precedence over automatic form recognition."""
    if page.get("verbatim_artifact") is True:
        return "verbatim_artifact"
    return "ui.form_template" if form_only_body(page) else None


def source_footer_ids(page: dict) -> set[str]:
    """Source footer can lower to one text leaf or a pair under its own grid."""
    found = set()
    for block, entry in _authored_blocks(page):
        if block == "source_footer" and entry.get("id"):
            bid = str(entry["id"])
            found.update({bid + "--text", bid + "--right"} if entry.get("right_text") else {bid})
    return found


def source_exclusion(value: str, *, footer: bool, top=None, bottom=None, height=None) -> str | None:
    """A source prefix alone cannot exempt an ordinary paragraph in the slide body.

    Without reliable height or placement the count is a lower bound, and the
    ambiguous source candidate is disclosed separately. The bottom fifth is
    only a region heuristic, not evidence of the author's intent.
    """
    if footer:
        return "declared_footer"
    if not SOURCE_LINE_RE.match(value):
        return None
    if top is None or bottom is None or not height:
        return "unlocated_source"
    if top * 5 >= height * 4 and bottom <= height:
        return "bottom_source_candidate"
    return None


def is_backup_page(page: dict | None) -> bool:
    """Return True when page is explicitly marked as a backup/appendix reference slide."""
    if not isinstance(page, dict):
        return False
    sec = str(page.get("section") or "").strip().lower()
    if sec in {"backup", "appendix"}:
        return True
    role = str(page.get("page_role") or "").strip().lower()
    if role in {"backup", "divider"}:
        return True
    return str(page.get("intent") or "").strip().lower() == "appendix"


def classify_copy(chars: int, words: int, language: str, exempt: bool, *, section: str | None = None) -> dict:
    """Keep density descriptive and the user limit independent of that band.

    Main slides enforce <=200 zh chars (<=95 EN words); section='backup' reference
    slides allow <=260 zh chars (<=125 EN words) per 2026-12-22 user decision.
    """
    english = language == "en"
    is_backup = str(section or "").strip().lower() in {"backup", "appendix"}
    value = words if english else chars
    if english:
        low = BACKUP_EN_RECOMMENDED_MAX_WORDS if is_backup else EN_RECOMMENDED_MAX_WORDS
        high = EN_LIMIT_WORDS
    else:
        low = BACKUP_RECOMMENDED_MAX if is_backup else RECOMMENDED_MAX
        high = LIMIT
    level = "ok" if value <= low else ("dense" if value <= high else "over")
    if exempt and (value > low or (english and chars > LIMIT)):
        level = line = "verbatim_exempt"
    elif english:
        line = "en_word_budget_ok" if value <= low else "en_word_budget_exceeded"
    else:
        if value <= low:
            line = "compliant_backup_le_260" if (is_backup and value > RECOMMENDED_MAX) else "compliant_le_200"
        else:
            line = "exceeds_260_backup_hard_line" if is_backup else "exceeds_200_hard_line"
    return {"copy_level": level, "user_hard_line_status": line, "char_limit": low,
            "exceeds_user_200_limit": line in {"exceeds_200_hard_line", "exceeds_260_backup_hard_line"}}
