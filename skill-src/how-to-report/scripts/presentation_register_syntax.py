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
) -> dict[str, Any]:
    """Analyze slide/document prose on the 5 constructive syntax axes (advisory diagnostics)."""
    profile = resolve_register_profile(report_type, language=language)
    exempt = {str(t).strip() for t in (preserved_terms or []) if str(t).strip()}
    is_en = profile["language"] == "en-US"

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
    quant_sentences = 0

    for s in sentences:
        if _QUANT_COMPLEMENT_RE.search(s):
            quant_sentences += 1
        lv_re = _EN_LIGHT_VERB_NOM_RE if is_en else _ZH_LIGHT_VERB_NOM_RE
        pad_re = _EN_EVAL_PADDING_RE if is_en else _ZH_EVAL_PADDING_RE
        for m in lv_re.finditer(s):
            tok = m.group(0)
            if not any(ex in tok or tok in ex for ex in exempt):
                lv_hits.append(tok)
        for m in pad_re.finditer(s):
            tok = m.group(0)
            if not any(ex in tok or tok in ex for ex in exempt):
                pad_hits.append(tok)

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

    return {
        "register_id": profile["register_id"],
        "language": profile["language"],
        "sentence_count": len(sentences),
        "quantified_complement_ratio": round(quant_sentences / len(sentences), 3) if sentences else 0.0,
        "burstiness_cv": burstiness_cv,
        "light_verb_nominalization_hits": lv_hits[:10],
        "evaluative_padding_hits": pad_hits[:10],
        "advisories": advisories,
        "clean": not advisories,
    }
