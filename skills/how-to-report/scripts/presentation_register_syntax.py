"""Constructive 5-Axis Register Syntax Profiles & Stylometric Analyzer (HTR v2 · M2).

Replaces brittle, non-orthogonal negative prohibition lists with five orthogonal
linguistic dimensions grounded in Subject-Verb-Object-Attributive-Adverbial-Complement
(主谓宾定状补), Biber Multi-Dimensional Analysis, and Topic-Prominent Chinese syntax:
  1. Agency Visibility (施事显隐)
  2. Verbal Action vs. Nominalization (动名比与结果补语)
  3. Modifier Precision (限定/条件修饰 vs 评价填充)
  4. Cohesion Mode (意合 parataxis vs 形合 hypotaxis)
  5. Syntactic Burstiness (句长节奏突发度)

Pure Python 3.10+ stdlib. Zero ML/probabilistic dependencies.
"""
from __future__ import annotations

import math
import re
from typing import Any

REGISTER_PROFILES: dict[str, dict[str, Any]] = {
    "executive_decision": {
        "label_cn": "高管审批拍板",
        "agency_mode": "topic_first_with_explicit_owner",
        "verbal_target": "high_concrete_verb_with_quantified_complement",
        "modifier_policy": "scope_deadline_and_consequence_only",
        "cohesion_zh": "parataxis_topic_chain",
        "cohesion_en": "hypotaxis_explicit_causal",
        "burstiness_min_cv": 0.18,
    },
    "strategy_narrative": {
        "label_cn": "战略宣导与增长规划",
        "agency_mode": "carrier_and_engine_subject",
        "verbal_target": "causal_verb_with_target_complement",
        "modifier_policy": "market_segment_and_benchmark_only",
        "cohesion_zh": "parataxis_topic_chain",
        "cohesion_en": "hypotaxis_explicit_causal",
        "burstiness_min_cv": 0.18,
    },
    "operational_progress": {
        "label_cn": "策略机制与进展同步",
        "agency_mode": "topic_first_implicit_first_person",
        "verbal_target": "mechanism_verb_with_coverage_complement",
        "modifier_policy": "effective_date_denominator_and_baseline_only",
        "cohesion_zh": "parataxis_topic_chain",
        "cohesion_en": "hypotaxis_explicit_causal",
        "burstiness_min_cv": 0.16,
    },
    "postmortem_diagnosis": {
        "label_cn": "问题复盘与根因诊断",
        "agency_mode": "explicit_bottleneck_and_accountable_chain",
        "verbal_target": "diagnostic_verb_with_loss_complement",
        "modifier_policy": "stage_frequency_and_root_cause_only",
        "cohesion_zh": "parataxis_topic_chain",
        "cohesion_en": "hypotaxis_explicit_causal",
        "burstiness_min_cv": 0.16,
    },
    "party_governance_formal": {
        "label_cn": "党建政工与正式方案",
        "agency_mode": "zero_subject_collective_or_org",
        "verbal_target": "normative_action_with_deliverable_complement",
        "modifier_policy": "source_verified_formal_attributives_only",
        "cohesion_zh": "parataxis_formal",
        "cohesion_en": "hypotaxis_formal",
        "burstiness_min_cv": 0.14,
    },
}

_REPORT_TYPE_TO_REGISTER: dict[str, str] = {
    "decision": "executive_decision",
    "approval": "executive_decision",
    "proposal": "executive_decision",
    "strategy_narrative": "strategy_narrative",
    "strategy": "strategy_narrative",
    "explain_and_proposal": "operational_progress",
    "explain": "operational_progress",
    "status": "operational_progress",
    "progress": "operational_progress",
    "incremental_revise": "operational_progress",
    "diagnosis": "postmortem_diagnosis",
    "postmortem": "postmortem_diagnosis",
    "party": "party_governance_formal",
    "governance": "party_governance_formal",
}

# Light-verb + abstract-nominalization slop patterns (Chinese & English)
_ZH_LIGHT_VERB_NOM_RE = re.compile(
    r"(?:开展|进行|实施|推进|加强|深化|做好|落实)[\u4e00-\u9fff]{1,6}(?:工作|优化|提升|推进|建设|治理|分析|处理|管控工作|改善工作)"
)
_ZH_EVAL_PADDING_RE = re.compile(
    r"(?:高质量|显著地?|有力地?|有效地?|有序地?|全面深入地?|持续不断地?|充分地?|积极稳妥地?)(?=[\u4e00-\u9fff])"
)
_EN_LIGHT_VERB_NOM_RE = re.compile(
    r"\b(?:conduct|perform|implement|carry out|undertake|execute|leverage)\s+(?:an?\s+)?(?:optimization|enhancement|improvement|analysis|assessment|initiative|transformation|synerg(?:y|ies))\b",
    re.IGNORECASE,
)
_EN_EVAL_PADDING_RE = re.compile(
    r"\b(?:seamlessly|holistically|robustly|significantly|comprehensively|proactively|strategically)\b",
    re.IGNORECASE,
)
# Axis 6: Theme-Rheme empty throat-clearing framing at clause entry
_ZH_EMPTY_THEME_RE = re.compile(
    r"^(?:从整体(?:情况)?来看|值得注意的是|需要指出的是|总体而言|综上所述|可以看到的是|显而易见的是|毫无疑问)[，,：:]?"
)
_EN_EMPTY_THEME_RE = re.compile(
    r"^(?:it is worth noting that|in terms of overall|as can be seen(?: from)?|generally speaking|overall,? it should be noted that)\b",
    re.IGNORECASE,
)
# Axis 7: Epistemic modality calibration (overconfident projections vs weasel hedges)
_ZH_OVERCONFIDENT_RE = re.compile(r"(?:必然(?:实现|达成|带来|提升)|绝对不会|100%\s*保证|必定能够|毫无疑问将)")
_EN_OVERCONFIDENT_RE = re.compile(r"\b(?:guaranteed to|will definitely|100% certain|undoubtedly will)\b", re.IGNORECASE)
_ZH_CONDITIONAL_RE = re.compile(r"(?:若|如果|前提|基于|假设|在.{1,10}条件下)")
_EN_CONDITIONAL_RE = re.compile(r"\b(?:if|assuming|provided|subject to|under the premise)\b", re.IGNORECASE)
_ZH_WEASEL_HEDGE_RE = re.compile(r"(?:某种程度上|在一定程度上|差不多|大概(?:率)?|似乎(?:存在|有所))")
_EN_WEASEL_HEDGE_RE = re.compile(r"\b(?:somewhat|seemingly|arguably|roughly speaking|kind of)\b", re.IGNORECASE)
# Axis 8: Bilingual syntax symmetry (ZH nested-的 translationese vs EN hypotaxis connectors)
_ZH_TRANSLATIONESE_DE_RE = re.compile(r"[\u4e00-\u9fff]{2,12}的[\u4e00-\u9fff]{2,12}的[\u4e00-\u9fff]{1,10}的[\u4e00-\u9fff]{1,8}")
_EN_HYPOTAXIS_RE = re.compile(
    r"\b(?:driven by|offset by|because|while|whereas|despite|although|due to|reducing|cutting|leaving|assuming|resulting in|which|thereby|enabling)\b",
    re.IGNORECASE,
)
# Axis 9 & 10 (Wave 4 · v1.3): Cultural register, developer/colloquial leaks, upward deontic politeness & EN plain-business stats
_ZH_COLLOQUIAL_TECH_LEAK_RE = re.compile(
    r"(?:喂给\s*(?:AI|大模型|模型)|省心效果|供小助手用|拿来就用|直接甩给|傻瓜式(?:操作|使用)?)"
)
_ZH_UPWARD_DEONTIC_RE = re.compile(
    r"(?:必须立即|务必确保|一定要(?:做到|落实|强化)|必须马上|严禁忽视)"
)
_EN_PLAIN_STATS_JARGON_STRICT_RE = re.compile(
    r"\b(?:leptokurtic|right-skewed\s+distribution|p90\s+quantile|power-law\s+tail)\b",
    re.IGNORECASE,
)
_EN_PLAIN_STATS_JARGON_EXEC_RE = re.compile(
    r"\b(?:heavy-tail(?:ed)?|leptokurtic|right-skewed\s+distribution|p90\s+quantile|power-law\s+tail)\b",
    re.IGNORECASE,
)
_CJK_WORD_RE = re.compile(r"[\u4e00-\u9fff]{2,4}")
_EN_WORD_RE = re.compile(r"[A-Za-z]{4,}")
_QUANT_COMPLEMENT_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%|pp|万|亿|千|元|点|人|席|台|家|天|小时|h|月|年|x|倍|M|K|B|\$|€|¥)")
_SENT_SPLIT_RE = re.compile(r"[。！？!?;\n]+")


def resolve_register_profile(report_type: str | None = None, *, language: str = "zh-CN") -> dict[str, Any]:
    """Resolve the canonical 5-axis RegisterSyntaxProfile for a report type & language."""
    key = _REPORT_TYPE_TO_REGISTER.get(str(report_type or "").strip().lower(), "operational_progress")
    prof = dict(REGISTER_PROFILES[key])
    prof["register_id"] = key
    lang_l = str(language or "zh-CN").strip().lower()
    prof["language"] = "en-US" if lang_l.startswith("en") else "zh-CN"
    prof["active_cohesion"] = prof["cohesion_en"] if prof["language"] == "en-US" else prof["cohesion_zh"]
    return prof


def analyze_register_syntax(
    texts: list[str],
    *,
    report_type: str | None = None,
    language: str = "zh-CN",
    preserved_terms: list[str] | None = None,
    discourse_profile: str | None = None,
) -> dict[str, Any]:
    """Analyze slide/document prose on constructive syntax & cross-cultural axes (advisory diagnostics)."""
    profile = resolve_register_profile(report_type, language=language)
    exempt = {str(t).strip() for t in (preserved_terms or []) if str(t).strip()}
    exempt_lower = {t.lower() for t in exempt}
    is_en = profile["language"] == "en-US"
    dprof = str(discourse_profile or "").strip().lower()

    sentences: list[str] = []
    for chunk in texts:
        if not isinstance(chunk, str) or not chunk.strip():
            continue
        for seg in _SENT_SPLIT_RE.split(chunk):
            s = seg.strip()
            if len(s) >= (12 if is_en else 6):
                sentences.append(s)

    lv_hits: list[str] = []
    pad_hits: list[str] = []
    empty_theme_hits: list[str] = []
    overconf_hits: list[str] = []
    weasel_hits: list[str] = []
    trans_hits: list[str] = []
    colloquial_tech_hits: list[str] = []
    upward_deontic_hits: list[str] = []
    en_stats_jargon_hits: list[str] = []
    quant_sentences = 0
    en_long_sents = 0
    en_hypotaxis_hits = 0

    for s in sentences:
        if _QUANT_COMPLEMENT_RE.search(s):
            quant_sentences += 1
        lv_re = _EN_LIGHT_VERB_NOM_RE if is_en else _ZH_LIGHT_VERB_NOM_RE
        pad_re = _EN_EVAL_PADDING_RE if is_en else _ZH_EVAL_PADDING_RE
        theme_re = _EN_EMPTY_THEME_RE if is_en else _ZH_EMPTY_THEME_RE
        over_re = _EN_OVERCONFIDENT_RE if is_en else _ZH_OVERCONFIDENT_RE
        cond_re = _EN_CONDITIONAL_RE if is_en else _ZH_CONDITIONAL_RE
        weas_re = _EN_WEASEL_HEDGE_RE if is_en else _ZH_WEASEL_HEDGE_RE

        for m in lv_re.finditer(s):
            tok = m.group(0)
            if not any(ex in tok or tok in ex for ex in exempt):
                lv_hits.append(tok)
        for m in pad_re.finditer(s):
            tok = m.group(0)
            if not any(ex in tok or tok in ex for ex in exempt):
                pad_hits.append(tok)
        tm = theme_re.search(s)
        if tm:
            empty_theme_hits.append(tm.group(0))
        om = over_re.search(s)
        if om and not cond_re.search(s):
            overconf_hits.append(om.group(0))
        wm = weas_re.search(s)
        if wm:
            weasel_hits.append(wm.group(0))
        if not is_en:
            dm = _ZH_TRANSLATIONESE_DE_RE.search(s)
            if dm and not any(ex in dm.group(0) for ex in exempt):
                trans_hits.append(dm.group(0))
            for cm in _ZH_COLLOQUIAL_TECH_LEAK_RE.finditer(s):
                tok_c = cm.group(0)
                if not any(ex in tok_c or tok_c in ex for ex in exempt):
                    colloquial_tech_hits.append(tok_c)
            if dprof == "zh_institutional" or profile["register_id"] == "party_governance_formal":
                for um in _ZH_UPWARD_DEONTIC_RE.finditer(s):
                    tok_u = um.group(0)
                    if not any(ex in tok_u or tok_u in ex for ex in exempt):
                        upward_deontic_hits.append(tok_u)
        else:
            _en_stats_re = _EN_PLAIN_STATS_JARGON_EXEC_RE if dprof in {"en_executive", "jv_bilingual_en"} else _EN_PLAIN_STATS_JARGON_STRICT_RE
            for jm in _en_stats_re.finditer(s):
                tok_j = jm.group(0)
                if tok_j.lower() not in exempt_lower:
                    en_stats_jargon_hits.append(tok_j)
            if len(s.split()) >= 14:
                en_long_sents += 1
                if _EN_HYPOTAXIS_RE.search(s):
                    en_hypotaxis_hits += 1

    # Theme-Rheme lexical topic-chain coherence across consecutive sentences
    theme_chain_coherence: float | None = None
    if len(sentences) >= 3:
        def _tokens(txt: str) -> set[str]:
            if is_en:
                return {t.lower() for t in _EN_WORD_RE.findall(txt)}
            out_t: set[str] = set()
            for run in re.findall(r"[\u4e00-\u9fff]{2,}", txt):
                for idx_c in range(len(run) - 1):
                    out_t.add(run[idx_c:idx_c + 2])
            return out_t

        linked = 0
        pairs = 0
        for s_prev, s_next in zip(sentences, sentences[1:]):
            p_toks = _tokens(s_prev)
            head_len = max(8, int(len(s_next) * 0.45))
            n_theme = _tokens(s_next[:head_len])
            if p_toks and n_theme:
                pairs += 1
                if p_toks & n_theme:
                    linked += 1
        if pairs > 0:
            theme_chain_coherence = round(linked / pairs, 3)

    # Syntactic burstiness: coefficient of variation (CV = std / mean) of sentence lengths
    lengths = [len(s.split()) if is_en else len(re.sub(r"\s+", "", s)) for s in sentences]
    burstiness_cv: float | None = None
    if len(lengths) >= 4:
        mean_l = sum(lengths) / len(lengths)
        if mean_l > 0:
            var_l = sum((x - mean_l) ** 2 for x in lengths) / len(lengths)
            burstiness_cv = round(math.sqrt(var_l) / mean_l, 3)

    advisories: list[dict[str, Any]] = []
    if lv_hits:
        advisories.append({
            "axis": "verbal_action_vs_nominalization",
            "code": "REG_LIGHT_VERB_NOMINALIZATION",
            "hits": lv_hits[:6],
            "advice": "Replace light-verb + abstract-noun shells with concrete verbs + quantified result complements (实义动词+量化补语).",
        })
    if pad_hits:
        advisories.append({
            "axis": "modifier_precision",
            "code": "REG_EVALUATIVE_MODIFIER_PADDING",
            "hits": pad_hits[:6],
            "advice": "Strip empty evaluative modifiers; keep only scoping attributives and condition/time/basis adverbials (限定定语+条件状语).",
        })
    if burstiness_cv is not None and burstiness_cv < float(profile["burstiness_min_cv"]):
        advisories.append({
            "axis": "syntactic_burstiness",
            "code": "REG_LOW_SYNTACTIC_BURSTINESS",
            "measured_cv": burstiness_cv,
            "min_cv": profile["burstiness_min_cv"],
            "advice": "Vary sentence cadence: pair crisp 12-22 char declarative headlines with fuller premise-bounded prose instead of uniform-length clauses.",
        })
    if empty_theme_hits:
        advisories.append({
            "axis": "theme_rheme_progression",
            "code": "REG_EMPTY_THEME_FRAMING",
            "hits": empty_theme_hits[:6],
            "advice": "Delete zero-information throat-clearing themes (从整体来看/值得注意的是/It is worth noting) and front-load the concrete subject or metric directly in the Theme slot.",
        })
    if overconf_hits:
        advisories.append({
            "axis": "epistemic_modality_calibration",
            "code": "REG_OVERCONFIDENT_PROJECTION",
            "hits": overconf_hits[:6],
            "advice": "Calibrate projection modality: replace unconditional certainty (必然实现/guaranteed to) with explicit conditional bounds (若…则预计 / assuming…).",
        })
    if weasel_hits:
        advisories.append({
            "axis": "epistemic_modality_calibration",
            "code": "REG_WEASEL_HEDGE_ON_FACT",
            "hits": weasel_hits[:6],
            "advice": "Eliminate vague unanchored hedges (某种程度上/大概/somewhat/arguably) on facts; state exact verified numbers or explicit open_fork bounds.",
        })
    if trans_hits:
        advisories.append({
            "axis": "bilingual_symmetry",
            "code": "REG_ZH_TRANSLATIONESE",
            "hits": trans_hits[:6],
            "advice": "Unpack nested English-style pre-nominal '的…的…的' modifier stacks into natural Chinese topic-comment parataxis.",
        })
    if is_en and en_long_sents >= 4 and en_hypotaxis_hits == 0:
        advisories.append({
            "axis": "bilingual_symmetry",
            "code": "REG_EN_WEAK_HYPOTAXIS",
            "hits": [f"{en_long_sents} long sentences with 0 explicit causal/contrastive connectors"],
            "advice": "Strengthen English hypotaxis: connect claims and drivers explicitly with 'driven by / offset by / while / reducing / assuming' instead of flat clause stacks.",
        })
    if colloquial_tech_hits:
        advisories.append({
            "axis": "branching_and_register",
            "code": "REG_ZH_COLLOQUIAL_TECH_LEAK",
            "hits": colloquial_tech_hits[:6],
            "advice": "Replace informal developer/colloquial phrasing (喂给 AI / 省心效果 / 供小助手用) with crisp formal Chinese written prose (导入并比对 / 基层减负成效 / 供“党建小助手”统一调用).",
        })
    if upward_deontic_hits:
        advisories.append({
            "axis": "upward_deontic_politeness",
            "code": "REG_ZH_UPWARD_DEONTIC",
            "hits": upward_deontic_hits[:6],
            "advice": "Soften downward imperative phrasing (必须立即/务必确保) in upward Chinese institutional reports into left-branching conditional or gap-to-measure prose (基于…条件，可实现… / 在…方面存在不足，需…).",
        })
    if en_stats_jargon_hits:
        advisories.append({
            "axis": "plain_business_english",
            "code": "REG_EN_PLAIN_BUSINESS",
            "hits": en_stats_jargon_hits[:6],
            "advice": "Translate academic statistical jargon (e.g. 'heavy-tail' -> 'usage skew', 'p90 quantile' -> 'top 10% heavy users') into plain executive English.",
        })

    return {
        "register_id": profile["register_id"],
        "discourse_profile": dprof or None,
        "language": profile["language"],
        "sentence_count": len(sentences),
        "quantified_complement_ratio": round(quant_sentences / len(sentences), 3) if sentences else 0.0,
        "burstiness_cv": burstiness_cv,
        "theme_chain_coherence": theme_chain_coherence,
        "light_verb_nominalization_hits": lv_hits[:10],
        "evaluative_padding_hits": pad_hits[:10],
        "empty_theme_hits": empty_theme_hits[:10],
        "overconfident_projection_hits": overconf_hits[:10],
        "weasel_hedge_hits": weasel_hits[:10],
        "translationese_hits": trans_hits[:10],
        "colloquial_tech_hits": colloquial_tech_hits[:10],
        "upward_deontic_hits": upward_deontic_hits[:10],
        "en_stats_jargon_hits": en_stats_jargon_hits[:10],
        "advisories": advisories,
        "clean": not advisories,
    }
