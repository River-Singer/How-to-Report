# 受管原稿的文字、图层、成组与状态图

在已有 PPTX 中，可替换一个对象内的普通文字段，在局部选区内调层、将同框底板与带字矩形组成原生组，或在图表左侧增补、重排两个状态及其连线。先定位当前对象，再试算、确认改动范围、提交、导出。新稿仍走[计算布局](ppt-layout.md)。交给听众的修改仍遵守[汇报材料通用规范](report-standard.md)，核对 `copy_budget` 和 `voice_flags`，按[PPT 交接](ppt-handoff.md)审阅实际页面。

## 选择工程与入口

- 受管原稿使用包外独立的本地 SQLite 文件，建议扩展名 `.htrops`。它保存原始包、版本快照与操作收据。原件移走后仍能导出。不要手改数据库、复制活动日志或把它放进安装目录。
- [旧式原生工程](ppt-native-roundtrip.md)仍从 `native-project.json` 和 XML 配置树重建。新协议接受该目录或其入口文件做 `native-inspect`、`object.list`。返回 `project_kind=legacy_native`、`read_only=true`，对象和文字段的 `editable` 均为假。其版本 1 仅标识当次配置快照，配置摘要变动后须重新查询。重建件不能替代原始字节证据。要继续编辑，另将原件或经旧入口重建的副本导入新工程，并注明实际基线。
- 作者稿仍用 `patch` 和 `build --geometry-policy computed`。两个旧入口都不能推进受管工程版本。外部另存稿重新导入新工程，重新选择和验证。

旧命令保留原有检查范围。通过新协议读取旧目录时，还会对重建的包执行原稿完整性检查。例如 PNG 校验码损坏时返回 `VALIDATION_FAILED` 和 `invalid_png`，并指出部件。即使旧命令能重建该目录，也需核对损坏的资源后再试。

Python 从包内 `scripts` 导入 `report_engine.execute_operation(request)`。命令行将相同的请求保存为 UTF-8 JSON，再运行以下命令。请求内的相对路径均以进程当前目录为准。

```text
python -B "<HTR>/scripts/report_engine.py" ops --request request.json
```

先查询能力。删除 `operation` 可枚举全部动作。返回的 `operations` 和 `primitives` 列出参数、可用性、验证范围、示例和测试依据。示例里的身份和摘要要替换为同一工程的真实返回值。`available` 只表示当前环境能加载相应后端，具体对象和锁仍须另查。

```json
{"schema":"htr.operations.v1","action":"capabilities","operation":"apply"}
```

## 替换一处已有文字

下面的技术例子假设工作目录有 `original.pptx`，两页各有一个名为“同名”的文本形状，第 2 页的目标、页眉和图表的原生 ID 依次为 2、3、4。另存为 `edit.py`，用 `python -B edit.py "<HTR>/scripts"` 执行。例子要求选区唯一，任一处不符就停止。工程和导出文件必须是新路径。

```python
import sys
sys.path.insert(0, sys.argv[1])
from report_engine import execute_operation

def call(action, **params):
    request = {"schema": "htr.operations.v1", "action": action, "project": "deck.htrops", **params}
    result = execute_operation(request)
    if result["status"] != "OK":
        raise RuntimeError(result)
    return result

def version(receipt):
    return {"project_id": receipt["project_id"], "base_revision": receipt["current_revision"],
            "manifest_hash": receipt["manifest_hash"]}

opened = call("native-import", input="original.pptx")
base = version(opened)
rows = call("object.list", page=2, **base)["objects"]

def select(native_id):
    obj, = [o for o in rows if o["scope"] == "slide" and o["native_id"] == native_id]
    return obj

target, header, chart = select("2"), select("3"), select("4")
if target["name"] != "同名" or target["type"] != "sp" or target["effective_hidden"]:
    raise ValueError("目标与预期不符")
run, = [r for r in target["runs"] if r["editable"] and r["text"] == "待处理"]
batch = {
    **base,
    "operations": [{"op": "text.run", "object_id": target["object_id"],
                    "run_id": run["run_id"], "expected_text": "待处理", "text": "已关闭"}],
    "protect": [{"page_id": opened["pages"][0]["page_id"]},
                {"object_id": header["object_id"]},
                {"object_id": chart["object_id"], "include_dependencies": True}],
    "requirements": {"editable_as": "native_text", "allow_loss": False},
}
plan = call("plan", **batch)
if plan["changed_ids"] != [target["object_id"]] or plan["changed_parts"] != [target["part"]]:
    raise ValueError("试算范围与预期不符")
saved = call("apply", operation_id="edit-001", plan_hash=plan["plan_hash"], **batch)
exported = call("native-build", output="export.pptx", **version(saved))
print(exported["artifact_sha256"], saved["checks"])
```

若要撤销这次修改，在同一会话执行下列请求。工程将新增一版，已导出的独立文件保持不变。

```python
restored = call("undo", operation_id="undo-001", **version(saved))
call("native-build", output="restored.pptx", **version(restored))
```

## 调层并让底板随文字一起移动

先用 `capabilities` 查 `operation="layer.compose"`。这个原语只能单独放进 `plan` 或 `apply` 的 `operations` 数组。一次选择同一页连续的 2–16 个顶层矩形。选区以原稿的实际层序为准。不得漏选中间对象，也不能通过调整请求数组顺序改变原稿。只改变对象的前后关系和获准的父组，不移动、不缩放、不合并子形状。

下例沿用上文的导入语句、`call` 和 `version` 定义，另开空目录执行。技术样本 `pair.pptx` 的第 1 页有两个相邻同框矩形，原顺序是“状态文字”在下、“状态底板”在上。本例已取得这两个对象的叠放、换序与成组许可。实际稿件按已确认范围填写，切勿为了通过检查扩大许可。

```python
opened = call("native-import", input="pair.pptx")
base = version(opened)
rows = call("object.list", page=1, type="sp", **base)["objects"]
plate, = [o for o in rows if o["scope"] == "slide" and o["name"] == "状态底板"]
label, = [o for o in rows if o["scope"] == "slide" and o["name"] == "状态文字"]
pair = [plate["object_id"], label["object_id"]]
op = {
    "op": "layer.compose", "page_id": plate["page_id"],
    "members": [{"object_id": o["object_id"], "binding": o["binding"]} for o in (plate, label)],
    "must_below": [pair], "groups": [pair],
    "allow_overlap": [pair], "allow_group": [pair], "can_flip": [pair],
}
batch = {**base, "operations": [op], "requirements": {"editable_as": "native_shapes", "allow_loss": False}}
plan = call("plan", **batch)
layer = plan["checks"]["layer"]
if (layer["status"] != "OPTIMAL" or layer["order"] != pair or len(layer["groups"]) != 1
        or layer["cost"] != 1 or plan["changed_parts"] != [plate["part"]]):
    raise ValueError("改动范围与预期不符")
saved = call("apply", operation_id="group-001", plan_hash=plan["plan_hash"], **batch)
current = call("object.list", page_id=plate["page_id"], **version(saved))
call("native-build", output="grouped.pptx", **version(saved))
print(saved["checks"]["layer"]["mapping"])
```

只调层时省略 `groups` 和 `allow_group`。两对一起成组时，将四个对象列入同一选区，把两对分别加入 `groups`。同框对象的叠放许可只管空间交叠。若要把每对放到相邻位置，可能还需要其余对象对的换序许可。仅同意接受建议时，写入 `requestable`，保留实际获准的 `can_flip` 不变。此时直接用 `execute_operation` 查看完整失败回执，示例的 `call` 会在失败时抛错。

| 原语字段 | 约束 |
|---|---|
| `page_id`、`members` | 分别取当前页身份、每个成员的 `object_id` 和原样的整数数组 `binding`。同名对象须独立确认。每个对象只能选一次 |
| `must_below` | 有序对数组。每对的前者在后者下方。与 `groups` 至少有一项非空 |
| `groups` | 互不相交的有序对数组。每对先底板后文字，排列后相邻。允许只组一部分，其余成员仍为顶层对象 |
| `allow_overlap` | 允许外框相交的无向对。禁叠时需要另行重排，调层不能消除几何相交 |
| `allow_group` | 明确获准的成组对象对。不得包含未申请的组。成组许可不授予换序或移动权限 |
| `can_flip`、`requestable` | 已准和可申请的无向换序对，已准优先。未列入二者的对象对保持原相对顺序 |
| `budget` | 非负整数，最多 65,536，默认 65,536。按实际展开的非空剩余子集计数，0 仅做约束检查 |

各对象对均填写两个不同的受管对象 ID，不能用原生编号代替。所有许可缺省为空。先最小化新增换序许可数，再最小化相邻交换次数，最后按原位置序列的字典序选择。先后关系、连续性与组内顺序一起求解。

| 结果 | 处理 |
|---|---|
| `checks.layer.status=OPTIMAL` | 核对从底到顶的 `order`、实际翻转对 `flips`、相邻交换次数 `cost`、`changed_parts` 及 `allowed_write_set`。成组后按 `mapping` 核对原生编号、新旧对象、父组、绑定和文字段 ID |
| `layer.status=NEEDS_PERMISSION` | 查看 `needed_permissions`，另查可能出现的 `needed_groups`。仅在确实获准后，按当前版本重新试算 |
| `layer.status=PROTECTED_CONFLICT` | 调层要求与不可翻转的相对顺序冲突。检查意图及授权范围 |
| `layer.status=INFEASIBLE` | 先后关系、连续性或固定位置的叠放要求互相冲突。修正要求或重新设计布局 |
| `layer.status=SEARCH_INCOMPLETE` | 本次预算不足。查看 `expanded`，必要时提高预算或缩小选区 |

后三类冲突及待授权均不签发可执行顺序、候选摘要或 `plan_hash`。选区或几何本身不受支持时，直接看 `status`、`reason` 和 `stage`。结构提交必须提供同版试算的 `plan_hash`，计划摘要只用于一致性核对。版本变动、目标或保护范围变化时重新试算。回放旧收据保留结果版的身份，撤销回执提供反向映射。每次继续编辑先按当前版本重新查询，尤其注意换序后文字段 ID 也可能改变。

### 图层能力边界

- 支持有明确画布尺寸和原生变换的 UTF-8 页面，成员为轴对齐、未旋转翻转、在页内且未隐藏的矩形。支持显式不透明 RGB 实心填充或透明填充。使用幻灯片背景填充、有图片依赖、按文字自动调整形状大小、文字变形、文字外阴影或未能排除继承效果时停止。拒绝占位符、分支、结构锁、带动画的页面和无法核验的依赖。选区各对象之间只允许 XML 空白。不能把文字可编辑性当作图层许可。
- 成组要求同框、不透明无字底板和带普通文字的矩形。带字矩形不透明时，连接器要指向文字所在矩形。透明叠字时，物理目标为底板。另一端在选区外时，也复核该端显式同框的顶层矩形。若无法确定目标或选区外的底板压在文字上方，则停止，不会擅自调层、改挂到父组或更换目标。交叠的两块文字矩形不进入求解。
- `checks.layer.connections` 逐条记录受影响原生连接器和两端站点。文件站点编号从 0 起，矩形依次为上、左、下、右。按翻转和整四分之一圈旋转后的坐标核验接触，每轴最大允许 1 EMU 量化差。悬空、单端或不明目标会停止。初始站点接触、整线避障、保存后实际拖动须分别取证。
- 成组使用原生组，保持子元素 XML、原有编号、世界坐标、选区外片段和其他解包部件不变。原有缩略图随包保留，可能过时。未经同版渲染不能据此判断可见性。正文是否易读、遮挡及移动后表现仍按[验收证据](ppt-acceptance.md)复核。

## 在原生图表旁增补状态图

先查 `capabilities` 的 `state_pair.insert` 和 `state_pair.reflow`。前者增加两个含字矩形和一条直接吸附在矩形上的原生箭头，后者可改字、改字号、调整目标状态相对位置。每批仅做一步。引擎根据旧稿中的四个对象确定可用空间，测量文字，搜索框位和线路，重新读取实际写入的 XML。作者不传坐标、站点、路线或 XML。

下例复用前文的导入语句、`call` 和 `version`，在空目录里运行。假设技术稿 `chart.pptx` 有四个已核对且名称各自唯一的顶层对象。若稿中有同名对象，先在 `object.list` 限定页码、类型并核对候选，再取绑定。三步都需获准，试算范围与意图不符时应停止。

```python
opened = call("native-import", input="chart.pptx")
rows = call("object.list", **version(opened))["objects"]
roles = {"heading": "状态小标题", "divider": "分栏竖条", "data": "原生数据图", "footer": "页脚横条"}
slot = {}
for role, name in roles.items():
    item, = [o for o in rows if o["scope"] == "slide" and o["name"] == name]
    slot[role] = {k: item[k] for k in ("object_id", "binding")}
    if role == "data":
        chart = item

def change(head, operation_id, label, placement):
    op = {"op": "state_pair.insert", "page_id": chart["page_id"], "slot": slot,
          "labels": ["待处理", label], "placement": placement}
    if head is not opened:
        op.update(op="state_pair.reflow", target=head["checks"]["state_pair"]["target"])
    batch = {**version(head), "operations": [op],
             "requirements": {"editable_as": "native_shapes", "allow_loss": False},
             "protect": [{"object_id": chart["object_id"], "include_dependencies": True}]}
    plan = call("plan", **batch)
    pair = plan["checks"]["state_pair"]
    if (pair["status"] != "ROUTED" or pair["readback"]["whole_path"] != "pass"
            or plan["changed_parts"] != [chart["part"]]):
        raise ValueError("核对变更范围和几何回读")
    print(pair["lines"], pair["frames_px"], pair["search"], plan["allowed_write_set"])
    return call("apply", operation_id=operation_id, plan_hash=plan["plan_hash"], **batch)

added = change(opened, "add-001", "已关闭", "row")
longer = change(added, "lengthen-001", "已关闭，等待归档", "row")
moved = change(longer, "move-001", "已关闭，等待归档", "lower")
call("native-build", output="with-states.pptx", **version(moved))
```

### 内容和身份

- `slot` 始终是原稿的四个 `{object_id,binding}`。`heading` 是左栏带字矩形，`divider` 是不透明竖条，`data` 是原生图表，`footer` 是不透明页脚横条。槽位横向不超过标题与分栏，纵向对齐图表上下界，同时避让标题、页脚和其他对象。图表和工作簿不参与挪动或改写。
- `labels` 是两个互不相同的单行字符串，依次为起点、终点。每项 1–40 字符，不含首尾空白、控制符或从右向左书写的文字。每项最多两行，按标点和汉字边界折行。原框能容纳时优先保留，必要时可扩框或联动换位。字号 `font_pt` 为 12–30 磅，至多两位小数。不会自行缩字、删字或转成图片。
- `placement` 取 `row`、`lower`、`upper`，终点依次位于起点的正右、右下、右上。新增默认同行、18 磅。重排不传这两项时沿用上一版。每次重排需传完整新标签和上次有效提交的 `checks.state_pair.target`，包括 `pair_id`、`revision` 和三个对象的绑定。使用 `return` 筛选字段时保留 `checks`。
- 每页至多一组。仅能在同一工程连续重排。撤销、新的其他修改和外部另存再导入均中止原有身份链。原始对象、连接点、样式、片段摘要或保护范围不符时停止，不通过同名或原生编号接管。如果只需原样恢复最近的有效修改，用 `undo`，再用新版本导出。

### 适用范围和失败处理

- 接受能逐一核实的标准白底空白版式、未分组且在页内的 4–62 个原有对象。主题浅色须为显式白色，或系统窗口背景色 `window` 且缓存值为白色。系统实际配色仍需渲染确认。仅处理无旋转翻转的轴对齐矩形与原生图表，栏位角色不得与其他对象重叠。描边向外扩大的部分计入障碍，槽位仍受原始标题宽度和图表高度约束。主题覆盖、图表外阴影、附加绘图等会影响占用范围，无法核实时停止。
- 原有文字限定单行、显式 RGB 字色与字号、零内边距、无自动缩放。中西文字体均须明确为 Microsoft YaHei，附加字符集或其他字体覆盖不进入计算。文字用本机 Microsoft YaHei 配合 HarfBuzz、fontTools 与引擎测量。字体、墨迹边界、继承、图像、动画、保护或几何不可证时，按 `stage`、`reason` 处理，不能把未知空间当作空白。
- `budget.layouts` 为 0–100000 个位置组合，`budget.routes` 为 0–24 次原生寻路，默认各取上限。每次寻路至多 96 个候选。以 CSS px 计，线宽 3，净距要求 6，最小曲率半径 8。有限搜索优先保留原框，再比较折行、移动量和路径代价。找到可验证布局时返回 `checks.state_pair.status=ROUTED`。查看 `search` 中的工作量、淘汰原因和 `route_limit_hit`。成功仅保证该候选通过检查，未证明全局最优。
- 未成功时查看 `state_pair.status`。`INFEASIBLE` 表示槽位为空、被完整覆盖或允许的字号与折行组合都放不下。`SEARCH_INCOMPLETE` 表示在当前预算和有限布局、线路中未找到可验证解。`UNKNOWN` 表示测量或几何依据不足。输入错误、版本和保护冲突另查顶层状态。失败不签发可执行计划。
- 在 `checks.state_pair` 核对实际编号 `native_ids`、区域 `slot_px`、字行 `lines`、框位 `frames_px` 和 `readback`。后者包含字体实测、两端站点接触、编码后的路径、半径和箭头范围。两端每轴接触误差最多 1 EMU。保留所有旧对象和未改部件，缩略图可能未刷新。静态回读不证明最终像素、手动拖动或另存后仍然可用。仍按[验收证据](ppt-acceptance.md)核对渲染与实际操作。

## v1 字段约定

每个请求都要有 `schema="htr.operations.v1"` 和 `action`。下表中“版本”指三个字段 `project_id`、`base_revision`、`manifest_hash`。读取时可逐项限定，修改与导出时三者齐备。所有身份都是字符串，版本和页码是从 1 起的整数，摘要是小写 64 位十六进制 SHA-256。布尔值用 JSON 的 `true` 或 `false`。拒绝额外字段、别名、重复键和非有限数。

| 动作 | 另需提供 | 可选 | 结果或限制 |
|---|---|---|---|
| `capabilities` | 无 | `operation` | 可查单个动作或批内原语 `text.run`、`layer.compose`、`state_pair.insert`、`state_pair.reflow` |
| `native-import` | `project`、`input` | 无 | 本地 PPTX 导入全新工程，返回版本、来源摘要和页清单 |
| `native-inspect` | `project` | 版本、`fields` | 可选 `pages`、`parts`、`relationships`、`opaque_parts`、`objects` |
| `object.list` | `project` | 版本、`page_id`、`page`、`object_id`、`name`、`type`、`fields` | 精确匹配全部所给条件。返回 `count`、`ambiguous` 和所有候选。指定字段仍保留页和对象身份 |
| `plan` | `project`、版本、`operations` | `protect`、`requirements`、`return` | 在内存中生成并重读候选，返回 `plan_hash`。不占用操作 ID |
| `apply` | 同 `plan`，加 `operation_id`。结构操作另需 `plan_hash` | 同 `plan`，文字操作也可传 `plan_hash` | 重新试算并核对版本、绑定、保护和计划。整批提交或整批失败 |
| `undo` | `project`、版本、`operation_id` | 无 | 只撤销最近一次有效修改，不能连续撤销 |
| `native-build` | `project`、版本、`output` | 无 | 写入新的外部 `.pptx`，原件位置保留，工程版本不变 |

### 图层与编辑范围

- 查询默认给出对象信息和 `runs`。先对照 `scope`、`part`、`conditional_branches`、`ancestor_ids`、`parent_id`、`hidden`、`effective_hidden`、`locks` 和 `edit_reason`。`sibling_index` 在同父容器内从 0 起、从后到前。版式、母版、页面可以有相同 `native_id`。页序、名称、XML 路径和原生编号都不能单独充当写地址。
- `hidden` 只记录对象自身标志。`effective_hidden` 还计入祖先组、所在图层的根组及继承显示开关，`hidden_by` 列出对应对象或部件。整页是否跳过放映另查 `pages[].hidden`。没有隐藏标志的文字仍可能被遮挡，`visibility=not_measured` 表示尚未观察页面。
- 隐藏本身不锁定文字。明确选中的隐藏文字段可以在 `editable=true` 时修改，原有隐藏和层序保持不变。自身或父组的 `noSelect`、`noTextEdit` 会阻止修改。只锁移动的 `noMove` 不影响换字。提交前仍以同版 `plan` 核对保护项与文字段。
- `text.run` 批次仅允许同一对象的不同已有普通文字段。每项只能有示例所列五个字段，逐字核对 `expected_text`。不拆并文字、不改格式、链接、图表或层序。受锁对象、条件分支与无法证明可写的绑定会停止该批操作。不能混入结构原语。
- `protect` 的每项只指定一个 `page_id` 或 `object_id`，可加 `include_dependencies`。`requirements` 仅支持示例所示取值。`fields` 和 `return` 都是无重复字符串数组。后者可选 `changed_ids`、`changed_parts`、`part_delta`、`checks`、`read_set`、`allowed_write_set`，不改变请求摘要。

### 冲突与恢复

CLI 向标准输出写一个 JSON 对象，仅 `status=OK` 时退出码为 0。两端均返回 `schema`、`action`、`status`、`reason`、`committed`、`retryable`。失败查看 `stage`，批内问题另看从 0 起的 `index`、`object_id` 与适用的 `field`。

| 状态 | 处理 |
|---|---|
| `INVALID_INPUT` | 按提示修正缺失、重复、不支持的字段或错误类型 |
| `UNSUPPORTED` | 查询已登记动作和对象限制。不要擅自降级成图片 |
| `CONFLICT` | 核对版本、选区、预期旧值、保护、锁和操作 ID。需要重新选择时先查当前版 |
| `VALIDATION_FAILED` | 保存原件和最近完整版本，检查包、关系、绑定或回读差异 |
| `IO_ERROR` | 检查路径和文件状态。导出失败只需重新导出 |

响应丢失时用同一个 `operation_id` 与原始请求重试，不能换新 ID 重放。重放收据用 `result_revision`、`result_manifest_hash` 描述原结果，`current_revision`、`manifest_hash` 描述当前版。历史正文可能已压缩，按 `result_available` 判断。`no_change` 会登记操作 ID，版本保持不变。外部文件导出与工程提交分开处理。

程序检查涵盖已声明的包结构、目标文字回读、未改部件字节和图层关系。隐藏状态不说明实际遮挡。文字是否超框、像素可见性、PowerPoint 另存重开、播放和业务判断需分别复核，详见[验收证据](ppt-acceptance.md)。
