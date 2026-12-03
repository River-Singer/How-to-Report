# 同一组服务单，两个听众任务

6 月 8 日，项目组要向运营负责人解释 A 组 5 月试点的超时情况，并给财务人员留下可复算的数字。签收日为 6 月 5 日。材料和分母修订均为合成示例。[数据来源](source.json) · [原数成稿](pilot.pptx) · [改数成稿](revised.pptx)

| 本页读者 | 读完成稿需要回答什么 | 采用和舍弃的表达 |
| --- | --- | --- |
| 运营负责人 | A 组超时率怎样变化？现有观察足以扩大试点吗？ | 用同一条 0–100% 尺度比较两个月的超时率，图下保留轮班、客群、对照组与扩围建议。只画超时单数，会把受理量的变化混进改善判断。 |
| 财务复核人员 | 两个月的超时率各用了哪些单，如何复算？ | 每月一行，分别列出受理数、超时数和超时率。两根比例条无法反推出原始分子和分母。 |

4 月有 20/100 单超时，5 月有 15/50 单超时。绝对数少了 5 单，超时率却由 20% 升至 30%。改数版仅把 5 月受理数改为 100 单，并递增来源版本。超时率随之降至 15%，比 4 月低 5 个百分点。轮班和客群变化且没有对照组，两版都建议先核实可比条件，再判断是否扩围。两页分别供现场决策和会后核数，单页分发时保留各自的判断和限定。

## 重建和复验

以下 PowerShell 命令从包含 `skills` 和 `examples` 的项目目录运行。两个构建都使用可编辑原生条形图、表格和独立的演讲者备注。示例只处理 4 月和 5 月各一条记录，可精确显示到一位小数百分比。

```powershell
$pilot = Join-Path $env:TEMP ("htr-pilot-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $pilot | Out-Null
$demo = 'examples/pilot-expression'
python -B "$demo/build.py" --output "$pilot/v1"
$inputData = Get-Content "$demo/source.json" -Raw -Encoding utf8 | ConvertFrom-Json
$inputData.revision = 2
$inputData.months[1].accepted = 100
$revisedInput = Join-Path $pilot 'revised-source.json'
[IO.File]::WriteAllText($revisedInput, ($inputData | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))
python -B "$demo/build.py" --source $revisedInput --output "$pilot/v2"
python -B "$demo/verify.py" "$pilot/v1"
python -B "$demo/verify.py" "$pilot/v2"
python -B skills/how-to-report/scripts/validate_run.py "$pilot/v1" --changed service-log@1
```

每个输出目录都有自己的冻结来源、两次 `ratio_of_sums` 算术结果和计算凭证。作者稿中的图表与表格引用同组事实，标题、决策限定及备注由该版来源生成。`build.py` 调用正常的 `report_engine.py build --geometry-policy computed`，按作者布局树重新测排，随后以独立的分数运算对照最终 PPTX 内的文字、注释、图表缓存、内嵌工作簿和表格单元格。[构建脚本](build.py) · [成品核对](verify.py)

从 `build/content-diagnostics.json` 的 `pages[].message_contract.messages[]` 可用实际页面的 `node_id` 查其精确语义版本。例如 `ops-title` 对应 `comparison`，沿同版 `semantic.json` 的 `uses` 可找到两个月的算术结果和 `service-log`。`verify.py` 会将 PPTX、内容诊断和来源清单的实际字节与本次导出回执核对，再检查页内读数。重建的 `run.json` 通过 `content_hash` 绑定原始数据、作者稿和成品，并记录 `value-check.json` 的检查范围。每个目录固定一个版本，改原始资料后另建目录。

两份公开 PPTX 均已在 Microsoft PowerPoint 16.0.19127.20936 打开并逐页成图。原数版还在副本上改过 5 月条形的填充色和 5 月受理数单元格，保存重开后两处编辑仍可读取。该验证覆盖本例的实际文件、计算和对象；听众能否独立据此作出决定还需真实回读。
