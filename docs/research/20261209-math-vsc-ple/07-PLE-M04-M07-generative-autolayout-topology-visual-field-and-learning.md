# HTR 数学模型与视觉认知研究报告（阶段七：PLE-M04–M07）——生成式自动排版、拓扑路由、二维视觉场与布局偏好学习

## 摘要

本报告系统研究 `How-to-Report`（HTR）PPT 排版引擎（PLE）进阶优化的后四个阶段：**PLE-M04 无模板生成式自动排版（Shape Curve 与区间动态规划）**、**PLE-M05 局部约束求解与拓扑自动布局（PAVA、Fenwick 树交叉计数、邻接交换与方向感知 A*）**、**PLE-M06 二维空间几何与视觉场度量（最大空矩形 MER、欧氏距离变换 EDT 与 Jensen–Shannon 散度）**以及**PLE-M07 布局偏好学习与鲁棒排序**。研究深入剖析了每个前沿模块的数学最优性、实测数量级加速（如 Shape Curve 合并 **552.1×**、A* 坐标压缩路由 **305.1×**、Fenwick 交叉计数 **57.9×**、MER 单调栈 **35.4×**），同时严格记录了 5 项高价值负实验结论（Beam 截断误报不可行、PowerPoint 原生箭头不支持非直线折线、二维差分数组反而慢 2.1×、强偏好漂移使学得权重劣于均匀权重、主动学习劣于分层随机采样），据此为 HTR 制定了清晰的“**本期立即可落地 vs. 远期预留**”分界线。

---

## 正文

### 1. PLE-M04：无模板生成式自动排版——VLSI 形状曲线与区间 DP

#### 1.1 切片树组合爆炸与 VLSI 形状曲线合并

将 $n$ 个内容块通过水平/垂直切分（Slicing Floorplan）组织成无模板页面，其可行切片树总数服从大 Schröder / 扩展 Catalan 组合爆炸：

$$N(n) = 2^{n-1} \frac{1}{n} \binom{2n - 2}{n - 1}$$

当 $n=10$ 时已达 **$2.49 \times 10^6$** 种拓扑，$n=12$ 时飙升至 **$1.204 \times 10^8$** 种，穷举不可行。

借鉴超大规模集成电路布图理论（Stockmeyer 1983; Shi 1996），每个子树只需维护其宽度-高度 Pareto 非支配**形状曲线（Shape Curve）** $\mathcal{S} = \{(w_k, h_k)\}$（按 $w$ 严格递增、$h$ 严格递减排列）。两个有序曲线 $\mathcal{S}_A$（长度 $a$）与 $\mathcal{S}_B$（长度 $b$）的水平并排（$w = w_A + w_B,\ h = \max(h_A, h_B)$）或垂直堆叠（$w = \max(w_A, w_B),\ h = h_A + h_B$）可通过**双指针线性扫描**在 $O(a + b)$ 时间内完成精确合并，替代朴素 $O(ab)$ 笛卡尔积：
- 256 点曲线合并实测提速 **552.1×**，内存从 `14,105 KiB` 降至 `27.9 KiB`；
- 在 $n=12$ 完整区间 DP 中，较穷举提速 **8.51×**（`342.7 ms → 40.3 ms`），峰值内存下降 **-65.9%**（`1,253 → 427 KiB`），且 **160 / 160** 组随机算例与暴力穷举严格一致。

#### 1.2 `cap_study` 负实验与“绝不因截断误报不可行”原则

在紧约束页面的 Beam 截断实验（`cap_study`）中，若将每个区间保留的形状曲线点数固定截断在 `cap = 2 / 4 / 8`，仅分别能找到 **`35.3% / 58.8% / 88.2%`** 的真实可行解。这确立了生成式搜索的一条硬工程铁律：**截断近似搜索找不到解时，必须返回 `search_incomplete` 并按需渐进扩容预算，严禁误报“页面布局不可行”。**

> **本期决策**：鉴于 HTR 当前架构稳固期仍以中层 Storybook 组件树（`page.blocks`）为主轨，M04 完整生成式切片树列为**下阶段预留能力（文档留档）**，不在本轮强行替换现有确定性页面模板体系。

---

### 2. PLE-M05：局部约束求解与拓扑图自动布局

PLE-M05 聚焦 HTR 流程图、架构图与泳道图（`presentation_topology.py`）的四大几何核心：

#### 2.1 有界加权 PAVA（一维单调保序最小二乘 $O(n)$）

在单层内排列 $n$ 个节点，要求节点中心 $x_i$ 贴近目标坐标 $t_i$（如父/子节点重心），同时满足最小间距 $x_{i+1} - x_i \ge g_i$ 与容器边界 $[L_i, R_i]$：

$$\min_{x} \;\sum_{i=1}^{n} a_i (x_i - t_i)^2 \quad \text{s.t.} \quad x_{i+1} - x_i \ge g_i,\quad L_i \le x_i \le R_i$$

令偏移前缀和 $o_i = \sum_{k < i} g_k$ 并作变量替换 $z_i = x_i - o_i$，问题立即化归为标准有界保序回归（Isotonic Regression, $z_1 \le \dots \le z_n$），通过**池化相邻违例者算法（Bounded Weighted PAVA）**以栈维护合并块，在严格 $O(n)$ 时间内求出全局解析最优解——在 **200 / 200** 组测试中与 SciPy SLSQP 数值优化器误差低至 **`3.44e-10`**。

#### 2.2 Fenwick 树（树状数组）双层交叉计数 $O(e \log v + v)$ 与邻接交换局部搜索（**本期直接落地 `presentation_topology.py`！**）

Sugiyama 分层图排版的视觉清晰度高度依赖最小化层间边交叉数。朴素两两比对边交叉耗时 $O(e^2)$，采用 Barth, Mutzel & Jünger（2004）基于**树状数组（Binary Indexed Tree / Fenwick Tree）**的逆序对统计方法，复杂度骤降至 $O(e \log v + v)$：
- **1,200 / 1,200** 项差分完全一致；
- 实测提速 **1.46× – 57.89×**（256 边 **14.4×**，1,024 边 **57.9×**）。

更重要的是，在现有重心法（Barycenter）上下往返扫描基础上，增加**最优状态快照保留（Best-State Retention）**与**有界相邻交换局部搜索（Bounded Adjacent Swap Local Search）**：
- 在 200 张 4 层随机拓扑图实测中，总交叉数进一步下降 **-11.43%**（`11,005 → 9,747`），**152 / 200 张图交叉减少、0 张图变差**（严格单调不增保证！）。
- 该升级代码量精简、100% 确定性且无外部依赖，直接适用于 HTR `presentation_topology.py` 的 `ranked()` 排序内核。

#### 2.3 坐标压缩网格上的方向感知 A* 正交连线（与 PPT 原生编辑性阻塞项）

面向避障正交布线（Orthogonal Routing），PLE-M05 在避障边界的坐标压缩 Hanan 网格（点数 $O(b^2)$）上定义带入边方向的状态 $(x, y, d) \in V \times \{N, S, E, W\}$，将拐弯惩罚直接并入边权，用曼哈顿下界启发执行方向感知 A*（Wybrow et al., 2010）：
- **120 / 120** 与全网格 Dijkstra 严格等长；
- 在 `160×120` 网格上提速 **305.1×**、内存减少 **-99.72%**。

> **关键集成阻塞记录（PowerPoint 原生可编辑性）**：审计 `runtime/ppt-engine` 发现当前 `SceneRenderer.connector()` 仅允许直线预设携带箭头标记，不支持多段折线原生箭头。因此正交 A* 路由需先配套建立统一 `Route IR` 与原生折线箭头渲染能力，列为下阶段迭代项写入规划文档。

---

### 3. PLE-M06：二维空间几何、最大空矩形与视觉场散度

#### 3.1 坐标压缩上的最大空矩形（MER）单调栈 $O(PQ)$（**本期落地遥测诊断**）

要精确诊断页面是否存在大片“死角留白”或为新增悬浮注释寻找最大安全空槽，只需将所有内容块的 $x, y$ 边界坐标去重排序构造精确坐标压缩网格（维度 $P \times Q$，在单页 $\le 40$ 元素时典型仅 $20 \times 20$），逐行维护向上连续空闲高度并用**单调递增栈**在线性时间内求出全局精确最大空矩形（Maximum Empty Rectangle, MER）：
- **300 / 300** 与穷举法完全精确一致；
- 在 `192×192` 栅格上提速 **35.4×**；且因在坐标压缩格上运行，在 HTR 页面级只需微秒级耗时即可给出精确像素级空洞占比！

#### 3.2 欧氏距离变换（EDT）与三类空间场图 + Jensen–Shannon 散度

1. **线性时间精确 EDT（Felzenszwalb & Huttenlocher 2012）**：通过抛物线下包络在 $O(PQ)$ 时间内计算全画布任意点到最近图元的精确欧氏距离（250/250 精确一致，提速 **51.2×**），可用于连续拥挤度诊断。
2. **三场分离与“孤岛细条欺骗（Outlier Sliver Trick）”破解**：
   - 将页面空间清晰解耦为三张场图：`placement_blocked`（物理禁放区）、`observed_visual`（实际视觉质量分布 $P$）与 `target_visual`（由版式意图声明的目标分布 $Q$，如左重右轻或中心聚焦，并显式排除 `reserved_negative_space` 战略留白）。
   - 用对称有界的 **Jensen–Shannon 散度（Lin 1991）**评估视觉重心契合度：
     $$\operatorname{JSD}_2(P \,\|\, Q) = \frac{1}{2} D_{\mathrm{KL}}(P \,\|\, M) + \frac{1}{2} D_{\mathrm{KL}}(Q \,\|\, M) \in [0, 1], \qquad M = \frac{1}{2}(P + Q)$$
   - **经典反例证明**：当一页主体全部挤在左侧 36.7% 区域、仅在最右边缘放一根极细小色条时，朴素 `bbox_width` 覆盖率会被骗从 `36.7%` 暴涨至 `91.7%`（误判“充满画布”），而 $\operatorname{JSD}_2$ 稳定保持在 **`0.618`** 准确揭穿失衡！同时，同一版面在声明“左侧聚焦”意图下得 `0.180`（优秀），而在“居中对称”意图下得 `0.388`（偏离），避免了机械一刀切。

#### 3.3 负实验警示：严禁在 HTR 页面规模使用二维差分数组

PLE-M06 实测对比发现，用二维差分数组 + `cumsum` 栅格化几十个布局框比直接二维切片赋值**慢 2.1× 且内存高出 24×**。因此 HTR 空间诊断一律采用坐标压缩 + 直接标记，绝不引入二维差分数组。

---

### 4. PLE-M07：上下文布局偏好学习与防漂移托底

#### 4.1 8 维归一化损耗向量与情景残差建模

将页面布局质量编码为 8 维无量纲损耗向量 $z \in [0, 1]^8$（涵盖留白失衡、拥挤度、字号降级、对齐断裂、纵横比失真、视觉重心偏移等），在不同汇报情景 $c$（如高管速览 vs. 详表复核）下定义非负情景权重：

$$\theta_c = \theta_0 + \Delta \theta_c \ge 0$$

通过带对称翻转噪声 $q = \epsilon + (1 - 2\epsilon)p$ 的 Bradley–Terry 目标离线拟合，在线对 $C$ 个候选仅需 $O(Cd)$ 点积打分。在 15% 标签翻转噪声的基准上：

| 排序权重模型 | 测试集配对准确率 | 核心启示 |
| :--- | :---: | :--- |
| 均匀权重（Uniform） | 54.90% | 未区分指标重要性 |
| 全局学习权重（Global） | 56.88% | 跨场景平均几乎抵消了所有信号（仅 +1.98 pp） |
| **情景条件权重（Context）** | **90.78% (+33.90 pp)** | **情景与受众条件化比损失函数调参重要一个数量级** |
| **情景 + 噪声校正（Context + Noise）** | **91.30%** | 在条件化基础上进一步稳健提升 |

此外，引入特征扰动区间 $\pm 0.01$ 的**区间鲁棒排序认证**后，引擎可对 **73.80%** 的页面给出确定胜出认证，且认证集合内实现 **0 认证错误（0% certified error）**。

#### 4.2 两项必须铭记的负实验教训

1. **强偏好漂移防崩塌**：当目标组织审美/情景发生剧烈漂移时，离线学得的权重准确率骤降至 **36.88%**，远低于朴素均匀权重（**56.30%**）！这再次印证了用户要求的**“托底机制”**：任何学习权重都必须挂载漂移检测器与安全默认回退（Fallback to Safe Heuristic）。
2. **主动学习反负向效应**：在 120 条标注预算下，基于不确定性的主动学习准确率（**49.35%**）反而**低于**简单随机采样（**51.57%**），原因是早期不准的模型叠加噪声标签导致错误聚焦。因此未来人类数据采集阶段应坚持**“分层均衡 + 随机采样 + 线上失败案例回流”**，切忌盲目上线主动学习器。

---

### 5. PLE-M01–M07 工程落地分级总表

| 模块 | 本期（v0.36.0）直接落地 | 留档预留（后续迭代） | 明确否决（负实验避坑） |
| :--- | :--- | :--- | :--- |
| **PLE-M02** | 单遍 Grid 索引、Span DAG 溢出救援、DP Pareto、自适应线段树并集（$n\ge 96$）、自适应断点回退（`rounds>4`） | 有限上界 `fr` 混合弹性扩展 | 小 $m$ 无条件替换 Breakpoint Search |
| **PLE-M03** | 有界字节预算 `LayoutSessionCache`（L1 文本断行 + 固有尺寸 + 自动 Cache Bypass） | 跨进程持久化磁盘 AST 增量缓存 | 无 Bypass 盲目全量缓存 |
| **PLE-M04** | — | 形状曲线区间 DP 无模板局部子容器排版 | 固定小 Beam 截断并误报不可行 |
| **PLE-M05** | Fenwick 树交叉计数 + 最优快照 + 有界邻接交换（`presentation_topology.py`） | Bounded PAVA 节点精排、Route IR + A* 原生正交折线箭头 | 在无原生折线箭头支持前强塞伪连接线 |
| **PLE-M06** | 坐标压缩 MER 单调栈 + 视觉重心平衡诊断遥测（advisory） | 连续 EDT 拥挤热图与多意图 JSD 视觉场评分 | 二维差分数组 + `cumsum` |
| **PLE-M07** | 8 维损耗向量与 `audience_profile` 情景权重调制接口 + 零偏回退 | 真实人类分层标注集离线校准 + 漂移检测器 | 早期冷启动上线主动学习采样 |

---

## 引用

1. **本项目一手研究文档与实验代码**：
   - `doc/20261208/ppt egine optimization/ppt egine optimization.md`（L1781–L4151，PLE-M04–M07 理论、算法实现与正负实验结论）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M04-research-kit/`（Shape Curve、区间 DP 与 `cap_study` 负实验）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M05-research-kit/`（Bounded PAVA、Fenwick 交叉计数、邻接交换与方向感知 A*）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M06-research-kit/`（MER 单调栈、EDT、三空间场图、JSD 散度与二维差分负实验）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M07-research-kit/`（8 维损耗向量、情景条件 BT、区间认证与漂移/主动学习负实验）
2. **经典学术文献**：
   - Stockmeyer, L. (1983). *Optimal Orientations of Cells in Slicing Floorplan Designs*. Information and Control, 57(2–3), 91–101.
   - Shi, W. (1996). *A Fast Algorithm for Area Minimization of Slicing Floorplans*. IEEE Trans. CAD, 15(10), 1252–1259.
   - Barlow, R. E., Bartholomew, D. J., Bremner, J. M., & Brunk, H. D. (1972). *Statistical Inference under Order Restrictions* (PAVA). Wiley.
   - Barth, W., Mutzel, P., & Jünger, M. (2004). *Simple and Efficient Bilayer Cross Counting*. Journal of Graph Algorithms and Applications, 8(2), 179–194.
   - Wybrow, M., Marriott, K., & Stuckey, P. J. (2010). *Orthogonal Connector Routing*. Graph Drawing (GD 2009), LNCS 5849, 219–231.
   - Felzenszwalb, P. F., & Huttenlocher, D. P. (2012). *Distance Transforms of Sampled Functions*. Theory of Computing, 8(19), 415–428.
   - Lin, J. (1991). *Divergence Measures Based on the Shannon Entropy*. IEEE Trans. Information Theory, 37(1), 145–151.
