# HTR 数学模型与视觉认知研究报告（阶段五：M11–M12）——BD 最优主动提问信息价值与 Skill 长期演化闭环

## 摘要

本报告系统阐述 `How-to-Report`（HTR）数学体系的最后两大闭环阶段：**M11 最优主动提问与信息价值理论（Optimal Active Inquiry & Value of Information, VOI）**和**M12 Skill 长期学习、知识演化与自适应智能（Long-Term Learning & Adaptive Intelligence）**，并给出 M01–M12 十二模块的最终三问题归并。M11 严格区分了“未知（Unknown）”与“随机变量”，证明最大化纯香农信息增益（Entropy/IG）会导致狂问决策无关题、净收益为负（-0.1920），而基于决策效用的 **EVSI / 两步前瞻动态规划**在耦合条件下较一步短视 EVSI 净收益提升 **+120.2%**（并捕获近 100% 四步最优价值），同时确立了“证明义务（Proof Obligation）不可被 VOI 跳过”和“缺概率时自动降级为 Minimax Regret / 证明图逆向切片”的六档托底机制。M12 将系统演化拆解为五层级与三闭环，通过 60 种子非平稳上下文强盗与 18 万条离线策略评估（OPE）实验，证明了**按域隔离的折扣探索**可将漂移期不适用率压降 **59.6%** 且避免跨领域遗忘（全局混合折扣会摧毁稳定域，使准确率从 84.6% 暴跌至 46.6%），以及 **SNIPS / Doubly Robust** 如何修正朴素匹配估计高达 +13.25 个百分点的选择偏差。

---

## 正文

### 1. M11：BD 最优主动提问、信息价值（VOI）与反事实剪枝

#### 1.1 Unknown $\neq$ 随机变量，以及纯信息增益（IG）为何失效

M11 将 BD（Business Discovery）提问界定为**有成本的稀缺证据资源配置问题**，并划分六类不同性质的未知（已存在未获取事实、未来随机事件、尚未拍板的决策、未测量参数、未建模因素、多方目标冲突）。核心铁律是**“概率模型不能替代事实获取”**——缺乏先验依据时严禁让 LLM 捏造点概率，而须保留 `UNKNOWN` 或条件分支（`open_fork`）。

纯香农信息增益 $IG(q) = H(X) - \mathbb{E}_{Y_q}[H(X\mid Y_q)] = I(X; Y_q)$ 只度量统计不确定性减少量，不关联业务后果。若存在高熵、廉价、准确但**与决策无关**的干扰问题，最大化 IG 会被它彻底劫持。

#### 1.2 EVSI、EVPI、决策翻转剪枝定理与两步前瞻动态规划

借鉴 Howard（1966）信息价值理论，对潜在业务状态 $\omega \in \Omega$、下游行动 $a \in \mathcal{A}$、效用 $U(a, \omega)$ 与已有证据 $E$，定义**样本信息期望价值（EVSI）**与**完全信息期望价值（EVPI）**：

$$V(E) = \max_{a \in \mathcal{A}} \mathbb{E}[U(a, \omega) \mid E], \qquad \operatorname{EVSI}(q \mid E) = \mathbb{E}_y[V(E, y)] - V(E)$$

$$\operatorname{EVPI} = \mathbb{E}_\omega\big[\max_a U(a,\omega)\big] - \max_a \mathbb{E}_\omega[U(a,\omega)], \qquad 0 \le \operatorname{EVSI}(q) \le \operatorname{EVPI}$$

**决策翻转剪枝定理**：若无论问题 $q$ 回答为何，$a^*$ 均保持不变，由全期望定律立得 $\operatorname{EVSI}(q) = 0$——从数学上严格证明了本仓库 BD `fork_gate`（仅保留具有真实 `decision_flip` 的问题）的合理性！

**互补联合提问导致适应性次模失效（AND 门反例）**：当立项需**同时**满足价值 $A=1$ 且可行 $B=1$ 时，单独问 $A$ 或 $B$ 均无法翻转初始暂缓决策，导致一步短视 $\operatorname{EVSI}(A)=\operatorname{EVSI}(B)=0$ 而过早停问；而两步序贯策略（先问 $A$，仅当 $A=1$ 再问 $B$）获得显著正净收益（示例净值 +2.4）。这表明提问价值呈超模互补（违背 Golovin & Krause, 2011 适应性次模），必须以有限时域 Bellman 递归规划（Kaelbling et al., 1998 POMDP 简化版）：

$$J_h(b, Q) = \max\!\left\{\, V(b),\; \max_{q \in Q}\Big[-C(q) + \mathbb{E}_y\, J_{h-1}\big(b', Q \setminus \{q\}\big)\Big] \,\right\}, \qquad J_0(b, Q) = V(b)$$

#### 1.3 Proof Obligation 硬边界、六档降级托底与 M11 精确实验

- **证明义务优先**：将问题划分为 $Q = Q_{\text{mandatory}} \cup Q_{\text{optional}}$；对于审计/合规必证项 $Q_{\text{mandatory}}$，VOI 绝不可跳过，而仅用于在**多种合规取证动作** $a_{\text{info}} \in \{\text{ask}, \text{search}, \text{calculate}, \text{test}, \text{consult}\}$ 中寻最小成本路径（“强制的是证据义务，而不是某一句提问”）。
- **无概率时的六档降级托底**：无明确命题（开放探索）$\to$ 有命题与依赖（证明图逆向切片 $Q_c = \{u \in \operatorname{Ancestors}(c) : \operatorname{status}(u)=\text{UNKNOWN}\}$）$\to$ 已知区间（反事实敏感度 $S_i = \max_{x_i,x_i'} |g(x_i)-g(x_i')|$）$\to$ 已知损益边界（**Minimax Regret** $R^*(\Omega_E) = \min_a \max_{\omega\in\Omega_E}[\max_{a'} U(a',\omega)-U(a,\omega)]$）$\to$ 有可靠先验（EVSI）$\to$ 完整观测模型（多步 DP）。
- **M11 精确积分实验结果（`htr_m11_results.csv`，600 场景 = 300 加法 + 300 耦合，4,200 行）**：
  - `entropy_2` 信息增益最高（**1.500 bits**），却在 **600/600** 场景首问无关干扰项 $D$，总净收益为负（**-0.1920**），432/600 场景不如不问；
  - 一步短视 `net_evsi_2` 在 **206/600** 场景（耦合组 164/300）过早停在 0 问；
  - 两步前瞻 `optimal_2` 净收益达 **0.8899**（加法组较短视 +5.2%，**耦合组 +120.2%**，且几乎追平四步 `optimal_4` 的 0.8911，零负收益场景）；
  - 高估信度 `optimistic_2`（误设 $r=0.99$）导致提问成本飙升（$0.4717 \to 0.6177$）、负面放行风险上升（$5.79\% \to 7.62\%$），并产生 **140/600** 净亏损案例。

---

### 2. M12：Skill 长期演化、持续学习、OPE 离线评估与发布门禁

#### 2.1 五层级学习与三演化闭环

M12 严禁把“改业务事实”与“改算法参数”混为一谈，划分 **5 层级学习**（L1 事实更新 $\to$ L2 参数学习 $\to$ L3 规则/反例修订 $\to$ L4 模型结构扩容 $\to$ L5 元学习机制演化）与 **3 大闭环**（Loop 1 任务内 CEC 迭代；Loop 2 跨任务 ELS 影子参数训练与回归测试；Loop 3 经由反身 BD 假说检验的正式 Skill 版本演进）。

#### 2.2 概念漂移、分层持续学习与安全上下文强盗

针对四种分布漂移（输入协变量漂移、概念漂移 $P_t(Y\mid X)$、评判标准漂移、结构特征不足；Gama et al., 2014），M12 提出：
1. **投影在线更新与分域折扣遗忘**：$\theta_{t+1} = \Pi_{\Theta_K}[\theta_t - \eta_t \nabla_\theta \ell(\theta_t; D_t)]$，按半衰期 $h = \frac{\ln(0.5)}{\ln \gamma}$ 对陈旧样本衰减（$\gamma=0.97$ 对应 $h \approx 22.8$），但**遗忘必须按业务域隔离**，严禁全局混合衰减造成跨领域灾难性遗忘。
2. **分层参数分解与防遗忘正则**（直接兼容未来“听众模型”扩展！）：
   $$\theta_{d,a} = \theta_{\text{global}} + \delta_d + \delta_a + \delta_{d,a}$$
   （全局共享视觉规律 $\theta_{\text{global}}$ + 业务域偏置 $\delta_d$ + **听众画像偏置 $\delta_a$** + 域×听众交互项 $\delta_{d,a}$，小样本下向全局收缩，辅以经验回放或 EWC 重要度正则 $\frac{\lambda}{2}\sum_j F_j(\theta_j-\theta_j^{\text{old}})^2$，Kirkpatrick et al., 2017）。
3. **安全约束探索（LinUCB / $\varepsilon$-Greedy / Thompson）**：仅在已通过事实、语义与几何硬门禁的合法候选内探索，且优先在影子评测或内部对照中完成。

*非平稳强盗实验（`htr_m12_bandit_results.csv`，60 种子 × 1,500 步，域 B 在 Phase 2 发生偏好漂移而域 A 不变）*：
- 冻结旧策略 `frozen` 在 Phase 2 预期成功率跌至 **44.52%**（不适用率 55.48%）；
- 分域折扣探索 `discount_eps` 在 Phase 2 恢复至 **77.56%**（**不适用率相对下降 -59.6%**），且在 Phase 3 域 A 回归后仍保住 **82.64%**；
- 全局混合折扣 `pooled_discount_eps` 在域 B 流量激增期间（90% 流量）将稳定的域 A 准确率从 84.58% **摧毁至 46.57%**（Top-1 跌至 12.85%），直接证明**跨领域隔离的生死必要性**！

#### 2.3 离线策略评估（OPE）、漂移检测与发布统计学门禁

- **离线策略评估（IPS / SNIPS / Doubly Robust）**：历史日志受旧策略 $\mu(a\mid x)$ 选择偏差污染。采用自归一化逆倾向加权（SNIPS）与双重稳健估计（Dudík, Langford & Li, 2011），并以有效样本量 $ESS = \frac{(\sum w_i)^2}{\sum w_i^2}$ 监控倾向覆盖度：
  $$\widehat{V}_{\text{SNIPS}}(\pi) = \frac{\sum_{i=1}^N w_i r_i}{\sum_{i=1}^N w_i}, \qquad \widehat{V}_{\text{DR}} = \frac{1}{N}\sum_{i=1}^N \left[\sum_a \pi(a\mid x_i)\hat{r}(x_i,a) + w_i\big(r_i - \hat{r}(x_i,a_i)\big)\right]$$
  *OPE 实验（`htr_m12_ope_results.csv`，60 种子 × 3,000 日志，真值 $V(\pi)=75.00\%$）*：朴素匹配均值 `matched_naive` 高估至 **88.25%（偏差 +13.25 pp）**；错误模型直接预测低估至 62.48%（-12.52 pp）；而 `snips`（**74.95%，偏差 -0.05 pp，RMSE 2.88 pp**）与即便带错误预测器的 `dr_wrong`（**74.78%，偏差 -0.22 pp**）均近无偏还原真值（平均 $ESS=282.7 \ll 3,000$）。
- **漂移报警与统计学发版门禁**：采用单边 CUSUM（$S_t = \max(0, S_{t-1}+e_t-\mu_0-k) > h$）与 ADWIN（Bifet & Gavaldà, 2007）；Champion–Challenger 发布须同时通过全局显著占优 $LCB_{1-\alpha}(\mathbb{E}[\Delta]) > \delta$ 与关键分域非劣性 $LCB(\Delta_d) \ge -\epsilon_d$；对于 $n$ 次独立测试 0 严重错误，真实错误率 95% 置信上界为 $p_{\max} = 1 - 0.05^{1/n}$（$n=100 \implies 2.95\%$，降到 $<1\%$ 须 $n \ge 299$）。

---

### 3. M01–M12 最终归并：三类核心优化问题与噪声分层治理

十二轮数学研究最终收敛为**相互联动但绝不揉成一团梯度黑盒的三大核心问题**：

1. **运行时表达决策（HTR：DAE + PDI + PLE + CEC）**：$z^* = \arg\max_{z \in \mathcal{Z}(K)} \mathbb{E}_\theta[U(z)]$
2. **主动知识获取（BD，硬证据义务单列）**：$q^* = \arg\max_q \big[\operatorname{VOI}(q) - C(q)\big]$
3. **长期版本演化（ELS）**：$(\mathcal{M}^*, \theta^*) = \arg\min_{\mathcal{M},\,\theta \in \Theta_K} \big[R_{\text{val}} + \lambda C(\mathcal{M}) + \gamma R_{\text{reg}}\big]$

总纲格言：**“能够被逻辑证明的错误，用逻辑消除；能够被统计学习改善的错误，用数学优化减少；由知识不足产生的错误，通过获取知识解决。”** 工程实施明确优先 **Phase 0–2（确定性契约 + 可解释可行域与基础评分/日志）**，将 EWC、ADMM、复杂 RL 与 NSGA-II 理性延后至真实样本闭环建成之后。

---

## 引用

1. Howard, R. A. (1966). *Information Value Theory*. IEEE Transactions on Systems Science and Cybernetics.
2. Settles, B. (2009). *Active Learning Literature Survey*. University of Wisconsin–Madison Technical Report.
3. Golovin, D., & Krause, A. (2011). *Adaptive Submodularity: Theory and Applications in Active Learning and Stochastic Optimization*. JAIR.
4. Kaelbling, L. P., Littman, M. L., & Cassandra, A. R. (1998). *Planning and acting in partially observable stochastic domains* (POMDP). Artificial Intelligence.
5. Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., & Bouchachia, A. (2014). *A Survey on Concept Drift Adaptation*. ACM Computing Surveys.
6. Kirkpatrick, J., et al. (2017). *Overcoming catastrophic forgetting in neural networks* (EWC). PNAS.
7. Li, L., Chu, W., Langford, J., & Schapire, R. E. (2010). *A Contextual-Bandit Approach to Personalized News Article Recommendation* (LinUCB). WWW.
8. Dudík, M., Langford, J., & Li, L. (2011). *Doubly Robust Policy Evaluation and Learning*. ICML.
9. Bifet, A., & Gavaldà, R. (2007). *Learning from Time-Changing Data with Adaptive Windowing* (ADWIN). SDM / SIAM.
10. 原始内部研究语料：`doc/20261208/responese.md` (L9021–L10852)、`htr_m11_experiment.py`、`htr_m11_results.csv`、`htr_m12_experiment.py`、`htr_m12_bandit_results.csv`、`htr_m12_ope_results.csv`。
