# Feedback & Knowledge Evolution

本模块规定 BD 如何从真实使用中学习，同时避免一次业务反馈直接污染通用知识。运行时只记录本次认识；通用知识和 Scenario 的修改由独立维护过程审核、测试和发布。

## 单次调查怎样复盘

当一轮调查结束或一次纠正值得回看时，按[单次调查复盘](../templates/investigation-feedback.md)撰写私有 Feedback MD。先找回当时委托人希望了解、核实或推动什么，再把问句、能回答它的人、实际答复和据此修订的原判断连起来。问了什么、得到了什么答复，须到可见对话或带定位的原记录核对。工作状态和路线上的问句只能说明登记或可呈现的内容。

有 Run 时，从安装包运行 `python scripts/discovery_review.py RUN --feedback PRIVATE/feedback.md`。已有原始问答、用户纠正或复核信封，可用 `--ref ID@REV` 明选这些材料加入本地底稿；具体读取范围见[工具说明](../tools/discovery-review.md)。只有对话或纸面记录时也可按模板直接写，以轮次、日期或材料位置代替 Run 引用。记录本次使用的基线，历史包版本不明则保留未知。

复盘围绕对本场整体有影响的一处认识展开。考察哪段分工、哪项成立条件影响了当时的理解，采用另一种解释又会怎样改变它；涉及行动时，才进一步追踪选择及后果。用后来实际发生的事检验它；只看到答复、没有后续实践时，保留关于效果的竞争解释。十二节是写给复盘者的观察角度，可简记“无材料”或说明不适用缘由；无需为填满版面再次访谈用户。

例如，在虚构的记录中，委托要求解释为何延迟。当时的问句只问如何催办，受访者纠正为“等待确认”，新版判断据此收窄。复盘者可以定位原问、原话和改判，署名解释“遗漏了确认环节”。仅凭这些材料仍不知道等待是否支配整体延迟，也无法说明催办成效。候选改动可让调查者回到活动关系，候选回归可保留“确认非常及时、延迟另有来源”的反例。

若用户明确索要复盘，按允许的读者和范围另写摘要；只需要业务疑问句的场合继续使用问题视图。内部姓名、单位、原话、文件定位和指纹留在获准的本地目录。需要提交流程改进时，只带可迁移且已脱敏的失效条件，经授权另行审核和验证。

## 1. 三层反馈循环

- **Run-level**：本次任务中的用户补充、纠正、新证据、未解决问题和 HTR 退回事项；更新当前 Run，不修改全局知识。
- **Evaluation-level**：跨任务归纳重复失效模式，建立回归案例，比较修订前后能力。
- **Knowledge-level**：修改概念、认知算子、专业知识或 Scenario Pattern；必须经过审核和回归测试。

## 2. 失败分类

| 类型 | 要辨明的失效机制 | 相关知识责任 |
|---|---|---|
| goal_failure | 未识别真实决策目标 | problem formation / goal backcasting |
| proof_failure | 没发现必须证明的条件 | Proof Obligation |
| inquiry_failure | 没有实际提问或问题价值低 | Inquiry Contract |
| operator_failure | 理论只被提及，没有产生认识结果 | Cognitive Operator |
| argument_failure | 证据到结论存在跳跃 | Argumentation |
| evidence_failure | 来源、范围、口径或可靠性不足 | Evidence Evaluation |
| knowledge_failure | 缺少专业知识 | Professional Knowledge |
| scenario_failure | 没识别适用经验或错误套用 Pattern | Scenario Library |
| gate_failure | 论证不充分仍被称为正式就绪 | Decision Readiness |
| evaluation_failure | 测试没有发现真实缺陷 | Evaluation Blueprint |

分类是诊断假设，不是由一句表现直接触发某张卡片的规则。同一失败可有多个原因，需要对照实际加载内容、可见对话、State 和证据定位；不要把入口未加载误判成原理缺失。

## 3. Feedback Record

```yaml
feedback:
  id: FB-001
  task_type: spending_approval
  observed_failure: 只整理系统重要性、运维工作和供应商报价
  expected_behavior: 主动发现投入必要性和金额合理性缺口
  external_challenge:
    - 为什么需要花钱？
    - 为什么需要花这么多钱？
  missing_information:
    - previous_year_workload
    - future_change_requirements
    - contract_and_warranty_scope
  suspected_causes:
    - missing_proof_obligation
    - inquiry_not_issued
    - incomplete_cost_reasoning
  proposed_changes:
    - proof_obligation_contract
    - question_only_mode
    - management_accounting_pack
  regression_cases:
    - BD-001
    - BD-002
  status: candidate
```

以上是记录示例，不代表现有 Run 自动生成该对象。实际实现优先复用现有 Run/semantic 记录和导出机制。

## 4. 知识修改生命周期

`observed → diagnosed → proposed → tested → reviewed → released`

每次通用知识修改必须记录：

- 真实失败或经验来源；
- 失效机制假设；
- 修改的文件/算子/Pattern；
- 适用条件和不适用边界；
- 冻结集、陌生场景和反例的实际执行范围、结果或尚未执行状态；
- 人工审核意见；
- 版本、发布日期和回滚点。

## 5. Case 与 Pattern 的升级规则

真实 Case 可以是成功、失败、被反驳或后来失效的案例。Pattern 必须从案例中抽象出可迁移的关系和适用条件，不能把单次结果改写成普遍 SOP。若一个 Pattern 被多个相似但不同的案例反驳，应修订其条件、拆分子模式或弃用。

## 6. 评价原则

- 由任务专家或独立审查者定义评价基准；BD 不得独自生成答案并给自己打分。
- 结构校验只验证结构；证据充分性、专业判断和沟通效果需要单独评价。
- 记录样本数、失败数、覆盖范围和模型/知识版本，不只报告平均分。
- 评估自动评分器的偏差，使用人类校准、盲测或成对比较。
- 评价设计覆盖冻结测试、陌生场景、对抗案例及必要的纵向观察；执行由既定测试分工和本次明确授权决定。未执行的测试保持待验，不以工程检查代替行为结果。

## 7. 工程检查与模型测试的分工

本仓库大批量模型案例由用户运行。开发者准备冻结版本、完整输入、逐案提示词、输出位置和验收关注点，随后交接用户；普通继续开发不授权调用本机模型、API 或子代理批量生成。常规单元、结构与打包检查可按实际代码变更执行。用户提交结果后再核对版本、来源和实际行为，形成缺陷与修订建议。

[行为验收蓝图](frozen-cases.md)只是待具体化的标准，不是已经冻结的测试包或已通过的证据。`tested` 不能仅凭蓝图存在而授予；发布记录应分别说明工程状态、已执行行为范围和剩余待验项。

## 8. 不允许自动自我修改

用户在本次任务中纠正模型，不代表可以把用户材料写入全局知识。只有明确授权的维护任务才能修改通用知识；涉及隐私、商业秘密或受限数据时，只保留抽象后的失效机制，不复制原始内容。
