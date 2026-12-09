#!/usr/bin/env python3
"""Tier-1 Sandbox Runner 2: REIP (1,008 human-grouped PowerPoint slides) -> PLE Layout & Whitespace Priors.

Enforces strict slide-ID grouped train/val splitting (NEVER splits element pairs across train/val).
Extracts intra-group vs inter-group distance ratios, normalized whitespace coverage, and margin quantiles
to calibrate PLE Grid Planner spacing & future EDT/JSD template target distributions.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from typing import Any


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _rect_gap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    dx = max(0.0, max(bx1 - ax2, ax1 - bx2))
    dy = max(0.0, max(by1 - ay2, ay1 - by2))
    return math.hypot(dx, dy)


def _quantile(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return round(s[idx], 4)


def _load_slides(input_path: Path) -> list[dict[str, Any]]:
    if input_path.is_dir():
        slides: list[dict[str, Any]] = []
        for fp in sorted(input_path.glob("*.json")):
            obj = json.loads(fp.read_text(encoding="utf-8-sig"))
            if isinstance(obj, list):
                slides.extend(obj)
            elif isinstance(obj, dict):
                slides.append(obj)
        return slides
    text = input_path.read_text(encoding="utf-8-sig").strip()
    if input_path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    obj = json.loads(text)
    return obj if isinstance(obj, list) else (obj.get("slides") or [obj])


def run_reip_priors(input_path: Path, *, export_id: str = "reip-ple-priors-v1") -> dict[str, Any]:
    slides = _load_slides(input_path)
    if not slides:
        raise ValueError(f"no REIP slide records loaded from {input_path}")

    # Deterministic slide-ID grouped 80/20 split (zero element-pair leakage across splits)
    train_ids: set[str] = set()
    val_ids: set[str] = set()
    intra_gaps: list[float] = []
    inter_gaps: list[float] = []
    ink_ratios: list[float] = []
    left_margins: list[float] = []
    top_margins: list[float] = []

    for idx, sl in enumerate(slides):
        sid = str(sl.get("slide_id") or sl.get("id") or f"slide-{idx}")
        bucket = int(hashlib.sha256(sid.encode("utf-8")).hexdigest()[:8], 16) % 5
        is_val = (bucket == 0 and len(slides) >= 5)
        (val_ids if is_val else train_ids).add(sid)

        elems = sl.get("elements") or []
        norm_boxes: list[tuple[str, tuple[float, float, float, float]]] = []
        for el in elems:
            bb = el.get("bbox")
            if isinstance(bb, list) and len(bb) == 4:
                x1, y1, x2, y2 = (float(v) for v in bb)
                if x2 <= x1 or y2 <= y1:
                    # Treat as [x, y, w, h] if third/fourth looks like extent
                    x2, y2 = x1 + max(0.0, float(bb[2])), y1 + max(0.0, float(bb[3]))
            elif isinstance(bb, dict):
                x1 = float(bb.get("x1", bb.get("x", 0.0)))
                y1 = float(bb.get("y1", bb.get("y", 0.0)))
                x2 = float(bb.get("x2", x1 + float(bb.get("width", bb.get("w", 0.0)))))
                y2 = float(bb.get("y2", y1 + float(bb.get("height", bb.get("h", 0.0)))))
            else:
                continue
            # Normalize if pixel coordinates > 1.5
            cw = float((sl.get("canvas") or {}).get("width") or (1280.0 if max(x2, y2) > 1.5 else 1.0))
            ch = float((sl.get("canvas") or {}).get("height") or (720.0 if max(x2, y2) > 1.5 else 1.0))
            nx1, ny1, nx2, ny2 = x1 / cw, y1 / ch, x2 / cw, y2 / ch
            gid = str(el.get("group_id") or el.get("group") or "ungrouped")
            norm_boxes.append((gid, (nx1, ny1, nx2, ny2)))

        if not norm_boxes:
            continue
        left_margins.append(min(b[1][0] for b in norm_boxes))
        top_margins.append(min(b[1][1] for b in norm_boxes))
        area_sum = sum(max(0.0, (b[1][2] - b[1][0]) * (b[1][3] - b[1][1])) for b in norm_boxes)
        ink_ratios.append(min(1.0, area_sum))

        # Accumulate train-split priors only (prevent val leakage)
        if not is_val:
            for i in range(len(norm_boxes)):
                g1, r1 = norm_boxes[i]
                for j in range(i + 1, len(norm_boxes)):
                    g2, r2 = norm_boxes[j]
                    gap = _rect_gap(r1, r2)
                    if g1 != "ungrouped" and g1 == g2:
                        intra_gaps.append(gap)
                    elif g1 != g2:
                        inter_gaps.append(gap)

    intra_med = _quantile(intra_gaps, 0.50) or 0.0
    inter_med = _quantile(inter_gaps, 0.50) or 0.0
    separation_ratio = round(inter_med / max(1e-4, intra_med), 3) if intra_med > 0 else None

    payload = {
        "training_scope": "ple_layout_priors",
        "slide_grouped_split": {"train_slides": len(train_ids), "val_slides": len(val_ids), "leakage_count": len(train_ids & val_ids)},
        "gestalt_proximity_priors": {
            "intra_group_gap_p50": intra_med,
            "inter_group_gap_p50": inter_med,
            "inter_to_intra_ratio": separation_ratio,
        },
        "target_visual_field_priors": {
            "ink_coverage_p25": _quantile(ink_ratios, 0.25),
            "ink_coverage_p50": _quantile(ink_ratios, 0.50),
            "ink_coverage_p75": _quantile(ink_ratios, 0.75),
            "left_margin_p50": _quantile(left_margins, 0.50),
            "top_margin_p50": _quantile(top_margins, 0.50),
        },
    }
    return {
        "schema_version": "htr.sandbox-export.v1",
        "export_id": export_id,
        "target_module": "PLE_M07_active_learning",
        "target_maturity": "EXPERIMENTAL",
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sandbox_env": {"runner": "run_reip_layout_priors.py", "stdlib_only": True},
        "datasets_used": [
            {
                "dataset_id": "REIP",
                "tier": "direct_available",
                "sample_count": len(slides),
                "split_grouped_by_source": True,
            }
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": len(slides),
            "grouped_holdout_verified": len(train_ids & val_ids) == 0,
            "real_behavioral_trajectories": 0,
        },
        "metrics": {
            "slides_processed": len(slides),
            "intra_group_pairs": len(intra_gaps),
            "inter_group_pairs": len(inter_gaps),
            "inter_to_intra_ratio": separation_ratio,
        },
        "artifact_kind": "ple_layout_priors",
        "payload": payload,
        "payload_sha256": canonical_sha256(payload),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="REIP slide JSON/JSONL file or directory")
    ap.add_argument("--output", type=Path, required=True, help="Output signed htr.sandbox-export.v1 JSON path")
    ap.add_argument("--export-id", default="reip-ple-priors-v1")
    args = ap.parse_args(argv)
    pkt = run_reip_priors(args.input, export_id=args.export_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pkt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"written": str(args.output), "metrics": pkt["metrics"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
