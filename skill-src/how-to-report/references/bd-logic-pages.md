# 把 BD 的调查所得写进 PPT

## 面向业务听众制作正式稿

读本次 Run，把听众要决定的事、现有证据能说明的范围、仍会改变决定的未知弄清楚。由汇报人写标题和正文。两个同单位的数也可能代表不同性质的事项，例如年度清单金额与附条件的单项估算。把各自的口径放到对应数字旁，读者才能判断会议要审议哪一项。对于一项真实流程，可以把办事人、动作和授权分支画在一起。每页选择什么表示，取决于读者需要看见哪种业务关系。

在包外工作目录用 `atoms` 取普通作者工程，编写 `draft.author.json`。用 `layout` 树自由安排页上的富文本、表格、数据图和示意图。把需要追溯的主张或条件写进持久文字节点，通过这页的 `design_brief.messages` 将节点与原始记录联系起来。以下是一条消息的结构；请换成本场真实的页面节点和确切语义版本。材料节名等定位可以随对应的 `evidence_refs` 一起保存。[页面文字绑定](ppt-production-inputs.md#可选沟通合同与实际页面文字)

```json
{
  "node_id": "headline",
  "role": "primary",
  "claim_kind": "recommendation",
  "wording": "adapted",
  "semantic_ref": {
    "source_ref": {"id": "logic-run", "revision": 1},
    "target_ref": {"id": "proposal", "revision": 1}
  }
}
```

下面的两条命令在同一工作目录执行。`report-author` 读取选定模型和已编排的稿件，写入冻结的 Run 来源。请把 `logic-run` 这个来源名留给该命令。重复 `--model` 可采用同一 Run 的多个模型。修订时使用新的输出路径。使用自有图形资产时，两条命令可用 `--assets` 指向同一资产目录。

```powershell
python "$skill/scripts/report_engine.py" report-author --run ./run --model ./argument.json --model ./decision.json --input ./draft.author.json --output ./author.json
python "$skill/scripts/report_engine.py" build --for-audience --geometry-policy computed --input ./author.json --output ./built --pptx ./report.pptx
```

`--for-audience` 在构建前检查作者工程的用途。若提示误用了模型复核稿，回到该稿所据的 Run，用本场汇报的正文和组件编写正式作者稿。打开导出的投影片，先遮住备注，沿标题、主体、局部说明依次读。听众能否说清请求、根据和仍待核的事项？例如两笔钱都出现在页上，还要看能否分清本次申请额与尚未承诺的支出。回读有歧义的字句，检查主张旁的证据和条件，再调整组件与强调。正文采用实务称谓，来源给出读者认得的材料名与位置。作者工程保存模型版本与引用。

## 核对业务模型的节点、关系和依据

分析人员明确需要检查推导或展示模型时，`logic-author` 可以制作可编辑的复核图。过程图展示办理次序，决策图展示选项与条件，论证图展示前提、推导和结论。每个模型可按需要选择摘要、分析说明或依据核对。面向调查对象的疑问句路线图沿 BD 工作过程维护。

在安装包外准备 Run、BD 的选择文件和一份编排文件。各页按数组顺序出现。例中的标题由汇报作者撰写，所指版本必须在该深度的已选节点中。备注可选，适合填写汇报人可以直接讲出的解释。完整编排可多次选用同一版本，用不同的阅读任务组织正文。

~~~json
{
  "schema": "htr-logic-edition/1",
  "project_id": "annual-service",
  "audience": "年度运维预算评审组",
  "source_names": {"service-sheet@1": "运维预算演示用材料"},
  "pages": [
    {
      "model_id": "service-argument",
      "model_revision": 1,
      "depth": "evidence",
      "claim_ref": "proposal@1",
      "title": "申请基础运维72万元，合同外2万元仍待核",
      "notes": "年度清单列明基础运维。能否沿用原有授权，关系到是否需要另行采购。"
    }
  ]
}
~~~

~~~powershell
python "$skill/scripts/report_engine.py" logic-author --run ./run --model ./argument.json --edition ./edition.json --output ./review-author.json
python "$skill/scripts/report_engine.py" build --geometry-policy computed --input ./review-author.json --output ./review-build --pptx ./logic-review.pptx
~~~

使用多个选择文件时重复 --model。编排中 depth 的取值为 executive、analytical、evidence，阅读任务来自模型选择中的 audience_tasks。输入采用同一次 Run 检查所得的 run_id、run_record_sha256、inputs_sha256 及准确对象版本。编排可用 selector_sha256 核对该模型声明的规范化内容指纹。生成时快照读取原记录、材料和关系，重新计算投影。作者文件保存选定模型、主张与来源绑定；变更已绑定的依据后，从本次阅读任务重新生成作者稿。

单一关系图在页眉标明连线含义。多种关系同图时，图例按端点编号说明每条线。备选、对照和同范围用无箭头连线，依赖与办理顺序用有向箭头。自定义关系可在该页的 edge_labels 中按原关系类型填写业务措辞。作者可设置 layout 为 layered、tree、cycle，分层或树图另可设 direction 为 right 或 down。图形默认使用正文分配后的剩余空间，也可用 graph_height 指定高度预算（SVG px）。位置、尺寸和文字换行由引擎计算。默认布局适用于无环图，闭环需按真实环路排好节点顺序并显式选择 cycle。容量、端点或线路冲突由求解器返回。保留缺口及限定，按阅读任务重新分组选定内容或调整图形预算，再构建。

编排的可选 source_names 将确版来源映射为听众能辨认的材料名。依据核对页按使用位置区分同一材料的不同节、行及所支持的业务项。完整命题版本、材料地址、精简时省略的节点及连接对象可在作者文件和构建目录中追溯。编排改变或合页后，复查主张、关系图例、依据及未知是否仍指向同一件事。

默认模板采用 report-14pt 的文字和画布规范。使用自己的模板时，在 `logic-author` 和 `build` 两条命令的子命令前都加上 `--template 模板目录`。节点宽度按所用画布计算，图形、文字和条件区使用 Classic 已登记的颜色角色。

成品回读中的 `pptx_wording.text` 保留原生段落和实际换行。新构建的 `layout_match` 核对实际文字、段落与测排换行是否吻合，历史构建可能缺少该字段。详情见[作者工程](ppt-engine.md)、[计算排版与拓扑](ppt-layout.md)及[业务发现交接](bd-htr-handoff.md)。
