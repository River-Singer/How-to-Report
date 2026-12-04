# PPT组件库与Storybook

新稿沿 How-to-Report 确定内容路线和[本页表达](ppt-design-preflight.md)。需要取用库中组件时，在这里查看预览，根据实际字段、数据和容量提交参数。作者也可以直接声明计算布局，由引擎测量文字和分配位置。局部 icon / illustration 可沿[受控 SVG 资产](svg-asset-pipeline.md)进入 computed 图片容器。数据图表、关系图和 PPTX 沿引擎支持的合同制作。已有可读原图可放入 image 容器，必要且缺失的图按授权设明确占位。确需新增绘图能力时，扩展引擎并验证后再调用。

取组件前先沿[PPT交接](ppt-handoff.md#页面视觉语法与篇幅预算)定本页视觉语法和篇幅预算。同类数据成组选型，统一图种、可比尺度/尺寸、色义与标签位置，再填入各自真实口径；不要为了多用图种而混搭，也不把无分母绝对量伪装为环形比例。主内容与侧栏、等权比较及重复小图的排布先用[栅格设计选择](ppt-grid-design.md)判断，再以现有嵌套row/column/fr-grid表达；这些设计建议不是新增注册asset，不能编造asset ID。跨列仅使用当前明确支持的column_span，不编造row_span/subgrid字段。先尝试在授权内合页，不能让单个组件预览的巨大尺寸决定页面数量。

这条制作规则不替代How-to-Report的材料分析、听众表达和叙事取舍。组件可以生成清晰的比例图，不能替用户确认数据分母、因果与动作依据。

全局配色的注册色卡、来源、语义角色、对比度与调用方式见[色彩标准](ppt-color-standard.md)。AI通过`palettes [ID]`查询并选择工程级`palette_id`，由engine统一解析；需要套用用户企业 PPTX 母版时使用下方 `Theme Pack`；原生源保真取用保留源色。

## 双轨创作：39 个中层积木（含 19 个论证/流程/甘特/拓扑/路线图/假设对比与决策主图示 + 模板资产桥）、原生 `canvas_svg` 与企业母版 Theme Pack

**分工：主图示承担论证，积木骨架承担版面；同页多拓扑须分整体局部与主次矛盾。** 总规则见[汇报材料通用规范](report-standard.md)第 6–10 条；各图示代表的精确逻辑关系、真实汇报场景、禁用边界及 4 种「整体与局部 · 主次双拓扑」组合范式（`split` + `focus_role: "focal"/"context"` + 窄栏自动竖排）详见[主次焦点编排与图示逻辑选型](diagram-logic-and-focus.md)。可用 `report_engine.py discover --logic <关键词>` 按逻辑关系检索。每页的论证、流程、计划与结构关系由一张主图示承担，占版面一半以上，优先使用参数化主图示积木：

| 积木 | 适用论点与结构 | 关键参数与校验 |
|---|---|---|
| `ui.status_track` | 总体受控、风险在哪（状态轨道） | `items[{label,status:done/active/risk,note}]`，自动分组计数；可选 `callout` 与 `summary` |
| `ui.fork_paths` | 不处理会怎样、建议怎么办（因果分岔） | `source`、可选 `cause`、`paths[2–3]{title,tone,points,outcome,tag}` |
| `ui.interval_timeline` | 下一步安排（真实间隔时间轴） | `events[{date 或 offset,label,action,owner,emphasis}]`，按真实间隔排布，相撞报错 |
| `ui.composition_bar` | 整体构成与占比条 | `parts[{label,value,tone}]`、`total`、`unit`；部分之和不等于合计即报错 |
| `ui.process_flow` | 端到端业务/审批流程图 | `nodes[{id,label,kind:start/step/decision/end,lane:0/1,note,tone}]` + `edges[{from,to,label,tone}]` |
| `ui.swimlane_flow` | 跨部门责任 × 阶段泳道图 | `stages[2–5]`、`lanes[2–4]`、`nodes[{id,lane,stage,label,tone}]` + `edges` 跨泳道箭头 |
| `ui.gantt_roadmap` | 进阶甘特路线图（基线/延期/里程碑/今日线） | `start`、`end`、`tasks[{name,group,start,end,progress,baseline_end,owner,milestone}]`、`status_date`、`milestones`、`dependencies` |
| `ui.house_pillars` | 房型图 / 战略屋 | `roof`、可选 `beam`、`pillars[2–4]`、`foundation`、可选 `side_rail` |
| `ui.architecture_frame` | 分层架构框架图 | `layers[2–5]{name,modules 或 groups,tone}`、可选 `left_rail` / `right_rail`、`flow_arrows` |
| `ui.tree_diagram` | 树状图（组织治理树 / MECE 拆解树） | `direction: top_down / left_right` + 2–3 层递归 `root{label,subtitle,tone,children}` |
| `ui.decision_tree` | 二叉树 / 是非条件决策树 | 2–4 层递归 `root{question,yes,no,yes_label,no_label}` 至 `{outcome,detail,tone}` |
| `ui.cycle_loop` | 闭环飞轮图（3–6 阶段循环） | `center{title,subtitle}` + `stages[3–6]{title,detail,badge,tone}` |
| `ui.quadrant_matrix` | 2×2 决策象限图 | `x_axis`、`y_axis`、`quadrants`、`items[{label,x:0..100,y:0..100,tone,size}]` |
| `ui.workstream_roadmap` | 工作流季度/阶段路线图 | `periods[2–6]`、`workstreams[2–6]{name,owner,items[{label,start_col,span,tone}]}`、可选 `current_period`、`gates` |
| `ui.chevron_flow` | 价值链大箭头图 | `stages[3–6]{title,badge,subtitle,items,metric,tone}`，咬合大箭头 + 下挂交付/指标卡 |
| `ui.funnel_flow` | 漏斗转化图 | `stages[3–6]{label,value,unit,note,tone}`，校验单调递减并自动算步进转化率与总转化 |
| `ui.venn_overlap` | 2–3 圈交集定位图 | `sets[2–3]{label,items,tone}` + `intersection{label,detail,tone}` |
| `ui.as_is_to_be` | As-Is / To-Be 假设对比与反驳论证图 | `as_is{title,metric,points}`、`assumptions{actions,premises}`、`to_be{title,metric,delta,points}`、可选 `rebuttal{concern,response}` |
| `ui.decision_ask` | 四要件需决策与需协调支持卡 | `decisions[1–3]{topic,options,recommendation,impact,owner,deadline}`、可选 `supports[0–2]{blocker,ask,owner,deadline}` |
| `ui.template_design` | 历史模板资产直通桥（42 套派生设计） | `design`（如 `design.strategy/house-3`）+ `content`；`discover --templates` 可浏览全部 42 套 |
| `ui.budget_bridge` | think-cell 级财务瀑布桥 | 支持 `start.segments` 首尾/小计自动堆叠、`comparisons` 多组差额百分比与 `brackets` 跨列小计括号；支持 `refresh` 从外部 `.xlsx`/`.csv` 刷新 |

所有主图示积木生成原生可编辑 `canvas_svg`：标签均衡折行且放不下直接报错要求缩短（不缩字不截断）。排版规则：**单页仅含 1 个主拓扑时自动水平+垂直中央居中；双拓扑或多块页默认顶部贴齐页眉线（16px 紧凑顶距）且页脚贴底**。积木覆盖不到的独特业务隐喻再手写 `canvas_svg`。

### 1. Track A：39 个精选 Storybook 中层积木 + 7 张视觉 Contact Sheets

面向企业汇报骨架、预算立项、项目推进与甘特、方案架构、论证流程、拓扑结构及路线图/假设对比/决策，引擎内置 39 个中层 `ui.*` 积木（在 `page.blocks` 或 `layout` 树中声明，支持 `split` 分栏与 `focus_role: focal/context`），统一编译为 `presentation_layout.py` 测排树并继承 `report-14pt`、当前主题色与 `facts` 动态引用：

| 分组 | 随包视觉总览（Contact Sheet PNG） | 包含积木 ID |
|---|---|---|
| 通用骨架（5） | [01-skeleton-blocks.png](../assets/design-system/contact-sheets/01-skeleton-blocks.png) | `ui.slide_header`, `ui.source_footer`, `ui.callout_banner`, `ui.badge_row`, `ui.kpi_strip` |
| 预算与立项（5） | [02-budget-proposal-blocks.png](../assets/design-system/contact-sheets/02-budget-proposal-blocks.png) | `ui.budget_bridge`, `ui.evidence_table`, `ui.compare_columns`, `ui.decision_matrix`, `ui.risk_mitigation_rows` |
| 活动与项目推进（6） | [03-activity-project-blocks.png](../assets/design-system/contact-sheets/03-activity-project-blocks.png) | `ui.stage_table_with_rules`, `ui.numbered_list`, `ui.icon_step_flow`, `ui.calendar_gantt`, `ui.gantt_roadmap`, `ui.milestone_band` |
| 架构与模板桥（5） | [04-architecture-review-blocks.png](../assets/design-system/contact-sheets/04-architecture-review-blocks.png) | `ui.layer_stack`, `ui.hub_spoke`, `ui.input_platform_output`, `ui.annotated_figure`, `ui.template_design` |
| 论证与流程图示（6） | [05-argument-diagram-blocks.png](../assets/design-system/contact-sheets/05-argument-diagram-blocks.png) | `ui.status_track`, `ui.fork_paths`, `ui.interval_timeline`, `ui.composition_bar`, `ui.process_flow`, `ui.swimlane_flow` |
| 拓扑与战略结构（6） | [06-topology-architecture-blocks.png](../assets/design-system/contact-sheets/06-topology-architecture-blocks.png) | `ui.house_pillars`, `ui.architecture_frame`, `ui.tree_diagram`, `ui.decision_tree`, `ui.cycle_loop`, `ui.quadrant_matrix` |
| 路线图、假设对比与决策（6） | [07-roadmap-value-blocks.png](../assets/design-system/contact-sheets/07-roadmap-value-blocks.png) | `ui.workstream_roadmap`, `ui.chevron_flow`, `ui.funnel_flow`, `ui.venn_overlap`, `ui.as_is_to_be`, `ui.decision_ask` |

```text
python <Skill>/scripts/report_engine.py ui-blocks --sheets
python <Skill>/scripts/report_engine.py ui-blocks --group budget
python <Skill>/scripts/report_engine.py ui-blocks ui.budget_bridge
```

### 2. Track B：局部原生可编辑 `canvas_svg`（`htr-svg-editable-0.2`）

在任何 `kind: layout` 页面的叶节点中可直接声明 `{"type": "canvas_svg", "svg": "<svg viewBox='...'>...</svg>"}`（或安全相对路径 `"svg_path": "diagrams/flow.svg"`），或在 `ui.icon_step_flow` / `ui.annotated_figure` 中内嵌：

- **零登记仪式**：自动计算 `sha256`、`viewBox` 与 `aspect_ratio`，无需声明 `assets.visual` 的 11 个登记字段。
- **原生形状导出**：引擎按槽位等比缩放并烘焙仿射变换（含弧线 `A` 转三次贝塞尔与 `dominant-baseline` 归一化），输出 `<g data-pptx-object="group">`，在 PowerPoint 中生成原生可编辑 `<p:grpSp>` 形状组；仅当包含 `filter`/`mask`/`clip-path`/`url(...)` 等不支持特效时自动降级为 `vector_picture_fallback` 并在 `content-diagnostics.json` 记录。
- **硬底线护栏**：通过共享 `text_measure` 检查缩放后所有 `<text>` ≥9pt（`canvas_svg_text_too_small`）且不超出槽位（`canvas_svg_text_overflow`）；拒绝 `<script>`、事件属性与外部 URL。

### 3. 企业母版 Theme Pack（`how-to-report.theme-pack.v1`）

当用户提供公司 PPTX 模板时，抽取可迁移主题包并在 `brief.theme_pack` 绑定：

```text
python <Skill>/scripts/report_engine.py theme-extract --pptx <company-template.pptx> --output <theme-pack-dir> --confidentiality "内部机密 · 严禁外传"
```

- **动态覆盖项**：12 个 PowerPoint 主题色槽（自动同步 `ppt/theme/theme1.xml`、表格、68 种 `chart.*` 与 19 个 `ui.*` 积木）、主/正文字体映射、角色背景（`cover` / `content` / `closing` 映射至同一 SlideMaster 下的独立 SlideLayout）、Logo、页眉色带、页脚与密级栏。
- **始终锁死护栏**：正文 14pt/底线 9pt 字阶、零文本截断/重叠、内容页表格/图表/卡片纯色清晰度底线；未绑定 `brief.theme_pack` 时仍严格维持 Classic 纯白底与纯色规范。

### 4. 已打通的派生设计与混排能力

- `design.chart/*`（如 `design.chart/side`、`design.chart/wide`）支持通过 `chart_asset` + `chart_data` + `chart_options` 直接接入 68 种 `chart.*` 算法图。
- `wireframe` 槽位包裹带 `template_design_source` 的 `design-block` 时，父槽分配的根外盒尺寸字段（`grow`/`basis`/`width` 等）不影响模板设计计数校验。
- `native:business-blue:p0250:page` 已补齐 `inclusive-date-duration` / `schedule-gantt` 关系标签，可通过 `library --relationship inclusive-date-duration` 直接检出。

## 浏览与取用

派生设计的整页调用与多模块同页组合见[模板派生设计](ppt-template-designs.md)。默认目录先展示用户指定的原生甘特页，日常汇报随后可浏览可执行设计与组合方案。父级排布可按结构层单独筛选。当前137个派生设计保留显式调用入口；同源的137个原结构档案单独筛选，不重复计为独立设计。33个撤下设计及对应原结构资产已从安装包删除，历史备份不参与发现。日常汇报采用daily-report公开偏好，复杂大拓扑低优先；架构或营销任务可显式切换场景。

```text
python <Skill>/scripts/report_engine.py storybook-export --output <new-site>
# 需要合并已导入的原生资产时再加 --catalog <native-catalog>
python <Skill>/scripts/report_engine.py catalog --query <关键词>
python <Skill>/scripts/report_engine.py catalog <asset-id> [--catalog <additional-native-catalog>]
python <Skill>/scripts/report_engine.py chart-assets --executable true
python <Skill>/scripts/report_engine.py chart-assets <chart-id>
python <Skill>/scripts/report_engine.py library --kind chart --executable true
python <Skill>/scripts/report_engine.py library chart.column
python <Skill>/scripts/report_engine.py library <template-or-component-id>
```

导出目录内`index.html`可离线直接打开。列表按资产层级（结构原型、组件、视觉参考、设计规范）、类型、来源、图表关系和关键词过滤，每页24项，详情按256项分片加载。图标独立展示。原生页、组合和叶对象保留父子导航、稳定身份和来源，隐藏及兼容分支默认不展示。

原生对象预览使用原PowerPoint页面的对应区域，可能包含邻近或遮叠对象，不能据此宣称已取得孤立组件的实际成图。图表预览由engine使用明确的合成示例数据编译SVG。实例导出仍应核实际PPTX，原稿685页保真证据不会自动覆盖任意新组合。

## 原生资产库

```text
python <Skill>/scripts/report_engine.py catalog-import --sources <sources.json> --output <new-catalog>
python <Skill>/scripts/report_engine.py catalog-build [--catalog <additional-catalog>] --request <request.json> --pptx <new.pptx>
```

sources为列表或仅包含sources字段的对象，每项包含id、project和可选preview_dir。project指向已提取的原生工程。源依赖压缩存储，目录按页分片。保持目录完整即可搬迁；Storybook只是索引和预览，不携带生成所需的全部资产包。

安装包默认包含用户指定的 `native:business-blue:p0250:page`，对应原商务蓝第250页“年度工作计划”；在 `library --kind native-page`、native `catalog` 与 Storybook 均可发现。该精确身份获得用户显式偏好，保留原蓝色、任务—月份—进度—负责人结构及原生图形；简化的09a/09b参数设计保持各自身份。来源、单页闭包和便携预览见[随包原生档案](../assets/native-catalog/README.md)。省略 `--catalog` 即可离线取用；指定外部目录时与随包目录合并，相同ID身份冲突拒绝，同一来源与完整资产身份一致时采用显式目录的真实owner。默认调用不依赖本机路径；外部调用仍需要其实际目录和source pack。

此页 `automatic_reflow=false`，偏好排序不赋予computed布局资格。它支持原样重建和源字符数上限内的单run文字替换；字符数上限不是字形测量，替换后须复核实际显示。它没有任务/日期/进度的语义输入合同，也不自动重排时间条、菱形或今日线。需要内容变化后的计算重排时继续选用具备相应能力的design与正常computed入口。

请求形式如下，使用实际查询得到的asset ID和text slot ID。

```json
{
  "asset_ids": ["<registered-asset-id>"],
  "columns": 1,
  "texts": {"<registered-asset-id>": {"t0": "替换文字"}}
}
```

位置、间距、缩放及多项网格由engine计算。原生资产以原稿几何和样式为基础，长文本、增删节点、跨组连接和不支持的高级对象按该资产合同处理，不能擅自补坐标。原样取用保留原稿渐变；进入新稿或美化派生设计时统一用本项目tokens覆盖设计样式，禁止渐变填充。直接可编辑的文字槽位以`capabilities.text_slots`为准。

## 图表参数

```text
python <Skill>/scripts/report_engine.py chart-build --request <request.json> --output <new-project> --pptx <new.pptx>
```

请求必须提供asset和data，可选options及palette_id。Storybook详情中的示例可编辑并下载；下载后运行显示的正常CLI命令，由engine重新校验与计算。网页当前图片是已生成的示例，修改输入不会让浏览器自行猜测图形或几何。

混合页面使用详情中的“复制栅格块”或“下载栅格块”：它保留当前编辑的数据/options及显式aspect_ratio，直接插入grid-compose请求的`pages[].groups[].blocks`。块没有frame/height，不必先做独立整页chart story；每个块使用唯一ID，外层`brief.palette_id`统一配色。随后执行`grid-compose`得到持久layout作者稿，再正常computed构建。aspect_ratio只是作者尺寸约束，不是对所有图种及标签的自动测量保证。整页chart-build请求保持兼容。

Storybook与library共用实时chart目录，不重复展示旧`chart-vocabulary.*`兼容词汇记录；真实绘制ID为`chart.*`。这些资产输出可编辑形状，数据变更后重新计算；只有原生chart_type入口生成带工作簿的Excel原生Chart。成功构建的对象映射及收据按`chart_source`、`chart_assets`、`native_charts`区分记录。

全部词汇按FT九类收录，可执行状态来自当前实现；待实现图种不能提交生成。说明中分别给出数据形态、场景、禁用条件、编辑能力与限制。缺地图几何、期间、分母或分布明细时不能用占位图片伪装真实数据图表。

参数模板、组件和recipe沿`library`及正常`build --geometry-policy computed`生成。底层primitive仅作为引擎实现合同展示，不能作为AI直接手填frame的新稿入口。统一报告样式沿report-14pt profile；源原生对象则明确保留原样式。

## 全局配色

色卡类型同时展示真实引擎预览、语义角色、分类/顺序/发散色列、对比度和参考来源。当前只提供用户指定的Classic；原RGB、派生角色与旧色卡移除边界见[色彩标准](ppt-color-standard.md)。

命令行通过`report_engine.py palettes [ID]`查询列表或完整合同。色卡详情同时显示预览主题与当前生成请求采用的主题；点击“应用此配色”会同步全局选项、实色色块和请求。

顶部“全局配色”默认为保留现有配色，不改变现有输出，保留请求中已有或用户手填的palette_id。选择色卡后，下载和复制的作者工程及recipe请求写入`brief.palette_id`，图表请求写入顶层`palette_id`。切回“保留现有配色”会恢复全局覆盖前的主题。正文仍为14pt，颜色沿Classic正文黑、次要深灰，颜色不能替代数据标签或状态文字。

选择配色只同步生成请求和显示实色色块，其他静态预览仍显示已经生成的颜色；执行engine后才获得新的SVG/PPTX。原生页/组合/原子请求及多原生选择不会注入palette_id，保持源色。图片内部和显式固定色按资产实际能力处理，不假定全局token会重着色所有对象。

## 全局文字规范

现有`profile.report-14pt`作为可调用资产收录，完整规则见[文字标准](ppt-text-standard.md)。顶部固定显示正文14pt、computed生成文字最低9pt及规范入口。详情展示16个角色实际解析后的字号、字重、颜色、行距、段间距、四边内距、对齐和字体映射；三页预览由engine实际编译，可切换查看并下载正常作者请求。

最低字号闸门仅作用于`computed`且绑定`brief.design_profile.id=report-14pt`的新稿。layout、recipe、展开组件与图表生成文字及原生chart字号低于9pt时，构建以`typography_minimum_font`拒绝且不发布项目；9pt允许。参数模板检查带文字角色标记的生成字段，底层源几何内文字保持原样。`legacy-replay`、未绑定profile的兼容流程、图片内部文字和原生保真资产不因此改写。

```text
python <Skill>/scripts/report_engine.py typography --profile report-14pt
python <Skill>/scripts/report_engine.py typography --profile report-14pt --example
```

工程通过`brief.design_profile`中的id、sha256及hash_method绑定统一规范。组件、图表、recipe及Storybook下载的参数模板新稿使用这个规范。普通参数模板和source-diagram中的可替换文字确实按字体角色tokens解析；后者的源位置和图形化文字仍有固定能力边界。模板静态原型保留旧样式，不能当作新请求已完成规范重算的预览。原生catalog取用不注入文字规范，保持原稿格式。

目前只有一套注册文字标准，没有尚未接入engine的字体切换控件。当前角色统一使用Microsoft YaHei，中西文不具有独立字体映射或逐字回退链；现有富文本支持局部加粗、颜色和换行，独立段前/段后、逐run字体/字号、斜体、下划线等按实际合同列为未支持。不能将查到的规范误称为已自动整治所有历史稿件。

## 页面空间诊断

正常`build --geometry-policy computed`求解布局后读取本版`content-diagnostics.json`。逐页看诊断所用区域、组件获配面积、估计内容占用、估计空白，以及未知或不可评估的对象；正文区域可由已求解layout节点标识，不能靠AI另填一组坐标。诊断采用的阈值是可调整的审阅提示，不是80分标准或像素级墨迹测量。

将结果对回`page.job`和实际成图：少量数据的巨幅环图、疏松拓扑或相邻页分别讲同一话题，可能需要缩小组件并合并必要内容；组件框覆盖页面不等于信息充足。原生导入内部无法估计时保留未知，不能当0或通过。信息确已完整且留白服务其用途时保留，内容仍缺定义或比较时先补有据内容。重构后重新build并读新报告；不以扩大图形、字号、装饰或编造数据来抬占用率。图表承载遵守[PPT交接](ppt-handoff.md#定量内容的图形承载)的用户约束，诊断文件与补数说明留在作者工作区。

## 结构原型与任务内候选

`library --layer wireframe` 查询纯结构原型与已有计算栅格；四层是同一目录的发现投影，palette与profile统一归入design-token。原视觉模板/原生参考仍保留真实能力与来源，显式选择继续可调用。作者据页面关系选设计，再核父容器与字段。

```text
python <Skill>/scripts/report_engine.py library wireframe.parallel-band
python <Skill>/scripts/report_engine.py wireframe-compose --input request.json --output author.json --report wireframe-report.json
python <Skill>/scripts/report_engine.py production-lock --input author.json --output locked.json
python <Skill>/scripts/report_engine.py build --input locked.json --output new-project --geometry-policy computed
```

Storybook详情下载可执行请求；实际预览经同一adapter与solver产生，合成示例的样式不属于结构合同。请求使用`wireframe_request_version=0.1`、project_id、pages，可带revision/brief/sources/facts/relations/assets。每页提供id、wireframe、bindings及可选job/notes/intent/title/design_brief。wireframe为实际查询的ID或任务内完整definition；后者不要求先写入永久目录，也不向安装包写文件。

definition使用`wireframe_version=0.1`、id/version/label/purpose、slots、reading_order、relationships和layout。slot声明id/role/required/content_types；类型限text/image/chart/component/shape/layout。结构可组合 row、column、grid、overlay 与 slot，沿现有尺寸约束，不能带颜色、字体、surface、最终frame、手写path或未实现的排版字段。reading_order必须与实际结构遍历的完整槽位顺序一致；relationships描述结构意图，不能充当因果证据或自动证明听众理解。首版不开放容器皮肤覆盖，内容角色与全稿tokens/palette沿既有机制。

bindings按slot ID映射到现有grid block：唯一id、element或layout二选一，可带aspect_ratio和真实引用；正常文字用测量高度，其他类型沿原尺寸合同。缺必填槽、未知槽或错误类型拒绝；可选槽可从 column 或 overlay 中省略，不能静默改变row/grid位置，空容器须显式调整。结构容器ID由page ID确定，真实内容节点保留binding ID；QM的主张/限定引用指这些真实节点，不指抽象slot。

author保存`wireframe_source`的采用definition、canonical JSON SHA和绑定，同时保存派生layout；这沿既有grid_source模式，不是两个可独立维护的状态。production-lock重建并核对真实树。builtin原型变化须重compose；task-local定义随作者稿冻结。结构、绑定或依赖变化使旧锁失效；facts值变化沿真实引用重新测量，不能改成缓存frame。无registration的正常custom computed页保持可用，但不获得已注册生产证明。

输出报告包含slot→实际节点映射、实际读序、结构关系及测量报告。字节/几何通过不证明消息、关系或视觉审美正确；原型预览也不能替代目标PowerPoint验证。

### 同一绘图区里的组件与标注

在 Storybook 搜索 `wireframe.annotated-figure`，下载详情中的可执行请求。这个示例将 50 件合成申请按两种处理路径拆开。左栏在同一计算区域放入原生圆环图与独立的中心读数。右栏通过 `design-block` 实例化 `design.parallel/columns-2`，解释每类申请怎样处理。替换 `bindings` 后沿上面的命令重新组装。若改变口径或批次，同时更新图表数值、中心读数与说明。

结构槽可以接收已选设计块。给带有 `template_design_source` 的设计分配外部宽度或弹性空间时，把尺寸写在包住 slot 的结构容器上，让原来源声明与内容树逐项相符。构建收据分别记录 wireframe 结构、已实际渲染的图表和核验通过的具体模板设计。

`reading_order` 保留“标题、中心读数、图、解释”的消息顺序。`plot.paint_order: ["figure","annotation"]` 把独立读数绘制在图的上方；翻转绘制顺序可在同一份数据、位置和尺寸下核对覆盖效果。槽名随绑定转换为实际节点 ID。构建收据的 wireframe.paint_scopes 与对象映射记录实际作用域及两种顺序。[计算布局与绘制顺序](ppt-layout.md#同槽叠放与绘制顺序)
