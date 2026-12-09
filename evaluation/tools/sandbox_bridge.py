#!/usr/bin/env python3
"""HTR Three-Repository Data Architecture & Sandbox Training -> Local Export Bridge (Pure Stdlib).

Operationalizes `doc/20261209/how-to-find-data.md`:
1. Catalogs all 11 curated external datasets with explicit usability tiers,
   annotator-ID granularity caveats, and license/compliance notes.
2. Initializes the 3 separated research repositories outside `project/`:
   - `01-preference-repo/` (M04 / M05 / Audience)
   - `02-behavioral-repo/` (M09 / M10 / M11 / M12)
   - `03-engineering-benchmark-repo/` (PLE-M07 / Visual Pack / Engine)
3. Exports a self-contained Sandbox Training Kit (`export-sandbox-kit`) so heavy
   training runs inside an isolated sandbox with scientific packages, then spits
   back a signed `htr.sandbox-export.v1` packet.
4. Guards local ingestion (`ingest-sandbox-export`) against:
   - payload SHA-256 tampering
   - proxy-dataset laundering into `PRODUCTION` (enforces >=300 HTR preference pairs,
     >=3 independent reviewers with preserved IDs, >2,000 target-task pool)
   - K1/K2 weight poisoning (forbids positive decorative clutter weight or non-finite values)
   - overwrites of production baseline `visual-policy.json` (writes safe shadow overlays).
"""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = PROJECT_ROOT / "skill-src" / "how-to-report" / "assets" / "design-system" / "visual-policy.json"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
REVIEWER_RE = re.compile(r"^R-[A-Za-z0-9_-]+$")

SANDBOX_EXPORT_SCHEMA = "htr.sandbox-export.v1"
PREFERENCE_SCHEMA = "htr.preference-record.v1"
TRAJECTORY_SCHEMA = "htr.behavioral-trajectory.v1"

# Curated external datasets from `how-to-find-data.md` with strict domain & granularity guardrails.
PUBLIC_DATASET_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "dataset_id": "SlideAudit",
        "download_priority": 1,
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "2,400 slides; 19 defect types; 3 raters/slide (145 raters)",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["defect_detection", "consensus_analysis", "PLE_M07_defect_al"],
        "caveat": "Public GitHub JSON releases aggregated response & has_strong_agreement only; request raw votes from authors before per-rater Dawid-Skene.",
    },
    {
        "dataset_id": "Datapoint-2M",
        "download_priority": 2,
        "repository": "01-preference-repo",
        "tier": "direct_available",
        "scale": "216,116 image pairs; 2,161,160 votes (10 votes/pair); stable anonymized rater IDs",
        "license": "CC BY 4.0 (terms forbid rater re-identification; image usage subject to provider terms)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M04_ranking_algo_validation", "M05_dawid_skene_algo_validation"],
        "caveat": "Text-to-image domain; validates algorithms only, cannot replace 300 HTR business-deck preference pairs.",
    },
    {
        "dataset_id": "REIP",
        "download_priority": 3,
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "23,072 slides raw; 1,008 human-grouped slides; 519,415 element-pair relevance labels",
        "license": "CC0-1.0 (retain source citation)",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["PLE_layout_grouping", "PLE_element_relevance"],
        "caveat": "Only 1,008 slides are human-grouped; MUST split train/test by slide ID, never by element pair.",
    },
    {
        "dataset_id": "DocLayNet",
        "download_priority": 4,
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "80,863 pages; 11 layout classes; bounding boxes; partial 2-3x redundant annotations",
        "license": "CDLA-Permissive-1.0 / public research",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["PLE_layout_recognition", "PLE_M07_layout_al"],
        "caveat": "Document layout recognition, not slide aesthetics.",
    },
    {
        "dataset_id": "OpenBandit",
        "download_priority": 5,
        "repository": "01-preference-repo",
        "tier": "direct_available",
        "scale": "~26M impressions; Random + Bernoulli Thompson Sampling with propensity scores (7 days)",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M04_linucb_ts_ope_validation", "M11_ope_validation"],
        "caveat": "E-commerce logged bandit feedback (7-day span); validates bandit/OPE math only, not PPT preferences or long-term drift.",
    },
    {
        "dataset_id": "UICrit",
        "download_priority": 6,
        "repository": "01-preference-repo",
        "tier": "proxy_only",
        "scale": "1,000 mobile UI screens; 3 raters/screen; 11,344 comments",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["proxy_design_critique"],
        "caveat": "Mobile UI proxy; public CSV lacks annotator_id and mixes human/LLM comments (MUST filter comment source).",
    },
    {
        "dataset_id": "MovieLens-32M",
        "download_priority": 7,
        "repository": "02-behavioral-repo",
        "tier": "proxy_only",
        "scale": "32M ratings with user IDs & timestamps (1995-2023)",
        "license": "GroupLens research license (verify commercial terms separately)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M12_long_term_drift_algo_validation"],
        "caveat": "Movie ratings proxy for testing temporal drift detection only.",
    },
    {
        "dataset_id": "PMo-Dataset",
        "download_priority": 8,
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "55 process models x 9 representations; BPMN ground truth with lanes/events/gateways",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["VSC_process_fidelity", "BPMN_visual_pack"],
        "caveat": "Process-model semantic ground truth.",
    },
    {
        "dataset_id": "VisEval",
        "download_priority": 9,
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "2,524 NL-to-visualization pairs across 7 chart types & 146 databases",
        "license": "MIT / public research",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["VSC_chart_generation_accuracy"],
        "caveat": "Query-to-chart correctness benchmark, not human slide aesthetics.",
    },
    {
        "dataset_id": "WebArena-Human-Trajectories",
        "download_priority": 10,
        "repository": "02-behavioral-repo",
        "tier": "proxy_only",
        "scale": "179 human task trajectories (78.24% success)",
        "license": "Apache-2.0 / research",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M09_M10_loop_and_stop_method_validation"],
        "caveat": "Web-task trajectories; cannot replace real HTR Author->Audit->Revise trajectories.",
    },
    {
        "dataset_id": "DesignPref",
        "download_priority": 11,
        "repository": "01-preference-repo",
        "tier": "requires_author_request",
        "scale": "600 UI comparisons x 20 professional designers = 12,000 judgments + 1,378 reasons",
        "license": "Academic request (CMU paper; no verified public download link)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M04_personalized_preference", "M05_dawid_skene_professional_raters"],
        "caveat": "Must request dataset from authors; never count paper stats as downloaded local data.",
    },
)

DATASET_BY_ID = {d["dataset_id"]: d for d in PUBLIC_DATASET_CATALOG}


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def init_three_repo_workspace(root_dir: Path) -> dict[str, Any]:
    """Create the 3 separated research repositories outside `project/` with starter manifests."""
    repos = {
        "01-preference-repo": {
            "purpose": "Two-stage blind human preferences, reviewer reliability, and design quality (M04 / M05 / Audience).",
            "subdirs": ["raw-ratings", "aggregated", "frozen-gold-test", "sandbox-exports"],
        },
        "02-behavioral-repo": {
            "purpose": "Multi-round Author->Measure->Audit->Revise trajectories, BD inquiry logs, and temporal feedback (M09 / M10 / M11 / M12).",
            "subdirs": ["trajectories", "bd-inquiry-logs", "feedback-stream"],
        },
        "03-engineering-benchmark-repo": {
            "purpose": "PPT geometry, layout grouping, defect detection, BPMN/chart ground truth (PLE-M07 / Visual Pack / Engine).",
            "subdirs": ["reip-doclaynet", "slideaudit-defects", "pmo-viseval", "internal-real-decks"],
        },
    }
    created: list[str] = []
    root_dir.mkdir(parents=True, exist_ok=True)
    for name, cfg in repos.items():
        rpath = root_dir / name
        rpath.mkdir(parents=True, exist_ok=True)
        for sub in cfg["subdirs"]:
            (rpath / sub).mkdir(parents=True, exist_ok=True)
        manifest_path = rpath / "repo-manifest.json"
        if not manifest_path.exists():
            manifest_path.write_text(
                json.dumps(
                    {
                        "repository": name,
                        "purpose": cfg["purpose"],
                        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "mixing_policy": "Never mix synthetic or proxy-domain records with HTR real-business evaluation counts.",
                    },
                    ensure_ascii=False,
                    indent=2,
                ) + "\n",
                encoding="utf-8",
            )
            created.append(str(manifest_path))
    return {"valid": True, "root_dir": str(root_dir), "repositories": sorted(repos.keys()), "created_manifests": created}


def validate_preference_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate 2-stage blind preference records (300 cases x 3 raters = 900 ratings counted honestly)."""
    errors: list[str] = []
    unique_cases: set[str] = set()
    unique_reviewers: set[str] = set()
    raters_per_case: dict[str, set[str]] = {}
    hard_gate_failed_cases = 0
    pref_counts: Counter[str] = Counter()

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            errors.append(f"row[{idx}] must be object")
            continue
        if rec.get("schema_version") != PREFERENCE_SCHEMA:
            errors.append(f"row[{idx}]: schema_version must be {PREFERENCE_SCHEMA!r}")
        cid = str(rec.get("case_id") or "").strip()
        rid = str(rec.get("reviewer_id") or "").strip()
        if len(cid) < 2:
            errors.append(f"row[{idx}]: invalid case_id")
        if not REVIEWER_RE.match(rid):
            errors.append(f"row[{idx}]: reviewer_id must be anonymized R-* token, got {rid!r}")
        if rec.get("blind") is not True or rec.get("left_right_randomized") is not True:
            errors.append(f"row[{idx}]: blind and left_right_randomized must both be true")
        hg = rec.get("hard_gate")
        if not isinstance(hg, dict):
            errors.append(f"row[{idx}]: missing hard_gate")
            hg_pass = False
        else:
            req_hg = ("factual_integrity", "obligation_complete", "argument_sound", "visual_validity", "task_fit")
            missing_hg = [k for k in req_hg if type(hg.get(k)) is not bool]
            if missing_hg:
                errors.append(f"row[{idx}]: hard_gate missing boolean fields {missing_hg}")
                hg_pass = False
            else:
                hg_pass = all(hg[k] for k in req_hg)
        pref = rec.get("preference")
        if pref not in {"A_better", "B_better", "tie", "both_unacceptable"}:
            errors.append(f"row[{idx}]: invalid preference {pref!r}")
        else:
            pref_counts[pref] += 1
        # Stage 1 -> Stage 2 non-compensatory rule: factually/obligationally broken slide cannot win preference!
        if not hg_pass and pref in {"A_better", "B_better"}:
            hard_gate_failed_cases += 1
            errors.append(
                f"row[{idx}] ({cid}/{rid}): hard_gate failed (factual/obligation/visual gate false) "
                f"but preference={pref!r} promoted a winner; must mark 'both_unacceptable' or gate-reject first"
            )
        if cid and rid:
            unique_cases.add(cid)
            unique_reviewers.add(rid)
            raters_per_case.setdefault(cid, set())
            if rid in raters_per_case[cid]:
                errors.append(f"row[{idx}]: duplicate rating by {rid} on {cid}")
            raters_per_case[cid].add(rid)

    cases_with_3plus_raters = sum(1 for rset in raters_per_case.values() if len(rset) >= 3)
    return {
        "valid": not errors,
        "total_raw_judgments": len(records),
        "independent_cases": len(unique_cases),
        "independent_reviewers": len(unique_reviewers),
        "cases_with_3plus_independent_reviewers": cases_with_3plus_raters,
        "preference_distribution": dict(sorted(pref_counts.items())),
        "unlock_readiness": {
            "m04_300_independent_pairs": len(unique_cases) >= 300,
            "m05_3_independent_reviewers": len(unique_reviewers) >= 3 and cases_with_3plus_raters > 0,
        },
        "errors": errors,
    }


def validate_behavioral_trajectory(traj: dict[str, Any]) -> dict[str, Any]:
    """Validate a multi-round Author->Measure->Audit->Revise trajectory and detect A/B ping-pong oscillation."""
    errors: list[str] = []
    if not isinstance(traj, dict):
        return {"valid": False, "errors": ["trajectory must be JSON object"]}
    if traj.get("schema_version") != TRAJECTORY_SCHEMA:
        errors.append(f"schema_version must be {TRAJECTORY_SCHEMA!r}")
    rounds = traj.get("rounds")
    if not isinstance(rounds, list) or not rounds:
        errors.append("rounds must be a non-empty list")
        rounds = []

    seen_states: set[str] = set()
    oscillation_detected = False
    fact_mutation_rounds: list[int] = []
    for idx, rd in enumerate(rounds):
        if not isinstance(rd, dict):
            errors.append(f"rounds[{idx}] must be object")
            continue
        before = rd.get("author_sha256_before")
        after = rd.get("author_sha256_after")
        if not isinstance(before, str) or not HEX64_RE.match(before):
            errors.append(f"rounds[{idx}].author_sha256_before invalid")
        if not isinstance(after, str) or not HEX64_RE.match(after):
            errors.append(f"rounds[{idx}].author_sha256_after invalid")
        if before:
            seen_states.add(before)
        if after and after in seen_states and after != before:
            oscillation_detected = True
        if rd.get("mutated_facts_or_obligations") is True:
            fact_mutation_rounds.append(int(rd.get("round_index", idx)))

    fo = traj.get("final_outcome")
    valid_causes = {"audience_pref_shift", "business_goal_shift", "template_change", "model_error", "factual_update", "none"}
    if not isinstance(fo, dict) or fo.get("change_cause") not in valid_causes:
        errors.append("final_outcome.change_cause invalid")

    return {
        "valid": not errors,
        "round_count": len(rounds),
        "oscillation_detected": oscillation_detected,
        "fact_mutation_rounds": fact_mutation_rounds,
        "errors": errors,
    }


def _check_k1_k2_weights(payload: dict[str, Any]) -> list[str]:
    """Verify sandbox-calibrated VSC weights obey K1/K2 safety bounds (non-positive clutter, finite, bounded)."""
    errs: list[str] = []
    theta0 = payload.get("theta0")
    if theta0 is not None:
        if not isinstance(theta0, list) or len(theta0) != 5 or not all(
            type(v) in (int, float) and math.isfinite(v) for v in theta0
        ):
            errs.append("payload.theta0 must be 5 finite numbers")
        else:
            if any(abs(v) > 10.0 for v in theta0):
                errs.append("payload.theta0 violates K1 magnitude bound (|w| <= 10.0)")
            # K1 structural safety: clutter/decoration index (if declared) cannot be rewarded positively
            decor_w = payload.get("learned_decor_weight")
            if decor_w is not None and (not isinstance(decor_w, (int, float)) or not math.isfinite(decor_w) or decor_w > 0.0):
                errs.append(f"payload.learned_decor_weight ({decor_w}) violates K1 <= 0.0 safety constraint")
    W = payload.get("W_context")
    if W is not None:
        if not isinstance(W, list) or len(W) != 3 or not all(
            isinstance(row, list) and len(row) == 5 and all(type(v) in (int, float) and math.isfinite(v) for v in row)
            for row in W
        ):
            errs.append("payload.W_context must be a 3x5 finite numeric matrix")
        elif any(abs(v) > 5.0 for row in W for v in row):
            errs.append("payload.W_context violates K1 matrix bound (|W_ij| <= 5.0)")
    return errs


def ingest_sandbox_export(
    export_path: Path,
    *,
    local_shadow_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate and safely ingest a sandbox-trained `htr.sandbox-export.v1` packet into local shadow overlays."""
    raw = json.loads(export_path.read_text(encoding="utf-8-sig"))
    errors: list[str] = []
    warnings: list[str] = []

    if raw.get("schema_version") != SANDBOX_EXPORT_SCHEMA:
        errors.append(f"schema_version must be {SANDBOX_EXPORT_SCHEMA!r}")
    payload = raw.get("payload")
    if not isinstance(payload, dict):
        errors.append("payload must be JSON object")
        payload = {}
    else:
        expected_sha = canonical_sha256(payload)
        if raw.get("payload_sha256") != expected_sha:
            errors.append(f"payload_sha256 mismatch: expected {expected_sha}, got {raw.get('payload_sha256')}")

    datasets = raw.get("datasets_used") or []
    if not isinstance(datasets, list) or not datasets:
        errors.append("datasets_used must be non-empty list")
    has_htr_self_built = any(isinstance(d, dict) and d.get("tier") == "htr_self_built" for d in datasets)
    for idx, ds in enumerate(datasets):
        if not isinstance(ds, dict):
            errors.append(f"datasets_used[{idx}] must be object")
            continue
        if ds.get("split_grouped_by_source") is not True:
            errors.append(f"datasets_used[{idx}] ({ds.get('dataset_id')}): split_grouped_by_source must be true (prevents slide/group leakage)")

    target_mod = str(raw.get("target_module") or "")
    target_mat = str(raw.get("target_maturity") or "RESEARCH")
    ev = raw.get("htr_domain_evidence") or {}

    # Hard anti-proxy laundering & unlock-threshold enforcement for PRODUCTION promotion
    if target_mat == "PRODUCTION":
        if target_mod == "M04_preference_weights":
            if not has_htr_self_built:
                errors.append("PRODUCTION M04 blocked: cannot promote proxy/external-only sandbox weights without htr_self_built calibration")
            if int(ev.get("independent_preference_pairs", 0)) < 300:
                errors.append("PRODUCTION M04 blocked: requires >=300 independent HTR preference pairs")
            if ev.get("grouped_holdout_verified") is not True:
                errors.append("PRODUCTION M04 blocked: grouped_holdout_verified must be true")
        elif target_mod == "M05_dawid_skene_dro":
            if int(ev.get("independent_reviewers", 0)) < 3 or ev.get("individual_annotator_ids_preserved") is not True:
                errors.append("PRODUCTION M05 blocked: requires >=3 independent reviewers with individual_annotator_ids_preserved=true")
        elif target_mod == "PLE_M07_active_learning":
            if int(ev.get("target_task_labeled_pool", 0)) <= 2000:
                errors.append("PRODUCTION PLE_M07 blocked: requires >2,000 independent target-task labeled samples")
        elif target_mod in {"M09_M10_cec_guard", "M12_ewc_drift", "M11_voi_policy"}:
            if int(ev.get("real_behavioral_trajectories", 0)) < 20:
                errors.append(f"PRODUCTION {target_mod} blocked: requires real HTR behavioral trajectories (>=20)")

    # Check K1/K2 weight safety on any exported policy weights (even for EXPERIMENTAL/SHADOW!)
    if raw.get("artifact_kind") == "visual_policy_shadow_weights":
        errors.extend(_check_k1_k2_weights(payload))

    # Warn if using SlideAudit/UICrit for per-rater modeling
    for ds in datasets:
        did = ds.get("dataset_id")
        meta = DATASET_BY_ID.get(did)
        if meta and not meta["has_individual_annotator_id"] and target_mod == "M05_dawid_skene_dro":
            warnings.append(f"{did} lacks individual annotator IDs; valid for consensus/defect proxy only, not per-rater Dawid-Skene.")

    written_overlay: str | None = None
    written_receipt: str | None = None
    if not errors and local_shadow_dir is not None:
        local_shadow_dir.mkdir(parents=True, exist_ok=True)
        eid = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw.get("export_id") or "export"))
        overlay_path = local_shadow_dir / f"{eid}--{raw.get('artifact_kind')}.json"
        overlay_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        receipt_path = local_shadow_dir / f"{eid}--ingest-receipt.json"
        receipt_obj = {
            "schema": "htr.sandbox-ingest-receipt.v1",
            "ingested_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "export_id": raw.get("export_id"),
            "target_module": target_mod,
            "accepted_maturity": "EXPERIMENTAL_SHADOW" if target_mat != "PRODUCTION" else "PRODUCTION_ELIGIBLE",
            "payload_sha256": raw.get("payload_sha256"),
            "overlay_file": overlay_path.name,
            "baseline_policy_untouched": True,
            "warnings": warnings,
        }
        receipt_path.write_text(json.dumps(receipt_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written_overlay = str(overlay_path)
        written_receipt = str(receipt_path)

    return {
        "valid": not errors,
        "export_id": raw.get("export_id"),
        "target_module": target_mod,
        "target_maturity": target_mat,
        "accepted_tier": None if errors else ("PRODUCTION_ELIGIBLE" if target_mat == "PRODUCTION" else "EXPERIMENTAL_SHADOW"),
        "written_overlay": written_overlay,
        "written_receipt": written_receipt,
        "warnings": warnings,
        "errors": errors,
    }


SANDBOX_TRAIN_TEMPLATE = '''#!/usr/bin/env python3
"""Run inside external Sandbox (where numpy/scipy/torch/hf live), then copy export JSON back to local HTR."""
from __future__ import annotations
import datetime as dt, hashlib, json
from pathlib import Path


def canonical_sha256(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_sandbox_export(*, export_id: str, target_module: str, datasets_used: list, payload: dict, metrics: dict,
                         artifact_kind: str = "visual_policy_shadow_weights", target_maturity: str = "EXPERIMENTAL") -> dict:
    return {
        "schema_version": "htr.sandbox-export.v1",
        "export_id": export_id,
        "target_module": target_module,
        "target_maturity": target_maturity,
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sandbox_env": {"note": "trained offline inside external sandbox"},
        "datasets_used": datasets_used,
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": 0,
            "grouped_holdout_verified": True,
            "real_behavioral_trajectories": 0,
        },
        "metrics": metrics,
        "artifact_kind": artifact_kind,
        "payload": payload,
        "payload_sha256": canonical_sha256(payload),
    }


if __name__ == "__main__":
    print("Edit and run this template inside your sandbox, then ingest output locally via sandbox_bridge.py ingest-sandbox-export")
'''


def export_sandbox_kit(output_dir: Path) -> dict[str, Any]:
    """Bundle dataset catalog, export schema, baseline visual-policy.json, and sandbox training template."""
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = output_dir / "dataset-catalog.json"
    catalog_path.write_text(json.dumps(list(PUBLIC_DATASET_CATALOG), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    template_path = output_dir / "sandbox_train_template.py"
    template_path.write_text(SANDBOX_TRAIN_TEMPLATE, encoding="utf-8")
    copied = [str(catalog_path), str(template_path)]
    for src in (
        POLICY_PATH,
        PROJECT_ROOT / "evaluation" / "schemas" / "sandbox-export.schema.json",
        PROJECT_ROOT / "evaluation" / "deferred-work-registry.yaml",
    ):
        if src.is_file():
            dst = output_dir / src.name
            dst.write_bytes(src.read_bytes())
            copied.append(str(dst))
    return {"valid": True, "output_dir": str(output_dir), "dataset_count": len(PUBLIC_DATASET_CATALOG), "files": copied}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-datasets", help="List the 11 curated external datasets with usability tiers & caveats")

    ir = sub.add_parser("init-3repo-workspace", help="Initialize 3 separated data repos outside project/")
    ir.add_argument("--root", type=Path, required=True)

    ek = sub.add_parser("export-sandbox-kit", help="Export self-contained sandbox training kit")
    ek.add_argument("--output-dir", type=Path, required=True)

    ig = sub.add_parser("ingest-sandbox-export", help="Validate and ingest a sandbox export JSON into local shadow dir")
    ig.add_argument("--input", type=Path, required=True)
    ig.add_argument("--shadow-dir", type=Path, default=None)

    vp = sub.add_parser("validate-preference-batch", help="Validate 2-stage blind preference JSONL")
    vp.add_argument("--input", type=Path, required=True)

    vt = sub.add_parser("validate-trajectory", help="Validate multi-round behavioral trajectory JSON")
    vt.add_argument("--input", type=Path, required=True)

    args = p.parse_args(argv)
    if args.cmd == "list-datasets":
        out: Any = {"valid": True, "count": len(PUBLIC_DATASET_CATALOG), "datasets": list(PUBLIC_DATASET_CATALOG)}
    elif args.cmd == "init-3repo-workspace":
        out = init_three_repo_workspace(args.root)
    elif args.cmd == "export-sandbox-kit":
        out = export_sandbox_kit(args.output_dir)
    elif args.cmd == "ingest-sandbox-export":
        out = ingest_sandbox_export(args.input, local_shadow_dir=args.shadow_dir)
    elif args.cmd == "validate-preference-batch":
        rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
        out = validate_preference_records(rows)
    elif args.cmd == "validate-trajectory":
        out = validate_behavioral_trajectory(json.loads(args.input.read_text(encoding="utf-8-sig")))
    else:
        raise ValueError(args.cmd)

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("valid", True) is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
