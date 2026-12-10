# 从 BD 的问题到 HTR 的汇报判断

用 [report_handoff.py](../scripts/report_handoff.py) 把一项具体调查交给专业分析，再把答复送回原问题。业务判断、义务和修订保存在同一个 Run 的 semantic 中。消息登记为该 Run 的 Artifact。可按 [BD 工作合同](../knowledge/business-discovery/contracts/bd-htr-context-handoff.md)理解角色，按[只读论证复审](../knowledge/business-discovery/tools/discovery-review.md)回看业务判断的证据与变化。

BD 交给 HTR 的可见正文逐项使用疑问句。对同一份试点材料，成本核算可能要问“岗位或合同的哪一笔支出随工时变化了？”，劳动组织可能要问“原经办人的工作里有哪些转到了复核岗？”。HTR 沿两问各自的证据位置核对答案，再判断这些事实合起来支持什么决定。用汇报人的口吻向听众说明有据的判断、限定和未决事项。

## 发出第一项调查

收到答复或反证后，按[追查它改变了哪句话](#追查它改变了哪句话)复核认识与实际稿件。

在已安装的 HTR 目录下执行。将 RUN 换成实际 Run 路径，message.json 放在工作目录中。先用 baseline 取得 run_id 及基线的三个值，用 contract challenge 取得可编辑的完整样例，替换示例 ID、引用、范围和问题。

~~~text
python scripts/report_handoff.py baseline RUN
python scripts/report_handoff.py contract challenge
python scripts/report_handoff.py check RUN --input message.json
python scripts/report_handoff.py record RUN --input message.json
~~~

下例的 claim 和 obligation 需已在 Run 登记。subject_refs 表达正在讨论什么，proof_refs 表达需要证明什么。source_refs 的 locator 标出正文位置，调查尚未取得材料时可以是空数组。

~~~json
{
  "protocol": "bd-htr-handoff/1",
  "type": "challenge",
  "message_id": "time-savings-01",
  "run_id": "pilot",
  "baseline": {
    "run_record_sha256": "<取自当前 baseline>",
    "inputs_sha256": "<取自当前 baseline>",
    "semantic_ref": "<取自当前 baseline>"
  },
  "subject_refs": [{"id": "claim-pilot", "revision": 1}],
  "proof_refs": [{"id": "obligation-benefit", "revision": 1}],
  "source_refs": [],
  "scope": "A组，本季度，以实际支出计",
  "reply_to": null,
  "payload": {
    "question": "A组试点前后的总工时怎样变化，哪些变化能追溯到实际支出？",
    "decision_impact": "决定是否将试点收益用于支持全面投资",
    "success_condition": "同一期间和主体的工作量可以追到相应支出",
    "acceptable_evidence": ["试点前后的支出明细、岗位或合同安排"],
    "disconfirming_evidence": ["支出仍固定或新增复核成本抵消了节约"],
    "resolved_parts": ["业务已确认试点时间"],
    "reopen_reason": null
  }
}
~~~

check 只读，record 沿 [Run 版本写入器](../scripts/report_versions.py)登记原始消息字节，返回 artifact_ref。在这个例子中是 handoff-time-savings-01@1。写入只记录消息及其精确依赖，不选定版本，不创建 Check，也不改变 semantic 中的任何判断。

## 接回专业答复

分别用 contract work_order、contract answer、contract review 和 contract audit 取得各自的完整 JSON。每封新消息使用新的 message_id 和当前 baseline。reply_to 复制上一封相关消息返回的 artifact_ref。其 scope 须一致，subject_refs 与 proof_refs 可以取父消息的子集。一个问题可拆成若干专业工作单或局部答复。另一项调查即使文字近似，也需引用它自己的消息和义务。变更决策范围时从新的 challenge 开始。

| 消息 | 回复对象 | 应由作者形成的内容 |
|---|---|---|
| challenge | 首次为 null，重开时指向 review | 问题、决策影响、检验标准、可接受的支持与反证。重开要说明理由。 |
| work_order | challenge | 单一目标、专业方法及适用理由、缺失条件、最小上下文、权限、预算、交付合同和隔离记录。message_id 是工作单身份。顶层 source_refs 是允许读取的来源，subject_refs 和 proof_refs 是允许使用的认识对象。 |
| answer | challenge 或该 challenge 的 work_order | 对每个 obligation_ref 单列回答状态、信息性质、依据和推导。method_execution 交代实际使用的输入、执行过程、已满足或缺失的前提。保留假设、反例、计算、未知、限制与实际提问。各证据 locator 必须出自本封 source_refs。 |
| review | answer | 对纳入本次复审的每个义务给出处置和理由，点明过度声称、新问题与下一步。收窄投资判断时，另沿 semantic 提交流程追加主张版本，引用实际采用的答复或义务版本。 |
| audit | review | 已实际独立执行时给出宿主回执、原始来源、方法与计算复核、发现和有范围的 Check。尚未执行用 not_run。 |

例如本季度只发现工时减少，尚未发现人工支出降低，answer 可将信息记为 estimate、状态记为 partially_answered，引用工时表的具体行。review 可保留节时结论，把现金兑现义务记为 open，向实际掌握岗位或合同调整的人取证。某组支出未改变属于有来源的观察，在其范围内可能构成对降本主张的反证。

回复专业工单的 answer，其全部 source_refs 须位于该工单声明的 source_refs 内，逐项核对 ID、revision 与 locator。新增来源或要读取同一文件的其他位置时，Parent 应核实已有授权，另发包含所需范围的工单。直接回答 challenge 时，Parent 可以纳入已获授权的新材料。

## 执行回执与版本

专业工作单适用于需要独立完成的专业判断、取证、计算或交叉复核。Parent 先查现有资料，再决定是否需要派发。用户独有的事实或取舍须由用户回答。工作单列出允许的工具和具体来源，Worker 只能向自己的产物区写入。消息检查与登记由 Parent 执行。真实工具权限、隔离和派发由宿主提供。

work_order 中的 isolation 可声明 instruction_only 或 unavailable。声明 verified、或在 audit 中记录已执行的结果，需要宿主产生并通过既有 Artifact 登记的本地回执。其 protocol 为 bd-htr-execution/1，purpose 为 specialist 或 audit，包含 run_id、本次 message_id、target_ref（被回复的 challenge 或 review）、scope、不同的 host_context_id 与 worker_context_id。

controls 分 conversation、peer、memory、write、tools_sources 五项记录。例如一项可以写成 `{"status":"verified","mechanism":"宿主以独立会话启动审阅者","evidence_ref":{"id":"host-log","revision":1,"locator":"session-start 事件 34"}}`。每项 status 分别取 verified、instruction_only 或 unavailable，mechanism 说明实际措施或缺失的保证。verified 需要独立于回执、具备内容哈希的本地 Source 或 Artifact，并能定位其中的执行证据。其他状态可用 null。整体 verified 与审计通过要求五项均有相应证据。验证器检查结构、引用、范围和字节，宿主对执行记录的真实性负责。

audit 的 pass 和 pass_with_conditions 还须在相同 scope 有覆盖每个 subject 精确版本的通过 Check、可定位的来源和方法审查，存在同范围未通过 Check 会拒收通过结论。条件通过另需列明条件。审计消息记录已发生的审查，不产生新 Check 或业务批准。

实际执行审计的宿主回执另含 audit 对象。它记录审阅者返回的 subject_refs、proof_refs、source_refs（含 locator）、check_ids、result、method_review、calculation_review、findings 和 conditions。Parent 转交时须保留该范围、结论、意见和条件。可用登记好的回执校对转述内容，源记录的真实性由提供回执的宿主负责。

同一 Run 中已成功登记的同一 message_id 和相同字节可安全重试。相同 ID 换内容会被拒绝。已有新证据或输入指纹改变时，先重新读取当前 Run，对照前后变化，再生成新消息。跨 Run 交接需要使用实际目标 Run 中已登记的对象和新的调查关系。

对 BD 发出的 challenge 和 review，`check`、`record` 的返回值 `questions` 是可直接交给 HTR 的提问正文。无新增问题的复审返回空数组。源位置、已有解答、处置和未决状态按同一信封及精确引用取用。HTR 给 BD 的专业答复仍按 answer 的事实性质、范围和依据保存。

重试得到 already_registered 与 historical_registration_only 时，问题属于已登记的历史版本。旧信封含陈述式问题时返回空问题数组和 `question_status: author_question_needed`。保留旧字节，作者重拟本场问题后用新基线和新消息 ID 交接。程序核对书写形式和引用，专业维度是否充分、问题是否预设答案，由作者结合来源与实际决定审视。

## 追查它改变了哪句话

从答案指出的材料位置回到原主张。结果可能支持原判断、缩小它的范围、揭示另一个解释，或只解决取证问题。当这次核对影响汇报时，在原主张或义务的新修订中写清所得及理由，`uses` 引用本次登记的答复或复审，也可以引用已采用该答复的义务。维持原结论也可记录新查到的根据。论据不足就把仍待回答的关系交还 BD。登记成稿时，用既有 [versions register](version-lifecycle.md) 的 `--uses ID@REV` 指明该稿实际采用的判断版本。

~~~text
python scripts/report_handoff.py trace RUN --message handoff-answer-01@1
python scripts/report_handoff.py trace RUN --message handoff-review-01@1 --report report@2
python scripts/report_handoff.py trace RUN --message handoff-review-01@1 --report report@2 --build-dir built
~~~

替换成该 Run 实际登记的 ID 和版本。对照 `original_records` 的原文或定位、`answers` 各条结论及来源。结合 `answer_context` 阅读整封答复的方法前提、假设、异议、限制与未知，再核对 `answer_disconfirming_refs` 的反面材料。`reviews` 保留复审对各项义务的处置、指出的过度主张、追问和下一步。按答复查时纳入直接回复它的已登记复审；按复审查时，返回该复审涵盖的答复条目，整封答复共用的限定及反面材料仍按原范围呈现。

`followups` 列出同一主张或义务的后续版本。每一版只列一次；其 `adoptions` 按消息保留通往所选答复或复审的 `uses_path` 和对应的原判断版本。阅读作者记录的原文、适用范围和修订理由，判断证据是否支持保留、收窄或撤回。`followups` 为空只说明登记资料中没有查到这样的依赖链。独立成立的新主张、没有明确引用的处理和历史上漏记的采用，需要按材料另行核实。

指定汇报版本后，`report.artifact_locator` 定位该文件。`direct_subject_uses` 区分其直接引用的是原版本、可追到答复的修订，还是同一对象的其他版本。它为空时可核该稿引用的中间产物，再查看实际稿件。打开文件核对对应段落或页面中的措辞、期间和限定。文件级采用、某页实际讲了什么、听众怎样使用这项认识，各有不同的证据。

对由包内引擎计算构建并登记的 PPTX，将 `built` 换成该版的构建目录。另需保留导出时生成的 `.final-binding.json` 对象绑定文件。命令按 Run 中该修订保存的 PPTX 字节核验导出回执、对象绑定和内容诊断。即使原交付位置后来换了文件，查询仍以 Run 的快照为据。回执错版或字节变化时，命令报错。

`report.page_trace.pages` 列出本稿各页及其绑定覆盖情况。`usages` 按页和节点给出编译器记录的全文、来源角色和精确引用。能定位到 PPTX 的原生文字对象时，`pptx_wording` 同时给出从成品取出的原文和比对结果。对象地址或原生文字无法确认时，该项保留相应状态。

核对旧判断时，先看目标版本属于原判断、可追到答复的后续修订，还是同一对象的其他版本，再看该节点把它当作正文主张还是证据。直接引用答复、复审或它们所据来源的节点也可定位。`handoff_evidence` 保留答复和复审使用的来源位置。一页引用了同版台账，仍须比较双方的行号、期间及具体措辞。没有消息绑定的页面要打开原稿阅读，空结果无法排除未绑定的转述。听众如何理解及其业务效果须另行取证。

在同一来源版本上，`handoff_location` 标出页上的定位文本与交接记录相同、写法不同或页面未给定位。文本相同时，`matching_evidence_indices` 指向 `handoff_evidence` 中相应条目的下标（从 0 起）。`answer_source` 和 `review_source` 是整封消息列举的来源；具体哪条义务的答复采用了该处材料，要看带 `obligation_ref` 的 `answer_evidence`。即使定位写法相同，作者仍须核对页面是否忠实转述了原材料。

## 用登记的业务材料准备汇报

正式汇报从登记材料里取出听众要知道的事实、判断和条件。作者安排它们在页上的位置和读序，再把采用的确切版本绑定到相应文字。分析复核需要逐条检查模型关系时，可另生成展示节点、连线和引文的查证图。[正式稿与复核图的制作方法](bd-logic-pages.md)

### BD → HTR 视觉映射与曲线克制约定

BD 输出的主要矛盾、因果反馈或阶段演进建议交接给 HTR 时，须按论证结构映射图型，**不得默认要求画曲线**：
- **主要矛盾拆解（MECE 树）** → 优先映射到正交总线的 `ui.issue_tree`（不用曲线）。
- **唯一症结直指唯一破局动作** → 仅在整份汇报最具转折意义的 **1 页**允许采用 `ui.organic_split_focus`（有机 S 曲线分隔 + 贝塞尔视线牵引）。
- **系统增强/恶性反馈回路** → 仅在存在真实 `+/-` 闭环反馈机制时采用 `ui.causal_loop`；普通步骤与审批流一律使用正交 `ui.step_sequence` / `ui.bpmn_gateway_flow` / `ui.triage_flow`。
- **概念原画与插画介入边界** → 仅当 BD 结论涉及抽象技术/业务机制、物理空间改造、核心支柱具象化或战略愿景定调时，才建议 HTR 选用 `ui.editorial_split` / `ui.annotated_illustration` / `ui.spot_card_grid` / `ui.hero_backdrop`；凡属财务对账、经营指标趋势、风险审计或审批表单，一律保持量化图表、核算表或原样单据，不得用概念插画替代证据。
- 完整曲线与 SVG 原画选型、全稿配额及工程画法契约见 [PPT 交接约束 · 曲线克制与选型规范](ppt-handoff.md#曲线克制与选型规范何时用用哪类怎么画禁用场景) 与 [AI 手画 SVG 原画与插图使用与排版规范](ppt-handoff.md#ai-手画-svg-原画与插图使用与排版规范)。
