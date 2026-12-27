---
name: how-to-report
description: 做 PPT、写工作汇报、制作汇报材料/汇报方案、项目评审或管理层决策演示时使用。新稿默认先激活内置业务发现（BD 六维正交原理 + bd_cli.py）理清目标、缺口与黑箱术语，再以汇报人立场交付《汇报方案.md》并生成 PowerPoint 原生可编辑 PPTX；建议同装 report-audit 启用独立审计。
---

# How to Report

> **依赖声明**：完整独立审计（Hard 4）需同装 `report-audit`；单装时须声明未独立审计，禁作者自判通过。
> **架构原则**：本文件只放**第一性原理、正交方法论与最小执行骨架**；详细字段与领域知识按底部索引懒加载。

---

## 0. 第 0 阶段：强制默认激活 BD 六维扫描与前置对齐（新稿动笔前必过）

> **为什么绝不允许跳过本阶段直接写 `author.json`？** 当用户丢来原始文件要求“做汇报/做 PPT”时，AI 直接跳进排版最易犯六类上游硬伤（场域越界、跳阶直奔价格/方案、只吃手头文件不拉缺口数据、把利益相关方报价当甲方规格、复读黑箱术语、倒灌调度员明细）。**凡从原始材料新起汇报（非增量修订、非纯翻译、无已确认 `storyline.json`），必须默认先跑内置 BD 引擎（`bd_cli.py`）闭合六维正交原理**（详见 [六维正交第一性原理](references/bd-first-principles-axes.md)），未经此门禁直接出稿会被 `doctor` 记 `DOC_BD_INTAKE_BYPASSED`：

1. **按六维正交轴完成材料扫描（取代零散行业补丁）**：
   - **$e_1$ 管辖权与对话场域**：锁清汇报类型（`explain` 进展说明 · `proposal` 预案研讨 · `diagnosis` 复盘诊断 · `decision` 审批拍板 · `governance` 宣贯 · `advisory` 咨询建言/转型政策蓝图）与三层决策层级（上位既定 Policy 不复议、本场 Focal 独占主线、下游 Deferred 执行/采购/研发实现只留 1 句交接或下沉 Backup；**并非所有汇报都要做决策——绝不给非拍板会强加伪决策页**）；
   - **咨询建言与行业资讯模式（`advisory` · 五维高维方法论，详见 [咨询建言五维方法论](references/advisory-consulting-methodology.md)）**：面向战略转型、行业研判、治理与激励机制建言时，严格遵循 **$a_1$ 宏观→中观独立同行（禁自引本企）→企业/专业/一般三级 HOW 级联 → 一线实证与闭环**、**$a_2$ 语域平实转译与制度连续性**、**$a_3$ 画面留视觉证据+单行四步工作流色带、繁琐步骤详述卸载至 `notes` 双通道分流**、**$a_4$ 一手实景/软件界面/官方架构图证优先（禁抽象 AI 假图充数）**、**$a_5$ 全稿服从 `tokens.shape.cardRadius` 几何统一与并列平权同色律（平权项要么全员同色，要么在显式多彩要求下各赋一色表平权，严禁无语义依据给少数 1–2 项单独加蓝边）**；显式区分 `internal_fact`（L1）与 `external_benchmark`（L2 必标机构与年份），`ui.house_pillars` 仅用于确具三层承重的 L3 架构主场；
   - **$e_2$ 争点序位与因果时序**：听众缺乏共享背景时，先闭合 *Fact/来路（$t_{-1}$）→ Definition/现时体量（$t_0$）→ Quality/不干预反事实后果（$t_{+1}^{\text{BAU}}$）*，再切入 *Policy/预算方案（$do(X)$）*；
   - **$e_3$ 推理桥梁与证据主动拉取**：从目标主张所需的 Toulmin Warrant 逆向求差 $\Delta E = E_{\text{req}} \setminus E_{\text{avail}}$，凡 $\text{VoI}>0$ 的关键缺失台账主动向用户索要，不拿局部便利文件硬撑主论点；
   - **$e_4$ 认识独立性与二维来源台账（Source Trust Registry：`L1>L2>L3>L4` × 利益独立性）**：未核 `L3`（AI 纪要/口述）严禁写入事实或派生；**利益冲突源**（如投标方报价人天、厂商宣传）只能作商业报价/单方主张，**严禁充当委托方独立需求规格或工作量基准**；`L4` 旧草稿不自动继承；
   - **$e_5$ 共同语境与知识梯度修复**：主动识别原始表里影响定义或价值判断的黑箱局部枚举/简称/政策拐点，向内反问用户定义、向外转译为听众平实语言；
   - **$e_6$ 最优相关性与颗粒度分层**：按受众层级最大化 $\frac{\text{认知效应}}{\text{加工成本}}$，主片只留改变判断的聚合结构，明细/推导沉 Backup，剔除执行级噪音。
2. **极简 1 轮前置对齐 + `bd_cli.py` 编译交接**：
   - 若存在高杠杆缺口、黑箱术语、未核 `L3` 或目标歧义，先向用户呈递 **1 轮极简前置对齐简报**（推断汇报目标与类型 + 拟定逐页叙事主线 + **≤3 个带 `decision_flip` 的关键提问** + 可选听众画像），获确认后落盘 `bd-brief.json`；
   - 运行 `bd_cli.py check → to-storyline --plan-md 汇报方案.md` 一步校验四铁律与跨页追问闭合链（`raises_question` ↔ `answers_from_page_id` 及 `audience_objections`），生成可执行 `storyline.json` 与 `《汇报方案.md》` 再进入制图。仅当用户明确给定锁死逐页大纲、纯翻译或增量 `revise` 时，可在 `brief.bd_bypass_reason` 显式声明理由跳过。

---

## 1. 第一性原则与五维建设性句法（主谓宾定状补方法论）

汇报的唯一本质是：**汇报人站在职责立场上，在有限时间内把听众形成认知、理解做法或作出判断所需的因果、变化、取舍与边界无损传递到听众大脑。**

- **目的支配手段（反古德哈特异化）**：字数限制、隐性第一人称、模板与色阶都是降低认知负荷的手段；任何手段若反过来砍残标题、造出未解释黑话或硬凑无意义核算表，即属本末倒置。
- **建设性五维句法画像（替代反例清单堆砌，详见 [register-syntax-profiles.md](references/register-syntax-profiles.md) 与 [report-standard.md](references/report-standard.md)）**：
  1. **施事显隐（主语）**：隐性第一人称（立场在场、不写“我/我们/请您/您看”），分析/进展页由**事项或数据作主语**，拍板/复盘落责处写明**具体责任方**，政工/正式纪要可用集体或零主语；
  2. **动名比与结果补语（谓语+补语）**：用**实义动词 + 量化结果补语**（`降至 195 万 / 净省 762 万 / 低 8pp`），消灭“开展…优化工作 / 进行…分析处理”等轻动词名词化空壳；
  3. **修饰功能区分（定语+状语）**：只保留**限定范围定语**与**时间/口径/条件状语**（`按 0.048 元/点口径`、`10 月 1 日起`），剔除零信息量评价定语（`高质量/显著地/有序地`）与空壳套话（赋能/闭环/抓手）；
  4. **句间衔接（意合 vs 形合）**：中文用话题链**意合**推进，英文用显式因果连词（`driven by / offset by`）**形合**衔接；
  5. **句长突发度（节奏）**：短句定论（12–22 字标题）与前提边界长句（25–45 字说明）交错，打破等长排比。
- **真议论文内功**：按“论点—论据—论证（前提与边界）—下一步安排（匹配目标的收口）”组织；**反方质疑与拆驳留在《汇报方案.md》与演讲备注中，不硬印在正式 PPT 画面上**。

---

## 2. 标题的概括能力、陈述能力与绝对优先权

每页页眉（`slide_header`）必须同时通过两项检验：
1. **概括能力（Synthesis）**：提炼本页核心业务判断（回答“所以呢”），不贴章节标签，不复读下方单个 KPI；
2. **陈述能力（Declarative Clarity）**：写自然完整的书面陈述句，严禁看板字段腔（`人均月配 227 点`）或电报残句（`88.5% 落默认`）；
3. **标题优先权与 `copy_budget` 叙事/数据分账**：中文主片叙事正文 `narrative_chars ≤ 200` 字、`section: "backup"` ≤260 字（英文 95 / 125 词；图表刻度/纯数字、表格表头/数值格与纯算术公式自动剥离计入 `data_chrome_chars`；原样单据 `ui.form_template` 记 `verbatim_exempt`）。超字按“去重复报数 → 删冗余修饰 → 降级次要块 → 下沉 Backup”压缩，**严禁砍残主副标题或生造缩略黑话**。

---

## 3. 四类载体分工、受控视线干预与双语自适应

选型前可跑 `report_engine.py route --intent "..." --used "..."` 并复核 `cross_modality_check`（若返回 `abstain: true`，直接按下方原理选型，不盲从 score=0 兜底）：

1. **文字说明与解释（结构化短句 / `ui.kpi_strip` + `ui.callout_banner`）** = 背景矛盾、策略设计原理、前提边界与名词人话翻译。引擎放行精炼 KPI+说明页；严禁在背景页硬造带“依据列”的核算表。
2. **图示模板（`ui.*` 60 弹性拓扑）与五维符号学防笨重律（详见 [图示符号学与视觉重量规范](references/diagram-semiotics-and-weight.md)）** = 思路、逻辑、机制、路径与权责。选图必须同时满足 **拓扑匹配（$v_1$）· 抽象层级适配（$v_2$）· 结构墨重预算（$v_3$）· Larkin–Simon 感知增益（$v_4$）· 符号单义（$v_5$）**：
   - **严禁杀鸡用牛刀（隐喻过重）**：`ui.house_pillars`（战略屋房型图）、`ui.architecture_frame`、`ui.porter_value_chain` 属 **L3 重建筑轨（Heavy）**，**仅用于确具三层垂直承重依赖的战略/产品架构蓝图**；常规运维职责清单、交付范围明细严禁强套房型图，须降级为高数据墨水比的 **`ui.evidence_table`**、无假屋顶的 **`ui.business_capability_map`** 或轻透 **`ui.card_grid`**；
   - **防套盒肥胖律**：单页最多 **1 个 Heavy 块**且严禁在其上方再叠盒状条带；凡“顶部历时演进 + 底部正文”结构，顶部推进条必用 **Light 轻透线段+圆点 `ui.interval_timeline`**（`spacing="equal"`），禁手绘圆角大盒压顶；去 HTML/SaaS 嵌套碎框与满屏胶囊。
3. **数据图表（68 种 `ui.ft_chart` + `ui.budget_bridge` / `ui.composition_bar` / `ui.small_multiples`）与反柱图路径依赖**：
   - **按 7 类认知意图精准选图（严禁万物皆柱状图）**：
     - **占比/构成（Part-to-Whole）**：`chart.doughnut`（环形图，同义别名 `chart.donut`）、`chart.pie`、`chart.treemap`、`chart.gridplot`（`waffle`）。**多类别（>6 项）硬规**：取 **Top 6 类目 + 中性灰 `Others`**（禁涂红），且 `Others` 标签/图例**加括号举 2–3 个代表子项**（如 `Others (63 depts, e.g. PFA3P, PFSA2, MEB)`）；
     - **稀疏对比/比价（Sparse Magnitude）**：`chart.lollipop`（3–8 项极简比价）、`chart.dot-plot`（`dumbbell`）、`chart.bar`/`chart.column`（全稿主片普通柱/条图占比建议 ≤60%）；
     - **时段/趋势/双指标（Time & Dual）**：`chart.area`、`chart.line`、`chart.column-line`（`show_line_values: true`）、`chart.histogram`、`chart.xy-heatmap`（`heatmap`）；
     - **守恒流转（Flow）**：`chart.sankey`；**多步增减归因（Bridge）**：`chart.waterfall` / `ui.budget_bridge`（写人话动作标签，禁 3 柱黑箱伪桥）；
   - **受众颗粒度门禁（反分析自嗨）**：落图前必问“这是决策听众所需的汇总粒度，还是底层执行/调度流水明细（如分小时打卡）？”——底层流水细节压成 1 句核心论据，不喧宾夺主占满主图；
   - **IBCS 极性硬规**：成本/缺陷/耗时等“下降为优”指标必设 `favorable_direction: "lower"`，严禁降本误涂风险红。
4. **原生表格（`ui.evidence_table` / `ui.form_template`）** = 精确论据、逐项摊算、多维核对与原样审批单。守表格禁区：禁背景大数硬塞依据列、禁格内散文墙、禁平权表代拍板、**禁多周期剧变强压进多列 `A→B` 箭拼格或在数值列混填政策文字**。
5. **阅读重力、受控视线干预（Cognitive-Gaze IR）与原生曲线积木**：
   - 每页可声明 `gaze_pattern`（`mode`: `natural_gravity|kappa_flow|radial_focus|convergent_arc|spatial_metaphor`，`entry_anchor`: `top_left|center|left_edge|top_band`，`flow_backbone`: `z_scan|t_breakdown|s_curve|arc_sweep|radial_spokes|convergent_funnel|spatial_zones`）与 `deductive_hops`（`hop, block_id, role[claim|anchor|premise|mechanism|proof|outcome|boundary], label, raises_question, answers_hop`），确保上一跳抛出的问题被下一跳实证闭合；
   - 需打破死板矩形格子、提升高管视觉表现力时，优先调用原生可编辑 κ-Curve / 弹性拓扑积木（0 位图回退）：`ui.kappa_flow_track`（S/弧形阶段导流）、`ui.radial_focus_map`（支持 `orbital_burst` 营销放射与 `asymmetric_spotlight` 焦点放大；`ui.hub_spoke` 设 `variant="orbital_burst"` 可直切）、`ui.digital_tree`（非对称曲线弧枝与数字树根能力全景树）、`ui.house_pillars`（标准高管战略屋）、`ui.onion_layers`（平滑 S 曲线引线）、`ui.convergent_funnel_arc` 与 `ui.spatial_zone_canvas`。
6. **插画介入分级与先提案后插入闸门（`illustration_proposal`）**：
   - **营销 / 推广 / 宣传 / 活动 / 发布场景**：可主动选用概念插画（`ui.editorial_split` / `ui.annotated_illustration` / `ui.spot_card_grid`）、封面视觉（`ui.hero_backdrop`）与 `orbital_burst` 放射模板；
   - **高管汇报 / 评审 / 决策场景（严禁 AI 静默硬插插画）**：当某页信息密集、需要为听众摄取信息增加视觉缓冲或适度展现高级视觉表现力时，**必须先停下来向用户提案**（如：“我发现这个页面的信息量比较密集，需要加一些插画来为听众的信息摄取的过程增加些缓冲，我设计了几个样式，你看看，如果可以的话我们就放进去”），给出 2–3 套具象样式方案，获用户确认后再落页；财务核对表、原样审批单与锁定企业母版外壳严禁加插画。
7. **主次留白、并列平权同色律、皮肤体系与中英文自适应**：默认左上对齐（`justify="start"`），双块按 `60–70% : 30–40%` 非对称分栏；黑灰白为主色 + ≤15% 语义点缀（Classic 默认强调色 `#0077C8`）；**并列平权同色律**：无推荐/风险差异的并列多项要么全员统一同色，要么在设计明确要求“多彩”时按分类各赋一色以表平权，严禁无依据给其中 1–2 项单独加高亮边；无企业母版时可按行业风格合成 `brief.custom_skin` 或查 `discover --styles`（`finance_research` / `executive_minimal` / `industrial_engineering` / `client_keynote`）。**英文版（`brief.language: "en-US"`）不做 1:1 机械翻译**：右栏多条说明合并为单一开放叙述栏，为拉丁长标签留足横宽，自动切 `Arial` + `en-US`。

---

## 4. 四条硬底线（Hard 1–4）与增量修订守恒律

- **Hard 1｜全量取数、可信源、三档可复算与反证义务（`Coverage^-`）**：核主键总行数，严禁 `L3` 独有未核数上屏；会限制或翻转结论的重大风险/时间差必须在正文或同屏边界呈现，禁藏进页脚。**结论数字按三档条件披露（绝不污染主片）**：原表直读仅标来源；一步除法（`A ÷ B`）放页脚括号、禁主片硬造依据列核算表；凡含**多步派生、含抵减净额或跨单位折算**（如量×价差净省、金额折点数），主片/预案总览保持纯视觉讲判断，自动在末尾附 **`Backup · 测算依据`** 页（正交纯数表 + 换算式；紧凑原表 `≤15` 行可附原表对照）。
- **Hard 2｜`page.blocks` 原生主轨**：走计算布局导出 PowerPoint 原生可编辑形状组，禁手写裸 `layout` 文本墙。
- **Hard 3｜`report-14pt` 字号层级、富文本、正交与净距**：正文 **14pt**、`takeaway ≥ 14pt` 加粗、标注 **≥9pt**；支持 `runs` 局部高亮与 `paragraph_gap` 段前距；二维表/泳道严守同轴同质正交，胶囊距下文 ≥8px，0 截断溢出。
- **Hard 4｜实机看图 + 真盲读独立审计**：优先用宿主机 PowerPoint COM / LibreOffice 导出真实 PNG 目检；再派干净上下文 `report-audit` 盲读 PPTX（严禁附带作者《汇报方案.md》），校验阅读路径推导闭合（`scanpath_deduction`）、三哈希、`A3.headline_reviews`、`A5.carrier_challenges` 与 A8。
- **规则优先级与增量守恒**：**Hard > Locked > Preference > Reference**。增量修订（`revise`）必传 `doctor --prev-author <旧稿.json>`，严禁静默删旧已确认数字。

---

## 5. Tool-First 覆盖索引工作流（O(1) 零翻源码闭环）

> **执行相锁铁律（防“代码慢查询”、防跳过 BD 与零寻路 5 步快车道）**：
> 1. **阶段 0｜1 次盘源 + 1 次 BD 编译**：先跑 `report_engine.py inspect-inputs inputs/` 一次读清全部表头/汇总/GeoJSON 边界与黑箱枚举候选，按下方内联骨架直写 `bd-brief.json`，**一步调用 `bd_cli.py compile`** 完成四铁律校验 + `storyline.json` + `汇报方案.md`（禁 `bd_cli.py --help` / `init` / 反复读回）；
> 2. **阶段 1｜1 次紧凑 `schema` + Pre-Build SVG 校验**：按五维符号学从 7 家族索引挑多元图表与骨架，用 **1 次 `schema`** 拿齐全部字段（≥4 项自动紧凑单行 JSON `<6 KB` 绝不截断）；若绘制自绘 `ui.custom_svg`，落盘后先跑 **`report_engine.py check-svg --svg <file> --slot-width 580 --slot-height 440`** 一次校验缩放字号 `required_min_svg_font_px`、边界裁剪与文字重叠（**严禁手写 matplotlib/PIL/base64 脚本盲检 SVG**）；
> 3. **阶段 2｜长稿分片拼装 + `measure --compact` 闭式自愈 → 原子 `build --overwrite --doctor`**：页数 ≥10 页的长篇汇报（如管理咨询研报），分 3–4 段写出各章节页面（每段 4–6 页，如 `pages_p1..p4.json` 或分段脚本）再合并为 `author.json`，避免单次输出超 40 KB 触发网关断流或截断；所有表/图/SVG 报错均返回精确逆向数字预算（`required_min_svg_font_px` / `shift_svg_px` / `suggested column_weights` / `max_chars` / `child_heights_px`），1 轮修齐后一步执行 `build --overwrite --doctor`。

```text
# 0. O(1) 一次盘清 inputs/ + 原子完成 BD 校验与方案编译（严禁翻读 scripts/*.py 或 --help）
python -B "<HTR>/scripts/report_engine.py" inspect-inputs inputs/
python -B "<HTR>/scripts/bd_cli.py" compile --input bd-brief.json --storyline storyline.json --plan-md 汇报方案.md
# 1. O(1) 批量取多图/多积木精确字段（全量 option_keys，紧凑无截断）+ 地图/SVG 一步生成与预检
python -B "<HTR>/scripts/report_engine.py" schema chart.doughnut,chart.lollipop,ui.interval_timeline,ui.evidence_table
python -B "<HTR>/scripts/report_engine.py" geojson-svg --geojson inputs/map.geojson --points points.json --output assets/map.svg   # 有地理边界时一步出合规矢量地图
python -B "<HTR>/scripts/report_engine.py" check-svg --svg assets/map.svg --slot-width 580 --slot-height 440
# 2. 极速紧凑测量 → 原子编译+体检（可选 `draft --storyline` 生成初稿；`measure` 必加 --compact，严禁传 `--full`）
python -B "<HTR>/scripts/report_engine.py" measure --compact --input author.json
python -B "<HTR>/scripts/report_engine.py" build --overwrite --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx --doctor --sources inputs/
```

**最小可校验 `bd-brief.json` 速写骨架（直写无需 `init`/`--help`，`report_type`: `decision|explain|proposal|diagnosis|governance|advisory`；英文稿设 `"language":"en-US"`）**：
```json
{"schema":"htr.bd-brief.v1","project_id":"slug","language":"zh-CN","mode":"report","report_type":"decision","topic":"议题","audience":"受众","objective":"汇报目标","economic_track":"none",
 "sources":[{"id":"src-1","path":"inputs/a.xlsx","source_kind":"internal_fact","trust_tier":"L1","verified_by_user":true,"note":"来源与独立性"}],
 "core_contradiction":{"situation":"基线来路","complication":"已发冲突","tension":"不能维持现状的原因"},
 "known_facts":[{"id":"F1","statement":"带口径/周期的已核事实(禁未核L3)","source_id":"src-1","trust_tier":"L1"}],
 "contextual_deltas":[],"stakeholder_conflicts":[],"open_forks":[],"questions_for_user":[],
 "audience_objections":[{"id":"Q1","question":"关键追问","severity":"blocking","answered_by_page_id":"p2"}],
 "proposed_pages":[{"id":"p1","role":"summary","section":"main","title":"主标题","claim":"核心判断","evidence_summary":"F1","raises_question":"引出下页","visual_hint":"chart.doughnut","source":"src-1"},
   {"id":"p2","role":"decision","section":"main","title":"主标题","claim":"核心判断","evidence_summary":"依据","answers_from_page_id":"p1","answers_objection_ids":["Q1"],"visual_hint":"ui.decision_ask","source":"src-1"}]}
```

**最小可编译 `author.json` 速写骨架（含封面 + `split`/`stack` + `geojson-svg --points`；先写 `bd-brief.json` 再跑 `bd_cli.py compile`，严禁翻读 `scripts/*.py` 或 `references/` 猜字段）**：
```json
{"schema_version":"0.1","project_id":"slug","revision":1,"brief":{"language":"zh-CN","report_type":"decision","audience":"管理层","palette_id":"classic","design_profile":"report-14pt"},"sources":[],"facts":{},
 "pages":[
   {"id":"p0-cover","kind":"layout","intent":"cover","page_role":"cover","justify":"center","blocks":[{"id":"cov","block":"template_design","design":"design.cover/split","content":{"eyebrow":"专题汇报","hero_title":"主标题","topic":"副主题","author":"团队","date":"2026-12"}}]},
   {"id":"p1","kind":"layout","intent":"summary","blocks":[{"id":"p1-h","block":"slide_header","kicker":"01","title":"结论主标题","takeaway":"判断副标题"},{"id":"p1-sp","block":"split","ratios":[1.2,1],"items":[{"id":"p1-l","block":"ft_chart","chart":"chart.doughnut","title":"图题","data":[...]},{"id":"p1-r","block":"evidence_table","columns":["项","值"],"rows":[["A","1"]]}]},{"id":"p1-f","block":"source_footer","text":"来源：..."}]}
 ]}
```
> `geojson-svg --points pts.json` 点集格式：`[{"lon":121.20,"lat":31.29,"value":92115,"label":"Hub (92k)","emphasis":true}]`（离线环境用本地 GeoJSON 区县中心推算，禁调外网地理编码 API）；亦可用 `report_engine.py schema author,cover,split,stack,geojson-svg` 随时查结构。

**7 大认知意图 → 多元积木/图表 O(1) 路由索引（含层级与墨重标注）**：
| 认知意图 | 优先图表 / 拓扑（避开千篇一律柱图与重型隐喻错配） |
|---|---|
| 占比/构成（Part-to-Whole） | `chart.doughnut`（Top 6 + 举例式中性灰 `Others`）、`chart.treemap`、`chart.gridplot`、`ui.composition_bar` |
| 历史脉络/生命周期（Light 首选） | **`ui.interval_timeline`**（线段+圆点，`spacing="equal"`）、`ui.status_track`、`ui.kappa_flow_track` |
| 清单/职责明细 vs 架构蓝图 | **L1 清单/范围明细**：`ui.evidence_table`、`ui.card_grid`、`ui.business_capability_map`（无假屋顶）；**仅 L3 三层承重战略/产品架构**：`ui.house_pillars`、`ui.architecture_frame` |
| 稀疏比价/排名对比 | `chart.lollipop`、`chart.dot-plot`、`chart.bar` / `chart.column`（全稿主片柱图占比 ≤60%） |
| 趋势/双指标/分布 | `chart.area`、`chart.column-line`、`chart.histogram`、`chart.xy-heatmap` |
| 守恒流转 / 增减拆解 | `chart.sankey`、`chart.waterfall`、`ui.budget_bridge` |
| 审批拍板 / 路径交接 | `ui.decision_ask`（原生中/英，仅决策会用）、`ui.triage_flow`、`ui.step_sequence`、`ui.fork_paths` |

**最小可构建 `author.json` 骨架（完整示例见 `assets/design-system/examples/gaze-guidance-deck.json`）**：
```json
{
  "schema_version": "0.1", "project_id": "demo", "revision": 1,
  "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
  "sources": [{"id": "src-1", "path": "inputs/data.csv", "trust_tier": "L1"}], "facts": {},
  "pages": [
    {"id": "p0-cover", "kind": "layout", "intent": "cover", "page_role": "cover", "justify": "center",
     "blocks": [{"id": "c1", "block": "template_design", "design": "design.cover/split",
                 "content": {"eyebrow": "主题", "hero_title": "主标题", "topic": "副主题", "author": "部门", "date": "2026-12"}}]},
    {"id": "p1-main", "kind": "layout", "intent": "analysis",
     "gaze_pattern": {"mode": "natural_gravity", "entry_anchor": "top_left", "flow_backbone": "t_breakdown"},
     "deductive_hops": [
       {"hop": 1, "block_id": "p1-hdr", "role": "claim", "label": "核心判断", "raises_question": "依据？"},
       {"hop": 2, "block_id": "p1-vis", "role": "proof", "label": "主视觉证据", "answers_hop": 1}
     ],
     "blocks": [
       {"id": "p1-hdr", "block": "slide_header", "kicker": "章节", "title": "完整业务判断主标题", "takeaway": "关键依据与口径副标题"},
       {"id": "p1-vis", "block": "<多元积木或ft_chart>", "...": "..."},
       {"id": "p1-foot", "block": "source_footer", "text": "来源：原始台账名称与口径"}
     ]}
  ]
}
```
> **基础骨架最小字段速查（其他多元图表/拓扑统一用 1 次 `schema` 批量获取，严禁翻读 `scripts/*.py`）**：
> - `slide_header`: `{id, block:"slide_header", kicker, title, takeaway, takeaway_highlight?, takeaway_highlight_color?}`
> - `kpi_strip`: `{id, block:"kpi_strip", card_style?:"top_accent_white"|"minimal_outline", items:[{label, value, unit?, delta?, note?, icon?, highlight?, tone?}]}`
> - `callout_banner`: `{id, block:"callout_banner", label?, icon?, text | runs:[{text, weight?:700, color?}], paragraph_gap?, highlight?, accent_color?}`
> - `evidence_table`: `{id, block:"evidence_table", heading?, columns:[...], column_weights?:[...], column_alignments?:["left","right",...], banded?:true, rows:[[...]]}`
> - `image_card` / `image_gallery`（嵌入真实摄影/软件实机界面/官方架构图/Logo `.jpg`/`.png` 一等积木）：`{id, block:"image_card", path:"inputs/assets/ui.png", height?:220, fit?:"contain"|"cover", caption?:"..."}` · `{id, block:"image_gallery", height?:110, fit?:"cover", items:[{path:"...", caption:"..."}]}`
> - `split` / `stack`: `{id, block:"split", ratios:[60,40], gap?:20, items:[左块, 右块]}` · `source_footer`: `{id, block:"source_footer", text, right_text?}` · **`page.notes` 与全局直角**：在每页对象顶层写 `"notes": "演讲备注..."` 即自动写入 PPT 备注栏；`brief.design_profile: "report-14pt"` 默认已全局锁定 `tokens.shape.cardRadius = 0`（无需另设 `tokens` 字段）。
> - `gaze_pattern` 合法配对速查：`natural_gravity→z_scan|t_breakdown` · `kappa_flow→s_curve|arc_sweep` · `radial_focus→radial_spokes` · `convergent_arc→convergent_funnel` · `spatial_metaphor→spatial_zones`。
> - 备查页加 `"section":"backup","page_role":"backup"`；**启用三页企业母版时必须按 `封面(cover) → 正文(main) → 封底(closing) → 备查(backup)` 排页**（封底插在正文与备查之间：`{"id":"p-closing","kind":"layout","intent":"section","page_role":"closing","section":"main","justify":"end","padding":[50,26,50,56],"blocks":[{"id":"closing-ft","block":"source_footer","text":" "}]}`）；`brief.language:"en-US"` 自动切 `Arial` + 英文原生组件；**常规汇报直接保持 `"facts": {}`（无需 `fact_binding_policy`）**，仅多页自动联动公式才用 `facts` + `{{fact:<id>}}`。

---

## 6. 资产全景、母版皮肤与按需索引

- **SSOT 资产**：**83 积木**含 **60 弹性拓扑**（含 `as_is_to_be` 5 变式、`decision_ask`、`triage_flow`、`form_template`、`card_grid`、`raci_matrix` 与 5 个 M1 曲线/多边形/数字树视线引导积木）、**2 真实图证媒体积木（`ui.image_card` / `ui.image_gallery`）**、4 原画插画编排、**25 模板**、**68 图表**、**24 皮肤**与 `ui.custom_svg`。
- **积木图谱**：[01 骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [02 预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [03 项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [04 架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [05 论证](assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [06 拓扑](assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [07 路线](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)。
- **图表图标**：[FT1 比较](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [FT2 分布](assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [FT3 流向](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png) · [11 图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。
- **母版与皮肤**：企业母版查 `templates` 绑定 `brief.theme_pack`（`Locked`）；无母版时按行业风格合成皮肤或查 `discover --styles`（`finance_research` / `executive_minimal` / `industrial_engineering` / `client_keynote`）。

| 当前难点 | 按需直达专题 |
|---|---|
| 通用规范、建设性五维句法与议论文写法 | [汇报通用规范](references/report-standard.md) · [语域句法画像](references/register-syntax-profiles.md) · [书面议论体](references/audience-copy.md) · [生成方法](references/reporting-method.md) |
| 焦点编排、思路桥接与图/表/示选型 | [六维业务发现原理](references/bd-first-principles-axes.md) · [咨询建言五维方法论](references/advisory-consulting-methodology.md) · [图示符号学与重量规范](references/diagram-semiotics-and-weight.md) · [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [思路→PPT 桥接](references/storyline-to-ppt-bridge.md) · [数据表示选择](references/ppt-data-display.md) · [积木手册](references/ppt-storybook.md) |
| PPT 交接、排版防坑与独立委派 | [PPT 交接](references/ppt-handoff.md) · [视觉审核与减页](references/ppt-visual-review.md) · [委派契约](references/agent-delegation.md) |
| 局部 SVG 插画、线稿矢量曲线与原生切面 | [局部 SVG 与程序化曲线管线](references/svg-asset-pipeline.md) · [DDG 原生切面与几何封面](references/ddg-mesh-and-native-facets.md)（线稿描摹直调 `report_engine.py trace-lineart`） |
| 多图视图、工作区、原稿编辑与总索引 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) · [原稿操作](references/ppt-native-ops.md) · [完整索引](references/topic-index.md) |
