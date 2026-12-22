---
name: how-to-report
description: 做 PPT、写工作汇报、制作汇报材料/汇报方案、项目评审或管理层决策演示时使用。以汇报人立场面向听众澄清主要矛盾、交付《汇报方案.md》，并按授权生成可在 PowerPoint 直接编辑的 PPTX；建议同装 report-audit 启用独立审计。
---

# How to Report

> **依赖声明**：完整独立审计（Hard 4）需同时安装 `report-audit`。单装本包时须明确说明独立审计未执行，严禁作者自判通过。
> **阅读结构说明**：本文件为首屏工作宪法（不压缩核心原则、不靠缩写让 AI 猜）；积木 JSON 字段契约、68 种图表 API 细节与 169 篇领域知识留存 `references/` 与 `knowledge/`，遇对应难点时按底部索引精准读取。

---

## 0. 第 0 步：前置对齐简报与材料可信度分级（动笔写方案与做 PPT 前必过）

面对原始素材目录（尤其是混放了数据表、会议纪要、历史旧稿或用户未展开故事线时），**严禁直接蒙头生成完整《汇报方案.md》和 PPT**。先完成两件高价值前置动作（1 轮快速对齐，不问琐碎细节）：

1. **后台建立「材料可信度台账」（`Source Trust Registry`）**，防止脏源与旧稿污染全篇：
   - **`L1` 权威真源**：系统导出原始表（Excel/CSV）、财务/合同算表、正式签发制度；
   - **`L2` 人工定稿文档**：经业务方人工核校的现状文档或口径说明；
   - **`L3` 待复核弱源**：AI 自动转写会议纪要（如带“AI 生成可能不准确”提示的妙记/ASR）、口头草稿——**凡 `L3` 独有且在 `L1` 中不存在的关键基数，严禁未经用户确认直接上屏，更严禁据此二次派生新指标**；
   - **`L4` 历史旧草稿/他用报告**：往期或其他视角生成的 PPT——只作参考，**默认不继承其叙事框架、告警口径或决策目标**。
2. **向用户呈递「前置对齐简报」并获确认**（附默认推演，若用户已完整指定目标与故事线则简明复核后直入执行）：
   - **AI 整理出的本次汇报目标与类型**：明确属于以下哪一类——**① 策略/进展说明型**（讲清背景矛盾、怎么做的、为什么这么设计、效果如何）、**② 方案研讨/预案备查型**（呈现前瞻测算与备选思路）、**③ 问题复盘诊断型**、**④ 审批拍板型**；
   - **拟采用的逐页叙事逻辑草图**：用人话列出拟定的 3–6 页推进链（每页回答什么、页间如何衔接，Backup 放什么），先让用户确认“是不是这个思路”；
   - **听众画像补充询问（选填）**：若用户知晓，请告知核心听众的性格偏好、最关心什么、或最反感哪类表达（不知晓则按通用高管标准推进）；
   - **材料冲突/弱源提醒**：列出后台标出的 `L3` 弱源疑点（例如语音转写与原表口径冲突）或隐含时间节点（如正式合同生效日 vs 试用期）。

---

## 1. 第一性原则与汇报人站位（一切工作的最高准绳）

汇报材料不是“凑够格式红线的合规文件”，也不是“塞进 200 字框的数据库摘要”。其唯一本质是：**汇报人站在自身职责立场上，在有限时间内，把听众为了形成准确认知、理解做法或作出判断所必须看懂的因果、变化、取舍与边界，无损且直觉地传递到听众大脑。**

- **目的支配手段（反古德哈特异化）**：字数限制、隐性第一人称、积木模板、色阶规则全都是**降低听众认知负荷的手段**。任何手段一旦反过来损伤听众理解（例如为省 7 个字砍残标题、生造听众听不懂的黑话词“转档/减席/涨价”、为躲“文本墙”在背景页硬造带“依据列”的核算表、为去“我/您”把人话写成字段名），就是本末倒置，必须回退重做。
- **彻底废除泛决策化霸权**：**并非所有汇报都要“逼领导拍板”**。只有用户明确提出“需要领导拍板/审批/要资源”或会议议程本身是决策会时，才设立决策请求页并启用 `ui.decision_ask` 四要件；纯策略说明、进展同步或前瞻预案研讨类汇报，**严禁擅自捏造“某日前拍板”的伪决策页干扰主线**。
- **隐性第一人称 = 立场在场，“我”字隐去**：一切交付材料（《汇报方案.md》、PPT 页面、演讲备注、书面小结）遵守[汇报材料通用规范](references/report-standard.md)十条与[书面议论体指南](references/audience-copy.md)。立场始终是**汇报方替听众把业务判断讲明白**，只是通篇不写“我/我们/本人”及“请您/您看/各位领导”，也不写空壳套话（赋能/闭环/抓手）；高管版把“期望/P90/分位数”转写为直觉业务表述（如“平均/前 10% 高耗用户”）。只有用户明确要求汇报辅导时，才讲“怎么汇报”。
- **真议论文结构**：按“论点总结—论据—论证（前提假设、代价权衡与风险边界）—匹配本场目标的收口/下一步安排”展开。**反方质疑与拆驳属于前期推演（《汇报方案.md》）与演讲备注内功，不再作为硬性“反方质疑”栏印在正式 PPT 画面上**；假设性推演用 **As-Is vs To-Be** 显式对比并单列前提；确需领导拍板/要资源的页面用平实极简的 `ui.decision_ask` 分级写齐四要件（选项与建议、不决影响、责任方、截止时点），禁平权表。

---

## 2. 标题的概括能力、陈述能力与绝对优先权（防看板标签与电报残句）

听众看一页 PPT 的前 3 秒全押在页眉（`slide_header`）。每页正文标题与副标题必须同时通过两项检验：
1. **概括能力（Synthesis）**：提炼本页对听众最有价值的业务判断或“所以呢”，绝不沦为章节目录名，也绝不机械复读下方 KPI 卡片里已经印出的单个数字。
2. **陈述能力（Declarative Clarity）**：写成自然、完整、像汇报人写给听众看的中文书面陈述句（主谓宾完整、因果或比较关系清楚），严禁写成去人格化的数据库字段标签或被砍残的电报缩略语。
3. **标题优先权与叙事/数据分账（彻底终结为凑字砍残人话）**：中文主片**叙事正文**（`narrative_chars`）≤200 字、`section: "backup"` 备查页 ≤260 字（英文档 95 / 125 词；图表坐标轴刻度/纯数据值/短图例单位与表格表头/纯数字单元格已自动剥离计入 `data_chrome_chars` 分账；原样单据 `ui.form_template` 记 `verbatim_exempt` 豁免）。**超字时按“①删正文与卡片重复报数 → ②精简冗余修饰 → ③降级或合并次要模块 → ④细项下沉 Backup”压缩；严禁砍残主副标题、砍掉图表单位/基准参照，或生造“落默认/合预判/转档/减席”等听众看不懂的电报黑话。**

| 标题病根 | 典型反例（严禁出现） | 汇报人面向听众的合格写法（正例） |
|---|---|---|
| **看板标签腔（无判断、复读指标）** | 主：`人均月配 227 点（11.2 元）`<br>副：`2,000 万点按 7,300 核心员工均摊` | 主：`按年度合同均摊，7,300 名员工人均月配额仅 227 点`<br>副：`年采 2,000 万点（99 万元，折 11.2 元/人/月），不加管控将在续约前耗尽` |
| **电报残句腔（砍字凑 200 字）** | 主：`三档管控生效，88.5% 落默认`<br>副：`月耗 210–239 万合预判` | 主：`三档管控已将月耗稳在预判区间，88.4% 活跃用户未超默认档`<br>副：`较 9 月 449 万腰斩至 10–11 月 211–240 万；99.3% 在 3,000 点内，具备明年提档基础` |
| **只贴结果、不见业务含义** | 主：`E3 转 E1 省 827.6 万（−60.8%）`<br>副：`单人月增 ≈1,526 点（已扣涨价）` | 主：`O365 由 E3 转 E1 净省 827.6 万元，释放预算支撑明年提至 3,000 档`<br>副：`虽取消折扣全面涨价，总费仍降 60.8%；单账号月省 75.58 元（≈1,526 点），覆盖 99.3% 活跃上限` |

- **页眉两类标准模式**：日常运营/项目汇报可用“4–10 字主题主标题 + 15–30 字完整判断副标题”；高管决策页优选“12–24 字完整观点主标题 + 基线/口径/含义副标题”。严禁把未在本页展开的假设塞进大标题，严禁在 `kicker` 泄露 `ui.xxx` 或图表资产名。

---

## 3. 内容决定形式：听众认识任务、四类载体与去 HTML 碎片化

动笔选积木前先读[听众任务与表示选择](references/ppt-data-display.md)并跑 `report_engine.py route --intent "..." --used "..."`，复核返回的 `cross_modality_check`：

### 3.1 四类载体认知分工（严禁跨界硬套，正式确立「文字说明与解释」一等地位）
1. **文字说明与解释（结构化短句 / `ui.kpi_strip` + `ui.callout_banner` / 图旁解释栏）= 背景交代、策略设计原理、前提边界与名词人话翻译**：
   - 凡需要向领导解释“背景基线与矛盾是什么”“为什么把门槛定在这个值（如 1,000 点让多数人无感）”“超限后如何由联络员/流程兜底”“为什么能通过削减某许可释放预算”，**必须用完整、平实的中文短句直接写清楚**，不可因迷信图形而把关键逻辑剪光，也不可把背景大数强塞进带“依据列”的核算表；
   - 引擎已放行结构化 `ui.kpi_strip` + 精炼说明组合页，不再误判为文本墙（仍严禁无层级的 400 字散文堆砌）。
2. **图示模板（`ui.*` 59 弹性拓扑）= 思路、逻辑、机制、路径与权责**（流程、交接、IF→THEN 分流 `ui.triage_flow`、分层架构、状态跃迁、路径分岔、P0→P1 分级决策 `ui.decision_ask`、κ-Curve/多边形受控视线引导 `ui.kappa_flow_track` / `ui.radial_focus_map` / `ui.convergent_funnel_arc` / `ui.spatial_zone_canvas`）。**必过去框表测**：拆掉框和箭头改成表、图或清晰短句若反而更直观，说明选错拓扑，严禁拿 `step_sequence` / `as_is_to_be` / `card_grid` / `pyramid_tiers` 硬装纯数字摊算或费用加减桥。**去 HTML/SaaS 卡片碎片化**：PPT 不是可点击网页，排布重留白、字号字重落差与克制细线，拒绝层层嵌套圆角框与满屏药丸胶囊。
3. **数据图表（68 种 `ui.ft_chart` + `ui.budget_bridge` / `ui.composition_bar` / `ui.small_multiples`）= 量化规律、增减归因、分布形态、流量去向与趋势分析**：
   - 有源→去向流转的用量/资金/物料分配优先 `chart.sankey`（桑基流量图），不用浅层饼图；
   - 费用/人数/利润增减推演用**多步拆解** `ui.budget_bridge` / `chart.waterfall`（显式拆出减项、增项与涨价对冲，每根柱子标签必须写人话业务动作而非生造黑话，**禁止把所有动因黑箱揉成“起→净变→终”3 柱伪桥**）；
   - 重尾分布用 `chart.histogram`（支持 `bin_edges` / `density_overlay`）或带清晰右轴折线标签（`show_line_values: true`）与单位/图例说明的帕累托 `chart.column-line`；
   - **IBCS 极性硬规（绝不反转红蓝语义）**：成本、缺陷率、耗时等“下降为优”的指标，必须显式设置 `options.favorable_direction: "lower"`，确保降本/降耗标正向色、涨价/增支标风险红；方向中性设 `"unknown"`。
4. **原生表格（`ui.evidence_table` / `ui.form_template`）= 精确论据、逐项摊算、多维核对与可落地表单的一等载体**（`ui.kpi_strip + ui.evidence_table` 是正规分析页，不视作文本墙；可落地审批单/申请表须用 `ui.form_template` 原样保留全部字段与勾选框）。严守**表格五禁区**：
   - 禁把领导无需现场复算的 3–4 个背景大数硬塞进带“依据列”的核算表；
   - 禁单元格塞大段散文；
   - 禁平权表替代 P0/P1 分级拍板；
   - 禁纯数表替代趋势/分布心算；
   - **禁把多周期/多变量剧烈变化（如 席位 × 单价 × 年费 的前后大反转）硬压成多列 `A→B` 箭拼字符串表，也禁在数值列混填政策文字（如合计行单价列塞“无折扣”）**——多维动态变化必须拆出明确的 `本年 / 明年 / 变动（幅度）` 列或配合多步分解桥/对照图直觉编码，让听众 5 秒内不用心算即看清变化幅度与对冲方向。

### 3.2 原样照搬 vs 视觉转译 & 视觉焦点铁律
- **原样照搬 vs 转译**：制度规则、限额分级、跨角色流程必转图示（平行横评用 `ui.dimension_compare`，互斥条件分流用 `ui.triage_flow`）；原件审批表单/法条用 `ui.form_template` 原样照搬。
- **全稿路线与详略分流**：先按已确认的汇报类型定完整叙事路线（如“背景基线与矛盾 → 策略做法与设计逻辑 → 实测成效”，前瞻预案或明细口径标 `section: "backup"` 下沉末尾）。**仅在审批拍板型汇报中要求主片闭合决策收口**；策略说明或预案研讨稿不得硬凑决策页。**全稿减页挑战**：定稿前必问“能否少一页且汇报内容不变”，仅 1 页 Backup 且已有 `BACKUP` 眉标时不另插无增量的隔页。
- **单页主次、留白与色阶**：默认左上对齐（`justify="start"`）；双块页用 `split` / `stack` 按 `60–70% : 30–40%` 非对称拉开（如 `65:35`、倒 T 型底部拉通时间线），以 `focus_role: "focal"` / `"context"` 分主次，严禁 `50:50` 平分，严禁在单页塞 ≥3 个独立拓扑；辅区 ≤4–5 项小数据主动降级为紧凑表格让出主视觉面积。**黑灰白**为主色，点缀 ≤15%（蓝=焦点/建议，红=风险，仅 1–2 处核心节点标重点色）；Classic 中 `secondary` 为强调蓝（`#0077C8`），灰字用 `muted`。图表区允许 `ui.custom_svg`（含 82 枚 `<icon name="..."/>`）补齐专项图，禁整页装饰 SVG。
- **阅读习惯与受控视线干预（Cognitive-Gaze IR · Phase D）**：内容页支持声明 `gaze_pattern`（`mode`: `natural_gravity | kappa_flow | radial_focus | convergent_arc | spatial_metaphor`、`entry_anchor`: `top_left | center | left_edge | top_band`、`flow_backbone`: `z_scan | t_breakdown | s_curve | arc_sweep | radial_spokes | convergent_funnel | spatial_zones`；`radial_focus` 配 `center+radial_spokes`，`convergent_arc` 配 `left_edge+convergent_funnel`）与 `deductive_hops`（每跳含 `hop`, `block_id`, `role`=`claim|anchor|premise|mechanism|proof|outcome|boundary`, `label`, `raises_question`/`answers_hop`）。在不破坏信息摄取顺序的前提下，需突破死板矩形格子、提升高管视觉美感时，直接调用四类原生可编辑受控视线干预积木（全部输出 PowerPoint 原生 `<p:grpSp>` + `<a:cubicBezTo>`，0 位图回退）：
  - **`ui.kappa_flow_track`**：`variant="s_curve"|"arc_sweep"`，沿 G1/G2 κ-Curve 曲线交替排布 3–6 阶段卡片与切线箭头，单点高亮卡点；
  - **`ui.radial_focus_map`**：高视觉重心中心圆核锁定 Hop 1 + κ-Curve 放射弧展开 3–6 大引擎分支（`center` + `branches`）；
  - **`ui.convergent_funnel_arc`**：左侧 2–5 分散痛点/输入经单调光滑 S 曲线汇聚中枢平台支柱，再平滑输出 1–3 项大数量化结果（`inputs` + `hub` + `outcomes`）；
  - **`ui.spatial_zone_canvas`**：`metaphor="house"|"campus_zones"`，非矩形切角原生分层多边形空间隐喻（`crown` + `zones` + `foundation`）。
- **中英文汇报风格与版面自适应（严禁 1:1 机械翻译复刻）**：基于 Stage 3 语篇实证（中文偏多核并列 `+13.22pp`，英文偏单核 Action Title + 细化 `+6.44pp`）与拉丁词横向膨胀 `1.35×–1.65×` 特性，英文版必须按英文高管阅读习惯做结构重构而非照搬中文窄分栏：① 右侧多条并列说明在英文中优先合并为**1 个开放式统一叙述栏**（单卡左轨 + 粗体引语 `runs` + `paragraph_gap` 分段），取代 2–3 个并列窄框卡片，避免英文被迫砍成电报缩略语；② 双图页为长英文标签留足横宽（如将顶栏结论移至右栏底部与辅图竖排，释放左主图全高与右辅图实宽），严禁把英文桑基图等压进过窄槽位导致标签内压成坨；③ 设 `brief.language: "en-US"` 时引擎自动切换正文与图表默认字体为 `Arial` 并写入 OOXML `en-US`。

---

## 4. 证据完整、反证义务与增量修订纪律（四条硬底线）

- **Hard 1｜全量取数、事实归属与反证边界（`Coverage^-`）**：
  - 拉取 Excel / CSV / 台账时**先核主键列与总有效行数**（禁仅凭首列姓名非空筛选漏掉有效 ID 行），明确区分 `0` 与未披露；
  - 数字、口径、分母（如全员 vs 核心 vs 活跃双分母）、时点、归属、前提与 `open_fork` 原样入页；
  - **反证与时间差义务**：凡会限制或翻转结论的重大风险（如年化消耗超合同池、节余兑现时间差、未核实前提）必须在正文或同屏边界如实呈现，严禁为了“叙事顺滑”藏进页脚或静默抹除异议。
- **Hard 2｜`page.blocks` 原生主轨**：声明内容与关系，由引擎计算布局并生成 PowerPoint 原生可编辑形状与吸附连线；禁手写裸 `layout` 纯文本墙（`--for-audience` 拦截 ≥50%）。
- **Hard 3｜可读、字号层级、富文本/段落、正交与净距底线**：
  - **强制 `report-14pt` 字号层级（`--for-audience` 与 `theme_pack` 自动绑定，亦支持简写 `"design_profile": "report-14pt"`）**：正文严格 **14pt（18.67px）**、小标题 `bodyStrong` **14pt 加粗**、副标题 `takeaway` **≥14pt 加粗**、指标标签 `labelStrong` **11.2pt 加粗**、全稿底线 **≥9pt（12px）**；严禁退回 18pt 老模板导致字号倒挂（副标题小于正文）或 `bodyStrong/labelStrong` 静默丢加粗；
  - **富文本与段落规范**：`slide_header` 与 `callout_banner` 支持局部富文本 `runs: [{text, weight, color}]` 与 `highlight`（仅支持 `text/weight/color`，用于突出关键数据/风险锚点，不做彩虹涂色）；多逻辑段文本用显式 `\n` 分段并配 `paragraph_gap`（默认 8px=6pt，自动转为 PowerPoint `<a:spcBef>` 段前距）与 `line_height ≥ 1.25`，禁止拿空行凑段距；
  - **版面与正交底线**：无截断/溢出、页脚贴底（无半屏悬空）、胶囊底边距下方正文 ≥8px、**全域二维表格与泳道严守同轴同质正交**（每列只编码单一属性，严禁首行写功能名、后三行写审批方式，严禁 `｜` 拼凑复合假维度行）。
- **Hard 4｜实机看成图 + 真盲读独立审计（不给作者方案剧透）**：交付前逐页打开真实渲染 PNG 目检（核标题、红蓝极性、折线标签、留白、无 `…` 截断）；再派全新干净上下文 `report-audit`——**第一阶段只给 PPTX 与渲染 PNG，严禁附带作者《汇报方案.md》**，由审计员独立反推出完整故事线、汇报目标与卡顿黑话，第二阶段再对照真实目标与 `L1–L4` 原资料核验并过三哈希、P0、`blind_first_read_reconstruction`、`A3.headline_reviews`、`A5.carrier_challenges` 与 A8 门禁；未做独立审计绝不宣称通过。

四级规则优先级：**Hard > Locked（用户锁定的页数/口径/母版，不豁免视觉底线） > Preference > Reference**。
**增量修订保真律**：当用户在已有稿上要求“补充某信息/改某局部”走 `revise` 时，**先列出“原已确认且本轮未要求删除的核心要素清单”（KPI、单价、桥图、结论）**，再做结构扩容或重排，严禁通过静默删旧数据来腾空间。

默认交《汇报方案.md》。业务未明时按内嵌 [BD 工作过程](knowledge/business-discovery/workflow.md) + [认知质量合同](knowledge/business-discovery/contracts/cognitive-quality-contract.md) 与 [13 科透镜](knowledge/business-discovery/disciplines/README.md) 锚定主要矛盾：**无关项忽视，可自查或挂 `open_fork` 的直接吸收出稿，仅会翻转判断的真阻塞项问用户（每轮 1–3 问并附兜底）**。

---

## 5. 工具优先工作流（Tool-First）与高频防坑契约

在包外持久化工作目录运行 [report_engine.py](scripts/report_engine.py)（`<HTR>` 为本目录；清理旧轮测排缓存防污染最终收口）：

1. **选型与查契约**：`discover`（`--rationale` / `--cases` / `--sheets` / `--charts` / `--icons` / `--styles` / `--templates`）与 `route --intent "..." --used "..."`。
2. **起稿与测排**：`draft --storyline` / `--init` 建 `page.blocks`（`brief.acceptance_spec` 锁必含/禁含项）；`measure` 查 `copy_budget`（含 `header_chars` / `body_chars` 分账与 `headline_flags`）、布局溢出与孤字；`refresh` 刷外部数据表。
3. **构建与渲染**：`build --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx --render-pngs`（缺图形依赖时用本机 PowerPoint COM 或 LibreOffice 导出真实 1920×1080 PNG）。
4. **自检自修**：`doctor --work-dir . --pptx report.pptx [--sources sources/] [--profile]` 按 `fix_hint` 逐项清零（含标题电报体、箭拼多周期表、数值列混文本、拓扑装数字、双轴同单位等诊断）；纯文字稿跑 `check-prose`。
5. **独立审计门禁**：逐页看图后跑 `dump-text`、`audit-scaffold --context isolated_clean`，派干净上下文 `report-audit` 填 `audit-results.json` 并过 `audit` 校验。

```text
python -B "<HTR>/scripts/report_engine.py" ui-blocks <block_name>
python -B "<HTR>/scripts/report_engine.py" route --intent "本页核心论证意图" --used "已用积木"
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx --render-pngs
python -B "<HTR>/scripts/report_engine.py" doctor --work-dir . --pptx report.pptx --sources sources/ --profile
```

**最小可构建 `author.json` 骨架（直写 `page.blocks`，完整样例见 `assets/design-system/examples/gaze-guidance-deck.json`）**：
```json
{
  "schema_version": "0.1", "project_id": "demo", "revision": 1,
  "brief": {"audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"},
  "sources": [], "facts": {},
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
> 提示：已明确积木名时，只需查 `ui-blocks <block_name>` 拿字段契约，直接写 `author.json` → `build` → `doctor`，避免在无关子命令或源码文件中反复空转。

**高频工程防坑契约**：
- `ft_chart` 调整高度请设 **`aspect_ratio`**（避免硬写 `height` 导致外框 padding 触发 `container cannot contain its children`）；
- `chart.waterfall` / `ui.budget_bridge` 成本下降设 `favorable_direction: "lower"`（枚举仅 `higher / lower / target_band / unknown`）；`comparison.label` 是前缀，引擎会自动拼接差额与百分比，勿在 `label` 内重复写数字；
- `chart.column-line` 双轴帕累托图可设 `show_line_values: true` 直接标出右轴累计覆盖率节点；
- `design.cover/split` 封面统一用 `hero_title` + `eyebrow` + `topic` 别名避免主副倒挂。

---

## 6. 资产全景、母版皮肤与按需专题索引

- **SSOT 资产**：**80 积木**含 **59 弹性拓扑**（含 `as_is_to_be` 5 变式、`decision_ask`、`triage_flow`、`form_template`、`card_grid`、`raci_matrix` 与 4 个 M1 κ-Curve/多边形视线引导积木 `kappa_flow_track` / `radial_focus_map` / `convergent_funnel_arc` / `spatial_zone_canvas`）、4 原画插画编排、**25 模板**、**68 图表**、**24 皮肤**与 `ui.custom_svg`。
- **积木与拓扑图谱**：[01 骨架](assets/design-system/contact-sheets/01-skeleton-blocks.png) · [02 预算](assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [03 项目](assets/design-system/contact-sheets/03-activity-project-blocks.png) · [04 架构](assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [05 论证](assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [06 拓扑](assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [07 路线](assets/design-system/contact-sheets/07-roadmap-value-blocks.png)。
- **图表与语义图标图谱**：[FT1 比较](assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [FT2 时序分布](assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [FT3 占比流向](assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png) · [11 语义图标](assets/design-system/contact-sheets/11-semantic-icons-gallery.png)。
- **企业母版与场景皮肤**：有企业 PPTX 母版时查 `templates` 并绑定 `brief.theme_pack`（`Locked` 优先级）；**无锁定母版时必先搜索对应行业/场景主流样例风格并合成当次 `brief.custom_skin`**（离线时明示并选用 `discover --styles` 行业起手式）。

| 当前难点 | 按需直达专题 |
|---|---|
| 汇报通用规范与书面议论文写法 | [汇报材料通用规范](references/report-standard.md) · [书面议论体与六类文案](references/audience-copy.md) · [生成方法](references/reporting-method.md) |
| 焦点编排、思路桥接与图/表/示选型 | [思路→PPT 桥接](references/storyline-to-ppt-bridge.md) · [主次焦点与图示逻辑](references/diagram-logic-and-focus.md) · [数据表示选择](references/ppt-data-display.md) · [积木手册](references/ppt-storybook.md) |
| PPT 交接、排版防坑与独立委派 | [PPT 交接](references/ppt-handoff.md) · [视觉审核与减页挑战](references/ppt-visual-review.md) · [委派契约](references/agent-delegation.md) |
| 多图视图、工作区、原稿编辑与总索引 | [多图视图](references/graph-model.md) · [工作区契约](references/workspace-contract.md) · [宿主边界](references/host-capabilities.md) · [原稿操作](references/ppt-native-ops.md) · [完整索引](references/topic-index.md) |
