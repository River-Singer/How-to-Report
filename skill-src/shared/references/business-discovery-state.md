# BD 状态：明确调用、短提交、可恢复

持续调查需保存时使用本包的 [discovery_state.py](../scripts/discovery_state.py)。一次简单讨论可不持久化；无文件/Python能力时只说明实际保留的材料，不声称跨会话恢复。程序不选择调查、不调用模型、不证明认识正确，不把阶段充分转换成业务批准。

## 五个真实入口

Python 3.10+，标准库，以下路径是已安装包内脚本；RUN、PROPOSAL、OUT均换成实际路径。真实Run须在安装包和开发源码之外，初始化/导出目标必须不存在且父目录存在。

```text
python <skill>/scripts/discovery_state.py init RUN --run-id ID --context "本次实际目标、范围和约束"
python <skill>/scripts/discovery_state.py init RUN --run-id ID --context-file 委托原文.txt
python <skill>/scripts/discovery_state.py inspect RUN
python <skill>/scripts/discovery_state.py commit RUN --proposal PROPOSAL --expect-run-sha256 HASH --expect-inputs-sha256 HASH
python <skill>/scripts/discovery_state.py view RUN
python <skill>/scripts/discovery_state.py export RUN --output OUT
```

两种 `init` 启动方式任选其一。口头或对话中的委托可用 `--context` 直接录入。已有一份专门记录本场委托的 UTF-8 本地文本时，`--context-file` 将全文作为初始上下文，并按原始字节登记为来源 `bd-context-source@1`，供复核转述是否偏离原话。两种方式均建立 proposed 上下文；文件记录的是收到的任务，业务事实仍需查证。

`inspect` 只读返回 run_record_sha256、inputs_sha256、semantic_ref 和 BD 接续字段。摘要绑定当前 Run 及 validator 实际读取的语义、Source、text_ref、Check 详情等字节。remote 地址仍只是声明。

`commit`必须用本次inspect的两个摘要。新来源必须是明确指定的本地普通文件，按原字节快照并保留origin；原件后改不影响快照，不代表origin仍最新。proposal本身是操作者/Skill整理的公开认识变更，不是程序自动生成的判断。读取它不执行其中任何代码。

## 最小合成proposal

以下对应init后的bd-context@1。SOURCE_FILE须换成实际有权限读取的本地来源文件；不把此合成例当真实用户资料。所有字段名是当前接口。

```json
{
  "owned_ids": ["bd-context", "observation", "next"],
  "sources": [{"id": "trial-source", "revision": 1, "file": "SOURCE_FILE"}],
  "nodes": [
    {"id": "observation", "revision": 1, "kind": "finding", "text": "某限域试点记录的实际观察；适用性未验证", "status": "proposed", "uses": [{"id": "trial-source", "revision": 1}]},
    {"id": "next", "revision": 1, "kind": "obligation", "text": "核查会影响当前判断的具体未知", "uses": [{"id": "observation", "revision": 1}]}
  ],
  "bd": {
    "context_ref": {"id": "bd-context", "revision": 1},
    "focus_refs": [{"id": "observation", "revision": 1}],
    "next_refs": [{"id": "next", "revision": 1}],
    "change": {"reason": "获得新的限域试点记录，保留未核边界", "changed_refs": [{"id": "observation", "revision": 1}, {"id": "next", "revision": 1}]}
  }
}
```

- `owned_ids`保留已有BD身份并显式新增。工具不准接管已有非BD身份，不覆盖旧节点、Check、Task或产物；同ID只能追加下一revision，不能改kind。迁移旧人工BD图时先明确整理独立的新BD身份及其精确uses；当前没有自动认领/无损迁移旧无owned_ids图的能力。
- `nodes`只含新增版本；完整历史索引由工具保留。`changed_refs`必须与本次nodes按顺序一致。`sources`只含本次新增Source版本，可带显式`uses`；不解析业务含义。Checks由真实检查流程记录，此proposal不自动创建pass或新Check。
- `bd` 四项必填（`context_ref`、`focus_refs`、`next_refs`、`change`），并支持可选 `frame_ref`（指向本包拥有的 `kind: "contradiction_frame"` 精确版本，用于开启聚焦门控并随 `discovery_context.py context` 自动恢复，同时带回绑定的未决 `open_fork`）。`context` 必须是本包拥有的 context 节点，`next` 必须是其拥有的 obligation；`focus` 是恢复关注集合，不是选版/接纳。空 next 不代表充分，阶段结论与重开条件应在实际节点中写清。
- 同一个来源的转述不等于独立证据；“有人说可用”不等于已实际验证。程序的结构通过不能替代这项判断。
- 若Run已经启用`version_state`且新BD前沿与其选版冲突，默认拒绝。确要同步改变已有选版时，proposal可另带`"selections": [{"id":"observation","revision":2}]`，只允许已拥有语义身份，追加到**现有**version_state.selections并保留全部接纳历史。没有version_state时不接受该选项，也不自动创建选版体系。它不选择Source或绑定decision_context；HTR实质目标/受众变化仍需其实际Source/选版/set-context流程，不可只改BD context冒充。

持久semantic顶部由工具加入`bd.version="0.1"`、正整数checkpoint及owned_ids；基座仍是Run0.1，旧无BD扩展Run继续可读。接入已有生成Run时保留其余内容与模式；audit Run不可由BD写入。没有BD扩展的历史Run可inspect，但不据最大目录号猜最新，也不把旧semantic自动改成BD所有。

## 提交与恢复边界

权威是根`run.json`及其semantic_ref。提交追加`checkpoints/<sequence>-<unique-id>/semantic.json`、同一时点manifest.json和previous-run.json；编号来自当前指针，不扫描最大目录。历史manifest按原Run根解释，不能把checkpoint子目录当新Run根。

工具沿与report_versions相同的`.report-versions.lock`短锁，重核实际已读文件，写完候选后最后替换run.json。所有写入先检查安装包/链接/设备路径；构建、模型和取证不在锁内执行。未知锁不自动删除，联系实际协调者确认状态后恢复。

- 发布前失败：旧指针有效；保留孤立目录供检查，后续重试使用新unique-id，不能把孤立目录当当前。
- 发布后阅读视图失败：新认识不回退，结果含view_pending；再次`inspect`确认，再`view`重建。
- `view` 派生公开问题视图 `discovery.md/.mmd/.svg/.html` 和工作底稿 `discovery-ledger.md/.html`。发布前读取 `question_output.status`；`ready` 表示所选问题图能够按声明投影，`needs_questions` 时回查 `missing` 及当前入口，再追加问题和引用版本。已注册的派生输出受写保护，手改视图不会更新 Run。
- 冲突/过期：重新inspect、比较实际变更并重整proposal，不强行刷新摘要让旧proposal覆盖新事实。

这是合作写入约定，不是防任意外部进程改文件或断电全持久性的数据库事务；也没有跨作者/Controller的全局事务。

分析节点可携带独立版本的`record`：既有`0.1`继续有效，可选`0.2`增加证明义务、调查问题及论证支撑记录，精确字段与联合前提的含义见[分析图合同](business-discovery-graph.md)。这不改变proposal顶层、`bd.version="0.1"`或Run0.1，也不自动迁移旧节点；修改仍追加下一revision。新记录沿同一个`commit/inspect/view/export`入口保存、读取和投影，无需第二份状态库。

调查状态与证明义务是分析者的公开声明。`issued`须在实际向用户呈现问题后记录，程序只能检查问题文本及状态结构，不能证明已经问过；`answered`也不自动表示`resolved`。`blocking`声明针对有关判断的证明责任，作用范围应由scope、目的及精确关系说明，不是全局运行闸门。状态工具不会因这些字段更新Run工作状态、生成Check、授予`verified`或判定汇报已经充分。实际判断及其依据仍由分析者记录，方法选择也由分析者决定。

图生成在短锁外进行，发布前重核读过的状态/历史字节；多个派生文件逐个原子替换，不承诺跨文件事务。中途失败不会改动权威状态，可用`view`整体重建，不能把旧/新混合视图当完整交付。

底稿含当前Run/semantic指纹、所选对象闭包及原始record，按`previous-run.json`追溯修订原因与changed_refs。缺链或循环明确显示；旧无BD状态不猜当前图。实质调查必须向用户呈现同源图，不能仅保存JSON后称已交付。

## 搬移交接

`export`只复制当前Run实际依赖的文件和真实摘要，包含semantic历史节点仍引用的来源、text_ref、Check detail及当前checkpoint manifest；生成handoff-manifest.json。输出Run保持自身身份，接入另一HTR Run仍需注册本地Source，不能把同ID隐式合并。

缺失本地文件会失败。Run之外的本地引用会拒绝导出，须先按明确来源快照化，不能漏掉文件却声称自足。远程Source/Artifact保留locator并列入unfetched_locators，当前Run与所携带的checkpoint manifest声明均计入，scheme大小写不影响识别；返回self_contained=false，不自动联网补齐。完整旧检查点/未引用孤立文件不是默认导出对象；历史manifest只表示当时快照，当前交接以根run和清单实际范围为准。

导出不是回传HTR后的自动新Source登记，也不完成作者/收据/PPTX桥接或独立审计。方法反馈和有范围的阶段结论仍需真实使用记录。

`handoff-manifest.json`及export返回明确`history_included=false`：当前依赖自足与完整前驱历史是两件事。导出目录可用view重建当前图；缺失的前驱链会在底稿显示，不能宣称已搬移完整修订过程。未注册的派生视图本身不属于默认导出依赖。
