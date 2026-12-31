#!/usr/bin/env python3
"""Deterministic pure-stdlib Evidence Fidelity, RAGTruth Faithfulness & Visual Deception Prior Module.

Packaged cleanly into both `how-to-report` and `report-audit` (stdlib-only, zero numpy/scipy runtime dependency).
Backs three auditable capabilities calibrated from open-license empirical datasets (zero corporate data):
  1. Source-vs-draft faithfulness & span risk scoring (calibrated strictly on RAGTruth source_id-disjoint splits)
  2. Chinese financial / management report evidence-page & controlled-mutation verification
     (year consistency `CircE`, segment-vs-group scope escalation `EntE`, undisclosed-as-zero `OutE`, page citations)
  3. Signed empirical baselines for visual deception susceptibility (CALVI, n=497) and
     text-vs-annotation reader comprehension (Striking a Balance, n=302; ChartCheck unseen-chart `t2` taxonomy).
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any


PRIOR_SCHEMA_VERSION = "htr.audit-crossmodal-eval-priors.v1"
PRIOR_FILENAME = "audit_crossmodal_eval_priors.v1.json"

# Shared feature vector order (zero train/serve skew with eval_audit_crossmodal_pack.py)
RAGTRUTH_FEATURE_NAMES = (
    "ungrounded_num_ratio",
    "log_ungrounded_num_count",
    "ungrounded_year_count",
    "ungrounded_entity_ratio",
    "novel_token_ratio",
    "negation_shift_abs",
    "len_ratio_log",
    "is_data2txt",
    "is_summary",
    "is_qa",
)

# Regex patterns (English + Chinese financial/report tokens)
_NUM_RE = re.compile(r"(?<![A-Za-z0-9_])(?:\$|€|£|¥)?\d[\d,]*(?:\.\d+)?%?(?![A-Za-z0-9_])")
_YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
_CAP_ENTITY_RE = re.compile(r"\b[A-Z][a-zA-Z0-9&.-]{2,}\b")
_WORD_RE = re.compile(r"[a-zA-Z]{3,}|[\u4e00-\u9fff]{2,}")
_NEG_EN_RE = re.compile(r"\b(?:no|not|never|none|neither|nor|without|cannot|can't|doesn't|didn't|isn't|aren't|wasn't|weren't|zero|absent|unable|fail(?:ed|s)?)\b", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?。！？\n])\s+")

_COMMON_STOP = frozenset({
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were", "have", "has", "had",
    "been", "will", "would", "could", "should", "their", "they", "them", "these", "those", "which",
    "when", "where", "while", "about", "into", "over", "after", "before", "between", "under", "through",
    "also", "such", "than", "then", "more", "most", "some", "many", "very", "only", "both", "each",
    "based", "according", "provided", "context", "source", "however", "therefore", "although", "because",
    "there", "here", "what", "who", "whom", "whose", "your", "our", "its", "his", "her", "all", "any",
    "can", "may", "might", "must", "shall", "not", "but", "yet", "for", "nor", "one", "two", "three",
})

# Chinese financial / management evidence mutation detectors
_ZH_YEAR_RE = re.compile(r"(19\d{2}|20\d{2})\s*年?")
_ZH_PAGE_CITE_RE = re.compile(r"(?:\[\s*p\.?\s*(\d+)\s*\]|第\s*(\d+)\s*页|\bp\.\s*(\d+)\b)", re.I)
_ZH_GROUP_SCOPE_RE = re.compile(r"(?:全集团|集团整体|集团合并|全公司|合并口径|公司整体|整体营业收入|集团营业收入|集团净利润|公司全年)")
_ZH_SEGMENT_SCOPE_RE = re.compile(r"(?:分部|子公司|事业部|板块|区域|华东|华北|华南|海外|单业务|某业务|产线|工厂)")
_ZH_UNDISCLOSED_SRC_RE = re.compile(r"(?:未披露|未单独披露|未公布|暂未披露|未列示|未提供|无法在年报中找到|年报中未找到|无相关披露|未取得)")
_ZH_ASSERT_ZERO_RE = re.compile(r"(?:(?:为|是|达|计|录得|合计)\s*0(?:\.0+)?\s*(?:元|万元|亿元|%|人|件|笔|项)?|为零|归零|无发生额|发生额为\s*0|没有发生|金额为\s*0|零支出|零增长|零投入)")
_ZH_UNKNOWN_PRESERVED_RE = re.compile(r"(?:未披露|未单独披露|未公布|暂未披露|未列示|未取得|缺失|待取证|无法从.*确认|未找到)")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _normalize_num(tok: str) -> str:
    s = tok.strip().replace(",", "").lstrip("$€£¥")
    pct = s.endswith("%")
    if pct:
        s = s[:-1]
    try:
        v = float(s)
        if abs(v - round(v)) < 1e-9:
            out = str(int(round(v)))
        else:
            out = f"{v:.4f}".rstrip("0").rstrip(".")
        return out + ("%" if pct else "")
    except ValueError:
        return tok.strip().lower()


def _extract_nums(text: str) -> list[str]:
    return [_normalize_num(m.group(0)) for m in _NUM_RE.finditer(text or "")]


def _extract_years(text: str) -> set[str]:
    return {m.group(1) for m in _YEAR_RE.finditer(text or "")}


def _extract_entities(text: str) -> list[str]:
    out = []
    for m in _CAP_ENTITY_RE.finditer(text or ""):
        tok = m.group(0).strip(".,;:")
        if len(tok) >= 3 and tok.lower() not in _COMMON_STOP:
            out.append(tok.lower())
    return out


def _content_tokens(text: str) -> set[str]:
    toks = set()
    for m in _WORD_RE.finditer((text or "").lower()):
        t = m.group(0)
        if t not in _COMMON_STOP:
            toks.add(t)
    return toks


def extract_ragtruth_features(source_text: str, response_text: str, *, task_type: str = "Summary") -> dict[str, float]:
    """Extract deterministic pure-stdlib source-vs-draft faithfulness features (zero train/serve skew)."""
    src = source_text or ""
    rsp = response_text or ""

    src_nums = set(_extract_nums(src))
    rsp_nums = _extract_nums(rsp)
    # Also allow stripped percent match (e.g., 12 vs 12%)
    src_nums_bare = {n.rstrip("%") for n in src_nums}
    ungrounded_nums = [n for n in rsp_nums if n not in src_nums and n.rstrip("%") not in src_nums_bare]
    ungrounded_num_ratio = (len(ungrounded_nums) / len(rsp_nums)) if rsp_nums else 0.0

    src_years = _extract_years(src)
    rsp_years = _extract_years(rsp)
    ungrounded_years = [y for y in rsp_years if y not in src_years] if src_years else list(rsp_years)

    src_ents = set(_extract_entities(src))
    src_lower = src.lower()
    rsp_ents = _extract_entities(rsp)
    ungrounded_ents = [e for e in rsp_ents if e not in src_ents and e not in src_lower]
    ungrounded_entity_ratio = (len(ungrounded_ents) / len(rsp_ents)) if rsp_ents else 0.0

    src_toks = _content_tokens(src)
    rsp_toks = _content_tokens(rsp)
    novel_toks = [t for t in rsp_toks if t not in src_toks]
    novel_token_ratio = (len(novel_toks) / len(rsp_toks)) if rsp_toks else 0.0

    src_negs = len(_NEG_EN_RE.findall(src))
    rsp_negs = len(_NEG_EN_RE.findall(rsp))
    neg_shift_abs = abs(rsp_negs - min(src_negs, rsp_negs)) / max(1.0, float(len(rsp_toks) / 20.0 + 1.0))

    len_ratio = (len(rsp) + 1.0) / (len(src) + 1.0)
    len_ratio_log = math.log(max(0.01, min(10.0, len_ratio)))

    tt = str(task_type or "").strip().lower()
    return {
        "ungrounded_num_ratio": round(float(ungrounded_num_ratio), 6),
        "log_ungrounded_num_count": round(math.log1p(len(ungrounded_nums)), 6),
        "ungrounded_year_count": float(min(len(ungrounded_years), 5)),
        "ungrounded_entity_ratio": round(float(ungrounded_entity_ratio), 6),
        "novel_token_ratio": round(float(novel_token_ratio), 6),
        "negation_shift_abs": round(float(min(neg_shift_abs, 5.0)), 6),
        "len_ratio_log": round(float(len_ratio_log), 6),
        "is_data2txt": 1.0 if "data" in tt else 0.0,
        "is_summary": 1.0 if "sum" in tt else 0.0,
        "is_qa": 1.0 if "qa" in tt else 0.0,
    }


def locate_ungrounded_sentences(source_text: str, response_text: str) -> list[dict[str, Any]]:
    """Locate sentences in draft text containing ungrounded numbers, years, or high-novelty claims."""
    src = source_text or ""
    rsp = response_text or ""
    src_nums = set(_extract_nums(src))
    src_nums_bare = {n.rstrip("%") for n in src_nums}
    src_years = _extract_years(src)
    src_ents = set(_extract_entities(src))
    src_lower = src.lower()

    flagged: list[dict[str, Any]] = []
    cursor = 0
    for seg in _SENT_SPLIT_RE.split(rsp):
        s = seg.strip()
        if not s:
            continue
        start = rsp.find(s, cursor)
        if start < 0:
            start = cursor
        end = start + len(s)
        cursor = end

        nums = _extract_nums(s)
        bad_nums = [n for n in nums if n not in src_nums and n.rstrip("%") not in src_nums_bare]
        years = _extract_years(s)
        bad_years = sorted(y for y in years if src_years and y not in src_years)
        ents = _extract_entities(s)
        bad_ents = [e for e in ents if e not in src_ents and e not in src_lower]
        ent_ratio = (len(bad_ents) / len(ents)) if len(ents) >= 2 else 0.0

        reasons: list[str] = []
        if bad_years:
            reasons.append(f"ungrounded_years:{','.join(bad_years[:3])}")
        if bad_nums:
            reasons.append(f"ungrounded_nums:{','.join(bad_nums[:4])}")
        if len(bad_ents) >= 2 and ent_ratio >= 0.5:
            reasons.append(f"ungrounded_entities:{','.join(bad_ents[:3])}")

        if reasons:
            flagged.append({
                "start": start,
                "end": end,
                "sentence": s[:220],
                "reasons": reasons,
                "ungrounded_numbers": bad_nums[:6],
                "ungrounded_years": bad_years[:4],
                "ungrounded_entities": bad_ents[:4],
            })
    return flagged


_BUILTIN_CALVI_TOP_MISLEADERS = (
    {"code": "MD", "label_en": "Missing Data", "label_zh": "缺失数据未明示导致平滑错觉", "human_error_rate": 0.9595},
    {"code": "OP", "label_en": "Overplotting", "label_zh": "过度堆叠遮挡掩盖真实分布", "human_error_rate": 0.9585},
    {"code": "MN", "label_en": "Missing Normalization", "label_zh": "遗漏分母/人均/占比归一化（仅展绝对量）", "human_error_rate": 0.8993},
    {"code": "MS-ISR", "label_en": "Manipulated Scale: Inappropriate Scale Range / Truncated Axis", "label_zh": "截断坐标轴或夸大刻度区间", "human_error_rate": 0.8137},
    {"code": "IA", "label_en": "Inverted Axis", "label_zh": "纵/横坐标轴倒置（视觉上升实为下降）", "human_error_rate": 0.7944},
)


def find_prior_path(explicit_path: Path | None = None) -> Path | None:
    if explicit_path is not None:
        p = Path(explicit_path)
        return p if p.is_file() else None
    return None


def load_verified_eval_priors(explicit_path: Path | None = None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Load & SHA-256 verify optional offline eval priors when explicitly supplied; defaults to pure deterministic mode."""
    if explicit_path is None:
        return None, {"mode": "deterministic_builtin", "verified": True, "path": None}
    path = find_prior_path(explicit_path)
    if path is None:
        return None, {"mode": "fallback_missing", "verified": False, "path": None}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("schema_version") != PRIOR_SCHEMA_VERSION:
            return None, {"mode": "fallback_schema_mismatch", "verified": False, "path": str(path)}
        payload = raw.get("payload")
        declared = str(raw.get("payload_sha256") or "")
        computed = canonical_sha256(payload)
        if not declared or declared != computed:
            return None, {"mode": "fallback_signature_mismatch", "verified": False, "path": str(path)}
        return payload, {
            "mode": "verified_signed_priors",
            "verified": True,
            "path": str(path),
            "payload_sha256": computed,
            "generated_at_utc": raw.get("generated_at_utc"),
        }
    except Exception as exc:
        return None, {"mode": "fallback_load_error", "verified": False, "path": str(path), "error": str(exc)}


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def audit_response_against_source(
    source_text: str,
    draft_text: str,
    *,
    task_type: str = "Summary",
    prior_path: Path | None = None,
) -> dict[str, Any]:
    """Score draft faithfulness vs source using RAGTruth-calibrated logistic priors + sentence span locator."""
    feats = extract_ragtruth_features(source_text, draft_text, task_type=task_type)
    payload, pstatus = load_verified_eval_priors(prior_path)
    risk_prob = None
    threshold = 0.50
    if payload and isinstance(payload.get("ragtruth_faithfulness_calibration"), dict):
        rt = payload["ragtruth_faithfulness_calibration"]
        weights = rt.get("weights") or {}
        means = rt.get("feature_means") or {}
        stds = rt.get("feature_stds") or {}
        bias = float(rt.get("bias", 0.0))
        z = bias
        for fname in RAGTRUTH_FEATURE_NAMES:
            x = float(feats.get(fname, 0.0))
            mu = float(means.get(fname, 0.0))
            sd = max(1e-6, float(stds.get(fname, 1.0)))
            z += float(weights.get(fname, 0.0)) * ((x - mu) / sd)
        risk_prob = round(_sigmoid(z), 4)
        threshold = float(rt.get("recommended_advisory_threshold", 0.50))
    else:
        # Fallback deterministic heuristic when signed prior absent
        z = -1.2 + 2.4 * feats["ungrounded_num_ratio"] + 1.1 * feats["ungrounded_year_count"] + 1.8 * feats["novel_token_ratio"]
        risk_prob = round(_sigmoid(z), 4)

    flagged_spans = locate_ungrounded_sentences(source_text, draft_text)
    level = "high" if risk_prob >= max(0.65, threshold + 0.15) else ("medium" if risk_prob >= threshold else "low")
    return {
        "priors_status": pstatus,
        "task_type": task_type,
        "hallucination_risk_prob": risk_prob,
        "risk_level": level,
        "advisory_threshold": threshold,
        "features": feats,
        "flagged_sentences": flagged_spans,
    }


def audit_chinese_financial_evidence(
    source_pages: dict[int, str],
    draft_text: str,
    *,
    require_page_citations: bool = False,
) -> dict[str, Any]:
    """Deterministic Chinese financial / annual-report evidence gate (CFQA controlled-mutation prototype).

    Detects 3 high-severity factual failure classes plus physical page citation integrity:
      1. `wrong_year` (`CircE`): Draft cites a fiscal year absent from all source pages.
      2. `segment_as_group` (`EntE`): Source scopes a metric to a segment/subsidiary/region/plant,
         while draft escalates the claim to whole-group/company consolidated scope (`全集团/全公司/合并口径`).
      3. `undisclosed_as_zero` (`OutE` / Kleene Unknown->Zero): Source explicitly notes an item is
         undisclosed / unavailable (`未披露/无法在年报中找到/未取得`), while draft asserts `0 / 为零 / 无发生额`
         without preserving the undisclosed caveat.
      4. `invalid_page_citation`: Draft cites `[p.N]` / `第N页` not present in `source_pages`.
    """
    norm_pages = {int(k): str(v or "") for k, v in (source_pages or {}).items()}
    all_src = "\n".join(norm_pages.values())
    draft = str(draft_text or "")
    findings: list[dict[str, Any]] = []

    # 1. Year consistency (CircE)
    src_years = set(_ZH_YEAR_RE.findall(all_src))
    draft_years = set(_ZH_YEAR_RE.findall(draft))
    bad_years = sorted(y for y in draft_years if src_years and y not in src_years)
    if bad_years:
        findings.append({
            "error_type": "wrong_year",
            "frank_category": "CircE",
            "severity": "P0",
            "summary": f"草稿引用了源材料未出现的年份：{', '.join(bad_years)}（源材料年份：{', '.join(sorted(src_years))}）",
            "evidence_pages": sorted(norm_pages.keys()),
        })

    # 2. Segment/subsidiary escalated to whole group (EntE)
    src_has_segment = bool(_ZH_SEGMENT_SCOPE_RE.search(all_src))
    src_has_group = bool(_ZH_GROUP_SCOPE_RE.search(all_src))
    draft_has_group = bool(_ZH_GROUP_SCOPE_RE.search(draft))
    # Also check per-number scope escalation: if a shared numeric value appears in a segment sentence in source
    # and in a group-scope sentence in draft, flag even if source mentions group elsewhere.
    src_sents = [s.strip() for s in re.split(r"[。！？\n]+", all_src) if s.strip()]
    draft_sents = [s.strip() for s in re.split(r"[。！？\n]+", draft) if s.strip()]
    seg_nums: set[str] = set()
    grp_nums: set[str] = set()
    for ss in src_sents:
        nums_here = set(_extract_nums(ss)) - src_years
        if _ZH_SEGMENT_SCOPE_RE.search(ss) and not _ZH_GROUP_SCOPE_RE.search(ss):
            seg_nums.update(nums_here)
        if _ZH_GROUP_SCOPE_RE.search(ss):
            grp_nums.update(nums_here)
    seg_only_nums = seg_nums - grp_nums

    escalated_nums: list[str] = []
    for ds in draft_sents:
        if _ZH_GROUP_SCOPE_RE.search(ds) and not _ZH_SEGMENT_SCOPE_RE.search(ds):
            dnums = set(_extract_nums(ds)) - draft_years
            hit = sorted(dnums & seg_only_nums)
            if hit:
                escalated_nums.extend(hit)

    if escalated_nums or (src_has_segment and not src_has_group and draft_has_group):
        findings.append({
            "error_type": "segment_as_group",
            "frank_category": "EntE",
            "severity": "P0",
            "summary": (
                f"草稿将源材料中仅归属分部/子公司/局部板块的口径扩大为全集团/全公司合并口径"
                + (f"（涉及数值：{', '.join(sorted(set(escalated_nums)))}）" if escalated_nums else "")
            ),
            "evidence_pages": sorted(
                pg for pg, txt in norm_pages.items() if _ZH_SEGMENT_SCOPE_RE.search(txt)
            ),
        })

    # 3. Undisclosed / unavailable turned into zero or definitive negation (OutE / Kleene Unknown -> False/Zero)
    src_undisclosed = bool(_ZH_UNDISCLOSED_SRC_RE.search(all_src))
    if src_undisclosed:
        for ds in draft_sents:
            if _ZH_ASSERT_ZERO_RE.search(ds) and not _ZH_UNKNOWN_PRESERVED_RE.search(ds):
                findings.append({
                    "error_type": "undisclosed_as_zero",
                    "frank_category": "OutE",
                    "severity": "P0",
                    "summary": f"源材料明确标示相关项未披露/未找到，草稿将其武断写为零或无发生（片段：「{ds[:90]}」）",
                    "evidence_pages": sorted(
                        pg for pg, txt in norm_pages.items() if _ZH_UNDISCLOSED_SRC_RE.search(txt)
                    ),
                })
                break

    # 4. Physical page citation verification (exclude internal deck slide cross-references like "见第 7 页页脚" / "详见第 6 页")
    _internal_before = re.compile(r"(?:详见|参见|见|转|参考|如下见|参见本稿|本稿|幻灯片|PPT)\s*$")
    _internal_after = re.compile(r"^\s*(?:页脚|备查|备份|详表|明细|附图|图证|截图|图示|正文|汇总|backup)", re.I)
    cited_pages: list[int] = []
    for m in _ZH_PAGE_CITE_RE.finditer(draft):
        pg_s = m.group(1) or m.group(2) or m.group(3)
        if not pg_s:
            continue
        # Only exempt Chinese "第N页" when clearly framed as an internal slide cross-reference;
        # always keep explicit physical PDF markers "[p.N]" / "p.N" intact.
        if m.group(2):
            prefix = draft[max(0, m.start() - 10):m.start()]
            suffix = draft[m.end():min(len(draft), m.end() + 10)]
            if _internal_before.search(prefix) or _internal_after.search(suffix):
                continue
        cited_pages.append(int(pg_s))
    invalid_pages = sorted({p for p in cited_pages if p not in norm_pages})
    if invalid_pages:
        findings.append({
            "error_type": "invalid_page_citation",
            "frank_category": "CircE",
            "severity": "P1",
            "summary": f"草稿引用了不存在的物理页码：{invalid_pages}（有效源页：{sorted(norm_pages.keys())}）",
            "evidence_pages": sorted(norm_pages.keys()),
        })
    elif require_page_citations and not cited_pages:
        findings.append({
            "error_type": "missing_page_citation",
            "frank_category": "Coverage-",
            "severity": "P1",
            "summary": "要求标注物理证据页码，但草稿未包含任何 [p.N] 或 第N页 引用。",
            "evidence_pages": sorted(norm_pages.keys()),
        })

    return {
        "passed": len(findings) == 0,
        "finding_count": len(findings),
        "error_types": sorted({f["error_type"] for f in findings}),
        "cited_pages": sorted(set(cited_pages)),
        "valid_source_pages": sorted(norm_pages.keys()),
        "findings": findings,
    }


def check_source_grounding_deterministic(
    source_texts: dict[str, str] | str,
    draft_text: str,
    *,
    require_page_citations: bool = False,
) -> dict[str, Any]:
    """Pure deterministic source-vs-draft grounding gate (zero ML logistic false-blocks).

    Combines exact ungrounded year/number/entity span detection with Chinese financial/management
    scope-escalation (`segment_as_group`) and Kleene Unknown->Zero (`undisclosed_as_zero`) checks.
    """
    if isinstance(source_texts, str):
        pages: dict[int, str] = {1: source_texts}
        combined_src = source_texts
    else:
        pages = {}
        chunks: list[str] = []
        for idx, (label, text) in enumerate((source_texts or {}).items(), 1):
            t = str(text or "")
            pages[idx] = t
            chunks.append(f"[{label}]\n{t}")
        combined_src = "\n\n".join(chunks)

    spans = locate_ungrounded_sentences(combined_src, draft_text)
    cfqa = audit_chinese_financial_evidence(
        pages,
        draft_text,
        require_page_citations=require_page_citations,
    )
    ungrounded_years = sorted({y for s in spans for y in s.get("ungrounded_years") or []})
    ungrounded_nums = sorted({n for s in spans for n in s.get("ungrounded_numbers") or []})
    return {
        "mode": "deterministic_grounding",
        "passed": cfqa["passed"] and not ungrounded_years,
        "ungrounded_years": ungrounded_years,
        "ungrounded_numbers": ungrounded_nums,
        "flagged_sentences": spans,
        "cfqa_findings": cfqa["findings"],
        "cfqa_error_types": cfqa["error_types"],
    }


def get_calvi_misleader_risk_prior(prior_path: Path | None = None) -> dict[str, Any]:
    """Return CALVI visual deception rankings (explicit signed file or compact deterministic built-in list)."""
    payload, pstatus = load_verified_eval_priors(prior_path)
    if payload and isinstance(payload.get("calvi_deception_baseline"), dict):
        return {"priors_status": pstatus, **payload["calvi_deception_baseline"]}
    return {
        "priors_status": pstatus,
        "misleader_ranking": [dict(row) for row in _BUILTIN_CALVI_TOP_MISLEADERS],
        "note": "Built-in deterministic CALVI top-5 visual misleader checklist.",
    }


def get_balance_annotation_guidance(prior_path: Path | None = None) -> dict[str, Any]:
    """Return Striking-a-Balance empirical modality guidance (explicit signed file or compact built-in)."""
    payload, pstatus = load_verified_eval_priors(prior_path)
    if payload and isinstance(payload.get("striking_balance_comprehension_baseline"), dict):
        return {"priors_status": pstatus, **payload["striking_balance_comprehension_baseline"]}
    return {
        "priors_status": pstatus,
        "note": "Annotate key takeaways directly on charts rather than duplicating chart readouts in long prose.",
    }
