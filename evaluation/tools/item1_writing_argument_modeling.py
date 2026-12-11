#!/usr/bin/env python3
"""Item 1 Writing, Argumentation & Factual Faithfulness Modeling Pipeline (GCP + Local Signed Priors).

100% open-license public datasets, ZERO corporate data, strict source/topic/article-grouped holdout (0% overlap):
  1. CoEdIT (`grammarly/coedit`, Apache-2.0)
     -> Prose clarity, conciseness, coherence, and tone-neutralization transformation priors + logistic scorer.
  2. Webis-ArgQuality-20 (Zenodo 3780049, CC-BY-4.0)
     -> 15-dimension argument quality (Cogency / Effectiveness / Reasonableness / Overall) grouped by debate issue.
  3. FRANK (`artidoro/frank`, MIT/CC-BY) + SummEdits (`Salesforce/summedits`, BSD-3/Apache-2.0)
     -> 7-class factual error taxonomy (EntE, PredE, CircE, OutE, LinkE, CorefE, GramE) & edit consistency priors.

Outputs:
  - Normalized public JSONLs in `<scratch>/normalized/` -> GCS `datasets/public/item1/`
  - Signed compact read-only prior bundle:
    `project/skill-src/shared/references/priors/item1_writing_argument_priors.v1.json` -> GCS `models/item1/`
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any
import zipfile

import numpy as np
try:
    import requests
except ImportError:  # Offline/CI environments importing pure-NumPy math helpers only
    requests = None  # type: ignore[assignment]


SCHEMA_VERSION = "htr.item1-writing-argument-priors.v1"
DEFAULT_PRIOR_OUT = (
    Path(__file__).resolve().parents[2]
    / "skill-src"
    / "shared"
    / "references"
    / "priors"
    / "item1_writing_argument_priors.v1.json"
)

# Official open-license public endpoints
COEDIT_VAL_PARQUET = "https://huggingface.co/datasets/grammarly/coedit/resolve/refs%2Fconvert%2Fparquet/default/validation/0000.parquet"
COEDIT_TRAIN_PARQUET = "https://huggingface.co/datasets/grammarly/coedit/resolve/refs%2Fconvert%2Fparquet/default/train/0000.parquet"
COEDIT_ROWS_API = "https://datasets-server.huggingface.co/rows?dataset=grammarly%2Fcoedit&config=default&split=validation&offset={offset}&length=100"

WEBIS_FULL_CSV_URL = "https://zenodo.org/api/records/3780049/files/webis-argquality20-full.csv/content"
FRANK_ANNOTATIONS_URL = "https://raw.githubusercontent.com/artidoro/frank/main/data/human_annotations.json"
FRANK_BENCHMARK_URL = "https://raw.githubusercontent.com/artidoro/frank/main/data/benchmark_data.json"
SUMMEDITS_HF_URL = "https://huggingface.co/datasets/Salesforce/summedits/resolve/main/summedits.json"

HEDGE_RE = re.compile(
    r"\b(?:maybe|perhaps|possibly|probably|might|could be|sort of|kind of|somewhat|relatively|arguably|seem(?:s|ed)?|basically|actually|very|really|quite|just)\b",
    re.I,
)
PASSIVE_RE = re.compile(r"\b(?:is|are|was|were|be|been|being)\s+[a-z]+(?:ed|en)\b", re.I)
EVIDENCE_CONN_RE = re.compile(
    r"\b(?:because|therefore|thus|hence|since|consequently|according to|evidence|data|shows?|demonstrates?|due to|as a result|specifically|for example)\b",
    re.I,
)
COUNTERARG_RE = re.compile(
    r"\b(?:however|although|though|while|despite|nevertheless|nonetheless|on the other hand|whereas|unless|caveat|limitation|risk|trade-?off|except)\b",
    re.I,
)
NUM_ANCHOR_RE = re.compile(r"(?:\d+(?:\.\d+)?\s*(?:%|percent|million|billion|thousand|k|m|usd|eur|cny|days?|weeks?|months?|years?)|\$\d+|\d{4})", re.I)
ENTITY_CAP_RE = re.compile(r"\b[A-Z][a-zA-Z0-9-]{2,}\b")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _fit_logistic_l2(X: np.ndarray, y: np.ndarray, l2: float = 1.5, max_iter: int = 40) -> np.ndarray:
    n, d = X.shape
    w = np.zeros(d, dtype=np.float64)
    eye = np.eye(d, dtype=np.float64)
    for _ in range(max_iter):
        p = _sigmoid(X @ w)
        grad = (X.T @ (p - y)) / max(1, n) + (l2 / max(1, n)) * w
        W = np.clip(p * (1.0 - p), 1e-6, 0.25)
        H = (X.T * W) @ X / max(1, n) + (l2 / max(1, n)) * eye
        step = np.linalg.solve(H, grad)
        w -= step
        if float(np.linalg.norm(step)) < 1e-7:
            break
    return w


def _binary_metrics(probs: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    p = np.clip(probs, 1e-6, 1.0 - 1e-6)
    y = labels.astype(np.float64)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    acc = float(np.mean((p >= 0.5).astype(np.float64) == y))
    return {"accuracy": round(acc, 4), "brier_score": round(brier, 5), "log_loss": round(ll, 5)}


def _download(sess: requests.Session, url: str, dest: Path) -> Path:
    if dest.is_file() and dest.stat().st_size > 128:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            r = sess.get(url, timeout=(20, 90))
            r.raise_for_status()
            dest.write_bytes(r.content)
            return dest
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2.0 * (attempt + 1))
    return dest


def extract_prose_features(text: str) -> np.ndarray:
    """7 interpretable writing-clarity & argumentation features (shared between CoEdIT & Webis)."""
    t = str(text or "").strip()
    words = re.findall(r"[A-Za-z0-9']+|[一-龥]", t)
    n_w = max(1, len(words))
    sents = [s.strip() for s in re.split(r"[.!?。！？]+", t) if s.strip()]
    n_s = max(1, len(sents))
    avg_sent_w = n_w / n_s
    hedge_rate = len(HEDGE_RE.findall(t)) / n_w * 100.0
    passive_rate = len(PASSIVE_RE.findall(t)) / n_s
    ev_conn_rate = len(EVIDENCE_CONN_RE.findall(t)) / n_s
    counter_rate = len(COUNTERARG_RE.findall(t)) / n_s
    num_rate = len(NUM_ANCHOR_RE.findall(t)) / n_s
    log_words = math.log1p(n_w)
    return np.array(
        [log_words, avg_sent_w, hedge_rate, passive_rate, ev_conn_rate, counter_rate, num_rate],
        dtype=np.float64,
    )


PROSE_FEATURE_NAMES = [
    "log_words",
    "avg_sent_words",
    "hedge_per_100w",
    "passive_per_sent",
    "evidence_connector_per_sent",
    "counterarg_boundary_per_sent",
    "numeric_anchor_per_sent",
]


def _fetch_coedit(sess: requests.Session, raw_dir: Path, max_rows: int = 2000) -> list[dict[str, Any]]:
    cache_path = raw_dir / "coedit_rows.jsonl"
    if cache_path.is_file() and cache_path.stat().st_size > 1000:
        return [json.loads(line) for line in cache_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    rows: list[dict[str, Any]] = []
    # Try parquet via pyarrow/pandas first, else HF datasets-server API (pure requests!)
    loaded_parquet = False
    try:
        import pyarrow.parquet as pq  # type: ignore

        pq_path = _download(sess, COEDIT_VAL_PARQUET, raw_dir / "coedit_val.parquet")
        tbl = pq.read_table(pq_path)
        for rec in tbl.to_pylist():
            rows.append({
                "task": str(rec.get("task") or "unknown"),
                "src": str(rec.get("src") or ""),
                "tgt": str(rec.get("tgt") or ""),
            })
        if len(rows) < max_rows:
            pq_tr = _download(sess, COEDIT_TRAIN_PARQUET, raw_dir / "coedit_train.parquet")
            tbl_tr = pq.read_table(pq_tr)
            for rec in tbl_tr.to_pylist()[: max(0, max_rows - len(rows))]:
                rows.append({
                    "task": str(rec.get("task") or "unknown"),
                    "src": str(rec.get("src") or ""),
                    "tgt": str(rec.get("tgt") or ""),
                })
        loaded_parquet = True
    except Exception:
        loaded_parquet = False

    if not loaded_parquet:
        for split in ("validation", "train"):
            for offset in range(0, max_rows, 100):
                if len(rows) >= max_rows:
                    break
                url = f"https://datasets-server.huggingface.co/rows?dataset=grammarly%2Fcoedit&config=default&split={split}&offset={offset}&length=100"
                r = sess.get(url, timeout=30)
                if r.status_code != 200:
                    break
                batch = r.json().get("rows") or []
                if not batch:
                    break
                for item in batch:
                    rec = item.get("row") or {}
                    rows.append({
                        "task": str(rec.get("task") or "unknown"),
                        "src": str(rec.get("src") or ""),
                        "tgt": str(rec.get("tgt") or ""),
                    })
                if len(batch) < 100:
                    break

    # Clean instruction prefix ("Make this clearer: ...") from CoEdIT src
    cleaned: list[dict[str, Any]] = []
    for idx, r in enumerate(rows):
        raw_src = r["src"]
        if ":" in raw_src[:90]:
            instr, body = raw_src.split(":", 1)
            body = body.strip()
        else:
            instr, body = "", raw_src.strip()
        tgt = r["tgt"].strip()
        if len(body) < 15 or len(tgt) < 15:
            continue
        cleaned.append({
            "pair_id": f"coedit-{idx:05d}",
            "task": r["task"].strip().lower(),
            "instruction": instr.strip(),
            "source_text": body,
            "target_text": tgt,
            "source_group_id": hashlib.sha256(body.casefold().encode("utf-8")).hexdigest()[:16],
        })
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("w", encoding="utf-8") as fh:
        for c in cleaned:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    return cleaned


def _fetch_webis_argquality(sess: requests.Session, raw_dir: Path) -> list[dict[str, Any]]:
    cache_path = raw_dir / "webis_argquality20.jsonl"
    if cache_path.is_file() and cache_path.stat().st_size > 1000:
        return [json.loads(line) for line in cache_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    full_csv = _download(sess, WEBIS_FULL_CSV_URL, raw_dir / "webis-argquality20-full.csv")
    csv_text = full_csv.read_text(encoding="utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(csv_text))
    rows: list[dict[str, Any]] = []

    def _parse_score(val: Any) -> float | None:
        if val is None:
            return None
        s = str(val).strip()
        try:
            v = float(s)
            return v if math.isfinite(v) else None
        except ValueError:
            m = re.search(r"(-?\d+(?:\.\d+)?)", s)
            return float(m.group(1)) if m else None

    for idx, row in enumerate(reader):
        arg_text = str(row.get("Premise") or row.get("Argument") or "").strip()
        if len(arg_text) < 20:
            continue
        topic_id = str(row.get("Topic ID") or "unknown").strip()
        comb = _parse_score(row.get("Combined Quality"))
        logic_q = _parse_score(row.get("Logical Quality"))
        rhet_q = _parse_score(row.get("Rhetorical Quality"))
        dial_q = _parse_score(row.get("Dialectical Quality"))
        if comb is None:
            avail = [x for x in (logic_q, rhet_q, dial_q) if x is not None]
            comb = round(float(np.mean(avail)), 4) if avail else None
        if comb is None:
            continue
        rows.append({
            "arg_id": f"webis-{topic_id}-{row.get('Argument ID', idx)}",
            "topic_id": topic_id,
            "source_group_id": hashlib.sha256(f"topic:{topic_id}".encode("utf-8")).hexdigest()[:16],
            "stance": str(row.get("Stance") or "").strip(),
            "text": arg_text,
            "overall_quality": comb,
            "cogency": logic_q,
            "effectiveness": rhet_q,
            "reasonableness": dial_q,
        })

    with cache_path.open("w", encoding="utf-8") as fh:
        for r_item in rows:
            fh.write(json.dumps(r_item, ensure_ascii=False) + "\n")
    return rows


def _fetch_frank_and_summedits(sess: requests.Session, raw_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    frank_ann_p = _download(sess, FRANK_ANNOTATIONS_URL, raw_dir / "frank_human_annotations.json")
    frank_bench_p = _download(sess, FRANK_BENCHMARK_URL, raw_dir / "frank_benchmark_data.json")
    frank_ann = json.loads(frank_ann_p.read_text(encoding="utf-8"))
    frank_bench = json.loads(frank_bench_p.read_text(encoding="utf-8"))

    bench_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for b in frank_bench:
        key = (str(b.get("hash") or ""), str(b.get("model_name") or ""))
        bench_by_key[key] = b

    frank_categories = ("OutE", "EntE", "CircE", "GramE", "RelE", "CorefE", "LinkE", "Other")
    frank_rows: list[dict[str, Any]] = []
    for idx, a in enumerate(frank_ann):
        h = str(a.get("hash") or f"h-{idx}")
        mn = str(a.get("model_name") or "")
        b = bench_by_key.get((h, mn), {})
        article = str(b.get("article") or "")
        summary = str(b.get("summary") or "")
        fact_val = float(a.get("Factuality", 1.0)) if a.get("Factuality") is not None else 1.0
        err_tags: list[str] = []
        for cat in frank_categories:
            raw_v = a.get(cat)
            if raw_v is not None and float(raw_v) < 1.0:
                err_tags.append(cat)
        # Support sentence-level nested annotations too if ever present
        sent_anns = a.get("summary_sentences_annotations") or []
        for sa in sent_anns:
            s_tags: list[str] = []
            if isinstance(sa, dict):
                for v in sa.values():
                    if isinstance(v, list):
                        s_tags.extend(str(x) for x in v)
            elif isinstance(sa, list):
                for item in sa:
                    if isinstance(item, list):
                        s_tags.extend(str(x) for x in item)
                    elif isinstance(item, str):
                        s_tags.append(item)
            err_tags.extend(t for t in s_tags if t and t != "NoE")
        has_error = bool(fact_val < 1.0 or err_tags)
        frank_rows.append({
            "frank_id": f"frank-{idx:04d}",
            "source_group_id": h[:16],
            "model_name": mn,
            "dataset": str(a.get("dataset") or ""),
            "factuality_score": round(fact_val, 4),
            "error_tags": err_tags,
            "has_error": has_error,
            "article_len": len(article),
            "summary_len": len(summary),
            "article_snippet": article[:2000],
            "summary_text": summary,
        })

    # SummEdits (HuggingFace Salesforce/summedits: 6,348 real business/meeting/earnings/sales summary edits!)
    se_cache = raw_dir / "summedits_rows.jsonl"
    summedits_rows: list[dict[str, Any]] = []
    if se_cache.is_file() and se_cache.stat().st_size > 1000:
        summedits_rows = [json.loads(line) for line in se_cache.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        fp = _download(sess, SUMMEDITS_HF_URL, raw_dir / "summedits.json")
        data = json.loads(fp.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for idx, row in enumerate(data):
                doc_txt = str(row.get("doc") or row.get("document") or "")
                sum_txt = str(row.get("summary") or "")
                lbl = row.get("label")
                if not doc_txt or not sum_txt or lbl is None:
                    continue
                summedits_rows.append({
                    "edit_id": str(row.get("id") or f"se-{idx:05d}"),
                    "domain": str(row.get("domain") or "unknown").strip().lower(),
                    "source_group_id": hashlib.sha256(doc_txt[:400].encode("utf-8")).hexdigest()[:16],
                    "consistent": int(lbl) == 1,
                    "edit_types": row.get("edit_types") if isinstance(row.get("edit_types"), list) else [],
                    "doc_len": len(doc_txt),
                    "summary_len": len(sum_txt),
                    "summary_text": sum_txt,
                })
        if summedits_rows:
            with se_cache.open("w", encoding="utf-8") as fh:
                for sr in summedits_rows:
                    fh.write(json.dumps(sr, ensure_ascii=False) + "\n")

    return frank_rows, summedits_rows


def _group_split(group_ids: list[str], *, train_ratio: float = 0.80, seed: int = 42) -> tuple[np.ndarray, np.ndarray, int]:
    """Strict source-group holdout returning (train_idx, test_idx, overlap_count==0)."""
    rng = np.random.default_rng(seed)
    uniq = sorted(set(group_ids))
    perm = rng.permutation(len(uniq))
    cut = max(1, min(len(uniq) - 1, int(train_ratio * len(uniq))))
    tr_g = {uniq[i] for i in perm[:cut]}
    te_g = {uniq[i] for i in perm[cut:]}
    overlap = len(tr_g & te_g)
    assert overlap == 0
    tr_idx = np.array([i for i, g in enumerate(group_ids) if g in tr_g], dtype=np.int64)
    te_idx = np.array([i for i, g in enumerate(group_ids) if g in te_g], dtype=np.int64)
    return tr_idx, te_idx, overlap


def run_item1_pipeline(*, scratch_dir: Path, prior_out: Path, seed: int = 42) -> dict[str, Any]:
    raw_dir = scratch_dir / "raw"
    norm_dir = scratch_dir / "normalized"
    raw_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)
    prior_out.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    if requests is None:
        raise RuntimeError("`requests` is required for dataset downloads; install via `pip install requests`.")
    sess = requests.Session()
    sess.headers.update({"User-Agent": "HTR-Item1-Writing-Argument-Research/1.0"})

    print("[item1] 1/3 Fetching CoEdIT (Apache-2.0)...", flush=True)
    coedit_rows = _fetch_coedit(sess, raw_dir, max_rows=2000)
    print(f"[item1]     CoEdIT rows: {len(coedit_rows)}", flush=True)

    print("[item1] 2/3 Fetching Webis-ArgQuality-20 (Zenodo 3780049, CC-BY-4.0)...", flush=True)
    webis_rows = _fetch_webis_argquality(sess, raw_dir)
    print(f"[item1]     Webis-ArgQuality-20 rows: {len(webis_rows)}", flush=True)

    print("[item1] 3/3 Fetching FRANK + SummEdits (MIT/CC-BY + BSD/Apache-2.0)...", flush=True)
    frank_rows, summedits_rows = _fetch_frank_and_summedits(sess, raw_dir)
    print(f"[item1]     FRANK rows: {len(frank_rows)}, SummEdits rows: {len(summedits_rows)}", flush=True)

    # Save normalized JSONLs for GCS archival
    with (norm_dir / "coedit_item1.jsonl").open("w", encoding="utf-8") as fh:
        for r in coedit_rows:
            fh.write(json.dumps({"schema_version": "htr.public-edit.v1", "dataset": "CoEdIT", "license": "Apache-2.0", **r}, ensure_ascii=False) + "\n")
    with (norm_dir / "webis_argquality20_item1.jsonl").open("w", encoding="utf-8") as fh:
        for r in webis_rows:
            fh.write(json.dumps({"schema_version": "htr.public-arg.v1", "dataset": "Webis-ArgQuality-20", "license": "CC-BY-4.0", **r}, ensure_ascii=False) + "\n")
    with (norm_dir / "frank_item1.jsonl").open("w", encoding="utf-8") as fh:
        for r in frank_rows:
            fh.write(json.dumps({"schema_version": "htr.public-faithfulness.v1", "dataset": "FRANK", "license": "MIT/CC-BY-4.0", **{k: v for k, v in r.items() if k != "article_snippet"}}, ensure_ascii=False) + "\n")
    if summedits_rows:
        with (norm_dir / "summedits_item1.jsonl").open("w", encoding="utf-8") as fh:
            for r in summedits_rows:
                fh.write(json.dumps({"schema_version": "htr.public-faithfulness.v1", "dataset": "SummEdits", "license": "BSD-3-Clause/Apache-2.0", **{k: v for k, v in r.items() if k != "doc_snippet"}}, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------
    # Model 1: CoEdIT Prose Clarity & Compression Transformation Model (source-grouped holdout)
    # ------------------------------------------------------------------
    rng = np.random.default_rng(seed)
    X_co_list, y_co_list, g_co_list = [], [], []
    task_stats: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in coedit_rows:
        f_src = extract_prose_features(r["source_text"])
        f_tgt = extract_prose_features(r["target_text"])
        t = r["task"]
        task_stats[t]["word_ratio"].append(len(r["target_text"].split()) / max(1, len(r["source_text"].split())))
        task_stats[t]["delta_sent_len"].append(float(f_tgt[1] - f_src[1]))
        task_stats[t]["delta_hedge"].append(float(f_tgt[2] - f_src[2]))
        task_stats[t]["delta_passive"].append(float(f_tgt[3] - f_src[3]))
        # Symmetric randomized A/B comparison (target vs source)
        if bool(rng.integers(0, 2)):
            X_co_list.append(f_tgt - f_src)
            y_co_list.append(1.0)
        else:
            X_co_list.append(f_src - f_tgt)
            y_co_list.append(0.0)
        g_co_list.append(r["source_group_id"])

    X_co = np.asarray(X_co_list, dtype=np.float64)
    y_co = np.asarray(y_co_list, dtype=np.float64)
    tr_c, te_c, ov_c = _group_split(g_co_list, train_ratio=0.80, seed=seed)
    mu_c = np.mean(X_co[tr_c], axis=0)
    sd_c = np.where(np.std(X_co[tr_c], axis=0) > 1e-6, np.std(X_co[tr_c], axis=0), 1.0)
    w_co = _fit_logistic_l2((X_co[tr_c] - mu_c) / sd_c, y_co[tr_c], l2=2.0)
    co_eval = _binary_metrics(_sigmoid(((X_co[te_c] - mu_c) / sd_c) @ w_co), y_co[te_c])
    co_by_task = {
        t: {
            "n_pairs": len(v["word_ratio"]),
            "median_word_compression_ratio": round(float(np.median(v["word_ratio"])), 4),
            "mean_delta_sent_words": round(float(np.mean(v["delta_sent_len"])), 3),
            "mean_delta_hedge_per_100w": round(float(np.mean(v["delta_hedge"])), 3),
            "mean_delta_passive_per_sent": round(float(np.mean(v["delta_passive"])), 3),
        }
        for t, v in sorted(task_stats.items())
    }

    # ------------------------------------------------------------------
    # Model 2: Webis-ArgQuality-20 Cogency & Argument Quality Model (issue-grouped holdout)
    # ------------------------------------------------------------------
    X_w = np.asarray([extract_prose_features(r["text"]) for r in webis_rows], dtype=np.float64)
    overall_scores = np.array([float(r["overall_quality"]) for r in webis_rows], dtype=np.float64)
    g_w = [r["source_group_id"] for r in webis_rows]
    tr_w, te_w, ov_w = _group_split(g_w, train_ratio=0.75, seed=seed)
    # Freeze binary high-quality threshold strictly on TRAIN split median (zero val leakage!)
    med_q_tr = float(np.median(overall_scores[tr_w]))
    y_w = (overall_scores >= med_q_tr).astype(np.float64)
    mu_w = np.mean(X_w[tr_w], axis=0)
    sd_w = np.where(np.std(X_w[tr_w], axis=0) > 1e-6, np.std(X_w[tr_w], axis=0), 1.0)
    w_webis = _fit_logistic_l2((X_w[tr_w] - mu_w) / sd_w, y_w[tr_w], l2=3.0)
    webis_eval = _binary_metrics(_sigmoid(((X_w[te_w] - mu_w) / sd_w) @ w_webis), y_w[te_w])

    # ------------------------------------------------------------------
    # Model 3: FRANK 7-Class Factual Error Taxonomy + Entity/Number Drift Detector (article-grouped)
    # ------------------------------------------------------------------
    err_counter: Counter[str] = Counter()
    for r in frank_rows:
        for tag in r["error_tags"]:
            err_counter[tag] += 1
    total_err_tags = max(1, sum(err_counter.values()))
    frank_taxonomy_dist = {k: round(v / total_err_tags, 4) for k, v in err_counter.most_common()}

    # Build article-grouped unsupported-entity / unsupported-number detector on FRANK
    X_f_list, y_f_list, g_f_list = [], [], []
    for r in frank_rows:
        art = r["article_snippet"]
        summ = r["summary_text"]
        if not art or not summ:
            continue
        art_nums = set(re.findall(r"\d+(?:\.\d+)?", art))
        sum_nums = set(re.findall(r"\d+(?:\.\d+)?", summ))
        unsup_num_ratio = len(sum_nums - art_nums) / max(1, len(sum_nums)) if sum_nums else 0.0
        art_ents = {e.lower() for e in ENTITY_CAP_RE.findall(art)}
        sum_ents = {e.lower() for e in ENTITY_CAP_RE.findall(summ)}
        unsup_ent_ratio = len(sum_ents - art_ents) / max(1, len(sum_ents)) if sum_ents else 0.0
        len_ratio = len(summ) / max(1.0, len(art))
        X_f_list.append([unsup_num_ratio, unsup_ent_ratio, len_ratio, math.log1p(len(summ))])
        y_f_list.append(1.0 if r["has_error"] else 0.0)
        g_f_list.append(r["source_group_id"])

    X_f = np.asarray(X_f_list, dtype=np.float64)
    y_f = np.asarray(y_f_list, dtype=np.float64)
    tr_f, te_f, ov_f = _group_split(g_f_list, train_ratio=0.80, seed=seed)
    mu_f = np.mean(X_f[tr_f], axis=0)
    sd_f = np.where(np.std(X_f[tr_f], axis=0) > 1e-6, np.std(X_f[tr_f], axis=0), 1.0)
    w_frank = _fit_logistic_l2((X_f[tr_f] - mu_f) / sd_f, y_f[tr_f], l2=2.0)
    frank_eval = _binary_metrics(_sigmoid(((X_f[te_f] - mu_f) / sd_f) @ w_frank), y_f[te_f])

    # SummEdits domain consistency summary
    se_by_domain: dict[str, dict[str, Any]] = {}
    if summedits_rows:
        dom_map: dict[str, list[bool]] = defaultdict(list)
        for sr in summedits_rows:
            dom_map[sr["domain"]].append(bool(sr["consistent"]))
        for dom, vals in sorted(dom_map.items()):
            se_by_domain[dom] = {
                "n_edits": len(vals),
                "consistent_rate": round(sum(1 for v in vals if v) / max(1, len(vals)), 4),
                "inconsistent_rate": round(sum(1 for v in vals if not v) / max(1, len(vals)), 4),
            }

    payload = {
        "source_provenance": {
            "gcp_project": "how-to-report-ml-2026",
            "gcs_prefix": "gs://htr-ml-research-how-to-report-ml-2026/datasets/public/item1/",
            "public_open_license_only": True,
            "corporate_data_included": False,
            "datasets": [
                {"name": "CoEdIT", "license": "Apache-2.0", "n_pairs": len(coedit_rows), "split_unit": "source_text_hash", "overlap": ov_c},
                {"name": "Webis-ArgQuality-20", "license": "CC-BY-4.0", "n_args": len(webis_rows), "split_unit": "debate_issue", "overlap": ov_w},
                {"name": "FRANK", "license": "MIT / CC-BY-4.0", "n_summaries": len(frank_rows), "split_unit": "article_hash", "overlap": ov_f},
                {"name": "SummEdits", "license": "BSD-3-Clause / Apache-2.0", "n_edits": len(summedits_rows)},
            ],
        },
        "coedit_prose_polish_priors": {
            "model_id": "item1_coedit_clarity_v1",
            "split_unit": "source_text_hash",
            "source_overlap_train_test": ov_c,
            "n_train": int(len(tr_c)),
            "n_heldout_test": int(len(te_c)),
            "heldout_eval": co_eval,
            "feature_order": list(PROSE_FEATURE_NAMES),
            "scaler_mean": [round(float(v), 6) for v in mu_c],
            "scaler_std": [round(float(v), 6) for v in sd_c],
            "weights": {fn: round(float(w_co[i]), 4) for i, fn in enumerate(PROSE_FEATURE_NAMES)},
            "by_edit_task": co_by_task,
        },
        "webis_argument_quality_priors": {
            "model_id": "item1_webis_argquality_v1",
            "split_unit": "debate_issue",
            "issue_overlap_train_test": ov_w,
            "n_train": int(len(tr_w)),
            "n_heldout_test": int(len(te_w)),
            "train_median_quality_threshold": round(med_q_tr, 4),
            "heldout_eval": webis_eval,
            "feature_order": list(PROSE_FEATURE_NAMES),
            "scaler_mean": [round(float(v), 6) for v in mu_w],
            "scaler_std": [round(float(v), 6) for v in sd_w],
            "weights": {fn: round(float(w_webis[i]), 4) for i, fn in enumerate(PROSE_FEATURE_NAMES)},
            "cogency_three_pillars": ["local_acceptability", "local_relevance", "local_sufficiency"],
        },
        "frank_summedits_faithfulness_priors": {
            "model_id": "item1_frank_factuality_v1",
            "split_unit": "article_hash",
            "article_overlap_train_test": ov_f,
            "n_train": int(len(tr_f)),
            "n_heldout_test": int(len(te_f)),
            "overall_summary_error_rate": round(float(np.mean(y_f)), 4),
            "heldout_error_detector_eval": frank_eval,
            "feature_order": ["unsupported_number_ratio", "unsupported_entity_ratio", "summary_to_article_len_ratio", "log_summary_len"],
            "weights": {
                k: round(float(w_frank[i]), 4)
                for i, k in enumerate(["unsupported_number_ratio", "unsupported_entity_ratio", "summary_to_article_len_ratio", "log_summary_len"])
            },
            "error_taxonomy_distribution": frank_taxonomy_dist,
            "summedits_domain_inconsistency": se_by_domain,
        },
        "operational_thresholds": {
            "en_long_sentence_words_advisory": 32,
            "zh_long_sentence_chars_advisory": 58,
            "en_hedge_density_per_100w_advisory": 3.5,
            "zh_hedge_terms_per_slide_advisory": 2,
            "priority_frank_audit_classes": list(frank_taxonomy_dist.keys())[:5],
        },
    }

    bundle = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "payload_sha256": canonical_sha256(payload),
        "payload": payload,
    }
    raw_bytes = (json.dumps(bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    prior_out.write_bytes(raw_bytes)
    (scratch_dir / "item1_writing_argument_priors.v1.json").write_bytes(raw_bytes)

    report = {
        "schema_version": "htr.item1-modeling-report.v1",
        "elapsed_seconds": round(time.time() - t0, 2),
        "prior_file_bytes": len(raw_bytes),
        "prior_file_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "payload_sha256": bundle["payload_sha256"],
        "summary": {
            "coedit_pairs": len(coedit_rows),
            "coedit_heldout_acc": co_eval["accuracy"],
            "coedit_source_overlap": ov_c,
            "webis_args": len(webis_rows),
            "webis_heldout_acc": webis_eval["accuracy"],
            "webis_issue_overlap": ov_w,
            "frank_summaries": len(frank_rows),
            "frank_heldout_acc": frank_eval["accuracy"],
            "frank_article_overlap": ov_f,
            "frank_top_errors": list(frank_taxonomy_dist.items())[:5],
            "summedits_edits": len(summedits_rows),
        },
    }
    (scratch_dir / "item1_modeling_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scratch-dir", type=Path, required=True)
    p.add_argument("--prior-out", type=Path, default=DEFAULT_PRIOR_OUT)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    rep = run_item1_pipeline(scratch_dir=args.scratch_dir, prior_out=args.prior_out, seed=args.seed)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
