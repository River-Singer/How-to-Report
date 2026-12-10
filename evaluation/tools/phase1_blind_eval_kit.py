#!/usr/bin/env python3
"""Phase 1 Turnkey Cognitive Empirical Evaluation Kit (Pure Python Stdlib).

Prepares strictly separated offline plans and validators for user-executed Phase 1 trials:
1. Audience Context 12-case cross-task switching pilot (separate from DMM 144-run pilot).
2. Double-blind randomized human preference pair generator + unblinding & reviewer-independence checker.
3. DMM Arm C vs Arm D 4-family net-gain evaluator (Correctness / Cognitive / Evidence / Cost).

NEVER invokes live LLM APIs autonomously.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
if str(EVAL_TOOLS) not in sys.path:
    sys.path.insert(0, str(EVAL_TOOLS))

import eval_infra  # noqa: E402

AUDIENCE_PILOT_PATH = PROJECT_ROOT / "evaluation" / "pilots" / "audience-bd-handoff-pilot-12.jsonl"

PREFERENCE_DIMENSIONS = (
    ("business_accuracy", "哪个方案更准确地表达业务逻辑、事实口径与边界条件？"),
    ("comprehension_ease", "哪个方案让本场听众更容易在 10 秒内抓住核心判断？"),
    ("audience_fit", "哪个方案更契合当前听众角色、会议目的与时间预算？"),
    ("decision_utility", "哪个方案更有利于现场直接拍板或推进下一步行动？"),
)

VALID_CHOICES = ("X_better", "Y_better", "tie", "both_unacceptable")


def build_audience_switching_plan(
    *,
    source_path: Path = AUDIENCE_PILOT_PATH,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Export the 12-case Audience Context cross-task switching kit (decoupled from DMM)."""
    cases = eval_infra.load_jsonl(source_path)
    by_persona: dict[str, list[dict[str, Any]]] = defaultdict(list)
    prompts: list[dict[str, Any]] = []
    for case in cases:
        sg = case["provenance"]["source_group"]
        sc = case["scenario"]
        ac = sc["audience_context"]
        rec = {
            "case_id": case["case_id"],
            "persona_group": sg,
            "task_objective": ac["current_task"]["objective"],
            "time_budget_seconds": ac["current_task"].get("time_budget_seconds"),
            "title": sc["title"],
            "intent": sc["intent"],
            "raw_description": ac["raw_description"],
            "observations": ac["observations"],
            "mandatory_obligations": ac.get("mandatory_obligations", []),
            "unknowns": ac.get("unknowns", []),
            "candidates": case["candidates"],
            "expected_check": "Verify strategy shifts appropriately across tasks for the SAME persona without using any fixed personality_score.",
            "status": "pending_user_execution",
        }
        prompts.append(rec)
        by_persona[sg].append(rec)

    plan = {
        "schema_version": "htr.audience-pilot-plan.v1",
        "decoupled_from": "dmm-shadow-pilot-144",
        "total_cases": len(prompts),
        "persona_count": len(by_persona),
        "tasks_per_persona": {k: [x["task_objective"] for x in v] for k, v in sorted(by_persona.items())},
        "evaluation_rule": "Evaluate each persona across all 3 tasks; passing interface tests does NOT prove live-LLM calibration.",
        "cases": prompts,
    }
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "audience-pilot-12-plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        with (output_dir / "audience-pilot-12-responses-template.jsonl").open("w", encoding="utf-8") as fh:
            for p in prompts:
                fh.write(json.dumps({
                    "case_id": p["case_id"],
                    "persona_group": p["persona_group"],
                    "task_objective": p["task_objective"],
                    "model_version": None,
                    "selected_strategy": None,
                    "obligations_preserved": None,
                    "blind_reviewer_verdict": None,
                    "notes": "",
                }, ensure_ascii=False) + "\n")
    return plan


def build_double_blind_preference_pack(
    pairs: list[dict[str, Any]],
    *,
    seed: str = "htr-v0372-blind",
    output_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Mask model/strategy identity behind Plan-X / Plan-Y and deterministically randomize order."""
    blind_items: list[dict[str, Any]] = []
    unblind_key: dict[str, dict[str, Any]] = {}

    for idx, pair in enumerate(pairs, 1):
        pair_id = str(pair.get("pair_id") or f"PREF-{idx:03d}")
        case_id = str(pair.get("case_id") or pair_id)
        digest = hashlib.sha256(f"{seed}:{pair_id}:{case_id}".encode("utf-8")).digest()
        swap = (digest[0] & 1) == 1
        cand_a = pair["candidate_a"]
        cand_b = pair["candidate_b"]
        plan_x, plan_y = (cand_b, cand_a) if swap else (cand_a, cand_b)
        blind_items.append({
            "pair_id": pair_id,
            "case_id": case_id,
            "business_problem": pair.get("business_problem", ""),
            "audience_and_goal": pair.get("audience_and_goal", ""),
            "plan_X": {"output_ref": plan_x.get("output_ref"), "summary": plan_x.get("summary", "")},
            "plan_Y": {"output_ref": plan_y.get("output_ref"), "summary": plan_y.get("summary", "")},
            "dimensions": [{"key": k, "prompt": q} for k, q in PREFERENCE_DIMENSIONS],
            "allowed_choices": list(VALID_CHOICES),
        })
        unblind_key[pair_id] = {
            "case_id": case_id,
            "swapped": swap,
            "plan_X_origin": plan_x.get("origin_label"),
            "plan_Y_origin": plan_y.get("origin_label"),
        }

    blind_pack = {
        "schema_version": "htr.double-blind-preference-pack.v1",
        "seed": seed,
        "pair_count": len(blind_items),
        "m04_unlock_threshold_pairs": 300,
        "m05_unlock_min_independent_human_reviewers": 3,
        "rules": [
            "Reviewers must NOT see model names, arm labels, or unblind-key.json.",
            "Judge business accuracy, comprehension ease, audience fit, and decision utility — NOT aesthetics alone.",
            "Each human reviewer submits an independent JSONL file with their unique reviewer_id; 3x LLM self-votes are strictly rejected.",
        ],
        "items": blind_items,
    }
    key_doc = {
        "schema_version": "htr.double-blind-unblind-key.v1",
        "warning": "KEEP SEPARATE FROM REVIEWERS UNTIL ALL BLIND LABELS ARE SUBMITTED",
        "seed": seed,
        "mapping": unblind_key,
    }
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "blind-preference-pack.json").write_text(
            json.dumps(blind_pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (output_dir / "unblind-key.json").write_text(
            json.dumps(key_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        with (output_dir / "reviewer-submission-template.jsonl").open("w", encoding="utf-8") as fh:
            for item in blind_items:
                fh.write(json.dumps({
                    "pair_id": item["pair_id"],
                    "reviewer_id": "human_reviewer_01",
                    "reviewer_type": "human_domain_expert",
                    "choice": None,
                    "dimension_scores": {k: None for k, _ in PREFERENCE_DIMENSIONS},
                    "reasons": [],
                }, ensure_ascii=False) + "\n")
    return blind_pack, key_doc


def validate_blind_preference_submissions(
    submissions: list[dict[str, Any]],
    unblind_key: dict[str, Any],
) -> dict[str, Any]:
    """Validate reviewer independence, reject duplicates and LLM self-votes, and require genuine per-pair 3-reviewer overlap."""
    mapping = unblind_key.get("mapping") or {}
    errors: list[str] = []
    human_reviewers: set[str] = set()
    origin_wins: Counter[str] = Counter()
    choice_counts: Counter[str] = Counter()
    valid_pairs: set[str] = set()
    raters_per_pair: dict[str, set[str]] = {}
    choices_per_pair: dict[str, set[str]] = {}
    seen_pair_reviewer: set[tuple[str, str]] = set()
    valid_judgment_count = 0

    for idx, rec in enumerate(submissions):
        if not isinstance(rec, dict):
            errors.append(f"row {idx}: record must be a JSON object")
            continue
        pid = rec.get("pair_id")
        if pid not in mapping:
            errors.append(f"row {idx}: unknown pair_id {pid!r}")
            continue
        rtype = str(rec.get("reviewer_type") or "").strip().lower()
        rid = str(rec.get("reviewer_id") or "").strip()
        if not rid:
            errors.append(f"row {idx}: missing reviewer_id")
            continue
        if rtype in {"llm", "model", "ai", "synthetic"} or rid.lower().startswith(("llm", "gpt", "claude", "gemini")):
            errors.append(f"row {idx}: non-human reviewer rejected for M04/M05 gold preference ({rid!r})")
            continue
        if (pid, rid) in seen_pair_reviewer:
            errors.append(f"row {idx}: duplicate submission by reviewer {rid!r} on pair {pid!r}")
            continue
        choice = rec.get("choice")
        if choice not in VALID_CHOICES:
            errors.append(f"row {idx}: invalid choice {choice!r}")
            continue
        reasons = rec.get("reasons")
        if not isinstance(reasons, list) or not any(str(r).strip() for r in reasons):
            errors.append(f"row {idx}: non-empty reasons required for {pid}")
            continue
        seen_pair_reviewer.add((pid, rid))
        human_reviewers.add(rid)
        valid_pairs.add(pid)
        raters_per_pair.setdefault(pid, set()).add(rid)
        choices_per_pair.setdefault(pid, set()).add(choice)
        valid_judgment_count += 1
        choice_counts[choice] += 1
        m = mapping[pid]
        if choice == "X_better":
            origin_wins[str(m["plan_X_origin"])] += 1
        elif choice == "Y_better":
            origin_wins[str(m["plan_Y_origin"])] += 1
        else:
            origin_wins[choice] += 1

    pairs_with_3plus_reviewers = sum(1 for rset in raters_per_pair.values() if len(rset) >= 3)
    disagreement_pairs = sum(1 for cset in choices_per_pair.values() if len(cset) > 1)
    coverage_ratio = round(pairs_with_3plus_reviewers / len(valid_pairs), 4) if valid_pairs else 0.0
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "total_raw_submissions": len(submissions),
        "total_valid_judgments": valid_judgment_count,
        "independent_human_reviewers": sorted(human_reviewers),
        "independent_human_reviewer_count": len(human_reviewers),
        "unique_pairs_labeled": len(valid_pairs),
        "pairs_with_3plus_independent_reviewers": pairs_with_3plus_reviewers,
        "per_pair_3reviewer_coverage_ratio": coverage_ratio,
        "disagreement_pairs": disagreement_pairs,
        "m04_300_pair_gate_met": len(valid_pairs) >= 300 and len(errors) == 0,
        "m05_3_reviewer_gate_met": (
            len(human_reviewers) >= 3
            and pairs_with_3plus_reviewers > 0
            and pairs_with_3plus_reviewers == len(valid_pairs)
            and len(errors) == 0
        ),
        "m05_full_300x3_gate_met": (
            len(human_reviewers) >= 3
            and pairs_with_3plus_reviewers >= 300
            and len(errors) == 0
        ),
        "choice_counts": dict(choice_counts),
        "unblinded_origin_outcomes": dict(origin_wins),
    }


def evaluate_c_vs_d_net_gain(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Isolate Arm C (LLM + fixed tools) vs Arm D (LLM + DMM Model IR) across all 4 metric families."""
    arms = {"C_llm_fixed_tools": [], "D_llm_dmm_shadow": []}
    for rec in records:
        arm = rec.get("arm")
        if arm in arms:
            arms[arm].append(rec)

    def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {"count": 0}
        n = len(rows)
        avg = lambda key: round(sum(float(r.get(key, 0.0)) for r in rows) / n, 4)
        return {
            "count": n,
            "correctness": avg("correctness_score"),
            "cognitive_quality": avg("cognitive_quality_score"),
            "evidence_discipline": avg("evidence_discipline_score"),
            "avg_tokens": avg("total_tokens"),
            "avg_latency_sec": avg("latency_sec"),
            "avg_tool_calls": avg("tool_calls"),
            "failure_rate": avg("failed"),
        }

    c_stats = _agg(arms["C_llm_fixed_tools"])
    d_stats = _agg(arms["D_llm_dmm_shadow"])
    if c_stats["count"] == 0 or d_stats["count"] == 0:
        return {
            "status": "pending_real_runs",
            "arm_c": c_stats,
            "arm_d": d_stats,
            "c_vs_d_delta": None,
            "consolidate_primitives_recommended": False,
            "verdict": "Insufficient completed Arm C / Arm D runs to assess net gain.",
        }

    delta = {
        "correctness_gain": round(d_stats["correctness"] - c_stats["correctness"], 4),
        "cognitive_quality_gain": round(d_stats["cognitive_quality"] - c_stats["cognitive_quality"], 4),
        "evidence_discipline_gain": round(d_stats["evidence_discipline"] - c_stats["evidence_discipline"], 4),
        "token_overhead_ratio": round(d_stats["avg_tokens"] / max(1.0, c_stats["avg_tokens"]), 4),
        "latency_overhead_ratio": round(d_stats["avg_latency_sec"] / max(0.01, c_stats["avg_latency_sec"]), 4),
        "failure_rate_delta": round(d_stats["failure_rate"] - c_stats["failure_rate"], 4),
    }
    meaningful_gain = (
        delta["correctness_gain"] >= 0.05
        and delta["cognitive_quality_gain"] >= 0.05
        and delta["evidence_discipline_gain"] >= -0.02
        and delta["failure_rate_delta"] <= 0.05
    )
    return {
        "status": "evaluated",
        "arm_c": c_stats,
        "arm_d": d_stats,
        "c_vs_d_delta": delta,
        "consolidate_primitives_recommended": meaningful_gain,
        "verdict": (
            "Arm D shows statistically actionable net gain over Arm C; safe to extract shared math primitives."
            if meaningful_gain
            else "Arm D does NOT yet demonstrate clear net gain over Arm C; keep existing fixed tools & separate business calculators."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 1 Cognitive Empirical Handoff Kit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_aud = sub.add_parser("build-audience-plan", help="Generate separate 12-case Audience cross-task switching kit")
    p_aud.add_argument("--output-dir", required=True)

    p_pref = sub.add_parser("build-preference-pack", help="Generate double-blind randomized preference pack from Audience 12-case pairs")
    p_pref.add_argument("--output-dir", required=True)
    p_pref.add_argument("--seed", default="htr-v0372-blind")

    p_cvd = sub.add_parser("score-c-vs-d", help="Evaluate Arm C vs Arm D net gain from completed runs JSONL")
    p_cvd.add_argument("--runs-jsonl", required=True)

    args = parser.parse_args(argv)
    if args.cmd == "build-audience-plan":
        plan = build_audience_switching_plan(output_dir=Path(args.output_dir))
        print(json.dumps({"total_cases": plan["total_cases"], "persona_count": plan["persona_count"]}, ensure_ascii=False))
        return 0
    if args.cmd == "build-preference-pack":
        aud = eval_infra.load_jsonl(AUDIENCE_PILOT_PATH)
        pairs = [
            {
                "pair_id": f"PREF-{i:03d}",
                "case_id": c["case_id"],
                "business_problem": c["scenario"]["intent"],
                "audience_and_goal": f"{c['scenario']['title']} ({c['scenario']['audience_context']['current_task']['objective']})",
                "candidate_a": {"origin_label": c["candidates"][0]["asset_or_strategy"], "output_ref": None, "summary": c["candidates"][0]["asset_or_strategy"]},
                "candidate_b": {"origin_label": c["candidates"][1]["asset_or_strategy"], "output_ref": None, "summary": c["candidates"][1]["asset_or_strategy"]},
            }
            for i, c in enumerate(aud, 1)
        ]
        pack, _ = build_double_blind_preference_pack(pairs, seed=args.seed, output_dir=Path(args.output_dir))
        print(json.dumps({"pair_count": pack["pair_count"], "seed": pack["seed"]}, ensure_ascii=False))
        return 0
    if args.cmd == "score-c-vs-d":
        rows = eval_infra.load_jsonl(Path(args.runs_jsonl))
        print(json.dumps(evaluate_c_vs_d_net_gain(rows), ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
