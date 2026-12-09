#!/usr/bin/env python3
"""HTR Iteration 0 Evaluation Infrastructure (Pure Python 3.10+ Stdlib).

Provides:
1. Strict stdlib parser & validator for `evaluation/deferred-work-registry.yaml`.
2. Provenance-stratified `benchmark_case` v1 validator preventing synthetic/real
   statistical mixing and `source_group` train/test leakage.
3. Unified read-only receipt/trace envelope inspector across:
   - `htr.execution-trace.v1` (`report_engine.py --trace-out`)
   - `report_calculate.py` (`calculation-receipt.json`)
   - `audit_checklist.py` (`audit-results.json`)
   - `dmm.shadow-receipt.v1` (Iteration 1 DMM Shadow Mode)
4. Failure-replay archiver converting failed `measure` / `audit` / `trace` outputs
   into `provenance.type = "runtime_failure"` benchmark cases without mutating
   existing catalogs.
5. Public-repository private-data leakage boundary check.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any


PROVENANCE_TYPES = frozenset({
    "internal_real",
    "public_real",
    "literature",
    "synthetic_control",
    "runtime_failure",
})
REAL_PROVENANCE_TYPES = frozenset({"internal_real", "public_real", "runtime_failure"})
STRATA = frozenset({
    "financial", "anomaly", "comparison", "project", "governance",
    "decision", "process", "strategy", "form", "other",
})
HUMAN_PREFERENCES = frozenset({None, "A_better", "B_better", "tie", "both_unacceptable"})
STORAGE_TIERS = frozenset({"public", "private_external"})
MATURITY_STATES = frozenset({"RESEARCH", "EXPERIMENTAL", "PRODUCTION"})
TRACKS = frozenset({"A_cognitive", "B_engine", "C_data_eval"})
SPLIT_GROUPS = frozenset({None, "train", "dev", "test", "pilot"})
BENCHMARK_SCHEMA_VERSION = "htr.benchmark-case.v1"
TRACE_SCHEMA_VERSION = "htr.execution-trace.v1"


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _parse_yaml_scalar(token: str) -> Any:
    text = token.strip()
    if text == "true":
        return True
    if text == "false":
        return False
    if text in {"null", "~"}:
        return None
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        if text[0] == '"':
            return json.loads(text)
        return text[1:-1]
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def parse_deferred_registry_yaml(text: str) -> dict[str, Any]:
    """Deterministic stdlib parser for `deferred-work-registry.yaml`."""
    data: dict[str, Any] = {"items": []}
    in_items = False
    current_top_map: str | None = None
    current_item: dict[str, Any] | None = None
    current_list_key: str | None = None

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent == 0:
            current_item = None
            current_list_key = None
            current_top_map = None
            if stripped == "items:":
                in_items = True
                continue
            if ":" not in stripped:
                raise ValueError(f"Line {lineno}: expected key: value at top level")
            key, val = stripped.split(":", 1)
            key = key.strip()
            if val.strip() == "":
                data[key] = {}
                current_top_map = key
            else:
                data[key] = _parse_yaml_scalar(val)
            in_items = False
            continue

        if current_top_map is not None and indent == 2:
            if ":" not in stripped:
                raise ValueError(f"Line {lineno}: expected key: value inside {current_top_map}")
            k, v = stripped.split(":", 1)
            data[current_top_map][k.strip()] = _parse_yaml_scalar(v)
            continue

        if not in_items:
            raise ValueError(f"Line {lineno}: unexpected indentation outside items")

        if indent == 2 and stripped.startswith("- "):
            current_item = {}
            current_list_key = None
            data["items"].append(current_item)
            rest = stripped[2:].strip()
            if rest:
                if ":" not in rest:
                    raise ValueError(f"Line {lineno}: expected key: value inside item")
                k, v = rest.split(":", 1)
                current_item[k.strip()] = _parse_yaml_scalar(v)
            continue

        if indent == 4 and current_item is not None:
            current_list_key = None
            if ":" not in stripped:
                raise ValueError(f"Line {lineno}: expected key: value inside item")
            k, v = stripped.split(":", 1)
            key = k.strip()
            if v.strip() == "":
                current_item[key] = []
                current_list_key = key
            else:
                current_item[key] = _parse_yaml_scalar(v)
            continue

        if indent == 6 and stripped.startswith("- ") and current_item is not None and current_list_key is not None:
            current_item[current_list_key].append(_parse_yaml_scalar(stripped[2:]))
            continue

        raise ValueError(f"Line {lineno}: unsupported YAML structure: {raw_line!r}")

    return data


def validate_deferred_registry(path: Path) -> dict[str, Any]:
    parsed = parse_deferred_registry_yaml(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for req_top in ("registry_version", "base_version", "base_commit", "items"):
        if req_top not in parsed:
            errors.append(f"missing top-level key {req_top!r}")
    items = parsed.get("items")
    if not isinstance(items, list) or not items:
        errors.append("items must be a non-empty list")
        items = []

    seen_ids: set[str] = set()
    by_maturity: Counter[str] = Counter()
    by_track: Counter[str] = Counter()
    startable_now: list[str] = []

    required_fields = (
        "id", "title", "track", "iteration", "maturity",
        "can_start_now", "capability_release", "unlock_conditions", "rollback_anchor",
    )
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item[{idx}] is not a mapping")
            continue
        for f in required_fields:
            if f not in item:
                errors.append(f"item[{idx}] ({item.get('id', '?')}) missing {f!r}")
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            errors.append(f"item[{idx}] invalid id")
        elif item_id in seen_ids:
            errors.append(f"duplicate registry id {item_id!r}")
        else:
            seen_ids.add(item_id)
        mat = item.get("maturity")
        if mat not in MATURITY_STATES:
            errors.append(f"item {item_id}: invalid maturity {mat!r}")
        else:
            by_maturity[mat] += 1
        trk = item.get("track")
        if trk not in TRACKS:
            errors.append(f"item {item_id}: invalid track {trk!r}")
        else:
            by_track[trk] += 1
        if type(item.get("can_start_now")) is not bool:
            errors.append(f"item {item_id}: can_start_now must be boolean")
        elif item["can_start_now"]:
            startable_now.append(str(item_id))
        conds = item.get("unlock_conditions")
        if not isinstance(conds, list) or not conds or not all(isinstance(c, str) and c.strip() for c in conds):
            errors.append(f"item {item_id}: unlock_conditions must be a non-empty string list")
        if not isinstance(item.get("rollback_anchor"), str) or not item["rollback_anchor"].strip():
            errors.append(f"item {item_id}: rollback_anchor must be a non-empty string")

    return {
        "valid": not errors,
        "registry_path": str(path),
        "registry_sha256": file_sha256(path),
        "item_count": len(items),
        "by_maturity": dict(sorted(by_maturity.items())),
        "by_track": dict(sorted(by_track.items())),
        "startable_now": startable_now,
        "errors": errors,
    }


def validate_benchmark_case(case: dict[str, Any], *, allow_private_in_public: bool = False) -> list[str]:
    errors: list[str] = []
    if not isinstance(case, dict):
        return ["case must be a JSON object"]
    if case.get("schema_version") != BENCHMARK_SCHEMA_VERSION:
        errors.append(f"schema_version must be {BENCHMARK_SCHEMA_VERSION!r}")
    cid = case.get("case_id")
    if not isinstance(cid, str) or len(cid.strip()) < 2:
        errors.append("case_id must be a non-empty string")
        cid = "<unknown>"

    prov = case.get("provenance")
    if not isinstance(prov, dict):
        errors.append(f"{cid}: missing provenance object")
    else:
        ptype = prov.get("type")
        if ptype not in PROVENANCE_TYPES:
            errors.append(f"{cid}: invalid provenance.type {ptype!r}")
        if not isinstance(prov.get("source_group"), str) or not prov["source_group"].strip():
            errors.append(f"{cid}: provenance.source_group must be non-empty string")
        if not isinstance(prov.get("source_refs"), list):
            errors.append(f"{cid}: provenance.source_refs must be a list")
        if type(prov.get("anonymized")) is not bool:
            errors.append(f"{cid}: provenance.anonymized must be bool")
        tier = prov.get("storage_tier")
        if tier not in STORAGE_TIERS:
            errors.append(f"{cid}: invalid provenance.storage_tier {tier!r}")
        if ptype == "internal_real" and tier == "public" and not allow_private_in_public:
            errors.append(f"{cid}: internal_real cases cannot use storage_tier='public'")

    scen = case.get("scenario")
    if not isinstance(scen, dict):
        errors.append(f"{cid}: missing scenario object")
    else:
        for req in ("domain", "intent", "title"):
            if not isinstance(scen.get(req), str) or not scen[req].strip():
                errors.append(f"{cid}: scenario.{req} must be non-empty string")
        if scen.get("stratum") not in STRATA:
            errors.append(f"{cid}: invalid scenario.stratum {scen.get('stratum')!r}")
        if not isinstance(scen.get("audience_context"), dict):
            errors.append(f"{cid}: scenario.audience_context must be object")
        if scen.get("split_group") not in SPLIT_GROUPS:
            errors.append(f"{cid}: invalid scenario.split_group {scen.get('split_group')!r}")

    ev = case.get("evidence")
    if not isinstance(ev, dict):
        errors.append(f"{cid}: missing evidence object")
    else:
        for req in ("assumptions", "unknowns", "obligations"):
            if not isinstance(ev.get(req), list):
                errors.append(f"{cid}: evidence.{req} must be list")
        if not isinstance(ev.get("facts"), (list, dict)):
            errors.append(f"{cid}: evidence.facts must be list or object")

    cands = case.get("candidates")
    if not isinstance(cands, list):
        errors.append(f"{cid}: candidates must be list")
    else:
        seen_cand: set[str] = set()
        for idx, c in enumerate(cands):
            if not isinstance(c, dict):
                errors.append(f"{cid}: candidates[{idx}] must be object")
                continue
            cand_id = c.get("candidate_id")
            if not isinstance(cand_id, str) or not cand_id.strip():
                errors.append(f"{cid}: candidates[{idx}].candidate_id invalid")
            elif cand_id in seen_cand:
                errors.append(f"{cid}: duplicate candidate_id {cand_id!r}")
            else:
                seen_cand.add(cand_id)
            if not isinstance(c.get("asset_or_strategy"), str) or not c["asset_or_strategy"].strip():
                errors.append(f"{cid}: candidates[{idx}].asset_or_strategy invalid")

    evl = case.get("evaluation")
    if not isinstance(evl, dict):
        errors.append(f"{cid}: missing evaluation object")
    else:
        pref = evl.get("human_preference")
        if pref not in HUMAN_PREFERENCES:
            errors.append(f"{cid}: invalid evaluation.human_preference {pref!r}")
        if pref is not None and not evl.get("reviewer_ref"):
            errors.append(f"{cid}: non-null human_preference requires reviewer_ref")
        for req in ("reasons", "evidence_refs"):
            if not isinstance(evl.get(req), list):
                errors.append(f"{cid}: evaluation.{req} must be list")
        if not isinstance(evl.get("status"), str) or not evl["status"].strip():
            errors.append(f"{cid}: evaluation.status must be non-empty string")

    exe = case.get("execution")
    if not isinstance(exe, dict):
        errors.append(f"{cid}: missing execution object")
    else:
        for req in ("model_version", "policy_version", "asset_registry_version", "prompt_hash", "render_hash"):
            if req not in exe:
                errors.append(f"{cid}: execution missing {req!r}")
    return errors


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        text = line.strip()
        if not text:
            continue
        try:
            rows.append(json.loads(text))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
    return rows


def validate_benchmark_dataset(
    paths: list[Path],
    *,
    private_root: Path | None = None,
    require_no_split_leakage: bool = True,
) -> dict[str, Any]:
    all_paths = list(paths)
    if private_root is not None and private_root.exists():
        private_jsonl = private_root / "internal-cases.jsonl"
        if private_jsonl.is_file():
            all_paths.append(private_jsonl)

    errors: list[str] = []
    seen_ids: set[str] = set()
    by_provenance: Counter[str] = Counter()
    by_stratum: Counter[str] = Counter()
    source_groups_by_prov: dict[str, set[str]] = defaultdict(set)
    splits_by_group: dict[str, set[str]] = defaultdict(set)
    human_gold_by_prov: Counter[str] = Counter()
    total_cases = 0

    for path in all_paths:
        is_private_file = private_root is not None and path.resolve().is_relative_to(private_root.resolve())
        rows = load_jsonl(path)
        for idx, row in enumerate(rows):
            total_cases += 1
            case_errors = validate_benchmark_case(row, allow_private_in_public=False)
            errors.extend(f"{path.name}[{idx}]: {e}" for e in case_errors)
            cid = str(row.get("case_id") or f"row-{idx}")
            if cid in seen_ids:
                errors.append(f"{path.name}[{idx}]: duplicate case_id {cid!r}")
            seen_ids.add(cid)
            prov = row.get("provenance") or {}
            ptype = prov.get("type", "unknown")
            tier = prov.get("storage_tier", "unknown")
            if not is_private_file and tier == "private_external":
                errors.append(f"{path.name}[{idx}]: private_external case {cid!r} found inside public dataset path")
            by_provenance[ptype] += 1
            sg = prov.get("source_group")
            if isinstance(sg, str) and sg.strip():
                source_groups_by_prov[ptype].add(sg)
            scen = row.get("scenario") or {}
            by_stratum[str(scen.get("stratum", "other"))] += 1
            split = scen.get("split_group")
            if split is not None and isinstance(sg, str) and sg.strip():
                splits_by_group[sg].add(split)
            evl = row.get("evaluation") or {}
            if evl.get("human_preference") is not None:
                human_gold_by_prov[ptype] += 1

    split_leaks: dict[str, list[str]] = {}
    if require_no_split_leakage:
        for sg, splits in sorted(splits_by_group.items()):
            if "train" in splits and ("test" in splits or "dev" in splits):
                split_leaks[sg] = sorted(splits)
                errors.append(
                    f"source_group leakage: {sg!r} appears across splits {sorted(splits)}; "
                    "keep all cases from one source_group in a single split"
                )

    real_case_count = sum(by_provenance[k] for k in REAL_PROVENANCE_TYPES)
    non_real_case_count = total_cases - real_case_count
    human_gold_total = sum(human_gold_by_prov.values())

    return {
        "valid": not errors,
        "files_checked": [str(p) for p in all_paths],
        "total_cases": total_cases,
        "stratified_provenance_counts": dict(sorted(by_provenance.items())),
        "real_vs_non_real_strict_split": {
            "real_buckets": {k: by_provenance.get(k, 0) for k in sorted(REAL_PROVENANCE_TYPES)},
            "non_real_buckets": {
                "literature": by_provenance.get("literature", 0),
                "synthetic_control": by_provenance.get("synthetic_control", 0),
            },
            "real_total": real_case_count,
            "non_real_total": non_real_case_count,
            "mixing_forbidden": True,
        },
        "source_group_counts_by_provenance": {
            k: len(v) for k, v in sorted(source_groups_by_prov.items())
        },
        "stratum_counts": dict(sorted(by_stratum.items())),
        "human_gold_counts": {
            "total": human_gold_total,
            "by_provenance": dict(sorted(human_gold_by_prov.items())),
        },
        "split_leakage_groups": split_leaks,
        "errors": errors,
    }


def inspect_unified_receipt(path: Path) -> dict[str, Any]:
    """Normalize provenance & separated statuses across HTR execution traces, calc receipts, audit results, and DMM shadow receipts."""
    raw_bytes = path.read_bytes()
    payload = json.loads(raw_bytes.decode("utf-8-sig"))
    digest = hashlib.sha256(raw_bytes).hexdigest()

    if payload.get("schema") == TRACE_SCHEMA_VERSION:
        summary = payload.get("outcome_summary") or {}
        return {
            "valid": True,
            "kind": "htr_execution_trace",
            "receipt_sha256": digest,
            "command": payload.get("command"),
            "timestamp_utc": payload.get("timestamp_utc"),
            "input_hashes": payload.get("input_hashes", {}),
            "policy_version": payload.get("policy_version"),
            "asset_registry_version": payload.get("asset_registry_version"),
            "statuses": {
                "evidence_status": "recorded" if payload.get("input_hashes") else "unknown",
                "model_status": "not_applicable",
                "solver_status": "pass" if summary.get("valid") is not False else "failed",
                "audit_status": summary.get("gate_status") or "not_run",
                "release_status": "not_assessed",
            },
        }

    if payload.get("schema") == "how-to-report.audit-results.v1":
        gate = payload.get("gate_status", "unknown")
        return {
            "valid": True,
            "kind": "report_audit_results",
            "receipt_sha256": digest,
            "input_hashes": {
                "checklist_sha256": payload.get("checklist_sha256"),
                "input_sha256": payload.get("input_sha256"),
                "pptx_sha256": payload.get("pptx_sha256"),
            },
            "statuses": {
                "evidence_status": "audited",
                "model_status": "not_applicable",
                "solver_status": "not_applicable",
                "audit_status": gate,
                "release_status": "ready" if gate == "pass" else ("conditional" if gate == "conditional" else "blocked"),
            },
        }

    if "calculation_profile" in payload and "result_sha256" in payload:
        return {
            "valid": True,
            "kind": "report_calculate_receipt",
            "receipt_sha256": digest,
            "calculation_profile": payload.get("calculation_profile"),
            "input_hashes": {
                "input_sha256": payload.get("input_sha256"),
                "spec_sha256": payload.get("spec_sha256"),
                "result_sha256": payload.get("result_sha256"),
            },
            "statuses": {
                "evidence_status": payload.get("source_authenticity", "not_assessed"),
                "model_status": "static_whitelist_verified",
                "solver_status": "exact_decimal_complete",
                "audit_status": payload.get("independent_review", "not_run"),
                "release_status": "requires_independent_review",
            },
        }

    if payload.get("schema") == "htr.dmm-shadow-receipt.v1":
        return {
            "valid": True,
            "kind": "dmm_shadow_receipt",
            "receipt_sha256": digest,
            "input_hashes": payload.get("input_hashes", {}),
            "bd_reference": payload.get("bd_reference"),
            "statuses": payload.get("statuses", {}),
        }

    return {
        "valid": False,
        "kind": "unknown",
        "receipt_sha256": digest,
        "error": "unrecognized receipt/trace schema",
    }


def archive_failure_case(
    *,
    case_id: str,
    title: str,
    domain: str,
    stratum: str,
    intent: str,
    failure_summary: str,
    trace_path: Path | None = None,
    audit_results_path: Path | None = None,
    storage_tier: str = "private_external",
    source_group: str = "runtime-rework",
) -> dict[str, Any]:
    if stratum not in STRATA:
        raise ValueError(f"invalid stratum {stratum!r}")
    if storage_tier not in STORAGE_TIERS:
        raise ValueError(f"invalid storage_tier {storage_tier!r}")
    source_refs: list[str] = []
    evidence_refs: list[str] = []
    execution: dict[str, Any] = {
        "model_version": None,
        "policy_version": None,
        "asset_registry_version": None,
        "prompt_hash": None,
        "render_hash": None,
        "receipt_sha256": None,
    }
    if trace_path is not None:
        info = inspect_unified_receipt(trace_path)
        source_refs.append(trace_path.name)
        evidence_refs.append(f"trace:{info['receipt_sha256']}")
        execution["policy_version"] = info.get("policy_version")
        execution["asset_registry_version"] = info.get("asset_registry_version")
        execution["receipt_sha256"] = info["receipt_sha256"]
    if audit_results_path is not None:
        ainfo = inspect_unified_receipt(audit_results_path)
        source_refs.append(audit_results_path.name)
        evidence_refs.append(f"audit:{ainfo['receipt_sha256']}")
        execution["render_hash"] = (ainfo.get("input_hashes") or {}).get("pptx_sha256")

    case = {
        "schema_version": BENCHMARK_SCHEMA_VERSION,
        "case_id": case_id,
        "provenance": {
            "type": "runtime_failure",
            "source_group": source_group,
            "source_refs": source_refs,
            "anonymized": storage_tier == "public",
            "storage_tier": storage_tier,
            "scenario_is_authored": False,
            "notes": f"Archived on {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        },
        "scenario": {
            "domain": domain,
            "stratum": stratum,
            "intent": intent,
            "title": title,
            "experiment_type": "failure_replay",
            "audience_context": {},
            "split_group": "dev",
        },
        "evidence": {
            "facts": {"failure_summary": failure_summary},
            "assumptions": [],
            "unknowns": [],
            "obligations": ["reproduce_and_prevent_regression"],
        },
        "candidates": [],
        "evaluation": {
            "human_preference": None,
            "reasons": [failure_summary],
            "reviewer_ref": None,
            "evidence_refs": evidence_refs,
            "status": "archived_runtime_failure",
            "caveats": [],
            "human_labels": [],
        },
        "execution": execution,
    }
    errs = validate_benchmark_case(case)
    if errs:
        raise ValueError("; ".join(errs))
    return case


def convert_vcb_draft_to_v1(
    starter_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Normalize starter `vcb-100-draft.jsonl` into `benchmark-case.v1` + 4 public form-carrier cases (`VCB-101..104`)."""
    draft_path = starter_dir / "vcb-100-draft.jsonl"
    raw_rows = load_jsonl(draft_path)
    origin_map = {
        "public_case": "public_real",
        "method": "literature",
        "synthetic_control": "synthetic_control",
    }
    domain_map = {
        "financial": "financial_analysis",
        "anomaly": "anomaly_attribution",
        "comparison": "cross_dimensional_comparison",
        "project": "project_management",
        "governance": "governance_and_risk",
        "decision": "strategic_decision",
        "process": "business_process",
        "strategy": "strategy_and_architecture",
        "form": "verbatim_form_carrier",
    }

    normalized: list[dict[str, Any]] = []
    for row in raw_rows:
        cid = row["case_id"]
        ptype = origin_map[row["origin_type"]]
        stratum = row["stratum"]
        caveats: list[str] = []
        if cid == "VCB-001":
            caveats.append("Mixed-unit metrics (EUR m vs % vs thousand vehicles) block naive shared-scale small_multiples.")
        if cid == "VCB-070":
            caveats.append("Explicit role-x-stage 2D lookup task exempts sparse swimlane warning under FLOW-02.")

        cands = []
        labels = ("A", "B", "C", "D")
        for idx, asset in enumerate(row.get("candidate_pair") or []):
            cands.append({
                "candidate_id": labels[idx] if idx < len(labels) else f"C{idx+1}",
                "asset_or_strategy": str(asset),
                "output_ref": None,
            })

        src_refs = [s for s in (row.get("source_id"), row.get("source_url"), row.get("source_locator")) if s]
        aud = row.get("audience_task") or {}
        normalized.append({
            "schema_version": BENCHMARK_SCHEMA_VERSION,
            "case_id": cid,
            "provenance": {
                "type": ptype,
                "source_group": str(row.get("source_group") or row.get("source_id") or cid),
                "source_refs": src_refs,
                "anonymized": True,
                "storage_tier": "public",
                "origin_legacy": row["origin_type"],
                "scenario_is_authored": bool(row.get("scenario_is_authored", True)),
                "notes": str(row.get("notes") or ""),
            },
            "scenario": {
                "domain": domain_map.get(stratum, "general_reporting"),
                "stratum": stratum if stratum in STRATA else "other",
                "intent": str(aud.get("meeting_goal") or row.get("title") or "report"),
                "title": str(row.get("title") or cid),
                "experiment_type": "preference" if row.get("experiment_type") == "preference" else "gate",
                "audience_context": {
                    "raw_description": str(aud.get("role_hypothesis") or ""),
                    "current_task": {"objective": str(aud.get("meeting_goal") or "")},
                    "legacy_audience_profile": aud.get("audience_profile"),
                },
                "split_group": None,
            },
            "evidence": {
                "facts": row.get("source_facts") if row.get("source_facts") is not None else {},
                "assumptions": [],
                "unknowns": list(row.get("missing_evidence_requested") or []),
                "obligations": [],
            },
            "candidates": cands,
            "evaluation": {
                "human_preference": None,
                "reasons": [],
                "reviewer_ref": None,
                "evidence_refs": [],
                "status": str(row.get("status") or "draft_requires_render_and_gate_check"),
                "caveats": caveats,
                "human_labels": list(row.get("human_labels") or []),
            },
            "execution": {
                "model_version": None,
                "policy_version": "v0.36.0-visual-policy",
                "asset_registry_version": "v0.36.0-140-assets",
                "prompt_hash": None,
                "render_hash": None,
                "receipt_sha256": None,
            },
        })

    # Add 4 explicit synthetic-control verbatim form-carrier cases (VCB-101..VCB-104)
    # to repair the form=1 sparsity gap without misrepresenting them as real internal data.
    extra_form_cases = [
        (
            "VCB-101", "SYN-FORM-APPROVAL", "预算追加审批单原样交付",
            "审批人需要直接复用系统审批表单字段、必填项与校验规则，不得改写为三列要点卡片",
            {"fields": ["申请部门", "预算科目", "追加金额(万元)", "紧急级别", "归口审批人", "附件依据"], "required_count": 6, "verbatim_carrier_required": True},
            ["ui.form_template", "ui.compare_columns"], "gate",
        ),
        (
            "VCB-102", "SYN-FORM-EXCEPTION", "数据权限豁免申请表",
            "安全评审页须原样展示申请表字段、必填标识、审批链路与留痕要求，供直接配置到工单系统",
            {"fields": ["申请人", "目标库表", "访问级别", "有效期(天)", "脱敏方式", "数据责任人签批"], "required_count": 6, "verbatim_carrier_required": True},
            ["ui.form_template", "ui.evidence_table"], "preference",
        ),
        (
            "VCB-103", "SYN-FORM-CHANGE", "生产变更评审检查单",
            "变更委员会要求核对完整回滚预案表单字段，不能用抽象流程图替代填报字段本身",
            {"fields": ["变更单号", "影响范围", "停机窗口", "回滚触发阈值", "演练证明", "值班负责人"], "required_count": 6, "verbatim_carrier_required": True},
            ["ui.form_template", "ui.step_sequence"], "gate",
        ),
        (
            "VCB-104", "SYN-FORM-SUMMARY-CONTRAST", "表单摘要解读与原样表单边界对比",
            "管理层仅需理解审批规则差异、无需填写表单；验证系统不把普通政策摘要误判为强制表单载体",
            {"policy_rules": ["单笔<5万由部门审批", "5-50万由财务会签", ">50万上投委会"], "verbatim_carrier_required": False},
            ["ui.triage_flow", "ui.form_template"], "preference",
        ),
    ]
    for cid, sg, title, goal, facts, pair, exp_type in extra_form_cases:
        normalized.append({
            "schema_version": BENCHMARK_SCHEMA_VERSION,
            "case_id": cid,
            "provenance": {
                "type": "synthetic_control",
                "source_group": sg,
                "source_refs": ["HTR-v0.37-Iteration0-Form-Stratum-Control"],
                "anonymized": True,
                "storage_tier": "public",
                "origin_legacy": "synthetic_control",
                "scenario_is_authored": True,
                "notes": "Synthetic control added in v0.37 Iteration 0 to close the form=1 stratum sparsity gap.",
            },
            "scenario": {
                "domain": "verbatim_form_carrier",
                "stratum": "form",
                "intent": goal,
                "title": title,
                "experiment_type": exp_type,
                "audience_context": {
                    "raw_description": "流程与治理评审人",
                    "current_task": {"objective": goal},
                    "legacy_audience_profile": None,
                },
                "split_group": None,
            },
            "evidence": {
                "facts": facts,
                "assumptions": [],
                "unknowns": [],
                "obligations": ["preserve_verbatim_form_fields_when_required"],
            },
            "candidates": [
                {"candidate_id": "A", "asset_or_strategy": pair[0], "output_ref": None},
                {"candidate_id": "B", "asset_or_strategy": pair[1], "output_ref": None},
            ],
            "evaluation": {
                "human_preference": None,
                "reasons": [],
                "reviewer_ref": None,
                "evidence_refs": [],
                "status": "draft_requires_render_and_gate_check",
                "caveats": [],
                "human_labels": [],
            },
            "execution": {
                "model_version": None,
                "policy_version": "v0.36.0-visual-policy",
                "asset_registry_version": "v0.36.0-140-assets",
                "prompt_hash": None,
                "render_hash": None,
                "receipt_sha256": None,
            },
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    out_vcb = output_dir / "vcb-104-public.jsonl"
    out_vcb.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in normalized) + "\n",
        encoding="utf-8",
    )
    for aux in ("engineering-fixtures.jsonl", "source-register.jsonl"):
        src = starter_dir / aux
        if src.is_file():
            (output_dir / aux).write_bytes(src.read_bytes())

    report = validate_benchmark_dataset([out_vcb])
    if not report["valid"]:
        raise ValueError("Generated VCB-104 failed validation: " + "; ".join(report["errors"]))

    manifest = {
        "schema_version": "htr.vcb-manifest.v1",
        "base_commit": "a526989d25e1d69ae568c962a045444c6bcc9175",
        "case_count": report["total_cases"],
        "stratified_provenance_counts": report["stratified_provenance_counts"],
        "source_group_counts_by_provenance": report["source_group_counts_by_provenance"],
        "stratum_counts": report["stratum_counts"],
        "human_gold_count": report["human_gold_counts"]["total"],
        "rendered_stimuli_count": 0,
        "engineering_fixtures_count": len(load_jsonl(output_dir / "engineering-fixtures.jsonl"))
        if (output_dir / "engineering-fixtures.jsonl").is_file() else 0,
        "honesty_disclosure": (
            "public_real cases originate from 9 public source groups (not 42 independent enterprise decks); "
            "human_gold_count is 0; synthetic_control cases must never be pooled with real business metrics."
        ),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def check_private_boundary(repo_root: Path, forbidden_tokens: tuple[str, ...] = ("svw",)) -> dict[str, Any]:
    """Scan public repo file paths for private enterprise markers."""
    hits: list[str] = []
    for path in repo_root.rglob("*"):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(repo_root).as_posix().lower()
        if any(tok in rel for tok in forbidden_tokens):
            hits.append(rel)
    return {"valid": not hits, "repo_root": str(repo_root), "forbidden_path_hits": sorted(hits)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    reg = sub.add_parser("validate-registry", help="Validate deferred-work-registry.yaml")
    reg.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1] / "deferred-work-registry.yaml")

    val = sub.add_parser("validate-cases", help="Validate provenance-stratified benchmark JSONL files")
    val.add_argument("--input", type=Path, action="append", required=True)
    val.add_argument("--private-root", type=Path, default=None)

    rcp = sub.add_parser("inspect-receipt", help="Inspect unified trace/calc/audit/dmm receipt")
    rcp.add_argument("--input", type=Path, required=True)

    arc = sub.add_parser("archive-failure", help="Archive a runtime failure into a benchmark_case JSON record")
    arc.add_argument("--case-id", required=True)
    arc.add_argument("--title", required=True)
    arc.add_argument("--domain", required=True)
    arc.add_argument("--stratum", required=True)
    arc.add_argument("--intent", required=True)
    arc.add_argument("--summary", required=True)
    arc.add_argument("--trace", type=Path, default=None)
    arc.add_argument("--audit-results", type=Path, default=None)
    arc.add_argument("--storage-tier", default="private_external")
    arc.add_argument("--source-group", default="runtime-rework")
    arc.add_argument("--append-to", type=Path, default=None)

    conv = sub.add_parser("import-vcb-starter", help="Normalize VCB starter pack into evaluation/vcb/")
    conv.add_argument("--starter-dir", type=Path, required=True)
    conv.add_argument("--output-dir", type=Path, required=True)

    bnd = sub.add_parser("check-private-boundary", help="Check public repository paths for forbidden private markers")
    bnd.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])

    args = p.parse_args(argv)
    if args.cmd == "validate-registry":
        res = validate_deferred_registry(args.registry)
    elif args.cmd == "validate-cases":
        priv = args.private_root
        if priv is None and os.environ.get("HTR_PRIVATE_BENCHMARK_DIR"):
            priv = Path(os.environ["HTR_PRIVATE_BENCHMARK_DIR"])
        res = validate_benchmark_dataset(args.input, private_root=priv)
    elif args.cmd == "inspect-receipt":
        res = inspect_unified_receipt(args.input)
    elif args.cmd == "archive-failure":
        case = archive_failure_case(
            case_id=args.case_id,
            title=args.title,
            domain=args.domain,
            stratum=args.stratum,
            intent=args.intent,
            failure_summary=args.summary,
            trace_path=args.trace,
            audit_results_path=args.audit_results,
            storage_tier=args.storage_tier,
            source_group=args.source_group,
        )
        if args.append_to is not None:
            args.append_to.parent.mkdir(parents=True, exist_ok=True)
            with args.append_to.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(case, ensure_ascii=False) + "\n")
        res = {"valid": True, "archived_case": case, "appended_to": str(args.append_to) if args.append_to else None}
    elif args.cmd == "import-vcb-starter":
        res = convert_vcb_draft_to_v1(args.starter_dir, args.output_dir)
    elif args.cmd == "check-private-boundary":
        res = check_private_boundary(args.repo_root)
    else:
        raise ValueError(f"Unknown command: {args.cmd}")

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("valid", True) is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
