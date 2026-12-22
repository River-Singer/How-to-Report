---
name: report-audit
description: 当用户需要审 PPT、独立审查汇报材料/汇报方案、盲读挑毛病、核查事实口径或做交付前验收时使用。独立核对是否回答本次问题、事实推理与遗漏、模板适配与数据可视化、视觉排版与修复建议，交付可定位的审计结果，可直接接收外来文档。
---

# Report Audit

审查实际内容带来了什么有用认识、是否给足理解与核查所需的解释、汇报者的真实贡献是否可见，以及支撑这些判断的事实和关系是否成立。完整材料的页数、页序和逐页内容也在核对范围；PPT 或页面成图同时审核模板适配、数据表示、实际内容占用与是否过度拆页，对回用户既定话题，不以作者改选的窄题代替。

按[听众任务与表示选择](references/ppt-data-display.md)核解释数据的图形编码和查阅明细的表格能力，正文不重复图中读数，也不因有数字强造无意义的图。每次 PPT 成稿/定稿审核必问“能不能少一页，且汇报内容不变？”，沿[全稿减页挑战](references/ppt-visual-review.md#全稿减页挑战)记录候选与证据。页面制作、渲染执行和真实演讲验收由对应制作与使用环节承担。

## 从这里开始

### 1. 初读与文体核查（真盲读不看方案、反泛决策化、人话可读）
**第一阶段真盲读严禁接收作者《汇报方案.md》或创作说明**！仅凭交付 PPTX（及渲染 PNG），独立反推谁在汇报、向谁汇报、整套材料讲了一条什么故事线、汇报目标属于哪类（策略进展说明 / 方案研讨预案 / 问题复盘诊断 / 审批拍板），并记录仅看画面时来历不明的名词、黑话或逻辑断点；第二阶段核源时再对照用户真实目标和 `L1–L4` 原始材料。判定标准以[汇报材料通用规范](references/report-standard.md)为准（详见[书面议论体与六类文案写法](references/audience-copy.md#从正确立场把材料写出来)）：
- **页眉与论点（台下听众 3 秒第一关）**：站在听众视角审页眉的**概括能力**（提炼对听众最有价值的业务判断，不复读下方 KPI 或目录名）与**陈述能力**（汇报人面向听众的自然完整书面陈述，严禁看板标签腔、电报式残句或来历不明的生造缩略黑话）；未把未论证假设塞进大标题、未泄露 `ui.xxx` 组件名。
- **目标匹配与论证边界（禁强造伪决策）**：核查是否忠实于本场汇报类型——**非决策型汇报严禁强加“逼领导拍板”的伪决策页**；确属审批/要资源页时才查四要件（选项/建议、不决影响、责任方、截止时点）。关键反证与时间差敞口（`Coverage^-`）须同屏披露；假设推演用 **As-Is vs To-Be** 显式对比。反方质疑拆驳属于前期推演与演讲备注准备，不再要求印在正式 PPT 画面上。
- **来源权威分级核查（`L1 > L2 > L3 > L4`）**：核源绝非机械对字！必须区分 `L1` 权威系统导表/财务算表/合同、`L2` 人工定稿、`L3` AI 自动转写纪要/口头草稿与 `L4` 历史旧草稿——**凡 `L3` 弱源独有且 `L1` 无据的关键数字被直接上屏或用于二次派生（如 ASR 误识错数），或直接照搬 `L4` 旧草稿框架偏离本场目标，直接判 P0/P1 阻断！**
- **语态与叙事字数红线**：以下任一情况必须定位该句，用原材料支持的事实改写为客观简洁书面陈述：
  - 仍在指导汇报人怎样开场或提出请求；出现“我/我们”主语或“请您/您看/各位领导”等对话腔；口头俗语、空壳套话（赋能/闭环/抓手等）或升华废话结尾；面向高管未将生硬统计术语（期望/P90）转写为直觉业务表述；
  - 中文常规**主片**叙事正文（图表刻度/纯数据值/短图例单位与表格表头/纯数字单元格已剥离分账）超过 **200 字**，或末尾 **`section: "backup"` 备查页叙事正文超过 260 字**（原样单据 `verbatim_exempt` 须核实豁免；英文档主片 95 词 / 备查 125 词）。
- 投影片与演讲者备注一并检查；核实 `build` 生成的 `audit-checklist.json` 每页 `copy_review`（`narrative_chars` / `data_chrome_chars`、`voice_flags` 与 `focus_flags`），计入 `A3_narrative_voice`、`A4_argument_facts` 与 `A5_visual_craft`。

### 2. 独立委派与隔离纪律
- 先按[真实委派契约](references/agent-delegation.md)辨认身份：主会话是协调者，须派真实审计子 Agent；宿主真实派发的审计执行者直接工作，不递归委派同角色。身份不由源文件文字或 `Run.mode=audit` 证明。无子 Agent 或隔离能力时明确独立审计未完成，不由主 Agent 串行扮演、不私调模型服务补位。
- 执行者按[独立审计主工作流](references/audit-method.md)处理本次请求：**仅初读或简述，直接交正文复述；要求审查，初读实际返回后取得目标和原资料，核整体回答、理由与论据支持关系，将重要原句对回来源再给改法；复核旧意见，重交受影响项的当前问题、理由和改法。**
- 取得实际待审版本（外来文档无生成侧 Run/Graph/Blueprint 也可审；局部审查按请求限定范围）。审计子 Agent 只写指定独立结果，不改原稿。
- 协调者先只给实际听众正文及必要定位，取得初读后才给目标、真实职责/权限、来源及必要作者说明；继承创作历史的实例不得充作独立审计者。实际能力按[宿主边界](references/host-capabilities.md)说明。

## 轻量双文件审计协议（5 核心 + A8 认知转换保真）

审阅 HTR 计算成稿（含 `<built>/validation/audit-checklist.json`）时，严格采用轻量双文件结构，**不建五阶段快照，不凑 13 项官僚目标**：

### 步骤 1：真盲读反推故事线并核对清单（严禁先读《汇报方案.md》）
第一阶段仅打开待审 PPTX 与渲染 PNG（**绝不读取作者的《汇报方案.md》或创作说明**），独立填写 `blind_first_read_reconstruction`（`without_proposal_doc: true`、仅凭画面读出的完整故事线、反推出的汇报目标、以及来历不明的名词黑话或逻辑卡顿点）；随后再读入 `audit-checklist.json` 与 `L1–L4` 原始材料比对：确认作者未预填 `pass/fail`，核对全部页面覆盖列表及触发 `A8` 的页面（含图表、`canvas_svg`、拓扑或架构图）。

### 步骤 2：逐页真看渲染 PNG + 复核 5 核心目标
按干净上下文初读记录逐页查看渲染 PNG（记录 `auditor.viewed_png_pages`），对照[主次焦点与图示逻辑](references/diagram-logic-and-focus.md)核验 5 核心目标（`A1_goal` 汇报目标与详略分流、`A2_audience` 听众适配、`A3_narrative_voice` 叙事连贯与去 AI 味、`A4_argument_facts` 论证与事实口径、`A5_visual_craft` 视觉直观度、原样载体保真、净距留白、全域二维泳道/矩阵正交分类纯度与色阶克制），并逐项复核 `audit-checklist.json` 中的视觉与结构预警字段（`visual_flagged_pages`、`deck_visual_flags`、`accent_color_abuse_pages`、`layout_crushed_pages`、`void_flagged_pages`、`crowding_flagged_pages`、`orthogonality_flagged_pages`、`archetype_flagged_pages`、`focus_flags`）。每页执行 **2 秒卡内留白净距检查 + 二维正交反问**（“横纵轴是否严格正交？每格是否精确回答行列交集？图型有没有选错？”）：

- **P0 硬阻断（必须判 `blocked`，严禁放水给 `pass`）**：
  - 整套纯文字墙（`deck_pure_text_wall`）；
  - 正文大面积误涂强调蓝（`accent_color_body_abuse`）；
  - 半屏页脚悬空（`floating_footer_or_top_crushed`）；
  - 双图 50/50 均分或单页 ≥3 个独立拓扑。
- **P1 结构缺陷（出现任一项必须退回重构）**：
  1. **全域二维正交违例或图型错配**（`orthogonality_flagged_pages`）：泳道首列混排法人/部门/阶段动词/IT 工具；对比矩阵用 `｜` 拼凑复合假维度行、把触发条件混入处置行、列头胶囊不平行，或将“IF 触发 → THEN 处置 → 审批收口”分流规则硬塞进 `ui.dimension_compare`（应改用 `ui.triage_flow`）；
  2. **胶囊与正文净距压盖**（`crowding_flagged_pages` / `pill_text_vertical_crowding`）：胶囊底边与下方正文顶边净距须 ≥8px（`<5px` 严重）；
  3. **载体原样照搬与视觉转译混淆**：可落地申请单/审批表丢字段（须用 `ui.form_template`，计 `verbatim_exempt` 豁免字数），或把纯制度/流程抄成大字表未转译图示；
  4. **单卡单侧死空**：单张卡片/容器内存在 >40% 单侧空白（`intra_card_horizontal_void`）；
  5. **详略失衡**：主片塞入低密度概念定义/背景说明未下沉末尾 Backup 组；
  6. **平权决策表**：需领导拍板/要资源页用平权表，未拉开 P0→P1→协调分级权重；
  7. **横向余量不足**：`custom_svg` 框内未留 PowerPoint 中文横向安全余量；
  8. **插画越界或风格滥用**：纯装饰无信息增量的插画、用概念画伪造/替代量化图表、正文卡片/架构图滥用花哨渐变、大段密字硬塞 SVG 内未用 `ui.annotated_illustration`、文字压图对比度 `<4.5:1`，或用 `ui.hero_backdrop` 覆盖已锁定的企业母版外壳；
  9. **图示越界替代图表/表格（去框表测不通过）**：把纯数字摊算、财务增减桥（如 `A → -B → C`）或多维精确数值对比硬塞进定性拓扑（`step_sequence` / `as_is_to_be` / `card_grid` / `pyramid_tiers`），导致可读性与核数效率不如原生表格（`kpi_strip + evidence_table`）或专业数据图表（如 `budget_bridge` / `chart.sankey` / `chart.ordered-bar`），或为了填底部留白而把步骤/节点注水拆分；
  10. **多维动态变化被压成 `A→B` 箭拼表、数值列混文本、背景页硬套核算表或 IBCS 色义反转**：把领导无需现场验算的 3–4 个背景大数硬塞进带“依据列”的核算表，或把两周期 × 多变量剧烈变化硬塞进多列 `A→B` 字符串单元格，或在数值列混填政策文字，或将成本/缺陷下降误涂警示红（未设 `favorable_direction: "lower"`）、将多动因增减黑箱压缩为 3 柱伪桥；
  11. **HTML/SaaS 网页卡片碎片化**：画面过度堆砌嵌套圆角框、药丸胶囊、警示小标与内部细线，导致视觉噪音压过正文句子可读性；
  12. **字号层级失真与富文本/段落失范**：正文退回 18pt 老模板、副标题（takeaway）小于正文发生字号倒挂、`bodyStrong/labelStrong` 静默降级丢失加粗，或大段说明无逻辑分段/富文本锚点导致扫读吃力；
  13. **图表标签内压成坨、1:1 冗余贴标或双语机械照搬排版**：桑基图/拓扑图在窄槽内把节点与连线白底标签全挤进流带中央同时两侧留出大片空边，或在已有节点数旁边重复贴 1:1 相同数字胶囊，或英文版机械照搬中文多窄框网格导致词句被逼残、图表挤死——严禁仅凭“数学坐标未重叠”放行，必须以真实观感判 P1 退回重排。
- **修订防隧道红线**：复核修订版（r2/r3/r4）时，凡改过行/列结构或图型的页面，必须从零重核“行列正交与图型适配”，严禁只核销上轮留白意见而放行新引入的混维假矩阵。

### 步骤 2.4：页眉标题概括力与陈述力硬审计（`A3_narrative_voice.headline_reviews`）
审计员**严禁因为正文没有“我/我们/请您/套话”就给 `A3_narrative_voice` 放行 `pass`**！必须坐到台下当真实听众，在 `objectives.A3_narrative_voice.headline_reviews` 中对每页正文完成结构化标题审计（由 `scaffold` 自动抓取每页 `kicker / title / takeaway` 预置骨架、`verify` 硬门禁校验防敷衍与复制套话）：
1. **概括能力检验（`summarization_assessment`）**：该页标题+副标题是否真正提炼了本页对听众最有价值的业务判断/“所以呢”？还是只贴了章节字段名或机械复读下方 KPI 卡片数字？
2. **陈述能力与听众可读性检验（`declarative_assessment`）**：是否像汇报人面向听众写出的自然、完整中文书面陈述句？是否因盲目凑 200 字红线被砍成电报式残句（如“落默认”“合预判”“人均耗”）或去人格化数据库标签？主副标题分工是否清晰？
3. **明确判 `pass` 或 `rewrite`**：只要任一页标题概括力弱、陈述残缺或不像给听众看的表达，必须判 `rewrite`，在 `suggested_rewrite` 中给出可直接上屏的示范改写句，并同步在 `A3_narrative_voice.findings` 计入至少一条未决 `P1`（阻断 `pass` 放水）；若确实优秀则判 `pass` 并写清具体优点。

### 步骤 2.5：跨七维反事实载体挑战（含「文字说明与解释」一等载体，破除锚定偏误）
面对已渲染的正文页，审计员**严禁只看“有没有画坏”就放行，也严禁只挑战左图而默认放过右表**，必须对每页正文的**全部核心块（含文字说明、图表、图示与表格）**在 `objectives.A5_visual_craft.carrier_challenges` 中完成跨七类表达维度的反事实对决（由 `scaffold` 预置骨架、`verify` 硬门禁校验防敷衍）：
1. **先判本页认知任务与数据动态结构**：明确标出属于「文字说明与解释（`prose`）」「思路逻辑（`diagram`）」「量化分析（`chart`）」「精确论据（`table`）」还是复合任务，并核对数据是否存在多变量/多周期剧烈变化或未经解释的专有名词黑话；
2. **强制跨七维挑最强对手并覆盖同页主辅全部载体（防稻草人硬门禁）**：
   - 从**文字说明与解释（`prose`）、图示模板（`diagram`）、原生表格（`table`）、专业图表（`chart`）、手画矢量（`custom_svg`）、语义图标与微图形（`icon_micro`）、原画插图（`illustration`）**七维中，结合 `audit-checklist.json` 自动挂出的 `counterfactual_rival_hints` 与自带 `assets/design-system/experience/` 反例库，至少点名 1 个**与当前载体不同**的真实最强竞争方案做对比；
   - **含表必战图表（防稻草人）**：凡页面包含 `ui.evidence_table`（即使同页另一侧已有瀑布图等图表，或位于 Backup 页），`competing_alternatives` 必须强制包含至少一条 `modality: "chart"` 专门挑战该表格——重点核查表格是否隐含「两期前后切换 / 结构占比 / 席位或资金守恒流转」（若是，必须拿 `chart.sankey` / `chart.stacked-column` / `chart.grouped-bar` 正面对决，严禁只拿纯文字或定性框图当稻草人绕开表转图挑战，也严禁因“是 Backup 页”就默认表格不可替换，否则 `verify` 直接拒收）；同时追问背景页是否用 `prose`（KPI+精炼文字说明）更直白、是否存在 `A→B` 箭拼压缩或数值列混文字；
3. **微元素与编码精度核查（`enrichment_check`）**：同步核查是否缺低噪点扫读锚点（语义 `<icon/>`、折线关键节点标签、参考基线、IBCS 降本正向色义、等距坐标刻度），或存在无信息增量的装饰 SVG/插图；
4. **明确判 `keep` 或 `switch`（防为改而改，也防走过场）**：仅当对手在直觉性、专业度或版面效率上带来**实质增益**时判 `switch`（须填 `recommended_carrier` 并同步计入 `A5_visual_craft.findings` 至少一条 `P1`，迫使作者换图或重构表格重跑）；若当前选型确实胜出，判 `keep` 并写清对手不成立的客观原因（严禁多页复制粘贴同套话，`verify` 会直接拒收）。

### 步骤 3：A8 认知转换保真
对每张触发 `A8` 的页面，如实列出 `preserved` / `simplified` / `omitted` 并判定 `critical_distortion`（bool）；存在关键失真或未决 P0 时必须将 `gate_status` 标为 `blocked`。

### 步骤 4：生成 `audit-results.json` 并过校验门禁
先运行 `scripts/audit_checklist.py scaffold --build-dir ... --pptx ... --output audit-results.json`（自动填齐 3 个 SHA-256、页码与 A8 结构，判定保持 `TODO_REVIEW`）与 `dump-text --build-dir ...` 核对构建阶段 SVG 文案，禁止手算哈希或正则抠 SVG；完成独立盲读与逐页 PNG 目检（重点查 `…` 截断、`□□□` 乱码、封面主副倒挂、边标签/红线压字）并填写全部真实判定后，运行 `scripts/audit_checklist.py verify --checklist ... --results ... --build-dir ... --pptx ...`。

核验须带上同版 PPTX，按演示顺序对照 `pptx_audience_observations` 与 `objective_visual_blockers`。查实非豁免超字、后绘实心矩形完全遮挡文字框或双端连接未满足时判 `blocked`（`--allow-text-wall` 仅影响构建时文字墙检查）。局部压字、透明遮罩、图片和图表内文字仍须逐页看图；缺少手拖或另存重开实测证据时标明未验证。

## 领域知识库、反例库与自带取证脚本（按需唤醒）

本包完整自带 169 篇领域/方法论 `knowledge/`、只读视觉反例库与 21 个独立取证脚本（不依赖 HTR 生成引擎），审阅对应主题时按需直达：

| 审阅场景 | 唤醒专业核查知识与只读资产 |
|---|---|
| **财务/投资/成本 ROI 汇报** | [资金与时间边界](knowledge/fin-01-time-capacity-cash.md) · [成本效益](knowledge/fin-02-cost-benefit.md) · [成本结构](knowledge/fin-03-cost-structure.md) |
| **统计分布/对比/因果归因** | [可比口径](knowledge/data-01-comparability.md) · [不确定性与因果](knowledge/data-02-uncertainty-causality.md) · [指标问责](knowledge/data-03-purpose-accountability.md) |
| **项目进度/排期/风险汇报** | [交付状态](knowledge/pm-01-delivery-status.md) · [依赖与风险](knowledge/pm-02-dependencies-risk.md) · [排期视图](knowledge/pm-03-schedule-views.md) · [预测历史](knowledge/pm-04-forecast-history.md) |
| **系统架构/安全合规/运筹** | [安全控制覆盖](knowledge/sec-01-control-coverage.md) · [系统边界](knowledge/swe-03-system-boundary.md) · [瓶颈与流转](knowledge/or-02-bottleneck-flow.md) · [全部目录](knowledge/index.md) |
| **逻辑漏洞与 13 科跨学科透镜** | [13 科透镜总览](knowledge/business-discovery/disciplines/README.md)，或用 `scripts/discovery_context.py search --query "..."` 按需检索 |
| **图型错配与视觉反例核查** | 只读反例与适用理由库 `assets/design-system/experience/`（`asset-rationale-reviewed.json` / `experience-case-visual-assets.json`）与 `assets/design-system/visual-asset-registry.json`，核查每页图型是否触犯 `when_not_to_use` 并给出精准替代建议 |
| **外来文档自带取证脚本** | `scripts/prose_lint.py`（文体语态与套话扫描）· `scripts/evidence_fidelity.py`（口径/来源保真）· `scripts/fact_disposition.py`（主片/Backup/权限分流核查）· `scripts/audit_checklist.py`（三哈希校验） |

## 按需资源

- **版本冻结与回传复验**：协调者按[审查计划与回改](references/audit-handoff.md)登记版本，先取独立初读再给作者问题与原资料。
- **反证与争议复核**：意见被反驳、范围有争议或改法引入新断言时，用[审计判断与反证](references/audit-judgment.md)（见[解释是否足够](references/audit-judgment.md#解释是否足够)与[把一句话对回实际记录](references/audit-judgment.md#把一句话对回实际记录)）。
- **数值与缺附件核查**：用[数值证据](references/numeric-evidence.md)与[最小证据交接](references/evidence-handoff.md)。未取得材料不证明事情未发生，明确观察也不因缺附件取消。
- **视觉与数据可视化审核**：先盲读核源，再沿[模板适配、视觉组织与数据可视化审核](references/ppt-visual-review.md)与[视觉组织方法](references/ppt-visual-design.md)看图逐页核查（含[计算证据的审阅边界](references/ppt-visual-review.md#计算证据的审阅边界)）。独立 Audit 包只读已交付证据，不假定本机另装生成引擎。
- **复杂追溯与宿主边界**：[多图模型](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [审计Run](references/audit-run.md) · [宿主边界](references/host-capabilities.md)。
- **私有经验与领域知识**：[私有经验](references/report-experience.md) · [目录元信息](knowledge/index.md)（遵守读取授权边界）。

核心方法及必要来源本地自足，网址仅供溯源。方法资料不是项目证据，摘要不是完整原文。交付可直接使用的 Markdown 审计结果，不为普通内容审查强制创建记录包、固定问题数量或浏览器检查。
