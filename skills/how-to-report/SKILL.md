---
name: how-to-report
description: 做 PPT、写工作汇报、制作汇报材料/汇报方案、项目评审或管理层决策演示时使用。新稿默认先激活内置业务发现（BD 六维正交原理 + bd_cli.py）理清目标、缺口与黑箱术语，再以书面议论体交付《汇报方案.md》并生成 PowerPoint 原生可编辑 PPTX；建议同装 report-audit 启用独立审计。
---

# How to Report

> **第一性原则（单一权威入口）**：本入口只保留 **5 步铁轨、核心底线与 O(1) 路由索引**；十条文体与版式细则见 [汇报通用规范](references/report-standard.md)（SSOT），禁止重复堆砌长说教。完整独立审计（Hard 4）须同装 `report-audit`；单装须声明未独立审计。

---

## 0. 第 0 阶段：强制 BD 六维扫描与前置对齐简报（新稿必过）

凡从原始材料新起汇报（非增量 `revise`、非纯翻译、无锁死大纲），必经内置 BD 引擎（`bd_cli.py`）闭合 [六维正交原理](references/bd-first-principles-axes.md)，跳过将被 `doctor` 记 `DOC_BD_INTAKE_BYPASSED`：

1. **六维扫描与 Source Trust Registry**：
   - **$e_1$ 场域与类型**：先定 `explain | proposal | diagnosis | decision | governance | advisory`——**并非所有汇报都要**拍板页，非决策会禁硬造伪决策页；战略研判与制度建言遵循 [咨询建言五维方法论](references/advisory-consulting-methodology.md)（宏观→独立同行禁自引本企→三级 HOW 级联→一手图证→平权同色）。
   - **$e_2$ 时序与因果**：缺共享背景时先交代来路（$t_{-1}$）→现时体量（$t_0$）→不干预后果（$t_{+1}^{\text{BAU}}$），再讲预算/方案。
   - **$e_3$ 证据主动拉取**：求差 $\Delta E = E_{\text{req}} \setminus E_{\text{avail}}$，缺关键业务台账时主动向用户索要，不拿局部报价单硬撑立项。
   - **$e_4$ Source Trust Registry（可信源与独立性）**：`L1 导表/合同 > L2 定稿 > L3 AI 纪要（未核禁入数/派生）> L4 旧草稿`；乙方报价单严禁充当甲方工作量依据。
   - **$e_5$ 黑箱术语与 $e_6$ 受众颗粒度**：表内未知局部枚举先反问定义再转译人话；主片留决策聚合结构，明细沉末尾 Backup。
2. **1 轮前置对齐简报 + 活约束账本**：存在高杠杆缺口或歧义时先交 1 轮极简**前置对齐简报**（汇报类型与目标 + 拟定页序 + ≤3 个带 `decision_flip` 的提问）。用户多轮修订拍板的新红线（禁词、权责边界、比例要求如 `30% 趋势 + 70% 实操`），随时用 `bd_cli.py mandate` 追加至 `mandate.json` 或写入 `brief.compliance_guardrails`，由 `doctor` 与 `report-audit` 自动共享。

---

## 1. 书面议论体、标题优先权与 `copy_budget` 分档

- **核心文体与高中生可读性底线**：[汇报通用规范](references/report-standard.md) 与 [十一维句法画像](references/register-syntax-profiles.md)——**书面议论体**（论点—论据—论证—下一步安排，反方拆驳留方案与 `notes`）、**隐性第一人称**（不写“我/我们/请您/您看”）、剔除套话（赋能/闭环/抓手）与开发口语（`喂给 AI`、`省心效果`）。**听众看不懂则汇报归零**：面向非技术/综合管理听众必须过**高中生可读性测试**，凡“受控平台/范式/同源联动/权威信源/脱敏/HTML/WBS/敏数”或英文 `heavy-tail` 一律译成日常大白话，必留术语首次出场必用半句白话点破。
- **跨文化双轨（`brief.discourse_profile`）**：① **中文党政/国企/合资上行汇报（`zh_institutional` + `header_mode: "zh_nominal_topic"`）** 采用**单层简洁“定语 + 中心名词”标题**（无副标题导语、禁 `必须/立即/建好/强化` 等命令式动词）+ **左分支正文**（`基于…条件，可实现…效果` / `在…方面存在不足，需…`）+ 页底克制单行小结条（`callout_banner` `variant: "verdict_strip"`）；② **英文/外方高管汇报（`en_executive` + `header_mode: "en_kicker_action"`）** 保持 `Kicker + Action Title` 主干前置与形合句法；③ 日常运营/项目默认双层页眉（`topic_plus_takeaway`）。
- **全稿五维一致性（`brief.glossary`）**：核心术语在标题/图表/表格/正文/备注只用唯一规范名，登记 `glossary`（`canonical` + `forbidden`）由 `doctor` 自动查 `DOC_TERM_DRIFT`、`DOC_STALE_CROSSREF` 与同页重号。
- **标题优先权（双维铁律）**：`slide_header` 居全页信息最高优先级，须同时达标**标题的概括能力**与陈述力（单行无折行、禁电报残句与生造黑话；`zh_institutional` 守简洁名词化，`en_executive` / 默认轨守完整业务判断）。
- **`copy_budget` 正交分档（纯数字与纯算术公式剥离入 `data_chrome_chars`）**：
  - 默认常规讲演（`executive_speech`）：中文主片 **≤200 字** / Backup **≤260 字**（英文 95 / 125 词）；
  - 咨询研报留档 / `explain` 概念教学与培训测验（`brief.copy_profile: "advisory_readahead"`）：主片 **≤380 字** / Backup **≤440 字**（含例题推导、术语首现释义或随堂测验时直接复用本档，免生硬砍字成电报式缩略语）；
  - 实操操作手册（`brief.copy_profile: "playbook_manual"`）：主片 **≤520 字** / Backup **≤580 字**。

---

## 2. 四类载体分工与视觉克制铁律

1. **按听众认知任务精准选型**（细则见 [数据表示选择](references/ppt-data-display.md) · [图示符号学](references/diagram-semiotics-and-weight.md) · [主次焦点](references/diagram-logic-and-focus.md) · [点线文法](references/diagram-generative-grammar.md)）：
   - **文字说明与解释（`prose`）**：`ui.kpi_strip` + `ui.section_band`（同级一/二/三左脊线齐平）/ `ui.structured_list_card`（编号+粗体导语双层卡）/ `ui.paired_evidence_card`（1 对 1 同构图证卡）呈背景原理与结构举措；`ui.callout_banner` 仅限 1–2 句单结论条且**默认平实中性（`tone: "neutral"`，禁给普通说明/边界框套蓝竖条与大蓝勾图标以免“为设计而设计”）**，禁装多要点或破坏同级序号脊线，不在背景页硬造依据列核算表；
   - **图示拓扑（Plan A 内置 L2 组件优先 → Plan B 规范 `ui.custom_svg` 精绘）**：原生 `ui.*` 是 L1 点—线骨架的现成结构组件（与 L3 视觉主题皮肤解耦），**85%+ 页面一律走 Plan A 直调原生高管图示组件，禁退化成纯文字卡堆叠**（`chevron_flow`/`input_platform_output`/`cycle_loop`/`step_sequence`/`paired_evidence_card`/`anchor_feature_grid`/`equation_synthesis`/`chat_dialogue` 均支持 `compact: true`/`max_height` 控高，`section_band.entries` 支持 `columns: 2`，多列实景截图默认 `paired_evidence_card` `orientation: "context_top"` 上文下图）：
     - 高管主力图示（零手绘即达专业视觉）：`ui.anchor_feature_grid`（左锚点→右 2×2 特性）、`ui.equation_synthesis`（A+B→C 公式+1→N 路线）、`ui.bipolar_watershed`（左正例/右警示→双向分水岭→底部目标）、富结构 `ui.input_platform_output`（编号核查规则+状态标+把关边界框）、`ui.chat_dialogue`（传 `mapping_panel` 自动连 ①..④ 虚线箭映射右栏）、`ui.cycle_loop`（四阶段设 `variant: "executive_cards"` 四角高管卡飞轮）；其余 60 种完整弹性拓扑见 §4 全量 O(1) 路由表。
     - **Plan B（仅当内置组件无法无损表达专属空间隐喻/复合拓扑时启用）**：严格按 [点线文法 §四](references/diagram-generative-grammar.md#四双轨制图执行协议plan-a内置-uiplan-b规范手绘-uicustom_svg-精绘工艺) 的 6 条可复现手绘工艺（1:1 `viewBox` 槽高映射、点线与正向箭先行、三档字号+10–15% 胶囊 KPI 锚点、纯色扁平**零渐变**、显式换行宽度心算、必过 `check-svg` 全绿）绘制 `ui.custom_svg`。
   - **数据图表（68 种 `ui.ft_chart`）**：占比多类取 **Top 6 + 举例式中性灰 `Others`**（`chart.doughnut`/`treemap`），稀疏比价用 `lollipop`/`dot-plot`，流转用 `chart.sankey`，成本下降为优必设 `favorable_direction: "lower"`；全稿主片普通柱图占比 ≤60%；
   - **原生表格（`ui.evidence_table` / `ui.form_template`）**：精确论据与原样单据，禁多列 `A→B` 箭拼格与格内散文墙；三档可复算规则下，一步除法加页脚简式（**≤15** 字），多步派生自动配末尾 **`Backup · 测算依据`** 页。
2. **四套排版特征值风格（`brief.layout_style`）与企业母版边界**：公包支持按需在 `brief.layout_style` 切换 4 套正交排版特征值（默认 `classic_grid` 商务白底直角；`soft_capsule_bento` 雾灰底无边框圆角便当盒；`heterogeneous_topology` 切角多边形/圆环/κ-曲线异构拓扑；`frameless_swiss` 暖白宣纸 90% 无框发丝线瑞士风），黑灰白主色 + ≤15% 语义点缀（Classic 强调蓝 `#0077C8`，风险红 `#CB333B`）；严守**并列平权同色律**与**去 HTML/SaaS** 克制扁平风格。**当挂载企业私包 `theme_pack` 时强制锁回企业母版外壳**，按 **`封面(cover) → 正文(main) → 封底(closing) → 备查(backup)`** 排页。英文稿（`brief.language: "en-US"`）切 `Arial`。

---

## 3. 四条硬底线（Hard 1–4）与执行相锁铁律

- **Hard 1（源实、反证与三档可复算）**：全量核数、禁 `L3` 独有未核数上屏、重大反证（`Coverage^-`）同屏披露，纯算术公式计入 `data_chrome_chars`。
- **Hard 2（原生主轨与 SVG 几何闸门）**：走 `page.blocks` 计算布局导出原生可编辑形状组；非标图形用 `ui.custom_svg` 并必过 `check-svg`（含缩放字号 ≥9pt、文字/图形 ViewBox 越界、容器破框与兄弟卡片碰撞检测）。
- **Hard 3（字号、合规与执行相锁铁律）**：`report-14pt` 正文 14pt、底线 ≥9pt、全量单行标题、`compliance_guardrails.forbidden_terms` 零命中；遵守**执行相锁铁律**——方案定稿即直奔 `schema → measure --compact → build`，`measure`/`build` **严禁传 `--full`**；增量 `revise` 必传 `doctor --prev-author`。
- **Hard 4（实机看图 + 三层隔离盲审）**：PowerPoint COM / LibreOffice 导出真实 PNG（含自动 4 列全览拼图）目检，再派干净上下文 `report-audit` 凭 `inspect-brief`（只含第 1 层 `objective_mandates`，严禁传《汇报方案.md》）与 PNG 独立盲审。

---

## 4. O(1) 零寻路 5 步快车道（禁 `ls`/`grep`/`sed` 翻读 `scripts/*.py` 或 `references/` 全目录）

> **执行效率硬规**：① 契约一律由 `bd_cli.py schema` 与 `report_engine.py schema <blocks>,brief` 一次取回，**禁翻读 `scripts/*.py` 或 `references/`**；② 无 PowerPoint/LibreOffice 的 Linux 容器直接 `deliver`（**不传 `--com`**），**禁排查字体或装渲染库**；③ 读完输入直奔 `bd_cli.py compile` → 批量 `schema` → Python 写 `author.json` → `measure --compact` → `deliver`。

```text
# 0. 盘清输入 + BD 编译（可选 mandate 登记活约束）
python -B "<HTR>/scripts/report_engine.py" inspect-inputs inputs/
python -B "<HTR>/scripts/bd_cli.py" compile --input bd-brief.json --storyline storyline.json --plan-md 汇报方案.md
python -B "<HTR>/scripts/bd_cli.py" mandate --file mandate.json --add-forbidden "词A,词B" --role-boundary "定位" --add-veto "禁忌" --add-mandate "比例要求"

# 1. 路由图示 → 批量取精确字段（含 brief 枚举）+ 自绘 SVG 预检
python -B "<HTR>/scripts/report_engine.py" route --intent "单页核心逻辑与关系"
python -B "<HTR>/scripts/report_engine.py" schema brief,ui.anchor_feature_grid,ui.equation_synthesis,ui.bipolar_watershed,ui.input_platform_output,ui.chat_dialogue,ui.cycle_loop,ui.paired_evidence_card
python -B "<HTR>/scripts/report_engine.py" check-svg --svg assets/custom.svg --slot-width 580 --slot-height 440 --card-radius 0

# 2. 紧凑测量（必加 --compact，禁 `--full`）→ 原子交付（等价 build --for-audience + doctor + export；本机有 PPT 时加 --com）
python -B "<HTR>/scripts/report_engine.py" measure --compact --input author.json
python -B "<HTR>/scripts/report_engine.py" deliver --input author.json --output built --pptx report.pptx --sources inputs/
```
> 其余动词：`discover --styles`、`discover --icons`、`draft --storyline`、`geojson-svg`、`audit`。长稿（≥10 页）分 3–4 段写页再合并。

**全量 66 弹性拓扑 + 核心积木/图表 O(1) 认知路由表（按需调 `route --intent` 精排）**：
| 认知意图 | 优先内置原生图示 / 图表 / 积木 |
|---|---|
| 定位/构成/总览 | **`ui.anchor_feature_grid`**（左锚点→2×2 特性）、**`ui.equation_synthesis`**（A+B→C 公式+1→N 分支）、`ui.digital_tree`、`ui.business_capability_map`、`ui.executive_dashboard` |
| 主干流/三段/泳道 | **`ui.input_platform_output`**（富规则/状态三栏管线）、`ui.chevron_flow`、`ui.step_sequence`、`ui.process_flow`、`ui.swimlane_flow`、`ui.sequence_diagram`、`ui.bpmn_gateway_flow`、`ui.porter_value_chain`、`ui.service_blueprint`、`ui.vsm_flow`、`ui.data_lineage_flow`、`ui.state_transition` |
| 历程/排期/路线图 | `ui.interval_timeline`（等距/比例轴）、`ui.gantt_roadmap`、`ui.workstream_roadmap`、`ui.milestone_wave`、`ui.kappa_flow_track`、`ui.status_track`、`ui.kanban_board`、`ui.maturity_ladder` |
| 实操对话/目录/复验 | **`ui.chat_dialogue`**（传 `mapping_panel` 自动连 ①..④ 虚线箭映射）、`ui.folder_anatomy`、`ui.two_phase_loop`、`ui.form_template` |
| 双刃剑/对比/分流 | **`ui.bipolar_watershed`**（左正例/右警示→双向分水岭→底目标）、`ui.pros_cons_balance`、`ui.fork_paths`、`ui.as_is_to_be`、`ui.bridge_gap`、`ui.triage_flow`、`ui.dimension_compare`、`ui.option_cards`、`ui.organic_split_focus`、`ui.convergent_funnel_arc` |
| 闭环/辐射/根因/拆解 | **`ui.cycle_loop`**（四阶段设 `variant: "executive_cards"` 四角高管飞轮）、`ui.causal_loop`、`ui.radial_focus_map`、`ui.hub_spoke`、`ui.fishbone_cause`、`ui.issue_tree`、`ui.tree_diagram`、`ui.decision_tree`、`ui.mind_map`、`ui.okr_cascade` |
| 架构/层级/矩阵/治理 | `ui.architecture_frame`、`ui.entity_topology`、`ui.org_chart`、`ui.spatial_zone_canvas`、`ui.house_pillars`（仅三层承重）、`ui.pyramid_tiers`、`ui.onion_layers`、`ui.funnel_flow`、`ui.venn_overlap`、`ui.quadrant_matrix`、`ui.value_matrix`、`ui.relationship_matrix`、`ui.raci_matrix`、`ui.swot_grid`、`ui.risk_heatmap`、`ui.governance_escalation`、`ui.small_multiples` |
| 定量图表与财务桥 | `chart.doughnut`/`treemap`、`ui.composition_bar`、`chart.lollipop`/`dot-plot`、`chart.area`/`column-line`、`chart.sankey`、`ui.budget_bridge` |
| 高管版面/图证/拍板 | **`ui.paired_evidence_card`**（多列默认 `context_top` 上文下图）、`ui.section_band`、`ui.structured_list_card`、`ui.evidence_table`、`ui.card_grid`、`ui.image_card`/`ui.image_gallery`、`ui.decision_ask`（仅决策会） |

**最小可编译 `author.json` 骨架（完整示例见 `assets/design-system/examples/gaze-guidance-deck.json`；`bd-brief.json` 骨架用 `bd_cli.py schema` 获取）**：
```json
{"schema_version":"0.1","project_id":"demo","revision":1,
 "brief":{"language":"zh-CN","report_type":"explain","discourse_profile":"zh_institutional","header_mode":"zh_nominal_topic","copy_profile":"executive_speech","audience":"管理层","palette_id":"classic","design_profile":"report-14pt","glossary":[{"canonical":"规范词","forbidden":["旧称1"]}],"compliance_guardrails":{"forbidden_terms":[],"boundary_rules":[],"audience_mandates":[]}},
 "sources":[{"id":"src-1","path":"inputs/data.csv","trust_tier":"L1"}],"facts":{},
 "pages":[
   {"id":"p0-cover","kind":"layout","intent":"cover","page_role":"cover","justify":"center","blocks":[{"id":"c1","block":"template_design","design":"design.cover/split","content":{"eyebrow":"专题汇报","hero_title":"主标题","topic":"副主题","author":"团队","date":"2026-12"}}]},
   {"id":"p1","kind":"layout","intent":"analysis","notes":"演讲备注...",
    "blocks":[{"id":"h1","block":"slide_header","kicker":"01","title":"完整业务判断主标题","takeaway":"关键依据与口径副标题"},
              {"id":"sp1","block":"split","ratios":[60,40],"gap":18,"align_heights":true,"items":[{"id":"l1","block":"ft_chart","chart":"chart.doughnut","title":"占比","data":[]},{"id":"r1","block":"evidence_table","columns":["项","值"],"rows":[["A","1"]]}]},
              {"id":"f1","block":"source_footer","text":"来源：原始台账名称与口径"}]}
 ]}
```
> 速查提示：备查页加 `"section":"backup","page_role":"backup"`；三页企业母版在正文与备查之间插封底（`page_role:"closing"`）；`split` 传 `align_heights:true` 自动拉平相邻 `image_card`/`custom_svg` 底边；`report-14pt` 默认全局直角 `cardRadius=0`；常规汇报保持 `"facts":{}`。

---

## 5. SSOT 资产全景与按需参考索引

- **资产**：**92 积木**（含 **66 弹性拓扑** + 3 高管版面原语 + `image_card`/`image_gallery` + 4 插画编排）、**25 模板**、**68 图表**、**24 皮肤**与 `ui.custom_svg`。
- **积木图谱**：[01 骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [02 预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [03 项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [04 架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [05 论证](assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [06 拓扑](assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [07 路线](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)。
- **图表图标**：[FT1 比较](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [FT2 分布](assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [FT3 流向](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png) · [11 图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。

| 专题 | 按需直达 |
|---|---|
| 规范、文体与句法 | [汇报通用规范](references/report-standard.md) · [五维句法](references/register-syntax-profiles.md) · [书面议论体](references/audience-copy.md) · [生成方法](references/reporting-method.md) |
| BD、咨询与选图 | [六维原理](references/bd-first-principles-axes.md) · [咨询五维](references/advisory-consulting-methodology.md) · [图示符号学](references/diagram-semiotics-and-weight.md) · [主次焦点](references/diagram-logic-and-focus.md) · [数据表示](references/ppt-data-display.md) · [积木手册](references/ppt-storybook.md) |
| 交接、审计与工程 | [PPT 交接](references/ppt-handoff.md) · [视觉审核](references/ppt-visual-review.md) · [委派契约](references/agent-delegation.md) · [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) · [原稿操作](references/ppt-native-ops.md) · [完整索引](references/topic-index.md) |
