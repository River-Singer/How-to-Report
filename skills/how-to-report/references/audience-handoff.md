# 从 BD 的认识到听众要做的判断

从本场已确认的职责出发，请听众完成一个具体判断。采购负责人要决定是否要求供应商补作履约说明，站点负责人要找到下一次核查的原始工单。二者可以使用同一次调查，决定和解释顺序各有侧重。适用的行业判断按[领域实务索引](../knowledge/domain-practice/index.md)读取。

## 采用精确来源并绑定实际画面

1. 采用原 Run 的主张版本，并读取它依赖的判断范围、规定、实际观察、相反材料、候选解释和未解义务。保留原始证据定位。合同约定一天恢复，只能确立基准。甲站本季八次故障中六次达标、两次超时，可据此要求核查。系统登记延迟仍是一项有待原始时间戳检验的解释。换听众时这几个事实和证据身份一起保留。
2. 在 `brief.audience` 写本场听众，在 `page.job` 写这页解释什么，在 `design_brief.audience_move` 写听众读完能作出什么判断。在 `design_relation` 交代画面需要呈现的比较或依赖。先选适合阅读顺序的结构，再从 Storybook 取能承载内容的模板。领域名称本身无法确定画面。
3. 从所选设计的实际字段映射取得文字节点 ID。主消息使用 `semantic_ref` 绑定作者来源和 Run 节点的精确版本。使用 `wording: verbatim` 可按字校核，对受众改写则用 `adapted` 并复核含义。每项支持消息采用版本化 Run 精确引用，或已绑定文件字节的 `evidence_refs`。确认的组织背景须有独立于职称推断的来源。
4. 在已有 `design_brief` 中加入以下可选字段。实际消息、来源与渲染对象沿原合同引用。

```json
{
  "audience_handoff": {
    "claim_node_id": "pilot--title",
    "design_relation": "将合同约定和现场样本并列，显示两个超时例外的核查意义",
    "disclosures": [
      {"role": "rule", "node_id": "pilot--items-0-title"},
      {"role": "counterevidence", "node_id": "pilot--items-0-body"},
      {"role": "qualifier", "node_id": "pilot--items-1-title"},
      {"role": "alternative", "node_id": "pilot--items-1-body"},
      {"role": "open_question", "node_id": "pilot--items-2-title"}
    ]
  }
}
```

还可分别用 `observed_fact` 和 `confirmed_context` 指明实际观察和已确认的共同背景。只声明本案实际采用的项目。启用交接的页会核验同页消息、精确来源、主张及其直接论证记录中的条件和反证引用、主张直接采用的候选解释和尚未解决的义务。仅以自由文本表达的限定仍须由作者识别并纳入。跨页论证可沿原消息合同链接前后页，完整的同页交接用于听众在这一页就需要这些限定的情况。[作者来源与消息合同](ppt-production-inputs.md)

### 重现同一主张的两个受众版本

在安装包的 how-to-report 根目录执行。下列命令写入新目录，全部使用合成材料。两个版本分别使用 Storybook 的三列对照和三行核查设计。

```powershell
$example = Join-Path $env:TEMP ("htr-audience-" + [guid]::NewGuid())
python references/examples/audience-handoff.py --output $example
python scripts/report_engine.py build --input "$example/procurement.json" --output "$example/procurement-build" --pptx "$example/procurement.pptx" --geometry-policy computed
python scripts/report_engine.py build --input "$example/operations.json" --output "$example/operations-build" --pptx "$example/operations.pptx" --geometry-policy computed
```

在每个构建目录的 `content-diagnostics.json` 核对 `pages[].message_contract.audience_handoff` 的受众、页任务、主张、披露和 `actual_design`。同页 `messages` 给出实际输出的文字与精确证据，`engine-receipt.json` 给出模板来源和计算回放记录。核对标题和五项披露的语义版本一致，再看采购与运维的顺序、模板和下一动作怎样改变。设计回放和可见文字核对可以发现漏装和错绑。语义正确性和实际听众能否读懂仍要用反馈判断。

## 从真实回读中找出材料缺口

先只交给读者当前听众可见的材料。请对方用自己的话说出规定、这次实际发生的情况、例外和需要作的决定。保存其原始反馈，再补上对方在本场确实共知的背景以及确认来源。第二次问哪些判断随之改变、哪些事实仍须正文交代。第三次请同一读者在相同证据下试作这个决定，给出理由、所需追加材料及谁承担后果。各阶段保留收到的反馈，不把委派、建议或作者预计的回答登记为已执行。[两次阅读与决策演练](../knowledge/business-discovery/operators/stakeholder-viewpoint-review.md)

可用只读工具 `python scripts/audience_readback.py --input review.json` 核对实际材料与收到的回读文件。输入的每项文件引用使用本地路径和完整文件 SHA-256。一个回读包只对应一个冻结材料版本、一位读者和一个决策任务。

```json
{
  "version": "0.1",
  "audience": "采购履约负责人",
  "decision_task": "决定是否要求补充履约核查",
  "material": {"path": "procurement.pptx", "sha256": "<材料文件 SHA-256>"},
  "context": [{"confirmed_by": "已确认本场背景的材料提供者", "evidence": {"path": "confirmed.txt", "sha256": "<已确认背景材料 SHA-256>"}}],
  "responses": [{"path": "cold.json", "sha256": "<实际回读文件 SHA-256>"}]
}
```

读者或记录人将真实回答存为 JSON。首份 `cold.json` 示意结构如下，`finding` 填实际返回的原话或经标明的记录。读者种类可为 `participant`、`independent_reviewer`、`author`、`simulation` 或 `fixture`，使用其真实身份。

```json
{
  "stage": "material_only", "reader": "实际读者标识", "reader_kind": "participant",
  "audience": "采购履约负责人", "decision_task": "决定是否要求补充履约核查",
  "material_sha256": "<同一份材料 SHA-256>", "context_sha256": [], "prior_response_sha256": null,
  "finding": "<实际回答>"
}
```

其后两份的 `stage` 依次为 `confirmed_context`、`decision_rehearsal`，沿用相同读者、材料、听众、任务，并分别写入上一步反馈文件的 `prior_response_sha256`。两份的 `context_sha256` 都按所给顺序列出实际共知材料哈希，没有新增材料可用空数组。工具逐个打开文件、核对范围与顺序。缺失的阶段显示 `not_recorded`。实际反馈和本地核对结果可随现有 Run 的 review/audit 工件保存。文件一致性无法验证读者独立性、复核资质或业务批准，另保留宿主实际执行记录。
