# 从内容判断接续 PPT 制作

用户要求制作或更新PPT、确认内容后继续制作，或制作中回改内容时读取。内容沿[生成主线](reporting-method.md)，按有效授权接续时，先完成[制作前设计评估](ppt-design-preflight.md)，再沿本包的[制作方法](ppt-production.md)绑定与生成。底层原生 PPTX 编译由包内 [runtime/ppt-engine](../runtime/ppt-engine/README.md) 承担（技术溯源与上游 MIT 许可见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) 与 [runtime/ppt-engine/LICENSE](../runtime/ppt-engine/LICENSE)），视觉资产可取自本次选择的模板、授权素材或按任务设计的局部图形。

## 保持同一任务

主Agent维护唯一当前稿、来源和有效约束。先完成本次实际需要的正文，沿用用户对内容的真实确认及当前制作授权。用户已授权自主决定或先出缺数草稿时，在该范围内继续到实际产物。需要用户决定且超出已有授权的实质内容再交确认。只有模型交稿时，用户确认仍为待取得。

确认按实际属性生效，包括语义、逐字措辞、页数、页序、原稿设计和对象修改范围。语义确认允许在保真范围内调整措辞。用户锁定的页序或逐字内容继续遵守。制作决定按明确委托执行并记录，新的实质内容变化回到受影响判断，按有效授权处理。

交接前按[听众表达](audience-copy.md)核对汇报者、听众与本场目标，逐页读正文和备注。两处均用隐性第一人称的书面议论体，准确保留事实、责任与归属。说明会影响判断的未知、风险和核对事项，有据时写清后续安排。材料评价、补数请求和制作方法留在作者说明。

## 本项目制作约束与执行位置

每次PPT续接先读取本节及本次有效请求，将采用的约束来源、例外和实际profile/palette身份延续到既有brief或工作记录，不新增必填文件。审计取得任务与来源后使用同一份当前约束，不能从旧案例或记忆猜测；没有生成侧工程的外来稿直接按用户实际要求审查。

| 约束 | 实际执行位置 | 当前保障边界 |
|---|---|---|
| 新稿及结构变动在绑定、成图前完成表达选型与容量预算 | [制作前设计评估](ppt-design-preflight.md) | AI判任务/关系与真实组件适配，现有validate/build核输入与几何；不是自动审美判定或新增用户批准 |
| 先定话题、理解顺序与必要内容，再映射页面；叙事成立后授权内试合页 | [内容主线C](reporting-method.md)、[内容路线](meeting-expression.md#让内容关系形成路线)、[页面组织](meeting-expression.md#先确定页面要讲完整的内容) | AI内容判断与实际稿件审阅；尚无自动语义硬门禁 |
| 先判听众任务：解释数据用适配图表；名单/明细查阅核对用表格；混合任务避免重复 | [表示选择](ppt-data-display.md)、[注册图表合同](../assets/design-system/chart-assets/catalog.json) | 由AI根据用途及实际图面判断；无需查遍图库才允许明细表，不以有图对象代证解释成立 |
| 用一致的单位、色义、尺度表达同类比较。作者按实际内容安排图面、文字和标注 | [视觉语法与篇幅预算](#页面视觉语法与篇幅预算) | 对照成图确认读者能辨认共同基准、主次及必要限定 |
| 每次PPT定稿审核挑战能否少一页且内容和理解关系不变；结构改变重审叙事 | [全稿减页挑战](ppt-visual-review.md#全稿减页挑战)、[叙事复验](meeting-expression.md#结构改变后的叙事复验) | 先核语义再试排；全稿候选及必要试排由真实审阅/制作承担，不是自动求得全局最优页数 |
| 新稿优先通过 `storyline.json` → `route --storyline` → `draft --storyline`（或单页 `route` + `draft --init`）走 `page.blocks` 编排 80 积木（59 弹性拓扑 / 4 原画插画编排 / 25 整页模板 / 68 FT 图表 / 24 正交皮肤 / `ui.custom_svg`），自动页脚贴底并继承本稿视觉规范；禁手写裸 `layout` 纯文本墙 | [思路→PPT 桥接](storyline-to-ppt-bridge.md) · [主次焦点与选型](diagram-logic-and-focus.md) · [积木手册](ppt-storybook.md) · [编译器](../scripts/presentation_compiler.py) | 作者声明内容和关系，由引擎计算位置。受众构建检查文字墙、强调色与封面层级，导出时再查成品字数、遮挡及已声明的连接要求。见[分阶段复核](ppt-acceptance.md#发布前后怎样复核) |
| 拓扑优先保留 PowerPoint 手拖吸附 | [计算拓扑](ppt-layout.md#按端口曲率与净距求解) · [局部 SVG](svg-asset-pipeline.md#可编辑画布的原生连接) | 计算布局叶 `component: "topology"` 的 `tree` / `layered` 可填 `routing: {}` 求原生线路，省略则保留直线入口。仅在接受失去吸附和箭头时显式选 `precise`。移动后重查连接和避障 |
| 只改现有 PPTX 的局部对象 | [受管原稿操作](ppt-native-ops.md) · [旧配置重建](ppt-native-roundtrip.md) | `ops` 先查能力与对象绑定。`layer.compose` 调整连续同级矩形的前后顺序及成组。`state_pair.insert` 在有明确角色的槽位内增补两框一线，`state_pair.reflow` 凭上次回执局部重排。普通换字不自动重排。旧配置目录和历史重放分开处理 |
| 正文14 pt、最小9 pt，字体/富文本/行距/段距按全局角色 | [文字标准](ppt-text-standard.md)、[report-14pt profile](../assets/design-profiles/report-14pt.json) | profile解析是程序行为；绑定report-14pt的computed生成文字有9 pt发布闸门。源原生保真对象、图片内部文字及未绑定profile的兼容路径不获同等保证 |
| 新稿采用Classic；正文黑、次要文字深灰，图形与标题沿统一语义角色 | [色彩标准](ppt-color-standard.md#颜色角色与优先级)、[色卡资源](../assets/design-system/palettes.json) | 程序解析注册palette与语义角色；显式固定色、图片及原生资产按实际能力保留，审阅实际成图，不宣称所有内部对象全局改色 |
| 新稿与全部美化派生模板使用本项目tokens覆盖样式，禁止渐变；原件保真不擅改 | [色彩实现](ppt-color-standard.md#颜色角色与优先级)、[原生取用边界](ppt-storybook.md#浏览与取用) | 这是新稿和美化派生设计的硬约束；原样保真重放保留源样式，不代表任意旧导入资产已自动转为实色 |
| 复核稀疏页面、大图少数据及内容是否完整，不追求铺满 | [空间诊断](ppt-storybook.md#页面空间诊断)、[诊断实现](../scripts/presentation_content_diagnostics.py) | 程序输出面积估计、未知范围与提示；AI结合page.job和实图审阅，没有自动80分或100%覆盖门槛 |

### 同一论点需要多块互补或并列图示时（叙事主导排版，不再强绑 `auto_layout`）

沿用[汇报材料通用规范](report-standard.md)。先确认各块材料服务于同一判断，时间、实体和条件可核对。**引擎只提供排版与测字能力，叙事主次、放缩比例与图/表升降级由制作 AI 负责决策**：

- **两条合法路径（按需任选，不再强制所有 2–3 图页必走 `auto_layout`）**：
  1. **显式叙事骨架（优先推荐，AI 已有清晰叙事主次时）**：直接在 `page.blocks` 中使用 `split`（显式主次 `ratios`，如 `[65, 35]` / `[6, 4]` / `[7, 3]` / `[1, 1]`）与 `stack` 嵌套组合出 **左右非对称、上下分层、T 型（顶部总盘+下方两栏）、倒 T 型（上方对照+底部通栏时间线/状态轨）或 L 型**。引擎默认**左上对齐**（`justify="start"`，严禁各框各自居中漂浮），窄辅栏（`<520px`）多行 `evidence_table + notes` 自动下叠避免挤压，并由 `doctor` 预警底部大留白（`DOC_EXCESSIVE_BOTTOM_VOID`，`tail >= 34%`）。
  2. **声明式自动试排（`auto_layout`）**：当你希望引擎自动在多套拓扑间对比容积与留白时，在 `page.blocks` 放一个顶层 `auto_layout`，填稳定 `id`、`block`、[关系](storyline-to-ppt-bridge.md#合成示例) `relation`、2–3 项 `items`（声明 `focus_role`）与可选 `quality_gates`（含 `max_unused_inner`、`min_focal_share`、`max_tail` 底部留白硬上限）。浅宽横带主视觉（`interval_timeline`/`status_track`/`chevron_flow`/`kpi_strip`）在三项 T / 倒 T 通栏中已支持 `band_focal_adjusted`，不会被裸矩形面积误杀。
- **反留白与次要图表降级原则**：
  - **绝不把宽幅时间线/状态轨硬塞进窄右栏**：底部留出 35%–50% 死白时，立刻改用**倒 T 型**（把时间线拉通放到底部）或上下 `stack`；
  - **辅区小数据图表主动降级为紧凑表格**：当次要/辅区（`context`）数据仅 ≤4–5 项且放在窄侧栏（`≤480px`）时，优先降级为紧凑型 `ui.evidence_table` 保留原数与单位，把绘图面积让给主视觉（`doctor` 会发出 `DOC_SECONDARY_CHART_DOWNGRADE_TABLE` 提示）。

`discover` 查积木，`capacity` 估容量。三项按关系试排，常规候选含 T 或 L 型。未通过可限次补测栏宽。图示、FT 图表、证据表各一项时可按原序补试 T/L 变体。部分图表与图示叠排可重分高度。`measure` 默认给出 `error_summary` 和 `fix_hint`，`--cache-dir` 复用未改页，`--fail-fast` 首错即停。

```powershell
python -B scripts/report_engine.py capacity --blocks ui.evidence_table,ui.process_flow
python -B scripts/report_engine.py draft --auto-layout intent.json --output author.json --report layout.json
python -B scripts/report_engine.py measure --input author.json --cache-dir .htr-cache
python -B scripts/report_engine.py build --input author.json --geometry-policy computed --for-audience --render-pngs --output built --pptx report.pptx
```

在包外工作目录运行，脚本指向安装包。输出用新路径，素材或母版用相对路径时沿用同一 `--assets` 根目录和回执的 `measure_command`。保留原始 `intent.json`。内容或约束有变，改原稿重跑 `draft`，不手调尺寸。`--prior-report layout.json` 只供参考，跨进程仍须实测。按[汇报材料通用规范](report-standard.md)查 `copy_budget` 和 `voice_flags`，常规中文主片含图示标签 ≤200 字（`section:"backup"` 备查页 ≤260 字）、正文 12–14pt、标注 ≥9pt。逐页复核实机图、来源与遮挡。

> **`--render-pngs` 渲染回退链**：若本机或容器未预装 `cairosvg` / `playwright` 导致 `--render-pngs` 报错，不要跳过目检，按以下回退链渲染真实 PPTX 成图：① Windows 优先用本机 PowerPoint COM（`Presentation.Slides.Item(i).Export(..., 'PNG', 1920, 1080)`）；② Linux / 无 Office 宿主机用 `soffice --headless --convert-to pdf report.pptx` 再用 PyMuPDF (`fitz`) 或 `pdftoppm -png -r 150` 转为逐页 PNG。

`layout.json` 的 `pages[].trials` 记录试排。`pages[].table_expansion.selected` 有索引（含 0）表示所列各表单元格字号从 12pt 增至 14pt。退回查主因 `code`、环节 `layer`、建议 `action` 及 `additional_blockers`。无解页先读 `diagnosis.first_step` 和 `diagnosis.controls`，对照 `copy_floor.minimum_excess`。单项全宽通过仍须实测同页。单项测量若破坏锁定或事实绑定，查 `unavailable`，保留未知。`failures` 仅统计主因，`next_actions` 已去重。`recovery_plan` 的精简和拆页建议须核实，保留单位、来源及限制条件。

遇 `non_native` 查 `non_native_editability`。矢量未必可原生编辑。FT `chart.network` 线宽表示权重，不自动吸附。拖动跟随须双端绑定原生连接符并实机复验。拓扑另查 `topology_routes` 的 `branch_warnings` 和逐边 `checks.prior_conflicts`。遇 `SEARCH_INCOMPLETE` 查预算、槽位及端口限制，保留锁定约束。

## 制作输入

制作前明确采用何种视觉资产及其表达责任，或说明当前内容为何无需配图；使用判断记录在现有设计说明，不要求每页加图。局部icon/illustration沿[SVG资产合同](svg-asset-pipeline.md)，表格与日期区间沿[Classic表格](ppt-tables.md)；图片整体与表格单元格的编辑粒度分别验收。

当前稿及其必要原资料是内容来源。复杂任务可以在包外保存简短`ppt-brief.md`，已有记录足够时直接复用。交清本次目标、汇报者、听众职责与知识、现场或阅读、时限、会后用途、当前版本、全部正文和口播，以及真实确认和各属性效力。

按[最小证据](evidence-handoff.md)提供数字、单位、期间、基准、状态、归因、重要限制、必要计算凭证和定位。来源含截图时实际查看并提取其信息，交清所用数字、筛选范围和可支持的趋势。数据输入图的业务信息进入可编辑内容，原图用于对应核源，成品是否展示图片依实际用途决定。重要条件与对应主张在本次使用方式下共同可见。模板样文与历史数字由本次输入替换。路径与哈希指向实际读取并计算的对象。

同时交接当前内容就绪范围和B已经形成的分析。复用当前稿、brief、工作记录或已有analysis-plan，交清主要业务问题、实际分析结果及依据、事实共同支持的含义、重要建议的理由、尚未区分的解释，以及哪些结论受缺口或冲突影响。完整汇报同时沿用简短论证概要：既定话题下的回答、支持理由、关键论据及其为何支持判断；这些关系由[论证方法](method-argument.md#从本场问题建立论证层级)形成，不因已有页标题而省略。再交清C采用的讲述顺序及关键承接理由：听众先知道什么，后续问题与回应为何在这里出现。已支持主张、条件试算、明确假设和未知分别保持身份。制作者绑定已经转换为本场发言人立场的逐页正文与口播；`page.job`或已有页面安排交清本页话题、必须讲完整的内容及它在主线中的用途，不新增必填字段。先有内容路线，再在有效页数约束内组织页面与挑选组件；单一分论点、SCQA功能或图表不自动占一页。合页、拆页、改序或压缩解释后按[叙事复验](meeting-expression.md#结构改变后的叙事复验)重新连读本版，旧结论不能仅凭数字仍在而继承。

用户允许先做分析草稿时，内容范围可记为`draft-analysis`，这是交接说明，Run和控制器的既有状态照各自合同使用。必要未知随具体判断进入正文、对应备注或作者区，影响主判断的条件在实际使用方式下可见。补数清单逐项给最小字段或替代说明、已有资料已查范围、要区分的解释、会改变的判断及当前可讲范围。某分支缺数时继续独立成立的内容，制作与导出可在该边界内完成。

制作输入包括 tokens、允许资源、对象编辑要求、包外项目根和输出路径。使用特定模板时，注明[自有模板索引](../assets/templates/README.md)中的选择或用户提供的模板根。图表改数、表格改单元格、文字和形状编辑分别按实际操作验收。

## 定量内容的图形承载

按[数据表示选择](ppt-data-display.md)先确认听众是理解数据关系，还是查阅核对对象与明细。解释趋势、差异、分布、构成或状态比例时，实际检索注册图库并采用有意义编码的图表；正文不逐项报数或复述图中读数。供应商名单、人天明细、范围和报价逐项核对时，表格是适配的首选，不要求先查遍图库。混合任务让主图解释、必要明细供查，避免重复。不能为没有比较基准的孤立数值强造单值柱，也不能伪造分母、混合期间或把异单位共轴；必要标签、单位、条件和有依据的解释继续保留。旧‘表格最低优先’只约束解释型页面，特定案例的禁表要求按当前有效范围解释，不外推为通用禁令。

## 页面视觉语法与篇幅预算

可先定页面框线再填组件，也可围绕一张关键图展开。按[栅格设计选择](ppt-grid-design.md)安排对齐、留白和容器尺寸。并排比较同一量时让尺度、单位和颜色含义可比，让标签贴近对应柱、交点或流带。密度有差异时允许改变说明位置、列宽和视线入口。没有分母的绝对量用能读出实际量级的表示。

本项目将篇幅视为稀缺资源：先保证事实、理解前提、问题与回应及讲述顺序成立，再在用户授权范围内尝试一页/合并相关证据；在这些语义约束及图形真实、统一字号可读、无遮挡溢出条件下最小化页数。不能先锁定少页，再把不同叙事职责挤成剩余内容页。更多有用内容不等于堆更多字或指标。先共享尺度、图例和重复标签，移除空泛导语与重复读图，调整区域及图形占幅，再看是否仍需拆页。正文保持14 pt，其他角色遵守全局字阶且最小9 pt；不能将正文偷换成小标签、删条件、造数、堆装饰或铺满面积来换取减页。用户已锁定页数/顺序按授权边界处理，新授权覆盖旧安排的相应部分。每轮实际定稿审核沿[全稿减页挑战](ppt-visual-review.md#全稿减页挑战)记录可合并对象或保留篇幅的具体证据。

## 连续制作与不同意图

新稿从页面任务确定表达，沿本包制作入口测排、导出并回看。使用已有模板时读取对应字段和变体；原创组合沿实际支持的局部组件、内容分组和计算布局。字数或容器改变时按当前字号重测，保留已确认的内容与用户明确指定的样式。

先按[真实委派](agent-delegation.md#审计按实际读取阶段交接)的独立审计读取顺序完成当前内容审阅，再处理布局、模板及文字样式。审阅者读取实际正文与逐页备注，沿全稿核业务问题、分析结果和收束之间的连接。当前只支持描述性发现或诊断问题时，保持相应结尾。证据动作类组件需要上游已经成立的分析与建议依据。

保留原PPT的局部修改带入原件、指定页与对象、允许改动及应保留属性。先核实当前编辑能力，操作后按原件比对未改范围。当前SVG编译入口接收结构化SVG项目，原生PPT保留式编辑须有实际可用的编辑能力与对应验证。能力缺失时保存已完成内容和准确续接点。

沉淀可复用模板时，从用户参考资料提取结构、tokens、参数与variants，建立匹配的Master/Layout/slot合同和AI使用文档。模板库保留复用规则及用户资产，实际报告数据和截图留在本次任务。新模板逐variant用实际参数检查和渲染调试后登记范围。

HTR的定向挑战与独立审计继续按[真实委派](agent-delegation.md)执行。缺依赖、容量失败或导出中断时保存当前稿、有效确认及已有输出，诊断并安全修复，从真实续接位置继续。

## 回传、修订与交付

回传真实PPTX、所用主题、实际检查和未完成项。取用模板时一并交代其身份。按当前稿对照事实、单位、关系、条件、结论、请求及锁定属性，必要时记录内容位置到输出页或对象的对应关系。重新阅读最终页面与口播，检查实际听众能否直接理解业务意思。

正常构建后实际读取本版`content-diagnostics.json`，结合[页面空间诊断](ppt-storybook.md#页面空间诊断)与页面任务处理低占用、过度拆页及大图少数据提示；不能凭看到文件或无报错宣称内容适当。

结构检查、含义保留、实际渲染、原生编辑及真人理解各有自己的证据。逐页回看溢出、裁切、重叠、可读性、强调和条件位置，修改后复验受影响内容。对象编辑按实际需要操作、保存和重开，报告对应范围。

交付分别陈述内容可用于什么、哪些判断仍有限制，以及实际构建、成图和编辑检查完成了什么。内容审阅读取真实材料、页面与备注后形成结论。分母可读、建议标签齐全、JSON完整和工程ready均按实际证据范围解释，用户质量评价取得后另行记录。

一次完整审阅后，将同根因缺陷聚合，最多做两轮定向修复和实际复验，核受影响页、关联判断及修复新引入的问题。当前用途所需认识与必要条件已交清便按授权交付。达到预算仍有重要缺陷时保留草稿、具体影响和续接点，未知随依赖它的结论限缩。用户新反馈或新材料按实际影响开启续接。

新材料或改稿先更新唯一当前内容及相关来源，再同步参数、页面、口播和检查。用户质疑建议依据、总体与子群关系、用途去向或遗漏解释时，重开相应内容判断，先回B更新分析摘要和主张证据，再修页面。纯样式修改可沿用未受影响的内容结论，实质判断变化须重新审阅相关范围。历史交付及审计绑定版本保留原字节，旧通过只覆盖旧产物。交付真实文件、实际检查结论与影响使用的待完成项，恢复时重新核对当前版本和仍有效约束。

## 场景化样式调研与当次汇报定制皮肤（无锁定企业母版时必做）

内置 24 套正交皮肤与 Classic 色卡是稳健底线，但不同行业场景的视觉语言差异显著（例如：**财经/投研/财报汇报**通常采用极细 `0.5pt` 表格框线、纯白数据格、强对比高突出的数据图表；**董事会高管汇报**重极简黑底线去框；**制造/质量工程**重清晰全框防串行；**外部客户演示**重高留白与柔和焦点）。因此，当用户**未提供锁定企业 PPTX 母版（`Theme Pack`）**且汇报带有明确行业或场景属性时，制作前须执行**场景样例调研 → 定制皮肤合成**两步：

1. **必做前置：搜索并研究对应场景的主流样例 PPT 风格**：
   - 使用网络检索查找该行业/场景下的主流高质量汇报样例与版式习惯（如财经/投行/券商研报、FT 数据新闻、咨询战略、临床医学、工业工程、SaaS 发布会等），提炼具体可量化的视觉特征：**表格框线粗细与竖线取舍、表头填充与对比、图表网格线与数值突出方式、卡片边框形态、主辅强调色比例（≤15%）与曲线风格**。
   - 若当前宿主处于离线或无联网能力，**禁止伪造已检索结论**，明确告知用户离线状态并从 `discover --styles` 提供的 `custom_skin_starters`（`finance_research` / `executive_minimal` / `industrial_engineering` / `client_keynote`）中选择最匹配基线。
2. **合成为当次汇报专用的 `brief.custom_skin`**：
   - 将调研提炼的视觉参数写入 `storyline.json` 或 `author.json` 的 `brief.custom_skin`（含 `name`、`domain`、`research_sources` 及 `table` / `card` / `flow` / `chart` 细粒度参数，如 `table.inner_rule_width: 0.5`、`table.vertical_rules: false`、`chart.base_variant: "finance_audit"`、`flow.curve_mode: "kappa"`），引擎自动做 **WCAG ≥4.5:1 对比度兜底、线宽限幅 `[0.4, 2.5]`、去正文花哨渐变** 并全稿统一继承；
   - 若用户已提供企业 PPTX 母版（`brief.theme_pack`），**企业母版外壳与品牌色始终处于 `Locked` 最高优先级**，`custom_skin` 仅允许在不冲突前提下微调正文表格/卡片细线。

## 曲线克制与选型规范（何时用、用哪类、怎么画、禁用场景）

本节约束承担叙事或视线引导的曲线。拓扑节点之间的功能连线优先按[计算拓扑](ppt-layout.md#按端口曲率与净距求解)求解，依据端口、曲率、净距与真实连接选择线形。

1. **全稿克制配额（严禁滥用）**：一份 10–15 页的正式汇报中，曲线叙事页（`ui.organic_split_focus` / `ui.milestone_wave` / `ui.causal_loop` 或局部 `canvas_svg` 曲线）**最多 1–2 页**；绝大多数页面仍以正交网格、清晰表格、直线/正交避障连线和克制图表为主。
2. **按语义选型**
   - **有机 S 曲线区域分隔 + 贝塞尔视线牵引（`ui.organic_split_focus`）**：仅用于“左全局盘面/唯一症结 → 右唯一核心破局动作”的**非对称焦点转移页**；多方案平权比选用 `ui.option_cards`，精细对账用 `ui.evidence_table`，绝不乱画 S 曲线。
   - **光滑波浪 / S-Curve 演进曲线（`ui.milestone_wave`）**：仅用于表达 3–6 个阶段的**势能节奏与爬坡拐点**（如试点→拐点→稳态）；需要精确日历比例或任务依赖时禁曲线，回退 `ui.interval_timeline` / `ui.gantt_roadmap`。
   - **正负极性系统因果回路弧（`ui.causal_loop`）**：仅用于表达**增强（R+）/ 调节（B-）系统反馈飞轮**；单向顺序步骤用 `ui.step_sequence`，带网关回退的审批流用 `ui.bpmn_gateway_flow`（正交 A* 避障，不画曲线）。
   - **多对多分层数据血缘（`ui.data_lineage_flow`）**：仅用于 3–4 层上下游多对多系统/数据血缘映射，用光滑水平 S 曲线避免直角折线交叉成团。
3. **工程画法硬契约（怎么画）**：
   - 优先直接调用上述正式语义积木；确需在 `custom_svg` 里手画局部曲线或自定义皮肤装饰线时，**必须**调用 `presentation_ui_styles.py` 提供的 `render_kappa_curve_svg`（**κ-Curve，Yan et al. SIGGRAPH 2017**，稀疏关键锚点在局部最大曲率处精确插值且自动 $G^2$ 连续、无损升阶为 PowerPoint 原生 `<a:cubicBezTo>`，非常适合波浪里程碑 `milestone_wave` `curve_mode="kappa"`、有机分隔线、视线引导弧与无控制柄平滑曲线）、`render_bezier_curve_svg`、`render_quadratic_spline_svg` 或 `render_elliptical_arc_svg`（自动执行 de Casteljau / W3C F.6.5 曲线截断 + `anchor="tip"` 90° 正交切线箭头），**严禁**手写箭头三角形坐标、**严禁**曲线不截断斜穿箭头底边。
   - 单页最多 1 条区域分隔曲线 + 1 条视线牵引弧，严禁 ≥2 条视线牵引曲线互相交叉；起点紧贴源卡外边，箭头尖端精确轻触目标卡外边（0 越界、0 留缝）。
4. **多语言测字基准**：涉及中/英/德混排或德文长复合词时，遵守 [中英德混排实测测字误差表](multilingual-text-width-calibration.md) 边界，预留 ≥12px 右内边距。

## AI 手画 SVG 原画与插图使用与排版规范

**核心原则：画 SVG 的唯一目的是把纯文字干涩难懂的具象对象、空间关系或系统机制变直观，绝不为画而画。** 立项动笔前必做「删图检验」——*“如果删掉这幅 SVG，听众理解核心论点的速度会不会明显变慢？”* 若答案是否，则不画。

1. **何时画插画与交互式提案闸门（按场景分级，路由返回 `illustration_proposal`）**：
   - **营销 / 推广 / 宣传 / 活动 / 发布场景（`proactive_recommend`）**：鼓励主动使用 `ui.editorial_split`、`ui.hero_backdrop`（`backdrop_preset="prism_glacier"` 140 面原生低多边形封面）、`ui.radial_focus_map(variant="orbital_burst")` 营销棱镜放射图与 `ui.spot_card_grid`，强化传播辨识度与记忆点。
   - **高管汇报 / 评审 / 决策场景（`propose_to_user_before_inserting` · 严禁静默硬插）**：若某页信息密度高、听众认知负荷重，希望通过插画做视觉缓冲或适度展现高级视觉水准时，**严禁 AI 静默直接画完塞进页面**；必须先向用户主动提案——例如：*“我发现这个页面的信息量比较密集，需要加一些插画来为听众的信息摄取的过程增加些缓冲，我设计了几个样式，你看看，如果可以的话我们就放进去”*——并列出 2–3 套具象样式方案（如极简几何缓冲分栏 `ui.editorial_split`、无字剖面引线图 `ui.annotated_illustration`、或零位图棱镜建筑/放射隐喻），待用户拍板后再生成；高管汇报全稿原画/插画页仍建议控制在 **≤ 25–30%**。
   - **优先不手画（常规数据/流程页）**：常规流程/泳道/时序/BPMN/甘特/RACI/对比矩阵/68 种量化图表，直接调内置参数化弹性积木并挂 `<icon/>` / `icon` 字段，零手画成本；财务明细表与原样审批单属插画禁区（`forbidden`）。
   - **最高价值手画场景（`role="diagram"`，扁平纯色、原生可编辑）**：
     - **IT / 网络 / 安全部署架构**。常规节点关系优先交给计算拓扑。需要专用图标和 DMZ/VPC 分区时，用局部 `ui.custom_svg` 组合 `<icon name="server"/>` 与原生连接符（`<p:cxnSp>`）。图标可从 `external-app|firewall|load-balancer|api-gateway|server|container|database|cache|message-queue|cloud|shield|lock` 中择一。预设外形如 `curvedConnector3` 只描述线形，端点与整线避障分别检查。
     - **工业产线 / 硬件接线 / 物理空间改造**：旧 PLC 旁路、硬件单向光隔离、车间/仓库/门店平面动线对比（现状 vs 改造后）；
     - **非标复合结构**：59 种标准拓扑装不下、硬套会扭曲原意时。
   - **「棱镜冰川（`prism_glacier`）」形态重构与深海蓝冰慢速光谱规范**：无锁定企业母版时，启用 `brief.custom_skin: "prism_glacier"` 自动触发两层联动——① 封面/章节页经 `ui.hero_backdrop` 生成 140 面放射收敛 DDG 原生 `<a:gradFill>` 低多边形底图 + 54% 透感深蓝玻璃；② 正文表格与图表守住极清透纯白底与 `0.6pt` 冰蓝细表线，6 大核心图示自动切换为**「深海锚点 × 6 阶蓝冰慢速光谱」形态重构**（4 项 `card_grid` → 冰原放射四棱片；3–5 项 `step_sequence`/`chevron_flow` → 冰川折光带；2–4 柱 `house_pillars` → 冰山棱冠战略屋；双路 `fork_paths` → 非对称斜切晶棱；3–4 层 `onion_layers` → 正六棱晶层；2×2 `value_matrix` → 45° 旋正菱晶矩阵），以极地深海（`#0B1F42`）在 ~15–20% 唯一焦片上锁死信息重点，经 **6 阶慢速冷光谱（`#0B1F42→#143E78→#2268AD→#3E97D3→#7AC5EC→#DCF3FC`）**消除单面断崖并自然汇入日光冰原，并遵守**几何张力律（禁平底正立等腰三角与 0° 方格平铺；允许 `◇/⬡/⯃` 偏心晶核 + 外围非对称斜切棱片，高光棱线严格避字）**；`prism_obsidian` / `prism_emerald` 保持纯色切角架构不变，企业 `Theme Pack` 锁定状态下自动屏蔽形态覆写。
2. **双轨渲染分工（`diagram` vs `illustration`）**：
   - **结构图/物理拓扑轨（`role="diagram"`，默认）**：面向 IT 部署图、设备拓扑、示意链路，经 `presentation_canvas_svg.py` 转为 PowerPoint 原生可编辑形状组（`<p:grpSp>`），支持 `<icon name="..."/>` 矢量宏与原生连接符。确需双端吸附时在 `<line>` 上声明 `data-htr-require-snap="both"`，按[画布约定](svg-asset-pipeline.md#可编辑画布的原生连接)绑定两端节点和站点。装饰线或单端引线可省略此要求。
   - **原画/插画轨（`role="illustration" | "editorial_backdrop" | "spot_accent"`）**：面向概念剖面图、氛围底图与微插画（单图上限 512 KiB / 1500 元素 / 12000 路径命令，严格拦截脚本与外链），经 OOXML 双流 `<asvg:svgBlip>` 无损矢量 + `2048px` 透明 PNG 兼容回退嵌入，任意缩放零锯齿且可在 PowerPoint 中右键「转换为形状」；支持 `fit="cover" | "contain"`、9 锚点 `align`、`clip_rx` 圆角裁切与 `aspect_ratio="auto"`。
3. **渐变谨慎使用硬红线（能力支持 ≠ 鼓励滥用）**：
   - 渐变是评价高度两极分化的视觉风格——用得克制能营造景深，用得泛滥立刻显得廉价炫技。引擎支持原生 `<a:gradFill>` 与双流原画渐变**仅作为兼容兜底能力，绝不代表正文该加渐变**。
   - **正文默认纯色扁平**：一切 IT 架构图、结构框图、卡片、表格与数据图表**默认 100% 纯色填充 + 清晰描边**（黑灰白结构 + 10–15% 强调蓝/风险红），**严禁给普通业务卡片/框图加高饱和、光泽、霓虹或彩虹渐变**。
   - **唯一允许渐变的狭小边界**：无锁定母版的封面/章节底图（`ui.hero_backdrop`）或极少数确需光影/景深辅助空间理解的独立原画（`role="illustration"`），且必须低饱和、同色系克制过渡、绝不削弱文字可读性。
4. **四类原画编排积木的精准选型**：
   - **`ui.hero_backdrop`**：封面、章节过渡或战略愿景定调页；满幅 `cover` 原画配引擎自动保底 WCAG AA（≥4.5:1）的半透明遮罩（`scrim_side="left"|"right"|"bottom"` 留出原画呼吸窗）与原生大字标题/核心指标。
   - **`ui.editorial_split`**：产品机制、转型场景或方法论阐释页；非对称双栏并置 1–5 条结构化论点卡与圆角满幅/留白概念插画。
   - **`ui.annotated_illustration`**：物理设备、IT 硬件/软硬协同架构或复杂机制剖面拆解；**原画本身保持干净无拥挤文字**，全部中英文解说交给引擎按 `[ax, ay]` 自动纵排的原生 PowerPoint 批注卡与零交叉矢量引线/靶点。
   - **`ui.spot_card_grid`**：仅当 2–4 项核心支柱确有具象空间隐喻或产品机制画面需要风格统一的微插画辅助理解时启用；**普通行政/党建/文档清单或纯文字并列盘点严禁用 `spot_card_grid` 硬画深底几何简笔画**（改用 `ui.card_grid` / `ui.option_cards` / `ui.evidence_table` + 内置语义 `icon`）；插画 SVG 内部禁塞 `<text>` 标题，全部文字放在卡片原生 `badge`/`metric`/`title`/`detail` 字段。
5. **绝对反触发与克制红线**：
   - **严禁替代量化数据图表**：趋势、对比、占比、排序、偏差与财务拆解必须使用 `ui.ft_chart`（68 种图表）或 `ui.budget_bridge`，不得手画无刻度假图表。
   - **严禁替代明细核对表与原样审批单**：逐项核算用 `ui.evidence_table`，可直接落地的审批/申请单用 `ui.form_template` 原样承载。
   - **严禁覆盖企业母版（Theme Pack）锁定外壳**：已启用企业母版且锁定封面/页眉/保密栏/背景时，不用 `ui.hero_backdrop` 强行覆盖母版装饰，仅在正文安全区内使用 `custom_svg` / `editorial_split` / `annotated_illustration` / `spot_card_grid`。
   - **同稿风格一致与文字外置**：同稿插画必须统一调色盘、线宽与视觉语言，严禁把长段正文塞进 SVG 内部文字导致缩放不可读。

## 高效直出与避坑清单（把隐性制作经验沉淀进工作流）

复盘跨环境实战后，以下五条实操经验直接决定制作速度（10 分钟级 vs 1.5 小时）与首版观感质量，制作与审阅须一并遵守：

1. **封面主次不填反（`design.cover/split`）**：`design.cover/split` 底层 `subtitle` 是大主标题、`title` 是横线上方眉标、`topic` 是副主题。直接写 `hero_title` + `eyebrow` + `topic` 直观别名即可，引擎会自动正确映射并在 `--for-audience` 下拦截倒挂封面。
2. **反面选型护栏（别为了用复杂积木而用）**：
   - **长句不硬塞 `ui.mind_map`**：每个叶子框控制在 ≤25 字的凝练短语（引擎已改为自动 2 行折行、放不下直接 `measure` 报错，绝不再静默截断成 `…`）；原话长句明细请下沉 `ui.evidence_table`。
   - **普通 3–4 列要点严禁硬用 `ui.spot_card_grid` 画深灰简笔画**：行政盘点、三类工作、附件清单优先用 `ui.card_grid` / `ui.option_cards` / `ui.kpi_strip` / `ui.evidence_table` 配 82 枚内置矢量 `icon`。
   - **跨度极度偏斜的历史/里程碑时间线使用 `ui.interval_timeline` 的 `spacing: "equal"` 等距模式**：不要硬套 `ui.step_sequence`（步序箭头适合操作流程而非历年沿革），也不用默认比例拉距造成左空右挤；直接传 `spacing: "equal"` 或仅写 `label` + `action` 即可均匀排布 2–8 个节点（窄辅栏自动切竖轴）。
   - **单行 3–5 步流程（`ui.process_flow`）优先精炼边标签**：长交接物名称引擎已自动抬升到节点上方独立轨道避免压字，但仍建议边标签 ≤10 字保持视觉清爽。
3. **不手写 300 行临时脚本绕弯路**：直接走 `storyline.json` → `draft --storyline` → 就地填真实事实 → `measure` → `build --geometry-policy computed --for-audience --pptx report.pptx --render-pngs`；不要给每页硬写 `visual_hint` 绕过自动路由。仅在标准图示无法保真表达时用局部画布。`draft --storyline` 的 `supplied_pages` 列出已给图示内容的页，`example_pages` 标明待替换页，核实并换完该页示例图文和数据后再移除页脚 `right_text` 的“图中内容为示例”，保留真实出处。
4. **一键提文本与生成审计骨架（把审计构造耗时压到 1 分钟内）**：
   - 核对构建阶段 SVG 文案用 `report_engine.py dump-text --build-dir built`（或 `audit_checklist.py dump-text`）。实物另查 [PPTX 与 PNG](ppt-acceptance.md#发布前后怎样复核)，不能用 SVG 计数代替。
   - 审阅者独立初读正文后再跑 `report_engine.py audit-scaffold --build-dir built --pptx report.pptx --output audit-results.json`（自动填齐 3 个 SHA-256、页码与 A8 必填字段骨架，所有判定保持 `TODO_REVIEW` 守住独立性），随后逐页看 PNG 并核验。
5. **PNG 目检 6 条硬核查清单（绝不走过场）**：逐页打开 PNG 实查 ① 封面主标题是否最大且不断词；② 是否存在 `…` 截断或 `□□□` / `☒` 缺字乱码；③ 边标签/基准日红线/图标是否压盖正文；④ 是否存在半屏以上无意义死白或极度左空右挤；⑤ 单页字数与重点色是否克制；⑥ 事实日期/数字/年份（例如严防把往年旧邮件混入本年）是否 100% 忠于原件。
