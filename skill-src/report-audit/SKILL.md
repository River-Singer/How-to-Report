---
name: report-audit
description: 审 PPT、独立审查汇报材料/汇报方案、盲读挑毛病、核查事实口径或交付前验收时使用。独立核对目标回答、页内阅读路径推导闭合、事实与遗漏、模板与数据可视化、视觉排版与修复建议，可直接接收外来文档。
---

# Report Audit（三尺度辩证审计）

> **核心原则**：按 **宏观（故事线与目标）→ 中观（页内推导闭合 `scanpath_deduction`）→ 微观（事实口径、载体与视觉实查）** 三尺度独立审阅；只判证据，不猜意图，不放水。规范见 [汇报通用规范](references/report-standard.md) 与 [数据表示选择](references/ppt-data-display.md)。

---

## 1. 宏观尺度（Macro）：三层隔离真盲读、反推故事线与减页挑战

1. **三层隔离输入契约（防剧透锚定 + 防缺约束幻觉）**：
   - **第 1 层必传（Objective Mandates）**：受众、甲方显式硬约束（如 `30% 趋势 + 70% 实操`、合规禁词、权责边界、`copy_profile`，自动汇总于 `inspect-brief.objective_mandates` / `mandate.json`）；
   - **第 2 层必读（Artifact Only）**：成品 PPTX、渲染 PNG 与 `inspect-brief`（含 `embedded_images` 逐图清单，必核截图内零禁词/水印/串味）；
   - **第 3 层严禁传（Spoilers）**：一阶段真盲读**严禁接收作者《汇报方案.md》**与构建脚本！仅凭第 1–2 层填齐 `blind_first_read_reconstruction`（`without_proposal_doc: true`、逐页复述、反推目标、**`narrative_interruption_check`** 查抽象页是否截断连续案例弧、**`image_claim_closure_check`** 查宣称与配图实证闭合、**`spatial_pointer_check`** 查箭头指向）；二阶段再核 `L1 > L2 > L3 > L4` 原材。
2. **六维业务发现与咨询建言审计（[六维原理](references/bd-first-principles-axes.md) · [咨询五维](references/advisory-consulting-methodology.md)）**：① 非决策型汇报严禁强加伪决策页，上游立项会不以采购细则喧宾夺主；② 缺背景直奔价格记 P1；③ **认识独立性红线**：委托方需求用利益冲突源（单一投标报价人天）作依据记 P1；④ `advisory` 严查自引本企、有 WHAT 无 HOW、黑话未转译、AI 假图、违背并列平权同色律（平权组单挑涂蓝；显式多彩全员各异色除外）与 `cardRadius` 分裂；⑤ 重大反证同屏披露。
3. **减页与母版顺序**：必问“能否少一页且核心判断无损？”（[全稿减页](references/ppt-visual-review.md#全稿减页挑战)）；企业三页母版核 **`封面 → 正文 → 封底(closing) → 备查(backup)`**。
4. **隔离纪律**：按 [委派契约](references/agent-delegation.md) 与 [审计主流程](references/audit-method.md) 由干净上下文执行，只写结果不改原稿；无物理隔离时声明 `constrained_host_self_check`。

---

## 2. 中观尺度（Meso）：页内推导闭合（`scanpath_deduction` 硬门禁）

每页正文必填 `scanpath_deduction`（`entry_element`、`hops_observed`、`deductive_closure: "closed"|"broken"`、`broken_link_diagnosis`）：

1. **逐跳核推导**：顺阅读重力（中文左上→右上→左下→右下，或沿 `κ-Curve`/漏斗）查 `Hop 2` 画面能否直接推出 `Hop 1` 结论；
2. **派生数字三档可复算抽检**：原表直读核来源、一步除法核页脚简式；多步派生/跨单位折算大数须本页闭合或索引至 `Backup · 测算依据` 可复算，否则判 `deductive_closure: "broken"`；
3. **断裂必阻断**：判 `broken` 须填诊断并记未决 P0/P1，**`gate_status` 必为 `"blocked"`**；同步核 `saliency_gate.py` 焦点占比与留白。

---

## 3. 微观尺度（Micro）：核源、标题、四类载体与视觉实查

1. **来源分级（`L1 > L2 > L3 > L4`）**：`L3` 独有无据数上屏/派生或盲承 `L4`，在 `source_trust_checks` 记 `l3_unverified_derivation_found: true` 并记 `A4` 阻断。
2. **页眉双检（`A3_narrative_voice.headline_reviews`）、孤立序号与高中生可读性盲测**：3 秒核概括力与陈述力（禁标签腔、残句、黑话与“我/我们/请您/套话”），弱标题判 `rewrite` + `A3` P1。**必查孤立序号残留**（有“维度一/基础一/方案一/（上）”必核是否存在对应的“维度二/基础二/方案二/（下）”，删改后遗留孤立编号立即记 `A3` P1）。**同步执行「高中生可读性测试」**：面向非技术/党政/综合高管听众时，凡未经白话转译的 IT 治理词或咨询黑话（如“受控平台/范式/同源联动/权威信源/脱敏/HTML/WBS/敏数”），一律视作听众理解障碍记 `A3` P1 要求白话改写。叙事正文按 `copy_profile` 守上限（默认主片 ≤200 / Backup ≤260；纯数字与**纯算术公式**计入 `data_chrome_chars`，见 [audience-copy.md](references/audience-copy.md#从正确立场把材料写出来)）。
3. **四类载体与跨七维挑战（`A5_visual_craft.carrier_challenges`）**：
   - 分工：**文字说明与解释（`prose`）**呈背景原理、**diagram** 呈逻辑权责、**chart** 呈量化、**table** 呈精确论据；
   - 从 7 维点名异类对手挑战；含 `ui.evidence_table` 必交 ≥1 条 `modality: "chart"` 对手（如 `chart.sankey` / `chart.stacked-column`）；
   - 严查 P0/P1 缺陷：`deck_pure_text_wall`、`accent_color_body_abuse`、**普通说明/边界框套用装饰性蓝竖条与大蓝勾图标（为设计而设计）**、**二维泳道/矩阵正交分类纯度**、**骨架重复与柱图路径依赖**（多类占比取 **Top 6 + 举例式中性灰 `Others`**）、**图示符号学过重**（[图示符号学](references/diagram-semiotics-and-weight.md)：常规清单禁套 `house_pillars`，顶条用 `interval_timeline`）、**受众颗粒度越界**、悬空页脚、双图均分、`A→B` 箭拼表、依据列核算表、IBCS 反转、SaaS 碎框、字号倒挂与 **AI 手画 SVG 插画越界或风格滥用**（禁为画而画的纯装饰插画、正文架构图/框图/卡片滥用花哨渐变；`ui.annotated_illustration` 核引线、`ui.hero_backdrop` 禁 `<4.5:1` 低对比度）。
4. **A8 认知转换保真**：图表/拓扑/SVG 页列 `preserved`/`simplified`/`omitted` 与 `critical_distortion`，失真即 `blocked`。

---

## 4. 四步极速取证与校验闭环（5–8 轮完成，勿翻原始 SVG）

```text
1. python -B scripts/audit_checklist.py inspect-brief --build-dir built
2. python -B scripts/audit_checklist.py scaffold --build-dir built --pptx report.pptx --output audit-results.json --context isolated_clean
3. （盲读 inspect-brief + PNG 后再读 inputs/ 核源）填齐 audit-results.json（清 TODO/TODO_REVIEW，齐备盲读/scanpath/核源/A1–A5+A8）
4. python -B scripts/audit_checklist.py verify --checklist built/validation/audit-checklist.json --results audit-results.json --build-dir built --pptx report.pptx
```
> 有 PNG 须逐页目检并填 `auditor.viewed_png_pages`；无渲染器须在 `auditor.method` 如实披露。

---

## 5. 按需知识库、反例库与核心参考

- **领域知识（169 篇）**：[财务/成本](knowledge/fin-01-time-capacity-cash.md) · [成本效益](knowledge/fin-02-cost-benefit.md) · [数据口径](knowledge/data-01-comparability.md) · [不确定性](knowledge/data-02-uncertainty-causality.md) · [交付风险](knowledge/pm-01-delivery-status.md) · [安全边界](knowledge/sec-01-control-coverage.md) · [全部目录](knowledge/index.md) · [13 科透镜](knowledge/business-discovery/disciplines/README.md)
- **只读反例与脚本**：`assets/design-system/experience/` · `assets/design-system/visual-asset-registry.json` · `scripts/prose_lint.py` · `scripts/evidence_fidelity.py` · `scripts/fact_disposition.py`
- **工作区与参考**：[图示逻辑](references/diagram-logic-and-focus.md) · [视觉审核](references/ppt-visual-review.md) · [视觉组织](references/ppt-visual-design.md) · [回改](references/audit-handoff.md) · [判断](references/audit-judgment.md) · [数值](references/numeric-evidence.md) · [交接](references/evidence-handoff.md) · [经验](references/report-experience.md) · [多图](references/graph-model.md) · [工作区](references/workspace-contract.md) · [Run](references/audit-run.md) · [宿主](references/host-capabilities.md)
