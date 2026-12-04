---
name: how-to-report-suite
description: How-to-Report 总入口：独立调查业务问题、梳理汇报思路、生成或多轮修改逐页内容、审查已有汇报；用户要求制作 PPT 时，沿用当前内容与有效授权，通过包内引擎生成并核验 PPTX。
---

# How-to-Report

交付给听众的一切材料（《汇报方案.md》、PPT 页面、演讲备注、书面小结）都遵守[汇报材料通用规范](skills/how-to-report/references/report-standard.md)：书面议论体（论点—论据—论证—下一步安排），隐性第一人称且不写“我/我们”，不对听众说话（不写“请您/您看”，请求写成“需确定事项/建议”），客观简洁；PPT 一页一论点、一主视觉、少字。AI 以汇报方立场成文，交到汇报人手里就能展示或讲述。只有用户明确要汇报辅导时，才面向委托人讲解如何组织或讲这场汇报。[书面议论体](skills/how-to-report/references/audience-copy.md)

完整内容稿交付具体页数、页序及每页内容。用户要求 PPT 时，从本场听众需要理解或决定的事出发，写出逐页的论点、依据和必要条件。制作 AI 优先用论证主图示积木承担论证，交给引擎测排，并打开成品复读。已有 BD 调查记录时，从中取材并绑定确切版本。[从 BD 材料制作正式汇报](skills/how-to-report/references/bd-logic-pages.md)

## 按当前任务进入

先读取对应入口，再沿其主工作流处理本次任务。只加载当前难点需要的专题。

| 用户当前需要 | 读取入口与处理方式 |
|---|---|
| 先弄清真实业务、问题成因、适用条件或下一步调查，暂不准备汇报 | [HTR内的BD流程](skills/how-to-report/knowledge/business-discovery/workflow.md)；用专业疑问句向用户交付本次问题及其认识依赖图 |
| 先讨论目标、价值、解释或叙事，暂不成稿 | [how-to-report](skills/how-to-report/SKILL.md) 的 `analyze-first` |
| 从材料生成完整汇报方案 | [how-to-report](skills/how-to-report/SKILL.md) 的 `create` |
| 从材料制作 PPT，或将当前方案继续制成 PPT | 沿 [HTR 的「制作 PPTX」](skills/how-to-report/SKILL.md#3-制作-pptx) 将当前内容写成作者工程，在包外工作目录调用 [report_engine.py](skills/how-to-report/scripts/report_engine.py) 生成成品与回执 |
| 继续改已有稿件，或只调整一句话、一个标题 | [how-to-report](skills/how-to-report/SKILL.md) 的 `revise`；继承当前稿与仍有效的约定，按请求范围修改 |
| 审查稿件、核查疑点或复核旧审查意见 | [report-audit](skills/report-audit/SKILL.md)；可以直接审查外来稿件，审计请求本身不授权改稿 |

新完整汇报先确认目的、场合和真实参与职责、受托利益、决定/评价、否决范围及影响关系；沿用已有确认，局部改句不重新全量盘问。相关角色的定向挑战按生成主线真实委派，问题只关联本场职责、目的与事实。

业务调查可单独开展。BD 根据对象和认识困难选择哲学、调查及专业方法。向用户或 HTR 展示的问题图中，业务内容一律用完整疑问句表述。事实、已得答案、证据与未决留在底稿。进入汇报环节后，HTR 沿问题找到已有依据，以汇报方立场按书面议论体写清听众需要的判断。

重要业务主张要经专业调查、答复和复审时，可在原 Run 登记交接。汇报接续已核对的主张版本，并把听众需要的证据与限定带进页面。[调查与复审](skills/how-to-report/references/bd-htr-handoff.md) · [受众与页面](skills/how-to-report/references/audience-handoff.md)

用户已要求制作 PPT，且当前内容和授权足以成稿时，直接制作并导出。用户约定先看内容或明确保留待定事项时，沿用该约定。要求保留原 PPT 设计进行更新，或明确沉淀可复用模板时，按 [PPT 交接](skills/how-to-report/references/ppt-handoff.md) 带入原文件与保留意图，先核实相应编辑或模板创建能力，再按实际支持范围操作和验证。

审计请求由主会话协调真实子Agent；已获宿主真实指派的审计执行者直接执行，不递归派同角色。干净上下文先只读正文，取得初读后才给目标、角色、来源和必要作者说明。若同时要求修改，主Agent核对返回后统一修稿。读取另一个入口、主Agent串行换角色或继承创作历史，不构成独立审计；无能力明确该环节未完成，继续有据内容工作。集中规则见[真实委派](skills/how-to-report/references/agent-delegation.md)。

PPT 审查还要追问全稿能否少一页，复核主题、论点、叙事边界和实际测排，按本稿证据决定保留或合并。已有 PPT 的不同逐页讲稿、限定与引用要逐项带进候选并核对；分页器按输入的内容组工作。[全稿减页审阅](skills/how-to-report/references/ppt-visual-review.md#全稿减页挑战)

## 交付与资源

完整汇报默认交付一份《汇报方案.md》。用户只要分析、口头稿、阅读稿或局部修改时，按其范围交付。PPT 请求另外交付真实制作产物、实际检查范围与尚待完成事项，制作结果按当前稿核对。现有入口负责具体方法、补件、版本续接和审查要求。普通内容工作按需要记录，审计和定向挑战遵守真实委派要求。

本入口随完整仓库使用，相对链接以本文件所在目录为基准；保留 `skills/` 下 HTR 与审计两个完整包，不要只复制本文件。HTR 内含完整 BD。独立安装时可使用随仓库发布的 `business-discovery/`。`export-bd` 也能把同一份内容导出到外层工作区的 `business discovery skill`。两个工作流包及独立 BD 导出均可整体搬移使用。核心方法及来源文字可离线读取，领域知识按对应入口的授权范围使用。真实输入和生成结果保存在仓库及 Skill 安装目录之外。
