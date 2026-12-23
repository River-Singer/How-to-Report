---
name: report-audit
description: 当用户需要审 PPT、独立审查汇报材料/汇报方案、盲读挑毛病、核查事实口径或做交付前验收时使用。独立核对是否回答本次问题、页内阅读路径推导闭合、事实推理与遗漏、模板适配与数据可视化、视觉排版与修复建议，交付可定位的审计结果，可直接接收外来文档。
---

# Report Audit（三尺度辩证审计）

> **核心原则**：按 **宏观（全稿故事线与目标） → 中观（页内阅读路径推导闭合 `scanpath_deduction`） → 微观（事实口径、载体与视觉实查）** 三尺度独立审阅；只判证据，不猜作者意图，不放水。判定规范以 [汇报材料通用规范](references/report-standard.md) 与 [听众任务与表示选择](references/ppt-data-display.md) 为准。

---

## 1. 宏观尺度（Macro）：真盲读反推故事线、目标匹配与减页挑战

1. **第一阶段真盲读严禁接收作者《汇报方案.md》或创作说明**！仅凭交付 PPTX、渲染 PNG 与 `inspect-brief`，独立填写 `blind_first_read_reconstruction`（`without_proposal_doc: true`、逐页复述故事线、反推汇报类型与目标、列出不明黑话或逻辑断点）；第二阶段再核对 `L1 > L2 > L3 > L4` 原始材料。
2. **反泛决策化**：**非决策型汇报严禁强加**“逼领导拍板”的伪决策页；仅当属审批/要资源会时核查四要件（选项/建议、不决影响、责任方、截止时点）。重大反证与风险边界（`Coverage^-`）须同屏披露；反方拆驳留在备注，不要求印在画面上。
3. **全稿减页挑战**：每次成稿/定稿审计必问“能否少一页且核心判断无损？”，沿 [全稿减页挑战](references/ppt-visual-review.md#全稿减页挑战) 核查冗余分隔页或低密度凑页。
4. **隔离纪律**：按 [真实委派契约](references/agent-delegation.md) 与 [独立审计主工作流](references/audit-method.md) 由干净上下文独立执行，审计者只写审计结果、不改原稿；无物理隔离时声明 `constrained_host_self_check`。

---

## 2. 中观尺度（Meso）：页内阅读路径推导闭合（`scanpath_deduction` 硬门禁）

仅看“全稿大逻辑”或只看“单块有没有画坏”都会漏掉致命硬伤！对每页正文必须填写 `scanpath_deduction`（`entry_element`、`hops_observed`、`deductive_closure: "closed"|"broken"`、`broken_link_diagnosis`）：

1. **顺真实阅读重力逐跳推导**：中文默认遵循 **左上 → 右上 → 左下 → 右下**（右上高于左下；英文沿主焦点→右/下展开），或沿画面刻意构造的视觉导流（`κ-Curve` 曲线、放射中心、汇聚漏斗）追踪 `Hop 1 → Hop 2 → Hop 3`；
2. **检验推导闭合（核心判据）**：
   - 当 `Hop 1`（如顶行结论/KPI 卡片，例：“单账号年省 900 元 / 折合 1,562 点”）抛出主张后，听众自然追问“怎么算出来的 / 凭什么成立？”；
   - 紧接着检查 `Hop 2`（次行/右侧图表与表格）**仅凭已有画面信息**能否直接推导出 `Hop 1` 结论（例如若次行只画了两期总年费柱图与两条单价上涨折线，既不展示 `1,680 - 780 = 900` 也不展示席位流向或单点折算，则 `Hop 1` 与 `Hop 2` 之间存在**无法推导的逻辑断裂**！）；
3. **断裂必阻断**：凡任一页存在推导断裂或拼盘数字彼此无关，必须判 **`deductive_closure: "broken"`**，在 `broken_link_diagnosis` 写明断裂处，并在 `objectives` 计入未决 P0/P1 finding，**`gate_status` 必须判 `"blocked"`**（`verify` 硬门禁拒绝放行 `pass`/`conditional`）。
4. **结合 `inspect-brief` 视觉显著性复核（`saliency_gate.py`）**：核查 `focal_dominance_ratio`、`micro_card_count`、`bottom_void_ratio` 与 `predicted_scanpath`，防重心失衡或视线倒置。

---

## 3. 微观尺度（Micro）：核源、标题、四类载体与视觉实查

1. **来源可信度硬核查（`L1 > L2 > L3 > L4`）**：区分 `L1` 权威导表/合同、`L2` 人工定稿、`L3` AI 转写纪要（ASR）与 `L4` 旧草稿。凡 `L3` 独有且 `L1` 无据的关键数被直接上屏或派生，或盲目继承 `L4` 旧框架，在 `source_trust_checks` 记 `l3_unverified_derivation_found: true` 并记 `A4` P0/P1 阻断。
2. **页眉概括力与陈述力（`A3_narrative_voice.headline_reviews`）**：站在台下听众 3 秒视角逐页核查概括能力（提炼业务判断、不复读 KPI/目录名）与陈述能力（自然完整书面陈述，禁看板标签、电报残句、未解释黑话与“我/我们/请您/空壳套话”）。弱标题必判 `rewrite` + 示范改写 + `A3` P1 finding。叙事正文红线（主片 ≤200 字 / Backup ≤260 字；图表刻度与表格纯数字已分账计入 `data_chrome_chars`，详见 [audience-copy.md](references/audience-copy.md#从正确立场把材料写出来)）。
3. **四类载体分工与跨七维反事实挑战（`A5_visual_craft.carrier_challenges`）**：
   - 按四类一等载体审查：**文字说明与解释（`prose`）**呈背景矛盾与机制原理、**图示（`diagram`）**呈思路逻辑权责、**图表（`chart`）**呈量化分析、**表格（`table`）**呈精确论据；
   - 从 7 维（`prose / diagram / table / chart / custom_svg / icon_micro / illustration`）至少点名 1 个异类最强对手挑战；**凡含 `ui.evidence_table`（即使在 Backup 页或同页已有另一张图），必须提交至少 1 条 `modality: "chart"` 对手正面对决（如 `chart.sankey` / `chart.stacked-column`），禁拿稻草人绕开**；
   - 严查高频 P0/P1 视觉缺陷：整套纯文字墙（`deck_pure_text_wall`）、正文误涂强调蓝（`accent_color_body_abuse`）、半屏悬空页脚、双图 50/50 均分或 ≥3 拓扑、**二维泳道/矩阵正交分类纯度**违规、**AI 手画 SVG 插画越界或风格滥用**（禁为画而画的纯装饰插画、禁正文架构图/框图/卡片滥用花哨渐变；`ui.annotated_illustration` / `ui.hero_backdrop` 对比度 `<4.5:1` 必拦截）、多周期 `A→B` 箭拼表或在数值列混填文字、背景页硬套依据列核算表、IBCS 降本色义反转（未设 `favorable_direction: "lower"`）、HTML/SaaS 嵌套碎框、正文退回 18pt 或副标题字号倒挂、桑基图/窄槽标签内压成坨、中英文机械 1:1 照搬。
4. **A8 认知转换保真**：对触发 `A8` 的图表/拓扑/SVG 页，逐页列出 `preserved` / `simplified` / `omitted`、边关系升级核查与 `critical_distortion`（bool），存在关键失真即判 `blocked`。

---

## 4. 四步极速取证与校验闭环（5–8 轮完成，勿翻读 30 KB 原始 SVG）

```text
1. python -B scripts/audit_checklist.py inspect-brief --build-dir built
2. python -B scripts/audit_checklist.py scaffold --build-dir built --pptx report.pptx --output audit-results.json --context isolated_clean
3. （盲读 inspect-brief + PNG 后再读 inputs/ 核源）编辑写入完整 audit-results.json（清空全部 TODO/TODO_REVIEW，填齐 blind_first_read_reconstruction、scanpath_deduction、source_trust_checks、A1–A5 + A8）
4. python -B scripts/audit_checklist.py verify --checklist built/validation/audit-checklist.json --results audit-results.json --build-dir built --pptx report.pptx
```

> 若宿主环境具备渲染 PNG（`validation/previews/*.png`），须逐页查看 PNG 并在 `auditor.viewed_png_pages` 登记；无图形渲染器时须在 `auditor.method` 如实披露仅核验了 `inspect-brief` 空间框坐标与文本，未作实机像素目检。

---

## 5. 按需知识库、反例库与核心参考

- **领域核查知识（169 篇）**：[财务/成本](knowledge/fin-01-time-capacity-cash.md) · [成本效益](knowledge/fin-02-cost-benefit.md) · [数据口径与因果](knowledge/data-01-comparability.md) · [不确定性](knowledge/data-02-uncertainty-causality.md) · [交付排期风险](knowledge/pm-01-delivery-status.md) · [安全与边界](knowledge/sec-01-control-coverage.md) · [全部目录](knowledge/index.md) · [13 科透镜](knowledge/business-discovery/disciplines/README.md)
- **只读视觉反例与取证脚本**：`assets/design-system/experience/` · `assets/design-system/visual-asset-registry.json` · `scripts/prose_lint.py` · `scripts/evidence_fidelity.py` · `scripts/fact_disposition.py`
- **工作区与方法参考**：[主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [视觉与数据审核](references/ppt-visual-review.md) · [视觉组织方法](references/ppt-visual-design.md) · [审查计划与回改](references/audit-handoff.md) · [审计判断与反证](references/audit-judgment.md) · [数值证据](references/numeric-evidence.md) · [最小证据交接](references/evidence-handoff.md) · [私有经验](references/report-experience.md) · [多图模型](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [审计Run](references/audit-run.md) · [宿主边界](references/host-capabilities.md)
