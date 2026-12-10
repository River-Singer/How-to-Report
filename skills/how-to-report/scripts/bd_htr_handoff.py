#!/usr/bin/env python3
"""Versioned BD-HTR Handoff Contract (`htr.bd-htr-handoff.v1`, Pure Python Stdlib).

Architecture invariants:
1. BD Run (`run.json`, `semantic.nodes`, `proof_obligation`, `open_fork`) remains the
   single authoritative source of business facts and inquiry state. This module NEVER
   creates a second business fact store.
2. `missing_evidence_fields` emitted by HTR `evaluate_asset_gates()` are clues for BD,
   NEVER an automatic user-question list. Every missing field must be triaged by BD into
   one of four explicit dispositions:
   - `irrelevant_to_decision`
   - `self_verifiable_from_sources`
   - `decision_flipping_ask` (requires non-empty `decision_flip` or mandatory obligation;
     capped at 3 user questions per round)
   - `open_fork_conditional` (passes conditional branch + minimal checklist back to HTR)
3. Every handoff pins BD's exact `run_record_sha256` and `inputs_sha256`; any BD evidence
   revision or retraction marks downstream HTR/DMM outputs `STALE_REQUIRES_RECOMPILE`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any


HANDOFF_SCHEMA = "htr.bd-htr-handoff.v1"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
VALID_DISPOSITIONS = frozenset({
    "irrelevant_to_decision",
    "self_verifiable_from_sources",
    "decision_flipping_ask",
    "open_fork_conditional",
})
MAX_USER_QUESTIONS_PER_ROUND = 3


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_htr_signal_packet(
    route_result: dict[str, Any],
    *,
    audience_context: dict[str, Any] | None = None,
    pending_math_variables: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Extract structured HTR gate/constraint/unknown signals for BD triage."""
    if not isinstance(route_result, dict):
        raise ValueError("route_result must be a JSON object")
    sc = route_result.get("semantic_compiler") or {}
    prim = route_result.get("primary_recommendation") or {}

    blocked = list(sc.get("blocked_candidates") or [])
    not_assessable = list(sc.get("not_assessable_summary") or [])
    missing_fields: list[str] = []
    for item in not_assessable:
        for mf in item.get("missing_evidence_fields") or []:
            if isinstance(mf, str) and mf not in missing_fields:
                missing_fields.append(mf)

    warnings = list(prim.get("policy_warnings") or [])
    aud_ctx = audience_context if isinstance(audience_context, dict) else sc.get("audience_context")
    obligations: list[str] = []
    aud_unknowns: list[str] = []
    topic_gaps: list[dict[str, Any]] = []
    if isinstance(aud_ctx, dict):
        obligations = [str(x) for x in (aud_ctx.get("mandatory_obligations") or []) if str(x).strip()]
        aud_unknowns = [str(x) for x in (aud_ctx.get("unknowns") or []) if str(x).strip()]
        # Multi-stakeholder Pareto union if raw stakeholders[] passed directly
        for sh in (aud_ctx.get("stakeholders") or []):
            if isinstance(sh, dict):
                for ob in (sh.get("mandatory_obligations") or []):
                    ob_s = str(ob).strip()
                    if ob_s and ob_s not in obligations:
                        obligations.append(ob_s)
        for tg in (aud_ctx.get("topic_knowledge_gaps") or []):
            if isinstance(tg, dict) and tg.get("needs_background_context"):
                topic_gaps.append({
                    "topic": tg.get("topic"),
                    "domain": tg.get("domain"),
                    "gap": tg.get("gap"),
                })

    return {
        "schema_version": "htr.gate-signals.v1",
        "intent": route_result.get("intent", ""),
        "primary_candidate": prim.get("target"),
        "blocked_candidates": blocked,
        "warning_rules": warnings,
        "not_assessable_targets": not_assessable,
        "missing_evidence_fields": missing_fields,
        "audience_mandatory_obligations": obligations,
        "audience_unknowns": aud_unknowns,
        "audience_topic_knowledge_gaps": topic_gaps,
        "pending_math_variables": list(pending_math_variables or []),
        "triage_rule": "missing_evidence_fields are clues only; BD decides whether to ignore, self-verify, ask (with decision_flip), or emit open_fork",
    }


def _validate_sha64(value: Any, label: str) -> None:
    if not isinstance(value, str) or not HEX64_RE.match(value):
        raise ValueError(f"{label} must be a 64-hex lowercase SHA-256")


def _immutable_handoff_payload(handoff: dict[str, Any]) -> dict[str, Any]:
    """Canonical immutable business payload hashed by `handoff_sha256`."""
    return {
        "schema_version": handoff.get("schema_version"),
        "authority_boundary": handoff.get("authority_boundary"),
        "created_utc": handoff.get("created_utc"),
        "bd_reference": handoff.get("bd_reference"),
        "htr_signals": handoff.get("htr_signals"),
        "bd_triage_decisions": handoff.get("bd_triage_decisions"),
        "open_forks": handoff.get("open_forks"),
        "proof_obligations": handoff.get("proof_obligations"),
    }


def create_handoff(
    bd_snapshot_summary: dict[str, Any],
    htr_signals: dict[str, Any],
    bd_triage_decisions: list[dict[str, Any]],
    *,
    contradiction_frame_ref: str | None = None,
    open_forks: list[dict[str, Any]] | None = None,
    proof_obligations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create and validate a version-pinned BD-HTR handoff record."""
    if not isinstance(bd_snapshot_summary, dict):
        raise ValueError("bd_snapshot_summary must be an object")
    run_id = str(bd_snapshot_summary.get("run_id") or "").strip()
    if not run_id:
        raise ValueError("bd_snapshot_summary.run_id must be non-empty")
    run_sha = bd_snapshot_summary.get("run_record_sha256")
    inputs_sha = bd_snapshot_summary.get("inputs_sha256")
    _validate_sha64(run_sha, "bd_snapshot_summary.run_record_sha256")
    _validate_sha64(inputs_sha, "bd_snapshot_summary.inputs_sha256")

    body = {
        "schema_version": HANDOFF_SCHEMA,
        "authority_boundary": "bd_single_source_of_truth",
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bd_reference": {
            "run_id": run_id,
            "run_record_sha256": run_sha,
            "inputs_sha256": inputs_sha,
            "work_status": bd_snapshot_summary.get("work_status", "unknown"),
            "contradiction_frame_ref": contradiction_frame_ref,
        },
        "htr_signals": htr_signals,
        "bd_triage_decisions": bd_triage_decisions,
        "open_forks": list(open_forks or []),
        "proof_obligations": list(proof_obligations or []),
    }
    errors = validate_handoff(body)
    if errors:
        raise ValueError("Invalid BD-HTR handoff: " + "; ".join(errors))
    body["handoff_sha256"] = canonical_sha256(_immutable_handoff_payload(body))
    return body


def validate_handoff(handoff: dict[str, Any]) -> list[str]:
    """Validate structural, authority, and anti-blind-questioning invariants."""
    errors: list[str] = []
    if not isinstance(handoff, dict):
        return ["handoff must be a JSON object"]
    if handoff.get("schema_version") != HANDOFF_SCHEMA:
        errors.append(f"schema_version must be {HANDOFF_SCHEMA!r}")
    if handoff.get("authority_boundary") != "bd_single_source_of_truth":
        errors.append("authority_boundary must be 'bd_single_source_of_truth'")

    bd_ref = handoff.get("bd_reference")
    if not isinstance(bd_ref, dict):
        errors.append("missing bd_reference")
    else:
        if not isinstance(bd_ref.get("run_id"), str) or not bd_ref["run_id"].strip():
            errors.append("bd_reference.run_id must be non-empty")
        for k in ("run_record_sha256", "inputs_sha256"):
            v = bd_ref.get(k)
            if not isinstance(v, str) or not HEX64_RE.match(v):
                errors.append(f"bd_reference.{k} must be 64-hex SHA-256")

    signals = handoff.get("htr_signals")
    if not isinstance(signals, dict):
        errors.append("missing htr_signals")
        missing_fields: list[str] = []
    else:
        missing_fields = [str(f) for f in (signals.get("missing_evidence_fields") or [])]

    decisions = handoff.get("bd_triage_decisions")
    if not isinstance(decisions, list):
        errors.append("bd_triage_decisions must be a list")
        decisions = []

    triaged_fields: set[str] = set()
    user_ask_count = 0
    for idx, dec in enumerate(decisions):
        if not isinstance(dec, dict):
            errors.append(f"bd_triage_decisions[{idx}] must be object")
            continue
        field = str(dec.get("field") or "").strip()
        if not field:
            errors.append(f"bd_triage_decisions[{idx}].field must be non-empty")
        else:
            triaged_fields.add(field)
        disp = dec.get("disposition")
        if disp not in VALID_DISPOSITIONS:
            errors.append(f"bd_triage_decisions[{idx}] ({field}): invalid disposition {disp!r}")
            continue

        if disp == "decision_flipping_ask":
            user_ask_count += 1
            flip = dec.get("decision_flip")
            mandatory_ref = dec.get("mandatory_obligation_ref")
            branch_a = str(flip.get("if_A_then") or "").strip() if isinstance(flip, dict) else ""
            branch_b = str(flip.get("if_B_then") or "").strip() if isinstance(flip, dict) else ""
            has_valid_flip = bool(branch_a) and bool(branch_b) and (branch_a.casefold() != branch_b.casefold())
            if isinstance(flip, dict) and branch_a and branch_b and branch_a.casefold() == branch_b.casefold():
                errors.append(
                    f"bd_triage_decisions[{idx}] ({field}): degenerate decision_flip where if_A_then and if_B_then yield the same decision"
                )
            has_mandatory = isinstance(mandatory_ref, str) and bool(mandatory_ref.strip())
            if not has_valid_flip and not has_mandatory:
                errors.append(
                    f"bd_triage_decisions[{idx}] ({field}): decision_flipping_ask requires distinct non-empty "
                    "decision_flip {{if_A_then, if_B_then}} or mandatory_obligation_ref (never auto-ask on missing field alone)"
                )
            if not str(dec.get("question") or "").strip():
                errors.append(f"bd_triage_decisions[{idx}] ({field}): decision_flipping_ask requires concrete question text")

        if disp == "open_fork_conditional":
            cond = dec.get("conditional_branches")
            checklist = dec.get("minimal_evidence_checklist")
            if not isinstance(cond, list) or len(cond) < 2:
                errors.append(f"bd_triage_decisions[{idx}] ({field}): open_fork_conditional requires >=2 conditional_branches")
            else:
                norm_branches = {json.dumps(b, ensure_ascii=False, sort_keys=True).casefold() for b in cond}
                if len(norm_branches) < 2:
                    errors.append(
                        f"bd_triage_decisions[{idx}] ({field}): open_fork_conditional has identical degenerate branches"
                    )
            if not isinstance(checklist, list) or not checklist:
                errors.append(f"bd_triage_decisions[{idx}] ({field}): open_fork_conditional requires non-empty minimal_evidence_checklist")

        if disp == "self_verifiable_from_sources":
            if not str(dec.get("source_locator_plan") or "").strip():
                errors.append(f"bd_triage_decisions[{idx}] ({field}): self_verifiable_from_sources requires source_locator_plan")

        if disp == "irrelevant_to_decision":
            if not str(dec.get("rationale") or "").strip():
                errors.append(f"bd_triage_decisions[{idx}] ({field}): irrelevant_to_decision requires rationale")

    if user_ask_count > MAX_USER_QUESTIONS_PER_ROUND:
        errors.append(
            f"decision_flipping_ask count ({user_ask_count}) exceeds BD per-round cap ({MAX_USER_QUESTIONS_PER_ROUND})"
        )

    for mf in missing_fields:
        if mf not in triaged_fields:
            errors.append(f"missing_evidence_field {mf!r} was not triaged by BD")

    # Verify cryptographic content integrity whenever handoff_sha256 is sealed
    declared_sha = handoff.get("handoff_sha256")
    if declared_sha is not None:
        if not isinstance(declared_sha, str) or not HEX64_RE.match(declared_sha):
            errors.append("handoff_sha256 must be a 64-hex lowercase SHA-256")
        else:
            actual_sha = canonical_sha256(_immutable_handoff_payload(handoff))
            if actual_sha != declared_sha:
                errors.append(
                    f"handoff_sha256 integrity mismatch: sealed content was modified (expected {declared_sha[:12]}..., got {actual_sha[:12]}...)"
                )

    return errors


def check_handoff_freshness(
    handoff: dict[str, Any],
    current_bd_snapshot_summary: dict[str, Any],
    *,
    retracted_evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Check whether a handoff still matches the current BD Run revision AND has intact sealed content."""
    bd_ref = handoff.get("bd_reference") or {}
    reasons: list[str] = []
    content_intact = True

    declared_sha = handoff.get("handoff_sha256")
    if declared_sha is not None:
        actual_sha = canonical_sha256(_immutable_handoff_payload(handoff))
        if actual_sha != declared_sha:
            content_intact = False
            reasons.append("handoff_content_tampered_sha256_mismatch")

    if str(current_bd_snapshot_summary.get("run_id") or "") != str(bd_ref.get("run_id") or ""):
        reasons.append("run_id_mismatch")
    if current_bd_snapshot_summary.get("run_record_sha256") != bd_ref.get("run_record_sha256"):
        reasons.append("bd_run_record_sha256_changed")
    if current_bd_snapshot_summary.get("inputs_sha256") != bd_ref.get("inputs_sha256"):
        reasons.append("bd_inputs_sha256_changed")

    retracted = set(retracted_evidence_ids or [])
    if retracted:
        obligations = handoff.get("proof_obligations") or []
        referenced_ev: set[str] = set()
        for ob in obligations:
            if isinstance(ob, dict):
                for ev_id in ob.get("evidence_refs") or []:
                    referenced_ev.add(str(ev_id))
        hit = sorted(retracted & referenced_ev) if referenced_ev else sorted(retracted)
        if hit:
            reasons.append(f"evidence_retracted:{','.join(hit)}")

    if not content_intact:
        f_status = "TAMPERED_REQUIRES_RECOMPILE"
    elif reasons:
        f_status = "STALE_REQUIRES_RECOMPILE"
    else:
        f_status = "FRESH"

    return {
        "valid": not reasons,
        "freshness_status": f_status,
        "content_integrity_status": "INTACT" if content_intact else "TAMPERED_OR_MODIFIED",
        "stale_reasons": reasons,
        "pinned_run_sha256": bd_ref.get("run_record_sha256"),
        "current_run_sha256": current_bd_snapshot_summary.get("run_record_sha256"),
    }


def render_missing_input_brief(handoff: dict[str, Any]) -> dict[str, Any]:
    """Render a deterministic 4-bucket missing-input brief from a validated BD-HTR handoff."""
    decisions = handoff.get("bd_triage_decisions") or []
    blocking_asks: list[dict[str, Any]] = []
    self_verifiable: list[dict[str, Any]] = []
    conditional_forks: list[dict[str, Any]] = []
    ignored: list[dict[str, Any]] = []

    for dec in decisions:
        if not isinstance(dec, dict):
            continue
        disp = dec.get("disposition")
        field = str(dec.get("field") or "")
        if disp == "decision_flipping_ask":
            blocking_asks.append({
                "field": field,
                "question": dec.get("question"),
                "decision_flip": dec.get("decision_flip"),
                "mandatory_obligation_ref": dec.get("mandatory_obligation_ref"),
            })
        elif disp == "self_verifiable_from_sources":
            self_verifiable.append({
                "field": field,
                "source_locator_plan": dec.get("source_locator_plan"),
            })
        elif disp == "open_fork_conditional":
            conditional_forks.append({
                "field": field,
                "conditional_branches": list(dec.get("conditional_branches") or []),
                "minimal_evidence_checklist": list(dec.get("minimal_evidence_checklist") or []),
            })
        elif disp == "irrelevant_to_decision":
            ignored.append({
                "field": field,
                "rationale": dec.get("rationale"),
            })

    if blocking_asks:
        delivery_mode = "ask_before_drafting"
    elif conditional_forks:
        delivery_mode = "proceed_conditionally"
    else:
        delivery_mode = "proceed"

    return {
        "schema_version": "htr.missing-input-brief.v1",
        "delivery_mode": delivery_mode,
        "ready_to_draft_without_asking": not blocking_asks,
        "blocking_user_asks": blocking_asks,
        "self_verifiable_tasks": self_verifiable,
        "conditional_open_forks": conditional_forks,
        "ignored_non_blocking": ignored,
    }


def _load_bd_summary_from_run(run_dir: Path) -> dict[str, Any]:
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    from discovery_state import Snapshot
    snap = Snapshot(run_dir)
    summary = snap.summary()
    return {
        "run_id": summary["run_id"],
        "work_status": summary.get("work_status", "unknown"),
        "run_record_sha256": summary["run_record_sha256"],
        "inputs_sha256": summary["inputs_sha256"],
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    es = sub.add_parser("extract-signals", help="Extract htr.gate-signals.v1 from report_engine.py route JSON")
    es.add_argument("--route-json", type=Path, required=True)
    es.add_argument("--audience-context", type=Path, default=None)
    es.add_argument("--pending-math", type=Path, default=None)
    es.add_argument("--output", type=Path, default=None)

    cr = sub.add_parser("create", help="Create, validate, and hash-pin a BD-HTR handoff with missing_input_brief")
    cr.add_argument("--signals", type=Path, required=True)
    cr.add_argument("--triage", type=Path, required=True)
    bd_src = cr.add_mutually_exclusive_group(required=True)
    bd_src.add_argument("--bd-summary", type=Path, default=None)
    bd_src.add_argument("--run", type=Path, default=None, help="Read BD summary directly from a BD Run directory")
    cr.add_argument("--contradiction-frame-ref", default=None)
    cr.add_argument("--open-forks", type=Path, default=None)
    cr.add_argument("--proof-obligations", type=Path, default=None)
    cr.add_argument("--output", type=Path, default=None)

    v = sub.add_parser("validate", help="Validate a bd-htr-handoff.v1 JSON file")
    v.add_argument("--input", type=Path, required=True)

    f = sub.add_parser("check-freshness", help="Verify handoff against current BD snapshot summary JSON or --run")
    f.add_argument("--handoff", type=Path, required=True)
    f_src = f.add_mutually_exclusive_group(required=True)
    f_src.add_argument("--bd-summary", type=Path, default=None)
    f_src.add_argument("--run", type=Path, default=None)
    f.add_argument("--retracted", action="append", default=[])

    args = p.parse_args(argv)
    if args.cmd == "extract-signals":
        route_res = json.loads(args.route_json.read_text(encoding="utf-8-sig"))
        aud_ctx = json.loads(args.audience_context.read_text(encoding="utf-8-sig")) if args.audience_context else None
        pending = json.loads(args.pending_math.read_text(encoding="utf-8-sig")) if args.pending_math else None
        out = build_htr_signal_packet(route_res, audience_context=aud_ctx, pending_math_variables=pending)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "create":
        signals = json.loads(args.signals.read_text(encoding="utf-8-sig"))
        triage = json.loads(args.triage.read_text(encoding="utf-8-sig"))
        bd_sum = _load_bd_summary_from_run(args.run) if args.run is not None else json.loads(args.bd_summary.read_text(encoding="utf-8-sig"))
        forks = json.loads(args.open_forks.read_text(encoding="utf-8-sig")) if args.open_forks else None
        obligations = json.loads(args.proof_obligations.read_text(encoding="utf-8-sig")) if args.proof_obligations else None
        try:
            handoff = create_handoff(
                bd_sum, signals, triage,
                contradiction_frame_ref=args.contradiction_frame_ref,
                open_forks=forks,
                proof_obligations=obligations,
            )
        except ValueError as err:
            print(json.dumps({"valid": False, "error": str(err)}, ensure_ascii=False, indent=2))
            return 1
        handoff["missing_input_brief"] = render_missing_input_brief(handoff)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(handoff, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(handoff, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "validate":
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        errs = validate_handoff(data)
        out = {"valid": not errs, "errors": errs}
        if not errs:
            out["missing_input_brief"] = render_missing_input_brief(data)
    elif args.cmd == "check-freshness":
        handoff = json.loads(args.handoff.read_text(encoding="utf-8-sig"))
        bd_sum = _load_bd_summary_from_run(args.run) if args.run is not None else json.loads(args.bd_summary.read_text(encoding="utf-8-sig"))
        out = check_handoff_freshness(handoff, bd_sum, retracted_evidence_ids=args.retracted)
    else:
        raise ValueError(args.cmd)

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
