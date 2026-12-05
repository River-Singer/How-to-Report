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

在安装包外建工作目录，用 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换本目录）：

1. `route`：抽象思路→29 弹性拓扑/全量 68 FT 图表/`ui.custom_svg`/多图 `split+stack` 组合与变式，`--used` 防模板轮换。
2. `discover`：查 45 积木（含 `elastic_variants` 与 `--logic`）、68 FT 图表（`--charts`）、74 语义图标（`--icons`）、11 图谱（`--sheets`）、19 结构模板（`--templates`）。
3. `draft`：骨架（`--init`）或企业母版 `Theme Pack`（`--extract-theme`）；外链 `.xlsx`/`.csv` 用 `refresh` 刷数。
4. `measure`：预检溢出、`canvas_svg`（≥9pt）与 `copy_budget`（字数/`voice_flags`/`focus_flags`/`visual_flags` 去文本墙与防单调）。
5. `build` / `audit`：导出原生可编辑 PPTX、渲染 PNG（`--render-pngs`）并过独立审计 `audit-results.json`。

```text
python -B "<HTR>/scripts/report_engine.py" route --intent "6列5行跨部门泳道" --used "fork_paths"
python -B "<HTR>/scripts/report_engine.py" discover --icons --category governance
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
```

- **弹性图示、图标与手画 SVG**：45 积木含 29 弹性拓扑（如 `swimlane_flow` 2–8×2–7 含 6×5 横/纵、`step_sequence` 2–10 步 S 形、`value_matrix` 2×2–5×5，绝不阉割维数）、`ui.ft_chart`（68 FT 图表+think-cell 图例/标识/CAGR/参考线/OLS/公式）、`ui.custom_svg`（物理/空间定制图直写原生 SVG + `<icon name="..."/>` 宏）；`kpi_strip` 支持图标+`sparkline`/`progress`。图谱：[01](assets/design-system/contact-sheets/01-skeleton-blocks.png)·[02](assets/design-system/contact-sheets/02-budget-proposal-blocks.png)·[03](assets/design-system/contact-sheets/03-activity-project-blocks.png)·[04](assets/design-system/contact-sheets/04-architecture-review-blocks.png)·[05](assets/design-system/contact-sheets/05-argument-diagram-blocks.png)·[06](assets/design-system/contact-sheets/06-topology-architecture-blocks.png)·[07](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)·[FT1](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png)·[2](assets/design-system/contact-sheets/09-ft-charts-time-dist.png)·[3](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png)·[图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。**单拓扑顶部居中；双拓扑 65:35（`focus_role`）**，见[选型与变式](references/diagram-logic-and-focus.md)。
- **企业母版**：先 `draft --extract-theme`，在 `brief.theme_pack` 绑定。

## 4. 按需专题

| 场景 | 按需直达 |
|---|---|
| 主次焦点编排、图示逻辑与图表判断 | [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| PPT 交接、论证组织与审计委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余专项与兼容 CLI | [完整索引](references/topic-index.md) |
