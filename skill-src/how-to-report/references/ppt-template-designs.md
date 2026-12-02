# 计算派生设计与同页组合

`design.<family>/<variant>` 是保留旧 `template.<family>/<variant>` 身份和 prototype 的派生设计入口。42 个普通参数变体采用测量后的开放标题轨、自然高度内容区、原生图表或明确的关系容器；源目录另有 source-diagram 设计时，以 library 实际登记能力为准，不把这里的 42 项能力推及全部源图。

模板与计算派生设计负责可见结构：主图和解释如何对应、任务和时间轨怎样排列、来源放在哪里。Classic tokens负责颜色、文字角色、线条、填充及间距，四张规范图不替代这些结构。先根据页任务、关系、容量及真实预览选用已有设计，再在实际内容与父容器下计算布局；原语技术页只证明底层能力，不能作为模板复用已经验收的证据。计算派生保留其公开结构合同，不宣称逐像素复现原PPT；原样保真另走原生配置路径。用户指定的优先年度甘特是随包原生页`native:business-blue:p0250:page`，其源蓝样式保留，详情见[原生取用合同](ppt-storybook.md#浏览与取用)；它与下述09系列计算设计身份不同，`automatic_reflow=false`，不能用源页偏好代替计算能力。

当前可用目录按[撤下与替换策略](../assets/design-system/source-designs.json)实时过滤；2026-11-18用户累计删除33项后为42项参数设计与95项源锚点设计，共137个来源。被删除项的样式和配置只留在项目外备份；包内不保留可选旧原型或预览，原ID作为tombstone明确报撤下。历史128页图册不能作为当前可选目录。保留原结构档案与其派生版本不能重复计为独立设计。

`library`、`designs`及`query`支持`--scenario daily-report|architecture|marketing`，默认daily-report。日常汇报降低复杂大拓扑的优先级；明确架构/营销场景提升匹配关系。字段数至少8或拓扑族声明容量至少4是公开的复杂度代理，不推测连接数或学习审美分。library 按可执行性、公开场景偏好排序，同级的不同类型轮流展示，各类型内按 ID 稳定排列，旧query的词法证据仍单列；显式active ID始终可调用。Storybook提供相同场景选择，原结构档案默认不混入新稿推荐，仍可追溯。场景偏好与实际布局测量是不同判断。

先用 `library --kind template-design` 或 `designs` 查询，describe 读取该 ID 的 `content_schema`、`capacity`、`example`、`block_example` 和限制。完整内容仍使用原模板的字段；超容量、实际宽度放不下、缺少图片或事实引用无效都会报错，不删内容或缩字。原始 prototype 保留占位符只是接口示例，不是设计质量或实际业务密度已验收。

需要解释数据的报表可复用07图表家族：`design.chart/side`保留主图与侧栏解释，`wide`保留通栏主图与下方解释，`pie`／`doughnut`保留构成图、外部读数与结论。当前这些设计接受`categories/series`原生图表合同：1–6个类别、1–2个系列，饼环为一个非负系列；`conclusions`承载已有依据的解释。其槽位尚不接受68种`chart.*`的`asset/data/options`。专用图表可与设计块进入同一普通grid，但不能冒称已经替换进07槽位；也不为迁就容量删除系列。实际选择和编辑能力沿[图表手册](ppt-chart-usage.md)核对。

整页使用 `design-compose --input request.json --output author.json --report design-report.json [--assets assets]`。请求为 `design_request_version: "0.1"`、`project_id` 和 `pages`，每页声明 `id`、`design`、完整 `content`，可带 `config`、`job`、`notes`。输出是普通持久 layout 作者，后续用 `build --geometry-policy computed --input author.json --output project --pptx output.pptx` 正常构建。

绑定来源的相对路径以请求文件所在目录为准，与`--assets`图片／图标根分开；SDK传入内存请求时显式提供`source_root`。来源格式、路径和字节身份在写派生内容前核验，错误来源不发布作者或新模板。CLI把作者写入另一目录时，仅将已绑定的来源路径规范为安全解析后的绝对位置，保留来源ID、版本及hash，原请求不改写。输出作者仍依赖这些实际来源，不声称连源文件可随意搬移；正常build再次核来源，并在构建项目中保存自己的实际来源快照闭包。末端稳定性核验是有限观察，既有source-anchor派生不是多文件原子事务，中途外部变化被拒绝后可能留下派生模板目录。

含源锚点页的整页请求必须增加`--output-template derived-template`，后续使用`report_engine.py --template derived-template build ...`。CLI返回准确的`build_template`和`next_command`。模板副本是工作工程输出，默认输入代码、源素材、policy和替换矢量都在独立Skill包内，不能引用仓库外case作为运行依赖。

同页有多个内容模块时，不把完整幻灯片缩成图片或缩略图。分别调用 `design-block --input block-request.json --output block.json --report block-report.json [--assets assets]`，将返回的 `{id, layout}` 放入 `grid-compose` 请求的 `groups[].blocks[]`，与图表、图标、文字和其他声明式组件同页排列。

块请求必须有 `design_block_version: "0.1"`、`id`、`design`、`content`；可带 `config`、`include_heading`、`brief` 和 `facts`。默认把原 `content.title` 作为局部 heading，保留来源与章节信息；源中关闭来源显示的显式 config 仍有效。块不含全页边距、最终 frame、占满页高或垂直居中约束。稳定来源只记在块根 `metadata.template_design_source`。块报告中的 `geometry: not_measured_parent_width` 明确表示父容器尚未提供实际宽度；只有后续 grid-compose/build 可以证明这次组合放得下。

可用源锚点设计也接入同一design-block入口，通过source-region组件在父frame中重新测量文字，保留源路径/连接而不缩小整页截图；字段数、拓扑及最低字号固定，过小或文字碰撞明确拒绝。此路使用`field_roles`和显式`aspect_ratio`约束，不接受整页config。`include_heading=false`时可返回`{id,aspect_ratio,element}`，同样直接放入父groups[].blocks；能力与最低尺寸说明以各ID的`block_capability`为准。

可直接读取包内 JSON：

- [并列设计块请求](../assets/design-system/examples/registration-block.json)
- [同基准比较块请求](../assets/design-system/examples/boundary-block.json)
- [两个设计块与 FT 图表同页的普通 grid 请求](../assets/design-system/examples/template-design-composition.json)

第三份是可直接传给 `grid-compose` 的合成工程例子，两个块由同一正式 API 实例化，图表调用真实 `chart.lollipop` 注册资产。它不依赖仓库工作目录下的迁移脚本或 case 文件。实际内容应按任务声明完整语义分组，不能把例子的分组与比例当成通用最优解。

所有新文字按全局 profile 的角色测量，形状采用纯色，图标保留原 path 几何并使用主题 primary。绘制后的白空间、图例、标签断行、对应关系和整体层次仍需实际成图审阅。原生图表的系列信息可置于单独测量的外部图例，避免图表内部图例挤压类别。中心辐射设计使用共同中心平台和等权分区；树状设计使用根标题带、二级分组及其内部的三级所属列表和括号，关系由明确容器归属表达。闭环沿原节点顺序用 arrow-ring，外部说明与各段颜色一致，安全区域内按实际测量均衡换行。

甘特沿已有`design.gantt/annual-12`与`design.gantt/halfyear-6`复用任务、时间轨、负责人三栏结构，任务容量分别为6和4；名称保留来源身份，不强制新稿使用12或6个刻度。content/config沿原合同，日期域须start早于end。实际父容器给宽后，引擎测量任务和负责人文字、时间轴及行高，按字体和可用时间轨宽自动选择天、周、月或季；真实日历边界与含止日比例保持。整页design-compose与局部design-block沿同一测量，块声明时不能预先用整页宽确定粒度。没有公开axis_unit字段；原date_format仍保留在来源，并只影响旧template.gantt，design的日历标签由实际自动粒度生成。

两个甘特design支持`tasks: []`，只显示调用者的日期轴；旧template schema仍可能拒绝空任务。task同日start/end表示真实一日持续区间，不是里程碑；此模板未新增事件点字段。仅有日期的事项须选择支持里程碑的表达，不补造持续时间。show_owner=false保留三栏结构中的空责任列；show_progress仅按已给进度值显示，不从日期推算完成度。旧template.gantt保留固定12／6等时间区段的兼容行为。时间线原time_label是任意文字，只呈现有序里程碑基线，不擅自推断日期间距或持续时长。

普通作者中的文字叶子变化会在 computed build 时重新测量。若修改原字段的条数、日期、关系或设计选型，重新运行 design-compose/design-block，再运行 grid-compose；`template_design_source` 是来源快照，不是 build 时自动重写布局树的编辑入口。事实引用必须同时保留在父作者或 grid 请求的 `facts` 中。多块组合只在声明的合法分组和有限布局候选内寻找可读容量，不声称全局最少页数或自动审美通过。

正常 build 的 `template_design_sources` 按页或模块记录派生来源，`template_designs` 按使用次数汇总。测量派生沿相同参数和模板函数重建整页或当前块，与此次绘制的布局比较。`field_targets[].observed` 记录相应对象是否出现。旧作者缺字段映射时从重建结果恢复，`field_target_source` 标为 `replay`。局部已改写或声明无法复现的页仍可合法构建，声明列入 `uncounted_design_sources`。固定源页核实际派生 variant，嵌入源区域核渲染对象。外层 `grid`、图表和 recipe 各有自己的记录。`paginate --input REQUEST --output AUTHOR --report REPORT`只在明确merge_regions和预算内求分页；`measure-layout --input AUTHOR --report REPORT`复用正常preflight，报告sum/max流、可用与所需空间、真实SVG文字包络/形状范围及有界层序遮挡，未知不是零。二者都不能代替真实PPTX和人类审美验收。
