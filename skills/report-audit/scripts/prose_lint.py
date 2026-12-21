#!/usr/bin/env python3
"""Deterministic written-report linter (`check-prose`) for non-PPT deliverables.

Packaged in both `how-to-report` and `report-audit` (stdlib-only). Checks:
  1. Report-standard written register (`references/report-standard.md`): implicit first person,
     no audience address, no colloquial fillers, no hollow slogans, no coaching narration,
     no draft placeholders, no internal reference leaks (`ref1-ref5`, `ui.xxx`), and no
     machine-generated audit disclaimers (`未随本次材料提供`).
  2. Target language consistency (`--lang zh|en|de|auto`): detects mixed-language boilerplate or
     wrong-language delivery.
  3. Negative constraints (`brief.exclusions` / `--exclude`): catches topics the user explicitly
     asked to omit.
  4. Deterministic source grounding (`--sources`): runs `evidence_fidelity.check_source_grounding_deterministic`
     for ungrounded years, numbers, scope escalation (`segment_as_group`), and `undisclosed_as_zero`
     (pure deterministic rules — zero black-box ML false blocks).
  5. Prose clarity & argument cogency advisories (long sentences, hedge density).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any


_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ0-9'-]*")

# Aligned with references/report-standard.md & presentation_copy_budget.py
ZH_PROSE_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    (
        "PROSE_FIRST_PERSON",
        "P1_WARN",
        re.compile(r"(?<![自])我们|(?<![自])我(?![国司部厂局院所行们])|笔者"),
        "隐性第一人称：删去“我/我们/笔者”，改用事项、指标或责任主体作主语。",
    ),
    (
        "PROSE_AUDIENCE_ADDRESS",
        "P0_BLOCKER",
        re.compile(r"请您|您看|各位领导|各位同仁|各位同事|咱们|大家好"),
        "书面议论体不对听众直接喊话：改写为“需确定事项 / 建议 / 下一步安排”。",
    ),
    (
        "PROSE_COLLOQUIAL",
        "P1_WARN",
        re.compile(r"掰开|拍胸脯|说白了|搞定|搞失真|整明白|咋|啥|口子|虚火|行不行|好不好|[吧呢啊嘛哈](?=[，。！？,.!?\s]|$)"),
        "用客观平实的书面语替换口语词与语气词。",
    ),
    (
        "PROSE_EMPTY_SLOGAN",
        "P1_WARN",
        re.compile(r"赋能|闭环|抓手|底座|态势良好|总体向好|持续夯实|有序推进|显著提升|有效支撑|走深走实|展望未来|综上所述|具有重要意义|提质增效|凝心聚力"),
        "空壳套话：替换为具体对象、动作、量化基线与约束条件（原资料正式专有名词可放进 preserved_terms 豁免）。",
    ),
    (
        "PROSE_COACHING_LEAK",
        "P0_BLOCKER",
        re.compile(r"建议汇报人|此处(?:建议|需要)?强调|讲法提示|本页要|汇报时可以|\bui\.[a-z_]+\b|\b(?:open_fork|steelman|focus_role|canvas_svg)\b|纵轴为纯组织|横轴为纯阶段"),
        "作者旁白、内部方法词或组件 ID 不得泄漏到交付听众的正文中。",
    ),
    (
        "PROSE_DRAFT_PLACEHOLDER",
        "P0_BLOCKER",
        re.compile(r"请据实补充|请替换为真实|待补充完整|\bTODO(?:_REVIEW)?[:：\s]?|TBD_PLACEHOLDER"),
        "脚手架占位符未替换，交付前必须补齐或明确删除。",
    ),
    (
        "PROSE_INTERNAL_REF_LEAK",
        "P0_BLOCKER",
        re.compile(r"\(\s*ref\s*\d+(?:\s*[-–—,，]\s*ref\s*\d+)*\s*\)|\bref\d+\b", re.IGNORECASE),
        "内部引文编号（如 ref1-ref5）不得裸露在听众正文中，请改写为具体来源名称或删除。",
    ),
    (
        "PROSE_MACHINE_DISCLAIMER",
        "P1_WARN",
        re.compile(r"未随本次材料提供|待外部数据核验|源材料未披露，暂不展开|当前资料未给出相关证明"),
        "机翻/审计免责套话：请把事实边界自然融入陈述句，或仅在确需取证处列明具体待核项。",
    ),
)

EN_PROSE_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    (
        "PROSE_EMPTY_SLOGAN",
        "P1_WARN",
        re.compile(r"\b(?:synergiz(?:e|ing)|holistic ecosystem|moving forward seamlessly|leverage synergies|in conclusion,\s*as we can see)\b", re.IGNORECASE),
        "Replace hollow buzzwords with concrete actors, actions, constraints, and quantified outcomes.",
    ),
    (
        "PROSE_COACHING_LEAK",
        "P0_BLOCKER",
        re.compile(r"\bui\.[a-z_]+\b|\b(?:open_fork|steelman|focus_role|canvas_svg)\b|presenter should emphasize|speaker note hint", re.IGNORECASE),
        "Remove internal scaffolding tokens and authoring hints from audience-facing prose.",
    ),
    (
        "PROSE_DRAFT_PLACEHOLDER",
        "P0_BLOCKER",
        re.compile(r"\bTODO(?:_REVIEW)?[:：\s]?|TBD_PLACEHOLDER|\[insert real data\]|replace with actual", re.IGNORECASE),
        "Replace all unresolved draft placeholders before delivery.",
    ),
    (
        "PROSE_INTERNAL_REF_LEAK",
        "P0_BLOCKER",
        re.compile(r"\(\s*ref\s*\d+(?:\s*[-–—,]\s*ref\s*\d+)*\s*\)|\bref\d+\b", re.IGNORECASE),
        "Remove internal reference tokens (ref1..refN) from audience-facing text; cite actual source names.",
    ),
)

_ZH_HEDGE_RE = re.compile(r"(?:大概|或许|可能|也许|某种程度上|相对来说|基本上|总体来看|在一定程度上)")
_EN_HEDGE_RE = re.compile(r"\b(?:maybe|perhaps|somewhat|arguably|basically|relatively|generally|presumably)\b", re.IGNORECASE)
_CODE_FENCE_RE = re.compile(r"^\s*```")


def _detect_language(text: str) -> str:
    cjk_n = len(_CJK_RE.findall(text))
    latin_n = len(_LATIN_WORD_RE.findall(text))
    if cjk_n >= max(20, latin_n):
        return "zh"
    if latin_n >= 15 and cjk_n < 10:
        return "en"
    return "zh" if cjk_n > latin_n else "en"


def _strip_code_blocks_lines(text: str) -> list[tuple[int, str]]:
    """Return (1-based line_no, text) skipping fenced code blocks."""
    out: list[tuple[int, str]] = []
    in_fence = False
    for idx, line in enumerate((text or "").splitlines(), 1):
        if _CODE_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((idx, line))
    return out


def _apply_preserved_terms(line: str, preserved_terms: list[str]) -> str:
    masked = line
    for term in preserved_terms:
        t = str(term or "").strip()
        if t:
            masked = masked.replace(t, " ")
    return masked


def _load_source_texts(source_paths: list[Path]) -> dict[str, str]:
    texts: dict[str, str] = {}
    for raw in source_paths:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in {".md", ".txt", ".json", ".csv"}:
                    try:
                        texts[str(child.relative_to(p))] = child.read_text(encoding="utf-8-sig", errors="ignore")
                    except Exception:
                        continue
        elif p.is_file():
            try:
                texts[p.name] = p.read_text(encoding="utf-8-sig", errors="ignore")
            except Exception:
                continue
    return texts


def lint_prose(
    text: str,
    *,
    target_lang: str = "auto",
    exclusions: list[str] | None = None,
    preserved_terms: list[str] | None = None,
    source_texts: dict[str, str] | None = None,
    personal_review: bool = False,
    zh_long_sentence_chars: int = 58,
    en_long_sentence_words: int = 32,
) -> dict[str, Any]:
    """Deterministically lint a written report / executive summary / Markdown memo."""
    raw = str(text or "")
    lines = _strip_code_blocks_lines(raw)
    plain = "\n".join(line for _, line in lines)
    detected_lang = _detect_language(plain)
    eff_lang = detected_lang if str(target_lang or "auto").strip().lower() in {"", "auto"} else str(target_lang).strip().lower()
    preserved = [str(x).strip() for x in (preserved_terms or []) if str(x).strip()]
    excl_terms = [str(x).strip() for x in (exclusions or []) if str(x).strip()]

    findings: list[dict[str, Any]] = []

    def add(
        *,
        code: str,
        severity: str,
        category: str,
        line: int | None,
        excerpt: str,
        actual: Any,
        expected: Any,
        root_cause: str,
        fix_hint: str,
    ) -> None:
        findings.append({
            "code": code,
            "severity": severity,
            "category": category,
            "line": line,
            "excerpt": excerpt[:160],
            "actual": actual,
            "expected": expected,
            "root_cause": root_cause,
            "fix_hint": fix_hint,
        })

    # 1. Language mismatch check when target_lang is explicitly specified
    cjk_count = len(_CJK_RE.findall(plain))
    latin_words = _LATIN_WORD_RE.findall(plain)
    if eff_lang == "en" and cjk_count >= 8:
        first_cjk_line = next((ln for ln, txt in lines if _CJK_RE.search(txt)), 1)
        first_cjk_excerpt = next((txt.strip() for _, txt in lines if _CJK_RE.search(txt)), "")
        add(
            code="PROSE_LANG_MISMATCH",
            severity="P0_BLOCKER",
            category="language",
            line=first_cjk_line,
            excerpt=first_cjk_excerpt,
            actual=f"{cjk_count} CJK chars in English deliverable",
            expected="0 leaked Chinese characters / boilerplate in English deliverable",
            root_cause="Target language is English but Chinese template/boilerplate text leaked into output.",
            fix_hint="Translate or remove all leaked Chinese phrases/headings/footers so the deliverable is 100% English.",
        )
    elif eff_lang == "zh" and cjk_count < 10 and len(latin_words) >= 25:
        add(
            code="PROSE_LANG_MISMATCH",
            severity="P0_BLOCKER",
            category="language",
            line=1,
            excerpt=plain.strip()[:120],
            actual=f"{cjk_count} CJK chars vs {len(latin_words)} Latin words",
            expected="Chinese written deliverable",
            root_cause="Target language is Chinese but the document is predominantly non-Chinese.",
            fix_hint="Rewrite the deliverable in written Chinese per references/report-standard.md.",
        )

    # 2. Voice & register rules
    rules = EN_PROSE_RULES if eff_lang == "en" else ZH_PROSE_RULES
    seen_hits: set[tuple[str, int]] = set()
    benren_count = 0
    for ln, line_txt in lines:
        masked = _apply_preserved_terms(line_txt, preserved)
        if not personal_review and eff_lang != "en":
            benren_hits = list(re.finditer(r"本人", masked))
            if benren_hits:
                benren_count += len(benren_hits)
                if ( "PROSE_FIRST_PERSON", ln ) not in seen_hits:
                    seen_hits.add(("PROSE_FIRST_PERSON", ln))
                    add(
                        code="PROSE_FIRST_PERSON",
                        severity="P1_WARN",
                        category="voice_register",
                        line=ln,
                        excerpt=line_txt.strip(),
                        actual="本人",
                        expected="隐性第一人称（非个人述职不写“本人”）",
                        root_cause="出现显性第一人称代词。",
                        fix_hint="删去“本人”，改由具体事项或岗位主体作主语。",
                    )
        for code, sev, pat, hint in rules:
            m = pat.search(masked)
            if m and (code, ln) not in seen_hits:
                seen_hits.add((code, ln))
                add(
                    code=code,
                    severity=sev,
                    category="voice_register",
                    line=ln,
                    excerpt=line_txt.strip(),
                    actual=m.group(0),
                    expected="符合 report-standard.md 书面议论体且无内部脚手架残留",
                    root_cause=f"命中禁用表达或泄漏标记 `{m.group(0)}`。",
                    fix_hint=hint,
                )

    if personal_review and eff_lang != "en":
        benren_total = len(re.findall(r"本人", plain))
        if benren_total > 3:
            add(
                code="PROSE_EXCESS_BENREN",
                severity="P1_WARN",
                category="voice_register",
                line=None,
                excerpt=f"全文出现 {benren_total} 次“本人”",
                actual=benren_total,
                expected="<= 3 次（仅责任节点使用）",
                root_cause="述职材料中第一人称过多。",
                fix_hint="将非责任归属句改为隐性第一人称，保留不超过 3 处“本人”。",
            )

    # 3. Negative constraints (brief.exclusions)
    for term in excl_terms:
        low_term = term.lower()
        for ln, line_txt in lines:
            if low_term in line_txt.lower():
                add(
                    code="PROSE_EXCLUSION_VIOLATION",
                    severity="P0_BLOCKER",
                    category="scope_exclusion",
                    line=ln,
                    excerpt=line_txt.strip(),
                    actual=term,
                    expected=f"用户明确排除项 `{term}` 不得出现在正文交付中",
                    root_cause=f"正文提及了用户要求不展示的主题/关键词 `{term}`。",
                    fix_hint=f"删除或移出涉及 `{term}` 的段落，仅保留用户目标要求的主线内容。",
                )
                break

    # 4. Prose clarity (long sentences & hedges)
    long_sents: list[tuple[int, int, str]] = []
    hedge_total = 0
    for ln, line_txt in lines:
        stripped = line_txt.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|"):
            continue
        hedge_total += len(_EN_HEDGE_RE.findall(stripped) if eff_lang == "en" else _ZH_HEDGE_RE.findall(stripped))
        for seg in re.split(r"[。！？.!?]+", stripped):
            s = seg.strip()
            if not s:
                continue
            if eff_lang == "en":
                wc = len(_LATIN_WORD_RE.findall(s))
                if wc > en_long_sentence_words:
                    long_sents.append((ln, wc, s))
            else:
                cc = len(_CJK_RE.findall(s))
                if cc > zh_long_sentence_chars:
                    long_sents.append((ln, cc, s))
    if long_sents:
        ln, cnt, s = long_sents[0]
        lim = en_long_sentence_words if eff_lang == "en" else zh_long_sentence_chars
        unit = "words" if eff_lang == "en" else "CJK chars"
        add(
            code="PROSE_LONG_SENTENCE",
            severity="P1_WARN",
            category="clarity",
            line=ln,
            excerpt=s,
            actual=f"{len(long_sents)} long sentence(s), max {cnt} {unit}",
            expected=f"<= {lim} {unit} per sentence",
            root_cause="单句信息过载，不利于决策者扫读判断。",
            fix_hint="按“结论—依据—条件”拆成 2 个短句，先落判断再附口径与动作。",
        )

    if eff_lang == "en":
        hedge_density = (hedge_total / max(1, len(latin_words))) * 100.0 if len(latin_words) >= 30 else 0.0
        if hedge_density >= 3.5:
            add(
                code="PROSE_HEDGE_HEAVY",
                severity="P1_WARN",
                category="clarity",
                line=None,
                excerpt=f"hedge density {hedge_density:.1f}/100w ({hedge_total} hedges)",
                actual=round(hedge_density, 2),
                expected="< 3.5 hedges per 100 words",
                root_cause="Excessive hedging dilutes analytical judgment.",
                fix_hint="Replace vague hedges (maybe/somewhat/arguably) with explicit assumptions or decision conditions.",
            )
    else:
        if hedge_total >= 4:
            add(
                code="PROSE_HEDGE_HEAVY",
                severity="P1_WARN",
                category="clarity",
                line=None,
                excerpt=f"全文出现 {hedge_total} 处弱化词（可能/大概/某种程度上等）",
                actual=hedge_total,
                expected="< 4 处弱化词",
                root_cause="模糊缓冲词过多，削弱议论文锋芒。",
                fix_hint="删去无证据支撑的弱化词；确属未知项请改为显式前提或待核条件。",
            )

    # 5. Deterministic source grounding (when sources provided)
    grounding: dict[str, Any] | None = None
    if source_texts:
        here = Path(__file__).resolve().parent
        if str(here) not in sys.path:
            sys.path.insert(0, str(here))
        import evidence_fidelity as ef

        grounding = ef.check_source_grounding_deterministic(source_texts, plain)
        for cf in grounding.get("cfqa_findings") or []:
            sev = "P0_BLOCKER" if cf.get("severity") == "P0" else "P1_WARN"
            add(
                code=f"PROSE_SOURCE_{str(cf.get('error_type') or 'MISMATCH').upper()}",
                severity=sev,
                category="source_grounding",
                line=None,
                excerpt=str(cf.get("summary") or ""),
                actual=cf.get("error_type"),
                expected="正文年份、组织口径与未披露项边界必须与源材料一致",
                root_cause=str(cf.get("summary") or ""),
                fix_hint="回查源材料原文，修正错位年份、局部放大口径或将未披露项改写为待核边界。",
            )
        for sp in (grounding.get("flagged_sentences") or [])[:5]:
            if sp.get("ungrounded_numbers") or sp.get("ungrounded_years"):
                add(
                    code="PROSE_UNGROUNDED_NUMERIC_OR_YEAR",
                    severity="P1_WARN",
                    category="source_grounding",
                    line=None,
                    excerpt=str(sp.get("sentence") or ""),
                    actual={
                        "years": sp.get("ungrounded_years") or [],
                        "numbers": sp.get("ungrounded_numbers") or [],
                    },
                    expected="所有关键年份与数值可在源材料中追溯，或明确标注派生公式/假设",
                    root_cause=f"句中存在未在源材料直接出现的数值或年份：{', '.join(sp.get('reasons') or [])}",
                    fix_hint="核对源材料原数；如属派生计算请写清计算口径，否则修正或移除无据数字。",
                )

    blockers = [f for f in findings if f["severity"] == "P0_BLOCKER"]
    warnings = [f for f in findings if f["severity"] != "P0_BLOCKER"]
    status = "blocked" if blockers else ("warn" if warnings else "pass")
    return {
        "tool": "check-prose",
        "status": status,
        "exit_code": 2 if blockers else 0,
        "summary": {
            "detected_language": detected_lang,
            "target_language": eff_lang,
            "cjk_chars": cjk_count,
            "latin_words": len(latin_words),
            "blocker_count": len(blockers),
            "warning_count": len(warnings),
            "sources_checked": len(source_texts or {}),
        },
        "blockers": blockers,
        "warnings": warnings,
        "source_grounding": grounding,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic linter for written reports (Markdown / plain text).")
    parser.add_argument("--input", required=True, help="Path to Markdown or text deliverable (e.g. 汇报方案.md)")
    parser.add_argument("--lang", default="auto", choices=["auto", "zh", "en", "de"], help="Expected target language")
    parser.add_argument("--exclude", action="append", default=[], help="User-excluded topic/term (repeatable)")
    parser.add_argument("--preserve-term", action="append", default=[], help="Official source term exempt from slogan check")
    parser.add_argument("--brief", help="Optional brief/storyline JSON carrying exclusions, language, preserved_terms")
    parser.add_argument("--sources", nargs="*", default=[], help="Optional source files or directories for deterministic grounding")
    parser.add_argument("--personal-review", action="store_true", help="Allow up to 3 occurrences of 本人 for personal review")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.is_file():
        print(json.dumps({"tool": "check-prose", "status": "error", "error": f"input not found: {in_path}"}, ensure_ascii=False, indent=2))
        return 2

    exclusions = list(args.exclude or [])
    preserved = list(args.preserve_term or [])
    lang = args.lang
    if args.brief:
        bp = Path(args.brief)
        if bp.is_file():
            bdoc = json.loads(bp.read_text(encoding="utf-8-sig"))
            brief_obj = bdoc.get("brief") if isinstance(bdoc.get("brief"), dict) else bdoc
            if isinstance(brief_obj, dict):
                for item in brief_obj.get("exclusions") or []:
                    if isinstance(item, str) and item.strip():
                        exclusions.append(item.strip())
                for item in brief_obj.get("preserved_terms") or []:
                    if isinstance(item, str) and item.strip():
                        preserved.append(item.strip())
                if lang == "auto" and isinstance(brief_obj.get("language"), str) and brief_obj["language"].strip():
                    lang = brief_obj["language"].strip().lower()[:2]

    src_texts = _load_source_texts([Path(p) for p in (args.sources or [])]) if args.sources else None
    result = lint_prose(
        in_path.read_text(encoding="utf-8-sig"),
        target_lang=lang,
        exclusions=exclusions,
        preserved_terms=preserved,
        source_texts=src_texts,
        personal_review=args.personal_review,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
