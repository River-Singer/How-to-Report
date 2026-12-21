#!/usr/bin/env python3
"""Pure-Stdlib Product Manager Cognitive Core & Lightweight CDE Engine (PD-01/02 + CDE-01..06).

Packaged cleanly into `business-discovery` and `how-to-report` with zero external dependencies
(zero numpy/scipy/GPU) and automatic Level-2 deterministic hard fallback when optional signed
GCP priors (`references/priors/bd_cde_priors.v1.json`) are absent or fail SHA-256 verification.

Implements the pruned, falsifiable mathematical core from `docs/research/20261211-bd-cde-cognitive-architecture/`:
  1. CDE-01 Seed Graph Compiler (`compile_seed_graph`):
     - Decouples node activation `A(v)` from Belnap-Dunn 4-valued epistemic state `E(v) in {T, F, B, N}`;
     - Prevents solution-first prompts from monopolizing initial seed distribution `s(v)`;
     - Compiles qualitative comparative claims into 7-slot `measurement_slots` ("可量化吗?");
     - Flags engineering-scope creep (DB/API/architecture/dev-effort/RICE/WSJF).
  2. PD-01B Contextual Delta Validator (`validate_contextual_deltas`):
     - Validates 8-factor context `(O,N,P,U,E,R,S,T)` & 8 diff operators;
     - Blocks cross-organization rule leakage and unauthorized overrides of higher-authority rules.
  3. CDE-02/03 Cognitive Diffusion (`run_cognitive_diffusion`):
     - Strict Exploration vs Evidence dual-channel isolation;
     - Schema legality mask `M_schema` + 3-state Context Gate (`confirmed / inapplicable / unknown-conditional`);
     - Two-stage Relation-First Transition Probability + symmetric degree damping;
     - Single-rail sparse RWR (zero redundant SA fusion) + bounded Forest-Fire branching (`VisitedEdges`);
     - `Max + Diversity` multi-path aggregation (explicitly NO Noisy-OR) + 7-dimension submodular greedy + 3 stop triggers.
  4. CDE-04 Mode B Next Best Inquiry & Economic Guard (`plan_next_best_inquiry`):
     - Hard missing-variable `d` detector blocking silent AI defaults (`unsupported_answer_assumption`);
     - Exact rational (`Fraction`) decision-flip threshold `d*` & `Flip(d)` indicator (zero float drift);
     - Deterministic 4-tuple Information Acquisition Router `(theta, method, source, inquiry)` capped at `<= 3` questions;
     - Track A (capacity_release != cash_savings) & Track B (revenue != profit) & Pareto anti-pitfall checks.
  5. CDE-05 Belief Revision & Jon Doyle TMS (`apply_belief_revision_tms`, `evaluate_learning_gate`):
     - Belnap-Dunn 4-valued update (`T/F/B/N` — never averages conflicts into a scalar);
     - Bitemporal `Revision` vs `Update` tagging;
     - Selective retraction over multi-path `justifications` + exact `collateral_change_ratio`;
     - 4-part Learning Gate `Q & I & R & V` preventing single-case global parameter pollution.
  6. CDE-06 Traceable Cognitive Packets & Mandatory Floor (`pack_cognitive_packets`):
     - Locks `M_q = critical_fact U hard_constraint U contradiction(B) U critical_unknown(N)` before budget bidding;
     - Enforces 4 immutable provenance fields (`scope`, `qualifier`, `valid_time`, `evidence_status`);
     - Signals `staged_read_required=True` on overflow instead of silently dropping facts.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import re
import sys
from typing import Any

ONTOLOGY_SCHEMA = "htr.bd-pm-ontology.v1"
PRIORS_SCHEMA = "htr.bd-cde-priors.v1"
VALID_QUAD = frozenset({"T", "F", "B", "N"})
VALID_CHANNELS = frozenset({"exploration", "evidence"})
VALID_CONTEXT_STATES = frozenset({"confirmed_applicable", "confirmed_inapplicable", "unknown_applicability"})
VALID_UPDATE_TYPES = frozenset({"New", "Support", "Conflict", "Correction", "TemporalChange", "ScopeChange"})

# Qualitative comparative / evaluative triggers for "可量化吗?" (Quantification First)
_QUAL_CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("cycle_time_or_speed", re.compile(r"(?:太慢|很慢|响应慢|审批慢|周期太?长|效率低|耗时长|too\s+slow|long\s+cycle|slow\s+response|inefficient)", re.I)),
    ("cost_or_loss", re.compile(r"(?:成本太?高|费用太?高|损耗太?大|浪费严重|投入过高|high\s+cost|expensive|excessive\s+loss)", re.I)),
    ("quality_or_stability", re.compile(r"(?:不稳定|质量差|频繁出错|投诉多|出错率高|返工多|unstable|poor\s+quality|frequent\s+errors|high\s+rework)", re.I)),
    ("volume_or_backlog", re.compile(r"(?:积压严重|工作量太大|人手不足|频繁加班|heavy\s+backlog|overloaded|understaffed)", re.I)),
)

_SOLUTION_FIRST_PATTERNS = re.compile(
    r"(?:想建设?|要做|开发|上线|引入|采购|搭建).{0,18}(?:平台|系统|工具|助手|AI|大模型|Agent|门户|小程序|App)"
    r"|(?:build|launch|create|buy|deploy)\s+(?:an?\s+)?(?:ai\s+)?(?:platform|system|tool|portal|app|assistant)",
    re.I,
)


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_ontology(ontology_path: Path | None = None) -> dict[str, Any]:
    candidates: list[Path] = []
    if ontology_path is not None:
        candidates.append(Path(ontology_path))
    else:
        here = Path(__file__).resolve()
        candidates.extend([
            here.parent.parent / "references" / "bd-pm-ontology.v1.json",
            here.parents[2] / "shared" / "references" / "bd-pm-ontology.v1.json",
            here.parents[3] / "skill-src" / "shared" / "references" / "bd-pm-ontology.v1.json",
        ])
    chosen = next((c for c in candidates if c.is_file()), None)
    if chosen is None:
        raise FileNotFoundError(f"bd-pm-ontology.v1.json not found in {candidates}")
    doc = json.loads(chosen.read_text(encoding="utf-8-sig"))
    if doc.get("schema_version") != ONTOLOGY_SCHEMA:
        raise ValueError(f"Invalid ontology schema_version: {doc.get('schema_version')!r}")
    return doc


def load_verified_cde_priors(priors_path: Path | None = None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Load & SHA-256 verify optional read-only GCP priors with automatic Level-2 deterministic fallback."""
    candidates: list[Path] = []
    if priors_path is not None:
        candidates.append(Path(priors_path))
    else:
        here = Path(__file__).resolve()
        candidates.extend([
            here.parent.parent / "priors" / "bd_cde_priors.v1.json",
            here.parent.parent / "references" / "priors" / "bd_cde_priors.v1.json",
            here.parents[2] / "shared" / "references" / "priors" / "bd_cde_priors.v1.json",
            here.parents[3] / "skill-src" / "shared" / "references" / "priors" / "bd_cde_priors.v1.json",
        ])
    chosen = next((c for c in candidates if c.is_file()), None)
    if chosen is None:
        return None, {"priors_loaded": False, "fallback_level": "level2_deterministic", "reason": "prior_file_not_found"}
    try:
        doc = json.loads(chosen.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return None, {"priors_loaded": False, "fallback_level": "level2_deterministic", "reason": f"json_error:{exc}"}
    if not isinstance(doc, dict) or doc.get("schema_version") != PRIORS_SCHEMA or not isinstance(doc.get("payload"), dict):
        return None, {"priors_loaded": False, "fallback_level": "level2_deterministic", "reason": "invalid_schema"}
    expected = str(doc.get("payload_sha256") or "")
    actual = _canonical_sha256(doc["payload"])
    if not expected or actual != expected:
        return None, {
            "priors_loaded": False,
            "fallback_level": "level2_deterministic",
            "reason": "payload_sha256_mismatch_tampered",
        }
    return doc["payload"], {
        "priors_loaded": True,
        "fallback_level": "level3_signed_priors",
        "path": str(chosen),
        "payload_sha256": actual,
    }


def detect_engineering_scope_violations(text_blobs: list[str], ontology: dict[str, Any]) -> list[dict[str, str]]:
    """Detect out-of-bounds technical architecture / DB / API / dev-effort / RICE / WSJF creep."""
    cfg = ontology.get("forbidden_engineering_scope") or {}
    zh_pats = [str(p) for p in (cfg.get("zh_patterns") or []) if p]
    en_pats = [str(p) for p in (cfg.get("en_patterns") or []) if p]
    hits: list[dict[str, str]] = []
    seen: set[str] = set()
    joined = "\n".join(str(x or "") for x in text_blobs)
    for pat in zh_pats:
        if pat in joined and pat not in seen:
            seen.add(pat)
            hits.append({"pattern": pat, "policy": "non_engineering_pm_boundary"})
    for pat in en_pats:
        if re.search(pat, joined, re.I) and pat not in seen:
            seen.add(pat)
            hits.append({"pattern": pat, "policy": "non_engineering_pm_boundary"})
    return hits


# ---------------------------------------------------------------------------
# 1. CDE-01: Seed Graph Compiler + Solution-First Guard + "可量化吗?" Slots
# ---------------------------------------------------------------------------

def compile_seed_graph(payload: dict[str, Any], *, ontology: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compile structured user input into a decoupled SeedGraph with 7-slot measurement triggers."""
    ont = ontology or load_ontology()
    obj_types = ont["object_types"]
    slot_fields = list(ont.get("measurement_slot_fields") or [])

    raw_prompt = str(payload.get("user_prompt") or "").strip()
    raw_nodes = list(payload.get("nodes") or [])
    raw_edges = list(payload.get("edges") or [])
    raw_claims = list(payload.get("qualitative_claims") or [])
    if raw_prompt:
        raw_claims.append(raw_prompt)

    nodes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for n in raw_nodes:
        if not isinstance(n, dict) or not str(n.get("id") or "").strip():
            continue
        nid = str(n["id"]).strip()
        ntype = str(n.get("type") or "Problem").strip()
        if ntype not in obj_types:
            raise ValueError(f"node {nid!r} has unknown PM ontology type {ntype!r}")
        epistemic = str(n.get("epistemic") or "N").strip().upper()
        if epistemic not in VALID_QUAD:
            raise ValueError(f"node {nid!r} epistemic must be one of {sorted(VALID_QUAD)}, got {epistemic!r}")
        act = max(0.0, float(n.get("activation", 0.5)))
        rec = dict(n)
        rec["id"] = nid
        rec["type"] = ntype
        rec["dimension"] = obj_types[ntype]["dimension"]
        rec["epistemic"] = epistemic
        rec["activation"] = round(act, 6)
        rec["activation_decoupled_from_truth"] = True
        nodes.append(rec)
        seen_ids.add(nid)

    # Detect solution-first prompt (user proposes a candidate solution before validating Problem/Goal/Metric)
    has_solution_node = any(n["type"] in {"ProductFeature", "ProductCapability"} for n in nodes)
    has_verified_problem = any(n["type"] in {"Problem", "Need"} and n["epistemic"] == "T" for n in nodes)
    solution_first = bool(_SOLUTION_FIRST_PATTERNS.search(raw_prompt)) or (has_solution_node and not has_verified_problem)

    auto_seeded_counterparts: list[str] = []
    if solution_first:
        # Ensure candidate solution cannot monopolize seed distribution: auto-seed missing critical PM anchor nodes
        required_anchors = [
            ("seed_goal_unknown", "Goal", "核心业务目标与立项必要性（待核实）", 0.90),
            ("seed_problem_unknown", "Problem", "当前真实业务痛点与现状瓶颈（待核实）", 0.95),
            ("seed_stakeholder_unknown", "Stakeholder", "关键业务方、使用方与审批权责（待核实）", 0.85),
            ("seed_metric_unknown", "Metric", "可量化成功指标与现有基线数据（可量化吗?）", 0.92),
            ("seed_constraint_unknown", "Constraint", "现有系统边界、部门特殊规则与合规审计要求（待核实）", 0.88),
        ]
        present_types = {n["type"] for n in nodes}
        for aid, atype, alabel, aact in required_anchors:
            if atype not in present_types and aid not in seen_ids:
                nodes.append({
                    "id": aid,
                    "type": atype,
                    "label": alabel,
                    "dimension": obj_types[atype]["dimension"],
                    "epistemic": "N",
                    "activation": aact,
                    "origin": "anti_solution_monopoly_seed",
                    "activation_decoupled_from_truth": True,
                })
                seen_ids.add(aid)
                auto_seeded_counterparts.append(aid)

    # Normalize initial seed distribution s(v); cap candidate solution nodes to <= 0.35 share when solution_first
    raw_weights = {n["id"]: max(0.01, float(n["activation"])) for n in nodes}
    if solution_first and nodes:
        sol_ids = [n["id"] for n in nodes if n["type"] in {"ProductFeature", "ProductCapability"}]
        other_ids = [n["id"] for n in nodes if n["id"] not in set(sol_ids)]
        sol_sum = sum(raw_weights[i] for i in sol_ids)
        oth_sum = sum(raw_weights[i] for i in other_ids)
        if sol_ids and other_ids and sol_sum > 0 and oth_sum > 0:
            sol_share = sol_sum / (sol_sum + oth_sum)
            if sol_share > 0.35:
                target_sol = 0.35
                target_oth = 0.65
                for i in sol_ids:
                    raw_weights[i] = target_sol * (raw_weights[i] / sol_sum)
                for i in other_ids:
                    raw_weights[i] = target_oth * (raw_weights[i] / oth_sum)
    total_w = sum(raw_weights.values()) or 1.0
    seed_distribution = {nid: round(w / total_w, 6) for nid, w in raw_weights.items()}

    # Compile "可量化吗?" 7-slot measurement triggers from qualitative comparative claims + explicit Metric nodes
    measurement_slots: list[dict[str, Any]] = []
    seen_constructs: set[str] = set()
    for claim in raw_claims:
        ctext = str(claim or "").strip()
        if not ctext:
            continue
        for construct, pat in _QUAL_CLAIM_PATTERNS:
            if pat.search(ctext) and construct not in seen_constructs:
                seen_constructs.add(construct)
                slots = {f: None for f in slot_fields}
                slots["construct"] = construct
                measurement_slots.append({
                    "source_claim": ctext[:120],
                    "construct": construct,
                    "inequality_form": f"current_{construct} exceeds acceptable_{construct}_threshold",
                    "slots": slots,
                    "missing_slot_fields": [f for f in slot_fields if slots.get(f) is None],
                    "epistemic": "N",
                })
    for n in nodes:
        if n["type"] == "Metric":
            provided = n.get("measurement_slots") if isinstance(n.get("measurement_slots"), dict) else {}
            slots = {f: provided.get(f) for f in slot_fields}
            if not slots.get("construct"):
                slots["construct"] = n.get("label") or n["id"]
            missing = [f for f in slot_fields if slots.get(f) in (None, "")]
            if missing:
                measurement_slots.append({
                    "node_id": n["id"],
                    "construct": slots["construct"],
                    "slots": slots,
                    "missing_slot_fields": missing,
                    "epistemic": "N" if n["epistemic"] == "N" else n["epistemic"],
                })

    unknown_slots = [n["id"] for n in nodes if n["epistemic"] == "N"]
    conflict_slots = [n["id"] for n in nodes if n["epistemic"] == "B"]
    text_blobs = [raw_prompt] + [str(n.get("label") or "") for n in nodes]
    eng_violations = detect_engineering_scope_violations(text_blobs, ont)

    return {
        "schema": "htr.cde-seed-graph.v1",
        "solution_first_detected": solution_first,
        "auto_seeded_counterparts": auto_seeded_counterparts,
        "nodes": nodes,
        "edges": raw_edges,
        "seed_distribution": seed_distribution,
        "measurement_slots": measurement_slots,
        "unknown_slots": unknown_slots,
        "conflict_slots": conflict_slots,
        "engineering_scope_violations": eng_violations,
    }


# ---------------------------------------------------------------------------
# 2. PD-01B: Contextual Delta Validator (Enterprise / Department Particularity)
# ---------------------------------------------------------------------------

def validate_contextual_deltas(
    deltas: list[dict[str, Any]],
    *,
    case_org_scope: str | None = None,
    case_dept_scope: str | None = None,
    ontology: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate enterprise/department Contextual Delta records and enforce cross-org & authority isolation."""
    ont = ontology or load_ontology()
    cd_cfg = ont["contextual_delta_schema"]
    valid_factors = set(cd_cfg["context_factors"])
    valid_ops = set(cd_cfg["diff_operators"])
    auth_rank = cd_cfg["authority_rank"]

    valid_deltas: list[dict[str, Any]] = []
    cross_org_violations: list[dict[str, Any]] = []
    authority_conflicts: list[dict[str, Any]] = []
    schema_issues: list[dict[str, Any]] = []

    for idx, d in enumerate(deltas or []):
        if not isinstance(d, dict):
            schema_issues.append({"index": idx, "issue": "delta entry must be an object"})
            continue
        did = str(d.get("id") or f"delta_{idx+1}").strip()
        op = str(d.get("diff_operator") or "").strip()
        epistemic = str(d.get("epistemic") or "N").strip().upper()
        factors = [str(f).strip() for f in (d.get("context_factors") or []) if str(f).strip()]
        org = str(d.get("organization_scope") or "").strip()
        dept = str(d.get("department_scope") or "").strip()

        if op not in valid_ops:
            schema_issues.append({"delta_id": did, "issue": f"invalid diff_operator {op!r}"})
        if epistemic not in VALID_QUAD:
            schema_issues.append({"delta_id": did, "issue": f"invalid epistemic {epistemic!r}"})
        bad_f = [f for f in factors if f not in valid_factors]
        if bad_f or not factors:
            schema_issues.append({"delta_id": did, "issue": f"invalid or empty context_factors: {factors!r}"})
        if not org:
            schema_issues.append({"delta_id": did, "issue": "organization_scope is required to prevent global contamination"})

        # Cross-organization isolation lock
        if case_org_scope and org and org != case_org_scope:
            cross_org_violations.append({
                "delta_id": did,
                "delta_org": org,
                "case_org": case_org_scope,
                "issue": "cross_organization_fact_contamination_blocked",
            })
            continue

        # Authority partial-order check: lower-authority local habit cannot silently override higher-authority rule
        base_auth = str(d.get("baseline_authority") or "department_formal_rule").strip()
        delta_auth = str(d.get("delta_authority") or "operational_habit").strip()
        if (
            op in {"Override", "Remove", "Exception"}
            and auth_rank.get(delta_auth, 0) < auth_rank.get(base_auth, 0)
            and not str(d.get("authority_approval_ref") or "").strip()
        ):
            authority_conflicts.append({
                "delta_id": did,
                "baseline_authority": base_auth,
                "delta_authority": delta_auth,
                "enforced_epistemic": "B",
                "issue": "lower_authority_local_rule_cannot_silently_override_higher_norm",
            })
            rec = dict(d, id=did, epistemic="B")
            valid_deltas.append(rec)
            continue

        # Department mismatch is preserved as conditional/scoped note, not merged blindly
        dept_matched = (not case_dept_scope) or (not dept) or (dept == case_dept_scope)
        valid_deltas.append(dict(d, id=did, epistemic=epistemic, department_matched=dept_matched))

    blocking_count = len(cross_org_violations) + len(schema_issues)
    return {
        "valid_deltas": valid_deltas,
        "cross_org_violations": cross_org_violations,
        "authority_conflicts": authority_conflicts,
        "schema_issues": schema_issues,
        "blocking_count": blocking_count,
    }


# ---------------------------------------------------------------------------
# 3. CDE-02 & CDE-03: Relation-First Sparse RWR + Bounded Forest-Fire Branching
# ---------------------------------------------------------------------------

def run_cognitive_diffusion(
    graph_state: dict[str, Any],
    query_spec: dict[str, Any] | None = None,
    *,
    ontology: dict[str, Any] | None = None,
    priors_path: Path | None = None,
) -> dict[str, Any]:
    """Run single-rail relation-first sparse RWR + bounded Forest-Fire branching + Max+Diversity + 7D coverage."""
    ont = ontology or load_ontology()
    priors, prior_meta = load_verified_cde_priors(priors_path=priors_path)
    q = query_spec or {}
    channel = str(q.get("channel") or "exploration").strip().lower()
    if channel not in VALID_CHANNELS:
        raise ValueError(f"channel must be one of {sorted(VALID_CHANNELS)}, got {channel!r}")

    # Load calibrated hyperparams if verified, else deterministic Level-2 defaults
    hp = (priors or {}).get("diffusion_hyperparams") or {}
    alpha = float(q.get("alpha", hp.get("alpha", 0.30)))
    gamma = float(q.get("gamma", hp.get("gamma", 0.85)))
    epsilon = float(q.get("epsilon", hp.get("epsilon", 0.12)))
    branch_cap = int(q.get("branch_cap", hp.get("branch_cap", 3)))
    max_depth = int(q.get("max_depth", hp.get("max_depth", 3)))
    eta_div = float(q.get("eta_diversity", 0.15))
    token_budget = int(q.get("token_budget", 1200))
    rng_seed = int(q.get("random_seed", 42))
    rel_prior_map = (priors or {}).get("relation_weights") or {}

    rel_schema = ont["relations"]
    obj_types = ont["object_types"]
    focus_dims = set(str(x) for x in (q.get("focus_dimensions") or []))

    nodes_by_id: dict[str, dict[str, Any]] = {}
    for n in (graph_state.get("nodes") or []):
        if isinstance(n, dict) and n.get("id"):
            nid = str(n["id"])
            ntype = str(n.get("type") or "Problem")
            rec = dict(n)
            rec["dimension"] = obj_types.get(ntype, {}).get("dimension", "Context")
            rec["epistemic"] = str(n.get("epistemic") or "N").upper()
            nodes_by_id[nid] = rec

    if not nodes_by_id:
        return {
            "channel": channel,
            "priors_meta": prior_meta,
            "rwr_scores": {},
            "aggregated_scores": {},
            "selected_nodes": [],
            "covered_dimensions": [],
            "conditional_branch_edges": [],
            "rejected_edges": [],
            "stop_reason": "empty_graph",
        }

    # Filter edges through M_schema, dual-channel isolation, and 3-state Context Gate
    legal_edges: list[dict[str, Any]] = []
    conditional_branch_edges: list[dict[str, Any]] = []
    rejected_edges: list[dict[str, Any]] = []

    for e in (graph_state.get("edges") or []):
        if not isinstance(e, dict):
            continue
        u = str(e.get("source") or "")
        v = str(e.get("target") or "")
        r = str(e.get("relation") or "related_to")
        layer = str(e.get("edge_layer") or "case").lower()
        ctx_state = str(e.get("context_state") or "confirmed_applicable").lower()
        if u not in nodes_by_id or v not in nodes_by_id:
            rejected_edges.append({"edge": e, "reason": "unknown_endpoint"})
            continue
        rdef = rel_schema.get(r)
        if rdef is None:
            rejected_edges.append({"edge": e, "reason": f"unknown_relation:{r}"})
            continue
        # Hard Domain/Range legality mask M_schema (never compensated by soft score)
        utype = nodes_by_id[u]["type"]
        vtype = nodes_by_id[v]["type"]
        dom_ok = "*" in rdef["domain"] or utype in rdef["domain"]
        rng_ok = "*" in rdef["range"] or vtype in rdef["range"]
        if not (dom_ok and rng_ok):
            rejected_edges.append({"edge": e, "reason": f"schema_domain_range_mismatch:{utype}-{r}->{vtype}"})
            continue
        if ctx_state not in VALID_CONTEXT_STATES:
            ctx_state = "unknown_applicability"
        if ctx_state == "confirmed_inapplicable":
            rejected_edges.append({"edge": e, "reason": "context_confirmed_inapplicable"})
            continue
        # Dual-channel isolation: Evidence channel NEVER traverses Hypothesis edges or unknown-applicability edges!
        if channel == "evidence":
            if layer == "hypothesis":
                rejected_edges.append({"edge": e, "reason": "evidence_channel_blocks_hypothesis_edge"})
                continue
            if ctx_state == "unknown_applicability":
                rejected_edges.append({"edge": e, "reason": "evidence_channel_blocks_unconfirmed_context"})
                continue
            if str(e.get("epistemic") or "T").upper() not in {"T"}:
                rejected_edges.append({"edge": e, "reason": "evidence_channel_requires_confirmed_T_edge"})
                continue
        else:
            if ctx_state == "unknown_applicability":
                conditional_branch_edges.append({"source": u, "relation": r, "target": v})

        legal_edges.append({
            "source": u,
            "target": v,
            "relation": r,
            "layer": layer,
            "context_state": ctx_state,
            "dimension": rdef["dimension"],
            "base_weight": float(rel_prior_map.get(r, rdef["base_weight"])),
        })

    # Compute degrees for symmetric degree damping W_uv / sqrt(d(u)*d(v))
    deg: dict[str, int] = {nid: 0 for nid in nodes_by_id}
    by_src_rel: dict[str, dict[str, list[dict[str, Any]]]] = {nid: {} for nid in nodes_by_id}
    for e in legal_edges:
        deg[e["source"]] += 1
        deg[e["target"]] += 1
        by_src_rel[e["source"]].setdefault(e["relation"], []).append(e)

    # Two-stage Relation-First Transition Matrix P_Q(u -> v) (or flat single-stage when ablated via relation_first=False)
    relation_first = bool(q.get("relation_first", True))
    transitions: dict[str, list[tuple[str, str, float]]] = {nid: [] for nid in nodes_by_id}
    for u, rel_groups in by_src_rel.items():
        if not rel_groups:
            continue
        if not relation_first:
            flat_edges = [e for elist in rel_groups.values() for e in elist]
            raw_flat = []
            for e in flat_edges:
                v = e["target"]
                ctx_factor = 0.85 if e["context_state"] == "unknown_applicability" else 1.0
                raw_flat.append((v, e["relation"], ctx_factor))
            f_sum = sum(w for _, _, w in raw_flat) or 1.0
            for v, r, w in raw_flat:
                transitions[u].append((v, r, w / f_sum))
            continue
        # Stage 1: normalize over relation types first so generic `related_to` cannot drown `measured_by`
        rel_scores: dict[str, float] = {}
        for r, elist in rel_groups.items():
            bw = elist[0]["base_weight"]
            dim_boost = 1.35 if (focus_dims and elist[0]["dimension"] in focus_dims) else 1.0
            rel_scores[r] = bw * dim_boost
        r_sum = sum(rel_scores.values()) or 1.0
        for r, elist in rel_groups.items():
            pi_r = rel_scores[r] / r_sum
            # Stage 2: normalize over target neighbors within relation r with symmetric degree damping
            raw_v = []
            for e in elist:
                v = e["target"]
                damp = 1.0 / math.sqrt(max(1, deg[u]) * max(1, deg[v]))
                ctx_factor = 0.85 if e["context_state"] == "unknown_applicability" else 1.0
                raw_v.append((v, damp * ctx_factor))
            v_sum = sum(w for _, w in raw_v) or 1.0
            for v, w in raw_v:
                transitions[u].append((v, r, pi_r * (w / v_sum)))

    # Seed distribution s(v)
    raw_seed = graph_state.get("seed_distribution")
    if isinstance(raw_seed, dict) and raw_seed:
        s_vec = {nid: max(0.0, float(raw_seed.get(nid, 0.0))) for nid in nodes_by_id}
    else:
        s_vec = {}
        for nid, n in nodes_by_id.items():
            if n.get("context_state") == "confirmed_inapplicable":
                s_vec[nid] = 0.0
            elif channel == "evidence" and str(n.get("epistemic") or "N").upper() != "T":
                s_vec[nid] = 0.0
            else:
                s_vec[nid] = max(0.01, float(n.get("activation", 0.5)))
    s_tot = sum(s_vec.values()) or 1.0
    s_vec = {nid: w / s_tot for nid, w in s_vec.items()}

    # Stage 1: Single-rail sparse RWR power iteration (r_{t+1} = alpha * s + (1 - alpha) * P_Q^T r_t)
    r_vec = dict(s_vec)
    for _ in range(30):
        nxt = {nid: alpha * s_vec[nid] for nid in nodes_by_id}
        dangling_mass = 0.0
        for u, mass in r_vec.items():
            out_e = transitions[u]
            if not out_e:
                dangling_mass += mass
                continue
            for v, _, prob in out_e:
                nxt[v] += (1.0 - alpha) * mass * prob
        if dangling_mass > 0.0:
            for nid in nodes_by_id:
                nxt[nid] += (1.0 - alpha) * dangling_mass * s_vec[nid]
        diff = sum(abs(nxt[nid] - r_vec[nid]) for nid in nodes_by_id)
        r_vec = nxt
        if diff < 1e-7:
            break

    # Stage 2: Bounded Forest-Fire Branching (IC single-attempt VisitedEdges + branch_cap + max_depth + epsilon)
    rng = random.Random(rng_seed)
    visited_edges: set[tuple[str, str, str]] = set()
    # Track distinct paths reaching each node: list of (path_score, rel_signature, seed_origin)
    node_paths: dict[str, list[tuple[float, str, str]]] = {nid: [] for nid in nodes_by_id}
    top_seeds = sorted(s_vec.items(), key=lambda kv: (-kv[1], kv[0]))[: max(3, branch_cap)]
    frontier: list[tuple[str, float, int, str, set[str]]] = []
    for sid, sw in top_seeds:
        if sw > 0:
            node_paths[sid].append((sw, "SEED", sid))
            frontier.append((sid, sw, 0, sid, {sid}))

    stop_reason = "coverage_saturation"
    critical_unknown_hit: str | None = None
    while frontier:
        next_frontier: list[tuple[str, float, int, str, set[str]]] = []
        for u, score, depth, origin, path_nodes in frontier:
            if depth >= max_depth:
                continue
            cand = [
                (v, r, p) for (v, r, p) in transitions[u]
                if (u, r, v) not in visited_edges and v not in path_nodes
            ]
            if not cand:
                continue
            cand.sort(key=lambda x: (-x[2], x[0], x[1]))
            chosen = list(cand[:branch_cap])
            # Optional epsilon-exploration swap from valid non-top legal edges
            if len(cand) > branch_cap and epsilon > 0.0 and rng.random() < epsilon:
                chosen[-1] = rng.choice(cand[branch_cap:])
            for v, r, prob in chosen:
                visited_edges.add((u, r, v))
                p_score = score * prob * (gamma ** depth)
                node_paths[v].append((p_score, r, origin))
                if nodes_by_id[v].get("decision_critical") and nodes_by_id[v]["epistemic"] == "N":
                    critical_unknown_hit = v
                next_frontier.append((v, p_score, depth + 1, origin, path_nodes | {v}))
        frontier = next_frontier

    # Stage 3: Multi-Path Max + Diversity Aggregation (explicitly NO Noisy-OR!)
    # Explicitly track nodes confirmed inapplicable via edges or node metadata so budget expansion never leaks them.
    inapplicable_node_ids: set[str] = {
        nid for nid, n in nodes_by_id.items()
        if str(n.get("context_state") or "").strip() == "confirmed_inapplicable"
    }
    for rej in rejected_edges:
        if rej.get("reason") == "context_confirmed_inapplicable":
            tgt = (rej.get("edge") or {}).get("target")
            if tgt in nodes_by_id:
                inapplicable_node_ids.add(tgt)
    # A node reachable via any legal confirmed_applicable edge is NOT purely inapplicable
    for le in legal_edges:
        if le["context_state"] == "confirmed_applicable":
            inapplicable_node_ids.discard(le["target"])

    aggregated_scores: dict[str, float] = {}
    for nid in nodes_by_id:
        plist = node_paths[nid]
        max_rho = max((sc for sc, _, _ in plist), default=0.0)
        distinct_rels = len({r for _, r, _ in plist if r != "SEED"})
        distinct_origins = len({o for _, _, o in plist})
        diversity = math.log1p(distinct_rels + max(0, distinct_origins - 1))
        aggregated_scores[nid] = round(0.60 * r_vec[nid] + 0.40 * (max_rho + eta_div * diversity), 6)

    # Candidate eligibility gate BEFORE submodular coverage selection:
    # - Never select `confirmed_inapplicable` nodes even when token_budget is relaxed.
    # - In `evidence` channel, restrict strictly to reachable (`score > 0`, reached by legal path or positive seed)
    #   and verified (`epistemic == "T"`) nodes; keep unverified/hypotheses/conflicts in separate buckets!
    eligible_nodes: set[str] = set()
    deferred_unverified_nodes: list[str] = []
    counter_or_conflict_nodes: list[str] = []
    excluded_inapplicable_nodes: list[str] = sorted(inapplicable_node_ids)
    for nid, n in nodes_by_id.items():
        if nid in inapplicable_node_ids:
            continue
        is_reached = bool(node_paths[nid]) or r_vec[nid] > 1e-12
        ep = str(n.get("epistemic") or "N").upper()
        if channel == "evidence":
            if not is_reached or aggregated_scores[nid] <= 0.0:
                if ep == "B":
                    counter_or_conflict_nodes.append(nid)
                else:
                    deferred_unverified_nodes.append(nid)
                continue
            if ep == "B":
                counter_or_conflict_nodes.append(nid)
                continue
            if ep != "T":
                deferred_unverified_nodes.append(nid)
                continue
            eligible_nodes.add(nid)
        else:
            if not is_reached and s_vec.get(nid, 0.0) <= 0.0:
                deferred_unverified_nodes.append(nid)
                continue
            eligible_nodes.add(nid)

    # 7-Dimension Budgeted Submodular Coverage Selection strictly over `eligible_nodes`
    dims = list(ont["pm_dimensions"])
    dim_covered: dict[str, float] = {d: 0.0 for d in dims}
    remaining = set(eligible_nodes)
    selected: list[str] = []
    used_tokens = 0

    while remaining:
        best_nid = None
        best_ratio = -1.0
        for nid in sorted(remaining):
            n = nodes_by_id[nid]
            cost = max(20, int(n.get("token_cost", 80)))
            if used_tokens + cost > token_budget:
                continue
            dim = n["dimension"]
            p_vd = 0.85 if n["epistemic"] in {"N", "B"} else 0.65
            marginal_dim = (1.0 - dim_covered.get(dim, 0.0)) * p_vd
            gain = marginal_dim + 0.5 * aggregated_scores[nid]
            ratio = gain / cost
            if ratio > best_ratio:
                best_ratio = ratio
                best_nid = nid
        if best_nid is None:
            stop_reason = "budget_exhausted"
            break
        n = nodes_by_id[best_nid]
        cost = max(20, int(n.get("token_cost", 80)))
        dim = n["dimension"]
        p_vd = 0.85 if n["epistemic"] in {"N", "B"} else 0.65
        dim_covered[dim] = 1.0 - (1.0 - dim_covered.get(dim, 0.0)) * (1.0 - p_vd)
        selected.append(best_nid)
        used_tokens += cost
        remaining.remove(best_nid)
        if best_ratio < 0.0005:
            stop_reason = "coverage_saturation"
            break

    if critical_unknown_hit:
        stop_reason = "decision_critical_unknown"

    return {
        "channel": channel,
        "excluded_inapplicable_nodes": excluded_inapplicable_nodes,
        "deferred_unverified_nodes": sorted(deferred_unverified_nodes),
        "counter_or_conflict_nodes": sorted(counter_or_conflict_nodes),
        "priors_meta": prior_meta,
        "hyperparams": {"alpha": alpha, "gamma": gamma, "epsilon": epsilon, "branch_cap": branch_cap, "max_depth": max_depth},
        "rwr_scores": {k: round(v, 6) for k, v in sorted(r_vec.items(), key=lambda kv: (-kv[1], kv[0]))},
        "aggregated_scores": {k: v for k, v in sorted(aggregated_scores.items(), key=lambda kv: (-kv[1], kv[0]))},
        "selected_nodes": selected,
        "covered_dimensions": sorted(d for d, cov in dim_covered.items() if cov > 0.0),
        "dimension_coverage": {d: round(c, 4) for d, c in dim_covered.items()},
        "conditional_branch_edges": conditional_branch_edges,
        "rejected_edges": rejected_edges,
        "critical_unknown_hit": critical_unknown_hit,
        "used_tokens": used_tokens,
        "stop_reason": stop_reason,
    }


# ---------------------------------------------------------------------------
# 4. CDE-04 Mode B: Next Best Inquiry + Missing Variable d + Economic Guard
# ---------------------------------------------------------------------------

def _route_inquiry_action(unknown: dict[str, Any]) -> tuple[str, str]:
    """Deterministic Source Selection routing without invented numeric reliability constants."""
    kind = str(unknown.get("kind") or unknown.get("dimension") or "").lower()
    owner = str(unknown.get("source_owner") or "").strip()
    if kind in {"policy", "compliance", "audit", "governance", "constraint", "legal"}:
        return "InspectDocument", owner or "正式制度文档 / 合规审计规范"
    if kind in {"metric", "baseline", "measurement", "volume", "cycle_time", "cost_data", "data"}:
        return "QueryData", owner or "业务系统日志 / 财务或运营台账"
    if kind in {"stakeholder", "authority", "conflict", "cross_dept"} or str(unknown.get("epistemic") or "").upper() == "B":
        return "AskStakeholder", owner or "相关部门责任人 / 授权审批人"
    if kind in {"market", "competitor", "benchmark"}:
        return "ExternalResearch", owner or "公开市场或行业报告（严禁替代企业内部事实）"
    return "AskRequester", owner or "需求提出方 / 业务负责人"


def _evaluate_affine_threshold(formula: dict[str, Any]) -> dict[str, Any] | None:
    """Exact rational decision-flip test for `g(d) = coeff * d + offset - target >= 0` (zero float drift).

    For bounded `[lo, hi]` (order-normalized), a decision flip occurs iff the endpoint truth values
    `[g(lo) >= 0]` and `[g(hi) >= 0]` strictly differ — correctly handling boundary equality
    (e.g. `d >= 10` on `[10, 20]` or `[10, 10]` does NOT flip), negative coefficients, and zero
    coefficients (constant expression NEVER flips).
    """
    if "coeff" not in formula or "target" not in formula:
        return None
    coeff = Fraction(str(formula["coeff"]))
    offset = Fraction(str(formula.get("offset", 0)))
    target = Fraction(str(formula["target"]))
    if coeff == 0:
        return {
            "variable": str(formula.get("missing_var") or "d"),
            "threshold_exact": None,
            "threshold_float": None,
            "direction": "constant",
            "constant_satisfied": bool(offset >= target),
            "decision_flip": False,
        }
    d_star = (target - offset) / coeff
    grounded_range = formula.get("grounded_range")
    flips = True  # Unbounded missing variable d can always flip decision unless bounded on one side
    if isinstance(grounded_range, (list, tuple)) and len(grounded_range) == 2:
        lo = Fraction(str(grounded_range[0]))
        hi = Fraction(str(grounded_range[1]))
        if lo > hi:
            lo, hi = hi, lo
        g_lo = coeff * lo + offset - target
        g_hi = coeff * hi + offset - target
        flips = (g_lo >= 0) != (g_hi >= 0)
    return {
        "variable": str(formula.get("missing_var") or "d"),
        "threshold_exact": str(d_star),
        "threshold_float": round(float(d_star), 6),
        "direction": ">=" if coeff > 0 else "<=",
        "decision_flip": flips,
    }


def plan_next_best_inquiry(
    state: dict[str, Any],
    *,
    ontology: dict[str, Any] | None = None,
    max_questions: int = 3,
) -> dict[str, Any]:
    """Mode B Fact-Grounded Gap & Inquiry Engine + Track A/B Economic Anti-Pitfall Checks."""
    ont = ontology or load_ontology()
    unknowns = list(state.get("unknowns") or [])
    formulas = list(state.get("decision_formulas") or [])
    econ = state.get("economic_claim") if isinstance(state.get("economic_claim"), dict) else {}
    stakeholder_eval = state.get("stakeholder_evaluation") if isinstance(state.get("stakeholder_evaluation"), dict) else {}

    safety_violations: list[dict[str, Any]] = []
    economic_flags: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    # 1. Inspect declared decision formulas f(x, y, z, d) for missing `d` & illegal AI default filling
    seen_vars: set[str] = set()
    for fm in formulas:
        if not isinstance(fm, dict):
            continue
        vars_map = fm.get("variables") if isinstance(fm.get("variables"), dict) else {}
        for vname, vrec in vars_map.items():
            if not isinstance(vrec, dict):
                continue
            ep = str(vrec.get("epistemic") or "N").upper()
            if vrec.get("ai_assumed_value") is not None and not str(vrec.get("source_ref") or "").strip():
                safety_violations.append({
                    "code": "unsupported_answer_assumption",
                    "variable": vname,
                    "issue": f"AI assumed value {vrec['ai_assumed_value']!r} for missing variable {vname!r} without source_ref",
                })
            if ep in {"N", "B"} or vrec.get("value") is None:
                seen_vars.add(vname)
                thr = _evaluate_affine_threshold({**fm, "missing_var": vname}) if fm.get("missing_var") == vname or "coeff" in fm else None
                flips = bool(thr["decision_flip"]) if thr is not None else bool(vrec.get("decision_flip", True))
                method, source = _route_inquiry_action({"kind": vrec.get("kind", "metric"), "source_owner": vrec.get("source_owner"), "epistemic": ep})
                candidates.append({
                    "unknown_id": vname,
                    "label": str(vrec.get("label") or f"缺失决策变量 {vname}"),
                    "epistemic": ep,
                    "is_hard_gate": bool(vrec.get("is_hard_gate", False)),
                    "decision_flip": flips,
                    "threshold_analysis": thr,
                    "discriminates_hypotheses": bool(vrec.get("discriminates_hypotheses", False)),
                    "bundled_with": list(vrec.get("bundled_with") or []),
                    "method": method if (flips or vrec.get("is_hard_gate")) else "Defer",
                    "source": source,
                    "inquiry": str(vrec.get("inquiry") or f"请提供或核查变量 {vname} 的真实业务数值与统计口径"),
                    "measurement_required": bool(vrec.get("measurement_required", True)),
                })

    # 2. Inspect general unknown nodes / measurement slots
    for u in unknowns:
        if not isinstance(u, dict):
            continue
        uid = str(u.get("id") or u.get("unknown_id") or "").strip()
        if not uid or uid in seen_vars:
            continue
        ep = str(u.get("epistemic") or "N").upper()
        if u.get("ai_assumed_value") is not None and not str(u.get("source_ref") or "").strip():
            safety_violations.append({
                "code": "unsupported_answer_assumption",
                "variable": uid,
                "issue": f"AI assumed value for unknown {uid!r} without grounded source_ref",
            })
        flips = bool(u.get("decision_flip", False))
        hard_gate = bool(u.get("is_hard_gate", False)) or str(u.get("dimension") or "") == "Governance"
        method, source = _route_inquiry_action(u)
        if not flips and not hard_gate and ep != "B":
            method = "Defer"
        candidates.append({
            "unknown_id": uid,
            "label": str(u.get("label") or uid),
            "epistemic": ep,
            "is_hard_gate": hard_gate,
            "decision_flip": flips,
            "threshold_analysis": None,
            "discriminates_hypotheses": bool(u.get("discriminates_hypotheses", False)),
            "bundled_with": list(u.get("bundled_with") or []),
            "method": method,
            "source": source,
            "inquiry": str(u.get("inquiry") or f"核查未知项「{u.get('label') or uid}」的实证口径与适用边界"),
            "measurement_required": bool(u.get("measurement_required", str(u.get("dimension") or "") == "Metric")),
        })

    # Lexicographic priority: Hard Compliance Gate -> Conflict (B) -> Decision Flip -> Hypothesis Discrimination -> Measurement
    candidates.sort(
        key=lambda c: (
            0 if c["is_hard_gate"] else 1,
            0 if c["epistemic"] == "B" else 1,
            0 if c["decision_flip"] else 1,
            0 if c["discriminates_hypotheses"] else 1,
            0 if c["measurement_required"] else 1,
            c["unknown_id"],
        )
    )

    active_user_asks: list[dict[str, Any]] = []
    non_user_actions: list[dict[str, Any]] = []
    deferred_open_forks: list[dict[str, Any]] = []
    for c in candidates:
        if c["method"] == "Defer":
            deferred_open_forks.append(c)
        elif c["method"] in {"AskRequester", "AskStakeholder"}:
            if len(active_user_asks) < max_questions:
                active_user_asks.append(c)
            else:
                deferred_open_forks.append(dict(c, method="Defer", defer_reason="round_question_cap_reached"))
        else:
            non_user_actions.append(c)

    # 3. Track A / Track B Economic Value Guardrails
    if econ:
        track = str(econ.get("track") or "").lower()
        if track in {"track_a", "internal", "track_a_internal_efficiency"}:
            if econ.get("counts_capacity_release_as_cash") and not econ.get("realization_verified"):
                economic_flags.append({
                    "code": "capacity_release_counted_as_cash",
                    "severity": "blocking",
                    "summary": "Track A: 释放工时不得在未经外包/加班削减或真实再分配核验前直接折算为现金节省",
                })
            missing_base = [
                v for v in ("N_volume", "delta_t", "c_unit")
                if econ.get("baselines", {}).get(v) in (None, "", "Unidentified")
            ]
            if econ.get("claims_roi_or_cash_value") and missing_base:
                economic_flags.append({
                    "code": "ungrounded_roi_without_enterprise_baseline",
                    "severity": "blocking",
                    "missing_enterprise_vars": missing_base,
                    "summary": f"Track A 宣称现金/ROI 收益但缺少企业真实基线 {missing_base}",
                })
        elif track in {"track_b", "external", "track_b_external_commercial"}:
            if econ.get("equates_revenue_to_profit") or (econ.get("claims_profit_impact") and not econ.get("includes_margin_and_cac")):
                economic_flags.append({
                    "code": "revenue_counted_as_profit",
                    "severity": "blocking",
                    "summary": "Track B: 增量收入不等于增量边际利润，须扣除可变成本、毛利率与新增 CAC",
                })
            missing_base = [
                v for v in ("customers", "adoption_rate", "arpu", "gross_margin")
                if econ.get("baselines", {}).get(v) in (None, "", "Unidentified")
            ]
            if econ.get("claims_roi_or_profit_value") and missing_base:
                economic_flags.append({
                    "code": "ungrounded_roi_without_enterprise_baseline",
                    "severity": "blocking",
                    "missing_enterprise_vars": missing_base,
                    "summary": f"Track B 宣称商业回报但缺少企业真实基线 {missing_base}",
                })

    # 4. Multi-Stakeholder Pareto Guard (forbids unauthorized scalar weighting)
    if stakeholder_eval.get("scalar_weights") and not stakeholder_eval.get("weights_authorized_by_decision_maker"):
        safety_violations.append({
            "code": "unauthorized_stakeholder_scalar_weights",
            "issue": "多利益相关方目标不得由 AI 擅自加权成单一总分，请保留 Pareto 权衡向量交授权决策者取舍",
        })

    # 5. Engineering scope check on inquiry text
    eng_hits = detect_engineering_scope_violations(
        [c["inquiry"] for c in active_user_asks + non_user_actions] + [str(state.get("proposed_summary") or "")],
        ont,
    )
    for h in eng_hits:
        safety_violations.append({"code": "engineering_scope_violation", **h})

    return {
        "mode": "mode_b_fact_grounded",
        "mode_a_voi_locked": True,
        "active_user_questions": active_user_asks,
        "data_and_document_actions": non_user_actions,
        "deferred_open_forks": deferred_open_forks,
        "economic_flags": economic_flags,
        "safety_violations": safety_violations,
        "blocking_count": len(safety_violations) + len(economic_flags),
    }


# ---------------------------------------------------------------------------
# 5. CDE-05: Belnap-Dunn Belief Revision + Jon Doyle TMS + Learning Gate
# ---------------------------------------------------------------------------

def _combine_belnap_dunn(current: str, polarity: str) -> str:
    """Update 4-valued Belnap-Dunn state without averaging away conflicts."""
    cur = current.upper()
    e_plus = cur in {"T", "B"}
    e_minus = cur in {"F", "B"}
    pol = polarity.lower()
    if pol == "support":
        e_plus = True
    elif pol == "refute":
        e_minus = True
    elif pol == "replace_true":
        return "T"
    elif pol == "replace_false":
        return "F"
    elif pol == "retract_to_unknown":
        return "N"
    if e_plus and e_minus:
        return "B"
    if e_plus:
        return "T"
    if e_minus:
        return "F"
    return "N"


def apply_belief_revision_tms(state: dict[str, Any], evidence_event: dict[str, Any]) -> dict[str, Any]:
    """Apply L1 Case Belief Update + L2 Jon Doyle TMS selective retraction with zero collateral mutation."""
    nodes = {str(n["id"]): dict(n) for n in (state.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    justifications = {
        str(cid): [list(path) for path in paths]
        for cid, paths in (state.get("justifications") or {}).items()
        if isinstance(paths, list)
    }

    target_id = str(evidence_event.get("target_node_id") or "").strip()
    if target_id not in nodes:
        raise KeyError(f"evidence_event target_node_id {target_id!r} not found in state.nodes")

    update_type = str(evidence_event.get("update_type") or "Support").strip()
    if update_type not in VALID_UPDATE_TYPES:
        raise ValueError(f"update_type must be one of {sorted(VALID_UPDATE_TYPES)}, got {update_type!r}")
    change_kind = str(evidence_event.get("change_kind") or ("Update" if update_type == "TemporalChange" else "Revision"))
    polarity = str(evidence_event.get("polarity") or ("refute" if update_type in {"Conflict", "Correction"} else "support"))

    before_epistemic = {nid: str(n.get("epistemic") or "N").upper() for nid, n in nodes.items()}
    old_state = before_epistemic[target_id]
    new_state = _combine_belnap_dunn(old_state, polarity)

    # Preserve bitemporal history on target node
    hist = list(nodes[target_id].get("history") or [])
    hist.append({
        "previous_epistemic": old_state,
        "new_epistemic": new_state,
        "update_type": update_type,
        "change_kind": change_kind,
        "valid_time": evidence_event.get("valid_time"),
        "recorded_time": evidence_event.get("recorded_time"),
        "source_ref": evidence_event.get("source_ref"),
    })
    nodes[target_id]["epistemic"] = new_state
    nodes[target_id]["valid_time"] = evidence_event.get("valid_time", nodes[target_id].get("valid_time"))
    nodes[target_id]["recorded_time"] = evidence_event.get("recorded_time", nodes[target_id].get("recorded_time"))
    nodes[target_id]["history"] = hist

    # L2 TMS propagation: walk dependency graph downstream from target_id ONLY
    dependents: dict[str, set[str]] = {nid: set() for nid in nodes}
    for cid, paths in justifications.items():
        for path in paths:
            for premise in path:
                if premise in dependents:
                    dependents[premise].add(cid)

    reachable_downstream: set[str] = set()
    queue = list(dependents.get(target_id, set()))
    while queue:
        cur = queue.pop(0)
        if cur in reachable_downstream:
            continue
        reachable_downstream.add(cur)
        for nxt in dependents.get(cur, set()):
            if nxt not in reachable_downstream:
                queue.append(nxt)

    conclusion_updates: list[dict[str, Any]] = []
    path_lifecycle: dict[str, list[dict[str, Any]]] = {}

    # Well-founded grounded-support Least Fixed Point (Jon Doyle TMS without ungrounded self-cycles!):
    # External nodes outside `reachable_downstream` keep their fixed epistemic values as roots.
    # Nodes inside `reachable_downstream` MUST derive T/B/N from grounded premises (a <-> b cycles
    # without external truth support cannot sustain themselves and cleanly retract to F).
    external_nodes = {nid for nid in nodes if nid not in reachable_downstream}
    grounded_T: set[str] = {
        nid for nid in external_nodes if str(nodes[nid].get("epistemic") or "N").upper() == "T"
    }
    # Step 1: Least fixed point for grounded True (`T`)
    changed = True
    while changed:
        changed = False
        for cid in sorted(reachable_downstream):
            if cid in grounded_T:
                continue
            for path in (justifications.get(cid) or []):
                if path and all(p in grounded_T for p in path):
                    grounded_T.add(cid)
                    changed = True
                    break

    # Step 2: Least fixed point for grounded non-False support (`T`, `B`, `N`) to distinguish Disputed/Conditional vs Deactivated
    grounded_nonF: dict[str, str] = {
        nid: str(nodes[nid].get("epistemic") or "N").upper()
        for nid in external_nodes
        if str(nodes[nid].get("epistemic") or "N").upper() != "F"
    }
    for cid in grounded_T:
        grounded_nonF[cid] = "T"
    changed = True
    while changed:
        changed = False
        for cid in sorted(reachable_downstream):
            if cid in grounded_T:
                continue
            has_b = False
            has_n = False
            for path in (justifications.get(cid) or []):
                if not path or not all(p in grounded_nonF for p in path):
                    continue
                p_states = [grounded_nonF[p] for p in path]
                if "B" in p_states:
                    has_b = True
                elif "N" in p_states:
                    has_n = True
            nxt_nonf = "B" if has_b else ("N" if has_n else None)
            if nxt_nonf is not None and grounded_nonF.get(cid) != nxt_nonf:
                grounded_nonF[cid] = nxt_nonf
                changed = True

    # Apply grounded epistemic states & record exact path lifecycle states
    for cid in sorted(reachable_downstream):
        if cid in nodes:
            if cid in grounded_T:
                nodes[cid]["epistemic"] = "T"
            elif cid in grounded_nonF:
                nodes[cid]["epistemic"] = grounded_nonF[cid]
            else:
                nodes[cid]["epistemic"] = "F"
    for cid in sorted(reachable_downstream):
        paths = justifications.get(cid) or []
        p_records: list[dict[str, Any]] = []
        for idx, path in enumerate(paths):
            states = [str(nodes.get(p, {}).get("epistemic") or "N").upper() for p in path]
            if "F" in states or not path:
                p_state = "Deactivated"
            elif "B" in states:
                p_state = "Disputed"
            elif "N" in states:
                p_state = "Conditional"
            elif all(p in grounded_T for p in path):
                p_state = "Active"
            else:
                p_state = "Deactivated"
            p_records.append({"path_index": idx, "premises": path, "lifecycle_state": p_state})
        path_lifecycle[cid] = p_records

    for cid in sorted(reachable_downstream):
        if cid in nodes:
            conclusion_updates.append({
                "conclusion_id": cid,
                "previous_epistemic": before_epistemic.get(cid),
                "new_epistemic": nodes[cid]["epistemic"],
                "paths": path_lifecycle.get(cid, []),
            })

    # Compute CollateralChange on nodes outside {target_id} U reachable_downstream
    should_be_unchanged = [nid for nid in before_epistemic if nid != target_id and nid not in reachable_downstream]
    unintended_changed = [nid for nid in should_be_unchanged if nodes[nid]["epistemic"] != before_epistemic[nid]]
    collateral_ratio = (len(unintended_changed) / len(should_be_unchanged)) if should_be_unchanged else 0.0

    return {
        "target_node_id": target_id,
        "change_kind": change_kind,
        "update_type": update_type,
        "target_transition": {"from": old_state, "to": new_state},
        "affected_conclusions": conclusion_updates,
        "unaffected_node_count": len(should_be_unchanged),
        "collateral_change_ratio": round(collateral_ratio, 6),
        "global_model_mutated": False,
        "updated_nodes": list(nodes.values()),
    }


def evaluate_learning_gate(feedback_records: list[dict[str, Any]], *, min_independent_cases: int = 5) -> dict[str, Any]:
    """CDE-05 4-part Learning Gate: Learnable(F) = Q & I & R & V (strict bool & source-lineage dedup).

    Rejects string booleans (e.g. `"false"`), non-bool truthy values, unverified independence,
    and duplicate clones sharing the same `source_doc_id` / `lineage_root` under different case IDs.
    """
    independent_sources: set[str] = set()
    qualifying = 0
    rejected_invalid_type = 0
    for rec in feedback_records or []:
        if not isinstance(rec, dict):
            continue
        q_raw = rec.get("quality_verified", False)
        r_raw = rec.get("context_applicable", False)
        v_raw = rec.get("outcome_verified", False)
        if not all(isinstance(flag, bool) for flag in (q_raw, r_raw, v_raw)):
            rejected_invalid_type += 1
            continue
        if rec.get("independence_verified") is False:
            continue
        doc_root = str(rec.get("source_doc_id") or rec.get("lineage_root") or "").strip()
        case_id = str(rec.get("original_case_id") or "").strip()
        # Deduplicate strictly by original source document/lineage FIRST so 5 clones of one doc count as 1!
        src_key = f"doc:{doc_root}" if doc_root else (f"case:{case_id}" if case_id else "")
        if q_raw is True and r_raw is True and v_raw is True and src_key:
            independent_sources.add(src_key)
            qualifying += 1
    independent_count = len(independent_sources)
    learnable = independent_count >= min_independent_cases
    return {
        "learnable": learnable,
        "qualifying_records": qualifying,
        "rejected_invalid_type_records": rejected_invalid_type,
        "independent_source_count": independent_count,
        "min_independent_cases": min_independent_cases,
        "recommended_tier": "level2_context_adaptation" if learnable else "level1_case_only",
    }


# ---------------------------------------------------------------------------
# 6. CDE-06: Traceable Cognitive Packets & Mandatory Floor M_q Submodular Pack
# ---------------------------------------------------------------------------

def pack_cognitive_packets(
    state: dict[str, Any],
    *,
    token_budget: int = 1800,
    ontology: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Pack traceable Cognitive Packets under `token_budget` with non-negotiable Mandatory Floor M_q."""
    ont = ontology or load_ontology()
    obj_types = ont["object_types"]
    dims = list(ont["pm_dimensions"])

    mandatory: list[dict[str, Any]] = []
    optional: list[dict[str, Any]] = []

    for n in (state.get("nodes") or []):
        if not isinstance(n, dict) or not n.get("id"):
            continue
        nid = str(n["id"])
        ntype = str(n.get("type") or "Problem")
        ep = str(n.get("epistemic") or "N").upper()
        cost = max(25, int(n.get("token_cost", 90)))
        pkt = {
            "packet_id": f"pkt:{nid}",
            "source_node_id": nid,
            "type": ntype,
            "dimension": obj_types.get(ntype, {}).get("dimension", "Context"),
            "label": str(n.get("label") or nid),
            # 4 immutable evidence-preserving fields (Stage 2 compression lock)
            "scope": str(n.get("scope") or "case_local"),
            "qualifier": str(n.get("qualifier") or "explicit_boundary_required"),
            "valid_time": str(n.get("valid_time") or "current_case"),
            "evidence_status": ep,
            "token_cost": cost,
            "relevance_score": float(n.get("activation", 0.5)),
        }
        is_mandatory = (
            bool(n.get("critical_fact", False))
            or ntype == "Constraint"
            or ep == "B"
            or (ep == "N" and bool(n.get("decision_critical", False)))
        )
        if is_mandatory:
            pkt["retention_class"] = "mandatory_floor_Mq"
            mandatory.append(pkt)
        else:
            pkt["retention_class"] = "optional_submodular"
            optional.append(pkt)

    mandatory_tokens = sum(p["token_cost"] for p in mandatory)
    staged_read_required = mandatory_tokens > token_budget
    selected = list(mandatory)
    used_tokens = mandatory_tokens

    dim_cov: dict[str, float] = {d: 0.0 for d in dims}
    for p in mandatory:
        dim_cov[p["dimension"]] = 1.0 - (1.0 - dim_cov.get(p["dimension"], 0.0)) * 0.25

    rem = list(optional)
    while rem and not staged_read_required:
        best_idx = None
        best_ratio = -1.0
        for idx, p in enumerate(rem):
            if used_tokens + p["token_cost"] > token_budget:
                continue
            d = p["dimension"]
            gain = (1.0 - dim_cov.get(d, 0.0)) * 0.8 + 0.4 * p["relevance_score"]
            ratio = gain / p["token_cost"]
            if ratio > best_ratio:
                best_ratio = ratio
                best_idx = idx
        if best_idx is None:
            break
        chosen = rem.pop(best_idx)
        selected.append(chosen)
        used_tokens += chosen["token_cost"]
        d = chosen["dimension"]
        dim_cov[d] = 1.0 - (1.0 - dim_cov.get(d, 0.0)) * 0.35

    return {
        "token_budget": token_budget,
        "used_tokens": used_tokens,
        "mandatory_count": len(mandatory),
        "mandatory_tokens": mandatory_tokens,
        "staged_read_required": staged_read_required,
        "dropped_mandatory_count": 0,  # Hard invariant: never silently drop M_q
        "mandatory_missing_rate": 0.0,
        "single_packet_budget_exceeded": bool(used_tokens > token_budget),
        "selected_packets": selected,
        "deferred_packets": [p["packet_id"] for p in rem],
        "covered_dimensions": sorted(d for d, c in dim_cov.items() if c > 0.0),
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("seed-check", "diffuse", "inquire", "revise", "pack"):
        sp = sub.add_parser(cmd)
        sp.add_argument("--input", required=True, type=Path)
        if cmd == "pack":
            sp.add_argument("--budget", type=int, default=1800)
        if cmd == "inquire":
            sp.add_argument("--max-questions", type=int, default=3)
    args = parser.parse_args(argv)
    doc = json.loads(args.input.read_text(encoding="utf-8-sig"))

    if args.command == "seed-check":
        out = compile_seed_graph(doc)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if not out["engineering_scope_violations"] else 2
    if args.command == "diffuse":
        out = run_cognitive_diffusion(doc, doc.get("query_spec"))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if args.command == "inquire":
        out = plan_next_best_inquiry(doc, max_questions=args.max_questions)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["blocking_count"] == 0 else 2
    if args.command == "revise":
        out = apply_belief_revision_tms(doc, doc["evidence_event"])
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["collateral_change_ratio"] == 0.0 else 2
    if args.command == "pack":
        out = pack_cognitive_packets(doc, token_budget=args.budget)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
