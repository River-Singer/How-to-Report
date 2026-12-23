"""Stage P2 End-to-End Same-Source Multi-Scene Regression Fixture.

Compiles ONE identical frozen 3-station service response pilot evidence base (`F1..F5`) into FOUR
distinct scene-adapted native PowerPoint decks:
  1. `internal_exec_board`      — Lead: `decision_ask` (`dark_header_body`) on 20k expansion ask + F1/F2/F4; F3 backup
  2. `internal_ops_review`      — Lead: `evidence_table` (`full_grid_white`) on 12/40 missing dispatch field (F4); F5 excluded
  3. `external_client_demo`     — Lead: `ft_chart` (`chart.bar`, 4.0h vs 2.8h) + F2 co-visible; `option_cards` (`top_accent_white`); F4 & F5 excluded
  4. `external_advisory_review` — Lead: `evidence_table` (`full_grid_white`) on F3 definitions + F2/F1/F4; `fork_paths` (`solid_outline_white`); F5 excluded

Verifies end-to-end:
- Identical frozen `fact_registry` SHA-256 across all 4 scenes.
- Distinct lead visuals, distinct domain-recommended visual skins, and distinct rendered SVG/PPTX bytes.
- Zero unauthorized leakage across JSON, compiled SVG, speaker `notes`, AND unzipped `.pptx` OOXML
  (`ppt/slides/*.xml`, `ppt/notesSlides/*.xml`, `ppt/charts/*.xml`).
- 100% same-page `F2` co-visibility whenever `F1` appears.
- Zero `check_project()` / `export_project()` errors, clean `copy_budget` written register, and
  `audit_checklist.build_audit_checklist()` + `verify_audit_results()` == `pass` for all 4 scenes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src" / "how-to-report" / "scripts"
SHARED = PROJECT / "skill-src" / "shared" / "scripts"
for p in (str(SCRIPTS), str(SHARED)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_checklist as ac  # noqa: E402
import ppt_runtime  # noqa: E402
import presentation_compiler as pcomp  # noqa: E402
import presentation_ui_styles as pstyles  # noqa: E402


def frozen_service_pilot_facts() -> list[dict]:
    """Single frozen evidence base `E` shared verbatim across all 4 scenes."""
    return [
        {
            "id": "F1",
            "text": "三个服务站试点后，首次响应时长中位数从 4.0 小时降至 2.8 小时（缩短 1.2 小时）",
            "disclosure_scope": "public",
            "requires_co_visible": ["F2"],
            "match_tokens": ["2.8 小时", "2.8小时", "4.0 小时", "4.0小时"],
        },
        {
            "id": "F2",
            "text": "仅覆盖三个服务站，前后各观察四周，未设同期对照组，不直接归因为单一工具因果效果",
            "disclosure_scope": "public",
            "co_visible_token_groups": [
                ["三站", "3站", "三个服务站", "3个服务站"],
                ["四周", "4周", "观察窗"],
                ["无同期对照", "未设同期对照", "无对照组", "归因边界"],
            ],
        },
        {
            "id": "F3",
            "text": "指标口径定义：工单创建至首次有效分派响应的时长中位数",
            "disclosure_scope": "public",
            "match_tokens": ["首次有效分派", "口径定义", "中位数"],
        },
        {
            "id": "F4",
            "text": "抽查 40 单发现 12 单缺少分派字段，需核查缺失工单分布及对归因的影响",
            "disclosure_scope": "external_authorized",
            "forbidden_tokens": ["12 单", "12单", "12/40", "缺分派字段", "缺少分派字段"],
        },
        {
            "id": "F5",
            "text": "扩试预算申请：拟追加 2 万元预算，将试点范围扩大至 2 个新服务站",
            "disclosure_scope": "internal_exec",
            "forbidden_tokens": ["2 万元", "2万元", "扩试预算", "追加预算"],
        },
    ]


def _make_scene_internal_exec_board() -> dict:
    facts = frozen_service_pilot_facts()
    return {
        "schema_version": "0.1",
        "project_id": "scene-01-internal-exec-board",
        "revision": 1,
        "brief": {
            "audience": "内部经营评审会（管理层预算审批）",
            "palette_id": "classic",
            "scene_brief": {
                "audience_relation": "internal_exec_board",
                "decision_task": "审批是否追加 2 万元预算将服务站试点扩大至 2 个新站",
                "prior_knowledge": "medium",
                "medium": "live_projection",
                "time_budget_seconds": 300,
                "allowed_scopes": ["public", "external_authorized", "internal_ops", "internal_exec"],
                "brand_master": "classic",
            },
        },
        "sources": [],
        "facts": {},
        "fact_registry": facts,
        "fact_disposition": [
            {
                "fact_id": "F5",
                "disposition": "hero",
                "reason": "经营会首要决策事项为是否批准 2 万元扩试预算，须置首页决策卡首项",
                "page_ids": ["p1-exec-ask"],
            },
            {
                "fact_id": "F1",
                "disposition": "hero",
                "reason": "作为扩试申请的核心观察依据（4.0h 降至 2.8h），与待批预算同页呈现",
                "page_ids": ["p1-exec-ask", "p2-exec-evidence"],
            },
            {
                "fact_id": "F2",
                "disposition": "hero",
                "reason": "F1 强制同行归因边界，首页与证据页同步明示三站、前后各四周及无同期对照",
                "page_ids": ["p1-exec-ask", "p2-exec-evidence"],
            },
            {
                "fact_id": "F4",
                "disposition": "hero",
                "reason": "作为扩试放行的前置数据核查条件（抽查 40 单中 12 单缺分派字段）纳入配套动作",
                "page_ids": ["p1-exec-ask", "p2-exec-evidence"],
            },
            {
                "fact_id": "F3",
                "disposition": "backup",
                "reason": "管理层无需在主片展开指标公式定义，下沉至备查页供问答追溯",
                "page_ids": ["b1-exec-def"],
            },
        ],
        "pages": [
            {
                "id": "p1-exec-ask",
                "kind": "layout",
                "intent": "decision",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页直接呈现 2 万元扩试预算的决策请示、试点观察结果与归因边界，以及扩试前字段核查条件。",
                "blocks": [
                    {
                        "id": "e1-hdr",
                        "block": "slide_header",
                        "kicker": "内部经营会",
                        "title": "2 万元扩试拟附条件批准",
                        "takeaway": "三站前后各四周首次响应中位数从 4.0 小时降至 2.8 小时，无同期对照",
                    },
                    {
                        "id": "e1-ask",
                        "block": "decision_ask",
                        "card_style": "dark_header_body",
                        "decisions": [
                            {
                                "priority": "P0",
                                "category": "预算",
                                "topic": "试点扩至 2 个新站",
                                "options": [
                                    "A 直接放行，归因未明",
                                    "B 先核字段，再增设对照",
                                ],
                                "recommendation": "按 B 有条件放行",
                                "resource": "追加 2 万元",
                                "impact": "1.2 小时降幅仍无法直接归因",
                                "owner": "经营评审会",
                                "deadline": "本周五 17:00",
                            }
                        ],
                        "supports": [
                            {
                                "blocker": "抽查 40 单，12 单缺分派字段",
                                "ask": "运营与 IT 3 日内排查并定口径",
                                "owner": "服务运营部",
                                "deadline": "下周二前",
                            }
                        ],
                    },
                    {
                        "id": "e1-foot",
                        "block": "source_footer",
                        "text": "来源：三站试点前后各四周观察记录（无同期对照）及后台 40 单抽查台账。",
                    },
                ],
            },
            {
                "id": "p2-exec-evidence",
                "kind": "layout",
                "intent": "analysis",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页汇总试点观察值、实验边界与数据质量缺口，支撑经营会评估扩试风险与收益。",
                "blocks": [
                    {
                        "id": "e2-hdr",
                        "block": "slide_header",
                        "kicker": "内部经营会 · 证据摘要",
                        "title": "响应时长降幅仍需验证",
                        "takeaway": "三站前后各四周首次响应中位数缩短 1.2 小时，无同期对照，须先核缺失字段",
                    },
                    {
                        "id": "e2-split",
                        "block": "split",
                        "ratio": [0.46, 0.54],
                        "gap": 18,
                        "items": [
                            {
                                "id": "e2-chart",
                                "block": "ft_chart",
                                "asset": "chart.bar",
                                "title": "首次响应中位数（小时）",
                                "subtitle": "三站前后各四周 · 无同期对照",
                                "data": {
                                    "unit": "小时",
                                    "categories": ["试点前", "试点后"],
                                    "series": [{"name": "响应中位数", "values": [4.0, 2.8]}],
                                },
                                "options": {"show_values": True, "legend_position": "top"},
                            },
                            {
                                "id": "e2-tbl",
                                "block": "evidence_table",
                                "table_style": "bottom_rule_white",
                                "heading": "扩试前置核查与风险边界",
                                "columns": ["核查维度", "现状与影响"],
                                "rows": [
                                    ["样本对照", "三个服务站、前后各四周、无同期对照"],
                                    ["数据缺口", "抽查 40 单，12 单缺分派字段（30%）"],
                                    ["放行条件", "先核 12 单日志，新增 2 站增设对照"],
                                ],
                                "notes_heading": "决策依据",
                                "notes": [
                                    {"label": "控风险", "text": "带对照扩试 2 万元，防归因失真"},
                                ],
                            },
                        ],
                    },
                    {
                        "id": "e2-foot",
                        "block": "source_footer",
                        "text": "来源：三站试点前后各四周运行汇总及 40 单后台抽查记录。",
                    },
                ],
            },
            {
                "id": "b1-exec-def",
                "kind": "layout",
                "intent": "appendix",
                "section": "backup",
                "page_role": "backup",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "备查页记录首次响应时长中位数的计算口径定义。",
                "blocks": [
                    {
                        "id": "eb-hdr",
                        "block": "slide_header",
                        "kicker": "BACKUP · 指标定义",
                        "title": "首次响应时长中位数统计口径备查",
                        "takeaway": "口径定义为工单创建至首次有效分派响应的时长中位数",
                    },
                    {
                        "id": "eb-tbl",
                        "block": "evidence_table",
                        "layout_mode": "stack",
                        "font_size": 20,
                        "table_style": "bottom_rule_white",
                        "heading": "核心指标口径定义",
                        "columns": ["指标项", "统计口径"],
                        "rows": [
                            ["首次响应时长", "工单创建至首次有效分派响应的时长中位数"],
                            ["观察窗范围", "三个服务站试点前后各四周，未设同期对照"],
                        ],
                        "notes_heading": "备查说明",
                        "notes": [
                            {"label": "统计原则", "text": "中位数口径避免极端异常单拉偏均值"},
                        ],
                    },
                    {
                        "id": "eb-foot",
                        "block": "source_footer",
                        "text": "来源：服务试点指标口径文档。",
                    },
                ],
            },
        ],
    }


def _make_scene_internal_ops_review() -> dict:
    facts = frozen_service_pilot_facts()
    return {
        "schema_version": "0.1",
        "project_id": "scene-02-internal-ops-review",
        "revision": 1,
        "brief": {
            "audience": "内部运营复盘组（服务运营与工单治理团队）",
            "palette_id": "classic",
            "scene_brief": {
                "audience_relation": "internal_ops_review",
                "decision_task": "定位下一轮优先核查哪批缺失分派字段的工单",
                "prior_knowledge": "high",
                "medium": "live_meeting",
                "time_budget_seconds": 600,
                "allowed_scopes": ["public", "external_authorized", "internal_ops"],
                "brand_master": "classic",
            },
        },
        "sources": [],
        "facts": {},
        "fact_registry": facts,
        "fact_disposition": [
            {
                "fact_id": "F4",
                "disposition": "hero",
                "reason": "运营复盘首要行动为查清抽查 40 单中 12 单缺分派字段的工单来源，必须置首页主表",
                "page_ids": ["p1-ops-gap"],
            },
            {
                "fact_id": "F3",
                "disposition": "hero",
                "reason": "缺失分派字段直接影响首次有效分派响应的统计口径，须与抽查缺口同页核对",
                "page_ids": ["p1-ops-gap"],
            },
            {
                "fact_id": "F1",
                "disposition": "body",
                "reason": "响应时长中位数变化退居第二页作为排查参考背景，避免掩盖数据质量缺口",
                "page_ids": ["p2-ops-trend"],
            },
            {
                "fact_id": "F2",
                "disposition": "body",
                "reason": "与 F1 同页强制标明三站、前后各四周及无同期对照，防止运营团队误把观察值当归因定论",
                "page_ids": ["p2-ops-trend"],
            },
            {
                "fact_id": "F5",
                "disposition": "excluded_unauthorized",
                "reason": "管理层预算审批事项属 internal_exec 权限，非运营复盘范围且不向运营组披露",
                "page_ids": [],
            },
        ],
        "pages": [
            {
                "id": "p1-ops-gap",
                "kind": "layout",
                "intent": "analysis",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页直接聚焦抽查 40 单中 12 单缺分派字段的数据缺口，明确下一步工单排查优先级。",
                "blocks": [
                    {
                        "id": "o1-hdr",
                        "block": "slide_header",
                        "kicker": "内部运营复盘",
                        "title": "优先排查 12 单缺分派字段的工单",
                        "takeaway": "抽查缺失率为 30%，应先定位工单批次再复核中位数",
                    },
                    {
                        "id": "o1-tbl",
                        "block": "evidence_table",
                        "layout_mode": "stack",
                        "font_size": 20,
                        "table_style": "full_grid_white",
                        "heading": "工单核查",
                        "columns": ["项目", "记录", "影响与排查"],
                        "rows": [
                            ["抽样", "三站试点抽查 40 单", "按站点和班次还原抽样分布"],
                            ["缺口", "12 单缺分派字段", "核查是否集中在夜班或特定渠道"],
                            ["口径", "工单创建至首次有效分派响应时长中位数", "缺分派时间可能误算或剔除工单"],
                        ],
                        "notes_heading": "复核要求",
                        "notes": [
                            {"label": "顺序", "text": "先取 12 单原始日志，再分站复算剔除前后差异"},
                            {"label": "约束", "text": "查明前暂缓站点绩效排名"},
                        ],
                    },
                    {
                        "id": "o1-foot",
                        "block": "source_footer",
                        "text": "来源：服务站试点工单 40 单抽查台账及首次响应口径定义。",
                    },
                ],
            },
            {
                "id": "p2-ops-trend",
                "kind": "layout",
                "intent": "comparison",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页后置呈现三站试点前后响应时长中位数对比及归因边界，供运营团队结合缺口评估实际改善幅度。",
                "blocks": [
                    {
                        "id": "o2-hdr",
                        "block": "slide_header",
                        "kicker": "内部运营复盘 · 背景趋势",
                        "title": "三站试点期间首次响应中位数由 4.0 小时降至 2.8 小时",
                        "takeaway": "前后各观察四周呈下行趋势，但无同期对照且存在字段缺失，暂作背景参考而非因果定论",
                    },
                    {
                        "id": "o2-chart",
                        "block": "ft_chart",
                        "asset": "chart.bar",
                        "title": "首次响应时长中位数对比（小时，同零基准）",
                        "subtitle": "范围：三个服务站 · 前后各四周 · 无同期对照（归因边界）",
                        "data": {
                            "unit": "小时",
                            "categories": ["试点前", "试点后"],
                            "series": [{"name": "响应中位数", "values": [4.0, 2.8]}],
                        },
                        "options": {"show_values": True, "legend_position": "top"},
                    },
                    {
                        "id": "o2-foot",
                        "block": "source_footer",
                        "text": "来源：三个服务站试点前后各四周运行汇总（未设同期对照）。",
                    },
                ],
            },
        ],
    }


def _make_scene_external_client_demo() -> dict:
    facts = frozen_service_pilot_facts()
    return {
        "schema_version": "0.1",
        "project_id": "scene-03-external-client-demo",
        "revision": 1,
        "brief": {
            "audience": "外部客户高层与服务站点负责人",
            "palette_id": "classic",
            "scene_brief": {
                "audience_relation": "external_client",
                "decision_task": "判断试点观察到的响应变化是否值得在自身站点开展小规模验证",
                "prior_knowledge": "low",
                "medium": "live_projection",
                "time_budget_seconds": 300,
                "allowed_scopes": ["public"],
                "brand_master": "classic",
            },
        },
        "sources": [],
        "facts": {},
        "fact_registry": facts,
        "fact_disposition": [
            {
                "fact_id": "F1",
                "disposition": "hero",
                "reason": "对外客户演示首要回应观察变化，首屏以同零基准横条直观对比 4.0h 与 2.8h",
                "page_ids": ["p1-client-result"],
            },
            {
                "fact_id": "F2",
                "disposition": "hero",
                "reason": "对外展示须同页透明披露三站、前后各四周及无同期对照，严防因果夸大",
                "page_ids": ["p1-client-result"],
            },
            {
                "fact_id": "F3",
                "disposition": "body",
                "reason": "第二页结合验证建议以简明语言交代指标计算口径（首次有效分派响应中位数）",
                "page_ids": ["p2-client-verify"],
            },
            {
                "fact_id": "F4",
                "disposition": "excluded_unauthorized",
                "reason": "内部后台抽查字段缺口属 external_authorized/internal 范围，对外客户演示不披露",
                "page_ids": [],
            },
            {
                "fact_id": "F5",
                "disposition": "excluded_unauthorized",
                "reason": "内部预算请示属 internal_exec 权限，对外客户演示严禁出现",
                "page_ids": [],
            },
        ],
        "pages": [
            {
                "id": "p1-client-result",
                "kind": "layout",
                "intent": "comparison",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页以同尺度横条呈现三站试点前后首次响应时长中位数变化，并同步说明观察窗口与无同期对照边界。",
                "blocks": [
                    {
                        "id": "c1-hdr",
                        "block": "slide_header",
                        "kicker": "对外客户演示 · 试点观察",
                        "title": "三个服务站试点期间首次响应中位数由 4.0 小时降至 2.8 小时",
                        "takeaway": "前后各观察四周且未设同期对照，数据呈正向缩短信号，建议结合自身站点实测验证",
                    },
                    {
                        "id": "c1-chart",
                        "block": "ft_chart",
                        "asset": "chart.bar",
                        "title": "首次响应时长中位数对比（小时，同零基准刻度）",
                        "subtitle": "范围：三个服务站 · 前后各四周 · 无同期对照（归因边界）",
                        "data": {
                            "unit": "小时",
                            "categories": ["试点前", "试点后"],
                            "series": [{"name": "首次响应中位数", "values": [4.0, 2.8]}],
                        },
                        "options": {"show_values": True, "legend_position": "top"},
                    },
                    {
                        "id": "c1-foot",
                        "block": "source_footer",
                        "text": "来源：三个服务站试点前后各四周观察记录（无同期对照，公开展示口径）。",
                    },
                ],
            },
            {
                "id": "p2-client-verify",
                "kind": "layout",
                "intent": "comparison",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页为客户列出三种站点验证方案，并明确首次响应时长口径定义，便于评估小规模验证路径。",
                "blocks": [
                    {
                        "id": "c2-hdr",
                        "block": "slide_header",
                        "kicker": "客户验证路径",
                        "title": "建议单站开展四周对照验证",
                        "takeaway": "按工单创建至首次有效分派响应时长中位数，评估站点适配度",
                    },
                    {
                        "id": "c2-opts",
                        "block": "option_cards",
                        "card_style": "top_accent_white",
                        "options": [
                            {
                                "title": "路径 A · 单站基线观测",
                                "headline_value": "2 周观察",
                                "subtitle": "零流程改动",
                                "features": [
                                    {"text": "统一首次有效分派口径", "included": True},
                                    {"text": "只测基线，缺同期对照", "included": False},
                                ],
                                "verdict": "适合口径未对齐站点",
                            },
                            {
                                "title": "路径 B · 单站对照验证",
                                "headline_value": "4 周对照",
                                "subtitle": "投入低、便于复核",
                                "recommended": True,
                                "badge": "推荐路径",
                                "features": [
                                    {"text": "设置同期对照核实改善", "included": True},
                                    {"text": "按中位数横向比较", "included": True},
                                ],
                                "verdict": "适合低成本验证",
                            },
                            {
                                "title": "路径 C · 多站全面上线",
                                "headline_value": "8 周推广",
                                "subtitle": "跨站协同高",
                                "features": [
                                    {"text": "覆盖多类型服务站样本", "included": True},
                                    {"text": "跳过验证风险高", "included": False},
                                ],
                                "verdict": "待单站验证通过后再议",
                            },
                        ],
                    },
                    {
                        "id": "c2-foot",
                        "block": "source_footer",
                        "text": "来源：首次响应时长中位数口径说明及站点验证设计建议。",
                    },
                ],
            },
        ],
    }


def _make_scene_external_advisory_review() -> dict:
    facts = frozen_service_pilot_facts()
    return {
        "schema_version": "0.1",
        "project_id": "scene-04-external-advisory-review",
        "revision": 1,
        "brief": {
            "audience": "外部受托咨询审阅与独立方法论审计团队",
            "palette_id": "classic",
            "scene_brief": {
                "audience_relation": "external_advisory_review",
                "decision_task": "审阅指标口径与抽查缺口，界定现有数据足以支持的结论边界",
                "prior_knowledge": "high",
                "medium": "async_read",
                "time_budget_seconds": 900,
                "allowed_scopes": ["public", "external_authorized"],
                "brand_master": "classic",
            },
        },
        "sources": [],
        "facts": {},
        "fact_registry": facts,
        "fact_disposition": [
            {
                "fact_id": "F3",
                "disposition": "hero",
                "reason": "独立审阅须先明确指标口径定义（工单创建至首次有效分派响应中位数），置首屏证据表首行",
                "page_ids": ["p1-adv-def"],
            },
            {
                "fact_id": "F2",
                "disposition": "hero",
                "reason": "审阅首屏明确样本范围（三站、前后各四周）与比较口径局限（无同期对照）",
                "page_ids": ["p1-adv-def", "p2-adv-boundary"],
            },
            {
                "fact_id": "F1",
                "disposition": "hero",
                "reason": "在口径定义与实验边界之后紧接列示汇总观察值（4.0h 降至 2.8h）供审阅核验",
                "page_ids": ["p1-adv-def", "p2-adv-boundary"],
            },
            {
                "fact_id": "F4",
                "disposition": "hero",
                "reason": "经受托授权审阅运营抽查台账，首屏与路径页如实列示 40 单中 12 单缺分派字段及待核材料",
                "page_ids": ["p1-adv-def", "p2-adv-boundary"],
            },
            {
                "fact_id": "F5",
                "disposition": "excluded_unauthorized",
                "reason": "委托方内部预算请示属 internal_exec 权限，未纳入外部受托审阅授权范围",
                "page_ids": [],
            },
        ],
        "pages": [
            {
                "id": "p1-adv-def",
                "kind": "layout",
                "intent": "analysis",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页按独立审阅惯例先列出指标口径定义与比较边界，再展开观察汇总值与 40 单抽查缺口。",
                "blocks": [
                    {
                        "id": "a1-hdr",
                        "block": "slide_header",
                        "kicker": "受托审阅",
                        "title": "中位数缩短，因果归因待核",
                        "takeaway": "三站前后各四周无同期对照，须补核缺失的分派记录",
                    },
                    {
                        "id": "a1-tbl",
                        "block": "evidence_table",
                        "layout_mode": "stack",
                        "font_size": 20,
                        "table_style": "full_grid_white",
                        "heading": "审阅底稿",
                        "columns": ["项目", "口径与记录", "边界与待核项"],
                        "rows": [
                            ["口径", "工单创建至首次有效分派响应时长中位数", "核对日志时间戳一致性"],
                            ["样本", "三站前后各四周", "无同期对照"],
                            ["观察", "4.0 小时降至 2.8 小时", "核查季节和工单结构影响"],
                            ["抽查", "40 单中 12 单缺分派字段（30%）", "核查原始记录，复算剔除影响"],
                        ],
                        "notes_heading": "结论",
                        "notes": [
                            {"label": "可支持", "text": "已记录工单中位数降 1.2 小时"},
                            {"label": "归因边界", "text": "降幅 30% 不可单独归因于新流程"},
                        ],
                    },
                    {
                        "id": "a1-foot",
                        "block": "source_footer",
                        "text": "来源：受托审阅底稿（三站前后各四周汇总与授权 40 单抽查台账）。",
                    },
                ],
            },
            {
                "id": "p2-adv-boundary",
                "kind": "layout",
                "intent": "analysis",
                "section": "main",
                "padding": [50, 26, 50, 22],
                "gap": 12,
                "notes": "本页以分岔结构界定当前数据可下结论与补核材料后方可确认结论的边界。",
                "blocks": [
                    {
                        "id": "a2-hdr",
                        "block": "slide_header",
                        "kicker": "受托审阅",
                        "title": "当前仅能报告观察期变化",
                        "takeaway": "归因评估须先补核缺失字段并设置同期对照",
                    },
                    {
                        "id": "a2-fork",
                        "block": "fork_paths",
                        "card_style": "solid_outline_white",
                        "headers": ["当前证据", "关键缺口", "审阅确认路径", "可发布口径"],
                        "source": {
                            "label": "三站前后各四周首次响应中位数",
                            "value": 2.8,
                            "unit": "小时",
                            "detail": [
                                "试点前 4.0 小时（无同期对照）",
                                "抽查 40 单中 12 单缺分派字段",
                            ],
                        },
                        "cause": {
                            "title": "缺对照组与 30% 字段缺口",
                            "note": "归因偏差未排除",
                        },
                        "paths": [
                            {
                                "title": "A 观察性意见",
                                "tone": "neutral",
                                "points": [
                                    "确认已记录样本降幅",
                                    "披露无对照和 12/40 缺口",
                                ],
                                "outcome": "仅披露观察结果",
                            },
                            {
                                "title": "B 补核复算",
                                "tone": "recommend",
                                "tag": "建议",
                                "points": [
                                    "补核 12 单日志做敏感性复算",
                                    "增设对照站观察四周",
                                ],
                                "outcome": "复核净效应",
                            },
                        ],
                    },
                    {
                        "id": "a2-foot",
                        "block": "source_footer",
                        "text": "来源：受托方法论审阅框架（授权核查口径，不含委托方内部预算决策）。",
                    },
                ],
            },
        ],
    }


def make_all_four_scene_authors() -> dict[str, dict]:
    return {
        "internal_exec_board": _make_scene_internal_exec_board(),
        "internal_ops_review": _make_scene_internal_ops_review(),
        "external_client_demo": _make_scene_external_client_demo(),
        "external_advisory_review": _make_scene_external_advisory_review(),
    }


def _extract_pptx_all_xml_text(pptx_path: Path) -> str:
    parts: list[str] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        for name in zf.namelist():
            if name.startswith(("ppt/slides/", "ppt/notesSlides/", "ppt/charts/")) and name.endswith(".xml"):
                parts.append(zf.read(name).decode("utf-8", errors="ignore"))
    return "\n".join(parts)


def _make_clean_audit_results(checklist: dict) -> dict:
    pids = [p["page_id"] for p in checklist["pages"]]
    a8_pages = list(checklist.get("a8_triggered_pages") or [])
    objs = {
        oid: (
            {
                "status": "pass", "findings": [],
                "carrier_challenges": [
                    {
                        "page_id": pid,
                        "cognitive_role": f"{pid} 同源多场景论据呈现",
                        "competing_alternatives": [
                            {"modality": "icon_micro", "candidate": f"alt_micro_{i}", "comparison": f"{pid} 对比微图形与当前载体扫描效率"},
                            {"modality": "chart", "candidate": "chart.grouped-bar", "comparison": f"{pid} 对比图表与表格后，保留可复算明细表"},
                        ],
                        "enrichment_check": f"{pid} 核查图标与图表搭配克制",
                        "verdict": "keep",
                        "rationale": f"{pid} 当前载体契合本场景阅读任务",
                    }
                    for i, pid in enumerate(checklist.get("visual_carrier_challenge_pages", []))
                ],
            }
            if oid == "A5_visual_craft" else (
                {
                    "status": "pass", "findings": [],
                    "headline_reviews": [
                        {
                            "page_id": pid,
                            "summarization_assessment": f"{pid} 标题紧扣本场景决策任务概括关键判断",
                            "declarative_assessment": f"{pid} 陈述清晰自然，无看板标签腔或残缺缩写",
                            "verdict": "pass",
                            "suggested_rewrite": None,
                        }
                        for pid in checklist.get("headline_review_pages", [])
                    ],
                }
                if oid == "A3_narrative_voice" else {"status": "pass", "findings": []}
            )
        )
        for oid, _ in ac.CORE_OBJECTIVES
    }
    if a8_pages:
        objs[ac.A8_ID] = {
            "status": "pass",
            "findings": [],
            "page_checks": [
                {
                    "page_id": pid,
                    "preserved": [f"{pid}: 口径、数字与归因边界忠实保留"],
                    "simplified": [f"{pid}: 视觉骨架提炼核心判断"],
                    "omitted": [],
                    "critical_distortion": False,
                }
                for pid in a8_pages
            ],
        }
    return {
        "schema": ac.RESULTS_SCHEMA,
        "checklist_sha256": ac.canonical_sha256(checklist),
        "input_sha256": checklist["input_sha256"],
        "auditor": {
            "context": "isolated_clean",
            "blind_first_read": True,
            "method": "isolated clean auditor inspected rendered PNGs and verified fact disposition gates",
            "viewed_png_pages": pids,
        },
        "pages_covered": pids,
        "objectives": objs,
        "additional_checks": [],
        "gate_status": "pass",
    }


def build_four_scene_decks(out_root: Path) -> dict[str, dict]:
    """Compile and export all 4 scenes from the single frozen evidence base under `out_root`."""
    out_root.mkdir(parents=True, exist_ok=True)
    scenes = make_all_four_scene_authors()
    summary: dict[str, dict] = {}
    for name, doc in scenes.items():
        sdir = out_root / name
        built = sdir / "built"
        pptx = sdir / f"{name}.pptx"
        pcomp.build_project(doc, built, geometry_policy="computed")
        chk = ppt_runtime.check_project(built)
        exp = ppt_runtime.export_project(built, pptx, built / "tokens.json")
        cl = ac.build_audit_checklist(built, pptx_path=pptx)
        res = _make_clean_audit_results(cl)
        res["pptx_sha256"] = ac.file_sha256(pptx)
        ver = ac.verify_audit_results(cl, res, build_dir=built, pptx_path=pptx)
        summary[name] = {
            "doc": doc,
            "built": built,
            "pptx": pptx,
            "check": chk,
            "export": exp,
            "checklist": cl,
            "verify": ver,
        }
    return summary


class MultiSceneP2SameSourceE2ETests(unittest.TestCase):
    def test_01_four_scenes_share_frozen_evidence_yet_differ_in_lead_structure_and_skins(self) -> None:
        scenes = make_all_four_scene_authors()
        hashes = {
            name: hashlib.sha256(
                json.dumps(doc["fact_registry"], ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            for name, doc in scenes.items()
        }
        # All 4 scenes consume the EXACT same frozen evidence base E
        self.assertEqual(len(set(hashes.values())), 1)

        # Lead slide primary visual block & lead hero fact differ cleanly by scene task
        lead_blocks = {name: doc["pages"][0]["blocks"][1]["block"] for name, doc in scenes.items()}
        self.assertEqual(lead_blocks["internal_exec_board"], "decision_ask")
        self.assertEqual(lead_blocks["internal_ops_review"], "evidence_table")
        self.assertEqual(lead_blocks["external_client_demo"], "ft_chart")
        self.assertEqual(lead_blocks["external_advisory_review"], "evidence_table")

        # Exec vs Ops vs Client vs Advisory lead titles answer 4 distinct scene questions
        lead_titles = {name: doc["pages"][0]["blocks"][0]["title"] for name, doc in scenes.items()}
        self.assertEqual(len(set(lead_titles.values())), 4)
        self.assertIn("2 万元", lead_titles["internal_exec_board"])
        self.assertIn("12 单", lead_titles["internal_ops_review"])
        self.assertIn("4.0 小时降至 2.8 小时", lead_titles["external_client_demo"])
        self.assertIn("因果归因", lead_titles["external_advisory_review"])

        # Skin separation across external client vs external advisory & exec vs ops
        self.assertEqual(scenes["internal_exec_board"]["pages"][0]["blocks"][1]["card_style"], "dark_header_body")
        self.assertEqual(scenes["internal_exec_board"]["pages"][1]["blocks"][1]["items"][1]["table_style"], "bottom_rule_white")
        self.assertEqual(scenes["internal_ops_review"]["pages"][0]["blocks"][1]["table_style"], "full_grid_white")
        self.assertEqual(scenes["external_client_demo"]["pages"][1]["blocks"][1]["card_style"], "top_accent_white")
        self.assertEqual(scenes["external_advisory_review"]["pages"][0]["blocks"][1]["table_style"], "full_grid_white")
        self.assertEqual(scenes["external_advisory_review"]["pages"][1]["blocks"][1]["card_style"], "solid_outline_white")

        # Verify domain skin router aligns with external client vs advisory distinction
        rec_cli = pstyles.recommend_visual_skin(
            "option_cards",
            intent="客户试点验证路径",
            audience_context={"scene_brief": scenes["external_client_demo"]["brief"]["scene_brief"]},
        )
        rec_adv = pstyles.recommend_visual_skin(
            "fork_paths",
            intent="独立审阅结论分岔",
            audience_context={"scene_brief": scenes["external_advisory_review"]["brief"]["scene_brief"]},
        )
        self.assertEqual(rec_cli["recommended_skin"], "top_accent_white")
        self.assertEqual(rec_adv["recommended_skin"], "solid_outline_white")

    def test_02_all_four_scenes_build_export_native_pptx_pass_audit_and_enforce_zero_leakage(self) -> None:
        with tempfile.TemporaryDirectory(prefix="htr-p2-4scenes-") as tmp:
            built_map = build_four_scene_decks(Path(tmp))

            # 1. All 4 scenes pass engine check, native PPTX export, fact_disposition, and audit verify
            for name, bundle in built_map.items():
                with self.subTest(scene=name):
                    self.assertEqual(bundle["check"]["status"], "pass", bundle["check"])
                    self.assertEqual(bundle["export"]["status"], "pass", bundle["export"])
                    self.assertTrue(bundle["pptx"].is_file() and bundle["pptx"].stat().st_size > 10_000)
                    cl = bundle["checklist"]
                    fd_chk = cl["fact_disposition_checks"]
                    self.assertTrue(fd_chk["configured"])
                    self.assertEqual(fd_chk["blocking_violation_count"], 0, fd_chk)
                    self.assertEqual(cl.get("voice_flagged_pages") or [], [], f"{name} has voice flags")
                    self.assertEqual(bundle["verify"]["gate_status"], "pass", bundle["verify"])
                    self.assertEqual(bundle["verify"]["objective_fact_blockers"], [])
                    self.assertEqual(bundle["verify"]["objective_visual_blockers"], [])
                    self.assertEqual(fd_chk["disposed_facts"], len(bundle["doc"]["fact_registry"]))
                    self.assertEqual(cl["body_underfill_pages"], [])
                    observed = bundle["verify"]["pptx_audience_observations"]
                    self.assertEqual(observed["stage"], "pptx")
                    self.assertEqual(observed["author_binding"], "bound")
                    self.assertEqual(
                        [p["page_id"] for p in observed["pages"]],
                        [p["id"] for p in bundle["doc"]["pages"]],
                    )
                    for page in observed["pages"]:
                        with self.subTest(page=page["page_id"]):
                            self.assertGreater(page["rendered_pptx_chars"], 0)
                            self.assertLessEqual(page["rendered_pptx_chars"], 200)
                            self.assertEqual(page["user_hard_line_status"], "compliant_le_200")

            # 2. Byte-level PPTX OOXML zero-unauthorized-leakage verification across slides, notes & charts!
            ops_xml = _extract_pptx_all_xml_text(built_map["internal_ops_review"]["pptx"])
            for tok in ("2 万元", "2万元", "扩试预算", "追加预算"):
                self.assertNotIn(tok, ops_xml, f"internal_ops_review leaked {tok!r} into PPTX XML!")

            client_xml = _extract_pptx_all_xml_text(built_map["external_client_demo"]["pptx"])
            for tok in ("2 万元", "2万元", "扩试预算", "12 单", "12单", "12/40", "分派字段"):
                self.assertNotIn(tok, client_xml, f"external_client_demo leaked {tok!r} into PPTX XML!")

            adv_xml = _extract_pptx_all_xml_text(built_map["external_advisory_review"]["pptx"])
            for tok in ("2 万元", "2万元", "扩试预算", "追加预算"):
                self.assertNotIn(tok, adv_xml, f"external_advisory_review leaked {tok!r} into PPTX XML!")
            # Advisory review IS authorized for F4 (12/40 missing dispatch field) and MUST contain it
            self.assertIn("12", adv_xml)
            self.assertIn("分派字段", adv_xml)

            # Exec board IS authorized for F5 (20k expansion ask) and MUST contain it
            exec_xml = _extract_pptx_all_xml_text(built_map["internal_exec_board"]["pptx"])
            self.assertIn("2 万元", exec_xml)

    def test_03_rendered_copy_exceeds_limit_despite_author_estimate_of_exactly_200(self) -> None:
        # Original split page. Under Option A (data chrome split), narrative prose pushing rendered narrative > 200 MUST block.
        doc = _make_scene_internal_exec_board()
        doc["pages"][1]["blocks"][0].update(
            title="观察降幅具备验证价值，但因果归因与字段完整性仍存缺口",
            takeaway="三站前后各四周响应中位数缩短 1.2 小时；因无同期对照且抽查存在 12/40 单缺分派字段，需以带对照扩试控风险，并同步补齐派单留痕、复核对照基线、明确整改节点、站点执行口径与周期留档复核",
        )
        with tempfile.TemporaryDirectory(prefix="htr-p2-chart-limit-") as tmp:
            built = Path(tmp) / "built"
            pptx = Path(tmp) / "over-budget.pptx"
            pcomp.build_project(doc, built, geometry_policy="computed")
            self.assertEqual(ppt_runtime.check_project(built)["status"], "pass")
            self.assertEqual(ppt_runtime.export_project(built, pptx, built / "tokens.json")["status"], "pass")
            cl = ac.build_audit_checklist(built, pptx_path=pptx)
            review = cl["pages"][1]["copy_review"]
            self.assertGreater(review["rendered_pptx_chars"], 240)
            self.assertEqual(cl["fact_disposition_checks"]["blocking_violation_count"], 0)
            result = _make_clean_audit_results(cl)
            result["pptx_sha256"] = ac.file_sha256(pptx)
            with self.assertRaisesRegex(ac.AuditValidationError, "overclaims"):
                ac.verify_audit_results(cl, result, build_dir=built, pptx_path=pptx)
            result.pop("gate_status")
            checked = ac.verify_audit_results(cl, result, build_dir=built, pptx_path=pptx)
            self.assertEqual(checked["computed_gate_status"], "blocked")
            self.assertEqual(
                [(b["page_id"], b["category"]) for b in checked["objective_visual_blockers"]],
                [("p2-exec-evidence", "copy_over_200")],
            )


if __name__ == "__main__":
    unittest.main()
