#!/usr/bin/env python3
"""Stage 1 Public Dataset ETL & Exploratory Dimension Discovery (VCSum, QMSum, GovReport-QS).

Downloads verified open-license Stage 1 public datasets to an out-of-repo staging directory,
normalizes them into `htr.public-case.v1` JSONL, computes SHA-256 provenance manifests, and
runs deep structural/rhetorical/logical EDA to expose dimensions not yet captured in HTR/BD
Knowledge & Architecture.

Never downloads or uploads private/unredacted corporate data.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
from typing import Any
import urllib.request


SCHEMA_VERSION = "htr.public-case.v1"

SOURCES: dict[str, dict[str, Any]] = {
    "vcsum": {
        "name": "VCSum",
        "language": "zh",
        "license": "MIT",
        "repo_url": "https://github.com/hahahawu/VCSum",
        "files": {
            "LICENSE": "https://raw.githubusercontent.com/hahahawu/VCSum/main/LICENSE",
            "README.md": "https://raw.githubusercontent.com/hahahawu/VCSum/main/README.md",
            "long_train.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/long_train.txt",
            "long_dev.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/long_dev.txt",
            "long_test.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/long_test.txt",
            "short_train.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/short_train.txt",
            "short_dev.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/short_dev.txt",
            "short_test.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/short_test.txt",
            "overall_context.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/overall_context.txt",
            "overall_highlights.txt": "https://raw.githubusercontent.com/hahahawu/VCSum/main/vcsum_data/overall_highlights.txt",
        },
    },
    "qmsum": {
        "name": "QMSum",
        "language": "en",
        "license": "MIT",
        "repo_url": "https://github.com/Yale-LILY/QMSum",
        "files": {
            "LICENSE": "https://raw.githubusercontent.com/Yale-LILY/QMSum/main/LICENSE",
            "README.md": "https://raw.githubusercontent.com/Yale-LILY/QMSum/main/README.md",
            "train.jsonl": "https://raw.githubusercontent.com/Yale-LILY/QMSum/main/data/ALL/jsonl/train.jsonl",
            "val.jsonl": "https://raw.githubusercontent.com/Yale-LILY/QMSum/main/data/ALL/jsonl/val.jsonl",
            "test.jsonl": "https://raw.githubusercontent.com/Yale-LILY/QMSum/main/data/ALL/jsonl/test.jsonl",
        },
    },
    "gov_report_qs": {
        "name": "GovReport-QS",
        "language": "en",
        "license": "CC-BY-4.0",
        "repo_url": "https://huggingface.co/datasets/launch/gov_report_qs",
        "files": {
            "README.md": "https://huggingface.co/datasets/launch/gov_report_qs/raw/main/README.md",
            "train.jsonl": "https://huggingface.co/datasets/launch/gov_report_qs/resolve/main/data/train.jsonl",
            "valid.jsonl": "https://huggingface.co/datasets/launch/gov_report_qs/resolve/main/data/valid.jsonl",
            "test.jsonl": "https://huggingface.co/datasets/launch/gov_report_qs/resolve/main/data/test.jsonl",
        },
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, *, force: bool = False) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0 and not force:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "HTR-Stage1-Dataset-ETL/1.0",
            "Accept-Encoding": "gzip",
        },
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        is_gz = (resp.headers.get("Content-Encoding") or "").lower() == "gzip"
        expected_len = resp.headers.get("Content-Length")
        stream = gzip.GzipFile(fileobj=resp) if is_gz else resp
        written = 0
        with tmp.open("wb") as out:
            while True:
                buf = stream.read(1 << 18)
                if not buf:
                    break
                out.write(buf)
                written += len(buf)
        if not is_gz and expected_len and written != int(expected_len):
            tmp.unlink(missing_ok=True)
            raise OSError(f"Incomplete download for {url}: got {written} != expected {expected_len}")
    tmp.replace(dest)
    return dest


def _iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if s:
                yield json.loads(s)


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _safe_quantiles(vals: list[float | int]) -> dict[str, float]:
    if not vals:
        return {"count": 0, "min": 0.0, "p50": 0.0, "p90": 0.0, "max": 0.0, "mean": 0.0}
    s = sorted(float(v) for v in vals)
    n = len(s)
    return {
        "count": n,
        "min": round(s[0], 4),
        "p50": round(s[int(0.5 * (n - 1))], 4),
        "p90": round(s[int(0.9 * (n - 1))], 4),
        "max": round(s[-1], 4),
        "mean": round(statistics.fmean(s), 4),
    }


def _flatten_vcsum_context(ctx: Any) -> tuple[list[str], int]:
    turns: list[str] = []
    sent_count = 0
    if isinstance(ctx, list):
        for turn in ctx:
            if isinstance(turn, list):
                sent_count += len(turn)
                turns.append("".join(str(x) for x in turn))
            else:
                sent_count += 1
                turns.append(str(turn))
    return turns, sent_count


def _count_vcsum_highlights(hl: Any) -> tuple[int, int]:
    total = 0
    pos = 0
    if isinstance(hl, list):
        for item in hl:
            if isinstance(item, list):
                t, p = _count_vcsum_highlights(item)
                total += t
                pos += p
            elif isinstance(item, (int, float)):
                total += 1
                if item > 0:
                    pos += 1
    return total, pos


ZH_MOVE_PATTERNS = {
    "overview_framing": re.compile(r"本次|此次|主要探讨|主要介绍|围绕|聚焦|主题"),
    "problem_risk_pain": re.compile(r"问题|困难|挑战|风险|痛点|不足|瓶颈|局限|缺点"),
    "causality_mechanism": re.compile(r"因为|由于|导致|因此|所以|源于|根本原因|机制"),
    "comparison_tradeoff": re.compile(r"相比|对比|区别|优势|劣势|一方面|另一方面|但|然而|不过"),
    "action_advice_next": re.compile(r"建议|应该|需要|要|必须|未来|下一步|规划|方向"),
    "quant_number_fact": re.compile(r"\d+(?:\.\d+)?\s*(?:%|％|万|亿|年|月|天|倍|元|美元|小时|分钟|个|家)"),
    "disagreement_multi_view": re.compile(r"不同观点|分歧|争议|有人认为|反方|正方|质疑|反对"),
    "speaker_attribution": re.compile(r"认为|表示|指出|提出|强调|分享|介绍"),
}

EN_QUERY_PATTERNS = {
    "why_causal_rationale": re.compile(r"\bwhy\b|\breason|\bcause|\bexplain\b|\brationale", re.I),
    "decision_outcome": re.compile(r"\bdecid|\bdecision|\bconclu|\bagree|\boutcome|\bfinal\b|\bconsensus", re.I),
    "disagreement_conflict": re.compile(r"\bdisagree|\bconflict|\bconcern|\bobject|\boppos|\bdebate|\bissue|\bproblem|\bchall", re.I),
    "role_or_person_view": re.compile(r"\bproject manager|\bmarketing|\bindustrial designer|\buser interface|\bchair|\bminister|\bwhat did [A-Z]", re.I),
    "how_process_method": re.compile(r"\bhow\b|\bprocess|\bmethod|\bapproach|\bplan\b|\bstep|\bstrategy", re.I),
    "what_summary_overview": re.compile(r"\bsummar|\bmain discussion|\boverall|\bkey points|\bwhat were\b", re.I),
    "cost_budget_resource": re.compile(r"\bcost|\bbudget|\bfund|\bprice|\bfinanc|\bspend|\bresource", re.I),
    "evaluation_impact_effect": re.compile(r"\bimpact|\beffect|\bbenefit|\bevaluat|\bassess|\beffective|\bresult", re.I),
    "uncertainty_limitation": re.compile(r"\blimit|\buncertain|\bdata\b|\breliab|\bchallenge|\bbarrier|\bgap\b", re.I),
}

GAO_AUDIT_MARKERS = {
    "criteria_statutory_mandate": re.compile(r"\bstatut|\bact\b|\bsection \d|\blaw\b|\bregulat|\brequir|\bcongress|\bmandat", re.I),
    "condition_finding": re.compile(r"\bfound that|\bfindings?\b|\bhowever\b|\balthough\b|\bvaried\b|\blacked\b|\bfailed to\b", re.I),
    "cause_mechanism": re.compile(r"\bbecause\b|\bdue to\b|\bresulted from\b|\bdriven by\b|\blimited by\b|\bpartially because", re.I),
    "effect_impact": re.compile(r"\bimpact|\beffect|\brisk\b|\bcost\b|\bconsequen|\bdelay|\bvulnerab", re.I),
    "recommendation_action": re.compile(r"\brecommend|\bshould\b|\baction|\bimplement|\bimprove|\bestablish|\bstrengthen", re.I),
    "agency_response_dissent": re.compile(r"\bagency comments|\bconcurred|\bdisagreed|\bpartially concurred|\bdid not agree|\bresponded", re.I),
    "data_or_scope_limitation": re.compile(r"\blimitation|\bunreliable|\bincomplete|\bdata quality|\bscope and methodology|\bdifficult to project|\buncertain", re.I),
}


def process_vcsum(raw_dir: Path, out_jsonl: Path) -> dict[str, Any]:
    ctx_by_id: dict[str, dict[str, Any]] = {}
    for row in _iter_jsonl(raw_dir / "overall_context.txt"):
        ctx_by_id[str(row["id"])] = row

    hl_by_id: dict[str, dict[str, Any]] = {}
    for row in _iter_jsonl(raw_dir / "overall_highlights.txt"):
        hl_by_id[str(row["id"])] = row

    rows: list[dict[str, Any]] = []
    long_stats: dict[str, list[float]] = {
        "src_chars": [], "sum_chars": [], "compression": [], "turns": [],
        "sentences": [], "agenda_segments": [], "highlight_ratio": [],
    }
    short_stats: dict[str, list[float]] = {
        "src_chars": [], "sum_chars": [], "compression": [], "turns": [],
        "unique_speakers": [], "highlight_ratio": [],
    }
    zh_move_hits = Counter()
    long_examples: list[dict[str, Any]] = []
    short_examples: list[dict[str, Any]] = []
    asr_noise_hits = 0

    for split in ("train", "dev", "test"):
        for row in _iter_jsonl(raw_dir / f"long_{split}.txt"):
            mid = str(row["id"])
            summary = str(row.get("summary") or "").strip()
            eos_index = list(row.get("eos_index") or [])
            ctx_row = ctx_by_id.get(mid, {})
            turns, sent_cnt = _flatten_vcsum_context(ctx_row.get("context", []))
            src_chars = sum(len(t) for t in turns)
            sum_chars = len(summary)
            hl_row = hl_by_id.get(mid, {})
            hl_tot, hl_pos = _count_vcsum_highlights(hl_row.get("highlights", []))
            hl_ratio = (hl_pos / hl_tot) if hl_tot else 0.0
            comp = (sum_chars / src_chars) if src_chars else 0.0

            long_stats["src_chars"].append(src_chars)
            long_stats["sum_chars"].append(sum_chars)
            long_stats["compression"].append(comp)
            long_stats["turns"].append(len(turns))
            long_stats["sentences"].append(sent_cnt)
            long_stats["agenda_segments"].append(len(eos_index))
            long_stats["highlight_ratio"].append(hl_ratio)

            for mname, pat in ZH_MOVE_PATTERNS.items():
                if pat.search(summary):
                    zh_move_hits[mname] += 1
            if re.search(r"okok|嗯嗯|啊啊|哈哈|呃|那个那个|去亏阿联", "".join(turns[:5]) + summary, re.I):
                asr_noise_hits += 1

            rec = {
                "schema_version": SCHEMA_VERSION,
                "case_id": f"vcsum-long-{split}-{mid}",
                "dataset": "vcsum",
                "task_granularity": "meeting_overall",
                "split": split,
                "language": "zh",
                "license": "MIT",
                "source_group_id": f"vcsum-av-{row.get('av_num')}",
                "query": "总结整场中文会议的核心议题、观点与结论",
                "reference_answer": summary,
                "agenda_boundaries": eos_index,
                "metrics": {
                    "source_chars": src_chars,
                    "summary_chars": sum_chars,
                    "compression_ratio": round(comp, 4),
                    "turn_count": len(turns),
                    "sentence_count": sent_cnt,
                    "highlight_ratio": round(hl_ratio, 4),
                },
                "source_preview": " / ".join(turns[:3])[:400],
            }
            rows.append(rec)
            if split == "dev" and len(long_examples) < 4:
                long_examples.append({
                    "case_id": rec["case_id"],
                    "agenda_segments": len(eos_index),
                    "src_chars": src_chars,
                    "sum_chars": sum_chars,
                    "summary_excerpt": summary[:280],
                })

        for row in _iter_jsonl(raw_dir / f"short_{split}.txt"):
            sid = str(row["id"])
            agenda = str(row.get("agenda") or "").strip()
            discussion = str(row.get("discussion") or "").strip()
            turns, sent_cnt = _flatten_vcsum_context(row.get("context", []))
            speakers = row.get("speaker") or []
            uniq_spk = len(set(speakers)) if isinstance(speakers, list) else 0
            src_chars = sum(len(t) for t in turns)
            sum_chars = len(discussion)
            hl_tot, hl_pos = _count_vcsum_highlights(row.get("highlights", []))
            hl_ratio = (hl_pos / hl_tot) if hl_tot else 0.0
            comp = (sum_chars / src_chars) if src_chars else 0.0

            short_stats["src_chars"].append(src_chars)
            short_stats["sum_chars"].append(sum_chars)
            short_stats["compression"].append(comp)
            short_stats["turns"].append(len(turns))
            short_stats["unique_speakers"].append(uniq_spk)
            short_stats["highlight_ratio"].append(hl_ratio)

            rec = {
                "schema_version": SCHEMA_VERSION,
                "case_id": f"vcsum-short-{split}-{sid}",
                "dataset": "vcsum",
                "task_granularity": "agenda_segment",
                "split": split,
                "language": "zh",
                "license": "MIT",
                "source_group_id": f"vcsum-av-{row.get('av_num')}",
                "agenda_title": agenda,
                "query": f"围绕议题「{agenda}」提炼讨论要点与结论",
                "reference_answer": discussion,
                "metrics": {
                    "source_chars": src_chars,
                    "summary_chars": sum_chars,
                    "compression_ratio": round(comp, 4),
                    "turn_count": len(turns),
                    "sentence_count": sent_cnt,
                    "unique_speakers": uniq_spk,
                    "highlight_ratio": round(hl_ratio, 4),
                },
                "source_preview": " / ".join(turns[:2])[:320],
            }
            rows.append(rec)
            if split == "dev" and len(short_examples) < 5:
                short_examples.append({
                    "case_id": rec["case_id"],
                    "agenda": agenda,
                    "unique_speakers": uniq_spk,
                    "discussion_excerpt": discussion[:220],
                })

    _write_jsonl(out_jsonl, rows)
    n_long = len(long_stats["src_chars"])
    return {
        "dataset": "vcsum",
        "license": "MIT",
        "language": "zh",
        "total_cases": len(rows),
        "long_meeting_cases": n_long,
        "short_agenda_cases": len(short_stats["src_chars"]),
        "long_stats": {k: _safe_quantiles(v) for k, v in long_stats.items()},
        "short_stats": {k: _safe_quantiles(v) for k, v in short_stats.items()},
        "zh_summary_move_rates": {
            k: round(zh_move_hits[k] / max(1, n_long), 3) for k in ZH_MOVE_PATTERNS
        },
        "asr_oral_noise_rate_long": round(asr_noise_hits / max(1, n_long), 3),
        "sample_long_cases": long_examples,
        "sample_short_cases": short_examples,
    }


def _infer_qmsum_domain(meeting: dict[str, Any]) -> str:
    speakers = " ".join(str(t.get("speaker") or "") for t in (meeting.get("meeting_transcripts") or [])[:40])
    if any(k in speakers for k in ("Project Manager", "Marketing", "Industrial Designer", "User Interface")):
        return "product_ami"
    if any(k in speakers for k in ("Grad", "Professor", "PhD", "Postdoc", "Undergrad")):
        return "academic_icsi"
    return "committee_parliament"


def process_qmsum(raw_dir: Path, out_jsonl: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    domain_counts = Counter()
    query_type_counts = Counter()
    span_counts_list: list[int] = []
    span_coverage_ratios: list[float] = []
    discontinuous_count = 0
    total_specific = 0
    total_general = 0
    meeting_count = 0
    src_words_list: list[int] = []
    ans_words_list: list[int] = []
    en_query_cat_hits = Counter()
    sample_specific: list[dict[str, Any]] = []

    for split in ("train", "val", "test"):
        for m_idx, mtg in enumerate(_iter_jsonl(raw_dir / f"{split}.jsonl")):
            meeting_count += 1
            domain = _infer_qmsum_domain(mtg)
            domain_counts[domain] += 1
            transcripts = mtg.get("meeting_transcripts") or []
            n_turns = len(transcripts)
            src_words = sum(len(str(t.get("content") or "").split()) for t in transcripts)
            src_words_list.append(src_words)
            group_id = f"qmsum-{split}-m{m_idx:03d}"

            for q_idx, q in enumerate(mtg.get("general_query_list") or []):
                total_general += 1
                query_type_counts["general"] += 1
                qtext = str(q.get("query") or "").strip()
                ans = str(q.get("answer") or "").strip()
                ans_w = len(ans.split())
                ans_words_list.append(ans_w)
                for cname, pat in EN_QUERY_PATTERNS.items():
                    if pat.search(qtext):
                        en_query_cat_hits[cname] += 1
                rows.append({
                    "schema_version": SCHEMA_VERSION,
                    "case_id": f"qmsum-{split}-m{m_idx:03d}-gen-{q_idx}",
                    "dataset": "qmsum",
                    "domain": domain,
                    "task_granularity": "general_query",
                    "split": split,
                    "language": "en",
                    "license": "MIT",
                    "source_group_id": group_id,
                    "query": qtext,
                    "reference_answer": ans,
                    "relevant_text_span": [],
                    "metrics": {
                        "meeting_turns": n_turns,
                        "source_words": src_words,
                        "answer_words": ans_w,
                        "span_count": 0,
                        "span_turn_ratio": 1.0,
                    },
                })

            for q_idx, q in enumerate(mtg.get("specific_query_list") or []):
                total_specific += 1
                query_type_counts["specific"] += 1
                qtext = str(q.get("query") or "").strip()
                ans = str(q.get("answer") or "").strip()
                spans = q.get("relevant_text_span") or []
                ans_w = len(ans.split())
                ans_words_list.append(ans_w)
                span_counts_list.append(len(spans))
                if len(spans) >= 2:
                    discontinuous_count += 1
                covered_turns = 0
                span_excerpts: list[str] = []
                for sp in spans:
                    if isinstance(sp, list) and len(sp) == 2:
                        try:
                            lo, hi = int(sp[0]), int(sp[1])
                            covered_turns += max(0, hi - lo + 1)
                            if not span_excerpts and 0 <= lo < n_turns:
                                t0 = transcripts[lo]
                                span_excerpts.append(f"{t0.get('speaker','')}: {str(t0.get('content',''))[:160]}")
                        except (TypeError, ValueError):
                            pass
                cov_ratio = min(1.0, covered_turns / max(1, n_turns))
                span_coverage_ratios.append(cov_ratio)
                for cname, pat in EN_QUERY_PATTERNS.items():
                    if pat.search(qtext):
                        en_query_cat_hits[cname] += 1

                rec = {
                    "schema_version": SCHEMA_VERSION,
                    "case_id": f"qmsum-{split}-m{m_idx:03d}-spec-{q_idx}",
                    "dataset": "qmsum",
                    "domain": domain,
                    "task_granularity": "specific_query",
                    "split": split,
                    "language": "en",
                    "license": "MIT",
                    "source_group_id": group_id,
                    "query": qtext,
                    "reference_answer": ans,
                    "relevant_text_span": spans,
                    "metrics": {
                        "meeting_turns": n_turns,
                        "source_words": src_words,
                        "answer_words": ans_w,
                        "span_count": len(spans),
                        "covered_turns": covered_turns,
                        "span_turn_ratio": round(cov_ratio, 4),
                    },
                    "span_preview": span_excerpts[:2],
                }
                rows.append(rec)
                if split == "val" and len(sample_specific) < 6 and (len(spans) >= 2 or len(sample_specific) < 3):
                    sample_specific.append({
                        "case_id": rec["case_id"],
                        "domain": domain,
                        "span_count": len(spans),
                        "span_turn_ratio": round(cov_ratio, 3),
                        "query": qtext,
                        "answer_excerpt": ans[:220],
                    })

    _write_jsonl(out_jsonl, rows)
    total_q = total_general + total_specific
    return {
        "dataset": "qmsum",
        "license": "MIT",
        "language": "en",
        "total_meetings": meeting_count,
        "total_cases": len(rows),
        "general_queries": total_general,
        "specific_queries": total_specific,
        "domain_distribution": dict(domain_counts),
        "discontinuous_multi_span_rate_specific": round(discontinuous_count / max(1, total_specific), 4),
        "specific_span_count_stats": _safe_quantiles(span_counts_list),
        "specific_span_turn_coverage_ratio_stats": _safe_quantiles(span_coverage_ratios),
        "meeting_source_words_stats": _safe_quantiles(src_words_list),
        "answer_words_stats": _safe_quantiles(ans_words_list),
        "query_category_rates": {
            k: round(en_query_cat_hits[k] / max(1, total_q), 3) for k in EN_QUERY_PATTERNS
        },
        "sample_specific_cases": sample_specific,
    }


def _walk_gov_questions(qnode: Any, depth: int = 1) -> tuple[list[dict[str, Any]], int]:
    """Recursively extract hierarchical question/answer nodes (incl. `child_questions`) from GovReport-QS."""
    out: list[dict[str, Any]] = []
    max_d = depth
    if isinstance(qnode, list):
        for item in qnode:
            sub, md = _walk_gov_questions(item, depth)
            out.extend(sub)
            max_d = max(max_d, md)
    elif isinstance(qnode, dict):
        qtext = qnode.get("question") or qnode.get("text") or qnode.get("q")
        ans = str(qnode.get("answer") or "").strip()
        children_raw = None
        for child_key in ("child_questions", "sub_questions", "subquestions", "children", "questions", "follow_up"):
            if child_key in qnode and qnode[child_key]:
                children_raw = qnode[child_key]
                break
        n_children = len(children_raw) if isinstance(children_raw, list) else 0
        if isinstance(qtext, str) and qtext.strip():
            out.append({
                "depth": depth,
                "question": qtext.strip(),
                "answer_words": len(ans.split()) if ans else 0,
                "child_count": n_children,
            })
        if children_raw:
            sub, md = _walk_gov_questions(children_raw, depth + 1)
            out.extend(sub)
            max_d = max(max_d, md)
    elif isinstance(qnode, str) and qnode.strip():
        out.append({"depth": depth, "question": qnode.strip(), "answer_words": 0, "child_count": 0})
    return out, max_d


def _extract_gov_summary_text(rec: dict[str, Any]) -> tuple[str, list[str]]:
    """Extract executive summary across both CRS (`summary`) and GAO (`highlight` structured sections)."""
    sum_paras = [str(p).strip() for p in (rec.get("summary") or []) if str(p).strip()]
    if sum_paras:
        return "\n".join(sum_paras), []
    hl = rec.get("highlight") or []
    parts: list[str] = []
    titles: list[str] = []
    if isinstance(hl, list):
        for sec in hl:
            if isinstance(sec, dict):
                st = str(sec.get("section_title") or "").strip()
                if st:
                    titles.append(st)
                    parts.append(f"[{st}]")
                for p in sec.get("paragraphs") or []:
                    ps = str(p).strip()
                    if ps:
                        parts.append(ps)
    return "\n".join(parts), titles


def _count_gov_report_words_and_sections(sec: Any) -> tuple[int, int]:
    words = 0
    secs = 0
    if isinstance(sec, dict):
        secs += 1
        for p in sec.get("paragraphs") or []:
            words += len(str(p).split())
        for sub in sec.get("subsections") or []:
            w, s = _count_gov_report_words_and_sections(sub)
            words += w
            secs += s
    elif isinstance(sec, list):
        for item in sec:
            w, s = _count_gov_report_words_and_sections(item)
            words += w
            secs += s
    return words, secs


def process_gov_report_qs(raw_dir: Path, out_jsonl: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    agency_counts = Counter()
    doc_words_list: list[int] = []
    sum_words_list: list[int] = []
    sec_counts_list: list[int] = []
    hier_q_counts: list[int] = []
    hier_max_depths: list[int] = []
    aligned_sec_counts: list[int] = []
    q_cat_hits = Counter()
    gao_marker_hits = Counter()
    total_questions = 0
    gao_highlight_titles = Counter()
    depth_distribution = Counter()
    sample_cases: list[dict[str, Any]] = []

    for split in ("train", "valid", "test"):
        for rec in _iter_jsonl(raw_dir / f"{split}.jsonl"):
            doc_id = str(rec.get("id") or "")
            agency = "GAO" if doc_id.upper().startswith("GAO") else ("CRS" if doc_id.upper().startswith("CRS") else "OTHER")
            agency_counts[agency] += 1
            title = str(rec.get("title") or "").strip()
            sum_text, hl_titles = _extract_gov_summary_text(rec)
            for ht in hl_titles:
                gao_highlight_titles[ht] += 1
            sum_w = len(sum_text.split())
            report_body = rec.get("reports") if rec.get("reports") is not None else rec.get("report")
            doc_w, n_secs = _count_gov_report_words_and_sections(report_body)
            doc_words_list.append(doc_w)
            sum_words_list.append(sum_w)
            sec_counts_list.append(n_secs)

            for mname, pat in GAO_AUDIT_MARKERS.items():
                if pat.search(sum_text):
                    gao_marker_hits[mname] += 1

            hier = rec.get("annotated_hierarchies") or []
            extracted_qs: list[dict[str, Any]] = []
            max_depth_doc = 0
            aligned_total = 0
            for h in hier:
                if not isinstance(h, dict):
                    continue
                qs, md = _walk_gov_questions(h.get("questions"), 1)
                if qs:
                    max_depth_doc = max(max_depth_doc, md)
                aligned = h.get("aligned_sections") or []
                aligned_total += len(aligned) if isinstance(aligned, list) else 0
                for qitem in qs:
                    total_questions += 1
                    depth_distribution[str(qitem["depth"])] += 1
                    for cname, pat in EN_QUERY_PATTERNS.items():
                        if pat.search(qitem["question"]):
                            q_cat_hits[cname] += 1
                    extracted_qs.append({
                        "depth": qitem["depth"],
                        "question": qitem["question"],
                        "answer_words": qitem["answer_words"],
                        "child_count": qitem["child_count"],
                        "paragraph_index": h.get("paragraph_index"),
                    })

            hier_q_counts.append(len(extracted_qs))
            hier_max_depths.append(max_depth_doc)
            aligned_sec_counts.append(aligned_total)

            norm = {
                "schema_version": SCHEMA_VERSION,
                "case_id": f"govreportqs-{split}-{doc_id}",
                "dataset": "gov_report_qs",
                "agency": agency,
                "task_granularity": "hierarchical_report_qa",
                "split": split,
                "language": "en",
                "license": "CC-BY-4.0",
                "source_group_id": f"govreport-{doc_id}",
                "title": title,
                "released_date": rec.get("released_date"),
                "highlight_sections": hl_titles,
                "hierarchical_questions": extracted_qs,
                "reference_answer": sum_text,
                "metrics": {
                    "source_words": doc_w,
                    "summary_words": sum_w,
                    "compression_ratio": round(sum_w / max(1, doc_w), 4),
                    "section_count": n_secs,
                    "question_count": len(extracted_qs),
                    "max_question_depth": max_depth_doc,
                    "aligned_section_links": aligned_total,
                },
            }
            rows.append(norm)
            if split == "valid" and len(sample_cases) < 6 and extracted_qs:
                sample_cases.append({
                    "case_id": norm["case_id"],
                    "agency": agency,
                    "title": title,
                    "highlight_sections": hl_titles,
                    "question_count": len(extracted_qs),
                    "max_depth": max_depth_doc,
                    "sample_questions": extracted_qs[:6],
                    "summary_excerpt": sum_text[:280],
                })

    _write_jsonl(out_jsonl, rows)
    n_docs = len(rows)
    return {
        "dataset": "gov_report_qs",
        "license": "CC-BY-4.0",
        "language": "en",
        "total_cases": n_docs,
        "total_hierarchical_questions": total_questions,
        "question_depth_distribution": dict(depth_distribution),
        "agency_distribution": dict(agency_counts),
        "gao_top_highlight_sections": dict(gao_highlight_titles.most_common(10)),
        "source_words_stats": _safe_quantiles(doc_words_list),
        "summary_words_stats": _safe_quantiles(sum_words_list),
        "section_count_stats": _safe_quantiles(sec_counts_list),
        "questions_per_doc_stats": _safe_quantiles(hier_q_counts),
        "max_question_depth_stats": _safe_quantiles(hier_max_depths),
        "aligned_section_links_stats": _safe_quantiles(aligned_sec_counts),
        "question_category_rates": {
            k: round(q_cat_hits[k] / max(1, total_questions), 3) for k in EN_QUERY_PATTERNS
        },
        "gao_audit_element_rates": {
            k: round(gao_marker_hits[k] / max(1, n_docs), 3) for k in GAO_AUDIT_MARKERS
        },
        "sample_valid_cases": sample_cases,
    }


def run_stage1_etl(work_dir: Path, *, force_download: bool = False) -> dict[str, Any]:
    raw_root = work_dir / "raw"
    norm_root = work_dir / "normalized"
    norm_root.mkdir(parents=True, exist_ok=True)

    tasks: list[tuple[str, str, str, Path]] = []
    for key, spec in SOURCES.items():
        ds_dir = raw_root / key
        for fname, url in spec["files"].items():
            tasks.append((key, fname, url, ds_dir / fname))

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [(k, fn, url, pool.submit(download_file, url, dest, force=force_download)) for k, fn, url, dest in tasks]
        by_ds: dict[str, list[dict[str, Any]]] = {k: [] for k in SOURCES}
        for k, fn, url, fut in futs:
            dest = fut.result()
            by_ds[k].append({
                "file": fn,
                "url": url,
                "bytes": dest.stat().st_size,
                "sha256": sha256_file(dest),
            })

    downloaded: dict[str, dict[str, Any]] = {}
    for key, spec in SOURCES.items():
        downloaded[key] = {
            "name": spec["name"],
            "language": spec["language"],
            "license": spec["license"],
            "repo_url": spec["repo_url"],
            "files": by_ds[key],
        }

    vcsum_eda = process_vcsum(raw_root / "vcsum", norm_root / "vcsum_stage1.jsonl")
    qmsum_eda = process_qmsum(raw_root / "qmsum", norm_root / "qmsum_stage1.jsonl")
    gov_eda = process_gov_report_qs(raw_root / "gov_report_qs", norm_root / "govreport_qs_stage1.jsonl")

    eda_report = {
        "schema_version": "htr.stage1-eda.v1",
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "datasets": {
            "vcsum": vcsum_eda,
            "qmsum": qmsum_eda,
            "gov_report_qs": gov_eda,
        },
    }
    eda_path = norm_root / "stage1_eda_report.json"
    eda_path.write_text(json.dumps(eda_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    norm_files = []
    for p in sorted(norm_root.glob("*")):
        if p.is_file() and p.name != "stage1_manifest.json":
            norm_files.append({
                "file": p.name,
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            })

    manifest = {
        "schema_version": "htr.stage1-manifest.v1",
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy_attestation": "public_open_license_datasets_only_zero_corporate_data",
        "sources": downloaded,
        "normalized_artifacts": norm_files,
        "summary_counts": {
            "vcsum_cases": vcsum_eda["total_cases"],
            "qmsum_cases": qmsum_eda["total_cases"],
            "gov_report_qs_cases": gov_eda["total_cases"],
            "total_cases": vcsum_eda["total_cases"] + qmsum_eda["total_cases"] + gov_eda["total_cases"],
        },
    }
    manifest_path = norm_root / "stage1_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"manifest": manifest, "eda": eda_report, "normalized_dir": str(norm_root)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir", type=Path, required=True, help="Out-of-repo staging directory for raw + normalized artifacts")
    p.add_argument("--force-download", action="store_true")
    args = p.parse_args(argv)
    res = run_stage1_etl(args.work_dir, force_download=args.force_download)
    print(json.dumps({
        "ok": True,
        "normalized_dir": res["normalized_dir"],
        "summary_counts": res["manifest"]["summary_counts"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
