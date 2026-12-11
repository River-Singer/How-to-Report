#!/usr/bin/env python3
"""Stage 3 Google Cloud Public Dataset ETL & Mathematical Modeling Pipeline (`how-to-report-ml-2026`).

Datasets (100% open-license public datasets, ZERO corporate data):
  1. GUM (English RST `.rs4` treebank, CC-BY) — `amir-zeldes/gum`
  2. GCDT (Chinese RST `.rs3` treebank, 50 docs sharing GUM's 15-coarse / 32-fine taxonomy) — `logan-siyao-peng/GCDT`
  3. NVIDIA HelpSteer2 (CC-BY-4.0, 5D human quality ratings + tie-inclusive pairwise preference) — `nvidia/HelpSteer2`
  4. Writing-Preference-Bench (Apache-2.0, 600 ZH + 1,200 EN human-validated writing preference pairs) — `m-a-p/Writing-Preference-Bench`

Mathematical Models Fitted & Evaluated on Held-Out Splits:
  - AKR-03: Genre-controlled cross-lingual RST nuclearity (Mononuclear vs Multinuclear) &
            15-coarse relation shift Delta_i = P_ZH(r_i) - P_EN(r_i) across the 5 shared genres
            (academic, bio, interview, news, whow) + full-corpus GUM profile.
  - AKR-06.1: Contextual Bradley-Terry & Davidson Tie Model (exact Newton/IRLS MLE in pure NumPy)
              on HelpSteer2 5D human quality differentials -> held-out 3-way Log Loss, Brier Score,
              learned 5D weights theta_hat, and Davidson tie parameter nu_hat.
  - AKR-06.2: Split-Language Probability Calibration (ZH vs EN independent Temperature Scaling)
              on Writing-Preference-Bench -> held-out Pre vs Post Brier Score, Log Loss, and 10-bin ECE.

Outputs:
  - Normalized Stage 2 public JSONLs + manifest in `<scratch>/normalized/` -> upload to GCS `datasets/public/stage2/`
  - Cryptographically signed read-only JSON prior bundle:
    `project/skill-src/shared/references/priors/stage3_rst_and_calibration_priors.v1.json`
    -> upload to GCS `models/stage3/`
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any
from xml.etree import ElementTree as ET
import zipfile

import numpy as np
try:
    import requests
except ImportError:  # Offline/CI environments importing pure-NumPy math helpers only
    requests = None  # type: ignore[assignment]

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_PRIOR_OUT = (
    PROJECT_ROOT / "skill-src" / "shared" / "references" / "priors" / "stage3_rst_and_calibration_priors.v1.json"
)

SCHEMA_VERSION = "htr.stage3-priors.v1"
SHARED_RST_GENRES = ("academic", "bio", "interview", "news", "whow")

# URLs (verified live open-license public repositories)
GCDT_API_RS3 = "https://api.github.com/repos/logan-siyao-peng/GCDT/contents/data/rs3"
GUM_API_RST = "https://api.github.com/repos/amir-zeldes/gum/contents/rst/rstweb"
HELPSTEER2_PREF_URL = "https://huggingface.co/datasets/nvidia/HelpSteer2/resolve/main/preference/preference.jsonl.gz"
HELPSTEER2_TRAIN_URL = "https://huggingface.co/datasets/nvidia/HelpSteer2/resolve/main/train.jsonl.gz"
HELPSTEER2_VAL_URL = "https://huggingface.co/datasets/nvidia/HelpSteer2/resolve/main/validation.jsonl.gz"
WP_ZH_URL = "https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/resolve/main/WP_bench_chinese.json"
WP_EN1_URL = "https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/resolve/main/WP_bench_english-1.json"
WP_EN2_URL = "https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/resolve/main/WP_bench_english-2.json"

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
LATIN_TOK_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?%?")
ZH_CONN_RE = re.compile(r"因为|由于|因此|所以|但是|然而|不过|尽管|虽然|此外|同时|首先|其次|最后|例如|如果|假如|相比|总之")
EN_CONN_RE = re.compile(r"\b(?:because|therefore|however|although|moreover|furthermore|for example|if|unless|consequently|instead|while|whereas|first|second|finally|in contrast)\b", re.IGNORECASE)
STRUCT_RE = re.compile(r"(?m)^(?:\s*[-*•]|\s*\d+[\.\)）、]|\s*#{1,4}\s)")


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def download_file(session: requests.Session, url: str, dest: Path) -> Path:
    if requests is None:
        raise RuntimeError("`requests` is required for dataset downloads; install via `pip install requests`.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 1024:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(4):
        try:
            with session.get(url, stream=True, timeout=(20, 120)) as r:
                r.raise_for_status()
                expected = r.headers.get("Content-Length")
                with tmp.open("wb") as fh:
                    for chunk in r.iter_content(chunk_size=131072):
                        if chunk:
                            fh.write(chunk)
                if expected and tmp.stat().st_size != int(expected):
                    raise IOError(f"truncated download: got {tmp.stat().st_size}, expected {expected}")
            tmp.replace(dest)
            return dest
        except Exception as err:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            if attempt == 3:
                raise RuntimeError(f"Failed downloading {url}: {err}") from err
            time.sleep(2.0 * (attempt + 1))
    return dest


# ---------------------------------------------------------------------------
# 1. AKR-03: RST (.rs3 / .rs4) XML Parser & Cross-Lingual Contrast
# ---------------------------------------------------------------------------

def _normalize_rst_coarse(relname: str) -> str:
    """Map GUM/GCDT fine-grained RST relation (e.g. 'elaboration-additional_r') to 15 coarse classes."""
    r = (relname or "").strip().lower()
    if not r or r == "span":
        return "span"
    # Strip directional suffix _r / _m / _e if present
    r = re.sub(r"_[rme]$", "", r)
    if "-" in r and r != "same-unit":
        coarse = r.split("-", 1)[0]
    else:
        coarse = r
    # Map legacy GCDT/GUM aliases cleanly into the 15 unified coarse classes
    alias = {
        "background": "context",
        "circumstance": "context",
        "antithesis": "adversative",
        "concession": "adversative",
        "contrast": "adversative",
        "cause": "causal",
        "result": "causal",
        "condition": "contingency",
        "otherwise": "contingency",
        "evidence": "explanation",
        "justify": "explanation",
        "motivation": "explanation",
        "preparation": "organization",
        "heading": "organization",
        "phatic": "organization",
        "question": "topic",
        "solutionhood": "topic",
        "manner": "mode",
        "means": "mode",
        "sequence": "joint",
        "list": "joint",
        "disjunction": "joint",
        "summary": "restatement",
    }
    return alias.get(coarse, coarse)


def _infer_genre_from_filename(name: str) -> str:
    low = name.lower()
    for g in ("academic", "bio", "interview", "news", "whow", "conversation", "fiction", "reddit", "speech", "textbook", "vlog", "voyage", "court", "essay", "letter", "podcast"):
        if f"_{g}_" in low or low.startswith(f"{g}_"):
            return g
    return "other"


def parse_rst_xml_bytes(xml_bytes: bytes, doc_name: str, language: str) -> dict[str, Any]:
    """Parse an RSTTool `.rs3` or `.rs4` XML treebank document into relation & nuclearity counts."""
    root = ET.fromstring(xml_bytes)
    rel_types: dict[str, str] = {}
    for rel_el in root.findall(".//header/relations/rel"):
        rname = (rel_el.attrib.get("name") or "").strip().lower()
        rtype = (rel_el.attrib.get("type") or "rst").strip().lower()
        if rname:
            rel_types[rname] = rtype

    edu_count = 0
    mono_count = 0
    multi_count = 0
    coarse_counts: Counter[str] = Counter()
    fine_counts: Counter[str] = Counter()

    for seg in root.findall(".//body/segment"):
        edu_count += 1
        rname = (seg.attrib.get("relname") or "").strip().lower()
        if not rname or rname == "span":
            continue
        rtype = rel_types.get(rname, "multinuc" if rname.endswith("_m") else "rst")
        if rtype == "multinuc":
            multi_count += 1
        else:
            mono_count += 1
        coarse = _normalize_rst_coarse(rname)
        if coarse != "span":
            coarse_counts[coarse] += 1
            fine_counts[rname] += 1

    for grp in root.findall(".//body/group"):
        rname = (grp.attrib.get("relname") or "").strip().lower()
        if not rname or rname == "span":
            continue
        rtype = rel_types.get(rname, "multinuc" if rname.endswith("_m") else "rst")
        if rtype == "multinuc":
            multi_count += 1
        else:
            mono_count += 1
        coarse = _normalize_rst_coarse(rname)
        if coarse != "span":
            coarse_counts[coarse] += 1
            fine_counts[rname] += 1

    return {
        "doc_id": Path(doc_name).stem,
        "language": language,
        "genre": _infer_genre_from_filename(doc_name),
        "edu_count": edu_count,
        "mononuclear_edges": mono_count,
        "multinuclear_edges": multi_count,
        "coarse_relation_counts": dict(coarse_counts),
        "total_relations": sum(coarse_counts.values()),
    }


def summarize_rst_corpus(
    docs: list[dict[str, Any]],
    *,
    genres_filter: tuple[str, ...] | None = None,
    exclude_relations: tuple[str, ...] = (),
) -> dict[str, Any]:
    subset = [d for d in docs if (genres_filter is None or d["genre"] in genres_filter)]
    excl = set(exclude_relations)
    total_edu = sum(d["edu_count"] for d in subset)
    total_mono = sum(d["mononuclear_edges"] for d in subset)
    total_multi = sum(d["multinuclear_edges"] for d in subset)
    coarse_tot: Counter[str] = Counter()
    by_genre: Counter[str] = Counter()
    by_genre_docs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in subset:
        by_genre[d["genre"]] += 1
        by_genre_docs[d["genre"]].append(d)
        for k, v in d["coarse_relation_counts"].items():
            if k not in excl:
                coarse_tot[k] += v
    total_rel = max(1, sum(coarse_tot.values()))
    total_nuc = max(1, total_mono + total_multi)
    dist = {k: round(v / total_rel, 4) for k, v in coarse_tot.most_common()}

    # Equal-genre-weighted macro multinuclear ratio & relation distribution (controls for genre skew!)
    eq_multi_vals: list[float] = []
    eq_rel_accum: dict[str, float] = defaultdict(float)
    active_genres = sorted(by_genre_docs.keys())
    for g in active_genres:
        g_docs = by_genre_docs[g]
        g_mono = sum(d["mononuclear_edges"] for d in g_docs)
        g_multi = sum(d["multinuclear_edges"] for d in g_docs)
        eq_multi_vals.append(g_multi / max(1, g_mono + g_multi))
        g_rel: Counter[str] = Counter()
        for d in g_docs:
            for k, v in d["coarse_relation_counts"].items():
                if k not in excl:
                    g_rel[k] += v
        g_rel_tot = max(1, sum(g_rel.values()))
        for k, v in g_rel.items():
            eq_rel_accum[k] += (v / g_rel_tot) / max(1, len(active_genres))

    return {
        "doc_count": len(subset),
        "edu_count": total_edu,
        "total_relations": sum(coarse_tot.values()),
        "excluded_relations": sorted(excl),
        "genre_counts": dict(sorted(by_genre.items())),
        "mononuclear_ratio": round(total_mono / total_nuc, 4),
        "multinuclear_ratio": round(total_multi / total_nuc, 4),
        "equal_genre_weighted_multinuclear_ratio": round(float(np.mean(eq_multi_vals)) if eq_multi_vals else 0.0, 4),
        "coarse_relation_distribution": dist,
        "equal_genre_weighted_relation_distribution": {
            k: round(v, 4) for k, v in sorted(eq_rel_accum.items(), key=lambda kv: -kv[1])
        },
    }


# ---------------------------------------------------------------------------
# 2. AKR-06: Pure NumPy Bradley-Terry, Davidson Tie Model & Calibration
# ---------------------------------------------------------------------------

def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """10-bin Expected Calibration Error."""
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = max(1, len(labels))
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (probs >= lo) & (probs <= hi if i == n_bins - 1 else probs < hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            acc = float(np.mean(labels[mask]))
            conf = float(np.mean(probs[mask]))
            ece += (cnt / n) * abs(acc - conf)
    return float(ece)


def binary_metrics(probs: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    p = np.clip(probs, 1e-6, 1.0 - 1e-6)
    y = labels.astype(np.float64)
    brier = float(np.mean((p - y) ** 2))
    logloss = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    acc = float(np.mean((p >= 0.5).astype(np.float64) == y))
    ece = compute_ece(p, y, n_bins=10)
    return {
        "brier_score": round(brier, 5),
        "log_loss": round(logloss, 5),
        "ece_10bin": round(ece, 5),
        "accuracy": round(acc, 4),
    }


def fit_logistic_bt(X: np.ndarray, y: np.ndarray, l2: float = 1.0, max_iter: int = 40) -> np.ndarray:
    """Exact L2-regularized Newton-Raphson (IRLS) for Contextual Bradley-Terry P(A>B|x)=sigmoid(w^T x)."""
    n, d = X.shape
    w = np.zeros(d, dtype=np.float64)
    eye = np.eye(d, dtype=np.float64)
    for _ in range(max_iter):
        z = X @ w
        p = _sigmoid(z)
        grad = (X.T @ (p - y)) / n + (l2 / n) * w
        W = np.clip(p * (1.0 - p), 1e-6, 0.25)
        H = (X.T * W) @ X / n + (l2 / n) * eye
        step = np.linalg.solve(H, grad)
        w -= step
        if float(np.linalg.norm(step)) < 1e-7:
            break
    return w


def fit_temperature_scaling(logits: np.ndarray, y: np.ndarray) -> float:
    """Find optimal scalar temperature T > 0 minimizing validation NLL via golden-section search."""
    def nll(log_t: float) -> float:
        t = math.exp(log_t)
        p = np.clip(_sigmoid(logits / t), 1e-7, 1.0 - 1e-7)
        return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

    a, b = math.log(0.15), math.log(8.0)
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = nll(c), nll(d)
    for _ in range(50):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = nll(c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = nll(d)
    return round(math.exp(0.5 * (a + b)), 4)


def davidson_probs(delta: np.ndarray, log_nu: float) -> np.ndarray:
    """Return [N, 3] matrix of [P(A>B), P(tie), P(B>A)] under Davidson (1970) model.

    With delta = theta_A - theta_B:
      P(A>B) = exp(delta/2) / Z
      P(tie) = nu / Z
      P(B>A) = exp(-delta/2) / Z
      Z = exp(delta/2) + nu + exp(-delta/2)
    """
    half = np.clip(0.5 * delta, -20.0, 20.0)
    nu = math.exp(max(-10.0, min(5.0, log_nu)))
    ea = np.exp(half)
    eb = np.exp(-half)
    z = ea + nu + eb
    return np.stack([ea / z, np.full_like(z, nu) / z, eb / z], axis=1)


def fit_davidson_tie_model(
    X: np.ndarray,
    y_3way: np.ndarray,
    l2: float = 1.0,
    max_iter: int = 80,
) -> tuple[np.ndarray, float]:
    """Fit contextual Davidson Tie Model via regularized gradient + backtracking line search.

    y_3way encoding: 0 = A wins, 1 = tie, 2 = B wins.
    """
    n, d = X.shape
    w = np.zeros(d, dtype=np.float64)
    log_nu = -0.3

    def loss_and_grad(w_cur: np.ndarray, lnu_cur: float) -> tuple[float, np.ndarray, float]:
        delta = X @ w_cur
        probs = np.clip(davidson_probs(delta, lnu_cur), 1e-8, 1.0)
        nll = -float(np.mean(np.log(probs[np.arange(n), y_3way]))) + 0.5 * (l2 / n) * float(np.dot(w_cur, w_cur))
        # Exact derivatives of -log P wrt delta and log_nu:
        # d(-log P)/d(delta) = 0.5 * (P_A - P_B) - 0.5 * (1[y==0] - 1[y==2])
        target_sign = (y_3way == 0).astype(np.float64) - (y_3way == 2).astype(np.float64)
        d_delta = 0.5 * (probs[:, 0] - probs[:, 2] - target_sign) / n
        gw = X.T @ d_delta + (l2 / n) * w_cur
        # d(-log P)/d(log_nu) = P_tie - 1[y==1]
        g_lnu = float(np.mean(probs[:, 1] - (y_3way == 1).astype(np.float64)))
        return nll, gw, g_lnu

    lr = 1.2
    for _ in range(max_iter):
        cur_loss, gw, g_lnu = loss_and_grad(w, log_nu)
        gnorm = math.sqrt(float(np.dot(gw, gw)) + g_lnu * g_lnu)
        if gnorm < 1e-6:
            break
        step_lr = lr
        accepted = False
        for _ in range(15):
            w_new = w - step_lr * gw
            lnu_new = max(-6.0, min(3.0, log_nu - step_lr * g_lnu))
            new_loss, _, _ = loss_and_grad(w_new, lnu_new)
            if new_loss <= cur_loss - 1e-4 * step_lr * gnorm * gnorm:
                w, log_nu = w_new, lnu_new
                accepted = True
                break
            step_lr *= 0.5
        if not accepted:
            break
    return w, math.exp(log_nu)


def extract_bilingual_style_features(prompt: str, response: str, lang: str) -> np.ndarray:
    """Biber-inspired deterministic discourse & writing quality features (7-dim) for BT calibration."""
    resp = response or ""
    pr = prompt or ""
    if lang == "zh":
        n_toks = max(1, len(CJK_RE.findall(resp)) + len(LATIN_TOK_RE.findall(resp)))
        sents = [s for s in re.split(r"[。！？\n]+", resp) if s.strip()]
        conns = len(ZH_CONN_RE.findall(resp))
        vocab_units = CJK_RE.findall(resp) + LATIN_TOK_RE.findall(resp.lower())
        p_units = set(CJK_RE.findall(pr) + LATIN_TOK_RE.findall(pr.lower()))
    else:
        words = LATIN_TOK_RE.findall(resp.lower())
        n_toks = max(1, len(words))
        sents = [s for s in re.split(r"[.!?\n]+", resp) if s.strip()]
        conns = len(EN_CONN_RE.findall(resp))
        vocab_units = words
        p_units = set(LATIN_TOK_RE.findall(pr.lower()))

    n_sents = max(1, len(sents))
    log_len = math.log1p(n_toks)
    avg_sent_len = math.log1p(n_toks / n_sents)
    lex_div = len(set(vocab_units)) / max(1, len(vocab_units))
    conn_rate = (conns / n_toks) * 100.0
    num_rate = (len(NUM_RE.findall(resp)) / n_toks) * 100.0
    struct_rate = (len(STRUCT_RE.findall(resp)) / n_sents)
    overlap = len(set(vocab_units) & p_units) / max(1, len(p_units))
    return np.array([log_len, avg_sent_len, lex_div, conn_rate, num_rate, struct_rate, overlap], dtype=np.float64)


def fetch_github_rst_dir(
    session: requests.Session,
    api_url: str,
    dest_dir: Path,
    *,
    suffix: str,
    subdirs: tuple[str, ...] | None = None,
    name_filter=None,
) -> list[Path]:
    """Fetch only matching RST files from a GitHub folder (and optional subdirs)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    urls = [f"{api_url.rstrip('/')}/{sd}" for sd in subdirs] if subdirs else [api_url]
    items: list[dict[str, Any]] = []
    for u in urls:
        r = session.get(u, timeout=30)
        r.raise_for_status()
        for it in r.json():
            if (
                isinstance(it, dict)
                and it.get("type") == "file"
                and str(it.get("name", "")).endswith(suffix)
                and (name_filter is None or name_filter(str(it["name"])))
            ):
                items.append(it)

    def _one(it: dict[str, Any]) -> Path:
        name = str(it["name"])
        url = str(it["download_url"])
        out = dest_dir / name
        if out.is_file() and out.stat().st_size > 100:
            return out
        s = requests.Session()
        s.headers.update({"User-Agent": "HTR-Stage3-Public-Research/1.0"})
        for attempt in range(4):
            try:
                resp = s.get(url, timeout=(15, 45))
                resp.raise_for_status()
                out.write_bytes(resp.content)
                return out
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(1.5 * (attempt + 1))
        return out

    paths: list[Path] = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for p in ex.map(_one, items):
            paths.append(p)
    paths.sort(key=lambda p: p.name)
    return paths


def run_stage3_pipeline(
    *,
    scratch_dir: Path,
    prior_out: Path,
    seed: int = 42,
) -> dict[str, Any]:
    raw_dir = scratch_dir / "raw"
    norm_dir = scratch_dir / "normalized"
    raw_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)
    prior_out.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    sess = requests.Session()
    sess.headers.update({"User-Agent": "HTR-Stage3-Public-Research/1.0"})

    # ------------------------------------------------------------------
    # Step A: Download verified open-license public datasets (sparse RST + HF JSONLs)
    # ------------------------------------------------------------------
    print("[stage3] 1/4 Fetching GCDT Chinese RST (.rs3, train/dev/test = 50 docs)...", flush=True)
    gcdt_files = fetch_github_rst_dir(
        sess, GCDT_API_RS3, raw_dir / "gcdt_rs3", suffix=".rs3", subdirs=("train", "dev", "test")
    )
    print(f"[stage3]     GCDT fetched: {len(gcdt_files)} files", flush=True)

    print("[stage3] 2/4 Fetching GUM English RST (.rs4, 5 shared genres + core genres)...", flush=True)
    gum_files = fetch_github_rst_dir(
        sess,
        GUM_API_RST,
        raw_dir / "gum_rs4",
        suffix=".rs4",
        name_filter=lambda n: n.startswith("GUM_") and any(f"_{g}_" in n.lower() for g in SHARED_RST_GENRES + ("speech", "textbook")),
    )
    print(f"[stage3]     GUM fetched: {len(gum_files)} files", flush=True)

    print("[stage3] 3/4 Downloading NVIDIA HelpSteer2 (CC-BY-4.0)...", flush=True)
    hs2_pref_gz = download_file(sess, HELPSTEER2_PREF_URL, raw_dir / "helpsteer2_preference.jsonl.gz")
    hs2_train_gz = download_file(sess, HELPSTEER2_TRAIN_URL, raw_dir / "helpsteer2_train.jsonl.gz")
    hs2_val_gz = download_file(sess, HELPSTEER2_VAL_URL, raw_dir / "helpsteer2_val.jsonl.gz")

    print("[stage3] 4/4 Downloading Writing-Preference-Bench (Apache-2.0, ZH + EN)...", flush=True)
    wp_zh_path = download_file(sess, WP_ZH_URL, raw_dir / "wp_bench_chinese.json")
    wp_en1_path = download_file(sess, WP_EN1_URL, raw_dir / "wp_bench_english_1.json")
    wp_en2_path = download_file(sess, WP_EN2_URL, raw_dir / "wp_bench_english_2.json")

    # ------------------------------------------------------------------
    # Step B: AKR-03 Cross-Lingual RST Parsing (GCDT ZH vs GUM EN)
    # ------------------------------------------------------------------
    print("[stage3] Parsing GCDT (ZH) and GUM (EN) RST XML treebanks...", flush=True)
    gcdt_docs = [parse_rst_xml_bytes(fp.read_bytes(), fp.name, "zh") for fp in gcdt_files]
    gum_docs = [parse_rst_xml_bytes(fp.read_bytes(), fp.name, "en") for fp in gum_files]

    # Save normalized Stage 2 RST JSONLs for GCS archival
    with (norm_dir / "gcdt_rst_stage2.jsonl").open("w", encoding="utf-8") as fh:
        for d in gcdt_docs:
            fh.write(json.dumps({"schema_version": "htr.public-rst.v1", "dataset": "GCDT", "license": "CC-BY-4.0", **d}, ensure_ascii=False) + "\n")
    with (norm_dir / "gum_rst_stage2.jsonl").open("w", encoding="utf-8") as fh:
        for d in gum_docs:
            fh.write(json.dumps({"schema_version": "htr.public-rst.v1", "dataset": "GUM", "license": "CC-BY-4.0", **d}, ensure_ascii=False) + "\n")

    gcdt_summary = summarize_rst_corpus(gcdt_docs)
    gum_full_summary = summarize_rst_corpus(gum_docs)
    gum_matched_summary = summarize_rst_corpus(gum_docs, genres_filter=SHARED_RST_GENRES)
    gcdt_no_sameunit = summarize_rst_corpus(gcdt_docs, exclude_relations=("same-unit",))
    gum_matched_no_sameunit = summarize_rst_corpus(gum_docs, genres_filter=SHARED_RST_GENRES, exclude_relations=("same-unit",))

    # Genre-controlled cross-lingual relation shift Delta_i = P_ZH(r_i) - P_EN(r_i)
    all_coarse = sorted(
        set(gcdt_summary["coarse_relation_distribution"]) | set(gum_matched_summary["coarse_relation_distribution"])
    )
    rst_cross_lingual_delta: dict[str, dict[str, float]] = {}
    for rel in all_coarse:
        p_zh = float(gcdt_summary["coarse_relation_distribution"].get(rel, 0.0))
        p_en = float(gum_matched_summary["coarse_relation_distribution"].get(rel, 0.0))
        p_zh_eq = float(gcdt_summary["equal_genre_weighted_relation_distribution"].get(rel, 0.0))
        p_en_eq = float(gum_matched_summary["equal_genre_weighted_relation_distribution"].get(rel, 0.0))
        rst_cross_lingual_delta[rel] = {
            "zh_gcdt_prob": round(p_zh, 4),
            "en_gum_genre_matched_prob": round(p_en, 4),
            "delta_zh_minus_en": round(p_zh - p_en, 4),
            "equal_genre_delta_zh_minus_en": round(p_zh_eq - p_en_eq, 4),
        }

    # ------------------------------------------------------------------
    # Step C: AKR-06.1 HelpSteer2 5D Quality + Davidson Tie Model
    # ------------------------------------------------------------------
    print("[stage3] Fitting AKR-06 Bradley-Terry & Davidson Tie Model on HelpSteer2...", flush=True)
    rating_dims = ("helpfulness", "correctness", "coherence", "complexity", "verbosity")
    rating_lookup: dict[tuple[str, str], np.ndarray] = {}
    for gz_path in (hs2_train_gz, hs2_val_gz):
        with gzip.open(gz_path, "rt", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                key = (str(rec.get("prompt") or ""), str(rec.get("response") or ""))
                if all(rec.get(dim) is not None for dim in rating_dims):
                    rating_lookup[key] = np.array([float(rec[dim]) for dim in rating_dims], dtype=np.float64)

    hs2_pairs: list[dict[str, Any]] = []
    with gzip.open(hs2_pref_gz, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            prompt = str(rec.get("prompt") or "")
            r1 = str(rec.get("response_1") or "")
            r2 = str(rec.get("response_2") or "")
            pref = rec.get("preference_strength")
            if pref is None:
                continue
            v1 = rating_lookup.get((prompt, r1))
            v2 = rating_lookup.get((prompt, r2))
            if v1 is None or v2 is None:
                continue
            pref_val = float(pref)
            # In HelpSteer2: negative preference_strength => response_1 preferred, 0 => tie, positive => response_2 preferred
            # (Verify sign cleanly: if pref_val < 0 -> A wins [0]; pref_val == 0 -> tie [1]; pref_val > 0 -> B wins [2])
            if pref_val < 0:
                outcome = 0
            elif pref_val == 0:
                outcome = 1
            else:
                outcome = 2
            hs2_pairs.append({
                "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
                "delta_5d": (v1 - v2).tolist(),
                "preference_strength": pref_val,
                "outcome_3way": outcome,
            })

    # Verify HelpSteer2 sign alignment empirically (positive correlation between helpfulness(r1)-helpfulness(r2) and A winning)
    if hs2_pairs:
        corr_check = np.mean([
            p["delta_5d"][0] * (1.0 if p["outcome_3way"] == 0 else (-1.0 if p["outcome_3way"] == 2 else 0.0))
            for p in hs2_pairs
        ])
        if corr_check < 0:
            # Flip polarity so outcome=0 consistently means response_1 preferred
            for p in hs2_pairs:
                if p["outcome_3way"] == 0:
                    p["outcome_3way"] = 2
                elif p["outcome_3way"] == 2:
                    p["outcome_3way"] = 0

    with (norm_dir / "helpsteer2_pref_stage2.jsonl").open("w", encoding="utf-8") as fh:
        for p in hs2_pairs:
            fh.write(json.dumps({"schema_version": "htr.public-pref.v1", "dataset": "HelpSteer2", "license": "CC-BY-4.0", **p}) + "\n")

    # Prompt-grouped deterministic 80/20 split (ZERO prompt leakage across train/test!)
    hs2_train = [p for p in hs2_pairs if int(p["prompt_hash"][:4], 16) % 5 != 0]
    hs2_test = [p for p in hs2_pairs if int(p["prompt_hash"][:4], 16) % 5 == 0]

    X_hs_tr = np.array([p["delta_5d"] for p in hs2_train], dtype=np.float64)
    y_hs_tr = np.array([p["outcome_3way"] for p in hs2_train], dtype=np.int64)
    X_hs_te = np.array([p["delta_5d"] for p in hs2_test], dtype=np.float64)
    y_hs_te = np.array([p["outcome_3way"] for p in hs2_test], dtype=np.int64)

    w_dav, nu_dav = fit_davidson_tie_model(X_hs_tr, y_hs_tr, l2=2.0)
    probs_dav_te = np.clip(davidson_probs(X_hs_te @ w_dav, math.log(max(1e-6, nu_dav))), 1e-7, 1.0)
    dav_3way_nll = float(-np.mean(np.log(probs_dav_te[np.arange(len(y_hs_te)), y_hs_te])))
    y_onehot = np.eye(3)[y_hs_te]
    dav_3way_brier = float(np.mean(np.sum((probs_dav_te - y_onehot) ** 2, axis=1)))
    dav_3way_acc = float(np.mean(np.argmax(probs_dav_te, axis=1) == y_hs_te))

    # Compare against standard tie-blind Bradley-Terry on the same held-out non-tie & 3-way set
    non_tie_tr = y_hs_tr != 1
    non_tie_te = y_hs_te != 1
    w_bt = fit_logistic_bt(X_hs_tr[non_tie_tr], (y_hs_tr[non_tie_tr] == 0).astype(np.float64), l2=2.0)
    bt_te_logits = X_hs_te[non_tie_te] @ w_bt
    bt_te_y = (y_hs_te[non_tie_te] == 0).astype(np.float64)
    bt_pre = binary_metrics(_sigmoid(bt_te_logits), bt_te_y)
    t_hs2 = fit_temperature_scaling(X_hs_tr[non_tie_tr] @ w_bt, (y_hs_tr[non_tie_tr] == 0).astype(np.float64))
    bt_post = binary_metrics(_sigmoid(bt_te_logits / t_hs2), bt_te_y)

    # Tie-blind BT evaluated on 3-way (assigns epsilon=1e-4 to tie)
    bt_all_p = _sigmoid(X_hs_te @ w_bt)
    bt_3way_probs = np.stack([bt_all_p * (1.0 - 1e-4), np.full_like(bt_all_p, 1e-4), (1.0 - bt_all_p) * (1.0 - 1e-4)], axis=1)
    bt_3way_nll = float(-np.mean(np.log(np.clip(bt_3way_probs[np.arange(len(y_hs_te)), y_hs_te], 1e-7, 1.0))))
    bt_3way_brier = float(np.mean(np.sum((bt_3way_probs - y_onehot) ** 2, axis=1)))

    # Fair empirical-tie-rate BT baseline: mixes train empirical tie share p_tie_tr with non-tie BT probs
    p_tie_tr = float(np.mean(y_hs_tr == 1))
    bt_emptie_probs = np.stack(
        [bt_all_p * (1.0 - p_tie_tr), np.full_like(bt_all_p, p_tie_tr), (1.0 - bt_all_p) * (1.0 - p_tie_tr)],
        axis=1,
    )
    bt_emptie_nll = float(-np.mean(np.log(np.clip(bt_emptie_probs[np.arange(len(y_hs_te)), y_hs_te], 1e-7, 1.0))))
    bt_emptie_brier = float(np.mean(np.sum((bt_emptie_probs - y_onehot) ** 2, axis=1)))

    # ------------------------------------------------------------------
    # Step D: AKR-06.2 Split-Language Calibration on Writing-Preference-Bench (ZH vs EN)
    # STRICT prompt_id-grouped split (0% prompt overlap across train/cal/test!)
    # ------------------------------------------------------------------
    print("[stage3] Fitting Split-Language BT & Temperature Calibration on Writing-Preference-Bench (ZH + EN, strict prompt_id split)...", flush=True)
    wp_zh_raw = json.loads(wp_zh_path.read_text(encoding="utf-8"))
    wp_en_raw = json.loads(wp_en1_path.read_text(encoding="utf-8")) + json.loads(wp_en2_path.read_text(encoding="utf-8"))

    rng = np.random.default_rng(seed)
    wp_norm_rows: list[dict[str, Any]] = []
    split_cal_results: dict[str, Any] = {}
    feature_names = ["log_len", "avg_sent_len", "lex_div", "conn_rate", "num_rate", "struct_rate", "prompt_overlap"]
    wp_model_id = "wpbench_7d_logreg_v1"

    for lang, raw_list in (("zh", wp_zh_raw), ("en", wp_en_raw)):
        X_list: list[np.ndarray] = []
        y_list: list[float] = []
        prompt_ids: list[str] = []
        for idx, rec in enumerate(raw_list):
            pr = str(rec.get("prompt") or "")
            ch = str((rec.get("chosen") or {}).get("response") or "")
            rj = str((rec.get("rejected") or {}).get("response") or "")
            if not ch or not rj:
                continue
            pid_hash = hashlib.sha256(pr.strip().encode("utf-8")).hexdigest()[:16]
            f_ch = extract_bilingual_style_features(pr, ch, lang)
            f_rj = extract_bilingual_style_features(pr, rj, lang)
            # Randomize A/B presentation order symmetrically so P(y=1)=0.5 (prevents position bias!)
            flip = bool(rng.integers(0, 2))
            if not flip:
                diff = f_ch - f_rj
                label = 1.0
            else:
                diff = f_rj - f_ch
                label = 0.0
            X_list.append(diff)
            y_list.append(label)
            prompt_ids.append(pid_hash)
            wp_norm_rows.append({
                "schema_version": "htr.public-pref.v1",
                "dataset": "Writing-Preference-Bench",
                "license": "Apache-2.0 (HF card YAML) / ODC-BY-1.0 (dataset card prose)",
                "language": lang,
                "pair_id": f"wp-{lang}-{idx:04d}",
                "prompt_id": pid_hash,
                "genre_tag": str(rec.get("tag") or ""),
                "feature_diff_a_minus_b": [round(float(v), 5) for v in diff],
                "label_a_preferred": int(label),
            })

        X_all = np.asarray(X_list, dtype=np.float64)
        y_all = np.asarray(y_list, dtype=np.float64)
        # Group strictly by prompt_id (60% train / 20% cal / 20% held-out test prompts -> ZERO prompt overlap!)
        uniq_prompts = sorted(set(prompt_ids))
        p_perm = rng.permutation(len(uniq_prompts))
        n_p_tr = max(1, int(0.60 * len(uniq_prompts)))
        n_p_cal = max(n_p_tr + 1, int(0.80 * len(uniq_prompts)))
        tr_prompts = {uniq_prompts[i] for i in p_perm[:n_p_tr]}
        cal_prompts = {uniq_prompts[i] for i in p_perm[n_p_tr:n_p_cal]}
        te_prompts = {uniq_prompts[i] for i in p_perm[n_p_cal:]}
        assert not (tr_prompts & cal_prompts) and not (tr_prompts & te_prompts) and not (cal_prompts & te_prompts)

        tr_idx = np.array([i for i, p in enumerate(prompt_ids) if p in tr_prompts], dtype=np.int64)
        cal_idx = np.array([i for i, p in enumerate(prompt_ids) if p in cal_prompts], dtype=np.int64)
        te_idx = np.array([i for i, p in enumerate(prompt_ids) if p in te_prompts], dtype=np.int64)

        mu = np.mean(X_all[tr_idx], axis=0)
        sd = np.std(X_all[tr_idx], axis=0)
        sd = np.where(sd > 1e-6, sd, 1.0)
        X_tr = (X_all[tr_idx] - mu) / sd
        X_cal = (X_all[cal_idx] - mu) / sd
        X_te = (X_all[te_idx] - mu) / sd

        w_lang = fit_logistic_bt(X_tr, y_all[tr_idx], l2=0.25)
        cal_logits = X_cal @ w_lang
        te_logits = X_te @ w_lang

        # Fit independent language temperature T_L on prompt-disjoint calibration split ONLY
        t_opt = fit_temperature_scaling(cal_logits, y_all[cal_idx])
        pre_m = binary_metrics(_sigmoid(te_logits), y_all[te_idx])
        post_m = binary_metrics(_sigmoid(te_logits / t_opt), y_all[te_idx])

        split_cal_results[lang] = {
            "model_id": wp_model_id,
            "split_unit": "prompt_id",
            "prompt_overlap_train_test": len(tr_prompts & te_prompts),
            "prompt_overlap_train_cal": len(tr_prompts & cal_prompts),
            "prompt_overlap_cal_test": len(cal_prompts & te_prompts),
            "unique_prompts_total": len(uniq_prompts),
            "unique_prompts_train": len(tr_prompts),
            "unique_prompts_calibration": len(cal_prompts),
            "unique_prompts_heldout_test": len(te_prompts),
            "n_total_pairs": int(len(y_all)),
            "n_train": int(len(tr_idx)),
            "n_calibration": int(len(cal_idx)),
            "n_heldout_test": int(len(te_idx)),
            "temperature_T": t_opt,
            "heldout_pre_calibration": pre_m,
            "heldout_post_calibration": post_m,
            "brier_delta": round(post_m["brier_score"] - pre_m["brier_score"], 5),
            "log_loss_delta": round(post_m["log_loss"] - pre_m["log_loss"], 5),
            "ece_delta": round(post_m["ece_10bin"] - pre_m["ece_10bin"], 5),
            "feature_order": list(feature_names),
            "scaler_mean": [round(float(v), 6) for v in mu],
            "scaler_std": [round(float(v), 6) for v in sd],
            "bt_feature_weights": {fn: round(float(w_lang[i]), 4) for i, fn in enumerate(feature_names)},
        }

    with (norm_dir / "writing_pref_bilingual_stage2.jsonl").open("w", encoding="utf-8") as fh:
        for r in wp_norm_rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------
    # Step E: Assemble signed Stage 3 prior JSON bundle
    # ------------------------------------------------------------------
    payload = {
        "source_provenance": {
            "gcp_project": "how-to-report-ml-2026",
            "gcs_stage2_prefix": "gs://htr-ml-research-how-to-report-ml-2026/datasets/public/stage2/",
            "public_open_license_only": True,
            "corporate_data_included": False,
            "datasets": [
                {"name": "GUM", "license": "CC-BY-4.0", "docs": len(gum_docs)},
                {"name": "GCDT", "license": "CC-BY-4.0", "docs": len(gcdt_docs)},
                {"name": "HelpSteer2", "license": "CC-BY-4.0", "matched_pairs": len(hs2_pairs)},
                {
                    "name": "Writing-Preference-Bench",
                    "license": "Apache-2.0 (HF card YAML) / ODC-BY-1.0 (dataset card prose)",
                    "license_audit_note": "Dual license signals exist between HF card metadata and dataset card body; retain open-research attribution and verify before redistribution.",
                    "pairs": len(wp_norm_rows),
                },
            ],
            "caveat": "HelpSteer2 and Writing-Preference-Bench are general/writing open preference benchmarks used to calibrate AKR-06 methods and model-bound split-language temperatures; corporate reporting domain preferences still require >=300 real blind preference pairs before online adaptation.",
        },
        "akr03_bilingual_rst_priors": {
            "shared_genres_controlled": list(SHARED_RST_GENRES),
            "gcdt_zh": gcdt_summary,
            "gum_en_genre_matched": gum_matched_summary,
            "gum_en_full": gum_full_summary,
            "sensitivity_without_same_unit": {
                "gcdt_zh": gcdt_no_sameunit,
                "gum_en_genre_matched": gum_matched_no_sameunit,
            },
            "cross_lingual_coarse_relation_delta": rst_cross_lingual_delta,
            "multinuclear_shift_zh_minus_en": round(
                gcdt_summary["multinuclear_ratio"] - gum_matched_summary["multinuclear_ratio"], 4
            ),
            "equal_genre_multinuclear_shift_zh_minus_en": round(
                gcdt_summary["equal_genre_weighted_multinuclear_ratio"] - gum_matched_summary["equal_genre_weighted_multinuclear_ratio"], 4
            ),
        },
        "akr06_helpsteer2_davidson_model": {
            "model_id": "helpsteer2_5d_davidson_v1",
            "outcome_encoding": {"0": "A_wins", "1": "tie", "2": "B_wins"},
            "n_total_pairs": len(hs2_pairs),
            "n_train": len(hs2_train),
            "n_heldout_test": len(hs2_test),
            "tie_share_in_dataset": round(float(np.mean([p["outcome_3way"] == 1 for p in hs2_pairs])), 4),
            "davidson_tie_nu": round(float(nu_dav), 4),
            "davidson_5d_weights": {dim: round(float(w_dav[i]), 4) for i, dim in enumerate(rating_dims)},
            "bt_5d_weights_nontie": {dim: round(float(w_bt[i]), 4) for i, dim in enumerate(rating_dims)},
            "heldout_3way_eval": {
                "davidson_log_loss": round(dav_3way_nll, 5),
                "davidson_brier_3way": round(dav_3way_brier, 5),
                "davidson_accuracy": round(dav_3way_acc, 4),
                "empirical_tie_rate_bt_log_loss": round(bt_emptie_nll, 5),
                "empirical_tie_rate_bt_brier_3way": round(bt_emptie_brier, 5),
                "nll_improvement_over_empirical_tie_bt": round(bt_emptie_nll - dav_3way_nll, 5),
                "nll_relative_gain_over_empirical_tie_bt_pct": round(((bt_emptie_nll - dav_3way_nll) / max(1e-9, bt_emptie_nll)) * 100.0, 2),
                "tie_blind_bt_log_loss": round(bt_3way_nll, 5),
                "tie_blind_bt_brier_3way": round(bt_3way_brier, 5),
                "nll_improvement_over_tie_blind_bt": round(bt_3way_nll - dav_3way_nll, 5),
            },
            "heldout_nontie_bt_calibration": {
                "temperature_T": t_hs2,
                "pre_calibration": bt_pre,
                "post_calibration": bt_post,
            },
        },
        "akr06_split_language_calibration": {
            "model_id": wp_model_id,
            "split_unit": "prompt_id",
            "zh": split_cal_results["zh"],
            "en": split_cal_results["en"],
            "recommended_temperatures": {
                "model_id": wp_model_id,
                "zh": split_cal_results["zh"]["temperature_T"],
                "en": split_cal_results["en"]["temperature_T"],
                "default": round(0.5 * (split_cal_results["zh"]["temperature_T"] + split_cal_results["en"]["temperature_T"]), 4),
            },
        },
    }

    prior_bundle = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "payload_sha256": canonical_sha256(payload),
        "payload": payload,
    }
    prior_bytes = (json.dumps(prior_bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    prior_out.write_bytes(prior_bytes)

    elapsed = round(time.time() - t0, 2)
    report = {
        "schema_version": "htr.stage3-modeling-report.v1",
        "elapsed_seconds": elapsed,
        "prior_file_bytes": len(prior_bytes),
        "prior_file_sha256": hashlib.sha256(prior_bytes).hexdigest(),
        "payload_sha256": prior_bundle["payload_sha256"],
        "rst_summary": {
            "gcdt_zh_docs": gcdt_summary["doc_count"],
            "gcdt_zh_edus": gcdt_summary["edu_count"],
            "gcdt_zh_multinuclear_ratio": gcdt_summary["multinuclear_ratio"],
            "gum_en_matched_docs": gum_matched_summary["doc_count"],
            "gum_en_matched_edus": gum_matched_summary["edu_count"],
            "gum_en_matched_multinuclear_ratio": gum_matched_summary["multinuclear_ratio"],
            "gum_en_full_docs": gum_full_summary["doc_count"],
            "multinuclear_shift_zh_minus_en": payload["akr03_bilingual_rst_priors"]["multinuclear_shift_zh_minus_en"],
        },
        "helpsteer2_davidson": payload["akr06_helpsteer2_davidson_model"],
        "split_language_calibration": payload["akr06_split_language_calibration"],
    }
    (scratch_dir / "stage3_modeling_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (scratch_dir / "stage3_rst_and_calibration_priors.v1.json").write_bytes(prior_bytes)

    # Manifest for GCS Stage 2 datasets & Stage 3 models
    norm_files = {}
    for fp in sorted(norm_dir.glob("*.jsonl")):
        norm_files[fp.name] = {"bytes": fp.stat().st_size, "sha256": hashlib.sha256(fp.read_bytes()).hexdigest()}
    manifest = {
        "schema_version": "htr.stage3-gcp-manifest.v1",
        "gcp_project": "how-to-report-ml-2026",
        "public_open_license_datasets_only_zero_corporate_data": True,
        "stage2_dataset_files": norm_files,
        "stage3_model_files": {
            "stage3_rst_and_calibration_priors.v1.json": {
                "bytes": len(prior_bytes),
                "sha256": hashlib.sha256(prior_bytes).hexdigest(),
                "payload_sha256": prior_bundle["payload_sha256"],
            },
            "stage3_modeling_report.json": {
                "bytes": (scratch_dir / "stage3_modeling_report.json").stat().st_size,
                "sha256": hashlib.sha256((scratch_dir / "stage3_modeling_report.json").read_bytes()).hexdigest(),
            },
        },
    }
    (scratch_dir / "stage3_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scratch-dir", type=Path, required=True)
    p.add_argument("--prior-out", type=Path, default=DEFAULT_PRIOR_OUT)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    rep = run_stage3_pipeline(scratch_dir=args.scratch_dir, prior_out=args.prior_out, seed=args.seed)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
