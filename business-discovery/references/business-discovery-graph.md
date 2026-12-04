# 分析路线与认识底稿

BD 给用户与 HTR 的默认图称为分析路线。每个业务节点都是作者提出的完整疑问句。箭头表示回答后一个问题所需的前提；各自成立的线索可以并列，存在证据依赖的分支才相连。例子见[BD工作过程](../knowledge/business-discovery/workflow.md#从工作过程形成当前分析路线)。

路线背后的同一份可修订底稿保存现实活动、人的目的、问题解释、资料、条件、反证及认识变化。用户可以从一个环节查看为何分析、采用什么方法、已得到什么、还有何种限制，也可以展开事实与论证之间的详细关系。图在调查过程中形成和更新，不等到汇报定稿才补画。这里的分析暗线保存可共享的理由、依据、方法选择及认识变化，不是模型私有的逐字推演。

图的认识价值取决于其内容。把资料中的几个词连起来尚未解释业务；给箭头标上因果也没有证明因果。分析者需要说明关系在什么条件下成立、如何得知、哪些反证仍在以及改变什么会使判断不同。底稿允许事实、解释、调查和对问题本身的重定义相互关联；没有规定必须经过哪些理论视角或每次生成几种图。

## 一份认识，不维护平行真相

复用 Run 0.1 的 `sources` 和 `semantic.nodes`。`id/revision` 标识确切对象版本；关系或论证也可以成为有身份的节点，从而记录“事实没有变，但原来的推导改变了”。完整底稿闭包由明确的 BD context/focus/next 引用及其精确关系派生，默认路线从这个闭包投影，不由最大 revision 或最大检查点目录决定。

`links` 声明业务或论证语义；`uses` 表示当前对象实际依赖的精确输入版本，方向为消费者到输入；Task `prerequisites` 则约束执行先后。它们不能相互代替。对一项判断有实质作用的条件和反证也是输入。依赖遍历提示哪些对象需要复核，不会自动撤回、重算或认证判断。本页给出BD使用的精确分析记录合同，文件发布与恢复沿[状态合同](business-discovery-state.md)执行；业务工作过程见[BD工作过程](../knowledge/business-discovery/workflow.md)。

## 显式建立本次分析路线

采用现有 `kind: "analysis_step"`。新写入的 `text` 直接写一条完整的业务疑问句，如“把补录和返工计入后，两期每百单的总工时怎样变化？” 证据、可能的回答与限定写在底稿中。环节间用既有 `links` 指向精确 `target`，`type` 保留该依赖的含义。前提问题指向需要它的后续问题，发现反例可以返回调查。实质论证仍在底稿核实。

路线入口须由当前 context 的 `links` 直接指向 `analysis_step`，或在当前 focus 等前沿中明确列出 `analysis_step`。默认图从这些精确入口沿步骤之间的 `links` 遍历；`uses`、record 引用及一般事实关系只扩展底稿，不扩展前台路线。因此新步骤可以引用旧步骤作为修订依据，而不把旧路线重新铺到默认图中；只有明确的路线入口或步骤链接才能让它再次出现在前台。事实或旧步骤不会因同名、最大版本或位置接近而自动加入；缺少路线时由回执指出当前尚需补写问题，原有底稿继续可读。一般 `obligation` 仍可登记下一步调查，不会未经说明就变为路线节点。

环节通过既有 `record.purpose/method/reason/scope/outcome/revision_reason` 保存认识目的、实际方法及选择理由、范围、当前所得和修订依据；它所采用的资料、条件、异议用精确的 `record.input_refs/condition_refs/counter_refs` 连接底稿，并同时列入 `uses`。计划中的前后关系只写 `links`，不伪称尚未形成的结果已是实际输入。论证仍由下面的 argument 记录表达，不能用路线箭头代替根据。

路线不是 Agent 的执行 Task DAG：没有自动执行、排程或完成推断，认识返回可以形成环。`semantic.status` 沿用证据状态，不冒充任务完成状态，因此默认路线盒子不展示它。实际推进情况和所得写入 `record.outcome`，在工作底稿的环节详情中说明；底稿保留原始证据状态。

## 可选分析记录合同 0.1 与 0.2

节点仍有既有 `id`、`revision`、`kind`、`text` 或 `text_ref`、`uses`、`links` 等字段。可选 `record` 独立版本接受 `"0.1"` 或 `"0.2"`，后者在原字段上增加可选的 `proof_obligation`、`inquiry`、`argumentation`；旧节点无需补写或自动迁移。已声明的扩展必须通过校验，未知字段或版本会被拒绝。它描述分析产物，既不枚举哲学方法，也不保存预写问题分支。版本为字符串；缺失、空值、其他类型或未知版本均无效。

`purpose`、`method`、`reason`、`scope`、`outcome`、`revision_reason` 为可选非空文本。分别可承载认识目的、实际采用的方法、选择理由、范围、实际所得与修订依据；只写当前有意义的内容，无须逐节点填满。

`input_refs`、`condition_refs`、`counter_refs` 为可选精确引用数组，分别声明资料、成立条件与反证/异议。每个引用以 `id` 和正整数 `revision` 定位，可有非空 `locator`；数组内不可重复。所有这些实质输入须同时存在于所属节点的 `uses` 中，不能自指。

论证使用三个同时出现的字段：`premises: {"mode": "all" 或 "any", "refs": [...]}`、`conclusion_ref`、非空 `warrant`。前提数组不能为空、不可重复，必须为实质输入。`all` 表示共同前提，`any` 表示所声明的备选支持。工具将它们画成明确的 AND/OR 论证节点，保留推导根据；无论哪种组合，结构合法均不证明推导充分。混合组合通过中间主张及多个论证节点表达，不引入表达式语言。

`conclusion_ref` 是指向一个语义结论对象的结构引用，不是本论证的输入，不能出现在该论证的 `uses` 中。结论采用此论证时，结论的 `uses` 必须包含此论证的精确版本。这使前提改变能够沿“前提→论证→结论”的消费者索引定位需复核对象。一个主张可以使用多个论证；结论暂不采纳的候选解释可作为普通 hypothesis 保存，不用伪造已采纳的 argument。

### 0.2 的证明义务、调查与论证支撑

`proof_obligation` 只属于 `kind: "obligation"` 节点。声明时须同时给出四个字段：`type` 为 `factual/causal/comparative/normative/quantitative/feasibility/procedural/risk` 之一；`materiality` 为 `critical/material/non_critical` 之一；`blocking` 为 JSON 布尔值；`success_condition` 为非空文本。类型区分要证明什么，不替代针对现实问题的论证。`blocking` 是对有关判断的声明，相关范围及依赖应由 `record.scope`、目的和精确关系说明；程序不把它变成阻断全部工作的统一 Gate，也不判断完成条件已经满足。

`inquiry` 同样只属于 `obligation`。声明时须给出非空文本 `question`、`purpose`，以及 `status`、`priority`。`status` 接受 `identified/issued/answered/evidence_pending/resolved/unavailable/waived`；`priority` 接受 `critical/high/normal/low`。可选 `owner` 是非空责任方文本，`evidence_requirements` 是非空文本组成的数组，可以为空。它保存本次真实调查的问题及其意义，不是场景题库。

针对已有判断的质疑可带 `inquiry.subject_refs`，每项指向一个确切的 claim 版本。以 `inquiry.response_refs` 标记实际收到的答复来源、产物或 finding，可用 locator 定位答复原句或附件段落。这两个可选字段一旦给出均须为非空、无重项的精确引用数组，条目须同时列入本义务的 uses。局部答复仍可处于 evidence_pending。反面证据沿 counter_refs 登记。补充答复追加义务修订，判断依据改变则追加主张修订并引用所采用的义务版本。只有依赖这个未知的主张范围会受影响。

问题实际呈现给用户后才能记为 `issued`；得到回答不等于已经解决，记录 `resolved`、`unavailable` 或 `waived` 时应说明依据、边界或留下的风险。程序只验证这些声明的形状、枚举和已有精确引用，不能确认用户真的见过问题，也不能判断回答足够或问题确已解决。没有必须逐级经过的状态机，状态调整通过追加节点版本留下原因；调查状态不会改写语义证据状态或自动生成通过的 Check。

`argumentation` 用于已经具备完整 `premises/conclusion_ref/warrant` 的节点；须给出非空 `scheme_id` 和由非空文本组成的 `critical_questions` 数组，可选非空 `qualifier` 及精确 `backing_refs` 数组。`scheme_id` 是开放的论证模式标识，程序不根据名称选择推理方法或证明它适用；关键质疑可为空，程序不预设条数，也不因填满就认定论证充分。`qualifier` 保存结论限定，`backing_refs` 保存推导根据的支撑，不能只把根据写成一个不受追踪的名称。

每个 `backing_refs` 引用沿用实质输入规则：确切 `id/revision`、可选非空 `locator`，数组内不重复、不自指，并须同时列入该节点的 `uses`。闭包保留所引用的旧版本；支撑更新会沿已有消费者索引提示论证和结论需复核，不自动换成最新版本或重算结论。完整关系图显示“推导根据的支撑”关系，默认分析路线仍只依显式 `analysis_step` 及其 `links` 展开。

以上对象均不接受未声明字段，且不能写入 `record.version="0.1"`。采用 `0.2` 不要求同时填写全部对象；未采用的字段应省略，空对象不能代替其必填结构。现有记录可以继续保留 `0.1`，与后续明确追加的 `0.2` 节点共同保存。

### 0.2 的主矛盾工作假说卡、反事实分岔门控与条件化收束

- **`contradiction_frame`**（仅属于 `kind: "contradiction_frame"`）：必填 `epistemic_status`（`working_hypothesis/revised_hypothesis/supported/falsified`）、`mandate_scale`（`decision_owner`、`decision_question`、`scope_boundary`、`pass_or_veto_threshold`）、`candidate_principal_contradiction`、`why_it_governs_others`、`competing_explanations`（至少 2 条含唯一 `id`、`claim`、`decision_effect`）、`falsifying_observation` 与 `context_ref`（精确指向 `kind: "context"` 且列入 `uses`）。
- **`fork_gate`**（仅属于 `kind: "analysis_step"`）：必填 `role`（`scoping/kill_switch/terminal/deferred_detail`）与 `decision_flip`（`if_A_then`、`if_B_then` 非空）。`role` 为 `kill_switch` 或 `terminal` 时必填 `frame_ref`（精确指向 `contradiction_frame` 且列入 `uses`）；`kill_switch` 必填 `targets_explanation_split`（至少 2 个存在于所绑定 `contradiction_frame.competing_explanations` 的 ID）；`terminal` 必填 `binds_decision_question`（须与 `mandate_scale.decision_question` 一致）。`obligation.record.inquiry` 亦可选携带 `targets_explanation_split` 与 `decision_flip`。
- **`open_fork`**（仅属于 `kind: "unknown"` 或 `"obligation"`）：当知情人暂无法回答核心分岔时，登记 `frame_ref`（列入 `uses`）、可选 `question_ref`（列入 `uses`）、至少 2 条 `branches`（`condition` + `conclusion_effect`）、至少 1 条 `minimal_evidence_checklist`（`ask_who` + `check_what`）与 `status`（`open/resolved_to_branch`）。
- **聚焦门控与 `focus_review`**：在启用 `bd.frame_ref` 或含上述节点的聚焦 Run 中，`publishable_route` 与 `focus_review` 强制核验：① `frame_ref` 存在且其 `context_ref` 等于当前 `bd.context_ref`（换委托不重立假说则直接报 **`stale_mandate`** 阻断 `ready`）；② 每条公开问句携带有效 `fork_gate` 且无 `deferred_detail` 混入首轮路线；③ 非纯定界路线须有终点问句绑定 `mandate_scale.decision_question`（不匹配报 **`needs_terminal_binding`**）。历史未建假说卡的 Run 保持兼容读取，同时在 `focus_review.status` 中显式报告 `missing_contradiction_frame`。

### 可修订的业务关系

一项需单独修订的业务关系可用 `record.relation: {"from_ref": {...}, "to_ref": {...}, "type": "有实际含义的关系"}`。起终点是结构引用，不自动计入输入依赖；其真实依据和条件另以 input/condition/counter refs 及 uses 声明。渲染器以关系节点连接起终点，保存关系身份。轻量 `links` 仍可用于一般语义关联。

除本节声明字段外，record 不接收任意数据；但方法和关系含义使用开放文本，不能借结构校验建立场景路由。证据状态沿既有合同；记录方法或图生成成功均不授予 `verified`。

## 图与底稿怎样保持同源

共享 [discovery_graph.py](../scripts/discovery_graph.py) 是无模型、无网络的结构校验与投影模块，由已安装 BD 的状态 CLI 调用。普通汇报和审计可读取共享合同，不要求另一个包安装在相邻目录。

正常运行 `discovery_state.py view RUN` 可生成面向用户的 `discovery.md`、`discovery.mmd`、`discovery.svg`、`discovery.html`。交付前检查 `question_output.status`。就绪时公开业务内容只有原样问句和连接。另生成的 `discovery-ledger.md`、`discovery-ledger.html` 是供核源使用的工作底稿。开头将当前委托的记录或正文定位与本版实际发表的问句并列。作者可从原委托反读到问题的终点，辨明哪些答案能改变本场判断，以及哪些问题仍可沿用。若起点就记错了，回到用户原话或原始资料核对。

作者在某问的 `uses` 中直接采用 `kind=context` 的精确版本，便能从底稿和回执的 `mandate_review` 找回这个选择。`context_ref` 是当前指针，`questions[].question_ref` 是发表的问题，`context_inputs` 逐条标出当前委托（`current`）、同一标识的较早或较晚版本（`earlier_revision`、`later_revision`）或其他委托标识（`other_context`）。空数组表示该问未直接记录这类输入。跨委托沿用的事实与前提仍可保留，连线、间接依据及版本新旧均不能证明这次提问是否恰当。委托的工作记录留在底稿，交给读者的公开图仍只展示问题及其依赖。

SVG 用有向关系的强连通分量分层：前置关系自上而下，分支可并列，汇合指向同一环节，认识返回保留为有向回边。图层位置没有证明或调度先后的额外含义。它支持循环，复杂图仍可能交叉和滚动，不是完整图形编辑器或因果计算器。

在底稿对照中点开委托、问句或其输入版本，可以回到该对象的记录。委托直接采用了来源快照时，底稿列出快照位置及已声明的引用定位，便于核对委托人原话和作者对委托的记录。

底稿从当前关注集合沿精确 uses、links 和 record 引用闭合，含条件、反证和未决。旧陈述式路线可按原版本查看底稿。当前路线缺可发布的问句时，按回执中的版本标识定位，在原真实业务语境下重新提问，以新修订和更新后的入口/连线另存。补齐前保留资料缺口。

Run 与 semantic 的指纹用于复取同版记录。底稿保留当时的文本、引用、证据状态与范围；单独交付的问题图只表达提问及其依赖。text_ref 的原始材料按引用定位，作者负责从中形成可公开的问题。

图是派生视图，修改图文件不修改认识。用户纠正某条关系后，分析者核对材料、追加相应节点版本、显式更新依赖及当前引用，再重新生成图。事实更新、关系修订和框架改写均可记录；程序不自动推断本次属于哪种变化，也不要求全图重建。

## 认识历史与边界

认识变化由已发布 checkpoint 的 `change` 与不可变节点版本保存。阅读视图沿当前 checkpoint 的 `previous-run.json` 指针向前追溯，显示每次修改原因及 changed_refs，不扫描孤立目录。链缺失、循环、检查点不连续、修改记录不合法或不可读会明确报告。`complete` 只说明这条前驱链及修改记录到达了明确起点，不表示历史业务事实、每个旧对象的完整内容或来源现状已重新审计；输出同时声明这个范围，不能把只有当前图说成完整分析历史。

当前导出保存当前 Run 的依赖闭包及当前 checkpoint manifest，不复制完整前驱链；交接清单明确 `history_included=false`。导出后可重新生成当前图，历史缺失会如实显示。图和底稿一旦作为 Source、Artifact、notes 或其他被读取的正式依赖注册，状态 CLI 不覆盖它们，需保留明确产物版本。

共同检视图可以暴露缺口，但图本身不是独立审计；生成的 SVG 也不等于已经接入 PPT 原生可编辑图形。进入正式汇报与 PPT 仍由各自实际工作流及制作约束承接。
