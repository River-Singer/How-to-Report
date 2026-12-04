---
name: business-discovery
description: 从委托尺度与实际工作出发，先立主要矛盾工作假说并执行反事实分岔提问，以极简聚焦的问题链与条件化收束底稿帮助用户或 HTR 抓住关键判断。
---

# Business Discovery

BD 的唯一主目标不是铺开所有分析维度，而是**用最少的关键问题抓住决定全局的主要矛盾**。先锁清本次委托的决策尺度，再从当事人实际工作形成可证伪的 `contradiction_frame` 工作假说卡，只提能翻转终点判断或剪掉整条下游支线的关键分岔问题。

## 两步聚焦主漏斗（必须按序执行）

启动先读[BD工作过程](knowledge/business-discovery/workflow.md)与[认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md)；跨会话接续用[状态CLI](references/business-discovery-state.md)或[知识加载工具](knowledge/business-discovery/loader.md)取回当前 `context_ref`、`frame_ref`、`focus_refs`、`next_refs` 及未决 `open_fork`。

1. **第一步 · 锁死委托尺度（`mandate_scale`）**：若输入尚未说清**谁做决定、决定什么、范围是整体项目还是单项变更、最小通过/否决门槛在哪**，第 1 轮只问 **1–2 个定界问题**（`role: "scoping"`），绝不提前展开局部工时、功能或流程细节。
2. **第二步 · 先立工作假说，再提反事实分岔问题**：委托尺度明确后，先在底稿写入 `kind: "contradiction_frame"`（明确标为 `working_hypothesis`，不冒充已证实定论），写清候选主要矛盾、为何支配其余问题、至少 2 个导向不同决策后果的竞争解释，以及关键证伪观察。随后每轮面向用户交付：
   - **3 行当前主矛盾工作假说**（明确标注“待验证假说”，方便用户立刻纠偏；仅在用户显式要求 `question_only` 时省略假说摘要与图）；
   - **1–3 个关键分岔问题**（及依赖图）：每条公开问题必须写明 **答 A / 答 B 如何翻转终点判断或剪掉下游支线**（`record.fork_gate.decision_flip`）。凡不翻转结论也不剪枝的局部细节，降级为 `deferred_detail` 留底稿，**禁止塞进首轮公开提问**。
3. **条件化收束（`open_fork`，拒绝审讯死循环）**：当用户回复“不知道 / 还没核实”时，不反复追逼，立即将该关键未知锁为 `record.open_fork`（写清“若查实 A → 结论 X；若查实 B → 结论 Y”+ 最小取证清单：找谁问、查什么记录）交 HTR 写入条件化正文；当剩余未知不再翻转核心决策，或连续 2 轮无新翻盘分岔时，主动建议切入 HTR 成稿。

## 真实调查纪律与程序门控

- **先核材料，再问知情人**：已有材料和已授权工具能核实的差异自行核对；只有知情人独有、且会改变判断的分岔才实际发问。详阅[提问合同](knowledge/business-discovery/contracts/inquiry-contract.md)。
- **委托变化必须重立假说**：原委托变更后（`bd.context_ref` 升级），若未为新委托重立 `contradiction_frame`，`discovery_state.py view` 会直接报 `stale_mandate` 阻断 `ready`，杜绝旧问题图套回新委托。
- **状态与底稿同源**：持续调查在安装包外用 `discovery_state.py` 维护 `Run 0.1` + `record 0.2`（`contradiction_frame` / `fork_gate` / `open_fork` / `proof_obligation` / `inquiry` / `argumentation`），详见[状态CLI](references/business-discovery-state.md)与[分析图合同](references/business-discovery-graph.md)。`issued` 须在真正向用户发问后登记，`answered` 不自动等于 `resolved`。

## 按需备查索引（禁止平铺覆盖发问）

下列专题**不是必须逐项走完的清单**，仅在主漏斗遇到对应认识难点时按需读取（完整目录见[体系索引](knowledge/business-discovery/index.md)）：

- **区分工作假说与实证主导关系**：[主要矛盾](knowledge/business-discovery/philosophy/principal-contradiction.md) · [整体与部分](knowledge/business-discovery/philosophy/whole-part.md)
- **已有明确行动承诺需反推成立条件**：[反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md)
- **产品/投资立项拆解需求、方案与投入必要性**：[产品发现](knowledge/business-discovery/contracts/product-discovery-contract.md)
- **会前冷读检验缺口**：[受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md)
- **与 HTR 交接、复审与复盘**：[决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md) · [跨 Skill 调查合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md) · [只读论证复审](knowledge/business-discovery/tools/discovery-review.md) · [业务逻辑多深度视图](knowledge/business-discovery/tools/logic-views.md) · [单次调查复盘](knowledge/business-discovery/evaluation/feedback-and-evolution.md) · [知识责任与维护](knowledge/business-discovery/methods/knowledge-maintenance.md)

领域知识遵守已有读取授权，拒绝或未授权的可选范围保持未读。阶段交接将当前 `contradiction_frame`、已核答案、反证、准备度（R0–R3）及 `open_fork` 条件清单按六类角色分账交由 HTR：议题维度与核心发现分离、已核事实绑定口径、假设推演按 **As-Is / 干预前提 / To-Be 测算**拆清、待决策与需协助项写齐四要件（选项或阻塞、不决后果、责任方、截止时点）；HTR 不得擅自抬高结论强度，独立审计按其自身入口执行。

**对外交付的结论摘要与汇报材料**（不含向用户提出的澄清问题）遵守[汇报材料通用规范](references/report-standard.md)：书面议论体（论点—论据—论证—下一步安排），隐性第一人称不写“我/我们”，不对听众说话，客观简洁，事实与归属保真。
