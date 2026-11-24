# 有序内容组的整稿分页

`paginate` 在明确允许合页的语义范围内，测量每个合法连续区间能否组成一页，然后用动态规划选择最少页数。它调用同一 `grid-compose` 布局、组件和 renderer 验证路径，不用字数估算高度，不缩字号、不删内容、不把整页缩成图片。

请求为 `pagination_request_version: "0.1"`、`project_id`、`title`、有序 `groups`、允许的 `patterns` 和 `constraints`。`groups` 直接沿用 grid 请求的 group/block 合同，可以包含 `design-block` 的普通子树、真实注册 chart 资产、图标、文字或已支持的组件。每个 group 都是不可拆的完整单位，所有 group 必须按输入顺序保留一次；需要改组、删除或重写时应先由内容规划明确授权并建立新请求。

`constraints.merge_regions` 必须显式列出允许同页分享空间的连续 group ID 数组，按原顺序覆盖每个 group 一次。不同 region 之间绝不合页；同一 region 只是允许尝试，不保证物理可行。可再声明 `keep_together`（连续 ID 数组不可被页界拆开）、`break_before`（必须在某 group 前分页）和 `must_keep`（显式重要组；即使未列出，其余组也不会删除）。正交任务、结论与所需证据、隐含理解顺序不能由引擎猜测，必须在这里表达。互相冲突的约束直接拒绝。

`patterns` 是有限的真实 `grid.Gxx` ID 集。每个候选保留原 role，并遵循各模式的语义容量；不把 flow 擅自改成 primary 或 supporting。使用 G10 时须提供 `bands`：按原顺序覆盖全部 groups 的显式分带，每带最多4组。每个连续页区间取原 bands 的交集，只有其中存在2–3带才尝试G10；如果不允许跨页拆开某一带，还应将其列入 keep_together。

程序建立边 `i → j`：第 i 至 j−1 个组通过至少一个声明的模式、真实宽度测量、文字与组件展开、renderer 校验之后，该边才可用。状态 `D[j]` 为前 j 个组的最佳已知路径，按以下字典序比较：

1. 总页数；
2. 各页实际所需高度之和（用微像素整数求和）；
3. 栅格求解器记录的文字行数之和；
4. 稳定的区间 group ID、pattern 和 variant ID。

候选数上界为 `O(n²K)`，真实成本还包括每条边的有限布局变体与测量。当前输入最多64组，每页最多12组，来自现有 grid 合同。高度与行数是可解释的容量和紧凑度成本，不是审美评分。焦点、比例、关系是否清楚和叙述是否容易理解仍应对实际成稿复核；分页变化也需要重新审核叙述边界。

预算显式写在 `budget` 中：`max_interval_pattern_evaluations` 默认256、上限4096；`max_layout_candidates` 默认512、上限16384。前者计实际区间+pattern 调用，后者计该调用的真实有限布局变体。最终所选作者的普通 preflight 单独记录，不混入候选搜索成本。程序不会执行超过预算的候选；未执行者记为 `not_evaluated_budget`，不能当作失败。已经找到完整路径时可返回 `budget_exhausted_feasible` 作者，但 `optimal_within_declared_constraints=false`；没有完整路径时返回错误报告，不输出缺组的半份作者。

只有全部有限候选搜索完成，才把有效路径标为 `optimal_within_declared_constraints`。这表示在已声明的边界、不可拆组、模式和当前字体环境下页数最少，不表示把语义重组、跨主题合并、其他未支持模式也穷尽了。相同输入和环境有确定的路径与持久布局树；修改内容或约束后重新 paginate，再正常 computed build。

报告保存全部连续区间、语义拒绝、各 pattern 的布局变体树、实际需求、失败节点与阶段、选中路径和预算状态。对每一对相邻输出页，还指向两页全部组的联合区间：因边界不可合、所有真实候选失败，或因预算而尚未测量。只有前两者可称为“这两页在当前模型下不能再合并”；预算未知不是证据。

包内可直接调用的合成 JSON：

- [三页普通栅格基线](../assets/design-system/examples/pagination-ordered-baseline.json)：先 grid-compose，每组单独一页。
- [同内容有序分页](../assets/design-system/examples/pagination-ordered.json)：实际测量后三组完整内容使用两页，三组联合区间溢出，未缩字。
- [两个设计块与真实图表](../assets/design-system/examples/pagination-composition.json)：同一页保留 parallel、comparison 和 `chart.lollipop`，由真实候选测量决定。

普通调用为 `paginate --input request.json --output author.json --report pagination-report.json [--assets assets]`，随后 `build --geometry-policy computed --input author.json --output project --pptx result.pptx`。来源、事实引用和所需资产沿正常作者合同保留；完整工作流不依赖仓库中的临时 Python 组装脚本。
