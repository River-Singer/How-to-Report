#!/usr/bin/env python3
"""DMM Shadow Mode v0.1 (`EXPERIMENTAL`, Pure Python 3.10+ Stdlib).

Zero production routing impact: runs strictly as an offline/shadow verifier and
bounded solver referencing BD's authoritative Run revision (`bd_reference`).
NEVER creates a second business fact store and NEVER executes arbitrary Python
(`eval`/`exec` strictly forbidden).

Core contracts implemented:
1. Immutable deep-copied allowlisted AST + Symbol Table (`decision` / `external` / `derived`).
2. Strict unit discipline (no silent auto-conversion) & explicit epistemic states
   (`known | unknown | bounded | estimated | assumed | conflicted | retracted | hypothetical`).
   `unknown` is NEVER auto-probabilized to 50%.
3. Independent BD Evidence & Obligation Gate: catches P05's hidden-unknown loophole even
   when the candidate model deletes references to an unknown external parameter.
4. Bounded exact finite-integer enumeration (`solve.finite_enum`) with hard `node_cap`
   and reserved `audit_budget`; budget exhaustion returns `UNKNOWN`, NEVER `INFEASIBLE`.
5. Pure-stdlib exact rational affine threshold & interval analyzer (`analyze.affine_threshold`)
   requiring zero SymPy/SciPy dependencies.
6. Bidirectional finite-scope model audit (`audit_model_finite_scope`) + vacuity guard
   + inclusion-minimal conflict diagnosis (MUS) + 5 separated status domains
   (`htr.dmm-shadow-receipt.v1`).
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import datetime as dt
from fractions import Fraction
import hashlib
import itertools
import json
from math import prod
from pathlib import Path
import re
import sys
from typing import Any, Callable


RECEIPT_SCHEMA = "htr.dmm-shadow-receipt.v1"
MODEL_DIALECT = "dmm_shadow_finite.v0.1"
MAX_AST_DEPTH = 24
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

ALLOWED_UNITS = frozenset({
    "1", "s", "min", "hour", "day", "week", "year",
    "CNY", "CNY_10000", "EUR_m", "USD_m", "pct", "pp",
    "count", "vehicle", "CNY_per_vehicle", "px",
})
ALLOWED_EPISTEMIC = frozenset({
    "known", "unknown", "bounded", "estimated", "assumed",
    "conflicted", "retracted", "hypothetical",
})
ALLOWED_OPS = frozenset({"add", "sub", "mul", "le", "ge", "eq", "lt", "gt", "min", "max"})
CMP_OPS = frozenset({"le", "ge", "eq", "lt", "gt"})


class ModelInvalidError(ValueError):
    """Static schema, role, unit, or obligation structural error."""


class UnsupportedFeatureError(ValueError):
    """Operator, compound unit, or domain outside current shadow capability."""


class NeedsEvidenceError(ValueError):
    """Required external parameter is unknown, missing, or retracted."""

    def __init__(self, message: str, missing_refs: list[str], *, status: str = "NEEDS_EVIDENCE"):
        super().__init__(message)
        self.missing_refs = list(missing_refs)
        self.evidence_status = status


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _freeze_ast(node: Any, depth: int = 0) -> Any:
    """Deep-copy and structurally validate an AST node to eliminate mutable aliasing bugs."""
    if depth > MAX_AST_DEPTH:
        raise ModelInvalidError(f"AST depth exceeds maximum ({MAX_AST_DEPTH})")
    if not isinstance(node, dict):
        raise ModelInvalidError("AST node must be a JSON object")
    keys = set(node.keys())
    if keys == {"lit", "unit"}:
        val = node["lit"]
        if type(val) is not int:
            raise ModelInvalidError(f"literal must be strict int (not bool/float), got {type(val).__name__}")
        unit = node["unit"]
        if unit not in ALLOWED_UNITS:
            raise ModelInvalidError(f"unsupported literal unit {unit!r}")
        return {"lit": val, "unit": unit}
    if keys == {"ref"}:
        ref = node["ref"]
        if not isinstance(ref, str) or not ref.strip():
            raise ModelInvalidError("ref must be non-empty symbol id")
        return {"ref": ref}
    if keys == {"op", "args"}:
        op_name = node["op"]
        if not isinstance(op_name, str) or not op_name.strip():
            raise ModelInvalidError("op must be non-empty string")
        if op_name not in ALLOWED_OPS:
            raise UnsupportedFeatureError(f"unsupported AST operator {op_name!r}")
        args = node["args"]
        if not isinstance(args, list) or not args:
            raise ModelInvalidError(f"operator {op_name!r} requires non-empty args list")
        return {"op": op_name, "args": [_freeze_ast(a, depth + 1) for a in args]}
    raise ModelInvalidError(f"invalid AST node keys: {sorted(keys)}")


def freeze_model(model: dict[str, Any]) -> dict[str, Any]:
    """Return a deep, aliasing-free canonical copy of a Model IR dictionary."""
    if not isinstance(model, dict):
        raise ModelInvalidError("model must be a JSON object")
    cloned = deepcopy(model)
    for c in cloned.get("constraints") or []:
        if isinstance(c, dict) and "expr" in c:
            c["expr"] = _freeze_ast(c["expr"])
    for o in cloned.get("objectives") or []:
        if isinstance(o, dict) and "expr" in o:
            o["expr"] = _freeze_ast(o["expr"])
    for s in cloned.get("symbols") or []:
        if isinstance(s, dict) and s.get("role") == "derived" and "expr" in s:
            s["expr"] = _freeze_ast(s["expr"])
    return cloned


def check_independent_bd_obligations(
    evidence: dict[str, dict[str, Any]],
    required_evidence_refs: list[str] | None = None,
) -> dict[str, Any]:
    """Independent Evidence Obligation Gate executed OUTSIDE the candidate Model IR.

    Blocks the P05 loophole where a model weakens or deletes a reference to an unknown
    external parameter (`C >= 0` instead of `C >= r`) to manufacture `OPTIMAL`.
    """
    missing: list[str] = []
    conflicted: list[str] = []
    invalid: list[str] = []

    for ref_id in (required_evidence_refs or []):
        rec = evidence.get(ref_id)
        if not isinstance(rec, dict):
            missing.append(ref_id)
            continue
        ep = str(rec.get("epistemic_status") or ("known" if rec.get("value") is not None else "unknown"))
        if ep not in ALLOWED_EPISTEMIC:
            invalid.append(f"{ref_id}:bad_epistemic({ep})")
            continue
        if ep == "conflicted":
            conflicted.append(ref_id)
            continue
        if ep in {"unknown", "retracted"} or rec.get("value") is None:
            missing.append(ref_id)
            continue
        if rec.get("unit") not in ALLOWED_UNITS:
            invalid.append(f"{ref_id}:bad_unit({rec.get('unit')})")

    if invalid:
        status = "EVIDENCE_INVALID"
    elif conflicted:
        status = "EVIDENCE_CONFLICTED"
    elif missing:
        status = "NEEDS_EVIDENCE"
    else:
        status = "READY"

    return {
        "evidence_status": status,
        "missing_refs": missing,
        "conflicted_refs": conflicted,
        "invalid_refs": invalid,
    }


def _typecheck_ast(
    node: dict[str, Any],
    env: dict[str, dict[str, Any]],
    used: set[str],
    visiting: set[str] | None = None,
) -> str:
    """Return canonical unit string or 'bool'; enforces strict unit homogeneity."""
    if "lit" in node:
        return node["unit"]
    if "ref" in node:
        sid = node["ref"]
        if sid not in env:
            raise ModelInvalidError(f"undefined symbol {sid!r}")
        used.add(sid)
        sym = env[sid]
        if sym["role"] == "derived":
            seen = set(visiting or set())
            if sid in seen:
                raise ModelInvalidError(f"cyclic derived symbol {sid!r}")
            seen.add(sid)
            u = _typecheck_ast(sym["expr"], env, used, seen)
            if u != sym["unit"]:
                raise ModelInvalidError(f"derived symbol {sid!r} unit mismatch: declared {sym['unit']!r}, got {u!r}")
        return sym["unit"]

    op_name = node["op"]
    args = node["args"]
    arg_units = [_typecheck_ast(a, env, used, visiting) for a in args]
    if any(u == "bool" for u in arg_units):
        raise ModelInvalidError(f"operator {op_name!r} cannot take boolean operand")

    if op_name in {"add", "min", "max"}:
        if len(set(arg_units)) != 1:
            raise ModelInvalidError(f"unit mismatch in {op_name}: {arg_units}")
        return arg_units[0]
    if op_name == "sub":
        if len(args) != 2:
            raise ModelInvalidError("sub requires exactly 2 operands")
        if arg_units[0] != arg_units[1]:
            raise ModelInvalidError(f"unit mismatch in sub: {arg_units}")
        return arg_units[0]
    if op_name == "mul":
        non_dimless = [u for u in arg_units if u != "1"]
        if len(non_dimless) == 0:
            return "1"
        if len(non_dimless) == 1:
            return non_dimless[0]
        raise UnsupportedFeatureError(f"compound unit multiplication unsupported in v0.1: {arg_units}")
    if op_name in CMP_OPS:
        if len(args) != 2:
            raise ModelInvalidError(f"comparison {op_name!r} requires exactly 2 operands")
        if arg_units[0] != arg_units[1]:
            raise ModelInvalidError(f"unit mismatch in {op_name}: {arg_units}")
        return "bool"
    raise UnsupportedFeatureError(f"unsupported operator {op_name!r}")


def _eval_ast(node: dict[str, Any], values: dict[str, int], env: dict[str, dict[str, Any]]) -> Any:
    if "lit" in node:
        return node["lit"]
    if "ref" in node:
        sid = node["ref"]
        if sid in values:
            return values[sid]
        sym = env[sid]
        if sym["role"] == "derived":
            return _eval_ast(sym["expr"], values, env)
        raise ModelInvalidError(f"unbound symbol {sid!r}")
    op_name = node["op"]
    vals = [_eval_ast(a, values, env) for a in node["args"]]
    if op_name == "add":
        return sum(vals)
    if op_name == "sub":
        return vals[0] - vals[1]
    if op_name == "mul":
        return prod(vals)
    if op_name == "min":
        return min(vals)
    if op_name == "max":
        return max(vals)
    if op_name == "le":
        return vals[0] <= vals[1]
    if op_name == "ge":
        return vals[0] >= vals[1]
    if op_name == "eq":
        return vals[0] == vals[1]
    if op_name == "lt":
        return vals[0] < vals[1]
    if op_name == "gt":
        return vals[0] > vals[1]
    raise UnsupportedFeatureError(f"unsupported operator {op_name!r}")


def validate_model(
    model: dict[str, Any],
    evidence: dict[str, dict[str, Any]],
    required_obligations: list[str],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    """Validate immutable Model IR, roles, units, required constraint IDs, and referenced evidence."""
    frozen = freeze_model(model)
    if frozen.get("dialect") != MODEL_DIALECT:
        raise ModelInvalidError(f"dialect must be {MODEL_DIALECT!r}")
    symbols = frozen.get("symbols")
    if not isinstance(symbols, list) or not symbols:
        raise ModelInvalidError("symbols must be a non-empty list")
    env: dict[str, dict[str, Any]] = {}
    decisions: list[dict[str, Any]] = []

    for sym in symbols:
        if not isinstance(sym, dict):
            raise ModelInvalidError("symbol must be an object")
        sid = sym.get("id")
        if not isinstance(sid, str) or not sid.strip():
            raise ModelInvalidError("symbol id must be non-empty string")
        if sid in env:
            raise ModelInvalidError(f"duplicate symbol id {sid!r}")
        role = sym.get("role")
        if role not in {"decision", "external", "derived"}:
            raise ModelInvalidError(f"symbol {sid!r}: unknown role {role!r}")
        unit = sym.get("unit")
        if unit not in ALLOWED_UNITS:
            raise ModelInvalidError(f"symbol {sid!r}: unsupported unit {unit!r}")

        if role == "decision":
            if "evidence_ref" in sym:
                raise ModelInvalidError(f"symbol {sid!r}: external evidence cannot be declared as a free decision variable")
            dom = sym.get("domain")
            if not isinstance(dom, list) or not dom or not all(type(v) is int for v in dom):
                raise ModelInvalidError(f"symbol {sid!r}: finite integer domain required")
            if len(dom) != len(set(dom)):
                raise ModelInvalidError(f"symbol {sid!r}: duplicate value in domain")
            decisions.append(sym)
        elif role == "external":
            if "domain" in sym:
                raise ModelInvalidError(f"symbol {sid!r}: external parameter cannot carry a free search domain")
            eref = sym.get("evidence_ref")
            if not isinstance(eref, str) or eref not in evidence:
                raise ModelInvalidError(f"symbol {sid!r}: evidence_ref {eref!r} not found in evidence bundle")
            ev_rec = evidence[eref]
            if ev_rec.get("unit") != unit:
                raise ModelInvalidError(
                    f"symbol {sid!r}: unit {unit!r} conflicts with evidence {eref!r} unit {ev_rec.get('unit')!r}"
                )
        elif role == "derived":
            if "expr" not in sym:
                raise ModelInvalidError(f"derived symbol {sid!r} requires expr")
        env[sid] = sym

    constraints = frozen.get("constraints")
    if not isinstance(constraints, list):
        raise ModelInvalidError("constraints must be a list")
    c_ids: set[str] = set()
    used: set[str] = set()
    for c in constraints:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"].strip():
            raise ModelInvalidError("every constraint requires non-empty id")
        if c["id"] in c_ids:
            raise ModelInvalidError(f"duplicate constraint id {c['id']!r}")
        c_ids.add(c["id"])
        ctype = _typecheck_ast(c["expr"], env, used)
        if ctype != "bool":
            raise ModelInvalidError(f"constraint {c['id']!r} must evaluate to bool, got {ctype!r}")

    missing_ob = [ob for ob in required_obligations if ob not in c_ids]
    if missing_ob:
        raise ModelInvalidError(f"missing required hard obligation constraint(s): {missing_ob}")

    objectives = frozen.get("objectives") or []
    if not isinstance(objectives, list):
        raise ModelInvalidError("objectives must be a list")
    for idx, obj in enumerate(objectives):
        if not isinstance(obj, dict) or obj.get("sense") not in {"max", "min"}:
            raise ModelInvalidError(f"objective[{idx}] requires sense in {{'max','min'}}")
        otype = _typecheck_ast(obj["expr"], env, used)
        if otype == "bool":
            raise ModelInvalidError(f"objective[{idx}] cannot evaluate to bool")

    # Bind external values referenced in model; raise NeedsEvidenceError if unknown/retracted/conflicted
    ext_values: dict[str, int] = {}
    missing_refs: list[str] = []
    conflicted_refs: list[str] = []
    for sid in sorted(used):
        sym = env[sid]
        if sym["role"] != "external":
            continue
        eref = sym["evidence_ref"]
        rec = evidence[eref]
        ep = str(rec.get("epistemic_status") or ("known" if rec.get("value") is not None else "unknown"))
        if ep == "conflicted":
            conflicted_refs.append(eref)
            continue
        if ep in {"unknown", "retracted"} or rec.get("value") is None:
            missing_refs.append(eref)
            continue
        val = rec["value"]
        if type(val) is not int:
            raise ModelInvalidError(f"evidence {eref!r} value must be strict int in v0.1")
        ext_values[sid] = val

    if conflicted_refs:
        raise NeedsEvidenceError(
            f"conflicted external evidence: {conflicted_refs}",
            conflicted_refs,
            status="EVIDENCE_CONFLICTED",
        )
    if missing_refs:
        raise NeedsEvidenceError(
            f"missing or unknown external evidence: {missing_refs}",
            missing_refs,
            status="NEEDS_EVIDENCE",
        )

    return frozen, env, ext_values, decisions


def clamp_search_budget(total_node_budget: int, audit_reserve_nodes: int, requested_search_nodes: int) -> dict[str, Any]:
    """Reserve audit verification budget so search cannot starve audit gates (P07 ADR-010)."""
    if total_node_budget < audit_reserve_nodes:
        return {
            "allowed_search_nodes": 0,
            "reserved_audit_nodes": audit_reserve_nodes,
            "clamped": True,
            "reason": "total_budget_below_audit_reserve",
        }
    max_search = total_node_budget - audit_reserve_nodes
    allowed = max(0, min(requested_search_nodes, max_search))
    return {
        "allowed_search_nodes": allowed,
        "reserved_audit_nodes": audit_reserve_nodes,
        "clamped": allowed < requested_search_nodes,
        "reason": "ok" if allowed == requested_search_nodes else "clamped_to_preserve_audit_budget",
    }


def verify_obligation_faithfulness(
    frozen: dict[str, Any],
    env: dict[str, dict[str, Any]],
    ext_vals: dict[str, int],
    decision_ids: list[str],
    domains: list[list[int]],
    best_assign: dict[str, int],
    *,
    required_obligations: list[str] | None = None,
    obligation_assertions: list[dict[str, Any]] | None = None,
    sample_cap: int = 4096,
) -> dict[str, Any]:
    """Independent post-solve obligation faithfulness check.

    Detects two failure modes that a candidate Model IR could otherwise sneak past
    syntactic `obligation_ids` coverage checks:
      1. Vacuous obligation constraints: a constraint tagged with a required
         `obligation_id` evaluates to True for 100% of domain assignments (e.g.,
         relaxing `x_risk == 1` to `x_risk >= 0` on domain `{0, 1}`).
      2. External obligation breach: when independent business `obligation_assertions`
         (outside candidate Model IR) are provided, evaluate `best_assign` against
         every assertion and flag any breached `obligation_id`.
    """
    req_set = set(required_obligations or [])
    constraints = frozen.get("constraints") or []
    space_size = prod(len(d) for d in domains) if domains else 1
    combos = (
        list(itertools.product(*domains))
        if domains and space_size <= sample_cap
        else []
    )

    vacuous_obligations: list[dict[str, Any]] = []
    if req_set and combos and len(combos) >= 2:
        for oid in sorted(req_set):
            bound = [
                c for c in constraints
                if c.get("id") == oid or oid in (c.get("obligation_ids") or [])
            ]
            if not bound:
                vacuous_obligations.append({
                    "obligation_id": oid,
                    "reason": "no_constraint_bound_to_obligation",
                })
                continue
            any_excludes = False
            for combo in combos:
                vals = dict(ext_vals)
                for sid, v in zip(decision_ids, combo):
                    vals[sid] = v
                if not all(_eval_ast(c["expr"], vals, env) for c in bound):
                    any_excludes = True
                    break
            if not any_excludes:
                vacuous_obligations.append({
                    "obligation_id": oid,
                    "constraint_ids": [c.get("id") for c in bound],
                    "reason": "tautological_or_weakened_constraint_excludes_zero_domain_assignments",
                })

    breached_assertions: list[dict[str, Any]] = []
    checked_assertions = 0
    verify_vals = {**ext_vals, **best_assign}
    for spec in (obligation_assertions or []):
        if not isinstance(spec, dict):
            continue
        oid = str(spec.get("obligation_id") or "").strip()
        if not oid:
            continue
        checked_assertions += 1
        passed = True
        detail = ""
        if "expr" in spec:
            passed = bool(_eval_ast(spec["expr"], verify_vals, env))
            detail = "independent_expr_false"
        elif "var_id" in spec:
            vid = str(spec["var_id"])
            actual = verify_vals.get(vid)
            if actual is None:
                passed = False
                detail = f"missing_var:{vid}"
            else:
                if "equals" in spec and actual != spec["equals"]:
                    passed = False
                    detail = f"{vid}={actual} != required {spec['equals']}"
                if "min_value" in spec and actual < spec["min_value"]:
                    passed = False
                    detail = f"{vid}={actual} < min_value {spec['min_value']}"
                if "max_value" in spec and actual > spec["max_value"]:
                    passed = False
                    detail = f"{vid}={actual} > max_value {spec['max_value']}"
        if not passed:
            breached_assertions.append({
                "obligation_id": oid,
                "detail": detail or "independent_obligation_assertion_failed",
                "description": str(spec.get("description") or ""),
            })

    faithful = (not vacuous_obligations) and (not breached_assertions)
    return {
        "faithful": faithful,
        "checked_required_obligations": sorted(req_set),
        "checked_external_assertions": checked_assertions,
        "vacuous_obligations": vacuous_obligations,
        "breached_obligations": breached_assertions,
        "vacuity_check_performed": bool(req_set and combos and len(combos) >= 2),
    }


def solve_shadow_model(
    model: dict[str, Any],
    evidence: dict[str, dict[str, Any]],
    *,
    required_obligations: list[str] | None = None,
    required_evidence_refs: list[str] | None = None,
    obligation_assertions: list[dict[str, Any]] | None = None,
    bd_reference: dict[str, Any] | None = None,
    total_node_budget: int = 100_000,
    audit_reserve_nodes: int = 2_000,
    requested_search_nodes: int = 98_000,
) -> dict[str, Any]:
    """Validate and solve a DMM Shadow model, emitting a 5-separated-status receipt."""
    req_obs = list(required_obligations or [])
    req_ev = list(required_evidence_refs or [])
    budget_info = clamp_search_budget(total_node_budget, audit_reserve_nodes, requested_search_nodes)
    search_cap = budget_info["allowed_search_nodes"]

    base_hashes = {
        "model_sha256": canonical_sha256(model),
        "evidence_sha256": canonical_sha256(evidence),
        "required_obligations_sha256": canonical_sha256({"obligations": req_obs, "evidence_refs": req_ev}),
    }

    def _emit(
        *,
        evidence_status: str,
        model_status: str,
        solver_status: str,
        audit_status: str = "NOT_RUN",
        release_status: str = "SHADOW_BLOCKED",
        assignment: dict[str, int] | None = None,
        objectives: list[int] | None = None,
        diagnostics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "maturity": "EXPERIMENTAL",
            "shadow_only": True,
            "publishable_production": False,
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bd_reference": bd_reference,
            "input_hashes": base_hashes,
            "budget": budget_info,
            "statuses": {
                "evidence_status": evidence_status,
                "model_status": model_status,
                "solver_status": solver_status,
                "audit_status": audit_status,
                "release_status": release_status,
            },
            "assignment": assignment,
            "objectives": objectives,
            "diagnostics": diagnostics or {},
        }
        receipt["receipt_sha256"] = canonical_sha256(receipt)
        return receipt

    # Step 1: Independent BD Evidence Obligation Gate (OUTSIDE candidate Model IR!)
    indep_ev = check_independent_bd_obligations(evidence, req_ev)
    if indep_ev["evidence_status"] != "READY":
        return _emit(
            evidence_status=indep_ev["evidence_status"],
            model_status="NOT_ASSESSED",
            solver_status="NOT_RUN",
            release_status="SHADOW_BLOCKED",
            diagnostics={"independent_obligation_gate": indep_ev},
        )

    # Step 2: Static Model IR validation + AST freezing + unit/role check
    try:
        frozen, env, ext_vals, decisions = validate_model(model, evidence, req_obs)
    except UnsupportedFeatureError as exc:
        return _emit(
            evidence_status="READY",
            model_status="UNSUPPORTED",
            solver_status="NOT_RUN",
            diagnostics={"error": str(exc)},
        )
    except NeedsEvidenceError as exc:
        return _emit(
            evidence_status=exc.evidence_status,
            model_status="VALID",
            solver_status="NOT_RUN",
            diagnostics={"missing_refs": exc.missing_refs, "error": str(exc)},
        )
    except ModelInvalidError as exc:
        return _emit(
            evidence_status="READY",
            model_status="MODEL_INVALID",
            solver_status="NOT_RUN",
            diagnostics={"error": str(exc)},
        )

    # Step 3: Exact finite enumeration under hard search_cap (budget exhaustion -> UNKNOWN, NEVER INFEASIBLE)
    decision_ids = [d["id"] for d in decisions]
    domains = [d["domain"] for d in decisions]
    space_size = prod(len(dom) for dom in domains) if domains else 1
    if space_size > search_cap:
        return _emit(
            evidence_status="READY",
            model_status="VALID",
            solver_status="UNKNOWN",
            diagnostics={
                "stop_reason": "node_budget",
                "search_space_size": space_size,
                "allowed_search_nodes": search_cap,
            },
        )

    constraints = frozen.get("constraints") or []
    objectives = frozen.get("objectives") or []
    feasible_assignments: list[tuple[dict[str, int], list[int], tuple[int, ...]]] = []

    examined = 0
    for combo in itertools.product(*domains) if domains else [()]:
        examined += 1
        vals = dict(ext_vals)
        for sid, v in zip(decision_ids, combo):
            vals[sid] = v
        if all(_eval_ast(c["expr"], vals, env) for c in constraints):
            raw_objs = [_eval_ast(o["expr"], vals, env) for o in objectives]
            key = tuple(v if o["sense"] == "max" else -v for v, o in zip(raw_objs, objectives))
            feasible_assignments.append(({sid: v for sid, v in zip(decision_ids, combo)}, raw_objs, key))

    if not feasible_assignments:
        mus = _extract_minimal_conflict(frozen, env, ext_vals, decision_ids, domains)
        return _emit(
            evidence_status="READY",
            model_status="VALID",
            solver_status="INFEASIBLE",
            release_status="SHADOW_BLOCKED",
            diagnostics={"examined": examined, "minimal_conflict_constraints": mus},
        )

    best_key = max(item[2] for item in feasible_assignments)
    optimal = [item for item in feasible_assignments if item[2] == best_key]
    best_assign, best_objs, _ = optimal[0]

    # Independent re-evaluation of incumbent on frozen AST
    verify_vals = {**ext_vals, **best_assign}
    incumbent_ok = all(_eval_ast(c["expr"], verify_vals, env) for c in constraints)
    if not incumbent_ok:
        return _emit(
            evidence_status="READY",
            model_status="MODEL_INVALID",
            solver_status="UNKNOWN",
            diagnostics={"error": "incumbent_failed_original_ast_verification"},
        )

    # Independent post-solve obligation faithfulness verification (catches weakened/vacuous obligations!)
    obl_check = verify_obligation_faithfulness(
        frozen,
        env,
        ext_vals,
        decision_ids,
        domains,
        best_assign,
        required_obligations=req_obs,
        obligation_assertions=obligation_assertions,
    )
    if not obl_check["faithful"]:
        return _emit(
            evidence_status="READY",
            model_status="OBLIGATION_WEAKENED_OR_BREACHED",
            solver_status="OPTIMAL",
            audit_status="OBLIGATION_CHECK_FAILED",
            release_status="SHADOW_BLOCKED",
            assignment=best_assign,
            objectives=best_objs,
            diagnostics={
                "examined": examined,
                "feasible_count": len(feasible_assignments),
                "optimal_ties": len(optimal),
                "incumbent_verified": True,
                "obligation_faithfulness": obl_check,
            },
        )

    return _emit(
        evidence_status="READY",
        model_status="VALID",
        solver_status="OPTIMAL",
        audit_status="OBLIGATION_CHECK_PASSED" if (req_obs or obligation_assertions) else "NOT_RUN",
        release_status="SHADOW_CONDITIONAL",
        assignment=best_assign,
        objectives=best_objs,
        diagnostics={
            "examined": examined,
            "feasible_count": len(feasible_assignments),
            "optimal_ties": len(optimal),
            "incumbent_verified": True,
            "obligation_faithfulness": obl_check,
        },
    )


def _is_feasible_subset(
    constraints: list[dict[str, Any]],
    env: dict[str, dict[str, Any]],
    ext_vals: dict[str, int],
    decision_ids: list[str],
    domains: list[list[int]],
) -> bool:
    for combo in itertools.product(*domains) if domains else [()]:
        vals = dict(ext_vals)
        for sid, v in zip(decision_ids, combo):
            vals[sid] = v
        if all(_eval_ast(c["expr"], vals, env) for c in constraints):
            return True
    return False


def _extract_minimal_conflict(
    frozen: dict[str, Any],
    env: dict[str, dict[str, Any]],
    ext_vals: dict[str, int],
    decision_ids: list[str],
    domains: list[list[int]],
) -> list[str]:
    """Inclusion-minimal unsatisfiable constraint set (MUS) via exact deletion."""
    active = list(frozen.get("constraints") or [])
    for c in list(active):
        candidate = [x for x in active if x["id"] != c["id"]]
        if not _is_feasible_subset(candidate, env, ext_vals, decision_ids, domains):
            active = candidate
    return [c["id"] for c in active]


def audit_model_finite_scope(
    candidate_model: dict[str, Any],
    contexts: list[dict[str, dict[str, Any]]],
    *,
    required_obligations: list[str],
    reference_feasible: Callable[[dict[str, int], dict[str, dict[str, Any]]], bool],
    reference_objective: Callable[[dict[str, int], dict[str, dict[str, Any]]], tuple[int, ...]] | None = None,
    reference_domains: dict[str, list[int]] | None = None,
) -> dict[str, Any]:
    """Bidirectional finite-scope Model Audit (P05) with vacuity & objective-order checks."""
    false_admissions: list[dict[str, Any]] = []
    false_rejections: list[dict[str, Any]] = []
    rank_inversions = 0
    opt_set_disagreements = 0
    feasible_contexts = 0

    for ctx_idx, ev in enumerate(contexts):
        try:
            frozen, env, ext_vals, decisions = validate_model(candidate_model, ev, required_obligations)
        except (ModelInvalidError, UnsupportedFeatureError, NeedsEvidenceError) as exc:
            return {
                "audit_status": "FAIL_STATIC_OR_EVIDENCE",
                "error": str(exc),
                "context_index": ctx_idx,
            }

        dec_ids = [d["id"] for d in decisions]
        cand_doms = {d["id"]: list(d["domain"]) for d in decisions}
        union_doms = []
        for sid in dec_ids:
            vals = set(cand_doms[sid])
            if reference_domains and sid in reference_domains:
                vals |= set(reference_domains[sid])
            union_doms.append(sorted(vals))

        cand_feas: list[dict[str, int]] = []
        ref_feas: list[dict[str, int]] = []
        constraints = frozen.get("constraints") or []
        objectives = frozen.get("objectives") or []

        for combo in itertools.product(*union_doms):
            assign = {sid: v for sid, v in zip(dec_ids, combo)}
            in_cand_dom = all(assign[sid] in cand_doms[sid] for sid in dec_ids)
            in_ref_dom = all(
                assign[sid] in (reference_domains[sid] if reference_domains and sid in reference_domains else cand_doms[sid])
                for sid in dec_ids
            )
            c_ok = in_cand_dom and all(_eval_ast(c["expr"], {**ext_vals, **assign}, env) for c in constraints)
            r_ok = in_ref_dom and bool(reference_feasible(assign, ev))
            if c_ok:
                cand_feas.append(assign)
            if r_ok:
                ref_feas.append(assign)
            if c_ok and not r_ok:
                false_admissions.append({"context_index": ctx_idx, "assignment": assign})
            elif r_ok and not c_ok:
                false_rejections.append({"context_index": ctx_idx, "assignment": assign})

        if ref_feas or cand_feas:
            feasible_contexts += 1

        if reference_objective is not None and cand_feas and ref_feas:
            def _cand_key(a: dict[str, int]) -> tuple[int, ...]:
                vals = {**ext_vals, **a}
                return tuple(
                    _eval_ast(o["expr"], vals, env) if o["sense"] == "max" else -_eval_ast(o["expr"], vals, env)
                    for o in objectives
                )

            shared = [a for a in cand_feas if a in ref_feas]
            for i in range(len(shared)):
                for j in range(i + 1, len(shared)):
                    ck_i, ck_j = _cand_key(shared[i]), _cand_key(shared[j])
                    rk_i, rk_j = reference_objective(shared[i], ev), reference_objective(shared[j], ev)
                    sgn_c = (ck_i > ck_j) - (ck_i < ck_j)
                    sgn_r = (rk_i > rk_j) - (rk_i < rk_j)
                    if sgn_c != sgn_r:
                        rank_inversions += 1

            c_best = max(_cand_key(a) for a in cand_feas)
            r_best = max(reference_objective(a, ev) for a in ref_feas)
            c_opt = {tuple(sorted(a.items())) for a in cand_feas if _cand_key(a) == c_best}
            r_opt = {tuple(sorted(a.items())) for a in ref_feas if reference_objective(a, ev) == r_best}
            if c_opt != r_opt:
                opt_set_disagreements += 1

    if feasible_contexts == 0:
        status = "VACUOUS_SCOPE"
    elif false_admissions or false_rejections or rank_inversions > 0 or opt_set_disagreements > 0:
        status = "FAIL_COUNTEREXAMPLE"
    else:
        status = "PASS_FINITE_SCOPE"

    return {
        "audit_status": status,
        "contexts_checked": len(contexts),
        "feasible_contexts": feasible_contexts,
        "false_admissions_count": len(false_admissions),
        "false_rejections_count": len(false_rejections),
        "rank_inversions": rank_inversions,
        "optimal_set_disagreements": opt_set_disagreements,
        "sample_false_admission": false_admissions[0] if false_admissions else None,
        "sample_false_rejection": false_rejections[0] if false_rejections else None,
    }


def analyze_affine_threshold(
    *,
    option_a: dict[str, Any],
    option_b: dict[str, Any],
    unknown_name: str,
    interval: tuple[int | float, int | float] | None = None,
    sense: str = "min",
) -> dict[str, Any]:
    """Pure-stdlib exact rational break-even threshold & decision-relevance analyzer.

    Evaluates Option A = a0 + a1 * x vs Option B = b0 + b1 * x over exact Fractions
    (no SymPy/SciPy required) without inventing probabilities over unknown `x`.
    """
    a0, a1 = Fraction(str(option_a["intercept"])), Fraction(str(option_a["slope"]))
    b0, b1 = Fraction(str(option_b["intercept"])), Fraction(str(option_b["slope"]))
    # diff(x) = A(x) - B(x) = d0 + d1 * x
    d0 = a0 - b0
    d1 = a1 - b1

    threshold: Fraction | None = None
    if d1 != 0:
        threshold = -d0 / d1

    result: dict[str, Any] = {
        "capability": "analyze.affine_threshold",
        "unknown_variable": unknown_name,
        "sense": sense,
        "delta_expression": f"({d0}) + ({d1}) * {unknown_name}",
        "break_even_exact": str(threshold) if threshold is not None else None,
        "break_even_float": round(float(threshold), 6) if threshold is not None else None,
        "probability_model": None,
    }

    if interval is not None:
        lo, hi = Fraction(str(interval[0])), Fraction(str(interval[1]))
        if lo > hi:
            raise ValueError("interval lower bound cannot exceed upper bound")
        d_lo = d0 + d1 * lo
        d_hi = d0 + d1 * hi
        min_d, max_d = min(d_lo, d_hi), max(d_lo, d_hi)
        result["delta_interval_exact"] = [str(min_d), str(max_d)]
        result["delta_interval_float"] = [round(float(min_d), 6), round(float(max_d), 6)]
        # Strict sign-change definition: flipping requires A-B to take BOTH strictly positive and
        # strictly negative values inside the interval; identical options or endpoint-only ties do NOT flip!
        if d0 == 0 and d1 == 0:
            winner = "IDENTICAL_INDIFFERENT"
            flips = False
        elif min_d < 0 and max_d > 0:
            winner = "DECISION_FLIP_INSIDE_INTERVAL"
            flips = True
        elif sense == "min":
            # A better iff A - B < 0
            if max_d < 0:
                winner = "COMMON_OPTIMUM_A"
                flips = False
            elif min_d > 0:
                winner = "COMMON_OPTIMUM_B"
                flips = False
            elif max_d == 0 and min_d < 0:
                winner = "BOUNDARY_TIE_ONLY_A"
                flips = False
            elif min_d == 0 and max_d > 0:
                winner = "BOUNDARY_TIE_ONLY_B"
                flips = False
            else:
                winner = "IDENTICAL_INDIFFERENT"
                flips = False
        else:
            # max: A better iff A - B > 0
            if min_d > 0:
                winner = "COMMON_OPTIMUM_A"
                flips = False
            elif max_d < 0:
                winner = "COMMON_OPTIMUM_B"
                flips = False
            elif min_d == 0 and max_d > 0:
                winner = "BOUNDARY_TIE_ONLY_A"
                flips = False
            elif max_d == 0 and min_d < 0:
                winner = "BOUNDARY_TIE_ONLY_B"
                flips = False
            else:
                winner = "IDENTICAL_INDIFFERENT"
                flips = False
        result["decision_relevance"] = winner
        result["flips_decision"] = flips

    return result


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("solve", help="Validate and solve a DMM Shadow Model IR JSON bundle")
    s.add_argument("--input", type=Path, required=True)
    s.add_argument("--output", type=Path, default=None)

    at = sub.add_parser(
        "affine-threshold",
        help="Compute exact rational break-even threshold and decision-flip interval for two affine options",
    )
    at.add_argument("--input", type=Path, required=True)
    at.add_argument("--output", type=Path, default=None)

    args = p.parse_args(argv)
    if args.cmd == "solve":
        bundle = json.loads(args.input.read_text(encoding="utf-8-sig"))
        receipt = solve_shadow_model(
            bundle["model"],
            bundle["evidence"],
            required_obligations=bundle.get("required_obligations"),
            required_evidence_refs=bundle.get("required_evidence_refs"),
            obligation_assertions=bundle.get("obligation_assertions"),
            bd_reference=bundle.get("bd_reference"),
            total_node_budget=int(bundle.get("total_node_budget", 100_000)),
            audit_reserve_nodes=int(bundle.get("audit_reserve_nodes", 2_000)),
            requested_search_nodes=int(bundle.get("requested_search_nodes", 98_000)),
        )
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0 if receipt["statuses"]["release_status"] != "SHADOW_BLOCKED" else 1
    if args.cmd == "affine-threshold":
        spec = json.loads(args.input.read_text(encoding="utf-8-sig"))
        interval_raw = spec.get("interval")
        interval_pair = (interval_raw[0], interval_raw[1]) if isinstance(interval_raw, list) and len(interval_raw) == 2 else None
        out = analyze_affine_threshold(
            unknown_name=str(spec["unknown_name"]),
            option_a=spec["option_a"],
            option_b=spec["option_b"],
            interval=interval_pair,
            sense=str(spec.get("sense", "min")),
        )
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    raise ValueError(args.cmd)


if __name__ == "__main__":
    raise SystemExit(main())
