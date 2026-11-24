# 作者、技术证据与Run的串行交接

`scripts/presentation_delivery.py`把已经固定的作者、构建/导出产物和Controller与一个Run连接。它不开展业务调查、不修改作者、不创建Check、不自动选版。每次step最多提交Run的一个动作，recover只读实际记录；没有跨域事务或后台调度。

## 准备不可变计划

```text
python <Skill>/scripts/presentation_delivery.py prepare --output NEW_PLAN_DIR --operation-id DELIVERY_ID --run RUN --author AUTHOR --controller CONTROLLER --author-target author@1 --evidence-target technical@1 --deck-target deck@1 --uses finding@2 --reason "已确认的交接范围"
```

`uses`可以重复，必须明确列出实际采用的Run精确版本，至少一项。作者中的Run绑定必须指向这个Run，其adopted refs全部进入uses；不同Run的认识应先登记成本Run的本地Source，不能用相同ID字符串跨域偷接。本地材料无需BD，但应先在Run登记材料，然后提供 `--source-map authorSourceId=runSourceId@revision` 并将该版本加入uses，程序核对真实字节。

prepare重新核作者规范化身份、实际PPTX、compile/export/final-binding链和当前来源。输出 `plan.json`与`evidence.zip`，不写Run。计划固定作者及Controller文件字节、产物/证据、对象ID/revision、依赖和操作身份。已有输出目录不覆盖。

ZIP保存声明、manifest与本次实际文件：构建输入、导出/最终对象证据、当前Controller Check detail及类型化宿主证据的图片、采集器和编辑副本等。成员以安全索引命名，manifest保留origin、包内ref、实际hash和长度。`inspect_bundle(bytes)`无需原路径即可核全部包内字节；这里保存的是当次冻结证据，不监控原路径今后的变化。Controller历史过期checks只保留在原声明中，不被伪称当前已覆盖文件。

计划自身hash用于核对预期版本，不替代生产语义校验。recover/step另外核作者与Controller身份、author/deck实际路径及字节、三项固定依赖关系，并从当前生产链重建证据manifest；自行重算计划或ZIP的hash不能把无关文件登记成生产PPTX，也不能省略真实技术输入或替换声明。离线ZIP校验只证明包内完整性，不单独证明它属于当前Controller。

## 逐步登记与恢复

prepare/recover返回 `plan_sha256`和当前 `run_record_sha256`，每次修改必须显式携带这两个预期值：

```text
python <Skill>/scripts/presentation_delivery.py recover PLAN_DIR/plan.json
python <Skill>/scripts/presentation_delivery.py step PLAN_DIR/plan.json --action register --expect-plan-sha256 PLAN_HASH --expect-run-sha256 RUN_HASH --receipt NEW_RECEIPT.json
```

不指定role时register只登记第一个未完成项。固定顺序为作者Artifact、技术证据ZIP Artifact、PPTX Artifact；作者uses真实输入，证据uses作者，PPTX uses作者与证据。再次运行需读取新的Run hash；不会在一次调用中悄悄登记三项。

恢复依据是Run内实际对象版本、字节hash、实际snapshot和uses。receipt缺失不抹掉已经成功的登记。精确对象已经一致时明确返回already_applied且不创建新revision；同ID同revision但字节/uses不同则拒绝。失败不会删除已提交对象或未知锁。预提交失败可能留下原版本工具的不可变orphan文件；它们没有成为当前Run指针。

来源current/frozen含义沿[生产输入](ppt-production-inputs.md)。追加无关Run产物不改变采用闭包指纹；材料、采用认识、选择或上下文变化不能靠刷新receipt绕过。每次动作重新核活作者、Controller和证据与计划一致。Run短锁中只做只读前提校验，写snapshot之前及最终指针替换之前各复核一次，不同时持有Controller或作者锁。

## 选版与接纳分别执行

```text
python <Skill>/scripts/presentation_delivery.py step PLAN_DIR/plan.json --action select --role author --expect-plan-sha256 PLAN_HASH --expect-run-sha256 RUN_HASH
python <Skill>/scripts/presentation_delivery.py step PLAN_DIR/plan.json --action select --role evidence --expect-plan-sha256 PLAN_HASH --expect-run-sha256 RUN_HASH
python <Skill>/scripts/presentation_delivery.py step PLAN_DIR/plan.json --action select --role deck --expect-plan-sha256 PLAN_HASH --expect-run-sha256 RUN_HASH
python <Skill>/scripts/presentation_delivery.py step PLAN_DIR/plan.json --action accept --acceptance-id ACCEPTANCE_ID --check ACTUAL_RUN_CHECK_ID --expect-plan-sha256 PLAN_HASH --expect-run-sha256 RUN_HASH
```

普通登记可保留技术draft。accept同时要求当前生产政策Controller ready、三个交接Artifact已明确选版、Run中已有真实Check及detail；继续由 `report_versions.View.evidence`核精确目标、依赖、Checks和失效。不根据Controller ready自动制造业务/audit pass，不把测试中的合成Check当真实评审。

Controller补录实际检查后文件字节发生变化，应prepare一个新的明确计划；改变的技术证据、PPTX uses需要调用者指定新revision，工具不自造版本。原作者Artifact内容及uses一致时可以复用。所有当前性与冻结接纳范围随报告返回；注册成功不等于整个汇报任务完成。

本轮只支持一个目标Run、明确文件和三项固定交接，没有通用任务平台、自动跨Run导入或全稿业务验收。完整业务及独立审计的模型案例仍由用户执行。
