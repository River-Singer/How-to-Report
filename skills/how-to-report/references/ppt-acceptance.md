# PPT产物来源与目标宿主证据

本合同负责技术接纳，关联当前作者稿、编译输入、最终 PPTX 和检查文件。业务判断、视觉质量与独立审计各自取证。

## 发布前后怎样复核

在包外工作目录运行 [report_engine.py](../scripts/report_engine.py) 的下列子命令。输出使用新路径，所有检查指向同一版文件。正文和备注遵守[汇报材料通用规范](report-standard.md)。

1. **先试排。** `measure --input author.json` 看 `copy_budget`、`voice_flags` 和布局报告。作者稿估算、构建阶段 SVG 与最终 PPTX 分开记。先去重或用合适图示，证据不足回查原件，布局失配再改槽位或关系。不要靠缩字、遮盖、转图片避开检查。
2. **再导出。** `build --input author.json --output built --geometry-policy computed --for-audience --pptx report.pptx --render-pngs` 先查文字墙、正文强调色滥用和封面倒挂，发布前再查候选 PPTX。用户明确锁定纯文字时，`--allow-text-wall` 只豁免这次构建的文字墙检查，其余门禁和独立审计照常。查看 `audience_gate` 与 `built/validation/ppt-export.json` 的 `audience_observations`。未加 `--for-audience` 的技术构建可保留问题供定位。未指定 `--pptx` 时没有最终文件证据。拒绝发布时先修正错误再以新路径重建，旧文件不能当成本轮输出。
3. **查实际文件。** `doctor --author author.json --build-dir built --pptx report.pptx` 查看 `ooxml_stats.audience_observations`。外来稿或[受管原稿](ppt-native-ops.md)可单用 `doctor --pptx report.pptx`。按实际演示顺序、`page_index` 和 `slide_part` 定位，先核对 `author_binding`，缺少本版依据时不能套用旧页的字数豁免或推断连线意图。隐藏页单列。
4. **独立审计。** 用干净上下文盲读正文、逐页看同版 PNG，再核来源与检查清单。计算稿填完真实结果后运行 `audit --build-dir built --pptx report.pptx --results audit-results.json`。核对 `pptx_audience_observations`、`objective_visual_blockers` 和最终判定。技术检查、审计骨架、旧清单或自动导出的 PNG 都不能替代独立审阅。无同版工程的外来稿按实际材料记录可核范围。

| 实物诊断 | 修正与复核 |
|---|---|
| `copy_over_200` | 常规中文页含图中标注，排除来源页脚与备注。201 字即超限，260 字只是密度分档边界。核对真实原样单据及绑定，英文档按 95/125 词分档。另查图片、图表内未提取的字。 |
| `text_frame_occluded` | 按 `target`、`masks` 找到文字框与后绘遮挡物。静态检查能识别受支持组合坐标中一个或多个不透明实心矩形完全覆盖文字框。将底板下移到文字层之后或重新排版。部分遮挡、透明、旋转、裁切、图片等未证实情形须看 PNG 并按需在宿主核实。 |
| `connection_requirements_unmet` | 按 `connections.issues` 复核[双端声明](svg-asset-pipeline.md#可编辑画布的原生连接)、目标、站点和端点接触。单端引线与装饰线按真实意图核对。单独查[整线避障](ppt-layout.md#按端口曲率与净距求解)、箭头和压字。 |

检查没有报错只说明已测范围内未发现相应问题。验收手拖吸附时，在 PowerPoint 副本上拖动节点后复查，再保存、关闭、重开复查。静态接触、程序移动和人工手拖分别记录，未测项目保持未验证。

## 手拖后复验弯曲半径

PowerPoint 可能在手拖节点后重新选择原生连接器预设。若原设计要求最小半径 8 个布局像素，保存副本后运行 `doctor --pptx edited.pptx --route-min-radius 8`。参数为有限正数，单位为 96 dpi 下的 px。省略参数时沿用原检查范围。

在 `ooxml_stats.route_radius` 查看实测条数 `measured`、低于下限的条数 `below_limit`、未能测量的条数 `unverified` 和可测线中的最小值 `min_radius_px`。`curves[]` 逐条列出页序、部件、对象编号、当前预设及半径。显示页上可测的 `curvedConnector2` 至 `curvedConnector5` 均参加复验，含无吸附声明的装饰弯线。直线和折线不计入。另查 `bound_ends` 和 `both_contact` 确认实际挂接情况。

- `DOC_ROUTE_RADIUS_BELOW_LIMIT` 表示存在弯曲过急的线。先调节节点间距或重新计算布局，再复查保存件。
- `DOC_ROUTE_RADIUS_UNVERIFIED` 表示缺少可测弯线、演示页序或几何依据。核对 `reason`、变换、调整量和重复编号。两类问题均使本次显式检查以退出码 2 停止放行。

通过仅覆盖当前保存件的半径。箭头、障碍、交叉、压字和下一次拖动仍须分别复核。

## 政策与迁移

正常 `report_engine.py control-init --input author.json --output control.json` 默认 `--validation-policy production-v1`。SDK `new_control_state()` 保留 `legacy` 默认以兼容旧调用；旧控制状态缺此字段也按legacy解释。status明确返回 `validation_policy` 与 `production_ready`，legacy的ready永远不产生production_ready。

生产政策要求build、target_render、content_review、visual_review、template-and-dataviz、editability六项当前检查；额外清单可以增加要求，不能删除这六项。真实执行者仍负责各项检查，工具不自动创建pass。

对旧状态通过control动作 `{"action":"upgrade_policy"}` 显式升级（具体动作键沿CLI现有action合同）。它保留调用/修复预算、问题、作者和产物历史及旧检查，记录政策迁移，并清当前产物绑定。重新绑定实际来源链和登记新检查前不能ready；旧检查不被改名为新执行。

## 手拖后复验连线与文字框的间距

端点仍吸附、弯曲半径仍合格时，连线也可能经过第三方标签。保存副本后运行 `doctor --pptx edited.pptx --route-text-clearance 6`，也可在同一条命令上加 `--route-min-radius 8`。间距使用 96 dpi 的布局像素，接受有限非负数。省略间距参数时不开启这项检查。

在 `ooxml_stats.route_text_clearance` 中查看完成核验的线框对数 `checked_pairs`，按 `connectors[].page_index`、`native_id` 和 `findings[].text_native_id` 定位。每个显示页单独匹配原生直连线、预设弯线与其余非空文字形状。只排除已绑定且实测站点接触的端点对象，保留组内其他文字。文字框按当前页实际变换计算，多段文字在同一框内只算一次。

| 结果 | 含义与处理 |
|---|---|
| `DOC_ROUTE_TEXT_FRAME_CONTACT` | 中心线接触文字框或进入框内，记入 `frame_contacts`。重新选位和布线，检查图层、箭头和实际文字。 |
| `DOC_ROUTE_TEXT_CLEARANCE` | 中心线避开原框，但碰到四边各扩出“所需净距加声明线宽一半”的闭矩形，记入 `clearance_conflicts`。应为标签增加间隔。 |
| `DOC_ROUTE_TEXT_UNVERIFIED` | 无适用线框对、重复编号、变换不明、线宽缺失、预设不受支持或超出检查预算，记入 `unverified`。依据 `reason` 补齐证据再查。 |

三类结果都会阻止本次显式检查通过，退出码为 2。沿整段检查，曲线用控制点凸包细分。闭矩形的角部留量偏保守。整稿最多检查 4,096 条线、32,768 对并记录 512 项发现，达到截断条件时保留未验证提示。这里只复核保存件的形状框与声明线宽。箭头、文字墨迹、图层遮挡、表格内文字、图表标签、母版、图像内部及后续拖动仍需另查。不能仅凭框接触就断言字迹受损。

## 生产绑定

Python接口：`bind_artifact(state, pptx_path, project_dir=compiled_project, export_receipt=None, final_binding=None)`。默认收据为工程 `validation/ppt-export.json`，默认map为PPTX旁的 `.final-binding.json`。正常CLI control action可传这些同名字段。

工具实际核对：

- 作者快照的project/revision/规范化document hash，与Controller及compile receipt相同；object-map和逐页顺序对应。
- export receipt实际绑定engine receipt、作者JSON、对象map、tokens以及每个已检查工程文件的原字节，输入集合没有增减。合法的空备注仍是可绑定输入。
- runtime/tokens/notes身份一致。生产接纳使用冻结工程里的备注；单独传给旧export API的外部notes覆盖没有冻结证明，不能进入此政策。
- 实际PPTX SHA、export收据SHA、final-binding artifact SHA及map自身SHA相符；最终ZIP对象roster与公开页关系重新核对。
- 新稿生产政策要求computed。custom computed和registered按编译器每页 `production_inputs` 分别披露；没有注册字段的历史computed收据标not_reported。legacy replay和native维护属于独立scope，不借此宣称新稿production。

绑定记录保存所读文件及字节摘要，登记检查和status再次核对。移动工程后需要重新显式绑定新位置，不能修改历史绑定路径后继承旧检查。源码和已冻结素材的网络locator不是已读材料证明。

这是一套本地一致性合同，不是数字签名。人为同时重写所有输入、收据与产物，不会获得“独立认证执行史”。final-binding当前仍只解析非背景静态shared-layout promotion，不能解释成所有对象的编辑许可。

## 类型化PowerPoint证据

`target_render`和`editability`的pass详情必须为JSON。版本与操作严格对应：`htr-host-evidence/0.1`支持全公开页target_render和`property=text`的editability；`htr-host-evidence/0.2`只支持`property=solid_fill_srgb`的editability。其他组合拒绝，接纳摘要返回实际输入schema，旧0.1摘要和scope保持原值。以下以0.1成图说明共同字段：

```json
{
  "schema": "htr-host-evidence/0.1",
  "kind": "target_render",
  "policy": "production-v1",
  "project_id": "本次作者ID",
  "document_revision": 1,
  "document_hash": "实际规范化作者SHA256",
  "artifact_sha256": "实际原稿PPTX的SHA256",
  "host": {"name": "Microsoft PowerPoint", "version": "实际版本", "build": "实际build或unknown", "platform": "实际平台", "fonts": "实际字体信息或unknown"},
  "collector": {"path": "实际采集脚本路径", "sha256": "脚本实际SHA256"},
  "saved_state": "disk",
  "source_unchanged": true,
  "source_sha256_after": "采集后原稿SHA256",
  "requested_pages": [1],
  "succeeded_pages": [1],
  "failed_pages": [],
  "not_run_pages": [],
  "renders": [{"page": 1, "path": "page-1.png", "sha256": "实际图片SHA256", "width": 1600, "height": 900}]
}
```

以上是字段说明，不能直接当真实证据。render覆盖全部实际公开页，页号唯一；工具解码图片并核真实尺寸/hash。图片、脚本、保存副本路径相对证据JSON或为明确本地绝对路径；拒绝父目录穿越和link/reparse。PowerPoint之外的backend不能冒充此政策的目标宿主。图片存在与可解码仅证明所声明的成图材料完整，不自动评价画面。

采集器另声明 `wrapper` 或 `observation` 时，这两项也须提供实际path/sha256，并纳入读取与持续复核。单脚本采集可以不含wrapper；不能声明附件却在接纳时忽略其字节变化。

editability复用共同字段，kind改为editability，requested/succeeded/renders覆盖实际修改页，并增加：

```json
{
  "operation": {"page": 1, "part": "ppt/slides/slide1.xml", "native_id": "实际ID", "property": "text", "before": "原值", "after": "改值"},
  "saved_copy": {"path": "独立保存副本.pptx", "sha256": "副本实际SHA256"},
  "reopened": {"closed_before_reopen": true, "artifact_sha256": "副本实际SHA256", "part": "保存后真实part", "native_id": "保存后真实ID", "text": "改值"}
}
```

工具核原稿的精确可编辑文本对象before、独立保存副本的公开页与对象after、关闭重开的声明及实际页图。只能据此说明一次明确的原生文字修改/保存重开，不能推广为整稿任意结构均可编辑。保存副本不成为生产当前稿：Office可能重排原生ID，原作者、旧map和旧检查不能直接套到副本。视觉、内容、数据表达审核各自留下实际检查结果。

0.2填充证据沿用共同字段，但operation的property为`solid_fill_srgb`，before/after为大写六位`RRGGBB`且必须不同，reopened使用`fill_srgb`字段代替text。另须提供`native_fill_reader: {"path": "实际读取helper.py", "sha256": "实际SHA256"}`，该附件与collector/wrapper/observation一样按真实字节读取并持续复核。采集器和接纳器独立核原稿与保存副本的唯一slide-local原生freeform、闭合可填充路径、显式不透明直接srgb及前后值；详细支持范围见[宿主观察](ppt-powerpoint-observation.md)。

填充reopened的part与native ID必须与operation完全一致，不能把另一个实际存在且颜色相同的对象当作目标。公开页映射、隔离副本SHA、关闭重开和修改页PNG要求仍保留，摘要scope为`isolated-native-freeform-solid-fill-save-reopen`。它只接纳该对象存储的直接填充变化，不判最终像素、几何等价、整组件重排或业务交付。文字与填充有各自证据，不能把其中一个scope描述成两者都已测试；Controller检查种类和生产政策不因新增fill而改变。

Pillow用于解码真实宿主页图，属于PPT运行依赖；此模块不进入独立BD发行。没有Office或相应真实结果时保留not_run，不能用单元测试的合成图片和声明作为用户成品检查。
