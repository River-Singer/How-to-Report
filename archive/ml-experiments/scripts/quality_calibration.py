#!/usr/bin/env python3
"""AKR-06 Multi-Objective Quality Pareto, Preference & Split-Language Calibration (`htr.quality-calibration.v1`, Pure Stdlib).

Implements:
1. 7D Quality Vector Q = (Q_f, Q_coverage, Q_logic, Q_audience, Q_style, Q_concise, Q_visual)
   with strict Non-Compensatory Hard Gates prior to soft Pareto frontier ranking.
2. Preference models:
   - Contextual Bradley-Terry: P(A > B | x) = sigmoid((theta_A - theta_B) / T_L)
   - Davidson Tie Model (1970): [P(A > B), P(A ~ B), P(B > A)]
   - Plackett-Luce listwise ranking likelihood
3. Strictly Proper Calibration Metrics:
   - Brier Score, Log Loss, 10-bin Expected Calibration Error (ECE) & Reliability Bins
   - Split-language ZH / EN independent Temperature Scaling loader reading cryptographically
     verified (`payload_sha256`) `references/priors/stage3_rst_and_calibration_priors.v1.json`
     with 100% deterministic Level-1 Hard Fallback (T=1.0, nu=0.0) if absent or tampered.

Architecture invariants:
- Pure Python 3.10+ standard library; zero numpy, zero GPU, zero Agent Runtime state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent

SCHEMA_VERSION = "htr.quality-calibration.v1"
STAGE3_PRIORS_SCHEMA = "htr.stage3-priors.v1"
QUALITY_DIMS = ("Q_f", "Q_coverage", "Q_logic", "Q_audience", "Q_style", "Q_concise", "Q_visual")
DEFAULT_HARD_GATE_FLOORS = {"Q_f": 0.90, "Q_coverage": 0.70, "Q_visual": 0.65}


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-min(35.0, x))
        return 1.0 / (1.0 + z)
    z = math.exp(max(-35.0, x))
    return z / (1.0 + z)


def _discover_stage3_priors(root: Path | None = None) -> Path | None:
    cands: list[Path] = []
    if root is not None:
        b = root.resolve()
        cands.extend([
            b / "references" / "priors" / "stage3_rst_and_calibration_priors.v1.json",
            b / "shared" / "references" / "priors" / "stage3_rst_and_calibration_priors.v1.json",
        ])
    parent = SCRIPT_DIR.parent
    cands.extend([
        parent / "priors" / "stage3_rst_and_calibration_priors.v1.json",
        parent / "references" / "priors" / "stage3_rst_and_calibration_priors.v1.json",
        parent.parent / "shared" / "references" / "priors" / "stage3_rst_and_calibration_priors.v1.json",
    ])
    for c in cands:
        if c.is_file():
            return c
    return None


def load_verified_stage3_priors(
    priors_path: Path | None = None,
    *,
    root: Path | None = None,
    allow_auto_discover: bool = True,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Verify and load Stage 3 RST + Calibration prior JSON; never raises on missing/tampered files."""
    target = Path(priors_path).resolve() if priors_path is not None else None
    if target is None and allow_auto_discover:
        target = _discover_stage3_priors(root=root)

    if target is None or not target.is_file():
        return None, {
            "priors_loaded": False,
            "fallback_mode": "deterministic_identity_T1",
            "reason": "priors_file_not_found" if priors_path is not None else "no_priors_configured",
            "path": str(target) if target is not None else None,
            "payload_sha256": None,
        }
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema_version") != STAGE3_PRIORS_SCHEMA:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_identity_T1",
                "reason": "invalid_stage3_priors_schema",
                "path": str(target),
                "payload_sha256": None,
            }
        payload = data.get("payload")
        declared = str(data.get("payload_sha256") or "")
        if not isinstance(payload, dict) or len(declared) != 64:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_identity_T1",
                "reason": "missing_payload_or_sha",
                "path": str(target),
                "payload_sha256": None,
            }
        actual = canonical_sha256(payload)
        if actual != declared:
            return None, {
                "priors_loaded": False,
                "fallback_mode": "deterministic_identity_T1",
                "reason": "payload_sha256_mismatch_tampered",
                "path": str(target),
                "payload_sha256": None,
            }
        return payload, {
            "priors_loaded": True,
            "fallback_mode": "none",
            "reason": "verified_ok",
            "path": str(target),
            "payload_sha256": actual,
            "generated_at_utc": data.get("generated_at_utc"),
        }
    except (OSError, ValueError, TypeError, UnicodeError) as err:
        return None, {
            "priors_loaded": False,
            "fallback_mode": "deterministic_identity_T1",
            "reason": f"priors_load_error:{type(err).__name__}",
            "path": str(target),
            "payload_sha256": None,
        }


def resolve_language_temperature(
    language: str,
    *,
    priors_payload: dict[str, Any] | None = None,
    model_id: str | None = None,
) -> tuple[float, str]:
    """Return calibrated temperature T_L for language ('zh' | 'en') or safe T=1.0 fallback.

    When `model_id` is provided, binds calibration strictly to the registered model_id in the prior
    bundle so temperature parameters fitted on one model/feature set are never silently applied to
    an unrelated model (e.g., Davidson scores or arbitrary logits).
    """
    lang = "zh" if str(language or "").strip().lower().startswith("zh") else "en"
    if isinstance(priors_payload, dict):
        cal_block = priors_payload.get("akr06_split_language_calibration") or {}
        registered_model_id = cal_block.get("model_id") or "wpbench_7d_logreg_v1"
        if not isinstance(model_id, str) or not model_id.strip():
            return 1.0, "uncalibrated_missing_model_id"
        if model_id.strip() != str(registered_model_id):
            return 1.0, "uncalibrated_model_mismatch"
        rec = cal_block.get("recommended_temperatures") or {}
        if lang in rec and isinstance(rec[lang], (int, float)) and math.isfinite(float(rec[lang])) and float(rec[lang]) > 0.05:
            return float(rec[lang]), f"calibrated_{lang}"
    return 1.0, "fallback_identity"


def calibrate_logit(
    logit: float,
    *,
    language: str = "zh",
    temperature: float | None = None,
    priors_payload: dict[str, Any] | None = None,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Calibrate a raw preference or confidence logit using split-language Temperature Scaling."""
    if not isinstance(logit, (int, float)) or isinstance(logit, bool) or not math.isfinite(float(logit)):
        raise ValueError("logit must be a finite number")
    if temperature is not None:
        if not math.isfinite(float(temperature)) or temperature <= 0:
            raise ValueError("temperature must be a finite positive number")
        t_val, source = float(temperature), "explicit_override"
    else:
        t_val, source = resolve_language_temperature(language, priors_payload=priors_payload, model_id=model_id)
    raw_p = _sigmoid(float(logit))
    cal_p = _sigmoid(float(logit) / t_val)
    calibrated = source.startswith("calibrated_") or source == "explicit_override"
    return {
        "language": "zh" if str(language).lower().startswith("zh") else "en",
        "model_id": model_id,
        "calibrated": calibrated,
        "raw_logit": round(float(logit), 5),
        "temperature_T": round(t_val, 4),
        "temperature_source": source,
        "uncalibrated_prob": round(raw_p, 5),
        "calibrated_prob": round(cal_p, 5),
    }


def davidson_preference(
    score_a: float,
    score_b: float,
    *,
    nu: float = 0.0,
    temperature: float = 1.0,
) -> dict[str, float]:
    """Compute Bradley-Terry (nu=0) or Davidson Tie Model (nu>0) win/tie/loss probabilities."""
    if nu < 0 or temperature <= 0:
        raise ValueError("nu must be >= 0 and temperature must be > 0")
    delta = (float(score_a) - float(score_b)) / float(temperature)
    half = max(-25.0, min(25.0, 0.5 * delta))
    ea = math.exp(half)
    eb = math.exp(-half)
    z = ea + float(nu) + eb
    return {
        "p_a_wins": round(ea / z, 5),
        "p_tie": round(float(nu) / z, 5),
        "p_b_wins": round(eb / z, 5),
    }


def plackett_luce_ranking_prob(ordered_scores: list[float], *, temperature: float = 1.0) -> float:
    """Probability of observing the exact listwise ranking ordered_scores[0] > [1] > ... > [m-1]."""
    if temperature <= 0:
        raise ValueError("temperature must be > 0")
    if len(ordered_scores) <= 1:
        return 1.0
    log_p = 0.0
    scaled = [float(s) / float(temperature) for s in ordered_scores]
    for k in range(len(scaled) - 1):
        rem = scaled[k:]
        m_max = max(rem)
        denom = m_max + math.log(sum(math.exp(v - m_max) for v in rem))
        log_p += scaled[k] - denom
    return round(math.exp(log_p), 6)


def evaluate_calibration(probs: list[float], labels: list[int], *, n_bins: int = 10) -> dict[str, Any]:
    """Compute Brier Score, Log Loss, 10-bin ECE, and Reliability Diagram bins."""
    if len(probs) != len(labels) or not probs:
        raise ValueError("probs and labels must be non-empty lists of equal length")
    n = len(probs)
    brier_sum = 0.0
    ll_sum = 0.0
    bins_data: list[list[tuple[float, int]]] = [[] for _ in range(n_bins)]
    for p_raw, y_raw in zip(probs, labels):
        p = max(1e-6, min(1.0 - 1e-6, float(p_raw)))
        y = 1 if int(y_raw) != 0 else 0
        brier_sum += (p - y) ** 2
        ll_sum += -(y * math.log(p) + (1 - y) * math.log(1.0 - p))
        b_idx = min(n_bins - 1, int(p * n_bins))
        bins_data[b_idx].append((p, y))

    ece = 0.0
    reliability: list[dict[str, Any]] = []
    for idx, bucket in enumerate(bins_data):
        lo = round(idx / n_bins, 2)
        hi = round((idx + 1) / n_bins, 2)
        if not bucket:
            reliability.append({"bin": [lo, hi], "count": 0, "mean_pred": None, "empirical_rate": None})
            continue
        mean_p = sum(x[0] for x in bucket) / len(bucket)
        emp_y = sum(x[1] for x in bucket) / len(bucket)
        ece += (len(bucket) / n) * abs(emp_y - mean_p)
        reliability.append({
            "bin": [lo, hi],
            "count": len(bucket),
            "mean_pred": round(mean_p, 4),
            "empirical_rate": round(emp_y, 4),
        })
    return {
        "n": n,
        "brier_score": round(brier_sum / n, 5),
        "log_loss": round(ll_sum / n, 5),
        "ece": round(ece, 5),
        "reliability_bins": reliability,
    }


def evaluate_pareto_quality(
    candidates: list[dict[str, Any]],
    *,
    hard_gate_floors: dict[str, float] | None = None,
    score_scale: str = "unit",
) -> dict[str, Any]:
    """Apply Non-Compensatory Hard Gates first, then extract the Pareto frontier over feasible candidates.

    Each candidate dict requires:
      - `id`: str
      - `scores`: dict mapping ALL 7 QUALITY_DIMS (Q_f..Q_visual) to finite floats in [0, 1] (`score_scale='unit'`)
        or [0, 10] (`score_scale='ten'`, normalized by /10.0 against [0, 1] hard-gate floors).
      - optional `hard_gate_failures`: list[str] (explicit factual/compliance/overflow hard failures)
    """
    if score_scale not in ("unit", "ten"):
        raise ValueError(f"unsupported score_scale={score_scale!r}; expected 'unit' or 'ten'")
    scale_max = 10.0 if score_scale == "ten" else 1.0

    floors = dict(DEFAULT_HARD_GATE_FLOORS)
    if hard_gate_floors:
        floors.update(hard_gate_floors)

    feasible: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for cand in candidates:
        cid = str(cand.get("id") or "")
        scores = cand.get("scores")
        failures = list(cand.get("hard_gate_failures") or [])
        norm_vec: dict[str, float] = {}
        if not isinstance(scores, dict):
            failures.append("scores_not_a_dict")
        else:
            for d in QUALITY_DIMS:
                raw_v = scores.get(d)
                if raw_v is None or isinstance(raw_v, bool) or not isinstance(raw_v, (int, float)):
                    failures.append(f"{d}_missing_or_non_numeric({raw_v!r})")
                    continue
                fv = float(raw_v)
                if not math.isfinite(fv):
                    failures.append(f"{d}_non_finite({raw_v!r})")
                    continue
                if fv < 0.0 or fv > scale_max:
                    failures.append(f"{d}_out_of_scale({fv} not in [0,{scale_max}])")
                    continue
                norm_vec[d] = fv / scale_max

            for dim, floor in floors.items():
                if dim in norm_vec and norm_vec[dim] < float(floor) - 1e-12:
                    failures.append(f"{dim}_below_floor({norm_vec[dim]:.4f}<{floor})")

        if failures:
            rejected.append({"id": cid, "hard_gate_failures": failures})
        else:
            feasible.append({"id": cid, "scores": norm_vec})

    # Compute Pareto non-dominated frontier among feasible candidates ONLY
    frontier: list[str] = []
    dominated_by: dict[str, list[str]] = {}
    for a in feasible:
        dom_list: list[str] = []
        for b in feasible:
            if a["id"] == b["id"]:
                continue
            ge_all = all(b["scores"][d] >= a["scores"][d] - 1e-9 for d in QUALITY_DIMS)
            gt_any = any(b["scores"][d] > a["scores"][d] + 1e-9 for d in QUALITY_DIMS)
            if ge_all and gt_any:
                dom_list.append(b["id"])
        if dom_list:
            dominated_by[a["id"]] = sorted(dom_list)
        else:
            frontier.append(a["id"])

    return {
        "schema_version": SCHEMA_VERSION,
        "policy": "non_compensatory_hard_gates_before_pareto",
        "score_scale": score_scale,
        "hard_gate_floors": floors,
        "feasible_ids": [c["id"] for c in feasible],
        "pareto_frontier_ids": sorted(frontier),
        "dominated_feasible": dominated_by,
        "hard_gate_rejected": rejected,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=None)
    p.add_argument("--priors", type=Path, default=None)
    p.add_argument("--no-priors", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    cal = sub.add_parser("calibrate", help="Calibrate a raw preference/confidence logit by language (ZH/EN)")
    cal.add_argument("--logit", type=float, required=True)
    cal.add_argument("--language", default="zh")
    cal.add_argument("--model-id", default=None, help="Source model_id (must match prior model_id to apply T_L)")

    dav = sub.add_parser("davidson", help="Compute Davidson tie-aware preference probabilities")
    dav.add_argument("--score-a", type=float, required=True)
    dav.add_argument("--score-b", type=float, required=True)
    dav.add_argument("--nu", type=float, default=None)
    dav.add_argument("--temperature", type=float, default=None, help="Explicit temperature override (defaults to 1.0; never cross-applies WP-Bench T_L)")
    dav.add_argument("--language", default="en")

    par = sub.add_parser("pareto", help="Evaluate 7D quality candidates with non-compensatory hard gates + Pareto frontier")
    par.add_argument("--input", type=Path, required=True, help="JSON file with list of candidate quality objects")
    par.add_argument("--score-scale", choices=("unit", "ten"), default="unit")

    sub.add_parser("status", help="Inspect Stage 3 empirical calibration prior verification status")

    args = p.parse_args(argv)
    try:
        if args.no_priors:
            payload, st = None, {"priors_loaded": False, "fallback_mode": "deterministic_identity_T1", "reason": "disabled_by_caller"}
        else:
            payload, st = load_verified_stage3_priors(args.priors, root=args.root, allow_auto_discover=True)

        if args.cmd == "status":
            out = {"schema_version": SCHEMA_VERSION, "prior_status": st}
        elif args.cmd == "calibrate":
            out = {
                "schema_version": SCHEMA_VERSION,
                "prior_status": st,
                **calibrate_logit(args.logit, language=args.language, priors_payload=payload, model_id=args.model_id),
            }
        elif args.cmd == "davidson":
            if args.temperature is not None:
                t_val, t_src = float(args.temperature), "explicit_override"
            else:
                # Never cross-apply WP-Bench logistic temperature to HelpSteer2 Davidson logits
                t_val, t_src = 1.0, "uncalibrated_cross_model_guard"
            nu_val = args.nu
            if nu_val is None:
                nu_val = float((payload or {}).get("akr06_helpsteer2_davidson_model", {}).get("davidson_tie_nu", 0.0))
            out = {
                "schema_version": SCHEMA_VERSION,
                "prior_status": st,
                "nu_used": round(nu_val, 4),
                "temperature_used": round(t_val, 4),
                "temperature_source": t_src,
                **davidson_preference(args.score_a, args.score_b, nu=nu_val, temperature=t_val),
            }
        elif args.cmd == "pareto":
            cands = json.loads(args.input.read_text(encoding="utf-8-sig"))
            out = evaluate_pareto_quality(
                cands if isinstance(cands, list) else cands.get("candidates", []),
                score_scale=args.score_scale,
            )
        else:
            raise ValueError(args.cmd)
        sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as err:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(err)}, ensure_ascii=False) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
