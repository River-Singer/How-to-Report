# 认识操作的组合入口

Cognitive Operator 是 BD 的工程抽象：一个有明确适用条件、输入、认知动作和预期产物的可组合思维单元。它不是 Tool、独立 Agent、固定 Workflow 节点，也不是“提到某个理论”的 Prompt。

## 使用原则

- 由模型根据当前问题自主选择、组合、循环或不使用某个算子。
- 算子不构成必须依次执行的流程。
- 重要决策任务通常需要目标反向推导、证据评价和适当的对抗性检查，但可用一个算子完成多个责任。
- 使用算子后，应留下可审查的认识产物：新主张、条件、竞争解释、未知、问题、证据需求、限定或有根据的排除理由。
- 若没有产生新认识，应说明为什么当前输入已足够或该算子不适用，不制造问题以证明“调用过”。
- 算子卡片只在当前任务需要时加载；不将全部卡片预先塞进上下文。

## 当前核心算子

这里的 ID 与唯一的 [catalog](../catalog.json) 一致，不是第二个注册表。卡片给出输入、变换和产物，原有方法专题负责完整的方法论；算子不拥有一份重复的理论正文。适用性来自所研究关系及方法前提，不由行业关键词触发。

| Catalog ID | 认识责任 | 卡片 |
|---|---|---|
| `operator-goal-backcasting` | 从主张研究必要条件与待证明责任 | [目标反向推导](goal-backcasting.md) |
| `operator-causal-diagnosis` | 从表征研究机制并区分解释 | [因果诊断](causal-diagnosis.md) |
| `operator-economic-reasoning` | 在共同边界内比较资源与后果 | [经济性推理](economic-reasoning.md) |
| `operator-system-stakeholder-analysis` | 研究共同活动及控制、收益和责任分布 | [系统与主体分析](system-stakeholder-analysis.md) |
| `operator-evidence-evaluation` | 判断材料对具体主张的支持范围 | [证据评价](evidence-evaluation.md) |
| `operator-adversarial` | 检验可改变主张的异议及其回应 | [对抗性推理](adversarial-reasoning.md) |

## 算子使用记录

优先复用现有 `analysis_step.record.method/reason/outcome` 和 `uses` 记录实际采用的方法、选择理由、产物及依据。不要为了算子审计另建一个执行数据库。结构化证明义务和调查用 `kind=obligation` 节点的 `record.proof_obligation` / `record.inquiry`，由路线环节通过精确引用联系；这两个字段不能放在 `analysis_step` 上。论证模式用具备完整 `record.premises/conclusion_ref/warrant` 的节点的 `record.argumentation`，遵守 Graph record 0.2 的引用约束。算子本身不是一种新节点类型。
