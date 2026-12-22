"""Lazy-loaded Experience Case & Asset Rationale retrieval and validation layer.

Design boundaries (non-negotiable):
- Hard Contract (Registry, Chart Catalog, Schema, Engine) always wins over Rationale or Cases.
- Experience Cases are analogies / precedents ONLY (`case_facts_transferable: false`,
  `must_rederive_asset_choice: true`): case data, dates, and conclusions never enter facts.
- Lazy on-demand retrieval: never dump all 169+ rationale cards into SKILL.md or LLM context;
  query top 2-5 rationale cards or 1-3 illustrative/reviewed cases by relation/task/keyword.
- Provenance discipline: undocumented historical origins remain `not_documented`.
"""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re

ASSET_ROOT = Path(__file__).resolve().parent.parent / "assets" / "design-system"
EXPERIENCE_ROOT = ASSET_ROOT / "experience"
RATIONALE_DIR = EXPERIENCE_ROOT / "asset-rationales"
CASES_DIR = EXPERIENCE_ROOT / "cases"
SCHEMAS_DIR = EXPERIENCE_ROOT / "schemas"
REGISTRY_PATH = ASSET_ROOT / "visual-asset-registry.json"

_REQUIRED_REVIEWED_FIELDS = (
    "schema_version", "asset_id", "asset_type", "registry_version", "historical_origin",
    "conceptual_derivation", "problem_to_solve", "information_relations", "encoding_mechanism",
    "reader_effect", "required_inputs", "use_when", "avoid_when", "misleading_inference",
    "alternatives", "runtime_contract_ref", "rationale_maturity",
)
_VALID_TYPES = frozenset({"ui_block", "ft_chart", "page_template"})
_VALID_MATURITY = frozenset({"seed_only", "source_reviewed", "human_reviewed"})
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]{1,2}", re.IGNORECASE)


def _normalize_asset_id(identifier: str) -> str:
    s = str(identifier or "").strip()
    if not s:
        return ""
    if s.startswith(("ui.", "chart.", "design.", "exec.")):
        return s
    return s


@lru_cache(maxsize=1)
def _load_rationale_maps() -> tuple[dict[str, dict], dict[str, dict]]:
    seeds: dict[str, dict] = {}
    reviewed: dict[str, dict] = {}
    seed_path = RATIONALE_DIR / "asset-rationale-seeds.json"
    if seed_path.is_file():
        raw = json.loads(seed_path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("cards", [])
        for card in items:
            if isinstance(card, dict) and card.get("asset_id"):
                seeds[str(card["asset_id"])] = card
    rev_path = RATIONALE_DIR / "asset-rationale-reviewed.json"
    if rev_path.is_file():
        raw = json.loads(rev_path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("cards", [])
        for card in items:
            if isinstance(card, dict) and card.get("asset_id"):
                reviewed[str(card["asset_id"])] = card
    return seeds, reviewed


@lru_cache(maxsize=1)
def _load_experience_cases() -> list[dict]:
    cases: list[dict] = []
    if not CASES_DIR.is_dir():
        return cases
    for path in sorted(CASES_DIR.glob("*.json")):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(obj, dict) and obj.get("case_id"):
            cases.append(obj)
    return cases


def get_asset_rationale(asset_id: str) -> dict | None:
    """Return the reviewed rationale card for asset_id if present, else the registry seed card."""
    seeds, reviewed = _load_rationale_maps()
    key = _normalize_asset_id(asset_id)
    if not key:
        return None
    for cand in (key, f"ui.{key}", f"chart.{key}"):
        if cand in reviewed:
            return dict(reviewed[cand])
    for cand in (key, f"ui.{key}", f"chart.{key}"):
        if cand in seeds:
            return dict(seeds[cand])
    return None


def compact_rationale_summary(asset_id: str) -> dict | None:
    """Return a concise, token-efficient design-rationale summary for route / discover output."""
    card = get_asset_rationale(asset_id)
    if not card:
        return None
    if card.get("rationale_maturity") in {"source_reviewed", "human_reviewed"}:
        return {
            "rationale_maturity": card["rationale_maturity"],
            "problem_to_solve": card.get("problem_to_solve"),
            "encoding_mechanism": card.get("encoding_mechanism"),
            "reader_effect": card.get("reader_effect"),
            "misleading_inference": list(card.get("misleading_inference") or [])[:3],
            "avoid_when": list(card.get("avoid_when") or [])[:3],
        }
    return {
        "rationale_maturity": card.get("rationale_maturity", "seed_only"),
        "problem_to_solve": card.get("task"),
        "use_when": card.get("registry_when"),
        "avoid_when": card.get("registry_avoid"),
    }


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(str(text or ""))}


def search_asset_rationales(
    query: str = "",
    *,
    relations: list[str] | None = None,
    asset_type: str | None = None,
    limit: int = 5,
    reviewed_only: bool = False,
) -> dict:
    """Lazily retrieve top 2-5 Asset Rationale cards by relation, task, or keyword."""
    seeds, reviewed = _load_rationale_maps()
    merged: dict[str, dict] = {}
    if reviewed_only:
        merged.update(reviewed)
    else:
        merged.update(seeds)
        merged.update(reviewed)

    q_str = str(query or "").strip()
    q_low = q_str.lower()
    q_toks = _tokens(q_str)
    rel_set = {str(r).strip().lower() for r in (relations or []) if str(r).strip()}
    lim = max(1, min(int(limit or 5), 10))

    scored: list[tuple[float, str, dict]] = []
    for aid, card in merged.items():
        if asset_type and card.get("asset_type") != asset_type:
            continue
        blob_parts = [
            aid,
            str(card.get("label") or ""),
            str(card.get("family") or ""),
            str(card.get("task") or ""),
            str(card.get("problem_to_solve") or ""),
            str(card.get("conceptual_derivation") or ""),
            str(card.get("encoding_mechanism") or ""),
            str(card.get("registry_when") or ""),
            " ".join(str(x) for x in (card.get("information_relations") or card.get("relations") or [])),
            " ".join(str(x) for x in (card.get("use_when") or [])),
        ]
        blob = " ".join(blob_parts)
        blob_low = blob.lower()
        card_rels = {str(r).strip().lower() for r in (card.get("information_relations") or card.get("relations") or [])}

        score = 0.0
        if q_low:
            if q_low == aid.lower() or q_low == aid.lower().removeprefix("ui.").removeprefix("chart."):
                score += 100.0
            elif q_low in blob_low:
                score += 24.0
            overlap = q_toks & _tokens(blob)
            score += 4.0 * len(overlap)
        if rel_set:
            rel_hits = len(rel_set & card_rels)
            if rel_hits:
                score += 18.0 * rel_hits
        if not q_low and not rel_set:
            score = 10.0 if card.get("rationale_maturity") != "seed_only" else 1.0
        if score <= 0.0:
            continue
        # Prefer source_reviewed / human_reviewed cards over seed_only ties
        if card.get("rationale_maturity") == "human_reviewed":
            score += 3.0
        elif card.get("rationale_maturity") == "source_reviewed":
            score += 2.0
        scored.append((score, aid, card))

    scored.sort(key=lambda item: (-item[0], item[1]))
    results = []
    for sc, aid, card in scored[:lim]:
        entry = {
            "asset_id": aid,
            "asset_type": card.get("asset_type"),
            "label": card.get("label"),
            "rationale_maturity": card.get("rationale_maturity", "seed_only"),
            "score": round(sc, 2),
            "relations": list(card.get("information_relations") or card.get("relations") or []),
            "problem_to_solve": card.get("problem_to_solve") or card.get("task"),
            "conceptual_derivation": card.get("conceptual_derivation"),
            "encoding_mechanism": card.get("encoding_mechanism"),
            "reader_effect": card.get("reader_effect"),
            "required_inputs": card.get("required_inputs") or [],
            "use_when": card.get("use_when") or ([card["registry_when"]] if card.get("registry_when") else []),
            "avoid_when": card.get("avoid_when") or ([card["registry_avoid"]] if card.get("registry_avoid") else []),
            "misleading_inference": card.get("misleading_inference") or [],
            "alternatives": card.get("alternatives") or [],
            "runtime_contract_ref": card.get("runtime_contract_ref"),
        }
        results.append(entry)

    return {
        "schema": "htr.asset-rationale-query.v0.1",
        "query": q_str,
        "relations": sorted(rel_set),
        "total_assets_indexed": len(seeds),
        "source_reviewed_count": len(reviewed),
        "returned_count": len(results),
        "note": "Asset Rationale explains visual mechanisms; verify live fields/capacity via `discover <asset_id>` before authoring.",
        "cards": results,
    }


def search_experience_cases(
    query: str = "",
    *,
    relations: list[str] | None = None,
    limit: int = 3,
) -> dict:
    """Lazily retrieve 1-3 Experience Cases as non-authoritative analogies (never business evidence)."""
    cases = _load_experience_cases()
    q_str = str(query or "").strip()
    q_low = q_str.lower()
    q_toks = _tokens(q_str)
    rel_set = {str(r).strip().lower() for r in (relations or []) if str(r).strip()}
    lim = max(1, min(int(limit or 3), 5))

    scored: list[tuple[float, str, dict]] = []
    for case in cases:
        sig = case.get("scenario_signature") or {}
        aud = case.get("audience_task") or {}
        case_rels = {str(r).strip().lower() for r in (sig.get("relation_signature") or [])}
        for pg in case.get("pages") or []:
            if isinstance(pg, dict):
                case_rels.update(str(r).strip().lower() for r in (pg.get("relation_signature") or []))
        blob = " ".join([
            str(case.get("case_id") or ""),
            str(sig.get("scenario_type") or ""),
            " ".join(str(x) for x in (sig.get("relation_signature") or [])),
            " ".join(str(x) for x in (sig.get("evidence_shape") or [])),
            str(aud.get("task") or ""),
            str(aud.get("reader_outcome") or ""),
            " ".join(
                f"{p.get('reader_question', '')} {p.get('claim', '')} "
                f"{(p.get('asset_decision') or {}).get('selected_asset', '')} "
                f"{(p.get('asset_decision') or {}).get('why_fit', '')} "
                f"{' '.join(str(x) for x in ((p.get('asset_decision') or {}).get('rationale_refs') or []))} "
                f"{' '.join(str(a.get('asset_id', '')) for a in ((p.get('asset_decision') or {}).get('rejected_alternatives') or []) if isinstance(a, dict))}"
                for p in (case.get("pages") or []) if isinstance(p, dict)
            ),
        ])
        score = 0.0
        if q_low:
            if q_low in blob.lower():
                score += 20.0
            score += 3.5 * len(q_toks & _tokens(blob))
        if rel_set:
            score += 15.0 * len(rel_set & case_rels)
        if not q_low and not rel_set:
            score = 5.0
        if score > 0:
            scored.append((score, str(case["case_id"]), case))

    scored.sort(key=lambda item: (-item[0], item[1]))
    out_cases = []
    for sc, cid, case in scored[:lim]:
        out_cases.append({
            "case_id": cid,
            "case_status": case.get("case_status"),
            "score": round(sc, 2),
            "scenario_signature": case.get("scenario_signature"),
            "audience_task": case.get("audience_task"),
            "transfer_policy": case.get("transfer_policy"),
            "validation": case.get("validation"),
            "page_decisions": [
                {
                    "page_id": p.get("page_id"),
                    "reader_question": p.get("reader_question"),
                    "relation_signature": p.get("relation_signature"),
                    "cognitive_task": p.get("cognitive_task"),
                    "selected_asset": (p.get("asset_decision") or {}).get("selected_asset"),
                    "why_fit": (p.get("asset_decision") or {}).get("why_fit"),
                    "rejected_alternatives": (p.get("asset_decision") or {}).get("rejected_alternatives") or [],
                }
                for p in (case.get("pages") or []) if isinstance(p, dict)
            ],
        })

    return {
        "schema": "htr.experience-case-query.v0.1",
        "query": q_str,
        "relations": sorted(rel_set),
        "total_cases_indexed": len(cases),
        "returned_count": len(out_cases),
        "anti_blind_copy_rule": "Experience Cases are analogies only (case_facts_transferable=false). Always record same_as_case, different_from_case, and re-derive asset choices from current material & live Registry.",
        "cases": out_cases,
    }


def validate_experience_store() -> dict:
    """Validate seeds, reviewed rationale cards, and experience cases against schema & provenance rules."""
    errors: list[str] = []
    seeds, reviewed = _load_rationale_maps()
    cases = _load_experience_cases()

    if REGISTRY_PATH.is_file():
        reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        live_ids = {str(a["id"]) for a in reg.get("assets", []) if isinstance(a, dict) and a.get("id")}
        missing_seeds = sorted(live_ids - set(seeds))
        extra_seeds = sorted(set(seeds) - live_ids)
        if missing_seeds:
            errors.append(f"asset-rationale-seeds missing live registry IDs: {missing_seeds[:10]}")
        if extra_seeds:
            errors.append(f"asset-rationale-seeds has stale IDs not in registry: {extra_seeds[:10]}")
        stale_reviewed = sorted(set(reviewed) - live_ids)
        if stale_reviewed:
            errors.append(f"asset-rationale-reviewed has stale IDs not in registry: {stale_reviewed[:10]}")

    for aid, card in reviewed.items():
        for k in _REQUIRED_REVIEWED_FIELDS:
            if k not in card:
                errors.append(f"reviewed[{aid}]: missing {k}")
        if card.get("asset_type") not in _VALID_TYPES:
            errors.append(f"reviewed[{aid}]: invalid asset_type {card.get('asset_type')!r}")
        if card.get("rationale_maturity") not in _VALID_MATURITY:
            errors.append(f"reviewed[{aid}]: invalid rationale_maturity")
        origin = card.get("historical_origin") or {}
        if origin.get("status") == "documented" and not origin.get("source_refs"):
            errors.append(f"reviewed[{aid}]: documented historical_origin requires source_refs")
        if origin.get("status") == "not_documented" and origin.get("claim") not in (None, ""):
            errors.append(f"reviewed[{aid}]: not_documented historical_origin must not carry a claim")
        if card.get("rationale_maturity") in {"source_reviewed", "human_reviewed"} and not card.get("provenance_refs"):
            errors.append(f"reviewed[{aid}]: reviewed rationale requires provenance_refs")
        for f in ("conceptual_derivation", "problem_to_solve", "encoding_mechanism", "reader_effect"):
            if not isinstance(card.get(f), str) or not card[f].strip():
                errors.append(f"reviewed[{aid}]: {f} must be non-empty string")

    for case in cases:
        cid = case.get("case_id", "?")
        tp = case.get("transfer_policy") or {}
        if tp.get("case_facts_transferable") is not False:
            errors.append(f"case[{cid}]: transfer_policy.case_facts_transferable must be false")
        if tp.get("must_rederive_asset_choice") is not True:
            errors.append(f"case[{cid}]: transfer_policy.must_rederive_asset_choice must be true")
        if case.get("case_status") == "illustrative" and (case.get("validation") or {}).get("independent_human_review") is True:
            errors.append(f"case[{cid}]: illustrative case cannot claim independent_human_review=true")

    return {
        "valid": not errors,
        "seed_count": len(seeds),
        "reviewed_count": len(reviewed),
        "case_count": len(cases),
        "error_count": len(errors),
        "errors": errors,
    }
