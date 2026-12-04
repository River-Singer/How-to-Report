---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 汇报材料通用规范（先读，不可回退）

一切交付材料（《汇报方案.md》、PPT 页面、演讲备注、书面小结）遵守[汇报材料通用规范](references/report-standard.md)十条，冲突时以它为准：
- **书面议论体（不当说明文）**：按论点总结—论据—逻辑辩论（立靶拆驳、代价权衡与边界让步）—下一步安排组织；页眉默认**概括主标题（4–10 字）+ 判断副标题（`takeaway`）**，高层决策页可用观点主标题+口径副标题，禁把未展开假设塞进大标题；假设性推演用 **As-Is vs To-Be** 显式对比；隐性第一人称无“我/我们”，禁“请您/您看”与套话，请求写成四要件事项；事实保真。六类文案细则见[书面议论体](references/audience-copy.md)。
- **一页一论点、一主视觉、少字**：论证关系画成主图示（占版面一半以上），单页可见文字 ≤200 字；积木只做骨架与查阅。
- 用户明确要汇报辅导时才讲怎么汇报。

默认交付《汇报方案.md》（简短安排、总页数与全部逐页内容）。业务未澄清时按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 走两步漏斗：尺度不清先锁 `mandate_scale`；尺度明确后每轮给「3 行主矛盾工作假说 + 1–3 个说明答 A/B 如何翻转判断的分岔问」；答“不知道”锁 `open_fork`；局部修订直接 `revise`。

## 2. 硬底线（Hard）与四级规则

- **Hard 1｜事实与归属保真**：数字、口径、归属、前提与 `open_fork` 原样进入正文与页面。
- **Hard 2｜原生可编辑交付**：经包内引擎输出原生可编辑 PPTX，禁止整页自由 SVG 或裸坐标脚本绕过引擎。
- **Hard 3｜可读与色阶克制**：正文 14pt、底线 ≥9pt、无溢出；**黑灰白**为结构主色，品牌色仅作 10–15% 点缀。
- **Hard 4｜真看成图 + 独立审计**：交付前查看渲染 PNG；独立审计由干净上下文真派 `report-audit` 先盲读再看 PNG，`audit-results.json` 过哈希与 P0 门禁，未做不写通过。

规则分四级：**Hard > Locked（用户已锁定的页数/口径/母版） > Preference（随页任务取舍） > Reference（按需查阅）**。

## 3. 制作 PPTX

在安装包外建工作目录，用包内引擎 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换成本文件所在目录）：

1. `discover`：列出 44 个活跃 `ui.*` 积木（`--logic <词>` 查场景/搭配）、68 种 FT 图表（`--charts [--category <类>]`）、10 张 Contact Sheet（`--sheets`）、19 套精选模板（`--templates`）。
2. `draft`：生成骨架（`--init`）或提取企业母版 `Theme Pack`（`--extract-theme`）；外部 `.xlsx`/`.csv` 变更用 `refresh` 刷新。
3. `measure`：预检字高、`canvas_svg` 字号（≥9pt）、溢出与 `copy_budget`（字数、`voice_flags`、`focus_flags`）。
4. `build`：测排、套母版、导出 PPTX、渲染逐页 PNG（`--render-pngs`）并生成 `validation/audit-checklist.json`。
5. `audit`：校验独立审计 `audit-results.json`（哈希绑定、`A1–A5` + `A8`、PNG 核验、P0 阻断）。

```text
python -B "<HTR>/scripts/report_engine.py" discover --logic 因果
python -B "<HTR>/scripts/report_engine.py" discover --charts --category part-to-whole
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
```

- **主视觉与 68 种 FT 图表**：44 个活跃积木（含 29 种原生拓扑与直调 68 种 FT 图表的 `ui.ft_chart`，支持 think-cell 图例/数据标识/差异与 CAGR/参考线与 OLS 趋势线/公式条），10 张图谱分组查：[骨架与 FT](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [立项与模板](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [进度价值链](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [架构与导图](assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [步序时序泳道](assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [战略层级圈层](assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [漏斗矩阵决策](assets/design-system/contact-sheets/07-roadmap-value-blocks.png) · [FT 一](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [二](assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [三](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png)。**单拓扑自动顶部居中（16px 顶距+水平居中）；双拓扑须 1 主+1 辅（65:35，`focus_role`）**，见[主次焦点与图示逻辑](references/diagram-logic-and-focus.md)。
- **企业母版**：先 `draft --extract-theme`，在 `brief.theme_pack` 绑定。

## 4. 按需专题

| 场景 | 按需直达 |
|---|---|
| 主次焦点编排、图示逻辑与图表判断 | [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| PPT 交接、论证组织与审计委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余专项与兼容 CLI | [完整索引](references/topic-index.md) |
