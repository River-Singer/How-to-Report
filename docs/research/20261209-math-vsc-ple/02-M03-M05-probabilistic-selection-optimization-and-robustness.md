# HTR 数学模型与视觉认知研究报告（阶段二：M03–M05）——概率选型、约束优化与噪声鲁棒性

## 摘要

本报告系统研究 `How-to-Report`（HTR）视觉决策数学体系的第三至第五阶段：**M03 概率建模与决策理论（Probabilistic Visual Selection）**、**M04 梯度、损失与约束优化（Constrained Parameter Optimization）**及**M05 噪声、鲁棒统计与不确定性量化（Noise, Robustness & Uncertainty）**。针对确定性打分在真实复杂汇报场景中缺乏不确定性刻画、扁平 Softmax 存在红巴蓝巴（IIA）稀释、纯数据拟合在有偏标注下失控，以及未建模标注噪声导致过自信错误放行四大工程难题，本文完整形式化了三类正交概率空间、上下文交互效用、最大熵 KL 先验决策、层次化 Nested Logit、带平局的 Bradley–Terry–Davidson 模型、五层知识边界（K0–K4）投影约束优化（L-BFGS-B / PGD）、前向噪声转移矩阵与特征误差盒鲁棒认证，并完整复核了 `htr_m03`、`htr_m04_experiment.py`（480 次拟合）与 `htr_m05_results.csv`（600 组仿真）的实证数据。研究表明：**上下文交互效用可使 Top-1 准确率提升 +33.96 pp 且遗憾下降 99.0%；知识硬约束（K1）是防止有偏标注污染系统的第一防线；而高质量小样本黄金验证集（Gold Audit Set）与风险厌恶决策门控比盲目堆叠噪声样本更能守住汇报底线。**

---

## 正文

### 1. M03：概率建模、上下文交互效用与决策理论

#### 1.1 为什么 AI 自评不能作为视觉决策的真值（DracoGPT 实证教训）

Wang 等人（DracoGPT, IEEE TVCG 2024/2025）针对大语言模型提取可视化设计偏好的系统评测揭示：即使对同一批图表设计对，使用两种不同管线从 LLM 抽取出的偏好排序之间仅呈现**中等一致性（moderate inter-pipeline agreement）**，且与人类可视化设计准则存在稳定系统性偏离。这为 HTR 确立了第一条方法论铁律：**LLM 自身偏好或“多 Agent 同模型投票”绝不能被当作真值（Ground Truth），概率建模必须分离“硬准则可行域”、“人类黄金验证信号”与“上下文决策效用”。**

#### 1.2 三个必须严格分离的概率空间

M03 指出，工程实践中常把以下三种概率混为一谈，导致训练集污染与概率口径失真：

1. **适用性概率（Applicability）**：$P(Y_v = 1 \mid x, v) \in [0, 1]$，刻画视觉资产 $v$ 在语义上下文 $x$ 下是否合法、无失真，**在所有候选资产上求和不必等于 1**（同一场景可能有多种合法表达）；
2. **相对偏好概率（Relative Preference）**：$P(v_i \succ v_j \mid x, A)$，刻画在给定听众画像 $A$ 与上下文 $x$ 下，两项均合法资产之间的成对优劣；
3. **策略选择分布（Selection Policy）**：$\pi(v \mid x, \mathcal{V})$，满足 $\sum_{v \in \mathcal{V}} \pi(v \mid x, \mathcal{V}) = 1$，且对一切不满足 M02 硬门控的非法资产强制 $\pi(v \mid x, \mathcal{V}) = 0$。

> **关键负样本禁忌**：在一组均合法的候选中未最终选中的图表，绝不能被标为“适用性负样本（$Y_v = 0$）”，而只能作为相对偏好样本 $v^* \succ v_{\text{other}}$ 使用。

#### 1.3 上下文交互效用与最大熵 KL 先验策略

单一全局权重 $\theta^\top f(v)$ 无法区分“高层 10 秒快扫决策”与“专家逐项核对精确数值”的矛盾需求。M03 引入**双线性上下文交互效用函数**：

$$U(x, v) = \theta^\top f(v) + c(x)^\top W f(v)$$

其中 $f(v) \in \mathbb{R}^d$ 为视觉资产特征向量，$c(x) \in \mathbb{R}^k$ 为场景/受众上下文特征向量（为后续 HTR 接入 **BD 上下文**与**听众模型参数向量 `audience_profile`** 提供了天然的数学接口），$W \in \mathbb{R}^{k \times d}$ 为上下文-视觉交互矩阵。

在给定知识先验分布 $P_0$（仅在违反硬约束时置 $p_{0,i} = 0$）与温度参数 $T > 0$ 时，带 KL 散度正则化的最大熵决策问题：

$$\max_{P} \;\mathbb{E}_{v \sim P}[U(x, v)] - T \, D_{\mathrm{KL}}(P \,\|\, P_0)$$

具有唯一解析解（Gibbs–Boltzmann 倾斜分布）：

$$p_i = \frac{p_{0,i} \, \exp(U_i / T)}{\sum_{j} p_{0,j} \, \exp(U_j / T)}$$

当 $T \to 0^+$ 时退化为可行域内的确定性 $\arg\max$ 选优；当 $p_{0,i} = 0$ 时，$p_i \equiv 0$ 严格成立，**从代数结构上保证了硬约束不可被高分补偿**。

#### 1.4 红巴蓝巴悖论（IIA 失效）与层次化选择模型

扁平 Softmax 满足独立无关选项公理（Independence of Irrelevant Alternatives, IIA），在 HTR 视觉资产库不断扩张（如持续新增柱状图或流程变体）时会引发严重的**家族重复稀释问题**：

- 设原本在“柱状图”与“折线图”间等概率选择（各 50%）；
- 若向资产库新增 3 个外观微调的柱状图变体，扁平 Softmax 会使柱状图家族总概率飙升至 $4/(4+1) = 75\%$（新增 9 个变体则达 $90\%$），纯粹因同族数量多而碾压原本同样合理的折线图。

M03 给出的理论解法是**层次化选择（Nested / Mixed Logit）+ 语义去重**：先按视觉家族 $g \in \mathcal{G}$（如流程、层次、矩阵、比较、分布、KPI）计算家族层选择概率，再在选定家族内选择具体资产：

$$P(v \mid x) = P(g(v) \mid x) \cdot P(v \mid g(v), x)$$

这一性质对于用户强调的**“性能冗余（后续图示/图表持续增减）”**至关重要：资产库无论在某一家族内增删多少积木，都不会扭曲跨家族的路由平衡。

#### 1.5 Bradley–Terry–Davidson 偏好模型、贝叶斯不确定性与 M03 仿真验证

对合法候选对 $(v_i, v_j)$，标准 Bradley–Terry（1952）模型给出：

$$P(v_i \succ v_j \mid x) = \sigma\!\bigl(U(x, v_i) - U(x, v_j)\bigr) = \frac{1}{1 + e^{-(U_i - U_j)}}$$

当两种表达在语义与认知成本上近似等价时，引入 Davidson（1970）平局参数 $\nu \ge 0$（设 $a = e^{U_i},\ b = e^{U_j},\ Z = a + b + \nu \sqrt{ab}$）：

$$P(i \succ j) = \frac{a}{Z}, \qquad P(j \succ i) = \frac{b}{Z}, \qquad P(i \sim j) = \frac{\nu \sqrt{ab}}{Z}$$

在有限观测下，对胜率采用 Beta–Binomial 贝叶斯估计可显著避免小样本过自信：例如 `9/10` 在 $\text{Beta}(1,1)$ 先验下后验均值仅 `83.33%`（95% 置信区间 `[58.72%, 97.72%]`），而 `90/100` 后验均值 `89.22%`（95% CI `[82.54%, 94.44%]`）。由此导出**风险厌恶选型策略（Mean–Variance / Lower Confidence Bound）**：

$$v^* = \arg\max_{v \in C(x)} \Bigl(\mathbb{E}[U(x, v)] - \kappa \sqrt{\operatorname{Var}(U(x, v))}\Bigr), \quad \kappa \ge 0$$

在 **M03 仿真实验**（30 个随机种子、4,500 组训练/测试对，设置“快读模式 `(2.4, 0.4, 1.0)`”与“精查模式 `(0.4, 2.4, 1.0)`”两种冲突上下文）中，固定全局权重与上下文交互模型的对比如下：

| 模型 | Top-1 准确率 | LogLoss | Brier Score | 期望效用遗憾（Regret） | 种子胜率 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 固定全局权重 BT（Fixed-weight） | 62.37% | 0.6195 | 0.2154 | 0.14410 | — |
| **上下文交互 BT（Context-Interaction）** | **96.32% (+33.96 pp)** | **0.5861** | **0.2006** | **0.00144 (-99.0%)** | **30 / 30** |

该实验定量证明：如果 HTR 忽视上下文/受众状态而只用一套固定全局权重，在快读与精查并存的汇报需求下，选型准确率天然存在约 34 个百分点的天花板缺口。

---

### 2. M04：梯度、损失、强凸性与知识边界约束优化

#### 2.1 三层优化架构与目标函数的强凸保证

M04 将 HTR 整个生命周期的优化严格划分为三层，禁止跨层混写：
- **Tier 1（运行时离散决策）**：给定冻结参数 $\theta$ 与约束，在有限可行域 $C(x)$ 内做确定性/低延迟选优；
- **Tier 2（离线连续参数优化）**：基于人类偏好对与黄金审计集优化连续权重 $\theta \in \Theta_K$；
- **Tier 3（离线结构演进）**：增删视觉资产、修订硬约束合同与特征工程（版本化发布）。

对 L2 正则化的成对 Bradley–Terry 损失函数（特征差矩阵 $X \in \mathbb{R}^{N \times d}$，其中 $x_n = \phi(v_{i_n}) - \phi(v_{j_n})$）：

$$J(\theta) = \frac{1}{N} \sum_{n=1}^{N} \log\bigl(1 + e^{-y_n \theta^\top x_n}\bigr) + \frac{\lambda}{2} \|\theta\|_2^2$$

其 Hessian 矩阵为：

$$\nabla^2 J(\theta) = \frac{1}{N} X^\top W(\theta) X + \lambda I, \qquad W_{nn}(\theta) = p_n (1 - p_n) \in \bigl(0, \tfrac{1}{4}\bigr]$$

当 $\lambda > 0$ 时，$\nabla^2 J(\theta) \succeq \lambda I \succ 0$，目标函数严格**$\lambda$-强凸**，拥有**全局唯一最优解**（Boyd & Vandenberghe, 2004）。其梯度 Lipschitz 常数满足解析上界：

$$L \le \frac{\|X\|_2^2}{4N} + \lambda \implies \eta_{\text{safe}} = \frac{1}{L}$$

对于带箱型约束 $\Theta_K = \{\theta \mid l \le \theta \le u\}$ 的参数空间，一期离线求解首选 **L-BFGS-B** 或**投影梯度下降（PGD）** $\theta_{t+1} = \Pi_{\Theta_K}(\theta_t - \eta \nabla J(\theta_t))$。此外，为防止上下文交互项在极端受众配置下颠倒基本视觉规律（如让“文字溢出惩罚”反转为正激励），需施加**上下文单调性约束**：

$$\theta_j + (W^\top c)_j \ge 0, \qquad \forall c \in \mathcal{C}$$

由于 $\mathcal{C}$ 通常为超矩形或凸多面体，只需在其有限顶点上检验即可保证全局单调性。

#### 2.2 五层知识治理边界（K0–K4）与统一约束目标

为避免离线学习冲垮既有汇报规范，M04 建立五层知识治理分级：
- **K0（不可违背物理/事实硬公理）**：0 溢出、字号下限、不伪造数据、原样表单锁死，不入连续优化；
- **K1（符号与方向硬边界 $\Theta_K$）**：装饰性冗余权重大于等于 $0$ 禁止（$w_{\text{decor}} \le 0$）、可读性权重非负；
- **K2（锚点先验 $\theta_{\text{old}}$）**：防止单批反馈引发权重漂移的弹性正则；
- **K3（软知识约束 $L_{\text{knowledge}}$）**：如认知偏好排序正则、行业习惯软提示；
- **K4（纯经验可学习残差）**：由业务与受众反馈拟合。

统一离线约束优化目标写作：

$$\min_{\theta \in \Theta_K} \; L_{\text{feedback}}(\theta) + \frac{\lambda}{2}\|\theta\|_2^2 + \frac{\gamma}{2}\|\theta - \theta_{\text{old}}\|_2^2 + \mu \, L_{\text{knowledge}}(\theta)$$

#### 2.3 `htr_m04_experiment.py` 实证复核与“不可辨识性”警告

复核 `doc/20261208/htr_m04_experiment.py`（40 种子 × 3 环境 × 4 方法 = 480 次 L-BFGS-B 拟合，对比无约束 `free`、硬边界 `bound` ($w_3 \le 0$)、锚点先验 `prior` ($\gamma=0.08$) 及组合 `bound+prior`）：

| 测试环境 | 机制说明 | `free` Top-1 / Regret | `bound` ($w_3 \le 0$) | `bound+prior` ($\gamma=0.08$) | 关键结论 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `clean`（无偏真值） | 装饰性特征真实负效用 | 96.08% / 0.0022 | 96.08% / 0.0022 | — | 正确边界无损精度 |
| `biased`（标注偏爱花哨装饰，`bias=+3.0`） | 标注员给装饰项加偏置 | **39.73% / 0.4923**（学出 $w_3=+1.2635$） | **66.42% (+26.69 pp) / 0.1407 (-71.41%)** | **71.67% / 0.0999** | **K1 边界 + K2 锚点挽救灾难性退化** |
| `wrong_rule`（边界本身设错） | 与 `biased` 拥有**逐比特完全相同的训练标签 $y$** | **97.03%** | **67.86% (-29.17 pp)** | — | **观测不可辨识性定理** |

此外，在相同强凸目标上，L-BFGS-B 仅需 **7 次迭代** 即收敛到与 PGD（**17 次迭代**）完全一致的目标值 `0.59501958`。

> **极关键理论警示（观测不可辨识性）**：`biased` 与 `wrong_rule` 两个环境的训练观测标签 $y$ 逐比特一致，说明**单靠历史反馈日志在数学上不可能区分“标注员有偏”与“设计边界定错”**；必须依靠独立的无偏人类审计集（Gold Set）与定期受控对照评测来校准 K1 边界。

---

### 3. M05：噪声建模、鲁棒统计与不确定性分解

#### 3.1 七类汇报反馈噪声与 Huber 污染模型

M05 将现实汇报场景中的观测噪声系统归为七类：随机误点（对称翻转）、审美偏好偏差（非对称/群体偏置）、样本依赖噪声（难题/边界页错标率更高）、标注者异质性、特征测量误差（如估宽误差/关键词抽取噪音）、延迟归因噪声（事后结果反推页面好坏）与分布漂移。其核心概率载体为 **Huber 污染模型**：

$$P_{\text{obs}} = (1 - \epsilon) P^* + \epsilon Q, \qquad \epsilon \in [0, 0.5)$$

#### 3.2 鲁棒损失（Huber / GCE）与前向噪声转移矩阵

1. **连续残差鲁棒损失（Huber Loss）**：对小误差保持二次平滑、对大异常值降为线性惩罚：
   $$L_\delta(r) = \begin{cases} \frac{1}{2} r^2, & |r| \le \delta \\ \delta (|r| - \frac{1}{2}\delta), & |r| > \delta \end{cases}$$
2. **广义交叉熵（GCE, Zhang & Sabuncu 2018）**：
   $$L_q(p_t) = \frac{1 - p_t^q}{q}, \qquad \frac{\partial L_q}{\partial z} = p_t^q (p - y), \qquad q \in (0, 1]$$
   当模型当前极其自信但样本标签相反（$p_t \to 0$）时，梯度因子 $p_t^q \to 0$ 使其自动忽略该样本。**工程风险警告**：GCE 会破坏概率校准与凸性，更可能诱发**“固执 Skill（Stubborn Skill）”**——当旧权重本身出错时拒绝接受用户的正确纠偏。
3. **前向噪声转移矩阵（Natarajan 2013; Patrini 2017）**：设对称/非对称翻转矩阵 $T = \begin{bmatrix} 1-\alpha & \alpha \\ \beta & 1-\beta \end{bmatrix}$，则带噪观测概率为：
   $$\widetilde{p} = \alpha + (1 - \alpha - \beta)\, p$$
   其方差/误差放大系数为 $1 / (1 - \alpha - \beta)$；在多评审员场景下可借助 **Dawid–Skene（1979）EM 算法**估计各自混淆矩阵，但前提是评审员误差条件独立——同一 LLM 的多轮投票因共享系统偏差而属于“伪共识”，不可直接代入 Dawid–Skene。

#### 3.3 `htr_m05_results.csv`（600 组仿真）关键实证复核

复核 `doc/20261208/htr_m05_results.csv`（30 种子 × 4 噪声场景 × 5 方法，比较 1,500 条带噪训练样本与仅 720 条干净黄金集 `gold_only`）：

| 噪声场景 | 方法 | Top-1 准确率 | 校准 RMSE | 95% 覆盖率 / 选择性风险控制 |
| :--- | :--- | :---: | :---: | :--- |
| `symmetric`（25% 对称翻转） | `bce`（朴素交叉熵） | 94.7% | 17.16% | 覆盖率崩塌至 **6.27%**（严重欠校准） |
| `symmetric`（25% 对称翻转） | `gce` | 94.6% | 6.47% | 改善对称噪声校准 |
| `symmetric`（25% 对称翻转） | `forward_audit` | 94.9% | 7.78% | 依赖审计估计 $T$ |
| `symmetric`（25% 对称翻转） | **`gold_only`（720 条干净金标）** | **95.52%** | **3.43%** | **样本少一半反而全面最优** |
| `group_asymmetric`（组级非对称） | `bce` vs `gce` vs `forward_audit` | — | 20.55% / **24.59%** / **5.88%** | **GCE 在非对称噪声下比朴素 BCE 更差**；`gold_only` 仍为 **3.43%** |
| `instance_dependent`（实例相关噪声） | `forward_audit`（组级假设失配） | **31.00%** | **32.24%** | **灾难性错误放行：55.32% 场景被放行，真实风险高达 33.42%！** |
| `instance_dependent`（实例相关噪声） | `forward_oracle` vs **`gold_only`** | — | — | `forward_oracle`: 67.97% @ 7.73% 风险；**`gold_only`: 72.25% @ 7.95% 风险** |

**M05 核心工程结论**：当噪声机制被错误假设时（如用组级 $T$ 硬套实例相关噪声），花哨的去噪算法会比不用更危险；在 HTR 现阶段，**“精炼干净黄金审计集 + 严格保守门控 + 特征误差盒认证”的投入产出比远高于复杂去噪训练器。**

#### 3.4 特征误差盒支配、全方差分解、影响函数与 DRO 预留

1. **特征误差盒最坏情况支配（Box-Robust Dominance）**：若候选特征差 $\widehat{d} = \widehat{\phi}_i - \widehat{\phi}_j$ 的第 $j$ 维存在有界测量误差 $|d_j - \widehat{d}_j| \le b_j$，则最坏情况下的效用差下界为：
   $$\Delta U_{\min} = \theta^\top \widehat{d} - \sum_{j=1}^{d} |\theta_j| \, b_j$$
   仅当 $\Delta U_{\min} > 0$ 时，才能认证“$v_i$ 严格优于 $v_j$”；否则二者进入**平局不确定区间**，交由上层创作自由或次级规则决策。
2. **认知不确定性与偶然不确定性分解（Kendall & Gal 2017）**：
   $$\operatorname{Var}(Y \mid x, \mathcal{D}) = \underbrace{\mathbb{E}_\theta\bigl[\operatorname{Var}(Y \mid x, \theta)\bigr]}_{\text{Aleatoric（场景固有歧义）}} + \underbrace{\operatorname{Var}_\theta\bigl[\mathbb{E}(Y \mid x, \theta)\bigr]}_{\text{Epistemic（模型知识不足）}}$$
3. **影响函数（Hampel 1974）**：样本 $i$ 对定向测试向量 $d$ 的一阶杠杆敏感度 $I_i(d) = -d^\top H^{-1} \nabla_\theta \ell_i(\theta)$，用于离线快速定位污染回归集的毒样本。
4. **远期鲁棒优化预留（DRO）**：在后续积累真实多组织数据后，可将离线优化平滑升级为分布鲁棒优化：
   $$\min_{\theta \in \Theta_K} \;\sup_{Q \in \mathcal{U}(P)} \mathbb{E}_{Q}[L(\theta; z)] + \Omega(\theta)$$

---

### 4. 对 HTR 架构演进的直接启示

| 理论机制 | 对 HTR 架构“性能冗余 + 硬托底”的具体映射 |
| :--- | :--- |
| **三空间分离 + KL 先验零掩码** | 硬语义/物理门控先生成 `feasible_set`（$p_0=0$ 不可补偿），再进入软效用排序 |
| **上下文交互 $c(x)^\top W f(v)$** | 预留标准化 `bd_context` 与 **`audience_profile`（听众性格/风格向量）**调制槽位；缺省时 $c(x)=0$ 自动退化为中立基线 |
| **层次化 Nested Logit** | 先按资产家族（Flow / Hierarchy / Matrix / Comparison / Chart / Form）路由再选具体积木，新增/删减资产不引发 IIA 家族挤压 |
| **K0–K4 边界 + 特征误差盒** | 将 `copy_budget`、`swimlane` 稀疏检测、字号/溢出检测固化在 K0/K1 层；当 Top-2 候选落入误差盒平局区时显式暴露给 AI 创作自由 |

---

## 引用

1. **本项目一手研究文档与实验代码**：
   - `doc/20261208/responese.md`（L2185–L4530，M03–M05 理论推导与实验分析）
   - `doc/20261208/htr_m04_experiment.py`（480 次 L-BFGS-B/PGD 约束优化与不可辨识性实验）
   - `doc/20261208/htr_m05_experiment.py` 与 `doc/20261208/htr_m05_results.csv`（600 组噪声场景与选择性风险控制实测数据）
2. **经典学术文献**：
   - Wang, H., et al. (2024/2025). *DracoGPT: Extracting Visualization Design Preferences from Large Language Models*. IEEE TVCG.
   - Bradley, R. A., & Terry, M. E. (1952). *Rank Analysis of Incomplete Block Designs: I. The Method of Paired Comparisons*. Biometrika, 39(3/4), 324–345.
   - Davidson, R. R. (1970). *On Extending the Bradley–Terry Model to Accommodate Ties in Paired Comparison Experiments*. JASA, 65(329), 317–328.
   - McFadden, D. (1974/1978). *Conditional Logit Analysis of Qualitative Choice Behavior* / *Modeling the Choice of Residential Location* (Nested Logit & Red Bus/Blue Bus IIA).
   - Boyd, S., & Vandenberghe, L. (2004). *Convex Optimization*. Cambridge University Press.
   - Natarajan, N., Dhillon, I. S., Ravikumar, P., & Tewari, A. (2013). *Learning with Noisy Labels*. NeurIPS.
   - Patrini, G., et al. (2017). *Making Deep Neural Networks Robust to Label Noise: A Loss Correction Approach*. CVPR.
   - Zhang, Z., & Sabuncu, M. R. (2018). *Generalized Cross Entropy Loss for Training Deep Neural Networks with Noisy Labels*. NeurIPS.
   - Dawid, A. P., & Skene, A. M. (1979). *Maximum Likelihood Estimation of Observer Error-Rates Using the EM Algorithm*. Applied Statistics, 28(1), 20–28.
   - Kendall, A., & Gal, Y. (2017). *What Uncertainties Do We Need in Bayesian Deep Learning for Computer Vision?* NeurIPS.
   - Hampel, F. R. (1974). *The Influence Curve and Its Role in Robust Estimation*. JASA, 69(346), 383–393.
