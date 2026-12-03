# 把同一份业务逻辑交给不同的读者

调查者向委托人呈现问题图。到了汇报交接处，汇报人还要能说明自己凭什么提出这个判断。可以从本次 Run 明选一段业务逻辑，供决策者看主干、经办人检验推导、复核者回到原始材料。三个读法共同引用已记录的版本。

先定研究对象。过程模型回答工作如何发生、由谁承接；决策模型说明同一事项下的备选安排及成立条件；论证模型说明哪些前提经过怎样的推导支持结论。一个关系只有在记录中被明确写出，才能进入这种图。两个动作有先后，仍需另找证据才能主张前者造成了后者。

再从听众要弄清的事选择阅读深度。Executive 留下能改变本次判断的主干和限制。Analytical 展开分支、前提和条件，使读者能找出推导中可以质疑的一步。Evidence 保留同一关系并给出资料的具体位置，便于逐条核对。作者对哪些限定会改变结论负有判断责任。比如预算由既有服务费和有条件的增量组成，听众在第一页就应知道哪笔钱尚未确定；询价记录可以留给备查。

## 生成私有交接数据

在独立 BD 或内嵌 HTR 的安装目录运行。先用 `discovery_state.py inspect` 取得本次委托的版本和输入指纹，再写选择文件。在 Run 或材料换版后，重新检查受影响的选择与限定，一并更新选择文件的版本和基线。

```text
python scripts/discovery_state.py inspect RUN
python scripts/discovery_review.py RUN --logic-view selection.json
python scripts/discovery_review.py RUN --logic-view selection.json --depth analytical
```

下例显示一段有两个办理环节的过程。将示意 ID、版本、读者任务和指纹换为本场已有记录。

```json
{
  "schema": "bd-logic-selection/1",
  "model_id": "intake-process",
  "model_revision": 1,
  "model_type": "process",
  "scope_ref": "commission@1",
  "baseline": {
    "run_id": "<Run ID>",
    "run_record_sha256": "<Run 指纹>",
    "inputs_sha256": "<输入指纹>"
  },
  "audience_tasks": {
    "executive": "确认接入需求由谁受理。",
    "analytical": "检查受理之后谁核定服务范围。",
    "evidence": "逐项核对办理办法中的责任条款。"
  },
  "nodes": [
    {"ref":"intake@1","role":"activity","depth":"executive"},
    {"ref":"check@1","role":"activity","depth":"analytical"}
  ],
  "relation_refs": ["intake-before-check@1"],
  "argument_refs": [],
  "material_refs": []
}
```

每个节点的 `depth` 表示首次出现的层次。可在 `label` 指定适合本场读者的简称，原对象及版本仍可追查。`relation_refs` 选 Run 中带方向与类型的关系记录，`argument_refs` 选已写明前提、根据和结论的论证。将其端点列入 `nodes`，并把对本次判断重要的争议或未决材料列入 `material_refs`。折叠中间节点后只呈现仍有直接依据的边。来源版本可经不同段落支撑不同主张，请在原来的引用上填写具体 `locator`。

例如合同外改造必须先取得变更授权，应把这项要求记入相应记录的 `condition_refs`。这样即使授权节点在精简图中折叠，读者仍能看到条件及其所属记录。若条件只在外部正文中登记，三个层次都会提示核对原件，Evidence 提供正文定位。对已选主张的调查逐版本标明登记状态，作者可据此核对未纳入模型的调查是否改变本次判断。

输出中的 `nodes` 和 `edges` 给出这一层可用的业务关系，`disclosures` 汇集声明过的限定与反证，`gaps` 记录可识别的缺口。Evidence 的 `sources` 保留来源定位，供获准的作者核对。技术检查能发现错版、缺端点和部分漏项。选择模型是否适合本次委托、原始材料能否支撑判断、读者是否理解，仍须分别核实。
