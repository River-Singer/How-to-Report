# BD ↔ HTR 对抗式产品发现与专业分析交接合同

本合同定义 BD 与 HTR 的认知责任、交接对象和运行边界。它是轻量协作协议，不是新的 Agent、Scheduler、API 服务、状态数据库或通用 Agent Runtime。实际调用和隔离必须由宿主/运行环境提供；没有真实能力时必须披露降级状态。

## 1. 目标与角色

### BD 的责任

BD 把业务逻辑写成专业问题交给 HTR。对用户展示的问题、问题图节点和交接正文均用疑问句。根据本场对象展开不同维度，考察不同主体承担的工作、资源怎样计量以及谁有权作出改变。有共同判断需要支持时，让提供不同前提的问题汇合。任务涉及不同决定时，各自保留问题及其关系。后台保留已有发现、反例、条件、来源和未决义务，供 HTR 逐项核定答案。沿问题的实际归属决定由已有材料、专业人员还是用户回答它。

把模糊业务诉求经过问题发现、Proof Obligations、专业调查、用户共创、再挑战和独立审查，转化为有依据、有边界的需求/产品/投资认识。允许结论是不值得做、应复用、应先试点、应暂缓或当前无法判断。

| 角色 | 主要责任 | 不允许做什么 |
|---|---|---|
| BD / Questioner / Challenger | 识别真实问题、需求本质、必要性、价值路径、替代方案和产品边界；从决策目标反推证明义务；提出问题并挑战 HTR 答案 | 不替 HTR 做全部专业分析；不因答案流畅或专家一致就关闭义务 |
| HTR Parent / Integrator | 检查已有资料，识别领域和方法，拆解任务，组织独立专业工作，综合矛盾，与用户共创，并将答案交回 BD | 不绕过专业任务直接臆断；不把未验证答案包装为事实；不改变 BD 事实强度 |
| Specialist Worker | 在独立工作包中完成专业分析、取证、计算、比较、反例和可行性检查 | 不读取同轮同伴输出；不直接改公共 State；不自行向用户或同伴发消息 |
| Independent Audit | 独立检查需求、价值、来源、方法、推导、边界、风险和决策准备度 | 不把 BD/HTR 结论当作正确前提；不以共识替代审计 |
| Host / Controller | 管理会话、上下文、权限、工具、预算、版本、执行回执和唯一提交入口 | 不把所有认知步骤硬编码为固定流程；不将提示词当成隔离保证 |
| User / Business Expert | 提供现实知识、内部材料、价值取舍和正式决定 | 用户陈述、偏好和意见不自动等于核实事实或组织批准 |

### HTR 的责任

HTR Parent 负责检查现有材料、识别专业问题、选择领域方法、组织必要的独立工作、综合答案并只向用户询问无法自行取得且会改变判断的信息。HTR 将答案及证据交回 BD 再挑战；表达和叙事不得反向强化业务事实。

## 2. 协作循环

```text
User request / materials
        ↓
BD: identify problem essence + decision target
        ↓
BD: derive Proof Obligations + issue prioritized Challenge
        ↓
HTR Parent: inspect existing materials + classify unknowns
        ↓
HTR: choose minimum sufficient domain methods
        ↓
Independent Specialist Work Orders (when needed)
        ↓
HTR Parent: validate evidence, compare conflicts, synthesize
        ↓
Only remaining user-held unknowns / value choices → User
        ↓
HTR: return answer, evidence, method, assumptions and limits
        ↓
BD: re-challenge and update obligation disposition
        ↓
Independent Audit (when decision-ready / high-risk)
        ↓
GO / PILOT / REVISE / DEFER / STOP / HOLD — authorized decision remains human
```

这是协作循环，不是每次都要按顺序执行的固定 Workflow。轻量编辑、事实已明确的普通任务不强制启动完整循环；预算、采购、投资、立项、合规、审计或重大资源决策应提高证明和独立复核要求。

## 3. 何时由 BD 介入

HTR 可在轻量表达任务中不调用完整 BD。出现以下情况时应触发或返回 BD：

- 业务问题、目标或决策请求本身不清楚；
- 材料存在事实、版本、口径、批准基线或时间线冲突；
- 关键结论依赖未经验证的因果、收益、必要性或替代方案；
- 需要取得历史邮件、工单、业务量、交易、会议、合同或制度证据；
- 专业分析发现会改变判断的业务未知；
- 产品目标、用户、能力、功能和验收之间存在追溯断点；
- 独立审查发现业务认识或 Proof Obligation 不足。

## 4. HTR 的调查和提问责任

HTR Parent 不应把所有未知直接转给用户。应先检查当前对话、既有 Run/Source、已授权企业文件、历史版本和相关材料，再选择专业知识/方法并完成可完成的独立分析、检索或计算。

Unknown 可按来源归类：

- 专业知识缺口：加载领域知识或委托专业工作者；
- 外部事实缺口：用授权来源调查；
- 企业记录缺口：先查授权内部材料；
- 用户独有事实：向用户提问；
- 价值/优先级取舍：与用户推演或交有权决策者；
- 权限缺口：确认正式决定权；
- 冲突证据：保留冲突并设计独立核查；
- 模型不确定：收窄结论、增加验证，不伪装确定。

分析路线可同时列出多个彼此独立的专业问题。实际请用户补充时，优先提出其有条件回答且能改变判断的问题。把必要的已知范围带进问句，明确还缺哪份材料或取舍，允许用户回答“不知道”。用户回答应区分 User Assertion、User Evidence、User Preference、User Judgment、User Decision 和 User Unknown。收到回答不等于义务已解决。

## 5. 独立工作与 Context Isolation

“换一个角色 Prompt”不等于“上下文隔离”。当任务需要独立专业判断、独立取证或交叉复核时，HTR Parent 应建立最小 Work Order；高风险/正式决策任务不能把 Parent 的既定结论当成 Worker 的前提。

必须分别检查以下隔离面：

| 隔离面 | 要求 | 真实保证来源 |
|---|---|---|
| Conversation | Worker 不继承 Parent 完整历史，只接收编译后的最小上下文 | 独立 Session / Context Window / Branch |
| Peer | 同轮 Worker 不读取同伴输出 | 独立 Namespace / 权限控制 |
| Memory | 不自动读取无关跨任务私人记忆 | Task-scoped Memory / 明确禁用 |
| Write | Worker 不直接写公共 Run/semantic/产品状态 | 独立 Artifact 区 + Parent 唯一提交 |
| Tools / Sources | 仅可使用当前 Work Order 授权的工具和来源 | Host 实际权限配置与审计记录 |

每项保证只能标记为 `verified`、`instruction_only` 或 `unavailable`：

- `verified` 必须有真实执行/权限证据定位；
- 只有 Prompt 约束时是 `instruction_only`，不能声称严格隔离；
- 没有宿主能力时是 `unavailable`，继续有边界工作并披露限制。

Manifest Hash 只识别输入清单，不证明隔离；Worker 自述不证明权限；新线程也不自动证明文件、记忆和写权限隔离。

### 5.1 Work Order 最小合同

```yaml
work_order:
  work_order_id: "WO-..."
  challenge_ref: "精确挑战引用"
  objective: "一个可回答的专业问题"
  domain: ["finance", "it_architecture"]
  method_selection:
    selected: ["方法名称/版本"]
    why_fit: "方法为什么适合"
    prerequisites_missing: []
  scope: "主体、业务、期间、系统、单位和边界"
  context_manifest:
    source_refs: ["精确 Source ID@revision + locator"]
    semantic_refs: ["精确 semantic ID@revision"]
    excluded: ["parent_full_history", "peer_outputs", "unrelated_memory", "unrelated_projects"]
  permissions:
    allowed_tools: []
    allowed_sources: []
    write_scope: "仅当前 Worker Artifact"
  output_contract:
    answer_status: ["answered", "partially_answered", "requires_user", "requires_evidence", "contested", "not_applicable"]
    required: ["conclusion", "claim_refs", "evidence_refs", "rationale_summary", "method_execution", "assumptions", "unknowns", "counterarguments", "limitations"]
  budget: {max_turns: null, max_tool_calls: null}
  isolation_receipt: "Host 实际执行回执；无则明确 instruction_only/unavailable"
```

### 5.2 Specialist Answer 最小合同

```yaml
specialist_answer:
  work_order_id: "WO-..."
  answer_status: "partially_answered"
  conclusions:
    - claim: "有限范围结论"
      status: "supported | provisional | contested | unsupported"
      evidence_refs: ["精确来源引用"]
      rationale_summary: "可审阅的推导说明，不是私有逐字思维链"
  method_execution:
    selected: "实际使用的方法"
    inputs: ["实际使用的输入"]
    prerequisites_met: []
    prerequisites_missing: []
    limitations: []
  assumptions: []
  unknowns: []
  counterarguments: []
  disconfirming_evidence: []
  calculations: []
  limitations: []
  recommended_next_actions: []
```

多 Worker 先盲独立判断；若存在矛盾，由 Parent 提炼中立争议命题并新建验证 Work Order。不要把原 Worker 完整对话转给下一位 Worker，不用多数投票决定真伪。

## 6. 五类交接信封

BD 发出 challenge 时，面向接收者只呈现作者写下的 `payload.question`。BD 再挑战时只呈现 `review.payload.new_questions` 中当前仍有调查价值的提问，已获解答的问题按原义务归档。多个并行问题各带各自的对象、范围和证据入口。HTR 收到后读取所需底稿，承担调查、解释与听众表达。未接通脚本的普通对话也可直接交接同一组疑问句。

以下是宿主可适配的派生消息合同，不是 BD 当前 CLI 参数、Run 字段或新的权威数据库。五类消息必须使用精确引用，并携带当前 Run 基线，避免过期答案覆盖新认识。

```yaml
protocol: bd-htr-handoff/1
message_id: "稳定唯一消息ID"
run_id: "当前Run"
baseline:
  run_record_sha256: "最近一次inspect的摘要"
  inputs_sha256: "最近一次inspect的输入摘要"
  semantic_ref: "当前semantic指针"
type: challenge | work_order | answer | review | audit
subject_refs: [{id: "object-id", revision: 1}]
scope: "本次对象、主体、期间和决定范围"
payload: {}
```

| 类型 | 最低内容 |
|---|---|
| `challenge` | 中立问题、触发引用、决策影响、Proof Obligation、成功条件、可接受/可推翻证据、已解决部分、重开原因 |
| `work_order` | 任务、领域、方法及适用前提、最小来源、范围、权限、预算、输出合同、隔离回执 |
| `answer` | 逐项答案、信息身份、精确依据、推导/计算摘要、方法执行与局限、反例/冲突、未知/边界、实际调查、需用户问题、候选状态变化 |
| `review` | 每项义务的处置及依据、过度声称、新增/重开问题、continue/user_needed/audit_ready/hold/stop |
| `audit` | 待审基线、范围、原始来源、计算、方法记录、独立性；结果为 pass/pass_with_conditions/rework/hold/reject，并附发现与修复要求 |

## 7. 问题与证明义务的状态

沿用现有 `record.inquiry` 状态：`identified`、`issued`、`answered`、`evidence_pending`、`resolved`、`unavailable`、`waived`。

- `identified`：内部识别；尚未向用户提出。
- `issued`：问题已经真实显示给用户；仅内部发给 Worker 不算 issued。
- `answered`：用户/Worker 已作答；尚未完成证据审查。
- `evidence_pending`：已有线索但还需材料/核验。
- `resolved`：成功条件已满足，或主张已被有依据地缩小；需记录理由和精确依据。
- `unavailable`：已确认当前无法取得；不等于事实不存在。
- `waived`：经说明判断该未知不再影响当前任务或由有权主体接受其影响。

HTR 的 `answer_status`、Worker 的 `supported`、Audit 的 `pass` 都不能直接改写 semantic evidence status。`verified` 仍按现有精确 Check 合同处理；风险接受不等于事实已验证。

回到这次委托，比较原主张与新证据能够解释的范围。若判断要保留、收窄或撤回，让有权更新该主张的人在同一 Run 中记录理由，并在相应修订的 `uses` 连接实际答复、复审或已采用该答复的义务版本。接手的汇报人应能从具体稿件找到这项认识对听众措辞的影响。只有调查材料的阶段，把尚需检验的判断交接清楚即可。

配套的 HTR 安装包可用 `python scripts/report_handoff.py trace RUN --message 消息ID@版本` 查原记录、所据答复、复审和依赖它们的后续同对象版本。已有登记稿时，加 `--report 稿件ID@版本` 核对文件和直接引用；实际段落另以该稿为据。单独使用 BD 时，仍可按这些精确引用与材料位置逐项复核。

当需要将 HTR 视觉/证据门禁缺口回传给 BD 做四路分流（`irrelevant_to_decision` / `self_verifiable_from_sources` / `decision_flipping_ask` / `open_fork_conditional`）并渲染标准化《输入缺口清单》时，可直接使用无状态 CLI：
- `python scripts/report_engine.py route --intent "..." --emit-gate-signals signals.json`（或 `python scripts/bd_htr_handoff.py extract-signals --route-json route.json --output signals.json`）；
- `python scripts/bd_htr_handoff.py create --run <BD_RUN> --signals signals.json --triage triage.json --output handoff.json`（内置 `missing_input_brief` 与防盲目追问校验，`check-freshness` 校验 BD SHA-256 过期）；
- 涉及双方案数值盈亏平衡与决策翻转区间时，用 `python scripts/dmm_shadow.py affine-threshold --input spec.json` 精确求解；
- 按预算打包最小知识上下文（默认排除 Tier-2 深层理论，保留 `--expand` 逃生舱）用 `python scripts/knowledge_pack.py pack --query "..." --budget-chars 24000`。

## 8. 合并、版本与唯一权威

继续复用当前 Run、State、Source、semantic、Graph、Task、Artifact 和 Check。BD 的权威认识留在既有 Run/semantic；HTR 的 Communication Context、Audience Model、Message Architecture 和 PLE 资产留在 HTR 原有权威对象中。

不新增：第二套 Semantic State、Source Registry、Claim Graph、Question Database、Audience Database、通用 Agent Runtime 或平行审批系统。五类信封是交接视图，Worker 结果是候选 Artifact；只有宿主既有唯一提交路径可以发布权威状态。

- 所有引用使用 `{id, revision}`，跨 Run 必须显式映射，不能按同名 ID 自动合并。
- 过期 baseline、悬空引用和重复 message_id 不得覆盖新状态；同 ID 不同内容应报错。
- Parent 合并前核对来源、信息身份、方法前提、反例和冲突；BD 再挑战后才可形成候选提交。
- 新证据只重开受影响的主张/义务；范围、权限、批准基线、关键假设或决策目标变化时检查依赖闭包。
- 预算耗尽但关键义务未解决时标记 hold/incomplete，不得靠轮数、共识或空 next_refs 宣布完成。

## 9. 独立 Audit 与停止条件

独立 Audit 应使用未参与答案构建的新上下文，能够回到原始来源、计算和方法记录。只读总结、同一上下文换角色或专家自我声明不算独立审计。

Audit 至少检查：需求本质、必要性、价值兑现机制、替代方案、产品边界、关键可行性、证据适用范围、推导根据、方法选择/误用、反例、风险责任和结论强度。允许 `rework`、`hold` 或 `reject`。

进入当前决策的停止/收束条件是：关键义务已有适当处置；剩余未知已限定且不会被隐藏；没有新的可检验挑战，或重复争论已明确记录分歧和翻转条件。正式 GO/PILOT/采购/投资批准仍由有权人决定。

## 10. 运行能力声明

本 Skill 提供 BD 侧的行为合同、知识、状态兼容规则和只读论证查看工具。它本身不创建 HTR 子 Agent、不配置会话沙箱、不授予工具权限、不实施 HTR 的调度和提交；若宿主没有真实调用能力，当前模型不得声称已调用 HTR 或独立 Worker。开发者必须在实际 HTR 宿主中逐项验证这些能力；没有真实执行回执时，明确标为 instruction_only/unavailable，不得宣称已接通。
