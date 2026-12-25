# 业务发现的六维正交第一性原理（BD Six-Axis Orthogonal Model）

> 与其针对单一败案不断追加非正交的“场景硬编码补丁”（如给预算立项单写“前世今生”、给某张表里的黑话单写“术语反问”、给特定会议单写“立项会与采购会隔离”——补丁越多越互相冲突且换一个业务场景即失效），不如沿用与《语域句法画像（register-syntax-profiles.md）》完全同构的第一性原理方法论：**任何业务发现与汇报前置调查，本质上都是在「信息不对称」与「有限组织管辖权」约束下，构建一份证据充分、利益独立、听众可决的论证。** 这一过程可严格分解为六个彼此线性独立（正交）的认识与治理控制轴（$\mathcal{B} = (e_1, e_2, e_3, e_4, e_5, e_6)$），所有具体场景的规范都是对象在该六维空间上的自然投影。

---

## 一、六维正交控制轴与经典文献依据（Constructive 6-Axis Model）

| 正交维度 | 核心控制问题（线性独立基向量） | 学术与实务文献根基 | AI 默认退化态（低熵陷阱） | 优秀发现者建设性目标态（高信号） |
|---|---|---|---|---|
| **$e_1$ 管辖权与对话场域**<br>*Jurisdiction & Dialogue Boundary* | **本场谁在什么授权层级上决定什么？哪些是上位既定前提，哪些应下放下游执行？** | 古典争点论第五争点 *Translatio*（Hermagoras / Cicero）；Douglas Walton (1998) *The New Dialectic*（对话类型与**非法对话切换 Illicit Dialectical Shift**）；Howard & Spetzler (2016) *Decision Hierarchy*（上位 Policy / 本场 Focal / 下游 Deferred 三层切分）；HM Treasury *Five Case Model* 与 Cooper *Stage-Gate* | **场域越界与对话错切**：① 把下游执行/招采合规/研发实现拉进上游立项或产品发现会主线；② 把 *Information-Seeking*（说明/同步会）强行篡改为 *Deliberation*（事事硬加拍板页） | 先锁死 **对话类型** 与 **三层决策层级**：上位 Policy 声明为既定边界不复议；本场 Focal 独占正文主线；下游 Deferred（如预算后的采购/开发实现）只留 1 句交接或沉入 Backup |
| **$e_2$ 争点序位与因果时序**<br>*Stasis Ordering & Counterfactual Continuity* | **在提出行动/预算（Policy）之前，事实、定义、价值与“不做会怎样”的反事实基线是否已闭合？** | 经典争点论（Hermagoras / Cicero；Fahnestock & Secor 1988, 2004 *Stasis Theory*：**Fact → Definition → Quality/Value → Policy** 严格偏序）；Judea Pearl (2000, 2018) *Ladder of Causation*（反事实基线 $P(y \mid do(x))$ vs Do-Nothing）；James Woodward (2003) *Interventionism*；唯物辩证法过程观（$t_{-1} \to t_0 \to t_{+1}$） | **跳阶直奔政策/方案 + 静态快照盲视**：一拿到报价单或方案草稿就直扑 Stasis 4（价格/功能），跳过听众尚未知晓的 Stasis 1–3（对象是什么、从哪来、现在谁用/多大盘子、不做会断哪） | 依听众既有共识补齐 **争点闭环与历时因果链**：先立事实存在与历史来路（$t_{-1}$）→ 现时运行规模与主要矛盾（$t_0$）→ 不干预的反事实后果（$t_{+1}^{\text{BAU}}$）→ 再切入干预方案与投入值不值（$do(X)$） |
| **$e_3$ 推理桥梁与证据拉取**<br>*Warrant Validity & Active Evidence Pull* | **目标主张（Claim）所需的推理桥梁（Warrant）究竟要求什么证据 $E_{\text{req}}$？缺口 $\Delta E$ 的信息价值是否大于零？** | Stephen Toulmin (1958) *The Uses of Argument*（Claim–Grounds–Warrant–Backing–Qualifier–Rebuttal 六元结构与**桥梁类型适配**）；Ronald A. Howard (1966) *Value of Information (VoI / EVPI)*；Dijkstra 最弱前置条件 / GSN *Proof Obligation* | **路灯效应 / 喂什么吃什么（Material-Driven Myopia）**：只围绕用户随手丢进来的文件（如几张报价单）编故事；或用错配桥梁偷换概念（拿比价低证明该立项、拿省工时直接等同省现金、拿新增营收等同净利润） | 执行 **逆向桥梁差集（$\Delta E = E_{\text{req}}(C, W) \setminus E_{\text{avail}}$）**：从目标主张和有效 Warrant 倒推最小必要证据集；凡 $\text{VoI} > 0$（查清即可翻转结论）的关键缺失台账，主动向用户列单索要或登记条件化 `open_forks` |
| **$e_4$ 认识独立性与利益隔离**<br>*Epistemic Independence & Source Incentives* | **每份来源在「观测保真度（L1–L4）」与「利益独立性（无冲突 vs 利益相关）」二维坐标上处于什么位置？** | Michael Jensen & William Meckling (1976) *Principal-Agent Theory*（信息不对称与代理激励背离）；COSO (2013) *Internal Control — Segregation of Duties & Specification Independence*；Alvin Goldman (1999) *Social Epistemology*；Walton *Position-to-Know & Bias CQ* | **利益相关源污染独立基准（Epistemic Contamination）**：① 把未核验的 L3 口述/AI 纪要升格为事实；② 把有直接商业利益的乙方报价单人天/拆项、外部厂商白皮书或单方诉求直接拿来定义甲方需求范围与审计基准 | 建立 **二维来源信任矩阵（保真度 `L1–L4` × 利益独立性）**：未核 L3 禁入 `known_facts`；**利益冲突源**（投标方/受益方）只能作为“待检验的商业报价或单方主张”，**严禁充当委托方的独立需求定义、工作量基线或中性背书** |
| **$e_5$ 共同语境与知识梯度修复**<br>*Common Ground & Epistemic Gradient Repair* | **材料中存在哪些 $K^+$（业务方）与 $K^-$（AI / 听众）不共享的黑箱局部符号，需要向内反问修复、向外平实转译？** | Herbert H. Clark & Susan E. Brennan (1991) *Grounding in Communication*（*Communal vs Local Common Ground* 与 *Grounding Criterion*）；John Heritage (2012) *Epistemics in Action*（$K^+/K^-$ 知识领地、认识梯度与**对话修复 Repair**）；Michael Polanyi (1966) *The Tacit Dimension*（隐性知识）；H.P. Grice (1975) *Maxim of Manner* | **虚假共识与黑箱术语鹦鹉学舌（Illusory Grounding）**：AI 身处 $K^-$ 却装作 $K^+$（认识地位与姿态错配），原样复读表里看不懂的内部枚举、简称、口径拐点，既错失隐性业务价值，又让领导满头雾水 | 执行 **双向知识梯度扫描**：① **向内修复（用户 $K^+ \to$ AI $K^-$）**：凡影响 Stasis 2（定义）或 Stasis 3（价值）的局部黑箱枚举、内部代码或政策切分时点，纳入 ≤3 问预算反问业务定义与真实价值；② **向外转译（汇报方 $K^+ \to$ 听众 $K^-$）**：进入成稿前全部转译为听众共同语境的平实业务语言 |
| **$e_6$ 最优相关性与颗粒度分层**<br>*Optimal Relevance & Abstraction Stratification* | **哪些信息放主片、哪些沉 Backup、哪些剔除，才能令本场听众的 $\frac{\text{认知效应}}{\text{加工成本}}$ 最大化？** | Dan Sperber & Deirdre Wilson (1986, 1995) *Relevance Theory*（$\text{Relevance} \propto \frac{\text{Cognitive Effect}}{\text{Processing Effort}}$）；Herbert A. Simon (1955, 1971) *Bounded Rationality & Attention Economy*；Nelson Cowan (2001) / George Miller (1956) *Working-Memory Chunking*（$4\pm 1$ / $7\pm 2$ 组块上限）；Barbara Minto *Pyramid Principle* | **扁平颗粒度倾倒（Flat Granularity Dumping）**：把调度员/明细账级别的原始维度（逐小时频次、几十个碎部门、逐行算术底稿）平铺到高层主片，加工成本暴涨而对主判断的认知增益为零 | 执行 **受众三层抽象分流**：① **主片层（Main）**：只留改变判断的聚合结构与主要矛盾（高基数维度按工作记忆上限收束为 Top-$k$ + 举例化 `Others`）；② **备查层（Backup）**：三阶推导底稿、明细现金流、原始对账表与异常注记；③ **剔除层**：既不支撑主张也不回应阻断追问的操作级噪音 |

---

## 二、为什么这六轴彻底取代“场景硬编码”？（正交性与推论证明）

检验一套第一性原理是否真正消除硬编码，标准只有一个：**此前零散写死的业务补丁，能否全部作为这六条公理的纯逻辑推论（Corollaries）自然推出，且无需任何具体行业词或单案名称？**

| 曾被迫硬编码的特例规则 | 它在六维正交空间中的本质推导（零硬编码） |
|---|---|
| *“立项/预算类必须写前世今生（是什么 → 历史 → 规模/现金流 → 不投会断哪）”* | **$e_2$（争点序位 + Pearl 反事实基线）的直接推论**：听众对目标对象缺乏共享背景时，任何 *Policy* 申请（Stasis 4）必须先闭合 *Fact / Definition / Quality*（$t_{-1} \to t_0 \to t_{+1}^{\text{BAU}}$），不限于 IT 运维预算，对并购、裁撤、新产品、组织调整同样成立。 |
| *“立项会 vs 采购会硬隔离（盖章/税率/PO 不入立项主线）”* | **$e_1$（管辖权 *Translatio* + 决策层级 + Five Case Model）的直接推论**：立项/预算审批属于 Strategic/Economic/Financial 闸门，合同/税率/PO 属于下游 Commercial 闸门（Deferred）。**对称性检验**：若本场本身就是招采定标会，则预算立项变为上位 Given，报价/税率/合同条款立即合法进入 Focal 主线。 |
| *“Mode PM 严禁越界研发实现（DDL/K8s/人天）”* | **同样是 $e_1$（决策层级切分）的直接推论**：产品发现闸门的 Focal 是需求真伪与经济可行性，技术实现与架构选型属下游 Deferred 工程层，无须单写一条孤立禁令。 |
| *“不给说明/预案类汇报硬加决策页”* | **同样是 $e_1$（Walton 对话类型边界）的直接推论**：把 *Information-Seeking* 对话硬改成 *Deliberation* 属于典型的**非法对话切换（Illicit Shift）**。 |
| *“若用户只丢报价单，必须主动索要全年人次/部门使用数据”* | **$e_3$（Toulmin Warrant 适配 + Howard VoI 逆向差集）的直接推论**：投资/续费主张的 Warrant 是“业务价值与断保风险”，报价单仅构成“比价选择”的 Grounds；逆向求差 $\Delta E = E_{\text{req}} \setminus E_{\text{avail}}$ 自动暴露业务价值证据缺口。 |
| *“内部降本工时≠现金；外部变现营收≠利润”* | **同样是 $e_3$（Toulmin Warrant 有效性）的直接推论**：从“释放工时”跳到“净省现金”缺“编制/外包刚性支出下降”的 Warrant；从“新增营收”跳到“边际利润”缺“扣除获客与交付变动成本”的 Warrant。 |
| *“严禁拿单一乙方报价单人天定义甲方工作量”* | **$e_4$（委托—代理利益冲突 + COSO 规格独立性）的直接推论**：投标方是利益冲突源（Conflicted Agent），其报价拆项只能作为待审 Commercial Offer，绝不能充当甲方独立需求规格（Specification）。 |
| *“识别表里 `错时生产/西上海S/线下销账` 等专词反问用户”* | **$e_5$（Clark 共同语境 + Heritage $K^+/K^-$ 认识梯度修复）的直接推论**：任何高 VoI 局部黑箱符号（不限于这几个词，包括政策切换日、内部代号、财务缩写）都会制造知识梯度断层，必须向内 Repair、向外转译。 |
| *“预算汇报不放调度员级逐小时图；部门多时取 Top 6 + Others”* | **$e_6$（Sperber-Wilson 相关性理论 + Cowan/Miller 工作记忆组块上限）的直接推论**：超出受众决策抽象层的明细只增加工成本、不增认知效应；高基数类目超 6 项须组块收敛。 |

---

## 三、五大典型业务发现场景的六维正交装配表（Projection Matrix）

| 场景原型 | **$e_1$ 管辖与对话类型** | **$e_2$ 争点与反事实主线** | **$e_3$ 核心 Warrant 与必拉证据** | **$e_4$ 独立性隔离红线** | **$e_5$ 高杠杆知识修复点** | **$e_6$ 主片 vs Backup 分层** |
|---|---|---|---|---|---|---|
| **1. 立项 / 预算 / 续费审批**<br>*Authorization Gate* | **Deliberation**（Strategic + Economic + Financial）；下游招采/合同/PO 为 Deferred | Stasis 1→3（对象与来路 → 现时覆盖/体量 → 不投断保反事实）→ Stasis 4（预算值不值） | **价值/风险—成本桥**：缺业务体量/受众/频次台账时主动向用户拉取，不拿报价单代偿 | 甲方需求范围严格源自甲方台账，**与乙方报价人天硬隔离** | 内部业务/班次/结算枚举、免费转付费拐点、历史口径边界 | **Main**：覆盖格局 + 职责清单 + 报价性价比；**Backup**：月度现金流、Top 明细、三阶算术底稿 |
| **2. 策略进展 / 经营管控**<br>*Operating Review* | **Information-Seeking / Inquiry**；除非议程要求，**零强加决策页** | 政策前基线（$t_{-1}$）→ 干预机制（$do(X)$）→ 生效后实测分布（$t_0$）→ 未来压力预案（$t_{+1}$） | **分布/因果效应桥**：必核政策切换日、真实生效分母与前后同口径对照 | 系统运行日志 `L1` 优先于口头纪要 `L3` | 合同生效日 vs 试用期、统计分位词转平实业务语、政策专名解释 | **Main**：重尾分布/趋势变化 + 机制；**Backup**：跨单位换算与多步推导底稿 |
| **3. 故障复盘 / 转化诊断**<br>*Postmortem Inquiry* | **Inquiry**（查真因与系统防呆，禁滑向 *Eristic* 甩锅争吵） | Fact（偏差量）→ Definition（表象 vs 根因）→ Quality（影响面）→ Policy（防复发机制） | **因果排除桥**：用对照样本/时间序列证伪假因，拉取竞争解释的区分证据 | 交叉核对当事方口述与独立系统日志/审计轨迹 | 内部报错码、跨班交接隐性口径、异常状态标记定义 | **Main**：瓶颈归因与占比聚焦；**Backup**：逐单核查台账与完整故障时间线 |
| **4. 独立产品与机会发现**<br>*Mode PM Discovery* | **Product Opportunity Gate**；研发架构/DDL/API/工期一律 Deferred | 把用户提出的候选方案（Stasis 4）**降格回假说**，先证 Stasis 1–3（真实卡点与不改代价） | **经济真伪桥**：工时 $\neq$ 现金（核编制/外包减少）；营收 $\neq$ 利润（扣获客与交付成本） | 剥离内部发起方乐观估算与厂商宣传白皮书，单列多方冲突 | 部门局部例外规则（`contextual_deltas`）与公司红线边界 | 每轮 **≤3 个 $\text{VoI}>0$ 翻转问句**；用户不知即锁 `open_forks`，延后功能细节 |
| **5. 招采定标 / 商务谈判**<br>*Commercial Sourcing* | **Negotiation / Commercial Gate**（上位立项与预算为 Given；比价/条款/税率/SLA 为 Focal） | 合规门槛（Fact/Definition）→ 综合性价比与风险分担（Quality）→ 授标建议（Policy） | **商务可比桥**：同范围、同税率、同 SLA 口径下的总拥有成本（TCO）对照 | 独立标底/需求规格与各投标方报价分列，核查围标/锁定条款 | 含税/可抵扣税口径、质保与免维边界、隐性增项条款 | **Main**：同口径比价矩阵 + 风险条款；**Backup**：各家盖章报价原件与明细清单 |

---

## 四、经典文献索引（References）

1. **Toulmin, S. E. (1958).** *The Uses of Argument*. Cambridge University Press.
2. **Fahnestock, J., & Secor, M. (1988).** "The Stases in Scientific and Literary Argument." *Written Communication*, 5(4), 427–443; *A Rhetoric of Argument* (3rd ed., 2004).
3. **Walton, D. N. (1998).** *The New Dialectic: Conversational Contexts of Argument*. University of Toronto Press; Walton, Reed & Macagno (2008), *Argumentation Schemes*.
4. **Howard, R. A. (1966).** "Information Value Theory." *IEEE Transactions on Systems Science and Cybernetics*, 2(1), 22–26; **Spetzler, C., Winter, H., & Meyer, J. (2016).** *Decision Quality: Value Creation from Better Business Decisions*. Wiley (Decision Hierarchy & Appropriate Frame).
5. **HM Treasury (2018 / 2022).** *Guide to Developing the Project Business Case: Better Business Cases (Five Case Model)* & *The Green Book*.
6. **Pearl, J. (2000, 2018).** *Causality* / *The Book of Why* (Ladder of Causation & Counterfactuals); **Woodward, J. (2003).** *Making Things Happen: A Theory of Causal Explanation*. Oxford University Press.
7. **Jensen, M. C., & Meckling, W. H. (1976).** "Theory of the Firm: Managerial Behavior, Agency Costs and Ownership Structure." *JFE*, 3(4); **COSO (2013).** *Internal Control — Integrated Framework* (Segregation of Duties & Specification Independence).
8. **Clark, H. H., & Brennan, S. E. (1991).** "Grounding in Communication." In *Perspectives on Socially Shared Cognition*; **Heritage, J. (2012).** "Epistemics in Action: Action Formation and Territories of Knowledge." *Research on Language and Social Interaction*, 45(1), 1–29; **Polanyi, M. (1966).** *The Tacit Dimension*.
9. **Sperber, D., & Wilson, D. (1986, 1995).** *Relevance: Communication and Cognition*. Blackwell; **Simon, H. A. (1971).** "Designing Organizations for an Information-Rich World"; **Cowan, N. (2001).** "The Magical Number 4 in Short-Term Memory." *BBS*, 24(1).
