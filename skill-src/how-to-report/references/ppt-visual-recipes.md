# 可重放的成稿设计组合

在确定页面任务、关系和可用材料后，从 `library` 查询相应关系，并实际查看预览。`structural-template` 提供结构基础，`designed-composition` 提供可绑定实际内容的成稿组合。查阅、解释和行动各自需要的数据与阅读位置，决定了本页适合取哪一种。

| 可调用 ID | 适用关系与容量 | 构形如何承担意义 | 不适用 |
| --- | --- | --- | --- |
| `recipe.editorial-pillars` | 3–4 个同级能力、解释或支柱，1 个共同说明 | 同一标题基线和等宽列表示同级；标题色分组，正文去外框，共同说明跨列归组 | 时间先后、上下级或输入输出关系 |
| `recipe.stage-ribbon` | 3–5 个有序阶段，1 个结果说明 | 连续方向带表达顺序；说明与阶段逐列对应，阶段出口统一收束 | 无顺序的并列项目；需按真实时间间隔定位的日期轴 |
| `recipe.capability-platform` | 2–4 类输入、1 个共享平台、2–3 类输出 | 平台横跨所有列，显式表达共同支撑范围；轻输入输出层和方向连接区分层级 | 无依赖的能力清单；复杂接口网、双向或多跳依赖 |
| `recipe.report-with-actions` | 一组可查记录、1–5 项解读或动作，可附一张有共同基准的数据图表 | 主栏把比较与明细放在同一阅读路径，侧栏以编号区分可执行的事项 | 缺少可核记录或需要跨多页展开的长篇论证 |

从 Storybook 搜索 `recipe.report-with-actions`。在包外新工作目录复制[报表与行动清单请求](../assets/design-system/examples/report-with-actions.json)为 `request.json`。主栏的 `slots.table` 承载精确记录，`slots.chart` 可选，可用 PowerPoint 原生图表比较有共同基准的数值；侧栏的 `aside_title` 和 `items` 给出有依据的解读或动作。下列命令可核对组合输入，生成作者工程并导出可编辑样页。

```text
python -B "<Skill>/scripts/report_engine.py" library recipe.report-with-actions
python -B "<Skill>/scripts/report_engine.py" compose --input request.json --output author.json --profile report-14pt
python -B "<Skill>/scripts/report_engine.py" build --input author.json --output built --geometry-policy computed --pptx report.pptx
```

这些组合共用测量式容器和角色样式。AI 提供内容和事实引用。`compose` 保存 `recipe_source`，`build --geometry-policy computed` 重放该来源，重新测量文字并计算 frame。更新原请求中的事实、文本或条目数后，重新 compose，再构建到新路径。超出容量时检查问题行、调整内容组织或另选能保留完整信息的构图。

主示例在 `assets/design-system/examples/presentation-ui.json`。从 CLI 的 `library recipe.stage-ribbon` 可取得其完整 schema、真实 SVG/PowerPoint PNG 预览和 request；再用 `compose --input REQUEST --output NEW_AUTHOR` 与 `build --input NEW_AUTHOR --output NEW_PROJECT --pptx NEW_PPTX --geometry-policy computed`。具体子命令参数以 `report_engine.py --help` 为准。

现行全局色卡为 `classic`，通过 `brief.palette_id` 明确选择；旧色卡已删除。分类色只分组，不表达数值大小；语义状态同时用标签。色块内前景经过对比度选择，正文黑色、次要文字深灰，字体和几何不因换色而静默改变。详见[Classic色彩规范](ppt-color-standard.md)。

最初三种组合在 0.11.6 加入。0.11.7 另提供[计算派生设计及局部组合](ppt-template-designs.md)。真实业务仍需核对论证、来源、密度与全稿减页。技术样例用于试用已支持的组合，成稿的读序与可读性要用实际内容和导出的页面检验。
