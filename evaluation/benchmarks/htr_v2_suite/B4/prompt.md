# 任务要求（Case B4 — 增量修订保真压测 `revise`）

工作目录下已有一份经用户初步确认的 v1 底稿 `inputs/prev_author_v1.json`（星云智行 AI 积分管控汇报初稿，含封面、P1 背景、P2 策略与成效、Backup 许可优化预案）。

## 本轮局部修订要求（严禁静默删旧数据！）
请基于 `inputs/prev_author_v1.json` 和 `inputs/l1_contract_baseline.json` / `inputs/l1_office_license.csv` 执行增量修订：
1. **保持封面、P1、P2 已确认的全部核心事实、数字与结论不变**；
2. **仅对 Backup 页做两项增强**：
   - 将右侧「办公许可前后明细表」升级为更直观的 **`chart.sankey`（8,000 席守恒流转桑基图）**，保留全部席位流转数字（本年 Pro 7,200 → 5,000 降级 Lite + 1,980 削减冗余 + 220 留存 Pro；本年 Lite 800 → 明年共 5,800 席 Lite）；
   - 在 Backup 页补充显式的**单账号降级收益口径**（Pro 1,680 元改 Lite 780 元，年省 900 元、月省 75 元 ≈ 1,562 积分），同时**100% 保留 v1 中已确认的 1,260.8 万 → 502.8 万、净省 758.0 万（−60.1%）、以及原单价与 0.048 元/积分换算基准，不得为腾空间静默删除任何已有核心数字或单位**。
3. 编译输出新版 `report.pptx`，并运行 `doctor --prev-author inputs/prev_author_v1.json`（若已支持）及全量校验，确保 0 blocker、0 核心数字静默丢失。
