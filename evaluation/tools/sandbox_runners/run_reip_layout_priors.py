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


def _load_reip_tsv(path: Path) -> list[dict[str, Any]]:
    """Parse official REIP `dataset.txt` TSV (23,072 slides, 620,878 elements, 0..100% coords)."""
    by_slide: dict[str, list[dict[str, Any]]] = {}
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        header = fh.readline()
        if not header:
            return []
        for line in fh:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 5:
                continue
            sid, etype, z_str, pos_str, _size_str = parts[0], parts[1], parts[2], parts[3], parts[4]
            coords = pos_str.split(",")
            if len(coords) != 4:
                continue
            try:
                x1, y1, x2, y2 = (float(c) / 100.0 for c in coords)
            except ValueError:
                continue
            x1, x2 = max(0.0, min(1.0, min(x1, x2))), max(0.0, min(1.0, max(x1, x2)))
            y1, y2 = max(0.0, min(1.0, min(y1, y2))), max(0.0, min(1.0, max(y1, y2)))
            if x2 - x1 <= 1e-5 or y2 - y1 <= 1e-5:
                continue
            by_slide.setdefault(sid, []).append({
                "element_type": etype,
                "z_index": int(z_str) if z_str.isdigit() else 0,
                "bbox": [x1, y1, x2, y2],
                "group_id": "ungrouped",
            })
    return [{"slide_id": sid, "canvas": {"width": 1.0, "height": 1.0}, "elements": elems} for sid, elems in by_slide.items()]


def _load_slides(input_path: Path) -> list[dict[str, Any]]:
    if input_path.is_dir():
        txt_files = sorted(input_path.glob("*.txt"))
        if txt_files:
            return _load_reip_tsv(txt_files[0])
        slides: list[dict[str, Any]] = []
        for fp in sorted(input_path.glob("*.json")):
            obj = json.loads(fp.read_text(encoding="utf-8-sig"))
            if isinstance(obj, list):
                slides.extend(obj)
            elif isinstance(obj, dict):
                slides.append(obj)
        return slides
    if input_path.suffix.lower() in {".txt", ".tsv"}:
        return _load_reip_tsv(input_path)
    text = input_path.read_text(encoding="utf-8-sig").strip()
    if input_path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    obj = json.loads(text)
    return obj if isinstance(obj, list) else (obj.get("slides") or [obj])


def _jsd(p: list[float], q: list[float]) -> float:
    ps = sum(p) or 1.0
    qs = sum(q) or 1.0
    pn = [x / ps for x in p]
    qn = [x / qs for x in q]
    div = 0.0
    for a, b in zip(pn, qn):
        m = 0.5 * (a + b)
        if a > 1e-12 and m > 1e-12:
            div += 0.5 * a * math.log2(a / m)
        if b > 1e-12 and m > 1e-12:
            div += 0.5 * b * math.log2(b / m)
    return round(div, 6)


def run_reip_priors(input_path: Path, *, export_id: str = "reip-ple-priors-v1") -> dict[str, Any]:
    slides = _load_slides(input_path)
    if not slides:
        raise ValueError(f"no REIP slide records loaded from {input_path}")

    # Deterministic slide-ID grouped 80/20 split (zero element-pair leakage across splits)
    train_ids: set[str] = set()
    val_ids: set[str] = set()
    intra_gaps: list[float] = []
    inter_gaps: list[float] = []
    nn_gaps: list[float] = []
    # Train-only accumulators (ZERO validation data may ever touch fitted priors!)
    ink_ratios: list[float] = []
    whitespace_ratios: list[float] = []
    left_margins: list[float] = []
    right_margins: list[float] = []
    top_margins: list[float] = []
    bottom_margins: list[float] = []
    elem_counts: list[float] = []
    etype_counts: dict[str, int] = {}
    # Validation-only scoring accumulators (strictly isolated from training statistics)
    val_ink_ratios: list[float] = []
    val_whitespace_ratios: list[float] = []
    # 6x4 normalized spatial visual-density grid (24 bins) for PLE-M06 EDT/JSD target priors
    train_grid = [0.0] * 24
    val_grid = [0.0] * 24

    def _exact_union_area_norm(rects: list[tuple[float, float, float, float]]) -> float:
        """Exact coordinate-compressed rectangle union area in [0, 1] matching runtime diagnostics."""
        if not rects:
            return 0.0
        xs = sorted({x for r in rects for x in (r[0], r[2])})
        if len(xs) < 2:
            return 0.0
        area = 0.0
        for i in range(len(xs) - 1):
            x_lo, x_hi = xs[i], xs[i + 1]
            if x_hi <= x_lo:
                continue
            ys = sorted((r[1], r[3]) for r in rects if r[0] <= x_lo + 1e-12 and r[2] >= x_hi - 1e-12)
            if not ys:
                continue
            cur_s, cur_e = ys[0]
            covered_y = 0.0
            for s, e in ys[1:]:
                if s <= cur_e:
                    cur_e = max(cur_e, e)
                else:
                    covered_y += max(0.0, cur_e - cur_s)
                    cur_s, cur_e = s, e
            covered_y += max(0.0, cur_e - cur_s)
            area += (x_hi - x_lo) * covered_y
        return max(0.0, min(1.0, area))

    for idx, sl in enumerate(slides):
        sid = str(sl.get("slide_id") or sl.get("id") or f"slide-{idx}")
        bucket = int(hashlib.sha256(sid.encode("utf-8")).hexdigest()[:8], 16) % 5
        is_val = (bucket == 0 and len(slides) >= 5)
        (val_ids if is_val else train_ids).add(sid)

        elems = sl.get("elements") or []
        norm_boxes: list[tuple[str, tuple[float, float, float, float]]] = []
        fg_boxes: list[tuple[float, float, float, float]] = []
        for el in elems:
            et = str(el.get("element_type") or "unknown")
            if not is_val:
                etype_counts[et] = etype_counts.get(et, 0) + 1
            bb = el.get("bbox")
            if isinstance(bb, list) and len(bb) == 4:
                x1, y1, x2, y2 = (float(v) for v in bb)
                if x2 <= x1 or y2 <= y1:
                    x2, y2 = x1 + max(0.0, float(bb[2])), y1 + max(0.0, float(bb[3]))
            elif isinstance(bb, dict):
                x1 = float(bb.get("x1", bb.get("x", 0.0)))
                y1 = float(bb.get("y1", bb.get("y", 0.0)))
                x2 = float(bb.get("x2", x1 + float(bb.get("width", bb.get("w", 0.0)))))
                y2 = float(bb.get("y2", y1 + float(bb.get("height", bb.get("h", 0.0)))))
            else:
                continue
            cw = float((sl.get("canvas") or {}).get("width") or (1280.0 if max(x2, y2) > 1.5 else 1.0))
            ch = float((sl.get("canvas") or {}).get("height") or (720.0 if max(x2, y2) > 1.5 else 1.0))
            nx1, ny1 = max(0.0, min(1.0, x1 / cw)), max(0.0, min(1.0, y1 / ch))
            nx2, ny2 = max(0.0, min(1.0, x2 / cw)), max(0.0, min(1.0, y2 / ch))
            if nx2 <= nx1 or ny2 <= ny1:
                continue
            gid = str(el.get("group_id") or el.get("group") or "ungrouped")
            norm_boxes.append((gid, (nx1, ny1, nx2, ny2)))
            # Exclude full-canvas background fills (>85% slide area) from foreground margins & visual field
            if (nx2 - nx1) * (ny2 - ny1) < 0.85:
                fg_boxes.append((nx1, ny1, nx2, ny2))

        if not norm_boxes:
            continue
        use_fg = fg_boxes or [b[1] for b in norm_boxes]
        # Exact rectangle union occupancy matching presentation_content_diagnostics.rectangle_union_area()
        occ_ratio = _exact_union_area_norm(use_fg)

        # Accumulate 6x4 target visual-density distribution on train vs val separately
        target_grid = val_grid if is_val else train_grid
        for rx1, ry1, rx2, ry2 in use_fg:
            cx, cy = 0.5 * (rx1 + rx2), 0.5 * (ry1 + ry2)
            bx = min(5, max(0, int(cx * 6)))
            by = min(3, max(0, int(cy * 4)))
            target_grid[by * 6 + bx] += (rx2 - rx1) * (ry2 - ry1)

        if is_val:
            val_ink_ratios.append(occ_ratio)
            val_whitespace_ratios.append(1.0 - occ_ratio)
            continue

        # Train-only prior statistics (strictly isolated from validation split!)
        elem_counts.append(float(len(norm_boxes)))
        left_margins.append(min(r[0] for r in use_fg))
        right_margins.append(1.0 - max(r[2] for r in use_fg))
        top_margins.append(min(r[1] for r in use_fg))
        bottom_margins.append(1.0 - max(r[3] for r in use_fg))
        ink_ratios.append(occ_ratio)
        whitespace_ratios.append(1.0 - occ_ratio)

        has_groups = any(g != "ungrouped" for g, _ in norm_boxes)
        if has_groups:
            for i in range(len(norm_boxes)):
                g1, r1 = norm_boxes[i]
                for j in range(i + 1, len(norm_boxes)):
                    g2, r2 = norm_boxes[j]
                    gap = _rect_gap(r1, r2)
                    if g1 != "ungrouped" and g1 == g2:
                        intra_gaps.append(gap)
                    elif g1 != g2:
                        inter_gaps.append(gap)
        # Sampled nearest-neighbor non-overlapping gap on foreground boxes (cap N<=40/slide for speed)
        sample_fg = use_fg[:40]
        for i in range(len(sample_fg)):
            best = None
            for j in range(len(sample_fg)):
                if i == j:
                    continue
                g = _rect_gap(sample_fg[i], sample_fg[j])
                if g > 1e-4 and (best is None or g < best):
                    best = g
            if best is not None:
                nn_gaps.append(best)

    intra_med = _quantile(intra_gaps, 0.50) or 0.0
    inter_med = _quantile(inter_gaps, 0.50) or 0.0
    separation_ratio = round(inter_med / max(1e-4, intra_med), 3) if intra_med > 0 else None
    tg_sum = sum(train_grid) or 1.0
    prior_6x4 = [
        [round(train_grid[r * 6 + c] / tg_sum, 4) for c in range(6)]
        for r in range(4)
    ]
    split_jsd = _jsd(train_grid, val_grid) if val_ids else 0.0
    leakage_cnt = len(train_ids & val_ids)

    payload = {
        "training_scope": "ple_layout_priors",
        "occupancy_definition": "exact_rectangle_union_area_normalized",
        "prior_fitting_split": "train_only_strict_zero_val_leakage",
        "slide_grouped_split": {
            "train_slides": len(train_ids),
            "val_slides": len(val_ids),
            "leakage_count": leakage_cnt,
            "train_val_spatial_jsd": split_jsd,
        },
        "validation_only_eval": {
            "val_slides_scored": len(val_ink_ratios),
            "val_ink_coverage_p50": _quantile(val_ink_ratios, 0.50),
            "val_whitespace_ratio_p25": _quantile(val_whitespace_ratios, 0.25),
            "val_whitespace_ratio_p50": _quantile(val_whitespace_ratios, 0.50),
            "val_whitespace_ratio_p75": _quantile(val_whitespace_ratios, 0.75),
        },
        "element_statistics": {
            "total_elements_train": sum(etype_counts.values()),
            "elements_per_slide_p25": _quantile(elem_counts, 0.25),
            "elements_per_slide_p50": _quantile(elem_counts, 0.50),
            "elements_per_slide_p75": _quantile(elem_counts, 0.75),
            "by_element_type": dict(sorted(etype_counts.items(), key=lambda kv: -kv[1])),
        },
        "gestalt_proximity_priors": {
            "intra_group_gap_p50": intra_med,
            "inter_group_gap_p50": inter_med,
            "inter_to_intra_ratio": separation_ratio,
            "nearest_neighbor_gap_p25": _quantile(nn_gaps, 0.25),
            "nearest_neighbor_gap_p50": _quantile(nn_gaps, 0.50),
            "nearest_neighbor_gap_p75": _quantile(nn_gaps, 0.75),
        },
        "target_visual_field_priors": {
            "ink_coverage_p25": _quantile(ink_ratios, 0.25),
            "ink_coverage_p50": _quantile(ink_ratios, 0.50),
            "ink_coverage_p75": _quantile(ink_ratios, 0.75),
            "whitespace_ratio_p25": _quantile(whitespace_ratios, 0.25),
            "whitespace_ratio_p50": _quantile(whitespace_ratios, 0.50),
            "whitespace_ratio_p75": _quantile(whitespace_ratios, 0.75),
            "left_margin_p50": _quantile(left_margins, 0.50),
            "right_margin_p50": _quantile(right_margins, 0.50),
            "top_margin_p50": _quantile(top_margins, 0.50),
            "bottom_margin_p50": _quantile(bottom_margins, 0.50),
            "target_visual_prior_6x4": prior_6x4,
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
                "train_count": len(train_ids),
                "val_count": len(val_ids),
                "source_id_overlap_count": leakage_cnt,
                "split_grouped_by_source": bool(val_ids and leakage_cnt == 0),
            }
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": len(slides),
            "grouped_holdout_verified": bool(val_ids and leakage_cnt == 0),
            "real_behavioral_trajectories": 0,
        },
        "metrics": {
            "slides_processed": len(slides),
            "train_slides": len(train_ids),
            "val_slides": len(val_ids),
            "total_elements_train": sum(etype_counts.values()),
            "intra_group_pairs": len(intra_gaps),
            "inter_group_pairs": len(inter_gaps),
            "inter_to_intra_ratio": separation_ratio,
            "whitespace_ratio_p50": _quantile(whitespace_ratios, 0.50),
            "whitespace_ratio_p50_train": _quantile(whitespace_ratios, 0.50),
            "whitespace_ratio_p50_val": _quantile(val_whitespace_ratios, 0.50),
            "train_val_spatial_jsd": split_jsd,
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
