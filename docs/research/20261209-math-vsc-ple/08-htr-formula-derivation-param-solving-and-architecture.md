# HTR 本土数学公式推导、参数求解、飞书案例实测验证与“性能冗余 + 硬托底”架构设计报告

## 摘要

本报告承接阶段一 8 篇理论研究报告（`00`–`07`），面向 `How-to-Report`（HTR `v0.35.0 → v0.36.0`）的真实代码资产、约束体系与近期交付的**飞书 AI 点数配额管控方案（3 页正文案例，含中文与英文两套 `author.json`）**，完成四项核心工程研究工作：（1）推导出适配 HTR 的完整数学决策与排版公式体系，涵盖 Kleene 强三值可行域、受众/上下文交互效用函数、家族归一化层次 Logit、M05 特征误差盒平局认证、跨页同构比较子模豁免及 PLE 确定性数学内核；（2）通过可复现求解脚本 `solve_and_validate_htr_models.py` 在严格强凸箱型约束（K1 + K2）下求得全局唯一最优参数（14 步收敛至投影梯度范数 `8.49e-09`），在独立测试集上验证了上下文交互将合法可行域内权衡 Top-1 从 `74.87%` 提升至 `88.20%`（+13.33 pp）、效用遗憾下降 `80.7%`，并验证了有偏标注下的 K1/K2 保护（装饰权重由错误 `+1.1493` 锁回 `-0.0569`）；（3）在飞书案例第 2–4 页实测了 4 类 `audience_profile`（含极端对抗画像）下的选型与硬托底行为，同时在 HTR 实盘代码中现场复现并攻克了 `150px → 110px` 跨列 Span 假溢出缺陷；（4）提出面向持续演进的**“性能冗余（Extensible Headroom）+ 三层确定性硬托底（Hard Fallback）”**目标架构，系统解答资产库动态增减、BD 持续演进、听众模型（`audience_profile`）参数化预留及本期新增 3 类高频图示（`ui.business_capability_map` / `ui.state_transition` / `ui.small_multiples` + IBCS 语义）的集成方案。

---

## 正文

### 1. 基于 HTR 推导的完整数学公式体系

#### 1.1 非补偿三值语义可行域（VSC Hard Gate Layer）

设当前视觉资产总池为 $\mathcal{V}_t = \mathcal{V}_{\text{ui}} \cup \mathcal{V}_{\text{tpl}} \cup \mathcal{V}_{\text{chart}}$（下标 $t$ 表示资产池随版本动态增减，当前 `v0.35.0` 为 $50+19+68=137$，`v0.36.0` 扩至 $53+19+68=140$，未来任意增删均自动纳管）。对单页语义与结构特征字典 $x_p$，每项资产 $v \in \mathcal{V}_t$ 关联三类规则集合：
- 准入必需规则集 $\mathcal{R}_v^{\text{req}}$（`kind = "require"`）
- 反模式预警规则集 $\mathcal{R}_v^{\text{warn}}$（`kind = "warn_when"`）
- 人工复核规则集 $\mathcal{R}_v^{\text{rev}}$（`kind = "review_when"`）

所有原子谓词均在 **Kleene 强三值代数** $\mathbb{K}_3 = \{T, F, U\}$ 上求值（缺失字段、`null`、类型失配、非有限数均映射为 $U$）。由此定义资产 $v$ 的三态可行域状态函数：

$$\operatorname{Gate}(x_p, v) = \begin{cases}
\text{BLOCK}, & \exists r \in \mathcal{R}_v^{\text{req}},\; \operatorname{eval}_{\mathbb{K}_3}(r, x_p) = F \\
\text{NOT\_ASSESSABLE}, & \neg\text{BLOCK} \;\land\; \exists r \in \mathcal{R}_v^{\text{req}},\; \operatorname{eval}_{\mathbb{K}_3}(r, x_p) = U \\
\text{ADMISSIBLE}, & \forall r \in \mathcal{R}_v^{\text{req}},\; \operatorname{eval}_{\mathbb{K}_3}(r, x_p) = T
\end{cases}$$

可行域 $C(x_p) = \{v \in \mathcal{V}_t \mid \operatorname{Gate}(x_p, v) \ne \text{BLOCK}\}$。其中 `BLOCK` 对应最大熵先验 $p_{0}(v \mid x_p) = 0$，在后续任意打分与受众调制中拥有**零概率绝对屏蔽权**；`NOT_ASSESSABLE` 不静默视为通过，而向调用方显式暴露缺失证据字段清单（供 BD 澄清或人工确认）。

**核心结构化诊断谓词（直接从 HTR `author.json` 图结构计算）**：
1. **稀疏对角线泳道判据（`FLOW-02` / `swimlane_sparse_diagonal`）**：设泳道数 $L$、阶段数 $S$、去重占用格数 $|\mathcal{O}|$、并行阶段数 $P$（同阶段节点数 $>1$ 的阶段数）、返工回边数 $R$（目标阶段 $\le$ 源阶段的有向边数），定义占用率：
   $$\rho = \frac{|\mathcal{O}|}{\max(1, L \cdot S)}$$
   当且仅当满足：
   $$(L \ge 3) \land (S \ge 4) \land (\rho < 0.35) \land \text{strict\_chain} \land (P = 0) \land (R = 0) \land \neg\text{nested\_lanes} \land \neg\text{lane\_query\_required}$$
   时触发 `swimlane_sparse_diagonal` 警告，建议降级为 `ui.step_sequence`（以步骤责任底条保留全部权责，消除 70%+ 空白格浪费）。
2. **战略屋假壳判据（`ARCH-01 / ARCH-02` / `house_pillars_generic_shell`）**：当 `house_pillars` 缺少真实地基/屋顶、地基仅含空泛套话（如无具体子项的“组织保障/文化底座”）或柱子实质为顺序步骤/IT 层次（“步骤一/阶段一/接入层/数据层”）时，触发结构告警并引导转用 `ui.business_capability_map` 或 `ui.layered_architecture`。
3. **原样表单锁死判据（`VERB-01`）**：当页面声明 `verbatim_artifact = True` 或业务明确要求照搬审批单/协议表时，硬性屏蔽 `ui.card_grid` / `ui.process_flow` 等概念抽象积木，锁定 `ui.form_template`。

#### 1.2 可扩展上下文 + 听众模型交互效用函数

针对 HTR 未来同时面对 **BD 上下文演进** 与 **听众模型量化** 的需求，定义解耦的三段式双线性效用函数：

$$U(x_p, b, a, v) = \underbrace{\theta_0^\top \phi(v)}_{\text{基础资产质量}} + \underbrace{c_{\text{bd}}(b)^\top W_{\text{bd}} \phi(v)}_{\text{BD 上下文调制}} + \underbrace{\operatorname{clip}\bigl(\alpha(a), -1, 1\bigr)^\top W_{\text{aud}} \phi(v)}_{\text{听众模型参数调制}} - \underbrace{\lambda_{\text{warn}} \, \omega_{\text{warn}}(x_p, v)}_{\text{软反模式罚项}}$$

其中：
- **视觉资产能力向量** $\phi(v) \in [0, 1]^5$：依次为 `[semantic_fit, scan_clarity, precision_lookup, compactness, decor_redundancy]`；
- **听众模型参数向量** $\alpha(a) \in [-1, 1]^k$：当前规范化为 3 维主因子（可随时无痛扩维，见第 4.3 节）：
  - $\alpha_1$ = `time_pressure`（时间压迫度 / 速览倾向：$+1$ 高管 10 秒扫读，$-1$ 充裕研读）；
  - $\alpha_2$ = `audit_precision`（明细核验与表格/矩阵查表偏好：$+1$ 财务/IT 审计精查，$-1$ 宏观定性）；
  - $\alpha_3$ = `risk_governance`（合规/风险厌恶与边界显性化倾向：$+1$ 治理评审，$-1$ 探索头脑风暴）；
- **安全托底裁剪（Polytope Clamping）**：无论外部传入多极端的听众性格参数，运行时强制 $\tilde{\alpha} = \operatorname{clip}(\alpha(a), -1, 1)$，配合 K1 顶点单调性约束，保证基础语义契合权重在 $[-1, 1]^k$ 全部 $2^k$ 顶点上恒为正、装饰冗余权重恒非正；
- **零偏中性退化**：当不提供 `audience_profile` 或 `bd_context` 时，$\alpha(a) = \mathbf{0},\ c_{\text{bd}}(b) = \mathbf{0}$，模型无缝退化为纯净确定性基线 $\theta_0^\top \phi(v) - \lambda_{\text{warn}}\omega_{\text{warn}}$。

#### 1.3 家族归一化层次 Logit（消灭红巴蓝巴 IIA 稀释）

为支撑视觉资产库持续增减而不扭曲路由均衡，按视觉家族 $g \in \mathcal{G}$（`flow / hierarchy / matrix / comparison / chart / form / structural`）执行两阶段 Nested Logit，家族包容值（Inclusive Value）采用**规模不变的对数均值指数（Log-Mean-Exp）**：

$$I_g(x) = \tau \ln \!\left(\frac{1}{|C_g(x)|} \sum_{v \in C_g(x)} \exp\!\bigl(U(x, v) / \tau\bigr)\right), \qquad P(g \mid x) = \frac{e^{I_g(x) / T}}{\sum_{g'} e^{I_{g'}(x) / T}}$$

$$P(v \mid x) = P(g(v) \mid x) \cdot \frac{\exp(U(x, v)/\tau)}{\sum_{v' \in C_{g(v)}(x)} \exp(U(x, v')/\tau)}$$

由于分母显式除以家族可行资产数 $|C_g(x)|$，向某家族新增任意数量同质变体时，该家族的总选中概率**严格保持不变**。

#### 1.4 M05 特征误差盒平局认证（把合理自由交还给创作）

设资产特征估计存在有界误差 $|d_j - \widehat{d}_j| \le b_j$（默认 $b_j = 0.04$），在当前有效权重 $\theta_{\text{eff}} = \theta_0 + W^\top c$ 下，第一名与第二名合法候选的最坏情况支配裕度为：

$$\Delta U_{\min}(v_{(1)}, v_{(2)}) = \bigl(U(v_{(1)}) - U(v_{(2)})\bigr) - \sum_{j=1}^{5} |\theta_{\text{eff}, j}| \, b_j$$

- 若 $\Delta U_{\min} > 0$：**严格认证胜出（Certified Strict Dominance）**，引擎强烈推荐 $v_{(1)}$；
- 若 $\Delta U_{\min} \le 0$：二者落入**误差盒平局区间**，路由显式标记 `author_discretion_tie = True`，允许 AI 结合整稿节奏自主选择，杜绝“为了 0.05 分差距死锁模板”。

#### 1.5 整稿子模组合优化与同构比较豁免

对 $M$ 页整稿分配序列 $S = (v_1, \dots, v_M)$：

$$F(S) = \sum_{p=1}^{M} U(x_p, v_p) - \sum_{p=2}^{M} \lambda_{\text{rep}} \, \mathbb{I}(v_p = v_{p-1}) \cdot \bigl(1 - \mathbb{I}(\text{group}(p) = \text{group}(p-1) \ne \varnothing)\bigr) + \sum_{p=2}^{M} \beta_{\text{series}} \, \mathbb{I}(\text{group}(p) = \text{group}(p-1) \ne \varnothing \land v_p = v_{p-1})$$

当连续页面声明同一 `comparison_group_id`（例如三页同口径对比三个产线/部门预算）时，相邻重复罚分自动归零并给予同构一致性加分，彻底修复旧路由机械惩罚同构比较的缺陷。

#### 1.6 PLE 确定性几何内核核心公式

1. **跨列 Span 极小宽度前缀和 DAG 最长路径 $O(c + s)$**：
   $$P_0 = 0, \qquad P_v = \max\!\Bigl(P_{v-1} + l_{v-1},\; \max_{(u, v, r) \in E_{\text{span}}} (P_u + r)\Bigr), \qquad w_j^* = P_{j+1} - P_j$$
2. **字典序支配 DP Pareto 排序 $O(d C^2)$**：按最小化目标字典序排好序后：
   $$\operatorname{rank}(j) = 1 + \max_{i < j,\; x^{(i)} \prec x^{(j)}} \operatorname{rank}(i)$$
3. **自适应矩形并集面积**：`len(boxes) < 96` 走轻量扫描线，`len(boxes) >= 96` 走坐标压缩线段树 $O(n \log n)$；
4. **单遍 Grid 索引 $O(m + r + c)$** 与 **Fenwick 树双层交叉计数 $O(e \log v + v)$ + 最优快照 + 有界邻接交换**；
5. **坐标压缩最大空矩形（MER）单调栈 $O(PQ)$**：精确输出页面最大未占用空白区占比，用于视觉失衡诊断遥测。

---

### 2. 强凸约束参数求解与实证结果（`solve_and_validate_htr_models.py`）

在纯 `numpy` 环境下实现带箱型投影（K1 知识边界：$\theta_{0,0..3} \in [0, 4],\ \theta_{0,4} \in [-4, 0],\ W_{:,4} \le 0$）与锚点先验（K2）的 **Projected Barzilai–Borwein（PBB）+ Armijo 线搜索求解器**，在 3,000 组训练对与 1,500 组严格隔离测试对（杜绝 M06 训练/测试泄漏）上求得全局唯一最优解：

- **收敛性能**：仅 **14 次迭代** 即收敛，最终目标值 `0.55718238`，投影梯度范数 **`8.49e-09`**（Lipschitz 理论上界 `0.0544`）；
- **8 顶点单调性认证**：在 $[-1, 1]^3$ 全部 8 个极端听众角点上，最小有效语义契合权重为 **`+1.4830 > 0`**，最大有效装饰冗余权重为 **`-0.7558 < 0`**，**100% 通过单调性硬认证**。

#### 2.1 求得的最优参数表

| 参数向量 / 矩阵 | `semantic_fit` | `scan_clarity` | `precision_lookup` | `compactness` | `decor_redundancy` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **基础权重 $\hat{\theta}_0$** | **+1.8739** | **+0.8574** | **+0.8703** | **+0.7058** | **-1.1109** |
| **交互行 $\hat{W}_1$（`time_pressure`）** | +0.0988 | **+0.2473** | **-0.3427** | **+0.4242** | -0.1050 |
| **交互行 $\hat{W}_2$（`audit_precision`）** | -0.0405 | **-0.4651** | **+0.6839** | -0.1542 | -0.0651 |
| **交互行 $\hat{W}_3$（`risk_governance`）** | **+0.2516** | +0.0622 | +0.0906 | -0.0163 | **-0.1849** |

#### 2.2 独立测试集精度、偏置防护与 IIA 实测对比

| 实验评测维度 | 对照基线 | 本研究方案 | 量化提升 |
| :--- | :--- | :--- | :--- |
| **VSC 30 组合成政策回归** | — | Kleene 强三值引擎 | **42 / 42 断言全通** |
| **合法可行域内权衡（Held-out）** | 固定全局 BT：`74.87%` Top-1 / Regret `0.11095` | **上下文+受众 BT：`88.20%` Top-1 / Regret `0.02140`** | **+13.33 pp / 遗憾 -80.7%** |
| **全随机配对（Held-out）** | 固定全局 BT：`89.93%` / Regret `0.03434` | **上下文+受众 BT：`93.80%` / Regret `0.01049`** | **+3.87 pp / 遗憾 -69.5%** |
| **有偏标注攻击（装饰偏置 `+3.0`）** | 无约束 `free`：`70.80%` / 误学 $w_4 = +1.1493$ | **K1+K2 约束：`84.87%` / 锁住 $w_4 = -0.0569$** | **+14.07 pp / 遗憾 -68.1%** |
| **IIA 稀释测试（+3 / +9 同族变体）** | 扁平 Softmax：概率歪曲至 `80.00%` / `90.91%` | **家族归一化 Nested Logit：恒为 `50.00%` / `50.00%`** | **完全免疫资产扩增稀释** |
| **跨页同构比较（3 页同组对比）** | 机械重复罚分：错误强制换图（`2.42 > 1.90`） | **同构豁免子模目标：保持统一视觉（`3.30 > 1.92`）** | **修复跨页割裂缺陷** |

---

### 3. 近期飞书 AI 点数配额管控方案 PPT 真实案例验证

脚本直接解析 `case-handoff/20261208-feishu/` 下近期交付的**中文 rev 4** 与**英文 rev 4** 两套真实 `author.json`，并叠加 4 类 `audience_profile` 进行端到端验证：

#### 3.1 真实稿件自动诊断实测

| 页面 | 中文 r4 原用积木 | 英文 r4 现用积木 | 本轮数学编译器自动诊断结果 |
| :--- | :--- | :--- | :--- |
| **Slide 2 限额规则与四类分级** | `dimension_compare`（被用户指出横纵不正交） | `triage_flow` | **`BLOCK[MAT-01]`** 精确拦下 `dimension_compare` 与 `house_pillars`；合法可行域中 `ui.triage_flow` 居首 |
| **Slide 3 六步配额调整流程** | `swimlane_flow`（4 泳道 × 6 阶段 = 24 格，仅 6 格占用） | `swimlane_flow`（同结构） | 实测 $\rho = \mathbf{0.25} < 0.35,\ \text{strict\_chain}=\text{True},\ P=0,\ R=0$ → **`WARN[FLOW-02]` 精确捕获稀疏对角线**，主推 `ui.step_sequence` |
| **Slide 4 审批申请表单模板** | `custom_svg`（旧版手写） | `form_template`（`verbatim_artifact=true`） | **`BLOCK[VERB-01]`** 硬锁 `ui.form_template`，杜绝概念抽象 |

#### 3.2 四类听众画像下的选型切换与硬托底验证矩阵

| 真实页面 | `neutral_default` `[0,0,0]` | `executive_c_suite` `[+0.9,-0.7,+0.45]` | `it_finance_reviewer` `[-0.35,+0.9,+0.85]` | `adversarial_extreme` `[+5,-5,-5]`（截断至 $\pm 1$） |
| :--- | :--- | :--- | :--- | :--- |
| **Slide 2 四类分级** | `triage_flow` (`3.71`) 严格胜出（裕度 `0.52 > 0.22`） | `triage_flow` (`4.30`) 绝对胜出（裕度 `0.98 > 0.24`） | `triage_flow` (`3.76`) vs `evidence_table` (`3.57`) 进入 **M05 平局区**（`0.19 < 0.23`，允许财务改用证据表！） | `dimension_compare` 仍被 **BLOCK**，`triage_flow` 胜出 |
| **Slide 3 六步流程** | `step_sequence` (`3.72`) 严格胜出，泳道降至 `1.45` | `step_sequence` (`4.41`) 绝对胜出（裕度 `0.67 > 0.24`），泳道 `1.21` | `swimlane_flow` 跃升至 **`3.55`**，与 `step_sequence` (`3.69`) 进入 **M05 平局区**（`0.14 < 0.23`，允许审计保留泳道！） | 极端参数不越界，`step_sequence` 仍稳健胜出 |
| **Slide 4 申请单** | `form_template` (`3.99`) 唯一合法 | `form_template` (`4.38`) 唯一合法 | `form_template` (`4.24`) 唯一合法 | **硬托底零击穿**：`card_grid`/`process_flow` 仍被 **BLOCK** |

#### 3.3 实盘 HTR 排版引擎 PLE 内核基准实测

直接调用当前仓库 `presentation_layout.py` 与 `presentation_content_diagnostics.py` 实测结果：
- **Span 假溢出复现与攻克**：在 `lows=[10,10,10], avail=120`, 跨列 `[0,2)>=100` 与 `[1,3)>=100` 上，仓库现行 `pl._span_requirements` 实际返回 **`[50.0, 70.0, 30.0]`（总宽 `150.0 > 120.0`，假溢出！）**；前缀和 DAG 最长路径返回 **`[10.0, 90.0, 10.0]`（总宽 `110.0 <= 120.0`，精确可行！）**。
- **`rectangle_union_area` 实测交叉点**：对比仓库现行实现，线段树方案误差严格 **`0.0`**：`n=32` 慢于旧版（`0.77×`，验证必须门控）；`n=96` 提速 **`1.52×`**；`n=192` 提速 **`2.28×`**；`n=320` 提速 **`3.30×`**！
- **Pareto DP 排序**：与旧版分层 **100% 精确一致**，`C=16` 提速 **`1.79×`**，`C=48` 提速 **`1.88×`**（在大候选集上渐近趋近 `10×`）。

---

### 4. 对现有 HTR 架构的影响分析与“性能冗余 + 硬托底”目标架构

#### 4.1 对现有模块的影响评估

| 现有模块 | 当前角色与局限 | 升级影响与向后兼容策略 |
| :--- | :--- | :--- |
| `presentation_visual_router.py` | 线性关键词打分 + 硬编码 `ARCHETYPES` + 无语义准入过滤 | 保留原函数签名与 CLI 零破坏；内部升级为委托 `presentation_semantic_compiler.py` 的三段式编译管道（硬门控 → 家族归一化软效用 → M05 误差盒平局标注） |
| `presentation_copy_budget.py` & `audit_checklist.py` | 已具备正交矩阵 lint 与字数/腔调检查，但缺泳道稀疏度与战略屋空壳检测 | 增量加入 `_audit_topology_archetype_fit()`（`swimlane_sparse_diagonal`、`house_pillars_generic_shell`、`chart_misuse_advisory`）与 `comparison_group_id` 同构豁免，不破坏任何既有断言 |
| `presentation_ui_blocks.py` | 50 个注册积木，缺无屋顶业务能力地图、状态转换图与小倍图 | 新增独立模块 `presentation_ui_vsc_blocks.py` 注入 3 个高频原生 `canvas_svg` 积木（50 → **53**），全部走自动注册与统一 `canvas_svg` 缩放/字号底线 |
| `presentation_chart_assets.py` | 68 种 FT 图表，缺 IBCS 情景（实际/计划/预测）与正负向极性元数据 | 以**可选字段**引入 `scenario` 与 `favorable_direction`，未声明时 100% 沿用既有默认配色，零破坏旧稿 |
| `presentation_layout.py` / `quality` / `diagnostics` / `topology` | 存在 Span 假溢出、Grid 重复扫描、$O(dC^3)$ Pareto、交叉未做邻接交换、无跨候选换行缓存 | 全部就地做纯算法内核升级 + 旁路安全的 `LayoutSessionCache`，**对外 Schema、输出格式与正常页面最终坐标 100% 保持兼容** |

#### 4.2 “性能冗余 + 三层确定性硬托底”目标架构图

```mermaid
flowchart LR
    subgraph EXT["性能冗余扩展层（可热插拔 / 零代码硬编码）"]
        REG["声明式资产注册表 visual-asset-registry.json\n+ 运行时自动内省兜底（资产任意增减不崩）"]
        POL["声明式政策库 visual-policy.json\n（Kleene三值规则可独立版本迭代）"]
        BD["可插拔 bd_context 适配器槽位\n（BD 演进仅扩 schema，默认中性）"]
        AUD["可插拔 audience_profile 向量槽位\n（听众性格/风格参数，默认 0 向量）"]
    end

    subgraph COMP["VSC 编译与软排序层"]
        GATE["Stage A: 非补偿硬门控 C(x)\n（BLOCK 零概率屏蔽 / U 显式上报）"]
        SCORE["Stage B: 家族归一化 Nested Logit\n+ 上下文/受众交互 + M05 误差盒平局区"]
        SUB["Stage C: 整稿子模组合\n（同构 comparison_group 豁免）"]
    end

    subgraph FALLBACK["三层确定性硬托底（Hard Fallback Safety Net）"]
        F1["托底层 1（语义/事实底线）\nK0 硬禁令 + 原样表单锁死 + 矩阵正交 + 稀疏泳道告警"]
        F2["托底层 2（参数/退化安全底线）\n受众向量 [-1,1] 裁剪 + K1 顶点单调性 + 缺省零偏回归"]
        F3["托底层 3（确定性几何与性能底线）\nSpan DAG 溢出救援 + 自适应算法阈值 + Cache Bypass + >=9pt/0溢出"]
    end

    REG --> GATE
    POL --> GATE
    GATE --> SCORE
    BD --> SCORE
    AUD --> SCORE
    SCORE --> SUB
    F1 -.->|"不可被任何高分/受众参数绕过"| GATE
    F2 -.->|"漂移/缺省自动回退安全先验"| SCORE
    SUB --> F3
```

#### 4.3 性能冗余设计的四大具体工程机制

1. **动态资产自发现（Visual Asset Headroom）**：
   - 新增/删除任何 `ui.*`、`design.*` 或 `chart.*` 资产时，即使尚未手动补录进 `visual-asset-registry.json`，`presentation_semantic_compiler.py` 会通过运行时内省 `UI_BLOCKS` / `CHARTS` 自动合成默认中性契约（`tier=2`, 家族推断, 默认能力向量 `[0.75, 0.70, 0.70, 0.70, 0.15]`），确保永远不因资产增减而抛 `KeyError` 或把新积木丢出路由；同时 Nested Logit 家族归一化确保任意扩充某一家族都不挤压其他家族。
2. **BD 上下文适配槽（BD Evolution Headroom）**：
   - 编译器暴露标准可选输入 `bd_context: dict | None`（支持 `report_stage`、`decision_stakes`、`controversy_level`、`evidence_maturity`、`alignment_gap`、`comparison_group_id` 等字段，并忽略未知前向扩展字段 `extra_fields`），BD 后续迭代新增字段无需改写路由核心即可渐进接入调制矩阵。
3. **听众模型参数接口（Audience Model Headroom）**：
   - 定义前向兼容的 `audience_profile` 协议：
     ```json
     {
       "schema_version": "0.1",
       "preset": "executive_c_suite | it_finance_reviewer | technical_peer | neutral",
       "dimensions": {
         "time_pressure": 0.0,
         "audit_precision": 0.0,
         "risk_governance": 0.0,
         "tabular_affinity": 0.0,
         "abstraction_preference": 0.0,
         "narrative_skepticism": 0.0
       },
       "confidence": 1.0
     }
     ```
   - 任何未传入维度默认为 `0.0`，并乘以置信度因子 `confidence ∈ [0, 1]`（听众画像不确定时自动向安全中性基线收缩，天然契合 M03/M05 风险厌恶决策！）；支持未来直接把人格/沟通风格问卷或历史批注统计映射到 `dimensions` 向量，而无需重构编译器。
4. **本期图示扩充决策（Stage 4 新增 3 类高 ROI 积木 + IBCS 语义）**：
   - 基于阶段一拓扑与分类学研究，本轮一次性补齐 HTR 资产库中造成“强套房型图、强套泳道图、多图难同尺度对比”三大最高频错配的 **3 个结构性缺口**：
     1. **`ui.business_capability_map`（无屋顶业务能力地图）**：替代对“无真实地基/屋顶”的领域能力盘点强套 `house_pillars`；
     2. **`ui.state_transition`（有限状态转换图）**：表达订单/工单/审批对象在有限状态机与触发守卫间的流转与回退，替代误用 `process_flow` / `cycle_loop`；
     3. **`ui.small_multiples`（小倍图同尺度多面板对比）**：2–6 个共享统一 Y 轴尺度与基线的微图面板，解决跨部门/跨车型同口径并列对比的“一图塞不下、多页难对齐”痛点；
   - 配套增加轻量 **IBCS 情景与极性元数据**（`scenario`: `actual / plan / forecast / prior_actual`；`favorable_direction`: `higher / lower / target_band / unknown`），防止成本类指标“上升标绿、下降标红”的语义反转事故。

---

## 引用

1. **本阶段可复现实验与求解代码**：
   - `project/docs/research/20261209-math-vsc-ple/solve_and_validate_htr_models.py`（VSC 三值校验、PBB 强凸求解、飞书四画像实测与实盘 PLE 基准）
2. **阶段一前序理论报告**：
   - `project/docs/research/20261209-math-vsc-ple/00-INDEX-and-synthesis.md` 至 `07-PLE-M04-M07-generative-autolayout-topology-visual-field-and-learning.md`
3. **验证所用真实案例与 HTR 源码**：
   - `case-handoff/20261208-feishu/output/author.json` 与 `case-handoff/20261208-feishu/output-en/author.json`（飞书 AI 点数配额管控方案 3 页正文案例中英文双版本）
   - `project/skill-src/how-to-report/scripts/{presentation_visual_router.py,presentation_copy_budget.py,presentation_layout.py,presentation_layout_quality.py,presentation_content_diagnostics.py,presentation_topology.py}`
   - `doc/20261208/HTR-visual-semantic-compiler-research/htr-visual-optimization/{visual-asset-registry.json,visual-policy.json,regression-cases.json}`
