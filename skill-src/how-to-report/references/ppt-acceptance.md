# PPT产物来源与目标宿主证据

此合同负责技术接纳。它把当前作者、实际编译输入、最终PPTX和检查文件连起来；来源一致并不证明业务判断、视觉质量或独立审计通过。

## 政策与迁移

正常 `report_engine.py control-init --input author.json --output control.json` 默认 `--validation-policy production-v1`。SDK `new_control_state()` 保留 `legacy` 默认以兼容旧调用；旧控制状态缺此字段也按legacy解释。status明确返回 `validation_policy` 与 `production_ready`，legacy的ready永远不产生production_ready。

生产政策要求build、target_render、content_review、visual_review、template-and-dataviz、editability六项当前检查；额外清单可以增加要求，不能删除这六项。真实执行者仍负责各项检查，工具不自动创建pass。

对旧状态通过control动作 `{"action":"upgrade_policy"}` 显式升级（具体动作键沿CLI现有action合同）。它保留调用/修复预算、问题、作者和产物历史及旧检查，记录政策迁移，并清当前产物绑定。重新绑定实际来源链和登记新检查前不能ready；旧检查不被改名为新执行。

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
