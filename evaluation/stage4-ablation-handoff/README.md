# Stage 4 受控三臂知识消融用户实测交接包（15 案双语 · 45 路干净上下文）

> **分工遵循**：严格执行 `AGENTS.md`（2026-10-26）约定——工程侧负责冻结版本、预计算三臂知识包、提供逐案提示词与确定性评分脚本；大批量真模型生成与独立盲评由用户主导运行，本工具**绝不**自动调用外部 LLM/子代理批量跑题。

## 1. 实验设计（检验 AKR-04 / AKR-05 真实因果效用增量 $\Delta Q$）

- **样本规模**：`15` 案分层双语真实汇报场景（`10` 案中文 `S4-ZH-01..10` + `5` 案英文 `S4-EN-01..05`），覆盖预算审批、单一来源采购、项目延期升级、治理与表单、内审合规、自建vs外购、良率归因、危机复盘、试点推广、跨部门 RACI 对齐。
- **三路受控变量（固定知识预算 `24,000 chars`）**：
  - **Arm-0（基线）**：仅加载 Tier-0 必选核（`workflow` + `report-standard.md`）；
  - **Arm-1（词法子模包）**：`knowledge_pack.py pack --no-priors`（纯确定性 BM25 + 依赖 DAG 闭合）；
  - **Arm-2（GCP 多语言因子+协同包）**：`knowledge_pack.py pack`（叠加 `stage1_empirical_priors.v1.json` 跨语言 Vertex 语义覆盖与稀疏协同对 $F_{\text{syn}}$）。

## 2. 目录结构

- `ablation_tasks.json`：冻结的 15 案三臂预计算清单与 SHA-256 指纹（`pack_sha256`）。
- `prompts/S4-*.md`：15 份逐案执行指令与精确知识加载清单。
- `blind_scores_template.json`：盲审评分填报表（7 维质量向量 `Q_f..Q_visual` + `hard_gate_failures` + Davidson 四态成对偏好 `arm2_better | tie | arm1_better | both_fail`）。
- `outputs/`：供用户存放三臂生成稿（`outputs/<CASE_ID>/arm{0,1,2}.md`）。
- `stage4_ablation_scorer.py`：零依赖确定性评分器。

## 3. 用户运行与回收步骤

1. 按 `prompts/S4-*.md` 逐案在 3 个干净上下文分别跑出 `outputs/<CASE_ID>/arm{0,1,2}.md`（严禁混用同一上下文）。
2. 将三份输出匿名随机编号（如 X/Y/Z）交独立盲审人员或独立盲审会话填写 `blind_scores_filled.json`（复制自 `blind_scores_template.json`）。
3. 运行离线确定性评分与统计校验：
   ```text
   python evaluation/stage4-ablation-handoff/stage4_ablation_scorer.py score --tasks evaluation/stage4-ablation-handoff/ablation_tasks.json --scores evaluation/stage4-ablation-handoff/blind_scores_filled.json
   ```
4. 当真实实测观测矩阵 $\Omega$ 回收完毕后，传入 `evaluation/tools/akr04_utility_mf_lab.py` 检验五组对照模型（A 全局均值 → B 偏置 → C Biased MF → D Hybrid Context-Aware MF → E FM）是否通过留出集晋级门槛。
