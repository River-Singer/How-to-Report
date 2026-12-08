# HTR 数学模型与视觉认知研究报告（阶段三：M06–M07）——偏好排序、次模组合优化与视觉信息效率

## 摘要

本报告系统整理 `How-to-Report`（HTR）视觉决策模型的第六与第七阶段：**M06 相对设计偏好学习、排序优化与整稿次模组合（Preference Learning, Ranking & Submodular Slate Optimization）**，以及**M07 信息论、视觉感知与认知效率（Information Theory, Visual Perception & Cognitive Efficiency）**。M06 证明了从单点分类走向 Pairwise（Bradley–Terry）与 Listwise（Plackett–Luce / ListMLE）排序、显式隔离展示位置偏差、用组合 Hodge 理论（HodgeRank）诊断不可压缩的多利益方环状偏好冲突、以及用**次模义务覆盖边际增益（$1-1/e\approx 63.21\%$ 贪心保障）**替代 Top-$K$ 单体拼凑的必要性（在高重叠环境中边际贪心将加权覆盖率从 60.85% 提升至 88.94%，+28.09 个百分点）。M07 则将汇报视觉建模为有噪通信信道 $S \to V \to O \to \widehat{S}$，以率失真理论（Rate–Distortion）、有界注意力“注水算法（Water-Filling）”、拥挤度模型与 5s/15s/45s 限时鲁棒实验揭示了“单页高密堆叠导致核心结论理解率暴跌”的数学机制，并建立了以时间预算约束下的决策效用最大化与核心结论最低理解率硬门禁为核心的统一目标函数。

---

## 正文

### 1. M06：偏好学习、位置去偏、HodgeRank 与次模组合优化

#### 1.1 从单点分类到 Listwise 排序（Plackett–Luce 与 ListMLE）

汇报制图中，多个候选视觉资产往往同时合法，核心问题不是二分类“合不合法”，而是**在可行集合内按表达优劣排序**。若从 $n$ 个候选的完整排序机械拆出 $\binom{n}{2}$ 个成对样本（如 6 项拆出 15 对）并当作独立观测，会虚增有效样本量、造成后验不确定性过度自信。

为此，M06 在 Bradley–Terry 成对模型 $P(A \succ B) = \sigma(U_A - U_B)$ 基础上引入无放回序贯选择的 **Plackett–Luce** 模型与 **ListMLE** 负对数似然损失（Xia et al., 2008）：

$$P(\pi \mid x) = \prod_{k=1}^{n} \frac{\exp(U_{\pi_k})}{\sum_{j=k}^{n} \exp(U_{\pi_j})}, \qquad L_{\text{list}} = \sum_{k=1}^{n} \left[\log \sum_{j=k}^{n} e^{U_{\pi_j}} - U_{\pi_k}\right]$$

当效用线性 $U_i = \theta^\top \phi(x, v_i)$ 且叠加 L2 正则 $\frac{\lambda}{2}\|\theta\|_2^2$ 时，每一项 Log-Sum-Exp 均为凸函数，整体光滑强凸，可直接用 L-BFGS-B 求得全局最优解。排序评价采用 **NDCG@K**（Järvelin & Kekäläinen, 2002），并在 P2 阶段预留 LambdaRank 梯度加权 $g_{ij} = |\Delta \mathrm{NDCG}_{ij}|(p_{ij}-y_{ij})(\phi_i-\phi_j)$（注意其破坏全局强凸性，V1 仍以 Bradley–Terry / ListMLE 为主）。

#### 1.2 展示位置偏差隔离与 HodgeRank 环状偏好诊断

- **位置混杂偏差**：无论是人工评审还是 LLM-as-a-Judge（Zheng et al., 2023），排在首位的候选都存在系统性展示偏差。M06 在训练期显式引入位置协变量 $h(k_i)$（推理期剥离）：
  $$\widetilde{U}_i = \theta^\top \phi_i + \gamma \, h(k_i) + \varepsilon_i$$
  *实验验证（`htr_m06_experiment.py`，30 种子，真实权重 $\theta^*=(1.2, 0.8, -0.9)$，位置偏差 $\gamma^*=1.8$）*：在混杂展示环境（`confounded_position`）下，未去偏的 Pairwise/Listwise 均把 $\hat{w}_3$ 学反符号（$-0.9 \to +0.29$），Top-1 骤降至 **50.82% / 50.94%**；加入位置协变量后恢复至 **94.44% / 95.61%**；若叠加小规模随机化展示顺序，Listwise Top-1 达 **97.89%**，$\hat{w}_3 = -0.8964$ 精准还原真值。（注：经源码审计，原实验脚本 L75 误对训练集特征 `X` 而非留出测试集 `Xt` 调用 `evaluate`，但评测对象为无噪真实效用 `X @ TRUE`，方向性结论仍成立，工程复用时须修正为严格留出评估。）
- **多利益方冲突与 HodgeRank**：Condorcet 投票悖论表明，财务、采购、运营、技术与高管各自传递的偏好汇总后可呈现 $A \succ B \succ C \succ A$ 的环状冲突。借鉴组合 Hodge 理论（Jiang et al., 2011），对斜对称成对偏好流 $a_{ij} = -a_{ji}$ 做加权最小二乘全局势能投影与正交分解：
  $$s^* = \arg\min_s \sum_{(i,j)\in E} w_{ij}\big[a_{ij} - (s_j - s_i)\big]^2, \qquad a = \operatorname{grad} s + \operatorname{curl}^* \omega + h, \qquad \rho_{\text{cycle}} = \frac{\|r\|_W^2}{\|a\|_W^2}$$
  环状残差比 $\rho_{\text{cycle}}$ 高说明冲突源于不同受众目标分歧，**不可强压成单一一维排名**，须转向条件化/分听众模型。

#### 1.3 整稿不是排行榜：次模义务覆盖与互补性边界

选出 Top-3 单体最高分图（如 3 张不同风格的进度图）总分虽高，却只覆盖 1 类表达义务；而互补组合（甘特 + 风险矩阵 + 决策卡）单体分略低，却完整覆盖 3 类义务。M06 给出语义义务覆盖集合函数（$w_i, a_{iv}, U(v), \mu \ge 0$）：

$$F(S) = \sum_{i=1}^{m} w_i \max_{v \in S} a_{iv} + \mu \sum_{v \in S} U(v), \qquad \Delta_i(v \mid S) = \max\!\left(0,\; a_{iv} - \max_{u \in S} a_{iu}\right)$$

由于边际覆盖增益满足递减性 $F(A\cup\{v\})-F(A) \ge F(B\cup\{v\})-F(B)$（$A\subseteq B$），$F(S)$ 为单调非负次模函数。按 Nemhauser–Wolsey–Fisher（1978）定理，仅需 $O(nK)$ 次评估的边际贪心算法即可保证：

$$F(S_{\text{greedy}}) \ge \left(1 - \frac{1}{e}\right) F(S^*) \approx 63.21\%$$

*实验验证（`htr_m06_slate_results.csv`，12 候选选 4 项、8 项义务、600 场景/组）*：
- 在高重叠候选池（`high_overlap`）中，`top_singleton` 加权覆盖率仅 **60.85%**（仅 3/185 可行全覆盖），MMR 提至 **76.40%**（49/185），而 `marginal_greedy` 飙升至 **88.94%**（**184/185** 全覆盖，目标值达穷举最优的 **99.88%**，82.33% 场景精确命中全局最优！）。
- **超模互补边界**：若两张图存在协同证明链（如成本降幅数据 + 落地路径，$\beta_{uv} > 0$），目标扩展为 $F(S) = F_{\text{cov}}(S) + \sum_{v\in S} U(v) + \sum_{\{u,v\}\subseteq S}\beta_{uv}$，此时次模性失效，需要 DAE 介入并采用局部搜索或整数规划。

---

### 2. M07：信息论、认知负荷与视觉表达效率

#### 2.1 有噪通信信道、条件互信息与率失真压缩

M07 将汇报理解形式化为四阶马尔可夫通信链（Shannon, 1948）：

$$S \xrightarrow{E} V \xrightarrow{P_A} O \xrightarrow{D_A} \widehat{S}$$

对均匀二元判断信道，误读率 $e$ 导致的互信息损失为 $I(S;\widehat{S}) = 1 - H_2(e)$：误读率从 5% 升至 20% 时，互信息由 **0.714 bit** 骤降至 **0.278 bit**（衰减超 60%）。听众既有先验知识 $K_A$ 进入条件互信息 $I(S; V \mid K_A)$（须基于证据确认，严禁仅凭职级臆测）。

然而纯互信息不区分业务利害（反向解码器 $e=1$ 互信息仍满格却结论全错）。M07 引入**率失真理论（Rate–Distortion）**与**非对称任务加权失真**（正确=0、残缺=0.5、漏看=1、误读成错误结论=3、违背关键事实/条件=硬红线）：

$$D_{\text{task}} = \sum_{i=1}^{m} w_i \, d_i(a_i, \widehat{a}_i), \qquad \min_{v} C_{\text{read}}(v) \quad \text{s.t.} \quad D_{\text{task}}(v) \le D_{\max},\; H_{\text{semantic}}(v)=1,\; Q_{\text{mandatory}} \subseteq Q(v)$$

#### 2.2 有界注意力“注水算法”、视觉拥挤与空间留白应力模型

- **注意力预算注水分配（Water-Filling）**：在有限视觉注意力预算 $\sum_{i=1}^n a_i \le B$ 与饱和理解假设 $p_i(a_i) = q_i(1 - e^{-k_i a_i})$ 下，由 KKT 条件得闭式最优分配：
  $$a_i^* = \max\!\left(0,\; \frac{1}{k_i} \ln\frac{w_i q_i k_i}{\lambda}\right)$$
  即资源自动向高权重、高理解效率的关键结论倾斜，背景细节被自然压低甚至清零，为 HTR 的“80/20 主次焦点与 65:35 非对称双图”提供了严格数学支撑。
- **认知负荷、拥挤度与密度极值假说**：吸收 Sweller（1988）认知负荷理论（保留必要关联负荷、压缩外在干扰负荷）与 Rosenholtz 等（2007）视觉杂乱度度量，构造 7 维复杂度代理 $C_{\text{read}}(v, A) = \beta_A^\top \phi_{\text{complexity}}(v)$ 与可证伪密度极值假说 $Q(d) = d e^{-\alpha d} \implies d^* = 1/\alpha$。
- **留白不是空面积比，而是语义距离映射**：对任意元素对 $(i,j)$，设其业务语义相关度 $s_{ij} \in [0,1]$，定义目标几何距离与应力损失（Stress Minimization）：
  $$d_{ij}^* = d_{\min} + (1 - s_{ij})(d_{\max} - d_{\min}), \qquad L_{\text{group}} = \sum_{i<j} w_{ij}\big(d_{ij} - d_{ij}^*\big)^2$$

#### 2.3 限时多世界鲁棒实验与统一视觉通信目标

M07 指出简单比值 $\eta = \text{有效信息}/\text{阅读时长}$ 存在“极简却不达标”病态，必须改在**真实时间预算 $T$ 下最大化决策效用**，并用混合效应 Logistic 模型 $\operatorname{logit}(p_{ijv}) = \theta^\top \phi(v, x_j) + b_i + c_j$ 分离设计效应、听众随机效应 $b_i$ 与案例难度 $c_j$。

*实验验证（`htr_m07_results.csv`，400 场景 × 3 时间预算 [5s/15s/45s] × 3 拥挤世界 = 21,600 行，10 项义务含 3 项核心必答）*：
- **5s 极短扫读（`nominal`）**：全塞 10 项的 `dense_uniform` 效用仅 **0.1150**（核心 3 项理解率跌至 **16.00%**）；精简核心的 `minimal_uniform` 效用跃升至 **0.3650**（核心理解率 **72.11%**）；`robust_opt` 达 **0.3666**。
- **15s 常规汇报（`nominal`）**：`nominal_opt`（均值 4.52 项）将总加权正确率从 `minimal_uniform` 的 50.91% 提至 **58.45%**，但代价是**核心 3 项平均理解率从 95.44% 跌至 85.93%（-9.51 pp）**——揭示了“总分吞噬核心结论”的风险，证明必须在统一目标中保留**核心主张最低理解率硬下限** $P_i(\text{correct} \mid v, T) \ge \tau_i$：

$$\max_{V, L, \pi}\; \mathbb{E}\big[U_{\text{decision}}(\widehat{S})\big] \quad \text{s.t.} \quad D_{\text{semantic}} \le D_{\max},\; P_i(\text{correct}) \ge \tau_i,\; C_{\text{time}} \le T,\; C_{\text{cognitive}} \le B_A,\; H_{\text{geometry}} = 1$$

---

## 引用

1. Bradley, R. A., & Terry, M. E. (1952). *Rank Analysis of Incomplete Block Designs: I. The Method of Paired Comparisons*. Biometrika.
2. Plackett, R. L. (1975). *The Analysis of Permutations*; Luce, R. D. (1959). *Individual Choice Behavior*.
3. Xia, F., Liu, T.-Y., Wang, J., Zhang, W., & Li, H. (2008). *Listwise Approach to Learning to Rank — Theory and Algorithm* (ListMLE). ICML.
4. Joachims, T., Swaminathan, A., & Schnabel, T. (2017). *Unbiased Learning-to-Rank with Biased Feedback*. WSDM.
5. Zheng, L., et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*. NeurIPS.
6. Jiang, X., Lim, L.-H., Yao, Y., & Ye, Y. (2011). *Statistical ranking and combinatorial Hodge theory* (HodgeRank). Mathematical Programming, 127(1), 203–244.
7. Järvelin, K., & Kekäläinen, J. (2002). *Cumulated Gain-Based Evaluation of IR Techniques* (NDCG). ACM TOIS.
8. Burges, C. J. C., Ragno, R., & Le, Q. V. (2006/2010). *LambdaRank*. NeurIPS / MSR-TR-2010-82.
9. Carbonell, J., & Goldstein, J. (1998). *The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries*. SIGIR.
10. Nemhauser, G. L., Wolsey, L. A., & Fisher, M. L. (1978). *An analysis of approximations for maximizing submodular set functions—I*. Mathematical Programming, 14.
11. Shannon, C. E. (1948). *A Mathematical Theory of Communication*. Bell System Technical Journal, 27.
12. Cleveland, W. S., & McGill, R. (1984). *Graphical Perception*. JASA; Heer, J., & Bostock, M. (2010). CHI; Borkin, M., et al. (2013/2016). IEEE TVCG; Saket, B., et al. (2019). IEEE TVCG.
13. Rosenholtz, R., Li, Y., & Nakano, L. (2007). *Measuring visual clutter*. Journal of Vision, 7(2):17.
14. Sweller, J. (1988). *Cognitive Load During Problem Solving*; Wolfe, J. M. (2021). *Guided Search 6.0*.
15. 原始内部研究语料：`doc/20261208/responese.md` (L4531–L6532)、`htr_m06_experiment.py`、`htr_m06_*.csv`、`htr_m07_experiment.py`、`htr_m07_results.csv`。
