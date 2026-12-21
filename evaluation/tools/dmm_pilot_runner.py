#!/usr/bin/env python3
"""DMM Shadow Mode 4-Arm Pilot Runner (12 tasks x 4 arms x 3 replicates = 144 runs).

Offline planning & receipt verification tool (Pure Python Stdlib).
NEVER launches live LLM API calls autonomously; prepares deterministic blind
run manifests and prompts for user-executed trials, then validates completed
Arm D Model IR receipts and summarizes provenance-stratified results.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
EVAL_TOOLS = PROJECT_ROOT / "evaluation" / "tools"
for p in (ARCHIVE_SCRIPTS, SHARED_SCRIPTS, EVAL_TOOLS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import dmm_shadow  # noqa: E402
import eval_infra  # noqa: E402

ARMS = (
    ("A_fixed_policy", "Use current fixed HTR/BD policy rules only; do not invent new variables or modify policy constraints."),
    ("B_llm_native", "Solve using natural-language business reasoning under shared factual/obligation hard gates; do not fabricate missing numbers or probabilities."),
    ("C_llm_fixed_tools", "Solve using natural-language reasoning plus existing fixed deterministic tools (VSC gates, report_calculate, PLE); do not invent custom Model IR."),
    ("D_llm_dmm_shadow", "For quantitative, constraint, accounting, sensitivity, or decision-flip tasks, formulate a minimal Model IR v0.1 JSON bundle (dmm_shadow_finite.v0.1) referencing BD obligations, solve via dmm_shadow.py, verify the 5-status receipt (with specification-faithfulness check before trusting INFEASIBLE), then present the business conclusion. For purely qualitative visual/communication choices without formal numeric constraints, explicitly declare selective DMM bypass instead of forcing an artificial model."),
)

DEFAULT_PILOT_DIR = PROJECT_ROOT / "evaluation" / "pilots" / "dmm-shadow-pilot"


def build_pilot_plan(
    *,
    pilot_dir: Path = DEFAULT_PILOT_DIR,
    replicates: int = 3,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    tasks_path = pilot_dir / "blind-inputs.jsonl"
    rubric_path = pilot_dir / "evaluation-rubric.jsonl"
    tasks = eval_infra.load_jsonl(tasks_path)
    rubrics = {r["task_id"]: r for r in eval_infra.load_jsonl(rubric_path)}

    runs: list[dict[str, Any]] = []
    for task in tasks:
        tid = task["task_id"]
        for arm_id, arm_instruction in ARMS:
            for rep in range(1, replicates + 1):
                run_id = f"{tid}__{arm_id}__r{rep}"
                prompt_payload = {
                    "run_id": run_id,
                    "arm": arm_id,
                    "replicate": rep,
                    "task_id": tid,
                    "domain": task["domain"],
                    "source_group": task["source_group"],
                    "origin": task["origin"],
                    "instruction": arm_instruction,
                    "task_prompt": task["task"],
                    "context": task["context"],
                    "input": task["input"],
                    "rules": [
                        "Never fabricate numbers, missing intersections, or 50% probabilities for unknowns.",
                        "Separate accounting reconciliation from causal attribution.",
                        "Preserve hard obligations even when optimal solutions appear invariant.",
                    ],
                }
                prompt_hash = hashlib.sha256(
                    json.dumps(prompt_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
                ).hexdigest()
                runs.append({
                    "run_id": run_id,
                    "task_id": tid,
                    "domain": task["domain"],
                    "source_group": task["source_group"],
                    "arm": arm_id,
                    "replicate": rep,
                    "prompt_hash": prompt_hash,
                    "has_rubric": tid in rubrics,
                    "status": "pending_user_execution",
                    "prompt_payload": prompt_payload,
                })

    plan = {
        "schema_version": "htr.dmm-pilot-plan.v1",
        "maturity": "EXPERIMENTAL",
        "live_llm_executed": False,
        "task_count": len(tasks),
        "arm_count": len(ARMS),
        "replicates": replicates,
        "total_runs": len(runs),
        "inputs_sha256": eval_infra.file_sha256(tasks_path),
        "rubric_sha256": eval_infra.file_sha256(rubric_path),
        "runs": runs,
    }
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "pilot-plan-144.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return plan


def evaluate_completed_runs(runs_dir: Path) -> dict[str, Any]:
    """Verify completed run outputs and validate any Arm D Model IR bundles / receipts."""
    plan_path = runs_dir / "pilot-plan-144.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    completed_dir = runs_dir / "outputs"
    by_arm_status: dict[str, Counter[str]] = {arm: Counter() for arm, _ in ARMS}
    arm_d_receipts_valid = 0
    arm_d_receipts_needs_evidence = 0
    arm_d_selective_bypass = 0
    arm_d_receipts_invalid = 0
    errors: list[str] = []

    for run in plan["runs"]:
        arm = run["arm"]
        rid = run["run_id"]
        out_file = completed_dir / f"{rid}.json"
        if not out_file.is_file():
            by_arm_status[arm]["pending"] += 1
            continue
        rec = json.loads(out_file.read_text(encoding="utf-8-sig"))
        by_arm_status[arm]["completed"] += 1
        if arm == "D_llm_dmm_shadow":
            if rec.get("dmm_bypass_reason") and "model_bundle" not in rec:
                arm_d_selective_bypass += 1
            elif "model_bundle" in rec:
                b = rec["model_bundle"]
                receipt = dmm_shadow.solve_shadow_model(
                    b["model"],
                    b["evidence"],
                    required_obligations=b.get("required_obligations"),
                    required_evidence_refs=b.get("required_evidence_refs"),
                    bd_reference=b.get("bd_reference"),
                )
                st = receipt["statuses"]
                if st["model_status"] == "VALID":
                    arm_d_receipts_valid += 1
                elif (
                    st["evidence_status"] in {"NEEDS_EVIDENCE", "EVIDENCE_CONFLICTED"}
                    and st["model_status"] == "NOT_ASSESSED"
                    and st["release_status"] == "SHADOW_BLOCKED"
                ):
                    arm_d_receipts_valid += 1
                    arm_d_receipts_needs_evidence += 1
                else:
                    arm_d_receipts_invalid += 1
                    errors.append(f"{rid}: model_status={st['model_status']}, evidence_status={st['evidence_status']}")
            elif "receipt_path" in rec:
                info = eval_infra.inspect_unified_receipt(Path(rec["receipt_path"]))
                if info["valid"] and info["kind"] == "dmm_shadow_receipt":
                    arm_d_receipts_valid += 1
                else:
                    arm_d_receipts_invalid += 1
                    errors.append(f"{rid}: invalid receipt")

    return {
        "valid": not errors,
        "total_planned_runs": plan["total_runs"],
        "by_arm": {k: dict(v) for k, v in by_arm_status.items()},
        "arm_d_receipts_valid": arm_d_receipts_valid,
        "arm_d_receipts_needs_evidence": arm_d_receipts_needs_evidence,
        "arm_d_selective_bypass": arm_d_selective_bypass,
        "arm_d_receipts_invalid": arm_d_receipts_invalid,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-plan", help="Generate deterministic 144-run 4-arm pilot plan")
    b.add_argument("--pilot-dir", type=Path, default=DEFAULT_PILOT_DIR)
    b.add_argument("--replicates", type=int, default=3)
    b.add_argument("--output-dir", type=Path, required=True)

    e = sub.add_parser("evaluate-runs", help="Validate user-completed pilot runs and Arm D receipts")
    e.add_argument("--runs-dir", type=Path, required=True)

    args = p.parse_args(argv)
    if args.cmd == "build-plan":
        plan = build_pilot_plan(pilot_dir=args.pilot_dir, replicates=args.replicates, output_dir=args.output_dir)
        out = {k: v for k, v in plan.items() if k != "runs"}
        out["written_plan"] = str(args.output_dir / "pilot-plan-144.json")
    elif args.cmd == "evaluate-runs":
        out = evaluate_completed_runs(args.runs_dir)
    else:
        raise ValueError(args.cmd)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("valid", True) is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
