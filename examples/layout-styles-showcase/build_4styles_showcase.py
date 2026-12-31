#!/usr/bin/env python3
"""Build 4 Orthogonal Layout-Style Showcase PPTXs from ONE Identical Sanitized `author.json` (HTR v1.7.0).

Proves that switching a single line (`brief.layout_style`) in HTR compiles the exact same
content into 4 genuinely distinct, 100% native editable DrawingML PowerPoint decks:
  1. `classic_grid`           — White canvas, sharp 90deg corners, framed rails (Default corporate/JV)
  2. `soft_capsule_bento`     — Mist-blue `#F3F6FA` canvas, borderless white `rx=18` Bento tiles & pills
  3. `heterogeneous_topology` — Chamfered octagons, hex badges, diamond watershed & sweeping κ-curves
  4. `frameless_swiss`        — Warm archival `#FAF9F5` paper, 90% borderless copy & Swiss hairlines

Usage:
  python examples/layout-styles-showcase/build_4styles_showcase.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "skills" / "how-to-report" / "scripts" / "report_engine.py"
OUT_DIR = Path(__file__).resolve().parent

STYLES = (
    ("classic_grid", "HTR_Style01_Classic_Grid.pptx"),
    ("soft_capsule_bento", "HTR_Style02_Soft_Capsule_Bento.pptx"),
    ("heterogeneous_topology", "HTR_Style03_Heterogeneous_Topology.pptx"),
    ("frameless_swiss", "HTR_Style04_Frameless_Swiss.pptx"),
)


def build_sanitized_author(layout_style: str) -> dict:
    """100% sanitized public-safe enterprise AI Digital Employee exploration deck (7 slides)."""
    return {
        "schema_version": "0.1",
        "project_id": f"htr-4style-{layout_style}",
        "revision": 1,
        "brief": {
            "language": "zh-CN",
            "report_type": "explain",
            "discourse_profile": "zh_institutional",
            "header_mode": "zh_nominal_topic",
            "copy_profile": "advisory_readahead",
            "layout_style": layout_style,
            "audience": "星辰智造集团管理层",
            "palette_id": "classic",
            "design_profile": "report-14pt",
            "glossary": [
                {"canonical": "企业数字员工", "forbidden": ["智能体", "Agent", "小助手"]},
                {"canonical": "星辰智造集团", "forbidden": []},
            ],
            "compliance_guardrails": {
                "forbidden_terms": ["RAG", "MCP", "API", "赋能", "闭环", "抓手", "底座"],
                "boundary_rules": [],
                "audience_mandates": [],
            },
        },
        "sources": [],
        "facts": {},
        "pages": [
            {
                "id": "p0-cover",
                "kind": "layout",
                "intent": "cover",
                "page_role": "cover",
                "justify": "center",
                "notes": "脱敏合成演示稿：同一份内容通过切换 brief.layout_style 生成四种不同特征值排版风格。",
                "blocks": [
                    {
                        "id": "p0-c1",
                        "block": "template_design",
                        "design": "design.cover/split",
                        "content": {
                            "eyebrow": "数字化转型专题介绍 · 脱敏示例",
                            "hero_title": "AI 数字员工的场景探索与安全治理",
                            "topic": "从日常协作、业务初审到正向推广与安全宣贯并重",
                            "author": "AI 协作应用小组 · 星辰智造集团",
                            "date": "2027 年 1 月",
                        },
                    }
                ],
            },
            {
                "id": "p1-background",
                "kind": "layout",
                "intent": "analysis",
                "page_role": "main",
                "notes": "上半部交代 AI 三阶段演进，下半部明确 2027 年 1 月底开放企业数字员工使用及四项核心功能。",
                "blocks": [
                    {
                        "id": "p1-h1",
                        "block": "slide_header",
                        "kicker": "01 背景与阶段",
                        "title": "AI 发展阶段与企业数字员工背景",
                    },
                    {
                        "id": "p1-tl1",
                        "block": "interval_timeline",
                        "compact": True,
                        "events": [
                            {"offset": 0, "label": "2023–24 年", "action": "单次对话问答", "owner": "查资料、改文字，结果不沉淀"},
                            {"offset": 2, "label": "2025 年", "action": "辅助整理起草", "owner": "能读材料出草稿，步骤仍在人手里"},
                            {"offset": 4, "label": "2026 年", "action": "实用拐点", "owner": "技能与知识库定步骤，可反复调用", "emphasis": True},
                        ],
                    },
                    {
                        "id": "p1-afg1",
                        "block": "anchor_feature_grid",
                        "compact": True,
                        "arrow_label": "四项核心功能",
                        "anchor": {
                            "header": "平台背景与开放节点",
                            "highlight": "2027 年 1 月底开放",
                            "title": "进驻公司内部协作平台",
                            "body": "以数字同事身份进驻，数据全程留存公司内网。",
                        },
                        "features": [
                            {"badge": "01", "title": "群聊原生协作", "detail": "在工作群内直接提问、领表与督办", "tone": "focus"},
                            {"badge": "02", "title": "直连文档与台账", "detail": "读写既有电子表，不另建独立系统"},
                            {"badge": "03", "title": "按规程自主执行", "detail": "沿已固化步骤连续核查，减少重复操作"},
                            {"badge": "04", "title": "权限对齐与人工把关", "detail": "关键节点留人工终审，全程留痕可查"},
                        ],
                    },
                    {
                        "id": "p1-f1",
                        "block": "source_footer",
                        "text": "来源：星辰智造集团数字化平台开放口径（脱敏模拟示例，2027 年 1 月）。",
                    },
                ],
            },
            {
                "id": "p2-capability",
                "kind": "layout",
                "intent": "analysis",
                "page_role": "main",
                "notes": "拆解数字员工的能力构成：平台自带基础 + 团队重点培养的技能（双手）与知识库（业务大脑）→ 可上岗的企业数字员工，并引出三条建设路线。",
                "blocks": [
                    {
                        "id": "p2-h1",
                        "block": "slide_header",
                        "kicker": "02 能力构成",
                        "title": "企业数字员工的能力构成与培养目标",
                    },
                    {
                        "id": "p2-eq1",
                        "block": "equation_synthesis",
                        "compact": True,
                        "base": {
                            "title": "平台既有基础",
                            "items": [
                                {"title": "通用理解与任务拆解", "detail": "读懂提问并调度既有工具"},
                                {"title": "内网权限与上下文记忆", "detail": "沿用员工权限，记住多轮前文"},
                            ],
                        },
                        "focus": {
                            "title": "小组重点培养的两项核心能力",
                            "columns": [
                                {"title": "技能（Skill）", "subtitle": "相当于双手", "detail": "把熟手步骤写成固定规程，可反复调用", "tone": "focus"},
                                {"title": "知识库（Knowledge）", "subtitle": "相当于业务大脑", "detail": "集中存放制度与标准空白表，回答有出处", "tone": "focus"},
                            ],
                        },
                        "outcome": {
                            "badge": "培养目标",
                            "title": "可上岗数字员工",
                            "bullets": ["照规程稳定办事", "答疑领表有依据"],
                        },
                        "roadmap": {
                            "heading": "培养目标与三项能力建设方向",
                            "arrow_label": "落到岗位",
                            "stage1": {
                                "title": "① 依托既有条件",
                                "items": [
                                    {"title": "数据留存公司内网", "detail": "复用现有组织账号与台账"},
                                ],
                            },
                            "stage2": {
                                "title": "② 核心工作目标",
                                "goal_title": "培养企业数字员工",
                                "goal_detail": "把技能与知识库沉淀为共享岗位能力",
                                "sub_title": "单点试跑 → 规范复用",
                                "sub_detail": "正向推广与安全宣贯同步推进",
                            },
                            "branches": [
                                {"badge": "方向一", "title": "专项业务辅助技能", "detail": "聚焦材料初审与进度跟踪两个高频场景", "tone": "focus"},
                                {"badge": "方向二", "title": "日常办公提效技能", "detail": "覆盖多项目协同与专业汇报图表制作", "tone": "navy"},
                                {"badge": "方向三", "title": "业务知识库与安全宣贯", "detail": "统管标准空白表，同步开展风险警示教育", "tone": "risk"},
                            ],
                        },
                    },
                    {
                        "id": "p2-f1",
                        "block": "source_footer",
                        "text": "来源：星辰智造集团 AI 协作应用小组建设方案（脱敏模拟示例）。",
                    },
                ],
            },
            {
                "id": "p3-scenarios",
                "kind": "layout",
                "intent": "process",
                "page_role": "main",
                "notes": "先通过群内对话展示企业数字员工能为一线做什么，右侧一一对应背后依托的知识库与跟踪技能。",
                "blocks": [
                    {
                        "id": "p3-h1",
                        "block": "slide_header",
                        "kicker": "03 场景演示",
                        "title": "面向一线的四大日常协作场景",
                    },
                    {
                        "id": "p3-cd1",
                        "block": "chat_dialogue",
                        "compact": True,
                        "window_badge": "公司内部协作群",
                        "title": "群内交互示意",
                        "turns": [
                            {
                                "user": "第三阶段什么时候截止，需要提交哪些材料？",
                                "ai": "第三阶段 2027 年 1 月 27 日截止，需提交《问题清单汇总表及根因分析卡》，重点清单不超过 5 条。",
                            },
                            {
                                "user": "发一份当前版本的标准空白表吧？",
                                "ai": "已发送附件 1 与附件 2 标准空白表，均为统一受控版本，可直接填写。",
                            },
                            {
                                "user": "各小组材料初查进度现在怎么样？",
                                "ai": "模拟快照：4 个小组 12 项任务完成 5 项，甲组 4 条全部合规，乙组缺根因，丙组超条数并逾期。",
                            },
                            {
                                "title": "周五定时巡检提醒",
                                "alert_badge": "主动预警",
                                "tone": "risk",
                                "ai": "距 1 月 27 日截止剩 8 个工作日，丙、丁小组今日到期，已在群内分级提醒责任人补交。",
                            },
                        ],
                        "mapping_panel": {
                            "title": "依托的数字员工能力",
                            "items": [
                                {"badge": "①", "title": "制度与节点答疑", "tag": "知识库", "detail": "按通知原文精准给出处与截止日"},
                                {"badge": "②", "title": "一键发放标准空白表", "tag": "知识库", "detail": "表库集中统管，避免误用旧版"},
                                {"badge": "③", "title": "实时查询初查进度", "tag": "跟踪技能", "detail": "直读共享台账，按小组汇总状态"},
                                {"badge": "④", "title": "临期主动巡检预警", "tag": "跟踪技能", "tone": "risk", "detail": "按节点自动在群内提醒责任人"},
                            ],
                        },
                    },
                    {
                        "id": "p3-f1",
                        "block": "source_footer",
                        "text": "来源：专项实践活动四阶段口径（脱敏模拟示例，小组名称与日期均为虚拟样本）。",
                    },
                ],
            },
            {
                "id": "p4-review",
                "kind": "layout",
                "intent": "process",
                "page_role": "main",
                "notes": "三段式展示材料初审机制：左输入既有材料、中核查五项硬口径、右输出整改提醒实样与人工终审边界。",
                "blocks": [
                    {
                        "id": "p4-h1",
                        "block": "slide_header",
                        "kicker": "04 机制实操",
                        "title": "专项活动材料前置初审流程",
                    },
                    {
                        "id": "p4-ipo1",
                        "block": "input_platform_output",
                        "compact": True,
                        "arrow_labels": ["全量读取", "输出清单"],
                        "inputs": {
                            "title": "① 输入既有材料",
                            "items": [
                                {"title": "活动通知原文", "detail": "四阶段节点与核查口径"},
                                {"title": "标准空白表模板", "detail": "收集表与根因分析卡"},
                                {"title": "各小组填报电子表", "detail": "逐组汇总的原始电子件"},
                            ],
                            "timeline_title": "四阶段时间节点",
                            "timeline": [
                                {"label": "11/16–11/30 动员征集"},
                                {"label": "12/01–12/31 对标找差"},
                                {"label": "01/01–01/27 基层汇总", "tone": "focus"},
                                {"label": "01/28–02 底 统筹归并"},
                            ],
                        },
                        "platform": {
                            "title": "② 数字员工核查五项硬口径",
                            "tone": "focus",
                            "modules": [
                                {"badge": "01", "title": "覆盖人数与反馈时限", "detail": "每人 ≥1 条，7 个工作日内回复去向"},
                                {"badge": "02", "title": "内容质量与具体场景", "detail": "查空话口号，核具体业务场景与根因"},
                                {"badge": "03", "title": "重点清单条数上限", "detail": "基层 ≤5 条、总部 ≤3 条，超限提示去重"},
                                {"badge": "04", "title": "分析卡根因规范", "detail": "区分表面现象与制度原因，须有落地举措"},
                                {"badge": "05", "title": "报备时限与未入选去向", "detail": "提前 5 个工作日报备，未入选入库反馈"},
                            ],
                        },
                        "outputs": {
                            "title": "③ 输出整改提醒实样",
                            "items": [
                                {"badge": "通过", "title": "甲组 4 条全部合规", "detail": "要件齐备，可直接进入终审", "tone": "focus"},
                                {"badge": "整改", "title": "乙组分析卡缺根因", "detail": "未区分表面与制度原因，需补写", "tone": "risk"},
                                {"badge": "整改", "title": "丙组清单超条数", "detail": "提报 7 条超上限，提示合并去重", "tone": "risk"},
                            ],
                            "footer_box": {
                                "title": "人机把关边界",
                                "detail": "数字员工仅做前置查漏与提醒，最终审核与认定仍由业务组织完成。",
                            },
                        },
                    },
                    {
                        "id": "p4-f1",
                        "block": "source_footer",
                        "text": "来源：星辰智造集团专项活动核查口径（甲/乙/丙组均为脱敏模拟示例）。",
                    },
                ],
            },
            {
                "id": "p5-watershed",
                "kind": "layout",
                "intent": "comparison",
                "page_role": "main",
                "notes": "左正面行业实效案例、右反面信息安全与网络安全警示，经居中双刃剑分水岭收敛至底部双向宣传目标。",
                "blocks": [
                    {
                        "id": "p5-h1",
                        "block": "slide_header",
                        "kicker": "05 安全与宣贯",
                        "title": "AI 是把双刃剑：正向推广与安全宣传并重",
                    },
                    {
                        "id": "p5-bpw1",
                        "block": "bipolar_watershed",
                        "left_cases": [
                            {"badge": "采购质量 · 行业标杆 A", "headline": "AI 根因初析 + 专家决策", "detail": "自动完成 8D 根因初析，专家聚焦复杂研判与最终把关。"},
                            {"badge": "客户服务 · 行业标杆 B", "headline": "提效 50%+ · 满意度 96%+", "detail": "承接标准咨询，复杂纠纷带摘要热转人工坐席处理。"},
                            {"badge": "制造维护 · 行业标杆 C", "headline": "实时预警 + 人工确认", "detail": "嵌入设备监测流程，异常实时预警并推送标准处置指引。"},
                        ],
                        "right_cases": [
                            {"badge": "网安 · 财务系统入侵", "headline": "失款 1,800 万+ · 波及 50 余家", "detail": "黑客借 AI 扫漏洞篡改付款指令，多家机构紧急断网预警。"},
                            {"badge": "信安 · 境外 AI 泄密", "headline": "20 天连发 3 起核心外泄", "detail": "违规向境外公网 AI 上传源码与纪要，引发严重安全追责。"},
                            {"badge": "网安 · 违规软件窃密", "headline": "设备遭远控 · 重罚 105.8 万元", "detail": "私装非受控境外代理软件导致办公设备被远控窃密获刑。"},
                        ],
                        "watershed": {
                            "center_label": "AI 是把双刃剑",
                            "left_label": "正面 · 进核心流程与人机协作",
                            "right_label": "反面 · 信息安全与网络安全红线",
                        },
                        "target": {
                            "title": "AI 协作应用小组双向宣传目标",
                            "items": [
                                {"badge": "正向推广", "headline": "推广内网企业数字员工，打破观望顾虑", "detail": "宣贯人机协作实效，助力日常办公与专项工作提效减负", "tone": "focus"},
                                {"badge": "安全宣贯", "headline": "借一线学习常态敲响信安与网安警钟", "detail": "严禁外传内部文件与私装违规软件，普及防钓鱼口令常识", "tone": "risk"},
                            ],
                        },
                    },
                    {
                        "id": "p5-f1",
                        "block": "source_footer",
                        "text": "来源：公开制造业实测案例、安全监管风险提示与警方公开通报（脱敏汇总）。",
                    },
                ],
            },
            {
                "id": "p6-cycle",
                "kind": "layout",
                "intent": "appendix",
                "section": "backup",
                "page_role": "backup",
                "notes": "结合四个文化构建问题—对标—奋斗—战功循环联动，并配套三项激励机制建议。",
                "blocks": [
                    {
                        "id": "p6-h1",
                        "block": "slide_header",
                        "kicker": "备查 · 治理机制",
                        "title": "四个文化循环联动与三项激励建议",
                    },
                    {
                        "id": "p6-cyc1",
                        "block": "cycle_loop",
                        "variant": "executive_cards",
                        "compact": True,
                        "center": {"title": "四个文化", "subtitle": "循环联动"},
                        "stages": [
                            {"badge": "01", "title": "问题文化", "tag": "查摆痛点", "detail": "立足一线走访，梳理高频繁琐环节"},
                            {"badge": "02", "title": "对标文化", "tag": "立榜找差", "detail": "对标先进标杆找差距，骨干共创能力"},
                            {"badge": "03", "title": "奋斗文化", "tag": "试点宣贯", "detail": "严守安全合规底线，同步开展试点交流"},
                            {"badge": "04", "title": "战功文化", "tag": "实效激励", "detail": "以真实减负成效论战功，纳入评优推广", "tone": "focus"},
                        ],
                    },
                    {
                        "id": "p6-cg1",
                        "block": "card_grid",
                        "columns": 3,
                        "heading": "配套三项激励措施建议",
                        "items": [
                            {"badge": "01", "title": "揭榜共创激励", "detail": "鼓励跨部门骨干组队揭榜，共创数字员工技能与知识库条目"},
                            {"badge": "02", "title": "试点交流激励", "detail": "借专题交流会展示优秀样板，推广可复制做法并阶段表扬"},
                            {"badge": "03", "title": "评优表彰激励", "detail": "以实际减负实效论战功，将优秀探索优先纳入评优与宣传"},
                        ],
                    },
                    {
                        "id": "p6-f1",
                        "block": "source_footer",
                        "text": "来源：星辰智造集团文化建设与激励建议框架（脱敏模拟示例，不含年度排期）。",
                    },
                ],
            },
        ],
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="htr-4style-") as td:
        td_p = Path(td)
        for style_id, pptx_name in STYLES:
            author = build_sanitized_author(style_id)
            ap = td_p / f"author_{style_id}.json"
            ap.write_text(json.dumps(author, ensure_ascii=False, indent=2), encoding="utf-8")
            built = td_p / f"built_{style_id}"
            tmp_pptx = td_p / pptx_name
            pptx_out = OUT_DIR / pptx_name
            cmd = [
                sys.executable, "-B", str(ENGINE),
                "build", "--input", str(ap), "--output", str(built),
                "--pptx", str(tmp_pptx), "--geometry-policy", "computed", "--overwrite",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if res.returncode != 0:
                print(f"[FAIL] {style_id}: rc={res.returncode}\n{res.stderr}\n{res.stdout}", file=sys.stderr)
                return res.returncode
            import shutil
            shutil.copy2(tmp_pptx, pptx_out)
            print(f"[OK] {style_id} -> {pptx_out.name} ({pptx_out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
