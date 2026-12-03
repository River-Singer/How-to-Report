# 把一项判断从成稿带回修订

需要按版本保存计划、独立补项及修订结果时，使用本包的 [audit_handoff.py](../scripts/audit_handoff.py)。外来成稿也可从现有文档起步。一般审阅仍可直接交 Markdown。

## 作者冻结当前问题

以“是否可以全量推广”为例。抽查了 20 件，18 件通过，推广待批。作者需要核实分母，审查者还可能发现标题把待批写成了完成。作者将受众任务、原资料精确版本、当前要问的问题和定位写入 `brief-1.json`。每个版本使用独立文件名，保留实物以便复取。

```json
{
  "schema": "htr.audit-handoff/1",
  "kind": "brief",
  "goal": "负责人据此判断是否可以全量推广",
  "sources": [{"id":"ledger","revision":1,"path":"ledger-1.md"}],
  "items": [{"id":"sample-share","locator":"第1页图注","question":"18件通过的分母是哪些件？"}]
}
```

```text
python scripts/audit_handoff.py plan brief-1.json --target report-1.md --target-id report --target-revision 1 --output plan-1.json
```

`path` 相对 brief 解析，也可使用本地绝对路径。已有生成 Run 时沿用已选来源的 ID、修订与快照。需要绑定委托、显式规则或作者文档时也可登记为来源。计划冻结 brief、来源、成稿原字节及目标修订。没有登记的问题仍由审查者独立识别。

## 先交正文，再交计划与来源

协调者按 Audit 方法单独派发实际听众正文及必要定位。收到真实返回后，将原样初读另存 `readback-1.md`。以下命令中的 `audit_run.py` 位于独立安装的 Report Audit 包，两个包均提供 `audit_handoff.py`。

```text
python scripts/audit_run.py init audit-1 --target report-1.md --run-id review-1 --target-id report --target-revision 1
python scripts/audit_handoff.py first-read audit-1 --note readback-1.md --exposure body_only --output first-1.json
```

按实际情况选择 `body_only`、`author_material_seen`、`recheck` 或 `unknown`。正文投影保留原稿页位。初读交回以后，才将计划、真实目标和原始来源提供给审查者。命令会登记目标和回述文件指纹。初读发生的顺序、上下文隔离和审查者身份以实际宿主委派和消息记录为据。

## 用同一个 Audit Run 记录核查

审查者核到图注写“18/100”，表中实际是“抽查20件，18件通过”。在审计目录的 `run.json.sources` 登记原表的 `id`、`revision`、`ref` 和实算 `content_hash`。结果状态沿用 `run.json.checks`。这两条检查针对同一版成稿，第二条由审查者补入。

```json
[
  {"id":"sample-share","target":{"id":"report","revision":1},"method":"对照抽查台账","scope":"第1页图注","status":"fail","detail_ref":"findings.json"},
  {"id":"rollout","target":{"id":"report","revision":1},"method":"对照审批状态","scope":"第1页标题","status":"fail","detail_ref":"findings.json"}
]
```

审查者把所见、依据、影响以及具体改法写入同目录 `findings.json`。将下例中的两个指纹替换为计划和初读命令输出的实际 `sha256`。核源需要不同于作者计划的资料时，可在本 Audit Run 登记其实际文档与修订。每个已执行判断至少引用一项登记来源及定位；正文内部对读可引用目标本身。

```json
{
  "schema":"htr.audit-handoff/1", "kind":"findings",
  "plan_sha256":"<plan-1.json 的 SHA-256>", "first_read_sha256":"<first-1.json 的 SHA-256>",
  "items":[
    {"id":"sample-share","evidence":[{"id":"ledger","revision":1,"locator":"抽查行"}],"observation":"图注把抽查通过比例写成18/100，读者会按全部件解读。","action":"图注改为抽查20件中18件通过。"},
    {"id":"rollout","evidence":[{"id":"ledger","revision":1,"locator":"审批状态行"}],"observation":"标题宣称推广已完成，台账仍为待批准。","action":"改正标题，并核对备注里的审批状态。"}
  ]
}
```

```text
python scripts/audit_handoff.py check audit-1 --plan plan-1.json --first-read first-1.json --findings audit-1/findings.json --output return-1.json
python scripts/audit_handoff.py verify return-1.json
```

返回 `items` 按 Run 状态给出定位、来源和行动。尚无结果的计划项显示 `not_run`；已尝试但无法判定用 `not_assessable` 并写明缺口。已核结果使用 `pass` 或 `fail`。未决项进入下一次复验。该局部回执只读取挂接此详情的检查；本次审查的范围、其他阻断和总体结论仍看审计报告。初始化时的整稿 `content-audit` 仅按实际工作更新。

## 在新稿回到同一位置

```text
python scripts/audit_handoff.py plan brief-2.json --target report-2.md --target-id report --target-revision 2 --previous return-1.json --output plan-2.json
```

授权编辑者保存修订版后执行此命令。旧版所有 `fail/not_assessable/not_run` 项连同审核者补项自动进入新计划；缺少新定位时沿用旧页位。改页后在新 brief 用同一项 ID 指明新位置，计划同时保留原位。即便同一处曾经通过，新稿也需要属于其版本的检查才能取得该状态。协调者另建新版 Audit Run，记录实际回读（复核者用 `--exposure recheck`），再按新定位填写检查、详情并运行 `check`。新的核源结果仍由审查者裁定。

同一条 `--previous` 历史上，目标和作者列入计划的来源以 ID 和修订号标识。同一精确版本的内容必须一致，即使其中一轮省略了该来源。换文件名保留原字节时可以沿用版本；更正原资料时递增修订号。各自独立建档的计划使用各自的标识空间。

读取存档结论时运行 `verify`。脚本逐次校验源文件、目标、brief、初读、结果与历史回执，变动后旧回执返回非零。回执中的绝对路径用于本地复取文件；目录迁移后需在新位置按留存实物重新生成交接。修订应另存版本。如果旧实物遗失，保留历史缺口，按当前材料另开检查。只读校验以及上述示例均不能证明实际完成独立审计。

## 版本范围

此处的 `htr.audit-handoff/1` 是两独立安装包共用的局部交接格式，沿用 Run 0.1。12 月两份研究原型分别贡献了不同能力。v0.1 重点是冻结目标、来源与检查依据、逐项核实以及接收作者漏项；v0.2 扩展到听众任务、全稿论证、表示保真、审批权限等审查问题。当前工作流选择本次实际需要的问题，使用上述 brief 和 Run 建立字节与位置绑定。原型的 checklist/results 文件保留原 schema，直接输入会报版本错误；采用其中的方法时，从原材料按本格式重建所需的局部问题。历史 Run 及独立审阅的原有 `init/check` 命令继续可用。
