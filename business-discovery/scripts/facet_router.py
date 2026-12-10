#!/usr/bin/env python3
"""AKR-01 Factorized 5D Scenario Router & 5-State Rejection Engine (`htr.facet-route.v1`, Pure Stdlib).

Implements:
- 5D Orthogonal Facet Space S = (Domain, Object, Lifecycle, Situation, Intent)
  loaded from declarative `references/facet-registry.json` (preserving all 84 SC-01-01..SC-16-04 aliases).
- Multi-view scoring: View A (task query) + View B (Top-K weighted evidence chunks) + View C (context hints).
- SKOS related/empirical Lift reinforcement and incompatible conflict penalty H(s, X).
- Scenario compatibility ranking R(s | X) with mean log-probability compatibility C_k(X, s).
- Bayes cost-sensitive threshold with small-sample shrinkage tau_j.
- Scope(X) gate (IN_SCOPE / OUT_OF_SCOPE / UNDER_SPECIFIED) and 5-state `routing_status`:
    CONFIDENT_SINGLE | MULTI_LABEL_COMPOSITE | AMBIGUOUS_NEED_CLARIFY |
    UNDER_SPECIFIED | OUT_OF_SCOPE_FALLBACK.
- Cryptographically verified (`payload_sha256`) optional GCP offline prior JSON hot-plug
  with 100% deterministic Level-1 Hard Fallback when missing, unreadable, or tampered.

Architecture invariants:
- Pure Python 3.10+ standard library; zero GPU, zero numpy, zero Agent Runtime state.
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

SCHEMA_VERSION = "htr.facet-route.v1"
REGISTRY_SCHEMA = "htr.facet-registry.v1"
PRIORS_SCHEMA = "htr.empirical-priors.v1"

ROUTING_STATES = (
    "CONFIDENT_SINGLE",
    "MULTI_LABEL_COMPOSITE",
    "AMBIGUOUS_NEED_CLARIFY",
    "UNDER_SPECIFIED",
    "OUT_OF_SCOPE_FALLBACK",
)

LATIN_RE = re.compile(r"[a-z0-9][a-z0-9_/-]{1,}", re.IGNORECASE)
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]+")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def tokenize_text(text: str) -> list[str]:
    if not text:
        return []
    lower = text.casefold()
    toks: list[str] = []
    toks.extend(LATIN_RE.findall(lower))
    for run in CJK_RUN_RE.findall(lower):
        if len(run) == 1:
            toks.append(run)
        else:
            for i in range(len(run) - 1):
                toks.append(run[i : i + 2])
            for ch in run:
                toks.append(ch)
    return toks


def _default_reference_file(rel: str, root: Path | None = None) -> Path | None:
    candidates: list[Path] = []
    if root is not None:
        base = root.resolve()
        candidates.extend([
            base / "references" / rel,
            base / "shared" / "references" / rel,
            base / rel,
        ])
    parent = SCRIPT_DIR.parent
    candidates.extend([
        parent / "references" / rel,
        parent.parent / "shared" / "references" / rel,
    ])
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def load_verified_priors(
    priors_path: Path | None = None,
    *,
    root: Path | None = None,
    allow_auto_discover: bool = True,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Load and verify a read-only GCP empirical priors JSON bundle.

    Returns (payload_or_None, status_meta). Never raises on missing/corrupt/tampered files —
    enforces Level-1 Hard Fallback cleanly.
    """
    target = Path(priors_path).resolve() if priors_path is not None else None
    if target is None and allow_auto_discover:
        target = _default_reference_file("priors/stage1_empirical_priors.v1.json", root=root)

    if target is None or not target.is_file():
        return None, {
            "priors_loaded": False,
            "fallback_mode": "deterministic_baseline",
            "reason": "priors_file_not_found" if priors_path is not None else "no_priors_configured",
            "path": str(target) if target is not None else None,
            "payload_sha256": None,
        }

    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("schema_version") != PRIORS_SCHEMA:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_baseline",
                "reason": "invalid_priors_schema",
                "path": str(target),
                "payload_sha256": None,
            }
        payload = data.get("payload")
        declared_sha = str(data.get("payload_sha256") or "")
        if not isinstance(payload, dict) or len(declared_sha) != 64:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_baseline",
                "reason": "missing_payload_or_sha",
                "path": str(target),
                "payload_sha256": None,
            }
        actual_sha = canonical_sha256(payload)
        if actual_sha != declared_sha:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_baseline",
                "reason": "payload_sha256_mismatch_tampered",
                "path": str(target),
                "payload_sha256": None,
            }
        return payload, {
            "priors_loaded": True,
            "fallback_mode": "none",
            "reason": "verified_ok",
            "path": str(target),
            "payload_sha256": actual_sha,
            "generated_at_utc": data.get("generated_at_utc"),
        }
    except (OSError, ValueError, TypeError, UnicodeError) as err:
        return None, {
            "priors_loaded": False,
            "fallback_mode": "deterministic_baseline",
            "reason": f"priors_load_error:{type(err).__name__}",
            "path": str(target),
            "payload_sha256": None,
        }


def validate_registry(registry: dict[str, Any]) -> dict[str, Any]:
    """Validate structural integrity of facet-registry.json (5D facets, SKOS, and 84 scenarios)."""
    if not isinstance(registry, dict) or registry.get("schema_version") != REGISTRY_SCHEMA:
        raise ValueError(f"facet-registry requires schema_version={REGISTRY_SCHEMA!r}")
    dims = registry.get("dimensions_order")
    if dims != ["domain", "object", "lifecycle", "situation", "intent"]:
        raise ValueError("dimensions_order must be ['domain', 'object', 'lifecycle', 'situation', 'intent']")
    facets_by_dim = registry.get("facets") or {}
    all_facet_ids: set[str] = set()
    dim_of: dict[str, str] = {}
    dim_counts: dict[str, int] = {}
    for dim in dims:
        entries = facets_by_dim.get(dim)
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"dimension {dim!r} must have at least one facet")
        dim_counts[dim] = len(entries)
        for item in entries:
            fid = item.get("id")
            if not isinstance(fid, str) or not fid.strip():
                raise ValueError(f"facet in {dim!r} missing id")
            if fid in all_facet_ids:
                raise ValueError(f"duplicate facet id: {fid!r}")
            all_facet_ids.add(fid)
            dim_of[fid] = dim

    skos = registry.get("skos_relations") or {}
    for rel_kind in ("related", "incompatible"):
        for pair in skos.get(rel_kind, []):
            a, b = pair.get("a"), pair.get("b")
            if a not in all_facet_ids or b not in all_facet_ids:
                raise ValueError(f"SKOS {rel_kind} references unknown facet: ({a!r}, {b!r})")

    scenarios = registry.get("scenarios") or []
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("scenarios must be a nonempty list")
    seen_sc: set[str] = set()
    for sc in scenarios:
        sid = sc.get("id")
        if not isinstance(sid, str) or not sid.strip() or sid in seen_sc:
            raise ValueError(f"invalid or duplicate scenario id: {sid!r}")
        seen_sc.add(sid)
        sc_facets = sc.get("facets") or {}
        for dim in dims:
            vals = sc_facets.get(dim) or []
            if not isinstance(vals, list) or not vals:
                raise ValueError(f"scenario {sid} missing required dimension {dim!r}")
            for fid in vals:
                if fid not in all_facet_ids or dim_of[fid] != dim:
                    raise ValueError(f"scenario {sid} references invalid {dim} facet {fid!r}")

    return {
        "valid": True,
        "schema_version": REGISTRY_SCHEMA,
        "version": registry.get("version"),
        "facet_counts_by_dim": dim_counts,
        "total_facets": len(all_facet_ids),
        "scenario_count": len(seen_sc),
        "skos_related_count": len(skos.get("related", [])),
        "skos_incompatible_count": len(skos.get("incompatible", [])),
    }


def _jaccard_like_sim(toks_a: set[str], toks_b: set[str]) -> float:
    if not toks_a or not toks_b:
        return 0.0
    inter = len(toks_a & toks_b)
    if inter == 0:
        return 0.0
    return inter / math.sqrt(len(toks_a) * len(toks_b))


class FacetRouter:
    """AKR-01 deterministic 5D facet router with optional verified GCP prior hot-plug."""

    def __init__(
        self,
        *,
        registry_path: Path | None = None,
        priors_path: Path | None = None,
        root: Path | None = None,
        use_priors: bool = True,
    ):
        reg_file = Path(registry_path).resolve() if registry_path else _default_reference_file("facet-registry.json", root=root)
        if reg_file is None or not reg_file.is_file():
            raise FileNotFoundError("facet-registry.json not found")
        self.registry_path = reg_file
        self.registry = json.loads(reg_file.read_text(encoding="utf-8"))
        validate_registry(self.registry)

        self.dims: list[str] = list(self.registry["dimensions_order"])
        self.facets: dict[str, dict[str, Any]] = {}
        self.dim_facets: dict[str, list[str]] = {d: [] for d in self.dims}
        self._facet_proto_tokens: dict[str, set[str]] = {}
        self._facet_kw_lower: dict[str, list[str]] = {}

        for dim in self.dims:
            for item in self.registry["facets"][dim]:
                fid = item["id"]
                self.facets[fid] = {**item, "dim": dim}
                self.dim_facets[dim].append(fid)
                proto = f"{item['zh']} {item['en']} {item['prototype']} " + " ".join(item.get("keywords", []))
                self._facet_proto_tokens[fid] = set(tokenize_text(proto))
                self._facet_kw_lower[fid] = [str(k).casefold() for k in item.get("keywords", []) if str(k).strip()]

        self.scenarios: list[dict[str, Any]] = list(self.registry["scenarios"])
        self._scenario_tokens: dict[str, set[str]] = {
            sc["id"]: set(tokenize_text(sc["title"])) for sc in self.scenarios
        }

        if use_priors:
            self.priors, self.prior_status = load_verified_priors(priors_path, root=root, allow_auto_discover=True)
        else:
            self.priors, self.prior_status = None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_baseline",
                "reason": "disabled_by_caller",
                "path": None,
                "payload_sha256": None,
            }

        # Build merged SKOS related & incompatible maps (registry defaults + empirical GCP Lift when loaded)
        self.related_pairs: dict[tuple[str, str], float] = {}
        for pair in self.registry.get("skos_relations", {}).get("related", []):
            a, b = pair["a"], pair["b"]
            lift = float(pair.get("prior_lift", 1.5))
            self.related_pairs[(a, b)] = lift
            self.related_pairs[(b, a)] = lift
        if self.priors:
            for pair in self.priors.get("empirical_skos_lift", []):
                a, b = pair.get("a"), pair.get("b")
                if a in self.facets and b in self.facets:
                    lift = float(pair.get("lift", 1.5))
                    prev = self.related_pairs.get((a, b), 0.0)
                    merged = max(prev, min(3.0, lift))
                    self.related_pairs[(a, b)] = merged
                    self.related_pairs[(b, a)] = merged

        self.incompatible_pairs: dict[tuple[str, str], dict[str, Any]] = {}
        for pair in self.registry.get("skos_relations", {}).get("incompatible", []):
            a, b = pair["a"], pair["b"]
            info = {"penalty": float(pair.get("penalty", 0.4)), "reason": str(pair.get("reason") or "")}
            self.incompatible_pairs[(a, b)] = info
            self.incompatible_pairs[(b, a)] = info

    def _facet_threshold(self, fid: str) -> float:
        defaults = self.registry["default_thresholds"]
        base_tau = float(defaults["facet_activation"])
        if self.priors and isinstance(self.priors.get("facet_thresholds"), dict):
            if fid in self.priors["facet_thresholds"]:
                return float(self.priors["facet_thresholds"][fid])
        f = self.facets[fid]
        fp = float(f.get("fp_cost", 1.0))
        fn = float(f.get("fn_cost", 1.5))
        bayes_tau = fp / max(1e-6, fp + fn)
        return round(0.45 * bayes_tau + 0.55 * base_tau, 4)

    def _score_view_text(self, text: str) -> dict[str, float]:
        """Compute raw facet affinity scores in [0, 1] for a text view (query or chunk)."""
        lower = (text or "").casefold()
        toks = set(tokenize_text(lower))
        if not toks:
            return {}
        scores: dict[str, float] = {}
        for fid in self.facets:
            kw_hits = 0.0
            for kw in self._facet_kw_lower[fid]:
                if len(kw) <= 1:
                    continue
                # ASCII short words require word boundary to avoid false substring hits (e.g. 'ai' in 'detail')
                if kw.isascii() and len(kw) <= 3:
                    if re.search(rf"\b{re.escape(kw)}\b", lower):
                        kw_hits += 1.0
                elif kw in lower:
                    kw_hits += 1.0 if len(kw) >= 2 else 0.5
            proto_sim = _jaccard_like_sim(toks, self._facet_proto_tokens[fid])
            raw = min(1.0, 0.55 * (1.0 - math.exp(-0.85 * kw_hits)) + 0.65 * proto_sim)
            if raw > 0.02:
                scores[fid] = raw
        return scores

    def _score_view_b_chunks(self, query: str, chunks: list[str]) -> tuple[dict[str, float], int]:
        """AKR-01 View B: Top-K query-similarity weighted evidence chunk pooling (L6497-6507)."""
        clean = [c.strip() for c in (chunks or []) if c and c.strip()]
        if not clean:
            return {}, 0
        top_k = 5
        if self.priors:
            top_k = int(
                (self.priors.get("empirical_corpus_priors") or {})
                .get("akr02_audience_and_span_priors", {})
                .get("recommended_view_b_top_k_chunks", 5)
            )
        q_toks = set(tokenize_text(query))
        scored_chunks: list[tuple[float, str]] = []
        for ch in clean:
            r_i = _jaccard_like_sim(q_toks, set(tokenize_text(ch)))
            # Keep non-zero weight floor so standalone evidence still contributes when query is brief
            scored_chunks.append((max(0.05, r_i), ch))
        scored_chunks.sort(key=lambda x: -x[0])
        kept = scored_chunks[: max(1, top_k)]
        weight_sum = sum(w for w, _ in kept)
        pooled: dict[str, float] = {}
        for w, ch in kept:
            ch_scores = self._score_view_text(ch)
            norm_w = w / max(1e-6, weight_sum)
            for fid, sc in ch_scores.items():
                pooled[fid] = pooled.get(fid, 0.0) + norm_w * sc
        return pooled, len(kept)

    def _score_view_c_context(self, context: dict[str, Any] | None) -> dict[str, float]:
        """AKR-01 View C: Structured context hints (explicit facet IDs, audience, goal, domain)."""
        if not isinstance(context, dict) or not context:
            return {}
        hint_parts: list[str] = []
        direct: dict[str, float] = {}
        for key in ("domain_hint", "object_hint", "lifecycle_hint", "situation_hint", "intent_hint"):
            val = context.get(key)
            if isinstance(val, str) and val in self.facets:
                direct[val] = 0.85
            elif isinstance(val, str) and val.strip():
                hint_parts.append(val)
        for key in ("goal", "audience", "audience_role", "objective", "scenario_hint"):
            val = context.get(key)
            if isinstance(val, str) and val.strip():
                hint_parts.append(val)
        scores = self._score_view_text(" ".join(hint_parts)) if hint_parts else {}
        for fid, val in direct.items():
            scores[fid] = max(scores.get(fid, 0.0), val)
        return scores

    def classify(
        self,
        query: str,
        *,
        evidence_snippets: list[str] | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Classify a reporting task into 5D orthogonal facets, Scope(X), and 5-state routing_status."""
        q_clean = (query or "").strip()
        q_lower = q_clean.casefold()
        defaults = self.registry["default_thresholds"]

        # 1. Multi-view fusion (View A: query, View B: Top-K evidence, View C: structured context)
        view_a = self._score_view_text(q_clean)
        view_b, used_chunks = self._score_view_b_chunks(q_clean, evidence_snippets or [])
        view_c = self._score_view_c_context(context)

        has_a = bool(view_a)
        has_b = bool(view_b)
        has_c = bool(view_c)
        # Dynamic view weights normalize over ACTIVE (non-empty) views so explicit structured context
        # facet hints are never diluted to UNDER_SPECIFIED when query is empty or generic (e.g. 'draft').
        w_a = 1.0 if (has_a or (not has_b and not has_c)) else 0.0
        w_b = 0.45 if has_b else 0.0
        w_c = 0.40 if has_c else 0.0
        w_total = max(1e-9, w_a + w_b + w_c)

        raw_fused: dict[str, float] = {}
        for fid in self.facets:
            val = (w_a * view_a.get(fid, 0.0) + w_b * view_b.get(fid, 0.0) + w_c * view_c.get(fid, 0.0)) / w_total
            raw_fused[fid] = val

        # Apply mild SKOS related co-occurrence reinforcement (bounded, never manufactures signals from 0)
        facet_probs: dict[str, float] = {}
        for fid, base in raw_fused.items():
            boost = 0.0
            if base >= 0.14:
                for other, ob in raw_fused.items():
                    if other == fid or ob < 0.30:
                        continue
                    lift = self.related_pairs.get((fid, other))
                    if lift and lift > 1.0:
                        boost += min(0.08, 0.03 * math.log(lift) * ob)
            # Map fused affinity into calibrated probability-like [0, 0.98]
            p = min(0.98, base + min(0.12, boost))
            facet_probs[fid] = round(p, 4)

        # 2. Check explicit OUT_OF_SCOPE signals before activating facets
        oos_hits = [
            kw for kw in self.registry.get("out_of_scope_signals", {}).get("keywords", [])
            if kw.casefold() in q_lower
        ]
        max_facet_prob = max(facet_probs.values()) if facet_probs else 0.0
        in_scope_min = float(defaults["in_scope_min_score"])

        # Activate facets per dimension using Bayes cost-sensitive shrunk thresholds tau_j
        active_by_dim: dict[str, list[dict[str, Any]]] = {}
        active_set: set[str] = set()
        for dim in self.dims:
            dim_ranked = sorted(
                (
                    {
                        "id": fid,
                        "zh": self.facets[fid]["zh"],
                        "en": self.facets[fid]["en"],
                        "prob": facet_probs[fid],
                        "threshold": self._facet_threshold(fid),
                    }
                    for fid in self.dim_facets[dim]
                ),
                key=lambda x: (-x["prob"], x["id"]),
            )
            chosen = [x for x in dim_ranked if x["prob"] >= x["threshold"]][:3]
            active_by_dim[dim] = chosen
            for x in chosen:
                active_set.add(x["id"])

        # Detect active SKOS incompatible conflicts
        conflict_pairs: list[dict[str, Any]] = []
        seen_conf: set[tuple[str, str]] = set()
        for a in sorted(active_set):
            for b in sorted(active_set):
                if a >= b:
                    continue
                info = self.incompatible_pairs.get((a, b))
                if info and (a, b) not in seen_conf:
                    seen_conf.add((a, b))
                    conflict_pairs.append({"a": a, "b": b, **info})

        # Determine Scope(X)
        missing_facets = [d for d in self.dims if not active_by_dim[d]]
        if (oos_hits and max_facet_prob < 0.50) or max_facet_prob < in_scope_min:
            scope_state = "OUT_OF_SCOPE"
        elif len(missing_facets) >= 4 or (not active_by_dim["domain"] and not active_by_dim["object"] and not active_by_dim["intent"]):
            scope_state = "UNDER_SPECIFIED"
        else:
            scope_state = "IN_SCOPE"

        # 3. Scenario Compatibility Ranking R(s | X) over all 84 SC-01-01..SC-16-04 aliases (L6535-6548)
        q_toks = set(tokenize_text(q_clean))
        eps = 0.08
        dim_weights = {"domain": 0.28, "object": 0.24, "lifecycle": 0.14, "situation": 0.16, "intent": 0.18}
        scenario_scores: list[dict[str, Any]] = []
        for sc in self.scenarios:
            s_sem = _jaccard_like_sim(q_toks, self._scenario_tokens[sc["id"]])
            c_total = 0.0
            sc_all_facets: set[str] = set()
            for dim in self.dims:
                req_vals = sc["facets"][dim]
                sc_all_facets.update(req_vals)
                # Normalized log-compatibility shifted to [0, 1] for interpretable ranking
                mean_log = sum(math.log(facet_probs[v] + eps) for v in req_vals) / len(req_vals)
                norm_c = max(0.0, (mean_log - math.log(eps)) / (math.log(1.0 + eps) - math.log(eps)))
                c_total += dim_weights[dim] * norm_c
            # Evidence alignment bonus E(s, X)
            ev_bonus = 0.0
            if has_b:
                ev_hits = [view_b.get(fid, 0.0) for fid in sc_all_facets]
                ev_bonus = 0.12 * (sum(ev_hits) / max(1, len(ev_hits)))
            # Hard conflict penalty H(s, X)
            h_pen = 0.0
            for af in active_set:
                for sf in sc_all_facets:
                    info = self.incompatible_pairs.get((af, sf))
                    if info and sf not in active_set:
                        h_pen += info["penalty"] * facet_probs[af]
            r_score = 0.28 * s_sem + 0.85 * c_total + ev_bonus - 0.50 * h_pen
            scenario_scores.append({
                "id": sc["id"],
                "group": sc["group"],
                "title": sc["title"],
                "score": round(r_score, 4),
                "semantic_sim": round(s_sem, 4),
                "facet_compat": round(c_total, 4),
                "conflict_penalty": round(h_pen, 4),
                "facets": sc["facets"],
            })

        scenario_scores.sort(key=lambda x: (-x["score"], x["id"]))
        top_scenarios = scenario_scores[:5]

        # 4. Determine 5-state `routing_status`
        top1 = top_scenarios[0]
        top2 = top_scenarios[1] if len(top_scenarios) > 1 else None
        margin = round(top1["score"] - (top2["score"] if top2 else 0.0), 4)

        # Check if top-2 scenarios conflict via SKOS incompatible pairs
        top2_incompatible = False
        if top2 and top2["score"] >= top1["score"] * 0.82:
            f1 = {v for vals in top1["facets"].values() for v in vals}
            f2 = {v for vals in top2["facets"].values() for v in vals}
            for a in f1:
                for b in f2:
                    if (a, b) in self.incompatible_pairs:
                        top2_incompatible = True
                        break

        if scope_state == "OUT_OF_SCOPE":
            routing_status = "OUT_OF_SCOPE_FALLBACK"
            selected_scenarios = []
            recommended_action = "fallback_tier0_generic_reporting_frame"
        elif scope_state == "UNDER_SPECIFIED":
            routing_status = "UNDER_SPECIFIED"
            selected_scenarios = top_scenarios[:1] if top1["score"] >= 0.22 else []
            recommended_action = "emit_minimal_missing_input_brief_for_missing_facets"
        elif conflict_pairs or top2_incompatible:
            routing_status = "AMBIGUOUS_NEED_CLARIFY"
            selected_scenarios = top_scenarios[:2]
            recommended_action = "handoff_conflicting_facets_to_bd_clarification"
        elif (
            top2 is not None
            and margin < float(defaults["confident_single_margin"])
            and top2["score"] >= top1["score"] * float(defaults["composite_min_ratio"])
        ):
            # Multiple compatible facets/scenarios co-occur -> composite pack
            max_comp = int(defaults["max_composite_scenarios"])
            selected_scenarios = [
                sc for sc in top_scenarios[:max_comp]
                if sc["score"] >= top1["score"] * float(defaults["composite_min_ratio"])
            ]
            # If user supplied very few active facets (<=1) and top scenarios span distinct domains -> ambiguous
            distinct_domains = {sc["facets"]["domain"][0] for sc in selected_scenarios}
            if len(active_set) <= 1 and len(distinct_domains) >= 2:
                routing_status = "AMBIGUOUS_NEED_CLARIFY"
                recommended_action = "handoff_ambiguous_domains_to_bd_clarification"
            else:
                routing_status = "MULTI_LABEL_COMPOSITE"
                recommended_action = "compose_multi_scenario_knowledge_pack_via_submodular_dedup"
        else:
            routing_status = "CONFIDENT_SINGLE"
            selected_scenarios = [top1]
            recommended_action = "load_primary_scenario_knowledge_pack"

        return {
            "schema_version": SCHEMA_VERSION,
            "registry_version": self.registry["version"],
            "query": q_clean,
            "scope": scope_state,
            "routing_status": routing_status,
            "recommended_action": recommended_action,
            "out_of_scope_signals_matched": oos_hits,
            "active_facets": active_by_dim,
            "active_facet_ids": sorted(active_set),
            "missing_facets": missing_facets,
            "conflict_pairs": conflict_pairs,
            "selected_scenarios": selected_scenarios,
            "top_scenarios": top_scenarios,
            "confidence_margin": margin,
            "views_used": {
                "view_a_query": bool(q_clean),
                "view_b_evidence_chunks": used_chunks,
                "view_c_context": has_c,
            },
            "prior_status": self.prior_status,
        }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=None, help="Optional skill root override")
    p.add_argument("--registry", type=Path, default=None, help="Optional facet-registry.json override")
    p.add_argument("--priors", type=Path, default=None, help="Optional verified empirical priors JSON override")
    p.add_argument("--no-priors", action="store_true", help="Force deterministic baseline without external priors")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("validate-registry", help="Validate 5D facet registry, SKOS relations, and 84 scenarios")
    sub.add_parser("list-facets", help="List all 5D orthogonal facets and active thresholds")

    rt = sub.add_parser("route", help="Classify reporting task into 5D facets, Scope(X), and 5-state routing_status")
    rt.add_argument("--query", required=True, help="Reporting task description or goal")
    rt.add_argument("--evidence", action="append", default=[], help="Optional evidence snippet (repeatable)")
    rt.add_argument("--evidence-file", type=Path, default=None, help="Optional text file split into evidence paragraphs")
    rt.add_argument("--context-json", default=None, help="Optional JSON string with structured context hints")

    args = p.parse_args(argv)
    try:
        router = FacetRouter(
            registry_path=args.registry,
            priors_path=args.priors,
            root=args.root,
            use_priors=not args.no_priors,
        )
        if args.cmd == "validate-registry":
            out = validate_registry(router.registry)
        elif args.cmd == "list-facets":
            out = {
                "schema_version": REGISTRY_SCHEMA,
                "version": router.registry["version"],
                "prior_status": router.prior_status,
                "facets": {
                    dim: [
                        {
                            "id": fid,
                            "zh": router.facets[fid]["zh"],
                            "en": router.facets[fid]["en"],
                            "threshold": router._facet_threshold(fid),
                        }
                        for fid in router.dim_facets[dim]
                    ]
                    for dim in router.dims
                },
            }
        elif args.cmd == "route":
            ev = list(args.evidence or [])
            if args.evidence_file is not None:
                raw_ev = args.evidence_file.read_text(encoding="utf-8-sig")
                ev.extend(seg.strip() for seg in re.split(r"\n\s*\n", raw_ev) if seg.strip())
            ctx = json.loads(args.context_json) if args.context_json else None
            out = router.classify(args.query, evidence_snippets=ev, context=ctx)
        else:
            raise ValueError(args.cmd)
        sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return 0
    except (OSError, ValueError, KeyError, UnicodeError, json.JSONDecodeError) as err:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(err)}, ensure_ascii=False) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
