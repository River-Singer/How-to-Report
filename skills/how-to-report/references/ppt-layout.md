# PPT计算排版与底层布局合同

> **新稿优先走 `page.blocks` 积木轨（见 [SKILL.md](../SKILL.md#制作-pptx) 与 [积木手册](ppt-storybook.md)）**：先 `route` 选主视觉、再用 `draft --init` 组织 `slide_header` + 29 弹性拓扑 / 68 FT 图表 / `ui.custom_svg` + `source_footer`（自动页脚贴底与黑灰白主色）。本文件记录底层 `kind=layout` 求解器合同，供引擎扩展、定制容器与历史兼容使用；**严禁用手写裸 `column`/`grid` 纯文本框替代主图示**。

先完成页面的业务问题、证据与关系，再选择布局。`kind=layout`保留作者布局树，每次正常build按当前facts、profile和文字重新计算空间。AI填写容器、顺序、间距、尺寸约束及内容，叶元素不用填写frame。既有scene及template继续使用自己的合同。[作者工程](ppt-engine.md)、[组件系统](ppt-component-system.md)

新制作的一切排版和布局依靠算法和数学。正常CLI build默认`--geometry-policy computed`，接受layout树、可信参数模板及可重新执行的recipe_source。手写scene坐标会被拒绝并给出迁移建议。复现历史产物时显式使用`--geometry-policy legacy-replay`；收据会记录该身份。底层Python SDK为旧调用保留legacy-replay默认，调用者必须显式传`geometry_policy="computed"`才能声明计算制作。

## 从正常入口发现和调用

在包外工作目录运行 `atoms`，可取得一个能直接构建的最小作者工程。`atoms rich-text`、`atoms table`、`atoms image` 等返回可嵌入的 `node`。把需要的节点放进作者工程的 `pages[].layout.children`，为本稿实例设置唯一 ID、真实内容与样式角色。行、列、栅格和叠层在自己的父槽中组合这些节点。换行、对齐、对象宽高和最终位置交给同一正常构建入口计算。数据图保留数据系列，原生表保留单元格，制作 AI 手画的 SVG 作为局部图片放入树中。下方指令中的 `<Skill>` 是安装目录。

```text
python <Skill>/scripts/report_engine.py atoms
python <Skill>/scripts/report_engine.py atoms rich-text
python <Skill>/scripts/report_engine.py layouts
python <Skill>/scripts/report_engine.py layouts grid
python <Skill>/scripts/report_engine.py components topology
python <Skill>/scripts/report_engine.py library component.topology
python <Skill>/scripts/report_engine.py validate --input <author.json>
python <Skill>/scripts/report_engine.py build --input <author.json> --output <new-project> --pptx <new.pptx>
```

`layouts [row|column|grid|overlay|leaf]`直接读取求解器的字段、默认值、限制和示例；`components topology`直接读取拓扑实现的输入合同。两者与实际编译共用Python合同，不维护另一份可漂移的JSON Schema。[可运行合成样例](../assets/design-system/examples/computed-layout.json)包含文档流、Grid及节点拓扑，用于接口教学。

作者页使用`kind: "layout"`、`layout_version: "0.1"`、`layout: {根节点}`。节点有全稿唯一id。叶为`type: "leaf"`，其`element`保存text、shape、image、chart或component参数；element没有另一个id、frame或坐标。生成对象继承叶id，稳定ID可继续用于关系、patch和对象映射。非文字需要声明height、aspect_ratio或由容器明确分配尺寸。

```json
{
  "id": "overview", "kind": "layout", "layout_version": "0.1",
  "layout": {
    "id": "content", "type": "column", "padding": [48, 36, 48, 30], "gap": 20,
    "children": [
      {"id": "headline", "type": "leaf", "element": {"type": "text", "role": "title", "text": "本页判断"}},
      {"id": "evidence", "type": "leaf", "element": {"type": "text", "text": {"ref": "evidence-copy"}}},
      {"id": "comparison", "type": "leaf", "height": 260,
       "element": {"type": "chart", "chart_type": "column", "categories": ["甲", "乙"],
                   "series": [{"name": "数量", "values": [12, 18]}]}}
    ]
  }
}
```

事实引用使用同源 facts，例中的 `evidence-copy` 须在作者 facts 中声明。新稿与美化派生设计使用本项目 tokens 和纯色。已声明 profile 字节身份的作者工程，在更换 profile 后同步更新其身份。

### 全稿的字阶、颜色与间距

绑定 `report-14pt` 时，微软雅黑的主标题 `title` 为 22.4 pt、小标题 `heading` 为 16.8 pt、正文 `body` 为 14 pt、来源 `caption` 为 9 pt。正文颜色 `text` 为黑色 `#000000`，次要文字 `muted` / `textMuted` 为深灰 `#505050`。Classic 的 `primary` 为深蓝灰 `#333F48`，**`secondary` 为高饱和强调蓝 `#0077C8`（切勿把正文段落写成 `color: "secondary"`，次要灰文字必须用 `muted` / `textMuted`！）**。裸写 `layout` 含页脚时必须在根 `column` 设 `justify: "space-between"`，避免页脚悬空在半屏。相同业务含义跨页沿用其颜色，关键文字可用字重强调。[文字 profile](../assets/design-profiles/report-14pt.json) · [Classic 色卡](../assets/design-system/palettes.json)

该 profile 的 `spacing.xs/sm/md/lg/xl` 依次是 8、12、16、24、32 SVG px。给容器的 `gap` 或 `padding` 填对应数值，例如同组条目留 8 px，相邻两组留 24 px。沿实际阅读任务选择层次，用当前容器宽度测量换行和所需高度。表格与图表另沿各自组件的可读字号及内边距。[表格测排](ppt-tables.md) · [图表使用](ppt-chart-usage.md)

## 实际计算范围

| 类型 | 顺序与计算 |
| --- | --- |
| column | 已知宽度下测量文字及子容器高度，再按输入顺序放置；正文变长会推动后续节点 |
| row | 先分配宽度，再按实际宽度重测文字高度；grow、shrink经有界freeze/clamp分配，遵守min/max及文字最小高度 |
| grid | 先列宽后行高，按输入顺序行优先放置；支持正数px、auto及`{"fr": 正数}`轨道，缺省行按内容测高 |

尺寸和间距使用SVG px，PPT字号沿px×0.75转换。padding按left/top/right/bottom排列，也支持单个非负数。width/height及basis默认为auto，grow/shrink默认0，align默认stretch，justify默认start。需要分配剩余空间时显式设置grow或fr；需要收缩时显式设置shrink。auto宽按内容偏好处理，不能假定其等同浏览器CSS行为。

容器支持gap、padding、align、justify，以及可选surface背景，背景生成稳定的`节点id--surface`形状。容器本身主要承担空间计算，叶对象默认同scope平铺，局部组件保留自己的原生group。文字复用同一字体角色、行高、内边距和DrawingML估算器；超容量会返回诊断，不自动缩字、删文或拆页。节点、深度及轨道上限以layouts返回的limits为准。当前支持下述有限`column_span`，不支持百分比、row_span、wrap、subgrid、绝对定位及语义自动拆页。

### 跨列与语义视觉组合

显式列Grid的直接子项可声明`column_span: 2`，范围为1到列数的整数。程序按输入顺序放置，当前行剩余列不足就进入下一行，不回填前行空位；测量宽度为覆盖轨道之和加内部沟槽。跨列适合共同底座、共享平台或需要主次宽度的证据区，不代表文本自动跨栏续排。`rows`须符合实际占用行数，`grid_cell`记录零起始行列、span及分配宽度。跨列的最小宽度不足时按fr权重（auto权重1）增加可伸缩轨道的下限；这是保守的单调约束算法，不是完整CSS内在轨道协商。与auto_fit同时声明column_span、或uniform_components配合大于1的span会明确拒绝。旧单格Grid接口不变。

容器`surface.accent`可声明`{"kind":"rail","color":"primary","thickness":4,"gap":12}`。rail沿左边、rule沿上边、bracket沿左边及上下短折返建立分区；程序根据容器实测尺寸生成原生矩形，颜色继承tokens，禁止渐变。有效padding在相应边至少预留thickness+gap，防止装饰覆盖文字；作者padding不被改写。bracket折返长为短边的四分之一，受容器宽度及线宽约束。稳定ID为`节点id--accent-rail/rule/top/bottom`；报告记录effective_padding和accent_ids。背景与accent属于装饰，不计入信息占用面积。该能力适用于有语义的组别和层级，不应给每个段落重复加边框。

`row/column`显式声明`connect:"sequence"`才会生成相邻直接子项之间的有向连接，至少两项且gap大于0。端点必须是未旋转的区域形状叶或有surface的子容器，并且形状预设提供连接点。横排使用right→left，竖排使用bottom→top，computed连接器默认取Classic diagram线色与1px线宽，并可在PPT继续编辑；旧scene没有显式样式时保持其原primary/2px默认。并列能力、平级比较不声明sequence；引擎不根据位置推断因果。层序固定为父背景→父accent→关系线→子树，关系线位于子节点后方；connector_ids、端点ID和relation_ref可追溯。没有任意障碍路由，也没有全局CSS zIndex或自动原生容器group。

仅在`connect:"sequence"`的row/column上可加`connector_style`，闭合字段为`stroke`、`stroke_width`、`stroke_dash: solid|dash|dot`、`start_marker/end_marker: none|arrow|circle`和兼容`arrow`布尔值。不声明end_marker/arrow时仍为有向顺序；同时声明二者须一致。端点与几何仍由solver计算；显式圆端点不自动表达业务因果。虚实段长、线色/线宽和标记集合单源维护于classic.styles.diagram，SVG与原生DrawingML共同消费；scene非直线连接器尚不支持端点标记。形状或surface可用`fill:"diagram_band"`读取同源弱灰带，仍采用纯色填充。

可同时用已有chevron/ellipse等注册形状、progress-ring和拓扑组件表达方向、循环或比例，再用上述容器管理层级。算法负责尺寸、间距与端点；作者负责保证关系及形状语义成立。SVG和原生PPT沿同一场景顺序导出，几何通过后仍需查看PowerPoint成图。

底部对齐的layout文字会按同一运行时可见下降部计算最小底部安全内边距。作者已留足空间时保留原值，空间不足时只在求解场景写入有效insets，原作者树保留原值。布局报告的computed_text_insets记录请求值、有效值和计算原因，实际字号与行距保持作者样式。

### 组件内在尺寸与自动小多图

`leaf.sizing="intrinsic"` 支持 `progress-ring`、`partition`、`comparison`、`paragraph-flow` 与 `evidence-map`。作者省略 `height`，程序先取得实际列宽，再调用与组件渲染相同的文字测量、段距及行高公式计算自然高度，包括 notes、富文本 runs、换行、数字与条件说明。测量是一次直接计算，不试探外框高度，不缩小字号。自然高度与固定结构宽度约束记录在 `component_intrinsic`；显式高度仍可使用，但必须容纳实测内容。

`progress-ring` 的环内数字包围矩形必须落入圆孔，由矩形对角线及 hole_size 计算最小直径。文字变长增加文字槽及整体高度，不单独缩小该环或字号。`partition` 取各列所需高度的最大值，`comparison` 累加行内容及约定间距，`paragraph-flow` 累加实测段落和统一段距，`evidence-map` 对每行取三列最大高度后累加。未启用 intrinsic 的现有显式高度/长宽比继续沿旧合同；其他图表和拓扑不能据此宣称自动测高。

```json
{
  "id": "ratios", "type": "grid",
  "columns": {"auto_fit": "content", "max_columns": 5},
  "uniform_components": true, "column_gap": 16, "row_gap": 12,
  "children": [
    {"id": "ratio", "type": "leaf", "sizing": "intrinsic",
     "element": {"type": "component", "component": "progress-ring",
       "value": 25, "total": 100, "label": "样本／总体",
       "text_roles": {"label": "body", "value": "heading", "detail": "body"}}}
  ]
}
```

自动列数从 max_columns（默认 12，且不超过子项数）向下枚举。各候选都在真实列宽重测内容，选择所需总高度最少的可行方案，高度相同选较多列；确定的父容器高度仍是容量上限。可断行中文的整行偏好宽度不是硬下限，不可断词和环内数字必须可读。`auto_fit` 也可以是正数，表示最小轨道宽度；此模式可用于已有非 intrinsic 叶对象。自动列数不能同时指定 rows，末行空位不拉伸成更大的图。

`uniform_components=true` 要求直接子项都是 intrinsic 环，且 hole_size 相同。算法取同组最大环径及各类文字槽高度，使所有行的实际环径、标题、分母与 detail 位置一致。`row_gap`/`column_gap` 默认为 `gap`，管理组件之间的间距；文字行距及段距仍由字体规范的 `line_height`/`paragraph_gap` 管理，两者不能互换。

内在高度还包含末行文字的可见下降部安全留白 `bottom_padding`，复用现有运行时包络并扣除已有底部 inset；同组取最大值。它由测量器计算，不是作者填写的固定补偿值，也不改变旧显式 frame 组件的行为。DrawingML 行进高度与保守可见包络的口径分别保留，不降低质量检查阈值。

固定尺寸对应显式 width/height；hug 对应省略高度后的实测自然高度；fill 沿已有 grow/fr 分配外部空间。填充外框不会放大 intrinsic 环或缩小文字。若内容在一列或父级高度仍放不下，返回节点路径和容量错误，不自动删项、缩字或分页。

`layouts`、`components progress-ring` 可发现上述字段和支持范围。求解报告记录 `component_intrinsic` 和 `grid_selection`，求解场景中的 `computed_layout_metrics` 由算法写入，作者输入不可指定。测量采用当前 DrawingML 估算器，不等于 PowerPoint 实际成图；仍需目标软件走查。[可直接 build 的内在尺寸样例](../assets/design-system/examples/intrinsic-small-multiples.json)支持事实和 detail 变更后重排。

### 快速布局预检

```text
python scripts/report_engine.py layout-preflight --input author.json --page page-id --output layout-check.json
python scripts/report_engine.py build --input author.json --output build --geometry-policy computed --pptx result.pptx
```

预检默认 `computed`，可重复 `--page` 只检查指定页；省略则检查全稿。它使用正常构建的 tokens/profile、事实计算、layout/recipe 展开、组件展开、SVG 文字适配和字号下限检查，不创建完整构建工程、不导出 PPTX。标准输出和可选新建 JSON 报告包含逐节点几何、不可行节点、约束轴、需要与可用空间、缺口，以及读取验证、tokens/facts、布局、组件展开和渲染验证的实际毫秒计时。失败返回非零，仍可保存失败报告；不能覆盖历史报告。总耗时包含子阶段，不能再与子阶段相加。

预检通过只说明这次已执行的几何/文字检查通过，不代表全稿内容正确、完成 PowerPoint 成图验收或自动分页。最终交付仍走正常 computed build 与目标软件复核。

## 底层计算拓扑（旧兼容原语；新稿请用 29 种弹性 `ui.*` 图示）

> **注意**：日常汇报的阶段推进、流程图、甘特、架构、组织图、思维导图等请直接使用 `page.blocks` 下的 29 种弹性 `ui.*` 积木（如 `ui.chevron_flow`、`ui.step_sequence`、`ui.gantt_roadmap`、`ui.swimlane_flow`、`ui.process_flow`），避免使用本节旧版 `component: "topology"`（其默认 `node_width ≤ 160px` 且 `arrow: False`，中文阶段卡易断字且无箭头）。

使用`type: "component", component: "topology"`，在scene中声明frame，或放进layout叶让求解器提供frame。`layout`选择tree、layered、radial、cycle或arch，nodes和edges保存参数化节点及关系。拓扑根据文字及可用空间计算原生形状、标签和同group连接器，继承当前tokens。树核父子关系，layered计算有向层级，radial/cycle按圆周分配，arch按椭圆弧计算。

arch的可选interior接受同一种布局树，在弧内安全矩形中调用相同求解器，可继续放Grid、文字及普通组件。interior首版禁止递归topology。可选实色弧带及标记能力以components topology返回的合同为准。首版连接器为原生直线，可声明箭头；不声称实现任意折线路由，穿过非端点节点或不能安全容纳时明确失败。

`layout: "cycle", variant: "arrow-ring"`提供3–6个阶段的厚曲箭头闭环，适合持续改进、生命周期或重复流程。各阶段等角度分配，只表达定性顺序，不能解释为数值占比。程序根据容器尺寸及阶段数计算圆半径、弧体、宽箭头、缝隙和水平文字安全区；每个弧段为原生可编辑自定义形状，标签为独立原生文本。正向或逆向显式闭环分别改变箭头方向；不会另叠直线连接器。默认cycle仍保留原有节点连线模式。

厚曲箭头采用当前全局palette的categorical顺序，未指定palette时使用classic；可显式设节点fill，默认文字颜色按实际背景选择可读的深色或白色。安全区检查排除中央孔及箭头尖端，文字放不下即报错，不缩字。该variant不接受node_width/node_height、节点width/height/shape/stroke或组件paint style；node_padding控制弧内文字净距，node_gap检查标签间距。当前不支持内嵌中心内容、徽标或任意路径布尔。完整参数和可调用示例沿`components topology`以及`library component.topology`读取。

## 单图标发现与使用

```text
python <Skill>/scripts/report_engine.py icons --offset 0 --limit 20
python <Skill>/scripts/report_engine.py icons <key>
python <Skill>/scripts/report_engine.py library --kind icon --limit 20
python <Skill>/scripts/report_engine.py library icon.<key>
```

返回独立SVG、预览、源页及shape ID。847个源图标按原PPT逐项保留，另有24个兼容别名；列表分别计数，不把别名当作新增源图标。未核语义的图标保留原页和shape ID键，通过预览选择，不能凭图形编号猜业务含义。template中已有icon_key槽可直接使用这些键，并继承主题色；后端将内联矢量路径转为原生几何。自由layout中可以用普通image叶引用返回的包根相对asset_ref，按library详情中的usage传`--assets <Skill目录>`，该方式属于SVG图片对象。两种输出的编辑能力分别披露。

## 修改、收据与检查

正常JSON Pointer patch可以修改facts、text或布局参数，生成新revision。新作者仍保留布局树，随后build会重新求解。新compose结果保存recipe_source；计算模式每次按当前facts和tokens重新执行该请求的有限算法，忽略缓存elements。修改recipe内容时patch recipe_source下的slot，修改自由布局时patch layout树。早期只保存scene的compose作者可从原请求重新compose，或以明确历史身份复现。recipe仍使用其有限slot分配，不声称具有通用文档流。

项目保留`inputs/presentation.project.json`原树，并逐layout页输出`layout/*.report.json`与`layout/*.scene.json`。报告记录节点frame、测量范围、实际算法版本及bounds；scene记录当前展开后的原生对象。两者携带source_page_id、作者/facts/tokens哈希、revision和编译源身份，文件哈希进入engine-receipt及object-map。topology的计算报告保留在生成group的metadata中。

CLI容量或语法失败返回`valid: false`、`error`及实际可用的diagnostic，包括node_id、path、axis、available、required、overflow_px及建议。所有页成立后再暂存发布，失败不会发布残缺项目。实际PPT成图、文字编辑、图表工作簿和整组移动继续按目标操作复核；工程计算通过不等于用户质量验收通过。

## 同槽叠放与绘制顺序

`overlay` 把多个直接子项放进同一格。一格可容纳主图、标注和说明面板。引擎测量每个子项，按两轴上最大的外框和父级 padding 计算容器。父 `align` 和子 `align_self` 控制水平对齐，父 `justify` 和子 `justify_self` 控制垂直对齐。可用 `start`、`center`、`end`，水平另支持 `stretch`。固定高度或内容测得的高度须能容纳每个子项；空间不足时求解器报告节点及所需尺寸。需要留边时使用正 margin。

先看哪些对象必须同时可见。例如底板衬在图后，差额标注放在图前并避开柱端读数。在 row、column、grid、overlay 的 `paint_order` 中把全部直接子项 ID 从底至顶列出一次。省略此项沿用 `children` 顺序。父容器先画自己的底板、强调线和顺序连线，再按声明绘制完整子树。组件内的图元、文字和分组保持组件自身的次序。跨组覆盖需在这些组的共同父容器编排。作者树的遍历、网格选位、文字测量和 wireframe 的逻辑读序独立于绘制顺序。PPTX 对象前后次序跟随实际绘制；报告中的逻辑读序只描述作者声明。

`layouts overlay` 可查约束；Storybook 中 `wireframe.annotated-figure` 有一页可下载的实例。构建目录的 `layout/*.report.json` 中查节点的 `child_order`、`paint_order` 和 frame，再以 `measure-layout` 的 SVG 遮挡记录和最终 PPTX 预览核对标注可见性。
