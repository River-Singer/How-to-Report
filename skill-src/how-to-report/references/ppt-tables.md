# 明细表与表内日期区间

本页说明 `component: "table"` 的明细表及可选表内日期区间能力。可执行字段、容量和示例以 `components table` 为准，默认样式唯一来源为 `palettes.json` 的 `classic.styles.table`。它生成真实可编辑的 PowerPoint `a:tbl`；日期区间是表格之外的原生线、圆点和箭头，不是带 Excel 工作簿的图表。

计划与进度页先沿[计算派生设计](ppt-template-designs.md)选择已有甘特模板结构，保留任务、时间轨及责任信息的关系。四张规范图只定义tokens，不能据图中的表格另造一套默认甘特版式。本组件用于明确采用表内日期区间的结构；它的AutoLayout和原生输出检查不等于现有甘特模板已经复用或验收。

## 输入与计算

在持久 layout 树中放置一个 `sizing: "intrinsic"` 的 leaf，再沿正常 `build --geometry-policy computed` 构建。作者声明内容与可选宽度约束，父容器给可用宽度；引擎按真实字体与字号测量文字，计算列宽与逐行高度，然后把同一几何结果交给 SVG fallback 和原生表格。事实文本变化后必须重算。不要给 element 写 frame、x/y 或把手填坐标标成 computed。

```json
{
  "id": "observations",
  "type": "leaf",
  "sizing": "intrinsic",
  "element": {
    "type": "component",
    "component": "table",
    "title": "核验记录",
    "columns": ["范围", "观察及限制"],
    "column_weights": [1, 3],
    "rows": [["样本 A", "目前仅验证了第一步"], ["样本 B", "后续结果待核验"]]
  }
}
```

表格有 1–8 列、1–24 个正文行，所有行必须与列数一致；表头单独计算，不算正文行。标题可省略，存在时跨所有列合并。文本可用现有精确 fact 引用，来源引用随组件保留。默认是内容自适应列宽：每列测量保护文字单元的最小宽度及不换行的期望宽度，用既有有界 flex 分配器在可用宽度内分配，之后按最终列宽重新换行。整宽标题单独测量，不让标题抢占某一列。显式 `column_weights` 仍按正数比例分配，以保留已声明的布局意图。普通文字至少 16 SVG px（12 pt），标题、表头也不低于此值；SVG px 到 PowerPoint pt 的换算为 0.75。

2026-11-26 用户后续明确取消原参考图的三倍标题高度：标题、表头与正文共用同一单行基础高度（比例 1:1），标题以字重和填充分层。基础高度按三者最大的实际单行字号、行距和 padding 计算；紧凑甘特的标题/表头最低 12pt、正文最低 9pt，仍共用能容纳 12pt 单行的基准。每行再按本行的共享文字测量和原生段落高度增高，多行只撑高所在行；甘特表头另容纳真实日历轴。原生 EMU 整数分配可能让某行少一个单位，因此在所需文字高度上预留两个 EMU（约 0.00021 px）的量化余量，保持四边 padding 不被运行时限幅器削减。原生下限复用运行时估计，避免导出时静默削减上下边距；不是目标 PowerPoint 字体测量。这不是把所有长正文强行压回同一行高。高度不足、列宽不足或文字不能容纳时构建失败，应改内容组织、列宽或拆页，不自动缩字、不截断。

### 列宽、字体与间距约束

用 `column_alignments` 为每列指定 `left`、`center` 或 `right`，数组项数与列数相同。例如，`["left", "right", "left"]` 可让事项和处置说明沿左侧读，同单位金额沿右侧比。该列的表头、单元格及换行段落共用同一对齐方向和内边距。默认各列居中，跨列总标题独立居中。

`column_constraints` 与 `column_weights` 二选一。前者按列给对象，支持 `width`（固定）、`min_width`、`max_width`，例如 `[{"width":120},{"min_width":240,"max_width":600}]`。边界仍须容纳测得的保护文字单元；固定宽度小于最小需求、上下界矛盾或全部最小宽度超过画布会明确失败。剩余空间分配给可伸展列；全部列已到上限时保留右侧空白，实际表宽缩至列宽之和，不偷偷扩大固定列。报告分别记录 allocated_frame 和实际 frame。

可选的 `font_family`、`font_size`（SVG px）、`line_height`（字号倍数，1–4）、`paragraph_gap`（原段落之间 0–96 px）、`padding`（四边统一 0–128 px）和 `row_min_height`（0–1024 px）都参与测量及实际原生输出。缺省分别沿 body 字体、普通16/甘特compact12 px、1.2、0、Classic8 px、Classic28 px。每行高度取所有单元格需求的最大值；不能通过较小 row_min_height 截掉文字。列宽、内容、字体或字号变化都会重新计算。真实字体显示仍依赖宿主可用字体；不把格式名称当作跨机器 fallback 证明。

物理换行由共享测量器计算，SVG 与 native 使用同一批行。native 把这些物理行输出为显式段落：换行中间行的段后距为0，原段末才应用 paragraph_gap，最后一行段后为0。报告保留原始文本、原段落起点和物理行映射；这保证字符与几何可追踪，不声称 PowerPoint 编辑器中的段落结构仍与原文完全相同。空单元格保持真空，字号/字体及段距明确写入，不能用插空格撑高或继承母版字号。

原生 `a:tbl` 使用连续行列，没有 CSS 式 row_gap/column_gap；此接口不接受这些字段。单元格留白由 padding、行高、列宽与分隔线表达。需要独立卡片间距应使用外层 layout 容器，不能把没有实际渲染的 gap 字段写进报告。

单元格为普通文字：接受字符串/数值、这些值的列表、精确 `{ref, format?}`、仅含 `parts` 数组或仅含 `text` 的包装。表达式递归校验；不支持的富文本样式、同时声明 `text` 与 `parts` 或其它额外字段会拒绝，不静默丢弃。CRLF/CR 统一为换行，文字和空格保留。

标题可用 `title_variant: "primary" | "white" | "blue"`；颜色来自唯一 Classic 样式。标题不画边线，正文默认白灰交替、水平分隔线、竖向居中；`banded: false` 使用纯白正文。此有限入口不接受任意单元格颜色、合并或手工坐标，避免偏离样式和测量合同。

## 明示日期区间

在同一个 table element 中设置 `gantt`，指定一个正文内容为空的 timeline 列；任务标签放在其他列。列标题后由程序附加同源真实起止日期和 inclusive 说明，日期不会仅藏在 metadata。列头下方显示可计算的真实日历轴，`gantt.axis_unit` 可设 `auto`（默认）、`day`、`week`、`month`、`quarter`。auto按实际跨度、最终时间列宽和字号逐级选择能容纳全部刻度标签的最细粒度；不删刻度、不缩字、不把长短月份画成等长。周按周一/ISO周号，月/季按真实日历边界，首尾部分周期保留实际比例。显式粒度无法放下标签时拒绝。日期必须是真实 ISO 日历日期，也可来自精确 fact 引用。

```json
{
  "type": "component",
  "component": "table",
  "title": "执行日期",
  "columns": ["任务", "日历范围"],
  "column_weights": [1, 4],
  "rows": [["核验", ""], ["复核", ""]],
  "compact": true,
  "gantt": {
    "column": 1,
    "start": "2026-12-30",
    "end": "2027-01-03",
    "intervals": [
      {"id": "verify", "row": 0, "start": "2026-12-31", "end": "2027-01-01", "stroke_dash": "dash", "start_marker": "circle", "end_marker": "arrow"},
      {"id": "review", "row": 1, "start": "2027-01-03", "end": "2027-01-03", "color_role": "secondary"}
    ]
  }
}
```

`column` 和 `row` 从 0 开始；row 只索引正文，不含标题和列头。区间为闭区间，结束日期加一天转为几何右边界，因此同一天仍占一整天，跨月、跨年和闰日按实际日数成比例。每个 interval 有唯一 id，范围必须在日期域内；同一行重叠区间拒绝，需分配不同的行。区间宽度小于其线宽时拒绝，应缩小日期域或扩大时间列，不把区间强行拉长。只有事件点时可提供 `gantt.milestones: [{"id":"decision","row":0,"date":"2027-01-01"}]`，`intervals` 可省略。里程碑仅接受 id/row/date 与可选 color_role，画在该日中心的原生菱形；不补 start/end、不伪造持续时间。区间与里程碑 id 全部唯一。当前不接受小时粒度、自动进度推断或隐式重叠轨道。

`compact: true` 仅对显式 Gantt 生效，允许正文最低 12 SVG px（9 pt），标题和列头仍至少 16 px。区间支持 `stroke_dash: solid | dash | dot`，端点 `start_marker`、`end_marker` 为 `none | circle | arrow`，默认圆点；`color_role` 使用 Classic 已有角色，默认 primary。虚实、端点和颜色均由输入明示，程序不从颜色猜测完成、风险或劳动投入等业务含义。

## 产物与验收

内部 `table_report` 保存分配 frame、实际 frame、列宽、行高、逐格文字测量、日期域、刻度标签/候选测量、区间端点和里程碑位置；原生 metadata 与 SVG 的绑定哈希防止 fallback 已改而表格仍沿旧 JSON 导出。刻度、区间和里程碑图形都是 table replacement marker 的兄弟节点，原生替换不会吞掉它们。时间轴放在测得的列头保留区；区间和里程碑从最终正文行中心计算。

工程检查需核对真实 PPTX ZIP 中的 `a:tbl`、跨列标题、字体 pt、列宽行高与区间图形。此检查说明结构和可编辑性，不等于宿主视觉质量；同台 PowerPoint 的实际读取与成图仍需独立观察，`quality: not_assessed` 不得改写为通过。
