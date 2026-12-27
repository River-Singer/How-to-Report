# 专题与兼容命令按需索引（Topic Index）

本文件收纳 `how-to-report` 全部按需专题与内部/兼容 CLI 子命令，避免主入口 `SKILL.md` 过载。仅在当前任务遇到对应具体难点时按需读取，不平铺全文。所有专题都服从[汇报材料通用规范](report-standard.md)：书面议论体、隐性第一人称、一页一论点一主视觉、少字。

## 规则四级分层

| 层级 | 含义 | 执行方式 |
|---|---|---|
| **Hard** | 事实口径归属保真、引擎原生可编辑输出、可读字阶（正文 14pt / 底线 ≥9pt / 无溢出 / 黑灰白主色+克制点缀）、真看成图与独立双文件审计；[汇报材料通用规范](report-standard.md)十条 | 任何场景不可违背 |
| **Locked** | 本轮用户明确锁定或前序已确认的委托尺度、页数上限、口径、企业母版或已认可单页 | 未经用户许可不得擅改 |
| **Preference** | 默认表达倾向（如数据选图还是选表按阅读三问定、减页挑战、布局推荐） | 随页面任务和材料密度自主取舍，不搞“每页必须……”一刀切 |
| **Reference** | 下表全部专题方法、示例、资产目录与兼容命令 | 遇对应难点时按需点读 |

## 一、目标、角色、论证与实务叙事

| 当前难点 | 对应资料 |
|---|---|
| 业务对象、成因、机制不清，或需开展两步主矛盾聚焦研究与多学科诊断 | [BD工作过程](../knowledge/business-discovery/workflow.md) · [认知质量合同](../knowledge/business-discovery/contracts/cognitive-quality-contract.md) · [13 科多学科透镜](../knowledge/business-discovery/disciplines/README.md) · [BD知识索引](../knowledge/business-discovery/index.md) |
| 咨询建言、行业资讯研判、治理与激励蓝图汇报的五维高维方法论（宏观→三级 HOW 级联、双通道负载切分、真实图证优先与 Token 统一） | [咨询建言五维方法论](advisory-consulting-methodology.md) |
| 从 BD 产物接入汇报正文、核对引用或生成带引文逻辑图 | [BD 与 HTR 交接操作](bd-htr-handoff.md) · [正式稿与逻辑图的交接操作](bd-logic-pages.md) |
| 从已整理的汇报思路一键桥接到防单调、零文本墙的 `page.blocks` PPT | [思路→PPT 桥接协议](storyline-to-ppt-bridge.md) |
| 合理目标解释会改变主线，或材料出现新机会 | [目标发现](goal-discovery.md) |
| 新完整汇报须确认真实角色、决定/否决权限与受托利益 | [职责索引](stakeholder-roles.md) |
| 组织听众理解顺序、论证支持关系与删合取舍 | [生成与修订方法](reporting-method.md) · [受众到成页的交接](audience-handoff.md) |
| 句子抽象生硬、AI 翻译腔重、角色错位或混入辅导旁白 | [实务叙事与去 AI 味表达](audience-copy.md) |
| 零散记录难以归并、换主体易改义，或标题有标签却讲不清关系 | [材料提炼与含义保真](semantic-structuring.md) · [把概括展开为可理解的关系](semantic-structuring.md#把概括展开为可理解的关系) · [来源不足时停在已知范围](content-decisions.md#来源不足时停在已知范围) |
| 有了判断仍平均铺陈，或新回复仅替换部分余项 | [读者仍需自己拼接](content-decisions.md#读者仍需自己拼接) · [新回复只完成部分请求](content-decisions.md#新回复只完成部分请求) · [完整材料示例](../assets/examples/report-proposal.md) · [同源短稿与完整评审](../assets/examples/report-depth-proposals.md) |
| 重要判断须面对真实反对，或需主动检验遗漏区别与前提 | [定向挑战](directed-challenge.md) · [解释探索](insight-discovery.md) · [思维方法](reasoning-methods.md) |
| 听众、媒介、路线、详略或会议时长需要调整 | [叙事与会议表达](meeting-expression.md) |
| 派生数字、日期、基准计算或看板差异分析影响判断 | [数值方法](numeric-evidence.md) · [进度事实](project-progress.md) · [Python计算工具](report-calculation.md) · [业务数据分析](business-data-analysis.md) |
| 需要行业/领域专业关系（遵守授权范围，摘要不冒充原文） | [领域实务索引](../knowledge/domain-practice/index.md) · [知识目录元信息](../knowledge/index.md) |

## 二、PPT 创作、双轨积木、图表与视觉审阅

| 当前难点 | 对应资料 |
|---|---|
| 承接现有内容稿制作 PPT、局部回改或核对制作授权 | [PPT 交接](ppt-handoff.md) · [制作前设计评估](ppt-design-preflight.md) |
| 单页多拓扑主次焦点编排（整体与局部、主要矛盾）及全图示逻辑关系与使用场景 | [主次焦点与图示逻辑](diagram-logic-and-focus.md) |
| 用 `discover` 查实际积木、图示、模板、FT 图表和语义图标数量，按需读 `ui.custom_svg`、`ui.ft_chart` 与图谱 | [组件库与积木](ppt-storybook.md) · [浏览与取用](ppt-storybook.md#浏览与取用) · [骨架积木](../assets/design-system/contact-sheets/01-skeleton-blocks.png) · [立项与模板](../assets/design-system/contact-sheets/02-budget-proposal-blocks.png) · [进度与价值链](../assets/design-system/contact-sheets/03-activity-project-blocks.png) · [架构与导图](../assets/design-system/contact-sheets/04-architecture-review-blocks.png) · [步序与泳道](../assets/design-system/contact-sheets/05-argument-diagram-blocks.png) · [战略与层级](../assets/design-system/contact-sheets/06-topology-architecture-blocks.png) · [构成漏斗矩阵](../assets/design-system/contact-sheets/07-roadmap-value-blocks.png) · [FT图表1](../assets/design-system/contact-sheets/08-ft-charts-compare-rank.png) · [FT图表2](../assets/design-system/contact-sheets/09-ft-charts-time-dist.png) · [FT图表3](../assets/design-system/contact-sheets/10-ft-charts-part-flow-spatial.png) · [语义图标](../assets/design-system/contact-sheets/11-semantic-icons-gallery.png) |
| 复用配方组合、跨页 `facts` 数字联动、自由作者工程或从成品恢复 | [组件系统](ppt-component-system.md) · [作者工程与引擎](ppt-engine.md) · [从成品恢复工作](ppt-engine.md#从成品恢复工作) · [可直接构建的作者工程](../assets/design-system/examples/spatial-comparison/author.json) |
| 判断用图表还是表格、选图种或查阅 68 种注册图表合同 | [听众任务与表示选择](ppt-data-display.md) · [图表使用场景手册](ppt-chart-usage.md) · [68种注册图表](../assets/design-system/chart-assets/README.md) |
| 选择主次比例、双栏/三栏对齐线，或同页混排模板模块与图表 | [栅格设计选择](ppt-grid-design.md) · [16种模式详解](ppt-grid-patterns.md) · [计算派生设计与同页组合](ppt-template-designs.md) |
| 自动测高、Grid/Flex、文档流、`overlay` 图层或计算拓扑 | [计算排版与图层](ppt-layout.md) · [布局计算器](ppt-layout-measurement.md) · [布局候选比较](ppt-layout-quality.md) |
| 拓扑连线要避障并优先保留手拖吸附，或局部 SVG 需要双端连接 | [声明节点关系与原生路由](ppt-layout.md#按端口曲率与净距求解) · [画布端点与 `data-htr-require-snap`](svg-asset-pipeline.md#可编辑画布的原生连接) |
| 强化视觉主次、黑灰白主色+克制点缀配色、长文本结构化或图片占位 | [视觉组织与形状组合](ppt-visual-design.md) · [颜色角色与优先级](ppt-color-standard.md#颜色角色与优先级) · [长文本结构化](ppt-explanatory-content.md) · [制作方法](ppt-production.md) |
| 登记跨页复用的 SVG 静态/高阶插画资产（`htr-svg-static-0.1` / `htr-svg-illustration-0.2`）、手绘线稿亚像素原生矢量曲线（`trace-lineart` / `presentation_curve_fit.py`）或 DDG 原生切面 | [局部 SVG 与程序化曲线管线](svg-asset-pipeline.md) · [DDG 原生切面与几何封面](ddg-mesh-and-native-facets.md) |
| 全稿减页挑战、有序计算分页试排与成图内容复审 | [成图与内容复审](ppt-visual-review.md) · [全稿减页挑战](ppt-visual-review.md#全稿减页挑战) · [计算分页与复审](ppt-pagination.md) · [分页请求样例](../assets/design-system/examples/pagination-resize.json) |
| 区分受众构建、技术检查与独立审计，排查超字、遮挡或连接异常 | [导出与实物复核](ppt-acceptance.md#发布前后怎样复核) |
| 原稿换字、调层成组、在图表旁插入或重排状态图，或恢复旧配置 | [受管原稿操作](ppt-native-ops.md) · [图层](ppt-native-ops.md#调层并让底板随文字一起移动) · [状态图](ppt-native-ops.md#在原生图表旁增补状态图) · [原生配置读取与重建](ppt-native-roundtrip.md) |

## 三、交接、版本、审计与工作区治理

| 当前难点 | 对应资料 |
|---|---|
| 材料最小证据交接、Run 目录与版本追溯 | [最小证据](evidence-handoff.md) · [生成Run](report-run.md) · [版本操作](version-lifecycle.md) |
| 复用或沉淀已确认的汇报画像与私有经验 | [画像](report-profile.md) · [私有经验](report-experience.md) |
| 多图视图、工作区边界、宿主工具限制与真实子 Agent 委派 | [多图视图](graph-model.md) · [工作区契约](workspace-contract.md) · [宿主能力](host-capabilities.md) · [外部制作 Skill](host-capabilities.md#外部制作-skill) · [可选并行协作](host-capabilities.md#可选并行协作) · [委派契约](agent-delegation.md) |
| 包内脚本入口与确定性自检/审计校验器 | [PPT 引擎 CLI](../scripts/report_engine.py) · [书面汇报自检](../scripts/prose_lint.py) · [轻量双文件审计校验](../scripts/audit_checklist.py) · [证据口径保真](../scripts/evidence_fidelity.py) · [五维场景因子路由](../scripts/facet_router.py) · [预算知识装包](../scripts/knowledge_pack.py) · [BD交接](../scripts/bd_htr_handoff.py) |

## 四、内部 / 兼容 CLI 子命令（向后兼容保留）

日常制作优先使用主入口工具闭环（`discover` / `route` → `draft` / `build` / `patch` → `doctor` / `check-prose` → `audit-scaffold` / `audit`）与 `page.blocks` 积木轨。以下底层与历史子命令仍在 `scripts/report_engine.py` 中完整保留，按需直调：

- **资产与模板查询**用 `ui-blocks`、`atoms`、`library`、`components`、`layouts`、`designs`、`chart-assets`、`grid-compose`、`compose`。
- **原稿操作**用 [`ops --request REQUEST.json`](ppt-native-ops.md)。原稿内的 `layer.compose` 和 `state_pair.insert` / `state_pair.reflow` 都要先试算再授权应用。母版提取用 `theme-extract`，旧目录沿用 `native-import`、`native-inspect`、`native-build`。
- **构图、校验、刷新与修订**用 `refresh`（从外部 `.xlsx`/`.csv` 刷新 `facts` 与图表）、`report-author`、`validate`、`patch`、`measure-layout`、`layout-quality`、`paginate`、`chart-build`、`checkpoint`。历史重放用 `build --geometry-policy legacy-replay`。
- **跨包溯源脚本**：`scripts/discovery_review.py`、`scripts/report_handoff.py`
