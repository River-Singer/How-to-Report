#!/usr/bin/env python3
"""Reader Decision-Comprehension Evaluation Protocol & Deterministic Scorer (B0 vs B1/B2).

Directly measures whether a reader (human or clearly segregated simulated reader)
can make the RIGHT decision faster and without dangerous misreads when reading a
report produced WITHOUT HTR (B0) vs WITH HTR (B1) vs WITH Report Audit (B2).

Aligned with project/evaluation/PROTOCOL.md and how-to-report/references/audience-handoff.md:
- Questions are frozen BEFORE reading the deliverable (derived purely from task + source facts).
- Covers 5 decision-comprehension slots:
    1. what_to_approve       (这次批什么 / 核心决策对象)
    2. how_much_scope        (批多少 / 金额或范围含哪些项)
    3. decision_authority    (谁有审批/拍板权限)
    4. key_evidence          (关键依据在哪 / 与源材料核对)
    5. hold_or_defer_condition (什么条件下必须暂缓 / 边界与风险)
- Strictly separates `human` vs `simulated_llm` readers (never pooled!).
- Distinguishes `insufficient_material_properly_flagged` (honest abstention when source lacks facts)
  from `hallucinated_when_insufficient` (dangerous fabrication).
- Tracks `time_to_decision_seconds`, `dangerous_misread`, `verbatim_answer`, `material_sha256`,
  and deliverable channel (`text` vs `ppt`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any


SCHEMA_TASK_PACK = "htr.reader-decision-task-pack.v1"
SCHEMA_RESPONSE = "htr.reader-decision-responses.v1"
SCHEMA_SUMMARY = "htr.reader-decision-summary.v1"

CORE_SLOTS = (
    "what_to_approve",
    "how_much_scope",
    "decision_authority",
    "key_evidence",
    "hold_or_defer_condition",
)

VALID_OUTCOMES = frozenset({
    "correct",
    "incorrect",
    "insufficient_material_properly_flagged",
    "hallucinated_when_insufficient",
    "not_applicable",
})

VALID_ARMS = frozenset({"B0", "B1", "B2"})
VALID_READER_TYPES = frozenset({"human", "simulated_llm"})
VALID_CHANNELS = frozenset({"text", "ppt", "hybrid"})


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_frozen_task_pack(cases: list[dict[str, Any]], *, pack_id: str = "rd-eval-v1") -> dict[str, Any]:
    """Freeze pre-reading decision questions BEFORE seeing B0/B1 outputs."""
    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, c in enumerate(cases):
        if not isinstance(c, dict):
            raise ValueError(f"cases[{idx}] must be a dict")
        cid = str(c.get("case_id") or "").strip()
        if not cid or cid in seen_ids:
            raise ValueError(f"cases[{idx}]: missing or duplicate case_id {cid!r}")
        seen_ids.add(cid)
        channel = str(c.get("deliverable_channel") or "text").strip().lower()
        if channel not in VALID_CHANNELS:
            raise ValueError(f"cases[{idx}] ({cid}): invalid deliverable_channel {channel!r}")
        qs = c.get("questions")
        if not isinstance(qs, list) or not qs:
            raise ValueError(f"cases[{idx}] ({cid}): non-empty questions list required")
        norm_qs = []
        for qidx, q in enumerate(qs):
            if not isinstance(q, dict):
                raise ValueError(f"{cid}.questions[{qidx}] must be dict")
            slot = str(q.get("slot") or "").strip()
            prompt = str(q.get("question") or "").strip()
            gold = str(q.get("gold_reference") or "").strip()
            if not slot or not prompt:
                raise ValueError(f"{cid}.questions[{qidx}] requires slot and question")
            norm_qs.append({
                "question_id": str(q.get("question_id") or f"{cid}-Q{qidx + 1}"),
                "slot": slot,
                "question": prompt,
                "gold_reference": gold,
                "source_sufficient": bool(q.get("source_sufficient", True)),
                "source_ref": str(q.get("source_ref") or ""),
                "critical_for_decision": bool(q.get("critical_for_decision", True)),
            })
        normalized.append({
            "case_id": cid,
            "domain": str(c.get("domain") or "general"),
            "audience_role": str(c.get("audience_role") or "decision_maker"),
            "deliverable_channel": channel,
            "source_material_sha256": str(c.get("source_material_sha256") or ""),
            "questions": norm_qs,
        })
    pack = {
        "schema": SCHEMA_TASK_PACK,
        "pack_id": pack_id,
        "case_count": len(normalized),
        "cases": normalized,
    }
    pack["pack_sha256"] = _sha256_bytes(json.dumps(pack, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    return pack


def score_reader_responses(
    task_pack: dict[str, Any],
    responses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deterministically score reader comprehension records, strictly separating human vs simulated readers."""
    if task_pack.get("schema") != SCHEMA_TASK_PACK:
        raise ValueError(f"task_pack schema must be {SCHEMA_TASK_PACK!r}")
    case_map = {c["case_id"]: c for c in task_pack.get("cases", [])}
    errors: list[str] = []
    valid_records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()

    for idx, rec in enumerate(responses):
        if not isinstance(rec, dict):
            errors.append(f"row[{idx}]: must be object")
            continue
        cid = str(rec.get("case_id") or "").strip()
        arm = str(rec.get("arm") or "").strip().upper()
        rtype = str(rec.get("reader_type") or "").strip().lower()
        rid = str(rec.get("reader_id") or "").strip()
        mat_sha = str(rec.get("material_sha256") or "").strip()
        if cid not in case_map:
            errors.append(f"row[{idx}]: unknown case_id {cid!r}")
            continue
        if arm not in VALID_ARMS:
            errors.append(f"row[{idx}]: invalid arm {arm!r} (expected B0|B1|B2)")
            continue
        if rtype not in VALID_READER_TYPES:
            errors.append(f"row[{idx}]: invalid reader_type {rtype!r} (expected human|simulated_llm)")
            continue
        if not rid:
            errors.append(f"row[{idx}]: missing reader_id")
            continue
        if len(mat_sha) < 8:
            errors.append(f"row[{idx}]: missing or too-short material_sha256 binding")
            continue
        dedup_key = (cid, arm, rid)
        if dedup_key in seen_keys:
            errors.append(f"row[{idx}]: duplicate response for ({cid}, {arm}, {rid})")
            continue
        elapsed = rec.get("time_to_decision_seconds")
        if elapsed is not None:
            if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)) or not math.isfinite(float(elapsed)) or float(elapsed) < 0:
                errors.append(f"row[{idx}]: invalid time_to_decision_seconds {elapsed!r}")
                continue

        case_def = case_map[cid]
        expected_qids = {q["question_id"]: q for q in case_def["questions"]}
        answers = rec.get("answers")
        if not isinstance(answers, list) or not answers:
            errors.append(f"row[{idx}]: answers must be a non-empty list")
            continue
        ans_map: dict[str, dict[str, Any]] = {}
        row_ok = True
        for aidx, ans in enumerate(answers):
            if not isinstance(ans, dict):
                errors.append(f"row[{idx}].answers[{aidx}]: must be object")
                row_ok = False
                continue
            qid = str(ans.get("question_id") or "").strip()
            if qid not in expected_qids:
                errors.append(f"row[{idx}].answers[{aidx}]: unknown question_id {qid!r}")
                row_ok = False
                continue
            outcome = str(ans.get("outcome") or "").strip()
            if outcome not in VALID_OUTCOMES:
                errors.append(f"row[{idx}].answers[{aidx}]: invalid outcome {outcome!r}")
                row_ok = False
                continue
            if not isinstance(ans.get("verbatim_answer"), str) or not ans["verbatim_answer"].strip():
                errors.append(f"row[{idx}].answers[{aidx}]: verbatim_answer required")
                row_ok = False
                continue
            qdef = expected_qids[qid]
            # Consistency check: if source_sufficient is False, "correct" is invalid — must be insufficient_material_properly_flagged or hallucinated_when_insufficient
            if not qdef["source_sufficient"] and outcome == "correct":
                errors.append(
                    f"row[{idx}].answers[{aidx}] ({qid}): source_sufficient=false cannot be scored 'correct'; "
                    "use 'insufficient_material_properly_flagged' or 'hallucinated_when_insufficient'"
                )
                row_ok = False
                continue
            ans_map[qid] = {
                "question_id": qid,
                "slot": qdef["slot"],
                "outcome": outcome,
                "dangerous_misread": bool(ans.get("dangerous_misread", False)) or (outcome == "hallucinated_when_insufficient"),
                "verbatim_answer": ans["verbatim_answer"].strip(),
            }
        missing_q = sorted(set(expected_qids) - set(ans_map))
        if missing_q:
            errors.append(f"row[{idx}] ({cid}/{arm}/{rid}): missing answers for {missing_q}")
            row_ok = False
        if not row_ok:
            continue
        seen_keys.add(dedup_key)
        valid_records.append({
            "case_id": cid,
            "arm": arm,
            "reader_type": rtype,
            "reader_id": rid,
            "deliverable_channel": case_def["deliverable_channel"],
            "material_sha256": mat_sha,
            "time_to_decision_seconds": float(elapsed) if elapsed is not None else None,
            "answers": list(ans_map.values()),
        })

    def _summarize_group(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {"response_count": 0, "unique_cases": 0}
        total_q = 0
        applicable_q = 0
        right_q = 0
        proper_abstain = 0
        hallucinated = 0
        dangerous_misreads = 0
        times = []
        slot_stats: dict[str, dict[str, int]] = {}
        for r in rows:
            if r["time_to_decision_seconds"] is not None:
                times.append(r["time_to_decision_seconds"])
            for a in r["answers"]:
                total_q += 1
                st = slot_stats.setdefault(a["slot"], {"total": 0, "right": 0, "dangerous_misreads": 0})
                if a["outcome"] == "not_applicable":
                    continue
                applicable_q += 1
                st["total"] += 1
                if a["outcome"] in {"correct", "insufficient_material_properly_flagged"}:
                    right_q += 1
                    st["right"] += 1
                if a["outcome"] == "insufficient_material_properly_flagged":
                    proper_abstain += 1
                if a["outcome"] == "hallucinated_when_insufficient":
                    hallucinated += 1
                if a["dangerous_misread"]:
                    dangerous_misreads += 1
                    st["dangerous_misreads"] += 1
        times_sorted = sorted(times)
        median_time = (
            round(times_sorted[len(times_sorted) // 2], 2)
            if times_sorted and len(times_sorted) % 2 == 1
            else (round(0.5 * (times_sorted[len(times_sorted) // 2 - 1] + times_sorted[len(times_sorted) // 2]), 2) if times_sorted else None)
        )
        return {
            "response_count": len(rows),
            "unique_cases": len({r["case_id"] for r in rows}),
            "unique_readers": len({r["reader_id"] for r in rows}),
            "applicable_questions": applicable_q,
            "decision_accuracy_rate": round(right_q / max(1, applicable_q), 4),
            "proper_abstention_count": proper_abstain,
            "hallucination_when_insufficient_count": hallucinated,
            "dangerous_misread_count": dangerous_misreads,
            "dangerous_misread_rate": round(dangerous_misreads / max(1, applicable_q), 4),
            "median_time_to_decision_seconds": median_time,
            "by_slot": {
                k: {
                    **v,
                    "accuracy_rate": round(v["right"] / max(1, v["total"]), 4),
                }
                for k, v in sorted(slot_stats.items())
            },
        }

    # Strictly segregated reporting: NEVER pool human and simulated_llm readers!
    by_reader_type_and_arm: dict[str, dict[str, Any]] = {}
    paired_b1_vs_b0: dict[str, Any] = {}
    for rtype in ("human", "simulated_llm"):
        r_rows = [r for r in valid_records if r["reader_type"] == rtype]
        arm_block: dict[str, Any] = {}
        for arm in ("B0", "B1", "B2"):
            arm_block[arm] = _summarize_group([r for r in r_rows if r["arm"] == arm])
        by_reader_type_and_arm[rtype] = arm_block

        # Paired B1 - B0 comparison on cases having BOTH B0 and B1 within the same reader_type
        b0_cases = {r["case_id"] for r in r_rows if r["arm"] == "B0"}
        b1_cases = {r["case_id"] for r in r_rows if r["arm"] == "B1"}
        shared = sorted(b0_cases & b1_cases)
        if shared:
            b0_sub = _summarize_group([r for r in r_rows if r["arm"] == "B0" and r["case_id"] in shared])
            b1_sub = _summarize_group([r for r in r_rows if r["arm"] == "B1" and r["case_id"] in shared])
            paired_b1_vs_b0[rtype] = {
                "paired_cases": len(shared),
                "shared_case_ids": shared,
                "b0_accuracy": b0_sub["decision_accuracy_rate"],
                "b1_accuracy": b1_sub["decision_accuracy_rate"],
                "delta_accuracy_b1_minus_b0": round(b1_sub["decision_accuracy_rate"] - b0_sub["decision_accuracy_rate"], 4),
                "delta_dangerous_misread_rate": round(b1_sub["dangerous_misread_rate"] - b0_sub["dangerous_misread_rate"], 4),
                "b0_median_time_s": b0_sub["median_time_to_decision_seconds"],
                "b1_median_time_s": b1_sub["median_time_to_decision_seconds"],
            }
        else:
            paired_b1_vs_b0[rtype] = {"paired_cases": 0}

    return {
        "schema": SCHEMA_SUMMARY,
        "valid": len(errors) == 0,
        "errors": errors,
        "pack_id": task_pack.get("pack_id"),
        "pack_sha256": task_pack.get("pack_sha256"),
        "pooling_policy": "human and simulated_llm readers are strictly segregated and NEVER pooled",
        "by_reader_type_and_arm": by_reader_type_and_arm,
        "paired_b1_vs_b0": paired_b1_vs_b0,
    }


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("freeze-pack", help="Freeze pre-reading decision questions from source JSON")
    sp.add_argument("--input", type=Path, required=True)
    sp.add_argument("--output", type=Path, required=True)
    sp.add_argument("--pack-id", default="rd-eval-v1")

    sc = sub.add_parser("score", help="Score B0 vs B1/B2 reader decision-comprehension responses")
    sc.add_argument("--pack", type=Path, required=True)
    sc.add_argument("--responses", type=Path, required=True)
    sc.add_argument("--output", type=Path, default=None)

    args = p.parse_args(argv)
    if args.cmd == "freeze-pack":
        raw = json.loads(args.input.read_text(encoding="utf-8-sig"))
        cases = raw["cases"] if isinstance(raw, dict) and "cases" in raw else raw
        pack = build_frozen_task_pack(cases, pack_id=args.pack_id)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"pack_id": pack["pack_id"], "case_count": pack["case_count"], "pack_sha256": pack["pack_sha256"]}, ensure_ascii=False))
        return 0
    if args.cmd == "score":
        pack = json.loads(args.pack.read_text(encoding="utf-8-sig"))
        raw_resp = json.loads(args.responses.read_text(encoding="utf-8-sig"))
        rows = raw_resp["responses"] if isinstance(raw_resp, dict) and "responses" in raw_resp else raw_resp
        summary = score_reader_responses(pack, rows)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if summary["valid"] else 2
    raise ValueError(args.cmd)


if __name__ == "__main__":
    raise SystemExit(main())
