# How-to-Report 架构稳定基线与能力追踪表（2026-12-04）

> **基线标签**：`v0.20.9-pre-stabilization`（`main@90b421e`，发行版本 `0.20.9` / `contract 0.1`）
> **上游规范源**：`project/skill-src/`（唯一维护源）→ `python tools/package_skills.py build && check` → `project/skills/` + `project/business-discovery/`
> **Trellis 生效契约**：`../.trellis/spec/skills/architecture-stabilization-v1.md`

本文是当前仓库**唯一的架构基线与实现状态追踪文档**（历史 `docs/architecture.md` 停留在 `0.18.0` 仅作背景参考）。后续版本发布须为 `project/` 打 Git Tag，并在发布说明中分别注明 **BD / HTR / Report Audit** 三个子系统的实质变更，避免统一版本号掩盖改动归属。

---

## 一、战略冻结清单（明确暂缓 / 拒绝）

在 Phase 1–3 真模型行为卡点全部通过前，严禁将以下历史讨论稿（`doc/【new】20261119`、`20261126`、`20261201`、`20261203`）中的重型设想带入生产开发：

| 冻结条目 | 状态 | 冻结理由 |
|---|---|---|
| PDI 贝叶斯适用性模型、Bradley–Terry 偏好学习、Drift Monitor、Uncertainty Gate | `deferred` | 尚无真实选用/拒选/留出集行为数据，过早建模只产出虚假概率 |
| CEC 双引擎联合优化与阻尼 / 信任域 / 滞回控制环 | `deferred` | DAE/PLE 交互接口尚未借实案收敛，现有 `presentation_controller.py` 足以承担版本/预算控制 |
| 每条 Challenge 强制派隔离 Subagent / Master Agent 运行时编排（`20261201 v0.1 §22`） | `rejected` | 违背“最小 Harness + 最大模型自主”与用户拒绝 Master Agent 的约束，制造过高运行时摩擦 |
| 组织政治 / 鬼谷子知识包及跨 BD/HTR 重复建设的领域推理注册表 | `rejected` | 知识过度发散，且加剧 2.6 MB MD 上下文过载 |
| 5 阶段 `audit-plan.r1..r5.json` 快照与 13 目标重型 Audit 流程 | `rejected` | Phase 3 收敛为 2 文件轻量 Audit（5 核心 + A8 抽象转换保真） |
| 将 36,000+ 未语义化原生 OOXML 碎原子塞入默认 AI 发现目录 | `rejected` | 淹没选型上下文且无自动重排能力；改由 Phase 2 精选 15–20 精品组件 + 视觉 Contact Sheet 替代 |

---

## 二、现有能力真相与追踪矩阵（基线 `0.20.9`）

状态定义：`implemented`（有源码、正常入口与测试）· `partial`（基础设施在，关键缺口未闭环）· `planned`（已排入 Phase 1–3）· `deferred` / `rejected`（见上表）。

| 子系统 / 能力 | 基线状态（`0.20.9`） | 实际源码 / 资产真相 | 后续归属与缺口 |
|---|---|---|---|
| **BD 状态与版本图** | `implemented` | `skill-src/shared/scripts/discovery_{state,graph,context,review,feedback}.py`、`validate_run.py` | 结构、版本引用与只读复审齐备；缺选问语义门控 |
| **BD 主矛盾工作假说与反事实剪枝** | `implemented (engineering); awaiting real-model gate` | 已实现 `contradiction_frame`、`bd.frame_ref`、`fork_gate`（`scoping/kill_switch/terminal/deferred_detail` + `decision_flip`）、`open_fork`、`focus_review` 与 `stale_mandate` 阻断；`SKILL.md`/`workflow.md` 切换为两步聚焦主漏斗 | **Phase 1 卡点待用户实测**：`case-handoff/phase1-bd-principal-contradiction-20261204/`（Case A + Case B） |
| **HTR 布局求解与核算引擎（PLE）** | `implemented` | `presentation_layout.py`、`presentation_tables.py`、`presentation_chart_assets.py`（68 图种）、`report_calculate.py`、`runtime/ppt-engine/`（12.8 万行） | 底层 `svg_to_pptx` 能力强，但上层包装过死、单页 JSON 极度冗长（~556 行） |
| **中层 Storybook UI 积木 DSL & 视觉导航** | `planned` | 现仅 12 个裸原语 `atoms.json`；`template-library/` 99.8% 资产未入包；AI 选型看不到图 | **Phase 2**：按 3 类高频场景打磨 15–20 个精品组件/模板块入包 + 3–5 张 Contact Sheet PNG |
| **局部自由 `canvas_svg` 原生可编辑转换** | `partial` | `htr-svg-static-0.1` 禁 `<text>`/圆弧/透明，手填 11 字段+SHA，导出为不可编 `p:pic` | **Phase 2**：放开 `htr-svg-editable-0.2` 转原生形状组 + 等比缩放 + `text_measure` 预警 + 自动算 hash |
| **企业母版外壳 `Theme Pack`** | `planned` | `ppt_runtime.py:222` 强校验 `#FFFFFF` 白底，`presentation_palette.py:71` 锁死唯一 `classic` | **Phase 2**：支持抽取企业 PPTX 封面/页眉页脚/Logo/配色/字体壳，正文守可读底线 |
| **资产互通遗留缺陷** | `partial` | `design.chart/*` 不接 `chart.*`；`wireframe` 嵌 `design-block` 破坏来源复算；`p250` `relations` 为空 | **Phase 2** 一并修复 |
| **主入口瘦身与 5 动词 CLI** | `planned` | `how-to-report/SKILL.md` 达 22 KB；`report_engine.py` 暴露 37+ 平行子命令 | **Phase 3**：`SKILL.md` ≤6 KB；对外收束 `discover / draft / measure / build / audit` |
| **独立盲读 Audit 与轻量双文件 JSON** | `partial` | `skills/report-audit/` 具备盲读流程；`audit-checklist`/`results` JSON 仅在仓外草稿 | **Phase 3**：落地 5 核心（A1–A5）+ A8 转换保真轻量双文件校验 + 真看图复核 |
| **真实模型行为评测（ELS 基线）** | `partial` | 1,202 项结构单测全绿，但 `evaluation/dataset.json`（67 例）长期 `prepared_not_run` | **Phase 1/2/3 强制卡点**：按 `AGENTS.md` 分工每阶段交用户跑 2–10 个高信号真案 |
| **think-cell 级高级图表对标** | `partial` | `0.20.2` 已验单序列动态瀑布；首尾堆叠、跨列标注、外部 Excel 活链接未验 | 挂接子任务 `12-02-chart-thinkcell-benchmark`，排在 Phase 2 稳定后切片推进 |

---

## 三、分阶段执行顺序与硬门禁

1. **Phase 0（基线稳固）**：`tests/` 与本文件入 Git、修订 `AGENTS.md` 旧硬约束、清理仓外冗余备份、打 `v0.20.9-pre-stabilization` Tag。
2. **Phase 1（BD 聚焦）**：落地 `contradiction_frame` + `decision_flip` + `open_fork` + 语义校验 → **用户实跑 `bd-practice-0205` 与真实「在线充值预算案」通过后进入 Phase 2**。
3. **Phase 2（PPT 双轨松绑与积木/母版打通）**：落地 15–20 精品组件 DSL + Contact Sheet + 原生可编辑 `canvas_svg` + 企业母版 `Theme Pack` + 修复三处断层 → **用户实跑 3 组对照（`0.20.9` vs 新双轨 vs PPT Master）通过后进入 Phase 3**。
4. **Phase 3（入口瘦身与轻量 Audit）**：`SKILL.md` ≤6 KB + 5 动词 CLI + 冲突旧规清理 + 轻量双文件 Audit JSON → **精选 6–10 例跨场景真案跑通 B0 / B1 / B2**。
