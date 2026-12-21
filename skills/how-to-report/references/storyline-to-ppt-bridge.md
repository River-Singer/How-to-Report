# 从故事线到可编辑 PPT

先确定听众需要判断什么，明确本页论点和能支撑它的证据。遵循[汇报材料通用规范](report-standard.md)。每页只保留一个主视觉。需要概括分布又需要解释机制时，可让一块辅助证据服务于同一论点。两块材料缺少共同依据时，保留单图或补查来源。

## 选择输入方式

| 当前材料 | 在 `storyline.json` 中填写 | 生成内容 |
|---|---|---|
| 已有两至三份互补或并列证据（需要明确主次比例或 T/倒 T 布局） | 可直接写显式 `split`（如 `ratios: [65, 35]` / `[6, 4]`）与 `stack` 嵌套，或写一个 `auto_layout`（声明 `relation`、2–3 项 `items` 和可选 `quality_gates`，含 `max_tail` 底部留白上限） | 引擎按左上对齐默认排布，显式容器直通测排；`auto_layout` 实测分栏、T/倒 T、L 型与堆叠并输出 `split`/`stack` 作者稿 |
| 目前只有论点、逻辑或图示意向 | 保留 `logic_relation`，按需填单图 `visual_hint` | 路由建议与示例骨架。需替换示例文字和数值 |
| 旧稿显式指定 `split:composition_bar+fork_paths` 或 `secondary_hint` | 继续使用原有提示 | 保持旧的预设组合示例。换成实测组合时，移除旧提示并在该页提供完整 `blocks` |

AI 按阅读顺序提交内容、关系和主次，保留用户已锁定的要求。辅助证据可在前，主次由 `focus_role` 表达。引擎决定位置、尺寸与组合方式。图表的数据轴、地图坐标和象限数值属于业务数据，须按各积木的契约保留。

主片和备查内容页每页可声明一组证据，页眉和来源脚注由桥接程序生成。封面、收束页沿用原处理方式。已有完整作者意图稿或稿内 `locks` 时，保留原始 `intent.json` 和全部 `page.blocks`，直接用 `draft --auto-layout intent.json --output author.json --report layout.json`。单图作者稿可直接进入 `measure`。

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
      "relation": "overview_detail",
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

- 使用全稿唯一、适合 SVG 的稳定 `id`。有主次时用一个 `focal` 和一至两个 `context`。旧稿省略 `relation` 时只接受一主一辅。
  - 按事实关系选 `overview_detail`（总览与展开）、`mechanism_rules`（机制与规则）、`claim_evidence`（主张与证据）、`cause_effect`（因果或现状与举措）、`summary_breakdown`（总括与拆解）。
  - 并列对照用 `parallel_compare`，可省 `focus_role` 或写 `equal`。默认两项各占槽位总面积至少 38%，三项各至少 24%，最大与最小之比不超过 1.65。标出重点也保留等权检查。显式关系默认限制可测卡内未用面积占比 `max_unused_inner` 为 0.45。
  - 图表使用 `block: "ft_chart"` 与对应 `asset`、`data` 和可选 `options`。保留实际的标题、皮肤、标注和事实引用。
- 新组合页用非空 `claim` 给出判断，用 `source` 写明实际出处或统计口径。两者均可在文本中包含 `{{fact:<id>}}`。可选 `claim_highlight` 应在事实解析后连续匹配论点。只有来源编号时，在 `source` 写明读者可核查的出处，底层绑定仍保留在 `sources` 和 `facts`。
- 子项的 `fact_ref` 指向已声明的事实 ID。已绑定来源的 `source_ref` 需要对应的 `{id, revision}`。其余文字引文原样保留，`unverified_source_ref_pages` 列出需要人工核查这类引用的页面。
- 同页移除 `visual_hint`、`secondary_hint`、`secondary_logic`、`left_focus_tag` 和 `right_focus_tag`。有业务含义的区域标签可在子项使用 `focus_tag`。不输入页面坐标、字号、宽高、比例或流程节点行列号。流程图写节点与依赖。
- `role` 可选 `cover`、`summary`、`diagnosis`、`argument`、`evidence`、`debate`、`plan`、`decision`、`ending` 或 `appendix`。`section` 默认 `main`，`appendix` 默认归入 `backup`。备查页会移动到分隔页后并带 `BACKUP` 眉标。
- `kicker`、`title`、`claim` 组成页眉。可用 `evidence_summary`、`counter_argument` 和 `logic_relation` 交代依据、反方与推理，显式 `notes` 写成简练的书面议论，省略排版说明。
- 顶层可提供 `theme_pack`、`palette_id`、`scene_brief` 与调研合成的 **`custom_skin`**（无锁定企业母版时，先搜索对应行业主流 PPT 风格再合成当次皮肤，如财经汇报 `0.5pt` 细表框 + 高对比图表）。新组合稿也保留 `brief` 中的主题、设计档、`confidentiality_level`、`fact_binding_policy` 和 `execution_ledger_verified`。同一字段多处声明时必须一致。通过 `templates` 查找可用企业母版，通过 `discover --styles` 查看皮肤结构与行业起手式。
- 辅区（`context`）数据仅 ≤4–5 项且放在窄侧栏时，优先将小图表降级为紧凑型 `ui.evidence_table` 保留原数与单位，避免压缩主视觉；宽幅时间线/状态轨优先置于倒 T 型底部或顶部通栏，消除 35% 以上底部大留白。

## 运行与复核

缺少故事线文件时可先用 `draft --storyline-template --output storyline.json` 获取示例。示例页的论点、日期和出处均需核实。已有上述输入时可以直接起稿，`route` 只用于可选的前置检查。

```text
python -B "<HTR>/scripts/report_engine.py" capacity --blocks ui.evidence_table,ui.process_flow
python -B "<HTR>/scripts/report_engine.py" route --storyline storyline.json
python -B "<HTR>/scripts/report_engine.py" draft --storyline storyline.json --output author.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json --geometry-policy computed --cache-dir .htr-cache
python -B "<HTR>/scripts/report_engine.py" build --input author.json --geometry-policy computed --for-audience --render-pngs --output built --pptx report.pptx
```

0. `capacity` 可预估条目数与字数。单图可放仍需实测同页。FT `chart.network` 以线宽表达关系权重，不自动吸附。若拖动任一节点都须保持连接，改用双端绑定的原生连接符并在 PowerPoint 复验。`measure` 汇总选中页的 `error_summary` 与 `fix_hint`，`--cache-dir` 可复用未改动页。

1. `route` 只规划结构与主次。标成 `declared_auto_layout` 的页面尚未测量。只有建议且 `status` 为 `requires_bound_data` 时，需先补齐互补证据。
2. `draft` 解析全稿事实并复验布局。三项常规候选已按关系包含 T 型或 L 型。常规试排未通过时，可按实测容量限次补测栏宽。图示、FT 图表、证据表各一项且仍受容量限制时，可按原序补试一次未测的 T/L 组合。部分自动图表与图示叠排可重分高度。成功回执中 `supplied_pages` 标记作者供稿页，`example_pages` 标记待替换页。查 `auto_layout.pages` 中的 `trials`、`choice` 和 `transforms`。

   三项布局通过且有余量时，可试将单元格字号从 12pt 增至 14pt。适用于图示、FT 图表、证据表各一项时独占一栏的证据表，或三栏并排时的多张证据表。`table_expansion.selected` 有索引（含 0）才表示采用，涉及的表见 `table_expansion.table_ids`。业务逻辑、来源真实性及披露范围仍须审核。

3. 输出和报告用全新、互不嵌套的路径。含组合声明时默认生成同名 `.layout.json`。组合校验或求解失败只写报告。输入有误查 `stage`、`code`。无解时查顶层 `pages[]` 内的 `trials`、`diagnosis.controls` 和 `diagnosis.first_step`，逐项全宽缺测时查原因。`recovery_plan` 只建议精简或拆页。内容或约束改变后改原始故事线重跑 `draft --storyline`。`--prior-report` 仅供参考。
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
