# 从故事线到可编辑 PPT

先确定听众需要判断什么，明确本页论点和能支撑它的证据。遵循[汇报材料通用规范](report-standard.md)。每页只保留一个主视觉。需要概括分布又需要解释机制时，可让一块辅助证据服务于同一论点。两块材料缺少共同依据时，保留单图或补查来源。

## 选择输入方式

| 当前材料 | 在 `storyline.json` 中填写 | 生成内容 |
|---|---|---|
| 已有两至三份互补或并列证据 | 内容页 `blocks` 中写一个 `auto_layout`，声明 `relation`（可选 `quality_gates`）与 2–3 个填好内容的 `items` | 引擎按内容关系实测分栏、堆叠及 T/L 型嵌套布局，过质量硬闸门后输出普通 `split`/`stack`；无解时附带 `recovery_plan` 压缩或拆页方案 |
| 目前只有论点、逻辑或图示意向 | 保留 `logic_relation`，按需填单图 `visual_hint` | 路由建议与示例骨架。需替换示例文字和数值 |
| 旧稿显式指定 `split:composition_bar+fork_paths` 或 `secondary_hint` | 继续使用原有提示 | 保持旧的预设组合示例。换成实测组合时，移除旧提示并在该页提供完整 `blocks` |

模型只交内容、关系和主次。引擎决定图形位置、宽度和组合方式。主次由 `focus_role` 表达，允许辅助证据先出现，允许实测选中等宽分栏。图表的数据轴、地图坐标和象限数值属于业务数据，应按各积木的契约保留。

故事线桥接只为主片和备查内容页生成一组主辅证据，自动提供页眉和来源脚注。封面、收束页保留原处理方式。已有完整作者意图，或同页还需第三件积木时，保留全部 `page.blocks`，直接使用 `draft --auto-layout intent.json --output author.json --report layout.json`。单图作者稿可直接进入 `measure`。

## 合成示例

以下数据只用于演示接口。实际使用时，登记与复核数字、流程步骤、范围和出处都应取自原始材料。

```json
{
  "storyline_version": "0.1",
  "project_id": "demo",
  "audience": "工作组",
  "decision_goal": "核定待复核记录",
  "pages": [{
    "id": "check",
    "role": "evidence",
    "title": "登记与复核",
    "claim": "本期登记30项，其中23项已复核，剩余7项需核查",
    "claim_highlight": "剩余7项需核查",
    "source": "本期登记台账（合成记录，按登记项去重）",
    "blocks": [{
      "id": "pair",
      "block": "auto_layout",
      "items": [
        {
          "id": "groups",
          "block": "evidence_table",
          "focus_role": "context",
          "heading": "分组记录",
          "columns": ["组别", "已登记", "已复核"],
          "rows": [["甲", "20", "16"], ["乙", "10", "7"]]
        },
        {
          "id": "audit-process",
          "block": "process_flow",
          "focus_role": "focal",
          "nodes": [
            {"id": "register", "label": "登记"},
            {"id": "review", "label": "复核"},
            {"id": "file", "label": "归档"}
          ],
          "edges": [
            {"from": "register", "to": "review"},
            {"from": "review", "to": "file"}
          ]
        }
      ]
    }]
  }]
}
```

- 使用全稿唯一、适合 SVG 的稳定 `id`。组合含 `id`、`block`、`items`，可选 `relation` 与 `quality_gates`。不填 `relation` 时沿用旧双元主辅契约（2 项，一个 `focal`、一个 `context`）；填 `relation` 时支持 2–3 项与平权对照：
  - `overview_detail`（总览+展开）、`parallel_compare`（平权并行对比，可省 `focus_role` 或写 `"equal"`）、`mechanism_rules`（机制+规则）、`claim_evidence`（主张+证据）、`cause_effect`（因果/现状→举措）、`summary_breakdown`（顶总下分 T 型拆解）。
  - 声明 `relation` 或 `quality_gates` 时默认启用卡内空洞率硬闸门（`max_unused_inner <= 0.45`，拦截大面积空框）与主次/平权面积占比底线；若无候选达标，报告附带 `recovery_plan`（含按栏宽计算的精简字数建议与语义两页拆分方案）。
  - 图表使用 `block: "ft_chart"` 与对应 `asset`、`data` 和可选 `options`。保留实际的标题、皮肤、标注和事实引用。
- 新组合页用非空 `claim` 给出判断，用 `source` 写明实际出处或统计口径。两者均可在文本中包含 `{{fact:<id>}}`。可选 `claim_highlight` 应在事实解析后连续匹配论点。只有来源编号时，在 `source` 写明读者可核查的出处，底层绑定仍保留在 `sources` 和 `facts`。
- 子项的 `fact_ref` 指向已声明的事实 ID。已绑定来源的 `source_ref` 需要对应的 `{id, revision}`。其余文字引文原样保留，`unverified_source_ref_pages` 列出需要人工核查这类引用的页面。
- 同页移除 `visual_hint`、`secondary_hint`、`secondary_logic`、`left_focus_tag` 和 `right_focus_tag`。确有业务含义的区域标签可在对应子项使用 `focus_tag`。避免输入坐标、字号、栏宽、比例和容器几何。流程图用节点及依赖关系表达次序。
- `role` 可选 `cover`、`summary`、`diagnosis`、`argument`、`evidence`、`debate`、`plan`、`decision`、`ending` 或 `appendix`。`section` 默认 `main`，`appendix` 默认归入 `backup`。备查页会移动到分隔页后并带 `BACKUP` 眉标。
- `kicker`、`title`、`claim` 组成页眉。可用 `evidence_summary`、`counter_argument` 和 `logic_relation` 交代依据、反方与推理，显式 `notes` 写成简练的书面议论，省略排版说明。
- 顶层可提供 `theme_pack`、`palette_id`、`scene_brief`。新组合稿也保留 `brief` 中的主题、设计档、`confidentiality_level`、`fact_binding_policy` 和 `execution_ledger_verified`。同一字段多处声明时必须一致。通过 `templates` 查找可用企业母版。

## 运行与复核

缺少故事线文件时可先用 `draft --storyline-template --output storyline.json` 获取示例。示例页的论点、日期和出处均需核实。已有上述输入时可以直接起稿，`route` 只用于可选的前置检查。

```text
python -B "<HTR>/scripts/report_engine.py" capacity --blocks ui.gantt_roadmap,ui.callout_banner --split 3:2
python -B "<HTR>/scripts/report_engine.py" route --storyline storyline.json
python -B "<HTR>/scripts/report_engine.py" draft --storyline storyline.json --output author.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json --geometry-policy computed --cache-dir .htr-cache
python -B "<HTR>/scripts/report_engine.py" build --input author.json --geometry-policy computed --for-audience --render-pngs --output built --pptx report.pptx
```

0. **写前先查栏宽容量（减少试错返工）**：落笔前用 `capacity <block> --split 3:2`、`capacity --blocks ui.a,ui.b --split 3:2` 或 `discover <block> --split 3:2` 查清目标栏宽下的安全条目数与中英文字数预算；`measure` 默认一次收齐全部选中页及单页内全部积木的错误（附 `error_summary` 与 `fix_hint`），加 `--cache-dir <包外目录>` 可在微调单页时复用未改动页结果。

1. `route` 只规划结构与主次。标成 `declared_auto_layout` 的页面尚未测量。只有建议且 `status` 为 `requires_bound_data` 时，需先补齐互补证据。
2. `draft` 对含组合声明的稿件执行全稿事实解析和布局复验。成功回执中的 `supplied_pages` 标记作者提供内容的页面，`example_pages` 标记仍待替换的示例内容页。报告的 `auto_layout.pages` 记录各候选、选中布局及可回溯的表达转换。获得草稿只代表布局测量通过，业务逻辑、来源真实性与对外披露仍需审核。
3. 含声明页时，未给 `--report` 将在输出文件旁生成 `<输出文件主名>.layout.json`。未含声明页时沿用原有可选报告。输出和报告都要使用全新、互不嵌套的路径。组合校验或求解失败时只写失败报告，先看 `stage`、`code`、各页 `failures` 和 `next_actions`，再按归因修正原始输入。修改内容后重新运行 `draft --storyline`。可用 `--prior-report` 传入历史报告，历史失败仅在输入与运行环境相符时参与重试。
4. 素材目录默认是故事线所在目录。跨目录保存作者稿或自定义 `--assets`、`--template`、`--tokens` 时，按回执的 `measure_command` 复验，构建时沿用相同参数。相对来源绑定仍指向原始文件。
5. 全部示例替换后，核查每页可见文字不超过 200 字、标注至少 9pt、正文可读，复核 `copy_budget` 和 `voice_flags`。构建后逐页查看 PNG，检查密度、留白、遮挡及图文关系，再交由独立 `report-audit` 完成检查。

## 从业务关系筛选图示

[多学科透镜](../knowledge/business-discovery/disciplines/README.md)可辅助梳理机制。下表用于初筛。只有原始材料支持相应关系时才采用。

| BD 学科发现的机制 | `logic_relation` 写法线索 | 优先命中的 HTR 可视形态 |
|---|---|---|
| **博弈论**（收益矩阵 / 激励相容 / 委托代理） | “各主体策略组合收益矩阵” / “现行激励与改制后路径分岔” | `ui.value_matrix` / `ui.fork_paths` |
| **运筹学**（TOC 瓶颈 / 排队过载 / CPM 关键路径） | “关键路径与基线延期+依赖” / “串联排队瓶颈阻塞流程” | `ui.gantt_roadmap` / `ui.process_flow` / `ui.funnel_flow` |
| **会计学**（三表钩稽 / 利润-现金桥 / 杜邦 ROIC） | “利润到经营现金流增减桥” / “ROIC 杜邦因子树” | `ui.budget_bridge` / `ui.tree_diagram` |
| **统计学**（均值陷阱 / 辛普森悖论 / 回归与混杂） | “分位与长尾耗时分布” / “分层前后对比反转” / “双变量散点回归” | `chart.boxplot` / `chart.slope` / `chart.scatterplot` |
| **社会学**（正式与非正式交接 / 松耦合空转 / 权责） | “四级主体五阶段跨层级泳道” / “正式与监督虚线架构” | `ui.swimlane_flow` / `ui.org_chart` |
| **议论文与汇报学**（破立结合 / Steelman 拆驳 / 四要件拍板） | “As-Is 与 To-Be 假设测算及反方拆驳” / “四要件决策拍板与升级” | `ui.as_is_to_be` / `ui.decision_ask` |
| **马哲与毛概**（全局与局部 / 主次矛盾 / 阶段演化） | “全局占比定位与主要矛盾分岔剖析” / “顶层战略屋五支柱” | `ui.composition_bar` 与 `ui.fork_paths` 主辅组合 / `ui.house_pillars` |
