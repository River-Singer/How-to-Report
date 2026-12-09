# HTR 长盘演进规划：从 `v0.36.0` 迈向 AI Native HTR

> **规划基线**：`v0.36.0`（commit `a526989d25e1d69ae568c962a045444c6bcc9175`，2026-12-09；130 测试文件 / 1,260+ 用例通过；140 视觉资产 / 53 语义积木 / 68 FT 图表 / 19 模板 / PLE 确定性内核）。
> **定位**：将九阶段 DMM 研究、《未实施内容边界清单》、现有 Python 计算底座盘点与架构稳定契约收束为**三条解耦主线、五个工程周期、按能力解锁与实证门禁驱动**的长期演进路线。
> **三态标签**：`RESEARCH`（理论/原型） / `EXPERIMENTAL`（代码已进仓或影子模式，未过真实验证） / `PRODUCTION`（过全部门禁，进入正式默认链路）。

---

## 一、四条不可动摇的架构底线

1. **确定性工程主轨不推倒**：PLE 确定性内核（Span DAG / DP Pareto / Fenwick / MER / 缓存）、VSC Kleene 三值硬门、PPT Engine 原生渲染与轻量 2-file `Report Audit` 继续担任默认生产主轨。
2. **不建平行真相源，不提前造重平台**：BD 的 `Run / sources / semantic.nodes / proof_obligation / open_fork` 是业务事实与证明义务的唯一权威源。放弃预先建设独立重型 DMM 生产基础设施；DMM 仅以极薄 Shadow Mode 切入，按版本哈希引用 BD，只存数学模型自身校验义务。
3. **不压缩 AI 认知空间，无证据不解锁高级算法**：`Audience Model` 转向自然语言 + 任务情境，冻结固定性格向量扩展；`LinUCB / EWC / DRO / Dawid–Skene / POMDP / 自动 CEC / 主动学习` 统一登记在 `evaluation/deferred-work-registry.yaml`，未达门槛严禁进入生产。
4. **严守纯标库打包、公私数据隔离与测试分工**：生产主包保持 Python 3.10+ 纯标准库 + `-I` 隔离（科学计算求解器仅作可选研究/影子插件）；企业内部脱敏业务样本严禁进入公开仓库，必须存放在仓外私有目录并通过参数注入；大批量真实模型运行与人工盲评按独立评测协议执行。

---

## 二、三条并行演进主线

| 主线 | 主导角色 | 核心范畴 | 独立演进意义 |
|---|---|---|---|
| **A. 认知能力演进** | AI 主导 | Audience Context v1、BD–HTR 证据闭环、DMM Shadow Mode、论证与视觉语义判断 | 解决 AI 是否真正理解业务、听众与问题 |
| **B. Engine 工程演进** | 程序主导 | Route IR、原生多段折线箭头、方向感知 A\*、Bounded PAVA、多语言测字、跨进程缓存、局部 Shape Curve、EDT/JSD Advisory | 解决生成材料的确定性、复杂度与视觉质量（不受样本不足阻塞） |
| **C. 数据与评测演进** | 共同建设 | 5 类分层样本 Schema、VCB 清洗与扩展、运行轨迹采集、失败回流、人工盲评、漂移监控、`deferred-work-registry.yaml` | 解决是否有真实证据证明每次升级有效 |

---

## 三、现有 Python 计算底座与 DMM 的两步渐进整合

仓库现有 6 块分散数值/数学逻辑（`report_calculate.py`、`evaluate_facts`、`presentation_data_links.py`、`presentation_chart_thinkcell.py`、`schedule_core.py`、VSC/PLE 内核）。为兼顾“不提前过度平台化”与“不新增永久孤岛”，采取两步走：

1. **Iteration 0–1（统一溯源信封，零破坏）**：保持既有计算模块 100% 兼容；统一 Execution Trace / SHA-256 Receipt 溯源读取；DMM 仅以纯 stdlib 最小 Shadow 原型运行并引用 BD 精确版本。
2. **Iteration 2–3（四臂实测门控收口）**：待 12 案 / 144 次四臂真模型 Pilot 实测验证哪些动态数学原语真正降低返工与错模后，再将胜出原语与 `report_calculate.py` / `schedule_core.py` 收口到 `skill-src/shared/scripts/` 统一纯标库内核，并按需对接 `author.json` `facts` 与图表衍生指标回执。

---

## 四、五个实际开发周期与能力版本方向

- **Iteration 0 · 数据与评测基础设施（立即启动）**：5 类分层 `benchmark_case` Schema（`internal_real` / `public_real` / `literature` / `synthetic_control` / `runtime_failure`）、四态人工偏好（`A_better / B_better / tie / both_unacceptable`）、分组防泄露校验、`deferred-work-registry.yaml`、`report_engine.py --trace-out` 运行轨迹与失败回流、公开 `VCB` 清洗补缺（含 `form` 表单类补强，诚实标注 `human_gold_count=0`）、以及 `v0.36.0` 独立 clone 可复现性清理。
- **Iteration 1 · 认知与业务闭环（`Audience v1` + `BD Integration v1` + `DMM Shadow v0.1`）**：
  - `Audience Context v1`：保留旧 6D 兼容接口，新增自然语言画像、观测行为、当前任务约束、强制义务与未知项，不设 `personality_score`。
  - `BD–HTR Handoff Contract`：版本化交接 `evaluate_asset_gates()` 缺失/阻断字段与 BD `contradiction_frame` / `open_fork`，强制遵守 `missing_evidence_fields != 必问用户清单`。
  - `DMM Shadow Mode`：纯 stdlib 最小 `Model IR v0.1` + 不可变白名单 AST + 五状态独立回执 + 4 臂实验 Runner（12 案 / 144 次 Pilot），零修改生产路由。
- **Iteration 2 · PPT Engine 深水区（`PLE Routing v1`，并行启动）**：
  - `Route IR v0.1` → 扩展 `SceneRenderer.connector()` 与 OOXML 导出原生可编辑多段折线箭头 → 真机 PowerPoint 往返验证 → 方向感知 A\* 避障布线 → Bounded Weighted PAVA 节点精排。
  - 多语言测字校准（中/英/德/日及混排）+ 完整内容依赖指纹与跨进程增量缓存（保留低命中率自动 Bypass）。
- **Iteration 3 · 智能布局与视觉场（`AutoLayout v1`）**：
  - `PLE-M04 Shape Curve` 仅做局部复杂子容器实验（预算上限 + incumbent + `search_incomplete` + 确定性基线回退，不取代整页 `page.blocks`）。
  - `PLE-M06 EDT + JSD` 先补齐 19 套模板目标分布与 53 积木留白声明，分三步落地为 Advisory 诊断，暂不设硬门禁。
  - 专业图示（VSM / BPMN / Service Blueprint 等）按 **≥3 个真实业务场景重复出现** 门槛沉淀；未达标走局部原生可编辑 `canvas_svg`。
- **Iteration 4 · 高级模型与资产插件化（`HTR Evolution v1`）**：严格按 `evaluation/deferred-work-registry.yaml` 独立解锁 `LinUCB`（≥300 盲评偏好对）、`DRO / Dawid–Skene`（≥3 独立领域评审员）、`EWC`、`POMDP`（先长期用确定性决策相关性）、受控 `CEC`、`PLE-M07` 主动学习（>2,000 标注池）与 `Visual Pack Plugin`。

---

## 五、6 问迭代工作合同

每个工程迭代任务在启动前须书面回答六问：
1. **Problem**（真实失败场景）
2. **Hypothesis**（根因假设与证据边界）
3. **Experiment**（样本、对照组与指标）
4. **Implementation**（AI / 数学 / 确定性代码边界与改动范围）
5. **Acceptance**（客观指标与真实盲评标准）
6. **Release Gate**（`RESEARCH → EXPERIMENTAL → PRODUCTION` 晋级与一键回滚条件）

---

## 六、`v0.37` 首批四个工程任务

1. **P0-1 `htr-eval-infrastructure`**：评测 Schema、Registry、运行轨迹采集、失败回流、VCB 公开清洗版、基线独立 clone 修复。
2. **P0-2 `audience-context-and-bd-handoff`**：`Audience Context v1` + `bd-htr-handoff.v1` 契约 + 12 组同听众跨任务 Pilot 包。
3. **P1-1 `dmm-shadow-mode-pilot`**：纯 stdlib 最小 `Model IR v0.1` + 不可变 AST + 独立义务防绕过检验 + 四臂 144 次 Pilot Runner。
4. **P1-2 `route-ir-native-connector-spike`**：`Route IR v0.1` + `SceneRenderer.connector()` 原生可编辑多段折线箭头 + OOXML 回归测试。
