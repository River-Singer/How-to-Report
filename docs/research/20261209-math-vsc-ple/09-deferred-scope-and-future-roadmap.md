# HTR 本轮未实施内容边界清单与后续迭代优化建议

## 摘要

遵循“分阶段稳健实施、尊重负实验教训、不越过架构稳固期冻结边界”的工程纪律，本报告完整记录 `2026-12-09`（`v0.36.0`）迭代中**明确暂未实施（Deferred / Explicitly Out-of-Scope）**的数学理论模块、高级图示类型与排版引擎特性，逐项说明其未实施的客观原因、前置解锁条件与当前替代托底方案；并在此基础上提出面向未来 3 个迭代周期的**后续优化路线图**，重点阐述如何科学地采集人类黄金评测数据以校准视觉权重、如何把“听众性格与决策风格”逐步演化为可实证的**听众模型（Audience Model）**、如何深化 BD 与 HTR 的信息价值（VoI）联动，以及如何打通 PowerPoint 原生折线箭头（Route IR）解锁高级正交拓扑布线。

---

## 正文

### 1. 本轮（v0.36.0）明确未实施内容清单（Deferred Scope Registry）

下表列出阶段一（VSC + M00–M12 + PLE-M01–M07）中**已充分消化并预留架构接口、但本轮故意不落地到生产代码**的全部项目：

| 类别 | 未实施项 | 来源模块 | 本轮不实施的原因（含冻结边界 / 负实验依据） | 当前托底与预留接口 | 解锁前置条件 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **在线学习与演化** | 在线上下文老虎机（LinUCB / Thompson Sampling）与 EWC 持续学习 | M04 / M12 | 缺乏大规模无偏人类成对偏好数据；M04/M05 实证表明用 LLM 自评或有偏反馈在线更新会导致系统性崩塌与不可辨识性；同时位于战略冻结边界 | 离线 L-BFGS-B/PBB 校准 + K1/K2 冻结先验权重 + `solve_and_validate_htr_models.py` | 积累 $\ge 300$ 组带场景标签的**独立人类盲评黄金偏好对** |
| **高级鲁棒优化** | ADMM 多目标分布鲁棒优化（DRO）与 Dawid–Skene EM 多评审聚合 | M05 | 在单一评审者或 LLM 伪共识下条件独立假设不成立；M05 实测失配噪声模型会导致 33.42% 灾难性错误放行 | 干净黄金回归集 + M05 特征误差盒（Box Dominance）+ 保守门控 | 建立 $\ge 3$ 名独立人类领域评审员的多人标注流水线 |
| **BD 主动追问决策** | 基于 POMDP / 信息价值（VoI）的动态多轮追问排序引擎 | M11 | 需要先在 BD 侧固化结构化 `uncertainty_state` 与追问成本模型，避免与本轮 HTR 核心改造耦合过深 | HTR 编译器已对 Kleene `Unknown` 显式输出 `missing_evidence_fields` 列表供 BD 消费 | BD 完成标准状态机输出与 `bd_context` 协议版本 v1.0 对齐 |
| **控制论闭环阻尼** | CEC 阻尼控制、13 目标 5 阶段 Audit 快照自动调参循环 | M09 / M10 | 明确位于 `AGENTS.md` 2026-12-04 战略冻结边界内；当前单轮独立审计 + 确定性 `measure` 已可闭环 | 保持确定性两段式（制作 → 独立 `report-audit` 复核） | 完成 Phase 1–3 真模型行为卡点并通过长序列稳定性观测 |
| **无模板生成式排版** | VLSI Shape Curve 区间 DP 替代 `page.blocks` 组件树 | PLE-M04 | 与当前“中层 Storybook 积木主轨 + 局部 `canvas_svg` 创意轨”双轨架构冲突；且 `cap_study` 证明截断 Beam 易误报不可行 | 继续使用 Grid Planner + 53 语义积木 + 局部 `canvas_svg` | 在局部子容器实验区验证渐进预算扩增与 `search_incomplete` 语义 |
| **高级正交连线与精排** | 坐标压缩方向感知 A* 正交避障布线 & Bounded Weighted PAVA 一维精排 | PLE-M05 | **PPT 原生可编辑阻塞**：`runtime/ppt-engine` 的 `SceneRenderer.connector()` 尚不支持多段折线原生箭头标记 | `presentation_topology.py` 先落地 Fenwick + 最优快照 + 邻接交换（交叉 -11.43%） | 先在 `runtime/ppt-engine` 实现统一 `Route IR` 与原生折线箭头导出 |
| **完整视觉场引擎** | 线性时间欧氏距离变换（EDT）拥挤热图与多意图 JSD 视觉场强门禁 | PLE-M06 | 需要先为全部 19 套模板与 53 类积木标定 `target_visual` 分布与 `reserved_negative_space` 战略留白声明 | 本期已落地坐标压缩 MER 单调栈 + 视觉重心平衡遥测（advisory） | 在 `template-registry` 中补全每套模板的意图分布 $Q$ |
| **高级垂直领域图示** | 价值流图（VSM）、服务蓝图（Service Blueprint）、BPMN 全符号集、甘特资源负荷图、桑基多级资金流、网络力导图 | VSC 资产调研 | 属于中低频专业领域图，单页信息密度极高，且易在 PowerPoint 16:9 画布内突破 ≥9pt 底线 | 可通过创意轨局部 `canvas_svg` 按需绘制，不强塞默认通用库 | 经真实汇报案例验证需求频次 $\ge 3$ 次后再沉淀为标准积木 |
| **主动学习采样器** | 基于不确定性的主动学习标注采样器 | PLE-M07 | **负实验明确否决**：120 标注预算下准确率 `49.35%` 低于简单随机采样 `51.57%` | 采用“分层均衡 + 随机采样 + 线上失败案例回流” | 仅在标注池 $> 2,000$ 且基础模型高度校准后重新评估 |

---

### 2. 后续迭代优化建议（Roadmap for Future Iterations）

围绕用户提出的两大长期演进方向——**“系统性能冗余（图示/图表与 BD 持续演进）”**与**“听众模型量化（如何把听众性格转化为可计算的决策参数）”**——提出三期渐进式路线图：

#### Phase N+1（下一迭代：数据沉淀与听众模型 v1 实证化，建议周期 2–4 周）

1. **建立“听众模型（Audience Model）”可观测指标体系与轻量问卷/画像映射**：
   - 直接让人抽象填写“`time_pressure = 0.73`”既不自然也不可靠。建议采用**双层映射结构（可观测业务标签 → 心理/认知维度向量 $\alpha \in [-1, 1]^6$）**：
     - **输入层（BD 澄清阶段只需问 3 个平实问题，零术语）**：
       1. *听众层级与时间窗*（EXCOM 5 分钟拍板 / 部门管理层 15 分钟评审 / 专业评审组 30 分钟逐项过）；
       2. *听众决策风格/性格标签*（**结果导向快决型** / **数据证据严谨型** / **风险合规审慎型** / **协作共识推动型** / **探索共创发散型**，支持多选）；
       3. *听众最反感的踩坑点*（怕废话太密 / 怕缺底层口径 / 怕隐藏风险 / 怕结论不明确）。
     - **映射层（透明线性查表 + 置信度衰减）**：把上述客观回答映射为 `audience_profile.dimensions`（`time_pressure`、`audit_precision`、`risk_governance`、`tabular_affinity`、`abstraction_preference`、`narrative_skepticism`），未明确时 `confidence < 1.0` 自动向中立基线平滑退化；
     - **影响层（不止影响选图，逐步扩展到 3 处）**：
       - ① **VSC 选图排序**（已在 `v0.36.0` 打通接口：快决型偏向 `kpi_strip + step_sequence + triage_flow`，严谨/审慎型提高 `evidence_table / small_multiples / swimlane_flow` 权重）；
       - ② **BD 叙事策略与信息深度**（快决型前置 1 页结论+动作；质疑型强制补齐反方质疑与数据口径证据链）；
       - ③ **PLE 排版密度偏好**（PLE-M07 情景权重：高管速览偏好高留白大字号，审计复核允许更高密度结构表）。
2. **建设 HTR 黄金评测基准（Visual Calibration Benchmark, VCB-100）**：
   - 从真实历史与新增汇报中脱敏沉淀 60–100 个典型页面场景（覆盖战略、流程、对比、表单、财务、治理、异常归因），由汇报人直接做**成对 A/B 盲选 + 简短理由**（遵循 PLE-M07 分层随机 + 失败回流策略，**绝不用 LLM 自己打分充当真值**）；
   - 使用已建成的 `solve_and_validate_htr_models.py` 离线重新拟合 $\hat{\theta}_0, \hat{W}_{\text{bd}}, \hat{W}_{\text{aud}}$ 并版本化写入 `visual-policy.json` 权重快照，每次发布前在 VCB-100 上跑回归闸门。
3. **打通 `missing_evidence_fields → BD 追问提示` 轻量闭环**：
   - 当 HTR `route` 返回 `not_assessable`（例如用户想画 `house_pillars` 但未给地基证据，或想画 `swimlane_flow` 但未说明是否需要二维 RACI 查表）时，自动把缺口字段回传给 BD 生成 1 句精准补充问题，替代拍脑袋编造。

#### Phase N+2（中期迭代：排版引擎深水区升级，建议周期 1–2 个月）

1. **在 `runtime/ppt-engine` 落地 `Route IR` 与原生可编辑折线箭头**：
   - 打通 PowerPoint OOXML `bentConnector3` / 自定义可编辑连接路径与端箭头的原生导出，随后无缝接入 **PLE-M05 方向感知 A* 避障正交布线（305× 提速）** 与 **Bounded Weighted PAVA 节点精排**，大幅提升复杂流程图、状态图与架构图的专业观感。
2. **模板视觉场声明与 PLE-M06 JSD 平衡体检**：
   - 为 19 套页面模板补充 `target_visual` 分布与 `reserved_negative_space` 声明，启用 Jensen–Shannon 散度检测“孤岛细条伪充满”与重心严重偏斜页，替换粗糙的 `bbox` 覆盖率启发式。
3. **跨进程增量构建与多语种排版校准**：
   - 将 `LayoutSessionCache` 从单次会话内存 LRU 升级为支持 `author.json` 局部修订的跨轮 Merkle 增量缓存，并结合英文/德文/日文字符宽度实测表精细校准 CJK/Latin 混排的 `text_measure` 有效宽度区间 `[L, U)`。

#### Phase N+3（远期迭代：资产自演进与组织级偏好治理，建议周期 3–6 个月）

1. **视觉资产插拔式插件协议（Visual Pack Plugin）**：
   - 允许团队/行业包按统一清单（JSON 契约 + SVG 渲染器 + 回归用例）外挂新图示（如制造 VSM、汽车 BOM 谱系、临床试验漏斗），通过 `visual-asset-registry` 热注册自动获得可行域门控与 Nested Logit 路由支持，完全不改动核心引擎。
2. **组织级听众模型漂移监控与一键安全回退**：
   - 引入 M05/M12 概念漂移检测器（定期在黄金审计集上监控 LogLoss 与 Top-1 下降），一旦某组织或部门的偏好模型出现漂移（防止复现 PLE-M07 的 `36.88%` 崩塌），自动触发降级回退至 K1/K2 冻结安全先验并提示重新校准。
3. **局部子容器 PLE-M04 形状曲线自动排版试验田**：
   - 在不破坏整页 Storybook 骨架的前提下，在“自由多卡片组合槽位”内试点 VLSI Shape Curve 区间 DP（带渐进预算与 `search_incomplete` 保护），进一步提升异构图文混排的空间利用率。

---

## 引用

1. `project/docs/research/20261209-math-vsc-ple/08-htr-formula-derivation-param-solving-and-architecture.md`（本轮公式推导、参数求解与架构设计）
2. `project/docs/research/20261209-math-vsc-ple/02-M03-M05-probabilistic-selection-optimization-and-robustness.md`（M04 不可辨识性与 M05 噪声风险实证）
3. `project/docs/research/20261209-math-vsc-ple/05-M11-M12-active-inquiry-voi-and-long-term-evolution.md`（M11 信息价值追问与 M12 演进护栏）
4. `project/docs/research/20261209-math-vsc-ple/07-PLE-M04-M07-generative-autolayout-topology-visual-field-and-learning.md`（PLE-M04–M07 正负实验边界）
5. `.trellis/spec/skills/architecture-stabilization-v1.md` 与 `AGENTS.md`（2026-12-04 架构稳固修订与战略冻结边界）

---

## v0.37 精度勘误与路线索引补充（2026-12-09）

- **Log-Mean-Exp 与 IIA 适用边界**：Log-Mean-Exp 家族包容值对家族内新增**同质重复变体**（Red Bus / Blue Bus 同质克隆场景）严格满足 IIA 免疫；当向家族内新增单个**异质**变体时，并非普遍 IIA 免疫。
- **`presentation_topology.py` 能力边界**：当前仍为受限确定性直线拓扑引擎（无障碍绕行与原生多段折线箭头），完整正交避障布线需先打通 `Route IR` 与原生多段连接器导出。
- **`visual-policy.json` 参数结构说明**：当前 20 个自由权重（5×3 + 基础项）中，扩展听众 3 维通过固定投影映射回 3D，且 `W_bd` / `W_aud` 共享调制矩阵；`Audience Model` 后续转向自然语言 + 任务情境（详见 `docs/roadmap/20261209-ai-native-htr-master-plan.md` 与 `evaluation/deferred-work-registry.yaml`）。
