---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 汇报材料通用规范（先读，不可回退）

一切交付材料（《汇报方案.md》、PPT 页面、演讲备注、书面小结）遵守[汇报材料通用规范](references/report-standard.md)十条，冲突时以它为准：
- **书面议论体**：每页按论点（标题即判断）—论据—论证—下一步安排（事项、责任方、时点）组织；隐性第一人称，不写“我/我们”，不对听众说话（禁“请您/您看/各位领导”，请求写成“需确定事项/建议”）；客观简洁，用平实书面语，清零口头俗语与套话；事实与归属保真。文体细节见[书面议论体](references/audience-copy.md)。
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

1. `discover`：列出 37 个 `ui.*` 积木（`--logic <词>` 查场景/禁区/搭配）、7 张 Contact Sheet、42 套模板（`--templates`）。
2. `draft`：生成骨架（`--init`）或提取企业母版 `Theme Pack`（`--extract-theme`）；外部 `.xlsx`/`.csv` 变更用 `refresh` 刷新。
3. `measure`：预检字高、`canvas_svg` 字号（≥9pt）、溢出与 `copy_budget`（字数、`voice_flags`、`focus_flags`）。
4. `build`：测排、套母版、导出 PPTX、渲染逐页 PNG（`--render-pngs`）并生成 `validation/audit-checklist.json`。
5. `audit`：校验独立审计 `audit-results.json`（哈希绑定、`A1–A5` + `A8`、PNG 核验、P0 阻断）。

```text
python -B "<HTR>/scripts/report_engine.py" discover --logic 因果
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
```

- **主视觉与主次焦点**：论证流程用 `status_track`/`fork_paths`/`interval_timeline`/`composition_bar`/`process_flow`/`swimlane_flow`（[论证流程](assets/design-system/contact-sheets/05-argument-diagram-blocks.png)）；拓扑结构用 `house_pillars`/`architecture_frame`/`tree_diagram`/`decision_tree`/`cycle_loop`/`quadrant_matrix`（[拓扑结构](assets/design-system/contact-sheets/06-topology-architecture-blocks.png)）；路线图/价值链/漏斗/交集用 `workstream_roadmap`/`chevron_flow`/`funnel_flow`/`venn_overlap`（[路线与转化](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)），另有 `gantt_roadmap` 与堆叠/括号 `budget_bridge`。**双拓扑须按整体局部与主次矛盾分清重点**：最多 1 主 + 1 辅（65:35，`focus_role: "focal"/"context"`），图内仅 1–2 节点标蓝/红，见[主次焦点与图示逻辑](references/diagram-logic-and-focus.md)。
- **骨架与模板桥**：`slide_header`、`source_footer`、`kpi_strip`、`evidence_table` 及直通 42 套模板的 `template_design`（[骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png)）。
- **企业母版**：先 `draft --extract-theme`，在 `brief.theme_pack` 绑定。

## 4. 按需专题

| 场景 | 按需直达 |
|---|---|
| 主次焦点编排、图示逻辑与图表判断 | [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| PPT 交接、论证组织与审计委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余专项与兼容 CLI | [完整索引](references/topic-index.md) |
