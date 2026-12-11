#!/usr/bin/env python3
"""Stage 2 Google Cloud Offline Mathematical Modeling Pipeline (`how-to-report-ml-2026`).

Runs offline empirical math modeling over the 5,122 standardized Stage 1 public cases
(`VCSum` ZH 1,598 + `QMSum` EN 1,810 + `GovReport-QS` EN 1,714) and all 154 HTR core
knowledge MDs + 57 AKR-01 orthogonal facets using Vertex AI `text-multilingual-embedding-002`
(768-dim ZH/EN shared semantic space).

Outputs:
  1. Compact, cryptographically signed (`payload_sha256`), read-only JSON prior bundle:
     `project/skill-src/shared/references/priors/stage1_empirical_priors.v1.json`
     (zero numpy/GPU needed by local HTR runtime; clean Level-1 fallback if missing/tampered).
  2. Full offline audit & modeling report in scratch (`stage2_modeling_report.json` +
     `stage2_manifest.json`) ready to upload to `gs://htr-ml-research-how-to-report-ml-2026/models/stage2/`.

Architecture invariants:
  - Uses ONLY public open-license Stage 1 datasets (`MIT` / `CC-BY-4.0`) — ZERO corporate data.
  - Strictly offline parameter calibration; never modifies online weights autonomously.
  - Clearly distinguishes semantic coverage priors (multilingual cosine) from causal utility U_ij.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from typing import Any

import numpy as np
try:
    import requests
except ImportError:  # Offline/CI environments importing pure-NumPy math helpers only
    requests = None  # type: ignore[assignment]

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
FACET_REGISTRY_PATH = PROJECT_ROOT / "skill-src" / "shared" / "references" / "facet-registry.json"
DEFAULT_PRIOR_OUT = PROJECT_ROOT / "skill-src" / "shared" / "references" / "priors" / "stage1_empirical_priors.v1.json"

if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from knowledge_pack import KnowledgeIndex, tokenize_bilingual  # noqa: E402

SCHEMA_VERSION = "htr.empirical-priors.v1"
DEFAULT_PROJECT_ID = "how-to-report-ml-2026"
DEFAULT_LOCATION = "us-central1"
DEFAULT_EMBED_MODEL = "text-multilingual-embedding-002"
DEFAULT_GCLOUD = r"D:\Google Clould CLI\google-cloud-sdk\bin\gcloud.cmd"

# Statistical regexes for Stage 1 5,122-case full-corpus empirical extraction
NUM_RE = re.compile(r"(?:\d+(?:\.\d+)?%|\$\d+(?:,\d+)*(?:\.\d+)?|\d+(?:,\d+){1,}|\d+(?:\.\d+)?\s*(?:亿|万|千|元|人|天|月|年|倍|个百分点|million|billion|thousand|percent))", re.IGNORECASE)
ZH_ADVICE_RE = re.compile(r"建议|推进|优化|加强|落实|完善|提升|加快|强化|推动|确保|需要|应该")
ZH_DISSENT_RE = re.compile(r"反对|质疑|不同意|异议|争议|分歧|担忧|风险|但是|然而|不过|未达成")
EN_DISSENT_RE = re.compile(r"\b(?:disagree\w*|partially agreed|did not agree|concur\w*|nonconcur\w*|agency comments|disput\w*|concern\w*|objection\w*|however|critiqu\w*)", re.IGNORECASE)
EN_LIMIT_RE = re.compile(r"\b(?:data limitation\w*|limited data|incomplete data|unreliable data|caveat\w*|scope and methodology|missing data|could not determine|data quality|reliability of\b)", re.IGNORECASE)
QMSUM_ROLE_RE = re.compile(r"\b(?:project manager|industrial designer|marketing|user interface|pm|id|ui|chair|committee|member|speaker|director|manager|engineer|analyst|team|group|grad\w*|phd|professor)\b", re.IGNORECASE)
POS_Q_RE = re.compile(r"\b(?:achiev\w*|benefit\w*|improv\w*|progress\w*|success\w*|effectiv\w*|accomplish\w*|implement\w*|support\w*|strength\w*|how well|ensur\w*|expand\w*)", re.IGNORECASE)
NEG_Q_RE = re.compile(r"\b(?:challeng\w*|barrier\w*|risk\w*|gap\w*|weakness\w*|fail\w*|problem\w*|delay\w*|shortfall\w*|limitation\w*|cost\w*|concern\w*|issue\w*|lack\w*|vulnerab\w*|difficult\w*|declin\w*|shortag\w*)", re.IGNORECASE)

GAO_MOVE_RULES = (
    ("M_BACKGROUND", re.compile(r"\b(?:background|why gao did this study|overview|introduction|context)\b", re.IGNORECASE)),
    ("M_FINDINGS", re.compile(r"\b(?:what gao found|findings|results|analysis|key issues|challenges)\b", re.IGNORECASE)),
    ("M_CONCLUSION", re.compile(r"\b(?:conclusion|concluding observations|summary)\b", re.IGNORECASE)),
    ("M_RECOMMENDATION", re.compile(r"\b(?:what gao recommends|recommendations|matter for congressional consideration)\b", re.IGNORECASE)),
    ("M_AGENCY_COMMENTS", re.compile(r"\b(?:agency comments|third-party evaluation|agency response|comments from)\b", re.IGNORECASE)),
)


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def get_gcloud_token(gcloud_bin: str = DEFAULT_GCLOUD) -> str:
    env_tok = os.environ.get("GCP_ACCESS_TOKEN", "").strip()
    if env_tok:
        return env_tok
    cmd = [gcloud_bin if Path(gcloud_bin).is_file() else "gcloud", "auth", "print-access-token"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def embed_texts_vertex(
    texts: list[str],
    *,
    token: str,
    project_id: str = DEFAULT_PROJECT_ID,
    location: str = DEFAULT_LOCATION,
    model: str = DEFAULT_EMBED_MODEL,
    batch_size: int = 20,
    max_batch_chars: int = 9000,
    max_chars: int = 1200,
) -> np.ndarray:
    """Embed texts via Vertex AI REST API using token-safe dynamic batching -> L2-normalized [N, D]."""
    url = (
        f"https://{location}-aiplatform.googleapis.com/v1/projects/{project_id}"
        f"/locations/{location}/publishers/google/models/{model}:predict"
    )
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    all_vecs: list[list[float]] = []

    batches: list[list[str]] = []
    cur: list[str] = []
    cur_chars = 0
    for raw_t in texts:
        t = (raw_t.strip() or "empty")[:max_chars]
        if cur and (len(cur) >= batch_size or cur_chars + len(t) > max_batch_chars):
            batches.append(cur)
            cur = []
            cur_chars = 0
        cur.append(t)
        cur_chars += len(t)
    if cur:
        batches.append(cur)

    if requests is None:
        raise RuntimeError("`requests` is required for Vertex AI HTTP calls; install via `pip install requests`.")
    session = requests.Session()
    session.headers.update(headers)
    for b_idx, chunk in enumerate(batches, 1):
        instances = [{"content": t} for t in chunk]
        last_err: str = ""
        for attempt in range(5):
            try:
                resp = session.post(url, json={"instances": instances}, timeout=(15, 45))
                if resp.status_code == 200:
                    preds = resp.json()["predictions"]
                    for pred in preds:
                        all_vecs.append(pred["embeddings"]["values"])
                    break
                last_err = f"HTTP {resp.status_code}: {resp.text[:250]}"
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise RuntimeError(f"Vertex AI embedding failed ({last_err})")
            except requests.RequestException as err:
                last_err = f"{type(err).__name__}: {err}"
                if attempt < 4:
                    time.sleep(2.0 * (attempt + 1))
                    continue
                raise RuntimeError(f"Vertex AI embedding network error after 5 attempts: {last_err}") from err
        if b_idx % 5 == 0 or b_idx == len(batches):
            print(f"[stage2-gcp] Embedded batch {b_idx}/{len(batches)} ({len(all_vecs)}/{len(texts)} texts)", flush=True)
    arr = np.asarray(all_vecs, dtype=np.float32)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    return arr / norms


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def extract_full_corpus_priors(stage1_dir: Path) -> dict[str, Any]:
    """Run exact statistical parameter extraction over all 5,122 Stage 1 standardized cases (`htr.public-case.v1`)."""
    vcsum = load_jsonl(stage1_dir / "vcsum_stage1.jsonl")
    qmsum = load_jsonl(stage1_dir / "qmsum_stage1.jsonl")
    gov = load_jsonl(stage1_dir / "govreport_qs_stage1.jsonl")

    # 1. VCSum ZH empirical discourse & consensus-smoothing stats
    vc_n = len(vcsum)
    vc_advice = 0
    vc_num = 0
    vc_dissent = 0
    vc_comp_ratios: list[float] = []
    vc_num_per_1k: list[float] = []
    for row in vcsum:
        ref = str(row.get("reference_answer") or row.get("reference_output") or "")
        metrics = row.get("metrics") or {}
        if ZH_ADVICE_RE.search(ref):
            vc_advice += 1
        nums = NUM_RE.findall(ref)
        if nums:
            vc_num += 1
        if ZH_DISSENT_RE.search(ref):
            vc_dissent += 1
        src_chars = int(metrics.get("source_chars") or len(str(row.get("source_text") or "")))
        sum_chars = int(metrics.get("summary_chars") or len(ref))
        if src_chars > 0 and sum_chars > 0:
            vc_comp_ratios.append(src_chars / max(1, sum_chars))
            vc_num_per_1k.append(len(nums) / max(1, len(ref)) * 1000.0)

    # 2. QMSum EN audience role-view & multi-span synthesis stats
    qm_n = len(qmsum)
    qm_role = 0
    qm_span_counts: list[int] = []
    qm_span_shares: list[float] = []
    for row in qmsum:
        q = str(row.get("query") or row.get("query_or_goal") or "")
        metrics = row.get("metrics") or {}
        meta = row.get("metadata") or {}
        if QMSUM_ROLE_RE.search(q):
            qm_role += 1
        spans = row.get("relevant_text_span") or meta.get("relevant_text_spans") or []
        span_count = int(metrics.get("span_count") or (len(spans) if isinstance(spans, list) else 0))
        if span_count > 0:
            qm_span_counts.append(span_count)
            ratio = metrics.get("span_turn_ratio")
            if isinstance(ratio, (int, float)) and 0.0 < float(ratio) <= 1.0:
                qm_span_shares.append(float(ratio))
            else:
                total_turns = max(1, int(metrics.get("meeting_turns") or meta.get("transcript_turns") or 1))
                covered = 0
                for sp in spans:
                    if isinstance(sp, (list, tuple)) and len(sp) == 2:
                        try:
                            covered += max(1, int(sp[1]) - int(sp[0]) + 1)
                        except (ValueError, TypeError):
                            pass
                if covered > 0:
                    qm_span_shares.append(min(1.0, covered / total_turns))

    # 3. GovReport-QS Move normalized positions, transitions, dissent/limitations & dual-polarity trees
    gov_n = len(gov)
    gao_count = 0
    gao_dissent = 0
    gao_limit = 0
    move_positions: dict[str, list[float]] = defaultdict(list)
    trans_counts: Counter[tuple[str, str]] = Counter()
    move_totals: Counter[str] = Counter()
    q_total = 0
    q_max_depth = 0
    q_depths: Counter[int] = Counter()
    parent_with_children = 0
    dual_polarity_parents = 0
    branch_factors: list[int] = []

    def _walk_nested_questions(qnodes: list[dict[str, Any]], depth: int = 1) -> None:
        nonlocal q_total, q_max_depth, parent_with_children, dual_polarity_parents
        for qn in qnodes:
            if not isinstance(qn, dict):
                continue
            q_total += 1
            q_max_depth = max(q_max_depth, depth)
            q_depths[depth] += 1
            children = qn.get("child_questions") or qn.get("children") or []
            if isinstance(children, list) and children:
                parent_with_children += 1
                branch_factors.append(len(children))
                has_pos = any(POS_Q_RE.search(str((ch or {}).get("question") or "")) for ch in children)
                has_neg = any(NEG_Q_RE.search(str((ch or {}).get("question") or "")) for ch in children)
                if has_pos and has_neg:
                    dual_polarity_parents += 1
                _walk_nested_questions(children, depth + 1)

    def _walk_preorder_questions(qlist: list[dict[str, Any]]) -> None:
        nonlocal q_total, q_max_depth, parent_with_children, dual_polarity_parents
        n_q = len(qlist)
        for i, qn in enumerate(qlist):
            if not isinstance(qn, dict):
                continue
            d = int(qn.get("depth") or 1)
            q_total += 1
            q_max_depth = max(q_max_depth, d)
            q_depths[d] += 1
            # Collect immediate direct children (depth == d + 1 before depth drops <= d)
            direct_children: list[str] = []
            for j in range(i + 1, n_q):
                dj = int((qlist[j] or {}).get("depth") or 1)
                if dj <= d:
                    break
                if dj == d + 1:
                    direct_children.append(str((qlist[j] or {}).get("question") or ""))
            if direct_children:
                parent_with_children += 1
                branch_factors.append(len(direct_children))
                has_pos = any(POS_Q_RE.search(qt) for qt in direct_children)
                has_neg = any(NEG_Q_RE.search(qt) for qt in direct_children)
                if has_pos and has_neg:
                    dual_polarity_parents += 1

    gao_move_positions: dict[str, list[float]] = defaultdict(list)
    gao_trans_counts: Counter[tuple[str, str]] = Counter()
    crs_move_positions: dict[str, list[float]] = defaultdict(list)
    crs_trans_counts: Counter[tuple[str, str]] = Counter()
    crs_count = 0
    gao_docs_with_2plus_moves = 0
    crs_docs_with_2plus_moves = 0
    for row in gov:
        meta = row.get("metadata") or {}
        src_org = str(row.get("agency") or meta.get("source_org") or "").upper()
        ref = str(row.get("reference_answer") or row.get("reference_output") or "")
        src = str(row.get("source_text") or "")
        sections = row.get("highlight_sections") or []
        is_gao = (src_org == "GAO" or "GAO" in str(row.get("case_id") or "").upper())
        if is_gao:
            gao_count += 1
            text_probe = ref + "\n" + src[:12000]
            if EN_DISSENT_RE.search(text_probe):
                gao_dissent += 1
            if EN_LIMIT_RE.search(text_probe):
                gao_limit += 1
        else:
            crs_count += 1

        # Extract ordered moves from highlight_sections first, then bracketed headers / paragraphs
        segs: list[str] = []
        if isinstance(sections, list) and sections:
            segs.extend(str(s) for s in sections)
        segs.extend(s.strip() for s in re.split(r"\n+", ref + "\n" + src[:4000]) if s.strip())
        found_moves: list[tuple[int, str]] = []
        seen_at: set[str] = set()
        for idx, seg in enumerate(segs):
            for mid, pat in GAO_MOVE_RULES:
                if mid not in seen_at and pat.search(seg[:180]):
                    seen_at.add(mid)
                    found_moves.append((idx, mid))
                    break
        if len(found_moves) >= 2:
            denom = max(1, len(found_moves) - 1)
            for pos_i, (_, mid) in enumerate(found_moves):
                move_positions[mid].append(pos_i / denom)
                move_totals[mid] += 1
                if is_gao:
                    gao_move_positions[mid].append(pos_i / denom)
                else:
                    crs_move_positions[mid].append(pos_i / denom)
            for k in range(len(found_moves) - 1):
                pair = (found_moves[k][1], found_moves[k + 1][1])
                trans_counts[pair] += 1
                if is_gao:
                    gao_trans_counts[pair] += 1
                else:
                    crs_trans_counts[pair] += 1
            if is_gao:
                gao_docs_with_2plus_moves += 1
            else:
                crs_docs_with_2plus_moves += 1

        hq = row.get("hierarchical_questions")
        if isinstance(hq, list) and hq:
            _walk_preorder_questions(hq)
        else:
            qtree = meta.get("question_tree") or meta.get("questions") or []
            if isinstance(qtree, list):
                _walk_nested_questions(qtree, 1)

    # Laplace-smoothed 1st-order Markov transition matrix P(M_j | M_i), alpha = 1.0 (AKR-03 L49496)
    # Computed STRICTLY on GAO documents (separate from CRS!) plus combined GovReport-QS for transparency.
    move_ids = [m[0] for m in GAO_MOVE_RULES]
    k_moves = len(move_ids)
    alpha = 1.0

    def _build_markov(tc: Counter[tuple[str, str]]) -> dict[str, dict[str, float]]:
        mat: dict[str, dict[str, float]] = {}
        for mi in move_ids:
            ni = sum(tc[(mi, mj)] for mj in move_ids)
            mat[mi] = {
                mj: round((tc[(mi, mj)] + alpha) / (ni + alpha * k_moves), 4)
                for mj in move_ids
            }
        return mat

    def _summarize_pos(mp: dict[str, list[float]]) -> dict[str, dict[str, Any]]:
        return {
            mid: {
                "mean_position": round(float(np.mean(vals)), 4),
                "std_position": round(float(np.std(vals)), 4),
                "n_docs": len(vals),
            }
            for mid, vals in mp.items()
            if vals
        }

    markov_matrix = _build_markov(gao_trans_counts)
    move_pos_summary = _summarize_pos(gao_move_positions)
    combined_markov_matrix = _build_markov(trans_counts)
    combined_move_pos_summary = _summarize_pos(move_positions)
    crs_move_pos_summary = _summarize_pos(crs_move_positions)

    return {
        "corpus_totals": {
            "total_cases": vc_n + qm_n + gov_n,
            "vcsum_zh_cases": vc_n,
            "qmsum_en_cases": qm_n,
            "govreport_qs_en_cases": gov_n,
        },
        "akr02_audience_and_span_priors": {
            "qmsum_role_perspective_query_rate": round(qm_role / max(1, qm_n), 4),
            "qmsum_mean_relevant_spans": round(float(np.mean(qm_span_counts)) if qm_span_counts else 0.0, 3),
            "qmsum_p75_relevant_spans": round(float(np.percentile(qm_span_counts, 75)) if qm_span_counts else 0.0, 2),
            "qmsum_median_span_coverage_ratio": round(float(np.median(qm_span_shares)) if qm_span_shares else 0.0, 4),
            "recommended_view_b_top_k_chunks": max(3, min(8, int(round(float(np.percentile(qm_span_counts, 75)))) if qm_span_counts else 5)),
        },
        "akr03_discourse_and_move_priors": {
            "agency_denominators": {
                "govreport_total_docs": gov_n,
                "gao_total_docs": gao_count,
                "crs_total_docs": crs_count,
                "gao_docs_with_2plus_moves": gao_docs_with_2plus_moves,
                "crs_docs_with_2plus_moves": crs_docs_with_2plus_moves,
            },
            "gao_move_normalized_positions": move_pos_summary,
            "gao_move_markov_transitions_alpha1": markov_matrix,
            "crs_move_normalized_positions": crs_move_pos_summary,
            "combined_govreport_move_normalized_positions": combined_move_pos_summary,
            "combined_govreport_markov_transitions_alpha1": combined_markov_matrix,
            "gao_agency_dissent_disclosure_rate": round(gao_dissent / max(1, gao_count), 4),
            "gao_data_limitation_disclosure_rate": round(gao_limit / max(1, gao_count), 4),
            "vcsum_zh_advice_presence_rate": round(vc_advice / max(1, vc_n), 4),
            "vcsum_zh_numeric_anchor_rate": round(vc_num / max(1, vc_n), 4),
            "vcsum_zh_dissent_retention_rate": round(vc_dissent / max(1, vc_n), 4),
            "vcsum_zh_median_compression_ratio": round(float(np.median(vc_comp_ratios)) if vc_comp_ratios else 0.0, 2),
            "vcsum_zh_mean_numbers_per_1k_chars": round(float(np.mean(vc_num_per_1k)) if vc_num_per_1k else 0.0, 3),
        },
        "bd_inquiry_tree_priors": {
            "govreport_total_questions_parsed": q_total,
            "govreport_max_question_depth": q_max_depth,
            "govreport_depth_histogram": {str(k): int(v) for k, v in sorted(q_depths.items())},
            "govreport_mean_branching_factor": round(float(np.mean(branch_factors)) if branch_factors else 0.0, 3),
            "govreport_dual_polarity_parent_rate": round(dual_polarity_parents / max(1, parent_with_children), 4),
        },
    }


def _cosine_to_prob_matrix(sim_matrix: np.ndarray, *, temperature: float = 0.08, center_quantile: float = 0.78) -> np.ndarray:
    """Calibrate cosine similarity matrix [N_docs, N_facets] into bounded probability p in [0, 0.95]."""
    # Per-facet baseline centering prevents hub facets from dominating every document.
    centers = np.quantile(sim_matrix, center_quantile, axis=0, keepdims=True)
    z = (sim_matrix - centers) / max(1e-4, temperature)
    probs = 1.0 / (1.0 + np.exp(-np.clip(z, -12.0, 12.0)))
    return np.clip(probs, 0.0, 0.95)


def run_stage2_modeling(
    *,
    stage1_dir: Path,
    prior_out: Path,
    scratch_out: Path,
    sample_per_dataset: int = 100,
    seed: int = 42,
    project_id: str = DEFAULT_PROJECT_ID,
    location: str = DEFAULT_LOCATION,
    model: str = DEFAULT_EMBED_MODEL,
) -> dict[str, Any]:
    scratch_out.mkdir(parents=True, exist_ok=True)
    prior_out.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    registry = json.loads(FACET_REGISTRY_PATH.read_text(encoding="utf-8"))
    kidx = KnowledgeIndex(scope="all")

    # 1. Full 5,122-case empirical discourse/audience/inquiry extraction
    corpus_priors = extract_full_corpus_priors(stage1_dir)

    # 2. Prepare 57 facet prototypes + 154 knowledge MD texts + 300 stratified Stage 1 public tasks
    facet_list: list[dict[str, Any]] = []
    for dim in registry["dimensions_order"]:
        for item in registry["facets"][dim]:
            facet_list.append({
                "dim": dim,
                "id": item["id"],
                "text": f"{item['zh']} | {item['en']}. {item['prototype']}",
                "fp_cost": float(item.get("fp_cost", 1.0)),
                "fn_cost": float(item.get("fn_cost", 1.5)),
            })

    doc_ids = sorted(kidx.items.keys())
    doc_texts: list[str] = []
    for did in doc_ids:
        it = kidx.items[did]
        body = it["abs_path"].read_text(encoding="utf-8-sig")
        headings = re.findall(r"(?m)^#{1,3}\s+(.+)$", body)[:10]
        doc_texts.append(
            f"{it['title']} ({it['id']}). {it['summary']} "
            + (" | ".join(headings) if headings else "")
            + "\n"
            + body[:1000]
        )

    rng = random.Random(seed)
    sampled_cases: list[dict[str, Any]] = []
    for ds_name, fname in (
        ("vcsum", "vcsum_stage1.jsonl"),
        ("qmsum", "qmsum_stage1.jsonl"),
        ("govreport_qs", "govreport_qs_stage1.jsonl"),
    ):
        rows = load_jsonl(stage1_dir / fname)
        pick = rng.sample(rows, min(sample_per_dataset, len(rows)))
        for r in pick:
            q_txt = str(r.get("title") or r.get("query") or r.get("query_or_goal") or "").strip()
            src_txt = str(r.get("source_text") or r.get("source_preview") or "").strip()
            # ZERO reference-answer leakage: construct retrieval queries strictly from user-visible
            # inputs (query / title / hierarchical question / source transcript excerpt), NEVER reference_answer!
            if ds_name == "vcsum":
                short_q = (q_txt + " " + src_txt[:220]).strip()
                user_visible_text = (q_txt + " " + src_txt[:450]).strip()
            elif ds_name == "govreport_qs":
                hq_first = ""
                if isinstance(r.get("hierarchical_questions"), list) and r["hierarchical_questions"]:
                    hq_first = " " + str(r["hierarchical_questions"][0].get("question") or "")
                short_q = (q_txt + hq_first)[:320].strip()
                user_visible_text = (q_txt + hq_first + " " + src_txt[:260]).strip()
            else:
                short_q = q_txt[:320].strip()
                user_visible_text = (q_txt + " " + src_txt[:300]).strip()
            sampled_cases.append({
                "dataset": ds_name,
                "case_id": r["case_id"],
                "lang": r.get("language", "en"),
                "query_text": user_visible_text or q_txt,
                "short_query": short_q or q_txt,
                "uses_reference_answer": False,
            })

    # 3. Call Vertex AI text-multilingual-embedding-002 on GCP how-to-report-ml-2026
    token = get_gcloud_token()
    all_texts = (
        [f["text"] for f in facet_list]
        + doc_texts
        + [c["query_text"] for c in sampled_cases]
    )
    print(
        f"[stage2-gcp] Calling Vertex AI {model} on {project_id}/{location} "
        f"for {len(facet_list)} facets + {len(doc_ids)} knowledge MDs + {len(sampled_cases)} public cases = {len(all_texts)} texts...",
        flush=True,
    )
    emb = embed_texts_vertex(
        all_texts,
        token=token,
        project_id=project_id,
        location=location,
        model=model,
    )
    n_f = len(facet_list)
    n_d = len(doc_ids)
    E_facet = emb[:n_f]
    E_doc = emb[n_f : n_f + n_d]
    E_case = emb[n_f + n_d :]

    # Save raw embeddings to scratch for reproducibility (never committed to Git)
    np.savez_compressed(
        scratch_out / "stage2_vertex_embeddings.npz",
        E_facet=E_facet,
        E_doc=E_doc,
        E_case=E_case,
        facet_ids=np.array([f["id"] for f in facet_list]),
        doc_ids=np.array(doc_ids),
        case_ids=np.array([c["case_id"] for c in sampled_cases]),
    )

    # 4. Compute calibrated Doc-to-Facet semantic coverage matrix p_{jf} (AKR-04/05)
    sim_df = E_doc @ E_facet.T  # [154, 57]
    prob_df = _cosine_to_prob_matrix(sim_df, temperature=0.07, center_quantile=0.75)

    doc_facet_coverage: dict[str, dict[str, float]] = {}
    for i, did in enumerate(doc_ids):
        # Keep top 10 facets with p >= 0.42 so the prior JSON stays compact (<100 KB) & high-signal
        ranked = sorted(
            ((facet_list[j]["id"], float(prob_df[i, j]), float(sim_df[i, j])) for j in range(n_f)),
            key=lambda x: (-x[1], -x[2]),
        )
        kept = {fid: round(p, 4) for fid, p, _ in ranked[:10] if p >= 0.42}
        if not kept:
            fid, p, _ = ranked[0]
            kept = {fid: round(max(0.35, p), 4)}
        doc_facet_coverage[did] = kept

    # 5. Compute empirical SKOS facet co-occurrence Lift & per-facet threshold shrinkage on 300 public cases
    sim_cf = E_case @ E_facet.T  # [300, 57]
    prob_cf = _cosine_to_prob_matrix(sim_cf, temperature=0.075, center_quantile=0.78)

    # Activate top facets per dimension where p >= 0.55 on real cases
    case_active: list[set[str]] = []
    facet_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()
    for ci in range(len(sampled_cases)):
        active: set[str] = set()
        for dim in registry["dimensions_order"]:
            dim_idxs = [j for j, f in enumerate(facet_list) if f["dim"] == dim]
            best_j = max(dim_idxs, key=lambda j: prob_cf[ci, j])
            if prob_cf[ci, best_j] >= 0.52:
                active.add(facet_list[best_j]["id"])
            # allow second strong facet
            for j in dim_idxs:
                if j != best_j and prob_cf[ci, j] >= 0.72:
                    active.add(facet_list[j]["id"])
        case_active.append(active)
        for a in active:
            facet_counts[a] += 1
        sorted_a = sorted(active)
        for idx_a in range(len(sorted_a)):
            for idx_b in range(idx_a + 1, len(sorted_a)):
                pair_counts[(sorted_a[idx_a], sorted_a[idx_b])] += 1

    n_cases_emb = max(1, len(sampled_cases))
    empirical_skos_lift: list[dict[str, Any]] = []
    for (a, b), cab in pair_counts.most_common(40):
        if cab < 6:
            continue
        pa = facet_counts[a] / n_cases_emb
        pb = facet_counts[b] / n_cases_emb
        pab = cab / n_cases_emb
        lift = pab / max(1e-6, pa * pb)
        if lift >= 1.35:
            empirical_skos_lift.append({
                "a": a,
                "b": b,
                "support_cases": cab,
                "p_b_given_a": round((cab + 1.0) / (facet_counts[a] + 2.0), 4),
                "lift": round(lift, 3),
            })

    # Bayes cost-sensitive threshold with small-sample shrinkage (AKR-01 L6780, L6799)
    kappa = float(registry["default_thresholds"]["shrinkage_kappa"])
    tau_base = float(registry["default_thresholds"]["facet_activation"])
    facet_thresholds: dict[str, float] = {}
    for j, f in enumerate(facet_list):
        fid = f["id"]
        nj = facet_counts[fid]
        bayes_tau = f["fp_cost"] / (f["fp_cost"] + f["fn_cost"])
        # Shrink empirical Bayes threshold toward facet baseline according to observed support n_j
        shrunk = (nj / (nj + kappa)) * (0.5 * bayes_tau + 0.5 * tau_base) + (kappa / (nj + kappa)) * tau_base
        facet_thresholds[fid] = round(max(0.22, min(0.65, shrunk)), 4)

    # 6. Derive sparse complementary synergy pairs (AKR-05 F_syn):
    # Pairs of Tier-1 operational docs that share a primary domain/intent facet (semantically aligned)
    # while having moderate inter-document cosine (0.45..0.72 => complementary, NOT duplicates >0.82!).
    sim_dd = E_doc @ E_doc.T
    tier1_idxs = [i for i, did in enumerate(doc_ids) if kidx.items[did]["tier"] == "tier1_operational"]
    synergy_pairs: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for a_pos, i in enumerate(tier1_idxs):
        di = doc_ids[i]
        fi_top = set(list(doc_facet_coverage[di].keys())[:4])
        best_partner: tuple[float, int] | None = None
        for j in tier1_idxs[a_pos + 1 :]:
            dj = doc_ids[j]
            cos_ij = float(sim_dd[i, j])
            if not (0.50 <= cos_ij <= 0.74):
                continue
            fj_top = set(list(doc_facet_coverage[dj].keys())[:4])
            shared = fi_top & fj_top
            diff = fi_top ^ fj_top
            # Complementary: share 1-2 anchor facets AND cover >=3 distinct facets across the pair
            if 1 <= len(shared) <= 2 and len(diff) >= 4:
                score = round(0.18 * (1.0 - abs(cos_ij - 0.62) / 0.15), 4)
                if score > 0.08 and (best_partner is None or score > best_partner[0]):
                    best_partner = (score, j)
        if best_partner is not None:
            sc, j = best_partner
            pair_key = (di, doc_ids[j])
            if pair_key not in seen_pairs:
                seen_pairs.add(pair_key)
                synergy_pairs.append({
                    "a": di,
                    "b": doc_ids[j],
                    "synergy_bonus": sc,
                    "doc_cosine": round(float(sim_dd[i, j]), 4),
                    "basis": "multilingual_complementary_facet_coverage",
                })
    synergy_pairs.sort(key=lambda x: (-x["synergy_bonus"], x["a"], x["b"]))
    synergy_pairs = synergy_pairs[:30]

    # 7. Cross-Lingual Retrieval Validation (EN tasks -> ZH-heavy HTR knowledge MDs!)
    # Compare pure BM25 lexical top-5 cosine relevance vs BM25 + Vertex Facet Prior on 300 real cases.
    sim_cd = E_case @ E_doc.T  # ground-truth multilingual semantic affinity [300, 154]
    val_by_lang: dict[str, dict[str, list[float]]] = {
        "zh": {"bm25_top5_sim": [], "prior_top5_sim": [], "bm25_hit5": [], "prior_hit5": []},
        "en": {"bm25_top5_sim": [], "prior_top5_sim": [], "bm25_hit5": [], "prior_hit5": []},
    }
    tier1_set = {doc_ids[i] for i in tier1_idxs}
    doc_idx_map = {did: i for i, did in enumerate(doc_ids)}

    for ci, case in enumerate(sampled_cases):
        lang_key = "zh" if str(case["lang"]).lower().startswith("zh") else "en"
        # Oracle top-10 Tier-1 docs in Vertex multilingual embedding space
        oracle_ranked = sorted(tier1_idxs, key=lambda di: -float(sim_cd[ci, di]))
        oracle_top10 = {doc_ids[di] for di in oracle_ranked[:10]}

        # Baseline 1: Pure lexical BM25 knowledge_pack (no priors)
        pack_lex = kidx.pack(
            case["short_query"], budget_chars=24000, max_items=5, include_bodies=False, use_priors=False
        )
        lex_opt = [x["id"] for x in pack_lex["selected_optional"] if x["id"] in tier1_set]
        if lex_opt:
            lex_mean_sim = float(np.mean([sim_cd[ci, doc_idx_map[d]] for d in lex_opt]))
            lex_hit = 1.0 if (set(lex_opt) & oracle_top10) else 0.0
        else:
            lex_mean_sim = 0.0
            lex_hit = 0.0

        # Treatment: Facet-bridged selection using case's active facets -> doc_facet_coverage p_{jf}
        case_facets = case_active[ci]
        if case_facets:
            sem_scores = []
            for di in tier1_idxs:
                did = doc_ids[di]
                cov_map = doc_facet_coverage[did]
                sc = sum(cov_map.get(f, 0.0) for f in case_facets)
                sem_scores.append((sc, did))
            sem_scores.sort(key=lambda x: (-x[0], x[1]))
            prior_opt = [did for sc, did in sem_scores[:5] if sc > 0]
        else:
            prior_opt = lex_opt

        if prior_opt:
            prior_mean_sim = float(np.mean([sim_cd[ci, doc_idx_map[d]] for d in prior_opt]))
            prior_hit = 1.0 if (set(prior_opt) & oracle_top10) else 0.0
        else:
            prior_mean_sim = 0.0
            prior_hit = 0.0

        val_by_lang[lang_key]["bm25_top5_sim"].append(lex_mean_sim)
        val_by_lang[lang_key]["prior_top5_sim"].append(prior_mean_sim)
        val_by_lang[lang_key]["bm25_hit5"].append(lex_hit)
        val_by_lang[lang_key]["prior_hit5"].append(prior_hit)

    cross_lingual_eval = {}
    for lk, m in val_by_lang.items():
        b_sim = float(np.mean(m["bm25_top5_sim"])) if m["bm25_top5_sim"] else 0.0
        p_sim = float(np.mean(m["prior_top5_sim"])) if m["prior_top5_sim"] else 0.0
        b_hit = float(np.mean(m["bm25_hit5"])) if m["bm25_hit5"] else 0.0
        p_hit = float(np.mean(m["prior_hit5"])) if m["prior_hit5"] else 0.0
        cross_lingual_eval[lk] = {
            "n_cases": len(m["bm25_top5_sim"]),
            "bm25_only_mean_semantic_sim": round(b_sim, 4),
            "facet_prior_mean_semantic_sim": round(p_sim, 4),
            "semantic_sim_delta": round(p_sim - b_sim, 4),
            "bm25_only_top10_oracle_hit_rate": round(b_hit, 4),
            "facet_prior_top10_oracle_hit_rate": round(p_hit, 4),
            "hit_rate_delta": round(p_hit - b_hit, 4),
        }

    # 8. Assemble signed read-only lightweight prior JSON bundle
    payload = {
        "source_provenance": {
            "gcp_project": project_id,
            "vertex_location": location,
            "embedding_model": model,
            "embedding_dim": int(emb.shape[1]),
            "gcs_stage1_prefix": "gs://htr-ml-research-how-to-report-ml-2026/datasets/public/stage1/",
            "public_open_license_only": True,
            "corporate_data_included": False,
            "embedded_sample_per_dataset": sample_per_dataset,
            "random_seed": seed,
            "caveat": "doc_facet_coverage represents calibrated multilingual semantic coverage priors (NOT causal ablation utility U_ij); causal U_ij requires Stage 4 controlled ablations.",
        },
        "facet_registry_version": registry["version"],
        "facet_thresholds": facet_thresholds,
        "empirical_skos_lift": empirical_skos_lift,
        "doc_facet_coverage": doc_facet_coverage,
        "sparse_synergy_pairs": synergy_pairs,
        "empirical_corpus_priors": corpus_priors,
        "offline_validation": {
            "cross_lingual_retrieval_eval": cross_lingual_eval,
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

    # Write detailed scratch report & manifest
    elapsed = round(time.time() - t0, 2)
    report = {
        "schema_version": "htr.stage2-modeling-report.v1",
        "elapsed_seconds": elapsed,
        "prior_file_bytes": len(prior_bytes),
        "prior_file_sha256": hashlib.sha256(prior_bytes).hexdigest(),
        "payload_sha256": prior_bundle["payload_sha256"],
        "embedded_counts": {"facets": n_f, "knowledge_mds": n_d, "stage1_cases": len(sampled_cases)},
        "skos_empirical_pairs_count": len(empirical_skos_lift),
        "synergy_pairs_count": len(synergy_pairs),
        "cross_lingual_retrieval_eval": cross_lingual_eval,
        "empirical_corpus_priors": corpus_priors,
    }
    (scratch_out / "stage2_modeling_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (scratch_out / "stage1_empirical_priors.v1.json").write_bytes(prior_bytes)
    manifest = {
        "schema_version": "htr.stage2-gcp-manifest.v1",
        "gcp_project": project_id,
        "gcs_destination": "gs://htr-ml-research-how-to-report-ml-2026/models/stage2/",
        "public_open_license_datasets_only_zero_corporate_data": True,
        "files": {
            "stage1_empirical_priors.v1.json": {
                "bytes": len(prior_bytes),
                "sha256": hashlib.sha256(prior_bytes).hexdigest(),
                "payload_sha256": prior_bundle["payload_sha256"],
            },
            "stage2_modeling_report.json": {
                "bytes": (scratch_out / "stage2_modeling_report.json").stat().st_size,
                "sha256": hashlib.sha256((scratch_out / "stage2_modeling_report.json").read_bytes()).hexdigest(),
            },
        },
    }
    (scratch_out / "stage2_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage1-dir", type=Path, required=True, help="Directory with normalized Stage 1 JSONL files")
    p.add_argument("--prior-out", type=Path, default=DEFAULT_PRIOR_OUT)
    p.add_argument("--scratch-out", type=Path, required=True)
    p.add_argument("--sample-per-dataset", type=int, default=100)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    p.add_argument("--location", default=DEFAULT_LOCATION)
    p.add_argument("--model", default=DEFAULT_EMBED_MODEL)
    args = p.parse_args(argv)
    report = run_stage2_modeling(
        stage1_dir=args.stage1_dir,
        prior_out=args.prior_out,
        scratch_out=args.scratch_out,
        sample_per_dataset=args.sample_per_dataset,
        seed=args.seed,
        project_id=args.project_id,
        location=args.location,
        model=args.model,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
