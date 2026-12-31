---
name: report-audit
description: 审 PPT、独立审查汇报材料/汇报方案、盲读挑毛病、核查事实口径或交付前验收时使用。独立核对目标回答、页内阅读路径推导闭合、事实与遗漏、模板与数据可视化、视觉排版与修复建议，可直接接收外来文档。
---

# Report Audit（三尺度辩证审计）

> **核心原则**：按 **宏观（故事线）→ 中观（全画布点线场与推导闭合 `scanpath_deduction`）→ 微观（事实口径、载体与视觉实查）** 三尺度独立审阅；只判证据，不猜意图，不放水。见 [汇报通用规范](references/report-standard.md) · [数据表示](references/ppt-data-display.md) · [点线文法](references/diagram-generative-grammar.md)。

---

## 1. 宏观尺度（Macro）：三层隔离真盲读、反推故事线与减页挑战

1. **三层隔离输入契约（防剧透锚定 + 防缺约束幻觉）**：
   - **第 1 层必传（Objective Mandates）**：受众、硬约束、禁词、权责边界、`copy_profile`、`discourse_profile`、`header_mode` 与 `glossary`（汇于 `inspect-brief` / `mandate.json`）；
   - **第 2 层必读（Artifact Only）**：PPTX、PNG 与 `inspect-brief`（`B1..Bn`、SVG 箭头、`point_vector_field`、`structural_cognitive_flags`、`embedded_images`）；
   - **第 3 层严禁传（Spoilers）**：一阶段盲读**严禁接收作者《汇报方案.md》**与构建脚本！凭第 1–2 层填 `blind_first_read_reconstruction`（`without_proposal_doc: true`、逐页复述、反推目标、`narrative_interruption_check`、`image_claim_closure_check`、`spatial_pointer_check`、`what_before_how_check`、`unauthorized_scope_check`、`guardrail_echo_check`、`embedded_image_term_check`）；二阶段再核 `L1 > L2 > L3 > L4` 原材。
2. **六维发现与咨询（[六维](references/bd-first-principles-axes.md) · [咨询](references/advisory-consulting-methodology.md)）**：① **非决策型汇报严禁强加**伪决策页；② 缺背景直奔价格记 P1；③ **认识独立性红线**：用单一报价人天充委托方依据记 P1；④ `advisory` 严查自引本企、有 WHAT 无 HOW、黑话未转译、AI 假图、违背并列平权同色律（多彩全员各异色除外）与 `cardRadius` 分裂；⑤ 重大反证同屏披露。
3. **减页与母版**：必问“能否少一页且核心判断无损？”（[减页](references/ppt-visual-review.md#全稿减页挑战)）；企业母版核 **`封面 → 正文 → 封底(closing) → 备查(backup)`**。
4. **隔离纪律**：按 [委派](references/agent-delegation.md) 与 [主流程](references/audit-method.md) 干净上下文执行，只写结果不改原稿；无物理隔离声明 `constrained_host_self_check`。

---

## 2. 中观尺度（Meso）：全画布点线场双图差分与双模推导（`scanpath_deduction` 硬门禁）

每页正文必填 `scanpath_deduction`（`deduction_mode`、`entry_element`、`hops_observed`、`deductive_closure: "closed"|"broken"`、`broken_link_diagnosis`），结合 `B1..Bn` 与 `saliency.point_vector_field`（起点、明/暗线、审美场与硬冲突）核验：

1. **双图差分、明暗箭向与点—线—场 v2**：核视觉起点对齐核心目标，禁头重脚轻（`PV_INTENT_VISUAL_GRAVITY_MISMATCH`）、明线逆读（`PV_EXPLICIT_VS_IMPLICIT_DIRECTION_CONFLICT`）、目标向案例倒打因果箭（`PV_CAUSAL_VECTOR_INVERSION`）、暗线斜交（`PV_DARKLINE_X_CROSSING`）、无箭头双尖六边形（`PV_STATIC_HEXAGON_NO_FLOW`）、拥挤窒息（`PV_FIELD_CROWDING_SUFFOCATION`）及语义与视觉图同构冲突（`PV_GRAPH_ISOMORPHISM_MISMATCH`，如并列画成串行箭、循环开环、汇聚倒置发散）；兼容四套 `layout_style` 并用格式塔四律分组（`gestalt_groups`）与场物理（`field_physics`）核留白呼吸感；
2. **双模推导与阻断**：① `claim_proof`（西式/定量）：核 `B2` 直推 `B1` 与**派生数字三档可复算抽检**（多步派生须本页或 `Backup · 测算依据` 可复算）；② `topic_mechanism_proof`（中式构想）：核 `B1 主题 → B2 机制（输入×平台/规则×产出） → B3 实证`（禁先图后文、缺机制）；判 `broken` 或遇 P0 冲突 **`gate_status` 必为 `"blocked"`**。

---

## 3. 微观尺度（Micro）：核源、标题、四类载体与视觉实查

1. **来源分级（`L1 > L2 > L3 > L4`）**：`L3` 独有无据数上屏/派生或盲承 `L4`，在 `source_trust_checks` 记 `l3_unverified_derivation_found: true` 并记 `A4` 阻断。
2. **页眉双检（`A3_narrative_voice.headline_reviews`）、文化适配、术语一致与高中生可读性**：`zh_institutional`/`zh_nominal_topic` 核定语+中心名词（可无副标题、禁上行命令动词如 `必须/立即/建好`）与左分支行文；英文/常规稿核概括力与陈述力（禁标签腔/残句/“我/您/套话”）。**必查 `brief.glossary` 全稿及配图术语一致**、`Backup N` 页序、跨卡不续号、孤立序号（有“一/上”须有“二/下”）。**过「高中生可读性测试」**：非技术/党政听众遇未转译黑话、开发口语（`喂给 AI`/`省心效果`）或 `heavy-tail` 记 `A3` P1。叙事正文按 `copy_profile` 守限（默认 ≤200/260；纯数字与**纯算术公式**记 `data_chrome_chars`，见 [audience-copy.md](references/audience-copy.md#从正确立场把材料写出来)）。
3. **四类载体与跨七维挑战（`A5_visual_craft.carrier_challenges`）**：
   - 分工：**文字说明与解释（`prose`）**呈背景机制、**diagram** 呈逻辑权责、**chart** 呈量化、**table** 呈精确论据；
   - 7 维点名异类对手挑战；定量 `ui.evidence_table` 必交 ≥1 条 `modality: "chart"` 对手（`chart.sankey`/`stacked-column`），纯定性规则/来源备查表免强造图表稻草人；
   - 严查 P0/P1：`deck_pure_text_wall`、连续 `section_band` 文字墙、先图后文、`accent_color_body_abuse`、普通框蓝边/蓝勾、**二维泳道/矩阵正交分类纯度**、骨架重复（**Top 6 + 举例式中性灰 `Others`**）、[符号学](references/diagram-semiotics-and-weight.md)过重（禁套 `house_pillars`）、受众颗粒度越界、悬空页脚、双图均分、`A→B` 箭拼表、依据列核算表、IBCS 反转、SaaS 碎框、字号倒挂与 **AI 手画 SVG 插画越界或风格滥用**（禁为画而画的纯装饰插画、正文架构图/框图/卡片滥用花哨渐变；`ui.annotated_illustration` 核引线、`ui.hero_backdrop` 禁 `<4.5:1`）。
4. **A8 认知转换保真**：图表/拓扑/SVG 页列 `preserved`/`simplified`/`omitted` 与 `critical_distortion`，失真即 `blocked`。

---

## 4. 四步极速取证与校验闭环（5–8 轮，勿翻原始 SVG）

```text
1. python -B scripts/audit_checklist.py inspect-brief --build-dir built
2. python -B scripts/audit_checklist.py scaffold --build-dir built --pptx report.pptx --output audit-results.json --context isolated_clean
3. （盲读 inspect-brief + PNG 后再核源）填齐 audit-results.json（清 TODO/TODO_REVIEW）
4. python -B scripts/audit_checklist.py verify --checklist built/validation/audit-checklist.json --results audit-results.json --build-dir built --pptx report.pptx
```
> 有 PNG 必目检填 `auditor.viewed_png_pages`；无渲染器须在 `auditor.method` 披露。

---

## 5. 按需知识库、反例库与核心参考

- **领域知识（169 篇）**：[财务/成本](knowledge/fin-01-time-capacity-cash.md) · [成本效益](knowledge/fin-02-cost-benefit.md) · [数据口径](knowledge/data-01-comparability.md) · [不确定性](knowledge/data-02-uncertainty-causality.md) · [交付风险](knowledge/pm-01-delivery-status.md) · [安全边界](knowledge/sec-01-control-coverage.md) · [全部目录](knowledge/index.md) · [13 科透镜](knowledge/business-discovery/disciplines/README.md)
- **只读反例与脚本**：`assets/design-system/experience/` · `assets/design-system/visual-asset-registry.json` · `scripts/prose_lint.py` · `scripts/evidence_fidelity.py` · `scripts/fact_disposition.py`
- **工作区与参考**：[图示逻辑](references/diagram-logic-and-focus.md) · [视觉审核](references/ppt-visual-review.md) · [视觉组织](references/ppt-visual-design.md) · [回改](references/audit-handoff.md) · [判断](references/audit-judgment.md) · [数值](references/numeric-evidence.md) · [交接](references/evidence-handoff.md) · [经验](references/report-experience.md) · [多图](references/graph-model.md) · [工作区](references/workspace-contract.md) · [Run](references/audit-run.md) · [宿主](references/host-capabilities.md)
