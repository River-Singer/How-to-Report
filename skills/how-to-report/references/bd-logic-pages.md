# 从业务逻辑模型生成可编辑页面

确定本场听众要作的决定或核对的依据。从同一份 BD Run 的选定模型取材，流程说明办理次序，决策模型呈现选项与条件，论证模型呈现前提、推导和结论。每个模型可按需要选择摘要、分析说明或依据核对。公开调查问题图另沿 BD 工作过程维护。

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
python "$skill/scripts/report_engine.py" logic-author --run ./run --model ./argument.json --edition ./edition.json --output ./author.json
python "$skill/scripts/report_engine.py" build --geometry-policy computed --input ./author.json --output ./built --pptx ./report.pptx
~~~

使用多个选择文件时重复 --model。编排中 depth 的取值为 executive、analytical、evidence，阅读任务来自模型选择中的 audience_tasks。输入采用同一次 Run 检查所得的 run_id、run_record_sha256、inputs_sha256 及准确对象版本。编排可用 selector_sha256 核对该模型声明的规范化内容指纹。生成时快照读取原记录、材料和关系，重新计算投影。作者文件保存选定模型、主张与来源绑定；变更已绑定的依据后，从本次阅读任务重新生成作者稿。

单一关系图在页眉标明连线含义。多种关系同图时，图例按端点编号说明每条线。备选、对照和同范围用无箭头连线，依赖与办理顺序用有向箭头。自定义关系可在该页的 edge_labels 中按原关系类型填写业务措辞。作者可设置 layout 为 layered、tree、cycle，分层或树图另可设 direction 为 right 或 down。图形默认使用正文分配后的剩余空间，也可用 graph_height 指定高度预算（SVG px）。位置、尺寸和文字换行由引擎计算。默认布局适用于无环图，闭环需按真实环路排好节点顺序并显式选择 cycle。容量、端点或线路冲突由求解器返回。保留缺口及限定，按阅读任务重新分组选定内容或调整图形预算，再构建。

编排的可选 source_names 将确版来源映射为听众能辨认的材料名。依据核对页按使用位置区分同一材料的不同节、行及所支持的业务项。完整命题版本、材料地址、精简时省略的节点及连接对象可在作者文件和构建目录中追溯。编排改变或合页后，复查主张、关系图例、依据及未知是否仍指向同一件事。

默认模板采用 report-14pt 的文字和画布规范。使用自己的模板时，在 `logic-author` 和 `build` 两条命令的子命令前都加上 `--template 模板目录`。节点宽度按所用画布计算，图形、文字和条件区使用 Classic 已登记的颜色角色。

成品回读中的 `pptx_wording.text` 保留原生段落和实际换行。新构建的 `layout_match` 核对实际文字、段落与测排换行是否吻合，历史构建可能缺少该字段。详情见[作者工程](ppt-engine.md)、[计算排版与拓扑](ppt-layout.md)及[业务发现交接](bd-htr-handoff.md)。
