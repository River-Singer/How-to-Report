# 0.11.7 设计组合、实测布局与整稿分页

2026-11-24。本轮把组件内在尺寸、可执行栅格、局部设计组合和整稿分页接到JSON作者工程。AI声明内容、关系与可合页边界，程序在真实宽度下测排并保存失败原因和候选选择。本文区分早期测高切片与后续扩展的验证范围；合成输入随包提供，业务材料与私有案例不公开。

**当前设计目录：137项可调用＝42个参数设计＋95个源结构设计；33项按用户要求撤下。** 撤下项的定义以及99个geometry/原型预览/模板手册文件从安装包实际删除；历史原始样式、源文件和旧geometry先在独立备份工程校验保存，不作为当前调用入口。参数设计的动态容器与源结构设计的锚点约束分别说明，不能宣称任意源图可随内容自由重排。新增工程验证与早期已冻结记录分列；业务质量、审美评价和发布状态不能由构建成功推定。

## 2026-11-24 整合检查

[本轮独立整合检查](integration-tests.json)在修复后连续运行16个相关测试模块，共154项，全部通过、无跳过，测试执行约241.985秒（含后续语法检查的总耗时242.275秒）。范围包括分页、候选质量、栅格混排、两类设计、公共CLI、Storybook检索与下载请求、图表发现、资产目录、字体以及原生导出。另由对应检查者运行计算器/内在布局91项、打包34项；这些组可能与整合组有交集，不简单累计为总测试数。没有启动模型批量案例，也不把工程通过当作用户审美评价。

整合时发现并修复三个真实断点：

- 显式SVG段前距0在DrawingML中被省略，正文占位符继承母版20%段前距，造成实际PowerPoint文字相撞。现在显式流始终输出包括0的段前距和段后0；保留正段距与富文本。相同三组27行合成内容重新导出两页，同台PowerPoint16.0逐页查看后不再相撞；修复未靠缩字或删行。
- `component.source-region`只有合同、没有可下载的普通作者示例。现在从当前有效源设计生成计算请求，并经父容器测量；Storybook全部7类语义组件可取用，源结构仍受固定拓扑与容量限制。
- 同内容候选比较原先只核叶子，可能把删除容器`connect=sequence`连接关系的版本视作等价。现在有序连接目标组及relation_ref也进入等价检查，相关反例回归通过。

当前离线Storybook重新导出1247个资产、1242份本地预览：137个派生设计、137个同源原结构档案、68图表、7计算栅格、7语义组件、6组合方案、6色卡、1字体规范、871图标与7底层图元。33个撤下ID及其旧template别名均不在索引中；当前137来源不重复计成274设计。本次导出未导入私有原生catalog。实际界面、下载请求与图片身份见[截图证据](../../docs/images/storybook-screenshots.json)。

| 可复核产物 | 身份与范围 |
|---|---|
| 修复后的两页分页PPTX | SHA-256 `a8206ed888ce19ccb5774360bf658dd0ae221f7bfd92bca8ad89c2ecd265aac2`；实际PowerPoint查看验证27行完整与组间间距，不是审美样板 |
| DrawingML文字导出修复 | `scripts/svg_to_pptx/drawingml/elements.py` SHA-256 `833e262cee4a4ab81ef3f75c15fb736073574cba7b7e6864db290b775dfe4be3`；runtime provenance已同步 |
| 检查类型 | 44个canonical helper文件完成Python语法解析，另做运行时合同回归及Git空白检查（尊重原CRLF）；项目未配置独立静态类型检查器，不声称mypy/pyright通过 |

正常生成包的最终hash、安装后CLI及发布身份由最终打包检查记录；下文早期hash仍只绑定早期切片。

## 实现与输入合同

| 改动 | 正常入口与行为 | 保留的边界 |
|---|---|---|
| 五类组件内在尺寸 | `leaf.sizing="intrinsic"`支持progress-ring、partition、comparison、paragraph-flow、evidence-map；先确定实际宽度，再沿实际渲染公式计算高度 | 不按业务数值或句长查表，不试探外框高度，不自动缩字号；其他组件需已有明确尺寸或宽高比合同 |
| 七个可调用栅格 | `grid.G01/G02/G03/G04/G06/G07/G10`通过`grid-patterns`、`library --kind grid-pattern`发现，经`grid-compose`生成正常layout作者工程 | G01–G16其余条目仍是设计方法；不得当成已经实现的ID |
| 有限候选测排 | 按声明组序与角色构造候选，在实际列宽下测量并验证，保存每个候选的成功/失败、选中树和来源身份 | 上限96个候选；选择顺序为所需页面高度、实测文字行数、稳定pattern ID及变体次序，不是审美分或全局最少页数证明 |
| 单页/全稿布局预检 | `layout-preflight`沿正常布局/recipe、组件展开、SVG文字适配和profile字号下限路径，返回节点几何、约束缺口与实际阶段计时 | 不创建完整构建工程或导出PPTX，不代替PowerPoint实际成图或业务审查 |
| 页面内容诊断复用 | 同一次`analyze_page`中懒加载并复用runtime测量上下文 | 不跨分析保留session；每次新分析仍校验运行时来源和所需helper，未实现持久跨构建缓存 |
| 可组合派生设计 | `designs` / `design-compose` / `design-block`，继承旧ID并提供普通作者或局部layout子树 | 当前137项各有容量与结构边界；块生成只校验声明，父容器实际给宽后才证明本次混排可行 |
| 真实注册图表 | `library --kind chart`与具体ID描述提供schema和示例；元素通过`asset:"chart.*"`进入注册renderer | 各图表保留实际数据条件与编辑等级，普通柱图不冒充使用FT图样 |
| 全稿有序分页 | `paginate`建立真实可行的连续区间边，以DP依次最小化页数、所需高度、实测行数 | 不可拆组、合页许可、强制分页和模式由调用方声明；预算未穷尽时不证明最优；不提供语义判断或审美最优保证 |
| 可核查候选排序 | `layout-quality`测量同内容/同字号的持久layout候选，先排除不可行项，再按共同已知维度做Pareto前沿与稳定字典序 | 只检查声明的几何关系；短末行是提示，未知不计零，不提供100分审美模型 |

在宽度`w`确定后，内容块的自然高度为`h_i(w)`，包含换行、段距、说明、数字单位及可见文字包络。同一行高度取`max(h_i(w_i))`，列式堆叠取各项高度之和，再加内边距和约定间距。固定高度低于内容所需空间时返回实际约束与差额，不能通过删条件、缩正文或静默截断达成成功。

`partition`取各内容列高度的最大值；`comparison`累加行内容与间距；`paragraph-flow`按实际runs和段落样式堆叠；`evidence-map`对每行取三列最大高度再累加。环图仍按数值文字包络和孔径比例计算最小直径。已有显式尺寸保持其兼容入口；启用intrinsic后显式高度必须满足测量下限。

作者声明事实、语义组、角色、顺序和允许的模式，不提交最终坐标。七个模式的具体语义与容量见[可调用栅格合同](../../skills/how-to-report/references/ppt-grid-patterns.md)。改变事实或正文后，`build --geometry-policy computed`重新计算**已选树**；要让程序重新比较模式/列比，需更新原请求并再次运行`grid-compose`。重新计算布局和重新选择结构是两步。

42个参数设计覆盖17族：并列、过程、架构、时间线、甘特、KPI、比较、原生图表、中心辐射、层级、战略和其他页型，逐项保留原文字、值、单位与图标。派生版采用tokens和纯色表达；其中图表外部图例、循环标签均衡换行、过程标题轨、中心分区和分组层级经过实际成图修订。普通叶子的文字更新沿computed重测；条目数量、日期、拓扑或设计选择变化应重新运行design-compose/design-block，来源快照本身不是自动重实例化入口。

源结构设计保留其原结构中的相对锚点和所属关系。整体区域可由外层布局分配，内部仍受各设计的文字包络和重叠约束；放入更小区域时可能明确失败，不能缩字或删内容来通过。参数原型中两项甘特的空tasks被旧schema拒绝，旧before失败记录保留；派生设计将空tasks作为空轴状态，不伪造任务数据。

## 设计块、图表与分页的复现输入

以下输入都在可安装包中，不依赖临时迁移脚本或外部案例目录。

| 输入 | 实际用途 |
|---|---|
| [registration-block.json](../../skills/how-to-report/assets/design-system/examples/registration-block.json) | `design.parallel/columns-2`的局部设计请求，供design-block直接读取 |
| [boundary-block.json](../../skills/how-to-report/assets/design-system/examples/boundary-block.json) | `design.comparison/pairs-2`的局部设计请求 |
| [template-design-composition.json](../../skills/how-to-report/assets/design-system/examples/template-design-composition.json) | 两个设计块与真实chart.lollipop同页，普通grid-compose请求 |
| [pagination-ordered-baseline.json](../../skills/how-to-report/assets/design-system/examples/pagination-ordered-baseline.json) | 三个完整内容组各占一页的普通grid基线 |
| [pagination-ordered.json](../../skills/how-to-report/assets/design-system/examples/pagination-ordered.json) | 同内容、同字号的DP请求，实测可压为两页，三组合页超过容量 |
| [pagination-composition.json](../../skills/how-to-report/assets/design-system/examples/pagination-composition.json) | 设计块与真实图表进入相同分页求解路径 |

分页输入必须用`constraints.merge_regions`声明连续组的合页许可；可用`keep_together`和`break_before`表达不可拆及强制边界。图表、设计块、全部事实和来源沿普通作者合同保留。单个组超容量时如实失败，算法不拆开其内部论点或猜测业务优先级。

最多64组、每页最多12组。理论区间—模式上界为`n(n+1)K/2`，每个可行性判断复用真实grid候选和正常preflight。默认预算为256次区间—模式调用、512个布局变体，上限分别4096与16384；最终所选作者的完整预检另记。搜索穷尽时才声明约束内最少页数；预算不足返回完整可行路径或错误，未测量的候选不会冒称不可能。报告保留每对相邻页联合区间的结果，明确区分语义拒绝、容量失败和预算未知。详见[分页合同](../../skills/how-to-report/references/ppt-pagination.md)。

新分页单元回归7项通过，覆盖三页压两页、正交语义边界、keep-together与强制分页冲突、真实容量失败、预算下完整路径/无完整路径、确定性与内容保留，以及两个设计块加真实注册图表。此处记录求解器实际执行结果，未把单元通过称作独立审美验收。

候选排序当前7项回归通过：同内容对齐/错位、巨大文字槽/自然高度、密度高但真实溢出、显式等距与未知指标、删改内容或缩字号拒绝，确定性与输入不变，以及显式sequence关系不可删除。早期6项运行发现面积并集的浮点尾差，已统一到六位小数；当前7项均纳入最终154项复核。[包内候选JSON](../../skills/how-to-report/assets/design-system/examples/layout-quality.json)直接复现三种同内容布局，不需要案例脚本。算法与指标边界见[排序合同](../../skills/how-to-report/references/ppt-layout-quality.md)。

## 派生设计的实际检查范围

| 对象 | 实际完成 | 不能据此推定 |
|---|---|---|
| 42个参数设计 | 42页正常computed构建与原生导出；逐项核对完整字段、可见文字、图标及图表缓存，42/42通过；实际PPTX绘制对象渐变数为0 | 原型占位内容不代表已检验任意长正文 |
| 17族合成填充对照 | 前后采用相同可读内容；17/17内容与样式核对通过；实际PPTX绘制对象渐变数为0 | 合成叙事不是业务报告效果试验 |
| 参数设计实际成图 | 修订后的42页与17页合成对照均由同台PowerPoint导出，主审实际查看；中心辐射、层级、图例、循环标签与过程连接的已发现问题已修订复看 | 主审复看不替代用户审美验收或所有输入容量证明 |
| 源结构派生 | 历史128页完成同台PowerPoint成图，主审查看8张完整联系表并放大2个疑似文字问题；当前95项是按撤下策略过滤后的子集 | 不是新增95种自由重排算法；缩略图检查不等于逐项最大容量测试 |
| 两设计＋真实FT图表 | 并列与比较设计块加chart.lollipop，经普通grid-compose、预检、computed构建、原生导出；使用记录包含两个design ID与真实chart资产ID | 不能把整页缩略图当设计块，不能由几何通过宣称叙事最优 |

渐变检查针对实际slide、layout、master与chart绘制配置；未被对象使用的Office主题默认定义不计作实际渐变。原始源文件保持不变。大节点拓扑保留其实际结构用途，日常简短说明应优先选择容量与关系匹配的轻量组合，不为了使用模板而把内容强塞进复杂结构。

## 合成输入复现

从仓库根目录运行以下PowerShell命令。样例包含七个合法模式，文字和数值均为合成内容；输出目录每次新建，输入和输出无需放入安装包。

```powershell
$layoutOutput = Join-Path $env:TEMP ('htr-grid-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $layoutOutput | Out-Null
python skills/how-to-report/scripts/report_engine.py grid-patterns
python skills/how-to-report/scripts/report_engine.py grid-patterns grid.G03
python skills/how-to-report/scripts/report_engine.py library --kind grid-pattern --query 栅格
python skills/how-to-report/scripts/report_engine.py grid-compose --input skills/how-to-report/assets/design-system/examples/grid-patterns.json --output "$layoutOutput/author.json" --report "$layoutOutput/grid-report.json"
python skills/how-to-report/scripts/report_engine.py layout-preflight --input "$layoutOutput/author.json" --output "$layoutOutput/layout-check.json"
python skills/how-to-report/scripts/report_engine.py build --input "$layoutOutput/author.json" --output "$layoutOutput/build" --geometry-policy computed --pptx "$layoutOutput/result.pptx"
```

预检可追加`--page PAGE_ID`只看指定页，多个页面可重复该参数。失败返回非零，并可将诊断写到新的报告文件；输出目标已存在时拒绝覆盖。比较内容变化时保留同一profile、tokens和字体环境，并分别保存原请求、修改后请求、作者树、候选报告与布局报告。

预检报告包含读取验证、tokens/事实准备、页面布局、组件展开、渲染验证等实际计时。总耗时包含子阶段，不能相加；该计时不含解释器启动和报告文件发布。要测完整CLI首个结果时间，应另测新进程墙钟。任何实际目标软件成图都单独计时和验收。

## 同输入完整CLI配对计时

同一台机器、相同匿名八页输入，在页面内容诊断复用改动前后各运行三次普通完整CLI构建。这组数据对应独立工程复核前的实现快照；复核后的新增输入校验及文字锚点边界修正未混入计时，不能将该组秒数标为最终源码的重新实测。表中为墙钟秒；不混入profiler累计时间，不含模型调用、Office成图或首次环境准备。

| 轮次 | 改动前（秒） | 改动后（秒） |
|---|---:|---:|
| 1 | 15.1504219 | 10.6893479 |
| 2 | 14.0717610 | 10.3257739 |
| 3 | 13.8539334 | 10.4551980 |
| 中位数 | 14.0717610 | 10.4551980 |

中位数减少3.616563秒，约25.7%。相同输入的8份SVG和8份slide XML逐字节相同，说明这批页面内容与对应幻灯片结构在该对照中保持一致；这不是整个PPTX压缩包字节相等或PowerPoint像素验收。

这个对照测的是消除逐段重复runtime检查后的构建成本，不能单独证明新模式选型、更改内容后的自然高度或业务呈现质量。n=3只够作为本机探索性样本，不报告P95或SLA，也不能据此推算模型多轮修改、人工沟通或整份业务报告制作时长。公开复现命令使用合成输入，不能承诺复现这批匿名输入的具体秒数。

## 算法依据与采用范围

以下来源用于解释算法选择和后续边界；本项目没有因为引用通用布局研究就宣称实现其全部能力。

| 来源 | 本轮采用或保留的判断 |
|---|---|
| [W3C CSS Grid：Track Sizing Algorithm](https://www.w3.org/TR/css-grid-2/#algo-track-sizing) | 先确定轨道宽度，再读取内容尺寸贡献；同排取最大高度。当前是有界Grid子集，没有subgrid或row_span |
| [W3C Flexbox：Resolving Flexible Lengths](https://www.w3.org/TR/css-flexbox-1/#resolve-flexible-lengths) | 继续使用有上下界的grow/shrink、冻结和余量再分配，内容下限不作为可随意压缩量 |
| [Microsoft Research：Adaptive Grid-Based Document Layout](https://www.microsoft.com/en-us/research/publication/adaptive-grid-based-document-layout/) | 将内容与模板结合试排的研究依据；当前采用有限候选及有序区间DP，不处理任意语义重组和自由跨栏续排 |
| [Flutter：Inside Flutter / Sublinear Layout](https://docs.flutter.dev/resources/inside-flutter#sublinear-layout)与[Yoga：Incremental Layout](https://www.yogalayout.dev/docs/advanced/incremental-layout) | 父约束与尺寸依赖有助于划定复用边界；本轮只做同步页面诊断内复用，不把节点ID当成跨构建缓存键 |
| [Cassowary原论文](https://www.badros.com/greg/papers/cassowary-tochi.pdf)与[OR-Tools CP-SAT文档](https://developers.google.com/optimization/cp/cp_solver) | 作为联立约束或复杂离散耦合的后续候选；本轮没有引入这些求解器，不宣称其最优性保证 |

固定结构的尺寸先直接计算；小规模合法候选再枚举，合法连续区间使用DP分页。通用孤行控制、语义绑定组拆分和审美判断仍是不同问题，不能由一个占用率指标代替。当前137项派生设计的制作、内容保留、实际成图和用户撤下状态各自记录，不能由目录数量推断视觉验收。

## 早期内在尺寸与七栅格切片的检查身份

以下为0.11.7早期已冻结切片的历史证据，保留其实际执行范围。后续设计、分页、测量与排序会改变源码和包身份；这些旧hash不是当前扩展包的hash，117项也不包含后续新增用例。

| 项目 | 当前记录 |
|---|---|
| 独立工程复核 | 覆盖78个不同用例；发现的失败已修复，并完成受影响项定向复跑，包括文字锚点与note边界。不是修复后一次完整重跑全部78项的记录 |
| 打包回归 | 另行运行34项，全部通过 |
| 诊断runtime回归 | 另行运行5项，全部通过，覆盖页面内复用与新分析的身份检查 |
| 用例范围 | 三组共117个不同用例，按实际执行组记录；不把复跑重复计数，也不累计旧版本数字 |
| 生成包build/check | 2026-11-18，0.11.7的how-to-report与report-audit两包build/check均通过；Run contract保持0.1 |
| Skill入口validator | 宿主quick_validate.py在UTF-8、`-B`模式下验证两个生成Skill，均返回`Skill is valid` |
| 合成样例正常CLI与原生导出 | 最终generated包完成7个模式的grid-compose→layout-preflight有效→build --geometry-policy computed及原生PPTX导出，全部通过 |
| 实际PowerPoint成图 | PowerPoint 16.0导出7页1920×1080图像，逐页实际查看，未见明显截断或重叠；页面为稀疏合成结构探针，不是美化样板 |
| 匿名已有工程适配 | 八页已有作者工程移除4处手填组件高度，正常build/check/export通过；实际查看3个受影响页面未见重叠。仅验证尺寸适配，未改正文，不公开案例内容或文件身份 |
| 发布状态 | 本地已验证，准备提交；尚未发布 |

| 已验证产物 | SHA-256 |
|---|---|
| 七页合成栅格验证PPTX | `c5e5e38166b4dbf21941b31ef8a954e5a1a062b172d2a1d103211f6ac6592d87` |
| `how-to-report/bundle-manifest.json` | `663329e55e7ee16460a873a20c14a4b50aabb55aa97d0eae11335c95e904ddcc` |
| `report-audit/bundle-manifest.json` | `e2a7b34e3f286e68a28c1ab2dc4ac0b32395c0618f2ed5659448e82a95e46778` |

以上身份绑定早期切片当时已验证的生成包和合成产物；性能表仍保持其复核前实现范围。本文不包含用户业务验收结论，也不记作新一批模型案例测试成绩。

## 2026-11-24最终安装包复核

最终两包已重新build/check，包含所有源库删除、计算器、分页、候选比较和段距修复。独立安装目录中的`measure-layout`、`paginate`、`layout-quality`及正常computed构建全部通过；相同分页输入的两份slide XML与实际PowerPoint复看版本逐字节一致。当前137设计完整分页读取，33项撤下ID与活动目录交集为零，canonical与生成包均只保留95份源geometry；旧ID请求明确拒绝。

[最终包与安装检查](final-package-check.json)记录两个manifest身份及已执行项目。另行完成34项打包回归和4项套件搬移回归，不与前述154项整合检查或91项计算器相关回归简单相加。截图已更新为当前包内目录，身份见[截图记录](../../docs/images/storybook-screenshots.json)。全部为工程与合成输入检查，不是模型批量测试或用户业务验收。

原token转换前的完整包与6份原始PPTX另存本地工程备份，已核对ZIP完整性和逐文件身份；这些原件与备份不进入本次公开仓库。当前库实际删除33定义及99独占几何、原型和说明文件。发布身份以本版本Git提交记录为准。
