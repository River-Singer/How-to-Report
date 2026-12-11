---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 汇报材料通用规范（先读，不可回退）

一切交付材料遵守[汇报材料通用规范](references/report-standard.md)十条，冲突时以它为准：
- **书面议论体与详略分流**：论点—论据—逻辑辩论（立靶拆驳、让步）—下一步安排；默认**概括主标题（4–10 字）+ 判断副标题（`takeaway`）**；推演用 **As-Is vs To-Be**；隐性第一人称无“我/您”与套话；事实保真。主片留决策主线，背景/细项标 `section:"backup"` 下沉末尾 Backup；**拍板/资源请示用 `decision_ask` 分级，禁平权表**。见[书面议论体](references/audience-copy.md)。
- **一页一论点、一主视觉、少字**：规则/流程/分流/横评/数据必转直观图示（≤200 字）；**可落地审批单/申请表用 `ui.form_template` 按真实单据原样照搬**（`verbatim_exempt` 豁免字数，红标勘误）；仅明确辅导时讲怎么汇报。

默认交《汇报方案.md》。业务未明按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 锚定目标并借[13 科透镜](knowledge/business-discovery/disciplines/README.md)；**HTR 按目标分流提问：无关项忽视，可自查/挂 `open_fork` 的吸收直出，仅真阻塞项问用户（附兜底）**；局改用 `revise`。

## 2. 硬底线（Hard）与四级规则

- **Hard 1｜事实归属保真**：数字、口径、归属、前提与 `open_fork` 原样入页。
- **Hard 2｜`page.blocks` 原生主轨**：经引擎以 `page.blocks` 输出原生 PPTX；禁手写裸 `layout` 纯文本框（`--for-audience` 拦截 ≥50% 文本墙），禁整页自由 SVG。
- **Hard 3｜可读、正交、净距与色阶克制**：正文 14pt、底线 ≥9pt、无溢出、页脚贴底、**胶囊底边距正文 ≥8px**、**二维矩阵严守单轴纯维正交**；**黑灰白**主色，点缀 ≤15%；Classic `secondary` 为**强调蓝(#0077C8)**，灰字用 `muted`。
- **Hard 4｜真看成图 + 独立审计**：交付前看 PNG；干净上下文派 `report-audit` 盲读并看 PNG，`audit-results.json` 过哈希、P0 与视觉门禁，未做不写通过。

四级规则：**Hard > Locked（锁页数/口径/母版，不豁免视觉底线） > Preference > Reference**。

## 3. 制作 PPTX

包外建目录，用 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换本目录；**规矩锁出口，路径给自由**：可走 `storyline.json` 或直写 `page.blocks`/`ui.custom_svg`）：

1. `route`：单页/整套匹配图示防单调；`--emit-gate-signals` 接 `bd_htr_handoff.py`，按预算打包知识用 `knowledge_pack.py`。
2. `discover`：查 75 积木（`--logic`）、68 图表（`--charts`）、82 图标（`--icons`）、24 皮肤（`--styles`）、11 图谱（`--sheets`）、25 模板（`--templates`）。
3. `draft`：`--storyline`/`--init` 建 `page.blocks`；`--extract-theme` 抽母版；`refresh` 刷表。
4. `measure`：预检溢出、`canvas_svg` 与 `copy_budget`（含 `crowding`/`orthogonality`/`archetype_flagged_pages`）。
5. `build` / `dump-text` / `audit-scaffold` / `audit`：导 PPTX 渲 PNG，用 `dump-text` 与 `audit-scaffold` 核文案建骨架再 `audit`。

```text
python -B "<HTR>/scripts/report_engine.py" draft --storyline storyline.json --output author.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --pptx report.pptx --render-pngs
```

- **弹性图示、正交皮肤与企业模板库**：75 积木含 55 弹性拓扑（`triage_flow`/`raci_matrix`/`issue_tree`/`bpmn_gateway_flow`/`organic_split_focus`/`data_lineage_flow`/`executive_dashboard`/`governance_escalation`/`decision_ask`/`form_template` 等，曲线限 1–2 页）、4 原画编排（`editorial_split`/`annotated_illustration`/`hero_backdrop`/`spot_card_grid`）、25 模板、68 FT 图表、24 皮肤（`deck_skin_lock`）与 `ui.custom_svg`。图谱：[01](assets/design-system/contact-sheets/01-skeleton-blocks.png)·[02](assets/design-system/contact-sheets/02-budget-proposal-blocks.png)·[03](assets/design-system/contact-sheets/03-activity-project-blocks.png)·[04](assets/design-system/contact-sheets/04-architecture-review-blocks.png)·[05](assets/design-system/contact-sheets/05-argument-diagram-blocks.png)·[06](assets/design-system/contact-sheets/06-topology-architecture-blocks.png)·[07](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)·[FT1](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png)·[2](assets/design-system/contact-sheets/09-ft-charts-time-dist.png)·[3](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png)·[图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。**单拓扑顶居中；双拓扑 65:35**，见[选型](references/diagram-logic-and-focus.md)。**企业母版**：先跑 `templates --query "<企业名>"` 写 `brief.theme_pack`，未内置则 `draft --extract-theme`。

## 4. 按需专题

| 场景 | 按需直达 |
|---|---|
| 主次焦点、思路桥接与图示选型 | [思路→PPT 桥接](references/storyline-to-ppt-bridge.md) · [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| PPT 交接、论证组织与审计委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余专项与兼容 CLI | [完整索引](references/topic-index.md) |
