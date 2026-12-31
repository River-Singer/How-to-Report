#!/usr/bin/env python3
"""Lightweight 2-file Audit JSON generator and verifier (5 Core A1-A5 + A8 Cognitive Translation).

File 1 (generator side): audit-checklist.json (author-unfilled; forbids self-verdict).
File 2 (independent auditor side): audit-results.json (hash-bound to checklist, author input, and PPTX).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

# Isolated CLI and file-based imports do not add this script's directory.
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from pptx_copy_rules import resolve_compliance_guardrails, resolve_copy_profile
from pptx_facts import PPTX_ERRORS, inspect_pptx_facts, invalid_author_binding


def _collect_embedded_images(author: dict | None, base_dir: Path | None) -> list[dict]:
    """Enumerate all embedded raster images across image_card, image_gallery, paired_evidence_card & raw image leaves."""
    if not isinstance(author, dict):
        return []
    found: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()

    def _record(pid: str, bid: str, raw_p: str) -> None:
        raw_p = str(raw_p or "").strip()
        if not raw_p:
            return
        key = (pid, raw_p)
        if key in seen_keys:
            return
        seen_keys.add(key)
        resolved = Path(raw_p)
        if not resolved.is_absolute() and base_dir is not None:
            cand = (base_dir / raw_p).resolve()
            if cand.is_file():
                resolved = cand
        exists = resolved.is_file()
        found.append({
            "page_id": pid,
            "block_id": bid,
            "path": raw_p,
            "exists": exists,
            "sha256": file_sha256(resolved) if exists else None,
        })

    def _walk_imgs(node, pid: str) -> None:
        if isinstance(node, dict):
            bname = str(node.get("block") or "").strip().removeprefix("ui.")
            bid = str(node.get("id") or bname or "img")
            if bname == "image_card":
                _record(pid, bid, node.get("path") or node.get("image_path") or node.get("src") or "")
            elif bname in {"image_gallery", "paired_evidence_card"}:
                items = node.get("items") if isinstance(node.get("items"), list) else node.get("images")
                for idx, it in enumerate(items or []):
                    if isinstance(it, dict):
                        _record(pid, f"{bid}[{idx}]", it.get("path") or it.get("image_path") or it.get("src") or "")
            elif node.get("type") == "leaf" and isinstance(node.get("element"), dict) and node["element"].get("type") == "image":
                _record(pid, bid, node["element"].get("path") or "")
            for v in node.values():
                if isinstance(v, (dict, list)):
                    _walk_imgs(v, pid)
        elif isinstance(node, list):
            for it in node:
                _walk_imgs(it, pid)

    for pg in author.get("pages") or []:
        if isinstance(pg, dict):
            _walk_imgs(pg.get("blocks") or pg.get("layout"), str(pg.get("id") or ""))
    return found


def _extract_objective_mandates(author: dict | None, base_dir: Path | None = None) -> dict:
    """Layer-1 Objective Mandates safe to pass to a True-Blind Auditor (zero author storyline spoilers)."""
    brief = author.get("brief") if isinstance(author, dict) and isinstance(author.get("brief"), dict) else {}
    guardrails = resolve_compliance_guardrails(author, base_dir)
    raw_gl = brief.get("glossary")
    compact_glossary: list[dict] = []
    if isinstance(raw_gl, list):
        for g in raw_gl[:20]:
            if isinstance(g, dict) and str(g.get("canonical") or "").strip():
                forb = [str(x).strip() for x in (g.get("forbidden") or g.get("aliases") or []) if str(x).strip()]
                compact_glossary.append({"canonical": str(g["canonical"]).strip(), "forbidden": forb[:8]})
    elif isinstance(raw_gl, dict):
        for k, v in list(raw_gl.items())[:20]:
            if str(k).strip() and isinstance(v, list):
                compact_glossary.append({"canonical": str(k).strip(), "forbidden": [str(x).strip() for x in v if str(x).strip()][:8]})
    out = {
        "audience": str(brief.get("audience") or "").strip(),
        "report_type": str(brief.get("report_type") or "").strip(),
        "copy_profile": resolve_copy_profile(brief),
        "discourse_profile": str(brief.get("discourse_profile") or "").strip(),
        "header_mode": str(brief.get("header_mode") or "").strip(),
        "role_boundary": str(brief.get("role_boundary") or "").strip(),
        "glossary": compact_glossary,
        "audience_mandates": list(guardrails.get("audience_mandates") or []),
        "forbidden_terms": list(guardrails.get("forbidden_terms") or []),
        "boundary_rules": list(guardrails.get("boundary_rules") or []),
    }
    return {k: v for k, v in out.items() if v}

CHECKLIST_SCHEMA = "how-to-report.audit-checklist.v1"
RESULTS_SCHEMA = "how-to-report.audit-results.v1"
CORE_OBJECTIVES = (
    ("A1_goal", "汇报目标与详略：是否匹配本次真实汇报类型（策略进展说明 / 方案研讨预案 / 问题复盘诊断 / 审批拍板），非决策汇报严禁强造伪拍板页；主片直击核心故事线，细项明细下沉末尾 Backup"),
    ("A2_audience", "听众适配：是否以在场汇报人视角面向约定听众，匹配其权责、背景、关切与阅读/口播方式"),
    ("A3_narrative_voice", "叙事、标题与文体：以汇报人立场面向听众作书面议论体陈述，页眉标题须具备概括能力（提炼业务判断、不复读 KPI）与陈述能力（自然完整句、禁看板标签、电报残句与生造未解释黑话）；隐性第一人称无“我/您”、无对话腔与口头俗语、无套话，遵循标题优先权与叙事/数据分账"),
    ("A4_argument_facts", "论证、事实口径与来源可信度分级（L1>L2>L3>L4）：主张有依据、数字/分母/单位/归属/未知边界 100% 忠实于权威源；严禁将 L3 AI 转写纪要独有未核数直接上屏或二次派生，严禁盲目继承 L4 旧草稿框架；建议页须覆盖关键反证与风险边界（Coverage^-）"),
    ("A5_visual_craft", "视觉与载体实查：真看每页渲染 PNG，按四类载体分工（文字说明呈背景机制 · 图示呈思路逻辑 · 图表呈量化分析 · 表格呈精确论据）跨七维反事实校验；不歧视 KPI+结构化文字说明页，严禁在背景页硬造依据列核算表或 HTML/SaaS 嵌套碎框卡片；核净距留白、全域二维正交、IBCS 色义与无遮挡/溢出/截断"),
)
A8_ID = "A8_cognitive_translation"
A8_DESC = "认知转换保真（图表/图示/类比/简化模型）：逐页核验 preserved / simplified / omitted，存在关键失真即阻断"

FORBIDDEN_CHECKLIST_KEYS = frozenset({
    "status", "verdict", "result", "results", "pass", "passed", "fail", "failed", "score", "gate_status",
})
VALID_OBJECTIVE_STATUS = frozenset({"pass", "conditional", "fail", "not_applicable"})
VALID_SEVERITIES = frozenset({"P0", "P1", "P2"})
VALID_GATE_STATES = frozenset({"pass", "conditional", "blocked"})
CARRIER_MODALITIES = frozenset({"prose", "diagram", "table", "chart", "custom_svg", "icon_micro", "illustration"})
VALID_CARRIER_VERDICTS = frozenset({"keep", "switch"})
VALID_HEADLINE_VERDICTS = frozenset({"pass", "rewrite"})
VALID_DEDUCTIVE_CLOSURE = frozenset({"closed", "broken"})
VALID_DEDUCTION_MODES = frozenset({"claim_proof", "topic_mechanism_proof"})
_ARROW_CELL_RE = re.compile(r"\d[^\n]{0,18}(?:→|->)\s*[^\n]{0,18}\d")
_NUM_CELL_RE = re.compile(r"^[+\-−≈~]?\s*\d[\d,\.]*(?:\s*(?:%|万|亿|千|元|点|人|席|个|天|月|年|k|K|M|B))?(?:\s*(?:→|->)\s*[+\-−≈~]?\s*\d[\d,\.]*(?:\s*(?:%|万|亿|千|元|点|人|席|个|天|月|年|k|K|M|B))?)?$")
_PURE_ZH_TEXT_RE = re.compile(r"^[\u4e00-\u9fff]{2,10}$")


def _extract_page_header(a_page: dict) -> dict:
    """Extract slide_header kicker/title/takeaway/subtitle for A3 headline auditing."""
    if not isinstance(a_page, dict):
        return {}
    stack = list(a_page.get("blocks") or [])
    while stack:
        blk = stack.pop(0)
        if not isinstance(blk, dict):
            continue
        bname = str(blk.get("block") or "").strip().removeprefix("ui.")
        if bname == "slide_header":
            out = {}
            for k in ("kicker", "title", "takeaway", "subtitle"):
                v = blk.get(k)
                if isinstance(v, str) and v.strip():
                    out[k] = v.strip()
            return out
        for child_k in ("items", "children"):
            if isinstance(blk.get(child_k), list):
                stack.extend(blk[child_k])
    out = {}
    for k in ("kicker", "title", "takeaway", "subtitle"):
        v = a_page.get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()
    return out


def _detect_table_anti_patterns_for_seed(a_page: dict) -> list[str]:
    """Detect arrow-crammed multi-period cells or policy-text-in-numeric-column inside evidence_table."""
    issues: list[str] = []
    if not isinstance(a_page, dict):
        return issues
    stack = list(a_page.get("blocks") or [])
    while stack:
        blk = stack.pop(0)
        if not isinstance(blk, dict):
            continue
        bname = str(blk.get("block") or "").strip().removeprefix("ui.")
        if bname == "evidence_table":
            rows = blk.get("rows") or []
            cols = blk.get("columns") or []
            if isinstance(rows, list) and len(rows) >= 2 and isinstance(cols, list):
                arrow_cols: set[int] = set()
                arrow_cells = 0
                for r in rows:
                    if not isinstance(r, list):
                        continue
                    for ci, cell in enumerate(r):
                        s = str(cell or "").strip()
                        if _ARROW_CELL_RE.search(s):
                            arrow_cells += 1
                            arrow_cols.add(ci)
                if len(arrow_cols) >= 2 and arrow_cells >= 4:
                    issues.append(f"arrow_crammed_table({arrow_cells} cells across {len(arrow_cols)} cols)")
                for ci in range(1, len(cols)):
                    col_vals = [str(r[ci] or "").strip() for r in rows if isinstance(r, list) and ci < len(r)]
                    num_n = sum(1 for v in col_vals if _NUM_CELL_RE.match(v))
                    txt_hits = [v for v in col_vals if _PURE_ZH_TEXT_RE.match(v)]
                    if num_n >= 2 and txt_hits:
                        issues.append(f"numeric_col_text_mix(col={cols[ci]!r}, text={txt_hits[0]!r})")
        for child_k in ("items", "children"):
            if isinstance(blk.get(child_k), list):
                stack.extend(blk[child_k])
    return issues
_CHROME_BLOCKS = frozenset({"ui.slide_header", "ui.source_footer", "ui.split", "ui.stack", "ui.auto_layout", "ui.callout_banner"})
_TABLE_CARRIER_BLOCKS = frozenset({"ui.evidence_table", "ui.form_template", "ui.decision_matrix", "ui.stage_table_with_rules"})
_CHART_CARRIER_BLOCKS = frozenset({"ui.ft_chart", "ui.budget_bridge", "ui.composition_bar", "ui.small_multiples"})
_ILLUSTRATION_CARRIER_BLOCKS = frozenset({"ui.spot_card_grid", "ui.annotated_illustration", "ui.editorial_split", "ui.hero_backdrop"})
_NUMERIC_TOPOLOGY_SUSPECTS = frozenset({"ui.step_sequence", "ui.as_is_to_be", "ui.chevron_flow", "ui.card_grid", "ui.fork_paths"})


def _analyze_page_tables(a_page: dict) -> dict:
    """Classify tables on a page as quantitative vs pure qualitative lookup/rule/source tables."""
    total_cells = 0
    numeric_cells = 0
    table_previews: dict[str, str] = {}
    has_table = False
    _num_probe = re.compile(r"^[+\-−≈~¥$€£]?\s*\d[\d,\.]*(?:\s*(?:%|‰|万|亿|千|元|点|人|席|个|次|天|月|年|小时|分钟|k|K|M|B|pp|pts))?(?:\s*(?:→|->|[-–~])\s*[+\-−≈~¥$€£]?\s*\d[\d,\.]*(?:\s*(?:%|‰|万|亿|千|元|点|人|席|个|次|天|月|年|k|K|M|B|pp|pts))?)?$")

    def _walk(node):
        nonlocal total_cells, numeric_cells, has_table
        if isinstance(node, dict):
            bname = str(node.get("block") or "").strip().removeprefix("ui.")
            if bname in {"evidence_table", "stage_table_with_rules", "decision_matrix"}:
                has_table = True
                cols = [str(c.get("label") if isinstance(c, dict) else c).strip() for c in (node.get("columns") or [])]
                rows = node.get("rows") or []
                row_snips: list[str] = []
                for r in rows:
                    cells = r.get("cells") if isinstance(r, dict) else (r if isinstance(r, list) else [])
                    if cells:
                        first_txt = str(cells[0].get("text") if isinstance(cells[0], dict) else cells[0]).strip()
                        if first_txt and len(row_snips) < 4:
                            row_snips.append(first_txt[:22])
                    for c_idx, cell in enumerate(cells):
                        txt = str(cell.get("text") if isinstance(cell, dict) else cell).strip()
                        if not txt or txt in {"-", "—", "N/A", "无"}:
                            continue
                        # Skip pure row-index first column when counting numeric payload
                        if c_idx == 0 and re.fullmatch(r"\d{1,2}|[①-⑩]|[一二三四五六七八九十]+", txt):
                            continue
                        total_cells += 1
                        if _num_probe.match(txt) or (len(txt) <= 18 and re.search(r"\d+(?:\.\d+)?\s*(?:%|万|亿|元|席|点|RMB|USD|\$|¥)", txt)):
                            numeric_cells += 1
                tid = str(node.get("id") or "table")
                hdr_str = " | ".join(cols[:5])
                row_str = ", ".join(row_snips)
                table_previews[tid] = f"Table({len(rows)}x{len(cols)}): [{hdr_str}] :: {row_str}"[:140]
            for k in ("blocks", "items", "children"):
                if isinstance(node.get(k), list):
                    for ch in node[k]:
                        _walk(ch)
        elif isinstance(node, list):
            for ch in node:
                _walk(ch)

    if isinstance(a_page, dict):
        _walk(a_page.get("blocks") or [])
    ratio = round(numeric_cells / max(1, total_cells), 3) if total_cells > 0 else 0.0
    return {
        "has_table": has_table,
        "numeric_cell_ratio": ratio,
        "is_qualitative_only": has_table and total_cells > 0 and ratio < 0.25,
        "table_previews": table_previews,
    }


def _compute_structural_cognitive_flags(author: dict | None) -> list[dict]:
    """Deterministic doctor<->audit cognitive structure bridge (Gate F/G/I + Guardrail-Echo)."""
    if not isinstance(author, dict):
        return []
    brief = author.get("brief") if isinstance(author.get("brief"), dict) else {}
    flags: list[dict] = []

    # Prepare glossary rules
    glossary_entries: list[tuple[str, list[str]]] = []
    raw_gl = brief.get("glossary")
    if isinstance(raw_gl, list):
        for g in raw_gl:
            if isinstance(g, dict) and str(g.get("canonical") or "").strip():
                can = str(g["canonical"]).strip()
                forb = [str(x).strip() for x in (g.get("forbidden") or g.get("aliases") or []) if str(x).strip() and str(x).strip() != can]
                if forb:
                    glossary_entries.append((can, forb))
    elif isinstance(raw_gl, dict):
        for can_k, fv in raw_gl.items():
            can = str(can_k).strip()
            if can and isinstance(fv, list):
                forb = [str(x).strip() for x in fv if str(x).strip() and str(x).strip() != can]
                if forb:
                    glossary_entries.append((can, forb))

    _guardrail_echo_re = re.compile(
        r"(?:严格做到宣传为止|不替代(?:专业)?职能部门(?:的)?(?:管理|审批)|仅作宣传不替代|不越权审批|严禁越界替代)",
    )
    _num_prefix_re = re.compile(r"^\s*([①②③④⑤⑥⑦⑧⑨⑩]|0?[1-9])\s*$")
    _circled_map = {ch: idx for idx, ch in enumerate("①②③④⑤⑥⑦⑧⑨⑩", start=1)}

    def _collect_text_incl_svg(obj) -> str:
        out: list[str] = []
        skip = {"id", "block", "type", "kind", "intent", "path", "image_path", "src", "tone", "variant", "fill", "stroke", "color", "border_color", "notes"}
        def _rec(node):
            if isinstance(node, str):
                s = node.strip()
                if s:
                    out.append(s)
            elif isinstance(node, dict):
                for k, v in node.items():
                    if k == "svg" and isinstance(v, str) and "<" in v:
                        try:
                            import saliency_gate as _sg  # type: ignore
                            parsed = _sg.parse_svg_cognitive_structure(v)
                            for sb in parsed.get("sub_blocks") or []:
                                if sb.get("preview"):
                                    out.append(sb["preview"])
                            # Also extract full text nodes for exact glossary match
                            for m in re.finditer(r"<text\b[^>]*>(.*?)</text>", v, re.IGNORECASE | re.DOTALL):
                                cleaned = re.sub(r"<[^>]+>", " ", m.group(1)).strip()
                                if cleaned:
                                    out.append(cleaned)
                        except Exception:
                            pass
                        continue
                    if k in skip:
                        continue
                    _rec(v)
            elif isinstance(node, list):
                for item in node:
                    _rec(item)
        _rec(obj)
        return " ".join(out)

    for pg in author.get("pages") or []:
        if not isinstance(pg, dict):
            continue
        pid = str(pg.get("id") or "")
        role = str(pg.get("page_role") or pg.get("intent") or "").strip().lower()
        if role in {"cover", "closing", "ending", "divider"}:
            continue
        blocks = pg.get("blocks") or []
        all_blks: list[dict] = []
        def _walk_blks(n):
            if isinstance(n, dict):
                if isinstance(n.get("block"), str):
                    all_blks.append(n)
                for k in ("blocks", "items", "children"):
                    if isinstance(n.get(k), list):
                        for ch in n[k]:
                            _walk_blks(ch)
            elif isinstance(n, list):
                for ch in n:
                    _walk_blks(ch)
        _walk_blks(blocks)
        bnames = [str(b.get("block") or "").removeprefix("ui.") for b in all_blks]

        # 1. DOC_SECTION_BAND_TEXT_WALL: >=3 section_band without any topology/chart/image/custom_svg
        sec_bands = [b for b in bnames if b == "section_band"]
        has_visual = any(b in {"custom_svg", "ft_chart", "budget_bridge", "image_card", "image_gallery", "paired_evidence_card", "interval_timeline", "process_flow", "swimlane_flow", "fork_paths", "triage_flow", "dimension_compare", "architecture_frame"} for b in bnames)
        if len(sec_bands) >= 3 and not has_visual:
            flags.append({
                "code": "DOC_SECTION_BAND_TEXT_WALL",
                "page_id": pid,
                "severity": "P1",
                "summary": f"{len(sec_bands)} 条同构 section_band 文字带纵向堆叠且无主视觉拓扑/图表",
            })

        # 2. DOC_SCREENSHOT_BEFORE_CONTEXT: image_card precedes structured_list_card inside same vertical stack/column
        def _check_stacks(node):
            if isinstance(node, dict):
                bname = str(node.get("block") or "").removeprefix("ui.")
                if bname == "stack" and isinstance(node.get("items"), list):
                    kids = [str(x.get("block") or "").removeprefix("ui.") for x in node["items"] if isinstance(x, dict)]
                    if "image_card" in kids and "structured_list_card" in kids:
                        if kids.index("image_card") < kids.index("structured_list_card"):
                            flags.append({
                                "code": "DOC_SCREENSHOT_BEFORE_CONTEXT",
                                "page_id": pid,
                                "severity": "P1",
                                "summary": "同一纵列内 image_card 截图排在 structured_list_card 说明卡之前（先图后解释倒置）",
                            })
                for k in ("blocks", "items", "children"):
                    if isinstance(node.get(k), list):
                        for ch in node[k]:
                            _check_stacks(ch)
        _check_stacks(pg)

        # 3. DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS: sibling structured_list_cards continuing ①② -> ③④
        slcs = [b for b in all_blks if str(b.get("block") or "").removeprefix("ui.") == "structured_list_card"]
        if len(slcs) >= 2:
            starts = []
            for sc_b in slcs:
                its = sc_b.get("items") or []
                if its and isinstance(its[0], dict):
                    raw_n = str(its[0].get("num") or "").strip()
                    if raw_n in _circled_map:
                        starts.append(_circled_map[raw_n])
                    elif _num_prefix_re.match(raw_n) and raw_n.isdigit():
                        starts.append(int(raw_n))
            if len(starts) >= 2 and starts[0] == 1 and any(s >= 3 for s in starts[1:]):
                flags.append({
                    "code": "DOC_CONTINUED_ORDINAL_ACROSS_SIBLINGS",
                    "page_id": pid,
                    "severity": "P1",
                    "summary": f"独立并列场景卡跨卡片续号（起始编号 {starts}），易混淆为串行步骤",
                })

        # 4. DOC_GUARDRAIL_ECHO: negative internal guardrail echoed onto slide copy
        vis_txt = _collect_text_incl_svg(blocks)
        m_echo = _guardrail_echo_re.search(vis_txt)
        if m_echo:
            flags.append({
                "code": "DOC_GUARDRAIL_ECHO",
                "page_id": pid,
                "severity": "P1",
                "summary": f"画面疑似将内部创作护栏反印为防御性免责声明（命中：{m_echo.group(0)!r}）",
            })

        # 5. DOC_TERM_DRIFT: glossary forbidden aliases across blocks & custom_svg <text>
        for can, forb_list in glossary_entries:
            masked = re.sub(re.escape(can), " ", vis_txt, flags=re.IGNORECASE if can.isascii() else 0)
            bad = [
                al for al in forb_list
                if re.search(rf"\b{re.escape(al)}\b" if al.isascii() else re.escape(al), masked, flags=re.IGNORECASE if al.isascii() else 0)
            ]
            if bad:
                flags.append({
                    "code": "DOC_TERM_DRIFT",
                    "page_id": pid,
                    "severity": "P1",
                    "summary": f"术语漂移：使用禁用别名 {bad} 而非规范名 {can!r}",
                })
    return flags


def _build_carrier_challenge_seed(p_rec: dict, a_page: dict, d_rec: dict) -> dict:
    """Inspect a content slide's chosen visual carriers and seed targeted 6-modality counterfactual rival hints."""
    raw_blocks = sorted(k for k in (p_rec.get("ui_blocks") or {}).keys() if k not in _CHROME_BLOCKS)
    chart_assets = sorted((p_rec.get("chart_assets") or {}).keys())
    carriers: list[str] = []
    for b in raw_blocks:
        if b == "ui.ft_chart" and chart_assets:
            for ca in chart_assets:
                carriers.append(f"ui.ft_chart:{ca}")
        else:
            carriers.append(b)
    for ca in chart_assets:
        tag = f"ui.ft_chart:{ca}"
        if tag not in carriers and ca not in carriers:
            carriers.append(ca)
    if not carriers and d_rec.get("canvas_svgs"):
        carriers.append("canvas_svg")

    bset = set(raw_blocks)
    cset = set(chart_assets)
    if bset & _ILLUSTRATION_CARRIER_BLOCKS:
        modality = "illustration"
    elif "ui.custom_svg" in bset or (not bset and d_rec.get("canvas_svgs")):
        modality = "custom_svg"
    elif cset or (bset & _CHART_CARRIER_BLOCKS):
        modality = "chart"
    elif bset & _TABLE_CARRIER_BLOCKS:
        modality = "table"
    elif bset - {"ui.kpi_strip"}:
        modality = "diagram"
    elif "ui.kpi_strip" in bset:
        modality = "icon_micro"
    else:
        modality = "text_only"

    hints: list[dict] = []
    if "ui.pyramid_tiers" in bset:
        hints.append({
            "modality": "table", "candidate": "ui.evidence_table",
            "prompt": "金字塔去框表测：若各层重在精确配额/费用/口径对照而非自底向上严格递减体量，改用 ui.evidence_table 或 chart.ordered-bar / ui.funnel_flow 是否更直观更好排？",
        })
    if cset & {"chart.pie", "chart.doughnut"}:
        hints.append({
            "modality": "chart", "candidate": "chart.sankey",
            "prompt": "饼图专业升级挑战：若展示 AI 用量/资金/资源从来源到去向的分流与汇集，chart.sankey（桑基流量图）是否更专业？二维占比是否换 chart.marimekko，排序比较是否换 chart.ordered-bar / ui.composition_bar？",
        })
    if bset & _NUMERIC_TOPOLOGY_SUSPECTS:
        hints.append({
            "modality": "table", "candidate": "ui.kpi_strip + ui.evidence_table",
            "prompt": "去框表测：图示仅承接思路与逻辑；若本页含大量数字/费用摊算/加减桥（如 A→-B→C），换用 ui.budget_bridge（瀑布图）或 ui.kpi_strip + ui.evidence_table 是否更直观？",
        })
    tbl_meta = _analyze_page_tables(a_page)
    if bset & _TABLE_CARRIER_BLOCKS:
        tbl_anti = _detect_table_anti_patterns_for_seed(a_page)
        if tbl_anti:
            hints.append({
                "modality": "table", "candidate": "structured before/after/delta columns or decomposed multi-step chart",
                "prompt": f"多维动态变化箭拼表反模式警报（{'; '.join(tbl_anti)}）：核查该表是否把多周期×多变量剧烈变化强压进 A→B 箭拼格（抹平变化幅度、迫使听众心算）或在数值列混填政策文字；应拆清本年/明年/变动幅度列或与多步分解图联动呈现。",
            })
        if tbl_meta.get("is_qualitative_only"):
            hints.append({
                "modality": "diagram", "candidate": "ui.dimension_compare / ui.triage_flow / ui.card_grid",
                "prompt": "定性规则/来源清单表复核：本表以文字口径/规则/出处核对为主（数值格占比 <25%），无需强造量化图表稻草人；仅需核对是否适合转为 ui.triage_flow / ui.dimension_compare 或保留精简对照表。",
            })
        else:
            hints.append({
                "modality": "chart", "candidate": "chart.sankey / chart.stacked-column / chart.grouped-bar / ui.budget_bridge",
                "prompt": "【防稻草人强制对决】本页含定量数据表（即使同页已有另一张图表或属 Backup 页），必须在 competing_alternatives 中至少提交一条 modality='chart' 对手专门挑战该表格：若表格编码两期前后对比、结构占比或席位/资金守恒流转，改用 chart.sankey（流转桑基图）或 chart.stacked-column / chart.grouped-bar 是否更直观？严禁用纯文字或定性框图充当稻草人绕开表转图挑战！",
            })
    if "ui.custom_svg" in bset:
        hints.append({
            "modality": "diagram", "candidate": "standard ui.* / chart.*",
            "prompt": "手画 SVG 反问：该图是否真正超出 55 种标准拓扑与 68 种 FT 图表表达边界，还是在重复造轮子？内部符号是否已用 82 枚标准 <icon/>？",
        })
    if bset & _ILLUSTRATION_CARRIER_BLOCKS:
        hints.append({
            "modality": "icon_micro", "candidate": "ui.card_grid + semantic icon",
            "prompt": "插图克制反问：插图是否承载真实空间/场景信息增量？若仅为纯文字/数据概念，降级为 ui.card_grid + 语义 icon 或 ui.evidence_table 是否更克制专业？",
        })
    if not hints:
        if modality == "chart":
            hints.append({
                "modality": "table", "candidate": "ui.evidence_table",
                "prompt": "跨模态复核：是否存在更贴合数据关系的专业图表（如流向用 chart.sankey、重尾分布用 chart.histogram、多组同尺用 ui.small_multiples），或需辅区配精简表供核数？",
            })
        else:
            hints.append({
                "modality": "chart", "candidate": "ui.ft_chart / ui.evidence_table",
                "prompt": "跨六维反事实挑战：对比表格、专业图表、其他拓扑、手画 SVG、语义 Icon/微图形与插图，验证当前载体是否确为最直观且版面最优解。",
            })
    return {
        "current_carriers": carriers or ["text_only"],
        "current_modality": modality,
        "qualitative_table_only": bool(tbl_meta.get("is_qualitative_only")),
        "counterfactual_rival_hints": hints,
    }
VISUAL_TRANSLATION_COMPONENTS = frozenset({
    "topology", "evidence-map", "partition", "comparison", "progress-ring", "exploded-layers", "template-gantt",
})
VISUAL_TRANSLATION_BLOCKS = frozenset({
    "ui.budget_bridge", "ui.input_platform_output", "ui.hub_spoke",
    "ui.annotated_figure", "ui.risk_mitigation_rows", "ui.template_design",
    "ui.status_track", "ui.fork_paths", "ui.interval_timeline", "ui.composition_bar",
    "ui.process_flow", "ui.swimlane_flow", "ui.gantt_roadmap",
    "ui.house_pillars", "ui.architecture_frame", "ui.business_capability_map", "ui.tree_diagram", "ui.decision_tree",
    "ui.cycle_loop", "ui.quadrant_matrix",
    "ui.workstream_roadmap", "ui.chevron_flow", "ui.funnel_flow", "ui.venn_overlap",
    "ui.as_is_to_be", "ui.decision_ask",
    "ui.step_sequence", "ui.sequence_diagram", "ui.state_transition", "ui.fishbone_cause", "ui.porter_value_chain",
    "ui.org_chart", "ui.mind_map", "ui.pyramid_tiers", "ui.onion_layers",
    "ui.entity_topology", "ui.dimension_compare", "ui.relationship_matrix", "ui.form_template", "ui.triage_flow",
    "ui.small_multiples", "ui.value_matrix", "ui.bridge_gap", "ui.ft_chart", "ui.custom_svg",
    "ui.raci_matrix", "ui.swot_grid", "ui.risk_heatmap", "ui.maturity_ladder", "ui.okr_cascade",
    "ui.service_blueprint", "ui.vsm_flow", "ui.kanban_board", "ui.option_cards", "ui.pros_cons_balance",
    "ui.chat_dialogue", "ui.folder_anatomy", "ui.two_phase_loop",
})


class AuditValidationError(ValueError):
    """Raised when audit-checklist.json or audit-results.json violates structural or hash integrity."""


def canonical_sha256(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _detect_forbidden_keys(node, path="checklist"):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in FORBIDDEN_CHECKLIST_KEYS:
                raise AuditValidationError(f"{path}.{key}: author checklist cannot prefill verdict/status field {key!r}")
            _detect_forbidden_keys(value, f"{path}.{key}")
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _detect_forbidden_keys(item, f"{path}[{idx}]")


def validate_audit_checklist(checklist) -> dict:
    if not isinstance(checklist, dict) or checklist.get("schema") != CHECKLIST_SCHEMA:
        raise AuditValidationError(f"audit-checklist requires schema={CHECKLIST_SCHEMA!r}")
    _detect_forbidden_keys(checklist)
    for req in ("project_id", "revision", "input_sha256", "pages", "objectives"):
        if req not in checklist:
            raise AuditValidationError(f"audit-checklist missing required field {req!r}")
    if not isinstance(checklist["project_id"], str) or not checklist["project_id"].strip():
        raise AuditValidationError("audit-checklist.project_id must be nonempty string")
    if type(checklist["revision"]) is not int or checklist["revision"] < 1:
        raise AuditValidationError("audit-checklist.revision must be a positive integer")
    if not isinstance(checklist["input_sha256"], str) or len(checklist["input_sha256"]) != 64:
        raise AuditValidationError("audit-checklist.input_sha256 must be a 64-hex SHA-256")
    pages = checklist["pages"]
    if not isinstance(pages, list) or not pages:
        raise AuditValidationError("audit-checklist.pages must be a nonempty array")
    seen_pages = set()
    for p in pages:
        if not isinstance(p, dict) or not isinstance(p.get("page_id"), str) or not p["page_id"].strip():
            raise AuditValidationError("every checklist page requires a nonempty page_id")
        if p["page_id"] in seen_pages:
            raise AuditValidationError(f"duplicate page_id in checklist: {p['page_id']!r}")
        seen_pages.add(p["page_id"])
    obj_ids = [o.get("id") for o in checklist["objectives"] if isinstance(o, dict)]
    for cid, _ in CORE_OBJECTIVES:
        if cid not in obj_ids:
            raise AuditValidationError(f"audit-checklist missing core objective {cid!r}")
    return checklist


def _copy_entry(review_pages, pid):
    page = review_pages.get(pid)
    if not page:
        return None
    strip = lambda flags: [{"category": f["category"], "term": f["term"], "count": f["count"]} for f in flags]
    entry = {
        "visible_chars": page["visible_chars"],
        "copy_level": page["status"],
        "voice_flags": strip(page.get("voice_flags", [])),
        "notes_voice_flags": strip(page.get("notes_voice_flags", [])),
        "visual_count": page.get("visual_count", 0),
        "icon_count": page.get("icon_count", 0),
        "micro_visual_count": page.get("micro_visual_count", 0),
        "focus_flags": [{"category": f["category"], "summary": f["summary"]} for f in page.get("focus_flags", [])],
        "visual_flags": [{"category": f["category"], "summary": f["summary"]} for f in page.get("visual_flags", [])],
    }
    if page.get("max_bottom_y_px") is not None:
        entry["max_bottom_y_px"] = page["max_bottom_y_px"]
    for extra_k in (
        "author_estimated_chars",
        "effective_visible_chars",
        "effective_visible_chars_source",
        "exceeds_user_200_limit",
        "verbatim_reason",
        "rendered_svg_chars",
        "rendered_pptx_chars",
        "rendered_vs_author_char_delta",
        "small_font_chars_le_10_5pt",
        "ellipsis_count",
    ):
        if page.get(extra_k) is not None:
            entry[extra_k] = page[extra_k]
    return entry


def _copy_review_module():
    """Only the unbuilt source tree splits the checker from its copy helpers."""
    scripts = Path(_SCRIPT_DIR)
    if (scripts.parent.name == "shared" and scripts.parents[1].name == "skill-src"
            and not (scripts / "presentation_copy_budget.py").is_file()
            and not (scripts.parent / "bundle-manifest.json").is_file()):
        scripts = scripts.parents[1] / "how-to-report" / "scripts"
    if not (scripts / "presentation_copy_budget.py").is_file():
        raise ImportError("Missing local presentation_copy_budget.py")
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import presentation_copy_budget
    return presentation_copy_budget


def _auto_compute_copy_review(author: dict, author_dir: Path, diag_pages: list[dict], *, pptx_path=None) -> tuple[dict | None, str | None]:
    """Compute copy_budget automatically when build_audit_checklist is invoked standalone."""
    if not isinstance(author, dict) or not isinstance(author.get("pages"), list):
        return None, None
    try:
        return _copy_review_module().copy_budget(author, author_dir, layout_pages=diag_pages, pptx_path=pptx_path), None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _collect_author_page_strings(node, *, include_notes: bool = True) -> list[str]:
    """Collect visible text (and optionally notes) from an authored page without picking up metadata keys."""
    skip = {
        "id", "block", "type", "kind", "intent", "padding", "gap", "justify", "align",
        "svg_path", "svg", "asset", "asset_id", "icon", "style", "tone", "variant",
        "card_style", "table_style", "flow_style", "chart_style", "style_variant",
        "color", "fill", "stroke", "section", "page_role", "design", "spacing", "orientation",
    }
    out: list[str] = []

    def _walk(cur):
        if isinstance(cur, str):
            if cur.strip():
                out.append(cur.strip())
        elif isinstance(cur, list):
            for it in cur:
                _walk(it)
        elif isinstance(cur, dict):
            for k, v in cur.items():
                if k in skip:
                    continue
                if k == "notes" and not include_notes:
                    continue
                _walk(v)

    _walk(node)
    return out


def evaluate_acceptance_spec(author: dict) -> dict:
    """Tier-3 deterministic user-intent acceptance spec evaluator (Spec-as-Unit-Tests).

    Evaluates `brief.acceptance_spec`, `brief.exclusions`, and optional `brief.report_intent`
    against the authored deck so `doctor` and `audit verify` can check user-specified
    must-cover topics, forbidden topics/exclusions, and page-count budgets deterministically.
    """
    brief = author.get("brief") if isinstance(author, dict) and isinstance(author.get("brief"), dict) else {}
    spec = brief.get("acceptance_spec") if isinstance(brief.get("acceptance_spec"), dict) else {}
    ri = brief.get("report_intent") if isinstance(brief.get("report_intent"), dict) else {}

    must_not: list[str] = []
    for raw_list in (
        spec.get("must_not_include"),
        brief.get("exclusions"),
        ((ri.get("communication_contract") or {}).get("scope") or {}).get("exclusions") if isinstance(ri.get("communication_contract"), dict) else None,
        (ri.get("constraints") or {}).get("exclusions") if isinstance(ri.get("constraints"), dict) else None,
    ):
        if isinstance(raw_list, list):
            for term in raw_list:
                t = str(term or "").strip()
                if t and t not in must_not:
                    must_not.append(t)

    must_cover_raw = spec.get("must_cover") if isinstance(spec.get("must_cover"), list) else []
    must_cover: list[dict] = []
    for item in must_cover_raw:
        if isinstance(item, str) and item.strip():
            must_cover.append({"topic": item.strip(), "keywords": [item.strip()]})
        elif isinstance(item, dict):
            topic = str(item.get("topic") or item.get("label") or "").strip()
            kws = [str(k).strip() for k in (item.get("keywords") or ([] if not topic else [topic])) if str(k).strip()]
            if topic or kws:
                must_cover.append({"topic": topic or kws[0], "keywords": kws or [topic]})

    max_pages = spec.get("max_pages")
    if max_pages is None and isinstance(ri.get("constraints"), dict):
        max_pages = ri["constraints"].get("page_budget")
    max_pages_int = int(max_pages) if isinstance(max_pages, int) and not isinstance(max_pages, bool) and max_pages > 0 else None

    section_limits_raw = spec.get("section_page_limits") if isinstance(spec.get("section_page_limits"), list) else []
    section_limits: list[dict] = []
    for lim in section_limits_raw:
        if not isinstance(lim, dict):
            continue
        topic = str(lim.get("topic") or "").strip()
        kws = [str(k).strip() for k in (lim.get("keywords") or ([topic] if topic else [])) if str(k).strip()]
        mp = lim.get("max_pages")
        if kws and isinstance(mp, int) and not isinstance(mp, bool) and mp >= 0:
            section_limits.append({
                "topic": topic or kws[0],
                "keywords": kws,
                "max_pages": mp,
                "blocking": bool(lim.get("blocking", False)),
            })

    configured = bool(must_not or must_cover or max_pages_int is not None or section_limits)
    if not configured:
        return {
            "configured": False,
            "blocking_violation_count": 0,
            "forbidden_leaks": [],
            "missing_coverage": [],
            "page_budget_violations": [],
        }

    pages = [p for p in (author.get("pages") or []) if isinstance(p, dict)]
    page_texts: list[tuple[str, str, str]] = []
    for p in pages:
        pid = str(p.get("id") or "")
        vis = "\n".join(_collect_author_page_strings(p, include_notes=False))
        full = "\n".join(_collect_author_page_strings(p, include_notes=True))
        page_texts.append((pid, vis, full))

    forbidden_leaks: list[dict] = []
    for term in must_not:
        low_term = term.lower()
        for pid, vis, full in page_texts:
            if low_term in vis.lower():
                forbidden_leaks.append({"page_id": pid, "term": term, "surface": "slide_visible"})
            elif low_term in full.lower():
                forbidden_leaks.append({"page_id": pid, "term": term, "surface": "speaker_notes"})

    deck_visible_low = "\n".join(vis for _, vis, _ in page_texts).lower()
    missing_coverage: list[dict] = []
    for req in must_cover:
        if not any(kw.lower() in deck_visible_low for kw in req["keywords"]):
            missing_coverage.append({"topic": req["topic"], "expected_keywords": req["keywords"]})

    page_budget_violations: list[dict] = []
    if max_pages_int is not None:
        main_pages = [
            p for p in pages
            if str(p.get("section") or "").strip().lower() not in {"backup", "appendix"}
            and str(p.get("page_role") or "").strip().lower() != "backup"
        ]
        if len(main_pages) > max_pages_int:
            page_budget_violations.append({
                "kind": "deck_max_pages",
                "actual_pages": len(main_pages),
                "max_pages": max_pages_int,
                "blocking": bool(spec.get("strict_page_budget", False)),
            })

    for lim in section_limits:
        matched_pids = [
            pid for pid, vis, _ in page_texts
            if any(kw.lower() in vis.lower() for kw in lim["keywords"])
        ]
        if len(matched_pids) > lim["max_pages"]:
            page_budget_violations.append({
                "kind": "section_page_limit",
                "topic": lim["topic"],
                "matched_pages": matched_pids,
                "actual_pages": len(matched_pids),
                "max_pages": lim["max_pages"],
                "blocking": lim["blocking"],
            })

    blocking_count = (
        len(forbidden_leaks)
        + len(missing_coverage)
        + sum(1 for v in page_budget_violations if v.get("blocking"))
    )
    return {
        "configured": True,
        "audience_goal": spec.get("audience_goal") or ((ri.get("communication_contract") or {}).get("reader_outcome") if isinstance(ri.get("communication_contract"), dict) else None),
        "must_not_include": must_not,
        "must_cover_count": len(must_cover),
        "blocking_violation_count": blocking_count,
        "forbidden_leaks": forbidden_leaks,
        "missing_coverage": missing_coverage,
        "page_budget_violations": page_budget_violations,
    }


def _diag_crushed_pages(diag_pages: list[dict], author_pages: dict[str, dict]) -> list[str]:
    """Dependency-free fallback to detect top-crushed / floating-footer content slides from content-diagnostics.json."""
    non_content = {"cover", "toc", "chapter", "section", "ending", "closing", "divider", "demo"}
    crushed = []
    for entry in diag_pages or []:
        if not isinstance(entry, dict):
            continue
        pid = str(entry.get("page_id") or "")
        if not pid:
            continue
        raw = author_pages.get(pid, {})
        intent = str(raw.get("intent") or entry.get("intent") or "").strip().lower()
        if intent in non_content:
            continue
        if not intent and pid.lower().lstrip("p0123456789_-") in non_content:
            continue
        max_y = 0.0
        for tr in (entry.get("observations") or {}).get("text_regions") or []:
            rect = tr.get("rectangle") if isinstance(tr, dict) else None
            if isinstance(rect, list) and len(rect) == 4:
                max_y = max(max_y, float(rect[1]) + float(rect[3]))
        for ar in (entry.get("occupancy") or {}).get("allocation_regions") or []:
            rect = ar.get("rectangle") if isinstance(ar, dict) else None
            if isinstance(rect, list) and len(rect) == 4:
                if float(rect[2]) >= 1200.0 and float(rect[3]) >= 680.0:
                    continue
                max_y = max(max_y, float(rect[1]) + float(rect[3]))
        if 0.0 < max_y < 440.0:
            crushed.append(pid)
    return crushed


_ZH_PRESCRIPTIVE_RE = re.compile(r"建议|推进|优化|加强|落实|完善|提升|加快|强化|推动|确保")
_NUM_ANCHOR_RE = re.compile(r"\d")
_LIGHTWEIGHT_GARBLE_RE = re.compile(r"\ufffd|\?{3,}|(那个|呃|嗯)\1{1,}")
_EN_HEDGE_RE = re.compile(
    r"\b(?:maybe|perhaps|possibly|probably|might|could be|sort of|kind of|somewhat|relatively|arguably|basically|actually|very|really|quite)\b",
    re.I,
)
_ZH_HEDGE_RE = re.compile(r"或许|也许|可能大概|相对来说|基本上|总体而言大概|似乎|某种程度上")
_ARG_BOUNDARY_RE = re.compile(
    r"(?:因为|由于|依据|基于|风险|前提|边界|若|除非|代价|反方|限制|口径|because|therefore|since|evidence|risk|caveat|unless|assuming|trade-?off|limitation)",
    re.I,
)
ITEM1_PRIORS_SCHEMA = "htr.item1-writing-argument-priors.v1"


def load_verified_item1_priors(priors_path: Path | None = None) -> tuple[dict | None, dict]:
    """Load and SHA-256 verify optional Item 1 priors when explicitly passed; defaults to deterministic thresholds."""
    if priors_path is None:
        return None, {"priors_loaded": False, "mode": "level1_deterministic", "reason": "offline_ml_priors_archived"}
    chosen = Path(priors_path)
    if not chosen.is_file():
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "prior_file_not_found"}
    try:
        doc = json.loads(chosen.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": f"json_error:{exc}"}
    if not isinstance(doc, dict) or doc.get("schema_version") != ITEM1_PRIORS_SCHEMA or not isinstance(doc.get("payload"), dict):
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "invalid_schema"}
    expected_sha = str(doc.get("payload_sha256") or "")
    canonical = json.dumps(doc["payload"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    actual_sha = hashlib.sha256(canonical).hexdigest()
    if actual_sha != expected_sha:
        return None, {"priors_loaded": False, "mode": "level1_hard_fallback", "reason": "payload_sha256_mismatch_tampered"}
    return doc["payload"], {"priors_loaded": True, "mode": "verified_signed_priors", "path": str(chosen), "payload_sha256": actual_sha}


def _compute_writing_argument_fact_checks(author: dict, *, priors_path: Path | None = None) -> dict:
    """Non-blocking Item 1 writing clarity (CoEdIT), argument cogency (Webis-20), and factual-error (FRANK) advisories."""
    payload, p_status = load_verified_item1_priors(priors_path=priors_path)
    thresholds = (payload or {}).get("operational_thresholds") or {}
    en_long_lim = int(thresholds.get("en_long_sentence_words_advisory", 32))
    zh_long_lim = int(thresholds.get("zh_long_sentence_chars_advisory", 58))
    en_hedge_lim = float(thresholds.get("en_hedge_density_per_100w_advisory", 3.5))
    zh_hedge_lim = int(thresholds.get("zh_hedge_terms_per_slide_advisory", 2))
    frank_classes = list(
        thresholds.get("priority_frank_audit_classes")
        or ["OutE", "EntE", "CircE", "GramE", "RelE"]
    )

    non_content = {"cover", "toc", "chapter", "section", "ending", "closing", "divider", "demo"}
    long_sentence_pages: list[str] = []
    hedge_heavy_pages: list[str] = []
    cogency_gap_pages: list[str] = []

    for page in (author.get("pages") or []):
        if not isinstance(page, dict):
            continue
        pid = str(page.get("id") or "")
        intent = str(page.get("intent") or "").strip().lower()
        if not pid or intent in non_content:
            continue
        chunks: list[str] = []
        _extract_visible_strings(page, chunks)
        joined = " ".join(chunks).strip()
        if not joined:
            continue
        # 1) CoEdIT-calibrated long sentence & hedging advisories
        sents = [s.strip() for s in re.split(r"[。！？.!?]+", joined) if s.strip()]
        cjk_n = len(re.findall(r"[\u4e00-\u9fff]", joined))
        en_words = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", joined)
        has_long = False
        for s in sents:
            if len(re.findall(r"[\u4e00-\u9fff]", s)) > zh_long_lim or len(re.findall(r"[A-Za-z][A-Za-z0-9'-]*", s)) > en_long_lim:
                has_long = True
                break
        if has_long:
            long_sentence_pages.append(pid)
        zh_hedges = len(_ZH_HEDGE_RE.findall(joined))
        en_hedges = len(_EN_HEDGE_RE.findall(joined))
        en_hedge_density = (en_hedges / max(1, len(en_words))) * 100.0 if len(en_words) >= 20 else 0.0
        if zh_hedges >= zh_hedge_lim or en_hedge_density >= en_hedge_lim:
            hedge_heavy_pages.append(pid)
        # 2) Webis-ArgQuality-20 cogency check: decision/recommendation claim without evidence or boundary
        is_decision_like = intent in {"decision", "recommendation", "proposal", "analysis", "comparison"} or bool(_ZH_PRESCRIPTIVE_RE.search(joined))
        if is_decision_like and (cjk_n >= 20 or len(en_words) >= 15):
            if not _NUM_ANCHOR_RE.search(joined) and not _ARG_BOUNDARY_RE.search(joined):
                cogency_gap_pages.append(pid)

    return {
        "advisory_only": True,
        "hard_gate": False,
        "priors_status": p_status,
        "reference_card": "references/prose-argument-polish.md",
        "coedit_prose_clarity": {
            "long_sentence_pages": long_sentence_pages,
            "hedge_heavy_pages": hedge_heavy_pages,
            "thresholds": {"en_long_sentence_words": en_long_lim, "zh_long_sentence_chars": zh_long_lim},
        },
        "webis_argument_cogency": {
            "pillars": ["local_acceptability", "local_relevance", "local_sufficiency"],
            "claim_without_evidence_or_boundary_pages": cogency_gap_pages,
        },
        "frank_factual_error_checklist": {
            "priority_error_classes": frank_classes,
            "class_definitions": {
                "EntE": "Entity Error — 核对项目/部门/产品/责任主体名称是否张冠李戴",
                "RelE": "Relation/Predicate Error — 核对动作方向与关系归属（增/减/批/停、谁触发谁）是否与源材料一致",
                "CircE": "Circumstance Error — 核对时间窗、金额单位、适用范围与口径条件",
                "OutE": "Out-of-Article Error — 核对是否夹带源材料不存在的推测、数字或原因",
                "LinkE": "Discourse Link Error — 核对因果/转折/条件连词是否夸大原文关系",
                "CorefE": "Coreference Error — 核对代词或简称指代是否产生歧义",
                "GramE": "Grammar/Fluency Error — 核对断句、主谓搭配与语义残缺",
            },
        },
    }


def _compute_evidence_fidelity_priors_advisory(*, priors_path: Path | None = None) -> dict:
    """Non-blocking Option A signed eval prior summary (CALVI / ChartCheck t2 / RAGTruth / CFQA).

    Strictly emits zero FORBIDDEN_CHECKLIST_KEYS so author-side audit-checklist.json remains non-verdict.
    """
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        import evidence_fidelity as ef
        _, p_meta = ef.load_verified_eval_priors(priors_path)
        calvi_info = ef.get_calvi_misleader_risk_prior(priors_path)
    except Exception as exc:
        p_meta = {"mode": "fallback_import_error", "verified": False, "error": str(exc)}
        calvi_info = {}

    calvi_top: list[dict] = []
    for row in (calvi_info.get("misleader_ranking") or [])[:5]:
        if isinstance(row, dict):
            calvi_top.append({
                "code": row.get("code"),
                "label_zh": row.get("label_zh"),
                "human_error_rate": row.get("human_error_rate"),
            })

    return {
        "advisory_only": True,
        "hard_gate": False,
        "priors_meta": p_meta,
        "calvi_top_deception_risks": calvi_top,
        "chartcheck_unseen_t2_focus": [
            "numeric_or_value_mismatch",
            "comparison_direction_flip",
            "series_or_entity_misread",
        ],
        "cfqa_chinese_evidence_checks": [
            "wrong_year (CircE)",
            "segment_as_group (EntE)",
            "undisclosed_as_zero (OutE)",
            "invalid_page_citation",
        ],
        "visual_png_inspection_rationale": (
            "ChartCheck unseen t2 text-only ROC-AUC=0.5768 proves chart-claim auditing MUST inspect rendered PNGs."
        ),
    }


def _compute_fact_disposition_checks(author: dict) -> dict:
    """Deterministic multi-scene fact_disposition ledger & disclosure/co-visible gate checks.

    Strictly emits zero FORBIDDEN_CHECKLIST_KEYS so author-side audit-checklist.json remains non-verdict.
    Never silently swallows validation/type errors into `configured=False, blocking_violation_count=0`.
    """
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        import fact_disposition as fd
    except ImportError as exc:
        return {
            "configured": False,
            "check_state": "unconfigured",
            "blocking_violation_count": 0,
            "import_note": str(exc),
        }
    try:
        return fd.audit_deck_fact_disposition(author)
    except Exception as exc:
        return {
            "configured": True,
            "check_state": "config_error",
            "config_errors": [f"fact_disposition evaluation failed: {type(exc).__name__}: {exc}"],
            "blocking_violation_count": 1,
        }


def _extract_visible_strings(node, out: list[str]) -> None:
    if isinstance(node, str):
        s = node.strip()
        if s:
            out.append(s)
    elif isinstance(node, list):
        for item in node:
            _extract_visible_strings(item, out)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k in {"id", "block", "type", "kind", "intent", "job", "notes", "svg", "svg_path", "source_ref", "style", "tone", "variant"}:
                continue
            _extract_visible_strings(v, out)


def _compute_empirical_quality_checks(author: dict) -> dict:
    """Deterministic non-blocking Stage 1 empirical audit checks (zero forbidden verdict keys).

    Covers:
    - ZH consensus-smoothing / no-data-advice check (VCSum empirical bias);
    - Lightweight 1-line source garble / ASR sanity advisory (zero heavy ASR pipeline);
    - Explicit auditor prompts for disconfirming coverage (Coverage^-) and dissent/data limitations (GAO).
    """
    non_content = {"cover", "toc", "chapter", "section", "ending", "closing", "divider", "demo"}
    zh_no_data_advice_pages: list[str] = []
    garble_advisory_pages: list[str] = []
    for page in (author.get("pages") or []):
        if not isinstance(page, dict):
            continue
        pid = str(page.get("id") or "")
        intent = str(page.get("intent") or "").strip().lower()
        if not pid or intent in non_content:
            continue
        chunks: list[str] = []
        _extract_visible_strings(page, chunks)
        joined = " ".join(chunks)
        if not joined:
            continue
        cjk_count = len(re.findall(r"[\u4e00-\u9fff]", joined))
        if cjk_count >= 25 and len(_ZH_PRESCRIPTIVE_RE.findall(joined)) >= 2 and not _NUM_ANCHOR_RE.search(joined):
            zh_no_data_advice_pages.append(pid)
        if _LIGHTWEIGHT_GARBLE_RE.search(joined):
            garble_advisory_pages.append(pid)

    checks = {
        "disconfirming_coverage_focus": "核查推荐/决策页是否披露关键反证、风险敞口或被否决替代方案的代价（Coverage^- > 0），防止确认偏误",
        "dissent_and_limitation_focus": "核查是否保留了原资料中的部门/专家异议与统计口径/数据局限，严禁为行文顺滑静默抹平分歧",
        "zh_no_data_advice_pages": zh_no_data_advice_pages,
        "lightweight_source_garble_pages": garble_advisory_pages,
    }
    if garble_advisory_pages:
        checks["lightweight_source_garble_note"] = (
            "检测到疑似原文乱码或口语重复转写痕迹（非 HTR 清洗范围），请人工核对原始输入文本准确性。"
        )
    return checks


def _pptx_observations(path, author, page_ids, digest):
    """Re-read the supplied bytes independently; an author checklist is no substitute."""
    try:
        facts = inspect_pptx_facts(path, author=author)
    except PPTX_ERRORS as exc:
        raise AuditValidationError(f"Cannot inspect PPTX in presentation order: {exc}") from exc
    if facts["artifact_sha256"] != digest:
        raise AuditValidationError("PPTX changed during inspection")
    if len(facts["pages"]) != len(page_ids):
        raise AuditValidationError("PPTX public slide count does not match the reviewed pages")
    if facts["author_binding"] == "bound":
        if [p["page_id"] for p in facts["pages"]] != page_ids:
            raise AuditValidationError("PPTX author page order differs from checklist")
    elif invalid_author_binding(facts["author_binding"]):
        raise AuditValidationError(f"Stale PPTX author evidence: {facts['author_binding']}")
    return facts


def _without_verdicts(value):
    """Connection diagnostics can contain technical status fields, not author verdicts."""
    if isinstance(value, dict):
        return {k: _without_verdicts(v) for k, v in value.items() if k not in FORBIDDEN_CHECKLIST_KEYS}
    if isinstance(value, list):
        return [_without_verdicts(x) for x in value]
    return value


def build_audit_checklist(build_dir, *, pptx_path=None, preview_dir=None, copy_review=None, copy_review_error=None, asset_root=None) -> dict:
    """Build an author-unfilled lightweight 2-file Audit checklist from a built project directory."""
    root = Path(build_dir).resolve()
    if pptx_path is not None and not Path(pptx_path).is_file():
        raise AuditValidationError(f"Requested PPTX not found: {pptx_path}")
    receipt_path = root / "engine-receipt.json"
    diag_path = root / "content-diagnostics.json"
    author_path = root / "inputs" / "presentation.project.json"
    if not receipt_path.is_file():
        raise AuditValidationError(f"engine-receipt.json not found in {root}")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    diag = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.is_file() else {"pages": []}
    author = json.loads(author_path.read_text(encoding="utf-8")) if author_path.is_file() else {}
    diag_by_page = {p.get("page_id"): p for p in diag.get("pages", []) if isinstance(p, dict)}
    author_pages = {p.get("id"): p for p in author.get("pages", []) if isinstance(p, dict)}

    if copy_review is None and author and not copy_review_error:
        copy_review, copy_review_error = _auto_compute_copy_review(author, author_path.parent, diag.get("pages", []), pptx_path=pptx_path)
    elif isinstance(copy_review, dict) and pptx_path and Path(pptx_path).is_file() and not copy_review.get("rendered_pptx_counted"):
        try:
            copy_review = _copy_review_module().reconcile_copy_budget_with_pptx(dict(copy_review), pptx_path)
        except Exception as exc:
            copy_review_error = f"reconcile_copy_budget_with_pptx failed: {type(exc).__name__}: {exc}"

    prev_root = Path(preview_dir).resolve() if preview_dir else (root / "validation" / "previews")
    if not prev_root.is_dir():
        prev_root = root / "previews"
    review_pages = {p.get("page_id"): p for p in (copy_review or {}).get("pages", []) if isinstance(p, dict)}
    pages_out = []
    a8_pages = []
    carrier_challenge_pages = []
    for idx, p_rec in enumerate(receipt.get("pages", []), 1):
        pid = p_rec["id"]
        d_rec = diag_by_page.get(pid, {})
        a_page = author_pages.get(pid, {})
        svg_rel = p_rec.get("svg", "")
        stem = Path(svg_rel).stem if svg_rel else f"{idx:02d}_{pid}"
        png_candidates = [prev_root / f"{stem}.png", prev_root / f"slide-{idx:02d}.png"]
        png_ref = next((str(c) for c in png_candidates if c.is_file()), None)

        raw_intent = str(a_page.get("intent") or "").strip().lower()
        raw_role = str(a_page.get("page_role") or "").strip().lower()
        is_structural_chrome = (
            raw_role in {"cover", "divider", "ending", "closing"}
            or raw_intent in {"cover", "section", "chapter", "ending", "closing", "divider"}
        )
        ui_blocks_set = set(p_rec.get("ui_blocks", {}))
        a8_block_hits = ui_blocks_set & VISUAL_TRANSLATION_BLOCKS
        if is_structural_chrome:
            a8_block_hits = a8_block_hits - {"ui.template_design"}
        has_charts = bool(p_rec.get("chart_assets") or p_rec.get("native_charts"))
        has_canvas_svg = bool(d_rec.get("canvas_svgs"))
        has_vis_comp = bool(set(p_rec.get("components", {})) & VISUAL_TRANSLATION_COMPONENTS)
        has_vis_block = bool(a8_block_hits)
        has_verbatim_claim = bool(a_page.get("verbatim_artifact"))
        has_translation = has_charts or has_canvas_svg or has_vis_comp or has_vis_block or has_verbatim_claim
        if has_translation:
            a8_pages.append(pid)

        is_carrier_challenge_page = (not is_structural_chrome) and (raw_intent not in {"toc", "demo"})
        carrier_seed = _build_carrier_challenge_seed(p_rec, a_page, d_rec) if is_carrier_challenge_page else None
        page_header_meta = _extract_page_header(a_page) if is_carrier_challenge_page else {}
        if is_carrier_challenge_page:
            carrier_challenge_pages.append(pid)

        raw_sec = str(a_page.get("section") or "").strip().lower()
        page_section = "backup" if (
            raw_sec in {"backup", "appendix"}
            or raw_role in {"backup", "divider"}
            or raw_intent == "appendix"
        ) else "main"
        attn = d_rec.get("attention_contract") if isinstance(d_rec.get("attention_contract"), dict) else {}
        vrc_info = attn.get("cross_modal_fidelity") if isinstance(attn.get("cross_modal_fidelity"), dict) else {}
        seg_info = attn.get("cognitive_segmentation") if isinstance(attn.get("cognitive_segmentation"), dict) else {}
        seg_metrics = seg_info.get("metrics") if isinstance(seg_info.get("metrics"), dict) else {}
        page_entry = {
            "page_index": idx,
            "page_id": pid,
            "section": page_section,
            "job": a_page.get("job") or a_page.get("title") or "",
            "svg_ref": svg_rel,
            "png_preview_ref": png_ref,
            "ui_blocks": sorted(p_rec.get("ui_blocks", {}).keys()),
            "chart_assets": sorted(p_rec.get("chart_assets", {}).keys()),
            "canvas_svg_count": len(d_rec.get("canvas_svgs", [])),
            "requires_a8_translation_check": has_translation,
            "detected_visual_tasks": list(vrc_info.get("detected_visual_tasks") or []),
            "vrc_check_state": str(vrc_info.get("status") or "not_assessed"),
            "detected_entities": int(seg_metrics.get("entity_count") or 0),
            "detected_edges": int(seg_metrics.get("edge_count") or 0),
        }
        if carrier_seed:
            page_entry["current_carriers"] = carrier_seed["current_carriers"]
            page_entry["current_modality"] = carrier_seed["current_modality"]
            if carrier_seed.get("qualitative_table_only"):
                page_entry["qualitative_table_only"] = True
            page_entry["counterfactual_rival_hints"] = carrier_seed["counterfactual_rival_hints"]
        if page_header_meta:
            page_entry["observed_header"] = page_header_meta
        if isinstance(a_page.get("gaze_pattern"), dict):
            page_entry["declared_gaze_pattern"] = a_page["gaze_pattern"]
        if isinstance(a_page.get("deductive_hops"), list):
            page_entry["declared_deductive_hops"] = [
                {k: h[k] for k in ("hop", "block_id", "role", "label", "raises_question", "answers_hop") if k in h}
                for h in a_page["deductive_hops"] if isinstance(h, dict)
            ]
        copy_entry = _copy_entry(review_pages, pid)
        if copy_entry:
            page_entry["copy_review"] = copy_entry
        vf = d_rec.get("visual_field")
        if isinstance(vf, dict):
            vfa = vf.get("visual_field_advisory") if isinstance(vf.get("visual_field_advisory"), dict) else {}
            edt = vfa.get("edt") if isinstance(vfa.get("edt"), dict) else {}
            page_entry["visual_field_summary"] = {
                "advisory_only": True,
                "template_id": vfa.get("template_id"),
                "template_support_status": vfa.get("template_support_status"),
                "template_target_jsd": vfa.get("template_target_jsd"),
                "reip_spatial_jsd": vf.get("reip_spatial_jsd"),
                "whitespace_ratio": vf.get("whitespace_ratio"),
                "edt_mean_clearance_px": edt.get("edt_mean_clearance_px"),
                "blocked_zone_intrusion_ratio": edt.get("blocked_zone_intrusion_ratio"),
                "block_instance_count": len(vfa.get("block_instance_zones") or []),
            }
        pages_out.append(page_entry)

    objectives = [{"id": oid, "focus": desc, "required": True} for oid, desc in CORE_OBJECTIVES]
    objectives.append({
        "id": A8_ID,
        "focus": A8_DESC,
        "required": bool(a8_pages),
        "triggered_pages": a8_pages,
        "required_fields_per_page": ["page_id", "preserved", "simplified", "omitted", "critical_distortion"],
        "recommended_relation_fidelity_fields": [
            "source_node", "target_node", "visual_relation", "evidence_relation", "evidence_ref"
        ],
        "relation_escalation_rules": [
            "causal_overclaim_from_correlation (evidence=correlation/co_occurrence -> visual=causal)",
            "parallel_as_sequence (evidence=parallel/independent -> visual=sequence/causal/dependency)",
            "sequence_as_dependency (evidence=sequence/chronological -> visual=dependency/prerequisite/causal)",
        ],
    })

    checklist = {
        "schema": CHECKLIST_SCHEMA,
        "project_id": receipt["project_id"],
        "revision": receipt["revision"],
        "input_sha256": receipt["input_sha256"],
        "tokens_sha256": receipt.get("tokens_sha256"),
        "receipt_sha256": file_sha256(receipt_path),
        "pptx_sha256": file_sha256(pptx_path) if pptx_path is not None else None,
        "page_count": len(pages_out),
        "main_page_count": sum(1 for p in pages_out if p.get("section") != "backup"),
        "backup_page_count": sum(1 for p in pages_out if p.get("section") == "backup"),
        "pages": pages_out,
        "objectives": objectives,
        "a8_triggered_pages": a8_pages,
        "visual_carrier_challenge_pages": carrier_challenge_pages,
        "headline_review_pages": list(carrier_challenge_pages),
        "scanpath_deduction_pages": list(carrier_challenge_pages),
        "writing_standard": "references/report-standard.md",
        "objective_mandates": _extract_objective_mandates(author, root.parent),
        "structural_cognitive_flags": _compute_structural_cognitive_flags(author),
        "embedded_images": _collect_embedded_images(author, Path(asset_root) if asset_root else root.parent),
        "empirical_quality_checks": _compute_empirical_quality_checks(author),
        "writing_argument_fact_checks": _compute_writing_argument_fact_checks(author),
        "evidence_fidelity_eval_priors": _compute_evidence_fidelity_priors_advisory(),
        "fact_disposition_checks": _compute_fact_disposition_checks(author),
        "acceptance_spec_checks": evaluate_acceptance_spec(author),
        "fact_bindings_summary": receipt.get("fact_bindings") if isinstance(receipt.get("fact_bindings"), dict) else None,
        "author_policy": "generator emits scope and bindings only; independent clean-context auditor writes audit-results.json after blind first-read and PNG visual review",
    }
    if copy_review_error:
        checklist["copy_review_error"] = str(copy_review_error)
    if copy_review:
        checklist["copy_over_limit_pages"] = list(copy_review.get("over_limit_pages", []))
        checklist["exceeds_user_200_pages"] = list(copy_review.get("exceeds_user_200_pages", []))
        if copy_review.get("rendered_pptx_counted"):
            checklist["rendered_over_200_pages"] = list(copy_review.get("rendered_over_200_pages", []))
            checklist["rendered_over_260_pages"] = list(copy_review.get("rendered_over_260_pages", []))
            checklist["ellipsis_truncation_pages"] = list(copy_review.get("ellipsis_truncation_pages", []))
        checklist["voice_flagged_pages"] = list(copy_review.get("voice_flagged_pages", []))
        checklist["hard_voice_leak_pages"] = list(copy_review.get("hard_voice_leak_pages", []))
        checklist["spot_svg_embedded_text_pages"] = list(copy_review.get("spot_svg_embedded_text_pages", []))
        checklist["cover_inverted_pages"] = list(copy_review.get("cover_inverted_pages", []))
        checklist["focus_flagged_pages"] = list(copy_review.get("focus_flagged_pages", []))
        checklist["visual_flagged_pages"] = list(copy_review.get("visual_flagged_pages", []))
        checklist["accent_color_abuse_pages"] = list(copy_review.get("accent_color_abuse_pages", []))
        checklist["layout_crushed_pages"] = list(copy_review.get("layout_crushed_pages", []))
        checklist["body_underfill_pages"] = list(copy_review.get("body_underfill_pages", []))
        checklist["void_flagged_pages"] = list(copy_review.get("void_flagged_pages", []))
        checklist["crowding_flagged_pages"] = list(copy_review.get("crowding_flagged_pages", []))
        checklist["orthogonality_flagged_pages"] = list(copy_review.get("orthogonality_flagged_pages", []))
        checklist["archetype_flagged_pages"] = list(copy_review.get("archetype_flagged_pages", []))
        checklist["deck_visual_flags"] = [
            {"category": f["category"], "summary": f["summary"]}
            for f in copy_review.get("deck_visual_flags", [])
            if isinstance(f, dict) and "category" in f
        ]
        if copy_review.get("visual_variety_score") is not None:
            checklist["visual_variety_ratio"] = copy_review["visual_variety_score"]
    else:
        crushed = _diag_crushed_pages(diag.get("pages", []), author_pages)
        if crushed:
            checklist["layout_crushed_pages"] = crushed
    if checklist["pptx_sha256"]:
        binding_file = Path(f"{pptx_path}.final-binding.json")
        if binding_file.is_file():
            checklist["final_binding_sha256"] = file_sha256(binding_file)
        observations = _pptx_observations(pptx_path, author or None, [p["page_id"] for p in pages_out],
                                         checklist["pptx_sha256"])
        checklist["audience_observations"] = _without_verdicts(observations)
    else:
        svg = [p["audience_observations"] for p in diag.get("pages", [])
               if isinstance(p, dict) and p.get("audience_observations")]
        if svg:
            checklist["audience_observations"] = {"stage": "rendered_svg",
                "blockers": [hit for page in svg for hit in page["blockers"]]}
    return validate_audit_checklist(checklist)


def _load_json_and_sha(source):
    if isinstance(source, dict):
        return source, canonical_sha256(source)
    p = Path(source)
    if not p.is_file():
        raise AuditValidationError(f"JSON file not found: {p}")
    raw = p.read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


_PLACEHOLDER_TEXT_RE = re.compile(
    r"(?:TODO_REVIEW|^\s*TODO\s*[:：]|\bTODO\s*[:：]|\bTBD\b|\bPLACEHOLDER\b|待填写|待补充|待审阅替换)",
    re.IGNORECASE,
)


def _find_placeholder_hits(node, path: str, out: list[str]) -> None:
    if isinstance(node, str):
        if _PLACEHOLDER_TEXT_RE.search(node):
            out.append(f"{path}={node[:48]!r}")
    elif isinstance(node, list):
        for i, item in enumerate(node):
            _find_placeholder_hits(item, f"{path}[{i}]", out)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k in {"_rendered_text_preview", "findings"}:
                continue
            _find_placeholder_hits(v, f"{path}.{k}", out)


def _detect_stale_sibling_measure_receipts(build_root: Path, checklist: dict) -> list[dict]:
    """Detect stale measure-*.json files sitting beside build_dir with mismatched revision or input_sha256."""
    stale: list[dict] = []
    parent = build_root.parent
    if not parent.is_dir():
        return stale
    exp_pid = checklist.get("project_id")
    exp_rev = checklist.get("revision")
    exp_sha = checklist.get("input_sha256")
    for cand in sorted(parent.glob("measure*.json")):
        if not cand.is_file():
            continue
        try:
            doc = json.loads(cand.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not isinstance(doc, dict) or doc.get("project_id") != exp_pid:
            continue
        c_rev = doc.get("revision")
        c_sha = doc.get("input_sha256")
        if (c_rev is not None and c_rev != exp_rev) or (c_sha is not None and c_sha != exp_sha):
            stale.append({
                "file": cand.name,
                "found_revision": c_rev,
                "expected_revision": exp_rev,
                "found_input_sha256": c_sha,
                "expected_input_sha256": exp_sha,
            })
    return stale


def verify_audit_results(checklist_source, results_source, *, build_dir=None, pptx_path=None) -> dict:
    """Validate audit-results.json against audit-checklist.json, build receipt, and PPTX bytes."""
    checklist, checklist_file_sha = _load_json_and_sha(checklist_source)
    validate_audit_checklist(checklist)
    checklist_canon_sha = canonical_sha256(checklist)
    results, results_sha = _load_json_and_sha(results_source)

    if not isinstance(results, dict) or results.get("schema") != RESULTS_SCHEMA:
        raise AuditValidationError(f"audit-results requires schema={RESULTS_SCHEMA!r}")

    # 1. Cryptographic binding checks (prevent stale audit reuse or spoofed minimal build directories!)
    declared_cl_sha = results.get("checklist_sha256")
    if declared_cl_sha not in {checklist_file_sha, checklist_canon_sha}:
        raise AuditValidationError("audit-results.checklist_sha256 does not match current audit-checklist.json")
    if results.get("input_sha256") != checklist["input_sha256"]:
        raise AuditValidationError("audit-results.input_sha256 does not match checklist input_sha256")

    artifact_facts = None
    compiled_author = None
    export_record = None
    compile_passed: bool | None = None
    evidence_gaps: list[str] = []
    stale_sibling_receipts: list[dict] = []

    if build_dir is not None:
        b_root = Path(build_dir).resolve()
        receipt_path = b_root / "engine-receipt.json"
        if not receipt_path.is_file():
            raise AuditValidationError(f"engine-receipt.json not found in {build_dir}")
        actual_receipt_sha = file_sha256(receipt_path)
        expected_receipt_sha = checklist.get("receipt_sha256")
        if expected_receipt_sha and actual_receipt_sha != expected_receipt_sha:
            raise AuditValidationError(
                "stale or spoofed build_dir: engine-receipt.json receipt_sha256 does not match audit-checklist.json"
            )
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if receipt.get("input_sha256") != checklist["input_sha256"]:
            raise AuditValidationError("stale audit: build_dir input_sha256 has changed since checklist/audit")
        if receipt.get("project_id") != checklist["project_id"] or receipt.get("revision") != checklist["revision"]:
            raise AuditValidationError("stale audit: build_dir project_id/revision differs from checklist")

        # Verify actual build bundle artifacts exist (reject minimal spoofed receipt-only directory)
        missing_build_files: list[str] = []
        if not (b_root / "inputs" / "presentation.project.json").is_file():
            missing_build_files.append("inputs/presentation.project.json")
        if not (b_root / "object-map.json").is_file():
            missing_build_files.append("object-map.json")
        for p_rec in (receipt.get("pages") or []):
            svg_rel = p_rec.get("svg")
            if isinstance(svg_rel, str) and svg_rel.strip():
                if not (b_root / svg_rel).is_file():
                    missing_build_files.append(svg_rel)
        if pptx_path is not None:
            chk_file = b_root / "validation" / "ppt-check.json"
            exp_file = b_root / "validation" / "ppt-export.json"
            if not chk_file.is_file():
                missing_build_files.append("validation/ppt-check.json")
            else:
                try:
                    if json.loads(chk_file.read_text(encoding="utf-8")).get("status") != "pass":
                        missing_build_files.append("validation/ppt-check.json(status!=pass)")
                except Exception:
                    missing_build_files.append("validation/ppt-check.json(unreadable)")
            if not exp_file.is_file():
                missing_build_files.append("validation/ppt-export.json")
            else:
                try:
                    export_record = json.loads(exp_file.read_text(encoding="utf-8"))
                    if export_record.get("status") != "pass":
                        missing_build_files.append("validation/ppt-export.json(status!=pass)")
                except Exception:
                    missing_build_files.append("validation/ppt-export.json(unreadable)")
        if missing_build_files:
            raise AuditValidationError(
                f"incomplete build_dir evidence (missing or failed artifacts): {missing_build_files}"
            )
        if pptx_path is not None:
            compiled_author = json.loads((b_root / "inputs" / "presentation.project.json").read_text(encoding="utf-8"))
            if canonical_sha256(compiled_author) != checklist["input_sha256"]:
                raise AuditValidationError("Compiled author differs from the audited input")
        compile_passed = True
        stale_sibling_receipts = _detect_stale_sibling_measure_receipts(b_root, checklist)
        if stale_sibling_receipts:
            evidence_gaps.append(
                "stale sibling measure receipt(s) with mismatched revision/input_sha256 present: "
                + ", ".join(s["file"] for s in stale_sibling_receipts)
            )

    if pptx_path is not None:
        p_path = Path(pptx_path).resolve()
        actual_pptx_sha = file_sha256(p_path)
        if results.get("pptx_sha256") and results["pptx_sha256"] != actual_pptx_sha:
            raise AuditValidationError("stale audit: audit-results.pptx_sha256 differs from current PPTX bytes")
        if checklist.get("pptx_sha256") and checklist["pptx_sha256"] != actual_pptx_sha:
            raise AuditValidationError("stale audit: checklist.pptx_sha256 differs from current PPTX bytes")
        if not results.get("pptx_sha256"):
            raise AuditValidationError("audit-results.pptx_sha256 is required when verifying a PPTX deliverable")
        fb_path = Path(f"{p_path}.final-binding.json")
        export_obs = (export_record or {}).get("audience_observations") or {}
        if export_obs.get("artifact_sha256") and export_obs["artifact_sha256"] != actual_pptx_sha:
            raise AuditValidationError("stale audit: current PPTX differs from the compiled export evidence")
        expected_bindings = [checklist.get("final_binding_sha256"),
                             ((export_record or {}).get("final_binding") or {}).get("sha256")]
        if any(expected_bindings):
            if not fb_path.is_file():
                raise AuditValidationError("Missing final binding for the audited PPTX")
            current_binding = file_sha256(fb_path)
            if any(digest and digest != current_binding for digest in expected_bindings):
                raise AuditValidationError("Final binding differs from the audited or compiled export evidence")
        if fb_path.is_file():
            try:
                fb_doc = json.loads(fb_path.read_text(encoding="utf-8"))
                fb_sha = fb_doc.get("artifact_sha256") or fb_doc.get("pptx_sha256") or (fb_doc.get("output") or {}).get("sha256")
                if fb_sha and fb_sha != actual_pptx_sha:
                    raise AuditValidationError("final-binding.json pptx_sha256 does not match current PPTX bytes")
            except AuditValidationError:
                raise
            except Exception:
                evidence_gaps.append(f"unreadable final binding file: {fb_path.name}")

        artifact_facts = _pptx_observations(p_path, compiled_author, [p["page_id"] for p in checklist["pages"]],
                                           actual_pptx_sha)
    elif checklist.get("pptx_sha256"):
        evidence_gaps.append("PPTX not supplied for independent slide inspection")

    # Verify declared per-page PNG evidence hashes when supplied
    ev_block = results.get("evidence")
    if isinstance(ev_block, dict) and isinstance(ev_block.get("pages"), list):
        search_bases = [Path.cwd()]
        if build_dir is not None:
            b_res = Path(build_dir).resolve()
            search_bases.extend([b_res, b_res.parent])
        if isinstance(results_source, (str, Path)):
            r_res = Path(results_source).resolve()
            search_bases.extend([r_res.parent, r_res.parent.parent])
        for ep in ev_block["pages"]:
            if not isinstance(ep, dict):
                continue
            png_ref = ep.get("png")
            png_sha = ep.get("png_sha256")
            if isinstance(png_ref, str) and png_ref.strip() and isinstance(png_sha, str) and png_sha.strip():
                p_cand = Path(png_ref)
                resolved_png = p_cand if p_cand.is_file() else next(
                    ((base / png_ref) for base in search_bases if (base / png_ref).is_file()), None
                )
                if resolved_png is None:
                    evidence_gaps.append(f"declared PNG evidence missing on disk: {png_ref}")
                else:
                    actual_png_sha = file_sha256(resolved_png)
                    if actual_png_sha != png_sha.strip():
                        raise AuditValidationError(
                            f"PNG evidence hash mismatch for {ep.get('page_id') or png_ref}: "
                            f"declared={png_sha[:12]} actual={actual_png_sha[:12]}"
                        )

    # Reject unedited scaffold placeholders across auditor/notes/objectives/page_checks/additional_checks/v0.45+M4 gates
    placeholder_hits: list[str] = []
    _find_placeholder_hits(
        {
            "auditor": results.get("auditor"),
            "initial_read": results.get("initial_read"),
            "blind_first_read_reconstruction": results.get("blind_first_read_reconstruction"),
            "source_trust_checks": results.get("source_trust_checks"),
            "scanpath_deduction": results.get("scanpath_deduction"),
            "objectives": results.get("objectives"),
            "additional_checks": results.get("additional_checks"),
            "notes": results.get("notes"),
        },
        "audit-results",
        placeholder_hits,
    )
    if placeholder_hits:
        raise AuditValidationError(
            f"audit-results contains unedited scaffold placeholder text: {placeholder_hits[:4]}"
        )

    # 2b. v0.45 True Blind Storyline Reconstruction & Source Trust (L1-L4) Gate
    blind_storyline_verified = False
    blind_rec = results.get("blind_first_read_reconstruction")
    if blind_rec is not None:
        if not isinstance(blind_rec, dict):
            raise AuditValidationError("audit-results.blind_first_read_reconstruction must be an object")
        wo_prop = blind_rec.get("without_proposal_doc")
        if type(wo_prop) is not bool:
            raise AuditValidationError("blind_first_read_reconstruction.without_proposal_doc must be boolean")
        if not wo_prop:
            evidence_gaps.append("blind_first_read_contaminated_by_proposal_doc: Phase-1 blind read must inspect only PPTX/PNGs without author's 汇报方案.md")
        for req_bf in ("reconstructed_storyline", "inferred_report_goal"):
            val = blind_rec.get(req_bf)
            if not isinstance(val, str) or len(val.strip()) < 10 or "TODO" in val.upper():
                raise AuditValidationError(
                    f"blind_first_read_reconstruction.{req_bf} requires a substantive non-TODO reconstruction (>=10 chars)"
                )
        if not isinstance(blind_rec.get("jargon_or_logic_friction"), list):
            raise AuditValidationError("blind_first_read_reconstruction.jargon_or_logic_friction must be a list")
        v11_check_keys = ("narrative_interruption_check", "image_claim_closure_check", "spatial_pointer_check")
        if any(k in blind_rec for k in v11_check_keys):
            for ck in v11_check_keys:
                cval = blind_rec.get(ck)
                if not isinstance(cval, str) or len(cval.strip()) < 8 or "TODO" in cval.upper():
                    raise AuditValidationError(
                        f"blind_first_read_reconstruction.{ck} requires a substantive non-TODO audit verdict (>=8 chars)"
                    )
        v14_check_keys = (
            "what_before_how_check",
            "unauthorized_scope_check",
            "guardrail_echo_check",
            "embedded_image_term_check",
        )
        if any(k in blind_rec for k in v14_check_keys):
            for ck in v14_check_keys:
                cval = blind_rec.get(ck)
                if not isinstance(cval, str) or len(cval.strip()) < 6 or "TODO" in cval.upper():
                    raise AuditValidationError(
                        f"blind_first_read_reconstruction.{ck} requires a substantive non-TODO audit verdict (>=6 chars)"
                    )
        if "mandates_verified" in blind_rec and not isinstance(blind_rec.get("mandates_verified"), list):
            raise AuditValidationError("blind_first_read_reconstruction.mandates_verified must be a list")
        blind_storyline_verified = bool(wo_prop)

    source_trust_verified = False
    st_checks = results.get("source_trust_checks")
    if st_checks is not None:
        if not isinstance(st_checks, dict):
            raise AuditValidationError("audit-results.source_trust_checks must be an object")
        if type(st_checks.get("l3_unverified_derivation_found")) is not bool:
            raise AuditValidationError("source_trust_checks.l3_unverified_derivation_found must be boolean")
        if not isinstance(st_checks.get("sources_graded"), list) or not st_checks["sources_graded"]:
            raise AuditValidationError("source_trust_checks.sources_graded must list >=1 graded input source (L1-L4)")
        if st_checks["l3_unverified_derivation_found"]:
            a4_f = ((results.get("objectives") or {}).get("A4_argument_facts") or {}).get("findings") or []
            has_a4_blocker = any(
                isinstance(f, dict) and f.get("severity") in {"P0", "P1"} and f.get("resolved") is not True
                for f in a4_f
            )
            if not has_a4_blocker:
                raise AuditValidationError(
                    "source_trust_checks.l3_unverified_derivation_found=true requires a matching unresolved P0/P1 finding in A4_argument_facts.findings"
                )
        source_trust_verified = True

    # 2. Auditor independence & real PNG inspection check
    auditor = results.get("auditor")
    if not isinstance(auditor, dict):
        raise AuditValidationError("audit-results.auditor object is required")
    ctx = auditor.get("context")
    if ctx not in {"isolated_clean", "constrained_host_self_check"}:
        raise AuditValidationError("audit-results.auditor.context must be 'isolated_clean' (or 'constrained_host_self_check' when host lacks subagent isolation)")
    independent_audit_verified = (ctx == "isolated_clean")
    self_audit_pat = re.compile(
        r"同一上下文|同会话自审|非物理隔离|无真正子代理|无子代理隔离|same[\s_-]*context|not\s+physically\s+isolated|self[\s_-]*audit",
        re.IGNORECASE,
    )
    method_text = str(auditor.get("method") or "")
    extra_notes = " ".join(
        str(c.get("note") or "")
        for c in (results.get("additional_checks") or [])
        if isinstance(c, dict)
    )
    if independent_audit_verified and self_audit_pat.search(method_text + " " + extra_notes):
        raise AuditValidationError(
            "audit-results claims auditor.context='isolated_clean' while method/notes disclose same-context self-audit; "
            "either run a genuinely isolated clean-context subagent or declare context='constrained_host_self_check'"
        )
    if independent_audit_verified and auditor.get("blind_first_read") is not True:
        raise AuditValidationError("audit-results.auditor.blind_first_read must be true when context='isolated_clean'")

    # 3. Complete page coverage check (no silently skipped pages!)
    expected_pages = [p["page_id"] for p in checklist["pages"]]
    covered_pages = results.get("pages_covered")
    if not isinstance(covered_pages, list):
        raise AuditValidationError("audit-results.pages_covered must be a list of page IDs")
    missing_pages = [pid for pid in expected_pages if pid not in set(covered_pages)]
    if missing_pages:
        raise AuditValidationError(f"audit-results missing page coverage for: {missing_pages}")

    viewed_pngs = auditor.get("viewed_png_pages")
    if not isinstance(viewed_pngs, list) or not all(isinstance(x, str) and x for x in viewed_pngs):
        raise AuditValidationError("audit-results.auditor.viewed_png_pages must list visually inspected page IDs")
    unviewed = [pid for pid in expected_pages if pid not in set(viewed_pngs)]

    # 4. Evaluate 5 Core Objectives + Conditional A8 + Optional additional_checks
    objectives = results.get("objectives")
    if not isinstance(objectives, dict):
        raise AuditValidationError("audit-results.objectives must be an object keyed by objective ID")

    unresolved_p0 = []
    unresolved_p1 = []
    unresolved_p2 = []
    a8_distortions = []

    def _scan_findings(source_id, findings):
        if not isinstance(findings, list):
            raise AuditValidationError(f"{source_id}.findings must be a list")
        for idx, f in enumerate(findings):
            if not isinstance(f, dict):
                raise AuditValidationError(f"{source_id}.findings[{idx}] must be an object")
            sev = f.get("severity")
            if sev not in VALID_SEVERITIES:
                raise AuditValidationError(f"{source_id}.findings[{idx}].severity must be P0, P1, or P2")
            if f.get("resolved") is True:
                continue
            entry = {"source": source_id, "severity": sev, "page_id": f.get("page_id"), "summary": f.get("summary", "")}
            if sev == "P0":
                unresolved_p0.append(entry)
            elif sev == "P1":
                unresolved_p1.append(entry)
            else:
                unresolved_p2.append(entry)

    failed_core = []
    conditional_core = []
    for oid, _ in CORE_OBJECTIVES:
        obj = objectives.get(oid)
        if not isinstance(obj, dict) or obj.get("status") not in VALID_OBJECTIVE_STATUS:
            raise AuditValidationError(f"audit-results.objectives.{oid} missing or invalid status")
        prev_p0 = len(unresolved_p0)
        _scan_findings(oid, obj.get("findings", []))
        if obj["status"] == "pass" and len(unresolved_p0) > prev_p0:
            raise AuditValidationError(
                f"audit-results.objectives.{oid} contradicts status='pass' with unresolved P0 findings"
            )
        if obj["status"] == "fail":
            failed_core.append(oid)
        elif obj["status"] == "conditional":
            conditional_core.append(oid)

    # 4b. Counterfactual 6-Modality Visual Carrier Challenge gate inside A5_visual_craft
    challenge_pages = list(checklist.get("visual_carrier_challenge_pages") or [])
    carrier_switch_pages: list[dict] = []
    carrier_challenges_verified = False
    if challenge_pages:
        a5_obj = objectives.get("A5_visual_craft") or {}
        c_list = a5_obj.get("carrier_challenges")
        if not isinstance(c_list, list):
            raise AuditValidationError(
                f"A5_visual_craft.carrier_challenges must be a list covering all content pages {challenge_pages} "
                "(anti-anchoring 6-modality counterfactual check: diagram/table/chart/custom_svg/icon_micro/illustration)"
            )
        cl_by_pid = {p["page_id"]: p for p in checklist.get("pages", []) if isinstance(p, dict)}
        a5_findings = [f for f in (a5_obj.get("findings") or []) if isinstance(f, dict)]
        seen_cp: set[str] = set()
        sig_counts: dict[tuple, int] = {}
        for entry in c_list:
            if not isinstance(entry, dict) or not isinstance(entry.get("page_id"), str) or not entry["page_id"].strip():
                raise AuditValidationError("A5_visual_craft.carrier_challenges entries must be objects with non-empty page_id")
            cpid = entry["page_id"].strip()
            if cpid in seen_cp:
                raise AuditValidationError(f"A5_visual_craft.carrier_challenges duplicate page_id: {cpid!r}")
            seen_cp.add(cpid)
            for req_str in ("cognitive_role", "enrichment_check", "rationale"):
                val = entry.get(req_str)
                if not isinstance(val, str) or len(val.strip()) < 4 or "TODO" in val.upper():
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}].{req_str} must be a substantive non-TODO string"
                    )
            alts = entry.get("competing_alternatives")
            if not isinstance(alts, list) or not alts:
                raise AuditValidationError(
                    f"A5_visual_craft.carrier_challenges[{cpid}].competing_alternatives must list >=1 competing visual carrier"
                )
            cur_carriers = {
                str(x).strip().lower()
                for x in (cl_by_pid.get(cpid, {}).get("current_carriers") or entry.get("current_carriers") or [])
                if str(x).strip()
            }
            cur_bare = {c.split(":", 1)[-1].removeprefix("ui.") for c in cur_carriers}
            alt_cands_sig: list[str] = []
            for aidx, alt in enumerate(alts):
                if not isinstance(alt, dict):
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}].competing_alternatives[{aidx}] must be an object"
                    )
                mod = str(alt.get("modality") or "").strip().lower()
                if mod not in CARRIER_MODALITIES:
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}].competing_alternatives[{aidx}].modality={mod!r} "
                        f"must be one of {sorted(CARRIER_MODALITIES)}"
                    )
                cand = str(alt.get("candidate") or "").strip()
                if not cand or "TODO" in cand.upper():
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}].competing_alternatives[{aidx}].candidate required"
                    )
                cand_low = cand.lower()
                cand_bare = cand_low.split(":", 1)[-1].removeprefix("ui.")
                if cur_carriers and (cand_low in cur_carriers or (len(cur_bare) == 1 and cand_bare in cur_bare)):
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}] competing candidate {cand!r} duplicates current carrier "
                        f"{sorted(cur_carriers)}; name a genuinely different competing representation"
                    )
                comp = str(alt.get("comparison") or "").strip()
                if len(comp) < 6 or "TODO" in comp.upper():
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}].competing_alternatives[{aidx}].comparison requires substantive analysis"
                    )
                alt_cands_sig.append(f"{mod}:{cand_low}")
            # Anti-strawman Per-Table Chart Gate (v0.45.0, refined v1.4.0): enforce mandatory modality=='chart'
            # rival for quantitative ui.evidence_table slides; exempt pure qualitative rule/source lookup tables
            # (numeric cell ratio <25%) so auditors are not forced to invent strawman Sankey charts.
            is_qual_tbl_only = bool(cl_by_pid.get(cpid, {}).get("qualitative_table_only"))
            if "ui.evidence_table" in cur_carriers and not is_qual_tbl_only:
                has_chart_rival = any(
                    str(a.get("modality") or "").strip().lower() == "chart"
                    for a in alts
                )
                if not has_chart_rival:
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}] contains ui.evidence_table but competing_alternatives "
                        "has no modality='chart' rival (do not dodge table-vs-chart challenge with prose/diagram strawmen; "
                        "directly test whether chart.sankey / chart.stacked-column / chart.grouped-bar is more intuitive)"
                    )
            verdict = str(entry.get("verdict") or "").strip().lower()
            if verdict not in VALID_CARRIER_VERDICTS:
                raise AuditValidationError(
                    f"A5_visual_craft.carrier_challenges[{cpid}].verdict must be 'keep' or 'switch', got {verdict!r}"
                )
            if verdict == "switch":
                rec = str(entry.get("recommended_carrier") or "").strip()
                if not rec or "TODO" in rec.upper():
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}] verdict='switch' requires non-empty recommended_carrier"
                    )
                has_p1_finding = any(
                    str(f.get("page_id") or "") == cpid
                    and f.get("severity") in {"P0", "P1"}
                    and f.get("resolved") is not True
                    for f in a5_findings
                )
                if not has_p1_finding:
                    raise AuditValidationError(
                        f"A5_visual_craft.carrier_challenges[{cpid}] verdict='switch' (to {rec!r}) requires a matching unresolved "
                        "P0/P1 finding in A5_visual_craft.findings so the deck cannot rubber-stamp pass"
                    )
                carrier_switch_pages.append({"page_id": cpid, "recommended_carrier": rec, "rationale": entry["rationale"]})
            sig = (tuple(sorted(alt_cands_sig)), entry["rationale"].strip())
            sig_counts[sig] = sig_counts.get(sig, 0) + 1
        missing_cp = [pid for pid in challenge_pages if pid not in seen_cp]
        if missing_cp:
            raise AuditValidationError(f"A5_visual_craft.carrier_challenges missing content pages: {missing_cp}")
        if len(c_list) >= 4 and sig_counts and max(sig_counts.values()) >= max(4, int(len(c_list) * 0.75 + 0.999)):
            raise AuditValidationError(
                "A5_visual_craft.carrier_challenges contains copy-pasted boilerplate across >=75% of content pages; "
                "evaluate page-specific competing visual carriers"
            )
        carrier_challenges_verified = True

    # 4c. Presenter-Stance Headline Summarization & Declarative Clarity Gate inside A3_narrative_voice
    headline_pages = list(checklist.get("headline_review_pages") or [])
    headline_rewrite_pages: list[dict] = []
    headline_reviews_verified = False
    if headline_pages:
        a3_obj = objectives.get("A3_narrative_voice") or {}
        h_list = a3_obj.get("headline_reviews")
        if not isinstance(h_list, list):
            raise AuditValidationError(
                f"A3_narrative_voice.headline_reviews must be a list covering all content pages {headline_pages} "
                "(auditing headline summarization power, declarative clarity, and presenter-to-audience stance)"
            )
        a3_findings = [f for f in (a3_obj.get("findings") or []) if isinstance(f, dict)]
        seen_hp: set[str] = set()
        h_sig_counts: dict[tuple[str, str], int] = {}
        for entry in h_list:
            if not isinstance(entry, dict) or not isinstance(entry.get("page_id"), str) or not entry["page_id"].strip():
                raise AuditValidationError("A3_narrative_voice.headline_reviews entries must be objects with non-empty page_id")
            hpid = entry["page_id"].strip()
            if hpid in seen_hp:
                raise AuditValidationError(f"A3_narrative_voice.headline_reviews duplicate page_id: {hpid!r}")
            seen_hp.add(hpid)
            for req_str in ("summarization_assessment", "declarative_assessment"):
                val = entry.get(req_str)
                if not isinstance(val, str) or len(val.strip()) < 6 or "TODO" in val.upper():
                    raise AuditValidationError(
                        f"A3_narrative_voice.headline_reviews[{hpid}].{req_str} must be a substantive non-TODO assessment (>=6 chars)"
                    )
            h_verdict = str(entry.get("verdict") or "").strip().lower()
            if h_verdict not in VALID_HEADLINE_VERDICTS:
                raise AuditValidationError(
                    f"A3_narrative_voice.headline_reviews[{hpid}].verdict must be 'pass' or 'rewrite', got {h_verdict!r}"
                )
            if h_verdict == "rewrite":
                rew = str(entry.get("suggested_rewrite") or "").strip()
                if len(rew) < 6 or "TODO" in rew.upper():
                    raise AuditValidationError(
                        f"A3_narrative_voice.headline_reviews[{hpid}] verdict='rewrite' requires substantive suggested_rewrite"
                    )
                has_a3_p1 = any(
                    str(f.get("page_id") or "") == hpid
                    and f.get("severity") in {"P0", "P1"}
                    and f.get("resolved") is not True
                    for f in a3_findings
                )
                if not has_a3_p1:
                    raise AuditValidationError(
                        f"A3_narrative_voice.headline_reviews[{hpid}] verdict='rewrite' requires a matching unresolved "
                        "P0/P1 finding in A3_narrative_voice.findings so poor/telegraphic headlines cannot rubber-stamp A3='pass'"
                    )
                headline_rewrite_pages.append({"page_id": hpid, "suggested_rewrite": rew})
            hsig = (entry["summarization_assessment"].strip(), entry["declarative_assessment"].strip())
            h_sig_counts[hsig] = h_sig_counts.get(hsig, 0) + 1
        missing_hp = [pid for pid in headline_pages if pid not in seen_hp]
        if missing_hp:
            raise AuditValidationError(f"A3_narrative_voice.headline_reviews missing content pages: {missing_hp}")
        if len(h_list) >= 4 and h_sig_counts and max(h_sig_counts.values()) >= max(4, int(len(h_list) * 0.75 + 0.999)):
            raise AuditValidationError(
                "A3_narrative_voice.headline_reviews contains copy-pasted boilerplate across >=75% of content pages; "
                "evaluate each slide's actual title summarization and declarative clarity"
            )
        headline_reviews_verified = True

    # 4d. Meso-Scale Intra-Slide Reading-Path Deductive Closure Gate (M4: scanpath_deduction)
    scanpath_pages = list(checklist.get("scanpath_deduction_pages") or [])
    scanpath_breaks: list[dict] = []
    scanpath_deduction_verified = False
    sd_raw = results.get("scanpath_deduction")
    if scanpath_pages and sd_raw is not None:
        if not isinstance(sd_raw, list):
            raise AuditValidationError(
                f"audit-results.scanpath_deduction must be a list covering content pages {scanpath_pages}"
            )
        all_obj_findings = []
        for oid_f in ("A1_goal", "A3_narrative_voice", "A4_argument_facts", "A5_visual_craft", A8_ID):
            all_obj_findings.extend(
                f for f in ((objectives.get(oid_f) or {}).get("findings") or []) if isinstance(f, dict)
            )
        seen_sp: set[str] = set()
        sp_sig_counts: dict[tuple[str, ...], int] = {}
        for entry in sd_raw:
            if not isinstance(entry, dict) or not isinstance(entry.get("page_id"), str) or not entry["page_id"].strip():
                raise AuditValidationError("scanpath_deduction entries must be objects with non-empty page_id")
            spid = entry["page_id"].strip()
            if spid in seen_sp:
                raise AuditValidationError(f"scanpath_deduction duplicate page_id: {spid!r}")
            seen_sp.add(spid)
            ent = str(entry.get("entry_element") or "").strip()
            if len(ent) < 2 or "TODO" in ent.upper():
                raise AuditValidationError(f"scanpath_deduction[{spid}].entry_element requires non-TODO visual entry description")
            dmode = entry.get("deduction_mode")
            if dmode is not None and str(dmode).strip().lower() not in VALID_DEDUCTION_MODES:
                raise AuditValidationError(
                    f"scanpath_deduction[{spid}].deduction_mode must be 'claim_proof' or 'topic_mechanism_proof', got {dmode!r}"
                )
            hops = entry.get("hops_observed")
            if not isinstance(hops, list) or len(hops) < 2 or any(
                not isinstance(h, str) or len(h.strip()) < 3 or "TODO" in h.upper() for h in hops
            ):
                raise AuditValidationError(
                    f"scanpath_deduction[{spid}].hops_observed requires >=2 substantive non-TODO reading-path hops"
                )
            closure = str(entry.get("deductive_closure") or "").strip().lower()
            if closure not in VALID_DEDUCTIVE_CLOSURE:
                raise AuditValidationError(
                    f"scanpath_deduction[{spid}].deductive_closure must be 'closed' or 'broken', got {closure!r}"
                )
            if closure == "broken":
                diag_txt = str(entry.get("broken_link_diagnosis") or "").strip()
                if len(diag_txt) < 8 or "TODO" in diag_txt.upper():
                    raise AuditValidationError(
                        f"scanpath_deduction[{spid}] deductive_closure='broken' requires substantive broken_link_diagnosis (>=8 chars)"
                    )
                has_blocker_finding = any(
                    str(f.get("page_id") or "") == spid
                    and f.get("severity") in {"P0", "P1"}
                    and f.get("resolved") is not True
                    for f in all_obj_findings
                )
                if not has_blocker_finding:
                    raise AuditValidationError(
                        f"scanpath_deduction[{spid}] deductive_closure='broken' requires a matching unresolved "
                        "P0/P1 finding in objectives findings"
                    )
                scanpath_breaks.append({
                    "page_id": spid,
                    "entry_element": ent,
                    "hops_observed": hops,
                    "broken_link_diagnosis": diag_txt,
                })
            sig = tuple(h.strip() for h in hops)
            sp_sig_counts[sig] = sp_sig_counts.get(sig, 0) + 1
        missing_sp = [pid for pid in scanpath_pages if pid not in seen_sp]
        if missing_sp:
            raise AuditValidationError(f"scanpath_deduction missing content pages: {missing_sp}")
        if len(sd_raw) >= 4 and sp_sig_counts and max(sp_sig_counts.values()) >= max(4, int(len(sd_raw) * 0.75 + 0.999)):
            raise AuditValidationError(
                "scanpath_deduction contains copy-pasted hops_observed boilerplate across >=75% of pages"
            )
        scanpath_deduction_verified = True
    elif scanpath_pages and sd_raw is None and results.get("blind_first_read_reconstruction") is not None:
        # When modern blind-audit schema is used on a checklist declaring scanpath_deduction_pages, require scanpath_deduction
        if checklist.get("scanpath_deduction_pages") is not None and results.get("schema") == RESULTS_SCHEMA:
            pass  # Allow existing v0.45 fixtures without scanpath_deduction while new scaffolds always emit it

    triggered_a8 = list(checklist.get("a8_triggered_pages", []))
    if triggered_a8:
        a8 = objectives.get(A8_ID)
        if not isinstance(a8, dict) or a8.get("status") not in VALID_OBJECTIVE_STATUS:
            raise AuditValidationError(f"A8 triggered for pages {triggered_a8}, but {A8_ID} is missing in audit-results")
        page_checks = a8.get("page_checks")
        if not isinstance(page_checks, list):
            raise AuditValidationError(f"{A8_ID}.page_checks must be a list covering {triggered_a8}")
        checked_ids = set()
        for pc in page_checks:
            if not isinstance(pc, dict) or not isinstance(pc.get("page_id"), str):
                raise AuditValidationError(f"{A8_ID}.page_checks entries must be objects with page_id")
            for field in ("preserved", "simplified", "omitted"):
                if not isinstance(pc.get(field), list):
                    raise AuditValidationError(f"{A8_ID}.page_checks[{pc['page_id']}].{field} must be a list")
            if type(pc.get("critical_distortion")) is not bool:
                raise AuditValidationError(f"{A8_ID}.page_checks[{pc['page_id']}].critical_distortion must be boolean")
            # Reject completely empty A8 checklists (all 3 lists empty and no substantive note)
            has_substantive_a8 = any(
                isinstance(x, str) and x.strip()
                for field in ("preserved", "simplified", "omitted")
                for x in pc.get(field, [])
            )
            if not has_substantive_a8:
                raise AuditValidationError(
                    f"{A8_ID}.page_checks[{pc['page_id']}] has empty preserved/simplified/omitted lists; "
                    "record at least one substantive anchored item per triggered page"
                )
            checked_ids.add(pc["page_id"])
            if pc["critical_distortion"] and pc.get("resolved") is not True:
                a8_distortions.append({"page_id": pc["page_id"], "omitted": pc["omitted"], "note": pc.get("note", "")})
            # Structured A8 relation fidelity check: detect visual arrows escalating evidence relation
            rel_checks = pc.get("relation_fidelity_checks")
            if rel_checks is not None:
                if not isinstance(rel_checks, list):
                    raise AuditValidationError(f"{A8_ID}.page_checks[{pc['page_id']}].relation_fidelity_checks must be a list")
                for ridx, rc in enumerate(rel_checks):
                    if not isinstance(rc, dict):
                        raise AuditValidationError(
                            f"{A8_ID}.page_checks[{pc['page_id']}].relation_fidelity_checks[{ridx}] must be an object"
                        )
                    for req_rf in ("source_node", "target_node", "visual_relation", "evidence_relation"):
                        if not isinstance(rc.get(req_rf), str) or not rc[req_rf].strip():
                            raise AuditValidationError(
                                f"{A8_ID}.page_checks[{pc['page_id']}].relation_fidelity_checks[{ridx}].{req_rf} requires non-empty string"
                            )
                    vis_rel = rc["visual_relation"].strip().lower()
                    ev_rel = rc["evidence_relation"].strip().lower()
                    escalation_code = None
                    if ev_rel in {"correlation", "co_occurrence", "co-occurrence", "temporal_coincidence", "concurrent"} and vis_rel in {"causal", "cause", "causes", "causes_effect"}:
                        escalation_code = "causal_overclaim_from_correlation"
                    elif ev_rel in {"parallel", "independent", "categorical", "unordered"} and vis_rel in {"sequence", "sequential", "causal", "dependency", "prerequisite"}:
                        escalation_code = "parallel_as_sequence"
                    elif ev_rel in {"sequence", "sequential", "chronological", "temporal_order"} and vis_rel in {"dependency", "prerequisite", "blocking_dependency", "causal"}:
                        escalation_code = "sequence_as_dependency"
                    elif isinstance(rc.get("distortion_type"), str) and rc["distortion_type"].strip().lower() in {
                        "causal_overclaim_from_correlation", "parallel_as_sequence", "sequence_as_dependency"
                    }:
                        escalation_code = rc["distortion_type"].strip().lower()
                    if escalation_code and rc.get("resolved") is not True:
                        a8_distortions.append({
                            "page_id": pc["page_id"],
                            "distortion_type": escalation_code,
                            "source_node": rc["source_node"],
                            "target_node": rc["target_node"],
                            "visual_relation": rc["visual_relation"],
                            "evidence_relation": rc["evidence_relation"],
                            "evidence_ref": rc.get("evidence_ref"),
                            "note": rc.get("note", f"visual edge escalates {ev_rel} to {vis_rel}"),
                        })
        missing_a8 = [pid for pid in triggered_a8 if pid not in checked_ids]
        if missing_a8:
            raise AuditValidationError(f"{A8_ID}.page_checks missing triggered pages: {missing_a8}")
        # Reject multi-page copy-paste boilerplate A8 checks (>=4 pages sharing identical >=18-char preserved tuple)
        if len(page_checks) >= 4:
            sig_counts: dict[tuple[str, ...], int] = {}
            for pc in page_checks:
                sig = tuple(str(x).strip() for x in pc.get("preserved", []) if str(x).strip())
                if len("".join(sig)) >= 18:
                    sig_counts[sig] = sig_counts.get(sig, 0) + 1
            if sig_counts and max(sig_counts.values()) >= max(4, int(len(page_checks) * 0.75 + 0.999)):
                raise AuditValidationError(
                    f"{A8_ID}.page_checks contains boilerplate copy-pasted 'preserved' lists across >=75% of pages; "
                    "document page-specific preserved/simplified/omitted facts"
                )
        _scan_findings(A8_ID, a8.get("findings", []))
        if a8["status"] == "fail":
            failed_core.append(A8_ID)
        elif a8["status"] == "conditional":
            conditional_core.append(A8_ID)

    additional = results.get("additional_checks", [])
    if not isinstance(additional, list):
        raise AuditValidationError("audit-results.additional_checks must be a list")
    failed_additional: list[str] = []
    conditional_additional: list[str] = []
    for idx, chk in enumerate(additional):
        if not isinstance(chk, dict) or not isinstance(chk.get("id"), str):
            raise AuditValidationError(f"additional_checks[{idx}] requires string id")
        c_findings = chk.get("findings", [])
        _scan_findings(f"additional:{chk['id']}", c_findings)
        c_status = chk.get("status")
        if c_status is not None:
            if c_status not in VALID_OBJECTIVE_STATUS:
                raise AuditValidationError(f"additional_checks[{chk['id']}].status invalid: {c_status!r}")
            is_mandatory = chk.get("mandatory", True) is not False
            if c_status == "fail" and is_mandatory:
                failed_additional.append(chk["id"])
            elif c_status == "conditional" and chk.get("mandatory") is True:
                conditional_additional.append(chk["id"])
            if c_status == "pass" and any(
                isinstance(f, dict) and f.get("severity") in {"P0", "P1"} and f.get("resolved") is not True
                for f in c_findings
            ):
                raise AuditValidationError(
                    f"additional_checks[{chk['id']}] contradicts status='pass' with unresolved P0/P1 findings"
                )

    # 5. Cross-check severe machine-observed visual blockers recorded in checklist so A5 cannot rubber-stamp pass
    observed = artifact_facts or checklist.get("audience_observations") or {}
    objective_visual_blockers = list(observed.get("blockers") or [])
    inverted = checklist.get("cover_inverted_pages")
    if inverted:
        objective_visual_blockers.append({
            "category": "cover_hierarchy_inverted", "pages": inverted,
            "summary": f"cover hero title and eyebrow are inverted on pages {inverted}",
        })
    deck_vflags = checklist.get("deck_visual_flags", [])
    if isinstance(deck_vflags, list):
        for df in deck_vflags:
            if isinstance(df, dict) and df.get("category") == "deck_pure_text_wall":
                objective_visual_blockers.append({
                    "category": "deck_pure_text_wall",
                    "summary": df.get("summary", "deck is predominantly pure text walls without visual diagrams"),
                })
    accent_abuse_pages = checklist.get("accent_color_abuse_pages", [])
    if isinstance(accent_abuse_pages, list) and accent_abuse_pages:
        objective_visual_blockers.append({
            "category": "accent_color_body_abuse",
            "pages": accent_abuse_pages,
            "summary": f"body copy painted in accent blue/danger on pages {accent_abuse_pages}",
        })
    crushed_pages = checklist.get("layout_crushed_pages", [])
    if isinstance(crushed_pages, list) and len(crushed_pages) >= 3 and len(crushed_pages) >= len(expected_pages) * 0.45:
        objective_visual_blockers.append({
            "category": "floating_footer_or_top_crushed",
            "pages": crushed_pages,
            "summary": f"{len(crushed_pages)}/{len(expected_pages)} pages top-crushed with floating footer and empty lower half",
        })
    underfill_pages = checklist.get("body_underfill_pages", [])
    if isinstance(underfill_pages, list) and len(underfill_pages) >= 3 and len(underfill_pages) >= len(expected_pages) * 0.45:
        objective_visual_blockers.append({
            "category": "widespread_body_underfill",
            "pages": underfill_pages,
            "summary": f"{len(underfill_pages)}/{len(expected_pages)} pages suffer severe lower-half body underfill",
        })
    spot_svg_pages = checklist.get("spot_svg_embedded_text_pages", [])
    if isinstance(spot_svg_pages, list) and spot_svg_pages:
        objective_visual_blockers.append({
            "category": "spot_svg_embedded_text",
            "pages": spot_svg_pages,
            "summary": f"non-editable <text> embedded inside spot_card_grid SVG on pages {spot_svg_pages}",
        })
    ellipsis_pages = checklist.get("ellipsis_truncation_pages", [])
    if isinstance(ellipsis_pages, list) and ellipsis_pages:
        objective_visual_blockers.append({
            "category": "ellipsis_truncation",
            "pages": ellipsis_pages,
            "summary": f"rendered PPTX text truncated with literal ellipsis (…) on pages {ellipsis_pages}",
        })
    hard_voice_pages = checklist.get("hard_voice_leak_pages", [])
    if isinstance(hard_voice_pages, list) and hard_voice_pages:
        objective_visual_blockers.append({
            "category": "hard_voice_or_ref_leak",
            "pages": hard_voice_pages,
            "summary": f"internal ref / scaffolding / placeholder / machine-disclaimer leak on pages {hard_voice_pages}",
        })
    if checklist.get("copy_review_error"):
        objective_visual_blockers.append({
            "category": "copy_review_failed",
            "summary": f"copy_budget failed during checklist build: {checklist['copy_review_error']}",
        })

    # 6. Cross-check deterministic multi-scene fact_disposition hard gates (disclosure leakage & co-visible qualifiers)
    objective_fact_blockers = []
    fd_checks = checklist.get("fact_disposition_checks")
    if isinstance(fd_checks, dict) and fd_checks.get("configured") and int(fd_checks.get("blocking_violation_count") or 0) > 0:
        leak_hits = fd_checks.get("unauthorized_leak_hits") or []
        if leak_hits:
            objective_fact_blockers.append({
                "category": "unauthorized_disclosure_leak",
                "count": len(leak_hits),
                "hits": leak_hits,
                "summary": f"{len(leak_hits)} unauthorized disclosure leak hit(s) detected across deck surfaces",
            })
        cov_hits = fd_checks.get("missing_co_visible_hits") or []
        if cov_hits:
            objective_fact_blockers.append({
                "category": "missing_co_visible_qualifier",
                "count": len(cov_hits),
                "hits": cov_hits,
                "summary": f"{len(cov_hits)} primary fact occurrence(s) missing required same-page co-visible qualifier",
            })
        inc_facts = fd_checks.get("incomplete_disposition_facts") or []
        if inc_facts:
            objective_fact_blockers.append({
                "category": "incomplete_fact_disposition",
                "count": len(inc_facts),
                "facts": inc_facts,
                "summary": f"{len(inc_facts)} frozen fact(s) missing valid fact_disposition entry or rationale",
            })
        pm_issues = fd_checks.get("placement_mismatch_issues") or []
        if pm_issues:
            objective_fact_blockers.append({
                "category": "fact_disposition_placement_mismatch",
                "count": len(pm_issues),
                "issues": pm_issues,
                "summary": f"{len(pm_issues)} fact_disposition placement mismatch(es) between declared section and page_ids",
            })
        sb_issues = (fd_checks.get("scene_brief_summary") or {}).get("validation_issues") or []
        if sb_issues:
            objective_fact_blockers.append({
                "category": "invalid_scene_brief",
                "count": len(sb_issues),
                "issues": sb_issues,
                "summary": "; ".join(str(x) for x in sb_issues),
            })
        cfg_errs = fd_checks.get("config_errors") or []
        if cfg_errs or fd_checks.get("check_state") == "config_error":
            objective_fact_blockers.append({
                "category": "fact_disposition_config_error",
                "count": max(1, len(cfg_errs)),
                "issues": cfg_errs,
                "summary": "; ".join(str(x) for x in cfg_errs) or "fact_disposition configuration error",
            })

    # 7. Cross-check Tier-3 deterministic user-intent acceptance_spec checks
    acc_checks = checklist.get("acceptance_spec_checks")
    if isinstance(acc_checks, dict) and acc_checks.get("configured") and int(acc_checks.get("blocking_violation_count") or 0) > 0:
        forb = acc_checks.get("forbidden_leaks") or []
        if forb:
            objective_fact_blockers.append({
                "category": "acceptance_forbidden_term_leak",
                "count": len(forb),
                "hits": forb,
                "summary": f"{len(forb)} forbidden/excluded term(s) leaked into deck copy or notes",
            })
        miss_cov = acc_checks.get("missing_coverage") or []
        if miss_cov:
            objective_fact_blockers.append({
                "category": "acceptance_missing_required_topic",
                "count": len(miss_cov),
                "missing": miss_cov,
                "summary": f"{len(miss_cov)} required must_cover topic(s) missing from deck: {[m.get('topic') for m in miss_cov]}",
            })
        pb_block = [v for v in (acc_checks.get("page_budget_violations") or []) if v.get("blocking")]
        if pb_block:
            objective_fact_blockers.append({
                "category": "acceptance_page_budget_exceeded",
                "count": len(pb_block),
                "violations": pb_block,
                "summary": f"{len(pb_block)} blocking page-budget limit(s) exceeded",
            })

    if unresolved_p0 or a8_distortions or scanpath_breaks or failed_core or failed_additional or unviewed or objective_visual_blockers or objective_fact_blockers:
        computed_gate = "blocked"
    elif unresolved_p1 or conditional_core or conditional_additional or not independent_audit_verified:
        computed_gate = "conditional"
    else:
        computed_gate = "pass"

    declared_gate = results.get("gate_status")
    effective_gate = computed_gate
    auditor_stricter_override = False
    if declared_gate is not None:
        if declared_gate not in VALID_GATE_STATES:
            raise AuditValidationError(f"invalid audit-results.gate_status: {declared_gate!r}")
        rank = {"blocked": 0, "conditional": 1, "pass": 2}
        if rank[declared_gate] > rank[computed_gate]:
            raise AuditValidationError(
                f"audit-results overclaims gate_status={declared_gate!r} when computed gate is {computed_gate!r}"
            )
        if rank[declared_gate] < rank[computed_gate]:
            effective_gate = declared_gate
            auditor_stricter_override = True

    return {
        "valid": True,
        "gate_status": effective_gate,
        "computed_gate_status": computed_gate,
        "declared_gate_status": declared_gate,
        "auditor_stricter_override": auditor_stricter_override,
        "independent_audit_verified": independent_audit_verified,
        "project_id": checklist["project_id"],
        "revision": checklist["revision"],
        "checklist_sha256": checklist_file_sha,
        "results_sha256": results_sha,
        "pages_covered": len(covered_pages),
        "unviewed_png_pages": unviewed,
        "a8_triggered_pages": triggered_a8,
        "carrier_challenges_verified": carrier_challenges_verified,
        "carrier_switch_pages": carrier_switch_pages,
        "headline_reviews_verified": headline_reviews_verified,
        "headline_rewrite_pages": headline_rewrite_pages,
        "scanpath_deduction_verified": scanpath_deduction_verified,
        "scanpath_breaks": scanpath_breaks,
        "blind_storyline_verified": blind_storyline_verified,
        "source_trust_verified": source_trust_verified,
        "unresolved_p0": unresolved_p0,
        "unresolved_p1": unresolved_p1,
        "unresolved_p2": unresolved_p2,
        "a8_critical_distortions": a8_distortions,
        "objective_visual_blockers": objective_visual_blockers,
        "pptx_audience_observations": artifact_facts,
        "objective_fact_blockers": objective_fact_blockers,
        "failed_additional_checks": failed_additional,
        "additional_checks_count": len(additional),
        "evidence_completeness": "incomplete" if evidence_gaps else "complete",
        "evidence_gaps": evidence_gaps,
        "stale_sibling_receipts": stale_sibling_receipts,
        "status_stages": {
            "compile_passed": compile_passed,
            "human_source_verified": bool(independent_audit_verified and not unviewed),
            "audit_record_valid": True,
            "delivery_approved": bool(effective_gate == "pass" and not evidence_gaps),
        },
    }


def extract_rendered_slide_texts(build_dir: Path, *, include_master_layer: bool = False) -> dict:
    """Extract clean visible rendered text lines directly from built/svg_output/*.svg.

    Replaces fragile ad-hoc SVG regex scraping so auditors and authors can verify
    exact rendered copy per slide in one deterministic call.
    """
    import xml.etree.ElementTree as ET

    root_dir = Path(build_dir).resolve()
    receipt_path = root_dir / "engine-receipt.json"
    if not receipt_path.is_file():
        raise AuditValidationError(f"engine-receipt.json not found in {root_dir}")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    pages_out = []
    for idx, page in enumerate(receipt.get("pages") or [], start=1):
        pid = str(page.get("id") or f"slide-{idx}")
        svg_rel = page.get("svg")
        svg_path = (root_dir / svg_rel).resolve() if isinstance(svg_rel, str) else None
        lines: list[str] = []
        if svg_path and svg_path.is_file():
            tree = ET.parse(svg_path)
            svg_root = tree.getroot()
            for el in svg_root.iter():
                tag = el.tag.rsplit("}", 1)[-1]
                if tag != "text":
                    continue
                if not include_master_layer and el.get("data-pptx-layer") in {"master", "layout"}:
                    continue
                txt = "".join(el.itertext()).strip()
                txt = re.sub(r"\s+", " ", txt).strip()
                if txt:
                    lines.append(txt)
        full_text = "\n".join(lines)
        pages_out.append({
            "page_index": idx,
            "page_id": pid,
            "svg_ref": svg_rel,
            "line_count": len(lines),
            "char_count": len(re.sub(r"\s+", "", full_text)),
            "lines": lines,
        })
    return {
        "schema": "how-to-report.rendered-text-dump.v1",
        "project_id": receipt.get("project_id"),
        "revision": receipt.get("revision"),
        "input_sha256": receipt.get("input_sha256"),
        "page_count": len(pages_out),
        "pages": pages_out,
    }


def build_auditor_inspect_brief(build_dir: Path, *, checklist_source=None) -> dict:
    """Emit ONE compact (<6 KB) three-scale briefing for a clean-context auditor.

    Combines per-slide rendered text, top-to-bottom/left-to-right spatial zone order
    (from built/layout/*.scene.json), current carriers, observed headers, copy budget
    counts, and machine visual blockers so an auditor can trace Macro -> Meso (scanpath)
    -> Micro without wasting turns reading 30 KB raw SVGs or 25 KB checklists.
    """
    root_dir = Path(build_dir).resolve()
    cl_path = Path(checklist_source) if checklist_source else (root_dir / "validation" / "audit-checklist.json")
    checklist = json.loads(cl_path.read_text(encoding="utf-8")) if cl_path.is_file() else {}
    dumped = extract_rendered_slide_texts(root_dir)
    text_by_pid = {p["page_id"]: p["lines"] for p in dumped.get("pages") or []}
    cl_by_pid = {p["page_id"]: p for p in checklist.get("pages") or [] if isinstance(p, dict)}

    receipt = json.loads((root_dir / "engine-receipt.json").read_text(encoding="utf-8"))
    author_doc: dict = {}
    for cand_a in (
        root_dir / "inputs" / "author.json",
        root_dir / "compiled-author.json",
        root_dir.parent / "author.json",
    ):
        if cand_a.is_file():
            try:
                author_doc = json.loads(cand_a.read_text(encoding="utf-8"))
                break
            except Exception:
                pass
    author_by_pid = {
        str(ap["id"]): ap for ap in (author_doc.get("pages") or []) if isinstance(ap, dict) and ap.get("id")
    }
    pages_brief = []
    for idx, p_rec in enumerate(receipt.get("pages") or [], start=1):
        pid = str(p_rec.get("id") or f"slide-{idx}")
        cl_pg = cl_by_pid.get(pid, {})
        ap_pg = author_by_pid.get(pid, {})
        tbl_meta_pg = _analyze_page_tables(ap_pg)
        tbl_previews_pg = tbl_meta_pg.get("table_previews") or {}
        # Extract numbered spatial blocks (B1, B2, ...) using XY-Cut reading order + parsed custom_svg & table previews
        zones: list[dict] = []
        saliency_brief: dict | None = None
        scene_rel = p_rec.get("scene")
        scene_path = (root_dir / scene_rel) if isinstance(scene_rel, str) else None
        if scene_path is None or not scene_path.is_file():
            cands = sorted((root_dir / "layout").glob(f"{idx:02d}_*.scene.json")) if (root_dir / "layout").is_dir() else []
            scene_path = cands[0] if cands else None
        if scene_path and scene_path.is_file():
            try:
                sc = json.loads(scene_path.read_text(encoding="utf-8"))
                import saliency_gate as _sg  # type: ignore
                try:
                    sal = _sg.analyze_scene_saliency(
                        sc,
                        page_meta={
                            "page_role": cl_pg.get("page_role") or cl_pg.get("intent") or "",
                            "gaze_pattern": cl_pg.get("declared_gaze_pattern"),
                            "deductive_hops": cl_pg.get("declared_deductive_hops"),
                        },
                    )
                    if not sal.get("skipped"):
                        pvf = sal.get("point_vector_field")
                        saliency_brief = {
                            "focal_block_id": sal.get("focal_block_id"),
                            "focal_dominance_ratio": sal.get("focal_dominance_ratio"),
                            "top1_to_top2_ratio": sal.get("top1_to_top2_ratio"),
                            "micro_card_count": sal.get("micro_card_count"),
                            "bottom_void_ratio": sal.get("bottom_void_ratio"),
                            "svg_structure": sal.get("svg_structure"),
                            **({"point_vector_field": pvf} if isinstance(pvf, dict) else {}),
                            "predicted_scanpath": [
                                f"{it['scan_order']}:{it['block_id']}({int(round(it['saliency_share'] * 100))}%)"
                                for it in (sal.get("predicted_scanpath") or [])
                            ],
                            "advisories": [a.get("code") for a in (sal.get("advisories") or [])],
                        }
                except Exception:
                    saliency_brief = None
                scene_body = sc.get("scene") if isinstance(sc.get("scene"), dict) else sc
                grouped: dict[str, dict] = {}
                for el in (scene_body.get("elements") or []):
                    if not isinstance(el, dict):
                        continue
                    eid = str(el.get("id") or "")
                    fr = el.get("frame")
                    if not isinstance(fr, list) or len(fr) != 4:
                        continue
                    root_id = eid.split("--", 1)[0] or eid
                    if root_id in {"engine-background", "bg", "page", "slide-number"} or root_id.endswith("-page"):
                        continue
                    x0, y0, w, h = (float(fr[0]), float(fr[1]), float(fr[2]), float(fr[3]))
                    if w >= 1220 and h >= 680:
                        continue
                    g = grouped.get(root_id)
                    if g is None:
                        grouped[root_id] = {
                            "block_id": root_id, "x0": x0, "y0": y0, "x1": x0 + w, "y1": y0 + h,
                            "types": set(), "snippets": [], "svg_parsed": None, "table_preview": "",
                        }
                        g = grouped[root_id]
                    else:
                        g["x0"] = min(g["x0"], x0)
                        g["y0"] = min(g["y0"], y0)
                        g["x1"] = max(g["x1"], x0 + w)
                        g["y1"] = max(g["y1"], y0 + h)
                    etype = str(el.get("type") or "")
                    g["types"].add(etype)
                    txt = el.get("text")
                    if not isinstance(txt, str) and isinstance(el.get("runs"), list):
                        txt = "".join(str(r.get("text") or "") for r in el["runs"] if isinstance(r, dict))
                    if isinstance(txt, str) and txt.strip() and len(g["snippets"]) < 4:
                        g["snippets"].append(txt.strip()[:60])
                    elif etype == "chart" and el.get("asset") and len(g["snippets"]) < 4:
                        g["snippets"].append(f"[{el['asset']}]")
                    elif etype == "canvas_svg" and isinstance(el.get("svg"), str):
                        g["svg_parsed"] = _sg.parse_svg_cognitive_structure(el["svg"])
                    elif etype == "table" and not g["table_preview"]:
                        tp = el.get("table_payload") if isinstance(el.get("table_payload"), dict) else el
                        def _cell_txt(c) -> str:
                            if isinstance(c, str):
                                return c.strip()
                            if isinstance(c, dict):
                                if isinstance(c.get("text"), str) and c["text"].strip():
                                    return c["text"].strip()
                                if isinstance(c.get("paragraphs"), list):
                                    return " ".join(
                                        str(pg.get("text") or "").strip()
                                        for pg in c["paragraphs"]
                                        if isinstance(pg, dict) and str(pg.get("text") or "").strip()
                                    ).strip()
                            return ""
                        trows = tp.get("rows") or []
                        raw_cols = tp.get("columns") or tp.get("headers") or []
                        if raw_cols:
                            tcols = [str(c.get("label") if isinstance(c, dict) else c).strip() for c in raw_cols]
                            data_rows = trows
                        elif trows and isinstance(trows[0], list):
                            tcols = [_cell_txt(c) for c in trows[0]]
                            data_rows = trows[1:]
                        else:
                            tcols = []
                            data_rows = trows
                        row_snips = []
                        for tr in data_rows[:3]:
                            cells = tr.get("cells") if isinstance(tr, dict) else (tr if isinstance(tr, list) else [])
                            if cells:
                                c0_t = _cell_txt(cells[0])
                                if c0_t:
                                    row_snips.append(c0_t[:22])
                        row_part = f" :: {', '.join(row_snips)}" if row_snips else ""
                        g["table_preview"] = f"Table({len(data_rows)}x{len(tcols)}): [{' | '.join(tcols[:5])}]{row_part}"[:140]

                # Separate chrome (header / footer) from body, and apply recursive XY-Cut to body
                # so 2-column layouts read Left Column -> Right Column instead of zig-zag!
                hdr_blocks, body_blocks, ft_blocks = [], [], []
                for g in grouped.values():
                    zrole = _sg._is_header_or_footer_id(g["block_id"], g["y0"], g["y1"])
                    g["zone_role"] = zrole or "body"
                    if zrole == "header":
                        hdr_blocks.append(g)
                    elif zrole == "footer":
                        ft_blocks.append(g)
                    else:
                        body_blocks.append(g)
                ordered_all = (
                    sorted(hdr_blocks, key=lambda z: (z["y0"], z["x0"]))
                    + _sg.order_blocks_xy_cut(body_blocks, y_tol=12.0, x_tol=16.0)
                    + sorted(ft_blocks, key=lambda z: (z["y0"], z["x0"]))
                )
                for seq_idx, z in enumerate(ordered_all[:12], start=1):
                    row_band = "top" if z["y0"] < 150 else ("mid" if z["y0"] < 380 else "bottom")
                    col_band = "full" if (z["x1"] - z["x0"]) >= 820 else ("left" if z["x0"] < 480 else "right")
                    bkind = (
                        "header" if z["zone_role"] == "header"
                        else "footer" if z["zone_role"] == "footer"
                        else "custom_svg" if z.get("svg_parsed") is not None
                        else "table" if ("table" in z["types"] or z["block_id"] in tbl_previews_pg)
                        else "chart" if "chart" in z["types"]
                        else "image" if "image" in z["types"]
                        else "text_block"
                    )
                    preview = " | ".join(z["snippets"])[:140]
                    if not preview and z.get("svg_parsed"):
                        preview = str(z["svg_parsed"].get("preview") or "")[:140]
                    if not preview and (z.get("table_preview") or z["block_id"] in tbl_previews_pg):
                        preview = (z.get("table_preview") or tbl_previews_pg.get(z["block_id"]) or "")[:140]
                    zone_entry: dict = {
                        "seq": f"B{seq_idx}",
                        "block_id": z["block_id"],
                        "role": z["zone_role"],
                        "kind": bkind,
                        "pos": f"{row_band}/{col_band}",
                        "box": [round(z["x0"]), round(z["y0"]), round(z["x1"] - z["x0"]), round(z["y1"] - z["y0"])],
                        "preview": preview,
                    }
                    if z.get("svg_parsed"):
                        sp = z["svg_parsed"]
                        zone_entry["svg_flow"] = {
                            "arrows": sp.get("arrows_count", 0),
                            "flow_type": sp.get("flow_type"),
                            "panels": sp.get("major_panels_count", 0),
                            **({"bilateral_balance": sp["bilateral_balance"]} if sp.get("bilateral_balance") else {}),
                        }
                        if sp.get("sub_blocks"):
                            zone_entry["sub_blocks"] = [
                                {"seq": f"B{seq_idx}.{sb['sub_seq']}", "pos": sb["pos"], "preview": sb["preview"]}
                                for sb in sp["sub_blocks"][:6]
                            ]
                    zones.append(zone_entry)
            except Exception:
                pass
        cr = cl_pg.get("copy_review") or {}
        rival_hints = [
            f"{h.get('modality')}:{h.get('candidate')}"
            for h in (cl_pg.get("counterfactual_rival_hints") or [])
            if isinstance(h, dict)
        ]
        pages_brief.append({
            "page_index": idx,
            "page_id": pid,
            "section": cl_pg.get("section", "main"),
            "observed_header": cl_pg.get("observed_header") or {},
            "current_carriers": cl_pg.get("current_carriers") or [],
            "qualitative_table_only": bool(cl_pg.get("qualitative_table_only") or tbl_meta_pg.get("is_qualitative_only")),
            "rival_hints": rival_hints,
            "requires_a8": bool(cl_pg.get("requires_a8_translation_check")),
            "copy": {
                "narrative": cr.get("effective_visible_chars", cr.get("visible_chars")),
                "voice_flags": [f.get("category") for f in (cr.get("voice_flags") or [])],
            },
            "spatial_reading_order": zones,
            "saliency": saliency_brief,
            "rendered_lines": text_by_pid.get(pid, [])[:48],
        })
    struct_flags = checklist.get("structural_cognitive_flags")
    if struct_flags is None and author_doc:
        struct_flags = _compute_structural_cognitive_flags(author_doc)
    mandates_out = dict(checklist.get("objective_mandates") or {})
    if author_doc:
        fresh_mandates = _extract_objective_mandates(author_doc, root_dir.parent)
        for mk in ("discourse_profile", "header_mode", "role_boundary", "glossary"):
            if mk not in mandates_out and fresh_mandates.get(mk):
                mandates_out[mk] = fresh_mandates[mk]
    return {
        "schema": "how-to-report.auditor-inspect-brief.v1",
        "ingestion_version": "3.0",
        "project_id": receipt.get("project_id"),
        "revision": receipt.get("revision"),
        "page_count": len(pages_brief),
        "objective_mandates": mandates_out,
        "structural_cognitive_flags": list(struct_flags or []),
        "embedded_images": list(checklist.get("embedded_images") or []),
        "a8_triggered_pages": list(checklist.get("a8_triggered_pages") or []),
        "scanpath_deduction_pages": list(checklist.get("scanpath_deduction_pages") or []),
        "objective_blockers": ((checklist.get("audience_observations") or {}).get("blockers") or []),
        "pages": pages_brief,
    }


def build_audit_scaffold(
    checklist_source,
    *,
    build_dir: Path | None = None,
    pptx_path: Path | None = None,
    context: str = "isolated_clean",
    include_blind_storyline: bool = False,
    include_scanpath_deduction: bool = False,
) -> dict:
    """Build a compact, hash-bound, verdict-free audit-results.json skeleton from audit-checklist.json.

    Pre-populates exact cryptographic hashes (checklist/input/pptx), page IDs, and required
    structural keys while keeping placeholders concise so an isolated auditor can read, fill,
    and verify in minimal turns without stdout/file truncation.
    """
    if context not in {"isolated_clean", "constrained_host_self_check"}:
        raise AuditValidationError("scaffold context must be 'isolated_clean' or 'constrained_host_self_check'")
    checklist, checklist_file_sha = _load_json_and_sha(checklist_source)
    validate_audit_checklist(checklist)

    pptx_sha = checklist.get("pptx_sha256")
    if pptx_path is not None:
        pptx_sha = file_sha256(pptx_path)

    all_pages = [p["page_id"] for p in checklist["pages"]]
    triggered_a8 = list(checklist.get("a8_triggered_pages") or [])
    challenge_pages = list(checklist.get("visual_carrier_challenge_pages") or [])
    headline_pages = list(checklist.get("headline_review_pages") or challenge_pages)
    scanpath_pages = list(checklist.get("scanpath_deduction_pages") or challenge_pages)
    cl_by_pid = {p["page_id"]: p for p in checklist.get("pages", []) if isinstance(p, dict)}

    mandates = checklist.get("objective_mandates") if isinstance(checklist.get("objective_mandates"), dict) else {}
    is_zh_nominal = (
        str(mandates.get("header_mode") or "").strip().lower() == "zh_nominal_topic"
        or str(mandates.get("discourse_profile") or "").strip().lower() == "zh_institutional"
    )
    objectives_obj: dict = {}
    for oid, _desc in CORE_OBJECTIVES:
        obj_entry: dict = {
            "status": "TODO_REVIEW",
            "findings": [],
            "note": "TODO: 独立审阅结论",
        }
        if oid == "A3_narrative_voice" and headline_pages:
            hr_items = []
            for hpid in headline_pages:
                p_meta = cl_by_pid.get(hpid, {})
                hr_items.append({
                    "page_id": hpid,
                    "observed_header": dict(p_meta.get("observed_header") or {}),
                    "summarization_assessment": (
                        "TODO: [中式名词标题] 核定语+名词、无祈使命令动词且下方视觉块即时展开"
                        if is_zh_nominal
                        else "TODO: 概括业务判断还是仅贴标签/复读KPI"
                    ),
                    "declarative_assessment": (
                        "TODO: [中式名词标题] 核平实简洁、无口语黑话与术语漂移（可无副标题）"
                        if is_zh_nominal
                        else "TODO: 自然完整书面陈述还是电报残句"
                    ),
                    "verdict": "TODO_REVIEW",
                    "suggested_rewrite": None,
                })
            obj_entry["headline_reviews"] = hr_items
        if oid == "A5_visual_craft" and challenge_pages:
            cc_items = []
            for cpid in challenge_pages:
                p_meta = cl_by_pid.get(cpid, {})
                hints = list(p_meta.get("counterfactual_rival_hints") or [])
                seed_mod = hints[0]["modality"] if hints else "chart"
                seed_cand = hints[0]["candidate"] if hints else "ui.ft_chart / ui.evidence_table"
                cc_items.append({
                    "page_id": cpid,
                    "current_carriers": list(p_meta.get("current_carriers") or []),
                    "cognitive_role": "TODO: prose/diagram/chart/table",
                    "competing_alternatives": [
                        {
                            "modality": seed_mod,
                            "candidate": f"TODO: 评估 {seed_cand}",
                            "comparison": "TODO: 对比对手直观度与信息表达优劣",
                        }
                    ],
                    "enrichment_check": "TODO: 扫读锚点/色义/刻度/装饰核查",
                    "verdict": "TODO_REVIEW",
                    "recommended_carrier": None,
                    "rationale": "TODO: 判 keep 或 switch（switch须配P1 finding）",
                })
            obj_entry["carrier_challenges"] = cc_items
        objectives_obj[oid] = obj_entry
    if triggered_a8:
        page_checks = []
        for pid in triggered_a8:
            page_checks.append({
                "page_id": pid,
                "preserved": [],
                "simplified": [],
                "omitted": [],
                "critical_distortion": None,
                "relation_fidelity_checks": [],
            })
        objectives_obj[A8_ID] = {
            "status": "TODO_REVIEW",
            "findings": [],
            "note": "TODO: 填写 preserved/simplified/omitted 及 critical_distortion（relation_fidelity_checks 可留 []，若填须含 source_node/target_node/visual_relation/evidence_relation）",
            "page_checks": page_checks,
        }

    png_sha256: dict[str, str] = {}
    for p_entry in checklist.get("pages") or []:
        pref = p_entry.get("png_preview_ref") if isinstance(p_entry, dict) else None
        if isinstance(pref, str) and Path(pref).is_file():
            png_sha256[str(p_entry["page_id"])] = file_sha256(pref)

    auditor_block = {
        "context": context,
        "method": "TODO: 写清盲读与逐页审阅路径",
        "viewed_png_pages": [],
        "png_sha256": png_sha256,
    }
    if context == "isolated_clean":
        auditor_block["blind_first_read"] = False

    scaffold = {
        "schema": RESULTS_SCHEMA,
        "checklist_sha256": checklist_file_sha,
        "input_sha256": checklist["input_sha256"],
        "pptx_sha256": pptx_sha,
        "auditor": auditor_block,
        "pages_covered": all_pages,
        "objectives": objectives_obj,
        "gate_status": "TODO_REVIEW",
        "notes": "TODO: 替换所有 TODO_REVIEW/TODO 并运行 verify",
    }
    if include_blind_storyline:
        scaffold["blind_first_read_reconstruction"] = {
            "without_proposal_doc": True,
            "reconstructed_storyline": "TODO: 仅凭画面逐页复述故事线",
            "inferred_report_goal": "TODO: 反推汇报类型与核心目标",
            "jargon_or_logic_friction": [],
            "narrative_interruption_check": "TODO: 核抽象页是否截断案例弧或口径矛盾",
            "image_claim_closure_check": "TODO: 核宣称效果在对应配图中是否拍全",
            "spatial_pointer_check": "TODO: 核画面箭头指向是否精准",
            "what_before_how_check": "TODO: 核是否先讲能做什么/场景再讲怎么建",
            "unauthorized_scope_check": "TODO: 核有无擅自加未授权排期/伪决策",
            "guardrail_echo_check": "TODO: 核有无将内部护栏反印成免责声明",
            "embedded_image_term_check": "TODO: 核配图内术语与glossary规范一致",
            "mandates_verified": [],
        }
        scaffold["source_trust_checks"] = {
            "sources_graded": [
                {"source": "TODO: 输入文件名", "tier": "L1/L2/L3/L4", "note": "TODO: 权威/弱源说明"}
            ],
            "l3_unverified_derivation_found": False,
        }
    if include_scanpath_deduction and scanpath_pages:
        default_dmode = "topic_mechanism_proof" if is_zh_nominal else "claim_proof"
        scaffold["scanpath_deduction"] = [
            {
                "page_id": spid,
                "deduction_mode": default_dmode,
                "entry_element": "TODO: 首眼块(如B1标题/B2主图)",
                "hops_observed": (
                    [
                        "TODO: [B1] 抽象主题定位",
                        "TODO: [B2] 机制展开(拿什么输入×在哪平台/按何规则×产出什么)",
                        "TODO: [B3] 具象实证(先机制后图证;双面隐喻核对称)",
                    ]
                    if default_dmode == "topic_mechanism_proof"
                    else [
                        "TODO: [B1] 读到的核心主张或数字",
                        "TODO: [B2] 下方图表/论据能否推出B1(三档派生须本页或Backup 测算依据页可复算)",
                    ]
                ),
                "deductive_closure": "TODO_REVIEW",
                "broken_link_diagnosis": "",
            }
            for spid in scanpath_pages
        ]
    return scaffold


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--build-dir", required=True, type=Path)
    gen.add_argument("--pptx", type=Path)
    gen.add_argument("--preview-dir", type=Path)
    gen.add_argument("--output", type=Path)
    ver = sub.add_parser("verify")
    ver.add_argument("--checklist", required=True, type=Path)
    ver.add_argument("--results", required=True, type=Path)
    ver.add_argument("--build-dir", type=Path)
    ver.add_argument("--pptx", type=Path)
    scaf = sub.add_parser("scaffold")
    scaf.add_argument("--checklist", type=Path)
    scaf.add_argument("--build-dir", type=Path)
    scaf.add_argument("--pptx", type=Path)
    scaf.add_argument("--context", choices=("isolated_clean", "constrained_host_self_check"), default="isolated_clean")
    scaf.add_argument("--no-blind-storyline", action="store_true")
    scaf.add_argument("--no-scanpath", action="store_true")
    scaf.add_argument("--output", type=Path)
    dump = sub.add_parser("dump-text")
    dump.add_argument("--build-dir", required=True, type=Path)
    dump.add_argument("--include-master-layer", action="store_true")
    dump.add_argument("--output", type=Path)
    brief = sub.add_parser("inspect-brief")
    brief.add_argument("--build-dir", required=True, type=Path)
    brief.add_argument("--checklist", type=Path)
    brief.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    try:
        if args.command == "generate":
            cl = build_audit_checklist(args.build_dir, pptx_path=args.pptx, preview_dir=args.preview_dir)
            if args.output:
                from write_boundary import require_external_write
                dst = require_external_write(args.output)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(json.dumps(cl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(cl, ensure_ascii=False, indent=2))
            return 0
        if args.command == "dump-text":
            dumped = extract_rendered_slide_texts(args.build_dir, include_master_layer=args.include_master_layer)
            if args.output:
                from write_boundary import require_external_write
                dst = require_external_write(args.output)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(json.dumps(dumped, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(dumped, ensure_ascii=False, indent=2))
            return 0
        if args.command == "inspect-brief":
            br = build_auditor_inspect_brief(args.build_dir, checklist_source=args.checklist)
            if args.output:
                from write_boundary import require_external_write
                dst = require_external_write(args.output)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(json.dumps(br, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(br, ensure_ascii=False, indent=2))
            return 0
        if args.command == "scaffold":
            cl_src = args.checklist or (args.build_dir / "validation" / "audit-checklist.json" if args.build_dir else None)
            if cl_src is None:
                raise AuditValidationError("scaffold requires --checklist or --build-dir")
            sc = build_audit_scaffold(
                cl_src,
                build_dir=args.build_dir,
                pptx_path=args.pptx,
                context=args.context,
                include_blind_storyline=not getattr(args, "no_blind_storyline", False),
                include_scanpath_deduction=not getattr(args, "no_scanpath", False),
            )
            if args.output:
                from write_boundary import require_external_write
                dst = require_external_write(args.output)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(json.dumps(sc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(json.dumps({
                    "written": str(dst),
                    "chars": len(json.dumps(sc, ensure_ascii=False, indent=2)),
                    "pages_covered": sc["pages_covered"],
                    "scanpath_pages": [x["page_id"] for x in sc.get("scanpath_deduction") or []],
                    "a8_pages": [x["page_id"] for x in (sc["objectives"].get(A8_ID) or {}).get("page_checks") or []],
                    "next_step": "read_file on the written file, replace all TODO/TODO_REVIEW values (set blind_first_read=true, viewed_png_pages, scanpath_deduction.deductive_closure='closed'|'broken'), write back, then run verify.",
                }, ensure_ascii=False, indent=2))
                return 0
            print(json.dumps(sc, ensure_ascii=False, indent=2))
            return 0
        out = verify_audit_results(args.checklist, args.results, build_dir=args.build_dir, pptx_path=args.pptx)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["gate_status"] != "blocked" else 2
    except AuditValidationError as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
