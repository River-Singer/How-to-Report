# HTR 数学模型与视觉认知研究报告（阶段一：M00–M02）——视觉语义编译器、语义空间与资产适用性可行域

## 摘要

本报告系统梳理并形式化解读 `How-to-Report`（HTR）视觉表达决策优化的前三个奠基阶段：**M00 视觉语义编译器（Visual Semantic Compiler, VSC）**、**M01 视觉语义空间（Visual Semantic Space）**与**M02 视觉资产适用性模型（Asset Suitability & Feasibility）**。针对 HTR `v0.34.0`/`v0.35.0` 现有路由引擎以线性关键词评分替代语义准入、把「相关性（AssociatedWith）」误作「适用性（Applicable）」、并导致泳道图稀疏对角线滥用与房型图假屋顶滥用等核心病灶，本文提炼了三图分离（Business Graph / Argument Graph / Narrative Graph）、Kleene 强三值逻辑（`True / False / Unknown`）非补偿可行域筛选、听众问题集合驱动的表达义务（Representation Obligation, RO）与任务等价压缩、图论泳道占用率与认知任务判据、Gentner 结构映射战略屋谓词，以及基于集合覆盖（Set Cover）与硬门控掩码 Softmax 的组合优化框架。研究结论为 HTR 下一代“硬约束托底 + 可扩展知识合同 + 创作自由”架构奠定了形式逻辑与数学基石。

---

## 正文

### 1. M00：现有路由算法的静态诊断与视觉语义编译器（VSC）范式

#### 1.1 线性关键词评分模型的四重结构性缺陷

对 HTR `presentation_visual_router.py`（基线 `b23503f` v0.34.0 及 v0.35.0 候选资产基线：50 UI 积木 + 19 套页面模板 + 68 种 FT 图表 = 137 项资产）的静态审计表明，现有选型算法本质上是一个**补偿式线性关键词加权评分模型**：

$$S(v) = \sum_{k \in K_v} w_k \, \mathbb{I}(k \in T) + B_{\text{shape}} + B_{\text{dimension}} - P_{\text{repetition}}$$

其中 $v$ 为视觉资产，$T$ 为页面意图文本，$B_{\text{shape}}=+9$ 为数据形态加分，$B_{\text{dimension}}=+6$ 为维数加分，$P_{\text{repetition}}=5.5$ 为相邻页重复罚分。典型源码权重如泳道图（跨部门 `+7`、交接 `+6`、审批流 `+6`、权责 `+5`）、战略屋（顶层目标 `+7`、三大抓手 `+6`、底座 `+2.5`）、横评矩阵（多维对比 `+10`、方案对比 `+7`）。

该模型存在四个根源性缺陷：
1. **补偿式错误**：关键词数量可轻易抵消核心语义前提的缺失（违反决策科学 ELECTRE 非补偿原则）；
2. **反模式不参与剪枝**：`anti_pattern` 仅在推荐后作为文本建议返回，未转化为准入过滤谓词；
3. **污染回退池**：零命中回退池包含强语义前提资产（如 `house_pillars`、`dimension_compare`、`fork_paths`）；
4. **机械多样性惩罚**：相邻页重复罚分破坏了跨页同构比较（如连续三页同口径对比三个车型成本或 `Small Multiples` 比较序列）。

从形式逻辑看，现有算法把统计上的**相关性** $\operatorname{AssociatedWith}(x, y)$ 误当作了表达上的**适用性** $\operatorname{Applicable}(x, y)$。

#### 1.2 VSC 四段式编译流水线与三图分离原则

借鉴 Mackinlay（APT, 1986）、Munzner（Nested Model, 2009）、Draco（Moritz et al., 2018）、Cognitive Fit（Larkin & Simon, 1987）与修辞结构理论（RST, Mann & Thompson），VSC 将视觉决策从“关键词查模板”升级为四段式编译架构：

1. **Semantic Abstraction（语义抽象）**：从 DAE（业务事实、论点、证据、受众、证明义务）抽取三张相互引用但不混用的关系图：
   - **Business Graph（客观业务多图/超图）** $G = (V, E, H)$：描述现实世界的对象、时序、调用、交接、包含、依赖、权责与 `AND/OR/XOR` 超边，每条关系带来源版本与认识状态 `observed / inferred / hypothesis / unknown`；
   - **Argument Graph（论证图）** $A$：描述支持、限定、反证、推导根据（warrant）与条件结论；
   - **Narrative Graph（修辞叙事图）** $N$：描述背景、转折、让步、递进、解释、收口等组织听众理解的修辞结构。
   - *核心纪律*：客观业务关系、论证关系与修辞关系处于不同层次，绝不共用单一 `relation_type` 枚举（例如修辞上的“虽然开发完成，但测试未通过，因此不建议上线”表达让步与转折，其客观业务关系却是上线准入条件未满足，最适表达是准入闸门而非 As-Is/To-Be 推演图）。
2. **Constraint Filtering（非补偿可行域构造）**：优先排除语义前提不成立、数据条件不足或物理容量超限的资产。
3. **Candidate Selection（可行域内选优）**：在合法候选集 $C(x)$ 内，按任务匹配度、信息保真度、认知运算节省与版面容量排序。
4. **Creative Composition & Reverse Semantic Audit（自由创作与逆向语义校验）**：AI 在合法解空间内自主组合或手画 `ui.custom_svg`；PLE 完成确定性几何计算与原生 PPTX 编译；Audit 执行逆向读图验证实际表达的关系是否遗漏或捏造。

#### 1.3 Kleene 强三值逻辑与表达合法性合同

设 $R_p$ 为页面 $p$ 必须表达的关系集合，$E_v$ 为视觉资产 $v$ 可合法编码的关系集合，$C_v(x)$ 为其成立前提谓词，则资产准入的充要边界定义为：

$$R_p \subseteq E_v \quad \land \quad C_v(x) = \text{True}$$

可行候选集合定义为：

$$C(x) = \bigl\{ v \in V \;\big|\; \forall h \in H_v^{\text{req}},\; h(x)=\text{True} \;\land\; \forall f \in H_v^{\text{forbid}},\; f(x)=\text{False} \;\land\; \operatorname{Cap}(x, v)=\text{True} \bigr\}$$

所有条件判定采用 **Kleene 强三值逻辑**（$T / F / U$，缺失字段、空值、类型失配与非有限数均求值为 `Unknown` $U$）：

$$\neg U = U, \quad \operatorname{all}(T, U) = U, \quad \operatorname{all}(F, U) = F, \quad \operatorname{any}(T, U) = T, \quad \operatorname{any}(F, U) = U$$

在规则执行门禁（`visual-policy.json` 54 条规则、`reference_gate.py` 30 合成用例 42/42 断言通过）中，任何求值为 $U$ 的规则输出 `not_assessable`，**严禁静默当作通过或满足**；`require` 失败输出 `block`，`warn_when` 命中输出 `warning`，`review_when` 命中输出 `review`。

对于二维矩阵类组件（`dimension_compare` / `relationship_matrix` / `evidence_table`），建立**带类型映射矩阵合同**：

$$M : X \times Y \to Z$$

要求行轴与列轴各自保持同质 `entity_type / role / grain`，`dimension_compare` 同一行跨对象须共享同一属性、量纲与单位；而“条件 $\to$ 处置 $\to$ 审批”本质是规则分流表（`ui.triage_flow`），不属于正交横评矩阵。

---

### 2. M01：视觉语义空间、表达义务与视觉幻觉的代数建模

#### 2.1 类型化属性语义图与 8 类反混淆关系族

为消除“视觉幻觉（Visual Hallucination，即利用箭头、位置、面积、颜色凭空引入原事实中不存在的顺序、因果或充分条件）”，M01 定义类型化属性语义图：

$$G_s = (N, R, \tau_N, \tau_R, A)$$

并将业务关系划分为 8 个初始关系族，明确每族的**反混淆红线**：
- **时序（Temporal）**：顺序 $\neq$ 因果；
- **依赖（Dependency）**：必要条件 $\neq$ 充分条件；
- **组织（Organizational）**：参与 $\neq$ 担责/拍板；
- **层级（Hierarchy）**：构成包含 $\neq$ 继承或汇报线；
- **论证（Argumentation）**：论据支持 $\neq$ 逻辑证明；
- **数据（Data）**：相关性 $\neq$ 因果性；
- **决策（Decision）**：候选方案 $\neq$ 已拍板结论；
- **变化（Change）**：预测增量 $\neq$ 已兑现事实。

同时引入超边区分多前提合取与析取逻辑：

$$\operatorname{AND}(A, B) \Rightarrow \operatorname{Enabled}(C) \quad \text{vs.} \quad \operatorname{OR}(A, B) \Rightarrow \operatorname{Enabled}(C)$$

#### 2.2 编码—感知—解码复合算子与表达义务（RO）

借鉴 Kindlmann & Scheidegger（2014）的可视化代数设计理论，定义前向视觉编码 $E: S \to V$、听众感知 $P_A: V \to C$ 与语义解码 $D_A: C \to \widehat{S}$，得到端到端认知传递复合算子：

$$\widehat{S} = D_A \circ P_A \circ E(S)$$

再定义针对当前听众任务 $T$ 的**语义投影算子** $S_T = \pi_T(S)$（即“结论前置、少字去噪”的数学本质：优化 $\widehat{S}$ 与 $S_T$ 的一致度，而非堆砌全部原始信息 $S$）。

与 BD 的证明义务（Proof Obligation）相对偶，M01 为视觉层定义**表达义务（Representation Obligation）**，即听众看图必须能够正确回答的关键问题集合 $Q_T = \{q_1, q_2, \dots, q_m\}$。一张图 $D = f(G)$ 满足**完备性（Completeness）与可靠性（Soundness）**双证明义务：

$$\operatorname{RequiredClaims}(G, Q_T) \subseteq \operatorname{RecoverableClaims}(D), \qquad \operatorname{ImpliedMaterialClaims}(D) \subseteq \operatorname{AuthorizedClaims}(G)$$

进而诱导出**任务相关语义等价关系**：

$$G_1 \sim_{Q_T} G_2 \iff \forall q \in Q_T,\quad \operatorname{Ans}(q, G_1) = \operatorname{Ans}(q, G_2)$$

这从数学上将汇报设计切为两层：先用语义等价类与硬约束圈定**绝对不失真的合法空间**，再在等价类内部优化认知成本、美观与版面空间。

#### 2.3 五维语义损失、精确率/召回率与有限布尔幻觉验证实验

定义五类语义失真及复合语义损失（严重失真保持硬约束不可补偿）：

$$L_{\text{semantic}} = \lambda_1 L_{\text{missing}} + \lambda_2 L_{\text{unsupported}} + \lambda_3 L_{\text{direction}} + \lambda_4 L_{\text{type}} + \lambda_5 L_{\text{value}}$$

并定义面向任务必达关系 $R_T$ 与视觉表达关系 $R_V$ 的语义召回率与语义精确率（$K$ 为已核事实与受控推理规则）：

$$\operatorname{Recall} = \frac{|R_T \cap R_V|}{|R_T|}, \qquad \operatorname{Precision} = \frac{|\{r \in R_V : K \models r\}|}{|R_V|}$$

**原型实验验证（PKO 布尔真值表，$2^3=8$ 状态）**：设 $D=$业务决策完成、$F=$外方反馈已收、$O=$允许批准/否决，真实制度仅规定**必要条件** $K: O \Rightarrow (D \land F)$（允许 5 态，违例 3 态）。实验遍历 6 种视觉逻辑编码：仅 $O \Rightarrow (D \land F)$ 实现 0 漏判、0 错排；若图示画成充要条件 $O \Leftrightarrow (D \land F)$，虽无漏判但错误排除了真实合法状态 $(D=1, F=1, O=0)$，程序自动输出该反例交由生成侧修复，直接证明了“仅靠人眼易忽视隐性充分条件幻觉，而形式真值校验可精确定位反例”。

---

### 3. M02：视觉资产适用性、两大专项数学判据与集合覆盖组合

#### 3.1 能力空间、视觉文法与集合覆盖（Set Cover）优化

M02 将视觉资产刻画为能力向量 $c_v = (c_1,\dots,c_k)$，与页面任务需求向量 $d_T = (d_1,\dots,d_k)$ 匹配，并抽象为形式视觉文法 $\mathcal{G} = (\Sigma, N, P, S_0)$（含实体节点、有向边、分组容器、条件门、时间区间、数量编码、二维映射、文字标注 8 类原子算子）。

当单一组件不足以覆盖全部表达义务 $Q_T$ 时，组件组合问题化归为**带覆盖约束的最小成本集合覆盖整数规划（Set Cover ILP）**：

$$\min_{z \in \{0,1\}^n} \sum_{j=1}^{n} c_j z_j \quad \text{s.t.} \quad \sum_{j=1}^{n} a_{ij} z_j \ge 1, \quad \forall i \in \{1,\dots,m\}$$

在 7 组件 $\times$ 6 义务的 $2^7=128$ 组合穷举实验中，四件套组合（泳道+条件门+As-Is/To-Be+脚注）成本为 9，而求解器发现复合业务流+脚注在 100% 满足全部义务下将认知/空间成本降至 **8**。

同时，M02 给出了**硬门控掩码概率选型公式**（连接至 M03），设 $m_i \in \{0,1\}$ 为硬约束与语义校验通过标志：

$$P(v_i \mid x) = \frac{m_i \exp(U_i / T)}{\sum_{j \in V} m_j \exp(U_j / T)}$$

若 $m_i=0$ 则 $P(v_i\mid x)=0$；若 $\sum_j m_j = 0$ 则显式返回无可行解（拒绝强行出图）。

#### 3.2 泳道图稀疏对角线判据（图论 + 认知任务双通道）

对业务活动控制图 $G_p=(V,E)$，每个有效活动 $v$ 绑定责任主体 $a(v)$ 与阶段 $t(v)$，构造 $L \times T$ 二维占用矩阵 $M_{ij} \in \{0,1\}$，计算有效单元格占用率：

$$\rho = \frac{\sum_{i=1}^{L}\sum_{j=1}^{T} M_{ij}}{L \times T}$$

结合图拓扑特征——是否严格单链（`strict_chain`）、并发阶段数 $P$（真实 `AND` 并行）、条件分叉数 $B$、回返边/强连通分量 $R$，以及听众二维职责查表任务 `lane_query_required` 与两级嵌套需求 `nested_lanes_material`——建立诊断规则（`FLOW-02`）：

$$\text{Warn}_{\text{sparse}} \iff (\rho < 0.35) \land \text{strict\_chain} \land (P = 0) \land (R = 0) \land \neg \text{lane\_query\_required} \land \neg \text{nested\_lanes\_material}$$

- **6 步 $\times$ 4 角色单链实验**：$\rho = 6/24 = 25.0\%$（75.0% 空白）。当听众仅需看懂“按什么步骤办、每步谁负责与时效”而无二维交叉查表任务时，触发告警并转向带责任底条的 `ui.step_sequence`；反之若核心任务恰为定位跨主体审批权迁移（`lane_query_required=True`），即使 25% 占用率仍合法放行。需注明 $0.35$ 为待实证校准的初始工程阈值。

#### 3.3 房型图（战略屋）Gentner 结构映射谓词与无屋顶架构 12 视图

依据 Gentner（1983）结构映射理论（类比的有效性取决于**关系同构**而非外观相似），战略屋 `ui.house_pillars` 合法的充要语义前提为：设 $P$ 为支柱集合、$g$ 为可核验顶层目标、$F$ 为共享基础集合，必须同时成立：

$$\forall p \in P,\quad \operatorname{Supports}(p, g) \qquad \land \qquad \exists f \in F,\quad \forall p \in P,\quad \operatorname{Enables}(f, p)$$

（或明确陈述多基础联合支撑机制）。若缺少真实共享底座或仅凭“三大抓手/治理体系”等词汇触发，则构成“假战略屋”，须按 C4 / ArchiMate 视点体系分流至 **12 类一般架构视图**（系统上下文、分层解耦、业务能力地图 `ui.business_capability_map`、多域模块化全景、中心辐射、输入-转换-输出管道、多实体互联、组织权责、纵深防御圈层、价值体系、逻辑分解、真战略屋）。

#### 3.4 68 种 FT 图表工程分层、IBCS 语义与高价值能力缺口

M00/M02 研究对全量 68 种 FT 图表按工程检索优先级重分为 **Tier 1 默认发现（17 种）/ Tier 2 专项分析（27 种）/ Tier 3 有条件使用（24 种）**，引入 IBCS 场景编码（`actual / plan / forecast / prior_actual`）与**有利方向极性**（`favorable_direction = higher | lower | target_band | unknown`，避免成本下降负差额被误标红），并锁定了 P1 级真实能力缺口：**业务能力地图（`business_capability_map`）**、**有限状态转换图（`state_transition`）**、**共享尺度小倍图（`small_multiples`）**、**显式并行汇合网关**与**表内微型可视化**。

---

## 引用

1. Mackinlay, J. (1986). *Automating the Design of Graphical Presentations of Relational Information* (APT). ACM Transactions on Graphics. `doi:10.1145/22949.22950`
2. Munzner, T. (2009). *A Nested Model for Visualization Design and Validation*. IEEE TVCG.
3. Brehmer, M., & Munzner, T. (2013). *A Multi-Level Typology of Abstract Visualization Tasks*. IEEE TVCG. `PMID:24051804`
4. Moritz, D., Wang, C., Nelson, G. L., Lin, H., Smith, A. M., Howe, B., & Heer, J. (2018). *Formalizing Visualization Design Knowledge as Constraints: Actionable and Extensible Models in Draco*. IEEE TVCG. `PMID:30137004`
5. CMU DIG / UW IDL (2023). *Draco 2: An Extensible Platform to Model Visualization Design*. `github.com/cmudig/draco2`
6. Kindlmann, G., & Scheidegger, C. (2014). *An Algebraic Process for Visualization Design*. IEEE TVCG.
7. Larkin, J. H., & Simon, H. A. (1987). *Why a Diagram is (Sometimes) Worth Ten Thousand Words*. Cognitive Science. `doi:10.1111/j.1551-6708.1987.tb00863.x`
8. Mann, W. C., & Thompson, S. A. (1988). *Rhetorical Structure Theory: Toward a functional theory of text organization*. Text.
9. Gentner, D. (1983). *Structure-Mapping: A Theoretical Framework for Analogy*. Cognitive Science. `doi:10.1016/S0364-0213(83)80009-3`
10. Figueira, J., Mousseau, V., & Roy, B. (2005). *ELECTRE Methods*. Multiple Criteria Decision Analysis. `doi:10.1002/mcda.1482`
11. Satyanarayan, A., Moritz, D., Wongsuphasawat, K., & Heer, J. (2017). *Vega-Lite: A Grammar of Interactive Graphics*. IEEE TVCG.
12. OMG (2013/2017). *BPMN 2.0.2 Specification* & *UML 2.5.1 Specification*; The Open Group *ArchiMate 3.1*; Brown, S. *The C4 Model*; IBCS Association *International Business Communication Standards*.
13. 原始内部研究语料：`doc/20261208/responese.md` (L1–L2184) 与 `doc/20261208/HTR-visual-semantic-compiler-research/htr-visual-optimization/` (`research-and-implementation.md`, `visual-policy.json`, `visual-asset-registry.json`, `reference_gate.py`).
