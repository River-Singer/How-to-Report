---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 汇报材料通用规范（先读，不可回退）

一切交付材料遵守[汇报材料通用规范](references/report-standard.md)十条，冲突时以它为准：
- **书面议论体**：按论点总结—论据—逻辑辩论（立靶拆驳、代价权衡与边界）—下一步安排组织；页眉默认**概括主标题（4–10 字）+ 判断副标题（`takeaway`）**，高层页可用观点主标题+口径副标题，禁未展开假设进大标题；推演用 **As-Is vs To-Be**；隐性第一人称无“我/我们”，禁“请您/您看”与套话，请求写四要件；事实保真。细则见[书面议论体](references/audience-copy.md)。
- **一页一论点、一主视觉、少字**：论证关系画成主图示（占版面一半以上），单页可见文字 ≤200 字；积木只做骨架与查阅。
- 仅用户明确要汇报辅导时讲怎么汇报。

默认交《汇报方案.md》（安排、页数与逐页内容）。业务未明按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 走两步漏斗：先锁 `mandate_scale`；后每轮给「3 行主矛盾假说 + 1–3 分岔问」；答“不知道”锁 `open_fork`；局部修订用 `revise`。

## 2. 硬底线（Hard）与四级规则

- **Hard 1｜事实归属保真**：数字、口径、归属、前提与 `open_fork` 原样入页。
- **Hard 2｜`page.blocks` 原生可编辑主轨**：经引擎以 `page.blocks` 输出原生 PPTX；禁手写裸 `layout` 纯文本框（`--for-audience` 拦截 ≥50% 纯文本墙），禁整页自由 SVG 或裸坐标脚本。
- **Hard 3｜可读、贴底与色阶克制**：正文 14pt、底线 ≥9pt、无溢出、页脚贴底（禁半屏悬空）；**黑灰白**主色，点缀 ≤15%；Classic `secondary`（`#0077C8`）是**强调蓝**，次要灰字用 `muted`（`#505050`），禁正文大面积蓝字。
- **Hard 4｜真看成图 + 独立审计**：交付前看 PNG；干净上下文真派 `report-audit` 盲读并看 PNG，`audit-results.json` 过哈希、P0 与视觉客观门禁，未做不写通过。

四级规则：**Hard > Locked（锁定页数/口径/母版，不豁免视觉化与色阶底线） > Preference > Reference**。

## 3. 制作 PPTX

包外建工作目录，用 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换本目录）：

1. `route`：思路→29 弹性拓扑/68 FT 图表/`ui.custom_svg`/`split+stack`，`--used` 防单调。
2. `discover`：查 45 积木（`elastic_variants`/`--logic`）、68 图表（`--charts`）、74 图标（`--icons`）、11 图谱（`--sheets`）、19 模板（`--templates`）。
3. `draft`：`--init` 建 `page.blocks`（`blocks:[slide_header,<主图示>,source_footer]` 自动贴底）或 `--extract-theme` 抽企业母版；`.xlsx`/`.csv` 用 `refresh`。
4. `measure`：预检溢出、`canvas_svg`（≥9pt）与 `copy_budget`（字数/`voice_flags`/`focus_flags`/`visual_flags`/蓝字与悬空页脚）。
5. `build` / `audit`：导 PPTX、渲 PNG（`--render-pngs`，自动回退 cairosvg）并过独立审计 `audit-results.json`。

```text
python -B "<HTR>/scripts/report_engine.py" route --intent "6列5行跨部门泳道" --used "fork_paths"
python -B "<HTR>/scripts/report_engine.py" draft --init --output author.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
```

- **弹性图示、图标与手画 SVG**：45 积木含 29 弹性拓扑（`swimlane_flow` 2–8×2–7、`step_sequence` 2–10 步 S 形、`value_matrix` 2×2–5×5 等，禁阉割维数）、`ui.ft_chart`（68 FT 图表+think-cell 标注/CAGR/参考线/公式）、`ui.custom_svg`（原生 SVG + `<icon name="..."/>` 宏）；`kpi_strip` 支持图标+`sparkline`/`progress`。图谱：[01](assets/design-system/contact-sheets/01-skeleton-blocks.png)·[02](assets/design-system/contact-sheets/02-budget-proposal-blocks.png)·[03](assets/design-system/contact-sheets/03-activity-project-blocks.png)·[04](assets/design-system/contact-sheets/04-architecture-review-blocks.png)·[05](assets/design-system/contact-sheets/05-argument-diagram-blocks.png)·[06](assets/design-system/contact-sheets/06-topology-architecture-blocks.png)·[07](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)·[FT1](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png)·[2](assets/design-system/contact-sheets/09-ft-charts-time-dist.png)·[3](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png)·[图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。**单拓扑顶部居中；双拓扑 65:35（`focus_role`）**，见[选型与变式](references/diagram-logic-and-focus.md)。
- **企业母版**：先 `draft --extract-theme`，在 `brief.theme_pack` 绑定。

## 4. 按需专题

| 场景 | 按需直达 |
|---|---|
| 主次焦点编排、图示逻辑与图表判断 | [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| PPT 交接、论证组织与审计委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余专项与兼容 CLI | [完整索引](references/topic-index.md) |
