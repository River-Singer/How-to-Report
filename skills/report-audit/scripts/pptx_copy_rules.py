"""Shared copy units and thresholds for HTR authoring and independent audits."""
from __future__ import annotations

import json
from pathlib import Path
import re

RECOMMENDED_MAX = 200  # Retained name. This is the audience hard line for Main slides.
BACKUP_RECOMMENDED_MAX = 260  # User-approved (2026-12-22) relaxed limit for section='backup' reference slides.
LIMIT = 260           # Historical severity band (dense vs over).
EN_RECOMMENDED_MAX_WORDS = 95
BACKUP_EN_RECOMMENDED_MAX_WORDS = 125
EN_LIMIT_WORDS = 125

# User-approved (2026-12-28 · v1.1 Decision 11) orthogonal copy-budget profiles by reading mode:
# Default (`executive_speech`) preserves the strict <=200 Main / <=260 Backup hard line unchanged.
COPY_PROFILES: dict[str, dict[str, int]] = {
    "executive_speech": {
        "zh_main": RECOMMENDED_MAX,
        "zh_backup": BACKUP_RECOMMENDED_MAX,
        "en_main": EN_RECOMMENDED_MAX_WORDS,
        "en_backup": BACKUP_EN_RECOMMENDED_MAX_WORDS,
    },
    "advisory_readahead": {
        "zh_main": 380,
        "zh_backup": 440,
        "en_main": 180,
        "en_backup": 210,
    },
    "playbook_manual": {
        "zh_main": 520,
        "zh_backup": 580,
        "en_main": 250,
        "en_backup": 280,
    },
}
DEFAULT_COPY_PROFILE = "executive_speech"
_COPY_PROFILE_ALIASES: dict[str, str] = {
    "executive": "executive_speech",
    "speech": "executive_speech",
    "default": "executive_speech",
    "advisory": "advisory_readahead",
    "readahead": "advisory_readahead",
    "consulting": "advisory_readahead",
    "teaching": "advisory_readahead",
    "training": "advisory_readahead",
    "course": "advisory_readahead",
    "playbook": "playbook_manual",
    "manual": "playbook_manual",
    "handbook": "playbook_manual",
}


def resolve_copy_profile(source: dict | str | None) -> str:
    """Resolve active copy-budget profile from brief/document/page or string; strictly defaults to executive_speech."""
    raw = ""
    if isinstance(source, str):
        raw = source.strip().lower()
    elif isinstance(source, dict):
        brief = source.get("brief") if isinstance(source.get("brief"), dict) else source
        if isinstance(brief, dict):
            raw = str(brief.get("copy_profile") or brief.get("reading_mode") or "").strip().lower()
    if not raw:
        return DEFAULT_COPY_PROFILE
    if raw in COPY_PROFILES:
        return raw
    return _COPY_PROFILE_ALIASES.get(raw, DEFAULT_COPY_PROFILE)


def profile_char_limit(copy_profile: str | None = None, *, section: str | None = None, language: str = "zh") -> int:
    prof = resolve_copy_profile(copy_profile)
    spec = COPY_PROFILES[prof]
    is_backup = str(section or "").strip().lower() in {"backup", "appendix"}
    if language == "en":
        return spec["en_backup"] if is_backup else spec["en_main"]
    return spec["zh_backup"] if is_backup else spec["zh_main"]


def load_mandate_file(base_dir: Path | str | None) -> dict:
    """Load optional living `mandate.json` sidecar sitting beside author.json / build dir."""
    if base_dir is None:
        return {}
    p = Path(base_dir)
    cand = p if p.is_file() else (p / "mandate.json")
    if not cand.is_file():
        return {}
    try:
        data = json.loads(cand.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def resolve_compliance_guardrails(document: dict | None, base_dir: Path | str | None = None) -> dict:
    """Merge brief.compliance_guardrails with optional sidecar mandate.json (deduplicated)."""
    brief = document.get("brief") if isinstance(document, dict) and isinstance(document.get("brief"), dict) else {}
    raw_b = brief.get("compliance_guardrails") if isinstance(brief.get("compliance_guardrails"), dict) else {}
    raw_m = load_mandate_file(base_dir)
    if isinstance(raw_m.get("compliance_guardrails"), dict):
        merged_m = {**raw_m, **raw_m["compliance_guardrails"]}
    else:
        merged_m = raw_m

    def _merge_str_list(key: str) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for src in (raw_b, merged_m):
            vals = src.get(key)
            if isinstance(vals, list):
                for item in vals:
                    s = str(item or "").strip()
                    if s and s not in seen:
                        seen.add(s)
                        out.append(s)
        return out

    case_sensitive = bool(raw_b.get("case_sensitive") or merged_m.get("case_sensitive"))
    return {
        "forbidden_terms": _merge_str_list("forbidden_terms"),
        "exempt_contexts": _merge_str_list("exempt_contexts"),
        "boundary_rules": _merge_str_list("boundary_rules"),
        "audience_mandates": _merge_str_list("audience_mandates"),
        "self_proof_images": _merge_str_list("self_proof_images"),
        "case_sensitive": case_sensitive,
        "has_mandate_file": bool(raw_m),
    }
SOURCE_LINE_RE = re.compile(
    r"^\s*(?:来源|数据来源|资料来源|参照|参考|口径|说明|注|备注|Source|Sources|Reference|References|Ref|Note|Notes|Benchmark|Benchmarks)\s*[:：]",
    re.IGNORECASE,
)
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*|[\u4e00-\u9fff\u3400-\u4dbf]")
# Option A (2026-12-22) + Arithmetic Formula Chrome Split (2026-12-24):
# Pure chart data chrome (axis ticks, bar/line numbers, percentages, bin ranges, short units),
# pure numeric/short-header table cells, and pure arithmetic formula expressions (e.g.
# `5,200 × (793 − 1,700) = −471.6 万`, `99 万 ÷ 2,000 万 = 0.0495 元/点`, `RMB 13,616,400 − 5,340,250 = RMB 8,276,150`)
# are counted in `data_chrome_chars`, separate from `narrative_chars`.
_UNIT_SUFFIX = r"(?:\s*(?:%|‰|pp|pts?|k|K|M|B|万点?|亿元?|千|元|点|人|席|个|天|日|月|年|倍|次|项|条|单|台|辆|户))?(?:/(?:人|月|年|天|日|次|点|席|户|单|yr|mo|pts?|user|seat|d))*"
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

# Pure arithmetic operand & expression grammar (2026-12-24):
# - Requires >=2 numeric operands connected by explicit binary math operators (`×`, `÷`, `+`, `−`, `=`, `≈`,
#   or whitespace-flanked ASCII `-`, `*`, `/` so dates like `2026-06-01`, ranges like `10-11`, and units like
#   `元/点` are NEVER misclassified as arithmetic expressions).
# - Uses `(?<![A-Za-z0-9_])` lookbehind so alphanumeric IDs like `E3`, `R1`, `FY26` are never split.
_ARITH_CURR_PRE = r"(?:(?:RMB|USD|CNY|EUR|HKD)\s+|[¥￥$€£]\s*)?"
_ARITH_UNIT = (
    r"(?:(?:\s*(?:%|‰|pp|万点?|亿元?|千|元|点|人|席|个|天|日|月|年|倍|次|项|条|单|台|辆|户)"
    r"|\s+(?:pts?|k|K|M|B)\b|(?:pts?|k|K|M|B)\b)"
    r"(?:/(?:人|月|年|天|日|次|点|席|户|单|yr|mo|pts?|user|seat|d))*"
    r"|(?:/(?:人|月|年|天|日|次|点|席|户|单|yr|mo|pts?|user|seat|d))+)"
)
_ARITH_NUM = rf"{_ARITH_CURR_PRE}[+\-−±]?\d[\d,]*(?:\.\d+)?(?:{_ARITH_UNIT})?"
_ARITH_OP = r"(?:\s*[+×÷=≈−]\s*|\s+[-*/]\s+)"
_ARITH_ATOM = rf"(?:[\(（]\s*{_ARITH_NUM}(?:{_ARITH_OP}{_ARITH_NUM})*\s*[\)）]|{_ARITH_NUM})"
_PURE_ARITHMETIC_FULL_RE = re.compile(
    rf"^\s*{_ARITH_ATOM}(?:{_ARITH_OP}{_ARITH_ATOM})+\s*$",
    re.IGNORECASE,
)
_INLINE_ARITHMETIC_RE = re.compile(
    rf"(?<![A-Za-z0-9_]){_ARITH_ATOM}(?:{_ARITH_OP}{_ARITH_ATOM})+(?![A-Za-z0-9_])",
    re.IGNORECASE,
)


_DIMENSION_SHORTHAND_RE = re.compile(r"^\s*\d{1,4}\s*[×xX]\s*\d{1,4}\s*$")


def is_pure_arithmetic_expression(text: str) -> bool:
    """Return True if *text* is strictly a pure numeric arithmetic expression (no prose)."""
    s = (text or "").strip()
    if not s:
        return False
    # Reject bare dimension/schedule shorthands such as `7×24`, `16×9`, `2×2`
    if _DIMENSION_SHORTHAND_RE.match(s):
        return False
    # Reject any sentence punctuation (allowing digit-thousands commas like 5,200)
    if re.search(r"[，。；！？：:;!?]|(?<!\d),(?!\d)", s):
        return False
    return bool(_PURE_ARITHMETIC_FULL_RE.match(s))


def extract_inline_arithmetic(text: str) -> tuple[str, list[str]]:
    """Split embedded pure arithmetic equations (containing `=` or `≈`) out of a prose run
    while conserving every character and never touching shorthands like `7×24` or `16×9`."""
    if not isinstance(text, str) or not text.strip():
        return text, []
    found: list[str] = []
    parts: list[str] = []
    pos = 0
    for m in _INLINE_ARITHMETIC_RE.finditer(text):
        span = m.group(0)
        if ("=" not in span and "≈" not in span) or not is_pure_arithmetic_expression(span):
            continue
        parts.append(text[pos:m.start()])
        found.append(span)
        pos = m.end()
    if not found:
        return text, []
    parts.append(text[pos:])
    return "".join(parts), found


def is_data_chrome_token(text: str, *, in_table: bool = False) -> bool:
    """Return True if a rendered text run is pure chart/table numeric chrome or pure arithmetic formula
    rather than narrative prose.

    Preserves strict anti-text-wall enforcement: any prose sentence, >10-char descriptive table cell,
    or text containing sentence punctuation always counts toward `narrative_chars`.
    """
    s = (text or "").strip()
    if not s:
        return False
    if is_pure_arithmetic_expression(s):
        return True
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
            rem, arith_spans = extract_inline_arithmetic(txt)
            if arith_spans:
                chrome_chunks.extend(arith_spans)
                if rem.strip():
                    narr_chunks.append(rem)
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


def classify_copy(
    chars: int,
    words: int,
    language: str,
    exempt: bool,
    *,
    section: str | None = None,
    copy_profile: str | None = None,
) -> dict:
    """Keep density descriptive and the user limit independent of that band.

    Default (`executive_speech`) enforces <=200 zh chars Main / <=260 Backup (<=95 / <=125 EN words).
    Explicit `copy_profile` ('advisory_readahead' or 'playbook_manual') applies tiered limits per 2026-12-28 decision.
    """
    english = language == "en"
    is_backup = str(section or "").strip().lower() in {"backup", "appendix"}
    prof = resolve_copy_profile(copy_profile)
    spec = COPY_PROFILES[prof]
    value = words if english else chars
    if english:
        low = spec["en_backup"] if is_backup else spec["en_main"]
        high = max(EN_LIMIT_WORDS, spec["en_backup"])
    else:
        low = spec["zh_backup"] if is_backup else spec["zh_main"]
        high = max(LIMIT, spec["zh_backup"])
    level = "ok" if value <= low else ("dense" if value <= high else "over")
    if exempt and (value > low or (english and chars > high)):
        level = line = "verbatim_exempt"
    elif english:
        line = "en_word_budget_ok" if value <= low else "en_word_budget_exceeded"
    else:
        if value <= low:
            if prof != DEFAULT_COPY_PROFILE and value > (BACKUP_RECOMMENDED_MAX if is_backup else RECOMMENDED_MAX):
                line = f"compliant_{prof}_le_{low}"
            else:
                line = "compliant_backup_le_260" if (is_backup and value > RECOMMENDED_MAX) else "compliant_le_200"
        else:
            if prof != DEFAULT_COPY_PROFILE:
                line = f"exceeds_{low}_{prof}_hard_line"
            else:
                line = "exceeds_260_backup_hard_line" if is_backup else "exceeds_200_hard_line"
    return {
        "copy_level": level,
        "user_hard_line_status": line,
        "char_limit": low,
        "copy_profile": prof,
        "exceeds_user_200_limit": (not exempt) and (not english) and (value > low),
    }
