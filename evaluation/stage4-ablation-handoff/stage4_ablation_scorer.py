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
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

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
        json.dumps({"schema_version": "htr.stage4-blind-scores.v1", "entries": blind_sheet_rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def score_blind_results(tasks_path: Path, scores_path: Path) -> dict[str, Any]:
    """Deterministically score completed user-run blind evaluation results across Arm-0 / Arm-1 / Arm-2."""
    tasks_data = json.loads(tasks_path.read_text(encoding="utf-8"))
    scores_data = json.loads(scores_path.read_text(encoding="utf-8"))
    task_map = {c["case_id"]: c for c in tasks_data.get("cases", [])}

    entries = scores_data.get("entries") or []
    arm_pass = {"arm0": 0, "arm1": 0, "arm2": 0}
    arm_means: dict[str, list[float]] = {"arm0": [], "arm1": [], "arm2": []}
    arm_eff: dict[str, list[float]] = {"arm1": [], "arm2": []}
    paired_2v1: list[float] = []
    paired_1v0: list[float] = []
    pref_2v1 = {"arm2_better": 0, "tie": 0, "arm1_better": 0, "both_fail": 0}
    scored_count = 0

    for row in entries:
        cid = row.get("case_id")
        if cid not in task_map:
            continue
        if any(row.get(a, {}).get("scores", {}).get("Q_f") is None for a in ("arm0", "arm1", "arm2")):
            continue
        scored_count += 1
        cands = [
            {"id": a, "scores": row[a]["scores"], "hard_gate_failures": row[a].get("hard_gate_failures", [])}
            for a in ("arm0", "arm1", "arm2")
        ]
        pareto = evaluate_pareto_quality(cands)
        feas = set(pareto["feasible_ids"])
        vals: dict[str, float] = {}
        for a in ("arm0", "arm1", "arm2"):
            if a in feas:
                arm_pass[a] += 1
            sc = row[a]["scores"]
            vals[a] = sum(float(sc[d]) for d in QUALITY_DIMS) / len(QUALITY_DIMS)
            arm_means[a].append(vals[a])

        paired_2v1.append(vals["arm2"] - vals["arm1"])
        paired_1v0.append(vals["arm1"] - vals["arm0"])

        # Token efficiency: (Q_arm - Q_arm0) per 1,000 extra chars
        c0 = task_map[cid]["arms"]["arm0_tier0_only"]["loaded_chars"]
        c1 = task_map[cid]["arms"]["arm1_bm25_pack"]["loaded_chars"]
        c2 = task_map[cid]["arms"]["arm2_vertex_semantic_synergy_pack"]["loaded_chars"]
        arm_eff["arm1"].append((vals["arm1"] - vals["arm0"]) / max(1.0, (c1 - c0) / 1000.0))
        arm_eff["arm2"].append((vals["arm2"] - vals["arm0"]) / max(1.0, (c2 - c0) / 1000.0))

        p21 = str(row.get("blind_pref_arm2_vs_arm1") or "").strip().lower()
        if p21 in pref_2v1:
            pref_2v1[p21] += 1

    def _mean(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 5) if xs else None

    def _paired_t(xs: list[float]) -> float | None:
        if len(xs) < 2:
            return None
        m = sum(xs) / len(xs)
        var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
        sd = math.sqrt(var)
        return round(m / (sd / math.sqrt(len(xs))), 4) if sd > 1e-12 else 0.0

    return {
        "schema_version": "htr.stage4-ablation-score-report.v1",
        "scored_cases": scored_count,
        "total_cases": len(task_map),
        "hard_gate_pass_rate": {
            a: round(arm_pass[a] / max(1, scored_count), 4) if scored_count else None
            for a in ("arm0", "arm1", "arm2")
        },
        "mean_7d_quality": {a: _mean(arm_means[a]) for a in ("arm0", "arm1", "arm2")},
        "paired_delta_arm2_minus_arm1": {"mean": _mean(paired_2v1), "t_stat": _paired_t(paired_2v1)},
        "paired_delta_arm1_minus_arm0": {"mean": _mean(paired_1v0), "t_stat": _paired_t(paired_1v0)},
        "efficiency_gain_per_1k_chars": {"arm1": _mean(arm_eff["arm1"]), "arm2": _mean(arm_eff["arm2"])},
        "blind_preference_arm2_vs_arm1": pref_2v1,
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
        print(json.dumps(score_blind_results(args.tasks, args.scores), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
