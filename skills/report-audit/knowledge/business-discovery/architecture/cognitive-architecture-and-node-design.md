# BD 认知架构与节点设计：从固定流程转向模型自主的认知责任

## 0. 本文定位

本文是认知架构说明，不是新的执行引擎、Scheduler、Agent DAG 或必跑 SOP。这里的“节点”指可由模型按任务需要调用、合并、并行、跳过和返回的**认知责任面（Cognitive Responsibility Surfaces）**。`workflow.json` 继续是描述性认知合同；实际路线由模型根据当前认识建立，保存在既有 Run / semantic Graph 中。

本次最重要的架构修正：

> BD 不再依赖预先列举 Stakeholder 敏感点来猜测材料缺什么；BD 根据 Stakeholder 在本场的决策职责和已确认共享背景，暂时站在其位置上阅读材料，尝试理解和作出决策。无法从材料及确认的共同知识中完成的部分，才成为候选认知缺口。

## 1. 研究综合：哪些理论真正改变了架构

### 1.1 复杂问题表征：Problem Finding、Problem Framing、Problem Formulating 应区分

Ananth、Baer 与 Deichmann（2025，在线发表于 2024）对七个研究领域进行综述，区分了三种活动：

- **Problem Finding**：发现并解释症状，意识到存在值得处理的问题。
- **Problem Framing**：扩展和比较不同的问题视角，识别共同构成问题的症状与边界。
- **Problem Formulating**：从多个症状和框架中形成更有解释力的原因结构或问题表述。

该综述指出，finding 和 framing 更偏发散，formulating 更偏收敛；这些活动可能以不同时间顺序发生，也可能被跳过或混合。促进发散的因素不一定同样促进收敛。

对 BD 的设计含义：
1. 不能把用户最初说的“问题”直接当作已定义问题。
2. 不能只生成多个视角标题；必须继续解释它们之间的联系和形成机制。
3. 不能过早选定一个框架；也不能无限发散而不收敛。
4. 不把三者实现为固定线性节点，而是明确三种不同的认知责任。

来源：Ananth, P., Baer, M., & Deichmann, D. (2025). *Developing Problem Representations in Organizations: A Synthesis across Literatures and an Integrative Framework*. Journal of Management, 51(6). https://doi.org/10.1177/01492063241291532

### 1.2 Attention-Based View：注意力由角色、情境与组织结构共同形成

Ocasio（1997）的 Attention-Based View 认为，决策者采取什么行动取决于他们关注哪些议题和答案；注意力又受到具体情境、组织规则、资源、关系以及沟通渠道的塑造。组织注意力不是单纯由个人性格或职位决定。

对 BD 的设计含义：
- Stakeholder 画像不能只是“领导/财务/采购”的岗位词典。
- 同一个人在不同会议、不同决策任务中，注意力可能变化。
- 本场决策权、责任、KPI、组织战略和会议制度，比泛化人格标签更有用。
- 材料本身是一个注意力入口：标题、差异、变化、数字、例外和缺失解释，会影响读者先注意什么。

来源：Ocasio, W. (1997). *Towards an Attention-Based View of the Firm*. Strategic Management Journal, 18(S1), 187–206. https://doi.org/10.1002/(SICI)1097-0266(199707)18:1+<187::AID-SMJ936>3.0.CO;2-K

### 1.3 Stakeholder mental models 与系统边界：不同角色看到的不是同一个问题

关于 Stakeholder 系统边界感知的研究指出，利益相关者的心理模型、问题框架和系统边界会影响他们如何解释信息与判断后果。软系统方法（SSM）强调不同主体可能拥有不同的系统边界、价值和利益；问题不一定天然只有一个正确表述。

对 BD 的设计含义：
- 同一份材料应能从不同相关决策角色的视角阅读。
- 不同视角产生的是不同问题框架和证据要求，不是不同事实。
- 模型需要识别哪些后果被纳入、哪些主体被排除、谁承担成本、谁获得收益。
- 不要强行把所有 Stakeholder 的利益合并成一个“共同目标”；有些取舍必须由有权主体决定。

参考：
- Pluchinotta, I., Salvia, G., & Zimmermann, N. (2022). *The importance of eliciting stakeholders’ system boundary perceptions for problem structuring and decision-making*. European Journal of Operational Research, 302(1), 280–293. https://doi.org/10.1016/j.ejor.2021.12.029
- Brouwer, H. & Woodhill, J. (2015). *The MSP Guide: How to Design and Facilitate Multi-Stakeholder Partnerships*. https://www.fws.gov/sites/default/files/2022-02/Brouwer_et-al_2015_The_MSP_Guide.pdf

### 1.4 问题不是“缺少字段”，而是信息是否会改变判断

Rao 与 Daumé（ACL 2018）以 Expected Value of Perfect Information 为启发研究澄清问题排序：有价值的问题，是其可能答案能改善后续判断的问题，而不是单纯补齐信息。

对 BD 的设计含义：
- 不因 Stakeholder Context Pack 某个字段空白就自动提问。
- 先判断答案是否会改变问题框架、决策、证据、建议或结论边界。
- 优先使用现有材料和授权工具；用户问题是不能自行核实的剩余路径。
- 不要求虚假的数值化 VOI。没有概率与效用数据时，只做定性比较。

来源：Rao, S. & Daumé III, H. (2018). *Learning to Ask Good Questions: Ranking Clarification Questions using Neural Expected Value of Perfect Information*. ACL. https://aclanthology.org/P18-1255/

### 1.5 模型自主性与上下文工程：最小高信号约束，而非穷举规则

Anthropic（2025）的 Context Engineering 研究建议，系统应提供足够明确但不过度硬编码的行为指导，并动态加载当前任务真正需要的上下文。上下文有有限注意力预算；过长、低相关内容会稀释关键信息。渐进披露、按需检索和精简工具接口有助于保持模型自主性。

对 BD 的设计含义：
- 主入口只保留高层原则和关键责任。
- Operator、场景、理论与专业知识按需加载。
- 认知节点描述“要完成什么认识责任”，不规定具体调用顺序。
- 不新增多个 Agent、子流程、调度器或并行数据库。

来源：Anthropic (2025-09-29). *Effective Context Engineering for AI Agents*. https://www.anthropic.com/research/effective-context-engineering-for-ai-agents

### 1.6 Role Simulation 必须被评价，不能把“像某个人”当作真实预测

2025 年 Role-Playing Evaluation 研究将角色扮演表现拆为情境理解、决策一致性、价值一致性和角色一致性等方面，并指出人类评估成本、模型评估偏差和自动化基准局限。

对 BD 的设计含义：
- Stakeholder Viewpoint Review 是证据约束的决策模拟，不是心理画像或真实人物预测。
- 模拟产生候选问题和潜在缺口，不宣称“领导一定会问”。
- 评价重点是是否使用了正确的信息边界、职责和决策任务，是否发现材料无法支持的判断。
- 对真实人物的沟通偏好只使用明确反馈和可观察行为。

来源：El Boudouri, Y. et al. (2025). *Role-Playing Evaluation for Large Language Models*. https://arxiv.org/abs/2505.13157

## 2. 核心架构：从“告诉 AI 关注什么”转向“让 AI 尝试完成判断”

### 2.1 认识边界的四种信息

Stakeholder Viewpoint Review 必须明确区分：

| 信息类别 | 含义 | 模拟时如何使用 |
|---|---|---|
| Material-visible | 当前汇报材料明确呈现的信息 | 可以直接作为读者可见信息 |
| Confirmed shared context | 已确认曾向该 Stakeholder 传达、共同讨论或正式批准的信息 | 可以作为读者已有的项目知识，但必须有来源或用户确认 |
| Decision frame | Stakeholder 在本场的正式职责、授权、目标、KPI、组织战略和约束 | 用来判断什么重要、需要作何决策 |
| Author-only / Unknown | 仅汇报者知道、材料未表达、也没有证据证明听众已知的信息 | 不得偷偷注入模拟；若影响决策，应识别为沟通缺口或待确认事项 |

关键区分：
- Stakeholder 对项目事实的当前认知，不应被模型凭空补齐。
- Stakeholder 的职责、KPI 和决策权，是判断框架，不等于项目事实。
- “材料没有写”不等于“现实没有发生”。
- “作者知道”不等于“听众知道”。
- “听众可能知道”不等于“已确认的共同知识”。

### 2.2 两次阅读 + 一次决策演练

**Pass A — Material-only Cold Read**

暂时只使用本次汇报材料。模型像一个第一次看到这份材料的读者，重建：
- 这件事是什么、为什么发生、现在到哪一步；
- 目标、范围、预算、日期、实际结果与预测；
- 材料明确支持什么判断；
- 哪些关系没有解释；
- 哪些关键概念、版本、基线和责任无法还原。

这一轮不是预测真实听众是否已经知道，而是检验材料本身是否自足，以及作者是否把未写出的背景当作显而易见。

**Pass B — Confirmed-context Read**

再加入有依据的共同背景和 Stakeholder 决策框架：
- 他在本场是什么角色，拥有什么权限；
- 他需要作出、建议、评价或承担什么决定；
- 相关 KPI、公司战略、制度、资源和风险责任有哪些已确认依据；
- 哪些项目历史此前已共享，哪些没有证据证明听众知道。

比较 Pass A 与 Pass B 的差异：哪些信息可以因共同背景而简写，哪些仍必须写入材料，哪些假设需要用户确认。

**Decision Rehearsal — 尝试完成本次判断**

模型尝试以该角色完成本次真实任务：
- 我能否理解这份申请/方案/进展？
- 我能否判断它是否符合我负责的目标？
- 我能否理解方案、范围、成本、进度和风险之间的关系？
- 我能否比较必要替代方案？
- 我能否作出本次要求我作出的决定？
- 如果我批准/拒绝/协调，需要承担什么后果，是否有足够依据？

无法完成的部分才成为候选认知缺口。

### 2.3 从模拟中产生敏感点，而不是预设敏感点词典

“预算”“进度”“合规”是主题，不自动是敏感点。真正触发注意力的是当前材料中的具体信号，例如：
- 相对批准基线出现差异；
- 新旧版本、目标和实际不一致；
- 范围增加但价值或资源解释缺失；
- 预算变化没有对应批准状态；
- 供应商报价变化但比较口径不一致；
- 里程碑变化但关键路径和补救措施缺失；
- 宣称收益但没有基线或实现证据；
- 风险、成本或责任被转移给其他部门；
- 关键主体、审批或后续责任没有说明。

这些只是开放的观察线索，不是穷举规则。模型应从当前材料中发现实际信号，再依据 Stakeholder 的决策框架判断其重要性。

### 2.4 认知缺口分类

模拟中发现的缺口至少应区分：

1. `missing_fact`：材料未提供必要事实。
2. `missing_relationship`：事实存在，但前后、因果、归属、依赖或比较关系未说明。
3. `unsupported_inference`：材料给出结论，但缺少推导依据。
4. `baseline_or_version_gap`：没有说明相对哪个批准基线、版本、时间或口径。
5. `alternative_gap`：缺少可行替代方案及取舍。
6. `impact_gap`：没有说明变化对目标、资源、成本、进度或风险的影响。
7. `authority_gap`：不知道谁有权决定、谁承担后果、谁负责执行。
8. `decision_request_gap`：没有明确本次需要听众作出什么判断或行动。
9. `conflict`：材料或共享背景之间存在实质矛盾。
10. `value_tradeoff`：信息已经足够，但不同目标之间需要由有权主体作价值取舍；不能继续假装“再补一个数据”就能消除分歧。

### 2.5 问题优先级

一个候选问题是否值得向用户提出，定性检查：
- Decision impact：答案是否会改变本次决策或主张？
- Discrimination：答案能否区分竞争解释或方案？
- Availability：能否从已有材料、授权文件或工具取得？
- Cost / burden：取得答案需要多少时间、协作和成本？
- Scope：未知是否真的属于本次任务范围？

不强行输出精确分数。优先问能够改变判断、又无法自行取得的最小问题。

## 3. 认知节点设计：责任面，不是执行顺序

| 节点 ID | 认知责任 | 主要方法 | 主要产物 | 典型重开条件 |
|---|---|---|---|---|
| `start` | 任务定向与认识接续 | 目标澄清、Run 前沿、权限检查 | 本次对象、沟通目的、当前关注与约束 | 用户改变目标/范围 |
| `material-reconstruction` | 重建材料实际表达的现实 | 来源核验、时间线、版本/基线比较、事实与推断区分 | 事实、时间线、批准基线、材料可见信息边界、冲突 | 新材料、历史版本或数字口径变化 |
| `problem` | 发现问题并展开多个问题框架 | Problem Finding / Framing、现象与差异分析、系统边界 | 症状、多个候选框架、被忽略的主体/后果 | 新现象、不同主体视角或新边界 |
| `audience-viewpoint` | 从听众可获得的信息出发尝试完成判断 | Material-only Cold Read、Confirmed-context Read、Decision Rehearsal | 读者可重建内容、决策框架、候选敏感信号、认知缺口 | 新听众、权限、共享背景或会议目标 |
| `explanation` | 形成解释并收敛问题表述 | 因果/系统分析、竞争解释、目标反向推导、Proof Obligation | 工作性问题表述、机制、顶层主张、成立条件与证明义务 | 新证据击败原解释或改变条件 |
| `inquiry` | 取得能改变认识的材料 | Expected Value of Information、资料搜索、访谈、计算与观察 | 新来源、观察、回答、证据局限、更新后的认识 | 回答不充分、新冲突或新未知 |
| `comparison-argument` | 比较方案并审查论证 | Relevant Cost、Make-or-Buy、Toulmin、Walton、反方审查 | 可比选项、主张—证据—推导、反驳与有条件结论 | 新选项、基准或反证 |
| `practice-revision` | 根据实践或新证据修订认识 | 结果复核、版本比较、假设检验 | 修订版本、变更原因、适用范围 | 结果与预测不一致 |
| `synthesis-handoff` | 阶段综合与交接 | 证据闭包、Audience Gap Review、Decision Readiness | 当前判断、受众缺口、未决义务、R0–R3及HTR交接 | HTR/用户提出实质新问题 |

### 节点使用原则

- 节点可以并行、循环、合并、跳过或返回；表格顺序不是运行顺序。
- `material-reconstruction` 与 `audience-viewpoint` 可在材料初步可读后并行。
- `problem` 允许发散多个框架；`explanation` 负责有证据地收敛，不能将两者混为一次“列几个原因”。
- `inquiry` 可以发生在任何节点；发现未知不要求先走完某个前置节点。
- `audience-viewpoint` 不是独立 Agent，不需要为每个 Stakeholder 启动子 Agent。
- 普通局部改句、格式修订和无需决策的简短同步不必运行完整认知结构。
- 一个任务只选择与本次决策相关的 Stakeholder：通常先识别主要决策者，再按需要加入关键审批把关者或直接承担后果的主体；不穷举全组织。

## 4. Stakeholder Viewpoint Review 的边界

它模拟的是**有证据约束的决策阅读**，不是：
- 对真实人物心理、性格或动机的预测；
- 根据岗位标签自动套用“敏感点”清单；
- 代替真实领导、采购、财务或审计人员作决定；
- 把模拟问题写成“对方一定会问”；
- 将作者私下掌握的信息注入读者视角；
- 为了让汇报通过而隐藏不利事实。

每项模拟结果应标记为：
- `supported_by_material`：材料直接支持；
- `supported_by_confirmed_context`：由已确认共享背景支持；
- `inference`：模型依据职责/目标作出的推断；
- `unknown`：无法确认；
- `conflict`：材料或上下文冲突。

模拟输出是候选检查，不是对真实听众心理的事实断言。

## 5. 与现有 State / Graph / Tool 的关系

不增加平行 State、Stakeholder Database、Audience Database、Question Database 或 Agent Runtime。

复用：
- `sources`：材料、会议纪要、制度、历史版本和 Context Pack 的来源；
- `semantic.nodes`：finding、hypothesis、claim、obligation、argument 等认识对象；
- `uses` 与 `record.input_refs / condition_refs / counter_refs`：记录精确依据；
- `kind=analysis_step` 与 `links`：记录本次真实采用的分析路线；
- `record.purpose / method / reason / scope / outcome / revision_reason`：记录节点的实际认识活动；
- 现有 `record.inquiry`：记录真实提出的问题和状态；
- `bd.context_ref / focus_refs / next_refs`：延续当前 Run 的权威认识。

Stakeholder Viewpoint Review 可以作为一个可审阅的短报告或 `analysis_step` 的 `record.outcome`，并把真正影响判断的缺口转成现有 finding / obligation。不要新增 `record 0.3`，也不要把整份模拟报告复制进每个节点。

## 6. BD → HTR 交接

BD 向 HTR 交付问题。以下受众视角摘要按实际情况记入问题所引用的底稿，供 HTR 区分：
- 主要听众在本场承担什么角色和决策；
- 哪些项目事实可从材料直接重建；
- 哪些依赖已确认共享背景；
- 哪些是作者知道但材料/共同背景没有传达的内容；
- 模拟阅读后出现的高价值问题；
- 这些问题属于缺事实、缺关系、缺证据、缺选项还是需要价值取舍；
- 哪些可以通过内容重组解决，哪些必须回到 BD 取证或向用户提问。

HTR 不需要重新运行一个固定“Stakeholder Agent”；它可以使用这份摘要组织 Message Architecture、Page Claim、受众解释深度和备份内容。HTR 发现新的实质未知时，返回 BD 更新现有认识。

## 7. 评价方式

不能只问“模拟得像不像领导”。至少评价：
1. 信息边界：是否只使用材料和已确认共享背景？
2. 角色适配：是否根据本场真实职责、权限和决策任务，而不是岗位刻板印象？
3. 理解重建：是否准确说出听众从材料中能理解什么？
4. 缺口发现：是否发现会阻止决策的缺失事实、关系、基线或论证？
5. 问题价值：提出的问题是否可能改变判断，且不能从已有资料取得？
6. 事实一致：不同 Stakeholder 视角是否保持同一事实基线？
7. 校准：是否把推断标成推断，不声称预测真实人物的必然反应？
8. 适度性：材料足够时能否停止提问，不制造缺口？

以真实会议追问、领导反馈和用户确认作为校准材料。模拟质量不能只由同一个模型自评；采用人工复核、盲测或成对比较。

## 8. 本次研究参考文献

以下文献分别支持问题表征、组织注意力、Stakeholder 视角、提问价值、上下文工程和角色模拟评价。它们没有直接验证 BD v0.19.0；从文献到 Skill 架构的部分属于本项目的工程综合。

1. Ananth, P., Baer, M., & Deichmann, D. (2025). *Developing Problem Representations in Organizations: A Synthesis across Literatures and an Integrative Framework*. Journal of Management, 51(6). https://doi.org/10.1177/01492063241291532
2. Ocasio, W. (1997). *Towards an Attention-Based View of the Firm*. Strategic Management Journal, 18(S1), 187–206. https://doi.org/10.1002/(SICI)1097-0266(199707)18:1+<187::AID-SMJ936>3.0.CO;2-K
3. Gregory, A. J., Atkins, J. P., Midgley, G., & Hodgson, A. M. (2020). *Stakeholder identification and engagement in problem structuring interventions*. European Journal of Operational Research. https://doi.org/10.1016/j.ejor.2019.10.044
4. Smith, C. M. & Shaw, D. (2019). *The characteristics of problem structuring methods: A literature review*. European Journal of Operational Research, 274(2), 403–416. https://doi.org/10.1016/j.ejor.2018.05.003
5. Rao, S. & Daumé III, H. (2018). *Learning to Ask Good Questions: Ranking Clarification Questions using Neural Expected Value of Perfect Information*. ACL. https://aclanthology.org/P18-1255/
6. Anthropic (2025-09-29). *Effective Context Engineering for AI Agents*. https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
7. El Boudouri, Y. et al. (2025). *Role-Playing Evaluation for Large Language Models*. https://arxiv.org/abs/2505.13157
8. Brouwer, H. & Woodhill, J. (2015). *The MSP Guide: How to Design and Facilitate Multi-Stakeholder Partnerships*. https://www.fws.gov/sites/default/files/2022-02/Brouwer_et-al_2015_The_MSP_Guide.pdf
