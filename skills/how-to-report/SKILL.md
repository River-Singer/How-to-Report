---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用双轨引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 文体：书面议论体

汇报材料是**书面议论文**，不是对话或口播：每页按**论点（标题即判断）—论据（数据事实）—论证（因果、对比、分岔）—下一步安排（事项—责任方—时点）**组织，《汇报方案.md》、PPT 页面与演讲备注一律适用（用户明确要汇报辅导除外）。坚持**隐性第一人称**（[文体规范](references/audience-copy.md)）：立场是汇报方，但通篇不写“我/我们”，也不对听众说话（禁“请您/您看/各位领导”，请求写成“需确定事项/建议/下一步”）；客观、简洁、概要，用平实书面语，不用口头俗语；清零“赋能、闭环、抓手、态势良好、展望未来”等套话与年代政治腔，寸步不让守住事实与归属边界。

默认完整交付为《汇报方案.md》（含简短安排、明确总页数与全部逐页内容）。需要从零澄清业务或材料未聚焦时，按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 走**两步漏斗**：① 尺度不清先锁 `mandate_scale`；② 尺度明确后每轮输出「3 行主矛盾工作假说（待验证）+ 1–3 个带『答 A/B 如何翻转判断』说明的关键分岔问」；答“不知道”立即锁 `open_fork` 不死循环追逼；局部修订直接 `revise` 不重走全流程。

## 2. 四条硬底线（Hard）与四级规则

- **Hard 1｜事实与归属保真**：数字、口径、归属、前提与未决 `open_fork` 原样进入正文与页面，不编造、不偷换。
- **Hard 2｜原生可编辑交付**：PPT 必须经包内引擎输出原生可编辑 PPTX，禁止整页自由 SVG 或裸坐标脚本绕过引擎。
- **Hard 3｜可读与色阶克制**：正文 14pt、全稿底线 ≥9pt、无溢出遮挡；视觉默认以**黑灰白**（`#000000 / #333F48 / #505050 / #F2F2F2 / #FFFFFF`）为结构主色，品牌/强调色仅作 10–15% 克制点缀；深色封面/封底文字自动反白。
- **Hard 4｜真看成图 + 轻量双文件审计**：交付前须实际查看渲染 PNG；独立审计由干净上下文真派 `report-audit` 先盲读正文再看 PNG，产出 `audit-results.json` 过哈希与 P0 门禁，未做不写通过。

规则分四级：**Hard（不可破） > Locked（用户已锁定的页数/口径/母版） > Preference（默认倾向，随页任务取舍） > Reference（遇难点按需查阅）**。

## 3. 五动词 CLI 与双轨 PPT 创作

在安装包外建本次汇报工作目录，通过包内引擎 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换成本文件所在目录）完成制作：

1. `discover`：列出 19 个 `ui.*` 积木、4 张 Contact Sheet PNG 与当前母版。
2. `draft`：生成工程骨架（`--init`）或从企业 PPTX 提取母版 `Theme Pack`（`--extract-theme`）。
3. `measure`：预检文字高度、`canvas_svg` 缩放后字号（≥9pt）、溢出与逐页字数（`copy_budget`）。
4. `build`：测排布局、套用 `Theme Pack`、导出可编辑 PPTX、渲染逐页 PNG（`--render-pngs`）并产出 `validation/audit-checklist.json`。
5. `audit`：校验 `audit-checklist.json` 与独立审计的 `audit-results.json`（哈希绑定、`A1–A5` + `A8` 转换保真、PNG 核验、P0 阻断）。

```text
python -B "<HTR>/scripts/report_engine.py" discover --sheets
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
python -B "<HTR>/scripts/report_engine.py" audit --build-dir built --pptx report.pptx --results audit-results.json
```

**页面原则：一页一论点、一主视觉、少字。** 论证关系（因果、分岔、流程、状态、时间节点）默认用 `canvas_svg` 画成主图示，占版面一半以上；单页可见文字（含图中标注，不含页脚与备注）宜 ≤200 字，`measure` 报 `copy_budget` 超 260 字须拆页或改图。数据表示三问只约束定量图表，不排斥概念图示。
- **主视觉（`canvas_svg`）**：在布局叶节点写 `type: "canvas_svg"`（内联 `svg` 或相对 `svg_path`，引擎自动算 `viewBox`/哈希、校验 ≥9pt 并转为原生 `<p:grpSp>` 形状组）。
- **骨架积木（`ui.*`）**：`slide_header`、`source_footer`、`kpi_strip`、`evidence_table` 等只做页眉页脚、指标与明细查阅，不用卡片堆文字代替论证图示；规格见 4 张总览图（[骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png)）。
- **企业母版 `Theme Pack`**：用户给公司模板时先 `draft --extract-theme`，在 `brief.theme_pack` 绑定。

## 4. 按需专题索引

| 场景 | 按需直达 |
|---|---|
| PPT 制作交接、双轨积木与图表/表格判断 | [PPT 交接](references/ppt-handoff.md) · [双轨积木手册](references/ppt-storybook.md) · [数据表示三问](references/ppt-data-display.md) |
| 论证组织、BD 交接与独立审计委派 | [生成与修订方法](references/reporting-method.md) · [BD-HTR 交接](references/bd-htr-handoff.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区契约与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余 50+ 专项方法、样例与兼容 CLI 子命令 | [完整按需专题与兼容命令索引](references/topic-index.md) |
