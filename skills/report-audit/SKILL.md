---
name: report-audit
description: 审 PPT、独立审查汇报材料/汇报方案、盲读挑毛病、核查事实口径或交付前验收时使用。独立核对目标回答、页内阅读路径推导闭合、事实与遗漏、模板与数据可视化、视觉排版与修复建议，可直接接收外来文档。
---

# Report Audit（三尺度辩证审计）

> **核心原则**：按 **宏观（全稿故事线与目标）→ 中观（页内阅读路径推导闭合 `scanpath_deduction`）→ 微观（事实口径、载体与视觉实查）** 三尺度独立审阅；只判证据，不猜意图，不放水。规范见 [汇报材料通用规范](references/report-standard.md) 与 [听众任务与表示选择](references/ppt-data-display.md)。

---

## 1. 宏观尺度（Macro）：真盲读反推故事线、目标匹配与减页挑战

1. **第一阶段真盲读严禁接收作者《汇报方案.md》或作者说明**！仅凭 PPTX、PNG 与 `inspect-brief` 填 `blind_first_read_reconstruction`（`without_proposal_doc: true`、逐页复述、反推目标与黑话）；第二阶段再核 `L1 > L2 > L3 > L4` 原材。
2. **六维业务发现与咨询建言审计（[六维原理](references/bd-first-principles-axes.md) · [咨询建言五维方法论](references/advisory-consulting-methodology.md)）**：① **$e_1$ 场域**：非决策型汇报严禁强加伪决策页，上游立项会不以采购/执行细则喧宾夺主；② **$e_2$ 序位**：缺共享背景却跳过来路/体量/反事实直奔价格记 P1；③ **$e_4$ 认识独立性红线**：委托方需求擅用利益冲突源（单一投标报价人天）作依据记 P1；④ **咨询建言五轴**：`advisory` 汇报严查外部同行自引本企、有 WHAT 无 HOW、技术黑话未平实转译、AI 假图充当一手图证、违背并列平权同色律（平权组无依据单挑少数涂蓝；显式多彩全员各异色除外）与 `cardRadius` 几何分裂；⑤ 重大反证（`Coverage^-`）同屏披露。
3. **减页挑战与企业母版顺序**：必问“能否少一页且核心判断无损？”（[全稿减页](references/ppt-visual-review.md#全稿减页挑战)）；三页企业母版必核 **`封面 → 正文 → 封底(closing) → 备查(backup)`**，缺错记 P1。
4. **隔离纪律**：按 [真实委派契约](references/agent-delegation.md) 与 [独立审计主工作流](references/audit-method.md) 由干净上下文独立执行，只写结果不改原稿；无物理隔离时声明 `constrained_host_self_check`。

---

## 2. 中观尺度（Meso）：页内阅读路径推导闭合（`scanpath_deduction` 硬门禁）

仅看全局或单块都会漏致命伤！每页正文必填 `scanpath_deduction`（`entry_element`、`hops_observed`、`deductive_closure: "closed"|"broken"`、`broken_link_diagnosis`）：

1. **顺阅读重力逐跳推导**：中文默认 **左上 → 右上 → 左下 → 右下**（英文沿主焦点→右/下），或沿 `κ-Curve`、放射中心、漏斗追踪 `Hop 1 → Hop 2 → Hop 3`；
2. **检验推导闭合**：
   - `Hop 1`（顶行结论/KPI）抛出主张后，检验 `Hop 2`（次行/右侧图表与表格）**仅凭画面**能否直接推导出 `Hop 1`（缺差额、流向或折算即属**逻辑断裂**）；
   - **派生数字三档可复算抽检**：原表直读核来源、一步除法核页脚简式；凡**多步派生、含抵减净额或跨单位折算**大数，须本页闭合或索引至 `Backup · 测算依据` 可复算，否则判 **`deductive_closure: "broken"`**；
3. **断裂必阻断**：推导断裂或数字拼盘判 `deductive_closure: "broken"`，填 `broken_link_diagnosis` 并记未决 P0/P1，**`gate_status` 必判 `"blocked"`**（`verify` 拒放行）。
4. **显著性复核（`saliency_gate.py`）**：核 `focal_dominance_ratio`、`micro_card_count`、`bottom_void_ratio` 与 `predicted_scanpath`。

---

## 3. 微观尺度（Micro）：核源、标题、四类载体与视觉实查

1. **来源可信度核查（`L1 > L2 > L3 > L4`）**：区分 `L1` 导表/合同、`L2` 定稿、`L3` AI 转写纪要、`L4` 旧草稿。`L3` 独有无据数上屏/派生或盲承 `L4`，在 `source_trust_checks` 记 `l3_unverified_derivation_found: true` 并记 `A4` 阻断。
2. **页眉概括与陈述力（`A3_narrative_voice.headline_reviews`）**：3 秒核概括力（提炼判断、不复读 KPI）与陈述力（自然书面句，禁看板标签、残句、黑话与“我/我们/请您/套话”）；弱标题判 `rewrite` + `A3` P1。叙事正文红线（主片 ≤200 字 / Backup ≤260 字；纯数字与纯算术公式计入 `data_chrome_chars`，见 [audience-copy.md](references/audience-copy.md#从正确立场把材料写出来)）。
3. **四类载体与跨七维反事实挑战（`A5_visual_craft.carrier_challenges`）**：
   - 分工：**文字说明与解释（`prose`）**呈背景原理、**diagram** 呈逻辑权责、**chart** 呈量化分析、**table** 呈精确论据；
   - 从 7 维（`prose/diagram/table/chart/custom_svg/icon_micro/illustration`）点名异类最强对手挑战；**凡含 `ui.evidence_table`（含 Backup），必交 ≥1 条 `modality: "chart"` 对手正面对决（如 `chart.sankey` / `chart.stacked-column`）**；
   - 严查 P0/P1 视觉缺陷：`deck_pure_text_wall`、`accent_color_body_abuse`、**二维泳道/矩阵正交分类纯度**、**骨架重复与柱图路径依赖**（占比 `≤6` 类用 `doughnut/treemap`；多类取 **Top 6 + 举例式中性灰 `Others`**）、**五维符号学过重/套盒肥胖**（[图示符号学](references/diagram-semiotics-and-weight.md)：常规清单禁套 `house_pillars`，顶条用轻透线段+圆点 `interval_timeline`）、**受众颗粒度越界**、悬空页脚、双图均分、`A→B` 箭拼表、依据列核算表、IBCS 反转、SaaS 碎框、字号倒挂与中英照搬。
   - **AI 手画 SVG 插画越界或风格滥用核查**：拦截为画而画的纯装饰插画、正文架构图/框图/卡片滥用花哨渐变、`ui.annotated_illustration` 挤字及 `ui.hero_backdrop` 对比度 `<4.5:1`。
4. **A8 认知转换保真**：触发 `A8` 的图表/拓扑/SVG 页须列 `preserved`/`simplified`/`omitted` 与 `critical_distortion`，失真即 `blocked`。

---

## 4. 四步极速取证与校验闭环（5–8 轮完成，勿翻读 30 KB 原始 SVG）

```text
1. python -B scripts/audit_checklist.py inspect-brief --build-dir built
2. python -B scripts/audit_checklist.py scaffold --build-dir built --pptx report.pptx --output audit-results.json --context isolated_clean
3. （盲读 inspect-brief + PNG 后再读 inputs/ 核源）编辑写入完整 audit-results.json（清空全部 TODO/TODO_REVIEW，填齐 blind_first_read_reconstruction、scanpath_deduction、source_trust_checks、A1–A5 + A8）
4. python -B scripts/audit_checklist.py verify --checklist built/validation/audit-checklist.json --results audit-results.json --build-dir built --pptx report.pptx
```

> 宿主有 PNG（`validation/previews/*.png`）须逐页目检并登记 `auditor.viewed_png_pages`；无渲染器时在 `auditor.method` 如实披露仅核了 `inspect-brief` 坐标与文本。

---

## 5. 按需知识库、反例库与核心参考

- **领域核查知识（169 篇）**：[财务/成本](knowledge/fin-01-time-capacity-cash.md) · [成本效益](knowledge/fin-02-cost-benefit.md) · [数据口径与因果](knowledge/data-01-comparability.md) · [不确定性](knowledge/data-02-uncertainty-causality.md) · [交付排期风险](knowledge/pm-01-delivery-status.md) · [安全与边界](knowledge/sec-01-control-coverage.md) · [全部目录](knowledge/index.md) · [13 科透镜](knowledge/business-discovery/disciplines/README.md)
- **只读视觉反例与取证脚本**：`assets/design-system/experience/` · `assets/design-system/visual-asset-registry.json` · `scripts/prose_lint.py` · `scripts/evidence_fidelity.py` · `scripts/fact_disposition.py`
- **工作区与参考**：[图示逻辑](references/diagram-logic-and-focus.md) · [视觉审核](references/ppt-visual-review.md) · [视觉组织](references/ppt-visual-design.md) · [回改](references/audit-handoff.md) · [判断](references/audit-judgment.md) · [数值](references/numeric-evidence.md) · [交接](references/evidence-handoff.md) · [经验](references/report-experience.md) · [多图](references/graph-model.md) · [工作区](references/workspace-contract.md) · [Run](references/audit-run.md) · [宿主](references/host-capabilities.md)
