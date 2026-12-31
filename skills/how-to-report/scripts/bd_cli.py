#!/usr/bin/env python3
"""Unified, Zero-Jargon Business Discovery Front-Door CLI (`bd_cli.py` · Wave 1).

Consolidates BD initialization, 4-Iron-Law deterministic validation, on-demand lens search,
and seamless `bd-brief.json -> storyline.json + 《汇报方案.md》` compilation into ONE simple CLI.

Enforces the 4 BD Iron Laws deterministically:
  1. Quantification First: qualitative claims/pains must declare measurable criteria or an open_fork unknown.
  2. Fact-grounded Reasoning (L1-L4): unverified L3 weak sources cannot be promoted to confirmed facts.
  3. Contextual Delta: captures department/enterprise local rules without overriding compliance red lines.
  4. High-Leverage Inquiry: max 3 user questions per round, every question must state its `decision_flip`
     (what changes if A vs B), plus Mode PM non-engineering boundary & Track A/B economic hygiene.

Pure Python 3.10+ stdlib.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from argument_graph import (  # noqa: E402
    VALID_REPORT_TYPES,
    VALID_TRUST_TIERS,
    render_report_plan_md,
    validate_argument_graph,
)

BD_BRIEF_SCHEMA = "htr.bd-brief.v1"
MAX_QUESTIONS_PER_ROUND = 3

# Mode PM hard guardrail: forbid engineering implementation drift (architecture/DDL/API/dev-days)
_PM_ENG_DRIFT_RE = re.compile(
    r"(?:表结构|DDL|MySQL|PostgreSQL|Redis|Kafka|Kubernetes|K8s|微服务拆分|接口协议|REST\s*API|GraphQL|"
    r"人天估算|开发人天|研发工期|RICE\s*打分|WSJF\s*打分|前端框架|React|Vue|分库分表)",
    re.IGNORECASE,
)
# Track A / Track B economic hygiene advisories
_HOURS_AS_CASH_RE = re.compile(r"(?:节省|释放|减少)[\u4e00-\u9fff\d\.\s]{0,12}(?:工时|小时).{0,16}(?:直接)?(?:等价于|等于|折合现金|净省现金)")
_REV_AS_PROFIT_RE = re.compile(r"(?:新增|带来)[\u4e00-\u9fff\d\.\s]{0,10}(?:收入|营收).{0,12}(?:等于|即|就是)(?:净利润|边际利润)")
_QUANT_SIGNAL_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:%|‰|pp|万|亿|千|元|点|人|席|台|家|天|小时|h|月|年|次|单|倍|M|K|B)")
_PLACEHOLDER_MARKERS = (
    "inputs/example.csv",
    "写清本次需要帮助受众",
    "写清当前基线事实与约束条件",
    "写清带口径、分母与观察期的量化事实",
    "写清本页核心判断句",
    "听众看完基线后最先追问什么",
)


def init_brief(
    *,
    mode: str = "report",
    report_type: str = "explain",
    topic: str = "专题业务诊断与汇报",
    audience: str = "管理层",
    project_id: str = "bd-case",
) -> dict[str, Any]:
    """Return a clean, editable `bd-brief.json` starter."""
    m = "pm" if str(mode).strip().lower() == "pm" else "report"
    rt = str(report_type).strip().lower()
    if rt not in VALID_REPORT_TYPES:
        rt = "decision" if m == "pm" else "explain"
    return {
        "schema": BD_BRIEF_SCHEMA,
        "project_id": project_id,
        "mode": m,
        "report_type": rt,
        "topic": topic,
        "audience": audience,
        "objective": "写清本次需要帮助受众形成的核心认知、判断或决策边界（不含研发技术实现）",
        "role_boundary": "",
        "governance_vetoes": [],
        "discourse_profile": "",
        "glossary": [],
        "economic_track": "internal_efficiency" if m == "pm" else "none",
        "sources": [
            {"id": "src-1", "path": "inputs/example.csv", "trust_tier": "L1", "verified_by_user": True, "note": "系统导出原始台账"},
        ],
        "core_contradiction": {
            "situation": "写清当前基线事实与约束条件",
            "complication": "写清已发生的变化、缺口或冲突",
            "tension": "写清两难矛盾（为什么不能简单一刀切或维持现状）",
        },
        "known_facts": [
            {"id": "F1", "statement": "写清带口径、分母与观察期的量化事实", "source_id": "src-1", "trust_tier": "L1"},
        ],
        "contextual_deltas": [],
        "stakeholder_conflicts": [],
        "open_forks": [],
        "questions_for_user": [],
        "audience_objections": [
            {"id": "Q1", "question": "听众看完基线后最先追问什么？", "severity": "blocking", "answered_by_page_id": "p2-strategy"},
        ],
        "proposed_pages": [
            {
                "id": "p1-baseline",
                "role": "summary",
                "section": "main",
                "title": "现状基线与核心矛盾",
                "claim": "写清本页核心判断句（含关键量化对比）",
                "evidence_summary": "列出本页依赖的已核事实编号与口径",
                "raises_question": "面对上述矛盾，具体机制与应对策略如何设计？",
                "visual_hint": "kpi_strip",
                "source": "来源：src-1",
            },
            {
                "id": "p2-strategy",
                "role": "argument",
                "section": "main",
                "title": "应对机制与实测效果",
                "claim": "写清机制如何化解矛盾及实测变化",
                "evidence_summary": "列出机制原理与实测数据",
                "answers_from_page_id": "p1-baseline",
                "answers_objection_ids": ["Q1"],
                "visual_hint": "chart.column",
                "source": "来源：src-1",
            },
        ],
    }


def check_brief(brief: dict[str, Any]) -> dict[str, Any]:
    """Deterministically enforce the 4 BD Iron Laws on a `bd-brief.json` payload."""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    if not isinstance(brief, dict):
        return {"valid": False, "errors": [{"code": "invalid_brief", "message": "brief must be a JSON object"}], "warnings": []}

    mode = str(brief.get("mode") or "report").strip().lower()
    if mode not in {"pm", "report"}:
        errors.append({"code": "invalid_mode", "message": f"mode must be 'pm' or 'report', got {mode!r}"})

    # Build source trust index
    sources = brief.get("sources") or []
    source_map: dict[str, dict[str, Any]] = {}
    for idx, s in enumerate(sources):
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or f"src-{idx + 1}")
        tier = str(s.get("trust_tier") or "L2").strip().upper()
        if tier not in VALID_TRUST_TIERS:
            errors.append({"code": "invalid_trust_tier", "source_id": sid, "message": f"source {sid} has invalid trust_tier {tier!r}"})
        source_map[sid] = {**s, "trust_tier": tier}

    # Iron Law 1 & 2: Fact-grounded L1-L4 + Quantification check
    facts = brief.get("known_facts") or []
    unquantified_facts: list[str] = []
    for idx, f in enumerate(facts):
        if not isinstance(f, dict):
            continue
        fid = str(f.get("id") or f"F{idx + 1}")
        stmt = str(f.get("statement") or "").strip()
        sid = str(f.get("source_id") or "").strip()
        ftier = str(f.get("trust_tier") or (source_map.get(sid, {}).get("trust_tier") if sid in source_map else "")).strip().upper()
        verified = bool(f.get("verified_by_user")) or bool(source_map.get(sid, {}).get("verified_by_user"))
        if ftier == "L3" and not verified:
            errors.append({
                "code": "l3_unverified_fact_promoted",
                "fact_id": fid,
                "message": f"事实 {fid} 仅来自未核验 L3 弱源（{sid or 'L3'}），严禁未经用户确认写入 known_facts；请移入 questions_for_user 或 open_forks。",
            })
        if stmt and not _QUANT_SIGNAL_RE.search(stmt) and not f.get("qualitative_only"):
            unquantified_facts.append(fid)
    if unquantified_facts and len(unquantified_facts) == len(facts) and facts:
        warnings.append({
            "code": "quantification_missing",
            "fact_ids": unquantified_facts,
            "message": f"known_facts {unquantified_facts} 全部缺少量化数字/口径/基线；请按「可量化吗？」铁律补充数字或将缺参登记至 open_forks。",
        })

    # Iron Law 4: Inquiry quality & max 3 questions per round
    questions = brief.get("questions_for_user") or []
    if not isinstance(questions, list):
        errors.append({"code": "invalid_questions_list", "message": "questions_for_user must be a list"})
        questions = []
    if len(questions) > MAX_QUESTIONS_PER_ROUND:
        errors.append({
            "code": "too_many_questions_per_round",
            "count": len(questions),
            "limit": MAX_QUESTIONS_PER_ROUND,
            "message": f"单轮向用户提问 {len(questions)} 个，超过硬上限 {MAX_QUESTIONS_PER_ROUND} 个；请剪掉不翻转结论的细节。",
        })
    for idx, q in enumerate(questions):
        if isinstance(q, str):
            errors.append({
                "code": "question_missing_decision_flip",
                "index": idx,
                "message": f"questions_for_user[{idx}] 必须为对象并写明 decision_flip（若答 A 与答 B 分别如何改变结论），禁止无翻转后果的审讯式发问。",
            })
            continue
        if not isinstance(q, dict):
            continue
        qtext = str(q.get("question") or "").strip()
        flip = str(q.get("decision_flip") or "").strip()
        if not qtext:
            errors.append({"code": "empty_question", "index": idx, "message": f"questions_for_user[{idx}] 缺少 question 文本"})
        if not flip or len(flip) < 4:
            errors.append({
                "code": "question_missing_decision_flip",
                "index": idx,
                "message": f"问题「{qtext[:24]}」缺少 decision_flip（未说明该回答如何翻转最终判断或剪掉下游支线）。",
            })

    # Open Forks structure
    open_forks = brief.get("open_forks") or []
    for idx, fk in enumerate(open_forks):
        if not isinstance(fk, dict):
            continue
        fid = str(fk.get("id") or f"fork-{idx + 1}")
        if not (str(fk.get("unknown_var") or fk.get("question") or "").strip()
                and str(fk.get("if_a") or "").strip() and str(fk.get("if_b") or "").strip()):
            warnings.append({
                "code": "incomplete_open_fork",
                "fork_id": fid,
                "message": f"open_forks[{fid}] 应写齐 unknown_var、if_a/then_a、if_b/then_b 与最小核实动作。",
            })

    # Mode PM hard guardrails: non-engineering drift + Track A/B economic hygiene
    all_text_blob = json.dumps(brief, ensure_ascii=False)
    placeholders = [m for m in _PLACEHOLDER_MARKERS if m in all_text_blob]
    if placeholders:
        errors.append({
            "code": "unfilled_template_placeholder",
            "hits": placeholders,
            "message": f"bd-brief.json 仍包含未替换的初始化占位词 {placeholders}；请填入真实业务事实、来源与论点。",
        })
    if mode == "pm":
        eng_hits = sorted(set(_PM_ENG_DRIFT_RE.findall(all_text_blob)))
        if eng_hits:
            errors.append({
                "code": "pm_engineering_scope_drift",
                "hits": eng_hits,
                "message": f"Mode PM 禁止越界研发技术实现/人天估算，检测到越界词：{eng_hits}。",
            })
        if _HOURS_AS_CASH_RE.search(all_text_blob):
            errors.append({
                "code": "track_a_hours_conflated_with_cash",
                "message": "内部降本增效（Track A）严禁把释放工时直接等同于现金节省；请说明是否触发编制/外包现金支出真实下降。",
            })
        if _REV_AS_PROFIT_RE.search(all_text_blob):
            errors.append({
                "code": "track_b_revenue_conflated_with_profit",
                "message": "外部商业变现（Track B）严禁把新增营收直接等同于边际利润；须扣除获客、交付与边际成本。",
            })

    # Validate downstream argument graph if proposed_pages are present
    arg_audit = None
    if brief.get("proposed_pages"):
        sl = brief_to_storyline(brief)
        arg_audit = validate_argument_graph(sl)
        for err in arg_audit.get("errors") or []:
            errors.append(err)
        for warn in arg_audit.get("warnings") or []:
            warnings.append(warn)

    # Peer Scenario Rhythm Check (HTR v1.2): warn if an abstract/single-demo page splits two parallel numbered scenarios
    _peer_re = re.compile(r"(?:场景|案例|专题|方向|路径)\s*[一二三四五六七八九十1-9]")
    main_pages = [p for p in (brief.get("proposed_pages") or []) if isinstance(p, dict) and str(p.get("section") or "main") != "backup"]
    for idx in range(1, len(main_pages) - 1):
        prev_t = str(main_pages[idx - 1].get("title") or "")
        cur_t = str(main_pages[idx].get("title") or "")
        next_t = str(main_pages[idx + 1].get("title") or "")
        if _peer_re.search(prev_t) and _peer_re.search(next_t) and not _peer_re.search(cur_t):
            warnings.append({
                "code": "peer_scenario_interruption",
                "page_id": main_pages[idx].get("id"),
                "message": f"同级场景节律提醒：页面「{cur_t[:28]}」夹插在两个并列场景页（{prev_t[:18]} / {next_t[:18]}）之间，易打断平行主线；建议下沉至 Backup 或并入所属场景。",
            })

    # Issue #5: Suggest reusing `advisory_readahead` (380 zh chars) for `explain` concept-teaching / worked-example / quiz decks
    _rtype_chk = str(brief.get("report_type") or "").strip().lower()
    _cprof_chk = str(brief.get("copy_profile") or brief.get("reading_mode") or "").strip().lower()
    if _rtype_chk == "explain" and _cprof_chk in {"", "executive_speech", "executive", "speech", "default"}:
        _teach_re = re.compile(
            r"(?:教学|培训|课程|第[一二三四五六七八九十0-9]+课|例题|演练|测验|随堂|自测|术语释义|首次出现.{0,6}(?:解释|释义)|"
            r"teaching|training|curriculum|worked\s+example|quiz|lesson\s+\d+)",
            re.IGNORECASE,
        )
        if _teach_re.search(all_text_blob):
            warnings.append({
                "code": "explain_teaching_copy_profile_hint",
                "suggested_copy_profile": "advisory_readahead",
                "message": "检测到 explain 概念教学/例题/测验或术语首现释义场景：默认 executive_speech (200字) 易迫使压缩成电报式缩略语，建议显式复用 copy_profile: 'advisory_readahead'（主片 ≤380 字 / Backup ≤440 字）。",
            })

    return {
        "schema": BD_BRIEF_SCHEMA,
        "valid": not errors,
        "mode": mode,
        "report_type": str(brief.get("report_type") or "explain"),
        "question_count": len(questions),
        "open_fork_count": len(open_forks),
        "contextual_delta_count": len(brief.get("contextual_deltas") or []),
        "stakeholder_conflict_count": len(brief.get("stakeholder_conflicts") or []),
        "argument_graph_valid": arg_audit["valid"] if arg_audit else None,
        "errors": errors,
        "warnings": warnings,
    }


def brief_to_storyline(brief: dict[str, Any]) -> dict[str, Any]:
    """Compile a validated `bd-brief.json` into an executable HTR `storyline.json`."""
    rt = str(brief.get("report_type") or ("decision" if brief.get("mode") == "pm" else "explain")).strip().lower()
    if rt not in VALID_REPORT_TYPES:
        rt = "explain"
    lang = str(brief.get("language") or "zh-CN").strip()
    is_en = lang.lower().startswith("en")
    pages_in = list(brief.get("proposed_pages") or [])
    has_cover = any(isinstance(p, dict) and str(p.get("role") or "").lower() == "cover" for p in pages_in)
    pages_out: list[dict[str, Any]] = []
    if not has_cover:
        if is_en:
            kicker_map = {
                "decision": "Decision Proposal",
                "advisory": "Strategic Advisory Briefing",
                "governance": "Governance & Mobilization Plan",
                "diagnosis": "Root-Cause Diagnosis",
            }
            default_kicker = kicker_map.get(rt, "Business Analysis & Briefing")
            default_title = "Executive Briefing"
            default_author = "Business Team"
        else:
            kicker_map = {
                "decision": "专项决策汇报",
                "advisory": "管理咨询与政策建言",
                "governance": "组织工作与治理方案",
                "diagnosis": "专项问题复盘诊断",
            }
            default_kicker = kicker_map.get(rt, "业务分析与专题汇报")
            default_title = "专题汇报"
            default_author = "业务团队"
        pages_out.append({
            "id": "cover",
            "role": "cover",
            "section": "main",
            "kicker": default_kicker,
            "title": str(brief.get("topic") or brief.get("project_id") or default_title),
            "topic": str(brief.get("objective") or "")[:48],
            "author": str(brief.get("owner") or default_author),
            "department": str(brief.get("department") or ""),
            "date": str(brief.get("date") or "2026-12"),
        })
    for idx, p in enumerate(pages_in, 1):
        if not isinstance(p, dict):
            continue
        p_copy = dict(p)
        p_copy.setdefault("id", f"p{idx}")
        p_copy.setdefault("role", "argument")
        p_copy.setdefault("section", "backup" if p_copy["role"] == "appendix" else "main")
        pages_out.append(p_copy)

    out_sl = {
        "storyline_version": "0.1",
        "project_id": str(brief.get("project_id") or "bd-handoff"),
        "language": lang,
        "title": str(brief.get("topic") or brief.get("project_id") or ("Executive Briefing" if is_en else "专题汇报")),
        "audience": str(brief.get("audience") or ("Executive Leadership" if is_en else "管理层")),
        "report_type": rt,
        "deck_kind": "decision" if rt == "decision" else ("advisory" if rt == "advisory" else "briefing"),
        "decision_goal": str(brief.get("objective") or ""),
        "palette_id": str(brief.get("palette_id") or "classic"),
        "core_contradiction": brief.get("core_contradiction") or {},
        "source_ledger": brief.get("sources") or [],
        "contextual_deltas": brief.get("contextual_deltas") or [],
        "stakeholder_conflicts": brief.get("stakeholder_conflicts") or [],
        "open_forks": brief.get("open_forks") or [],
        "audience_objections": brief.get("audience_objections") or [],
        "pages": pages_out,
    }
    if isinstance(brief.get("copy_profile") or brief.get("reading_mode"), str):
        out_sl["copy_profile"] = str(brief.get("copy_profile") or brief.get("reading_mode")).strip()
    if isinstance(brief.get("discourse_profile"), str) and brief["discourse_profile"].strip():
        out_sl["discourse_profile"] = brief["discourse_profile"].strip()
    if isinstance(brief.get("header_mode"), str) and brief["header_mode"].strip():
        out_sl["header_mode"] = brief["header_mode"].strip()
    if isinstance(brief.get("glossary"), (list, dict)) and brief["glossary"]:
        out_sl["glossary"] = brief["glossary"]
    role_boundary = str(brief.get("role_boundary") or "").strip()
    gov_vetoes = [str(v).strip() for v in (brief.get("governance_vetoes") or []) if str(v).strip()]
    if role_boundary:
        out_sl["role_boundary"] = role_boundary
    if gov_vetoes:
        out_sl["governance_vetoes"] = gov_vetoes
    cg = dict(brief["compliance_guardrails"]) if isinstance(brief.get("compliance_guardrails"), dict) else {}
    if role_boundary or gov_vetoes:
        b_rules = [str(x).strip() for x in (cg.get("boundary_rules") or []) if str(x).strip()]
        if role_boundary and role_boundary not in b_rules:
            b_rules.append(f"职责边界：{role_boundary}")
        for gv in gov_vetoes:
            entry = f"治理禁忌：{gv}"
            if entry not in b_rules and gv not in b_rules:
                b_rules.append(entry)
        cg["boundary_rules"] = b_rules
    if cg:
        out_sl["compliance_guardrails"] = cg
    return out_sl


def _run_lens_search(query: str, budget: int, *, with_bodies: bool = False) -> dict[str, Any]:
    """Thin wrapper over knowledge_pack.py (`KnowledgeIndex`) for on-demand 1-2 lens lookup."""
    try:
        import knowledge_pack as kp  # type: ignore
        idx = kp.KnowledgeIndex(scope="bd")
        packed = idx.pack(
            query,
            budget_chars=max(budget, 12000),
            max_items=2,
            mandatory_ids=[],
            include_bodies=with_bodies,
            reserve_visual_slot=False,
        )
        return {
            "query": query,
            "scope": "bd",
            "loaded_ids": packed.get("loaded_ids") or [],
            "documents": [
                {
                    "id": d.get("id"),
                    "title": d.get("title"),
                    "path": d.get("path"),
                    "tier": d.get("tier"),
                    "chars": d.get("chars"),
                    **({"text": d.get("text")} if with_bodies and d.get("text") else {}),
                }
                for d in (packed.get("documents") or [])
            ],
            "cold_theory_hints": (packed.get("escape_hatch") or {}).get("relevant_cold_theory_hints") or [],
            "metrics": packed.get("metrics") or {},
        }
    except Exception as exc:
        return {"query": query, "status": "unavailable", "note": str(exc)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Unified Business Discovery CLI (init -> check -> to-storyline -> lens)."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Create a starter bd-brief.json")
    p_init.add_argument("--output", required=True)
    p_init.add_argument("--mode", choices=["pm", "report"], default="report")
    p_init.add_argument("--report-type", default="explain")
    p_init.add_argument("--topic", default="专题业务诊断与汇报")
    p_init.add_argument("--audience", default="管理层")
    p_init.add_argument("--project-id", default="bd-case")

    p_chk = sub.add_parser("check", help="Validate bd-brief.json against the 4 BD Iron Laws & Argument Graph")
    p_chk.add_argument("--input", required=True)

    p_sl = sub.add_parser("to-storyline", help="Compile bd-brief.json -> storyline.json (+ optional 《汇报方案.md》)")
    p_sl.add_argument("--input", required=True)
    p_sl.add_argument("--output", required=True)
    p_sl.add_argument("--plan-md", default=None, help="Optional path to also write 《汇报方案.md》")

    p_cmp = sub.add_parser("compile", help="[Primary 1-Shot] Validate bd-brief.json + compile storyline.json + write 《汇报方案.md》 in one call")
    p_cmp.add_argument("--input", required=True)
    p_cmp.add_argument("--storyline", default="storyline.json", help="Output storyline.json path (default: storyline.json)")
    p_cmp.add_argument("--plan-md", default="汇报方案.md", help="Output Markdown proposal path (default: 汇报方案.md)")

    sub.add_parser("schema", help="[Primary 1-Shot] Print compact copy-pasteable bd-brief.json skeleton (no need for init + read)")

    p_lens = sub.add_parser("lens", help="Retrieve 1-2 targeted discipline lenses on demand")
    p_lens.add_argument("--query", required=True)
    p_lens.add_argument("--budget", type=int, default=8000)
    p_lens.add_argument("--with-bodies", action="store_true", help="Include full Markdown bodies of matched lenses")

    p_man = sub.add_parser("mandate", help="Append/inspect living compliance guardrails in mandate.json (shared by doctor & report-audit)")
    p_man.add_argument("--file", default="mandate.json", help="Target mandate.json path (default: mandate.json)")
    p_man.add_argument("--add-forbidden", action="append", default=[], help="Forbidden term(s) to block across body/SVG/notes")
    p_man.add_argument("--add-exempt", action="append", default=[], help="Exempt context phrase(s)")
    p_man.add_argument("--add-boundary", action="append", default=[], help="Responsibility/scope boundary rule(s)")
    p_man.add_argument("--role-boundary", default="", help="Explicit presenter/team role authority boundary (e.g. exploration & awareness only)")
    p_man.add_argument("--add-veto", action="append", default=[], help="Upstream department/compliance governance veto(es)")
    p_man.add_argument("--add-mandate", action="append", default=[], help="Objective audience mandate(s) (e.g. '30%% trend + 70%% practical')")
    p_man.add_argument("--copy-profile", default="", help="Optional copy_profile (executive_speech|advisory_readahead|playbook_manual)")

    args = ap.parse_args(argv)
    if args.cmd == "init":
        brief = init_brief(
            mode=args.mode,
            report_type=args.report_type,
            topic=args.topic,
            audience=args.audience,
            project_id=args.project_id,
        )
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"valid": True, "output": str(out), "mode": brief["mode"]}, ensure_ascii=False))
        return 0

    def _load_brief_or_err(path_str: str) -> dict[str, Any] | None:
        p = Path(path_str)
        if not p.is_file():
            print(json.dumps({
                "valid": False,
                "error": "file_not_found",
                "path": path_str,
                "fix_hint": f"Write `{path_str}` FIRST using the inline skeleton in SKILL.md §5 (or `bd_cli.py schema`), then re-run this command.",
            }, ensure_ascii=False, indent=2))
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            print(json.dumps({
                "valid": False,
                "error": f"invalid_json: {exc}",
                "path": path_str,
                "fix_hint": f"Fix JSON syntax in `{path_str}` and re-run.",
            }, ensure_ascii=False, indent=2))
            return None

    if args.cmd == "check":
        brief = _load_brief_or_err(args.input)
        if brief is None:
            return 1
        res = check_brief(brief)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1

    if args.cmd == "schema":
        print(json.dumps({
            "valid": True,
            "usage": "Write bd-brief.json following skeleton below, then run ONE command: `bd_cli.py compile --input bd-brief.json --plan-md Report_Proposal.md`",
            "valid_report_types": sorted(VALID_REPORT_TYPES),
            "valid_trust_tiers": sorted(VALID_TRUST_TIERS),
            "skeleton": init_brief(mode="report", report_type="proposal", topic="<Topic>", audience="<Audience>", project_id="<slug>"),
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd in {"to-storyline", "compile"}:
        brief = _load_brief_or_err(args.input)
        if brief is None:
            return 1
        chk = check_brief(brief)
        if not chk["valid"]:
            print(json.dumps({"valid": False, "error": "bd-brief failed check", "check": chk}, ensure_ascii=False, indent=2))
            return 1
        sl = brief_to_storyline(brief)
        out_path_str = args.output if args.cmd == "to-storyline" else args.storyline
        out = Path(out_path_str)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(sl, ensure_ascii=False, indent=2), encoding="utf-8")
        plan_written = None
        if args.plan_md:
            plan_path = Path(args.plan_md)
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            plan_path.write_text(render_report_plan_md(sl), encoding="utf-8")
            plan_written = str(plan_path)
        print(json.dumps({
            "valid": True,
            "checked": True,
            "storyline": str(out),
            "plan_md": plan_written,
            "page_count": len(sl["pages"]),
            "warnings": chk["warnings"],
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "lens":
        res = _run_lens_search(args.query, args.budget, with_bodies=args.with_bodies)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "mandate":
        m_path = Path(args.file)
        data: dict[str, Any] = {}
        if m_path.is_file():
            try:
                loaded = json.loads(m_path.read_text(encoding="utf-8-sig"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, ValueError):
                data = {}
        data.setdefault("schema", "htr.mandate.v1")

        def _append_unique(key: str, items: list[str]) -> None:
            cur = [str(x).strip() for x in (data.get(key) or []) if str(x).strip()]
            for item in items:
                for seg in str(item).split(","):
                    s = seg.strip()
                    if s and s not in cur:
                        cur.append(s)
            data[key] = cur

        _append_unique("forbidden_terms", args.add_forbidden)
        _append_unique("exempt_contexts", args.add_exempt)
        _append_unique("boundary_rules", args.add_boundary)
        _append_unique("governance_vetoes", args.add_veto)
        if str(args.role_boundary or "").strip():
            data["role_boundary"] = str(args.role_boundary).strip()
            _append_unique("boundary_rules", [f"职责边界：{data['role_boundary']}"])
        for gv in data.get("governance_vetoes") or []:
            _append_unique("boundary_rules", [f"治理禁忌：{gv}"])
        _append_unique("audience_mandates", args.add_mandate)
        if str(args.copy_profile or "").strip():
            data["copy_profile"] = str(args.copy_profile).strip()
        m_path.parent.mkdir(parents=True, exist_ok=True)
        m_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"valid": True, "mandate_file": str(m_path), **data}, ensure_ascii=False, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
