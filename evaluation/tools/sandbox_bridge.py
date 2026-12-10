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

# Curated external datasets from `how-to-find-data.md` (all 12 datasets live-audited with 4 ROI tiers).
PUBLIC_DATASET_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "dataset_id": "SlideAudit",
        "download_priority": 1,
        "roi_tier": "tier1_immediate_high_roi",
        "url": "https://github.com/zhuohaouw/SlideAudit",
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
        "dataset_id": "REIP",
        "download_priority": 2,
        "roi_tier": "tier1_immediate_high_roi",
        "url": "https://github.com/sdq/reip",
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "23,072 slides raw; 1,008 human-grouped slides; 519,415 element-pair relevance labels",
        "license": "CC0-1.0 (retain source citation)",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["PLE_layout_grouping", "PLE_element_relevance", "EDT_JSD_target_priors"],
        "caveat": "Only 1,008 slides are human-grouped; MUST split train/test by slide ID, never by element pair.",
    },
    {
        "dataset_id": "VisEval",
        "download_priority": 3,
        "roi_tier": "tier1_immediate_high_roi",
        "url": "https://github.com/microsoft/VisEval",
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "2,524 NL-to-visualization pairs across 7 chart types & 146 databases",
        "license": "MIT / public research",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["VSC_chart_generation_accuracy", "VSC_router_confusion"],
        "caveat": "Query-to-chart correctness benchmark, not human slide aesthetics.",
    },
    {
        "dataset_id": "PMo-Dataset",
        "download_priority": 4,
        "roi_tier": "tier1_immediate_high_roi",
        "url": "https://zenodo.org/records/15857589",
        "repository": "03-engineering-benchmark-repo",
        "tier": "direct_available",
        "scale": "55 process models x 9 representations; BPMN ground truth with lanes/events/gateways",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["VSC_process_fidelity", "Route_IR_stress", "BPMN_visual_pack"],
        "caveat": "Process-model semantic ground truth.",
    },
    {
        "dataset_id": "Datapoint-2M",
        "download_priority": 5,
        "roi_tier": "tier2_sandbox_algo_only",
        "url": "https://huggingface.co/datasets/datapointai/text-2-image-human-preferences-2m",
        "repository": "01-preference-repo",
        "tier": "direct_available",
        "scale": "216,116 image pairs; 2,161,160 votes (10 votes/pair); stable salted annotator hashes & trust_score",
        "license": "CC BY 4.0 (terms forbid rater re-identification; image usage subject to provider terms)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M04_ranking_algo_validation", "M05_dawid_skene_algo_validation"],
        "caveat": "Text-to-image domain; validates algorithms only in sandbox, cannot replace 300 HTR business-deck preference pairs.",
    },
    {
        "dataset_id": "OpenBandit",
        "download_priority": 6,
        "roi_tier": "tier2_sandbox_algo_only",
        "url": "https://github.com/st-tech/zr-obp",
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
        "dataset_id": "DocLayNet",
        "download_priority": 7,
        "roi_tier": "tier2_sandbox_algo_only",
        "url": "https://github.com/DS4SD/DocLayNet",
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
        "dataset_id": "DesignPref",
        "download_priority": 8,
        "roi_tier": "tier2_author_request",
        "url": "https://arxiv.org/pdf/2511.20513",
        "repository": "01-preference-repo",
        "tier": "requires_author_request",
        "scale": "600 UI comparisons x 20 professional designers = 12,000 judgments + 1,378 reasons (alpha=0.25)",
        "license": "Academic request (CMU/MIT CSAIL authors; no public download link)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M04_personalized_preference", "M05_dawid_skene_professional_raters"],
        "caveat": "Must request dataset from authors (Dr. Yi-Hao Peng & Prof. Jeffrey P. Bigham); never count paper stats as downloaded local data.",
    },
    {
        "dataset_id": "UICrit",
        "download_priority": 9,
        "roi_tier": "tier3_low_roi_skip",
        "url": "https://github.com/google-research-datasets/uicrit",
        "repository": "01-preference-repo",
        "tier": "proxy_only",
        "scale": "1,000 mobile UI screens; 3 raters/screen; 11,344 comments",
        "license": "CC BY 4.0",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["proxy_design_critique"],
        "caveat": "Mobile UI proxy (requires RICO screenshots); public CSV lacks annotator_id and mixes human/LLM comments; low ROI for 16:9 decks.",
    },
    {
        "dataset_id": "MovieLens-32M",
        "download_priority": 10,
        "roi_tier": "tier3_low_roi_skip",
        "url": "https://grouplens.org/datasets/movielens/32m/",
        "repository": "02-behavioral-repo",
        "tier": "proxy_only",
        "scale": "32M ratings with user IDs & timestamps (1995-2023)",
        "license": "GroupLens research license (verify commercial terms separately)",
        "has_individual_annotator_id": True,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M12_long_term_drift_algo_validation"],
        "caveat": "Movie ratings proxy for testing temporal drift detection only; low immediate ROI.",
    },
    {
        "dataset_id": "MultiWOZ",
        "download_priority": 11,
        "roi_tier": "tier3_low_roi_skip",
        "url": "https://www.repository.cam.ac.uk/items/b7b18f5f-9316-4d8f-ba8a-2fc67556c8cd",
        "repository": "02-behavioral-repo",
        "tier": "proxy_only",
        "scale": "9,855 multi-turn task-oriented hotel/restaurant dialogues with dialogue-state labels",
        "license": "MIT / Cambridge research release",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M11_dialogue_state_proxy"],
        "caveat": "Lacks BD decision-flip & inquiry-cost semantics; skip unless specifically benchmarking generic dialogue state tracking.",
    },
    {
        "dataset_id": "WebArena-Human-Trajectories",
        "download_priority": 12,
        "roi_tier": "tier3_low_roi_skip",
        "url": "https://github.com/web-arena-x/webarena/tree/main/resources",
        "repository": "02-behavioral-repo",
        "tier": "proxy_only",
        "scale": "179 human web-navigation trajectories (78.24% success)",
        "license": "Apache-2.0 / research",
        "has_individual_annotator_id": False,
        "can_unlock_htr_production_preference": False,
        "suitable_for": ["M09_M10_loop_and_stop_method_validation"],
        "caveat": "Web-task Playwright trajectories; far from PPT Author->Audit->Revise loop; low immediate ROI.",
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
    prefs_per_case: dict[str, set[str]] = {}
    seen_case_reviewer: set[tuple[str, str]] = set()
    hard_gate_failed_cases = 0
    valid_judgments = 0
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
            continue
        if not REVIEWER_RE.match(rid):
            errors.append(f"row[{idx}]: reviewer_id must be anonymized R-* token, got {rid!r}")
            continue
        if (cid, rid) in seen_case_reviewer:
            errors.append(f"row[{idx}]: duplicate rating by {rid} on {cid}")
            continue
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
            continue
        # Stage 1 -> Stage 2 non-compensatory rule: factually/obligationally broken slide cannot win preference!
        if not hg_pass and pref in {"A_better", "B_better"}:
            hard_gate_failed_cases += 1
            errors.append(
                f"row[{idx}] ({cid}/{rid}): hard_gate failed (factual/obligation/visual gate false) "
                f"but preference={pref!r} promoted a winner; must mark 'both_unacceptable' or gate-reject first"
            )
            continue
        seen_case_reviewer.add((cid, rid))
        unique_cases.add(cid)
        unique_reviewers.add(rid)
        raters_per_case.setdefault(cid, set()).add(rid)
        prefs_per_case.setdefault(cid, set()).add(pref)
        pref_counts[pref] += 1
        valid_judgments += 1

    cases_with_3plus_raters = sum(1 for rset in raters_per_case.values() if len(rset) >= 3)
    disagreement_cases = sum(1 for pset in prefs_per_case.values() if len(pset) > 1)
    coverage_ratio = round(cases_with_3plus_raters / len(unique_cases), 4) if unique_cases else 0.0
    return {
        "valid": not errors,
        "total_raw_judgments": len(records),
        "total_valid_judgments": valid_judgments,
        "independent_cases": len(unique_cases),
        "independent_reviewers": len(unique_reviewers),
        "cases_with_3plus_independent_reviewers": cases_with_3plus_raters,
        "per_case_3reviewer_coverage_ratio": coverage_ratio,
        "disagreement_cases": disagreement_cases,
        "hard_gate_failed_cases": hard_gate_failed_cases,
        "preference_distribution": dict(sorted(pref_counts.items())),
        "unlock_readiness": {
            "m04_300_independent_pairs": len(unique_cases) >= 300 and not errors,
            "m05_3_independent_reviewers": (
                len(unique_reviewers) >= 3
                and cases_with_3plus_raters > 0
                and cases_with_3plus_raters == len(unique_cases)
                and not errors
            ),
            "m05_3_independent_reviewers_on_shared_cases": (
                len(unique_reviewers) >= 3
                and cases_with_3plus_raters > 0
                and cases_with_3plus_raters == len(unique_cases)
                and not errors
            ),
            "m05_full_300x3_gold_gate": (
                len(unique_reviewers) >= 3
                and cases_with_3plus_raters >= 300
                and not errors
            ),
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
    target_mod = str(raw.get("target_module") or "")
    target_mat = str(raw.get("target_maturity") or "RESEARCH")
    no_fit_eval_modes = {
        "zero_shot_router_eval_no_training_fit",
        "deterministic_algorithm_stress_no_training_fit",
    }
    for idx, ds in enumerate(datasets):
        if not isinstance(ds, dict):
            errors.append(f"datasets_used[{idx}] must be object")
            continue
        is_no_fit_eval = (
            ds.get("evaluation_mode") in no_fit_eval_modes
            and target_mat != "PRODUCTION"
            and raw.get("artifact_kind") != "visual_policy_shadow_weights"
        )
        if ds.get("split_grouped_by_source") is not True and not is_no_fit_eval:
            errors.append(f"datasets_used[{idx}] ({ds.get('dataset_id')}): split_grouped_by_source must be true (prevents slide/group leakage)")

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


RUN_ALL_SMOKE_SCRIPT = '''#!/usr/bin/env python3
"""Run all 4 Tier-1 sandbox runners on bundled real-schema smoke samples and emit 4 signed htr.sandbox-export.v1 packets."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--htr-scripts", type=Path, required=True, help="Path to HTR skill-src/how-to-report/scripts")
    ap.add_argument("--out-dir", type=Path, default=None, help="Output directory for signed export packets")
    args = ap.parse_args()

    kit_root = Path(__file__).resolve().parent
    runners = kit_root / "runners"
    samples = kit_root / "smoke_samples"
    out_dir = args.out_dir or (kit_root / "smoke_exports")
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = [
        ("slideaudit", [sys.executable, str(runners / "run_slideaudit_calibration.py"), "--annotations-dir", str(samples / "slideaudit_annotations"), "--output", str(out_dir / "slideaudit-smoke-export.json")]),
        ("reip", [sys.executable, str(runners / "run_reip_layout_priors.py"), "--input", str(samples / "reip_slides.json"), "--output", str(out_dir / "reip-smoke-export.json")]),
        ("viseval", [sys.executable, str(runners / "run_viseval_router_eval.py"), "--input", str(samples / "viseval_queries.json"), "--htr-scripts", str(args.htr_scripts), "--output", str(out_dir / "viseval-smoke-export.json")]),
        ("pmo", [sys.executable, str(runners / "run_pmo_route_stress.py"), "--input", str(samples / "pmo_bpmn"), "--htr-scripts", str(args.htr_scripts), "--output", str(out_dir / "pmo-smoke-export.json")]),
    ]
    results = {}
    for name, cmd in jobs:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise SystemExit(f"runner {name} failed: {proc.stderr or proc.stdout}")
        results[name] = json.loads(proc.stdout.strip())
    print(json.dumps({"valid": True, "exports": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

README_SANDBOX = """# HTR Sandbox Training & Calibration Kit (v0.37)

Runs heavy offline analysis / training inside an isolated external sandbox, then exports SHA-256 signed
`htr.sandbox-export.v1` JSON packets back to local HTR (`sandbox_bridge.py ingest-sandbox-export`).

## Priority Order (Tier-1 Immediate High-ROI Datasets)

1. **SlideAudit** (`https://github.com/zhuohaouw/SlideAudit`) -> `runners/run_slideaudit_calibration.py`
   ```bash
   python runners/run_slideaudit_calibration.py --annotations-dir /data/SlideAudit/data/annotations --output exports/slideaudit-export.json
   ```
2. **REIP** (`https://github.com/sdq/reip`) -> `runners/run_reip_layout_priors.py`
   ```bash
   python runners/run_reip_layout_priors.py --input /data/reip/grouped_slides.json --output exports/reip-export.json
   ```
3. **VisEval** (`https://github.com/microsoft/VisEval`) -> `runners/run_viseval_router_eval.py`
   ```bash
   python runners/run_viseval_router_eval.py --input /data/VisEval/visEval_dataset/visEval.json --htr-scripts <HTR_SCRIPTS> --output exports/viseval-export.json
   ```
4. **PMo Dataset** (`https://zenodo.org/records/15857589`) -> `runners/run_pmo_route_stress.py`
   ```bash
   python runners/run_pmo_route_stress.py --input /data/PMo/bpmn --htr-scripts <HTR_SCRIPTS> --output exports/pmo-export.json
   ```

## Local Safe Ingestion (Guarded Against Tampering, Proxy Laundering & K1/K2 Violations)

```bash
python project/evaluation/tools/sandbox_bridge.py ingest-sandbox-export --input exports/<packet>.json --shadow-dir private-benchmarks/01-preference-repo/sandbox-exports
```
"""


def _write_smoke_samples(samples_dir: Path) -> list[str]:
    written: list[str] = []
    # 1. SlideAudit exact real-schema annotation sample
    sa_dir = samples_dir / "slideaudit_annotations"
    sa_dir.mkdir(parents=True, exist_ok=True)
    sa_file = sa_dir / "slide_0001.json"
    sa_file.write_text(json.dumps({
        "slide_id": "slide_0001",
        "image_dimensions": {"width": 1920, "height": 1080},
        "annotations": [
            {"design_deficiency_category": "Typography", "design_deficiency": "Improper Text Styling", "response": True, "has_strong_agreement": True, "bounding_boxes": [{"x": 145, "y": 217, "width": 802, "height": 468}]},
            {"design_deficiency_category": "Layout", "design_deficiency": "Overlapping Elements", "response": True, "has_strong_agreement": True, "bounding_boxes": [{"x": 320, "y": 410, "width": 260, "height": 180}]},
            {"design_deficiency_category": "Imagery", "design_deficiency": "Low Resolution Image", "response": True, "has_strong_agreement": False, "bounding_boxes": []},
        ],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written.append(str(sa_file))
    sa_file2 = sa_dir / "slide_0002.json"
    sa_file2.write_text(json.dumps({
        "slide_id": "slide_0002",
        "image_dimensions": {"width": 1920, "height": 1080},
        "annotations": [
            {"design_deficiency_category": "Layout", "design_deficiency": "Cluttered Layout", "response": True, "has_strong_agreement": True, "bounding_boxes": [{"x": 120, "y": 140, "width": 620, "height": 340}]},
        ],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written.append(str(sa_file2))

    # 2. REIP human-grouped slide sample (6 slides so 80/20 grouped split exercises both train & val)
    reip_slides = []
    for idx in range(6):
        reip_slides.append({
            "slide_id": f"reip_s{idx + 1:03d}",
            "canvas": {"width": 1280, "height": 720},
            "elements": [
                {"id": "e1", "group_id": "g_left", "bbox": [60, 120, 420, 220]},
                {"id": "e2", "group_id": "g_left", "bbox": [60, 236, 420, 340]},
                {"id": "e3", "group_id": "g_right", "bbox": [520, 120, 1200, 340]},
                {"id": "e4", "group_id": "g_right", "bbox": [520, 360, 1200, 560]},
            ],
        })
    reip_file = samples_dir / "reip_slides.json"
    reip_file.write_text(json.dumps(reip_slides, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written.append(str(reip_file))

    # 3. VisEval NL-to-VIS sample
    ve_items = [
        {"id": "ve1", "db_id": "sales", "query": "Show monthly revenue trend line chart from 2022 to 2025", "chart": "line"},
        {"id": "ve2", "db_id": "sales", "query": "Compare department budget ranking in a bar chart", "chart": "bar"},
        {"id": "ve3", "db_id": "ops", "query": "Plot correlation between latency and cost as a scatter plot", "chart": "scatter"},
        {"id": "ve4", "db_id": "fin", "query": "Show market share proportion across 4 regions in a pie chart", "chart": "pie"},
    ]
    ve_file = samples_dir / "viseval_queries.json"
    ve_file.write_text(json.dumps(ve_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written.append(str(ve_file))

    # 4. PMo BPMN XML sample (with forward sequence flows + return loop back-edge)
    pmo_dir = samples_dir / "pmo_bpmn"
    pmo_dir.mkdir(parents=True, exist_ok=True)
    pmo_file = pmo_dir / "sample_approval.bpmn"
    pmo_file.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL">\n'
        '  <process id="p1">\n'
        '    <startEvent id="s0" name="Submit"/>\n'
        '    <userTask id="t1" name="Dept Review"/>\n'
        '    <exclusiveGateway id="g1" name="Approved?"/>\n'
        '    <serviceTask id="t2" name="Provision"/>\n'
        '    <endEvent id="e0" name="Done"/>\n'
        '    <sequenceFlow id="f1" sourceRef="s0" targetRef="t1"/>\n'
        '    <sequenceFlow id="f2" sourceRef="t1" targetRef="g1"/>\n'
        '    <sequenceFlow id="f3" sourceRef="g1" targetRef="t2"/>\n'
        '    <sequenceFlow id="f4" sourceRef="t2" targetRef="e0"/>\n'
        '    <sequenceFlow id="f5" sourceRef="g1" targetRef="t1"/>\n'
        '  </process>\n'
        '</definitions>\n',
        encoding="utf-8",
    )
    written.append(str(pmo_file))
    return written


def export_sandbox_kit(output_dir: Path) -> dict[str, Any]:
    """Bundle 12-dataset catalog, 4 Tier-1 runners, smoke fixtures, export schema, baseline policy, and template."""
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = output_dir / "dataset-catalog.json"
    catalog_path.write_text(json.dumps(list(PUBLIC_DATASET_CATALOG), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    template_path = output_dir / "sandbox_train_template.py"
    template_path.write_text(SANDBOX_TRAIN_TEMPLATE, encoding="utf-8")
    smoke_runner_path = output_dir / "run_all_smoke.py"
    smoke_runner_path.write_text(RUN_ALL_SMOKE_SCRIPT, encoding="utf-8")
    readme_path = output_dir / "README_SANDBOX.md"
    readme_path.write_text(README_SANDBOX, encoding="utf-8")
    copied = [str(catalog_path), str(template_path), str(smoke_runner_path), str(readme_path)]

    # Copy all 4 Tier-1 runners
    runners_src = PROJECT_ROOT / "evaluation" / "tools" / "sandbox_runners"
    runners_dst = output_dir / "runners"
    runners_dst.mkdir(parents=True, exist_ok=True)
    bundled_runners: list[str] = []
    if runners_src.is_dir():
        for rfile in sorted(runners_src.glob("run_*.py")):
            dst = runners_dst / rfile.name
            dst.write_bytes(rfile.read_bytes())
            copied.append(str(dst))
            bundled_runners.append(rfile.name)

    copied.extend(_write_smoke_samples(output_dir / "smoke_samples"))

    for src in (
        POLICY_PATH,
        PROJECT_ROOT / "evaluation" / "schemas" / "sandbox-export.schema.json",
        PROJECT_ROOT / "evaluation" / "deferred-work-registry.yaml",
    ):
        if src.is_file():
            dst = output_dir / src.name
            dst.write_bytes(src.read_bytes())
            copied.append(str(dst))
    return {
        "valid": True,
        "output_dir": str(output_dir),
        "dataset_count": len(PUBLIC_DATASET_CATALOG),
        "bundled_runners": bundled_runners,
        "files": copied,
    }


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
