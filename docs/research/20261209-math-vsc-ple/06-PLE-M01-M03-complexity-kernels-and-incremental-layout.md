# HTR 数学模型与视觉认知研究报告（阶段六：PLE-M01–M03）——排版引擎复杂度基线、确定性数学内核与增量缓存

## 摘要

本报告系统解析 `How-to-Report`（HTR）PPT 排版引擎（Presentation Layout Engine, PLE）优化研究的前三阶段：**PLE-M01 现有引擎数学映射与复杂度基线**、**PLE-M02 核心确定性数学内核升级（5 项核心算法，11,300 项差分验证全通）**与**PLE-M03 固有尺寸语义与增量计算缓存架构**。通过对 `presentation_layout.py`、`presentation_layout_quality.py`、`presentation_content_diagnostics.py`、`presentation_measurement.py` 与 `presentation_grid_planner.py` 等 8 个核心模块的源码级复杂度审计，本文厘清了跨列 Span 求解中的 **`150px → 110px` 假溢出数学缺陷**、Grid 遍历二次退化、Pareto 分层冗余与文本换行重复计算四大真实瓶颈；并特别提炼了来自负实验的两条关键工程纪律——**小规模问题禁用重型数据结构（自适应阈值门控）**与**全量主题切换自动旁路缓存（Cache Bypass）**——确保内核优化在任意规模下均实现零退化、100% 确定性复现。

---

## 正文

### 1. PLE-M01：现有排版引擎源码审计与复杂度基线

#### 1.1 八大核心模块的数学角色与当前 Schema 硬上限

PLE-M01 对基线 `b23503f`（v0.34.0，延续至 v0.35.0）的 8 个排版核心模块建立了“代码函数 → 数学问题 → 渐近复杂度”的精确映射，并确认了当前的确定性安全上界（Schema Caps）：
- 单页布局树节点数 $\le 256$、嵌套深度 $\le 12$、单容器子节点数 $\le 64$、Grid 轨道数 $\le 12$；
- Grid Planner 候选方案数 $C \le 96$、质量排序候选集 $C_{\text{qual}} \le 16$；
- 10 项待优化目标覆盖：尺寸分配、跨列 Span 极小宽度、Grid 行列扫描、矩形并集面积、Pareto 非支配排序、文本固有尺寸测量、候选间重复求解、无模板自动布局、拓扑边交叉与视觉场空白检测。

| 核心模块 | 关键函数 | 数学问题本质 | 基线复杂度 | 主要痛点 |
| :--- | :--- | :--- | :--- | :--- |
| `presentation_layout.py` | `_distribute`, `_fraction_sizes` | 带上下界凸二次背包 / 比例冻结 | $O(m^2)$ 最坏 | 极端冻结级联退化（注：小 $m$ 常数极小） |
| `presentation_layout.py` | `_span_requirements` | 差分约束系统 / 最长路径 | 启发式贪心 | **正确性缺陷：`150px` 假溢出（真实最小仅 `110px`）** |
| `presentation_layout.py` | `_Solver.grid` | 稀疏矩阵行列聚合 | $O(m(r + c))$ | 重复过滤遍历单元格，Grid 候选增多时显著放大 |
| `presentation_content_diagnostics.py` | `rectangle_union_area` | 2D 轴对齐矩形并集测度（Klee's Measure） | $O(n^2 \log n)$ | 密集图文/SVG 元素场景下扫描开销陡增 |
| `presentation_layout_quality.py` | `rank_layout_candidates` | $d$ 维多目标非支配排序（Pareto Front） | $O(d C^3)$ | 逐层反复扫描全集，且重复计算支配关系 |
| `presentation_measurement.py` | 文本换行与固有尺寸 | 贪心断行 / 二分定宽 | 无状态重算 | Grid Planner 评估数十候选时重复对同一段文本断行 |

---

### 2. PLE-M02：五大确定性数学内核与差分/微基准实证

PLE-M02 在独立研究套件 `HTR-PLE-M01..M02-research-kit` 中对 5 项经典组合/几何算法进行了 **11,300 / 11,300 项差分等价性验证** 与微基准测试，不仅拿到了高收益优化点，更发现了极为宝贵的**负结果边界**。

#### 2.1 M02-A：断点搜索凸二次背包（Breakpoint Search，`_distribute` / `_fraction_sizes`）

带上下界的比例缩放问题等价于一维可分凸二次背包（Kiwiel 2002）：

$$\min_{w} \;\sum_{i=1}^{m} \frac{(w_i - b_i)^2}{2 a_i} \quad \text{s.t.} \quad \sum_{i=1}^{m} w_i = S,\quad l_i \le w_i \le u_i$$

其 KKT 最优解呈分段线性单调函数：

$$w_i(\lambda) = \operatorname{clip}(b_i + \lambda a_i,\; l_i,\; u_i)$$

通过排序 $2m$ 个断点 $\{(l_i - b_i)/a_i,\ (u_i - b_i)/a_i\}$ 并在断点区间二分，可在严格 $O(m \log m)$ 时间求得精确解；同时还发现一个未来若放开 `fr` 有限上界时的正确性反例（贪心冻结给 `[60, 10, 80]`，而精确水注最优解为 `[70, 10, 70]`）。

> **关键负微基准发现（必须尊重！）**：在 HTR 典型规模 $m \le 64$ 且冻结仅 1–2 轮的常规页面中，排序断点与分配辅助列表的常数开销反而使 Breakpoint Search **慢于** 现有迭代冻结循环（`n=4`: `2.61 → 4.34 µs`，0.60×；`n=64`: `43.5 → 47.8 µs`，0.91×，内存 +32%）。
> **HTR 落地策略**：保留现有轻量循环作默认快路径，仅当迭代冻结轮次超过阈值（如 `rounds > 4`）或遇到有限上界 `fr` 混合分配时，自适应切换至 $O(m \log m)$ 断点搜索求解器——**兼得小规模极速与最坏情况多项式托底**。

#### 2.2 M02-B：跨列 Span 极小宽度——前缀和 DAG 最长路径 $O(c + s)$（**P0 正确性修复**）

考虑 $c$ 列网格，列宽 $w_0, \dots, w_{c-1}$ 满足基础下界 $w_j \ge l_j$ 与 $s$ 条跨列约束 $\sum_{j=a_k}^{b_k - 1} w_j \ge r_k$。引入前缀和变量 $P_0 = 0,\ P_i = \sum_{j=0}^{i-1} w_j$，则全部约束转化为无环有向图（DAG）上的标准差分约束系统：

$$P_{j+1} - P_j \ge l_j \quad (0 \le j < c), \qquad P_{b_k} - P_{a_k} \ge r_k \quad (1 \le k \le s)$$

由于所有边满足 $u < v$（严格拓扑有序），单遍动态规划（最长路径松弛）在严格 $O(c + s)$ 时间内即求出满足全部约束的**全局最小总宽度** $P_c^*$：

$$P_0 = 0, \qquad P_v = \max\Bigl(P_{v-1} + l_{v-1},\; \max_{(u, v, r) \in E_{\text{span}}} (P_u + r)\Bigr)$$

**实证反例（`150px → 110px` 假溢出漏洞）**：
- 设 3 列基础下界 `lows = [10, 10, 10]`，可用总宽 `avail = 120`；
- 存在两个重叠跨列 Span：列 `[0, 2)` 需求 $\ge 100$、列 `[1, 3)` 需求 $\ge 100$；
- **旧版启发式 `_span_requirements`**：分别按比例向被跨列加宽，得出 `(50, 70, 30)`，总宽 **`150px > 120px`**，误判布局溢出并强行压缩字号或报错！
- **前缀和 DAG 最长路径**：得出 $P = [0, 10, 100, 110]$，对应列宽 `(10, 90, 10)`，总宽仅 **`110px ≤ 120px`**，完全可行！在 300/300 随机测试中与 SciPy HiGHS 线性规划解吻合至 `< 1e-7`。

> **HTR 落地策略（兼顾均衡美观与可行性托底）**：由于 DAG 极值解倾向把宽度集中在重叠中列（如 `(10, 90, 10)`），平时若旧版均衡启发式总和已 $\le \text{avail}$，继续沿用视觉更均衡的启发式分配；**一旦启发式总宽超出可用容器宽度（`sum(heuristic) > avail`）**，立即调用前缀和 DAG 最长路径充当**可行性认证与救援求解器**，并在余量 `avail - P_c*` 上做温和再均衡，彻底消除假溢出。

#### 2.3 M02-C：单遍 Grid 与布局树索引 $O(m + r + c)$（**P0 性能必赢项**）

旧版 `_Solver.grid` 对每一行、每一列都重新遍历全部子节点筛选归属，复杂度为 $O(m(r + c))$。改为单遍建桶 `row_buckets[r]` / `col_buckets[c]` 后复杂度降至 $O(m + r + c)$：
- **1,000 / 1,000** 项差分完全一致；
- 微基准实测提速 **4.66× – 12.08×**（`n=64`: `86.1 µs → 7.1 µs`）；
- 峰值内存反而下降 **-2.8%**，全规模无条件占优。

#### 2.4 M02-D：坐标压缩线段树扫描线 `rectangle_union_area` $O(n \log n)$（自适应门控）

采用 van Leeuwen & Wood（1981）的 $x$-扫描线配合 $y$-轴坐标压缩覆盖计数线段树，每次插入/删除水平区间仅需 $O(\log n)$ 更新当前有效覆盖长度，总复杂度由 $O(n^2 \log n)$ 降至 $O(n \log n)$：
- **1,000 / 1,000** 项差分严格等价；
- **实测交叉点在 $n \approx 100$**：`n=64` 时 0.87×（线段树建树常数略高），`n=128` 达 **1.33×**，`n=256` 达 **2.13×**，`n=512` 达 **3.01×**。
- **HTR 落地策略**：按矩形数量实施**自适应门控**（`len(boxes) >= 96` 走线段树扫描线，小场景走原轻量扫描线），兼顾常规页面零额外内存开销与高密度 SVG/数据表页面 2–3× 加速。

#### 2.5 M02-E：字典序支配 DP Pareto 排序 $O(d C^2)$（**P1 性能必赢项**）

对 $C$ 个 $d$ 维最小化目标向量 $x^{(1)}, \dots, x^{(C)}$，先按指标字典序升序排列，则任何排在后面的点 $x^{(j)}$ 绝不可能支配排在前面的点 $x^{(i)}$（$i < j$），支配关系构成严格 DAG！由此分层公式简化为单遍拓扑最长路径 DP：

$$\operatorname{rank}(j) = 1 + \max_{\substack{i < j \\ x^{(i)} \prec x^{(j)}}} \operatorname{rank}(i)$$

- 复杂度由 $O(d C^3)$ 降至 $O(d C^2)$，**1,000 / 1,000** 与原版分层完全一致；
- 微基准提速 **2.28× – 10.0×**（典型候选数 `C=16` 提速 **3.41×**，`C=64` 提速 **10.0×**），内存下降 **-21.3%**（`2,024 B → 1,592 B`）。

| M02 内核 | 复杂度变化 | 差分验证 | 实测提速 / 内存 | HTR 集成决策 |
| :--- | :---: | :---: | :---: | :--- |
| M02-A Breakpoint Search | $O(m^2) \to O(m\log m)$ | 全部通过 | $m \le 64$: 0.60–0.91× | **自适应回退**（仅 `rounds > 4` 触发） |
| M02-B Span DAG 最长路径 | 启发式 $\to O(c+s)$ | 300/300 vs HiGHS | **修复 150→110px 假溢出** | **P0 落地**（溢出救援 + 可行性认证） |
| M02-C 单遍 Grid 索引 | $O(m(r+c)) \to O(m+r+c)$ | 1,000/1,000 | **4.66×–12.08× / -2.8% mem** | **P0 无条件落地** |
| M02-D 线段树矩形并集 | $O(n^2\log n) \to O(n\log n)$ | 1,000/1,000 | $n \ge 128$: **1.33×–3.01×** | **P1 自适应落地**（`n >= 96` 门控） |
| M02-E 字典序 DP Pareto | $O(dC^3) \to O(dC^2)$ | 1,000/1,000 | **2.28×–10.0× / -21.3% mem** | **P0 无条件落地** |

---

### 3. PLE-M03：固有尺寸语义、精确换行有效区间与增量缓存

#### 3.1 贪心断行的精确宽度不变区间定理

在单调可加的贪心断行模型下，设段落文本切分为词元宽度序列，某次以给定宽度 $w$ 换行得到 $r$ 行，第 $j$ 行已排版宽度为 $s_j$，第 $j+1$ 行首个词元（含前置空格）的进入宽度为 $a_j$。PLE-M03 证明了**换行拓扑严格不变的充要宽度区间**：

$$L = \max_{1 \le j \le r} s_j, \qquad U = \min_{1 \le j < r} (s_j + a_j)$$

$$\text{Wrap}(T, w') \equiv \text{Wrap}(T, w) \iff w' \in [L, U)$$

在 1,000 段中英文混合文本的 **148,404 / 148,404 次** 宽度扰动测试中，该区间定理实现 **100% 精确命中**。这意味着 Grid Planner 在多候选网格间微调列宽（`width_jitter`）时，绝大多数文本根本无需重新断行！

#### 3.2 五级 Merkle 哈希、四级有界 LRU 与 Yoga 脏标记传播

PLE-M03 提出了面向确定性排版的增量缓存架构：
1. **五级 Merkle 稳定哈希**：`algo_version` + `font_fingerprint` + `style_hash` + `content_hash` + `subtree_hash`，任何字体、样式或算法版本号变化立即自然失效，绝不返回陈旧几何；
2. **四级字节预算有界 LRU（Byte-Budgeted LRU）**：L1 文本断行与有效区间 `[L, U)`、L2 叶节点固有尺寸 `(min_w, pref_w, h(w))`、L3 子树布局结果、L4 页面评估缓存，统一受显式内存预算（如 512 KiB）约束；
3. **Yoga 风格脏标记与早停截断（Dirty Propagation & Early Cutoff）**：局部编辑只标脏祖先链；若重算后某节点对外暴露尺寸未变，直接截断向上重排；
4. **候选状态严格隔离**：`uniform_metrics` 与 `grid_choices` 严禁跨 Grid 候选共享可变状态，确保开启缓存与冷启动构建的最终 frame 坐标**逐字节/逐浮点完全一致**。

#### 3.3 实测收益与 `global_change` 负实验的 Cache Bypass 纪律

在 252 节点 4 页演示稿、160 轮连续编辑基准上：
- **`local_edit`（局部改字）**：子树求解次数下降 **-93.1%**（`40,320 → 2,801`），文本断行下降 **-98.7%**（`20,480 → 270`），总耗时加速 **6.67×**；
- **`width_jitter`（候选宽度微调）**：文本断行下降 **-99.4%**，总耗时加速 **3.11×**；
- **工作集相变点**：实测出现在 **128–256 KiB**，因此默认会话预算设为 **512 KiB** 可轻松覆盖整套多页汇报的 Grid 搜索；
- **关键负实验（`global_change`）**：当发生全局换字体/换母版导致缓存命中率归零时，哈希计算与 LRU 维护反而使总耗时从 `149.2 ms` 退化至 `230.0 ms`（-35%）。
- **HTR 硬工程对策**：在 `LayoutSessionCache` 中内置**滑动命中率监控与自动旁路（Cache Bypass）**——当连续探针窗口（如 64 次查询）命中率低于阈值（如 `< 15%`）或检测到全局主题变更信号时，自动进入直通旁路模式，确保最坏情况零拖累。

---

## 引用

1. **本项目一手研究文档与实验代码**：
   - `doc/20261208/ppt egine optimization/ppt egine optimization.md`（L1–L1780，PLE-M01–M03 理论推导、反例证明与基准分析）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M01-research-kit/`（基线映射与 `ple_baseline.py`）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M02-research-kit/`（5 项确定性内核实现与 11,300 组差分验证套件）
   - `doc/20261208/ppt egine optimization/HTR-PLE-M03-research-kit/`（换行不变区间、Merkle LRU 与 `local_edit`/`width_jitter`/`global_change` 基准）
2. **经典学术与工程文献**：
   - Kiwiel, K. C. (2002). *Breakpoint Searching Algorithms for the Continuous Quadratic Knapsack Problem*. Mathematical Programming, 92, 571–593.
   - Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). *Introduction to Algorithms* (4th ed., Ch. 22: Difference Constraints & DAG Shortest/Longest Paths). MIT Press.
   - van Leeuwen, J., & Wood, D. (1981). *The Measure Problem for Rectangular Ranges in d-Space*. Journal of Algorithms, 2(3), 282–300.
   - Kung, H. T., Luccio, F., & Preparata, F. P. (1975). *On Finding the Maxima of a Set of Vectors*. Journal of the ACM, 22(4), 469–476.
   - Meta Open Source. *Yoga Layout Engine*（Dirty Propagation & Layout Memoization 工业实践）.
