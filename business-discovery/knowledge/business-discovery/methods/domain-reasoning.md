# Domain Reasoning：按业务问题选择专业推理方法

本知识单元提供领域方法地图和轻量 Router 纪律。它不是所有领域共用的一套推理流程，也不是“看到领域标签就套模板”。BD 使用它识别专家应当回答什么、需要什么前提和证据；HTR/专业工作者使用它开展领域分析；Audit 检查方法是否适用、执行是否正确、结论是否越界。

## 1. 先区分方法的作用

| 类别 | 解决什么问题 | 例子 | 不能替代什么 |
|---|---|---|---|
| Reasoning / Inference | 从前提形成判断、检查推理关系 | 演绎、归纳、溯因、因果推断、反事实、Toulmin | 不能让不真实的前提变真 |
| Discovery / Diagnostic | 发现问题、还原活动、分析根因 | JTBD、Opportunity Solution Tree、A3、DMAIC、VSM | 不能单独证明价值或因果 |
| Domain Analysis | 完成专业领域判断 | Relevant Costing、ATAM、IRAC、FMEA、Workforce Planning | 不能替代本领域适用规则/证据 |
| Decision / Appraisal | 比较选项、评价价值、支持决策 | Five Case Model、TCO、NPV、MCDA、Should-cost | 不能证明输入数据真实 |
| Validation / Evidence | 验证假设、评价证据可靠性 | 实验、抽样、三角验证、Process Tracing、审计程序 | 不能替代业务价值取舍 |
| Communication / Representation | 将已形成认识组织成表达 | SCQA、A3 报告、Message House | 不能证明事实或改变结论强度 |

方法的名称不是证据。SCQA 组织表达，不证明事实；NPV 计算给定现金流假设，不证明预测真实；IRAC 组织法律分析，不代替现行法律检索；FMEA 分析潜在失效，不证明失效已发生；JTBD 帮助理解工作，不代替真实用户证据。

## 2. 动态方法选择（Reasoning Method Router）

先理解当前命题，再检索候选方法。至少考虑：

- **Domain**：涉及哪个专业领域，是否跨领域？
- **Task**：发现问题、解释机制、比较方案、预测、合规判断、验收还是复盘？
- **Claim / inference type**：事实、因果、比较、规范、数量、可行性、风险或预测？
- **Decision type**：继续调查、试点、采购、投资、资源配置、批准、暂缓或停止？
- **Evidence maturity**：只有陈述、已有材料、已核验样本、独立证据还是冲突证据？
- **Risk / materiality**：错误判断的后果、可逆性和影响范围？

选择最小充分方法组合，并保留：

```yaml
method_selection:
  task: "当前需要解决的具体判断"
  domain_lenses: ["涉及的领域；可以多个"]
  selected_methods:
    - method: "方法名称/版本"
      role: primary | supporting | validation
      fit_status: applicable | conditional | not_applicable | insufficient_information
      fit_rationale: "为什么适合当前问题"
      prerequisites_met: []
      prerequisites_missing: []
      expected_output: "它能支持的判断或产物"
      limitations: []
  rejected_candidates:
    - method: "候选方法"
      reason: "为什么不适用/当前前提不足"
  composition_logic: "不同方法各自解决什么问题，如何避免重复计算或口径冲突"
  unresolved_method_dependencies: []
```

规则：

1. 先识别问题，再选择方法；不能先选熟悉方法再强行套用。
2. 一个问题可以跨多个领域；一个领域也可能需要多个互补方法。
3. 方法前提缺失时，标为 conditional / insufficient information，并提出对应 Proof Obligation。
4. 方法不适用时可以不使用；拒绝使用也要说明原因。
5. 不为显得专业而堆叠方法；多个方法的输出不可未经口径检查直接相加。
6. 可以提出未登记的方法候选，但不能把未经审核的新方法写成已校准标准。
7. 选择方法不是固定 Workflow；模型可以组合、跳过、返回或替换。

## 3. 通用论证底座

无论领域如何，重要结论都应区分：主张、证据/前提、推导根据、适用条件、反面材料和限定。可按需使用：

- Toulmin：Claim / Data / Warrant / Backing / Qualifier / Rebuttal。
- Walton Argumentation Schemes：识别实践推理、因果、专家意见、类比等论证类型及其 Critical Questions。
- Causal inference / Counterfactual：检验因果归属和替代解释。
- Process Tracing：沿时间、机制和过程证据判断某种解释是否成立。
- GSN：把高层保证主张拆成子主张、上下文、假设和证据。

这些结构让推导可检查，不自动保证 Premise 真实或论证充分。不得要求模型输出私有逐字思维链。

## 4. 领域方法地图

以下为候选方法卡。实际任务只加载相关领域，不要求每次遍历全表。

### 4.1 Product Management / Business Discovery

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| JTBD / Jobs-to-be-Done | 理解用户在情境中要完成的工作 | 具体情境、触发、当前替代行为、期望结果 | Job、情境、阻碍、期望进展 | 不把访谈中的一句话当作总体需求证据 |
| Opportunity Solution Tree | 从结果指标探索机会与方案 | 目标结果、用户证据、机会、方案假设 | 目标—机会—方案—实验关联 | 目标结果若未经确认，树形结构不证明机会真实 |
| Service Blueprint / Journey | 服务流程、跨角色交接与体验问题 | 用户动作、前台/后台活动、系统、证据 | AS-IS 服务链、失败点和交接 | 访谈/蓝图不自动代表所有实际流程 |
| Requirement Traceability | 产品边界、功能必要性、验收 | 业务目标、需求、能力、功能、场景、验收 | 双向追溯关系和断链 | 不能从已有功能清单倒推需求成立 |

### 4.2 Finance / Accounting / Management Accounting

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Relevant Cost Analysis | 方案选择、增量决策 | 未来成本、可避免成本、资源约束、机会成本 | 相关成本比较 | 不纳入不随决策变化的沉没成本；不把分摊自动视为可节约 |
| Cost Driver Analysis | 解释成本构成与变化 | 业务量、资源消耗、费率、成本池 | 成本动因与敏感变量 | 相关性/分摊关系不自动证明因果 |
| TCO / Lifecycle Cost | 自建/采购/外包/混合比较 | 取得、实施、迁移、运行、维护、退出成本 | 同范围全生命周期成本 | 范围、服务水平和期间不一致时不可比 |
| NPV / ROI / Payback | 评估投资情景 | 增量现金流、期间、折现率、风险假设 | 情景结果和敏感性 | 计算结果不证明现金流输入、折现率或收益归因真实 |
| Variance Analysis | 预算与实际差异 | 批准基线、实际、预测、口径和差异因素 | 差异解释与责任边界 | 不能混淆申请、批准、承诺、实际和预测 |

特别区分现金节约、成本避免、容量释放、收入增量和风险降低。工时释放只有在减少加班、外包、招聘或其他实际资源支出时，才可能转化为可确认现金节约；否则先作为容量/能力价值。

### 4.3 Procurement / Commercial / Supply Chain

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Should-cost | 判断报价的成本结构合理性 | 范围、数量、工时、费率、材料/资源、市场基准 | 独立成本估算 | 缺少成本动因时不可仅凭市场均价下结论 |
| Bid Normalization | 供应商报价可比性 | 统一需求、排除项、假设、服务水平、付款条件 | 可比报价矩阵 | 不可把不同范围报价直接排名 |
| TCO / Make-or-Buy | 采购、自营、混合交付选择 | 生命周期成本、能力、风险、控制权、转换成本 | 交付模式比较 | 最低报价不等于整体价值最佳 |
| Contract / SLA Analysis | 合同范围、绩效和退出判断 | 合同条款、SLA、验收、例外、责任、退出条款 | 义务—控制—证据映射 | 不以供应商陈述替代合同文本；法律结论需适格复核 |

### 4.4 IT / Digital / Software Architecture

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Quality Attribute Scenarios | 架构质量属性分析 | 业务刺激、环境、响应、度量 | 可测试的性能/安全/可用性场景 | 不把“性能好/安全”当成可验证需求 |
| ATAM | 架构权衡与风险 | 质量属性场景、架构决策、约束、风险点 | 敏感点、权衡点和风险主题 | 需要足够架构信息；研讨结论不等于系统实测 |
| Capability / Gap Mapping | 现有系统复用与能力缺口 | 业务能力、现有功能、接口、数据、权限、版本 | 覆盖/缺口/适配成本 | 文档声称有功能，不证明当前环境可用 |
| Build / Buy / Reuse | 技术方案选择 | 需求边界、现有资产、许可、TCO、时间、风险 | 方案比较 | 不可把未知复用能力直接当作反证或替代方案结论 |
| Data Lineage / Data Quality | 数据可信度与分析可行性 | 字段定义、来源、转换、质量、权限 | 数据链路、质量缺口 | 字段存在不等于语义一致或数据可用 |

### 4.5 Marketing / Sales / Customer Value

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| STP / Positioning | 客户细分、目标市场和定位 | 市场、客户需求、竞争替代、能力 | Segment / Target / Positioning | 不能仅凭内部假设认定客户真实偏好 |
| Customer Journey / Funnel | 识别转化和体验断点 | 触点、队列、行为、流失和转化数据 | 旅程/漏斗断点 | 分母、归因窗口和渠道口径必须一致 |
| Experiment / Incrementality | 判断营销/产品动作的增量效果 | 对照、随机化/准实验、样本和结果指标 | 增量效应估计 | 同期销售增长不自动由活动造成 |
| Cohort / Retention / CLV | 留存和客户价值分析 | 客户队列、留存、毛利、服务成本、期限 | 队列表现和情景 CLV | 生命周期预测对留存、折现和成本假设敏感 |

### 4.6 Legal / Compliance

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| IRAC / CREAC | 法律问题分析 | 法域、时间、主体、事实、现行规则 | Issue—Rule—Application—Conclusion | 结构不替代权威法律检索和律师意见 |
| Legal Applicability Mapping | 法规/合同义务落地 | 适用条款、主体、流程、控制和证据 | 义务—控制—责任—证据映射 | 不得把不适用主体/版本的条款强行套入 |
| ISO 31000 / COSO | 风险与内控分析 | 目标、风险、控制设计和运行证据 | 风险路径和控制评价 | 制度存在不证明控制执行有效 |

法律/合规问题必须明确法域、主体、行为、时间点、规则版本和合同/制度关系。重要法律结论由适格法务/律师复核。

### 4.7 Audit / Assurance

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Criteria–Condition–Cause–Effect | 审计发现 | 标准、实际情况、原因、影响 | 可追溯审计发现 | 原因和影响不能只凭推测补齐 |
| Evidence Evaluation | 评价证据 | 来源、取得方式、范围、时效、独立性 | 证据充分性/可靠性/相关性判断 | 权威或数量不等于适用 |
| Sampling | 抽样核验 | 总体、抽样方法、样本、误差容忍 | 样本结果与局限 | 样本不能无条件外推总体 |
| Walkthrough / Observation | 流程和控制测试 | 实际交易、系统轨迹、现场观察 | 流程与控制执行证据 | 只读制度不证明实际运行 |
| Triangulation | 多源交叉核验 | 尽可能独立的来源 | 一致/冲突及独立性分析 | 同一底层数据的多个摘要不构成独立来源 |

### 4.8 HR / People / Organization

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Workforce Planning | 人力供需与能力规划 | 当前人数/技能/成本、未来需求、流失/招聘/培养 | 供给—需求—差距—行动 | Headcount 下降不自动等于效率提升 |
| Skills Gap Analysis | 技能与岗位能力差距 | 角色、任务、技能基线、未来能力需求 | 技能差距与培养/招聘方案 | 不用未经验证的能力标签给个人下结论 |
| People Analytics | 人员数据分析 | 指标定义、样本、隐私、时间和组织变化 | 描述/诊断/预测分析 | 相关不等于因果；保护个人隐私 |
| Organization Design | 组织结构/流程/决策权 | 战略、工作流、决策权、激励和能力 | Operating Model / RACI / 决策权 | 不把组织问题简化为“人员不配合” |

### 4.9 Manufacturing / Quality / Operations

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| VSM | 端到端价值流 | 过程、等待、交接、信息和库存 | 价值流与浪费 | 不替代单工序详细分析 |
| A3 Problem Solving | 复杂问题改善 | 背景、现状、目标、原因、对策、验证 | A3 论证和行动计划 | A3 模板不保证分析有效 |
| DMAIC | 稳定可测量过程的改善 | 定义、测量、分析、改善、控制数据 | 过程改善和控制计划 | 数据/测量系统不可靠时不能强行计算 |
| 5 Whys / Fishbone | 初步根因探索 | 具体事件、过程证据、候选原因 | 原因假设集合 | 最后一层原因不自动等于根因 |
| FMEA | 潜在失效预防 | 功能、失效模式、后果、原因、控制 | 风险优先项和预防措施 | 不证明某失效已实际发生 |
| SPC | 过程稳定性与变异 | 合理采样、测量系统、过程数据 | 普通/特殊原因变异分析 | 需要适当数据和控制界限 |

### 4.10 Operations / IT Service Management

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| ITIL / ITSM Practices | 服务管理、事件、问题、变更 | 服务目录、工单、SLA、事件和变更记录 | 服务活动和责任边界 | 流程名称存在不证明流程成熟或有效 |
| Service Blueprint | 服务前后台协同 | 用户动作、服务接触点、后台活动、系统 | 服务交接和失效点 | 不能用设计蓝图替代运行证据 |
| SLA / Service Economics | 服务范围、绩效和成本 | 服务水平、工作量、资源、响应和例外 | 服务成本/绩效关系 | SLA 达标不自动证明费用合理 |

### 4.11 PR / Corporate Communication

| 方法 | 适用任务 | 关键输入 | 主要输出 | 失效/误用边界 |
|---|---|---|---|---|
| Fact Timeline / Issue Mapping | 事件和争议事实梳理 | 原始时间记录、来源、版本和责任 | 可核验时间线与争议点 | 时间顺序不自动证明责任/因果 |
| SCCT | 危机传播情境分析 | 事件类型、责任归因证据、历史和公众情境 | 传播回应策略候选 | 不得为了统一口径确定未证实事实 |
| Stakeholder Mapping | 识别沟通对象和影响 | 实际角色、关系、权力和信息需求 | 受众/影响关系 | 不凭职位猜测个人心理或立场 |

传播策略不能替代事实核验；组织责任和归因必须有事实与调查依据。

### 4.12 Organizational Intelligence / Strategic Causality

仅在公开目标与实际行动长期不一致、异常资源转移、责任转移、反常决策或信息冲突等信号出现时按需使用。可组合：Allison 的组织过程/官僚政治视角、Resource Dependence、Bounded Rationality、Process Tracing、Causal Graph 和 Walton Practical Reasoning。

先排除普通业务流程、制度、资源、时间和信息解释。个人动机、政治意图和隐性利益只能作为假设；没有直接或间接证据前，不得写成事实，不得把猜测作为解释其他事实的唯一前提。

### 4.13 跨学科深度分析透镜（13 科按需选刀）

除职能方法外，遇到事实/价值混淆、逻辑谬误、运筹瓶颈/排队、博弈激励扭曲、边际/交易成本/行为偏差、社会学制度空转、马哲/毛概系统深化、财务三表背离、统计因果陷阱、人文伦理、议论文说理或汇报场域难题时，按需读取[多学科透镜总览](../disciplines/README.md)（13 科精准选 1–2 枚，禁平铺发问）。

## 5. Method Card 最小结构

新增/维护专业方法时，至少说明：

```yaml
method_card:
  method_id: "稳定ID"
  title: "正式方法名称"
  version: "版本/来源状态"
  domains: ["领域"]
  method_category: ["reasoning | discovery | domain_analysis | decision | validation | communication"]
  intended_tasks: ["适用任务"]
  prerequisites: ["适用前提"]
  required_inputs: ["必要输入"]
  procedure_summary: ["实际使用的主要动作；不是强制SOP"]
  expected_outputs: ["可审查产物"]
  evidence_requirements: ["证据要求"]
  critical_questions: ["方法的关键质疑"]
  invalid_use: ["常见误用"]
  limitations: ["能支持/不能支持的结论"]
  reference_refs: ["来源/标准/文献"]
  maturity: Seed | Practitioner-calibrated | Senior-expert-calibrated | Continuously-maintained
```

不要把方法摘要伪装成标准全文。法律、会计、标准和制度方法必须记录法域、版本、生效时间和适用主体。没有领域专家校准的内容保持 Seed，不夸大成熟度。

## 6. BD、HTR 与 Audit 各自怎样使用方法

- **BD**：从方法卡识别专家必须回答的问题、输入、关键前提和可能误用，形成 Question / Proof Obligation；不替代专业计算或法律判断。
- **HTR Parent / Specialist**：按问题选择最小充分方法，执行研究、计算、比较和用户共创；说明实际采用的方法和未满足前提。
- **Audit**：检查方法选择是否适合命题、前提是否满足、方法是否真正执行、输入是否可靠、输出能否支持结论、是否重复计算/误用。

复杂跨专业问题可拆成独立 Work Orders，但不为每种领域或每种方法建立常驻 Agent。简单、低风险任务可由 Parent 自行分析；需要独立专业判断、独立取证或交叉复核时才使用隔离工作者。模型自主选择路径，不能以“已加载方法库”冒充已执行。
