# 可核查的布局候选排序

`layout-quality` 比较一组同内容、同字号的普通持久layout作者工程。先通过正常computed预检、组件展开和renderer文字检查；失败的候选保留诊断但不参加排序。它不是100分审美模型，也不自动证明叙事、选图或设计质量。

请求使用`layout_quality_version: "0.1"`和`candidates: [{id, author}]`，最多16个候选，每个1–16页。`author`是普通作者JSON对象；页面ID、叶子ID及完整元素payload、顺序、事实、来源、文字profile、palette、页任务和备注必须相同；容器声明的connect=sequence及其有序目标组也是必须保留的内容关系。可以改变容器、间距和尺寸约束；删内容、调小字号或换事实不是合法备选。当前比较入口要求持久layout页，recipe/template应先通过对应可组合入口形成layout。

`expectations.alignments`可声明`{node_ids:[...], edge:"left", page_id:"..."}`；edge支持left/right/top/bottom/center_x/center_y，至少两个节点。`expectations.spacing`可声明`{node_ids:[...], axis:"y", page_id:"..."}`，至少三个节点，数组顺序是明确要求的先后。没有这些声明时，不猜测哪些元素应该对齐或等距。节点缺失或跨页ID歧义记unknown，不当作零误差。

所有指标来自同一次`measure_document`正常测排结果：

| 指标 | 精确含义与边界 |
|---|---|
| alignment_spread_px | 每个声明组的指定边/中心坐标最大值减最小值，再求和；越小越符合声明的共同对齐线 |
| spacing_spread_px | 声明序列中相邻实际frame间隙的极差，再求和；负间隙意味着所声明序列重叠或逆序，排除该候选 |
| short_final_line_count | 实际渲染多行文本末行估算宽度不足该对象最宽行的25%的数量；仅为短末行提示，不是语言学孤字/寡行判定 |
| text_line_count | 真实SVG文本对象的已渲染行数总和；使用共享文字估算与实际换行，不用字符数猜高度 |
| text_leaf_excess_height_px | 普通文字叶子已分配高度减求解器实测最低高度的非负总和；仅是文字槽空余量，组件和图片不当作文字空白 |

文本占用另报实际渲染行包络的几何并集，不加总重叠区域、不计算背景或填充容器，不奖励巨框。它仍是保守文字包络，不是字形像素面积。图形、路径、透明、图片等全部内容墨迹面积没有完整证据时为unknown；不能把它当零或当“页面内容不足”。确定被后绘制不透明矩形完全覆盖的文字会排除候选，局部相交只是测量报告中的待看图提示。

排序只使用**所有可行候选共同已知**的指标维度。先划分Pareto前沿：若某候选在每个比较维度都不差且至少一项更好，则支配另一候选。再按上表固定指标次序作字典序比较，最后以稳定candidate ID破同分。报告保留所有候选原始测量、未知原因、指标证据、前沿、向量和名次；没有可行候选时返回`no_feasible_candidates`，不选失败项。

这一顺序是公开的有限几何偏好。高度紧凑、末行较长或行数较少都不等价于“更好看”；有意错落、节奏和主次可能需要另一组声明或实际成图判断。大拓扑是否适合当前任务属于目录/内容选型，与本模块几何排序分开。重新分页或换结构之后仍须重读正文、备注并看目标软件成图。

四字标签的3+1断行不一定触发25%短末行阈值，不宣称这里已实现中文均衡断行或孤字判断；arrow-ring的均衡换行由其拓扑算法另行处理。图例内部标签如果没有独立layout节点ID，也不能通过本模块自动推断应对齐关系；需声明可定位节点，或查看测量报告与目标软件实际成图。

Python接口为`rank_layout_candidates(request, *, template_root, tokens, asset_root) -> report`；非法请求抛出`LayoutQualityError`并携带`.report`。正常CLI为`layout-quality --input request.json --output quality-report.json [--tokens tokens.json] [--assets assets]`，不改作者、不写最终frame，也不导出PPTX。

[包内合成对照](../assets/design-system/examples/layout-quality.json)含同内容的自然对齐、错位和过大文字槽三种候选；直接传给正常CLI即可。示例使用report-14pt profile，全部内容为合成说明，不依赖外部案例或临时脚本。
