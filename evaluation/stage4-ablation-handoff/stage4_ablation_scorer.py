#!/usr/bin/env python3
"""Stage 4 Controlled 3-Arm Knowledge Ablation Handoff Pack Builder & Blind Scorer (Pure Stdlib).

Strictly honors `AGENTS.md` (2026-10-26):
- Never invokes LLMs or subagents autonomously for bulk multi-case runs.
- Freezes 15 stratified bilingual (10 ZH + 5 EN) reporting tasks, pre-computes exact 3-arm
  knowledge packs (`Arm-0` Tier-0 only / `Arm-1` BM25 Pack / `Arm-2` Vertex Semantic+Synergy Pack)
  with cryptographic SHA-256 bindings, generates per-case blind prompts and scoring templates,
  and provides a deterministic offline scorer (`score`) computing:
    * Hard-gate pass rates (7D quality vector Q_f..Q_visual)
    * Paired Arm-2 vs Arm-1 vs Arm-0 quality deltas & paired t-test / power check
    * Downstream Routing Regret & Davidson win/tie/loss tallies
    * Token-efficiency delta (Delta Q / 1k chars)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
SHARED_SCRIPTS = PROJECT_ROOT / "skill-src" / "shared" / "scripts"
ARCHIVE_SCRIPTS = PROJECT_ROOT / "archive" / "ml-experiments" / "scripts"
for _p in (ARCHIVE_SCRIPTS, SHARED_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from facet_router import FacetRouter  # noqa: E402
from knowledge_pack import KnowledgeIndex  # noqa: E402
from quality_calibration import QUALITY_DIMS, evaluate_pareto_quality  # noqa: E402

SCHEMA_VERSION = "htr.stage4-ablation-handoff.v1"

STRATIFIED_15_CASES: list[dict[str, Any]] = [
    {"case_id": "S4-ZH-01", "language": "zh", "domain_group": "finance_budget", "query": "年度IT预算超支18%差异归因与追加320万元额度审批汇报", "audience": "CFO + ITVP", "goal": "approval"},
    {"case_id": "S4-ZH-02", "language": "zh", "domain_group": "procurement", "query": "核心ERP实施商单一来源采购例外申请与风险兜底评审", "audience": "采购委员会 + 审计", "goal": "approval"},
    {"case_id": "S4-ZH-03", "language": "zh", "domain_group": "project_delay", "query": "新车型焊装产线数字化项目延期4周卡点升级与重基线决策", "audience": "执行副总裁", "goal": "escalation"},
    {"case_id": "S4-ZH-04", "language": "zh", "domain_group": "governance_raci", "query": "企业AI算力配额1000点封顶分级审批流程与飞书申请单落地汇报", "audience": "治理委员会", "goal": "approval"},
    {"case_id": "S4-ZH-05", "language": "zh", "domain_group": "audit_compliance", "query": "内审发现三项数据权限控制缺陷的整改计划与闭环验收回应", "audience": "审计委员会 + CISO", "goal": "disclosure"},
    {"case_id": "S4-ZH-06", "language": "zh", "domain_group": "build_vs_buy", "query": "质量追溯平台自建、外购与现有系统复用三方案ROI与TCO比选", "audience": "架构评审会 + 财务", "goal": "compare"},
    {"case_id": "S4-ZH-07", "language": "zh", "domain_group": "kpi_variance", "query": "Q3华东工厂冲压良率下降2.3个百分点根因诊断与改善收益追踪", "audience": "制造总监", "goal": "diagnose"},
    {"case_id": "S4-ZH-08", "language": "zh", "domain_group": "crisis_bcp", "query": "核心物流WMS系统突发中断3小时事故复盘与业务连续性加固方案", "audience": "运营班子", "goal": "retrospective"},
    {"case_id": "S4-ZH-09", "language": "zh", "domain_group": "pilot_scale", "query": "视觉质检AI试点PoC成果评估与向五家工厂规模化推广投资申请", "audience": "投资委员会", "goal": "approval"},
    {"case_id": "S4-ZH-10", "language": "zh", "domain_group": "org_alignment", "query": "研发与供应链跨部门接口RACI权责重划及周度例会同步机制宣贯", "audience": "跨部门总监", "goal": "alignment"},
    {"case_id": "S4-EN-01", "language": "en", "domain_group": "finance_budget", "query": "Annual CAPEX budget overrun root cause diagnosis and supplemental funding approval for CFO", "audience": "CFO & Board Finance Committee", "goal": "approval"},
    {"case_id": "S4-EN-02", "language": "en", "domain_group": "audit_compliance", "query": "External oversight audit response on cloud data governance gaps, agency dissent, and remediation timeline", "audience": "Audit Committee", "goal": "disclosure"},
    {"case_id": "S4-EN-03", "language": "en", "domain_group": "project_delay", "query": "ERP cutover readiness review, critical path vendor blocker escalation, and revised go-live baseline", "audience": "Steering Committee", "goal": "escalation"},
    {"case_id": "S4-EN-04", "language": "en", "domain_group": "build_vs_buy", "query": "Enterprise data platform build vs buy vs hybrid reuse architectural and TCO tradeoff comparison", "audience": "CTO & Procurement VP", "goal": "compare"},
    {"case_id": "S4-EN-05", "language": "en", "domain_group": "pilot_scale", "query": "GenAI service desk pilot post-launch value audit and multi-region scaling investment decision", "audience": "EXCOM", "goal": "approval"},
]


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_handoff_pack(out_dir: Path, *, budget_chars: int = 24000, max_items: int = 6) -> dict[str, Any]:
    """Generate frozen 15-case 3-arm ablation pack, prompts, and empty blind evaluation sheet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    prompts_dir = out_dir / "prompts"
    outputs_dir = out_dir / "outputs"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    kidx = KnowledgeIndex(scope="all")
    router = FacetRouter(use_priors=True)

    frozen_cases: list[dict[str, Any]] = []
    blind_sheet_rows: list[dict[str, Any]] = []

    for c in STRATIFIED_15_CASES:
        route = router.classify(c["query"], context={"audience": c["audience"], "goal": c["goal"]})
        arm0 = kidx.pack(c["query"], budget_chars=budget_chars, max_items=0, include_bodies=False, use_priors=False)
        arm1 = kidx.pack(c["query"], budget_chars=budget_chars, max_items=max_items, include_bodies=False, use_priors=False)
        arm2 = kidx.pack(c["query"], budget_chars=budget_chars, max_items=max_items, include_bodies=False, use_priors=True)

        rec = {
            **c,
            "facet_routing": {
                "scope": route["scope"],
                "routing_status": route["routing_status"],
                "active_facet_ids": route["active_facet_ids"],
                "selected_scenarios": [s["id"] for s in route["selected_scenarios"]],
            },
            "arms": {
                "arm0_tier0_only": {
                    "loaded_ids": arm0["loaded_ids"],
                    "loaded_chars": arm0["metrics"]["loaded_chars"],
                    "coverage_score": arm0["metrics"]["coverage_score"],
                },
                "arm1_bm25_pack": {
                    "loaded_ids": arm1["loaded_ids"],
                    "loaded_chars": arm1["metrics"]["loaded_chars"],
                    "coverage_score": arm1["metrics"]["coverage_score"],
                },
                "arm2_vertex_semantic_synergy_pack": {
                    "loaded_ids": arm2["loaded_ids"],
                    "loaded_chars": arm2["metrics"]["loaded_chars"],
                    "coverage_score": arm2["metrics"]["coverage_score"],
                    "priors_loaded": arm2["prior_status"]["priors_loaded"],
                    "empirical_advisories": arm2["empirical_advisories"],
                },
            },
            "arm1_vs_arm2_diff_ids": sorted(set(arm2["loaded_ids"]) - set(arm1["loaded_ids"])),
        }
        frozen_cases.append(rec)

        # Write clean per-case user-execution prompt file
        prompt_md = (
            f"# {c['case_id']} — {c['domain_group']} ({c['language'].upper()})\n\n"
            f"- **汇报任务**：{c['query']}\n"
            f"- **目标受众**：{c['audience']} | **沟通意图**：{c['goal']}\n"
            f"- **AKR-01 五维路由**：`{route['routing_status']}` · 因子 `{', '.join(route['active_facet_ids'])}` · 别名 `{', '.join(s['id'] for s in route['selected_scenarios'])}`\n\n"
            f"## 三臂受控加载清单（固定预算 `{budget_chars}` chars）\n"
            f"- **Arm-0（仅 Tier-0 必选核）**：`{', '.join(arm0['loaded_ids'])}` ({arm0['metrics']['loaded_chars']:,d} chars)\n"
            f"- **Arm-1（纯 BM25 打包）**：`{', '.join(arm1['loaded_ids'])}` ({arm1['metrics']['loaded_chars']:,d} chars)\n"
            f"- **Arm-2（Vertex 多语言因子+协同打包）**：`{', '.join(arm2['loaded_ids'])}` ({arm2['metrics']['loaded_chars']:,d} chars)\n\n"
            f"## 执行指令（请用户按三路干净上下文运行，结果输出至 `outputs/{c['case_id']}/arm{{0,1,2}}.md`）\n"
            f"1. 分别仅加载对应 Arm 的知识文件（调用 `knowledge_pack.py pack --query \"{c['query']}\" --no-priors` 得 Arm-1，默认开启先验得 Arm-2）。\n"
            f"2. 生成该汇报的完整《汇报方案.md》，严格遵守 `references/report-standard.md`。\n"
            f"3. 交由独立盲审评审员按 7 维质量向量 (`Q_f, Q_coverage, Q_logic, Q_audience, Q_style, Q_concise, Q_visual`) 与三路成对偏好 (`arm2_better | tie | arm1_better | both_fail`) 填报 `blind_scores_template.json`。\n"
        )
        (prompts_dir / f"{c['case_id']}.md").write_text(prompt_md, encoding="utf-8")

        blind_sheet_rows.append({
            "case_id": c["case_id"],
            "language": c["language"],
            "arm0": {"scores": {d: None for d in QUALITY_DIMS}, "hard_gate_failures": []},
            "arm1": {"scores": {d: None for d in QUALITY_DIMS}, "hard_gate_failures": []},
            "arm2": {"scores": {d: None for d in QUALITY_DIMS}, "hard_gate_failures": []},
            "blind_pref_arm2_vs_arm1": None,
            "blind_pref_arm1_vs_arm0": None,
            "reviewer_ref": None,
            "notes": "",
        })

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "execution_policy": "user_run_per_AGENTS_20261026_zero_autonomous_bulk_llm",
        "budget_chars": budget_chars,
        "max_items": max_items,
        "case_count": len(frozen_cases),
        "zh_cases": sum(1 for c in frozen_cases if c["language"] == "zh"),
        "en_cases": sum(1 for c in frozen_cases if c["language"] == "en"),
        "arm2_priors_sha256": router.prior_status.get("payload_sha256"),
        "cases": frozen_cases,
    }
    manifest["pack_sha256"] = canonical_sha256(manifest)
    (out_dir / "ablation_tasks.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "blind_scores_template.json").write_text(
        json.dumps(
            {
                "schema_version": "htr.stage4-blind-scores.v1",
                "score_scale": "ten",
                "entries": blind_sheet_rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest


# Two-sided 95% Student-t critical values for df = 1..30 (exact standard table)
_T95_CRIT: dict[int, float] = {
    1: 12.7062, 2: 4.3027, 3: 3.1824, 4: 2.7764, 5: 2.5706,
    6: 2.4469, 7: 2.3646, 8: 2.3060, 9: 2.2622, 10: 2.2281,
    11: 2.2010, 12: 2.1788, 13: 2.1604, 14: 2.1448, 15: 2.1314,
    16: 2.1199, 17: 2.1098, 18: 2.1009, 19: 2.0930, 20: 2.0860,
    21: 2.0796, 22: 2.0739, 23: 2.0687, 24: 2.0639, 25: 2.0595,
    26: 2.0555, 27: 2.0518, 28: 2.0484, 29: 2.0452, 30: 2.0423,
}


def _paired_summary(xs: list[float]) -> dict[str, float | None]:
    n = len(xs)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "t_stat": None, "ci95_low": None, "ci95_high": None}
    m = sum(xs) / n
    if n < 2:
        return {"n": n, "mean": round(m, 5), "sd": None, "t_stat": None, "ci95_low": None, "ci95_high": None}
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    sd = math.sqrt(var)
    se = sd / math.sqrt(n)
    t_stat = (m / se) if se > 1e-12 else 0.0
    t_crit = _T95_CRIT.get(n - 1, 1.9600)
    margin = t_crit * se
    return {
        "n": n,
        "mean": round(m, 5),
        "sd": round(sd, 5),
        "t_stat": round(t_stat, 4),
        "ci95_low": round(m - margin, 4),
        "ci95_high": round(m + margin, 4),
    }


def score_blind_results(
    tasks_path: Path,
    scores_path: Path,
    *,
    score_scale: str | None = None,
    allow_incomplete: bool = False,
) -> dict[str, Any]:
    """Deterministically score completed blind evaluation results across Arm-0 / Arm-1 / Arm-2.

    Strict input contract (Audit 2026-12-11 P0/P1 remediation):
      - Rejects duplicate case_id, unknown case_id, non-finite (NaN/Inf), missing dimensions,
        and out-of-scale scores.
      - Normalizes scores explicitly via `score_scale` ('ten' [0,10] or 'unit' [0,1]) before
        applying [0,1] non-compensatory hard-gate floors (`Q_f>=0.90, Q_coverage>=0.70, Q_visual>=0.65`).
      - Separates all-case means from gate-passed-only means, reports missing cases explicitly,
        and excludes zero-delta-char pairs from per-case efficiency ratios while reporting aggregate ratio.
    """
    tasks_data = json.loads(tasks_path.read_text(encoding="utf-8"))
    scores_data = json.loads(scores_path.read_text(encoding="utf-8"))
    task_map = {c["case_id"]: c for c in tasks_data.get("cases", [])}

    entries = scores_data.get("entries")
    if not isinstance(entries, list):
        raise ValueError("scores JSON must contain a list under 'entries'")

    resolved_scale = score_scale or scores_data.get("score_scale")
    if resolved_scale is None:
        # Infer safely ONLY if all numeric scores lie strictly within [0, 1]; if any score > 1.0,
        # require explicit score_scale='ten' so 0-10 scores can NEVER silently bypass [0,1] gates.
        max_seen = 0.0
        for row in entries:
            for a in ("arm0", "arm1", "arm2"):
                sc = (row.get(a) or {}).get("scores") or {}
                for v in sc.values():
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
                        max_seen = max(max_seen, float(v))
        if max_seen > 1.0:
            raise ValueError(
                f"Detected scores up to {max_seen} (>1.0) without declared score_scale. "
                "Specify score_scale='ten' explicitly so [0,10] scores are normalized before [0,1] hard gates."
            )
        resolved_scale = "unit"
    if resolved_scale not in ("unit", "ten"):
        raise ValueError(f"unsupported score_scale={resolved_scale!r}; expected 'unit' or 'ten'")
    scale_max = 10.0 if resolved_scale == "ten" else 1.0

    arm_pass = {"arm0": 0, "arm1": 0, "arm2": 0}
    arm_pass_by_lang: dict[str, dict[str, int]] = {
        "zh": {"arm0": 0, "arm1": 0, "arm2": 0, "n": 0},
        "en": {"arm0": 0, "arm1": 0, "arm2": 0, "n": 0},
    }
    arm_means_all: dict[str, list[float]] = {"arm0": [], "arm1": [], "arm2": []}
    arm_means_passed: dict[str, list[float]] = {"arm0": [], "arm1": [], "arm2": []}
    arm_eff_nonzero: dict[str, list[float]] = {"arm1": [], "arm2": []}
    arm_zero_delta_cases: dict[str, list[str]] = {"arm1": [], "arm2": []}
    arm_total_dq: dict[str, float] = {"arm1": 0.0, "arm2": 0.0}
    arm_total_dkchars: dict[str, float] = {"arm1": 0.0, "arm2": 0.0}
    paired_2v1: list[float] = []
    paired_1v0: list[float] = []
    paired_2v0: list[float] = []
    pref_2v1 = {"arm2_better": 0, "tie": 0, "arm1_better": 0, "both_fail": 0}
    pref_2v0 = {"arm2_better": 0, "tie": 0, "arm0_better": 0, "both_fail": 0}
    seen_ids: set[str] = set()
    scored_ids: set[str] = set()
    scored_count = 0

    for row in entries:
        cid = row.get("case_id")
        if cid not in task_map:
            raise ValueError(f"unknown case_id in scores: {cid!r}")
        if cid in seen_ids:
            raise ValueError(f"duplicate case_id in scores: {cid!r}")
        seen_ids.add(cid)

        # Validate completeness, finiteness, and scale bounds for all 3 arms x 7 dims
        arm_raw_vals: dict[str, dict[str, float]] = {}
        for a in ("arm0", "arm1", "arm2"):
            arm_obj = row.get(a)
            if not isinstance(arm_obj, dict) or not isinstance(arm_obj.get("scores"), dict):
                raise ValueError(f"{cid}.{a} missing 'scores' object")
            sc = arm_obj["scores"]
            if all(sc.get(d) is None for d in QUALITY_DIMS):
                if allow_incomplete:
                    arm_raw_vals = {}
                    break
                raise ValueError(f"{cid}.{a} has empty null scores (set allow_incomplete=True to skip)")
            parsed_sc: dict[str, float] = {}
            for d in QUALITY_DIMS:
                v = sc.get(d)
                if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
                    raise ValueError(f"{cid}.{a}.{d} missing or non-numeric: {v!r}")
                fv = float(v)
                if not math.isfinite(fv):
                    raise ValueError(f"{cid}.{a}.{d} is non-finite: {v!r}")
                if fv < 0.0 or fv > scale_max:
                    raise ValueError(f"{cid}.{a}.{d}={fv} out of declared '{resolved_scale}' bounds [0, {scale_max}]")
                parsed_sc[d] = fv
            arm_raw_vals[a] = parsed_sc
        if not arm_raw_vals:
            continue

        scored_count += 1
        scored_ids.add(cid)
        lang = str(task_map[cid].get("language") or "zh").lower()
        if lang in arm_pass_by_lang:
            arm_pass_by_lang[lang]["n"] += 1

        cands = [
            {"id": a, "scores": arm_raw_vals[a], "hard_gate_failures": row[a].get("hard_gate_failures", [])}
            for a in ("arm0", "arm1", "arm2")
        ]
        pareto = evaluate_pareto_quality(cands, score_scale=resolved_scale)
        feas = set(pareto["feasible_ids"])
        vals: dict[str, float] = {}
        for a in ("arm0", "arm1", "arm2"):
            vals[a] = sum(arm_raw_vals[a][d] for d in QUALITY_DIMS) / len(QUALITY_DIMS)
            arm_means_all[a].append(vals[a])
            if a in feas:
                arm_pass[a] += 1
                if lang in arm_pass_by_lang:
                    arm_pass_by_lang[lang][a] += 1
                arm_means_passed[a].append(vals[a])

        paired_2v1.append(vals["arm2"] - vals["arm1"])
        paired_1v0.append(vals["arm1"] - vals["arm0"])
        paired_2v0.append(vals["arm2"] - vals["arm0"])

        # Token/char efficiency: explicitly separate zero-delta-char cases (undefined per-case ratio)
        c0 = task_map[cid]["arms"]["arm0_tier0_only"]["loaded_chars"]
        c1 = task_map[cid]["arms"]["arm1_bm25_pack"]["loaded_chars"]
        c2 = task_map[cid]["arms"]["arm2_vertex_semantic_synergy_pack"]["loaded_chars"]
        for arm_key, c_arm in (("arm1", c1), ("arm2", c2)):
            dq = vals[arm_key] - vals["arm0"]
            dk = (c_arm - c0) / 1000.0
            arm_total_dq[arm_key] += dq
            arm_total_dkchars[arm_key] += max(0.0, dk)
            if dk <= 1e-9:
                arm_zero_delta_cases[arm_key].append(cid)
            else:
                arm_eff_nonzero[arm_key].append(dq / dk)

        p21 = str(row.get("blind_pref_arm2_vs_arm1") or "").strip().lower()
        if p21 in pref_2v1:
            pref_2v1[p21] += 1
        p20 = str(row.get("blind_pref_arm2_vs_arm0") or "").strip().lower()
        if p20 in pref_2v0:
            pref_2v0[p20] += 1

    missing_ids = sorted(set(task_map.keys()) - scored_ids)

    def _mean(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 5) if xs else None

    return {
        "schema_version": "htr.stage4-ablation-score-report.v2",
        "score_scale": resolved_scale,
        "scored_cases": scored_count,
        "total_cases": len(task_map),
        "missing_case_ids": missing_ids,
        "missing_rate": round(len(missing_ids) / max(1, len(task_map)), 4),
        "hard_gate_pass_count": arm_pass,
        "hard_gate_pass_rate": {
            a: round(arm_pass[a] / max(1, scored_count), 4) if scored_count else None
            for a in ("arm0", "arm1", "arm2")
        },
        "hard_gate_pass_by_language": arm_pass_by_lang,
        "mean_7d_quality": {a: _mean(arm_means_all[a]) for a in ("arm0", "arm1", "arm2")},
        "mean_7d_quality_gate_passed_only": {a: _mean(arm_means_passed[a]) for a in ("arm0", "arm1", "arm2")},
        "paired_delta_arm2_minus_arm1": _paired_summary(paired_2v1),
        "paired_delta_arm1_minus_arm0": _paired_summary(paired_1v0),
        "paired_delta_arm2_minus_arm0": _paired_summary(paired_2v0),
        "efficiency_gain_per_1k_chars_nonzero_cases": {
            "arm1": {"n": len(arm_eff_nonzero["arm1"]), "mean": _mean(arm_eff_nonzero["arm1"]), "excluded_zero_delta_cases": arm_zero_delta_cases["arm1"]},
            "arm2": {"n": len(arm_eff_nonzero["arm2"]), "mean": _mean(arm_eff_nonzero["arm2"]), "excluded_zero_delta_cases": arm_zero_delta_cases["arm2"]},
        },
        "efficiency_gain_aggregate_ratio": {
            a: round(arm_total_dq[a] / arm_total_dkchars[a], 5) if arm_total_dkchars[a] > 1e-9 else None
            for a in ("arm1", "arm2")
        },
        "blind_preference_arm2_vs_arm1": pref_2v1,
        "blind_preference_arm2_vs_arm0": pref_2v0,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="Generate frozen 15-case 3-arm ablation handoff pack")
    b.add_argument("--out-dir", type=Path, default=SCRIPT_DIR)
    b.add_argument("--budget-chars", type=int, default=24000)

    s = sub.add_parser("score", help="Score completed user-run blind evaluation results")
    s.add_argument("--tasks", type=Path, required=True)
    s.add_argument("--scores", type=Path, required=True)
    s.add_argument("--score-scale", choices=("unit", "ten"), default=None)
    s.add_argument("--allow-incomplete", action="store_true")
    s.add_argument("--out", type=Path, default=None)

    args = p.parse_args(argv)
    if args.cmd == "build":
        res = build_handoff_pack(args.out_dir, budget_chars=args.budget_chars)
        print(json.dumps({
            "built": True,
            "case_count": res["case_count"],
            "zh_cases": res["zh_cases"],
            "en_cases": res["en_cases"],
            "pack_sha256": res["pack_sha256"],
            "arm2_priors_sha256": res["arm2_priors_sha256"],
        }, ensure_ascii=False, indent=2))
    elif args.cmd == "score":
        rep = score_blind_results(
            args.tasks,
            args.scores,
            score_scale=args.score_scale,
            allow_incomplete=args.allow_incomplete,
        )
        text = json.dumps(rep, ensure_ascii=False, indent=2) + "\n"
        if args.out is not None:
            args.out.write_text(text, encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
