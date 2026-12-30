#!/usr/bin/env python3
"""Inter-Slide Argument Graph, Audience Objection-to-Page Binding & Report Plan Renderer.

Shared across Business Discovery (BD), How-to-Report (HTR), and Report Audit (Wave 1).
Pure Python 3.10+ stdlib. Zero ML/probabilistic dependencies.

Core invariants:
  1. Explicit `report_type` (`decision | explain | proposal | diagnosis | governance`) prevents
     forced fake decision asks on non-decision decks while enforcing decision closure on decision decks.
  2. Cross-slide reasoning continuity: `raises_question` on any non-final main slide must be
     answered by a subsequent slide (`answers_from_page_id` or `answers_objection_ids`), and
     every `blocking` audience objection must map to an existing page (`main` or `backup`).
  3. Honesty & trust boundary: unresolved `open_forks` and unverified `L3` sources are surfaced
     explicitly rather than hidden or silently upgraded into certainty.
  4. Deterministically compiles a structured `storyline.json` into a clean, written-argumentative
     `《汇报方案.md》` (adhering to report-standard.md: no first-person/audience-addressing slop).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ARGUMENT_GRAPH_VERSION = "1.0"

VALID_REPORT_TYPES = frozenset({
    "decision",
    "explain",
    "proposal",
    "diagnosis",
    "governance",
    "advisory",
})

VALID_TRUST_TIERS = frozenset({"L1", "L2", "L3", "L4"})
VALID_SOURCE_KINDS = frozenset({"internal_fact", "external_benchmark", "policy_mandate"})
VALID_OBJECTION_SEVERITIES = frozenset({"blocking", "important", "followup"})
NON_CONTENT_ROLES = frozenset({"cover", "ending", "toc", "chapter", "divider"})


def _norm_report_type(storyline: dict[str, Any]) -> str:
    raw = str(storyline.get("report_type") or storyline.get("deck_kind") or "decision").strip().lower()
    mapping = {
        "approval": "decision",
        "decision": "decision",
        "explain_and_proposal": "explain",
        "explain": "explain",
        "progress": "explain",
        "status": "explain",
        "proposal": "proposal",
        "contingency": "proposal",
        "diagnosis": "diagnosis",
        "postmortem": "diagnosis",
        "review": "diagnosis",
        "governance": "governance",
        "party": "governance",
        "advisory": "advisory",
        "consulting": "advisory",
        "policy": "advisory",
        "transformation": "advisory",
        "strategy": "advisory",
    }
    return mapping.get(raw, "decision")


def _page_section(page: dict[str, Any]) -> str:
    raw = str(page.get("section") or "").strip().lower()
    if raw in {"backup", "appendix"}:
        return "backup"
    if raw == "main":
        return "main"
    role = str(page.get("role") or "argument").strip().lower()
    return "backup" if role == "appendix" else "main"


def validate_argument_graph(storyline: dict[str, Any]) -> dict[str, Any]:
    """Validate inter-slide argument continuity, audience objection coverage, and trust boundaries.

    Designed to be 100% backwards-compatible: storylines that do not opt into Wave 1 fields
    (`audience_objections`, `core_contradiction`, `open_forks`, `raises_question`) still validate
    cleanly with `active=False` and zero spurious blockers.
    """
    if not isinstance(storyline, dict):
        return {"valid": False, "active": False, "errors": ["storyline must be an object"], "warnings": []}

    pages = [p for p in (storyline.get("pages") or []) if isinstance(p, dict)]
    content_pages = [
        p for p in pages
        if str(p.get("role") or "argument").strip().lower() not in NON_CONTENT_ROLES
    ]
    main_pages = [p for p in content_pages if _page_section(p) == "main"]
    backup_pages = [p for p in content_pages if _page_section(p) == "backup"]
    page_order = {str(p.get("id") or f"idx-{i}"): i for i, p in enumerate(content_pages)}
    page_by_id = {str(p.get("id") or f"idx-{i}"): p for i, p in enumerate(content_pages)}

    report_type = _norm_report_type(storyline)
    contradiction = storyline.get("core_contradiction")
    objections = storyline.get("audience_objections")
    open_forks = storyline.get("open_forks")
    source_ledger = storyline.get("source_ledger") or storyline.get("sources")

    has_page_links = any(
        bool(p.get("raises_question") or p.get("answers_from_page_id") or p.get("answers_objection_ids") or p.get("toulmin"))
        for p in content_pages
    )
    active = bool(
        isinstance(contradiction, dict)
        or isinstance(objections, list)
        or isinstance(open_forks, list)
        or has_page_links
        or storyline.get("report_type")
    )

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    # 1. Core contradiction SCQA check (when declared)
    if isinstance(contradiction, dict):
        missing_scqa = [k for k in ("situation", "complication", "tension") if not str(contradiction.get(k) or "").strip()]
        if missing_scqa:
            warnings.append({
                "code": "incomplete_core_contradiction",
                "page_id": "_deck",
                "message": f"core_contradiction 缺少字段 {missing_scqa}（建议补齐现状 situation、变化/冲突 complication 与核心张力 tension）。",
            })

    # 2. Audience objections -> page binding check
    objection_ids: set[str] = set()
    covered_objections: set[str] = set()
    page_claimed_objections: dict[str, set[str]] = {}
    for p in content_pages:
        pid = str(p.get("id") or "")
        for oid in (p.get("answers_objection_ids") or []):
            oid_s = str(oid).strip()
            if oid_s:
                page_claimed_objections.setdefault(oid_s, set()).add(pid)

    if isinstance(objections, list):
        for idx, obj in enumerate(objections):
            if not isinstance(obj, dict):
                errors.append({"code": "invalid_objection_entry", "page_id": "_deck", "message": f"audience_objections[{idx}] 必须为对象"})
                continue
            oid = str(obj.get("id") or f"obj-{idx + 1}").strip()
            objection_ids.add(oid)
            q = str(obj.get("question") or "").strip()
            sev = str(obj.get("severity") or "important").strip().lower()
            if sev not in VALID_OBJECTION_SEVERITIES:
                sev = "important"
            ans_pid = str(obj.get("answered_by_page_id") or "").strip()
            if not q:
                warnings.append({"code": "empty_objection_question", "page_id": "_deck", "message": f"audience_objections[{oid}] 缺少具体追问内容"})
            bound_pids = set(page_claimed_objections.get(oid, set()))
            if ans_pid:
                if ans_pid not in page_by_id:
                    errors.append({
                        "code": "objection_target_page_missing",
                        "page_id": ans_pid,
                        "objection_id": oid,
                        "message": f"听众追问 {oid}（「{q[:28]}」）指向的页 ID {ans_pid!r} 不存在于内容页中。",
                    })
                else:
                    bound_pids.add(ans_pid)
            if bound_pids:
                covered_objections.add(oid)
                if sev == "blocking" and all(_page_section(page_by_id[bp]) == "backup" for bp in bound_pids if bp in page_by_id):
                    warnings.append({
                        "code": "blocking_objection_only_in_backup",
                        "page_id": sorted(bound_pids)[0],
                        "objection_id": oid,
                        "message": f"阻断级听众追问 {oid}（「{q[:28]}」）仅放在 Backup 页，主片听众可能当场打断质疑；建议在主片正面回应。",
                    })
            else:
                entry = {
                    "code": "unanswered_blocking_objection" if sev == "blocking" else "unanswered_audience_objection",
                    "page_id": "_deck",
                    "objection_id": oid,
                    "message": f"预判的{'阻断级' if sev == 'blocking' else ''}听众追问 {oid}（「{q[:32]}」）未绑定到任何回应页面（main 或 backup）。",
                }
                if sev == "blocking":
                    errors.append(entry)
                else:
                    warnings.append(entry)

    # Check page-level answers_objection_ids references exist when objections list is declared
    if isinstance(objections, list):
        for oid_s, pids in page_claimed_objections.items():
            if oid_s not in objection_ids:
                warnings.append({
                    "code": "unknown_objection_id_reference",
                    "page_id": sorted(pids)[0],
                    "objection_id": oid_s,
                    "message": f"页面引用了未在 audience_objections 中声明的追问 ID {oid_s!r}。",
                })

    # 3. Inter-slide question -> answer continuity chain
    answered_from: dict[str, list[str]] = {}
    for p in content_pages:
        pid = str(p.get("id") or "")
        src_pid = str(p.get("answers_from_page_id") or "").strip()
        if src_pid:
            if src_pid not in page_by_id:
                errors.append({
                    "code": "dangling_answer_source_page",
                    "page_id": pid,
                    "message": f"页面 {pid} 声明回答来自 {src_pid!r} 的追问，但该前置页不存在。",
                })
            elif page_order[src_pid] >= page_order[pid]:
                errors.append({
                    "code": "backward_inter_slide_answer",
                    "page_id": pid,
                    "message": f"跨页逻辑逆序：页面 {pid} 声称回答位于其后（或自身）的页面 {src_pid} 抛出的问题。",
                })
            else:
                answered_from.setdefault(src_pid, []).append(pid)

    last_main_id = str(main_pages[-1].get("id") or "") if main_pages else ""
    for p in main_pages:
        pid = str(p.get("id") or "")
        rq = str(p.get("raises_question") or "").strip()
        if rq and pid != last_main_id and pid not in answered_from:
            warnings.append({
                "code": "unanswered_raised_question",
                "page_id": pid,
                "message": f"主片 {pid} 抛出自然追问「{rq[:36]}」，但后续页面未通过 answers_from_page_id 显式承接闭合。",
            })

    # 4. Report-type vs forced-decision alignment (anti-pan-decision bias)
    main_roles = {str(p.get("role") or "argument").strip().lower() for p in main_pages}
    if report_type in {"explain", "proposal"} and "decision" in main_roles:
        warnings.append({
            "code": "forced_decision_in_non_decision_report",
            "page_id": "_deck",
            "message": f"当前汇报类型为 {report_type!r}（非审批拍板型），但主片包含 role='decision' 页；请确认听众是否真的需要现场拍板，避免硬逼领导决策。",
        })
    if report_type == "decision" and len(main_pages) >= 2 and "decision" not in main_roles and active:
        warnings.append({
            "code": "decision_report_missing_decision_page",
            "page_id": "_deck",
            "message": "汇报类型为 decision（审批拍板型），但主片未设置 role='decision' 收口页。",
        })

    # 5. Source Trust Ledger (L1-L4) & Open-Fork Honesty Check
    unverified_l3_ids: list[str] = []
    if isinstance(source_ledger, list):
        for s in source_ledger:
            if not isinstance(s, dict):
                continue
            tier = str(s.get("trust_tier") or "").strip().upper()
            if tier == "L3" and not bool(s.get("verified_by_user")):
                unverified_l3_ids.append(str(s.get("id") or s.get("path") or "L3"))
    if unverified_l3_ids and active:
        warnings.append({
            "code": "unverified_l3_sources_present",
            "page_id": "_deck",
            "source_ids": unverified_l3_ids,
            "message": f"来源台账含未核验 L3 弱源 {unverified_l3_ids}；其独有数字严禁未经用户确认直接上屏或二次派生。",
        })

    unresolved_forks: list[str] = []
    if isinstance(open_forks, list):
        for idx, fk in enumerate(open_forks):
            if not isinstance(fk, dict):
                continue
            fid = str(fk.get("id") or f"fork-{idx + 1}")
            status = str(fk.get("status") or "open").strip().lower()
            if status != "resolved":
                unresolved_forks.append(fid)
                if not (str(fk.get("if_a") or "").strip() and str(fk.get("if_b") or "").strip()):
                    warnings.append({
                        "code": "incomplete_open_fork_branches",
                        "page_id": "_deck",
                        "fork_id": fid,
                        "message": f"条件分岔 {fid} 缺少完整的两路分支（if_a / if_b），难以支撑条件化收束。",
                    })

    # Build lightweight readable summary edges
    edges = [
        {"from": src_pid, "to": dst_pid, "question": str(page_by_id[src_pid].get("raises_question") or "")}
        for src_pid, dsts in answered_from.items()
        for dst_pid in dsts
    ]

    return {
        "schema_version": ARGUMENT_GRAPH_VERSION,
        "valid": not errors,
        "active": active,
        "report_type": report_type,
        "main_page_count": len(main_pages),
        "backup_page_count": len(backup_pages),
        "objections_total": len(objection_ids),
        "objections_covered": len(covered_objections),
        "inter_slide_edges": edges,
        "unresolved_open_forks": unresolved_forks,
        "unverified_l3_sources": unverified_l3_ids,
        "errors": errors,
        "warnings": warnings,
    }


def _is_english_lang(storyline: dict[str, Any]) -> bool:
    lang = str(storyline.get("language") or "").strip().lower()
    return lang.startswith("en")


def _render_report_plan_en(storyline: dict[str, Any], audit: dict[str, Any]) -> str:
    """Render a native English executive Report Proposal Markdown document."""
    title = str(storyline.get("title") or storyline.get("project_id") or "Executive Briefing Plan").strip()
    audience = str(storyline.get("audience") or "Executive Leadership").strip()
    report_type = audit["report_type"]
    goal = str(storyline.get("decision_goal") or storyline.get("objective") or "").strip()
    type_labels = {
        "decision": "Decision & Approval (explicit trade-offs and approval ask required)",
        "explain": "Progress & Mechanism Briefing (context, operating mechanism, empirical results; no forced ask)",
        "proposal": "Contingency & Option Study (quantified modeling, assumptions, forward headroom)",
        "diagnosis": "Root-Cause Diagnosis & Postmortem (variance baseline, true bottleneck, corrective loop)",
        "governance": "Governance & Formal Mobilization (policy fidelity, workstreams, compliance boundaries)",
        "advisory": "Strategic Consulting Advisory (external benchmark x internal diagnosis -> TOM, policy toolbox & horizon roadmap)",
    }
    sec = 0

    def _h(name: str) -> str:
        nonlocal sec
        sec += 1
        return f"## {sec}. {name}"

    lines: list[str] = [
        f"# Report Proposal: {title}",
        "",
        _h("Objective & Core Contradiction"),
        "",
        f"- **Audience**: {audience}",
        f"- **Report Type**: {type_labels.get(report_type, report_type)}",
    ]
    if goal:
        lines.append(f"- **Core Objective**: {goal}")
    contradiction = storyline.get("core_contradiction")
    if isinstance(contradiction, dict):
        if contradiction.get("situation"):
            lines.append(f"- **Situation**: {contradiction['situation']}")
        if contradiction.get("complication"):
            lines.append(f"- **Complication**: {contradiction['complication']}")
        if contradiction.get("tension"):
            lines.append(f"- **Core Tension**: {contradiction['tension']}")

    sources = storyline.get("source_ledger") or storyline.get("sources") or []
    if isinstance(sources, list) and sources:
        lines.extend(["", _h("Source Trust Ledger (L1-L4)"), "", "| ID | Source | Kind | Tier | Verification | Notes |", "|---|---|---|---|---|---|"])
        for idx, s in enumerate(sources, 1):
            if not isinstance(s, dict):
                continue
            sid = str(s.get("id") or f"src-{idx}")
            path = str(s.get("path") or s.get("name") or "")
            kind = str(s.get("source_kind") or "internal_fact")
            tier = str(s.get("trust_tier") or "L2").upper()
            vstat = "Verified" if (tier in {"L1", "L2"} or s.get("verified_by_user")) else "Unverified (block direct promotion)"
            note = str(s.get("note") or s.get("scope") or "-")
            lines.append(f"| {sid} | {path} | {kind} | {tier} | {vstat} | {note} |")

    objections = storyline.get("audience_objections") or []
    if isinstance(objections, list) and objections:
        lines.extend(["", _h("Anticipated Audience Objections"), "", "| ID | Severity | Executive Question | Addressed By |", "|---|---|---|---|"])
        for idx, obj in enumerate(objections, 1):
            if not isinstance(obj, dict):
                continue
            lines.append(f"| {obj.get('id') or f'Q{idx}'} | {obj.get('severity') or 'important'} | {obj.get('question') or ''} | `{obj.get('answered_by_page_id') or 'TBD'}` |")

    pages = [p for p in (storyline.get("pages") or []) if isinstance(p, dict)]
    main_pages = [p for p in pages if _page_section(p) == "main"]
    backup_pages = [p for p in pages if _page_section(p) == "backup"]
    lines.extend(["", _h("Slide-by-Slide Argument Chain"), ""])
    for section_label, bucket in (("Main Deck", main_pages), ("Backup / Appendix", backup_pages)):
        if not bucket:
            continue
        lines.extend([f"### {section_label}", ""])
        for idx, p in enumerate(bucket, 1):
            pid = str(p.get("id") or f"p{idx}")
            role = str(p.get("role") or "argument")
            ptitle = str(p.get("title") or "").strip()
            lines.append(f"{idx}. **`{pid}` ({role}) | {ptitle}**")
            if p.get("claim"):
                lines.append(f"   - **Claim**: {str(p['claim']).strip()}")
            if p.get("evidence_summary"):
                lines.append(f"   - **Evidence & Reasoning**: {str(p['evidence_summary']).strip()}")
            if p.get("answers_from_page_id"):
                lines.append(f"   - **Answers Follow-Up From**: `{p['answers_from_page_id']}`")
            if p.get("raises_question"):
                lines.append(f"   - **Leads To Question**: {str(p['raises_question']).strip()}")
            vh = str(p.get("visual_hint") or p.get("logic_relation") or "").strip().removeprefix("ui.")
            if vh:
                lines.append(f"   - **Visual Carrier**: {vh}")
            if p.get("source"):
                lines.append(f"   - **Source**: {str(p['source']).strip()}")
        lines.append("")

    open_forks = storyline.get("open_forks") or []
    if isinstance(open_forks, list) and open_forks:
        lines.extend([_h("Open Forks & Verification Boundaries"), ""])
        for idx, fk in enumerate(open_forks, 1):
            if not isinstance(fk, dict):
                continue
            fid = str(fk.get("id") or f"Fork-{idx}")
            uvar = str(fk.get("unknown_var") or fk.get("question") or "")
            lines.append(
                f"- **{fid} | {uvar}**: If {fk.get('if_a', '')} -> {fk.get('then_a', '')}; "
                f"If {fk.get('if_b', '')} -> {fk.get('then_b', '')}. "
                f"(Verification: {fk.get('verification_action') or 'TBD'})"
            )
        lines.append("")

    status_label = "PASS" if audit["valid"] else "GAPS_DETECTED"
    lines.extend([
        _h("Next Steps & Quality Gate"),
        "",
        f"- Argument graph preflight: **{status_label}** ({audit['main_page_count']} main slides, {audit['backup_page_count']} backup slides, {audit['objections_covered']}/{audit['objections_total']} objections mapped).",
        "- Once structure and boundaries are confirmed, proceed to native editable PPTX compilation, visual verification, and independent blind audit.",
        "",
    ])
    return "\n".join(lines)


def render_report_plan_md(storyline: dict[str, Any]) -> str:
    """Deterministically render a structured storyline + argument graph into 《汇报方案.md》 or English Report Proposal.

    Strictly follows report-standard.md: written-argumentative register, implicit first person,
    no audience-addressing phrases, clear separation of main deck vs backup and L1-L4 sources.
    """
    audit = validate_argument_graph(storyline)
    if _is_english_lang(storyline):
        return _render_report_plan_en(storyline, audit)
    title = str(storyline.get("title") or storyline.get("project_id") or "专题汇报方案").strip()
    audience = str(storyline.get("audience") or "管理层").strip()
    report_type = audit["report_type"]
    goal = str(storyline.get("decision_goal") or storyline.get("objective") or "").strip()
    type_labels = {
        "decision": "审批拍板型（须给出明确取舍与拍板要件）",
        "explain": "策略/进展说明型（重点讲清背景矛盾、机制做法与实测成效，不强加伪决策）",
        "proposal": "方案研讨/前瞻预案型（重点讲清测算逻辑、边界前提与备选空间）",
        "diagnosis": "问题复盘诊断型（重点锚定偏差、真实根因与闭环纠偏）",
        "governance": "组织宣贯/正式方案型（保留原文件规范口径与议程边界）",
        "advisory": "咨询建言/转型蓝图型（外部权威标杆 × 内部痛点映射 → 目标运行模式、政策工具箱与三阶段路线图）",
    }

    zh_nums = ("一", "二", "三", "四", "五", "六", "七", "八")
    sec_idx = 0

    def _sec(heading: str) -> str:
        nonlocal sec_idx
        label = zh_nums[sec_idx] if sec_idx < len(zh_nums) else str(sec_idx + 1)
        sec_idx += 1
        return f"## {label}、{heading}"

    lines: list[str] = [
        f"# 《汇报方案》：{title}",
        "",
        _sec("汇报定位与核心矛盾"),
        "",
        f"- **受众对象**：{audience}",
        f"- **汇报类型**：{type_labels.get(report_type, report_type)}",
    ]
    if goal:
        lines.append(f"- **核心目标**：{goal}")
    role_b = str(storyline.get("role_boundary") or "").strip()
    if role_b:
        lines.append(f"- **职责边界**：{role_b}")
    gov_v = [str(v).strip() for v in (storyline.get("governance_vetoes") or []) if str(v).strip()]
    if gov_v:
        lines.append(f"- **治理禁忌**：{'；'.join(gov_v)}")

    contradiction = storyline.get("core_contradiction")
    if isinstance(contradiction, dict):
        if contradiction.get("situation"):
            lines.append(f"- **现状基线（Situation）**：{contradiction['situation']}")
        if contradiction.get("complication"):
            lines.append(f"- **关键冲突（Complication）**：{contradiction['complication']}")
        if contradiction.get("tension"):
            lines.append(f"- **核心矛盾（Tension）**：{contradiction['tension']}")

    # Source Trust Ledger
    sources = storyline.get("source_ledger") or storyline.get("sources") or []
    if isinstance(sources, list) and sources:
        lines.extend(["", _sec("材料可信度台账（L1–L4）"), "", "| 编号 | 来源 | 等级 | 核验状态 | 说明 |", "|---|---|---|---|---|"])
        for idx, s in enumerate(sources, 1):
            if not isinstance(s, dict):
                continue
            sid = str(s.get("id") or f"src-{idx}")
            path = str(s.get("path") or s.get("name") or "")
            tier = str(s.get("trust_tier") or "L2").upper()
            vstat = "已核验" if (tier in {"L1", "L2"} or s.get("verified_by_user")) else "待核验（禁独有数直接上屏）"
            note = str(s.get("note") or s.get("scope") or "—")
            lines.append(f"| {sid} | {path} | {tier} | {vstat} | {note} |")

    # Audience Objection Map
    objections = storyline.get("audience_objections") or []
    if isinstance(objections, list) and objections:
        lines.extend(["", _sec("听众预判追问与承接映射"), "", "| 追问 ID | 级别 | 听众自然追问 | 承接页 |", "|---|---|---|---|"])
        for idx, obj in enumerate(objections, 1):
            if not isinstance(obj, dict):
                continue
            oid = str(obj.get("id") or f"Q{idx}")
            sev = str(obj.get("severity") or "important")
            q = str(obj.get("question") or "")
            ans = str(obj.get("answered_by_page_id") or "待指定")
            lines.append(f"| {oid} | {sev} | {q} | `{ans}` |")

    # Slide-by-slide narrative plan
    pages = [p for p in (storyline.get("pages") or []) if isinstance(p, dict)]
    main_pages = [p for p in pages if _page_section(p) == "main"]
    backup_pages = [p for p in pages if _page_section(p) == "backup"]

    lines.extend(["", _sec("逐页论证链（主片与 Backup 分区）"), ""])
    for section_label, bucket in (("主片核心页（Main）", main_pages), ("备查支撑页（Backup）", backup_pages)):
        if not bucket:
            continue
        lines.append(f"### {section_label}")
        lines.append("")
        for idx, p in enumerate(bucket, 1):
            pid = str(p.get("id") or f"p{idx}")
            role = str(p.get("role") or "argument")
            ptitle = str(p.get("title") or "").strip()
            claim = str(p.get("claim") or "").strip()
            ev = str(p.get("evidence_summary") or "").strip()
            src = str(p.get("source") or "").strip()
            rq = str(p.get("raises_question") or "").strip()
            af = str(p.get("answers_from_page_id") or "").strip()
            vh = str(p.get("visual_hint") or p.get("logic_relation") or "").strip().removeprefix("ui.")
            lines.append(f"{idx}. **`{pid}`（{role}）｜{ptitle}**")
            if claim:
                lines.append(f"   - **本页论点**：{claim}")
            if ev:
                lines.append(f"   - **论据与论证**：{ev}")
            if af:
                lines.append(f"   - **承接前序追问**：回应 `{af}` 抛出的问题")
            if rq:
                lines.append(f"   - **自然引出下一页追问**：{rq}")
            if vh:
                lines.append(f"   - **推荐载体/关系**：{vh}")
            if src:
                lines.append(f"   - **数据出处**：{src}")
        lines.append("")

    # Open Forks & Next Steps
    open_forks = storyline.get("open_forks") or []
    if isinstance(open_forks, list) and open_forks:
        lines.extend([_sec("未决条件与核实边界"), ""])
        for idx, fk in enumerate(open_forks, 1):
            if not isinstance(fk, dict):
                continue
            fid = str(fk.get("id") or f"条件-{idx}")
            uvar = str(fk.get("unknown_var") or fk.get("question") or "")
            if_a = str(fk.get("if_a") or "").strip().removeprefix("若").strip()
            then_a = str(fk.get("then_a") or "").strip().rstrip("。；; ")
            if_b = str(fk.get("if_b") or "").strip().removeprefix("若").strip()
            then_b = str(fk.get("then_b") or "").strip().rstrip("。；; ")
            ver = str(fk.get("verification_action") or "待业务方核实").strip().rstrip("。 ")
            lines.append(f"- **{fid}｜待核项「{uvar}」**：若{if_a} → {then_a}；若{if_b} → {then_b}。（核实动作：{ver}）")
        lines.append("")

    status_label = "通过" if audit["valid"] else "存在待补断点"
    lines.extend([
        _sec("下一步安排与核验口径"),
        "",
        f"- 跨页论证预检：**{status_label}**（主片 {audit['main_page_count']} 页，备查 {audit['backup_page_count']} 页，听众追问覆盖 {audit['objections_covered']}/{audit['objections_total']}）。",
        "- 确认上述页序、口径边界与取舍无误后，进入原生可编辑 PPTX 编译、成图目检与独立盲审。",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate Inter-Slide Argument Graph & render 《汇报方案.md》.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="Validate cross-slide argument continuity & objection coverage")
    v.add_argument("--input", required=True, help="Path to storyline.json")
    r = sub.add_parser("render-plan", help="Render storyline.json into written-argumentative 《汇报方案.md》")
    r.add_argument("--input", required=True, help="Path to storyline.json")
    r.add_argument("--output", required=True, help="Output path for report-plan.md")
    args = ap.parse_args(argv)
    data = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
    if args.cmd == "validate":
        res = validate_argument_graph(data)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1
    md = render_report_plan_md(data)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(json.dumps({"valid": True, "output": str(out), "chars": len(md)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
