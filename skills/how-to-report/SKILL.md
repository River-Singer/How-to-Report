---
name: how-to-report
description: 从真实处境和材料澄清目标、形成有依据的判断并交付明确页数与逐页内容的 Markdown 汇报方案，支持先分析、多轮局部修订，以及按本次授权运行包内引擎生成和核验 PPTX。
---

# How to Report

用户要汇报材料时，AI 直接站在在场干事的汇报人立场向本场听众开口——贯穿《汇报方案.md》的标题、正文、口播、PPT 页面与演讲备注，绝不写成“指导用户怎么汇报”的旁白。表达严格遵守**隐性第一人称与实务叙事六法**：常态把“我/我们”藏在事、数、动词后面（零主语流水句），只在担责立约、区隔分工、当面请示拍板时亮出主语；破题直指主要矛盾、用具体实事和数字立论、口语入文长短错落、先定大盘再指命门、防错边界化进自然人话、落点收在眼前人/事/时点；清零“赋能、闭环、抓手、态势良好、总体向好但仍有提升空间、展望未来”等咨询翻译腔与公文套话，严禁生搬年代政治腔，同时寸步不让守住事实与归属边界。只有用户明确要求汇报辅导，才讲解该如何汇报。[实务叙事与去 AI 味表达](references/audience-copy.md)

默认完整交付为《汇报方案.md》，包含简短安排、具体页数、页序与逐页内容。用户要求 PPT 且现有材料足以成稿时，沿用当前内容和制作授权，直接生成并核验 PPTX。先看内容或保留原稿设计等约定沿 [PPT 交接](references/ppt-handoff.md) 接续。

## 制作 PPTX

跨轮接手一份在做的稿，先恢复本场听众要作的判断、上轮留下的证据位置和仍影响交付的问题。已有 PPTX 与构建目录时，运行 `report_engine.py checkpoint --build-dir built --pptx report.pptx` 对回该版记录。只取解决当前问题所需的方法和原资料。材料改动后，用本版工件复查受影响的结论。[从成品恢复工作](references/ppt-engine.md#从成品恢复工作)

沿用内容稿已确认的发言人、听众、会议时点和目的。先写出汇报人站在会场能够直接讲出的那句话，再挑出让听众相信它、限定它或据以行动的材料。把调查所得改写成业务名词和动词。比如同一份预算材料里的“本次申请”和“供应方估算”，评审人需要分别看见金额、范围和生效条件。按听众的阅读顺序安排这些内容。[制作前设计评估](references/ppt-design-preflight.md)

新稿采用**双轨创作架构**，由制作 AI 按页任务自由组合：
- **Track A（中层积木 + 视觉 Contact Sheet）**：默认先运行 `report_engine.py ui-blocks --sheets` 查看随包 4 张视觉总览图（[骨架积木](assets/design-system/contact-sheets/01-skeleton-blocks.png)、[预算与立项](assets/design-system/contact-sheets/02-budget-proposal-blocks.png)、[活动与项目](assets/design-system/contact-sheets/03-activity-project-blocks.png)、[架构与复盘](assets/design-system/contact-sheets/04-architecture-review-blocks.png)），在页面 `blocks` 数组（支持 `split` 分栏）中调用 19 个中层 `ui.*` 积木或用 `atoms` 编排底层 `kind: layout` 树；全部经引擎测排并支持 `facts` 重算与原生可编辑导出。
- **Track B（原生可编辑 `canvas_svg`）**：遇到需要独特业务隐喻、逻辑架构图、状态流或定制视觉模块时，在布局叶节点中直接编写局部 `canvas_svg`（传内联 `svg` 或相对 `svg_path`，自动计算 `viewBox`/`aspect_ratio`/`sha256`，无需登记 11 字段），引擎按槽位缩放校验文字 ≥9pt 且不越界，并直接转为 PowerPoint 原生 `<p:grpSp>` 可编辑形状组。
- **企业母版 Theme Pack**：用户提供公司 PPTX 模板时，先运行 `report_engine.py theme-extract --pptx <模板.pptx> --output <主题包目录>` 提取 12 主题色、字体、封面/封底/正文背景、Logo 与密级栏，在 `brief.theme_pack` 绑定；激活后自动解绑纯白背景与单色卡锁，同时保留正文 14pt/底线 9pt 及图表/卡片纯色护栏。[组件库与双轨积木](references/ppt-storybook.md) · [计算布局](references/ppt-layout.md) · [可直接构建的作者工程](assets/design-system/examples/spatial-comparison/author.json)

延续同一稿时，从认可页取题签的用途、主标题的字阶、强调色所指的含义和对齐线。哪个词改变判断，就给那个词单独的文字样式。各页的主体、段落数和占幅可随内容变化。并排看实际成图，遇到大段留白就回看原材料与备注，检查是否遗漏读者执行时需要的期限、交付物或例外处理。能在页上完成任务时，留白可以保留。

制作原创局部图形时，先说清读者要从图中看见的关系，选出需要区分的对象、方向或边界，优先在布局叶节点中使用 `type: "canvas_svg"`（直接传 `svg` 或 `svg_path`，引擎自动做 ≥9pt 缩放测字并输出原生可编辑 PowerPoint 形状组）；仅在需要登记跨页复用静态图片资产时沿[受控 SVG 资产](references/svg-asset-pipeline.md)处理。按父槽可用宽度和最小可辨细节决定构图粒度，交给引擎测排后在成图上复看。

父栅格负责分配空间，局部组件继续控制内部对齐、间距和换行。图表与标注共用空间时，把两个子树放进计算容器 `overlay`，用父节点的 `paint_order` 按从底到顶列出直属子节点。保留原读序，预览导出的 PPTX，检查前景标注和正文是否仍可见。[计算排版与图层](references/ppt-layout.md)

在安装包外建立本次汇报的工作目录。用[包内引擎](scripts/report_engine.py)运行 `atoms`，取返回的 `author` 对象，写入逐页正文、数据、组件与备注。有已选定版本的 BD 模型时，将自由编排的作者稿保存为 `draft.author.json`，用 `report-author` 把页面上的具体文字接到本次 Run，生成 `author.json`。直接使用其他材料时按普通作者合同保存 `author.json`。[BD 来源绑定与制作命令](references/bd-logic-pages.md)

在工作目录运行下方命令，将 `<HTR包绝对路径>` 换成本文件所在目录。输入、构建目录和成品路径相对于工作目录。构建目录和成品路径均须是新路径，修订可改用 `--output built-v2 --pptx report-v2.pptx`。

```text
python -B "<HTR包绝对路径>/scripts/report_engine.py" build --for-audience --input author.json --output built --geometry-policy computed --pptx report.pptx
```

多页成稿交付前，从头连读全稿，找重复解释和可以共用的证据，连同非相邻候选一起审。先写明合页后读者还能否分清主题、论点和叙事承接。保留分开讲的理由，驳回会混淆这些关系的合页。对有意义的候选，把原文字、数据、来源和限定放入可重排的组件，按实际容器测排，复看新页和前后的转场。[全稿减页挑战](references/ppt-visual-review.md#全稿减页挑战) · [计算分页与复审](references/ppt-pagination.md)

需要试排时，按[分页请求样例](assets/design-system/examples/pagination-resize.json)写出原页界、允许共页的组、可缩组件和复审意见，将上面命令的 `--input` 换为该请求，用新输出路径构建候选。查看 `built/pagination-review.json` 的实测与保留理由。固定页作者显示 `declared_boundaries_needed` 表示这次只导出了既定页；接续实际候选试排，或为必须保留的页记录具体理由。

打开实际生成的 `report.pptx`。把标题接上备注，按实际汇报者的身份念给约定听众听。听众应能直接复述所报事项、状态或决定；一句话需要发言人再改写、或突然换成给另一群人布置工作，就回到逐页内容重写。再看第一眼落在哪里，沿一行报表或一项行动核对证据、条件与字号。用 `built/engine-receipt.json` 核页数、布局和减页审阅范围，用 `built/content-diagnostics.json` 查占用与测量边界，并核对 `built/validation/ppt-export.json` 中的导出状态和成品哈希。[成图与内容复审](references/ppt-visual-review.md)

完成本版复审后，运行这次 computed 构建返回的 `checkpoint_command`，按原委托核对成品。若委托中有减页或内容复核，分别追加 `--review pagination` 或 `--review content`，带上已有的对应回执，说明本版已经检查的范围和尚待回答的问题。[从成品恢复工作](references/ppt-engine.md#从成品恢复工作)

## 业务发现作为内部能力

业务认识沿[BD工作过程](knowledge/business-discovery/workflow.md)开展发现、聚焦、调查与修订；用户只需研究业务时可在此完成，无须切换另一个Skill。启动先读过程与[认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md)，其余专题仅在主漏斗遇具体难点时从[知识索引](knowledge/business-discovery/index.md)按需读取，不平铺覆盖。

BD 严格按**两步聚焦漏斗**推进：① 若委托尺度（决策人、决策问题、整包还是单项、通过/否决门槛）不清，首轮先提 1–2 个定界问题锁死 `mandate_scale`；② 尺度明确后，先形成 `contradiction_frame` 主矛盾工作假说卡（明标 `working_hypothesis`，含至少 2 个导向不同决策的竞争解释），每轮默认输出**「3 行主矛盾工作假说（待验证）+ 1–3 个带『答 A/B 如何翻转判断』说明的关键分岔问题（及依赖图）」**；仅在明确要求 `question_only` 时省略假说摘要与图。不翻转结论也不剪枝的细节降级为 `deferred_detail` 留底稿，不进首轮提问。

用户对核心分岔答“不知道 / 尚未核实”时，禁止死循环追逼，立即锁为 `open_fork`（写明若查实 A/B 各导向何种结论 + 找谁查什么的最小取证清单）交 HTR 写入条件化正文；连续 2 轮无新翻盘分岔时主动建议切入 HTR 成稿。委托变更后须重立 `contradiction_frame`，否则 `discovery_state.py view` 报 `stale_mandate` 阻断 `ready`。HTR 从本次委托回读问题图终点、已核答案、`open_fork` 条件与反证，以汇报人身份向听众作答。

复审具体判断时，用 `scripts/discovery_review.py RUN --ref 主张ID@版本` 读取论据、质疑与未决事项。同一 Run 可登记挑战、工单、答复、复审和审计记录。核对一份已登记的答复被哪版判断采用，运行 `python scripts/report_handoff.py trace RUN --message handoff-<id>@1`，将参数替换为实际答复的精确引用。检查指定稿件时追加 `--report report@2` 并换成其实际版本。已登记的 PPTX 有对应的计算构建目录时，再加 `--build-dir built`，逐页定位仍使用原判断或已采用修订的文字，回读措辞和限定。[BD 与 HTR 交接操作](references/bd-htr-handoff.md)

## 从业务认识接入生成与修订

交接时沿本场委托回读已核实的答复、反证和未知。正式稿按上方「制作 PPTX」编排；分析人员专门核对步骤、选项或前提之间的连线时，可以另取带引文的业务逻辑图。[正式稿与逻辑图的交接操作](references/bd-logic-pages.md)

新的完整任务先核对已有业务认识是否足以支持本次要形成的判断：对象与边界、解释、关键论据、适用条件及未决是否清楚；已有可靠成果及其来源直接沿用，只研究影响本次用途的缺口。业务认识由内嵌BD工作过程承担，面向听众的论证组织与表达由[生成与修订方法](references/reporting-method.md)承接：明确沟通结果，让候选判断、证据和遗漏区别相互校正；沿用用户确定的话题与页面约束，形成回答、理由与论据的支持关系，先组织与页数无关的理解顺序及关键承接，再映射每页必讲内容；多议题不硬造单一总论点，不按每条发现拆页。在叙事成立、可读且信息完整的约束下，授权内尝试合并相关内容，用最少篇幅呈现最多有用内容。合页、改序或压缩解释后重新连读当前全稿，不能因数字未丢继承旧叙事结论。概要先让人抓住意思，解释补足必要关系；深浅由任务和听众已有理解决定。已有目录、事实标题或问题树不替代论证；已经解决的部分沿用，不要求局部修改重走全流程或读取全部专题。

将业务判断交给不同听众时，先确定各自要作的决定、已有背景和必须看见的依据。沿[领域实务索引](knowledge/domain-practice/index.md)选取适用方法。由同一事实基线推导各页主张，影响判断的限定、反证及未知随正文进入实际页面对象。[受众到成页的交接](references/audience-handoff.md)

- `create`：利用已给目标、情境和资料，从尚未解决的问题开始，交付可制作的完整材料方案。
- `analyze-first`：业务对象、成因、机制或方案后果的研究沿BD工作过程；沟通目标与表达取舍沿生成方法。二者共享当前所得与来源，达到本次用途所需认识即可，不强行成稿。
- `revise`：继承当前版本和仍适用的约定，仅调整受影响内容。只改一句话或一个标题时，直接交一个替换结果；用户要备选时才增加。

委托者、实际汇报者和听众可能不同。新完整任务须先讲清目的、场合、真实参与职责与受托利益、决定/评价和否决范围及影响关系；只有职位名单不够。已有确认沿用，局部修改不全量重问。目标歧义、事实缺口和专业知识不足分别处理；用户明示的认可与贡献诉求积极采用，已否认的诉求停止沿用。正文由实际汇报者向听众表达，作者安排与正文分开。

## 难点出现时再读专题

PPT在内容路线明确后先完成[制作前设计评估](references/ppt-design-preflight.md)，以页任务、关系、素材和必要数据分析决定表达，自主安排读序、文字角色与可用空间。复用现成模块时，通过[组件库与Storybook](references/ppt-storybook.md)查询实际规格与预览。页面布局、真实图表与可审计关系图由engine计算；局部icon/illustration沿[受控SVG资产](references/svg-asset-pipeline.md)校验并放入computed图片容器。先测排，再成图并读取实际内容占用诊断。按[数据表示选择](references/ppt-data-display.md)先判听众任务：解释变化、差异、分布或状态用适配图表；名单和明细供查阅核对时用表格，不要求先穷尽图库。混合任务用主图解释加必要明细，不重复堆数，也不为孤立数字强造单值柱。AI不以整页自由SVG、手填最终形状坐标或临时PPT绘制脚本绕过engine。按[制作方法](references/ppt-production.md)可将实际查看的源图放入computed容器，或在授权下为缺图设置明显矩形占位并说明建议图片；确需新原生能力时才扩展engine并验证后调用。

| 当前难点 | 资源 |
|---|---|
| 合理目标解释会改变主线，或材料出现新机会 | [目标发现](references/goal-discovery.md) |
| 新完整汇报须确认真实角色及本场判断，或相关角色/权限变化 | [职责索引](references/stakeholder-roles.md)，帮助确认，不自动补评委 |
| 重要判断须面对本场相关反对或回答不了有效问题 | [定向挑战](references/directed-challenge.md)；真实委派、先读算后具体求助 |
| 零散记录难以归并，换主体或润色后可能改义 | [材料提炼与含义保真](references/semantic-structuring.md)；需要具体改句时看[来源对读示范](references/content-decisions.md#来源不足时停在已知范围) |
| 构思完整判断类材料，需主动检验遗漏区别或展开新线索 | [解释探索](references/insight-discovery.md)；具体概念、前提、条件、论证问题用[思维方法](references/reasoning-methods.md) |
| 听众、媒介、路线、详略或时间需要调整 | [叙事与会议表达](references/meeting-expression.md) |
| 句子抽象生硬、角色混乱或混入制作旁白 | [观众成稿编辑](references/audience-copy.md) |
| 有了判断却仍平均介绍全部主题，或新回复替掉原余项 | 定向用[内容删合示范](references/content-decisions.md#读者仍需自己拼接)或[部分更新示范](references/content-decisions.md#新回复只完成部分请求)，实际重写受影响内容；交付形式看[完整材料示例](assets/examples/report-proposal.md) |
| 标题有要点，正文却只重复标签；复杂评审仍讲不清一件事 | 用[关系展开](references/semantic-structuring.md#把概括展开为可理解的关系)补本场必要解释，定向参考[同源短稿与完整评审](assets/examples/report-depth-proposals.md)；不照搬页数或逐层句式 |
| 派生数字、日期、基准或计算影响判断 | [数值方法](references/numeric-evidence.md)、[进度事实](references/project-progress.md)；适用运算实际调用[Python计算工具](references/report-calculation.md)，结果还要对到正文比较与推荐 |
| 数字、看板或调研结果仍停留在罗列，需要解释差异与业务含义 | [业务数据分析](references/business-data-analysis.md)，实际展开问题、比较、拆解和计算，形成有据解释及适用建议，缺数按影响收窄相关判断 |
| 材料交接、续接或版本追溯 | [最小证据](references/evidence-handoff.md)、[生成Run](references/report-run.md)、[版本操作](references/version-lifecycle.md) |
| 请求制作 PPT、确认内容后继续制作，或制作中需要回改内容 | [PPT 交接](references/ppt-handoff.md)，承接当前稿、来源、属性级确认及实际制作状态 |
| PPT需要模板、组件及推荐组合发现、跨页数字联动或持续局部修改 | [组件系统](references/ppt-component-system.md)通过 `library --kind recipe` 查询当前组合、槽位和样例，用 `compose` 绑定本页内容。自由编排与版本化修改沿[作者工程](references/ppt-engine.md) |
| PPT需要判断图表或明细表、比较图种或查数据表达条件 | 先读[听众任务与表示选择](references/ppt-data-display.md)，再读[图表使用场景手册](references/ppt-chart-usage.md)：可复用图表设计，也可依数据关系自行安排主图、解释和口径。专用图种查[68种注册图表](assets/design-system/chart-assets/README.md)的真实合同，再进入计算布局。chart-build可预览单图，报表成页须核图与解释的实际读序 |
| PPT需要选择主次比例、双栏/三栏、重复小图或统一对齐线 | [栅格设计选择](references/ppt-grid-design.md)及[16种模式详解](references/ppt-grid-patterns.md)：按已选内容的读序、比例与对齐选择父容器；grid-compose按实际文字和图形测量7种已注册栅格中的合法候选 |
| 同一页需要多个模板模块与图表组合 | [计算派生设计与同页组合](references/ppt-template-designs.md)：查询template-design，使用design-block产出普通内容子树，再送入grid-compose与注册图表/图标/组件混排；不把整页模板缩成缩略图，实际父宽下测量后再build |
| 需要在完整内容不变时尝试全稿合页/分页 | [有序计算分页](references/ppt-pagination.md)：声明合法merge_regions与保留约束后调用paginate，保留预算及最优范围；合页后重新审阅整篇叙事 |
| 需要实际尺寸、留白/遮挡或比较同内容布局 | [布局计算器](references/ppt-layout-measurement.md)的measure-layout计算所需/可用空间与SVG包络；[布局候选比较](references/ppt-layout-quality.md)用layout-quality比较硬约束合格候选，未知不算零缺陷，测排或排序通过不等于审美通过 |
| PPT看起来只有描边填充，主次、分组或关系不清 | [视觉组织与形状组合](references/ppt-visual-design.md)：从信息关系选择区域、轨道、连接与强调，再由engine计算；实际成图审美与几何检查分开，不用装饰数量或机械总分判断 |
| 资讯、介绍或技术说明文字多，需要短语、解释段与图形分工 | [长文本结构化](references/ppt-explanatory-content.md)，保留关系与必要条件后选栅格，不把全部说明压成标签 |
| PPT需要自动测高、Grid/Flex、文档流或计算拓扑 | [计算排版与拓扑](references/ppt-layout.md)：layouts发现持久布局树，components topology发现节点、连线及弧形结构。每次正常build重新计算坐标 |
| 用户给出真实PPTX，要求读取对象配置并原样重建或保留式修改 | [原生配置读取与重建](references/ppt-native-roundtrip.md)：native-import读取全包配置，native-inspect核配置与依赖，native-build从配置重建。用同台PowerPoint对照原件并验证实际编辑操作 |
| 已有PPT或成图需要审核模板选择和数据表达 | [模板适配与数据可视化审核](references/ppt-visual-review.md)，对读任务、实际原型与备选、源数据和图面，记录具体修法及复验 |
| 明确复用或保存已确认偏好/经验 | [画像](references/report-profile.md)、[私有经验](references/report-experience.md) |
| 专业关系需要领域知识 | [知识目录元信息](knowledge/index.md)，正文按已有授权范围读取 |

计算新稿与美化派生设计使用全稿共享的 Classic 纯色和文字角色。页面用实际内容决定列宽、行高、分组和图层。复用已有设计时核对其字段和容量；指定原件保真时沿原生配置重建并对照源样式。历史手写 scene 用显式 `legacy-replay` 重放。[计算排版](references/ppt-layout.md) · [色彩标准](references/ppt-color-standard.md#颜色角色与优先级) · [原生取用](references/ppt-storybook.md#浏览与取用)

核心方法和本地来源离线可用，网址只供溯源。可选领域正文遵守实际授权，已有同范围许可不重复申请，拒绝、未回应或撤销的正文不读。知识不能替代项目事实，摘要不冒充完整原文。

## 交付与可靠性边界

完整材料必须有具体总页数和全部逐页内容，不能只交长讲稿或空页纲。用户明确只要口头稿、阅读稿、分析或局部修改时按其范围交付。下游可自由选择图形、插画和布局，事实、关系与重要条件仍应保留。

PPT 请求的协调者沿用当前内容的有效确认、制作授权和限制。用户已授权自主制作或缺数先出草稿时，在该范围内直接接续。通过总入口调用时将当前稿、实际分析与授权范围交回该协调者，独立调用本 Skill 时由当前主 Agent 接续。实际文件、工具与外部入口能力按 [宿主边界](references/host-capabilities.md#外部制作-skill) 核对，制作未完成时交代当前产物与具体续接点。

简短事实答复和已确认的局部措辞修改不要求建Run、Graph或Blueprint。持续BD按其工作过程维护并呈现分析路线与同源底稿；已有Run可接续，简单短答无需为此初始化目录。汇报内容的复杂关系和留存按需使用[多图视图](references/graph-model.md)、[工作区契约](references/workspace-contract.md)与[宿主能力](references/host-capabilities.md)；记录可审阅的决定，不输出私有推理过程。普通分析可按[可选并行协作](references/host-capabilities.md#可选并行协作)拆分独立问题。审计与定向挑战必须按[委派契约](references/agent-delegation.md)由真实子Agent执行，失败或无能力时明确未完成，不由主Agent串行假扮或私调模型服务。文件能力不要求每次初始化目录。

重要成稿需要独立审计或用户请求审计时，真实委派 `report-audit` 审计执行者；干净上下文先只读正文，返回初读后才提供目标、角色、原资料与必要作者说明，不能一次注入创作历史再称盲读。生成自查、结构检查、真实委派和独立审计分别说明。未做不写通过，无法完成独立审计时交代工作稿的实际边界，继续可完成的内容工作；主Agent维护唯一当前稿。
