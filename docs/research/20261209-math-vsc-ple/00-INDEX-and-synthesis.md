# HTR 数学理论、视觉语义编译器与排版引擎优化研究总索引（M00–M12 & PLE-M01–M07）

## 摘要

本总索引汇总 `How-to-Report`（HTR）2026-12-09 全阶段数学理论消化、公式推导、参数求解、架构影响分析及工程落地成果。全套研究完整消化了外部两份大型数学研究基线——**视觉语义编译器与认知决策体系（VSC + M00–M12，10,852 行及全部实验代码与仿真数据）**与**PPT 排版引擎算法体系（PLE-M01–M07，4,151 行及 7 套研究验证套件）**——按原研究阶段拆分为 7 篇独立理论研究报告（`01`–`07`），并在此基础上向下衔接 HTR 本土数学公式推导与参数求解、真实飞书案例验证及“性能冗余 + 硬托底”架构设计（`08`）、本期未实施内容留档与后续迭代建议（`09`），以及全量工程落地完工报告（`10`）。

---

## 正文

### 1. 研究文档目录总览

所有报告均遵循统一学术体例（**标题 / 摘要 / 正文 / 引用**），存放于 `project/docs/research/20261209-math-vsc-ple/`：

| 编号 | 文件名 | 覆盖模块 | 核心主题与关键定量发现 | 状态 |
| :---: | :--- | :--- | :--- | :---: |
| `00` | `00-INDEX-and-synthesis.md` | 全局总览 | 模块依赖图、跨理论耦合机制与工程落地总路由 | 已完成 |
| `01` | `01-M00-M02-visual-semantic-compiler-and-feasibility.md` | **VSC, M00–M02** | 三图分离、Kleene 强三值逻辑、非补偿可行域、泳道稀疏对角线判据与战略屋结构映射谓词 | 已完成 |
| `02` | `02-M03-M05-probabilistic-selection-optimization-and-robustness.md` | **M03–M05** | 三空间分离、上下文交互 BT（+33.96 pp / Regret -99%）、Nested Logit、K0–K4 L-BFGS-B 与 M05 噪声陷阱 | 已完成 |
| `03` | `03-M06-M07-preference-ranking-submodularity-and-info-efficiency.md` | **M06–M07** | Plackett–Luce、子模单调贪心 $(1-1/e)$、跨页同构比较豁免与视觉通道信息效率 | 已完成 |
| `04` | `04-M08-M10-layout-pareto-and-control-convergence.md` | **M08–M10** | 多目标 Pareto 权衡、闭环审计-修订控制收敛与防振荡阻尼原则 | 已完成 |
| `05` | `05-M11-M12-active-inquiry-voi-and-long-term-evolution.md` | **M11–M12** | 信息价值（VoI）主动追问、概念漂移护栏与长期知识演进治理 | 已完成 |
| `06` | `06-PLE-M01-M03-complexity-kernels-and-incremental-layout.md` | **PLE-M01–M03** | 8 模块基线、Span DAG 修复 `150→110px` 假溢出、Grid 单遍（12×）、DP Pareto（10×）与增量缓存（6.67× + Cache Bypass） | 已完成 |
| `07` | `07-PLE-M04-M07-generative-autolayout-topology-visual-field-and-learning.md` | **PLE-M04–M07** | Shape Curve（552×）、Fenwick 交叉计数（57.9×）+ 邻接交换（-11.43% 交叉）、MER（35.4×）、JSD 视觉场与 5 项负实验避坑 | 已完成 |
| `08` | `08-htr-formula-derivation-param-solving-and-architecture.md` | **HTR 推演与架构** | 结合 HTR 推导完整数学公式、L-BFGS-B/PBB 参数求解、飞书 PPT 案例实测验证、“性能冗余 + 硬托底”架构与听众模型接口 | 已完成 |
| `09` | `09-deferred-scope-and-future-roadmap.md` | **边界与演进** | 本轮明确未实施清单（附原因与前置条件）+ 分阶段后续迭代优化建议（含听众模型数据化与校准路线） | 已完成 |
| `10` | `10-final-completion-report-20261209.md` | **最终完工报告** | 6 阶段 Trellis 实施与分批 Commit 汇总、全量 130 文件回归测试、飞书案例修复前后实测对比与独立审计结论 | 已完成 |

---

### 2. 跨模块数学依赖与双轨编译总图

整个数学体系自然划分为**上游决策轨（VSC + M00–M12）**与**下游确定性几何轨（PLE-M01–M07）**，二者通过“可解释语义规格（Semantic Spec）+ 布局诊断反馈（Layout Telemetry）”形成闭环：

```mermaid
flowchart TD
    BD["BD 业务澄清 + 听众模型 audience_profile（可插拔上下文 c）"] --> M01["M00–M02: 三图分离 + Kleene三值硬门控 -> 非补偿可行域 C(x)"]
    M01 --> M03["M03–M05: Nested Logit + 上下文/受众交互效用 + K0–K4 约束参数 + 误差盒"]
    M03 --> M06["M06–M07: 整稿子模组合优化（同构系列豁免）+ 通道信息效率"]
    M06 --> CREATIVE["AI 创作与积木编排（53 UI积木 / 19模板 / 68图表 / canvas_svg）"]
    CREATIVE --> PLE1["PLE-M02–M03: 单遍Grid / Span DAG救援 / DP Pareto / 自适应线段树 / 增量缓存"]
    CREATIVE --> PLE2["PLE-M05–M06: Fenwick+邻接交换拓扑去交叉 / 坐标压缩MER与重心诊断"]
    PLE1 --> PPTX["原生可编辑 PPTX + 布局体检报告"]
    PLE2 --> PPTX
    PPTX --> M08["M08–M10: 多目标质量门禁 + 逆向语义审计收敛控制"]
    M08 -.->|"闭环反馈（离线黄金集与 M11–M12 演进，受漂移护栏保护）"| M03
```

---

### 3. 贯穿全局的六条核心数学与工程铁律

通过对 19 个子模块（M00–M12 + PLE-M01–M07）全部正负实验的交叉印证，提炼出指导本轮 HTR 架构升级与实施的六条不可违背原则：

1. **非补偿可行域先于一切排序（M00–M02）**：`True / False / Unknown` 三值逻辑硬门控永远在打分前执行；语义不合法或数据缺失的资产（如无正交二维关系的横评表、稀疏对角线泳道、无真底座的假战略屋、强行抽象原样审批表）直接排除出可行域或触发显式 `not_assessable` / 告警，严禁用关键词堆砌补偿。
2. **上下文与听众条件化是提升选型上限的第一杠杆（M03 & PLE-M07）**：两大独立研究体系得到高度一致的量化结论——M03 上下文交互将选型准确率从 `62.37%` 提到 `96.32%`（+33.96 pp），PLE-M07 情景条件化将布局排序准确率从 `56.88%` 提到 `90.78%`（+33.90 pp）。系统必须为不断演进的 **BD 上下文**与尚未定型的**听众模型（`audience_profile`）**预留一等参数向量接口。
3. **动态资产冗余必须配合层次化家族归一化（M03 IIA）**：HTR 视觉资产库（当前 50 UI 积木 + 19 模板 + 68 图表，本期拟增至 53 UI 积木并支持持续增删）不能写死于代码分支，须采用声明式注册表 + 运行时自动内省托底，并以家族层概率归一化消除红巴蓝巴稀释。
4. **尊重负实验，拒绝“纸面复杂度优化”（PLE-M02/M03/M06/M07）**：小规模 $m \le 64$ 不硬上断点搜索、$n < 96$ 不建线段树、缓存命中崩溃自动 Bypass、禁用二维差分数组、冷启动不用主动学习、无独立黄金审计集不盲目上线复杂去噪器。
5. **以可证明的确定性算法兜底极端退化（PLE-M02-B / M05-C）**：Span DAG 最长路径彻底消灭 `150→110px` 假溢出，Fenwick + 最优快照 + 邻接交换确保拓扑交叉单调不增，缓存与冷构建保证 100% 几何坐标等价。
6. **硬约束托底与创作自由并存（Dual-Track Principle）**：数学编译器的使命是“剪掉错的、算准几何、留足空间”，而不是把所有页面锁死为单一模板——当多项候选通过可行域且落入特征误差盒近似平局区时，将最终构图与局部 `canvas_svg` 创作自由明确交还给 AI 与汇报人。

---

## 引用

1. `project/docs/research/20261209-math-vsc-ple/01-M00-M02-visual-semantic-compiler-and-feasibility.md`
2. `project/docs/research/20261209-math-vsc-ple/02-M03-M05-probabilistic-selection-optimization-and-robustness.md`
3. `project/docs/research/20261209-math-vsc-ple/03-M06-M07-preference-ranking-submodularity-and-info-efficiency.md`
4. `project/docs/research/20261209-math-vsc-ple/04-M08-M10-layout-pareto-and-control-convergence.md`
5. `project/docs/research/20261209-math-vsc-ple/05-M11-M12-active-inquiry-voi-and-long-term-evolution.md`
6. `project/docs/research/20261209-math-vsc-ple/06-PLE-M01-M03-complexity-kernels-and-incremental-layout.md`
7. `project/docs/research/20261209-math-vsc-ple/07-PLE-M04-M07-generative-autolayout-topology-visual-field-and-learning.md`
8. 原始外部研究总源：`doc/20261208/responese.md`、`doc/20261208/HTR-visual-semantic-compiler-research/`、`doc/20261208/ppt egine optimization/ppt egine optimization.md` 与 `HTR-PLE-M01..M07-research-kit/`。
