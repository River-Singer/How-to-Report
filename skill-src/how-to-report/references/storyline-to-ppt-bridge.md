# 从汇报思路到原生 PPT：规矩清晰、路径顺滑的创作桥接

本手册解决 HTR 内部最容易断裂的一跳：**业务思路与《汇报方案.md》已经理清，一进 PPT 生成却退化成纯文本墙、模板死板轮换、逻辑与图示脱节或页脚半屏悬空**。

> **设计哲学（规矩在出口，路径给自由）**：随着模型越来越聪明，过度死板的中间流程只会束缚创造力。本桥接工具（`storyline.json` / `route --storyline` / `draft --storyline`）是**顺手的加速器与防呆脚手架，不是强制卡口**——AI 既可以用它一键完成全稿防单调起稿，也可以在思路清晰时直接编写 `page.blocks`、自由组合 29 弹性拓扑 / 68 FT 图表或用 `ui.custom_svg` 发挥创意。**唯一不可退让的是出口四条 Hard 底线**（事实口径保真、原生可编辑不交纯文本墙、可读贴底色阶克制、真看成图与独立审计）。

---

## 一、为什么不能“从文字稿直接手写 `author.json`”

常见掉链子有四种：
1. **论证还没定型就先排版**：页眉只写了名词主题（如“进度说明”），没有可反驳的判断句（`takeaway`），整套沦为说明文流水账；
2. **逐页随手挑积木导致单调或阉割维数**：前 4 页全用同一种卡片或强把 6 列 5 行流程压成 3 个文字框；
3. **误走底层裸 `layout`**：丢掉 `page.blocks` 的自动页脚贴底（`justify="space-between"`）和语义色彩护栏，出现半屏悬空页脚与整段亮蓝正文；
4. **把版式说明写进讲者备注**：PPT 备注里写“左主 61% 右辅 39%”，无法直接上台口播。

---

## 二、顺滑工作主干（推荐路径，可按任务自由裁剪）

```text
Step 1  锚定汇报目标：按需借 BD 13 科透镜穿透主矛盾；HTR 分流提问（无关项直接忽视，可自查/可收窄项直接吸收，仅真阻塞项问用户）
Step 2  快速落骨架（二选一，不捆绑）：
        • 推荐多页起稿：写 storyline.json → route --storyline（审思路+防单调路由）→ draft --storyline 生成 page.blocks 骨架
        • 轻快/高创意直写：直接编写 page.blocks（自由调用 29 弹性拓扑、68 FT 图表、split+stack 与 ui.custom_svg）
Step 3  填实真实事实、口径、边界与书面口播 notes → measure 预检 0 溢出 / ≥9pt / 0 纯文本墙 / 0 蓝字滥用 / 0 悬空页脚
Step 4  build --for-audience --render-pngs → 逐页目检 PNG 润色 → 干净上下文独立 report-audit 过 verify (EXIT=0)
```

一键起手命令：

```text
python -B "<HTR>/scripts/report_engine.py" draft --storyline-template --output storyline.json
python -B "<HTR>/scripts/report_engine.py" route --storyline storyline.json
python -B "<HTR>/scripts/report_engine.py" draft --storyline storyline.json --output author.json --report bridge-report.json
python -B "<HTR>/scripts/report_engine.py" measure --input author.json
python -B "<HTR>/scripts/report_engine.py" build --for-audience --render-pngs --input author.json --output built --pptx report.pptx
```

---

## 三、`storyline.json` 最小契约与防呆检查项

每页只需写清**业务思维字段**，不写任何像素坐标或颜色色号：

| 字段 | 职责 | 映射到 `author.json` / 审计项 |
|---|---|---|
| `role` | `cover` / `summary` / `diagnosis` / `argument` / `evidence` / `debate` / `plan` / `decision` / `ending` / `appendix` | 自动映射页型、封面/收束模板与默认逻辑偏置 |
| `section` | `main`（默认）或 `backup`（`role='appendix'` 自动归入 `backup`） | 自动详略分流：主片直击决策链；非主线定义/背景/细项标 `backup` 自动归组于末尾 `backup-divider` 之后并带 `BACKUP ·` 眉标（主片放说明文将触发 `expository_page_in_main_consider_backup` 预警） |
| `theme_pack`（顶层） | 可选企业模板 ID、中文别名（如 `"<企业名>"`）或 `theme-pack.json` 路径 | 先运行 `report_engine.py templates` 发现已安装企业模板；写入后自动绑定封面/正文/封底母版、Logo 与安全边距 |
| `kicker` / `title` | 导航眉标 + 概括主标题（4–10 字） | `slide_header.kicker` / `title` |
| `claim` / `claim_highlight` | **一句话核心判断**（必须含立场/数字/因果） | `slide_header.takeaway` / `takeaway_highlight`（缺失触发 `missing_claim_takeaway`） |
| `evidence_summary` | 核心事实与口径摘要 | 参与视觉路由 + 合成书面口播 `notes` |
| `counter_argument` | 最强反方质疑（Steelman）与拆驳边界 | 全稿缺失触发 `missing_counter_argument_or_debate` |
| `logic_relation` / `data_shape` | 本页真实逻辑或数据形态（含精确维数如“6列5行泳道”“8步流程”） | 喂给 `route_visual()` 命中精确拓扑/弹性变式/FT 图表 |
| `visual_hint` | 可选显式指定：`gantt_roadmap`、`chart.marimekko` 或双图组合 `split:composition_bar+fork_paths` | `split:` 自动按 **65:35 非对称比例** + `focus_role: focal/context` 编排，禁 1:1 均分 |
| `source` | 事实/文件出处与口径 | 自动挂入贴底 `source_footer`（缺失触发 `missing_source_grounding`） |

---

## 四、BD 多学科洞见到 HTR 视觉拓扑的精准映射

当 BD 借助[多学科透镜](../knowledge/business-discovery/disciplines/README.md)挖出深层机制后，在 `storyline.json` 的 `logic_relation` 中写出对应关系词，路由器即自动命中匹配图示：

| BD 学科发现的机制 | `logic_relation` 写法线索 | 优先命中的 HTR 可视形态 |
|---|---|---|
| **博弈论**（收益矩阵 / 激励相容 / 委托代理） | “各主体策略组合收益矩阵” / “现行激励与改制后路径分岔” | `ui.value_matrix` / `ui.fork_paths` |
| **运筹学**（TOC 瓶颈 / 排队过载 / CPM 关键路径） | “关键路径与基线延期+依赖” / “串联排队瓶颈阻塞流程” | `ui.gantt_roadmap` / `ui.process_flow` / `ui.funnel_flow` |
| **会计学**（三表钩稽 / 利润-现金桥 / 杜邦 ROIC） | “利润到经营现金流增减桥” / “ROIC 杜邦因子树” | `ui.budget_bridge` / `ui.tree_diagram` |
| **统计学**（均值陷阱 / 辛普森悖论 / 回归与混杂） | “分位与长尾耗时分布” / “分层前后对比反转” / “双变量散点回归” | `chart.boxplot` / `chart.slope` / `chart.scatterplot` |
| **社会学**（正式与非正式交接 / 松耦合空转 / 权责） | “四级主体五阶段跨层级泳道” / “正式与监督虚线架构” | `ui.swimlane_flow` / `ui.org_chart` |
| **议论文与汇报学**（破立结合 / Steelman 拆驳 / 四要件拍板） | “As-Is 与 To-Be 假设测算及反方拆驳” / “四要件决策拍板与升级” | `ui.as_is_to_be` / `ui.decision_ask` |
| **马哲与毛概**（全局与局部 / 主次矛盾 / 阶段演化） | “左全局占比定位 + 右主要矛盾分岔剖析” / “顶层战略屋五支柱” | `split:composition_bar+fork_paths` / `ui.house_pillars` |

---

## 五、出口底线四条铁律（其余尽情发挥）

1. **结构完整不缺判断**：每页先有清晰论点（`takeaway`）与真实逻辑关系，再配能一眼看懂的图示或图表，相邻页不单调轮换；
2. **走 `page.blocks` 享护栏，不退回裸文本框**：保留 `slide_header + <主图示/split/custom_svg> + source_footer`，让引擎兜住贴底、9pt 字号与黑灰白主色纪律；
3. **备注只写口播，不写版式**：讲者 `notes` 面向本场听众可直接念出，不写“左主 61%”“蓝标”等作者自言自语；
4. **始终以 `measure` + `build --for-audience --render-pngs` + 独立 `report-audit` 收口**：把规矩锁死在出口检验，把创作自由还给中间过程。
