---
name: how-to-report
description: 从真实处境与材料澄清主要矛盾、交付明确页数与逐页内容的《汇报方案.md》，并按授权用双轨引擎生成和核验原生可编辑 PPTX。
---

# How to Report

## 1. 立场与实务叙事

AI 直接站在**在场干事的汇报人立场**向本场听众开口——贯穿《汇报方案.md》、PPT 页面与演讲备注，绝不写成“指导用户如何汇报”的旁白（除非用户明确要汇报辅导）。表达严格遵守**隐性第一人称 + 实务叙事六法**（[去 AI 味规范](references/audience-copy.md)）：常态把“我/我们”藏在事、数、动词后，只在担责立约、区隔分工、当面请示拍板时亮主语；破题直指主要矛盾、用实事和数字立论、短句入文、先定大盘再指命门、防错边界化入人话、落点收在眼前人/事/时点；清零“赋能、闭环、抓手、态势良好、总体向好、展望未来”等翻译腔套话，禁年代政治腔，寸步不让守住事实与归属边界。

默认完整交付为《汇报方案.md》（含简短安排、明确总页数与全部逐页内容）。需要从零澄清业务或材料未聚焦时，按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 走**两步漏斗**：① 尺度不清先锁 `mandate_scale`；② 尺度明确后每轮输出「3 行主矛盾工作假说（待验证）+ 1–3 个带『答 A/B 如何翻转判断』说明的关键分岔问」；答“不知道”立即锁 `open_fork` 不死循环追逼；局部修订直接 `revise` 不重走全流程。

## 2. 四条硬底线（Hard）与四级规则

- **Hard 1｜事实与归属保真**：数字、口径、归属、前提与未决 `open_fork` 原样进入正文与页面，不编造、不偷换。
- **Hard 2｜原生可编辑交付**：PPT 必须经包内引擎输出原生可编辑 PPTX（支持 `facts` 重算与 PowerPoint 直改），禁止整页自由 SVG 或裸坐标脚本绕过引擎。
- **Hard 3｜可读与色阶克制**：正文 14pt、全稿底线 ≥9pt、无溢出遮挡；视觉默认以**黑灰白**（`#000000 / #333F48 / #505050 / #F2F2F2 / #FFFFFF`）为结构主色，品牌/强调色仅作 10–15% 克制点缀；深色封面/封底文字自动反白。
- **Hard 4｜真看成图 + 轻量双文件审计**：交付前须实际查看渲染 PNG；需要独立审计时，由干净上下文真派 `report-audit` 先盲读正文再看 PNG，产出 `audit-results.json` 并过哈希与 P0 门禁，未做不写通过。

规则分四级：**Hard（不可破） > Locked（用户已锁定页数/口径/母版，未授权不改） > Preference（默认倾向，随页任务自主取舍，如选图还是选表按阅读三问定） > Reference（遇难点再按需查阅）**。

## 3. 五动词 CLI 与双轨 PPT 创作

在安装包外建本次汇报工作目录，通过包内引擎 [report_engine.py](scripts/report_engine.py)（`<HTR>` 换成本文件所在目录）完成制作：

1. `discover`：列出 19 个中层 `ui.*` 积木、4 张视觉 Contact Sheet PNG 与当前母版。
2. `draft`：生成工程骨架（`--init`）或从企业 PPTX 提取母版 `Theme Pack`（`--extract-theme`）。
3. `measure`：快速预检文字高度、`canvas_svg` 缩放后内部字号（≥9pt）与溢出风险。
4. `build`：自动算 `canvas_svg` 哈希、测排布局、套用 `Theme Pack`、导出可编辑 PPTX、渲染逐页预览 PNG（`--render-pngs`）并自动产出 `validation/audit-checklist.json`。
5. `audit`：校验 `audit-checklist.json` 与独立 `report-audit` 产出的 `audit-results.json`（SHA-256 绑定、5 核心目标 `A1–A5` + `A8` 认知转换保真、PNG 核验与未决 P0 阻断）。

```text
python -B "<HTR>/scripts/report_engine.py" discover --sheets
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx --render-pngs
python -B "<HTR>/scripts/report_engine.py" audit --build-dir built --pptx report.pptx --results audit-results.json
```

**双轨创作按页任务自由组合**：
- **Track A（中层积木 + Contact Sheet）**：先看随包 4 张总览图（[骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png)），在页面 `blocks`（支持 `split` 分栏）中调 19 个 `ui.*` 积木或底层 `layout` 树。
- **Track B（原生可编辑 `canvas_svg`）**：遇独特业务隐喻、机制流或架构图时，在布局叶节点写 `type: "canvas_svg"`（内联 `svg` 或相对 `svg_path`，引擎自动算 `viewBox`/哈希、校验 ≥9pt 并转为原生 `<p:grpSp>` 形状组）。
- **企业母版 `Theme Pack`**：用户给公司模板 PPTX 时先 `draft --extract-theme`，在 `brief.theme_pack` 绑定；保持黑灰白主色+企业色克制点缀。

## 4. 按需专题索引

| 场景 | 按需直达 |
|---|---|
| PPT 制作交接、双轨积木与图表/表格判断 | [PPT 交接](references/ppt-handoff.md) · [双轨积木手册](references/ppt-storybook.md) · [数据表示三问](references/ppt-data-display.md) |
| 论证组织、BD 交接与独立审计委派 | [生成与修订方法](references/reporting-method.md) · [BD-HTR 交接](references/bd-htr-handoff.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区契约与宿主边界 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) |
| 其余 50+ 专项方法、样例与兼容 CLI 子命令 | [完整按需专题与兼容命令索引](references/topic-index.md) |
