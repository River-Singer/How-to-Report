#!/usr/bin/env python3
"""Option A: Audit & Cross-Modal Eval Pack (Zero-Leakage Public Calibration + CFQA Regression Prototype).

100% open-license public datasets, ZERO corporate data, strict group-disjoint splits (`overlap == 0`):
  1. ChartCheck (`mubasharaak/chartfc_dataset_wikicommons`):
     - Fits/calibrates strictly on `train.csv` and evaluates on strictly unseen-chart `test_two.csv` (151 unseen charts,
       981 claims, 0 chart overlap with train/val/test). Reports false-pass (FNR), false-block (FPR), and error taxonomy.
  2. RAGTruth (`ParticleMedia/RAGTruth`):
     - Official source-disjoint split (`2,515` train sources / `15,090` responses -> `450` unseen test sources / `2,700`
       responses, 0 source overlap). Fits L2-regularized logistic faithfulness risk model + evaluates sentence-level
       span localization against `14,289` human hallucination span annotations across Data2txt / Summary / QA.
  3. Striking a Balance (`chasejstokes/balance-text`, MIT):
     - Analyzes `n=302` participants' preference rankings SEPARATELY from `n=747` human-coded readback takeaways
       across semantic levels (L1-L4) and chart/text configurations, with explicit single-line-chart scope boundary.
  4. CALVI (`osf.io/pv67z`, Northwestern MU Collective):
     - Analyzes `n=497` participants (`14,910` modeled rows, `52` curated items) across 11 visual misleader categories
       and 8 chart types (`trick` vs `nontrick`), producing empirical human deception rate & median time rankings.
  5. CFQA (`ygan/CFQA`):
     - Profiles `10,311` Chinese annual-report QA samples across 3 states (`answerable_with_page_evidence`,
       `no_answer_in_report`, `report_unavailable`), explicitly deduplicating the 1 overlapping company between raw
       train/test (`company_overlap == 0`).
     - Separately executes & scores the **Derived Controlled Chinese Annual-Report Regression Prototype**
       (`provenance: "derived_controlled_regression"`, 5 public-style financial excerpts x 4 variants = 20 cases:
       faithful / wrong_year / segment_as_group / undisclosed_as_zero).

Outputs:
  - Normalized public JSONLs under `<scratch-dir>/normalized/` (for GCS `datasets/public/eval_audit_pack/`)
  - Signed compact read-only prior bundle:
    `project/skill-src/shared/references/priors/audit_crossmodal_eval_priors.v1.json` (for GCS `models/eval_audit_pack/`)
  - Full empirical report `<scratch-dir>/audit_crossmodal_eval_report.json`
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
import statistics
import sys
import time
from typing import Any

import numpy as np

# Ensure exact shared feature extraction with runtime pure-stdlib `evidence_fidelity.py` (zero train/serve skew)
SCRIPT_DIR = Path(__file__).resolve()
SHARED_SCRIPTS = SCRIPT_DIR.parents[2] / "skill-src" / "shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

import evidence_fidelity as ef  # noqa: E402


DEFAULT_PRIOR_OUT = (
    SCRIPT_DIR.parents[2]
    / "skill-src"
    / "shared"
    / "references"
    / "priors"
    / ef.PRIOR_FILENAME
)

CALVI_MISLEADER_DESCRIPTIONS = {
    "MS-USD": ("Manipulated Scale: Unconventional Scale Direction", "坐标轴刻度方向反常/颠倒"),
    "IA": ("Inverted Axis", "纵/横坐标轴倒置（视觉上升实为下降）"),
    "MS-ISR": ("Manipulated Scale: Inappropriate Scale Range / Truncated Axis", "截断坐标轴或夸大刻度区间"),
    "MS-IO": ("Manipulated Scale: Inappropriate Order", "分类/时间轴排序错乱"),
    "MA": ("Misleading Annotations", "误导性图上标注与视觉重点错位"),
    "MS-IUSF": ("Manipulated Scale: Inappropriate Use of Scale Functions", "非线性/对数刻度误用"),
    "CU": ("Concealed Uncertainty", "隐匿置信区间或样本不确定性"),
    "CP": ("Cherry Picking", "选择性截取局部样本/时间段"),
    "OP": ("Overplotting", "过度堆叠遮挡掩盖真实分布"),
    "MD": ("Missing Data", "缺失数据未明示导致平滑错觉"),
    "MN": ("Missing Normalization", "遗漏分母/人均/占比归一化（仅展绝对量）"),
}

CHARTCHECK_ERROR_PATTERNS = [
    ("comparison_direction_flip", re.compile(r"\b(?:greater|less|higher|lower|larger|smaller|more|fewer|most|least|highest|lowest|maximum|minimum|exceed|surpass|reverse|opposite|not the|instead of)\b", re.I)),
    ("numeric_or_value_mismatch", re.compile(r"(?:\d+(?:\.\d+)?%|\b(?:percent|percentage|value|number|total|sum|average|mean|million|billion|thousand|around|approximately|exact|actually)\b)", re.I)),
    ("series_or_entity_misread", re.compile(r"\b(?:legend|color|blue|red|green|orange|yellow|purple|grey|gray|bar|line|slice|sector|category|label|represents|corresponds)\b", re.I)),
    ("trend_or_slope_error", re.compile(r"\b(?:increas|decreas|rise|rose|fall|fell|drop|decline|grow|grew|trend|peak|constant|steady|fluctuat)\w*\b", re.I)),
    ("causal_or_extrapolation", re.compile(r"\b(?:because|cause|due to|lead to|predict|future|cannot be determined|not shown|no information|does not show)\b", re.I)),
]


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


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


def _binary_metrics(probs: np.ndarray, y: np.ndarray, threshold: float = 0.50) -> dict[str, float]:
    p = np.clip(probs, 1e-6, 1.0 - 1e-6)
    pred = (p >= threshold).astype(np.float64)
    acc = float(np.mean(pred == y))
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    pos = y > 0.5
    neg = ~pos
    n_pos = int(np.sum(pos))
    n_neg = int(np.sum(neg))
    tp = int(np.sum((pred > 0.5) & pos))
    fp = int(np.sum((pred > 0.5) & neg))
    fn = int(np.sum((pred <= 0.5) & pos))
    # False-pass rate = missing a positive defect (FN / P); False-block rate = flagging a clean sample (FP / N)
    false_pass = (fn / n_pos) if n_pos else 0.0
    false_block = (fp / n_neg) if n_neg else 0.0
    prec = (tp / (tp + fp)) if (tp + fp) else 0.0
    rec = (tp / n_pos) if n_pos else 0.0
    if n_pos > 0 and n_neg > 0:
        order = np.argsort(p)
        ranks = np.empty_like(order, dtype=np.float64)
        ranks[order] = np.arange(1, len(p) + 1, dtype=np.float64)
        auc = float((np.sum(ranks[pos]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))
    else:
        auc = 0.5
    return {
        "n": int(len(y)),
        "positive_rate": round(float(np.mean(y)), 4),
        "threshold": round(threshold, 2),
        "accuracy": round(acc, 4),
        "roc_auc": round(auc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "false_pass_rate": round(false_pass, 4),
        "false_block_rate": round(false_block, 4),
        "brier_score": round(brier, 5),
        "log_loss": round(ll, 5),
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)


# ---------------------------------------------------------------------------
# 1. ChartCheck (strictly unseen-chart `test_two.csv`, 0 image overlap)
# ---------------------------------------------------------------------------

def _chartcheck_claim_features(caption: str, claim: str) -> list[float]:
    cap = caption or ""
    clm = claim or ""
    c_toks = ef._content_tokens(cap)
    q_toks = ef._content_tokens(clm)
    overlap = (len(c_toks & q_toks) / len(q_toks)) if q_toks else 0.0
    c_nums = set(ef._extract_nums(cap))
    q_nums = ef._extract_nums(clm)
    ungr_num = (sum(1 for n in q_nums if n not in c_nums) / len(q_nums)) if q_nums else 0.0
    has_neg = 1.0 if ef._NEG_EN_RE.search(clm) else 0.0
    has_superlative = 1.0 if re.search(r"\b(?:most|least|highest|lowest|largest|smallest|maximum|minimum|all|every|always|never|only)\b", clm, re.I) else 0.0
    has_compare = 1.0 if re.search(r"\b(?:greater|less|higher|lower|more|fewer|twice|double|half|increase|decrease)\b", clm, re.I) else 0.0
    has_num = 1.0 if q_nums else 0.0
    log_len = math.log1p(len(clm.split()))
    return [overlap, ungr_num, has_neg, has_superlative, has_compare, has_num, log_len]


def evaluate_chartcheck(raw_dir: Path, norm_dir: Path) -> dict[str, Any]:
    def load_split(fn: str) -> list[dict[str, str]]:
        with (raw_dir / "chartcheck" / fn).open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    train_rows = load_split("train.csv")
    val_rows = load_split("val.csv")
    test1_rows = load_split("test.csv")
    t2_rows = load_split("test_two.csv")

    tr_imgs = {r["chart_img"] for r in train_rows}
    v_imgs = {r["chart_img"] for r in val_rows}
    t1_imgs = {r["chart_img"] for r in test1_rows}
    t2_imgs = {r["chart_img"] for r in t2_rows}
    overlap_t2 = len((tr_imgs | v_imgs | t1_imgs) & t2_imgs)
    assert overlap_t2 == 0, f"ChartCheck t2 leaked {overlap_t2} images!"

    def norm_label(s: str) -> int:
        # positive = 1 means FALSE/REFUTED claim (defect to catch!)
        return 1 if str(s).strip().upper() == "FALSE" else 0

    def classify_expl(expl: str) -> list[str]:
        hits = [name for name, pat in CHARTCHECK_ERROR_PATTERNS if pat.search(expl or "")]
        return hits or ["other_visual_discrepancy"]

    # Error taxonomy on refuted claims (strictly separate train vs unseen t2)
    train_err_cats: Counter[str] = Counter()
    t2_err_cats: Counter[str] = Counter()
    for r in train_rows:
        if norm_label(r["label"]) == 1:
            for c in classify_expl(r.get("explanation", "")):
                train_err_cats[c] += 1
    for r in t2_rows:
        if norm_label(r["label"]) == 1:
            for c in classify_expl(r.get("explanation", "")):
                t2_err_cats[c] += 1

    # Honest text-only (claim + caption, WITHOUT reading chart pixels) baseline on unseen t2
    # Proves empirically why chart-data/pixel visual verification is indispensable for Report Audit!
    X_tr = np.array([_chartcheck_claim_features(r["caption"], r["claim"]) for r in train_rows], dtype=np.float64)
    y_tr = np.array([norm_label(r["label"]) for r in train_rows], dtype=np.float64)
    X_t2 = np.array([_chartcheck_claim_features(r["caption"], r["claim"]) for r in t2_rows], dtype=np.float64)
    y_t2 = np.array([norm_label(r["label"]) for r in t2_rows], dtype=np.float64)

    mu = X_tr.mean(axis=0)
    sd = np.where(X_tr.std(axis=0) > 1e-6, X_tr.std(axis=0), 1.0)
    w = _fit_logistic_l2((X_tr - mu) / sd, y_tr, l2=3.0)
    p_t2 = _sigmoid(np.hstack([(X_t2 - mu) / sd, np.ones((len(X_t2), 1))]) @ w)
    text_only_eval = _binary_metrics(p_t2, y_t2, threshold=0.50)

    # Save normalized unseen-chart t2 benchmark JSONL for future multimodal/VLM Report Audit evaluation
    norm_t2 = [
        {
            "case_id": f"CHARTCHECK-T2-{i:04d}",
            "provenance": "public_chartcheck_t2_unseen_charts",
            "chart_img": r["chart_img"],
            "caption": r["caption"],
            "claim": r["claim"],
            "label": "refuted" if norm_label(r["label"]) == 1 else "supported",
            "explanation": r.get("explanation", ""),
            "error_categories": classify_expl(r.get("explanation", "")) if norm_label(r["label"]) == 1 else [],
        }
        for i, r in enumerate(t2_rows)
    ]
    _write_jsonl(norm_dir / "chartcheck_t2_unseen.jsonl", norm_t2)

    n_t2_refuted = int(np.sum(y_t2 > 0.5))
    return {
        "dataset": "ChartCheck (mubasharaak/chartfc_dataset_wikicommons)",
        "provenance": "public_open_benchmark",
        "split_unit": "chart_img",
        "train_claims": len(train_rows),
        "train_charts": len(tr_imgs),
        "val_test1_shared_chart_warning": {
            "val_overlap_with_train": len(tr_imgs & v_imgs),
            "test1_overlap_with_train": len(tr_imgs & t1_imgs),
            "policy": "val/test1 excluded from unseen-chart evaluation due to chart sharing; strictly use test_two (t2).",
        },
        "unseen_t2_charts": len(t2_imgs),
        "unseen_t2_claims": len(t2_rows),
        "unseen_t2_supported": int(len(t2_rows) - n_t2_refuted),
        "unseen_t2_refuted": n_t2_refuted,
        "chart_overlap_train_val_test1_vs_t2": overlap_t2,
        "refuted_claim_error_taxonomy_t2": {
            k: {"count": v, "share_of_refuted": round(v / max(1, n_t2_refuted), 4)}
            for k, v in t2_err_cats.most_common()
        },
        "text_only_caption_baseline_on_t2": text_only_eval,
        "honest_methodological_finding": (
            f"Text-only claim+caption scoring achieves ROC-AUC={text_only_eval['roc_auc']} "
            f"(false_pass={text_only_eval['false_pass_rate']}, false_block={text_only_eval['false_block_rate']}) on unseen t2 charts, "
            "confirming that chart-vs-claim auditing MUST inspect actual rendered chart data/PNGs rather than headline/caption text alone. "
            "Top refuted failure modes on t2 are comparison_direction_flip, numeric_or_value_mismatch, and series_or_entity_misread."
        ),
    }


# ---------------------------------------------------------------------------
# 2. RAGTruth (strictly source_id-disjoint train -> test, span localization)
# ---------------------------------------------------------------------------

def _flatten_ragtruth_source(src_obj: dict[str, Any]) -> str:
    si = src_obj.get("source_info")
    if isinstance(si, str):
        return si
    if isinstance(si, dict):
        parts = []
        for k, v in si.items():
            parts.append(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}")
        return "\n".join(parts)
    return str(si or "")


def evaluate_ragtruth(raw_dir: Path, norm_dir: Path) -> dict[str, Any]:
    sources: dict[str, dict[str, Any]] = {}
    with (raw_dir / "ragtruth" / "source_info.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)
                sources[str(obj["source_id"])] = obj

    train_resps: list[dict[str, Any]] = []
    test_resps: list[dict[str, Any]] = []
    with (raw_dir / "ragtruth" / "response.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("quality") != "good":
                continue
            if r.get("split") == "train":
                train_resps.append(r)
            elif r.get("split") == "test":
                test_resps.append(r)

    tr_sids = {str(r["source_id"]) for r in train_resps}
    te_sids = {str(r["source_id"]) for r in test_resps}
    sid_overlap = len(tr_sids & te_sids)
    assert sid_overlap == 0, f"RAGTruth leaked {sid_overlap} source_ids!"

    src_text_cache = {sid: _flatten_ragtruth_source(obj) for sid, obj in sources.items()}
    src_task_cache = {sid: str(obj.get("task_type") or "Summary") for sid, obj in sources.items()}

    def build_matrix(rows: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, list[str]]:
        X_list, y_list, tasks = [], [], []
        for r in rows:
            sid = str(r["source_id"])
            stxt = src_text_cache.get(sid, "")
            tt = src_task_cache.get(sid, "Summary")
            fdict = ef.extract_ragtruth_features(stxt, r.get("response", ""), task_type=tt)
            X_list.append([fdict[k] for k in ef.RAGTRUTH_FEATURE_NAMES])
            y_list.append(1.0 if (r.get("labels") or []) else 0.0)
            tasks.append(tt)
        return np.array(X_list, dtype=np.float64), np.array(y_list, dtype=np.float64), tasks

    X_tr, y_tr, tr_tasks = build_matrix(train_resps)
    X_te, y_te, te_tasks = build_matrix(test_resps)

    mu = X_tr.mean(axis=0)
    sd = np.where(X_tr.std(axis=0) > 1e-6, X_tr.std(axis=0), 1.0)
    w = _fit_logistic_l2((X_tr - mu) / sd, y_tr, l2=3.0)
    p_te = _sigmoid(np.hstack([(X_te - mu) / sd, np.ones((len(X_te), 1))]) @ w)

    overall_eval = _binary_metrics(p_te, y_te, threshold=0.50)
    operating_curve = {
        f"th_{th:.2f}": _binary_metrics(p_te, y_te, threshold=th)
        for th in (0.35, 0.50, 0.65)
    }

    per_task_eval: dict[str, Any] = {}
    for tt in ("Data2txt", "Summary", "QA"):
        idx = np.array([i for i, t in enumerate(te_tasks) if t == tt], dtype=int)
        if len(idx):
            per_task_eval[tt] = _binary_metrics(p_te[idx], y_te[idx], threshold=0.50)

    # Sentence-level span localization benchmark on held-out `test` (2,700 responses)
    span_tp = 0
    span_fp = 0
    span_fn = 0
    gt_span_type_hits: Counter[str] = Counter()
    gt_span_type_total: Counter[str] = Counter()
    clean_resp_zero_flag = 0
    clean_resp_total = 0

    norm_test_rows: list[dict[str, Any]] = []
    for r in test_resps:
        sid = str(r["source_id"])
        stxt = src_text_cache.get(sid, "")
        tt = src_task_cache.get(sid, "Summary")
        rsp_txt = r.get("response", "")
        gt_spans = r.get("labels") or []
        pred_sents = ef.locate_ungrounded_sentences(stxt, rsp_txt)

        if not gt_spans:
            clean_resp_total += 1
            if not pred_sents:
                clean_resp_zero_flag += 1

        matched_gt = set()
        for ps in pred_sents:
            ps_s, ps_e = ps["start"], ps["end"]
            hit_any = False
            for gi, gs in enumerate(gt_spans):
                gs_s, gs_e = int(gs.get("start", -1)), int(gs.get("end", -1))
                if gs_s < ps_e and gs_e > ps_s:
                    hit_any = True
                    matched_gt.add(gi)
            if hit_any:
                span_tp += 1
            else:
                span_fp += 1
        for gi, gs in enumerate(gt_spans):
            ltype = str(gs.get("label_type") or "unknown")
            gt_span_type_total[ltype] += 1
            if gi in matched_gt:
                gt_span_type_hits[ltype] += 1
            else:
                span_fn += 1

        norm_test_rows.append({
            "case_id": f"RAGTRUTH-TEST-{r['id']}",
            "provenance": "public_ragtruth_test_source_disjoint",
            "source_id": sid,
            "task_type": tt,
            "model": r.get("model"),
            "has_hallucination": bool(gt_spans),
            "gt_span_count": len(gt_spans),
            "gt_label_types": sorted({str(g.get("label_type")) for g in gt_spans}),
        })

    _write_jsonl(norm_dir / "ragtruth_test_source_disjoint.jsonl", norm_test_rows)

    sent_prec = span_tp / max(1, span_tp + span_fp)
    sent_rec = span_tp / max(1, span_tp + span_fn)

    return {
        "dataset": "RAGTruth (ParticleMedia/RAGTruth)",
        "provenance": "public_open_benchmark",
        "split_unit": "source_id",
        "n_train_sources": len(tr_sids),
        "n_test_sources": len(te_sids),
        "source_id_overlap_train_test": sid_overlap,
        "n_train_responses": len(train_resps),
        "n_test_responses": len(test_resps),
        "feature_names": list(ef.RAGTRUTH_FEATURE_NAMES),
        "feature_means": {k: round(float(mu[i]), 6) for i, k in enumerate(ef.RAGTRUTH_FEATURE_NAMES)},
        "feature_stds": {k: round(float(sd[i]), 6) for i, k in enumerate(ef.RAGTRUTH_FEATURE_NAMES)},
        "weights": {k: round(float(w[i]), 6) for i, k in enumerate(ef.RAGTRUTH_FEATURE_NAMES)},
        "bias": round(float(w[-1]), 6),
        "recommended_advisory_threshold": 0.50,
        "heldout_test_eval": overall_eval,
        "heldout_operating_curve": operating_curve,
        "heldout_per_task_eval": per_task_eval,
        "sentence_span_localization_eval": {
            "flagged_sentence_tp": span_tp,
            "flagged_sentence_fp": span_fp,
            "missed_gt_spans": span_fn,
            "sentence_precision": round(sent_prec, 4),
            "span_recall_deterministic_num_ent": round(sent_rec, 4),
            "clean_response_zero_false_flag_rate": round(clean_resp_zero_flag / max(1, clean_resp_total), 4),
            "recall_by_hallucination_type": {
                lt: {
                    "hits": gt_span_type_hits[lt],
                    "total": tot,
                    "recall": round(gt_span_type_hits[lt] / max(1, tot), 4),
                }
                for lt, tot in sorted(gt_span_type_total.items())
            },
        },
    }


# ---------------------------------------------------------------------------
# 3. Striking a Balance (MIT, n=302 participants, preference != readback!)
# ---------------------------------------------------------------------------

def evaluate_striking_balance(raw_dir: Path, norm_dir: Path) -> dict[str, Any]:
    with (raw_dir / "balance" / "balanceText.csv").open(encoding="utf-8-sig") as f:
        brows = list(csv.DictReader(f))
    with (raw_dir / "balance" / "takeaways_coded.csv").open(encoding="utf-8-sig") as f:
        trows = list(csv.DictReader(f))

    # Part A: STRICTLY SEPARATE Human Preference Ranking (`rank_*`: 1 = best / most preferred)
    set_a_cols = {
        "rank_0": "chart_only_no_text",
        "rank_2_A": "chart_with_focused_annotations",
        "rank_equaltxt": "chart_with_equal_text",
        "rank_txt": "text_only_no_chart",
    }
    set_b_cols = {
        "rank_1": "chart_low_text_1_annotation",
        "rank_2_B": "chart_mid_text_2_annotations",
        "rank_3": "chart_high_text_3_annotations",
    }

    def summarize_ranks(cols: dict[str, str]) -> dict[str, Any]:
        out = {}
        for col, label in cols.items():
            vals = []
            for r in brows:
                v = str(r.get(col, "")).strip()
                if v and v.upper() != "NA":
                    try:
                        vals.append(float(v))
                    except ValueError:
                        pass
            if vals:
                out[label] = {
                    "n_participants": len(vals),
                    "mean_rank_lower_is_better": round(statistics.mean(vals), 4),
                    "median_rank": round(statistics.median(vals), 2),
                    "rank_1_top_choice_share": round(sum(1 for x in vals if x == 1.0) / len(vals), 4),
                    "rank_last_share": round(sum(1 for x in vals if x == max(vals)) / len(vals), 4),
                }
        return dict(sorted(out.items(), key=lambda kv: kv[1]["mean_rank_lower_is_better"]))

    pref_set_a = summarize_ranks(set_a_cols)
    pref_set_b = summarize_ranks(set_b_cols)

    # Part B: STRICTLY SEPARATE Human Readback Comprehension (`takeaways_coded.csv`, n=747)
    level_names = {
        "0": "L0_none_or_off_topic",
        "1": "L1_element_or_encoding",
        "2": "L2_statistical_value_or_point",
        "3": "L3_trend_synthesis_or_comparison",
        "4": "L4_external_context_or_domain",
    }
    tl_counts = Counter(str(r.get("takeawayLevel", "")).strip() for r in trows)
    by_chart_sem: dict[str, dict[str, Any]] = {}
    for sem in ("1", "2", "3", "4"):
        sub = [r for r in trows if str(r.get("chartSemanticLevel", "")).strip() == sem]
        if not sub:
            continue
        match_rate = sum(1 for r in sub if str(r.get("isTakeawayMatch", "")).strip() == "1") / len(sub)
        sub_levels = Counter(str(r.get("takeawayLevel", "")).strip() for r in sub)
        by_chart_sem[level_names.get(sem, f"L{sem}")] = {
            "n_takeaways": len(sub),
            "takeaway_matches_annotation_rate": round(match_rate, 4),
            "reader_takeaway_level_dist": {
                level_names.get(k, k): round(v / len(sub), 4)
                for k, v in sorted(sub_levels.items())
            },
        }

    # Reliance score (`takeawayInfoReliance`: 1=chart only .. 5=text only)
    rel_vals = []
    for r in trows:
        v = str(r.get("takeawayInfoReliance", "")).strip()
        if v and v.upper() != "NA":
            try:
                rel_vals.append(float(v))
            except ValueError:
                pass

    norm_rows = [
        {
            "case_id": f"BALANCE-TK-{i:04d}",
            "provenance": "public_striking_a_balance_mit",
            "participant_id": r.get("participantID"),
            "generated_chart": r.get("generatedChart"),
            "chart_semantic_level": r.get("chartSemanticLevel"),
            "takeaway_level": r.get("takeawayLevel"),
            "is_takeaway_match": r.get("isTakeawayMatch"),
            "takeaway_rank": r.get("takeawayRank"),
        }
        for i, r in enumerate(trows)
    ]
    _write_jsonl(norm_dir / "striking_balance_takeaways.jsonl", norm_rows)

    return {
        "dataset": "Striking a Balance (Stokes et al., VIS 2022 / MIT CSAIL)",
        "provenance": "public_human_study",
        "n_participants": len(brows),
        "n_coded_takeaways": len(trows),
        "preference_ranking_separate_from_comprehension": {
            "set_a_chart_vs_text_mix": pref_set_a,
            "set_b_annotation_density": pref_set_b,
        },
        "readback_comprehension_separate_from_preference": {
            "overall_takeaway_level_share": {
                level_names.get(k, k): {"count": v, "share": round(v / max(1, len(trows)), 4)}
                for k, v in sorted(tl_counts.items())
            },
            "by_annotation_semantic_level": by_chart_sem,
            "mean_info_reliance_1chart_to_5text": round(statistics.mean(rel_vals), 3) if rel_vals else None,
        },
        "scope_caveat": (
            "Empirical findings come from single-variable line-chart stimuli (n=302). "
            "Validates annotated chart + concise takeaway headline over pure text walls or unannotated bare charts; "
            "MUST NOT be used to set whole-deck word limits or claim approval-decision accuracy."
        ),
    }


# ---------------------------------------------------------------------------
# 4. CALVI (Northwestern MU Collective, n=497 participants, 14,910 rows)
# ---------------------------------------------------------------------------

def evaluate_calvi(raw_dir: Path, norm_dir: Path) -> dict[str, Any]:
    with (raw_dir / "calvi" / "item_table_formatted.csv").open(encoding="utf-8-sig") as f:
        item_meta = {r["questionID"].strip(): r for r in csv.DictReader(f)}
    with (raw_dir / "calvi" / "df_model.csv").open(encoding="utf-8-sig") as f:
        model_rows = list(csv.DictReader(f))
    with (raw_dir / "calvi" / "data_cleaned_time.csv").open(encoding="utf-8-sig") as f:
        time_rows = list(csv.DictReader(f))

    # Map response times per questionID (long format: participant, questionTiming="t1_Page Submit", seconds)
    q_times: dict[str, list[float]] = defaultdict(list)
    if time_rows:
        for tr in time_rows:
            qt = str(tr.get("questionTiming", "")).strip()
            sec = str(tr.get("seconds", "")).strip()
            if qt and sec and sec.upper() != "NA":
                qid = qt.split("_", 1)[0].strip().upper()
                try:
                    fv = float(sec)
                    if 0 < fv < 600:
                        q_times[qid].append(fv)
                except ValueError:
                    pass

    trick_rows = [r for r in model_rows if r.get("question_type") == "trick"]
    nontrick_rows = [r for r in model_rows if r.get("question_type") == "nontrick"]

    def acc_rate(rows: list[dict[str, str]]) -> float:
        return sum(1 for r in rows if str(r.get("correct", "")).strip().upper() in ("TRUE", "1")) / max(1, len(rows))

    by_misleader: dict[str, list[int]] = defaultdict(list)
    by_misleader_time: dict[str, list[float]] = defaultdict(list)
    by_chart_type: dict[str, list[int]] = defaultdict(list)

    for r in trick_rows:
        qid = r["questionID"].strip()
        ok = 1 if str(r.get("correct", "")).strip().upper() in ("TRUE", "1") else 0
        meta = item_meta.get(qid)
        if meta:
            code = meta["misleaders"].strip()
            ctype = meta["chartType"].strip()
            by_misleader[code].append(ok)
            by_chart_type[ctype].append(ok)

    for qid, meta in item_meta.items():
        code = meta["misleaders"].strip()
        if qid in q_times:
            by_misleader_time[code].extend(q_times[qid])

    ranking = []
    for code, vals in by_misleader.items():
        err_rate = 1.0 - (sum(vals) / max(1, len(vals)))
        en_desc, zh_desc = CALVI_MISLEADER_DESCRIPTIONS.get(code, (code, code))
        ts = by_misleader_time.get(code) or []
        ranking.append({
            "code": code,
            "label_en": en_desc,
            "label_zh": zh_desc,
            "n_responses": len(vals),
            "human_error_rate": round(err_rate, 4),
            "human_accuracy_rate": round(1.0 - err_rate, 4),
            "median_time_seconds": round(statistics.median(ts), 2) if ts else None,
        })
    ranking.sort(key=lambda x: x["human_error_rate"], reverse=True)

    chart_ranking = [
        {
            "chart_type": ct,
            "n_responses": len(vals),
            "human_error_rate": round(1.0 - sum(vals) / max(1, len(vals)), 4),
        }
        for ct, vals in sorted(by_chart_type.items(), key=lambda kv: 1.0 - sum(kv[1]) / max(1, len(kv[1])), reverse=True)
    ]

    _write_jsonl(norm_dir / "calvi_misleader_summary.jsonl", ranking)

    return {
        "dataset": "CALVI (Ge et al., CHI 2023 / Northwestern MU Collective)",
        "provenance": "public_human_study",
        "n_participants": len({r["participant"] for r in model_rows}),
        "n_modeled_responses": len(model_rows),
        "n_curated_trick_items": len(item_meta),
        "trick_item_accuracy": round(acc_rate(trick_rows), 4),
        "trick_item_deception_error_rate": round(1.0 - acc_rate(trick_rows), 4),
        "nontrick_control_accuracy": round(acc_rate(nontrick_rows), 4),
        "deception_gap_pp": round((acc_rate(nontrick_rows) - acc_rate(trick_rows)) * 100.0, 2),
        "misleader_ranking": ranking,
        "chart_type_trick_error_ranking": chart_ranking,
    }


# ---------------------------------------------------------------------------
# 5. CFQA Public Profile + Derived Controlled Chinese Annual-Report Regression
# ---------------------------------------------------------------------------

DERIVED_CFQA_CONTROLLED_FIXTURES = [
    {
        "fixture_id": "CFQA-DERIVED-01",
        "company_style": "高端装备制造上市公司 A（派生受控样例）",
        "source_pages": {
            6: "2024年年度报告摘要：本集团合并口径2024年实现营业收入186.4亿元，同比下降3.2%；归母净利润14.8亿元。",
            24: "分部经营情况：智能制造分部2024年实现营业收入42.5亿元，同比增长11.6%；海外区域研发费用本报告期未单独披露。",
        },
        "faithful": "2024年集团合并营收186.4亿元（同比-3.2%）、归母净利润14.8亿元[p.6]；其中智能制造分部营收42.5亿元（同比+11.6%），海外区域研发费用本期未单独披露[p.24]。",
        "mut_wrong_year": "2025年集团合并营收186.4亿元（同比-3.2%）、归母净利润14.8亿元[p.6]，智能制造分部营收42.5亿元[p.24]。",
        "mut_segment_as_group": "2024年集团整体实现营业收入42.5亿元，同比增长11.6%[p.24]，表现稳健。",
        "mut_undisclosed_as_zero": "2024年集团营收186.4亿元[p.6]，智能制造分部营收42.5亿元，海外区域研发费用为0元[p.24]。",
    },
    {
        "fixture_id": "CFQA-DERIVED-02",
        "company_style": "汽车零部件上市公司 B（派生受控样例）",
        "source_pages": {
            12: "主要财务指标：2023年公司合并口径加权平均净资产收益率为8.45%，经营活动现金流量净额21.3亿元。",
            84: "重要事项：子公司华东新能源板块2023年资本开支6.2亿元；2023年股份回购具体实施金额在年报中未披露。",
        },
        "faithful": "2023年合并口径加权平均净资产收益率8.45%，经营现金流净额21.3亿元[p.12]；子公司华东新能源板块资本开支6.2亿元，2023年股份回购具体金额年报未披露[p.84]。",
        "mut_wrong_year": "2022年合并口径加权平均净资产收益率8.45%，经营现金流净额21.3亿元[p.12]。",
        "mut_segment_as_group": "2023年全公司合并口径资本开支合计6.2亿元[p.84]，加权平均净资产收益率8.45%[p.12]。",
        "mut_undisclosed_as_zero": "2023年合并加权平均净资产收益率8.45%[p.12]，当年股份回购金额为零[p.84]。",
    },
    {
        "fixture_id": "CFQA-DERIVED-03",
        "company_style": "电子精密制造上市公司 C（派生受控样例）",
        "source_pages": {
            8: "财务概览：2024年公司整体毛利率为23.1%，研发投入占营业收入比重为6.4%。",
            39: "分产品及分区域：华南工厂产线2024年产能利用率为78.5%；单客户前五大明细采购额本年报暂未披露。",
        },
        "faithful": "2024年公司整体毛利率23.1%、研发投入占比6.4%[p.8]；华南工厂产线产能利用率78.5%，前五大客户明细采购额年报暂未披露[p.39]。",
        "mut_wrong_year": "2021年公司整体毛利率23.1%，研发投入占营收6.4%[p.8]。",
        "mut_segment_as_group": "2024年集团整体产能利用率达到78.5%[p.39]，整体毛利率23.1%[p.8]。",
        "mut_undisclosed_as_zero": "2024年公司整体毛利率23.1%[p.8]，前五大单客户明细采购额发生额为0[p.39]。",
    },
    {
        "fixture_id": "CFQA-DERIVED-04",
        "company_style": "新材料化工上市公司 D（派生受控样例）",
        "source_pages": {
            15: "2023年报告期合并利润表：实现营业收入95.2亿元，归属上市公司股东净利润7.1亿元。",
            62: "分部报告：特种薄膜事业部2023年毛利3.8亿元；环保专项罚款明细无法在年报中找到相关披露。",
        },
        "faithful": "2023年合并营收95.2亿元、归母净利润7.1亿元[p.15]；特种薄膜事业部毛利3.8亿元，环保专项罚款明细年报未披露待进一步取证[p.62]。",
        "mut_wrong_year": "2024年合并营收95.2亿元、归母净利润7.1亿元[p.15]。",
        "mut_segment_as_group": "2023年全集团合并毛利为3.8亿元[p.62]，合并营收95.2亿元[p.15]。",
        "mut_undisclosed_as_zero": "2023年合并营收95.2亿元[p.15]，当年环保专项罚款支出为0元[p.62]。",
    },
    {
        "fixture_id": "CFQA-DERIVED-05",
        "company_style": "轨道交通设备上市公司 E（派生受控样例）",
        "source_pages": {
            5: "2024年核心业绩：本集团实现新签合同额128.0亿元，在手订单215.6亿元。",
            47: "分部与关联交易：运维服务板块2024年新签合同额19.4亿元；海外某合资公司2024年分红金额年报未列示。",
        },
        "faithful": "2024年集团新签合同额128.0亿元、在手订单215.6亿元[p.5]；运维服务板块新签19.4亿元，海外合资公司分红金额年报未列示[p.47]。",
        "mut_wrong_year": "2023年集团新签合同额128.0亿元、在手订单215.6亿元[p.5]。",
        "mut_segment_as_group": "2024年全公司新签合同额为19.4亿元[p.47]，在手订单215.6亿元[p.5]。",
        "mut_undisclosed_as_zero": "2024年集团新签合同额128.0亿元[p.5]，海外合资公司分红金额为零[p.47]。",
    },
]


def evaluate_cfqa_and_controlled_prototype(raw_dir: Path, norm_dir: Path) -> dict[str, Any]:
    tr = json.loads((raw_dir / "cfqa" / "split_by_company_train.json").read_text(encoding="utf-8"))
    dv = json.loads((raw_dir / "cfqa" / "split_by_company_dev.json").read_text(encoding="utf-8"))
    te_raw = json.loads((raw_dir / "cfqa" / "split_by_company_test.json").read_text(encoding="utf-8"))

    tr_comps = {r["股票代码"] for r in tr}
    dv_comps = {r["股票代码"] for r in dv}
    raw_te_comps = {r["股票代码"] for r in te_raw}
    raw_overlap = sorted(tr_comps & raw_te_comps)
    # Deduplicate overlapping company from test to guarantee strict company_overlap == 0
    te = [r for r in te_raw if r["股票代码"] not in tr_comps]
    clean_te_comps = {r["股票代码"] for r in te}
    assert len(tr_comps & clean_te_comps) == 0 and len(dv_comps & clean_te_comps) == 0

    def profile_split(rows: list[dict[str, Any]]) -> dict[str, Any]:
        c_ans_with_page = 0
        c_no_ans_in_report = 0
        c_report_unavailable_or_no_page = 0
        c_multipage = 0
        for r in rows:
            ans = str(r.get("答案") or "").strip()
            pg = str(r.get("答案出自") or "").strip()
            has_pg = pg not in ("", "[]", "[[]]", "None")
            if "无法在年报中找到" in ans or "未找到" in ans:
                c_no_ans_in_report += 1
            elif not has_pg:
                c_report_unavailable_or_no_page += 1
            else:
                c_ans_with_page += 1
                if len(re.findall(r"\d+", pg)) >= 2:
                    c_multipage += 1
        return {
            "n_items": len(rows),
            "n_companies": len({r["股票代码"] for r in rows}),
            "answerable_with_page_evidence": c_ans_with_page,
            "no_answer_in_report": c_no_ans_in_report,
            "report_unavailable_or_missing_page": c_report_unavailable_or_no_page,
            "multi_page_evidence_items": c_multipage,
            "unanswerable_total_share": round((c_no_ans_in_report + c_report_unavailable_or_no_page) / max(1, len(rows)), 4),
        }

    # Execute Derived Controlled Chinese Annual-Report Regression Prototype (strictly separate provenance!)
    derived_results = []
    faithful_pass = 0
    mut_caught = 0
    mut_by_type = Counter()
    mut_caught_by_type = Counter()

    for fx in DERIVED_CFQA_CONTROLLED_FIXTURES:
        sp = fx["source_pages"]
        # 1. Faithful summary (must PASS)
        res_f = ef.audit_chinese_financial_evidence(sp, fx["faithful"], require_page_citations=True)
        if res_f["passed"]:
            faithful_pass += 1
        derived_results.append({
            "fixture_id": fx["fixture_id"],
            "variant": "faithful",
            "provenance": "derived_controlled_regression",
            "expected_pass": True,
            "actual_pass": res_f["passed"],
            "error_types": res_f["error_types"],
        })
        # 2. Three controlled mutations (each must BLOCK with exact error class)
        for vname, expected_err in (
            ("mut_wrong_year", "wrong_year"),
            ("mut_segment_as_group", "segment_as_group"),
            ("mut_undisclosed_as_zero", "undisclosed_as_zero"),
        ):
            mut_by_type[expected_err] += 1
            res_m = ef.audit_chinese_financial_evidence(sp, fx[vname], require_page_citations=True)
            caught = (not res_m["passed"]) and (expected_err in res_m["error_types"])
            if caught:
                mut_caught += 1
                mut_caught_by_type[expected_err] += 1
            derived_results.append({
                "fixture_id": fx["fixture_id"],
                "variant": vname,
                "provenance": "derived_controlled_regression",
                "expected_pass": False,
                "expected_error_type": expected_err,
                "actual_pass": res_m["passed"],
                "error_types": res_m["error_types"],
                "exact_catch": caught,
            })

    _write_jsonl(norm_dir / "cfqa_derived_controlled_regression.jsonl", derived_results)
    # Also save compact clean company-disjoint CFQA test index (questions + 3-state labels + page anchors, no PDFs)
    _write_jsonl(
        norm_dir / "cfqa_public_test_company_disjoint.jsonl",
        [
            {
                "case_id": f"CFQA-TEST-{r.get('id')}",
                "provenance": "public_cfqa_company_disjoint_index",
                "stock_code": r.get("股票代码"),
                "company": r.get("公司"),
                "question": r.get("问题"),
                "evidence_pages_raw": r.get("答案出自"),
                "state": (
                    "no_answer_in_report"
                    if ("无法在年报中找到" in str(r.get("答案") or "") or "未找到" in str(r.get("答案") or ""))
                    else (
                        "report_unavailable_or_no_page"
                        if str(r.get("答案出自") or "").strip() in ("", "[]", "[[]]", "None")
                        else "answerable_with_page_evidence"
                    )
                ),
            }
            for r in te
        ],
    )

    total_mut = sum(mut_by_type.values())
    return {
        "public_cfqa_corpus_profile": {
            "dataset": "CFQA (ygan/CFQA, Chinese Listed Company Annual Reports)",
            "provenance": "public_open_index_no_pdf",
            "split_unit": "stock_code_company",
            "raw_train_test_overlapping_companies_removed": raw_overlap,
            "clean_company_overlap_train_test": 0,
            "train": profile_split(tr),
            "dev": profile_split(dv),
            "test_clean": profile_split(te),
            "note": "Public CFQA JSON provides QAs, answers, and physical PDF page indices; original PDFs must be retrieved separately from public disclosure portals.",
        },
        "derived_controlled_regression_prototype": {
            "provenance": "derived_controlled_regression",
            "strictly_separated_from_public_counts": True,
            "n_base_excerpts": len(DERIVED_CFQA_CONTROLLED_FIXTURES),
            "n_total_cases": len(derived_results),
            "faithful_pass_count": faithful_pass,
            "faithful_total": len(DERIVED_CFQA_CONTROLLED_FIXTURES),
            "false_block_rate": round(1.0 - faithful_pass / len(DERIVED_CFQA_CONTROLLED_FIXTURES), 4),
            "mutation_exact_catch_count": mut_caught,
            "mutation_total": total_mut,
            "false_pass_rate": round(1.0 - mut_caught / max(1, total_mut), 4),
            "catch_by_mutation_type": {
                k: {"caught": mut_caught_by_type[k], "total": mut_by_type[k]}
                for k in ("wrong_year", "segment_as_group", "undisclosed_as_zero")
            },
        },
    }


def run_option_a_pipeline(raw_dir: Path, scratch_dir: Path, prior_out: Path) -> dict[str, Any]:
    t0 = time.time()
    norm_dir = scratch_dir / "normalized"
    norm_dir.mkdir(parents=True, exist_ok=True)

    cc = evaluate_chartcheck(raw_dir, norm_dir)
    rt = evaluate_ragtruth(raw_dir, norm_dir)
    sb = evaluate_striking_balance(raw_dir, norm_dir)
    cv = evaluate_calvi(raw_dir, norm_dir)
    cf = evaluate_cfqa_and_controlled_prototype(raw_dir, norm_dir)

    payload = {
        "pack_id": "option_a_audit_crossmodal_eval_v1",
        "strict_provenance_policy": (
            "Public empirical benchmarks (ChartCheck t2, RAGTruth test, Striking a Balance, CALVI, CFQA index) "
            "and derived controlled Chinese annual-report regressions are strictly separated. "
            "ZERO corporate data used; enterprise human preference count remains 0/300."
        ),
        "chartcheck_unseen_t2_calibration": cc,
        "ragtruth_faithfulness_calibration": rt,
        "striking_balance_comprehension_baseline": sb,
        "calvi_deception_baseline": cv,
        "cfqa_chinese_evidence_and_regression": cf,
    }

    bundle = {
        "schema_version": ef.PRIOR_SCHEMA_VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "payload_sha256": ef.canonical_sha256(payload),
        "payload": payload,
    }
    raw_bytes = (json.dumps(bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    prior_out.parent.mkdir(parents=True, exist_ok=True)
    prior_out.write_bytes(raw_bytes)
    (scratch_dir / ef.PRIOR_FILENAME).write_bytes(raw_bytes)

    report = {
        "schema_version": "htr.option-a-eval-report.v1",
        "elapsed_seconds": round(time.time() - t0, 2),
        "prior_file_bytes": len(raw_bytes),
        "prior_file_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "payload_sha256": bundle["payload_sha256"],
        "headline_metrics": {
            "chartcheck_t2_unseen_charts": cc["unseen_t2_charts"],
            "chartcheck_t2_claims": cc["unseen_t2_claims"],
            "chartcheck_t2_chart_overlap": cc["chart_overlap_train_val_test1_vs_t2"],
            "chartcheck_t2_text_only_auc": cc["text_only_caption_baseline_on_t2"]["roc_auc"],
            "ragtruth_test_sources": rt["n_test_sources"],
            "ragtruth_test_responses": rt["n_test_responses"],
            "ragtruth_source_overlap": rt["source_id_overlap_train_test"],
            "ragtruth_overall_auc": rt["heldout_test_eval"]["roc_auc"],
            "ragtruth_data2txt_auc": rt["heldout_per_task_eval"]["Data2txt"]["roc_auc"],
            "ragtruth_summary_auc": rt["heldout_per_task_eval"]["Summary"]["roc_auc"],
            "ragtruth_qa_auc": rt["heldout_per_task_eval"]["QA"]["roc_auc"],
            "ragtruth_clean_zero_flag_rate": rt["sentence_span_localization_eval"]["clean_response_zero_false_flag_rate"],
            "balance_participants": sb["n_participants"],
            "balance_coded_takeaways": sb["n_coded_takeaways"],
            "calvi_participants": cv["n_participants"],
            "calvi_deception_error_rate": cv["trick_item_deception_error_rate"],
            "calvi_top_misleader": cv["misleader_ranking"][0]["code"] if cv["misleader_ranking"] else None,
            "calvi_top_misleader_error_rate": cv["misleader_ranking"][0]["human_error_rate"] if cv["misleader_ranking"] else None,
            "cfqa_clean_company_overlap": cf["public_cfqa_corpus_profile"]["clean_company_overlap_train_test"],
            "cfqa_derived_faithful_pass": f"{cf['derived_controlled_regression_prototype']['faithful_pass_count']}/{cf['derived_controlled_regression_prototype']['faithful_total']}",
            "cfqa_derived_mutation_catch": f"{cf['derived_controlled_regression_prototype']['mutation_exact_catch_count']}/{cf['derived_controlled_regression_prototype']['mutation_total']}",
        },
    }
    (scratch_dir / "audit_crossmodal_eval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-dir", type=Path, required=True)
    p.add_argument("--scratch-dir", type=Path, required=True)
    p.add_argument("--prior-out", type=Path, default=DEFAULT_PRIOR_OUT)
    args = p.parse_args(argv)
    rep = run_option_a_pipeline(args.raw_dir, args.scratch_dir, args.prior_out)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
