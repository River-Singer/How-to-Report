# 论证理论：Toulmin、Walton、Pragma-Dialectics 与 GSN

本专题提供可按需加载的论证知识。它不要求 BD 每次使用全部模型，也不把任何一种理论当作自动判真程序。

## 1. 四种理论的分工

| 理论 | 主要回答 | 在 BD 中的用途 |
|---|---|---|
| Toulmin Argument Model | 证据如何通过推导根据支持主张？ | 显式化 Claim、Data、Warrant、Backing、Qualifier、Rebuttal |
| Walton Argumentation Schemes | 当前推理属于什么常见论证模式？怎样质疑它？ | 选择适用的 Critical Questions，发现替代解释和隐含前提 |
| Pragma-Dialectics | 分歧双方如何进行合理的批判性讨论？ | 组织主张、质疑、回应和结论修订 |
| GSN | 多层主张如何由策略、子主张、上下文和证据支撑？ | 检查复杂决策论证的结构与缺口 |

## 2. Toulmin：不要让证据直接跳到结论

Toulmin 的六个功能单元：

- **Claim**：希望受众接受的主张。
- **Data / Grounds**：支持主张的事实或证据。
- **Warrant**：说明为什么这些数据可以支持该主张的推导根据。
- **Backing**：支持该推导根据的专业、制度或理论依据。
- **Qualifier**：限定主张的强度或适用范围。
- **Rebuttal**：会使该推导不适用或需要撤回的例外条件。

运维预算例：历史工单是 Data；“工单类型、复杂度和工作量能够解释所需服务资源”是 Warrant；适用的成本估算方法、合同和服务标准可能构成 Backing；“在已确认的下一年度变更范围内”是 Qualifier；“原合同已覆盖的工作不得重复采购”是 Rebuttal。

最常见错误是把数据直接连到结论：去年有很多工单，所以今年应批准某个金额。中间仍缺工作量、费率、固定保障、服务范围和预测条件。

Toulmin 的模型用于显式化论证功能，不意味着每个论证必须机械填满六栏；也不意味着字段填满就证明推导有效。

## 3. Walton：按论证模式生成关键质疑

Walton、Reed 与 Macagno 的 *Argumentation Schemes* 汇集多种日常和专业论证模式，并为各模式配套 Critical Questions。BD 优先使用与任务相关的少数模式：

| 论证模式 | 常见推理 | 适用质疑 |
|---|---|---|
| Practical Reasoning | 为实现目标 G，应采取行动 A | 是否有其他手段？A 是否可行？是否冲突于其他目标？有何副作用？ |
| Causal Argument | A 导致 B | 是否存在共同原因或竞争解释？时序、机制和证据是什么？ |
| Expert Opinion | 专家 E 认为命题 P | E 是否在该领域有专长？信息是否可靠、独立、适用于本案？ |
| Analogy | A 与 B 在相关方面相似，因此可借用 A 的经验 | 相似点是否与当前结论有关？关键差异会不会破坏类比？ |
| Argument from Consequences | 行动会带来某种后果，因此应/不应采取 | 后果发生概率、时间范围、分配影响和替代后果是什么？ |
| Position to Know | 来源处于知情位置，因此其陈述可能可信 | 来源是否真正知情？是否可靠？陈述是否被准确转述？ |

Critical Question 是对论证提出的检验，不自动构成反证。若问题答案充分，原论证可以保留；若答案揭示条件不成立，应缩小或撤回主张。

## 4. Pragma-Dialectics：让挑战成为合理讨论

语用辩证论的理想批判性讨论可区分：

1. 对质：明确双方在哪个主张上存在分歧。
2. 开启：确认讨论起点、角色和共同前提。
3. 论证：主张方提供理由，质疑方检查主张和推导。
4. 结论：确定主张是否得到支持、需要限定或应当撤回。

BD 可以在同一模型的不同认知阶段研究支持方与质疑方的论据，不需要默认建立两个 Agent。这属于自我复核，不是实际独立审计；独立审计仍需独立上下文和真实执行。挑战应遵守相关性、公平表述和回应责任：不得攻击对方未提出的主张，不得用无关理由替代论证，也不得把“尚未证明”说成“已经为假”。

## 5. GSN：组织多层论证，不新建平行 Graph

GSN 常见元素包括 Goal、Strategy、Solution、Context、Assumption 和 Justification。它适合将顶层主张分解为子主张，说明采用何种论证策略，并把证据放在适当位置。

BD 已有 semantic Graph、obligation、argument、AND/OR premises、warrant 和 counter_refs。应复用现有结构，不再创建一套 GSN 专用数据库或第二个 Claim Graph。GSN 是审查视角和参考记法，不是当前 Graph 的强制可视化格式。

GSN 结构完整不等于论证为真；它仍可能依赖错误事实、无效推导或不成立假设。

## 6. 如何选择论证模式

模型根据当前主张的类型选择最有解释力的模式。不要为了覆盖率机械调用全部 Critical Questions。每个重要质疑应标明：

- 它针对哪项主张或推导；
- 是否适用于当前情境；
- 已有证据是否回答；
- 是否需要向用户提问或进一步取证；
- 如果答案不同，是否改变结论。

## 7. record 0.2 的最小映射

```yaml
record:
  version: "0.2"
  premises:
    mode: all
    refs:
      - id: DATA-001
        revision: 1
  conclusion_ref:
    id: CLAIM-001
    revision: 1
  warrant: 工作量与服务等级共同决定所需资源
  argumentation:
    scheme_id: practical_reasoning
    backing_refs:
      - id: METHOD-001
        revision: 1
    qualifier: 在已确认的服务范围与需求预测成立时
    critical_questions:
      - 是否存在可行的内部交付或混合方案？
      - 供应商范围是否与原合同重叠？
```

上例只是 record 片段，不是可直接提交的完整节点。`premises.refs` 与 `backing_refs` 都必须同时列入所属论证节点的 `uses`，其余已声明的输入、条件和反证引用亦然；结论是输出，不能被列为该论证的输入，结论节点须在自己的 `uses` 中采纳这一论证的精确版本。示意 ID 必须替换成 Run 中实际登记的来源或语义对象，不能直接使用 catalog ID。`scheme_id` 和关键问题是论证记录，不会自动验证答案。详细字段约束见 [Graph 合同](../../../references/business-discovery-graph.md)。

## 8. 研究来源

- Stephen E. Toulmin, *The Uses of Argument*, Cambridge University Press, 1958（后续修订版）。
- Douglas Walton, Chris Reed & Fabrizio Macagno, *Argumentation Schemes*, Cambridge University Press, 2008。
- Yu & Zenker, “Schemes, Critical Questions, and Complete Argument Evaluation”, 2020。
- van Eemeren & Grootendorst, *A Systematic Theory of Argumentation*, 2004；以及 van Eemeren & van Haaften, “The Making of Pragma-Dialectics: A Synopsis”, 2024。
- Assurance Case Working Group, *Goal Structuring Notation Community Standard*, Version 3, 2021。

精确链接和使用范围见 [sources.md](../sources.md)。
