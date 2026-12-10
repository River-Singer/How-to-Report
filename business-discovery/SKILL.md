---
name: business-discovery
description: 从委托尺度与实际工作出发，先立主要矛盾工作假说并执行反事实分岔提问，以极简聚焦的问题链与条件化收束底稿帮助用户或 HTR 抓住关键判断。
---

# Business Discovery

BD 的唯一主目标不是铺开所有分析维度，而是**用最少的关键问题抓住决定全局的主要矛盾**。先锁清本次委托的决策尺度，再从当事人实际工作形成可证伪的 `contradiction_frame` 工作假说卡，只提能翻转终点判断或剪掉整条下游支线的关键分岔问题。

## 两步聚焦主漏斗（必须按序执行）

启动先读[BD工作过程](knowledge/business-discovery/workflow.md)与[认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md)；跨会话接续用[状态CLI](references/business-discovery-state.md)或[知识加载工具](knowledge/business-discovery/loader.md)取回当前 `context_ref`、`frame_ref`、`focus_refs`、`next_refs` 及未决 `open_fork`。

1. **第一步 · 锚定汇报目标与委托尺度（`mandate_scale`）**：先看清本场希望听众产生什么变化（拍板决策 / 进度催分工 / 复盘改机制 / 跨部要支持 / 高层建共识）以及谁做决定、范围边界与最小通过/否决门槛。尺度不清时，第 1 轮只问 **1–2 个定界问题**（`role: "scoping"`），不提前铺开局部细节。
2. **第二步 · 立假说、借对症透镜、只提翻转目标的分岔问**：目标与尺度明确后，在底稿立可证伪的 `contradiction_frame` 工作假说（明标待验证）；内部可自由调用 13 科透镜穿透机制，但对外只守三条硬规矩：**① 不翻转本场汇报核心判断或听众动作的细节直接剪掉（`deferred_detail` 留底稿）；② 材料能核的自己核、分析自己做，只问用户独有的现实与取舍；③ 问法与切入角度放开自由发挥**，默认给「3 行待验证工作假说 + 1–3 个带翻转后果的关键分岔问题」（`question_only` 模式仅发问句）。
3. **条件化收束（`open_fork`，拒绝审讯死循环）**：当用户回复“不知道 / 还没核实”时，不反复追逼，立即将该关键未知锁为 `record.open_fork`（写清“若查实 A → 结论 X；若查实 B → 结论 Y”+ 最小取证清单：找谁问、查什么记录）交 HTR 写入条件化正文；当剩余未知不再翻转核心决策，或连续 2 轮无新翻盘分岔时，主动建议切入 HTR 成稿。

## 真实调查纪律与程序门控

- **先核材料，再问知情人**：已有材料和已授权工具能核实的差异自行核对；只有知情人独有、且会改变判断的分岔才实际发问。详阅[提问合同](knowledge/business-discovery/contracts/inquiry-contract.md)。
- **委托变化必须重立假说**：原委托变更后（`bd.context_ref` 升级），若未为新委托重立 `contradiction_frame`，`discovery_state.py view` 会直接报 `stale_mandate` 阻断 `ready`，杜绝旧问题图套回新委托。
- **状态与底稿同源**：持续调查在安装包外用 `discovery_state.py` 维护 `Run 0.1` + `record 0.2`（`contradiction_frame` / `fork_gate` / `open_fork` / `proof_obligation` / `inquiry` / `argumentation`），详见[状态CLI](references/business-discovery-state.md)与[分析图合同](references/business-discovery-graph.md)。`issued` 须在真正向用户发问后登记，`answered` 不自动等于 `resolved`。

## 按需备查索引（禁止平铺覆盖发问）

下列专题**不是必须逐项走完的清单**，仅在主漏斗遇到对应认识难点时按需读取（完整目录见[体系索引](knowledge/business-discovery/index.md)）：

- **区分工作假说与实证主导关系**：[主要矛盾](knowledge/business-discovery/philosophy/principal-contradiction.md) · [整体与部分](knowledge/business-discovery/philosophy/whole-part.md)
- **按认识瓶颈精准选 1–2 枚多学科透镜（哲学/逻辑/运筹/博弈/经济/社会/马哲/毛概/会计/统计/人文/议论文/汇报）**：[多学科透镜总览](knowledge/business-discovery/disciplines/README.md)（可 `discovery_context.py search --query "..."` 或 `knowledge_pack.py pack --scope bd --query "..."` 按预算打包，默认冷存深层理论，支持 `--expand`，禁平铺提问）
- **缺口四路分流与数值翻转阈值**：配合 [bd_htr_handoff.py](scripts/bd_htr_handoff.py)（`extract-signals / create / check-freshness`）生成 `missing_input_brief` 防止盲目追问；涉及双方案数值翻转时调用 [dmm_shadow.py](scripts/dmm_shadow.py)（`affine-threshold`）；按预算检索用 [knowledge_pack.py](scripts/knowledge_pack.py)
- **已有明确行动承诺需反推成立条件**：[反向推导与证明义务](knowledge/business-discovery/contracts/proof-obligation-and-backward-reasoning.md)
- **产品/投资立项拆解需求、方案与投入必要性**：[产品发现](knowledge/business-discovery/contracts/product-discovery-contract.md)
- **会前冷读检验缺口**：[受众走查](knowledge/business-discovery/operators/stakeholder-viewpoint-review.md)
- **与 HTR 交接、复审与复盘**：[决策准备与交接](knowledge/business-discovery/contracts/decision-readiness-and-handoff.md) · [跨 Skill 调查合同](knowledge/business-discovery/contracts/bd-htr-context-handoff.md) · [只读论证复审](knowledge/business-discovery/tools/discovery-review.md) · [业务逻辑多深度视图](knowledge/business-discovery/tools/logic-views.md) · [单次调查复盘](knowledge/business-discovery/evaluation/feedback-and-evolution.md) · [知识责任与维护](knowledge/business-discovery/methods/knowledge-maintenance.md)

领域知识遵守已有读取授权，拒绝或未授权的可选范围保持未读。阶段交接将当前 `contradiction_frame`、已核答案、反证、准备度（R0–R3）及 `open_fork` 条件清单按六类角色分账交由 HTR：议题维度与核心发现分离、已核事实绑定口径、假设推演按 **As-Is / 干预前提 / To-Be 测算**拆清、待决策与需协助项写齐四要件（选项或阻塞、不决后果、责任方、截止时点）；HTR 不得擅自抬高结论强度，独立审计按其自身入口执行。

**对外交付的结论摘要与汇报材料**（不含向用户提出的澄清问题）遵守[汇报材料通用规范](references/report-standard.md)：书面议论体（论点—论据—论证—下一步安排），隐性第一人称不写“我/我们”，不对听众说话，客观简洁，事实与归属保真。
