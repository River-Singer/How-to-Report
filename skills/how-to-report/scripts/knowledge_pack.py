#!/usr/bin/env python3
"""Deterministic Lightweight Knowledge Packer (`htr.knowledge-pack.v1`, Pure Python Stdlib).

Implements lightweight AKR-05 (Tier-0/1/2 + bilingual BM25/bigram coverage + `requires` DAG
closure + greedy marginal-gain-per-char knapsack) reusing `discovery_context.Catalog`.

Architecture invariants:
1. Knowledge Markdown files remain the single source of truth (SSOT).
2. Mandatory protections (`Tier-0` core norms/contracts + reserved user facts budget) are
   NEVER pruned by the optimizer.
3. Tier-2 deep theory (`philosophy/`, `epistemology/`, `sources.md`, etc.) stays cold
   (excluded by default) to cut default context by 50-70%+, while preserving host AI
   escape hatches (`--expand <id>`, `--include-theory`, `--override`).
4. Zero GPU, zero external packages, zero Agent Runtime state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from discovery_context import Catalog, DEFAULT_CATALOG, digest, regular  # noqa: E402
try:
    from facet_router import FacetRouter, load_verified_priors  # noqa: E402
except Exception:  # pragma: no cover - defensive fallback if shipped standalone
    FacetRouter = None  # type: ignore[assignment]
    load_verified_priors = None  # type: ignore[assignment]

SCHEMA_VERSION = "htr.knowledge-pack.v1"

# Tier-0 core contracts/standards: protected when in scope (kept lean so optional query budget stays ample).
TIER0_BD_IDS = frozenset({
    "workflow",
})
TIER0_REF_FILES = frozenset({
    "report-standard.md",
})

# Tier-2 deep theory / cold-storage path prefixes (excluded unless --include-theory or --expand).
# Note: `applications/` (e.g. management-accounting) stays Tier-1 operational so real business queries match it.
TIER2_BD_PREFIXES = (
    "philosophy/",
    "epistemology/",
    "architecture/",
    "evaluation/",
)
TIER2_BD_FILES = frozenset({
    "sources.md",
    "index.md",
    "README.md",
})
TIER2_REF_FILES = frozenset({
    "topic-index.md",
    "workspace-contract.md",
    "host-capabilities.md",
    "graph-model.md",
    "diagram-semiotics-and-weight.md",
})

# Compact high-ROI presentation/visual guidance cards eligible for the reserved visual quota slot
# (ordered by general cross-scenario utility when domain/method cards fill the primary slots).
VISUAL_SLOT_CANDIDATES: tuple[str, ...] = (
    "ref-ppt-data-display",
    "ref-storyline-to-ppt-bridge",
    "ref-ppt-grid-design",
    "ref-ppt-visual-recipes",
    "ref-ppt-explanatory-content",
    "ref-ppt-visual-design",
)
VISUAL_CARD_IDS = frozenset(VISUAL_SLOT_CANDIDATES) | frozenset({
    "ref-diagram-logic-and-focus",
    "ref-ppt-chart-usage",
    "ref-ppt-component-system",
    "ref-ppt-layout",
    "ref-ppt-storybook",
    "ref-ppt-tables",
})

DEFAULT_MAX_ITEMS = 4

ZH_RECENCY_ANCHOR = (
    "尾部复述红线（report-standard.md 锁定，严禁被多份领域参考文档稀释）："
    "(1) 书面议论体（论点—论据—论证—下一步安排）；"
    "(2) 隐性第一人称，禁写“我/我们/本人/笔者”；"
    "(3) 不对听众说话，禁写“请您/您看/各位领导/大家好”；"
    "(4) 未提供的数据严禁编造，显式标为【待核实/open_fork】；"
    "(5) 仅调用与当前决策直接相关的框架要点，严禁为展示知识卡而堆砌篇幅。"
)
EN_RECENCY_ANCHOR = (
    "Tail Recency Anchor (report-standard.md — do not dilute under multi-card context): "
    "(1) Crisp executive claim-evidence-reasoning-next-steps prose; "
    "(2) Never fabricate unprovided metrics — mark gaps explicitly as [TBD / open_fork]; "
    "(3) Stay concise: apply only decision-relevant frameworks without stuffing every loaded card."
)

# High-frequency HTR reference reading prerequisites (mirrors explicit cross-doc prerequisites)
HTR_REF_PREREQUISITES: dict[str, tuple[str, ...]] = {
    "ref-ppt-grid-design": ("ref-ppt-handoff",),
    "ref-ppt-grid-patterns": ("ref-ppt-grid-design",),
    "ref-ppt-tables": ("ref-ppt-data-display",),
}

_EXPLICIT_EN_OUTPUT_RE = re.compile(
    r"(?:用英文|以英文|纯英文|全英文|英文版|英文撰写|英文写|英文汇报|英文小结|\bin\s+english\b|\benglish\s+(?:version|summary|memo|brief|report|deck|slides?)\b)",
    re.IGNORECASE,
)
_EXPLICIT_ZH_OUTPUT_RE = re.compile(
    r"(?:用中文|以中文|纯中文|中文版|中文撰写|中文写|中文汇报|中文小结|\bin\s+chinese\b|\bchinese\s+(?:version|summary|memo|brief|report|deck|slides?)\b)",
    re.IGNORECASE,
)
_EXPLICIT_NO_PPT_RE = re.compile(
    r"(?:不制作\s*ppt|不做\s*ppt|不要\s*ppt|不用\s*ppt|无须\s*ppt|无需\s*ppt|非\s*ppt|仅交付段落|仅文字|纯文字|书面小结|文字汇报|一页纸摘要|邮件汇报|只改一段|局部修改|\bno\s+(?:ppt|pptx|slides?|deck)\b|\btext[- ]only\b|\bwritten\s+(?:summary|memo|brief|paragraph)\b|\bplain\s+text\b|\bemail\s+(?:summary|brief|update)\b)",
    re.IGNORECASE,
)
_EXPLICIT_PPT_RE = re.compile(
    r"(?:\bpptx?\b|\bslides?\b|\bdeck\b|演示文稿|幻灯片|做\s*ppt|生成\s*ppt|排页|版式|母版|图示)",
    re.IGNORECASE,
)
_MD_HEADING_RE = re.compile(r"(?m)^(#{1,3})\s+(.+?)\s*$")


def resolve_target_output_language(query: str, explicit: str = "auto") -> str:
    """Resolve target deliverable language ('zh' | 'en') from explicit directive BEFORE query script."""
    e = str(explicit or "auto").strip().lower()
    if e in ("zh", "en"):
        return e
    q = str(query or "")
    has_en_dir = bool(_EXPLICIT_EN_OUTPUT_RE.search(q))
    has_zh_dir = bool(_EXPLICIT_ZH_OUTPUT_RE.search(q))
    if has_en_dir and not has_zh_dir:
        return "en"
    if has_zh_dir and not has_en_dir:
        return "zh"
    return "zh" if CJK_CHAR_RE.search(q) else "en"


def resolve_deliverable_mode(query: str, explicit: str = "auto") -> str:
    """Resolve deliverable modality ('ppt' | 'plain_text' | 'patch' | 'report_plan')."""
    e = str(explicit or "auto").strip().lower()
    if e in ("ppt", "slides", "deck"):
        return "ppt"
    if e in ("memo", "brief", "email", "doc", "text", "plain_text"):
        return "plain_text"
    if e in ("patch", "edit"):
        return "patch"
    q = str(query or "")
    if _EXPLICIT_NO_PPT_RE.search(q):
        return "plain_text"
    if _EXPLICIT_PPT_RE.search(q):
        return "ppt"
    return "report_plan"


def _extract_section_anchors(text: str, max_sections: int = 8) -> list[dict[str, Any]]:
    """Extract lightweight H1-H3 section anchors (heading + char offset) for long reference docs."""
    anchors: list[dict[str, Any]] = []
    for m in _MD_HEADING_RE.finditer(text):
        anchors.append({
            "level": len(m.group(1)),
            "heading": m.group(2).strip()[:90],
            "char_offset": m.start(),
        })
        if len(anchors) >= max_sections:
            break
    return anchors

CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
LATIN_WORD_RE = re.compile(r"[a-z0-9][a-z0-9_-]{1,}", re.IGNORECASE)
MD_H1_RE = re.compile(r"(?m)^#\s+(.+?)\s*$")


def _estimate_tokens(text: str) -> int:
    cjk = len(CJK_CHAR_RE.findall(text))
    non_cjk = max(0, len(text) - cjk)
    return cjk + max(0, round(non_cjk / 4))


def tokenize_bilingual(text: str) -> list[str]:
    """Extract lowercase Latin words + CJK unigrams and bigrams (zero external NLP deps)."""
    if not text:
        return []
    lower = text.casefold()
    tokens: list[str] = []
    tokens.extend(LATIN_WORD_RE.findall(lower))
    # Extract contiguous CJK runs and emit bigrams (high precision) + unigrams (recall).
    for run in re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]+", lower):
        if len(run) == 1:
            tokens.append(run)
        else:
            for i in range(len(run) - 1):
                tokens.append(run[i : i + 2])
            for ch in run:
                tokens.append(ch)
    return tokens


def _classify_bd_tier(entry_id: str, rel_path: str) -> str:
    if entry_id in TIER0_BD_IDS:
        return "tier0_mandatory"
    if rel_path in TIER2_BD_FILES or any(rel_path.startswith(p) for p in TIER2_BD_PREFIXES):
        return "tier2_cold_theory"
    return "tier1_operational"


def _classify_ref_tier(filename: str) -> str:
    if filename in TIER0_REF_FILES:
        return "tier0_mandatory"
    if filename in TIER2_REF_FILES:
        return "tier2_cold_theory"
    return "tier1_operational"


def _extract_md_title_and_summary(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8-sig")
    m = MD_H1_RE.search(raw)
    title = m.group(1).strip() if m else path.stem
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    summary = " ".join(lines[:3])[:260]
    return title, summary


def _discover_roots(root: Path | None) -> dict[str, Path | None]:
    """Locate BD catalog and reference directories for both skill-src and installed layouts."""
    if root is not None:
        base = root.resolve()
        bd_cat = base / "knowledge" / "business-discovery" / "catalog.json"
        if not bd_cat.is_file():
            bd_cat = base / "shared" / "knowledge" / "business-discovery" / "catalog.json"
        ref_dirs: list[Path] = []
        for cand in (
            base / "references",
            base / "shared" / "references",
            base / "how-to-report" / "references",
        ):
            if cand.is_dir():
                ref_dirs.append(cand)
        return {"bd_catalog": bd_cat if bd_cat.is_file() else None, "ref_dirs": ref_dirs}

    # Default auto-discovery relative to this script
    parent = SCRIPT_DIR.parent  # skill-src/shared or installed skill root
    bd_cat = DEFAULT_CATALOG if DEFAULT_CATALOG.is_file() else None
    ref_dirs = []
    if (parent / "references").is_dir():
        ref_dirs.append(parent / "references")
    # If running inside skill-src/shared/scripts, also discover sibling how-to-report/references
    htr_refs = parent.parent / "how-to-report" / "references"
    if parent.name == "shared" and htr_refs.is_dir():
        ref_dirs.append(htr_refs)
    return {"bd_catalog": bd_cat, "ref_dirs": ref_dirs}


class KnowledgeIndex:
    """Unified read-only metadata index across BD Catalog + HTR/Shared references."""

    def __init__(self, *, root: Path | None = None, scope: str = "all"):
        if scope not in ("all", "bd", "htr"):
            raise ValueError(f"unsupported scope {scope!r}; expected all, bd, or htr")
        self.root = root.resolve() if root is not None else None
        self.scope = scope
        locs = _discover_roots(root)
        self.bd_catalog: Catalog | None = None
        self.items: dict[str, dict[str, Any]] = {}

        if scope in ("all", "bd") and locs["bd_catalog"] is not None:
            self.bd_catalog = Catalog(locs["bd_catalog"])
            for eid, entry in self.bd_catalog.entries.items():
                fp = regular(self.bd_catalog.root / entry["path"])
                raw = fp.read_bytes()
                text = raw.decode("utf-8-sig")
                tier = _classify_bd_tier(eid, entry["path"])
                self.items[eid] = {
                    "id": eid,
                    "source": "bd",
                    "tier": tier,
                    "title": entry["title"],
                    "summary": entry["summary"],
                    "path": f"knowledge/business-discovery/{entry['path']}",
                    "abs_path": fp,
                    "requires": list(entry.get("requires", [])),
                    "related": list(entry.get("related", [])),
                    "chars": len(text),
                    "est_tokens": _estimate_tokens(text),
                    "sha256": digest(raw),
                }

        if scope in ("all", "htr"):
            seen_names: set[str] = set()
            for rdir in locs["ref_dirs"]:
                for fp in sorted(rdir.glob("*.md"), key=lambda p: p.name):
                    if fp.name in seen_names:
                        continue
                    seen_names.add(fp.name)
                    fp_checked = regular(fp)
                    raw = fp_checked.read_bytes()
                    text = raw.decode("utf-8-sig")
                    title, summary = _extract_md_title_and_summary(fp_checked)
                    rid = f"ref-{fp.stem.lower()}"
                    if rid in self.items:
                        rid = f"htr-{rid}"
                    tier = _classify_ref_tier(fp.name)
                    reqs = list(HTR_REF_PREREQUISITES.get(rid, ()))
                    self.items[rid] = {
                        "id": rid,
                        "source": "references",
                        "tier": tier,
                        "title": title,
                        "summary": summary,
                        "path": f"references/{fp.name}",
                        "abs_path": fp_checked,
                        "requires": reqs,
                        "related": [],
                        "chars": len(text),
                        "est_tokens": _estimate_tokens(text),
                        "sha256": digest(raw),
                        "section_anchors": _extract_section_anchors(text) if len(text) >= 3500 else [],
                    }

    def close_requires(self, ids: list[str]) -> list[str]:
        """Return topological prerequisite closure for requested IDs."""
        ordered: list[str] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(item_id: str) -> None:
            if item_id not in self.items:
                raise ValueError(f"unknown knowledge id: {item_id}")
            if item_id in visiting:
                raise ValueError(f"knowledge prerequisite cycle: {item_id}")
            if item_id in visited:
                return
            visiting.add(item_id)
            for req in self.items[item_id]["requires"]:
                if req in self.items:
                    visit(req)
            visiting.remove(item_id)
            visited.add(item_id)
            ordered.append(item_id)

        for iid in ids:
            visit(iid)
        return ordered

    def audit_bloat(self) -> dict[str, Any]:
        by_tier: dict[str, dict[str, int]] = {
            "tier0_mandatory": {"files": 0, "chars": 0, "est_tokens": 0},
            "tier1_operational": {"files": 0, "chars": 0, "est_tokens": 0},
            "tier2_cold_theory": {"files": 0, "chars": 0, "est_tokens": 0},
        }
        for item in self.items.values():
            bucket = by_tier[item["tier"]]
            bucket["files"] += 1
            bucket["chars"] += item["chars"]
            bucket["est_tokens"] += item["est_tokens"]
        total_files = sum(b["files"] for b in by_tier.values())
        total_chars = sum(b["chars"] for b in by_tier.values())
        total_tokens = sum(b["est_tokens"] for b in by_tier.values())
        cold_ratio = round(by_tier["tier2_cold_theory"]["chars"] / max(1, total_chars), 4)
        top_largest = sorted(
            (
                {"id": it["id"], "tier": it["tier"], "path": it["path"], "chars": it["chars"], "est_tokens": it["est_tokens"]}
                for it in self.items.values()
            ),
            key=lambda x: (-x["chars"], x["id"]),
        )[:10]
        return {
            "schema_version": SCHEMA_VERSION,
            "mode": "audit_bloat",
            "scope": self.scope,
            "total_files": total_files,
            "total_chars": total_chars,
            "total_est_tokens": total_tokens,
            "by_tier": by_tier,
            "cold_theory_share_chars": cold_ratio,
            "top_largest": top_largest,
        }

    def pack(
        self,
        query: str,
        *,
        budget_chars: int = 24000,
        max_items: int = DEFAULT_MAX_ITEMS,
        expand_ids: list[str] | None = None,
        mandatory_ids: list[str] | None = None,
        include_theory: bool = False,
        include_bodies: bool = True,
        user_facts_chars: int = 0,
        priors_path: Path | None = None,
        use_priors: bool = True,
        reserve_visual_slot: bool | None = None,
        output_language: str = "auto",
        deliverable: str = "auto",
    ) -> dict[str, Any]:
        if budget_chars < 500:
            raise ValueError("budget_chars must be >= 500")
        if user_facts_chars < 0:
            raise ValueError("user_facts_chars must be >= 0")

        target_language = resolve_target_output_language(query, explicit=output_language)
        deliverable_mode = resolve_deliverable_mode(query, explicit=deliverable)
        is_text_only_deliverable = deliverable_mode in ("plain_text", "patch")

        q_tokens = tokenize_bilingual(query)
        q_unique = list(dict.fromkeys(q_tokens))

        # 0. Optional GCP empirical prior hot-plug + AKR-01 5D facet routing (Level-1 Hard Fallback).
        priors_payload: dict[str, Any] | None = None
        prior_status: dict[str, Any] = {
            "priors_loaded": False,
            "fallback_mode": "deterministic_baseline",
            "reason": "disabled_by_caller" if not use_priors else "router_unavailable",
            "path": None,
            "payload_sha256": None,
        }
        facet_route: dict[str, Any] | None = None
        if use_priors and load_verified_priors is not None:
            priors_payload, prior_status = load_verified_priors(
                priors_path, root=self.root, allow_auto_discover=True
            )
        if FacetRouter is not None:
            try:
                router = FacetRouter(
                    priors_path=priors_path if use_priors else None,
                    root=self.root,
                    use_priors=use_priors and prior_status.get("priors_loaded", False),
                )
                facet_route = router.classify(query)
            except (OSError, ValueError):
                facet_route = None

        # 1. Resolve mandatory Tier-0 protections + caller-specified mandatory IDs (NEVER pruned).
        # Always union locked Tier-0 (workflow + report-standard) with any caller-supplied mandatory_ids
        # so explicit mandatory_ids can NEVER accidentally drop report-standard.md!
        auto_mandatory = sorted(
            iid for iid, it in self.items.items()
            if it["tier"] == "tier0_mandatory"
        )
        if mandatory_ids is not None:
            mand_seed = list(dict.fromkeys([*auto_mandatory, *mandatory_ids]))
        else:
            mand_seed = auto_mandatory
        mand_closed = self.close_requires(mand_seed) if mand_seed else []

        # 2. Resolve explicit --expand IDs (escape hatch allowing Tier-2 deep theory on demand).
        exp_seed = [eid for eid in (expand_ids or []) if eid not in mand_closed]
        exp_closed = [iid for iid in (self.close_requires(exp_seed) if exp_seed else []) if iid not in mand_closed]

        selected: list[str] = [*mand_closed, *exp_closed]
        selected_set: set[str] = set(selected)
        used_chars = sum(self.items[iid]["chars"] for iid in selected)
        min_required_budget_chars = user_facts_chars + used_chars
        budget_feasible = min_required_budget_chars <= budget_chars
        budget_shortfall_chars = max(0, min_required_budget_chars - budget_chars)
        effective_knowledge_budget = max(0, budget_chars - user_facts_chars)

        # 3. Filter candidate pool (Tier-2 excluded by default unless include_theory=True).
        # Plain-text / patch deliverables exclude PPT-only layout/visual references unless explicitly expanded.
        cold_excluded: list[str] = []
        candidates: list[str] = []
        for iid, it in self.items.items():
            if iid in selected_set:
                continue
            if it["tier"] == "tier2_cold_theory" and not include_theory:
                cold_excluded.append(iid)
                continue
            if is_text_only_deliverable and (iid.startswith("ref-ppt-") or iid in VISUAL_CARD_IDS):
                continue
            candidates.append(iid)

        # 4. Build lightweight BM25-weighted token coverage table over metadata (id + title + summary + path).
        # Index all items (including cold_excluded) so escape_hatch hints carry real relevance scores,
        # while keeping cold_excluded strictly out of `candidates`.
        doc_tokens: dict[str, dict[str, float]] = {}
        df: dict[str, int] = {}
        all_pool = list(self.items.keys())
        doc_lens: dict[str, int] = {}
        for iid in all_pool:
            it = self.items[iid]
            t_id = tokenize_bilingual(it["id"] + " " + it["title"])
            t_sum = tokenize_bilingual(it["summary"] + " " + it["path"])
            tf_w: dict[str, float] = {}
            for tok in t_id:
                tf_w[tok] = tf_w.get(tok, 0.0) + 2.5
            for tok in t_sum:
                tf_w[tok] = tf_w.get(tok, 0.0) + 1.0
            doc_tokens[iid] = tf_w
            doc_lens[iid] = max(1, len(t_id) + len(t_sum))
            for tok in tf_w:
                df[tok] = df.get(tok, 0) + 1

        n_docs = max(1, len(all_pool))
        avg_dl = sum(doc_lens.values()) / n_docs

        # Query term IDF weights & bounded probabilistic coverage c_{t,d} in [0, 0.95]
        term_weights: dict[str, float] = {}
        cov: dict[str, dict[str, float]] = {}
        for tok in q_unique:
            idf = math.log(1.0 + (n_docs - df.get(tok, 0) + 0.5) / (df.get(tok, 0) + 0.5))
            # Boost CJK bigrams & Latin words over single CJK unigrams
            gram_boost = 1.6 if (len(tok) >= 2) else 0.7
            term_weights[tok] = max(0.2, idf) * gram_boost

        for iid in all_pool:
            tf_w = doc_tokens[iid]
            dl = doc_lens[iid]
            c_map: dict[str, float] = {}
            for tok in q_unique:
                tf = tf_w.get(tok, 0.0)
                if tf > 0:
                    bm25 = (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * dl / max(1.0, avg_dl)))
                    c_map[tok] = min(0.95, 1.0 - math.exp(-0.8 * bm25))
            cov[iid] = c_map

        # Optional AKR-04/05 multilingual semantic facet coverage & sparse synergy from verified priors
        active_facet_weights: dict[str, float] = {}
        doc_facet_cov: dict[str, dict[str, float]] = {}
        synergy_pairs: list[tuple[str, str, float]] = []
        if priors_payload is not None and facet_route is not None:
            for dim_items in (facet_route.get("active_facets") or {}).values():
                for fi in dim_items:
                    active_facet_weights[fi["id"]] = max(
                        active_facet_weights.get(fi["id"], 0.0),
                        2.6 * float(fi.get("prob", 0.4)),
                    )
            # If UNDER_SPECIFIED / few active facets, take top-2 scenario facets softly
            if not active_facet_weights and facet_route.get("routing_status") != "OUT_OF_SCOPE_FALLBACK":
                for sc in (facet_route.get("top_scenarios") or [])[:1]:
                    for vals in (sc.get("facets") or {}).values():
                        for fid in vals:
                            active_facet_weights[fid] = 1.0
            raw_cov = priors_payload.get("doc_facet_coverage") or {}
            if isinstance(raw_cov, dict):
                doc_facet_cov = raw_cov
            for sp in priors_payload.get("sparse_synergy_pairs") or []:
                a, b = sp.get("a"), sp.get("b")
                bonus = float(sp.get("synergy_bonus", 0.0))
                if a in self.items and b in self.items and bonus > 0:
                    synergy_pairs.append((a, b, bonus))

        def _coverage_score(id_set: set[str]) -> float:
            # 1) Deterministic bilingual BM25 probabilistic coverage F_cov^lex(S)
            total = 0.0
            for tok, w in term_weights.items():
                miss_prob = 1.0
                for iid in id_set:
                    miss_prob *= (1.0 - cov.get(iid, {}).get(tok, 0.0))
                total += w * (1.0 - miss_prob)
            # 2) Optional GCP multilingual facet coverage F_cov^sem(S) (bridges EN queries -> ZH MDs)
            if active_facet_weights and doc_facet_cov:
                for fid, wf in active_facet_weights.items():
                    miss_f = 1.0
                    for iid in id_set:
                        p_jf = float(doc_facet_cov.get(iid, {}).get(fid, 0.0))
                        if p_jf > 0.0:
                            miss_f *= (1.0 - min(0.95, p_jf))
                    total += wf * (1.0 - miss_f)
            # 3) Optional sparse complementary synergy F_syn(S) = sum_{(j,k) in E+} s_{jk} x_j x_k
            if synergy_pairs:
                for a, b, bonus in synergy_pairs:
                    if a in id_set and b in id_set:
                        total += bonus
            return total

        # 5. Greedy marginal-coverage-per-char knapsack with prerequisite closure (AKR-05).
        # If AKR-01 explicitly flags OUT_OF_SCOPE_FALLBACK, skip domain-card injection (keep Tier-0 lean).
        # Stage 4 micro-iteration: reserve 1 compact visual/layout quota slot when scope includes HTR visual
        # references (`scope != 'bd'`), `max_items >= 2`, and the query is in-scope, preventing domain cards
        # from crowding out presentation/visual guidance (`Q_visual` squeeze fix).
        current_score = _coverage_score(selected_set)
        optional_selected: list[dict[str, Any]] = []
        remaining_budget = max(0, effective_knowledge_budget - used_chars)
        skip_optional_due_to_oos = bool(
            (not budget_feasible)
            or (facet_route is not None and facet_route.get("routing_status") == "OUT_OF_SCOPE_FALLBACK")
        )
        available_visual_cands = [
            vid for vid in VISUAL_SLOT_CANDIDATES
            if vid in self.items and vid not in selected_set and self.items[vid]["tier"] != "tier2_cold_theory"
        ]
        min_visual_chars = min((self.items[v]["chars"] for v in available_visual_cands), default=0)
        if reserve_visual_slot is None:
            want_visual_slot = bool(
                self.scope != "bd"
                and not is_text_only_deliverable
                and max_items >= 2
                and not skip_optional_due_to_oos
                and available_visual_cands
                and not (selected_set & VISUAL_CARD_IDS)
            )
        else:
            want_visual_slot = bool(
                reserve_visual_slot
                and max_items >= 1
                and not skip_optional_due_to_oos
                and available_visual_cands
                and not (selected_set & VISUAL_CARD_IDS)
            )

        domain_slot_limit = (max_items - 1) if (want_visual_slot and max_items >= 2) else max_items
        visual_reserved_chars = min_visual_chars if (want_visual_slot and remaining_budget >= min_visual_chars) else 0

        while not skip_optional_due_to_oos and len(optional_selected) < domain_slot_limit and remaining_budget > 0:
            # Keep minimal headroom for the reserved visual card unless a visual card is already picked.
            has_visual_now = bool(selected_set & VISUAL_CARD_IDS)
            eff_budget = remaining_budget if has_visual_now else max(0, remaining_budget - visual_reserved_chars)
            best_choice: tuple[float, float, int, str, list[str]] | None = None
            for cand in candidates:
                if cand in selected_set:
                    continue
                bundle = [x for x in self.close_requires([cand]) if x not in selected_set]
                if not include_theory and any(
                    self.items[x]["tier"] == "tier2_cold_theory" for x in bundle
                ):
                    continue
                bundle_chars = sum(self.items[x]["chars"] for x in bundle)
                cand_is_visual = bool(set(bundle) & VISUAL_CARD_IDS)
                if bundle_chars > (remaining_budget if cand_is_visual else eff_budget):
                    continue
                new_score = _coverage_score(selected_set | set(bundle))
                delta = new_score - current_score
                if delta <= 1e-6:
                    continue
                # Floor denominator at 1,500 chars so tiny 300-char redirect stubs cannot game density
                # ahead of high-gain substantive operational cards.
                density = delta / max(1500.0, float(bundle_chars))
                rank_key = (density, delta, -bundle_chars, cand)
                if best_choice is None or rank_key > best_choice[:4]:
                    best_choice = (*rank_key, bundle)
            if best_choice is None:
                break
            density, delta, _, chosen_id, bundle = best_choice
            for x in bundle:
                selected.append(x)
                selected_set.add(x)
                used_chars += self.items[x]["chars"]
                remaining_budget = max(0, effective_knowledge_budget - used_chars)
            current_score += delta
            optional_selected.append({
                "id": chosen_id,
                "bundle_added": bundle,
                "marginal_coverage_gain": round(delta, 4),
                "gain_per_1k_chars": round(density * 1000.0, 4),
                "bundle_chars": sum(self.items[x]["chars"] for x in bundle),
                "slot_role": "visual" if (set(bundle) & VISUAL_CARD_IDS) else "domain",
            })

        # Fill reserved visual/presentation quota slot if no visual card was already selected.
        visual_slot_id: str | None = None
        if (
            want_visual_slot
            and len(optional_selected) < max_items
            and remaining_budget > 0
            and not (selected_set & VISUAL_CARD_IDS)
        ):
            best_vis: tuple[float, int, int, str, list[str]] | None = None
            for idx_pref, vid in enumerate(available_visual_cands):
                if vid in selected_set:
                    continue
                bundle = [x for x in self.close_requires([vid]) if x not in selected_set]
                bundle_chars = sum(self.items[x]["chars"] for x in bundle)
                if bundle_chars > remaining_budget:
                    continue
                new_score = _coverage_score(selected_set | set(bundle))
                delta = new_score - current_score
                # Rank by coverage delta first, then curated priority order, then tighter char footprint
                vis_key = (round(delta, 6), -idx_pref, -bundle_chars, vid)
                if best_vis is None or vis_key > best_vis[:4]:
                    best_vis = (*vis_key, bundle)
            if best_vis is not None:
                delta, _, _, chosen_vid, bundle = best_vis
                for x in bundle:
                    selected.append(x)
                    selected_set.add(x)
                    used_chars += self.items[x]["chars"]
                    remaining_budget = max(0, effective_knowledge_budget - used_chars)
                current_score += delta
                visual_slot_id = chosen_vid
                optional_selected.append({
                    "id": chosen_vid,
                    "bundle_added": bundle,
                    "marginal_coverage_gain": round(delta, 4),
                    "gain_per_1k_chars": round((delta / max(1500.0, float(sum(self.items[x]["chars"] for x in bundle)))) * 1000.0, 4),
                    "bundle_chars": sum(self.items[x]["chars"] for x in bundle),
                    "slot_role": "visual_reserved",
                })
        elif selected_set & VISUAL_CARD_IDS:
            # Record existing visual card if domain loop naturally chose one
            for iid in selected:
                if iid in VISUAL_CARD_IDS:
                    visual_slot_id = iid
                    break

        baseline_full_chars = sum(it["chars"] for it in self.items.values())
        baseline_full_tokens = sum(it["est_tokens"] for it in self.items.values())
        pack_tokens = sum(self.items[iid]["est_tokens"] for iid in selected)
        char_savings_ratio = round(1.0 - (used_chars / max(1, baseline_full_chars)), 4)

        documents: list[dict[str, Any]] = []
        for iid in selected:
            it = self.items[iid]
            doc_entry: dict[str, Any] = {
                "id": iid,
                "source": it["source"],
                "tier": it["tier"],
                "title": it["title"],
                "path": it["path"],
                "chars": it["chars"],
                "est_tokens": it["est_tokens"],
                "sha256": it["sha256"],
                "requires": it["requires"],
            }
            if it.get("section_anchors"):
                doc_entry["section_anchors"] = it["section_anchors"]
            if include_bodies:
                doc_entry["text"] = it["abs_path"].read_text(encoding="utf-8-sig")
            documents.append(doc_entry)

        # Surface top cold-theory candidates in case the host AI wants to --expand them.
        cold_suggestions = sorted(
            (
                {
                    "id": cid,
                    "title": self.items[cid]["title"],
                    "score": round(sum(term_weights[t] * cov.get(cid, {}).get(t, 0.0) for t in q_unique), 3),
                }
                for cid in cold_excluded
            ),
            key=lambda x: (-x["score"], x["id"]),
        )
        cold_suggestions = [c for c in cold_suggestions if c["score"] > 0][:3]

        # Surface empirical advisories from verified Stage 1 corpus priors (lightweight, non-blocking)
        empirical_advisories: list[str] = []
        if priors_payload is not None:
            corp = (priors_payload.get("empirical_corpus_priors") or {}).get("akr03_discourse_and_move_priors") or {}
            has_cjk = bool(CJK_CHAR_RE.search(query))
            active_ids = set(facet_route.get("active_facet_ids", [])) if facet_route else set()
            if has_cjk and ({"T_ROUTINE_SYNC", "I_REPORT_STATUS", "I_REVIEW_RETRO"} & active_ids or not active_ids):
                num_rate = round(float(corp.get("vcsum_zh_numeric_anchor_rate", 0.033)) * 100, 1)
                dis_rate = round(float(corp.get("vcsum_zh_dissent_retention_rate", 0.004)) * 100, 1)
                empirical_advisories.append(
                    f"Stage 1 ZH 语料统计提醒（VCSum）：公开中文会议摘要中数字关键词出现率仅 {num_rate}%、异议关键词出现率仅 {dis_rate}%（关键词命中口径，非原文保留率），撰写正式汇报时请显式核对量化锚点与未决分歧。"
                )
            if {"D_RISK_AUDIT_COMPLIANCE", "I_DISCLOSE_AUDIT", "I_APPROVE_DECIDE"} & active_ids:
                gao_dis = round(float(corp.get("gao_agency_dissent_disclosure_rate", 0.237)) * 100, 1)
                gao_lim = round(float(corp.get("gao_data_limitation_disclosure_rate", 0.194)) * 100, 1)
                empirical_advisories.append(
                    f"Stage 1 审计/审批语料统计提醒（GovReport-QS GAO）：公开样本中异议关键词出现率 {gao_dis}%、口径局限关键词出现率 {gao_lim}%，建议执行正反双极性核查（Coverage^-）。"
                )

        recency_anchor = ZH_RECENCY_ANCHOR if target_language == "zh" else EN_RECENCY_ANCHOR

        return {
            "schema_version": SCHEMA_VERSION,
            "mode": "pack",
            "scope": self.scope,
            "query": query,
            "target_output_language": target_language,
            "deliverable_mode": deliverable_mode,
            "architecture_red_line": "mandatory_tier0_and_user_facts_never_pruned",
            "user_facts_reserved_chars": user_facts_chars,
            "budget_chars": budget_chars,
            "effective_knowledge_budget_chars": effective_knowledge_budget,
            "budget_feasible": budget_feasible,
            "min_required_budget_chars": min_required_budget_chars,
            "budget_shortfall_chars": budget_shortfall_chars,
            "max_items": max_items,
            "visual_slot_reserved": want_visual_slot,
            "visual_slot_id": visual_slot_id,
            "prior_status": prior_status,
            "facet_routing": (
                {
                    "scope": facet_route["scope"],
                    "routing_status": facet_route["routing_status"],
                    "recommended_action": facet_route["recommended_action"],
                    "active_facet_ids": facet_route["active_facet_ids"],
                    "missing_facets": facet_route["missing_facets"],
                    "selected_scenario_ids": [s["id"] for s in facet_route["selected_scenarios"]],
                }
                if facet_route is not None
                else None
            ),
            "empirical_advisories": empirical_advisories,
            "mandatory_ids": mand_closed,
            "expanded_ids": exp_closed,
            "selected_optional": optional_selected,
            "loaded_ids": selected,
            "metrics": {
                "loaded_count": len(selected),
                "total_index_count": len(self.items),
                "loaded_chars": used_chars,
                "total_combined_chars": used_chars + user_facts_chars,
                "baseline_full_chars": baseline_full_chars,
                "char_savings_ratio": char_savings_ratio,
                "loaded_est_tokens": pack_tokens,
                "baseline_full_est_tokens": baseline_full_tokens,
                "budget_remaining_chars": max(0, effective_knowledge_budget - used_chars),
                "coverage_score": round(current_score, 4),
                "excluded_cold_theory_count": len(cold_excluded),
            },
            "escape_hatch": {
                "expand_command": "python scripts/knowledge_pack.py pack --query \"...\" --expand <id>",
                "include_theory_flag": "--include-theory",
                "relevant_cold_theory_hints": cold_suggestions,
            },
            "documents": documents,
            "recency_anchor": {
                "source": "references/report-standard.md",
                "language": target_language,
                "deliverable_mode": deliverable_mode,
                "rule_summary": recency_anchor,
            },
        }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=None, help="Optional skill root override (for tests or custom installs)")
    p.add_argument("--scope", choices=("all", "bd", "htr"), default="all")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("audit-bloat", help="Summarize Tier-0/1/2 file counts, chars, and estimated tokens without dumping bodies")

    pk = sub.add_parser("pack", help="Build a budget-constrained, dependency-closed Context Pack for a reporting query")
    pk.add_argument("--query", required=True, help="Reporting goal, topic, or cognitive bottleneck")
    pk.add_argument("--budget-chars", type=int, default=24000)
    pk.add_argument("--max-items", type=int, default=DEFAULT_MAX_ITEMS)
    pk.add_argument("--expand", action="append", default=[], help="Explicitly include a Tier-1 or Tier-2 knowledge id")
    pk.add_argument("--mandatory-id", action="append", default=None, help="Override auto Tier-0 mandatory ids")
    pk.add_argument("--include-theory", action="store_true", help="Allow Tier-2 deep theory into automatic selection")
    pk.add_argument("--metadata-only", action="store_true", help="Return selection metadata without full document text")
    pk.add_argument("--user-facts-chars", type=int, default=0, help="Declare user business-fact chars (tracked, never pruned)")
    pk.add_argument("--priors", type=Path, default=None, help="Optional verified GCP empirical priors JSON path")
    pk.add_argument("--no-priors", action="store_true", help="Disable empirical priors (force pure deterministic BM25 fallback)")
    vis_grp = pk.add_mutually_exclusive_group()
    vis_grp.add_argument("--reserve-visual-slot", dest="reserve_visual_slot", action="store_true", default=None, help="Force reserving 1 compact visual/layout card slot")
    vis_grp.add_argument("--no-visual-slot", dest="reserve_visual_slot", action="store_false", help="Disable automatic visual/layout card slot reservation")
    pk.add_argument("--output-language", choices=("auto", "zh", "en"), default="auto", help="Explicit target output language (overrides query script detection)")
    pk.add_argument("--deliverable", choices=("auto", "ppt", "memo", "brief", "email", "doc", "patch"), default="auto", help="Explicit deliverable modality (plain-text modes disable PPT visual slot)")

    args = p.parse_args(argv)
    try:
        idx = KnowledgeIndex(root=args.root, scope=args.scope)
        if args.cmd == "audit-bloat":
            out = idx.audit_bloat()
        elif args.cmd == "pack":
            out = idx.pack(
                args.query,
                budget_chars=args.budget_chars,
                max_items=args.max_items,
                expand_ids=args.expand,
                mandatory_ids=args.mandatory_id,
                include_theory=args.include_theory,
                include_bodies=not args.metadata_only,
                user_facts_chars=args.user_facts_chars,
                priors_path=args.priors,
                use_priors=not args.no_priors,
                reserve_visual_slot=args.reserve_visual_slot,
                output_language=args.output_language,
                deliverable=args.deliverable,
            )
        else:
            raise ValueError(args.cmd)
        sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return 0
    except (OSError, ValueError, KeyError, UnicodeError) as err:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(err)}, ensure_ascii=False) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
