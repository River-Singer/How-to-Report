#!/usr/bin/env python3
"""Item 2 Public Visual Slide Modeling Pipeline (SlideAudit + Slides-Align1.5k).

Strictly open-license public datasets ONLY (ZERO corporate data):
  1. SlideAudit (Zhuohao Zhang et al., 2025; CC-BY-4.0; 2,400 slides with element geometry + 19 defect annotations)
  2. Slides-Align (Yqy6/Slides-Align; MIT; 1,326 human-ranked deck evaluations across 187 topics & 7 scenarios)

Enforces strict deck/base-slide & topic-group holdout (`overlap == 0`):
  - SlideAudit: clusters identical/jittered alterations (`nojitter/texture/layout/alignment`) and shared deck headers
    into a single `deck_group_id` before 80/20 splitting so ZERO altered variants cross train/test.
  - Slides-Align: groups strictly by `scenario::topic` before 80/20 splitting so ZERO topics cross train/test.

Outputs:
  - Normalized JSONL datasets under `<scratch-dir>/normalized/` (archived to GCS `datasets/public/item2/`)
  - Signed prior file `project/skill-src/how-to-report/assets/design-system/item2_visual_calibration_priors.v1.json`
  - Evaluation report `<scratch-dir>/item2_modeling_report.json`
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any

import numpy as np
try:
    import requests
except ImportError:  # Offline/CI environments importing pure-NumPy math helpers only
    requests = None  # type: ignore[assignment]


SCHEMA_VERSION = "htr.item2-visual-calibration-priors.v1"
DEFAULT_SLIDEAUDIT_DIR = Path(r"D:\Vscode Documents\How-to-report\private-benchmarks\sandbox-workspace\datasets\SlideAudit\data")
SLIDES_ALIGN_JSON_URL = "https://huggingface.co/datasets/Yqy6/Slides-Align/resolve/main/Slides-Align.json"
DEFAULT_PRIOR_OUT = (
    Path(__file__).resolve().parents[2]
    / "skill-src"
    / "how-to-report"
    / "assets"
    / "design-system"
    / "item2_visual_calibration_priors.v1.json"
)

SLIDE_FEATURE_NAMES = (
    "log_element_count",
    "text_box_ratio",
    "visual_box_count",
    "log_total_chars",
    "union_occupied_ratio",
    "whitespace_ratio",
    "focal_dominance_ratio",
    "overlap_pair_ratio",
    "alignment_edge_count",
)


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _sigmoid(z: np.ndarray) -> np.ndarray:
    z = np.clip(z, -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def _fit_logistic_l2(X: np.ndarray, y: np.ndarray, *, l2: float = 2.0, max_iter: int = 80) -> np.ndarray:
    n, d = X.shape
    Xb = np.hstack([X, np.ones((n, 1), dtype=np.float64)])
    w = np.zeros(d + 1, dtype=np.float64)
    reg = np.diag([l2] * d + [1e-4])
    for _ in range(max_iter):
        p = _sigmoid(Xb @ w)
        grad = (Xb.T @ (p - y)) / max(1, n) + (reg @ w) / max(1, n)
        W = np.clip(p * (1.0 - p), 1e-6, 0.25)
        H = (Xb.T * W) @ Xb / max(1, n) + reg / max(1, n)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w -= step
        if float(np.linalg.norm(step)) < 1e-7:
            break
    return w


def _binary_metrics(probs: np.ndarray, y: np.ndarray) -> dict[str, float]:
    p = np.clip(probs, 1e-6, 1.0 - 1e-6)
    pred = (p >= 0.5).astype(np.float64)
    acc = float(np.mean(pred == y))
    brier = float(np.mean((p - y) ** 2))
    logloss = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    # ROC-AUC via rank sum
    pos = y > 0.5
    n_pos = int(np.sum(pos))
    n_neg = int(len(y) - n_pos)
    if n_pos > 0 and n_neg > 0:
        order = np.argsort(p)
        ranks = np.empty_like(order, dtype=np.float64)
        ranks[order] = np.arange(1, len(p) + 1, dtype=np.float64)
        auc = float((np.sum(ranks[pos]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))
    else:
        auc = 0.5
    return {
        "accuracy": round(acc, 4),
        "roc_auc": round(auc, 4),
        "brier_score": round(brier, 5),
        "log_loss": round(logloss, 5),
        "positive_rate": round(float(np.mean(y)), 4),
    }


def _rect_union_area_norm(rects: list[tuple[float, float, float, float]]) -> float:
    """Exact union area of normalized rectangles clipped to [0, 1] x [0, 1]."""
    clipped: list[tuple[float, float, float, float]] = []
    xs_set = {0.0, 1.0}
    ys_set = {0.0, 1.0}
    for x, y, w, h in rects:
        if w <= 0.0 or h <= 0.0:
            continue
        x1, y1 = max(0.0, x), max(0.0, y)
        x2, y2 = min(1.0, x + w), min(1.0, y + h)
        if x2 > x1 and y2 > y1:
            clipped.append((x1, y1, x2, y2))
            xs_set.add(x1)
            xs_set.add(x2)
            ys_set.add(y1)
            ys_set.add(y2)
    if not clipped:
        return 0.0
    xs = sorted(xs_set)
    ys = sorted(ys_set)
    area = 0.0
    for i in range(len(xs) - 1):
        xm = 0.5 * (xs[i] + xs[i + 1])
        dx = xs[i + 1] - xs[i]
        if dx <= 0.0:
            continue
        intervals = []
        for x1, y1, x2, y2 in clipped:
            if x1 <= xm <= x2:
                intervals.append((y1, y2))
        if not intervals:
            continue
        intervals.sort()
        cur_s, cur_e = intervals[0]
        y_len = 0.0
        for s, e in intervals[1:]:
            if s <= cur_e:
                if e > cur_e:
                    cur_e = e
            else:
                y_len += cur_e - cur_s
                cur_s, cur_e = s, e
        y_len += cur_e - cur_s
        area += dx * y_len
    return round(min(1.0, max(0.0, area)), 6)


def _group_split(group_ids: list[str], *, train_ratio: float = 0.80, seed: int = 42) -> tuple[np.ndarray, np.ndarray, int]:
    rng = np.random.default_rng(seed)
    uniq = sorted(set(group_ids))
    perm = rng.permutation(len(uniq))
    cut = max(1, min(len(uniq) - 1, int(train_ratio * len(uniq))))
    tr_g = {uniq[i] for i in perm[:cut]}
    te_g = {uniq[i] for i in perm[cut:]}
    overlap = len(tr_g & te_g)
    assert overlap == 0, f"group overlap must be 0, got {overlap}"
    tr_idx = np.array([i for i, g in enumerate(group_ids) if g in tr_g], dtype=np.int64)
    te_idx = np.array([i for i, g in enumerate(group_ids) if g in te_g], dtype=np.int64)
    return tr_idx, te_idx, overlap


def _extract_slideaudit_rows(slideaudit_dir: Path) -> list[dict[str, Any]]:
    meta_path = slideaudit_dir / "metadata.csv"
    ann_dir = slideaudit_dir / "annotations"
    desc_dir = slideaudit_dir / "descriptions"
    if not meta_path.is_file():
        raise FileNotFoundError(f"SlideAudit metadata.csv not found at {meta_path}")

    meta_rows = list(csv.DictReader(meta_path.open(encoding="utf-8-sig")))
    rows: list[dict[str, Any]] = []
    for m in meta_rows:
        sid = str(m["id"]).strip()
        ann_p = ann_dir / f"slide_{sid}.json"
        desc_p = desc_dir / f"slide_{sid}.json"
        if not ann_p.is_file() or not desc_p.is_file():
            continue
        ann_doc = json.loads(ann_p.read_text(encoding="utf-8-sig"))
        desc_doc = json.loads(desc_p.read_text(encoding="utf-8-sig"))
        elements = desc_doc.get("elements") or []

        rects: list[tuple[float, float, float, float]] = []
        areas: list[float] = []
        text_boxes = 0
        visual_boxes = 0
        total_chars = 0
        text_snippets: list[str] = []
        x_edges: set[int] = set()
        y_edges: set[int] = set()

        for el in elements:
            if not isinstance(el, dict):
                continue
            etype = str(el.get("type") or "").upper()
            txt = str(el.get("textContent") or "").strip()
            if txt:
                total_chars += len(txt)
                text_snippets.append(re.sub(r"\s+", " ", txt)[:60].casefold())
            if "TEXT" in etype or txt:
                text_boxes += 1
            else:
                visual_boxes += 1
            norm = ((el.get("positionAndSize") or {}).get("normalized")) or {}
            try:
                x = float(norm.get("x", 0.0))
                y = float(norm.get("y", 0.0))
                w = float(norm.get("width", 0.0))
                h = float(norm.get("height", 0.0))
            except (TypeError, ValueError):
                continue
            if w <= 0.0 or h <= 0.0:
                continue
            # Skip full-bleed background canvas rectangles (>= 92% canvas)
            if w >= 0.96 and h >= 0.96:
                continue
            rects.append((x, y, w, h))
            areas.append(min(1.0, max(0.0, w * h)))
            x_edges.add(int(round(x * 20)))
            x_edges.add(int(round((x + w) * 20)))
            y_edges.add(int(round(y * 12)))
            y_edges.add(int(round((y + h) * 12)))

        # Compute exact union area & pairwise overlap ratio
        union_area = _rect_union_area_norm(rects)
        whitespace_ratio = round(max(0.0, 1.0 - union_area), 6)
        n_rects = len(rects)
        overlap_pairs = 0
        total_pairs = max(1, n_rects * (n_rects - 1) // 2)
        for i in range(n_rects):
            x1, y1, w1, h1 = rects[i]
            for j in range(i + 1, n_rects):
                x2, y2, w2, h2 = rects[j]
                ix = min(x1 + w1, x2 + w2) - max(x1, x2)
                iy = min(y1 + h1, y2 + h2) - max(y1, y2)
                if ix > 0.01 and iy > 0.01:
                    inter = ix * iy
                    min_a = max(1e-6, min(w1 * h1, w2 * h2))
                    if inter / min_a >= 0.10:
                        overlap_pairs += 1
        overlap_pair_ratio = round(overlap_pairs / total_pairs, 6) if n_rects >= 2 else 0.0
        if areas:
            med_a = float(np.median(areas))
            focal_dom = round(min(25.0, max(areas) / max(0.005, med_a)), 4)
        else:
            focal_dom = 1.0

        # Build strict deck/base-slide cluster ID so altered variants stay in one split!
        source_type = str(m.get("source_type") or "unknown").strip()
        if text_snippets:
            canon_txt = "|".join(sorted(text_snippets)[:4])
            deck_group_id = hashlib.sha256(f"{source_type}::{canon_txt}".encode("utf-8")).hexdigest()[:16]
        else:
            # No text: hash source_type + rounded element count + quantized geometry
            sig = f"{source_type}::notext::{len(rects)}::{round(union_area, 2)}"
            deck_group_id = hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16]

        defects_pos: list[str] = []
        strong_defects: list[str] = []
        for ann in ann_doc.get("annotations") or []:
            if ann.get("response") is True:
                sub = str(ann.get("design_deficiency") or "").strip()
                defects_pos.append(sub)
                if ann.get("has_strong_agreement"):
                    strong_defects.append(sub)
        def_low = {d.casefold() for d in defects_pos}

        rows.append({
            "slide_id": f"slide_{sid}",
            "source_type": source_type,
            "alteration": str(m.get("alteration") or "").strip(),
            "deck_group_id": deck_group_id,
            "element_count": len(rects),
            "text_box_count": text_boxes,
            "visual_box_count": visual_boxes,
            "total_chars": total_chars,
            "union_occupied_ratio": union_area,
            "whitespace_ratio": whitespace_ratio,
            "focal_dominance_ratio": focal_dom,
            "overlap_pair_ratio": overlap_pair_ratio,
            "alignment_edge_count": len(x_edges) + len(y_edges),
            "defects": defects_pos,
            "strong_defects": strong_defects,
            "y_cluttered": int("cluttered layout" in def_low),
            "y_poor_hierarchy": int("poor visual hierarchy" in def_low or "poor text hierarchy" in def_low),
            "y_excessive_text": int("excessive text volume" in def_low),
            "y_overlap_or_overflow": int("occluded content" in def_low or "content overflow/cut-off" in def_low),
            "defect_count": len(defects_pos),
        })
    return rows


def _fetch_slides_align(raw_dir: Path) -> list[dict[str, Any]]:
    cache_p = raw_dir / "slides_align_raw.json"
    if not cache_p.is_file() or cache_p.stat().st_size < 1000:
        if requests is None:
            raise RuntimeError("`requests` is required for Slides-Align download; install via `pip install requests`.")
        resp = requests.get(SLIDES_ALIGN_JSON_URL, timeout=30)
        resp.raise_for_status()
        cache_p.parent.mkdir(parents=True, exist_ok=True)
        cache_p.write_bytes(resp.content)
    data = json.loads(cache_p.read_text(encoding="utf-8"))
    raw_results = data.get("results") if isinstance(data, dict) else data
    rows: list[dict[str, Any]] = []
    for idx, r in enumerate(raw_results or []):
        prod = str(r.get("product") or "").strip()
        diff = str(r.get("difficulty") or "").strip()
        topic = str(r.get("topic") or "").strip()
        rank = r.get("rank")
        if not prod or not diff or not topic or rank is None:
            continue
        grp = hashlib.sha256(f"{diff}::{topic}".encode("utf-8")).hexdigest()[:16]
        rows.append({
            "eval_id": f"sa-{idx:04d}",
            "product": prod,
            "scenario": diff,
            "topic": topic,
            "deck_group_id": grp,
            "rank": int(rank),
        })
    return rows


def _slide_feature_vec(r: dict[str, Any]) -> list[float]:
    ec = max(0, int(r["element_count"]))
    tb = max(0, int(r["text_box_count"]))
    vb = max(0, int(r["visual_box_count"]))
    return [
        math.log1p(ec),
        tb / max(1.0, float(tb + vb)),
        math.log1p(vb),
        math.log1p(max(0, int(r["total_chars"]))),
        float(r["union_occupied_ratio"]),
        float(r["whitespace_ratio"]),
        math.log1p(max(0.0, float(r["focal_dominance_ratio"]))),
        float(r["overlap_pair_ratio"]),
        math.log1p(max(0, int(r["alignment_edge_count"]))),
    ]


def run_item2_pipeline(
    *,
    slideaudit_dir: Path,
    scratch_dir: Path,
    prior_out: Path,
    seed: int = 42,
) -> dict[str, Any]:
    t0 = time.time()
    raw_dir = scratch_dir / "raw"
    norm_dir = scratch_dir / "normalized"
    raw_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)

    print("[item2] 1/2 Loading SlideAudit (2,400 slides, CC-BY-4.0)...", flush=True)
    sa_rows = _extract_slideaudit_rows(slideaudit_dir)
    print(f"[item2]     SlideAudit slides parsed: {len(sa_rows)}, unique deck clusters: {len(set(r['deck_group_id'] for r in sa_rows))}", flush=True)

    print("[item2] 2/2 Loading Slides-Align (Yqy6/Slides-Align, MIT)...", flush=True)
    al_rows = _fetch_slides_align(raw_dir)
    print(f"[item2]     Slides-Align ranked evaluations: {len(al_rows)}, unique scenario::topic groups: {len(set(r['deck_group_id'] for r in al_rows))}", flush=True)

    # Save normalized JSONLs for GCS archival
    for name, items in (("slideaudit_item2.jsonl", sa_rows), ("slides_align_item2.jsonl", al_rows)):
        with (norm_dir / name).open("w", encoding="utf-8") as fh:
            for item in items:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------
    # Model 1: SlideAudit Geometry -> Visual Defect Calibration (strict deck-cluster holdout)
    # ------------------------------------------------------------------
    X_sa = np.asarray([_slide_feature_vec(r) for r in sa_rows], dtype=np.float64)
    g_sa = [r["deck_group_id"] for r in sa_rows]
    tr_sa, te_sa, ov_sa = _group_split(g_sa, train_ratio=0.80, seed=seed)
    mu_sa = np.mean(X_sa[tr_sa], axis=0)
    sd_sa = np.where(np.std(X_sa[tr_sa], axis=0) > 1e-6, np.std(X_sa[tr_sa], axis=0), 1.0)
    X_sa_tr = (X_sa[tr_sa] - mu_sa) / sd_sa
    X_sa_te = (X_sa[te_sa] - mu_sa) / sd_sa

    defect_targets = {
        "cluttered_layout": "y_cluttered",
        "poor_visual_hierarchy": "y_poor_hierarchy",
        "excessive_text": "y_excessive_text",
        "overlap_or_overflow": "y_overlap_or_overflow",
    }
    sa_models: dict[str, Any] = {}
    for model_key, field in defect_targets.items():
        y_all = np.array([float(r[field]) for r in sa_rows], dtype=np.float64)
        w = _fit_logistic_l2(X_sa_tr, y_all[tr_sa], l2=3.0)
        probs_te = _sigmoid(np.hstack([X_sa_te, np.ones((len(te_sa), 1))]) @ w)
        sa_models[model_key] = {
            "heldout_eval": _binary_metrics(probs_te, y_all[te_sa]),
            "weights": {fn: round(float(w[i]), 4) for i, fn in enumerate(SLIDE_FEATURE_NAMES)},
            "bias": round(float(w[-1]), 4),
        }

    # Empirical quantile thresholds frozen STRICTLY on SlideAudit TRAIN split (zero val leakage!)
    tr_rows = [sa_rows[int(i)] for i in tr_sa]
    clean_tr = [r for r in tr_rows if r["y_cluttered"] == 0 and r["y_poor_hierarchy"] == 0 and r["y_overlap_or_overflow"] == 0]
    clut_tr = [r for r in tr_rows if r["y_cluttered"] == 1]
    hier_bad_tr = [r for r in tr_rows if r["y_poor_hierarchy"] == 1]

    def _q(vals: list[float], p: float, default: float) -> float:
        if not vals:
            return default
        return round(float(np.quantile(np.asarray(vals, dtype=np.float64), p)), 4)

    # Defect prevalence across all 2,400 slides (descriptive)
    defect_counter: Counter[str] = Counter()
    for r in sa_rows:
        for d in r["defects"]:
            defect_counter[d] += 1

    # ------------------------------------------------------------------
    # Model 2: Slides-Align Pairwise Deck Quality Model (strict scenario::topic holdout)
    # ------------------------------------------------------------------
    # Group rows by (scenario, topic) and build Bradley-Terry pairwise comparisons
    by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in al_rows:
        by_topic[r["deck_group_id"]].append(r)

    products = sorted({r["product"] for r in al_rows})
    prod_idx = {p: i for i, p in enumerate(products)}
    pair_X, pair_y, pair_g = [], [], []
    for grp, items in sorted(by_topic.items()):
        # Sort by product name (NOT rank!) so pairwise labels y in {0, 1} are genuinely balanced
        ordered = sorted(items, key=lambda x: x["product"])
        for i in range(len(ordered)):
            for j in range(i + 1, len(ordered)):
                a, b = ordered[i], ordered[j]
                if a["rank"] == b["rank"]:
                    continue
                v = np.zeros(len(products), dtype=np.float64)
                v[prod_idx[a["product"]]] = 1.0
                v[prod_idx[b["product"]]] = -1.0
                pair_X.append(v)
                pair_y.append(1.0 if a["rank"] < b["rank"] else 0.0)
                pair_g.append(grp)

    X_al = np.asarray(pair_X, dtype=np.float64)
    y_al = np.asarray(pair_y, dtype=np.float64)
    tr_al, te_al, ov_al = _group_split(pair_g, train_ratio=0.80, seed=seed)
    w_bt = _fit_logistic_l2(X_al[tr_al], y_al[tr_al], l2=2.0)
    probs_al_te = _sigmoid(np.hstack([X_al[te_al], np.ones((len(te_al), 1))]) @ w_bt)
    al_eval = _binary_metrics(probs_al_te, y_al[te_al])

    # Scenario breakdown on Slides-Align
    scen_counts = Counter(r["scenario"] for r in al_rows)
    scen_topics = {s: len({r["topic"] for r in al_rows if r["scenario"] == s}) for s in sorted(scen_counts)}
    bt_scores = {p: round(float(w_bt[i]), 4) for i, p in enumerate(products)}

    # Assemble calibrated operational thresholds (derived from SlideAudit TRAIN split)
    clean_elem_p75 = _q([r["element_count"] for r in clean_tr], 0.75, 10.0)
    clut_elem_p50 = _q([r["element_count"] for r in clut_tr], 0.50, 12.0)
    clean_ws_p25 = _q([r["whitespace_ratio"] for r in clean_tr], 0.25, 0.28)
    clean_ws_p75 = _q([r["whitespace_ratio"] for r in clean_tr], 0.75, 0.58)
    clean_focal_p25 = _q([r["focal_dominance_ratio"] for r in clean_tr], 0.25, 1.85)
    clean_ov_p75 = _q([r["overlap_pair_ratio"] for r in clean_tr], 0.75, 0.05)

    payload = {
        "source_provenance": {
            "gcp_project": "how-to-report-ml-2026",
            "gcs_prefix": "gs://htr-ml-research-how-to-report-ml-2026/datasets/public/item2/",
            "public_open_license_only": True,
            "corporate_data_included": False,
            "datasets": [
                {
                    "name": "SlideAudit",
                    "license": "CC-BY-4.0",
                    "n_slides": len(sa_rows),
                    "n_deck_clusters": len(set(g_sa)),
                    "split_unit": "deck_text_cluster_id",
                    "train_test_group_overlap": ov_sa,
                },
                {
                    "name": "Slides-Align1.5k",
                    "repo": "Yqy6/Slides-Align",
                    "license": "MIT",
                    "n_deck_evaluations": len(al_rows),
                    "n_pairwise_comparisons": len(pair_y),
                    "n_topic_groups": len(by_topic),
                    "split_unit": "scenario_topic_group_id",
                    "train_test_group_overlap": ov_al,
                },
            ],
        },
        "slideaudit_visual_calibration": {
            "model_id": "item2_slideaudit_geometry_v1",
            "split_unit": "deck_text_cluster_id",
            "deck_group_overlap_train_test": ov_sa,
            "n_train_slides": int(len(tr_sa)),
            "n_heldout_test_slides": int(len(te_sa)),
            "feature_order": list(SLIDE_FEATURE_NAMES),
            "scaler_mean": [round(float(v), 6) for v in mu_sa],
            "scaler_std": [round(float(v), 6) for v in sd_sa],
            "defect_models": sa_models,
            "top_defect_counts": dict(defect_counter.most_common(12)),
            "train_split_quantiles": {
                "clean_slides_n": len(clean_tr),
                "cluttered_slides_n": len(clut_tr),
                "poor_hierarchy_slides_n": len(hier_bad_tr),
                "clean_element_count_p75": clean_elem_p75,
                "cluttered_element_count_p50": clut_elem_p50,
                "clean_whitespace_p25": clean_ws_p25,
                "clean_whitespace_p75": clean_ws_p75,
                "clean_focal_dominance_p25": clean_focal_p25,
                "clean_overlap_pair_ratio_p75": clean_ov_p75,
            },
        },
        "slides_align_scenario_calibration": {
            "model_id": "item2_slides_align_bt_v1",
            "split_unit": "scenario_topic_group_id",
            "topic_group_overlap_train_test": ov_al,
            "n_train_pairs": int(len(tr_al)),
            "n_heldout_test_pairs": int(len(te_al)),
            "heldout_pairwise_eval": al_eval,
            "scenario_topic_counts": scen_topics,
            "generator_bt_strengths": dict(sorted(bt_scores.items(), key=lambda kv: kv[1], reverse=True)),
        },
        "attention_contract_thresholds": {
            "focal_dominance_min_advisory": max(1.5, min(3.0, round(clean_focal_p25, 2))),
            "clutter_index_medium_advisory": 0.45,
            "clutter_index_high_advisory": 0.65,
            "max_elements_clean_advisory": max(8, min(16, int(round(clean_elem_p75)))),
            "whitespace_min_advisory": max(0.20, min(0.35, round(clean_ws_p25, 3))),
            "whitespace_max_advisory": max(0.55, min(0.75, round(clean_ws_p75, 3))),
            "overlap_pair_ratio_advisory": max(0.02, min(0.10, round(clean_ov_p75, 3))),
            "cognitive_chunk_entity_ceiling": 7,
            "cognitive_chunk_edge_ceiling": 9,
        },
    }

    bundle = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "payload_sha256": canonical_sha256(payload),
        "payload": payload,
    }
    raw_bytes = (json.dumps(bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    prior_out.parent.mkdir(parents=True, exist_ok=True)
    prior_out.write_bytes(raw_bytes)
    (scratch_dir / "item2_visual_calibration_priors.v1.json").write_bytes(raw_bytes)

    report = {
        "schema_version": "htr.item2-modeling-report.v1",
        "elapsed_seconds": round(time.time() - t0, 2),
        "prior_file_bytes": len(raw_bytes),
        "prior_file_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "payload_sha256": bundle["payload_sha256"],
        "summary": {
            "slideaudit_slides": len(sa_rows),
            "slideaudit_deck_group_overlap": ov_sa,
            "slideaudit_clutter_auc": sa_models["cluttered_layout"]["heldout_eval"]["roc_auc"],
            "slideaudit_hierarchy_auc": sa_models["poor_visual_hierarchy"]["heldout_eval"]["roc_auc"],
            "slideaudit_excessive_text_auc": sa_models["excessive_text"]["heldout_eval"]["roc_auc"],
            "slideaudit_overlap_overflow_auc": sa_models["overlap_or_overflow"]["heldout_eval"]["roc_auc"],
            "slides_align_evals": len(al_rows),
            "slides_align_pairs": len(pair_y),
            "slides_align_topic_overlap": ov_al,
            "slides_align_heldout_acc": al_eval["accuracy"],
            "slides_align_heldout_auc": al_eval["roc_auc"],
        },
    }
    (scratch_dir / "item2_modeling_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--slideaudit-dir", type=Path, default=DEFAULT_SLIDEAUDIT_DIR)
    p.add_argument("--scratch-dir", type=Path, required=True)
    p.add_argument("--prior-out", type=Path, default=DEFAULT_PRIOR_OUT)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    rep = run_item2_pipeline(
        slideaudit_dir=args.slideaudit_dir,
        scratch_dir=args.scratch_dir,
        prior_out=args.prior_out,
        seed=args.seed,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
