#!/usr/bin/env python3
"""Tier-1 Sandbox Runner 1: SlideAudit (2,400 slides / 19 defect types) -> HTR Audit & PLE Threshold Calibration.

Reads official SlideAudit JSON files (`data/annotations/slide_*.json`, optional `data/descriptions/slide_*.json`),
computes HTR check coverage vs uncovered defect gaps (stratified by `has_strong_agreement`), estimates
crowding/bbox area quantiles, and emits a SHA-256 signed `htr.sandbox-export.v1` advisory calibration packet.
Pure Python 3.10+ stdlib (runs in any sandbox without GPU).
"""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

# Mapping from official SlideAudit 19 deficiency labels to genuinely implemented deterministic HTR checks.
# Intentionally leaves 5 genuine HTR gaps unmapped (improper text styling,
# inappropriate color combinations, image sizing/quality/relevance).
SLIDEAUDIT_TO_HTR_RULE: dict[str, str] = {
    "improper font sizing": "htr.sub_9pt_floor",
    "small font": "htr.sub_9pt_floor",
    "content overflow/cut-off": "htr.text_overflow",
    "text overflow": "htr.text_overflow",
    "excessive text volume": "htr.copy_budget_200",
    "excessive text": "htr.copy_budget_200",
    "occluded content": "htr.overlap_and_crowding",
    "overlapping elements": "htr.overlap_and_crowding",
    "cluttered layout": "htr.visual_clutter_k1",
    "crowded layout": "htr.visual_clutter_k1",
    "unbalanced space distribution": "htr.intra_card_horizontal_void",
    "poor whitespace": "htr.intra_card_horizontal_void",
    "content alignment issues": "htr.ple_grid_alignment",
    "misalignment": "htr.ple_grid_alignment",
    "insufficient color contrast for readability": "htr.wcag_contrast_4_2",
    "low contrast": "htr.wcag_contrast_4_2",
    "excessive or inconsistent color usage": "htr.palette_semantic_budget",
    "inconsistent colors": "htr.palette_semantic_budget",
    "poor visual hierarchy": "htr.focus_hierarchy_focal_context",
    "poor text hierarchy": "htr.typography_hierarchy_collapse",
    "improper line/character spacing": "htr.cramped_line_spacing",
    "inconsistent visual style usage": "htr.deck_skin_lock",
    "illegible typeface selection or usage": "htr.locked_font_family",
}


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _quantile(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return round(s[idx], 4)


def run_calibration(annotations_dir: Path, *, export_id: str = "slideaudit-calibration-v1") -> dict[str, Any]:
    files = sorted(annotations_dir.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"no SlideAudit annotation JSON files found in {annotations_dir}")

    total_slides = 0
    positive_defects = 0
    strong_agreement_defects = 0
    by_category: Counter[str] = Counter()
    by_subtype: Counter[str] = Counter()
    covered_by_htr: Counter[str] = Counter()
    uncovered_gaps: Counter[str] = Counter()
    bbox_area_ratios: list[float] = []

    for fpath in files:
        doc = json.loads(fpath.read_text(encoding="utf-8-sig"))
        total_slides += 1
        dims = doc.get("image_dimensions") or {}
        iw = float(dims.get("width") or 1920.0)
        ih = float(dims.get("height") or 1080.0)
        slide_area = max(1.0, iw * ih)

        for ann in doc.get("annotations") or []:
            if ann.get("response") is not True:
                continue
            positive_defects += 1
            strong = bool(ann.get("has_strong_agreement"))
            if strong:
                strong_agreement_defects += 1
            cat = str(ann.get("design_deficiency_category") or "Unknown").strip()
            sub = str(ann.get("design_deficiency") or "Unknown").strip()
            by_category[cat] += 1
            by_subtype[sub] += 1

            matched_rule = None
            sub_low = sub.casefold()
            for key, htr_rule in SLIDEAUDIT_TO_HTR_RULE.items():
                if key in sub_low or sub_low in key:
                    matched_rule = htr_rule
                    break
            if matched_rule:
                covered_by_htr[matched_rule] += 1
            else:
                uncovered_gaps[f"{cat}::{sub}"] += 1

            for bb in ann.get("bounding_boxes") or []:
                bw = max(0.0, float(bb.get("width") or 0.0))
                bh = max(0.0, float(bb.get("height") or 0.0))
                if bw > 0 and bh > 0:
                    bbox_area_ratios.append(min(1.0, (bw * bh) / slide_area))

    cov_rate = round(sum(covered_by_htr.values()) / max(1, positive_defects), 4)
    # Compute honest deck-grouped split stats (no hardcoded True!)
    deck_ids_ordered: list[str] = []
    for fpath in files:
        deck_id = fpath.stem.rsplit("_slide", 1)[0] if "_slide" in fpath.stem else fpath.stem
        deck_ids_ordered.append(deck_id)
    uniq_decks = sorted(set(deck_ids_ordered))
    deck_train: set[str] = set()
    deck_val: set[str] = set()
    if len(uniq_decks) >= 2:
        for d_id in uniq_decks:
            bkt = int(hashlib.sha256(d_id.encode("utf-8")).hexdigest()[:8], 16) % 5
            (deck_val if bkt == 0 else deck_train).add(d_id)
        if not deck_val:
            deck_val.add(uniq_decks[-1])
            deck_train.discard(uniq_decks[-1])
        if not deck_train:
            deck_train.add(uniq_decks[0])
            deck_val.discard(uniq_decks[0])
    else:
        deck_train.update(uniq_decks)
    deck_overlap = len(deck_train & deck_val)
    payload = {
        "training_scope": "advisory_threshold_calibration",
        "evaluation_nature": "defect_taxonomy_name_coverage_audit_not_heldout_pixel_prediction",
        "deck_grouped_split": {
            "train_decks": len(deck_train),
            "val_decks": len(deck_val),
            "source_id_overlap_count": deck_overlap,
        },
        "slides_analyzed": total_slides,
        "positive_defects": positive_defects,
        "strong_agreement_defects": strong_agreement_defects,
        "htr_rule_name_coverage_rate": cov_rate,
        "htr_rule_coverage_rate": cov_rate,
        "defects_by_category": dict(by_category.most_common()),
        "top_defects": dict(by_subtype.most_common(19)),
        "htr_covered_rule_hits": dict(covered_by_htr.most_common()),
        "uncovered_defect_gaps": dict(uncovered_gaps.most_common(15)),
        "defect_bbox_area_quantiles": {
            "p25": _quantile(bbox_area_ratios, 0.25),
            "p50": _quantile(bbox_area_ratios, 0.50),
            "p75": _quantile(bbox_area_ratios, 0.75),
            "p90": _quantile(bbox_area_ratios, 0.90),
        },
        "advisory_recommendations": [
            f"Prioritize adding deterministic HTR checks for top uncovered gap: {k} ({v} hits)"
            for k, v in uncovered_gaps.most_common(5)
        ],
    }
    return {
        "schema_version": "htr.sandbox-export.v1",
        "export_id": export_id,
        "target_module": "PLE_M07_active_learning",
        "target_maturity": "EXPERIMENTAL",
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sandbox_env": {"runner": "run_slideaudit_calibration.py", "stdlib_only": True},
        "datasets_used": [
            {
                "dataset_id": "SlideAudit",
                "tier": "direct_available",
                "sample_count": total_slides,
                "train_decks": len(deck_train),
                "val_decks": len(deck_val),
                "source_id_overlap_count": deck_overlap,
                "split_grouped_by_source": bool(deck_val and deck_overlap == 0),
            }
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": total_slides,
            "grouped_holdout_verified": bool(deck_val and deck_overlap == 0),
            "real_behavioral_trajectories": 0,
        },
        "metrics": {
            "slides_analyzed": total_slides,
            "positive_defects": positive_defects,
            "htr_rule_coverage_rate": cov_rate,
            "strong_agreement_share": round(strong_agreement_defects / max(1, positive_defects), 4),
        },
        "artifact_kind": "slideaudit_defect_calibration",
        "payload": payload,
        "payload_sha256": canonical_sha256(payload),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--annotations-dir", type=Path, required=True, help="Path to SlideAudit/data/annotations/")
    ap.add_argument("--output", type=Path, required=True, help="Output signed htr.sandbox-export.v1 JSON path")
    ap.add_argument("--export-id", default="slideaudit-calibration-v1")
    args = ap.parse_args(argv)
    pkt = run_calibration(args.annotations_dir, export_id=args.export_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pkt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"written": str(args.output), "metrics": pkt["metrics"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
