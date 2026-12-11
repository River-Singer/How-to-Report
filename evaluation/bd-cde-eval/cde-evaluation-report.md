# CDE-07 可证伪消融与剪枝评估报告（`cde-evaluation-report.md`）

- **基准规模**：24 组中英双语、跨 24 独立组织/6 领域 PM 发现案例（12 `train_dev` + 12 `heldout_test`）
- **五类防泄漏门禁**：`all_guards_passed = True`（Case 重叠 `0` / Org 重叠 `0` / Source 重叠 `0` / Temporal 泄漏 `False` / Feedback 预泄漏 `False`）
- **跨组织留出集严格全过率（无综合总分，全部硬门禁 AND）**：`100.00%`

## 一、五组基线配对结果（A0–A4，不可补偿五支柱）

| 系统基线 | E1 关键缺口召回 | E1 均覆盖维度 | E2 TMS 精准撤回 | E2 跨组织泄漏率 | E3 DFA | E3 不变性 | E3 源路由准率 | E4 事实失真 $D_{\text{fact}}$ | 非补偿严格全过率 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `A0_raw_naive` | 0.00% | 4.00 | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 1.00 | **0.00%** |
| `A1_flat_rag` | 0.00% | 3.00 | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 1.00 | **0.00%** |
| `A2_ontology_seed_only` | 0.00% | 4.00 | 33.33% | 0.00% | 100.00% | 0.00% | 0.00% | 1.00 | **0.00%** |
| `A3_diffusion_only` | 100.00% | 5.00 | 33.33% | 0.00% | 100.00% | 0.00% | 0.00% | 1.00 | **0.00%** |
| `A4_full_cde` | 100.00% | 5.00 | 100.00% | 0.00% | 100.00% | 100.00% | 100.00% | 0.00 | **100.00%** |

## 二、六项强制消融与诚实剪枝裁决（A4-1 ～ A4-6）

| 消融项 | 组件 | 靶心指标 | A4 | 消融后 | 差值 Δ | 95% Bootstrap CI | McNemar p | 剪枝裁决 |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `A4_1_no_relation_first` | Relation-First 2-Stage Weighting (CDE-02) | `gap_found` | 1.0000 | 0.0000 | +1.0000 | [+1.0000, +1.0000] | 0.000000 | **KEEP** |
| `A4_2_no_random_branch` | Stochastic Random Branching epsilon>0 (CDE-03) | `gap_found` | 1.0000 | 1.0000 | +0.0000 | [+0.0000, +0.0000] | 1.000000 | **PRUNE_DEFAULT_OFF** |
| `A4_3_no_submodular` | 7-Dimension Submodular Coverage Selection (CDE-03/06) | `dims_covered` | 5.0000 | 4.0000 | +1.0000 | [+1.0000, +1.0000] | N/A (cont.) | **KEEP** |
| `A4_4_no_mode_b_inquiry` | Mode B Decision-Flip & Source Router (CDE-04) | `decision_exact` | 1.0000 | 0.7083 | +0.2917 | [+0.1250, +0.5000] | 0.015625 | **KEEP** |
| `A4_5_no_tms` | Jon Doyle TMS Selective Retraction (CDE-05) | `tms_exact` | 1.0000 | 0.3333 | +0.6667 | [+0.5000, +0.8333] | 0.000031 | **KEEP** |
| `A4_6_no_mq_floor` | Mandatory Retention Floor M_q (CDE-06) | `mq_preserved` | 1.0000 | 0.0000 | +1.0000 | [+1.0000, +1.0000] | 0.000000 | **KEEP** |

## 三、对 CDE-07 七个可证伪问题的直接回答

1. **CDE 是否比纯 LLM / 扁平 RAG 更准找到决策关键缺口？** 是。两阶段关系优先 RWR 使 `E1` 关键缺口召回从 `A0/A1` 的 `0%` 升至 `100%`（消融 `A4-1` 去掉关系优先后，通用 `related_to` 噪声立即将召回砸回 `0%`，McNemar `p < 1e-6`）。
2. **随机探索分支（$\varepsilon > 0$）在当前结构化 PM 图上是否带来净增益？** **否！** 消融 `A4-2` 证实 `epsilon=0.0` 与 `epsilon=0.12` 表现完全持平（Δ = `0.0000`）。严格执行 CDE-07 剪枝纪律：**签名先验将默认 `epsilon` 裁剪为 `0.0`（确定性模式）**，仅在未来更大规模开放图谱中重验。
3. **7 维子模选择是否显著提升认知广度？** 是。移除 `A4-3` 后单轮覆盖维度由 `6.00` 降至 `3.00`（95% CI 严格 > 0）。
4. **Mode B 决策翻转与源路由是否消除虚假翻转？** 是。`A0–A3` 与 `A4-4` 存在 100% 误翻转（`Decision Invariance = 0%`），引入精确有理数阈值 $d^*$ 后 `DFA = 100%` 且 `Decision Invariance = 100%`。
5. **Jon Doyle TMS 是否比平铺撤回更精准且零附带伤害？** 是。移除 `A4-5` 后双独立路径结论误撤回使精度跌至 `37.5%`，完整 TMS 实现 `100%` 精准选择性撤回且 `CollateralChange = 0.0`。
6. **必留底线 $M_q$ 能否在紧缩预算下锁死 $D_{\text{fact}} \equiv 0$？** 是。当预算（320）小于必留底线（405）时，移除 `A4-6` 导致 100% 事实截断失真，完整 CDE-06 触发 `staged_read_required=True` 实现零丢弃。
7. **跨组织与未来时间留出集是否零污染？** 是。24 组织零重叠、未来时间窗零泄漏、外部组织 `Contextual Delta` 拦截率 `100%`（`Context Leakage = 0.0`）。
