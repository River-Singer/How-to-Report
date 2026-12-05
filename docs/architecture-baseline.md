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
| **BD 主矛盾工作假说与反事实剪枝** | `implemented (Phase 1 gate passed)` | 已实现 `contradiction_frame`、`bd.frame_ref`、`fork_gate`（`scoping/kill_switch/terminal/deferred_detail` + `decision_flip`）、`open_fork`、`focus_review` 与 `stale_mandate` 阻断；`SKILL.md`/`workflow.md` 切换为两步聚焦主漏斗 | **Phase 1 真模型 3/3 PASS**（`case-handoff/phase1-bd-principal-contradiction-20261204/outputs/audit-report.md`） |
| **HTR 布局求解与核算引擎（PLE）** | `implemented` | `presentation_layout.py`、`presentation_tables.py`、`presentation_chart_assets.py`（68 图种）、`report_calculate.py`、`runtime/ppt-engine/`（12.8 万行） | 已通过 Phase 2 中层积木 DSL 将单页编写从 556 行降至 26 行（-95%） |
| **中层 Storybook UI 积木 DSL、29 种弹性拓扑、手画 `ui.custom_svg`、74 语义图标、68 种 FT+think-cell 图表与 `route` 路由引擎** | `implemented (v0.27.0)` | `presentation_ui_blocks.py` + `presentation_ui_{diagrams,topologies,topologies_ext}.py` + `presentation_chart_thinkcell.py` + `presentation_icons.py` + `presentation_visual_router.py`（**45 个**活跃精选 `ui.*` 积木含一级手画 `ui.custom_svg`，退隐 6 个旧积木与 23 套旧模板、留 19 套非重叠模板；单拓扑页统一**顶部居中**；全量弹性变式含 `swimlane_flow` 2–8×2–7 横/纵、6×5 原生直出、`step_sequence` 2–10 步 S 形、`value_matrix` 2×2–5×5、`mind_map` 双翼/右展等；74 个视觉核验语义矢量图标源自 847 源图标，全线接入积木 `icon` 字段与 SVG `<icon/>` 宏；`kpi_strip` 支持 1–6 卡+图标+`sparkline`/`progress`；`report_engine.py route` 落地抽象→直观路由与防模板单调；`copy_budget` 新增 `visual_flags` 去文本墙与 `deck_visual_flags` 防单调；11 张 Contact Sheets 覆盖 45 积木 + 68 图表 + 74 图标） | 已由全量单测套件与实案样片锁定 |
| **局部自由 `canvas_svg` 原生可编辑转换** | `implemented (Phase 2 & 3 gate passed)` | `presentation_canvas_svg.py`（`htr-svg-editable-0.2`）：零 11 字段登记、自动算 SHA/viewBox/纵横比、弧线与变换烘焙输出 PowerPoint 原生 `<p:grpSp>`、`text_measure` ≥9pt/防溢出检查、不支持特效降级 `vector_picture_fallback` 写回执 | **Phase 2 Case 1 & Phase 3 E2 PASS**（67 形状 / 33 文本原生可编辑，0 告警） |
| **企业母版外壳 `Theme Pack`** | `implemented (Phase 2 gate passed)` | `presentation_theme_pack.py` + `report_engine.py draft --extract-theme / theme-extract` + `brief.theme_pack`：OOXML 色调变换求解、1 Master + 3 Layouts（Cover/Content/Closing）、黑灰白主色+10–15%企业色点缀、深色封面自动反白 | **Phase 2 Case 3 PASS**（实测真实 `房子图战略图.pptx` 4 页导出 + `checkpoint` 通过） |
| **资产互通遗留缺陷（3 项）** | `implemented` | `design.chart/*` 互通 68 种 `chart.*`；`wireframe` 嵌 `design-block` 分离父槽外框尺寸通过来源复算；`p0250` 补齐 `inclusive-date-duration`/`schedule-gantt` 关系标签 | 全部修复并由 `test_phase2_dual_track.py` 回归锁定 |
| **汇报材料通用规范（书面议论体 + 主视觉 + 整体与局部主次焦点）** | `implemented (locked by test_report_standard.py & test_focus_hierarchy_and_semantics.py)` | 单一权威源 `shared/references/report-standard.md`（十条：论点—论据—论证—下一步、隐性第一人称无“我/我们”、禁“请您/您看”对话腔与口头俗语、一页一论点一主视觉、多拓扑按整体局部与主次矛盾非对称编排、≤200 字/超 260 字提示拆页改图），配合 `shared/references/diagram-logic-and-focus.md` 覆盖全部入口与三包；`presentation_copy_budget.py` 在 `measure`/`build` 与 `audit-checklist.json` 自动输出 `copy_budget` + `voice_flags` + `focus_flags`（`too_many_topologies` / `equal_weight_split` / `over_highlighted_nodes`） | 由 `.trellis/spec/skills/report-writing-standard.md`、`AGENTS.md` 与测试套件永久防回退锁定 |
| **主入口瘦身与 5 动词 CLI** | `implemented (Phase 3 gate passed)` | `how-to-report/SKILL.md` 由 24.4 KB 压缩至 **4.96 KB（5,081 字节 ≤6 KB）** + `references/topic-index.md` 按需分层；`report_engine.py` 对外收敛 `discover / draft / measure / build --render-pngs / audit` 5 动词（保留 30+ 兼容子命令）；清理 `ppt-data-display.md` 与 `presentation_message_contract.py` 冲突旧规 | **Phase 3 端到端 3/3 PASS** + 通用规范夯实（120 模块 / 1,234 单测全绿） |
| **独立盲读 Audit 与轻量双文件 JSON** | `implemented (Phase 3 gate passed)` | `shared/scripts/audit_checklist.py`（双包随发）：`build` 自动产出未填报的 `validation/audit-checklist.json`（5 核心 `A1–A5` + 条件 `A8` + 每页 `copy_review` 与 `writing_standard`），独立干净上下文 `report-audit` 盲读+看 PNG 产出加密绑定 `audit-results.json`，经 `audit_checklist.py verify` 与 `report_engine.py audit` 门禁校验 | **Phase 3 E1–E3 独立盲读闭环通过**（`case-handoff/phase3-e2e-verification-20261204/e2e-audit-report.md`） |
| **真实模型行为评测（ELS 基线）** | `implemented (Phase 1–3 gates passed)` | 全量结构单测达 **120 模块 / 1,234 项全绿**；Phase 1（3/3）、Phase 2（4/4）、Phase 3（3 场景 × 生成+独立盲读审计 = 6 路干净上下文）全部留痕归档于 `case-handoff/` | 后续可在需要时扩展 `evaluation/dataset.json` 批量评测 |
| **think-cell 级高级图表对标与外部刷新** | `implemented (v0.22.0)` | `presentation_chart_assets.py`（首尾堆叠瀑布 `start.segments` + `delta.series` `Decimal` 分段余额追踪、多级 `comparisons`、跨列 `brackets`、柱/堆叠柱/组合/折线图 `diff` + `cagr` 绑定标注 + `show_totals`、无科学计数法纵轴）+ `presentation_data_links.py` & `report_engine.py refresh`（纯 stdlib 解析外部 `.xlsx`/`.csv`，支持 `fact_cell`/`fact_pairs`/`chart_table`、拒绝未缓存公式单元格、递增修订号并输出 SHA-256 变更回执） | 已通过 PRD 图 1 改数重算验证与实案样张（`case-handoff/thinkcell-and-topologies-20261204/`）；PowerPoint 宿主内自动宏刷新属于 Office 插件宿主集成，不纳入无插件离线引擎范围 |

---

## 三、分阶段执行顺序与硬门禁

1. **Phase 0（基线稳固）**：`tests/` 与本文件入 Git、修订 `AGENTS.md` 旧硬约束、清理仓外冗余备份、打 `v0.20.9-pre-stabilization` Tag。
2. **Phase 1（BD 聚焦）**：落地 `contradiction_frame` + `decision_flip` + `open_fork` + 语义校验 → **用户实跑 `bd-practice-0205` 与真实「在线充值预算案」通过后进入 Phase 2**。
3. **Phase 2（PPT 双轨松绑与积木/母版打通）**：落地 15–20 精品组件 DSL + Contact Sheet + 原生可编辑 `canvas_svg` + 企业母版 `Theme Pack` + 修复三处断层 → **用户实跑 3 组对照（`0.20.9` vs 新双轨 vs PPT Master）通过后进入 Phase 3**。
4. **Phase 3（入口瘦身与轻量 Audit）**：`SKILL.md` ≤6 KB + 5 动词 CLI + 冲突旧规清理 + 轻量双文件 Audit JSON → **精选 6–10 例跨场景真案跑通 B0 / B1 / B2**。
