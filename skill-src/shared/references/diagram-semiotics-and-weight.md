# 图示符号学与视觉重量选型规范（Five-Axis Diagram Semiotics & Full 80-Block Atlas）

> **为什么一页 PPT 明明没有文字溢出、也没有重叠，看起来却依然“笨重、堆砌、杀鸡用牛刀”？**
> 根源在于过往选图只看“大致逻辑关键词”（例如看到 4 项职责就套“战略屋房型图”，看到 3 个年份就画 3 个圆角大盒子），忽略了**图示的符号隐喻等级、非数据墨水重量与感知推理增益**。本规范基于视觉符号学与认知科学六大经典文献，建立与[语域句法画像](register-syntax-profiles.md)和[业务发现六维原理](bd-first-principles-axes.md)完全同构的**五维正交图示选型理论（$v_1 \dots v_5$）**，并完成引擎全量 **80 个 `UI_BLOCKS`** 的适用边界与“防笨重降级路径”全景测绘。

---

## 一、五维正交图示符号学控制轴（Constructive 5-Axis Semiotic Model）

| 正交维度 | 核心判定问题 | 学术文献根基 | AI 低熵退化陷阱（为何显得笨重/错配） | 建设性选型原则（First Principles） |
|---|---|---|---|---|
| **$v_1$ 关系拓扑型**<br>*Relational Topology* | **论据之间究竟存在哪一种数学/空间关系？** | Yuri Engelhardt (2002) *The Language of Graphics*（图形对象、意义空间、包含/连接/对齐句法）；Barbara Tversky (2011) *Visualizing Thought*（空间图式与认知一致性） | 混淆空间语法：把平列集合装进承重神庙，把条件 IF-THEN 分流塞进横评表，把纯增减桥画成线性步序卡 | 先将逻辑归入 7 类互斥空间拓扑之一：① **并列集合/清查** · ② **线性/时序轨迹** · ③ **层级/承重架构** · ④ **因果分岔/条件闸门** · ⑤ **闭环反馈/演进** · ⑥ **二维正交矩阵/定位** · ⑦ **网络/地理空间** |
| **$v_2$ 本体抽象层级**<br>*Ontological Abstraction Level* | **当前议题处于战略架构层、机制分析层，还是操作清单层？** | Daniel Moody (2009) *The "Physics" of Notations*（**认知适配 Cognitive Fit** 与 **符号盈余 Symbol Excess**）；Tversky (2011) *Cognitive Congruence* | **“杀鸡用牛刀”式的隐喻抬升**：给 4 项常规运维职责清单扣上巨大的“战略屋顶+四柱+厚重地基”（`house_pillars`）——屋顶与地基暗示的“抽掉底座则整屋坍塌”的架构承重隐喻在清单场景根本不存在 | 严格按议题本体层级选图：<br>• **L3 战略/架构蓝图层**（顶层愿景→承重支柱→共享平台/分层调用）：`house_pillars`、`architecture_frame`、`porter_value_chain`、`service_blueprint`、`spatial_zone_canvas`<br>• **L2 机制/因果/协同分析层**（流程、分岔、权衡、审批流、能力图谱）：`fork_paths`、`as_is_to_be`、`swimlane_flow`、`triage_flow`、`business_capability_map`、`decision_tree`<br>• **L1 操作清单/里程碑/明细核查层**（运维职责表、年度节点、报价明细、表单）：`interval_timeline`、`evidence_table`、`stage_table_with_rules`、`card_grid`、`form_template` |
| **$v_3$ 结构墨重与容器预算**<br>*Structural Ink Weight & Container Budget* | **非数据墨水（边框/底色块/屋顶/套盒）是否喧宾夺主？多块组合是否超重？** | Edward Tufte (1983) *The Visual Display of Quantitative Information*（**数据墨水比 Data-Ink Ratio**）；Moody (2009) *Graphic Economy* | **套盒肥胖症（Boxes-on-Boxes Obesity）**：顶部画 3 个带竖条的圆角大卡片时间线，下面再压 1 个黑顶黑底带 8 个内嵌小盒的房型图——整页出现 15–20 个嵌套方框，毫无呼吸感 | 给每个积木定级三档墨重（**Light 轻透轨** · **Medium 结构轨** · **Heavy 重建筑轨**），执行**防肥胖组合律**：<br>① 单页最多容纳 **1 个 Heavy 块**，且严禁在 Heavy 块上方再叠加盒状条带；<br>② **顶部时间推进条 + 底部正文**的上下结构，顶部推进条必须选用 **Light 轻透轨（线段+圆点 `ui.interval_timeline`）**，严禁手绘 3 个大卡片盒子压顶！ |
| **$v_4$ 感知推理增益**<br>*Perceptual Inference Gain (Larkin–Simon Gate)* | **画成图示后，读者能否比读清洁表格/列表更快完成视觉推理？** | Jill H. Larkin & Herbert A. Simon (1987) *"Why a Diagram Is (Sometimes) Worth Ten Thousand Words"*（位置索引与感知推理效率） | **伪图示（盒装文字墙）**：把毫无空间关系的普通清单/台账硬装进复杂几何图形里，读者反而要在重色边框和装饰斜角间费力寻字 | **Larkin–Simon 检验**：问“若擦掉全部装饰边框与屋顶地基、只留对齐文字与细线，读者会丢失任何空间推理（顺序、包含、交集、距长、流向、比例）吗？”若不会，**立即降级为清洁 `ui.evidence_table`、无顶 `ui.business_capability_map` 或轻透 `ui.card_grid`** |
| **$v_5$ 符号单义与视觉编码**<br>*Semiotic Clarity & Retinal Congruence* | **位置、长度、明度、色相是否与数据语义严格 1 对 1 对应？** | Jacques Bertin (1967) *Semiology of Graphics*（视网膜视觉变量）；Moody (2009) *Semiotic Clarity* & *Graphic Economy ($\le 6$ symbols)* | 满页红黄蓝绿齐亮、同一颜色编码多种含义、或 1 张图内混用 10 种符号形状迫使听众反复查图例 | **1 对 1 编码律**：位置编顺序/类别、长度/面积编数量、黑灰白（85–90%）承基线结构、唯一主题蓝/风险红（10–15%）只打在主要矛盾与焦点节点上 |

---

## 二、核心易混图示“笨重 vs 轻透”精准裁决表（高频避坑）

| 常见业务诉求 | 误用重型图示（笨重反例） | 符号学诊断（违反哪一轴） | 首选恰当积木（轻重得宜） |
|---|---|---|---|
| **3–6 个年度/阶段历时节点**（如 2025 立项 → 2026 免维 → 2027 付费），上方引导下方正文 | 手画 3 个粗边圆角大卡片盒子连箭头 | 违反 **$v_3$ 墨重预算**（套盒压顶，数据墨水比骤降） | **`ui.interval_timeline`**（`spacing="equal"` 线段 + 圆点轻透轴，仅焦点节点亮蓝） |
| **3–6 项常规运维职责清单 / 交付范围明细 / 核对台账** | `ui.house_pillars`（战略屋房型图） | 违反 **$v_2$ 抽象层级**（L1 清单错套 L3 架构神庙）+ **$v_4$ 感知增益**（无真实屋顶/地基承重依赖） | **`ui.evidence_table`**（高数据墨水比明细表）或无假屋顶的 **`ui.business_capability_map`** / **`ui.card_grid`** |
| **企业/产品总体战略蓝图**（确有顶层总目标 + 支撑支柱 + 共享技术/治理底座三层承重关系） | 平铺纯文字卡片 `card_grid` | 违反 **$v_1$ 拓扑与 $v_4$ 感知增益**（丢失了三层垂直承重依赖） | **`ui.house_pillars`**（L3 战略屋，整页唯一焦点，顶部不再叠盒）或 **`ui.architecture_frame`**（IT 分层调用） |
| **2–6 类互斥触发条件 → 差异处置 → 审批收口规则** | `ui.dimension_compare`（多维横评表） | 违反 **$v_1$ 拓扑**（把因果分流强塞进平行横评矩阵） | **`ui.triage_flow`**（左→右条件分流 + 同类审批自动竖向合并） |
| **3 家供应商比价清单 + 单价/主体/口径核对** | `ui.decision_ask`（强造 Option A/B 拍板剧场）或 `ui.step_sequence` | 违反 **$v_2$ / $v_4$**（比价核对被过度戏码化或错误编码为步骤） | **`chart.lollipop` / `chart.ordered-bar`**（左：价差直觉）+ **`ui.evidence_table`**（右：原样报价明细） |
| **物理/地理空间分布**（如上海 97 站班车网、厂区动线、硬件旁路） | 普通条形图或纯文字站点表 | 违反 **$v_1$ 空间拓扑**（丢失真实地理聚集与枢纽辐射） | **`ui.custom_svg`**（真实坐标地理/物理拓扑图，原生态可编辑） |

---

## 三、全量 80 个 `UI_BLOCKS` 五维符号学适用全景图谱（Full 80-Block Atlas）

> 下表覆盖引擎注册的全部 **80 个积木**（59 个 `DIAGRAM_BLOCKS` + 21 个图表/表格/骨架/版式块），按 **7 大空间拓扑族（$v_1$）+ 骨架/定量载体** 分组，标明每个积木的**本体层级（$v_2$：L1 操作 / L2 分析 / L3 战略架构）**、**墨重等级（$v_3$：Light / Medium / Heavy）**、**最适场景**与**笨重/误用禁区**。

### 族 1 · 线性时序与路线排期（Linear / Temporal Track · 7 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.interval_timeline` | L1–L2 | **Light** | **首选轻透时间线**：历年演进（`spacing="equal"`）、行动死线、顶部引导条或右辅窄栏（自动竖排），**线段+圆点高数据墨水比** | 有并行任务跨度条长与前后置依赖时升级为 `gantt_roadmap` |
| `ui.milestone_wave` | L2–L3 | **Medium** | 3–6 阶段爬坡/增长演进与拐点节奏（光滑波浪/S-Curve 叙事感） | 需严格日期比例或简洁顶部导引时退回 `interval_timeline` |
| `ui.kappa_flow_track` | L2 | **Medium** | 光滑 κ-Curve 曲线串联 3–6 个演进阶段指标与核心卡点（替僵硬方框步序） | 超过 6 步或需精确操作 SOP 责任门禁时用 `step_sequence` |
| `ui.step_sequence` | L1–L2 | **Medium** | 2–10 步标准 SOP / 割接动作顺序（6–10 步自动 S 形双行），带交付与门禁 | 严禁装纯数值加减桥（改 `budget_bridge`）或简单 3 年历时线（改 `interval_timeline`） |
| `ui.workstream_roadmap` | L2–L3 | **Medium** | 2–8 条工作流 × Q1–Q4/阶段跨列协同路线图 + 当期高亮 + 闸门 | 需精确到日历天与基线延期红段时升级为 `gantt_roadmap` |
| `ui.gantt_roadmap` | L2 | **Heavy** | 2–18 条任务双层真实日历甘特、进度填充、基线延期 `+N天` 红段与依赖 | 仅有 3–4 个单点里程碑时极度笨重，必降级 `interval_timeline` |
| `ui.stage_table_with_rules` | L1–L2 | **Light** | 左侧分阶段交付明细表 + 右侧刚性验收/执行规则卡 | 有并行跨月延期依赖时升级为 `gantt_roadmap` |

### 族 2 · 流程流转、跨角色协同与价值链（Process, Interaction & Value Stream · 9 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.process_flow` | L2 | **Medium** | 单主线 + 菱形条件判断 + 异常退回/闭环分支的端到端业务流 | 无分支用 `step_sequence`；跨部门扯皮查责用 `swimlane_flow` |
| `ui.swimlane_flow` | L2 | **Medium–Heavy** | 2–8 阶段 × 2–7 纯组织泳道跨部门交接与堵点定位（支持两级 `主体\|部门` + 底栏 IT 系统） | 严禁把动词/系统混进泳道行；单部门纯步骤降级 `step_sequence` |
| `ui.bpmn_gateway_flow` | L2 | **Heavy** | 强合规/强并发网关（XOR/AND）与 A* 避障跨泳道返工闭环规范流程 | 普通汇报非 BPMN 专业评审勿过度复杂化，改 `swimlane_flow` 或 `process_flow` |
| `ui.sequence_diagram` | L2 | **Medium** | 2–7 参与者生命线 + 同步实线请求/虚线异步回调的跨系统接口与审批时序 | 非消息往返的时间进度改 `interval_timeline` / `gantt_roadmap` |
| `ui.state_transition` | L2 | **Medium** | 工单/审批/订单有限状态机（初态、流转触发、守卫条件、挂起自环、打回与终态） | 线性步骤改 `step_sequence`；跨角色分工改 `swimlane_flow` |
| `ui.chevron_flow` | L2–L3 | **Medium** | 2–8 阶段咬合大箭头端到端价值流/客户旅程与阶段产出 KPI | 无上下支撑活动分层时优先本图；有支撑层才升 `porter_value_chain` |
| `ui.porter_value_chain` | L3 | **Heavy** | 企业级波特价值链（顶横支撑活动 + 底咬合主活动 + 右总产出利润大箭头） | 局部小流程或单部门清单严禁杀鸡用牛刀，降级 `chevron_flow` |
| `ui.service_blueprint` | L2–L3 | **Heavy** | 客户体验旅程 / 前台触点（互动线）/ 后台处置（可见线）/ 底层支撑跨层断点 | 无客户前后台分层视角的内部流程改 `swimlane_flow` |
| `ui.vsm_flow` | L2 | **Heavy** | 精益制造/交付价值流图（信息排程流 + 工序 C/T + 库存 I + 锯齿形 Lead Time vs VA） | 非精益周期/在制品耗时剖析勿用，改 `chevron_flow` 或 `process_flow` |

### 族 3 · 战略建筑、分层架构与能力盘点（Architecture, Hierarchy & Inventory · 12 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.house_pillars` | **L3** | **Heavy** | **仅限真实三层承重战略/产品架构蓝图**：顶层总目标（屋顶）+ 2–6 承重支柱 + 共享底座（地基）+ 跨层侧栏 | **严禁用于运维职责清单、普通并列要点或明细核对**（太笨重且伪造承重隐喻）；降级为 `evidence_table`、`card_grid` 或无屋顶 `business_capability_map` |
| `ui.architecture_frame` | **L3** | **Heavy** | 2–7 层 IT 技术/平台分层架构（层内子域 + 层间调用 + 左右安全/运维贯穿栏） | 非分层技术调用的业务清单降级 `business_capability_map` 或 `evidence_table` |
| `ui.spatial_zone_canvas` | **L3** | **Heavy** | 园区/建筑/切角多边形高视觉张力战略空间蓝图（仅限强建筑/空间隐喻页） | 常规经营与预算审批页勿用重切角多边形抢戏 |
| `ui.business_capability_map` | **L2** | **Medium** | **无假屋顶能力版图**：2–5 能力域容器 + 子能力状态/短板胶囊 + 可选底带，专治滥用 `house_pillars` | 纯 4 行明细清单若无需分域嵌套，进一步降级 `evidence_table` 或 `card_grid` |
| `ui.card_grid` | **L1–L2** | **Light–Medium** | 2–6 张轻透纯色扁平原生卡片（含矢量图标）并列呈现核心职责、要点、维度或理念 | 有真实上下因果/流向时不要退化为平铺卡片，升级对应拓扑 |
| `ui.tree_diagram` | L2–L3 | **Medium** | `top_down` 目标/隶属拆解树或 `left_right` MECE 指标因子拆解树 | 严格“是/否”准入判断改 `decision_tree`；治理顾问汇报线改 `org_chart` |
| `ui.issue_tree` | L2 | **Medium** | 咨询级 MECE 议题树（顶层主要矛盾 → 2–4 互斥分支 → 右列假设/证据缺口/责任方） | 纯组织汇报线改 `org_chart` |
| `ui.org_chart` | L2 | **Medium** | 治理组织架构（决策主体 + 左右虚线审计/监督顾问 + 2–6 执行工作组） | 非组织汇报的因子拆解改 `tree_diagram` |
| `ui.okr_cascade` | L2–L3 | **Medium** | 战略 Objective 垂直拆解为带量化进度条的 Key Results 与落地举措 | 无量化 KR 进度条的一般分解改 `tree_diagram` |
| `ui.pyramid_tiers` | L2–L3 | **Medium** | 3–5 层梯形分级（客户金字塔、底座→策略→目标逐级支撑）+ 右侧引线卡 | 存在逐层转化流失率计算时必换 `funnel_flow`；平级清单禁用 |
| `ui.onion_layers` | L2–L3 | **Medium** | 3–4 层嵌套同心圆（TAM/SAM/SOM 市场空间、纵深防御安全圈、核心护城河） | 多独立条件求交集改 `venn_overlap` |
| `ui.maturity_ladder` | L2–L3 | **Medium** | 能力成熟度 L1→L5 逐级跃迁台阶，标出当前水位与目标水位跨度 | 无阶梯跃迁含义的一般清单禁用 |

### 族 4 · 因果推演、条件分流与决策辩论（Causality, Triage & Decision · 12 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.fork_paths` | L2 | **Medium** | 现状 → 核心症结 → 2–3 条互斥路径 → 差异结果（“不做会怎样 vs 建议怎么走”） | 多级是非闸门改 `decision_tree`；严禁强改列头冒充并行汇合图 |
| `ui.as_is_to_be` | L2 | **Medium** | 现状基线 → 干预动作与虚线前提假设 → 测算目标态（假设推演必备） | 纯现状无干预假设禁编 To-Be；优先轻平排版去 HTML 碎盒 |
| `ui.bridge_gap` | L2–L3 | **Medium** | 左现状 → 中下红框核心断层 + 中上 2–4 破局举措 → 右目标态（差距弥合桥） | 需严格展示量化假设测算区间时用 `as_is_to_be` |
| `ui.decision_tree` | L2 | **Medium** | 多级二元“是/否”判断闸门（放款准入、排障分流、灰度熔断），适作右辅 38% | 多分支非二元规则改 `triage_flow`；因子拆解改 `tree_diagram` |
| `ui.triage_flow` | L2 | **Medium** | 2–6 类互斥触发情形 → 差异化处置与时效边界 → 审批收口（同类自动竖向合并） | 平行对象多维横评改 `dimension_compare` |
| `ui.decision_ask` | L2 | **Medium** | **仅限议程要求现场拍板/批资源**：P0 主焦点卡（含红框不决后果）+ P1 次卡 + 底部协调条 | **非拍板会严禁强加**；纯供应商比价清单禁用（改 `lollipop + evidence_table`） |
| `ui.option_cards` | L2 | **Medium** | 2–4 套候选方案/采购档位并列对比卡，突出唯一推荐档与取舍边界 | 需逐行核对多维单价算账时用 `evidence_table` |
| `ui.pros_cons_balance` | L2 | **Light–Medium** | 单一重大选择的收益/优势 vs 成本/风险对称权衡 + 底部结论条 | 3 个以上方案比选改 `option_cards` 或 `decision_matrix` |
| `ui.fishbone_cause` | L2 | **Medium** | 4–6 根因果主骨与细分子因汇流向右端核心问题鱼头（复盘根因归类） | 需展示正负循环反馈强化机制时升级 `causal_loop` |
| `ui.governance_escalation` | L2 | **Medium** | L1–L4 逐级抬升的审批权限、金额阈值、响应 SLA 与升级阶梯 | 常规平级分工改 `raci_matrix` |
| `ui.organic_split_focus` | L2–L3 | **Medium** | 有机 S 曲线区隔“全局痛点/源头”与“唯一破局动作”，强视线牵引至核心决策点 | 普通细节核对表勿用高叙事曲线 |
| `ui.convergent_funnel_arc` | L2–L3 | **Medium** | 左侧多源分散输入/痛点经平滑 κ-Curve 汇聚至中枢支柱，右展 1–3 项量化业务成果 | 严谨量化转化率漏斗改 `funnel_flow` |

### 族 5 · 闭环反馈与多维矩阵定位（Cycles, Matrices & Comparison · 11 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.cycle_loop` | L2–L3 | **Medium** | 3–6 阶段顺时针持续演进循环（PDCA、数据质量治理飞轮、复购闭环） | 有明确起止点的一次性项目改 `step_sequence` / `process_flow` |
| `ui.causal_loop` | L2–L3 | **Medium** | 系统动力学因果回路（正负反馈极性 `+/−`、延迟 `//`、增强环 R+ vs 调节环 B-） | 无反馈闭环的单向归因改 `fishbone_cause` |
| `ui.quadrant_matrix` | L2 | **Medium** | 连续 0–100 双轴坐标四象限（价值×可行性、概率×影响精确散点定位） | 无连续数值坐标勿硬编，降级离散 `value_matrix` |
| `ui.value_matrix` | L2 | **Medium** | 离散 2×2 / 3×3 / 4×4 战略方格矩阵（BCG、GE 九宫格、离散能力分级） | SWOT 用专用 `swot_grid`；精确坐标风险用 `risk_heatmap` |
| `ui.swot_grid` | L2–L3 | **Light–Medium** | 内部优势/短板 × 外部机会/威胁标准四象限（支持去框轻底样式） | 非内外部四维态势勿硬凑 |
| `ui.risk_heatmap` | L2 | **Medium** | 二维概率×影响坐标热力矩阵 + 右侧联动编号缓解清单 | 仅 2–4 条简单风险与对策直接降级 `risk_mitigation_rows` |
| `ui.dimension_compare` | L2 | **Medium** | 2–5 平行对象列 × 2–7 纯维度行 + 5 点视觉评分点阵与状态胶囊横评 | 严禁塞入 IF-THEN 分流规则（改 `triage_flow`）；财务加总核数改 `evidence_table` |
| `ui.decision_matrix` | L2 | **Light–Medium** | 多方案 × 多准则加权/否决项逐项比选矩阵 | 有鲜明因果路径对比时优先 `fork_paths` |
| `ui.relationship_matrix` | L2 | **Medium** | 多主体/多系统两两成对关联与接口边界矩阵（对角线留白） | 强调空间拓扑与嵌套方向时优先 `entity_topology` |
| `ui.raci_matrix` | L1–L2 | **Light** | 跨部门交付物 × 角色 `R/A/C/I` 色标圆徽章权责归属矩阵 | 需展现前后交接顺序流时改 `swimlane_flow` |
| `ui.venn_overlap` | L2–L3 | **Light–Medium** | 2–3 集合半透明重叠与唯一核心交集定位（优先落脚点/能力重合区） | 超过 3 维或需精确数值比例改 `quadrant_matrix` / `ft_chart` |

### 族 6 · 网络拓扑、辐射发散与定制空间图（Networks, Radial & Bespoke Spatial · 9 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.entity_topology` | L2–L3 | **Medium** | 多主体/多公司/多系统互联网络（嵌套单元 + 颜色/虚实线正交连线 + 图例），替代草图手画圆圈 | 严格先后审批流程改 `swimlane_flow` |
| `ui.data_lineage_flow` | L2 | **Medium** | 上游数据源 → 中台治理/模型层 → 下游消费端的多对多血缘流向与断链风险 | 一般系统分层无多对多血缘改 `architecture_frame` |
| `ui.input_platform_output` | L2 | **Medium** | 左来源输入 → 中核心处理平台模块 → 右下游交付产物的三段转换机制 | 复杂多阶段流程改 `chevron_flow` 或 `process_flow` |
| `ui.hub_spoke` | L2–L3 | **Medium** | 单一共享中枢/平台向 2–6 个外围业务能力的辐射支撑关系 | 需强视线导流曲线时升级 `radial_focus_map` |
| `ui.radial_focus_map` | L2–L3 | **Medium** | 高视觉重心圆形中心核 + 平滑 κ-Curve 放射弧牵引至 3–6 个外围价值/场景节点 | 严肃核数清单勿用放射叙事图 |
| `ui.digital_tree` | L2–L3 | **Medium** | **非对称数字能力树**：4 股主干分叉连续植物弧枝 + 4–8 枚多尺度图标圆 + 浅蓝卫星气泡群 + 可选 2–4 项底部连续数字树根，呈现“底层根基→多维并列能力全景” | 存在严格先后步骤或量化比例对比改用 `step_sequence` / `ft_chart` |
| `ui.mind_map` | L2 | **Light–Medium** | 3–8 条主干枝双翼/右展思维导图（专题发散与全景要点速览） | 含严格先后因果或 MECE 证据校验改 `issue_tree` / `process_flow` |
| `ui.kanban_board` | L1–L2 | **Medium** | 待办 / 推进 / 阻塞 / 完成状态列与在制品（WIP）瓶颈盘点 | 纯状态总览无在制品排队时降级 `status_track` |
| `ui.custom_svg` | L1–L3 | **Adaptive** | **不可替代空间/地理/物理图**：真实地理散点图（如上海 97 站分布）、产线硬件接线、非标统计图、机制剖面原画 | 标准图表/表格/时间轴严禁用手画盒子重复造轮子（如顶部时间线必用 `interval_timeline`） |
| `ui.annotated_illustration` | L2–L3 | **Medium** | 干净概念剖面/机制原画 + 归一化锚点 `[ax, ay]` 自动纵排原生可编辑引线注记 | 严禁把整页做成无结构大图，须配清晰的原生注记与论点 |

### 族 7 · 定量数据可视化、精确表格与原生载体（Quantitative, Tables & Verbatim · 10 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.ft_chart`（全量 68 种） | L1–L2 | **Light–Medium** | **量化数据绝对主轨**：偏差/相关/排序/分布/时序/构成（饼/环 Top-6+灰阶 Others）/流向（桑基）/双轴柱线，禁用单一柱图路径依赖 | 纯定性规则/权责不硬套图表；2 个孤立单值不强造满高柱 |
| `ui.budget_bridge` | L1–L2 | **Light–Medium** | 存量基盘 → 增减项 → 目标结果的瀑布归因桥 + 侧栏口径 | 单期静态构成改 `composition_bar` 或 `chart.doughnut` |
| `ui.composition_bar` | L1–L2 | **Light** | 静态部分→整体占比条（极适作 33% 左辅竖向全局锚点） | 看跨期增减改 `budget_bridge`；强调份额聚焦也可用 `chart.doughnut` |
| `ui.funnel_flow` | L1–L2 | **Medium** | 数值比例递减漏斗 + 自动步进转化率与最大流失瓶颈标红 | 非单调递减占比改 `composition_bar` / `chart.ordered-bar` |
| `ui.small_multiples` | L1–L2 | **Light–Medium** | 2–6 个主体/产线强制共享 Y 轴刻度与基线的同尺并列微图（灭意大利面折线） | 不同量纲严禁共享刻度 |
| `ui.status_track` | L1–L2 | **Light** | 3–10 事项完成/推进/风险总览（极适作 33% 左辅盘面锚点） | 需看日期跨度延期升级 `gantt_roadmap` |
| `ui.evidence_table` | **L1** | **Light** | **高数据墨水比首选**：运维职责清单、供应商原样报价核对、逐项摊算、Top 站点台账与三阶推导底稿 | 格内禁塞 3–5 句长散文墙；高层多事项拍板禁平权表（用 `decision_ask`）；看趋势分布改图表 |
| `ui.risk_mitigation_rows` | L1 | **Light** | 2–4 条未决风险 × 业务影响 × 缓解/取证动作的极简三列条 | 需正反路径后果辩论升级 `fork_paths` |
| `ui.form_template` | L1 | **Medium** | 真实企业审批单/申请表原样载体保真照搬（纯表单页自动 `verbatim_exempt`） | 制度说明与逻辑权衡严禁照搬，须视觉转译 |
| `ui.executive_dashboard` | L1–L2 | **Heavy** | 执委会周/月报一页驾驶舱（顶 KPI + 中红黄绿模块核对 + 底唯一升级项） | 非多模块例行经营汇报勿套重型驾驶舱，改清晰单焦点页 |

### 族 8 · 页面骨架、指标锚与编排容器（Skeleton, Editorial & Layout Chrome · 10 个）

| 积木 ID | 层级 $v_2$ | 墨重 $v_3$ | 精准适用场景 | 笨重 / 误用禁区与替代 |
|---|---|---|---|---|
| `ui.slide_header` | Chrome | **Light** | 两层页眉（概括主标题 + 判断副标题；或观点主标题 + 口径副标题） | 禁塞组件 ID 或无主谓电报残句 |
| `ui.source_footer` | Chrome | **Light** | 页底数据/政策出处、二阶简式口径与可选页签 | 会翻转结论的前提边界严禁藏在页脚免责 |
| `ui.kpi_strip` | L1 | **Light** | 1–6 张核心量化快照（支持语义图标、sparkline、progress），可配结构化 prose 说明 | 有共同分母占比改 `composition_bar` / `chart.doughnut`；禁堆纯文字卡 |
| `ui.callout_banner` | L1–L2 | **Light** | 核心业务结论带、预案边界声明或风控红线底条 | 不可堆砌多个 banner 拼成文字墙 |
| `ui.badge_row` | L1 | **Light** | 极简横向要点/标签胶囊分隔行 | 胶囊底距下方文本必须 ≥8px |
| `ui.annotated_figure` | L1–L2 | **Light–Medium** | 左主图（图表/SVG/截图）+ 右结构化业务解读（高可读非对称布局） | 右栏仅写图中看不出的机制/口径，不复读图中已有数字 |
| `ui.editorial_split` | L2–L3 | **Light–Medium** | 非对称双栏将 1–5 条精炼论点与一幅概念机制图并置（高编辑杂志质感） | 严格数据核数页改 `annotated_figure` + 图表/表 |
| `ui.spot_card_grid` | L2–L3 | **Medium** | 2–4 列等高网格承载风格统一的概念微插画 + 原生短论点（营销/主题页） | 严肃数据/预算核对页慎用装饰微插画 |
| `ui.hero_backdrop` | L3 | **Heavy** | 封面、章节愿景或重大转型锚点页（满幅无损氛围原画 + WCAG AA 文本校验） | 严禁用于正文分析页 |
| `ui.template_design` | Adaptive | **Adaptive** | 原地调用 19 套非重叠精选页面版式（封面/目录/章节/图文多列），继承当前配色 | 复杂论证优先用参数化主图示与 68 种 FT 图表 |

---

## 四、经典文献索引（References）

1. **Bertin, J. (1967 / 1983).** *Semiology of Graphics: Diagrams, Networks, Maps*. University of Wisconsin Press.
2. **Tufte, E. R. (1983 / 2001).** *The Visual Display of Quantitative Information* (2nd ed.). Graphics Press.
3. **Larkin, J. H., & Simon, H. A. (1987).** "Why a Diagram Is (Sometimes) Worth Ten Thousand Words." *Cognitive Science*, 11(1), 65–100.
4. **Engelhardt, Y. (2002).** *The Language of Graphics: A Framework for the Analysis of Syntax and Meaning in Maps, Charts and Diagrams*. University of Amsterdam.
5. **Moody, D. L. (2009).** "The 'Physics' of Notations: Toward a Scientific Basis for Constructing Visual Notations in Software Engineering." *IEEE Transactions on Software Engineering*, 35(6), 756–779.
6. **Tversky, B. (2011).** "Visualizing Thought." *Topics in Cognitive Science*, 3(3), 499–535; *Mind in Motion* (2019).
