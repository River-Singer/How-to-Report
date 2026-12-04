# BD怎样开始、展开与收敛

本页是开展业务发现的工作入口，与[认识质量合同](contracts/cognitive-quality-contract.md)共同规定启动和交付责任。[体系索引](index.md)组织理论和概念，[方法专题](#认识活动的输入与产出)说明具体怎样研究；[workflow.json](workflow.json)提供同一工作过程的机器可读目录。JSON中的活动ID用于寻址，不是Run状态枚举，也不是自动调度图。

BD要形成对具体业务有根据的认识：事情如何发生、问题怎样形成、改变需要什么条件、不同选择由谁承担何种后果。用户提出的方案、指标或痛点是认识起点；分析应使其中尚未说清的对象和关系变得可研究。允许形成新的问题、机会或有条件的行动判断，也允许得到范围明确的未知。

## 启动：两步聚焦主漏斗（唯一主路径）

不要在材料不足时平铺展开 10 多种分析维度。BD 严格按以下唯一主漏斗收敛提问：

1. **锁死委托尺度（`mandate_scale`）**：从用户原话确认**决策人、决策问题、范围边界（整体项目 vs 单项变更）与通过/否决门槛**。若尺度不清，第 1 轮只问 **1–2 个定界问题**（`role: "scoping"`），暂不展开工时、流程或功能细节。
2. **还原现实活动**：读材料中实际发生的一段工作（谁在何条件下卡在哪一步），把当事人提出的“办法/方案”剥离回真实困难。
3. **先立主要矛盾工作假说卡（`contradiction_frame`）**：尺度明确后，在底稿建立 `kind: "contradiction_frame"`（明标 `epistemic_status: "working_hypothesis"`，不把假说当定论），写清候选主要矛盾、为何支配其余问题、至少 2 个导向**不同决策后果**的竞争解释，及关键证伪观察。并在 `bd.frame_ref` 绑定该精确版本。
4. **反事实剪枝选 1–3 问（`fork_gate`）**：每条公开问句必须通过剪枝检验——写出 `decision_flip`（答 A / 答 B 如何翻转终点判断或剪掉整条下游支线）并指向竞争解释分岔；终点问句（`role: "terminal"`）须绑定当前 `mandate_scale.decision_question`。不翻转结论也不剪枝的细节标为 `deferred_detail` 留底稿，**禁入首轮公开问题**。默认每轮交付**「3 行主矛盾工作假说（待验证）+ 1–3 个关键分岔问题（含答 A/B 翻转说明与依赖图）」**；仅在显式 `question_only` 模式省略假说摘要与图。
5. **条件化收束（`open_fork`）**：用户对核心分岔答“不知道 / 尚未核实”时，禁止反复追逼，立即登记 `record.open_fork`（若查实 A/B 各导向何种结论 + 找谁查什么的最小取证清单）交 HTR 写入条件化正文；当剩余未知不再翻转决策或连续 2 轮无新翻盘分岔时，主动建议切入 HTR 成稿。

已有 Run 时用[状态 CLI](../../references/business-discovery-state.md) 的 inspect 或[知识加载工具](loader.md)取回 `context_ref`、`frame_ref`、`focus_refs`、`next_refs` 与未决 `open_fork`。委托变更（`context_ref` 升级）后须为新委托重立 `contradiction_frame`，否则 `view` 返回 `stale_mandate` 阻断 `ready`。持续调查在安装包外 `init`（`--context` 或 `--context-file`）；涉及明确行动承诺时按[反向推导](contracts/proof-obligation-and-backward-reasoning.md)核对成立条件，调查发问按[调查合同](contracts/inquiry-contract.md)执行。

## 按需备查的认识活动索引（禁止平铺覆盖发问）

下表与各专题**不是必须逐项走完的清单**，仅在上方主漏斗遇到对应瓶颈时按需选用：

| 活动 | 适用时机与产出 | 专题入口 |
|---|---|---|
| 对象与问题形成 | 需辨析概念边界或从承诺反推证明义务 | [问题形成](methods/problem-formation.md) · [产品发现](contracts/product-discovery-contract.md) |
| 受众视角走查 | 需冷读核查仅凭材料能否作出本场决定 | [受众视角走查](operators/stakeholder-viewpoint-review.md) |
| 分析、比较与论证 | 需拆解机制、比较口径或检视推导根据与反证 | [分析与综合](methods/analysis-synthesis.md) · [比较](methods/comparison.md) · [证据与论证](methods/evidence-argument.md) · [论证专题](argumentation/toulmin-walton-pragma-dialectics.md) · [主张与推导](contracts/claim-evidence-reasoning.md) |
| 调查取证与领域方法 | 需设计知情来源或调用专业领域推理 | [组织调查](methods/inquiry-design.md) · [领域推理](methods/domain-reasoning.md) · [认识操作卡](operators/README.md) |
| 实践复核与跨 Skill 交接 | 需复审答复、评估反证影响或交接给 HTR | [实践与复核](methods/practice-review.md) · [BD 与 HTR 交接](contracts/bd-htr-context-handoff.md) |

## 从工作过程形成当前分析路线

向 HTR 交接同一业务判断时，可从已有 Run 选取过程、决策或论证模型，让不同读者分别查看主干、推导和依据。[同一业务逻辑的三种读法](tools/logic-views.md)

调查可以从一次交接、两份不一致的记录或一位被遗漏的经办人起步。不同岗位可能都说得对，却各自只看到事情的一段。沿实际分工查到各自能做什么、由谁承接后果，将初步解释放回现场与原记录对照，让知情人有机会指出遗漏。尚未取得的更正保留为待查，模型模拟的答复留作假设。[群众路线的认识方法](epistemology/mass-line.md)

把一个局部列为重点，须能说明它怎样牵动当前所研究的整体，以及哪些条件会切断这种作用。选下一问时必须回到当前 `contradiction_frame`：优先问能区分竞争解释、答 A/B 会翻转终点判断或剪掉整条下游支线的分岔；只有证实需要该支线后，才展开局部细节。[整体与部分](philosophy/whole-part.md) · [主要矛盾](philosophy/principal-contradiction.md)

把已辨明的认识依赖画成图。每条箭头都应说得清，上游回答改变哪一项下游判断的前提？这与调查的时间顺序、业务因果和汇报顺序各有区别。独立议题可以有各自的终点。初稿允许分支和回返，新证据也可以使原来设想的汇合失去理由。马克思写道：“在形式上，叙述方法必须与研究方法不同。”[《资本论》第一卷第二版跋](https://www.marxists.org/chinese/marx-engels/23/002.htm)

例如，总部正在讨论门店系统上线后能否调整排班。可以这样呈现本次问题之间的依赖：

```mermaid
flowchart TD
  A["上线前后哪些门店和月份在订单量、异常单占比与峰值负荷上可比？"]
  B["把补录、异常处理和月底对账人员都计入，两期每百单的总工时怎样变化？"]
  C["现有班次如何覆盖高峰，哪些时段的用工能随订单处理量调整？"]
  D["计入跨岗位工时和高峰值守要求后，哪些班次有依据调整？"]
  A --> B
  A --> C
  B --> D
  C --> D
```

B 和 C 可以并行。即便 B 显示总工时下降，C 若发现高峰值守人数刚好够用，D 的结论仍受值守条件限制。换成同一批门店向客户解释高峰等待，客流和班次资料仍可用，值得追的却可能是排队开始和结束的时点、等待发生在哪段交接。节余工时能否兑现这时可以放下。

持续分析形成局部路线后就向用户呈现；重要认识变化和阶段交付时更新问题及其连线。问题的依据、方法、实际所得、未知和修订理由保存在同源底稿。用户要求 `question_only` 时给出本轮问题文字，恢复默认展示后再呈图。没有渲染条件可展示可读的图源码。

## 一份JSON state承载认识与变化

采用现有Run0.1及可选record0.1/0.2，不建立第二份认知事实库。record0.2补充证明义务、调查和论证元数据，原有精确引用和版本不变。完整字段与检查约束见[状态](../../references/business-discovery-state.md)和[分析图](../../references/business-discovery-graph.md)。

| 认识内容 | 当前实际存储位置 |
|---|---|
| 本次对象、目的和边界 | context节点text/record.scope；bd.context_ref指向精确版本 |
| 主矛盾工作假说卡 | `kind=contradiction_frame` 节点及 `record.contradiction_frame`（`mandate_scale`/`competing_explanations`/`context_ref`）；`bd.frame_ref` 指向精确版本 |
| 资料与实际业务材料 | Run.sources；本地文件由提交工具按原字节快照 |
| 观察、解释、主张、未决调查 | semantic.nodes中的finding/hypothesis/claim/obligation/unknown等开放kind |
| 用户分析路线与反事实门控 | `kind=analysis_step`（完整问句）+ `record.fork_gate`（`role`/`frame_ref`/`targets_explanation_split`/`decision_flip`/`binds_decision_question`）；`deferred_detail` 仅留底稿不入公开路线 |
| 条件化收束（未知止损） | `kind=unknown` 或 `obligation` 上的 `record.open_fork`（`frame_ref`/`branches`/`minimal_evidence_checklist`/`status`） |
| 环节目的、方法、所得和修订 | record.purpose/method/reason/scope/outcome/revision_reason |
| 实质依据、条件和异议 | uses及record.input_refs/condition_refs/counter_refs，均为精确引用 |
| 共同前提与结论 | 论证节点的record.premises、record.conclusion_ref、record.warrant；结论uses该论证 |
| 待证明责任、真实提问、论证模式 | record0.2的proof_obligation/inquiry（可选 `targets_explanation_split`/`decision_flip`）/argumentation；依据仍沿uses及精确引用 |
| 当前准备程度及限制 | context的record.outcome记录R0–R3及理由，record.scope说明范围；uses关联所评主张和义务 |
| 当前关注和下一项义务 | bd.frame_ref、bd.focus_refs、bd.next_refs；next指向obligation，不能直接放方法ID |
| 一次公开认识修订 | 追加节点revision，bd.change记录原因及本次changed_refs；工具发布新checkpoint并输出 `focus_review` |

catalog ID属于方法知识的寻址，不能当作Run里已经登记的Source或semantic引用。需要把具体理论/方法版本作为正式依据时，先登记实际文件来源并保留用途；一条哲学来源支持研究方法，不自动证明某企业的业务结论。source locator也不证明已读取或已核验。底稿保存可审查的依据、方法选择理由及认识变化，不要求公开模型内部逐步思考；结构合法也不能证明提问实际发生、证据为真或义务已解决。

查一个问题是针对哪次委托提出的，可在其 `uses` 里直接引用所依据的 context 版本。运行 `python scripts/discovery_state.py view RUN`，对照回执的 `mandate_review` 与底稿中的委托和已发表问句，再回到用户原话辨别是否贴题。未直接记录委托版本的问题仍可取用，其用途需按来源复核。[问题图与委托对照](../../references/business-discovery-graph.md)

提交前对旧输入版本查影响，结合语义审查决定要修订的对象。保留仍成立的分支；改变当前步骤引用时显式更新相应路线边。恢复时按需重读原始来源和限制。

## 贯穿各环节的复核与阶段结束

把新材料与旧判断成立的条件对照。现实条件已经改变、今天才发现当时另有事实、委托人改变本场用途，是三种不同的修订理由。沿受影响的前提回看问题、连线和 HTR 采用的判断，说明哪句话可以保留、需要缩窄或应当撤回，留下证据及理由。尚无后续行动或实际结果时，分别记下目前所知及哪种观察能进一步检验它。[实践与认识](epistemology/practice-knowledge.md)

收束时从各条重要路线的终点回读原委托：答完这一问，汇报人对听众能多说明什么，哪项判断仍缺依据？已足以说明本次事项的分支可以停止；竞争解释仍会改变本场结论时，保留区别它们所需的证据与相应条件。探索也可以交付一个新发现且值得调查的问题。阶段所得和适用范围按[准备程度与交接合同](contracts/decision-readiness-and-handoff.md)记入底稿（R0–R3）。这些等级表达有依据的准备程度。

BD 向 HTR 提交同一组专业问题和可追溯的底稿定位，并按[准备程度与交接合同](contracts/decision-readiness-and-handoff.md)第 5 节分清六类汇报材料角色：议题维度与核心发现分离、已核事实绑定口径、机制归因与反证独立、假设性推演按 **As-Is / 干预假设 / To-Be 测算**分账（不把目标写成事实）、待决策与需协助项备齐四要件（选项或阻塞、不决后果、责任方、截止时点）。HTR 依这些材料以书面议论体成稿，发现实质缺口时回到相应问题。需要解释的变化用图表，供查阅的明细用表，计划和进度有实际区间时可作甘特图。

一次纠正改变了调查方向，或需要回看实际问答时，可从原委托到改判撰写[单次调查复盘](evaluation/feedback-and-evolution.md)。复核暴露通用能力缺口后，按[知识责任与维护](methods/knowledge-maintenance.md)辨明是概念理解、方法、专业知识还是本次背景不足，通过明确维护工作修订。
