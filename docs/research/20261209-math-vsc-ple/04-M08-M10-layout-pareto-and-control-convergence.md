# HTR 数学模型与视觉认知研究报告（阶段四：M08–M10）——计算几何布局、多目标 Pareto 联合优化与控制论收敛

## 摘要

本报告系统解析 `How-to-Report`（HTR）从单页几何到全系统协同迭代的三个核心数学阶段：**M08 计算几何、空间求解与布局优化**、**M09 DAE × PDI × PLE 多目标联合优化与 Pareto 最优**，以及**M10 协同迭代、收敛与控制论（CEC）**。M08 形式化了析取非重叠约束与拓扑—度量双层分解，在 300 场景精确装箱实验中证明自适应递归切分可将等分栅格的可行率从 **33.33%** 提升至 **77.33%**（接近完全自由拓扑的 **78.67%**），同时指出仅看总面积不足以判定几何可行性。M09 证明线性加权标量化在离散非凸前沿上存在 **18.10%** 不可达 Pareto 点盲区（出现在 **47.33%** 的场景中），而**硬约束 + $\varepsilon$-约束法 + 字典序托底 + 逻辑 Benders 割平面**在保证 100% 政策合规与 100% Pareto 最优下，将理解清晰度较单纯回溯提升 **+10.2%**。M10 针对多模块迭代“修 A 坏 B”与震荡死循环，给出势能博弈（Potential Games）严格下降有限终止证明、块坐标下降（BCD）+ 停滞双模块联合跃迁（消除全部 48.67% 冲突循环并将归一化遗憾压降 75.4%）、阻尼因子、滞回死区（Hysteresis）、信赖域（Trust Region）、含噪统计 LCB 门控与优化纪元（Epoch）版本契约。

---

## 正文

### 1. M08：计算几何、双层分解与混合空间求解器

#### 1.1 二维画布几何模型与析取非重叠约束

设画布 $\Omega = [0,W] \times [0,H]$，第 $i$ 个视觉组件由矩形 $r_i = (x_i, y_i, w_i, h_i)$ 表示，且宽高满足渲染器实测可行集合 $(w_i, h_i) \in \mathcal{R}_i$（例如文本框高度随宽度阶梯式断行耦合）。除四边出界约束外，任意一对不允许重叠的组件 $(i, j)$ 须满足带最小净距 $g$ 的**四向析取非重叠约束**：

$$(x_i + w_i + g \le x_j) \;\lor\; (x_j + w_j + g \le x_i) \;\lor\; (y_i + h_i + g \le y_j) \;\lor\; (y_j + h_j + g \le y_i)$$

$n$ 个组件共产生 $\binom{n}{2}$ 条析取逻辑（$n=20$ 时 190 对，$n=50$ 时 1,225 对），使标准线性规划无法直接求解；父子容器、图内标注与底纹叠层则通过组件树显式豁免。同时，总面积满足 $\sum w_i h_i \le WH$ 只是可行的**必要非充分条件**（例如两块不可旋转的 $6\times 6$ 方块放不进 $10\times 10$ 画布）。

#### 1.2 拓扑—度量双层分解与软硬分离求解架构

M08 将混合离散—连续空间问题拆为**双层分解（Bi-Level Decomposition）**：

$$\underbrace{\min_{z}}_{\text{离散相对拓扑}} \; \underbrace{\min_{r \in \mathcal{R}(z)}}_{\text{连续度量微调}} L(z, r)$$

一旦相对拓扑 $z$（左右/上下/包含关系）确定，析取非重叠退化为纯线性不等式，交由 Cassowary 增量对偶单纯形法或 DAG 最长路径求解；在此可行域内，再用连续能量函数微调审美软指标：

$$E(L) = \lambda_1 L_{\text{stress}} + \lambda_2 L_{\text{alignment}} + \lambda_3 L_{\text{balance}} + \lambda_4 L_{\text{clutter}} + \lambda_5 L_{\text{whitespace}}$$

M08 明确了 **5 种求解状态**：`Feasible`、`Optimal`、`Infeasible`（通过不可约不可行子系统 **IIS** 上报至 PDI 改编码或 DAE 拆页）、`Unknown`（超时，**绝不得伪报不可行**）与 `Render Mismatch`（实测渲染盒与求解盒偏差 $e_i = \widehat{r}_i - r_i$ 触发重测）。

#### 1.3 精确拓扑装箱实验（`htr_m08_experiment.py`，300 场景）

对 4 组件等比缩放最大化问题 $\max s$（$w_i = s\bar{w}_i, h_i = s\bar{h}_i$，画布 $1520\times 780$，净距 $g=24$），利用水平/竖直 DAG 最长路径将给定拓扑下的最大缩放比化归为精确闭式上界 $s \le \frac{W - (k-1)g}{\sum_{i\in P}\bar{w}_i}$。在 300 场景（均衡/异质/宽分布各 100）对比等分栅格（3 种）、自适应递归切分（52 拓扑）与完全自由拓扑（367 无环拓扑）：
- **可行率**：等分栅格仅 **33.33%（100/300，异质组 0%）**；自适应递归切分跃升至 **77.33%（232/300，异质组 96%）**；完全自由拓扑 **78.67%（236/300）**；
- **平均缩放比**：等分栅格 **0.8479×** vs 递归切分 **1.0957×** vs 自由拓扑 **1.1050×**；
- **几何反例证据**：64 个完全不可行场景中仅 12 个超出总面积，其余 **52 个面积有余却几何不可装**；另有 49 个场景非切分（风车式）拓扑严格优于递归切分，4 个场景仅自由拓扑可行——证明递归切分是高性价比 V1 工程主轨，但不应锁死为不可突破的公理。

---

### 2. M09：DAE × PDI × PLE 多目标联合优化与 Pareto 最优

#### 2.1 五维向量目标与线性标量化盲区定理

定义全系统联合决策变量 $z = (c, v, l, \pi, t)$（内容、视觉编码、几何布局、叙事序、时间预算），在硬可行域 $\mathcal{Z}_{\text{valid}} = \{z : H_j(z)=1,\ \forall j\}$ 上同时优化五维向量目标：

$$F(z) = \big[\, A(z),\; Q(z),\; G(z),\; -T(z),\; -C(z) \,\big]^\top$$

其中 $A$ 为论证充分度、$Q$ 为听众理解清晰度、$G$ 为空间组织质量、$T$ 为阅读耗时、$C$ 为生成成本。事实保真、必答义务与可读字号严格留在 $\mathcal{Z}_{\text{valid}}$，**永不进入软权衡**。

**线性加权盲区证明**：设三方案在 $(A, Q)$ 上分别为 $A=(100,40)$、$B=(65,65)$、$C=(40,100)$，三者均 Pareto 非支配。对任意线性权重 $w \in [0,1]$，$U_B > U_A \iff w < 5/12$ 且 $U_B > U_C \iff w > 7/12$，无解——平衡态方案 $B$ 对一切线性加权永久不可见！

#### 2.2 $\varepsilon$-约束法、五层混合决策策略与逻辑 Benders 割平面

为克服非凸前沿盲区，M09 采用 **$\varepsilon$-约束法**（Mavrotas, 2009）并辅以字典序防弱支配平局：

$$\max_{z \in \mathcal{Z}_{\text{valid}}}\; Q(z) \quad \text{s.t.} \quad A(z) \ge \varepsilon_A,\; G(z) \ge \varepsilon_G,\; T(z) \le T_{\max}$$

建立 **5 层混合策略**：不可妥协事实/逻辑 $\to$ 硬约束；业务底线 $\to$ $\varepsilon$-约束；严格主次层级（P0 合法 $\to$ P1 必答义务 $\to$ P2 理解质量 $\to$ P3 效率 $\to$ P4 审美）$\to$ 字典序（仅可权衡层允许 $\delta$-容差）；软目标 $\to$ 效用函数；未解价值冲突 $\to$ 保留 Pareto 候选档。离散步进阈值下的影子价格以有限差分边际机会成本量化：$MC(\tau, \Delta) = \frac{V(\tau) - V(\tau+\Delta)}{\Delta}$。

跨模块协同采用**逻辑 Benders 分解（LBBD, Hooker）**：模块间不传模糊自然语言，而传带作用域的条件不可行割平面（如单页策略 $y=1$ 下两重元素冲突：$x_A + x_B + y \le 2$），且严禁从 `Unknown`/超时子问题发射永久割。

#### 2.3 三模块联合优化实验（`htr_m09_results.csv`，600 场景 × 80 组合 = 48,000 候选）

在常规（300）与紧资源（300）场景下设论证底线 $\tau=0.82$（463/600 场景存在合规解）：
- **级联贪心 `cascade`**（DAE 先定再 PDI 再 PLE）：紧资源场景仅 **4/300（1.33%）** 可行，总计仅 203/600；
- **无约束加权 `weighted`**：虽 600/600 资源可行，却在 **364/600** 场景跌破论证底线（紧资源仅 12.67% 合规）；
- **合规回溯 `backtrack_policy`**：达标 463/600，但在 **190/463（41.04%）** 场景落入被支配劣解（均值 $Q=0.7573$）；
- **$\varepsilon$-约束 `epsilon`**：达成 **463/463（100%）** 合规且 **100% Pareto 最优**，均值理解度 $Q = \mathbf{0.8345}$（较回溯 **+10.2%**，$Q$-遗憾 = **0.0000**）；
- **非凸盲区实证**：全量 2,033 个 2D $(A,Q)$ 非支配点中，**368 个（18.10%）**为线性加权永不可达的 unsupported 点，出现在 **284/600（47.33%）** 场景中；在 163 个高阈值可行队列中，将 $\tau$ 从 0.75 提至 0.95 造成清晰度边际机会成本 $\Delta Q = 0.1114$。

---

### 3. M10：协同迭代控制论、收敛证明与抗震荡机制

#### 3.1 离散动态系统、四类收敛与 Banach 阻尼

将多轮修订建模为离散控制系统 $s_{t+1} = F(s_t, u_t, w_t)$，严格区分**状态收敛、目标收敛、约束收敛与全局最优**（日志必须记录停机原因与未决约束，禁止只记 `completed`）。因含 LLM、离散图型与断行跳跃，自然压缩映射 $d(F(s_1), F(s_2)) \le q\, d(s_1, s_2)$ 并不天然成立。对连续布局/权重变量可施以**阻尼松弛**：

$$x_{t+1} = (1 - \alpha) x_t + \alpha F(x_t)$$

例如振荡映射 $F(x)=1-x$ 在 $0<\alpha<1$ 时误差按 $(1-2\alpha)^t$ 指数衰减；但阻尼**不可用于离散图型选择**，且对发散映射无效。

#### 3.2 势能博弈、严格下降事务门控与块坐标下降（BCD）

借鉴势能博弈（Monderer & Shapley, 1996）与 Lyapunov 稳定性，在固定纪元内，所有模块提交的修改均为**可验证、可回滚的受控事务**，仅当统一标量损失严格下降时才准予落库：

$$J(s_{t+1}) \le J(s_t) - \delta \quad (\delta > 0) \implies N_{\text{accepted}} \le \frac{J(s_0) - J_{\min}}{\delta}$$

从而在数学上给出**有限步终止证明**。采用 Gauss–Seidel 序贯块坐标下降（Tseng, 2001）避免 Jacobi 并行提交冲突（“分析可并行，提交须串行核版”）；针对单模块锁定导致的耦合局部最优陷阱（如双模块收益矩阵 $(C_0,V_0)=5$ 而 $(C_1,V_1)=9$），停滞时升级为**双模块联合邻域跃迁**。

*实验验证（`htr_m10_results.csv`，600 场景 = 300 协同 + 300 冲突，$4^3=64$ 状态）*：
- 各自局部贪心 `private` 在冲突环境下产生 **146/300（48.67%）死循环**，无历史最优兜底时终态最优率暴跌至 **15.00%**；
- 共享势能单块 BCD `shared_single` 将死循环清零至 **0%**，但全样本最优率停在 **56.50%**（归一化遗憾 6.70%）；
- 停滞触发双块联合跃迁 `shared_pair` 保持 **0% 循环**，全样本最优率跃升至 **84.67%**，归一化遗憾降至 **1.65%（相对下降 -75.4%）**，代价仅评估状态数增长 2.54 倍。

#### 3.3 滞回死区、切换成本、信赖域、含噪 LCB 门控与优化纪元（Epoch）

1. **滞回死区（Hysteresis）与切换成本门控**：成对偏好在 0.5 附近微幅抖动时设双阈值（如 $\ge 0.60$ 才切 A、$\le 0.40$ 才切 B），并要求 $U(s') - U(s_t) > C_{\text{switch}}(s_t, s') + \delta$，可把抖动切换次数从 9 次压至 2 次。
2. **信赖域（Trust Region）**：约束单步编辑半径 $d(s', s_t) \le \Delta_t$，按实测/预测改善比 $\rho_t = \frac{J(s_t)-J(s')}{m_t(s_t)-m_t(s')}$ 动态扩缩半径或回滚（特别适用于 PLE 局部几何微调）。
3. **含噪评估下的统计 LCB 门控（连接 M05）**：当评估存在噪声 $\widehat{U}(s)=U(s)+\varepsilon$ 时，仅当置信下界越过切换门槛才提交：
   $$\mathrm{LCB}(\Delta U) = \widehat{\Delta U} - z_{1-\alpha}\operatorname{SE}(\Delta U) > C_{\text{switch}} + \delta$$
   同时防范多次迭代自适应窥视带来的假阳性膨胀。
4. **优化纪元（Epoch）与 7 类形式停机态**：定义 $\mathcal{E} = (K, \mathcal{Q}, \mathcal{P}, \theta, R)$（事实版本、义务、策略、参数、渲染合同），任何变更开启新 Epoch 并失效旧缓存；停机须显式归入 `OPTIMAL_CERTIFIED / LOCAL_STATIONARY / NO_MATERIAL_GAIN / BUDGET_EXHAUSTED / INFEASIBLE_CERTIFIED / UNKNOWN / EXTERNAL_INPUT_REQUIRED`。

---

## 引用

1. Badros, G. J., Borning, A., & Stuckey, P. J. (2001). *The Cassowary Linear Arithmetic Constraint Solving Algorithm*. ACM TOCHI.
2. Mavrotas, G. (2009). *Effective implementation of the $\varepsilon$-constraint method in Multi-Objective Mathematical Programming problems* (AUGMECON). Applied Mathematics and Computation.
3. Hooker, J. N. (2007). *Integrated Methods for Optimization* (Logic-Based Benders Decomposition). Springer.
4. Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). *A Fast and Elitist Multiobjective Genetic Algorithm: NSGA-II*. IEEE Transactions on Evolutionary Computation.
5. Monderer, D., & Shapley, L. S. (1996). *Potential Games*. Games and Economic Behavior, 14(1), 124–143.
6. Tseng, P. (2001). *Convergence of a Block Coordinate Descent Method for Nondifferentiable Minimization*. JOTA, 109(3), 475–494.
7. Boyd, S., Parikh, N., Chu, E., Peleato, B., & Eckstein, J. (2011). *Distributed Optimization and Statistical Learning via ADMM*. Foundations and Trends in Machine Learning.
8. 原始内部研究语料：`doc/20261208/responese.md` (L6533–L9020)、`htr_m08_experiment.py`、`htr_m08_results.csv`、`htr_m08_example.json`、`htr_m09_experiment.py`、`htr_m09_results.csv`、`htr_m10_experiment.py`、`htr_m10_results.csv`。
