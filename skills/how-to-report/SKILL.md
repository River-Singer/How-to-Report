---
name: how-to-report
description: 做 PPT、写工作汇报、制作汇报材料/汇报方案、项目评审或管理层决策演示时使用。先澄清主要矛盾交付《汇报方案.md》，再按授权生成可在 PowerPoint 直接编辑的 PPTX；建议同装 report-audit 启用独立审计。
---

# How to Report

> **依赖**：完整独立审计（Hard 4）需同装 `report-audit`；单装本包须明示未做独立审计，禁自判通过。

## 1. 汇报材料通用规范（先读，不可回退）

一切交付材料遵守[汇报材料通用规范](references/report-standard.md)十条，冲突时以它为准：
- **书面议论体与边界**：论点—论据—论证（前提与边界）—下一步安排；**反方拆驳仅作推演与备注，不印正式 PPT**；概括主标题+判断副标题；隐性第一人称无“我/您”与套话；高管版把“期望/P90”转写“平均/前 10%”；细项标 `section:"backup"` 下沉；拍板用 `decision_ask`。见[书面议论体](references/audience-copy.md)。
- **一页一论点、三载体分工与字数**：**图示呈思路逻辑（过去框表测，禁拓扑装纯数字摊算）、图表呈量化分析（流向桑基、增减瀑布）、表格（含指标卡+摊算表）呈精确论据**；**主片 ≤200 字，Backup ≤260 字**；可落地单据用 `ui.form_template`（`verbatim_exempt`）。仅辅导讲怎么汇报。

默认交《汇报方案.md》。业务未明按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 与[13 科透镜](knowledge/business-discovery/disciplines/README.md) 锚定目标；**无关项忽视，可自查/挂 `open_fork` 直出，仅真阻塞项问用户（附兜底）**；局改用 `revise`。

## 2. 硬底线（Hard）与四级规则

- **Hard 1｜事实归属保真**：数字、口径、归属、前提与 `open_fork` 原样入页。
- **Hard 2｜`page.blocks` 原生主轨**：声明内容与关系，引擎算布局，连线原生吸附；禁裸 `layout` 文本墙（`--for-audience` 拦截 ≥50%）。**图表区允许 `ui.custom_svg` 补齐专项图，禁整页装饰 SVG**。
- **Hard 3｜可读、正交、净距与色阶**：正文 14pt、底线 ≥9pt、无溢出、页脚贴底、胶囊底边距正文 ≥8px、二维矩阵纯维正交；黑灰白主色，点缀 ≤15%；Classic `secondary` 为强调蓝（`#0077C8`），灰字用 `muted`。
- **Hard 4｜真看成图 + 独立审计**：交付前看 PNG；干净上下文派 `report-audit` 盲读并看图，`audit-results.json` 过哈希、P0 与视觉门禁，未做不写通过。

四级规则：**Hard > Locked（锁页数/口径/母版，不豁免视觉底线） > Preference > Reference**。

## 3. 工具优先自检（Tool-First）

在包外运行 [report_engine.py](scripts/report_engine.py)，`<HTR>` 为本目录：
1. **选型**：`discover`（`--rationale`/`--cases`/`--sheets`/`--charts`/`--icons`/`--styles`/`--templates`）与 `route`。
2. **编译测量**：`draft --storyline`/`--init` 建 `page.blocks`（`brief.acceptance_spec` 锁范围）；`measure` 查 `copy_budget`/溢出/孤字；`build --for-audience --pptx ... --render-pngs` 导出（缺依赖时用 PowerPoint COM 或 LibreOffice 转 PNG）。
3. **自检自修**：`doctor --work-dir . [--sources sources/] [--profile]` 按 `fix_hint` 修至 0；纯文字稿跑 `check-prose`。
4. **独立门禁**：看图后跑 `dump-text`、`audit-scaffold` 并派干净上下文 `report-audit` 过 `audit`。

```text
python -B "<HTR>/scripts/report_engine.py" draft --storyline storyline.json --output author.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx --render-pngs
python -B "<HTR>/scripts/report_engine.py" doctor --work-dir . --sources sources/ --profile
```

## 4. 积木、皮肤与母版

- **资产**：76 积木含 55 弹性拓扑（含 `as_is_to_be` 5 变式、`decision_ask`、`card_grid`、`form_template` 等，支持 κ-Curve）、4 原画、25 模板、68 图表、24 皮肤与 `ui.custom_svg`。
- **图谱**：[01](assets/design-system/contact-sheets/01-skeleton-blocks.png)·[02](assets/design-system/contact-sheets/02-budget-proposal-blocks.png)·[03](assets/design-system/contact-sheets/03-activity-project-blocks.png)·[04](assets/design-system/contact-sheets/04-architecture-review-blocks.png)·[05](assets/design-system/contact-sheets/05-argument-diagram-blocks.png)·[06](assets/design-system/contact-sheets/06-topology-architecture-blocks.png)·[07](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)·[FT1](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png)·[2](assets/design-system/contact-sheets/09-ft-charts-time-dist.png)·[3](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png)·[图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。
- **排版与皮肤**：默认左上对齐，可直写 `split/stack`（65:35/倒T）或 `auto_layout`；企业母版查 `templates` 写 `brief.theme_pack`；**无锁定母版时必先搜场景样例风格并合成 `brief.custom_skin`**。

## 5. 按需专题

| 场景 | 按需直达 |
|---|---|
| 焦点、桥接与选型 | [思路→PPT 桥接](references/storyline-to-ppt-bridge.md) · [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [积木手册](references/ppt-storybook.md) · [数据表示](references/ppt-data-display.md) |
| 交接、方法与委派 | [PPT 交接](references/ppt-handoff.md) · [生成方法](references/reporting-method.md) · [委派契约](references/agent-delegation.md) |
| 多图、工作区与宿主 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 原稿操作与总索引 | [原稿操作](references/ppt-native-ops.md) · [完整索引](references/topic-index.md) |
