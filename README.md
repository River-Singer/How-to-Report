<div align="center">

# How-to-Report

### 从一份材料，到一份讲得清、排得下、可编辑的 PPT。

AI 梳理内容并编排组件 · Engine 计算布局 · Audit 复核成稿

[开始制作](#开始制作) · [完整链路](#完整制作链路) · [Storybook](#先看组件再生成) · [能力与边界](#当前能力与边界) · [架构稳定基线](docs/architecture-baseline.md)

</div>

How-to-Report 把汇报思考、PPT 制作和独立审查接成同一条工作流。输入 Word、已有数据或零散材料，先明确听众要理解什么，再安排叙事、选择图表和结构，调用引擎生成 **可编辑 PPTX**。后续修改内容时，保留来源和约束，重新计算页面并复核。

**0.20.9** 将 BD 底稿接入正式汇报。汇报人先写清会上要审议的事项，再用文字、表格、图表或局部示意图安排证据和行动。`report-author` 将这些页面的业务表述绑定到所选调查记录，`build` 计算布局并导出。运维预算样例可直接查看申请范围、条件估算和合同外工作的办理方式。[预算汇报成品](examples/bd-logic-views/brief.pptx) · [重放方法](examples/bd-logic-views/README.md)

**0.20.8** 提供可编辑的业务逻辑图。明确要核对过程、比较选择或检查推导时，可以把同一份 BD 记录按三种阅读深度展开，沿图回读原始依据。[业务逻辑图](skills/how-to-report/references/bd-logic-pages.md)

**0.20.7** 的独立 BD 与 HTR 可以从同一份调查记录选出过程、决策或论证模型，按读者任务展示主干、推导或证据。合成的运维预算样例把“原服务覆盖什么”和“哪些支出仍有条件”放回同一个判断，各层都能找到依据和未决项。[调查交接](business-discovery/knowledge/business-discovery/tools/logic-views.md) · [可重放的预算示例](examples/bd-logic-views/README.md)

**0.20.6** 支持复盘一次 BD 调查。作者可以把原委托、图上的问句和实际问答对读，写明哪份材料改变了判断，还有什么解释待检验。HTR 收到答复或反证后，可以在指定版本的 PPTX 中逐页查找绑定过该判断的文字，区分仍沿用原判断和已经采用修订的地方。[单次调查复盘](business-discovery/knowledge/business-discovery/evaluation/feedback-and-evolution.md) · [从答复追到具体页面](skills/how-to-report/references/bd-htr-handoff.md)

**0.20.5** 的 BD 从汇报人的委托和经办人的实际工作形成问题，以疑问句和问题图交付。接续调查时，分析底稿可对照本场委托与各问句实际引用的版本。收到答复或反证后，HTR 可从登记消息追到相关判断的版本，再核对指定汇报采用了哪一版。独立 BD 与内嵌 BD 共用同一套调查方法。[BD 工作过程](skills/how-to-report/knowledge/business-discovery/workflow.md) · [核对调查与汇报](skills/how-to-report/references/bd-htr-handoff.md)

**0.20.3** 支持从当前 PPTX 核对作者稿、构建版本及尚待复审的事项，公开试点样例可重放同一分母改动如何影响运营图、财务表和两页备注。[从成品恢复工作](skills/how-to-report/references/ppt-engine.md#从成品恢复工作) · [可重放的两页样例](examples/pilot-expression/README.md)

**0.20.2** 默认以本场汇报人的身份写成稿。Markdown、投影片和演讲者备注都直接对约定听众说话。制作 AI 从 `atoms` 取可编辑组件，按每页的证据自由编排，跨页沿用同一套颜色、文字层级与对齐规范。在项目目录运行 `python skills/how-to-report/scripts/report_engine.py atoms` 即可取得最小作者工程。已有模板支持按 ID 显式重放。[制作入口](skills/how-to-report/SKILL.md#制作-pptx) · [组件取用方法](skills/how-to-report/references/ppt-layout.md)

**0.20.1** 增加报表与行动清单组合。公开样例用原生柱图指出补件增加集中在哪一类，表格供逐项核对，侧栏写明接下来的动作。另一个样例用两幅 AI 原创平面图表现通道改造前后的路线。制作入口讲解如何根据页面主张选图、构图，并从最小可辨细节反算用图空间。[报表 PPTX](examples/presentation-ui/report-with-actions.pptx) · [空间对照 PPTX](examples/presentation-ui/spatial-comparison.pptx) · [局部 SVG 制作方法](skills/how-to-report/references/svg-asset-pipeline.md)

**0.20.0** 支持在同一 Run 上复审具体业务判断，并登记 BD 与 HTR 之间的调查和答复。受众不同的页面可以沿用同一主张版本，把各自需要看的证据、限定和未决事项绑定到实际文本对象。制作端可把来自 Storybook 的设计块、原生图表和标注组装到同一页，分别声明读序和前后遮挡。[BD 交接操作](skills/how-to-report/references/bd-htr-handoff.md) · [受众与页面](skills/how-to-report/references/audience-handoff.md) · [计算布局](skills/how-to-report/references/ppt-layout.md)

0.18.1 把可直接运行的 PPTX 制作入口放进 HTR Skill。可以先定框线再填图表和文本，也可以围绕关键图设计自己的组合。栅格按约束计算位置，实际数据、标注和读序决定页面怎样讲清问题。[从材料制作 PPTX](skills/how-to-report/SKILL.md#制作-pptx)

0.18.0 将消息架构、语义线框和受控局部 SVG 接入正常 computed 制作链。全稿默认色卡为用户提供的 **Classic**；四张规范图提供样式 tokens，报表与甘特继续复用既有模板结构。表格按内容、字体和约束自动分配列宽与行高，标题与正文共用基础行高；日期轴按跨度、实际容器与标签测量选择季／月／周／日刻度。作者声明内容、引用和结构，程序计算几何；局部 SVG 在 PPTX 中保留同一图片对象的 SVG 与 PNG 回退资源。具体合同见[引擎入口](skills/how-to-report/references/ppt-engine.md)。

BD以认知质量、证明义务、实际提问和交接责任组织调查，结合可组合认识操作与专业知识，并以可选record 0.2沿既有Run保存调查和论证记录。HTR内BD与[独立BD](business-discovery/SKILL.md)消费同一份知识；上下文按必要前提完整加载，相关专业资料由任务明确选择。工程验证与模型行为分开，真实行为案例仍由用户运行。

AI 负责内容判断、表达选型与设计意图；程序负责已支持组件的文字测量、容器布局、拓扑几何和导出。用自然语言决定“为什么这样讲”，用可重放的工程决定“这些东西怎样放得下”。

同一页可以在栅格内放入真实设计块。例如，甘特块负责把起止日期编码为条长，栅格给它分配可用宽度，Classic 决定颜色与线条。正文适合直接阅读时可以只排文字。构建收据分别记录父容器和页面实际采用的设计，审阅者再对照字段、成图和原始材料。[制作前设计评估](skills/how-to-report/references/ppt-design-preflight.md)

0.20.0 的成稿复审同时看内容与容量。引擎在构建时记录可观测的页面复杂度，并能实际测量允许合页的内容组。几何上放得下的方案，仍可能因为主题、论点或讲述顺序被驳回。审阅时可回到候选、原始内容和最终页数核对结果。[全稿减页审阅](skills/how-to-report/references/ppt-visual-review.md#全稿减页挑战) · [分页输入与回执](skills/how-to-report/references/ppt-pagination.md)

## 完整制作链路

```mermaid
flowchart LR
    A[Word / 数据 / 零散材料] --> B[听众与目标
材料理解 · 数据核算]
    B --> C[叙事与页任务
结论 · 依据 · 理解顺序]
    C --> D[制作前设计评估
要呈现的关系 · 所需字段]
    D --> E[AI 编排原子组件
富文本 · 图表 · 形状 · 图片]
    E --> F[Engine computed
容器与栅格 · 文字测量 · 排布与导出]
    F --> G[可编辑 PPTX
预览 · 备注 · 构建记录]
    G --> H[独立审查与实际成图复看]
    H -->|内容或叙事问题| C
    H -->|设计与版面问题| D
    H --> I[交付 / 局部修订]
```

| 阶段 | 要解决的问题 | 形成什么 |
|---|---|---|
| 理解材料 | 对谁讲、为了什么，事实能支持多强的判断 | 有来源的事实、必要计算、明确的数据缺口 |
| 组织内容 | 听众先知道什么，才能理解下一步 | 叙事路线、每页任务、可直接讲述的正文与备注 |
| 设计评估 | 读者要看懂什么关系，哪些对象能把关系表达清楚 | 共用的文字与颜色规范、每页的读序和布局树 |
| 引擎制作 | 内容变化后如何重新排布 | 持久作者工程、计算布局、原生PPTX与诊断 |
| 审查修订 | 是否正确、易懂、协调、完整，能不能再少一页 | 有位置和依据的意见、定向修订、实际复验 |

日期事件、比例状态、因果过程和明细清单承担不同任务：评估时就决定采用时间线、比例图、流程或表格。制作完成后，数值准确、几何通过、叙事成立和视觉可读分别核验。缺数时可按授权先交有据草稿，补件说明单独给作者。

## 先看组件，再生成

`atoms` 提供新稿可直接使用的文字、图形、数据组件与父容器。Storybook 可另行浏览已有组合、局部设计或原样保真的源页。按任务查看预览及真实编辑范围，再决定需要取用的部分。

- **数据表达**：68种注册图表，覆盖偏差、相关、排名、分布、时间、规模、部分与整体、空间和流向。图种有各自的数据条件和编辑等级，见[图表使用手册](skills/how-to-report/references/ppt-chart-usage.md)。
- **组件与组合**：137个当前可用的派生设计（42个参数设计、95个源结构设计）、语义组件、组合样式、独立图标，以及原生页/组合/对象。`design-block`把设计实例化为局部布局子树，多个设计可与真实图表、图标和文字合在一页。实际目录与调用方式见[组件系统](skills/how-to-report/references/ppt-component-system.md)。
- **成稿设计组合**有 `recipe.report-with-actions`（报表与行动清单）、`recipe.editorial-pillars`（并列解释）、`recipe.stage-ribbon`（阶段过程）及 `recipe.capability-platform`（共享平台）。可在 `library` 或 Storybook 中检索 `designed-composition`，按本页任务与内容容量选择。
- **全局控制**：唯一内置色卡 `classic`，依次使用深灰蓝 `333F48`、蓝 `0077C8`、灰蓝 `A6BBC8`、黄 `FFC72C`、红 `CB333B`、绿 `84BD00`；文字与背景另有白、黑和灰色角色。普通表格文字至少 12pt，明确启用紧凑甘特时至少 9pt；正文沿既有 14pt 规范。按角色和系列使用，不要求每页用齐全部颜色。
- **可重放请求**：选中参数不等于生成完成。浏览器展示已生成预览，修改内容或配色后由引擎重新校验、计算和导出。

Classic 定义颜色、字阶、填充、线条和间距等样式角色。报表中主图与说明的相对位置、计划页中日期轨与责任人的安排，由本页证据和听众的查阅任务决定。[颜色规范](skills/how-to-report/references/ppt-color-standard.md)

用户指定的年度工作计划甘特图以 `native:business-blue:p0250:page` 随包提供，作为明确偏好优先发现；保留原蓝色层次、任务条、进度列、负责人列与日期标记。它是可编辑的原生源页，原样提取与受限文字槽替换沿源资产合同，不能据此宣称任意日期或任务数量会自动重排。已计算化的 `design.gantt/*` 另有明确合同，不能冒用这张原页的身份。选择仍先核实际内容与能力，偏好不绕过容量和制作约束。

完整使用方法见[Storybook手册](skills/how-to-report/references/ppt-storybook.md)。直接用安装包导出离线站点；需要合并已导入的原生资产时再加`--catalog`：

```bash
python skills/how-to-report/scripts/report_engine.py storybook-export --output /path/to/new-storybook
```

目录生成后打开 `index.html`。Storybook是浏览入口；生成仍需要对应完整资产和本地运行环境。

## 这条链路带来什么

| 关心的事 | 项目的做法 | 可以检查的证据 |
|---|---|---|
| 改内容不想重新手调坐标 | 声明内容、关系、容器和约束，走computed构建 | 作者工程、布局报告、输入与运行身份 |
| 有很多模板却总用同一种 | 查询真实组件与使用场景，制作前比较适配方案 | 组件合同、样例、选型及必要备选说明 |
| 页面整齐但讲不清 | 先组织理解顺序，再映射物理页面；合页后重审叙事 | 可直接阅读的正文、备注、独立初读 |
| 图表漂亮却容易误导 | 区分期间、单位、分母与估算条件，按听众任务选表示 | 源数据、可复算结果、实际图形编码 |
| 表格和图表怎么选 | 解释增长、差异、分布用图；名单和精确明细供核对时用表 | [表示选择方法](skills/how-to-report/references/ppt-data-display.md) |
| 全稿风格散、页数多 | 统一视觉语法、tokens和栅格；每轮挑战内容不变地少一页 | 实际成图、内容占用提示、合页审阅/试排 |
| AI声称检查过却没有证据 | 分开记录工程检查、实际成图、独立审核与业务验收 | 当前版本的检查记录和可访问产物 |

这些是设计和执行机制，不是“任意材料一键优秀”的效果承诺。模型、宿主工具、字体与渲染器会影响实际结果，应通过相同输入与版本的测试验证。

## 可直接取用的结构样例

提供 **31种中性结构样例**，均有作者工程、槽位、预览与逐项说明。文字和数值为原创合成内容，原业务PDF与真实报告不公开。

| 样例集 | 适合寻找什么 | 入口 |
|---|---|---|
| 咨询结构21种 | 生命周期、平台架构、阶段范围、团队、供应商目录、资源配置等 | [浏览与调用](examples/consulting-explanatory/README.md) |
| 公开研究派生10种 | 分类解释、并列概念、分层机制、流程配图、条带、时间线、情景矩阵等 | [浏览与调用](examples/consulting-public-patterns/README.md) |

这些样例采用自有tokens与计算容器，吸收原材料的结构方法。它们是独立索引，当前不自动注册到 `library`，也不代表PDF逐像素复刻。绑定新内容后须重新构建和查看输出。

资产用途分三类：原生保真资产用于保留原稿；结构原型提供关系和槽位；派生设计进一步组织分区、主次和阅读节奏。历史清点覆盖21个family、170个原型；按用户选择撤下33个源结构设计后，当前可调用设计为 **137个＝42个参数设计＋95个源结构设计**。撤下项及对应geometry、原型预览、模板手册从安装包实际删除，旧ID不能绕回调用；修改tokens前的样式与源资产先在独立工作工程备份并校验。保留设计使用独立`design.*`身份，并覆盖全局tokens与纯色样式。

42个参数设计已生成同内容前后对照，另有17族可读长度的合成填充对照，并经实际PowerPoint成图复看；95个源结构设计保留其源锚点、字段和拓扑约束。两者的算法范围不同：参数设计能按已支持的内容关系重排，源结构设计只在声明的结构与区域内重算，不具备任意拓扑自动重排。构建通过、内容保留和视觉审阅分别记录，不能由可调用数量推导全部页面的审美评价。见[参数设计与组合合同](skills/how-to-report/references/ppt-template-designs.md)及[源结构设计边界](skills/how-to-report/references/ppt-source-designs.md)。

[3种成稿设计的真实PPT样例与调用方式](examples/presentation-ui/README.md)提供中性内容的作者请求、实际成图及可编辑PPTX。取用时仍需检查本次内容、容量和目标渲染器结果。

![共享平台设计组合的实际PowerPoint成图](examples/presentation-ui/previews/capability-platform.png)

*共享平台通过分支连接对应的输入与输出，跨列主体表达共同支撑范围。这张历史合成示例保留旧配色；当前请求已迁移至 Classic，旧静态图不冒充重算结果。实际报告仍须检查内容密度与篇幅。另可查看历史[并列解释](examples/presentation-ui/previews/editorial-pillars.png)和[阶段过程](examples/presentation-ui/previews/stage-ribbon.png)。*

[制作前评估](skills/how-to-report/references/ppt-design-preflight.md)提供结构、素材、图表、字体颜色和减页审阅方法。

## 从内容直接计算组件高度

0.11.7把组件内部测量接到外层布局。`partition`、`comparison`、`paragraph-flow`、`evidence-map`与原有`progress-ring`共5类组件支持`leaf.sizing="intrinsic"`：作者提供内容、字体角色和宽度约束，程序在真实列宽下计算自然高度，包含换行、富文本runs、数字单位、说明及页底文字包络。常规作者无需另写Python或反复试填组件高度；显式尺寸仍可使用，低于内容所需空间时返回节点和缺口。

已有Grid内核之外，以下 **7个ID可以直接调用**。AI提交JSON中的内容组、语义角色、阅读顺序及允许比较的候选，程序测排并保存正常作者工程。

| 可调用ID | 内容关系与结构 |
|---|---|
| `grid.G01` | 通栏文档流，保持已声明组的顺序 |
| `grid.G02` | 两个同级组，等宽双栏 |
| `grid.G03` | 主体在左、辅助在右，比较2:1与3:2列比 |
| `grid.G04` | 引导在左、主体在右，比较1:2与2:3列比 |
| `grid.G06` | 四个同级组，按行阅读的2×2矩阵 |
| `grid.G07` | 上方总述，下方2–3个支撑组 |
| `grid.G10` | 明确划分的2–3条内容带，各带保持组序 |

以下PowerShell命令从仓库根目录运行，使用随包提供的合成请求，并创建独立绝对输出目录：

```powershell
$layoutOutput = Join-Path $env:TEMP ('htr-grid-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $layoutOutput | Out-Null
python skills/how-to-report/scripts/report_engine.py grid-patterns
python skills/how-to-report/scripts/report_engine.py grid-compose --input skills/how-to-report/assets/design-system/examples/grid-patterns.json --output "$layoutOutput/author.json" --report "$layoutOutput/grid-report.json"
python skills/how-to-report/scripts/report_engine.py layout-preflight --input "$layoutOutput/author.json" --output "$layoutOutput/layout-check.json"
python skills/how-to-report/scripts/report_engine.py build --input "$layoutOutput/author.json" --output "$layoutOutput/build" --geometry-policy computed --pptx "$layoutOutput/result.pptx"
```

`layout-preflight`可用`--page PAGE_ID`检查指定页，返回几何、不可行约束及分段计时，复用正常构建的布局、组件展开、文字适配和字号下限检查，不要求每次导出PPTX。修改作者工程的内容后，`build`重算已选布局树；若要重新比较模式和列比，应更新原JSON请求并再次运行`grid-compose`。候选选择不自动推断业务关系、改变阅读顺序或拆开语义组。

## 把多个设计和图表组成一页，再优化整稿页数

设计不必占满一页。`designs`和`library --kind template-design`提供输入schema、来源ID、容量与包内示例；`design-block`输出普通`{id, layout}`子树。把它放入`grid-compose`的内容组，就能与其他设计、真实`chart.*`资产、图标和文字共同测排。图表通过`library --kind chart`发现，元素保留`asset`、`data`和`options`，直接进入注册renderer；不能把图种名称写在说明中就算实际使用。

[包内混排JSON](skills/how-to-report/assets/design-system/examples/template-design-composition.json)把并列说明、共同基准对照和`chart.lollipop`放在同一页。所有内容为合成数据，局部标题与来源保留，最终frame由引擎计算。设计块的生成仅确认声明有效，真正容量要等父容器给出宽度后再检验；这些示例不依赖外部案例脚本。

整稿使用`paginate`：作者提供有序、不可拆的内容组，明确`merge_regions`允许哪些组同页，以及必须相邻、必须分页的边界。程序对每个合法连续区间运行真实栅格测排，用动态规划依次最小化页数、所需高度和实测文字行数，再以稳定ID破同分。报告保存全部候选、失败节点、选中路径及相邻页不能合并的证据。字号、内容、事实和阅读顺序保留。

最少页数结论只覆盖声明的语义边界、模式与有限候选。预算耗尽时可以返回完整可行稿，但标明未证明最优；没有完整路径则返回诊断，不输出缺内容的半份稿。合页后必须重新读正文和备注，检查论证、比较与讲述顺序。具体JSON、预算与三页压两页的同内容示例见[分页合同](skills/how-to-report/references/ppt-pagination.md)。

同内容的版式备选可用`layout-quality`排序：先排除正常computed预检失败的候选，再比较明确声明的对齐/等距、实测短末行与行数、文字槽多余高度。结果公开Pareto前沿、字典序和未知项；背景填色不会被当作内容占用奖励，删内容或缩字号也不是合法备选。这是可解释的有限几何偏好，不能替代审美与叙事判断。见[排序合同与合成对照](skills/how-to-report/references/ppt-layout-quality.md)。

`measure-layout`是同一计算链路的尺寸与图层检查入口：返回各级容器的所需/可用宽高、内外距与间距、文字测量行、实际SVG形状范围、已知不透明矩形遮挡及未知项。行用最大高度、列用高度累加，重叠区域按并集计算，不能把底色面积当内容；字体估计和可选HarfBuzz结果也不冒充PowerPoint字形像素。直接使用[计算器合同与包内样例](skills/how-to-report/references/ppt-layout-measurement.md)，无需临时Python。

## 让视觉形式表达内容关系

引擎支持按容器计算的左侧标线、顶部分隔线与分组括线（rail / rule / bracket）、有限跨列和显式顺序连接。0.11.6新增`arrow-ring`厚弧箭头闭环及三种成稿设计recipe；形状、文字和关系由同一输入重新计算，颜色继承全局tokens。

![综合样例：并行能力、工作流、对应证据与共享基础](examples/visual-composition/previews/slide-07.png)

*实际PowerPoint成图，采用原创合成内容。第7页展示组合效果；前三组保持相同标题、正文、字体角色、画布与tokens，用于观察结构表达的变化。*

| 对照 | 内容关系与变化 | 实际成图 |
|---|---|---|
| 并行能力与共同平台 | 用分区和跨列底座表示共同覆盖范围 | [调整前](examples/visual-composition/previews/slide-01.png) → [调整后](examples/visual-composition/previews/slide-02.png) |
| 四阶段交接 | 用原生箭头形状、端点连接和对齐的说明表示先后 | [调整前](examples/visual-composition/previews/slide-03.png) → [调整后](examples/visual-composition/previews/slide-04.png) |
| 闭环、能力和维度 | 用厚弧箭头表达定性循环，开放式说明组区分层级 | [调整前](examples/visual-composition/previews/slide-05.png) → [调整后](examples/visual-composition/previews/slide-06.png) |

[浏览全部7页](examples/visual-composition/index.html) · [下载可编辑PPTX](examples/visual-composition/visual-composition.pptx) · [作者工程与重建方法](examples/visual-composition/README.md) · [内容与原生对象核验](examples/visual-composition/comparison-check.json)

这次同时修复原生箭头形状与连接端点的导出，保留节点和连接线的可编辑性。新增能力用于明确的分组、覆盖与顺序；采用哪种关系、文字主次是否清楚，仍由设计评估与实际成图审阅判断。前三组是局部机制演示，不能据其留白判断业务报告的最少页数。

## 开始制作

**1. 获取完整仓库。**

```bash
git clone https://github.com/River-Singer/How-to-Report.git
```

**2. 让能读本地文件的AI从总入口开始。**

```text
请读取 [仓库路径]/SKILL.md，基于 [材料路径] 制作一份中文PPT。
汇报对象：[谁，以及本次要理解或决定什么]。
汇报目的：[希望这次沟通带来什么结果]。
输出目录：[仓库外的可写目录]。

先整理材料、确定叙事和逐页内容，再完成制作前设计评估，
使用本项目组件与统一规范，沿computed入口计算并生成可编辑PPTX。
本次允许你自主整理并先出测试稿；缺数据时缩小结论，补件建议单列。
请实际查看能够渲染的页面，并明确独立审核和工具检查做到了哪一步。
```

如希望先讨论内容，把最后一段改为“先交我确认内容，确认后继续制作”。两种授权都可用，已确认的信息无需重复询问。

**3. 准备宿主实际需要的能力。**

调用引擎前，把输出目录解析为绝对路径；不要将含`..`的相对路径直接传给CLI。输入文件位置与输出目录按实际宿主填写。

- 普通内容分析可只用模型和文件读取；PPT引擎需要Python及[运行依赖](skills/how-to-report/runtime/ppt-engine/requirements.txt)。
- 渲染需可用的PowerPoint、LibreOffice或其他目标渲染器；如无法查看实际成图，就明确该项未完成。
- 独立审核需要宿主支持真实子agent/上下文隔离；无此能力可继续交工作稿，但不能把串行自评写成独立通过。
- 字体、操作系统和渲染器不同可能改变换行与图形显示；最终应在实际演示环境确认。

`skills/how-to-report/`（内含BD）、`skills/report-audit/`及[独立BD发行包](business-discovery/SKILL.md)都是Git内可整体安装的发行物。运行 `python tools/package_skills.py build` 同步三者，`check`统一核对；`business-discovery/`只含BD知识和必要工具依赖，不带HTR通用知识树或PPT runtime。它与HTR消费同一份canonical源，不是第二套维护源码。`export-bd`仍可生成仓库外层的 `business discovery skill/`，`check-bd`核对这份可搬走的相同投影。`skill-src/`是开发源码；只复制根 `SKILL.md` 无法获得完整能力。宿主是否自动发现Skill取决于其自身支持。其他任务从[总入口](SKILL.md)选择。

## 当前能力与边界

| 已有能力 | 需要保留的边界 |
|---|---|
| row、column、grid、有限内在尺寸协商、有界column_span、参数模板与recipe | column_span限显式列Grid的直接子项，不与auto_fit混用；没有row_span、subgrid、自动跨栏续排或通用孤行控制 |
| 7个可调用grid模式、有限组件的自然高度与单页布局预检 | 候选须由作者声明；build重算已选树，重新选型须再运行grid-compose |
| 137个派生设计与可组合design-block | 42个参数设计与95个源结构设计保留各自容量/重排边界；不能任意缩成可读小块，33个用户撤下项拒绝新调用 |
| 有序组的整稿分页与最少页数证明 | 仅在明确允许合页的边界、有限模式和预算完整时成立；不自动改语义、不缩字号，不证明审美最优 |
| 同内容布局的可核查候选排序 | 硬可行性过滤后按共同已知指标做Pareto/字典序；未知不当零，不给审美百分制 |
| 按容器计算rail / rule / bracket，显式row / column的sequence连接 | 顺序须由作者声明，端点须支持连接；没有任意连线避障、通用路径布尔、遮罩或完整CSS/Figma能力 |
| `arrow-ring`厚弧闭环、3种注册成稿设计recipe | 厚弧闭环支持3–6个定性阶段，等角不表示数值占比；recipe有明确容量，不提供任意内容自动美化 |
| 文字、形状、受支持原生图表/表格和图片导出 | 图表有原生Chart或可编辑形状等不同等级；截图内部不可逐字编辑 |
| 0.16候选：`exploded-layers`分层扇环及受限改色观察 | 固定投影、2–4层、每层2–6个定性类别；等角不编码份额。改色仅限显式不透明sRGB的单个custom freeform；已通过限定对象的实际保存重开验证 |
| 原生PPTX配置读取与重建、原生资产目录 | 原样重放不等于内容改变后的任意自动重排；不同渲染环境仍需对照 |
| 内容占用、溢出和部分几何诊断 | 不是语义正确性或审美分数；铺满画面不能证明信息充分 |
| 模板/数据/叙事/视觉的审查方法 | 只有真实执行的审阅才算证据，方法存在不等于每次已达标 |

源保真重放与新稿计算是不同入口。新稿由 `build --geometry-policy computed` 处理；历史scene只能通过明确的兼容重放路径恢复。详细合同见[引擎作者工程](skills/how-to-report/references/ppt-engine.md)与[计算排版](skills/how-to-report/references/ppt-layout.md)。

## 开发与验证

源码集中在 `skill-src/`，生成包在 `skills/` 与 `business-discovery/`。改源码后统一构建，不手改生成包；业务材料与运行结果放在包外。

```bash
python tools/package_skills.py build
python tools/package_skills.py check
```

Windows目录被占用时可显式使用 `build --preserve-directories`，沿已有备份与恢复事务更新。不要跳过失败或把生成目录存在当作构建成功。

根目录的 `docs/`、`verification/`、`tests/`仅用于本地开发，已从Git跟踪移除。安装包内的使用说明、知识、模板合同和运行资产仍随包发布。维护者在本地保留完整工程测试与验证记录；工程检查不替代模型行为、业务内容与审美验收。

跨AI测试应冻结同一材料、brief和包版本，单列宿主/模型/工具/字体/渲染器条件；比较内容、叙事、数据表达、审美、计算路径和实际交付。模型案例由用户运行，结果返回后再对照审阅；尚未运行的测试不写成绩。

[制作前设计评估](skills/how-to-report/references/ppt-design-preflight.md) · [引擎合同](skills/how-to-report/references/ppt-engine.md) · [独立审计](skills/report-audit/SKILL.md) · [BD知识索引](business-discovery/knowledge/business-discovery/index.md)
