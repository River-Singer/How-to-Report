---
name: how-to-report
description: 做 PPT、写工作汇报、制作汇报材料/汇报方案、项目评审或管理层决策演示时使用。以汇报人立场面向听众澄清主要矛盾、交付《汇报方案.md》，并按授权生成可在 PowerPoint 直接编辑的 PPTX；建议同装 report-audit 启用独立审计。
---

# How to Report

> **依赖声明**：完整独立审计（Hard 4）需同装 `report-audit`；单装时须声明未独立审计，禁作者自判通过。
> **架构原则**：本文件只放**第一性原理、正交方法论与最小执行骨架**；详细字段与领域知识按底部索引懒加载。

---

## 0. 第 0 步：材料可信度台账与前置对齐（动笔前必过）

1. **建立「材料可信度台账」（`Source Trust Registry` / `SourceLedger`：`L1 > L2 > L3 > L4`）**：
   - **`L1` 权威真源**：系统导出原始表（Excel/CSV）、财务/合同算表、正式签发制度；
   - **`L2` 人工定稿文档**：经业务方人工核校的现状或口径文档；
   - **`L3` 待复核弱源**：AI 转写纪要/妙记（ASR）、口头草稿——**凡 `L3` 独有且 `L1/L2` 不存在的关键数，严禁未经用户确认（`verified_by_user: true`）直接上屏或二次派生**（`doctor` 硬阻断）；
   - **`L4` 历史旧草稿/他用稿**：仅作参考，默认不继承其叙事框架或决策目标。
2. **明确本次汇报类型与主线（彻底废除泛决策化霸权）**：
   - 必须先归类为四类之一：**① 策略/进展说明型**（背景矛盾 → 策略机制 → 实测成效）、**② 方案研讨/预案备查型**、**③ 问题复盘诊断型**、**④ 审批拍板型**；
   - **并非所有汇报都要逼领导拍板**：仅当用户明示审批/要资源或属决策会时设决策页与 `ui.decision_ask` 四要件；说明或预案稿**严禁擅自捏造伪决策页**。
   - 面对混杂素材时，先呈递 1 轮极简前置对齐简报（目标类型、拟定逐页推进链、听众画像选填、弱源疑点），获确认后再出稿（若用户已完整指定则复核直入执行）。
3. **BD → 跨页论证图统一交接（`bd_cli.py` + `argument_graph.py`）**：
   - 复杂或模糊议题可用 `bd_cli.py init → check → to-storyline --plan-md 汇报方案.md` 一步校验四铁律与跨页追问闭合链（`raises_question` ↔ `answers_from_page_id` 及阻断级 `audience_objections` 映射），无缝生成可执行的 `storyline.json` 与 `《汇报方案.md》`；已有 `storyline.json` 可用 `argument_graph.py validate` 校验跨页逻辑无断裂后再入稿。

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
3. **标题优先权与 `copy_budget` 叙事/数据分账**：中文主片叙事正文 `narrative_chars ≤ 200` 字、`section: "backup"` ≤260 字（英文 95 / 125 词；图表刻度/纯数字与表格表头/数值格自动剥离计入 `data_chrome_chars`；原样单据 `ui.form_template` 记 `verbatim_exempt`）。超字按“去重复报数 → 删冗余修饰 → 降级次要块 → 下沉 Backup”压缩，**严禁砍残主副标题或生造缩略黑话**。

---

## 3. 四类载体分工、受控视线干预与双语自适应

选型前可跑 `report_engine.py route --intent "..." --used "..."` 并复核 `cross_modality_check`（若返回 `abstain: true`，直接按下方原理选型，不盲从 score=0 兜底）：

1. **文字说明与解释（结构化短句 / `ui.kpi_strip` + `ui.callout_banner`）** = 背景矛盾、策略设计原理、前提边界与名词人话翻译。引擎放行精炼 KPI+说明页；严禁在背景页硬造带“依据列”的核算表。
2. **图示模板（`ui.*` 59 弹性拓扑）** = 思路、逻辑、机制、路径与权责（流程、分流 `ui.triage_flow`、架构、状态跃迁、分级决策 `ui.decision_ask`）。**必过去框表测**：拆框改表/图/短句若更直观即选错拓扑；去 HTML/SaaS 嵌套碎框与满屏胶囊。
3. **数据图表（68 种 `ui.ft_chart` + `ui.budget_bridge` / `ui.composition_bar` / `ui.small_multiples`）** = 量化规律、增减归因、分布与流向：
   - 源→去向守恒流转优先 `chart.sankey`；增减推演用多步拆解 `chart.waterfall` / `ui.budget_bridge`（写人话动作标签，禁 3 柱黑箱伪桥）；重尾分布用 `chart.histogram`（`bin_edges`/`density_overlay`）或 `chart.column-line`（`show_line_values: true`）；
   - **IBCS 极性硬规**：成本/缺陷/耗时等“下降为优”指标必设 `favorable_direction: "lower"`，严禁降本误涂风险红。
4. **原生表格（`ui.evidence_table` / `ui.form_template`）** = 精确论据、逐项摊算、多维核对与原样审批单。守表格禁区：禁背景大数硬塞依据列、禁格内散文墙、禁平权表代拍板、**禁多周期剧变强压进多列 `A→B` 箭拼格或在数值列混填政策文字**。
5. **阅读重力、受控视线干预（Cognitive-Gaze IR）与原生曲线积木**：
   - 每页可声明 `gaze_pattern`（`mode`: `natural_gravity|kappa_flow|radial_focus|convergent_arc|spatial_metaphor`，`entry_anchor`: `top_left|center|left_edge|top_band`，`flow_backbone`: `z_scan|t_breakdown|s_curve|arc_sweep|radial_spokes|convergent_funnel|spatial_zones`）与 `deductive_hops`（`hop, block_id, role[claim|anchor|premise|mechanism|proof|outcome|boundary], label, raises_question, answers_hop`），确保上一跳抛出的问题被下一跳实证闭合；
   - 需打破死板矩形格子、提升高管视觉表现力时，优先调用原生可编辑 κ-Curve / 棱镜建筑积木（0 位图回退）：`ui.kappa_flow_track`（S/弧形阶段导流）、`ui.radial_focus_map`（支持 `orbital_burst` 营销棱镜放射与 `asymmetric_spotlight` 焦点放大；`ui.hub_spoke` 设 `variant="orbital_burst"` 可直切）、`ui.house_pillars`（`variant="prism_architectural"` 建筑切角屋顶+去嵌套框开放横线柱）、`ui.onion_layers`（平滑 S 曲线引线）、`ui.convergent_funnel_arc` 与 `ui.spatial_zone_canvas`。
6. **插画介入分级与先提案后插入闸门（`illustration_proposal`）**：
   - **营销 / 推广 / 宣传 / 活动 / 发布场景**：可主动选用概念插画（`ui.editorial_split` / `ui.annotated_illustration` / `ui.spot_card_grid`）、封面视觉（`ui.hero_backdrop`）与 `orbital_burst` 放射模板；
   - **高管汇报 / 评审 / 决策场景（严禁 AI 静默硬插插画）**：当某页信息密集、需要为听众摄取信息增加视觉缓冲或适度展现高级视觉表现力时，**必须先停下来向用户提案**（如：“我发现这个页面的信息量比较密集，需要加一些插画来为听众的信息摄取的过程增加些缓冲，我设计了几个样式，你看看，如果可以的话我们就放进去”），给出 2–3 套具象样式方案，获用户确认后再落页；财务核对表、原样审批单与锁定企业母版外壳严禁加插画。
7. **主次留白、皮肤体系与中英文自适应**：默认左上对齐（`justify="start"`），双块按 `60–70% : 30–40%` 非对称分栏；黑灰白为主色 + ≤15% 语义点缀（Classic 默认强调色 `#0077C8`）；无企业母版时可按行业风格合成 `brief.custom_skin` 或查 `discover --styles`（`finance_research` / `executive_minimal` / `industrial_engineering` / `client_keynote`）。**英文版（`brief.language: "en-US"`）不做 1:1 机械翻译**：右栏多条说明合并为单一开放叙述栏，为拉丁长标签留足横宽，自动切 `Arial` + `en-US`。

---

## 4. 四条硬底线（Hard 1–4）与增量修订守恒律

- **Hard 1｜全量取数、可信源与反证义务（`Coverage^-`）**：核主键总行数，严禁 `L3` 独有未核数上屏；会限制或翻转结论的重大风险/时间差必须在正文或同屏边界呈现，禁藏进页脚。
- **Hard 2｜`page.blocks` 原生主轨**：走计算布局导出 PowerPoint 原生可编辑形状组，禁手写裸 `layout` 文本墙。
- **Hard 3｜`report-14pt` 字号层级、富文本、正交与净距**：正文 **14pt**、`takeaway ≥ 14pt` 加粗、标注 **≥9pt**；支持 `runs` 局部高亮与 `paragraph_gap` 段前距；二维表/泳道严守同轴同质正交，胶囊距下文 ≥8px，0 截断溢出。
- **Hard 4｜实机看图 + 真盲读独立审计**：优先用宿主机 PowerPoint COM / LibreOffice 导出真实 PNG 目检；再派干净上下文 `report-audit` 盲读 PPTX（严禁附带作者《汇报方案.md》），校验阅读路径推导闭合（`scanpath_deduction`）、三哈希、`A3.headline_reviews`、`A5.carrier_challenges` 与 A8。
- **规则优先级与增量守恒**：**Hard > Locked > Preference > Reference**。增量修订（`revise`）必传 `doctor --prev-author <旧稿.json>`，严禁静默删旧已确认数字。

---

## 5. Tool-First 极简工作流与最小可构建骨架

```text
python -B "<HTR>/scripts/report_engine.py" ui-blocks <block_name>
python -B "<HTR>/scripts/report_engine.py" route --intent "本页论证意图" --used "已用积木"
python -B "<HTR>/scripts/report_engine.py" draft --init --output author.json   # 或直接写下方骨架
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx --render-pngs
python -B "<HTR>/scripts/report_engine.py" doctor --work-dir . --pptx report.pptx --sources inputs/ [--prev-author prev.json]
```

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
     "gaze_pattern": {"mode": "kappa_flow", "entry_anchor": "top_left", "flow_backbone": "s_curve"},
     "deductive_hops": [
       {"hop": 1, "block_id": "p1-hdr", "role": "claim", "label": "核心判断", "raises_question": "依据？"},
       {"hop": 2, "block_id": "p1-vis", "role": "proof", "label": "主视觉证据", "answers_hop": 1}
     ],
     "blocks": [
       {"id": "p1-hdr", "block": "slide_header", "kicker": "章节", "title": "完整业务判断主标题", "takeaway": "关键依据与口径副标题"},
       {"id": "p1-vis", "block": "<积木名，字段用 ui-blocks <name> 查>", "...": "..."},
       {"id": "p1-foot", "block": "source_footer", "text": "来源：原始台账名称与口径"}
     ]}
  ]
}
```
> **核心积木最小字段速查（直接写入 `author.json`，严禁翻读 `scripts/*.py` 源码浪费轮次）**：
> - `slide_header`: `{id, block:"slide_header", kicker, title, takeaway, takeaway_highlight?, takeaway_highlight_color?}`
> - `kpi_strip`: `{id, block:"kpi_strip", items:[{label, value, unit?, note?, icon?, highlight?, tone?}]}`（`note_runs` / `note_highlight` 支持局部高亮）
> - `callout_banner`: `{id, block:"callout_banner", label?, icon?, text, highlight? | highlights?:[...], tone?}`
> - `card_grid`: `{id, block:"card_grid", columns?, items:[{badge?, icon?, title, detail, highlight?, highlights?}]}`（`en-US` 自动限 3 列）
> - `ft_chart`: `{id, block:"ft_chart", asset:"chart.<id>", heading?, aspect_ratio?:2.0, data:{...}, options:{...}}`（仅对具体图查 1 次 `chart-assets chart.<id>`）
> - `budget_bridge`: `{id, block:"budget_bridge", heading, unit, favorable_direction:"lower"|"higher", steps:[{id,label,kind:"start"|"delta"|"total",value?}], comparison:{from,to}, takeaways?:[{label,text}]}`
> - `evidence_table`: `{id, block:"evidence_table", heading?, columns:[...], rows:[[...]], highlight_rows?:[idx], notes?:[{label,text}]}`
> - `split` / `stack`: `{id, block:"split", ratios:[60,40], items:[左块, 右块]}` · `source_footer`: `{id, block:"source_footer", text, right_text?}`
>
> **3 步高效闭环纪律**：第 1–2 轮读完输入材料即锁定结构并直接写 `author.json`（只对冷门积木查 1 次 `ui-blocks <name>`），随后立刻跑 `measure` → 修尽报错 → `build --for-audience --geometry-policy computed` → `doctor`。备查页加 `"section":"backup","page_role":"backup"`（1 页备查不加分隔页）；`brief.language:"en-US"` 自动切 `Arial` + 英文开放栅格，无需查代码验证；若声明 `facts` 则正文用 `{{fact:<id>}}` 并设 `brief.fact_binding_policy:"strict"`，否则保持 `"facts": {}`。

---

## 6. 资产全景、母版皮肤与按需索引

- **SSOT 资产**：**80 积木**含 **59 弹性拓扑**（含 `as_is_to_be` 5 变式、`decision_ask`、`triage_flow`、`form_template`、`card_grid`、`raci_matrix` 与 4 个 M1 κ-Curve/多边形视线引导积木）、4 原画插画编排、**25 模板**、**68 图表**、**24 皮肤**与 `ui.custom_svg`。
- **积木图谱**：[01 骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [02 预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [03 项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [04 架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [05 论证](assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [06 拓扑](assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [07 路线](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)。
- **图表图标**：[FT1 比较](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [FT2 分布](assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [FT3 流向](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png) · [11 图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。
- **母版与皮肤**：企业母版查 `templates` 绑定 `brief.theme_pack`（`Locked`）；无母版时按行业风格合成皮肤或查 `discover --styles`（`finance_research` / `executive_minimal` / `industrial_engineering` / `client_keynote`）。

| 当前难点 | 按需直达专题 |
|---|---|
| 通用规范、建设性五维句法与议论文写法 | [汇报通用规范](references/report-standard.md) · [语域句法画像](references/register-syntax-profiles.md) · [书面议论体](references/audience-copy.md) · [生成方法](references/reporting-method.md) |
| 焦点编排、思路桥接与图/表/示选型 | [思路→PPT 桥接](references/storyline-to-ppt-bridge.md) · [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [数据表示选择](references/ppt-data-display.md) · [积木手册](references/ppt-storybook.md) |
| PPT 交接、排版防坑与独立委派 | [PPT 交接](references/ppt-handoff.md) · [视觉审核与减页](references/ppt-visual-review.md) · [委派契约](references/agent-delegation.md) |
| 局部 SVG 插画、线稿矢量曲线与原生切面 | [局部 SVG 与程序化曲线管线](references/svg-asset-pipeline.md) · [DDG 原生切面与几何封面](references/ddg-mesh-and-native-facets.md)（线稿描摹直调 `report_engine.py trace-lineart`） |
| 多图视图、工作区、原稿编辑与总索引 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) · [原稿操作](references/ppt-native-ops.md) · [完整索引](references/topic-index.md) |
