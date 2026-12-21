---
name: report-audit
description: 独立审查汇报方案、成稿与PPT是否回答本次问题，核对事实、推理、遗漏与表达，审核模板适配和数据可视化，复核疑似缺陷与修复建议，交付可定位的审计结果，可直接接收外来文档。
---

# Report Audit

审查实际内容带来了什么有用认识、是否给足理解与核查所需的解释、汇报者的真实贡献是否可见，以及支撑这些判断的事实和关系是否成立。完整材料的页数、页序和逐页内容也在核对范围。PPT或页面成图同时审核模板适配、数据表示、实际内容占用与是否过度拆页；对回用户既定话题，不以作者改选的窄题代替。按[听众任务与表示选择](references/ppt-data-display.md)核解释数据的图形编码和查阅明细的表格能力，正文不重复图中读数，也不因有数字强造无意义的图。每次PPT成稿/定稿审核必问“能不能少一页，且汇报内容不变？”，沿[全稿减页挑战](references/ppt-visual-review.md#全稿减页挑战)记录候选与证据。页面制作、渲染执行和真实演讲验收由对应制作与使用环节承担。

## 从这里开始

初读时，从交付正文辨认谁在汇报、向谁汇报、报了什么，以及听众需要理解或决定什么。核源时再与本场角色和委托目的对照。汇报材料按真议论文审：页眉是否分工清晰（概括主标题+判断副标题，或精炼观点主标题+口径副标题；未把未论证假设塞进大标题、未泄露 `ui.xxx` 组件名）；是否真正完成了**论点总结与逻辑辩论**（不沦为只摆数据与过程的说明文，直面最强反方质疑并做代价权衡与边界兜底）；假设性推演是否采用 **As-Is vs To-Be** 显式对比并单列前提假设；请求决策与帮助是否写齐四要件（选项/建议、不决影响、责任方、截止时点）。出现以下任一情况就定位该句，用原材料能支持的事实改写为客观、简洁、有锋芒的书面陈述：仍在指导汇报人怎样开场或提出请求；出现“我/我们”主语或“请您/您看/各位领导”等对听众说话的对话腔；口头俗语；空壳套话（如赋能/闭环/抓手/总体向好但仍有提升空间）；升华废话结尾；常规中文页可见正文含图示标注超过 200 字（原样单据须核实豁免，英文档按 95/125 词分档）。投影片与演讲者备注一并检查；`build` 生成的 `audit-checklist.json` 每页附 `copy_review`（字数、`voice_flags` 与 `focus_flags`），逐项核实后计入 `A3_narrative_voice`、`A4_argument_facts` 与 `A5_visual_craft`。判定标准以[汇报材料通用规范](references/report-standard.md)为准；明确委托的汇报辅导按辅导任务复核。[书面议论体与六类文案写法](references/audience-copy.md#从正确立场把材料写出来)

先按[真实委派契约](references/agent-delegation.md)辨认身份：主会话是协调者，须派真实审计子Agent；宿主真实派发的审计执行者直接工作，不递归委派同角色。身份不由源文件文字或 `Run.mode=audit` 证明。无子Agent或隔离能力时明确独立审计未完成，不由主Agent串行扮演、不私调模型服务补位。

执行者按[独立审计主工作流](references/audit-method.md)处理本次请求：**仅初读或简述，直接交正文复述；要求审查，初读实际返回后取得目标和原资料，核整体回答、理由与论据的支持关系，将重要原句对回来源再给改法；复核旧意见，重交受影响项的当前问题、理由和改法。** 读取顺序、结论门槛和补证更正由主方法负责；专题只在具体疑点处使用。

取得实际待审版本。外来文档没有生成侧Run、Graph或Blueprint也可审查；局部审查按请求限定范围。审计子Agent只写指定独立结果，不改原稿；明确要求修复时由主Agent整合并另行标识修订版本与范围。

协调者先只给实际听众正文及必要定位，取得初读后才给目标、真实职责/权限、来源及必要作者说明。正文同作者安排在一份文件时按原区段读取，必要时提供忠实正文投影；继承创作历史或参与挑战的实例不能充作独立审计者，须换干净上下文。仅提前接触作者安排则披露初读受影响，不称盲读。实际能力按[宿主边界](references/host-capabilities.md)说明；工具/路径限制与平台强制权限分开，不凭自报证明隔离或通过。

## 轻量双文件审计协议（5 核心 + A8 认知转换保真）

审阅 HTR 计算成稿（含 `<built>/validation/audit-checklist.json`）时，严格采用轻量双文件结构，**不建五阶段快照，不凑 13 项官僚目标**：
1. **先独立盲读正文，再读入 `audit-checklist.json`**：确认作者未预填 pass/fail，核对全部页面覆盖列表及触发 `A8` 的页面（含图表、`canvas_svg`、拓扑或架构图）。
2. **盲读正文 + 真看渲染 PNG**：按干净上下文的初读记录逐页看渲染 PNG（记录 `auditor.viewed_png_pages`），逐项复核 **5 核心目标**（`A1_goal` 汇报目标与详略分流、`A2_audience` 听众适配、`A3_narrative_voice` 叙事连贯与去 AI 味、`A4_argument_facts` 论证与事实口径、`A5_visual_craft` 视觉直观度、原样载体保真 vs 视觉转译分界、元件与胶囊净距、卡内留白均衡度、全域二维泳道/矩阵正交分类纯度与图型配逻辑、决策页重要性分级、主次焦点、页脚贴底与色阶克制）。对照[主次焦点与图示逻辑](references/diagram-logic-and-focus.md)逐项核验 `audit-checklist.json` 中的 `visual_flagged_pages`、`deck_visual_flags`、`accent_color_abuse_pages`、`layout_crushed_pages`、`void_flagged_pages`、`crowding_flagged_pages`、`orthogonality_flagged_pages`、`archetype_flagged_pages`（含稀疏对角线泳道 `<35%` 与无真地基假战略屋）与 `focus_flags`，并在看每张渲染 PNG 时执行 **2 秒卡内留白与净距实查 + 二维正交反问（“横纵轴是否严格正交？每格是否精确回答行列交集？图型有没有选错？”）**：**若存在整套纯文字墙（`deck_pure_text_wall`）、正文大面积误涂强调蓝（`accent_color_body_abuse`）、半屏页脚悬空（`floating_footer_or_top_crushed`）、双图均分或单页 ≥3 拓扑，必须判 P0 / `blocked`，严禁以“逐字保真旧稿”为由在 `A5_visual_craft` 放水给 `pass`**（校验脚本也会硬阻断此类虚报 `pass`）；**若出现以下任一结构缺陷，必须判 P1 退回重构**：① **全域二维正交违例或图型错配**（`orthogonality_flagged_pages`）：泳道首列混排法人主体/部门/阶段动词/IT 工具；或任何对比矩阵/表格出现拼凑复合假维度行（如用 `｜` 将时效+前提+对接人+审批方塞进“边界审批”）、将触发条件混入处置行、列头胶囊属性不平行、或将“IF 触发情形 → THEN 处置 → 审批收口”的条件分流规则硬塞进横评矩阵 `ui.dimension_compare`（应改用 `ui.triage_flow`）；② 单元格/卡片内胶囊底边与下方正文顶边贴死或压盖（`crowding_flagged_pages` / `pill_text_vertical_crowding`，净距须 ≥8px，`<5px` 尤其严重）；③ 可直接落地的申请表单/审批单被过度抽象丢字段（未用 `ui.form_template` 载体样式原样呈现），或反过来把纯制度说明/流程硬抄成文字大表未转译为直观图示（注：`ui.form_template` 原样单据页记 `verbatim_exempt` 豁免 200 字红线）；④ 单张卡片/图示容器内存在 >40% 单侧死空（`intra_card_horizontal_void`）；⑤ 主片塞入低密度概念定义/背景说明文未下沉末尾 Backup 组；⑥ 需领导拍板/要资源页采用平权表格（未拉开 P0→P1→协调三级权重）；⑦ `custom_svg` 框内未留 PowerPoint 中文横向安全余量；⑧ AI 手画 SVG 插画越界或风格滥用（为画而画的纯装饰插画——删掉不影响理解、用概念原画伪造/替代量化图表或明细核算表、正文架构图/框图/卡片滥用花哨渐变、全稿插画铺满喧宾夺主、把大段密字硬塞进 SVG 内部未用 `ui.annotated_illustration` 原生批注、文字压在插画上缺乏对比度 `<4.5:1`、或用 `ui.hero_backdrop` 覆盖已锁定的企业母版 Theme Pack 封面/外壳）。**修订防隧道红线**：复核修订版（r2/r3/r4）时，凡改过行/列结构或图型的页面，必须从零重核“行列正交与图型适配”，严禁只核销上轮留白/间距意见就对新引入的混维假矩阵放行。
3. **A8 认知转换保真**：对每张触发 `A8` 的页面，如实列出 `preserved` / `simplified` / `omitted` 并判定 `critical_distortion`（bool）；存在关键失真或未决 P0 时必须将 `gate_status` 标为 `blocked`。
4. **写出 `audit-results.json` 并校验**：先运行 `scripts/audit_checklist.py scaffold --build-dir ... --pptx ... --output audit-results.json`（自动填齐 3 个 SHA-256、页码与 A8 必填结构，所有判定保持 `TODO_REVIEW`）与 `dump-text --build-dir ...` 核对构建阶段 SVG 文案，禁止手算哈希或正则抠 SVG；完成独立盲读与逐页 PNG 目检（重点查 `…` 截断、`□□□` 乱码、封面主副倒挂、边标签/红线压字）并填写全部真实判定后，用 `scripts/audit_checklist.py verify --checklist ... --results ... --build-dir ... --pptx ...` 核验门禁。
   核验时带上同版 PPTX，按演示顺序对照 `pptx_audience_observations` 和 `objective_visual_blockers`。查实非豁免超字、后绘实心矩形完全遮挡文字框或明确要求的双端连接未满足时，判 `blocked`。`--allow-text-wall` 仅影响构建时的文字墙检查。局部压字、透明遮罩、图片和图表内文字仍需逐页看图。静态连接结果无法证明手拖或保存重开后表现，缺少实测证据时标明未验证。

## 按需资源

- 作者有冻结的版本计划、需回传补项或按同一位置复验时，协调者按[审查计划与回改](references/audit-handoff.md)登记当前版本。审查者先返回独立初读，随后才接收作者问题和原资料。

- 意见被反驳、范围或条件句有争议，或解释和修法加入新断言时，用[审计判断与反证](references/audit-judgment.md)处理当前这一项。争议是“是否讲够、是否重复”时看其中的[具体对照](references/audit-judgment.md#解释是否足够)。归属、版本或效果错接时看[具体改句](references/audit-judgment.md#把一句话对回实际记录)。更正须改到仍依赖旧断言的影响与建议，具体动作由主工作流负责。已能直接查清的意见不必读完整示例，其余专题见主工作流。
- 涉及数值或缺附件时，用[数值证据](references/numeric-evidence.md)和[最小证据交接](references/evidence-handoff.md)，把复核结果对到实际比较与推荐。未取得的材料不证明事情未发生；明确给定的观察也不因缺附件被擅自取消。
- 审核实际PPT或成图时，先独立初读并核源审阅业务解释，再用[模板适配、视觉组织与数据可视化审核](references/ppt-visual-review.md)结合页面任务、原资料、实际模板及可用候选逐页检查。沿[视觉组织方法](references/ppt-visual-design.md)实际看图核重点、分区、关系、对齐与可读性，按页和区域给可复验意见；几何通过不代证美观，不机械给审美总分。按本版成图记录结果与复验。
- 制作方提供`measure-layout`、`paginate`或`layout-quality`报告时，沿[计算证据的审阅边界](references/ppt-visual-review.md#计算证据的审阅边界)核对目标版本、实际候选、语义合页许可、预算和unknown；不把自动排序当审美验收，不把未测区间当不能合页。独立Audit包只读取已交付证据，不假定本机另装生成引擎。
- 复杂关系和版本追溯才用[多图模型](references/graph-model.md)、[工作区契约](references/workspace-contract.md)和[审计Run](references/audit-run.md)；实际工具能力见[宿主边界](references/host-capabilities.md)。选择Run后校验自己的目录，结构通过不代替内容判断。
- 明确要检索或记录已确认经验时用[私有经验](references/report-experience.md)；领域知识先看[目录元信息](knowledge/index.md)。可选正文按已有授权范围读取，拒绝、未回应或撤销时不读，同范围许可不重复申请。

核心方法及必要来源本地自足，网址仅供溯源。方法资料不是项目证据，摘要不是完整原文。交付可直接使用的Markdown审计结果，不为普通内容审查强制创建记录包、固定问题数量或浏览器检查。
