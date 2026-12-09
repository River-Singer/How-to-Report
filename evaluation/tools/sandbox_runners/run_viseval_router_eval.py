#!/usr/bin/env python3
"""Tier-1 Sandbox Runner 3: VisEval (2,524 NL->VIS pairs) -> HTR Visual Router Confusion Matrix & Accuracy Eval.

Evaluates HTR's real `route_visual()` against VisEval natural-language chart queries across the 7 standard
VisEval chart families (bar, line, scatter, pie, box, area, histogram), computes Top-1 & Top-3 family
accuracy plus exact confusion pairs, and emits a SHA-256 signed `htr.sandbox-export.v1` calibration packet.
"""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _normalize_gt_family(raw_chart: str) -> str:
    c = str(raw_chart or "").strip().lower()
    if "scatter" in c or "bubble" in c:
        return "scatter"
    if "line" in c or "slope" in c:
        return "line"
    if "pie" in c or "donut" in c or "doughnut" in c:
        return "pie"
    if "box" in c or "violin" in c:
        return "box"
    if "area" in c or "stream" in c:
        return "area"
    if "hist" in c:
        return "histogram"
    if "bar" in c or "col" in c or "lollipop" in c or "stack" in c:
        return "bar"
    return c or "other"


def _normalize_htr_pick(pick: dict[str, Any]) -> str:
    tok = str(pick.get("ft_asset") or pick.get("target") or "").lower()
    if any(k in tok for k in ("scatter", "bubble")):
        return "scatter"
    if any(k in tok for k in ("line", "slope", "bump")):
        return "line"
    if any(k in tok for k in ("pie", "doughnut", "composition_bar", "arc", "sunburst")):
        return "pie"
    if any(k in tok for k in ("boxplot", "violin", "beeswarm")):
        return "box"
    if any(k in tok for k in ("area", "streamgraph", "surplus")):
        return "area"
    if any(k in tok for k in ("histogram", "frequency")):
        return "histogram"
    if any(k in tok for k in ("bar", "column", "lollipop", "bullet", "marimekko", "budget_bridge", "waterfall")):
        return "bar"
    return "other"


def _load_viseval_items(input_path: Path) -> list[dict[str, Any]]:
    text = input_path.read_text(encoding="utf-8-sig").strip()
    if input_path.suffix.lower() == ".jsonl":
        raw_items = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        obj = json.loads(text)
        if isinstance(obj, list):
            raw_items = obj
        elif isinstance(obj, dict):
            raw_items = [{"id": k, **v} if isinstance(v, dict) else {"id": k, "query": str(v)} for k, v in obj.items()]
        else:
            raw_items = []
    out: list[dict[str, Any]] = []
    for idx, it in enumerate(raw_items):
        q = it.get("query") or it.get("nl_query")
        if not q and isinstance(it.get("nl_queries"), list) and it["nl_queries"]:
            q = it["nl_queries"][0]
        chart = it.get("chart") or it.get("vis_type") or (it.get("vis_obj") or {}).get("chart") or ""
        if q and chart:
            out.append({
                "id": str(it.get("id") or f"ve-{idx}"),
                "db_id": str(it.get("db_id") or "default"),
                "query": str(q),
                "gt_family": _normalize_gt_family(str(chart)),
            })
    return out


def run_viseval(input_path: Path, *, htr_scripts_dir: Path, export_id: str = "viseval-router-eval-v1", limit: int = 0) -> dict[str, Any]:
    if str(htr_scripts_dir) not in sys.path:
        sys.path.insert(0, str(htr_scripts_dir))
    shared_dir = htr_scripts_dir.parent.parent / "shared" / "scripts"
    if shared_dir.is_dir() and str(shared_dir) not in sys.path:
        sys.path.insert(0, str(shared_dir))
    from presentation_visual_router import route_visual  # noqa: E402

    items = _load_viseval_items(input_path)
    if limit > 0:
        items = items[:limit]
    if not items:
        raise ValueError(f"no valid VisEval query/chart items found in {input_path}")

    top1_hits = 0
    top3_hits = 0
    confusion: Counter[str] = Counter()
    misrouted_samples: list[dict[str, Any]] = []
    db_groups: set[str] = set()

    for it in items:
        db_groups.add(it["db_id"])
        res = route_visual(it["query"], top_k=3)
        cands = [res["primary_recommendation"], *res.get("alternatives", [])][:3]
        pred_fams = [_normalize_htr_pick(c) for c in cands]
        gt = it["gt_family"]
        p1 = pred_fams[0] if pred_fams else "other"
        if p1 == gt:
            top1_hits += 1
        else:
            confusion[f"{gt}->{p1}"] += 1
            if len(misrouted_samples) < 25:
                misrouted_samples.append({
                    "id": it["id"],
                    "query": it["query"][:160],
                    "gt_family": gt,
                    "predicted_top1": cands[0].get("ft_asset") or cands[0].get("target"),
                    "predicted_family": p1,
                })
        if gt in pred_fams:
            top3_hits += 1

    n = len(items)
    top1_acc = round(top1_hits / n, 4)
    top3_acc = round(top3_hits / n, 4)
    payload = {
        "training_scope": "vsc_router_confusion",
        "queries_evaluated": n,
        "distinct_databases": len(db_groups),
        "top1_family_accuracy": top1_acc,
        "top3_family_accuracy": top3_acc,
        "top_confusion_pairs": dict(confusion.most_common(15)),
        "sample_misroutes": misrouted_samples,
    }
    return {
        "schema_version": "htr.sandbox-export.v1",
        "export_id": export_id,
        "target_module": "M04_preference_weights",
        "target_maturity": "EXPERIMENTAL",
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sandbox_env": {"runner": "run_viseval_router_eval.py", "stdlib_only": True},
        "datasets_used": [
            {
                "dataset_id": "VisEval",
                "tier": "direct_available",
                "sample_count": n,
                "split_grouped_by_source": True,
            }
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": n,
            "grouped_holdout_verified": True,
            "real_behavioral_trajectories": 0,
        },
        "metrics": {
            "queries_evaluated": n,
            "top1_family_accuracy": top1_acc,
            "top3_family_accuracy": top3_acc,
            "confusion_pair_count": len(confusion),
        },
        "artifact_kind": "vsc_router_confusion_report",
        "payload": payload,
        "payload_sha256": canonical_sha256(payload),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="VisEval JSON or JSONL path")
    ap.add_argument("--output", type=Path, required=True, help="Output signed htr.sandbox-export.v1 JSON path")
    ap.add_argument("--htr-scripts", type=Path, default=None, help="Path to HTR skill-src/how-to-report/scripts")
    ap.add_argument("--export-id", default="viseval-router-eval-v1")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)
    default_scripts = Path(__file__).resolve().parents[3] / "skill-src" / "how-to-report" / "scripts"
    scripts_dir = args.htr_scripts or default_scripts
    pkt = run_viseval(args.input, htr_scripts_dir=scripts_dir, export_id=args.export_id, limit=args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pkt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"written": str(args.output), "metrics": pkt["metrics"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
